"""Local functional test only. All events are scripted. No external traffic."""
from simulation import *
from traces import windows
import socket, hmac, hashlib, struct, secrets, time
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey, MLKEM768PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.backends.openssl.backend import backend

HEADER=struct.Struct('!QHBBHH')
def mac(key,data):return hmac.digest(key,data,'sha256')
def frame(key,epoch,x,d,typ,payload=b''):
    body=HEADER.pack(epoch,x,d,typ,len(payload),0)
    if typ==1:body+=payload.ljust(256,b'\x00')
    return body+mac(key,body)

def parse(key,epoch,x,d,typ,data):
    if len(data)!=(304 if typ==1 else 48):return None
    if not hmac.compare_digest(mac(key,data[:-32]),data[-32:]):return None
    e,i,dr,k,n,r=HEADER.unpack(data[:16])
    if (e,i,dr,k,r)!=(epoch,x,d,typ,0):return None
    if n>256 or (typ==2 and n!=0):return None
    return data[16:16+n]

def rejects(key,e):
    data=frame(key,e,0,0,1,b'test')
    bad=[data[:19]+bytes([data[19]^1])+data[20:],frame(key,e^1,0,0,1),frame(key,e,1,0,1),
         frame(key,e,0,1,1),data[:-1],frame(key,e,0,0,3)]
    # Re-encode a valid-length frame with an authenticated wrong type.
    wrong=HEADER.pack(e,0,0,3,4,0)+data[16:-32]
    bad[-1]=wrong+mac(key,wrong)
    assert all(parse(key,e,0,0,1,v) is None for v in bad)

def exchange(sockets,side,data):
    src,dst=sockets[side],sockets[1-side]
    assert src.sendto(data,dst.getsockname())==len(data)
    packet,addr=dst.recvfrom(2048)
    assert addr==src.getsockname() and packet==data
    return packet

def trial(pair,hist,j,sockets,account=None):
    choose,y,c,ack,got=hist
    tables,w=pair;pol=tables[min(len(w)-1,np.searchsorted(w.cumsum(),choose[j]))]
    key=secrets.token_bytes(32);e=secrets.randbits(64)
    rejects(key,e)
    sk=MLKEM768PrivateKey.generate();pk=sk.public_key().public_bytes_raw()
    assert len(pk)==1184
    finish=32;b=12;x=0;wire=frames=duplicates=0
    accepted={};cipher=pub=secretA=secretB=check=None
    def confirm(shared,a,b):
        return mac(shared,b'check'+e.to_bytes(8,'big')+hashlib.sha256(a+b).digest())
    carrier_prefix=b'EXAMPLE-APPLICATION-RECORD'.ljust(64,b'.')
    for t in range(32):
        if 32-t<11-x:break
        d=int(5<=x<10);carrier=int(c[t,j,d])
        if not pol[32-t,b,x,y[t,j],carrier]:continue
        if account is not None and not account.reserve(1-carrier):
            continue
        b-=1-carrier
        assert b>=0
        if x<5:body=pk[x*256:(x+1)*256]
        elif x<10:body=cipher[(x-5)*256:(x-4)*256]
        else:body=confirm(secretA,pk,check)
        blob=frame(key,e,x,d,1,body)
        prefix=carrier_prefix if carrier else b''
        # Synthetic application bytes are physically present but excluded from incremental cost.
        received=exchange(sockets,d,prefix+blob)
        assert received.startswith(prefix)
        wire+=len(received)-len(prefix);frames+=1
        if not got[t,j,d]:
            if account is not None:account.no_ack_emitted()
            continue
        piece=parse(key,e,x,d,1,received[len(prefix):])
        assert piece==body
        if x in accepted:
            assert accepted[x]==piece
            duplicates+=1
        else:
            accepted[x]=piece
            if x==4:
                pub=b''.join(accepted[k] for k in range(5))
                secretB,cipher=MLKEM768PublicKey.from_public_bytes(pub).encapsulate()
                assert len(cipher)==1088
            if x==9:
                check=b''.join(accepted[k] for k in range(5,10))
                secretA=sk.decapsulate(check)
            if x==10:assert hmac.compare_digest(piece,confirm(secretB,pub,cipher))
        back=exchange(sockets,1-d,frame(key,e,x,1-d,2))
        wire+=len(back)
        if not ack[t,j,d]:continue
        assert parse(key,e,x,1-d,2,back)==b''
        x+=1
        if x==11:
            finish=t+1
            assert secretA==secretB
            for direction in (0,1):
                label=b'probe'+bytes([direction]);nonce=secrets.token_bytes(12);aad=e.to_bytes(8,'big')+label
                pt=b'functional application probe'
                src,dst=(secretA,secretB) if not direction else (secretB,secretA)
                encrypted=AESGCM(mac(src,label)).encrypt(nonce,pt,aad)
                message=exchange(sockets,direction,nonce+encrypted)
                assert AESGCM(mac(dst,label)).decrypt(message[:12],message[12:],aad)==pt
                try:AESGCM(mac(secrets.token_bytes(32),label)).decrypt(message[:12],message[12:],aad)
                except InvalidTag:pass
                else:raise AssertionError('independent key accepted')
            break
    return [int(x==11),12-b,wire,finish,x,frames,duplicates]

def main():
    assert __debug__
    logs=[];summaries=[];comps=[]
    sockets=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in range(2)]
    for so in sockets:so.bind(('127.0.0.1',0));so.settimeout(1)
    print(backend.openssl_version_text(),flush=True)
    def run(group,case,k,v,n,seed,methods,trace=None):
        hist=events(v,n,seed,trace);paths={}
        for label,filename in methods:
            pair=read(filename)
            target=simulate(pair,hist)
            runs=np.array([trial(pair,hist,j,sockets) for j in range(n)])
            np.testing.assert_array_equal(target,runs)
            paths[label]=runs
            for j,line in enumerate(runs):
                logs.append(dict(group=group,case=case,model=k,seed=seed,j=j,policy=label,
                    **dict(zip(['complete','attempts','bytes','capped','x','frames','duplicates'],line))))
            summaries.append(dict(group=group,case=case,model=k,policy=label,**summary(runs)))
            if label!=methods[0][0]:
                comps.append(dict(group=group,case=case,model=k,reference=methods[0][0],base=label,**paired(paths[methods[0][0]],runs)))
        print(group,case,k,n,[int(x[:,0].sum()) for x in paths.values()],flush=True)
    meta,t=windows(2);t=t[(meta.split=='test').values]
    for idx,m in enumerate(CASES):
        v=model(m)
        run('nominal',m.name,0,v,256 if idx in [1,4] else 64,7900+idx,[('Nominal','nom%d'%idx),('TwoPhase','two%d'%idx)])
        if idx in [1,4]:
            case='Sparse' if idx==1 else 'Reverse'
            methods=[(s,case+'_'+s) for s in ['Refined','RobustGuard','Projected','Strict']]
            for k,u in enumerate(design(v)):
                run('robust',case,k,u,128,8000+idx*100+k,methods)
            run('trace',case,0,v,len(t),9000+idx,methods+ [('Reserve',case+'_Reserve')],t)
    for so in sockets:so.close()
    write('udp_trials.csv',logs);write('udp_summary.csv',summaries);write('udp_paired.csv',comps)
if __name__=='__main__':main()

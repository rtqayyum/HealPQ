"""Execute exact witness policies with real ML-KEM and UDP loopback.
Synthetic events; not deployed ratchet, real network or active-PCS evidence.
"""
from certified_frontier import CASES,H,B,D,Q,OUT,F,solve,oracle
import numpy as np
from math import lcm
import csv,json,os,hmac,hashlib,socket,struct,subprocess,tempfile,time
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
SEED=2026121702; TRIALS=32; N=len(D); HDR=struct.Struct('!QHBBI')
PREFIX=bytes.fromhex('308204b2300b0609608648016503040402038204a100')

def table(c,prices,opt):
    _,a,q,gb,bg,*_=c;M=np.array([[100-gb,gb],[bg,100-bg]],object)
    l,m=map(F,prices);den=lcm(l.denominator,m.denominator);coef=np.array([den,-int(l*den),-int(m*den)],object)
    a=np.array(a,object)[:,list(D)].T[None,:,:,None];q=np.array(q,object)[:,list(D)].T[None,:,:,None]
    old=np.zeros((B+1,N+1,2,3),object);old[:,N,:,0]=1
    policy=np.zeros((H+1,B+1,N,2,2),bool)
    for h in range(1,H+1):
        scale=Q**h;t=np.stack([M[z,0]*old[:,:,0]+M[z,1]*old[:,:,1] for z in (0,1)],axis=2)
        idle=100*t[:,:N];pig=q*t[:,1:]+(100-q)*t[:,:N];pig[:,:,:,2]+=scale//100
        s=pig[:-1].copy();s[:,:,:,1]+=scale//100
        sa=((s-idle[1:])*coef).sum(axis=-1)>0;pa=((pig-idle)*coef).sum(axis=-1)>0 if opt else np.ones(pig.shape[:-1],bool)
        policy[h,1:,:,:,0]=sa;policy[h,:,:,:,1]=pa
        no=idle.copy();no[1:]=np.where(sa[...,None],s,idle[1:]);pig=np.where(pa[...,None],pig,idle)
        old[:,:N]=a*pig+(100-a)*no;old[:,:max(0,N-h)]=0;old[:,N,:,0]=scale
    assert tuple(F(int(v),(gb+bg)*Q**H) for v in bg*old[B,0,0]+gb*old[B,0,1])==oracle(c,prices,opt)
    return policy

def policies(c,w):
    opt=w['cls']=='optional';vs=[oracle(c,p,opt) for p in w['prices']];n=len(vs);caps=[F(s)+F('0.0000000001') for s in c[-2:]]
    act=w['active'];weights=solve([[1]*n]+[[v[j] for v in vs] for j in act],[1]+[caps[j-1] for j in act]);assert min(weights)>=0 and sum(weights)==1
    return [table(c,p,opt) for p in w['prices']],np.cumsum(np.array(weights,float))

def cmd(*args):return subprocess.run(['openssl',*map(str,args)],check=True,capture_output=True)
def mac(k,b):return hmac.digest(k,b'HealPQ-frame-v1\0'+b,'sha256')
def encode(k,e,x,d,t,p):
    b=HDR.pack(e,x,d,t,len(p))+(p.ljust(256,b'\0') if t==0 else b'');return b+mac(k,b)
def decode(k,p,e,x,d,t):
    if len(p)!=(304 if t==0 else 48):return None
    b,tag=p[:-32],p[-32:]
    if not hmac.compare_digest(mac(k,b),tag):return None
    ep,xx,dd,tt,n=HDR.unpack(b[:16]);
    if (ep,xx,dd,tt)!=(e,x,d,t) or n>(256 if t==0 else 0) or any(b[16+n:]):return None
    return b[16:16+n]
def chunks(s):return [s[i:i+256] for i in range(0,len(s),256)]
def derive(s,label,e,pk,ct):return hmac.digest(s,label+e.to_bytes(8,'big')+hashlib.sha256(pk+ct).digest(),'sha256')
def schedule(c,pol,u):
    _,a,q,gb,bg,*_=c;z=int(u[0,1]>=bg/(gb+bg));b=B;x=0
    for t in range(H):
        h=H-t
        if N-x>h:return
        d=D[x];carrier=u[t,2+d]<a[z][d]/100;send=bool(pol[h,b,x,z,int(carrier)]);stand=send and not carrier
        ok=send and u[t,4+d]<q[z][d]/100
        yield t,x,d,carrier,send,stand,ok
        b-=int(stand);x+=int(ok)
        if x==N:return
        z=int(u[t,6]>=((100-gb) if z==0 else bg)/100)

def trial(c,pol,u,loss):
    k=os.urandom(32);e=int.from_bytes(os.urandom(8),'big');x=0;accepted=[];frames=standalone=acks=wire=skipped=dups=rejects=probes=0;finish=H;sa=sb=None
    with tempfile.TemporaryDirectory() as td, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as a, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as b:
        t=Path(td);sk=t/'sk.pem';pkf=t/'pk.der';rc=t/'rec.der';cf=t/'ct';bs=t/'bs';ac=t/'ac';ass=t/'as'
        cmd('genpkey','-algorithm','ML-KEM-768','-out',sk);cmd('pkey','-in',sk,'-pubout','-outform','DER','-out',pkf)
        raw=pkf.read_bytes();assert raw.startswith(PREFIX) and len(raw)==1206;pk=raw[len(PREFIX):];data=chunks(pk);ct=None
        for s in (a,b):s.bind(('127.0.0.1',0));s.settimeout(2)
        a.connect(b.getsockname());b.connect(a.getsockname());sock=(a,b)
        good=encode(k,e,0,0,0,b'test');bad=bytearray(good);bad[20]^=1
        for p,ep,seq,dd,tt in [(bytes(bad),e,0,0,0),(good,e^1,0,0,0),(good,e,1,0,0),(good,e,0,1,0),(good[:-1],e,0,0,0),(good,e,0,0,1)]:
            assert decode(k,p,ep,seq,dd,tt) is None;rejects+=1
        for slot,i,d,carrier,send,st,ok in schedule(c,pol,u):
            assert i==x;skipped+=int(carrier and not send)
            if not send:continue
            frames+=1;standalone+=int(st);p=encode(k,e,x,d,0,data[x]);sock[d].send(p);wire+=len(p);p=sock[1-d].recv(4096)
            if not (ok or loss[slot]<.5):continue
            payload=decode(k,p,e,x,d,0);assert payload is not None
            if x<len(accepted):assert accepted[x]==payload;dups+=1
            else:
                assert x==len(accepted);accepted.append(payload)
                if len(accepted)==5:
                    rc.write_bytes(PREFIX+b''.join(accepted));assert rc.read_bytes()==raw
                    cmd('pkeyutl','-encap','-pubin','-inkey',rc,'-keyform','DER','-out',cf,'-secret',bs);ct=cf.read_bytes();sb=bs.read_bytes();assert len(ct)==1088;data+=chunks(ct)
                if len(accepted)==10:
                    ac.write_bytes(b''.join(accepted[5:10]));cmd('pkeyutl','-decap','-inkey',sk,'-in',ac,'-secret',ass);sa=ass.read_bytes();assert sa==sb;data.append(derive(sa,b'confirm',e,pk,ct))
                if len(accepted)==11:assert payload==derive(sb,b'confirm',e,pk,ct)
            ack=encode(k,e,x,1-d,1,b'');sock[1-d].send(ack);wire+=len(ack);acks+=1;ack=sock[d].recv(4096)
            if ok:assert decode(k,ack,e,x,1-d,1)==b'';x+=1
            if x==N:finish=slot+1;break
        if x==N:
            assert sa==sb and len(accepted)==N
            for d in (0,1):
                key=derive(sa,b'app'+bytes([d]),e,pk,ct);other=derive(sb,b'app'+bytes([d]),e,pk,ct);nonce=os.urandom(12);msg=b'new-epoch probe';aad=e.to_bytes(8,'big');packet=nonce+AESGCM(key).encrypt(nonce,msg,aad);sock[d].send(packet);got=sock[1-d].recv(4096);assert AESGCM(other).decrypt(got[:12],got[12:],aad)==msg;probes+=1
                try:AESGCM(os.urandom(32)).decrypt(got[:12],got[12:],aad);raise AssertionError('wrong key accepted')
                except InvalidTag:pass
    assert standalone<=B and wire==304*frames+48*acks and x<=len(accepted)<=x+1
    return dict(success=int(x==N),attempts=standalone,frames=frames,skipped_carriers=skipped,progress=x,accepted=len(accepted),slots=finish,wire_bytes=wire,duplicates=dups,negative_rejections=rejects,app_probes=probes)

def main():
    ws=json.loads((OUT/'witnesses.json').read_text());rng=np.random.default_rng(SEED);rows=[];start=time.monotonic()
    for c in CASES:
        us=rng.random((TRIALS,H,7));ls=rng.random((TRIALS,H));
        for w in (w for w in ws if w['case']==c[0]):
            ps,cum=policies(c,w)
            for i,(u,loss) in enumerate(zip(us,ls)):
                pol=ps[min(np.searchsorted(cum,u[0,0],side='right'),len(ps)-1)];rows.append(dict(case=c[0],method=w['cls'],trial=i,**trial(c,pol,u,loss)))
        print(c[0],len(rows),'trials',flush=True)
    with (OUT/'optional_replay.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
    stats={'seed':SEED,'trials':len(rows),'trials_per_case_method':TRIALS,'completed':sum(r['success'] for r in rows),'negative_rejections':sum(r['negative_rejections'] for r in rows),'application_probes':sum(r['app_probes'] for r in rows),'duplicate_receipts':sum(r['duplicates'] for r in rows),'optional_skipped_carriers':sum(r['skipped_carriers'] for r in rows if r['method']=='optional'),'forced_skipped_carriers':sum(r['skipped_carriers'] for r in rows if r['method']=='forced'),'openssl':cmd('version').stdout.decode().strip(),'elapsed_seconds':time.monotonic()-start,'per_class':{m:{'trials':sum(r['method']==m for r in rows),'completed':sum(r['success'] for r in rows if r['method']==m),'probes':sum(r['app_probes'] for r in rows if r['method']==m)} for m in ['forced','optional']}}
    (OUT/'optional_replay_summary.json').write_text(json.dumps(stats,indent=2));print(json.dumps(stats,indent=2))
if __name__=='__main__':main()

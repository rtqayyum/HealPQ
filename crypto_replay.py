"""Execute real ML-KEM-768 with UDP loopback and synthetic data/ACK erasures.
Research harness, not Signal/SPQR, PQ3, or an active-PCS protocol.
Assumes fresh uncompromised independent transport MAC key. No secrets retained.
"""
import csv,json,hashlib,hmac,os,socket,struct,subprocess,tempfile,time
from pathlib import Path
from model import CASES,simulate,np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
OUT=Path(__file__).parent/'results'; SEED=2026121701; TRIALS=32
PREFIX=bytes.fromhex('308204b2300b0609608648016503040402038204a100')
HDR=struct.Struct('!QHBBI'); PAY=256; N=11

def cmd(*args):
    return subprocess.run(['openssl',*map(str,args)],check=True,capture_output=True)
def tag(key,data): return hmac.digest(key,b'HealPQ-frame-v1\0'+data,'sha256')
def encode(key,epoch,seq,direction,typ,data):
    assert typ in (0,1) and len(data)<=(PAY if typ==0 else 0)
    body=HDR.pack(epoch,seq,direction,typ,len(data))+(data.ljust(PAY,b'\0') if typ==0 else b'')
    return body+tag(key,body)
def decode(raw,key,epoch,seq,direction,typ):
    if len(raw)!=(304 if typ==0 else 48): return None
    body,mac=raw[:-32],raw[-32:]
    if not hmac.compare_digest(tag(key,body),mac): return None
    e,s,d,t,n=HDR.unpack(body[:HDR.size])
    if (e,s,d,t)!=(epoch,seq,direction,typ) or n>(PAY if typ==0 else 0): return None
    if any(body[HDR.size+n:]): return None
    return body[HDR.size:HDR.size+n]
def chunks(data): return [data[i:i+PAY] for i in range(0,len(data),PAY)]
def confirmation(secret,epoch,pk,ct): return hmac.digest(secret,b'HealPQ-confirm-v1\0'+epoch.to_bytes(8,'big')+hashlib.sha256(pk+ct).digest(),'sha256')
def appkey(secret,epoch,pk,ct,direction):
    return hmac.digest(secret,b'HealPQ-app-v1\0'+epoch.to_bytes(8,'big')+hashlib.sha256(pk+ct).digest()+bytes([direction]),'sha256')
def sockets():
    a=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); b=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    a.bind(('127.0.0.1',0)); b.bind(('127.0.0.1',0)); a.connect(b.getsockname()); b.connect(a.getsockname()); a.settimeout(2); b.settimeout(2); return a,b

def trial(c,pols,weights,u,failmix):
    started=time.perf_counter(); a,q,M,pi,d=c.arrays(); k=min(np.searchsorted(np.cumsum(weights),u[0,0],side='right'),len(weights)-1)
    z=int(u[0,1]>=pi[0]); b=c.B; x=0; rx=[]; attempt=frames=wire=acks=duplicates=lost_data=lost_ack=0; finish=c.H; good_confirm=False; sa=sb=None; enc_ms=dec_ms=0.; app_ok=old_reject=tamper_reject=app_bytes=0; old_secret=os.urandom(32)
    epoch=int.from_bytes(os.urandom(8),'big'); key=os.urandom(32); negative=0
    # Deliberately invalid authenticated-transport inputs, independent from the schedule.
    good=encode(key,epoch,0,0,0,b'probe'); bad=bytearray(good); bad[20]^=1
    probes=[(bytes(bad),epoch,0,0,0),(good,epoch^1,0,0,0),(good,epoch,1,0,0),(good,epoch,0,1,0),(good[:-1],epoch,0,0,0),(good,epoch,0,0,1)]
    for raw,e,s,dd,t in probes:
      assert decode(raw,key,e,s,dd,t) is None; negative+=1
    assert decode(good,key,epoch,0,0,0)==b'probe'
    with tempfile.TemporaryDirectory(prefix='healpq-') as tmp:
      tmp=Path(tmp); sk=tmp/'sk.pem'; der=tmp/'pk.der'; rec=tmp/'received.der'; cfile=tmp/'ct'; bs=tmp/'b.secret'; ac=tmp/'a.ct'; ass=tmp/'a.secret'
      t0=time.perf_counter(); cmd('genpkey','-algorithm','ML-KEM-768','-out',sk); cmd('pkey','-in',sk,'-pubout','-outform','DER','-out',der); key_ms=(time.perf_counter()-t0)*1000
      raw=der.read_bytes(); assert raw.startswith(PREFIX) and len(raw)==1206; pk=raw[len(PREFIX):]; data=chunks(pk); assert len(data)==5
      aa,bb=sockets(); sock=[aa,bb]
      try:
       for t in range(c.H):
        h=c.H-t
        if N-x>h: break
        dd=int(d[x]); pig=u[t,2+dd]<a[z,dd]; stand=not pig and b>0 and pols[k,h,b,x,z]!=0
        if stand: b-=1; attempt+=1
        if pig or stand:
         frames+=1; packet=encode(key,epoch,x,dd,0,data[x]); sock[dd].send(packet); wire+=len(packet); received=sock[1-dd].recv(4096)
         ok=u[t,4+dd]<q[z,dd]; data_ok=ok or failmix[t]<.5
         if not data_ok: lost_data+=1
         else:
          payload=decode(received,key,epoch,x,dd,0); assert payload is not None
          if x<len(rx):
           assert x==len(rx)-1 and rx[x]==payload; duplicates+=1
          else:
           assert x==len(rx); rx.append(payload)
           if len(rx)==5:
            rec.write_bytes(PREFIX+b''.join(rx[:5])); assert rec.read_bytes()==raw
            t0=time.perf_counter(); cmd('pkeyutl','-encap','-pubin','-inkey',rec,'-keyform','DER','-out',cfile,'-secret',bs); enc_ms=(time.perf_counter()-t0)*1000
            ct=cfile.read_bytes(); sb=bs.read_bytes(); assert len(ct)==1088 and len(sb)==32; data.extend(chunks(ct)); assert len(data)==10
           elif len(rx)==10:
            ac.write_bytes(b''.join(rx[5:10])); t0=time.perf_counter(); cmd('pkeyutl','-decap','-inkey',sk,'-in',ac,'-secret',ass); dec_ms=(time.perf_counter()-t0)*1000
            sa=ass.read_bytes(); assert len(sa)==32 and hmac.compare_digest(sa,sb); data.append(confirmation(sa,epoch,pk,ac.read_bytes()))
           elif len(rx)==11:
            good_confirm=hmac.compare_digest(payload,confirmation(sb,epoch,b''.join(rx[:5]),ct)); assert good_confirm
          ack=encode(key,epoch,x,1-dd,1,b''); sock[1-dd].send(ack); wire+=len(ack); acks+=1; got=sock[dd].recv(4096)
          if not ok: lost_ack+=1
          else:
           assert decode(got,key,epoch,x,1-dd,1)==b''; x+=1
         if x==N: finish=t+1; break
        z=int(u[t,6]>=M[z,0])
       if x==N:
        for dd in [0,1]:
         sender_secret=sa if dd==0 else sb; receiver_secret=sb if dd==0 else sa
         nonce=os.urandom(12); aad=epoch.to_bytes(8,'big')+bytes([dd]); message=b'post-refresh application probe'
         packet=nonce+AESGCM(appkey(sender_secret,epoch,pk,ct,dd)).encrypt(nonce,message,aad)
         sock[dd].send(packet); got=sock[1-dd].recv(4096); app_bytes+=len(packet)
         assert AESGCM(appkey(receiver_secret,epoch,pk,ct,dd)).decrypt(got[:12],got[12:],aad)==message; app_ok+=1
         try: AESGCM(appkey(old_secret,epoch,pk,ct,dd)).decrypt(got[:12],got[12:],aad); raise AssertionError('old key accepted')
         except InvalidTag: old_reject+=1
         bad=bytearray(got[12:]); bad[0]^=1
         try: AESGCM(appkey(receiver_secret,epoch,pk,ct,dd)).decrypt(got[:12],bytes(bad),aad); raise AssertionError('tamper accepted')
         except InvalidTag: tamper_reject+=1
      finally:
       aa.close(); bb.close()
    success=int(x==N); assert not success or (good_confirm and hmac.compare_digest(sa,sb)); assert attempt<=c.B and frames==x+lost_data+lost_ack
    assert wire==304*frames+48*acks and duplicates<=lost_ack
    model=simulate(a,q,M,pi,d,c.H,c.B,pols,weights,u[None,:,:])[0]
    assert np.array_equal(model,np.array([success,attempt,frames,finish,x]))
    return dict(success=success,standalone=attempt,frames=frames,censored_slots=finish,progress=x,accepted=len(rx),kem_equal=int(sa is not None and sa==sb),confirmation_received=int(good_confirm),acks=acks,duplicates=duplicates,data_erasures=lost_data,ack_erasures=lost_ack,udp_payload_bytes=wire,reserved_bytes=352*frames,negative_checks=negative,negative_rejected=negative,model_agreement=1,app_records=app_ok,old_key_rejected=old_reject,app_tamper_rejected=tamper_reject,app_probe_bytes=app_bytes,keygen_export_ms=key_ms,encap_ms=enc_ms,decap_ms=dec_ms,wall_ms=(time.perf_counter()-started)*1000)

def main():
 rows=[]; st=time.time(); rng=np.random.default_rng(SEED)
 for i,c in enumerate(CASES):
  us=rng.random((TRIALS,c.H,7)); fs=rng.random((TRIALS,c.H))
  for method in ['Guard_tuned','HealPQ_matched']:
   f=np.load(OUT/f'policy_{i}_{method}.npz'); pol=f['policy']; w=f['weights']
   for j in range(TRIALS): rows.append(dict(case=c.name,method=method,trial=j,**trial(c,pol,w,us[j],fs[j])))
  print(c.name,'done',len(rows),flush=True)
 with (OUT/'crypto_replay.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
 report=dict(trials=len(rows),completed=sum(x['success'] for x in rows),equal_on_all_completed=all(x['kem_equal'] for x in rows if x['success']),negative_checks=sum(x['negative_checks'] for x in rows),negative_rejected=sum(x['negative_rejected'] for x in rows),trace_agreement=sum(x['model_agreement'] for x in rows),app_records=sum(x['app_records'] for x in rows),old_key_rejected=sum(x['old_key_rejected'] for x in rows),app_tamper_rejected=sum(x['app_tamper_rejected'] for x in rows),duplicate_receipts=sum(x['duplicates'] for x in rows),data_erasures=sum(x['data_erasures'] for x in rows),ack_erasures=sum(x['ack_erasures'] for x in rows),openssl=cmd('version').stdout.decode().strip(),seed=SEED,trials_per_case_method=TRIALS,elapsed_seconds=time.time()-st)
 (OUT/'crypto_summary.json').write_text(json.dumps(report,indent=2)); print(report,flush=True)
if __name__=='__main__': main()

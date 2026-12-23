"""Paired structural tests, external traffic and unseen scenarios with prefix budgets."""
from external import *
from simulation import simulate,events
from decimal import Decimal
import ctypes as ct
kernel=ct.CDLL(str(ROOT/'source'/'account.so')).replay_prefix
kernel.argtypes=[ct.c_int,ct.c_int,ct.c_int,ct.c_int64]+[ct.c_void_p]*7
kernel.restype=None
SCENARIOS=['Quiet mixture','No replies','Halfway drop','Persistent error','ACK-heavy loss','Stale report','Blackout']
def stress(v,n,seed,kind):
    pick,z,c,ack,got=events(v,n,seed)
    rng=np.random.default_rng(seed+10**7)
    if kind==0:c[:,rng.random(n)<.60,:]=False
    if kind==1:c[:,:,1]=False
    if kind==2:
        c[16:] &= rng.random(c[16:].shape)<.4
        ack[16:] &= rng.random(ack[16:].shape)<.5
        got[16:]=ack[16:]|(rng.random(ack[16:].shape)<.5)
    if kind==3:z[:,rng.random(n)<.2]^=1
    if kind==4:got=ack|(rng.random(ack.shape)<.90)
    if kind==5:z[1:]=z[:-1].copy()
    if kind==6:
        d=np.arange(32)[:,None]-rng.integers(0,25,n)[None,:]
        dead=(d>=0)&(d<8)
        c[dead]=False;ack[dead]=False;got[dead]=False
    return pick,z,c,ack,got

def compare(pair,hist,i,reset,cross=False,raw=False,refund=True):
    pp,ww=pair;pick,*a=hist;n=len(pick)
    assert n%reset==0 and len(ww)==len(pp)
    idx=np.minimum(len(ww)-1,np.searchsorted(np.cumsum(ww),pick)).astype(np.int32)
    buf=np.empty((n,2,8),np.int16)
    wp=int(Decimal(CASES[i].payload)*10**6)
    args=[np.ascontiguousarray(pp,np.uint8),idx]+[np.ascontiguousarray(y,np.uint8) for y in a]+[buf]
    assert all(g.shape==s for g,s in zip(args,[(len(ww),33,13,11,2,2),(n,),(32,n)]+[(32,n,2)]*3+[(n,2,8)]))
    kernel(n,reset,int(refund),wp,*[g.ctypes.data for g in args])
    if cross:np.testing.assert_array_equal(buf[:,0,:7],simulate(pair,hist))
    # Independently check every cumulative prefix of both accounts in each stream.
    prefix=np.cumsum(buf[:,1,1:3].reshape(-1,reset,2),axis=1,dtype=np.int64)
    steps=np.arange(1,reset+1,dtype=np.int64)
    assert np.all(prefix[:,:,0]<=6*steps) and np.all(prefix[:,:,1]*10**6<=wp*steps)
    assert buf[:,:,1].max()<=12 and (buf[:,:,0]==(buf[:,:,4]==11)).all()
    if raw:return buf
    a,b=buf[:,0],buf[:,1]
    pa,aa,wa=a[:,:3].mean(0);pb,ab,wb=b[:,:3].mean(0)
    return dict(n=n,streams=n//reset,p=pa,A=aa,W=wa,P0=(a[:,5]==0).mean(),pCap=pb,ACap=ab,WCap=wb,
             silentCap=(b[:,5]==0).mean(),blocked=b[:,7].mean(),diff=pb-pa,
             over=int(aa>6 or wa>wp/10**6),prefix_over=int(((prefix[:,:,0]>6*steps)|(prefix[:,:,1]*10**6>wp*steps)).sum()),
             wins=int((b[:,0]>a[:,0]).sum()),losses=int((b[:,0]<a[:,0]).sum()))

def pair_scores(pair,hist,i,reset,cross=False):
    u=compare(pair,hist,i,reset,cross)
    v=compare(pair,hist,i,reset,False,False,False)
    for field in ('pCap','ACap','WCap','blocked','prefix_over'):
        u['noRefund_'+field]=v[field]
    return u

def main():
    structural=[];real=[];random=[]
    meta,trace=outside()
    saved=pd.read_csv(RES/'new_shifts.csv')
    for i,case in SCENES:
        pp=policies(case);v=model(CASES[i])
        for j,lab in enumerate(SCENARIOS):
            seed=238001+100*i+j;hist=stress(v,20000,seed,j)
            for name,pair in pp.items():
                u=pair_scores(pair,hist,i,20000,True)
                structural.append(dict(case=case,policy=name,scenario=lab,seed=seed,**u))
        for j,(source,ind) in enumerate(groups(meta)):
            if source=='All':continue
            n=len(ind);seed=342010+i*100+j
            hist=events(v,n*128,seed,np.tile(trace[ind],(128,1,1)))
            for name,pair in pp.items():
                u=pair_scores(pair,hist,i,n,True)
                real.append(dict(case=case,source=source,policy=name,seed=seed,**u))
        for r in saved.query("case==@case and policy=='Refined'").itertuples():
            v0=np.array([r.aGF,r.aGR,r.aPF,r.aPR,r.qGF,r.qGR,r.qPF,r.qPR,r.g,r.r,r.flip])
            seed=7300000+1000*i+r.draw
            hist=events(v0,2048,seed)
            for name,pair in pp.items():
                u=pair_scores(pair,hist,i,2048,r.draw==0)
                random.append(dict(case=case,policy=name,draw=r.draw,seed=seed,**u))
        print('Finished prefix evaluation',case,flush=True)
    for name,rows in [('structural',structural),('external',real),('shifts',random)]:
        write('account_'+name+'.csv',rows)
if __name__=='__main__':main()

"""Protect two training strata relative to the calibrated price incumbent."""
from calibrated import *
NAMES=('PriceReserve','Reserve','Sequence','SafePricing','SafeMarginal','SafeSequence')
opt=ct.CDLL(str(ROOT/'source'/'floor.so')).protected_sweep
opt.argtypes=fn.argtypes
opt.restype=None
class Stratified:
    def __init__(self,vs,train,independent=False):
        active=train.any(axis=(1,2))
        self.share=active.mean();self.vs=np.ascontiguousarray(vs,float)
        if independent:
            a=train[active].mean(axis=0)[None,:,:];prob=[1.]
        else:
            a,n=np.unique(train[active],axis=0,return_counts=True)
            prob=n/n.sum()
        self.m=np.ascontiguousarray(np.concatenate([np.zeros((1,32,2)),a]),float)
        self.freq=np.ascontiguousarray(np.r_[1.,prob],float)
        assert self.m.shape==(len(self.freq),32,2) and self.vs.shape==(5,11)
    def run(self,t,w=None):
        assert t.shape==shape and t.flags.c_contiguous and t.dtype==np.uint8
        assert not np.any(t[~allowed])
        if w is not None:assert w.shape==(7,3) and w.dtype==float and w.flags.c_contiguous
        out=np.zeros((7,3))
        opt(len(self.m),self.vs.ctypes.data,self.m.ctypes.data,self.freq.ctypes.data,
            t.ctypes.data,w.ctypes.data if w is not None else None,out.ctypes.data)
        return out
    def pooled(self,arr):
        return np.concatenate((arr[:5],[(1-self.share)*arr[5]+self.share*arr[6]]))

def master(vals,limit,e,reference):
    x=np.array(vals);y=np.stack([e.pooled(v) for v in x])
    floor=e.pooled(reference)[:,0].min()
    n=len(vals);cols=np.zeros((20,n+1))
    cols[:6,:n]=-y[:,:,0].T
    cols[6:12,:n]=y[:,:,1].T/limit[0];cols[12:18,:n]=y[:,:,2].T/limit[1]
    cols[18:,:n]=-x[:,5:,0].T;cols[18:,-1]=1
    rhs=np.r_[np.repeat(-floor,6),np.ones(12),-reference[5:,0]]
    rhs[[11,17]]=.95
    lp=linprog(np.r_[np.zeros(n),-1.],A_ub=cols,b_ub=rhs,
      A_eq=[np.r_[np.ones(n),0]],b_eq=[1],bounds=[(0,None)]*n+[(None,None)],
      options=dict(primal_feasibility_tolerance=1e-10,dual_feasibility_tolerance=1e-10))
    if not lp.success:raise RuntimeError(lp.message)
    marg=lp.ineqlin.marginals
    u=marg[:18].reshape(3,6).T.copy();u[:,0]*=-1;u[:,1:]/=limit
    # The empirical mean is a known convex combination. Chain its
    # multipliers back to the two latent trajectory groups.
    dual=np.vstack((u[:5],(1-e.share)*u[5],e.share*u[5]))
    dual[5:,0]-=marg[18:]
    assert abs(marg[18:].sum()+1)<1e-7
    return -lp.fun,lp.x[:-1],np.ascontiguousarray(dual)

def optimize(args):
    i,case,method=args
    v=model(CASES[i]);vs=design(v);limit=caps(CASES[i])
    meta,traces=windows(2);train=traces[meta.split=='train']
    active=train.any(axis=(1,2));assert active.sum()==120 and len(train)==250
    obs=Stratified(vs,train);update=Stratified(vs,train,method=='SafeMarginal')
    anchor=read(case+'_PriceReserve')
    ref=sum(w*obs.run(t) for t,w in zip(*anchor));base=obs.pooled(ref)[:,0].min()
    tables=library(case,v,limit,train,False)
    keys=set(t.tobytes() for t in tables);assert all(t.tobytes() in keys for t in anchor[0])
    vals=[obs.run(t) for t in tables]
    u=v.copy();u[:4]=np.tile(train.mean(axis=(0,1)),2)
    zero=v.copy();zero[:4]=0
    price_models=[*vs[:4],zero,u]
    log=[]
    for j in range(17):
        val,w,dual=master(vals,limit,obs,ref)
        log.append(dict(case=case,method=method,round=j,columns=len(vals),support=int((w>1e-12).sum()),
                       gain=val,proposals=6*j,anchor_min=base))
        assert val>=-1e-8
        if j==16:break
        for l,k in enumerate(np.argsort(-w,kind='stable')[:6]):
            if method=='SafePricing':
                t=idle.copy()
                call(price_models[l],t,-dual[:,1:].sum(axis=0)/dual[:,0].sum())
            else:
                t=tables[k].copy()
                for _ in range(2):update.run(t,dual)
            key=t.tobytes()
            if key in keys:continue
            r=obs.run(t)
            if method=='SafeSequence':assert np.sum((r-vals[k])*dual)>=-1e-9
            vals.append(r);keys.add(key);tables.append(t)
    pair=compact(tables,w)
    save(name(case,method,95),pair)
    r=np.einsum('i,ijk->jk',w,np.array(vals))
    raw=replay(v,pair,train)[:,:3]
    cross=np.vstack((performance(pair,vs)[:,:3],raw[~active].mean(0),raw[active].mean(0)))
    np.testing.assert_allclose(r,cross,rtol=1e-9,atol=1e-9)
    pooled=obs.pooled(cross)
    assert pooled[:,0].min()>=base-1e-8
    assert (pooled[:5,1:]<=limit+1e-6).all() and (pooled[5,1:]<=limit*.95+1e-6).all()
    assert abs((r[5:,0]-ref[5:,0]).min()-val)<1e-8
    rows=[dict(case=case,method=method,model=tag,p=p,A=a,W=b,ref_p=rp,gain=p-rp) for tag,(p,a,b),rp in
      zip(['0','1','2','3','4','pooled','quiet','active'],np.vstack((pooled,r[5:])),np.r_[obs.pooled(ref)[:,0],ref[5:,0]])]
    print(case,method,round(val,7),len(vals),flush=True)
    return log,rows
def main():
    jobs=[(i,c,m) for i,c in CASES_USED for m in NAMES[3:]]
    with ProcessPoolExecutor(max_workers=int(os.environ.get('WORKERS',4))) as ex:
        out=list(ex.map(optimize,jobs))
    write('floor_search.csv',[r for l,_ in out for r in l])
    write('floor_train.csv',[r for _,d in out for r in d])
if __name__=='__main__':main()

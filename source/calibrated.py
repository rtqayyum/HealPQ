"""Matched-data comparison, training only. Never reads any holdout inputs."""
from traces import *
from experiments import uniq
import time
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

fn=ct.CDLL(str(ROOT/'source'/'sequence.so')).sweep
fn.argtypes=[ct.c_int]+[ct.c_void_p]*6
fn.restype=None
METHODS=('PriceReserve','Reserve','Pricing','Marginal','Sequence')
CASES_USED=((1,'Sparse'),(4,'Reverse'))
RATES=(95,80,100)
def name(case,method,rate):return f'challenge_{case}_{rate}_{method}'
class Evaluation:
    def __init__(self,vs,trace,marginal=False):
        self.vs=np.ascontiguousarray(vs,float)
        if marginal:self.m=trace.mean(axis=0)[None,:,:];self.freq=np.ones(1)
        else:
            self.m,cnt=np.unique(trace,axis=0,return_counts=True)
            self.freq=cnt/len(trace)
        self.m=np.ascontiguousarray(self.m,float)
        assert self.vs.shape==(5,11) and self.m.shape==(len(self.freq),32,2)
    def run(self,table,w=None):
        assert table.shape==shape and table.dtype==np.uint8 and table.flags.c_contiguous
        assert not np.any(table[~allowed])
        r=np.zeros((6,3))
        if w is not None:assert w.shape==(6,3) and w.flags.c_contiguous and w.dtype==float
        fn(len(self.m),self.vs.ctypes.data,self.m.ctypes.data,self.freq.ctypes.data,
           table.ctypes.data,w.ctypes.data if w is not None else None,r.ctypes.data)
        return r

def fit(vals,limit,rate):
    m=np.array(vals).transpose(1,0,2);n=len(vals)
    cols=np.zeros((18,n+1))
    cols[:6,:n]=-m[:,:,0];cols[:6,-1]=1
    cols[6:12,:n]=m[:,:,1]/limit[0];cols[12:,:n]=m[:,:,2]/limit[1]
    bounds=np.repeat([0.,1.,1.],6);bounds[[11,17]]=rate/100
    sol=linprog(np.r_[np.zeros(n),-1.],A_ub=cols,b_ub=bounds,
        A_eq=[np.r_[np.ones(n),0]],b_eq=[1],bounds=(0,None),
        options=dict(primal_feasibility_tolerance=1e-10,dual_feasibility_tolerance=1e-10))
    if not sol.success:raise RuntimeError(sol.message)
    w=sol.ineqlin.marginals.reshape(3,6).T.copy()
    w[:,0]*=-1;w[:,1:]/=limit
    assert abs(w[:,0].sum()-1)<1e-7 and np.max(w[:,1:])<1e-9
    return -sol.fun,sol.x[:-1],w

def library(case,v,limit,train,extra):
    seeds=[idle]
    for m in ['RobustGuard','Nominal','FrozenGuard','PricePool']+(['Projected','Strict','Refined'] if extra else []):
        seeds.extend(read(case+'_'+m)[0])
    for rates in [np.zeros(2),train.mean(axis=(0,1))]:
        u=v.copy();u[:4]=np.tile(rates,2)
        seeds.extend(run_nom(u,limit)[3])
    return uniq(seeds)

def run(args):
    i,case,rate,method=args
    meta,traces=windows(2)
    train=traces[meta.split=='train'];assert len(train)==250
    v=model(CASES[i]);vs=design(v);limit=caps(CASES[i])
    oracle=Evaluation(vs,train);update=Evaluation(vs,train,method=='Marginal')
    tables=library(case,v,limit,train,method=='Reserve')
    keys=set(t.tobytes() for t in tables)
    vals=[oracle.run(t) for t in tables]
    u=v.copy();u[:4]=np.tile(train.mean(axis=(0,1)),2)
    zero=v.copy();zero[:4]=0
    price_models=[*vs[:4],zero,u]
    log=[];sweeps=0;mindelta=0.
    start=time.process_time()
    steps=16 if method in METHODS[2:] else 0
    for j in range(steps+1):
        val,w,dual=fit(vals,limit,rate)
        log.append(dict(case=case,rate=rate,method=method,round=j,columns=len(tables),minimum=val,
                        support=int((w>1e-12).sum()),proposals=6*j,sweeps=sweeps))
        if j==steps:break
        # Tie-break by insertion order. All six seeds predate this round.
        idx=np.argsort(-w,kind='stable')[:6]
        for l,k in enumerate(idx):
            if method=='Pricing':
                t=idle.copy();call(price_models[l],t,-dual[:,1:].sum(axis=0))
            else:
                t=tables[k].copy()
                for step in range(2):
                    before=update.run(t,dual);sweeps+=1
                    if method=='Sequence' and step==0:original=before
            key=t.tobytes()
            if method=='Sequence':
                now=oracle.run(t)
                delta=float(((now-original)*dual).sum())
                mindelta=min(mindelta,delta)
                assert delta>=-1e-9,delta
            if key in keys:continue
            vals.append(now if method=='Sequence' else oracle.run(t))
            keys.add(key);tables.append(t)
    elapsed=time.process_time()-start
    pair=compact(tables,w);save(name(case,method,rate),pair)
    # Independent recurrences, including ordinary design models and empirical masks.
    exact=np.vstack([performance(pair,vs)[:,:3],replay(v,pair,train).mean(0)[:3]])
    pred=np.einsum('i,ijk->jk',w,np.array(vals))
    np.testing.assert_allclose(exact,pred,rtol=1e-9,atol=1e-9)
    np.testing.assert_allclose(exact[:,0].min(),val,atol=1e-9)
    bound=np.tile(limit,(6,1));bound[5]*=rate/100
    assert (exact[:,1:]<=bound+1e-6).all()
    if rate==95 and steps==0:
        legacy=read(case+'_'+method)
        for a,b in zip(legacy,pair):np.testing.assert_allclose(a,b,rtol=1e-8,atol=1e-8)
    stats=[dict(case=case,rate=rate,method=method,model=j,p=r[0],A=r[1],W=r[2],
                Acap=bound[j,0],Wcap=bound[j,1]) for j,r in enumerate(exact)]
    print(case,rate,method,round(val,7),len(tables),round(elapsed,2),flush=True)
    return log,stats,dict(case=case,rate=rate,method=method,cpu_seconds=elapsed,
           smallest_improvement_including_zero=mindelta)
def main():
    jobs=[(i,c,s,m) for s in RATES for i,c in CASES_USED for m in METHODS]
    with ProcessPoolExecutor(max_workers=int(os.environ.get('WORKERS',4))) as ex:
        runs=list(ex.map(run,jobs))
    write('challenge_search.csv',[r for a,b,c in runs for r in a])
    write('challenge_train.csv',[r for a,b,c in runs for r in b])
    write('challenge_timing.csv',[c for a,b,c in runs])
    with (RES/'challenge_policy.sha256').open('w') as f:
        for i,c,s,m in jobs:
            p=RES/(name(c,m,s)+'.npz')
            f.write(f'{sha256(p.read_bytes()).hexdigest()}  results/{p.name}\n')
if __name__=='__main__':main()

"""Pre-evaluation control using only earlier calibration data and unrefined policy families."""
from traces import *
from experiments import uniq

def main():
    rows=[];details=[];daily=[]
    meta,traces=windows(2)
    train=traces[meta.split=='train']
    for idx,case in [(1,'Sparse'),(4,'Reverse')]:
        v=model(CASES[idx]);vs=design(v);limit=caps(CASES[idx])
        policies=['RobustGuard','Nominal','FrozenGuard','PricePool']
        seed=[idle]
        for name in policies:
            seed.extend(read(case+'_'+name)[0])
        seed=uniq(seed)
        candidates=seed.copy()
        for rates in [np.zeros(2),train.mean(axis=(0,1))]:
            u=v.copy();u[:4]=np.tile(rates,2)
            candidates.extend(run_nom(u,limit)[3])
        candidates=uniq(candidates)
        vals=np.array([[*performance(([t],[1.]),vs)[:,:3],replay(v,([t],[1.]),train).mean(0)[:3]] for t in candidates])
        def fit(k,safety):
            # Final row: empirical mean across January episodes with nominal delivery.
            mat=vals[:k].transpose(1,0,2)
            a=np.zeros((18,k+1));a[:6,:k]=-mat[:,:,0];a[:6,-1]=1
            a[6:12,:k]=mat[:,:,1]/limit[0];a[12:,:k]=mat[:,:,2]/limit[1]
            bounds=np.repeat([0.,1.,1.],6);bounds[[11,17]]=safety
            sol=linprog(np.r_[np.zeros(k),-1],A_ub=a,b_ub=bounds,A_eq=[np.r_[np.ones(k),0]],b_eq=[1],bounds=(0,None),
                         options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
            assert sol.success
            return compact(candidates[:k],sol.x[:-1])

        pair=fit(len(candidates),.95)
        save(case+'_PriceReserve',pair)
        rows.append(dict(case=case,library=len(candidates),support=len(pair[1]),trainp=replay(v,pair,train).mean(0)[0],
                         designmin=performance(pair,vs)[:,0].min()))
    write('price_reserve_fit.csv',rows)
if __name__=='__main__':main()

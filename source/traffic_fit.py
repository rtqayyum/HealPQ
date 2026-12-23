"""Exploratory calibration after observing the frozen transfer experiment."""
from traces import *
from experiments import uniq

def main():
    rows=[];details=[];daily=[]
    meta,traces=windows(2)
    train=traces[meta.split=='train'];test=traces[meta.split=='test']
    for idx,case in [(1,'Sparse'),(4,'Reverse')]:
        v=model(CASES[idx]);vs=design(v);limit=caps(CASES[idx])
        policies=['RobustGuard','Nominal','FrozenGuard','PricePool','Projected','Strict','Refined']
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
        for method,k,safety in [('Reweight',len(seed),1.),('Expanded',len(candidates),1.),('Reserve',len(candidates),.95)]:
            pair=fit(k,safety)
            save(case+'_'+method,pair)
            a=replay(v,pair,train).mean(0);hold=replay(v,pair,test)
            d=performance(pair,vs);b=hold.mean(0)
            assert max(d[:,1]-6)<1e-6 and max(d[:,2]-limit[1])<1e-4
            rows.append(dict(case=case,policy=method,library=k,support=len(pair[1]),designmin=d[:,0].min(),
                 trainp=a[0],trainA=a[1],trainW=a[2],p=b[0],A=b[1],W=b[2],nosend=1-b[4]))
            for j,z in zip(meta[meta.split=='test'].itertuples(),hold):
                details.append(dict(case=case,policy=method,date=j.date,key=j.key,p=z[0],A=z[1],W=z[2]))
            for date in sorted(meta[meta.split=='test'].date.unique()):
                u=hold[meta[meta.split=='test'].date.to_numpy()==date].mean(0)
                daily.append(dict(case=case,policy=method,date=date,p=u[0],A=u[1],W=u[2]))
    write('adaptation.csv',rows);write('adaptation_episodes.csv',details);write('adaptation_days.csv',daily)
if __name__=='__main__':main()

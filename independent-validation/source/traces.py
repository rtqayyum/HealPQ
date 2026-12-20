"""Real address timing, with emulated regime and delivery. No message bodies."""
from core import *
import pandas as pd
from collections import defaultdict

def windows(width):
    if not (ROOT/'data/addresses.csv').is_file():
        from published import load
        return load('ubuntu',width)
    days=pd.read_csv(ROOT/'data/addresses.csv')
    # One trigger per day and unordered dyad, no future activity filter.
    prior=set(days[days.date<'2024/02/01'].dyad)
    result=[];traces=[]
    for (date,key),g in days.groupby(['date','dyad'],sort=True):
        start=int(g.minute.iloc[0])+1
        if start+32*width>1440:continue
        part='train' if date<'2024/02/01' else ('seen' if key in prior else 'test')
        a=np.zeros((32,2),bool)
        for _,row in g.iterrows():
            slot=(row.minute-start)//width
            if 0<=slot<32:a[slot,int(row.side!=g.side.iloc[0])]=True
        result.append(dict(date=date,key=key,start=start,split=part,f=int(a[:,0].sum()),r=int(a[:,1].sum())))
        traces.append(a)
    return pd.DataFrame(result),np.stack(traces)

def table_replay(v,pol,trace):
    # Forward mass for every pre-observation state. Carrier is fixed by trace.
    n=len(trace);g,r=v[8:10]
    T=np.array([[1-g,g],[r,1-r]])
    direction=((np.arange(11)>=5)&(np.arange(11)<10)).astype(int)
    q=v[4:8].reshape(2,2).T[direction]
    mass=np.zeros((n,13,11,2))
    mass[:,12,0]=[r/(g+r),g/(g+r)]
    # Also track paths with no prior transmission.
    none=mass[:,12,0].copy()
    scores=np.zeros((n,5))
    for t in range(32):
        pc=trace[:,t,direction][:,None,:,None]
        tab=pol[32-t]
        sent=np.where(pc,tab[None,:,:,:,1],tab[None,:,:,:,0])
        alive=(np.arange(11)>=11-(32-t))[None,None,:,None]
        sent=sent*alive
        none=(none*(1-sent[:,12,0]))@T
        stand=(~pc)*sent*mass
        pig=pc*sent*mass
        wait=mass*(1-sent)
        scores[:,1]+=stand.sum((1,2,3))
        scores[:,2]+=((stand+pig)*(328+24*q)).sum((1,2,3))
        shifted=pig+np.roll(stand,-1,axis=1)
        success=shifted*q
        # Consume terminal success without returning it to the live pool.
        prob=success[:,:,10,:].sum((1,2))
        scores[:,0]+=prob
        scores[:,3]+=(31-t)*prob
        nxt=wait+shifted*(1-q)
        nxt[:,:,1:]+=success[:,:,:-1]
        mass=nxt@T
    scores[:,4]=1-none.sum(axis=1)
    assert np.allclose(mass.sum((1,2,3))+scores[:,0],1)
    assert np.all(scores[:,0]<=scores[:,4]+1e-9)
    return scores

def replay(v,pair,trace):
    # Reuse distinct binary activity strings without changing episode weights.
    unique,inv=np.unique(trace,axis=0,return_inverse=True)
    m=sum(w*table_replay(v,p,unique) for p,w in zip(*pair))
    return m[inv.ravel()]

def main():
    output=[];episodes=[];boot=[]
    for width in [1,2,5]:
        meta,trace=windows(width)
        train=(meta.split=='train').values;test=(meta.split=='test').values
        print(width,len(meta),meta.groupby('split')[['f','r']].agg(['size','mean','sum']))
        meta.to_csv(RES/f'windows_{width}.csv',index=False)
        for idx,case in [(1,'Sparse'),(4,'Reverse')]:
            model0=model(CASES[idx]);limit=caps(CASES[idx]);runs={}
            for method in ['Nominal','FrozenGuard','RobustGuard','PricePool','Refined','Projected','Matched','Union']:
                y=replay(model0,read(case+'_'+method),trace)
                mu=y[train].mean(axis=0)
                # One cost throttle per case/method, fitted on January only.
                # The leftover mass goes to idle, with no credit for silent epochs.
                alpha=min(1.,limit[0]/mu[1],limit[1]/mu[2])
                for group,msk in [('January',train),('LaterUnseen',test)]:
                    r=y[msk].mean(axis=0)
                    output.append(dict(width=width,case=case,policy=method,group=group,n=sum(msk),
                         p=r[0],A=r[1],W=r[2],nosend=1-r[4],alpha=alpha,scaled_p=alpha*r[0],
                         scaled_A=alpha*r[1],scaled_W=alpha*r[2],scaled_nosend=1-alpha*r[4]))
                if width==2:
                    for row,vals in zip(meta.itertuples(),y):
                        episodes.append(dict(date=row.date,key=row.key,split=row.split,case=case,policy=method,
                             p=vals[0],A=vals[1],W=vals[2],T=32-vals[3],nosend=1-vals[4]))
                    runs[method]=y[test,0]*alpha
            if width==2:
                # Resample whole dates together and preserve episode weighting.
                keys=meta[test].date.to_numpy();dates=np.unique(keys)
                rng=np.random.default_rng(892)
                indices=rng.integers(len(dates),size=(10000,len(dates)))
                for method in ['Nominal','RobustGuard','PricePool','Projected','Matched','Union']:
                    diff=runs['Refined']-runs[method]
                    sums=np.array([sum(diff[keys==d]) for d in dates])
                    counts=np.array([sum(keys==d) for d in dates])
                    dist=sums[indices].sum(axis=1)/counts[indices].sum(axis=1)
                    lo,hi=np.quantile(dist,[.025,.975])
                    boot.append(dict(case=case,comp=method,days=len(dates),difference=diff.mean(),lo=lo,hi=hi))
    write('traffic.csv',output);write('traffic_per_window.csv',episodes);write('traffic_bootstrap.csv',boot)
if __name__=='__main__':main()

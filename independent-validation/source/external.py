"""External carrier validation. All scoring functions use fixed stored policies."""
from traces import *
from scipy.stats import qmc

EXT=ROOT/'data'/'external'
SCENES=[(1,'Sparse'),(4,'Reverse')]
METHODS=['RobustGuard','PricePool','Projected','Refined','Strict','PriceReserve','Reserve']
def policies(case):
    return {m:read(case+'_'+m) for m in METHODS}

def outside(width=2,prior=False,folder=EXT):
    if not (folder/'events.csv').is_file():
        from published import load
        return load(folder.name,width,prior)
    records=pd.read_csv(folder/'events.csv')
    if prior: records=records[records.target_previously_posted==1]
    meta=[];masks=[]
    for (source,date,key),r in records.groupby(['source','date','pair'],sort=True):
        start=int(r.minute.iloc[0])+1
        if start+32*width>1440:continue
        mask=np.zeros((32,2),bool)
        for x in r.itertuples():
            i=(x.minute-start)//width
            if 0<=i<32:mask[i,int(x.side!=r.side.iloc[0])]=True
        meta.append(dict(source=source,date=date,key=key,start=start,fwd=mask[:,0].sum(),rev=mask[:,1].sum()))
        masks.append(mask)
    meta=pd.DataFrame(meta)
    order=meta.sort_values(['source','date','start','key']).index
    return meta.loc[order].reset_index(drop=True),np.array(masks)[order]

def groups(meta):
    for src,m in meta.groupby('source'):
        yield src,m.index.to_numpy()
    yield 'All',meta.index.to_numpy()

def boot(meta,vals,case,src,idx):
    dates=meta.date.to_numpy()[idx]
    order=np.unique(dates)
    ids=pd.Categorical(dates,categories=order).codes
    weights=np.bincount(ids)
    if len(order)>=5:
        pick=np.random.default_rng(444301).integers(len(order),size=(10000,len(order)))
        totals=weights[pick].sum(1)
    for method,baseline in [('Refined','RobustGuard'),('Refined','PricePool'),('Reserve','Refined'),('Reserve','PricePool'),('Reserve','PriceReserve')]:
        v=vals[method][idx,:3];b=vals[baseline][idx,:3]
        delta=v-b
        # Retrospective idle scaling to the smaller mean spend in each dimension.
        top=np.minimum(v.mean(0)[1:],b.mean(0)[1:])
        rv=min([1]+[lim/c for lim,c in zip(top,v.mean(0)[1:]) if c])
        rb=min([1]+[lim/c for lim,c in zip(top,b.mean(0)[1:]) if c])
        lo=hi=np.nan
        if len(order)>=5:
            sums=np.bincount(ids,weights=delta[:,0])
            lo,hi=np.quantile(sums[pick].sum(1)/totals,[.025,.975])
        yield dict(case=case,source=src,method=method,base=baseline,n=len(idx),dates=len(order),
                   diff=delta.mean(0)[0],lo=lo,hi=hi,deltaA=delta.mean(0)[1],deltaW=delta.mean(0)[2],
                   rho=rv,rhoBase=rb,equalized=rv*v[:,0].mean()-rb*b[:,0].mean())

def external():
    summary=[];per=[];diff=[];days=[]
    for width,prior in [(2,False),(1,False),(5,False),(2,True)]:
        meta,mask=outside(width,prior)
        primary=width==2 and not prior
        if primary:meta.to_csv(RES/'external_windows.csv',index=False)
        for i,case in SCENES:
            v=model(CASES[i]);lim=caps(CASES[i])
            vals={name:replay(v,pair,mask) for name,pair in policies(case).items()}
            for src,k in groups(meta):
                if primary:diff.extend(boot(meta,vals,case,src,k))
                for name,x in vals.items():
                    p,a,w,t,b=x[k].mean(0)
                    summary.append(dict(width=width,prior=int(prior),case=case,policy=name,source=src,n=len(k),
                             dates=meta.date.iloc[k].nunique(),p=p,A=a,W=w,T=32-t,silent=1-b,
                             over=int(a>lim[0]+1e-6 or w>lim[1]+1e-4)))
            if primary:
                for name,x in vals.items():
                    for j,r in enumerate(meta.itertuples()):
                        p,a,w,t,b=x[j]
                        per.append(dict(case=case,policy=name,source=r.source,date=r.date,key=r.key,p=p,A=a,W=w,T=32-t,silent=1-b))
                    for (src,date),g in meta.groupby(['source','date']):
                        p,a,w,t,b=x[g.index].mean(0)
                        days.append(dict(case=case,policy=name,source=src,date=date,n=len(g),p=p,A=a,W=w,
                                         over=int(a>lim[0]+1e-6 or w>lim[1]+1e-4)))
        print('carrier validation',width,prior,len(meta),flush=True)
    for key,rows in [('external_summary',summary),('external_per_window',per),('external_contrasts',diff),('external_daily',days)]:
        write(key+'.csv',rows)

def unseen():
    rows=[];report=[]
    for i,case in SCENES:
        lim=caps(CASES[i]);v=model(CASES[i]);seed=911230+i
        u=qmc.LatinHypercube(11,seed=seed).random(256)
        vs=np.clip(v*(np.r_[np.full(4,.50),np.full(4,.70),.65,.30,0]+u*np.r_[np.full(4,.85),np.full(4,.34),1.1,1.1,0]),0,1)
        vs[:,-1]=u[:,-1]*.25
        previously=pd.read_csv(RES/'holdout.csv').query("case==@case and policy=='Refined'")
        old=np.vstack([design(v),previously[['param%d'%q for q in range(11)]].values])
        assert not np.isclose(vs[:,None,:],old[None,:,:]).all(axis=2).any()
        for name,pair in policies(case).items():
            x=performance(pair,vs)
            overflow=(x[:,1]>lim[0]+1e-6)|(x[:,2]>lim[1]+1e-4)
            for j,(p,a,w,t,b) in enumerate(x):
                rows.append(dict(case=case,policy=name,seed=seed,draw=j,p=p,A=a,W=w,T=32-t,silent=1-b,over=int(overflow[j]),
                     **dict(zip('aGF aGR aPF aPR qGF qGR qPF qPR g r flip'.split(),vs[j]))))
            report.append(dict(case=case,policy=name,n=len(x),mean=x[:,0].mean(),median=np.median(x[:,0]),
                         minimum=x[:,0].min(),q05=np.quantile(x[:,0],.05),over=int(overflow.sum()),
                         attempt_over=int((x[:,1]>lim[0]+1e-6).sum()),bytes_over=int((x[:,2]>lim[1]+1e-4).sum()),
                         maxA=x[:,1].max(),maxW=x[:,2].max()))
    write('new_shifts.csv',rows);write('new_shifts_summary.csv',report)

def measured_blocks():
    d=pd.read_csv(EXT/'roaming.csv')
    assert (d.lost.sum(),d.total.sum())==(1494,63964)
    d=d[(d.end-d.start).round(6)==1]
    assert len(d)==101 and np.array_equal(d.start,np.arange(101))
    loss=(d.lost/d.total).values
    return loss[:96].reshape(3,32)

def wifitable(p,trace,loss):
    # Physical loss counts do not reveal a data/ACK pair. Independent legs are a model.
    n=len(trace);mass=np.zeros((n,13,11))
    mass[:,12,0]=1
    scores=np.zeros((n,3));dirs=((np.arange(11)>=5)&(np.arange(11)<10)).astype(int)
    for t,l in enumerate(loss):
        y=int(t>0 and loss[t-1]>.05)
        g=1-l;q=g*g
        c=trace[:,t,dirs][:,None,:]
        tab=p[32-t,:,:,y,:]
        active=np.arange(11)>=11-(32-t)
        send=np.where(c,tab[None,:,:,1],tab[None,:,:,0])*active
        charge=mass*send*(~c)
        scores[:,1]+=charge.sum((1,2))
        scores[:,2]+=(304+48*g)*(mass*send).sum((1,2))
        shifted=mass*send*c+np.roll(charge,-1,axis=1)
        scores[:,0]+=q*shifted[:,:,10].sum(1)
        nxt=(1-send)*mass+(1-q)*shifted
        nxt[:,:,1:]+=q*shifted[:,:,:-1]
        mass=nxt
    np.testing.assert_allclose(mass.sum((1,2))+scores[:,0],1,atol=1e-10)
    return scores

def wifi():
    meta,mask=outside()
    patterns,idx=np.unique(mask,axis=0,return_inverse=True)
    rows=[]
    for i,case in SCENES:
        for name,(tables,theta) in policies(case).items():
            for b,loss in enumerate(measured_blocks()):
                val=sum(w*wifitable(p,patterns,loss) for p,w in zip(tables,theta))[idx.ravel()]
                for src,k in groups(meta):
                    p,a,w=val[k].mean(0)
                    rows.append(dict(case=case,policy=name,block=b,source=src,n=len(k),p=p,A=a,W=w,
                                     over=int(a>6+1e-6 or w>caps(CASES[i])[1]+1e-4)))
    write('external_wifi.csv',rows)

if __name__=='__main__':
    unseen()
    external()
    wifi()

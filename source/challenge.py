"""Evaluate frozen policies. Only the file calibrated.py fits schedules."""
from calibrated import *
from protected import NAMES
from external import outside,groups
from deployment import compare,events
import socket
from loopback import trial
from reserve import Account

SECOND='--floor' in sys.argv
PREFIX='floor' if SECOND else 'challenge'
DATA=ROOT/'data'/PREFIX
if SECOND:
    METHODS=NAMES
    RATES=(95,)
SEED=920128 if SECOND else 920127
TAIL=.05/(4*(len(METHODS)-1))
TARGET=METHODS[-1]
def pairs(case,rate):
    return {m:read(name(case,m,rate)) for m in METHODS}

def scale(u,v):
    # Diagnostic idle mixing, down to both componentwise smaller mean ceilings.
    budget=np.minimum(u[...,1:3],v[...,1:3])
    def throttle(t):
        ratio=np.divide(budget,t[...,1:3],out=np.ones_like(budget),where=t[...,1:3]>0)
        return ratio.min(axis=-1)
    a=throttle(u);b=throttle(v)
    return a,b,a*u[...,0]-b*v[...,0]

def bootstrap(case,meta,metrics):
    # One set of paired calendar-date draws for all methods, channels and cases.
    days,ii=np.unique(meta.date,return_inverse=True)
    ii=ii.ravel();n=np.bincount(ii)
    draws=np.random.default_rng(SEED).integers(len(days),size=(50000,len(days)))
    samples=np.zeros((len(draws),len(days)),dtype=np.int32)
    np.add.at(samples,(np.arange(len(draws))[:,None],draws),1)
    denominator=samples@n
    def byday(v):
        d=np.zeros((len(days),3));np.add.at(d,ii,v[:,:3])
        return d
    sums={m:byday(x) for m,x in metrics.items()}
    dist={m:samples@d/denominator[:,None] for m,d in sums.items()}
    for rival in METHODS[:-1]:
        a=metrics[TARGET];b=metrics[rival]
        u=a.mean(axis=0);v=b.mean(axis=0)
        boot=dist[TARGET][:,0]-dist[rival][:,0]
        lo,hi,adjlo,adjhi=np.quantile(boot,[.025,.975,TAIL,1-TAIL])
        fa,fb,scaled=scale(u,v)
        _,_,scaledboot=scale(dist[TARGET],dist[rival])
        slo,shi=np.quantile(scaledboot,[.025,.975])
        daily=(sums[TARGET][:,0]-sums[rival][:,0])/n
        jack=(len(ii)*(u[0]-v[0])-daily*n)/(len(ii)-n)
        yield dict(case=case,base=rival,n=len(ii),days=len(days),delta=u[0]-v[0],lo=lo,hi=hi,
           adjlow=adjlo,adjhigh=adjhi,deltaA=u[1]-v[1],deltaW=u[2]-v[2],scaleSeq=fa,scaleBase=fb,
           scaled=scaled,scaledLo=slo,scaledHi=shi,days_positive=(daily>1e-10).sum(),
           days_negative=(daily< -1e-10).sum(),mean_daily=daily.mean(),omit_min=jack.min(),omit_max=jack.max())

def replay_all():
    summary=[];contrasts=[];details=[];counts=[]
    for width,prior in [(2,False),(1,False),(5,False),(2,True)]:
        meta,trace=outside(width,prior,DATA)
        primary=width==2 and not prior
        if primary:meta.to_csv(RES/(PREFIX+'_windows.csv'),index=False)
        for source,ids in groups(meta):
            m=meta.iloc[ids]
            counts.append(dict(width=width,prior=int(prior),source=source,n=len(m),dates=m.date.nunique(),
                quiet=(m.fwd+m.rev==0).sum(),no_reply=(m.rev==0).sum(),forward=m.fwd.sum(),reverse=m.rev.sum()))
        for rate in (RATES if primary else [95]):
            for i,case in CASES_USED:
                v=model(CASES[i]);limit=caps(CASES[i])
                values={m:replay(v,p,trace) for m,p in pairs(case,rate).items()}
                for s,k in groups(meta):
                    for m,a in values.items():
                        p,A,W,T,sent=a[k].mean(axis=0)
                        summary.append(dict(width=width,prior=int(prior),rate=rate,case=case,method=m,
                            source=s,n=len(k),p=p,A=A,W=W,T=32-T,silent=1-sent,
                            over=int((A>limit[0]+1e-6) or (W>limit[1]+1e-4))))
                if primary and rate==95:
                    contrasts.extend(bootstrap(case,meta,values))
                    for m,a in values.items():
                        for j,(p,A,W,T,sent) in enumerate(a):
                            details.append(dict(case=case,method=m,window=j,p=p,A=A,W=W,T=32-T,silent=1-sent))
                print(width,prior,rate,case,len(meta),flush=True)
    for f,x in [('replay',summary),('contrasts',contrasts),('details',details),('counts',counts)]:
        write(PREFIX+'_'+f+'.csv',x)

def hold_shifts():
    # Secondary diagnostic. These shifts have already appeared in the paper.
    grid=pd.read_csv(RES/'new_shifts.csv')
    rows=[]
    for i,case in CASES_USED:
        lim=caps(CASES[i])
        points=grid.query("policy=='Refined' and case==@case").sort_values('draw')
        v=points['aGF aGR aPF aPR qGF qGR qPF qPR g r flip'.split()].to_numpy()
        v=np.ascontiguousarray(v,dtype=float);assert v.shape==(256,11)
        for m,pair in pairs(case,95).items():
            a=performance(pair,v)
            for j,(p,A,W,T,sent) in enumerate(a):
                rows.append(dict(case=case,method=m,draw=j,p=p,A=A,W=W,
                    over=int(A>lim[0]+1e-6 or W>lim[1]+1e-4)))
    write(PREFIX+'_shifts.csv',rows)

def serial():
    meta,trace=outside(2,False,DATA);summary=[];detail=[];exchanges=[]
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as a,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as b:
        for x in (a,b):x.bind(('127.0.0.1',0));x.settimeout(2)
        for i,case in CASES_USED:
            for j,(source,ids) in enumerate(groups(meta)):
                if source=='All':continue
                n=len(ids);seed=(8409100 if SECOND else 8309100)+100*i+j
                hist=events(model(CASES[i]),n*128,seed,np.tile(trace[ids],(128,1,1)))
                for method,pair in pairs(case,95).items():
                    raw=compare(pair,hist,i,n,True,True,False)
                    # One complete no-refund stream per source is run through
                    # the actual ML-KEM/UDP harness using precisely the same events.
                    bank=Account(6,CASES[i].payload,False)
                    for k,w in enumerate(ids):
                        bank.start();line=trial(pair,hist,k,[a,b],bank)
                        assert line==raw[k,1,:7].tolist()
                        exchanges.append(dict(case=case,method=method,source=source,window=w,seed=seed,
                            **dict(zip(['complete','attempts','bytes','capped','progress','frames','duplicates'],line))))
                    sim=raw.reshape(128,n,2,8)
                    for stream,d in enumerate(sim):
                        u=d[:,1,:]
                        detail.append(dict(case=case,method=method,source=source,stream=stream,n=n,
                                      seed=seed,wins=u[:,0].sum(),attempts=u[:,1].sum(),wire=u[:,2].sum()))
                    u=raw[:,1,:]
                    summary.append(dict(case=case,method=method,source=source,n=n*128,seed=seed,
                        p=raw[:,0,0].mean(),pCap=u[:,0].mean(),ACap=u[:,1].mean(),WCap=u[:,2].mean(),
                        blocked=u[:,7].mean(),no_send=(u[:,5]==0).mean()))
                print('Serial and UDP checks',case,source,n,flush=True)
    write(PREFIX+'_account.csv',summary)
    write(PREFIX+'_streams.csv',detail)
    write(PREFIX+'_udp.csv',exchanges)
def report():
    windows=pd.read_csv(RES/(PREFIX+'_windows.csv'))
    results=pd.read_csv(RES/(PREFIX+'_details.csv'))
    tags=np.where(windows.fwd+windows.rev==0,'quiet','active')
    results['stratum']=tags[results.window]
    out=results.groupby(['case','method','stratum']).agg(n=('window','size'),p=('p','mean'),
            A=('A','mean'),W=('W','mean'),silent=('silent','mean')).reset_index()
    out.to_csv(RES/(PREFIX+'_strata.csv'),index=False)
    ledger=pd.read_csv(RES/(PREFIX+'_streams.csv'))
    r=ledger.groupby(['case','method','stream'])[['wins','n','attempts','wire']].sum().reset_index()
    summary=[]
    for case,a in r.groupby('case'):
        prop=a.pivot(index='stream',columns='method',values='wins')/len(windows)
        for m,g in a.groupby('method'):
            d=prop[TARGET]-prop[m]
            summary.append(dict(case=case,method=m,n=g.n.sum(),p=prop[m].mean(),
                A=g.attempts.sum()/g.n.sum(),W=g.wire.sum()/g.n.sum(),
                difference=d.mean(),mcse=d.std(ddof=1)/np.sqrt(len(d))))
    write(PREFIX+'_ledger.csv',summary)

def main():
    replay_all();hold_shifts();serial();report()
if __name__=='__main__':main()

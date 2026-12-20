"""Paired exogenous histories for verification. No physical losses are inferred."""
from core import *
from scipy.stats import binomtest

def events(v,n,seed,trace=None):
    rng=np.random.default_rng(seed)
    choose=rng.random(n)
    z=np.empty((32,n),np.int8)
    z[0]=rng.random(n)<v[8]/(v[8]+v[9])
    for t in range(31):
        z[t+1]=rng.random(n)<np.where(z[t]==0,v[8],1-v[9])
    y=z^(rng.random(z.shape)<v[-1])
    k=z[:,:,None]*2+np.arange(2)
    carrier=rng.random(k.shape)<v[k] if trace is None else trace.transpose(1,0,2)
    ack=rng.random(k.shape)<v[4+k]
    arrived=ack|(rng.random(k.shape)<.5)
    return choose,y,carrier,ack,arrived

def simulate(pair,history):
    choose,y,carrier,ack,arrived=history
    tables,w=pair
    n=len(choose);j=np.minimum(len(w)-1,np.searchsorted(np.cumsum(w),choose))
    b=np.full(n,12);x=np.zeros(n,int);finish=np.full(n,32)
    frames=np.zeros(n,int);wire=frames.copy();dups=frames.copy()
    pending=np.zeros(n,bool)
    for t in range(32):
        i=np.where((x<11)&(32-t>=11-x))[0]
        d=((x[i]>=5)&(x[i]<10)).astype(int)
        c=carrier[t,i,d].astype(int)
        mask=tables[j[i],32-t,b[i],x[i],y[t,i],c].astype(bool)
        i=i[mask];d=d[mask]
        b[i]-=1-c[mask];frames[i]+=1
        got=arrived[t,i,d];ok=ack[t,i,d]
        dups[i]+=pending[i]&got
        pending[i]=(pending[i]|got)&~ok
        wire[i]+=304+48*got
        x[i]+=ok
        finish[i[x[i]==11]]=t+1
    assert min(b)>=0 and max(wire)<=352*32
    return np.stack([x==11,12-b,wire,finish,x,frames,dups],axis=1).astype(np.int16)

def paired(a,b):
    d=a[:,0]-b[:,0]
    wins=int(sum(d>0));losses=int(sum(d<0));half=1.96*d.std(ddof=1)/np.sqrt(len(d))
    return dict(wins=wins,losses=losses,delta=d.mean(),lo=d.mean()-half,hi=d.mean()+half,
                exact_p=binomtest(wins,losses+wins).pvalue if wins+losses else 1)

def summary(a):
    return dict(n=len(a),p=a[:,0].mean(),A=a[:,1].mean(),W=a[:,2].mean(),T=a[:,3].mean(),
                no_send=(a[:,5]==0).mean(),given_send=a[:,0].sum()/max(1,(a[:,5]>0).sum()),
                A50=np.median(a[:,1]),A95=np.quantile(a[:,1],.95),W50=np.median(a[:,2]),W95=np.quantile(a[:,2],.95))

def main():
    rows=[];comparison=[]
    for idx,m in enumerate(CASES):
        for task in ['nominal','robust']:
            if task=='robust' and idx not in [1,4]:continue
            case=('Sparse' if idx==1 else 'Reverse') if task=='robust' else m.name
            name=['Refined','RobustGuard','PricePool','Projected','Nominal','Strict'] if task=='robust' else ['nom','two','pg','proj']
            pairs=[read(case+'_'+t if task=='robust' else t+str(idx)) for t in name]
            n=30000 if task=='robust' else 40000
            for k,v in enumerate(design(model(m))[:5 if task=='robust' else 1]):
                seed=2026122002+100*idx+k+int(task=='robust')*10000
                hist=events(v,n,seed)
                paths={}
                for tag,pair in zip(name,pairs):
                    run=simulate(pair,hist);paths[tag]=run
                    exact=performance(pair,[v])[0]
                    rows.append(dict(task=task,case=case,shift=k,policy=tag,seed=seed,**summary(run),
                                 modelP=exact[0],modelA=exact[1],modelW=exact[2]))
                    if tag!=name[0]:
                        comparison.append(dict(task=task,case=case,shift=k,base=tag,**paired(paths[name[0]],run)))
                np.savez_compressed(RES/f'paths_{task}_{idx}_{k}.npz',**paths)
    write('monte_carlo.csv',rows);write('paired.csv',comparison)
if __name__=='__main__':main()

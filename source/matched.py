"""Retune the joint search at five distinct comparator cost pairs and verify."""
from core import *
import search
from verify import exact

def refine(m,limits,seeds):
    env,_=search.setup(m)
    library=[];scores=[];seen=set()
    def add(p):
        k=np.packbits(p).tobytes()
        if k not in seen:
            seen.add(k);library.append(p.copy());scores.append(search.evaluate(env,p))
    def lp():
        z=np.array(scores)
        # Normalize the per-model resources before reusing the unit-cap master.
        z[:,:,1:]/=limits[None,:,:]
        val,weights,pr=search.solve(z,np.ones(2))
        pr[:,1:]/=limits
        return val,weights,pr
    for t in seeds:add(t)
    for i in range(36):
        v,wt,w=lp()
        n=len(library)
        for j in np.unique(np.r_[np.where(wt>1e-10)[0],1,2,3]):
            p=library[j].copy()
            for it in range(4):
                q=p.copy();search.evaluate(env,p,w)
                if np.array_equal(p,q):break
            add(p)
        if len(library)==n:break
    v,wt,w=lp()
    return compact(library,wt),len(library)

def rational(case,pair,limits,tag,rows,coef):
    tables,weights=pair
    w=[Fraction(str(float(t))) for t in weights]
    w=[u/sum(w) for u in w]
    # API shared with the exact backward verifier, action strings indexed by h.
    vec=[]
    for p in tables:
        assert not p[:,0,:,:,0].any()
        table={key: ''.join(map(str,p[(slice(None),)+key])) for key in np.ndindex(p.shape[1:])}
        vec.append([exact(case,{i} if i else set(),table) for i in range(5)])
    r=np.array(w,dtype=object)@np.array(vec,dtype=object).reshape(len(w),-1)
    r=r.reshape(5,4)
    scale=min([Fraction(1)]+[limits[i,j]/r[i,j+1] for i in range(5) for j in range(2) if r[i,j+1]])
    r=r*scale;r[:,3]+=1-scale
    for i in range(5):
        assert r[i,1]<=limits[i,0] and r[i,2]<=limits[i,1]
        rows.append(dict(case=case,policy=tag,model=i,p=float(r[i,0]),a=float(r[i,1]),w=float(r[i,2]),
                 nosend=float(r[i,3]),limitA=float(limits[i,0]),limitW=float(limits[i,1]),scale=float(scale),
                 exact_p=str(r[i,0]),exact_A=str(r[i,1]),exact_W=str(r[i,2])))
    for j,t in enumerate(w+[None]):
        coef.append(dict(case=case,policy=tag,index=j if t is not None else 'extra_idle',weight=str(scale*t if t is not None else 1-scale)))
    return r[:,1:3]

def main():
    rows=[];coef=[];hold=[]
    for idx,case in [(1,'Sparse'),(4,'Reverse')]:
        m=CASES[idx];vs=design(model(m))
        g=read(case+'_RobustGuard')
        limits=np.tile([Fraction(m.attempts),Fraction(m.payload)],(5,1))
        target=rational(case,g,limits,'RobustGuard',rows,coef)
        seeds=[idle,review_rule(False),review_rule(True),*g[0],*read_new(case)[0],*read(case+'_Matched')[0]]
        pair,count=refine(m,np.array(target,float),seeds)
        save(case+'_Strict',pair)
        print(case,count,performance(pair,vs),flush=True)
        rational(case,pair,target,'Strict',rows,coef)
        for name in ['PricePool','Projected']:
            rational(case,read(case+'_'+name),limits,name,rows,coef)
        with open(RES/'holdout.csv') as f:
            for line in csv.DictReader(f):
                if line['case']==case and line['policy']=='Refined':
                    u=np.array([float(line['param%d'%k]) for k in range(11)])
                    p,a,w,_,_=performance(pair,[u])[0]
                    hold.append(dict(case=case,model=line['model'],p=p,a=a,w=w,
                        over=int(a>6+1e-6 or w>float(m.payload)+1e-4)))
    write('strict_holdout.csv',hold);write('certified.csv',rows);write('rational_weights.csv',coef)
if __name__=='__main__': main()

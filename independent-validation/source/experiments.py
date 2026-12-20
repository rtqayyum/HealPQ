"""Reference, breadth, threshold, constrained search and robustness experiments."""
from core import *
from scipy.stats import qmc
from concurrent.futures import ProcessPoolExecutor
import os

def make_rule(t):
    if t is None:return idle
    g=np.asarray(t[:6],np.int16).reshape(3,2)
    beta,kappa,xi,eta0,eta1=t[6:]
    rule=g[x//5,y]+beta*(x%5)+kappa*(b-6)+xi*(x==0)
    return np.ascontiguousarray(allowed & (S<=np.where(c==1,np.where(y==0,eta0,eta1),rule)),np.uint8)

def guard(v,limit,seed,collect=False):
    rng=np.random.default_rng(seed)
    grid=[-1,0,2,4,6,8,12,18,32]
    starts=[(g,l)*3+(0,0,0,32,32) for g in grid for l in grid if l<=g]
    for i in range(1000):
        pairs=np.sort(rng.choice(grid,(3,2)),axis=1)[:,::-1].ravel()
        starts.append(tuple(pairs)+(rng.integers(-2,4),rng.integers(-1,3),rng.choice([-32,-8,0,4,12]),*rng.choice([-1,4,12,32],2)))
    keys=[None];seen=set();vals=[np.zeros(5)]
    for j in range(4):
        for t in starts:
            if t in seen:continue
            seen.add(t);keys.append(t);vals.append(call(v,make_rule(t)))
        w,m,prices=mix(vals,limit)
        score=np.array(vals)[:,0]-np.array(vals)[:,1:3]@prices
        top=set(np.where(w>1e-11)[0])|set(1+np.argsort(score[1:])[-4:])
        starts=[]
        for p in sorted(top-{0}):
            for k,delta in itertools.product(range(11),[-4,-2,-1,1,2,4]):
                t=list(keys[p]);t[k]+=delta;starts.append(tuple(t))
    idx=np.where(w>1e-12)[0]
    return (np.stack([make_rule(keys[i]) for i in idx]),w[idx]/sum(w[idx])),m,len(keys),keys if collect else [keys[i] for i in sorted(top)]

def uniq(ts):
    result={}
    for t in ts:result.setdefault(np.packbits(t).tobytes(),t)
    return list(result.values())

def legacy(v,limit):
    # Rebuild the fully specified 45^2 x 9 portion of the earlier Guard.
    grid=[-1,0,2,4,6,8,12,18,32]
    pairs=[(i,j) for i in grid for j in grid if j<=i]
    filters=[np.ones(shape,bool),np.zeros(shape,bool),y==0,y==1,x<5,x>=5,(y==0)|(x<5),S<=4,S<=12]
    filt=[np.asarray(allowed&(c==1)&f,np.uint8) for f in filters]
    def table(t):
        f,l,k=t
        return filt[k]|np.asarray(allowed&(c==0)&(S<=np.where(x<5,np.where(y==0,*f),np.where(y==0,*l))),np.uint8)
    keys=list(itertools.product(pairs,pairs,range(9)))
    w,m,_=mix([call(v,table(j)) for j in keys],limit)
    idx=np.where(w>1e-12)[0]
    return (np.stack([table(keys[i]) for i in idx]),w[idx]/sum(w[idx])),m

def breadth():
    for i,m in enumerate(CASES):
        yield i,m.name,model(m),caps(m)
    for i,u in enumerate(qmc.LatinHypercube(10,seed=20261220).random(48)):
        a=.06+.78*u[:2]
        v=np.r_[a,a*(.08+.80*u[2:4]),.65+.34*u[4:6],.04+.56*u[6:8],.03+.27*u[8],.06+.54*u[9],0.]
        yield i+6,'LHS%02d'%(i+1),v,np.array([6.,4576.])

def bench(item):
    i,name,v,limit=item
    gg,mg,count,_=guard(v,limit,34100+i)
    m,gap,nom,tables=run_nom(v,limit)
    matched,gap1,_,cols=run_nom(v,mg[1:3])
    pr=uniq([idle,*gg[0],*[project(p) for p in tables+cols]])
    wt,proj,_=mix([call(v,t) for t in pr],limit)
    mp,gap2,_,_=run_nom(v,proj[1:3])
    row=dict(case=name,**dict(zip('aGF aGR aPF aPR qGF qGR qPF qPR g r'.split(),v[:10])),
        capA=limit[0],capW=limit[1],Nguard=count,P=m[0],A=m[1],W=m[2],no_send=1-m[4],T=32-m[3],
        guard=mg[0],Ag=mg[1],Wg=mg[2],matchG=matched[0],gapG=100*(matched[0]-mg[0]),
        proj=proj[0],Ap=proj[1],Wp=proj[2],matchP=mp[0],gapP=100*(mp[0]-proj[0]),
        max_numeric_gap=max(gap,gap1,gap2))
    if i<6:
        save('nom%d'%i,nom);save('pg%d'%i,gg);save('proj%d'%i,compact(pr,wt))
    print(name, row['P'],row['gapG'],row['gapP'],flush=True)
    return row

def old(i):
    m=CASES[i];pair,vec=legacy(model(m),caps(m));save('two%d'%i,pair)
    return dict(case=m.name,p=vec[0],a=vec[1],w=vec[2])

def focal(idx):
    case='Sparse' if idx==1 else 'Reverse'
    m=CASES[idx];v=model(m);limit=caps(m);vs=design(v)
    nom,gap,npair,ncols=run_nom(v,limit)
    gg,mg,count,gkeys=guard(v,limit,34100+idx,True)
    candidates=[make_rule(t) for t in gkeys]
    prices=ncols.copy()
    for j in range(1,4):
        gm,_,_,more=guard(vs[j],limit,44900+idx*10+j)
        candidates.extend([make_rule(t) for t in more])
        for f in (.25,.5,.75,1):
            prices.extend(run_nom((1-f)*v+f*vs[j],limit)[3])
    candidates.extend([review_rule(False),review_rule(True),idle,*read('two%d'%idx)[0]])
    guardtables=uniq(candidates)
    robustguard=robust(guardtables,vs,limit)
    target=performance(robustguard,vs)[:,1:3]
    for env in vs[:4]:
        for la,mu in itertools.product([0,.01,.03,.06,.09,.12],[0,.000025,.0001,.0002]):
            t=idle.copy();call(env,t,(la,mu));prices.append(t)
    pool=uniq([idle,*robustguard[0],*prices])
    priced=robust(pool,vs,limit)
    new=read_new(case)
    union=uniq(pool+list(new[0]))
    combined=robust(union,vs,limit)
    match=robust(union,vs,target)
    projected=robust(uniq([idle,*robustguard[0]]+[project(t) for t in uniq([*new[0],*priced[0],*combined[0],*npair[0]])]),vs,limit)
    strategies={'Nominal':npair,'FrozenGuard':gg,'RobustGuard':robustguard,'PricePool':priced,'Refined':new,'Union':combined,'Matched':match,'Projected':projected}
    details=[];stress=[];extra=[]
    for k in range(12):
        rng=np.random.default_rng(9090+100*(idx==4)+k)
        extra.append(v*np.r_[rng.uniform(.72,1.05,4),rng.uniform(.84,1,4),rng.uniform(.90,1.15),rng.uniform(.48,1.05),0.])
        extra[-1][-1]=rng.uniform(0,.15)
    for name,pair in strategies.items():
        save(case+'_'+name,pair)
        for alt,rows,models in [(False,details,vs),(True,stress,extra)]:
            for j,u in enumerate(performance(pair,models)):
                bd=target[j] if name=='Matched' and not alt else limit
                rows.append(dict(case=case,policy=name,model=j,prob=u[0],A=u[1],W=u[2],T=32-u[3],no_send=1-u[4],
                     capA=bd[0],capW=bd[1],over=int(u[1]>bd[0]+1e-6 or u[2]>bd[1]+1e-4),
                     support=len(pair[1]),guard_size=len(guardtables),price_size=len(pool),union_size=len(union),
                     **{'param%d'%k:e for k,e in enumerate(models[j])}))
    sens=[]
    for name,p in [('SparseRule',review_rule(False)),('ReverseRule',review_rule(True))]:
        vec=call(v,p);opt=run_nom(v,vec[1:3])[0]
        sens.append(dict(case=case,rule=name,p=vec[0],a=vec[1],w=vec[2],match=opt[0]))
    return details,stress,sens

if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=int(os.environ.get('WORKERS',4))) as ex:
        write('nominal.csv',list(ex.map(bench,breadth())))
        write('two_phase.csv',list(ex.map(old,range(6))))
        result=list(ex.map(focal,[1,4]))
    for i,name in enumerate(['robust.csv','holdout.csv','fixed_rules.csv']):
        write(name,result[0][i]+result[1][i])

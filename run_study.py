"""Run exact and paired Monte Carlo experiments, and write machine-readable outputs."""
from model import *
from dataclasses import replace,asdict
from pathlib import Path
import json,csv,sys,time,platform
import scipy,numba
OUT=Path(__file__).parent/'results'; OUT.mkdir(exist_ok=True)
R=40000; BASE_SEED=20261216

def write(name,rows):
    with (OUT/name).open('w',newline='') as f:
      w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def record(case,method,v,**extra):
    return dict(case=case,method=method,success=v[0],standalone=v[1],frames=v[2],censored_slots=v[3],**extra)
def single(c,p,name):
    v,p=run(c,p); return [(name,v,p)],np.array([1.])
def compact(cols,w):
    return [(col,float(ww)) for col,ww in zip(cols,w) if ww>1e-10]
def evaluate_mixture(c,cols,w):
    return sum(ww*run(c,col[2])[0] for col,ww in compact(cols,w))
def bundle(c, lib):
    caps=(6.,13.); g=mixture(lib,caps); assert g is not None
    v,w,_=g; matched=constrained(c,tuple(v[1:3]+1e-10),lib)
    common=constrained(c,caps,lib)
    return g,matched,common

def main():
    t=time.time(); exact=[]; matched_rows=[]; frontier=[]; mc_rows=[]; time_rows=[]; sweeps=[]; asym=[]; shift=[]; policies={}; duals=[]; weights=[]; pooled=[]
    cases=[asdict(c) for c in CASES]; (OUT/'cases.json').write_text(json.dumps(cases,indent=2))
    (OUT/'environment.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,scipy=scipy.__version__,numba=numba.__version__,seed=BASE_SEED,MC_per_case=R),indent=2))
    for ci,c in enumerate(CASES):
      lib=guard_library(c); (gv,gw,_),mat,com=bundle(c,lib); mv,mw,ml,mg,mh=mat; cv,cw,cl,cg,ch=com
      for name,co,ws in [('Wait',*single(c,threshold(c,-1,-1),'Wait')),('Greedy',*single(c,threshold(c,32,32),'Greedy')),('Guard fixed',*single(c,threshold(c,8,2),'Guard fixed')),('HealPQ cap',*single(c,run(c,opt=True)[1],'HealPQ cap')),('Guard tuned',lib,gw),('HealPQ matched',ml,mw),('HealPQ common',cl,cw)]:
       v=sum(ww*col[1] for col,ww in compact(co,ws)); exact.append(record(c.name,name,v)); policies[(ci,name)]=(co,ws)
       for col,ww in compact(co,ws): weights.append(dict(case=c.name,method=name,policy=col[0],weight=ww,success=col[1][0],standalone=col[1][1],frames=col[1][2]))
      matched_rows.append(dict(case=c.name,guard_p=gv[0],heal_p=mv[0],gain_pp=100*(mv[0]-gv[0]),guard_A=gv[1],heal_A=mv[1],guard_F=gv[2],heal_F=mv[2],guard_T=gv[3],heal_T=mv[3],gap=mg,common_p=cv[0],common_A=cv[1],common_F=cv[2],common_gap=cg,guard_policies=len(lib)))
      for tag,history in [('matched',mh),('common',ch)]:
       for it,p,upper,gap,lam,mu in history: duals.append(dict(case=c.name,mode=tag,iteration=it,lower=p,upper=upper,gap=gap,lambda_A=lam,lambda_F=mu))
      # same budget, but optimize using a direction-pooled forecast; evaluate true model and retune mixing weights on true metrics
      a,q,M,pi,d=c.arrays(); cp=replace(c,arrival=tuple(tuple([float(x)]*2) for x in a.mean(axis=1)),success=tuple(tuple([float(x)]*2) for x in q.mean(axis=1)))
      pl=[lib[0]]
      for la in [0,.001,.003,.01,.03,.06,.1,.2,.4]:
       for mu in [0,.005,.02,.08]:
        _,p=run(cp,lam=la,mu=mu,opt=True); vv,p=run(c,p); pl.append((f'pooled({la},{mu})',vv,p))
      pool=mixture(pl,tuple(gv[1:3]+1e-10)); pooled.append(dict(case=c.name,pooled_p=pool[0][0],directional_p=mv[0],pooled_A=pool[0][1],pooled_F=pool[0][2]))
      u=np.random.default_rng(BASE_SEED+ci).random((R,c.H,7)); outcomes={}
      for name in ['Wait','Greedy','Guard tuned','HealPQ matched','HealPQ common','HealPQ cap']:
       co,ws=policies[(ci,name)]; o=mc(c,co,ws,u); outcomes[name]=o
       v=o[:,:4].mean(axis=0); se=o[:,0].std(ddof=1)/np.sqrt(R); ve=sum(ww*col[1] for col,ww in compact(co,ws));
       mc_rows.append(record(c.name,name,v,n=R,success_se=se,exact_success=ve[0],z=(v[0]-ve[0])/max(se,1e-12),exact_A=ve[1],exact_F=ve[2]))
       for tt in range(1,c.H+1): time_rows.append(dict(case=c.name,method=name,slot=tt,cdf=np.mean((o[:,0]==1)&(o[:,3]<=tt))))
      # paired difference normal interval (descriptive Monte Carlo uncertainty)
      dif=outcomes['HealPQ matched'][:,0]-outcomes['Guard tuned'][:,0]; se=dif.std(ddof=1)/np.sqrt(R)
      matched_rows[-1].update(mc_gain_pp=100*dif.mean(),mc_lo_pp=100*(dif.mean()-1.96*se),mc_hi_pp=100*(dif.mean()+1.96*se))
      # retain raw per-episode records for comparison, including misses
      np.savez_compressed(OUT/f'episodes_{ci}.npz',**{name.replace(' ','_'):o for name,o in outcomes.items()})
      # policy artifact for crypto trace replay
      for name in ['Guard tuned','HealPQ matched','Wait','Greedy']:
       co,ws=policies[(ci,name)]; cc=compact(co,ws); np.savez_compressed(OUT/f'policy_{ci}_{name.replace(" ","_")}.npz',policy=np.stack([col[2] for col,_ in cc]),weights=np.array([ww for _,ww in cc])/sum(ww for _,ww in cc))
      for capA in [0.,2.,4.,6.,8.,10.,12.]:
       caps=(capA,13.); g=mixture(lib,caps)
       if g is not None:
        r=constrained(c,caps,lib); frontier.append(dict(case=c.name,attempt_cap=capA,frame_cap=13,guard=g[0][0],heal=r[0][0],guard_A=g[0][1],heal_A=r[0][1],guard_F=g[0][2],heal_F=r[0][2],gap=r[3]))
      for B in [0,2,4,6,8,10,12,16]:
       cc=replace(c,B=B)
       for name,p in [('Greedy',threshold(cc,32,32)),('Guard fixed',threshold(cc,8,2)),('HealPQ cap',run(cc,opt=True)[1])]: sweeps.append(record(c.name,name,run(cc,p)[0],parameter='hard_budget',value=B))
      for H in [16,20,24,28,32,40,48]:
       cc=replace(c,H=H)
       for name,p in [('Greedy',threshold(cc,48,48)),('Guard fixed',threshold(cc,8,2)),('HealPQ cap',run(cc,opt=True)[1])]: sweeps.append(record(c.name,name,run(cc,p)[0],parameter='deadline',value=H))
      for label,cc in [('Nominal',c),('Arrival -25%',replace(c,arrival=tuple(tuple(.75*x for x in row) for row in c.arrival))),('Delivery -15%',replace(c,success=tuple(tuple(.85*x for x in row) for row in c.success))),('Longer bad runs',replace(c,bg=c.bg*.55))]:
       for name in ['Guard tuned','HealPQ matched']:
        co,ws=policies[(ci,name)]; shift.append(record(c.name,name,evaluate_mixture(cc,co,ws),shift=label))
      print(c.name, 'guard',gv,'matched',mv,'gap',mg,'common',cv,flush=True)
    # skew sweep preserving mean opportunity within each link state
    base=CASES[0]
    for ratio in [1.,1.5,2.,3.,5.,8.,12.]:
      a=tuple((2*row[0]*ratio/(1+ratio),2*row[0]/(1+ratio)) for row in base.arrival); c=replace(base,arrival=a); lib=guard_library(c); g=mixture(lib,(6.,13.)); r=constrained(c,tuple(g[0][1:3]+1e-10),lib)
      asym.append(dict(ratio=ratio,guard=g[0][0],heal=r[0][0],gain_pp=100*(r[0][0]-g[0][0]),gap=r[3]))
    for name,rows in [('exact.csv',exact),('matched.csv',matched_rows),('frontier.csv',frontier),('mc.csv',mc_rows),('time_cdf.csv',time_rows),('sweeps.csv',sweeps),('asymmetry.csv',asym),('shift.csv',shift),('dual_certificates.csv',duals),('mixture_weights.csv',weights),('pooled.csv',pooled)]: write(name,rows)
    print('Study elapsed seconds',time.time()-t,flush=True)
if __name__=='__main__': main()

"""Library-restricted max-min hedge over four declared synthetic environments."""
from model import *
from dataclasses import replace
from pathlib import Path
import csv
OUT=Path(__file__).parent/'results'
def variants(c):
 return [('Nominal',c),('Arrival -25%',replace(c,arrival=tuple(tuple(.75*x for x in row) for row in c.arrival))),('Delivery -15%',replace(c,success=tuple(tuple(.85*x for x in row) for row in c.success))),('Longer bad runs',replace(c,bg=c.bg*.55))]
def solve(metrics,caps=(6.,13.)):
 # metrics [policy, scenario, P,A,F,T]; decision vector [weights, worst-case P]
 n,k,_=metrics.shape; A=[]; rhs=[]
 for s in range(k):
  A.append(np.r_[-metrics[:,s,0],1.]); rhs.append(0.)
  for j,cap in zip([1,2],caps): A.append(np.r_[metrics[:,s,j],0.]); rhs.append(cap)
 res=linprog(np.r_[np.zeros(n),-1.],A_ub=A,b_ub=rhs,A_eq=[np.r_[np.ones(n),0.]],b_eq=[1.],bounds=[(0,None)]*n+[(0,1)],method='highs')
 if not res.success:
  if res.status==2: return None
  raise RuntimeError(res.message)
 return res.x[:-1],res.x[-1]
def main():
 rows=[]; mixrows=[]
 for ci,c in enumerate(CASES):
  vs=variants(c); guards=guard_library(c); cols=list(guards); seen={p.tobytes() for _,_,p in cols}
  # augment the common library with pricing policies for each hypothetical environment and its expected cost levels
  for label,cc in vs:
   for lam in [0,.001,.004,.015,.04,.08,.15,.3]:
    for mu in [0,.005,.02,.06,.12]:
     _,p=run(cc,lam=lam,mu=mu,opt=True); k=p.tobytes()
     if k not in seen: cols.append((f'{label}:DP({lam},{mu})',None,p)); seen.add(k)
   gl=guard_library(cc); r=constrained(cc,(6.,13.),gl)
   if r is not None:
    for name,_,p in r[2]:
     k=p.tobytes()
     if k not in seen: cols.append((f'{label}:{name}',None,p)); seen.add(k)
  met=np.array([[run(cc,p)[0] for _,cc in vs] for _,_,p in cols]); ng=len(guards)
  for fcap in [13.,15.]:
   for name,mm,ccol in [('Robust guard',met[:ng],cols[:ng]),('Robust HealPQ',met,cols)]:
    ans=solve(mm,(6.,fcap))
    if ans is None:
     for label,_ in vs: rows.append(dict(case=c.name,method=name,shift=label,success=float('nan'),standalone=float('nan'),frames=float('nan'),censored_slots=float('nan'),worst=float('nan'),library_size=len(mm),frame_cap=fcap,feasible=0))
     print(c.name,fcap,name,'infeasible in library',flush=True); continue
    w,worst=ans; vv=np.tensordot(w,mm,axes=1); assert np.max(vv[:,1:3]-[6,fcap])<1e-6
    for j,(label,_) in enumerate(vs): rows.append(dict(case=c.name,method=name,shift=label,success=vv[j,0],standalone=vv[j,1],frames=vv[j,2],censored_slots=vv[j,3],worst=worst,library_size=len(w),frame_cap=fcap,feasible=1))
    for k,ww in enumerate(w):
     if ww>1e-10: mixrows.append(dict(case=c.name,method=name,policy=ccol[k][0],weight=ww,frame_cap=fcap))
    keep=w>1e-10; np.savez_compressed(OUT/f'policy_{ci}_{name.replace(" ","_")}_{int(fcap)}.npz',policy=np.stack([p for (_,_,p),kk in zip(ccol,keep) if kk]),weights=w[keep]/w[keep].sum())
    print(c.name,fcap,name,worst,flush=True)
 for name,rr in [('robust.csv',rows),('robust_weights.csv',mixrows)]:
  with (OUT/name).open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rr[0])); w.writeheader(); w.writerows(rr)
if __name__=='__main__': main()

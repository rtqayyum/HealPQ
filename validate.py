"""Independent forward occupation-measure LP and boundary checks."""
from model import *
from scipy.sparse import coo_matrix
import csv,json
from pathlib import Path
OUT=Path(__file__).parent/'results'

def occupation_lp(c,caps):
 a,q,M,pi,d=c.arrays(); N=len(d)
 initial={(c.H,c.B,0,z):float(pi[z]) for z in range(2)}
 states=list(initial); index={s:i for i,s in enumerate(states)}; rr=[]; cc=[]; vv=[]; P=[]; A=[]; F=[]
 def active(s):
  h,b,x,z=s; return h>0 and x<N and N-x<=h
 if not all(active(s) for s in states): raise ValueError('initially infeasible')
 for i,s in enumerate(states):
  h,b,x,z=s; dd=d[x]; pa=a[z,dd]; pq=q[z,dd]
  for action in range(1+(b>0)):
   j=len(P); rr.append(i); cc.append(j); vv.append(1.); p=0.
   branches=[(pa,b,pq),((1-pa)*action,b-1,pq),((1-pa)*(1-action),b,0.)]
   for mass,bb,prob in branches:
    if mass<=0: continue
    for y,pr in [(x+1,prob),(x,1-prob)]:
     if pr<=0: continue
     for zz in range(2):
      w=mass*pr*M[z,zz]
      if w<=0: continue
      ss=(h-1,bb,y,zz)
      if y==N: p+=w
      elif active(ss):
       if ss not in index: index[ss]=len(states); states.append(ss)
       rr.append(index[ss]); cc.append(j); vv.append(-w)
   P.append(p); A.append((1-pa)*action); F.append(pa+(1-pa)*action)
 mat=coo_matrix((vv,(rr,cc)),shape=(len(states),len(P))).tocsc()
 rhs=np.zeros(len(states));
 for s,p in initial.items(): rhs[index[s]]=p
 res=linprog(-np.array(P),A_ub=np.stack([A,F]),b_ub=caps,A_eq=mat,b_eq=rhs,bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
 assert res.success,res.message
 return -res.fun,len(states),len(P),np.max(np.abs(mat@res.x-rhs))

def forward(c,policy):
 a,q,M,pi,d=c.arrays(); N=len(d); mass={(c.B,0,z):pi[z] for z in range(2)}; ans=np.zeros(4)
 for h in range(c.H,0,-1):
  new={}
  for (b,x,z),w in mass.items():
   if N-x>h: continue
   pa=a[z,d[x]]; pq=q[z,d[x]]; action=int(b>0 and policy[h,b,x,z]); ans[1]+=w*(1-pa)*action; ans[2]+=w*(pa+(1-pa)*action)
   for prob,bb,delivery in [(pa,b,pq),((1-pa)*action,b-1,pq),((1-pa)*(1-action),b,0.)]:
    if prob==0: continue
    for xx,v in [(x+1,delivery),(x,1-delivery)]:
     if xx==N:
      ans[0]+=w*prob*v; ans[3]+=w*prob*v*(c.H-h+1); continue
     for zz in range(2):
      key=(bb,xx,zz); new[key]=new.get(key,0.)+w*prob*v*M[z,zz]
  mass=new
 ans[3]+=(1-ans[0])*c.H
 return ans

def main():
 rows=list(csv.DictReader((OUT/'matched.csv').open())); results=[]; errors=[]
 for c,row in zip(CASES,rows):
  caps=(float(row['guard_A'])+1e-10,float(row['guard_F'])+1e-10)
  p,n,k,err=occupation_lp(c,caps); d=abs(p-float(row['heal_p'])); assert d<5e-7,(c.name,d)
  results.append(dict(case=c.name,occupation_optimum=p,column_optimum=float(row['heal_p']),abs_difference=d,states=n,variables=k,max_flow_residual=err))
  for name in ['Wait','Greedy','Guard tuned','HealPQ matched']:
   f=np.load(OUT/f'policy_{CASES.index(c)}_{name.replace(" ","_")}.npz'); v=sum(w*forward(c,p) for w,p in zip(f['weights'],f['policy'])); vv=sum(w*run(c,p)[0] for w,p in zip(f['weights'],f['policy'])); errors.append(float(np.max(np.abs(v-vv))))
  print(c.name,'occupation LP difference',d,'states',n,'actions',k,flush=True)
 with (OUT/'occupation_validation.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(results[0])); w.writeheader(); w.writerows(results)
 # analytically check all-delivery, no-arrival, zero-budget and impossible horizon
 from dataclasses import replace
 c=replace(CASES[0],arrival=((0.,0.),(0.,0.)),success=((1.,1.),(1.,1.)),H=11,B=11)
 assert np.allclose(run(c,opt=True)[0],[1,11,11,11]); assert run(replace(c,B=10),opt=True)[0][0]==0
 assert run(replace(c,H=10),opt=True)[0][0]==0
 c=replace(c,arrival=((1.,1.),(1.,1.)),B=0); assert np.allclose(run(c,opt=True)[0],[1,0,11,11])
 assert max(errors)<1e-9
 (OUT/'validation.json').write_text(json.dumps(dict(forward_checks=len(errors),max_forward_abs_error=max(errors),occupation_checks=len(results),max_occupation_abs_error=max(x['abs_difference'] for x in results),boundary_checks=4),indent=2))
 print('Validation passed',flush=True)
if __name__=='__main__': main()

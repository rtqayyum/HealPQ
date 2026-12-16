"""Tuned selective-carrier guard: same information, action class and caps.
Finite threshold library; LP numerical, not a global optimality certificate.
"""
from certified_frontier import CASES,H,B,D,F,OUT
import numpy as np
from scipy.optimize import linprog
import csv,time,sys

def library(c):
    _,a,q,gb,bg,*_=c;n=len(D);a=np.array(a)/100;q=np.array(q)/100;M=np.array([[100-gb,gb],[bg,100-bg]])/100
    h=np.arange(H+1)[:,None,None,None];b=np.arange(B+1)[None,:,None,None];x=np.arange(n)[None,None,:,None];z=np.arange(2)[None,None,None,:]
    slack=h-(n-x);valid=(h>0)&(slack>=0);positive=b>0;shape=(H+1,B+1,n,2)
    base=[];seen=set()
    def add(label,table):
        t=np.broadcast_to(table&valid&positive,shape).copy();k=t.tobytes()
        if k not in seen:seen.add(k);base.append((label,t))
    grid=[-1,0,2,4,6,8,12,18,32]
    for g in grid:
        for d in grid:
            if d<=g:add(f'slack({g},{d})',slack<=np.where(z==0,g,d))
    for g in [-4,0,4,8,12]:
        for gamma in [1,2,3]:
            for delta in [4,12]:add(f'budget({g},{gamma},{delta})',slack<=g+gamma*b-delta*z)
    need=np.zeros((H+1,1,n,2))
    for hh in range(1,H+1):
        for zz in range(2):
            v=np.eye(2)[zz];occ=np.zeros(2)
            for _ in range(hh):occ+=v;v=v@M
            free=occ@(a*q)/hh
            for xx in range(n):need[hh,0,xx,zz]=sum(1/max(free[d],1e-12) for d in D[xx:])-hh
    for g in [0,8,24,48,96,192]:
        for d in [24,96,192,384]:
            if d>=g:add(f'pressure({g},{d})',need>np.where(z==0,g,d))
    # Identical standalone library plus carrier slack thresholds, including always use and never use.
    pig=[]
    for g in [-1,4,12,32]:
        for d in [-1,0,2,4,8,12,18,32]:
            if d<=g:pig.append((f'carrier({g},{d})',np.broadcast_to((slack<=np.where(z==0,g,d))&valid,shape)))
    return base,pig

def evaluate(c,stand,pig):
    _,a,q,gb,bg,*_=c;n=len(D);M=np.array([[100-gb,gb],[bg,100-bg]])/100
    a=np.array(a)[:,list(D)].T[None,None,:,:,None]/100;q=np.array(q)[:,list(D)].T[None,None,:,:,None]/100
    old=np.zeros((len(stand),B+1,n+1,2,3));old[:,:,n,:,0]=1
    for h in range(1,H+1):
        t=np.stack([M[z,0]*old[:,:,:,0,:]+M[z,1]*old[:,:,:,1,:] for z in (0,1)],axis=3)
        idle=t[:,:,:n];p=q*t[:,:,1:]+(1-q)*idle;p[:,:,:,:,2]+=1
        s=p[:,:-1].copy();s[:,:,:,:,1]+=1
        no=idle.copy();no[:,1:]=np.where(stand[:,h,1:,...,None],s,idle[:,1:]);p=np.where(pig[:,h,...,None],p,idle)
        old[:,:,:n]=a*p+(1-a)*no;old[:,:,:max(0,n-h)]=0
    return (bg*old[:,B,0,0]+gb*old[:,B,0,1])/(gb+bg)

def run(c):
    base,pig=library(c);pairs=[(i,j) for i in range(len(base)) for j in range(len(pig))];cols=[]
    for k in range(0,len(pairs),64):
        batch=pairs[k:k+64];cols.extend(evaluate(c,np.stack([base[i][1] for i,j in batch]),np.stack([pig[j][1] for i,j in batch])))
    a=np.array(cols);caps=np.array([float(F(s)+F('0.0000000001')) for s in c[-2:]])
    r=linprog(-a[:,0],A_ub=a[:,1:].T,b_ub=caps,A_eq=np.ones((1,len(a))),b_eq=[1],bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9});assert r.success,r.message
    v=r.x@a;assert np.all(v[1:]<=caps+1e-8)
    supp=';'.join(f'{base[pairs[k][0]][0]}+{pig[pairs[k][1]][0]}:{r.x[k]:.15g}' for k in np.flatnonzero(r.x>1e-10))
    return dict(case=c[0],guard_selective_p=v[0],A=v[1],frames=v[2],library_size=len(a),support=supp)

if __name__=='__main__':
    import json
    rows=[]
    for c in CASES:
        t=time.monotonic();r=run(c);rows.append(r);print(r, 'seconds',round(time.monotonic()-t,2),flush=True)
        (OUT/'selective_guard.json').write_text(json.dumps(rows,indent=2))
    with (OUT/'selective_guard.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

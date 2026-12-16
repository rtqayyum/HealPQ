"""Causal finite-horizon scheduler; all channel/traffic inputs are synthetic."""
from dataclasses import dataclass
import numpy as np
from numba import njit
from scipy.optimize import linprog
@dataclass(frozen=True)
class Case:
    name: str
    arrival: tuple
    success: tuple
    gb: float
    bg: float
    H: int=32
    B: int=12
    counts: tuple=(5,5,1)
    def arrays(self):
        a=np.array(self.arrival,dtype=float); q=np.array(self.success,dtype=float)
        M=np.array([[1-self.gb,self.gb],[self.bg,1-self.bg]])
        pi=np.array([self.bg,self.gb])/(self.bg+self.gb)
        d=np.repeat([0,1,0],self.counts).astype(np.int64)
        return a,q,M,pi,d
CASES=[Case('Balanced',((.38,.38),(.16,.16)),((.96,.96),(.40,.40)),.12,.35),Case('Sparse',((.13,.13),(.05,.05)),((.96,.96),(.40,.40)),.12,.35),Case('Asymmetric',((.65,.08),(.28,.03)),((.96,.93),(.40,.30)),.12,.35),Case('Long outages',((.37,.37),(.08,.08)),((.96,.96),(.10,.10)),.10,.10),Case('Reverse bottleneck',((.48,.24),(.17,.09)),((.98,.71),(.45,.14)),.14,.30),Case('Chatty',((.73,.73),(.40,.40)),((.96,.96),(.40,.40)),.12,.35)]
@njit(cache=True)
def evaluate(a,q,M,pi,d,H,B,policy,lam=0.,mu=0.,opt=False):
    # metrics: success, standalone attempts, all frames, censored completion time
    N=len(d); V=np.zeros((H+1,B+1,N+1,2,4)); pol=policy.copy(); V[:,:,N,:,0]=1.
    for h in range(1,H+1):
      for b in range(B+1):
       for x in range(N):
        if N-x>h:
         V[h,b,x,:,3]=h; continue
        for z in range(2):
         direction=d[x]; pa=a[z,direction]; pq=q[z,direction]
         idle=np.zeros(4); pig=np.zeros(4); alone=np.zeros(4)
         for zz in range(2):
          w=M[z,zz]
          for j in range(4):
           idle[j]+=w*V[h-1,b,x,zz,j]
           pig[j]+=w*(pq*V[h-1,b,x+1,zz,j]+(1-pq)*V[h-1,b,x,zz,j])
           if b>0: alone[j]+=w*(pq*V[h-1,b-1,x+1,zz,j]+(1-pq)*V[h-1,b-1,x,zz,j])
         idle[3]+=1.; pig[2]+=1.; pig[3]+=1.; alone[1]+=1.; alone[2]+=1.; alone[3]+=1.
         act=False
         if b>0:
          if opt: act=(alone[0]-lam*alone[1]-mu*alone[2] > idle[0]-lam*idle[1]-mu*idle[2]+1e-13)
          else: act=pol[h,b,x,z]!=0
         pol[h,b,x,z]=act
         if act: V[h,b,x,z]=pa*pig+(1-pa)*alone
         else: V[h,b,x,z]=pa*pig+(1-pa)*idle
    return pi[0]*V[H,B,0,0]+pi[1]*V[H,B,0,1],pol

def run(c,policy=None,lam=0.,mu=0.,opt=False):
    a,q,M,pi,d=c.arrays(); H,B=c.H,c.B
    if policy is None: policy=np.zeros((H+1,B+1,len(d)+1,2),np.uint8)
    return evaluate(a,q,M,pi,d,H,B,policy,lam,mu,opt)

def threshold(c,g,b):
    N=sum(c.counts); p=np.zeros((c.H+1,c.B+1,N+1,2),np.uint8)
    for h in range(1,c.H+1):
      for x in range(N):
       slack=h-(N-x)
       if slack>=0: p[h,1:,x,0]=slack<=g; p[h,1:,x,1]=slack<=b
    return p

def pressure(c,margin,poor_margin):
    a,q,M,pi,d=c.arrays(); N=len(d); p=threshold(c,-1,-1)
    for h in range(1,c.H+1):
      for z in range(2):
       v=np.eye(2)[z]; occ=np.zeros(2)
       for t in range(h): occ+=v; v=v@M
       free=occ@(a*q)/h
       for x in range(N):
        if N-x>h: continue
        need=sum(1/max(free[dd],1e-12) for dd in d[x:])
        p[h,1:,x,z]=need-h > (margin if z==0 else poor_margin)
    return p

def guard_library(c):
    out=[]; seen=set()
    def add(name,p):
      v,p=run(c,p); k=p.tobytes()
      if k not in seen: out.append((name,v,p)); seen.add(k)
    for g in [-1,0,2,4,6,8,12,18,32]:
      for b in [-1,0,2,4,6,8,12,18,32]:
       if b<=g: add(f'slack({g},{b})',threshold(c,g,b))
    for g in [-4,0,4,8,12]:
      for beta in [1,2,3]:
       for delta in [4,12]:
        p=threshold(c,-1,-1); N=sum(c.counts)
        for h in range(1,c.H+1):
         for x in range(N):
          slack=h-(N-x)
          if slack>=0:
           credits=np.arange(1,c.B+1)
           p[h,1:,x,0]=slack<=g+beta*credits
           p[h,1:,x,1]=slack<=g+beta*credits-delta
        add(f"budget({g},{beta},{delta})",p)
    for g in [0,8,24,48,96,192]:
      for b in [24,96,192,384]:
       if b>=g: add(f'pressure({g},{b})',pressure(c,g,b))
    return out

def mixture(columns,caps):
    metrics=np.stack([col[1] for col in columns]); A=metrics[:,1:3].T
    res=linprog(-metrics[:,0],A_ub=A,b_ub=caps,A_eq=np.ones((1,len(columns))),b_eq=[1.],bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
    if not res.success: return None
    return res.x@metrics,res.x,-res.ineqlin.marginals

def constrained(c,caps,columns,tol=1e-7):
    cols=list(columns); history=[]
    for iteration in range(120):
      ans=mixture(cols,caps)
      if ans is None: return None
      v,w,dual=ans; new,p=run(c,lam=dual[0],mu=dual[1],opt=True)
      upper=new[0]-dual@new[1:3]+dual@np.array(caps)
      gap=max(0.,upper-v[0]); history.append((iteration,v[0],upper,gap,*dual))
      if gap<=tol or any(np.array_equal(p,col[2]) for col in cols): return v,w,cols,gap,history
      cols.append((f'priced{iteration}',new,p))
    raise RuntimeError('column generation did not converge')

@njit(cache=True)
def simulate(a,q,M,pi,d,H,B,pols,weights,uniforms):
    R=uniforms.shape[0]; N=len(d); out=np.zeros((R,5))
    for i in range(R):
      u=uniforms[i]; k=0; cum=weights[0]
      while k<len(weights)-1 and u[0,0]>=cum: k+=1; cum+=weights[k]
      z=int(u[0,1]>=pi[0]); b=B; x=0; attempts=0; frames=0; time=H
      for t in range(H):
       h=H-t
       if N-x>h: break
       direc=d[x]; pig=u[t,2+direc]<a[z,direc]
       stand=not pig and b>0 and pols[k,h,b,x,z]!=0
       if stand: b-=1; attempts+=1
       if pig or stand:
        frames+=1
        if u[t,4+direc]<q[z,direc]: x+=1
       if x==N: time=t+1; break
       z=int(u[t,6]>=M[z,0])
      out[i,0]=x==N; out[i,1]=attempts; out[i,2]=frames; out[i,3]=time; out[i,4]=x
    return out

def mc(c,cols,w,u):
    w=np.asarray(w); ix=w>1e-10; w=w[ix]; w=w/w.sum()
    ps=np.stack([col[2] for col,keep in zip(cols,ix) if keep]); a,q,M,pi,d=c.arrays()
    return simulate(a,q,M,pi,d,c.H,c.B,ps,w,u)

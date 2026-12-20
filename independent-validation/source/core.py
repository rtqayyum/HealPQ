"""Common model, table evaluation, restricted master problems and pricing."""
from pathlib import Path
import ctypes as ct, csv, sys, itertools, os
import numpy as np
from scipy.optimize import linprog
ROOT=Path(__file__).resolve().parents[1]
RES=ROOT/'results'
sys.path.insert(0,str(ROOT/'src_robust'))
from models import CASES,send_reverse,send_sparse
from verify import load_table
from fractions import Fraction

DP=ct.CDLL(str(ROOT/'source'/'dp.so')).dp
DP.argtypes=[ct.c_void_p]*3+[ct.c_int]+[ct.c_double]*3+[ct.c_int]
DP.restype=None
shape=(33,13,11,2,2)
h,b,x,y,c=np.indices(shape,dtype=np.int16)
S=h-11+x
allowed=(S>=0)&((c==1)|(b>0))
idle=np.zeros(shape,dtype=np.uint8)
def model(m):
    return np.array([*m.arrival,*m.success,m.g,m.r,0],float)/100
def caps(m):return np.array([float(m.attempts),float(m.payload)])
def design(v):
    vs=np.tile(v,(5,1))
    vs[1,:4]*=.75;vs[2,4:8]*=.85;vs[3,9]*=.5;vs[4,10]=.1
    return vs
def call(v,table,prices=None,tau=0,service=0):
    assert table.dtype==np.uint8 and table.flags.c_contiguous and table.shape==shape
    assert v.dtype==np.float64 and v.flags.c_contiguous and len(v)==11
    if prices is not None:assert v[-1]==0
    out=np.empty(5)
    DP(v.ctypes.data,table.ctypes.data,out.ctypes.data,int(prices is not None),
       *(prices if prices is not None else (0,0)),tau,service)
    return out
def write(name,rows):
    with (RES/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def mix(data,limit,tau=0):
    u=np.asarray(data);limit=np.asarray(limit)
    sol=linprog(-(u[:,0]+tau*u[:,3]),A_ub=u[:,1:3].T/limit[:,None],b_ub=[1,1],
        A_eq=np.ones((1,len(u))),b_eq=[1],method='highs',
        options=dict(primal_feasibility_tolerance=1e-10,dual_feasibility_tolerance=1e-10))
    if not sol.success:
        sol=linprog(-(u[:,0]+tau*u[:,3]),A_ub=u[:,1:3].T/limit[:,None],b_ub=[1,1],
          A_eq=np.ones((1,len(u))),b_eq=[1],method='highs-ipm',
          options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,ipm_optimality_tolerance=1e-10,presolve=False))
    if not sol.success:raise ArithmeticError(sol.message)
    return sol.x,sol.x@u,np.maximum(0,-sol.ineqlin.marginals/limit)
def compact(p,w):
    indices=np.where(w>1e-12)[0];weights=w[indices].copy()
    return np.stack([p[i] for i in indices]),weights/weights.sum()
def run_nom(v,limit,tau=0,service=0,fn=None,eps=4.9e-7):
    # A negative-payoff dummy permits initial LP iterates for service obligations.
    # It must have zero final weight in every constrained service result.
    tables=[idle]; vals=[np.array([-100. if service else 0.,0.,0.,0.,0.])]
    upper=np.inf
    for i in range(140):
        w,m,pr=mix(vals,limit,tau)
        if fn is None:
            table=idle.copy();a=call(v,table,pr,tau,service)
        else:table,a=fn(pr)
        upper=min(upper,a[0]+tau*a[3]+pr@(limit-a[1:3]))
        gap=upper-(m[0]+tau*m[3])
        if gap<eps:break
        tables.append(table);vals.append(a)
    assert -2e-8<=gap<eps and (not service or w[0]<1e-12),(gap,i,w)
    return m,gap,compact(tables,w) if fn is None else None,tables
def performance(pair,vs):
    pp,ww=pair
    return np.stack([ww@np.stack([call(v,t) for t in pp]) for v in vs])
def robust(tables,vs,limits):
    # Scale payload and attempt rows separately for numerical conditioning.
    caps=np.broadcast_to(limits,(len(vs),2));n=len(tables)
    mat=np.array([[call(v,p) for p in tables] for v in vs])
    a=np.zeros((3*len(vs),n+1)); k=len(vs)
    a[:k,:n]=-mat[:,:,0];a[:k,n]=1
    a[k:2*k,:n]=mat[:,:,1]/caps[:,0,None];a[2*k:,:n]=mat[:,:,2]/caps[:,1,None]
    sol=linprog(np.r_[np.zeros(n),-1],A_ub=a,b_ub=np.repeat([0,1,1],k),
       A_eq=[np.r_[np.ones(n),0]],b_eq=[1],options=dict(primal_feasibility_tolerance=1e-10,dual_feasibility_tolerance=1e-10))
    assert sol.success,sol.message
    return compact(tables,sol.x[:-1])
def read_new(case):
    folder=ROOT/'src_robust'/os.environ.get('HEALPQ_TABLES','policies')
    pp=[];ww=[]
    with (folder/(case+'_weights.csv')).open() as f:
        for row in csv.DictReader(f):
            p=idle.copy()
            if row['table']!='idle':
                for idx,bs in load_table(folder/row['table']).items():
                    p[(slice(None),)+idx]=np.fromiter(map(int,bs),np.uint8)
            pp.append(p);ww.append(float(Fraction(row['weight'])))
    return np.stack(pp),np.array(ww)
def save(name,pair):
    np.savez_compressed(RES/(name+'.npz'),tables=pair[0],weights=pair[1])
def read(name):
    with np.load(RES/(name+'.npz')) as f:return f['tables'],f['weights']
def review_rule(reverse):
    p=idle.copy()
    for idx in np.ndindex(shape):
        if allowed[idx]:p[idx]=(send_reverse if reverse else send_sparse)(*idx)
    return p
def project(table):
    # Hamming projection of each feasible h sequence onto a single step.
    proj=idle.copy()
    for j in range(11):
        data=table[11-j:,:,j].reshape(22+j,-1).astype(np.int16)
        s=np.vstack([np.zeros(data.shape[1],int),np.cumsum(2*data-1,axis=0)])
        left=s.argmax(axis=0); right=s.argmin(axis=0)
        early=(s.max(axis=0)>=s[-1]-s.min(axis=0))
        pos=np.arange(len(data))[:,None]
        proj[11-j:,:,j]=np.where(early,pos<left,pos>=right).reshape(len(data),13,2,2)
    return proj

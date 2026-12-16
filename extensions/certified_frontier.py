"""Exact rational pricing and feasible-mixture certificates for HealPQ.
The floating LP proposes supports/prices, never certifies bounds.
Run python certified_frontier.py [case-index]; all six by default.
"""
from fractions import Fraction as F
from itertools import combinations
from math import lcm
from pathlib import Path
import csv,json,sys,time
import numpy as np
from scipy.optimize import linprog
CASES=[('Balanced',((38,38),(16,16)),((96,96),(40,40)),12,35,'6.000000000000007','11.946948783312909'),('Sparse',((13,13),(5,5)),((96,96),(40,40)),12,35,'5.999999999999999','8.739930514085815'),('Asymmetric',((65,8),(28,3)),((96,93),(40,30)),12,35,'6.0000000000000036','12.183597679823103'),('Long outages',((37,37),(8,8)),((96,96),(10,10)),10,10,'6.000000000000003','10.447298952302853'),('Reverse bottleneck',((48,24),(17,9)),((98,71),(45,14)),14,30,'6.000000000000002','12.999999999999995'),('Chatty',((73,73),(40,40)),((96,96),(40,40)),12,35,'3.908739230980689','12.999999999999998')]
H,B,D=32,12,(0,)*5+(1,)*5+(0,)
Q=100**3
OUT=Path(__file__).parent/'results'

def oracle(case,prices,optional=False,H=H,B=B,D=D):
    """Integer numerators for P,A,F over Q**h; ties choose idle."""
    _,a,q,gb,bg,*_=case;n=len(D);M=np.array([[100-gb,gb],[bg,100-bg]],dtype=object)
    l,m=map(F,prices);den=lcm(l.denominator,m.denominator);coef=np.array([den,-int(l*den),-int(m*den)],dtype=object)
    a=np.array(a,dtype=object)[:,list(D)].T[None,:,:,None];q=np.array(q,dtype=object)[:,list(D)].T[None,:,:,None]
    old=np.zeros((B+1,n+1,2,3),dtype=object);old[:,n,:,0]=1
    for h in range(1,H+1):
        scale=Q**h
        t=np.stack([M[z,0]*old[:,:,0,:]+M[z,1]*old[:,:,1,:] for z in (0,1)],axis=2)
        idle=100*t[:,:n];pig=q*t[:,1:]+(100-q)*t[:,:n];pig[:,:,:,2]+=scale//100
        alone=pig[:-1].copy();alone[:,:,:,1]+=scale//100
        no=idle.copy();no[1:]=np.where(((alone-idle[1:])*coef).sum(axis=-1)[...,None]>0,alone,idle[1:])
        if optional:pig=np.where(((pig-idle)*coef).sum(axis=-1)[...,None]>0,pig,idle)
        old[:,:n]=a*pig+(100-a)*no;old[:,:max(0,n-h)]=0;old[:,n,:,0]=scale
    return tuple(F(int(v),(gb+bg)*Q**H) for v in bg*old[B,0,0]+gb*old[B,0,1])

def solve(A,b):
    a=[list(map(F,row))+[F(v)] for row,v in zip(A,b)];n=len(b)
    for i in range(n):
        k=next((k for k in range(i,n) if a[k][i]),None)
        if k is None:return None
        a[i],a[k]=a[k],a[i];s=a[i][i];a[i]=[v/s for v in a[i]]
        for k in range(n):
            if k!=i:
                s=a[k][i];a[k]=[v-s*w for v,w in zip(a[k],a[i])]
    return [row[-1] for row in a]

def primal(cols,caps,support):
    best=None
    for n in range(1,min(3,len(support))+1):
        for ids in combinations(support,n):
            for active in combinations((1,2),n-1):
                w=solve([[1]*n]+[[cols[i][j] for i in ids] for j in active],[1]+[caps[j-1] for j in active])
                if w is None or min(w)<0:continue
                v=tuple(sum(wk*cols[i][j] for i,wk in zip(ids,w)) for j in range(3))
                if v[1]>caps[0] or v[2]>caps[1]:continue
                if best is None or v[0]>best[0][0]:best=(v,ids,w)
    return best

def certificate(case,optional):
    caps=tuple(F(s)+F('0.0000000001') for s in case[-2:]);cols=[];ps=[]
    def add(p):
        p=tuple(map(F,p));v=oracle(case,p,optional)
        if v not in cols:cols.append(v);ps.append(p)
        return v
    for p in [(0,0),(1,0),(0,1),(1,1),(.01,.01),(.02,0),(0,.02),(.1,0),(0,.1),(.05,.01)]:add(tuple(F(str(x)) for x in p))
    best=None;upper=F(1);upper_price=None;history=[]
    for it in range(100):
        arr=np.array(cols,float);res=linprog(-arr[:,0],A_ub=arr[:,1:].T,b_ub=np.array(caps,float),A_eq=np.ones((1,len(cols))),b_eq=[1],bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
        if not res.success:raise RuntimeError((case[0],optional,res.message))
        support=sorted(set(list(np.flatnonzero(res.x>1e-12))+[0,1,2]+list(range(max(0,len(cols)-3),len(cols)))))
        low=primal(cols,caps,support)
        if low is not None and (best is None or low[0][0]>best[0][0]):best=low
        prices=tuple(F(str(max(0.,float(x)))) for x in -res.ineqlin.marginals)
        v=add(prices);u=v[0]-prices[0]*v[1]-prices[1]*v[2]+sum(x*y for x,y in zip(prices,caps))
        if u<upper:upper=u;upper_price=prices
        if best is not None:
            gap=upper-best[0][0];assert gap>=0
            history.append([it,float(best[0][0]),float(upper),float(gap)])
            if gap<=F('0.0000002'):break
    if best is None or gap>F('0.0000002'):raise RuntimeError((case[0],optional,'certificate did not converge',history[-1]))
    v,ids,w=best
    return {'case':case[0],'class':'optional' if optional else 'forced','lower':float(v[0]),'upper':float(upper),'gap':float(gap),'A':float(v[1]),'frames':float(v[2]),'A_cap':float(caps[0]),'F_cap':float(caps[1]),'iterations':it+1,'columns':len(cols),'exact':{'caps':list(map(str,caps)),'lower_metrics':list(map(str,v)),'upper':str(upper),'upper_prices':list(map(str,upper_price)) if upper_price else None,'mixture':[{'prices':list(map(str,ps[i])),'metrics':list(map(str,cols[i])),'weight':str(wk)} for i,wk in zip(ids,w)],'history':history}}

def verify(case,r):
    e=r['exact'];opt=r['class']=='optional';caps=list(map(F,e['caps']));assert caps==[F(s)+F('0.0000000001') for s in case[-2:]]
    weights=[F(x['weight']) for x in e['mixture']];assert min(weights)>=0 and sum(weights)==1
    vs=[oracle(case,x['prices'],opt) for x in e['mixture']];assert all(v==tuple(map(F,x['metrics'])) for v,x in zip(vs,e['mixture']))
    L=tuple(sum(w*v[j] for w,v in zip(weights,vs)) for j in range(3));assert L==tuple(map(F,e['lower_metrics'])) and L[1]<=caps[0] and L[2]<=caps[1]
    if e['upper_prices'] is None:U=F(1)
    else:
        p=tuple(map(F,e['upper_prices']));assert min(p)>=0;v=oracle(case,p,opt);U=v[0]+sum(t*(c-m) for t,c,m in zip(p,caps,v[1:]))
    assert U==F(e['upper']) and 0<=U-L[0]<=F('0.0000002')
    return float(U-L[0])

def main():
    OUT.mkdir(exist_ok=True);tiny=('tiny',((0,0),(0,0)),((100,100),(100,100)),10,10,'1','1')
    assert oracle(tiny,(0,0),False,H=1,B=1,D=(0,))==(F(1),F(1),F(1))
    assert oracle(tiny,(0,0),False,H=1,B=0,D=(0,))==(F(0),F(0),F(0))
    for i in ([int(sys.argv[1])] if len(sys.argv)>1 else range(6)):
        rows=[];start=time.monotonic()
        for opt in (False,True):
            r=certificate(CASES[i],opt);verify(CASES[i],r);rows.append(r);print(CASES[i][0],r['class'],r['lower'],r['upper'],r['gap'],flush=True)
        (OUT/f'certificate_{i}.json').write_text(json.dumps(rows,indent=2));print('Verified both certificates; seconds',round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':main()

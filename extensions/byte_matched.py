"""Model-derived expected data+ACK UDP payload accounting and matched-byte optimization.

Uses the synthetic replay convention: each failed exchange is data-erased or ACK-erased
with equal conditional probability. Therefore ACK emitted probability is (1+q)/2;
expected UDP payload of an attempted 304-byte data frame is 328+24*q bytes.
This is not measured network traffic or calibrated packet/PHY overhead.
"""
from certified_frontier import CASES,H,B,D,F,OUT
from phase_aware_guard import candidates,carrier_filters
from selective_guard import library as original_lib
from scipy.optimize import linprog
import numpy as np
import json,csv,time,sys

N=len(D)

def arrays(c):
    _,a,q,gb,bg,*_=c
    a=np.array(a,float)[:,list(D)].T/100
    q=np.array(q,float)[:,list(D)].T/100
    M=np.array([[100-gb,gb],[bg,100-bg]],float)/100
    pi=np.array([bg,gb],float)/(bg+gb)
    return a,q,M,pi

def eval_batch(c,stands,pigs):
    """Return [P,A,W,F] for each 4D policy in stands,pigs; vectorized all policies."""
    a,q,M,pi=arrays(c)
    a=a[None,None,:,: ,None];q=q[None,None,:,:,None];wc=(328+24*q)
    old=np.zeros((len(stands),B+1,N+1,2,4),float);old[:,:,N,:,0]=1
    for h in range(1,H+1):
        t=np.stack([M[z,0]*old[:,:,:,0]+M[z,1]*old[:,:,:,1] for z in (0,1)],axis=3)
        idle=t[:,:,:N];p=q*t[:,:,1:]+(1-q)*idle;p[:,:,:,:,2]+=wc[0,0,:,:,0];p[:,:,:,:,3]+=1
        s=p[:,:-1].copy();s[:,:,:,:,1]+=1
        no=idle.copy();no[:,1:]=np.where(stands[:,h,1:,...,None],s,idle[:,1:])
        p=np.where(pigs[:,h,...,None],p,idle)
        old[:,:,:N]=a*p+(1-a)*no
        old[:,:,:max(0,N-h)]=0
    return pi[0]*old[:,B,0,0]+pi[1]*old[:,B,0,1]

def guard_byte(c):
    st=time.monotonic();orig_s,orig_p=original_lib(c);pigs=carrier_filters(c)
    vals=[];names=[]
    for start in range(0,len(orig_s),12):
        batch=orig_s[start:start+12];bs=np.stack([x[1] for x in batch])
        for pname,carrier in orig_p:
            vals.extend(eval_batch(c,bs,np.stack([carrier]*len(batch))))
            names.extend([f'{label}+{pname}' for label,_ in batch])
    batch=[];labs=[]
    for name,s in candidates(c):
        batch.append(s);labs.append(name)
        if len(batch)==32:
            bs=np.stack(batch)
            for pname,carrier in pigs:
                vals.extend(eval_batch(c,bs,np.stack([carrier]*len(batch))))
                names.extend([f'{label}+{pname}' for label in labs])
            batch=[];labs=[]
    if batch:
        bs=np.stack(batch)
        for pname,carrier in pigs:
            vals.extend(eval_batch(c,bs,np.stack([carrier]*len(batch))))
            names.extend([f'{label}+{pname}' for label in labs])
    arr=np.asarray(vals)
    cap_A=float(F(c[-2])+F('0.0000000001'));cap_W=352*float(F(c[-1])+F('0.0000000001'))
    res=linprog(-arr[:,0],A_ub=arr[:,[1,2]].T,b_ub=[cap_A,cap_W],A_eq=np.ones((1,len(arr))),b_eq=[1],bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
    if not res.success:raise ValueError((c[0],res.message))
    v=res.x@arr;supp=[{'policy':names[i],'weight':float(res.x[i]),'metrics':arr[i].tolist()} for i in np.flatnonzero(res.x>1e-9)]
    return {'baseline':{'success':float(v[0]),'attempts':float(v[1]),'udp_bytes':float(v[2]),'frames':float(v[3])},'A_cap':cap_A,'W_cap':cap_W,'count':len(vals),'support':supp,'runtime_seconds':time.monotonic()-st}

def oracle(c,lam,mu,opt=True):
    a,q,M,pi=arrays(c)
    wc=328+24*q;v=np.zeros((H+1,B+1,N+1,2,4));p=np.zeros((H+1,B+1,N,2,2),bool);v[:,:,N,:,0]=1
    for h in range(1,H+1):
        for b in range(B+1):
            for x in range(N):
                if N-x>h:continue
                for z in range(2):
                    qq=q[x,z];aa=a[x,z];kk=wc[x,z]
                    idle=M[z]@v[h-1,b,x]
                    pig=qq*(M[z]@v[h-1,b,x+1])+(1-qq)*idle+np.array([0,0,kk,1])
                    stand=np.zeros(4)
                    if b>0:stand=qq*(M[z]@v[h-1,b-1,x+1])+(1-qq)*(M[z]@v[h-1,b-1,x])+np.array([0,1,kk,1])
                    no=bool(b>0 and stand[0]-lam*stand[1]-mu*stand[2]>idle[0]-lam*idle[1]-mu*idle[2]+1e-13)
                    use=bool(not opt or pig[0]-lam*pig[1]-mu*pig[2]>idle[0]-lam*idle[1]-mu*idle[2]+1e-13)
                    p[h,b,x,z]=[no,use]
                    v[h,b,x,z]=aa*(pig if use else idle)+(1-aa)*(stand if no else idle)
    return pi@v[H,B,0],p

def optimize(c,caps,tol=5e-7):
    # all-idle is feasible even if both expected budgets are zero
    idle=np.zeros((H+1,B+1,N,2,2),bool)
    cols=[(np.zeros(4),idle)]
    columns_seen={idle.tobytes()}; history=[]
    for it in range(150):
        v=np.array([x[0] for x in cols]); lp=linprog(-v[:,0],A_ub=v[:,[1,2]].T,b_ub=caps,A_eq=np.ones((1,len(cols))),b_eq=[1],bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
        if not lp.success:raise RuntimeError((c[0],lp.message))
        prices=np.maximum(0.,-lp.ineqlin.marginals)
        val,pol=oracle(c,*prices,True)
        upper=val[0]-prices@val[[1,2]]+prices@caps
        lower=-lp.fun;gap=upper-lower
        history.append([it,lower,upper,gap,float(prices[0]),float(prices[1])])
        if gap<=tol or pol.tobytes() in columns_seen:
            if gap>tol:raise RuntimeError((c[0],'stalled',gap))
            result=lp.x@v
            return {'success':float(result[0]),'attempts':float(result[1]),'udp_bytes':float(result[2]),'frames':float(result[3]),'upper':float(upper),'gap':float(gap),'iterations':it+1,'support':[{'weight':float(lp.x[j]),'prices':cols[j][2] if len(cols[j])>2 else None} for j in np.flatnonzero(lp.x>1e-8)],'history':history}
        cols.append((val,pol,list(map(float,prices))));columns_seen.add(pol.tobytes())
    raise RuntimeError((c[0],'no convergence'))

def run(c):
    start=time.monotonic();g=guard_byte(c);A=g['baseline']['attempts'];W=g['baseline']['udp_bytes']
    # compare to the Guard's *realized* mean bytes, not only to a shared declared ceiling
    heal=optimize(c,np.array([A+1e-8,W+1e-7]))
    out={'case':c[0],**g,'heal':heal,'gain_pp':100*(heal['success']-g['baseline']['success']),'resource_gap_attempts':heal['attempts']-A,'resource_gap_bytes':heal['udp_bytes']-W,'elapsed_seconds':time.monotonic()-start}
    (OUT/f'byte_matched_{CASES.index(c)}.json').write_text(json.dumps(out,indent=2))
    print('BYTES:',c[0], 'guard',g['baseline']['success'],'heal',heal['success'],'gain_pp',out['gain_pp'],'guard_A',A,'guard_W',W,'heal_A',heal['attempts'],'heal_W',heal['udp_bytes'],'secs',out['elapsed_seconds'],flush=True)
    return out

if __name__=='__main__':
    inds=list(map(int,sys.argv[1:])) if len(sys.argv)>1 else list(range(6))
    for i in inds:run(CASES[i])

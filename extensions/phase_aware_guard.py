"""Phase-aware Guard baseline. No claims of production, measured network, or global Guard optimality.

Both policies have identical slot information, safe-stopping semantics, and expected attempt/frame caps.
Good and poor standalone send thresholds are separately tuned for the key, ciphertext/confirmation phases.
A finite family of carrier-use filters (including forced piggyback and carrier-skipping) is crossed
with the phase-aware standalone library. Every candidate is evaluated exactly under the authored
probability model up to floating round-off; the mixture LP is numerical.
"""
from certified_frontier import CASES,H,B,D,F,OUT
from selective_guard import evaluate,library as original_lib
from itertools import product
from scipy.optimize import linprog
import numpy as np
import json, csv, time

GRID=(-1,0,2,4,6,8,12,18,32)


def candidates(c):
    n=len(D)
    h=np.arange(H+1)[:,None,None,None]
    b=np.arange(B+1)[None,:,None,None]
    x=np.arange(n)[None,None,:,None]
    z=np.arange(2)[None,None,None,:]
    slack=h-(n-x)
    valid=(h>0)&(slack>=0)&(b>0)
    shape=(H+1,B+1,n,2)
    thresholds=[(g,d) for g in GRID for d in GRID if d<=g]
    for (g0,d0),(g1,d1) in product(thresholds,repeat=2):
        cut=np.where(x<5,np.where(z==0,g0,d0),np.where(z==0,g1,d1))
        table=np.broadcast_to(valid&(slack<=cut),shape).copy()
        yield f'phase({g0},{d0};{g1},{d1})',table


def carrier_filters(c):
    n=len(D)
    h=np.arange(H+1)[:,None,None,None];x=np.arange(n)[None,None,:,None]
    z=np.arange(2)[None,None,None,:];slack=h-(n-x)
    shape=(H+1,B+1,n,2)
    # Every action feasible to the optimizer can be represented. Finite guard library
    # intentionally restricts rules, not the underlying admissible actions.
    choices=[('always',np.ones(shape,bool)),('never',np.zeros(shape,bool)),
             ('good_only',np.broadcast_to(z==0,shape)),('poor_only',np.broadcast_to(z==1,shape)),
             ('key_only',np.broadcast_to(x<5,shape)),('cipher_only',np.broadcast_to(x>=5,shape)),
             ('good_or_key',np.broadcast_to((z==0)|(x<5),shape)),
             ('tight_slack4',np.broadcast_to(slack<=4,shape)),
             ('tight_slack12',np.broadcast_to(slack<=12,shape))]
    return choices


def run(c,write=False):
    st=time.monotonic();n=len(D);pc=carrier_filters(c)
    measured=[];names=[]
    orig_stand,orig_pig=original_lib(c)
    # Preserve all prior selective-Guard candidates; adding phase-aware thresholds can only improve.
    for start in range(0,len(orig_stand),12):
        for oname,p in orig_pig:
            batch=orig_stand[start:start+12]
            vals=evaluate(c,np.stack([x[1] for x in batch]),np.stack([p]*len(batch)))
            measured.extend(vals);names.extend(f'{name}+{oname}' for name,_ in batch)
    # Phase-aware policy family crossed with carrier filters: hard-to-beat transparent baseline.
    batch=[];labs=[]
    for name,table in candidates(c):
        batch.append(table);labs.append(name)
        if len(batch)==32:
            bs=np.stack(batch)
            for pname,carrier in pc:
                vals=evaluate(c,bs,np.stack([carrier]*len(batch)))
                measured.extend(vals);names.extend(f'{label}+{pname}' for label in labs)
            batch=[];labs=[]
    if batch:
        bs=np.stack(batch)
        for pname,carrier in pc:
            measured.extend(evaluate(c,bs,np.stack([carrier]*len(batch))))
            names.extend(f'{label}+{pname}' for label in labs)
    arr=np.asarray(measured,float);caps=np.array([float(F(s)+F('0.0000000001')) for s in c[-2:]])
    lp=linprog(-arr[:,0],A_ub=arr[:,1:].T,b_ub=caps,A_eq=np.ones((1,len(arr))),b_eq=[1],bounds=(0,None),method='highs',options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
    if not lp.success:raise RuntimeError((c[0],lp.message))
    v=lp.x@arr
    support=[{'rule':names[i],'weight':float(lp.x[i]),'probability':float(arr[i,0]),'attempts':float(arr[i,1]),'frames':float(arr[i,2])} for i in np.flatnonzero(lp.x>1e-9)]
    out={'case':c[0],'phase_aware_guard_success':float(v[0]),'standalone':float(v[1]),'frames':float(v[2]),'caps_attempts':float(caps[0]),'caps_frames':float(caps[1]),'candidate_count':len(arr),'support':support,'elapsed_seconds':time.monotonic()-st,'class':'finite phase-aware four-threshold Guard with nine carrier filters plus original selective Guard'}
    if write:
        OUT.mkdir(exist_ok=True)
        path=OUT/f'phase_aware_{CASES.index(c)}.json';path.write_text(json.dumps(out,indent=2))
    print(c[0], 'baseline',float(v[0]),'candidates',len(arr),'seconds',round(out['elapsed_seconds'],2),flush=True)
    return out

if __name__=='__main__':
    rows=[run(c,True) for c in CASES]
    with (OUT/'phase_aware_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['case','phase_aware_guard_success','standalone','frames','caps_attempts','caps_frames','candidate_count','elapsed_seconds']);w.writeheader();w.writerows({k:r[k] for k in w.fieldnames} for r in rows)

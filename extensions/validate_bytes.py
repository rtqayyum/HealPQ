"""Independent forward-flow verification of statewise byte-accounted DP metrics."""
from certified_frontier import CASES,H,B,D,OUT
from byte_matched import arrays,oracle,eval_batch
import numpy as np,json,random


def forward(c,p):
    a,q,M,pi=arrays(c);mass={(B,0,z):float(pi[z]) for z in range(2)}
    ans=np.zeros(4,float)
    for h in range(H,0,-1):
        nxt={}
        for (b,x,z),v in mass.items():
            if len(D)-x>h:continue
            aa=a[x,z];qq=q[x,z];W=328+24*qq
            for carrier,prob in ((0,1-aa),(1,aa)):
                if not prob:continue
                used=bool(p[h,b,x,z,carrier]);cost=int(used);bb=b-(int(used and not carrier));
                assert bb>=0
                ans[1]+=v*prob*int(used and not carrier)
                ans[2]+=v*prob*cost*W
                ans[3]+=v*prob*cost
                for delivered,pd in ((1,qq if used else 0),(0,1-qq if used else 1)):
                    if not pd:continue
                    xx=x+delivered
                    if xx==len(D):ans[0]+=v*prob*pd
                    elif len(D)-xx<=h-1:
                        for zz in (0,1):
                            key=(bb,xx,zz)
                            nxt[key]=nxt.get(key,0)+v*prob*pd*M[z,zz]
        mass=nxt
    return ans

def main():
    rr=[]
    for i,c in enumerate(CASES):
        for lam,mu in ((0.,0.),(.05,.0001),(.005,.0008),(.12,.002)):
            v,p=oracle(c,lam,mu)
            direct=forward(c,p)
            batch=eval_batch(c,p[None,:,:,:,:,0],p[None,:,:,:,:,1])[0]
            err=max(np.max(abs(v-direct)),np.max(abs(v-batch)))
            assert err<1e-10,(c[0],lam,mu,err,v,direct,batch)
            rr.append({'case':c[0],'price_A':lam,'price_W':mu,'max_abs_error':float(err)})
    report={'checks':len(rr),'maximum_absolute_error':max(r['max_abs_error'] for r in rr),'details':rr}
    (OUT/'byte_validation.json').write_text(json.dumps(report,indent=2));print('passed',len(rr),'checks','max error',report['maximum_absolute_error'])
if __name__=='__main__':main()

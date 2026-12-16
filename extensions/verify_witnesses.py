"""Verify compact published certificates without running the optimizer."""
from certified_frontier import CASES, F, oracle, solve, OUT
import json

def verify_all():
    ws=json.loads((OUT/'witnesses.json').read_text());assert len(ws)==12
    for w in ws:
        c=next(c for c in CASES if c[0]==w['case']);opt=w['cls']=='optional';caps=[F(s)+F('0.0000000001') for s in c[-2:]]
        vs=[oracle(c,p,opt) for p in w['prices']];n=len(vs);act=w['active'];assert len(act)==n-1
        weights=solve([[1]*n]+[[v[j] for v in vs] for j in act],[1]+[caps[j-1] for j in act]);assert weights is not None and min(weights)>=0 and sum(weights)==1
        L=tuple(sum(t*v[j] for t,v in zip(weights,vs)) for j in range(3));assert L[1]<=caps[0] and L[2]<=caps[1]
        p=list(map(F,w['upper']));assert min(p)>=0;v=oracle(c,p,opt);U=v[0]+sum(t*(cap-m) for t,cap,m in zip(p,caps,v[1:]));assert 0<=U-L[0]<=F('0.0000002')
        print(w['case'],w['cls'],float(L[0]),float(U),float(U-L[0]))
    print('All 12 compact witnesses verified with exact arithmetic.')
if __name__=='__main__':verify_all()

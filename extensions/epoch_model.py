"""Exhaustive finite-state check of ideal authenticated stop-and-wait semantics.
Not a cryptographic prover: authentic current-epoch messages cannot be forged.
Each state (epoch, acknowledged, accepted, outstanding) abstracts transcript.
"""
from collections import deque
from pathlib import Path
import json
N=11

def successors(s,exposed=False):
    e,a,r,o=s
    # Old/wrong-epoch, wrong-direction/type and stale frames are ignored.
    yield 'erase/delay/ignore replay',s
    if a<N and not o:yield 'emit current data',(e,a,r,True)
    if a<N and o:
        # Current authentic data may be replayed; duplicate is idempotent.
        if r==a:yield 'deliver current data',(e,a,r+1,True)
        if r==a+1:
            yield 'deliver duplicate current data',s
            yield 'deliver authentic ACK',(e,a+1,r,False)
    if a==r==N and e==0:yield 'authorize distinct new epoch',(1,0,0,False)
    if exposed and a<N and o:
        yield 'forged ACK with exposed authentication key',(e,a+1,r,False)

def check(exposed):
    initial=(0,0,0,False);seen={initial};todo=deque([initial]);parent={};edges=0;one_sided=False;bad=None
    while todo:
        s=todo.popleft();e,a,r,o=s
        if not (0<=a<=r<=min(a+1,N)) or (r>a and not o):bad=s;break
        if r==N and a<N:one_sided=True
        for label,t in successors(s,exposed):
            edges+=1
            if t not in seen:seen.add(t);parent[t]=(s,label);todo.append(t)
    trace=[]
    if bad is not None:
        s=bad
        while s!=initial:
            prev,label=parent[s];trace.append({'action':label,'state':s});s=prev
        trace.reverse()
    return {'exposed_authentication':exposed,'states_discovered':len(seen),'edges_examined':edges,'invariant_pass':bad is None,'one_sided_confirmation_reachable':one_sided,'counterexample':trace}

if __name__=='__main__':
    report=[check(False),check(True)]
    assert report[0]['invariant_pass'] and report[0]['one_sided_confirmation_reachable']
    assert not report[1]['invariant_pass'] and report[1]['counterexample']
    out=Path(__file__).parent/'results';out.mkdir(exist_ok=True);(out/'epoch_model.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

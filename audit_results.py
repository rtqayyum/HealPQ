"""Check consistency of retained result tables, raw arrays and figures."""
from pathlib import Path
import pandas as pd,numpy as np,json
P=Path(__file__).parent; R=P/'results'
m=pd.read_csv(R/'matched.csv'); assert len(m)==6
assert (m.heal_A<=m.guard_A+1e-7).all() and (m.heal_F<=m.guard_F+1e-7).all()
assert np.allclose(m.gain_pp,100*(m.heal_p-m.guard_p)); assert m.gap.max()<1e-7
f=pd.read_csv(R/'frontier.csv'); assert len(f)==42 and f.gap.max()<1e-7
for i in range(6):
    ep=np.load(R/f'episodes_{i}.npz'); assert len(ep.files)==6
    for name in ep.files:
        a=ep[name]; assert a.shape==(40000,5); assert (a[:,1]<=12).all(); assert (a[:,2]>=a[:,1]).all(); assert ((a[:,4]==11)==(a[:,0]==1)).all()
r=pd.read_csv(R/'robust.csv'); rr=r[r.feasible==1]; assert (rr.standalone<=6+1e-6).all() and (rr.frames<=rr.frame_cap+1e-6).all(); assert len(r[(r.case=='Chatty')&(r.frame_cap==13)&(r.feasible==0)])==8
c=pd.read_csv(R/'crypto_replay.csv'); assert len(c)==384 and c.success.sum()==339 and c.app_records.sum()==678 and c.negative_rejected.sum()==2304
assert (c.model_agreement==1).all() and (c.old_key_rejected==c.app_records).all() and (c.app_tamper_rejected==c.app_records).all()
assert (c.udp_payload_bytes==304*c.frames+48*c.acks).all() and (c.reserved_bytes==352*c.frames).all()
assert (c[c.success==1].kem_equal==1).all(); assert len(list((P/'figures').glob('fig*.pdf')))==10
v=json.loads((R/'validation.json').read_text()); assert v['max_occupation_abs_error']<1e-7 and v['max_forward_abs_error']<1e-9
print('Archive checks passed: six primary cases; 42 frontier points; 1,440,000 policy outcomes; 384 cryptographic replays; all resource/certificate/byte and figure checks.')

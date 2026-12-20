"""Consistency tests for the archived run. Run from anywhere after generating results."""
from pathlib import Path
from fractions import Fraction as F
import numpy as np
import pandas as pd
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'source'))
from extract_metadata import stream
assert list(stream('D',['[00:01] <abc> xyz: sample','[00:02] <xyz> abc: reply'],{}))==[('D',1,1,0),('D',2,1,1)]
def df(name):return pd.read_csv(root/'results'/(name+'.csv'))
def test():
    assert __debug__
    assert len(df('nominal'))==54 and len(df('graph'))==8 and len(df('frontier'))==42
    for row in df('nominal_certificates').itertuples():
        assert F(0)<=F(row.upper)-F(row.lower)<=F(5,10**7)
    v=df('robust_exact')
    assert len(v)==10 and v.Within_expected_caps.all()
    for case,n in [('Sparse',1),('Reverse',4)]:
        r=df('robust').query("case==@case and policy=='Refined'")
        x=v[v.Case==case]
        np.testing.assert_allclose(r.prob,x.Completion_pct/100,atol=1e-10,rtol=0)
        np.testing.assert_allclose(r.A,x.Expected_attempts,atol=1e-9,rtol=0)
        np.testing.assert_allclose(r.W,x.Expected_UDP_bytes,atol=1e-7,rtol=0)
        c=df('certified').query('case==@case')
        g=c.query("policy=='RobustGuard'");s=c.query("policy=='Strict'")
        assert len(g)==len(s)==5 and set(g.model)==set(s.model)==set(range(5))
        g=g.sort_values('model')
        s=s.sort_values('model')
        assert s.p.min()>g.p.min()
        for i,j in zip(s.itertuples(),g.itertuples()):
            assert F(i.exact_A)<=F(j.exact_A) and F(i.exact_W)<=F(j.exact_W)
        assert len(df('holdout').query('case==@case and policy=="Refined"'))==12
        for k in range(5):
            with np.load(root/'results'/f'paths_robust_{n}_{k}.npz') as data:
                assert len(data.files)==6 and all(x.shape==(30000,7) for x in data.values())
    udp=df('udp_trials');assert len(udp)==8356 and udp.attempts.max()<=12 and (udp.bytes<=352*32).all()
    assert (udp.complete==(udp.x==11)).all()
    assert len(df('monte_carlo'))==84 and df('monte_carlo').n.sum()==2760000
    w=df('windows_2');train=w.query('split=="train"');later=w.query('split=="test"')
    assert not (set(train.key)&set(later.key)) and len(later)==170
    if (root/'data/addresses.csv').is_file():
        addresses=pd.read_csv(root/'data'/'addresses.csv')
        days=pd.read_csv(root/'data'/'days.csv')
        assert addresses.groupby('date').size().to_dict()==days.set_index('date').eligible_addresses.to_dict()
        assert len(days)==21 and len(addresses)==1301
    assert len(later)==170 and len(train)==250 and (later.r==0).sum()==123
    assert (later.f+later.r==0).sum()==79
    sample=df('traffic_costs').query("policy=='Refined' and target=='RobustGuard'").set_index('case')
    assert sample.loc['Sparse','difference']>0 and sample.loc['Reverse','difference']<0
    assert df('traffic_validation').deltaP.abs().max()<.012
    assert df('compound_exact').Within_expected_caps.all() and len(df('compound_exact'))==22
    assert df('monte_carlo').eval('abs(p-modelP)').max()<.02
    assert df('coupling').eval('actual<=eta').all()
    for file in (root/'results').glob('*.npz'):
        if file.name.startswith('paths_'):continue
        with np.load(file) as p:
            assert abs(p['weights'].sum()-1)<1e-9 and p['weights'].min()>=0
            assert not p['tables'][:,:,0,:,:,0].any()
    print('Passed. Checked nominal certificates, refined and matched budgets, sample sizes, trace separation and policy files.')
if __name__=='__main__':test()

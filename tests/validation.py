"""Tests of the frozen study, disjoint external split and deployment outputs."""
from pathlib import Path
import sys,hashlib
import numpy as np,pandas as pd
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'source'))
from reserve import Account
def csv(name):return pd.read_csv(root/'results'/(name+'.csv'))
def main():
    if not __debug__:raise RuntimeError('use python without -O')
    if (root/'data/addresses.csv').is_file():
        for manifest in ['plan.sha256','plan_update.sha256']:
            for line in (root/'validation'/manifest).read_text().splitlines():
                hashval,file=line.split()
                assert hashlib.sha256((root/file).read_bytes()).hexdigest()==hashval
        ext=root/'data'/'external'
        dates=pd.read_csv(ext/'days.csv');msg=pd.read_csv(ext/'events.csv')
        assert len(dates)==236 and dates.status.eq('complete').sum()==102 and len(msg)==676
        assert set(msg.date.str[:4])=={'2025'} and set(pd.read_csv(root/'data'/'addresses.csv').date.str[:4])=={'2024'}
        assert (msg.groupby(['source','date','pair']).minute.diff().dropna()>=0).all()
        assert not dates.duplicated(['source','date']).any()
        assert msg.groupby(['source','date']).size().to_dict()==dates.query('events>0').set_index(['source','date']).events.to_dict()
    v=csv('external_windows')
    assert len(v)==264 and v.date.nunique()==37 and (v.fwd+v.rev==0).sum()==151
    assert len(csv('external_per_window'))==264*7*2
    raw=csv('external_summary').query("width==2 and prior==0 and source=='All'").set_index(['case','policy'])
    check=csv('external_per_window').groupby(['case','policy'])[['p','A','W']].mean()
    np.testing.assert_allclose(check,raw.loc[check.index,['p','A','W']])
    shifts=csv('new_shifts')
    assert len(shifts)==512*7 and len(csv('new_shifts_summary'))==14
    assert shifts.query("policy=='Refined'").groupby('case').over.sum().to_dict()=={'Sparse':47,'Reverse':68}
    for case in ['Sparse','Reverse']:
        assert abs(raw.loc[(case,'Reserve'),'p']-raw.loc[(case,'PriceReserve'),'p'])<1e-4
        assert raw.loc[(case,'RobustGuard'),'p']<raw.loc[(case,'Refined'),'p']<raw.loc[(case,'PricePool'),'p']
    assert len(csv('external_wifi'))==3*5*2*7
    udp=csv('external_udp')
    assert len(udp)==7392 and udp.complete.sum()==1527 and udp.duplicates.sum()==960
    assert not udp.duplicated(['case','policy','guarded','window']).any()
    assert udp.groupby(['case','policy','guarded']).size().eq(264).all()
    assert (udp.complete==(udp.progress==11)).all()
    assert (udp.attempts<=12).all() and (udp.bytes>=udp.frames*304).all()
    assert (udp.bytes<=udp.frames*352).all()
    assert len(csv('account_structural'))==14*7
    for name,n in [('structural',1960000),('external',473088),('shifts',7340032)]:
        t=csv('account_'+name)
        assert t.n.sum()==n and t.prefix_over.sum()==0 and t.noRefund_prefix_over.sum()==0
        assert (t.ACap<=6).all() and (t.WCap<=np.where(t.case=='Sparse',3076.455541,4576)).all()
        np.testing.assert_allclose(t.pCap-t.p,(t.wins-t.losses)/t.n,atol=1e-12)
    d=csv('account_external').groupby(['case','policy'])
    temp=pd.concat([d.apply(lambda v:np.average(v.p,weights=v.n),include_groups=False).rename('mc'),raw.p],axis=1)
    assert (temp.mc-temp.p).abs().max()<.015
    for allow in [False,True]:
        a=Account(1,'352',allow)
        assert not a.reserve(1)
        a.start();assert a.reserve(1)
        a.no_ack_emitted()
        assert a.w==int(allow)*48000000 and not a.reserve(0)
        try:a.no_ack_emitted()
        except RuntimeError:pass
        else:raise AssertionError('duplicate refund')
    print('Validation passed. Checked source counts, date separation, replay, UDP and all cumulative spending bounds.')
if __name__=='__main__':main()

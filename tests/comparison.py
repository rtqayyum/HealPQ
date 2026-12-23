"""End-to-end checks for the two calendar cohorts. Works on the public masks too."""
from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1];R=ROOT/'results'
def get(s):return pd.read_csv(R/(s+'.csv'))
def main():
    if not __debug__:raise ValueError('Keep assertions enabled')
    a=get('challenge_search');b=get('floor_search')
    assert len(a[a['round']==16])==18 and len(b[b['round']==16])==6
    for table,measure,group in [(a,'minimum',['case','rate','method']),(b,'gain',['case','method'])]:
        assert np.min(table.groupby(group)[measure].diff().dropna())>=-1.e-8
        assert (table.loc[table['round']==16,'proposals']==96).all()
    t=get('challenge_train')
    assert len(t)==180 and (t.A<=t.Acap+1e-6).all() and (t.W<=t.Wcap+1e-6).all()
    for (case,m),g in get('floor_train').groupby(['case','method']):
        v=g.set_index('model');s=v.loc[['0','1','2','3','4','pooled']]
        assert s.p.min()>=s.ref_p.min()-1e-8
        assert s.A.max()<=6+1e-6 and s.W.max()<=(3076.455541 if case=='Sparse' else 4576)+1e-6
        z=v.loc[['quiet','active']]
        assert z.gain.min()>0 and abs(z.p@[.52,.48]-s.loc['pooled','p'])<1e-8
        np.testing.assert_allclose(z.gain.min(),b.query("case==@case and method==@m").iloc[-1].gain,atol=1e-8)
    periods=[]
    for tag,n,dates,k,nfiles,complete,count,monthlo,monthhi,success,duplicates in [
          ('challenge',627,66,5,368,161,1737,3,5,2292,1170),
          ('floor',420,86,6,488,168,1097,6,9,1733,947)]:
        folder=ROOT/'data'/tag
        if (folder/'events.csv').is_file():
            days=pd.read_csv(folder/'days.csv');ev=pd.read_csv(folder/'events.csv')
            assert len(days)==nfiles and days.status.eq('complete').sum()==complete and len(ev)==count
            assert not days.duplicated(['source','date']).any()
            assert pd.to_datetime(days.date).dt.month.between(monthlo,monthhi).all()
            assert ev.groupby(['source','date']).size().to_dict()==days.query('events>0').set_index(['source','date']).events.to_dict()
            assert (ev.groupby(['source','date','pair']).minute.diff().dropna()>=0).all()
            periods.append(set(days.date))
        w=get(tag+'_windows');r=get(tag+'_replay').query("width==2 and prior==0 and source=='All' and rate==95")
        assert len(w)==n and w.date.nunique()==dates and r.over.sum()==0 and len(r)==2*k
        raw=get(tag+'_details');assert len(raw)==2*n*k
        m=raw.groupby(['case','method'])[['p','A','W','silent']].mean()
        np.testing.assert_allclose(r.set_index(['case','method']).loc[m.index,m.columns],m,atol=1e-10)
        d=get(tag+'_contrasts');target='SafeSequence' if tag=='floor' else 'Sequence'
        assert len(d)==2*(k-1)
        for j in d.itertuples():
            assert abs(m.loc[(j.case,target),'p']-m.loc[(j.case,j.base),'p']-j.delta)<1e-10
            assert j.adjlow<=j.lo<=j.hi<=j.adjhigh
        assert len(get(tag+'_shifts'))==512*k
        ledger=get(tag+'_ledger');assert ledger.n.sum()==n*128*2*k
        assert (ledger.A<=6).all() and (ledger.W<=np.where(ledger.case=='Sparse',3076.455541,4576)).all()
        u=get(tag+'_udp')
        assert len(u)==n*2*k and u.complete.sum()==success and u.duplicates.sum()==duplicates
        assert not u.duplicated(['case','method','window']).any()
        assert (u.complete==(u.progress==11)).all()
        assert (u.attempts<=12).all() and (u.bytes>=304*u.frames).all() and (u.bytes<=352*u.frames).all()
    if periods:assert len(periods)==2 and not periods[0]&periods[1]
    a=get('floor_contrasts')
    assert a.query("case=='Sparse'").adjlow.min()>0
    assert list(a.query("case=='Reverse' and adjlow>0").base)==['Sequence']
    print('Calendar cohorts, all 36 fits, contrasts, resource constraints and 11,310 UDP trials passed.')
if __name__=='__main__':main()

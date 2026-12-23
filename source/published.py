"""Reduced public replay interface. No absolute timestamp, user or pair name."""
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def maskfile(label,width,prior=False):
    return ROOT/'data'/'masks'/f'{label}_{width}_{int(prior)}.csv'
def load(label,width,prior=False):
    d=pd.read_csv(maskfile(label,width,prior),dtype={'bits':str,'date':str})
    s=np.array([list(bytes.fromhex(x)) for x in d.pop('bits')],dtype=np.uint8)
    return d,np.unpackbits(s,axis=1).reshape(-1,32,2).astype(bool)
def store(label,w,prior,meta,masks):
    p=maskfile(label,w,prior);p.parent.mkdir(exist_ok=True)
    d=meta.copy()
    week=pd.to_datetime(d.date).dt.to_period('W-SUN').astype(str)
    d['week']=pd.factorize(week,sort=True)[0]
    d['date']=['D%04d'%x for x in pd.factorize(d.date,sort=True)[0]]
    # Preserve order and grouping for bootstrap and serial accounting.
    d['key']=np.arange(len(d))
    d.drop(columns=['start'],errors='ignore',inplace=True)
    d['bits']=[x.tobytes().hex() for x in np.packbits(masks.reshape(-1,64),axis=1)]
    d.to_csv(p,index=False)
    m,z=load(label,w,prior)
    np.testing.assert_array_equal(masks,z)
    assert np.array_equal(d.date,m.date)
if __name__=='__main__':
    from traces import windows
    from external import outside
    if not (ROOT/'data/addresses.csv').exists():raise RuntimeError('Export from the full research archive only')
    for w in [1,2,5]:store('ubuntu',w,False,*windows(w))
    for label in ['external','challenge','floor']:
        for w,p in [(2,False),(1,False),(5,False),(2,True)]:
            store(label,w,p,*outside(w,p,ROOT/'data'/label))

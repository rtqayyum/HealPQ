"""Exploratory time-block diagnostic, separate from the fixed primary analysis."""
from pathlib import Path
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parents[1]/'results'
rows=[]
for prefix,method,n in [('challenge','Sequence',8),('floor','SafeSequence',10)]:
    meta=pd.read_csv(R/(prefix+'_windows.csv'))
    dat=pd.read_csv(R/(prefix+'_details.csv'))
    # Calendar grouping can also be read from privacy-reduced public masks.
    if 'week' in meta:
        wk=meta.week
    else:
        wk=pd.to_datetime(meta.date).dt.to_period('W-SUN').astype(str)
    labels,idx=np.unique(wk,return_inverse=True);idx=idx.ravel()
    draws=np.random.default_rng(930111).integers(len(labels),size=(50000,len(labels)))
    denom=np.bincount(idx)[draws].sum(1)
    for case,df in dat.groupby('case'):
        tab=df.pivot(index='window',columns='method',values='p')
        for m in tab.columns:
            if m==method:continue
            delta=tab[method]-tab[m]
            means=np.bincount(idx,weights=delta)[draws].sum(1)/denom
            lo,hi=np.quantile(means,[.025/n,1-.025/n])
            rows.append(dict(period=prefix,case=case,base=m,weeks=len(labels),
                       delta=delta.mean(),adjusted_lo=lo,adjusted_hi=hi))
pd.DataFrame(rows).to_csv(R/'comparison_weekly.csv',index=False)

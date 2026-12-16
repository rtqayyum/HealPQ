"""Generate ten manuscript figures from the archived result files."""
import argparse
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from model import CASES
P=Path(__file__).parent; R=P/'results'; order=[x.name for x in CASES]; short=['Balanced','Sparse','Asymm.','Long outage','Reverse bottl.','Chatty']; colors={'Wait':'#8a8a8a','Greedy':'#d08a35','Guard fixed':'#6d83a0','HealPQ cap':'#047c78','Guard tuned':'#3d6193','HealPQ matched':'#047c78','Robust guard':'#3d6193','Robust HealPQ':'#047c78'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8.5,'axes.labelsize':9,'axes.titlesize':9,'legend.fontsize':7.7,'xtick.labelsize':8,'ytick.labelsize':8,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'figure.dpi':150})
parser=argparse.ArgumentParser(); parser.add_argument('--out',type=Path,default=P/'figures'); OUT=parser.parse_args().out; OUT.mkdir(exist_ok=True,parents=True)
def read(name): return pd.read_csv(R/name)
def save(fig,n):
 fig.savefig(OUT/f'fig{n:02}.pdf',bbox_inches='tight',pad_inches=.045); plt.close(fig)
def grid(ax): ax.grid(axis='y',alpha=.22,zorder=0)
def pct(ax): ax.set_ylim(0,1.06); ax.yaxis.set_major_formatter(PercentFormatter(1)); grid(ax)
def bars(ax,df,methods,col='success',labels=short):
 x=np.arange(len(order)); w=.8/len(methods)
 for i,m in enumerate(methods):
  v=df[df.method==m].set_index('case').reindex(order)[col]
  ax.bar(x+(i-(len(methods)-1)/2)*w,v,width=w,label=m,color=colors.get(m,'#777'),zorder=3)
 ax.set_xticks(x,labels,rotation=19,ha='right'); grid(ax)
exact=read('exact.csv'); matched=read('matched.csv').set_index('case').reindex(order)
fig,ax=plt.subplots(figsize=(6.9,2.35),layout='constrained'); bars(ax,exact,['Wait','Greedy','Guard fixed','HealPQ cap']); pct(ax); ax.set_ylabel('Confirmed by deadline'); ax.legend(ncol=4,loc='upper center',bbox_to_anchor=(.5,1.18),frameon=False); save(fig,1)
fig,ax=plt.subplots(figsize=(6.7,2.25),layout='constrained'); x=np.arange(6); e=matched.gain_pp.to_numpy(); mc=matched.mc_gain_pp.to_numpy(); lo=matched.mc_lo_pp.to_numpy(); hi=matched.mc_hi_pp.to_numpy(); ax.bar(x,e,color=colors['HealPQ matched'],width=.6,label='Exact gain'); ax.errorbar(x,mc,yerr=[mc-lo,hi-mc],fmt='o',ms=3,color='#222',capsize=3,label='Paired MC, 95% interval'); ax.axhline(0,color='#444',lw=.7); ax.set_xticks(x,short,rotation=19,ha='right'); ax.set_ylabel('Gain (percentage points)'); ax.set_ylim(-.6,7.1); grid(ax); ax.legend(loc='upper center',ncol=2,frameon=False); save(fig,2)
fig,axs=plt.subplots(1,2,figsize=(6.9,2.25),layout='constrained'); subset=exact[exact.method.isin(['Guard tuned','HealPQ matched'])];
for ax,col,label in zip(axs,['standalone','frames'],['Mean standalone attempts','Mean data-frame attempts']):
 bars(ax,subset,['Guard tuned','HealPQ matched'],col); ax.set_ylabel(label); ax.axhline(6 if col=='standalone' else 13,color='#555',ls='--',lw=.8)
axs[0].legend(loc='upper center',bbox_to_anchor=(1.05,1.23),ncol=2,frameon=False); save(fig,3)
fr=read('frontier.csv'); fig,axs=plt.subplots(2,3,figsize=(6.9,3.7),layout='constrained',sharex=True,sharey=True)
for ax,name in zip(axs.flat,order):
 s=fr[fr.case==name]; ax.plot(s.attempt_cap,s.guard,'o--',color=colors['Guard tuned'],ms=2.8,label='Guard tuned'); ax.plot(s.attempt_cap,s.heal,'s-',color=colors['HealPQ matched'],ms=2.6,label='HealPQ'); ax.set_title(name); pct(ax)
fig.supxlabel('Expected standalone-attempt ceiling'); fig.supylabel('Deadline success'); axs[0,1].legend(loc='lower right',frameon=False,fontsize=7); save(fig,4)
sw=read('sweeps.csv')
for n,param,xlab in [(5,'hard_budget','Hard standalone-attempt cap'),(6,'deadline','Deadline (slots)')]:
 fig,axs=plt.subplots(1,2,figsize=(6.9,2.3),layout='constrained',sharey=True)
 for ax,name in zip(axs,['Sparse','Reverse bottleneck']):
  for m in ['Greedy','Guard fixed','HealPQ cap']:
   s=sw[(sw.case==name)&(sw.parameter==param)&(sw.method==m)]; ax.plot(s.value,s.success,'o-' if m=='HealPQ cap' else 'o--',ms=3,color=colors[m],label=m)
  ax.set_title(name); ax.set_xlabel(xlab); pct(ax)
 axs[0].set_ylabel('Deadline success'); axs[0].legend(loc='lower right',frameon=False); save(fig,n)
po=read('pooled.csv').set_index('case').reindex(order); asym=read('asymmetry.csv'); fig,axs=plt.subplots(1,2,figsize=(6.9,2.35),layout='constrained'); ax=axs[0]; ax.bar(np.arange(6),100*(po.directional_p-po.pooled_p),color=colors['HealPQ matched']); ax.set_xticks(np.arange(6),short,rotation=22,ha='right'); ax.set_ylabel('Gain over pooled library (pp)'); grid(ax); ax=axs[1]; ax.plot(asym.ratio,asym.gain_pp,'o-',color=colors['HealPQ matched'],ms=3); ax.set_xlabel('A→B / B→A carrier ratio'); ax.set_ylabel('Gain over tuned guard (pp)'); grid(ax); save(fig,7)
cdf=read('time_cdf.csv'); fig,axs=plt.subplots(1,3,figsize=(6.9,2.2),sharey=True,layout='constrained');
for ax,name in zip(axs,['Sparse','Long outages','Reverse bottleneck']):
 for m in ['Guard tuned','HealPQ matched']:
  s=cdf[(cdf.case==name)&(cdf.method==m)]; ax.plot(s.slot,s.cdf,color=colors[m],ls='-' if m=='HealPQ matched' else '--',label=m)
 ax.set_title(name); ax.set_xlabel('Elapsed slots'); pct(ax)
axs[0].set_ylabel('Confirmed by slot'); axs[0].legend(loc='upper left',frameon=False,fontsize=7); save(fig,8)
shift=read('shift.csv'); rb=read('robust.csv'); fig,axs=plt.subplots(1,2,figsize=(7.0,2.8),layout='constrained',gridspec_kw={'width_ratios':[1.15,1]}); shifts=['Arrival -25%','Delivery -15%','Longer bad runs']; s=shift.pivot(index=['case','shift'],columns='method',values='success'); arr=np.array([[100*(s.loc[(c,z),'HealPQ matched']-s.loc[(c,z),'Guard tuned']) for z in shifts] for c in order]); ax=axs[0]; im=ax.imshow(arr,aspect='auto',cmap='RdBu',vmin=-6,vmax=6); ax.set_xticks(range(3),['Arrival↓','Delivery↓','Bad runs↑'],rotation=18,ha='right'); ax.set_yticks(range(6),short); ax.set_title('Frozen nominal policies: gain (pp)');
for i in range(6):
 for j in range(3): ax.text(j,i,f'{arr[i,j]:+.2f}',ha='center',va='center',color='white' if abs(arr[i,j])>3.5 else '#222',fontsize=7)
fig.colorbar(im,ax=ax,shrink=.8,label='pp'); ax=axs[1]; q=rb[(rb.frame_cap==15)&(rb['shift']=='Nominal')]; bars(ax,q,['Robust guard','Robust HealPQ'],'worst'); pct(ax); ax.set_title('Hedged policies: worst case (F≤15)'); ax.legend(loc='lower left',frameon=False,fontsize=7); save(fig,9)
cr=read('crypto_replay.csv'); fig,axs=plt.subplots(1,2,figsize=(6.9,2.4),layout='constrained'); ax=axs[0]; x=np.arange(6); w=.36
for j,m in enumerate(['Guard_tuned','HealPQ_matched']):
 ss=cr[cr.method==m].groupby('case').success.sum().reindex(order); ax.bar(x+(j-.5)*w,ss,width=w,color=colors[m.replace('_',' ')],label=m.replace('_',' '))
ax.set_xticks(x,short,rotation=20,ha='right'); ax.set_ylim(0,35); ax.set_ylabel('Confirmed / 32 replays'); ax.legend(loc='upper center',bbox_to_anchor=(.55,1.20),ncol=2,frameon=False); grid(ax); ax=axs[1]; cr2=cr.groupby('case')[['udp_payload_bytes','reserved_bytes']].mean().reindex(order); ax.bar(x,cr2.reserved_bytes/1024,color='#c9d7d7',label='Reserved ceiling'); ax.bar(x,cr2.udp_payload_bytes/1024,color='#047c78',label='Actual UDP payload'); ax.set_xticks(x,short,rotation=20,ha='right'); ax.set_ylabel('Mean KiB / replay'); ax.legend(loc='upper center',bbox_to_anchor=(.5,1.20),ncol=2,frameon=False); grid(ax); save(fig,10)
print('Rendered 10 vector figures to',OUT)

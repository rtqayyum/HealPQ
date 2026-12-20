"""Paired intervals at common ceilings. Report both cohorts without pooling."""
from figures import data,save,plt,np,ink,teal,orange,gray,panel
labels={'PriceReserve':'Cal. price','Reserve':'Reserve','Sequence':'Sequence',
        'Pricing':'Pricing','Marginal':'Marginal','SafePricing':'Pricing + floor',
        'SafeMarginal':'Marginal + floor'}
fig,axes=plt.subplots(1,2,figsize=(7.13,3.02),sharex=True)
fig.subplots_adjust(top=.80,wspace=.59,bottom=.17)
for j,(prefix,head) in enumerate([('challenge','(a) Sequence, Mar–May'),('floor','(b) Sequence + floor, Jun–Sep')]):
    r=data(prefix+'_contrasts')
    ax=axes[j];ax.axvline(0,lw=.9,ls='--',color=gray)
    panel(ax,head)
    names=r.base.unique();loc=np.arange(len(names))[::-1]
    for case,y,c,marker in [('Sparse',.145,teal,'o'),('Reverse',-.145,orange,'s')]:
        v=r.query('case==@case').set_index('base').loc[names]
        ax.errorbar(v.delta*100,loc+y,xerr=np.stack([v.delta-v.adjlow,v.adjhigh-v.delta])*100,
            fmt=marker,markersize=4.2,markeredgewidth=.8,elinewidth=1.1,lw=0,capsize=2.3,color=c,label=case)
    ax.set(yticks=loc,yticklabels=[labels[k] for k in names],ylim=(-.56,len(names)-.44),xlabel='Completion difference (pp)')
    ax.grid(axis='y',visible=False);ax.grid(axis='x',lw=.5,color='#DAE2E8')
    ax.tick_params(axis='y',length=0)
handles,names=axes[0].get_legend_handles_labels()
fig.legend(handles,names,loc='upper center',ncol=2,frameon=False,fontsize=8)
save(fig,'comparison')

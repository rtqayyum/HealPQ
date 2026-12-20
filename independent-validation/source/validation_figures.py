"""Rebuild the two external-validation figures."""
from figures import data,save,panel,addlegend,plt,np,ink,teal,blue,orange,violet,gray
def transfer():
    d=data('external_summary').query("width==2 and prior==0")
    f,ax=plt.subplots(1,2,figsize=(7.1,2.22),sharey=True);f.subplots_adjust(top=.79,wspace=.12)
    marks=[('RobustGuard','Robust Guard',gray,'s'),('Refined','Refined HealPQ',teal,'o'),
        ('PricePool','Price pool',orange,'^'),('Reserve','Calibrated',violet,'D')]
    for i,(a,c) in enumerate(zip(ax,['Sparse','Reverse'])):
        panel(a,['(a) Sparse delivery','(b) Reverse delivery'][i])
        a.axvspan(3.53,4.42,color='#EFF3F6',zorder=-2)
        labels=['Core','Neutron','Nova','WHATWG','All']
        for z,(pol,name,color,mark) in enumerate(marks):
            v=d.query('case==@c and policy==@pol').set_index('source').loc[labels]
            a.scatter(np.arange(5)+(z-1.5)*.157,100*v.p,label=name,color=color,s=21,marker=mark,edgecolors='white',lw=.35)
        a.set(xticks=range(5),xticklabels=[a+'\n'+str(n) for a,n in zip(labels,v.n)],ylim=(0,54),yticks=[0,10,20,30,40,50],xlim=(-.4,4.4))
    ax[0].set_ylabel('Completion (%)')
    addlegend(f,ax[0],4);save(f,'independent')
def balance():
    d=data('account_shifts').query("policy=='Refined'")
    q=data('new_shifts').query("policy=='Refined'")
    v=d.merge(q[['draw','case','over']].rename(columns={'over':'exceeds'}),on=['case','draw'])
    fig,axes=plt.subplots(1,2,sharey=True,figsize=(7.12,2.6));fig.subplots_adjust(wspace=.12,top=.82,bottom=.21)
    for i,(c,a) in enumerate(zip(['Sparse','Reverse'],axes)):
        panel(a,['(a) Sparse','(b) Reverse bottleneck'][i])
        a.plot([0,100],[0,100],color=gray,lw=.9,ls='--',zorder=-2)
        for tag,mark,color,lab in [(0,'o',teal,'Meets both model means'),(1,'^',orange,'Exceeds a model mean')]:
            s=v.query('case==@c and exceeds==@tag')
            a.scatter(100*s.p,100*s.pCap,s=14,marker=mark,color=color,label=lab,lw=.25,edgecolors='white',alpha=.82)
        a.set(xlim=(0,100),ylim=(0,100),xlabel='Without account (%)',xticks=range(0,101,20),yticks=range(0,101,20))
    axes[0].set_ylabel('With account (%)');addlegend(fig,axes[0],2);save(fig,'account')
if __name__=='__main__':
    transfer();balance()

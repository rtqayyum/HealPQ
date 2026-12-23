"""Rebuild the vector figures in the article directly from experiment outputs."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
R=Path(__file__).resolve().parents[1]
out=R/'paper'/'figures';out.mkdir(exist_ok=True)
def data(file):return pd.read_csv(R/'results'/(file+'.csv'))
ink='#182E45';teal='#00786D';blue='#2B65AF';orange='#B55014';violet='#76549F';gray='#586979'
mpl.rcParams.update({'font.size':7.4,'axes.titlesize':8.1,'axes.titleweight':'bold','axes.spines.top':False,
    'axes.spines.right':False,'axes.edgecolor':'#98A6AD','axes.linewidth':.55,'axes.labelcolor':ink,'text.color':ink,
    'axes.titlecolor':ink,'axes.axisbelow':True,'xtick.color':ink,'ytick.color':ink,'xtick.major.size':2,
    'ytick.major.size':2,'legend.fontsize':6.9,'legend.frameon':False,'pdf.fonttype':42,'lines.markersize':3.4,
    'lines.linewidth':1.35,'xtick.labelsize':6.9,'ytick.labelsize':6.9,'xtick.major.pad':2,'ytick.major.pad':2})
def save(fig,name):
    fig.savefig(out/(name+'.pdf'),bbox_inches='tight',pad_inches=.025,metadata={'CreationDate':None})
    plt.close(fig)
def panel(ax,title):
    ax.grid(axis='y',lw=.5,color='#DAE2E8');ax.set_title(title,loc='left',pad=6)
def addlegend(fig,ax,n):
    hh,ll=ax.get_legend_handles_labels()
    fig.legend(hh,ll,ncol=n,loc='upper center',bbox_to_anchor=(.5,1.08),columnspacing=1.5,handlelength=2)
def fig_protocol():
    fig,ax=plt.subplots(figsize=(3.36,1.86));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
    for u,txt in [(.125,'Endpoint A'),(.875,'Endpoint B')]:
        ax.text(u,.954,txt,weight='bold',ha='center',va='center',fontsize=8.4)
        ax.plot([u,u],[.275,.887],lw=.7,color='#9FABBA',ls='--')
    for ypos,side,label,col in [(.795,1,'Encapsulation key  ·  5 fragments',blue),(.575,-1,'Ciphertext  ·  5 fragments',teal),(.36,1,'Confirmation  ·  1 fragment',blue)]:
        start=.125 if side==1 else .875
        ax.annotate('',xy=(1-start,ypos),xytext=(start,ypos),arrowprops=dict(arrowstyle='-|>',color=col,lw=1.3,shrinkA=0,shrinkB=0))
        ax.text(.5,ypos+.025,label,ha='center',va='bottom',fontsize=7.3)
        ax.annotate('',xy=(start,ypos-.058),xytext=(1-start,ypos-.058),arrowprops=dict(arrowstyle='->',color=gray,lw=.65,ls='dashed'))
        ax.text(.5,ypos-.06,' ACK per fragment ',fontsize=6.4,ha='center',va='center',color=gray,backgroundcolor='white')
    ax.add_patch(FancyBboxPatch((.005,.012),.99,.19,boxstyle='round,pad=.002,rounding_size=.01',facecolor='#E9F3F2',lw=0))
    ax.text(.5,.142,'Decision at each slot',weight='bold',color=teal,ha='center',va='center')
    ax.text(.5,.059,'Wait   /   Attach to traffic   /   Send separately',ha='center',va='center')
    save(fig,'exchange')
def fig_nominal():
    f=data('frontier');n=data('nominal').iloc[6:]
    fig,axs=plt.subplots(1,3,figsize=(7.1,1.72));fig.subplots_adjust(wspace=.32,top=.78)
    for i,(name,ax) in enumerate(zip(['Sparse','Reverse bottleneck'],axs)):
        panel(ax,['(a) Sparse','(b) Reverse bottleneck'][i])
        for w,mark,col in [(4576,'^',teal),(3800,'s',orange),(3076,'o',blue)]:
            q=f[(f.case==name)&(f.Wcap==w)]
            ax.plot(q.Acap,100*q.p,marker=mark,label=f'{w:,} B',color=col,mfc='white',mew=.85)
        ax.set(xlabel='Mean attempt ceiling',xticks=range(0,13,2),ylim=(-3,103),yticks=[0,25,50,75,100])
    axs[0].set_ylabel('Completion (%)')
    ax=axs[-1];panel(ax,'(c) 48 synthetic cases')
    for col,tag,lab in [(ink,'gapG','ProgressGuard'),(violet,'gapP','Projection')]:
        ax.step(np.sort(n[tag].clip(lower=0)),np.arange(1,49)/48,where='post',label=lab,color=col)
    ax.set(xlabel='Residual gain (pp)',xticks=[0,2,4,6,8],ylim=(-.02,1.04),yticks=[0,.5,1]);ax.text(.98,.1,'Cumulative fraction',ha='right',transform=ax.transAxes,fontsize=6.6)
    hh=[];ll=[]
    for a in [axs[0],ax]:
        h,l=a.get_legend_handles_labels();hh+=h;ll+=l
    fig.legend(hh,ll,ncol=5,loc='upper center',bbox_to_anchor=(.5,1.12),columnspacing=1.5,handlelength=1.8)
    save(fig,'nominal')
def profiles():
    df=data('robust')
    fig,axs=plt.subplots(1,2,figsize=(7.05,2.10),sharey=True);fig.subplots_adjust(wspace=.12,top=.81)
    for i,(case,ax) in enumerate(zip(['Sparse','Reverse'],axs)):
        panel(ax,['(a) Sparse','(b) Reverse bottleneck'][i])
        for policy,label,color,mark,ls in [('RobustGuard','Robust Guard',gray,'s','--'),('PricePool','Price pool',orange,'^','-.'),('Projected','Projection',violet,'D',':'),('Refined','Refined HealPQ',teal,'o','-')]:
            u=df[(df.case==case)&(df.policy==policy)]
            ax.plot(np.arange(5),u.prob*100,marker=mark,label=label,color=color,ls=ls,mfc='white' if policy!='Refined' else color)
        ax.set(xticks=np.arange(5),xticklabels=['Base','Arrivals','Delivery','Poor runs','Noise'],ylim=(47,90),yticks=[50,60,70,80,90])
        ax.set_xlim(-.24,4.24)
    axs[0].set_ylabel('Completion (%)')
    addlegend(fig,axs[0],4);save(fig,'profiles')
def stress():
    df=data('holdout')
    fig,ax=plt.subplots(figsize=(3.33,1.9));panel(ax,'')
    ax.axvspan(6,6.8,color='#FBEEE6',zorder=-1);ax.axvline(6,color=orange,ls='--',lw=.9)
    for case,col,marker in [('Sparse',blue,'o'),('Reverse',teal,'^')]:
        v=df[(df.case==case)&(df.policy=='Refined')]
        ax.scatter(v.A,100*v.prob,s=20,label=case,marker=marker,alpha=.9,edgecolors='white',linewidths=.4,c=col)
    ax.set(xlabel='Expected standalone attempts',ylabel='Completion (%)',xlim=(3.4,6.8),ylim=(32,81))
    ax.text(6.4,34,'Over cap',color=orange,ha='center',fontsize=6.6)
    ax.legend(loc='upper left',handletextpad=.25)
    save(fig,'stress')
def traceplot():
    d=data('traffic_per_window');a=data('adaptation_episodes')
    d=pd.concat([d[d.split=='test'],a[a.policy=='Reserve']])
    fig,axs=plt.subplots(1,2,figsize=(7.08,2.05),sharey=True);fig.subplots_adjust(wspace=.11,top=.8)
    for i,(case,ax) in enumerate(zip(['Sparse','Reverse'],axs)):
        panel(ax,['(a) Sparse delivery model','(b) Reverse-bottleneck delivery model'][i])
        for k,(tag,label,color,mark) in enumerate([('RobustGuard','Robust Guard',gray,'s'),('PricePool','Price pool',orange,'^'),('Refined','Refined HealPQ',teal,'o'),('Reserve','Calibrated with reserve',violet,'D')]):
            v=d[(d.case==case)&(d.policy==tag)].groupby('date').p.mean()*100
            ax.scatter(np.arange(len(v))+(k-1.5)*.155,v,label=label,marker=mark,color=color,s=15,linewidth=.3,edgecolor='white')
        ax.set(ylim=(-2,75),yticks=[0,20,40,60],xticks=range(len(v)),xticklabels=[t[5:] for t in v.index])
        ax.tick_params(axis='x',labelrotation=40)
    axs[0].set_ylabel('Mean completion (%)')
    addlegend(fig,axs[0],4);save(fig,'traffic')
def convergence():
    fig,ax=plt.subplots(figsize=(3.25,1.68));panel(ax,'')
    log=R/'results'/'search_regeneration.txt'
    if not log.is_file():log=R/'src_robust'/'search_log.txt'
    rows=[x.split() for x in log.read_text().splitlines() if ' round ' in x]
    for case,col,ls in [('Sparse',blue,'--'),('Reverse',teal,'-')]:
        v=[float(x[-1])*100 for x in rows if x[0]==case]
        ax.plot(range(len(v)),v,label=case,color=col,ls=ls)
        ax.text(32.1,v[-1],f'{v[-1]:.2f}',va='center',color=col,fontsize=7,weight='bold')
    ax.set(xlabel='Refinement round',ylabel='Worst case (%)',xlim=(-1,39),xticks=[0,5,10,15,20,25,30],ylim=(49,68))
    ax.legend(loc='center right',ncol=2,fontsize=6.9)
    save(fig,'refinement')
if __name__=='__main__':
    fig_protocol();fig_nominal();profiles();stress();traceplot();convergence()

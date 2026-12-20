from core import *
graph=ct.CDLL(str(ROOT/'source'/'graph.so')).graph
graph.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_double,ct.c_double,ct.c_void_p]
graph.restype=None

def coupling(p,v,u):
    # Events include action, success or type of loss, and next regime.
    V=np.ones((33,13,12,2))
    for h0 in range(1,33):
        low=max(0,11-h0)
        ix=np.arange(low,11)
        prev=V[h0-1,:,low:11]
        for z in (0,1):
            def probs(m):
                k=2*z+((ix>=5)&(ix<10)).astype(int)
                a,q=m[k],m[k+4]
                tr=np.array([1-m[8],m[8]]) if z==0 else np.array([m[9],1-m[9]])
                t=p[h0,:,low:,z]*(1-m[10])+p[h0,:,low:,1-z]*m[10]
                s=t[:,:,0]*(1-a);g=t[:,:,1]*a
                arr=[1-g-s,g*q,g*(1-q),s*q,s*(1-q)]
                return np.array(arr)[...,None]*tr
            # Two equally likely loss types have the same continuation and ratio.
            c=np.minimum(probs(v),probs(u))
            succ=V[h0-1,:,low+1:12]
            V[h0,:,low:11,z]=((c[0]+c[2])*prev+c[1]*succ+
                     c[3]*np.roll(succ,1,axis=0)+c[4]*np.roll(prev,1,axis=0)).sum(axis=-1)
    pi=lambda a: a[[9,8]]/(a[8]+a[9])
    return 1-np.minimum(pi(v),pi(u))@V[32,12,0]

def main():
    fr=[];gr=[];srv=[];cp=[]
    for idx in (1,4):
        m=CASES[idx];v=model(m);limit=caps(m)
        for A,W in itertools.product(range(0,13,2),[3076,3800,4576]):
            # Zero expected standalone attempts rules out the action everywhere.
            def only(pr):
                t=idle.copy();return None,call(v,t,(2.,pr[1]))
            o,gap,*_=run_nom(v,np.array([A or 1,W]),fn=None if A else only)
            fr.append(dict(case=m.name,Acap=A,Wcap=W,p=o[0],A=o[1],W=o[2],gap=gap))
        for delay,overlap in itertools.product([1,2],[0,1]):
            def oracle(pr):
                res=np.zeros(5)
                graph(v.ctypes.data,overlap,delay,*pr,res.ctypes.data)
                return None,res
            o,gap,*_=run_nom(v,limit,fn=oracle)
            if delay==1 and overlap==0:assert abs(o[0]-run_nom(v,limit)[0][0])<1e-6
            gr.append(dict(case=m.name,delay=delay,overlap=overlap,p=o[0],A=o[1],W=o[2],gap=gap))
        for tau,service in [(t,0) for t in [0,.001,.003,.01,.03,.1]]+[(0,1),(0,2)]:
            o,gap,pair,_=run_nom(v,limit,tau=tau,service=service)
            srv.append(dict(case=m.name,tau=tau,service=service,p=o[0],A=o[1],W=o[2],T=32-o[3],nosend=1-o[4],gap=gap))
        for tname,pair in [('Nominal',run_nom(v,limit)[2]),('Refined',read_new('Sparse' if idx==1 else 'Reverse'))]:
            perf=performance(pair,design(v))
            for k,u in enumerate(design(v)[1:],1):
                eta=sum(w*coupling(p,v,u) for p,w in zip(*pair))
                delta=abs(perf[0,0]-perf[k,0]);assert delta<=eta+1e-9
                cp.append(dict(case=m.name,policy=tname,shift=k,actual=delta,eta=eta))
    for name,rows in [('frontier',fr),('graph',gr),('service',srv),('coupling',cp)]:write(name+'.csv',rows)
if __name__=='__main__':main()

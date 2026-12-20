"""Re-evaluate all six nominal lower and dual upper endpoints over the rationals."""
from core import *

def exact(m,la=Fraction(0),mu=Fraction(0),p=None):
    from functools import lru_cache
    a,q,g,r=m.arrival,m.success,m.g,m.r
    al=la.numerator*mu.denominator;be=mu.numerator*la.denominator
    den=la.denominator*mu.denominator
    def score(v):return den*v[0]-al*v[1]-be*v[2]
    scales=[10**(6*t) for t in range(33)]
    @lru_cache(None)
    def go(h,b,x,z):
        if x==11:return (scales[h],0,0)
        if h<11-x:return (0,0,0)
        idx=2*z+int(5<=x<10);ar=a[idx];pr=q[idx];pz=r if z else 100-g
        def future(bb,xx):
            return tuple(pz*i+(100-pz)*j for i,j in zip(go(h-1,bb,xx,0),go(h-1,bb,xx,1)))
        f=future(b,x);wait=tuple(100*i for i in f)
        def choose(c):
            debit=1-c
            if b<debit or (p is not None and not p[h,b,x,z,c]):return wait
            send=[pr*i+(100-pr)*j for i,j in zip(future(b-debit,x+1),future(b-debit,x))]
            send[1]+=debit*10000*scales[h-1]
            send[2]+=(32800+24*pr)*100*scales[h-1]
            return send if p is not None or score(send)>score(wait) else wait
        return tuple(ar*i+(100-ar)*j for i,j in zip(choose(1),choose(0)))
    result=[Fraction(r*i+g*j,(r+g)*scales[32]) for i,j in zip(go(32,12,0,0),go(32,12,0,1))]
    go.cache_clear()
    return result

def main():
    rows=[]
    for idx,m in enumerate(CASES):
        v=model(m);a,w=Fraction(m.attempts),Fraction(m.payload)
        val,_,pair,tables=run_nom(v,caps(m))
        weights,_,duals=mix([call(v,p) for p in tables],caps(m))
        la,mu=map(lambda f:Fraction(str(float(f))),duals)
        p1,a1,w1=exact(m,la,mu)
        high=p1+la*(a-a1)+mu*(w-w1)
        pp,tt=read('nom%d'%idx)
        tw=[Fraction(str(float(x))) for x in tt]
        tw=[f/sum(tw) for f in tw]
        p0,a0,w0=np.array(tw,object)@np.array([exact(m,p=t) for t in pp],object)
        alpha=min(1,a/a0,w/w0)
        low=p0*alpha
        assert 0<=high-low<Fraction(5,10000000),(idx,float(high-low))
        rows.append(dict(case=m.name,lo=float(low),hi=float(high),width=float(high-low),price_a=str(la),price_w=str(mu),
            correction=str(alpha),weights='|'.join(map(str,tw)),lower=str(low),upper=str(high)))
        print(m.name,float(low),float(high),float(high-low))
    write('nominal_certificates.csv',rows)
if __name__=='__main__':main()

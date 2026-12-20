"""Independent path-sampling check of fixed-trace propagation on later episodes."""
from simulation import *
from traces import windows
import pandas as pd
def main():
    meta,t=windows(2)
    t=t[(meta.split=='test').values]
    n=len(t);reps=256
    rows=[]
    raw=pd.read_csv(RES/'traffic.csv').query("width==2 and group=='LaterUnseen'")
    adj=pd.read_csv(RES/'adaptation.csv')
    for idx,case in [(1,'Sparse'),(4,'Reverse')]:
        v=model(CASES[idx])
        hist=events(v,n*reps,42000+idx,np.tile(t,(reps,1,1)))
        for method in ['Refined','RobustGuard','PricePool','Projected','Reserve']:
            a=simulate(read(case+'_'+method),hist)
            r=(adj if method=='Reserve' else raw).query('case==@case and policy==@method').iloc[0]
            delta=a[:,0].mean()-r.p
            assert abs(delta)<.012 and abs(a[:,1].mean()-r.A)<.15 and abs(a[:,2].mean()-r.W)<70
            rows.append(dict(case=case,method=method,episodes=n,runs=reps,deltaP=delta,deltaA=a[:,1].mean()-r.A,deltaW=a[:,2].mean()-r.W))
    write('traffic_validation.csv',rows)
if __name__=='__main__':main()

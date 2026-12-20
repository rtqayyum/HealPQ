"""Post hoc cost normalization. Never fits or changes the frozen policies."""
from pathlib import Path
import pandas as pd
def main():
    results=Path(__file__).resolve().parents[1]/'results'
    raw=pd.read_csv(results/'traffic.csv').query("width==2 and group=='LaterUnseen'")
    output=[]
    for case,frame in raw.groupby('case'):
        frame=frame.set_index('policy')
        for target in ('RobustGuard','Refined'):
            k=frame.loc[target]
            for name,v in frame.iterrows():
                rho=min(1.,k.A/v.A,k.W/v.W)
                assert rho*v.A<=k.A+1e-10 and rho*v.W<=k.W+1e-10
                output.append(dict(case=case,policy=name,target=target,rho=rho,p=rho*v.p,
                                  A=rho*v.A,W=rho*v.W,difference=rho*v.p-k.p))
    pd.DataFrame(output).to_csv(results/'traffic_costs.csv',index=False)
if __name__=='__main__':main()

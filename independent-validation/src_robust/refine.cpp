// Numerical search kernel for five finite scheduling models.
// The common decision table is always indexed by observation y, never by
// model k or true regime z. Only the offline evaluator uses these variables.
// Values of the final policy are checked independently by verify.py.
#include <cmath>
#include <algorithm>
#include <cstring>
using namespace std;

constexpr int K=5, H=32, B=12, N=11;
using State = double[K][B+1][N+1][2];
using Act = unsigned char[B+1][N][2][2];
struct Env {
    double a[K][N][2], q[K][N][2], prob[K][2][2], pi[K][2];
    double obs[K][2][2];
};
extern "C" void compute(Env *em,Act *policy,double (*weight)[3],double (*result)[3], int improve){
    auto &m=*em;
    // Forward probability of arriving at each pre-observation state.
    State D[H+1]={};
    memset(result,0,sizeof(double)*K*3);
    for(int k=0;k<K;k++)for(int z=0;z<2;z++)D[H][k][B][0][z]=m.pi[k][z];
    for(int h=H;h>0;h--)for(int k=0;k<K;k++)
    for(int b=0;b<=B;b++)for(int x=max(0,N-h);x<N;x++)
    for(int z=0;z<2;z++){
        double d=D[h][k][b][x][z]; if(d==0)continue;
        double a=m.a[k][x][z], q=m.q[k][x][z];
        auto &t=policy[h][b][x];auto &o=m.obs[k][z];
        double u=a*(o[0]*t[0][1]+o[1]*t[1][1]);
        double s=(1-a)*(o[0]*t[0][0]+o[1]*t[1][0]);
        result[k][1]+=s*d;
        result[k][2]+=(u+s)*d*(328+24*q);
        if(x==N-1) result[k][0]+=(u+s)*d*q;
        for(int zn=0;zn<2;zn++){
            double mass=d*m.prob[k][z][zn];auto &dest=D[h-1][k];
            dest[b][x][zn]+=mass*(1-s-u*q);
            dest[b][x+1][zn]+=mass*u*q;
            if(b>0){
                dest[b-1][x][zn]+=mass*s*(1-q);
                dest[b-1][x+1][zn]+=mass*s*q;
            }
        }
    }
    if(!improve)return;
    // Reverse pass with fixed occupancies. Starting at the last slot,
    // maximize the model-weighted gain for each shared local decision.
    // The three weights are reward, negative attempt price and negative byte price.
    State V[2]={};
    for(int j=0;j<2;j++)for(int k=0;k<K;k++)for(int b=0;b<=B;b++)
       V[j][k][b][N][0]=V[j][k][b][N][1]=weight[k][0];
    for(int h=1;h<=H;h++)for(int b=0;b<=B;b++)for(int x=max(0,N-h);x<N;x++){
        double gain[2][2]={}, val[K][2][3]={};
        auto &t=policy[h][b][x];
        for(int k=0;k<K;k++)for(int z=0;z<2;z++){
            double a=m.a[k][x][z],q=m.q[k][x][z];
            auto future=[&](int b2,int x2){auto &v=V[(h-1)%2][k][b2][x2];return v[0]*m.prob[k][z][0]+v[1]*m.prob[k][z][1];};
            double idle=future(b,x),cost=weight[k][2]*(328+24*q);
            double gu=q*(future(b,x+1)-idle)+cost;
            double gs=b>0?q*future(b-1,x+1)+(1-q)*future(b-1,x)-idle+cost+weight[k][1]:0;
            // Accumulate contributions over all models and hidden regimes.
            for(int y=0;y<2;y++){
                double scale=D[h][k][b][x][z]*m.obs[k][z][y];
                gain[y][0]+=scale*(1-a)*gs;
                gain[y][1]+=scale*a*gu;
            }
            val[k][z][0]=gs*(1-a);val[k][z][1]=gu*a;val[k][z][2]=idle;
        }
        for(int y=0;y<2;y++) for(int c=0;c<2;c++) {
            if(abs(gain[y][c])>1e-28) t[y][c]=(gain[y][c]>0);
        }
        for(int k=0;k<K;k++)for(int z=0;z<2;z++){
            double value=val[k][z][2];
            for(int y=0;y<2;y++)value+=m.obs[k][z][y]*(t[y][0]*val[k][z][0]+t[y][1]*val[k][z][1]);
            V[h%2][k][b][x][z]=value;
        }
    }
}

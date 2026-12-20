// Exact conditional evaluation and policy improvement for a finite mask sample.
// Each mask is a latent environment available only to the offline optimizer.
#include <array>
#include <vector>
#include <algorithm>
#include <cmath>
using namespace std;
using Layer = unsigned char[13][11][2][2];
struct State {double a[13][12][2]{};};
using Value=array<double,3>;
struct Model{
    double P[2][2], q[2][2], O[2][2], prior[2], A[32][2][2];
    double weight;
};
// Component 5 is always the all-zero mask. Component 6 aggregates active masks.
extern "C" void protected_sweep(int n, const double (*design)[11], const double (*mask)[32][2],
    const double *fraction, Layer *table,const double (*dual)[3],double (*metrics)[3]){
    int K=5+n;
    vector<Model> env(K);
    for(int k=0;k<K;k++){
        auto &m=env[k];auto v=design[k<5?k:0];
        double g=v[8],r=v[9];m.weight=(k<5?1:fraction[k-5]);
        m.prior[0]=r/(r+g);m.prior[1]=g/(r+g);
        for(int z=0;z<2;z++){
            m.P[z][0]=z?r:1-g;m.P[z][1]=1-m.P[z][0];
            m.O[z][0]=z?v[10]:1-v[10];m.O[z][1]=1-m.O[z][0];
            for(int d=0;d<2;d++){
                m.q[z][d]=v[4+2*z+d];
                for(int t=0;t<32;t++)m.A[t][z][d]=k<5?v[2*z+d]:mask[k-5][t][d];
            }
        }
    }
    vector<State> mass(33*K);
    for(int k=0;k<K;k++){
        auto &m=env[k];auto &res=metrics[min(6,k)];
        for(int z=0;z<2;z++)mass[32*K+k].a[12][0][z]=m.prior[z]*m.weight;
        for(int h=32;h>=1;h--){
            auto &D=mass[h*K+k].a;auto &next=mass[(h-1)*K+k].a;
            for(int b=0;b<=12;b++)for(int x=max(0,11-h);x<11;x++)for(int z=0;z<2;z++){
                double p=D[b][x][z];if(!p)continue;
                auto &u=table[h][b][x];int d=x>=5&&x<10;
                double a=m.A[32-h][z][d], q=m.q[z][d];
                double s=(1-a)*(m.O[z][0]*u[0][0]+m.O[z][1]*u[1][0]);
                double c=a*(m.O[z][0]*u[0][1]+m.O[z][1]*u[1][1]);
                res[1]+=p*s;res[2]+=p*(s+c)*(328+24*q);
                if(x==10)res[0]+=p*(s+c)*q;
                for(int j=0;j<2;j++){
                    double v=p*m.P[z][j];
                    next[b][x][j]+=v*(1-s-c*q);
                    next[b][x+1][j]+=v*c*q;
                    if(b){next[b-1][x][j]+=v*s*(1-q);next[b-1][x+1][j]+=v*s*q;}
                }
            }
        }
    }
    if(!dual)return;
    vector<State> V(K*2);
    for(int k=0;k<K;k++)for(int h=0;h<2;h++)for(int b=0;b<=12;b++)
        for(int z=0;z<2;z++)V[h*K+k].a[b][11][z]=dual[min(6,k)][0];
    vector<array<Value,2>> scratch(K);
    for(int h=1;h<=32;h++)for(int b=0;b<=12;b++)for(int x=max(0,11-h);x<11;x++){
        double gain[2][2]={};int d=x>=5&&x<10;
        for(int k=0;k<K;k++){
            auto &m=env[k];auto w=dual[min(6,k)];
            auto &prev=V[((h-1)%2)*K+k].a;
            for(int z=0;z<2;z++){
                auto F=[&](int i,int j){return m.P[z][0]*prev[i][j][0]+m.P[z][1]*prev[i][j][1];};
                double q=m.q[z][d],a=m.A[32-h][z][d],cost=w[2]*(328+24*q);
                double base=F(b,x), paid=b?(1-a)*(q*F(b-1,x+1)+(1-q)*F(b-1,x)-base+cost+w[1]):0;
                double free=a*(q*(F(b,x+1)-base)+cost);
                scratch[k][z]={base,paid,free};
                for(int y=0;y<2;y++){
                    double v=mass[h*K+k].a[b][x][z]*m.O[z][y];
                    gain[y][0]+=v*paid;gain[y][1]+=v*free;
                }
            }
        }
        auto &u=table[h][b][x];
        for(int y=0;y<2;y++)for(int c=0;c<2;c++)
            if(abs(gain[y][c])>1e-28)u[y][c]=gain[y][c]>0;
        for(int k=0;k<K;k++)for(int z=0;z<2;z++){
            auto &s=scratch[k][z];double v=s[0];
            for(int y=0;y<2;y++)v+=env[k].O[z][y]*(s[1]*u[y][0]+s[2]*u[y][1]);
            V[(h%2)*K+k].a[b][x][z]=v;
        }
    }
}

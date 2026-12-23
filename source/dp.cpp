// One-slot reference model. Arrays are indexed [h, b, x, observation, carrier].
// The first 4 arrival/success entries use GF, GR, PF, PR order.
#include <algorithm>
#include <cmath>
using namespace std;
struct Vec {
 double p,a,w,s,n;
 Vec operator+(const Vec &r) const {return {p+r.p,a+r.a,w+r.w,s+r.s,n+r.n};}
 Vec operator*(double f) const {return {p*f,a*f,w*f,s*f,n*f};}
};
using Policy=unsigned char[13][11][2][2];
extern "C" void dp(double *v, Policy *pi, double *out, int mode,
                   double lambda, double mu,double tau,int service) {
 Vec V[2][13][12][2]={};
 double g=v[8],r=v[9],e=v[10];
 auto score=[&](Vec u){return u.p+tau*u.s-lambda*u.a-mu*u.w;};
 for(int h=0;h<=32;h++){
    auto &cur=V[h%2];auto &prev=V[(h+1)%2];
    for(int b=0;b<=12;b++)for(int z=0;z<=1;z++)cur[b][11][z]={1,0,0,double(h),0};
    if(!h)continue;
    for(int b=0;b<=12;b++)for(int x=max(0,11-h);x<11;x++)for(int z=0;z<2;z++){
        int i=2*z+(x>=5 && x<10);
        double a=v[i],q=v[4+i],p=z?r:1-g;
        auto L=[&](int bb,int xx){return prev[bb][xx][0]*p+prev[bb][xx][1]*(1-p);};
        Vec wait=L(b,x);
        auto send=[&](int debit){
            Vec f=L(b-debit,x+1)*q+L(b-debit,x)*(1-q);
            f.a+=debit; f.w+=328+24*q; f.n=1;
            return f;
        };
        Vec u=send(0),s=b?send(1):wait;
        auto &pol=pi[h][b][x];
        if(mode==1){ // pricing for perfect observations
            bool first=service==1&&h==32;
            pol[z][1]=first||service==2||score(u)>score(wait);
            pol[z][0]=b&&(first||(service==2&&h==11-x)||score(s)>score(wait));
        }
        double pu=a*((1-e)*pol[z][1]+e*pol[1-z][1]);
        double ps=(1-a)*((1-e)*pol[z][0]+e*pol[1-z][0]);
        cur[b][x][z]=wait*(1-pu-ps)+u*pu+s*ps;
    }
 }
 auto y=V[0][12][0][0]*(r/(g+r))+V[0][12][0][1]*(g/(g+r));
 out[0]=y.p;out[1]=y.a;out[2]=y.w;out[3]=y.s;out[4]=y.n;
}

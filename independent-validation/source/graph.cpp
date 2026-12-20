// Common pricing oracle for two dependency graphs and two feedback durations.
#include <algorithm>
#include <cmath>
using namespace std;
struct M {
    double p,a,w;
    M operator+(const M&t)const{return {p+t.p,a+t.a,w+t.w};}
    M operator*(double k)const{return {p*k,a*k,w*k};}
};
extern "C" void graph(double *v, int overlap, int delay, double lambda, double mu, double *out){
    M V[3][13][7][6][2]={};
    auto score=[&](M u){return u.p-lambda*u.a-mu*u.w;};
    double g=v[8],r=v[9],q0[2]={1-g,r};
    for(int h=0;h<=32;h++){
        auto &state=V[h%3];
        for(int b=0;b<13;b++)for(int z=0;z<2;z++)state[b][6][5][z]={1,0,0};
        if(h<delay)continue;
        for(int i=0;i<=5;i++)for(int j=0;j<=5;j++){
            if((i==0&&j>0)||(!overlap&&i<5&&j>0)||(j==5&&i<5)||h<delay*(11-i-j))continue;
            bool f=(i<5||(i==5&&j==5)),rr=(j<5&&(i==5||(overlap&&i>0&&j<4)));
            for(int b=0;b<=12;b++)for(int z=0;z<2;z++){
                auto cont=[&](int dh,int bb,int ii,int jj){
                    double prob=q0[z];
                    if(dh==2)prob=prob*(1-g)+(1-prob)*r;
                    auto& vv=V[(h-dh)%3][bb][ii][jj];
                    return vv[0]*prob+vv[1]*(1-prob);
                };
                auto wait=cont(1,b,i,j);
                M send[2][2]={};double prob[2]={f?v[2*z]:0,rr?v[2*z+1]:0};
                for(int d=0;d<2;d++)if(d?rr:f)for(int c=0;c<2;c++){
                    int b2=b-(1-c);if(b2<0)continue;
                    double q=v[4+2*z+d];
                    send[d][c]=cont(delay,b2,i+1-d,j+d)*q+cont(delay,b2,i,j)*(1-q)+M{0,double(1-c),328+24*q};
                }
                M expected={};
                for(int c=0;c<=int(f);c++)for(int k=0;k<=int(rr);k++){
                    M best=wait;
                    if(f&&(b||c)&&score(send[0][c])>score(best))best=send[0][c];
                    if(rr&&(b||k)&&score(send[1][k])>score(best))best=send[1][k];
                    expected=expected+best*((c?prob[0]:1-prob[0])*(k?prob[1]:1-prob[1]));
                }
                state[b][i][j][z]=expected;
            }
        }
    }
    auto &start=V[32%3][12][0][0];auto m=start[0]*(r/(g+r))+start[1]*(g/(g+r));
    out[0]=m.p;out[1]=m.a;out[2]=m.w;
}

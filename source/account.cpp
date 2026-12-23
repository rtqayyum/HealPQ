// Serial, non-borrowing account with integer microbyte accounting.
// A stream reset denotes a distinct deployment. All arrays are contiguous.
#include <cstdint>
#include <cassert>
using Table = unsigned char[33][13][11][2][2];
extern "C" void replay_prefix(int n,int reset,int refund,int64_t allowance,
    const Table *tables,const int32_t *id,const uint8_t *y,const uint8_t *c,
    const uint8_t *ack,const uint8_t *got,int16_t *out) {
    constexpr int64_t unit=1000000;
    int64_t wa=0,aa=0;
    for(int i=0;i<n;i++){
        if(i%reset==0) wa=aa=0;
        wa+=allowance;aa+=6;
        for(int enforce=0;enforce<2;enforce++){
            int x=0,b=12,wire=0,finish=32,frames=0,dup=0,blocked=0;
            bool pending=false;
            for(int t=0;t<32 && x<11 && 32-t>=11-x;t++){
                int j=t*n+i;
                int k=j*2+(x>=5 && x<10);
                int debit=1-c[k];
                if(!tables[id[i]][32-t][b][x][y[j]][c[k]])continue;
                assert(b>=debit);
                if(enforce && (wa<352*unit || aa<debit)){
                    blocked=1;
                    if(wa<352*unit)break;
                    continue;
                }
                // Reserve before emission and refund 48 only for unissued ACK.
                if(enforce){wa-=352*unit;aa-=debit;}
                int cost=304+48*got[k];
                if(enforce && refund && !got[k])wa+=48*unit;
                b-=debit; wire+=cost;frames++;
                dup+=pending && got[k];
                pending=(pending||got[k])&&!ack[k];
                x+=ack[k];
                if(x==11)finish=t+1;
            }
            assert(aa>=0 && wa>=0 && b>=0);
            auto r=out+(2*i+enforce)*8;
            r[0]=(x==11);r[1]=12-b;r[2]=wire;r[3]=finish;r[4]=x;
            r[5]=frames;r[6]=dup;r[7]=blocked;
        }
    }
}

"""End-to-end verification under each independent activity sequence on localhost."""
import socket
from loopback import trial
from reserve import Account
from deployment import *

def main():
    meta,mask=outside();rows=[]
    sockets=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in range(2)]
    for s in sockets:s.bind(('127.0.0.1',0));s.settimeout(2)
    for i,case in SCENES:
        pp=policies(case)
        for j,(source,k) in enumerate(groups(meta)):
            if source=='All':continue
            seed=459600+i*100+j
            hist=events(model(CASES[i]),len(k),seed,mask[k])
            for name,pair in pp.items():
                predicted=compare(pair,hist,i,len(k),True,True)
                for mode in [0,1]:
                    bank=Account(6,CASES[i].payload,True) if mode else None
                    a=w=0
                    for trial_id,index in enumerate(k):
                        if bank:bank.start()
                        line=trial(pair,hist,trial_id,sockets,bank)
                        assert line==predicted[trial_id,mode,:7].tolist()
                        a+=line[1];w+=line[2]
                        if bank:
                            assert a+bank.a==6*bank.requests
                            assert w*bank.UNIT+bank.w==bank.increment*bank.requests
                        rows.append(dict(case=case,source=source,policy=name,guarded=mode,window=index,seed=seed,
                                    **dict(zip(['complete','attempts','bytes','capped','progress','frames','duplicates'],line))))
            print(case,source,len(k),flush=True)
    for s in sockets:s.close()
    write('external_udp.csv',rows)
    print('Verified',len(rows),'loopback trials with and without prefix accounting.')
if __name__=='__main__':main()

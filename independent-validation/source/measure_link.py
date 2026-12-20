"""Paired 304 B/48 B unicast field probes. Use only on a controlled testbed.

The default smoke test uses two processes and the local IPv4 loopback adapter.
Field collection requires explicitly selected peers, ports and a shared random
test key. Never pass a session key. No application text is collected.
"""
import argparse,csv,os,socket,time,secrets,struct,hmac,sys
from pathlib import Path
from multiprocessing import Process,Event
from statistics import median
from math import ceil
HEADER=struct.Struct('!QQ')

def packet(k,index,stamp,ack=False):
    body=HEADER.pack(index,stamp)+(b'' if ack else bytes(256))
    return body+hmac.digest(k,body,'sha256')

def valid(k,p,ack=False):
    return len(p)==(48 if ack else 304) and hmac.compare_digest(p[-32:],hmac.digest(k,p[:-32],'sha256'))

def answer(sock,key,count,stop,ready=None):
    if ready:ready.set()
    until=time.monotonic()+stop
    while time.monotonic()<until:
        sock.settimeout(max(.01,until-time.monotonic()))
        try:p=sock.recv(1024)
        except socket.timeout:break
        if not valid(key,p):continue
        i,t=HEADER.unpack_from(p)
        if i>=count:continue
        sock.send(packet(key,i,t,True))
        if i==count-1:break

def measure(sock,key,count,interval,timeout):
    data=[]
    for i in range(count):
        stamp=time.time_ns();p=packet(key,i,stamp)
        t=time.monotonic_ns();sock.send(p)
        rtt=None
        while True:
            wait=timeout-(time.monotonic_ns()-t)/1e9
            if wait<=0:break
            sock.settimeout(wait)
            try:reply=sock.recv(1024)
            except socket.timeout:break
            delay=time.monotonic_ns()-t
            if valid(key,reply,True) and HEADER.unpack_from(reply)==(i,stamp) and delay<=timeout*1e9:
                rtt=delay/1000;break
        data.append((i,stamp,int(rtt is not None),rtt))
        time.sleep(max(0,interval-(time.monotonic_ns()-t)/1e9))
    return data

def local(count,interval,timeout):
    k=secrets.token_bytes(32)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as a,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as b:
        for s in (a,b):s.bind(('127.0.0.1',0))
        first=a.getsockname();second=b.getsockname()
        a.connect(second);b.connect(first)
        for tag,left,right in [('AtoB',a,b),('BtoA',b,a)]:
            e=Event();p=Process(target=answer,args=(right,k,count,5+count*(interval+timeout),e))
            p.start()
            if not e.wait(5):raise TimeoutError('receiver startup')
            try:
                for row in measure(left,k,count,interval,timeout):yield (tag,*row)
            finally:
                p.join(2)
                if p.is_alive():p.terminate();p.join()
                if p.exitcode!=0:raise RuntimeError('local responder failed')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['loopback','sender','receiver'])
    parser.add_argument('--bind');parser.add_argument('--peer')
    parser.add_argument('--count',type=int,default=1024)
    parser.add_argument('--interval-ms',type=float,default=5)
    parser.add_argument('--timeout-ms',type=float,default=100)
    parser.add_argument('--out',type=Path,required=False)
    args=parser.parse_args()
    n=args.count;it=args.interval_ms/1000;to=args.timeout_ms/1000
    if not 1<=n<=10000 or it<.005 or not .001<=to<=30:parser.error('check probe parameters')
    if args.mode=='loopback':
        rows=list(local(n,it,to))
    else:
        if not args.bind or not args.peer:parser.error('supply local and peer IPv4:port')
        k=bytes.fromhex(os.environ.get('HEALPQ_PROBE_KEY',''))
        if len(k)!=32:parser.error('supply a fresh shared 32-byte HEALPQ_PROBE_KEY in hex')
        def address(x):
            ip,port=x.rsplit(':',1);socket.inet_pton(socket.AF_INET,ip)
            return ip,int(port)
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.bind(address(args.bind));s.connect(address(args.peer))
            if args.mode=='receiver':
                answer(s,k,n,60+n*(it+to));return
            rows=[('field',*row) for row in measure(s,k,n,it,to)]
    stream=args.out.open('w',newline='') if args.out else sys.stdout
    writer=csv.writer(stream)
    writer.writerow(['direction','index','sent_unix_ns','ack','roundtrip_us'])
    writer.writerows(rows)
    if args.out:stream.close()
    ok=sorted(row[-1] for row in rows if row[-1]!=None)
    if ok:print(len(ok),'of',len(rows),'ACKs. Median and p95 in microseconds',median(ok),ok[ceil(.95*len(ok))-1],file=sys.stderr)
if __name__=='__main__':main()

"""Rebuild address events from an archive of daily IRC text or rendered lines.

Usage: python source/extract_metadata.py parent_dir > reconstructed.csv
For each date listed in data/days.csv, provide YYYY-MM-DD.txt with either
[HH:MM] <nick> ... or rendered lines of the form nick | message | HH:MM.
Rendering and archive changes can alter coverage. No message text is written.
"""
from pathlib import Path
import re, sys, csv
from collections import defaultdict

NICK=r'[A-Za-z0-9_\-]{1,30}'
BOTS={'ubottu','ubot3','ubot5','ubot93','ubuntulog','ubot'}

def posts(lines):
    for line in lines:
        raw=re.sub(r'^L\d+:\s*','',line.strip())
        raw=re.sub(r'【\d+†(\d\d:\d\d)】',r'\1',raw)
        a=re.match(r'^\[(\d\d):(\d\d)\]\s+<('+NICK+r')>\s+(.+)',raw)
        if a:
            hr,minute,sender,body=a.groups()
        else:
            tm=re.search(r'(\d\d):(\d\d)$',raw)
            if not tm or raw.startswith('==='):continue
            hr,minute=tm.groups()
            m=re.match(r'^('+NICK+r')\s+(.+)',raw[:-5].replace('|',' ').strip())
            if not m:continue
            sender,body=m.groups()
        other=re.match(r'^('+NICK+r')[:,](?:\s|$)',body)
        yield 60*int(hr)+int(minute),sender.lower(),other[1].lower() if other else ''

def stream(day,lines,ids):
    data=list(posts(lines));people={u for _,u,_ in data}
    for t,u,v in data:
        if v not in people or u==v or u in BOTS or v in BOTS:continue
        index,first=ids.setdefault(tuple(sorted((u,v))),(len(ids)+1,u))
        yield day,t,index,int(u!=first)

if __name__=='__main__':
    ids={};out=csv.writer(sys.stdout);out.writerow(['date','minute','dyad','side'])
    with (Path(__file__).resolve().parents[1]/'data'/'days.csv').open() as manifest:
        for entry in csv.DictReader(manifest):
            d=entry['date']
            path=Path(sys.argv[1])/(d.replace('/','-')+'.txt')
            with path.open(encoding='utf-8') as f:
                rows=list(stream(d,f,ids))
            if len(rows)!=int(entry['eligible_addresses']):
                print(f'{d} differs from archived extraction',file=sys.stderr)
            out.writerows(rows)

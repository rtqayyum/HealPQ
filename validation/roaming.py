"""Check the public Wi-Fi interval table against a rendered copy of the report."""
from pathlib import Path
from decimal import Decimal
import csv,re,sys
def rows(text):
    pattern=r'\[SUM\]\s+([\d.]+)\s*-\s*([\d.]+)\s+sec[^\n]*?\s+(\d+)\s*/\s*(\d+)\s*\('
    values=[(Decimal(a),Decimal(b),int(c),int(d)) for a,b,c,d in re.findall(pattern,text)]
    if len(values)!=103:raise ValueError('Expected 102 segments and one summary')
    data=values[:-1]
    if any(a!=i or b<=a or not 0<=c<=d or d==0 for i,(a,b,c,d) in enumerate(data)):
        raise ValueError('Inconsistent intervals or datagram counts')
    if values[-1]!=(0,data[-1][1],sum(r[2] for r in data),sum(r[3] for r in data)):
        raise ValueError('Summary does not match the intervals')
    return data

if __name__=='__main__':
    records=rows(Path(sys.argv[1]).read_text(encoding='utf-8'))
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['start','end','lost','total'])
    for a,b,c,d in records:out.writerow([format(a.normalize(),'f'),format(b.normalize(),'f'),c,d])

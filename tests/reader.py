"""Compare the standalone reader against every exported nonidle table and idle."""
import sys, csv
from pathlib import Path
from fractions import Fraction
from random import Random
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src_robust'))
from scheduler import Epoch
from verify import load_table

def exercise():
    rng = Random(17)
    for case in ('Sparse', 'Reverse'):
        directory = root/'src_robust'/'policies'
        with (directory/(case+'_weights.csv')).open() as stream:
            weights = list(csv.DictReader(stream))
        left = Fraction(0)
        for record in weights:
            name, mass = record['table'], Fraction(record['weight'])
            assert mass > 0
            table = None if name=='idle' else load_table(directory/name)
            for trial in range(32):
                e = Epoch(case, lambda scale: int(scale*(left+mass/2)))
                assert e.name==name
                b,x,h = 12,0,32
                while x < 11 and h >= 11-x:
                    y,c = rng.randrange(2),rng.randrange(2)
                    send = table is not None and table[b,x,y,c][h]=='1'
                    assert e.direction == ('reverse' if 5<=x<10 else 'forward')
                    action = e.decide(y,c)
                    assert action == (('attach' if c else 'standalone') if send else 'wait')
                    ack = send and rng.random() < .75
                    e.feedback(ack)
                    x += int(ack)
                    b -= int(send and not c)
                    h -= 1
                    assert (e.h,e.b,e.x) == (h,b,x)
                assert e.stopped and e.complete == (x==11)
            left += mass
        assert left==1
    print('Verified all common-budget table selections, idle draws and slot transitions.')

if __name__=='__main__':
    exercise()

"""Standalone reader for the two archived common-budget policies.

Run directly for an example. This is a scheduling interface only. A session
adapter must supply authentic feedback and keep the two endpoints in sync.
"""
from fractions import Fraction
from math import lcm
from pathlib import Path
from secrets import randbelow
import csv

from verify import load_table

class Epoch:
    """One policy draw and the progress counter of a single refresh epoch."""

    def __init__(self, case, randbelow_fn=randbelow, folder=None):
        if case not in ('Sparse', 'Reverse'):
            raise ValueError('case must be Sparse or Reverse')
        directory = Path(folder) if folder else Path(__file__).resolve().parent/'policies'
        with (directory/f'{case}_weights.csv').open(newline='') as stream:
            choices = [(r['table'], Fraction(r['weight'])) for r in csv.DictReader(stream)]
        if sum(w for _, w in choices) != 1 or any(w < 0 for _, w in choices):
            raise ValueError('invalid weights')
        scale = lcm(*(w.denominator for _, w in choices))
        index = randbelow_fn(scale)
        if not 0 <= index < scale:
            raise ValueError('random draw outside the mixture')
        for name, weight in choices:
            index -= int(weight * scale)
            if index < 0:
                self.name = name
                self.table = None if name == 'idle' else load_table(directory/name)
                break
        self.h, self.b, self.x = 32, 12, 0
        self._pending = None

    @property
    def complete(self):
        return self.x == 11

    @property
    def stopped(self):
        return self.complete or self.h < 11-self.x

    @property
    def direction(self):
        if self.stopped:
            return None
        return 'reverse' if 5 <= self.x < 10 else 'forward'

    def decide(self, report, carrier):
        """Report is 0 for good and 1 for poor. Carrier applies to self.direction."""
        if self.stopped or self._pending is not None:
            raise RuntimeError('epoch ended or previous feedback pending')
        if report not in (0, 1) or carrier not in (0, 1):
            raise ValueError('report and carrier must be binary')
        key = self.b, self.x, int(report), int(carrier)
        send = self.table is not None and self.table[key][self.h] == '1'
        self._pending = ('attach' if carrier else 'standalone') if send else 'wait'
        return self._pending

    def feedback(self, acknowledged):
        """Call once after every slot. Supply False after a wait or a lost ACK."""
        if self._pending is None:
            raise RuntimeError('call decide before feedback')
        if acknowledged not in (0, 1) or (self._pending == 'wait' and acknowledged):
            raise ValueError('invalid acknowledgment')
        if self._pending == 'standalone':
            if self.b <= 0:
                raise RuntimeError('no credit')
            self.b -= 1
        self.x += int(acknowledged)
        self.h -= 1
        self._pending = None

if __name__ == '__main__':
    from random import Random
    epoch = Epoch('Sparse', Random(17).randrange)
    print('table', epoch.name)
    while not epoch.stopped:
        h, direction = epoch.h, epoch.direction
        action = epoch.decide(report=0, carrier=(h % 2 == 0))
        # Illustration only. Every emitted fragment is acknowledged.
        epoch.feedback(action != 'wait')
        print(33-h, direction, action, epoch.x, epoch.b)
    print('confirmed', epoch.complete)

"""Exact check of the five-model scheduling policies. Python 3.10+, standard library."""
import csv
import sys
from functools import lru_cache
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ("Nominal", "Fewer carriers", "Lower delivery", "Longer poor runs", "Noisy observation")
CASES = ("Sparse", "Reverse")
CAP = {"Sparse": F("3076.455541"), "Reverse": F(4576)}
# All a and q in percent. Order: good forward/reverse, poor forward/reverse.
# The final two entries are g and r in percent.
PARAMETERS = {
    "Sparse": ((13, 13, 5, 5), (96, 96, 40, 40), 12, 35),
    "Reverse": ((48, 24, 17, 9), (98, 71, 45, 14), 14, 30)
}
H, B, N = 32, 12, 11
# Denominators for carrier, observation, delivery and link transition.
Q = 10000 * 10 * 10000 * 200
SCALE = [Q**h for h in range(H+1)]


def load_table(path):
    # One row per (b, x, y, c), with the first bit for h=1, last for h=32.
    table = {}
    with path.open(newline="") as file:
        for b, x, y, c, bits in list(csv.reader(file))[1:]:
            key = tuple(map(int, (b, x, y, c)))
            assert key not in table and len(bits) == H and set(bits) <= {"0", "1"}
            assert int(b) or int(c) or "1" not in bits, "Illegal no-credit standalone"
            table[key] = "0" + bits
    assert len(table) == 13 * 11 * 2 * 2
    return table


def exact(case, shifts, table):
    """Compute P(success), E[standalone], E[UDP bytes], P(no send).

    State includes the true regime only in the evaluator. The action lookup
    uses just remaining time, credits, progress, reported regime and carrier.
    """
    a0, q0, g0, r0 = PARAMETERS[case]
    arrivals = [v * (75 if 1 in shifts else 100) for v in a0]
    delivery = [v * (85 if 2 in shifts else 100) for v in q0]
    g, r = 2*g0, (r0 if 3 in shifts else 2*r0)
    transition = ((200-g, g), (r, 200-r))
    flip = 1 if 4 in shifts else 0

    @lru_cache(None)
    def state(h, b, x, z):
        # Values are integer numerators over Q**h.
        if x == N:
            return SCALE[h], 0, 0, SCALE[h]
        if h < N - x:
            return 0, 0, 0, SCALE[h]
        idx = 2*z + int(5 <= x <= 9)
        a, q = arrivals[idx], delivery[idx]
        success = attempts = payload = silent = 0
        for y, py in ((z, 10-flip), (1-z, flip)):
            if not py:
                continue
            for carrier, pc in ((0, 10000-a), (1, a)):
                send = int(table[b, x, y, carrier][h])
                charge = send * (1-carrier)
                assert charge <= b
                # A successful send costs 352 bytes. A failed send costs
                # 304 or 352 bytes with equal conditional probability.
                outcomes = ((0, 10000-q, 328), (1, q, 352)) if send else ((0, 10000, 0),)
                for dx, px, cost in outcomes:
                    for zn, pz in enumerate(transition[z]):
                        mass = py * pc * px * pz
                        p1, a1, w1, zero1 = state(h-1, b-charge, x+dx, zn)
                        success += mass*p1
                        attempts += mass*(a1 + charge*SCALE[h-1])
                        payload += mass*(w1 + cost*SCALE[h-1])
                        silent += mass*(1-send)*zero1
        return success, attempts, payload, silent

    good, poor = state(H, B, 0, 0), state(H, B, 0, 1)
    state.cache_clear()
    return tuple(F(r*v + g*w, (r+g)*SCALE[H]) for v, w in zip(good, poor))


def verify(folder, case, stress=False):
    with (folder / (case + "_weights.csv")).open(newline="") as f:
        rules = [(row["table"], F(row["weight"])) for row in csv.DictReader(f)]
    assert all(w >= 0 for _, w in rules) and sum(w for _, w in rules) == 1
    tables = [(load_table(folder / name) if name != "idle" else None, w) for name, w in rules]
    groups = [(label, {k} if k else set()) for k, label in enumerate(MODELS)]
    if stress:
        # Every combination with at least two of the four specified changes
        # switched on. None of these eleven cases was used in the search.
        groups = []
        for mask in range(1, 16):
            shifts = [k for k in range(1, 5) if mask & (1 << (k-1))]
            if len(shifts) >= 2:
                groups.append((" + ".join(MODELS[k] for k in shifts), set(shifts)))
    for label, shifts in groups:
        total = [F(0)] * 4
        for table, weight in tables:
            vector = exact(case, shifts, table) if table is not None else (0, 0, 0, 1)
            total = [v + weight*u for v, u in zip(total, vector)]
        p, a, w, silent = total
        assert 0 <= p <= 1-silent <= 1
        if not stress:
            assert 0 <= a <= 6 and 0 <= w <= CAP[case], (case, label, float(a), float(w))
        yield label, p, a, w, silent


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to retain assertions")
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT / "policies")
    parser.add_argument("--stress", action="store_true", help="Run 11 extra combined shifts per case")
    args = parser.parse_args()
    print("Case,Model,Completion_pct,Expected_attempts,Expected_UDP_bytes,No_send_pct,Within_expected_caps")
    for case in CASES:
        rows = list(verify(args.folder, case, args.stress))
        for label, p, a, w, zero in rows:
            ok = a <= 6 and w <= CAP[case]
            print(f"{case},{label},{float(100*p):.9f},{float(a):.10f},"
                  f"{float(w):.9f},{float(100*zero):.6f},{ok}")
        count = sum(row[2] > 6 or row[3] > CAP[case] for row in rows)
        print(f"{case} minimum = {float(100*min(row[1] for row in rows)):.9f}% "
              f"with {count}/{len(rows)} models over budget", file=sys.stderr)


if __name__ == "__main__":
    main()

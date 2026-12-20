"""Generate candidate mixtures by local updates across all five design models.

See README.md for compilation. The bundled tables can be independently verified
without a C++ compiler, NumPy, SciPy or this search program.
"""
import ctypes as ct
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from models import CASES, send_sparse, send_reverse
from export import export

ROOT = Path(__file__).resolve().parent
op = ct.CDLL(str(ROOT / "refine.so")).compute
op.restype = None
op.argtypes = [ct.c_void_p]*4 + [ct.c_int]


def setup(m):
    d = np.array([0]*5 + [1]*5 + [0])
    arrivals, delivery, transition, pi, observe = [], [], [], [], []
    for k in range(5):
        arrivals.append(np.array(m.arrival).reshape(2, 2).T[d] / 100 * (.75 if k == 1 else 1))
        delivery.append(np.array(m.success).reshape(2, 2).T[d] / 100 * (.85 if k == 2 else 1))
        g, r = m.g / 100, m.r / 100 * (.5 if k == 3 else 1)
        transition.append([[1-g, g], [r, 1-r]])
        pi.append([r / (g+r), g / (g+r)])
        e = .1 if k == 4 else 0
        observe.append([[1-e, e], [e, 1-e]])
    # Float64 fields laid out in the order of the Env struct.
    env = np.concatenate([np.ravel(A) for A in (arrivals, delivery, transition, pi, observe)]).astype(float)
    return env, np.array([float(m.attempts), float(m.payload)])


def evaluate(env, p, weights=None):
    """Return the table metrics. If weights are supplied, also refine p in place."""
    assert p.shape == (33, 13, 11, 2, 2) and p.dtype == np.uint8 and p.flags.c_contiguous
    assert weights is None or (weights.shape == (5, 3) and weights.flags.c_contiguous)
    results = np.zeros((5, 3))
    op(env.ctypes.data, p.ctypes.data, None if weights is None else weights.ctypes.data,
       results.ctypes.data, int(weights is not None))
    return results


def solve(metrics, cap):
    """Restricted master, with 5 reliability and 10 expected resource inequalities."""
    u = np.array(metrics)
    n = len(metrics)
    aub = np.zeros((15, n+1))
    aub[:5, :n] = -u[:, :, 0].T
    aub[:5, n] = 1
    aub[5:10, :n] = u[:, :, 1].T / cap[0]
    aub[10:, :n] = u[:, :, 2].T / cap[1]
    lp = linprog(np.r_[np.zeros(n), -1], A_ub=aub, b_ub=np.repeat([0., 1., 1.], 5),
                 A_eq=np.array([np.r_[np.ones(n), 0.]]), b_eq=[1], bounds=(0, None),
                 options={"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10})
    if not lp.success:
        raise RuntimeError(lp.message)
    w = lp.ineqlin.marginals.reshape(3, 5).T.copy()
    w[:, 0] *= -1
    w[:, 1:] /= cap
    return -lp.fun, lp.x[:-1], w


def run(case, m):
    env, cap = setup(m)
    rules, metrics, seen = [], [], set()

    def add(table):
        key = np.packbits(table).tobytes()
        if key not in seen:
            seen.add(key)
            rules.append(table.copy())
            metrics.append(evaluate(env, table))

    p = np.zeros((33, 13, 11, 2, 2), dtype=np.uint8)
    add(p)
    for rule in [send_reverse, send_sparse]:
        for idx in np.ndindex(p.shape):
            h, b, x, y, c = idx
            p[idx] = h >= 11-x and rule(*idx)
        add(p)
    h, b, x, y, c = np.indices(p.shape)
    for good, poor in [(32, 32), (32, -1), (12, 0), (8, 0), (4, 1), (14, -1), (16, 2)]:
        standalone = (b > 0) & (h-(11-x) <= np.where(y == 0, good, poor))
        add(((h >= 11-x) & ((c == 1) | standalone)).astype(np.uint8))

    for i in range(36):
        val, theta, weights = solve(metrics, cap)
        active = np.where(theta > 1e-10)[0]
        print(case, "round", i, "library", len(rules), "minimum", val)
        n = len(rules)
        # Local search from the current support and three fixed seed tables.
        for j in np.unique(np.r_[active, 1, 2, 3]):
            p = rules[j].copy()
            for step in range(4):
                prev = p.copy()
                evaluate(env, p, weights)
                if np.array_equal(prev, p):
                    break
            add(p)
        if len(rules) == n:
            break
    val, theta, weights = solve(metrics, cap)
    mask = theta > 1e-10
    print(case, "unrounded minimum", val, "support", int(mask.sum()))
    export(ROOT / "regenerated", case, np.array(rules)[mask], theta[mask])


if __name__ == "__main__":
    run("Reverse", CASES[4])
    run("Sparse", CASES[1])

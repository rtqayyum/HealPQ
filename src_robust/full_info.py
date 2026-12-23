"""Floating-point occupancy LP checks of the full-information relaxation."""
from models import CASES, H, B, N


def optimum(m, max_a, max_w):
    """Numerical occupancy LP for the common policy class, independent of pricing."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix, csr_matrix, vstack

    # At each reachable pre-carrier state use wait, piggyback, standalone flows.
    # The last two flows cannot exceed their shares of incoming probability.
    # Combining the two wait flows works because their transitions coincide.
    states = {(0, 0, 0, 0): 0, (0, 0, 0, 1): 1}
    balance, limits, reward, attempts, payload = [], [], [], [], []
    transition = ((1 - m.g/100, m.g/100), (m.r/100, 1 - m.r/100))
    for t in range(H):
        for (time, x, spent, z), row in list(states.items()):
            if time != t:
                continue
            i = 2 * z + int(5 <= x < 10)
            a, q = m.arrival[i] / 100, m.success[i] / 100
            for act in range(3 if spent < B else 2):
                col = len(reward)
                reward.append(q if x == N - 1 and act else 0.)
                attempts.append(int(act == 2))
                payload.append((328 + 24*q) / 352 if act else 0.)
                balance.append((row, col, 1.))
                limits.append((2*row, col, int(act == 1) - a))
                limits.append((2*row + 1, col, int(act == 2) - (1 - a)))
                outcomes = ((0, 1 - q), (1, q)) if act else ((0, 1.),)
                for dx, prob in outcomes:
                    if x + dx == N or H - t - 1 < N - x - dx:
                        continue
                    for zn in (0, 1):
                        state = (t + 1, x + dx, spent + int(act == 2), zn)
                        index = states.setdefault(state, len(states))
                        balance.append((index, col, -prob * transition[z][zn]))

    def matrix(entries, rows):
        ii, jj, data = zip(*entries)
        return coo_matrix((data, (ii, jj)), shape=(rows, len(reward))).tocsr()

    n = len(states)
    rhs = np.zeros(n)
    rhs[:2] = [m.r / (m.g + m.r), m.g / (m.g + m.r)]
    ub = vstack([matrix(limits, 2*n), csr_matrix([attempts, payload])])
    budgets = np.r_[np.zeros(2*n), float(max_a), float(max_w) / 352]
    sol = linprog(-np.array(reward), A_ub=ub, b_ub=budgets,
                  A_eq=matrix(balance, n), b_eq=rhs, method="highs-ipm",
                  options={"ipm_optimality_tolerance": 1e-11,
                           "primal_feasibility_tolerance": 1e-9,
                           "dual_feasibility_tolerance": 1e-9})
    if not sol.success:
        raise RuntimeError(sol.message)
    residual = max(abs(sol.eqlin.residual).max(), -sol.ineqlin.residual.min(), -sol.x.min())
    if residual > 1e-7:
        raise ArithmeticError(f"Check LP accuracy. Maximum residual {residual:g}")
    return -sol.fun



if __name__ == "__main__":
    for base in (CASES[1], CASES[4]):
        results = []
        # Once the true regime is disclosed, the noisy case has the nominal optimum.
        for name, m in [
            ("Nominal / noisy with state revealed", base),
            ("Longer poor runs", base._replace(r=base.r / 2)),
            ("Lower delivery", base._replace(success=[q * .85 for q in base.success])),
            ("Fewer carriers", base._replace(arrival=[a * .75 for a in base.arrival])),
        ]:
            results.append(optimum(m, m.attempts, m.payload))
            print(m.name, name, 100 * results[-1], flush=True)
        print("Numerical minimum (%)", 100 * min(results), flush=True)

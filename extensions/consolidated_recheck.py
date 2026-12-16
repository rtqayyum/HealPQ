"""Independent vectorized reevaluation of archived byte-matched policy witnesses.

Run from any working directory: python extensions/consolidated_recheck.py
Requires NumPy. This is within-study numerical verification; no network or
cryptographic experiment is performed. Reads the archived JSON directly.
"""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent

def oracle(case, lam, mu):
    H, B = case["H"], case["B"]
    D = np.repeat([0, 1, 0], case["counts"])
    N = len(D)
    alpha, beta = case["gb"], case["bg"]
    a = np.asarray(case["arrival"])[:, D].T[None, :, :, None]
    q = np.asarray(case["success"])[:, D].T[None, :, :, None]
    W = 328 + 24*q
    M = np.array([[1-alpha, alpha], [beta, 1-beta]])
    old = np.zeros((B+1, N+1, 2, 4))
    old[:, N, :, 0] = 1

    def score(v):
        return v[..., 0] - lam*v[..., 1] - mu*v[..., 2]

    for h in range(1, H+1):
        v = np.einsum("ij,bxjk->bxik", M, old)
        idle = v[:, :N]
        pig = q*v[:, 1:] + (1-q)*idle
        pig[..., 2] += W[..., 0]
        pig[..., 3] += 1
        stand = pig[:-1].copy()
        stand[..., 1] += 1
        no = idle.copy()
        no[1:] = np.where(
            (score(stand) > score(idle[1:])+1e-13)[..., None],
            stand, idle[1:])
        use = np.where(
            (score(pig) > score(idle)+1e-13)[..., None], pig, idle)
        new = np.zeros_like(old)
        new[:, N, :, 0] = 1
        new[:, :N] = a*use + (1-a)*no
        new[:, :max(0, N-h)] = 0
        old = new
    return np.array([beta, alpha]) @ old[B, 0] / (alpha+beta)


def main():
    cases = json.loads((ROOT/"results/cases.json").read_text())
    rows = []
    for i, c in enumerate(cases):
        path = ROOT/"extensions/results"/f"byte_matched_{i}.json"
        archive = json.loads(path.read_text())
        assert archive["case"] == c["name"]
        heal, baseline = archive["heal"], archive["baseline"]
        mix = sum(s["weight"]*oracle(c, *s["prices"]) for s in heal["support"])
        lam, mu = heal["history"][-1][-2:]
        v = oracle(c, lam, mu)
        cap = np.array([baseline["attempts"]+1e-8, baseline["udp_bytes"]+1e-7])
        upper = v[0]-lam*v[1]-mu*v[2]+lam*cap[0]+mu*cap[1]
        target = np.array([heal[k] for k in ("success","attempts","udp_bytes","frames")])
        rows.append(dict(case=c["name"], replayed=mix.tolist(), archive=target.tolist(),
                         max_abs_error=float(np.max(np.abs(mix-target))),
                         recomputed_upper=float(upper), archive_upper=heal["upper"],
                         upper_error=float(upper-heal["upper"])))
    assert max(r["max_abs_error"] for r in rows) < 1e-7
    assert max(abs(r["upper_error"]) for r in rows) < 1e-9
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()

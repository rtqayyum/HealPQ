# HealPQ

**Resource-Constrained Robust Scheduling for Post-Quantum Key Refresh over Intermittent Messaging Links**

Tariq Qayyum, Abderrahmane Lakas, Bouziane Brik, Abdulmalik Alwarafy, and Mohamed Amine Ferrag.

United Arab Emirates University, Al Ain, UAE (Qayyum, Lakas, Alwarafy, Ferrag); University of Sharjah, Sharjah, UAE (Brik). Corresponding author: Abderrahmane Lakas (alakas@uaeu.ac.ae).

HealPQ schedules an acknowledged eleven-step ML-KEM-768 key refresh by choosing wait, attach or standalone transmission under deadline and communication resource constraints. The implementation includes nominal optimization, robust shared-policy refinement, quiet/active traffic calibration and cumulative spending control.

## Repository layout

- `source/`: scheduling, calibration, simulations, UDP implementation and plotting.
- `src_robust/`: robust optimizer, exported policies, exact verifier and numerical reference results.
- `data/`: ordered availability masks and separate wireless loss series.
- `reference/`: archived numerical results for the chronological comparisons.
- `tests/`: consistency and reproduction checks.
- `validation/`: input extraction scripts and experiment design records.
- `run_all.sh`: complete reproduction driver.

## Reproduce

Use 64-bit Linux, Python 3.12, a C++17 compiler and IPv4 loopback.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
sha256sum --quiet -c MASKS.sha256
bash run_all.sh
```

The driver generates numerical outputs in `results/`, vector plots in `paper/figures/` and regenerated policies in `src_robust/regenerated/`. Do not run Python with assertions disabled. Solver and compiler differences can affect policy search; archived policy tables can be checked separately with `python3 src_robust/verify.py` and `python3 src_robust/verify.py --stress`.

## Results

| Final 420-window evaluation | Sparse (%) | Reverse (%) |
|---|---:|---:|
| Calibrated pricing | 46.341 | 26.408 |
| Reserve | 46.333 | 26.408 |
| Sequence | 44.400 | 24.463 |
| Pricing + floor | 46.366 | 26.390 |
| Marginal + floor | 46.917 | 27.003 |
| HealPQ sequence + floor | 47.495 | 27.145 |

These values use common resource ceilings, not identical actual expenditure. The sparse improvement over calibrated pricing is 1.154 percentage points; the reverse comparison is inconclusive. Retrospective spending adjustment removes the advantage over the marginal baseline. The public traces supply message timing, while delivery is modeled. The 27,058 ML-KEM-768 UDP executions are local functional checks with scripted loss, not physical network measurements.

For the main rows in `reference/floor_replay.csv`, select source All, width 2, prior 0 and rate 95. Probability values in CSVs are on a 0–1 scale. The `challenge_*.csv` files contain the preceding 627-window evaluation, retained as part of the same study; `floor_*.csv` contains the subsequent evaluation. Internal labels SafeSequence, SafeMarginal and SafePricing denote the group-floor objective, not cryptographic security guarantees.

## Data

The released masks encode 32 forward/reverse bit pairs per 16-character hexadecimal field, most significant bit first. Date and week codes preserve resampling groups without publishing original message text, participant names or absolute timestamps. Public sources: [Ubuntu IRC](https://irclogs.ubuntu.com/), [OpenDev](https://meetings.opendev.org/irclogs/), [Bitcoin Core](https://www.erisian.com.au/bitcoin-core-dev/) and [WHATWG](https://matrixlogs.bakkot.com/WHATWG/). See the data notes for extraction and loss-series details. Do not attempt to reidentify participants.

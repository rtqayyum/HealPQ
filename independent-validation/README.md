# HealPQ independent validation and equal-calibration study

The code in this directory extends the earlier reconstruction. It evaluates a scheduling model. An observed message time provides an opportunity in a direction. Packet delivery and ACKs are modeled. The local ML-KEM-768 implementation runs real loopback exchanges with scripted loss. These results provide no evidence of deployment on a live messaging service.

## Main result

The first trajectory search improved its training objective but lost to the calibrated price baseline on the March–May holdout. This motivated a second fit protecting gains in both quiet and active training windows. The new comparison uses only the later June–September holdout. January 2024 is the only source of training windows. Each stage has its own recorded internal plan. Neither plan was registered with a third party.

| June–September 2025, 420 windows | Sparse completion | Reverse completion |
|---|---:|---:|
| Calibrated price | 46.341% | 26.408% |
| Original Reserve | 46.333% | 26.408% |
| First sequence search | 44.400% | 24.463% |
| Pricing with floor | 46.366% | 26.390% |
| Marginal with floor | 46.917% | 27.003% |
| Sequence with floor | 47.495% | 27.145% |

All methods used common spending ceilings. At those ceilings, Sparse beat all five comparators using family-adjusted paired date intervals. Reverse beat only the first sequence search under this criterion. Actual spending differs. Retrospective cost scaling removes the Sparse advantage over the marginal ablation and reverses the comparison with calibrated price in Reverse. Neither a universal improvement nor a live delivery claim is supported.

## New experiment map

- `validation/CHALLENGE.md` and `validation/FLOOR.md` document the two sequential decisions and endpoints. The first test drove the second design and remains in the results. The primary analyses never pool the two date ranges.
- `source/calibrated.py` and `source/sequence.cpp` implement the first fit. The internal labels PriceReserve, Reserve, Pricing, Marginal and Sequence correspond to calibrated price, the original enriched mixture, single-model proposal search, slotwise marginal search and full training masks. Both single-model and decision searches have 96 proposal slots. Decision searches use 192 sweeps. Equal proposal counts require different amounts of computation.
- `source/protected.py` and `source/floor.cpp` implement the stratum-specific objective. Names beginning with Safe in the CSVs indicate the additional training floor. This name makes no claim about cryptographic security. The returned schedule still sees only the original state, current report and carrier. The quiet or active label is never available online.
- `source/challenge.py` scores the first holdout. Its `--floor` option scores the second. The paired bootstrap uses whole calendar dates with 50,000 replicates. `source/weekly.py` is a secondary week-block sensitivity analysis added after scoring. `source/comparison_plot.py` rebuilds the paired interval figure. `tests/comparison.py` validates cohort sizes, cost bounds, search progress, all 36 new fits and the two sets of UDP trials.
- `challenge_*.csv` and `floor_*.csv` contain the results. For the main rows of the replay files use source All, width 2, prior 0 and rate 95. The timing file measures LP and proposal-generation CPU time, excluding initialization and final verification. All proportions and probability differences are stored on a 0–1 scale. Multiply differences by 100 for percentage points. Paired differences subtract the named baseline from the target. The adjusted intervals in the contrasts files cover eight and ten comparisons within the two analysis families, respectively. Weekly estimates are separate diagnostics.
- `*_ledger.csv` gives completion with no refunds in 128 paired chronological streams per source and case. Its Monte Carlo error concerns repeated simulated histories, conditional on the observed ordered inputs. The implementation checks one full stream per policy and source using local UDP, with no refunds. The prior 15,748 loopback checks and these 11,310 new cases total 27,058.

## Reproduce the code release

Work from this directory on 64-bit Linux with g++, Python 3.12 and IPv4 loopback. The root study has a different environment and driver. No external download is needed after installing the pinned dependencies.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
sha256sum --quiet -c MASKS.sha256
bash run_all.sh
```

The driver regenerates policies, simulations, both new cohorts, figures and tests. It writes to `results/`, `paper/figures/` and `src_robust/regenerated/`. The separate `reference/` directory contains the summary CSVs from the manuscript run. Models can differ slightly with numerical libraries. The script requires Python assertions. It should never be run with optimization enabled.

The public release omits the manuscript, author information, original messages, sender names, absolute message times and linkage keys. It provides the exact ordered binary availability masks at each evaluated bin width. Each 16-character hex field encodes 32 forward/reverse bit pairs in chronological order, most significant bit first. Sequential date and week codes preserve the grouping needed for resampling. The key is only a row number. These reduced inputs are sufficient to reproduce scheduling outcomes. Archive reduction checks that require original event metadata are run in the separate full research package. The scripts for rebuilding reduced masks are included. Do not try to link records to participants.

The 2024 source was the public Ubuntu IRC channel. Earlier 2025 checks used OpenDev Nova and Neutron, Bitcoin Core and WHATWG Matrix. The new March–May and June–September comparisons used public Ubuntu, Bitcoin Core, OpenDev Neutron and OpenDev Cinder archives. Respect the conditions of the source archives. Archive availability varies. The later sample has 275 Core, 124 Ubuntu, 19 Neutron and two Cinder windows. No separate population claim is warranted for Cinder. The independent Wi-Fi interval series is described in the data notes. It has no joint clock with the conversation masks.

Public source archives include [Ubuntu](https://irclogs.ubuntu.com/), [OpenDev](https://meetings.opendev.org/irclogs/), [Bitcoin Core development](https://www.erisian.com.au/bitcoin-core-dev/) and [WHATWG](https://matrixlogs.bakkot.com/WHATWG/).


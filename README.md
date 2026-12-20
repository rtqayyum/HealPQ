# Independent validation and equal-calibration experiments

[Open the new study](independent-validation/README.md) for the two held-out 2025 comparisons, the scheduling code, reduced replay inputs, tests and summary results. The root-level study below is an earlier synthetic release. The manuscripts remain separate.

---

# HealPQ: code and results (reconstructed study)

Manuscript and Overleaf sources are maintained separately and intentionally omitted from this repository. [Research handoff](NEXT_STEPS.md) · [Validation roadmap](../../issues/1).

This code and results release accompanies the separately distributed manuscript **HealPQ: Certified Deadline–Resource Trade-offs for Directional Post-Quantum Key Refresh over Intermittent Messaging Links**. It is a fresh, self-contained study, not the recovered original repository. All scenario distributions are synthetic. ML-KEM, HMAC, UDP loopback, and AES-GCM probes are actually executed. No Signal/SPQR or PQ3 runtime, physical radio, external trace, energy instrument, active-PCS prover, or independent external reviewer is represented.

## Reproduce

Tested with Python 3.13, the versions in `requirements.txt`, and OpenSSL 3.5.5 with ML-KEM support. Create a virtual environment; install dependencies and confirm that `openssl list -kem-algorithms` includes ML-KEM-768. From this folder run:

```sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1
python run_study.py
python validate.py
python robust.py
python crypto_replay.py
python plots.py
python audit_results.py
```

The first Numba compilation may take longer than subsequent runs. No external web services are needed after dependencies are installed. On Windows use equivalent environment commands; the implementation has only been tested in Linux. A fresh `results/` can be generated from scratch. The deterministic random schedule seeds are in the scripts and results. Cryptographic keys and nonces are intentionally nondeterministic; the replay outcome counts should match with identical event draws, but wall times and actual secret values will not. Secret values are not archived. Generated timing fields are process-level measurements, not pure primitive benchmarks.

## Contents

- `model.py` — case definitions, backward dynamic program, guard library, master LP, column generation, paired MC simulation.
- `run_study.py` — exact nominal comparisons, expected-resource matched optima, 42-point frontier, hard cap/deadline/skew sweeps, 40,000 shared histories per nominal case, frozen-policy shifts, pooled-direction comparison.
- `validate.py` — separately implemented forward evaluation, sparse occupation-measure LP, analytic boundary checks.
- `robust.py` — max-min library mixture across nominal and three synthetic shifts. Preserves infeasible Chatty result at F=13 and repeats with F=15; no global robust guarantee.
- `crypto_replay.py` — real OpenSSL ML-KEM-768, local UDP framing, injected data and ACK erasure, transcript confirmation, bidirectional AES-GCM probes, selected negative tests.
- `plots.py` — ten vector plots; `figures/` contains the generated copies.
- `audit_results.py` — archive-level consistency and claim checks.
- `results/` — CSV/JSON/NPZ outcomes and selected policy arrays; `logs/` — observed execution logs.
- `PROVENANCE_AND_SUBMISSION.md` — what changed, limitations, outstanding evidence and author checklist.
- `SHA256SUMS.txt` — original code/results checksum manifest; mutable README and handoff are excluded.

### Data dictionary

`success` is a probability in exact summary CSVs; it is binary in individual episode/replay outputs. `standalone` counts attempted standalone data frames; `frames` counts all attempted data frames; `censored_slots` counts slots until completion, or H on failure. NPZ `episodes_i.npz` keys use underscores for method names and arrays use columns [success, standalone, frames, censored_slots, progress]. `policy_i_*.npz` contains a tensor of shape (K,H+1,B+1,N+1,2), and normalized episode-mixture `weights`; 1 denotes transmit standalone if no eligible carrier and b>0. State index order is good=0, poor=1. Case indices follow `results/cases.json`.

`matched.csv` is the historical frame-matched comparison. The consolidated manuscript's primary byte-matched comparison is `extensions/results/review_summary.csv`. Its `gain_pp` is a percentage-point difference, not a relative percent change. `gap` and `common_gap` are numerical duality gaps in probability units. `mc_lo_pp`, `mc_hi_pp` describe paired simulation uncertainty only. `dual_certificates.csv` records each pricing iteration. `robust.csv` marks infeasible library budgets with `feasible=0` and NaN metrics. `crypto_replay.csv` records actual UDP refresh payload bytes (excluding app probes and lower headers), conservative reserved bytes, ACK/data erasures, negative tests and application decryption. Loopback traces use modeled losses, not measured network losses. The `old_key` probe uses an independent random previous secret, not a recovered compromised ratchet state.

## Model boundary

The original policy class requires piggyback on eligible application carriers while the deadline is feasible. The extended primary policy class permits carrier skipping. Both permit at most one data-plus-feedback exchange per slot. State and model parameters are known, feedback is atomic within a slot, and the shared ledger is assumed. Only the hard standalone cap is pathwise. Expected cost and optimality certificates are conditional on the modeled distribution. This is not a full active-adversary cryptographic security proof or a production-ready transport implementation. Do not deploy the harness to protect real messages.

## 17 December research extension
See [extensions/README.md](extensions/README.md) for exact rational certificates, selective-carrier Guard comparisons, and an ideal-authentication state checker. [New results](extensions/results/summary.csv). These are synthetic/model-based results, not production protocol or physical-network validation. Manuscript and Overleaf remain outside the current tree.

## Reviewer follow-up: phase-aware and UDP-byte-matched comparison (17 December 2026)

The strengthened baseline now includes separately tuned good-/poor-link thresholds before and after the first ML-KEM flight and nine optional-carrier filters. It considers 19,669–19,878 candidates per authored scenario; HealPQ and Guard have identical carrier-skip actions. The scripted erasure model implies **expected incremental UDP payload = 328 + 24q bytes per attempted data frame**, including expected HMAC ACK payload but excluding lower-layer headers, application messages and physical retransmissions. HealPQ is constrained to the Guard's realized expected attempts and UDP payload.

The **modeled byte-matched gains** are **5.177 percentage points in Sparse (66.671% Guard versus 71.848% HealPQ)** and **3.410 points in Reverse bottleneck (87.352% versus 90.762%)**. The remaining four are between 0.0015 and 0.5134 pp. [Six-case results](extensions/results/review_summary.csv) · [Phase-aware Guard](extensions/phase_aware_guard.py) · [Byte-accounted optimizer](extensions/byte_matched.py) · [24 independent forward-flow checks](extensions/results/byte_validation.json) · [Reviewer response and research gates](extensions/REVIEW_RESPONSE.md).

These are **synthetic-model calculations with numerical duality gaps**, not experimental improvements measured on independent traffic traces, deployed SPQR, PQ3, or hardware. The older frame-matched exact rational witnesses are separate. The journal manuscript, Overleaf source and graphical abstract are distributed **outside this repository**.

## Consolidated manuscript evidence (17 December 2026)

The single 14-page manuscript and Overleaf ZIP are distributed separately. They restore the results-rich manuscript at [2dcafd5](https://github.com/rtqayyum/HealPQ/commit/2dcafd56c8553294672443b74f50c73cd3e5ddac) and consolidate the original frame-matched study and extensions pinned at [24bb434](https://github.com/rtqayyum/HealPQ/commit/24bb4348a41f4cdc3f20d3932ac15e5e3e990373). No previous result is overwritten.

- Primary comparison: [phase-aware byte-matched results](extensions/results/review_summary.csv).
- Historical results: [frame-matched comparison](results/matched.csv), [42-point resource frontier](results/frontier.csv), [sensitivity sweeps](results/sweeps.csv), [direction ablation](results/pooled.csv), [model shifts](results/shift.csv), [robustness](results/robust.csv), and [loopback replays](results/crypto_replay.csv).
- New numerical validation: [vectorized byte witness checker](extensions/consolidated_recheck.py) and [executed check output](extensions/results/consolidated_byte_recheck.json). Run `python extensions/consolidated_recheck.py` with NumPy installed. It independently reevaluates all six archived HealPQ mixture supports and final dual prices using a vectorized recurrence. The local execution on extracted archive inputs reproduced the four metrics with maximum absolute discrepancy 9.095e-13 in their respective units; the upper probability bound agreed within 2.221e-16. This does not rerun the Guard library or constitute external replication.
- The two loopback suites contain 768 trials, 676 confirmations and 1,352 successfully decrypted application probes. The 12 rational frame certificates and the six numerical byte certificates are distinct evidence.

The scope is conditional scheduling and functional transport validation. Independent traffic traces, full SPQR/PQ3 integration, physical radio/energy experiments and a compositional active-adversary security proof remain outstanding. Manuscript author metadata, disclosures and journal-specific formatting require final human review.

# HealPQ research handoff — 16 December 2026

## State of the archived release
This repository contains the complete **reconstructed** HealPQ experiment and manuscript package from the 16 December 2026 project iteration. The historical original HealPQ repository and exact scripts were not recovered. Please do not present this release as an exact reproduction of the original study.

The checked Git tree contains all 123 expected release files (including the README); all 122 non-README file Git blob hashes matched the local release manifest on upload. The code/results and Overleaf archives were extracted rather than committed as opaque ZIP files.

## Where to start
- `README.md`: dependencies, one-command-per-stage reproduction, data dictionary, modeling boundaries.
- `PROVENANCE_AND_SUBMISSION.md`: precise completed evidence, negative results and unfinished publication gates.
- `manuscript/HealPQ_Final_Manuscript.pdf`: compiled research manuscript.
- `overleaf/main.tex` and `overleaf/references.bib`: editable LaTeX and bibliography, with vector figures under `overleaf/figures/`.
- `model.py`, `run_study.py`, `validate.py`, `robust.py`, `crypto_replay.py`, `plots.py`, `audit_results.py`: scripts.
- `results/`, `logs/`, `figures/`: computed outputs, actual run logs and ten figures.

## Current claims, scope and known negative findings
Mathematical scheduling optimization and numerical validation are conditional on a finite-horizon synthetic model, its state information and its distributional assumptions. A tuned guard is already nearly optimal in several conditions; do not extrapolate the largest sparse-traffic gains to every network. Robustness is defined over four prespecified synthetic environments and the tested restricted policy library. The ML-KEM-768 UDP experiment is an authenticated local functional loopback with injected erasures, **not** deployment evidence, a Signal SPQR integration, or an end-to-end active-adversary post-compromise-security proof.

## Publication gates still open
1. Recover original source/provenance; identify which comparisons are reconstructive and which directly reproduce historical results.
2. Pin and execute Signal SPQR/ML-KEM Braid and, where feasible and authorized, comparable PQ3 functionality. Produce full-protocol candidate/baseline traces with matching traffic and costs.
3. Specify a formal active-adversary model (key exposure, authentication, compromise timing, erasure, epoch binding, downgrade, multidevice) and independently review a compositional PCS argument.
4. Obtain real endpoint and radio/network data, calibrated time uncertainty and energy measurements, packet traces and application impact; perform held-out evaluation.
5. Arrange independent replication against a signed release, literature/novelty assessment, author approval, journal formatting and declarations.

## Suggested start in the next project chat
> Continue the HealPQ research from GitHub repo https://github.com/rtqayyum/HealPQ. Read README.md, NEXT_STEPS.md and PROVENANCE_AND_SUBMISSION.md, audit the manuscript and source, then work on the outstanding SPQR integration and formal active-adversary security claims without fabricating physical results. Commit changes on a separate research branch and report exact evidence.

## Reproduction reminder
```bash
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1
python run_study.py
python validate.py
python robust.py
python crypto_replay.py
python plots.py
python audit_results.py
```
OpenSSL 3.5 with ML-KEM-768 support is required for the cryptographic replay. Never deploy the research harness as production secure messaging.

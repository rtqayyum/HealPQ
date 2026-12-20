# Common-budget robust search and verification

These numerical routines implement the shared decision refinement used by the paper. The model constants and seed tables are in models.py. Run commands in this section from the src_robust directory. The complete experiment driver and matched refinement are described in the parent README.

## Check the fixed policies

Run these commands in the extracted directory using Python 3.10 or later. No additional packages are required for these two checks.

```sh
python3 verify.py
python3 verify.py --stress
```

The first command recomputes every value in design_results.csv using exact integer and rational arithmetic and checks the ceilings without solver tolerance. The second recomputes compound_results.csv on 11 additional combinations per focal case and reports any budget excesses. The CSV files contain rounded displays. An offline search cannot see the 11 additional combinations. These tests are distinct from the paper's 12 randomly sampled holdouts.

Each policy CSV row gives remaining credits b, acknowledged progress x, reported regime y (0 good, 1 poor), carrier c and a 32-character action string. Keep the strings as text to preserve leading zeros. The first bit corresponds to h=1 remaining slot, the last to h=32. A zero means wait. A one means transmit on the carrier if available, otherwise use one credit. The asserted zero-credit rule prevents overspending even on failed sends. The weights files use exact fractions. All successes, failures, no-send paths and any all-idle mass are included.

The verifier starts at the stationary regime distribution and recomputes it for long poor runs. It uses H=32, B=12, N=11, five forward deliveries, five reverse deliveries and one forward confirmation. It counts 352 bytes for a successful send and 328 bytes in expectation for a failed send under the equal data/ACK erasure split. The expected ceilings are 6 standalone sends and 3076.455541 or 4576 bytes. The four single changes to nominal are multiplying arrivals by 0.75, multiplying success probabilities by 0.85, halving poor-to-good transitions and flipping the observed regime with independent probability 0.1.

The separate stress test crosses two or more of these changes. All 22 case/combination checks remained within the expected ceilings, with minima of 27.620% and 28.760% when all four changes were present. These examples illustrate how budgets can hold while deadline reliability falls.

## Recreate the candidate search

Optional. Tested with Linux, a C++17 compiler, Python 3.12, NumPy 2.3.5 and SciPy 1.17.0. In the extracted directory run

```sh
g++ -std=c++17 -O3 -march=native -shared -fPIC refine.cpp -o refine.so
OPENBLAS_NUM_THREADS=1 python3 search.py
python3 verify.py regenerated
```

The search writes to regenerated/ and leaves the supplied tables intact. Compiler, platform and LP tie choices can affect the candidate sequence. Use the bundled CSV tables to verify the reported values. search_log.txt records the reference run.

1. Start with an all-idle table, two hand-designed rules for the two focal conditions, and seven slack rules. The initial rules are defined in models.py and search.py.
2. Evaluate each table by forward propagation across five models. Solve the restricted max-min LP of Eq. (7) with separate per-model ceilings. Use the dual multipliers as reward and cost weights.
3. For active tables and three fixed seeds, compute the probability of reaching each state under each design model. Sweep backward in time. For each shared decision, sum weighted send-minus-wait values over models and hidden regimes, using the forward state probability and the likelihood of the observed regime and carrier. Set the action once for the shared observation. A decision never sees the model index or hidden state. Repeat up to four times, recomputing occupancies, and add distinct candidates. Retain earlier tables and re-solve the master. This is a local search. No claim of exact global pricing is made.
4. Stop after 36 rounds or when no new tables are found. Round each selected weight down in billionths and remove one more billionth per table, assigning the remainder to idle. Verify the resulting mixture separately using the exact backward evaluator.

The search is related to coordinate ascent for multiple models. See X. Su and M. Petrik, [Solving multi-model MDPs by coordinate ascent and dynamic programming](https://proceedings.mlr.press/v216/su23a.html), UAI 2023. Here the weights come from a constrained worst-case mixture problem.

## Check the upper estimates

With NumPy and SciPy installed, run `python3 full_info.py`. This optional step takes several minutes. It independently solves the fully observed state-flow LP for each physical model and takes the minimum. With the true regime revealed, the noisy-observation model has the nominal optimum. The LP uses floating-point arithmetic. Its output is distinct from the exact feasibility check.

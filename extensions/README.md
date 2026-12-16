# Extended HealPQ reproducibility package (17 December 2026)

All network scenarios are synthetic, taken from the reconstructed study. The prior 16 December results remain intact. No full SPQR/PQ3 comparison or physical measurements are claimed.

## Reproduce
From this directory:
    python -m pip install -r requirements.txt
    python verify_witnesses.py
    python certified_frontier.py
    python selective_guard.py
    python epoch_model.py

The compact witnesses regenerate exact rational bounds, without invoking a floating optimizer. The optimizer regenerates the full rational metrics, mixture weights and history in certificate_0.json through certificate_5.json. The exact certificate is conditional on the model, rational inputs, and stated expected ceilings (archived guard costs plus 1e-10). The selective guard library has 9,443 candidates across six cases. The baseline LP is numerical; candidate class uses the same carrier-skip/standalone action choices and information but restricts policy form to a finite threshold library. summary.csv reports probabilities, percentage-point gains, and candidate counts. The reverse-bottleneck gain against selective Guard is 3.746 pp; the gain against original forced Guard is not the fairer comparison.

The epoch checker is an ideal-authentication finite-state abstraction, not a cryptographic proof. It verifies 68 states and 157 transitions and reports an authentication-exposure counterexample plus reachable one-sided confirmation. It does not test HMAC, ML-KEM, actual packets, or key confidentiality.

run_upstream_spqr.sh is a prepared, unexecuted upstream unit-test script for Signal commit 3a69df8f01179fce970693f072b710a8ab8dc6c2. It requires network access and Rust; even passing upstream tests is not HealPQ integration. The test host here lacked network access and Cargo. Physical trials, active-adversary PCS and independent reproduction remain open. The optional-carrier scheduler has not been exercised in the old UDP harness.

Manuscript and Overleaf files are intentionally maintained outside the current repository tree.

# Reviewer response and validation notes — 17 December 2026

This revision was produced using the prior code/results archive, the six authored cases, and a separately defined phase-aware guarded library. Only modeled results are claimed.

## Review findings addressed

1. **Phase-aware Guard**: separate threshold pairs on good and poor links before/after phase 1 (2,025 standalone tables) crossed with nine optional-carrier filters, plus all previous selective-Guard rules. Across the six cases this evaluates over 117,000 rule combinations (candidate counts in `review_summary.csv`). Both Guard and HealPQ may decline carriers; cap-only comparisons are not the primary claim.
2. **Expected byte accounting**: for the **current scripted replay erasure model only**, an attempt transmits 304 data UDP bytes and returns a 48-byte ACK with probability `(1+q)/2`; expected incremental refresh UDP payload is `328+24*q` bytes per attempted frame. Data and ACK loss are separated as in the UDP loopback; lower-layer headers, ordinary app packets, device energy, and control-channel costs remain excluded. For each scenario Guard is tuned at its old A cap and `352 * old Guard F` as a conservative byte reservation; HealPQ is then tuned to Guard's *realized* A and W, with tiny numerical tolerances. The resulting gains are not real-network packet byte measurements.
3. **Independent DP cross-check**: `validate_bytes.py` evaluates 24 priced policies through a forward state-occupancy implementation and the backward oracle; max metric difference in absolute units is in `byte_validation.json`. These are within-study numerical checks, not external replication.
4. **Adverse findings retained**: four modeled regimes have small gains, model shift can reverse a nominal gain, observed completion time and PCS are not inferred from deadline probability. Data are not independent network traces.
5. **Authorship/disclosures**: IEEE requests an acknowledgment when content (including code, text, figures) is AI generated. The author must review and make final disclosures.

## Unresolved publication gates

- Collect legally obtained bidirectional per-message traces with timestamp uncertainties, payload sizes, traffic direction and delivery/ACK loss, under explicit permissions and privacy safeguards. Predefine fitting and held-out splits; do not use authors' synthetic traces as independent validation.
- Integrate pinned upstream Signal SPQR and test real epoch/first-fresh-key-use in both directions on shared traces, with full bandwidth accounting and rekey failure semantics. Upstream unit-test script alone is not integration. PQ3 remains literature context.
- Prove PCS only under an explicit active-adversary model and compositional authentication/erasure/compromise assumptions, with independent review; the ideal-auth model reports an exposed-key counterexample.
- Obtain endpoint/radio/energy calibration and an independent dated reproduction report. The project cannot claim these were performed here.

## Disclosure template to revise and confirm

"The authors used OpenAI ChatGPT (GPT-6) to assist with drafting and editing prose, developing and reviewing Python experiment code, developing figure and LaTeX layouts, and organizing the reproducibility package, including the mathematical optimization, experimental methodology, results presentation, and supplement. All reported computations and source code require author verification; ChatGPT is not an author. The human authors take responsibility for accuracy, originality and integrity." This should be edited to enumerate actual usage and relevant sections accurately.

## IEEE OJ-COMS submission constraint

The journal's currently published guidance states **14 pages upon initial submission**, extendable to **16 after revision**, for original manuscripts newly submitted on or after 1 January 2027. The combined review document here is *not* a single consolidated IEEE article, even if 14 pages, and must not be mistaken for a ready-to-submit main paper.

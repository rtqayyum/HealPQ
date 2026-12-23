#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export WORKERS="${WORKERS:-4}"
export MPLBACKEND=Agg
mkdir -p results paper
for f in src_robust/refine source/dp source/graph source/account source/sequence source/floor; do
  g++ -std=c++17 -O3 -march=native -fPIC -shared "$f.cpp" -o "$f.so"
done
python3 src_robust/search.py > results/search_regeneration.txt
export HEALPQ_TABLES=regenerated
python3 src_robust/verify.py src_robust/regenerated > results/robust_exact.csv
python3 src_robust/verify.py src_robust/regenerated --stress > results/compound_exact.csv
if ! cmp -s results/robust_exact.csv src_robust/design_results.csv; then
  echo "Search differs from archived policy values. Check numerical solver versions." >&2
fi
python3 src_robust/full_info.py > results/full_info.txt
for job in experiments nominal_exact matched sensitivity traces trace_costs traffic_fit trace_validation simulation loopback figures price_reserve external deployment external_udp validation_figures calibrated challenge protected; do
  echo "Running $job"
  python3 "source/$job.py" | tee "results/$job.log"
done
python3 source/challenge.py --floor | tee results/floor.log
python3 source/weekly.py
python3 source/comparison_plot.py
python3 tests/check.py
python3 tests/reader.py
python3 tests/validation.py
python3 tests/comparison.py
# Timing is machine-dependent. Keep it distinct from the historical sample.
python3 source/measure_link.py loopback --out results/probes_repeat.csv

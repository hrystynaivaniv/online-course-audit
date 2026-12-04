#!/bin/zsh
# S5: re-run the deterministic analysis of the two retained raw exports (C01, C31) with exit windows of 14, 30, 60 and 90 days.
# The exit window is read from CR_EXIT_DAYS by scripts/engine_copy/analyze.py, a copy of the pipeline's analysis step
# in which only the 30-day window is a parameter (the pipeline's own step has the window fixed at 30 days).
# Also needs RAW_DIR (folder with the raw exports) and _internal/s5_exports.json mapping C01/C31 to export folders (not public).
cd ${0:A:h}/..
ENGINE=scripts/engine_copy/analyze.py
[ -f $ENGINE ] || { echo "missing $ENGINE - S5 cannot be re-run"; exit 1; }
export CR_DUCKDB_MEMORY=12GB CR_DUCKDB_THREADS=6
for code in C01 C31; do
  c=$(python -c "import json;print(json.load(open('_internal/s5_exports.json'))['$code'])")
  for d in 14 30 60 90; do
    o=_internal/s5/${c}/w$d; mkdir -p $o; t0=$(date +%s)
    CR_EXIT_DAYS=$d python $ENGINE $RAW_DIR/$c $o > $o/log.txt 2>&1 && echo "$code w$d ok $(( $(date +%s)-t0 ))s" || echo "$code w$d FAILED"
  done
done

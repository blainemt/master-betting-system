#!/bin/bash
# GB-175 Runpod batch 21 suite: inverse-line / near-miss sweeps, waves 3..8, research only.
cd /root/batch21
PY=/root/batch21/venv/bin/python
for wave in 3 4 5 6 7 8; do
  mkdir -p artifacts/wave$wave
  echo "WAVE $wave START $(date -u +%FT%TZ)"
  pids=()
  for s in NBA NFL NHL NCAAB ALL; do
    mkdir -p artifacts/wave$wave/$s
    ( cd artifacts/wave$wave/$s && $PY -u /root/batch21/inverse_nearmiss_sweep.py --sport $s --wave $wave \
        --input-file /root/batch21/fs_parlay_legs.parquet --out-dir . --boot 40000 --perm 10000 > run.log 2>&1; echo $? > exit_code ) &
    pids+=($!)
  done
  for p in "${pids[@]}"; do wait $p; done
  echo "WAVE $wave END $(date -u +%FT%TZ)"
done
echo 0 > /root/batch21/exit_code
echo DONE

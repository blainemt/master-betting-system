#!/bin/bash
# GB-200 Runpod worker: runs a range of waves of gb200_sweep across spare CPU cores (research only).
# usage: run_waves.sh START_WAVE END_WAVE PARALLEL
cd /root/gb200
S=$1; E=$2; P=${3:-40}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
mkdir -p out
: > jobs_${S}_${E}.txt
for w in $(seq $S $E); do
  for t in T1 T2 T3 T4 T5 T6 T7; do
    for s in NBA NHL NCAAB NFL NCAAF; do
      if [ "$s" = "NCAAF" ] && { [ "$t" = "T3" ] || [ "$t" = "T6" ]; }; then continue; fi
      echo "$t $s $w" >> jobs_${S}_${E}.txt
    done
  done
done
echo "START $(date -u +%FT%TZ) waves $S-$E jobs $(wc -l < jobs_${S}_${E}.txt)"
cat jobs_${S}_${E}.txt | xargs -P $P -L 1 -n 3 bash -c 'mkdir -p out/${0}_${1}_w${2}; /root/batch21/venv/bin/python -u /root/gb200/gb200_sweep.py --theme $0 --sport $1 --wave $2 --boot 4000 --out-dir out/${0}_${1}_w${2} > out/${0}_${1}_w${2}/run.log 2>&1; echo $? > out/${0}_${1}_w${2}/exit_code'
echo "DONE $(date -u +%FT%TZ)"
echo 0 > exit_${S}_${E}

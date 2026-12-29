#!/bin/bash
# Date-agnostic daily grading runner (added 2026-11-20). Usage: bash scripts/daily_grading_run.sh
cd /workspace/master-betting
T=$(TZ=America/Los_Angeles date +%F); Y=$(TZ=America/Los_Angeles date -d yesterday +%F)
L=research/daily_grading_$T; mkdir -p $L; : > $L/status.txt
bash scripts/ensure_running.sh > $L/ensure.log 2>&1; echo "ensure rc=$?" >> $L/status.txt
for st in "iterate:models/iterate.py" "frozen_grade:-m daily_top50 --grade" "dabble:scripts/nightly_dabble_grade.py" "postmortem:scripts/daily_postmortem.py --date $Y" "fit_cal_blend:scripts/fit_cal_blend.py" "reliability:scripts/daily_model_reliability_20261115.py" "clv:scripts/clv_report.py"; do
  n=${st%%:*}; a=${st#*:}
  timeout 3000 nice python3 $a > $L/$n.log 2>&1; echo "$n rc=$?" >> $L/status.txt
done
echo ALLDONE >> $L/status.txt

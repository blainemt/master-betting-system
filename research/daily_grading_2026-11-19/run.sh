cd /workspace/master-betting
L=research/daily_grading_2026-11-19
for st in "iterate:models/iterate.py" "frozen_grade:-m daily_top50 --grade" "postmortem:scripts/daily_postmortem.py --date 2026-11-18" "fit_cal_blend:scripts/fit_cal_blend.py" "reliability:scripts/daily_model_reliability_20261115.py" "clv:scripts/clv_report.py"; do
 n=${st%%:*}; a=${st#*:}
 echo "== $n $(date)" >> $L/status.txt
 timeout 3000 nice python3 $a > $L/$n.log 2>&1; echo "$n rc=$?" >> $L/status.txt
done
echo ALLDONE >> $L/status.txt

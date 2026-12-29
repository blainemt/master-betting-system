N=/workspace/master-betting/research/live_snipe/nov4
cd $N
for i in $(seq 1 600); do [ -s chosen_SAFE30.json ] && [ -s chosen_SAFE50.json ] && [ -s ../../codex_nov4_safe/REPORT.md ] && break; sleep 10; done
sleep 30
run(){ python3 refresh_keep.py $N/chosen_$1.json > go_$1.log 2>&1; (cd ../nov2/k3 && AB_CC=15000 AB_RATIO=$3 python3 place_ab.py $N/chosen_$1.json NOV4_$1 $2 x) >> go_$1.log 2>&1; echo DONE >> go_$1.log; sleep 65; }
run SAFE30 22 0.72
run SAFE50 35 0.70

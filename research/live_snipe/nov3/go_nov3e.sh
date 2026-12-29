cd /workspace/master-betting/research/live_snipe/nov3
N=/workspace/master-betting/research/live_snipe/nov3
python3 refresh_any.py $N/chosen_X300.json > go_X300.log 2>&1
(cd ../nov2/k3 && AB_CC=15000 AB_RATIO=0.65 python3 place_ab.py $N/chosen_X300.json NOV3_X300 300 x) >> go_X300.log 2>&1
echo DONE >> go_X300.log
sleep 65
python3 refresh_any.py $N/chosen_X500.json > go_X500.log 2>&1
(cd ../nov2/k3 && AB_CC=15000 AB_RATIO=0.49 python3 place_ab.py $N/chosen_X500.json NOV3_X500 500 x) >> go_X500.log 2>&1
echo DONE >> go_X500.log

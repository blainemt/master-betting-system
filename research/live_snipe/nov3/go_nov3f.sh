cd /workspace/master-betting/research/live_snipe/nov3
N=/workspace/master-betting/research/live_snipe/nov3
python3 refresh_any.py $N/chosen_X300b.json > go_X300b.log 2>&1
(cd ../nov2/k3 && AB_CC=15000 AB_RATIO=0.70 python3 place_ab.py $N/chosen_X300b.json NOV3_X300B 300 x) >> go_X300b.log 2>&1
echo DONE >> go_X300b.log
sleep 65
python3 refresh_any.py $N/chosen_X500b.json > go_X500b.log 2>&1
(cd ../nov2/k3 && AB_CC=15000 AB_RATIO=0.68 python3 place_ab.py $N/chosen_X500b.json NOV3_X500B 500 x) >> go_X500b.log 2>&1
echo DONE >> go_X500b.log

cd /workspace/master-betting/research/live_snipe/nov3
for i in $(seq 1 60); do grep -q DONE go_STRETCH3.log 2>/dev/null && break; sleep 5; done
sleep 65
python3 refresh_large.py > go_LARGE2.log 2>&1
cd ../nov2/k3
AB_CC=18000 AB_RATIO=0.70 python3 place_ab.py /workspace/master-betting/research/live_snipe/nov3/chosen_LARGE_live.json NOV3_LARGE2 45 x >> /workspace/master-betting/research/live_snipe/nov3/go_LARGE2.log 2>&1
echo DONE >> /workspace/master-betting/research/live_snipe/nov3/go_LARGE2.log

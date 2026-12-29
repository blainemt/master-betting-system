cd /workspace/master-betting/research/live_snipe/nov3
for i in $(seq 1 120); do grep -q DONE go_LARGE.log 2>/dev/null && break; sleep 10; done
sleep 75
cd ../nov2/k3
AB_CC=18000 python3 place_ab.py /workspace/master-betting/research/live_snipe/nov3/chosen_STRETCH_live.json NOV3_STRETCH3 20 x > /workspace/master-betting/research/live_snipe/nov3/go_STRETCH3.log 2>&1
echo DONE >> /workspace/master-betting/research/live_snipe/nov3/go_STRETCH3.log

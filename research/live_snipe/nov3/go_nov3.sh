cd /workspace/master-betting/research/live_snipe/nov2/k3
AB_CC=18000 python3 place_ab.py /workspace/master-betting/research/live_snipe/nov3/chosen_SMALL_live.json NOV3_SMALL 3.7 x > /workspace/master-betting/research/live_snipe/nov3/go_SMALL.log 2>&1
sleep 90
AB_CC=18000 python3 place_ab.py /workspace/master-betting/research/live_snipe/nov3/chosen_STRETCH_live.json NOV3_STRETCH 22 x > /workspace/master-betting/research/live_snipe/nov3/go_STRETCH.log 2>&1
echo DONE >> /workspace/master-betting/research/live_snipe/nov3/go_STRETCH.log

N=/workspace/master-betting/research/live_snipe/nov4
cd $N
run(){ python3 refresh_keep.py $N/chosen_$1.json > go_$1.log 2>&1; (cd ../nov2/k3 && AB_CC=15000 AB_RATIO=$3 python3 place_ab.py $N/chosen_$1.json NOV4_$1 $2 x) >> go_$1.log 2>&1; echo DONE >> go_$1.log; sleep 65; }
run SAFE 9 0.75
run BIG1 250 0.70
run BIG2 550 0.64
run BIG3 1000 0.63

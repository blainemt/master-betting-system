N=/workspace/master-betting/research/live_snipe/nov4
cd $N
for i in $(seq 1 540); do [ -s chosen_MEGA_A.json ] && [ -s chosen_MEGA_B.json ] && [ -s ../../codex_nov4_mega/REPORT.md ] && break; sleep 10; done
sleep 30
mm(){ python3 -c "import json;d=json.load(open('$N/chosen_$1.json'));print(max(5,int(0.7/float(d['prod_ask']))))"; }
run(){ python3 refresh_keep.py $N/chosen_$1.json > go_$1.log 2>&1; M=$(mm $1); echo MINMULT $M >> go_$1.log; (cd ../nov2/k3 && AB_CC=15000 AB_RATIO=0.70 python3 place_ab.py $N/chosen_$1.json NOV4_$1 $M x) >> go_$1.log 2>&1; echo DONE >> go_$1.log; sleep 65; }
run MEGA_A
run MEGA_B
echo ALLDONE > go_mega.done

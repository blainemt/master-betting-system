set -e; cd /workspace/master-betting/research/live_snipe/c5
python3 fetch.py >/dev/null; python3 box.py; python3 select.py >/tmp/c5_sel.txt; python3 build.py; cp /tmp/c5_legs.json legs_C5.json; cp /tmp/c5_box.json box_snapshot.json

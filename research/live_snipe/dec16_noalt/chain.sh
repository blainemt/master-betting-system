cd /workspace/master-betting
python3 research/live_snipe/dec16_noalt/build.py
python3 - <<'PY'
import json
for n in ('D16_NO3PT1000','D16_NO3PT500','D16_NOALT500'):
    f='research/preflight/staged_%s.json'%n; d=json.load(open(f))
    for l in d['legs']: l['mk']=l['stat_type']
    json.dump(d,open(f,'w'),indent=1)
PY
for n in D16_NOALT500 D16_NO3PT1000 D16_NO3PT500; do python3 research/preflight/preflight.py staged research/preflight/staged_$n.json --floor 0.80 >/dev/null 2>&1 & done; wait
for n in D16_NOALT500 D16_NO3PT1000 D16_NO3PT500; do S=$(grep -m1 Summary research/preflight/2026-12-16_${n}_STAGED.md); echo "$n $S"; case "$S" in *DROP*) echo SKIP $n;; *) (cd research/live_snipe/dec16_noalt && PYTHONPATH=.. python3 place.py $n > run3_$n.log 2>&1);; esac; done
echo CHAIN DONE
import json, collections
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if '"combo_fill"' in l]
rows=[r for r in rows if r.get('event')=='combo_fill' and str(r.get('slate_date') or r.get('ts_pt') or '').startswith('2026-12-30')]
seen={}
for r in rows:
    for l in r.get('legs') or []:
        seen.setdefault((l.get('ticker'), l.get('side')),l)
n=0
cnt=collections.Counter()
for k,l in seen.items():
    mp=l.get('model_p'); ask=l.get('side_ask'); mg=l.get('model_gate') or {}
    gp = mg.get('recal_p', mg.get('model_p'))
    cnt[('gate_vs_ask_ok', gp is not None and gp>=ask)]+=1
    cnt[('legmp_eq_gate', mp is not None and gp is not None and abs(mp-(mg.get('model_p') or -1))<1e-6)]+=1
    if l.get('prob_source')=='model' and mp<ask and n<8:
        n+=1; print(json.dumps({x:l.get(x) for x in ('ticker','side','side_ask','model_p','raw_model_p','cal_p','cal_source','best_p','model_source','model_gate')}))
print(cnt)

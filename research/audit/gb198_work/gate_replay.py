import json, sys, collections, glob
sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe import mandatory_model_gate as g
from research.live_snipe.mandatory_model_gate import _ts
ROOT='/workspace/master-betting'
rows=[json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()]
fills=[r for r in rows if r.get('event')=='combo_fill' and (r.get('ts_pt') or '')[:10] in ('2026-12-27','2026-12-28','2026-12-29')]
by_ticker={}
for r in fills:
    if r.get('legs'): by_ticker.setdefault(r.get('ticker'), r['legs'])
out=[]
tot=collections.Counter(); reasons=collections.Counter()
for r in fills:
    legs=r.get('legs') or by_ticker.get(r.get('ticker')) or []
    if not legs: continue
    t=r.get('ticket') or ''
    floor=0.8 if ('LIVE80' in t or 'ALT80' in t) else 0.75 if 'LOCKS75' in t else 0.85 if 'EVE_85' in t else 0.9
    # historical replay: feeds as of now are not the feeds at placement; evaluate model checks at placement time,
    # and do not fail on feed staleness for the replay (report separately).
    res=g.gate_legs(legs, floor=floor, ticket=t, path='replay', now=_ts(r['ts_pt']), log=False)
    kept=len(res['kept'])
    model_only=0
    for l in legs:
        pass
    rc=collections.Counter()
    for x in res['rejected']:
        for rr in x['reasons']:
            rc[rr.split(' (')[0].split(' 0.')[0][:40]]+=1
    reasons.update(rc)
    out.append(dict(ticket=t, ts=r['ts_pt'], legs=len(legs), kept=kept, floor=floor))
    tot['legs']+=len(legs); tot['kept']+=kept
json.dump(out, open(ROOT+'/research/audit/gb198_work/gate_replay.json','w'), indent=1)
print('replay legs', tot['legs'], 'would pass new gate', tot['kept'], 'tickets', len(out), 'tickets with >=2 passing legs', sum(o['kept']>=2 for o in out))
print(reasons.most_common(15))
for o in out:
    if o['kept']: print(o)

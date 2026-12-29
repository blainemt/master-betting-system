#!/usr/bin/env python3
"""Exp 224 V-293c self-test (scratch only): synthetic ticket from Dec 9 pool legs; exp223 freeze then arm C freeze. Checks status frozen, C twin game-disjoint, same stratum, highest ask among the candidates (independent recomputation), no duplicates, deterministic, idempotent."""
import os, sys, json, shutil
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
SCR = '/tmp/exp224_v293c_selftest'; shutil.rmtree(SCR, ignore_errors=True); os.makedirs(SCR)
import pandas as pd, exp223_twins as T, exp224_v293c as V
pool = pd.read_json(os.path.join(H, 'pools', 'pool_2026-12-09.jsonl'), lines=True); cb = pool[(pool.ask >= 0.80) & (pool.ask < 0.95)]
games = list(dict.fromkeys(cb.game_id.astype(str)))[:3]; legs = []
for g in games:
    for r in cb[cb.game_id.astype(str) == g].head(4).itertuples(): legs.append(dict(ticker=r.ticker, side=r.side, legdate=T.L.tkdate(r.ticker), game=T.M.gk(r.ticker)))
tk = dict(order_id='SELFTEST-C1', ticket_id='STC1', ts='2026-12-09T02:15:00-08:00', legs=legs); T.real_tickets_live = lambda: [tk]
def run(tag):
    T.H = SCR; T.FROZEN = os.path.join(SCR, f'e223_{tag}.jsonl'); V.H = SCR; V.E223 = T.FROZEN; V.FROZEN = os.path.join(SCR, f'c_{tag}.jsonl')
    T.freeze('2026-12-09'); V.freeze('2026-12-09'); return [json.loads(l) for l in open(V.FROZEN)], [json.loads(l) for l in open(T.FROZEN)]
(c1, e1), (c2, e2) = run('a'), run('b'); x = c1[0]; e = e1[0]; res = dict(status=x['status'], n_c=len(c1), deterministic=x['C'] == c2[0]['C'])
now, cutoff, rows, psha = V.pool_state('2026-12-09'); picked = {(l['ticker'], l['side']) for l in legs}; Cc = T.cand_index(rows, picked, cutoff); gr = {l['game'] for l in legs}; bad = dict(game=0, stratum=0, not_max=0, dup=0)
used = set()
for pos, j in enumerate(e['swappable_idx']):
    c = x['C'][pos]
    if c is None: continue
    st = e['real_legs'][j]['stratum']; cand = [q for q in Cc.get(st, []) if q[3] not in gr and (q[0], q[1]) != (e['real_legs'][j]['ticker'], e['real_legs'][j]['side']) and (q[0], q[1]) not in used]
    bad['game'] += c[3] in gr; bad['stratum'] += (c[0], c[1], c[2], c[3]) not in [tuple(q) for q in Cc.get(st, [])]; bad['not_max'] += c[2] < max(q[2] for q in cand); bad['dup'] += (c[0], c[1]) in used; used.add((c[0], c[1]))
res['violations'] = bad; res['n_twin_legs'] = sum(1 for c in x['C'] if c); T.H = SCR; V.freeze('2026-12-09'); res['idempotent'] = len([l for l in open(V.FROZEN)]) == 1
res['PASS'] = bool(res['status'] == 'frozen' and res['deterministic'] and all(v == 0 for v in bad.values()) and res['n_twin_legs'] > 0 and res['idempotent'])
json.dump(res, open(os.path.join(SCR, 'result.json'), 'w'), indent=1); print(json.dumps(res, indent=1))

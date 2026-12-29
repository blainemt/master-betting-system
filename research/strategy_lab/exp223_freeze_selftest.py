#!/usr/bin/env python3
"""Exp 223 freeze self-test: synthetic real ticket built from Dec 9 pool legs; frozen file and logs go to a scratch dir only. Checks game-disjointness, tip filter, within-twin uniqueness,
arm B game count, determinism (two runs identical twins) and idempotency. No live file is written."""
import os, sys, json, importlib.util, datetime, collections
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
SCR = '/tmp/exp223_selftest'; os.makedirs(SCR, exist_ok=True)
import exp223_twins as T
import pandas as pd
def run(tag):
    T.H = SCR; T.FROZEN = os.path.join(SCR, f'frozen_{tag}.jsonl')
    if os.path.exists(T.FROZEN): os.remove(T.FROZEN)
    lf = os.path.join(SCR, 'exp223_twins_freeze_log.jsonl')
    return T
pool = pd.read_json(os.path.join(H, 'pools', 'pool_2026-12-09.jsonl'), lines=True)
cb = pool[(pool.ask >= 0.80) & (pool.ask < 0.95)]
games = list(dict.fromkeys(cb.game_id.astype(str)))[:3]
legs = []
for g in games:
    x = cb[cb.game_id.astype(str) == g].head(4)
    for r in x.itertuples(): legs.append(dict(ticker=r.ticker, side=r.side, legdate=T.L.tkdate(r.ticker), game=T.M.gk(r.ticker)))
tk = dict(order_id='SELFTEST-1', ticket_id='ST1', ts='2026-12-09T02:15:00-08:00', legs=legs)
T.real_tickets_live = lambda: [tk]
out = {}
for tag in ('a', 'b'):
    run(tag); T.freeze('2026-12-09'); out[tag] = [json.loads(l) for l in open(T.FROZEN)]
e = out['a'][0]; e2 = out['b'][0]
strip = lambda d: {k: v for k, v in d.items() if k not in ('frozen_at', 'entry_sha256')}
res = dict(n_real_legs=len(legs), n_entries=len(out['a']), status=e['status'], n_swappable=len(e['swappable_idx']), deterministic=(strip(e) == strip(e2)))
real_games = {l['game'] for l in e['real_legs']}
bad_game = bad_dup = 0; Agames = []; Bgames = []; Bmax = 0
G = len({e['real_legs'][j]['game'] for j in e['swappable_idx']})
for arm in ('A', 'B'):
    for tw in e[arm]:
        refs = [c for c in tw if c]; keys = [(c[0], c[1]) for c in refs]
        bad_dup += len(keys) - len(set(keys)); bad_game += sum(1 for c in refs if c[3] in real_games)
        (Agames if arm == 'A' else Bgames).append(len({c[3] for c in refs}))
res.update(twin_legs_in_real_games=bad_game, within_twin_duplicates=bad_dup, G_real_swappable_games=G, mean_distinct_games_A=round(sum(Agames) / len(Agames), 2), mean_distinct_games_B=round(sum(Bgames) / len(Bgames), 2), max_distinct_games_B=max(Bgames),
           matched_share_A=round(sum(1 for tw in e['A'] for c in tw if c) / (len(e['A']) * max(len(e['swappable_idx']), 1)), 3), matched_share_B=round(sum(1 for tw in e['B'] for c in tw if c) / (len(e['B']) * max(len(e['swappable_idx']), 1)), 3))
# tip filter: every twin leg's tip is later than frozen_at + 10 min (pool rows)
cut = datetime.datetime.fromisoformat(e['frozen_at']) + datetime.timedelta(minutes=10)
tips = {(r.ticker, r.side): pd.to_datetime(r.tip, utc=True) for r in pool.itertuples()}
res['twin_legs_tip_before_cutoff'] = sum(1 for arm in ('A', 'B') for tw in e[arm] for c in tw if c and tips[(c[0], c[1])].to_pydatetime() <= cut)
# idempotency
T.freeze('2026-12-09'); res['rows_after_second_freeze'] = sum(1 for _ in open(T.FROZEN)); res['idempotent'] = res['rows_after_second_freeze'] == 1
res['PASS'] = bool(res['deterministic'] and res['idempotent'] and bad_game == 0 and bad_dup == 0 and res['twin_legs_tip_before_cutoff'] == 0 and res['max_distinct_games_B'] <= max(G, 1) and res['status'] == 'frozen')
json.dump(res, open(os.path.join(SCR, 'exp223_freeze_selftest_result.json'), 'w'), indent=1); print(json.dumps(res, indent=1))

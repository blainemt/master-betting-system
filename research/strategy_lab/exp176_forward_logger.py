"""Exp 176 / IDEA-223 forward logger. READ-ONLY on data/real_kalshi_combos.jsonl. Not a daemon: run once per cycle (python3 exp176_forward_logger.py).
Appends one JSON line per new or changed ladder fill with PT date >= 2026-12-04 to exp176_forward_log.jsonl (idempotent). Nothing else is written."""
import json, os, re, datetime
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; LOG = f'{SD}/exp176_forward_log.jsonl'; START = '2026-12-04'
def game_of(t): return t.split('-')[1]
def sport(t): return 'NHL' if t.startswith('KXNHL') else 'CBB' if t.startswith('KXNCAAMB') else 'NBA' if t.startswith('KXNBA') else 'OTHER'
tk = lambda r: r.get('ticker') or r.get('market_ticker')
cur = {}
for l in open(f'{R}/data/real_kalshi_combos.jsonl'):
    r = json.loads(l)
    if r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] >= START: cur[tk(r)] = r   # latest row per ticket wins
prev = {}
if os.path.exists(LOG):
    for l in open(LOG):
        d = json.loads(l); prev[d['ticket']] = d   # latest line per ticket
new = []
for k, r in cur.items():
    m, P = r.get('filled_allin_mult'), r.get('posted_mult')
    if not m or not P: continue
    ts = [x['ticker'] for x in r['legs'] if x.get('ticker')]; n = len(ts)
    rec = dict(ticket=k, tag=r.get('tag'), night=str(r.get('ts_pt') or r.get('placed_at'))[:10], ts_pt=r.get('ts_pt') or r.get('placed_at'), n_legs=n, nhl_share=round(sum(sport(t) == 'NHL' for t in ts) / n, 4),
               cbb_share=round(sum(sport(t) == 'CBB' for t in ts) / n, 4), n_games=len({game_of(t) for t in ts}), games=sorted({game_of(t) for t in ts}), posted_mult=float(P), filled_allin_mult=float(m),
               R=round(float(m) / float(P), 5), stake_allin=r.get('stake_allin'), target_multiple=r.get('target_multiple'), label=r.get('label'))
    key = {x: rec[x] for x in ('night', 'n_legs', 'posted_mult', 'filled_allin_mult', 'stake_allin', 'label', 'nhl_share', 'n_games')}
    if k not in prev or {x: prev[k].get(x) for x in key} != key: new.append(rec | dict(logged_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds')))
if new:
    with open(LOG, 'a') as f:
        for rec in sorted(new, key=lambda x: x['ts_pt']): f.write(json.dumps(rec) + '\n')
print(f'receipts on/after {START}: {len(cur)}; fills logged this run: {len(new)}; log lines total: {sum(1 for _ in open(LOG)) if os.path.exists(LOG) else 0}')

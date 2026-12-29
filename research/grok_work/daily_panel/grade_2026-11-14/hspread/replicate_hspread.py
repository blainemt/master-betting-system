"""(Copy for Nov 14 H_SPREAD capture; SRC changed only) Replicate the Nov 13 rule-pool Kalshi-settled grading on earlier one-off captures (Nov 10, Nov 12).
Usage: python3 replicate.py <live_snipe subdir> ; writes settle_<dir>.json and rep_<dir>.json. Read-only Kalshi API."""
import json, sys, os, time, urllib.request, collections
sys.argv += [] ; D = sys.argv[1]
SRC = '/workspace/master-betting/research/grok_work/daily_panel/hspread_capture_2026-11-14'
API = 'https://api.elections.kalshi.com/trade-api/v2'
scored = json.load(open(f'{SRC}/scored.json'))
scored = scored if isinstance(scored, list) else [x for v in scored.values() if isinstance(v, list) for x in v]
MRraw = json.load(open(f'{SRC}/markets_raw.json'))
MRraw = MRraw if isinstance(MRraw, list) else [x for v in MRraw.values() if isinstance(v, list) for x in v]
MR = {m['ticker']: m for m in MRraw if isinstance(m, dict) and 'ticker' in m}
cache = f'settle_{D}.json'
if os.path.exists(cache): RES = json.load(open(cache))
else:
    RES = {}
    for ev in sorted({r['event'] for r in scored if 'event' in r}):
        for i in range(5):
            try:
                with urllib.request.urlopen(f'{API}/markets?event_ticker={ev}&limit=1000', timeout=30) as r: j = json.load(r); break
            except Exception: time.sleep(2 * (i + 1))
        for m in j.get('markets', []): RES[m['ticker']] = m.get('result')
        time.sleep(0.12)
    json.dump(RES, open(cache, 'w'))
sys.path.insert(0, '../../../ticket_forensics_2026-11-14')
from analyze_lib import summ
U = []
for r in scored:
    if r.get('p') is None or r.get('status') != 'active': continue
    m = MR.get(r['ticker'])
    if not m: continue
    yb = float(m.get('yes_bid_dollars') or 0); ya = float(m.get('yes_ask_dollars') or 0); raw = r.get('raw_p', r['p'])
    for side in ('yes', 'no'):
        if side == 'yes': p, ask, bid = r['p'], ya, yb
        else: p = min(1 - raw, 1 - r['p']); ask = 1 - yb if yb > 0 else 0; bid = 1 - ya if ya > 0 else 0
        if not (0.6 <= ask <= 0.97) or p < 0.6 or ask - bid > 0.06: continue
        res = RES.get(r['ticker'])
        if res not in ('yes', 'no'): continue
        U.append(dict(game=r['game'], kind=r['kind'], market=r['market'], side=side, p=p, ask=ask, mid=(ask + bid) / 2, gap=p - ask,
                      hit=int(res == side), hard=bool(set(r.get('rej', [])) & {'injury', 'minutes', 'push', 'inactive', 'stale_game_line', 'stale_team_total'})))
rule = [u for u in U if u['p'] >= .75 and u['ask'] >= .75 and u['gap'] < .08 and not (u['kind'] == 'GAME' and u['gap'] > .05)
        and u['market'] not in ('ML', 'player_points_rebounds_assists') and not u['hard']]
out = dict(rule=summ(rule), by_side={s: summ([u for u in rule if u['side'] == s]) for s in ('yes', 'no')},
           by_kind={k: summ([u for u in rule if u['kind'] == k]) for k in ('GAME', 'PROP')},
           spread=summ([u for u in rule if u['market'] == 'SPREAD']),
           gap8_dropped=summ([u for u in U if u['p'] >= .75 and u['ask'] >= .75 and u['gap'] >= .08 and not u['hard']]))
json.dump(dict(out, rows=rule), open(f'rep_{D}.json', 'w'))
for k, v in out.items(): print(D, k, json.dumps(v))

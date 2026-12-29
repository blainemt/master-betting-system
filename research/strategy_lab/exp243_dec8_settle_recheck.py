#!/usr/bin/env python3
"""Exp 243 cycle helper: Dec 8 placed legs' settlement status by Kalshi public GET /markets/<ticker> (read-only, unauthenticated, 3 tries, 20s timeout).
Leg sources: data/real_bets/dec08_*.json and research/live_snipe/dec08*/placed_*.json. Writes exp243_dec8_settle_recheck.json only."""
import os, json, glob, time, urllib.request, collections, datetime
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..', '..'))
files = sorted(glob.glob(os.path.join(R, 'data/real_bets/dec08_*.json')) + glob.glob(os.path.join(R, 'research/live_snipe/dec08*/placed_*.json')))
tk = set()
for f in files:
    try: d = json.load(open(f))
    except Exception: continue
    for l in (d.get('legs') or []) if isinstance(d, dict) else []:
        if isinstance(l, dict) and l.get('ticker'): tk.add(l['ticker'])
def get(t):
    err = None
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}', headers={'Accept': 'application/json'}), timeout=20) as r:
                m = json.load(r)['market']; return dict(status=m.get('status'), result=m.get('result'), tries=i + 1)
        except Exception as e: err = str(e)[:120]; time.sleep(1 + i)
    return dict(error=err, tries=3)
out = {t: get(t) for t in sorted(tk)}
c = collections.Counter((v.get('status'), v.get('result')) if 'error' not in v else ('ERROR', v['error'][:40]) for v in out.values())
summ = dict(run_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), n_files=len(files), n_unique_legs=len(tk), status_result_counts={f'{a}|{b}': n for (a, b), n in c.items()},
            n_retried=sum(1 for v in out.values() if v.get('tries', 1) > 1), not_final=[t for t, v in out.items() if v.get('status') not in ('finalized', 'settled')])
json.dump(dict(summary=summ, markets=out), open(os.path.join(H, 'exp243_dec8_settle_recheck.json'), 'w'), indent=1); print(json.dumps(summ, indent=1))

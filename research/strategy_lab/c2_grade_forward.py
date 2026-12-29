#!/usr/bin/env python3
"""Strategy Lab cycle 2 (Nov 28 2026 ~8:20 PM PT): grade a c1_forward_paper_<date>.json log. PAPER ONLY.
Leg outcomes: PUBLIC unauthenticated Kalshi GET /trade-api/v2/markets/{ticker} (no keys, no orders). A leg counts only if
market result is 'yes'/'no'; anything else = pending (never guessed). Parlay: LOSS as soon as any graded leg misses; WIN only if
all legs graded and hit; else PENDING. P&L per $1 stake: win -> 1/cost - 1 (cost = haircut price + fee, as preregistered); loss -> -1.
Output: research/strategy_lab/c2_forward_grades_<date>.json (re-runnable; overwrites the grades file, never the forward log).
"""
import json, os, sys, time, urllib.request, datetime, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATE = sys.argv[1] if len(sys.argv) > 1 else '2026-11-28'
LOG = os.path.join(ROOT, f'research/strategy_lab/c1_forward_paper_{DATE}.json')
OUT = os.path.join(ROOT, f'research/strategy_lab/c2_forward_grades_{DATE}.json')

def get(t):
    url = f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}'
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=15) as r:
                m = json.load(r)['market']
            return dict(result=m.get('result'), status=m.get('status'))
        except Exception as e:
            err = str(e); time.sleep(1 + i)
    return dict(result=None, status='fetch_error:' + err)

def main():
    d = json.load(open(LOG))
    legs = {(l['ticker'], l['side']) for v in d['arms'].values() for ps in v.values() for p in ps for l in p['legs']}
    mk = {}
    for t in sorted({t for t, _ in legs}): mk[t] = get(t); time.sleep(0.08)
    def lh(l):
        r = mk[l['ticker']]['result']
        return int(r == l['side']) if r in ('yes', 'no') else None
    out = dict(paper_only=True, date=DATE, graded_at_pt=datetime.datetime.now().astimezone().isoformat(), n_legs=len(legs),
               leg_status=dict(collections.Counter(f"{v['status']}|{v['result'] or '-'}" for v in mk.values())),
               legs_graded=sum(lh(dict(ticker=t, side=s)) is not None for t, s in legs),
               legs_hit=sum(lh(dict(ticker=t, side=s)) == 1 for t, s in legs), arms={})
    for arm, v in d['arms'].items():
        for kk, ps in v.items():
            rows = []
            for p in ps:
                h = [lh(l) for l in p['legs']]
                st = 'loss' if 0 in h else 'win' if all(x == 1 for x in h) else 'pending'
                pnl = (1 / p['cost'] - 1) if st == 'win' else -1.0 if st == 'loss' else None
                rows.append(dict(status=st, legs_hit=sum(x == 1 for x in h), legs_graded=sum(x is not None for x in h), cost=p['cost'], pnl=pnl))
            done = [r for r in rows if r['status'] != 'pending']
            out['arms'][f'{arm}|{kk}'] = dict(n=len(rows), settled=len(done), wins=sum(r['status'] == 'win' for r in done),
                                              pending=len(rows) - len(done), pnl_settled=round(sum(r['pnl'] for r in done), 4),
                                              roi_settled=round(sum(r['pnl'] for r in done) / len(done), 4) if done else None,
                                              mean_cost=round(sum(r['cost'] for r in rows) / len(rows), 4), parlays=rows)
    out['legs'] = {f'{t}|{s}': dict(mk[t], hit=lh(dict(ticker=t, side=s))) for t, s in sorted(legs)}
    json.dump(out, open(OUT, 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ('legs',)} | {'arms': {k: {x: y for x, y in v.items() if x != 'parlays'} for k, v in out['arms'].items()}}, indent=1))

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Strategy Lab forward PAPER log (cycle 1). PAPER ONLY: no orders, no Kalshi calls; reads the paper trial's frozen candidates file.
PREREGISTERED SPEC (written 2026-11-28 ~4:05 PM PT, run 4:07 PM PT; only games starting after the run are included):
  Input: data/paper_trial_2026-11-06_to_2026-12-05/days/<date>/candidates.json.gz (asks frozen ~11:00 AM PT; candidates_included).
  Only events with start_pt later than the registration/run time are eligible (games already started are dropped).
  Arm MKT-FAV (v1 next-step #1, market-only): sides with ask in [0.70, 0.90]; one leg per game; sort by ask desc (ticker tiebreak);
    greedy disjoint k-leg parlays, k in {3, 5}, at most 10 per k.
  Arm ANCHOR-EDGE (comparison, EXP3 formula): anchored p = 0.13*model+0.87*ask (NBA), 0.35*model+0.65*ask (NHL), ask otherwise,
    model >= .95 treated as missing; eligible if anchored p >= 0.70 and ask <= 0.90; sort by (anchored p - ask) desc; same structure.
  Price per $1 payout: c = prod(ask) / 0.9365 (EXP1 empirical median fill ratio for <=10-leg RFQs), capped .999; cost = c + 0.07*c*(1-c).
  Stake: flat $1 paper per parlay. Grade later from Kalshi settlement (win = all legs hit; any void/scalar leg -> report separately).
"""
import json, gzip, os, sys, math, datetime, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATE = sys.argv[1] if len(sys.argv) > 1 else '2026-11-28'
NOW = datetime.datetime.now().astimezone()
OUT = os.path.join(ROOT, f'research/strategy_lab/c1_forward_paper_{DATE}.json')
FILL = 0.9365

def anchored(c):
    p, a, s = c.get('model_p'), c['ask'], c.get('league')
    if p is None or p >= 0.95: return a
    return 0.13 * p + 0.87 * a if s == 'nba' else 0.35 * p + 0.65 * a if s == 'nhl' else a

def build(L, k, key):
    L = sorted(L, key=lambda c: (-key(c), c['ticker'])); used = set(); out = []
    while len(out) < 10:
        cur, games = [], set()
        for i, c in enumerate(L):
            if i in used or c['game'] in games: continue
            cur.append(i); games.add(c['game'])
            if len(cur) == k: break
        if len(cur) < k: break
        used.update(cur); legs = [L[i] for i in cur]
        cc = min(math.prod(x['ask'] for x in legs) / FILL, 0.999)
        out.append(dict(k=k, legs=[dict(ticker=x['ticker'], side=x['side'], ask=x['ask'], model_p=x.get('model_p'), anchored_p=round(anchored(x), 4),
                                        game=x['game'], league=x.get('league'), start_pt=x.get('start_pt')) for x in legs],
                        prod_ask=round(math.prod(x['ask'] for x in legs), 6), price=round(cc, 6), cost=round(cc + 0.07 * cc * (1 - cc), 6),
                        p_mkt=round(math.prod(x['ask'] for x in legs), 6), p_anchored=round(math.prod(anchored(x) for x in legs), 6), stake=1.0))
    return out

def main():
    d = json.load(gzip.open(os.path.join(ROOT, f'data/paper_trial_2026-11-06_to_2026-12-05/days/{DATE}/candidates.json.gz')))
    C = d['candidates_included']
    elig = [c for c in C if c.get('start_pt') and datetime.datetime.fromisoformat(c['start_pt']) > NOW and c.get('ask')]
    mkt = [c for c in elig if 0.70 <= c['ask'] <= 0.90]
    anc = [c for c in elig if anchored(c) >= 0.70 and c['ask'] <= 0.90]
    res = dict(paper_only=True, date=DATE, run_at_pt=NOW.isoformat(), frozen_at_pt=d.get('frozen_at_pt'), n_candidates=len(C),
               n_unstarted_at_run=len(elig), unstarted_games=sorted({c['game'] for c in elig}),
               n_mkt_eligible=len(mkt), n_anchor_eligible=len(anc), spec=__doc__,
               arms={'MKT-FAV': {f'k{k}': build(mkt, k, lambda c: c['ask']) for k in (3, 5)},
                     'ANCHOR-EDGE': {f'k{k}': build(anc, k, lambda c: anchored(c) - c['ask']) for k in (3, 5)}})
    if os.path.exists(OUT): sys.exit(f'{OUT} exists; not overwriting a forward log')
    json.dump(res, open(OUT, 'w'), indent=1)
    print({k: v for k, v in res.items() if k not in ('arms', 'spec')})
    for arm, v in res['arms'].items():
        for kk, ps in v.items(): print(arm, kk, len(ps), 'parlays; mean price', round(sum(p['price'] for p in ps) / len(ps), 4) if ps else None)

if __name__ == '__main__':
    main()

"""PREREG_ALT_DIST §5: 2025 wk12-13 alt_spreads at T-60m: our engine vs median-book no-vig, descriptive."""
import json
from collections import defaultdict
from statistics import median
import numpy as np
from . import alt_dist as A
from .alt_measure import book_ladders, dec
from edge_lab.stats import clustered

def run():
    H = json.load(open(A.ROOT / 'data/raw/nfl_factors/odds_alt/historical_2025_w12_13.json'))
    g = A.games().copy()
    import pandas as pd
    full = pd.read_csv(A.CSV, low_memory=False).set_index('game_id')
    per_game = []; bets = []; strikes = 0
    for h in H:
        ev = h['data']; r = full.loc[h['game_id']]; s = float(r.spread_line); m = float(r.result); asof = r.gameday
        L = book_ladders(ev); lad = defaultdict(list)
        for d in L.values():
            for x, p in d['SPREAD'].items(): lad[x].append(p)
        llb, llo = [], []
        for x, ps in lad.items():
            pb = float(np.clip(median(ps), 1e-4, 1 - 1e-4)); po = float(np.clip(A.gt('SPREAD', s, x, asof), 1e-4, 1 - 1e-4)); y = float(m > x)
            llb.append(-(y * np.log(pb) + (1 - y) * np.log(1 - pb))); llo.append(-(y * np.log(po) + (1 - y) * np.log(1 - po)))
        strikes += len(lad)
        if lad: per_game.append(dict(game=h['game_id'], n=len(lad), ll_book=float(np.mean(llb)), ll_ours=float(np.mean(llo))))
        prices = defaultdict(list)
        for b in ev.get('bookmakers', []):
            for mk in b['markets']:
                for o in mk['outcomes']:
                    if float(o['point']).is_integer(): continue
                    sel = 'home' if o['name'] == ev['home_team'] else 'away'
                    prices[(sel, o['point'])].append(o['price'])
        for (sel, pt), px in prices.items():
            be = median(1 / dec(p) for p in px)
            if not .05 <= be <= .95: continue
            p = A.prob('SPREAD', sel, pt, s, asof)
            if p - be >= .05:
                win = (m + pt > 0) if sel == 'home' else (-m + pt > 0)
                bets.append(dict(game=h['game_id'], sel=sel, line=pt, be=be, p=p, profit=(1 / be - 1) if win else -1.0))
    d = np.array([g_['ll_book'] - g_['ll_ours'] for g_ in per_game])
    out = dict(games=len(per_game), strikes=strikes, mean_ll_book=float(np.mean([x['ll_book'] for x in per_game])), mean_ll_ours=float(np.mean([x['ll_ours'] for x in per_game])),
               ours_better_games=int((d > 0).sum()), ll_gain_ours_minus_book=clustered(list(d), [x['game'] for x in per_game], reps=2000) if len(d) >= 30 else dict(mean=float(d.mean()), note='<30 games: no p-value (prereg: descriptive)'),
               bets=len(bets), bet_games=len({b['game'] for b in bets}), bet_roi=float(np.mean([b['profit'] for b in bets])) if bets else None, bet_list=bets)
    return out

if __name__ == '__main__':
    o = run(); json.dump(o, open(A.ROOT / 'research/nfl_factors/alt_hist.json', 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in o.items() if k != 'bet_list'}, indent=1, default=str)); print(o['bet_list'][:10])

#!/usr/bin/env python3
"""Strategy Lab Exp 5 (cycle 2, Nov 28 2026 ~8:30 PM PT): same-game correlation vs maker pricing (backlog B-MKT-02; related SCH-P04/P11).
PAPER ONLY. Read-only: paper-trial frozen leg grades + c1_rfq_quotes.json (172 linked RFQs). No Kalshi calls.

Question: Kalshi combo makers quote roughly the product of leg asks (EXP1 median fill ratio 0.9365 for <=10 legs). If same-game legs
are positively correlated (e.g. two unders in the same game), the true joint hit rate exceeds the product, so a same-game 2-leg combo
bought near product-of-asks would be +EV. Two parts:

PART A (truth, bettable test). Rows = paper-trial graded sides with frozen ask in [0.55, 0.95] (at most one side per ticker: the higher ask).
  Pairs = every unordered pair of such sides in the SAME game (same night), excluding the same ticker. Relation classes:
    SAMEPS = same player, same stat family (nested ladder rungs; mechanical, reported only, never 'selected'),
    SAMEP = same player, different stat; TEAM = teammates; OPP = opponents; GAME = involves a game-level leg (spread/total).
  Direction classes by side: NN, YY, YN. Category = sport x relation x direction.
  Control: cross-game pairs (each side paired with one random side from a different game the same night, same sport) -> CG baseline.
  Lift = mean(y1*y2) / mean(a1*a2). Correlation effect = SG lift / CG lift of the same sport x direction.
  Bet = buy the 2-leg combo at c = a1*a2 / R, fee 0.07*c*(1-c); R (maker fill ratio) = 0.9365 primary, 1.00 and 0.961 sensitivity
  (0.961 = median of the only 7 same-game <=4-leg RFQs on record).
  Chronological split identical to Exp 4: TRAIN nights Nov 6-22, TEST Nov 23-27. A category is SELECTED if TRAIN ROI > 0 at R=0.9365 with
  >= 300 train pairs and relation != SAMEPS. Selected categories pooled -> TEST ROI, night-cluster bootstrap (4000 reps, seed 20261128).
  Each pair weighted equally (flat $1 per pair); night is the resampling unit (pairs inside a night share outcomes).
PART B (maker). For each linked RFQ with a ratio (quoted multiplier / (1/prod asks)), corr index = sum over same-game leg pairs of
  log(TRAIN lift of that pair's category / CG lift) where the category exists in Part A, else 0 (coverage reported).
  OLS: ln(ratio) = b0 + b1*legs + b2*ln(posted) + b3*corr_index. If makers fully price correlation, b3 ~ -1; if they ignore it, b3 ~ 0.
"""
import json, gzip, glob, os, math, random, collections, itertools
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp5_results.json')
SEED = 20261128; random.seed(SEED); rng = np.random.default_rng(SEED)
TRAIN_END = '2026-11-22'
RS = {'R0.9365': 0.9365, 'R1.00': 1.0, 'R0.961': 0.961}

def fee(c): return 0.07 * c * (1 - c)

def parse(ticker):
    p = ticker.split('-'); series = p[0]
    game = p[1][7:] if len(p) > 1 and len(p[1]) > 7 else (p[1] if len(p) > 1 else ticker)
    stat = series
    player = team = None
    if len(p) >= 4 and any(x in series for x in ('PTS', 'REB', 'AST', '3PT', 'PRA', 'REC', 'YDS', 'TD', 'GOAL', 'SOG')) and 'TEAMTOTAL' not in series:
        seg = p[2]
        for t in sorted({game[:i] for i in (2, 3, 4)} | {game[-i:] for i in (2, 3, 4)}, key=len, reverse=True):
            if seg.startswith(t): team = t; break
        player = seg
    fam = stat.replace('KXNBA', '').replace('KXNHL', '').replace('KXNFL', '')
    return game, player, team, fam

def relation(A, B):
    if A['player'] is None or B['player'] is None: return 'GAME'
    if A['player'] == B['player']: return 'SAMEPS' if A['fam'] == B['fam'] else 'SAMEP'
    if A['team'] and A['team'] == B['team']: return 'TEAM'
    return 'OPP'

def direction(sa, sb): return 'NN' if sa == sb == 'no' else 'YY' if sa == sb == 'yes' else 'YN'

def load():
    rows = []
    for dd in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*'))):
        fs = sorted(glob.glob(dd + '/leg_grades_*.json.gz'))
        if not fs: continue
        night = os.path.basename(dd); best = {}
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win', 'loss'): continue
            a = l.get('ask')
            if a is None or not (0.55 <= a <= 0.95): continue
            if l['ticker'] in best and best[l['ticker']]['a'] >= a: continue
            g, pl, tm, fam = parse(l['ticker'])
            best[l['ticker']] = dict(night=night, ticker=l['ticker'], side=l.get('side'), sport=l.get('league'), game=night + '|' + g,
                                     player=pl, team=tm, fam=fam, a=float(a), y=int(l['grade'] == 'win'))
        rows += best.values()
    return rows

def boot(recs, reps=4000):
    """recs: list of (night, pnl). night-cluster bootstrap of pooled ROI."""
    g = collections.defaultdict(list)
    for n, x in recs: g[n].append(x)
    S = np.array([sum(v) for v in g.values()]); N = np.array([len(v) for v in g.values()]); k = len(S)
    idx = rng.integers(0, k, size=(reps, k)); v = np.sort(S[idx].sum(1) / N[idx].sum(1))
    return [round(float(v[int(.025 * reps)]), 4), round(float(v[int(.975 * reps) - 1]), 4)]

def pnl(a1, a2, y, R):
    c = min(a1 * a2 / R, 0.999); return y / (c + fee(c)) - 1.0

def main():
    rows = load()
    nights = sorted({r['night'] for r in rows}); train = [n for n in nights if n <= TRAIN_END]; test = [n for n in nights if n > TRAIN_END]
    res = dict(paper_only=True, n_sides=len(rows), nights=nights, train=train, test=test, by_sport=dict(collections.Counter(r['sport'] for r in rows)))
    byg = collections.defaultdict(list)
    for r in rows: byg[r['game']].append(r)
    # same-game pairs, aggregated per (night, category): sums for lift and pnl
    agg = collections.defaultdict(lambda: collections.defaultdict(lambda: np.zeros(3 + len(RS))))  # cat -> night -> [n, sum y, sum a1a2, pnl per R]
    for gk, L in byg.items():
        for A, B in itertools.combinations(L, 2):
            if A['ticker'] == B['ticker']: continue
            cat = (A['sport'], relation(A, B), direction(A['side'], B['side']))
            y = A['y'] * B['y']; v = agg[cat][A['night']]
            v[0] += 1; v[1] += y; v[2] += A['a'] * B['a']
            for i, R in enumerate(RS.values()): v[3 + i] += pnl(A['a'], B['a'], y, R)
    # cross-game control
    cg = collections.defaultdict(lambda: collections.defaultdict(lambda: np.zeros(3 + len(RS))))
    byns = collections.defaultdict(list)
    for r in rows: byns[(r['night'], r['sport'])].append(r)
    for (n, sp), L in byns.items():
        if len({r['game'] for r in L}) < 2: continue
        for A in L:
            for _ in range(5):
                B = L[random.randrange(len(L))]
                if B['game'] != A['game']: break
            else: continue
            if B['game'] == A['game']: continue
            cat = (sp, 'CG', direction(A['side'], B['side'])); y = A['y'] * B['y']; v = cg[cat][n]
            v[0] += 1; v[1] += y; v[2] += A['a'] * B['a']
            for i, R in enumerate(RS.values()): v[3 + i] += pnl(A['a'], B['a'], y, R)
    def summ(nd, ns):
        t = sum((nd[n] for n in ns if n in nd), np.zeros(3 + len(RS)))
        if t[0] == 0: return None
        return dict(n=int(t[0]), joint=round(t[1] / t[0], 4), prod_ask=round(t[2] / t[0], 4), lift=round(t[1] / t[2], 4),
                    **{f'roi_{k}': round(t[3 + i] / t[0], 4) for i, k in enumerate(RS)})
    cats = {}
    for D in (agg, cg):
        for cat, nd in D.items():
            cats['|'.join(cat)] = dict(train=summ(nd, train), test=summ(nd, test), all=summ(nd, nights))
    res['categories'] = dict(sorted(cats.items()))
    # correlation effect = SG lift / CG lift (same sport x direction), train and test
    eff = {}
    for k, v in cats.items():
        sp, rel, dr = k.split('|')
        if rel == 'CG': continue
        c = cats.get(f'{sp}|CG|{dr}')
        if not c: continue
        eff[k] = {s: (round(v[s]['lift'] / c[s]['lift'], 4) if v[s] and c[s] else None) for s in ('train', 'test')}
    res['corr_effect_sg_over_cg'] = eff
    # selection on train, test pooled
    sel = [k for k, v in cats.items() if k.split('|')[1] not in ('SAMEPS', 'CG') and v['train'] and v['train']['n'] >= 300 and v['train']['roi_R0.9365'] > 0]
    res['selected_on_train'] = sel
    out = {}
    for i, R in enumerate(RS):
        for label, ks, D in (('selected', sel, agg), ('all_sg_ex_sameps', [k for k in cats if k.split('|')[1] not in ('SAMEPS', 'CG')], agg),
                             ('cross_game_control', [k for k in cats if k.split('|')[1] == 'CG'], cg)):
            for split, ns in (('train', train), ('test', test)):
                recs_n = collections.defaultdict(lambda: [0.0, 0])
                for k in ks:
                    nd = D[tuple(k.split('|'))]
                    for n in ns:
                        if n in nd: recs_n[n][0] += nd[n][3 + i]; recs_n[n][1] += nd[n][0]
                if not recs_n: out[f'{label}|{split}|{R}'] = None; continue
                S = np.array([v[0] for v in recs_n.values()]); N = np.array([v[1] for v in recs_n.values()])
                k_ = len(S); idx = rng.integers(0, k_, size=(4000, k_)); bv = np.sort(S[idx].sum(1) / N[idx].sum(1))
                out[f'{label}|{split}|{R}'] = dict(pairs=int(N.sum()), nights=k_, roi=round(float(S.sum() / N.sum()), 4),
                                                   ci=[round(float(bv[100]), 4), round(float(bv[3899]), 4)])
    res['pooled'] = out
    # PART B: maker pricing vs correlation index
    R_ = json.load(open(os.path.join(ROOT, 'research/strategy_lab/c1_rfq_quotes.json')))
    X, Y, cov = [], [], [0, 0]
    rec = []
    for r in R_:
        lg = r.get('legs') or {}
        if not r.get('ratio') or not lg.get('tickers') or not r.get('posted') or r['ratio'] > 1.2: continue
        legs = []
        for t, s in lg['tickers']:
            g, pl, tm, fam = parse(t)
            sp = 'nba' if t.startswith('KXNBA') else 'nhl' if t.startswith('KXNHL') else 'nfl' if t.startswith('KXNFL') else 'other'
            legs.append(dict(ticker=t, side=s, game=g, player=pl, team=tm, fam=fam, sport=sp))
        ci = 0.0
        for A, B in itertools.combinations(legs, 2):
            if A['game'] != B['game'] or A['ticker'] == B['ticker']: continue
            k = f"{A['sport']}|{relation(A, B)}|{direction(A['side'], B['side'])}"; cov[1] += 1
            e = eff.get(k, {}).get('train')
            if e: ci += math.log(e); cov[0] += 1
        X.append([1.0, lg['n_legs'], math.log(r['posted']), ci]); Y.append(math.log(r['ratio']))
        rec.append(dict(rfq=r['rfq'], date=r.get('date'), n_legs=lg['n_legs'], ratio=r['ratio'], corr_index=round(ci, 4)))
    X = np.array(X); Y = np.array(Y)
    b = np.linalg.lstsq(X, Y, rcond=None)[0]
    bs = []
    for _ in range(4000):
        i = rng.integers(0, len(Y), len(Y)); bs.append(np.linalg.lstsq(X[i], Y[i], rcond=None)[0])
    bs = np.sort(np.array(bs), 0)
    res['maker'] = dict(n_rfq=len(Y), sg_pairs=cov[1], sg_pairs_with_category=cov[0],
                        coef=dict(zip(['intercept', 'per_leg', 'ln_posted', 'corr_index'], [round(float(x), 4) for x in b])),
                        ci_rfq_bootstrap={k: [round(float(bs[100, j]), 4), round(float(bs[3899, j]), 4)] for j, k in enumerate(['intercept', 'per_leg', 'ln_posted', 'corr_index'])},
                        corr_index_mean=round(float(X[:, 3].mean()), 4), corr_index_sd=round(float(X[:, 3].std()), 4))
    res['maker_rows'] = rec
    # SUPPLEMENT (added after seeing pooled results; diagnostics, not selection): per-night and GAME-cluster CI for the selected
    # categories on TEST, and the same for NBA same-player same-direction pairs (post-hoc lead) at each R.
    sup = {}
    for label, keys in (('selected', sel), ('POSTHOC_nba_SAMEP_sameDir', ['nba|SAMEP|NN', 'nba|SAMEP|YY'])):
        ks = {tuple(k.split('|')) for k in keys}
        for split, ns in (('train', set(train)), ('test', set(test))):
            for R, Rv in RS.items():
                pg = collections.defaultdict(lambda: [0.0, 0]); pn = collections.defaultdict(lambda: [0.0, 0])
                for gk, L in byg.items():
                    if L[0]['night'] not in ns: continue
                    for A, B in itertools.combinations(L, 2):
                        if (A['sport'], relation(A, B), direction(A['side'], B['side'])) not in ks: continue
                        x = pnl(A['a'], B['a'], A['y'] * B['y'], Rv); pg[gk][0] += x; pg[gk][1] += 1; pn[A['night']][0] += x; pn[A['night']][1] += 1
                if not pg: continue
                S = np.array([v[0] for v in pg.values()]); N = np.array([v[1] for v in pg.values()]); k_ = len(S)
                idx = rng.integers(0, k_, size=(4000, k_)); bv = np.sort(S[idx].sum(1) / N[idx].sum(1))
                sup[f'{label}|{split}|{R}'] = dict(pairs=int(N.sum()), games=k_, roi=round(float(S.sum() / N.sum()), 4),
                                                   game_ci=[round(float(bv[100]), 4), round(float(bv[3899]), 4)],
                                                   night_ci=boot([(n, v[0] / v[1]) for n, v in pn.items() for _ in range(1)]) if False else None,
                                                   per_night={n: [v[1], round(v[0] / v[1], 4)] for n, v in sorted(pn.items())})
                Sn = np.array([v[0] for v in pn.values()]); Nn = np.array([v[1] for v in pn.values()]); kn = len(Sn)
                idx = rng.integers(0, kn, size=(4000, kn)); bn = np.sort(Sn[idx].sum(1) / Nn[idx].sum(1))
                sup[f'{label}|{split}|{R}']['night_ci'] = [round(float(bn[100]), 4), round(float(bn[3899]), 4)]
    res['supplement'] = sup
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ('categories', 'maker_rows', 'corr_effect_sg_over_cg', 'nights', 'train', 'test')}, indent=1))

if __name__ == '__main__':
    main()

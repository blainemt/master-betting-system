#!/usr/bin/env python3
"""Strategy Lab Exp 11 (IDEA-2026-11-29-32): under-side tilt, PAPER ONLY.
Universe = EXACT Exp 10 (exp10_scout21_props.py) universe: paper-trial leg_grades, market startswith 'PROP', tickers with both
YES and NO asks, YES graded win/loss; de-vig fy = yes_ask/(yes_ask+no_ask); favourite = side with de-vig >= .5 (YES if fy>=.5).
Direction mapping verified on the raw rows: PROP yes<->'More' (over), no<->'Less' (under). Game lines (NFL TOTAL, X+ ladder
yes=over/no=under) are reported separately and are NOT in the Exp 10 universe. NFL SPREAD has no over/under meaning: excluded.
Bands: on de-vig p of the favourite (primary). Also bands on the favourite's raw ask (as in Exp 10's raw table).
CIs: game-clustered bootstrap (2,000), night-clustered for key cells."""
import json, gzip, glob, os, collections
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
PT = os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days')
BANDS = [('.50-.70', .5, .7), ('.70-.80', .7, .8), ('.70-.85', .7, .85), ('.75+', .75, 1.01), ('.80+', .8, 1.01)]

def load(market_prefix=('PROP',)):
    rows, mapchk = [], collections.Counter()
    for f in sorted(glob.glob(os.path.join(PT, '2026-*/leg_grades*.json.gz'))):
        d = os.path.basename(os.path.dirname(f)); T = collections.defaultdict(dict)
        for l in json.load(gzip.open(f)):
            mapchk[(l['market'].split(':')[0], l['side'], l.get('direction'))] += 1
            if not str(l.get('market', '')).startswith(market_prefix): continue
            T[l['ticker']][l['side']] = l
        for t, s in T.items():
            if 'yes' not in s or 'no' not in s: continue
            y, n = s['yes'], s['no']
            if y.get('grade') not in ('win', 'loss') or not y.get('ask') or not n.get('ask'): continue
            fy = y['ask'] / (y['ask'] + n['ask']); hy = int(y['grade'] == 'win')
            base = dict(date=d, ticker=t, sport=y['league'], gk=d + t.split('-')[1], mtype=y.get('market_type'), market=y['market'],
                        overround=y['ask'] + n['ask'], yes_ask=y['ask'], no_ask=n['ask'], dir_yes=y.get('direction'), dir_no=n.get('direction'))
            if fy >= .5: rows.append(dict(base, p_dv=fy, ask=y['ask'], model=y.get('model_p'), hit=hy, side='yes'))
            else: rows.append(dict(base, p_dv=1 - fy, ask=n['ask'], model=n.get('model_p'), hit=1 - hy, side='no'))
    return pd.DataFrame(rows), mapchk

def boot_mean(v, cl, B=2000, seed=5):
    G = collections.defaultdict(list)
    for x, c in zip(v, cl): G[c].append(x)
    S = np.array([np.sum(g) for g in G.values()]); N = np.array([len(g) for g in G.values()])
    if len(S) < 2: return None
    r = np.random.default_rng(seed); out = []
    for _ in range(B):
        i = r.integers(0, len(S), len(S)); out.append(S[i].sum() / N[i].sum())
    out.sort(); return [round(float(out[int(.025 * B)]), 4), round(float(out[int(.975 * B)]), 4)]

def boot_contrast(df, val, cl='gk', B=2000, seed=9):
    """mean(val|under) - mean(val|over); clusters resampled jointly."""
    g = df.groupby([cl, 'is_under'])[val].agg(['sum', 'count']).unstack(fill_value=0)
    if ('sum', True) not in g.columns or ('sum', False) not in g.columns: return None
    Su, Nu = g[('sum', True)].values, g[('count', True)].values; So, No = g[('sum', False)].values, g[('count', False)].values
    if Nu.sum() < 5 or No.sum() < 5: return None
    pt = Su.sum() / Nu.sum() - So.sum() / No.sum()
    r = np.random.default_rng(seed); out = []
    for _ in range(B):
        i = r.integers(0, len(Su), len(Su))
        if Nu[i].sum() and No[i].sum(): out.append(Su[i].sum() / Nu[i].sum() - So[i].sum() / No[i].sum())
    out.sort(); return dict(diff=round(float(pt), 4), ci_game=[round(float(out[int(.025 * len(out))]), 4), round(float(out[int(.975 * len(out))]), 4)])

def cell(s, night=False):
    if len(s) < 5: return dict(n=int(len(s)))
    d = dict(n=int(len(s)), n_games=int(s.gk.nunique()), hit=round(float(s.hit.mean()), 4), mean_ask=round(float(s.ask.mean()), 4),
             mean_devig=round(float(s.p_dv.mean()), 4), half_spread=round(float(((s.overround - 1) / 2).mean()), 4),
             hit_minus_ask=round(float((s.hit - s.ask).mean()), 4), ci_ask_game=boot_mean(s.hit - s.ask, s.gk),
             hit_minus_devig=round(float((s.hit - s.p_dv).mean()), 4), ci_devig_game=boot_mean(s.hit - s.p_dv, s.gk))
    if night:
        d['ci_ask_night'] = boot_mean(s.hit - s.ask, s.date); d['ci_devig_night'] = boot_mean(s.hit - s.p_dv, s.date)
    return d

def grid(K, bandcol='p_dv', night=False):
    out = {}
    halves = (('all', K.date >= ''), ('early_le_11-20', K.date <= '2026-11-20'), ('late_11-21_27', K.date > '2026-11-20'))
    for sp in ['ALL'] + sorted(K.sport.unique()):
        for hn, hs in halves:
            S = K[hs & ((K.sport == sp) if sp != 'ALL' else True)]
            for bn, lo, hi in BANDS:
                B_ = S[(S[bandcol] >= lo) & (S[bandcol] < hi)]
                if len(B_) == 0: continue
                c = dict(under=cell(B_[B_.is_under], night), over=cell(B_[~B_.is_under], night))
                B2 = B_.assign(d_ask=B_.hit - B_.ask, d_dv=B_.hit - B_.p_dv)
                c['under_minus_over_ask'] = boot_contrast(B2, 'd_ask'); c['under_minus_over_devig'] = boot_contrast(B2, 'd_dv')
                out[f'{sp}|{hn}|{bn}'] = c
    return out

if __name__ == '__main__':
    K, mapchk = load()
    K['is_under'] = K.side == 'no'
    mism = K[((K.side == 'yes') & (K.dir_yes != 'More')) | ((K.side == 'no') & (K.dir_no != 'Less'))]
    res = dict(paper_only=True, exp='Exp 11', idea='IDEA-2026-11-29-32', n_universe=int(len(K)), n_exp10_reference=25805,
               dates=[K.date.min(), K.date.max()],
               latest_graded_day=sorted(os.path.basename(os.path.dirname(f)) for f in glob.glob(os.path.join(PT, '2026-*/leg_grades*.json.gz')))[-1],
               nov28_leg_grades_present=bool(glob.glob(os.path.join(PT, '2026-11-28/leg_grades*'))),
               direction_mapping_counts={'|'.join(map(str, k)): v for k, v in sorted(mapchk.items())}, prop_fav_direction_mismatches=int(len(mism)),
               n_under_fav=int(K.is_under.sum()), n_over_fav=int((~K.is_under).sum()),
               by_sport_half_band_devigband=grid(K, 'p_dv', night=True), by_sport_half_band_askband=grid(K, 'ask'))
    res['by_mtype'] = {mt: grid(K[K.mtype == mt], 'p_dv') for mt in ('main', 'alt')}
    G, _ = load(('TOTAL',)); G['is_under'] = G.side == 'no'
    res['nfl_total_gamelines'] = dict(n=int(len(G)), grid=grid(G, 'p_dv') if len(G) else {})
    # Sunday NFL prereg legs: ask distribution ONLY (unsettled, NOT graded)
    import csv
    pr_ = list(csv.DictReader(open(os.path.join(ROOT, 'research/ideas/PREREG_NFL_NO_LEGS_2026-11-29_legs.csv'))))
    a_ = [float(x['live_ask']) for x in pr_]
    res['nov29_nfl_prereg_ask_distribution_NOT_GRADED'] = dict(n=len(pr_), sides=dict(collections.Counter(x['side'] for x in pr_)), lt_70=sum(x < .70 for x in a_),
        in_70_85=sum(.70 <= x < .85 for x in a_), ge_85=sum(x >= .85 for x in a_), min=min(a_), max=max(a_))
    # Ideas' other evidence: real ticket legs NO .70-.85 (picked legs, not universe)
    R_ = {}
    for r in json.load(open(os.path.join(SL, 'real_legs_graded.json'))):
        if r.get('hit') is None or r.get('ask') is None: continue
        R_.setdefault((r['date'], r['ticker'], r['side']), r)
    sub = [r for r in R_.values() if r['side'] == 'no' and .70 <= float(r['ask']) < .85]
    res['real_legs_NO_70_85_picked'] = dict(n=len(sub), hit=round(sum(r['hit'] for r in sub) / len(sub), 4), ask=round(sum(float(r['ask']) for r in sub) / len(sub), 4),
        ci_game=boot_mean([r['hit'] - float(r['ask']) for r in sub], [r['date'] + r['ticker'].split('-')[1] for r in sub]))
    print(res['nov29_nfl_prereg_ask_distribution_NOT_GRADED'], res['real_legs_NO_70_85_picked'])
    json.dump(res, open(os.path.join(SL, 'exp11_idea32_results.json'), 'w'), indent=1, default=float)
    print('n', len(K), 'under', res['n_under_fav'], 'over', res['n_over_fav'], 'mism', len(mism), 'latest', res['latest_graded_day'], 'nov28', res['nov28_leg_grades_present'])
    def pr(D):
        for k, v in D.items():
            u, o = v['under'], v['over']
            print(f"{k:28s} U n={u['n']:5d} a={u.get('hit_minus_ask')} {u.get('ci_ask_game')} dv={u.get('hit_minus_devig')} {u.get('ci_devig_game')} hs={u.get('half_spread')} | O n={o['n']:5d} a={o.get('hit_minus_ask')} {o.get('ci_ask_game')} dv={o.get('hit_minus_devig')} | U-O ask {v['under_minus_over_ask']} dv {v['under_minus_over_devig']}")
    pr(res['by_sport_half_band_devigband'])
    print('=== mtype'); [ (print('--', mt), pr({k: v for k, v in g.items() if k.startswith('ALL|')})) for mt, g in res['by_mtype'].items()]
    print('=== NFL TOTAL', res['nfl_total_gamelines']['n']); pr({k: v for k, v in res['nfl_total_gamelines']['grid'].items() if '|all|' in k})
    print('=== askband ALL'); pr({k: v for k, v in res['by_sport_half_band_askband'].items() if k.startswith('ALL|')})

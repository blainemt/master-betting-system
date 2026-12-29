#!/usr/bin/env python3
"""Strategy Lab Exp 10 (scout-2026-11-29-21 / Glush SSRN 7530258): prop reliability, PAPER ONLY. No shrink applied anywhere.
(A) Kalshi paper-trial prop legs (NBA/NHL/NFL, Nov 6-27): de-vigged ask (yes_ask/(yes_ask+no_ask), tickers with both sides),
    raw ask, and our model_p; favourite-side bins [.50,.70) [.70,.80) [.75,1] (75+ overlaps 70-80 by design) and [.80,1].
    Chrono: early <= Nov 20, late Nov 21-27. Game-clustered bootstrap CI of mean(hit - p).
(B) Book panel research/book_evolution/data/props_panel.parquet: NBA player props (pts/reb/ast/threes), 13 US books,
    2023-24..2025-26, last snapshot per prop/book before tip, multiplicative de-vig, consensus = mean over books.
    Train 2023-24+2024-25, hold out 2025-26. Favourite side. Not Kalshi, not 5 sports."""
import json, gzip, glob, os, random, collections, math
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
BINS = [('.50-.70', .5, .7), ('.70-.80', .7, .8), ('.75+', .75, 1.01), ('.80+', .8, 1.01)]
def boot(diff, cl, B=2000, seed=5):
    G = collections.defaultdict(list)
    for d, c in zip(diff, cl): G[c].append(d)
    ks = list(G); rng = random.Random(seed); s = [np.sum(v) for v in G.values()]; n = [len(v) for v in G.values()]
    S = np.array(s); N = np.array(n); idx = np.arange(len(ks)); out = []
    nr = np.random.default_rng(seed)
    for _ in range(B):
        i = nr.integers(0, len(ks), len(ks)); out.append(S[i].sum() / N[i].sum())
    out.sort(); return [round(float(out[int(.025 * B)]), 4), round(float(out[int(.975 * B)]), 4)]
def cell(p, h, cl):
    p = np.asarray(p, float); h = np.asarray(h, float)
    if len(p) < 5: return dict(n=int(len(p)))
    return dict(n=int(len(p)), mean_p=round(float(p.mean()), 4), hit=round(float(h.mean()), 4), diff=round(float(h.mean() - p.mean()), 4),
                ci_game=boot(h - p, cl), n_games=len(set(cl)))
def table(df, pcol):
    out = {}
    for name, lo, hi in BINS:
        s = df[(df[pcol] >= lo) & (df[pcol] < hi)]
        out[name] = cell(s[pcol], s['hit'], s['gk'])
    return out

# ---------- (A) Kalshi paper trial
rows = []
for f in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*/leg_grades*.json.gz'))):
    d = os.path.basename(os.path.dirname(f)); T = collections.defaultdict(dict)
    for l in json.load(gzip.open(f)):
        if not str(l.get('market', '')).startswith('PROP'): continue
        T[l['ticker']][l['side']] = l
    for t, s in T.items():
        if 'yes' not in s or 'no' not in s: continue
        y, n = s['yes'], s['no']
        if y.get('grade') not in ('win', 'loss') or not y.get('ask') or not n.get('ask'): continue
        fy = y['ask'] / (y['ask'] + n['ask']); hy = int(y['grade'] == 'win')
        # favourite side by de-vigged price
        if fy >= .5: rows.append(dict(date=d, sport=y['league'], gk=d + t.split('-')[1], p_dv=fy, ask=y['ask'], model=y.get('model_p'), hit=hy, side='yes', mtype=y.get('market_type'), overround=y['ask'] + n['ask']))
        else: rows.append(dict(date=d, sport=y['league'], gk=d + t.split('-')[1], p_dv=1 - fy, ask=n['ask'], model=n.get('model_p'), hit=1 - hy, side='no', mtype=y.get('market_type'), overround=y['ask'] + n['ask']))
K = pd.DataFrame(rows)
resA = dict(n_fav_side_props=len(K), dates=[K.date.min(), K.date.max()], median_overround=round(float(K.overround.median()), 4), by={})
for sp in ['ALL'] + sorted(K.sport.unique()):
    for per, sel in (('all', K.date >= ''), ('early_le_11-20', K.date <= '2026-11-20'), ('late_11-21_27', K.date > '2026-11-20')):
        s = K[sel & ((K.sport == sp) if sp != 'ALL' else True)]
        if len(s) == 0: continue
        resA['by'][f'{sp}|{per}'] = dict(devig=table(s, 'p_dv'), raw_ask=table(s, 'ask'), model=table(s.dropna(subset=['model']), 'model'))
# ---------- (B) Book panel
P = pd.read_parquet(os.path.join(ROOT, 'research/book_evolution/data/props_panel.parquet'))
P = P[(P.dnp == 0) & P.over_price.notna() & P.under_price.notna() & P.stat.notna()]
P = P[P.snapshot_ts <= P.commence_time]
P = P.sort_values('snapshot_ts').groupby(['event_id', 'book', 'market', 'player', 'line'], as_index=False).last()
dec = lambda a: np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))
io, iu = 1 / dec(P.over_price.values), 1 / dec(P.under_price.values)
P['p_over'] = io / (io + iu); P['ovr'] = io + iu
C = P.groupby(['event_id', 'market', 'player', 'line', 'season_lbl'], as_index=False).agg(p_over=('p_over', 'mean'), stat=('stat', 'first'), nbooks=('book', 'nunique'), ovr=('ovr', 'median'))
C = C[C.stat != C.line]  # drop pushes
C['over_hit'] = (C.stat > C.line).astype(int)
C['p_fav'] = np.where(C.p_over >= .5, C.p_over, 1 - C.p_over); C['hit'] = np.where(C.p_over >= .5, C.over_hit, 1 - C.over_hit)
C['fav_is_over'] = C.p_over >= .5; C['gk'] = C.event_id
resB = dict(n_props=int(len(C)), median_books=float(C.nbooks.median()), median_overround=round(float(C.ovr.median()), 4),
            share_fav_ge_0_70=round(float((C.p_fav >= .7).mean()), 4), share_fav_ge_0_75=round(float((C.p_fav >= .75).mean()), 4), by={})
fine = {}
for lab, sel in (('train_2023-24_2024-25', C.season_lbl.isin(['2023-24', '2024-25'])), ('holdout_2025-26', C.season_lbl == '2025-26')):
    s = C[sel]; resB['by'][lab] = table(s, 'p_fav')
    resB['by'][lab + '|over_fav'] = table(s[s.fav_is_over], 'p_fav'); resB['by'][lab + '|under_fav'] = table(s[~s.fav_is_over], 'p_fav')
    fine[lab] = {f'{lo:.2f}-{lo + .05:.2f}': cell(s[(s.p_fav >= lo) & (s.p_fav < lo + .05)].p_fav, s[(s.p_fav >= lo) & (s.p_fav < lo + .05)].hit, s[(s.p_fav >= lo) & (s.p_fav < lo + .05)].gk) for lo in np.arange(.5, .8, .05)}
resB['fine_bins_fav'] = fine
out = dict(paper_only=True, exp='Exp 10', hypothesis='scout-2026-11-29-21', A_kalshi_paper_trial=resA, B_book_panel_nba=resB,
           notes=['Kalshi paper-trial asks are the ~11 AM PT build snapshot, not the close.', 'Model % not available in the book panel.', 'No shrink was fitted or applied.'])
json.dump(out, open(os.path.join(SL, 'exp10_scout21_results.json'), 'w'), indent=1, default=float)
def show(t):
    for k, v in t.items(): print(f'   {k:8s}', v)
print('A n', len(K), 'overround med', resA['median_overround'])
for k, v in resA['by'].items():
    print(k); [ (print('  ', m), show(v[m])) for m in ('devig', 'raw_ask', 'model')]
print('B', {k: v for k, v in resB.items() if k not in ('by', 'fine_bins_fav')})
for k, v in resB['by'].items(): print(k); show(v)
for k, v in fine.items(): print('fine', k); show(v)

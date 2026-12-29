"""Exp 172 A scorer: NFL receptions NO < .70 lead vs neighbours on games disjoint from k_legs. Read-only. See exp172_PREREG_nfl_rec_no_neighbours.md."""
import pandas as pd, numpy as np, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
S = pd.read_parquet(os.path.join(HERE, 'exp172_nfl_sides.parquet'))
K = pd.read_parquet(os.path.join(HERE, '../mass_search/data/k_legs.parquet')); K = K[K.league == 'nfl']
kgames = set(K.ticker.str.split('-').str[1])  # e.g. 26NOV15LARARI
S['evcode'] = S.event.str.split('-').str[1]
S = S[(S.yes_ask - S.yes_bid) <= 0.10]
rows = []
for side in ('yes', 'no'):
    a = S.yes_ask if side == 'yes' else 1 - S.yes_bid
    y = (S.result == side).astype(float)
    rows.append(S.assign(side=side, a=a.round(4), y=y))
L = pd.concat(rows); L = L[(L.a >= 0.02) & (L.a <= 0.98)].copy()
L['r'] = L.y - L.a - 0.07 * L.a * (1 - L.a)
L['slice'] = np.where(L.evcode.isin(kgames), 'OVERLAP', 'INDEP')
L['month'] = L.date.str[2:5]
rng = np.random.default_rng(172)
def cell(x):
    n = len(x)
    if n < 20: return dict(n=n)
    gm = x.groupby('evcode').r.agg(['sum', 'count']); G = len(gm)
    idx = rng.integers(0, G, (4000, G)); s = gm['sum'].values[idx].sum(1) / gm['count'].values[idx].sum(1)
    m = x.r.mean(); se = s.std(ddof=1)
    return dict(n=int(n), games=int(G), days=int(x.date.nunique()), r=round(float(m), 4), ci=[round(float(np.percentile(s, 2.5)), 4), round(float(np.percentile(s, 97.5)), 4)],
                z=round(float(m / se), 2) if se > 0 else None, hit=round(float(x.y.mean()), 3), ask=round(float(x.a.mean()), 3))
def sel(x, fam, side, lo, hi): return x[(x.fam == fam) & (x.side == side) & (x.a >= lo) & (x.a < hi)]
CELLS = {'L0 rec NO <.70': ('receptions', 'no', 0, .70), 'N1 rec NO .70-.90': ('receptions', 'no', .70, .90), 'N2 recyds NO <.70': ('reception_yds', 'no', 0, .70),
         'N3 rushyds NO <.70': ('rush_yds', 'no', 0, .70), 'N4 passyds NO <.70': ('pass_yds', 'no', 0, .70), 'N5 rec YES <.70 (mirror)': ('receptions', 'yes', 0, .70)}
out = {'n_sides': int(len(L)), 'n_events': int(L.event.nunique()), 'kgames': len(kgames), 'overlap_games_found': int(L[L.slice == 'OVERLAP'].evcode.nunique())}
for sl in ('INDEP', 'OVERLAP'):
    X = L[L.slice == sl]; out[sl] = {k: cell(sel(X, *v)) for k, v in CELLS.items()}
X = L[L.slice == 'INDEP']; out['L0_by_month_INDEP'] = {mo: cell(sel(X[X.month == mo], *CELLS['L0 rec NO <.70'])) for mo in ('SEP', 'OCT', 'NOV', 'DEC')}
# ask agreement vs k_legs on overlapping tickers (NO side)
kk = K[(K.side == 'no')][['ticker', 'ask']].groupby('ticker').ask.mean()
mm = L[(L.side == 'no')].set_index('ticker').a
j = pd.concat([kk, mm], axis=1, join='inner'); j.columns = ['k_ask', 'my_ask']
out['ask_agreement_vs_k_legs_NO'] = dict(n=int(len(j)), mean_abs_diff=round(float((j.k_ask - j.my_ask).abs().mean()), 4) if len(j) else None,
                                         share_within_3c=round(float(((j.k_ask - j.my_ask).abs() <= .03).mean()), 3) if len(j) else None)
I = out['INDEP']; l0 = I['L0 rec NO <.70']
agree = sum(1 for k in ('N1 rec NO .70-.90', 'N2 recyds NO <.70', 'N3 rushyds NO <.70', 'N4 passyds NO <.70') if I[k].get('r', -1) > 0)
out['neighbours_positive_of_4'] = agree
out['verdict'] = 'REPLICATED' if (l0.get('ci', [-1])[0] > 0 and agree >= 3 and (l0.get('z') or 0) >= 3.75) else 'NOT REPLICATED'
json.dump(out, open(os.path.join(HERE, 'exp172_nfl_rec_no_results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))

"""Exp 206 (IDEA-275). Spec exp206_SPEC_exploratory.md. Paper only, read-only."""
import json, datetime
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; R = HERE.parents[1]; B = 2000; SEED = 20261208
q = pd.read_pickle(R / 'data/engine/quotes_nba.pkl'); q = q[q.modal & q.y.notna()]
q = q.groupby(['gid', 'pid', 'market'], as_index=False).agg(p=('p_over_nv', 'mean'), y=('y', 'first'), date=('date', 'first'), season=('season', 'first'))
pf = pd.read_pickle(R / 'data/nba_factors/player_features.pkl')
tg = pf.drop_duplicates(['gid', 'team'])[['gid', 'team', 'date', 'season', 'margin']].sort_values(['team', 'date'])
tg['prior_margin'] = tg.groupby(['team', 'season'])['margin'].shift(1)
d = q.merge(pf[['gid', 'pid', 'team', 'home', 'b2b', 'starter', 'min', 'min_ewm10']], on=['gid', 'pid'], how='inner').merge(tg[['gid', 'team', 'prior_margin']], on=['gid', 'team'], how='left')
d = d[d.prior_margin.notna()].copy(); d['bucket'] = np.where(d.prior_margin <= -20, 'B', np.where(d.prior_margin >= 20, 'L', 'M')); d['r'] = d.y - d.p
# control: subtract middle-bucket mean r within (market, home, b2b)
mm = d[d.bucket == 'M'].groupby(['market', 'home', 'b2b']).r.mean().rename('r_mid'); d = d.join(mm, on=['market', 'home', 'b2b']); d['radj'] = d.r - d.r_mid
d = d[d.radj.notna()]
def cell(sub, col, rng, label):
    if len(sub) == 0: return dict(label=label, n_rows=0)
    g = sub.groupby('gid')[col].agg(['sum', 'count']); S = g['sum'].values; N = g['count'].values.astype(float); n = len(S)
    pt = S.sum() / N.sum() * 100; bs = np.array([(S[i].sum() / N[i].sum()) * 100 for i in (rng.integers(0, n, n) for _ in range(B))])
    ds = sorted(sub.date.unique()); lo, hi = np.percentile(bs, [2.5, 97.5])
    o = dict(label=label, n_rows=int(len(sub)), n_games=int(n), gap_pp=round(float(pt), 2), CI95=[round(float(lo), 2), round(float(hi), 2)], date_min=ds[0], date_max=ds[-1], n_days=len(ds))
    o['flags'] = 'TOO THIN (CI width > 6pp)' if hi - lo > 6 else ''; return o
res = dict(spec='exp206_SPEC_exploratory.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED, rows_after_join=int(len(d)), bucket_counts=d.bucket.value_counts().to_dict(), unique_games_by_bucket={k: int(v) for k, v in d.groupby('bucket').gid.nunique().items()})
rng = np.random.default_rng(SEED); cells = {}
mk = ['pooled'] + sorted(d.market.unique())
for bk in ('B', 'L'):
    for m in mk:
        base = d[(d.bucket == bk) & ((d.market == m) | (m == 'pooled'))]
        c = {'adjusted_all_seasons': cell(base, 'radj', rng, f'{bk} {m} adjusted'), 'raw_all_seasons': cell(base, 'r', rng, f'{bk} {m} raw')}
        for s in (2023, 2024, 2025): c[f'adjusted_season_{s}'] = cell(base[base.season == s], 'radj', rng, f'{bk} {m} adj {s}')
        a = c['adjusted_all_seasons']; sg = [np.sign(c[f'adjusted_season_{s}'].get('gap_pp', 0)) for s in (2023, 2024, 2025)]
        if a['n_rows']:
            same = max(sum(x > 0 for x in sg), sum(x < 0 for x in sg)); signmatch = same >= 2 and np.sign(a['gap_pp']) in [x for x in sg if sum(y == x for y in sg) >= 2]
            c['BAR'] = dict(abs_ge_2_5=abs(a['gap_pp']) >= 2.5, CI_excludes_0=bool(a['CI95'][0] > 0 or a['CI95'][1] < 0), same_sign_ge_2_of_3_seasons=bool(signmatch), n_ge_400=a['n_rows'] >= 400); c['BAR']['PASS'] = all(c['BAR'].values())
        cells[f'{bk}|{m}'] = c
res['cells'] = cells
# frozen OOS rule: sign of pooled 2023 gap for bucket -> trade direction; score on 2024, 2025 (adjusted gap in that direction)
oos = {}
for bk in ('B', 'L'):
    s23 = d[(d.bucket == bk) & (d.season == 2023)].radj.mean(); sg = 1 if s23 > 0 else -1
    for s in (2024, 2025):
        sub = d[(d.bucket == bk) & (d.season == s)].copy(); sub['rdir'] = sub.radj * sg
        oos[f'{bk}_rule_dir_{"over" if sg > 0 else "under"}_season_{s}'] = cell(sub, 'rdir', rng, f'{bk} OOS {s}')
res['OOS_frozen_rule_from_2023'] = oos
st = d[(d.starter == 1) & d['min'].notna() & d.min_ewm10.notna()].drop_duplicates(['gid', 'pid']).copy(); st['dm'] = st['min'] - st['min_ewm10']
res['starter_minutes_minus_ewm10'] = {bk: cell(st[st.bucket == bk], 'dm', rng, f'minutes {bk}') for bk in ('B', 'M', 'L')}
res['starter_minutes_note'] = 'gap_pp field here is minutes (not pp)'
json.dump(res, open(HERE / 'exp206_margin_bounce_results.json', 'w'), indent=1, default=str); print(json.dumps(res, indent=1, default=str)[:200])

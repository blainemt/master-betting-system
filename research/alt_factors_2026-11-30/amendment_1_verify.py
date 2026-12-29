#!/usr/bin/env python3
"""Independently check saved amendment artifacts and supplementary declared Q-A."""
import json
import numpy as np
import pandas as pd
import amendment_1 as a

r = json.loads((a.OUT/'amendment_1_results.json').read_text())
g = pd.read_parquet(a.OUT/'amendment_1_games.parquet')
q = pd.read_parquet(a.OUT/'amendment_1_quotes.parquet')
j = pd.read_parquet(a.OUT/'amendment_1_injury_join.parquet')
source = a.db('data/game_lines.db', "SELECT event_key,home_score,away_score FROM game_results WHERE sport='NBA' AND event_key LIKE 'nba:2026-%'")
assert len(g) == len(source) == 284
assert not g.gid.duplicated().any()
assert set(g.key) == set(source.event_key)
assert not q.duplicated(['gid','ticker']).any()
assert (q.fetched_at <= q.tip - pd.Timedelta(minutes=15)).all()
assert (q.main_quote_time <= q.fetched_at).all()
assert (q.flag_known_at <= q.fetched_at).all()
assert ((q.ask > .03) & (q.ask < .97)).all()
assert np.allclose(q.net, q.hit-q.ask-.07*q.ask*(1-q.ask))
assert (q.far_over == (q.line >= q.main+3)).all()
assert (j.snapshot < g.set_index('gid').loc[j.gid, 'tip'].reset_index(drop=True)).all()
for prefix in ['h','a']:
    usable = g[f'{prefix}_min_last7'].notna()
    assert g.loc[usable, f'{prefix}_window_complete'].all()
    assert (g.loc[usable, f'{prefix}_prior_tip'] < g.loc[usable,'tip']-pd.Timedelta(hours=4)).all()
p = g[~g.date_pt.isin(a.EXCLUDE)]
valid = p[(p.date_pt >= '2026-11-12') & p.load.notna()]
assert valid.date_pt.nunique() == r['D']['joinable_primary_dates']
primary = q[~q.date_pt.isin(a.EXCLUDE)]
far = primary[primary.flag.eq(1) & primary.far_over]
assert len(far) == r['C']['far_over']['n_ask']
assert np.isclose(far.net.mean(),r['C']['far_over']['mean']) if len(far) else r['C']['far_over']['mean'] is None
# Replay the reported bootstrap sequence from the saved rows.
t, _ = a.training(g)
main = primary.sort_values(['gid','fetched_at','id']).drop_duplicates('gid', keep='last')[['gid','main','fetched_at']]
check_games = p.merge(main, on='gid', how='left')
replayed = {
    'train_qa': a.effect(t,'total',['b0','flag'],'flag'),
    'oos_qa': a.effect(check_games,'total',['b0','flag'],'flag'),
    'oos_main_control': a.effect(check_games,'total',['main','flag'],'flag'),
    'far_over': a.rung_summary(far),
}
for key, actual in replayed.items():
    assert actual == r['C'][key], (key, actual, r['C'][key])
pace_games = check_games.dropna(subset=['pace_sum','main']).copy()
pace_games = pace_games[(pace_games.fetched_at >= pace_games.h_prior_tip + pd.Timedelta(hours=4)) & (pace_games.fetched_at >= pace_games.a_prior_tip + pd.Timedelta(hours=4))]
assert a.effect(pace_games,'total',['main','pace_sum'],'pace_sum') == r['E']['main_controlled']
assert len(valid) == r['D']['joinable_games']
assert sorted(valid.date_pt.unique()) == r['D']['joinable_date_list']
assert len(p) == r['provenance']['primary_games']
assert int(p.flag.sum()) == r['C']['primary_flagged_games']
assert int(primary.gid.nunique()) == r['C']['quotes_primary_games']
assert int((far.book_count > 0).sum()) == r['C']['book_consensus_far_rows']
assert len(j[~j.date_pt.isin(a.EXCLUDE)]) == r['F']['primary_games_with_snapshot_and_starter_load']
assert int((j[~j.date_pt.isin(a.EXCLUDE)].matched_starters > 0).sum()) == r['F']['primary_games_starter_status_matches']
# Training-only B0-plus-flag coefficients, then frozen predictions on the primary dates.
b = a.fit(np.column_stack([np.ones(len(t)), t.b0, t.flag]), t.total)
v = p.dropna(subset=['b0','total','flag']).copy()
pred = b[0]+b[1]*v.b0.to_numpy()+b[2]*v.flag.to_numpy()
y = v.total.to_numpy(); base = v.b0.to_numpy()
rng = np.random.default_rng(20261130)
draws = rng.integers(0,len(v),(2000,len(v)))
gain = np.sqrt(np.mean((y[draws]-base[draws])**2,axis=1))-np.sqrt(np.mean((y[draws]-pred[draws])**2,axis=1))
qa = {'n_games':len(v), 'rmse_gain':float(np.sqrt(np.mean((y-base)**2))-np.sqrt(np.mean((y-pred)**2))),
      'ci':[float(x) for x in np.quantile(gain,[.025,.975])], 'train_coefficient':float(b[2])}
all_far = primary[primary.far_over].copy()
a.RNG = np.random.default_rng(20261130)
residual = a.effect(all_far,'net',['main','flag'],'flag')
verification = {'games_reconciled':len(g), 'quotes_checked':len(q), 'join_rows_checked':len(j),
                'checked':'keys, timestamps, price bounds, fee, far threshold, primary date gate, starter window and sample size',
                'C_oos_incremental_rmse_gain':qa, 'C_far_over_fee_residual_vs_flag_controlling_main':residual}
(a.OUT/'amendment_1_verification.json').write_text(json.dumps(verification,indent=2,allow_nan=False)+'\n')
print(json.dumps(verification,indent=2,allow_nan=False))

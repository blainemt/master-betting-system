"""Follow-up on the strongest phase-4 lead: NCAAB totals at altitude host teams. Post-hoc descriptive check (season-by-season over-rate minus de-vigged close)."""
import json, numpy as np, pandas as pd
D = '/workspace/master-betting/research/matchup_features'
d = pd.read_pickle(f'{D}/scratch_p4_datasets.pkl')['ncaab']; t = d[(d.kind == 'total') & (d.h_alt_home == 1)].copy()
g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet')[['game_id', 'home_display']]; t = t.merge(g, on='game_id'); t['r'] = t.y - t.p0
rng = np.random.default_rng(3)
def ci(a): return [round(float(x), 4) for x in np.percentile([rng.choice(a, len(a)).mean() for _ in range(2000)], [2.5, 97.5])]
out = dict(note='season labels as in data/cbb (2027 = current 2026-27 season, partial); r = over hit - de-vigged close prob; bootstrap over games', seasons={}, teams={})
for s, gp in t.groupby('season'):
    a = gp.r.values; out['seasons'][int(s)] = dict(n=len(a), over_rate=round(float(gp.y.mean()), 3), over_minus_close=round(float(a.mean()), 4), ci=ci(a))
a = t[t.season.isin([2024, 2025, 2026])].r.values; out['pooled_2024_2026'] = dict(n=len(a), over_minus_close=round(float(a.mean()), 4), ci=ci(a))
for k, gp in t.groupby('home_display'): out['teams'][k] = dict(n=len(gp), over_rate=round(float(gp.y.mean()), 3), over_minus_close=round(float(gp.r.mean()), 3))
out['teams_positive'] = int(sum(v['over_minus_close'] > 0 for v in out['teams'].values())); out['teams_total'] = len(out['teams'])
json.dump(out, open(f'{D}/phase4_ncaab_alt.json', 'w'), indent=1); print(json.dumps({k: out[k] for k in ('seasons', 'pooled_2024_2026', 'teams_positive', 'teams_total')}, indent=1))

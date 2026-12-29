"""Exp 155 - scout-2026-11-28-09 (both teams on night 2 of a back-to-back -> NBA star output/totals come in under).
Paper/offline. Data: research/mass_search/data/k_legs.parquet (Kalshi S-2h-ish asks, settled y of the side), NBA props only (no NBA full-game totals in k_legs).
B2B definition: k_legs `rest` = days OFF since previous game (verified: rest 0 <-> previous appearance 1 calendar day earlier, 34/37 team-games).
NOTE: the leg grid's U2g label 'rest<=1 (B2B)' therefore covers B2B AND one-day-off games, not B2B only.
Pre-declared (before looking): PRIMARY = NBA NO legs, families pts+pra, rest==0 AND opp_rest==0, all asks, window Nov 6-27 (Nov 28-29 barred, show-only).
Chronological split: early Nov 6-16 (choose nothing, just sign), late Nov 17-27 (test). r = (y - a - .07a(1-a))*100 per leg. Game-clustered bootstrap B=2000.
Secondary cells counted in m (8 total incl. primary)."""
import pandas as pd, numpy as np, json, os
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..'))
K = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet'))
K = K[(K.league == 'nba') & ~((K.model_p_raw >= .999) | (K.model_p_raw <= .001))].copy()
K['a'] = K.ask.astype(float); K['y'] = K.y.astype(float); K['r'] = (K.y - K.a - .07 * K.a * (1 - K.a)) * 100
K['fam'] = K.family.str.replace('player_', '')
K['both'] = (K.rest == 0) & (K.opp_rest == 0); K['neither'] = (K.rest >= 1) & (K.opp_rest >= 1)
K['own_only'] = (K.rest == 0) & (K.opp_rest >= 1)
SP = K.fam.isin(['points', 'points_rebounds_assists'])
rng = np.random.default_rng(155)
def stat(d, B=2000):
    d = d[d.r.notna()]
    if len(d) == 0: return dict(n=0)
    g = d.groupby('game').r.agg(['sum', 'count']); s, c = g['sum'].values, g['count'].values
    idx = rng.integers(0, len(g), (B, len(g))); bs = s[idx].sum(1) / c[idx].sum(1)
    return dict(n=int(len(d)), games=int(len(g)), days=int(d.day.nunique()), date_min=str(d.day.min()), date_max=str(d.day.max()),
                hit=round(float(d.y.mean()), 4), ask=round(float(d.a.mean()), 4), r=round(float(d.r.mean()), 2),
                ci=[round(float(q), 2) for q in np.percentile(bs, [2.5, 97.5])], p_le0=round(float((bs <= 0).mean()), 4))
def diff(a, b, B=2000):
    ga = a.groupby('game').r.agg(['sum', 'count']); gb = b.groupby('game').r.agg(['sum', 'count'])
    ia = rng.integers(0, len(ga), (B, len(ga))); ib = rng.integers(0, len(gb), (B, len(gb)))
    da = ga['sum'].values[ia].sum(1) / ga['count'].values[ia].sum(1); db = gb['sum'].values[ib].sum(1) / gb['count'].values[ib].sum(1)
    return dict(diff=round(float(a.r.mean() - b.r.mean()), 2), ci=[round(float(q), 2) for q in np.percentile(da - db, [2.5, 97.5])])
W = {'all': ('2026-11-06', '2026-11-27'), 'early': ('2026-11-06', '2026-11-16'), 'late': ('2026-11-17', '2026-11-27'), 'barred_show': ('2026-11-28', '2026-11-29')}
cells = {
 'PRIMARY NO pts+pra both B2B': (K.side == 'no') & SP & K.both,
 'NO pts+pra both B2B proj_min>=30': (K.side == 'no') & SP & K.both & (K.proj_min >= 30),
 'NO all fams both B2B': (K.side == 'no') & K.both,
 'NO pts+pra own-team-only B2B': (K.side == 'no') & SP & K.own_only,
 'NO pts+pra neither B2B (control)': (K.side == 'no') & SP & K.neither,
 'YES pts+pra both B2B (mirror)': (K.side == 'yes') & SP & K.both,
 'NO pts+pra both B2B ask .70-.95': (K.side == 'no') & SP & K.both & K.a.between(.70, .95),
}
out = {'m_cells': 8, 'note': 'm=8: 7 cells + 1 diff contrast', 'cells': {}}
for name, msk in cells.items():
    out['cells'][name] = {w: stat(K[msk & K.day.astype(str).between(*W[w])]) for w in W}
for w in ('all', 'early', 'late'):
    sel = K.day.astype(str).between(*W[w])
    out.setdefault('contrast_both_minus_neither_NO_ptspra', {})[w] = diff(K[cells['PRIMARY NO pts+pra both B2B'] & sel], K[cells['NO pts+pra neither B2B (control)'] & sel])
# team-game level check: both-B2B game counts
bg = K[K.both].drop_duplicates('game'); out['both_b2b_games'] = int(len(bg)); out['both_b2b_days'] = sorted(bg.day.astype(str).unique().tolist())
json.dump(out, open(os.path.join(H, 'exp155_both_b2b_results.json'), 'w'), indent=1)
for k, v in out['cells'].items():
    print(k); [print('   ', w, v[w]) for w in v]
print('contrast', out['contrast_both_minus_neither_NO_ptspra']); print('both-B2B games', out['both_b2b_games'], out['both_b2b_days'])

"""Item 1b: NHL role change (as-of, prior games only) on live Dabble NHL props, plus the Cagnoni Kalshi leg.
TOI: last-5 TOI vs season (z, log ratio). PP: PP share (player PP TOI / team-max PP TOI) last 3 vs season (pp_promo) and
PP minutes last-5 vs season. Line promotion: even-strength TOI rank within team F/D group, season mean rank minus last-3 mean
rank (positive = moved up). Games-missed gap before the target (first game back flag)."""
import json, numpy as np, pandas as pd
from p2_core import prep, run, table, predict, design, fit
D = '/workspace/master-betting/research/matchup_features'
g = pd.read_pickle(f'{D}/scratch_nhl_games.pkl').sort_values(['name', 'date'])
G = g.groupby('name')

def asof(nm, dt):
    if nm not in G.groups: return None
    h = G.get_group(nm); h = h[h.date < dt]
    if len(h) < 3: return None
    m = h.toi.values; mu = m.mean(); sd = max(m.std(ddof=1), 1.0)
    tdates = g[(g.team == h.team.iloc[-1]) & (g.date < dt)].date.drop_duplicates().sort_values()
    missed = int((tdates > h.date.iloc[-1]).sum())  # team games since the player's last game
    return dict(player=nm, pt_date=dt, n_prior=len(h), toi_season=mu, toi_l5=m[-5:].mean(), toi_z=(m[-5:].mean() - mu) / sd,
                toi_lr=np.log(m[-5:].mean() / mu), pp_promo=h.pp_share.values[-3:].mean() - h.pp_share.mean(),
                pp_z=(h.pp.values[-5:].mean() - h.pp.mean()) / max(h.pp.std(ddof=1), 0.5),
                line_promo=h.ev_rank.mean() - h.ev_rank.values[-3:].mean(), missed=missed, first_back=int(missed >= 3))

def add_x(x):
    for c, v in dict(toi_z=0, toi_lr=0, pp_promo=0, pp_z=0, line_promo=0, first_back=0).items(): x[c] = x[c].fillna(v)
    s = x.sgn
    x['x_toi_z'] = s * x.toi_z.clip(-3, 3); x['x_pp_promo'] = s * x.pp_promo.clip(-1, 1) * 5
    x['x_pp_z'] = s * x.pp_z.clip(-3, 3); x['x_line'] = s * x.line_promo.clip(-4, 4); x['x_back'] = s * x.first_back
    return x
SETS = {'F_toi': ['x_toi_z'], 'F_pp': ['x_pp_promo', 'x_pp_z'], 'F_line': ['x_line'],
        'F_role_all': ['x_toi_z', 'x_pp_promo', 'x_pp_z', 'x_line'], 'F_role_all_back': ['x_toi_z', 'x_pp_promo', 'x_pp_z', 'x_line', 'x_back']}

if __name__ == '__main__':
    x = prep(pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl'))
    F = pd.DataFrame([r for r in (asof(a, b) for a, b in x[['player', 'pt_date']].drop_duplicates().itertuples(index=False)) if r])
    x = x.merge(F, on=['player', 'pt_date'], how='left'); cov = float(x.toi_z.notna().mean()); x = add_x(x)
    masks = lambda t: {'toi_up_z>1': t.toi_z.values > 1, 'pp_promo>0.25': t.pp_promo.values > .25, 'line_up>=1': t.line_promo.values >= 1,
                       'first_back': t.first_back.values == 1, 'points_under': ((t.market.str.contains('points')) & (t.selection == 'under')).values}
    res = run(x, SETS, masks)
    res['coverage'] = dict(rows=int(len(x)), with_role=cov, markets=x.market.value_counts().to_dict(),
                           n_toi_up=int((x.toi_z > 1).sum()), n_pp_promo=int((x.pp_promo > .25).sum()), n_line_up=int((x.line_promo >= 1).sum()), n_first_back=int(x.first_back.sum()))
    # Cagnoni Kalshi legs (data/real_kalshi_combos.jsonl): points 1+ NO. Fit on ALL Dabble NHL rows dated before each leg date.
    cag = []
    for dt, mp, ask in (('2026-12-03', 0.8218439539957632, .63), ('2026-12-04', 0.8218584386553414, .62), ('2026-12-08', 0.7548003514874122, .57)):
        f = asof('Luca Cagnoni', dt); row = pd.DataFrame([dict(model_prob=mp, selection='under', y=0, pt_date=dt, **{k: v for k, v in f.items() if k not in ('player', 'pt_date')})])
        row = add_x(prep(row)); tr = x[x.pt_date < dt]; r = dict(date=dt, model_p=mp, kalshi_no_ask=ask, feats={k: round(float(v), 3) for k, v in f.items() if k not in ('player', 'pt_date')})
        for k, cols in [('B1_recal', [])] + list(SETS.items()): r[k] = round(float(predict(tr, row, cols)[0][0]), 4)
        actual = g[(g.name == 'Luca Cagnoni') & (g.date == dt)].pts
        r['actual_points'] = None if actual.empty or actual.isna().all() else float(actual.iloc[0])
        cag.append(r)
    res['cagnoni'] = cag
    json.dump(res, open(f'{D}/phase2_role_nhl.json', 'w'), indent=1, default=str)
    print(res['coverage']); print(table(res))
    for blk in ('fixed', 'walk_forward'):
        for k in ('B1_recal', 'F_role_all', 'F_role_all_back'):
            m = res[blk]['models'][k]; print(blk, k, {kk: m[kk] for kk in ('toi_up_z>1', 'pp_promo>0.25', 'line_up>=1', 'first_back', 'points_under') if kk in m})
    for r in cag: print(r)

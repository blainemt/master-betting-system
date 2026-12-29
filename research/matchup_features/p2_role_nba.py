"""Item 1a: NBA role-change features (as-of, prior games only) on live Dabble NBA props.
Mine: last-5 minutes vs season (z and log ratio), last-game minutes jump, starter promotion (started last game minus season
start rate). Reference: projection_v4-style role_change = EWM(hl 3) - EWM(hl 10) of prior minutes (played games only; v4 also
counts DNP as 0, so this is an approximation). Test mine vs B1 and on top of the v4-style term."""
import json, numpy as np, pandas as pd
from p2_core import prep, run, table
D = '/workspace/master-betting/research/matchup_features'
pg = pd.read_pickle(f'{D}/scratch_player_games.pkl').sort_values(['name', 'date'])

def asof_role(pg, keys):
    out = []
    G = pg.groupby('name')
    for nm, dt in keys:
        if nm not in G.groups: continue
        h = G.get_group(nm); h = h[h.date < dt]
        if len(h) < 3: continue
        m = h['min'].values; st = h.starter.values
        mu = m.mean(); sd = max(m.std(ddof=1), 3.0); l5 = m[-5:].mean()
        e3 = pd.Series(m).ewm(halflife=3, adjust=False).mean().iloc[-1]; e10 = pd.Series(m).ewm(halflife=10, adjust=False).mean().iloc[-1]
        out.append(dict(player=nm, pt_date=dt, n_prior=len(h), min_season=mu, min_l5=l5, role_z=(l5 - mu) / sd,
                        role_lr=np.log(max(l5, 1) / max(mu, 1)), min_jump=(m[-1] - mu) / sd, start_promo=st[-1] - st.mean(),
                        start_l3=st[-3:].mean() - st.mean(), v4_role=e3 - e10))
    return pd.DataFrame(out)

if __name__ == '__main__':
    x = prep(pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl'))
    feats = asof_role(pg, x[['player', 'pt_date']].drop_duplicates().itertuples(index=False))
    x = x.merge(feats, on=['player', 'pt_date'], how='left')
    cov = float(x.role_z.notna().mean())
    for c in ['role_z', 'role_lr', 'min_jump', 'start_promo', 'start_l3', 'v4_role']: x[c] = x[c].fillna(0)
    s = x.sgn
    x['x_role_z'] = s * x.role_z.clip(-3, 3); x['x_role_lr'] = s * x.role_lr.clip(-1, 1) * 10
    x['x_jump'] = s * x.min_jump.clip(-3, 3); x['x_start'] = s * x.start_promo; x['x_v4'] = s * x.v4_role.clip(-15, 15) / 5
    sets = {'F_v4_role': ['x_v4'], 'F_role_z': ['x_role_z'], 'F_role_mine': ['x_role_z', 'x_jump', 'x_start'],
            'F_mine_plus_v4': ['x_role_z', 'x_jump', 'x_start', 'x_v4']}
    big = lambda t: {'role_up_z>1': (t.role_z.values > 1), 'role_down_z<-1': (t.role_z.values < -1), 'start_promo>0.5': (t.start_promo.values > .5)}
    res = run(x, sets, big, ref='F_v4_role')
    res['coverage'] = dict(rows=int(len(x)), with_role=cov, n_role_up=int((x.role_z > 1).sum()), n_role_down=int((x.role_z < -1).sum()), n_start_promo=int((x.start_promo > .5).sum()))
    json.dump(res, open(f'{D}/phase2_role_nba.json', 'w'), indent=1)
    print(res['coverage']); print(table(res))
    for blk in ('fixed', 'walk_forward'):
        for k in ('B1_recal', 'F_role_mine', 'F_mine_plus_v4'):
            m = res[blk]['models'][k]; print(blk, k, {kk: m[kk] for kk in ('role_up_z>1', 'role_down_z<-1', 'start_promo>0.5') if kk in m})

"""Item 5: size matchup (NBA). Heights from data/nba_factors/athletes (ESPN bios, static -> no look-ahead).
'Likely defender' proxy: minutes-weighted mean height of the opponent's players in the same position group (G/F/C) over the
opponent's prior games (as-of). size_gap = player height - that. Tested for rebounds/blocks/points-type markets and all markets.
Wingspan: NOT on disk (needs a combine/measurement source)."""
import json, glob, os, numpy as np, pandas as pd
from p2_core import prep, run, table
D = '/workspace/master-betting/research/matchup_features'
H = {}
for f in glob.glob('/workspace/master-betting/data/nba_factors/athletes/*.json'):
    try:
        d = json.load(open(f))
        if d.get('height'): H[str(d['id'])] = float(d['height'])
    except Exception: pass
pg = pd.read_pickle(f'{D}/scratch_player_games.pkl'); pg['h'] = pg.pid.astype(str).map(H)
ev = pd.read_pickle(f'{D}/scratch_events.pkl'); ev['event_id'] = ev.event_id.astype(str)

if __name__ == '__main__':
    x = prep(pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl')); x['event_id'] = x.event_id.astype(str)
    x['mkt'] = x.market.str.replace('PROP:', '', regex=False)
    pinfo = pg.sort_values('date').groupby('name').agg(pid=('pid', 'last'), pos=('pos', lambda s: s.mode().iloc[0]), h=('h', 'last')).reset_index()
    team = []
    G = pg.sort_values('date').groupby('name')
    for nm, dt in x[['player', 'pt_date']].drop_duplicates().itertuples(index=False):
        if nm in G.groups:
            h = G.get_group(nm); h = h[h.date < dt]
            if len(h): team.append((nm, dt, h.team.iloc[-1]))
    x = x.merge(pd.DataFrame(team, columns=['player', 'pt_date', 'team']), on=['player', 'pt_date'], how='left')
    x = x.merge(pinfo.rename(columns={'name': 'player'}), on='player', how='left').merge(ev[['event_id', 'home', 'away']], on='event_id', how='left')
    x['opp'] = np.where(x.team == x.home, x.away, x.home)
    hp = pg[pg.h.notna()]
    agg = hp.assign(hm=hp.h * hp['min']).groupby(['date', 'team', 'pos'])[['hm', 'min']].sum().reset_index()
    vals = {}
    for dt in sorted(x.pt_date.unique()):
        a = agg[agg.date < dt].groupby(['team', 'pos'])[['hm', 'min']].sum()
        for (t, p), r in a.iterrows(): vals[(dt, t, p)] = r.hm / r['min']
    x['opp_pos_h'] = [vals.get((d, o, p), np.nan) for d, o, p in zip(x.pt_date, x.opp, x.pos)]
    x['size_gap'] = x.h - x.opp_pos_h
    cov = float(x.size_gap.notna().mean()); x['size_gap'] = x.size_gap.fillna(0).clip(-6, 6)
    big = x.mkt.isin(['player_rebounds', 'player_blocks', 'player_points_rebounds', 'player_rebounds_assists'])
    x['x_size_reb'] = x.sgn * x.size_gap / 2 * big
    x['x_size_pts'] = x.sgn * x.size_gap / 2 * (x.mkt == 'player_points')
    x['x_size_all'] = x.sgn * x.size_gap / 2
    sets = {'F_size_reb_blk': ['x_size_reb'], 'F_size_pts': ['x_size_pts'], 'F_size_all': ['x_size_all'], 'F_size_split': ['x_size_reb', 'x_size_pts']}
    m = lambda t: {'reb_blk_gap>=+2in': (big.loc[t.index] & (t.size_gap >= 2)).values, 'reb_blk_gap<=-2in': (big.loc[t.index] & (t.size_gap <= -2)).values}
    r = run(x, sets, m)
    r['coverage'] = dict(rows=int(len(x)), with_size=cov, heights_on_disk=len(H), players_with_height=float(pinfo.h.notna().mean()),
                         rebound_block_rows=int(big.sum()), wingspan='not on disk')
    json.dump(r, open(f'{D}/phase2_size.json', 'w'), indent=1)
    print(r['coverage']); print(table(r))
    for blk in ('fixed', 'walk_forward'):
        for k in ('B1_recal', 'F_size_reb_blk'):
            mm = r[blk]['models'][k]; print(blk, k, {kk: v for kk, v in mm.items() if kk.startswith('reb_')})

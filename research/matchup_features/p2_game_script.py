"""Item 2: game script. Game spread/total = latest DraftKings pregame capture in data/game_lines.db (read-only) fetched before
the first prop forecast for that event (no look-ahead). (Kalshi ladder snapshots in pick_log were tried first and rejected: many
first snapshots are degenerate ~0/1 prices.)
NBA features: blowout risk (|expected margin|) x starter / x bench, team expected margin, total vs as-of league mean.
NHL: total vs as-of mean, team expected margin (puck-line ladder, crude)."""
import json, numpy as np, pandas as pd
from p2_core import prep, run, table
D = '/workspace/master-betting/research/matchup_features'

def game_lines(lg, shown):
    """Latest data/game_lines.db pregame capture (DraftKings via ESPN) fetched BEFORE the first prop forecast for the event.
    shown: Series event_id -> first shown_at (UTC). Returns event_id, date, away_margin (= home spread), total."""
    d = pd.read_pickle(f'{D}/scratch_game_lines.pkl'); d = d[d.sport == lg.upper()].copy()
    d['event_id'] = d.source_event_id.astype(str); d['fetched'] = pd.to_datetime(d.fetched_at, utc=True, format='ISO8601')
    d['cut'] = d.event_id.map(shown); d = d[d.cut.notna() & (d.fetched < d.cut)]
    d = d.sort_values('fetched').groupby(['event_id', 'market']).tail(1)
    g = d.pivot_table(index=['event_id', 'game_date'], columns='market', values='line').reset_index().rename(columns={'game_date': 'date', 'spread': 'away_margin'})
    return g

def lg_mean_asof(g, dates):
    return {dt: g[g.date < dt].total.mean() if (g.date < dt).any() else g.total.mean() for dt in dates}

if __name__ == '__main__':
    res = {}
    # ---- NBA
    ev = pd.read_pickle(f'{D}/scratch_events.pkl'); ev['event_id'] = ev.event_id.astype(str)
    pg = pd.read_pickle(f'{D}/scratch_player_games.pkl').sort_values(['name', 'date'])
    x0 = pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl'); sh = pd.to_datetime(x0.shown_at, utc=True, format='ISO8601').groupby(x0.event_id.astype(str)).min()
    gl = game_lines('nba', sh); gl = gl.merge(ev[['event_id', 'home', 'away']], on='event_id', how='left')
    x = prep(pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl')); x['event_id'] = x.event_id.astype(str)
    G = pg.groupby('name'); info = []
    for nm, dt in x[['player', 'pt_date']].drop_duplicates().itertuples(index=False):
        if nm not in G.groups: continue
        h = G.get_group(nm); h = h[h.date < dt]
        if len(h): info.append((nm, dt, h.team.iloc[-1], float(h.starter.values[-10:].mean())))
    x = x.merge(pd.DataFrame(info, columns=['player', 'pt_date', 'team', 'start_rate']), on=['player', 'pt_date'], how='left')
    x = x.merge(gl.drop(columns='date'), on='event_id', how='left')
    cov = float(x.total.notna().mean())
    x['team_margin'] = np.where(x.team == x.away, x.away_margin, -x.away_margin)
    lm = lg_mean_asof(gl, sorted(x.pt_date.unique())); x['total_dev'] = x.total - x.pt_date.map(lm)
    x['starter'] = (x.start_rate.fillna(0) > .5).astype(float)
    for c in ['team_margin', 'total_dev']: x[c] = x[c].fillna(0)
    x['absm'] = x.team_margin.abs(); s = x.sgn
    x['x_blow_st'] = s * x.absm / 10 * x.starter; x['x_blow_bn'] = s * x.absm / 10 * (1 - x.starter)
    x['x_fav'] = s * x.team_margin.clip(-15, 15) / 10; x['x_total'] = s * x.total_dev.clip(-20, 20) / 10
    sets = {'F_blowout': ['x_blow_st', 'x_blow_bn'], 'F_total': ['x_total'], 'F_fav': ['x_fav'], 'F_script_all': ['x_blow_st', 'x_blow_bn', 'x_fav', 'x_total']}
    masks = lambda t: {'starter_abs_margin>=10': ((t.absm >= 10) & (t.starter == 1)).values, 'total_dev>=+6': (t.total_dev >= 6).values, 'total_dev<=-6': (t.total_dev <= -6).values}
    r = run(x, sets, masks); r['coverage'] = dict(rows=int(len(x)), with_lines=cov, games_with_lines=int(gl.event_id.nunique()),
                                                  n_big_spread_starters=int(((x.absm >= 10) & (x.starter == 1)).sum()))
    res['nba'] = r; print('NBA', r['coverage']); print(table(r))
    # ---- NHL
    ng = pd.read_pickle(f'{D}/scratch_nhl_games.pkl').sort_values(['name', 'date'])
    y0 = pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl'); sh = pd.to_datetime(y0.shown_at, utc=True, format='ISO8601').groupby(y0.event_id.astype(str)).min()
    gl = game_lines('nhl', sh)
    y = prep(pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl')); y['event_id'] = y.event_id.astype(str)
    y = y.merge(gl.drop(columns='date'), on='event_id', how='left'); cov = float(y.total.notna().mean())
    lm = lg_mean_asof(gl, sorted(y.pt_date.unique())); y['total_dev'] = (y.total - y.pt_date.map(lm)).fillna(0)
    y['x_total'] = y.sgn * y.total_dev.clip(-2, 2)
    r = run(y, {'F_total': ['x_total']}, lambda t: {'total_dev>=+0.3': (t.total_dev >= .3).values, 'total_dev<=-0.3': (t.total_dev <= -.3).values})
    r['coverage'] = dict(rows=int(len(y)), with_lines=cov, games_with_lines=int(gl.event_id.nunique()))
    r['note'] = 'NHL team-margin/blowout not tested: needs player team mapping to ESPN events (no home/away in pick slice); total only.'
    res['nhl'] = r; print('NHL', r['coverage']); print(table(r))
    json.dump(res, open(f'{D}/phase2_game_script.json', 'w'), indent=1)
    for lg in ('nba', 'nhl'):
        for blk in ('fixed', 'walk_forward'):
            for k in ('B1_recal', 'F_script_all' if lg == 'nba' else 'F_total'):
                m = res[lg][blk]['models'][k]; print(lg, blk, k, {kk: v for kk, v in m.items() if kk.startswith(('starter', 'total_dev'))})

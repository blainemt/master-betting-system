"""NBA matchup features, strictly as-of (only games with date < target date).
(a) DvP: opponent's allowed per-minute stat to the player's position group (G/F/C), shrunk to league, / league rate.
(b) Pace & rest/fatigue: projected game pace (mean of both teams' as-of poss/48) vs league; team rest days, B2B,
    3-in-4, opponent B2B, rest advantage, travel miles, time-zone shift, altitude (visitor at DEN/UTAH)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/workspace/master-betting')
from models.nba_situ.geo import CITY, HOME, miles
D = '/workspace/master-betting/research/matchup_features'
STAT = {'player_points': ['pts'], 'player_rebounds': ['reb'], 'player_assists': ['ast'], 'player_threes': ['tpm'],
        'player_points_rebounds_assists': ['pts', 'reb', 'ast'], 'player_points_rebounds': ['pts', 'reb'],
        'player_points_assists': ['pts', 'ast'], 'player_rebounds_assists': ['reb', 'ast'],
        'player_steals': ['stl'], 'player_blocks': ['blk']}
K_MIN = 400.0  # shrinkage pseudo-minutes toward league rate

def load():
    pg = pd.read_pickle(f'{D}/scratch_player_games.pkl')
    ev = pd.read_pickle(f'{D}/scratch_events.pkl')
    pg = pg[pg.date >= '2026-10-20'].copy()
    pg['pos'] = pg.pos.fillna('F')
    return pg, ev

def dvp_table(pg, dates):
    """For each target date: per (opp_team, pos) as-of shrunk allowed rate / league rate, for each base stat."""
    base = ['pts', 'reb', 'ast', 'tpm', 'stl', 'blk']
    agg = pg.groupby(['date', 'opp', 'pos'])[base + ['min']].sum().reset_index()  # stats allowed by 'opp'
    out = []
    for dt in dates:
        prior = agg[agg.date < dt]
        if prior.empty: continue
        lg = prior.groupby('pos')[base + ['min']].sum()
        t = prior.groupby(['opp', 'pos'])[base + ['min']].sum().reset_index()
        for s in base:
            lr = t.pos.map(lg[s] / lg['min'])
            t[s + '_r'] = ((t[s] + K_MIN * lr) / (t['min'] + K_MIN)) / lr
        t['date'] = dt
        t['lg_min'] = t.pos.map(lg['min'])
        for s in base: t[s + '_lg'] = t.pos.map(lg[s] / lg['min'])
        out.append(t)
    return pd.concat(out)

def team_games(pg, ev):
    tg = pg.groupby(['event_id', 'date', 'team', 'opp', 'home']).agg(fga=('fga', 'sum'), fta=('fta', 'sum'), oreb=('oreb', 'sum'),
                                                                     tov=('tov', 'sum'), mins=('min', 'sum')).reset_index()
    tg['poss'] = tg.fga + 0.44 * tg.fta - tg.oreb + tg.tov
    tg = tg.merge(tg[['event_id', 'team', 'poss']].rename(columns={'team': 'opp', 'poss': 'opp_poss'}), on=['event_id', 'opp'])
    tg['pace48'] = (tg.poss + tg.opp_poss) / 2 * 240.0 / tg.mins.clip(lower=240)
    return tg

def schedule(ev):
    """Full schedule (box or not) for rest/travel: every team appearance, from scoreboards (regular season)."""
    e = ev[(ev.date >= '2026-10-20')].copy()
    rows = []
    for r in e.itertuples():
        city = r.city if r.city in CITY else HOME.get(r.home)
        for team, opp, h in ((r.home, r.away, 1), (r.away, r.home, 0)):
            rows.append(dict(event_id=r.event_id, date=r.date, team=team, opp=opp, home=h, city=city))
    s = pd.DataFrame(rows).sort_values(['team', 'date'])
    s['d'] = pd.to_datetime(s.date)
    g = s.groupby('team')
    s['rest_days'] = (s.d - g.d.shift(1)).dt.days.sub(1).clip(upper=3).fillna(3)
    s['b2b'] = (s.rest_days == 0).astype(int)
    s['three_in_four'] = ((s.d - g.d.shift(2)).dt.days <= 3).astype(int)
    prev_city = g.city.shift(1)
    s['travel_mi'] = [miles(a, b) if isinstance(a, str) else 0.0 for a, b in zip(prev_city, s.city)]
    s['travel_mi'] = s.travel_mi.fillna(0.0)
    tz = s.city.map(lambda c: CITY.get(c, (0, 0, -6, 0))[2]); ptz = prev_city.map(lambda c: CITY.get(c, (0, 0, -6, 0))[2] if isinstance(c, str) else np.nan)
    s['tz_shift'] = (tz - ptz).fillna(0).abs()
    s['altitude_visitor'] = ((s.home == 0) & s.city.isin(['Denver', 'Salt Lake City', 'Mexico City'])).astype(int)
    return s

def build(rows):
    """rows: pick_log frame with event_id, player, market, selection, pt_date. Returns rows + feature columns."""
    pg, ev = load()
    sch = schedule(ev)
    tg = team_games(pg, ev)
    dates = sorted(rows.pt_date.unique())
    dvp = dvp_table(pg, dates)
    # player -> team/pos as of target date (last prior game)
    pg_s = pg.sort_values('date')
    r = rows.copy()
    r['mkt'] = r.market.str.replace('PROP:', '', regex=False)
    r['sgn'] = np.where(r.selection == 'over', 1.0, -1.0)
    info = []
    names = pg_s.groupby('name')
    for (nm, dt) in r[['player', 'pt_date']].drop_duplicates().itertuples(index=False):
        if nm not in names.groups: info.append((nm, dt, None, None, 0)); continue
        h = names.get_group(nm); h = h[h.date < dt]
        if h.empty: info.append((nm, dt, None, None, 0)); continue
        info.append((nm, dt, h.team.iloc[-1], h.pos.mode().iloc[0], len(h)))
    info = pd.DataFrame(info, columns=['player', 'pt_date', 'team', 'pos', 'n_prior'])
    r = r.merge(info, on=['player', 'pt_date'], how='left')
    # opponent via schedule for that event
    r['event_id'] = r.event_id.astype(str)
    sch['event_id'] = sch.event_id.astype(str)
    r = r.merge(sch[['event_id', 'team', 'opp', 'home', 'rest_days', 'b2b', 'three_in_four', 'travel_mi', 'tz_shift', 'altitude_visitor']],
                on=['event_id', 'team'], how='left')
    o = sch[['event_id', 'team', 'rest_days', 'b2b']].rename(columns={'team': 'opp', 'rest_days': 'opp_rest', 'b2b': 'opp_b2b'})
    r = r.merge(o, on=['event_id', 'opp'], how='left')
    r['rest_adv'] = r.rest_days - r.opp_rest
    # DvP log-ratio for the market's stat (minutes-weighted combo of league rates)
    dv = dvp.set_index(['date', 'opp', 'pos'])
    vals = []
    for row in r[['pt_date', 'opp', 'pos', 'mkt']].itertuples(index=False):
        key = (row.pt_date, row.opp, row.pos)
        if row.mkt not in STAT or key not in dv.index: vals.append(np.nan); continue
        t = dv.loc[key]; ss = STAT[row.mkt]
        num = sum(t[s + '_r'] * t[s + '_lg'] for s in ss); den = sum(t[s + '_lg'] for s in ss)
        vals.append(np.log(num / den))
    r['dvp_log'] = vals
    # projected game pace: as-of mean pace48 of both teams, shrunk (10 game pseudo) vs league as-of
    pace = []
    for dt in dates:
        p = tg[tg.date < dt]
        if p.empty: continue
        lg = p.pace48.mean()
        t = p.groupby('team').pace48.agg(['sum', 'count'])
        t['pace'] = (t['sum'] + 10 * lg) / (t['count'] + 10)
        t['lg'] = lg; t['date'] = dt
        pace.append(t.reset_index()[['date', 'team', 'pace', 'lg']])
    pace = pd.concat(pace)
    r = r.merge(pace.rename(columns={'date': 'pt_date', 'pace': 'tpace'}), on=['pt_date', 'team'], how='left')
    r = r.merge(pace.rename(columns={'date': 'pt_date', 'team': 'opp', 'pace': 'opace'})[['pt_date', 'opp', 'opace']], on=['pt_date', 'opp'], how='left')
    r['pace_log'] = np.log((r.tpace + r.opace) / 2 / r.lg)
    return r

if __name__ == '__main__':
    d = pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl')  # NBA Dabble slice of /tmp/calib_df.pkl from research/calibration/calib_2026-12-08.py
    x = d[(d.league == 'nba') & (d.venue == 'Dabble') & d.model_prob.notna()].copy()
    f = build(x)
    f.to_pickle(f'{D}/scratch_features.pkl')
    print(len(x), len(f))
    for c in ['team', 'opp', 'dvp_log', 'pace_log', 'rest_days', 'travel_mi']:
        print(c, 'coverage', round(f[c].notna().mean(), 3))
    print(f[['dvp_log', 'pace_log', 'rest_days', 'b2b', 'three_in_four', 'opp_b2b', 'rest_adv', 'travel_mi', 'tz_shift', 'altitude_visitor']].describe().T.round(3))

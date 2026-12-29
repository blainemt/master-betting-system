"""Granular NBA situational features. Every feature is as-of: computed only from games
strictly before the target game's ET date (schedule facts of the target game itself --
venue, opponent, tip time, national TV, rest -- are known in advance). Features flagged
CLOSE_KNOWN use the target game's actual participation (who played) as a proxy for
news public by the closing quote (inactives/starters ~30 min pre-tip); they are labelled
and reported separately. Definitions: research/nba_factors/FEATURES.md.

python3 -m models.nba_situ.features  -> data/nba_factors/player_features.pkl
"""
import json, glob
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from .geo import CITY, HOME, TEAMS, miles

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT/'data/raw'
OUT = ROOT/'data/nba_factors'
ET = ZoneInfo('America/New_York')
NATIONAL = ('ESPN', 'TNT', 'ABC', 'NBA TV', 'Prime Video', 'NBC', 'Peacock', 'truTV')
CLOSE_KNOWN = ['vacated_min', 'vacated_same_pos', 'opp_vacated_min', 'starter_now']


def season_of(day):
    y, m = int(day[:4]), int(day[5:7])
    return y - int(m < 7)


def et(ts):
    return datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone(ET)


# ---------------------------------------------------------------- schedule
def schedule():
    rows = []; seen = set()
    for f in sorted(glob.glob(str(RAW/'nba_v2/scoreboard/*.json'))):
        for e in json.loads(Path(f).read_text()).get('events', []):
            if e.get('season', {}).get('type') != 2: continue
            c = e['competitions'][0]; cs = c.get('competitors', [])
            if len(cs) != 2 or not c.get('status', {}).get('type', {}).get('completed'): continue
            gid = str(e['id'])
            if gid in seen: continue
            ab = [x['team']['abbreviation'] for x in cs]
            if not all(a in TEAMS for a in ab): continue
            seen.add(gid)
            city = (c.get('venue') or {}).get('address', {}).get('city')
            neutral = bool(c.get('neutralSite'))
            nat = any((b.get('market') == 'national') and any(any(n in nm for n in NATIONAL) for nm in b.get('names', [])) for b in c.get('broadcasts', []))
            t = et(e['date']); periods = max(len(x.get('linescores', []) or []) for x in cs)
            for x, o in ((cs[0], cs[1]), (cs[1], cs[0])):
                try: pts, opts = float(x['score']), float(o['score'])
                except (KeyError, ValueError): pts = opts = np.nan
                team = x['team']['abbreviation']
                rows.append(dict(gid=gid, date=t.date().isoformat(), tip_et_hour=t.hour + t.minute/60, team=team, opp=o['team']['abbreviation'],
                                 home=0 if neutral else int(x.get('homeAway') == 'home'), neutral=int(neutral),
                                 city=city if city in CITY else HOME[[y['team']['abbreviation'] for y in cs if y.get('homeAway') == 'home'][0]],
                                 national=int(nat), periods=periods, pts=pts, opp_pts=opts))
    s = pd.DataFrame(rows).sort_values(['team', 'date', 'gid']).reset_index(drop=True)
    s['season'] = s.date.map(season_of)
    s['margin'] = s.pts - s.opp_pts
    g = s.groupby(['team', 'season'], sort=False)
    d = pd.to_datetime(s.date)
    s['prev_date'] = g.date.shift(1); s['prev_city'] = g.city.shift(1); s['prev_periods'] = g.periods.shift(1)
    s['prev_home'] = g.home.shift(1)
    s['rest_days'] = (d - pd.to_datetime(s.prev_date)).dt.days - 1          # full days off; 0 = back-to-back
    s['b2b'] = (s.rest_days == 0).astype(int)
    def window(days, n):
        out = []
        for _, gg in s.groupby(['team', 'season'], sort=False):
            dd = pd.to_datetime(gg.date).values
            for i in range(len(dd)):
                lo = dd[i] - np.timedelta64(days - 1, 'D')
                out.append(int(((dd[:i+1] >= lo)).sum() >= n))
        return out
    s = s.sort_values(['team', 'season', 'date', 'gid']).reset_index(drop=True)
    s['three_in_four'] = window(4, 3); s['four_in_six'] = window(6, 4); s['five_in_eight'] = window(8, 5)
    s['games_last7'] = 0
    out = []
    for _, gg in s.groupby(['team', 'season'], sort=False):
        dd = pd.to_datetime(gg.date).values
        out += [int(((dd[:i] >= dd[i] - np.timedelta64(7, 'D'))).sum()) for i in range(len(dd))]
    s['games_last7'] = out
    s['travel_miles'] = [miles(a, b) if isinstance(a, str) else np.nan for a, b in zip(s.prev_city, s.city)]
    tz = s.city.map(lambda c: CITY[c][2]); ptz = s.prev_city.map(lambda c: CITY[c][2] if isinstance(c, str) else np.nan)
    s['tz_shift'] = tz - ptz                                              # +: travelled east (clock later)
    s['tz_abs'] = s.tz_shift.abs()
    s['altitude_game'] = s.city.isin(['Denver', 'Salt Lake City', 'Mexico City']).astype(int)
    s['altitude_visitor'] = ((s.altitude_game == 1) & (s.home == 0)).astype(int)
    s['altitude_second_night'] = ((s.b2b == 1) & s.prev_city.isin(['Denver', 'Salt Lake City']) & (s.city != s.prev_city)).astype(int)
    s['day_after_ot'] = ((s.b2b == 1) & (s.prev_periods > 4)).astype(int)
    s['prev_ot'] = (s.prev_periods > 4).astype(int)
    # road trip: consecutive non-home games including this one
    trip = []; first_home_after = []
    for _, gg in s.groupby(['team', 'season'], sort=False):
        n = 0; last = 0
        for h in gg.home:
            if h == 1:
                first_home_after.append(last); n = 0; last = 0; trip.append(0)
            else:
                n += 1; trip.append(n); last = n; first_home_after.append(0)
    s['trip_game_no'] = trip                                               # 1..k on a road trip, 0 at home
    s['home_after_trip_len'] = first_home_after                            # >0 only on first home game after a trip of that length
    # body clock: tip hour in the team's previous-venue zone
    s['tip_body_hour'] = s.tip_et_hour + (ptz.fillna(tz) - (-5))
    s['early_tip'] = (s.tip_et_hour < 16).astype(int)
    # opponent schedule facts
    o = s[['gid', 'team', 'rest_days', 'b2b', 'three_in_four', 'travel_miles', 'trip_game_no', 'day_after_ot', 'altitude_second_night']].rename(columns=lambda c: 'opp_' + c if c not in ('gid',) else c)
    s = s.merge(o, left_on=['gid', 'opp'], right_on=['gid', 'opp_team'], how='left').drop(columns=['opp_team'])
    s['rest_adv'] = s.rest_days.clip(upper=3) - s.opp_rest_days.clip(upper=3)
    return s


# ---------------------------------------------------------------- box
def mins(v):
    try:
        a = str(v).split(':'); return float(a[0]) + (float(a[1])/60 if len(a) > 1 else 0)
    except ValueError:
        return 0.


def pair(v):
    try:
        a, b = str(v).split('-'); return float(a), float(b)
    except ValueError:
        return 0., 0.


def box():
    rows = []; seen = set()
    for folder in ('nba_v2/box', 'nba_box'):
        for f in sorted(glob.glob(str(RAW/folder/'*.json'))):
            d = json.loads(Path(f).read_text()); gid = str(d['id'])
            if gid in seen: continue
            seen.add(gid)
            for t in d.get('players', []):
                team = t.get('team', {}).get('abbreviation')
                for st in t.get('statistics', [])[:1]:
                    keys = st.get('keys', [])
                    for a in st.get('athletes', []):
                        pid = a.get('athlete', {}).get('id')
                        if not pid: continue
                        v = dict(zip(keys, a.get('stats', [])))
                        fgm, fga = pair(v.get('fieldGoalsMade-fieldGoalsAttempted')); tpm, tpa = pair(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted'))
                        ftm, fta = pair(v.get('freeThrowsMade-freeThrowsAttempted'))
                        def n(k):
                            try: return float(str(v.get(k, 0)).replace('+', ''))
                            except ValueError: return 0.
                        rows.append(dict(gid=gid, pid=str(pid), team=team, starter=int(bool(a.get('starter'))), dnp=int(bool(a.get('didNotPlay')) or not v),
                                         pos=a.get('athlete', {}).get('position', {}).get('abbreviation', ''), min=mins(v.get('minutes', 0)) if v else 0.,
                                         pts=n('points'), reb=n('rebounds'), ast=n('assists'), tov=n('turnovers'), stl=n('steals'), blk=n('blocks'),
                                         oreb=n('offensiveRebounds'), dreb=n('defensiveRebounds'), pf=n('fouls'), pm=n('plusMinus'),
                                         fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta))
    b = pd.DataFrame(rows)
    b['posg'] = b.pos.map(lambda p: 'C' if 'C' in p else ('G' if 'G' in p else ('F' if 'F' in p else None)))
    return b


# ---------------------------------------------------------------- pbp
def clock(v):
    try:
        if ':' in v:
            m, s = v.split(':'); return int(m)*60 + float(s)
        return float(v)
    except (ValueError, AttributeError):
        return None


def pbp_game(plays, home_is_first=None):
    """plays: list of (period, clock_str, home, away). Returns per-side dict (home/away)."""
    seq = []
    for p, c, h, a in plays:
        r = clock(c)
        if p is None or r is None or h is None or a is None: continue
        plen = 720 if p <= 4 else 300
        start = 2880 + (p-5)*300 if p > 4 else (p-1)*720
        seq.append((start + plen - r, p, float(h), float(a)))
    if len(seq) < 50: return None
    seq.sort(key=lambda x: x[0])
    out = {s: dict(max_deficit=0., secs_trail10=0., secs_lead10=0., garbage_secs=0.) for s in ('home', 'away')}
    q3 = None
    for (t0, p, h, a), (t1, *_ ) in zip(seq, seq[1:] + [(seq[-1][0], 0, 0, 0)]):
        dt = max(0., t1 - t0); m = h - a
        out['home']['max_deficit'] = max(out['home']['max_deficit'], -m); out['away']['max_deficit'] = max(out['away']['max_deficit'], m)
        if m <= -10: out['home']['secs_trail10'] += dt; out['away']['secs_lead10'] += dt
        if m >= 10: out['away']['secs_trail10'] += dt; out['home']['secs_lead10'] += dt
        if p >= 4 and abs(m) >= 20: out['home']['garbage_secs'] += dt; out['away']['garbage_secs'] += dt
        if p <= 3: q3 = m
    out['home']['margin_q3'] = q3; out['away']['margin_q3'] = -q3 if q3 is not None else None
    return out


def pbp():
    rows = []
    files = {Path(f).stem: f for f in glob.glob(str(RAW/'nba_v2/summary/*.json'))}
    slim = {Path(f).stem: f for f in glob.glob(str(OUT/'summary_slim/*.json'))}
    cache = OUT/'pbp_team.pkl'; ocache = OUT/'officials.pkl'; off_rows = []
    if cache.exists() and ocache.exists():
        old = pd.read_pickle(cache); oldo = pd.read_pickle(ocache); done = set(oldo.gid)
    else:
        old = pd.DataFrame(); oldo = pd.DataFrame(); done = set()
    for gid, f in list(files.items()) + [(k, v) for k, v in slim.items() if k not in files]:
        if gid in done: continue
        d = json.loads(Path(f).read_text())
        if 'header' in d:
            comp = d['header']['competitions'][0]
            plays = [(p.get('period', {}).get('number'), p.get('clock', {}).get('displayValue'), p.get('homeScore'), p.get('awayScore')) for p in d.get('plays', [])]
            cs = comp.get('competitors', []); offs = ((d.get('gameInfo') or {}).get('officials')) or []
        else:
            plays = [(p['p'], p['c'], p['h'], p['a']) for p in d.get('plays', [])]
            cs = d.get('competitors', []); offs = d.get('officials') or []
        names = [o.get('displayName') or o.get('fullName') for o in offs if isinstance(o, dict)]
        off_rows.append(dict(gid=gid, officials=[n for n in names if n]))
        r = pbp_game(plays)
        if r is None: continue
        for c in cs:
            side = c.get('homeAway'); ab = c.get('abbr') or c.get('team', {}).get('abbreviation')
            if side in r: rows.append(dict(gid=gid, team=ab, **r[side]))
    new = pd.DataFrame(rows)
    allp = pd.concat([old, new], ignore_index=True) if len(old) else new
    OUT.mkdir(parents=True, exist_ok=True); allp.to_pickle(cache)
    allo = pd.concat([oldo, pd.DataFrame(off_rows)], ignore_index=True) if len(oldo) else pd.DataFrame(off_rows)
    allo.to_pickle(ocache)
    return allp


# ---------------------------------------------------------------- as-of helpers
def asof(df, by, col, hl, k=0., prior=None, minp=1):
    """EWMA over strictly earlier rows of the group, shrunk toward `prior` with pseudo-count k."""
    s = df.groupby(by, sort=False)[col]
    m = s.transform(lambda x: x.shift(1).ewm(halflife=hl, adjust=True, ignore_na=True).mean())
    n = s.transform(lambda x: x.shift(1).notna().cumsum())
    if prior is None or k == 0:
        return m.where(n >= minp)
    pr = prior if np.isscalar(prior) else prior
    neff = np.minimum(n, 2*hl)
    return ((neff*m.fillna(0) + k*pr)/(neff + k))


def build():
    s = schedule(); b = box(); p = pbp()
    # athletes
    ath = {}
    for f in glob.glob(str(OUT/'athletes/*.json')):
        a = json.loads(Path(f).read_text()); ath[str(a.get('id'))] = a
    b['height'] = b.pid.map(lambda i: (ath.get(i) or {}).get('height'))
    b['weight'] = b.pid.map(lambda i: (ath.get(i) or {}).get('weight'))
    b['dob'] = b.pid.map(lambda i: (ath.get(i) or {}).get('dateOfBirth'))
    b = b.merge(s[['gid', 'team', 'date', 'season', 'opp', 'home', 'margin']], on=['gid', 'team'], how='inner')
    played = b[(b['min'] > 0)].copy()
    # ------------- team-game totals
    tg = played.groupby(['gid', 'team']).agg(pts=('pts', 'sum'), fga=('fga', 'sum'), fgm=('fgm', 'sum'), tpa=('tpa', 'sum'), tpm=('tpm', 'sum'), fta=('fta', 'sum'),
                                              oreb=('oreb', 'sum'), dreb=('dreb', 'sum'), tov=('tov', 'sum'), ast=('ast', 'sum'), blk=('blk', 'sum'), stl=('stl', 'sum'), pf=('pf', 'sum'),
                                              tmin=('min', 'sum')).reset_index()
    bench = played[played.starter == 0].groupby(['gid', 'team']).agg(bench_min=('min', 'sum'), bench_pm=('pm', 'sum'), bench_pts=('pts', 'sum')).reset_index()
    startm = played[played.starter == 1].groupby(['gid', 'team']).agg(starter_min=('min', 'sum')).reset_index()
    rot = played.groupby(['gid', 'team'])['min'].apply(lambda m: pd.Series({'rot10': (m >= 10).sum(), 'top8share': np.sort(m.values)[::-1][:8].sum()/max(m.sum(), 1)})).unstack().reset_index()
    hgt = played.dropna(subset=['height']).assign(hm=lambda x: x.height*x['min']).groupby(['gid', 'team']).agg(hm=('hm', 'sum'), m=('min', 'sum')).reset_index()
    hgt['team_height'] = hgt.hm/hgt.m
    posh = played.dropna(subset=['height', 'posg']).assign(hm=lambda x: x.height*x['min']).groupby(['gid', 'team', 'posg']).agg(hm=('hm', 'sum'), m=('min', 'sum')).reset_index()
    posh['pos_height'] = posh.hm/posh.m
    tg = tg.merge(bench, on=['gid', 'team'], how='left').merge(startm, on=['gid', 'team'], how='left').merge(rot, on=['gid', 'team'], how='left').merge(hgt[['gid', 'team', 'team_height']], on=['gid', 'team'], how='left')
    tg = tg.merge(s, on=['gid', 'team'], how='inner', suffixes=('_box', ''))
    tg['poss'] = tg.fga + .44*tg.fta - tg.oreb + tg.tov
    opp = tg[['gid', 'team', 'poss', 'pts_box', 'fga', 'fgm', 'tpa', 'fta', 'oreb', 'dreb', 'tov', 'ast', 'blk', 'stl', 'team_height']].rename(columns=lambda c: 'o_' + c if c != 'gid' else c)
    tg = tg.merge(opp, left_on=['gid', 'opp'], right_on=['gid', 'o_team'], how='left')
    tg = tg.merge(p, on=['gid', 'team'], how='left')
    P = (tg.poss + tg.o_poss)/2
    tg['pace'] = P*48*5/tg.tmin.clip(lower=200)*1.0
    tg['def_rtg'] = 100*tg.o_pts_box/P
    tg['net_rtg'] = 100*(tg.pts_box - tg.o_pts_box)/P
    tg['opp3pa_rate'] = 100*tg.o_tpa/P
    tg['blk_rate'] = tg.blk/tg.o_fga.clip(lower=1)
    tg['dreb_pct'] = tg.dreb/(tg.dreb + tg.o_oreb).clip(lower=1)
    tg['oreb_pct'] = tg.oreb/(tg.oreb + tg.o_dreb).clip(lower=1)
    tg['opp_ast_per_fgm'] = tg.o_ast/tg.o_fgm.clip(lower=1)
    tg['tov_forced'] = 100*tg.o_tov/P
    tg['fta_allowed'] = 100*tg.o_fta/P
    tg['fta_drawn'] = 100*tg.fta/P
    tg['bench_share'] = tg.bench_min/tg.tmin.clip(lower=1)
    tg['bench_pm48'] = 48*tg.bench_pm/tg.bench_min.clip(lower=1)
    tg['blowout_game'] = (tg.margin.abs() >= 20).astype(float)
    tg['close_game'] = (tg.margin.abs() <= 5).astype(float)
    tg['trailed10'] = (tg.max_deficit >= 10).astype(float).where(tg.max_deficit.notna())
    tg['comeback'] = np.where(tg.max_deficit >= 10, ((tg.margin > 0)).astype(float), np.nan)
    tg['blown_lead'] = np.where(tg.secs_lead10 > 0, (tg.margin < 0).astype(float), np.nan)
    tg['garbage_game'] = (tg.garbage_secs >= 240).astype(float).where(tg.garbage_secs.notna())
    tg['q4_trail_starter_min'] = np.where(tg.margin_q3 <= -12, tg.starter_min, np.nan)
    tg['q4_close_starter_min'] = np.where(tg.margin_q3.abs() <= 6, tg.starter_min, np.nan)
    tg['q4_lead_starter_min'] = np.where(tg.margin_q3 >= 12, tg.starter_min, np.nan)
    tg = tg.sort_values(['team', 'date', 'gid']).reset_index(drop=True)
    traits = {}
    # season-spanning EWMAs (team identity persists; halflife in games)
    for c, hl, k in [('pace', 15, 5), ('def_rtg', 15, 5), ('net_rtg', 20, 10), ('opp3pa_rate', 15, 5), ('blk_rate', 15, 5), ('dreb_pct', 15, 5), ('oreb_pct', 15, 5),
                     ('opp_ast_per_fgm', 15, 5), ('tov_forced', 15, 5), ('fta_allowed', 15, 5), ('fta_drawn', 15, 5), ('bench_share', 15, 5), ('bench_pm48', 20, 10),
                     ('rot10', 10, 5), ('top8share', 10, 5), ('team_height', 5, 0), ('blowout_game', 30, 10), ('garbage_game', 30, 10), ('trailed10', 30, 10)]:
        lg = tg[c].mean() if k else None
        traits['t_' + c] = asof(tg, 'team', c, hl, k, lg)
    # conditional traits (only rows where condition held contribute): comeback | trailed 10+
    for c, k in [('comeback', 15), ('blown_lead', 15), ('q4_trail_starter_min', 8), ('q4_close_starter_min', 8), ('q4_lead_starter_min', 8)]:
        lg = tg[c].mean()
        g = tg.groupby('team', sort=False)[c]
        num = g.transform(lambda x: x.shift(1).fillna(0).cumsum()); den = g.transform(lambda x: x.shift(1).notna().cumsum())
        traits['t_' + c] = (num + k*lg)/(den + k)
    tg = pd.concat([tg, pd.DataFrame(traits)], axis=1)
    tg['t_pull_when_trailing'] = tg.t_q4_close_starter_min - tg.t_q4_trail_starter_min     # coach sits starters when trailing big
    tg['t_pull_when_leading'] = tg.t_q4_close_starter_min - tg.t_q4_lead_starter_min
    tcols = [c for c in tg.columns if c.startswith('t_')]
    team_asof = tg[['gid', 'team'] + tcols]
    opp_asof = team_asof.rename(columns=lambda c: 'o' + c if c.startswith('t_') else c)
    # opponent position-group height (as-of last 5 games of that team)
    posh = posh.merge(s[['gid', 'team', 'date']], on=['gid', 'team']).sort_values(['team', 'posg', 'date'])
    posh['pos_height_asof'] = posh.groupby(['team', 'posg'], sort=False).pos_height.transform(lambda x: x.shift(1).ewm(halflife=5).mean())
    # DVP by position group and archetype: allowed per-36 relative to league, as-of
    pl = played.copy()
    pl = pl.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    # player archetype from expanding prior per-36 (>=200 prior minutes)
    gp = pl.groupby('pid', sort=False)
    cum = {c: gp[c].transform(lambda x: x.shift(1).fillna(0).cumsum()) for c in ('min', 'tpa', 'fga', 'ast', 'reb', 'tpm', 'fta', 'ftm', 'pf', 'pts')}
    m36 = 36/cum['min'].clip(lower=1)
    tpa_share = cum['tpa']/cum['fga'].clip(lower=1)
    arche = np.select([cum['min'] < 200, (pl.posg == 'C') | ((cum['reb']*m36 >= 10) & (tpa_share < .2)), cum['ast']*m36 >= 6.5, tpa_share >= .45],
                      ['unknown', 'big', 'creator', 'shooter'], 'slasher')
    pl['arch'] = arche
    pl['p_tpa_share'] = tpa_share.where(cum['min'] >= 200)
    pl['p_pf36'] = ((cum['pf'] + 3.0*50)/(cum['min'] + 50*36)*36)          # shrunk to ~3 PF/36 with 50 games of padding
    lg3 = (pl.tpm.sum()/pl.tpa.sum())
    pl['p_3p_long'] = (cum['tpm'] + 242*lg3)/(cum['tpa'] + 242)
    r10 = {c: gp[c].transform(lambda x: x.shift(1).rolling(10, min_periods=8).sum()) for c in ('tpm', 'tpa')}
    pl['p_3pa10'] = r10['tpa']/10; pl['p_3p10'] = r10['tpm']/r10['tpa'].where(r10['tpa'] >= 20)
    pl['p_3pa30'] = gp['tpa'].transform(lambda x: x.shift(1).rolling(30, min_periods=15).mean())
    pl['three_luck'] = pl.p_3p10 - pl.p_3p_long
    pl['three_vol_ratio'] = pl.p_3pa10/pl.p_3pa30.clip(lower=.5)
    ftl = (cum['ftm'] + 100*.78)/(cum['fta'] + 100)
    pl['p_ft_long'] = ftl
    # allowed by archetype/posgroup: per defending team-game, sum stat per minute for opposing players
    for key in ('posg', 'arch'):
        a = pl.groupby(['gid', 'opp', key]).agg(min=('min', 'sum'), pts=('pts', 'sum'), reb=('reb', 'sum'), ast=('ast', 'sum'), tpm=('tpm', 'sum')).reset_index()
        a = a.merge(s[['gid', 'team', 'date']].rename(columns={'team': 'opp'}), on=['gid', 'opp']).sort_values(['opp', key, 'date'])
        for st in ('pts', 'reb', 'ast', 'tpm'):
            a['r'] = a[st]/a['min'].clip(lower=1)
            lgr = a.groupby(key)['r'].transform('mean')
            a[f'dvp_{key}_{st}'] = (asof(a, ['opp', key], 'r', 15, 5, lgr)/lgr)
        pl = pl.merge(a[['gid', 'opp', key] + [f'dvp_{key}_{st}' for st in ('pts', 'reb', 'ast', 'tpm')]], on=['gid', 'opp', key], how='left')
    pl = pl.merge(team_asof, on=['gid', 'team'], how='left').merge(opp_asof.rename(columns={'team': 'opp'}), on=['gid', 'opp'], how='left')
    pl = pl.merge(posh[['gid', 'team', 'posg', 'pos_height_asof']].rename(columns={'team': 'opp', 'pos_height_asof': 'opp_pos_height'}), on=['gid', 'opp', 'posg'], how='left')
    pl['height_delta_pos'] = pl.height - pl.opp_pos_height
    pl['team_height_delta'] = pl.t_team_height - pl.ot_team_height
    pl = pl.merge(s.drop(columns=['pts', 'opp_pts', 'margin', 'season', 'date', 'opp', 'home']), on=['gid', 'team'], how='left')
    # ---------- player load / availability (uses full team schedule incl. games the player missed)
    full = b.sort_values(['pid', 'date', 'gid'])
    pl = pl.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    gp = pl.groupby('pid', sort=False)
    pl['prev_min'] = gp['min'].shift(1)
    pl['min_ewm10'] = gp['min'].transform(lambda x: x.shift(1).ewm(halflife=5).mean())
    pl['n_prior'] = gp.cumcount()
    dd = pd.to_datetime(pl.date)
    load7 = []; days_since = []
    for _, g in pl.groupby('pid', sort=False):
        d_ = pd.to_datetime(g.date).values; m_ = g['min'].values
        for i in range(len(d_)):
            w = (d_[:i] >= d_[i] - np.timedelta64(7, 'D'))
            load7.append(m_[:i][w].sum())
            days_since.append((d_[i] - d_[i-1]).astype('timedelta64[D]').astype(int) if i else np.nan)
    pl['min_last7'] = load7; pl['player_days_since'] = days_since
    # missed team games before this one (same team, same season)
    s_idx = s[['gid', 'team', 'season']].copy(); s_idx['tgi'] = s.sort_values(['team', 'season', 'date', 'gid']).groupby(['team', 'season']).cumcount()
    pl = pl.merge(s_idx, on=['gid', 'team', 'season'], how='left')
    gpt = pl.groupby(['pid', 'team', 'season'], sort=False)
    pl['missed_before'] = (pl.tgi - gpt.tgi.shift(1) - 1)
    pl['first_back'] = ((pl.missed_before >= 3) & (gpt.cumcount() >= 3)).astype(int)
    pl['games_since_return'] = np.nan
    # blowout minutes sensitivity (player-specific, shrunk to the starter/bench-tier mean)
    pl['blow'] = pl.margin.abs() >= 20; pl['close'] = pl.margin.abs() <= 8
    gp = pl.groupby('pid', sort=False)
    bm = gp.apply(lambda g: (g['min'].where(g.blow)).shift(1).expanding().mean(), include_groups=False).reset_index(level=0, drop=True)
    bn = gp.apply(lambda g: g.blow.shift(1).fillna(False).cumsum(), include_groups=False).reset_index(level=0, drop=True)
    cm = gp.apply(lambda g: (g['min'].where(g.close)).shift(1).expanding().mean(), include_groups=False).reset_index(level=0, drop=True)
    raw = (bm - cm)
    tier = np.where(pl.min_ewm10 >= 28, -6.0, np.where(pl.min_ewm10 >= 18, -1.5, 2.0))   # fixed prior means (min), documented
    pl['blowout_sens'] = (bn.fillna(0)*raw.fillna(0) + 5*tier)/(bn.fillna(0) + 5)
    # revenge: >=20 prior games for the current opponent
    hist = pl[['pid', 'team', 'date']].copy()
    rv = []
    for pid, g in pl.groupby('pid', sort=False):
        cnt = {}
        for t, o in zip(g.team, g.opp):
            rv.append(int(cnt.get(o, 0) >= 20 and o != t)); cnt[t] = cnt.get(t, 0) + 1
    pl['revenge'] = rv
    # age
    pl['age'] = (pd.to_datetime(pl.date) - pd.to_datetime(pl.dob.str[:10], errors='coerce')).dt.days/365.25
    # player-specific splits with shrinkage (per-minute pts at home minus away; on b2b minus rest)
    for st in ('pts', 'reb', 'ast', 'tpm'):
        pl['_r'] = pl[st]/pl['min'].clip(lower=1)
        g = pl.groupby('pid', sort=False)
        base = g['_r'].transform(lambda x: x.shift(1).expanding().mean())
        for flag, name, k in ((pl.home == 1, 'home', 25), (pl.b2b == 1, 'b2b', 15)):
            num = (pl['_r'].where(flag) - base).groupby(pl.pid).transform(lambda x: x.shift(1).fillna(0).cumsum())
            den = flag.astype(float).groupby(pl.pid).transform(lambda x: x.shift(1).fillna(0).cumsum())
            pl[f'split_{name}_{st}'] = (num/(den + k))/base.clip(lower=.01)
    pl = pl.drop(columns=['_r', 'blow', 'close'])
    # ---------- CLOSE_KNOWN: absent rotation players in THIS game
    allp = b.sort_values(['pid', 'date', 'gid']).copy()
    allp['m'] = allp['min']
    tgm = allp.pivot_table(index=['team', 'date', 'gid'], columns='pid', values='m', aggfunc='sum')
    vac = []
    for team, g in tgm.groupby(level=0):
        g = g.droplevel(0).sort_index().fillna(0)
        ew = g.shift(1).ewm(halflife=5).mean(); played5 = (g.shift(1) > 0).rolling(5, min_periods=3).sum()
        rotm = (ew >= 18) & (played5 >= 3)
        absent = rotm & (g == 0)
        vm = (ew.where(absent, 0)).sum(axis=1)
        for (date, gid), v in vm.items(): vac.append(dict(team=team, gid=gid, vacated_min=v))
    vac = pd.DataFrame(vac)
    pl = pl.merge(vac, on=['team', 'gid'], how='left').merge(vac.rename(columns={'team': 'opp', 'vacated_min': 'opp_vacated_min'}), on=['opp', 'gid'], how='left')
    pl['starter_now'] = pl.starter
    pl['star'] = (pl.min_ewm10 >= 32).astype(int)
    pl['vacated_same_pos'] = np.nan
    pl = addendum(pl, tg, b, s)
    OUT.mkdir(parents=True, exist_ok=True)
    pl.to_pickle(OUT/'player_features.pkl'); tg.to_pickle(OUT/'team_games.pkl')
    return pl, tg


def addendum(pl, tg, b, s):
    """Addendum A features: as-of referee crew whistle index, arena assist index, rebound channel ratio."""
    # --- crew index
    off = pd.read_pickle(OUT/'officials.pkl').drop_duplicates('gid')
    g1 = tg.drop_duplicates('gid')[['gid', 'date', 'season']].copy()
    pf = tg.groupby('gid').agg(pf=('pf', 'sum'), poss=('poss', 'sum')).reset_index()
    g1 = g1.merge(pf, on='gid').merge(off, on='gid', how='left').sort_values(['date', 'gid']).reset_index(drop=True)
    g1['w'] = 100*g1.pf/g1.poss.clip(lower=1)
    tot = {}; crew = []; lsum = 0.; ln = 0; pending = []; cur = None
    for r in g1.itertuples():
        if r.date != cur:       # commit previous dates' games only (strictly earlier)
            for names, w in pending:
                for n in names:
                    a = tot.setdefault(n, [0., 0]); a[0] += w; a[1] += 1
                lsum += w*1; ln += 1
            pending = []; cur = r.date
        L = lsum/ln if ln else np.nan
        names = r.officials if isinstance(r.officials, list) else []
        idx = [((tot[n][0] + 30*L)/(tot[n][1] + 30) - L) for n in names if n in tot and tot[n][1] >= 1]
        crew.append(np.mean(idx) if len(idx) >= 2 else np.nan)
        if np.isfinite(r.w) and names: pending.append((names, r.w))
    g1['crew_index'] = crew
    sd = g1.loc[g1.season == 2023, 'crew_index'].std()
    g1['crew_z'] = g1.crew_index/sd
    pl = pl.merge(g1[['gid', 'crew_index', 'crew_z']], on='gid', how='left')
    # player FTA/FGA as-of
    pl = pl.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    gp = pl.groupby('pid', sort=False)
    cf = {c: gp[c].transform(lambda x: x.shift(1).fillna(0).cumsum()) for c in ('fta', 'fga', 'min')}
    pl['p_fta_rate'] = (cf['fta']/cf['fga'].clip(lower=1)).where(cf['min'] >= 200)
    pl['crew_x_fta'] = pl.crew_z*pl.p_fta_rate
    # --- arena assist index: residual of team AST/FGM at arena vs team's own earlier mean
    t = tg[['gid', 'team', 'date', 'ast', 'fgm', 'city', 'home', 'opp', 'neutral']].copy().sort_values(['team', 'date', 'gid'])
    t['r'] = t.ast/t.fgm.clip(lower=1)
    t['own'] = t.groupby('team').r.transform(lambda x: x.shift(1).expanding().mean())
    t['res'] = t.r - t.own
    hm = t[t.home == 1][['gid', 'team']].rename(columns={'team': 'arena'})
    t = t.merge(hm, on='gid', how='left')
    t = t.sort_values(['date', 'gid']).reset_index(drop=True)
    acc = {}; out = {}; cur = None; pend = []
    for r in t.itertuples():
        if r.date != cur:
            for a, v in pend:
                x = acc.setdefault(a, [0., 0]); x[0] += v; x[1] += 1
            pend = []; cur = r.date
        if isinstance(r.arena, str):
            x = acc.get(r.arena, [0., 0]); out[r.gid] = x[0]/(x[1] + 40)
            if np.isfinite(r.res): pend.append((r.arena, r.res))
    pl['arena_ast_index'] = pl.gid.map(out)
    # --- rebound channel ratio
    tm = tg[['gid', 'team', 'fga', 'fgm', 'o_fga', 'o_fgm', 'date']].sort_values(['team', 'date', 'gid']).copy()
    tm['own_miss'] = tm.fga - tm.fgm; tm['opp_miss'] = tm.o_fga - tm.o_fgm
    tm['own_miss_e'] = tm.groupby('team').own_miss.transform(lambda x: x.shift(1).ewm(halflife=10).mean())
    tm['opp_miss_e'] = tm.groupby('team').opp_miss.transform(lambda x: x.shift(1).ewm(halflife=10).mean())
    pl = pl.merge(tm[['gid', 'team', 'own_miss', 'opp_miss']], on=['gid', 'team'], how='left')
    opp_e = tm[['gid', 'team', 'opp_miss_e', 'own_miss_e']].rename(columns={'team': 'opp', 'opp_miss_e': 'oppteam_opp_miss_e', 'own_miss_e': 'oppteam_own_miss_e'})
    pl = pl.merge(tm[['gid', 'team', 'own_miss_e']], on=['gid', 'team'], how='left').merge(opp_e, on=['gid', 'opp'], how='left')
    pl = pl.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    on = pl['min']/48
    pl['_dch'] = pl.opp_miss*on; pl['_och'] = pl.own_miss*on
    gp = pl.groupby('pid', sort=False)
    e = lambda c: gp[c].transform(lambda x: x.shift(1).ewm(halflife=10).mean())
    drate = e('dreb')/e('_dch').clip(lower=.1); orate = e('oreb')/e('_och').clip(lower=.1)
    rpm = e('reb')/e('min').clip(lower=1)
    # opponent's own misses (shots it misses) drive our DREB chances
    mu_ch = (pl.min_ewm10/48)*(pl.oppteam_own_miss_e*drate + pl.own_miss_e*orate)
    pl['reb_channel_ratio'] = mu_ch/(pl.min_ewm10*rpm).clip(lower=.1)
    return pl.drop(columns=['_dch', '_och'])


if __name__ == '__main__':
    pl, tg = build()
    print(pl.shape, tg.shape)
    print(pl.isna().mean().sort_values().tail(25))

"""Exp 188 Part B join helpers (Kalshi U1 prop legs <-> sportsbook quotes in data/snapshots.db line_snapshot). Read-only sqlite, no network."""
import os, re, json, math, sqlite3, datetime as dt, collections
import numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; DB = f'file:{R}/data/snapshots.db?mode=ro'
ALIAS_ESPN_TO_KALSHI = {'GS': 'GSW', 'NO': 'NOP', 'NY': 'NYK', 'SA': 'SAS', 'UTAH': 'UTA', 'WSH_NBA': 'WAS', 'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL', 'CLB': 'CBJ', 'LV': 'VGK', 'NSH': 'NSH', 'MON': 'MTL'}
BOOKS = ('Pinnacle', 'Bovada', 'FanDuel')
STATMAP = {('nba', 'pts'): 'PROP:player_points', ('nba', 'reb'): 'PROP:player_rebounds', ('nba', 'ast'): 'PROP:player_assists', ('nba', '3pm'): 'PROP:player_threes', ('nba', 'pra'): 'PROP:player_points_rebounds_assists',
           ('nhl', 'nhl_goal'): 'PROP:player_goals', ('nhl', 'nhl_pts'): 'PROP:player_points', ('nhl', 'nhl_ast'): 'PROP:player_assists', ('nhl', 'nhl_save'): 'PROP:player_saves'}
K2E = {'nba': {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}, 'nhl': {'LAK': 'LA', 'NJD': 'NJ', 'SJS': 'SJ', 'TBL': 'TB'}}
def canon(lg, code):
    """Kalshi team code -> ESPN abbreviation (the form stored in event_snapshot)."""
    return K2E[lg].get(code, code)
def to_kalshi_code(lg, abbr): return abbr
def pw(a, b):
    lo, hi = 0.5, 3.0
    for _ in range(60):
        m = (lo + hi) / 2; f = a ** m + b ** m - 1
        if f > 0: lo = m
        else: hi = m
    return a ** ((lo + hi) / 2)
def amer_to_p(x):
    x = float(x); return 100.0 / (x + 100.0) if x > 0 else -x / (-x + 100.0)
def norm_name(s):
    s = re.sub(r"[^A-Za-z ]", ' ', re.sub(r"[\u2019']", '', s)).upper(); toks = [t for t in s.split() if t not in ('JR', 'SR', 'II', 'III', 'IV', 'V')]; return toks
def name_keys(name):
    t = norm_name(name)
    if len(t) < 2: return set()
    return {t[0][0] + ''.join(t[1:]), t[0][0] + t[-1], t[0][0] + t[1] if len(t) > 2 else t[0][0] + t[-1]}
def load_ticks():
    """ticker -> (T, S, candle_ts) from snapshots.json in exp43_cache and leg_selection_grid_data/*."""
    out = {}; X = f'{SD}/leg_selection_grid_data'; srcs = [f'{SD}/exp43_cache'] + sorted(os.path.join(X, d) for d in os.listdir(X) if os.path.isdir(os.path.join(X, d)))
    for s in srcs:
        f = os.path.join(s, 'snapshots.json')
        if not os.path.exists(f): continue
        for t, v in json.load(open(f))['snaps'].items(): out[t] = (v['T'], v['S'], v['c']['ts'])
    return out
def load_events():
    c = sqlite3.connect(DB, uri=True, timeout=30)
    ev = {}
    for lg, eid, st, home, away, ha, aa in c.execute("select league,event_id,start_utc,home,away,home_abbr,away_abbr from event_snapshot where league in ('nba','nhl')"):
        if (lg, eid) in ev: continue
        t = dt.datetime.fromisoformat(st.replace('Z', '+00:00')) if st else None
        ev[(lg, eid)] = dict(start=t.timestamp() if t else None, home=to_kalshi_code(lg, ha), away=to_kalshi_code(lg, aa), hn=home, an=away)
    return ev
def split_pair(lg, s, codes):
    """s like 'TBFLA' (Kalshi codes, away+home) -> ESPN-form (a, h) with both in codes (set of ESPN abbrs)."""
    for i in (2, 3, 4):
        a, h = canon(lg, s[:i]), canon(lg, s[i:])
        if a in codes and h in codes: return a, h
    return None

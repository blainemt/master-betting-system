"""Per-game features for NBA/NHL/NFL: walk-forward base means (weekly refit), NBA lost-value (proxy + pregame official),
NHL goalie deltas. Fits availability coefficients on pre-2026 seasons only -> data/engine/availability_v1.json.
Output: games.parquet. Read-only on DBs."""
import sys, json, glob, sqlite3
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
ROOT = '/workspace/master-betting'; sys.path.insert(0, ROOT)
from research.codex_nov5_spec_alts.score_spec import history, canon
from models.sport_priors.team_scores import panel, fit, means
from engine import availability as av
ET = ZoneInfo('America/New_York')
CUR = '2026-08-01'

ev = pd.read_sql("select event_id,league,start_utc,home,away,home_abbr,away_abbr,home_score,away_score,completed from events where league in ('nba','nhl','nfl')",
                 sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True))
ev['date'] = pd.to_datetime(ev.start_utc, utc=True, format='ISO8601').dt.tz_convert(ET).dt.date.astype(str)
ev = ev[ev.date >= '2026-08-01']

def games_for(sport):
    prior = [dict(r, home=canon(sport, r['home']), away=canon(sport, r['away'])) for r in history(sport) if r['date'] < CUR]
    cur = []
    for r in ev[ev.league == sport].itertuples():
        done = r.completed == 1 and r.home_score is not None and not pd.isna(r.home_score)
        cur.append(dict(gid=r.event_id, date=r.date, season=2026, home=canon(sport, r.home_abbr), away=canon(sport, r.away_abbr),
                        home_score=float(r.home_score) if done else None, away_score=float(r.away_score) if done else None))
    return prior + cur

out = []
art_cache = {}
for sport in ('nba', 'nhl', 'nfl'):
    G = games_for(sport)
    P = panel(G, sport)
    # weekly walk-forward refit for current-season games: train strictly before the Monday of the game's week
    for r in P:
        if r['date'] < '2026-10-01': continue
        d = date.fromisoformat(r['date']); wk = (d - timedelta(days=d.weekday())).isoformat()
        if (sport, wk) not in art_cache:
            tr = [x for x in P if x['date'] < wk and x.get('home_score') is not None]
            art_cache[sport, wk] = fit(tr, sport)
        a = art_cache[sport, wk]
        mu = means(r, a)
        out.append(dict(sport=sport, gid=r['gid'], date=r['date'], home=r['home'], away=r['away'], home_score=r.get('home_score'),
                        away_score=r.get('away_score'), mu_home=mu[0], mu_away=mu[1], art_week=wk))
    if sport == 'nba':
        # in-sample means on pre-2026 seasons for coefficient fitting only
        tr = [x for x in P if x['date'] < CUR and x.get('home_score') is not None]
        a_pre = fit(tr, sport); pre = {x['gid']: means(dict(x, date='9999'), a_pre) for x in tr}
    if sport == 'nhl':
        tr = [x for x in P if x['date'] < CUR and x.get('home_score') is not None]
        a_pre_nhl = fit(tr, sport); pre_nhl = {x['gid']: (x, means(dict(x, date='9999'), a_pre_nhl)) for x in tr}
games = pd.DataFrame(out)

# ---------- NBA availability ----------
logs = av.nba_box_logs(); V = av.NBAValues(logs)
rows = []
for gid, g in logs.items():
    if g['date'] >= CUR or gid not in pre: continue
    teams = list(g['teams'])
    hrow = next((x for x in history('nba') if x['gid'] == gid), None) if False else None
    rows.append((gid, g))
hist = {r['gid']: r for r in history('nba')}
X = []; Y = []
for gid, g in rows:
    h = hist.get(gid)
    if not h: continue
    H, A = canon('nba', h['home']), canon('nba', h['away'])
    if H not in g['teams'] or A not in g['teams']: continue
    Lh = V.lost_proxy(H, g['date'], set(g['teams'][H])); La = V.lost_proxy(A, g['date'], set(g['teams'][A]))
    mh, ma = pre[gid]
    X.append([Lh, La]); Y.append(h['home_score'] - mh)
    X.append([La, Lh]); Y.append(h['away_score'] - ma)
X = np.array(X); Y = np.array(Y)
Xc = np.column_stack([np.ones(len(X)), X])
coef, *_ = np.linalg.lstsq(Xc, Y, rcond=None)
res = Y - Xc @ coef; se = np.sqrt(np.diag(np.linalg.inv(Xc.T @ Xc)) * res.var())
nba_p = dict(a=float(coef[1]), b=float(coef[2]), intercept=float(coef[0]), se=se.tolist(), n_team_games=len(Y),
             fit='OLS of team score residual (in-sample base model, 2023-24+2024-25) on own/opp lost value; box-score DNP proxy',
             mean_lost=float(X[:, 0].mean()))
print('NBA availability', nba_p)

# pregame official statuses for 2026-27 (Out/Doubtful, latest report fetched >= 15 min before tip)
s = sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True)
inj = pd.read_sql("select team,player,status,report_time,fetched_at from injury_snapshot where league='nba' and source='NBA official injury PDF'", s)
inj['fetched'] = pd.to_datetime(inj.fetched_at, utc=True, format='ISO8601')
evn = ev[ev.league == 'nba'].copy(); evn['start'] = pd.to_datetime(evn.start_utc, utc=True, format='ISO8601')
name2abbr = {}
for r in evn.itertuples(): name2abbr[r.home] = canon('nba', r.home_abbr); name2abbr[r.away] = canon('nba', r.away_abbr)
inj['abbr'] = inj.team.map(name2abbr)
inj = inj.sort_values('fetched')
pregame = {}
for r in evn.itertuples():
    cut = r.start - pd.Timedelta(minutes=15)
    for side in ('home', 'away'):
        ab = canon('nba', getattr(r, side + '_abbr'))
        x = inj[(inj.abbr == ab) & (inj.fetched <= cut) & (inj.fetched >= cut - pd.Timedelta(hours=30))]
        if x.empty: pregame[(r.event_id, side)] = None; continue
        last = x[x.fetched == x.fetched.max()]
        pregame[(r.event_id, side)] = sorted(last[last.status.isin(['Out', 'Doubtful'])].player)
def nba_cur(r):
    out = {}
    for side in ('home', 'away'):
        names = pregame.get((r.gid, side))
        team = r[side]
        if names is None: out['L_' + side] = np.nan; out['absent_' + side] = None; continue
        L, who = V.lost(team, r.date, names); out['L_' + side] = L; out['absent_' + side] = json.dumps(who)
        g = logs.get(r.gid)
        out['Lproxy_' + side] = V.lost_proxy(team, r.date, set(g['teams'].get(team, {}))) if g else np.nan
    return pd.Series(out)
nb = games.sport == 'nba'
games = pd.concat([games, games[nb].apply(nba_cur, axis=1)], axis=1)

# ---------- NHL goalies ----------
paths = sorted(glob.glob(f'{ROOT}/data/raw/nhl_v2/box/*.json')) + sorted(glob.glob(f'{ROOT}/data/raw/nhl_box/*.json')) + \
        sorted(glob.glob(f'{ROOT}/research/grok_work/alt_ladder_2026-11-23/nhl_box_2026/*.json'))
GL = av.nhl_goalie_logs(paths); NG = av.NHLGoalies(GL)
Xg = []; Yg = []
for gid, (x, mu) in pre_nhl.items():
    g = GL.get(gid)
    if not g: continue
    H, A = canon('nhl', x['home']), canon('nhl', x['away'])
    if H not in g['teams'] or A not in g['teams']: continue
    dh = NG.delta(H, g['teams'][H][0], g['date']); da = NG.delta(A, g['teams'][A][0], g['date'])
    Xg.append(da); Yg.append(x['home_score'] - mu[0]); Xg.append(dh); Yg.append(x['away_score'] - mu[1])
Xg = np.array(Xg); Yg = np.array(Yg)
k = float((Xg * (Yg - Yg.mean())).sum() / ((Xg - Xg.mean()) ** 2).sum()) if len(Xg) else 0.0
nhl_p = dict(k=k, n_team_games=len(Yg), fit='OLS slope of team goals residual on opponent goalie delta (2023-24; starter from box)')
print('NHL goalie', nhl_p)
# map 2026-27 NHL api games -> ESPN events by (date, home, away)
key2 = {(g['date'], *sorted(g['teams'])): gid for gid, g in GL.items() if g['date'] >= CUR}
def nhl_cur(r):
    gid = key2.get((r.date, *sorted([r.home, r.away])))
    if not gid: return pd.Series(dict(dG_home=np.nan, dG_away=np.nan))
    g = GL[gid]
    return pd.Series(dict(dG_home=NG.delta(r.home, g['teams'][r.home][0], r.date), dG_away=NG.delta(r.away, g['teams'][r.away][0], r.date)))
nh = games.sport == 'nhl'
games = pd.concat([games, games[nh].apply(nhl_cur, axis=1)], axis=1)
games.to_parquet('games.parquet')
import pickle; pickle.dump({f'{k[0]}|{k[1]}': v for k, v in art_cache.items()}, open('artifacts.pkl', 'wb'))
P = dict(nba=nba_p, nhl=nhl_p, fitted_at=datetime.now().isoformat(), source='research/grok_work/alt_ladder_2026-11-23/game_features.py',
         status='research; applied in live builder only if promoted (see RESULTS.md)')
json.dump(P, open(f'{ROOT}/data/engine/availability_v1.json', 'w'), indent=1)
print(games.groupby('sport').agg(n=('gid', 'size'), L=('L_home', lambda s: s.notna().sum()), dG=('dG_home', lambda s: s.notna().sum()) if 'dG_home' in games else ('gid','size')))

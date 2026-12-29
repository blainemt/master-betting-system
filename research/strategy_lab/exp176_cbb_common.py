"""Exp 176 shared CBB construction (Exp 166/173 filters) with main-line, favourite and distance features. Paper/offline, read-only."""
import re, math, numpy as np, pandas as pd
R = '/workspace/master-betting'
def build(lo='2026-11-01', hi='2026-11-27', floor=.80):
    sc0 = pd.read_parquet(f'{R}/research/cbb_track_2026-11-30/data/scored_contracts.parquet'); sc0['game_id'] = sc0.game_id.astype(str)
    sc0['start'] = pd.to_datetime(sc0.start_utc, utc=True); sc0['day'] = sc0.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    sc0 = sc0[(sc0.phase == 'replay_2026') & (sc0.day >= lo) & (sc0.day <= hi)].copy()
    sc0['spr'] = sc0.ask - sc0.bid; sc0['mid_'] = (sc0.ask + sc0.bid) / 2
    two = sc0[(sc0.bid > 0) & (sc0.ask < 1) & (sc0.bid <= sc0.ask) & (sc0.spr <= 0.10)].copy()   # book for main-line estimation only (spread <= 10c)
    main = {}; fav = {}
    for gid, d in two.groupby('game_id'):
        t = d[d.family == 'total']
        if len(t) >= 2:
            th = t.ticker.str.split('-').str[2].astype(float) - .5; main[(gid, 'total')] = interp(th.values, t.mid_.values)
        s = d[d.family == 'spread']
        if len(s) >= 2:
            code = s.ticker.str.split('-').str[2]; team = code.str.extract(r'^(.*?)\d+$')[0]; k = code.str.extract(r'(\d+)$')[0].astype(float)
            teams = sorted(team.unique())
            if len(teams) == 2:
                A = teams[0]; ta = np.where(team == A, k - .5, -(k - .5)); pa = np.where(team == A, s.mid_.values, 1 - s.mid_.values)
                m = interp(ta, pa); main[(gid, 'spread')] = m
                if m == m: fav[gid] = (A if m > 0 else teams[1], A)
    mlfav = {}
    for gid, d in two[two.family == 'winner'].groupby('game_id'):
        if len(d) == 2: mlfav[gid] = d.loc[d.mid_.idxmax(), 'ticker'].split('-')[2]
    sc = sc0[(sc0.bid > 0) & (sc0.ask < 1) & (sc0.bid <= sc0.ask) & sc0.y.isin([0, 1]) & (sc0.spr <= 0.05)].copy()
    rows = []
    for r in sc.itertuples():
        fam = {'spread': 'spread', 'winner': 'ml', 'total': 'total'}[r.family]; code = r.ticker.split('-')[2]
        base = dict(family=fam, game=r.game_id, day=r.day, ticker=r.ticker, mid=r.mid_)
        if fam == 'total':
            th = float(code) - .5; mm = main.get((r.game_id, 'total'), np.nan); base.update(thr=th, main=mm, dist=abs(th - mm) if mm == mm else np.nan, team=None, is_fav=None)
        elif fam == 'spread':
            m_ = re.match(r'^(.*?)(\d+)$', code); team, k = m_.group(1), float(m_.group(2)); f = fav.get(r.game_id); mm = main.get((r.game_id, 'spread'), np.nan)
            if f is None: base.update(thr=np.nan, main=np.nan, dist=np.nan, team=team, is_fav=(team == mlfav[r.game_id]) if r.game_id in mlfav else None, fav_src='ml')
            else:
                favteam, A = f; th = (k - .5) if team == A else -(k - .5); base.update(thr=th, main=mm, dist=abs(th - mm), team=team, is_fav=(team == favteam), fav_src='spread')
        else: base.update(thr=np.nan, main=np.nan, dist=np.nan, team=code, is_fav=None)
        for sd, a, y in (('yes', float(r.ask), int(r.y)), ('no', float(1 - r.bid), int(1 - r.y))):
            if a >= floor: rows.append(base | dict(side=sd, a=a, y=y))
    L = pd.DataFrame(rows); L['r'] = L.y - L.a - 0.07 * L.a * (1 - L.a)
    return L, main, fav
def interp(t, p):
    o = np.argsort(t); t, p = np.asarray(t)[o], np.asarray(p)[o]
    # p should decrease in t; find first crossing of .5
    for i in range(len(t) - 1):
        if (p[i] - .5) * (p[i + 1] - .5) <= 0 and p[i] != p[i + 1]:
            return float(t[i] + (p[i] - .5) / (p[i] - p[i + 1]) * (t[i + 1] - t[i]))
    return float('nan')

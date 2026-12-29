"""R1 step 3: join Kalshi 2025-26 NBA/NHL main-line markets to the frozen walk-forward model (gamelines-rebuild-v2,
research/gamelines_rebuild_2026_11_04, eligible_oos season 2025) and ESPN start times. Computes model p per Kalshi strike
from the model's saved Gaussian (means/covariance); ML p from the saved ML contract row. Selects which markets need a
pre-start candle: all ML markets; spread/total rungs with model p in [0.05, 0.95]. No asks or outcomes are scored here."""
import json, os, glob, datetime as dt, numpy as np, pandas as pd
from math import erf, sqrt
H = os.path.dirname(os.path.abspath(__file__)); W = '/workspace/master-betting/research/gamelines_rebuild_2026_11_04/'
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
AL = {'nba': {'WAS': 'WSH', 'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WSH'},
      'nhl': {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL', 'UTAH': 'UTA'}}
Phi = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
rows = []
for lg in ('nba', 'nhl'):
    g = pd.read_parquet(W + f'{lg}_walkforward_games.parquet'); g = g[(g.season == 2025) & g.eligible_oos].copy(); g['date'] = g.date.astype(str)
    c = pd.read_parquet(W + f'{lg}_walkforward_contracts.parquet'); c = c[(c.season == 2025) & (c.market == 'ML') & (c.selection == 'home')]
    mlp = dict(zip(c.gid, c.p))
    es = {}
    for f in glob.glob(os.path.join(H, 'cache', 'espn', f'{lg}_*.json')):
        for e in json.load(open(f)):
            k = (AL[lg].get(e['away'], e['away']), AL[lg].get(e['home'], e['home']))
            es.setdefault(k, []).append(e['date'])
    gk = {(r.date, r.away, r.home): r for r in g.itertuples()}
    for fam in ('GAME', 'SPREAD', 'TOTAL'):
        for m in json.load(open(os.path.join(H, 'cache', f'hist_mk_KX{lg.upper()}{fam}.json'))):
            ev = m['event_ticker']; s = ev.split('-')[1]
            try: d = dt.date(2000 + int(s[:2]), MON[s[2:5]], int(s[5:7]))
            except Exception: continue
            code = s[7:]; hit = None
            for i in range(2, len(code) - 1):
                a, h = AL[lg].get(code[:i], code[:i]), AL[lg].get(code[i:], code[i:])
                if (str(d), a, h) in gk: hit = gk[(str(d), a, h)]; break
            if hit is None: continue
            starts = [x for x in es.get((hit.away, hit.home), []) if abs((dt.datetime.fromisoformat(x.replace('Z', '+00:00')).astimezone(dt.timezone(dt.timedelta(hours=-5))).date() - d).days) <= 1]
            if len(starts) != 1: continue
            st = int(dt.datetime.fromisoformat(starts[0].replace('Z', '+00:00')).timestamp())
            res = m.get('result'); y = 1 if res == 'yes' else 0 if res == 'no' else None
            if y is None: continue
            mu_m = hit.home_mean - hit.away_mean; sd_m = sqrt(hit.cov_hh + hit.cov_aa - 2 * hit.cov_ha)
            mu_t = hit.home_mean + hit.away_mean; sd_t = sqrt(hit.cov_hh + hit.cov_aa + 2 * hit.cov_ha)
            team = m['ticker'].split('-')[-1]
            if fam == 'GAME':
                tm = AL[lg].get(team, team)
                if tm not in (hit.home, hit.away): continue
                p = mlp.get(hit.gid); p = p if tm == hit.home else (1 - p if p is not None else None); line = 0.0; sel = 'home' if tm == hit.home else 'away'
            elif fam == 'SPREAD':
                tcode = ''.join(ch for ch in team if ch.isalpha()); tm = AL[lg].get(tcode, tcode); k = m['floor_strike']
                if tm not in (hit.home, hit.away) or k is None: continue
                p = 1 - Phi((k - mu_m) / sd_m) if tm == hit.home else Phi((-k - mu_m) / sd_m); line = k; sel = 'home' if tm == hit.home else 'away'
            else:
                k = m['floor_strike']
                if k is None: continue
                p = 1 - Phi((k - mu_t) / sd_t); line = k; sel = 'over'
            if p is None: continue
            rows.append(dict(league=lg, family={'GAME': 'ML', 'SPREAD': 'SPREAD', 'TOTAL': 'TOTAL'}[fam], ticker=m['ticker'], series=f'KX{lg.upper()}{fam}',
                             event=ev, gid=hit.gid, date=str(d), start_ts=st, sel=sel, line=line, model_p=float(p), y=y))
U = pd.DataFrame(rows)
U['need_candle'] = (U.family == 'ML') | U.model_p.between(0.05, 0.95)
U.to_parquet(os.path.join(H, 'universe.parquet'))
print(U.groupby(['league', 'family']).agg(n=('y', 'size'), need=('need_candle', 'sum'), games=('gid', 'nunique'), d0=('date', 'min'), d1=('date', 'max')))

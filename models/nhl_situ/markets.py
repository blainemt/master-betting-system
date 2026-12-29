"""ESPN cached NHL odds (data/raw/nhl_espn, fetched by the R2 worker) → per-game close/open market table.
Median across providers (excluding live feeds) of proportional no-vig probabilities; median decimal price per side."""
import glob, gzip, json, os
from datetime import datetime
import numpy as np, pandas as pd
from models.nhl_situ.parse import RAW


def dec(a):
    try: a = float(a)
    except (TypeError, ValueError): return np.nan
    if a == 0 or abs(a) < 100: return np.nan
    return 1 + a/100 if a > 0 else 1 + 100/(-a)


def _am(obj, *path):
    for k in path:
        if not isinstance(obj, dict): return None
        obj = obj.get(k)
    return obj


def provider_rows():
    out = []
    for f in sorted(glob.glob(f'{RAW}/nhl_espn/*.json.gz')):
        for e in json.load(gzip.open(f))['events']:
            for o in e.get('odds', []):
                name = o['provider']['name']
                if 'live' in name.lower(): continue
                h, a = o.get('homeTeamOdds') or {}, o.get('awayTeamOdds') or {}
                for phase in ('open', 'close'):
                    r = dict(espn_id=e['id'], start=e['date'], home_name=e['teams']['home']['name'], away_name=e['teams']['away']['name'],
                             provider=name, phase=phase)
                    r['ml_h'] = dec(_am(h, phase, 'moneyLine', 'american')); r['ml_a'] = dec(_am(a, phase, 'moneyLine', 'american'))
                    try: r['pl_line_h'] = float(_am(h, phase, 'pointSpread', 'american'))
                    except (TypeError, ValueError): r['pl_line_h'] = np.nan
                    r['pl_h'] = dec(_am(h, phase, 'spread', 'american')); r['pl_a'] = dec(_am(a, phase, 'spread', 'american'))
                    tot = _am(o, phase, 'total', 'american')
                    try: r['tot'] = float(str(tot).lstrip('ou'))
                    except (TypeError, ValueError): r['tot'] = np.nan
                    r['over'] = dec(_am(o, phase, 'over', 'american')); r['under'] = dec(_am(o, phase, 'under', 'american'))
                    out.append(r)
    return pd.DataFrame(out)


def nv(a, b):
    ia, ib = 1/a, 1/b
    return ia/(ia+ib)


def game_markets(tg):
    """Join ESPN events to NHL games by start time (±3 h) and team nickname; aggregate across providers."""
    P = provider_rows()
    if P.empty: return pd.DataFrame()
    home = tg[tg.home].copy()
    home['ts'] = pd.to_datetime(home.start, utc=True)
    P['ts'] = pd.to_datetime(P.start, utc=True)
    nick = {}
    for f in glob.glob(f'{RAW}/nhl_pbp/*.json.gz')[:0]: pass
    rows = []
    hm = home.set_index('gid')
    # nickname from NHL abbrev via pbp commonName is not in team_games; match by time + last word of ESPN name later
    names = _nicknames()
    for eid, grp in P.groupby('espn_id'):
        ts = grp.ts.iloc[0]
        cand = home[(home.ts - ts).abs() <= pd.Timedelta(hours=3)]
        hn = grp.home_name.iloc[0].lower(); an = grp.away_name.iloc[0].lower()
        cand = cand[[any(x in hn for x in names.get(t, ['#'])) and any(x in an for x in names.get(o, ['#'])) for t, o in zip(cand.team, cand.opp)]]
        if len(cand) != 1: continue
        gid = cand.gid.iloc[0]
        r = dict(gid=gid, espn_id=eid, n_prov=grp.provider.nunique())
        for phase in ('open', 'close'):
            g = grp[grp.phase == phase]
            m = g.dropna(subset=['ml_h', 'ml_a'])
            if len(m):
                r[f'{phase}_p_ml'] = float(np.median(nv(m.ml_h, m.ml_a)))
                r[f'{phase}_d_ml_h'] = float(np.median(m.ml_h)); r[f'{phase}_d_ml_a'] = float(np.median(m.ml_a))
                r[f'{phase}_best_ml_h'] = float(m.ml_h.max()); r[f'{phase}_best_ml_a'] = float(m.ml_a.max())
            t = g.dropna(subset=['tot', 'over', 'under'])
            if len(t):
                line = t.tot.mode().iloc[0]; t = t[t.tot == line]
                r[f'{phase}_tot'] = line; r[f'{phase}_p_over'] = float(np.median(nv(t.over, t.under)))
                r[f'{phase}_d_over'] = float(np.median(t.over)); r[f'{phase}_d_under'] = float(np.median(t.under))
            s = g.dropna(subset=['pl_line_h', 'pl_h', 'pl_a'])
            s = s[s.pl_line_h.abs() == 1.5]
            if len(s):
                line = s.pl_line_h.mode().iloc[0]; s = s[s.pl_line_h == line]
                fav_home = line < 0
                pf = nv(s.pl_h, s.pl_a) if fav_home else nv(s.pl_a, s.pl_h)
                r[f'{phase}_pl_fav_home'] = fav_home; r[f'{phase}_p_pl_fav'] = float(np.median(pf))
                r[f'{phase}_d_pl_fav'] = float(np.median(s.pl_h if fav_home else s.pl_a)); r[f'{phase}_d_pl_dog'] = float(np.median(s.pl_a if fav_home else s.pl_h))
        rows.append(r)
    return pd.DataFrame(rows)


def _nicknames():
    out = {}
    for f in sorted(glob.glob(f'{RAW}/nhl_pbp/*.json.gz'))[::7]:
        g = json.load(gzip.open(f))
        for s in ('homeTeam', 'awayTeam'):
            out.setdefault(g[s]['abbrev'], set()).add(g[s]['commonName']['default'].lower())
    return out

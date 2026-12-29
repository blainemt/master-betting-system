"""Leak-free feature construction for the CBB rest/form/travel round (paper only).
Reads data/cbb read-only. Every feature for a game on Pacific game_day D uses only games with game_day < D.
"""
import re
import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path('/workspace/master-betting')
D = ROOT / 'data/cbb'
GEO = ROOT / 'research/cbb_track_2026-11-30/data/city_geocode_coverage.csv'
LAST_DAY = '2026-11-28'        # last Pacific game day in sample; Nov 29 00:25:44 PST (T0) onward is sealed/held out
REST_CAP = 7.0
SHORT_DAYS = 2
FORM_N = 5
FORM_SHRINK = 3.0
FORM_WINSOR = 25.0

def hav(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2-lat1)*p/2)**2 + np.cos(lat1*p)*np.cos(lat2*p)*np.sin((lon2-lon1)*p/2)**2
    return 2 * 3958.8 * np.arcsin(np.sqrt(a))

def load_base():
    f = pd.read_parquet(D / 'features.parquet', columns=['game_id','season','start_utc','neutral','final','home_id','away_id','home_abbr','away_abbr','home_score','away_score','game_day','raw_margin','margin'])
    return f

def rest_table(g):
    """Return per game_id: home/away days since previous final game (any opponent), capped; short flags."""
    g = g[g.final & g.home_score.notna()].copy()
    g['day'] = pd.to_datetime(g.game_day)
    long = pd.concat([g[['game_id','day','home_id']].rename(columns={'home_id':'team'}).assign(side='home'),
                      g[['game_id','day','away_id']].rename(columns={'away_id':'team'}).assign(side='away')])
    long = long.sort_values(['team','day','game_id'])
    # previous game on a strictly earlier day
    prev = []
    for team, d in long.groupby('team', sort=False):
        days = d.day.values
        out = np.full(len(d), np.nan)
        # strictly earlier day: searchsorted left gives index of first same-or-later day
        idx = np.searchsorted(days, days, side='left') - 1
        ok = idx >= 0
        out[ok] = (days[ok] - days[idx[ok]]) / np.timedelta64(1, 'D')
        prev.append(pd.Series(out, index=d.index))
    long['since'] = pd.concat(prev).reindex(long.index).values if False else np.concatenate([p.values for p in prev])
    long['since'] = long['since'].fillna(REST_CAP + 30)
    long['rest'] = np.minimum(long['since'], REST_CAP)
    long['short'] = (long['since'] <= SHORT_DAYS).astype(float)
    w = long.pivot_table(index='game_id', columns='side', values=['rest','short'], aggfunc='first')
    w.columns = [f'{a}_{b}' for a, b in w.columns]
    return w.reset_index()

# Venue cities unresolved by both gazetteers (approximate public coordinates; manual patch declared in PREREG.md)
MANUAL_PATCH = {('moon township','PA'): (40.5173,-80.2150), ('south easton','MA'): (42.0334,-71.1286),
                ('maui','HI'): (20.8000,-156.3300), ('lorman','MS'): (31.8556,-91.1415),
                ('greenview','SC'): (32.9800,-80.0500), ('lake buena vista','FL'): (28.3700,-81.5200),
                ('wilkes barre township','PA'): (41.2000,-75.8800)}

def _norm(c):
    c = str(c).lower().replace('.', '').replace("'", '').strip()
    return re.sub(r'^st ', 'saint ', c)

def fallback_gazetteer():
    cols = ['id','name','ascii','alt','lat','lon','fc','fcode','cc','cc2','admin1','a2','a3','a4','pop','elev','dem','tz','mod']
    t = pd.read_csv(Path(__file__).parent / 'data/cities1000.txt', sep='\t', header=None, names=cols, dtype=str, quoting=3, keep_default_na=False, usecols=['name','ascii','lat','lon','cc','admin1','pop'])
    t = t[t.cc == 'US'].copy(); t['pop'] = pd.to_numeric(t['pop'], errors='coerce').fillna(0)
    t = t.sort_values('pop', ascending=False)
    out = {}
    for n, a, la, lo, st in zip(t.name, t.ascii, t.lat, t.lon, t.admin1):
        for nm in (n, a):
            k = (_norm(nm), st.upper())
            if k not in out: out[k] = (float(la), float(lo))
    return out

def travel_table(sched):
    """Away/home miles from team's usual home (last strictly-earlier non-neutral home venue) to this venue.
    Non-neutral: home miles = 0 (scheduled venue is its home). Missing if a needed coordinate is unavailable."""
    geo = pd.read_csv(GEO)
    geo = geo.dropna(subset=['lat','lon'])
    key = {(str(c).lower(), str(s).upper()): (la, lo) for c, s, la, lo in zip(geo.city, geo.state, geo.lat, geo.lon)}
    key.update({(_norm(c), str(s).upper()): (la, lo) for c, s, la, lo in zip(geo.city, geo.state, geo.lat, geo.lon)})
    key = {**fallback_gazetteer(), **key}
    key.update(MANUAL_PATCH)   # repo gazetteer wins; GeoNames cities1000 fills the small towns
    s = sched[['game_id','game_date','start_date','neutral_site','venue_id','venue_address_city','venue_address_state','home_id','away_id']].copy()
    s['ll'] = [(key.get((str(c).lower(), str(st).upper())) or key.get((_norm(c), str(st).upper()))) for c, st in zip(s.venue_address_city, s.venue_address_state)]
    s['lat'] = [x[0] if x else np.nan for x in s.ll]
    s['lon'] = [x[1] if x else np.nan for x in s.ll]
    return s.drop(columns='ll')

def build_travel(sched, games):
    s = travel_table(sched).merge(games[['game_id','game_day','start_utc']], on='game_id', how='inner')
    s['neutral_site'] = s.neutral_site.astype(bool)
    s['day'] = pd.to_datetime(s.game_day)
    s = s.sort_values(['day','game_id'])
    last = {}   # team -> (lat, lon) of last non-neutral home venue from strictly earlier days
    rows = []
    for day, d in s.groupby('day', sort=True):
        pend = []
        for r in d.itertuples():
            h = last.get(r.home_id); a = last.get(r.away_id)
            vlat, vlon = r.lat, r.lon
            if not r.neutral_site:
                hm = 0.0
            else:
                hm = hav(h[0], h[1], vlat, vlon) if (h is not None and not np.isnan(vlat)) else np.nan
            am = hav(a[0], a[1], vlat, vlon) if (a is not None and not np.isnan(vlat)) else np.nan
            rows.append((r.game_id, hm, am))
            if not r.neutral_site and not np.isnan(vlat):
                pend.append((r.home_id, (vlat, vlon)))
        for t, ll in pend:   # update only after the whole day
            last[t] = ll
    return pd.DataFrame(rows, columns=['game_id','home_miles','away_miles'])

def sample_frame():
    """Games in the analysis sample (no outcomes used to define membership except `final`)."""
    f = load_base()
    g = pd.read_parquet(D / 'games.parquet')
    sched = pd.concat([pd.read_parquet(D / f'schedule_{y}.parquet') for y in range(2023, 2028)])
    rt = rest_table(g)
    tr = build_travel(sched, g)
    x = f.merge(rt, on='game_id', how='left').merge(tr, on='game_id', how='left')
    x['travel_diff'] = (x.away_miles - x.home_miles) / 1000.0
    x['rest_diff'] = x.rest_home - x.rest_away
    x['short_diff'] = x.short_home - x.short_away
    base = x[(x.season >= 2024) & x.final & x.home_score.notna() & (x.game_day <= LAST_DAY)].copy()
    n0 = len(base)
    miss = base.travel_diff.isna() | base.rest_diff.isna()
    return base[~miss].copy(), dict(n_before_missing_filter=n0, n_dropped_missing_travel_or_rest=int(miss.sum()))

def add_form(x, b0):
    """Rolling residual form, last FORM_N same-season finals (any opponent present in features), strictly earlier days.
    residual (team view) = clip(actual_margin - b0*raw_margin), home view; away view sign-flipped."""
    f = load_base()
    f = f[f.final & f.home_score.notna()].copy()
    f['day'] = pd.to_datetime(f.game_day)
    f['res_home'] = np.clip((f.home_score - f.away_score) - b0 * f.raw_margin, -FORM_WINSOR, FORM_WINSOR)
    long = pd.concat([f[['game_id','season','day','home_id','res_home']].rename(columns={'home_id':'team','res_home':'res'}).assign(side='home'),
                      f[['game_id','season','day','away_id','res_home']].rename(columns={'away_id':'team'}).assign(side='away', res=lambda d: -d['res_home']).drop(columns='res_home')]) if False else None
    h = f[['game_id','season','day','home_id','res_home']].rename(columns={'home_id':'team','res_home':'res'}); h['side'] = 'home'
    a = f[['game_id','season','day','away_id','res_home']].rename(columns={'away_id':'team'}); a['res'] = -a.res_home; a = a.drop(columns='res_home'); a['side'] = 'away'
    long = pd.concat([h, a]).sort_values(['team','season','day','game_id'])
    out = []
    for (team, season), d in long.groupby(['team','season'], sort=False):
        days = d.day.values; res = d.res.values
        form = np.zeros(len(d))
        for i in range(len(d)):
            j = np.searchsorted(days, days[i], side='left')   # games strictly earlier
            lo = max(0, j - FORM_N)
            k = j - lo
            form[i] = res[lo:j].sum() / (k + FORM_SHRINK) if k > 0 else 0.0
        out.append(pd.DataFrame({'game_id': d.game_id.values, 'side': d.side.values, 'form': form}))
    o = pd.concat(out).pivot_table(index='game_id', columns='side', values='form', aggfunc='first')
    o.columns = [f'form_{c}' for c in o.columns]
    o = o.reset_index()
    y = x.merge(o, on='game_id', how='left')
    y['form_diff'] = (y.form_home - y.form_away)
    return y

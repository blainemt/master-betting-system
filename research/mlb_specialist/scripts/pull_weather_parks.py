#!/usr/bin/env python3
"""Open-Meteo hourly archive weather per venue-season (UTC) + Savant park factors (year). Usage: pull_weather_parks.py 2025 [2026..]"""
import sys, os, re, json, time, requests, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (research; mlb_specialist)'
HV = 'temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m,precipitation,cloud_cover'
def weather(y):
    g = pd.read_parquet(f'{D}/games/{y}.parquet'); v = pd.read_parquet(f'{D}/ref/venues_all.parquet').set_index('venue_id')
    out = []
    for vid in sorted(g.venue_id.unique()):
        if vid not in v.index or pd.isna(v.loc[vid, 'lat']): print('no coords', vid, g[g.venue_id == vid].venue.iloc[0]); continue
        r = v.loc[vid]; sub = g[g.venue_id == vid]
        a, b = sub.official_date.min(), sub.official_date.max()
        for i in range(5):
            x = S.get('https://archive-api.open-meteo.com/v1/archive', timeout=60, params=dict(latitude=r.lat, longitude=r.lon, start_date=a, end_date=b, hourly=HV, wind_speed_unit='mph', temperature_unit='fahrenheit', timezone='UTC'))
            if x.status_code == 200: break
            time.sleep(10 * (i + 1))
        else: print('fail', vid, x.status_code, x.text[:100]); continue
        h = pd.DataFrame(x.json()['hourly']); h.insert(0, 'venue_id', vid); out.append(h); time.sleep(1.5)
    w = pd.concat(out); w['time'] = pd.to_datetime(w['time']); w.to_parquet(f'{D}/weather/{y}.parquet', compression='zstd', compression_level=9, index=False)
    print(y, 'weather rows', len(w), 'venues', w.venue_id.nunique())
def parks(y):
    t = S.get(f'https://baseballsavant.mlb.com/leaderboard/statcast-park-factors?type=year&year={y}&batSide=&stat=index_wOBA&condition=All&rolling=3&parks=mlb', timeout=60).text
    m = re.search(r'var data = (\[.*?\]);', t, re.S); df = pd.DataFrame(json.loads(m.group(1))); df.to_parquet(f'{D}/parks/{y}.parquet', compression='zstd', index=False); print(y, 'parks', df.shape)
os.makedirs(f'{D}/weather', exist_ok=True); os.makedirs(f'{D}/parks', exist_ok=True)
for y in sys.argv[1:]:
    parks(int(y)); weather(int(y))

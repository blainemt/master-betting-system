"""W1 forecast-wind capture: every outdoor NFL + NCAAF (FBS) game in the next 8 days; forecast for kickoff hour..+3h,
stored with OUR receipt time (no lookahead). Sources: Open-Meteo (free, global) + NWS hourly (US). Run every ~30 min by offfeed_loop.sh;
dedupes by (game, source, capture) and only stores a new capture when the lead bucket changed or >=55 min since the last one."""
import sys, json, datetime as dt
from common_oe import *
LEAGUES = {'nfl': 'football/nfl', 'ncaaf': 'football/college-football'}
def schedule(c):
    today = now().date(); n = 0
    for sport, path in LEAGUES.items():
        for k in range(0, 8):
            d = (today + dt.timedelta(days=k)).strftime('%Y%m%d')
            q = f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={d}&limit=400' + ('&groups=80' if sport == 'ncaaf' else '')
            try: js = get(q)
            except Exception as e: log('wind', f'schedule fail {sport} {d} {e}'); continue
            for e in js.get('events', []):
                comp = e['competitions'][0]; v = comp.get('venue', {}); a = v.get('address', {})
                tm = {t['homeAway']: t['team'].get('abbreviation') for t in comp['competitors']}
                c.execute('insert or replace into games values(?,?,?,?,?,?,?,?,?,?,?,coalesce((select lat from games where game_id=?),null),coalesce((select lon from games where game_id=?),null),?)',
                          (e['id'], sport, e['date'], tm.get('away'), tm.get('home'), v.get('id'), v.get('fullName'), a.get('city'), a.get('state'),
                           1 if v.get('indoor') else 0, 1 if comp.get('neutralSite') else 0, e['id'], e['id'], iso())); n += 1
                nm = {t['homeAway']: '|'.join(x for x in {t['team'].get('location'), t['team'].get('shortDisplayName'), t['team'].get('displayName'), t['team'].get('abbreviation')} if x) for t in comp['competitors']}
                c.execute('insert or replace into team_names values(?,?,?)', (e['id'], nm.get('away'), nm.get('home')))
    c.commit(); return n
VCACHE = os.path.join(HERE, 'data', 'venue_coords.json')
def coords(c):
    vc = json.load(open(VCACHE)) if os.path.exists(VCACHE) else {}
    for gid, vid, venue, city, state in c.execute('select game_id, venue_id, venue, city, state from games where lat is null and indoor=0').fetchall():
        key = str(vid)
        if key not in vc:
            try:
                r = get('https://geocoding-api.open-meteo.com/v1/search?' + urllib.parse.urlencode({'name': city or '', 'count': 10, 'country': 'US'}))
                res = [x for x in r.get('results', []) if not state or x.get('admin1_code', '') == state or state in (x.get('admin1') or '')] or r.get('results', [])
                if res: vc[key] = dict(lat=res[0]['latitude'], lon=res[0]['longitude'], how='city_geocode', venue=venue, city=city, state=state)
            except Exception as e: log('wind', f'geocode fail {city},{state} {e}')
        if key in vc: c.execute('update games set lat=?, lon=? where game_id=?', (vc[key]['lat'], vc[key]['lon'], gid))
    json.dump(vc, open(VCACHE, 'w'), indent=0); c.commit()
def window(times, vals, k0):
    xs = [v for t, v in zip(times, vals) if v is not None and k0 <= t < k0 + dt.timedelta(hours=3)]
    return sum(xs) / len(xs) if xs else None
def capture(c):
    t0 = now(); n = 0
    rows = c.execute("select game_id, sport, kickoff_utc, lat, lon from games where indoor=0 and lat is not null").fetchall()
    for gid, sport, ko, lat, lon in rows:
        k0 = parse(ko).replace(minute=0, second=0); lead = (parse(ko) - t0).total_seconds() / 3600
        if lead < 0.5 or lead > 192: continue
        last = c.execute("select max(captured_utc) from wind_forecast where game_id=? and source='open-meteo'", (gid,)).fetchone()[0]
        if last and (t0 - parse(last)).total_seconds() < 55 * 60 and lead > 3: continue
        try:
            js = get('https://api.open-meteo.com/v1/forecast?' + urllib.parse.urlencode({'latitude': lat, 'longitude': lon,
                'hourly': 'wind_speed_10m,wind_gusts_10m,wind_direction_10m,precipitation,precipitation_probability,temperature_2m',
                'wind_speed_unit': 'mph', 'temperature_unit': 'fahrenheit', 'timezone': 'UTC', 'forecast_days': 10}))
            h = js['hourly']; tt = [dt.datetime.fromisoformat(x).replace(tzinfo=UTC) for x in h['time']]
            c.execute('insert or ignore into wind_forecast values(?,?,?,?,?,?,?,?,?,?,?,?,?)', (gid, sport, ko, iso(t0), round(lead, 2), 'open-meteo',
                window(tt, h['wind_speed_10m'], k0), window(tt, h['wind_gusts_10m'], k0), window(tt, h['wind_direction_10m'], k0),
                window(tt, h['precipitation'], k0), window(tt, h['precipitation_probability'], k0), window(tt, h['temperature_2m'], k0), sha(h))); n += 1
        except Exception as e: log('wind', f'open-meteo fail {gid} {e}')
        if sport == 'nfl' or lead < 30:  # NWS second source (US only); keeps request volume modest
            try:
                p = get(f'https://api.weather.gov/points/{lat:.4f},{lon:.4f}', headers={'Accept': 'application/geo+json'})
                hj = get(p['properties']['forecastHourly'], headers={'Accept': 'application/geo+json'})
                per = hj['properties']['periods']; tt = [parse(x['startTime']).astimezone(UTC) for x in per]
                ws = [float(x['windSpeed'].split()[0]) if x.get('windSpeed') else None for x in per]
                pp = [(x.get('probabilityOfPrecipitation') or {}).get('value') for x in per]; tf = [x.get('temperature') for x in per]
                c.execute('insert or ignore into wind_forecast values(?,?,?,?,?,?,?,?,?,?,?,?,?)', (gid, sport, ko, iso(t0), round(lead, 2), 'nws',
                    window(tt, ws, k0), None, None, None, window(tt, pp, k0), window(tt, tf, k0), sha(per[:72])))
            except Exception as e: log('wind', f'nws fail {gid} {str(e)[:120]}')
    c.commit(); return n
if __name__ == '__main__':
    c = db(); g = schedule(c); coords(c); n = capture(c)
    log('wind', f'schedule={g} captures={n} outdoor_games={c.execute("select count(*) from games where indoor=0").fetchone()[0]}')
    print(g, n)

import duckdb, glob, gzip, json, os
con = duckdb.connect('/workspace/master-betting/data/lake/lake.duckdb', read_only=True)

# 1. Check MLB json.gz sample
mlb_files = sorted(glob.glob('/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*.json.gz'))
dates = sorted(set(os.path.basename(f).split('_')[1] for f in mlb_files))
print(f'MLB odds files: {len(mlb_files)}, unique dates: {len(dates)}, range: {dates[0]} .. {dates[-1]}')
with gzip.open(mlb_files[len(mlb_files)//2], 'rt') as f:
    d = json.load(f)
evs = d.get('events', [])
print('  sample events:', len(evs))
if evs:
    e0 = evs[0]
    print('  ev0:', e0.get('home_team'), 'vs', e0.get('away_team'), e0.get('commence_time'))
    bms = e0.get('bookmakers', [])
    print('  n_books:', len(bms), 'markets:', [m.get('key') for m in bms[0].get('markets', [])] if bms else [])

# 2. Check Retrosheet pitcher/park/umpire cols
rc = [r[0] for r in con.execute('DESCRIBE mlb_retrosheet_gamelog').fetchall()]
print('Retrosheet key cols:', [c for c in rc if any(k in c for k in ['pitcher','park','ump','temp','wind','day_night','team','score','date'])][:30])

# 3. Check NHL team names in nhl_schedule vs oddsapi_nhl_game_snapshots
print('nhl_schedule cols:', [r[0] for r in con.execute('DESCRIBE nhl_schedule').fetchall()][:15])
print('nhl_schedule sample:', con.execute('SELECT game_date, home_team, away_team, home_abbr, away_abbr FROM nhl_schedule LIMIT 2').fetchall() if 'home_abbr' in [r[0] for r in con.execute('DESCRIBE nhl_schedule').fetchall()] else con.execute('SELECT * FROM nhl_schedule LIMIT 1').fetchall())

# 4. Check paid feeds dates
for sub in ['kenpom','cleaning_the_glass','bball_index','evolving_hockey','pff']:
    p = f'/workspace/master-betting/data/_guardian_paid_feeds/{sub}'
    files = glob.glob(f'{p}/**/*', recursive=True)
    f_only = [f for f in files if os.path.isfile(f)]
    print(f'paid_feed {sub}: {len(f_only)} files, sample: {[os.path.relpath(x, p) for x in sorted(f_only)[:4]]}')

"""Per-sport multi-season data lake (Parquet, hive-partitioned by sport/season), queried with DuckDB.
Free sources only. Never writes master.db / pm.db / snapshots.db / odds_hist.db.
Layout: data/lake/sport=<sport>/table=<table>/season=<season>/part.parquet
Raw downloads cached in data/lake/_raw/. Idempotent: skips files already present unless --refresh.
Usage: python3 research/data_arch/build_lake.py [--refresh]
"""
import os, sys, json, time, hashlib, subprocess, datetime as dt, shutil
import pyarrow as pa, pyarrow.parquet as pq, pyarrow.csv as pacsv, duckdb

ROOT = '/workspace/master-betting'
LAKE = f'{ROOT}/data/lake'
RAW = f'{LAKE}/_raw'
SDV = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download'
REFRESH = '--refresh' in sys.argv
HOLDOUT_START = '2026-12-28'  # rows on/after this date are kept but flagged is_holdout=1; research must filter
manifest = {'built_at_pt': dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'tables': {}, 'failures': []}

def fetch(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 0 and not REFRESH:
        return True
    for i in range(3):
        rc = subprocess.run(['curl', '-sSL', '--max-time', '120', '-o', dest + '.tmp', '-w', '%{http_code}', url], capture_output=True, text=True)
        if rc.stdout.strip() == '200' and os.path.exists(dest + '.tmp') and os.path.getsize(dest + '.tmp') > 0:
            os.replace(dest + '.tmp', dest)
            return True
        time.sleep(2 * (i + 1))
    if os.path.exists(dest + '.tmp'):
        os.remove(dest + '.tmp')
    manifest['failures'].append({'url': url, 'code': rc.stdout.strip()})
    return False

def write_part(sport, table, season, tbl, source):
    d = f'{LAKE}/sport={sport}/table={table}/season={season}'
    os.makedirs(d, exist_ok=True)
    p = f'{d}/part.parquet'
    pq.write_table(tbl, p, compression='zstd')
    manifest['tables'].setdefault(f'{sport}/{table}', {})[str(season)] = {
        'rows': tbl.num_rows, 'bytes': os.path.getsize(p), 'source': source,
        'sha256': hashlib.sha256(open(p, 'rb').read()).hexdigest()}

def drop_heavy(tbl, cols):
    keep = [c for c in tbl.column_names if c not in cols]
    return tbl.select(keep)

HEAVY = {'game_json', 'game_json_url', 'PBP', 'team_box', 'player_box', 'skater_box', 'goalie_box', 'game_info',
         'game_rosters', 'scoring', 'penalties', 'scratches', 'linescore', 'three_stars', 'shifts', 'officials',
         'shots_by_period', 'shootout', 'home_linescores', 'away_linescores', 'home_logo', 'away_logo'}

def add_holdout_flag(tbl, datecol):
    if datecol not in tbl.column_names:
        return tbl
    c = duckdb.connect()
    c.register('t', tbl)
    return c.sql(f"select *, case when substr(cast({datecol} as varchar),1,10) >= '{HOLDOUT_START}' then 1 else 0 end as is_holdout from t").to_arrow_table()

# ---------- NFL: nflverse schedules with closing spread/total/moneylines 1999-2026 ----------
p = f'{RAW}/nfl/games.csv'
if fetch('https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv', p):
    t = pacsv.read_csv(p, convert_options=pacsv.ConvertOptions(strings_can_be_null=True))
    t = add_holdout_flag(t, 'gameday')
    for s in sorted(set(t.column('season').to_pylist())):
        c = duckdb.connect(); c.register('t', t)
        write_part('nfl', 'games', s, c.sql(f'select * from t where season={s}').to_arrow_table(), 'nflverse schedules/games.csv')

# ---------- NBA / NCAAB / NHL schedules (ESPN via sportsdataverse) ----------
for sport, tag, prefix, seasons, datecol in [
    ('nba', 'espn_nba_schedules', 'nba_schedule', range(2003, 2028), 'game_date'),
    ('ncaab', 'espn_mens_college_basketball_schedules', 'mbb_schedule', range(2003, 2028), 'game_date'),
    ('nhl', 'nhl_schedules', 'nhl_schedule', range(2011, 2028), 'game_date'),
]:
    for s in seasons:
        p = f'{RAW}/{sport}/{prefix}_{s}.parquet'
        if not fetch(f'{SDV}/{tag}/{prefix}_{s}.parquet', p):
            continue
        try:
            t = pq.read_table(p)
        except Exception as e:
            manifest['failures'].append({'file': p, 'err': str(e)[:200]}); continue
        t = drop_heavy(t, HEAVY)
        t = add_holdout_flag(t, datecol if datecol in t.column_names else 'date')
        write_part(sport, 'schedule', s, t, f'sportsdataverse {tag}')

# ---------- NCAAF schedules (cfbfastR) ----------
for s in range(2001, 2027):
    p = f'{RAW}/ncaaf/cfb_schedules_{s}.parquet'
    if not fetch(f'{SDV}/cfb_schedules/cfb_schedules_{s}.parquet', p):
        continue
    t = pq.read_table(p)
    t = add_holdout_flag(t, 'start_date')
    write_part('ncaaf', 'schedule', s, t, 'sportsdataverse cfb_schedules')

# ---------- NHL team season summaries (MoneyPuck) ----------
for s in range(2008, 2027):
    p = f'{RAW}/nhl/moneypuck_teams_{s}.csv'
    if not fetch(f'https://moneypuck.com/moneypuck/playerData/seasonSummary/{s}/regular/teams.csv', p):
        continue
    try:
        t = pacsv.read_csv(p)
    except Exception as e:
        manifest['failures'].append({'file': p, 'err': str(e)[:200]}); continue
    write_part('nhl', 'moneypuck_team_season', s, t, 'moneypuck seasonSummary teams.csv')


# ---------- Player box scores (minutes/role for props), multi-season ----------
for sport, tag, seasons, datecol in [
    ('nba', 'espn_nba_player_boxscores', range(2003, 2028), 'game_date'),
    ('ncaab', 'espn_mens_college_basketball_player_boxscores', range(2005, 2028), 'game_date'),
    ('nhl', 'nhl_player_boxscores', range(2011, 2028), 'game_date'),
    ('nfl', 'espn_nfl_player_box', range(2002, 2027), 'game_date'),
]:
    for s in seasons:
        p = f'{RAW}/{sport}/player_box_{s}.parquet'
        if not fetch(f'{SDV}/{tag}/player_box_{s}.parquet', p):
            continue
        try:
            t = pq.read_table(p)
        except Exception as e:
            manifest['failures'].append({'file': p, 'err': str(e)[:200]}); continue
        if t.num_rows == 0:
            continue
        dc = next((c for c in [datecol, 'game_date', 'game_date_time', 'start_date', 'date'] if c in t.column_names), None)
        if dc:
            t = add_holdout_flag(t, dc)
        write_part(sport, 'player_box', s, t, f'sportsdataverse {tag}')

# ---------- MLB schedules ----------
for s in range(2000, 2027):
    p = f'{RAW}/mlb/mlb_schedule_{s}.parquet'
    if not fetch(f'{SDV}/mlb_schedules/mlb_schedule_{s}.parquet', p):
        continue
    t = pq.read_table(p)
    dc = next((c for c in ['game_date', 'date', 'start_date'] if c in t.column_names), None)
    if dc:
        t = add_holdout_flag(t, dc)
    write_part('mlb', 'schedule', s, t, 'sportsdataverse mlb_schedules')

# ---------- MLB Retrosheet game logs (results + lines where present) ----------
import zipfile, io
for s in range(2000, 2026):
    z = f'{RAW}/mlb/gl{s}.zip'
    if not fetch(f'https://www.retrosheet.org/gamelogs/gl{s}.zip', z):
        continue
    try:
        zf = zipfile.ZipFile(z)
        name = [n for n in zf.namelist() if n.lower().endswith('.txt')][0]
        txt = zf.read(name)
        tmp = f'{RAW}/mlb/gl{s}.txt'
        open(tmp, 'wb').write(txt)
        t = pacsv.read_csv(tmp, read_options=pacsv.ReadOptions(column_names=[f'c{i}' for i in range(161)]), parse_options=pacsv.ParseOptions())
        cols = ['date','game_number','day_of_week','visiting_team','visiting_league','visiting_game_number','home_team','home_league','home_game_number','visiting_score','home_score','length_outs']
        ren = {old: (cols[i] if i < len(cols) else old) for i, old in enumerate(t.column_names)}
        t = t.rename_columns([ren[c] for c in t.column_names])
        write_part('mlb', 'retrosheet_gamelog', s, t, 'retrosheet.org gamelogs')
    except Exception as e:
        manifest['failures'].append({'file': z, 'err': str(e)[:200]})

# ---------- Existing local multi-season assets, registered by reference (no copy) ----------
refs = {
    'ncaab/closing_lines_local': f'{ROOT}/data/cbb/closing_lines.parquet',
    'ncaab/games_local': f'{ROOT}/data/cbb/games.parquet',
    'ncaab/team_box_local': f'{ROOT}/data/cbb/team_box_*.parquet',
    'odds_api_historical/game_snapshots': f'{ROOT}/data/odds_api_historical/game_snapshots/sport=*/snap_*.parquet',
    'odds_api_historical/event_odds': f'{ROOT}/data/odds_api_historical/event_odds/sport=*/kind=*/*.parquet',
    'game_lines_db (sqlite, read-only)': f'{ROOT}/data/game_lines.db',
}
manifest['registered_local'] = {k: v for k, v in refs.items()}
os.makedirs(LAKE, exist_ok=True)
json.dump(manifest, open(f'{LAKE}/manifest.json', 'w'), indent=1)

# DuckDB catalog views
c = duckdb.connect(f'{LAKE}/lake.duckdb')
for sport in ['nfl', 'nba', 'nhl', 'ncaab', 'ncaaf', 'mlb']:
    base = f'{LAKE}/sport={sport}'
    if not os.path.isdir(base):
        continue
    for tb in sorted(os.listdir(base)):
        name = f"{sport}_{tb.split('=',1)[1]}"
        c.execute(f"create or replace view {name} as select * from read_parquet('{base}/{tb}/season=*/*.parquet', hive_partitioning=true)")
for s in ['nba', 'nfl', 'nhl', 'ncaab', 'ncaaf', 'mlb']:
    g = f'{ROOT}/data/odds_api_historical/game_snapshots/sport={s}/*.parquet'
    import glob
    if glob.glob(g):
        c.execute(f"create or replace view oddsapi_{s}_game_snapshots as select * from read_parquet('{g}')")
    e = f'{ROOT}/data/odds_api_historical/event_odds/sport={s}/kind=*/*.parquet'
    if glob.glob(e):
        c.execute(f"create or replace view oddsapi_{s}_event_odds as select * from read_parquet('{e}', hive_partitioning=true)")
if os.path.exists(f'{ROOT}/data/cbb/closing_lines.parquet'):
    c.execute(f"create or replace view ncaab_closing_lines as select * from read_parquet('{ROOT}/data/cbb/closing_lines.parquet')")
print(c.sql('select table_name from information_schema.tables order by 1').fetchall())
c.close()
tot = sum(v['bytes'] for t in manifest['tables'].values() for v in t.values())
print('lake bytes', tot, 'failures', len(manifest['failures']))
for k, v in manifest['tables'].items():
    print(k, 'seasons', len(v), min(v), max(v), 'rows', sum(x['rows'] for x in v.values()))

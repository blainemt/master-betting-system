import duckdb, glob, gzip, json
con = duckdb.connect('/workspace/master-betting/data/lake/lake.duckdb', read_only=True)

queries = {
  'nba_espn': "SELECT season, COUNT(DISTINCT game_id) as g, COUNT(home_spread) as sp, COUNT(total) as tot, COUNT(home_ml) as ml FROM nba_closing_lines_espn WHERE game_date < '2026-12-28' GROUP BY season ORDER BY season",
  'nfl_games': "SELECT season, COUNT(*) as g, COUNT(spread_line) as sp, COUNT(total_line) as tot, COUNT(home_moneyline) as ml FROM nfl_games WHERE gameday < '2026-12-28' AND home_score IS NOT NULL GROUP BY season ORDER BY season",
  'ncaab_close': "SELECT season, COUNT(DISTINCT game_id) as g, COUNT(home_spread) as sp, COUNT(total) as tot, COUNT(home_ml) as ml FROM ncaab_closing_lines GROUP BY season ORDER BY season",
  'ncaaf_espn': "SELECT season, COUNT(DISTINCT game_id) as g, COUNT(home_spread) as sp, COUNT(total) as tot, COUNT(home_ml) as ml FROM ncaaf_closing_lines_espn WHERE game_date < '2026-12-28' GROUP BY season ORDER BY season",
  'nhl_gold': "SELECT season, COUNT(DISTINCT game_id) as g, MIN(game_date) as mn, MAX(game_date) as mx FROM gold_nhl_team_features WHERE game_date < '2026-12-28' GROUP BY season ORDER BY season",
  'mlb_gold': "SELECT season, COUNT(DISTINCT game_id) as g, MIN(game_date) as mn, MAX(game_date) as mx FROM gold_mlb_team_features WHERE game_date < '2026-12-28' GROUP BY season ORDER BY season",
}
for k, q in queries.items():
    print(f'=== {k} ===')
    rows = con.execute(q).fetchall()
    for r in rows[-8:]:
        print(' ', r)
    print(f'  (total seasons: {len(rows)})')

# Check oddsapi_nhl_game_snapshots sample
print('=== oddsapi_nhl_game_snapshots sample ===')
print(con.execute('DESCRIBE oddsapi_nhl_game_snapshots').fetchall())
print(con.execute("SELECT * FROM oddsapi_nhl_game_snapshots WHERE commence_time < '2026-12-28' LIMIT 3").fetchall())

# Check MLB afl18_unseen count
mlb_files = sorted(glob.glob('/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*.json.gz'))
print(f'=== MLB afl18_unseen files: {len(mlb_files)} ===')
if mlb_files:
    with gzip.open(mlb_files[0], 'rt') as f:
        d = json.load(f)
    print('  sample type:', type(d), 'len:', len(d) if isinstance(d, (list, dict)) else None)
    if isinstance(d, dict): print('  keys:', list(d.keys())[:10])
    elif isinstance(d, list) and d: print('  item0 keys:', list(d[0].keys())[:10])

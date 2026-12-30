import duckdb
con = duckdb.connect('/workspace/master-betting/data/lake/lake.duckdb', read_only=True)

for t in ['nfl_games', 'gold_nba_team_features', 'gold_nhl_team_features', 'gold_ncaab_team_features', 'gold_ncaaf_team_features', 'gold_mlb_team_features', 'nba_closing_lines_espn', 'ncaab_closing_lines', 'ncaaf_closing_lines_espn']:
    cols = [r[0] for r in con.execute(f'DESCRIBE {t}').fetchall()]
    print(f'=== {t} ({len(cols)} cols) ===')
    print(cols)

print('\n=== oddsapi_*_event_odds markets (pre-holdout < 2026-12-28) ===')
for sp in ['nba','nfl','nhl','ncaab','ncaaf']:
    t = f'oddsapi_{sp}_event_odds'
    rows = con.execute(f"SELECT market, COUNT(*) as n, COUNT(DISTINCT event_id) as ev, MIN(commence_time) as mn, MAX(commence_time) as mx FROM {t} WHERE commence_time < '2026-12-28' GROUP BY market ORDER BY n DESC LIMIT 12").fetchall()
    print(f'-- {t}:')
    for r in rows:
        print('  ', r)

print('\n=== oddsapi_*_game_snapshots markets (pre-holdout < 2026-12-28) ===')
for sp in ['nba','nfl','nhl','ncaab','ncaaf']:
    t = f'oddsapi_{sp}_game_snapshots'
    rows = con.execute(f"SELECT market, COUNT(*) as n, COUNT(DISTINCT event_id) as ev, MIN(commence_time) as mn, MAX(commence_time) as mx FROM {t} WHERE commence_time < '2026-12-28' GROUP BY market ORDER BY n DESC LIMIT 6").fetchall()
    print(f'-- {t}:')
    for r in rows:
        print('  ', r)

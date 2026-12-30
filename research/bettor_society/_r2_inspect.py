import duckdb, glob, os

con = duckdb.connect('/workspace/master-betting/data/lake/lake.duckdb', read_only=True)

print('=== ODDSAPI EVENT ODDS ALT LINES (0.87-0.92 implied: price -1150..-670) ===')
for sp in ['nba', 'ncaab', 'nfl']:
    t = f'oddsapi_{sp}_event_odds'
    r = con.execute(f"""
        SELECT market, COUNT(*) as rows, COUNT(DISTINCT event_id) as ev
        FROM {t}
        WHERE commence_time < '2026-12-28' AND price BETWEEN -1150 AND -670
        GROUP BY 1 ORDER BY 2 DESC LIMIT 8
    """).fetchall()
    print(f'{sp} 0.87-0.92 alts:', r)

print('\n=== MAIN_LINE_75 PIT DATASETS ===')
for sp in ['nba', 'ncaab', 'nfl']:
    p = f'/workspace/master-betting/research/main_line_75/datasets/{sp}_games_pit.parquet'
    if os.path.exists(p):
        cols = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()]
        cnt = con.execute(f"SELECT COUNT(*), MIN(game_date), MAX(game_date) FROM read_parquet('{p}')").fetchone()
        print(f'{sp}_games_pit: {cnt} | cols({len(cols)})={cols}')

print('\n=== FREEBUFF / LLM DISPATCHER ===')
for pat in ['/workspace/master-betting/research/ops/llm_routine_dispatcher/*', '/workspace/master-betting/research/freebuff*']:
    print(pat, '->', sorted(glob.glob(pat))[:10])

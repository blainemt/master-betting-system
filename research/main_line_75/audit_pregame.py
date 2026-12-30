import duckdb, pandas as pd
con = duckdb.connect('/workspace/master-betting/data/lake/lake.duckdb', read_only=True)
for sp in ['nba', 'nhl', 'ncaaf', 'nfl', 'ncaab']:
    t = f'oddsapi_{sp}_game_snapshots'
    r = con.execute(f"""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN snapshot_ts < commence_time THEN 1 ELSE 0 END) AS pregame,
            SUM(CASE WHEN snapshot_ts >= commence_time THEN 1 ELSE 0 END) AS ingame_or_post,
            COUNT(DISTINCT CASE WHEN snapshot_ts < commence_time THEN event_id END) AS pre_ev,
            COUNT(DISTINCT event_id) AS all_ev
        FROM {t} WHERE commence_time < '2026-12-28'
    """).fetchone()
    print(f'{t}: total={r[0]:,}, pregame={r[1]:,}, ingame/post={r[2]:,}, pre_ev={r[3]:,}/{r[4]:,}')

# Also check per-season NBA ESPN vs OddsAPI ML accuracy
nba = pd.read_parquet('/workspace/master-betting/research/main_line_75/datasets/nba_games_pit.parquet')
for s, g in nba.groupby('season'):
    m = g['p_mkt_ml_home'].notna() & g['y_ml_home'].notna()
    acc = ((g.loc[m, 'p_mkt_ml_home'] >= 0.5) == g.loc[m, 'y_ml_home']).mean()
    print(f'  NBA season {s}: n={m.sum()}, mkt_ml_acc={acc:.4f}')

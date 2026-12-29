import duckdb, shutil
P='research/runpod_gpu/payload/'
con=duckdb.connect(); con.execute("SET memory_limit='600MB'"); con.execute("SET threads=2")
cols=[r[0] for r in con.execute("DESCRIBE SELECT * FROM 'research/freebuff_runs/fs_parlay_legs.parquet'").fetchall()]
keep=['leg_id','sport','season','date','gid','player_key','market','side','line','alt_dist','ask','fair','hit','price_source','actual']+[c for c in cols if c.startswith('f_') and c not in ('f_p_model','f_p_market')]
sel=', '.join('"'+c+'"' for c in keep)
con.execute(f"COPY (SELECT {sel} FROM 'research/freebuff_runs/fs_parlay_legs.parquet') TO '{P}fs_parlay_legs.parquet' (FORMAT parquet, COMPRESSION zstd)")
print('legs', con.execute(f"select count(*) from '{P}fs_parlay_legs.parquet'").fetchone(), len(keep), flush=True)
ncols=['gid','pid','team','opp','home','date','season','y_goals','close_tot','backup','opp_backup','goalie_b2b','opp_goalie_b2b','team_gf10','team_ga10','opp_team_gf10','opp_team_ga10']
con.execute(f"COPY (SELECT {', '.join(ncols)} FROM 'research/freebuff_runs/fs_nhl_dataset.parquet') TO '{P}fs_nhl_dataset.parquet' (FORMAT parquet, COMPRESSION zstd)")
shutil.copy('research/loss_autopsy/legs_all.jsonl', P+'kalshi_graded_legs.jsonl')
shutil.copy('research/dabble_tracking/backtest_gb151/backtest_results.json', P+'dabble_v21_backtest_results.json')
shutil.copy('research/dabble_tracking/results_ledger.csv', P+'dabble_results_ledger.csv')
print('done', flush=True)

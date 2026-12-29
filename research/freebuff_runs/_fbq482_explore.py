#!/usr/bin/env python3
"""Temporary exploration for FBQ-482 archetype sizes and empirical correlations."""
import duckdb, numpy as np, pandas as pd

con = duckdb.connect()
L = "fs_parlay_legs.parquet"

# ---------------- NBA legs ----------------
nba = con.execute(f"""
WITH x AS (
 SELECT gid, season, date, player_key, market, side, line, fair, ask, hit
 FROM '{L}' WHERE sport='NBA' AND price_source='consensus_main'
),
p AS (
 SELECT gid, season, date, player_key, market,
  MAX(CASE WHEN side='YES' THEN line END) line,
  MAX(CASE WHEN side='YES' THEN fair END) fair_yes,
  MAX(CASE WHEN side='NO' THEN fair END) fair_no,
  MAX(CASE WHEN side='YES' THEN ask END) ask_yes,
  MAX(CASE WHEN side='NO' THEN ask END) ask_no,
  MAX(CASE WHEN side='YES' THEN hit END) hit_yes
 FROM x GROUP BY 1,2,3,4,5
)
SELECT * FROM p
""").fetchdf()
tm = con.execute("SELECT gid, player, team FROM 'fs_nba_base.parquet'").fetchdf()
tm['player_key'] = tm['player'].astype(str).str.lower().str.strip()
tm['gid'] = tm['gid'].astype(str)
tm = tm.drop_duplicates(['gid', 'player_key'])
nba['gid'] = nba['gid'].astype(str)
nba = nba.merge(tm[['gid', 'player_key', 'team']], on=['gid', 'player_key'], how='left')
nba['side'] = np.where(nba['fair_yes'] >= nba['fair_no'], 'YES', 'NO')
nba['p'] = np.where(nba['side'] == 'YES', nba['fair_yes'], nba['fair_no'])
nba['ask_sel'] = np.where(nba['side'] == 'YES', nba['ask_yes'], nba['ask_no'])
nba['hit_sel'] = np.where(nba['side'] == 'YES', nba['hit_yes'], 1 - nba['hit_yes'])
print("NBA legs", len(nba), "team missing", nba.team.isna().sum())

# same player 3-market (pts/ast/tpm)
a = nba[nba.market.isin(['pts', 'ast', 'tpm'])]
wide = a.pivot_table(index=['gid', 'date', 'player_key', 'season'], columns='market',
                     values=['p', 'hit_sel'], aggfunc='first')
wide = wide.dropna(subset=[('hit_sel', 'pts'), ('hit_sel', 'ast'), ('hit_sel', 'tpm')])
print("same-player 3mk wide:", len(wide), wide.groupby(level=3).size().to_dict())
for m1, m2 in [('pts', 'ast'), ('pts', 'tpm'), ('ast', 'tpm')]:
    x = wide[('hit_sel', m1)].to_numpy(float)
    y = wide[('hit_sel', m2)].to_numpy(float)
    print(f"  {m1}-{m2}: corr={np.corrcoef(x, y)[0,1]:.3f} mean_p={wide[('p',m1)].mean():.3f}/{wide[('p',m2)].mean():.3f} "
          f"joint={np.mean(x*y):.3f}")
all3 = wide[('hit_sel', 'pts')] * wide[('hit_sel', 'ast')] * wide[('hit_sel', 'tpm')]
ind3 = wide[('p', 'pts')] * wide[('p', 'ast')] * wide[('p', 'tpm')]
print("  P(all3 obs)=", all3.mean(), "P(indep pred)=", ind3.mean(), "ratio=", all3.mean()/ind3.mean())

# teammate structure: players per team-game with markets
print("players per team-game:", nba.groupby(['gid', 'team'])['player_key'].nunique().describe().to_dict())
# how many team-games have >=2 creators (ast) and >=2 wings (pts+tpm)
ast = nba[nba.market == 'ast'].sort_values('line', ascending=False)
print("team-games with >=2 ast legs:", (ast.groupby(['gid', 'team']).size() >= 2).sum())
wing = nba[nba.market.isin(['pts', 'tpm'])].pivot_table(index=['gid', 'team', 'player_key'], columns='market',
                                                         values='p', aggfunc='first').dropna()
print("players with pts+tpm:", len(wing))
print("team-games with >=2 pts+tpm wings:", (wing.groupby(level=[0, 1]).size() >= 2).sum())

# ---------------- NHL legs ----------------
nhl = con.execute(f"""
WITH x AS (
 SELECT gid, season, date, player_key, market, side, line, fair, ask, hit
 FROM '{L}' WHERE sport='NHL' AND price_source='book_contract'
),
p AS (
 SELECT gid, season, date, player_key, market, line,
  MAX(CASE WHEN side='YES' THEN fair END) fair_yes,
  MAX(CASE WHEN side='NO' THEN fair END) fair_no,
  MAX(CASE WHEN side='YES' THEN ask END) ask_yes,
  MAX(CASE WHEN side='NO' THEN ask END) ask_no,
  MAX(CASE WHEN side='YES' THEN hit END) hit_yes
 FROM x GROUP BY 1,2,3,4,5,6
)
SELECT *, abs(fair_yes-0.5) dist FROM p
""").fetchdf()
nhl = nhl.sort_values(['gid', 'player_key', 'market', 'dist']).drop_duplicates(['gid', 'player_key', 'market'])
nhl['side'] = np.where(nhl.fair_yes >= nhl.fair_no, 'YES', 'NO')
nhl['p'] = np.where(nhl.side == 'YES', nhl.fair_yes, nhl.fair_no)
nhl['ask_sel'] = np.where(nhl.side == 'YES', nhl.ask_yes, nhl.ask_no)
nhl['hit_sel'] = np.where(nhl.side == 'YES', nhl.hit_yes, 1 - nhl.hit_yes)
nhm = con.execute("SELECT gid, name, team FROM 'fs_nhl_dataset.parquet'").fetchdf()
nhm['player_key'] = nhm['name'].astype(str).str.lower().str.strip()
nhm['gid'] = nhm['gid'].astype(str)
nhm = nhm.drop_duplicates(['gid', 'player_key'])
nhl['gid'] = nhl['gid'].astype(str)
nhl = nhl.merge(nhm[['gid', 'player_key', 'team']], on=['gid', 'player_key'], how='left')
print("\nNHL legs main", len(nhl), "team missing", nhl.team.isna().sum())
print("NHL legs by season/market:", nhl.groupby(['season', 'market']).size().to_dict())
print("NHL legs per team-game:", nhl.groupby(['gid', 'team']).size().value_counts().sort_index().to_dict())
both = nhl.groupby(['gid', 'team', 'player_key'])['market'].nunique().eq(2).groupby(level=[0, 1]).sum()
print("NHL team-games with both-market players dist:", both.value_counts().sort_index().to_dict())

# ---------------- F3 quote log ----------------
SNAP = "/workspace/master-betting/research/model_continuous/quote_time_log/log/*.parquet"
print("\nF3 NBA series/lines:")
print(con.execute(f"""SELECT series, COUNT(*) rows, COUNT(DISTINCT ticker) tickers,
 COUNT(DISTINCT ticker||'|'||IFNULL(CAST(line AS VARCHAR),'')) tl
FROM read_parquet('{SNAP}', union_by_name=true) WHERE sport='NBA' AND pregame=true AND ask_valid=true
 AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') GROUP BY 1""").fetchdf().to_string())
print("\nF3 quote sample:")
print(con.execute(f"""SELECT ticker, series, game_key, player, team, line, side, bid, ask, minutes_to_tip, game_start_utc, injury_status
FROM read_parquet('{SNAP}', union_by_name=true) WHERE sport='NBA' AND series='KXNBAPTS' AND pregame=true LIMIT 5""").fetchdf().to_string())
print("\nF3 NHL series/lines:")
print(con.execute(f"""SELECT series, line, COUNT(DISTINCT ticker) tickers FROM read_parquet('{SNAP}', union_by_name=true)
WHERE sport='NHL' AND pregame=true AND ask_valid=true GROUP BY 1,2 ORDER BY 1,2""").fetchdf().to_string())
print("\nF3 totals lines:")
print(con.execute(f"""SELECT sport, series, COUNT(*), AVG(line), MIN(line), MAX(line) FROM read_parquet('{SNAP}', union_by_name=true)
WHERE pregame=true AND main_line_rank=1 AND series IN ('KXNBATOTAL','KXNHLTOTAL','KXNBASPREAD') GROUP BY 1,2""").fetchdf().to_string())

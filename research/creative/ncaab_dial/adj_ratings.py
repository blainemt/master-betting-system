#!/usr/bin/env python3
"""Point-in-time opponent-adjusted efficiency, tempo and Four Factors for NCAAB.
Ratings for a game use only games strictly before that game's date, within the same season.
KenPom-style: iterative adjustment of offense/defense for opponent strength.
"""
import duckdb
con = duckdb.connect(); con.execute("SET memory_limit='900MB'; SET threads=2;")
con.execute("""
CREATE TABLE tb AS
SELECT CAST(game_id AS VARCHAR) game_id, season, CAST(game_date AS DATE) game_date,
       CAST(team_id AS VARCHAR) team_id, CAST(opponent_team_id AS VARCHAR) opp_id,
       team_score pts, opponent_team_score opp_pts,
       field_goals_attempted fga, offensive_rebounds orb, turnovers tov, free_throws_attempted fta,
       field_goals_made fgm, three_point_field_goals_made fg3m, free_throws_made ftm,
       opponent_team_id
FROM read_parquet('data/lake/sport=ncaab/table=team_box/season=*/*.parquet', hive_partitioning=true, union_by_name=true)
WHERE season BETWEEN 2014 AND 2027 AND team_score IS NOT NULL AND opponent_team_score IS NOT NULL
""")
# opponent box stats
con.execute("""
CREATE TABLE g AS
SELECT a.game_id, a.season, a.game_date, a.team_id, a.opp_id,
       a.pts, a.opp_pts,
       (a.fga - coalesce(a.orb,0) + coalesce(a.tov,0) + 0.475*coalesce(a.fta,0)) AS poss,
       (b.fga - coalesce(b.orb,0) + coalesce(b.tov,0) + 0.475*coalesce(b.fta,0)) AS opp_poss,
       a.fgm, a.fg3m, a.fga, a.fta, a.tov, a.orb,
       b.fgm opp_fgm, b.fg3m opp_fg3m, b.fga opp_fga, b.fta opp_fta, b.tov opp_tov, b.orb opp_orb,
FROM tb a JOIN tb b ON a.game_id=b.game_id AND a.team_id=b.opp_id
""")
con.execute("""
CREATE TABLE gg AS
SELECT *,
  100.0 * pts / nullif((poss+opp_poss)/2, 0) AS oe,
  100.0 * opp_pts / nullif((poss+opp_poss)/2, 0) AS de,
  (poss+opp_poss)/2 AS tempo,
  (fgm + 0.5*fg3m) / nullif(fga,0) AS efg,
  tov / nullif(poss,0) AS to_rate,
  orb / nullif(orb + opp_orb, 0) AS or_rate,
  fta / nullif(fga,0) AS ftr
FROM g
WHERE poss > 30 AND opp_poss > 30
""")
print(con.execute("select season, count(*)/2 games, round(avg(oe),1) oe, round(avg(tempo),1) tempo from gg group by 1 order by 1").df().to_string())

# season-to-date team stats before each date
con.execute("""
CREATE TABLE dates AS SELECT DISTINCT season, game_date FROM gg
""")
# team cumulative before date
con.execute("""
CREATE TABLE team_day AS
SELECT d.season, d.game_date, t.team_id,
       avg(t.oe) oe, avg(t.de) de, avg(t.tempo) tempo,
       avg(t.efg) efg, avg(t.to_rate) to_rate, avg(t.or_rate) or_rate, avg(t.ftr) ftr,
       count(*) n
FROM dates d
JOIN gg t ON t.season=d.season AND t.game_date < d.game_date
GROUP BY 1,2,3
""")
print("team_day", con.execute("select count(*) from team_day").fetchone())

# opponent schedule strength before date: average opponent raw de/oe
con.execute("""
CREATE TABLE opp_strength AS
SELECT d.season, d.game_date, t.team_id,
       avg(o.de) opp_de, avg(o.oe) opp_oe, avg(o.tempo) opp_tempo, count(*) n
FROM dates d
JOIN gg t ON t.season=d.season AND t.game_date < d.game_date
JOIN team_day o ON o.season=d.season AND o.game_date=d.game_date AND o.team_id=t.opp_id
GROUP BY 1,2,3
""")
con.execute("""
CREATE TABLE lg AS
SELECT season, game_date, avg(oe) lg_oe, avg(tempo) lg_tempo FROM team_day GROUP BY 1,2
""")
con.execute("""
COPY (
SELECT td.season, td.game_date, td.team_id, td.n,
       td.oe, td.de, td.tempo,
       td.oe - (os.opp_de - lg.lg_oe) AS adj_oe,
       td.de - (os.opp_oe - lg.lg_oe) AS adj_de,
       (td.oe - (os.opp_de - lg.lg_oe)) - (td.de - (os.opp_oe - lg.lg_oe)) AS adj_em,
       td.tempo - (os.opp_tempo - lg.lg_tempo) AS adj_tempo,
       td.efg, td.to_rate, td.or_rate, td.ftr
FROM team_day td
LEFT JOIN opp_strength os USING (season, game_date, team_id)
LEFT JOIN lg USING (season, game_date)
) TO 'research/creative/ncaab_dial/adj_ratings_pit.parquet' (FORMAT PARQUET)
""")
print(con.execute("select season, count(*) n, round(avg(adj_oe),1), round(avg(n),1) prior from 'research/creative/ncaab_dial/adj_ratings_pit.parquet' group by 1 order by 1").df().to_string())

"""NBA multi-season main-line prop groups. Excludes slates on/after 2026-12-28."""
import duckdb
con = duckdb.connect()
con.execute("SET memory_limit='1500MB'; SET threads=2;")
con.execute("""
CREATE TABLE raw AS
SELECT *, CAST(slate_date_et AS DATE) AS slate
FROM 'research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet'
WHERE is_pregame AND hours_before_commence >= 0 AND CAST(slate_date_et AS DATE) < DATE '2026-12-28'
""")
con.execute("""
CREATE TABLE close AS
SELECT * FROM raw QUALIFY row_number() OVER (PARTITION BY event_id, book, market, player, line ORDER BY snapshot_ts DESC) = 1
""")
con.execute("""
CREATE TABLE open_ AS
SELECT * FROM raw QUALIFY row_number() OVER (PARTITION BY event_id, book, market, player, line ORDER BY snapshot_ts ASC) = 1
""")
con.execute("""
CREATE TABLE g AS
SELECT c.event_id, c.market, c.player, any_value(c.slate) slate, any_value(c.home) home, any_value(c.away) away,
       median(c.line) line, avg(c.over_fair_novig) p_over, count(DISTINCT c.book) nbooks,
       median(o.line) line_open, avg(o.over_fair_novig) p_over_open
FROM close c
LEFT JOIN open_ o USING (event_id, book, market, player, line)
GROUP BY 1,2,3
""")
print(con.execute("select count(*), min(slate), max(slate) from g").fetchall())
con.execute("""
CREATE TABLE box AS
SELECT game_id, CAST(game_date AS DATE) game_date, athlete_id, athlete_display_name, team_abbreviation, home_away,
       minutes, points, rebounds, assists, three_point_field_goals_made AS threes, did_not_play, starter, season,
       lower(regexp_replace(regexp_replace(strip_accents(athlete_display_name), '[^A-Za-z ]', '', 'g'), '\b(jr|sr|ii|iii|iv)\b', '', 'g')) AS pname_raw
FROM read_parquet('data/lake/sport=nba/table=player_box/season=*/part.parquet', hive_partitioning=true)
WHERE season BETWEEN 2024 AND 2026
""")
con.execute("""
CREATE TABLE m AS
SELECT g.*, b.game_id, b.athlete_id, b.team_abbreviation, b.home_away, b.minutes, b.starter, b.season, b.did_not_play,
  CASE g.market WHEN 'player_points' THEN b.points WHEN 'player_rebounds' THEN b.rebounds
       WHEN 'player_assists' THEN b.assists WHEN 'player_threes' THEN b.threes END AS actual,
  date_diff('day', g.slate, b.game_date) dd
FROM g JOIN box b
  ON trim(regexp_replace(b.pname_raw, '\s+', ' ', 'g')) = trim(regexp_replace(lower(regexp_replace(regexp_replace(strip_accents(g.player), '[^A-Za-z ]', '', 'g'), '\b(jr|sr|ii|iii|iv)\b', '', 'g')), '\s+', ' ', 'g'))
 AND b.game_date BETWEEN g.slate AND g.slate + 1
QUALIFY row_number() OVER (PARTITION BY g.event_id, g.market, g.player ORDER BY dd) = 1
""")
print("matched", con.execute("select count(*) from m").fetchone(), "of", con.execute("select count(*) from g").fetchone())
con.execute("""
COPY (
SELECT * EXCLUDE (dd),
  (actual > line) AS over_hit,
  (p_over >= 0.5) AS fav_over,
  CASE WHEN p_over >= 0.5 THEN actual > line ELSE actual < line END AS fav_hit,
  abs(p_over - 0.5) AS strength
FROM m
WHERE coalesce(did_not_play, false) = false AND coalesce(minutes,0) > 0
  AND actual IS NOT NULL AND line % 1 <> 0
) TO 'research/creative/nba_mainline/prop_groups.parquet' (FORMAT PARQUET)
""")
print(con.execute("""select season, count(*) n, round(avg(fav_hit::int),4) acc, round(avg(strength),4) str
 from 'research/creative/nba_mainline/prop_groups.parquet' group by 1 order by 1""").df().to_string())
print(con.execute("""select market, count(*) n, round(avg(fav_hit::int),4) acc
 from 'research/creative/nba_mainline/prop_groups.parquet' group by 1 order by 1""").df().to_string())

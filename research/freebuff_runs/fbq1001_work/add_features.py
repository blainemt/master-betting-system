#!/usr/bin/env python3
"""FBQ-1001: add pregame DuckDB/PBP-derived candidate features to filtered panel."""
import duckdb, pandas as pd, numpy as np
from pathlib import Path
ROOT=Path("/workspace/master-betting"); W=ROOT/"research/freebuff_runs/fbq1001_work"
con=duckdb.connect(); con.execute("SET threads=2; SET memory_limit='2GB'")
MAP="research/freebuff_runs/fbq988_work/kalshi_book_event_map_strict.parquet"

# event -> game codes/scores mapping (same alias logic)
ev = con.execute(f"""
WITH m AS (
  SELECT DISTINCT event_ticker, sport, (timezone('America/New_York', start::TIMESTAMPTZ))::DATE et_date,
    CASE WHEN sport='NBA' THEN CASE code_home WHEN 'UTA' THEN 'UTAH' WHEN 'NOP' THEN 'NO' WHEN 'GSW' THEN 'GS' WHEN 'LPHI' THEN 'PHI' WHEN 'SAS' THEN 'SA' WHEN 'NYK' THEN 'NY' WHEN 'WAS' THEN 'WSH' WHEN 'OR' THEN 'ORL' WHEN 'DA' THEN 'DAL' ELSE code_home END
         WHEN sport='NHL' THEN CASE code_home WHEN 'TB' THEN 'TBL' WHEN 'SJ' THEN 'SJS' WHEN 'LA' THEN 'LAK' WHEN 'NJ' THEN 'NJD' WHEN 'APHI' THEN 'PHI' WHEN 'EA' THEN 'SEA' WHEN 'FL' THEN 'FLA' ELSE code_home END
         WHEN sport='NFL' THEN CASE code_home WHEN 'LAR' THEN 'LA' WHEN 'IN' THEN 'CIN' WHEN 'AL' THEN 'BAL' WHEN 'JAC' THEN 'JAX' WHEN 'TBB' THEN 'TB' WHEN 'KCC' THEN 'KC' ELSE code_home END
         ELSE code_home END ch,
    CASE WHEN sport='NBA' THEN CASE code_away WHEN 'UTA' THEN 'UTAH' WHEN 'NOP' THEN 'NO' WHEN 'GSW' THEN 'GS' WHEN 'LPHI' THEN 'PHI' WHEN 'SAS' THEN 'SA' WHEN 'NYK' THEN 'NY' WHEN 'WAS' THEN 'WSH' WHEN 'OR' THEN 'ORL' WHEN 'DA' THEN 'DAL' ELSE code_away END
         WHEN sport='NHL' THEN CASE code_away WHEN 'TB' THEN 'TBL' WHEN 'SJ' THEN 'SJS' WHEN 'LA' THEN 'LAK' WHEN 'NJ' THEN 'NJD' WHEN 'APHI' THEN 'PHI' WHEN 'EA' THEN 'SEA' WHEN 'FL' THEN 'FLA' ELSE code_away END
         WHEN sport='NFL' THEN CASE code_away WHEN 'LAR' THEN 'LA' WHEN 'IN' THEN 'CIN' WHEN 'AL' THEN 'BAL' WHEN 'JAC' THEN 'JAX' WHEN 'TBB' THEN 'TB' WHEN 'KCC' THEN 'KC' ELSE code_away END
         ELSE code_away END ca
  FROM read_parquet('{MAP}') WHERE sport IN ('NBA','NHL','NFL')
)
SELECT m.sport, m.event_ticker, m.et_date, m.ch, m.ca,
       coalesce(g1.home_score, g2.home_score, g3.home_score) home_score,
       coalesce(g1.away_score, g2.away_score, g3.away_score) away_score
FROM m
LEFT JOIN read_parquet('research/runpod_gpu/batch19_build/data/nba_games.parquet') g1
  ON m.sport='NBA' AND m.et_date=CAST(g1.date AS DATE) AND m.ch=g1.home AND m.ca=g1.away
LEFT JOIN read_parquet('research/runpod_gpu/batch19_build/data/nhl_games.parquet') g2
  ON m.sport='NHL' AND m.et_date=CAST(g2.date AS DATE) AND m.ch=g2.home AND m.ca=g2.away
LEFT JOIN read_parquet('research/runpod_gpu/batch19_build/data/nfl_games.parquet') g3
  ON m.sport='NFL' AND m.et_date=CAST(g3.gameday AS DATE) AND m.ch=g3.home_team AND m.ca=g3.away_team
QUALIFY row_number() OVER (PARTITION BY m.sport, m.event_ticker ORDER BY m.et_date)=1
""").fetchdf()
ev["et_date"]=ev["et_date"].astype(str)

# team history from batch19 games
games=[]
for f,datecol,hc,ac in [("nba_games","date","home","away"),("nhl_games","date","home","away"),("nfl_games","gameday","home_team","away_team")]:
    g=con.execute(f"SELECT '{f.split('_')[0].upper()}' sport, CAST({datecol} AS DATE) dt, {hc} home, {ac} away, home_score, away_score FROM read_parquet('research/runpod_gpu/batch19_build/data/{f}.parquet') WHERE home_score IS NOT NULL").fetchdf()
    g["dt"]=g["dt"].astype(str)
    games.append(g)
games=pd.concat(games,ignore_index=True)
# long team rows
rows=[]
for side in ["home","away"]:
    opp="away" if side=="home" else "home"
    t=games[["sport","dt",side,opp,"home_score","away_score"]].copy()
    t.columns=["sport","dt","team","opp","home_score","away_score"]
    t["score"]=np.where(side=="home",t.home_score,t.away_score)
    t["opp_score"]=np.where(side=="home",t.away_score,t.home_score)
    rows.append(t[["sport","dt","team","score","opp_score"]])
th=pd.concat(rows,ignore_index=True).drop_duplicates(["sport","dt","team"]).sort_values(["sport","team","dt"])
th["margin"]=th.score-th.opp_score; th["total"]=th.score+th.opp_score
th["prev_dt"]=th.groupby(["sport","team"]).dt.shift(1)
th["rest_days"]=(pd.to_datetime(th.dt)-pd.to_datetime(th.prev_dt)).dt.days
th["b2b"]=(th.rest_days<=1).astype(float)
# prior5 excluding current game (shift so current not included)
th["prior5_margin"]=th.groupby(["sport","team"]).margin.transform(lambda x: x.shift(1).rolling(5,min_periods=2).mean())
th["prior5_total"]=th.groupby(["sport","team"]).total.transform(lambda x: x.shift(1).rolling(5,min_periods=2).mean())
th["prior5_for"]=th.groupby(["sport","team"]).score.transform(lambda x: x.shift(1).rolling(5,min_periods=2).mean())
th["prior5_against"]=th.groupby(["sport","team"]).opp_score.transform(lambda x: x.shift(1).rolling(5,min_periods=2).mean())
th["prior_n"]=th.groupby(["sport","team"]).cumcount()
th_key=th[["sport","dt","team","rest_days","b2b","prior5_margin","prior5_total","prior5_for","prior5_against","prior_n"]].copy()

# NFL PBP opportunity prior5
opp=con.execute("""SELECT CAST(game_date AS DATE) dt, team, sum(dropbacks) dropbacks, sum(targets) targets, sum(offense_snaps) snaps
FROM read_parquet('research/feature_mart/pbp/nfl_opportunity.parquet') WHERE season=2026 GROUP BY 1,2""").fetchdf()
opp["dt"]=opp["dt"].astype(str)
opp=opp.sort_values(["team","dt"])
for c in ["dropbacks","targets","snaps"]:
    opp["prior5_"+c]=opp.groupby("team")[c].transform(lambda x: x.shift(1).rolling(5,min_periods=2).mean())
opp_key=opp[["dt","team","prior5_dropbacks","prior5_targets","prior5_snaps"]].copy()

p=pd.read_parquet(W/"panel_filtered.parquet")
p["et_date"]=p["et_date"].astype(str)
p=p.merge(ev[["sport","event_ticker","et_date","ch","ca"]],on=["sport","event_ticker","et_date"],how="left")
# attach home/away team features
hm=th_key.drop(columns=["team"]).rename(columns={"dt":"home_dt", **{c:"home_"+c for c in ["rest_days","b2b","prior5_margin","prior5_total","prior5_for","prior5_against","prior_n"]}}); hm=th_key[["sport","dt","team"]].rename(columns={"team":"home_team_code"}).join(hm.drop(columns=["sport","home_dt"]))
am=th_key.drop(columns=["team"]).rename(columns={"dt":"away_dt", **{c:"away_"+c for c in ["rest_days","b2b","prior5_margin","prior5_total","prior5_for","prior5_against","prior_n"]}}); am=th_key[["sport","dt","team"]].rename(columns={"team":"away_team_code"}).join(am.drop(columns=["sport","away_dt"]))
p=p.merge(hm,left_on=["sport","et_date","ch"],right_on=["sport","dt","home_team_code"],how="left").drop(columns=["dt","home_team_code"])
p=p.merge(am,left_on=["sport","et_date","ca"],right_on=["sport","dt","away_team_code"],how="left").drop(columns=["dt","away_team_code"])
p["cand_rest_diff_home_minus_away"]=p["home_rest_days"]-p["away_rest_days"]
p["cand_b2b_diff_home_minus_away"]=p["home_b2b"]-p["away_b2b"]
p["cand_prior5_margin_diff"]=p["home_prior5_margin"]-p["away_prior5_margin"]
p["cand_prior5_total_sum"]=p["home_prior5_total"]+p["away_prior5_total"]
# NFL PBP opportunity features
oh=opp_key.rename(columns={"team":"home_team_code","dt":"home_dt", **{c:"home_"+c for c in ["prior5_dropbacks","prior5_targets","prior5_snaps"]}})
oa=opp_key.rename(columns={"team":"away_team_code","dt":"away_dt", **{c:"away_"+c for c in ["prior5_dropbacks","prior5_targets","prior5_snaps"]}})
p=p.merge(oh,left_on=["et_date","ch"],right_on=["home_dt","home_team_code"],how="left").drop(columns=["home_dt","home_team_code"],errors="ignore")
p=p.merge(oa,left_on=["et_date","ca"],right_on=["away_dt","away_team_code"],how="left").drop(columns=["away_dt","away_team_code"],errors="ignore")
p["cand_nfl_pbp_dropbacks_diff"]=p["home_prior5_dropbacks"]-p["away_prior5_dropbacks"]
p["cand_nfl_pbp_targets_diff"]=p["home_prior5_targets"]-p["away_prior5_targets"]
p["cand_nfl_pbp_dropbacks_diff"]=np.where(p.sport=="NFL",p["cand_nfl_pbp_dropbacks_diff"],np.nan)
p["cand_nfl_pbp_targets_diff"]=np.where(p.sport=="NFL",p["cand_nfl_pbp_targets_diff"],np.nan)
p["cand_n_books"]=p["n_books"]
p["cand_book_overround"]=p["overround"]
p["cand_kalshi_oi_log"]=np.log1p(p["open_interest"].clip(lower=0))
p["cand_kalshi_volume_log"]=np.log1p(p["volume"].clip(lower=0))
print("feature coverage:")
for c in ["cand_rest_diff_home_minus_away","cand_b2b_diff_home_minus_away","cand_prior5_margin_diff","cand_prior5_total_sum",
          "cand_nfl_pbp_dropbacks_diff","cand_nfl_pbp_targets_diff","cand_n_books","cand_book_overround","cand_kalshi_oi_log","cand_kalshi_volume_log"]:
    print(c, round(p[c].notna().mean(),3), "NFL", round(p[p.sport=="NFL"][c].notna().mean(),3) if (p.sport=="NFL").any() else None)
p.to_parquet(W/"panel_features.parquet",index=False)
print("saved panel_features.parquet", p.shape)

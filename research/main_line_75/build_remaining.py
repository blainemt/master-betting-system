#!/usr/bin/env python3
"""Finish NCAAB (with adj_ratings_pit), NCAAF (adding 2025-2026 oddsapi), and MLB datasets."""
import glob, gzip, json, os
from pathlib import Path
import duckdb, numpy as np, pandas as pd

OUT_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"

def am_to_prob(odds):
    o = np.asarray(odds, dtype=np.float64)
    p = np.full_like(o, np.nan)
    pos = o > 0
    neg = o < 0
    p[pos] = 100.0 / (o[pos] + 100.0)
    p[neg] = (-o[neg]) / (-o[neg] + 100.0)
    return p

def devig_pair(p1, p2):
    s = p1 + p2
    valid = (s > 0.5) & (s < 1.6) & np.isfinite(s)
    out = np.full_like(p1, np.nan, dtype=np.float64)
    out[valid] = p1[valid] / s[valid]
    return out

def assert_pre_holdout(df, name):
    mx = str(df["game_date"].max())[:10]
    assert mx < HOLDOUT_START, f"HOLDOUT LEAK in {name}: {mx}"
    print(f"  [{name}] rows={len(df):,}, seasons={sorted(df['season'].dropna().unique().tolist())}, date={str(df['game_date'].min())[:10]}..{mx}")

con = duckdb.connect(LAKE, read_only=True)

# 1. Enrich NCAAB with adj_ratings_pit (join on season, game_date, team_id)
print("Enriching NCAAB with adj_ratings_pit...")
ncaab = pd.read_parquet(OUT_DIR / "ncaab_games_pit.parquet")
adj = pd.read_parquet("/workspace/master-betting/research/creative/ncaab_dial/adj_ratings_pit.parquet")
adj["game_date"] = adj["game_date"].astype(str).str[:10]
ncaab["game_date"] = ncaab["game_date"].astype(str).str[:10]
adj["team_id"] = adj["team_id"].astype(str)
ncaab["home_team_id"] = ncaab["home_team_id"].astype(str)
ncaab["away_team_id"] = ncaab["away_team_id"].astype(str)
cols = ["adj_oe", "adj_de", "adj_em", "adj_tempo", "efg"]
cols = [c for c in cols if c in adj.columns]
ha = adj[["season", "game_date", "team_id"] + cols].drop_duplicates(["season", "game_date", "team_id"]).rename(columns={c: f"h_{c}" for c in cols})
aa = adj[["season", "game_date", "team_id"] + cols].drop_duplicates(["season", "game_date", "team_id"]).rename(columns={c: f"a_{c}" for c in cols})
ncaab = ncaab.merge(ha, left_on=["season", "game_date", "home_team_id"], right_on=["season", "game_date", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
ncaab = ncaab.merge(aa, left_on=["season", "game_date", "away_team_id"], right_on=["season", "game_date", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
if "h_adj_em" in ncaab.columns:
    ncaab["adj_em_diff"] = ncaab["h_adj_em"] - ncaab["a_adj_em"]
    ncaab["adj_tempo_avg"] = 0.5 * (ncaab["h_adj_tempo"] + ncaab["a_adj_tempo"])
    ncaab["adj_exp_total"] = ncaab["adj_tempo_avg"] * (ncaab["h_adj_oe"] + ncaab["a_adj_de"] + ncaab["a_adj_oe"] + ncaab["h_adj_de"]) / 200.0
    ncaab["adj_total_gap"] = ncaab["adj_exp_total"] - ncaab["total_line"]
    ncaab["adj_spread_gap"] = ncaab["adj_em_diff"] + ncaab["home_spread"]
    print(f"  NCAAB adj_em non-null: {ncaab['adj_em_diff'].notna().mean():.1%}")
assert_pre_holdout(ncaab, "NCAAB_enriched")
ncaab.to_parquet(OUT_DIR / "ncaab_games_pit.parquet", index=False)

# 2. Rebuild NCAAF adding 2025-2026 from oddsapi_ncaaf_game_snapshots
print("Rebuilding NCAAF with 2025-2026...")
ncaaf_base = pd.read_parquet(OUT_DIR / "ncaaf_games_pit.parquet")
scols = [r[0] for r in con.execute("DESCRIBE ncaaf_schedule").fetchall()]
print("  ncaaf_schedule cols:", scols[:15])
q_oa = f"""
WITH snaps AS (
    SELECT
        event_id, CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
        home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
        ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close
    FROM oddsapi_ncaaf_game_snapshots
    WHERE commence_time < '{HOLDOUT_START}' AND commence_time >= '2024-08-01'
      AND market IN ('h2h', 'spreads', 'totals')
),
close_ev AS (
    SELECT
        event_id, utc_date, home_team, away_team,
        MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS home_spread,
        STDDEV_SAMP(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS spread_std,
        MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN price END) AS home_spread_odds,
        MEDIAN(CASE WHEN market='spreads' AND outcome=away_team THEN price END) AS away_spread_odds,
        MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_line,
        STDDEV_SAMP(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_std,
        MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN price END) AS over_odds,
        MEDIAN(CASE WHEN market='totals' AND outcome='Under' THEN price END) AS under_odds,
        MEDIAN(CASE WHEN market='h2h' AND outcome=home_team THEN price END) AS home_ml,
        MEDIAN(CASE WHEN market='h2h' AND outcome=away_team THEN price END) AS away_ml,
        COUNT(DISTINCT bookmaker) AS n_books
    FROM snaps WHERE rn_close = 1
    GROUP BY event_id, utc_date, home_team, away_team
),
hf AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) >= '2024-08-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
af AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) >= '2024-08-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
gpair AS (
    SELECT hf.game_id, hf.season, CAST(hf.game_date AS VARCHAR) AS game_date, hf.week,
           hf.team_abbr AS home_team, af.team_abbr AS away_team,
           hf.team_name AS home_name, af.team_name AS away_name,
           hf.neutral_site, hf.conference_game,
           hf.pts AS home_score, af.pts AS away_score,
           (hf.pts - af.pts) AS actual_margin, (hf.pts + af.pts) AS actual_total,
           hf.rest_days AS h_rest, af.rest_days AS a_rest,
           hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
           hf.l4_pts_for AS h_l4_pf, hf.l4_pts_against AS h_l4_pa, hf.l4_margin AS h_l4_m, hf.l4_win_pct AS h_l4_wp, hf.l8_margin AS h_l8_m, hf.season_win_pct AS h_s_wp,
           af.l4_pts_for AS a_l4_pf, af.l4_pts_against AS a_l4_pa, af.l4_margin AS a_l4_m, af.l4_win_pct AS a_l4_wp, af.l8_margin AS a_l8_m, af.season_win_pct AS a_s_wp
    FROM hf INNER JOIN af ON hf.game_id = af.game_id
)
SELECT g.* EXCLUDE (home_name, away_name),
       c.home_spread, COALESCE(c.spread_std, 0.0) AS spread_std,
       c.total_line, COALESCE(c.total_std, 0.0) AS total_std,
       c.home_ml, c.away_ml, c.home_spread_odds, c.away_spread_odds,
       c.over_odds, c.under_odds, c.n_books
FROM gpair g
INNER JOIN close_ev c
  ON (LOWER(c.home_team) LIKE LOWER(g.home_name) || '%' OR LOWER(g.home_name) = LOWER(c.home_team))
 AND (LOWER(c.away_team) LIKE LOWER(g.away_name) || '%' OR LOWER(g.away_name) = LOWER(c.away_team))
 AND ABS(DATE_DIFF('day', CAST(g.game_date AS DATE), CAST(c.utc_date AS DATE))) <= 1
QUALIFY ROW_NUMBER() OVER (PARTITION BY g.game_id ORDER BY c.n_books DESC) = 1
"""
df_oa = con.execute(q_oa).df()
print(f"  NCAAF oddsapi matched: {len(df_oa):,} rows, seasons={sorted(df_oa['season'].unique().tolist())}")
if len(df_oa) > 0:
    df_oa["p_mkt_ml_home"] = devig_pair(am_to_prob(df_oa["home_ml"]), am_to_prob(df_oa["away_ml"]))
    df_oa["p_mkt_spread_home"] = devig_pair(am_to_prob(df_oa["home_spread_odds"].fillna(-110)), am_to_prob(df_oa["away_spread_odds"].fillna(-110)))
    df_oa["p_mkt_total_over"] = devig_pair(am_to_prob(df_oa["over_odds"].fillna(-110)), am_to_prob(df_oa["under_odds"].fillna(-110)))
    df_oa["y_spread_home"] = np.where(df_oa["actual_margin"] + df_oa["home_spread"] > 0, 1.0, np.where(df_oa["actual_margin"] + df_oa["home_spread"] < 0, 0.0, np.nan))
    df_oa["y_total_over"] = np.where(df_oa["actual_total"] > df_oa["total_line"], 1.0, np.where(df_oa["actual_total"] < df_oa["total_line"], 0.0, np.nan))
    df_oa["y_ml_home"] = np.where(df_oa["actual_margin"] > 0, 1.0, np.where(df_oa["actual_margin"] < 0, 0.0, np.nan))
    df_oa["rest_diff"] = df_oa["h_rest"] - df_oa["a_rest"]
    df_oa["l4_margin_diff"] = df_oa["h_l4_m"] - df_oa["a_l4_m"]
    df_oa["l8_margin_diff"] = df_oa["h_l8_m"] - df_oa["a_l8_m"]
    df_oa["s_wp_diff"] = df_oa["h_s_wp"] - df_oa["a_s_wp"]
    df_oa["exp_total_l4"] = 0.5 * ((df_oa["h_l4_pf"] + df_oa["a_l4_pa"]) + (df_oa["a_l4_pf"] + df_oa["h_l4_pa"]))
    df_oa["total_gap_l4"] = df_oa["exp_total_l4"] - df_oa["total_line"]
    df_oa["abs_spread"] = df_oa["home_spread"].abs()
    ncaaf = pd.concat([ncaaf_base, df_oa[~df_oa["game_id"].isin(set(ncaaf_base["game_id"]))]], ignore_index=True)
    assert_pre_holdout(ncaaf, "NCAAF_combined")
    ncaaf.to_parquet(OUT_DIR / "ncaaf_games_pit.parquet", index=False)

# 3. Build MLB cleanly (handle any outcome schema safely)
print("Building MLB...")
mlb_files = sorted(glob.glob("/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*_close.json.gz"))
rows = []
for fp in mlb_files:
    try:
        with gzip.open(fp, "rt") as f:
            d = json.load(f)
    except Exception:
        continue
    gdate = d.get("game_date", os.path.basename(fp).split("_")[1])
    if gdate >= HOLDOUT_START:
        continue
    for ev in d.get("events", []):
        if not isinstance(ev, dict): continue
        ht, at = ev.get("home_team"), ev.get("away_team")
        if not ht or not at: continue
        sp_pts, sp_ho, sp_ao = [], [], []
        tot_pts, tot_oo, tot_uo = [], [], []
        ml_ho, ml_ao = [], []
        bms = ev.get("bookmakers", [])
        if not isinstance(bms, list): continue
        for bm in bms:
            if not isinstance(bm, dict): continue
            for m in bm.get("markets", []):
                if not isinstance(m, dict): continue
                mk = m.get("key")
                outs = m.get("outcomes", [])
                if not isinstance(outs, list): continue
                for o in outs:
                    if not isinstance(o, dict): continue
                    nm = o.get("name")
                    pt = o.get("point")
                    pr = o.get("price")
                    if mk == "spreads":
                        if nm == ht and pt is not None:
                            sp_pts.append(float(pt))
                            if pr is not None: sp_ho.append(float(pr))
                        elif nm == at and pr is not None:
                            sp_ao.append(float(pr))
                    elif mk == "totals":
                        if nm == "Over" and pt is not None:
                            tot_pts.append(float(pt))
                            if pr is not None: tot_oo.append(float(pr))
                        elif nm == "Under" and pr is not None:
                            tot_uo.append(float(pr))
                    elif mk == "h2h":
                        if nm == ht and pr is not None: ml_ho.append(float(pr))
                        elif nm == at and pr is not None: ml_ao.append(float(pr))
        if not sp_pts and not tot_pts and not ml_ho: continue
        rows.append({
            "odds_date": gdate,
            "home_team_name": ht, "away_team_name": at,
            "home_spread": float(np.median(sp_pts)) if sp_pts else np.nan,
            "home_spread_odds": float(np.median(sp_ho)) if sp_ho else np.nan,
            "away_spread_odds": float(np.median(sp_ao)) if sp_ao else np.nan,
            "total_line": float(np.median(tot_pts)) if tot_pts else np.nan,
            "total_std": float(np.std(tot_pts)) if len(tot_pts) > 1 else 0.0,
            "over_odds": float(np.median(tot_oo)) if tot_oo else np.nan,
            "under_odds": float(np.median(tot_uo)) if tot_uo else np.nan,
            "home_ml": float(np.median(ml_ho)) if ml_ho else np.nan,
            "away_ml": float(np.median(ml_ao)) if ml_ao else np.nan,
            "n_books": len(bms),
        })
odds_df = pd.DataFrame(rows)
print(f"  Parsed {len(odds_df):,} MLB close odds events")
con.register("mlb_odds_tmp", odds_df)
df = con.execute(f"""
    WITH sched AS (
        SELECT game_pk, season, CAST(game_date AS VARCHAR) AS game_date,
               home_team_name, away_team_name, home_score, away_score
        FROM mlb_schedule
        WHERE CAST(game_date AS VARCHAR) >= '2022-01-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
          AND home_score IS NOT NULL AND away_score IS NOT NULL AND game_type = 'R'
    )
    SELECT s.game_pk AS game_id, s.season, s.game_date,
           s.home_team_name AS home_team, s.away_team_name AS away_team,
           s.home_score, s.away_score,
           (s.home_score - s.away_score) AS actual_margin,
           (s.home_score + s.away_score) AS actual_total,
           o.home_spread, o.home_spread_odds, o.away_spread_odds,
           o.total_line, o.total_std, o.over_odds, o.under_odds,
           o.home_ml, o.away_ml, o.n_books
    FROM mlb_odds_tmp o
    INNER JOIN sched s
      ON LOWER(o.home_team_name) = LOWER(s.home_team_name)
     AND LOWER(o.away_team_name) = LOWER(s.away_team_name)
     AND ABS(DATE_DIFF('day', CAST(s.game_date AS DATE), CAST(o.odds_date AS DATE))) <= 1
    QUALIFY ROW_NUMBER() OVER (PARTITION BY s.game_pk ORDER BY o.n_books DESC) = 1
    ORDER BY s.game_date, s.game_pk
""").df()
sched_all = con.execute(f"""
    SELECT game_pk AS game_id, season, CAST(game_date AS VARCHAR) AS game_date,
           home_team_name, away_team_name, home_score, away_score
    FROM mlb_schedule
    WHERE CAST(game_date AS VARCHAR) >= '2021-01-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
      AND home_score IS NOT NULL AND away_score IS NOT NULL AND game_type = 'R'
    ORDER BY game_date, game_pk
""").df()
trows = []
for r in sched_all.itertuples(index=False):
    trows.append((r.game_id, r.season, r.game_date, r.home_team_name, r.home_score, r.away_score, 1 if r.home_score > r.away_score else 0))
    trows.append((r.game_id, r.season, r.game_date, r.away_team_name, r.away_score, r.home_score, 1 if r.away_score > r.home_score else 0))
tdf = pd.DataFrame(trows, columns=["game_id", "season", "game_date", "team", "rf", "ra", "win"]).sort_values(["team", "game_date", "game_id"])
g = tdf.groupby(["team", "season"], sort=False)
tdf["l10_rf"] = g["rf"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
tdf["l10_ra"] = g["ra"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
tdf["l10_wp"] = g["win"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
tdf["l30_rf"] = g["rf"].transform(lambda s: s.shift(1).rolling(30, min_periods=5).mean())
tdf["l30_ra"] = g["ra"].transform(lambda s: s.shift(1).rolling(30, min_periods=5).mean())
tdf["l30_wp"] = g["win"].transform(lambda s: s.shift(1).rolling(30, min_periods=5).mean())
tdf["gp"] = g.cumcount()
hf = tdf[["game_id", "team", "gp", "l10_rf", "l10_ra", "l10_wp", "l30_rf", "l30_ra", "l30_wp"]].rename(
    columns={"team": "home_team", "gp": "h_gp", "l10_rf": "h_l10_rf", "l10_ra": "h_l10_ra", "l10_wp": "h_l10_wp", "l30_rf": "h_l30_rf", "l30_ra": "h_l30_ra", "l30_wp": "h_l30_wp"})
af = tdf[["game_id", "team", "gp", "l10_rf", "l10_ra", "l10_wp", "l30_rf", "l30_ra", "l30_wp"]].rename(
    columns={"team": "away_team", "gp": "a_gp", "l10_rf": "a_l10_rf", "l10_ra": "a_l10_ra", "l10_wp": "a_l10_wp", "l30_rf": "a_l30_rf", "l30_ra": "a_l30_ra", "l30_wp": "a_l30_wp"})
df = df.merge(hf, on=["game_id", "home_team"], how="left").merge(af, on=["game_id", "away_team"], how="left")
df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"]), am_to_prob(df["away_spread_odds"]))
df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"]), am_to_prob(df["under_odds"]))
df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_ml"]), am_to_prob(df["away_ml"]))
df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0, np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0, np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0, np.where(df["actual_margin"] < 0, 0.0, np.nan))
df["rd_diff_l10"] = (df["h_l10_rf"] - df["h_l10_ra"]) - (df["a_l10_rf"] - df["a_l10_ra"])
df["rd_diff_l30"] = (df["h_l30_rf"] - df["h_l30_ra"]) - (df["a_l30_rf"] - df["a_l30_ra"])
df["wp_diff_l30"] = df["h_l30_wp"] - df["a_l30_wp"]
df["exp_total_l30"] = 0.5 * ((df["h_l30_rf"] + df["a_l30_ra"]) + (df["a_l30_rf"] + df["h_l30_ra"]))
df["total_gap_l30"] = df["exp_total_l30"] - df["total_line"]
assert_pre_holdout(df, "MLB")
df.to_parquet(OUT_DIR / "mlb_games_pit.parquet", index=False)
print("REMAINING DATASETS COMPLETE.")

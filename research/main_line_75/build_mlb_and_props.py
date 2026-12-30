#!/usr/bin/env python3
"""Build MLB game dataset (from afl18_unseen close+early + mlb_schedule + retrosheet) and NHL/NFL player prop PIT datasets."""
import glob, gzip, json, os
from pathlib import Path
import duckdb, numpy as np, pandas as pd

OUT_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"

def devig_pair(p1, p2):
    s = p1 + p2
    valid = (s > 0.5) & (s < 1.6) & np.isfinite(s)
    out = np.full_like(p1, np.nan, dtype=np.float64)
    out[valid] = p1[valid] / s[valid]
    return out

def am_to_prob(odds):
    o = np.asarray(odds, dtype=np.float64)
    p = np.full_like(o, np.nan)
    pos = o > 0
    neg = o < 0
    p[pos] = 100.0 / (o[pos] + 100.0)
    p[neg] = (-o[neg]) / (-o[neg] + 100.0)
    return p

def parse_mlb_phase(pattern):
    rows = []
    for fp in sorted(glob.glob(pattern)):
        try:
            with gzip.open(fp, "rt") as f:
                d = json.load(f)
        except Exception:
            continue
        gdate = d.get("game_date", os.path.basename(fp).split("_")[1])
        if gdate >= HOLDOUT_START: continue
        for ev in d.get("events", []):
            ht, at = ev.get("home_team"), ev.get("away_team")
            if not ht or not at: continue
            sp_pts, sp_hp, sp_ap = [], [], []
            tot_pts, tot_op, tot_up = [], [], []
            ml_hp, ml_ap = [], []
            bms = ev.get("bookmakers", [])
            for bm in bms:
                for m in bm.get("markets", []):
                    mk = m.get("key")
                    for o in m.get("outcomes", []):
                        if not isinstance(o, list) or len(o) < 3: continue
                        nm, pt, dec = o[0], o[1], o[2]
                        if dec is None or dec <= 1.0: continue
                        pr = 1.0 / float(dec)
                        if mk == "spreads":
                            if nm == ht and pt is not None:
                                sp_pts.append(float(pt))
                                sp_hp.append(pr)
                            elif nm == at:
                                sp_ap.append(pr)
                        elif mk == "totals":
                            if nm == "Over" and pt is not None:
                                tot_pts.append(float(pt))
                                tot_op.append(pr)
                            elif nm == "Under":
                                tot_up.append(pr)
                        elif mk == "h2h":
                            if nm == ht: ml_hp.append(pr)
                            elif nm == at: ml_ap.append(pr)
            if not sp_pts and not tot_pts and not ml_hp: continue
            rows.append({
                "odds_date": gdate, "home_team_name": ht, "away_team_name": at,
                "home_spread": float(np.median(sp_pts)) if sp_pts else np.nan,
                "p_sp_h_raw": float(np.median(sp_hp)) if sp_hp else np.nan,
                "p_sp_a_raw": float(np.median(sp_ap)) if sp_ap else np.nan,
                "spread_std": float(np.std(sp_hp)) if len(sp_hp) > 1 else 0.0,
                "total_line": float(np.median(tot_pts)) if tot_pts else np.nan,
                "total_std": float(np.std(tot_pts)) if len(tot_pts) > 1 else 0.0,
                "p_tot_o_raw": float(np.median(tot_op)) if tot_op else np.nan,
                "p_tot_u_raw": float(np.median(tot_up)) if tot_up else np.nan,
                "p_ml_h_raw": float(np.median(ml_hp)) if ml_hp else np.nan,
                "p_ml_a_raw": float(np.median(ml_ap)) if ml_ap else np.nan,
                "n_books": len(bms),
            })
    return pd.DataFrame(rows)

con = duckdb.connect(LAKE, read_only=True)

print("Building MLB (close + early move)...")
close_df = parse_mlb_phase("/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*_close.json.gz")
early_df = parse_mlb_phase("/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*_early.json.gz")
print(f"  Parsed close={len(close_df):,}, early={len(early_df):,}")

if len(early_df) > 0:
    e_sub = early_df[["odds_date", "home_team_name", "away_team_name", "p_sp_h_raw", "total_line", "p_tot_o_raw"]].drop_duplicates(
        ["odds_date", "home_team_name", "away_team_name"]
    ).rename(columns={"p_sp_h_raw": "open_p_sp_h", "total_line": "open_total_line", "p_tot_o_raw": "open_p_tot_o"})
    close_df = close_df.merge(e_sub, on=["odds_date", "home_team_name", "away_team_name"], how="left")
    close_df["total_move"] = close_df["total_line"] - close_df["open_total_line"]
    close_df["sp_prob_move"] = close_df["p_sp_h_raw"] - close_df["open_p_sp_h"]

con.register("mlb_odds_tmp", close_df)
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
           o.* EXCLUDE (odds_date, home_team_name, away_team_name)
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
for w in (5, 15, 30):
    tdf[f"l{w}_rf"] = g["rf"].transform(lambda s: s.shift(1).rolling(w, min_periods=max(2, w//5)).mean())
    tdf[f"l{w}_ra"] = g["ra"].transform(lambda s: s.shift(1).rolling(w, min_periods=max(2, w//5)).mean())
    tdf[f"l{w}_wp"] = g["win"].transform(lambda s: s.shift(1).rolling(w, min_periods=max(2, w//5)).mean())
tdf["gp"] = g.cumcount()
fcols = ["gp"] + [f"l{w}_{k}" for w in (5, 15, 30) for k in ("rf", "ra", "wp")]
hf = tdf[["game_id", "team"] + fcols].rename(columns={"team": "home_team", **{c: f"h_{c}" for c in fcols}})
af = tdf[["game_id", "team"] + fcols].rename(columns={"team": "away_team", **{c: f"a_{c}" for c in fcols}})
df = df.merge(hf, on=["game_id", "home_team"], how="left").merge(af, on=["game_id", "away_team"], how="left")

df["p_mkt_spread_home"] = devig_pair(df["p_sp_h_raw"].to_numpy(), df["p_sp_a_raw"].to_numpy())
df["p_mkt_total_over"] = devig_pair(df["p_tot_o_raw"].to_numpy(), df["p_tot_u_raw"].to_numpy())
df["p_mkt_ml_home"] = devig_pair(df["p_ml_h_raw"].to_numpy(), df["p_ml_a_raw"].to_numpy())
df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0, np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0, np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0, np.where(df["actual_margin"] < 0, 0.0, np.nan))
df["rd_diff_l5"] = (df["h_l5_rf"] - df["h_l5_ra"]) - (df["a_l5_rf"] - df["a_l5_ra"])
df["rd_diff_l15"] = (df["h_l15_rf"] - df["h_l15_ra"]) - (df["a_l15_rf"] - df["a_l15_ra"])
df["rd_diff_l30"] = (df["h_l30_rf"] - df["h_l30_ra"]) - (df["a_l30_rf"] - df["a_l30_ra"])
df["wp_diff_l30"] = df["h_l30_wp"] - df["a_l30_wp"]
df["exp_total_l15"] = 0.5 * ((df["h_l15_rf"] + df["a_l15_ra"]) + (df["a_l15_rf"] + df["h_l15_ra"]))
df["exp_total_l30"] = 0.5 * ((df["h_l30_rf"] + df["a_l30_ra"]) + (df["a_l30_rf"] + df["h_l30_ra"]))
df["total_gap_l15"] = df["exp_total_l15"] - df["total_line"]
df["total_gap_l30"] = df["exp_total_l30"] - df["total_line"]

mx = str(df["game_date"].max())[:10]
assert mx < HOLDOUT_START
print(f"  [MLB] rows={len(df):,}, seasons={sorted(df['season'].dropna().unique().tolist())}, date={str(df['game_date'].min())[:10]}..{mx}")
print(f"  MLB non-null markets: spread={df['y_spread_home'].notna().sum():,}, total={df['y_total_over'].notna().sum():,}, ml={df['p_mkt_ml_home'].notna().sum():,}")
df.to_parquet(OUT_DIR / "mlb_games_pit.parquet", index=False)
print("MLB COMPLETE.")

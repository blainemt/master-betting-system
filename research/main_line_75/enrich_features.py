#!/usr/bin/env python3
"""Add high-leverage domain-specific strictly-PIT features across all 6 sports."""
from pathlib import Path
import duckdb, numpy as np, pandas as pd

DATA_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"

con = duckdb.connect(LAKE, read_only=True)

# 1. NFL: QB rolling win/margin, referee rolling over rate, weather/outdoor interactions
print("Enriching NFL...")
nfl = pd.read_parquet(DATA_DIR / "nfl_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
# Referee PIT rolling over rate
nfl["ref_over_rate"] = nfl.groupby("referee")["y_total_over"].transform(lambda s: s.shift(1).expanding(min_periods=10).mean())
# QB PIT rolling margin
qb_rows = []
for r in nfl.itertuples(index=False):
    qb_rows.append((r.game_id, r.game_date, r.home_qb_id, r.actual_margin, 1.0 if r.actual_margin > 0 else 0.0))
    qb_rows.append((r.game_id, r.game_date, r.away_qb_id, -r.actual_margin, 1.0 if r.actual_margin < 0 else 0.0))
qb_df = pd.DataFrame(qb_rows, columns=["game_id", "game_date", "qb_id", "m", "w"]).sort_values(["qb_id", "game_date", "game_id"])
qg = qb_df.groupby("qb_id", sort=False)
qb_df["qb_l10_m"] = qg["m"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
qb_df["qb_l10_w"] = qg["w"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
qb_df["qb_starts"] = qg.cumcount()
hq = qb_df[["game_id", "qb_id", "qb_l10_m", "qb_l10_w", "qb_starts"]].rename(
    columns={"qb_id": "home_qb_id", "qb_l10_m": "h_qb_m", "qb_l10_w": "h_qb_w", "qb_starts": "h_qb_starts"})
aq = qb_df[["game_id", "qb_id", "qb_l10_m", "qb_l10_w", "qb_starts"]].rename(
    columns={"qb_id": "away_qb_id", "qb_l10_m": "a_qb_m", "qb_l10_w": "a_qb_w", "qb_starts": "a_qb_starts"})
nfl = nfl.merge(hq, on=["game_id", "home_qb_id"], how="left").merge(aq, on=["game_id", "away_qb_id"], how="left")
nfl["qb_m_diff"] = nfl["h_qb_m"] - nfl["a_qb_m"]
nfl["qb_w_diff"] = nfl["h_qb_w"] - nfl["a_qb_w"]
nfl["wind_outdoor"] = nfl["wind"] * (1.0 - nfl["is_dome"])
nfl["cold_outdoor"] = np.maximum(0.0, 45.0 - nfl["temp"]) * (1.0 - nfl["is_dome"])
nfl["div_x_spread"] = nfl["div_game"] * nfl["abs_spread"]
nfl["short_rest_away"] = (nfl["away_rest"] <= 5).astype(float)
nfl["short_rest_home"] = (nfl["home_rest"] <= 5).astype(float)
nfl.to_parquet(DATA_DIR / "nfl_games_pit.parquet", index=False)
print(f"  NFL cols={len(nfl.columns)}")

# 2. NBA: four-factor matchup diffs, momentum, fatigue interactions
print("Enriching NBA...")
nba = pd.read_parquet(DATA_DIR / "nba_games_pit.parquet")
nba["efg_diff_l10"] = nba["h_l10_efg"] - nba["a_l10_efg"]
nba["tov_diff_l10"] = nba["h_l10_tov"] - nba["a_l10_tov"]
nba["orb_diff_l10"] = nba["h_l10_orb"] - nba["a_l10_orb"]
nba["ftr_diff_l10"] = nba["h_l10_ftr"] - nba["a_l10_ftr"]
nba["3par_sum_l10"] = nba["h_l10_3par"] + nba["a_l10_3par"]
nba["momentum_diff"] = nba["net_diff_l5"] - nba["net_diff_l20"]
nba["spread_gap_l10"] = nba["net_diff_l10"] + nba["home_spread"]
nba["spread_gap_l20"] = nba["net_diff_l20"] + nba["home_spread"]
nba["h_off_vs_a_def"] = nba["h_l10_off"] - nba["a_l10_def"]
nba["a_off_vs_h_def"] = nba["a_l10_off"] - nba["h_l10_def"]
nba["rest_adv_extreme"] = ((nba["h_rest"] >= 2) & (nba["a_b2b"] == 1)).astype(float) - ((nba["a_rest"] >= 2) & (nba["h_b2b"] == 1)).astype(float)
nba.to_parquet(DATA_DIR / "nba_games_pit.parquet", index=False)
print(f"  NBA cols={len(nba.columns)}")

# 3. NHL: PDO / shooting-regression signal (goals vs xG L10) + momentum
print("Enriching NHL...")
nhl = pd.read_parquet(DATA_DIR / "nhl_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
nhl["xg_momentum_diff"] = (nhl["h_l5_xgp"] - nhl["h_l20_xgp"]) - (nhl["a_l5_xgp"] - nhl["a_l20_xgp"])
nhl["b2b_diff"] = nhl["h_b2b"].fillna(0).astype(float) - nhl["a_b2b"].fillna(0).astype(float)
nhl["xg_sum_l5"] = nhl["h_l5_xgf"] + nhl["h_l5_xga"] + nhl["a_l5_xgf"] + nhl["a_l5_xga"]
nhl["hd_sum_l10"] = nhl["h_l10_hdf"] + nhl["h_l10_hda"] + nhl["a_l10_hdf"] + nhl["a_l10_hda"]
nhl["abs_ml_conf"] = np.abs(nhl["p_mkt_ml_home"] - 0.5)
nhl.to_parquet(DATA_DIR / "nhl_games_pit.parquet", index=False)
print(f"  NHL cols={len(nhl.columns)}")

# 4. NCAAB: SOS-adjusted matchup interactions & tempo mismatch
print("Enriching NCAAB...")
ncaab = pd.read_parquet(DATA_DIR / "ncaab_games_pit.parquet")
if "h_adj_oe" in ncaab.columns:
    ncaab["h_adj_off_vs_a_def"] = ncaab["h_adj_oe"] - ncaab["a_adj_de"]
    ncaab["a_adj_off_vs_h_def"] = ncaab["a_adj_oe"] - ncaab["h_adj_de"]
    ncaab["tempo_mismatch"] = np.abs(ncaab["h_adj_tempo"] - ncaab["a_adj_tempo"])
    ncaab["tempo_decay_sum"] = ncaab["h_tdecay"] + ncaab["a_tdecay"]
    ncaab["efg_diff_l10"] = ncaab["h_l10_efg"] - ncaab["a_l10_efg"]
    ncaab["tov_diff_l10"] = ncaab["h_l10_tov"] - ncaab["a_l10_tov"]
    ncaab["orb_diff_l10"] = ncaab["h_l10_orb"] - ncaab["a_l10_orb"]
    ncaab["early_season"] = ((ncaab["h_gp"] < 8) | (ncaab["a_gp"] < 8)).astype(float)
ncaab.to_parquet(DATA_DIR / "ncaab_games_pit.parquet", index=False)
print(f"  NCAAB cols={len(ncaab.columns)}")

# 5. NCAAF: momentum & spread gaps
print("Enriching NCAAF...")
ncaaf = pd.read_parquet(DATA_DIR / "ncaaf_games_pit.parquet")
ncaaf["momentum_diff"] = ncaaf["l4_margin_diff"] - ncaaf["l8_margin_diff"]
ncaaf["spread_gap_l4"] = ncaaf["l4_margin_diff"] + ncaaf["home_spread"]
ncaaf["spread_gap_l8"] = ncaaf["l8_margin_diff"] + ncaaf["home_spread"]
ncaaf["late_season"] = (ncaaf["week"].fillna(0) >= 10).astype(float)
ncaaf.to_parquet(DATA_DIR / "ncaaf_games_pit.parquet", index=False)
print(f"  NCAAF cols={len(ncaaf.columns)}")

# 6. MLB: add run-line implied win-prob signal + park rolling runs + momentum
print("Enriching MLB...")
mlb = pd.read_parquet(DATA_DIR / "mlb_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
# Park (home team stadium) strictly prior rolling total runs
mlb["park_avg_runs"] = mlb.groupby("home_team")["actual_total"].transform(lambda s: s.shift(1).rolling(40, min_periods=10).mean())
mlb["park_total_gap"] = mlb["park_avg_runs"] - mlb["total_line"]
# Run-line implied home strength: if home_spread == -1.5, higher p_mkt_spread_home means stronger home fav;
# if home_spread == +1.5, lower p_mkt_spread_home means stronger away fav!
mlb["rl_home_strength"] = np.where(mlb["home_spread"] < 0, mlb["p_mkt_spread_home"], -(1.0 - mlb["p_mkt_spread_home"]))
mlb["is_home_rl_fav"] = (mlb["home_spread"] < 0).astype(float)
mlb["rd_momentum_diff"] = mlb["rd_diff_l5"] - mlb["rd_diff_l30"]
mlb.to_parquet(DATA_DIR / "mlb_games_pit.parquet", index=False)
print(f"  MLB cols={len(mlb.columns)}")
print("FEATURE ENRICHMENT COMPLETE.")

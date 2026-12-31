#!/usr/bin/env python3
"""GB-209 Round 4: NHL Puck-Line (-1.5/+1.5) Feature Engineering (strictly PIT, < 2026-12-28)."""
from pathlib import Path
import numpy as np, pandas as pd

R3 = Path("/workspace/master-betting/research/main_line_75/datasets_r3/nhl_r3_pit.parquet")
OUT = Path("/workspace/master-betting/research/main_line_75/datasets_r3/nhl_r4_puckline_pit.parquet")

df = pd.read_parquet(R3).sort_values(["game_date", "game_id"]).reset_index(drop=True)

# Strictly PIT rolling 2+-goal win/loss rates (empty-net / multi-goal dominance propensity!)
rows = []
for r in df.itertuples(index=False):
    m = float(r.home_score - r.away_score)
    rows.append((r.game_id, r.game_date, r.home_team, 1.0 if m >= 2 else 0.0, 1.0 if m <= -2 else 0.0, 1.0 if abs(m) == 1 else 0.0, m))
    rows.append((r.game_id, r.game_date, r.away_team, 1.0 if m <= -2 else 0.0, 1.0 if m >= 2 else 0.0, 1.0 if abs(m) == 1 else 0.0, -m))
tdf = pd.DataFrame(rows, columns=["game_id", "game_date", "team", "w2p", "l2p", "one_g", "gd"]).sort_values(["team", "game_date", "game_id"])
g = tdf.groupby("team", sort=False)
tdf["w2p_l15"] = g["w2p"].transform(lambda s: s.shift(1).rolling(15, min_periods=4).mean())
tdf["l2p_l15"] = g["l2p"].transform(lambda s: s.shift(1).rolling(15, min_periods=4).mean())
tdf["one_g_l15"] = g["one_g"].transform(lambda s: s.shift(1).rolling(15, min_periods=4).mean())
tdf["gd_std_l15"] = g["gd"].transform(lambda s: s.shift(1).rolling(15, min_periods=4).std())

df = df.merge(
    tdf[["game_id", "team", "w2p_l15", "l2p_l15", "one_g_l15", "gd_std_l15"]].rename(columns={
        "team": "home_team", "w2p_l15": "h_w2p_l15", "l2p_l15": "h_l2p_l15", "one_g_l15": "h_one_g_l15", "gd_std_l15": "h_gd_std_l15"
    }), on=["game_id", "home_team"], how="left"
).merge(
    tdf[["game_id", "team", "w2p_l15", "l2p_l15", "one_g_l15", "gd_std_l15"]].rename(columns={
        "team": "away_team", "w2p_l15": "a_w2p_l15", "l2p_l15": "a_l2p_l15", "one_g_l15": "a_one_g_l15", "gd_std_l15": "a_gd_std_l15"
    }), on=["game_id", "away_team"], how="left"
)

# Puck-line specific market & goalie/xG interaction features
df["pl_ml_gap"] = df["p_mkt_spread_home"] - df["p_mkt_ml_home"]
df["abs_ml_edge"] = (df["p_mkt_ml_home"] - 0.5).abs()
df["home_is_fav"] = (df["home_spread"] < 0).astype(float)
df["w2p_diff_l15"] = df["h_w2p_l15"] - df["a_w2p_l15"]
df["l2p_diff_l15"] = df["a_l2p_l15"] - df["h_l2p_l15"]
df["one_g_sum_l15"] = df["h_one_g_l15"] + df["a_one_g_l15"]
df["gd_std_sum_l15"] = df["h_gd_std_l15"] + df["a_gd_std_l15"]
df["g_sv_x_xg"] = df["g_sv_diff_l25"].fillna(0) * df["mp_xgp_diff"].fillna(0)
df["g_backup_x_fav"] = df["g_backup_diff"].fillna(0) * (2.0 * df["home_is_fav"] - 1.0)
df["mp_xg_x_fav"] = df["mp_xgp_diff"].fillna(0) * (2.0 * df["home_is_fav"] - 1.0)

assert str(df["game_date"].max())[:10] < "2026-12-28"
df.to_parquet(OUT, index=False)
print(f"Built NHL R4 Puck-Line PIT dataset: {df.shape} -> {OUT}")

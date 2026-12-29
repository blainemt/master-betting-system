"""Build compact NBA contract/game datasets for full-season GBDT benchmark.
Read-only inputs. Writes only under research/freebuff_runs/fs_gbdt_data/.
"""
import json, os, pickle
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs", "fs_gbdt_data")
os.makedirs(OUT, exist_ok=True)

FEATURES_BASE = [
    "starter", "prior_depth", "prior_strength",
    "prior_rotation_absences", "strength_differential", "rest",
    "missed_previous", "player_rest", "back_to_back", "opp_ewm3", "opp_ewm5",
    "opp_ewm10", "starter_ewm5", "opp_last5", "role_change",
    "rate_num", "rate_den", "rate_eb", "o_last5", "o_ewma3", "o_ewma5",
    "o_ewma10", "o_ridge", "o_xgb", "r_ewma", "r_ridge", "r_xgb", "home",
]
FEATURES_CLF = ["line"] + FEATURES_BASE
FEATURES_REG = FEATURES_BASE
MARKET_MAP = {
    "points": ("player_points", "actual_points", "count"),
    "rebounds": ("player_rebounds", "actual_rebounds", "count"),
    "assists": ("player_assists", "actual_assists", "count"),
    "threes": ("player_threes", "actual_threes", "count"),
}

contract_parts = []
game_parts = []
for stat, (market, target_col, kind) in MARKET_MAP.items():
    path = os.path.join(ROOT, "data", "projection_cache", f"nba_{stat}_scored.pkl")
    d = pickle.load(open(path, "rb"))
    d["dt"] = pd.to_datetime(d["date"])
    d["season"] = d["dt"].dt.year.where(d["dt"].dt.month >= 10, d["dt"].dt.year - 1).astype(int)
    d["season_label"] = d["season"].astype(str) + "-" + (d["season"] + 1).astype(str).str[-2:]
    d["market"] = market
    # modal main line per player-game
    ml = d[d["modal"]].groupby(["gid", "pid"])["line"].first().rename("modal_line")
    d = d.merge(ml, on=["gid", "pid"], how="left")
    d["segment"] = np.where(d["modal"], "main",
                            np.where(d["line"] < d["modal_line"], "low_alt_yes",
                                     np.where(d["line"] > d["modal_line"], "high_alt_no", "alt_other")))
    # contracts (over/YES primary side)
    c = pd.DataFrame({
        "sport": "nba",
        "market": d["market"],
        "season": d["season"],
        "season_label": d["season_label"],
        "date": d["date"].astype(str),
        "gid": d["gid"],
        "pid": d["pid"],
        "player": d["player"],
        "line": d["line"].astype(float),
        "modal": d["modal"].astype(bool),
        "modal_line": d["modal_line"].astype(float),
        "segment": d["segment"],
        "actual": d["actual"].astype(float),
        "y": d["y"].astype(float),
        "market_p": d["market_p"].astype(float),
        "price_primary": 1.0 / d["over_decimal"].astype(float),
        "price_secondary": 1.0 / d["under_decimal"].astype(float),
        "over_decimal": d["over_decimal"].astype(float),
        "under_decimal": d["under_decimal"].astype(float),
        "books": d["books"].astype(float),
        "side_primary": "over",
        "side_secondary": "under",
    })
    for f in FEATURES_CLF:
        c[f] = pd.to_numeric(d[f], errors="coerce")
    contract_parts.append(c)
    # games: one row per player-game-market with the market's own main line
    m = d[d["modal"]].copy()
    g = pd.DataFrame({
        "sport": "nba",
        "market": market,
        "season": m["season"],
        "season_label": m["season_label"],
        "date": m["date"].astype(str),
        "gid": m["gid"],
        "pid": m["pid"],
        "player": m["player"],
        "stat_value": pd.to_numeric(m["actual"], errors="coerce"),
    })
    for f in FEATURES_REG:
        g[f] = pd.to_numeric(m[f], errors="coerce")
    game_parts.append(g)
    print("built", stat, c.shape, g.shape, flush=True)

contracts = pd.concat(contract_parts, ignore_index=True)
games = pd.concat(game_parts, ignore_index=True).drop_duplicates(["season", "gid", "pid", "market"]).reset_index(drop=True)
# sort chronologically within season
contracts = contracts.sort_values(["season", "date", "gid", "market", "pid", "line"]).reset_index(drop=True)
games = games.sort_values(["season", "date", "gid", "pid"]).reset_index(drop=True)

contracts.to_parquet(os.path.join(OUT, "nba_contracts.parquet"), index=False)
games.to_parquet(os.path.join(OUT, "nba_games.parquet"), index=False)

meta = {
    "sport": "nba",
    "season_note": "season = start year (2023=2023-24)",
    "train_first_season": 2023,
    "test_seasons": [2024, 2025],
    "partial_seasons": [],
    "features_clf": FEATURES_CLF,
    "features_reg": FEATURES_REG,
    "markets": {
        market: {
            "stat_value_col": "stat_value",
            "stat_type": kind,
            "poisson": True,
            "synth_center_col": "rate_num" if market == "player_points" else "rate_eb",
            "synth_offsets": [-2.5, 0.5, 2.5],
            "primary_label": "over",
            "secondary_label": "under",
            "monotone_clf": {"line": -1, "starter": 1, "starter_ewm5": 1},
            "monotone_reg": {"starter": 1, "starter_ewm5": 1},
        }
        for _, (market, target_col, kind) in MARKET_MAP.items()
    },
}
json.dump(meta, open(os.path.join(OUT, "nba_meta.json"), "w"), indent=2)
print("contracts", contracts.shape, "games", games.shape)
print("seasons contracts", contracts.groupby("season").size().to_dict())
print("segments", contracts.groupby(["market", "segment"]).size().to_dict())
print("season games", games.groupby("season").size().to_dict())

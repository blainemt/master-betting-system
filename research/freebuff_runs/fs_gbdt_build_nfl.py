"""Build compact NFL contract/game datasets for full-season GBDT benchmark.
Read-only inputs. Writes only under research/freebuff_runs/fs_gbdt_data/.
"""
import json, os, pickle
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs", "fs_gbdt_data")
os.makedirs(OUT, exist_ok=True)

raw = pickle.load(open(os.path.join(ROOT, "data", "projection_cache", "nfl_raw.pkl"), "rb"))
raw["date"] = pd.to_datetime(raw["date"])
raw["season"] = raw["date"].dt.year.where(raw["date"].dt.month >= 8, raw["date"].dt.year - 1).astype(int)
raw["season_label"] = raw["season"].astype(int).astype(str)
raw = raw[raw["season"] <= 2025].copy()
raw = raw.sort_values(["season", "date", "gid", "pid"]).reset_index(drop=True)

# ---------- game context from nfl_games.csv ----------
gm = pd.read_csv(os.path.join(ROOT, "data", "raw", "nfl_games.csv"), low_memory=False)
gm = gm[["game_id", "week", "weekday", "away_team", "home_team", "spread_line",
         "total_line", "div_game", "roof", "temp", "wind", "away_rest", "home_rest"]].copy()
gm = gm.rename(columns={"game_id": "gid", "week": "nfl_week", "total_line": "game_total"}).drop_duplicates("gid")
raw = raw.merge(gm, on="gid", how="left")
raw["is_home"] = (raw["home"].astype(float) > 0).astype(float)
raw["team_spread"] = np.where(raw["is_home"] > 0, raw["spread_line"], -raw["spread_line"])
raw["team_implied_total"] = raw["game_total"] / 2.0 - raw["team_spread"] / 2.0
raw["abs_spread"] = raw["spread_line"].abs()
raw["dome"] = (raw["roof"].astype(str).str.lower() == "dome").astype(float)
raw["roof_outdoors"] = (raw["roof"].astype(str).str.lower() == "outdoors").astype(float)
raw["team_rest"] = np.where(raw["is_home"] > 0, raw["home_rest"], raw["away_rest"])
raw["wind"] = pd.to_numeric(raw["wind"], errors="coerce")
raw["temp"] = pd.to_numeric(raw["temp"], errors="coerce")
raw["team_spread"] = pd.to_numeric(raw["team_spread"], errors="coerce")
raw["game_total"] = pd.to_numeric(raw["game_total"], errors="coerce")
raw["team_implied_total"] = pd.to_numeric(raw["team_implied_total"], errors="coerce")

# ---------- strictly prior rolling player features ----------
roll_cols = ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
             "snap_pct", "offense_snaps", "target_share", "air_yards_share", "wopr",
             "pass_rate", "route_proxy"]
raw = raw.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
g = raw.groupby("pid", sort=False)
raw["games_prior"] = g.cumcount().astype(float)
raw["prev_date"] = g["date"].shift(1)
raw["player_rest_days"] = (raw["date"] - raw["prev_date"]).dt.days.clip(0, 30).astype(float)
feat_cols = []
for col in roll_cols:
    s = pd.to_numeric(raw[col], errors="coerce")
    shifted = s.groupby(raw["pid"]).shift(1)
    raw[f"{col}_last1"] = shifted
    raw[f"{col}_mean3"] = shifted.groupby(raw["pid"]).transform(lambda x: x.rolling(3, min_periods=1).mean())
    raw[f"{col}_mean8"] = shifted.groupby(raw["pid"]).transform(lambda x: x.rolling(8, min_periods=1).mean())
    raw[f"{col}_ewm5"] = shifted.groupby(raw["pid"]).transform(lambda x: x.ewm(span=5, adjust=False).mean())
    feat_cols += [f"{col}_last1", f"{col}_mean3", f"{col}_mean8", f"{col}_ewm5"]

CTX_FEATS = ["home", "game_total", "team_spread", "team_implied_total",
             "abs_spread", "div_game", "dome", "roof_outdoors", "temp", "wind",
             "team_rest", "player_rest_days", "games_prior"]
FEATURES_BASE = feat_cols + CTX_FEATS
FEATURES_CLF = ["line"] + FEATURES_BASE
FEATURES_REG = FEATURES_BASE

# ---------- contracts ----------
parts = []
for stat, market in [("receiving_yards", "player_reception_yds"),
                     ("receptions", "player_receptions"),
                     ("rushing_yards", "player_rush_yds")]:
    d = pickle.load(open(os.path.join(ROOT, "data", "projection_cache", f"nfl_{stat}_scored.pkl"), "rb"))
    d["market"] = market
    parts.append(d)
c = pd.concat(parts, ignore_index=True)
c["date"] = pd.to_datetime(c["date"])
c["season"] = c["date"].dt.year.where(c["date"].dt.month >= 8, c["date"].dt.year - 1).astype(int)
c["season_label"] = c["season"].astype(str)
ml = c[c["modal"]].groupby(["gid", "pid", "market"])["line"].first().rename("modal_line")
c = c.merge(ml, on=["gid", "pid", "market"], how="left")
c["segment"] = np.where(c["modal"], "main",
                        np.where(c["line"] < c["modal_line"], "low_alt_yes",
                                 np.where(c["line"] > c["modal_line"], "high_alt_no", "alt_other")))
feat_lookup = raw[["gid", "pid"] + FEATURES_BASE].drop_duplicates(["gid", "pid"])
c = c[["market", "player", "line", "gid", "pid", "date", "season", "season_label",
       "actual", "y", "books", "market_p", "over_decimal", "under_decimal",
       "modal", "modal_line", "segment"]].copy()
c = c.merge(feat_lookup, on=["gid", "pid"], how="left")
contracts = pd.DataFrame({
    "sport": "nfl",
    "market": c["market"],
    "season": c["season"],
    "season_label": c["season_label"],
    "date": c["date"].dt.strftime("%Y-%m-%d"),
    "gid": c["gid"],
    "pid": c["pid"],
    "player": c["player"],
    "line": c["line"].astype(float),
    "modal": c["modal"].astype(bool),
    "modal_line": c["modal_line"].astype(float),
    "segment": c["segment"],
    "actual": c["actual"].astype(float),
    "y": c["y"].astype(float),
    "market_p": c["market_p"].astype(float),
    "price_primary": 1.0 / c["over_decimal"].astype(float),
    "price_secondary": 1.0 / c["under_decimal"].astype(float),
    "over_decimal": c["over_decimal"].astype(float),
    "under_decimal": c["under_decimal"].astype(float),
    "books": c["books"].astype(float),
    "side_primary": "over",
    "side_secondary": "under",
})
for f in FEATURES_CLF:
    contracts[f] = pd.to_numeric(c[f], errors="coerce")

# ---------- games long ----------
game_parts = []
for market, stat_col in [("player_reception_yds", "receiving_yards"),
                         ("player_receptions", "receptions"),
                         ("player_rush_yds", "rushing_yards")]:
    gg = pd.DataFrame({
        "sport": "nfl",
        "market": market,
        "season": raw["season"],
        "season_label": raw["season_label"],
        "date": raw["date"].dt.strftime("%Y-%m-%d"),
        "gid": raw["gid"],
        "pid": raw["pid"],
        "player": raw["team"],
        "stat_value": pd.to_numeric(raw[stat_col], errors="coerce"),
    })
    for f in FEATURES_BASE:
        gg[f] = pd.to_numeric(raw[f], errors="coerce")
    game_parts.append(gg)
games = pd.concat(game_parts, ignore_index=True).drop_duplicates(["season", "gid", "pid", "market"]).reset_index(drop=True)

contracts = contracts.sort_values(["season", "date", "gid", "market", "pid", "line"]).reset_index(drop=True)
games = games.sort_values(["season", "date", "gid", "market", "pid"]).reset_index(drop=True)
contracts.to_parquet(os.path.join(OUT, "nfl_contracts.parquet"), index=False)
games.to_parquet(os.path.join(OUT, "nfl_games.parquet"), index=False)

mono_clf = {"line": -1, "snap_pct_mean3": 1, "snap_pct_mean8": 1, "snap_pct_ewm5": 1,
            "target_share_mean3": 1, "target_share_mean8": 1,
            "air_yards_share_mean3": 1, "wopr_mean3": 1, "wopr_mean8": 1,
            "targets_mean3": 1, "carries_mean3": 1}
mono_reg = {k: v for k, v in mono_clf.items() if k != "line"}
meta = {
    "sport": "nfl",
    "season_note": "season = start year (NFL 2023=2023 season); prop contracts exist 2023-2025 only; raw stats 2020-2025",
    "train_first_season": 2023,
    "raw_first_season": 2020,
    "test_seasons": [2023, 2024, 2025],
    "partial_seasons": [],
    "features_clf": FEATURES_CLF,
    "features_reg": FEATURES_REG,
    "markets": {
        "player_reception_yds": {
            "stat_type": "continuous", "poisson": False,
            "synth_center_col": "receiving_yards_mean3", "synth_offsets": [-15.5, 0.5, 15.5],
            "primary_label": "over", "secondary_label": "under",
            "monotone_clf": mono_clf, "monotone_reg": mono_reg,
        },
        "player_receptions": {
            "stat_type": "count", "poisson": True,
            "synth_center_col": "receptions_mean3", "synth_offsets": [-1.5, 0.5, 1.5],
            "primary_label": "over", "secondary_label": "under",
            "monotone_clf": mono_clf, "monotone_reg": mono_reg,
        },
        "player_rush_yds": {
            "stat_type": "continuous", "poisson": False,
            "synth_center_col": "rushing_yards_mean3", "synth_offsets": [-15.5, 0.5, 15.5],
            "primary_label": "over", "secondary_label": "under",
            "monotone_clf": mono_clf, "monotone_reg": mono_reg,
        },
    },
}
json.dump(meta, open(os.path.join(OUT, "nfl_meta.json"), "w"), indent=2)
print("contracts", contracts.shape, "games", games.shape, "feat_clf", len(FEATURES_CLF))
print("seasons contracts", contracts.groupby(["season", "market"]).size().to_dict())
print("segments", contracts.groupby(["market", "segment"]).size().to_dict())
print("season games", games.groupby("season").size().to_dict())
print("nulls features", int(contracts[FEATURES_CLF].isna().mean().mean() * 1000) / 10, "%")

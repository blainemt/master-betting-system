"""Build compact NHL contract/game datasets for full-season GBDT benchmark.
Read-only inputs. Writes only under research/freebuff_runs/fs_gbdt_data/.
"""
import glob, json, os, pickle
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs", "fs_gbdt_data")
os.makedirs(OUT, exist_ok=True)

# ---------- per-game r2 player aggregates ----------
r2_parts = []
for f in sorted(glob.glob(os.path.join(ROOT, "data", "projection_cache", "nhl_r2", "*.pkl"))):
    o = pickle.load(open(f, "rb"))
    p = o.get("players")
    if p is None or len(p) == 0:
        continue
    keep = [c for c in ["gid", "pid", "position", "ev_seconds", "five_seconds", "pp_seconds",
                        "pp_unit_seconds", "sh_seconds", "icf", "iff", "sog_ev", "on_cf",
                        "on_ca", "sog_pp", "pp_share"] if c in p.columns]
    r2_parts.append(p[keep].copy())
r2 = pd.concat(r2_parts, ignore_index=True)
r2["gid"] = pd.to_numeric(r2["gid"], errors="coerce").astype("Int64")
r2["pid"] = pd.to_numeric(r2["pid"], errors="coerce").astype("Int64")
r2 = r2.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
print("r2 player rows", r2.shape, flush=True)

# ---------- raw player-games ----------
raw = pickle.load(open(os.path.join(ROOT, "data", "projection_cache", "nhl_raw.pkl"), "rb"))
raw["date"] = pd.to_datetime(raw["date"])
raw["season"] = raw["date"].dt.year.where(raw["date"].dt.month >= 8, raw["date"].dt.year - 1).astype(int)
raw["season_label"] = raw["season"].astype(str) + "-" + (raw["season"] + 1).astype(str).str[-2:]
raw["gid"] = pd.to_numeric(raw["gid"], errors="coerce").astype("Int64")
raw["pid"] = pd.to_numeric(raw["pid"], errors="coerce").astype("Int64")
raw = raw.merge(r2, on=["gid", "pid"], how="left")
raw = raw.sort_values(["season", "date", "gid", "pid"]).reset_index(drop=True)

# ---------- team/game context ----------
ga = pickle.load(open(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"), "rb"))
base_cols = ["rest", "b2b", "tz_shift", "travel_km", "trip_idx", "backup", "goalie_b2b",
             "g_workload", "pdo10", "sh10", "shot_minus_goal", "en_gf", "en_ga",
             "ppg_for", "ppg_against", "pens_drawn", "gf", "ga_ew", "block_rate",
             "hits", "fo_pct", "gf10", "miss_toi_F", "miss_toi_D", "bottom_share",
             "ref_rate", "rink_sog", "divisional"]
base_cols = [c for c in base_cols if (c + "_h") in ga.columns and (c + "_a") in ga.columns]
home_rows = pd.DataFrame({"gid": ga["gid"], "team": ga["team_h"]})
away_rows = pd.DataFrame({"gid": ga["gid"], "team": ga["team_a"]})
for c in base_cols:
    home_rows["tm_" + c] = ga[c + "_h"].values
    away_rows["tm_" + c] = ga[c + "_a"].values
team_ctx = pd.concat([home_rows, away_rows], ignore_index=True).drop_duplicates(["gid", "team"])
team_ctx["gid"] = pd.to_numeric(team_ctx["gid"], errors="coerce").astype("Int64")
raw = raw.merge(team_ctx, on=["gid", "team"], how="left")

# ---------- strictly prior rolling player features (shift before rolling) ----------
roll_specs = {
    "points": ["points"],
    "sog": ["sog"],
    "toi": ["opportunity"],
    "pp_toi": ["pp_toi"],
    "pp_points": ["pp_points"],
    "shifts": ["shifts"],
    "pp_unit": ["pp_unit"],
    "ev_seconds": ["ev_seconds"],
    "five_seconds": ["five_seconds"],
    "pp_seconds": ["pp_seconds"],
    "pp_share": ["pp_share"],
    "icf": ["icf"],
    "iff": ["iff"],
    "on_cf": ["on_cf"],
    "on_ca": ["on_ca"],
}
feat_cols = []
raw = raw.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
g = raw.groupby("pid", sort=False)
# games played before this game and rest days
raw["games_prior"] = g.cumcount().astype(float)
raw["prev_date"] = g["date"].shift(1)
raw["rest_days"] = (raw["date"] - raw["prev_date"]).dt.days.clip(0, 30).astype(float)
for name, src in roll_specs.items():
    src_col = src[0]
    if src_col not in raw.columns:
        continue
    s = raw[src_col].astype(float)
    shifted = s.groupby(raw["pid"]).shift(1)
    raw[f"{name}_last1"] = shifted
    raw[f"{name}_mean3"] = shifted.groupby(raw["pid"]).transform(lambda x: x.rolling(3, min_periods=1).mean())
    raw[f"{name}_mean8"] = shifted.groupby(raw["pid"]).transform(lambda x: x.rolling(8, min_periods=1).mean())
    feat_cols += [f"{name}_last1", f"{name}_mean3", f"{name}_mean8"]

CTX_FEATS = ["games_prior", "rest_days", "home", "defense"] + ["tm_" + c for c in base_cols]
FEATURES_BASE = feat_cols + CTX_FEATS
FEATURES_CLF = ["line"] + FEATURES_BASE
FEATURES_REG = FEATURES_BASE

# ---------- contracts ----------
c = pickle.load(open(os.path.join(ROOT, "data", "projection_cache", "nhl_contracts.pkl"), "rb"))
c["date"] = pd.to_datetime(c["date"])
c["season"] = c["date"].dt.year.where(c["date"].dt.month >= 8, c["date"].dt.year - 1).astype(int)
c["season_label"] = c["season"].astype(str) + "-" + (c["season"] + 1).astype(str).str[-2:]
c["gid"] = pd.to_numeric(c["gid"], errors="coerce").astype("Int64")
c["pid"] = pd.to_numeric(c["pid"], errors="coerce").astype("Int64")
ml = c[c["modal"]].groupby(["gid", "pid", "market"])["line"].first().rename("modal_line")
c = c.merge(ml, on=["gid", "pid", "market"], how="left")
c["segment"] = np.where(c["modal"], "main",
                        np.where(c["line"] < c["modal_line"], "low_alt_yes",
                                 np.where(c["line"] > c["modal_line"], "high_alt_no", "alt_other")))
feat_lookup = raw[["gid", "pid"] + FEATURES_BASE].drop_duplicates(["gid", "pid"])
c = c.merge(feat_lookup, on=["gid", "pid"], how="left")
contracts = pd.DataFrame({
    "sport": "nhl",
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
    if f in contracts.columns:
        continue
    contracts[f] = pd.to_numeric(c[f], errors="coerce")

# ---------- games long (per player-game-market) ----------
game_parts = []
for market, stat_col in [("player_points", "points"), ("player_shots_on_goal", "sog")]:
    gg = pd.DataFrame({
        "sport": "nhl",
        "market": market,
        "season": raw["season"],
        "season_label": raw["season_label"],
        "date": raw["date"].dt.strftime("%Y-%m-%d"),
        "gid": raw["gid"],
        "pid": raw["pid"],
        "player": raw["team"],
        "stat_value": raw[stat_col].astype(float),
    })
    for f in FEATURES_BASE:
        gg[f] = pd.to_numeric(raw[f], errors="coerce")
    game_parts.append(gg)
games = pd.concat(game_parts, ignore_index=True).drop_duplicates(["season", "gid", "pid", "market"]).reset_index(drop=True)

contracts = contracts.sort_values(["season", "date", "gid", "market", "pid", "line"]).reset_index(drop=True)
games = games.sort_values(["season", "date", "gid", "market", "pid"]).reset_index(drop=True)
contracts.to_parquet(os.path.join(OUT, "nhl_contracts.parquet"), index=False)
games.to_parquet(os.path.join(OUT, "nhl_games.parquet"), index=False)

mono_clf = {"line": -1, "toi_last1": 1, "toi_mean3": 1, "toi_mean8": 1,
            "pp_toi_last1": 1, "pp_toi_mean3": 1, "pp_toi_mean8": 1,
            "pp_share_mean3": 1, "pp_share_mean8": 1}
mono_reg = {"toi_last1": 1, "toi_mean3": 1, "toi_mean8": 1,
            "pp_toi_last1": 1, "pp_toi_mean3": 1, "pp_toi_mean8": 1,
            "pp_share_mean3": 1, "pp_share_mean8": 1}
meta = {
    "sport": "nhl",
    "season_note": "season = start year (2023=2023-24; 2026=2026-27 partial through Oct 20 2026)",
    "train_first_season": 2023,
    "test_seasons": [2024, 2025, 2026],
    "partial_seasons": [2026],
    "features_clf": FEATURES_CLF,
    "features_reg": FEATURES_REG,
    "markets": {
        "player_points": {
            "stat_type": "count", "poisson": True,
            "synth_center_col": "points_mean3", "synth_offsets": [-1.5, 0.5, 1.5],
            "primary_label": "over", "secondary_label": "under",
            "monotone_clf": mono_clf, "monotone_reg": mono_reg,
        },
        "player_shots_on_goal": {
            "stat_type": "count", "poisson": True,
            "synth_center_col": "sog_mean3", "synth_offsets": [-1.5, 0.5, 1.5],
            "primary_label": "over", "secondary_label": "under",
            "monotone_clf": mono_clf, "monotone_reg": mono_reg,
        },
    },
}
json.dump(meta, open(os.path.join(OUT, "nhl_meta.json"), "w"), indent=2)
print("contracts", contracts.shape, "games", games.shape, "feat_clf", len(FEATURES_CLF))
print("seasons contracts", contracts.groupby(["season", "market"]).size().to_dict())
print("segments", contracts.groupby(["market", "segment"]).size().to_dict())
print("season games", games.groupby("season").size().to_dict())

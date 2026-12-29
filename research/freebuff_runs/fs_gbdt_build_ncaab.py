"""Build compact NCAAB contract/game datasets for full-season GBDT benchmark.
Read-only inputs. Writes only under research/freebuff_runs/fs_gbdt_data/.
Seasons are ending-year labels (2024 = 2023-24 ... 2026 = 2025-26).
"""
import json, os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs", "fs_gbdt_data")
os.makedirs(OUT, exist_ok=True)

f = pd.read_parquet(os.path.join(ROOT, "data", "cbb", "features.parquet"))
c = pd.read_parquet(os.path.join(ROOT, "data", "cbb", "closing_lines.parquet"))
f = f[f["season"].isin([2023, 2024, 2025, 2026])].copy()
f["date"] = f["game_day"].astype(str)
f["margin"] = pd.to_numeric(f["home_score"], errors="coerce") - pd.to_numeric(f["away_score"], errors="coerce")
f["total_points"] = pd.to_numeric(f["home_score"], errors="coerce") + pd.to_numeric(f["away_score"], errors="coerce")
f["away_conf_missing"] = f["away_conference"].isna().astype(float)
f["abs_raw_margin"] = f["raw_margin"].abs()

FEATURES_BASE = ["raw_margin", "raw_total", "predicted_tempo", "min_games", "home_games",
                 "away_games", "home_prior_games", "away_prior_games", "home_continuity",
                 "away_continuity", "neutral", "abs_raw_margin", "away_conf_missing"]
for col in ["neutral", "home_conference", "away_conference", "raw_margin", "raw_total",
            "predicted_tempo", "min_games", "home_games", "away_games", "home_prior_games",
            "away_prior_games", "home_continuity", "away_continuity", "abs_raw_margin",
            "away_conf_missing"]:
    f[col] = pd.to_numeric(f[col], errors="coerce")
FEATURES_CLF = ["line"] + FEATURES_BASE
FEATURES_REG = FEATURES_BASE

# ---------- closing lines: vig-free probabilities and offered prices ----------
def am_to_dec(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o > 0, 1.0 + o / 100.0, 1.0 + 100.0 / (-o))

c = c.copy()
c["dec_home_ml"] = am_to_dec(c["home_ml"])
c["dec_away_ml"] = am_to_dec(c["away_ml"])
c["dec_home_sp"] = am_to_dec(c["home_spread_odds"])
c["dec_away_sp"] = am_to_dec(c["away_spread_odds"])
c["dec_over"] = am_to_dec(c["over_odds"])
c["dec_under"] = am_to_dec(c["under_odds"])
for a, b, out in [("dec_home_ml", "dec_away_ml", "imp_home_ml"), ("dec_home_sp", "dec_away_sp", "imp_home_sp"),
                  ("dec_over", "dec_under", "imp_over")]:
    c[out] = c[a]
c["imp_away_ml"] = c["dec_away_ml"]
c["imp_away_sp"] = c["dec_away_sp"]
c["imp_under"] = c["dec_under"]
# raw implied (with vig) = 1/decimal
for col in ["dec_home_ml", "dec_away_ml", "dec_home_sp", "dec_away_sp", "dec_over", "dec_under"]:
    c[col.replace("dec_", "raw_imp_")] = 1.0 / c[col]

g = f.merge(c[["game_id", "home_spread", "total",
               "dec_home_ml", "dec_away_ml", "dec_home_sp", "dec_away_sp", "dec_over", "dec_under",
               "raw_imp_home_ml", "raw_imp_away_ml", "raw_imp_home_sp", "raw_imp_away_sp",
               "raw_imp_over", "raw_imp_under"]], on="game_id", how="left")
# vig-free two-way normalization
def norm2(a, b):
    s = a + b
    return a / s
g["mp_ml"] = norm2(g["raw_imp_home_ml"], g["raw_imp_away_ml"])
g["mp_sp"] = norm2(g["raw_imp_home_sp"], g["raw_imp_away_sp"])
g["mp_tot"] = norm2(g["raw_imp_over"], g["raw_imp_under"])

contract_parts = []
# moneyline
m = g[g["mp_ml"].notna() & g["margin"].notna() & (g["margin"] != 0)].copy()
contract_parts.append(pd.DataFrame({
    "sport": "ncaab", "market": "moneyline", "season": m["season"], "season_label": m["season"].astype(str),
    "date": m["date"], "gid": m["game_id"], "pid": np.nan, "player": m["home_abbr"] + "_vs_" + m["away_abbr"],
    "line": 0.0, "modal": True, "modal_line": 0.0, "segment": "main",
    "actual": m["margin"].astype(float), "y": (m["margin"] > 0).astype(float),
    "market_p": m["mp_ml"].astype(float),
    "price_primary": m["raw_imp_home_ml"].astype(float),
    "price_secondary": m["raw_imp_away_ml"].astype(float),
    "over_decimal": m["dec_home_ml"].astype(float), "under_decimal": m["dec_away_ml"].astype(float),
    "books": 1.0, "side_primary": "home", "side_secondary": "away",
    **{col: m[col].astype(float) for col in FEATURES_BASE},
}))
# spread
m = g[g["mp_sp"].notna() & g["home_spread"].notna() & g["margin"].notna()].copy()
thr = -pd.to_numeric(m["home_spread"], errors="coerce")
m = m[(m["margin"] != thr)].copy()
thr = thr.loc[m.index]
contract_parts.append(pd.DataFrame({
    "sport": "ncaab", "market": "spread", "season": m["season"], "season_label": m["season"].astype(str),
    "date": m["date"], "gid": m["game_id"], "pid": np.nan, "player": m["home_abbr"] + "_vs_" + m["away_abbr"],
    "line": thr.astype(float), "modal": True, "modal_line": thr.astype(float), "segment": "main",
    "actual": m["margin"].astype(float), "y": (m["margin"] > thr).astype(float),
    "market_p": m["mp_sp"].astype(float),
    "price_primary": m["raw_imp_home_sp"].astype(float),
    "price_secondary": m["raw_imp_away_sp"].astype(float),
    "over_decimal": m["dec_home_sp"].astype(float), "under_decimal": m["dec_away_sp"].astype(float),
    "books": 1.0, "side_primary": "home", "side_secondary": "away",
    **{col: m[col].astype(float) for col in FEATURES_BASE},
}))
# total
m = g[g["mp_tot"].notna() & g["total"].notna() & g["total_points"].notna()].copy()
thr = pd.to_numeric(m["total"], errors="coerce")
m = m[(m["total_points"] != thr)].copy()
thr = thr.loc[m.index]
contract_parts.append(pd.DataFrame({
    "sport": "ncaab", "market": "total", "season": m["season"], "season_label": m["season"].astype(str),
    "date": m["date"], "gid": m["game_id"], "pid": np.nan, "player": m["home_abbr"] + "_vs_" + m["away_abbr"],
    "line": thr.astype(float), "modal": True, "modal_line": thr.astype(float), "segment": "main",
    "actual": m["total_points"].astype(float), "y": (m["total_points"] > thr).astype(float),
    "market_p": m["mp_tot"].astype(float),
    "price_primary": m["raw_imp_over"].astype(float),
    "price_secondary": m["raw_imp_under"].astype(float),
    "over_decimal": m["dec_over"].astype(float), "under_decimal": m["dec_under"].astype(float),
    "books": 1.0, "side_primary": "over", "side_secondary": "under",
    **{col: m[col].astype(float) for col in FEATURES_BASE},
}))
contracts = pd.concat(contract_parts, ignore_index=True)
contracts = contracts.sort_values(["season", "date", "gid", "market"]).reset_index(drop=True)

# ---------- games long (per game per market) ----------
game_parts = []
for market, target in [("moneyline", "margin"), ("spread", "margin"), ("total", "total_points")]:
    m = f[f["margin"].notna() & f["total_points"].notna()].copy()
    gg = pd.DataFrame({
        "sport": "ncaab", "market": market, "season": m["season"],
        "season_label": m["season"].astype(str), "date": m["game_day"].astype(str),
        "gid": m["game_id"], "pid": np.nan, "player": m["home_abbr"] + "_vs_" + m["away_abbr"],
        "stat_value": m[target].astype(float),
    })
    for col in FEATURES_BASE:
        gg[col] = pd.to_numeric(m[col], errors="coerce")
    game_parts.append(gg)
games = pd.concat(game_parts, ignore_index=True).drop_duplicates(["season", "gid", "market"]).reset_index(drop=True)

# ---------- synthetic alt grid (unpriced calibration only) ----------
alts = pd.read_parquet(os.path.join(ROOT, "data", "cbb", "oos_synthetic_alts.parquet"))
alts = alts[alts["season"].isin([2025, 2026])].copy()
alts = alts.merge(f[["game_id", "margin", "total_points"] + FEATURES_BASE], on="game_id", how="left")
alts["market"] = np.where(alts["kind"] == "synthetic_alt_spread", "spread", "total")
# spread: y=1 iff direction*margin > line; total: y=1 iff direction*total > direction*line
alts["line_oriented"] = np.where(alts["market"] == "spread",
                                  alts["line"].astype(float),
                                  alts["direction"].astype(float) * alts["line"].astype(float))
alts = alts.rename(columns={"game_id": "gid", "p": "p_existing"})
alts_out = alts[["season", "date" if "date" in alts.columns else "game_day", "gid", "market",
                 "direction", "line", "line_oriented", "y", "p_existing"] + FEATURES_BASE].copy()
alts_out = alts_out.rename(columns={"game_day": "date"})
alts_out.to_parquet(os.path.join(OUT, "ncaab_alts.parquet"), index=False)

contracts.to_parquet(os.path.join(OUT, "ncaab_contracts.parquet"), index=False)
games.to_parquet(os.path.join(OUT, "ncaab_games.parquet"), index=False)

mono_ml_sp_clf = {"line": -1, "raw_margin": 1, "predicted_tempo": 0}
mono_ml_sp_reg = {"raw_margin": 1}
mono_tot_clf = {"line": -1, "raw_total": 1, "predicted_tempo": 1}
mono_tot_reg = {"raw_total": 1, "predicted_tempo": 1}
meta = {
    "sport": "ncaab",
    "season_note": "season = ending year (2024=2023-24, 2025=2024-25, 2026=2025-26); 2023 warm-up only (no closing prices)",
    "train_first_season": 2023,
    "test_seasons": [2024, 2025, 2026],
    "partial_seasons": [],
    "features_clf": FEATURES_CLF,
    "features_reg": FEATURES_REG,
    "alt_eval_seasons": [2025, 2026],
    "markets": {
        "moneyline": {
            "stat_type": "continuous_normal", "poisson": False,
            "synth_center_col": "raw_margin", "synth_offsets": [0.0], "synth_fixed_line": 0.0,
            "primary_label": "home", "secondary_label": "away",
            "monotone_clf": mono_ml_sp_clf, "monotone_reg": mono_ml_sp_reg,
        },
        "spread": {
            "stat_type": "continuous_normal", "poisson": False,
            "synth_center_col": "raw_margin", "synth_offsets": [-7.5, -2.5, 2.5, 7.5],
            "primary_label": "home", "secondary_label": "away",
            "monotone_clf": mono_ml_sp_clf, "monotone_reg": mono_ml_sp_reg,
        },
        "total": {
            "stat_type": "continuous_normal", "poisson": False,
            "synth_center_col": "raw_total", "synth_offsets": [-7.5, -2.5, 2.5, 7.5],
            "primary_label": "over", "secondary_label": "under",
            "monotone_clf": mono_tot_clf, "monotone_reg": mono_tot_reg,
        },
    },
}
json.dump(meta, open(os.path.join(OUT, "ncaab_meta.json"), "w"), indent=2)
print("contracts", contracts.shape, "games", games.shape, "alts", alts_out.shape)
print("contracts by season/kind", contracts.groupby(["season", "market"]).size().to_dict())
print("games by season", games.groupby("season").size().to_dict())
print("alt by season/kind", alts_out.groupby(["season", "market"]).size().to_dict())

#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0091 v9 count-only inspection (NO ROI computed).

Reads the existing read-only derived entry panel (real Kalshi bid/ask only,
ET slate dates <= 2026-12-26; no DB access).  Builds NEW feature-only masks that
continue V01-V218 and writes mask_counts_v9.json.  Thresholds are fit only on
ET dates < 2026-12-13 (train window) from features (never outcomes).
"""
import json, os
import pandas as pd, numpy as np

ROOT = "/workspace/master-betting"
PANEL = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet")
OUT = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261229_1534_0091_work/mask_counts_v9.json")
TRAIN_CUT = "2026-12-13"


def build_features():
    df = pd.read_parquet(PANEL)
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid", "y", "depth", "sigma_ratio",
              "model_p_hist", "model_p_log", "line", "line_num", "minutes_to_tip", "spread"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    assert "translated_main_fair" not in df.columns, "synthetic ask column present"
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach"
    assert str(df["sd"].min()) >= "2026-12-03"
    n0 = len(df)
    m_tot = (df[(df["market_type"] == "total") & df["is_main"]]
             .groupby("game_key")["line"].min().rename("main_total").reset_index())
    m_spr = (df[(df["market_type"] == "spread") & df["is_main"]]
             .groupby("game_key")["line"].min().rename("main_spread").reset_index())
    df = df.merge(m_tot, on="game_key", how="left").merge(m_spr, on="game_key", how="left")
    assert len(df) == n0, "row duplication"
    df["line_dist"] = np.where(
        df["market_type"] == "total", (df["line"] - df["main_total"]).abs(),
        np.where(df["market_type"] == "spread", (df["line"] - df["main_spread"]).abs(), np.nan))

    # --- NEW feature-only calendar / slate features (ET slate date sd already ET) ---
    dt = pd.to_datetime(df["sd"])
    df["weekend"] = dt.dt.dayofweek.isin([5, 6])
    # game start time ET = snapshot_ts_utc + minutes_to_tip, converted to America/New_York
    ts = pd.to_datetime(df["snapshot_ts_utc"], utc=True) + pd.to_timedelta(df["minutes_to_tip"], unit="m")
    df["start_hour_et"] = ts.dt.tz_convert("America/New_York").dt.hour
    df["start_day_et"] = df["start_hour_et"] < 17
    gpd = df.groupby("sd")["game_key"].nunique()
    df["slate_games"] = df["sd"].map(gpd)

    # --- NEW ladder structure: both teams have a near spread rung vs single team ---
    sp = df[(df["market_type"] == "spread") & (df["bucket"] == "near")]
    team_near_cnt = sp.groupby("game_key")["team"].nunique()
    df["both_near_spread"] = df["game_key"].map(team_near_cnt).eq(2) & (df["market_type"] == "spread") & (df["bucket"] == "near")
    df["single_near_spread"] = df["game_key"].map(team_near_cnt).eq(1) & (df["market_type"] == "spread") & (df["bucket"] == "near")
    df["spread_line_eq_main"] = (df["market_type"] == "spread") & (df["bucket"] == "near") & (df["line_dist"] == 0)

    # --- NEW cross-market ratio main_spread/main_total ---
    df["spr_tot_ratio"] = df["main_spread"] / df["main_total"]
    df["live_hist_diff"] = df["model_p_log"] - df["model_p_hist"]
    df["mdl_disagree_up"] = (df["live_model_ok"].astype(bool) & df["live_hist_diff"].notna()
                             & (df["live_hist_diff"] >= 0.03))
    df["mdl_disagree_dn"] = (df["live_model_ok"].astype(bool) & df["live_hist_diff"].notna()
                             & (df["live_hist_diff"] <= -0.03))
    df["tight_1c"] = df["spread"] <= 0.01 + 1e-9

    # --- NEW team back-to-back (played previous ET date), spread rows only ---
    spall = df[df["market_type"] == "spread"][["sport", "sd", "team"]].drop_duplicates()
    team_dates = spall.groupby(["sport", "team"])["sd"].apply(set).to_dict()
    b2b = np.zeros(len(df), dtype=bool)
    m = df["market_type"] == "spread"
    for pos, r in enumerate(df.loc[m].itertuples()):
        prev = (pd.to_datetime(r.sd) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        b2b[np.flatnonzero(m)[pos]] = prev in team_dates.get((r.sport, r.team), set())
    df["b2b_spread"] = b2b & m

    # --- train-window feature-only medians (ET dates < 2026-12-13) ---
    tr = df[df["sd"] < TRAIN_CUT]
    med_slate = float(tr.groupby("sd")["game_key"].nunique().median())
    tr_ratio = tr.groupby("game_key")["spr_tot_ratio"].first().dropna()
    med_ratio = float(tr_ratio.median())
    df["large_slate"] = df["slate_games"] >= med_slate
    df["ratio_high"] = df["spr_tot_ratio"].notna() & (df["spr_tot_ratio"] >= med_ratio)
    df["ratio_low"] = df["spr_tot_ratio"].notna() & (df["spr_tot_ratio"] < med_ratio)
    return df, dict(train_cut=TRAIN_CUT, median_slate_games_train=med_slate,
                    median_spr_tot_ratio_train=med_ratio)


def mask_dict(g):
    near = g["bucket"] == "near"
    ns = near & (g["market_type"] == "spread")
    nt = near & (g["market_type"] == "total")
    return {
        "near_weekend": near & g["weekend"],
        "near_large_slate": near & g["large_slate"],
        "near_spread_both_near": ns & g["both_near_spread"],
        "near_spread_single_near": ns & g["single_near_spread"],
        "near_spread_line_eq_main": ns & g["spread_line_eq_main"],
        "near_spread_ratio_high": ns & g["ratio_high"],
        "near_total_ratio_high": nt & g["ratio_high"],
        "near_spread_ratio_low": ns & g["ratio_low"],
        "near_total_ratio_low": nt & g["ratio_low"],
        "near_start_day": near & g["start_day_et"],
        "near_model_disagree_up": near & g["mdl_disagree_up"],
        "near_model_disagree_dn": near & g["mdl_disagree_dn"],
        "near_spread_tight": ns & g["tight_1c"],
        "near_total_tight": nt & g["tight_1c"],
        "near_spread_b2b": ns & g["b2b_spread"],
    }


if __name__ == "__main__":
    if os.path.exists(OUT):
        raise SystemExit(f"NO-OVERWRITE guard: refusing existing target {OUT}")
    df, fits = build_features()
    g = df[df["y"].notna()]
    masks = mask_dict(g)
    out = dict(fits=fits, counts={})
    for k, m in masks.items():
        s = g[m]
        out["counts"][k] = {"n": int(len(s)), "dates": int(s["sd"].nunique()),
                            "games": int(s["game_key"].nunique())}
        print(f"{k:28s} n={len(s):6d} dates={s['sd'].nunique():2d} games={s['game_key'].nunique():4d}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    print("wrote", OUT)

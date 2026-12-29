#!/usr/bin/env python3
"""XRES-039 stage 1: build read-only cached panels for sequential rollover audit.

Outputs (inside research/freebuff_runs/xres039_work/):
  f3_entries.parquet   one entry per ticker-side-slate_date from real Kalshi quotes
  hist_legs.parquet    real-vig historical NBA/NFL/NHL legs (2023-24..2025-26) + walk-forward p_model
  native_h_fit.json    observed RFQ native combo haircut fit H(k) from pre-F3-OOS fills

No SQLite opened. No writes outside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import os
import sys
import time
import warnings

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "xres039_work")
os.makedirs(WORK, exist_ok=True)

QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------------------
# 1. F3 Kalshi quote panel entries
# ---------------------------------------------------------------------------
def build_f3():
    log("building F3 quote panel entries")
    results = {}
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                results[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(results.keys()), "result": list(results.values())})

    con = duckdb.connect()
    con.register("res", rd)
    q = f"""
        SELECT t.ticker, t.side, t.series, t.sport, t.market_type,
               t.event_ticker, t.game_key AS gid, t.game_id,
               t.snapshot_id, t.snapshot_ts_utc, t.game_start_utc,
               t.minutes_to_tip, t.pregame,
               t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
               t.bid, t.ask, (t.ask - t.bid) AS spread,
               t.yes_bid_size, t.yes_ask_size,
               t.model_p_raw, t.model_p,
               r.result
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) t
        JOIN res r USING(ticker)
        WHERE t.sport IN ('NBA','NFL','NHL')
          AND t.side IN ('yes','no')
          AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= 0.15
          AND t.minutes_to_tip > 0
          AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    log(f"F3 raw filtered rows={len(df):,} tickers={df.ticker.nunique():,}")
    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    df["game_start"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["slate_date"] = (
        df["game_start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    )
    df = df[~df["slate_date"].str[5:].isin(["11-28", "11-29"])].copy()
    df["hit"] = (df["result"] == df["side"]).astype(int)
    # qlog model_p_raw is already side-specific P(this side wins), verified by paired rows summing to 1
    df["model_p_side"] = df["model_p_raw"]
    df["devig_fair"] = np.where(
        df["side"] == "yes",
        df["yes_ask"] / (df["yes_ask"] + df["no_ask"]),
        df["no_ask"] / (df["yes_ask"] + df["no_ask"]),
    )
    df["opp_ask"] = np.where(df["side"] == "yes", df["no_ask"], df["yes_ask"])

    df = df.sort_values(["ticker", "side", "slate_date", "snapshot_ts"]).reset_index(drop=True)
    g = df.groupby(["ticker", "side", "slate_date"], sort=False)
    df["future_min_ask"] = g["ask"].transform(
        lambda s: s.iloc[::-1].cummin().iloc[::-1].shift(-1)
    )
    df["n_future"] = g["snapshot_ts"].transform("size") - g.cumcount() - 1

    # entry snapshot: nearest T-120 with a future pre-tip snapshot, restricted to 30-240 min pre-tip
    cand = df[df["future_min_ask"].notna() & (df["minutes_to_tip"] <= 240.0)].copy()
    cand["dist"] = (cand["minutes_to_tip"] - 120.0).abs()
    cand = cand.sort_values(["ticker", "side", "slate_date", "dist", "snapshot_ts"])
    entry = cand.drop_duplicates(["ticker", "side", "slate_date"], keep="first").copy()
    entry["spread_c"] = np.rint(entry["spread"] * 100.0).astype(int)
    sym = 0.01
    entry["L_bid"] = entry["bid"]
    entry["L_1c"] = np.minimum(entry["bid"] + sym, entry["ask"] - sym)
    fma = entry["future_min_ask"].to_numpy(float)
    entry["fill_bid"] = (fma <= entry["L_bid"].to_numpy(float) + 1e-9).astype(int)
    entry["fill_1c"] = (fma <= entry["L_1c"].to_numpy(float) + 1e-9).astype(int)
    keep = [
        "ticker", "side", "series", "sport", "market_type", "event_ticker", "gid",
        "game_id", "snapshot_id", "snapshot_ts", "game_start", "slate_date",
        "minutes_to_tip", "bid", "ask", "spread", "spread_c", "yes_bid", "yes_ask",
        "no_bid", "no_ask", "opp_ask", "devig_fair", "model_p_raw", "model_p_side",
        "future_min_ask", "n_future", "result", "hit", "L_bid", "L_1c",
        "fill_bid", "fill_1c",
    ]
    entry = entry[keep].reset_index(drop=True)
    entry.to_parquet(os.path.join(WORK, "f3_entries.parquet"), index=False)
    log(f"F3 entries rows={len(entry):,} tickers={entry.ticker.nunique():,} dates={entry.slate_date.nunique()}")
    log(entry.groupby("sport").agg(n=("ticker", "size"), dates=("slate_date", "nunique"),
                                   games=("game_id", "nunique")).to_string())
    return entry


# ---------------------------------------------------------------------------
# 2. Historical real-vig legs + walk-forward logistic model p_model
# ---------------------------------------------------------------------------
HIST_FEATS = {
    "NBA": ["line", "alt_dist", "f_mean", "f_sd", "f_min_mean", "f_min_sd",
            "f_pct_min24", "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b",
            "f_three_in_four", "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp",
            "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior"],
    "NFL": ["line", "alt_dist", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage",
            "f_target_share", "f_wopr", "f_route", "f_snap", "f_spread", "f_total",
            "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp", "f_is_qb",
            "f_is_rb", "f_is_wr", "f_is_te"],
    "NHL": ["line", "alt_dist", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts",
            "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_rest", "f_b2b",
            "f_backup", "f_opp_b2b", "f_close_ml", "f_close_tot", "f_team_gf10",
            "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10"],
}


def build_hist():
    log("building historical real-vig leg panel")
    con = duckdb.connect()
    all_cols = set(con.execute(
        "describe select * from 'research/freebuff_runs/fs_parlay_legs.parquet'"
    ).fetchdf()["column_name"].tolist())
    base = ["leg_id", "sport", "season", "date", "gid", "entity", "player_key",
            "market", "side", "line", "alt_dist", "ask", "fair", "hit", "price_source"]
    wanted = set(base)
    for v in HIST_FEATS.values():
        wanted.update(v)
    wanted = sorted(c for c in wanted if c in all_cols)
    sel = ", ".join(wanted)
    legs = con.execute(f"""
        SELECT {sel}
        FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')
        WHERE sport IN ('NBA','NFL','NHL')
          AND price_source <> 'translated_main_fair'
          AND price_source IS NOT NULL
          AND ask IS NOT NULL AND fair IS NOT NULL AND hit IS NOT NULL
          AND ask > 0.01 AND ask < 0.99 AND fair > 0 AND fair < 1
          AND ask >= fair
          AND date NOT IN ('2026-11-28','2026-11-29')
    """).fetchdf()
    con.close()
    log(f"hist real-vig legs={len(legs):,}")

    legs["model_p"] = np.nan
    legs["model_fold"] = ""
    for sp in ["NBA", "NFL", "NHL"]:
        feats = [f for f in HIST_FEATS[sp] if f in legs.columns]
        sub = legs[legs["sport"] == sp].copy()
        # Fit on YES rows only (paired mirror rows); map NO as 1 - p_yes.
        yes = sub[sub["side"] == "YES"].copy()
        for oos_season, train_seasons in [("2024-25", ["2023-24"]),
                                          ("2025-26", ["2023-24", "2024-25"])]:
            tr = yes[yes["season"].isin(train_seasons)]
            te = yes[yes["season"] == oos_season]
            if len(tr) < 200 or len(te) == 0:
                continue
            Xtr = tr[feats].apply(pd.to_numeric, errors="coerce")
            med = Xtr.median()
            Xtr = Xtr.fillna(med).fillna(0.0).to_numpy(float)
            Xte = te[feats].apply(pd.to_numeric, errors="coerce").fillna(med).fillna(0.0).to_numpy(float)
            ytr = tr["hit"].to_numpy(int)
            sc = StandardScaler().fit(Xtr)
            lr = LogisticRegression(C=0.5, max_iter=2000, solver="lbfgs")
            lr.fit(sc.transform(Xtr), ytr)
            p_yes = lr.predict_proba(sc.transform(Xte))[:, 1]
            # write predictions for YES and mirrored NO via pairing key
            key_cols = ["gid", "entity", "market", "line", "date"]
            tmp_map = te[key_cols].copy()
            tmp_map["_p_yes"] = p_yes
            tmp_map = tmp_map.drop_duplicates(key_cols, keep="first")
            oos = legs[(legs["sport"] == sp) & (legs["season"] == oos_season)].copy()
            oos["_orig_idx"] = oos.index.to_numpy()
            oos = oos.merge(tmp_map, on=key_cols, how="left")
            p_full = np.where(oos["side"].to_numpy() == "YES", oos["_p_yes"].to_numpy(),
                              1.0 - oos["_p_yes"].to_numpy())
            idx = oos["_orig_idx"].to_numpy()
            legs.loc[idx, "model_p"] = p_full
            legs.loc[idx, "model_fold"] = oos_season
            log(f"hist model {sp} {oos_season}: matched={int(np.isfinite(p_full).sum())}/{len(p_full)}")
            brier_m = float(np.mean((p_yes - te["hit"].to_numpy(int)) ** 2))
            brier_f = float(np.mean((te["fair"].to_numpy(float) - te["hit"].to_numpy(int)) ** 2))
            log(f"hist model {sp} {oos_season}: train={len(tr)} test={len(te)} "
                f"brier_model={brier_m:.4f} brier_fair={brier_f:.4f}")

    legs["edge_model"] = legs["model_p"] - legs["fair"]
    legs["bid_approx"] = np.clip(2.0 * legs["fair"] - legs["ask"], 0.01, 0.99)
    legs["spread_approx"] = legs["ask"] - legs["bid_approx"]
    keep_cols = base + ["model_p", "model_fold", "edge_model", "bid_approx", "spread_approx"]
    legs[keep_cols].to_parquet(os.path.join(WORK, "hist_legs.parquet"), index=False)
    log("hist by sport/season:")
    log(legs.groupby(["sport", "season"]).agg(
        n=("leg_id", "size"), dates=("date", "nunique"),
        hit=("hit", "mean"), fair=("fair", "mean"), ask=("ask", "mean"),
        model_cov=("model_p", lambda x: float(np.isfinite(x).mean()))
    ).to_string())
    return legs


# ---------------------------------------------------------------------------
# 3. Observed RFQ native combo haircut H(k)
# ---------------------------------------------------------------------------
def build_native_fit():
    log("fitting native RFQ combo haircut H(k)")
    frames = []
    for name, path in [
        ("rfq_fills", os.path.join(HERE, "rfq_fills.csv")),
        ("fbq005_fills", os.path.join(HERE, "fbq005_fills.csv")),
    ]:
        d = pd.read_csv(path)
        if name == "fbq005_fills":
            d = d.rename(columns={"fill_fair_a_rfq": "fill_fair_a"})
        keep = ["order_id", "slate_date", "n_legs", "fill_price", "posted_mult",
                "allin_mult", "fill_fair_a", "fill_fair_a_prefee", "won"]
        for c in keep:
            if c not in d.columns:
                d[c] = np.nan
        frames.append(d[keep].assign(src=name))
    f = pd.concat(frames, ignore_index=True)
    f["src_rank"] = np.where(f["src"] == "rfq_fills", 0, 1)
    f = f.sort_values(["order_id", "src_rank", "fill_fair_a_prefee"])
    f = f.drop_duplicates("order_id", keep="first")
    f["n_legs"] = pd.to_numeric(f["n_legs"], errors="coerce")
    f["ratio_pre"] = pd.to_numeric(f["fill_fair_a_prefee"], errors="coerce")
    f["ratio_allin"] = pd.to_numeric(f["fill_fair_a"], errors="coerce")
    f = f[(f["n_legs"] >= 2) & f["ratio_pre"].notna() & (f["ratio_pre"] > 0)].copy()
    fit = f[f["slate_date"].astype(str) < "2026-12-14"].copy()
    fit = fit[fit["ratio_pre"].between(0.05, 10.0)].copy()
    fit["y"] = np.log(1.0 / fit["ratio_pre"])
    fit["x"] = np.log(fit["n_legs"].astype(float))
    X = np.column_stack([np.ones(len(fit)), fit["x"].to_numpy(float)])
    beta, *_ = np.linalg.lstsq(X, fit["y"].to_numpy(float), rcond=None)
    pred = X @ beta
    resid = fit["y"].to_numpy(float) - pred
    fit["H_pre_obs"] = 1.0 / fit["ratio_pre"]
    out = {
        "fit_rows": int(len(fit)),
        "fit_dates_min": str(fit["slate_date"].min()),
        "fit_dates_max": str(fit["slate_date"].max()),
        "coef_intercept": float(beta[0]),
        "coef_log_k": float(beta[1]),
        "resid_sd": float(np.std(resid, ddof=2)) if len(fit) > 2 else None,
        "formula": "log(H_prefee)=b0+b1*log(k); c_native=prod(leg_ask)*max(H,1.0); then exact Kalshi taker fee on c_native",
        "k_curve": {},
        "obs_by_k_band": [],
        "obs_all_rows": int(len(f)),
    }
    for k in [2, 3, 4, 6, 10, 16, 20, 30, 50]:
        out["k_curve"][str(k)] = float(max(1.0, np.exp(beta[0] + beta[1] * np.log(k))))
    for lo, hi in [(2, 5), (6, 10), (11, 15), (16, 30), (31, 100)]:
        b = fit[(fit["n_legs"] >= lo) & (fit["n_legs"] <= hi)]
        if len(b):
            out["obs_by_k_band"].append({
                "k_lo": lo, "k_hi": hi, "n": int(len(b)),
                "median_H_pre": float(b["H_pre_obs"].median()),
                "mean_H_pre": float(b["H_pre_obs"].mean()),
                "median_ratio_pre": float(b["ratio_pre"].median()),
                "win_rate": float(b["won"].dropna().mean()) if b["won"].notna().any() else None,
            })
    with open(os.path.join(WORK, "native_h_fit.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    log("native H curve: " + json.dumps({k: round(v, 4) for k, v in out["k_curve"].items()}))
    log("native fit coef: " + str([round(float(beta[0]), 4), round(float(beta[1]), 4)]) +
        f" fit_rows={len(fit)} resid_sd={out['resid_sd']:.4f}")
    for b in out["obs_by_k_band"]:
        log("  band " + json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in b.items()}))
    return out


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "f3"):
        build_f3()
    if which in ("all", "hist"):
        build_hist()
    if which in ("all", "native"):
        build_native_fit()

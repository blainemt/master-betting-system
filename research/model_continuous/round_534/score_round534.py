#!/usr/bin/env python3
"""Round 534: microstructure quote-shock follow/fade on the post-Dec-18 settled
real-Kalshi slice (Dec 19-25, 2026 PT) + MR-80 low-minutes opposite-side NO check.

Read-only on quote_time_log snapshots, forward_tracker/results.jsonl, and
engine/shadow_fixes.py. Writes result.json and event/leg CSVs under round_534
and registers looks in LOOK_LEDGER.jsonl. No orders, no production edits.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))

from engine import shadow_fixes as sf  # noqa: E402
import look_ledger  # noqa: E402

SEED = 20261234
BOOT_DRAWS = 2000
DATE_MIN = "2026-12-19"
DATE_MAX = "2026-12-25"
SAMPLE_A = "sweep_follow_fade_post_dec18_2026"
SAMPLE_B = "mr80_lowminutes_no_side_dec19_25_2026"
SHOCK = 0.03
BAND_LO, BAND_HI = 0.35, 0.70
MIN_GAP_MIN, MAX_GAP_MIN = 5.0, 180.0
MIN_MTT, MAX_MTT = 5.0, 1440.0

QUOTE_COLS = [
    "snapshot_id", "snapshot_ts_utc", "sport", "series", "game_date_pt",
    "game_id", "game_key", "ticker", "side", "yes_bid", "yes_ask", "ask",
    "ask_valid", "pregame", "minutes_to_tip", "proj_minutes",
]


def load_results():
    res = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
                res[d["ticker"]] = d["result"]
    return res


def load_quotes(tickers):
    logdir = ROOT / "research/model_continuous/quote_time_log/log"
    files = sorted(logdir.glob("snap_*.parquet"))
    files = [f for f in files if f.name >= "snap_20261219"]
    parts = []
    for f in files:
        df = pd.read_parquet(f, columns=QUOTE_COLS)
        df = df[df["ticker"].isin(tickers)]
        if len(df):
            parts.append(df)
    d = pd.concat(parts, ignore_index=True)
    d = d[d["game_date_pt"].astype(str).between(DATE_MIN, DATE_MAX)]
    return d


def boot_ratio_ci(num, den, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    n = len(num)
    if n < 5:
        return None, None, None
    cl = {}
    for i, c in enumerate(clusters):
        cl.setdefault(str(c), []).append(i)
    keys = list(cl.keys())
    k = len(keys)
    if k < 5:
        return None, None, None
    c_num = np.array([float(np.sum(num[cl[g]])) for g in keys])
    c_den = np.array([float(np.sum(den[cl[g]])) for g in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_draws, k))
    bn = c_num[idx].sum(axis=1)
    bd = c_den[idx].sum(axis=1)
    ok = bd > 1e-12
    if not np.any(ok):
        return None, None, None
    draws = bn[ok] / bd[ok]
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)], draws, k


def boot_mean_ci(vals, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    if len(vals) < 5:
        return None
    cl = {}
    for i, c in enumerate(clusters):
        cl.setdefault(str(c), []).append(i)
    keys = list(cl.keys())
    if len(keys) < 5:
        return None
    c_sum = np.array([float(np.sum(vals[cl[g]])) for g in keys])
    c_cnt = np.array([float(len(cl[g])) for g in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(n_draws, len(keys)))
    stats = c_sum[idx].sum(axis=1) / c_cnt[idx].sum(axis=1)
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)]


def roi_stats(y, ask, games, dates, seed=SEED):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    n = int(len(y))
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0}
    fee = sf.kalshi_taker_fee_ceil(ask)
    pnl = y - ask - fee
    cost = ask + fee
    roi = float(np.sum(pnl) / np.sum(cost))
    mean_pnl = float(np.mean(pnl))
    hit = float(np.mean(y))
    mean_ask = float(np.mean(ask))
    gc_ci, draws, k_games = boot_ratio_ci(pnl, cost, games, seed=seed)
    dc_ci, _, k_dates = boot_ratio_ci(pnl, cost, dates, seed=seed)
    mp_ci = boot_mean_ci(pnl, games, seed=seed)
    p_raw = None
    se_roi = None
    if draws is not None and len(draws) > 1:
        se_roi = float(np.std(draws, ddof=1))
        if se_roi > 0:
            z = abs(roi) / se_roi
            p_raw = float(math.erfc(z / math.sqrt(2.0)))
        else:
            p_raw = 0.0 if abs(roi) > 0 else 1.0
    return {
        "n": n,
        "games": int(k_games) if k_games is not None else len(set(map(str, games))),
        "dates": int(k_dates) if k_dates is not None else len(set(map(str, dates))),
        "hit": round(hit, 6),
        "mean_ask": round(mean_ask, 6),
        "hit_minus_ask": round(hit - mean_ask, 6),
        "mean_pnl_ceil": round(mean_pnl, 6),
        "mean_pnl_ceil_game_ci": mp_ci,
        "roi_ceil": round(roi, 6),
        "roi_ceil_game_ci": gc_ci,
        "roi_ceil_date_ci": dc_ci,
        "roi_boot_sd": round(se_roi, 6) if se_roi is not None else None,
        "p_raw": p_raw,
    }


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out = [1.0] * len(ps)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = running
    return out


def main():
    # Capacity check before opening outcomes (uses only ledger metadata + yield).
    cap = look_ledger.check_planned_looks({SAMPLE_A: 3, SAMPLE_B: 1})

    res = load_results()
    d = load_quotes(set(res.keys()))
    d["yes_bid"] = pd.to_numeric(d["yes_bid"], errors="coerce")
    d["yes_ask"] = pd.to_numeric(d["yes_ask"], errors="coerce")
    d["minutes_to_tip"] = pd.to_numeric(d["minutes_to_tip"], errors="coerce")
    d["proj_minutes"] = pd.to_numeric(d["proj_minutes"], errors="coerce")
    d["snapshot_ts_utc"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True)
    d["game_cluster"] = d["game_id"].astype(str).where(d["game_id"].notna(), d["game_key"].astype(str))
    # base yes-side quote rows
    y = d[(d["side"] == "yes") & (d["ask_valid"] == True) & (d["pregame"] == True)].copy()  # noqa: E712
    y = y.drop_duplicates(subset=["ticker", "snapshot_id"], keep="first")
    y["spread"] = y["yes_ask"] - y["yes_bid"]
    y["mid_yes"] = (y["yes_bid"] + y["yes_ask"]) / 2.0

    # ---------------- Test A ----------------
    ya = y[
        y["yes_bid"].notna() & y["yes_ask"].notna()
        & (y["yes_bid"] > 0) & (y["yes_ask"] > y["yes_bid"]) & (y["yes_ask"] < 1)
        & (y["spread"] <= 0.05)
        & y["minutes_to_tip"].between(MIN_MTT, MAX_MTT)
    ].copy()
    ya = ya.sort_values(["ticker", "snapshot_ts_utc", "snapshot_id"])
    g = ya.groupby("ticker", sort=False)
    ya["prev_mid"] = g["mid_yes"].shift(1)
    ya["prev_ts"] = g["snapshot_ts_utc"].shift(1)
    ya["prev_spread"] = g["spread"].shift(1)
    ya["gap_min"] = (ya["snapshot_ts_utc"] - ya["prev_ts"]).dt.total_seconds() / 60.0
    ya["move"] = ya["mid_yes"] - ya["prev_mid"]
    valid_pair = (
        ya["prev_mid"].notna() & (ya["prev_spread"] <= 0.05)
        & ya["gap_min"].between(MIN_GAP_MIN, MAX_GAP_MIN)
    )
    ev = ya[valid_pair & (ya["move"].abs() >= SHOCK - 1e-12)].copy()
    ev["abs_move"] = ev["move"].abs()
    first = ev.sort_values(["ticker", "snapshot_ts_utc", "snapshot_id"]).drop_duplicates("ticker", keep="first").copy()
    first["direction"] = np.where(first["move"] > 0, "up", "down")
    first["no_ask"] = 1.0 - first["yes_bid"]
    first["follow_ask"] = np.where(first["direction"] == "up", first["yes_ask"], first["no_ask"])
    first["fade_ask"] = np.where(first["direction"] == "up", first["no_ask"], first["yes_ask"])
    first["y_yes"] = first["ticker"].map(lambda t: 1.0 if res[t] == "yes" else 0.0)
    first["y_follow"] = np.where(first["direction"] == "up", first["y_yes"], 1.0 - first["y_yes"])
    first["y_fade"] = 1.0 - first["y_follow"]
    first["result"] = first["ticker"].map(res)
    first["snapshot_ts_utc_str"] = first["snapshot_ts_utc"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    ev_valid = first[
        first["follow_ask"].between(0.02, 0.98) & first["fade_ask"].between(0.02, 0.98)
        & first["game_cluster"].notna()
    ].copy()

    def arm_stats(frame, ask_col, y_col, tag):
        return roi_stats(
            frame[y_col].to_numpy(float), frame[ask_col].to_numpy(float),
            frame["game_cluster"].tolist(), frame["game_date_pt"].astype(str).tolist(),
        )

    fade_all = arm_stats(ev_valid, "fade_ask", "y_fade", "fade_all")
    follow_all = arm_stats(ev_valid, "follow_ask", "y_follow", "follow_all")
    band = ev_valid[ev_valid["fade_ask"].between(BAND_LO, BAND_HI)]
    fade_band = arm_stats(band, "fade_ask", "y_fade", "fade_band")

    looks_a = [
        ("sweep_fade_all", fade_all),
        ("sweep_follow_all", follow_all),
        ("sweep_fade_band35_70", fade_band),
    ]
    ps = [s["p_raw"] if s.get("p_raw") is not None else 1.0 for _, s in looks_a]
    hq = holm(ps) if len(ps) == 3 else [1.0] * len(ps)
    for (name, st), q in zip(looks_a, hq):
        st["holm_p"] = q

    # Descriptive sensitivities
    desc = {}
    for thr in [0.03, 0.04, 0.05, 0.08]:
        e = ev[(ev["move"].abs() >= thr - 1e-12)].sort_values(
            ["ticker", "snapshot_ts_utc", "snapshot_id"]).drop_duplicates("ticker", keep="first").copy()
        e["direction"] = np.where(e["move"] > 0, "up", "down")
        e["no_ask"] = 1.0 - e["yes_bid"]
        e["follow_ask"] = np.where(e["direction"] == "up", e["yes_ask"], e["no_ask"])
        e["fade_ask"] = np.where(e["direction"] == "up", e["no_ask"], e["yes_ask"])
        e["y_yes"] = e["ticker"].map(lambda t: 1.0 if res[t] == "yes" else 0.0)
        e["y_follow"] = np.where(e["direction"] == "up", e["y_yes"], 1.0 - e["y_yes"])
        e["y_fade"] = 1.0 - e["y_follow"]
        e = e[e["follow_ask"].between(0.02, 0.98) & e["fade_ask"].between(0.02, 0.98)]
        desc[f"thr_{thr:.2f}"] = {
            "fade_all": arm_stats(e, "fade_ask", "y_fade", "d"),
            "follow_all": arm_stats(e, "follow_ask", "y_follow", "d"),
            "fade_band35_70": arm_stats(e[e["fade_ask"].between(BAND_LO, BAND_HI)], "fade_ask", "y_fade", "d"),
            "follow_band35_70": arm_stats(e[e["follow_ask"].between(BAND_LO, BAND_HI)], "follow_ask", "y_follow", "d"),
        }
    for key, mask in [("up", ev_valid["direction"] == "up"), ("down", ev_valid["direction"] == "down")]:
        sub = ev_valid[mask]
        desc[f"dir_{key}"] = {
            "fade_all": arm_stats(sub, "fade_ask", "y_fade", "d"),
            "follow_all": arm_stats(sub, "follow_ask", "y_follow", "d"),
        }
    for sp in sorted(ev_valid["sport"].dropna().unique()):
        sub = ev_valid[ev_valid["sport"] == sp]
        desc[f"sport_{sp}"] = {
            "fade_all": arm_stats(sub, "fade_ask", "y_fade", "d"),
            "follow_all": arm_stats(sub, "follow_ask", "y_follow", "d"),
        }
    for ser in sorted(ev_valid["series"].dropna().unique()):
        sub = ev_valid[ev_valid["series"] == ser]
        if len(sub) >= 5:
            desc[f"series_{ser}"] = {
                "fade_all": arm_stats(sub, "fade_ask", "y_fade", "d"),
                "follow_all": arm_stats(sub, "follow_ask", "y_follow", "d"),
            }
    desc["by_date"] = {}
    for dt in sorted(ev_valid["game_date_pt"].astype(str).unique()):
        sub = ev_valid[ev_valid["game_date_pt"].astype(str) == dt]
        desc["by_date"][dt] = {
            "n": int(len(sub)), "games": int(sub["game_cluster"].nunique()),
            "fade_hit": round(float(sub["y_fade"].mean()), 4) if len(sub) else None,
            "fade_mean_ask": round(float(sub["fade_ask"].mean()), 4) if len(sub) else None,
            "follow_hit": round(float(sub["y_follow"].mean()), 4) if len(sub) else None,
            "follow_mean_ask": round(float(sub["follow_ask"].mean()), 4) if len(sub) else None,
        }

    # ---------------- Test B (MR-80 low-minutes NO side) ----------------
    yb = y[
        y["yes_bid"].notna() & y["yes_ask"].notna()
        & (y["yes_bid"] > 0) & (y["yes_ask"] > y["yes_bid"]) & (y["yes_ask"] < 1)
        & (y["spread"] <= 0.05)
        & y["minutes_to_tip"].between(5.0, 240.0)
    ].copy()
    yb["d30"] = (yb["minutes_to_tip"] - 30.0).abs()
    yb = yb.sort_values(["ticker", "d30", "snapshot_ts_utc"], ascending=[True, True, False])
    near = yb.drop_duplicates("ticker", keep="first").copy()
    near["no_ask"] = 1.0 - near["yes_bid"]
    near["result"] = near["ticker"].map(res)
    near["y_yes"] = near["ticker"].map(lambda t: 1.0 if res[t] == "yes" else 0.0)
    near["y_no"] = 1.0 - near["y_yes"]

    b_sel = near[
        (near["sport"] == "NBA") & near["proj_minutes"].notna()
        & (near["proj_minutes"] <= 18) & (near["yes_ask"] >= 0.75)
    ].copy()
    b_no = roi_stats(
        b_sel["y_no"].to_numpy(float), b_sel["no_ask"].to_numpy(float),
        b_sel["game_cluster"].tolist(), b_sel["game_date_pt"].astype(str).tolist(),
    )
    b_yes = roi_stats(
        b_sel["y_yes"].to_numpy(float), b_sel["yes_ask"].to_numpy(float),
        b_sel["game_cluster"].tolist(), b_sel["game_date_pt"].astype(str).tolist(),
    )
    band2 = near[
        (near["sport"] == "NBA") & near["proj_minutes"].notna()
        & (near["proj_minutes"] > 18) & (near["proj_minutes"] <= 24)
        & (near["yes_ask"] >= 0.75)
    ].copy()
    b_band2_no = roi_stats(
        band2["y_no"].to_numpy(float), band2["no_ask"].to_numpy(float),
        band2["game_cluster"].tolist(), band2["game_date_pt"].astype(str).tolist(),
    )
    b_band2_yes = roi_stats(
        band2["y_yes"].to_numpy(float), band2["yes_ask"].to_numpy(float),
        band2["game_cluster"].tolist(), band2["game_date_pt"].astype(str).tolist(),
    )
    b_by_date = {}
    for dt in sorted(b_sel["game_date_pt"].astype(str).unique()):
        sub = b_sel[b_sel["game_date_pt"].astype(str) == dt]
        b_by_date[dt] = {
            "n": int(len(sub)), "games": int(sub["game_cluster"].nunique()),
            "no_hit": round(float(sub["y_no"].mean()), 4),
            "no_mean_ask": round(float(sub["no_ask"].mean()), 4),
            "yes_hit": round(float(sub["y_yes"].mean()), 4),
            "yes_mean_ask": round(float(sub["yes_ask"].mean()), 4),
        }

    # ---------------- save rows for verification ----------------
    ev_cols = [
        "ticker", "snapshot_id", "snapshot_ts_utc_str", "sport", "series",
        "game_date_pt", "game_cluster", "direction", "move", "mid_yes",
        "yes_bid", "yes_ask", "no_ask", "follow_ask", "fade_ask",
        "minutes_to_tip", "result", "y_yes", "y_follow", "y_fade",
    ]
    ev_valid[ev_cols].to_csv(OUT / "events_testA.csv", index=False)
    b_cols = [
        "ticker", "snapshot_id", "sport", "series", "game_date_pt", "game_cluster",
        "yes_bid", "yes_ask", "no_ask", "minutes_to_tip", "proj_minutes",
        "result", "y_yes", "y_no",
    ]
    b_sel[b_cols].to_csv(OUT / "legs_testB.csv", index=False)

    # ---------------- register looks ----------------
    reg_rows = []
    for name, st in looks_a:
        if st.get("roi_ceil") is not None and st.get("roi_ceil_game_ci") is not None:
            eff = float(st["roi_ceil"])
            ci = st["roi_ceil_game_ci"]
            if ci[0] < eff < ci[1]:
                row = look_ledger.register_look(SAMPLE_A, "534", name, eff, ci, int(st["n"]))
                reg_rows.append(row)
            else:
                row = look_ledger.register_look(SAMPLE_A, "534", name, None, None, int(st["n"]))
                reg_rows.append(row)
        else:
            row = look_ledger.register_look(SAMPLE_A, "534", name, None, None, int(st.get("n", 0)))
            reg_rows.append(row)
    if b_no.get("roi_ceil") is not None and b_no.get("roi_ceil_game_ci") is not None:
        eff = float(b_no["roi_ceil"])
        ci = b_no["roi_ceil_game_ci"]
        if ci[0] < eff < ci[1]:
            look_ledger.register_look(SAMPLE_B, "534", "mr80_pm_le18_yesask_ge75_buy_no", eff, ci, int(b_no["n"]))
        else:
            look_ledger.register_look(SAMPLE_B, "534", "mr80_pm_le18_yesask_ge75_buy_no", None, None, int(b_no["n"]))
    else:
        look_ledger.register_look(SAMPLE_B, "534", "mr80_pm_le18_yesask_ge75_buy_no", None, None, int(b_no.get("n", 0)))

    # unique exposed ticker-sides
    a_tickers = set(ev_valid["ticker"])
    sides_a = {(t, "yes") for t in a_tickers} | {(t, "no") for t in a_tickers}
    b_tickers = set(b_sel["ticker"])
    sides_b = {(t, "no") for t in b_tickers}
    union_sides = sides_a | sides_b
    union_tickers = a_tickers | b_tickers

    out = {
        "round": "534",
        "date": "2026-12-26 PT",
        "slice": {"game_date_pt_min": DATE_MIN, "game_date_pt_max": DATE_MAX,
                  "results_mtime_pt": "2026-12-26 02:05 PT"},
        "capacity_check": cap,
        "testA": {
            "sample_id": SAMPLE_A,
            "params": {
                "shock": SHOCK, "band": [BAND_LO, BAND_HI],
                "gap_min": [MIN_GAP_MIN, MAX_GAP_MIN],
                "minutes_to_tip": [MIN_MTT, MAX_MTT],
                "entry_ask_bounds": [0.02, 0.98],
                "one_event_per_ticker": "first",
                "seed": SEED, "boot_draws": BOOT_DRAWS,
            },
            "n_settled_quote_tickers": int(y["ticker"].nunique()),
            "n_first_events_valid": int(len(ev_valid)),
            "games": int(ev_valid["game_cluster"].nunique()),
            "dates": sorted(ev_valid["game_date_pt"].astype(str).unique().tolist()),
            "looks": {name: st for name, st in looks_a},
            "descriptive": desc,
        },
        "testB": {
            "sample_id": SAMPLE_B,
            "params": {
                "near_tip_target_min": 30, "near_tip_window": [5, 240],
                "sport": "NBA", "proj_minutes_max": 18, "yes_ask_min": 0.75,
                "side": "NO", "seed": SEED, "boot_draws": BOOT_DRAWS,
            },
            "registered_look": {"mr80_pm_le18_yesask_ge75_buy_no": b_no},
            "descriptive_yes_side": b_yes,
            "descriptive_pm18_24": {"buy_no": b_band2_no, "buy_yes": b_band2_yes},
            "n_legs": int(len(b_sel)),
            "games": int(b_sel["game_cluster"].nunique()),
            "dates": sorted(b_sel["game_date_pt"].astype(str).unique().tolist()),
            "by_date": b_by_date,
        },
        "exposed_counts": {
            "testA_unique_tickers": len(a_tickers),
            "testB_unique_tickers": len(b_tickers),
            "overlap_tickers": len(a_tickers & b_tickers),
            "unique_tickers_union": len(union_tickers),
            "unique_ticker_sides_scored_union": len(union_sides),
            "newly_scored_prospective_real_kalshi_comparisons": 0,
            "held_out_oos_nov29": 0,
            "new_clock_snapshots": 0,
            "timed_live_ask_comparisons": 0,
            "unpriced_prospective_clock_scores": 0,
            "promotions": 0,
        },
        "registered_looks": reg_rows,
    }
    with open(OUT / "result.json", "w") as f:
        json.dump(out, f, indent=2, allow_nan=False)

    print("capacity", cap)
    for name, st in looks_a:
        print(name, json.dumps(st))
    print("TESTB_NO", json.dumps(b_no))
    print("TESTB_YES", json.dumps(b_yes))
    print("exposed", json.dumps(out["exposed_counts"]))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Exp 310 — IDEA-374 + V-374a: Opposite-Side Fade / Maker-Provide on Exp 308 M4 Stale & Broken Alt-Line Traps.
Read-only on quote_time_log/log/snap_*.parquet, forward_tracker/results.jsonl, and bugs/settle_status_cache.jsonl.
Zero live DB touches, zero live API calls.
"""
from __future__ import annotations

import glob
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/strategy_lab/exp310_idea374_m4_opposite_fade.json"
OUT_MD = ROOT / "research/strategy_lab/exp310_idea374_m4_opposite_fade.md"
SEED = 20261223
B_BOOT = 2000
PT = ZoneInfo("America/Los_Angeles")


def fee_taker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_taker_exact(p: np.ndarray) -> np.ndarray:
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker_exact(p: np.ndarray) -> np.ndarray:
    return 0.0175 * p * (1.0 - p)


def clustered_bootstrap_roi(hit: np.ndarray, cost: np.ndarray, clusters: np.ndarray, rng: np.random.Generator, B: int = B_BOOT) -> Tuple[List[float], float]:
    uniq = np.unique(clusters)
    K = len(uniq)
    if K < 2 or len(hit) == 0:
        r = float(np.sum(hit - cost) / np.sum(cost)) if np.sum(cost) > 0 else float("nan")
        return [round(r, 5), round(r, 5)], 1.0
    # Aggregate pnl and cost per cluster
    pnl = hit - cost
    c_pnl = np.array([np.sum(pnl[clusters == u]) for u in uniq], dtype=np.float64)
    c_cost = np.array([np.sum(cost[clusters == u]) for u in uniq], dtype=np.float64)
    idx = rng.integers(0, K, size=(B, K))
    b_roi = np.sum(c_pnl[idx], axis=1) / np.sum(c_cost[idx], axis=1)
    lo, hi = np.percentile(b_roi, [2.5, 97.5])
    # One-sided test for ROI > 0 (and two-sided)
    p_le0 = float(np.mean(b_roi <= 0.0))
    p_ge0 = float(np.mean(b_roi >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le0, p_ge0))
    return [round(float(lo), 5), round(float(hi), 5)], round(float(p_two), 5)


def apply_bh_holm(rows: List[Dict[str, Any]], p_key: str = "p_conservative") -> None:
    valid = [r for r in rows if r.get(p_key) is not None and not np.isnan(r[p_key]) and r.get("n", 0) > 0]
    m = len(valid)
    if m == 0:
        return
    order = np.argsort([r[p_key] for r in valid])
    pvals = np.array([valid[i][p_key] for i in order], dtype=np.float64)
    bh = np.empty(m, dtype=np.float64)
    run = 1.0
    for i in range(m - 1, -1, -1):
        run = min(run, pvals[i] * m / (i + 1))
        bh[i] = min(1.0, run)
    holm = np.empty(m, dtype=np.float64)
    run_h = 0.0
    for i in range(m):
        run_h = max(run_h, pvals[i] * (m - i))
        holm[i] = min(1.0, run_h)
    for rank, idx in enumerate(order):
        valid[idx]["bh_q"] = round(float(bh[rank]), 5)
        valid[idx]["holm_q"] = round(float(holm[rank]), 5)


def load_void_scalar() -> set:
    voids = set()
    p = ROOT / "research/bugs/settle_status_cache.jsonl"
    if p.exists():
        with open(p) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("status") == "void_scalar":
                    voids.add(d.get("ticker"))
    return voids


def load_results_map() -> Dict[str, int]:
    voids = load_void_scalar()
    res_map: Dict[str, int] = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            t = d.get("ticker")
            r = str(d.get("result", "")).lower()
            if t and t not in voids and r in ("yes", "no"):
                res_map[t] = 1 if r == "yes" else 0
    return res_map


def load_qtl(res_map: Dict[str, int]) -> pd.DataFrame:
    snaps = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "snapshot_id", "snapshot_ts_utc", "sport", "series", "market_type",
        "event_ticker", "game_id", "game_date_pt", "ticker", "line",
        "pregame", "player", "side", "bid", "ask", "ask_valid", "mid",
        "yes_bid", "yes_ask", "no_bid", "no_ask", "main_line_rank",
    ]
    dfs = []
    for f in snaps:
        try:
            df = pd.read_parquet(f, columns=cols)
            m = (
                df["ticker"].isin(res_map)
                & df["ask_valid"].fillna(False)
                & df["pregame"].fillna(False)
                & df["game_date_pt"].between("2026-12-03", "2026-12-22")
            )
            if m.any():
                dfs.append(df.loc[m])
        except Exception:
            continue
    qtl = pd.concat(dfs, ignore_index=True)
    qtl["y_yes"] = qtl["ticker"].map(res_map).astype(np.int8)
    side_lower = qtl["side"].astype(str).str.lower()
    qtl["side"] = side_lower
    qtl["hit"] = np.where(side_lower == "yes", qtl["y_yes"], 1 - qtl["y_yes"]).astype(np.int8)
    qtl["opp_hit"] = (1 - qtl["hit"]).astype(np.int8)

    # Opposite side exact quotes from Kalshi yes_bid/yes_ask/no_bid/no_ask
    opp_ask = np.where(side_lower == "yes", qtl["no_ask"], qtl["yes_ask"]).astype(np.float64)
    opp_bid = np.where(side_lower == "yes", qtl["no_bid"], qtl["yes_bid"]).astype(np.float64)
    # Fallback via 1 - bid / 1 - ask only if missing
    opp_ask = np.where(np.isnan(opp_ask) | (opp_ask <= 0) | (opp_ask >= 1), 1.0 - qtl["bid"].to_numpy(dtype=np.float64), opp_ask)
    opp_bid = np.where(np.isnan(opp_bid) | (opp_bid < 0) | (opp_bid >= 1), 1.0 - qtl["ask"].to_numpy(dtype=np.float64), opp_bid)
    qtl["opp_ask"] = np.clip(opp_ask, 0.01, 0.99)
    qtl["opp_bid"] = np.clip(opp_bid, 0.0, 0.98)
    qtl["spread"] = (qtl["ask"] - qtl["bid"].fillna(0.0)).clip(lower=0.0)
    qtl["opp_spread"] = (qtl["opp_ask"] - qtl["opp_bid"]).clip(lower=0.0)
    # Maker-at-bid+1c: improve best opp_bid by 1c without crossing opp_ask
    qtl["opp_maker_b1"] = np.where(qtl["opp_spread"] >= 0.02, qtl["opp_bid"] + 0.01, qtl["opp_bid"])
    qtl["opp_maker_b1"] = np.clip(qtl["opp_maker_b1"], 0.01, 0.99)
    qtl["opp_maker_mid"] = np.clip(0.5 * (qtl["opp_bid"] + qtl["opp_ask"]), 0.01, 0.99)

    qtl["date"] = qtl["game_date_pt"].astype(str)
    qtl["gid"] = qtl["game_id"].fillna(qtl["event_ticker"]).astype(str)
    qtl["ts_utc"] = pd.to_datetime(qtl["snapshot_ts_utc"], format="ISO8601", utc=True, errors="coerce")
    qtl = qtl.sort_values(["ticker", "side", "ts_utc"]).reset_index(drop=True)
    return qtl


def eval_opp(
    df: pd.DataFrame,
    test_id: str,
    trap_name: str,
    band_label: str,
    sport_label: str,
    exec_mode: str,
    rng: np.random.Generator,
) -> Dict[str, Any]:
    n = len(df)
    if n == 0:
        return {"test_id": test_id, "trap": trap_name, "band": band_label, "sport": sport_label, "exec": exec_mode, "n": 0, "n_days": 0, "too_short": True}

    dates = df["date"].to_numpy()
    games = df["gid"].to_numpy()
    n_days = int(df["date"].nunique())
    n_games = int(df["gid"].nunique())
    d_min, d_max = str(df["date"].min()), str(df["date"].max())

    # Original trap taker ROI (for reference)
    orig_hit = df["hit"].to_numpy(dtype=np.float64)
    orig_ask = df["ask"].to_numpy(dtype=np.float64)
    orig_c_tc = orig_ask + fee_taker_ceil(orig_ask)
    orig_roi_tc = float(np.sum(orig_hit - orig_c_tc) / np.sum(orig_c_tc))

    # Spread stats
    sp = df["opp_spread"].to_numpy(dtype=np.float64)
    sp_p25, sp_med, sp_p75, sp_p90 = np.percentile(sp, [25, 50, 75, 90])

    opp_hit = df["opp_hit"].to_numpy(dtype=np.float64)
    if exec_mode == "opp_taker":
        p = df["opp_ask"].to_numpy(dtype=np.float64)
        c_cl = p + fee_taker_ceil(p)
        c_ex = p + fee_taker_exact(p)
    elif exec_mode == "opp_maker_bid_plus_1c":
        p = df["opp_maker_b1"].to_numpy(dtype=np.float64)
        c_cl = p + fee_maker_ceil(p)
        c_ex = p + fee_maker_exact(p)
    elif exec_mode == "opp_maker_bid":
        p = np.clip(df["opp_bid"].to_numpy(dtype=np.float64), 0.01, 0.99)
        c_cl = p + fee_maker_ceil(p)
        c_ex = p + fee_maker_exact(p)
    elif exec_mode == "opp_maker_mid":
        p = df["opp_maker_mid"].to_numpy(dtype=np.float64)
        c_cl = p + fee_maker_ceil(p)
        c_ex = p + fee_maker_exact(p)
    else:
        raise ValueError(exec_mode)

    roi_cl = float(np.sum(opp_hit - c_cl) / np.sum(c_cl))
    roi_ex = float(np.sum(opp_hit - c_ex) / np.sum(c_ex))
    date_ci, p_date = clustered_bootstrap_roi(opp_hit, c_cl, dates, rng)
    game_ci, p_game = clustered_bootstrap_roi(opp_hit, c_cl, games, rng)
    p_cons = max(p_date, p_game)

    hr = float(np.mean(opp_hit))
    mp = float(np.mean(p))
    return {
        "test_id": test_id,
        "trap": trap_name,
        "band": band_label,
        "sport": sport_label,
        "exec": exec_mode,
        "n": int(n),
        "n_days": n_days,
        "n_games": n_games,
        "date_min": d_min,
        "date_max": d_max,
        "too_short": bool(n_days < 14),
        "orig_trap_roi_taker_ceil": round(orig_roi_tc, 5),
        "opp_hit_rate": round(hr, 5),
        "opp_mean_price": round(mp, 5),
        "opp_hit_minus_price": round(hr - mp, 5),
        "roi_ceil": round(roi_cl, 5),
        "roi_exact": round(roi_ex, 5),
        "date_ci95": date_ci,
        "game_ci95": game_ci,
        "p_date": p_date,
        "p_game": p_game,
        "p_conservative": p_cons,
        "spread_p25": round(float(sp_p25), 4),
        "spread_median": round(float(sp_med), 4),
        "spread_p75": round(float(sp_p75), 4),
        "spread_p90": round(float(sp_p90), 4),
        "pct_spread_le6c": round(float(np.mean(sp <= 0.0601)), 4),
        "passes_3pct_gate": bool(roi_cl > 0.03 and date_ci[0] > 0.0 and game_ci[0] > 0.0),
    }


def main() -> None:
    rng = np.random.default_rng(SEED)
    print("[1/3] Loading quote_time_log & results.jsonl (exact Exp 308 M4 pipeline)...")
    res_map = load_results_map()
    qtl = load_qtl(res_map)

    # Compute intraday d_ask per (ticker, side)
    qtl["prev_ask"] = qtl.groupby(["ticker", "side"])["ask"].shift(1)
    qtl["d_ask"] = qtl["ask"] - qtl["prev_ask"]
    qtl["ladder_key"] = qtl["event_ticker"].astype(str) + "|" + qtl["series"].astype(str) + "|" + qtl["player"].fillna("").astype(str)

    # Closing snapshot per (ticker, side)
    qtl_close = qtl.drop_duplicates(subset=["ticker", "side"], keep="last").copy()

    print("[2/3] Reconstructing exact Exp 308 M4A & M4B trap slices...")
    lad_yes = qtl_close[(qtl_close["side"] == "yes") & qtl_close["line"].notna()].sort_values(["ladder_key", "line"]).copy()
    lad_no = qtl_close[(qtl_close["side"] == "no") & qtl_close["line"].notna()].sort_values(["ladder_key", "line"]).copy()

    lad_yes["next_ask"] = lad_yes.groupby("ladder_key")["ask"].shift(-1)
    lad_yes["prev_line"] = lad_yes.groupby("ladder_key")["line"].shift(1)
    lad_yes["next_line"] = lad_yes.groupby("ladder_key")["line"].shift(-1)
    lad_yes["prev_mid"] = lad_yes.groupby("ladder_key")["mid"].shift(1)
    lad_yes["next_mid"] = lad_yes.groupby("ladder_key")["mid"].shift(-1)
    denom = lad_yes["next_line"] - lad_yes["prev_line"]
    w = np.where(denom > 0, (lad_yes["line"] - lad_yes["prev_line"]) / denom, np.nan)
    lad_yes["interp_mid"] = lad_yes["prev_mid"] + w * (lad_yes["next_mid"] - lad_yes["prev_mid"])
    lad_yes["kink_edge"] = lad_yes["interp_mid"] - lad_yes["ask"]
    lad_yes["mono_viol"] = lad_yes["next_ask"].notna() & (lad_yes["ask"] <= lad_yes["next_ask"])

    lad_no["prev_ask"] = lad_no.groupby("ladder_key")["ask"].shift(1)
    lad_no["prev_line"] = lad_no.groupby("ladder_key")["line"].shift(1)
    lad_no["next_line"] = lad_no.groupby("ladder_key")["line"].shift(-1)
    lad_no["prev_mid"] = lad_no.groupby("ladder_key")["mid"].shift(1)
    lad_no["next_mid"] = lad_no.groupby("ladder_key")["mid"].shift(-1)
    denom_n = lad_no["next_line"] - lad_no["prev_line"]
    w_n = np.where(denom_n > 0, (lad_no["line"] - lad_no["prev_line"]) / denom_n, np.nan)
    lad_no["interp_mid"] = lad_no["prev_mid"] + w_n * (lad_no["next_mid"] - lad_no["prev_mid"])
    lad_no["kink_edge"] = lad_no["interp_mid"] - lad_no["ask"]
    lad_no["mono_viol"] = lad_no["prev_ask"].notna() & (lad_no["ask"] <= lad_no["prev_ask"])

    lad_all = pd.concat([lad_yes, lad_no], ignore_index=True)

    # M4B stale alt-lines
    main_rows = qtl[qtl["main_line_rank"] == 1][["snapshot_id", "ladder_key", "side", "mid", "ts_utc"]].drop_duplicates(
        subset=["snapshot_id", "ladder_key", "side"]
    ).sort_values(["ladder_key", "side", "ts_utc"])
    main_rows["prev_main_mid"] = main_rows.groupby(["ladder_key", "side"])["mid"].shift(1)
    main_rows["d_main_mid"] = main_rows["mid"] - main_rows["prev_main_mid"]
    main_moves = main_rows[main_rows["d_main_mid"] >= 0.03][["snapshot_id", "ladder_key", "side", "d_main_mid"]]
    alt_rows = qtl[qtl["main_line_rank"].notna() & (qtl["main_line_rank"] >= 2)].merge(
        main_moves, on=["snapshot_id", "ladder_key", "side"], how="inner"
    )

    traps = {
        "M4A_broken_mono": lad_all[lad_all["mono_viol"]].copy(),
        "M4A_kink_ge3c": lad_all[lad_all["kink_edge"] >= 0.03].copy(),
        "M4A_kink_ge5c": lad_all[lad_all["kink_edge"] >= 0.05].copy(),
        "M4B_stale_alt_ge3c": alt_rows[(alt_rows["d_main_mid"] >= 0.03) & (alt_rows["d_ask"].abs() <= 0.01)].drop_duplicates(subset=["ticker", "side"], keep="first").copy(),
        "M4B_stale_alt_ge5c": alt_rows[(alt_rows["d_main_mid"] >= 0.05) & (alt_rows["d_ask"].abs() <= 0.01)].drop_duplicates(subset=["ticker", "side"], keep="first").copy(),
    }
    # Pooled M4 union (dedup by ticker, side)
    pooled = pd.concat([traps["M4A_broken_mono"], traps["M4A_kink_ge3c"], traps["M4B_stale_alt_ge3c"]], ignore_index=True).drop_duplicates(subset=["ticker", "side"], keep="first")
    traps["M4_ALL_UNION"] = pooled

    print("[3/3] Scoring opposite-side taker, maker-at-bid+1c, maker-at-bid, maker-at-mid & V-374a sport splits...")
    BANDS = [(0.35, 0.70, "35_70c"), (0.70, 0.85, "70_85c")]
    results: List[Dict[str, Any]] = []

    # Primary IDEA-374: all 6 trap definitions x 2 bands x 4 exec modes (taker, maker_b1, maker_bid, maker_mid)
    for tname, tdf in traps.items():
        for lo, hi, blab in BANDS:
            sub = tdf[tdf["ask"].between(lo, hi)]
            for ex in ["opp_taker", "opp_maker_bid_plus_1c", "opp_maker_bid", "opp_maker_mid"]:
                results.append(eval_opp(sub, f"IDEA374_{tname}_{blab}_{ex}", tname, blab, "ALL", ex, rng))

    # V-374a: split by NBA vs NHL vs NCAAB x taker vs maker_bid_plus_1c across 35-70c and 70-85c
    v374a_results: List[Dict[str, Any]] = []
    for tname in ["M4_ALL_UNION", "M4B_stale_alt_ge3c", "M4A_broken_mono", "M4A_kink_ge3c"]:
        tdf = traps[tname]
        for lo, hi, blab in BANDS:
            sub_b = tdf[tdf["ask"].between(lo, hi)]
            for sp in ["NBA", "NHL", "NCAAB"]:
                # Map CBB -> NCAAB if sport is CBB
                if sp == "NCAAB":
                    sub_s = sub_b[sub_b["sport"].isin(["NCAAB", "CBB"])]
                else:
                    sub_s = sub_b[sub_b["sport"] == sp]
                for ex in ["opp_taker", "opp_maker_bid_plus_1c"]:
                    v374a_results.append(eval_opp(sub_s, f"V374a_{tname}_{sp}_{blab}_{ex}", tname, blab, sp, ex, rng))

    # Apply BH/Holm across primary taker & maker_b1 tests (IDEA-374 primary + V-374a)
    primary_family = [r for r in results if r["exec"] in ("opp_taker", "opp_maker_bid_plus_1c")] + v374a_results
    apply_bh_holm(primary_family, p_key="p_conservative")

    out = {
        "exp": 310,
        "idea": "IDEA-374 + V-374a",
        "generated_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "source": "quote_time_log/log/snap_*.parquet + forward_tracker/results.jsonl (exact Exp 308 M4 pipeline, scalar excluded)",
        "n_qtl_rows": int(len(qtl)),
        "n_qtl_close": int(len(qtl_close)),
        "idea374_results": results,
        "v374a_sport_splits": v374a_results,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))

    print("\n=== EXP 310 SUMMARY (35-70c primary) ===")
    for r in results:
        if r["band"] == "35_70c" and r["exec"] in ("opp_taker", "opp_maker_bid_plus_1c") and r["n"] > 0:
            print(
                f"  {r['trap']:18s} | {r['exec']:21s} | n={r['n']:4d} d={r['n_days']:2d} | "
                f"origROI={r['orig_trap_roi_taker_ceil']:+.4f} | oppROI_cl={r['roi_ceil']:+.4f} "
                f"dCI={r['date_ci95']} gCI={r['game_ci95']} | medSp={r['spread_median']:.3f} (<=6c:{r['pct_spread_le6c']*100:.1f}%) | qBH={r.get('bh_q')}"
            )
    print("\n=== V-374a SPORT SPLITS (M4_ALL_UNION) ===")
    for r in v374a_results:
        if r["trap"] == "M4_ALL_UNION" and r["n"] > 0:
            print(
                f"  {r['sport']:5s} {r['band']:6s} | {r['exec']:21s} | n={r['n']:4d} d={r['n_days']:2d} | "
                f"oppROI_cl={r['roi_ceil']:+.4f} dCI={r['date_ci95']} gCI={r['game_ci95']} | medSp={r['spread_median']:.3f} | qBH={r.get('bh_q')}"
            )


if __name__ == "__main__":
    main()

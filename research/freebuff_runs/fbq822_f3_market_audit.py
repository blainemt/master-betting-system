#!/usr/bin/env python3
"""FBQ-822 v2 supplemental F3 audit against FBQ-529's real 2026 MLB Kalshi quotes.

Research only. Reads bundled FBQ-822 audit inputs (real pre-tip Kalshi K-rung
bid/ask, mapped contracts, 2026 starter box scores, saved walk-forward
predictions with the C10 SELL-chain candidate mean, prior-only 2023-2025 pooled
umpire BUM/SELL/r_oz map). No SQLite, network, trading, or recorder access.

CORRECTED side/outcome construction (2026-12-27):
  * Both YES and NO sides are built as separate tradeable rows; the side is NOT
    chosen from the realized result (no lookahead).
  * Box consistency requires row_yes == (strikeOuts >= k_line), so NO results
    are retained instead of being silently dropped.
  * Exact Kalshi taker fee: ceil(7 * p * (1 - p)) / 100 dollars per contract.
  * Probabilities are NB2 right-tail probabilities of the saved prior-only
    count means (alpha from audit_consts.json, MLE on 2023-2025 starter K);
    exploratory proxy probabilities, not a validated alt-line distribution.
  * score_* gains = score(market) - score(model); positive = model beats the
    real Kalshi midpoint. score_bum_* is the primary market test.
"""
import json
import math
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom

HERE = Path(__file__).resolve().parent
WORK = HERE / "fbq529_work"
INPUT = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE / "fbq822_work" / "audit_inputs")))
OUTPUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "fbq822_f3_market_audit" / "000" / "output")))
AUDIT_ROOT = HERE / "fbq822_f3_market_audit"
SEED = 822026
B = 1000


def resolve_input(name):
    """Find a bundled input at the INPUT root or one level below (agent37 upload quirk)."""
    if not INPUT.exists():
        return None
    direct = INPUT / name
    if direct.exists():
        return direct
    for cand in sorted(INPUT.glob(f"*/{name}")):
        if cand.exists():
            return cand
    return None


def norm_name(value):
    value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    value = value.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", value).strip()


def fee_taker_ceil(ask):
    ask = np.asarray(ask, dtype=float)
    out = np.zeros_like(ask)
    ok = np.isfinite(ask) & (ask > 0) & (ask < 1)
    out[ok] = np.ceil(7.0 * ask[ok] * (1.0 - ask[ok])) / 100.0
    return out


def log_loss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot_paired_mean(frame, column, cluster, rng, B=B):
    grouped = frame.groupby(cluster, sort=False)[column].agg(["sum", "count"])
    sums = grouped["sum"].to_numpy(float)
    counts = grouped["count"].to_numpy(float)
    m = len(sums)
    if m < 2:
        return {"clusters": int(m), "mean": None, "ci95": [None, None], "p_one_sided": None}
    idx = rng.integers(0, m, size=(B, m))
    est = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    point = float(sums.sum() / counts.sum())
    return {
        "clusters": int(m),
        "mean": point,
        "ci95": [float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(est <= 0)) / (B + 1)),
    }


def boot_ratio(frame, num_col, den_col, cluster, rng, B=B):
    grouped = frame.groupby(cluster, sort=False)[[num_col, den_col]].sum()
    nums = grouped[num_col].to_numpy(float)
    dens = grouped[den_col].to_numpy(float)
    m = len(nums)
    if m < 2 or dens.sum() <= 0:
        return {"clusters": int(m), "ratio": None, "ci95": [None, None], "p_one_sided": None}
    idx = rng.integers(0, m, size=(B, m))
    est = nums[idx].sum(axis=1) / np.maximum(dens[idx].sum(axis=1), 1e-9)
    point = float(nums.sum() / max(dens.sum(), 1e-9))
    return {
        "clusters": int(m),
        "ratio": point,
        "ci95": [float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(est <= 0)) / (B + 1)),
    }


def boot_group_success_diff(frame, group_col, hi, lo, cluster, rng, B=B):
    """Cluster bootstrap of P(outcome=1 | hi) - P(outcome=1 | lo). Positive = hi lower bust."""
    d = frame[frame[group_col].isin([hi, lo])].copy()
    if len(d) == 0:
        return {"clusters": 0, "diff": None, "ci95": [None, None], "p_one_sided": None}
    d["_hi"] = (d[group_col] == hi).astype(float)
    d["_lo"] = (d[group_col] == lo).astype(float)
    d["_hi_y"] = d["_hi"] * d["outcome"]
    d["_lo_y"] = d["_lo"] * d["outcome"]
    g = d.groupby(cluster, sort=False)[["_hi", "_lo", "_hi_y", "_lo_y"]].sum()
    m = len(g)
    if m < 2:
        return {"clusters": int(m), "diff": None, "ci95": [None, None], "p_one_sided": None}
    a = g.to_numpy(float)
    idx = rng.integers(0, m, size=(B, m))
    s = a[idx].sum(axis=1)
    diff = s[:, 2] / np.maximum(s[:, 0], 1e-9) - s[:, 3] / np.maximum(s[:, 1], 1e-9)
    point = float(a[:, 2].sum() / max(a[:, 0].sum(), 1e-9) - a[:, 3].sum() / max(a[:, 1].sum(), 1e-9))
    return {
        "clusters": int(m),
        "diff": point,
        "ci95": [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(diff <= 0)) / (B + 1)),
    }


def adjust(pvals, method):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    out = np.empty(n, dtype=float)
    if method == "BH":
        running = 1.0
        for rank in range(n - 1, -1, -1):
            i = order[rank]
            running = min(running, p[i] * n / (rank + 1))
            out[i] = min(running, 1.0)
    else:  # Holm
        running = 0.0
        for rank, i in enumerate(order):
            running = max(running, p[i] * (n - rank))
            out[i] = min(running, 1.0)
    return out


def prior_ump_map():
    """Prior-only 2023-2025 pooled umpire BUM / SELL / r_oz map from the FBQ-822 analyze stage."""
    ppath = resolve_input("prior_ump_f3.parquet")
    cpath = resolve_input("audit_consts.json")
    if ppath is None or cpath is None:
        return None, None
    agg = pd.read_parquet(ppath)
    consts = json.loads(Path(cpath).read_text())
    return agg.set_index("hp_ump_id"), consts


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    AUDIT_ROOT.mkdir(parents=True, exist_ok=True)
    quotes = pd.read_parquet(resolve_input("kalshi_k_quotes.parquet"))
    meta = pd.read_parquet(resolve_input("kalshi_k_meta_mapped.parquet"))
    box = pd.read_parquet(resolve_input("box_starters_2026.parquet"))
    pred_path = resolve_input("fbq822_reddit_bum_umpire_skill_mlb_preds.csv")
    if pred_path is None:
        pred_path = HERE / "fbq822_reddit_bum_umpire_skill_mlb_preds.csv"
    preds = pd.read_csv(pred_path)
    ump_map, consts = prior_ump_map()
    nb_alpha = float((consts or {}).get("nb2_alpha_K", 0.00133))

    meta = meta.merge(
        quotes[["ticker", "quote_ts", "yes_bid_pre", "yes_ask_pre"]],
        on="ticker", how="left", validate="one_to_one",
    )
    meta["game_pk"] = pd.to_numeric(meta["game_pk"], errors="coerce")
    meta["quote_ts"] = pd.to_numeric(meta["quote_ts"], errors="coerce")
    meta["tip_ts"] = pd.to_numeric(meta["tip_ts"], errors="coerce")
    meta["pitcher_name_key"] = meta["title"].astype(str).str.split(":").str[0].map(norm_name)
    meta["result"] = meta["result"].astype(str).str.lower()

    box = box[box["gamesStarted"].eq(1)].copy()
    box["game_pk"] = pd.to_numeric(box["game_pk"], errors="coerce")
    box["pitcher_id"] = pd.to_numeric(box["pitcher_id"], errors="coerce")
    box["pitcher_name_key"] = box["name"].map(norm_name)
    matched = meta.merge(
        box[["game_pk", "pitcher_id", "pitcher_name_key", "strikeOuts"]],
        on=["game_pk", "pitcher_name_key"], how="left", validate="many_to_one",
    )
    matched["k_line"] = pd.to_numeric(matched["ticker"].astype(str).str.rsplit("-", n=1).str[-1], errors="coerce")

    base = matched[
        matched["result"].isin(["yes", "no"])
        & matched["game_pk"].notna()
        & matched["pitcher_id"].notna()
        & matched["strikeOuts"].notna()
        & matched["k_line"].ge(1)
    ].copy()
    base["row_yes"] = (base["result"] == "yes").astype(int)
    base["box_yes"] = (base["strikeOuts"] >= base["k_line"]).astype(int)
    consistency = base[base["row_yes"].eq(base["box_yes"])].copy()
    consistency["game_pk"] = consistency["game_pk"].astype("Int64")
    consistency["pitcher_id"] = consistency["pitcher_id"].astype("Int64")

    pre_tip = consistency[
        consistency["quote_ts"].notna()
        & consistency["tip_ts"].notna()
        & (consistency["quote_ts"] < consistency["tip_ts"])
        & consistency["yes_bid_pre"].between(0, 1, inclusive="neither")
        & consistency["yes_ask_pre"].between(0, 1, inclusive="neither")
    ].copy()
    pre_tip["spread"] = pre_tip["yes_ask_pre"] - pre_tip["yes_bid_pre"]
    pre_tip = pre_tip[pre_tip["spread"].between(0, 0.05, inclusive="both")].copy()

    pred = preds[(preds["fold"] == "F3") & (preds["prop"] == "K_start")].copy()
    pred["gid"] = pd.to_numeric(pred["gid"], errors="coerce").astype("Int64")
    pred["pitcher_id"] = pd.to_numeric(pred["pitcher_id"], errors="coerce").astype("Int64")
    contracts = pre_tip.merge(
        pred[["gid", "pitcher_id", "slate_date", "mu_base", "mu_model", "mu_bum"]],
        left_on=["game_pk", "pitcher_id"], right_on=["gid", "pitcher_id"],
        how="inner", validate="many_to_one",
    ).copy()
    contracts["gid"] = contracts["game_pk"].astype(str)
    contracts["fold"] = "F3"
    r_nb = 1.0 / nb_alpha

    def py_tail(mu):
        mu = np.clip(np.asarray(mu, float), 1e-6, None)
        return nbinom.sf(contracts["k_line"].to_numpy(float) - 1, r_nb, r_nb / (r_nb + mu))

    contracts["py_base"] = py_tail(contracts["mu_base"].to_numpy(float))
    contracts["py_zone"] = py_tail(contracts["mu_model"].to_numpy(float))
    contracts["py_bum"] = py_tail(contracts["mu_bum"].to_numpy(float))

    sides = []
    for side in ("yes", "no"):
        d = contracts.copy()
        if side == "yes":
            d["side"] = "yes"
            d["outcome"] = d["row_yes"]
            d["p_model_base"] = d["py_base"]
            d["p_model_zone_proxy"] = d["py_zone"]
            d["p_model_bum"] = d["py_bum"]
            d["p_market"] = (d["yes_bid_pre"] + d["yes_ask_pre"]) / 2.0
            d["ask"] = d["yes_ask_pre"]
        else:
            d["side"] = "no"
            d["outcome"] = 1 - d["row_yes"]
            d["p_model_base"] = 1.0 - d["py_base"]
            d["p_model_zone_proxy"] = 1.0 - d["py_zone"]
            d["p_model_bum"] = 1.0 - d["py_bum"]
            d["p_market"] = 1.0 - (d["yes_bid_pre"] + d["yes_ask_pre"]) / 2.0
            d["ask"] = 1.0 - d["yes_bid_pre"]
        d["kalshi_mid"] = d["p_market"]
        d["date"] = d["slate_date"]
        sides.append(d)
    side_df = pd.concat(sides, ignore_index=True)
    side_df["gid"] = side_df["gid"].astype(str)
    band = side_df[side_df["ask"].between(0.35, 0.70, inclusive="both")].copy()
    band["fee"] = fee_taker_ceil(band["ask"].to_numpy(float))

    rng = np.random.default_rng(SEED)
    tests = []

    def add_test(test_id, kind, model, metric, frame, column, cluster_kind="mean", extra=None):
        item = {"test_id": test_id, "kind": kind, "model": model, "metric": metric,
                "n": int(len(frame)), "clusters": {}}
        if extra:
            item.update(extra)
        for cluster in ("gid", "slate_date"):
            if cluster_kind == "mean":
                res = boot_paired_mean(frame, column, cluster, rng)
            else:
                res = boot_ratio(frame, col_num, col_den, cluster, rng)
            item["clusters"][cluster] = res
        tests.append(item)
        return item

    # ---- Brier / log-loss gains vs real Kalshi midpoint (side-adjusted) ----
    for label, pcol in (("base", "p_model_base"), ("zone_proxy", "p_model_zone_proxy"),
                        ("bum", "p_model_bum")):
        y = band["outcome"].to_numpy(float)
        pm = band[pcol].to_numpy(float)
        market = band["p_market"].to_numpy(float)
        band[f"gain_{label}_brier"] = (market - y) ** 2 - (pm - y) ** 2
        band[f"gain_{label}_logloss"] = log_loss_vec(market, y) - log_loss_vec(pm, y)
        for metric in ("brier", "logloss"):
            add_test(f"score_{label}_{metric}", "score", label, metric, band,
                     f"gain_{label}_{metric}")

    # ---- Exploratory fee-adjusted taker ROI at the real ask ----
    band["pnl"] = band["outcome"] - (band["ask"] + band["fee"])
    band["stake"] = band["ask"] + band["fee"]
    buy_all = {
        "n": int(len(band)), "stake_usd": float(band["stake"].sum()),
        "pnl_usd": float(band["pnl"].sum()),
        "roi": float(band["pnl"].sum() / max(band["stake"].sum(), 1e-9)),
    }
    roi_results = {}
    for label, pcol in (("base", "p_model_base"), ("zone_proxy", "p_model_zone_proxy"),
                        ("bum", "p_model_bum")):
        sel = band[band[pcol].to_numpy(float) > band["ask"].to_numpy(float) + band["fee"].to_numpy(float)].copy()
        sel["pnl"] = sel["outcome"] - (sel["ask"] + sel["fee"])
        sel["stake"] = sel["ask"] + sel["fee"]
        col_num, col_den = "pnl", "stake"
        frame = sel
        item = add_test(f"roi_{label}_positive_ev", "roi", label, "roi", frame, None,
                        cluster_kind="ratio",
                        extra={"selection": "p_model > ask + fee",
                               "stake_usd": float(frame["stake"].sum()) if len(frame) else 0.0,
                               "pnl_usd": float(frame["pnl"].sum()) if len(frame) else 0.0,
                               "roi": float(frame["pnl"].sum() / frame["stake"].sum()) if len(frame) and frame["stake"].sum() > 0 else None,
                               "hit_rate": float(frame["outcome"].mean()) if len(frame) else None})
        roi_results[label] = {"n": int(len(frame)),
                              "stake_usd": item["stake_usd"], "pnl_usd": item["pnl_usd"],
                              "roi": item["roi"], "hit_rate": item["hit_rate"],
                              "mean_ask": float(frame["ask"].mean()) if len(frame) else None}

    # ---- Tail check: 85%+ priced K legs by prior-only umpire terciles ----
    tail = {"available": False, "reason": "prior-only umpire map inputs unavailable"}
    tail_r_oz = {"available": False, "reason": "prior-only umpire map inputs unavailable"}
    g26_path = resolve_input("games_2026.parquet")
    if ump_map is not None and g26_path is not None:
        g26 = pd.read_parquet(g26_path, columns=["game_pk", "status", "game_type", "hp_ump_id"])
        g26 = g26[g26.status.eq("Final") & g26.game_type.eq("R")].copy()
        g26["game_pk"] = pd.to_numeric(g26["game_pk"], errors="coerce").astype("Int64")
        t85 = side_df[side_df["ask"].between(0.85, 0.99, inclusive="both")].copy()
        t85["game_pk_int"] = pd.to_numeric(t85["game_pk"], errors="coerce").astype("Int64")
        t85 = t85.merge(g26[["game_pk", "hp_ump_id"]], left_on="game_pk_int", right_on="game_pk",
                        how="left", suffixes=("", "_g"))
        t85["prior_ump_bum"] = t85["hp_ump_id"].map(ump_map["bum100_shrunk"])
        t85["prior_ump_tercile"] = t85["hp_ump_id"].map(ump_map["tercile_bum"])
        t85["prior_ump_r_oz"] = t85["hp_ump_id"].map(ump_map["r_oz"])
        t85["prior_ump_tercile_r_oz"] = t85["hp_ump_id"].map(ump_map["tercile_r_oz"])
        t85["bust"] = 1 - t85["outcome"]

        def run_tail(src, group_col, model_label, test_prefix, definition, cuts):
            sub0 = src[src[group_col].notna()].copy()
            out = {"available": len(sub0) > 0, "definition": definition,
                   "ump_tercile_cutpoints": cuts,
                   "n": int(len(sub0)), "games": int(sub0["gid"].nunique()) if len(sub0) else 0,
                   "ET_dates": int(sub0["slate_date"].nunique()) if len(sub0) else 0,
                   "overall_bust_rate": float(sub0["bust"].mean()) if len(sub0) else None,
                   "tests": {}, "extreme_total_legs":
                       "not testable: no MLB total/total-alt market lines or outcomes in local permitted data"}
            if not len(sub0):
                out["reason"] = "no rows with mapped prior tercile"
                return out
            for name, sub in (("all", sub0), ("yes", sub0[sub0.side.eq("yes")]),
                              ("no", sub0[sub0.side.eq("no")])):
                if len(sub) == 0:
                    out["tests"][name] = {"n": 0}
                    continue
                item = {"test_id": f"{test_prefix}_{name}_high_minus_low_success", "kind": "tail",
                        "model": model_label, "metric": "success_diff", "n": int(len(sub)),
                        "clusters": {}}
                for cluster in ("gid", "slate_date"):
                    item["clusters"][cluster] = boot_group_success_diff(
                        sub, group_col, "high", "low", cluster, rng)
                tests.append(item)
                comp = sub.groupby(group_col, observed=True).agg(
                    n=("outcome", "size"), bust_rate=("bust", "mean"), mean_ask=("ask", "mean"),
                    mean_mid=("p_market", "mean")).reset_index()
                comp = comp.rename(columns={group_col: "tercile"})
                out["tests"][name] = {
                    "n": int(len(sub)), "games": int(sub["gid"].nunique()),
                    "ET_dates": int(sub["slate_date"].nunique()),
                    "terciles": comp.to_dict("records"),
                    "high_minus_low_success": item["clusters"],
                }
            return out

        cuts_bum = {"bum_cut1": float(consts["tercile_cuts_bum"][0]),
                    "bum_cut2": float(consts["tercile_cuts_bum"][1])} if consts else {}
        cuts_r = {"r_oz_cut1": float(consts["tercile_cuts_r_oz"][0]),
                  "r_oz_cut2": float(consts["tercile_cuts_r_oz"][1])} if consts else {}
        tail = run_tail(t85, "prior_ump_tercile", "prior_ump_bum", "tail_bum",
                        "side rows with real ask in [0.85, 0.99]; prior-only 2023-2025 pooled "
                        "BUM Raw (shrunk) terciles", cuts_bum)
        tail_r_oz = run_tail(t85, "prior_ump_tercile_r_oz", "prior_ump_r_oz", "tail_r_oz",
                             "side rows with real ask in [0.85, 0.99]; prior-only 2023-2025 "
                             "r_oz terciles (continuity with FBQ-529 analogue)", cuts_r)
        tail["continuity_r_oz"] = tail_r_oz
        tail_snapshot = t85.copy()
    else:
        tail_snapshot = None

    # ---- Multiplicity across all tests using each cluster family ----
    for cluster in ("gid", "slate_date"):
        pvals = np.array([t["clusters"][cluster].get("p_one_sided") for t in tests], dtype=float)
        ok = np.isfinite(pvals)
        for method in ("q_bh", "p_holm"):
            q = np.full(len(tests), np.nan)
            if ok.any():
                q[ok] = adjust(pvals[ok], "BH" if method == "q_bh" else "Holm")
            for t, val in zip(tests, q):
                t["clusters"][cluster][method] = float(val) if np.isfinite(val) else None

    # ---- Calibration table by ask decile ----
    band["ask_bin"] = pd.cut(band["ask"], [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70],
                             include_lowest=True)
    calib = band.groupby("ask_bin", observed=True).agg(
        n=("outcome", "size"), hit_rate=("outcome", "mean"),
        mean_ask=("ask", "mean"), mean_market_mid=("p_market", "mean"),
        mean_p_model_base=("p_model_base", "mean"),
        mean_p_model_zone_proxy=("p_model_zone_proxy", "mean"),
        mean_p_model_bum=("p_model_bum", "mean"),
        mean_brier_base=("gain_base_brier", "mean"),
        mean_brier_zone_proxy=("gain_zone_proxy_brier", "mean"),
        mean_brier_bum=("gain_bum_brier", "mean"),
    ).reset_index()
    calib_records = []
    for r in calib.to_dict("records"):
        r["ask_bin"] = str(r["ask_bin"])
        calib_records.append(r)

    out_pred = band.copy()
    if tail_snapshot is not None:
        out_pred = out_pred.merge(
            tail_snapshot[["ticker", "side", "prior_ump_r_oz", "prior_ump_tercile_r_oz",
                           "prior_ump_bum", "prior_ump_tercile"]].drop_duplicates(["ticker", "side"]),
            on=["ticker", "side"], how="left",
        )
    else:
        out_pred["prior_ump_r_oz"] = np.nan
        out_pred["prior_ump_tercile_r_oz"] = np.nan
        out_pred["prior_ump_bum"] = np.nan
        out_pred["prior_ump_tercile"] = np.nan
    out_pred["in_score_band"] = True
    out_cols = ["fold", "date", "slate_date", "gid", "ticker", "side", "k_line", "pitcher_id",
                "p_model_base", "p_model_zone_proxy", "p_model_bum", "p_market", "kalshi_mid",
                "ask", "fee", "outcome", "prior_ump_r_oz", "prior_ump_tercile_r_oz",
                "prior_ump_bum", "prior_ump_tercile"]
    out_pred[out_cols].to_csv(OUTPUT / "fbq822_f3_market_predictions.csv", index=False, float_format="%.7g")

    by_id = {t["test_id"]: t for t in tests}
    bum_lose = False
    for tid in ("score_bum_brier", "score_bum_logloss"):
        t = by_id.get(tid)
        if t:
            ci = t["clusters"]["slate_date"].get("ci95")
            if ci and ci[1] is not None and ci[1] < 0:
                bum_lose = True
    verdict = "BUM_CANDIDATE_LOSES_TO_KALSHI_MIDPOINT" if bum_lose else "INCONCLUSIVE"

    audit = {
        "study": "FBQ-822 v2 supplemental F3 real-Kalshi market audit (NB2, C10 SELL-chain candidate)",
        "verdict": verdict,
        "interpretation": ("Prior-only count proxies (base / zone-proxy / C10 SELL-chain BUM) vs real "
                           "Kalshi mid/ask on both YES and NO sides. score_* gains = score(market) - "
                           "score(model), positive = model better. Cannot substitute for the F1/F2 "
                           "real-vig B1 dual-baseline gate or EDGE/DEPLOYABLE FIX gates."),
        "inputs": {
            "mapped_contracts": int(len(meta)),
            "settled_yes_no": int(meta["result"].isin(["yes", "no"]).sum()),
            "matched_box_starters": int(len(base)),
            "box_consistent_result": int(len(consistency)),
            "pre_tip_spread_le_5c": int(len(pre_tip)),
            "matched_starter_and_prediction": int(len(contracts)),
            "side_rows_all": int(len(side_df)),
            "nb2_alpha_K": nb_alpha,
            "prior_ump_map_available": bool(ump_map is not None),
        },
        "test_panel": {
            "n": int(len(band)),
            "contracts": int(band["ticker"].nunique()),
            "yes_rows": int(band.side.eq("yes").sum()),
            "no_rows": int(band.side.eq("no").sum()),
            "games": int(band["gid"].nunique()),
            "ET_dates": int(band["slate_date"].nunique()),
            "date_min": str(band["slate_date"].min()),
            "date_max": str(band["slate_date"].max()),
            "spread_max": 0.05,
            "ask_band": [0.35, 0.70],
            "DNP_excluded": True,
            "quote_timing": "pre-tip only",
            "outcome_mean": float(band["outcome"].mean()),
            "market_baseline": "real Kalshi bid/ask midpoint by side",
        },
        "tests": tests,
        "roi_exploratory": {
            "fee": "ceil(7 * p * (1-p)) / 100 dollars per contract",
            "stake_definition": "ask + fee per 1-contract side bet",
            "buy_all_band": buy_all,
            "model_positive_ev_selected": roi_results,
        },
        "calibration_by_ask": calib_records,
        "tail_check": tail,
        "multiplicity": {
            "n_tests": len(tests),
            "adjustments": ["BH", "Holm"],
            "bootstrap_replicates": B,
            "clusters": ["gid", "slate_date"],
        },
        "limitations": [
            "F1/F2 real-vig consensus_main prices are absent; this is F3-only supplemental evidence.",
            "NB2 tails of saved prior-only count means are exploratory proxy probabilities, not a validated alt-line distribution.",
            "2026 takes may include pitches later overturned by ABS challenge (no local challenge records).",
            "No maker-ROI claim is made; no maker fill simulation is possible on 0 MLB shadow rows.",
        ],
    }
    (OUTPUT / "fbq822_f3_market_audit.json").write_text(json.dumps(audit, indent=2) + "\n")

    def fmt_test(t):
        return {
            "test_id": t["test_id"], "model": t["model"], "metric": t["metric"], "n": t["n"],
            "value": t["clusters"]["slate_date"].get("mean", t["clusters"]["slate_date"].get("ratio", t["clusters"]["slate_date"].get("diff"))),
            "date_ci": t["clusters"]["slate_date"].get("ci95"),
            "gid_ci": t["clusters"]["gid"].get("ci95"),
            "date_q_bh": t["clusters"]["slate_date"].get("q_bh"),
            "date_p_holm": t["clusters"]["slate_date"].get("p_holm"),
            "gid_q_bh": t["clusters"]["gid"].get("q_bh"),
            "gid_p_holm": t["clusters"]["gid"].get("p_holm"),
        }

    summary = {
        "verdict": audit["verdict"],
        "test_panel": audit["test_panel"],
        "tests": [fmt_test(t) for t in tests if t["kind"] != "tail"],
        "tail_tests": [fmt_test(t) for t in tests if t["kind"] == "tail"],
        "roi_exploratory": audit["roi_exploratory"],
        "tail_check": tail,
        "multiplicity": audit["multiplicity"],
    }
    for dest in (AUDIT_ROOT, OUTPUT):
        (dest / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # ---- Markdown supplement ----
    L = ["# FBQ-822 v2 supplemental F3 real-Kalshi K-rung audit (NB2, C10 SELL-chain)\n",
         f"**Verdict: {verdict}.** {'BUM candidate significantly loses to the real Kalshi midpoint (date-cluster CI below zero).' if bum_lose else 'BUM candidate does not decisively lose to the real Kalshi midpoint; F1/F2 real-vig B1 dual-baseline remains absent.'}\n",
         f"Panel: {len(band):,} tradeable sides (YES={int(band.side.eq('yes').sum()):,}, NO={int(band.side.eq('no').sum()):,}) "
         f"from {int(band.ticker.nunique()):,} contracts, {int(band.gid.nunique()):,} games, {int(band.slate_date.nunique())} ET dates "
         f"({band['slate_date'].min()} to {band['slate_date'].max()}); real pre-tip bid/ask spread <=5c, ask 35-70c, DNP excluded, "
         f"box-consistent results. Side is not chosen from the outcome. NB2 alpha_K={nb_alpha:.6g}.\n",
         "## Probability scores vs real Kalshi midpoint (gain = score(market) - score(model))\n",
         "| model | metric | n | mean gain | date cluster CI | gid cluster CI | q (BH, date) | p (Holm, date) |",
         "|---|---|---|---|---|---|---|---|"]
    for t in tests:
        if t["kind"] == "score":
            f = fmt_test(t)
            ci = f["date_ci"] or [None, None]
            cgi = f["gid_ci"] or [None, None]
            L.append(f"| {t['model']} | {t['metric']} | {t['n']} | {f['value']:.6f} | "
                     f"[{ci[0]:.6f}, {ci[1]:.6f}] | "
                     f"[{cgi[0]:.6f}, {cgi[1]:.6f}] | {f['date_q_bh']:.3f} | {f['date_p_holm']:.3f} |")
    L.append("\n## Exploratory fee-adjusted taker ROI (real ask, exact ceil fee)\n")
    L.append(f"- Buy every side in the 35-70c band: n={buy_all['n']:,}, stake=${buy_all['stake_usd']:,.2f}, "
             f"P/L=${buy_all['pnl_usd']:,.2f}, ROI={100*buy_all['roi']:.2f}%.")
    for label in ("base", "zone_proxy", "bum"):
        r = roi_results[label]
        if r["n"]:
            L.append(f"- {label} rule (`p_model > ask + fee`): n={r['n']:,}, hit={100*r['hit_rate']:.2f}%, "
                     f"mean ask={100*r['mean_ask']:.2f}c, stake=${r['stake_usd']:,.2f}, P/L=${r['pnl_usd']:,.2f}, "
                     f"ROI={100*r['roi']:.2f}%.")
        else:
            L.append(f"- {label} rule selected 0 rows.")
    L.append("\n## Tail check: 85%+ priced K legs by prior-only umpire terciles\n")
    for name, blk in (("BUM Raw (primary)", tail), ("r_oz (continuity)", tail.get("continuity_r_oz") or {})):
        if blk.get("available"):
            L.append(f"### {name}\n")
            L.append(f"- Definition: {blk['definition']}; n={blk['n']:,}, games={blk['games']:,}, "
                     f"ET dates={blk['ET_dates']}, overall bust rate={100*blk['overall_bust_rate']:.2f}%.")
            for side_name, det in blk["tests"].items():
                if det.get("n"):
                    td = det["terciles"]
                    s = ", ".join(f"{x.get('tercile', x.get('prior_ump_tercile'))}: n={x['n']}, "
                                  f"bust={100*x['bust_rate']:.2f}%, ask={100*x['mean_ask']:.2f}c" for x in td)
                    h = det["high_minus_low_success"]["slate_date"]
                    L.append(f"- {side_name}: {s}; high-low success diff={h['diff']:+.4f} "
                             f"(95% CI [{h['ci95'][0]:+.4f}, {h['ci95'][1]:+.4f}], p={h['p_one_sided']:.3f}).")
            L.append(f"- Extreme total legs: {blk.get('extreme_total_legs')}.")
        else:
            L.append(f"- {name} unavailable: {blk.get('reason')}")
    L.append("\n## Limitations\n")
    for s in audit["limitations"]:
        L.append(f"- {s}")
    md_text = "\n".join(L) + "\n"
    (AUDIT_ROOT / "FBQ822_F3_market_audit.md").write_text(md_text)
    (OUTPUT / "FBQ822_F3_market_audit.md").write_text(md_text)
    print(json.dumps({"verdict": audit["verdict"], "panel": audit["test_panel"],
                      "tests": [fmt_test(t) for t in tests],
                      "roi": audit["roi_exploratory"]}, indent=2, default=str))


if __name__ == "__main__":
    main()

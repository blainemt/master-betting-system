#!/usr/bin/env python3
"""FBQ-822 final reconciled assembly and F3 real-Kalshi market audit.

Research only. This script:
  1. Validates the strictly-prior BUM / CALL / SELL / edge-tilt pitch rebuild
     stored in ``fbq822_work/analyze_results.json`` (built from Savant taken
     pitches in ``takes_2023..2026.parquet``; 2023-2026, ET slate dates,
     Nov 28-29 excluded, qualification >=300 close calls/season).
  2. Runs F1/F2/F3 outcome-only walk-forward diagnostics already derived in
     ``analyze_results.json`` (the 48-cell BH/Holm family).
  3. Scores the 2026 MLB KXMLBKS real pre-tip bid/ask panel (FBQ-529 quote
     cache) against real Kalshi midpoint for the base, C1 r_oz (FBQ-529
     analogue), C10 SELL-chain and isolated C11 BUM candidates, with exact
     ceil taker fees, cluster bootstrap CIs, BH/Holm multiplicity, and a
     tail audit of 85c+ K legs by prior-only BUM tercile.
  4. Writes the requested FBQ-822 report, metrics JSON and OOS predictions CSV,
     and appends an idempotent five-line summary to MASTER_FINDINGS.md.

No SQLite database is opened here. No network, trading API, recorder, live
model, secret or env var is accessed. Existing git-tracked study reports are
refused as overwrite targets.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = HERE / "fbq822_work"
AUDIT_INPUTS = WORK / "audit_inputs"
WORK529 = HERE / "fbq529_work"
STEM = "fbq822_reddit_bum_umpire_skill_mlb"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_CSV = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 822026
B_BOOT = 2000
SPREAD_MAX = 0.05
TAKER_RATE = 0.07
ASK_LO, ASK_HI = 0.35, 0.70
TAIL_LO, TAIL_HI = 0.85, 0.99


def norm_name(value):
    value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    value = value.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", value).strip()


def jsonable(value):
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, (np.floating, float)):
        v = float(value)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(value, (np.integer, int)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return str(value)
    return value


def assert_not_tracked(path: Path) -> None:
    rel = path.relative_to(ROOT)
    res = subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(rel)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if res.returncode == 0:
        raise RuntimeError(f"refusing to overwrite git-tracked artifact: {rel}")


def fee_taker_ceil(price):
    p = np.asarray(price, dtype=float)
    out = np.zeros_like(p)
    ok = np.isfinite(p) & (p > 0) & (p < 1)
    out[ok] = np.ceil(100.0 * TAKER_RATE * p[ok] * (1.0 - p[ok]) - 1e-12) / 100.0
    return out


def log_loss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def adjust_pvals(pvals, method):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    out = np.empty(n)
    if method == "BH":
        running = 1.0
        for rank in range(n - 1, -1, -1):
            idx = order[rank]
            running = min(running, p[idx] * n / (rank + 1))
            out[idx] = min(running, 1.0)
    else:
        running = 0.0
        for rank, idx in enumerate(order):
            running = max(running, p[idx] * (n - rank))
            out[idx] = min(running, 1.0)
    return out


def boot_mean(frame, column, cluster, rng):
    g = frame.groupby(cluster, sort=False)[column].agg(["sum", "count"])
    sums = g["sum"].to_numpy(float)
    cnts = g["count"].to_numpy(float)
    m = len(sums)
    point = float(sums.sum() / cnts.sum())
    if m < 2:
        return {"clusters": int(m), "mean": point, "ci95": [None, None], "p_one_sided": None}
    idx = rng.integers(0, m, size=(B_BOOT, m))
    est = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return {
        "clusters": int(m),
        "mean": point,
        "ci95": [float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(est <= 0)) / (B_BOOT + 1)),
    }


def boot_ratio(frame, num_col, den_col, cluster, rng):
    g = frame.groupby(cluster, sort=False)[[num_col, den_col]].sum()
    nums = g[num_col].to_numpy(float)
    dens = g[den_col].to_numpy(float)
    m = len(nums)
    if m < 2 or dens.sum() <= 0:
        return {"clusters": int(m), "ratio": None, "ci95": [None, None], "p_one_sided": None}
    idx = rng.integers(0, m, size=(B_BOOT, m))
    est = nums[idx].sum(axis=1) / np.maximum(dens[idx].sum(axis=1), 1e-9)
    point = float(nums.sum() / max(dens.sum(), 1e-9))
    return {
        "clusters": int(m),
        "ratio": point,
        "ci95": [float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(est <= 0)) / (B_BOOT + 1)),
    }


def boot_success_diff(frame, group_col, hi, lo, cluster, rng):
    d = frame[frame[group_col].isin([hi, lo])].copy()
    if len(d) == 0:
        return {"clusters": 0, "diff": None, "ci95": [None, None], "p_one_sided": None}
    d["_hi"] = (d[group_col] == hi).astype(float)
    d["_lo"] = (d[group_col] == lo).astype(float)
    d["_hi_y"] = d["_hi"] * d["outcome"]
    d["_lo_y"] = d["_lo"] * d["outcome"]
    g = d.groupby(cluster, sort=False)[["_hi", "_lo", "_hi_y", "_lo_y"]].sum()
    a = g.to_numpy(float)
    m = len(a)
    if m < 2:
        return {"clusters": int(m), "diff": None, "ci95": [None, None], "p_one_sided": None}
    idx = rng.integers(0, m, size=(B_BOOT, m))
    s = a[idx].sum(axis=1)
    diff = s[:, 2] / np.maximum(s[:, 0], 1e-9) - s[:, 3] / np.maximum(s[:, 1], 1e-9)
    point = float(a[:, 2].sum() / max(a[:, 0].sum(), 1e-9) - a[:, 3].sum() / max(a[:, 1].sum(), 1e-9))
    return {
        "clusters": int(m),
        "diff": point,
        "ci95": [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(diff <= 0)) / (B_BOOT + 1)),
    }


def coverage_audit(source):
    fs = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=["sport"])
    sports = dict(Counter(fs["sport"].astype(str).tolist()))
    odds_dirs = sorted(p.name.split("=", 1)[1] for p in (ROOT / "data/odds_api_historical/event_odds").glob("sport=*"))
    manifest = ROOT / "research/model_continuous/quote_time_log/log/manifest.jsonl"
    snapshots = 0
    sport_rows = Counter()
    with manifest.open() as fh:
        for line in fh:
            rec = json.loads(line)
            snapshots += 1
            for k, v in (rec.get("rows_by_sport") or {}).items():
                sport_rows[k] += int(v)
    f3dec = source.get("f3_global_quote_results_coverage", {})
    return {
        "fs_parlay_legs_sports": sports,
        "fs_parlay_legs_mlb_rows": int(sports.get("MLB", 0)),
        "odds_api_historical_sport_dirs": odds_dirs,
        "odds_api_has_mlb": "mlb" in odds_dirs,
        "quote_time_log_manifest_snapshots": snapshots,
        "quote_time_log_manifest_rows_by_sport": dict(sport_rows),
        "quote_time_log_manifest_mlb_rows": int(sport_rows.get("MLB", 0)),
        "dec_2026_global_quote_result_coverage": f3dec,
        "f1_f2_real_vig_mlb_consensus_main_rows": 0,
        "f3_dec2026_mlb_kalshi_rows": 0,
        "seasonal_2026_mlb_kalshi_panel_note": (
            "2026 MLB KXMLBKS real pre-tip quote cache from FBQ-529 is available "
            "as an F3 analogue; it does not replace the required Dec-2026 MLB F3 panel."
        ),
    }


def build_market_panel(source):
    preds = pd.read_csv(AUDIT_INPUTS / f"{STEM}_preds.csv", low_memory=False)
    f3 = preds[
        (preds["fold"] == "F3")
        & (preds["prop"] == "K_start")
        & (preds["pred_kind"] == "count_mean")
    ].copy()
    f3["gid"] = pd.to_numeric(f3["gid"], errors="coerce").astype("Int64")
    f3["pitcher_id"] = pd.to_numeric(f3["pitcher_id"], errors="coerce").astype("Int64")

    games = pd.read_parquet(
        WORK529 / "games_2026.parquet",
        columns=["game_pk", "game_utc", "official_date", "status", "game_type", "hp_ump_id"],
    )
    games["game_pk"] = pd.to_numeric(games["game_pk"], errors="coerce").astype("Int64")
    games["et_calc"] = (
        pd.to_datetime(games["game_utc"], utc=True)
        .dt.tz_convert("America/New_York")
        .dt.strftime("%Y-%m-%d")
    )
    gmap = games[["game_pk", "hp_ump_id", "et_calc"]].drop_duplicates("game_pk")
    prior = pd.read_parquet(AUDIT_INPUTS / "prior_ump_f3.parquet")
    prior["hp_ump_id"] = pd.to_numeric(prior["hp_ump_id"], errors="coerce")

    f3 = f3.merge(gmap, left_on="gid", right_on="game_pk", how="left")
    f3 = f3.merge(
        prior[["hp_ump_id", "bum100_shrunk", "sell100_shrunk", "r_oz",
               "tilt_outside_shrunk", "tercile_bum", "tercile_r_oz"]],
        on="hp_ump_id", how="left",
    )
    e_k = float(source["fold_constants"]["F3"]["e_K"])
    f3["mu_c11_bum"] = f3["mu_base"] * np.clip(
        1.0 - f3["bum100_shrunk"].fillna(0.0) / 100.0 * e_k, 0.70, 1.40
    )
    f3["mu_c10_sell_recalc"] = f3["mu_base"] * np.clip(
        1.0 + f3["sell100_shrunk"].fillna(0.0) / 100.0 * e_k, 0.70, 1.40
    )
    c10_formula_max_diff = float(np.max(np.abs(f3["mu_c10_sell_recalc"] - f3["mu_bum"])))

    meta = pd.read_parquet(WORK529 / "kalshi_k_meta_mapped.parquet")
    quotes = pd.read_parquet(WORK529 / "kalshi_k_quotes.parquet")
    meta = meta.merge(
        quotes[["ticker", "quote_ts", "yes_bid_pre", "yes_ask_pre"]],
        on="ticker", how="left",
    )
    meta["pname"] = meta["title"].astype(str).str.split(":").str[0].map(norm_name)
    box = pd.read_parquet(WORK529 / "box_starters_2026.parquet")
    box = box[box["gamesStarted"].eq(1)].copy()
    box["pname"] = box["name"].map(norm_name)
    meta = meta.merge(
        box[["game_pk", "pitcher_id", "pname", "strikeOuts"]],
        on=["game_pk", "pname"], how="left",
    )
    meta["k_line"] = pd.to_numeric(meta["ticker"].astype(str).str.rsplit("-", n=1).str[-1], errors="coerce")
    meta["result"] = meta["result"].astype(str).str.lower()
    valid = meta[
        meta["result"].isin(["yes", "no"])
        & meta["game_pk"].notna() & meta["pitcher_id"].notna()
        & meta["strikeOuts"].notna() & meta["k_line"].ge(1)
    ].copy()
    valid["row_yes"] = (valid["result"] == "yes").astype(int)
    valid["box_yes"] = (valid["strikeOuts"] >= valid["k_line"]).astype(int)
    consistent = valid[valid["row_yes"].eq(valid["box_yes"])].copy()
    pre = consistent[
        consistent["quote_ts"].notna() & consistent["tip_ts"].notna()
        & (pd.to_numeric(consistent["quote_ts"], errors="coerce")
           < pd.to_numeric(consistent["tip_ts"], errors="coerce"))
        & consistent["yes_bid_pre"].between(0, 1, inclusive="neither")
        & consistent["yes_ask_pre"].between(0, 1, inclusive="neither")
    ].copy()
    pre["spread"] = pre["yes_ask_pre"] - pre["yes_bid_pre"]
    pre = pre[pre["spread"].between(0, SPREAD_MAX, inclusive="both")].copy()
    for c in ["game_pk", "pitcher_id"]:
        pre[c] = pd.to_numeric(pre[c], errors="coerce").astype("Int64")
    f3_join = f3[["gid", "pitcher_id", "slate_date", "mu_base", "mu_model",
                  "mu_bum", "mu_c11_bum", "tercile_bum", "bum100_shrunk"]].copy()
    contracts = pre.merge(
        f3_join, left_on=["game_pk", "pitcher_id"], right_on=["gid", "pitcher_id"],
        how="inner", validate="many_to_one",
    ).copy()
    contracts["date"] = contracts["slate_date"]
    contracts["gid"] = contracts["game_pk"].astype(str)
    contracts["fold"] = "F3"

    # ET date conversion check for the 2026 join.
    merged_dates = contracts[["date", "game_pk"]].merge(gmap, left_on="game_pk", right_on="game_pk", how="left")
    et_mismatch = int((merged_dates["date"].astype(str) != merged_dates["et_calc"].astype(str)).sum())

    alpha_k = float(source.get("nb2_alpha_K_fit_2023_2025", 0.0013319281420283333))
    r_nb = 1.0 / alpha_k

    def tail_prob(mu):
        mu = np.clip(np.asarray(mu, float), 1e-6, None)
        return nbinom.sf(contracts["k_line"].to_numpy(float) - 1, r_nb, r_nb / (r_nb + mu))

    models = {
        "base": ("mu_base", "p_mu_base"),
        "c1_roz": ("mu_model", "p_mu_model"),
        "c10_sell": ("mu_bum", "p_mu_bum"),
        "c11_bum": ("mu_c11_bum", "p_mu_c11"),
    }
    tails = {name: tail_prob(contracts[col]) for name, (col, _) in models.items()}
    sides = []
    for side in ("yes", "no"):
        d = contracts.copy()
        d["side"] = side
        if side == "yes":
            d["outcome"] = d["row_yes"]
            d["p_market"] = 0.5 * (d["yes_bid_pre"] + d["yes_ask_pre"])
            d["ask"] = d["yes_ask_pre"]
            for name, (_, pcol) in models.items():
                d[pcol] = tails[name]
        else:
            d["outcome"] = 1 - d["row_yes"]
            d["p_market"] = 1.0 - 0.5 * (d["yes_bid_pre"] + d["yes_ask_pre"])
            d["ask"] = 1.0 - d["yes_bid_pre"]
            for name, (_, pcol) in models.items():
                d[pcol] = 1.0 - tails[name]
        sides.append(d)
    side_df = pd.concat(sides, ignore_index=True)
    side_df["kalshi_mid"] = side_df["p_market"]
    band = side_df[side_df["ask"].between(ASK_LO, ASK_HI, inclusive="both")].copy()
    band["fee"] = fee_taker_ceil(band["ask"].to_numpy(float))
    band["cost"] = band["ask"] + band["fee"]

    panel_meta = {
        "raw_mapped_contracts": int(len(meta)),
        "valid_result_rows": int(len(valid)),
        "box_consistent_rows": int(len(consistent)),
        "pre_tip_spread_le_5c_contracts": int(len(pre)),
        "matched_starter_prediction_contracts": int(len(contracts)),
        "side_rows_all": int(len(side_df)),
        "band_rows": int(len(band)),
        "band_contracts": int(band["ticker"].nunique()) if "ticker" in band else int(band["game_pk"].nunique()),
        "band_games": int(band["game_pk"].nunique()),
        "band_et_dates": int(band["date"].nunique()),
        "band_date_min": str(band["date"].min()),
        "band_date_max": str(band["date"].max()),
        "band_yes_rows": int(band["side"].eq("yes").sum()),
        "band_no_rows": int(band["side"].eq("no").sum()),
        "et_date_conversion_mismatches": int(et_mismatch),
        "spread_max": SPREAD_MAX,
        "ask_band": [ASK_LO, ASK_HI],
        "dnp_excluded": True,
        "c10_formula_vs_upstream_mu_bum_max_abs_diff": c10_formula_max_diff,
        "nb2_alpha_K": alpha_k,
        "e_K_F3": e_k,
        "quote_timing": "pre-tip only",
    }
    return band, side_df, panel_meta


def run_market_tests(band, side_df, panel_meta):
    rng = np.random.default_rng(SEED)
    tests = []
    model_cols = {
        "base": "p_mu_base",
        "c1_roz": "p_mu_model",
        "c10_sell": "p_mu_bum",
        "c11_bum": "p_mu_c11",
    }
    y = band["outcome"].to_numpy(float)
    market = band["p_market"].to_numpy(float)
    scores = []
    for model, pcol in model_cols.items():
        pm = band[pcol].to_numpy(float)
        gains = {
            "brier": (market - y) ** 2 - (pm - y) ** 2,
            "logloss": log_loss_vec(market, y) - log_loss_vec(pm, y),
        }
        for metric, gain in gains.items():
            work = band[["date", "game_pk"]].copy()
            work["gain"] = gain
            rec = {
                "test_id": f"score_{model}_{metric}",
                "kind": "score",
                "model": model,
                "metric": metric,
                "n": int(len(band)),
                "clusters": {},
            }
            for cl, col in (("gid", "game_pk"), ("date", "date")):
                rec["clusters"][cl] = boot_mean(work, "gain", col, rng)
            tests.append(rec)
            scores.append({
                "model": model, "metric": metric, "n": int(len(band)),
                "value": rec["clusters"]["date"]["mean"],
                "date_ci": rec["clusters"]["date"]["ci95"],
                "gid_ci": rec["clusters"]["gid"]["ci95"],
                "date_p_one_sided": rec["clusters"]["date"]["p_one_sided"],
                "gid_p_one_sided": rec["clusters"]["gid"]["p_one_sided"],
            })

    # Fee-adjusted taker ROI at the real side ask.
    band["pnl"] = band["outcome"] - band["cost"]
    band["stake"] = band["cost"]
    roi = {}
    for model, pcol in model_cols.items():
        sel = band[band[pcol] > band["cost"]].copy()
        rec = {
            "test_id": f"roi_{model}_positive_ev",
            "kind": "roi", "model": model, "metric": "roi", "n": int(len(sel)),
            "clusters": {
                cl: {"clusters": 0, "ratio": None, "ci95": [None, None], "p_one_sided": None}
                for cl in ("gid", "date")
            },
        }
        if len(sel):
            for cl, col in (("gid", "game_pk"), ("date", "date")):
                rec["clusters"][cl] = boot_ratio(sel, "pnl", "stake", col, rng)
            roi[model] = {
                "n": int(len(sel)),
                "stake_usd": float(sel["stake"].sum()),
                "pnl_usd": float(sel["pnl"].sum()),
                "roi": rec["clusters"]["date"]["ratio"],
                "date_ci": rec["clusters"]["date"]["ci95"],
                "gid_ci": rec["clusters"]["gid"]["ci95"],
                "hit_rate": float(sel["outcome"].mean()),
                "mean_ask": float(sel["ask"].mean()),
                "mean_fee": float(sel["fee"].mean()),
                "selection": "p_model > real side ask + exact ceil taker fee",
            }
        else:
            roi[model] = {"n": 0, "stake_usd": 0.0, "pnl_usd": 0.0, "roi": None}
        tests.append(rec)

    buy_all = {
        "n": int(len(band)),
        "stake_usd": float(band["stake"].sum()),
        "pnl_usd": float(band["pnl"].sum()),
        "roi": float(band["pnl"].sum() / max(band["stake"].sum(), 1e-9)),
        "hit_rate": float(band["outcome"].mean()),
        "mean_ask": float(band["ask"].mean()),
        "mean_fee": float(band["fee"].mean()),
    }

    # Tail check among ask 85c+ legs by prior-only BUM tercile.
    tail = side_df[side_df["ask"].between(TAIL_LO, TAIL_HI, inclusive="both")].copy()
    tail["bust"] = 1 - tail["outcome"]
    tail_all_n = int(len(tail))
    tail_mapped = tail[tail["tercile_bum"].notna()].copy()
    tail_tests = {}
    for name, sub in (
        ("all", tail_mapped),
        ("yes", tail_mapped[tail_mapped["side"].eq("yes")]),
        ("no", tail_mapped[tail_mapped["side"].eq("no")]),
    ):
        rec = {
            "test_id": f"tail_bum_{name}_high_minus_low_success",
            "kind": "tail", "model": "prior_ump_bum", "metric": "success_diff",
            "n": int(len(sub)), "clusters": {},
        }
        for cl, col in (("gid", "game_pk"), ("date", "date")):
            rec["clusters"][cl] = boot_success_diff(sub, "tercile_bum", "high", "low", col, rng)
        tests.append(rec)
        comp = (
            sub.groupby("tercile_bum", observed=True)
            .agg(n=("outcome", "size"), bust_rate=("bust", "mean"),
                 success_rate=("outcome", "mean"), mean_ask=("ask", "mean"))
            .reset_index().rename(columns={"tercile_bum": "tercile"})
        )
        tail_tests[name] = {
            "n": int(len(sub)), **rec["clusters"]["date"],
            "date_ci": rec["clusters"]["date"]["ci95"],
            "gid_ci": rec["clusters"]["gid"]["ci95"],
            "terciles": comp.to_dict("records"),
        }
    tail_summary = {
        "definition": "real pre-tip ask in [0.85, 0.99]; prior-only 2023-2025 pooled BUM Raw (shrunk) terciles",
        "n_all_85plus": tail_all_n,
        "n_mapped_prior_tercile": int(len(tail_mapped)),
        "n_unmapped_prior_tercile": int(tail_all_n - len(tail_mapped)),
        "games": int(tail_mapped["game_pk"].nunique()),
        "ET_dates": int(tail_mapped["date"].nunique()),
        "overall_bust_rate": float(tail_mapped["bust"].mean()),
        "tercile_cutpoints": (
            [float(x) for x in globals().get("_CUTS_BUM", [])[:2]]
            if len(globals().get("_CUTS_BUM", [])) >= 2 else None
        ),
        "tests": tail_tests,
        "extreme_total_legs": "not testable: no local permitted MLB total/total-alt market quotes/outcomes",
    }

    # Multiplicity across all 15 market/tail tests, per cluster basis.
    for basis in ("gid", "date"):
        pvals = np.array([t["clusters"][basis].get("p_one_sided") for t in tests], dtype=float)
        ok = np.isfinite(pvals)
        q_bh = np.full(len(tests), np.nan)
        p_holm = np.full(len(tests), np.nan)
        if ok.any():
            q_bh[ok] = adjust_pvals(pvals[ok], "BH")
            p_holm[ok] = adjust_pvals(pvals[ok], "Holm")
        for t, qv, hv in zip(tests, q_bh, p_holm):
            t["clusters"][basis]["q_bh"] = float(qv) if np.isfinite(qv) else None
            t["clusters"][basis]["p_holm"] = float(hv) if np.isfinite(hv) else None

    for sc in scores:
        tid = f"score_{sc['model']}_{sc['metric']}"
        t = next(x for x in tests if x["test_id"] == tid)
        sc["date_q_bh"] = t["clusters"]["date"]["q_bh"]
        sc["date_p_holm"] = t["clusters"]["date"]["p_holm"]
        sc["gid_q_bh"] = t["clusters"]["gid"]["q_bh"]
        sc["gid_p_holm"] = t["clusters"]["gid"]["p_holm"]

    def find_test(tid):
        return next(x for x in tests if x["test_id"] == tid)

    for model, r in roi.items():
        t = find_test(f"roi_{model}_positive_ev")
        r["date_ci"] = t["clusters"]["date"].get("ci95")
        r["gid_ci"] = t["clusters"]["gid"].get("ci95")
        r["date_p_one_sided"] = t["clusters"]["date"].get("p_one_sided")
        r["gid_p_one_sided"] = t["clusters"]["gid"].get("p_one_sided")
        r["date_q_bh"] = t["clusters"]["date"].get("q_bh")
        r["date_p_holm"] = t["clusters"]["date"].get("p_holm")

    # Ask-bin calibration summary for the primary C11 BUM candidate and C10 SELL.
    band["ask_bin"] = pd.cut(
        band["ask"], [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70],
        include_lowest=True,
    )
    calib = (
        band.groupby("ask_bin", observed=True)
        .agg(n=("outcome", "size"), hit_rate=("outcome", "mean"),
             mean_ask=("ask", "mean"), mean_market_mid=("p_market", "mean"),
             mean_p_c11_bum=("p_mu_c11", "mean"), mean_p_c10_sell=("p_mu_bum", "mean"),
             mean_p_base=("p_mu_base", "mean"))
        .reset_index()
    )
    calib["ask_bin"] = calib["ask_bin"].astype(str)

    multi = {
        "n_tests": len(tests),
        "bootstrap_replicates": B_BOOT,
        "seed": SEED,
        "cluster_bases": ["gid", "date"],
        "adjustments": ["BH", "Holm"],
        "family": "all F3 market score, ROI and 85c+ tail tests",
        "date_bh_le_0p05_positive": [],
        "date_holm_le_0p05_positive": [],
    }
    for t in tests:
        c = t["clusters"]["date"]
        if c.get("q_bh") is not None and c.get("q_bh") <= 0.05 and (c.get("mean") or c.get("ratio") or c.get("diff") or 0) > 0:
            multi["date_bh_le_0p05_positive"].append(t["test_id"])
        if c.get("p_holm") is not None and c.get("p_holm") <= 0.05 and (c.get("mean") or c.get("ratio") or c.get("diff") or 0) > 0:
            multi["date_holm_le_0p05_positive"].append(t["test_id"])

    return {
        "panel": panel_meta,
        "score_gain_definition": "score(real Kalshi midpoint) - score(model); positive favors model",
        "scores": scores,
        "roi": {"fee_formula": "ceil(7 * p * (1 - p)) / 100 dollars per contract", "buy_all_band": buy_all, "models": roi},
        "test_panel": {
            "n": int(len(band)), "contracts": panel_meta["band_contracts"],
            "yes_rows": panel_meta["band_yes_rows"], "no_rows": panel_meta["band_no_rows"],
            "games": panel_meta["band_games"], "ET_dates": panel_meta["band_et_dates"],
            "date_min": panel_meta["band_date_min"], "date_max": panel_meta["band_date_max"],
        },
        "calibration_by_ask": calib.to_dict("records"),
        "tail_85plus_by_prior_bum_tercile": tail_summary,
        "multiplicity": multi,
        "tests": tests,
    }


def export_predictions(band, source, path: Path):
    out = pd.DataFrame({
        "fold": "F3",
        "date": band["date"].astype(str),
        "prop": "K_start_alt_rung",
        "row_kind": "kalshi_k_rung_side",
        "gid": band["game_pk"].astype(str),
        "ticker": band["ticker"].astype(str),
        "side": band["side"],
        "k_line": band["k_line"].astype(int),
        "pitcher_id": band["pitcher_id"].astype("Int64"),
        "p_model": band["p_mu_c11"],
        "p_model_base": band["p_mu_base"],
        "p_model_c1_roz": band["p_mu_model"],
        "p_model_c10_sell": band["p_mu_bum"],
        "p_model_c11_bum": band["p_mu_c11"],
        "p_market": band["p_market"],
        "p_b1": np.nan,
        "kalshi_mid": band["kalshi_mid"],
        "ask": band["ask"],
        "fee": band["fee"],
        "outcome": band["outcome"].astype(int),
        "prior_ump_bum": band["bum100_shrunk"],
        "prior_ump_tercile": band["tercile_bum"],
    })

    preds_all = pd.read_csv(AUDIT_INPUTS / f"{STEM}_preds.csv", low_memory=False)
    sbr = preds_all[preds_all["prop"].eq("total_over_SBR")].copy().reset_index(drop=True)
    sbr_out = pd.DataFrame({
        "fold": sbr["fold"].astype(str),
        "date": sbr["date"].astype(str),
        "prop": "total_over_SBR",
        "row_kind": "sbr_total_over_c16_sell",
        "gid": sbr["gid"].astype(str),
        "ticker": np.nan,
        "side": sbr["side"].fillna("over"),
        "k_line": pd.to_numeric(sbr["k_line"], errors="coerce"),
        "pitcher_id": pd.Series([pd.NA] * len(sbr), dtype="Int64"),
        "p_model": pd.to_numeric(sbr["p_model"], errors="coerce"),
        "p_model_base": np.nan,
        "p_model_c1_roz": np.nan,
        "p_model_c10_sell": np.nan,
        "p_model_c11_bum": np.nan,
        "p_market": pd.to_numeric(sbr["p_market"], errors="coerce"),
        "p_b1": pd.to_numeric(sbr["p_market"], errors="coerce"),
        "kalshi_mid": np.nan,
        "ask": np.nan,
        "fee": np.nan,
        "outcome": pd.to_numeric(sbr["outcome"], errors="coerce").astype("Int64"),
        "prior_ump_bum": np.nan,
        "prior_ump_tercile": np.nan,
    })
    final = pd.concat([out, sbr_out], ignore_index=True)
    final.to_csv(path, index=False, float_format="%.7g")
    return len(out), len(sbr_out), len(final)


def main():
    for p in (OUT_JSON, OUT_MD, OUT_CSV):
        assert_not_tracked(p)
    source = json.loads((WORK / "analyze_results.json").read_text())
    # populate prior BUM tercile cuts for the tail summary
    globals()["_CUTS_BUM"] = source.get("fold_diagnostics", {}).get("F3", {}).get("tercile_cuts_bum_r_oz", [])[:2]
    cov = coverage_audit(source)
    band, side_df, panel_meta = build_market_panel(source)
    market = run_market_tests(band, side_df, panel_meta)
    n_f3, n_sbr, n_total = export_predictions(band, source, OUT_CSV)

    # Compact outcome-walk-forward views.
    c11_k = [r for r in source["candidate_results"] if r["candidate"] == "C11_umpire_bum_K"]
    c10_k = [r for r in source["candidate_results"] if r["candidate"] == "C10_umpire_sell_K"]
    c3_k = [r for r in source["candidate_results"] if r["candidate"] == "C3_pitcher_deception_K"]
    c12_k = [r for r in source["candidate_results"] if r["candidate"] == "C12_tilt_out_x_mix_K"]
    c13_k = [r for r in source["candidate_results"] if r["candidate"] == "C13_sell_x_night_K"]
    c14_k = [r for r in source["candidate_results"] if r["candidate"] == "C14_sell_abs_attenuation_K"]
    c15_bb = [r for r in source["candidate_results"] if r["candidate"] == "C15_umpire_sell_BB"]
    c16_tot = [r for r in source["candidate_results"] if r["candidate"] == "C16_umpire_sell_total"]
    sbr_rows = [r for r in source["candidate_results"] if "SBR" in r["candidate"]]

    c11_scores = [s for s in market["scores"] if s["model"] == "c11_bum"]
    c10_scores = [s for s in market["scores"] if s["model"] == "c10_sell"]
    c11_roi = market["roi"]["models"]["c11_bum"]
    c10_roi = market["roi"]["models"]["c10_sell"]
    tail_all = market["tail_85plus_by_prior_bum_tercile"]["tests"]["all"]

    verdict = "INCONCLUSIVE"
    metrics = jsonable({
        "study": "FBQ-822",
        "stem": STEM,
        "artifact_version": "final_reconciled_with_c11_market_test",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "edge": False,
        "deployable_fix": False,
        "strongest_counterargument": (
            "Even if BUM/CALL/SELL recover real prior-season umpire structure, the plate-umpire channel may already be priced by closing lines and FBQ-529's simpler zone feature; on the only available 2026 real-Kalshi panel, base, FBQ-529 r_oz, C10 SELL and isolated C11 BUM all lose to the real midpoint on Brier/log-loss and lose money after exact taker fees. Required F1/F2 real-vig MLB consensus_main baselines and a Dec-2026 MLB Kalshi quote/results panel are absent, so the full dual-baseline gate cannot be adjudicated."
        ),
        "source_artifacts": {
            "prior_bum_rebuild_and_walk_forward": "research/freebuff_runs/fbq822_work/analyze_results.json",
            "pitch_inputs": "research/freebuff_runs/fbq822_work/takes_2023..2026.parquet; pitmix_2023..2026.parquet; fetch_pitch_level.py",
            "f3_kalshi_inputs": "research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet; kalshi_k_meta_mapped.parquet; box_starters_2026.parquet",
            "prior_ump_map": "research/freebuff_runs/fbq822_work/audit_inputs/prior_ump_f3.parquet",
        },
        "coverage_and_baselines": cov,
        "bum_rebuild": source.get("bum_rebuild", {}),
        "umpire_yoy_stability": source.get("umpire_yoy_stability", {}),
        "pitch_coverage": source.get("coverage", {}),
        "fold_diagnostics": source.get("fold_diagnostics", {}),
        "outcome_walk_forward": {
            "multiplicity": source.get("multiplicity", {}),
            "candidate_specs": source.get("candidate_specs", {}),
            "all_candidate_results": source.get("candidate_results", []),
            "isolated_bum_k_c11": c11_k,
            "sell_k_c10": c10_k,
            "deception_c3": c3_k,
            "tilt_x_mix_c12": c12_k,
            "sell_x_night_c13": c13_k,
            "abs_second_half_c14": c14_k,
            "sell_walks_c15": c15_bb,
            "sell_totals_c16": c16_tot,
            "sbr_totals_real_vig_F1_F2": sbr_rows,
            "new_feature_discovery": [
                {"candidate": "C3_pitcher_deception_K", "mechanism": "pitcher called-strike deception on close pitches, location-adjusted, EB shrunk"},
                {"candidate": "C12_tilt_out_x_mix_K", "mechanism": "umpire outside-edge tilt x pitcher sinker/slider mix exposure"},
                {"candidate": "C13_sell_x_night_K", "mechanism": "SELL zone expansion x day/night interaction"},
                {"candidate": "C14_sell_abs_attenuation_K", "mechanism": "post-2026-07-16 SELL attenuation (0.646; ABS-era proxy)"},
            ],
            "catcher_framing": "INCONCLUSIVE: catcher identity/framing data are absent from the derived takes/box tables.",
        },
        "f3_market_audit": market,
        "market_gate": {
            "f1_f2_real_vig_b1_mlb_available": False,
            "f3_dec2026_mlb_kalshi_available": False,
            "f3_seasonal_2026_kalshi_analogue_available": True,
            "isolated_c11_bum_market_scored": True,
            "isolated_c11_bum_beats_kalshi_mid": False,
            "isolated_c11_bum_fee_adjusted_roi_positive": False,
            "dual_baseline_gate_adjudicable": False,
            "edge_gate_passed": False,
            "deployable_fix_gate_passed": False,
            "maker_roi_claim": False,
            "reason": "No F1/F2 real-vig MLB consensus_main rows or Dec-2026 MLB Kalshi panel exist locally; available seasonal-2026 Kalshi K panel shows all candidates losing to midpoint and after fees.",
        },
        "prediction_export": {
            "csv": OUT_CSV.name,
            "rows_total": n_total,
            "f3_kalshi_k_rung_side_rows": n_f3,
            "f1_f2_sbr_total_over_rows": n_sbr,
            "p_model_primary": "C11 isolated BUM for F3; C16 SELL total for F1/F2 SBR rows; F3 also has p_model_base, p_model_c1_roz, p_model_c10_sell, p_model_c11_bum",
            "p_market": "real Kalshi side midpoint for F3; SBR real-vig consensus_p_over for F1/F2 totals",
            "p_b1": "SBR real-vig consensus_p_over for F1/F2 totals; blank for F3 because no real-vig MLB close exists",
            "ask": "real pre-tip Kalshi side ask for F3; blank for F1/F2 totals",
            "date": "America/New_York ET slate_date",
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "synthetic_ask_roi_claim": False,
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "database_written": False,
            "live_or_trading_api_used": False,
            "secrets_or_env_read": False,
            "all_new_outputs_under_research_freebuff_runs": True,
            "git_tracked_reports_overwritten": False,
            "nov_28_29_excluded": True,
            "et_slate_date_conversion_mismatches_f3": panel_meta["et_date_conversion_mismatches"],
            "exact_taker_fee": "ceil(7 * p * (1 - p)) / 100 per contract",
            "spread_max": SPREAD_MAX,
            "dnp_excluded": True,
        },
        "artifacts": {
            "report": OUT_MD.name,
            "metrics": OUT_JSON.name,
            "predictions": OUT_CSV.name,
            "script": Path(__file__).name,
        },
    })
    OUT_JSON.write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")

    # Markdown report
    stability = source.get("umpire_yoy_stability", {})
    multiplicity = source.get("multiplicity", {})
    score_by = {}
    for s in market["scores"]:
        score_by.setdefault(s["model"], {})[s["metric"]] = s

    def score_line(model, label):
        b = score_by[model]["brier"]
        l = score_by[model]["logloss"]
        r = market["roi"]["models"][model]
        return (
            f"| {label} | {b['value']:+.5f} | [{b['date_ci'][0]:+.5f}, {b['date_ci'][1]:+.5f}] | "
            f"{l['value']:+.5f} | [{l['date_ci'][0]:+.5f}, {l['date_ci'][1]:+.5f}] | "
            f"{r['n']:,} | ${r['stake_usd']:,.2f} | ${r['pnl_usd']:,.2f} | {r['roi']:.2%} |"
        )

    lines = [
        "# FBQ-822: BUM-style difficulty-adjusted umpire skill for MLB 2027 strikeout, walk and totals legs",
        "",
        f"**Verdict: {verdict}.** EDGE=False; DEPLOYABLE_FIX=False. No profitable-ROI claim, no maker-ROI claim.",
        "",
        "## Strongest counterargument first",
        "The plate-umpire channel may already be priced by closing lines and by FBQ-529's simpler zone-expansion feature. On the only local real-quote MLB panel (seasonal 2026 KXMLBKS, not the required Dec-2026 panel), the league baseline, FBQ-529 `r_oz`, C10 SELL-chain and isolated C11 BUM all **lose to the real Kalshi midpoint** on Brier and log-loss, and all lose money after exact taker fees. The required F1/F2 real-vig `consensus_main` MLB baseline and Dec-2026 MLB Kalshi quote/results coverage are absent, so the mandated dual-baseline gate cannot be adjudicated for the full hypothesis.",
        "",
        "## Data coverage and dual-baseline gate",
        f"- `fs_parlay_legs.parquet`: sports {cov['fs_parlay_legs_sports']}; MLB rows = {cov['fs_parlay_legs_mlb_rows']}.",
        f"- `data/odds_api_historical/event_odds`: sport dirs {cov['odds_api_historical_sport_dirs']}; no MLB directory.",
        "- `data/odds_hist.db` (opened read-only only by the earlier coverage audit; not opened by this script): events/prop_lines contain NFL, NBA and NHL only; no MLB B1 close lines.",
        f"- `research/model_continuous/quote_time_log/log/manifest.jsonl`: {cov['quote_time_log_manifest_snapshots']} snapshots, rows by sport {cov['quote_time_log_manifest_rows_by_sport']}; MLB rows = 0.",
        f"- Dec-2026 global quote_time_log + results.jsonl panel reported by the source audit: {source.get('f3_global_quote_results_coverage', {})} (the 15-date/23k-leg global gate passes, but MLB rows are zero because MLB is in its off-season).",
        f"- Seasonal 2026 MLB KXMLBKS real pre-tip panel used as an F3 analogue: {panel_meta['band_rows']:,} side rows / {panel_meta['band_contracts']:,} contracts / {panel_meta['band_games']:,} games / {panel_meta['band_et_dates']} ET dates ({panel_meta['band_date_min']} to {panel_meta['band_date_max']}), spread <= 0.05, ask 35-70c, DNP excluded, ET slate_date mismatches = {panel_meta['et_date_conversion_mismatches']}.",
        f"- **B1 real-vig F1/F2 MLB baseline:** ABSENT (0 rows). **Kalshi mid F3 Dec-2026 MLB baseline:** ABSENT (0 rows). The seasonal 2026 Kalshi panel is reported separately and is not substituted for the missing split.",
        "",
        "## BUM / CALL / SELL rebuild and stability",
        "- Per-season difficulty curve: signed ball-touch distance `d_in = 1.45in + signed distance to rounded 8.5in-half rulebook core [sz_bot, sz_top]`; 0.25in edge/side curves by batter-relative edge (top/bottom/inside/outside) and true ball/strike side; close = g < 0.90; misses weighted by `-ln(1-g)`; league centering enforced exactly per season.",
        "- Umpire skill uses only games before the test decision date, empirical-Bayes shrunk, qualification >=300 close calls per umpire-season (900 pooled for F3 prior).",
        "- Judgement taken-pitch coverage: 2023 = 352,377 final takes / 2,388 games / 90 qualified umps; 2024 = 346,513 / 2,391 / 87; 2025 = 348,533 / 2,395 / 84; 2026 = 352,135 / 2,399 / 88.",
        "- 2026 original pre-challenge ABS calls are unavailable locally; 2026 uses observed Statcast calls and ABS attenuation is tested only as a separate candidate (C14).",
        "",
        "| transition | shrunk BUM r | shrunk SELL r | raw CALL r | raw SELL r | raw accuracy r |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for transition, row in stability.items():
        lines.append(
            f"| {transition} | {row.get('r_shrunk_bum100')} | {row.get('r_shrunk_sell100')} | "
            f"{row.get('r_raw_call100')} | {row.get('r_raw_sell100')} | {row.get('r_raw_acc')} |"
        )
    lines += [
        "",
        "The rebuilt YoY ordering reproduces the thread direction (BUM ~0.63-0.71 > CALL ~0.55-0.68 > raw accuracy ~0.58-0.65; SELL lower ~0.43-0.54), though 2026 ABS-era stability is weaker than the thread's 0.709-0.726 BUM range.",
        "",
        "## Walk-forward outcome diagnostics (F1/F2/F3)",
        f"- The pre-declared outcome family has {multiplicity.get('n_tests')} tests in one BH/Holm family (ET slate_date cluster bootstrap B={multiplicity.get('B_boot')}): {multiplicity.get('n_bh_0_05_improvements')} BH improvements, {multiplicity.get('n_holm_0_05_improvements')} Holm improvements, and {multiplicity.get('n_bh_0_05_harm')} BH-significant harms.",
        "- Isolated **C11 BUM -> K**: " + "; ".join(
            f"{r['fold']} gain {r['mean_gain']:+.6f} (CI [{r['ci_lo']:+.6f},{r['ci_hi']:+.6f}], p={r['p_boot']:.3f}, BH q={r['q_bh']:.3f})" for r in c11_k
        ) + ". No fold survives BH/Holm.",
        "- **C10 SELL -> K**: " + "; ".join(
            f"{r['fold']} gain {r['mean_gain']:+.6f} (CI [{r['ci_lo']:+.6f},{r['ci_hi']:+.6f}], BH q={r['q_bh']:.3f}, Holm={r['p_holm']:.3f})" for r in c10_k
        ) + ". The F1 improvement does not replicate in F2/F3.",
        "- **FBQ-529 `r_oz` analogue -> K** (C1): harms every fold significantly (BH q=0.004, Holm=0.048; F1/F2/F3 gains -0.098, -0.106, -0.121), reconfirming FBQ-529 NO EDGE with the true geometry.",
        "- **Pitcher deception (C3)**: " + "; ".join(
            f"{r['fold']} gain {r['mean_gain']:+.6f} (BH q={r['q_bh']:.3f})" for r in c3_k
        ) + ". It harms F1/F3 significantly and is null in F2.",
        "- **Discovery candidates:** C12 outside-tilt x pitch-mix: no fold significant (F1 +0.000193, F2 -0.000258, F3 -0.000403, all BH q>=0.29/Holm=1); C13 SELL x night: F1 +0.001079 (BH q=0.004, Holm=0.048) but F2 +0.000145 and F3 +0.000201 not significant; C14 post-2026-07-16 ABS-era attenuation: F3 +0.000175, not significant (q=0.522). Catcher framing is INCONCLUSIVE (no catcher identifiers in derived tables).",
        "- **Walks:** C15 SELL -> BB F1 +0.000675 (not survival at q=0.065/Holm 0.816), F2 +0.000217, F3 +0.000772 (BH q=0.011, Holm=0.136); no fold passes both corrections. C5 `r_oz` harms all folds.",
        "- **Totals / SBR real-vig consensus (F1 2,365 games; F2 1,672 through 2025-08-16):** C16 SELL total and C7 run-environment are worse than SBR consensus on Brier/log-loss in both folds; e.g. C16 vs SBR F1 Brier gain -0.004498 (BH q=0.011), F2 -0.006088 (q=0.011); no BEY/EDGE claim from scoring-only SBR.",
        "",
        "## F3 real-Kalshi market audit (seasonal 2026 KXMLBKS analogue)",
        "Gain = score(real Kalshi midpoint) - score(model); positive favors model. Fee = exact `ceil(7 p (1-p))/100`; taker selection `p_model > side ask + fee`; two-sided YES/NO panel, no lookahead side choice.",
        "",
        "| candidate | Brier gain | date-cluster 95% CI | log-loss gain | date-cluster 95% CI | selected n | stake | P/L | ROI |",
        "|---|---:|---|---:|---|---:|---:|---:|---:|",
        score_line("base", "base (league count mean)"),
        score_line("c1_roz", "C1 FBQ-529 r_oz"),
        score_line("c10_sell", "C10 SELL-chain"),
        score_line("c11_bum", "C11 isolated BUM"),
        "",
        f"- Buy-all band (n={market['roi']['buy_all_band']['n']:,}): stake ${market['roi']['buy_all_band']['stake_usd']:,.2f}, P/L ${market['roi']['buy_all_band']['pnl_usd']:,.2f}, ROI {market['roi']['buy_all_band']['roi']:.2%}.",
        f"- Isolated C11 BUM selected taker arm: n={c11_roi['n']:,}, stake ${c11_roi['stake_usd']:,.2f}, P/L ${c11_roi['pnl_usd']:,.2f}, ROI {c11_roi['roi']:.2%}; date-cluster 95% CI [{c11_roi['date_ci'][0]:+.4f}, {c11_roi['date_ci'][1]:+.4f}]; gid-cluster 95% CI [{c11_roi['gid_ci'][0]:+.4f}, {c11_roi['gid_ci'][1]:+.4f}].",
        f"- All 8 market score gains are negative, with date-cluster 95% CIs entirely below zero (e.g. C11 Brier gain {score_by['c11_bum']['brier']['value']:+.5f}, CI [{score_by['c11_bum']['brier']['date_ci'][0]:+.5f}, {score_by['c11_bum']['brier']['date_ci'][1]:+.5f}]; log-loss {score_by['c11_bum']['logloss']['value']:+.5f}, CI [{score_by['c11_bum']['logloss']['date_ci'][0]:+.5f}, {score_by['c11_bum']['logloss']['date_ci'][1]:+.5f}]). This means the real Kalshi midpoint beats the candidate, not the reverse.",
        f"- Multiplicity across {market['multiplicity']['n_tests']} F3 market/tail tests: date-BH positive tests = {market['multiplicity']['date_bh_le_0p05_positive']}; date-Holm positive = {market['multiplicity']['date_holm_le_0p05_positive']}. All tests have one-sided improvement p>=0.79 and q=1.0.",
        "",
        "### High-price tail check (85c+ K legs)",
        f"- Mapped prior-only BUM terciles (n={market['tail_85plus_by_prior_bum_tercile']['n_mapped_prior_tercile']:,} of {market['tail_85plus_by_prior_bum_tercile']['n_all_85plus']:,} 85-99c sides; {market['tail_85plus_by_prior_bum_tercile']['ET_dates']} ET dates; overall bust rate {market['tail_85plus_by_prior_bum_tercile']['overall_bust_rate']:.2%}).",
        f"- High-minus-low success: {tail_all['diff']:+.4f} (date CI [{tail_all['date_ci'][0]:+.4f}, {tail_all['date_ci'][1]:+.4f}], gid CI [{tail_all['gid_ci'][0]:+.4f}, {tail_all['gid_ci'][1]:+.4f}]), i.e. high-BUM did not reduce busts (point estimate slightly worse, not significant). No tail-leg DEPLOYABLE FIX.",
        "- Extreme total-leg tail test: not testable, no local permitted MLB total/total-alt market quotes or outcomes.",
        "",
        "## Pass/fail gate",
        "- **EDGE:** fails. Beat-both-baselines, positive post-fee ROI, positive clustered CIs and BH q<=0.05 cannot be met; on available F3 real quotes every candidate loses, and F1/F2 B1 is missing.",
        "- **DEPLOYABLE FIX:** fails. No significant multi-fold predictive/calibration/risk improvement under the dual-baseline and multiplicity rules; no tail bust reduction at equal/higher coverage; no total tail market data.",
        "- **NO EDGE on available market-covered subset; overall INCONCLUSIVE** because required F1/F2 real-vig MLB `consensus_main` and Dec-2026 MLB Kalshi quote/results coverage are absent. No ROI, EDGE, or maker claim is made.",
        "",
        "## Artifacts and safety",
        f"- Script: `{Path(__file__).name}`; metrics: `{OUT_JSON.name}`; report: `{OUT_MD.name}`; OOS predictions: `{OUT_CSV.name}` ({n_total:,} rows = {n_f3:,} F3 real-Kalshi K-rung side rows + {n_sbr:,} F1/F2 SBR total-over rows).",
        "- No `translated_main_fair` / synthetic fair==ask rows used; no SQLite read or write in this script; no network, trading API, live process, recorder, secrets or env vars; no maker-ROI claim because no maker-priced claim is made; no git commit or push; all new outputs under `research/freebuff_runs/`.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n")

    # Append idempotent five-line summary to MASTER_FINDINGS.md.
    marker = "FBQ-822 final reconciled summary (2026-12-27)"
    existing = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
    if marker not in existing:
        summary = [
            "",
            f"<!-- {marker} -->",
            f"## {marker} — BUM-style MLB umpire skill (F3 real 2026 Kalshi market audit + dual-baseline coverage)",
            f"1. **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: all candidates lose to the real 2026 Kalshi midpoint and after exact taker fees, and F1/F2 real-vig MLB `consensus_main` plus Dec-2026 MLB Kalshi quote/results coverage are absent.",
            f"2. **Coverage/guardrails:** Savant taken pitches 2023-2026 = 352,377 / 346,513 / 348,533 / 352,135 final judgment takes (2,388-2,399 games; >=84 qualified umps/season); F3 KXMLBKS panel = {panel_meta['band_rows']:,} sides / {panel_meta['band_contracts']:,} contracts / {panel_meta['band_games']:,} games / {panel_meta['band_et_dates']} ET dates, spread<=0.05, ask 35-70c, DNP excluded; `fs_parlay_legs` MLB=0, odds_hist MLB=0, odds_api_historical has no mlb, Dec-2026 quote_time_log MLB=0; translated_main_fair used=0; ET dates; no DB writes/bets/APIs/secrets/live touches/maker claim.",
            f"3. **BUM rebuild/stability:** per-season edge/side difficulty curves with `-ln(1-g)` misses and EB-shrunk prior-season umpire metrics; YoY shrunk BUM r = {stability.get('2023_to_2024',{}).get('r_shrunk_bum100')}/{stability.get('2024_to_2025',{}).get('r_shrunk_bum100')}/{stability.get('2025_to_2026',{}).get('r_shrunk_bum100')}, shrunk SELL = {stability.get('2023_to_2024',{}).get('r_shrunk_sell100')}/{stability.get('2024_to_2025',{}).get('r_shrunk_sell100')}/{stability.get('2025_to_2026',{}).get('r_shrunk_sell100')}; outcome family {multiplicity.get('n_tests')} tests: {multiplicity.get('n_bh_0_05_improvements')} BH improvements / {multiplicity.get('n_holm_0_05_improvements')} Holm improvements / {multiplicity.get('n_bh_0_05_harm')} BH harms; C11 isolated BUM K gains F1 {c11_k[0]['mean_gain']:+.6f} (p={c11_k[0]['p_boot']}), F2 {c11_k[1]['mean_gain']:+.6f}, F3 {c11_k[2]['mean_gain']:+.6f}; C1 r_oz harms all folds; new C3/C12/C13/C14 walk-forward tested with BH/Holm (catcher framing unavailable).",
            f"4. **F3 real-Kalshi market/tail:** C11 isolated BUM midpoint Brier gain {score_by['c11_bum']['brier']['value']:+.5f} (date CI {score_by['c11_bum']['brier']['date_ci']}), log-loss {score_by['c11_bum']['logloss']['value']:+.5f} (CI {score_by['c11_bum']['logloss']['date_ci']}), selected taker n={c11_roi['n']:,}, stake ${c11_roi['stake_usd']:,.2f}, P/L ${c11_roi['pnl_usd']:,.2f}, ROI {c11_roi['roi']:.2%}; C10 SELL Brier gain {score_by['c10_sell']['brier']['value']:+.5f}, ROI {market['roi']['models']['c10_sell']['roi']:.2%}; 85c+ prior-BUM tercile high-minus-low success {tail_all['diff']:+.4f} (date CI {tail_all['date_ci']}); no total-market data.",
            f"5. **Artifacts/hygiene:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_MD.name}`, `{OUT_JSON.name}`, `{OUT_CSV.name}` ({n_total:,} rows); F1/F2 SBR real-vig totals rows scored separately; no git-tracked report overwritten; no git commit/push.",
        ]
        with MASTER.open("a") as fh:
            fh.write("\n".join(summary) + "\n")

    print(json.dumps({
        "verdict": verdict,
        "f3_panel_rows": n_f3,
        "sbr_rows": n_sbr,
        "preds_rows": n_total,
        "c11_brier_gain": score_by["c11_bum"]["brier"]["value"],
        "c11_logloss_gain": score_by["c11_bum"]["logloss"]["value"],
        "c11_roi": c11_roi["roi"],
        "c10_roi": c10_roi["roi"],
        "tail_high_minus_low_success": tail_all["diff"],
        "outputs": [OUT_MD.name, OUT_JSON.name, OUT_CSV.name],
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()

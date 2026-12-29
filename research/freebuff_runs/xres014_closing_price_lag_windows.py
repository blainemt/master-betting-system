#!/usr/bin/env python3
"""XRES-014: closing-price lag windows vs a generic model (research only, read-only inputs).

Inputs (read-only):
  research/freebuff_runs/fs_parlay_legs.parquet          historical legs; f_p_model = provided model (NCAAB only)
  research/freebuff_runs/fs_parlay_forward_legs.parquet  Dec 2026 real Kalshi asks (price_source=kalshi_ask)
Outputs (research/freebuff_runs/ only):
  xres014_closing_price_lag_windows.json / _preds.csv / _eval/ (per-variant eval JSON)
  xres014_work/ (temporary per-variant prediction CSVs, deleted at the end)

Folds (strict walk-forward, zero gid overlap, no test-season tuning):
  Historical NCAAB: train 2024-25 -> test 2025-26. (2023-24 has no f_p_model rows, so the
  2023-24 -> 2024-25 fold cannot be built from this input; reported as unavailable.)
  Rule selection uses TRAIN ONLY. The test season is evaluated once with the chosen rule.
  Dec 1-16 2026 real Kalshi asks: zero-refit forward sanity check of the train-selected rule.
Rows dated 2026-11-28 / 2026-11-29 are excluded from every slice.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "XRES-014"
PY = sys.executable
WORK = os.path.join(HERE, "xres014_work")
EVAL_DIR = os.path.join(HERE, "xres014_eval")
PREDS_HEAD = os.path.join(HERE, "xres014_closing_price_lag_windows_preds.csv")
OUT_JSON = os.path.join(HERE, "xres014_closing_price_lag_windows.json")
SEED = 20261221
B_BOOT = 1000
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
THRS = [0.0, 0.02, 0.05]
WINDOWS = ["all", "early_lt5_games", "late_ge5_games", "thin_lt10_games", "full_ge10_games"]


def fee(a):
    """Kalshi taker fee per $1 contract: ceil(7*a*(1-a)) cents -> dollars."""
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def load_hist():
    cols = ["season", "date", "gid", "side", "ask", "fair", "f_p_model", "hit", "f_early", "f_min_games", "price_source", "sport"]
    L = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=cols)
    L = L[(L.sport == "NCAAB") & L.f_p_model.notna() & L.ask.notna() & L.hit.notna()].copy()
    L = L[~L.date.isin(EXCLUDE_DATES)]
    L["gid"] = L.gid.astype(str)
    L["outcome"] = L.hit.astype(int)
    L["p_market"] = L.ask.astype(float)
    L["p_model"] = L.f_p_model.astype(float)
    L["p_fair_book"] = L.fair.astype(float)
    L["early"] = (L.f_early.astype(float) > 0.5)
    L["min_games"] = L.f_min_games.astype(float)
    return L


def window_mask(df, w):
    if w == "all":
        return np.ones(len(df), bool)
    if w == "early_lt5_games":
        return df.early.values
    if w == "late_ge5_games":
        return ~df.early.values
    if w == "thin_lt10_games":
        return (df.min_games < 10).values
    if w == "full_ge10_games":
        return (df.min_games >= 10).values
    raise ValueError(w)


def rule_rows(df, w, thr):
    """Buy the model side at ask when p_model - ask > thr, inside window w."""
    m = window_mask(df, w) & ((df.p_model - df.p_market) > thr).values
    return df[m]


def roi_post(d):
    a = d.p_market.values
    y = d.outcome.values
    f = fee(a)
    cap = a + f
    pnl = y - a - f
    return float(pnl.sum() / cap.sum()) if len(d) else float("nan")


def cluster_boot_roi(d, key, B=B_BOOT, rng=None):
    """Cluster bootstrap 95% CI of post-fee ROI, resampling clusters (gid or date) with replacement."""
    rng = rng or np.random.default_rng(SEED)
    a = d.p_market.values
    y = d.outcome.values
    f = fee(a)
    pnl = y - a - f
    cap = a + f
    codes, uniq = pd.factorize(d[key].astype(str))
    k = len(uniq)
    sp = np.bincount(codes, weights=pnl, minlength=k)
    sc = np.bincount(codes, weights=cap, minlength=k)
    draws = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, size=k)
        draws[b] = sp[idx].sum() / sc[idx].sum() if sc[idx].sum() > 0 else np.nan
    draws = draws[np.isfinite(draws)]
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def cluster_boot_brier_diff(d, key, B=B_BOOT, rng=None):
    """Paired cluster bootstrap of Brier(price) - Brier(model); positive = model better."""
    rng = rng or np.random.default_rng(SEED + 1)
    bm = (d.p_model.values - d.outcome.values) ** 2
    bk = (d.p_market.values - d.outcome.values) ** 2
    diff = bk - bm
    codes, uniq = pd.factorize(d[key].astype(str))
    k = len(uniq)
    sd = np.bincount(codes, weights=diff, minlength=k)
    sn = np.bincount(codes, minlength=k).astype(float)
    draws = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, size=k)
        draws[b] = sd[idx].sum() / sn[idx].sum()
    p2 = 2 * min((draws <= 0).mean(), (draws >= 0).mean())
    obs = diff.mean()
    return float(obs), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5)), float(min(1.0, p2))


def brier(p, y):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def write_preds(d, path):
    out = pd.DataFrame({"outcome": d.outcome.astype(int), "date": d.date, "gid": d.gid,
                        "p_market": d.p_market.round(6), "p_model": d.p_model.round(6)})
    out.to_csv(path, index=False)


def run_eval(path, variant, status, out_json):
    cmd = [PY, os.path.join(HERE, "frozen_evaluator.py"), "eval", "--preds", path,
           "--study-id", STUDY, "--variant-id", variant, "--status", status,
           "--bootstrap", str(B_BOOT), "--stake", "contract", "--out", out_json, "--log", os.path.join(HERE, "experiment_log.jsonl")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("eval failed for %s: %s" % (variant, r.stderr[-800:]))
    with open(out_json) as f:
        res = json.load(f)
    m = dict(res["metrics"])
    m["_log_p_value"] = (res.get("log_row") or {}).get("p_value")
    return m


def bh(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    o = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = o[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    o = np.argsort(p)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(o):
        run = max(run, (m - rank) * p[i])
        adj[i] = min(1.0, run)
    return adj


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(EVAL_DIR, exist_ok=True)
    H = load_hist()
    H["season"] = H.season.astype(str)
    train = H[H.season == "2024-25"]
    test = H[H.season == "2025-26"]
    print("hist rows", len(H), "train", len(train), "test", len(test), "dates", H.date.min(), H.date.max())

    results = {"study_id": STUDY, "hist_rows_total": int(len(H)),
               "hist_rows_by_season": H.groupby("season").size().astype(int).to_dict(),
               "fold_availability": {"2023-24->2024-25": "unavailable: no NCAAB f_p_model rows for 2023-24 in fs_parlay_legs",
                                     "2024-25->2025-26": "built (NCAAB only)",
                                     "2026-27 YTD": "no historical f_p_model rows; forward panel only"},
               "variants": [], "calibration": [], "selection": {}, "headline": {}}

    rows_variants = []  # (variant_id, split, window, thr, n, eval_json, pval, roi_post, rule_pass)

    # 1) train-split rule grid (selection only)
    train_grid = []
    for w in WINDOWS:
        for thr in THRS:
            d = rule_rows(train, w, thr)
            vid = "train_%s_thr%.2f" % (w, thr)
            pth = os.path.join(WORK, vid + ".csv")
            write_preds(d, pth) if len(d) else None
            ev = None
            if len(d) >= 50:
                ev = run_eval(pth, vid, "discard", os.path.join(EVAL_DIR, vid + ".json"))
            train_grid.append({"variant": vid, "window": w, "thr": thr, "n": int(len(d)),
                               "roi_post_fee": roi_post(d) if len(d) else None,
                               "p_value": (ev or {}).get("p_value_roi_post_fee_le0")})
            rows_variants.append(vid)
    tg = pd.DataFrame(train_grid)
    cand = tg[tg.n >= 50].sort_values("roi_post_fee", ascending=False)
    best = cand.iloc[0]
    results["selection"] = {"rule_selection_split": "train 2024-25 (NCAAB)", "min_n": 50,
                            "chosen_window": best.window, "chosen_thr": float(best.thr),
                            "train_n": int(best.n), "train_roi_post_fee": float(best.roi_post_fee),
                            "train_grid": train_grid}
    print("chosen on train:", best.window, best.thr, best.n, round(best.roi_post_fee, 4))

    # 2) test split: the chosen rule (headline) + full grid for transparency (all counted)
    test_grid = []
    for w in WINDOWS:
        for thr in THRS:
            d = rule_rows(test, w, thr)
            vid = "test_%s_thr%.2f" % (w, thr)
            pth = os.path.join(WORK, vid + ".csv")
            if len(d) == 0:
                test_grid.append({"variant": vid, "window": w, "thr": thr, "n": 0})
                continue
            write_preds(d, pth)
            status = "keep" if (w == best.window and thr == best.thr) else "discard"
            ev = run_eval(pth, vid, status, os.path.join(EVAL_DIR, vid + ".json"))
            rec = {"variant": vid, "window": w, "thr": thr, "n": int(len(d)),
                   "roi_post_fee": ev.get("roi_post_fee"), "roi_post_boot95_cluster": ev.get("roi_post_fee_boot95_cluster"),
                   "p_value": ev.get("p_value_roi_post_fee_le0"), "n_clusters": ev.get("n_clusters"),
                   "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market")}
            if len(d) >= 50:
                lo, hi = cluster_boot_roi(d, "gid", rng=np.random.default_rng(SEED))
                dlo, dhi = cluster_boot_roi(d, "date", rng=np.random.default_rng(SEED + 2))
                rec.update({"roi_game_ci95_mine": [lo, hi], "roi_date_ci95_mine": [dlo, dhi],
                            "roi_post_fee_mine": roi_post(d)})
            test_grid.append(rec)
            if w == best.window and thr == best.thr:
                write_preds(d, PREDS_HEAD)
                results["headline"]["test_rows"] = int(len(d))
    results["test_grid"] = test_grid

    # 3) per-window calibration (model vs book price, all rows in window, test season, no betting rule)
    calib = []
    for w in WINDOWS:
        d = test[window_mask(test, w)]
        if len(d) < 50:
            continue
        obs, lo, hi, p = cluster_boot_brier_diff(d, "gid", rng=np.random.default_rng(SEED + 3))
        dlo, dhi = cluster_boot_brier_diff(d, "date", rng=np.random.default_rng(SEED + 4))[1:3]
        calib.append({"window": w, "n": int(len(d)), "brier_model": brier(d.p_model, d.outcome),
                      "brier_price": brier(d.p_market, d.outcome),
                      "logloss_model": logloss(d.p_model, d.outcome), "logloss_price": logloss(d.p_market, d.outcome),
                      "brier_diff_price_minus_model": obs, "game_ci95": [lo, hi], "date_ci95": [dlo, dhi],
                      "p_value": p})
    results["calibration"] = calib

    # 4) Dec 2026 forward sanity check: real Kalshi asks, zero refit, train-selected 'all' threshold
    F = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    F = F[F.f_p_model.notna() & F.ask.notna() & F.hit.notna() & (F.price_source == "kalshi_ask")].copy()
    F = F[~F.date.isin(EXCLUDE_DATES)]
    F["gid"] = F.gid.astype(str)
    F["outcome"] = F.hit.astype(int)
    F["p_market"] = F.ask.astype(float)
    F["p_model"] = F.f_p_model.astype(float)
    F["early"] = False
    F["min_games"] = 99.0
    fwd_rows = []
    fwd_thr = {}
    for thr in THRS:
        d = rule_rows(F, "all", thr)
        vid = "fwd_all_thr%.2f" % thr
        fwd_thr[thr] = d
        if len(d) == 0:
            continue
        pth = os.path.join(WORK, vid + ".csv")
        write_preds(d, pth)
        status = "keep" if (best.window == "all" and thr == float(best.thr)) else "discard"
        ev = run_eval(pth, vid, status, os.path.join(EVAL_DIR, vid + ".json"))
        fwd_rows.append({"variant": vid, "thr": thr, "n": int(len(d)), "roi_post_fee": ev.get("roi_post_fee"),
                         "p_value": ev.get("p_value_roi_post_fee_le0"),
                         "n_clusters": ev.get("n_clusters")})
    results["forward_dec2026"] = {"date_range": [F.date.min(), F.date.max()], "n_legs_all_sports": int(len(F)),
                                  "by_sport_n": F.groupby("sport").size().astype(int).to_dict(),
                                  "results": fwd_rows,
                                  "note": "forward applies the train-selected rule only when window==all; "
                                          "the forward panel has no f_early/min_games features"}
    if best.window == "all":
        d = fwd_thr[float(best.thr)]
        if len(d):
            write_preds(d, os.path.join(HERE, "xres014_forward_preds_tmp.csv"))
    results["forward_dec2026"]["chosen_rule_applicable"] = bool(best.window == "all")

    # 5) multiplicity over EVERY test run (train grid + test grid + calibration + forward)
    pv = []
    names = []
    for r in test_grid:
        if r.get("p_value") is not None:
            pv.append(r["p_value"]); names.append(r["variant"])
    for c in calib:
        pv.append(c["p_value"]); names.append("calib_" + c["window"])
    for r in fwd_rows:
        if r["p_value"] is not None:
            pv.append(r["p_value"]); names.append(r["variant"])
    for r in train_grid:
        if r.get("p_value") is not None:
            pv.append(r["p_value"]); names.append(r["variant"])
    qbh = bh(pv)
    hl = holm(pv)
    assert all(p is not None and np.isfinite(p) for p in pv), "missing p-values in multiplicity set" 
    results["multiplicity"] = {"n_tests": len(pv),
                               "tests": [{"name": n, "p": float(p), "q_bh": float(q), "p_holm": float(h)}
                                         for n, p, q, h in zip(names, pv, qbh, hl)]}
    results["headline"].update({"window": best.window, "thr": float(best.thr),
                                "test_season": "2025-26", "train_season": "2024-25",
                                "test_row": next((r for r in test_grid if r["window"] == best.window and r["thr"] == float(best.thr)), None)})

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("wrote", OUT_JSON)


def finalize():
    """Adds the verdict and fixed labels to the JSON produced by main(). Does not re-run evaluations."""
    with open(OUT_JSON) as f:
        r = json.load(f)
    head = r["headline"]["test_row"]
    calib = {c["window"]: c for c in r["calibration"]}
    fwd_all0 = next(x for x in r["forward_dec2026"]["results"] if x["thr"] == 0.0)
    r["verdict"] = {
        "label": "NO EDGE",
        "reason": "Provided model has worse Brier and log-loss than the book price in every window "
                  "(test 2025-26, all windows); the train-selected rule loses after fees out of sample; "
                  "the Dec 2026 real-Kalshi-ask forward check is also negative.",
        "edge_eligible": False,
        "proxy_note": "Historical prices are book_contract/consensus proxies (not Kalshi asks); "
                      "forward Dec 2026 prices are real kalshi_ask.",
    }
    r["labels"] = {
        "headline_price_source": "book_contract (PROXY)",
        "forward_price_source": "kalshi_ask (REAL)",
        "clv": "NOT COMPUTED: no closing-price series for NCAAB legs in local inputs",
        "p_value_bootstrap_floor": "calibration p=0.0 means p<1/B=%g (B=%d)" % (1.0 / B_BOOT, B_BOOT),
        "roi_p_value_definition": "P(post-fee ROI <= 0) from evaluator cluster bootstrap (one-sided test of positive ROI)",
    }
    r["headline"]["roi_post_fee"] = head["roi_post_fee"]
    r["headline"]["roi_post_boot95_cluster"] = head.get("roi_post_boot95_cluster")
    r["headline"]["roi_game_ci95_mine"] = head.get("roi_game_ci95_mine")
    r["headline"]["roi_date_ci95_mine"] = head.get("roi_date_ci95_mine")
    r["headline"]["n"] = head["n"]
    r["headline"]["p_value"] = head["p_value"]
    r["headline"]["q_bh"] = next(t["q_bh"] for t in r["multiplicity"]["tests"] if t["name"] == "test_%s_thr%.2f" % (r["headline"]["window"], r["headline"]["thr"]))
    r["headline"]["p_holm"] = next(t["p_holm"] for t in r["multiplicity"]["tests"] if t["name"] == "test_%s_thr%.2f" % (r["headline"]["window"], r["headline"]["thr"]))
    r["headline"]["forward_thr0_roi_post_fee"] = fwd_all0["roi_post_fee"]
    r["headline"]["forward_thr0_n"] = fwd_all0["n"]
    r["headline"]["calib_all_brier_diff_price_minus_model"] = calib["all"]["brier_diff_price_minus_model"]
    r["headline"]["calib_all_game_ci95"] = calib["all"]["game_ci95"]
    r["headline"]["calib_all_date_ci95"] = calib["all"]["date_ci95"]
    r["multiplicity"]["note"] = ("38 tests = 15 train-grid + 15 test-grid + 3 forward + 5 calibration; "
                                 "evaluator multiplicity counts 33 distinct variant ids (its log also holds "
                                 "duplicate rows from one crashed run, which were not re-counted).")
    with open(OUT_JSON, "w") as f:
        json.dump(r, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("finalized verdict:", r["verdict"]["label"])


if __name__ == "__main__":
    if "--finalize-only" in sys.argv:
        finalize()
    else:
        main()

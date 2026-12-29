#!/usr/bin/env python3
"""Independent F3 real-Kalshi verification for FBQ-494 (NBA 1Q/1H period variance ratios)
and FBQ-506 (forensic sub-1.00 RFQ cut counts in real_kalshi_combos.jsonl).
Strictly read-only; zero SQLite touched; memory-lean."""
import gc, glob, json, math, os, re, resource
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
ROOT = "/workspace/master-betting"
PERIOD_DIR = os.path.join(ROOT, "research/strategy_lab/leg_selection_grid_data/periods")
QTL_DIR = os.path.join(ROOT, "research/model_continuous/quote_time_log/log")
COMBOS_PATH = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")

FAMILIES = {
    "KXNBA1QTOTAL": ("1Q", "total"),
    "KXNBA1QSPREAD": ("1Q", "spread"),
    "KXNBA1HTOTAL": ("1H", "total"),
    "KXNBA1HSPREAD": ("1H", "spread"),
}
# Published FBQ-494 pooled non-sqrt(t) scaling ratios & full-game SDs
FULL_SD = {"total": 17.8845329, "spread": 13.69110447}
TIME_FRAC = {"1Q": 0.25, "1H": 0.50}
FBQ494_RATIO = {
    ("1Q", "total"): 0.9081384,
    ("1Q", "spread"): 1.21032237,
    ("1H", "total"): 0.935,
    ("1H", "spread"): 1.131,
}
NOV_EXCL = {"2026-11-28", "2026-11-29"}

def norm_cdf(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(x / math.sqrt(2.0)))

def ceil_fee(p):
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0

def cont_fee(p):
    return 0.07 * p * (1.0 - p)

def brier(p, y):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return (p - y) ** 2

def logloss(p, y):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))

def cluster_boot_mean(vals, clusters, B=2000, seed=20261225):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    k = len(uniq)
    if k < 2:
        m = float(np.mean(vals))
        return m, [m, m], 1.0
    sums = np.bincount(inv, weights=vals, minlength=k)
    cnts = np.bincount(inv, minlength=k).astype(float)
    idx = rng.integers(0, k, size=(B, k))
    boot = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    est = float(np.mean(vals))
    lo, hi = float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))
    # two-sided p vs 0
    p_le0 = (np.sum(boot <= 0.0) + 1.0) / (B + 1.0)
    p_ge0 = (np.sum(boot >= 0.0) + 1.0) / (B + 1.0)
    p2 = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return est, [lo, hi], p2

def load_main_lines():
    files = sorted(glob.glob(os.path.join(QTL_DIR, "snap_*.parquet")))
    chunks = []
    for f in files:
        df = pd.read_parquet(f, columns=["series", "ticker", "line", "yes_bid", "yes_ask"])
        df = df[df["series"].isin(["KXNBATOTAL", "KXNBASPREAD"])]
        if len(df):
            chunks.append(df)
    all_df = pd.concat(chunks, ignore_index=True)
    del chunks; gc.collect()
    all_df = all_df[(all_df["yes_bid"] > 0) & (all_df["yes_ask"] < 1) & (all_df["yes_ask"] >= all_df["yes_bid"])]
    all_df["mid"] = 0.5 * (all_df["yes_bid"] + all_df["yes_ask"])
    all_df["dev"] = (all_df["mid"] - 0.5).abs()
    all_df["code"] = all_df["ticker"].str.split("-").str[1]
    # Keep latest/closest-to-50c main line per game code
    main = {}
    tot = all_df[all_df["series"] == "KXNBATOTAL"].sort_values(["code", "dev", "line"]).groupby("code", as_index=False).first()
    for r in tot.itertuples(index=False):
        main.setdefault(r.code, {})["total"] = float(r.line)
    sp = all_df[all_df["series"] == "KXNBASPREAD"].copy()
    sp["suffix"] = sp["ticker"].str.split("-").str[-1]
    sp["team"] = sp["suffix"].str.extract(r"^([A-Z]+)")
    sp = sp[sp["team"].notna()].sort_values(["code", "dev", "line"]).groupby("code", as_index=False).first()
    for r in sp.itertuples(index=False):
        main.setdefault(r.code, {})["spread_fav"] = str(r.team)
        main[r.code]["spread_mag"] = float(r.line)
    del all_df, tot, sp; gc.collect()
    return main

def run_fbq494_f3():
    main = load_main_lines()
    with open(os.path.join(PERIOD_DIR, "snapshots.json"), encoding="utf-8") as f:
        snaps = json.load(f)["snaps"]
    rows = []
    for fam, (period, mtype) in FAMILIES.items():
        with open(os.path.join(PERIOD_DIR, f"mk_{fam}.json"), encoding="utf-8") as f:
            mkts = json.load(f)
        for m in mkts:
            tk = m.get("ticker", "")
            s = snaps.get(tk)
            if not s or not isinstance(s.get("c"), dict):
                continue
            c = s["c"]
            try:
                T = int(s["T"]); qts = int(c["ts"])
                bid = float(c["bid"]); ask = float(c["ask"])
            except Exception:
                continue
            if qts > T or not (0 < bid <= ask < 1) or (ask - bid) > 0.05 + 1e-9:
                continue
            if m.get("status") != "finalized" or m.get("result") not in ("yes", "no"):
                continue
            strike = m.get("floor_strike")
            if strike is None:
                continue
            strike = float(strike)
            et_date = datetime.fromtimestamp(T, tz=timezone.utc).astimezone(ET).strftime("%Y-%m-%d")
            if et_date in NOV_EXCL or not et_date.startswith("2026-12"):
                continue
            ev = str(m.get("event_ticker", ""))
            code = ev.split("-")[1] if "-" in ev else ""
            ml = main.get(code)
            if not ml:
                continue
            y = 1.0 if m["result"] == "yes" else 0.0
            mid = 0.5 * (bid + ask)
            if mtype == "total":
                if "total" not in ml:
                    continue
                mu = ml["total"] * TIME_FRAC[period]
                sig_naive = FULL_SD["total"] * math.sqrt(TIME_FRAC[period])
                sig_494 = sig_naive * FBQ494_RATIO[(period, mtype)]
                z_naive = (mu - strike) / sig_naive
                z_494 = (mu - strike) / sig_494
            else:
                if "spread_fav" not in ml:
                    continue
                suf = tk.split("-")[-1]
                m_team = re.match(r"^([A-Z]+)", suf)
                if not m_team:
                    continue
                leg_team = m_team.group(1)
                fav = ml["spread_fav"]
                mag = ml["spread_mag"]
                # Expected period margin for leg_team
                mu = (mag if leg_team == fav else -mag) * TIME_FRAC[period]
                sig_naive = FULL_SD["spread"] * math.sqrt(TIME_FRAC[period])
                sig_494 = sig_naive * FBQ494_RATIO[(period, mtype)]
                z_naive = (mu - strike) / sig_naive
                z_494 = (mu - strike) / sig_494
            rows.append({
                "period": period, "market": mtype, "code": code, "et_date": et_date,
                "bid": bid, "ask": ask, "no_ask": 1.0 - bid, "mid": mid, "y": y,
                "z_naive": z_naive, "z_494": z_494,
            })
    del snaps; gc.collect()
    df = pd.DataFrame(rows)
    df["p_naive"] = np.clip(norm_cdf(df["z_naive"].values), 1e-4, 1.0 - 1e-4)
    df["p_494"] = np.clip(norm_cdf(df["z_494"].values), 1e-4, 1.0 - 1e-4)

    summary = []
    for (per, mkt), g in df.groupby(["period", "market"]):
        y = g["y"].values
        gids = g["code"].values
        dates = g["et_date"].values
        b_mid = brier(g["mid"].values, y)
        b_naive = brier(g["p_naive"].values, y)
        b_494 = brier(g["p_494"].values, y)
        l_mid = logloss(g["mid"].values, y)
        l_naive = logloss(g["p_naive"].values, y)
        l_494 = logloss(g["p_494"].values, y)
        # Positive delta = FBQ494 is better (lower loss)
        db_vs_naive_g = cluster_boot_mean(b_naive - b_494, gids)
        db_vs_mid_g = cluster_boot_mean(b_mid - b_494, gids)
        db_vs_mid_d = cluster_boot_mean(b_mid - b_494, dates)
        dl_vs_mid_g = cluster_boot_mean(l_mid - l_494, gids)
        summary.append({
            "period": per, "market": mkt, "n": int(len(g)),
            "n_games": int(g["code"].nunique()), "n_dates": int(g["et_date"].nunique()),
            "brier_mid": round(float(b_mid.mean()), 6),
            "brier_naive": round(float(b_naive.mean()), 6),
            "brier_494": round(float(b_494.mean()), 6),
            "ll_mid": round(float(l_mid.mean()), 6),
            "ll_naive": round(float(l_naive.mean()), 6),
            "ll_494": round(float(l_494.mean()), 6),
            "dBrier_494_vs_naive_gid": [round(db_vs_naive_g[0], 6), [round(x, 6) for x in db_vs_naive_g[1]], round(db_vs_naive_g[2], 4)],
            "dBrier_494_vs_mid_gid": [round(db_vs_mid_g[0], 6), [round(x, 6) for x in db_vs_mid_g[1]], round(db_vs_mid_g[2], 4)],
            "dBrier_494_vs_mid_date": [round(db_vs_mid_d[0], 6), [round(x, 6) for x in db_vs_mid_d[1]], round(db_vs_mid_d[2], 4)],
            "dLL_494_vs_mid_gid": [round(dl_vs_mid_g[0], 6), [round(x, 6) for x in dl_vs_mid_g[1]], round(dl_vs_mid_g[2], 4)],
        })

    # Taker ROI check (exact ceil fee + cont fee) on pooled all legs and model_edge >= 2c
    roi_arms = []
    # Best side per leg under p_494
    yes_ev = df["p_494"].values - df["ask"].values - ceil_fee(df["ask"].values)
    no_ev = (1.0 - df["p_494"].values) - df["no_ask"].values - ceil_fee(df["no_ask"].values)
    pick_yes = yes_ev >= no_ev
    best_ev = np.where(pick_yes, yes_ev, no_ev)
    best_ask = np.where(pick_yes, df["ask"].values, df["no_ask"].values)
    best_y = np.where(pick_yes, df["y"].values, 1.0 - df["y"].values)
    best_cost_ceil = best_ask + ceil_fee(best_ask)
    best_cost_cont = best_ask + cont_fee(best_ask)
    best_pnl_ceil = best_y - best_cost_ceil
    best_pnl_cont = best_y - best_cost_cont

    for arm_name, mask in [
        ("ALL_YES", np.ones(len(df), dtype=bool)),
        ("ALL_NO", np.ones(len(df), dtype=bool)),
        ("FBQ494_BEST_EDGE_GE_0", best_ev > 0.0),
        ("FBQ494_BEST_EDGE_GE_2C", best_ev >= 0.02),
        ("FBQ494_BEST_EDGE_GE_5C", best_ev >= 0.05),
    ]:
        sub = df[mask]
        if arm_name == "ALL_YES":
            cost_c = sub["ask"].values + ceil_fee(sub["ask"].values)
            cost_k = sub["ask"].values + cont_fee(sub["ask"].values)
            pnl_c = sub["y"].values - cost_c
            pnl_k = sub["y"].values - cost_k
        elif arm_name == "ALL_NO":
            cost_c = sub["no_ask"].values + ceil_fee(sub["no_ask"].values)
            cost_k = sub["no_ask"].values + cont_fee(sub["no_ask"].values)
            pnl_c = (1.0 - sub["y"].values) - cost_c
            pnl_k = (1.0 - sub["y"].values) - cost_k
        else:
            cost_c = best_cost_ceil[mask]
            cost_k = best_cost_cont[mask]
            pnl_c = best_pnl_ceil[mask]
            pnl_k = best_pnl_cont[mask]
        # ROI = sum(pnl) / sum(cost); approximate per-leg return = pnl / mean(cost) for cluster boot
        roi_ceil = float(pnl_c.sum() / cost_c.sum())
        roi_cont = float(pnl_k.sum() / cost_k.sum())
        # Exact ratio bootstrap
        def boot_roi(pnl_arr, cost_arr, clust, B=2000, seed=20261225):
            rng = np.random.default_rng(seed)
            u, inv = np.unique(clust, return_inverse=True)
            k = len(u)
            ps = np.bincount(inv, weights=pnl_arr, minlength=k)
            cs = np.bincount(inv, weights=cost_arr, minlength=k)
            idx = rng.integers(0, k, size=(B, k))
            b = ps[idx].sum(axis=1) / cs[idx].sum(axis=1)
            return [round(float(np.quantile(b, 0.025)), 5), round(float(np.quantile(b, 0.975)), 5)]
        roi_arms.append({
            "arm": arm_name, "n": int(mask.sum()),
            "n_games": int(sub["code"].nunique()), "n_dates": int(sub["et_date"].nunique()),
            "roi_ceil": round(roi_ceil, 5),
            "ci_gid_ceil": boot_roi(pnl_c, cost_c, sub["code"].values),
            "ci_date_ceil": boot_roi(pnl_c, cost_c, sub["et_date"].values),
            "roi_cont": round(roi_cont, 5),
        })
    return {"n_total": int(len(df)), "n_games": int(df["code"].nunique()), "n_dates": int(df["et_date"].nunique()),
            "by_period_market": summary, "taker_roi": roi_arms}

def run_fbq506_rfq_check():
    n_lines = 0; n_sub1 = 0; cuts = []
    if os.path.exists(COMBOS_PATH):
        with open(COMBOS_PATH, encoding="utf-8") as f:
            for line in f:
                n_lines += 1
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                yp = obj.get("yes_price") or obj.get("rfq_yes_price")
                legs = obj.get("legs") or []
                if yp is None or len(legs) < 2:
                    continue
                asks = [l.get("ask") or l.get("yes_ask") for l in legs]
                if any(a is None or a <= 0 or a >= 1 for a in asks):
                    continue
                prod = 1.0
                for a in asks:
                    prod *= float(a)
                if prod > 0:
                    cut = float(yp) / prod
                    cuts.append(cut)
                    if cut < 1.0:
                        n_sub1 += 1
    return {"n_jsonl_lines": n_lines, "n_valid_rfq": len(cuts), "n_cut_lt_1": n_sub1,
            "median_cut": round(float(np.median(cuts)), 4) if cuts else None}

out = {
    "fbq494_f3_independent": run_fbq494_f3(),
    "fbq506_rfq_check": run_fbq506_rfq_check(),
    "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1),
}
out_path = os.path.join(ROOT, "research/model_researcher/cos074_deployable_fixes_audit_2026-12-25/verify_fbq494_f3.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
print(json.dumps(out, indent=2))

#!/usr/bin/env python3
"""00_FBQ-CLONE-20261229-1944-prot-mirror-extreme-no-ceilings — study computation.

Runs on Agent37 Tier 2. Reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR.
Research only. Real Kalshi asks only; exact taker fee; ET slate_date; max date 2026-12-26.
"""
from __future__ import annotations

import json, math, os, sys, time, importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(Path(__file__).resolve().parent / "agent37_input")))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(Path(__file__).resolve().parent / "agent37_out")))
OUT_DIR.mkdir(parents=True, exist_ok=True)
STUDY = "00_FBQ-CLONE-20261229-1944-prot-mirror-extreme-no-ceilings"
B_BOOT = 2000
B_FOLD = 1000
B_LADDER = 1000
SEED = 20261229
MAX_DATE = "2026-12-26"
TRAIN_MAX = "2026-12-02"
TEST_MIN = "2026-12-03"
RFQ_HAIRCUT = {"1-4": 0.08, "5-8": 0.12, "9-12": 0.1727, "13-17": 0.2485,
               "18-24": 0.40, "25-28": 0.55, "29+": 0.6651}
T0 = time.time()

def log(msg):
    print(f"[STUDY {time.time()-T0:6.1f}s] {msg}", flush=True)

def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is pd.NA:
        return None
    return o

def fee_flat_dollar(p):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    C = 1.0 / p
    return np.ceil(0.07 * C * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def bh_adjust(pvals):
    p = np.asarray([np.nan if x is None else x for x in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out

def _clusters(clusters):
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    return codes, len(uniq)

def boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, float); cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (np.abs(cost) > 0)
    pnl, cost = pnl[ok], cost[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(pnl)
    if n == 0 or cost.sum() <= 0:
        return dict(n=0, clusters=0, roi=None, ci=[None, None], p_two=None, p_one=None)
    roi = float(pnl.sum() / cost.sum())
    codes, C = _clusters(clusters)
    if C < 2:
        return dict(n=n, clusters=C, roi=roi, ci=[roi, roi], p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=pnl, minlength=C),
                   np.bincount(codes, weights=cost, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    pb = M[:, 0][idx].sum(1); cb = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(cb > 0, pb / cb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) == 0:
        return dict(n=n, clusters=C, roi=roi, ci=[roi, roi], p_two=1.0, p_one=1.0)
    p_one = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    p_two = min(1.0, 2.0 * min(p_one, float((np.sum(rb >= 0.0) + 1.0) / (len(rb) + 1.0))))
    return dict(n=n, clusters=C, roi=roi,
                ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(p_two), p_one=float(p_one))

def cluster_t(pnl, cost, clusters):
    pnl = np.asarray(pnl, float); cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (np.abs(cost) > 0)
    pnl, cost = pnl[ok], cost[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    if len(pnl) == 0 or cost.sum() <= 0:
        return None, 0
    roi = float(pnl.sum() / cost.sum())
    codes, C = _clusters(clusters)
    if C < 2:
        return None, C
    resid = pnl - roi * cost
    sc = np.bincount(codes, weights=resid, minlength=C)
    se = math.sqrt((C / (C - 1)) * float(np.sum(sc ** 2))) / float(cost.sum())
    if se <= 0:
        return None, C
    return float(roi / se), int(C)

def eval_sub(sub, seed=SEED, B=B_BOOT, opp=None):
    if sub is None or len(sub) == 0:
        return None
    p = sub["ask"].to_numpy(float)
    y = sub["hit"].to_numpy(float)
    fee = fee_flat_dollar(p)
    contracts = 1.0 / p
    cost = 1.0 + fee
    pnl = contracts * (y - p) - fee
    dates = sub["slate_date"].astype(str).to_numpy()
    games = sub["game_key"].astype(str).to_numpy()
    bd = boot_roi(pnl, cost, dates, B=B, seed=seed)
    bg = boot_roi(pnl, cost, games, B=B, seed=seed + 1)
    td, nd = cluster_t(pnl, cost, dates)
    tg, ng = cluster_t(pnl, cost, games)
    out = dict(
        n=int(len(sub)), n_dates=int(sub["slate_date"].nunique()),
        n_games=int(sub["game_key"].nunique()),
        hit_rate=float(y.mean()), mean_ask=float(p.mean()),
        mean_y_minus_ask=float((y - p).mean()),
        fees_per_dollar=float(fee.mean()),
        roi=bd["roi"], ci95_date=bd["ci"], p_date_two=bd["p_two"], p_date_one=bd["p_one"],
        ci95_game=bg["ci"], p_game_two=bg["p_two"], p_game_one=bg["p_one"],
        t_date_cluster=td, t_game_cluster=tg,
        n_dates_effective=nd, n_games_effective=ng,
        sports={str(k): int(v) for k, v in sub["sport"].value_counts().items()},
        dates=sorted(sub["slate_date"].astype(str).unique().tolist()),
    )
    if opp is not None and len(opp):
        # exact-inverse side on the same ticker/snapshot
        m = sub[["ticker", "slate_date", "game_key", "sport", "hit"]].merge(
            opp[["ticker", "ask", "hit"]], on="ticker", how="inner", suffixes=("", "_inv"))
        if len(m):
            pi = m["ask"].to_numpy(float); yi = m["hit_inv"].to_numpy(float)
            fe = fee_flat_dollar(pi); ci = 1.0 / pi; co = 1.0 + fe
            pn = ci * (yi - pi) - fe
            rg = boot_roi(pn, co, m["slate_date"].astype(str).to_numpy(), B=min(B, 1000), seed=seed + 7)
            out["inverse"] = dict(n=int(len(m)), hit_rate=float(yi.mean()), mean_ask=float(pi.mean()),
                                  roi=rg["roi"], ci95=rg["ci"], p_two=rg["p_two"])
    return out

def main():
    panel = pd.read_parquet(IN_DIR / "totals_f3_panel.parquet")
    prot = pd.read_parquet(IN_DIR / "prot_yes_legs.parquet")
    log(f"loaded totals={panel.shape} prot={prot.shape}")
    # universe filters
    panel["ask_valid_bool"] = panel["ask_valid_bool"].astype(str).str.lower().isin(["true", "1", "yes"])
    u = panel[(panel["ask_valid_bool"]) & (panel["ask"] > 0) & (panel["ask"] < 1) &
              (panel["bid"] > 0) & (panel["bid"] <= panel["ask"]) & (panel["spread"] <= 0.05) &
              (panel["slate_date"].astype(str) <= MAX_DATE) &
              (panel["quote_before_start"].astype(str).str.lower().isin(["true", "1", "yes"]))].copy()
    u["side"] = u["side"].str.lower()
    u["high_alt"] = ((u["sport"].isin(["NBA", "NCAAB"]) & (u["line_gap"] >= 15)) |
                     ((u["sport"] == "NHL") & (u["line_gap"] >= 2)))
    u["low_alt"] = ((u["sport"].isin(["NBA", "NCAAB"]) & (u["line_gap"] <= -15)) |
                    ((u["sport"] == "NHL") & (u["line_gap"] <= -2)))
    yes = u[u["side"] == "yes"].drop_duplicates(["ticker"]).set_index("ticker")
    no = u[u["side"] == "no"].drop_duplicates(["ticker"]).set_index("ticker")
    # opposite side mapping for inverse check (both sides share ticker)
    opp_map = {
        "no": u[u["side"] == "yes"][["ticker", "slate_date", "game_key", "sport", "hit", "ask"]].rename(
            columns={"hit": "hit", "ask": "ask"}),
        "yes": u[u["side"] == "no"][["ticker", "slate_date", "game_key", "sport", "hit", "ask"]],
    }
    coverage = dict(
        quote_panel_rows_raw=int(len(panel)),
        universe_rows=int(len(u)),
        universe_tickers=int(u["ticker"].nunique()),
        universe_games=int(u["game_key"].nunique()),
        universe_dates=int(u["slate_date"].nunique()),
        date_range=[str(u["slate_date"].min()), str(u["slate_date"].max())],
        dates=sorted(u["slate_date"].astype(str).unique().tolist()),
        by_sport={str(k): dict(rows=int(v["ticker"].size), games=int(v["game_key"].nunique()),
                               dates=int(v["slate_date"].nunique()))
                  for k, v in u.groupby("sport")},
        quote_before_start_all=bool(panel["quote_before_start"].astype(str).str.lower().isin(["true","1","yes"]).all()),
        raw_ask_invalid_rows=int((~panel["ask_valid_bool"]).sum()),
        universe_ask_valid_all=bool(u["ask_valid_bool"].all()),
        spread_le_5c_all=bool((u["spread"] <= 0.05).all()),
        max_date=str(u["slate_date"].max()),
        nov28_29_rows=int(u["slate_date"].isin(["2026-11-28", "2026-11-29"]).sum()),
        prot_series_rows_in_quote=int(panel["series"].astype(str).str.endswith("PROT").sum()),
        synthetic_ask_used=False,
        translated_main_fair_used=False,
        sqlite_opened=False,
        coverage_gate=bool(len(u) >= 23000 and u["slate_date"].nunique() >= 15),
    )

    # ---------------- formal cells ----------------
    cell_specs = [
        ("C01_HIGHALT_NO_CEILING_ALL", "extreme_no_ceiling", "primary_broad",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] >= 0.85) & (d["ask"] < 0.995)),
        ("C02_HIGHALT_NO_CEILING_93_97", "extreme_no_ceiling", "primary_core_booster_band",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] > 0.93) & (d["ask"] <= 0.97)),
        ("C03_HIGHALT_NO_CEILING_95_995", "extreme_no_ceiling", "extreme_upper_ceiling",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] > 0.95) & (d["ask"] < 0.995)),
        ("C04_HIGHALT_NO_CEILING_85_93", "extreme_no_ceiling", "ceiling_shoulder",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] >= 0.85) & (d["ask"] <= 0.93)),
        ("C05_HIGHALT_NO_CEILING_NBA", "extreme_no_ceiling_sport", "sport_split",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] >= 0.85) & (d["ask"] < 0.995) & (d["sport"] == "NBA")),
        ("C06_HIGHALT_NO_CEILING_NCAAB", "extreme_no_ceiling_sport", "sport_split",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] >= 0.85) & (d["ask"] < 0.995) & (d["sport"] == "NCAAB")),
        ("C07_HIGHALT_NO_CEILING_NHL", "extreme_no_ceiling_sport", "sport_split",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] >= 0.85) & (d["ask"] < 0.995) & (d["sport"] == "NHL")),
        ("C08_EXTREME_TAIL_YES_HIGHALT_LE5", "extreme_tail_total", "cheap_right_tail",
         lambda d: d["high_alt"] & (d["side"] == "yes") & (d["ask"] > 0) & (d["ask"] <= 0.05)),
        ("C09_EXTREME_TAIL_YES_HIGHALT_5_10", "extreme_tail_total", "tail_shoulder",
         lambda d: d["high_alt"] & (d["side"] == "yes") & (d["ask"] > 0.05) & (d["ask"] <= 0.10)),
        ("C10_MIRROR_LOWALT_YES_FLOOR_90PLUS", "mirror_floor_control", "yes_floor_mirror_control",
         lambda d: d["low_alt"] & (d["side"] == "yes") & (d["ask"] >= 0.90) & (d["ask"] < 0.995)),
        ("C11_MIRROR_LOWALT_NO_TAIL_LE10", "mirror_tail_control", "left_tail_mirror_control",
         lambda d: d["low_alt"] & (d["side"] == "no") & (d["ask"] > 0) & (d["ask"] <= 0.10)),
        ("C12_HIGHALT_NO_CEILING_93_97_TIGHT", "extreme_no_ceiling_tradability", "tight_spread_variant",
         lambda d: d["high_alt"] & (d["side"] == "no") & (d["ask"] > 0.93) & (d["ask"] <= 0.97) & (d["spread"] <= 0.02)),
    ]
    cells = []
    subsets = {}
    for i, (cid, fam, role, fn) in enumerate(cell_specs):
        sub = u[fn(u)].copy()
        subsets[cid] = sub
        opp = opp_map.get(sub["side"].iloc[0]) if len(sub) else None
        res = eval_sub(sub, seed=SEED + 100 + i, B=B_BOOT, opp=opp)
        if res is None:
            res = dict(n=0)
        res.update(id=cid, family=fam, role=role, pass_gate_fields=None)
        cells.append(res)
        log(f"{cid} n={res.get('n')} roi={res.get('roi')} hit={res.get('hit_rate')} t={res.get('t_date_cluster')}")
    # BH primary across 12 formal cells using p_date_two? prior studies used p_value (two-sided bootstrap) for BH
    pvals = [c.get("p_date_two") for c in cells]
    qs = bh_adjust(pvals)
    for c, q in zip(cells, qs):
        c["q_bh_primary"] = float(q) if q is not None and np.isfinite(q) else None
        ci = c.get("ci95_date") or [None, None]
        c["passes_all"] = bool(
            c.get("n", 0) >= 50 and c.get("roi") is not None and c["roi"] > 0 and
            c.get("p_date_two") is not None and c["p_date_two"] <= 0.05 and
            c.get("q_bh_primary") is not None and c["q_bh_primary"] <= 0.05 and
            c.get("t_date_cluster") is not None and c["t_date_cluster"] >= 3.0 and
            ci[0] is not None and ci[0] > 0)

    # ---------------- ledger ----------------
    ledger = []
    def add_row(**kw):
        ledger.append(kw)
    for c in cells:
        add_row(variant_id=c["id"], family=c.get("family"), tier="formal", role=c.get("role"),
                n=c.get("n"), n_dates=c.get("n_dates"), n_games=c.get("n_games"),
                hit_rate=c.get("hit_rate"), mean_ask=c.get("mean_ask"),
                hit_minus_ask=c.get("mean_y_minus_ask"), roi=c.get("roi"),
                ci95_lo=(c.get("ci95_date") or [None, None])[0],
                ci95_hi=(c.get("ci95_date") or [None, None])[1],
                p_value=c.get("p_date_two"), t_date_cluster=c.get("t_date_cluster"),
                t_game_cluster=c.get("t_game_cluster"), q_bh_primary=c.get("q_bh_primary"),
                q_bh_conservative=None, verdict=("PASS" if c.get("passes_all") else "NO EDGE"),
                notes="")
        inv = c.get("inverse")
        if inv:
            add_row(variant_id=c["id"] + "_EXACT_INVERSE", family=c.get("family"), tier="descriptive_inverse",
                    role="exact_inverse", n=inv.get("n"), n_dates=None, n_games=None,
                    hit_rate=inv.get("hit_rate"), mean_ask=inv.get("mean_ask"), hit_minus_ask=None,
                    roi=inv.get("roi"), ci95_lo=(inv.get("ci95") or [None, None])[0],
                    ci95_hi=(inv.get("ci95") or [None, None])[1], p_value=inv.get("p_two"),
                    t_date_cluster=None, t_game_cluster=None, q_bh_primary=None,
                    q_bh_conservative=None, verdict="DESCRIPTIVE", notes="opposite side same ticker/snapshot")

    # walk-forward stability folds (static rules, no fitting)
    folds = [("WF1", "2026-12-03", "2026-12-10"), ("WF2", "2026-12-11", "2026-12-18"),
             ("WF3", "2026-12-19", "2026-12-26")]
    wf = {}
    for cid, fam, role, fn in cell_specs:
        wf[cid] = []
        for fi, (fname, a, b) in enumerate(folds):
            sub = subsets[cid]
            fs = sub[(sub["slate_date"] >= a) & (sub["slate_date"] <= b)]
            res = eval_sub(fs, seed=SEED + 500 + fi, B=B_FOLD, opp=None)
            if res is None:
                res = dict(n=0)
            res["fold"] = fname
            res["cell"] = cid
            wf[cid].append(res)
            if res.get("n", 0) > 0:
                add_row(variant_id=f"{cid}__{fname}", family=fam, tier="walk_forward_fold", role=role,
                        n=res.get("n"), n_dates=res.get("n_dates"), n_games=res.get("n_games"),
                        hit_rate=res.get("hit_rate"), mean_ask=res.get("mean_ask"),
                        hit_minus_ask=res.get("mean_y_minus_ask"), roi=res.get("roi"),
                        ci95_lo=(res.get("ci95_date") or [None, None])[0],
                        ci95_hi=(res.get("ci95_date") or [None, None])[1],
                        p_value=res.get("p_date_two"), t_date_cluster=res.get("t_date_cluster"),
                        t_game_cluster=res.get("t_game_cluster"), q_bh_primary=None,
                        q_bh_conservative=None, verdict="DESCRIPTIVE_WF",
                        notes=f"static rule fold {a}..{b}")

    # ---------------- calibration table ----------------
    calib = []
    for side in ["yes", "no"]:
        g = u[u["side"] == side]
        for lo, hi, label in [(0.02, 0.05, "0.02-0.05"), (0.05, 0.10, "0.05-0.10"),
                              (0.10, 0.15, "0.10-0.15"), (0.85, 0.90, "0.85-0.90"),
                              (0.90, 0.93, "0.90-0.93"), (0.93, 0.95, "0.93-0.95"),
                              (0.95, 0.97, "0.95-0.97"), (0.97, 0.99, "0.97-0.99")]:
            c = g[(g["ask"] > lo) & (g["ask"] <= hi)]
            if len(c) < 10:
                continue
            r = eval_sub(c, seed=SEED + 900 + len(calib), B=500, opp=None)
            row = dict(side=side, band=label, n=r["n"], dates=r["n_dates"], games=r["n_games"],
                       mean_ask=r["mean_ask"], hit_rate=r["hit_rate"],
                       hit_minus_ask=r["mean_y_minus_ask"], roi=r["roi"],
                       ci95_lo=r["ci95_date"][0], ci95_hi=r["ci95_date"][1],
                       p_value=r["p_date_two"], t_date=r["t_date_cluster"])
            calib.append(row)
            add_row(variant_id=f"CALIB|{side}|{label}", family="calibration_band", tier="descriptive_calibration",
                    role="calibration", n=row["n"], n_dates=row["dates"], n_games=row["games"],
                    hit_rate=row["hit_rate"], mean_ask=row["mean_ask"],
                    hit_minus_ask=row["hit_minus_ask"], roi=row["roi"],
                    ci95_lo=row["ci95_lo"], ci95_hi=row["ci95_hi"], p_value=row["p_value"],
                    t_date_cluster=row["t_date"], t_game_cluster=None, q_bh_primary=None,
                    q_bh_conservative=None, verdict="DESCRIPTIVE", notes="pooled ask band both sides")

    # ---------------- PROT YES floor joint correlation ----------------
    prot["ask"] = pd.to_numeric(prot["ask"], errors="coerce")
    prot["hit"] = pd.to_numeric(prot["hit"], errors="coerce")
    pband = prot[(prot["sport"] == "NBA") & (prot["ask"] >= 0.85) & (prot["ask"] <= 0.95) &
                 (prot["date"] <= MAX_DATE) & prot["hit"].notna()].copy()
    high_no_all = u[u["high_alt"] & (u["side"] == "no") & (u["ask"] >= 0.85) & (u["ask"] < 0.995)].copy()
    high_no_core = u[u["high_alt"] & (u["side"] == "no") & (u["ask"] > 0.93) & (u["ask"] <= 0.97)].copy()

    def fisher_two_sided(a, b, c, d):
        from math import comb
        n = a + b + c + d
        r1 = a + b; c1 = a + c
        tot = comb(n, r1)
        def prob(x):
            return comb(c1, x) * comb(n - c1, r1 - x) / tot if 0 <= x <= c1 and 0 <= r1 - x <= n - c1 else 0.0
        p0 = prob(a)
        return float(sum(prob(x) for x in range(max(0, r1 - (n - c1)), min(r1, c1) + 1) if prob(x) <= p0 + 1e-12))

    def joint_check(prot_df, ceil_df, sport_filter="NBA"):
        gkeys = set(prot_df["game_key"].dropna()) & set(ceil_df["game_key"].dropna())
        rows = []
        for gk in sorted(gkeys):
            ps = prot_df[prot_df["game_key"] == gk]
            cs = ceil_df[ceil_df["game_key"] == gk]
            if len(ps) == 0 or len(cs) == 0:
                continue
            rows.append(dict(game_key=gk, date=str(ps["date"].iloc[0]),
                             prot_n=int(len(ps)), prot_all_hit=int((ps["hit"] == 1).all()),
                             prot_mean_hit=float(ps["hit"].mean()), prot_mean_ask=float(ps["ask"].mean()),
                             ceil_n=int(len(cs)), ceil_all_hit=int((cs["hit"] == 1).all()),
                             ceil_mean_hit=float(cs["hit"].mean()), ceil_mean_ask=float(cs["ask"].mean())))
        if not rows:
            return dict(n_games=0)
        jd = pd.DataFrame(rows)
        n = len(jd)
        pp = float(jd["prot_all_hit"].mean()); pc = float(jd["ceil_all_hit"].mean())
        pb = float(((jd["prot_all_hit"] == 1) & (jd["ceil_all_hit"] == 1)).mean())
        ind = pp * pc
        a = int(((jd["prot_all_hit"] == 1) & (jd["ceil_all_hit"] == 1)).sum())
        b = int(((jd["prot_all_hit"] == 1) & (jd["ceil_all_hit"] == 0)).sum())
        c = int(((jd["prot_all_hit"] == 0) & (jd["ceil_all_hit"] == 1)).sum())
        d = int(((jd["prot_all_hit"] == 0) & (jd["ceil_all_hit"] == 0)).sum())
        phi = ((pb - ind) / math.sqrt(max(pp * (1 - pp) * pc * (1 - pc), 1e-12))) if n > 1 else None
        # date-cluster bootstrap for P(both) - indep (resample games? date clusters)
        rng = np.random.default_rng(SEED + 77)
        dates = jd["date"].to_numpy()
        uniq = sorted(set(dates))
        diffs = []
        for _ in range(2000):
            pick = rng.choice(uniq, size=len(uniq), replace=True)
            sel = pd.concat([jd[jd["date"] == uu] for uu in pick], ignore_index=True)
            p1 = float(sel["prot_all_hit"].mean()); p2 = float(sel["ceil_all_hit"].mean())
            pb2 = float(((sel["prot_all_hit"] == 1) & (sel["ceil_all_hit"] == 1)).mean())
            diffs.append(pb2 - p1 * p2)
        diffs = np.asarray(diffs, float)
        return dict(
            n_games=int(n), n_dates=int(jd["date"].nunique()),
            p_prot_all_hit=pp, p_ceil_all_hit=pc, p_both_all_hit=pb,
            independence_product=ind, ratio_vs_independence=(pb / ind if ind > 0 else None),
            co_occurrence_minus_independence=pb - ind,
            cooccurrence_diff_ci95_date=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
            phi_coefficient=phi, fisher_two_sided_p=fisher_two_sided(a, b, c, d),
            contingency=dict(both=a, prot_only=b, ceil_only=c, neither=d),
            mean_prot_legs_per_game=float(jd["prot_n"].mean()),
            mean_ceil_legs_per_game=float(jd["ceil_n"].mean()),
            mean_prot_ask=float(jd["prot_mean_ask"].mean()),
            mean_ceil_ask=float(jd["ceil_mean_ask"].mean()),
            product_of_mean_asks=float(jd["prot_mean_ask"].mean() * jd["ceil_mean_ask"].mean()),
            payoff_multiplier_1_over_product=float(1.0 / max(jd["prot_mean_ask"].mean() * jd["ceil_mean_ask"].mean(), 1e-9)),
            joint_hit_mean=float((jd["prot_mean_hit"] * jd["ceil_mean_hit"]).mean()),
            independence_hit_mean=float((jd["prot_mean_hit"] * jd["ceil_mean_hit"]).mean()),
            per_game=jd.to_dict("records"),
        )

    prot_joint_all = joint_check(pband, high_no_all)
    prot_joint_core = joint_check(pband, high_no_core)
    # date-level correlation for PROT (5 dates)
    def _spearman(x, y):
        rx = pd.Series(x).rank(method="average").to_numpy(float)
        ry = pd.Series(y).rank(method="average").to_numpy(float)
        if np.std(rx) <= 1e-12 or np.std(ry) <= 1e-12:
            return None
        return float(np.corrcoef(rx, ry)[0, 1])

    def date_corr(pdf, cdf):
        if "date" not in cdf.columns:
            cdf = cdf.assign(date=cdf["slate_date"].astype(str))
        if "date" not in pdf.columns:
            pdf = pdf.assign(date=pdf["slate_date"].astype(str))
        d1 = pdf.groupby("date")["hit"].mean()
        d2 = cdf.groupby("date")["hit"].mean()
        m = pd.concat([d1, d2], axis=1, keys=["prot", "ceil"]).dropna()
        if len(m) < 3:
            return dict(n_dates=len(m))
        return dict(n_dates=int(len(m)), pearson=float(m["prot"].corr(m["ceil"])),
                    spearman=_spearman(m["prot"], m["ceil"]),
                    rows=m.reset_index().to_dict("records"))
    prot_date_corr = date_corr(pband, high_no_all)

    # proxy STD low-alt YES floor vs high-alt NO ceiling
    low_floor = u[u["low_alt"] & (u["side"] == "yes") & (u["ask"] >= 0.90) & (u["ask"] < 0.995)].copy()
    high_ceil = u[u["high_alt"] & (u["side"] == "no") & (u["ask"] >= 0.85) & (u["ask"] < 0.995)].copy()
    proxy_joint = joint_check(low_floor.assign(date=low_floor["slate_date"]), high_ceil.assign(date=high_ceil["slate_date"]))
    proxy_date_corr = date_corr(low_floor.assign(date=low_floor["slate_date"]), high_ceil.assign(date=high_ceil["slate_date"]))
    # add ledger rows for correlation diagnostics
    add_row(variant_id="DIAG_JOINT_PROT_ALL_VS_NO_CEILING", family="joint_correlation", tier="descriptive_correlation",
            role="prot_joint", n=prot_joint_all.get("n_games"), n_dates=prot_joint_all.get("n_dates"),
            n_games=prot_joint_all.get("n_games"), hit_rate=prot_joint_all.get("p_both_all_hit"),
            mean_ask=prot_joint_all.get("mean_ceil_ask"), hit_minus_ask=None, roi=None,
            ci95_lo=None, ci95_hi=None, p_value=prot_joint_all.get("fisher_two_sided_p"),
            t_date_cluster=None, t_game_cluster=None, q_bh_primary=None, q_bh_conservative=None,
            verdict="DESCRIPTIVE", notes=json.dumps({k: prot_joint_all.get(k) for k in
                ["p_prot_all_hit","p_ceil_all_hit","independence_product","ratio_vs_independence","phi_coefficient"]}))
    add_row(variant_id="DIAG_JOINT_PROT_CORE_VS_NO_CEILING", family="joint_correlation", tier="descriptive_correlation",
            role="prot_joint_core", n=prot_joint_core.get("n_games"), n_dates=prot_joint_core.get("n_dates"),
            n_games=prot_joint_core.get("n_games"), hit_rate=prot_joint_core.get("p_both_all_hit"),
            mean_ask=prot_joint_core.get("mean_ceil_ask"), hit_minus_ask=None, roi=None,
            ci95_lo=None, ci95_hi=None, p_value=prot_joint_core.get("fisher_two_sided_p"),
            t_date_cluster=None, t_game_cluster=None, q_bh_primary=None, q_bh_conservative=None,
            verdict="DESCRIPTIVE", notes=json.dumps({k: prot_joint_core.get(k) for k in
                ["p_prot_all_hit","p_ceil_all_hit","independence_product","ratio_vs_independence","phi_coefficient"]}))
    add_row(variant_id="DIAG_JOINT_PROXY_STD_FLOOR_VS_NO_CEILING", family="joint_correlation", tier="descriptive_correlation",
            role="proxy_joint", n=proxy_joint.get("n_games"), n_dates=proxy_joint.get("n_dates"),
            n_games=proxy_joint.get("n_games"), hit_rate=proxy_joint.get("p_both_all_hit"),
            mean_ask=proxy_joint.get("mean_ceil_ask"), hit_minus_ask=None, roi=None,
            ci95_lo=None, ci95_hi=None, p_value=proxy_joint.get("fisher_two_sided_p"),
            t_date_cluster=None, t_game_cluster=None, q_bh_primary=None, q_bh_conservative=None,
            verdict="DESCRIPTIVE", notes=json.dumps({k: proxy_joint.get(k) for k in
                ["p_prot_all_hit","p_ceil_all_hit","independence_product","ratio_vs_independence","phi_coefficient"]}).replace("p_prot_all_hit","p_floor_all_hit"))

    # ---------------- parlay ladder / booster simulation ----------------
    overlap_keys = sorted(set(pband["game_key"]) & set(high_no_all["game_key"]))
    ladder_pools = {}
    prot_pool = pband[pband["game_key"].isin(overlap_keys)][["game_key", "ask", "hit"]].copy()
    no_pool = high_no_all[high_no_all["game_key"].isin(overlap_keys)][["game_key", "ask", "hit"]].copy()
    combined_pool = pd.concat([prot_pool.assign(kind="prot"), no_pool.assign(kind="no_ceiling")], ignore_index=True)
    ladder_pools["PROT_ONLY"] = prot_pool
    ladder_pools["PROT_PLUS_NO_CEILING"] = combined_pool

    def ladder_sim(pool, target, B=B_LADDER, seed=SEED, rfq=False):
        if len(pool) == 0:
            return None
        games = [g[["ask", "hit"]].to_numpy(float) for _, g in pool.groupby("game_key", sort=False)]
        n_games = len(games)
        rng = np.random.default_rng(seed)
        rois, surv, ks, prods, naive = [], [], [], [], []
        hbar = float(pool["hit"].mean())
        for _ in range(B):
            prod = 1.0; all_hit = 1.0; k = 0
            while prod > 1.0 / target and k < 400:
                arr = games[int(rng.integers(0, n_games))]
                order = rng.permutation(len(arr))
                for j in order:
                    a = float(arr[j, 0]); h = float(arr[j, 1])
                    if not (0.0 < a < 1.0):
                        continue
                    prod *= a; all_hit *= 1.0 if h >= 0.5 else 0.0; k += 1
                    if prod <= 1.0 / target:
                        break
            if k == 0 or prod > 1.0 / target:
                continue
            if rfq:
                if k <= 4: hc = RFQ_HAIRCUT["1-4"]
                elif k <= 8: hc = RFQ_HAIRCUT["5-8"]
                elif k <= 12: hc = RFQ_HAIRCUT["9-12"]
                elif k <= 17: hc = RFQ_HAIRCUT["13-17"]
                elif k <= 24: hc = RFQ_HAIRCUT["18-24"]
                elif k <= 28: hc = RFQ_HAIRCUT["25-28"]
                else: hc = RFQ_HAIRCUT["29+"]
            else:
                hc = 0.0
            contracts = 1.0 / prod
            fee = float(fee_flat_dollar(prod))
            cost = 1.0 + fee
            payout = contracts * (1.0 - hc) * all_hit
            pnl = payout - 1.0 - fee
            rois.append(pnl / cost); surv.append(all_hit); ks.append(k); prods.append(prod)
            naive.append(hbar ** k)
        if not rois:
            return None
        rois = np.asarray(rois); surv = np.asarray(surv)
        return dict(target=target, rfq_haircut=bool(rfq), n_sim=int(len(rois)),
                    n_pool_legs=int(len(pool)), n_games=int(n_games),
                    mean_k=float(np.mean(ks)), mean_ticket_price=float(np.mean(prods)),
                    empirical_joint_survival=float(surv.mean()),
                    naive_independence_survival=float(np.mean(naive)),
                    survival_ratio_vs_naive=float(surv.mean() / max(np.mean(naive), 1e-12)),
                    roi=float(rois.mean()), ci95=[float(np.percentile(rois, 2.5)), float(np.percentile(rois, 97.5))],
                    p_roi_le0=float((np.sum(rois <= 0) + 1) / (len(rois) + 1)))

    ladder = []
    for target in [100, 250, 500, 1000]:
        for pname, pool in ladder_pools.items():
            for rfq in [False, True]:
                r = ladder_sim(pool, target, B=B_LADDER, seed=SEED + 3000 + target + (0 if not rfq else 17), rfq=rfq)
                if r:
                    r["pool"] = pname
                    ladder.append(r)
                    add_row(variant_id=f"LADDER|{target}X|{pname}|{'RFQ' if rfq else 'TAKER'}",
                            family="ladder_booster_simulation", tier="descriptive_ladder",
                            role="booster_ladder", n=r["n_sim"], n_dates=None, n_games=r["n_games"],
                            hit_rate=r["empirical_joint_survival"], mean_ask=r["mean_ticket_price"],
                            hit_minus_ask=None, roi=r["roi"], ci95_lo=r["ci95"][0], ci95_hi=r["ci95"][1],
                            p_value=r["p_roi_le0"], t_date_cluster=None, t_game_cluster=None,
                            q_bh_primary=None, q_bh_conservative=None, verdict="DESCRIPTIVE",
                            notes=f"mean_k={r['mean_k']:.1f} naive_surv={r['naive_independence_survival']:.4g} ratio={r['survival_ratio_vs_naive']:.3f}")

    # booster accounting per-leg
    booster = {}
    for cid in ["C01_HIGHALT_NO_CEILING_ALL", "C02_HIGHALT_NO_CEILING_93_97", "C07_HIGHALT_NO_CEILING_NHL"]:
        sub = subsets[cid]
        if len(sub):
            p = sub["ask"].to_numpy(float); y = sub["hit"].to_numpy(float)
            f = fee_flat_dollar(p)
            booster[cid] = dict(
                n=int(len(sub)), mean_ask=float(p.mean()), hit_rate=float(y.mean()),
                payout_multiplier_per_leg=float((1.0 / p).mean()),
                hit_over_ask=float(y.mean() / p.mean()),
                hit_times_1_over_ask=float((y / p).mean()),
                fee_per_dollar=float(f.mean()),
                roi_flat_dollar=float((((1.0 / p) * (y - p) - f).sum()) / ((1.0 + f).sum())),
                legs_for_1000x_at_mean_ask=float(math.log(1000.0) / math.log(1.0 / p.mean())),
                independent_hit_for_1000x_at_mean_hit=float(y.mean() ** (math.log(1000.0) / math.log(1.0 / p.mean()))),
            )

    # ---------------- maker fill-conditional diagnostic ----------------
    maker = dict(available=False)
    shadow_path = IN_DIR / "shadow_sim.parquet"
    ms_path = IN_DIR / "maker_fill_simulator.py"
    if shadow_path.exists() and ms_path.exists():
        try:
            spec = importlib.util.spec_from_file_location("maker_sim", str(ms_path))
            ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
            std = ms.standardize_shadow_cache(str(shadow_path))
            tot = std[std["series"].astype(str).str.contains("TOTAL", na=False)].copy()
            arms = []
            arm_defs = [
                ("SHADOW|NCAAB_TOTAL_NO|ASK90_97", (tot["sport"] == "NCAAB") & (tot["side"] == "no") & (tot["ask"] >= 0.90) & (tot["ask"] <= 0.97)),
                ("SHADOW|NCAAB_TOTAL_NO|ASK85_995", (tot["sport"] == "NCAAB") & (tot["side"] == "no") & (tot["ask"] >= 0.85) & (tot["ask"] < 0.995)),
                ("SHADOW|NCAAB_TOTAL_ALL|ASK90_97", (tot["sport"] == "NCAAB") & (tot["ask"] >= 0.90) & (tot["ask"] <= 0.97)),
                ("SHADOW|NCAAB_TOTAL_ALL|ALL", (tot["sport"] == "NCAAB")),
            ]
            for name, mask in arm_defs:
                sub = tot[mask].copy()
                if len(sub) == 0:
                    continue
                for variant, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                    if lcol not in sub.columns or fcol not in sub.columns:
                        continue
                    st = ms.cell_stats(sub, lcol, fcol, B=500, seed=SEED + 7000 + len(arms))
                    if st:
                        pt = st.get("point", {})
                        arms.append(dict(arm=name + "|" + variant, n=int(len(sub)),
                                         n_fill=pt.get("n_fill"), fill_rate=pt.get("fill_rate"),
                                         y_fill=pt.get("y_fill"), y_all=pt.get("y_all"),
                                         adverse_selection_vs_all=pt.get("adverse_vs_all"),
                                         fill_roi_ceil=pt.get("roi_fill_ceil"),
                                         point=pt, ci_gid=st.get("ci_gid"), ci_date=st.get("ci_date")))
                        add_row(variant_id=name + "|" + variant, family="maker_fill_diagnostic", tier="descriptive_maker",
                                role="maker_diag", n=int(len(sub)), n_dates=int(sub["slate_date"].nunique()),
                                n_games=int(sub["gid"].nunique()), hit_rate=pt.get("y_fill"),
                                mean_ask=float(sub["ask"].mean()), hit_minus_ask=float((sub["hit"] - sub["ask"]).mean()),
                                roi=pt.get("roi_fill_ceil"), ci95_lo=None, ci95_hi=None, p_value=None, t_date_cluster=None,
                                t_game_cluster=None, q_bh_primary=None, q_bh_conservative=None,
                                verdict="DESCRIPTIVE_MAKER",
                                notes=f"fill_rate={pt.get('fill_rate')} adverse_vs_all={pt.get('adverse_vs_all')}; diagnostic only, no maker claim")
            maker = dict(
                available=True, shadow_rows=int(len(std)), total_rows=int(len(tot)),
                ncaab_total_rows=int(len(tot)), n_dates=int(std["slate_date"].nunique()),
                prot_rows=int(std["series"].astype(str).str.endswith("PROT").sum()),
                maker_claim_allowed=False,
                note=("shadow_sim.parquet has 0 true *PROT rows and only 10 ET dates (<15), "
                      "NCAAB totals only; diagnostics are descriptive and no maker ROI/EDGE claim is made."),
                arms=arms,
            )
            log(f"maker diagnostic arms={len(arms)} total_rows={len(tot)}")
        except Exception as e:
            maker = dict(available=True, error=f"{type(e).__name__}: {e}", maker_claim_allowed=False)
            log(f"maker diagnostic error: {e}")

    # conservative BH over all ledger rows with finite p
    pv_all = [r.get("p_value") for r in ledger]
    q_all = bh_adjust(pv_all)
    for r, q in zip(ledger, q_all):
        r["q_bh_conservative"] = float(q) if q is not None and np.isfinite(q) else None
        if r["verdict"] == "NO EDGE" and r.get("n") is not None and r.get("n") >= 50:
            # conservative verdict update if q<=0.05 and roi>0 and t>=3 and ci_lo>0 (formal gate already applies)
            pass
    # gate summary
    cells_passing = [c["id"] for c in cells if c.get("passes_all")]
    gate = dict(cells_passing_all=int(len(cells_passing)), cells_passing_ids=cells_passing,
                bh_primary_hits=int(sum(1 for c in cells if c.get("q_bh_primary") is not None and c["q_bh_primary"] <= 0.05)),
                n_formal_cells=len(cells), n_ledger_rows=len(ledger),
                wf_folds=[dict(name=f, start=a, end=b) for f, a, b in folds],
                note="PASS requires a formal cell to clear positive real-fee EV, t_date>=3, BH q<=0.05, n>=50, 95% CI lower>0, AND blind_recompute PROMOTE_OK; no pre-Dec-03 quote data exists so all rules are static no-fit.")

    # primary preds CSV for frozen evaluator (C02)
    prim = subsets["C02_HIGHALT_NO_CEILING_93_97"].copy().sort_values(["slate_date", "ticker", "side"])
    pred = pd.DataFrame({
        "date": prim["slate_date"].astype(str),
        "outcome": prim["hit"].astype(int),
        "p_market": prim["ask"].astype(float),
        "p_model": prim["ask"].astype(float),
        "gid": prim["game_key"].astype(str),
        "ticker": prim["ticker"].astype(str),
        "series": prim["series"].astype(str),
        "sport": prim["sport"].astype(str),
        "side": prim["side"].astype(str),
        "ask": prim["ask"].astype(float),
        "spread": prim["spread"].astype(float),
        "line": prim["line"].astype(float),
        "main_line": prim["main_line"].astype(float),
        "line_gap": prim["line_gap"].astype(float),
        "split": "test",
    })
    pred.to_csv(OUT_DIR / "primary_preds.csv", index=False)

    result = dict(
        study=STUDY, generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        fixed_split=dict(train_max=TRAIN_MAX, test_min=TEST_MIN, test_max=MAX_DATE,
                         note="quote_time_log starts 2026-12-03; zero pre-cutoff quote rows; static no-fit cells"),
        coverage=coverage,
        formal_cells=cells,
        walk_forward=wf,
        calibration=calib,
        joint=dict(
            prot_vs_no_ceiling_all=prot_joint_all,
            prot_vs_no_ceiling_core=prot_joint_core,
            prot_date_corr=prot_date_corr,
            proxy_std_floor_vs_no_ceiling=proxy_joint,
            proxy_date_corr=proxy_date_corr,
            prot_band_rows=int(len(pband)), prot_band_dates=int(pband["date"].nunique()),
            prot_band_games=int(pband["game_key"].nunique()),
            overlap_games=int(len(overlap_keys)),
        ),
        booster=booster,
        ladder=ladder,
        maker=maker,
        gate=gate,
        ledger_rows=len(ledger),
    )
    with open(OUT_DIR / "result.json", "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2)
    pd.DataFrame(ledger).to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    log(f"DONE cells_passing={len(cells_passing)} ledger={len(ledger)}")
    print(json.dumps(sanitize(dict(
        coverage=coverage,
        cells=[{k: c.get(k) for k in ("id","n","n_dates","n_games","hit_rate","mean_ask","roi","ci95_date","p_date_two","t_date_cluster","q_bh_primary","passes_all")} for c in cells],
        gate=gate,
        joint_prot_all={k: prot_joint_all.get(k) for k in ("n_games","n_dates","p_prot_all_hit","p_ceil_all_hit","p_both_all_hit","independence_product","phi_coefficient","fisher_two_sided_p")},
        joint_prot_core={k: prot_joint_core.get(k) for k in ("n_games","n_dates","p_prot_all_hit","p_ceil_all_hit","p_both_all_hit","independence_product","phi_coefficient","fisher_two_sided_p")},
        joint_proxy={k: proxy_joint.get(k) for k in ("n_games","n_dates","p_prot_all_hit","p_ceil_all_hit","p_both_all_hit","independence_product","phi_coefficient","fisher_two_sided_p")},
        booster=booster,
        maker={k: maker.get(k) for k in ("available","shadow_rows","total_rows","n_dates","prot_rows","maker_claim_allowed","arms")},
    )), indent=2))

if __name__ == "__main__":
    main()

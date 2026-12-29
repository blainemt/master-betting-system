#!/usr/bin/env python3
"""XRES-039 main walk-forward audit: sequential rollover vs native Kalshi combos.

Reads cached panels in xres039_work/ (built from read-only derived files).
Writes xres039_work/audit_results.json and concise log.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "xres039_work")
SHADOW_SIM = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")

SEED = 20261225
K_LIST = [2, 3, 4, 6, 10]
S_PER_START = 8          # sampled leg combinations per start date/window
M_TOP = 3                # top-ranked legs per date/window
F_BANKROLL = 0.01        # bankroll fraction per ticket for log-wealth
F3_OOS_START = "2026-12-11"
SLIPS = [0.0, 0.01, 0.02]
LOCKS = [0.0, 0.25, 0.50]

TAKER_RATE = 0.07
MAKER_RATE = 0.0175


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return TAKER_RATE * p * (1.0 - p)


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return MAKER_RATE * p * (1.0 - p)


def taker_cost(p):
    p = np.clip(np.asarray(p, float), 1e-4, 0.999)
    return p * (1.0 + TAKER_RATE * (1.0 - p))


def maker_cost(p):
    p = np.clip(np.asarray(p, float), 1e-4, 0.999)
    return p * (1.0 + MAKER_RATE * (1.0 - p))


def load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------------------
# Sanctioned FBQ-400 maker simulator audit on shadow_sim.parquet
# ---------------------------------------------------------------------------
def run_shadow_audit():
    ms = load_maker_sim()
    sh = ms.standardize_shadow_cache(SHADOW_SIM)
    sh["spread_c"] = np.rint(sh["spread"].to_numpy(float) * 100.0).astype(int)
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    policies = [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]
    rows = []
    seed_i = 100
    for band, lo, hi in [("<15", 0.0, 0.15), ("15-40", 0.15, 0.40),
                         ("40-70", 0.40, 0.70), (">70", 0.70, 1.001),
                         ("ALL", 0.0, 1.001)]:
        b = sh[(sh["ask"] >= lo) & (sh["ask"] < hi)]
        for sname, smask in [("le2c", b["spread_c"] <= 2),
                             ("3c", b["spread_c"] == 3),
                             ("gt3c", b["spread_c"] >= 4),
                             ("all_spread", b["spread_c"] >= 0)]:
            d = b[smask]
            if len(d) == 0:
                continue
            for pol, Lc, Fc in policies:
                seed_i += 1
                st = ms.cell_stats(d, Lc, Fc, B=250, seed=seed_i, include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                cg = st.get("ci_gid", {}) or {}
                cd = st.get("ci_date", {}) or {}
                rows.append(dict(
                    band=band, spread=sname, policy=pol,
                    n=int(pt["n"]), n_fill=int(pt["n_fill"]),
                    n_games=int(pt.get("n_games") or 0), n_dates=int(pt.get("n_dates") or 0),
                    fill_rate=pt["fill_rate"], y_all=pt["y_all"], y_fill=pt["y_fill"],
                    adverse_vs_all_pp=(None if pt["adverse_vs_all"] is None else float(pt["adverse_vs_all"] * 100.0)),
                    adverse_vs_unfilled_pp=(None if pt["adverse_vs_unfilled"] is None else float(pt["adverse_vs_unfilled"] * 100.0)),
                    roi_fill_ceil=pt["roi_fill_ceil"],
                    roi_fill_ci_gid=cg.get("roi_fill_ceil"),
                    roi_fill_ci_date=cd.get("roi_fill_ceil"),
                ))
    out = {
        "cache_rows": int(len(sh)),
        "dates": sorted(sh["slate_date"].unique().tolist()),
        "n_dates": int(sh["slate_date"].nunique()),
        "audit": rows,
        "note": ("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                 "fbq404_work/shadow_sim.parquet; strict min ask <= L pre-tip; "
                 "maker fee 0.0175 ceil; shared input covers 10 ET dates (<15 gate)."),
    }
    log(f"shadow audit rows={len(rows)} cache={len(sh)} dates={out['n_dates']}")
    return out


# F3 exact strict fill / AS audit (same strict rule, real later snapshots)
def run_f3_maker_audit(f3):
    rows = []
    for band, lo, hi in [("<15", 0.0, 0.15), ("15-40", 0.15, 0.40),
                         ("40-70", 0.40, 0.70), (">70", 0.70, 1.001),
                         ("ALL", 0.0, 1.001)]:
        b = f3[(f3["ask"] >= lo) & (f3["ask"] < hi)]
        for sname, smask in [("le2c", b["spread_c"] <= 2),
                             ("3c", b["spread_c"] == 3),
                             ("gt3c", b["spread_c"] >= 4),
                             ("all_spread", b["spread_c"] >= 0)]:
            d = b[smask]
            if len(d) == 0:
                continue
            for pol, Lcol, Fcol in [("bid", "L_bid", "fill_bid"),
                                    ("bid1c", "L_1c", "fill_1c")]:
                L = d[Lcol].to_numpy(float)
                fill = d[Fcol].to_numpy(int).astype(bool)
                hit = d["hit"].to_numpy(float)
                n = len(d)
                nf = int(fill.sum())
                y_all = float(hit.mean())
                y_fill = float(hit[fill].mean()) if nf else None
                cost = maker_cost(L)
                r_fill = hit / cost - 1.0
                roi_fill = float(r_fill[fill].mean()) if nf else None
                roi_uncond = float((r_fill * fill).mean())
                rows.append(dict(
                    band=band, spread=sname, policy=pol,
                    n=int(n), n_fill=nf, fill_rate=float(nf / n),
                    y_all=y_all, y_fill=y_fill,
                    adverse_vs_all_pp=(None if y_fill is None else float((y_fill - y_all) * 100.0)),
                    adverse_vs_unfilled_pp=(None if y_fill is None or nf == n else
                                            float((y_fill - float(hit[~fill].mean())) * 100.0)),
                    roi_fill=roi_fill, roi_uncond=roi_uncond,
                ))
    log(f"F3 exact maker audit rows={len(rows)}")
    return rows


def build_hist_maker_params(shadow_audit):
    """Map (band, policy) -> fill_rate, adverse haircut clipped [0.81, 2.19] pp."""
    tab = {}
    rows = {(r["band"], r["spread"], r["policy"]): r for r in shadow_audit["audit"]}
    for pol in ("bid", "bid1c"):
        for band in ("<15", "15-40", "40-70", ">70"):
            r = rows.get((band, "all_spread", pol)) or rows.get(("ALL", "all_spread", pol))
            if r is None or r["n_fill"] < 3:
                r = rows.get(("ALL", "all_spread", pol))
            as_pp = r.get("adverse_vs_all_pp")
            if as_pp is None:
                as_pp = r.get("adverse_vs_unfilled_pp") or -1.5
            hc = float(np.clip(abs(float(as_pp)) / 100.0, 0.0081, 0.0219))
            fr = float(np.clip(r.get("fill_rate") or 0.05, 0.005, 0.60))
            tab[(band, pol)] = dict(fill_rate=fr, as_haircut=hc, source_row=r)
    return tab


# ---------------------------------------------------------------------------
# Ticket construction
# ---------------------------------------------------------------------------
def make_leg_block(df):
    """Standardize a selected leg DataFrame to arrays used by architectures."""
    return dict(
        ask=df["ask"].to_numpy(float),
        bid=df["bid"].to_numpy(float),
        L1c=df["L_1c"].to_numpy(float) if "L_1c" in df else np.minimum(df["bid"].to_numpy(float) + 0.01, df["ask"].to_numpy(float) - 0.01),
        opp_ask=df["opp_ask"].to_numpy(float),
        fair=df["fair"].to_numpy(float),
        model_p=df["model_p"].to_numpy(float),
        hit=df["hit"].to_numpy(float),
        fill_bid=df["fill_bid"].to_numpy(float) if "fill_bid" in df else np.zeros(len(df)),
        fill_1c=df["fill_1c"].to_numpy(float) if "fill_1c" in df else np.zeros(len(df)),
        ticker=df["ticker"].astype(str).to_numpy() if "ticker" in df else np.arange(len(df)).astype(str),
        gid=df["gid"].astype(str).to_numpy(),
        date=df["date"].astype(str).to_numpy() if "date" in df else df["slate_date"].astype(str).to_numpy(),
    )


def pad_tickets(ticket_leg_idx, leg_block):
    """Build padded [N,K] arrays from list of index arrays + leg_block arrays."""
    K = max(len(x) for x in ticket_leg_idx)
    N = len(ticket_leg_idx)
    out = {}
    keys = ["ask", "bid", "L1c", "opp_ask", "fair", "model_p", "hit",
            "fill_bid", "fill_1c"]
    for k in keys:
        arr = np.full((N, K), np.nan, dtype=float)
        for i, idx in enumerate(ticket_leg_idx):
            arr[i, :len(idx)] = leg_block[k][idx]
        out[k] = arr
    valid = np.zeros((N, K), dtype=bool)
    for i, idx in enumerate(ticket_leg_idx):
        valid[i, :len(idx)] = True
    out["valid"] = valid
    out["K"] = K
    return out


def build_hist_tickets(hist, k_list=K_LIST, s_per_start=S_PER_START):
    """Multi-day ladder sequential tickets from historical real-vig legs."""
    hist = hist.copy()
    hist["shrunk_fair"] = 0.9 * hist["fair"] + 0.05
    hist["date"] = hist["date"].astype(str)
    tickets = []
    rng = np.random.default_rng(SEED)
    for fold, oos_season in [("F1_hist_2024-25", "2024-25"), ("F2_hist_2025-26", "2025-26")]:
        fdf = hist[(hist["season"] == oos_season) & hist["model_p"].notna()].copy()
        for sport in ["NBA", "NFL", "NHL"]:
            sdf = fdf[fdf["sport"] == sport].copy()
            if len(sdf) == 0:
                continue
            dates = sorted(sdf["date"].unique().tolist())
            for pool in ["model", "baseline"]:
                # top-M legs per date for this pool
                per_date = {}
                for d, g in sdf.groupby("date"):
                    if pool == "model":
                        g2 = g.sort_values("edge_model", ascending=False)
                    else:
                        g2 = g.sort_values("shrunk_fair", ascending=False)
                    g2 = g2.drop_duplicates(["gid", "entity", "market", "line"]).copy()
                    if len(g2) == 0:
                        continue
                    g2["bid_approx"] = np.clip(g2["bid_approx"], 0.01, 0.99)
                    g2["L_1c"] = np.minimum(g2["bid_approx"] + 0.01, g2["ask"] - 0.01)
                    g2["opp_ask"] = np.clip(1.0 - g2["bid_approx"], 0.01, 0.99)
                    g2["fill_bid"] = 0.0
                    g2["fill_1c"] = 0.0
                    per_date[d] = g2.head(M_TOP).reset_index(drop=True)
                avail_dates = sorted(per_date.keys())
                for k in k_list:
                    if len(avail_dates) < k:
                        continue
                    for si in range(0, len(avail_dates) - k + 1):
                        dseq = avail_dates[si:si + k]
                        for rep in range(s_per_start):
                            chosen = []
                            for d in dseq:
                                g = per_date[d]
                                j = int(rng.integers(0, len(g)))
                                chosen.append(g.iloc[j])
                            tdf = pd.DataFrame(chosen).reset_index(drop=True)
                            tdf["_row"] = np.arange(len(tdf))
                            tickets.append(dict(
                                fold=fold, sport=sport, pool=pool, k=k,
                                cluster=f"{fold}|{sport}|{pool}|{k}|{dseq[0]}",
                                start=dseq[0], rep=rep,
                                legs=tdf[["ask", "bid_approx", "L_1c", "opp_ask",
                                          "fair", "model_p", "hit", "fill_bid",
                                          "fill_1c", "gid", "date"]].rename(
                                    columns={"bid_approx": "bid"}).to_dict("records"),
                            ))
    return tickets


def build_f3_tickets(f3, oos_start=F3_OOS_START, k_list=K_LIST, s_per_start=S_PER_START):
    """Same-day early->late + multi-day non-overlapping window tickets from F3 quotes."""
    f3 = f3.copy()
    f3["shrunk_fair"] = 0.9 * f3["devig_fair"] + 0.05
    f3["edge_model"] = f3["model_p_side"] - f3["devig_fair"]
    f3["date"] = f3["slate_date"].astype(str)
    f3["game_start_ts"] = pd.to_datetime(f3["game_start"], utc=True)
    tickets = []
    rng = np.random.default_rng(SEED + 1)
    # all F3 tickets flagged OOS only if date >= oos_start; train dates built separately for diagnostics
    for split, dlo, dhi in [("F3_kalshi_Dec2026_OOS", oos_start, "9999-12-31"),
                            ("F3_train_Dec03_10", "2000-01-01", "2026-12-10")]:
        sf = f3[(f3["date"] >= dlo) & (f3["date"] <= dhi)].copy()
        for sport in ["NBA", "NHL"]:
            sdf = sf[sf["sport"] == sport].copy()
            if len(sdf) == 0:
                continue
            for pool in ["model", "baseline"]:
                pdf = sdf.copy()
                if pool == "model":
                    pdf = pdf[pdf["model_p_side"].notna()].copy()
                    pdf = pdf.sort_values("edge_model", ascending=False)
                else:
                    pdf = pdf.sort_values("shrunk_fair", ascending=False)
                # take top-20% per (sport,date) pool, dedupe paired sides by ticker
                keep_idx = []
                for d, g in pdf.groupby("date", sort=False):
                    n_take = max(1, int(math.ceil(0.20 * len(g))))
                    g2 = g.head(n_take).drop_duplicates("ticker", keep="first")
                    keep_idx.extend(g2.index.tolist())
                pdf = pdf.loc[keep_idx].copy()
                # build non-overlapping windows per date (min 150 min start separation)
                win_rows = []
                for d, g in pdf.groupby("date", sort=True):
                    starts = sorted(g["game_start_ts"].unique().tolist())
                    open_t = None
                    cur_w = -1
                    assign = {}
                    for t in starts:
                        if open_t is None or (t - open_t) >= pd.Timedelta(minutes=150):
                            open_t = t
                            cur_w += 1
                        assign[t] = cur_w
                    g = g.copy()
                    g["win_idx"] = g["game_start_ts"].map(assign)
                    for wi, gg in g.groupby("win_idx"):
                        win_rows.append((f"{d}#{wi}", gg))
                win_rows.sort(key=lambda x: x[0])
                # top-M legs per window ranked by pool score
                win_legs = []
                for wid, gg in win_rows:
                    gg2 = gg.sort_values("edge_model" if pool == "model" else "shrunk_fair",
                                         ascending=False).head(M_TOP).reset_index(drop=True)
                    if len(gg2) > 0:
                        win_legs.append((wid, gg2))
                if len(win_legs) == 0:
                    continue
                for k in k_list:
                    if len(win_legs) < k:
                        continue
                    for si in range(0, len(win_legs) - k + 1):
                        wseq = win_legs[si:si + k]
                        for rep in range(s_per_start):
                            chosen = []
                            for wid, g in wseq:
                                j = int(rng.integers(0, len(g)))
                                chosen.append(g.iloc[j])
                            tdf = pd.DataFrame(chosen).reset_index(drop=True)
                            tickets.append(dict(
                                fold=split, sport=sport, pool=pool, k=k,
                                cluster=f"{split}|{sport}|{pool}|{k}|{wseq[0][0]}",
                                start=wseq[0][0], rep=rep,
                                legs=tdf[["ask", "bid", "L_1c", "opp_ask",
                                          "devig_fair", "model_p_side", "hit",
                                          "fill_bid", "fill_1c", "ticker", "gid",
                                          "date", "spread_c", "L_bid"]].rename(
                                    columns={"devig_fair": "fair",
                                             "model_p_side": "model_p"}).to_dict("records"),
                            ))
    return tickets


# ---------------------------------------------------------------------------
# Statistical helpers
# ---------------------------------------------------------------------------
def cluster_stats(vals, clusters, B=200, seed=0):
    vals = np.asarray(vals, float)
    n = len(vals)
    if n == 0:
        return dict(n=0, mean=None, t=None, ci=[None, None], p_one=None)
    mean = float(vals.mean())
    df = pd.DataFrame({"v": vals, "c": np.asarray(clusters).astype(str)})
    g = df.groupby("c", sort=False)["v"].agg(["sum", "size"])
    G = len(g)
    tstat = None
    if G > 1:
        R = g["sum"].to_numpy(float)
        N = g["size"].to_numpy(float)
        tot = N.sum()
        var = (G / (G - 1.0)) * np.sum((R - mean * N) ** 2) / (tot ** 2)
        se = math.sqrt(max(var, 0.0))
        if se > 0:
            tstat = float(mean / se)
    rng = np.random.default_rng(seed)
    if G >= 2:
        idx = rng.integers(0, G, size=(B, G))
        Rb = R[idx].sum(1)
        Nb = N[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            boot = np.where(Nb > 0, Rb / Nb, np.nan)
        ci = [float(np.nanpercentile(boot, 2.5)), float(np.nanpercentile(boot, 97.5))]
        p_one = float((np.sum(boot <= 0.0) + 1.0) / (len(boot) + 1.0))
        p_two = float(min(1.0, 2.0 * min(p_one, 1.0 - p_one + 1.0 / (B + 1))))
    else:
        ci = [mean, mean]
        p_one = None
        p_two = None
    return dict(n=int(n), n_clusters=int(G), mean=mean, t=tstat, ci=ci,
                p_one=p_one, p_two=p_two)


def bankroll(roi, order_idx, f=F_BANKROLL):
    roi = np.asarray(roi, float)[order_idx]
    mult = 1.0 + f * roi
    if np.any(mult <= 0):
        mult = np.maximum(mult, 1e-12)
    logs = np.log(mult)
    cum = np.cumprod(mult)
    peak = np.maximum.accumulate(np.concatenate([[1.0], cum]))[1:]
    dd = float(np.max(1.0 - cum / peak)) if len(cum) else None
    return dict(mean_log=float(logs.mean()), total_log=float(logs.sum()),
                geo_per_ticket=float(np.exp(logs.mean()) - 1.0),
                max_dd=dd, final_mult=float(cum[-1]) if len(cum) else None)


# ---------------------------------------------------------------------------
# Architecture evaluator on padded ticket arrays
# ---------------------------------------------------------------------------
def evaluate_tickets(tick_arr, meta, H_curve, hist_maker_params,
                     fold_kind, msim_audit=None):
    """Return dict of architecture arrays (roi per ticket) and diagnostics."""
    v = tick_arr["valid"]
    K = tick_arr["K"]
    hit = np.where(v, tick_arr["hit"], 1.0)
    hit_all = np.prod(hit, axis=1)
    ask = tick_arr["ask"]
    bid = tick_arr["bid"]
    L1c = tick_arr["L1c"]
    opp = tick_arr["opp_ask"]
    fair = tick_arr["fair"]
    fb = tick_arr["fill_bid"]
    f1 = tick_arr["fill_1c"]
    kvec = v.sum(axis=1).astype(float)
    pool_code = 0 if meta["pool"] == "model" else 1
    rng = np.random.default_rng(SEED + int(meta["k"]) * 17 + pool_code)

    def band_of(a):
        return np.where(a < 0.15, "<15", np.where(a < 0.40, "15-40",
                       np.where(a < 0.70, "40-70", ">70")))

    Hk = np.maximum(1.0, np.exp(H_curve["coef_intercept"] + H_curve["coef_log_k"] * np.log(kvec)))

    res = {}

    # ---- A_native: Kalshi RFQ combo ----
    # Stress applies the same +1c/+2c leg price move to every leg ask before taking the product.
    prod_ask = np.prod(np.where(v, ask, 1.0), axis=1)
    for tag, slip in [("base", 0.0), ("slip1", 0.01), ("slip2", 0.02)]:
        prod_s = np.prod(np.where(v, np.clip(ask + slip, 1e-4, 0.999), 1.0), axis=1)
        P = np.clip(prod_s * Hk, 1e-6, 0.999)
        c = taker_cost(P)
        res[f"A_native_{tag}"] = np.where(hit_all > 0.5, 1.0 / c - 1.0, -1.0)
        res[f"A_native_{tag}_cost"] = c
    # single-book parlay all-in cost = product of leg asks (book vig in asks)
    for tag, slip in [("base", 0.0), ("slip1", 0.01), ("slip2", 0.02)]:
        prod_s = np.prod(np.where(v, np.clip(ask + slip, 1e-4, 0.999), 1.0), axis=1)
        c_book = np.clip(prod_s, 1e-6, 0.999)
        res[f"A_book_{tag}"] = np.where(hit_all > 0.5, 1.0 / c_book - 1.0, -1.0)
    res["A_book"] = res["A_book_base"]

    # ---- B_taker: sequential rollover taker ----
    for tag, slip in [("base", 0.0), ("slip1", 0.01), ("slip2", 0.02)]:
        p = np.clip(ask + slip, 1e-4, 0.999)
        c = np.prod(np.where(v, taker_cost(p), 1.0), axis=1)
        res[f"B_taker_{tag}"] = np.where(hit_all > 0.5, 1.0 / c - 1.0, -1.0)
        res[f"B_taker_{tag}_cost"] = c
        if tag == "base":
            # expected legs executed (early kill)
            surv = np.cumprod(np.where(v, fair, 1.0), axis=1)  # ~prob reach leg
            # approximate early-kill: executed leg prob = P(previous legs hit)
            exe = np.concatenate([np.ones((len(v), 1)), surv[:, :-1]], axis=1)
            exe = np.where(v, exe, 0.0)
            res["B_expected_legs_executed"] = exe.sum(axis=1)

    # ---- D: early profit-lock on taker base ----
    if K >= 2:
        p = np.clip(ask, 1e-4, 0.999)
        leg_cost = np.where(v, taker_cost(p), 1.0)
        # cost of first k-1 legs and full k
        cost_all = np.prod(leg_cost, axis=1)
        # last valid leg index per ticket
        last_idx = np.argmax(v[:, ::-1], axis=1)
        last_idx = (K - 1) - last_idx
        rows_i = np.arange(len(v))
        # cost of legs before last
        mask_before = v.copy()
        mask_before[rows_i, last_idx] = False
        cost_before = np.prod(np.where(mask_before, leg_cost, 1.0), axis=1)
        M_before = 1.0 / cost_before
        hit_before = np.prod(np.where(mask_before, hit, 1.0), axis=1)
        hit_last = hit[rows_i, last_idx]
        cost_last = leg_cost[rows_i, last_idx]
        opp_last = opp[rows_i, last_idx]
        opp_cost = taker_cost(np.clip(opp_last, 1e-4, 0.999))
        g_lock = np.maximum(0.0, 1.0 - opp_cost)
        for h in LOCKS:
            final = np.where(
                hit_before > 0.5,
                M_before * (h * g_lock + (1.0 - h) * np.where(hit_last > 0.5, 1.0 / cost_last, 0.0)),
                0.0,
            )
            res[f"D_lock_{int(round(h*100))}"] = final - 1.0

    # ---- C_maker: sequential rollover maker ----
    # Maker params: F3 uses exact realized fills/outcomes; historical uses simulator bands.
    if fold_kind == "f3":
        for pol, Lcol, Fcol in [("bid", bid, fb), ("bid1c", L1c, f1)]:
            L = np.where(v, Lcol, np.nan)
            fill = np.where(v, Fcol, 0.0)
            all_fill = (np.prod(fill, axis=1) > 0.5)
            for tag, drift in [("base", 0.0), ("drift1", 0.01), ("drift2", 0.02)]:
                Ld = np.clip(L + drift, 1e-4, 0.999)
                c = np.prod(np.where(v, maker_cost(Ld), 1.0), axis=1)
                r_fill = np.where(hit_all > 0.5, 1.0 / c - 1.0, -1.0)
                roi_uncond = np.where(all_fill, r_fill, 0.0)
                res[f"C_maker_{pol}_{tag}"] = roi_uncond
                res[f"C_maker_{pol}_{tag}_fillcond"] = np.where(all_fill, r_fill, np.nan)
                res[f"C_maker_{pol}_{tag}_fillrate"] = float(all_fill.mean())
    else:
        for pol, Lcol, Fcol in [("bid", bid, None), ("bid1c", L1c, None)]:
            L = np.where(v, Lcol, np.nan)
            # band fill prob and AS haircut from sanctioned shadow audit
            fmat = np.zeros_like(L)
            hcmat = np.zeros_like(L)
            bnd = band_of(np.where(v, ask, 0.5))
            for band_name in ["<15", "15-40", "40-70", ">70"]:
                p = hist_maker_params.get((band_name, pol)) or hist_maker_params.get(("ALL", pol))
                m = (bnd == band_name) & v
                fmat[m] = p["fill_rate"]
                hcmat[m] = p["as_haircut"]
            # fill-conditional win prob = fair - AS haircut (clipped)
            qmat = np.clip(np.where(v, fair - hcmat, 0.5), 0.001, 0.999)
            # sample fills and outcomes with fixed seed
            fill_draw = (rng.random(L.shape) < fmat) & v
            all_fill = (np.prod(np.where(v, fill_draw.astype(float), 1.0), axis=1) > 0.5)
            hit_draw = (rng.random(L.shape) < qmat) & v
            hit_all_draw = np.prod(np.where(v, hit_draw.astype(float), 1.0), axis=1)
            for tag, drift in [("base", 0.0), ("drift1", 0.01), ("drift2", 0.02)]:
                Ld = np.clip(L + drift, 1e-4, 0.999)
                c = np.prod(np.where(v, maker_cost(Ld), 1.0), axis=1)
                r_fill = np.where(hit_all_draw > 0.5, 1.0 / c - 1.0, -1.0)
                res[f"C_maker_{pol}_{tag}"] = np.where(all_fill, r_fill, 0.0)
                res[f"C_maker_{pol}_{tag}_fillcond"] = np.where(all_fill, r_fill, np.nan)
                res[f"C_maker_{pol}_{tag}_fillrate_prob"] = float(np.prod(np.where(v, fmat, 1.0), axis=1).mean())
                res[f"C_maker_{pol}_{tag}_expected_roi"] = float(np.mean(
                    np.prod(np.where(v, fmat, 1.0), axis=1) *
                    (np.prod(qmat, axis=1) / c - 1.0)))
    return res


def summarize_arch(arch_roi, clusters, order_idx, k, fold, sport, pool):
    out = {}
    for name, roi in arch_roi.items():
        if name.endswith("_fillcond") or name.endswith("_fillrate") or name.endswith("_fillrate_prob") or name.endswith("_expected_roi") or name.endswith("_cost"):
            continue
        roi = np.asarray(roi, float)
        if np.all(~np.isfinite(roi)):
            continue
        st = cluster_stats(roi, clusters, B=200, seed=SEED + k)
        br = bankroll(roi, order_idx, F_BANKROLL)
        out[name] = dict(
            n=st["n"], n_clusters=st["n_clusters"],
            mean_roi=st["mean"], t_cluster=st["t"], ci_date=st["ci"],
            p_one=st["p_one"],
            hit_rate=float((roi > -1.0 + 1e-12).mean()) if name.startswith(("A_", "B_", "C_")) else None,
            mean_log=br["mean_log"], total_log=br["total_log"],
            geo_per_ticket=br["geo_per_ticket"], max_dd=br["max_dd"],
            final_mult=br["final_mult"],
        )
        if "_fillrate" in name or name in ("C_maker_bid_base", "C_maker_bid1c_base"):
            pass
    # include maker fill rates separately
    for pol in ("bid", "bid1c"):
        key = f"C_maker_{pol}_base_fillrate"
        if key in arch_roi:
            out[f"maker_{pol}_all_fill_rate"] = float(arch_roi[key])
        key2 = f"C_maker_{pol}_base_fillrate_prob"
        if key2 in arch_roi:
            out[f"maker_{pol}_all_fill_rate_prob"] = float(arch_roi[key2])
        key3 = f"C_maker_{pol}_base_expected_roi"
        if key3 in arch_roi:
            out[f"maker_{pol}_expected_roi"] = float(arch_roi[key3])
    if "B_expected_legs_executed" in arch_roi:
        out["B_expected_legs_executed_mean"] = float(np.mean(arch_roi["B_expected_legs_executed"]))
    return out


def paired_delta(a, b, clusters, B=200, seed=0):
    """Delta stats for a - b (paired ticket-level), cluster-robust."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() == 0:
        return dict(n=0, mean=None, t=None, ci=[None, None], p_one=None)
    st = cluster_stats(a[m] - b[m], np.asarray(clusters)[m], B=B, seed=seed)
    return st


def main():
    log("loading cached panels")
    f3 = pd.read_parquet(os.path.join(WORK, "f3_entries.parquet"))
    hist = pd.read_parquet(os.path.join(WORK, "hist_legs.parquet"))
    with open(os.path.join(WORK, "native_h_fit.json")) as fh:
        H_curve = json.load(fh)
    log(f"F3 entries={len(f3):,} hist legs={len(hist):,}")

    log("running sanctioned FBQ-400 maker simulator audit on shadow_sim.parquet")
    shadow_audit = run_shadow_audit()
    f3_audit = run_f3_maker_audit(f3)
    hist_maker_params = build_hist_maker_params(shadow_audit)
    log("hist maker params: " + json.dumps(
        {f"{b}|{p}": {"fr": round(v["fill_rate"], 4), "hc": round(v["as_haircut"], 4)}
         for (b, p), v in hist_maker_params.items() if p == "bid"}))

    # panel coverage diagnostics
    f3_cov = dict(
        raw_entries=int(len(f3)),
        tickers=int(f3["ticker"].nunique()),
        dates=int(f3["slate_date"].nunique()),
        date_min=str(f3["slate_date"].min()),
        date_max=str(f3["slate_date"].max()),
        sports={k: int(v) for k, v in f3["sport"].value_counts().items()},
        spread_bands={str(k): int(v) for k, v in pd.cut(
            f3["spread_c"], [-1, 2, 3, 5, 15], labels=["<=2c", "3c", "4-5c", "6-15c"]
        ).value_counts().items()},
        f3_oos_start=F3_OOS_START,
        f3_oos_dates=int(f3.loc[f3["slate_date"] >= F3_OOS_START, "slate_date"].nunique()),
    )
    log("F3 coverage: " + json.dumps(f3_cov))
    hist_cov = {
        "realvig_rows": int(len(hist)),
        "sports": sorted(hist["sport"].unique().tolist()),
        "seasons": sorted(hist["season"].unique().tolist()),
        "dates": int(hist["date"].nunique()),
        "banned_translated_rows": "excluded (price_source<>translated_main_fair)",
    }

    # Build tickets
    log("building historical multi-day ladder tickets")
    hist_tickets = build_hist_tickets(hist)
    log(f"hist tickets={len(hist_tickets):,}")
    log("building F3 timestamped non-overlap window tickets")
    f3_tickets = build_f3_tickets(f3)
    log(f"F3 tickets={len(f3_tickets):,}")

    all_cells = []
    delta_cells = []
    leg_pool_diag = []
    ticket_store = {}

    def process_tickets(tickets, fold_kind):
        # group ticket list by (fold,sport,pool,k)
        groups = {}
        for t in tickets:
            groups.setdefault((t["fold"], t["sport"], t["pool"], t["k"]), []).append(t)
        for key, tlist in sorted(groups.items()):
            fold, sport, pool, k = key
            if len(tlist) == 0:
                continue
            leg_rows = []
            for t in tlist:
                for lg in t["legs"]:
                    leg_rows.append(lg)
            ldf = pd.DataFrame(leg_rows)
            leg_block = make_leg_block(ldf)
            # map each ticket legs to row indices (contiguous)
            ticket_idx = []
            pos = 0
            for t in tlist:
                nleg = len(t["legs"])
                ticket_idx.append(np.arange(pos, pos + nleg))
                pos += nleg
            arr = pad_tickets(ticket_idx, leg_block)
            meta = dict(fold=fold, sport=sport, pool=pool, k=k)
            arch = evaluate_tickets(arr, meta, H_curve, hist_maker_params, fold_kind)
            clusters = np.array([t["cluster"] for t in tlist])
            # chronological order for drawdown
            starts = np.array([str(t["start"]) for t in tlist])
            order_idx = np.argsort(starts, kind="stable")
            summ = summarize_arch(arch, clusters, order_idx, k, fold, sport, pool)
            cell = dict(fold=fold, sport=sport, pool=pool, k=k, n_tickets=len(tlist), arch=summ)
            all_cells.append(cell)
            # keep ticket-level ROI arrays for pooled fold aggregates
            for aname, arr_roi in arch.items():
                if aname.endswith(("_fillcond", "_fillrate", "_fillrate_prob", "_expected_roi", "_cost")):
                    continue
                if aname in ("B_expected_legs_executed",):
                    continue
                ticket_store.setdefault((fold, pool, k, aname), []).append(
                    (np.asarray(arr_roi, float), clusters, starts))
            # paired deltas vs A_native / A_book for gate
            pairs = [
                ("B_taker_slip1", "A_native_base"),
                ("B_taker_slip2", "A_native_base"),
                ("B_taker_slip1", "A_native_slip1"),
                ("B_taker_slip2", "A_native_slip2"),
                ("B_taker_base", "A_native_base"),
                ("C_maker_bid_drift1", "A_native_base"),
                ("C_maker_bid_drift2", "A_native_base"),
                ("C_maker_bid1c_drift1", "A_native_base"),
                ("C_maker_bid1c_drift2", "A_native_base"),
                ("C_maker_bid_base", "A_native_base"),
                ("C_maker_bid1c_base", "A_native_base"),
                ("D_lock_25", "B_taker_base"),
                ("D_lock_50", "B_taker_base"),
                ("D_lock_25", "A_native_base"),
                ("D_lock_50", "A_native_base"),
                ("B_taker_base", "A_book_base"),
                ("B_taker_slip1", "A_book_slip1"),
                ("B_taker_slip2", "A_book_slip2"),
                ("C_maker_bid_base", "A_book_base"),
                ("C_maker_bid_drift2", "A_book_slip2"),
            ]
            for a, b in pairs:
                if a not in arch or b not in arch:
                    continue
                st = paired_delta(arch[a], arch[b], clusters, B=200, seed=SEED + k)
                # log-wealth delta: paired log(1+f*ra)-log(1+f*rb)
                ra = np.asarray(arch[a], float)
                rb = np.asarray(arch[b], float)
                m = np.isfinite(ra) & np.isfinite(rb)
                la = np.log(np.maximum(1.0 + F_BANKROLL * ra[m], 1e-12))
                lb = np.log(np.maximum(1.0 + F_BANKROLL * rb[m], 1e-12))
                st_log = cluster_stats(la - lb, np.asarray(clusters)[m], B=200, seed=SEED + 1000 + k)
                delta_cells.append(dict(
                    fold=fold, sport=sport, pool=pool, k=k, a=a, b=b,
                    delta_roi=st["mean"], t_roi=st["t"], ci_roi=st["ci"], p_one=st["p_one"],
                    delta_log=st_log["mean"], t_log=st_log["t"], ci_log=st_log["ci"],
                    n=st["n"],
                ))
            log(f"cell {fold}|{sport}|{pool}|k={k} n={len(tlist)} B_roi={summ.get('B_taker_base',{}).get('mean_roi')} "
                f"A_roi={summ.get('A_native_base',{}).get('mean_roi')}")

    # Leg-level pool diagnostics (model vs baseline leg performance)
    log("leg-level pool diagnostics")
    for fold, season in [("F1_hist_2024-25", "2024-25"), ("F2_hist_2025-26", "2025-26")]:
        hfd = hist[(hist["season"] == season) & hist["model_p"].notna()].copy()
        hfd["shrunk_fair"] = 0.9 * hfd["fair"] + 0.05
        for sport in ["NBA", "NFL", "NHL"]:
            sdf = hfd[hfd["sport"] == sport]
            for pool in ["model", "baseline"]:
                picks = []
                for d, g in sdf.groupby("date"):
                    g2 = g.sort_values("edge_model" if pool == "model" else "shrunk_fair",
                                       ascending=False)
                    g2 = g2.drop_duplicates(["gid", "entity", "market", "line"])
                    n_take = max(1, int(math.ceil(0.20 * len(g2))))
                    picks.append(g2.head(n_take))
                if not picks:
                    continue
                sel = pd.concat(picks)
                cost = taker_cost(sel["ask"].to_numpy(float))
                roi = sel["hit"].to_numpy(float) / cost - 1.0
                leg_pool_diag.append(dict(
                    fold=fold, sport=sport, pool=pool, n_legs=int(len(sel)),
                    hit=float(sel["hit"].mean()), fair_mean=float(sel["fair"].mean()),
                    model_p_mean=float(sel["model_p"].mean()),
                    edge_mean=float((sel["model_p"] - sel["fair"]).mean()),
                    taker_roi=float(roi.mean()),
                    brier_model=float(np.mean((sel["model_p"] - sel["hit"]) ** 2)),
                    brier_fair=float(np.mean((sel["fair"] - sel["hit"]) ** 2)),
                ))
    # F3 leg pool diagnostics
    f3o = f3[f3["slate_date"] >= F3_OOS_START].copy()
    f3o["shrunk_fair"] = 0.9 * f3o["devig_fair"] + 0.05
    f3o["edge_model"] = f3o["model_p_side"] - f3o["devig_fair"]
    for sport in ["NBA", "NHL"]:
        sdf = f3o[f3o["sport"] == sport]
        for pool in ["model", "baseline"]:
            pdf = sdf[sdf["model_p_side"].notna()] if pool == "model" else sdf
            picks = []
            for d, g in pdf.groupby("slate_date"):
                g2 = g.sort_values("edge_model" if pool == "model" else "shrunk_fair",
                                   ascending=False).drop_duplicates("ticker")
                n_take = max(1, int(math.ceil(0.20 * len(g2))))
                picks.append(g2.head(n_take))
            if not picks:
                continue
            sel = pd.concat(picks)
            cost = taker_cost(sel["ask"].to_numpy(float))
            roi = sel["hit"].to_numpy(float) / cost - 1.0
            leg_pool_diag.append(dict(
                fold="F3_kalshi_Dec2026_OOS", sport=sport, pool=pool,
                n_legs=int(len(sel)), hit=float(sel["hit"].mean()),
                fair_mean=float(sel["devig_fair"].mean()),
                model_p_mean=float(sel["model_p_side"].mean()) if sel["model_p_side"].notna().any() else None,
                edge_mean=float((sel["model_p_side"] - sel["devig_fair"]).mean()) if sel["model_p_side"].notna().any() else None,
                taker_roi=float(roi.mean()),
                brier_model=None if not sel["model_p_side"].notna().any() else float(np.mean((sel["model_p_side"] - sel["hit"]) ** 2)),
                brier_fair=float(np.mean((sel["devig_fair"] - sel["hit"]) ** 2)),
            ))

    process_tickets(hist_tickets, "hist")
    process_tickets(f3_tickets, "f3")

    # ------------------------------------------------------------------
    # Aggregate pooled fold metrics (all sports pooled per fold/pool/k)
    # ------------------------------------------------------------------
    log("aggregating pooled fold metrics")
    pooled_cells = []
    pooled_arch_arrays = {}
    for (fold, pool, k, aname), parts in sorted(ticket_store.items()):
        roi = np.concatenate([p[0] for p in parts])
        cl = np.concatenate([p[1] for p in parts])
        st = np.concatenate([p[2] for p in parts])
        order_idx = np.argsort(st, kind="stable")
        pooled_arch_arrays[(fold, pool, k, aname)] = (roi, cl, st)
        stt = cluster_stats(roi, cl, B=200, seed=SEED + k)
        br = bankroll(roi, order_idx, F_BANKROLL)
        pooled_cells.append(dict(
            fold=fold, pool=pool, k=k, arch=aname,
            n=stt["n"], n_clusters=stt["n_clusters"],
            mean_roi=stt["mean"], t_cluster=stt["t"], ci_date=stt["ci"],
            p_one=stt["p_one"], mean_log=br["mean_log"],
            geo_per_ticket=br["geo_per_ticket"], max_dd=br["max_dd"],
            final_mult=br["final_mult"],
        ))
    # pooled paired deltas per fold/pool/k
    gate_pairs = [("B_taker_slip1", "A_native_base"),
                  ("B_taker_slip2", "A_native_base"),
                  ("B_taker_slip1", "A_native_slip1"),
                  ("B_taker_slip2", "A_native_slip2"),
                  ("B_taker_base", "A_native_base"),
                  ("C_maker_bid_base", "A_native_base"),
                  ("C_maker_bid_drift1", "A_native_base"),
                  ("C_maker_bid_drift2", "A_native_base"),
                  ("C_maker_bid1c_base", "A_native_base"),
                  ("C_maker_bid1c_drift1", "A_native_base"),
                  ("C_maker_bid1c_drift2", "A_native_base"),
                  ("D_lock_25", "A_native_base"),
                  ("D_lock_50", "A_native_base"),
                  ("D_lock_25", "B_taker_base"),
                  ("D_lock_50", "B_taker_base"),
                  ("B_taker_base", "A_book_base"),
                  ("B_taker_slip1", "A_book_slip1"),
                  ("B_taker_slip2", "A_book_slip2"),
                  ("C_maker_bid_base", "A_book_base"),
                  ("C_maker_bid_drift2", "A_book_slip2")]
    pooled_deltas = []
    for fold in sorted({kk[0] for kk in pooled_arch_arrays}):
        for pool in ["model", "baseline"]:
            for k in K_LIST:
                for a, b in gate_pairs:
                    ka = (fold, pool, k, a)
                    kb = (fold, pool, k, b)
                    if ka not in pooled_arch_arrays or kb not in pooled_arch_arrays:
                        continue
                    ra, cl, st = pooled_arch_arrays[ka]
                    rb, _, _ = pooled_arch_arrays[kb]
                    stt = paired_delta(ra, rb, cl, B=200, seed=SEED + k)
                    la = np.log(np.maximum(1.0 + F_BANKROLL * ra, 1e-12))
                    lb = np.log(np.maximum(1.0 + F_BANKROLL * rb, 1e-12))
                    stl = cluster_stats(la - lb, cl, B=200, seed=SEED + 1000 + k)
                    pooled_deltas.append(dict(
                        fold=fold, pool=pool, k=k, a=a, b=b,
                        n=stt["n"], delta_roi=stt["mean"], t_roi=stt["t"],
                        ci_roi=stt["ci"], p_one=stt["p_one"],
                        delta_log=stl["mean"], t_log=stl["t"], ci_log=stl["ci"],
                    ))

    # ------------------------------------------------------------------
    # Gate checks
    # ------------------------------------------------------------------
    log("aggregating pooled fold metrics & gate")
    cells_df = []
    for c in all_cells:
        for aname, m in c["arch"].items():
            if not isinstance(m, dict) or "mean_roi" not in m:
                continue
            cells_df.append(dict(
                fold=c["fold"], sport=c["sport"], pool=c["pool"], k=c["k"],
                n_tickets=c["n_tickets"], arch=aname,
                mean_roi=m["mean_roi"], t_cluster=m["t_cluster"],
                ci_lo=m["ci_date"][0], ci_hi=m["ci_date"][1],
                mean_log=m["mean_log"], max_dd=m["max_dd"],
                geo_per_ticket=m["geo_per_ticket"],
            ))
    cells_df = pd.DataFrame(cells_df)

    # pooled across sports per fold/pool/k/arch (ticket-weighted; recompute from cells via delta later)
    # Gate checks on delta_cells:
    gate = {}
    FOLDS = ("F1_hist_2024-25", "F2_hist_2025-26", "F3_kalshi_Dec2026_OOS")
    def gate_for(arch_a, arch_b, pools=("model",), folds=FOLDS):
        d = [x for x in pooled_deltas if x["a"] == arch_a and x["b"] == arch_b and x["pool"] in pools and x["fold"] in folds]
        absd = [x for x in pooled_cells if x["arch"] == arch_a and x["pool"] in pools and x["fold"] in folds]
        by_fold = {}
        all_pass = True
        for f in folds:
            sub = [x for x in d if x["fold"] == f]
            asub = [x for x in absd if x["fold"] == f]
            if not sub:
                by_fold[f] = dict(present=False, fold_pass=False)
                all_pass = False
                continue
            all_roi_pos = all((x["delta_roi"] is not None and x["delta_roi"] > 0) for x in sub)
            all_log_pos = all((x["delta_log"] is not None and x["delta_log"] > 0) for x in sub)
            all_t_ge2 = all((x["t_roi"] is not None and x["t_roi"] >= 2.0) for x in sub)
            abs_pos = all((x["mean_roi"] is not None and x["mean_roi"] > 0) for x in asub)
            abs_t_ge2 = all((x["t_cluster"] is not None and x["t_cluster"] >= 2.0) for x in asub)
            abs_log_pos = all((x["mean_log"] is not None and x["mean_log"] > 0) for x in asub)
            fold_pass = all_roi_pos and all_log_pos and all_t_ge2 and abs_pos and abs_t_ge2 and abs_log_pos
            all_pass = all_pass and fold_pass
            by_fold[f] = dict(
                present=True,
                all_k_delta_roi_pos=all_roi_pos,
                all_k_delta_log_pos=all_log_pos,
                all_k_delta_t_ge2=all_t_ge2,
                all_k_absolute_roi_pos=abs_pos,
                all_k_absolute_log_pos=abs_log_pos,
                all_k_absolute_t_ge2=abs_t_ge2,
                fold_pass=fold_pass,
                min_delta_roi=min((x["delta_roi"] for x in sub if x["delta_roi"] is not None), default=None),
                max_delta_roi=max((x["delta_roi"] for x in sub if x["delta_roi"] is not None), default=None),
                min_delta_t=min((x["t_roi"] for x in sub if x["t_roi"] is not None), default=None),
                max_delta_t=max((x["t_roi"] for x in sub if x["t_roi"] is not None), default=None),
                mean_delta_roi=float(np.mean([x["delta_roi"] for x in sub if x["delta_roi"] is not None])) if sub else None,
                mean_delta_log=float(np.mean([x["delta_log"] for x in sub if x["delta_log"] is not None])) if sub else None,
                min_abs_roi=min((x["mean_roi"] for x in asub if x["mean_roi"] is not None), default=None),
                max_abs_t=max((x["t_cluster"] for x in asub if x["t_cluster"] is not None), default=None),
                n_k=len(sub),
            )
        return dict(by_fold=by_fold, all_folds_pass=bool(all_pass))

    GATE_PAIRS = [
        ("B_taker_slip1", "A_native_base"),
        ("B_taker_slip2", "A_native_base"),
        ("B_taker_slip1", "A_native_slip1"),
        ("B_taker_slip2", "A_native_slip2"),
        ("B_taker_base", "A_native_base"),
        ("C_maker_bid_base", "A_native_base"),
        ("C_maker_bid_drift1", "A_native_base"),
        ("C_maker_bid_drift2", "A_native_base"),
        ("C_maker_bid1c_base", "A_native_base"),
        ("C_maker_bid1c_drift1", "A_native_base"),
        ("C_maker_bid1c_drift2", "A_native_base"),
        ("D_lock_25", "A_native_base"),
        ("D_lock_50", "A_native_base"),
        ("D_lock_25", "B_taker_base"),
        ("D_lock_50", "B_taker_base"),
        ("B_taker_base", "A_book_base"),
        ("B_taker_slip1", "A_book_slip1"),
        ("B_taker_slip2", "A_book_slip2"),
        ("C_maker_bid_drift1", "A_book_slip1"),
        ("C_maker_bid_drift2", "A_book_slip2"),
    ]
    # ensure both slip variants are present
    GATE_PAIRS = list(dict.fromkeys(GATE_PAIRS))
    for arch_a, arch_b in GATE_PAIRS:
        gate[f"{arch_a}_vs_{arch_b}"] = gate_for(arch_a, arch_b)
        gate[f"{arch_a}_vs_{arch_b}_baselinepool"] = gate_for(arch_a, arch_b, pools=("baseline",))

    out = dict(
        study_id="XRES-039",
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        read_only=True,
        inputs=dict(
            f3_quote_glob="research/model_continuous/quote_time_log/log/snap_*.parquet",
            results="research/forward_tracker/results.jsonl",
            historical_legs="research/freebuff_runs/fs_parlay_legs.parquet",
            shadow_sim="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            maker_simulator="research/freebuff_runs/maker_fill_simulator.py",
            native_rfq_fills=["research/freebuff_runs/rfq_fills.csv", "research/freebuff_runs/fbq005_fills.csv", "research/freebuff_runs/slq012_fill_level.csv"],
            no_sqlite_opened=True,
        ),
        coverage=dict(f3=f3_cov, hist=hist_cov),
        fee_curve=dict(
            primary="continuous Kalshi rate per $1-payout contract: taker 0.07*p*(1-p), maker 0.0175*p*(1-p) (matches observed order-level fee in rfq_fills; order-level ceil negligible for meaningful stakes)",
            alternative_simulator_ceil="maker_fill_simulator ceil(rate*p*(1-p)*100)/100 applied in sanctioned shadow_sim audit",
        ),
        native_haircut=H_curve,
        sanctioned_shadow_maker_audit=shadow_audit,
        f3_exact_maker_audit=f3_audit,
        hist_maker_params={f"{b}|{p}": dict(fill_rate=v["fill_rate"], as_haircut=v["as_haircut"])
                           for (b, p), v in hist_maker_params.items()},
        leg_pool_diagnostics=leg_pool_diag,
        cells=all_cells,
        deltas=delta_cells,
        pooled_cells=pooled_cells,
        pooled_deltas=pooled_deltas,
        gate=gate,
    )
    with open(os.path.join(WORK, "audit_results.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    log(f"wrote audit_results.json cells={len(all_cells)} deltas={len(delta_cells)}")
    # concise prints
    for c in all_cells:
        if c["fold"] == "F3_kalshi_Dec2026_OOS" and c["sport"] == "NBA" and c["pool"] == "model":
            log(f"F3 OOS NBA model k={c['k']} n={c['n_tickets']} " +
                " ".join(f"{a}={c['arch'].get(a,{}).get('mean_roi', float('nan')):.4f}"
                         for a in ["A_native_base", "A_book", "B_taker_base", "B_taker_slip2",
                                   "C_maker_bid_base", "C_maker_bid1c_base", "D_lock_25", "D_lock_50"]))
    return out


if __name__ == "__main__":
    main()

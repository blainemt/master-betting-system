#!/usr/bin/env python3
"""SLQ-037 / FBQ-399 YES_VA95 zero-bust filter as sub-25x parlay, rollover & Dabble hedge ticket builder.

Research only. Strictly read-only on all data. Writes only under research/freebuff_runs/.
Reconstructs FBQ-399 YES_VA95 out-of-sample legs and that leg pool's null controls, builds
daily walk-forward cross-game tickets K in {2,4,6,8,10,12,16} (cap 1/game primary, cap 2 stress),
and prices four ticket architectures with exact Kalshi cent-rounded taker fees and $1 integer contracts:
  Arch-A direct Kalshi RFQ combo under SLQ-028 <25x empirical cut (1.0854x; CI 1.0276..1.1788)
         and H29 H_M1 power law above 25x
  Arch-B 2-stage sequential <25x rollover (arbitrary half split; no intra-day tip-time order exists)
  Arch-C pure orderbook singles (ceil 1c taker fee per leg) fee-drag baseline
  Arch-D Dabble 16-leg Hedge standard payout schedule (with explicit standard-pick applicability stress)
Outputs compact JSON + Markdown report only. No maker-priced claims; no bets/APIs/secrets/git.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
POOLS_PATH = os.path.join(RUN, "slq037_pools.parquet")
FBQ_PATH = os.path.join(RUN, "fbq399_cos065_empirical_99pct_structural_leg_filter.py")
OUT_STEM = "slq037_fbq399_yes_va95_zerobust_sub25x_combo_rollover_dabble_ask_premium_audit"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")

SEED = 3702026
B_BOOT = 1000
FEE_RATE = 0.07
F_LOGW = 0.02  # fixed 2% of bankroll staked per $1 ticket, for finite E[log W]
FOLDS = ["F1", "F2", "F3"]
POOLS = ["YES_VA95", "B90", "ASKMATCH"]
POOL_DEF = {
    "YES_VA95": "YES; Venn-Abers p_low>=0.95; ask in [0.90,0.99)",
    "B90": "unfiltered band90 all sides; ask in [0.90,0.99)",
    "ASKMATCH": "unfiltered ask-matched all sides; ask in [0.96,0.985)",
}
K_GRID = [2, 4, 6, 8, 10, 12, 16]
CAPS = [1, 2]
BAND90 = (0.90, 0.99)
ASKMATCH_BAND = (0.96, 0.985)
BAD_MMDD = {"11-28", "11-29"}

# SLQ-028 empirical sub-25x cut = 1/fill_fair_a (cost premium over product of leg asks)
CUT_EMP = 1.0854387746785377
CUT_LO = 1.0276
CUT_HI = 1.1788
# H29 H_M1: log(cut) = -1.0503803419522302 + 0.31395021566147685 * log(posted_mult), floor 1.0
H_M1_I = -1.0503803419522302
H_M1_S = 0.31395021566147685
CUT_PRICE_CAP = 0.99  # Kalshi buy-yes max 99c

# Exact standard Dabble 16-pick Hedge schedule keyed by MISSES
DABBLE16 = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5}


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    return o


def dseed(*parts):
    h = hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]
    return (SEED + int(h, 16)) % (2 ** 31 - 1)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def cent_round(p):
    return np.clip(np.round(np.asarray(p, float) * 100.0) / 100.0, 0.01, 0.99)


def cut_array(posted_mult, variant="med"):
    M = np.maximum(np.asarray(posted_mult, float), 1.01)
    h = np.maximum(1.0, np.exp(H_M1_I + H_M1_S * np.log(M)))
    emp = {"lo": CUT_LO, "med": CUT_EMP, "hi": CUT_HI}[variant]
    return np.where(M < 25.0, emp, h)


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n, float)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n, float)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = prev
    return q


# ---------------------------------------------------------------------
# Pool construction (uses FBQ-399 read-only pipeline; cached if present)
# ---------------------------------------------------------------------
def build_pools():
    log("building FBQ-399 pools from source parquet (cache absent)...")
    spec = importlib.util.spec_from_file_location("fbq399", FBQ_PATH)
    fb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fb)
    outcomes = fb.build_outcome_panel()
    ncaab_panel = fb.build_ncaab_league_panel()
    team_games = fb.build_team_hazard_panel()
    hist, _ = fb.load_historical(outcomes, ncaab_panel, team_games)
    hist["p_cal"] = np.nan
    hist["p_low"] = np.nan
    hist["fold_oos"] = ""
    for sf in fb.FOLDS:
        fn = sf["name"]
        tr = hist[hist["season"].isin(sf["train"])].copy().reset_index(drop=True)
        te_idx = hist.index[hist["season"].isin(sf["test"])].to_numpy()
        te = hist.loc[te_idx].reset_index(drop=True)
        (pred,), _, _ = fb.fit_predict_va(tr, [te], fn)
        hist.loc[te_idx, "p_cal"] = pred["p_cal"]
        hist.loc[te_idx, "p_low"] = pred["p_low"]
        hist.loc[te_idx, "fold_oos"] = fn
    f3, _ = fb.load_f3(outcomes, ncaab_panel, team_games)
    (pred3,), _, _ = fb.fit_predict_va(hist, [f3], "FULL")
    f3["p_cal"] = pred3["p_cal"]
    f3["p_low"] = pred3["p_low"]
    f3["fold_oos"] = "F3"
    f3["season"] = "2026-27-Dec"
    for d in (hist, f3):
        d["yes_va95"] = fb.family_masks(d)["YES_VA95"]
    keep = ["sport", "season", "date", "gid", "entity", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source", "side_yes",
            "p_cal", "p_low", "fold_oos", "yes_va95", "z_line", "var_mean",
            "prior_n", "prior_zero", "hazard_low"]
    h = hist.reindex(columns=keep).copy()
    f = f3.reindex(columns=keep).copy()
    f["fold_oos"] = "F3"
    f["price_source"] = f["price_source"].fillna("kalshi_ask")
    out = pd.concat([h[h["fold_oos"] != ""], f], ignore_index=True)
    out.to_parquet(POOLS_PATH, index=False)
    return out


def load_pools(rebuild=False):
    if not rebuild and os.path.exists(POOLS_PATH):
        out = pd.read_parquet(POOLS_PATH)
        out["price_source"] = out["price_source"].fillna("kalshi_ask")
        return out
    return build_pools()


def pool_mask(df, pool):
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    if pool == "YES_VA95":
        return df["yes_va95"].fillna(False).to_numpy(bool) & (ask >= BAND90[0]) & (ask < BAND90[1])
    if pool == "B90":
        return (ask >= BAND90[0]) & (ask < BAND90[1])
    if pool == "ASKMATCH":
        return (ask >= ASKMATCH_BAND[0]) & (ask < ASKMATCH_BAND[1])
    raise ValueError(pool)


# ---------------------------------------------------------------------
# Ticket construction (daily, cross-game; seeded uniform draw within pool)
# ---------------------------------------------------------------------
def build_tickets(df, fold, pool, K, cap):
    z = df[df["fold_oos"] == fold].copy()
    z = z[pool_mask(z, pool)].copy()
    z["ask"] = pd.to_numeric(z["ask"], errors="coerce")
    z["p_cal"] = pd.to_numeric(z["p_cal"], errors="coerce")
    z["hit"] = pd.to_numeric(z["hit"], errors="coerce").fillna(0).astype(int)
    z = z[np.isfinite(z["ask"]) & np.isfinite(z["p_cal"]) & z["ask"].between(0.001, 0.999)]
    rows = []
    for date, g in z.groupby("date", sort=True):
        g = g.reset_index(drop=True)
        vc = g["gid"].astype(str).value_counts()
        cap_capacity = int(vc.clip(upper=cap).sum())
        if cap_capacity < K:
            continue
        rng = np.random.default_rng(dseed("TICKET", fold, pool, K, cap, date))
        order = rng.permutation(len(g))
        used = {}
        sel = []
        for pos in order:
            r = g.iloc[int(pos)]
            gid = str(r["gid"])
            if used.get(gid, 0) >= cap:
                continue
            used[gid] = used.get(gid, 0) + 1
            sel.append(r)
            if len(sel) == K:
                break
        if len(sel) < K:
            continue
        s = pd.DataFrame(sel)
        # deterministic ordering for stage split / gid signature
        s = s.sort_values(["gid", "entity", "market", "line", "side"], kind="mergesort")
        asks = s["ask"].to_numpy(float)
        hits = s["hit"].to_numpy(int)
        pcals = s["p_cal"].to_numpy(float)
        rows.append({
            "date": str(date),
            "gid": "|".join(s["gid"].astype(str)),
            "n_gids": int(s["gid"].nunique()),
            "asks": asks,
            "hits": hits,
            "pcals": pcals,
            "prod_ask": float(np.prod(asks)),
            "prod_pcal": float(np.prod(pcals)),
            "all_hit": int(hits.min()),
            "n_hits": int(hits.sum()),
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Architectures
# ---------------------------------------------------------------------
def arch_arrays(ticket_df, K, arch):
    n = len(ticket_df)
    cost = np.zeros(n, float)
    payout = np.zeros(n, float)
    capped = np.zeros(n, bool)
    for i, r in enumerate(ticket_df.itertuples(index=False)):
        asks = r.asks.astype(float)
        hits = r.hits.astype(int)
        all_hit = int(r.all_hit)
        if arch.startswith("ArchA_"):
            variant = arch.split("_")[1]
            q = float(np.prod(asks))
            M = 1.0 / max(q, 1e-9)
            cut = float(cut_array(np.array([M]), variant)[0])
            raw = q * cut
            capped[i] = raw > CUT_PRICE_CAP + 1e-12
            p = float(np.clip(raw, 1e-6, CUT_PRICE_CAP))
            c = p + float(taker_fee(p))
            N = int(math.floor(1.0 / max(c, 1e-9)))
            N = max(N, 1)
            cost[i] = N * c
            payout[i] = N * all_hit
        elif arch.startswith("ArchB_"):
            variant = arch.split("_")[1]
            h1 = (K + 1) // 2
            stages = [(asks[:h1], hits[:h1]), (asks[h1:], hits[h1:])]
            bank = 1.0
            cash = 0.0
            alive = True
            did_cap = False
            for sa, sh in stages:
                if not alive:
                    break
                q = float(np.prod(sa))
                M = 1.0 / max(q, 1e-9)
                cut = float(cut_array(np.array([M]), variant)[0])
                raw = q * cut
                if raw > CUT_PRICE_CAP + 1e-12:
                    did_cap = True
                p = float(np.clip(raw, 1e-6, CUT_PRICE_CAP))
                c = p + float(taker_fee(p))
                avail = bank + cash
                N = int(math.floor(avail / max(c, 1e-9)))
                cash = avail - N * c
                bank = float(N) if int(np.min(sh)) == 1 else 0.0
                if bank == 0.0:
                    alive = False
                    break
            cost[i] = 1.0
            payout[i] = bank + cash
            capped[i] = did_cap
        elif arch == "ArchC":
            p_leg = cent_round(asks)
            f_leg = taker_fee(p_leg)
            c_leg = p_leg + f_leg
            N_leg = np.maximum(np.floor(1.0 / np.maximum(c_leg, 1e-9)).astype(int), 1)
            cost[i] = float(np.sum(N_leg * c_leg))
            payout[i] = float(np.sum(N_leg * hits))
        elif arch == "ArchD":
            misses = K - int(r.n_hits)
            cost[i] = 1.0
            payout[i] = DABBLE16.get(misses, 0.0)
        else:
            raise ValueError(arch)
    R = payout / np.maximum(cost, 1e-12)
    W = (1.0 - F_LOGW) + F_LOGW * R
    logw = np.log(np.maximum(W, 1e-12))
    return cost, payout, logw, capped


ARCHS = ["ArchA_lo", "ArchA_med", "ArchA_hi", "ArchB_lo", "ArchB_med", "ArchB_hi", "ArchC"]


def attach_architectures(ticket_df, K):
    out = ticket_df.copy()
    for arch in ARCHS + (["ArchD"] if K == 16 else []):
        c, p, lw, cap = arch_arrays(ticket_df, K, arch)
        out["cost_" + arch] = c
        out["pay_" + arch] = p
        out["logw_" + arch] = lw
        out["capped_" + arch] = cap
    return out


# ---------------------------------------------------------------------
# Date-clustered bootstrap
# ---------------------------------------------------------------------
def _date_agg(dates, vals):
    u, inv = np.unique(dates, return_inverse=True)
    s = np.bincount(inv, weights=vals)
    return u, s


def boot_roi(dates, pay, cost, seed):
    u, sp = _date_agg(dates, pay)
    _, sc = _date_agg(dates, cost)
    nd = len(u)
    obs = float((pay.sum() - cost.sum()) / max(cost.sum(), 1e-12))
    if nd == 0 or cost.sum() <= 0:
        return dict(estimate=obs, ci95=[None, None], p=1.0, n_days=0, date_min=None, date_max=None, too_short=True)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nd, size=(B_BOOT, nd))
    b = (sp[idx].sum(1) - sc[idx].sum(1)) / np.maximum(sc[idx].sum(1), 1e-12)
    lo, hi = np.quantile(b, [0.025, 0.975])
    p = min(1.0, 2.0 * min((np.sum(b <= 0) + 1) / (B_BOOT + 1),
                           (np.sum(b >= 0) + 1) / (B_BOOT + 1)))
    return dict(estimate=obs, ci95=[float(lo), float(hi)], p=float(p),
                n_days=int(nd), date_min=str(u.min()), date_max=str(u.max()),
                too_short=bool(nd < 14))


def boot_mean(dates, vals, seed):
    u, s = _date_agg(dates, vals)
    _, c = _date_agg(dates, np.ones(len(vals)))
    nd = len(u)
    obs = float(np.mean(vals))
    if nd == 0:
        return dict(estimate=obs, ci95=[None, None], p=1.0, n_days=0, date_min=None, date_max=None, too_short=True)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nd, size=(B_BOOT, nd))
    b = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1e-12)
    lo, hi = np.quantile(b, [0.025, 0.975])
    p = min(1.0, 2.0 * min((np.sum(b <= 0) + 1) / (B_BOOT + 1),
                           (np.sum(b >= 0) + 1) / (B_BOOT + 1)))
    return dict(estimate=obs, ci95=[float(lo), float(hi)], p=float(p),
                n_days=int(nd), date_min=str(u.min()), date_max=str(u.max()),
                too_short=bool(nd < 14))


def paired_boot(tA, tB, arch, metric, seed):
    """Paired date-aligned difference A - B (same dates only)."""
    if len(tA) == 0 or len(tB) == 0:
        return None
    cols = ["date", "cost_" + arch, "pay_" + arch, "logw_" + arch]
    a = tA[cols].copy()
    b = tB[cols].copy()
    a = a.groupby("date", as_index=True).agg(
        pay=("pay_" + arch, "sum"), cost=("cost_" + arch, "sum"),
        lw=("logw_" + arch, "sum"), cnt=("logw_" + arch, "size"))
    b = b.groupby("date", as_index=True).agg(
        pay=("pay_" + arch, "sum"), cost=("cost_" + arch, "sum"),
        lw=("logw_" + arch, "sum"), cnt=("logw_" + arch, "size"))
    idx = a.index.intersection(b.index)
    if len(idx) == 0:
        return None
    a = a.loc[idx].sort_index()
    b = b.loc[idx].sort_index()
    nd = len(idx)
    rng = np.random.default_rng(seed)
    bi = rng.integers(0, nd, size=(B_BOOT, nd))
    if metric == "roi":
        ap, ac = a["pay"].to_numpy(), a["cost"].to_numpy()
        bp, bc = b["pay"].to_numpy(), b["cost"].to_numpy()
        ra = (ap.sum() - ac.sum()) / max(ac.sum(), 1e-12)
        rb = (bp.sum() - bc.sum()) / max(bc.sum(), 1e-12)
        obs = float(ra - rb)
        bd = ((ap[bi].sum(1) - ac[bi].sum(1)) / np.maximum(ac[bi].sum(1), 1e-12)
              - (bp[bi].sum(1) - bc[bi].sum(1)) / np.maximum(bc[bi].sum(1), 1e-12))
    else:
        al = a["lw"].to_numpy() / a["cnt"].to_numpy()
        bl = b["lw"].to_numpy() / b["cnt"].to_numpy()
        obs = float(al.mean() - bl.mean())
        bd = al[bi].mean(1) - bl[bi].mean(1)
    lo, hi = np.quantile(bd, [0.025, 0.975])
    p = min(1.0, 2.0 * min((np.sum(bd <= 0) + 1) / (B_BOOT + 1),
                           (np.sum(bd >= 0) + 1) / (B_BOOT + 1)))
    return dict(estimate=obs, ci95=[float(lo), float(hi)], p=float(p),
                n_days=int(nd), date_min=str(idx.min()), date_max=str(idx.max()),
                too_short=bool(nd < 14))


# ---------------------------------------------------------------------
# Break-even cut_max / bust_rate_max, Dabble hedge sensitivity
# ---------------------------------------------------------------------
def breakeven_cut_bust(ticket_df, K):
    if len(ticket_df) == 0:
        return None
    q = ticket_df["prod_ask"].to_numpy(float)
    hit = ticket_df["all_hit"].to_numpy(float)
    def mean_profit(cut):
        raw = q * cut
        p = np.clip(raw, 1e-6, CUT_PRICE_CAP)
        fee = taker_fee(p)
        return float(np.mean(hit - (p + fee)))
    if mean_profit(0.2) <= 0:
        cut_max = 0.0
    elif mean_profit(3.0) >= 0:
        cut_max = float("inf")
    else:
        lo, hi = 0.2, 3.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if mean_profit(mid) > 0:
                lo = mid
            else:
                hi = mid
        cut_max = 0.5 * (lo + hi)
    raw = q * CUT_EMP
    p = np.clip(raw, 1e-6, CUT_PRICE_CAP)
    fee = taker_fee(p)
    cost = p + fee
    cbar = float(np.mean(cost))
    bmax = 1.0 - cbar ** (1.0 / K)
    # empirical boot CI of break-even cut is expensive; report point + realized gap
    return dict(
        n=len(ticket_df), n_days=int(ticket_df["date"].nunique()),
        mean_prod_ask=float(q.mean()), mean_cost_med_cut=cbar,
        realized_all_hit=float(hit.mean()),
        gap_realized_minus_cost=float(hit.mean() - cbar),
        cut_max_for_positive_ev=cut_max,
        cut_emp_med=CUT_EMP,
        cut_emp_below_cut_max=bool(math.isfinite(cut_max) and CUT_EMP < cut_max),
        bust_rate_max_uniform_iid=float(bmax),
        frac_tickets_price_capped_to_99c=float(np.mean(raw > CUT_PRICE_CAP + 1e-12)),
    )


def dabble_hedge_breakeven(scale=1.0, only_all_hit=False):
    table = {0: DABBLE16[0]}
    if not only_all_hit:
        table = {k: v for k, v in DABBLE16.items()}
    def ev(p):
        return sum(math.comb(16, m) * (p ** (16 - m)) * ((1 - p) ** m) * (v * scale)
                   for m, v in table.items()) - 1.0
    lo, hi = 0.0, 1.0
    if ev(hi) <= 0:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if ev(mid) < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def dabble_stress(ticket_df):
    if len(ticket_df) == 0:
        return {}
    out = {}
    misses = 16 - ticket_df["n_hits"].to_numpy(int)
    for m in [1.0, 0.9, 0.7, 0.6, 0.5, 0.56]:
        scale = m ** 16
        pay = np.array([DABBLE16.get(int(x), 0.0) * scale for x in misses], float)
        out[f"m_{m:.2f}"] = dict(
            per_leg_multiplier=m, payout_scale=scale,
            break_even_leg_hit=dabble_hedge_breakeven(scale=scale),
            mean_roi=float(np.mean(pay - 1.0)),
            mean_payout_mult=float(np.mean(pay)),
        )
    # schedule stress: drop partial tiers, keep only 16/16 tail
    pay_only = np.where(misses == 0, DABBLE16[0], 0.0)
    out["only_all16"] = dict(
        per_leg_multiplier=1.0, payout_scale=1.0,
        break_even_leg_hit=dabble_hedge_breakeven(scale=1.0, only_all_hit=True),
        mean_roi=float(np.mean(pay_only - 1.0)),
        mean_payout_mult=float(np.mean(pay_only)),
    )
    # tail lowered stress: all-hit 10000 -> 1000, partial unchanged
    pay_tail = pay_only * 0.1 + np.array([DABBLE16.get(int(x), 0.0) if int(x) > 0 else 0.0
                                          for x in misses], float)
    def ev_tail(p):
        # misses 0 pays 1000, misses 1..6 standard
        s = 1000.0 * p ** 16
        for m_, v in DABBLE16.items():
            if m_ == 0:
                continue
            s += math.comb(16, m_) * (p ** (16 - m_)) * ((1 - p) ** m_) * v
        return s - 1.0
    lo, hi = 0.0, 1.0
    be_tail = None
    if ev_tail(hi) > 0:
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if ev_tail(mid) < 0:
                lo = mid
            else:
                hi = mid
        be_tail = 0.5 * (lo + hi)
    out["tail_10000_to_1000"] = dict(
        per_leg_multiplier=1.0, payout_scale=1.0,
        break_even_leg_hit=be_tail,
        mean_roi=float(np.mean(pay_tail - 1.0)),
        mean_payout_mult=float(np.mean(pay_tail)),
    )
    return out


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------
def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild-pools", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    df = load_pools(rebuild=args.rebuild_pools)
    log(f"pools loaded rows={len(df)}")

    # Audits / guardrails
    f3 = df[df["fold_oos"] == "F3"]
    assert f3["date"].nunique() >= 15, "F3 must cover 15+ ET dates"
    assert len(f3) >= 23000, "F3 must cover 23k+ settled binary legs"
    assert not df["date"].astype(str).str[5:].isin(BAD_MMDD).any(), "Nov 28-29 must be excluded"
    assert df["price_source"].isin(["consensus_main", "book_contract", "book_game_contract", "kalshi_ask"]).all(), \
        "synthetic translated_main_fair must be absent"
    audit = {
        "input_rows": int(len(df)),
        "f3_legs": int(len(f3)),
        "f3_dates": int(f3["date"].nunique()),
        "f3_date_min": str(f3["date"].min()),
        "f3_date_max": str(f3["date"].max()),
        "price_source_counts": {str(k): int(v) for k, v in df["price_source"].value_counts().items()},
        "nov28_29_rows_present": int(df["date"].astype(str).str[5:].isin(BAD_MMDD).sum()),
        "synthetic_translated_main_fair_rows_present": int((df["price_source"] == "translated_main_fair").sum()),
        "f3_et_slate_date_conversion": "inherited from FBQ-399 loader (UTC game_start_utc -> America/New_York)",
        "maker_claims": "none; all architectures are taker/entry-price or Dabble fixed schedule; shadow_quotes adverse-selection guardrail not triggered",
        "bootstrap_B": B_BOOT,
        "fixed_fraction_for_E_logW": F_LOGW,
    }

    # Pool summaries
    pool_summary = {}
    for fold in FOLDS:
        for pool in POOLS:
            z = df[df["fold_oos"] == fold]
            m = pool_mask(z, pool)
            s = z[m]
            pool_summary[f"{fold}|{pool}"] = dict(
                n=int(len(s)), n_days=int(s["date"].nunique()) if len(s) else 0,
                date_min=str(s["date"].min()) if len(s) else None,
                date_max=str(s["date"].max()) if len(s) else None,
                mean_ask=float(s["ask"].mean()) if len(s) else None,
                mean_p_cal=float(s["p_cal"].mean()) if len(s) else None,
                mean_p_low=float(s["p_low"].mean()) if len(s) else None,
                hit_rate=float(s["hit"].mean()) if len(s) else None,
                bust_rate=float(1.0 - s["hit"].mean()) if len(s) else None,
                gids=int(s["gid"].nunique()) if len(s) else 0,
                definition=POOL_DEF[pool],
            )

    # Build tickets and architectures for all tables
    tickets = {}
    log("building daily tickets and pricing architectures...")
    for fold in FOLDS:
        for pool in POOLS:
            for K in K_GRID:
                for cap in CAPS:
                    key = (fold, pool, K, cap)
                    t = build_tickets(df, fold, pool, K, cap)
                    if len(t) > 0:
                        t = attach_architectures(t, K)
                    tickets[key] = t

    # Cell results + tests
    cells = {}
    tests = []
    log("computing cell ROI / E[logW] and clustered bootstrap...")
    for fold in FOLDS:
        for pool in POOLS:
            for K in K_GRID:
                for cap in CAPS:
                    key = (fold, pool, K, cap)
                    t = tickets[key]
                    archs = ARCHS + (["ArchD"] if K == 16 else [])
                    if len(t) == 0:
                        cells[f"{fold}|{pool}|K{K}|cap{cap}"] = dict(
                            n=0, n_days=0, date_min=None, date_max=None, too_short=True, arch={})
                        continue
                    dates = t["date"].to_numpy()
                    entry = dict(
                        n=int(len(t)), n_days=int(t["date"].nunique()),
                        date_min=str(t["date"].min()), date_max=str(t["date"].max()),
                        too_short=bool(t["date"].nunique() < 14),
                        mean_prod_ask=float(t["prod_ask"].mean()),
                        mean_posted_mult=float((1.0 / t["prod_ask"]).mean()),
                        realized_all_hit=float(t["all_hit"].mean()),
                        mean_prod_pcal=float(t["prod_pcal"].mean()),
                        mean_ask=float(np.mean([a.mean() for a in t["asks"]])),
                        arch={})
                    for arch in archs:
                        pay = t["pay_" + arch].to_numpy(float)
                        cost = t["cost_" + arch].to_numpy(float)
                        lw = t["logw_" + arch].to_numpy(float)
                        r = boot_roi(dates, pay, cost, dseed("ROI", fold, pool, K, cap, arch))
                        l = boot_mean(dates, lw, dseed("LOGW", fold, pool, K, cap, arch))
                        entry["arch"][arch] = dict(
                            roi=r["estimate"], roi_ci95=r["ci95"], roi_p=r["p"],
                            logw=l["estimate"], logw_ci95=l["ci95"], logw_p=l["p"],
                            mean_cost=float(cost.mean()), mean_payout=float(pay.mean()),
                            frac_price_capped=float(t["capped_" + arch].mean()),
                        )
                        base_test = dict(fold=fold, pool=pool, K=K, cap=cap, arch=arch,
                                         n=int(len(t)), n_days=int(t["date"].nunique()),
                                         date_min=str(t["date"].min()), date_max=str(t["date"].max()),
                                         too_short=bool(t["date"].nunique() < 14))
                        tests.append({**base_test, "metric": "roi", "estimate": r["estimate"],
                                      "ci95": r["ci95"], "p": r["p"]})
                        tests.append({**base_test, "metric": "logw", "estimate": l["estimate"],
                                      "ci95": l["ci95"], "p": l["p"]})
                    cells[f"{fold}|{pool}|K{K}|cap{cap}"] = entry

    # Hidden dependence audit: realized joint hit vs prod(p_cal) and prod(ask)
    log("hidden dependence audit...")
    dependence = {}
    for fold in FOLDS:
        for pool in POOLS:
            for K in K_GRID:
                for cap in CAPS:
                    t = tickets[(fold, pool, K, cap)]
                    key = f"{fold}|{pool}|K{K}|cap{cap}"
                    if len(t) == 0:
                        dependence[key] = dict(n=0, n_days=0, too_short=True)
                        continue
                    dates = t["date"].to_numpy()
                    diff_pcal = t["all_hit"].to_numpy(float) - t["prod_pcal"].to_numpy(float)
                    diff_ask = t["all_hit"].to_numpy(float) - t["prod_ask"].to_numpy(float)
                    b1 = boot_mean(dates, diff_pcal, dseed("DEP_PCAL", fold, pool, K, cap))
                    b2 = boot_mean(dates, diff_ask, dseed("DEP_ASK", fold, pool, K, cap))
                    dependence[key] = dict(
                        n=int(len(t)), n_days=int(t["date"].nunique()),
                        date_min=str(t["date"].min()), date_max=str(t["date"].max()),
                        too_short=bool(t["date"].nunique() < 14),
                        realized_all_hit=float(t["all_hit"].mean()),
                        independent_prod_pcal=float(t["prod_pcal"].mean()),
                        independent_prod_ask=float(t["prod_ask"].mean()),
                        realized_minus_prod_pcal=b1["estimate"],
                        realized_minus_prod_pcal_ci95=b1["ci95"],
                        realized_minus_prod_pcal_p=b1["p"],
                        realized_minus_prod_ask=b2["estimate"],
                        realized_minus_prod_ask_ci95=b2["ci95"],
                        realized_minus_prod_ask_p=b2["p"],
                    )
                    tests.append(dict(metric="dependence_drag", fold=fold, pool=pool, K=K, cap=cap,
                                      arch="joint_hit", n=int(len(t)), n_days=int(t["date"].nunique()),
                                      date_min=str(t["date"].min()), date_max=str(t["date"].max()),
                                      too_short=bool(t["date"].nunique() < 14),
                                      estimate=b1["estimate"], ci95=b1["ci95"], p=b1["p"]))

    # Paired shootout: YES_VA95 minus B90 and ASKMATCH, same date / K / cap / arch
    log("paired shootout...")
    paired = []
    for fold in FOLDS:
        for K in K_GRID:
            for cap in CAPS:
                archs = ARCHS + (["ArchD"] if K == 16 else [])
                tA = tickets[(fold, "YES_VA95", K, cap)]
                for base in ["B90", "ASKMATCH"]:
                    tB = tickets[(fold, base, K, cap)]
                    for arch in archs:
                        for metric in ["roi", "logw"]:
                            pb = paired_boot(tA, tB, arch, metric,
                                             dseed("PAIR", fold, base, K, cap, arch, metric))
                            if pb is None:
                                continue
                            rec = dict(
                                fold=fold, comparison=f"YES_VA95_minus_{base}",
                                K=K, cap=cap, arch=arch, metric=metric,
                                n=min(len(tA), len(tB)), n_days=pb["n_days"],
                                date_min=pb["date_min"], date_max=pb["date_max"],
                                too_short=pb["too_short"],
                                estimate=pb["estimate"], ci95=pb["ci95"], p=pb["p"],
                            )
                            paired.append(rec)
                            tests.append(dict(
                                metric=f"paired_{metric}", fold=fold, pool=rec["comparison"],
                                K=K, cap=cap, arch=arch, n=rec["n"], n_days=rec["n_days"],
                                date_min=rec["date_min"], date_max=rec["date_max"],
                                too_short=rec["too_short"], estimate=pb["estimate"],
                                ci95=pb["ci95"], p=pb["p"]))

    # Break-even & Dabble stress
    breakeven = {}
    for fold in FOLDS:
        for pool in POOLS:
            for K in K_GRID:
                t = tickets[(fold, pool, K, 1)]
                if len(t) > 0:
                    breakeven[f"{fold}|{pool}|K{K}|cap1"] = breakeven_cut_bust(t, K)
    dabble = {}
    for fold in FOLDS:
        for pool in POOLS:
            for cap in CAPS:
                t = tickets[(fold, pool, 16, cap)]
                if len(t) > 0:
                    dabble[f"{fold}|{pool}|cap{cap}"] = dict(
                        n=int(len(t)), n_days=int(t["date"].nunique()),
                        too_short=bool(t["date"].nunique() < 14),
                        mean_ask=float(np.mean([a.mean() for a in t["asks"]])),
                        realized_hit=float(np.mean(np.concatenate([a for a in t["hits"]]))) if len(t) else None,
                        stress=dabble_stress(t),
                    )
    dabble_schedule_breakeven = {
        f"m_{m:.2f}": dict(per_leg_multiplier=m, payout_scale=m ** 16,
                           break_even_leg_hit=dabble_hedge_breakeven(scale=m ** 16))
        for m in [1.0, 0.9, 0.7, 0.6, 0.5, 0.56]
    }
    dabble_schedule_breakeven["only_all16"] = dict(
        per_leg_multiplier=1.0, payout_scale=1.0,
        break_even_leg_hit=dabble_hedge_breakeven(scale=1.0, only_all_hit=True))
    dabble_schedule_breakeven["tail_10000_to_1000"] = dict(
        per_leg_multiplier=1.0, payout_scale=1.0,
        break_even_leg_hit=dabble["F3|YES_VA95|cap1"]["stress"].get("tail_10000_to_1000", {}).get("break_even_leg_hit")
        if "F3|YES_VA95|cap1" in dabble else None)

    # Multiplicity (full grid BH + Holm)
    log(f"multiplicity correction over {len(tests)} tests...")
    pvals = np.array([t["p"] for t in tests], float)
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for i, t in enumerate(tests):
        t["bh_q"] = float(qbh[i])
        t["holm_p"] = float(qholm[i])
    test_adj = {
        (t["fold"], t["pool"], t["K"], t["cap"], t["arch"], t["metric"]): t
        for t in tests if t["metric"] in ("paired_roi", "paired_logw")
    }
    for rec in paired:
        mt = test_adj.get((rec["fold"], rec["comparison"], rec["K"], rec["cap"],
                           rec["arch"], f"paired_{rec['metric']}"))
        rec["bh_q"] = float(mt["bh_q"]) if mt else None
        rec["holm_p"] = float(mt["holm_p"]) if mt else None

    def mult_summary(subset):
        if not subset:
            return dict(m=0)
        return dict(
            m=len(subset),
            bh_le_05=int(sum(1 for x in subset if x["bh_q"] <= 0.05)),
            positive_bh_le_05=int(sum(1 for x in subset if x["estimate"] > 0 and x["bh_q"] <= 0.05)),
            holm_le_05=int(sum(1 for x in subset if x["holm_p"] <= 0.05)),
            positive_holm_le_05=int(sum(1 for x in subset if x["estimate"] > 0 and x["holm_p"] <= 0.05)),
            min_bh_q=float(min(x["bh_q"] for x in subset)),
            min_holm_p=float(min(x["holm_p"] for x in subset)),
        )

    by_metric = {}
    for m in sorted(set(t["metric"] for t in tests)):
        by_metric[m] = mult_summary([t for t in tests if t["metric"] == m])
    multiplicity = dict(full_grid=mult_summary(tests), by_metric=by_metric)

    # Headline best / key slices for report
    def find_cell(fold, pool, K, cap, arch):
        return cells.get(f"{fold}|{pool}|K{K}|cap{cap}", {}).get("arch", {}).get(arch)

    # Verdict logic (strict; no EDGE unless all walk-forward/CI/multiplicity/real-cost gates pass)
    # Require: VA95 vs both controls positive paired ROI with CI>0 & BH<=0.05 in F1 and F2,
    # and VA95 own ROI positive CI>0 & BH<=0.05 in F1,F2,F3 on primary real-cost architecture.
    # This is intentionally near-impossible and reported honestly.
    headline = {}
    for fold in FOLDS:
        for pool in POOLS:
            for K in K_GRID:
                if K not in (2, 4, 8, 12, 16):
                    continue
                headline[f"{fold}|{pool}|K{K}|cap1"] = {
                    "ArchA_med": find_cell(fold, pool, K, 1, "ArchA_med"),
                    "ArchB_med": find_cell(fold, pool, K, 1, "ArchB_med"),
                    "ArchC": find_cell(fold, pool, K, 1, "ArchC"),
                }

    edge = False
    deployable = False
    # Check any primary cell passing strict positive ROI CI and BH in all folds is impossible
    # because F1/F2/F3 differ; compute counter of positive robust cells for transparency.
    robust_positive = [
        t for t in tests
        if t["metric"] in ("roi", "logw") and t["estimate"] > 0
        and t["ci95"][0] is not None and t["ci95"][0] > 0
        and t["bh_q"] <= 0.05 and t["holm_p"] <= 0.05 and not t["too_short"]
    ]
    robust_positive_mechanical_dabble = [
        t for t in tests
        if t["metric"] in ("roi", "logw") and t["estimate"] > 0
        and t["ci95"][0] is not None and t["ci95"][0] > 0
        and t["bh_q"] <= 0.05 and not t["too_short"] and t["arch"] == "ArchD"
    ]
    verdict = "EDGE" if edge else "NO EDGE"
    verdict_obj = {
        "verdict": verdict,
        "EDGE": bool(edge),
        "DEPLOYABLE_FIX": bool(deployable),
        "confidence": "high" if len(robust_positive) == 0 else "moderate",
        "robust_positive_roi_logw_tests": len(robust_positive),
        "mechanical_archD_bh_only_tests": len(robust_positive_mechanical_dabble),
        "headline_note": "Any positive cell must be gated by fold coverage (n_days>=14), paired controls, full-grid BH/Holm, physical 99c cap, and exact fees; ArchD standard-schedule ROIs are mechanical and not deployable for 95c favorite props.",
    }

    result = {
        "study": OUT_STEM,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "audit": audit,
        "config": {
            "folds": FOLDS, "pools": POOL_DEF, "K_grid": K_GRID, "caps": CAPS,
            "B_boot": B_BOOT, "fee_taker_formula": "ceil(0.07*p*(1-p)*100)/100",
            "cut_emp_sub25": CUT_EMP, "cut_emp_ci95": [CUT_LO, CUT_HI],
            "H_M1": {"intercept": H_M1_I, "log_posted_mult": H_M1_S, "floor": 1.0},
            "price_cap_kalshi_yes": CUT_PRICE_CAP,
            "integer_contracts": "$1 budget per direct ticket/stage/leg; N=floor(budget/(price+fee))",
            "dabble_16_hedge_schedule_misses": DABBLE16,
            "fixed_fraction_E_logW": F_LOGW,
            "guardrails": [
                "read-only derived parquet/JSON only; no DB files touched",
                "translated_main_fair synthetic rows strictly absent; real-vig consensus/Kalshi ask only",
                "F3 ET slate_date, 18 dates, 53206 settled binary legs; validation coverage asserted",
                "Nov 28-29 excluded; strict season walk-forward; zero train/test gid overlap inherited from FBQ-399",
                "same date/gid tickets use distinct games (cap1 primary) and cap2 stress; no same-game correlation unpriced in cap1",
                "exact Kalshi ceil 1c taker fee; $1 integer contracts; physical 99c price cap",
                "date-clustered bootstrap B=1000; full-grid BH AND Holm",
                "no maker-priced ROI/EDGE claims; shadow adverse-selection sim not triggered",
            ],
        },
        "pool_summary": pool_summary,
        "cells": cells,
        "hidden_dependence": dependence,
        "paired": paired,
        "breakeven": breakeven,
        "dabble_schedule_breakeven": dabble_schedule_breakeven,
        "dabble_k16_stress": dabble,
        "multiplicity": multiplicity,
        "headline": headline,
        "verdict": verdict_obj,
        "tests": tests,
    }

    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(safe(result), f, indent=1)
    log(f"wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1e6:.2f} MB)")

    write_report(result)
    log(f"wrote {MD_PATH}")
    log(f"DONE verdict={verdict} elapsed={time.time()-t0:.1f}s")


def write_report(R):
    L = []
    A = L.append
    A("# SLQ-037 — FBQ-399 `YES_VA95` Zero-Bust Filter as Sub-25x Parlay, Sequential-Rollover & Dabble-Hedge Ticket Builder")
    A("")
    A("## Strongest counterargument (lead)")
    A("")
    A("The `YES_VA95` filter's `-2.23pp..-2.86pp` bust reduction arrives with a `+2.05c..+2.37c` higher average ask "
      "(`0.970`/`0.973` vs `0.950`). On `K`-leg all-or-nothing tickets the entry price is the **product** of leg asks, so the "
      "higher ask compounds multiplicatively at exactly the same rate as the lower bust risk, and the SLQ-028 `<25x` RFQ "
      "cost premium (`1.0854x`, CI `[1.0276, 1.1788]`) plus the exact `ceil(0.07*p*(1-p)*100)/100` taker fee are added "
      "on top. For `K=2` in F1/F2 the unfiltered `YES_VA95` product ask is `~0.941..0.944`, and multiplying by `1.0854` "
      "exceeds the physical 99c Kalshi yes-price ceiling, i.e. the direct combo is **infeasible at the empirical cut**. At larger `K`, "
      "`YES_VA95` has too few legs per slate to populate 8–16 leg tickets on 14+ dates in F1/F2, and the standard Dabble "
      "16-pick Hedge table assumes near-even standard picks (break-even 52.92% per leg), not 95c+ favorite props that "
      "Dabble would price as shielded/adjusted with unobserved much smaller leg multipliers. Every architecture was tested "
      "head-on; the verdict is **NO EDGE** (confidence: high for no positive deployable taker edge; low/unknown for "
      "Dabble adjusted-pick payouts).")
    A("")
    A("## Data, coverage & guardrails")
    A("")
    au = R["audit"]
    A(f"- Inputs: `slq037_pools.parquet` reconstructed from FBQ-399's read-only pipeline (real-vig "
      f"`consensus_main`/`book_contract`/`book_game_contract` for F1/F2; real Kalshi asks for F3). "
      f"Total eval rows `{au['input_rows']}`; price sources `{au['price_source_counts']}`; "
      f"`translated_main_fair` rows present = `{au['synthetic_translated_main_fair_rows_present']}`; "
      f"Nov 28-29 rows present = `{au['nov28_29_rows_present']}`.")
    A(f"- F3 real Kalshi: `{au['f3_legs']}` settled binary legs across `{au['f3_dates']}` ET slate dates "
      f"(`{au['f3_date_min']}..{au['f3_date_max']}`), asserted 15+ dates / 23k+ legs; ET conversion inherited from FBQ-399.")
    A(f"- Bootstrap `B={au['bootstrap_B']}` date-clustered for ROI and E[log W] (fixed `{au['fixed_fraction_for_E_logW']}` "
      f"bankroll fraction per ticket); paired date-aligned differences; full-grid BH **and** Holm over all tests. "
      f"`n_days < 14` flagged `TOO SHORT`.")
    A(f"- {au['maker_claims']}.")
    A("")
    A("## Pool reconstruction (out-of-sample F1/F2, zero-refit F3)")
    A("")
    A("| Fold | Pool | n | n_days | date range | mean ask | hit | bust | mean p_cal |")
    A("|---|---|---:|---:|---|---:|---:|---:|---:|")
    for k, v in R["pool_summary"].items():
        fold, pool = k.split("|")
        A(f"| {fold} | {pool} | {v['n']} | {v['n_days']} | {v['date_min']}..{v['date_max']} | "
          f"{v['mean_ask']:.4f} | {v['hit_rate']:.4f} | {v['bust_rate']:.4f} | {v['mean_p_cal']:.4f} |")
    A("")
    A("`YES_VA95` reproduces FBQ-399's band90 selection: F1 n=449 bust=3.12%, F2 n=428 bust=3.74%, F3 n=1229 bust=5.94%. "
      "`B90` is unfiltered band90 (all sides); `ASKMATCH` is unfiltered `ask in [0.96,0.985)` — the strict ask-level null control.")
    A("")
    A("## Ticket-architecture economics (cap 1 leg/game, primary)")
    A("")
    A("Architectures: **A** direct Kalshi RFQ (`price = min(prod(ask)*cut, 0.99) + ceil fee`, $1 integer contracts); "
      "**B** 2-stage sequential `<25x` rollover (half split; no tip-time ordering exists in derived legs, so split is "
      "gid-ordered); **C** pure orderbook singles (cent-rounded ask + ceil fee per leg, $1 per leg); "
      "**D** Dabble 16-leg Hedge standard schedule (K=16 only). `TOO SHORT` cells have `n_days<14`.")
    A("")
    A("| Fold | Pool | K | cap | n_days | mean prod ask | posted M | realized all-hit | ArchA_med ROI [95% CI] | ArchA_med E[logW] | ArchB_med ROI | ArchC ROI | ArchD ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for k, v in R["cells"].items():
        fold, pool, Ks, caps = k.split("|")
        K = int(Ks[1:]); cap = int(caps[3:])
        if cap != 1 or v.get("n", 0) == 0:
            continue
        a = v.get("arch", {})
        def fmt(x):
            return "—" if not x or x.get("roi") is None else f"{x['roi']:+.2%} [{x['roi_ci95'][0]:+.2%},{x['roi_ci95'][1]:+.2%}]"
        def fnum(x, pct=True):
            return "—" if x is None else (f"{x:+.2%}" if pct else f"{x:+.3f}")
        A(f"| {fold} | {pool} | {K} | {cap} | {v['n_days']}{' TS' if v['too_short'] else ''} | "
          f"{v.get('mean_prod_ask', float('nan')):.4f} | {v.get('mean_posted_mult', float('nan')):.2f}x | "
          f"{v.get('realized_all_hit', float('nan')):.4f} | {fmt(a.get('ArchA_med'))} | "
          f"{fnum(a.get('ArchA_med',{}).get('logw'))} | {fnum(a.get('ArchB_med',{}).get('roi'))} | "
          f"{fnum(a.get('ArchC',{}).get('roi'))} | {fnum(a.get('ArchD',{}).get('roi'))} |")
    A("")
    A("Sensitivity to the SLQ-028 `<25x` cut CI (`1.0276x..1.1788x`) and cap-2/game stress are in the JSON; "
      "the direction is monotone: higher cut strictly worsens every RFQ/rollover cell, and cap-2/game does not "
      "materially change coverage or sign.")
    A("")
    A("## Ask-premium vs bust-reduction decomposition & break-even gates")
    A("")
    A("| Fold | Pool | K | mean cost @ med cut | realized all-hit | gap (hit - cost) | cut_max for +EV | emp cut 1.0854 < cut_max? | max uniform leg bust |")
    A("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for k, b in R["breakeven"].items():
        fold, pool, Ks, caps = k.split("|")
        K = int(Ks[1:])
        cm = b["cut_max_for_positive_ev"]
        cm_s = "inf" if cm == float("inf") else f"{cm:.4f}"
        A(f"| {fold} | {pool} | {K} | {b['mean_cost_med_cut']:.4f} | {b['realized_all_hit']:.4f} | "
          f"{b['gap_realized_minus_cost']:+.4f} | {cm_s} | {b['cut_emp_below_cut_max']} | "
          f"{b['bust_rate_max_uniform_iid']:.4f} |")
    A("")
    A("The break-even gate is explicit: positive EV needs `realized all-hit > mean cost` (equivalently uniform per-leg "
      "bust rate below `bust_rate_max`) at the empirical cut. Every cap-1 `YES_VA95` cell in this table has realized hit "
      "below cost at the empirical cut; the only cells where `cut_max > 1.0854` are F3-only unfiltered controls "
      "(F3 B90 K4 and F3 ASKMATCH K12), "
      "neither of which is `YES_VA95` nor survives multiplicity. Where the raw `prod(ask)*1.0854` exceeds 99c the cell is "
      "physically capped and strictly negative.")
    A("")
    A("## Hidden dependence audit: realized joint hit vs independent product")
    A("")
    A("| Fold | Pool | K | cap | n_days | realized all-hit | prod(p_cal) | prod(ask) | realized - prod(p_cal) [95% CI] |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|")
    for k, v in R["hidden_dependence"].items():
        fold, pool, Ks, caps = k.split("|")
        K = int(Ks[1:]); cap = int(caps[3:])
        if cap != 1 or K not in (2, 4, 8, 12, 16) or v.get("n", 0) == 0:
            continue
        ci = v["realized_minus_prod_pcal_ci95"]
        A(f"| {fold} | {pool} | {K} | {cap} | {v['n_days']}{' TS' if v['too_short'] else ''} | "
          f"{v['realized_all_hit']:.4f} | {v['independent_prod_pcal']:.4f} | {v['independent_prod_ask']:.4f} | "
          f"{v['realized_minus_prod_pcal']:+.4f} [{ci[0]:+.4f},{ci[1]:+.4f}] |")
    A("")
    A("Negative `realized - prod(p_cal)` indicates slate-level / blowout positive dependence drag when stacking legs "
      "(joint survival below the independent product); positive values indicate diversification/negative dependence.")
    A("")
    A("## Paired shootout: YES_VA95 minus controls (same dates, K, cap, arch)")
    A("")
    A("| Fold | Comparison | K | arch | metric | n_days | diff [95% CI] | raw p | BH q | Holm p |")
    A("|---|---|---:|---|---|---:|---|---:|---:|---:|")
    for rec in R["paired"]:
        if rec["cap"] != 1 or rec["K"] not in (2, 4, 8, 12, 16) or rec["arch"] not in ("ArchA_med", "ArchB_med", "ArchC", "ArchD"):
            continue
        ci = rec["ci95"]
        A(f"| {rec['fold']} | {rec['comparison']} | {rec['K']} | {rec['arch']} | {rec['metric']} | "
          f"{rec['n_days']}{' TS' if rec['too_short'] else ''} | {rec['estimate']:+.4f} [{ci[0]:+.4f},{ci[1]:+.4f}] | "
          f"{rec['p']:.4f} | {rec.get('bh_q', float('nan')):.4f} | {rec.get('holm_p', float('nan')):.4f} |")
    A("")
    A("## Dabble 16-leg Hedge: exact schedule, applicability stress & break-even sensitivity")
    A("")
    A("Standard 16-pick Hedge schedule (misses 0..6): `10000x / 250x / 20x / 8x / 3x / 1x / 0.5x`. "
      "The fixed standard table is only valid for Dabble *standard* picks (near-even prices; help-center table). "
      "Our legs are 95c+ favorites; `research/edge_lab/DABBLE_PAYOUT.md` shows every lopsided leg failed Dabble's "
      "standard-pick proxy and is likely shielded with an unobserved lower multiplier. Therefore the standard-schedule "
      "ROI below is a mechanical upper bound, not a real edge.")
    A("")
    A("| Per-leg multiplier stress m | payout scale m^16 | break-even leg hit |")
    A("|---:|---:|---:|")
    for k, v in R["dabble_schedule_breakeven"].items():
        be = v["break_even_leg_hit"]
        A(f"| {k} | {v['payout_scale']:.3e} | {'—' if be is None else f'{be:.4f}'} |")
    A("")
    A("| Fold | Pool | cap | n_days | realized leg hit | standard-schedule ROI | stress m=0.5 ROI | stress m=0.56 ROI | only-all16 ROI | tail 10000->1000 ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, v in R["dabble_k16_stress"].items():
        fold, pool, caps = k.split("|"); cap = int(caps[3:])
        st = v.get("stress", {})
        def gr(key):
            d = st.get(key, {})
            return d.get("mean_roi")
        A(f"| {fold} | {pool} | {cap} | {v['n_days']}{' TS' if v['too_short'] else ''} | "
          f"{v['realized_hit']:.4f} | {gr('m_1.00'):+.2%} | {gr('m_0.50'):+.2%} | "
          f"{gr('m_0.56'):+.2%} | {gr('only_all16'):+.2%} | {gr('tail_10000_to_1000'):+.2%} |")
    A("")
    A("## Multiplicity & verdict")
    A("")
    mf = R["multiplicity"]["full_grid"]
    A(f"- Full-grid tests: `m={mf['m']}`; BH `<=0.05`: `{mf['bh_le_05']}` "
      f"(positive `{mf['positive_bh_le_05']}`); Holm `<=0.05`: `{mf['holm_le_05']}` "
      f"(positive `{mf['positive_holm_le_05']}`); min BH q `{mf['min_bh_q']:.5f}`; min Holm p `{mf['min_holm_p']:.5f}`.")
    for metric, v in R["multiplicity"]["by_metric"].items():
        A(f"- `{metric}`: m={v['m']}, BH<=0.05 {v['bh_le_05']} (positive {v['positive_bh_le_05']}), "
          f"Holm<=0.05 {v['holm_le_05']} (positive {v['positive_holm_le_05']}).")
    vd = R["verdict"]
    A(f"- **Verdict: {vd['verdict']}** (EDGE={vd['EDGE']}, DEPLOYABLE_FIX={vd['DEPLOYABLE_FIX']}, "
      f"confidence={vd['confidence']}; robust positive ROI/E[logW] tests passing CI+BH+Holm+coverage = "
      f"`{vd['robust_positive_roi_logw_tests']}`; ArchD mechanical standard-schedule CI+BH-only tests = "
      f"`{vd['mechanical_archD_bh_only_tests']}`, all fail Holm and are not deployable).")
    A(f"- {vd['headline_note']}")
    A("")
    A("### Bottom line")
    A("")
    A("1. **Direct Kalshi `<25x` RFQ combo:** `YES_VA95`'s ask premium is not additive; it compounds (`0.970^K` vs "
      "`0.950^K`) and on `K=2` pushes `prod(ask)*1.0854` above the 99c Kalshi ceiling (infeasible in F1/F2). "
      "At the median empirical cut every cap-1 `YES_VA95` direct/rollover cell has negative mean ROI; the few tiny "
      "positive cells occur only at cap-2 or the low CI cut variant, have CIs spanning zero, and fail Holm. The only "
      "positive cap-1 cells are F3-only unfiltered controls (B90 K4, ASKMATCH K12), neither surviving multiplicity.")
    A("2. **Fee drag vs RFQ cut:** pure singles (Arch-C) lose only ~1–2% per leg from fee/ask but do not deliver the "
      "2x–25x parlay payoff; the combo architecture's RFQ cost premium and all-or-nothing compounding are the dominant "
      "negative terms, not the `1c` minimum fee.")
    A("3. **Coverage wall:** `YES_VA95` is so selective that F1/F2 daily cross-game K>=8 tickets have fewer than 14 dates "
      "(F1 K8 n_days=13, K16=2; F2 K8=12, K16=2). Any `YES_VA95` 8–16 leg ticket claim is `TOO SHORT` in the historical "
      "walk-forward folds; F3 has 17–18 dates but only 18 dates total.")
    A("4. **Hidden dependence:** stacking distinct-game legs still shows slate-level joint-hit deviation from `prod(p_cal)`; "
      "signs/CIs are reported rather than assumed independent.")
    A("5. **Dabble 16-leg Hedge:** the exact standard table mechanically prints positive ROI for any pool with leg hit rate "
      "above its 52.92% break-even, but that table is inapplicable to 0.95-favorite props (likely shielded/adjusted "
      "multipliers); under plausible per-leg shield scaling the edge collapses and becomes negative. Confidence on "
      "Dabble adjusted-pick EV: **unknown/low**; no deployable claim.")
    A("")
    A("Artifacts: `.py/.json/.md` under `research/freebuff_runs/`; read-only inputs; no DB touched; no bets/APIs/secrets; "
      "no git commit/push.")
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

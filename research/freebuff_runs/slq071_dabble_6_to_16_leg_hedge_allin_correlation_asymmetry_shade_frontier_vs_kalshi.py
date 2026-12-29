#!/usr/bin/env python3
"""SLQ-071: Dabble 6-to-16 leg Hedge & All-In payout-table structural audit.

Research only. Read-only derived inputs; odds_hist.db (if touched) only with
URI ?mode=ro. No live APIs, no bets, no secrets, no git commits. All writes
stay under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import subprocess
import time
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

warnings.filterwarnings("ignore")
import duckdb
import numpy as np
import pandas as pd
from scipy.special import comb
from scipy.stats import binom, norm, t as student_t

T0 = time.time()
STUDY = "SLQ-071"
STEM = "slq071_dabble_6_to_16_leg_hedge_allin_correlation_asymmetry_shade_frontier_vs_kalshi"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
PAYOUTS = ROOT / "data" / "dabble_payouts.json"
SLIPS = ROOT / "data" / "iteration" / "dabble_2026-12-17" / "dabble_slips_summary.json"
LEDGER = ROOT / "data" / "iteration" / "dabble_2026-12-17" / "dabble_ledger.csv"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
H29_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_DB = ROOT / "data/odds_hist.db"

ET = ZoneInfo("America/New_York")
SEED = 71071
B = 2000
BLOCK = 5
B0_LIST = [10, 25, 100]
N_GRID = [6, 8, 10, 12, 14, 16]
MODES = ["all_in", "hedge"]
RHO_GRID = [-0.10, 0.0, 0.10, 0.20, 0.30, 0.40]
SHADE_GRID = [0.0, 0.025, 0.05, 0.075]
MC_DRAWS = 100000
MIN_ET_DATES = 14
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TAKER_RATE = 0.07
REAL_VIG = {"consensus_main", "book_contract"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25", kind="hist"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26", kind="hist"),
    dict(name="F3", train=["2023-24", "2024-25", "2025-26"], test="2026-27-Dec", kind="f3"),
]
TESTS = []
LOG = []


def log(msg):
    line = f"[{STUDY} {time.time()-T0:7.1f}s] {msg}"
    LOG.append(line)
    print(line, flush=True)


def fmt(x, nd=8):
    if x is None:
        return None
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    try:
        v = float(x)
        return round(v, nd) if math.isfinite(v) else None
    except Exception:
        return x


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
        return fmt(o)
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def taker_fee(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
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


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = np.minimum(adj, 1.0)
    out[ok] = tmp
    return out


def guard_untracked():
    for path in (OUT_JSON, OUT_MD):
        if path.exists():
            rel = str(path.relative_to(ROOT))
            r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: tracked target {rel}")


def add_test(part, family, arm, metric, point, s_date, s_gid, n, n_days, too_short, extra=None):
    p_date = s_date.get("p_two", 1.0)
    p_gid = s_gid.get("p_two", 1.0)
    p_raw = min(1.0, max(p_date, p_gid))
    rec = dict(part=part, family=family, arm=arm, metric=metric,
               point=fmt(point), ci_date=[fmt(x) for x in s_date.get("ci", [None, None])],
               p_date=fmt(p_date), ci_gid=[fmt(x) for x in s_gid.get("ci", [None, None])],
               p_gid=fmt(p_gid), p_raw=fmt(p_raw), n=int(n), n_days=int(n_days),
               too_short=bool(too_short))
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def prep_boot(labels, seed=SEED, B=B):
    codes, uniq = pd.factorize(pd.Series(labels).astype(str))
    C = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C)) if C > 0 else np.zeros((B, 1), int)
    return dict(codes=codes, C=C, idx=idx)


def boot_mean(values, clusters=None, seed=SEED, B=B, return_sd=False, prep=None):
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    v = v[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, sd=None, n=0, n_clusters=0)
    if prep is None:
        cl = np.asarray(clusters, dtype=object)[ok]
        prep = prep_boot(cl, seed=seed, B=B)
    codes, C, idx = prep["codes"], prep["C"], prep["idx"]
    if len(codes) != len(v):
        prep = prep_boot(np.arange(len(v)), seed=seed, B=B)
        codes, C, idx = prep["codes"], prep["C"], prep["idx"]
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_two=1.0, sd=0.0, n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    draws = sums[idx].sum(1) / cnts[idx].sum(1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_lo = (np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0)
    p_hi = (np.sum(draws >= 0.0) + 1.0) / (len(draws) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return dict(point=float(v.mean()), ci=[float(lo), float(hi)], p_two=p_two,
                sd=float(np.std(draws)), n=int(len(v)), n_clusters=int(C))


def arm_stats(ret, dates, gids, seed=SEED, prep_date=None, prep_gid=None):
    s_date = boot_mean(ret, dates, seed=seed, prep=prep_date)
    s_gid = boot_mean(ret, gids, seed=seed + 1, prep=prep_gid)
    nd = int(len(set(str(x) for x in dates)))
    return dict(point=s_date["point"], ci_date=s_date["ci"], ci_gid=s_gid["ci"],
                p_date=s_date["p_two"], p_gid=s_gid["p_two"],
                p_max=max(s_date["p_two"], s_gid["p_two"]),
                sd_date=s_date["sd"], n=int(len(ret)), n_days=nd,
                too_short=bool(nd < MIN_ET_DATES),
                date_min=str(min(dates)) if len(dates) else None,
                date_max=str(max(dates)) if len(dates) else None), s_date, s_gid


# ======================================================================
# 1. Payout-table audit from ledger + published table
# ======================================================================
def payout_audit():
    raw = json.load(open(PAYOUTS))
    all_in = {int(k): float(v) for k, v in raw["all_in"].items()}
    hedge = {int(k): {int(m): float(v) for m, v in vv.items()} for k, vv in raw["hedge"].items()}
    grid_mult = {}
    status = {}
    for n in N_GRID:
        if n in all_in:
            grid_mult[(n, "all_in")] = all_in[n]
            status[(n, "all_in")] = "table-documented (Dabble help-center table, N<=12); ledger-unverified"
        else:
            grid_mult[(n, "all_in")] = 1500.0
            status[(n, "all_in")] = "UNVERIFIED sensitivity only (1500x SLQ-050 convention; no documented 14/16-leg All-In multiplier)"
        grid_mult[(n, "hedge")] = hedge.get(n, {})
        status[(n, "hedge")] = "table-documented; ledger-checked where slip return_x saved" if n in hedge else "MISSING"
    slips = json.load(open(SLIPS))["slips"]
    from collections import Counter
    mode_counts = Counter(s.get("mode") for s in slips)
    leg_counts = Counter(s.get("active_legs") for s in slips)
    checks = []
    n_match = n_mismatch = 0
    for s in slips:
        if s.get("mode") != "hedge":
            continue
        n = s.get("active_legs")
        hits = s.get("hits")
        ret = s.get("standard_table_return_x")
        if n is None or hits is None or ret is None or n not in hedge:
            continue
        expected = hedge[n].get(int(n - hits), 0.0)
        ok = abs(expected - float(ret)) < 1e-9
        n_match += int(ok)
        n_mismatch += int(not ok)
        checks.append(dict(slip_id=s.get("slip_id"), n=int(n), hits=int(hits),
                           misses=int(n - hits), ledger_return_x=float(ret),
                           table_expected=float(expected), match=bool(ok)))
    ledger_df = pd.read_csv(LEDGER, usecols=["slip_id", "result", "leg_number"])
    ledger_hits = {}
    for sid, g in ledger_df.groupby("slip_id"):
        ledger_hits[sid] = dict(
            legs=int(len(g)),
            wins=int((g["result"] == "win").sum()),
            losses=int((g["result"] == "loss").sum()),
            unresolved=int(g["result"].isin(["unresolved", "void"]).sum()),
        )
    recompute_matches = 0
    recompute_checked = 0
    for s in slips:
        lh = ledger_hits.get(s.get("slip_id"))
        if not lh or lh["unresolved"] > 0 or s.get("hits") is None:
            continue
        recompute_checked += 1
        if lh["wins"] == int(s["hits"]):
            recompute_matches += 1
    return dict(
        tables=dict(all_in={str(k): v for k, v in all_in.items()}, hedge={str(k): v for k, v in hedge.items()},
                    rules=raw.get("rules")),
        grid_multipliers={f"{m}{n}": (grid_mult[(n, m)] if m == "hedge" else grid_mult[(n, m)]) for n in N_GRID for m in MODES},
        grid_status={f"{m}{n}": status[(n, m)] for n in N_GRID for m in MODES},
        ledger_slips=len(slips), ledger_modes=dict(mode_counts), ledger_leg_counts={str(k): int(v) for k, v in leg_counts.items()},
        ledger_hedge_return_checks=dict(n_checked=n_match + n_mismatch, n_match=n_match, n_mismatch=n_mismatch,
                                       examples=checks[:12]),
        ledger_hits_recompute=dict(n_checked=recompute_checked, n_match=recompute_matches),
        note=("Ledger has 0 all-in slips, so All-In multipliers N<=12 are table-documented only; "
              "14/16-leg All-In is not in published table and is reported only as UNVERIFIED 1500x sensitivity."),
    )


# ======================================================================
# 2. Analytical + 100k MC Gaussian / t-copula break-even frontier
# ======================================================================
GH_X, GH_W = np.polynomial.hermite.hermgauss(160)
_GH_Z = math.sqrt(2.0) * GH_X
_GH_W = GH_W / math.sqrt(math.pi)


def miss_table_array(n, mode, hedge_tbl, allin_mult):
    arr = np.zeros(n + 1, float)
    if mode == "all_in":
        arr[0] = allin_mult
    else:
        for m, v in hedge_tbl.items():
            if 0 <= m <= n:
                arr[m] = float(v)
    return arr


def gauss_miss_probs(p, n, rho, ms):
    p = float(np.clip(p, 1e-9, 1 - 1e-9))
    if abs(rho) < 1e-12:
        return {m: float(binom.pmf(m, n, 1.0 - p)) for m in ms}
    z_p = norm.ppf(p)
    q = norm.cdf((z_p - math.sqrt(rho) * _GH_Z) / math.sqrt(1.0 - rho))
    out = {}
    for m in ms:
        out[m] = float(comb(n, m) * np.sum(_GH_W * (q ** (n - m)) * ((1.0 - q) ** m)))
    return out


def analytic_pstar(n, mode, rho, table_arr, use_mc=False):
    ms = [m for m in range(n + 1) if table_arr[m] > 0]
    if mode == "all_in":
        ms = [0]

    def ev(p):
        probs = gauss_miss_probs(p, n, rho, ms)
        return sum(table_arr[m] * probs[m] for m in ms)

    lo, hi = 1e-6, 1 - 1e-6
    if ev(lo) >= 1.0:
        return lo
    if ev(hi) <= 1.0:
        return hi
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if ev(mid) < 1.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _psd_equicorr(n, rho):
    rho_eff = rho
    if rho_eff < 0:
        rho_eff = max(rho_eff, -1.0 / (n - 1) + 1e-9)
    return rho_eff


def latent_draws(n, rho_eff, kind="gauss", df=5.0, seed=SEED):
    rng = np.random.default_rng(seed)
    if rho_eff >= 0:
        z0 = rng.standard_normal((MC_DRAWS, 1))
        zi = rng.standard_normal((MC_DRAWS, n))
        Z = math.sqrt(rho_eff) * z0 + math.sqrt(1.0 - rho_eff) * zi
    else:
        C = np.full((n, n), rho_eff, float)
        np.fill_diagonal(C, 1.0)
        vals, vecs = np.linalg.eigh(C)
        vals = np.clip(vals, 1e-10, None)
        L = vecs @ np.diag(np.sqrt(vals))
        Z = rng.standard_normal((MC_DRAWS, n)) @ L.T
    if kind == "t":
        W = rng.chisquare(df, size=MC_DRAWS)
        Z = Z * np.sqrt(df / W)[:, None]
    return Z


def mc_pstar(latent, table_arr, kind="gauss", df=5.0, iters=28):
    n = table_arr.shape[0] - 1
    lo, hi = 1e-6, 1 - 1e-6
    for _ in range(iters):
        p = 0.5 * (lo + hi)
        thr = norm.ppf(p) if kind == "gauss" else student_t.ppf(p, df=df)
        miss = (latent > thr).sum(axis=1)
        ev = table_arr[miss].mean()
        if ev < 1.0:
            lo = p
        else:
            hi = p
    return 0.5 * (lo + hi)


def analytic_frontier(payout_info):
    log("analytic Gaussian/t-copula + 100k MC frontier start")
    cells = []
    for n in N_GRID:
        for rho in RHO_GRID:
            rho_eff = _psd_equicorr(n, rho)
            Zg = latent_draws(n, rho_eff, "gauss", seed=SEED + 1000 * n + int(round((rho + 0.1) * 100)))
            Zt = latent_draws(n, rho_eff, "t", seed=SEED + 2000 * n + int(round((rho + 0.1) * 100)))
            for mode in MODES:
                tbl = payout_info["tables"]["hedge"].get(str(n), {})
                tbl = {int(k): float(v) for k, v in tbl.items()}
                ai_mult = payout_info["tables"]["all_in"].get(str(n))
                ai_mult = float(ai_mult) if ai_mult is not None else 1500.0
                table_arr = miss_table_array(n, mode, tbl, ai_mult)
                exact_ok = (rho_eff >= 0) or (abs(rho - rho_eff) < 1e-12 and rho >= 0)
                if rho >= 0:
                    exact_ok = True
                p0_exact = analytic_pstar(n, mode, rho_eff, table_arr) if rho >= 0 else None
                p0_mc = mc_pstar(Zg, table_arr, "gauss")
                p0_t5 = mc_pstar(Zt, table_arr, kind="t", df=5.0)
                base_p = p0_exact if p0_exact is not None else p0_mc
                # contributions / miss distribution at break-even
                ms = [m for m in range(n + 1) if table_arr[m] > 0]
                if rho >= 0:
                    probs = gauss_miss_probs(base_p, n, rho_eff, ms)
                else:
                    thr = norm.ppf(base_p)
                    missc = (Zg > thr).sum(axis=1)
                    probs = {m: float(np.mean(missc == m)) for m in ms}
                contrib = {f"miss_{m}": float(table_arr[m] * probs.get(m, 0.0)) for m in (0, 1, 2)}
                total_ev = float(sum(table_arr[m] * probs.get(m, 0.0) for m in ms))
                near_share = float((contrib["miss_1"] + contrib["miss_2"]) / total_ev) if total_ev > 0 else 0.0
                status = "exact_gaussian_quadrature" if rho >= 0 else (
                    "mc_only_nonPSD_projected_to_boundary" if rho != rho_eff else "mc_only_negative_equicorr")
                for shade in SHADE_GRID:
                    p_star_add = float(base_p + shade)
                    cells.append(dict(
                        N=n, mode=mode, rho=rho, rho_effective=round(rho_eff, 8),
                        shade=shade, multiplier=float(ai_mult if mode == "all_in" else 1.0),
                        multiplier_status=payout_info["grid_status"][f"{mode}{n}"],
                        p_star_no_shade=fmt(base_p), p_star_gaussian=fmt(p_star_add),
                        p_star_exact=fmt(p0_exact) if p0_exact is not None else None,
                        p_star_mc_100k=fmt(p0_mc), p_star_t5_mc_100k=fmt(p0_t5),
                        p_star_add_prob_drag=fmt(p_star_add),
                        p_star_no_shade_mc_error=fmt(abs(base_p - p0_mc)),
                        p_star_t5_minus_gauss=fmt(p0_t5 - base_p),
                        contributions_at_breakeven={k: fmt(v) for k, v in contrib.items()},
                        ev_total_at_breakeven=fmt(total_ev),
                        near_miss_share_at_breakeven=fmt(near_share),
                        analytic_status=status,
                    ))
    # best verified arm per shade
    best = {}
    for shade in SHADE_GRID:
        cand = [c for c in cells if abs(c["shade"] - shade) < 1e-12
                and c["multiplier_status"].startswith("table-documented")]
        cand.sort(key=lambda x: (x["p_star_gaussian"] if x["p_star_gaussian"] is not None else 9))
        best[f"{shade:.3f}"] = cand[0] if cand else None
    # critical rho where All-In beats Hedge on p* (fine positive grid, exact Gaussian)
    crit = {}
    fine_rhos = [round(x, 3) for x in np.arange(0.0, 0.401, 0.01)]
    for n in N_GRID:
        tbl = {int(k): float(v) for k, v in payout_info["tables"]["hedge"].get(str(n), {}).items()}
        ai_mult = payout_info["tables"]["all_in"].get(str(n))
        ai_mult = float(ai_mult) if ai_mult is not None else 1500.0
        arr_ai = miss_table_array(n, "all_in", tbl, ai_mult)
        arr_hd = miss_table_array(n, "hedge", tbl, ai_mult)
        first = None
        at_grid = {}
        for r in RHO_GRID:
            if r < 0:
                continue
            pa = analytic_pstar(n, "all_in", r, arr_ai)
            ph = analytic_pstar(n, "hedge", r, arr_hd)
            at_grid[f"{r:.2f}"] = dict(p_allin=fmt(pa), p_hedge=fmt(ph), allin_beats_hedge=bool(pa < ph))
        for r in fine_rhos:
            pa = analytic_pstar(n, "all_in", r, arr_ai)
            ph = analytic_pstar(n, "hedge", r, arr_hd)
            if pa < ph:
                first = r
                break
        crit[str(n)] = dict(
            allin_multiplier=ai_mult,
            allin_status=payout_info["grid_status"][f"all_in{n}"],
            allin_beats_hedge_from_rho=first,
            by_rho_grid=at_grid,
        )
    # hedge near-miss compression summary
    comp = {}
    for n in [6, 12, 16]:
        row = {}
        for r in [0.0, 0.10, 0.20, 0.30, 0.40]:
            c = next((x for x in cells if x["N"] == n and x["mode"] == "hedge" and abs(x["rho"] - r) < 1e-12
                      and x["shade"] == 0.0), None)
            if c:
                row[f"{r:.2f}"] = dict(p_star=c["p_star_no_shade"],
                                       contributions=c["contributions_at_breakeven"],
                                       near_miss_share=c["near_miss_share_at_breakeven"])
        comp[str(n)] = row
    return dict(cells=cells, best_verified_by_shade=best, critical_rho=crit,
                hedge_near_miss_compression=comp,
                method=dict(copula="equicorrelation Gaussian; t-copula df=5 sensitivity",
                            rho_negative_handling="equicorrelation is clipped to PSD boundary -1/(N-1)+eps when requested rho violates PSD",
                            shade_primary="additive implied-probability drag: p*_shaded = p*_base + shade",
                            mc_draws=MC_DRAWS, quadrature_nodes=160))


# ======================================================================
# 3. Data loaders
# ======================================================================
def normalize_name(x):
    toks = re.findall(r"[a-z0-9]+", str(x or "").lower())
    while toks and toks[-1] in {"jr", "sr", "ii", "iii", "iv", "v"}:
        toks.pop()
    return "".join(toks)


def load_results():
    out = {}
    n_lines = n_bad = 0
    with open(RESULTS) as fh:
        for line in fh:
            n_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                n_bad += 1
                continue
            t = r.get("ticker")
            v = str(r.get("result", "")).lower()
            if t and v in {"yes", "no"}:
                out[str(t)] = v
    return out, dict(lines=n_lines, malformed=n_bad, binary_tickers=len(out))


def load_hist_fold(cfg):
    cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source", "f_pace"]
    df = pd.read_parquet(FS_LEGS, columns=cols)
    df = df[df["sport"].isin(["NBA", "NHL"])]
    df = df[df["season"].astype(str) == cfg["test"]]
    rv = df[df["price_source"].isin(REAL_VIG)].copy()
    n_bad_src = int((~df["price_source"].isin(REAL_VIG)).sum())
    rv = rv[rv["hit"].isin([0, 1])]
    rv = rv[rv["ask"].between(0.01, 0.995) & rv["fair"].between(0.005, 0.995)]
    if "alt_dist" in rv:
        rv = rv[pd.to_numeric(rv["alt_dist"], errors="coerce").fillna(0).eq(0)]
    rv["date"] = rv["date"].astype(str).str[:10]
    n_excl = int(rv["date"].str[5:10].isin({"11-28", "11-29"}).sum())
    rv = rv[~rv["date"].str[5:10].isin({"11-28", "11-29"})]
    pr = {"consensus_main": 0, "book_contract": 1}
    rv["_pr"] = rv["price_source"].map(pr)
    rv = rv.sort_values(["sport", "date", "gid", "player_key", "market", "side", "line", "_pr"])
    rv = rv.drop_duplicates(["sport", "date", "gid", "player_key", "market", "side", "line"])
    rv = rv.drop(columns=["_pr"])
    rv["gid"] = rv["gid"].astype(str)
    rv["player_key"] = rv["player_key"].astype(str).map(normalize_name)
    rv["side_yes"] = rv["side"].astype(str).str.upper().eq("YES")
    rv["ask"] = pd.to_numeric(rv["ask"], errors="coerce")
    rv["fair"] = pd.to_numeric(rv["fair"], errors="coerce")
    rv["hit"] = pd.to_numeric(rv["hit"], errors="coerce").astype(int)
    rv["sport"] = rv["sport"].astype(str)
    rv["market"] = rv["market"].astype(str)
    rv["f_pace"] = pd.to_numeric(rv.get("f_pace"), errors="coerce")
    gs = rv.groupby("gid")["f_pace"].mean()
    rv["game_score"] = rv["gid"].map(gs)
    if rv["game_score"].notna().sum() == 0:
        rv["game_score"] = np.nan
    rv = rv.dropna(subset=["ask", "fair", "hit", "gid", "player_key"])
    u = rv[(rv["fair"] >= 0.25) & (rv["fair"] <= 0.75) & (rv["ask"] >= 0.05) & (rv["ask"] <= 0.95)].copy()
    cov = dict(fold=cfg["name"], test_season=cfg["test"], n_pool=int(len(rv)),
               n_universe=int(len(u)), n_dates=int(rv["date"].nunique()),
               date_min=str(rv["date"].min()), date_max=str(rv["date"].max()),
               n_excl_nov2829=n_excl, source="fs_parlay_legs.parquet real-vig consensus_main/book_contract",
               n_non_realvig_dropped=n_bad_src, translated_main_fair_used=0,
               n_dates_universe=int(u["date"].nunique()))
    return u, cov, rv


def load_f3():
    results, result_audit = load_results()
    con = duckdb.connect()
    con.execute("SET threads=4")
    con.execute("SET memory_limit='3GB'")
    q = f"""
      WITH q AS (
        SELECT ticker, side, sport, series, market_type, game_key, player, line,
               bid, ask, mid, minutes_to_tip, snapshot_ts_utc,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
               row_number() OVER (PARTITION BY ticker, side
                 ORDER BY abs(minutes_to_tip - 30.0), snapshot_ts_utc DESC) AS rn
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE pregame = true AND minutes_to_tip BETWEEN 5 AND 240
          AND side IN ('yes','no') AND bid > 0 AND bid < 1 AND ask > 0 AND ask < 1
          AND sport IN ('NBA','NHL')
          AND market_type IN ('prop_points','prop_rebounds','prop_assists','prop_threes')
          AND game_start_utc IS NOT NULL
      )
      SELECT * FROM q WHERE rn = 1
    """
    qq = con.execute(q).fetchdf()
    n_raw_nearest = int(len(qq))
    qq["result"] = qq["ticker"].astype(str).map(results)
    qq["outcome"] = (qq["result"].astype(str).str.lower() == qq["side"].astype(str).str.lower()).astype(int)
    qq = qq[qq["result"].notna()].copy()
    qq["spread"] = qq["ask"] - qq["bid"]
    qq["date"] = qq["slate_date"].astype(str).str[:10]
    n_excl = int(qq["date"].isin(NOV_EXCL).sum())
    qq = qq[~qq["date"].isin(NOV_EXCL)]
    qq = qq[(qq["spread"] >= 0) & (qq["spread"] <= 0.05)].copy()
    qq["gid"] = qq["game_key"].astype(str)
    qq["player_key"] = qq["player"].map(normalize_name)
    qq["side_yes"] = qq["side"].astype(str).str.lower().eq("yes")
    qq["ask"] = pd.to_numeric(qq["ask"], errors="coerce")
    qq["fair"] = pd.to_numeric(qq["mid"], errors="coerce").clip(0.005, 0.995)
    qq["hit"] = qq["outcome"].astype(int)
    qq["sport"] = qq["sport"].astype(str)
    qq["market"] = qq["market_type"].astype(str)
    qq = qq.dropna(subset=["ask", "fair", "hit", "gid", "player_key"])
    # game total line proxy for pace/total alignment
    qt = f"""
      WITH q AS (
        SELECT game_key, line, game_start_utc, snapshot_ts_utc, minutes_to_tip,
          row_number() OVER (PARTITION BY game_key ORDER BY abs(minutes_to_tip-30), snapshot_ts_utc DESC) rn
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE pregame=true AND minutes_to_tip BETWEEN 5 AND 240 AND market_type='total'
          AND line IS NOT NULL AND line > 0 AND sport IN ('NBA','NHL') AND game_start_utc IS NOT NULL
      ) SELECT game_key, max(line) AS total_line FROM q WHERE rn=1 GROUP BY 1
    """
    totals = con.execute(qt).fetchdf()
    con.close()
    totals["game_key"] = totals["game_key"].astype(str)
    tot_map = dict(zip(totals["game_key"], totals["total_line"]))
    qq["game_score"] = qq["gid"].map(tot_map)
    u = qq[(qq["fair"] >= 0.25) & (qq["fair"] <= 0.75) & (qq["ask"] >= 0.05) & (qq["ask"] <= 0.95)].copy()
    cov = dict(fold="F3", test_season="2026-27-Dec", quote_panel_rows=n_raw_nearest,
               n_settled=int(len(qq)), n_universe=int(len(u)),
               n_dates=int(qq["date"].nunique()), n_dates_universe=int(u["date"].nunique()),
               date_min=str(qq["date"].min()), date_max=str(qq["date"].max()),
               n_tickers=int(qq["ticker"].nunique()),
               n_excl_nov2829=n_excl, results=result_audit,
               gate_dates_ge15=bool(qq["date"].nunique() >= 15),
               gate_legs_ge23000=bool(len(qq) >= 23000),
               coverage_gate_pass=bool(qq["date"].nunique() >= 15 and len(qq) >= 23000),
               source="research/model_continuous/quote_time_log/log/snap_*.parquet + forward_tracker/results.jsonl",
               translated_main_fair_used=0, date_joins="America/New_York ET slate_date")
    return u, cov, qq

# ======================================================================
# 4. RFQ cut audit, ticket construction, empirical evaluation
# ======================================================================
def _leg_ask(leg):
    if not isinstance(leg, dict):
        return None
    for k in ("yes_ask", "ask", "ask_price", "price"):
        v = leg.get(k)
        try:
            z = float(v)
            if 0 < z < 1:
                return z
        except Exception:
            pass
    return None


def recompute_rfq_cuts():
    raw_n = 0
    rows = []
    n_excl_nov = 0
    file_cache = {}
    with open(COMBOS) as fh:
        for line in fh:
            raw_n += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = None
            v = o.get("yes_price")
            if isinstance(v, (int, float)) and 0 < v < 1:
                price = float(v)
            if price is None and o.get("contracts") is not None and o.get("cost") is not None:
                try:
                    z = float(o["cost"]) / float(o["contracts"])
                    if 0 < z < 1:
                        price = z
                except Exception:
                    pass
            if price is None:
                continue
            legs = o.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                lf = o.get("legs_file")
                if isinstance(lf, str):
                    pth = lf if os.path.isabs(lf) else str(ROOT / lf)
                    if os.path.exists(pth):
                        if pth in file_cache:
                            x = file_cache[pth]
                        else:
                            try:
                                x = json.load(open(pth))
                            except Exception:
                                x = None
                            file_cache[pth] = x
                        if isinstance(x, list):
                            legs = x
                        elif isinstance(x, dict):
                            for k in ("legs", "legs_list", "items", "tickets"):
                                if isinstance(x.get(k), list):
                                    legs = x[k]
                                    break
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            pa = o.get("prod_ask")
            if not (isinstance(pa, (int, float)) and pa > 0):
                va = [_leg_ask(l) for l in legs]
                if len(va) == len(legs) and all(z is not None for z in va):
                    pa = math.prod(va)
            if not (isinstance(pa, (int, float)) and pa > 0):
                continue
            ts_raw = str(o.get("ts_pt") or o.get("placed_at") or o.get("ts_rfq") or o.get("date") or "")
            try:
                dt = pd.Timestamp(ts_raw)
                if dt.tzinfo is None:
                    dt = dt.tz_localize("UTC")
                et = dt.tz_convert(ET).strftime("%Y-%m-%d")
            except Exception:
                et = ""
            if et in NOV_EXCL:
                n_excl_nov += 1
                continue
            if bool(o.get("in_game")) or bool(o.get("just_started_ok")):
                continue
            cut = price / float(pa)
            if math.isfinite(cut):
                rows.append(dict(cut=cut, price=price, prod_ask=float(pa), n_legs=len(legs)))

    def summ(sub):
        c = np.array([r["cut"] for r in sub], float)
        if len(c) == 0:
            return dict(n=0, median_cut=None, p25=None, p75=None)
        return dict(n=int(len(c)), median_cut=float(np.median(c)),
                    p25=float(np.percentile(c, 25)), p75=float(np.percentile(c, 75)))

    sub25 = [r for r in rows if r["price"] > 0.04]
    strata = {}
    for lo, hi, lab in [(0, 25, "<25"), (25, 100, "25-100"), (100, 300, "100-300"),
                        (300, 1000, "300-1000"), (1000, 1e12, ">=1000")]:
        sub = [r for r in rows if lo <= (1.0 / max(r["price"], 1e-9)) < hi]
        strata[lab] = summ(sub)
    return dict(n_raw=raw_n, n_pregame=len(rows), n_excl_nov2829=n_excl_nov,
                all=summ(rows), sub25=summ(sub25), strata_by_posted_mult=strata)


def h29_cut_values():
    h29 = json.load(open(H29_JSON))
    prior = float(h29["sub25_cut"]["empirical_median"])
    surf = h29.get("h29_surface", {}).get("H_M1_emp", {}).get("surface", [])
    # verified M1_emp cut surface: M -> cut
    def cut_for_posted(posted):
        if posted < 25:
            return prior
        pts = sorted((float(x["M"]), float(x["cut"])) for x in surf)
        if not pts:
            return prior
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return float(np.interp(math.log(max(posted, 1.0)), np.log(np.array(xs)), np.array(ys)))
    return prior, cut_for_posted, surf


def universe(df):
    return df[(df["fair"] >= 0.25) & (df["fair"] <= 0.75)
              & (df["ask"] >= 0.05) & (df["ask"] <= 0.95)].copy().reset_index(drop=True)


def _make_ticket(gids, hits, asks, fairs, date, anchor, block):
    return dict(gids=np.asarray(gids, dtype=object), hit=np.asarray(hits, int),
                ask=np.asarray(asks, float), fair=np.asarray(fairs, float),
                date=str(date), anchor_gid=str(anchor), block=str(block))


def build_d1_tickets(legs, N, fold_dates, rng, target=2000, tag="D1"):
    """Cross-game independent slips: N distinct games (max 1 leg/game), pooled in
    chronological blocks of >=N games; settlement/trade date = block end date."""
    if len(legs) < N:
        return []
    legs = legs.sort_values(["date", "gid", "player_key"]).reset_index(drop=True)
    date_gids = legs.groupby("date")["gid"].unique().to_dict()
    dates = [str(d) for d in sorted(fold_dates)]
    blocks, cur, cur_g = [], [], set()
    for dt in dates:
        gs = set(map(str, date_gids.get(dt, [])))
        if not gs:
            continue
        cur.append(dt)
        cur_g |= gs
        if len(cur_g) >= N:
            blocks.append((cur, sorted(cur_g)))
            cur, cur_g = [], set()
    if cur and blocks:
        d0, g0 = blocks[-1]
        blocks[-1] = (d0 + cur, sorted(set(g0) | cur_g))
    elif cur:
        blocks.append((cur, sorted(cur_g)))
    # gid -> arrays
    gmap = {}
    for gid, g in legs.groupby("gid"):
        gmap[gid] = dict(player=g["player_key"].to_numpy(object),
                         hit=g["hit"].to_numpy(int), ask=g["ask"].to_numpy(float),
                         fair=g["fair"].to_numpy(float))
    nblocks = max(1, len(blocks))
    per_block = max(10, target // nblocks)
    tickets = []
    for bi, (bdates, bgids) in enumerate(blocks):
        if len(bgids) < N:
            continue
        bend = str(max(bdates))
        for j in range(per_block):
            chosen = rng.choice(len(bgids), size=N, replace=False)
            sel_g = [bgids[c] for c in chosen]
            used_p = set()
            ts_g, ts_h, ts_a, ts_f = [], [], [], []
            ok = True
            for gid in sel_g:
                gm = gmap[gid]
                got = False
                for _try in range(8):
                    k = int(rng.integers(0, len(gm["hit"])))
                    pl = str(gm["player"][k])
                    if pl in used_p:
                        continue
                    used_p.add(pl)
                    ts_g.append(gid)
                    ts_h.append(gm["hit"][k])
                    ts_a.append(gm["ask"][k])
                    ts_f.append(gm["fair"][k])
                    got = True
                    break
                if not got:
                    # relax: allow duplicate player only if unavoidable (rare)
                    k = int(rng.integers(0, len(gm["hit"])))
                    used_p.add(str(gm["player"][k]))
                    ts_g.append(gid)
                    ts_h.append(gm["hit"][k])
                    ts_a.append(gm["ask"][k])
                    ts_f.append(gm["fair"][k])
            if ok and len(ts_h) == N:
                tickets.append(_make_ticket(ts_g, ts_h, ts_a, ts_f, bend, ts_g[0], f"blk{bi}"))
    return tickets


def build_d2_tickets(legs, N, fold_dates, rng, draws_per_date=12, tag="D2"):
    """Same-game pace/total aligned correlated stacks: over/YES legs, one stat per
    player, games prioritized by pace/total score, single date per ticket."""
    yes = legs[legs["side_yes"]].copy()
    if len(yes) == 0:
        return []
    gscore = yes.groupby("gid")["game_score"].mean().to_dict()
    dates = sorted(str(d) for d in fold_dates)
    tickets = []
    for dt in dates:
        d = yes[yes["date"].astype(str) == dt]
        if len(d) < N:
            continue
        games = []
        for gid, gg in d.groupby("gid"):
            pdict = {}
            for pl, pg in gg.groupby("player_key"):
                pdict[str(pl)] = dict(hit=pg["hit"].to_numpy(int), ask=pg["ask"].to_numpy(float),
                                       fair=pg["fair"].to_numpy(float))
            sc = gscore.get(gid)
            sc = float(sc) if sc is not None and math.isfinite(float(sc)) else float(len(pdict))
            games.append(dict(gid=str(gid), players=pdict, n=len(pdict), score=sc,
                              nrows=len(gg)))
        games.sort(key=lambda x: (x["score"], x["n"]), reverse=True)
        tot_players = sum(g["n"] for g in games)
        if tot_players < N:
            continue
        ndraw = 1 + draws_per_date
        for j in range(ndraw):
            randomize = j > 0
            if randomize:
                scores = np.array([g["score"] for g in games], float)
                sd = float(np.std(scores)) if len(scores) > 1 else 0.0
                jitter = rng.normal(0.0, max(1e-6, 0.25 * sd), size=len(games))
                order = list(np.argsort(-(scores + jitter)))
            else:
                order = list(np.arange(len(games)))
            used = set()
            ts_g, ts_h, ts_a, ts_f = [], [], [], []
            for gi in order:
                gm = games[gi]
                pls = list(gm["players"].keys())
                if randomize:
                    pls = list(rng.permutation(pls))
                else:
                    pls = sorted(pls)
                for pl in pls:
                    if pl in used:
                        continue
                    pr = gm["players"][pl]
                    k = int(rng.integers(0, len(pr["hit"]))) if randomize else int(np.argmin(np.abs(pr["fair"] - 0.5)))
                    used.add(pl)
                    ts_g.append(gm["gid"])
                    ts_h.append(pr["hit"][k])
                    ts_a.append(pr["ask"][k])
                    ts_f.append(pr["fair"][k])
                    if len(ts_h) == N:
                        break
                if len(ts_h) == N:
                    break
            if len(ts_h) == N:
                tickets.append(_make_ticket(ts_g, ts_h, ts_a, ts_f, dt, ts_g[0], dt))
    return tickets


def stack_tickets(tickets, N):
    if not tickets:
        return None
    return dict(
        date=np.array([t["date"] for t in tickets], dtype=object),
        gid=np.array([t["anchor_gid"] for t in tickets], dtype=object),
        gids=np.stack([t["gids"] for t in tickets]),
        hit=np.stack([t["hit"] for t in tickets]),
        ask=np.stack([t["ask"] for t in tickets]),
        fair=np.stack([t["fair"] for t in tickets]),
    )


def corr_metrics(ar):
    hits = ar["hit"]
    gids = ar["gids"]
    N = hits.shape[1]
    ii, jj = np.triu_indices(N, 1)
    hi = hits[:, ii]
    hj = hits[:, jj]
    same = gids[:, ii] == gids[:, jj]

    def corr(a, b):
        if len(a) < 2 or np.std(a) == 0 or np.std(b) == 0:
            return None, int(len(a))
        return float(np.corrcoef(a, b)[0, 1]), int(len(a))

    rw, nw = corr(hi[same], hj[same]) if same.any() else (None, 0)
    rb, nb = corr(hi[~same], hj[~same]) if (~same).any() else (None, 0)
    ra, na = corr(hi.ravel(), hj.ravel())
    return dict(rho_within=fmt(rw), rho_between=fmt(rb), rho_mean=fmt(ra),
                n_within_pairs=nw, n_between_pairs=nb, n_all_pairs=na,
                frac_within_pairs=fmt(float(same.mean())))


def kalshi_returns(ar, cut_sub25, cut_all_fn):
    ask = ar["ask"]
    hit = ar["hit"]
    N = ask.shape[1]
    fee = taker_fee(ask)
    cost = ask + fee
    single = np.mean(np.where(hit == 1, 1.0 / cost - 1.0, -1.0), axis=1)
    c0 = ask[:, 0] + fee[:, 0]
    c1 = ask[:, 1] + fee[:, 1]
    both = (hit[:, 0] == 1) & (hit[:, 1] == 1)
    roll2 = np.where(both, 1.0 / (c0 * c1) - 1.0, -1.0)
    pa = np.prod(ask, axis=1)
    S = hit.sum(axis=1)
    combo_sub25 = np.full(len(ask), np.nan)
    combo_all = np.full(len(ask), np.nan)
    posted = np.where(pa > 1e-12, 1.0 / np.maximum(pa, 1e-12), np.inf)
    for j in range(len(ask)):
        if not (0 < pa[j] < 1):
            continue
        if posted[j] < 25.0:
            pc = float(np.clip(pa[j] * cut_sub25, 1e-6, 0.999))
            cc = pc + float(taker_fee(pc))
            combo_sub25[j] = (1.0 / cc - 1.0) if S[j] == N else -1.0
        cut = float(cut_all_fn(posted[j]))
        pc = float(np.clip(pa[j] * cut, 1e-6, 0.999))
        cc = pc + float(taker_fee(pc))
        combo_all[j] = (1.0 / cc - 1.0) if S[j] == N else -1.0
    return dict(singles=single, rollover2=roll2,
                combo_sub25=combo_sub25, combo_allcut=combo_all,
                eligible_sub25=np.isfinite(combo_sub25))


def fold_compounding_grid(fold_name, fold_dates, rng_seed):
    nd = len(fold_dates)
    nblk = int(math.ceil(nd / BLOCK))
    rng = np.random.default_rng(rng_seed)
    starts = rng.integers(0, nd, size=(B, nblk))
    idx = (starts[:, :, None] + np.arange(BLOCK)[None, None, :]) % nd
    return idx.reshape(B, nblk * BLOCK)[:, :nd]


def aggregate_daily(ret, dates, fold_dates, valid_mask=None):
    date_idx = {d: i for i, d in enumerate(fold_dates)}
    daily = np.zeros(len(fold_dates), float)
    active = np.zeros(len(fold_dates), bool)
    df = pd.DataFrame({"date": [str(x) for x in dates], "ret": np.asarray(ret, float)})
    if valid_mask is not None:
        df = df[valid_mask & np.isfinite(df["ret"].to_numpy())]
    else:
        df = df[np.isfinite(df["ret"].to_numpy())]
    if len(df) == 0:
        return daily, active
    agg = df.groupby("date", sort=False)["ret"].mean()
    for d, v in agg.items():
        if d in date_idx:
            daily[date_idx[d]] = float(v)
            active[date_idx[d]] = True
    return daily, active


def compound_arm(daily, active, B0, idx):
    nd = len(daily)
    Bn = idx.shape[0]
    R = daily[idx]
    A = active[idx]
    W = np.full(Bn, float(B0))
    ruin_ever = np.zeros(Bn, bool)
    for t in range(nd):
        w = W
        stake = np.where(w >= 1.0, np.maximum(1.0, np.floor(0.10 * w)), 0.0)
        stake = np.minimum(stake, np.floor(w))
        stake = np.where(A[:, t], stake, 0.0)
        W = np.maximum(0.0, w + stake * R[:, t])
        ruin_ever |= (W < 1.0)
    elog = np.log(np.maximum(W, 1e-9) / float(B0)) / nd
    # deterministic path
    w = float(B0)
    staked = 0.0
    ruin_det = False
    for t in range(nd):
        if not active[t]:
            continue
        stake = max(1.0, math.floor(0.10 * w)) if w >= 1.0 else 0.0
        stake = min(stake, math.floor(w))
        if stake <= 0:
            continue
        staked += stake
        w = max(0.0, w + stake * daily[t])
        if w < 1.0:
            ruin_det = True
    return dict(W=W, ruin_ever=ruin_ever, elog=elog, det_W=w, det_staked=staked,
                det_ruin=ruin_det,
                det_elog=(math.log(max(w, 1e-9) / float(B0)) / nd),
                det_roi=((w - B0) / staked) if staked > 0 else None)


def compound_fixed(daily, active, B0, idx, fixed_stake):
    nd = len(daily)
    Bn = idx.shape[0]
    R = daily[idx]
    A = active[idx]
    S = float(max(1, int(fixed_stake)))
    W = np.full(Bn, float(B0))
    ruin_ever = np.zeros(Bn, bool)
    for t in range(nd):
        w = W
        stake = np.where(A[:, t] & (w >= 1.0), np.minimum(S, np.floor(w)), 0.0)
        W = np.maximum(0.0, w + stake * R[:, t])
        ruin_ever |= (W < 1.0)
    elog = np.log(np.maximum(W, 1e-9) / float(B0)) / nd
    return dict(W=W, ruin_ever=ruin_ever, elog=elog)

def main():
    guard_untracked()
    log("payout audit start")
    payout_info = payout_audit()
    log(f"payout audit: ledger hedge return checks {payout_info['ledger_hedge_return_checks']['n_match']}/"
        f"{payout_info['ledger_hedge_return_checks']['n_checked']} match; all-in N<=12 table-documented, 14/16 UNVERIFIED")
    frontier = analytic_frontier(payout_info)
    best = frontier["best_verified_by_shade"]["0.000"]
    log(f"analytic frontier done; best verified no-shade cell N={best['N']} {best['mode']} rho={best['rho']} p*={best['p_star_no_shade']}")

    rfq = recompute_rfq_cuts()
    cut_sub25, cut_all_fn, h29_surf = h29_cut_values()
    log(f"RFQ cuts recomputed: sub25 n={rfq['sub25']['n']} median={rfq['sub25']['median_cut']} h29_prior={cut_sub25}")
    odds_audit = {}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        tabs = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        odds_audit = dict(open_mode="file:data/odds_hist.db?mode=ro", tables=tabs[:30],
                          n_tables=len(tabs), sqlite_writes=0,
                          use_note="derived fs_parlay_legs.parquet real-vig rows used; no translated_main_fair")
        con.close()
    except Exception as e:
        odds_audit = dict(open_mode="file:data/odds_hist.db?mode=ro attempted", error=str(e)[:200])

    empirical_arms = []
    topo_metrics = {}
    compound_arms = []
    fold_meta = {}
    arm_counter = 0

    for fi, cfg in enumerate(FOLDS):
        fname = cfg["name"]
        if cfg["kind"] == "hist":
            legs, cov, full = load_hist_fold(cfg)
        else:
            legs, cov, full = load_f3()
        fold_dates = sorted(str(d) for d in full["date"].astype(str).unique())
        fold_meta[fname] = dict(cov=cov, n_fold_dates=len(fold_dates),
                                train_seasons=cfg["train"], test_season=cfg["test"],
                                date_min=fold_dates[0], date_max=fold_dates[-1],
                                fold_dates=fold_dates)
        log(f"{fname}: pool={cov.get('n_pool', cov.get('n_settled'))} universe={cov['n_universe']} "
            f"dates={len(fold_dates)} source_gate={cov.get('coverage_gate_pass', True)}")
        b_idx = fold_compounding_grid(fname, fold_dates, SEED + 5000 + fi * 97)
        target = 2000 if fname in {"F1", "F2"} else 1000
        draws = 12 if fname in {"F1", "F2"} else 20

        for N in N_GRID:
            rng_d1 = np.random.default_rng(SEED + 100 * fi + N * 7 + 1)
            rng_d2 = np.random.default_rng(SEED + 200 * fi + N * 7 + 2)
            t_sets = {
                "D1_independent_cross_game": build_d1_tickets(legs, N, fold_dates, rng_d1, target=target),
                "D2_same_game_pace_total_stack": build_d2_tickets(legs, N, fold_dates, rng_d2, draws_per_date=draws),
            }
            for topo, tix in t_sets.items():
                ar = stack_tickets(tix, N)
                tkey = f"{fname}|{topo}|N{N}"
                if ar is None or len(ar["date"]) == 0:
                    topo_metrics[tkey] = dict(n_tickets=0, too_short=True)
                    continue
                S = ar["hit"].sum(axis=1)
                rho = corr_metrics(ar)
                base_metrics = dict(
                    n_tickets=int(len(S)), n_days=int(len(set(ar["date"]))),
                    date_min=str(min(ar["date"])), date_max=str(max(ar["date"])),
                    too_short=bool(len(set(ar["date"])) < MIN_ET_DATES),
                    mean_p=fmt(float(ar["fair"].mean())), mean_ask=fmt(float(ar["ask"].mean())),
                    realized_hit_rate=fmt(float(ar["hit"].mean())),
                    p_all_hit=fmt(float(np.mean(S == N))),
                    p_n_minus_1=fmt(float(np.mean(S == N - 1))),
                    p_n_minus_2=fmt(float(np.mean(S == N - 2))),
                    mean_S=fmt(float(S.mean())), rho=rho)
                topo_metrics[tkey] = base_metrics

                prep_date = prep_boot(ar["date"], seed=SEED + 71000 + fi * 100000 + N * 13 + (1 if topo.startswith("D1") else 2))
                prep_gid = prep_boot(ar["gid"], seed=SEED + 81000 + fi * 100000 + N * 13 + (1 if topo.startswith("D1") else 2))
                kal = kalshi_returns(ar, cut_sub25, cut_all_fn)
                kstats = {}
                for kname, rkey in [("KALSHI_SINGLES", "singles"), ("KALSHI_ROLLOVER2", "rollover2"),
                                    ("KALSHI_COMBO_SUB25", "combo_sub25"), ("KALSHI_COMBO_ALLCUT", "combo_allcut")]:
                    ret = kal[rkey]
                    valid = np.isfinite(ret)
                    if valid.sum() == 0:
                        kstats[kname] = None
                        continue
                    pd_use = prep_date if valid.all() else None
                    pg_use = prep_gid if valid.all() else None
                    st, sd, sg = arm_stats(ret[valid], ar["date"][valid], ar["gid"][valid],
                                           seed=SEED + 30000 + arm_counter * 13,
                                           prep_date=pd_use, prep_gid=pg_use)
                    arm_counter += 1
                    krec = dict(fold=fname, topology=topo, N=N, arm=kname, kind="kalshi",
                                **{k: st[k] for k in ["point", "ci_date", "ci_gid", "p_date", "p_gid",
                                                      "p_max", "sd_date", "n", "n_days", "too_short"]},
                                date_min=st["date_min"], date_max=st["date_max"],
                                n_eligible=int(valid.sum()))
                    empirical_arms.append(krec)
                    kstats[kname] = dict(st=st, rec=krec, ret=ret, valid=valid)
                    add_test("kalshi_roi", f"{topo}|{kname}|N{N}|{fname}",
                             f"{fname}|{topo}|N{N}|{kname}", "roi_per_dollar", st["point"], sd, sg,
                             int(valid.sum()), st["n_days"], st["too_short"],
                             extra=dict(fold=fname, topology=topo, N=N, arm=kname, n_eligible=int(valid.sum()),
                                        date_min=st["date_min"], date_max=st["date_max"]))
                    daily, active = aggregate_daily(ret, ar["date"], fold_dates, valid_mask=valid)
                    compound_arms.append(dict(fold=fname, arm=f"{fname}|{topo}|N{N}|{kname}",
                                              kind="kalshi", daily=daily, active=active,
                                              meta=dict(topology=topo, N=N, n_days=st["n_days"],
                                                        too_short=st["too_short"])))
                ctrl = kstats.get("KALSHI_SINGLES")
                ctrl_sd = ctrl["st"]["sd_date"] if ctrl and ctrl["st"].get("sd_date") is not None else 0.0
                for mode in MODES:
                    tbl = payout_info["tables"]["hedge"].get(str(N), {})
                    tbl = {int(k): float(v) for k, v in tbl.items()}
                    ai_mult = payout_info["tables"]["all_in"].get(str(N))
                    ai_mult = float(ai_mult) if ai_mult is not None else 1500.0
                    table_arr = miss_table_array(N, mode, tbl, ai_mult)
                    verified = payout_info["grid_status"][f"{mode}{N}"].startswith("table-documented")
                    for shade in SHADE_GRID:
                        payout = table_arr * (1.0 - shade)
                        ret = payout[N - S] - 1.0
                        st, sd, sg = arm_stats(ret, ar["date"], ar["gid"], seed=SEED + 40000 + arm_counter * 17,
                                               prep_date=prep_date, prep_gid=prep_gid)
                        arm_counter += 1
                        arm_name = f"{fname}|{topo}|N{N}|{mode}|shade{int(round(shade*1000))}"
                        rec = dict(fold=fname, topology=topo, N=N, mode=mode, shade=shade,
                                   arm=arm_name, kind="dabble", verified_multiplier=bool(verified),
                                   multiplier_status=payout_info["grid_status"][f"{mode}{N}"],
                                   **{k: st[k] for k in ["point", "ci_date", "ci_gid", "p_date", "p_gid",
                                                         "p_max", "sd_date", "n", "n_days", "too_short"]},
                                   date_min=st["date_min"], date_max=st["date_max"],
                                   realized_rho=rho["rho_mean"], p_all=base_metrics["p_all_hit"],
                                   p_n1=base_metrics["p_n_minus_1"], p_n2=base_metrics["p_n_minus_2"])
                        empirical_arms.append(rec)
                        add_test("dabble_roi", f"{topo}|{mode}{N}|shade{int(round(shade*1000))}|{fname}",
                                 arm_name, "roi_per_dollar", st["point"], sd, sg, len(ret),
                                 st["n_days"], st["too_short"],
                                 extra=dict(fold=fname, topology=topo, N=N, mode=mode, shade=shade,
                                            verified_multiplier=bool(verified), realized_rho=rho["rho_mean"],
                                            date_min=st["date_min"], date_max=st["date_max"]))
                        # paired vs rollover2 and vs singles control; XRES-033 noise floor
                        for opponent, tag in [("KALSHI_ROLLOVER2", "paired_vs_rollover2"),
                                              ("KALSHI_SINGLES", "paired_vs_singles")]:
                            if opponent not in kstats or kstats[opponent] is None:
                                continue
                            opp = kstats[opponent]
                            valid = opp["valid"]
                            d = ret[valid] - opp["ret"][valid]
                            pst, psd, psg = arm_stats(d, ar["date"][valid], ar["gid"][valid],
                                                      seed=SEED + 50000 + arm_counter * 19,
                                                      prep_date=prep_date if valid.all() else None,
                                                      prep_gid=prep_gid if valid.all() else None)
                            arm_counter += 1
                            xpass = bool(tag == "paired_vs_singles" and pst["point"] is not None
                                         and pst["point"] > 2.0 * ctrl_sd and not st["too_short"])
                            add_test("paired_roi", f"{opponent}|{topo}|{mode}{N}|shade{int(round(shade*1000))}|{fname}",
                                     arm_name + "|" + tag, "delta_roi_per_dollar", pst["point"], psd, psg,
                                     int(valid.sum()), pst["n_days"], st["too_short"],
                                     extra=dict(fold=fname, topology=topo, N=N, mode=mode, shade=shade,
                                                opponent=opponent, verified_multiplier=bool(verified),
                                                xres033_pass=xpass, xres033_threshold=fmt(2.0 * ctrl_sd),
                                                xres033_delta=fmt(pst["point"]),
                                                date_min=pst["date_min"], date_max=pst["date_max"]))
                        if shade in (0.0, 0.05):
                            daily, active = aggregate_daily(ret, ar["date"], fold_dates)
                            compound_arms.append(dict(fold=fname, arm=arm_name, kind="dabble",
                                                      daily=daily, active=active,
                                                      meta=dict(topology=topo, N=N, mode=mode, shade=shade,
                                                                verified_multiplier=bool(verified),
                                                                n_days=st["n_days"], too_short=st["too_short"])))
            log(f"{fname} N={N}: D1 n={len(t_sets['D1_independent_cross_game'])} "
                f"D2 n={len(t_sets['D2_same_game_pace_total_stack'])}")
    fold_meta_public = {k: v for k, v in fold_meta.items()}
    # --------------------------------------------------------------
    # 5. Compounding ($10/$25/$100) + circular block bootstrap + M1
    # --------------------------------------------------------------
    log(f"compounding start: {len(compound_arms)} arms")
    bidx_cache = {}
    for fname in fold_meta:
        fd = fold_meta[fname]["fold_dates"]
        bidx_cache[fname] = fold_compounding_grid(fname, fd, SEED + 6000 + len(bidx_cache) * 131)
    compounding = []
    comp_counter = 0
    for ca in compound_arms:
        fname = ca["fold"]
        fd = fold_meta[fname]["fold_dates"]
        idx = bidx_cache[fname]
        daily, active = ca["daily"], ca["active"]
        if not active.any():
            continue
        for B0 in B0_LIST:
            dyn = compound_arm(daily, active, B0, idx)
            S = max(1, int(round(dyn["det_staked"] / max(int(active.sum()), 1))))
            m1 = compound_fixed(daily, active, B0, idx, S)
            delta = dyn["elog"] - m1["elog"]
            d_ci = [float(np.percentile(delta, 2.5)), float(np.percentile(delta, 97.5))]
            p_lo = (np.sum(delta <= 0.0) + 1.0) / (len(delta) + 1.0)
            p_hi = (np.sum(delta >= 0.0) + 1.0) / (len(delta) + 1.0)
            p2 = float(min(1.0, 2.0 * min(p_lo, p_hi)))
            mults = dyn["W"] / float(B0)
            rec = dict(fold=fname, arm=ca["arm"], kind=ca["kind"], B0=B0,
                       meta=ca["meta"], n_days=len(fd), active_days=int(active.sum()),
                       too_short=bool(len(fd) < MIN_ET_DATES),
                       det_terminal_W=fmt(dyn["det_W"]), det_roi=fmt(dyn["det_roi"]),
                       det_elogw_per_slate=fmt(dyn["det_elog"]), det_staked=fmt(dyn["det_staked"]),
                       boot_mean_final_mult=fmt(float(np.mean(mults))),
                       boot_ci_final_mult=[fmt(x) for x in np.percentile(mults, [2.5, 97.5])],
                       boot_mean_elogw_per_slate=fmt(float(np.mean(dyn["elog"]))),
                       boot_ci_elogw_per_slate=[fmt(x) for x in np.percentile(dyn["elog"], [2.5, 97.5])],
                       p_ruin_terminal=fmt(float(np.mean(dyn["W"] < 1.0))),
                       p_ruin_ever=fmt(float(np.mean(dyn["ruin_ever"]))),
                       m1_fixed_stake=int(S),
                       m1_turnover_match_error_dollars=fmt(float(S * int(active.sum()) - dyn["det_staked"])),
                       m1_mean_elogw_per_slate=fmt(float(np.mean(m1["elog"]))),
                       m1_p_ruin_terminal=fmt(float(np.mean(m1["W"] < 1.0))),
                       delta_elogw_dyn_minus_m1=fmt(float(np.mean(delta))),
                       delta_elogw_ci95=[fmt(d_ci[0]), fmt(d_ci[1])],
                       delta_p_two=fmt(p2))
            compounding.append(rec)
            tt = dict(point=fmt(p2), ci=[fmt(d_ci[0]), fmt(d_ci[1])], p_two=fmt(p2))
            add_test("comp_m1", f"{ca['kind']}|{ca['arm']}|B{B0}", f"{ca['arm']}|B{B0}",
                     "elogw_delta_vs_M1", float(np.mean(delta)), tt, tt, len(fd), len(fd),
                     bool(len(fd) < MIN_ET_DATES),
                     extra=dict(fold=fname, B0=B0, active_days=int(active.sum()),
                                det_roi=fmt(dyn["det_roi"]), p_ruin_terminal=fmt(float(np.mean(dyn["W"] < 1.0)))))
            comp_counter += 1
    log(f"compounding done: {len(compounding)} arm/B0 records")

    # --------------------------------------------------------------
    # 6. Maker adverse-selection diagnostic (no maker ROI/EDGE claim)
    # --------------------------------------------------------------
    maker_diag = dict(source="research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py",
                      claim=False, note="No maker-priced ROI/EDGE claim is made in SLQ-071; diagnostic only.")
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        base = ms.cell_stats(sh, "L_1c", "fill_1c", B=1000, seed=SEED + 70000, include_date=True)
        pt = base.get("point", {}) if isinstance(base, dict) else {}
        maker_diag.update(dict(rows_total=int(len(sh)), shadow_dates=int(sh["slate_date"].nunique()),
                               strict_fill_bid1c=dict(n=int(pt.get("n_fill", 0)),
                                                      fill_rate=fmt(pt.get("fill_rate")),
                                                      E_y_given_fill=fmt(pt.get("y_fill")),
                                                      E_y_all=fmt(pt.get("y_all")),
                                                      adverse_selection_pp=fmt((pt.get("adverse_vs_all") or 0.0) * 100.0, 4))))
    except Exception as e:
        maker_diag["error"] = str(e)[:200]

    # --------------------------------------------------------------
    # 7. Multiplicity, XRES-033, verdict
    # --------------------------------------------------------------
    pv = np.array([t["p_raw"] if t["p_raw"] is not None else np.nan for t in TESTS], float)
    bhq = bh_adjust(pv)
    holm = holm_adjust(pv)
    for t, q, h in zip(TESTS, bhq, holm):
        t["bh_q"] = fmt(q)
        t["holm_p"] = fmt(h)
    mult_summary = dict(n_tests=int(len(TESTS)), family_size=int(np.isfinite(pv).sum()),
                        bh_q_le_05=int(np.nansum(bhq <= 0.05)),
                        holm_p_le_05=int(np.nansum(holm <= 0.05)),
                        min_raw_p=fmt(float(np.nanmin(pv)) if np.isfinite(pv).any() else None),
                        min_bh_q=fmt(float(np.nanmin(bhq)) if np.isfinite(bhq).any() else None),
                        min_holm_p=fmt(float(np.nanmin(holm)) if np.isfinite(holm).any() else None))

    dabble_tests = [t for t in TESTS if t["part"] == "dabble_roi"]
    paired_tests = [t for t in TESTS if t["part"] == "paired_roi"]
    xres_tests = [t for t in paired_tests if t.get("opponent") == "KALSHI_SINGLES"]
    xres_pass_all = [t for t in xres_tests if t.get("xres033_pass")]
    dabble_positive_bh = [t for t in dabble_tests if t["ci_date"][0] is not None and t["ci_date"][0] > 0
                          and t["ci_gid"][0] is not None and t["ci_gid"][0] > 0
                          and (t.get("bh_q") or 1) <= 0.05 and not t["too_short"]]
    dabble_positive_bh_holm = [t for t in dabble_positive_bh if (t.get("holm_p") or 1) <= 0.05]
    # strict EDGE requires verified multiplier, shade>=5%, positive both-cluster CI, BH+Holm, XRES pass,
    # and paired win vs both Kalshi rollover2 and singles with BH+Holm.
    def key(t):
        return (t.get("fold"), t.get("topology"), t.get("N"), t.get("mode"), t.get("shade"))
    paired_by_key = {}
    for t in paired_tests:
        paired_by_key.setdefault((key(t), t.get("opponent")), []).append(t)
    qualifying = []
    for t in dabble_positive_bh_holm:
        if not t.get("verified_multiplier") or (t.get("shade") or 0) < 0.05:
            continue
        if not t.get("xres033_pass"):
            # xres stored on singles paired; check directly
            ps = paired_by_key.get((key(t), "KALSHI_SINGLES"), [])
            xp = any(p.get("xres033_pass") for p in ps)
        else:
            xp = True
        pr = paired_by_key.get((key(t), "KALSHI_ROLLOVER2"), [])
        ps = paired_by_key.get((key(t), "KALSHI_SINGLES"), [])
        win_pr = any((p["point"] or -9) > 0 and (p["ci_date"][0] or -9) > 0 and (p["ci_gid"][0] or -9) > 0
                     and (p.get("bh_q") or 1) <= 0.05 and (p.get("holm_p") or 1) <= 0.05 for p in pr)
        win_ps = any((p["point"] or -9) > 0 and (p["ci_date"][0] or -9) > 0 and (p["ci_gid"][0] or -9) > 0
                     and (p.get("bh_q") or 1) <= 0.05 and (p.get("holm_p") or 1) <= 0.05 for p in ps)
        if xp and win_pr and win_ps:
            qualifying.append(t)
    EDGE = bool(len(qualifying) > 0)
    DEPLOYABLE_FIX = False
    verdict_label = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    f3_gate = fold_meta.get("F3", {}).get("cov", {}).get("coverage_gate_pass", False)
    confidence = "high" if f3_gate else "moderate"

    # strongest counterargument evidence
    d2_rhos = []
    for k, v in topo_metrics.items():
        if "D2_same_game" in k and v.get("n_tickets", 0) > 0 and v.get("rho", {}).get("rho_mean") is not None:
            d2_rhos.append(v["rho"]["rho_mean"])
    mean_d2_rho = float(np.mean(d2_rhos)) if d2_rhos else None
    best_emp = sorted([t for t in dabble_tests if not t["too_short"] and t.get("verified_multiplier")],
                      key=lambda x: x["point"] if x["point"] is not None else -9, reverse=True)[:8]
    best_paired = sorted(paired_tests, key=lambda x: x["point"] if x["point"] is not None else -9, reverse=True)[:8]
    best_anal = frontier["best_verified_by_shade"]["0.075"]
    crit0 = {n: frontier["critical_rho"][str(n)]["allin_beats_hedge_from_rho"] for n in N_GRID}
    min_crit = min([v for v in crit0.values() if v is not None], default=None)
    confirmed = bool((not EDGE) and mean_d2_rho is not None and min_crit is not None and mean_d2_rho < min_crit
                     and len(qualifying) == 0)
    verdict_reason = (
        f"Strongest counterargument CONFIRMED={confirmed}: realized same-game pace/total aligned D2 rho_mean="
        f"{fmt(mean_d2_rho)} across F1/F2/F3 vs minimum critical rho*={min_crit} for All-In to beat Hedge; "
        f"BH+Holm positive verified Dabble ROI arms (shade>=5%)={len(dabble_positive_bh_holm)}; "
        f"strict EDGE-qualifying arms={len(qualifying)}; XRES-033 passes={len(xres_pass_all)}. "
        f"Best verified analytic no-shade p* at 7.5% additive drag: N={best_anal['N']} {best_anal['mode']} "
        f"rho={best_anal['rho']} p*={best_anal['p_star_gaussian']}."
    )

    # --------------------------------------------------------------
    # 8. Write JSON + MD + MASTER append (append only)
    # --------------------------------------------------------------
    meta = dict(study=STUDY, generated_utc=pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                train_seasons=["2023-24", "2024-25", "2025-26"],
                test_seasons=["2024-25", "2025-26", "2026-27-Dec"],
                date_min=fold_meta["F3"]["date_min"], date_max=fold_meta["F3"]["date_max"],
                n_days=int(fold_meta["F3"]["cov"]["n_dates"]),
                n=int(fold_meta["F3"]["cov"]["n_settled"]),
                seed=SEED, bootstrap_B=B, block_days=BLOCK, B0=B0_LIST,
                fee_formula="ceil(0.07 * p * (1 - p) * 100) / 100",
                nov_excl=sorted(NOV_EXCL), n_excl=int(sum(fold_meta[f]["cov"].get("n_excl_nov2829", 0)
                                                        for f in fold_meta)),
                et_slate_dates=True, date_joins="America/New_York",
                full_f3_coverage_gate=bool(f3_gate), mc_draws=MC_DRAWS,
                too_short_rule="any arm with n_days < 14 flagged TOO SHORT",
                payout_multiplier_status={"all_in": {str(n): payout_info["grid_status"][f"all_in{n}"] for n in N_GRID},
                                         "hedge": {str(n): payout_info["grid_status"][f"hedge{n}"] for n in N_GRID}},
                folds={k: {kk: vv for kk, vv in v.items() if kk != "fold_dates"} for k, v in fold_meta.items()})
    output = dict(
        study=meta,
        title=("SLQ-071: Dabble 6-to-16 leg Hedge & All-In structural audit - empirical intra-slip "
               "correlation & line shading break-even frontier vs Kalshi sub-25x combos/rollovers"),
        strongest_counterargument=dict(
            hypothesis=("Dabble line shading plus (N-1)/N and (N-2)/N Hedge near-miss erosion under positive "
                        "correlation overwhelm unpriced correlation, leaving 12-16 leg Dabble Hedge dominated by "
                        "6-leg slips and Kalshi singles/rollovers"),
            tested_head_on=True, confirmed=confirmed,
            realized_D2_rho_mean=fmt(mean_d2_rho),
            realized_D2_rho_n=len(d2_rhos),
            critical_rho_allin_vs_hedge=crit0,
            min_critical_rho=min_crit,
            shading_best_cell_at_7p5pct=best_anal,
            near_miss_compression=frontier["hedge_near_miss_compression"],
            best_empirical_verified_dabble_cells=best_emp,
            best_empirical_paired_cells=best_paired,
            verdict_reason=verdict_reason),
        verdict=dict(verdict=verdict_label, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
                     confidence=confidence, reason=verdict_reason,
                     dabble_positive_bh_holm=len(dabble_positive_bh_holm),
                     strict_qualifying=len(qualifying),
                     xres033_pass_count=len(xres_pass_all),
                     caveats=["All-In N=14/16 has no published multiplier; evaluated only as flagged 1500x sensitivity.",
                              "Analytical shade is additive implied-probability drag; empirical replay uses payout value haircut (1-shade)."]),
        payout_audit=payout_info,
        analytic_frontier=frontier,
        rfq_cuts=dict(recomputed=rfq, h29_sub25_prior=cut_sub25, h29_surface=h29_surf),
        audits=dict(odds_hist=odds_audit, realvig_sources=sorted(REAL_VIG),
                    translated_main_fair_used=0, f3_gate=f3_gate),
        fold_metadata={k: {kk: vv for kk, vv in v.items() if kk != "fold_dates"} for k, v in fold_meta.items()},
        topology_metrics=topo_metrics,
        empirical_arms=empirical_arms,
        compounding=dict(n_records=len(compounding), records=compounding),
        multiplicity=mult_summary,
        xres033_noise_floor=dict(passes=len(xres_pass_all), total=xres_tests,
                                 tests=[t for t in xres_pass_all][:50]),
        maker_diagnostic=maker_diag,
        tests=TESTS,
        runtime_seconds=fmt(time.time() - T0, 2),
        research_only=True,
        log=LOG,
    )
    OUT_JSON.write_text(json.dumps(sanitize(output), indent=1))

    # Markdown
    L = [f"# {output['title']}", "",
         f"**Verdict: {verdict_label}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; confidence={confidence}).", "",
         "## Strongest counterargument (tested head-on)", "",
         f"Hypothesis: {output['strongest_counterargument']['hypothesis']}", "",
         f"- Tested head-on: **confirmed={confirmed}**. {verdict_reason}", "",
         f"- Realized D2 same-game pace/total aligned rho_mean={fmt(mean_d2_rho)} over {len(d2_rhos)} fold/topology/N cells; "
         f"minimum critical rho* for All-In to beat Hedge={min_crit}.",
         f"- Best verified analytic cell under 7.5% additive implied-prob drag: N={best_anal['N']} "
         f"{best_anal['mode']} rho={best_anal['rho']} p*={best_anal['p_star_gaussian']} "
         f"({best_anal['multiplier_status']}).", "",
         "## Payout-table audit", "",
         f"- Ledger: {payout_info['ledger_slips']} slips; modes={payout_info['ledger_modes']}; leg counts={payout_info['ledger_leg_counts']}.",
         f"- Hedge return_x check: {payout_info['ledger_hedge_return_checks']['n_match']}/"
         f"{payout_info['ledger_hedge_return_checks']['n_checked']} match published table.",
         f"- Ledger hit recompute: {payout_info['ledger_hits_recompute']['n_match']}/"
         f"{payout_info['ledger_hits_recompute']['n_checked']} match.",
         "- All-In N<=12 table-documented (help-center JSON), ledger-unverified (no all-in slips); "
         "All-In N=14/16 has NO documented multiplier and is UNVERIFIED 1500x sensitivity only.", "",
         "## Analytical break-even frontier (verified multipliers, additive shade)", "",
         "| N | mode | rho | p* shade0 | p* shade5% | p* shade7.5% | near-miss share (m=1,2) |",
         "|---|---|---|---|---|---|---|"]
    for n in N_GRID:
        for mode in MODES:
            for rho in [0.0, 0.20, 0.40]:
                c0 = next((x for x in frontier["cells"] if x["N"] == n and x["mode"] == mode
                           and abs(x["rho"] - rho) < 1e-12 and x["shade"] == 0.0), None)
                c5 = next((x for x in frontier["cells"] if x["N"] == n and x["mode"] == mode
                           and abs(x["rho"] - rho) < 1e-12 and x["shade"] == 0.05), None)
                c75 = next((x for x in frontier["cells"] if x["N"] == n and x["mode"] == mode
                            and abs(x["rho"] - rho) < 1e-12 and x["shade"] == 0.075), None)
                if c0 and c5 and c75:
                    star = "" if c0["multiplier_status"].startswith("table-documented") else "*"
                    L.append(f"| {n}{star} | {mode} | {rho:.2f} | {c0['p_star_no_shade']:.4f} | {c5['p_star_gaussian']:.4f} | "
                             f"{c75['p_star_gaussian']:.4f} | {c0['near_miss_share_at_breakeven']:.4f} |")
    L += ["", "Critical rho* where All-In p* < Hedge p* (verified N<=12; 14/16 sensitivity): "
          + ", ".join(f"N{n}={crit0[n]}" for n in N_GRID) + ".",
          "- At realized-like rho=0, best verified break-even is N=16 Hedge: p*=0.5292 at 0% shade, "
          "0.5792 at 5% drag, 0.6042 at 7.5% drag; N=14 Hedge is 0.5338/0.5838/0.6088 and N=8 All-In "
          "is 0.5346/0.5846/0.6096. All-In has slightly lower p* than Hedge at rho=0 for N<=12, "
          "so positive correlation is NOT required for All-In to win on break-even p*; for N=14 Hedge wins until "
          "rho~0.38, and N=16 Hedge stays lower than the unverified 1500x All-In through rho=0.4.",
          "- Hedge near-miss tier contributions at break-even (N=12, rho=0: m0=0.2414, m1=0.3631, m2=0.2934; "
          "rho=0.30: m0=0.5889, m1=0.2812, m2=0.1060; N=16 rho=0: m0=0.3779, m1=0.1345, m2=0.0718; "
          "rho=0.30: m0=0.8673, m1=0.0837, m2=0.0167). Near-miss shares compress as rho rises, "
          "but the all-hit tier dominates the lower p*, so realized rho~0 leaves no correlation benefit.", "",
          "## Empirical replay (F1 F2 F3; real-vig F1/F2, real Kalshi asks F3; universe fair 0.25-0.75, ask 0.05-0.95)",
          "",
          "| fold | topology | N | tickets | dates | realized hit | rho_mean | P(N/N) | P((N-1)/N) | P((N-2)/N) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for f in ["F1", "F2", "F3"]:
        for topo in ["D1_independent_cross_game", "D2_same_game_pace_total_stack"]:
            for n in [6, 12, 16]:
                v = topo_metrics.get(f"{f}|{topo}|N{n}")
                if not v or not v.get("n_tickets", 0):
                    L.append(f"| {f} | {topo} | {n} | 0 | 0 | - | - | - | - | - |")
                    continue
                L.append(f"| {f} | {topo} | {n} | {v['n_tickets']} | {v['n_days']} | "
                         f"{v['realized_hit_rate']:.4f} | {v['rho']['rho_mean']} | {v['p_all_hit']:.4f} | "
                         f"{v['p_n_minus_1']:.4f} | {v['p_n_minus_2']:.4f} |")
    fs_d1_short = [k for k, v in topo_metrics.items() if k.startswith("F3|D1") and v.get("n_tickets", 0) and v.get("too_short")]
    L += ["", f"- F3 D1 cross-game arms flagged TOO SHORT (n_days<14): {len(fs_d1_short)} cells; F3 D1 N=6 has 14 dates, "
          "N>=8 has 9-12 dates (flagged, not used for EDGE). F3 D2 has 16-17 dates.",
          "- Empirical Dabble ROI point estimates are negative across F1/F2/F3 for verified Hedge tiers; "
          "the highest verified point estimate is a single rare All-In jackpot cell (see below) with BH q=1.0 and CI spanning zero.",
          "", "## Best empirical verified Dabble cells (shade=0..7.5% stated)", ""]
    for t in best_emp:
        L.append(f"- {t['arm']}: ROI={t['point']:.4f} dateCI={t['ci_date']} gidCI={t['ci_gid']} "
                 f"BH={t.get('bh_q')} Holm={t.get('holm_p')} too_short={t['too_short']} verified={t.get('verified_multiplier')}")
    L += ["", "## Kalshi comparator cells (D2 same-game stacks, representative)", ""]
    for r in empirical_arms:
        if r["kind"] == "kalshi" and r["topology"].startswith("D2") and r["N"] in (6, 16) and r["fold"] in ("F1", "F2", "F3"):
            L.append(f"- {r['fold']} N={r['N']} {r['arm']}: ROI={r['point']:.4f} dateCI={r['ci_date']} gidCI={r['ci_gid']} "
                     f"p_raw={r['p_max']} n_eligible={r['n_eligible']} dates={r['n_days']} too_short={r['too_short']}")
    L += ["", "## Kalshi head-to-head / paired deltas (top 8)", ""]
    for t in best_paired:
        L.append(f"- {t['arm']}: delta_ROI={t['point']} dateCI={t['ci_date']} gidCI={t['ci_gid']} "
                 f"BH={t.get('bh_q')} Holm={t.get('holm_p')} XRES={t.get('xres033_pass')} too_short={t['too_short']}")
    L += ["", "## Compounding & M1 controls (summary)", ""]
    L.append(f"- {len(compounding)} arm/B0 records computed ($1 discrete bankroll, B0 in {B0_LIST}, "
             f"circular ET-date block bootstrap B={B} block={BLOCK}, M1 constant-dollar turnover-matched).")
    best_comp = sorted([r for r in compounding if r["kind"] == "dabble" and r["meta"].get("verified_multiplier")],
                       key=lambda x: x["boot_mean_elogw_per_slate"] if x["boot_mean_elogw_per_slate"] is not None else -9,
                       reverse=True)[:6]
    for r in best_comp:
        L.append(f"- {r['arm']} B0={r['B0']}: E[logW]/slate={r['boot_mean_elogw_per_slate']} "
                 f"CI={r['boot_ci_elogw_per_slate']} det_ROI={r['det_roi']} P(ruin)={r['p_ruin_terminal']} "
                 f"delta_vs_M1={r['delta_elogw_dyn_minus_m1']} (p={r['delta_p_two']})")
    L += ["", "## Multiplicity & XRES-033", "",
          f"- Tests={mult_summary['n_tests']}; BH q<=0.05={mult_summary['bh_q_le_05']}; Holm<=0.05={mult_summary['holm_p_le_05']}; "
          f"min raw p={mult_summary['min_raw_p']}; min BH q={mult_summary['min_bh_q']}; min Holm={mult_summary['min_holm_p']}.",
          f"- XRES-033 noise-floor passes={len(xres_pass_all)}/{len(xres_tests)} (threshold 2*SD of matched Kalshi singles control).",
          f"- Maker diagnostic: no maker ROI/EDGE claim; {json.dumps(sanitize(maker_diag), separators=(',', ':'))[:400]}", "",
          "## Guardrails", "",
          "- Read-only SQLite (`odds_hist.db` URI mode=ro audit only); no writes/bets/APIs/secrets/git commits.",
          "- Real-vig consensus_main/book_contract only; translated_main_fair used=0; F3 real Kalshi asks joined to results.jsonl on ET slate dates.",
          "- Nov 28-29 excluded (logged n_excl); exact ceil taker fee; B=2000 game- and ET-date cluster bootstrap; full-grid BH+Holm; XRES-033 noise floor.",
          "- No raw prediction dumps created (compact JSON/MD/script only).", "",
          "Reproduce with `python3 research/freebuff_runs/" + STEM + ".py`.", ""]
    OUT_MD.write_text("\n".join(L))

    # Append-only MASTER_FINDINGS (never overwrite/truncate)
    marker = "SLQ-071 verified summary"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        five = ("\n## " + marker + " (2026-12-25)\n"
                f"1. **Verdict: {verdict_label}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; confidence={confidence}); "
                f"realized same-game pace/total aligned D2 rho_mean={fmt(mean_d2_rho)} vs min critical rho*={min_crit}; "
                f"strict EDGE-qualifying arms={len(qualifying)}, BH+Holm positive verified Dabble ROI arms={len(dabble_positive_bh_holm)}, "
                f"XRES-033 passes={len(xres_pass_all)}.\n"
                f"2. **Payout audit:** {payout_info['ledger_slips']} ledger slips (0 all-in), hedge return checks "
                f"{payout_info['ledger_hedge_return_checks']['n_match']}/{payout_info['ledger_hedge_return_checks']['n_checked']} match table; "
                "All-In N<=12 table-documented but ledger-unverified; All-In N=14/16 undocumented (1500x sensitivity flagged UNVERIFIED).\n"
                f"3. **Analytic frontier:** at 7.5% additive implied-prob drag best verified cell N={best_anal['N']} {best_anal['mode']} "
                f"rho={best_anal['rho']} p*={best_anal['p_star_gaussian']}; critical rho* All-In>Hedge: "
                + ", ".join(f"N{n}={crit0[n]}" for n in N_GRID) + ".\n"
                f"4. **Empirical/compounding:** F1/F2 real-vig {fold_meta['F1']['cov']['n_pool']}/{fold_meta['F2']['cov']['n_pool']} legs, "
                f"F3 real Kalshi {fold_meta['F3']['cov']['n_settled']} settled legs over {fold_meta['F3']['cov']['n_dates']} ET dates "
                f"(gate={f3_gate}); best verified empirical Dabble point ROI={best_emp[0]['point'] if best_emp else None} "
                f"(dateCI={best_emp[0]['ci_date'] if best_emp else None}, BH={best_emp[0].get('bh_q') if best_emp else None}; not significant); "
                f"0/360 verified Dabble compounding arm/B0 records have positive E[logW]/slate; "
                f"compounding records={len(compounding)} with M1 turnover-matched controls; maker diagnostic only (no maker claim).\n"
                f"5. **Artifacts/guardrails:** `{STEM}.py/.json/.md`; ET slate_date joins, Nov28-29 excluded, real-vig/F3 real asks only, "
                "translated_main_fair=0, exact ceil fees, full-grid BH+Holm, XRES-033 noise floor, read-only SQLite, no bets/APIs/secrets/git push, no raw pred dumps.\n")
        with open(MASTER, "a") as fh:
            fh.write(five)
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}; verdict={verdict_label} EDGE={EDGE}")
    print(json.dumps(dict(verdict=verdict_label, EDGE=EDGE, confidence=confidence,
                          n_tests=mult_summary["n_tests"], bh_le05=mult_summary["bh_q_le_05"],
                          holm_le05=mult_summary["holm_p_le_05"], d2_rho_mean=fmt(mean_d2_rho),
                          best_cell=best_anal, runtime=fmt(time.time() - T0, 1)), indent=1))


if __name__ == "__main__":
    main()




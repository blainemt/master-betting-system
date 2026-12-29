#!/usr/bin/env python3
"""DISC-010 venue-halt x fractional-Kelly stake-cap simulator (Agent37 job).

Extends the FBQ-303 / FBQ-012 compounding architecture rules (fractional-Kelly
singles with a per-day stake cap, fixed-fraction ladder parlays) with a
Poisson venue-halt process:
  * halt onset ~ Poisson(lambda_per_week) (daily prob lambda/7), duration
    Exponential(mean 30 days) or permanent.
  * During a halt no new bets are placed (R=1).
  * Forced flat-out at onset: in-flight stake of the onset day is unwound at a
    5% exit haircut (R = 1 - 0.05 * stake_frac on the onset day).

Edge scenarios are applied to REAL consensus asks (real-vig book consensus) or
real Kalshi asks (Dec-2026 pool), never to translated_main_fair rows.
  E0/E1/E2: synthetic outcomes Bernoulli(clip(ask + e, .01, .99)), e in {0,1,2}pp,
            Gaussian-copula common day shock rho=0.02.
  REAL    : realized hit outcomes of the drawn slate date.
Sizing belief is ask + 2pp (production-style claimed edge). Fee: taker
ceil(0.07 p (1-p)) per cent. RFQ haircut hc in {0, 1c} added to cost.

Inputs (cwd or AGENT37_INPUT_DIR): pool CSV (date,ask,hit), halt_events.json.
Output: out_<tag>.json in AGENT37_OUTPUT_DIR (or ./out if unset).
Read-only, no DB access, no trading APIs.
"""
import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtri

RHO = 0.02
BELIEF_EDGE = 0.02
EXIT_HAIRCUT = 0.05
RUIN_RATIO = 0.10
HALF_RATIO = 0.50
CAPS = [0.005, 0.01, 0.02, 0.05, 0.10, 0.25]
ARCHS = {  # name -> (kind, param)
    "S025": ("single", 0.25),
    "S050": ("single", 0.50),
    "P8": ("parlay", (8, 0.02)),
    "P10": ("parlay", (10, 0.01)),
}
EDGES = {"E0": 0.0, "E1": 0.01, "E2": 0.02, "E4_stress": 0.04, "REAL": None}  # E4 = supplementary only
HAIRCUTS = [0.0, 0.01]
BAND = (0.45, 0.55)


def taker_fee(p):
    p = np.clip(p, 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def build_pool(df):
    dates = sorted(df.date.unique())
    groups = [df[df.date == d] for d in dates]
    L = max(len(g) for g in groups)
    D = len(groups)
    ask = np.full((D, L), 0.5)
    hit = np.zeros((D, L), dtype=bool)
    mask = np.zeros((D, L), dtype=bool)
    band = np.zeros((D, L), dtype=bool)
    for i, g in enumerate(groups):
        n = len(g)
        ask[i, :n] = g.ask.values
        hit[i, :n] = g.hit.values.astype(bool)
        mask[i, :n] = True
        band[i, :n] = g.ask.between(*BAND).values
    return dates, ask, hit, mask, band


def leg_tables(ask, mask, hc):
    ceff = np.clip(ask + taker_fee(ask) + hc, 0.01, 0.99)
    pb = np.clip(ask + BELIEF_EDGE, 0.01, 0.99)
    kelly = np.clip((pb - ceff) / (1.0 - ceff), 0.0, None) * mask
    K = kelly.sum(axis=1)
    return ceff, kelly, K


def parlay_index(band, mask, ceff, k):
    D, L = band.shape
    idx = np.full((D, k), -1, dtype=int)
    valid = np.zeros(D, dtype=bool)
    M = np.ones(D)
    for d in range(D):
        cand = np.flatnonzero(band[d] & mask[d])
        if len(cand) >= k:
            sel = cand[:k]
            idx[d] = sel
            valid[d] = True
            M[d] = float(np.prod(1.0 / ceff[d, sel]))
    return idx, valid, M


def halt_masks(lam_week, dur_days, N, T, seed):
    """Returns onset (N,T) and halted (N,T) boolean arrays."""
    onset = np.zeros((N, T), dtype=bool)
    halted = np.zeros((N, T), dtype=bool)
    if lam_week <= 0:
        return onset, halted
    rng = np.random.default_rng(seed)
    pday = min(1.0, lam_week / 7.0)
    blk_end = np.zeros(N)  # day index until which halted (exclusive)
    for t in range(T):
        free = blk_end <= t
        on = (rng.random(N) < pday) & free
        if dur_days is None:
            dur = np.full(N, np.inf)
        else:
            dur = np.ceil(rng.exponential(dur_days, N))
        blk_end = np.where(on, t + dur, blk_end)
        onset[:, t] = on
        halted[:, t] = blk_end > t
    return onset, halted


def scenario_daily(kind, ask, hit, mask, ceff, kelly, K, pidx8, pidx10, D_draw, ppf, seed):
    """Per path-day Gs, K, parlay hits for one scenario. Returns (N,T) arrays.

    Noise is drawn per day from a fixed seed, so every scenario/config sees the
    same common random numbers (CRN) for the same (path, day).
    """
    N, T = D_draw.shape
    L = ask.shape[1]
    rng = np.random.default_rng(seed)
    Gs = np.zeros((N, T))
    hits = {8: np.zeros((N, T), dtype=bool), 10: np.zeros((N, T), dtype=bool)}
    for t in range(T):
        d = D_draw[:, t]
        if kind == "real":
            y = hit[d]
        else:
            u = rng.standard_normal(N)
            eps = rng.standard_normal((N, L))
            z = math.sqrt(RHO) * u[:, None] + math.sqrt(1 - RHO) * eps
            y = z < ppf[d]
        ratio = np.where(y, 1.0 / ceff[d], 0.0) - 1.0
        Gs[:, t] = np.sum(np.where(mask[d], kelly[d] * ratio, 0.0), axis=1)
        for k, pidx in ((8, pidx8), (10, pidx10)):
            ii = pidx[0][d]  # (N,k)
            ok = pidx[1][d]  # (N,)
            ysel = np.take_along_axis(y, np.clip(ii, 0, None), axis=1)
            hits[k][:, t] = np.all(ysel, axis=1) & ok
    return Gs, K[D_draw], hits


def daily_R(arch, cap, Gs, Kd, hits, Mtab, validtab, D_draw, onset, halted):
    kind, par = ARCHS[arch]
    if kind == "single":
        f = par
        sf = np.minimum(f * Kd, cap)
        with np.errstate(divide="ignore", invalid="ignore"):
            R_nh = np.where(Kd > 0, 1.0 + (sf / np.where(Kd > 0, Kd, 1.0)) * Gs, 1.0)
        stake = sf
    else:
        k, f = par
        stake = np.full(Kd.shape, min(f, cap))
        valid = validtab[k][D_draw]
        M = Mtab[k][D_draw]
        R_nh = np.where(valid, 1.0 + stake * (np.where(hits[k], M, 0.0) - 1.0), 1.0)
    R = np.where(onset, 1.0 - EXIT_HAIRCUT * stake, np.where(halted, 1.0, R_nh))
    return R


def summarize(logW, n_boot, rng):
    term = np.exp(logW[:, -1])
    cum_min = np.exp(np.min(logW, axis=1))
    out = {
        "mean_log_wealth": float(np.mean(logW[:, -1])),
        "median_log_wealth": float(np.median(logW[:, -1])),
        "p5_terminal_ratio": float(np.percentile(term, 5)),
        "p50_terminal_ratio": float(np.percentile(term, 50)),
        "p95_terminal_ratio": float(np.percentile(term, 95)),
        "p_ruin_lt_0.10": float(np.mean(cum_min < RUIN_RATIO)),
        "p_drawdown_gt_50pct": float(np.mean(cum_min < HALF_RATIO)),
        "p_terminal_lt_1": float(np.mean(term < 1.0)),
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--T", type=int, default=365)
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--boot", type=int, default=500)
    args = ap.parse_args()

    here = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "out"))
    outdir.mkdir(parents=True, exist_ok=True)
    halt_cfg = json.loads((here / "halt_events.json").read_text())
    lam_cal = float(halt_cfg["hazard"]["lambda_per_week_posterior"])

    df = pd.read_csv(here / args.pool)
    dates, ask, hit, mask, band = build_pool(df)
    D, L = ask.shape
    n_dates = D
    N, T = args.n, args.T
    rng_days = np.random.default_rng(args.seed)
    D_draw = rng_days.integers(0, D, size=(N, T))  # cluster bootstrap by slate date

    # halt grid: (name, lam_week, dur_days)
    halts = [
        ("none", 0.0, None),
        ("cal_30d", lam_cal, 30.0), ("cal_perm", lam_cal, None),
        ("sev5_30d", 0.05, 30.0), ("sev5_perm", 0.05, None),
        ("sev25_30d", 0.25, 30.0), ("sev25_perm", 0.25, None),
    ]
    halt_arrays = {}
    for hi, (name, lam, dur) in enumerate(halts):
        halt_arrays[name] = halt_masks(lam, dur, N, T, args.seed + 100 + hi)

    results = {"tag": args.tag, "pool": args.pool, "n_dates": int(n_dates),
               "n_legs": int(mask.sum()), "N": N, "T": T, "lam_cal_week": lam_cal,
               "rho": RHO, "belief_edge": BELIEF_EDGE, "exit_haircut": EXIT_HAIRCUT,
               "caps": CAPS, "configs": []}
    rng_boot = np.random.default_rng(args.seed + 7)

    for hc in HAIRCUTS:
        ceff, kelly, K = leg_tables(ask, mask, hc)
        pidx8 = parlay_index(band, mask, ceff, 8)
        pidx10 = parlay_index(band, mask, ceff, 10)
        Mtab = {8: pidx8[2], 10: pidx10[2]}
        validtab = {8: pidx8[1], 10: pidx10[1]}
        for scen, e in EDGES.items():
            if e is None:
                kind = "real"
                ppf_s = None
            else:
                kind = "syn"
                ptrue = np.clip(ask + e, 0.01, 0.99)
                ppf_s = ndtri(ptrue)
            Gs, Kd, hits = scenario_daily(kind, ask, hit, mask, ceff, kelly, K,
                                          (pidx8[0], pidx8[1]), (pidx10[0], pidx10[1]),
                                          D_draw, ppf_s, args.seed + 1)
            for arch in ARCHS:
                for cap in CAPS:
                    base_logW = None
                    for hname, _, _ in halts:
                        onset, halted = halt_arrays[hname]
                        R = daily_R(arch, cap, Gs, Kd, hits, Mtab, validtab, D_draw,
                                    onset, halted)
                        logW = np.cumsum(np.log(np.clip(R, 1e-9, None)), axis=1)
                        summ = summarize(logW, args.boot, rng_boot)
                        rec = {"haircut": hc, "edge": scen, "arch": arch, "cap": cap,
                               "halt": hname, **summ}
                        if hname == "none":
                            base_logW = logW[:, -1]
                        else:
                            diff = logW[:, -1] - base_logW
                            bs = np.array([np.mean(diff[rng_boot.integers(0, N, N)])
                                           for _ in range(args.boot)])
                            rec["halt_damage_mean_logW"] = float(np.mean(diff))
                            rec["halt_damage_ci95"] = [float(np.percentile(bs, 2.5)),
                                                       float(np.percentile(bs, 97.5))]
                            rec["halt_damage_se"] = float(np.std(diff, ddof=1) / math.sqrt(N))
                        results["configs"].append(rec)
    out = outdir / f"out_{args.tag}.json"
    out.write_text(json.dumps(results))
    print(json.dumps({"tag": args.tag, "n_configs": len(results["configs"]),
                      "n_dates": n_dates, "out": str(out)}))


if __name__ == "__main__":
    main()

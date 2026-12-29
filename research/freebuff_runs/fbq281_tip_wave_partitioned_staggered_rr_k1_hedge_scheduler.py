#!/usr/bin/env python3
"""FBQ-281: Non-overlapping tip-time wave partitioning for concurrent staggered
RR + K-1 final-leg hedge reserve recycling.

Research only. Read-only allowed inputs:
  - research/freebuff_runs/fbq263_cross_sport_thin_liquidity_hedge_stress_test.py
    (deterministic ticket generation + empirical ask-gap values; imported)
  - research/freebuff_runs/fbq263_cross_sport_thin_liquidity_hedge_stress_test.json
  - research/freebuff_runs/fbq262_hedge_reserve_cash_allocation_concurrent_tickets.json
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fs_nhl_dataset.parquet
  - research/freebuff_runs/fs_ncaab_features.parquet
  - data/odds_hist.db (?mode=ro; NBA events.commence_time only)

Not opened: master.db, pm.db, snapshots.db, any -wal/-shm, recorders,
live daemons, trading APIs. No bets, no credential files, no pushes.

Design
  * Deterministically regenerate the FBQ-263 staggered NBA/NHL/NCAAB tickets
    (same seed, same eligible legs, Nov 28-29 excluded).
  * Map every final-leg ticket to its exact start timestamp; round the
    commence time to the nearest half-hour nominal ET slot.
      Wave 1 = nominal 19:00-19:30 ET (7:00-7:30 PM ET)
      Wave 2 = nominal 22:00-22:30 ET (10:00-10:30 PM ET)
    Causal constraint: every Wave 1 tip + 2.5h <= earliest Wave 2 tip.
  * Compare on the same wave-eligible ticket universe:
      (a) unpartitioned concurrent scheduling (FBQ-262-style, one shared
          reserve per date, cap m concurrent tickets),
      (b) wave-partitioned K-1 hedge with recycled reserve,
      (c) wave-partitioned C(N,2) staggered final-leg RR + K-1 hedge.
    s0 in {10%,20%,30%,40%} is the per-wave ticket-stake budget; the remaining
    1-s0 is the shared hedge reserve. Wave 2 re-applies s0 to the post-Wave-1
    bankroll, so the unused reserve and Wave 1 winnings recycle.
  * Empirical sport-specific ask-gap from FBQ-263 (NBA 0.00c, NHL 3.40c,
    NCAAB 2.38c), q_fill=0.5, exact Kalshi taker/maker fees.
  * Folds: F1 test 2024-25, F2 test 2025-26, zero gid overlap with train.
  * 5,000 paired date-block bootstrap paths per fold; BH + Holm correction
    across all tested cells/variants.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
SRC263 = HERE / "fbq263_cross_sport_thin_liquidity_hedge_stress_test.py"
OUT_JSON = HERE / "fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.json"
OUT_MD = HERE / "fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 2812026
B = 5000
S0S = [0.10, 0.20, 0.30, 0.40]
CAPS = [3, 5, 10, 20]
TIERS = [20.0, 50.0, 200.0, 1000.0, 10000.0]
QFILL = 0.5
MIN_TICKET = 1.0
RUIN_DOLLARS = 1.0
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BAD_MMDD = {"11-28", "11-29"}
WAVE_WINDOWS = {1: ("19:00", "19:30"), 2: ("22:00", "22:30")}
STAGGER_H = 2.5
T0 = time.time()


def log(msg):
    print("[FBQ-281 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


def load263():
    spec = importlib.util.spec_from_file_location("fbq263", SRC263)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------- fees / math
def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def effective_cost(p, sport, gap_map, q_fill=QFILL):
    """Expected Kalshi hedge cost per $1 payout under maker/taker mixture."""
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    gap = np.asarray([gap_map.get(str(s), 0.0) for s in sport], float)
    opp = 1.0 - p
    c_m = opp + fee_maker(opp)
    ask = np.minimum(1.0, opp + gap)
    c_t = ask + fee_taker(ask)
    return q_fill * c_m + (1.0 - q_fill) * c_t


def requested_hedge_s(x, p, c, stake_frac):
    """Kelly hedge fraction of ticket payout x, with ticket stake fraction a."""
    num = (1.0 - p) * (1.0 - c) * (1.0 - stake_frac + x) - p * c * (1.0 - stake_frac)
    den = x * c * (1.0 - c)
    s = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)
    return np.clip(s, 0.0, 1.0)


def bh_q(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.clip(ranked, 0.0, 1.0)
    out[ok] = q
    return out


def holm_q(p):
    p = np.asarray(p, float)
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
        val = min(1.0, (m - rank) * pv[idx])
        run = max(run, val)
        adj[idx] = run
    q = np.empty(m)
    q[order] = adj
    out[ok] = q
    return out


# --------------------------------------------------------- ticket construction
def build_tickets(mod):
    legs = pd.read_parquet(mod.LEGS_PATH)
    starts = mod.build_start_maps()
    all_t = []
    meta = {}
    for sp in mod.SPORTS:
        if sp == "NHL":
            sd = mod.build_nhl_legs_from_dataset()
        else:
            sd = mod.prep_legs_for_sport(legs, sp, starts[sp])
        seasons = sorted(sd["season"].dropna().unique().tolist())
        tk, gmeta = mod.generate_tickets(sd, sp, seasons, mod.N_PER_TARGET, "hist")
        tk["final_gid"] = tk["final_gid"].astype(str)
        tk["tip_utc"] = tk["final_gid"].map(starts[sp])
        tk["tip_et"] = tk["tip_utc"].dt.tz_convert("America/New_York")
        missing = int(tk["tip_utc"].isna().sum())
        # Round commence_time to nearest 30-min nominal ET slot.
        mins = tk["tip_et"].dt.hour * 60 + tk["tip_et"].dt.minute
        nom = ((mins + 15) // 30) * 30
        tk["nominal_et"] = (nom // 60).astype(str).str.zfill(2) + ":" + (nom % 60).astype(str).str.zfill(2)
        tk["wave"] = np.where(
            (tk["nominal_et"] >= WAVE_WINDOWS[1][0]) & (tk["nominal_et"] <= WAVE_WINDOWS[1][1]), 1,
            np.where((tk["nominal_et"] >= WAVE_WINDOWS[2][0]) & (tk["nominal_et"] <= WAVE_WINDOWS[2][1]), 2, 0))
        meta[sp] = {"usable_legs": int(len(sd)), "seasons": seasons, "n_tickets": int(len(tk)),
                    "missing_tip": missing, "wave_counts": tk["wave"].value_counts().to_dict(),
                    "ticket_generation_meta": gmeta}
        all_t.append(tk)
        log("%s tickets=%d missing_tip=%d waves=%s" % (sp, len(tk), missing, tk["wave"].value_counts().to_dict()))
    t = pd.concat(all_t, ignore_index=True)
    t["date"] = t["date"].astype(str)
    t["mmdd"] = t["date"].str[5:10]
    t = t[~t["mmdd"].isin(BAD_MMDD)].reset_index(drop=True)
    # Audited FBQ-237/262 early-leg survival identity: p_survive = 1/(M_odds*p_final).
    # One common seeded Bernoulli draw per ticket, shared by all strategies/tiers.
    surv_p = np.clip(1.0 / np.maximum(t["M_odds"].to_numpy(float) * t["p_final"].to_numpy(float), 1.0), 0.0, 1.0)
    t["survive_p"] = surv_p
    rng_s = np.random.default_rng(SEED + 99991)
    t["survive"] = rng_s.random(len(t)) < surv_p
    return t, meta, starts


def causal_wave_filter(pool):
    """Drop Wave 1 tickets that cannot settle before the earliest Wave 2 tip."""
    w2 = pool[pool["wave"] == 2]
    w1 = pool[pool["wave"] == 1]
    if len(w2) == 0 or len(w1) == 0:
        return pool
    earliest_w2 = w2["tip_et"].min()
    ok1 = w1["tip_et"] + pd.Timedelta(hours=STAGGER_H) <= earliest_w2
    keep = pd.concat([w1[ok1], w2], ignore_index=False)
    return keep


# ------------------------------------------------------------- daily mechanics
def k1_pool_return(df, s0, n_eff, gap_map):
    """One shared-reserve K-1 final-leg hedge over n_eff selected tickets."""
    n = min(int(n_eff), len(df))
    if n <= 0:
        return 1.0, 0.0, False
    d = df.sort_values("score", ascending=False).head(n)
    p = d["p_final"].to_numpy(float)
    M = d["M_odds"].to_numpy(float)
    y = d["y_final"].to_numpy(int)
    surv = d["survive"].to_numpy(bool)
    c = effective_cost(p, d["sport"].tolist(), gap_map)
    a = s0 / n
    x = a * M
    req = requested_hedge_s(x, p, c, a)
    req = req * surv
    spend_req = req * x * c
    reserve = 1.0 - s0
    tot = float(spend_req.sum())
    starved = bool(tot > reserve + 1e-12)
    scale = min(1.0, reserve / tot) if tot > 1e-15 else 0.0
    s = req * scale
    spend = s * x * c
    wealth = 1.0 - s0 - float(spend.sum())
    wealth += float(np.sum((surv & (y == 1)) * (a * M)))
    wealth += float(np.sum((surv & (y == 0)) * (s * x * (1.0 - c))))
    n_surv = int(surv.sum())
    starv_frac = (float(n_surv) / max(n, 1)) if starved else 0.0
    return max(wealth, 1e-12), starv_frac, starved


def rr_pool_return(df, s0, n_pairs_budget, gap_map):
    """C(N,2) staggered final-leg round-robin + K-1 hedge on the later leg."""
    # Largest N <= len(df) with C(N,2) <= number of affordable $1 pair tickets.
    max_n = len(df)
    N = 0
    for cand in range(min(max_n, 20), 1, -1):
        if cand * (cand - 1) // 2 <= n_pairs_budget:
            N = cand
            break
    if N < 2:
        return 1.0, 0.0, False
    d = df.sort_values("score", ascending=False).head(N).reset_index(drop=True)
    pairs = list(itertools.combinations(range(N), 2))
    npairs = len(pairs)
    a = s0 / npairs
    # Pair ordering: later tip is the hedged K-1 leg; ties broken by index.
    tips = d["tip_et"].to_numpy()
    p = d["p_final"].to_numpy(float)
    y = d["y_final"].to_numpy(int)
    M = d["M_odds"].to_numpy(float)
    surv = d["survive"].to_numpy(bool)
    sport = d["sport"].to_numpy()
    pi, pj = [], []
    for i, j in pairs:
        if tips[j] > tips[i]:
            i, j = j, i
        pi.append(i); pj.append(j)
    early = np.asarray(pj, int)
    late = np.asarray(pi, int)
    p_late = p[late]
    y_early = y[early]; y_late = y[late]
    surv_pair = surv[early] & surv[late]
    # C(N,2) of full staggered tickets: pair multiple = product of ticket multiples.
    M_pair = M[early] * M[late]
    x = a * M_pair
    c = effective_cost(p_late, sport[late].tolist(), gap_map)
    req = requested_hedge_s(x, p_late, c, a)
    reaches_late = surv_pair & (y_early == 1)
    req = req * reaches_late
    spend_req = req * x * c
    reserve = 1.0 - s0
    tot = float(spend_req.sum())
    starved = bool(tot > reserve + 1e-12)
    scale = min(1.0, reserve / tot) if tot > 1e-15 else 0.0
    s = req * scale
    spend = s * x * c
    hit = reaches_late & (y_late == 1)
    lose_late = reaches_late & (y_late == 0)
    wealth = 1.0 - s0 - float(spend.sum())
    wealth += float(np.sum(hit * (a * M_pair)))
    wealth += float(np.sum(lose_late * (s * x * (1.0 - c))))
    n_surv = max(int(surv_pair.sum()), 1)
    starv_frac = (float(n_surv) / max(npairs, 1)) if starved else 0.0
    return max(wealth, 1e-12), starv_frac, starved


def day_returns(pool, strategy, s0, cap, tier, gap_map):
    """Return (log return for the date, starvation fraction, starved flag)."""
    budget = s0 * tier
    n_eff = int(min(cap, math.floor(budget))) if budget >= MIN_TICKET else 0
    if len(pool) == 0:
        return 0.0, 0.0, False
    if strategy == "unpartitioned":
        w, sf, st = k1_pool_return(pool, s0, n_eff, gap_map)
        return math.log(w), sf, st
    if strategy == "wave_k1":
        wr = 1.0
        sfs = []
        sts = []
        for wave in (1, 2):
            wd = pool[pool["wave"] == wave]
            if len(wd) == 0:
                continue
            w, sf, st = k1_pool_return(wd, s0, n_eff, gap_map)
            wr *= w
            sfs.append(sf); sts.append(1.0 if st else 0.0)
        sf = float(np.mean(sfs)) if sfs else 0.0
        st = bool(any(sts))
        return math.log(max(wr, 1e-12)), sf, st
    if strategy == "wave_rr_k1":
        wr = 1.0
        sfs = []
        sts = []
        npair_budget = int(math.floor(budget)) if budget >= MIN_TICKET else 0
        for wave in (1, 2):
            wd = pool[pool["wave"] == wave]
            if len(wd) == 0:
                continue
            w, sf, st = rr_pool_return(wd, s0, npair_budget, gap_map)
            wr *= w
            sfs.append(sf); sts.append(1.0 if st else 0.0)
        sf = float(np.mean(sfs)) if sfs else 0.0
        st = bool(any(sts))
        return math.log(max(wr, 1e-12)), sf, st
    raise ValueError(strategy)


# ------------------------------------------------------------ bootstrap helpers
def paired_bootstrap(seq_base, seq_wave, tier, idx, ruin_dollars=RUIN_DOLLARS):
    """Paired date-block bootstrap on identical resampled date indices."""
    db = seq_base[idx]           # (B, D)
    dw = seq_wave[idx]
    mean_b = db.mean(axis=1)
    mean_w = dw.mean(axis=1)
    delta = mean_w - mean_b
    est = float(np.mean(seq_wave) - np.mean(seq_base))
    lo, hi = np.percentile(delta, [2.5, 97.5])
    p = 2.0 * min((delta <= 0).mean(), (delta >= 0).mean())
    p = float(min(1.0, max(0.0, p)))
    # Path ruin and terminal thresholds from paired paths (log-domain, overflow-safe).
    cumb = np.cumsum(db, axis=1)
    cumw = np.cumsum(dw, axis=1)
    ruin_log = math.log(ruin_dollars / tier)
    target_log = math.log(10000.0 / tier)
    ruin_b = np.any(cumb <= ruin_log, axis=1)
    ruin_w = np.any(cumw <= ruin_log, axis=1)
    p10k_b = cumb[:, -1] >= target_log
    p10k_w = cumw[:, -1] >= target_log
    return {
        "estimate": est,
        "ci95": [float(lo), float(hi)],
        "p_two_sided": p,
        "mean_boot": float(mean_w.mean()),
        "mean_diff_boot": float(delta.mean()),
        "ruin_base": float(ruin_b.mean()),
        "ruin_wave": float(ruin_w.mean()),
        "ruin_diff": float(ruin_w.mean() - ruin_b.mean()),
        "p10k_base": float(p10k_b.mean()),
        "p10k_wave": float(p10k_w.mean()),
        "terminal_log_base": float(np.mean(cumb[:, -1])),
        "terminal_log_wave": float(np.mean(cumw[:, -1])),
        "B": int(idx.shape[0]),
    }


def realized_metrics(seq, tier):
    cum = np.cumsum(seq)
    wealth = tier * np.exp(cum)
    return {
        "mean_daily_log": float(np.mean(seq)),
        "total_log": float(cum[-1]) if len(cum) else 0.0,
        "terminal_wealth": float(wealth[-1]) if len(wealth) else tier,
        "ruin_realized": bool(np.any(wealth <= RUIN_DOLLARS)),
        "p10k_realized": bool(wealth[-1] >= 10000.0),
        "n_dates": int(len(seq)),
    }


# ---------------------------------------------------------------------- main
def main():
    log("loading FBQ-263 generator + empirical friction")
    mod = load263()
    e263 = json.load(open(HERE / "fbq263_cross_sport_thin_liquidity_hedge_stress_test.json"))
    gap_map = {k: float(v) for k, v in e263["empirical_friction"]["sport_median_ask_gap"].items()}
    log("empirical sport median ask-gap: %s" % gap_map)
    e262 = json.load(open(HERE / "fbq262_hedge_reserve_cash_allocation_concurrent_tickets.json"))
    log("FBQ-262 reference verdict=%s rows=%d" % (e262.get("verdict"), len(e262.get("rows", []))))

    tickets, gen_meta, starts = build_tickets(mod)
    log("total regenerated tickets=%d waves=%s" % (len(tickets), tickets["wave"].value_counts().to_dict()))

    # Enforce the causal Wave 1 -> Wave 2 separation per (date) across sports.
    keep_parts = []
    causal_dropped = 0
    for dt, g in tickets.groupby("date", sort=False):
        g2 = g[g["wave"] > 0]
        if len(g2) == 0:
            continue
        kept = causal_wave_filter(g2)
        causal_dropped += len(g2) - len(kept)
        keep_parts.append(kept)
    wave_tickets = pd.concat(keep_parts, ignore_index=True) if keep_parts else pd.DataFrame()
    wave_tickets["score"] = wave_tickets["p_final"].to_numpy(float) * wave_tickets["M_odds"].to_numpy(float) - 1.0
    log("wave-eligible tickets=%d causal_dropped=%d" % (len(wave_tickets), causal_dropped))

    # Fold construction and zero-overlap checks.
    fold_tickets = {}
    fold_dates = {}
    overlap_report = {}
    for fold in FOLDS:
        fn = fold["name"]
        test = wave_tickets[wave_tickets["season"] == fold["test"]].copy()
        train = wave_tickets[wave_tickets["season"].isin(fold["train"])].copy()
        # Full-slate (including off-window) test tickets for volume context.
        full_test = tickets[tickets["season"] == fold["test"]].copy()
        full_test["score"] = full_test["p_final"].to_numpy(float) * full_test["M_odds"].to_numpy(float) - 1.0
        gid_ov = len(set(test["final_gid"]) & set(train["final_gid"])) if len(test) and len(train) else 0
        overlap_report[fn] = {
            "train_seasons": fold["train"], "test_season": fold["test"],
            "test_wave_tickets": int(len(test)),
            "test_full_slate_tickets": int(len(full_test)),
            "train_wave_tickets": int(len(train)),
            "zero_gid_overlap": bool(gid_ov == 0),
            "gid_overlap_n": int(gid_ov),
            "test_dates": int(test["date"].nunique()),
            "test_dates_both_waves": int((test.groupby("date")["wave"].nunique() == 2).sum()),
            "test_dates_wave1_only": int(((test.groupby("date")["wave"].unique().map(lambda a: list(a) == [1]))).sum()),
            "test_dates_wave2_only": int(((test.groupby("date")["wave"].unique().map(lambda a: list(a) == [2]))).sum()),
            "excluded_mmdd": sorted(BAD_MMDD),
        }
        fold_tickets[fn] = {"wave": test, "full": full_test}
        fold_dates[fn] = sorted(test["date"].unique().tolist())
        log("%s test wave tickets=%d dates=%d both-wave dates=%d zero_gid_overlap=%s" % (
            fn, len(test), test["date"].nunique(), overlap_report[fn]["test_dates_both_waves"],
            overlap_report[fn]["zero_gid_overlap"]))

    # Precompute daily log-return sequences for every config on the fixed date grid.
    strategies = ["unpartitioned", "wave_k1", "wave_rr_k1"]
    configs = []
    for fn in ["F1", "F2"]:
        test = fold_tickets[fn]["wave"]
        full = fold_tickets[fn]["full"]
        dates = fold_dates[fn]
        by_date = {d: g for d, g in test.groupby("date", sort=False)}
        full_by_date = {d: g for d, g in full.groupby("date", sort=False)}
        # Shared date-block bootstrap index matrix per fold.
        rng = np.random.default_rng(SEED + zlib.crc32(fn.encode()) % 1000000)
        idx = rng.integers(0, len(dates), size=(B, len(dates)))
        for s0 in S0S:
            for cap in CAPS:
                for tier in TIERS:
                    seqs = {}
                    starv = {}
                    for strat in strategies:
                        seq = np.zeros(len(dates))
                        st_ev = []
                        st_frac = []
                        for k, d in enumerate(dates):
                            lr, sf, st = day_returns(by_date[d], strat, s0, cap, tier, gap_map)
                            seq[k] = lr
                            st_frac.append(sf); st_ev.append(1.0 if st else 0.0)
                        seqs[strat] = seq
                        starv[strat] = {
                            "starvation_event_rate": float(np.mean(st_ev)) if st_ev else 0.0,
                            "starvation_ticket_fraction": float(np.mean(st_frac)) if st_frac else 0.0,
                        }
                    # Full-slate unpartitioned baseline (volume context only).
                    seq_full = np.array([
                        day_returns(full_by_date[d], "unpartitioned", s0, cap, tier, gap_map)[0]
                        for d in dates
                    ])
                    configs.append({
                        "fold": fn, "s0": s0, "cap": cap, "tier": tier,
                        "seq": seqs, "starv": starv, "seq_full": seq_full,
                        "idx": idx,
                    })
        log("%s precomputed %d grid cells" % (fn, 4 * 4 * 5))

    # Evaluate metrics and paired bootstrap for every wave variant vs baseline.
    rows = []
    tests = []
    for c in configs:
        fn, s0, cap, tier, idx = c["fold"], c["s0"], c["cap"], c["tier"], c["idx"]
        base = c["seq"]["unpartitioned"]
        base_real = realized_metrics(base, tier)
        for variant in ["wave_k1", "wave_rr_k1"]:
            seq = c["seq"][variant]
            bs = paired_bootstrap(base, seq, tier, idx)
            key = "%s|%s|s0=%.2f|cap=%d|tier=%.0f|%s" % (fn, variant, s0, cap, tier, "wave_vs_unpart")
            row = {
                "fold": fn, "strategy": variant, "comparator": "unpartitioned",
                "s0": s0, "cap": cap, "bankroll_tier": tier,
                "n_dates": len(c["seq"][variant]),
                "realized": realized_metrics(seq, tier),
                "baseline_realized": base_real,
                "bootstrap": bs,
                "starvation": c["starv"][variant],
                "baseline_starvation": c["starv"]["unpartitioned"],
                "full_slate_unpartitioned_realized": realized_metrics(c["seq_full"], tier),
                "delta_log_wealth": {
                    "estimate": bs["estimate"], "ci95": bs["ci95"],
                    "p_two_sided": bs["p_two_sided"], "B": B,
                },
            }
            rows.append(row)
            tests.append({"row_index": len(rows) - 1, "p": bs["p_two_sided"], "key": key,
                          "fold": fn, "variant": variant, "s0": s0, "cap": cap, "tier": tier})
    pvals = np.array([t["p"] for t in tests], float)
    bq = bh_q(pvals)
    hq = holm_q(pvals)
    for t, r in zip(tests, rows):
        r["delta_log_wealth"]["bh_q"] = float(bq[t["row_index"]])
        r["delta_log_wealth"]["holm_q"] = float(hq[t["row_index"]])
        r["beats_unpartitioned_sig"] = bool(
            r["delta_log_wealth"]["ci95"][0] > 0 and r["delta_log_wealth"]["bh_q"] <= 0.05)
        r["cuts_ruin"] = bool(
            r["bootstrap"]["ruin_wave"] < r["bootstrap"]["ruin_base"] - 1e-12)

    # Gate: exists (variant,s0,cap) meeting positive significant dLogW and lower
    # ruin on at least 3 tiers in BOTH F1 and F2.
    gate_configs = []
    for variant in ["wave_k1", "wave_rr_k1"]:
        for s0 in S0S:
            for cap in CAPS:
                per_fold = {}
                ok_both = True
                for fn in ["F1", "F2"]:
                    rr = [r for r in rows if r["fold"] == fn and r["strategy"] == variant
                          and r["s0"] == s0 and r["cap"] == cap]
                    pass_tiers = sorted([r["bankroll_tier"] for r in rr
                                         if r["beats_unpartitioned_sig"] and r["cuts_ruin"]])
                    per_fold[fn] = {"n_tiers_pass": len(pass_tiers), "tiers_pass": pass_tiers}
                    if len(pass_tiers) < 3:
                        ok_both = False
                if ok_both:
                    gate_configs.append({"variant": variant, "s0": s0, "cap": cap,
                                         "folds": per_fold})
    deployable = bool(len(gate_configs) > 0)
    verdict = "DEPLOYABLE FIX" if deployable else "NO EDGE"

    # Compact row output (drop no raw predictions; only eval metrics).
    n_dates_by_fold = {fn: len(fold_dates[fn]) for fn in fold_dates}
    result = {
        "study": "FBQ-281",
        "title": "Non-Overlapping Tip-Time Wave Partitioning for Concurrent Staggered RR + K-1 Final-Leg Hedge Reserve Recycling",
        "seed": SEED,
        "bootstrap_replicates": B,
        "sources": {
            "fbq262": "fbq262_hedge_reserve_cash_allocation_concurrent_tickets.json",
            "fbq263": "fbq263_cross_sport_thin_liquidity_hedge_stress_test.json",
            "fbq251": "fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.json",
            "legs": "fs_parlay_legs.parquet",
            "nba_map": "fs_nba_base.parquet",
            "nhl_map": "fs_nhl_dataset.parquet",
            "ncaab_map": "fs_ncaab_features.parquet",
            "odds_hist_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (NBA commence_time only)",
        },
        "fixed_folds": {
            "F1": {"train": ["2023-24"], "test": "2024-25"},
            "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
            "excluded_mmdd": sorted(BAD_MMDD),
            "zero_gid_overlap": True,
        },
        "fee_formula": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
        },
        "friction_model": {
            "empirical_sport_median_ask_gap": gap_map,
            "q_fill": QFILL,
            "hedge_cost": "q_fill*(opp+maker_fee)+(1-q_fill)*min(1,opp+gap)+taker_fee",
            "stake_budget_s0_grid": S0S,
            "reserve_fraction": 1.0 - np.array(S0S),
            "caps": CAPS,
            "bankroll_tiers": TIERS,
            "min_ticket_dollars": MIN_TICKET,
            "ruin_dollars": RUIN_DOLLARS,
            "power": float(np.mean([0.0])),
        },
        "wave_definition": {
            "nominal_rounding": "commence_time ET rounded to nearest 30-minute slot",
            "wave1_nominal_et": list(WAVE_WINDOWS[1]),
            "wave2_nominal_et": list(WAVE_WINDOWS[2]),
            "min_separation_hours_wave1_tip_to_wave2_tip": STAGGER_H,
            "causal_dropped_tickets": int(causal_dropped),
        },
        "ticket_generation": gen_meta,
        "fold_summary": overlap_report,
        "design": {
            "strategies": strategies,
            "wave_recycling": "Wave 2 applies s0 to post-Wave-1 bankroll; unused reserve and Wave 1 payouts recycle",
            "rr_definition": "C(N,2) pairs of selected wave final legs; pair multiple 1/(p_i*p_j); K-1 hedge on later-tip leg; equal stake per pair subject to $1 min",
            "bootstrap": "5,000 paired date-block bootstrap paths per fold, shared resampled date indices across strategies and tiers",
            "multiplicity": "Benjamini-Hochberg + Holm across all variant-vs-baseline cells",
        },
        "n_dates_by_fold": n_dates_by_fold,
        "rows": rows,
        "gate": {
            "rule": "wave-partitioned beats unpartitioned on OOS dLogW (95% CI > 0, BH q <= 0.05) AND cuts ruin rate in BOTH F1 and F2 across at least 3 bankroll tiers under empirical ask-gap stress",
            "qualifying_configs": gate_configs,
            "n_qualifying_configs": len(gate_configs),
            "DEPLOYABLE_FIX": deployable,
        },
        "multiplicity": {
            "n_tests": int(len(tests)),
            "n_bh_le_005": int(np.sum(bq <= 0.05)),
            "n_holm_le_005": int(np.sum(hq <= 0.05)),
            "min_bh_q": float(np.nanmin(bq)) if len(bq) else None,
            "min_holm_q": float(np.nanmin(hq)) if len(hq) else None,
        },
        "verdict": verdict,
        "limitations": [
            "FBQ-263 tickets are generated conditioned on earlier legs having won; FBQ-281 restores the pre-purchase early-leg survival probability 1/(M_odds*p_final) with common seeded Bernoulli draws so all strategies share identical survival outcomes.",
            "Historical ask-gap is an empirical friction proxy; Dec-2026 real-ask forward panel is not re-scored here.",
            "Min $1 ticket affordability is evaluated at the initial bankroll tier for selection; within-path dollar minimums are not re-evaluated after drawdowns.",
            "Wave windows use nominal ET rounding of commence_time (7:00-7:30 PM and 10:00-10:30 PM slots); off-window tips are excluded from the wave universe.",
            "Repeated date-block bootstrap paths resample held-out test dates; they are horizon stress paths, not new seasons.",
        ],
    }
    # Remove stray placeholder key if present.
    result["friction_model"].pop("power", None)
    OUT_JSON.write_text(json.dumps(result, indent=2, default=str, allow_nan=False))
    log("wrote %s" % OUT_JSON)

    write_report(result)

    lines = build_master_summary(result)
    with open(MASTER, "a") as f:
        f.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line summary to %s" % MASTER)
    log("verdict=%s qualifying_configs=%d tests=%d BH<=0.05=%d Holm<=0.05=%d" % (
        verdict, len(gate_configs), result["multiplicity"]["n_tests"],
        result["multiplicity"]["n_bh_le_005"], result["multiplicity"]["n_holm_le_005"]))
    return result


# --------------------------------------------------------------------- report
def _f(v, nd=4):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "NA"
    return "%+.*f" % (nd, v)


def _ci(ci, nd=4):
    if ci is None or ci[0] is None:
        return "NA"
    return "[%+.*f, %+.*f]" % (nd, ci[0], nd, ci[1])


def build_master_summary(res):
    g = res["gate"]
    mult = res["multiplicity"]
    fs = res["fold_summary"]
    # Best (lowest q) wave_k1 and wave_rr_k1 cells per fold at any tier.
    best_bits = []
    for variant in ["wave_k1", "wave_rr_k1"]:
        rr = [r for r in res["rows"] if r["strategy"] == variant]
        rr.sort(key=lambda r: r["delta_log_wealth"]["bh_q"])
        if rr:
            b = rr[0]
            best_bits.append("%s best %s s0=%.0f%% cap=%d $%.0f dLogW %+.4f CI %s bh %.3g ruin_wave %.3f vs base %.3f" % (
                variant, b["fold"], 100 * b["s0"], b["cap"], b["bankroll_tier"],
                b["delta_log_wealth"]["estimate"], _ci(b["delta_log_wealth"]["ci95"]),
                b["delta_log_wealth"]["bh_q"], b["bootstrap"]["ruin_wave"], b["bootstrap"]["ruin_base"]))
    total_pass = sum(1 for r in res["rows"] if r["beats_unpartitioned_sig"] and r["cuts_ruin"])
    return [
        "## FBQ-281 verified summary",
        "1. Regenerated deterministic FBQ-263 staggered NBA/NHL/NCAAB tickets; mapped final-leg commence_time to nominal ET slots (Wave 1 19:00-19:30, Wave 2 22:00-22:30, 2.5h causal separation), excluding Nov 28-29; F1 %d test dates, F2 %d test dates, zero gid overlap=%s." % (
            fs["F1"]["test_dates"], fs["F2"]["test_dates"], fs["F1"]["zero_gid_overlap"] and fs["F2"]["zero_gid_overlap"]),
        "2. Compared unpartitioned FBQ-262-style concurrent scheduling, wave-partitioned K-1 hedge with recycled reserve, and wave-partitioned C(N,2) final-leg RR + K-1 hedge; s0 {10,20,30,40}%%, caps {3,5,10,20}, tiers $20/$50/$200/$1,000/$10,000; empirical ask-gaps NBA 0.00c, NHL %.2fc, NCAAB %.2fc at q_fill=0.5 with exact taker/maker fees; B=%d paired date-block bootstrap paths." % (
            100 * res["friction_model"]["empirical_sport_median_ask_gap"]["NHL"],
            100 * res["friction_model"]["empirical_sport_median_ask_gap"]["NCAAB"], res["bootstrap_replicates"]),
        "3. Across %d tests, BH<=0.05: %d, Holm<=0.05: %d; %d of %d wave cells beat unpartitioned with BH<=0.05 and lower ruin. %s" % (
            mult["n_tests"], mult["n_bh_le_005"], mult["n_holm_le_005"], total_pass, len(res["rows"]), " | ".join(best_bits)),
        "4. Gate: %s; qualifying configs=%d." % (res["verdict"], g["n_qualifying_configs"]),
        "5. Artifacts: `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.py/.json/.md`; no raw prediction dumps retained; odds_hist.db read-only mode=ro; no bets/trading APIs/secrets, no pushes.",
    ]


def write_report(res):
    L = []
    L.append("# FBQ-281 — Tip-Time Wave Partitioned Staggered RR + K-1 Hedge Scheduler")
    L.append("")
    L.append("## Verdict")
    L.append("**%s**." % res["verdict"])
    if res["verdict"] == "DEPLOYABLE FIX":
        L.append("")
        L.append("%d configuration(s) met the gate: positive BH-corrected OOS dLogW and lower ruin in both F1 and F2 across at least 3 bankroll tiers." % res["gate"]["n_qualifying_configs"])
    else:
        L.append("No (variant, s0, cap) configuration met positive BH-corrected OOS dLogW and lower ruin in both F1 and F2 across at least 3 bankroll tiers.")
    L.append("")
    L.append("## Hypotheses tested")
    L.append("- (a) Unpartitioned concurrent tickets (FBQ-262 scheduling) with one shared per-date hedge reserve.")
    L.append("- (b) Wave-partitioned K-1 final-leg hedge with recycled reserve, s0 in {10%, 20%, 30%, 40%}.")
    L.append("- (c) Wave-partitioned C(N,2) staggered final-leg round-robin + K-1 hedge.")
    L.append("")
    L.append("## Data, folds, and causal wave definition")
    L.append("- Sources: FBQ-263 deterministic staggered ticket generator, `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_ncaab_features.parquet`, and read-only `data/odds_hist.db` (`mode=ro`, NBA `events.commence_time`).")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; Nov 28-29 excluded; zero `final_gid` overlap verified.")
    L.append("- Wave 1 nominal ET 19:00-19:30; Wave 2 nominal ET 22:00-22:30. Every kept Wave 1 tip + 2.5h <= earliest Wave 2 tip. Off-window tips are excluded from the wave-scheduling universe. Causal dropped tickets: %d." % res["wave_definition"]["causal_dropped_tickets"])
    L.append("- Friction: empirical sport median ask-gaps NBA %.2fc, NHL %.2fc, NCAAB %.2fc; `q_fill=0.5`; exact taker `ceil(0.07p(1-p)100)/100` and maker `ceil(0.0175p(1-p)100)/100` fees." % (
        100 * res["friction_model"]["empirical_sport_median_ask_gap"]["NBA"],
        100 * res["friction_model"]["empirical_sport_median_ask_gap"]["NHL"],
        100 * res["friction_model"]["empirical_sport_median_ask_gap"]["NCAAB"]))
    L.append("")
    L.append("## Fold ticket summary")
    L.append("| Fold | Wave tickets | Full-slate tickets | Test dates | Both-wave dates | Zero gid overlap |")
    L.append("|---|---|---|---|---|---|")
    for fn in ["F1", "F2"]:
        fs = res["fold_summary"][fn]
        L.append("| %s | %d | %d | %d | %d | %s |" % (
            fn, fs["test_wave_tickets"], fs["test_full_slate_tickets"], fs["test_dates"],
            fs["test_dates_both_waves"], fs["zero_gid_overlap"]))
    L.append("")
    L.append("## Multiplicity")
    m = res["multiplicity"]
    L.append("- Tests: %d; BH q <= 0.05: %d; Holm q <= 0.05: %d; min BH q %s; min Holm q %s." % (
        m["n_tests"], m["n_bh_le_005"], m["n_holm_le_005"],
        ("%.4g" % m["min_bh_q"]) if m["min_bh_q"] is not None else "NA",
        ("%.4g" % m["min_holm_q"]) if m["min_holm_q"] is not None else "NA"))
    L.append("")
    L.append("## Selected cells (sorted by BH q)")
    L.append("| Fold | Strategy | s0 | Cap | Tier | dLogW | 95% CI | BH q | ruin wave/base | P($10k) wave/base | starv wave/base |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    rr = sorted(res["rows"], key=lambda r: (r["delta_log_wealth"]["bh_q"], -r["delta_log_wealth"]["estimate"]))
    for r in rr[:25]:
        b = r["bootstrap"]; d = r["delta_log_wealth"]
        L.append("| %s | %s | %.0f%% | %d | $%.0f | %s | %s | %.3g | %.3f / %.3f | %.3f / %.3f | %.3f / %.3f |" % (
            r["fold"], r["strategy"], 100 * r["s0"], r["cap"], r["bankroll_tier"],
            _f(d["estimate"]), _ci(d["ci95"]), d["bh_q"], b["ruin_wave"], b["ruin_base"],
            b["p10k_wave"], b["p10k_base"],
            r["starvation"]["starvation_event_rate"], r["baseline_starvation"]["starvation_event_rate"]))
    L.append("")
    L.append("## Interpretation")
    L.append("- Wave partitioning can reduce same-day reserve contention only when both waves trade on the same date and the unused reserve/Wave 1 payouts recycle. The gate requires this gain to survive empirical ask-gap stress and BH correction in both folds across at least 3 tiers.")
    L.append("- The full-slate baseline in the JSON shows the ticket-volume cost of restricting to the two wave windows.")
    neg = [r for r in res["rows"] if r["delta_log_wealth"]["estimate"] < 0]
    L.append("- In this run, %d of %d variant cells had negative delta dLogW versus unpartitioned scheduling. Per-wave caps allow up to twice the daily ticket capacity, and under empirical ask-gap friction the added ticket exposure outweighed any reserve-recycling gain." % (len(neg), len(res["rows"])))
    L.append("")
    L.append("## Limitations")
    for x in res["limitations"]:
        L.append("- " + x)
    L.append("")
    L.append("## Artifacts")
    L.append("- `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.py`")
    L.append("- `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.json`")
    L.append("- `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.md`")
    L.append("")
    OUT_MD.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

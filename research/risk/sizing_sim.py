#!/usr/bin/env python3
"""Risk & Bankroll: sizing Monte Carlo for 10x-50x parlay tickets. Analysis only (no API, no bets).

Model: a ticket at all-in multiple M (payout = M x all-in stake) hits with prob p = (1+e)/M,
where e is the edge relative to the price-implied rate (e=0 => break-even after fee and vig).
Stakes are whole dollars, minimum $1 per ticket (all-in). Ruin = bankroll under $1 at the
start of a round (no ticket can be placed). 200 rounds, N paths per cell.

Usage: python3 research/risk/sizing_sim.py [n_paths] [seed]
Writes research/risk/sizing_results.json
"""
import json, math, sys, os
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
ROUNDS = 200
CAP = 1e6
EDGES = [-0.31, 0.0, 0.10, 0.25, 0.50]
MULTS = [10, 20, 30]
STARTS = [7.5, 15, 20]
MAXK = 20  # practical cap on tickets per round
K_DISJOINT = 5


def kelly_total_fraction(p, M, k=K_DISJOINT):
    """Growth-optimal TOTAL fraction of bankroll spread equally over k independent tickets."""
    if p * M <= 1:
        return 0.0, 0.0
    from math import comb
    best, bf = 0.0, 0.0
    for f in np.arange(0.0005, 0.95, 0.0005):
        s = f / k
        g = 0.0
        for w in range(k + 1):
            pr = comb(k, w) * p ** w * (1 - p) ** (k - w)
            g += pr * math.log(1 - f + w * M * s)
        if g > best:
            best, bf = g, f
    return bf, best


def stakes(policy, B, rng, p, M, kf):
    """Return (k tickets array, stake per ticket array) for bankroll vector B."""
    n = len(B)
    Bf = np.floor(B)
    if policy == "half_1":
        k = np.maximum(1, np.minimum(np.minimum(Bf, np.floor(0.5 * B)), MAXK))
        return k, np.ones(n)
    if policy == "rec10":  # recommended info-stage rule: floor(10% of bankroll) $1 tickets, min 1, max 20
        k = np.maximum(1, np.minimum(np.minimum(Bf, np.floor(0.10 * B)), MAXK))
        return k, np.ones(n)
    if policy in ("blaine", "q25x5"):
        s = np.maximum(1, np.floor(0.25 * B / K_DISJOINT))
        k = np.minimum(K_DISJOINT, np.floor(B / s))
        k = np.maximum(k, 1)
        if policy == "blaine":
            low = B < 20
            k2 = np.maximum(1, np.minimum(np.minimum(Bf, np.floor(0.5 * B)), MAXK))
            k = np.where(low, k2, k)
            s = np.where(low, 1.0, s)
        return k, s
    if policy.startswith("info_"):  # forced $1 tickets, fixed count per round (information mode)
        c = int(policy.split("_")[1])
        return np.minimum(c, Bf), np.ones(n)
    if policy.startswith("kelly_"):
        c = float(policy.split("_")[1])
        T = c * kf * B  # target dollars this round
        if kf <= 0:
            return np.zeros(n), np.ones(n)
        s = np.floor(T / K_DISJOINT)
        big = s >= 1
        # sub-minimum: randomized whole-dollar count of $1 tickets with expected stake = T
        base = np.floor(T)
        n1 = base + (rng.random(n) < (T - base))
        k = np.where(big, K_DISJOINT, np.minimum(n1, Bf))
        s = np.where(big, s, 1.0)
        k = np.minimum(k, np.floor(B / s))
        return k, s
    raise ValueError(policy)


def run(policy, B0, e, M, rng):
    p = (1 + e) / M
    kf = kelly_total_fraction(p, M)[0] if policy.startswith("kelly_") else 0.0
    B = np.full(N, float(B0))
    ruined = np.zeros(N, bool)
    ruin_round = np.full(N, -1)
    tick = 0.0
    staked_first = None
    for r in range(ROUNDS):
        alive = (B >= 1) & ~ruined
        newly = (~alive) & (~ruined)
        ruin_round[newly] = r
        ruined |= ~alive
        k, s = stakes(policy, B, rng, p, M, kf)
        k = np.where(alive, k, 0)
        if r == 0:
            staked_first = float(np.mean(k * s))
        wins = rng.binomial(k.astype(np.int64), p)
        B = np.where(alive, B - k * s + wins * M * s, B)
        B = np.minimum(B, CAP)
        tick += float(np.sum(k))
    newly = (B < 1) & ~ruined
    ruin_round[newly] = ROUNDS
    ruined |= B < 1
    fin = B
    rr = ruin_round[ruin_round >= 0]
    return dict(
        p_ruin=float(ruined.mean()),
        med_final=float(np.median(fin)),
        q25=float(np.percentile(fin, 25)), q75=float(np.percentile(fin, 75)),
        p_above_start=float((fin > B0).mean()),
        p_double=float((fin >= 2 * B0).mean()),
        p_ge_1e6=float((fin >= CAP).mean()),
        mean_tickets_per_round=tick / N / ROUNDS,
        p_ruin_by_10=float(((ruin_round >= 0) & (ruin_round <= 10)).mean()),
        p_ruin_by_30=float(((ruin_round >= 0) & (ruin_round <= 30)).mean()),
        p_ruin_by_100=float(((ruin_round >= 0) & (ruin_round <= 100)).mean()),
        median_ruin_round=(float(np.median(rr)) if len(rr) else None),
        mean_tickets_per_path=tick / N,
        first_round_stake=staked_first,
        kelly_total_fraction=kf,
    )


def theory(e, M, k=K_DISJOINT):
    p = (1 + e) / M
    f1 = (p * M - 1) / (M - 1) if p * M > 1 else 0.0
    kf, g = kelly_total_fraction(p, M, k)
    return dict(p=p, single_ticket_kelly=f1, five_ticket_total_kelly=kf, log_growth_at_kelly=g)


def growth_at(f_total, e, M, k=K_DISJOINT):
    from math import comb
    p = (1 + e) / M
    s = f_total / k
    return sum(comb(k, w) * p ** w * (1 - p) ** (k - w) * math.log(1 - f_total + w * M * s) for w in range(k + 1))


def exact_round_growth(B, k, s, e, M):
    """E[log(B'/B)] for one round of k independent tickets of $s each (no ruin floor needed: W=0 leaves B-k*s>0)."""
    from math import comb
    p = (1 + e) / M
    return sum(comb(k, w) * p ** w * (1 - p) ** (k - w) * math.log((B - k * s + w * M * s) / B) for w in range(k + 1))


if __name__ == "__main__":
    rng = np.random.default_rng(SEED)
    pols = ["half_1", "q25x5", "blaine", "rec10", "kelly_0.25", "kelly_0.5", "info_1", "info_3"]
    out = {"params": dict(paths=N, rounds=ROUNDS, seed=SEED, cap=CAP, edges=EDGES, mults=MULTS, starts=STARTS, k_disjoint=K_DISJOINT), "mc": [], "theory": []}
    for M in MULTS:
        for e in EDGES:
            t = theory(e, M)
            t.update(e=e, M=M)
            t["growth_half_bankroll_per_round_5tix"] = growth_at(0.5, e, M)
            t["growth_25pct_per_round_5tix"] = growth_at(0.25, e, M)
            t["exact_round_growth"] = {
                "B15_half_7x1": exact_round_growth(15, 7, 1, e, M),
                "B20_25pct_5x1": exact_round_growth(20, 5, 1, e, M),
                "B7.5_half_3x1": exact_round_growth(7.5, 3, 1, e, M),
                "B15_rec10_1x1": exact_round_growth(15, 1, 1, e, M),
                "B20_rec10_2x1": exact_round_growth(20, 2, 1, e, M),
            }
            out["theory"].append(t)
            for B0 in STARTS:
                for pol in pols:
                    if pol.startswith("kelly") and e <= 0:
                        continue
                    r = run(pol, B0, e, M, rng)
                    r.update(policy=pol, B0=B0, e=e, M=M)
                    out["mc"].append(r)
        print("done M", M, flush=True)
    json.dump(out, open(os.path.join(ROOT, "sizing_results.json"), "w"), indent=1)
    print("wrote sizing_results.json")

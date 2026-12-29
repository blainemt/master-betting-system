#!/usr/bin/env python3
"""Power / false-promotion simulation for the scale-up tiers (analysis only, no API).

Ticket-level test: tickets at all-in multiple M=20 (p0 = 1/20 is the break-even hit rate). True hit
rate = rho * p0. Tier-1/2 ticket-level condition = exact one-sided lower confidence bound on rho >= 1.
Peeks every 25 graded tickets up to 600.
Leg-level test: analytic number of graded legs needed (game-cluster design effect D) for the lower
bound on hit/ask to clear the per-leg ratio that a ticket's fair_ratio requires.
Writes research/risk/scaleup_power_results.json
"""
import json, os, math
import numpy as np
from scipy.stats import binom

ROOT = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(11)
M = 20
P0 = 1 / M
RHOS = [0.69, 0.85, 1.0, 1.1, 1.25, 1.5, 2.0]
PEEKS = list(range(25, 601, 25))
SIMS = 4000


def passes(n, w, alpha, hits_min, rho_min=1.0):
    """exact: lower bound on rho >= rho_min  <=>  P(X >= w | rho_min*p0) <= alpha."""
    if w < hits_min:
        return False
    return binom.sf(w - 1, n, min(1.0, rho_min * P0)) <= alpha


def first_pass(rho, alpha, hits_min, n_min, rho_min=1.0):
    X = rng.random((SIMS, PEEKS[-1])) < rho * P0
    cs = X.cumsum(axis=1)
    res = np.full(SIMS, np.inf)
    for n in PEEKS:
        if n < n_min:
            continue
        w = cs[:, n - 1]
        ok = np.array([passes(n, int(x), alpha, hits_min, rho_min) for x in w]) & np.isinf(res)
        res[ok] = n
    return res


out = {"M": M, "break_even_hit_rate": P0, "rows": []}
configs = [
    ("ticket_T1_alpha10_n60_hits5", dict(alpha=0.10, hits_min=5, n_min=60)),
    ("ticket_T2_alpha10_n200_hits12", dict(alpha=0.10, hits_min=12, n_min=200)),
    ("ticket_T2b_alpha05_n200_hits12", dict(alpha=0.05, hits_min=12, n_min=200)),
]
for name, cfg in configs:
    for rho in RHOS:
        r = first_pass(rho, **cfg)
        ok = np.isfinite(r)
        row = dict(rule=name, rho=rho, p_pass_by_300=float((r <= 300).mean()), p_pass_by_600=float(ok.mean()),
                   median_tickets_if_pass=(float(np.median(r[ok])) if ok.any() else None))
        out["rows"].append(row)
        print(row, flush=True)

# stop rule: upper bound on rho < 1 (hits significantly below break-even), n>=100, alpha 0.05
def first_stop(rho, alpha=0.05, n_min=100):
    X = rng.random((SIMS, PEEKS[-1])) < rho * P0
    cs = X.cumsum(axis=1)
    res = np.full(SIMS, np.inf)
    for n in PEEKS:
        if n < n_min:
            continue
        w = cs[:, n - 1]
        ok = (binom.cdf(w, n, P0) <= alpha) & np.isinf(res)
        res[ok] = n
    return res


for rho in RHOS:
    r = first_stop(rho)
    ok = np.isfinite(r)
    row = dict(rule="stop_P(X<=w|rho=1)<=0.05_n100", rho=rho, p_pass_by_300=float((r <= 300).mean()),
               p_pass_by_600=float(ok.mean()), median_tickets_if_pass=(float(np.median(r[ok])) if ok.any() else None))
    out["rows"].append(row)
    print(row, flush=True)

# leg-level analytic: hit/ask LCB (one-sided 90%) must clear r_req = (1/fair_ratio)^(1/n)
legrows = []
D = 1.4  # game-cluster variance inflation (same-game overdispersion, Blindspots/Risk estimate 1.3-1.5)
z90 = 1.2816
for n_legs_per_ticket in (12, 16, 20):
    for fr in (0.69, 0.89):
        r_req = (1 / fr) ** (1 / n_legs_per_ticket)
        for ask in (0.88,):
            for d_true in (0.01, 0.02, 0.03, 0.04, 0.06):
                ratio_true = 1 + d_true
                gap = ratio_true - r_req
                if gap <= 0:
                    legs = None
                else:
                    sig = math.sqrt((1 - ask) / ask)  # sd of hit/ask per leg, relative
                    legs = (z90 * math.sqrt(D) * sig / gap) ** 2
                ev = fr * ratio_true ** n_legs_per_ticket
                legrows.append(dict(n_legs=n_legs_per_ticket, fair_ratio=fr, ask=ask, r_req=r_req, true_leg_ratio=ratio_true,
                                    ticket_EV_per_dollar=ev, legs_needed_90LCB=legs,
                                    tickets_needed=(legs / n_legs_per_ticket if legs else None)))
out["leg_level"] = legrows
json.dump(out, open(os.path.join(ROOT, "scaleup_power_results.json"), "w"), indent=1)
for r in legrows:
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

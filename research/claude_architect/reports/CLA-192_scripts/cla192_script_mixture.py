#!/usr/bin/env python3
"""CLA-192 prototype: script-state mixture joint simulator and dispersion audit.

SHADOW / RESEARCH ONLY. Reads JSONL files, writes JSONL shadow rows. It never opens a
database, never calls an exchange API and never places, creates or accepts anything.

Model (report section 5):
  * A game has a small set of script states s with pregame probabilities pi_s.
      NBA: OT, H15 (home wins by 15+), A15 (away wins by 15+), C (everything else).
      NHL: own-team goals bucket 0-1, 2, 3, 4, 5+ (per team-game).
  * Each leg i has a price-anchored marginal p_i (ask, mid or min(model, mid)) and a
    class tilt t[c_i][s] = sum(y - p) / (n + K) over strictly earlier legs of class c_i
    whose game ended in state s (relative to the leg's own team).
  * Conditional probability  p_i|s = clip(p_i + t[c_i][s] - sum_s pi_s * t[c_i][s]),
    so the marginal stays at p_i.
  * Joint for a same-game block = sum_s pi_s * prod_i p_i|s.

Usage:
  python3 cla192_script_mixture.py --selftest
  python3 cla192_script_mixture.py --legs legs.jsonl --out shadow.jsonl

Input leg row (JSONL): {"ticket": str, "game": str, "sport": "nba"|"nhl", "leg": str,
  "cls": str, "side": "A"|"B"|"G", "p": float, "home_spread": float|null,
  "team_lambda": float|null, "tilt": {state: float}}
"""
import argparse
import json
import math
import sys
from collections import defaultdict

NBA_STATES = ("OT", "H15", "A15", "C")
NHL_STATES = ("g01", "g2", "g3", "g4", "g5p")
K_SHRINK = 30          # pseudo-count in every tilt
SIGMA_PRIOR = 13.5     # NBA margin-vs-spread SD prior (30 pseudo-games)
P_OT_PRIOR = (3, 50)   # NBA overtime prior: 3 in 50
BLOWOUT = 14.5         # continuity-corrected 15+ margin


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def clip(p, lo=0.01, hi=0.995):
    return lo if p < lo else hi if p > hi else p


def nba_state_probs(home_spread, sigma, p_ot):
    """home_spread: closing home line, negative = home favoured."""
    mu = -home_spread
    p_h = (1.0 - p_ot) * (1.0 - norm_cdf((BLOWOUT - mu) / sigma))
    p_a = (1.0 - p_ot) * norm_cdf((-BLOWOUT - mu) / sigma)
    return {"OT": p_ot, "H15": p_h, "A15": p_a, "C": 1.0 - p_ot - p_h - p_a}


def nba_sigma(sum_sq_resid, n_games):
    return math.sqrt((sum_sq_resid + 30 * SIGMA_PRIOR ** 2) / (n_games + 30))


def nba_p_ot(n_ot, n_games):
    return (n_ot + P_OT_PRIOR[0]) / (n_games + P_OT_PRIOR[1])


def rel_state(state, side):
    """Map a game state to the state seen from the leg's team (A = away, B = home, G = game)."""
    if state in ("OT", "C"):
        return state
    if side == "G":
        return "B15"
    return "W15" if (side == "B") == (state == "H15") else "L15"


def nhl_bucket_probs(lam):
    e = math.exp(-lam)
    p = [e + e * lam, e * lam ** 2 / 2, e * lam ** 3 / 6, e * lam ** 4 / 24]
    p.append(1.0 - sum(p))
    return dict(zip(NHL_STATES, p))


def nhl_bucket(goals):
    return NHL_STATES[min(max(goals - 1, 0), 4)]


def tilt(sum_resid, n):
    return sum_resid / (n + K_SHRINK)


def cond_probs(p, tilts, pi):
    """tilts and pi are keyed by the same states. Returns {state: p_i|s}."""
    tbar = sum(pi[s] * tilts.get(s, 0.0) for s in pi)
    return {s: clip(p + tilts.get(s, 0.0) - tbar) for s in pi}


def block_joint(legs, pi):
    """legs: list of (p, tilts keyed by game state). Returns (product, mixture)."""
    prod = 1.0
    for p, _ in legs:
        prod *= p
    mix = 0.0
    for s, w in pi.items():
        term = w
        for p, tilts in legs:
            term *= cond_probs(p, tilts, pi)[s]
        mix += term
    return prod, mix


def implied_phi(p1, p2, joint):
    v = math.sqrt(p1 * (1 - p1) * p2 * (1 - p2))
    return (joint - p1 * p2) / v if v > 0 else 0.0


def dispersion(groups):
    """groups: iterable of lists of (p, y). Returns (D, SE): sum (M-E)^2 / sum V with a
    ratio-estimator sandwich error. D near 1 means the independent simulation fits."""
    rows = []
    for g in groups:
        m = sum(1 - y for _, y in g)
        e = sum(1 - p for p, _ in g)
        v = sum(p * (1 - p) for p, _ in g)
        rows.append((m, e, v))
    sv = sum(v for _, _, v in rows)
    if sv <= 0:
        return float("nan"), float("nan")
    d = sum((m - e) ** 2 for m, e, _ in rows) / sv
    se = math.sqrt(sum(((m - e) ** 2 - d * v) ** 2 for m, e, v in rows)) / sv
    return d, se


def poisson_binomial(ps):
    f = [1.0]
    for p in ps:
        g = [0.0] * (len(f) + 1)
        for k, w in enumerate(f):
            g[k] += w * (1 - p)
            g[k + 1] += w * p
        f = g
    return f


def shadow_rows(legs, sigma=14.4, p_ot=0.05):
    """Group legs by (ticket, game) and emit one shadow row per same-game block."""
    blocks = defaultdict(list)
    for r in legs:
        blocks[(r["ticket"], r["game"])].append(r)
    for (ticket, game), ls in sorted(blocks.items()):
        sport = ls[0]["sport"]
        if sport == "nba" and ls[0].get("home_spread") is not None:
            pi = nba_state_probs(ls[0]["home_spread"], sigma, p_ot)
            items = [(r["p"], {s: r.get("tilt", {}).get(rel_state(s, r["side"]), 0.0) for s in pi}) for r in ls]
        elif sport == "nhl" and ls[0].get("team_lambda") is not None:
            pi = nhl_bucket_probs(ls[0]["team_lambda"])
            items = [(r["p"], r.get("tilt", {})) for r in ls]
        else:
            pi = {"C": 1.0}
            items = [(r["p"], {}) for r in ls]
        prod, mix = block_joint(items, pi)
        yield {
            "schema": "cla192_script_mixture_shadow_v1",
            "ticket": ticket, "game": game, "sport": sport, "n_legs": len(ls),
            "state_probs": {k: round(v, 5) for k, v in pi.items()},
            "p_block_product": round(prod, 6), "p_block_mixture": round(mix, 6),
            "ratio_mixture_to_product": round(mix / prod, 5) if prod > 0 else None,
            "flags": sorted({f for r in ls for f in r.get("flags", [])}),
            "action": "SHADOW_ONLY",
        }


def selftest():
    ok = True

    def chk(name, got, want, tol=1e-5):
        nonlocal ok
        good = abs(got - want) <= tol
        ok = ok and good
        print(("ok   " if good else "FAIL ") + name, round(got, 7), "want", want)

    # Golden values from the jq run (last row of wf_legs.jsonl): hsp -3.5, sigma 14.4325, p_ot 0.0429185
    pi = nba_state_probs(-3.5, 14.432496262144243, 0.04291845493562232)
    chk("nba pi H15", pi["H15"], 0.213409590061566)
    chk("nba pi A15", pi["A15"], 0.10160838059302907)
    chk("nba pi C", pi["C"], 0.6420635744097827)
    b = nhl_bucket_probs(3.0)
    chk("nhl P(0-1 | 3.0)", b["g01"], 0.1991483, 1e-6)
    chk("nhl P(5+ | 3.0)", b["g5p"], 0.1847367, 1e-6)
    prod, mix = block_joint([(0.9, {"x": 0.02, "y": -0.08}), (0.9, {"x": 0.02, "y": -0.08})], {"x": 0.8, "y": 0.2})
    chk("block product", prod, 0.81, 1e-9)
    chk("block mixture", mix, 0.8116, 1e-9)
    chk("implied phi", implied_phi(0.9, 0.9, mix), 0.0177778, 1e-6)
    chk("rel W15", 1.0 if rel_state("H15", "B") == "W15" else 0.0, 1.0)
    chk("rel L15", 1.0 if rel_state("H15", "A") == "L15" else 0.0, 1.0)
    d, _ = dispersion([[(0.9, 1), (0.9, 0)], [(0.9, 1), (0.9, 1)]])
    chk("dispersion", d, (0.8 ** 2 + 0.2 ** 2) / 0.36, 1e-9)
    f = poisson_binomial([0.7] * 16)
    chk("P(16 of 16 at 0.70)", f[16], 0.003323, 1e-6)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs")
    ap.add_argument("--out")
    ap.add_argument("--sigma", type=float, default=14.4)
    ap.add_argument("--p-ot", type=float, default=0.05)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.legs or not a.out:
        ap.error("--legs and --out are required unless --selftest is given")
    with open(a.legs) as fh:
        legs = [json.loads(line) for line in fh if line.strip()]
    with open(a.out, "w") as fh:
        for row in shadow_rows(legs, a.sigma, a.p_ot):
            fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""CLA-089 slip-level probability calculator for exactly-16-leg Dabble slips.

PROTOTYPE. This file was NOT executed in the authoring session (the runner refused
Python). Its arithmetic mirrors a jq program that was executed; see README.md and
report section 7.4. Run `python3 cla089_slip_calc.py --selftest` first and expect PASS.

Research only: reads a slip JSON, prints a shadow record. No network, no database,
no order placement. Standard library only.

Model (report sections 4, 6, 7):
  p_i(s; theta) = (1 - e_i) * sigmoid(theta + delta_i(s)) + e_i * x_i
  anchored leg : solve theta so that sum_s pi0(s) p_i(s) = anchor - h_ref, then re-mix with pi1, e1
  unanchored   : theta = logit(model clean-game probability)
  game block   : sum_s pi(s) * integral over a residual game factor of PoissonBinomial(legs | s, z)
  slip         : convolution of game blocks (games independent)
"""
import json
import math
import sys
from statistics import NormalDist

SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}   # six core sports only
HEDGE16 = [10000.0, 250.0, 20.0, 8.0, 3.0, 1.0, 0.5]       # payout per $1 by misses 0..6
H_REF = 0.005                                              # CLA-055 reference-price allowance
_N = NormalDist()

# ---- lookup tables (report sections 2.1, 3.3, 4.2). [M] measured, [P] prior ----------------
# Basketball / football state order: [clean, home blowout win, away blowout win, overtime]
# (spread upper edge, blowout probability, overtime probability)
STATE_BY_SPREAD = {
    "nba":   [(99, 0.198, 0.044)],                                   # flat in 344 games [M]
    "nfl":   [(3, 0.141, 0.052), (6.5, 0.132, 0.068), (10, 0.192, 0.059), (99, 0.322, 0.016)],
    "ncaab": [(3, 0.095, 0.095), (7, 0.103, 0.078), (12, 0.188, 0.053), (20, 0.369, 0.029), (99, 0.748, 0.004)],
    "ncaaf": [(3.5, 0.113, 0.041), (10, 0.124, 0.071), (20, 0.231, 0.038), (99, 0.435, 0.0)],
}
NHL_PI = [0.448, 0.170, 0.156, 0.226]   # [other regulation, home scored into EN, away scored into EN, OT/SO] [M]
MLB_PI = [0.914, 0.086]                 # [nine innings, extra innings] [M]

# More-side log-odds shifts: (own-team blowout win, own-team blowout loss, overtime)
SHIFT = {
    ("nba", "starter", "pooled"):   (-0.1923, -1.0532, 0.2050),      # [M]
    ("nba", "starter", "points"):   (-0.2162, -1.2107, 0.1007),
    ("nba", "starter", "rebounds"): (-0.5646, -1.0461, 0.2805),
    ("nba", "starter", "assists"):  (0.2367, -0.8731, 0.2448),
    ("nba", "bench", "pooled"):     (0.3049, -0.2855, 0.0565),
    ("ncaab", "starter", "pooled"): (-0.1923, -1.0532, 0.2050),      # NBA values as prior [P]
    ("ncaab", "bench", "pooled"):   (0.3049, -0.2855, 0.0565),       # [P]
    ("nfl", "regular", "pooled"):   (0.0, 0.0, 0.25),                # [P]
    ("ncaaf", "regular", "pooled"): (0.0, 0.0, 0.25),                # [P]
    # NHL: (own team scored into empty net, opponent scored into empty net, OT/SO), top scorers [M]
    ("nhl", "top", "points"):  (0.658, -0.450, 0.144),
    ("nhl", "top", "assists"): (0.480, -0.519, 0.107),
    ("nhl", "top", "goals"):   (0.567, -0.376, 0.066),
    ("nhl", "top", "shots"):   (0.150, 0.038, 0.264),
}
MLB_EXTRAS_SHIFT = {"batter": 0.20, "pitcher": 0.0}                  # [P]

EXIT = {                                                             # CLA-039 [Q]
    ("nba", "starter"): 0.0111, ("nba", "bench"): 0.0364,
    ("ncaab", "starter"): 0.0111, ("ncaab", "bench"): 0.0364,        # [P]
    ("nfl", "regular"): 0.0203, ("ncaaf", "regular"): 0.0203,
    ("nhl", "top"): 0.003, ("mlb", "batter"): 0.0, ("mlb", "pitcher"): 0.0,
}


def sigmoid(v):
    return 1.0 / (1.0 + math.exp(-v))


def logit(p):
    return math.log(p / (1.0 - p))


def state_probs(sport, spread_abs=0.0, fav_is_home=True):
    """State probabilities for one game. Blowout mass is split by w_fav [P]."""
    if sport == "nhl":
        return list(NHL_PI)
    if sport == "mlb":
        return list(MLB_PI)
    for edge, blow, ot in STATE_BY_SPREAD[sport]:
        if spread_abs <= edge:
            break
    w_fav = min(max(0.5 + 0.035 * spread_abs, 0.5), 0.95)
    home_w = blow * (w_fav if fav_is_home else 1.0 - w_fav)
    away_w = blow - home_w
    return [1.0 - blow - ot, home_w, away_w, ot]


def leg_params(leg):
    """delta (per state, already signed for the leg's side), exit rate e, exit outcome x."""
    sport, role = leg["sport"], leg.get("role", "starter")
    sign = 1.0 if leg["side"] == "more" else -1.0
    if sport == "mlb":
        d = [0.0, MLB_EXTRAS_SHIFT[role]]
    else:
        fam = leg.get("stat_family", "pooled")
        key = (sport, role, fam) if (sport, role, fam) in SHIFT else (sport, role, "pooled")
        if key not in SHIFT:                 # NHL families without a pooled row fall back to points
            key = (sport, role, "points")
        win, loss, ot = SHIFT[key]
        d = [0.0, win, loss, ot] if leg.get("is_home", True) else [0.0, loss, win, ot]
    delta = [sign * v for v in d]
    e = leg.get("e", EXIT.get((sport, role), 0.0))
    c = leg.get("cleared_share", 0.0)
    x = c if leg["side"] == "more" else 1.0 - c
    return delta, e, x


def leg_state_probs(theta, delta, e, x, rho=0.0, z=0.0, sign=1.0):
    """Hit probability in each state; optional residual game factor z with latent rho >= 0."""
    out = []
    for d in delta:
        q = sigmoid(theta + d)
        if rho > 0.0:
            q = min(max(q, 1e-12), 1.0 - 1e-12)
            q = _N.cdf((_N.inv_cdf(q) - sign * math.sqrt(rho) * z) / math.sqrt(1.0 - rho))
        out.append((1.0 - e) * q + e * x)
    return out


def mixture(theta, delta, pi, e, x):
    return sum(w * p for w, p in zip(pi, leg_state_probs(theta, delta, e, x)))


def solve_theta(p, delta, pi, e, x, steps=50):
    lo, hi = -12.0, 12.0
    for _ in range(steps):
        mid = (lo + hi) / 2.0
        if mixture(mid, delta, pi, e, x) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def pb_miss_pmf(ps):
    """Poisson-binomial pmf of the number of MISSES for independent hit probabilities ps."""
    pmf = [1.0]
    for p in ps:
        new = [0.0] * (len(pmf) + 1)
        for k, v in enumerate(pmf):
            new[k] += v * p
            new[k + 1] += v * (1.0 - p)
        pmf = new
    return pmf


def conv(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, u in enumerate(a):
        for j, v in enumerate(b):
            out[i + j] += u * v
    return out


def block_pmf(legs, pi, rho=0.0, nodes=41):
    """Miss pmf for the legs of one game. Each leg dict needs theta, delta, e, x and optional
    copula sign (+1 default; flip one leg of an opposed pair and pass |rho| for a negative cell)."""
    out = [0.0] * (len(legs) + 1)
    if rho > 0.0:
        zs = [-6.0 + 12.0 * i / (nodes - 1) for i in range(nodes)]
        ws = [math.exp(-0.5 * z * z) for z in zs]
        tot = sum(ws)
        ws = [w / tot for w in ws]
    else:
        zs, ws = [0.0], [1.0]
    for z, wz in zip(zs, ws):
        per_leg = [leg_state_probs(l["theta"], l["delta"], l["e"], l["x"], rho, z, l.get("csign", 1.0))
                   for l in legs]
        for s, w in enumerate(pi):
            for k, v in enumerate(pb_miss_pmf([pl[s] for pl in per_leg])):
                out[k] += wz * w * v
    return out


def slip_pmf(blocks):
    pmf = [1.0]
    for b in blocks:
        pmf = conv(pmf, b)
    return pmf


def metrics(pmf, table=HEDGE16):
    em = sum(k * v for k, v in enumerate(pmf))
    return {
        "exp_hits": len(pmf) - 1 - em, "exp_misses": em,
        "P0": pmf[0], "S3": sum(pmf[:4]), "S5": sum(pmf[:6]), "S6": sum(pmf[:7]),
        "table_value": sum(t * pmf[k] for k, t in enumerate(table) if k < len(pmf)),
    }


def score_slip(slip, h_ref=H_REF):
    """slip = {"slip_id", "stake_usd", "legs": [16 legs], "games": {game_id: {...}}}.
    Leg: sport, game_id, side (more|less), role, stat_family, is_home, and either anchor or model_p.
    Game: sport, spread_abs_anchor, spread_abs_now, fav_is_home, optional rho (residual latent, >= 0)."""
    legs = slip["legs"]
    if len(legs) != 16:
        raise ValueError("NO_SLIP: a Dabble slip is always exactly 16 legs, got %d" % len(legs))
    for leg in legs:
        if leg["sport"] not in SPORTS:
            raise ValueError("NO_SLIP: sport outside the six core sports: %s" % leg["sport"])
    out_legs, by_game = [], {}
    for leg in legs:
        g = slip["games"][leg["game_id"]]
        pi0 = g.get("pi0") or state_probs(leg["sport"], g.get("spread_abs_anchor", 0.0), g.get("fav_is_home", True))
        pi1 = g.get("pi1") or state_probs(leg["sport"], g.get("spread_abs_now", g.get("spread_abs_anchor", 0.0)),
                                          g.get("fav_is_home", True))
        delta, e0, x = leg_params(leg)
        if "delta" in leg:
            delta = leg["delta"]
        if "x" in leg:
            x = leg["x"]
        e1 = leg.get("e1", e0)
        if leg.get("anchor") is not None:
            target = leg["anchor"] - h_ref - leg.get("h_stale", 0.0)
            theta = solve_theta(target, delta, pi0, e0, x)
            src = leg.get("anchor_src", "anchor")
        else:
            theta = logit(leg["model_p"])
            src = "model"
        p_state = leg_state_probs(theta, delta, e1, x)
        p_final = sum(w * p for w, p in zip(pi1, p_state))
        base = leg["anchor"] if leg.get("anchor") is not None else leg["model_p"]
        rec = dict(leg, delta=delta, e0=e0, e1=e1, x=x, pi0=pi0, pi1=pi1, theta=theta, p_state=p_state,
                   p_final=p_final, haircut=base - p_final, anchor_src=src)
        out_legs.append(rec)
        by_game.setdefault(leg["game_id"], []).append(rec)
    blocks = [block_pmf(gl, gl[0]["pi1"], slip["games"][gid].get("rho", 0.0)) for gid, gl in by_game.items()]
    pmf = slip_pmf(blocks)
    indep = pb_miss_pmf([l["p_final"] for l in out_legs])
    return {
        "schema": "cla089.slip.v1", "slip_id": slip.get("slip_id"), "n_legs": len(out_legs),
        "stake_usd": slip.get("stake_usd"), "legs": out_legs,
        "miss_pmf": {"mixture_design": pmf, "independent": indep},
        "metrics": metrics(pmf), "metrics_independent": metrics(indep),
        "decision": "SHADOW_ONLY",
    }


def _golden_slip():
    pn, ph = [0.758, 0.099, 0.099, 0.044], [0.448, 0.17, 0.156, 0.226]
    bh, ba = [0, -0.1923, -1.0532, 0.205], [0, -1.0532, -0.1923, 0.205]
    hh, ha = [0, 0.658, -0.45, 0.144], [0, -0.45, 0.658, 0.144]
    neg = lambda d: [-v for v in d]
    more = lambda p, d, e: {"p": p, "delta": d, "e": e, "x": 0.0}
    less = lambda p, d, e: {"p": p, "delta": neg(d), "e": e, "x": 1.0}
    en, eh = 0.0086, 0.003
    return [
        ([less(0.62, bh, en), less(0.58, bh, en)], pn), ([more(0.60, bh, en), less(0.66, ba, en)], pn),
        ([less(0.71, bh, en), less(0.64, ba, en)], pn), ([more(0.57, bh, en), more(0.61, bh, en)], pn),
        ([less(0.72, hh, eh), less(0.68, hh, eh)], ph), ([less(0.70, hh, eh), less(0.66, ha, eh)], ph),
        ([more(0.60, hh, eh), less(0.74, hh, eh)], ph), ([less(0.63, ha, eh), less(0.69, ha, eh)], ph),
    ]


def selftest():
    games = _golden_slip()
    blocks = []
    for legs, pi in games:
        for l in legs:
            l["theta"] = solve_theta(l["p"], l["delta"], pi, l["e"], l["x"])
        blocks.append(block_pmf(legs, pi))
    m = metrics(slip_pmf(blocks))
    ind = metrics(pb_miss_pmf([l["p"] for legs, _ in games for l in legs]))
    first = games[0][0][0]
    checks = [
        ("theta_first", first["theta"], 0.3774, 2e-4),
        ("P0", m["P0"], 0.001012, 2e-6), ("S3", m["S3"], 0.1343, 1e-4), ("S5", m["S5"], 0.4919, 1e-4),
        ("S6", m["S6"], 0.6904, 1e-4), ("G", m["table_value"], 14.4914, 2e-3), ("EM", m["exp_misses"], 5.590, 1e-3),
        ("indep_P0", ind["P0"], 0.000982, 2e-6), ("indep_S5", ind["S5"], 0.4918, 1e-4),
        ("indep_G", ind["table_value"], 14.1510, 2e-3),
        # CLA-055 section 2.1: 16 independent legs at 0.563
        ("pb_0.563_S5", metrics(pb_miss_pmf([0.563] * 16))["S5"], 0.2281, 1e-4),
        ("pb_0.563_G", metrics(pb_miss_pmf([0.563] * 16))["table_value"], 2.1126, 1e-3),
    ]
    # CLA-055 section 4.2: 8 games x 2 same-direction legs, latent rho 0.10, p = 0.563 -> S5 23.6%, G 2.75
    th = logit(0.563)
    blk = block_pmf([{"theta": th, "delta": [0.0], "e": 0.0, "x": 0.0}] * 2, [1.0], rho=0.10)
    c = metrics(slip_pmf([blk] * 8))
    checks += [("copula_S5", c["S5"], 0.236, 1.5e-3), ("copula_G", c["table_value"], 2.75, 2e-2)]
    ok = True
    for name, got, want, tol in checks:
        good = abs(got - want) <= tol
        ok = ok and good
        print("%-14s got %.6f want %.6f %s" % (name, got, want, "ok" if good else "FAIL"))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    if len(sys.argv) != 2:
        sys.exit("usage: cla089_slip_calc.py --selftest | <slip.json>")
    with open(sys.argv[1]) as fh:
        print(json.dumps(score_slip(json.load(fh)), indent=1))

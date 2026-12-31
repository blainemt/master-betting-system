"""cla958_joint_audit_shadow.py

UNEXECUTED sketch (python3 was refused in the CLA-958 runner). Research only.
It reads nothing and writes nothing: ticket_audit() returns a dict that a
shadow logger can append as one JSON line. It never changes a leg probability.

Schema: cla958.joint_audit_shadow.v1 (see report section 7.3).
"""
from math import sqrt

# 2026-27 same-player residual correlations, CLA-958 section 4.2 (reference only).
RHO_REF = {"FF": 0.05, "CC": 0.035, "FC": -0.02}
MAX_WIDTH = 0.05
NHL_TEAM_NO_CAP = 2


def poisson_binomial_misses(ps):
    """Distribution of the number of missed legs for independent legs."""
    pmf = [1.0]
    for p in ps:
        q = 1.0 - p
        nxt = [0.0] * (len(pmf) + 1)
        for k, w in enumerate(pmf):
            nxt[k] += w * p        # leg hits: miss count unchanged
            nxt[k + 1] += w * q    # leg misses
        pmf = nxt
    return pmf


def pair_direction(a, b):
    """FF = two YES floors, CC = two NO ceilings, FC = one of each."""
    kinds = sorted(("F" if x["side"] == "yes" else "C") for x in (a, b))
    return "".join(kinds).replace("CF", "FC")


def ticket_audit(legs):
    """legs: list of dicts with keys
    ticker, sport, game, team, player (None for game-line legs), stat, side, mid, width.
    """
    flags = set()
    pairs = {"FF": 0, "CC": 0, "FC": 0}
    ps = [x["mid"] for x in legs]
    p_all = 1.0
    for p in ps:
        p_all *= p
    credit_ref = 1.0
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            a, b = legs[i], legs[j]
            if a["player"] is None or a["player"] != b["player"] or a["game"] != b["game"]:
                continue
            if a["stat"] == b["stat"]:
                flags.add("SAME_LADDER")  # nested rungs: the builder must keep one
                continue
            d = pair_direction(a, b)
            pairs[d] += 1
            flags.add("ANTI_ALIGNED" if d == "FC" else "SAME_PLAYER_STACK")
            pa, pb = a["mid"], b["mid"]
            credit_ref *= 1.0 + RHO_REF[d] * sqrt((1 - pa) * (1 - pb) / (pa * pb))
    nhl = {}
    for x in legs:
        if x["sport"] == "nhl" and x["side"] == "no" and x["player"] is not None:
            key = (x["game"], x["team"])
            nhl[key] = nhl.get(key, 0) + 1
    nhl_max = max(nhl.values()) if nhl else 0
    if nhl_max > NHL_TEAM_NO_CAP:
        flags.add("NHL_TEAM_NO_GT2")
    if any(x["width"] > MAX_WIDTH for x in legs):
        flags.add("WIDE_QUOTE")
    pmf = poisson_binomial_misses(ps)
    return {
        "schema": "cla958.joint_audit_shadow.v1",
        "n_legs": len(legs),
        "p_all_indep": p_all,
        "p_miss0": pmf[0],
        "p_miss1": pmf[1] if len(pmf) > 1 else 0.0,
        "p_miss2plus": max(0.0, 1.0 - sum(pmf[:2])),
        "same_player_pairs": pairs,
        "credit_ref": credit_ref,  # reference only; never multiplied into p_all_indep
        "nhl_team_no_max": nhl_max,
        "flags": sorted(flags),
        "outcome_all_hit": None,
        "outcome_misses": None,
    }


def minutes_shock(minutes_tonight, minutes_asof_mean, threshold=0.8):
    """Post-mortem tag for a missed NBA floor (report section 4.7)."""
    if not minutes_asof_mean or minutes_asof_mean <= 0:
        return None
    return (minutes_tonight / minutes_asof_mean) < threshold


if __name__ == "__main__":
    # Hand check: ten 0.93 legs on ten players -> p_all 0.4840, P(1 miss) 0.3643.
    demo = [
        {"ticker": "T%d" % i, "sport": "nba", "game": "G%d" % i, "team": "X",
         "player": "P%d" % i, "stat": "pts", "side": "no", "mid": 0.93, "width": 0.02}
        for i in range(10)
    ]
    print(ticket_audit(demo))

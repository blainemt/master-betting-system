"""CLA-454 prototype: RFQ multiplier-efficiency shadow audit (research only, never places or quotes).

What it does, for one candidate Kalshi combo ticket and a requested target payout multiple T:
  1. Walk-forward credit curve g(M): net payout multiple (contracts / all-in stake) as a function
     of posted multiple M = 1 / prod(asks), fitted on fills from EARLIER slate dates only.
     ln g = b0 + b1 u + b2 (u - ln20)+ + b3 (u - ln300)+ + b4 (u - ln3000)+, u = ln M,
     then a running-max envelope (g never decreases in M) and a plateau g_max.
  2. Flags
       DOMINATED_TARGET  T > 0.98 * g_max (fills cap below the request; the rung buys survival loss only)
       OVER_BUILT        M > 1.10 * g_inv(T)  (more legs than the curve says the target needs)
       ADD_LEG_FAIL      leg with q_wf < ask ** s(M) while s(M) < 0.7 (past the 300x knee)
       PROT_LT96         *PROT YES leg with ask < 0.96 (Dec 16-26 under-hit 6-9 pp; see report)
       SG_PROT_ADDED     *PROT YES leg that is not the highest-ask leg of its game on the ticket
       NC_FILLER         player-prop leg with ask >= 0.97 (log-multiple per survival loss < 1)
       NCAAB_LEG         any NCAAB leg (live exclusion; retired)
       BOOSTER_LT90      independent game-level tail leg below 0.90 ask
  3. Trim plan: drop legs in waste order (highest walk-forward waste first, then lowest ask)
     until M <= M* = g_inv(min(T, 0.98 g_max)); report P(win) and E[$ back per $1] before/after.

Inputs are plain dicts so the module has no dependency on the ledger layout:
  leg  = {"m": ticker, "s": "yes"/"no", "a": ask, "cls": class, "g": game key, "k": legs from game,
          "rg": ask rank inside game (1 = highest), "sp": sport}
  fill = {"ld": "YYYY-MM-DD", "M": posted multiple, "Fn": contracts / all-in stake}
  offsets = {(cls, stage, band): [sum(y - a), n]} built from earlier dates only.
"""
from __future__ import annotations
import math
from typing import Dict, List, Optional, Tuple

KNOTS = (math.log(20), math.log(300), math.log(3000))


def _feats(M: float) -> List[float]:
    u = math.log(M)
    return [1.0, u] + [max(0.0, u - k) for k in KNOTS]


def fit_curve(fills: List[dict], lam: float = 1e-3) -> List[float]:
    X = [_feats(f["M"]) for f in fills]
    y = [math.log(f["Fn"]) for f in fills]
    p = 5
    A = [[sum(x[i] * x[j] for x in X) + (lam if i == j else 0.0) for j in range(p)] for i in range(p)]
    b = [sum(x[i] * yy for x, yy in zip(X, y)) for i in range(p)]
    M = [A[i] + [b[i]] for i in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        if abs(pv) < 1e-12:
            continue
        M[c] = [v / pv for v in M[c]]
        for r in range(p):
            if r != c:
                fac = M[r][c]
                M[r] = [M[r][j] - fac * M[c][j] for j in range(p + 1)]
    return [M[i][p] for i in range(p)]


def g_raw(beta, M):
    return math.exp(sum(b * x for b, x in zip(beta, _feats(M))))


def g(beta, M: float) -> float:
    best, m = 0.0, 1.0
    while m < M:
        best = max(best, g_raw(beta, m))
        m *= 1.15
    return max(best, g_raw(beta, M))


def g_max(beta) -> float:
    return g(beta, 1e5)


def g_inv(beta, F: float) -> Optional[float]:
    m = 1.0
    while m < 1e6:
        if g(beta, m) >= F:
            return m
        m *= 1.03
    return None


def local_slope(beta, M: float) -> float:
    """d ln g / d ln M at M on the envelope (0 on the plateau)."""
    h = 1.05
    return max(0.0, (math.log(g(beta, M * h)) - math.log(g(beta, M / h))) / (2 * math.log(h)))


def stage(leg) -> str:
    if leg["k"] == 1:
        return "IND"
    return "SG_first" if leg["rg"] == 1 else "SG_added"


def band(a: float) -> str:
    return "<85" if a < 0.85 else "85-90" if a < 0.90 else "90-94" if a < 0.94 else "94-97" if a < 0.97 else "97+"


def q_wf(leg, offsets: Dict[Tuple[str, str, str], List[float]], shrink: float = 200.0) -> float:
    c = offsets.get((leg["cls"], stage(leg), band(leg["a"])), [0.0, 0])
    return min(0.995, max(0.30, leg["a"] + c[0] / (c[1] + shrink)))


def waste(leg, offsets) -> float:
    a = leg["a"]
    if a >= 0.995:
        return 9.0
    return math.log(a / q_wf(leg, offsets)) / math.log(1.0 / a)


def audit_ticket(legs: List[dict], target: Optional[float], beta, offsets, stake: float = 1.0) -> dict:
    M = math.prod(1.0 / l["a"] for l in legs)
    gm = g_max(beta)
    s = local_slope(beta, M)
    T = target if target else g(beta, M)
    dominated = T > 0.98 * gm
    Mstar = g_inv(beta, min(T, 0.98 * gm)) or M
    flags = {"DOMINATED_TARGET": dominated, "OVER_BUILT": M > 1.10 * Mstar}
    per_leg = []
    for l in legs:
        q = q_wf(l, offsets)
        f = []
        # Below the 300x knee s is ~0.8-1.0 and every calibrated leg "fails" by a hair, so the flag
        # is only raised past the knee (s < 0.7), where the shortfall is material.
        if s < 0.7 and q < l["a"] ** s:
            f.append("ADD_LEG_FAIL")
        if l["cls"] == "PROT_YES" and l["a"] < 0.96:
            f.append("PROT_LT96")
        if l["cls"] == "PROT_YES" and stage(l) == "SG_added":
            f.append("SG_PROT_ADDED")
        if l["a"] >= 0.97 and l["cls"] in ("YES_PROP", "NO_CEIL", "PROT_YES"):
            f.append("NC_FILLER")
        if l.get("sp") == "cbb":
            f.append("NCAAB_LEG")
        if l["cls"] == "TAIL" and stage(l) == "IND" and l["a"] < 0.90:
            f.append("BOOSTER_LT90")
        per_leg.append({"m": l["m"], "s": l["s"], "a": l["a"], "q_wf": round(q, 4), "waste": round(waste(l, offsets), 3), "flags": f})
    keep = list(legs)
    Mk = M
    trimmed = []
    for l in sorted(legs, key=lambda l: (-waste(l, offsets), l["a"])):
        if Mk <= Mstar * 1.0001 or len(keep) <= 1:
            break
        keep.remove(l)
        trimmed.append(l["m"] + ":" + l["s"])
        Mk /= 1.0 / l["a"]
    pw0 = math.prod(q_wf(l, offsets) for l in legs)
    pw1 = math.prod(q_wf(l, offsets) for l in keep)
    F0, F1 = g(beta, M), g(beta, Mk)
    return {
        "n_legs": len(legs), "posted": round(M, 2), "pred_fill": round(F0, 2), "pred_credit": round(F0 / M, 4),
        "local_slope": round(s, 3), "plateau": round(gm, 1), "target": T, "M_star": round(Mstar, 2),
        "flags": flags, "legs": per_leg, "trim": trimmed, "n_keep": len(keep), "posted_after": round(Mk, 2),
        "pred_fill_after": round(F1, 2), "p_win_before": pw0, "p_win_after": pw1,
        "e_back_per_1_before": round(F0 * pw0, 4), "e_back_per_1_after": round(F1 * pw1, 4),
        "stake": stake,
    }


def breakeven_q(a: float, s: float) -> float:
    """True hit probability a leg needs so that adding it does not lower E[$ back]."""
    return a ** s

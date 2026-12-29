"""CLA-744 shadow add-ons to the CLA-705 v3 source-status gate (research prototype; not wired to production).

Three pieces, all decision-time only, none of them moves a leg probability:
  1. exact_cell(): Poisson-binomial tail test for post-mortem cells (replaces game-clustered SE, which
     collapses toward zero when a cell has no misses).
  2. rung_feasibility(): max multiple buildable from PASS legs under the family caps
     (one leg per player, one line and one total per game); a rung above it returns NO_TICKET_AT_RUNG
     instead of REBUILD-and-refill with blocked legs.
  3. receipt_checks(): logging completeness that Q2 (book read <= 60 s) and D10 (game-level start) need.

Run:  python3 -I cla744_audit_addons.py --selftest
"""
import math, sys, json

SCHEMA_TICKET = "cla744.ticket_audit.v1"
SCHEMA_CELL = "cla744.postmortem_cell.v1"


def pb_pmf_misses(ps):
    f = [1.0]
    for p in ps:
        g = [0.0] * (len(f) + 1)
        for k, v in enumerate(f):
            g[k] += v * p
            g[k + 1] += v * (1 - p)
        f = g
    return f


def exact_cell(legs, label):
    """legs: iterable of dicts with 'a' (price used as p) and 'y' (1 hit, 0 miss); voids removed by caller.
    Callers must de-duplicate to unique (market ticker, side) first (copy inflation, CLA-715)."""
    L = [l for l in legs if l.get("y") is not None and l.get("a") is not None]
    ps = [l["a"] for l in L]
    miss = sum(1 for l in L if l["y"] == 0)
    f = pb_pmf_misses(ps)
    return {"schema": SCHEMA_CELL, "cell": label, "n": len(L), "misses": miss,
            "exp_misses": round(sum(1 - p for p in ps), 3),
            "p_le": round(sum(f[: miss + 1]), 5),   # small => legs beat their price
            "p_ge": round(sum(f[miss:]), 5)}        # small => legs fell short of their price


def family(leg):
    lc = leg["lc"]
    if lc in ("prot_yes", "yes_unprot", "no_ceil"):
        return ("P", leg.get("player_key") or leg["tk"].split("-")[2])
    if lc == "line":
        return ("L", leg["gk"])
    if lc in ("game_tot", "team_tot"):
        return ("T", leg["gk"])
    return ("O", leg["gk"])


def rung_feasibility(pass_legs, rungs=(50, 100, 250, 500, 1000), floor=0.85):
    """pass_legs: v3 rows with decision PASS, fields lc, tk, gk, a. Returns the max multiple and per-rung status."""
    best = {}
    for l in pass_legs:
        if l.get("a") is None or l["a"] < floor or l["a"] >= 0.995:
            continue
        f = family(l)
        if f not in best or l["a"] < best[f]["a"]:
            best[f] = l
    mx = math.exp(sum(math.log(1 / l["a"]) for l in best.values())) if best else 1.0
    return {"pass_max_mult": round(mx, 2), "families": len(best),
            "rungs": {str(M): ("FEASIBLE" if mx >= M else "NO_TICKET_AT_RUNG") for M in rungs}}


def receipt_checks(ticket):
    """ticket: placement record dict with ts_pt, protected_picks, legs[...]. Returns logging completeness."""
    legs = ticket.get("legs") or []
    n = len(legs)
    q = sum(1 for l in legs if l.get("quote_ts"))
    s = sum(1 for l in legs if l.get("sharp_commence_utc") or l.get("start_utc") or l.get("tip"))
    a = sum(1 for l in legs if (l.get("side_ask") if l.get("side_ask") is not None else l.get("ask")) is not None)
    out = {"n_legs": n, "quote_ts_coverage": round(q / n, 3) if n else None,
           "start_coverage": round(s / n, 3) if n else None, "ask_coverage": round(a / n, 3) if n else None}
    out["q2_auditable"] = bool(n) and q == n
    out["g1_auditable"] = bool(n) and s == n
    out["g2_is_logging_gap"] = bool(n) and a < n
    return out


def _selftest():
    ok = 0
    # exact: 78 of 78 at 0.973 -> P(0 misses) = 0.973^78
    c = exact_cell([{"a": 0.973, "y": 1}] * 78, "prot96")
    assert abs(c["p_le"] - 0.973 ** 78) < 1e-4, c
    ok += 1
    c = exact_cell([{"a": 0.9, "y": 1}] * 9 + [{"a": 0.9, "y": 0}], "one_miss")
    assert c["misses"] == 1 and abs(c["exp_misses"] - 1.0) < 1e-9 and abs(c["p_le"] + c["p_ge"] - 1 - (10 * 0.9 ** 9 * 0.1)) < 1e-4  # outputs rounded to 5 dp
    ok += 1
    legs = [{"lc": "prot_yes", "tk": "KXNBAPTSPROT-26DEC21DENLAC-DENJMURRAY27-15", "gk": "G1", "a": 0.97},
            {"lc": "prot_yes", "tk": "KXNBAREBPROT-26DEC21DENLAC-DENJMURRAY27-4", "gk": "G1", "a": 0.96},  # same player
            {"lc": "line", "tk": "KXNBASPREAD-26DEC21DENLAC-DEN3", "gk": "G1", "a": 0.90},
            {"lc": "line", "tk": "KXNBASPREAD-26DEC21DENLAC-DEN1", "gk": "G1", "a": 0.88},  # same game line
            {"lc": "game_tot", "tk": "KXNBATOTAL-26DEC21DENLAC-200", "gk": "G1", "a": 0.86}]
    r = rung_feasibility(legs)
    exp = 1 / 0.96 * 1 / 0.88 * 1 / 0.86
    assert abs(r["pass_max_mult"] - round(exp, 2)) < 1e-9 and r["families"] == 3 and r["rungs"]["50"] == "NO_TICKET_AT_RUNG", r
    ok += 1
    t = {"legs": [{"quote_ts": "x", "tip": "y", "side_ask": 0.9}, {"tip": "y", "ask": None}]}
    rc = receipt_checks(t)
    assert rc["q2_auditable"] is False and rc["g1_auditable"] is True and rc["g2_is_logging_gap"] is True, rc
    ok += 1
    print(json.dumps({"selftest": "pass", "tests": ok}))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()

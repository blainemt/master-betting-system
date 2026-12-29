#!/usr/bin/env python3
"""CLA-580 count-coupling pair lint (SHADOW ONLY; never wired into the placer).

Replaces CLA-548's fixed phi table with a count-model joint for same-game
tail-total NO x margin NO pairs:
  NHL : independent Poisson goals (home/away lambdas)
  MLB : independent negative binomial runs (r = 3)
  NBA/NCAAB/NFL/NCAAF : no credit (lift ~1.0 in basketball; football
        realized <= independence because of game-script compression; we never
        credit negative coupling except structural brackets).
Realized excess = KAPPA x (model excess), KAPPA fit on CLA-543 research tables
(pooled halves; train/test values in the report).

UNEXECUTED in the CLA-580 runner (python3 needed approval). Golden values for
--selftest were computed by hand / jq and are listed in the report section 6.
Stdlib only. Reads a JSON ticket file; writes JSONL shadow rows to stdout.
"""
import argparse
import itertools
import json
import math
import sys

SCHEMA = "cla580.count_coupling.v1"
KAPPA = {("NHL", "MARGIN_NO"): 0.56, ("MLB", "MARGIN_NO_FAV"): 0.67,
         ("MLB", "MARGIN_NO_DOG"): 1.00}
NB_R_MLB = 3.0
LEAGUE_LAMBDA = {"NHL": (3.2, 2.9), "MLB": (8.6 * 0.54, 8.6 * 0.46)}  # fallback
GRID = {"NHL": 30, "MLB": 40}


def pmf_poisson(lam, n):
    out = [math.exp(-lam)]
    for i in range(1, n):
        out.append(out[-1] * lam / i)
    return out


def pmf_nb(mu, r, n):
    out = [(r / (r + mu)) ** r]
    for i in range(1, n):
        out.append(out[-1] * (i - 1 + r) / i * mu / (r + mu))
    return out


def team_pmfs(sport, lam_a, lam_b):
    n = GRID[sport]
    if sport == "NHL":
        return pmf_poisson(lam_a, n), pmf_poisson(lam_b, n)
    return pmf_nb(lam_a, NB_R_MLB, n), pmf_nb(lam_b, NB_R_MLB, n)


def count_lift(sport, lam_side, lam_other, tmin, k):
    """P(T>=tmin and side wins by k+) / (P(T>=tmin) P(side wins by k+))."""
    pa, pb = team_pmfs(sport, lam_side, lam_other)
    pt = pm = joint = 0.0
    for a, wa in enumerate(pa):
        for b, wb in enumerate(pb):
            w = wa * wb
            t_hit = (a + b) >= tmin
            m_hit = (a - b) >= k
            pt += w * t_hit
            pm += w * m_hit
            joint += w * (t_hit and m_hit)
    if pt <= 0 or pm <= 0:
        return 1.0
    return joint / (pt * pm)


def kappa_for(sport, margin_role):
    if sport == "NHL":
        return KAPPA[("NHL", "MARGIN_NO")]
    if sport == "MLB":
        key = "MARGIN_NO_FAV" if margin_role == "fav" else "MARGIN_NO_DOG"
        return KAPPA[("MLB", key)]
    return 0.0


def pair_class(a, b):
    kinds = {a["kind"], b["kind"]}
    if kinds == {"TOTAL_NO_OVER", "MARGIN_NO"}:
        return "TAILxMARGIN"
    if kinds == {"TOTAL_NO_OVER", "TOTAL_YES_OVER"}:
        no = a if a["kind"] == "TOTAL_NO_OVER" else b
        yes = b if no is a else a
        return "BRACKET" if yes["tmin"] <= no["tmin"] else "OTHER"
    if a["kind"] == b["kind"] == "MARGIN_NO" and a.get("team") != b.get("team"):
        return "BRACKET"
    if a.get("player") and a.get("player") == b.get("player"):
        return "LADDER" if a.get("stat") == b.get("stat") else "SAME_PLAYER"
    if a.get("player") and b.get("player"):
        return "DIFF_PLAYER"
    return "OTHER"


def pair_dm(sport, a, b, cls, lambdas):
    """Return (dm_indep, dm_adj, lift_model, kappa). p = MID, q = 1 - p."""
    qa, qb = 1 - a["p"], 1 - b["p"]
    ind = qa * qb
    if cls == "BRACKET":
        return ind, 0.0, 0.0, 1.0
    if cls == "SAME_PLAYER":  # CLA-548 T1 phi carried over (NBA same player)
        return ind, min(ind + 0.109 * math.sqrt(qa * a["p"] * qb * b["p"]), qa, qb), None, None
    if cls == "LADDER":
        return ind, min(ind + 0.19 * math.sqrt(qa * a["p"] * qb * b["p"]), qa, qb), None, None
    if cls != "TAILxMARGIN" or sport not in ("NHL", "MLB"):
        return ind, ind, 1.0, 0.0
    tail = a if a["kind"] == "TOTAL_NO_OVER" else b
    marg = b if tail is a else a
    lam_h, lam_a = lambdas
    side_is_home = marg["team"] == marg.get("home")
    lam_side, lam_other = (lam_h, lam_a) if side_is_home else (lam_a, lam_h)
    role = "fav" if lam_side >= lam_other else "dog"
    lift = count_lift(sport, lam_side, lam_other, tail["tmin"], marg["k"])
    kap = kappa_for(sport, role)
    model = min(ind * lift, qa, qb)
    adj = max(ind, ind + kap * (model - ind))  # never credit negative coupling
    return ind, min(adj, qa, qb), lift, kap


def miss_dist(qs):
    """Poisson-binomial P(0 misses), P(1 miss)."""
    p0 = 1.0
    p1 = 0.0
    for q in qs:
        p1 = p1 * (1 - q) + p0 * q
        p0 = p0 * (1 - q)
    return p0, p1


def ticket_rows(ticket, lambdas_by_game):
    legs = ticket["legs"]
    qs = [1 - l["p"] for l in legs]
    p0, p1 = miss_dist(qs)
    rows, d_le1, d_all = [], 0.0, 0.0
    for i, j in itertools.combinations(range(len(legs)), 2):
        a, b = legs[i], legs[j]
        if a["game"] != b["game"]:
            continue
        sport = a["sport"]
        cls = pair_class(a, b)
        lam = lambdas_by_game.get(a["game"], LEAGUE_LAMBDA.get(sport, (0, 0)))
        ind, adj, lift, kap = pair_dm(sport, a, b, cls, lam)
        excess = adj - ind
        rest = [q for n, q in enumerate(qs) if n not in (i, j)]
        r0, r1 = miss_dist(rest)
        # exact for one adjusted pair; first-order when several pairs adjust
        d_le1 += excess * (r1 - r0)
        d_all += excess * r0
        flag = None
        if cls == "TAILxMARGIN" and sport in ("NHL", "MLB"):
            flag = "W580_CC"
        elif cls == "BRACKET":
            flag = "L548_BR"
        elif cls in ("SAME_PLAYER", "LADDER"):
            flag = "W548_SP"
        rows.append({"schema": SCHEMA, "row": "pair", "ticket_id": ticket["id"],
                     "game": a["game"], "sport": sport, "leg_a": a["ticker"],
                     "leg_b": b["ticker"], "pair_class": cls, "p_a": a["p"], "p_b": b["p"],
                     "lift_model": lift, "kappa": kap, "dbl_miss_indep": round(ind, 6),
                     "dbl_miss_adj": round(adj, 6), "dbl_miss_excess": round(excess, 6),
                     "flag": flag})
    games = {l["game"] for l in legs}
    rows.append({"schema": SCHEMA, "row": "ticket", "ticket_id": ticket["id"],
                 "n_legs": len(legs), "n_games": len(games),
                 "same_game_extra_legs": len(legs) - len(games),
                 "p_le1_indep": round(p0 + p1, 6), "p_le1_adj": round(p0 + p1 + d_le1, 6),
                 "p_all_indep": round(p0, 6), "p_all_adj": round(p0 + d_all, 6),
                 "delta_le1_pp": round(100 * d_le1, 4),
                 "expected_fill_markup_ln": round(0.0202 * (len(legs) - len(games)), 4),
                 "flags": sorted({r["flag"] for r in rows if r.get("flag")}),
                 "advice": ("swap the MARGIN_NO leg for an equal-or-higher-mid leg from a new game "
                            "(switch game, never tighten a rung)") if d_le1 < -0.001 else None,
                 "live_effect": "none (shadow only)"})
    return rows


def _leg(t, game, sport, kind, p, **kw):
    d = {"ticker": t, "game": game, "sport": sport, "kind": kind, "p": p}
    d.update(kw)
    return d


def selftest():
    # golden 1: Poisson lift NHL lam 3.2/2.9, T>=10, home by 4+ = 2.12 (jq)
    assert abs(count_lift("NHL", 3.2, 2.9, 10, 4) - 2.12) < 0.01
    assert abs(count_lift("NHL", 2.9, 3.2, 10, 4) - 2.04) < 0.01
    # golden 2: NB MLB r=3, 8.6 split .54/.46, T>=15, fav by 7+ = 3.22 (jq lookup)
    assert abs(count_lift("MLB", 8.6 * 0.54, 8.6 * 0.46, 15, 7) - 3.22) < 0.02
    # golden 3: six independent 0.92 legs, P(<=1 miss) = 0.92271
    t = {"id": "T0", "legs": [_leg("L%d" % i, "G%d" % i, "NBA", "PLAYER", 0.92) for i in range(6)]}
    tk = ticket_rows(t, {})[-1]
    assert abs(tk["p_le1_indep"] - 0.92271) < 1e-5
    # golden 4: NHL TA9 0.925 + HN4 0.905 same game + four 0.92 legs:
    #   indep 0.91988; full Poisson (kappa 1) 0.91615; kappa 0.56 ~0.9178
    legs = [_leg("TOT", "G", "NHL", "TOTAL_NO_OVER", 0.925, tmin=10),
            _leg("SPR", "G", "NHL", "MARGIN_NO", 0.905, k=4, team="H", home="H")]
    legs += [_leg("X%d" % i, "X%d" % i, "NBA", "PLAYER", 0.92) for i in range(4)]
    tk = ticket_rows({"id": "T1", "legs": legs}, {"G": (3.2, 2.9)})[-1]
    assert abs(tk["p_le1_indep"] - 0.91988) < 1e-4
    assert 0.9170 < tk["p_le1_adj"] < 0.9185, tk
    # golden 5: bracket pair (both 0.92) + four 0.92 legs = 0.92570
    legs = [_leg("NOHI", "G", "NHL", "TOTAL_NO_OVER", 0.92, tmin=10),
            _leg("YESLO", "G", "NHL", "TOTAL_YES_OVER", 0.92, tmin=3)]
    legs += [_leg("X%d" % i, "X%d" % i, "NBA", "PLAYER", 0.92) for i in range(4)]
    tk = ticket_rows({"id": "T2", "legs": legs}, {})[-1]
    assert abs(tk["p_le1_adj"] - 0.92570) < 1e-4
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickets", help="JSON list of {id, legs:[...]} (dry-run candidates)")
    ap.add_argument("--lambdas", help="JSON {game: [lam_home, lam_away]} from market mids")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    tickets = json.load(open(a.tickets))
    lam = json.load(open(a.lambdas)) if a.lambdas else {}
    for t in tickets:
        for r in ticket_rows(t, {g: tuple(v) for g, v in lam.items()}):
            sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()

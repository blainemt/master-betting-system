#!/usr/bin/env python3
"""CLA-543 prototype: cross-sport booster-count budget with same-game coupling (shadow only).

Stdlib only. Holds no state, opens no connection, places nothing.

Functions
  coupling(sport, cls_a, cls_b)          -> rho for two team-level boosters on one game
  pair_block(p_a, p_b, rho)              -> [P(0 misses), P(1), P(2)] for a coupled pair
  ticket_budget(legs)                    -> cla543_xsport_ticket_budget_v1 row
  slate_capacity(sport, n_games, ...)    -> cla543_xsport_capacity_v1 row
CLI
  --selftest   unit tests (block algebra vs brute force, budget invariants)
  --wf-check   walk-forward check on legs_<sport>.jsonl written by cla543_cross_sport_counts.py
"""
import itertools, json, math, os, random, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")

# Same-game residual correlation between a total-family and a margin-family booster.
# Classes: TOTAL_NO (NO Over tail), TOTAL_YES (YES Over floor), FAV_MARGIN_NO (NO favourite / either
# team wins by a large margin), DOG_MARGIN_NO (NO underdog wins by k+). Values: CLA-543 section 5,
# rung nearest 0.92, full history on disk. 0.0 where the evidence is null or too thin.
COUPLING = {
    "MLB":   {("TOTAL_NO", "FAV_MARGIN_NO"): 0.158, ("TOTAL_NO", "DOG_MARGIN_NO"): 0.107,
              ("TOTAL_YES", "FAV_MARGIN_NO"): -0.082},
    "NHL":   {("TOTAL_NO", "FAV_MARGIN_NO"): 0.08, ("TOTAL_NO", "DOG_MARGIN_NO"): 0.08,
              ("TOTAL_YES", "FAV_MARGIN_NO"): -0.055, ("TOTAL_YES", "DOG_MARGIN_NO"): -0.055},
    "NFL":   {("TOTAL_NO", "FAV_MARGIN_NO"): 0.026, ("TOTAL_NO", "DOG_MARGIN_NO"): -0.02,
              ("TOTAL_YES", "FAV_MARGIN_NO"): -0.063, ("TOTAL_YES", "DOG_MARGIN_NO"): -0.021},
    "NBA":   {},   # 223-237 pairs, all |rho| within 1.4 SE of 0
    "NCAAB": {},   # 1,933 pairs, all |rho| <= 0.012
    "NCAAF": {},   # 231 pairs, too thin; treat as unknown (advisory only)
}
# Advisory: same-game team-level pairs whose joint miss ran >= 1.8x independent.
COUPLED_ADVISORY = {("MLB", "TOTAL_NO", "FAV_MARGIN_NO"), ("MLB", "TOTAL_NO", "DOG_MARGIN_NO"),
                    ("NHL", "TOTAL_NO", "FAV_MARGIN_NO"), ("NHL", "TOTAL_NO", "DOG_MARGIN_NO")}


def coupling(sport, a, b):
    t = COUPLING.get(sport, {})
    return t.get((a, b), t.get((b, a), 0.0))


def pair_block(pa, pb, rho):
    """Joint miss distribution of two Bernoulli hits with correlation rho (clamped to the feasible range)."""
    qa, qb = 1 - pa, 1 - pb
    c = rho * math.sqrt(pa * qa * pb * qb)
    both = qa * qb + c
    both = min(max(both, max(0.0, qa + qb - 1)), min(qa, qb))
    one = qa + qb - 2 * both
    zero = 1 - one - both
    return [zero, one, both]


def convolve(dists):
    out = [1.0]
    for d in dists:
        nd = [0.0] * (len(out) + len(d) - 1)
        for i, x in enumerate(out):
            for j, y in enumerate(d):
                nd[i + j] += x * y
        out = nd
    return out


def ticket_budget(legs):
    """legs: dicts with sport, game, cls, p (Kalshi mid), [stake_usd on first leg optional].
    Same-game team-level pairs listed in COUPLING are evaluated as one exact block; at most one
    block per game (extra legs on the game stay independent and are flagged)."""
    flags, blocks, singles = [], [], []
    by_game = defaultdict(list)
    for lg in legs:
        if lg["sport"] not in CORE:
            flags.append("non_core_sport")
        by_game[(lg["sport"], lg["game"])].append(lg)
    for (sport, game), ls in by_game.items():
        tot = [x for x in ls if x["cls"] in ("TOTAL_NO", "TOTAL_YES")]
        mar = [x for x in ls if x["cls"] in ("FAV_MARGIN_NO", "DOG_MARGIN_NO")]
        used = set()
        if tot and mar:
            a, b = tot[0], mar[0]
            rho = coupling(sport, a["cls"], b["cls"])
            blocks.append(dict(sport=sport, game=game, a=a["cls"], b=b["cls"], rho=rho,
                               dist=pair_block(a["p"], b["p"], rho)))
            used = {id(a), id(b)}
            if (sport, a["cls"], b["cls"]) in COUPLED_ADVISORY:
                flags.append("coupled_same_game_pair:%s:%s" % (sport, game))
        for x in ls:
            if id(x) not in used:
                singles.append(x)
        if len(ls) - len(used) > 0 and used:
            flags.append("extra_same_game_legs:%s:%s" % (sport, game))
    dist_c = convolve([b["dist"] for b in blocks] + [[x["p"], 1 - x["p"]] for x in singles])
    dist_i = convolve([[x["p"], 1 - x["p"]] for x in legs])
    exp_miss = sum(1 - x["p"] for x in legs)
    var_i = sum(x["p"] * (1 - x["p"]) for x in legs)
    var_c = sum(i * i * v for i, v in enumerate(dist_c)) - exp_miss ** 2
    return {
        "schema": "cla543_xsport_ticket_budget_v1",
        "n_legs": len(legs), "n_games": len(by_game), "n_sports": len({x["sport"] for x in legs}),
        "exp_miss": round(exp_miss, 4),
        "p_clean_indep": round(dist_i[0], 5), "p_le1_indep": round(dist_i[0] + dist_i[1], 5),
        "p_clean_coupled": round(dist_c[0], 5), "p_le1_coupled": round(dist_c[0] + dist_c[1], 5),
        "var_ratio": round(var_c / var_i, 4) if var_i else None,
        "coupled_blocks": [{k: v for k, v in b.items() if k != "dist"} for b in blocks],
        "flags": sorted(set(flags)),
        "stake_usd": legs[0].get("stake_usd") if legs else None,
    }


def slate_capacity(sport, n_games, legs_per_ticket, tickets, cap_per_unit=2, coupled_game_cap=True):
    """Independent team-level booster slots on a slate.
    units = games x 2 (total family, margin family); in coupled sports with coupled_game_cap the
    advisory capacity is one team-level booster per game."""
    fam = 1 if (coupled_game_cap and sport in ("MLB", "NHL")) else 2
    units = n_games * fam
    slots = units * cap_per_unit
    need = legs_per_ticket * tickets
    return {"schema": "cla543_xsport_capacity_v1", "sport": sport, "games": n_games,
            "families_per_game": fam, "units": units, "slots_cap": slots, "slots_needed": need,
            "fits": need <= slots, "max_tickets_at_cap": slots // legs_per_ticket if legs_per_ticket else None,
            "max_legs_per_ticket_one_per_unit": units}


# ---------------------------------------------------------------- self tests
def _brute(pa, pb, rho):
    d = pair_block(pa, pb, rho)
    qa, qb = 1 - pa, 1 - pb
    # identities: marginals preserved
    assert abs((d[1] + 2 * d[2]) - (qa + qb)) < 1e-12
    assert abs(sum(d) - 1) < 1e-12
    return d


def selftest():
    # 1. rho = 0 equals independence
    d = _brute(0.9, 0.93, 0.0)
    assert abs(d[2] - 0.1 * 0.07) < 1e-12
    # 2. positive rho raises both-miss and clean together
    d2 = _brute(0.9, 0.93, 0.16)
    assert d2[2] > d[2] and d2[0] > d[0]
    # 3. feasibility clamp: strong negative rho cannot push both-miss below 0
    d3 = _brute(0.9, 0.93, -0.9)
    assert d3[2] >= 0
    # 4. convolve against brute-force enumeration of independent legs
    ps = [0.9, 0.95, 0.92, 0.97]
    dist = convolve([[p, 1 - p] for p in ps])
    for m in range(5):
        bf = sum(math.prod((1 - p) if miss else p for p, miss in zip(ps, pat))
                 for pat in itertools.product([0, 1], repeat=4) if sum(pat) == m)
        assert abs(bf - dist[m]) < 1e-12
    # 5. budget: an MLB total NO + favourite margin NO on one game is one block and flagged
    t = ticket_budget([dict(sport="MLB", game="g1", cls="TOTAL_NO", p=0.90, stake_usd=5.0),
                       dict(sport="MLB", game="g1", cls="FAV_MARGIN_NO", p=0.92),
                       dict(sport="NBA", game="g2", cls="TOTAL_NO", p=0.93)])
    assert len(t["coupled_blocks"]) == 1 and t["coupled_blocks"][0]["rho"] == 0.158
    assert any(f.startswith("coupled_same_game_pair:MLB") for f in t["flags"])
    assert t["p_le1_coupled"] < t["p_le1_indep"] and t["p_clean_coupled"] > t["p_clean_indep"]
    # 6. NCAAB pair is independent: coupled equals independent
    t2 = ticket_budget([dict(sport="NCAAB", game="g", cls="TOTAL_NO", p=0.9),
                        dict(sport="NCAAB", game="g", cls="FAV_MARGIN_NO", p=0.9)])
    assert abs(t2["p_le1_coupled"] - t2["p_le1_indep"]) < 1e-12
    # 7. non-core sport flagged
    assert "non_core_sport" in ticket_budget([dict(sport="EPL", game="x", cls="TOTAL_NO", p=0.9)])["flags"]
    # 8. capacity
    c = slate_capacity("NHL", 7, 6, 3)
    assert c["units"] == 7 and c["slots_cap"] == 14 and c["fits"] is False
    c = slate_capacity("NCAAB", 30, 6, 3)
    assert c["units"] == 60 and c["fits"] is True
    print("selftest: 8 groups passed")


# ---------------------------------------------------------------- walk-forward check
CLS = {"TN": "TOTAL_NO", "TA": "TOTAL_NO", "TY": "TOTAL_YES", "YA": "TOTAL_YES",
       "FN": "FAV_MARGIN_NO", "FA": "FAV_MARGIN_NO", "HN": "FAV_MARGIN_NO", "AN": "DOG_MARGIN_NO",
       "DN": "DOG_MARGIN_NO"}


def _load(sport):
    rows = [json.loads(l) for l in open(os.path.join(HERE, "legs_%s.jsonl" % sport.lower()))]
    # one rung per game x class: walk-forward p nearest 0.92 within 0.88-0.97
    best = {}
    for r in rows:
        if 0.88 <= r["p"] <= 0.97:
            k = (r["g"], r["c"])
            if k not in best or abs(r["p"] - 0.92) < abs(best[k]["p"] - 0.92):
                best[k] = r
    return list(best.values())


def _fit_rho(units, pairs):
    by = defaultdict(dict)
    for r in units:
        by[r["g"]][r["c"]] = r
    out = {}
    for a, b in pairs:
        z = []
        for g, cs in by.items():
            if a in cs and b in cs:
                x, y = cs[a], cs[b]
                z.append(((x["y"] - x["p"]) / math.sqrt(x["p"] * (1 - x["p"]))) *
                         ((y["y"] - y["p"]) / math.sqrt(y["p"] * (1 - y["p"]))))
        out[(CLS[a], CLS[b])] = sum(z) / len(z) if z else 0.0
    return out


def wf_check(sport, train_seasons, pairs, n_games=3, n_per_slate=60, seed=543):
    """Tickets forced to hold n_games coupled same-game pairs (2 x n_games legs) per slate in the
    test seasons; rho fitted on train seasons only. Compares Brier of P(<=1 miss) and P(clean)."""
    units = _load(sport)
    train = [r for r in units if r["s"] in train_seasons]
    test = [r for r in units if r["s"] not in train_seasons]
    rho = _fit_rho(train, pairs)
    saved = COUPLING.get(sport)
    COUPLING[sport] = rho
    by = defaultdict(lambda: defaultdict(dict))
    for r in test:
        by[r["d"]][r["g"]][r["c"]] = r
    rng = random.Random(seed)
    res = []
    for d in sorted(by):
        cand = [(g, a, b) for g, cs in by[d].items() for a, b in pairs if a in cs and b in cs]
        games = sorted({g for g, _a, _b in cand})
        if len(games) < n_games:
            continue
        for _ in range(n_per_slate):
            gs = rng.sample(games, n_games)
            legs, miss = [], 0
            for g in gs:
                a, b = rng.choice([(a, b) for gg, a, b in cand if gg == g])
                for c in (a, b):
                    r = by[d][g][c]
                    legs.append(dict(sport=sport, game=g, cls=CLS[c], p=r["p"]))
                    miss += 1 - r["y"]
            t = ticket_budget(legs)
            res.append(dict(d=d, le1=int(miss <= 1), clean=int(miss == 0), fi=t["p_le1_indep"], fc=t["p_le1_coupled"],
                            ci=t["p_clean_indep"], cc=t["p_clean_coupled"]))
    COUPLING[sport] = saved
    n = len(res)
    def m(f):
        return sum(f(x) for x in res) / n
    # paired Brier difference, SE clustered by slate
    diffs = defaultdict(list)
    for x in res:
        diffs[x["d"]].append((x["le1"] - x["fc"]) ** 2 - (x["le1"] - x["fi"]) ** 2)
    G = len(diffs); mean = sum(sum(v) for v in diffs.values()) / n
    se = math.sqrt(sum((sum(v) - mean * len(v)) ** 2 for v in diffs.values()) * G / (G - 1)) / n
    return dict(sport=sport, train=list(train_seasons), rho_fit={"%s~%s" % k: round(v, 3) for k, v in rho.items()},
                tickets=n, slates=G, legs_per_ticket=2 * n_games,
                le1=round(m(lambda x: x["le1"]), 4), f_le1_indep=round(m(lambda x: x["fi"]), 4),
                f_le1_coupled=round(m(lambda x: x["fc"]), 4),
                clean=round(m(lambda x: x["clean"]), 4), f_clean_indep=round(m(lambda x: x["ci"]), 4),
                f_clean_coupled=round(m(lambda x: x["cc"]), 4),
                brier_le1_indep=round(m(lambda x: (x["le1"] - x["fi"]) ** 2), 5),
                brier_le1_coupled=round(m(lambda x: (x["le1"] - x["fc"]) ** 2), 5),
                brier_diff=round(mean, 6), brier_diff_se=round(se, 6))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    if "--wf-check" in sys.argv:
        out = [
            wf_check("MLB", (2023,), [("TN", "FA"), ("TN", "DN"), ("TY", "FA")]),
            wf_check("NHL", (2023, 2024), [("TA", "HN"), ("TA", "AN"), ("YA", "HN")]),
            wf_check("NFL", tuple(range(1999, 2016)), [("TN", "FN"), ("TN", "DN"), ("TY", "FN"), ("TY", "DN")]),
        ]
        with open(os.path.join(HERE, "results_wf_coupling.json"), "w") as f:
            json.dump(out, f, indent=1)
        print(json.dumps(out, indent=1))

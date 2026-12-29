"""CLA-736 P6-P8 follow-ups (reuses p1_postmortem objects by import; Dec 27+ sealed).

P6  ticket shortfall: P(sim won <= observed), the tickets that carry the expectation,
    and a slate-level shared-shock test (date dispersion of leg residuals; between-game
    residual correlation within a date).
P7  joint 85c+ pair cells with the within-subset covariance (joint - product of the
    subset's own marginal hit rates), by sport.
P8  filter overlap: NBA prop YES without *PROT; PROT YES < 96c by sport and market.
"""
import collections
import io
import json
import math
import os
import random
import sys
import contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
with contextlib.redirect_stdout(io.StringIO()):
    import p1_postmortem as P  # runs P1-P5 silently and exposes legs, pairs, tickets, U

rng = random.Random(7360)
OUT = {}

# ---------- P6 ----------
keys = list(P.U.keys())
won_sims = []
for _ in range(4000):
    draw = {k: (1 if rng.random() < P.U[k]["p_cell"] else 0) for k in keys}
    won_sims.append(sum(1 for t in P.tickets if all(draw[k] for k in t["legs"])))
obs = sum(t["won"] for t in P.tickets)
OUT["P6_p_sim_won_le_obs"] = round(sum(1 for w in won_sims if w <= obs) / len(won_sims), 4)
OUT["P6_obs_won"] = obs
top = sorted(P.tickets, key=lambda t: -t["prod_cell"])[:15]
OUT["P6_top15_expected_tickets"] = [{"date": t["date"], "n_legs": t["n"], "prod_ask": round(t["prod_ask"], 3),
                                      "prod_cell": round(t["prod_cell"], 3), "won": t["won"], "n_miss": t["n_miss"],
                                      "max_game_share": round(t["max_game_share"], 2)} for t in top]
OUT["P6_expected_share_top15"] = round(sum(t["prod_cell"] for t in top) / sum(t["prod_cell"] for t in P.tickets), 3)
# by date: tickets, expected, won
bd = collections.defaultdict(lambda: [0, 0.0, 0])
for t in P.tickets:
    bd[t["date"]][0] += 1
    bd[t["date"]][1] += t["prod_cell"]
    bd[t["date"]][2] += t["won"]
OUT["P6_by_date"] = {d: {"tickets": v[0], "exp_cell": round(v[1], 2), "won": v[2]} for d, v in sorted(bd.items())}

# slate-level shock: per date, mean residual e; compare variance of date means with the
# variance expected if legs were independent (sum of p(1-p) / n^2)
bydate = collections.defaultdict(list)
for r in P.legs:
    bydate[r["tdate"]].append(r)
dm = []
for d, L in bydate.items():
    n = len(L)
    m = sum(r["e"] for r in L) / n
    v0 = sum(r["p_cell"] * (1 - r["p_cell"]) for r in L) / n ** 2
    dm.append((d, n, m, v0))
chi = sum(m * m / v0 for _, _, m, v0 in dm)
OUT["P6_date_dispersion"] = {"n_dates": len(dm), "chi2": round(chi, 2), "df": len(dm),
                             "ratio": round(chi / len(dm), 3),
                             "dates": [{"d": d, "n_legs": n, "mean_resid_pp": round(100 * m, 2),
                                        "z": round(m / math.sqrt(v0), 2)} for d, n, m, v0 in sorted(dm)]}
# between-game, same-date residual correlation (pairs of legs in different games on the same date)
num = den_a = 0.0
cnt = 0
samp = []
for d, L in bydate.items():
    for _ in range(min(20000, len(L) * 10)):
        a, b = rng.choice(L), rng.choice(L)
        if a["gk"] == b["gk"]:
            continue
        samp.append((d, a["e"], b["e"]))
r_bg = P.pearson([s[1] for s in samp], [s[2] for s in samp])
dates = list(bydate)
boots = []
bys = collections.defaultdict(list)
for s in samp:
    bys[s[0]].append(s)
for _ in range(300):
    S = []
    for _k in range(len(dates)):
        S.extend(bys[dates[rng.randrange(len(dates))]])
    boots.append(P.pearson([s[1] for s in S], [s[2] for s in S]))
mb = sum(boots) / len(boots)
OUT["P6_between_game_same_date_r"] = {"n_pairs_sampled": len(samp), "r": round(r_bg, 4),
                                      "se_date_boot": round(math.sqrt(sum((x - mb) ** 2 for x in boots) / 299), 4)}

# ---------- P7 ----------
J = {}
for rel in ["teammate", "opponent"]:
    for combo in ["yes_yes", "no_no", "mixed"]:
        for sp in ["all", "nba", "nhl"]:
            S = [p for p in P.pairs if p["rel"] == rel and p["aa"] >= 0.85 and p["ab"] >= 0.85 and
                 (sp == "all" or p["sport"] == sp) and
                 ((combo == "mixed" and p["sa"] != p["sb"]) or
                  (combo != "mixed" and p["sa"] == combo[:2].rstrip("_").replace("ye", "yes") and p["sb"] == p["sa"]))]
            if combo == "no_no":
                S = [p for p in S if p["sa"] == "no"]
            if combo == "yes_yes":
                S = [p for p in S if p["sa"] == "yes"]
            if len(S) < 50:
                continue
            # orient mixed pairs as (yes leg, no leg)
            ya = [p["ya"] if p["sa"] == "yes" or combo != "mixed" else p["yb"] for p in S]
            yb = [p["yb"] if p["sa"] == "yes" or combo != "mixed" else p["ya"] for p in S]
            j = sum(x * y for x, y in zip(ya, yb)) / len(S)
            ma, mbm = sum(ya) / len(S), sum(yb) / len(S)
            byg = collections.defaultdict(list)
            for p, x, y in zip(S, ya, yb):
                byg[p["g"]].append(x * y - ma * mbm)
            m, se, n = P.cluster_se(byg)
            J["%s_%s_%s" % (combo, rel, sp)] = {"n_pairs": len(S), "n_games": len(byg), "joint": round(j, 4),
                                                "prod_own_marginals": round(ma * mbm, 4),
                                                "cov_pp": round(100 * (j - ma * mbm), 2),
                                                "se_game_pp": round(100 * se, 2)}
OUT["P7_joint_within_subset"] = J

# ---------- P8 ----------
F = [r for r in P.legs if r["tdate"] >= "2026-12-08"]


def summ(S):
    dd = collections.defaultdict(list)
    for r in S:
        dd[r["tdate"]].append(r["ask"] - r["y"])
    m, se, n = P.cluster_se(dd)
    return {"n": n, "ask_minus_hit_pp": round(100 * m, 2) if n else None,
            "se_date_pp": round(100 * se, 2) if n else None, "n_dates": len(dd)}


OUT["P8"] = {
    "NBA_prop_YES_nonPROT": summ([r for r in F if r["sport"] == "nba" and r["is_player"] and r["side"] == "yes" and not r["prot"]]),
    "NBA_prop_YES_PROT": summ([r for r in F if r["sport"] == "nba" and r["is_player"] and r["side"] == "yes" and r["prot"]]),
    "PROT_YES_lt96_by_sport": {sp: summ([r for r in F if r["prot"] and r["side"] == "yes" and r["ask"] < 0.96 and r["sport"] == sp])
                               for sp in ["nba", "nfl", "nhl"]},
    "PROT_YES_lt96_by_market": {mk: summ([r for r in F if r["prot"] and r["side"] == "yes" and r["ask"] < 0.96 and r["market"] == mk])
                                for mk in sorted({r["market"] for r in F if r["prot"]})},
    "first_PROT_leg_date": min(r["tdate"] for r in P.legs if r["prot"]),
}

with open(os.path.join(HERE, "out_p2_followups.json"), "w") as f:
    json.dump(OUT, f, indent=1)
print(json.dumps(OUT, indent=1))

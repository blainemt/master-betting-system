"""CLA-411 p07: ticket-level two-sided counterfactuals for candidate rules (read-only).

For each rule: flagged ticket-legs, their hits and misses, tickets that lost only through flagged legs
("rescuable"), and winning tickets that held a flagged leg ("winners touched").
Expected effect with a replacement leg of probability P_REP per flagged leg:
  gain = sum over rescuable tickets of P_REP**k_flagged * payout
  cost = sum over touched winners of (1 - P_REP**k_flagged) * payout
Dollar figures use the ticket payout from the placement row when present.
"""
import json, collections

ROOT = "/workspace/master-betting/"
D = ROOT + "research/claude_architect/reports/CLA-411_scripts/"
P_REP = 0.90
legs = [json.loads(l) for l in open(D + "nfl_legs.jsonl")]


def klass(r):
    b, pos = r["base"], r.get("pos")
    if b == "KXNFLRSHYDS" and pos == "QB":
        return "QB_RUSH"
    if b in ("KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLPASSCOMP", "KXNFLPASSINT") and pos == "QB":
        return "QB_PASS"
    if b in ("KXNFLREC", "KXNFLRECYDS") and pos in ("WR", "TE", "RB"):
        return "RECV"
    if b in ("KXNFLRSHYDS", "KXNFLRRYDS") and pos == "RB":
        return "RB_RUSH"
    if b == "KXNFLTD":
        return "TD"
    if b in ("KXNFLSPREAD", "KXNFLGAME", "KXNFLTEAMTOTAL"):
        return "TEAM"
    if b == "KXNFLTOTAL":
        return "TOTAL"
    return "OTHER"


def mt3(z):
    return "na" if z is None else ("man" if z >= 0.43 else ("zone" if z <= -0.43 else "mid"))


for r in legs:
    r["cls"] = klass(r)
    r["m3"] = mt3(r.get("opp_def_man_z"))

# payout per ticket
payout = {}
for line in open(ROOT + "data/real_kalshi_combos.jsonl"):
    try:
        x = json.loads(line)
    except Exception:
        continue
    tk = x.get("mve") or x.get("ticker")
    if not tk or not str(tk).startswith("KXMVE") or x.get("row_type") == "leg_grades":
        continue
    for f in ("payout", "payout_if_won", "max_payout", "contracts"):
        v = x.get(f)
        try:
            v = float(v)
        except Exception:
            continue
        if v > 0:
            payout.setdefault(tk, v)
            break

T = collections.defaultdict(list)
for r in legs:
    T[r["ticket"]].append(r)

# same-QB passing cluster: QB passing legs plus same-team receiver YES legs, per ticket and game
def qb_cluster_key(r):
    if r["cls"] == "QB_PASS" and r["side"] == "yes":
        return (r.get("game_id"), r.get("team"))
    if r["cls"] == "RECV" and r["side"] == "yes":
        return (r.get("game_id"), r.get("team"))
    return None


RULES = {
    "R1_QBRUSH_YES_not_PROT_or_live": lambda r, t: r["cls"] == "QB_RUSH" and r["side"] == "yes" and (not r["prot"] or r.get("in_game")),
    "R2_QBRUSH_NO_ceiling_under_50": lambda r, t: r["cls"] == "QB_RUSH" and r["side"] == "no" and (r.get("line") or 0) < 50,
    "R3_topic_RECV_YES_high_scrambler_vs_man": lambda r, t: r["cls"] == "RECV" and r["side"] == "yes" and r.get("own_sbk") == "high" and r["m3"] == "man",
    "R4_topic_QBPASS_YES_high_scrambler_vs_man": lambda r, t: r["cls"] == "QB_PASS" and r["side"] == "yes" and r.get("own_sbk") == "high" and r["m3"] == "man",
    "R5_CLA317_RECV_YES_ask90_high_scrambler": lambda r, t: r["cls"] == "RECV" and r["side"] == "yes" and r.get("own_sbk") == "high" and (r.get("ask") or 0) >= 0.90,
    "R6_NFL_player_leg_in_game": lambda r, t: r["cls"] in ("QB_RUSH", "QB_PASS", "RECV", "RB_RUSH", "TD") and r.get("in_game") is True,
    "R7_QB_cluster_second_plus_leg": None,  # computed below
    "R8_QBPASS_YES_ask_below_85": lambda r, t: r["cls"] == "QB_PASS" and r["side"] == "yes" and r.get("ask") is not None and r["ask"] < 0.85,
}


def flags_for(tk, rows):
    out = {}
    for name, f in RULES.items():
        if f is None:
            continue
        out[name] = [r for r in rows if f(r, rows)]
    # R7: keep the highest-ask leg of each same-QB passing cluster, flag the rest
    cl = collections.defaultdict(list)
    for r in rows:
        k = qb_cluster_key(r)
        if k and k[0]:
            cl[k].append(r)
    fl = []
    for k, rr in cl.items():
        if len(rr) >= 2 and any(x["cls"] == "QB_PASS" for x in rr):
            rr = sorted(rr, key=lambda x: -(x.get("ask") or 0))
            fl.extend(rr[1:])
    out["R7_QB_cluster_second_plus_leg"] = fl
    return out


summary = {}
details = collections.defaultdict(list)
for tk, rows in T.items():
    t0 = rows[0]
    if t0["t_unf"] > 0:
        continue
    won = t0["t_miss"] == 0
    for name, fl in flags_for(tk, rows).items():
        s = summary.setdefault(name, dict(tix_flagged=0, legs=0, hits=0, misses=0, rescuable=0, rescuable_k=[], winners_touched=0,
                                          exp_rescued=0.0, exp_winners_lost=0.0, usd_gain=0.0, usd_cost=0.0, usd_known=0, ask_sum=0.0, ask_n=0))
        fl = [r for r in fl if r["outcome"] in ("hit", "miss")]
        if not fl:
            continue
        s["tix_flagged"] += 1
        s["legs"] += len(fl)
        fm = sum(1 for r in fl if r["outcome"] == "miss")
        s["misses"] += fm
        s["hits"] += len(fl) - fm
        for r in fl:
            if r.get("ask") is not None:
                s["ask_sum"] += r["ask"]
                s["ask_n"] += 1
        k = len(fl)
        pay = payout.get(tk)
        if pay:
            s["usd_known"] += 1
        if (not won) and fm == t0["t_miss"]:
            s["rescuable"] += 1
            s["rescuable_k"].append(k)
            s["exp_rescued"] += P_REP ** k
            s["usd_gain"] += (pay or 0) * P_REP ** k
            details[name].append(("RESCUABLE", t0["tag"], tk[-9:], t0["date"], t0["t_legs"], t0["t_miss"], pay, [(r.get("player") or r["mt"], r["side"], r.get("line"), r.get("ask"), r["outcome"]) for r in fl]))
        if won:
            s["winners_touched"] += 1
            s["exp_winners_lost"] += 1 - P_REP ** k
            s["usd_cost"] += (pay or 0) * (1 - P_REP ** k)
            details[name].append(("WINNER", t0["tag"], tk[-9:], t0["date"], t0["t_legs"], t0["t_miss"], pay, [(r.get("player") or r["mt"], r["side"], r.get("line"), r.get("ask"), r["outcome"]) for r in fl]))

n_t = sum(1 for rows in T.values() if rows[0]["t_unf"] == 0)
n_w = sum(1 for rows in T.values() if rows[0]["t_unf"] == 0 and rows[0]["t_miss"] == 0)
print("graded complete tickets with NFL legs", n_t, "won at settlement", n_w)
miss_dist = collections.Counter(min(rows[0]["t_miss"], 6) for rows in T.values() if rows[0]["t_unf"] == 0)
print("misses per ticket (6 = 6+)", sorted(miss_dist.items()))
for name, s in summary.items():
    s["mean_ask"] = round(s["ask_sum"] / s["ask_n"], 3) if s["ask_n"] else None
    s["S_surplus"] = round(s["misses"] - (s["ask_n"] and (s["ask_n"] - s["ask_sum"])), 2) if s["ask_n"] == s["legs"] else None
    s["usd_gain"] = round(s["usd_gain"], 2)
    s["usd_cost"] = round(s["usd_cost"], 2)
    s["exp_rescued"] = round(s["exp_rescued"], 2)
    s["exp_winners_lost"] = round(s["exp_winners_lost"], 2)
    del s["ask_sum"]
    print(name, json.dumps(s))
json.dump(dict(summary=summary, details=details), open(D + "res_ticket_cf.json", "w"), indent=1, default=str)
for name in summary:
    for d in details.get(name, []):
        print(name, d)

# TD breakdown by position and side
print("\nTD distinct legs by pos/side")
seen = {}
for r in legs:
    if r["cls"] == "TD" and r["outcome"] in ("hit", "miss"):
        seen[(r["mt"], r["side"])] = r
agg = collections.defaultdict(lambda: [0, 0, 0.0, 0])
for r in seen.values():
    a = agg[(r.get("pos"), r["side"], r.get("own_sbk") if r.get("pos") == "QB" else "-")]
    a[0] += 1
    a[1] += r["outcome"] == "hit"
    if r.get("ask") is not None:
        a[2] += r["ask"]
        a[3] += 1
for k, a in sorted(agg.items(), key=lambda x: str(x[0])):
    print(k, "n", a[0], "hit", round(a[1] / a[0], 3), "ask", round(a[2] / a[3], 3) if a[3] else None, "priced", a[3])
print("QB TD legs:")
for r in seen.values():
    if r.get("pos") == "QB":
        print(r["date"], r.get("player"), r["side"], r.get("ask"), r["outcome"], r.get("own_sbk"), r["m3"], "scr", r.get("own_qbscr"), r.get("box"))

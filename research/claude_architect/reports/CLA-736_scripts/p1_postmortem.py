"""CLA-736 post-mortem passes on placed Kalshi tickets (Dec 1-26, 2026; Dec 27+ sealed).

Source (read-only): research/loss_autopsy/legs_all.jsonl (one row per ticket-leg).
No database is opened. Output: out_p1_postmortem.json beside this file.

P1  topic coverage: MLB / strikeout legs on placed tickets.
P2  shared-shock coupling (CLA-710 Sora test transferred): same-game pairs of different
    players (teammate / opponent / player-vs-game-line), cell-centred residuals vs ask.
P3  ticket-level two-sided counterfactual: same-game concentration vs ticket hit rate,
    with an independence Monte Carlo that keeps the ticket-copy structure.
P4  as-of input record coverage (CLA-710 ASSIGNMENT_TIME_UNKNOWN transferred): share of
    placed legs carrying a timestamped injury check, and outcome by status.
P5  random-key placebo for the post-mortem filter ranking (CLA-710 T3 noise-floor lesson).
"""
import collections
import json
import math
import os
import random
import re
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "/workspace/master-betting/research/loss_autopsy/legs_all.jsonl"
SEAL = "2026-12-27"
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
rng = random.Random(736)


def tick_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", t)
    if not m:
        return None
    return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))


def game_key(t):
    p = t.split("-")
    return p[1] if len(p) > 1 else t


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def pearson(a, b):
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    return sab / math.sqrt(saa * sbb) if saa > 0 and sbb > 0 else None


def cluster_se(vals_by_cluster):
    """SE of the overall mean of per-row values, clustered by key."""
    tot = sum(sum(v) for v in vals_by_cluster.values())
    n = sum(len(v) for v in vals_by_cluster.values())
    if n == 0:
        return None, None, 0
    m = tot / n
    G = len(vals_by_cluster)
    s = sum((sum(x - m for x in v)) ** 2 for v in vals_by_cluster.values())
    se = math.sqrt(s * G / max(G - 1, 1)) / n
    return m, se, n


rows = [json.loads(l) for l in open(SRC)]
for r in rows:
    r["tdate"] = tick_date(r["ticker"]) or r["slate_date"]
    r["sealed"] = (r["tdate"] >= SEAL) or (r["slate_date"] >= SEAL)
    r["prot"] = "PROT" in (r["market"] or "")
    r["is_player"] = bool(r.get("player"))
    r["y"] = 1 if r["result"] == "hit" else (0 if r["result"] == "miss" else None)
    r["gk"] = game_key(r["ticker"])

OUT = {"source": SRC, "n_rows": len(rows), "seal": SEAL}

# ---------- P1 topic coverage ----------
OUT["P1"] = {
    "mlb_rows": sum(1 for r in rows if "MLB" in r["ticker"] or r["sport"] == "mlb"),
    "strikeout_rows": sum(1 for r in rows if "KS-" in r["ticker"] and "MLB" in r["ticker"]),
    "rows_by_sport_unsealed": dict(collections.Counter(r["sport"] for r in rows if not r["sealed"])),
    "rows_sealed_excluded": sum(1 for r in rows if r["sealed"]),
}

# ---------- unique legs (copy de-dup), unsealed, graded, priced ----------
U = {}
for r in rows:
    if r["sealed"] or r["y"] is None or r["ask"] is None:
        continue
    k = (r["ticker"], r["side"])
    if k not in U:
        U[k] = dict(r, n_copies=0)
    U[k]["n_copies"] += 1
legs = list(U.values())


def cell(r):
    a = r["ask"]
    ab = min(int(a * 20), 19) / 20.0
    return (r["sport"], r["side"], r["prot"], r["is_player"], ab)


cells = collections.defaultdict(list)
for r in legs:
    cells[cell(r)].append(r["y"] - r["ask"])
cmean = {k: sum(v) / len(v) for k, v in cells.items()}
chit = collections.defaultdict(list)
for r in legs:
    chit[cell(r)].append(r["y"])
chit = {k: sum(v) / len(v) for k, v in chit.items()}
for r in legs:
    r["e"] = r["y"] - r["ask"] - cmean[cell(r)]
    r["p_cell"] = chit[cell(r)]

OUT["unique_legs"] = {"n": len(legs), "by_sport": dict(collections.Counter(r["sport"] for r in legs)),
                      "hit": mean(r["y"] for r in legs), "ask": mean(r["ask"] for r in legs)}

# ---------- P2 same-game pair coupling ----------
by_game = collections.defaultdict(list)
for r in legs:
    by_game[(r["sport"], r["gk"])].append(r)


def relation(a, b):
    if a["is_player"] and b["is_player"]:
        if a.get("player_id") and a.get("player_id") == b.get("player_id") or a["player"] == b["player"]:
            return "same_player"
        if a.get("player_team") and b.get("player_team"):
            return "teammate" if a["player_team"] == b["player_team"] else "opponent"
        return "player_team_unknown"
    if a["is_player"] or b["is_player"]:
        return "player_vs_gameline"
    return "gameline_vs_gameline"


pairs = []
for (sp, gk), L in by_game.items():
    for i in range(len(L)):
        for j in range(i + 1, len(L)):
            a, b = L[i], L[j]
            pairs.append({"sport": sp, "g": gk, "rel": relation(a, b), "ea": a["e"], "eb": b["e"],
                          "ya": a["y"], "yb": b["y"], "aa": a["ask"], "ab": b["ask"],
                          "pa": a["p_cell"], "pb": b["p_cell"], "sa": a["side"], "sb": b["side"],
                          "date": a["tdate"]})


def pair_stats(P, nboot=400):
    if len(P) < 30:
        return {"n_pairs": len(P), "n_games": len({p["g"] for p in P})}
    r = pearson([p["ea"] for p in P], [p["eb"] for p in P])
    games = collections.defaultdict(list)
    for p in P:
        games[p["g"]].append(p)
    keys = list(games)
    boots = []
    for _ in range(nboot):
        S = []
        for _k in range(len(keys)):
            S.extend(games[keys[rng.randrange(len(keys))]])
        v = pearson([p["ea"] for p in S], [p["eb"] for p in S])
        if v is not None:
            boots.append(v)
    mb = sum(boots) / len(boots)
    se = math.sqrt(sum((x - mb) ** 2 for x in boots) / (len(boots) - 1))
    return {"n_pairs": len(P), "n_games": len(keys), "r": round(r, 4), "se_game_boot": round(se, 4)}


P2 = {}
for rel in ["teammate", "opponent", "player_vs_gameline", "gameline_vs_gameline", "same_player"]:
    P2[rel] = {"all": pair_stats([p for p in pairs if p["rel"] == rel])}
    for sp in ["nba", "nhl", "nfl", "cbb", "ncaaf"]:
        s = [p for p in pairs if p["rel"] == rel and p["sport"] == sp]
        if len(s) >= 30:
            P2[rel][sp] = pair_stats(s, nboot=200)
# joint hit of 85c+ pairs of different players by side combo, vs product of asks and of cell hit rates
J = {}
for combo in [("yes", "yes"), ("no", "no"), ("mixed",)]:
    for rel in ["teammate", "opponent"]:
        S = [p for p in pairs if p["rel"] == rel and p["aa"] >= 0.85 and p["ab"] >= 0.85 and
             ((combo == ("mixed",) and p["sa"] != p["sb"]) or (combo != ("mixed",) and p["sa"] == combo[0] and p["sb"] == combo[1]))]
        if not S:
            continue
        byd = collections.defaultdict(list)
        for p in S:
            byd[p["date"]].append(p["ya"] * p["yb"] - p["pa"] * p["pb"])
        m, se, n = cluster_se(byd)
        J["%s_%s" % ("_".join(combo), rel)] = {
            "n_pairs": n, "n_games": len({p["g"] for p in S}),
            "joint_hit": round(mean(p["ya"] * p["yb"] for p in S), 4),
            "prod_ask": round(mean(p["aa"] * p["ab"] for p in S), 4),
            "prod_cell_hit": round(mean(p["pa"] * p["pb"] for p in S), 4),
            "joint_minus_prod_cell_pp": round(100 * m, 2), "se_date_pp": round(100 * se, 2)}
P2["joint_85plus"] = J
OUT["P2"] = P2

# ---------- P3 ticket-level ----------
T = collections.defaultdict(list)
for r in rows:
    T[r["combo"]].append(r)
tickets = []
for cid, L in T.items():
    if any(r["sealed"] for r in L):
        continue
    if any(r["y"] is None or r["ask"] is None for r in L):
        continue
    k = [(r["ticker"], r["side"]) for r in L]
    if len(set(k)) != len(k):
        pass
    gl = collections.Counter((r["sport"], r["gk"]) for r in L)
    # distinct-player same-game pairs
    pairs_sg = 0
    for g, c in gl.items():
        G = [r for r in L if (r["sport"], r["gk"]) == g]
        for i in range(len(G)):
            for j in range(i + 1, len(G)):
                if relation(G[i], G[j]) != "same_player":
                    pairs_sg += 1
    miss = [r for r in L if r["y"] == 0]
    mg = collections.Counter((r["sport"], r["gk"]) for r in miss)
    tickets.append({"id": cid, "date": L[0]["tdate"], "n": len(L), "won": int(not miss),
                    "prod_ask": math.prod(r["ask"] for r in L),
                    "prod_cell": math.prod(U[(r["ticker"], r["side"])]["p_cell"] for r in L),
                    "max_game_share": max(gl.values()) / len(L), "sg_pairs": pairs_sg,
                    "n_games": len(gl), "n_miss": len(miss),
                    "same_game_multi_miss": int(any(v >= 2 for v in mg.values())),
                    "legs": k})
OUT["P3_n_tickets"] = len(tickets)
tickets.sort(key=lambda t: t["max_game_share"])
terc = [tickets[: len(tickets) // 3], tickets[len(tickets) // 3: 2 * len(tickets) // 3], tickets[2 * len(tickets) // 3:]]


def tsum(S):
    return {"n": len(S), "mean_legs": round(mean(t["n"] for t in S), 1),
            "mean_max_game_share": round(mean(t["max_game_share"] for t in S), 3),
            "won": sum(t["won"] for t in S), "exp_ask": round(sum(t["prod_ask"] for t in S), 2),
            "exp_cell": round(sum(t["prod_cell"] for t in S), 2),
            "missed_tickets_with_same_game_double_miss": sum(t["same_game_multi_miss"] for t in S if not t["won"]),
            "missed": sum(1 - t["won"] for t in S)}


OUT["P3_by_concentration_tercile"] = [tsum(S) for S in terc]
OUT["P3_all"] = tsum(tickets)
# Monte Carlo: independent unique legs with p = cell hit rate; keep ticket copy structure
keys = list(U.keys())
sims = []
for _ in range(2000):
    draw = {k: (1 if rng.random() < U[k]["p_cell"] else 0) for k in keys}
    won = 0
    dbl = 0
    for t in tickets:
        ys = [draw[k] for k in t["legs"]]
        if all(ys):
            won += 1
        else:
            mg = collections.Counter(U[k]["gk"] for k, y in zip(t["legs"], ys) if y == 0)
            if any(v >= 2 for v in mg.values()):
                dbl += 1
    sims.append((won, dbl))
w = [s[0] for s in sims]
d = [s[1] for s in sims]


def q(xs, p):
    xs = sorted(xs)
    return xs[int(p * (len(xs) - 1))]


OUT["P3_mc_independent"] = {
    "observed_won": OUT["P3_all"]["won"], "sim_won_mean": round(mean(w), 2),
    "sim_won_5_95": [q(w, 0.05), q(w, 0.95)],
    "observed_same_game_double_miss": OUT["P3_all"]["missed_tickets_with_same_game_double_miss"],
    "sim_double_miss_mean": round(mean(d), 2), "sim_double_miss_5_95": [q(d, 0.05), q(d, 0.95)],
    "p_sim_double_ge_obs": round(sum(1 for x in d if x >= OUT["P3_all"]["missed_tickets_with_same_game_double_miss"]) / len(d), 4)}

# ---------- P4 as-of injury-check record coverage ----------
TS = re.compile(r"ESPN [A-Z]+(?: injuries)? (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[-+]\d{2}:\d{2})")


def parse(s):
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def ia_status(r):
    s = r.get("injury_at_entry")
    if not s:
        return "NO_RECORD"
    if "no injury feed" in s:
        return "NO_FEED"
    m = TS.search(s)
    pl = parse(r.get("placed") or "") if r.get("placed") else None
    if not m or pl is None or len(r.get("placed") or "") < 19:
        return "RECORD_NO_TIME"
    age = (pl - parse(m.group(1))).total_seconds()
    if age > 3600:
        return "STALE_GT_60M"
    if age < -600:
        return "CHECK_AFTER_PLACEMENT"
    return "FRESH"


pl_legs = [r for r in legs if r["is_player"]]
for r in pl_legs:
    r["ia"] = ia_status(r)
P4 = {"by_date": {}, "by_status": {}}
byd = collections.defaultdict(collections.Counter)
for r in pl_legs:
    byd[r["tdate"]][r["ia"]] += 1
P4["by_date"] = {k: dict(v) for k, v in sorted(byd.items())}
for st in sorted({r["ia"] for r in pl_legs}):
    S = [r for r in pl_legs if r["ia"] == st]
    dd = collections.defaultdict(list)
    for r in S:
        dd[r["tdate"]].append(r["y"] - r["ask"])
    m, se, n = cluster_se(dd)
    P4["by_status"][st] = {"n": n, "hit": round(mean(r["y"] for r in S), 4), "ask": round(mean(r["ask"] for r in S), 4),
                           "hit_minus_ask_pp": round(100 * m, 2), "se_date_pp": round(100 * se, 2),
                           "dnp_rows": sum(1 for r in S if r.get("dnp")),
                           "sports": dict(collections.Counter(r["sport"] for r in S))}
# DNP / void handling among all graded rows, unsealed
P4["dnp_result_counts_unsealed_rows"] = dict(collections.Counter(
    "%s|%s" % (r["result"], r["sport"]) for r in rows if not r["sealed"] and r.get("dnp")))
P4["void_rows_unsealed"] = sum(1 for r in rows if not r["sealed"] and r["result"] == "void")
OUT["P4"] = P4

# ---------- P5 placebo for post-mortem filters (unique legs Dec 8-26) ----------
F = [r for r in legs if r["tdate"] >= "2026-12-08"]
filters = {
    "NFL_YES": lambda r: r["sport"] == "nfl" and r["side"] == "yes",
    "ask_085_090": lambda r: 0.85 <= r["ask"] < 0.90,
    "PROT_YES": lambda r: r["prot"] and r["side"] == "yes",
    "PROT_YES_lt96": lambda r: r["prot"] and r["side"] == "yes" and r["ask"] < 0.96,
    "PROT_YES_ge96": lambda r: r["prot"] and r["side"] == "yes" and r["ask"] >= 0.96,
    "unmodeled": lambda r: r["model_p"] is None,
    "model_lt_ask": lambda r: r["model_p"] is not None and r["model_p"] < r["ask"],
    "NBA_prop_YES": lambda r: r["sport"] == "nba" and r["is_player"] and r["side"] == "yes",
    "NCAAB_any": lambda r: r["sport"] == "cbb",
    "rebound_NO": lambda r: "REB" in r["market"] and r["side"] == "no",
    "ask_lt_080": lambda r: r["ask"] < 0.80,
}
P5 = {"n_legs": len(F), "base_hit_minus_ask_pp": round(100 * mean(r["y"] - r["ask"] for r in F), 2), "filters": {}}
dates = sorted({r["tdate"] for r in F})
mid = dates[len(dates) // 2]
for name, f in filters.items():
    S = [r for r in F if f(r)]
    if len(S) < 10:
        P5["filters"][name] = {"n": len(S)}
        continue
    Sval = sum(r["ask"] - r["y"] for r in S)  # = misses removed - sum(1-ask)
    plac = []
    for _ in range(2000):
        R = rng.sample(F, len(S))
        plac.append(sum(r["ask"] - r["y"] for r in R))
    pm = mean(plac)
    psd = math.sqrt(sum((x - pm) ** 2 for x in plac) / (len(plac) - 1))
    dd = collections.defaultdict(list)
    for r in S:
        dd[r["tdate"]].append(r["ask"] - r["y"])
    m, se, n = cluster_se(dd)
    h1 = [r for r in S if r["tdate"] < mid]
    h2 = [r for r in S if r["tdate"] >= mid]
    P5["filters"][name] = {
        "n": len(S), "S": round(Sval, 2), "placebo_mean": round(pm, 2), "placebo_sd": round(psd, 2),
        "z_vs_placebo": round((Sval - pm) / psd, 2),
        "ask_minus_hit_pp": round(100 * m, 2), "se_date_pp": round(100 * se, 2),
        "z_vs_zero_date": round(m / se, 2) if se else None,
        "S_first_half": round(sum(r["ask"] - r["y"] for r in h1), 2), "n_first_half": len(h1),
        "S_second_half": round(sum(r["ask"] - r["y"] for r in h2), 2), "n_second_half": len(h2)}
P5["split_date"] = mid
OUT["P5"] = P5

with open(os.path.join(HERE, "out_p1_postmortem.json"), "w") as f:
    json.dump(OUT, f, indent=1)
print(json.dumps(OUT, indent=1)[:20000])

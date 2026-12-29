"""CLA-411 p06: failure-mode analysis of the NFL ticket-leg panel by QB scramble / man-coverage context.

Reads CLA-411_scripts/nfl_legs.jsonl, team_game.jsonl and CLA-317 context. Prints tables; writes res_*.json.
Distinct legs = unique (market ticker, side); ticket-legs = every appearance on a ticket.
Game-clustered standard errors for hit minus ask.
"""
import json, math, collections, csv

D = "/workspace/master-betting/research/claude_architect/reports/CLA-411_scripts/"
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


def mterc(z):
    if z is None:
        return "na"
    return "man" if z >= 0.43 else ("zone" if z <= -0.43 else "mid")


for r in legs:
    r["cls"] = klass(r)
    r["mt3"] = mterc(r.get("opp_def_man_z"))
    r["pre"] = (r.get("in_game") is False)
    r["y"] = 1 if r["outcome"] == "hit" else (0 if r["outcome"] == "miss" else None)

print("ticket-legs by class/outcome", collections.Counter((r["cls"], r["outcome"]) for r in legs))
print("in_game", collections.Counter((r["cls"], r.get("in_game")) for r in legs if r["cls"] in ("QB_RUSH", "QB_PASS", "RECV")))
print("ask present", collections.Counter((r["cls"], r["ask"] is not None) for r in legs))

# distinct legs
dist = {}
for r in legs:
    k = (r["mt"], r["side"])
    if r["y"] is None:
        continue
    if k not in dist:
        dist[k] = dict(r, n_tix=0, any_pre=False, asks=[])
    dist[k]["n_tix"] += 1
    dist[k]["any_pre"] = dist[k]["any_pre"] or r["pre"]
    if r["ask"] is not None:
        dist[k]["asks"].append(r["ask"])
for v in dist.values():
    v["ask_m"] = sum(v["asks"]) / len(v["asks"]) if v["asks"] else None
DL = list(dist.values())


def cell(rows, label):
    rows = [r for r in rows if r["ask_m"] is not None]
    n = len(rows)
    if n == 0:
        return dict(cell=label, n=0)
    h = sum(r["y"] for r in rows)
    a = sum(r["ask_m"] for r in rows)
    br = sum((r["ask_m"] - r["y"]) ** 2 for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[r.get("game_id")] += r["y"] - r["ask_m"]
    var = sum(x * x for x in g.values()) * len(g) / max(len(g) - 1, 1)
    se = math.sqrt(var) / n
    d = (h - a) / n
    return dict(cell=label, n=n, games=len(g), hit=round(h / n, 3), ask=round(a / n, 3), diff_pp=round(100 * d, 1),
                z=round(d / se, 2) if se > 0 else None, brier_ask=round(br, 4), S=round((n - h) - (n - a), 2))


res = []
def show(rows, label):
    c = cell(rows, label)
    res.append(c)
    print(json.dumps(c))

print("\n== distinct priced legs, YES floors and NO ceilings by class ==")
for cl in ("QB_RUSH", "QB_PASS", "RECV", "RB_RUSH", "TD", "TEAM", "TOTAL"):
    for sd in ("yes", "no"):
        rr = [r for r in DL if r["cls"] == cl and r["side"] == sd]
        if rr:
            show(rr, "%s|%s|all" % (cl, sd))
            show([r for r in rr if r["any_pre"]], "%s|%s|pregame" % (cl, sd))

print("\n== RECV and QB_PASS YES by own expected-starter scramble bucket ==")
for cl in ("RECV", "QB_PASS", "RB_RUSH", "TD"):
    for b in ("low", "mid", "high"):
        show([r for r in DL if r["cls"] == cl and r["side"] == "yes" and r.get("own_sbk") == b], "%s|yes|sbk=%s" % (cl, b))
    show([r for r in DL if r["cls"] == cl and r["side"] == "yes" and r.get("own_top10") == 1], "%s|yes|top10" % cl)

print("\n== RECV and QB_PASS YES by opponent defence man tercile (prior-season labels) ==")
for cl in ("RECV", "QB_PASS", "RB_RUSH"):
    for m in ("zone", "mid", "man"):
        show([r for r in DL if r["cls"] == cl and r["side"] == "yes" and r["mt3"] == m], "%s|yes|opp=%s" % (cl, m))

print("\n== scramble x man cross on RECV/QB_PASS YES ==")
for cl in ("RECV", "QB_PASS"):
    for b in ("low", "mid", "high"):
        for m in ("zone", "mid", "man"):
            show([r for r in DL if r["cls"] == cl and r["side"] == "yes" and r.get("own_sbk") == b and r["mt3"] == m], "%s|yes|sbk=%s|opp=%s" % (cl, b, m))

print("\n== RECV YES at ask>=0.90 by bucket (CLA-317 lead: top third -6.1 in 2025-26) ==")
for b in ("low", "mid", "high"):
    show([r for r in DL if r["cls"] == "RECV" and r["side"] == "yes" and r.get("own_sbk") == b and (r["ask_m"] or 0) >= 0.90], "RECV|yes|ask90|sbk=%s" % b)
    show([r for r in DL if r["cls"] == "RECV" and r["side"] == "yes" and r.get("own_sbk") == b and 0.80 <= (r["ask_m"] or 0) < 0.90], "RECV|yes|ask80-90|sbk=%s" % b)

print("\n== post-hoc mechanism: realised own starter scrambles (diagnostic, not pregame) ==")
def sgrp(x):
    if x is None:
        return "na"
    return "0-1" if x <= 1 else ("2-3" if x <= 3 else "4+")
for cl in ("RECV", "QB_PASS", "RB_RUSH"):
    for g_ in ("0-1", "2-3", "4+"):
        show([r for r in DL if r["cls"] == cl and r["side"] == "yes" and sgrp(r.get("own_qbscr")) == g_], "%s|yes|realised_scr=%s" % (cl, g_))

print("\n== TEAM legs (spread/ML/team total, YES on team) by own bucket and opp man ==")
for b in ("low", "mid", "high"):
    show([r for r in DL if r["cls"] == "TEAM" and r.get("own_sbk") == b], "TEAM|sbk=%s" % b)
for m in ("zone", "mid", "man"):
    show([r for r in DL if r["cls"] == "TEAM" and r["mt3"] == m], "TEAM|opp=%s" % m)

json.dump(res, open(D + "res_cells.json", "w"), indent=0)

# ---------- QB rushing and QB passing ticket-leg listings ----------
print("\n== QB_PASS distinct legs (all) ==")
for r in sorted([r for r in DL if r["cls"] == "QB_PASS"], key=lambda x: x["date"]):
    print(r["date"], r.get("player"), r["base"][6:], r["side"], r.get("line"), r["ask_m"] and round(r["ask_m"], 2), r["outcome"], r.get("actual"),
          r.get("own_sbk"), r["mt3"], "scr", r.get("own_qbscr"), "tix", r["n_tix"], "pre", r["any_pre"])

# ---------- 2026 true-label check: man-heavy opponent vs scrambles over expectation ----------
tg = {(t["game_id"], t["team"]): t for t in map(json.loads, open(D + "team_game.jsonl"))}
sctx = json.load(open("/workspace/master-betting/research/claude_architect/reports/CLA-317_scripts/sctx.json"))["ctx"]
mprev = json.load(open("/workspace/master-betting/research/claude_architect/reports/CLA-317_scripts/mctx.json"))["prev"]
games = {g["game_id"]: g for g in csv.DictReader(open("/workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv")) if g["season"] == "2026"}
rows2 = []
for (gid, tm), t in tg.items():
    c = sctx.get(gid + "|" + tm)
    g = games.get(gid)
    if not c or not g or c.get("sr8") is None or t["db"] < 15:
        continue
    if g["gameday"] >= "2026-12-27":
        continue
    opp = g["home_team"] if tm == g["away_team"] else g["away_team"]
    m = mprev.get("2026|" + opp)
    if not m:
        continue
    same = (t["qb"] == c.get("eqb")) if c.get("eqb") else None
    rows2.append(dict(gid=gid, tm=tm, sbk=c.get("sbk"), sr8=c["sr8"], db=t["db"], scr=t["scr"], exp=c["sr8"] * t["db"], mz=m["z"], mt3=mterc(m["z"]), eq_ok=same))
print("\n== 2026 true qb_scramble vs expectation (sr8 x dropbacks) by opponent man tercile (2025 labels) ==")
for sub, lab in ((rows2, "all"), ([r for r in rows2 if r["sbk"] == "high"], "high"), ([r for r in rows2 if r["sbk"] != "high"], "low+mid")):
    for m in ("zone", "mid", "man"):
        rr = [r for r in sub if r["mt3"] == m]
        if not rr:
            continue
        s, e = sum(r["scr"] for r in rr), sum(r["exp"] for r in rr)
        n = len(rr)
        dlt = [(r["scr"] - r["exp"]) for r in rr]
        mu = sum(dlt) / n
        sd = math.sqrt(sum((x - mu) ** 2 for x in dlt) / (n - 1))
        print(lab, m, "n", n, "scr/game", round(s / n, 2), "exp/game", round(e / n, 2), "ratio", round(s / e, 3), "diff/game", round(mu, 3), "se", round(sd / math.sqrt(n), 3))
# slope of (scr-exp) on mz, and interaction with sr8
def ols(X, y):
    k = len(X[0])
    A = [[sum(X[i][a] * X[i][b] for i in range(len(X))) for b in range(k)] for a in range(k)]
    v = [sum(X[i][a] * y[i] for i in range(len(X))) for a in range(k)]
    M = [A[i] + [v[i]] + [1.0 if j == i else 0.0 for j in range(k)] for i in range(k)]
    for i in range(k):
        p = M[i][i]
        M[i] = [x / p for x in M[i]]
        for j in range(k):
            if j != i:
                f = M[j][i]
                M[j] = [a - f * b for a, b in zip(M[j], M[i])]
    beta = [M[i][k] for i in range(k)]
    inv = [M[i][k + 1:] for i in range(k)]
    res_ = [y[i] - sum(beta[a] * X[i][a] for a in range(k)) for i in range(len(X))]
    # game-clustered sandwich by team-game is i.i.d. here; use HC0
    meat = [[sum(X[i][a] * X[i][b] * res_[i] ** 2 for i in range(len(X))) for b in range(k)] for a in range(k)]
    V = [[sum(inv[a][c] * meat[c][d] * inv[d][b] for c in range(k) for d in range(k)) for b in range(k)] for a in range(k)]
    return beta, [math.sqrt(V[i][i]) for i in range(k)]
X = [[1.0, r["mz"], (r["sr8"] - 0.05) * 100, r["mz"] * (r["sr8"] - 0.05) * 100] for r in rows2]
y = [r["scr"] - r["exp"] for r in rows2]
b, se = ols(X, y)
print("OLS (scr - exp) ~ 1 + man_z + sr8c + man_z*sr8c :", [round(x, 3) for x in b], "se", [round(x, 3) for x in se], "z", [round(b[i] / se[i], 2) for i in range(4)], "n", len(rows2))
X2 = [[1.0, math.log(max(r["exp"], 0.2)), r["mz"]] for r in rows2]
print("persistence: corr(scr, exp) =", round((lambda a, c: sum((x - sum(a) / len(a)) * (z - sum(c) / len(c)) for x, z in zip(a, c)) / math.sqrt(sum((x - sum(a) / len(a)) ** 2 for x in a) * sum((z - sum(c) / len(c)) ** 2 for z in c)))([r["scr"] for r in rows2], [r["exp"] for r in rows2]), 3))
json.dump(rows2, open(D + "tg2026_scr_vs_man.json", "w"))

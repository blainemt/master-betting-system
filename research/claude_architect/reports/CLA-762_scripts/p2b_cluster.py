"""CLA-762 pass 2b: calibration-free within-game team clustering of misses (permutation test).

For each game with n distinct-player legs split across teams (n_t) and M observed misses,
S = sum_t C(m_t, 2) is the count of same-team double misses; O = C(M,2) - S is the opposite-team count.
Under H0 (misses fall on players at random within the game, regardless of team) S has a
hypergeometric-type law that does not depend on whether the mids are calibrated.
E[S], Var[S] by exact enumeration-free Monte Carlo (5,000 shuffles per game, fixed seed).
z = (sum S - sum E) / sqrt(sum Var). Also reports a weighted version that keeps each leg's own
miss probability (Poisson-binomial conditional on M) via importance-free rejection: skipped (noted).
"""
import json, math, os, random, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from p2b_analysis_helpers import split_game, team_of  # noqa: E402

random.seed(762)
NREP = 5000


def perm_stats(team_labels, M):
    n = len(team_labels)
    if M < 2 or n < 2:
        return 0.0, 0.0
    vals = []
    idx = list(range(n))
    for _ in range(NREP):
        miss = random.sample(idx, M)
        c = collections.Counter(team_labels[i] for i in miss)
        vals.append(sum(k * (k - 1) // 2 for k in c.values()))
    mu = sum(vals) / NREP
    var = sum((v - mu) ** 2 for v in vals) / (NREP - 1)
    return mu, var


def test(games, label):
    """games: dict g -> list of (team, y). Returns cell."""
    S = E = V = 0.0
    O = EO = 0.0
    ng = 0
    pairs_same = pairs_opp = 0
    for g, rows in games.items():
        teams = [t for t, _ in rows]
        if len(set(teams)) < 2:
            continue
        M = sum(1 - y for _, y in rows)
        c = collections.Counter(t for t, y in rows if y == 0)
        s = sum(k * (k - 1) // 2 for k in c.values())
        mu, var = perm_stats(teams, M)
        S += s; E += mu; V += var
        O += M * (M - 1) / 2 - s; EO += M * (M - 1) / 2 - mu
        ng += 1
        nt = collections.Counter(teams)
        pairs_same += sum(k * (k - 1) // 2 for k in nt.values())
        pairs_opp += len(rows) * (len(rows) - 1) // 2 - sum(k * (k - 1) // 2 for k in nt.values())
    z = (S - E) / math.sqrt(V) if V > 0 else None
    return {"cell": label, "games": ng, "pairs_same": pairs_same, "pairs_opp": pairs_opp,
            "same_obs": int(S), "same_exp": round(E, 2), "opp_obs": int(O), "opp_exp": round(EO, 2),
            "ratio_same": round(S / E, 3) if E else None, "z_same_vs_random": round(z, 2) if z is not None else None}


out = []
# placed props (pl762), first placement per leg, one leg per (game, entity)
pl = [json.loads(l) for l in open(HERE + "/pl762.jsonl")]
first = {}
for r in sorted(pl, key=lambda r: r["tsu"]):
    first.setdefault(r["leg"], r)
legs = list(first.values())
for sp in ("nba", "nfl", "nhl"):
    for famsel, fname in ((lambda f: "PROP" in f or f == "PROT_FLOOR_YES", "props"),
                          (lambda f: f == "PROT_FLOOR_YES", "prot"),
                          (lambda f: f == "PROP_CEILING_NO", "ceilNO")):
        v = [r for r in legs if r["sp"] == sp and famsel(r["fam"])]
        one = {}
        for r in v:
            one.setdefault((r["g"], r["e"]), r)
        byg = collections.defaultdict(list)
        for r in one.values():
            byg[r["g"]].append(r)
        games = {}
        for g, rr in byg.items():
            a, h = split_game(g, [r["e"] for r in rr])
            games[g] = [(team_of(r["e"], a, h), r["y"]) for r in rr if team_of(r["e"], a, h)]
        if fname == "props":
            for half, sel in (("h1", lambda g: g[5:7] <= "15" and g[2:5] == "DEC"), ("h2", lambda g: not (g[5:7] <= "15"))):
                out.append(test({g: x for g, x in games.items() if sel(g)}, f"placed_{sp}_{fname}_{half}"))
        out.append(test(games, f"placed_{sp}_{fname}"))

# tracker NHL points NO (legs667)
trk = [json.loads(l) for l in open(REP + "/CLA-667_scripts/legs667.jsonl")]
one = {}
for r in trk:
    if r.get("sp") != "nhl" or r.get("d", "9") > "2026-12-26" or r.get("mD") is None or not (0.7999 < r["mD"] < 0.9801):
        continue
    parts = r["l"].split(":")[0].split("-")
    if len(parts) < 3 or parts[0] != "KXNHLPTS":
        continue
    one.setdefault((parts[1], parts[2]), {"g": parts[1], "e": parts[2], "y": r["y"], "d": r["d"]})
byg = collections.defaultdict(list)
for r in one.values():
    byg[r["g"]].append(r)
games = {}
dates = {}
for g, rr in byg.items():
    a, h = split_game(g, [r["e"] for r in rr])
    games[g] = [(team_of(r["e"], a, h), r["y"]) for r in rr if team_of(r["e"], a, h)]
    dates[g] = rr[0]["d"]
out.append(test(games, "tracker_nhl_points_no"))
out.append(test({g: x for g, x in games.items() if dates[g] <= "2026-12-15"}, "tracker_nhl_points_no_h1"))
out.append(test({g: x for g, x in games.items() if dates[g] > "2026-12-15"}, "tracker_nhl_points_no_h2"))

# Dabble graded legs (CLA-088 legs_u): dedupe (ev, player, stat, line, side); team given
du = [json.loads(l) for l in open(REP + "/CLA-088_scripts/legs_u.jsonl")]
for lg in ("nba", "nhl", "nfl"):
    one = {}
    for r in du:
        if r.get("lg") != lg or r.get("hit") not in (0, 1) or not r.get("team") or r.get("date", "9") > "2026-12-26":
            continue
        one.setdefault((r["ev"], r["player"]), r)
    byg = collections.defaultdict(list)
    for r in one.values():
        byg[r["ev"]].append((r["team"], r["hit"]))
    out.append(test(byg, f"dabble_{lg}"))

json.dump(out, open(HERE + "/p2b_cluster.json", "w"), indent=1)
for c in out:
    print(json.dumps(c))

"""CLA-762 pass 2b: within-game miss clustering by pair category (team x direction), permutation null.

Category of a pair: SS = same team, same direction; SO = same team, opposite direction; OT = opposite teams.
Per game, misses are shuffled over the game's legs (M fixed); E and Var of the double-miss count in each
category come from 5,000 shuffles. Calibration-free (mids are not used).
Also: leave-one-game-out for the NFL *PROT cell, and the implied P(both hit) lift for a same-team pair.
"""
import json, math, os, random, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from p2b_analysis_helpers import split_game, team_of  # noqa: E402

random.seed(7622)
NREP = 5000
CATS = ("SS", "SO", "OT")


def cat(a, b):
    if a[0] != b[0]:
        return "OT"
    return "SS" if a[1] == b[1] else "SO"


def count(rows, miss_idx):
    c = collections.Counter()
    m = sorted(miss_idx)
    for i in range(len(m)):
        for j in range(i + 1, len(m)):
            c[cat(rows[m[i]], rows[m[j]])] += 1
    return c


def test(games, label):
    obs = collections.Counter(); mu = collections.Counter(); var = collections.Counter(); npairs = collections.Counter()
    ng = 0
    for g, rows in games.items():
        if len(rows) < 2:
            continue
        ng += 1
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                npairs[cat(rows[i], rows[j])] += 1
        miss = [i for i, r in enumerate(rows) if r[2] == 0]
        M = len(miss)
        if M < 2:
            continue
        o = count(rows, miss)
        for k in CATS:
            obs[k] += o[k]
        sims = {k: [] for k in CATS}
        idx = list(range(len(rows)))
        for _ in range(NREP):
            c = count(rows, random.sample(idx, M))
            for k in CATS:
                sims[k].append(c[k])
        for k in CATS:
            m_ = sum(sims[k]) / NREP
            mu[k] += m_
            var[k] += sum((x - m_) ** 2 for x in sims[k]) / (NREP - 1)
    res = {"cell": label, "games": ng}
    for k in CATS:
        res[k] = {"pairs": npairs[k], "obs": obs[k], "exp": round(mu[k], 2),
                  "ratio": round(obs[k] / mu[k], 3) if mu[k] else None,
                  "z": round((obs[k] - mu[k]) / math.sqrt(var[k]), 2) if var[k] > 0 else None}
    return res


out = []
pl = [json.loads(l) for l in open(HERE + "/pl762.jsonl")]
first = {}
for r in sorted(pl, key=lambda r: r["tsu"]):
    first.setdefault(r["leg"], r)
legs = list(first.values())


def placed_games(sp, fams, drop=None):
    one = {}
    for r in legs:
        if r["sp"] == sp and r["fam"] in fams and r["g"] != drop:
            one.setdefault((r["g"], r["e"]), r)
    byg = collections.defaultdict(list)
    for r in one.values():
        byg[r["g"]].append(r)
    games = {}
    for g, rr in byg.items():
        a, h = split_game(g, [r["e"] for r in rr])
        games[g] = [(team_of(r["e"], a, h), "over" if r["side"] == "yes" else "under", r["y"]) for r in rr
                    if team_of(r["e"], a, h)]
    return games


PROPF = {"PROT_FLOOR_YES", "PROP_CEILING_NO", "PROP_FLOOR_YES", "PROP_YES", "STD_PROP_YES"}
fams_seen = sorted(set(r["fam"] for r in legs))
for sp in ("nba", "nfl", "nhl"):
    out.append(test(placed_games(sp, PROPF), f"placed_{sp}_props_dir"))
# NFL *PROT leave-one-game-out
nfl_prot_games = sorted(set(r["g"] for r in legs if r["sp"] == "nfl" and r["fam"] == "PROT_FLOOR_YES"))
loo = {}
for g in nfl_prot_games:
    t = test(placed_games("nfl", {"PROT_FLOOR_YES"}, drop=g), "loo")
    loo[g] = {"SS_obs": t["SS"]["obs"], "SS_exp": t["SS"]["exp"], "z": t["SS"]["z"]}
out.append({"cell": "placed_nfl_prot_loo", "drop_one_game": loo})
nba_prot_games = sorted(set(r["g"] for r in legs if r["sp"] == "nba" and r["fam"] == "PROT_FLOOR_YES"))
# NBA *PROT: drop each date's worst game is too many; report by half instead
for half, sel in (("h1", lambda g: g[5:7] <= "22"), ("h2", lambda g: g[5:7] > "22")):
    gm = {g: x for g, x in placed_games("nba", {"PROT_FLOOR_YES"}).items() if sel(g)}
    out.append(test(gm, f"placed_nba_prot_{half}_dec21_22_vs_23_26"))

# Dabble
du = [json.loads(l) for l in open(REP + "/CLA-088_scripts/legs_u.jsonl")]
for lg in ("nba", "nhl", "nfl"):
    one = {}
    for r in du:
        if r.get("lg") != lg or r.get("hit") not in (0, 1) or not r.get("team") or r.get("date", "9") > "2026-12-26":
            continue
        one.setdefault((r["ev"], r["player"]), r)
    byg = collections.defaultdict(list)
    for r in one.values():
        byg[r["ev"]].append((r["team"], "over" if r.get("side") in ("more", "over", "higher") else "under", r["hit"]))
    out.append(test(byg, f"dabble_{lg}_dir"))
    out.append({"cell": f"dabble_{lg}_sides", "sides": dict(collections.Counter(r.get("side") for r in one.values()))})

json.dump(out, open(HERE + "/p2b_cluster2.json", "w"), indent=1)
for c in out:
    print(json.dumps(c))
print("families:", fams_seen)

"""CLA-803 (CLA-762 pass 3) A: team x direction miss coupling on NEW data and its time stability.

New data vs pass 2b: the CLA-781 tracker-universe panel (g781.jsonl, NBA and NHL player props, both sides,
Dec 3-26; pass 2b only tested tracker NHL points-NO). One leg per (game, player, direction): the rung whose
last pre-tip mid is closest to 0.90 within [0.75, 0.98]. Same-player pairs are excluded (a player's floor and
ceiling are opposite direction by construction). Calibration-free permutation null (misses shuffled within
game, M fixed), as pass 2b's p2b_cluster2.py, plus h1 (Dec 3-15) / h2 (Dec 16-26) and stat-pair splits.
Placed legs (pl762.jsonl) re-run by half for the walk-forward stability check.
Read-only: JSON/JSONL extracts only, no database.
"""
import json, math, os, random, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
sys.path.insert(0, REP + "/CLA-762_scripts")
from p2b_analysis_helpers import split_game, team_of  # noqa: E402

random.seed(803)
NREP = 3000
CATS = ("SS", "SO", "OT")
H1_END = "2026-12-15"


def cat(a, b):
    if a["team"] != b["team"]:
        return "OT"
    return "SS" if a["dir"] == b["dir"] else "SO"


def pair_list(rows, same_stat=None):
    out = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i], rows[j]
            if a["ent"] == b["ent"]:
                continue
            if same_stat is not None and (a["stat"] == b["stat"]) != same_stat:
                continue
            out.append((i, j, cat(a, b)))
    return out


def perm_test(games, label, same_stat=None):
    obs = collections.Counter(); mu = collections.Counter(); var = collections.Counter(); npairs = collections.Counter()
    ng = 0
    for g, rows in games.items():
        if len(rows) < 2:
            continue
        pl = pair_list(rows, same_stat)
        if not pl:
            continue
        ng += 1
        for _, _, c in pl:
            npairs[c] += 1
        y = [r["y"] for r in rows]
        M = sum(1 for v in y if v == 0)
        if M < 2:
            continue
        def cnt(missset):
            c = collections.Counter()
            for i, j, k in pl:
                if i in missset and j in missset:
                    c[k] += 1
            return c
        o = cnt({i for i, v in enumerate(y) if v == 0})
        for k in CATS:
            obs[k] += o[k]
        sims = {k: [] for k in CATS}
        idx = list(range(len(rows)))
        for _ in range(NREP):
            c = cnt(set(random.sample(idx, M)))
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


def tracker_games(sport, half=None):
    pick = {}
    for line in open(REP + "/CLA-781_scripts/g781.jsonl"):
        r = json.loads(line)
        if r["s"] != sport or not r["prop"] or r["y"] not in (0, 1) or r["m"] is None:
            continue
        if not (0.75 <= r["m"] <= 0.98) or r["d"] > "2026-12-26":
            continue
        if half == "h1" and r["d"] > H1_END or half == "h2" and r["d"] <= H1_END:
            continue
        parts = r["l"].split(":")[0].split("-")
        ent = parts[2]
        d = "over" if r["side"] == "yes" else "under"
        key = (r["g"], ent, d)
        if key not in pick or abs(r["m"] - 0.9) < abs(pick[key]["m"] - 0.9):
            pick[key] = {"g": r["g"], "ent": ent, "dir": d, "y": r["y"], "m": r["m"], "stat": r["mk"], "d": r["d"]}
    byg = collections.defaultdict(list)
    for v in pick.values():
        byg[v["g"]].append(v)
    games = {}
    for g, rows in byg.items():
        a, h = split_game(g, [r["ent"] for r in rows])
        keep = []
        for r in rows:
            t = team_of(r["ent"], a, h)
            if t:
                r["team"] = t
                keep.append(r)
        games[g] = keep
    return games


PROPF = {"PROT_FLOOR_YES", "PROP_CEILING_NO", "STD_PROP_YES"}


def placed_games(sport, half=None, fams=PROPF):
    pl = [json.loads(l) for l in open(REP + "/CLA-762_scripts/pl762.jsonl")]
    first = {}
    for r in sorted(pl, key=lambda r: r["tsu"]):
        first.setdefault(r["leg"], r)
    one = {}
    for r in first.values():
        if r["sp"] != sport or r["fam"] not in fams:
            continue
        if half == "h1" and r["d"] > H1_END or half == "h2" and r["d"] <= H1_END:
            continue
        d = "over" if r["side"] == "yes" else "under"
        one.setdefault((r["g"], r["e"], d), r)
    byg = collections.defaultdict(list)
    for r in one.values():
        byg[r["g"]].append(r)
    games = {}
    for g, rr in byg.items():
        a, h = split_game(g, [r["e"] for r in rr])
        keep = []
        for r in rr:
            t = team_of(r["e"], a, h)
            if t:
                # entity for same-player exclusion: strip trailing rung digits is not needed, e is the player code
                keep.append({"g": g, "ent": r["e"], "dir": "over" if r["side"] == "yes" else "under",
                             "y": r["y"], "m": r["p"], "stat": r["s"], "team": t, "d": r["d"]})
        games[g] = keep
    return games


if __name__ == "__main__":
    out = []
    for sp in ("nba", "nhl"):
        for half in (None, "h1", "h2"):
            g = tracker_games(sp, half)
            out.append(perm_test(g, f"tracker_{sp}_props_{half or 'all'}"))
            print(json.dumps(out[-1]), flush=True)
        g = tracker_games(sp)
        for ss in (True, False):
            out.append(perm_test(g, f"tracker_{sp}_props_{'same' if ss else 'diff'}_stat", same_stat=ss))
            print(json.dumps(out[-1]), flush=True)
        n = sum(len(v) for v in g.values())
        out.append({"cell": f"tracker_{sp}_panel", "legs": n, "games": len(g),
                    "dir": dict(collections.Counter(r["dir"] for v in g.values() for r in v)),
                    "hit": round(sum(r["y"] for v in g.values() for r in v) / n, 4),
                    "mid": round(sum(r["m"] for v in g.values() for r in v) / n, 4)})
        print(json.dumps(out[-1]), flush=True)
    for sp in ("nba", "nhl", "nfl"):
        for half in ("h1", "h2"):
            g = placed_games(sp, half)
            out.append(perm_test(g, f"placed_{sp}_props_{half}"))
            print(json.dumps(out[-1]), flush=True)
    json.dump(out, open(HERE + "/p3_coupling.json", "w"), indent=1)

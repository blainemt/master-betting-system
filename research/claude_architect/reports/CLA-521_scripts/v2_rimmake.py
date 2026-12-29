"""CLA-521 v2 (re-run, Dec 28 2026): verify F521-1 goldens and test Sora idea 1.

Sora idea 1: if low-block defences blow NBA assists NO ceilings, the channel should be
assisted makes (especially assisted rim makes) allowed, not blocks. Test whether an as-of
opponent "assists allowed" / "assisted rim makes allowed" feature explains the F521-1 lead
better than the opponent block rate `odbr`.

Inputs (derived JSONL only, no databases):
  CLA-521_scripts/nba_legs521b.jsonl   (Kalshi NBA legs Dec 3-25, with odbr/odn)
  CLA-067_scripts/pg.jsonl             (NBA play-by-play player-games, team rows)
Output: CLA-521_scripts/res_v2_rimmake.json
Run: python3 -I CLA-521_scripts/v2_rimmake.py  (from research/claude_architect/reports)
"""
import json, math, os, sys
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(BASE)
LEGS = os.path.join(BASE, "nba_legs521b.jsonl")
PG = os.path.join(REP, "CLA-067_scripts", "pg.jsonl")
OUT = os.path.join(BASE, "res_v2_rimmake.json")
HOLDOUT = "2026-12-27"
CUTS = (0.09567, 0.10540)
TRAIN_END = "2026-12-13"

def rows(p):
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)

legs = list(rows(LEGS))
assert max(l["d"] for l in legs) < HOLDOUT

# ---- team-game defence rows from play-by-play ---------------------------------------
games = [g for g in rows(PG) if g.get("date", "9") < HOLDOUT]
pg_dates = sorted(g["date"] for g in games)
tg = defaultdict(list)  # defence team -> list of (date, gid, dict of opponent output)
for g in games:
    if len(g.get("teams", [])) != 2:
        continue
    by_team = defaultdict(lambda: defaultdict(float))
    for p in g.get("players", []):
        t = p.get("t")
        for k in ("ast", "arim", "a3", "fgm", "fga", "rim", "pts", "uast", "pfgm", "min"):
            v = p.get(k)
            if isinstance(v, (int, float)):
                by_team[t][k] += v
    a, b = g["teams"][0]["a"], g["teams"][1]["a"]
    for dfn, off in ((a, b), (b, a)):
        o = by_team[off]
        tg[dfn].append((g["date"], g["id"], {
            "ast": o["ast"], "arim": o["arim"], "a3": o["a3"], "fgm": o["fgm"],
            "fga": o["fga"], "rim": o["rim"], "pts": o["pts"]}))

def asof(team, d, min_n=8):
    prior = [x for x in tg.get(team, []) if x[0] < d]
    n = len(prior)
    if n < min_n:
        return None
    s = defaultdict(float)
    for _, _, o in prior:
        for k, v in o.items():
            s[k] += v
    return {
        "n": n,
        "ast_pg": s["ast"] / n,                       # assists allowed per game
        "arim_pg": s["arim"] / n,                     # assisted rim makes allowed per game
        "ast_per_fgm": s["ast"] / s["fgm"] if s["fgm"] else None,  # assisted share allowed
        "fgm_pg": s["fgm"] / n,                       # makes allowed per game
        "rim_pg": s["rim"] / n,                       # rim attempts allowed per game
    }

# ---- helpers -----------------------------------------------------------------------
def cl(vals):
    """mean and game-clustered SE. vals: list of (gid, x)."""
    if not vals:
        return None, None, 0
    n = len(vals)
    m = sum(x for _, x in vals) / n
    cs = defaultdict(float)
    for g, x in vals:
        cs[g] += x - m
    se = math.sqrt(sum(v * v for v in cs.values())) / n
    return m, se, n

def gap(lo, hi):
    """T3 - T1 difference of clustered means (independent games assumed across terciles)."""
    m1, s1, n1 = cl(lo)
    m3, s3, n3 = cl(hi)
    if m1 is None or m3 is None:
        return None
    se = math.sqrt(s1 * s1 + s3 * s3)
    return {"t1": round(m1, 4), "t1_se": round(s1, 4), "n1": n1,
            "t3": round(m3, 4), "t3_se": round(s3, 4), "n3": n3,
            "gap": round(m3 - m1, 4), "z": round((m3 - m1) / se, 2) if se else None}

def terc(x, cuts):
    return 1 if x < cuts[0] else (2 if x < cuts[1] else 3)

def qcuts(xs):
    xs = sorted(xs)
    return (xs[len(xs) // 3], xs[2 * len(xs) // 3])

def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)

res = {"pg_date_min": pg_dates[0], "pg_date_max": pg_dates[-1], "pg_games": len(games),
       "legs_date_min": min(l["d"] for l in legs), "legs_date_max": max(l["d"] for l in legs)}

# ---- 1. verify F521-1 goldens ---------------------------------------------------------
band = [l for l in legs if l["market"] == "player_assists" and l["side"] == "no"
        and l["mid"] >= 0.90 and (l.get("odn") or 0) >= 8 and l.get("odbr") is not None]
for l in band:
    l["bt"] = terc(l["odbr"], CUTS)
gold = {}
for t in (1, 2, 3):
    s = [l for l in band if l["bt"] == t]
    gold[t] = {"n": len(s), "hit": round(sum(l["hit"] for l in s) / len(s), 4),
               "mid": round(sum(l["mid"] for l in s) / len(s), 4),
               "games": len({l["gid"] for l in s})}
res["verify_golden"] = gold
res["verify_gap_dbr"] = gap([(l["gid"], l["hit"] - l["mid"]) for l in band if l["bt"] == 1],
                            [(l["gid"], l["hit"] - l["mid"]) for l in band if l["bt"] == 3])

# ---- 2. join as-of opponent assisted-make features ---------------------------------
for l in band:
    l["af"] = asof(l["op"], l["d"])
joined = [l for l in band if l["af"] is not None]
res["joined_n"] = len(joined)
res["unjoined_ops"] = sorted({l["op"] for l in band if l["af"] is None})
train = [l for l in joined if l["d"] <= TRAIN_END]
test = [l for l in joined if l["d"] > TRAIN_END]

feats = ["ast_pg", "arim_pg", "ast_per_fgm", "fgm_pg", "rim_pg"]
res["corr_with_odbr"] = {f: round(corr([l["odbr"] for l in joined], [l["af"][f] for l in joined]), 3)
                         for f in feats}
# Expected sign: MORE assists/makes allowed -> more assists -> NO hits LESS.
# So "high allowed" tercile (T3) should show negative hit-mid; gap(T3-T1) < 0 is the hypothesis.
per_feat = {}
for f in feats:
    cuts = qcuts([l["af"][f] for l in train])
    out = {"cuts_train": [round(c, 4) for c in cuts]}
    for name, s in (("full", joined), ("train", train), ("test", test)):
        lo = [(l["gid"], l["hit"] - l["mid"]) for l in s if terc(l["af"][f], cuts) == 1]
        hi = [(l["gid"], l["hit"] - l["mid"]) for l in s if terc(l["af"][f], cuts) == 3]
        out[name] = gap(lo, hi)
    per_feat[f] = out
res["assists_no90_by_feature"] = per_feat

# ---- 3. does odbr survive inside assists-allowed terciles (and vice versa)? ---------
def double_sort(primary_fn, strat_fn, s):
    out = {}
    for k in (1, 2, 3):
        sub = [l for l in s if strat_fn(l) == k]
        lo = [(l["gid"], l["hit"] - l["mid"]) for l in sub if primary_fn(l) == 1]
        hi = [(l["gid"], l["hit"] - l["mid"]) for l in sub if primary_fn(l) == 3]
        out["strat_T%d" % k] = gap(lo, hi)
    return out

ac = qcuts([l["af"]["ast_pg"] for l in train])
rc = qcuts([l["af"]["arim_pg"] for l in train])
res["dbr_within_astpg"] = double_sort(lambda l: terc(l["odbr"], CUTS),
                                      lambda l: terc(l["af"]["ast_pg"], ac), joined)
res["astpg_within_dbr"] = double_sort(lambda l: terc(l["af"]["ast_pg"], ac),
                                      lambda l: terc(l["odbr"], CUTS), joined)
res["dbr_within_arimpg"] = double_sort(lambda l: terc(l["odbr"], CUTS),
                                       lambda l: terc(l["af"]["arim_pg"], rc), joined)

# ---- 4. walk-forward Brier: shift learned on train, scored on test -------------------
def wf(feature_tercile):
    shift = {}
    for k in (1, 2, 3):
        s = [l for l in train if feature_tercile(l) == k]
        shift[k] = sum(l["hit"] - l["mid"] for l in s) / len(s) if s else 0.0
    diffs = []
    for l in test:
        p0 = l["mid"]
        p1 = min(0.995, max(0.005, p0 + shift[feature_tercile(l)]))
        diffs.append((l["gid"], (p1 - l["hit"]) ** 2 - (p0 - l["hit"]) ** 2))
    m, se, n = cl(diffs)
    return {"shift": {k: round(v, 4) for k, v in shift.items()}, "dBrier": round(m, 5),
            "se": round(se, 5), "z": round(m / se, 2) if se else None, "n_test": n}

res["wf_brier"] = {
    "odbr": wf(lambda l: terc(l["odbr"], CUTS)),
    "ast_pg": wf(lambda l: terc(l["af"]["ast_pg"], ac)),
    "arim_pg": wf(lambda l: terc(l["af"]["arim_pg"], rc)),
}

# ---- 5. game-level placebo: permute opponent tercile labels across games -------------
import random
random.seed(521)
g_lab = {}
for l in band:
    g_lab.setdefault((l["gid"], l["op"]), l["bt"])
keys = list(g_lab)
obs = res["verify_gap_dbr"]["gap"]
cnt, R = 0, 2000
for _ in range(R):
    labs = [g_lab[k] for k in keys]
    random.shuffle(labs)
    m = dict(zip(keys, labs))
    lo = [l["hit"] - l["mid"] for l in band if m[(l["gid"], l["op"])] == 1]
    hi = [l["hit"] - l["mid"] for l in band if m[(l["gid"], l["op"])] == 3]
    if lo and hi and (sum(hi) / len(hi) - sum(lo) / len(lo)) >= obs:
        cnt += 1
res["permutation_dbr_gap"] = {"observed": obs, "reps": R, "p_one_sided": round((cnt + 1) / (R + 1), 4)}

with open(OUT, "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps(res, indent=1))

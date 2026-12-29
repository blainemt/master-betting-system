#!/usr/bin/env python3
"""CLA-333 rule tests: referee crew whistle rate -> leg-selection rules.

Read-only on JSONL extracts written by earlier briefs (no database, no network).
Run:  python3 -B analyze.py > out_analyze.txt
"""
import json
import math
import re
import sys
import collections

sys.dont_write_bytecode = True
R = "/workspace/master-betting/research/claude_architect/reports"
ROOT = "/workspace/master-betting"
HOLDOUT_FROM = "2026-12-27"          # results on or after this date are never read


def jl(p):
    out = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def nz(s):
    return re.sub("[^a-z]", "", (s or "").lower())


def logit(p):
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


def bucket(z):
    if z is None:
        return None
    if z >= 1:
        return "HIGH"
    if z <= -1:
        return "LOW"
    return "MID"


def cell(rows, pkey="mid"):
    """hit rate vs reference probability with game-clustered SE."""
    n = len(rows)
    if n == 0:
        return None
    by = collections.defaultdict(float)
    for r in rows:
        by[r["gid"]] += r["hit"] - r[pkey]
    hit = sum(r["hit"] for r in rows) / n
    ref = sum(r[pkey] for r in rows) / n
    ask = sum(r["ask"] for r in rows) / n
    se = math.sqrt(sum(v * v for v in by.values())) / n
    brier = sum((r["hit"] - r[pkey]) ** 2 for r in rows) / n
    return {"n": n, "games": len(by), "hit": round(100 * hit, 1), "ref": round(100 * ref, 1),
            "ask": round(100 * ask, 1), "diff_pp": round(100 * (hit - ref), 1),
            "se_pp": round(100 * se, 1), "z": round((hit - ref) / se, 2) if se > 0 else None,
            "brier": round(brier, 5)}


def fit_offset(rows, xkey="x", pkey="mid"):
    """one-parameter offset-logit slope, Newton, game-clustered sandwich SE."""
    b = 0.0
    for _ in range(30):
        g = h = 0.0
        for r in rows:
            p = sig(logit(r[pkey]) + b * r[xkey])
            g += r[xkey] * (r["hit"] - p)
            h += r[xkey] ** 2 * p * (1 - p)
        if h <= 0:
            return None
        step = g / h
        b += step
        if abs(step) < 1e-9:
            break
    by = collections.defaultdict(float)
    h = 0.0
    for r in rows:
        p = sig(logit(r[pkey]) + b * r[xkey])
        by[r["gid"]] += r[xkey] * (r["hit"] - p)
        h += r[xkey] ** 2 * p * (1 - p)
    se = math.sqrt(sum(v * v for v in by.values())) / h
    return {"b": round(b, 4), "se": round(se, 4), "z": round(b / se, 2) if se > 0 else None, "n": len(rows),
            "games": len(by)}


def show(title, obj):
    print("\n### " + title)
    if isinstance(obj, list):
        for o in obj:
            print(json.dumps(o))
    else:
        print(json.dumps(obj, indent=1))


# ------------------------------------------------------------------ inputs
crew = [r for r in jl(R + "/CLA-238_scripts/crew_nba.jsonl") if r.get("kind") is None]
G = {r["gid"]: r for r in crew}
pre = {r["event_id"]: r for r in jl(R + "/CLA-238_scripts/shadow_crew_games_dec2026.jsonl")
       if r["sport"] == "NBA" and r.get("usable_prebet")}
legs_raw = jl(R + "/CLA-148_scripts/nba_legs_crew.jsonl")

# as-of player features from box lines (strictly earlier dates)
pg = sorted(jl(R + "/CLA-067_scripts/pg.jsonl"), key=lambda g: g["date"])
acc = collections.defaultdict(lambda: {"g": 0, "min": 0.0, "fta": 0.0, "pf": 0.0, "pts": 0.0})
feat = {}
game_box = {}
by_date = collections.defaultdict(list)
for g in pg:
    by_date[g["date"]].append(g)
for d in sorted(by_date):
    for g in by_date[d]:
        fta = pf = 0
        for p in g.get("players", []):
            k = nz(p.get("n"))
            a = acc[k]
            if a["g"] >= 5 and a["min"] > 0:
                feat[(g["id"], k)] = {"fta36": 36 * a["fta"] / a["min"], "pf36": 36 * a["pf"] / a["min"],
                                      "fta_pg": a["fta"] / a["g"], "pts_pg": a["pts"] / a["g"], "g": a["g"]}
            fta += p.get("fta") or 0
            pf += p.get("pf") or 0
        game_box[g["id"]] = {"fta": fta, "pf": pf}
    for g in by_date[d]:
        for p in g.get("players", []):
            if (p.get("min") or 0) > 0:
                a = acc[nz(p.get("n"))]
                a["g"] += 1
                a["min"] += p.get("min") or 0
                a["fta"] += p.get("fta") or 0
                a["pf"] += p.get("pf") or 0
                a["pts"] += p.get("pts") or 0

legs = []
for l in legs_raw:
    if l["dt"] >= HOLDOUT_FROM:
        continue
    g = G.get(l["gid"])
    if g is None or g.get("zw") is None or (g.get("nmin") or 0) < 10:
        continue
    if l.get("ask") is None or l.get("bid") is None or l["bid"] <= 0:
        continue
    if l["ask"] - l["bid"] >= 0.05 - 1e-9:
        continue
    mid = (l["ask"] + l["bid"]) / 2
    f = feat.get((l["gid"], nz(l["player"])))
    r = {"gid": l["gid"], "dt": l["dt"], "mk": l["mk"], "side": l["side"], "thr": l["thr"], "ask": l["ask"],
         "bid": l["bid"], "mid": mid, "hit": l["hit"], "player": nz(l["player"]), "z": g["zw"], "zf": g["zf"],
         "zpre": (pre[l["gid"]]["cw_z"] if l["gid"] in pre else None),
         "fta36": f["fta36"] if f else None, "pf36": f["pf36"] if f else None}
    r["b"] = bucket(r["z"])
    legs.append(r)

show("A0 panel", {"legs_in": len(legs_raw), "legs_kept": len(legs), "games": len({r["gid"] for r in legs}),
                  "dates": [min(r["dt"] for r in legs), max(r["dt"] for r in legs)],
                  "with_pregame_crew": sum(1 for r in legs if r["zpre"] is not None),
                  "bucket_games": dict(collections.Counter(bucket(G[g]["zw"]) for g in {r["gid"] for r in legs}))})

# ------------------------------------------------------------------ A1 class x bucket
out = []
for band, lo, hi in (("96+", 0.96, 1.01), ("90-96", 0.90, 0.96), ("75-90", 0.75, 0.90)):
    for mk in ("points", "rebounds", "assists", "threes"):
        for side in ("yes", "no"):
            for b in ("HIGH", "MID", "LOW"):
                rows = [r for r in legs if lo <= r["mid"] < hi and r["mk"] == mk and r["side"] == side and r["b"] == b]
                c = cell(rows)
                if c and c["n"] >= 25:
                    out.append(dict({"band": band, "mk": mk, "side": side, "bucket": b}, **c))
show("A1 class x crew bucket (ref = mid, game-clustered SE)", out)
show("A1b markets present", dict(collections.Counter(r["mk"] + "|" + r["side"] for r in legs)))

# ------------------------------------------------------------------ A2 slopes
out = []
for band, lo in (("90+", 0.90), ("75+", 0.75)):
    for mk in ("points", "rebounds", "assists", "threes"):
        for side in ("yes", "no"):
            rows = [dict(r, x=r["z"]) for r in legs if r["mid"] >= lo and r["mk"] == mk and r["side"] == side]
            if len(rows) >= 150:
                f = fit_offset(rows)
                out.append(dict({"band": band, "mk": mk, "side": side}, **f))
    rows = [dict(r, x=r["z"] * (1 if r["side"] == "yes" else -1)) for r in legs if r["mid"] >= lo and r["mk"] == "points"]
    out.append(dict({"band": band, "mk": "points", "side": "signed"}, **fit_offset(rows)))
    rows = [dict(r, x=r["z"]) for r in legs if r["mid"] >= lo and r["side"] == "yes"]
    out.append(dict({"band": band, "mk": "ALL", "side": "yes"}, **fit_offset(rows)))
show("A2 offset-logit slope per crew z (logodds per z)", out)

# ------------------------------------------------------------------ A3 walk-forward
dates = sorted({r["dt"] for r in legs})
nb = 4
blocks = [dates[i * len(dates) // nb:(i + 1) * len(dates) // nb] for i in range(nb)]
out = []
for name, sel, xf in (
        ("points signed 90+", lambda r: r["mid"] >= 0.90 and r["mk"] == "points",
         lambda r: r["z"] * (1 if r["side"] == "yes" else -1)),
        ("all YES floors 90+", lambda r: r["mid"] >= 0.90 and r["side"] == "yes", lambda r: r["z"]),
        ("points YES 75+", lambda r: r["mid"] >= 0.75 and r["side"] == "yes" and r["mk"] == "points", lambda r: r["z"]),
        ("assists YES 75+", lambda r: r["mid"] >= 0.75 and r["side"] == "yes" and r["mk"] == "assists", lambda r: r["z"]),
        ("rebounds YES 75+", lambda r: r["mid"] >= 0.75 and r["side"] == "yes" and r["mk"] == "rebounds", lambda r: r["z"]),
        ("all YES 75+", lambda r: r["mid"] >= 0.75 and r["side"] == "yes", lambda r: r["z"])):
    tot = {"n": 0, "b_mid": 0.0, "b_adj": 0.0, "ll_mid": 0.0, "ll_adj": 0.0}
    folds = []
    for k in range(1, nb):
        tr = [dict(r, x=xf(r)) for r in legs if sel(r) and r["dt"] < blocks[k][0]]
        te = [dict(r, x=xf(r)) for r in legs if sel(r) and r["dt"] in blocks[k]]
        if len(tr) < 100 or not te:
            continue
        f = fit_offset(tr)
        bm = ba = 0.0
        for r in te:
            p0 = min(max(r["mid"], 0.01), 0.99)
            p1 = sig(logit(r["mid"]) + f["b"] * r["x"])
            bm += (r["hit"] - p0) ** 2
            ba += (r["hit"] - p1) ** 2
            tot["ll_mid"] -= math.log(p0 if r["hit"] else 1 - p0)
            tot["ll_adj"] -= math.log(p1 if r["hit"] else 1 - p1)
        tot["n"] += len(te)
        tot["b_mid"] += bm
        tot["b_adj"] += ba
        folds.append({"test_from": blocks[k][0], "test_to": blocks[k][-1], "n_train": len(tr), "n_test": len(te),
                      "b": f["b"], "brier_mid": round(bm / len(te), 5), "brier_adj": round(ba / len(te), 5)})
    if tot["n"] == 0:
        out.append({"set": name, "n_test": 0, "note": "under 100 training legs in every fold"})
        continue
    out.append({"set": name, "n_test": tot["n"], "brier_mid": round(tot["b_mid"] / tot["n"], 5),
                "brier_adj": round(tot["b_adj"] / tot["n"], 5),
                "logloss_mid": round(tot["ll_mid"] / tot["n"], 5), "logloss_adj": round(tot["ll_adj"] / tot["n"], 5),
                "folds_better": sum(1 for f in folds if f["brier_adj"] < f["brier_mid"]), "folds": folds})
show("A3 walk-forward (expanding, 4 date blocks)", out)

# ------------------------------------------------------------------ A4 candidate rule cells
FT_DEP = 6.0      # prior FTA per 36
FOUL_PRONE = 4.0  # prior PF per 36
rules = {
    "V1 points YES x LOW crew": lambda r: r["mk"] == "points" and r["side"] == "yes" and r["b"] == "LOW",
    "I1 points YES x HIGH crew": lambda r: r["mk"] == "points" and r["side"] == "yes" and r["b"] == "HIGH",
    "V2 any YES x foul-prone x HIGH": lambda r: r["side"] == "yes" and r["b"] == "HIGH" and (r["pf36"] or 0) >= FOUL_PRONE,
    "V2c any YES x foul-prone x not HIGH": lambda r: r["side"] == "yes" and r["b"] != "HIGH" and (r["pf36"] or 0) >= FOUL_PRONE,
    "V3 points YES x FT-dependent x LOW": lambda r: r["mk"] == "points" and r["side"] == "yes" and r["b"] == "LOW" and (r["fta36"] or 0) >= FT_DEP,
    "I2 points YES x FT-dependent x HIGH": lambda r: r["mk"] == "points" and r["side"] == "yes" and r["b"] == "HIGH" and (r["fta36"] or 0) >= FT_DEP,
    "C3 points YES x FT-dependent x MID": lambda r: r["mk"] == "points" and r["side"] == "yes" and r["b"] == "MID" and (r["fta36"] or 0) >= FT_DEP,
    "V4 non-points YES x HIGH": lambda r: r["mk"] != "points" and r["side"] == "yes" and r["b"] == "HIGH",
    "V5 non-points YES x LOW": lambda r: r["mk"] != "points" and r["side"] == "yes" and r["b"] == "LOW",
    "ALL YES x HIGH": lambda r: r["side"] == "yes" and r["b"] == "HIGH",
    "ALL YES x MID": lambda r: r["side"] == "yes" and r["b"] == "MID",
    "ALL YES x LOW": lambda r: r["side"] == "yes" and r["b"] == "LOW",
}
out = []
mid_date = dates[len(dates) // 2]
for band, lo in (("90+", 0.90), ("96+", 0.96)):
    for name, fn in rules.items():
        rows = [r for r in legs if r["mid"] >= lo and fn(r)]
        c = cell(rows)
        if not c:
            out.append({"band": band, "rule": name, "n": 0})
            continue
        h1 = cell([r for r in rows if r["dt"] < mid_date])
        h2 = cell([r for r in rows if r["dt"] >= mid_date])
        pr = cell([r for r in rows if r["zpre"] is not None and bucket(r["zpre"]) == r["b"]])
        out.append(dict({"band": band, "rule": name}, **c,
                        first_half=(None if not h1 else [h1["n"], h1["games"], h1["diff_pp"]]),
                        second_half=(None if not h2 else [h2["n"], h2["games"], h2["diff_pp"]]),
                        pregame_only=(None if not pr else [pr["n"], pr["games"], pr["hit"], pr["diff_pp"], pr["se_pp"]])))
show("A4 candidate rule cells (split date %s)" % mid_date, out)

# ------------------------------------------------------------------ A5 same-game dispersion of floor misses
best = {}
for r in legs:
    if r["side"] == "yes" and r["mid"] >= 0.90:
        k = (r["gid"], r["player"], r["mk"])
        if k not in best or r["mid"] > best[k]["mid"]:
            best[k] = r
out = []
for b in ("HIGH", "MID", "LOW"):
    rows = [r for r in best.values() if r["b"] == b]
    by = collections.defaultdict(list)
    for r in rows:
        by[r["gid"]].append(r)
    num = sum(sum(x["hit"] - x["mid"] for x in v) ** 2 for v in by.values())
    den = sum(x["mid"] * (1 - x["mid"]) for x in rows)
    miss = [sum(1 - x["hit"] for x in v) for v in by.values()]
    out.append({"bucket": b, "legs": len(rows), "games": len(by), "hit": round(100 * sum(x["hit"] for x in rows) / max(1, len(rows)), 1),
                "mid": round(100 * sum(x["mid"] for x in rows) / max(1, len(rows)), 1),
                "dispersion_ratio": round(num / den, 2) if den else None,
                "games_2plus_misses": sum(1 for m in miss if m >= 2), "max_misses": max(miss) if miss else None,
                "legs_per_game": round(len(rows) / max(1, len(by)), 1)})
show("A5 one floor per player-market, 90c+ YES: game-level dispersion vs independent", out)

# ------------------------------------------------------------------ A6 placed tickets
K2E = {"NYK": "NY", "GSW": "GS", "SAS": "SA", "NOP": "NO", "UTA": "UTAH", "WAS": "WSH"}
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
teams = {r["h"] for r in crew if r["s"] == 2026} | {r["a"] for r in crew if r["s"] == 2026}
idx = {(r["d"], r["a"], r["h"]): r["gid"] for r in crew if r["s"] == 2026}


def gid_from_ticker(t):
    m = re.match(r"^[A-Z0-9]+-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)-", t or "")
    if not m:
        return None
    d = "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3))
    rest = m.group(4)
    for i in range(2, len(rest) - 1):
        a, h = rest[:i], rest[i:]
        a, h = K2E.get(a, a), K2E.get(h, h)
        if a in teams and h in teams and (d, a, h) in idx:
            return idx[(d, a, h)]
    return None


tl = [r for r in jl(ROOT + "/research/loss_autopsy/legs_all.jsonl")
      if r.get("sport") == "nba" and (r.get("slate_date") or "") < HOLDOUT_FROM]
uniq = {}
tick = collections.defaultdict(list)
nomatch = 0
for r in tl:
    gid = gid_from_ticker(r.get("ticker"))
    if gid is None or G[gid].get("zw") is None or (G[gid].get("nmin") or 0) < 10:
        nomatch += 1
        continue
    if r.get("result") not in ("hit", "miss"):
        continue
    row = {"gid": gid, "hit": 1 if r["result"] == "hit" else 0, "ask": r.get("ask") or 0, "mid": r.get("ask") or 0,
           "side": r.get("side"), "market": r.get("market"), "b": bucket(G[gid]["zw"]), "combo": r.get("combo"),
           "prot": "PROT" in (r.get("market") or "")}
    uniq[(r["ticker"], r["side"])] = row
    tick[r["combo"]].append(row)
out = []
for b in ("HIGH", "MID", "LOW"):
    for grp, fn in (("points YES", lambda x: x["side"] == "yes" and "PTS" in x["market"]),
                    ("other YES", lambda x: x["side"] == "yes" and "PTS" not in x["market"]),
                    ("NO legs", lambda x: x["side"] == "no")):
        rows = [x for x in uniq.values() if x["b"] == b and fn(x) and x["ask"] > 0]
        c = cell(rows)
        if c:
            out.append(dict({"bucket": b, "group": grp}, n=c["n"], games=c["games"], hit=c["hit"], ask=c["ask"],
                            diff_vs_ask_pp=c["diff_pp"], se_pp=c["se_pp"]))
show("A6 placed NBA ticket legs Dec 1-25, unique legs (ref = ask); unmatched ticket-legs %d of %d" % (nomatch, len(tl)), out)
per = []
for c, rows in tick.items():
    cnt = collections.Counter(x["gid"] for x in rows)
    per.append({"legs": len(rows), "max_game": max(cnt.values()), "games": len(cnt),
                "ext": sum(1 for x in rows if x["b"] != "MID"), "low_pts_yes": sum(1 for x in rows if x["b"] == "LOW" and x["side"] == "yes" and "PTS" in x["market"])})
show("A6b tickets with NBA legs", {"tickets": len(per),
                                   "mean_nba_legs": round(sum(p["legs"] for p in per) / max(1, len(per)), 2),
                                   "tickets_3plus_legs_one_game": sum(1 for p in per if p["max_game"] >= 3),
                                   "tickets_4plus_legs_one_game": sum(1 for p in per if p["max_game"] >= 4),
                                   "max_legs_one_game": max(p["max_game"] for p in per) if per else None,
                                   "tickets_with_leg_in_extreme_crew_game": sum(1 for p in per if p["ext"] > 0),
                                   "share_of_legs_in_extreme_crew_games": round(sum(p["ext"] for p in per) / max(1, sum(p["legs"] for p in per)), 3)})

# ------------------------------------------------------------------ B NHL tail totals by as-of crew z
nh = sorted(jl(R + "/CLA-148_scripts/nhl_crew.jsonl"), key=lambda r: (r["d"], r["gid"]))
hist = collections.defaultdict(list)
rows = []
bydate = collections.defaultdict(list)
for r in nh:
    bydate[(r["s"], r["d"])].append(r)
for (s, d) in sorted(bydate):
    cur = hist[s]
    prev = hist.get(s - 1, [])
    base = cur if len(cur) >= 50 else prev
    if len(base) >= 50:
        mu = sum(base) / len(base)
        sd = math.sqrt(sum((v - mu) ** 2 for v in base) / len(base))
        for r in bydate[(s, d)]:
            if (r.get("nmin") or 0) >= 10 and sd > 0 and r["d"] < HOLDOUT_FROM:
                rows.append(dict(r, z=(r["cw"] - mu) / sd))
    for r in bydate[(s, d)]:
        if (r.get("nmin") or 0) >= 10:
            hist[s].append(r["cw"])
out = []
for label, fn in (("all seasons", lambda r: True), ("2026-27", lambda r: r["s"] == 2026), ("2023-25", lambda r: r["s"] < 2026)):
    for b in ("HIGH", "MID", "LOW"):
        rr = [r for r in rows if fn(r) and bucket(r["z"]) == b]
        n = len(rr)
        if not n:
            continue
        p10 = sum(1 for r in rr if r["t"] >= 10) / n
        out.append({"set": label, "bucket": b, "n": n, "no_over_9.5_hit": round(100 * (1 - p10), 1),
                    "se_pp": round(100 * math.sqrt(p10 * (1 - p10) / n), 1),
                    "p_total_ge9": round(100 * sum(1 for r in rr if r["t"] >= 9) / n, 1),
                    "p_total_ge8": round(100 * sum(1 for r in rr if r["t"] >= 8) / n, 1),
                    "p_total_le3": round(100 * sum(1 for r in rr if r["t"] <= 3) / n, 1),
                    "mean_goals": round(sum(r["t"] for r in rr) / n, 2), "mean_whistles": round(sum(r["w"] for r in rr) / n, 2)})
show("B1 NHL games by as-of crew whistle z (centred on prior same-season games)", out)

# ------------------------------------------------------------------ C NBA tail totals vs close by crew z
ou = {r["id"]: r for r in jl(R + "/CLA-078_scripts/nba_2027_ou.jsonl") if r["d"] < HOLDOUT_FROM and r.get("ou") and r.get("sc")}
out = []
for zk in ("zw", "zt"):
    for b in ("HIGH", "MID", "LOW"):
        rr = []
        for gid, o in ou.items():
            g = G.get(gid)
            if g and g.get(zk) is not None and (g.get("nmin") or 0) >= 10 and bucket(g[zk]) == b:
                rr.append(sum(o["sc"]) - o["ou"])
        n = len(rr)
        if n:
            mu = sum(rr) / n
            sd = math.sqrt(sum((v - mu) ** 2 for v in rr) / n)
            out.append({"index": zk, "bucket": b, "n": n, "mean_total_minus_close": round(mu, 2), "se": round(sd / math.sqrt(n), 2),
                        "p_ge_plus15": round(100 * sum(1 for v in rr if v >= 15) / n, 1),
                        "p_ge_plus20": round(100 * sum(1 for v in rr if v >= 20) / n, 1),
                        "p_le_minus15": round(100 * sum(1 for v in rr if v <= -15) / n, 1),
                        "p_le_minus20": round(100 * sum(1 for v in rr if v <= -20) / n, 1)})
show("C1 NBA 2026-27 total minus closing total by as-of crew z (zw whistle, zt points)", out)
out = []
for b in ("HIGH", "MID", "LOW"):
    rr = [g["et"] for g in crew if g.get("zw") is not None and (g.get("nmin") or 0) >= 10 and bucket(g["zw"]) == b and g["d"] < HOLDOUT_FROM]
    n = len(rr)
    mu = sum(rr) / n
    sd = math.sqrt(sum((v - mu) ** 2 for v in rr) / n)
    out.append({"bucket": b, "n": n, "mean_total_minus_league_asof": round(mu, 2), "se": round(sd / math.sqrt(n), 2),
                "p_ge_plus25": round(100 * sum(1 for v in rr if v >= 25) / n, 1),
                "p_le_minus25": round(100 * sum(1 for v in rr if v <= -25) / n, 1)})
show("C2 NBA 2023-24 to Dec 25 2026, total minus as-of league mean by crew whistle z (no closing line)", out)

# ------------------------------------------------------------------ D Dabble NBA legs
dl = [r for r in jl(R + "/CLA-055_scripts/legs_graded.jsonl") if r.get("league") == "nba" and r["date"] < HOLDOUT_FROM]
out = []
cnt = 0
for b in ("HIGH", "MID", "LOW"):
    for grp, fn in (("points more", lambda r: r["stat"] == "points" and r["side"] == "more"),
                    ("points less", lambda r: r["stat"] == "points" and r["side"] == "less"),
                    ("all more", lambda r: r["side"] == "more"), ("all less", lambda r: r["side"] == "less")):
        rr = []
        for r in dl:
            g = G.get(str(r.get("event_id")))
            if g and g.get("zw") is not None and (g.get("nmin") or 0) >= 10 and bucket(g["zw"]) == b and fn(r) and r.get("hit") in (0, 1):
                rr.append({"gid": g["gid"], "hit": r["hit"], "mid": r.get("p") or 0.5, "ask": r.get("p") or 0.5})
        c = cell(rr)
        if c:
            out.append(dict({"bucket": b, "group": grp}, n=c["n"], games=c["games"], hit=c["hit"], model_p=c["ref"], diff_pp=c["diff_pp"], se_pp=c["se_pp"]))
show("D1 Dabble NBA slip legs Nov 28-Dec 11 by crew bucket (ref = slip model p); nba legs %d" % len(dl), out)

# ------------------------------------------------------------------ E mechanism size
xs, yf, yp = [], [], []
for gid, bx in game_box.items():
    g = G.get(gid)
    if g and g.get("zw") is not None and (g.get("nmin") or 0) >= 10:
        xs.append((g["zw"], g["zf"], bx["fta"], bx["pf"]))


def slope(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    res = [c - my - b * (a - mx) for a, c in zip(x, y)]
    se = math.sqrt(sum(e * e for e in res) / (n - 2) / sxx)
    return {"n": n, "slope": round(b, 3), "se": round(se, 3), "mean_y": round(my, 2)}


E = {"game_fta_on_whistle_z": slope([a[0] for a in xs], [a[2] for a in xs]),
     "game_fta_on_ft_z": slope([a[1] for a in xs], [a[2] for a in xs]),
     "game_pf_on_whistle_z": slope([a[0] for a in xs], [a[3] for a in xs])}
px, pfta, ppts = [], [], []
for g in pg:
    cg = G.get(g["id"])
    if not cg or cg.get("zw") is None or (cg.get("nmin") or 0) < 10:
        continue
    for p in g.get("players", []):
        f = feat.get((g["id"], nz(p.get("n"))))
        if f and f["fta36"] >= FT_DEP and (p.get("min") or 0) >= 20:
            px.append(cg["zw"])
            pfta.append((p.get("fta") or 0) - f["fta_pg"])
            ppts.append((p.get("pts") or 0) - f["pts_pg"])
E["ft_dependent_player_fta_resid_on_whistle_z"] = slope(px, pfta)
E["ft_dependent_player_points_resid_on_whistle_z"] = slope(px, ppts)
show("E mechanism size, 2026-27 (per crew whistle z)", E)

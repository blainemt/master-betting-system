"""CLA-435 s04: universe check and walk-forward on the CLA-090 tracker legs (Dec 3-25, pregame quotes).

Price = last pregame mid `lm` (memory: the mid is the leg probability); legs with la - lm > 0.0251
(quote wider than 5c) are dropped; lm >= 0.80 kept.  Crew z joined by ESPN gid.
Walk-forward: for each test date D (from the 4th date on), fit ONE pooled signed logit offset
b (logit p = logit(mid) + b * s * z) on all earlier dates, score date D.  Compare Brier vs the mid.
Also fit per-family b (NBA ceilings, NBA floors, NHL ceilings, NCAAB totals NO / YES).
"""
import json, math, collections

R = "research/claude_architect/reports/"
S = R + "CLA-435_scripts/"
T3 = 0.4307


def jl(p):
    return [json.loads(l) for l in open(R + p) if l.strip()]


nba_pre = {str(r["event_id"]): r for r in jl("CLA-238_scripts/shadow_crew_games_dec2026.jsonl") if r.get("sport") == "NBA"}
for r in jl("CLA-238_scripts/shadow_crew_games_2026-12-26.jsonl"):
    nba_pre.setdefault(str(r["event_id"]), r)
nba_post = {str(r["gid"]): r for r in jl("CLA-238_scripts/crew_nba.jsonl") if r.get("gid")}
nc_post = {str(r["gid"]): r for r in jl("CLA-238_scripts/crew_ncaab.jsonl") if r.get("gid")}
nhl_pre = {str(r["event_id"]): r for r in jl("CLA-246_scripts/shadow_ref_games_dec2026.jsonl")}


def z_of(sp, gid):
    if sp == "nba":
        p = nba_pre.get(gid)
        if p and p.get("rated") and p.get("usable_prebet") and p.get("cw_z") is not None:
            return p["cw_z"], "pre"
        q = nba_post.get(gid)
        if q and q.get("zw") is not None:
            return q["zw"], "post"
    if sp == "ncaab":
        q = nc_post.get(gid)
        if q and q.get("zw") is not None:
            return q["zw"], "post"
    if sp == "nhl":
        p = nhl_pre.get(gid)
        if p and p.get("status") == "RATED" and p.get("ref_z") is not None:
            return p["ref_z"], "pre"
    return None, None


placed = set()
for l in open(S + "legs435.jsonl"):
    r = json.loads(l)
    placed.add(r["tk"] + "|" + r["sd"])

rows = []
for r in jl("CLA-090_scripts/legs_fl.jsonl"):
    if r.get("hit") not in (0, 1) or r.get("lm") is None or r.get("la") is None:
        continue
    if (r.get("tip") or "") >= "2026-12-27":
        continue
    if r["la"] - r["lm"] > 0.0251 or r["lm"] < 0.80 or r["lm"] >= 0.995:
        continue
    m, sd = r["m"], r["sd"]
    if m.startswith("player_"):
        fam, s = ("floor_yes", 1) if sd == "yes" else ("ceiling_no", -1)
    elif m == "total":
        fam, s = ("total_yes", 1) if sd == "yes" else ("total_no", -1)
    else:
        fam, s = (m + "_" + sd, 0)
    z, zs = z_of(r["s"], str(r["gid"]))
    rows.append({"sp": r["s"], "m": m, "fam": fam, "s": s, "z": z, "zs": zs, "p": r["lm"], "a": r["la"],
                 "y": r["hit"], "g": str(r["gid"]), "d": r["tip"][:10], "placed": (r["tk"] + "|" + sd) in placed})
print("tracker legs kept", len(rows), "with z", sum(1 for r in rows if r["z"] is not None))
print(collections.Counter((r["sp"], r["fam"], r["zs"]) for r in rows).most_common(30))


def cell(rr, key="p"):
    n = len(rr)
    if n == 0:
        return None
    h = sum(r["y"] for r in rr) / n
    pr = sum(r[key] for r in rr) / n
    d = h - pr
    G = collections.defaultdict(float)
    for r in rr:
        G[r["g"]] += r["y"] - r[key] - d
    se = math.sqrt(sum(v * v for v in G.values())) / n
    return {"n": n, "games": len(G), "hit": round(100 * h, 1), "mid": round(100 * pr, 1),
            "diff": round(100 * d, 1), "se": round(100 * se, 1)}


def b_of(z):
    return "LOW" if z < -T3 else ("HIGH" if z > T3 else "MID")


out = {"cells": {}, "slopes": {}, "wf": {}}
print("\n== tracker cells (hit vs mid) by crew bucket")
for sp in ("nba", "nhl", "ncaab"):
    for fam in sorted(set(r["fam"] for r in rows if r["sp"] == sp)):
        for pl in ("all", "unplaced"):
            for b in ("LOW", "MID", "HIGH"):
                rr = [r for r in rows if r["sp"] == sp and r["fam"] == fam and r["z"] is not None and b_of(r["z"]) == b
                      and (pl == "all" or not r["placed"])]
                c = cell(rr)
                if c and c["n"] >= 20:
                    out["cells"][f"{sp}|{fam}|{pl}|{b}"] = c
                    print(sp, fam, pl, b, c)


def slope(rr):
    rr = [r for r in rr if r["z"] is not None and r["s"] != 0]
    n = len(rr)
    if n < 30:
        return None
    xs = [r["s"] * r["z"] for r in rr]
    es = [r["y"] - r["p"] for r in rr]
    mx, me = sum(xs) / n, sum(es) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (e - me) for x, e in zip(xs, es)) / sxx
    G = collections.defaultdict(float)
    for r, x, e in zip(rr, xs, es):
        G[r["g"]] += (x - mx) * (e - me - b * (x - mx))
    se = math.sqrt(sum(v * v for v in G.values())) / sxx
    return {"n": n, "games": len(G), "b": round(100 * b, 2), "se": round(100 * se, 2), "t": round(b / se, 2)}


print("\n== tracker signed slopes (pp per z)")
for sp in ("nba", "nhl", "ncaab", "all"):
    for fam in ("all", "floor_yes", "ceiling_no", "total_yes", "total_no"):
        for pl in ("all", "unplaced", "placed"):
            rr = [r for r in rows if (sp == "all" or r["sp"] == sp) and (fam == "all" or r["fam"] == fam)
                  and (pl == "all" or (pl == "placed") == r["placed"])]
            s_ = slope(rr)
            if s_:
                out["slopes"][f"{sp}|{fam}|{pl}"] = s_
                print(sp, fam, pl, s_)


# ---- walk-forward -----------------------------------------------------------------------------
def lg(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def sg(x):
    return 1 / (1 + math.exp(-x))


def fit_b(tr):
    b = 0.0
    for _ in range(30):
        g = h = 0.0
        for r in tr:
            x = r["s"] * r["z"]
            q = sg(lg(r["p"]) + b * x)
            g += (r["y"] - q) * x
            h += q * (1 - q) * x * x
        if h <= 0:
            break
        step = g / h
        b += step
        if abs(step) < 1e-7:
            break
    return b


def wf(rr, label, min_train_dates=3):
    rr = [r for r in rr if r["z"] is not None and r["s"] != 0]
    dates = sorted(set(r["d"] for r in rr))
    bm = bc = 0.0
    n = 0
    better = 0
    folds = 0
    bs = []
    for i, D in enumerate(dates):
        if i < min_train_dates:
            continue
        tr = [r for r in rr if r["d"] < D]
        te = [r for r in rr if r["d"] == D]
        if len(tr) < 100 or not te:
            continue
        b = fit_b(tr)
        bs.append(round(b, 4))
        fm = fc = 0.0
        for r in te:
            q = sg(lg(r["p"]) + b * r["s"] * r["z"])
            fm += (r["y"] - r["p"]) ** 2
            fc += (r["y"] - q) ** 2
        bm += fm
        bc += fc
        n += len(te)
        folds += 1
        better += fc < fm
    if n == 0:
        return None
    res = {"n_test": n, "folds": folds, "folds_better": better, "brier_mid": round(bm / n, 5),
           "brier_crew": round(bc / n, 5), "delta": round((bc - bm) / n, 6), "b_path": bs}
    out["wf"][label] = res
    print(label, {k: v for k, v in res.items() if k != "b_path"}, "b first/last", bs[:1], bs[-1:])
    return res


print("\n== walk-forward (one signed logit offset per family, refit each date)")
wf(rows, "tracker|all")
for sp in ("nba", "nhl", "ncaab"):
    wf([r for r in rows if r["sp"] == sp], f"tracker|{sp}|all")
    for fam in ("floor_yes", "ceiling_no", "total_yes", "total_no"):
        wf([r for r in rows if r["sp"] == sp and r["fam"] == fam], f"tracker|{sp}|{fam}")
wf([r for r in rows if r["sp"] == "nba" and r["fam"] == "ceiling_no" and not r["placed"]], "tracker|nba|ceiling_no|unplaced")

# placed unique legs at the ask (only price on placed rows), same procedure
P = {}
for l in open(S + "legs435.jsonl"):
    r = json.loads(l)
    if r["a"] is None or r["y"] not in (0, 1) or r["z"] is None:
        continue
    s = {"PROT_FLOOR_YES": 1, "STD_PROP_YES": 1, "TOTAL_FLOOR_YES": 1, "PROP_CEILING_NO": -1, "TAIL_TOTAL_NO": -1}.get(r["cls"], 0)
    k = r["tk"] + "|" + r["sd"]
    P.setdefault(k, {"sp": r["sport"], "fam": r["cls"], "s": s, "z": r["z"], "p": r["a"], "y": r["y"], "g": r["game"], "d": r["d"]})
PL = list(P.values())
wf(PL, "placed_at_ask|all")
wf([r for r in PL if r["fam"] == "PROP_CEILING_NO"], "placed_at_ask|PROP_CEILING_NO")
wf([r for r in PL if r["sp"] == "nba" and r["fam"] == "PROP_CEILING_NO"], "placed_at_ask|nba|PROP_CEILING_NO")
wf([r for r in PL if r["sp"] == "nhl" and r["fam"] == "PROP_CEILING_NO"], "placed_at_ask|nhl|PROP_CEILING_NO", 2)
json.dump(out, open(S + "out_s04.json", "w"), indent=1)

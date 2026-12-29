"""CLA-426 stage 4: Protected x opponent-band contrast with placebo markets, game clustering,
date halves, the SOFT 'boost' (passed-winner) side, and a points-allowed control.
Reads build.py outputs only; prints JSON and writes analysis3_out.json."""
import json, math, collections, statistics

S = "/workspace/master-betting/research/claude_architect/reports/CLA-426_scripts"
MIN_GAMES = 8
legs = [json.loads(l) for l in open(f"{S}/legs426.jsonl")]
trk = [json.loads(l) for l in open(f"{S}/trk426.jsonl")]
games = [json.loads(l) for l in open(f"{S}/games426.jsonl")]


def ok(f):
    return bool(f) and (f.get("n") or 0) >= MIN_GAMES and (f.get("n_opp") or 0) >= MIN_GAMES


def band(f):
    if not ok(f) or f.get("iD") is None:
        return "NA"
    x = f["iD"]
    return "STINGY" if x < 0.95 else ("SOFT" if x > 1.05 else "MID")


def cs(rows, f, c):
    n = len(rows)
    if n == 0:
        return [None, None, 0, 0]
    m = sum(f(r) for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[r[c]] += f(r) - m
    C = len(g)
    if C < 2:
        return [round(m, 4), None, n, C]
    return [round(m, 4), round(math.sqrt(sum(v * v for v in g.values()) * C / (C - 1)) / n, 4), n, C]


def contrast(a, b, c):
    """difference of mean (y - ask) between groups a and b, clustered SE by c (pooled clusters)."""
    if not a or not b:
        return None
    ma = sum(r["y"] - r["ask"] for r in a) / len(a)
    mb = sum(r["y"] - r["ask"] for r in b) / len(b)
    # cluster-robust SE of a difference in means: regress resid on indicator
    rows = [dict(r, x=1) for r in a] + [dict(r, x=0) for r in b]
    g = collections.defaultdict(float)
    for r in rows:
        e = (r["y"] - r["ask"]) - (ma if r["x"] else mb)
        g[r[c]] += e * ((1 / len(a)) if r["x"] else (-1 / len(b)))
    C = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * C / (C - 1)) if C > 1 else None
    return {"diff": round(ma - mb, 4), "se": round(se, 4) if se else None, "z": round((ma - mb) / se, 2) if se else None,
            "n_a": len(a), "n_b": len(b), "clusters": C}


U = {}
for r in legs:
    if not r.get("nba") or r.get("kind") != "player":
        continue
    key = r["m"] + "|" + r["s"]
    u = U.setdefault(key, {"m": r["m"], "s": r["s"], "ser": r["ser"], "sd": r["sd"], "y": r["y"], "asks": [], "f": r.get("f"),
                           "prot": r["prot"], "game": r["m"].split("-")[1]})
    if r["a"] is not None:
        u["asks"].append(r["a"])
for u in U.values():
    u["ask"] = statistics.median(u["asks"]) if u["asks"] else None
    u["band"] = band(u["f"])
    u["fam"] = u["ser"].replace("KXNBA", "").replace("PROT", "")
UL = [u for u in U.values() if u["ask"] is not None and u["band"] != "NA"]
OUT = {}

# ---- Protected YES by family x band (placebo families: REB, AST, 3PT)
pt = {}
for fam in ("PTS", "PRA", "REB", "AST", "3PT"):
    for prot in (True, False):
        rows = [u for u in UL if u["fam"] == fam and u["prot"] == prot and u["s"] == "yes"]
        if not rows:
            continue
        cell = {}
        for b in ("STINGY", "MID", "SOFT"):
            q = [u for u in rows if u["band"] == b]
            if q:
                cell[b] = [len(q), round(sum(u["y"] for u in q) / len(q), 3), round(sum(u["ask"] for u in q) / len(q), 3)]
        st = [u for u in rows if u["band"] == "STINGY"]
        rest = [u for u in rows if u["band"] != "STINGY"]
        cell["stingy_minus_rest_date"] = contrast(st, rest, "sd")
        cell["stingy_minus_rest_game"] = contrast(st, rest, "game")
        pt[f"{fam}|prot={prot}"] = cell
OUT["yes_by_family_band"] = pt

# ---- halves for the Protected points cell
pp = [u for u in UL if u["fam"] in ("PTS", "PRA") and u["prot"]]
dates = sorted({u["sd"] for u in pp})
OUT["prot_pts_dates"] = [dates[0], dates[-1], len(dates)]
halves = {}
for nm, sel in [("through_dec22", lambda u: u["sd"] <= "2026-12-22"), ("dec23_on", lambda u: u["sd"] > "2026-12-22")]:
    q = [u for u in pp if sel(u)]
    halves[nm] = {"stingy": [len([u for u in q if u["band"] == "STINGY"]), cs([u for u in q if u["band"] == "STINGY"], lambda u: u["y"] - u["ask"], "sd")],
                  "rest": [len([u for u in q if u["band"] != "STINGY"]), cs([u for u in q if u["band"] != "STINGY"], lambda u: u["y"] - u["ask"], "sd")]}
OUT["prot_pts_halves"] = halves
OUT["prot_pts_by_date_band"] = {d: {b: [sum(1 for u in pp if u["sd"] == d and u["band"] == b), sum(u["y"] for u in pp if u["sd"] == d and u["band"] == b)]
                                    for b in ("STINGY", "MID", "SOFT")} for d in dates}

# ---- does the free-throw band just proxy opponent points allowed? (team points allowed per game, as-of)
tg = collections.defaultdict(list)
for g in games:
    codes = list(g["teams"])
    for t in codes:
        o = [c for c in codes if c != t][0]
        tg[t].append((g["sd"], g["teams"][o]["s"]))
K2E = {"GSW": "GS", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "NOP": "NO", "WAS": "WSH"}


def pa(team_k, sd):
    t = K2E.get(team_k, team_k)
    xs = [p for d, p in tg.get(t, []) if d < sd]
    return sum(xs) / len(xs) if len(xs) >= MIN_GAMES else None


for u in UL:
    tm = u["m"].split("-")[2][:3]
    ev = u["m"].split("-")[1]
    a, b = ev[7:10], ev[10:13]
    opp = b if tm == a else a
    u["opp_pa"] = pa(opp, u["sd"])
pa_all = sorted(u["opp_pa"] for u in UL if u["opp_pa"] is not None)
cut = pa_all[len(pa_all) // 3] if pa_all else None
OUT["opp_points_allowed_cut_lo_tercile"] = cut
ctrl = {}
for nm, sel in [("prot_pts", lambda u: u["fam"] in ("PTS", "PRA") and u["prot"]), ("plain_pts_yes", lambda u: u["fam"] in ("PTS", "PRA") and not u["prot"] and u["s"] == "yes")]:
    q = [u for u in UL if sel(u) and u["opp_pa"] is not None]
    lo = [u for u in q if u["opp_pa"] < cut]
    hi = [u for u in q if u["opp_pa"] >= cut]
    ctrl[nm] = {"stingy_share_in_low_pa": round(sum(1 for u in lo if u["band"] == "STINGY") / max(1, len(lo)), 3),
                "stingy_share_in_rest": round(sum(1 for u in hi if u["band"] == "STINGY") / max(1, len(hi)), 3),
                "low_pa_minus_rest_game": contrast(lo, hi, "game"),
                "stingy_minus_rest_within_low_pa": contrast([u for u in lo if u["band"] == "STINGY"], [u for u in lo if u["band"] != "STINGY"], "game"),
                "stingy_minus_rest_within_rest_pa": contrast([u for u in hi if u["band"] == "STINGY"], [u for u in hi if u["band"] != "STINGY"], "game")}
OUT["points_allowed_control"] = ctrl

# ---- passed-winner side: would preferring SOFT-band YES floors have found winners? (tracked plain points legs)
TP = []
for r in trk:
    if r["mk"] not in ("player_points", "pts") or r["ask"] is None or not ok(r["f"]):
        continue
    if r["src"] == "panel" and (r["bid"] is None or r["ask"] - r["bid"] >= 0.0501):
        continue
    TP.append({"sd": r["sd"], "s": r["side"], "prot": r["src"] == "prot", "ask": r["ask"], "y": r["hit"], "band": band(r["f"]),
               "game": f'{r["sd"]}|{r["opp"]}', "dep": r["f"].get("ft_share")})
boost = {}
for lo, hi in [(0.80, 1.0), (0.85, 1.0), (0.90, 1.0)]:
    q = [t for t in TP if t["s"] == "yes" and not t["prot"] and lo <= t["ask"] < hi]
    boost[f"yes_plain_{lo:.2f}+"] = {"soft_minus_rest_date": contrast([t for t in q if t["band"] == "SOFT"], [t for t in q if t["band"] != "SOFT"], "sd"),
                                     "stingy_minus_rest_date": contrast([t for t in q if t["band"] == "STINGY"], [t for t in q if t["band"] != "STINGY"], "sd")}
    q = [t for t in TP if t["s"] == "no" and lo <= t["ask"] < hi]
    boost[f"no_{lo:.2f}+"] = {"stingy_minus_rest_date": contrast([t for t in q if t["band"] == "STINGY"], [t for t in q if t["band"] != "STINGY"], "sd"),
                              "soft_minus_rest_date": contrast([t for t in q if t["band"] == "SOFT"], [t for t in q if t["band"] != "SOFT"], "sd")}
q = [t for t in TP if t["prot"]]
boost["tracked_prot_stingy_minus_rest"] = contrast([t for t in q if t["band"] == "STINGY"], [t for t in q if t["band"] != "STINGY"], "sd")
OUT["tracked_boost_and_veto_contrasts"] = boost

json.dump(OUT, open(f"{S}/analysis3_out.json", "w"), indent=1)
for k, v in OUT.items():
    if isinstance(v, dict):
        for k2, v2 in v.items():
            print(f"{k}.{k2}: {json.dumps(v2, separators=(',', ':'))}")
    else:
        print(f"{k}: {json.dumps(v)}")

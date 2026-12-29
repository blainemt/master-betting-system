#!/usr/bin/env python3
"""CLA-144 build: self-created shot creation / efficiency twins from ESPN play-by-play.

Read-only on data/. Writes only into this folder (research/claude_architect/reports/CLA-144_scripts/).
No database, no network, no production import.

Inputs
  data/raw/nba_v2/summary/*.json            2026-27 ESPN summaries (plays + box + pickcenter)
  data/nba_factors/summary_slim/*.json      2025-26 slim summaries (plays only)

Outputs
  shot_types.csv     league unassisted share of MADE field goals by (season, class, value)
  pg144.jsonl        one row per player-game (realised counts; never a feature by itself)
  tg144.jsonl        one row per team-game with strictly-earlier team / opponent features
  feat144.jsonl      one row per player-game with strictly-earlier player features + outcome
  build_stdout.txt   checks (written by the caller via redirection)

Strictly-earlier rule: a feature for slate date D uses only games with slate date < D.
Slate date = (UTC tip - 10 hours).date().
"""
import glob
import json
import os
import re
import sys
from collections import defaultdict, deque
from datetime import datetime, timedelta

ROOT = "/workspace/master-betting/"
OUT = ROOT + "research/claude_architect/reports/CLA-144_scripts/"
RAW_GLOB = ROOT + "data/raw/nba_v2/summary/*.json"
SLIM_GLOB = ROOT + "data/nba_factors/summary_slim/*.json"

NOEV = re.compile(r"Technical|Ejection|Timeout|Challenge|Review|Delay|End Period|End Game|Flopping|Jumpball|Jump Ball")
SHOT_TXT = re.compile(r" makes | misses | blocks ")


def shot_class(t):
    """Map ESPN type.text to a creation class. Order matters."""
    s = t.lower()
    if "heave" in s or "no shot" in s:
        return None
    if "putback" in s or "tip" in s:
        return "PB"       # second chance, unassisted by construction, not counted as self-created
    if "alley oop" in s:
        return "AO"
    if "cutting" in s:
        return "CUT"
    if "pullup" in s or "pull-up" in s or "step back" in s:
        return "PU"       # off-the-dribble jumper
    if "driving" in s:
        return "DR"       # drive
    if "turnaround" in s or "fade away" in s or "fadeaway" in s or "hook" in s:
        return "POST"     # post / isolation move
    if "floating" in s:
        return "FL"
    if "running" in s:
        return "RUN"
    if "jump shot" in s or "jump bank" in s:
        return "SET"      # plain jump shot (catch-and-shoot twin)
    return "RIM"          # plain layup / dunk / finger roll / reverse


OD = {"PU", "DR", "POST", "FL"}   # off-the-dribble classes (type-only twin)
FEET = re.compile(r"(\d+)-foot")
RULECHK = [0, 0]


def text_value(x, made, dv):
    """Shot value when pointsAttempted is absent (2025-26 slim files).
    Makes: the score change. Misses: text says three point, or the distance is 22 feet or more."""
    if made and dv in (2, 3):
        return dv
    if "three point" in x.lower():
        return 3
    m = FEET.search(x)
    if m and int(m.group(1)) >= 22:
        return 3
    return 2


def clock_s(c):
    if ":" in c:
        a, b = c.split(":")
        return int(a) * 60 + float(b)
    return float(c)


def elapsed(p, c):
    if p <= 4:
        return (p - 1) * 720 + 720 - c
    return 2880 + (p - 5) * 300 + 300 - c


def pend(p):
    return p * 720 if p <= 4 else 2880 + (p - 4) * 300


def slate(dt):
    d = datetime.strptime(dt[:16], "%Y-%m-%dT%H:%M") - timedelta(hours=10)
    return d.strftime("%Y-%m-%d")


def norm_raw(path):
    d = json.load(open(path))
    comp = d["header"]["competitions"][0]
    st = comp.get("status", {}).get("type", {})
    if st and not st.get("completed", True):
        return None
    teams = {}
    for c in comp["competitors"]:
        teams[c["team"]["id"]] = {"a": c["team"]["abbreviation"], "ha": c["homeAway"], "s": int(c.get("score") or 0)}
    box = {}
    for tp in d.get("boxscore", {}).get("players", []) or []:
        tid = tp["team"]["id"]
        s = tp["statistics"][0]
        nm = s["names"]
        ix = {k: nm.index(k) for k in ("MIN", "PTS", "REB", "AST", "FG", "3PT", "FT")}
        for a in s.get("athletes", []) or []:
            stats = a.get("stats") or []
            if not stats:
                continue

            def num(k):
                try:
                    return float(stats[ix[k]])
                except Exception:
                    return 0.0

            mn = num("MIN")
            if mn <= 0:
                continue
            box[a["athlete"]["id"]] = {"t": tid, "nm": a["athlete"].get("displayName"), "st": bool(a.get("starter")),
                                       "min": mn, "pts": num("PTS"), "reb": num("REB"), "ast": num("AST"),
                                       "pos": (a["athlete"].get("position") or {}).get("abbreviation")}
    ev = []
    for p in d.get("plays", []) or []:
        parts = [x.get("athlete", {}).get("id") for x in p.get("participants", []) or []]
        ev.append({"p": p["period"]["number"], "c": clock_s(p["clock"]["displayValue"]), "t": p["type"]["text"],
                   "x": p.get("text") or "", "tm": (p.get("team") or {}).get("id"), "ath": parts,
                   "shoot": bool(p.get("shootingPlay")), "score": bool(p.get("scoringPlay")),
                   "pa": p.get("pointsAttempted")})
    pc = (d.get("pickcenter") or [{}])
    pc = pc[0] if pc else {}
    line = {}
    try:
        line = {"sp": pc.get("spread"), "ou": pc.get("overUnder")}
    except Exception:
        pass
    return {"g": str(d["header"]["id"]), "date": comp["date"], "teams": teams, "box": box, "ev": ev, "src": "raw", "line": line}


def norm_slim(path):
    d = json.load(open(path))
    teams = {}
    for c in d["competitors"]:
        teams[c["id"]] = {"a": c["abbr"], "ha": c["homeAway"], "s": int(c.get("score") or 0)}
    ev = []
    ph, pa_ = 0, 0
    for p in d.get("plays", []) or []:
        t = p.get("t") or ""
        x = p.get("x") or ""
        h, a = p.get("h"), p.get("a")
        h = ph if h is None else h
        a = pa_ if a is None else a
        tmid = p.get("tm")
        side = teams.get(tmid, {}).get("ha")
        dv = (h - ph) if side == "home" else ((a - pa_) if side == "away" else max(h - ph, a - pa_))
        ph, pa_ = h, a
        ev.append({"p": p["p"], "c": clock_s(p["c"]), "t": t, "x": x, "tm": tmid, "ath": p.get("ath") or [],
                   "shoot": None, "score": None, "pa": None, "dv": dv})
    return {"g": str(d["id"]), "date": d["date"], "teams": teams, "box": {}, "ev": ev, "src": "slim", "line": {}}


def parse_game(G):
    """Return per-player realised counts and stint seconds."""
    ev = G["ev"]
    # team membership
    tm = {}
    for pid, b in G["box"].items():
        tm[pid] = b["t"]
    if not tm:
        votes = defaultdict(lambda: defaultdict(int))
        for e in ev:
            if not e["ath"] or e["tm"] is None or NOEV.search(e["t"]):
                continue
            votes[e["ath"][0]][e["tm"]] += 1
            if e["t"] == "Substitution" and len(e["ath"]) > 1:
                votes[e["ath"][1]][e["tm"]] += 1
            if "assists)" in e["x"] and len(e["ath"]) > 1:
                votes[e["ath"][1]][e["tm"]] += 1
        for pid, v in votes.items():
            tm[pid] = max(v.items(), key=lambda kv: kv[1])[0]
    tids = list(G["teams"].keys())
    P = defaultdict(lambda: defaultdict(float))
    feed = defaultdict(lambda: defaultdict(int))
    shots = []
    for e in ev:
        t = e["t"]
        x = e["x"]
        if not e["ath"]:
            continue
        a0 = e["ath"][0]
        if t.startswith("Free Throw"):
            P[a0]["fta"] += 1
            if " makes " in x:
                P[a0]["ftm"] += 1
            continue
        if "Rebound" in t:
            P[a0]["rebp"] += 1
            continue
        is_shot = e["shoot"] if e["shoot"] is not None else bool(SHOT_TXT.search(x)) and t != "Substitution"
        if not is_shot:
            continue
        cls = shot_class(t)
        if cls is None:
            continue
        made = e["score"] if e["score"] is not None else (" makes " in x)
        val = e["pa"] if e["pa"] in (2, 3) else text_value(x, made, e.get("dv"))
        if e["pa"] in (2, 3):
            RULECHK[0] += 1
            RULECHK[1] += 1 if text_value(x, False, None) == e["pa"] else 0
        ast = bool(made and "assists)" in x and len(e["ath"]) > 1)
        shots.append((a0, e["tm"], cls, val, 1 if made else 0, 1 if ast else 0, e["ath"][1] if ast else None))
        if ast:
            P[e["ath"][1]]["astp"] += 1
    return tm, P, feed, shots


def stints(G, tm):
    """Lineup reconstruction (CLA-117 recipe). Returns seconds per player and inferred starters."""
    ev = G["ev"]
    tids = list(G["teams"].keys())
    fa = defaultdict(dict)
    for e in ev:
        p = e["p"]
        if e["t"] == "Substitution":
            if len(e["ath"]) > 0 and e["ath"][0] not in fa[p]:
                fa[p][e["ath"][0]] = "in"
            if len(e["ath"]) > 1 and e["ath"][1] not in fa[p]:
                fa[p][e["ath"][1]] = "on"
        elif not NOEV.search(e["t"]):
            for a in e["ath"][:2]:
                if a is not None and a not in fa[p]:
                    fa[p][a] = "on"
    starters = set(pid for pid, b in G["box"].items() if b["st"])
    if not starters:
        starters = set(k for k, v in fa.get(1, {}).items() if v == "on" and k in tm)
        # cap at five per team by first appearance order (dict order = first appearance)
        cnt = defaultdict(int)
        keep = set()
        for k, v in fa.get(1, {}).items():
            if v == "on" and k in tm and cnt[tm[k]] < 5:
                keep.add(k)
                cnt[tm[k]] += 1
        starters = keep
    on = set(starters)
    sec = defaultdict(float)
    cur_p = 1
    t = 0.0
    for e in ev:
        p = e["p"]
        if p != cur_p:
            dt = pend(cur_p) - t
            if dt > 0:
                for k in on:
                    sec[k] += dt
            t = pend(cur_p)
            prev = list(on)
            f = fa.get(p, {})
            new = set(k for k, v in f.items() if v == "on" and k in tm)
            for tid in tids:
                n = sum(1 for k in new if tm.get(k) == tid)
                if n < 5:
                    for k in prev:
                        if n >= 5:
                            break
                        if tm.get(k) == tid and k not in f:
                            new.add(k)
                            n += 1
            on = new
            cur_p = p
        el = elapsed(p, e["c"])
        dt = el - t
        if dt > 0:
            for k in on:
                sec[k] += dt
            t = el
        if e["t"] == "Substitution":
            if len(e["ath"]) > 1 and e["ath"][1] in on:
                on.discard(e["ath"][1])
            if len(e["ath"]) > 0 and e["ath"][0] is not None:
                on.add(e["ath"][0])
    dt = pend(cur_p) - t
    if dt > 0:
        for k in on:
            sec[k] += dt
    return sec, starters


def main():
    games = {}
    raw = sorted(glob.glob(RAW_GLOB))
    slim = sorted(glob.glob(SLIM_GLOB))
    nbad = 0
    for f in raw:
        try:
            G = norm_raw(f)
        except Exception as ex:
            nbad += 1
            continue
        if G and G["ev"] and G["box"]:
            games[G["g"]] = G
    nraw = len(games)
    for f in slim:
        try:
            G = norm_slim(f)
        except Exception as ex:
            nbad += 1
            continue
        if G and G["ev"] and G["g"] not in games:
            games[G["g"]] = G
    print("games raw", nraw, "slim added", len(games) - nraw, "bad", nbad)
    order = sorted(games.values(), key=lambda G: (G["date"], G["g"]))
    for G in order:
        G["sd"] = slate(G["date"])
        G["season"] = "2526" if G["sd"] < "2026-08-01" else "2627"

    # pass 1: shots
    parsed = {}
    tot = defaultdict(lambda: [0, 0, 0])  # (season, cls, val) -> [att, made, assisted makes]
    for G in order:
        tm, P, feed, shots = parse_game(G)
        parsed[G["g"]] = (tm, P, shots)
        for (a0, t, cls, val, made, ast, aid) in shots:
            k = (G["season"], cls, val)
            tot[k][0] += 1
            tot[k][1] += made
            tot[k][2] += ast
    with open(OUT + "shot_types.csv", "w") as f:
        f.write("season,class,value,att,made,fg_pct,assisted_makes,unassisted_share_of_makes\n")
        for k in sorted(tot):
            a, m, s = tot[k]
            f.write("%s,%s,%d,%d,%d,%.4f,%d,%.4f\n" % (k[0], k[1], k[2], a, m, m / max(a, 1), s, 1 - s / max(m, 1)))
    # mapping u(class, value) from 2025-26 only (fixed structural constant)
    U = {}
    for (se, cls, val), (a, m, s) in tot.items():
        if se == "2526":
            U[(cls, val)] = 1 - s / max(m, 1)
    for (se, cls, val), (a, m, s) in tot.items():
        U.setdefault((cls, val), 1 - s / max(m, 1))
    print("U map", {("%s%d" % k): round(v, 3) for k, v in sorted(U.items())})

    # pass 2: per player-game realised counts
    pg_rows = []
    by_game = {}
    chk = [0, 0, 0, 0]
    for G in order:
        tm, P, shots = parsed[G["g"]]
        feeders = defaultdict(lambda: defaultdict(int))
        for (a0, t, cls, val, made, ast, aid) in shots:
            r = P[a0]
            r["fga"] += 1
            r["fgm"] += made
            if val == 3:
                r["a3"] += 1
                r["m3"] += made
            if cls == "PB":
                r["pba"] += 1
                r["pbm"] += made
                continue
            r["npa"] += 1  # non-putback attempts
            if made:
                if ast:
                    r["am%d" % val] += 1
                    feeders[a0][aid] += 1
                else:
                    r["um%d" % val] += 1
                    r["sca"] += 1
            else:
                r["sca"] += U[(cls, val)]
            if cls in OD:
                r["oda"] += 1
                r["odm"] += made
                r["odp"] += made * val
                r["odu"] += (1 if (made and not ast) else 0)
            if cls == "PU" and val == 3:
                r["pu3a"] += 1
                r["pu3m"] += made
            if cls == "DR":
                r["dra"] += 1
                r["drm"] += made
            if cls == "SET" and val == 3:
                r["set3a"] += 1
        sec, starters = stints(G, tm)
        rows = []
        ids = set(P.keys()) | set(sec.keys()) | set(G["box"].keys())
        for pid in ids:
            if pid is None or pid not in tm:
                continue
            r = P[pid]
            b = G["box"].get(pid)
            smin = sec.get(pid, 0.0) / 60.0
            ppts = 2 * (r["um2"] + r["am2"]) + 3 * (r["um3"] + r["am3"]) + r["ftm"]
            # putback makes: value unknown by class aggregation -> recompute below
            if G["src"] == "raw":
                if b is None:
                    continue
                mn, pts, reb, ast_, st = b["min"], b["pts"], b["reb"], b["ast"], b["st"]
            else:
                if smin < 0.5 and r["fga"] + r["fta"] + r["rebp"] + r["astp"] == 0:
                    continue
                mn, pts, reb, ast_, st = smin, None, r["rebp"], r["astp"], (pid in starters)
            tid = tm[pid]
            opp = [t for t in G["teams"] if t != tid]
            row = {"g": G["g"], "sd": G["sd"], "se": G["season"], "id": pid, "t": tid, "ta": G["teams"].get(tid, {}).get("a"),
                   "o": opp[0] if opp else None, "ha": G["teams"].get(tid, {}).get("ha"), "nm": (b or {}).get("nm"),
                   "pos": (b or {}).get("pos"), "st": bool(st), "min": mn, "smin": round(smin, 2), "pts": pts,
                   "reb": reb, "ast": ast_}
            for k in ("fga", "fgm", "a3", "m3", "fta", "ftm", "um2", "um3", "am2", "am3", "pba", "pbm", "npa", "sca",
                      "oda", "odm", "odp", "odu", "pu3a", "pu3m", "dra", "drm", "set3a"):
                row[k] = round(r[k], 4)
            row["feed"] = dict(feeders.get(pid, {}))
            rows.append(row)
        # play-derived points incl. putbacks: recompute from shots
        pp = defaultdict(float)
        for (a0, t, cls, val, made, ast, aid) in shots:
            pp[a0] += made * val
        for row in rows:
            row["ppts"] = pp.get(row["id"], 0.0) + row["ftm"]
            if row["pts"] is None:
                row["pts"] = row["ppts"]
            else:
                chk[0] += 1
                chk[1] += 1 if abs(row["ppts"] - row["pts"]) < 0.5 else 0
                chk[2] += 1 if abs(row["smin"] - row["min"]) <= 1.0 else 0
                chk[3] += 1 if abs(row["smin"] - row["min"]) <= 2.0 else 0
        by_game[G["g"]] = rows
        pg_rows.extend(rows)
    print("text value rule vs pointsAttempted on raw season: n", RULECHK[0], "agree", RULECHK[1])
    print("player-games", len(pg_rows), "raw-season check n", chk[0], "pts match", chk[1], "stint min within 1", chk[2], "within 2", chk[3])
    # team score check on slim
    sc = [0, 0]
    for G in order:
        if G["src"] != "slim":
            continue
        for tid, tinfo in G["teams"].items():
            s = sum(r["ppts"] for r in by_game[G["g"]] if r["t"] == tid)
            sc[0] += 1
            sc[1] += 1 if abs(s - tinfo["s"]) < 0.5 else 0
    print("slim team-games", sc[0], "play points == final score", sc[1])
    with open(OUT + "pg144.jsonl", "w") as f:
        for r in pg_rows:
            f.write(json.dumps(r) + "\n")

    # pass 3: strictly-earlier features
    KEYS = ("fga", "fgm", "a3", "m3", "fta", "ftm", "um2", "um3", "am2", "am3", "pba", "pbm", "npa", "sca", "oda", "odm",
            "odp", "odu", "pu3a", "pu3m", "dra", "drm", "set3a", "pts", "min", "gp")

    def zero():
        return {k: 0.0 for k in KEYS}

    cur = defaultdict(zero)       # (season, pid)
    hist = defaultdict(lambda: deque(maxlen=20))   # (season, pid) -> last 20 game dicts
    feedc = defaultdict(lambda: defaultdict(int))  # (season, pid) -> feeder counts
    lastteam = {}
    tcur = defaultdict(zero)      # (season, tid) offence
    dcur = defaultdict(zero)      # (season, tid) defence (allowed)
    tgp = defaultdict(int)
    lg = zero()                   # league running totals (all seasons, as of)

    def rate(num, den, k, r0):
        return (num + k * r0) / (den + k)

    def lgr():
        npm = lg["um2"] + lg["um3"] + lg["am2"] + lg["am3"]
        return {"uas": (lg["um2"] + lg["um3"]) / npm if npm > 0 else 0.42,
                "sca_sh": lg["sca"] / lg["npa"] if lg["npa"] > 0 else 0.45,
                "sc_efg": (lg["um2"] + 1.5 * lg["um3"]) / lg["sca"] if lg["sca"] > 0 else 0.45,
                "scp_sh": (2 * lg["um2"] + 3 * lg["um3"]) / lg["pts"] if lg["pts"] > 0 else 0.35,
                "od_sh": lg["oda"] / lg["fga"] if lg["fga"] > 0 else 0.4,
                "od_efg": lg["odp"] / 2 / lg["oda"] if lg["oda"] > 0 else 0.47,
                "pu3_sh": lg["pu3a"] / lg["fga"] if lg["fga"] > 0 else 0.1,
                "ft_sh": lg["ftm"] / lg["pts"] if lg["pts"] > 0 else 0.16}

    def pfeat(se, pid):
        c = cur[(se, pid)]
        pv = cur.get((("2526" if se == "2627" else "0000"), pid))
        L = lgr()

        def prior(name, num_f, den_f, min_den):
            if pv is not None and den_f(pv) >= min_den:
                return num_f(pv) / den_f(pv)
            return L[name]

        npm = lambda d: d["um2"] + d["um3"] + d["am2"] + d["am3"]
        out = {"n": int(c["gp"]), "npv": int(pv["gp"]) if pv else 0}
        out["uas"] = rate(c["um2"] + c["um3"], npm(c), 20, prior("uas", lambda d: d["um2"] + d["um3"], npm, 60))
        out["sca_sh"] = rate(c["sca"], c["npa"], 40, prior("sca_sh", lambda d: d["sca"], lambda d: d["npa"], 150))
        out["sc_efg"] = rate(c["um2"] + 1.5 * c["um3"], c["sca"], 60, prior("sc_efg", lambda d: d["um2"] + 1.5 * d["um3"], lambda d: d["sca"], 80))
        out["scp_sh"] = rate(2 * c["um2"] + 3 * c["um3"], c["pts"], 100, prior("scp_sh", lambda d: 2 * d["um2"] + 3 * d["um3"], lambda d: d["pts"], 300))
        out["od_sh"] = rate(c["oda"], c["fga"], 40, prior("od_sh", lambda d: d["oda"], lambda d: d["fga"], 150))
        out["od_efg"] = rate(c["odp"] / 2, c["oda"], 60, prior("od_efg", lambda d: d["odp"] / 2, lambda d: d["oda"], 80))
        out["pu3_sh"] = rate(c["pu3a"], c["fga"], 40, prior("pu3_sh", lambda d: d["pu3a"], lambda d: d["fga"], 150))
        out["ft_sh"] = rate(c["ftm"], c["pts"], 100, prior("ft_sh", lambda d: d["ftm"], lambda d: d["pts"], 300))
        out["lg"] = {k: round(v, 4) for k, v in L.items()}
        # raw (unshrunk) season-to-date values and volumes
        out["raw_uas"] = (c["um2"] + c["um3"]) / npm(c) if npm(c) > 0 else None
        out["raw_sca_sh"] = c["sca"] / c["npa"] if c["npa"] > 0 else None
        out["raw_sc_efg"] = (c["um2"] + 1.5 * c["um3"]) / c["sca"] if c["sca"] > 0 else None
        out["v_fgm"] = npm(c)
        out["v_npa"] = c["npa"]
        out["v_sca"] = round(c["sca"], 2)
        h = list(hist[(se, pid)])
        out["wp"] = [x["pts"] for x in h]
        out["wm"] = [round(x["min"], 1) for x in h]
        out["wst"] = [1 if x["st"] else 0 for x in h]
        if h:
            n = len(h)
            out["scp_pg"] = sum(2 * x["um2"] + 3 * x["um3"] for x in h) / n
            out["asp_pg"] = sum(2 * x["am2"] + 3 * x["am3"] for x in h) / n
            out["sca_pg"] = sum(x["sca"] for x in h) / n
            out["ftm_pg"] = sum(x["ftm"] for x in h) / n
            out["fga_pg"] = sum(x["fga"] for x in h) / n
            out["wsc"] = [2 * x["um2"] + 3 * x["um3"] for x in h]
        fc = feedc[(se, pid)]
        am = sum(fc.values())
        if am >= 15:
            top = max(fc.items(), key=lambda kv: kv[1])
            out["feeder"] = top[0]
            out["feed_sh"] = top[1] / am
            out["feed_n"] = am
        return out

    def tfeat(se, tid):
        o = tcur[(se, tid)]
        d = dcur[(se, tid)]
        L = lgr()
        npm = lambda x: x["um2"] + x["um3"] + x["am2"] + x["am3"]
        return {"n": tgp[(se, tid)],
                "t_uas": rate(o["um2"] + o["um3"], npm(o), 150, L["uas"]),
                "t_sca_sh": rate(o["sca"], o["npa"], 300, L["sca_sh"]),
                "t_sc_efg": rate(o["um2"] + 1.5 * o["um3"], o["sca"], 300, L["sc_efg"]),
                "t_od_sh": rate(o["oda"], o["fga"], 300, L["od_sh"]),
                "d_uas": rate(d["um2"] + d["um3"], npm(d), 150, L["uas"]),
                "d_sca_sh": rate(d["sca"], d["npa"], 300, L["sca_sh"]),
                "d_sc_efg": rate(d["um2"] + 1.5 * d["um3"], d["sca"], 300, L["sc_efg"]),
                "d_od_efg": rate(d["odp"] / 2, d["oda"], 300, L["od_efg"]),
                "d_od_sh": rate(d["oda"], d["fga"], 300, L["od_sh"]),
                "t_ppg": o["pts"] / tgp[(se, tid)] if tgp[(se, tid)] else None,
                "d_ppg": d["pts"] / tgp[(se, tid)] if tgp[(se, tid)] else None}

    by_sd = defaultdict(list)
    for G in order:
        by_sd[G["sd"]].append(G)
    nfeat = 0
    with open(OUT + "feat144.jsonl", "w") as ff, open(OUT + "tg144.jsonl", "w") as ft:
        for sd in sorted(by_sd):
            # snapshot
            for G in by_sd[sd]:
                se = G["season"]
                rows = by_game[G["g"]]
                played = set(r["id"] for r in rows if r["min"] and r["min"] > 0)
                tfs = {tid: tfeat(se, tid) for tid in G["teams"]}
                for tid, tinfo in G["teams"].items():
                    opp = [t for t in G["teams"] if t != tid][0]
                    ft.write(json.dumps({"g": G["g"], "sd": sd, "se": se, "t": tid, "ta": tinfo["a"], "ha": tinfo["ha"],
                                         "s": tinfo["s"], "os": G["teams"][opp]["s"], "T": tfs[tid], "O": tfs[opp],
                                         "line": G["line"]}) + "\n")
                for r in rows:
                    if not r["min"] or r["min"] <= 0:
                        continue
                    f = pfeat(se, r["id"])
                    fo = None
                    if "feeder" in f:
                        fo = 0 if f["feeder"] in played else 1
                    out = {"g": r["g"], "sd": sd, "se": se, "id": r["id"], "nm": r["nm"], "t": r["t"], "ta": r["ta"], "o": r["o"],
                           "ha": r["ha"], "pos": r["pos"], "st": r["st"], "min": r["min"], "pts": r["pts"], "reb": r["reb"],
                           "ast": r["ast"], "m3": r["m3"], "newteam": (lastteam.get(r["id"]) not in (None, r["t"])),
                           "feeder_out": fo, "f": f, "O": {k: tfs[r["o"]][k] for k in ("n", "d_uas", "d_sca_sh", "d_sc_efg", "d_od_efg", "d_od_sh", "d_ppg")},
                           "T": {k: tfs[r["t"]][k] for k in ("n", "t_uas", "t_sca_sh", "t_sc_efg", "t_ppg")},
                           "x": {"scp": 2 * r["um2"] + 3 * r["um3"], "asp": 2 * r["am2"] + 3 * r["am3"], "sca": r["sca"], "fga": r["fga"], "ftm": r["ftm"]}}
                    ff.write(json.dumps(out) + "\n")
                    nfeat += 1
            # update
            for G in by_sd[sd]:
                se = G["season"]
                rows = by_game[G["g"]]
                for r in rows:
                    if not r["min"] or r["min"] <= 0:
                        continue
                    c = cur[(se, r["id"])]
                    for k in KEYS:
                        if k == "gp":
                            c["gp"] += 1
                        else:
                            c[k] += r[k]
                    hist[(se, r["id"])].append({k: r[k] for k in ("pts", "min", "st", "um2", "um3", "am2", "am3", "sca", "ftm", "fga")})
                    for a, n in r["feed"].items():
                        feedc[(se, r["id"])][a] += n
                    lastteam[r["id"]] = r["t"]
                    o = tcur[(se, r["t"])]
                    d = dcur[(se, r["o"])]
                    for k in KEYS:
                        if k == "gp":
                            continue
                        o[k] += r[k]
                        d[k] += r[k]
                        lg[k] += r[k]
                for tid in G["teams"]:
                    tgp[(se, tid)] += 1
    print("feature rows", nfeat, "slates", len(by_sd), "first", min(by_sd), "last", max(by_sd))
    print("league as of end", {k: round(v, 4) for k, v in lgr().items()})


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CLA-236 foul-trouble rate (catalog NBA-09): shadow prototype, Python port.

STATUS: NOT EXECUTED. Python is refused in the worker session that wrote this
file. The logic that actually ran is the four jq programs beside this file
(stage_a_foul_states.jq, stage_b_asof.jq, stage_c_shadow.jq,
stage_d_postmortem.jq). This port follows them line for line and must first
pass `python3 foul_trouble_rate.py --selftest tests` and
`python3 -m unittest test_foul_trouble_rate -v`, which compare it with the jq
outputs stored in tests/.

Shadow only. Nothing here returns an adjusted probability, a veto or a stake.
Every shadow row carries prob_adjustment = 0 and consumer = ignore / log / tag.

Stages
  A  ESPN summary JSON        -> one row per player with minutes (realised foul states)
  B  stage A rows + targets   -> strictly-earlier (as-of) features per row
  C  stage B target rows      -> shadow rows, schema cla236.nba09.v1
  D  stage B rows + graded legs -> post-mortem rows, schema cla236.nba09.pm.v1

Reads JSON / JSONL only. No database, no network, no production import.
"""
import argparse
import glob
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

SCHEMA = "cla236.nba09.v1"
PM_SCHEMA = "cla236.nba09.pm.v1"

# ---- constants (identical to the jq programs) -------------------------------
L25 = 0.0910            # 2025-26 league foul-trouble game rate (26,821 player-games)
L0_PF_PER_MIN = 0.0895  # league fouls per minute used only before any slate exists
P5_0 = 0.06             # league share of 5+ foul games, same use
PULL_0 = 0.80           # league share of starters pulled within 120 s, same use
PRIOR_GAMES = 10        # pseudo-games toward the player's prior
PREV_SEASON_PRIOR = 20  # pseudo-games toward L25 inside the prior-season rate
PF_PRIOR_MIN = 100      # pseudo-minutes toward the league foul rate
BC_SHRINK = 4           # pseudo-events for the benching-cost term
PULL_SHRINK = 4         # pseudo-triggers for the pull rate
LG_MIN_ROWS = 200       # league rates need this many earlier player-games
LG_MIN_TRIG = 30        # league pull rate needs this many earlier starter triggers
FIT_MIN_ROWS = 500      # the expanding line needs this many earlier eligible rows
FIT_MIN_B10 = 15        # eligible = 5+ earlier games and min10 >= 15
P_FLOOR, P_CAP = 0.02, 0.40
MIN_GAMES_FLAG = 8
FT_HI, FT_LO = 0.15, 0.08
PF36_HI = 3.5
P5_HI = 0.12
LEASH_N, LEASH_RATE = 3, 0.85
BC_N, BC_MIN = 3, -3.0
OPP_DRAW_HI = 1.5
WHISTLE_HI = 1.5
STALE_DAYS = 4
MIN_SHORT_FRAC = 0.8

KNOWN_FLAGS = (
    "FT_HI", "FT_LO", "BIG_FT_HI", "PF36_HI", "P5_HI", "LEASH_SHORT", "BENCH_COST_HI",
    "OPP_DRAW_HI", "WHISTLE_HI", "LISTED_OUT", "LISTED_UNCERTAIN", "POS_DEFAULTED",
    "TEAM_CHANGED", "STALE_PLAYER_WINDOW", "STALE_OPP_WINDOW",
)
KNOWN_STATUS = ("OK", "OK_STALE", "THIN_SAMPLE", "NO_HISTORY")
PM_TAGS = ("hit", "no_side_miss", "foul_trouble", "foul_event_no_minutes_loss",
           "minutes_short_no_foul", "other_miss", "unmatched")


# ---- small helpers -----------------------------------------------------------
def _add(xs):
    """Plain left fold. Python 3.12+ sum() compensates float error; jq add does not."""
    tot = 0
    for x in xs:
        tot = tot + x
    return tot


def _mean(xs):
    return None if len(xs) == 0 else _add(xs) / len(xs)


def _num(s):
    """jq tonumber: '8' -> 8, '45.2' -> 45.2."""
    f = float(s)
    return int(f) if f.is_integer() else f


def _tonum_or0(s):
    try:
        return _num(s)
    except (TypeError, ValueError):
        return 0


def r4(x):
    """jq `(. * 10000 | round) / 10000`: half away from zero, not banker's rounding."""
    if x is None:
        return None
    v = x * 10000
    r = math.floor(abs(v) + 0.5)
    return (r if v >= 0 else -r) / 10000


def _epoch(ts):
    return datetime.strptime(ts[0:16] + ":00Z", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def slate_of(tip_utc):
    """Slate date = tip minus 10 hours, UTC."""
    return datetime.fromtimestamp(_epoch(tip_utc) - 36000, tz=timezone.utc).strftime("%Y-%m-%d")


def name_key(name):
    return re.sub("[^a-z]", "", name.lower())


def clock_sec(display):
    parts = str(display if display is not None else "0").split(":")
    if len(parts) == 2:
        return _num(parts[0]) * 60 + _num(parts[1])
    return _num(parts[0])


def elapsed(period, csec):
    """Game seconds elapsed at a play. Quarters are 720 s, overtime periods 300 s."""
    if period <= 4:
        return (period - 1) * 720 + (720 - csec)
    return 2880 + (period - 5) * 300 + (300 - csec)


def is_personal_foul(type_text):
    """Counts toward the six-foul limit: any type with 'Foul' that is not a technical
    and not the duplicate 'Offensive Foul Turnover' play."""
    return ("Foul" in type_text) and (re.search("Technical|Turnover", type_text) is None)


def is_ft_event(q):
    """Catalog NBA-09 event: 2+ fouls in Q1, or 3+ by halftime. q = [Q1, Q2, Q3, Q4, OT]."""
    return q[0] >= 2 or (q[0] + q[1]) >= 3


def read_jsonl(path):
    out = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


# ---- stage A: realised foul states from one ESPN summary ------------------------
def _pid(participants, i):
    try:
        return participants[i]["athlete"]["id"]
    except (IndexError, KeyError, TypeError):
        return None


def stage_a(summary):
    """Returns the player rows of one completed game ([] if the game is not completed)."""
    cmp_ = summary["header"]["competitions"][0]
    if not ((cmp_.get("status") or {}).get("type") or {}).get("completed", False):
        return []
    g = summary["header"]["id"]
    dt = cmp_["date"]
    slate = slate_of(dt)
    home_away = {c["team"]["abbreviation"]: c["homeAway"] for c in cmp_["competitors"]}
    plays = summary.get("plays") or []
    periods = [((p.get("period") or {}).get("number") or 1) for p in plays]
    maxp = max(periods) if periods else 4

    fouls, sub_out, sub_in, pts_h, reb_h, ast_h = {}, {}, {}, {}, {}, {}

    def bump(table, pid, half, by):
        table.setdefault(pid, [0, 0])[half] += by

    for e in plays:
        tt = (e.get("type") or {}).get("text") or ""
        pn = (e.get("period") or {}).get("number") or 1
        t = elapsed(pn, clock_sec((e.get("clock") or {}).get("displayValue")))
        qi = 4 if pn > 4 else pn - 1
        hi = 0 if pn <= 2 else 1
        parts = e.get("participants") or []
        if is_personal_foul(tt):
            if "Double" in tt:
                ids = [_pid(parts, i) for i in range(len(parts))]
            else:
                ids = [_pid(parts, 0)] if _pid(parts, 0) is not None else []
            for pid in ids:
                fouls.setdefault(pid, []).append([t, qi])
        elif tt == "Substitution":
            pin, pout = _pid(parts, 0), _pid(parts, 1)
            if pin is not None:
                sub_in.setdefault(pin, []).append(t)
            if pout is not None:
                sub_out.setdefault(pout, []).append(t)
        elif e.get("scoringPlay") is True and len(parts) > 0:
            bump(pts_h, _pid(parts, 0), hi, e.get("scoreValue") or 0)
            if len(parts) > 1 and re.search("assist", e.get("text") or ""):
                bump(ast_h, _pid(parts, 1), hi, 1)
        elif "Rebound" in tt and len(parts) > 0:
            bump(reb_h, _pid(parts, 0), hi, 1)

    blocks = (summary.get("boxscore") or {}).get("players") or []
    teams = [b["team"]["abbreviation"] for b in blocks]
    rows = []
    for b in blocks:
        t = b["team"]["abbreviation"]
        others = [x for x in teams if x != t]
        opp = others[0] if others else None
        st = b["statistics"][0]
        keys = st["keys"]
        im, ip, ir = keys.index("minutes"), keys.index("points"), keys.index("rebounds")
        ia, ifo = keys.index("assists"), keys.index("fouls")
        ift = keys.index("freeThrowsMade-freeThrowsAttempted")
        for a in st["athletes"]:
            stats = a.get("stats") or []
            if len(stats) == 0:
                continue
            minutes = _tonum_or0(stats[im])
            if not minutes > 0:
                continue
            pid = a["athlete"]["id"]
            pf = _tonum_or0(stats[ifo])
            fl = sorted(fouls.get(pid, []))
            q = [0, 0, 0, 0, 0]
            for x in fl:
                q[x[1]] += 1
            if len(fl) >= 2 and fl[1][1] == 0:
                trig = fl[1][0]
            elif len(fl) >= 3 and fl[2][1] <= 1:
                trig = fl[2][0]
            else:
                trig = None
            sot = None
            if trig is not None:
                cand = [s for s in sub_out.get(pid, []) if trig <= s < 1440]
                sot = min(cand) if cand else None
            bsec = None
            if sot is not None:
                back = [s for s in sub_in.get(pid, []) if sot < s < 1440]
                bsec = (min(back) if back else 1440) - sot
            fta_txt = stats[ift] if stats[ift] is not None else "0-0"
            try:
                fta = _num(fta_txt.split("-")[1])
            except (IndexError, ValueError):
                fta = 0
            rows.append({
                "g": g, "dt": dt, "slate": slate, "id": pid, "nm": a["athlete"]["displayName"],
                "t": t, "opp": opp, "ha": home_away.get(t),
                "pos": ((a["athlete"].get("position") or {}).get("abbreviation") or "F"),
                "st": 1 if a.get("starter") else 0, "min": minutes, "pf": pf, "fta": fta,
                "pts": _tonum_or0(stats[ip]), "reb": _tonum_or0(stats[ir]), "ast": _tonum_or0(stats[ia]),
                "q": q, "hq": _add(q) == pf,
                "ev": {"q1": q[0] >= 2, "h1": (q[0] + q[1]) >= 3, "f": is_ft_event(q),
                       "q3": (q[0] + q[1] + q[2]) >= 4, "p5": pf >= 5, "fo": pf >= 6},
                "tb": trig, "sot": sot,
                "o120": None if trig is None else (sot is not None and (sot - trig) <= 120),
                "bsec": bsec,
                "h": {"p": list(pts_h.get(pid, [0, 0])), "r": list(reb_h.get(pid, [0, 0])),
                      "a": list(ast_h.get(pid, [0, 0]))},
                "ot": maxp > 4,
            })
    return rows


# ---- stage B: strictly-earlier features -------------------------------------------
def _is_hist(r):
    return (r.get("tg") or 0) == 0


def stage_b(rows):
    """rows: stage A rows, target rows (tg: 1) and prior-season rows (pv: 1), any order.

    A row sees only same-player and team games with an earlier tip (dt < its dt) and
    league / fit sums from earlier slates (slate < its slate). A target placed at the
    tip of an existing game therefore gets exactly that game's own as-of features.
    """
    pv = {r["id"]: r for r in rows if r.get("pv") == 1}
    R = [r for r in rows if r.get("pv") != 1]
    H = [r for r in R if _is_hist(r)]

    # league sums per slate
    by_slate = {}
    for r in H:
        s = by_slate.setdefault(r["slate"], {"n": 0, "pf": 0, "mn": 0, "ev": 0, "p5": 0, "tr": 0, "pl": 0})
        s["n"] += 1
        s["pf"] += r["pf"]
        s["mn"] += r["min"]
        s["ev"] += 1 if r["ev"]["f"] else 0
        s["p5"] += 1 if r["pf"] >= 5 else 0
        s["tr"] += 1 if (r["tb"] is not None and r["st"] == 1) else 0
        s["pl"] += 1 if (r["o120"] is True and r["st"] == 1) else 0
    ls_sorted = sorted(by_slate.items())

    # team-games: fouls committed, drawn (the other side's), free-throw attempts
    games = {}
    for r in H:
        tg = games.setdefault(r["g"], {}).setdefault(r["t"], {"g": r["g"], "dt": r["dt"], "t": r["t"], "pf": 0, "fta": 0})
        tg["pf"] += r["pf"]
        tg["fta"] += r["fta"]
    team_games = {}
    for g in sorted(games):
        sides = [games[g][t] for t in sorted(games[g])]
        if len(sides) == 2:
            sides[0]["fd"], sides[1]["fd"] = sides[1]["pf"], sides[0]["pf"]
            for s in sides:
                team_games.setdefault(s["t"], []).append(s)
    for t in team_games:
        team_games[t].sort(key=lambda x: x["dt"])

    def tm(t, dt):
        prior = [x for x in team_games.get(t, []) if x["dt"] < dt]
        if len(prior) == 0:
            return {"n": 0, "pf": None, "fd": None, "fta": None, "ldt": None}
        return {"n": len(prior), "pf": _mean([x["pf"] for x in prior]), "fd": _mean([x["fd"] for x in prior]),
                "fta": _mean([x["fta"] for x in prior]), "ldt": max(x["dt"] for x in prior)}

    slates = sorted({r["slate"] for r in R})
    lgs = {}
    for s in slates:
        acc = {"n": 0, "pf": 0, "mn": 0, "ev": 0, "p5": 0, "tr": 0, "pl": 0}
        for sl, v in ls_sorted:
            if sl < s:
                for k in acc:
                    acc[k] += v[k]
        lgs[s] = acc

    # player pass
    by_id = {}
    for r in R:
        by_id.setdefault(r["id"], []).append(r)
    P = []
    for pid in sorted(by_id):
        seq = sorted(by_id[pid], key=lambda r: (r["dt"], 0 if (r.get("tg") or 0) > 0 else 1))
        s = {"n": 0, "spf": 0, "smin": 0, "nft": 0, "n5": 0, "mins": [], "sts": [], "evs": [],
             "de": [], "dn": [], "ntr": 0, "npl": 0, "ldt": None, "lt": None}
        for r in seq:
            G = lgs[r["slate"]]
            L = G["pf"] / G["mn"] if G["mn"] > 0 else L0_PF_PER_MIN
            las = G["ev"] / G["n"] if G["n"] >= LG_MIN_ROWS else L25
            l5 = G["p5"] / G["n"] if G["n"] >= LG_MIN_ROWS else P5_0
            lpull = G["pl"] / G["tr"] if G["tr"] >= LG_MIN_TRIG else PULL_0
            p = pv.get(r["id"], {"g25": 0, "e25": 0})
            p0 = (p["e25"] + PREV_SEASON_PRIOR * L25) / (p["g25"] + PREV_SEASON_PRIOR)
            b10 = _add(s["mins"]) / len(s["mins"]) if s["n"] >= 5 else None
            if len(s["de"]) >= 1 and len(s["dn"]) >= 1:
                bc = (_mean(s["de"]) - _mean(s["dn"])) * len(s["de"]) / (len(s["de"]) + BC_SHRINK)
            else:
                bc = 0
            a = {
                "n": s["n"], "b10": b10,
                "sr10": (_add(s["sts"]) / len(s["sts"])) if s["n"] >= 1 else None,
                "pf36": 36 * (s["spf"] + PF_PRIOR_MIN * L) / (s["smin"] + PF_PRIOR_MIN),
                "p0": p0,
                "ftr": (s["nft"] + PRIOR_GAMES * p0) / (s["n"] + PRIOR_GAMES),
                "ftrl": (s["nft"] + PRIOR_GAMES * las) / (s["n"] + PRIOR_GAMES),
                "nft": s["nft"], "f10": _add(s["evs"]) if s["evs"] else 0,
                "p5r": (s["n5"] + PRIOR_GAMES * l5) / (s["n"] + PRIOR_GAMES),
                "bc": bc, "nbc": len(s["de"]), "ntr": s["ntr"],
                "pullr": (s["npl"] + PULL_SHRINK * lpull) / (s["ntr"] + PULL_SHRINK),
                "g25": p["g25"], "ldt": s["ldt"], "lt": s["lt"],
                "L": L, "las": las, "l5": l5, "lpull": lpull, "lgn": G["n"],
            }
            out = dict(r)
            out["a"] = a
            out["T"] = tm(r["t"], r["dt"])
            out["O"] = tm(r["opp"], r["dt"])
            P.append(out)
            if _is_hist(r):  # targets never change the state
                s["n"] += 1
                s["spf"] += r["pf"]
                s["smin"] += r["min"]
                s["nft"] += 1 if r["ev"]["f"] else 0
                s["n5"] += 1 if r["pf"] >= 5 else 0
                s["mins"] = (s["mins"] + [r["min"]])[-10:]
                s["sts"] = (s["sts"] + [r["st"]])[-10:]
                s["evs"] = (s["evs"] + [1 if r["ev"]["f"] else 0])[-10:]
                if b10 is not None:
                    (s["de"] if r["ev"]["f"] else s["dn"]).append(r["min"] - b10)
                if r["tb"] is not None:
                    s["ntr"] += 1
                    s["npl"] += 1 if r["o120"] else 0
                s["ldt"] = r["dt"]
                s["lt"] = r["t"]

    # expanding least-squares line: event ~ a0 + b * ftr, fitted on earlier slates only
    fs = {}
    for r in P:
        if _is_hist(r) and r["a"]["n"] >= 5 and r["a"]["b10"] >= FIT_MIN_B10:
            f = fs.setdefault(r["slate"], {"n": 0, "sx": 0, "sy": 0, "sxx": 0, "sxy": 0})
            x = r["a"]["ftr"]
            y = 1 if r["ev"]["f"] else 0
            f["n"] += 1
            f["sx"] += x
            f["sy"] += y
            f["sxx"] += x * x
            f["sxy"] += x if y else 0
    fs_sorted = sorted(fs.items())
    fit = {}
    for s in slates:
        acc = {"n": 0, "sx": 0, "sy": 0, "sxx": 0, "sxy": 0}
        for sl, v in fs_sorted:
            if sl < s:
                for k in acc:
                    acc[k] += v[k]
        if acc["n"] >= FIT_MIN_ROWS:
            b = (acc["sxy"] - acc["sx"] * acc["sy"] / acc["n"]) / (acc["sxx"] - acc["sx"] * acc["sx"] / acc["n"])
            fit[s] = {"n": acc["n"], "b": b, "a0": (acc["sy"] - b * acc["sx"]) / acc["n"]}
        else:
            fit[s] = {"n": acc["n"], "b": 1, "a0": 0}
    for r in P:
        f = fit[r["slate"]]
        r["a"]["pft"] = min(P_CAP, max(P_FLOOR, f["a0"] + f["b"] * r["a"]["ftr"]))
        r["a"]["fit"] = f
    return P


# ---- stage C: shadow rows ----------------------------------------------------------
def stage_c(row):
    """One stage B target row -> one shadow row (None for non-targets)."""
    if row.get("tg") != 1:
        return None
    a, T, O = row["a"], row["T"], row["O"]
    days = None if a["ldt"] is None else (_epoch(row["dt"]) - _epoch(a["ldt"])) / 86400
    odays = None if O["ldt"] is None else (_epoch(row["dt"]) - _epoch(O["ldt"])) / 86400
    lgpf = 240 * a["L"]
    odi = (O["fd"] - lgpf) if O["n"] >= 5 else None
    W = (((T["pf"] + T["fd"] + O["pf"] + O["fd"]) / 2) - 2 * lgpf) if (O["n"] >= 5 and T["n"] >= 5) else None
    ok = a["n"] >= MIN_GAMES_FLAG
    inj = row.get("inj")
    flags = []
    if ok and a["ftr"] >= FT_HI:
        flags.append("FT_HI")
    if ok and a["ftr"] < FT_LO:
        flags.append("FT_LO")
    if ok and a["ftr"] >= FT_HI and row["pos"] == "C":
        flags.append("BIG_FT_HI")
    if ok and a["pf36"] >= PF36_HI:
        flags.append("PF36_HI")
    if ok and a["p5r"] >= P5_HI:
        flags.append("P5_HI")
    if a["ntr"] >= LEASH_N and a["pullr"] >= LEASH_RATE:
        flags.append("LEASH_SHORT")
    if a["nbc"] >= BC_N and a["bc"] <= BC_MIN:
        flags.append("BENCH_COST_HI")
    if odi is not None and odi >= OPP_DRAW_HI:
        flags.append("OPP_DRAW_HI")
    if W is not None and W >= WHISTLE_HI:
        flags.append("WHISTLE_HI")
    if inj == "Out":
        flags.append("LISTED_OUT")
    if inj in ("Questionable", "Doubtful", "Day-To-Day"):
        flags.append("LISTED_UNCERTAIN")
    if row.get("pos_known") is False:
        flags.append("POS_DEFAULTED")
    if a["lt"] is not None and a["lt"] != row["t"]:
        flags.append("TEAM_CHANGED")
    if days is not None and days > STALE_DAYS:
        flags.append("STALE_PLAYER_WINDOW")
    if odays is not None and odays > STALE_DAYS:
        flags.append("STALE_OPP_WINDOW")
    if a["n"] == 0:
        status = "NO_HISTORY"
    elif a["n"] < MIN_GAMES_FLAG:
        status = "THIN_SAMPLE"
    elif (days is not None and days > STALE_DAYS) or (odays is not None and odays > STALE_DAYS):
        status = "OK_STALE"
    else:
        status = "OK"
    seen = [x for x in (a["ldt"], T["ldt"], O["ldt"]) if x is not None]
    smax = max(seen) if seen else None
    return {
        "schema": SCHEMA, "feed": "NBA-09", "sport": "NBA", "shadow_only": True,
        "slate": row["slate"], "game_id": row["g"], "tip_utc": row["dt"], "asof_utc": row.get("forecast_generated"),
        "source_max_game_utc": smax, "leak_ok": (smax is None or smax < row["dt"]),
        "team": row["t"], "opp": row["opp"], "home_away": row.get("ha"), "player_id": row["id"], "player": row["nm"],
        "name_key": name_key(row["nm"]), "pos": row["pos"], "inj_status": inj, "proj_min": r4(row.get("pm")),
        "status": status, "flags": flags, "p_ft_tonight": r4(a["pft"]), "prob_adjustment": 0,
        "features": {
            "n_games": a["n"], "min10": r4(a["b10"]), "start_rate10": r4(a["sr10"]), "pf36": r4(a["pf36"]),
            "ftr": r4(a["ftr"]), "ftr_league_prior": r4(a["ftrl"]), "ft_games": a["nft"], "ft_last10": a["f10"],
            "p5_rate": r4(a["p5r"]), "bench_cost_min": r4(a["bc"]), "bench_cost_n": a["nbc"],
            "trigger_games": a["ntr"], "pull_rate": r4(a["pullr"]), "prior_season_games": a["g25"],
            "prior_rate": r4(a["p0"]), "days_since_last": r4(days),
        },
        "team_ctx": {"n": T["n"], "pf_pg": r4(T["pf"]), "fd_pg": r4(T["fd"]), "fta_pg": r4(T["fta"])},
        "opp_ctx": {"n": O["n"], "pf_pg": r4(O["pf"]), "fd_pg": r4(O["fd"]), "fta_pg": r4(O["fta"]),
                    "draw_idx": r4(odi), "days_since_last": r4(odays)},
        "game_whistle_idx": r4(W),
        "league": {"pf_per_min": r4(a["L"]), "ft_rate": r4(a["las"]), "p5_rate": r4(a["l5"]),
                   "pull_rate": r4(a["lpull"]), "n": a["lgn"]},
        "fit": {"n": a["fit"]["n"], "a0": r4(a["fit"]["a0"]), "b": r4(a["fit"]["b"])},
        "consumer": {"parlay_builder": "ignore", "dabble_builder": "ignore", "prebet_audit": "log", "postmortem": "tag"},
    }


def validate_shadow_row(row):
    """Returns a list of problems; empty means the row may be written."""
    bad = []
    if row.get("schema") != SCHEMA:
        bad.append("schema")
    if row.get("shadow_only") is not True:
        bad.append("shadow_only must be true")
    if row.get("prob_adjustment") != 0:
        bad.append("prob_adjustment must be 0")
    if row.get("leak_ok") is not True:
        bad.append("leak_ok")
    smax = row.get("source_max_game_utc")
    if smax is not None and not smax < row.get("tip_utc", ""):
        bad.append("history is not strictly earlier than the tip")
    if row.get("status") not in KNOWN_STATUS:
        bad.append("status")
    if any(f not in KNOWN_FLAGS for f in row.get("flags", [])):
        bad.append("unknown flag")
    p = row.get("p_ft_tonight")
    if p is None or not (P_FLOOR <= p <= P_CAP):
        bad.append("p_ft_tonight out of range")
    if len(row) != 30 or len(row.get("features", {})) != 16:
        bad.append("key count")
    cons = row.get("consumer", {})
    if cons.get("parlay_builder") != "ignore" or cons.get("dabble_builder") != "ignore":
        bad.append("consumer")
    return bad


# ---- stage D: post-mortem tag -------------------------------------------------------
def stage_d(asof_rows, legs):
    """asof_rows: stage B history rows (realised states + as-of features).
    legs: graded legs {ticker, gid, dt, player, market, thr, side, ask, hit}."""
    pg = {}
    for r in asof_rows:
        if _is_hist(r) and "a" in r:
            pg[r["g"] + "|" + name_key(r["nm"])] = r
    out = []
    for l in legs:
        p = pg.get(l["gid"] + "|" + name_key(l["player"]))
        base = {"schema": PM_SCHEMA, "ticker": l["ticker"], "slate": l["dt"], "game_id": l["gid"]}
        tail = {"market": l["market"], "threshold": l["thr"], "side": l["side"], "ask": l["ask"], "hit": l["hit"]}
        if p is None:
            row = dict(base)
            row["player"] = l["player"]
            row.update(tail)
            row.update({"matched": False, "pm_tag": "unmatched"})
            out.append(row)
            continue
        any_ev = p["ev"]["f"] or p["ev"]["q3"] or p["ev"]["fo"]
        short = p["a"]["b10"] is not None and p["min"] < MIN_SHORT_FRAC * p["a"]["b10"]
        if l["hit"] == 1:
            tag = "hit"
        elif l["side"] != "yes":
            tag = "no_side_miss"
        elif any_ev and short:
            tag = "foul_trouble"
        elif any_ev:
            tag = "foul_event_no_minutes_loss"
        elif short:
            tag = "minutes_short_no_foul"
        else:
            tag = "other_miss"
        q = p["q"]
        row = dict(base)
        row["player_id"] = p["id"]
        row["player"] = l["player"]
        row.update(tail)
        row.update({
            "matched": True, "pf_q1": q[0], "pf_h1": q[0] + q[1], "pf_q3": q[0] + q[1] + q[2], "pf_final": p["pf"],
            "pbp_matches_box": p["hq"], "ev_ft": p["ev"]["f"], "ev_q3_4": p["ev"]["q3"], "fouled_out": p["ev"]["fo"],
            "trigger_sec": p["tb"], "out_within_120s": p["o120"], "bench_sec_h1_ub": p["bsec"],
            "min": p["min"], "min10": r4(p["a"]["b10"]), "min_short": short,
            "pre_p_ft": r4(p["a"]["pft"]), "pre_ftr": r4(p["a"]["ftr"]),
            "pre_flag_ft_hi": (p["a"]["n"] >= MIN_GAMES_FLAG and p["a"]["ftr"] >= FT_HI),
            "pm_tag": tag,
        })
        out.append(row)
    return out


# ---- read-side helpers for the three consumers (all read-only) -------------------
def load_shadow(path):
    """Index a shadow file by (game_id, player_id) and by (slate, name_key).
    Rows that fail validation are dropped, so a bad file degrades to 'no data'."""
    by_id, by_name = {}, {}
    for row in read_jsonl(path):
        if validate_shadow_row(row):
            continue
        by_id[(row["game_id"], row["player_id"])] = row
        by_name[(row["slate"], row["name_key"])] = row
    return by_id, by_name


def audit_note(row):
    """One log line for the pre-bet audit. Never a veto, never a probability."""
    if row is None:
        return "NBA-09 foul trouble: no shadow row"
    f = row["features"]
    return ("NBA-09 foul trouble [shadow, no action]: p_event=%.3f rate=%.3f (%d of %d games) pf36=%.2f "
            "pull=%.2f status=%s flags=%s" % (row["p_ft_tonight"], f["ftr"], f["ft_games"], f["n_games"],
                                               f["pf36"], f["pull_rate"], row["status"], ",".join(row["flags"]) or "-"))


def live_foul_state(q_so_far, period, is_starter=True):
    """Descriptive in-game label for the live board. q_so_far = fouls by period so far.
    Returns the checkpoint reached; the report measured no usable second-half effect
    below four fouls at the half, so this is a label, not a rule."""
    h1 = q_so_far[0] + q_so_far[1]
    total = _add(q_so_far)
    if total >= 6:
        return "FOULED_OUT"
    if total >= 5:
        return "FIVE_FOULS"
    if period <= 2 and h1 >= 4:
        return "FOUR_BY_HALF"
    if period == 1 and q_so_far[0] >= 2:
        return "TWO_IN_Q1"
    if period <= 2 and h1 >= 3:
        return "THREE_BY_HALF"
    if period == 3 and (h1 + q_so_far[2]) >= 4:
        return "FOUR_BY_Q3"
    return "NONE"


# ---- comparison + self-test -------------------------------------------------------
def same(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


def _bkey(r):
    return (r.get("tg") or 0, r["g"], r["id"])


def selftest(tests_dir):
    """Runs every stage on the fixtures and compares with the stored jq outputs."""
    res = {}
    with open(os.path.join(tests_dir, "fixture_summary.json")) as fh:
        done = json.load(fh)
    with open(os.path.join(tests_dir, "fixture_summary_live.json")) as fh:
        live = json.load(fh)
    got_a = stage_a(done) + stage_a(live)
    res["stage_a"] = same(got_a, read_jsonl(os.path.join(tests_dir, "out_stage_a.jsonl")))

    rows = (read_jsonl(os.path.join(tests_dir, "fixture_stage_a_rows.jsonl"))
            + read_jsonl(os.path.join(tests_dir, "fixture_targets.jsonl"))
            + read_jsonl(os.path.join(tests_dir, "fixture_prior.jsonl")))
    got_b = {_bkey(r): r for r in stage_b(rows)}
    want_b = read_jsonl(os.path.join(tests_dir, "out_stage_b.jsonl"))
    res["stage_b"] = all(_bkey(w) in got_b and same(got_b[_bkey(w)], w) for w in want_b)

    got_c = [c for c in (stage_c(w) for w in want_b) if c is not None]
    res["stage_c"] = same(got_c, read_jsonl(os.path.join(tests_dir, "out_stage_c.jsonl")))
    res["stage_c_valid"] = all(validate_shadow_row(c) == [] for c in got_c)

    pm = read_jsonl(os.path.join(tests_dir, "fixture_pm.jsonl"))
    got_d = stage_d([r for r in pm if "ticker" not in r], [r for r in pm if "ticker" in r])
    res["stage_d"] = same(got_d, read_jsonl(os.path.join(tests_dir, "out_stage_d.jsonl")))
    print(json.dumps(res))
    return 0 if all(res.values()) else 1


def main():
    ap = argparse.ArgumentParser(description="CLA-236 foul-trouble rate shadow prototype (NBA-09)")
    ap.add_argument("--selftest", metavar="TESTS_DIR")
    ap.add_argument("--stage", choices=["a", "b", "c", "d"])
    ap.add_argument("--summaries", help="stage a: directory of ESPN summary JSON files")
    ap.add_argument("--rows", help="stage b: stage A rows (JSONL)")
    ap.add_argument("--targets", help="stage b: target rows (JSONL, tg: 1)")
    ap.add_argument("--prior", help="stage b: prior-season rows (JSONL, pv: 1)")
    ap.add_argument("--asof", help="stage c / d: stage B output (JSONL)")
    ap.add_argument("--legs", help="stage d: graded legs (JSONL)")
    ap.add_argument("--out", help="output JSONL (must sit under research/)")
    args = ap.parse_args()
    if args.selftest:
        return selftest(args.selftest)
    if not args.stage:
        ap.print_help()
        return 0
    if not args.out or "research" not in os.path.abspath(args.out).split(os.sep):
        print("refusing: --out must be a path under research/", file=sys.stderr)
        return 2
    if args.stage == "a":
        out = []
        for path in sorted(glob.glob(os.path.join(args.summaries, "*.json"))):
            if path.endswith(".receipt.json"):
                continue
            try:
                with open(path) as fh:
                    out.extend(stage_a(json.load(fh)))
            except (ValueError, KeyError) as exc:  # corrupt or partial file: skip, report
                print("skip %s: %s" % (path, exc), file=sys.stderr)
        write_jsonl(args.out, out)
    elif args.stage == "b":
        rows = read_jsonl(args.rows)
        rows += read_jsonl(args.targets) if args.targets else []
        rows += read_jsonl(args.prior) if args.prior else []
        write_jsonl(args.out, stage_b(rows))
    elif args.stage == "c":
        shadow = [c for c in (stage_c(r) for r in read_jsonl(args.asof)) if c is not None]
        bad = [(c["player_id"], validate_shadow_row(c)) for c in shadow if validate_shadow_row(c)]
        if bad:
            print("refusing to write: %d invalid rows, first %r" % (len(bad), bad[0]), file=sys.stderr)
            return 3
        write_jsonl(args.out, shadow)
    else:
        write_jsonl(args.out, stage_d(read_jsonl(args.asof), read_jsonl(args.legs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

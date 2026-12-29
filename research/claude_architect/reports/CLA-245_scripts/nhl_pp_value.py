#!/usr/bin/env python3
"""CLA-245 / NHL-07: penalty and power-play value shadow feed.

Python port of the jq stage programs in this folder (stage_a .. stage_e).

STATUS: NOT EXECUTED. The research session refused every python3 invocation, so this
file has never run. The jq programs are the tested implementation (64 of 64 assertions,
see tests/assertions_result.json). Before any use run

    python3 nhl_pp_value.py --selftest
    python3 -m unittest test_nhl_pp_value -v

Both compare this port against the jq outputs saved in tests/expected_stage_*.jsonl.

Shadow only: every emitted row carries acted_on = False and stake_usd = 0. Nothing here
places, sizes, vetoes or re-prices a leg. Standard library only; reads JSON / JSONL files;
opens no database and no network connection.
"""
import argparse
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

SCHEMA = "cla245.nhl07.v1"
LEG_SCHEMA = "cla245.nhl07.leg.v1"
ESPN_TO_NHL = {"SJ": "SJS", "TB": "TBL", "LA": "LAK", "NJ": "NJD", "UTAH": "UTA"}
PP_SEC_SCALE = 1.0776      # play-by-play PP seconds / (ESPN skater PP ice time / 5), 306 games
ELIG_GAMES = 10            # player, team and opponent each need this many earlier games
PP_EXPOSED_P = 0.20        # p_pp_point at or above this marks a PP-exposed skater
S1_OPP_PEN = 2.92          # CLA-155 shadow flag S1 (opponent penalties per game, strict <)
S2_PP_RATE = 0.35          # CLA-155 shadow flag S2 (pp_rate, >=)
LABEL_LOW, LABEL_HIGH = 2.88, 3.12
WIDE_QUOTE = 0.05
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
FOLD = {225: 97, 233: 101, 237: 105, 243: 111, 250: 117, 253: 121, 269: 99, 353: 115, 382: 122,
        345: 114, 283: 101, 367: 117, 246: 111, 228: 97, 252: 117, 229: 97, 248: 111, 241: 110,
        263: 99, 322: 108, 324: 110, 357: 116, 271: 100, 318: 108, 232: 101, 235: 101, 239: 105,
        244: 111, 234: 101, 238: 105, 231: 99, 328: 110, 201: 101, 352: 115, 268: 99, 381: 122,
        193: 97, 214: 111, 197: 97, 216: 111}


# ---------------------------------------------------------------- helpers
def jround(x):
    """jq round(): half away from zero (Python round() is half to even)."""
    return math.floor(abs(x) + 0.5) * (1 if x >= 0 else -1)


def rnd(x, places):
    scale = 10 ** places
    return jround(x * scale) / scale


def fold(s):
    return "".join(chr(FOLD.get(ord(c), ord(c))) for c in s)


def _ascii_lower(s):
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in s)


def name_key(s):
    """Letters-only lower-case key of a full name, accents folded."""
    return re.sub("[^a-z]", "", _ascii_lower(fold(s)))


def short_key(s):
    """First initial + surname key, e.g. 'J.T. Compher' and 'J. Compher' -> 'jcompher'."""
    w = _ascii_lower(fold(s)).split(" ")
    return re.sub("[^a-z]", "", w[0][0:1] + "".join(w[1:]))


def team_code(s):
    return ESPN_TO_NHL.get(s, s)


def clock_sec(s):
    m, sec = (s or "0:00").split(":")
    return int(m) * 60 + int(sec)


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------- stage A (NHL play-by-play)
def _situation(side, code):
    if side == "h":
        own_goalie, own_sk, opp_goalie, opp_sk = code[3], int(code[2]), code[0], int(code[1])
    else:
        own_goalie, own_sk, opp_goalie, opp_sk = code[0], int(code[1]), code[3], int(code[2])
    if opp_goalie == "0":
        return "en"
    if own_goalie == "0":
        return "x6"
    if own_sk > opp_sk:
        return "pp"
    if own_sk < opp_sk:
        return "sh"
    return "ev"


_EVENT_TYPES = {"shot-on-goal", "missed-shot", "blocked-shot", "goal", "hit", "faceoff", "takeaway", "giveaway"}
_SHOT_TYPES = {"goal", "shot-on-goal", "missed-shot", "blocked-shot"}
_ID_FIELDS = ("shootingPlayerId", "scoringPlayerId", "assist1PlayerId", "assist2PlayerId", "blockingPlayerId",
              "hittingPlayerId", "hitteePlayerId", "winningPlayerId", "losingPlayerId", "playerId")


def stage_a(game):
    """One NHL API play-by-play game -> game row {id, d, h, a, hg, ag, T, P}."""
    hid = game["homeTeam"]["id"]
    R = {}
    for rs in game["rosterSpots"]:
        R[str(rs["playerId"])] = dict(
            p=rs["playerId"], t="h" if rs["teamId"] == hid else "a", pos=rs["positionCode"],
            n=rs["firstName"]["default"] + " " + rs["lastName"]["default"],
            g=0, a=0, s=0, ppg=0, ppas=0, ppsh=0, ppat=0, ppe=0, she=0, eve=0, pt=0, pd=0, pta=0, pda=0, pim=0)
    plays = [p for p in game["plays"] if p["periodDescriptor"]["periodType"] != "SO"]

    def tm(p):
        m, s = p["timeInPeriod"].split(":")
        return (p["periodDescriptor"]["number"] - 1) * 1200 + int(m) * 60 + int(s)

    def pk(p):
        return "%d|%s" % (p["periodDescriptor"]["number"], p["timeInPeriod"])

    owners = {}
    for p in plays:
        if p["typeDescKey"] == "penalty":
            owners.setdefault(pk(p), set()).add((p.get("details") or {}).get("eventOwnerTeamId"))
    coincidental = {k for k, v in owners.items() if len(v) > 1}

    def pw(p):
        d = p.get("details") or {}
        if pk(p) in coincidental:
            return 0
        if (d.get("descKey") or "") == "fighting":
            return 0
        return {2: 1, 4: 2, 5: 1}.get(d.get("duration"), 0)

    for e in plays:
        d = e.get("details") or {}
        code = e.get("situationCode") or "1551"
        ty = e["typeDescKey"]
        if ty == "penalty":
            w = pw(e)
            ck, dk = str(d.get("committedByPlayerId") or 0), str(d.get("drawnByPlayerId") or 0)
            if ck in R:
                R[ck]["pt"] += w
                R[ck]["pta"] += 1
                R[ck]["pim"] += d.get("duration") or 0
            if dk in R:
                R[dk]["pd"] += w
                R[dk]["pda"] += 1
        elif ty in _EVENT_TYPES:
            for f in _ID_FIELDS:
                if d.get(f) is None:
                    continue
                k = str(d[f])
                if k in R:
                    s = _situation(R[k]["t"], code)
                    if s == "pp":
                        R[k]["ppe"] += 1
                    elif s == "sh":
                        R[k]["she"] += 1
                    elif s == "ev":
                        R[k]["eve"] += 1
            if ty in _SHOT_TYPES:
                k = str(d.get("shootingPlayerId") or d.get("scoringPlayerId") or 0)
                if k in R:
                    s = _situation(R[k]["t"], code)
                    if s == "pp":
                        R[k]["ppat"] += 1
                    if ty in ("goal", "shot-on-goal"):
                        R[k]["s"] += 1
                        if s == "pp":
                            R[k]["ppsh"] += 1
                    if ty == "goal":
                        R[k]["g"] += 1
                        if s == "pp":
                            R[k]["ppg"] += 1
                        for f in ("assist1PlayerId", "assist2PlayerId"):
                            if d.get(f) is None:
                                continue
                            ak = str(d[f])
                            if ak in R:
                                R[ak]["a"] += 1
                                if s == "pp":
                                    R[ak]["ppas"] += 1
    T = dict(pp_h=0, pp_a=0)
    for i in range(len(plays) - 1):
        code = plays[i].get("situationCode") or "1551"
        dt = tm(plays[i + 1]) - tm(plays[i])
        if dt > 0 and code[0] == "1" and code[3] == "1":
            if int(code[2]) > int(code[1]):
                T["pp_h"] += dt
            elif int(code[1]) > int(code[2]):
                T["pp_a"] += dt
    pens = [("h" if (p.get("details") or {}).get("eventOwnerTeamId") == hid else "a", pw(p))
            for p in plays if p["typeDescKey"] == "penalty"]
    goals = []
    for p in plays:
        if p["typeDescKey"] == "goal":
            sd = "h" if (p.get("details") or {}).get("eventOwnerTeamId") == hid else "a"
            goals.append((sd, _situation(sd, p.get("situationCode") or "1551")))
    for sd in ("h", "a"):
        T["pen_" + sd] = sum(w for s, w in pens if s == sd)
        T["pna_" + sd] = sum(1 for s, _ in pens if s == sd)
        T["ppg_" + sd] = sum(1 for s, st in goals if s == sd and st == "pp")
        T["shg_" + sd] = sum(1 for s, st in goals if s == sd and st == "sh")
    return dict(id=game["id"], d=game["gameDate"], h=game["homeTeam"]["abbrev"], a=game["awayTeam"]["abbrev"],
                hg=game["homeTeam"]["score"], ag=game["awayTeam"]["score"], T=T, P=list(R.values()))


# ---------------------------------------------------------------- stage A2 (ESPN summary fallback)
def stage_a2(summary):
    """One ESPN NHL summary -> game row with ESPN ids, or None when the game is not final."""
    comp = summary["header"]["competitions"][0]
    if comp["status"]["type"]["name"] != "STATUS_FINAL":
        return None
    H = [c for c in comp["competitors"] if c["homeAway"] == "home"][0]
    A = [c for c in comp["competitors"] if c["homeAway"] == "away"][0]
    hid = H["team"]["id"]
    plays = [p for p in (summary.get("plays") or []) if ((p.get("period") or {}).get("displayValue") or "") != "SO"]
    pens = [p for p in plays if (p.get("type") or {}).get("penaltyMinutes") is not None]

    def pk(p):
        return "%s|%s" % (p["period"]["number"], p["clock"]["displayValue"])

    owners = {}
    for p in pens:
        owners.setdefault(pk(p), set()).add(p["team"]["id"])
    coincidental = {k for k, v in owners.items() if len(v) > 1}

    def pw(p):
        m = float(p["type"]["penaltyMinutes"])
        if pk(p) in coincidental:
            return 0
        if p["type"].get("text") == "Fighting":
            return 0
        return {2: 1, 4: 2, 5: 1}.get(m, 0)

    R = {}
    for team in summary["boxscore"]["players"]:
        tid = team["team"]["id"]
        for grp in team["statistics"]:
            if grp["name"] not in ("forwards", "defenses"):
                continue
            K = grp["keys"]
            for ath in grp["athletes"]:
                S = ath.get("stats") or []
                if not S:
                    continue
                R[ath["athlete"]["id"]] = dict(
                    en=ath["athlete"]["id"], nm=ath["athlete"]["displayName"], sn=ath["athlete"]["shortName"],
                    t="h" if tid == hid else "a", pos="D" if grp["name"] == "defenses" else "F",
                    g=int(S[K.index("goals")]), a=int(S[K.index("assists")]), s=int(S[K.index("shotsTotal")]),
                    pptoi=clock_sec(S[K.index("powerPlayTimeOnIce")]), shtoi=clock_sec(S[K.index("shortHandedTimeOnIce")]),
                    pim=int(S[K.index("penaltyMinutes")]), ppg=0, ppas=0, pt=0, pd=0)
    for e in plays:
        ty = e.get("type") or {}
        parts = e.get("participants") or []
        if ty.get("penaltyMinutes") is not None:
            w = pw(e)
            if (ty.get("penaltyType") or "") != "Bench":
                ck = parts[0]["athlete"]["id"] if len(parts) > 0 else None
                dk = parts[1]["athlete"]["id"] if len(parts) > 1 else None
                if ck in R:
                    R[ck]["pt"] += w
                if dk in R:
                    R[dk]["pd"] += w
        elif ty.get("text") == "Goal" and ((e.get("strength") or {}).get("abbreviation") or "") == "power-play":
            for q in parts:
                k = q["athlete"]["id"]
                if k in R:
                    if q.get("type") == "scorer":
                        R[k]["ppg"] += 1
                    elif q.get("type") == "assister":
                        R[k]["ppas"] += 1
    goals = [("h" if p["team"]["id"] == hid else "a", (p.get("strength") or {}).get("abbreviation") or "")
             for p in plays if (p.get("type") or {}).get("text") == "Goal"]
    pen_rows = [("h" if p["team"]["id"] == hid else "a", pw(p)) for p in pens]

    def tstat(tid, name):
        for t in summary["boxscore"].get("teams") or []:
            if t["team"]["id"] == tid:
                for st in t["statistics"]:
                    if st["name"] == name:
                        v = float(st["displayValue"])
                        return int(v) if v == int(v) else v
        return None

    utc = datetime.strptime(comp["date"][0:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    T = {}
    for sd, team in (("h", H), ("a", A)):
        T["pp_" + sd] = jround(sum(p["pptoi"] for p in R.values() if p["t"] == sd) / 5)
        T["pen_" + sd] = sum(w for s, w in pen_rows if s == sd)
        T["pna_" + sd] = sum(1 for s, _ in pen_rows if s == sd)
        T["ppg_" + sd] = sum(1 for s, st in goals if s == sd and st == "power-play")
        T["shg_" + sd] = sum(1 for s, st in goals if s == sd and st == "short-handed")
        T["ppo_" + sd] = tstat(team["team"]["id"], "powerPlayOpportunities")
        T["tppg_" + sd] = tstat(team["team"]["id"], "powerPlayGoals")
    return dict(eid=summary["header"]["id"], src="espn", utc=comp["date"],
                d=(utc - timedelta(seconds=28800)).strftime("%Y-%m-%d"),
                h=team_code(H["team"]["abbreviation"]), a=team_code(A["team"]["abbreviation"]),
                hg=int(H["score"]), ag=int(A["score"]), T=T, P=list(R.values()))


# ---------------------------------------------------------------- stage A3 (ESPN row -> NHL ids)
def stage_a3(espn_rows, box_rows):
    """Attach NHL player ids to ESPN rows using the official box score of the same game.

    box_rows: {bx, gid, d, start, h, a, hg, ag, P: [{p, sn, t, pos, g, a, pts, ppg, pim, s}]}.
    Unresolved skaters are dropped from P and listed in chk.unres.
    """
    out = []
    for e in espn_rows:
        cands = [b for b in box_rows if b["h"] == e["h"] and b["a"] == e["a"] and b["start"][0:16] == e["utc"][0:16]]
        if not cands:
            continue
        b = cands[0]
        seen = {}
        for r in b["P"]:
            seen.setdefault(r["t"] + "|" + r["pos"] + "|" + short_key(r["sn"]), []).append(r)
        by_key = {k: v[0] for k, v in seen.items() if len(v) == 1}
        resolved, statline, unres, pts_bad, ppg_bad = [], [], [], 0, 0
        for q in e["P"]:
            r = by_key.get(q["t"] + "|" + q["pos"] + "|" + short_key(q["sn"]))
            if r is None:
                c = [x for x in b["P"] if x["t"] == q["t"] and short_key(x["sn"]) == short_key(q["sn"])
                     and x["g"] == q["g"] and x["a"] == q["a"] and x["s"] == q["s"] and x["pim"] == q["pim"]]
                if len(c) == 1:
                    r = c[0]
                    statline.append(q["nm"])
            if r is None:
                unres.append(q["nm"])
                continue
            pts_bad += int(q["g"] + q["a"] != r["pts"])
            ppg_bad += int(q["ppg"] != r["ppg"])
            resolved.append(dict(p=r["p"], t=q["t"], pos=q["pos"], n=q["nm"], g=r["g"], a=r["a"], s=r["s"],
                                 ppg=q["ppg"], ppas=q["ppas"], pt=q["pt"], pd=q["pd"], pim=r["pim"], pptoi=q["pptoi"]))
        T = dict(e["T"])
        T["pp_h"] = jround(e["T"]["pp_h"] * PP_SEC_SCALE)
        T["pp_a"] = jround(e["T"]["pp_a"] * PP_SEC_SCALE)
        ids = [x["p"] for x in resolved]
        out.append(dict(id=b["gid"], d=b["d"], h=e["h"], a=e["a"], hg=b["hg"], ag=b["ag"], src="espn+box",
                        eid=e["eid"], start=b["start"], T=T, P=resolved,
                        chk=dict(esp=len(e["P"]), box=len(b["P"]), via_statline=statline, unres=unres,
                                 dup_ids=len(ids) - len(set(ids)), pts_bad=pts_bad, ppg_bad=ppg_bad)))
    return out


# ---------------------------------------------------------------- stage B (as-of state)
def _league(st, d):
    lo = (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=30)).strftime("%Y-%m-%d")
    w = [x for x in st["LD"] if x["d"] >= lo]
    wtg = sum(x["tg"] for x in w)
    LG = st["LG"]
    L = dict(lps=LG["pps"] / LG["tg"] if LG["tg"] >= 60 else 290,
             lpc=LG["ppg"] / LG["pps"] if LG["pps"] >= 20000 else 0.0021,
             lpen=LG["pen"] / LG["tg"] if LG["tg"] >= 60 else 3.2)
    L["lpen30"] = sum(x["pen"] for x in w) / wtg if wtg >= 60 else L["lpen"]
    L["lps30"] = sum(x["pps"] for x in w) / wtg if wtg >= 60 else L["lps"]
    L["n30"] = wtg
    return L


def _team(st, t, L):
    T = st["TM"].get(t) or dict(n=0, pps=0, pks=0, ppg=0, pkg=0, pen=0, drw=0)
    return dict(n=T["n"], pps=(T["pps"] + 10 * L["lps"]) / (T["n"] + 10), pks=(T["pks"] + 10 * L["lps"]) / (T["n"] + 10),
                ppc=(T["ppg"] + 3000 * L["lpc"]) / (T["pps"] + 3000), pkc=(T["pkg"] + 3000 * L["lpc"]) / (T["pks"] + 3000),
                pen=(T["pen"] + 10 * L["lpen"]) / (T["n"] + 10), drw=(T["drw"] + 10 * L["lpen"]) / (T["n"] + 10),
                last=T.get("last"), ne=T.get("ne", 0))


def _pos_mean(st, pos, f, default):
    q = st["LP"][pos]
    return q[f] / q["n"] if q["n"] >= 300 else default


def _matchup(st, h, a, L):
    H, A = _team(st, h, L), _team(st, a, L)
    sh, sa = (H["pps"] + A["pks"]) / 2, (A["pps"] + H["pks"]) / 2
    return dict(H=H, A=A, sh=sh, sa=sa, xh=sh * H["ppc"] * A["pkc"] / L["lpc"], xa=sa * A["ppc"] * H["pkc"] / L["lpc"])


def _game_feat(m, L):
    x = m["xh"] + m["xa"]
    return dict(xpen=(m["H"]["pen"] + m["A"]["drw"]) / 2 + (m["A"]["pen"] + m["H"]["drw"]) / 2, xpps=m["sh"] + m["sa"],
                xppg=x, p_ppg1=1 - math.exp(-x), p_ppg3=1 - math.exp(-x) * (1 + x + x * x / 2),
                lpen=L["lpen"], lps=L["lps"], lpc=L["lpc"], lpen30=L["lpen30"], lps30=L["lps30"])


def _player_feat(st, pid, pos, own, opp, sec, xg, L):
    c = st["PL"].get(pid) or dict(n=0, ppp=0, pt=0, pd=0, pim=0, pts=0, ne=0)
    l1 = _pos_mean(st, pos, "ppp", 0.11 if pos == "F" else 0.07)
    l4 = _pos_mean(st, pos, "pt", 0.17)
    l5 = _pos_mean(st, pos, "pd", 0.17)
    l6 = _pos_mean(st, pos, "pts", 0.55 if pos == "F" else 0.3)
    pppr = (c["ppp"] + 8 * l1) / (c["n"] + 8)
    M = sec / own["pps"] * opp["pkc"] / L["lpc"]
    return dict(n=c["n"], ne=c.get("ne", 0), pppr=pppr, M=M, ppx=pppr * M, dppx=pppr * (M - 1),
                p_ppp1=1 - math.exp(-pppr), p_ppp1_m=1 - math.exp(-pppr * M), base_ppp1=1 - math.exp(-l1),
                ppshare=(c["ppp"] + 8 * l1) / (c["pts"] + 8 * l6), ptr=(c["pt"] + 10 * l4) / (c["n"] + 10),
                pdr=(c["pd"] + 10 * l5) / (c["n"] + 10), open=opp["pen"], open_rel=opp["pen"] / L["lpen30"],
                tdrw=own["drw"], opkc=opp["pkc"] / L["lpc"], tppc=own["ppc"] / L["lpc"], xsec=sec, xppg=xg)


def stage_b(rows):
    """Game rows (stage A / A3) plus slate targets (tg == 1) -> history rows, slate rows, end state.

    A game enters the sums only after every row of its date is written, and games dated on or
    after the slate date are ignored, so every feature uses strictly earlier dates.
    """
    targets = [r for r in rows if "tg" in r]
    sd = targets[0]["d"] if targets else "9999-12-31"
    games = sorted((r for r in rows if "T" in r and r["d"] < sd), key=lambda g: (g["d"], g["id"]))
    zero_lp = lambda: dict(n=0, ppp=0, pt=0, pd=0, pts=0)
    st = dict(PL={}, TM={}, LG=dict(tg=0, pps=0, ppg=0, pen=0), LP=dict(F=zero_lp(), D=zero_lp()), LD=[])
    out = []
    for d in sorted({g["d"] for g in games}):
        day = [g for g in games if g["d"] == d]
        L = _league(st, d)
        for g in day:
            m = _matchup(st, g["h"], g["a"], L)
            src = g.get("src") or "pbp"
            T = g["T"]
            out.append(dict(kind="g", gid=g["id"], d=g["d"], h=g["h"], a=g["a"], src=src, tot=g["hg"] + g["ag"],
                            nh=m["H"]["n"], na=m["A"]["n"], f=_game_feat(m, L),
                            R=dict(pen=T["pen_h"] + T["pen_a"], pps=T["pp_h"] + T["pp_a"],
                                   ppg=T["ppg_h"] + T["ppg_a"], shg=T["shg_h"] + T["shg_a"])))
            for p in g["P"]:
                if p["pos"] == "G":
                    continue
                pos = "D" if p["pos"] == "D" else "F"
                q = (m["H"], m["A"], m["sh"], m["xh"], g["h"], g["a"]) if p["t"] == "h" else \
                    (m["A"], m["H"], m["sa"], m["xa"], g["a"], g["h"])
                out.append(dict(kind="p", gid=g["id"], d=g["d"], p=p["p"], nm=p["n"], pos=pos, T=q[4], O=q[5],
                                hm=1 if p["t"] == "h" else 0, tn=q[0]["n"], on=q[1]["n"], src=src,
                                y=dict(g=p["g"], a=p["a"], pts=p["g"] + p["a"], ppp=p["ppg"] + p["ppas"], pt=p["pt"], pd=p["pd"]),
                                f=_player_feat(st, str(p["p"]), pos, q[0], q[1], q[2], q[3], L)))
        for g in day:
            e1 = 0 if (g.get("src") or "pbp") == "pbp" else 1
            T = g["T"]
            for team, own, opp in ((g["h"], "h", "a"), (g["a"], "a", "h")):
                c = st["TM"].get(team) or dict(n=0, pps=0, pks=0, ppg=0, pkg=0, pen=0, drw=0, ne=0)
                st["TM"][team] = dict(n=c["n"] + 1, pps=c["pps"] + T["pp_" + own], pks=c["pks"] + T["pp_" + opp],
                                      ppg=c["ppg"] + T["ppg_" + own], pkg=c["pkg"] + T["ppg_" + opp],
                                      pen=c["pen"] + T["pen_" + own], drw=c["drw"] + T["pen_" + opp],
                                      ne=c.get("ne", 0) + e1, last=g["d"])
            LG = st["LG"]
            st["LG"] = dict(tg=LG["tg"] + 2, pps=LG["pps"] + T["pp_h"] + T["pp_a"],
                            ppg=LG["ppg"] + T["ppg_h"] + T["ppg_a"], pen=LG["pen"] + T["pen_h"] + T["pen_a"])
            for p in g["P"]:
                if p["pos"] == "G":
                    continue
                k, pos = str(p["p"]), ("D" if p["pos"] == "D" else "F")
                c = st["PL"].get(k) or dict(n=0, ppp=0, pt=0, pd=0, pim=0, pts=0, ne=0)
                ppp = p["ppg"] + p["ppas"]
                st["PL"][k] = dict(n=c["n"] + 1, nm=p["n"], pos=pos, ppp=c["ppp"] + ppp, pt=c["pt"] + p["pt"],
                                   pd=c["pd"] + p["pd"], pim=c["pim"] + p["pim"], pts=c["pts"] + p["g"] + p["a"],
                                   ne=c.get("ne", 0) + e1, last=g["d"])
                lp = st["LP"][pos]
                st["LP"][pos] = dict(n=lp["n"] + 1, ppp=lp["ppp"] + ppp, pt=lp["pt"] + p["pt"], pd=lp["pd"] + p["pd"],
                                     pts=lp["pts"] + p["g"] + p["a"])
        st["LD"].append(dict(d=d, tg=2 * len(day), pen=sum(g["T"]["pen_h"] + g["T"]["pen_a"] for g in day),
                             pps=sum(g["T"]["pp_h"] + g["T"]["pp_a"] for g in day),
                             ppg=sum(g["T"]["ppg_h"] + g["T"]["ppg_a"] for g in day)))
    L = _league(st, sd)
    thru = st["LD"][-1]["d"] if st["LD"] else None
    first = {}
    for t in targets:
        first.setdefault(t["g"], t)
    for gkey in sorted(first):
        t = first[gkey]
        h, a = (t["t"], t["opp"]) if t["ha"] == "home" else (t["opp"], t["t"])
        m = _matchup(st, h, a, L)
        out.append(dict(kind="sg", gid=int(t["g"]), d=sd, start=t["start"], h=h, a=a, nh=m["H"]["n"], na=m["A"]["n"],
                        last_h=m["H"]["last"], last_a=m["A"]["last"], ne_h=m["H"]["ne"], ne_a=m["A"]["ne"],
                        state_through=thru, f=_game_feat(m, L)))
    for t in targets:
        h, a = (t["t"], t["opp"]) if t["ha"] == "home" else (t["opp"], t["t"])
        m = _matchup(st, h, a, L)
        c = st["PL"].get(str(t["id"]))
        pos = c["pos"] if c else "F"
        q = (m["H"], m["A"], m["sh"], m["xh"]) if t["ha"] == "home" else (m["A"], m["H"], m["sa"], m["xa"])
        out.append(dict(kind="sp", gid=int(t["g"]), d=sd, start=t["start"], p=int(t["id"]), nm=t["nm"], pos=pos,
                        known=c is not None, T=t["t"], O=t["opp"], hm=1 if t["ha"] == "home" else 0,
                        tn=q[0]["n"], on=q[1]["n"], last=c["last"] if c else None, state_through=thru,
                        pgen=t.get("pgen"), pm=t.get("pm"), pp=t.get("pp"),
                        f=_player_feat(st, str(t["id"]), pos, q[0], q[1], q[2], q[3], L)))
    out.append(dict(kind="final", state_through=thru, PL=st["PL"], TM=st["TM"], LG=st["LG"], LP=st["LP"], LD=st["LD"]))
    return out


# ---------------------------------------------------------------- stage C (shadow rows)
def _tail(pmf, k):
    return None if pmf is None else rnd(sum(pmf[k:]), 5)


def stage_c(rows):
    """Stage B rows of kind sg / sp / final -> shadow rows (schema cla245.nhl07.v1)."""
    F = [r for r in rows if r["kind"] == "final"][0]
    lp = F["LG"]["pen"] / F["LG"]["tg"] if F["LG"]["tg"] > 0 else 3.2
    order = sorted(((v["pen"] + 10 * lp) / (v["n"] + 10), t) for t, v in F["TM"].items())
    rank = {t: i + 1 for i, (_, t) in enumerate(order)}
    nt, k3 = len(rank), len(rank) // 3

    def rank_label(t):
        k = rank.get(t)
        if k is None:
            return None
        return "low" if k <= k3 else ("high" if k > nt - k3 else "mid")

    sg = [r for r in rows if r["kind"] == "sg"]
    drift = sg[0]["f"]["lpen30"] / sg[0]["f"]["lpen"] if sg else 1
    out = []
    for r in rows:
        f = r.get("f")
        if r["kind"] == "sg":
            el = r["nh"] >= ELIG_GAMES and r["na"] >= ELIG_GAMES
            out.append(dict(
                schema=SCHEMA, kind="game", sport="NHL", slate_date=r["d"], event_id=r["gid"], start_utc=r["start"],
                home=r["h"], away=r["a"], state_through=r["state_through"], home_prior_games=r["nh"],
                away_prior_games=r["na"], home_last_game=r["last_h"], away_last_game=r["last_a"],
                home_fallback_games=r["ne_h"], away_fallback_games=r["ne_a"], eligible=el,
                status="ok" if el else "thin_history",
                features=dict(exp_penalties=rnd(f["xpen"] * f["lpen30"] / f["lpen"], 3), exp_penalties_cum=rnd(f["xpen"], 3),
                              exp_pp_seconds=rnd(f["xpps"], 3), exp_pp_goals=rnd(f["xppg"], 3),
                              home_pen_rank=rank.get(r["h"]), away_pen_rank=rank.get(r["a"]),
                              league_pen_30d=rnd(f["lpen30"], 5), league_pen_cum=rnd(f["lpen"], 5),
                              league_drift_pen=rnd(f["lpen30"] / f["lpen"], 5), league_drift_sec=rnd(f["lps30"] / f["lps"], 5)),
                probs=dict(p_pp_goals_ge1=rnd(f["p_ppg1"], 5), p_pp_goals_ge3=rnd(f["p_ppg3"], 5), skill_vs_base_rate="none"),
                flags=[], acted_on=False, stake_usd=0))
        elif r["kind"] == "sp":
            el = f["n"] >= ELIG_GAMES and r["tn"] >= ELIG_GAMES and r["on"] >= ELIG_GAMES
            px = el and f["p_ppp1"] >= PP_EXPOSED_P
            s1 = el and f["open"] < S1_OPP_PEN
            s2 = el and f["pppr"] >= S2_PP_RATE
            label = "low" if f["open"] < LABEL_LOW else ("high" if f["open"] >= LABEL_HIGH else "mid")
            flags = [n for n, on in (("PP_EXPOSED", px), ("S1_OPP_LOW_PEN", s1), ("S2_PP_PRODUCER", s2)) if on]
            out.append(dict(
                schema=SCHEMA, kind="player", sport="NHL", slate_date=r["d"], event_id=r["gid"], start_utc=r["start"],
                player_id=r["p"], player=r["nm"], team=r["T"], opp=r["O"], home=r["hm"] == 1, position=r["pos"],
                prior_games=f["n"], team_prior_games=r["tn"], opp_prior_games=r["on"], player_last_game=r["last"],
                state_through=r["state_through"], fallback_games=f["ne"], eligible=el,
                status="unknown_player" if not r["known"] else ("ok" if el else "thin_history"),
                features=dict(pp_rate=rnd(f["pppr"], 5), pp_matchup_mult=rnd(f["M"], 5), pp_exp_points=rnd(f["ppx"], 5),
                              pp_point_share=rnd(f["ppshare"], 5), pen_taken_rate=rnd(f["ptr"], 5),
                              pen_drawn_rate=rnd(f["pdr"], 5), pen_net_rate=rnd(f["pdr"] - f["ptr"], 5),
                              opp_pen_rate=rnd(f["open"], 5), opp_pen_rel=rnd(f["open_rel"], 5), opp_pen_label=label,
                              opp_pen_rank=rank.get(r["O"]), opp_pen_label_rank=rank_label(r["O"]),
                              team_pen_drawn_rate=rnd(f["tdrw"], 5), opp_pk_index=rnd(f["opkc"], 5),
                              team_pp_index=rnd(f["tppc"], 5), exp_pp_seconds_team=rnd(f["xsec"], 3)),
                probs=dict(p_pp_point=rnd(f["p_ppp1"], 5), p_pp_point_drift_adj=rnd(1 - math.exp(-f["pppr"] * drift), 5),
                           p_pp_point_position_base=rnd(f["base_ppp1"], 5)),
                prod=dict(generated_utc=r.get("pgen"), points_mean=None if r.get("pm") is None else rnd(r["pm"], 5),
                          p_points_ge1=_tail(r.get("pp"), 1), p_points_ge2=_tail(r.get("pp"), 2), p_points_ge3=_tail(r.get("pp"), 3)),
                audit=dict(pp_exposed=px, s1_opp_low_pen=s1, s2_pp_producer=s2, pp_unit_key="%d|%s" % (r["gid"], r["T"])),
                flags=flags, acted_on=False, stake_usd=0))
    return out


# ---------------------------------------------------------------- stage D (leg rows)
def stage_d(shadow_rows, tracker_rows):
    """Shadow player rows + last pre-game tracker rows -> leg rows (schema cla245.nhl07.leg.v1).

    tracker_rows: {l, k, ev, pl, tm, eg, tip, sd, th, ask, bid, mp, cp, t, pretip}.
    """
    players = [r for r in shadow_rows if r.get("kind") == "player"]
    by_key = {r["team"] + "|" + name_key(r["player"]): r for r in players}
    sd = players[0]["slate_date"]
    token = sd[2:4] + MONTHS[int(sd[5:7]) - 1] + sd[8:10]
    out = []
    for l in tracker_rows:
        if "l" not in l or token not in l["ev"]:
            continue
        team = team_code(l["tm"])
        r = by_key.get(team + "|" + name_key(l["pl"]))
        width = l["ask"] - l["bid"]
        yes = l["sd"] == "yes"
        aud = (r or {}).get("audit") or {}
        flags = []
        if yes:
            flags.append("PROT_REQUIRED")
        if yes and l["th"] == 1 and aud.get("s2_pp_producer"):
            flags.append("S2_YES_FLOOR_PP_PRODUCER")
        if l["sd"] == "no" and aud.get("pp_exposed"):
            flags.append("PP_EXPOSED_NO")
        if rnd(width, 4) >= WIDE_QUOTE:      # compare the rounded width: 0.85 - 0.80 is 0.0499999... in floats
            flags.append("WIDE_QUOTE")
        if not l["pretip"]:
            flags.append("QUOTE_AFTER_START")
        if r is None:
            flags.append("NO_FEATURE_JOIN")
        feat, probs = (r or {}).get("features") or {}, (r or {}).get("probs") or {}
        out.append(dict(
            schema=LEG_SCHEMA, kind="leg", sport="NHL", slate_date=sd, leg_id=l["l"], ticker=l["k"], book="kalshi",
            market="player_points", espn_event_id=l["eg"], event_id=(r or {}).get("event_id"),
            player_id=(r or {}).get("player_id"), player=l["pl"], team=team, side=l["sd"], rung=l["th"],
            ask=l["ask"], bid=l["bid"], quote_width=rnd(width, 4), mid=rnd((l["ask"] + l["bid"]) / 2, 4),
            model_p=l.get("mp"), cal_p=l.get("cp"), quote_time=l["t"], tip=l["tip"], quote_after_start=not l["pretip"],
            joined=r is not None, eligible=bool((r or {}).get("eligible")), p_pp_point=probs.get("p_pp_point"),
            pp_rate=feat.get("pp_rate"), pp_point_share=feat.get("pp_point_share"), opp_pen_rate=feat.get("opp_pen_rate"),
            opp_pen_label=feat.get("opp_pen_label"), opp_pen_rank=feat.get("opp_pen_rank"),
            opp_pen_label_rank=feat.get("opp_pen_label_rank"), pp_unit_key=aud.get("pp_unit_key"), prot_required=yes,
            flags=flags, advice="log_only", acted_on=False, stake_usd=0))
    return out


# ---------------------------------------------------------------- stage E (post-mortem tag)
def post_mortem_tag(leg):
    """leg: {sd, th, w, ypts, yppp}. Returns PP_DRIVEN / EVEN_STRENGTH / YES_MISS_NO_PP_POINT / YES_MISS / None."""
    if leg["w"] == 1:
        return None
    if leg["sd"] == "no":
        return "PP_DRIVEN" if leg["ypts"] - leg["yppp"] < leg["th"] else "EVEN_STRENGTH"
    return "YES_MISS_NO_PP_POINT" if leg["yppp"] == 0 and leg["ypts"] < leg["th"] else "YES_MISS"


def stage_e(legs):
    return [dict(l, post_mortem_tag=post_mortem_tag(l)) for l in legs if l.get("j")]


def pp_unit_stacks(leg_rows):
    """Ticket-level helper for the pre-bet audit: PP-exposed NO legs grouped by game and team."""
    groups = {}
    for r in leg_rows:
        if r["side"] == "no" and "PP_EXPOSED_NO" in r["flags"] and r.get("pp_unit_key"):
            groups.setdefault(r["pp_unit_key"], set()).add(r["player"])
    return {k: sorted(v) for k, v in groups.items() if len(v) >= 2}


# ---------------------------------------------------------------- row validator
def validate_row(row):
    """Return a list of problems; an empty list means the row is consumable."""
    bad = []
    kind = row.get("kind")
    want = LEG_SCHEMA if kind == "leg" else SCHEMA
    if row.get("schema") != want:
        bad.append("schema")
    if kind not in ("game", "player", "leg"):
        bad.append("kind")
    if row.get("acted_on") is not False or row.get("stake_usd") != 0:
        bad.append("shadow rows must have acted_on false and stake_usd 0")
    if row.get("sport") != "NHL":
        bad.append("sport")
    if kind == "player":
        for k in ("p_pp_point", "p_pp_point_drift_adj", "p_pp_point_position_base"):
            v = (row.get("probs") or {}).get(k)
            if v is None or not 0 <= v <= 1:
                bad.append("probs." + k)
        if row.get("flags") and not row.get("eligible"):
            bad.append("flag on an ineligible row")
    if kind == "leg":
        if row.get("prot_required") != (row.get("side") == "yes"):
            bad.append("prot_required must equal side == yes")
        if row.get("advice") != "log_only":
            bad.append("advice")
    return bad


# ---------------------------------------------------------------- self-test against the jq goldens
def same(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a is b or a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


def selftest(tests_dir):
    j = lambda name: os.path.join(tests_dir, name)
    with open(j("fixture_pbp_game.json"), encoding="utf-8") as fh:
        pbp = json.load(fh)
    with open(j("fixture_espn_summary.json"), encoding="utf-8") as fh:
        espn = json.load(fh)
    b_in = read_jsonl(j("fixture_stage_b_inputs.jsonl"))
    c_out = stage_c(read_jsonl(j("fixture_stage_c_rows.jsonl")))
    checks = [
        ("stage_a", same([stage_a(pbp)], read_jsonl(j("expected_stage_a.jsonl")))),
        ("stage_a2", same([stage_a2(espn)], read_jsonl(j("expected_stage_a2.jsonl")))),
        ("stage_b", same(stage_b(b_in), read_jsonl(j("expected_stage_b.jsonl")))),
        ("stage_b_leak_canary", same(stage_b(b_in + read_jsonl(j("fixture_future_games.jsonl"))),
                                     read_jsonl(j("expected_stage_b.jsonl")))),
        ("stage_c", same(c_out, read_jsonl(j("expected_stage_c.jsonl")))),
        ("stage_d", same(stage_d(c_out, read_jsonl(j("fixture_legs.jsonl"))), read_jsonl(j("expected_stage_d.jsonl")))),
        ("stage_e", same(stage_e(read_jsonl(j("fixture_settled_legs.jsonl"))), read_jsonl(j("expected_stage_e.jsonl")))),
        ("validator", all(not validate_row(r) for r in c_out)),
    ]
    for name, ok in checks:
        print("%-22s %s" % (name, "ok" if ok else "FAIL"))
    return all(ok for _, ok in checks)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true", help="compare every stage with the jq goldens in tests/")
    ap.add_argument("--stage", choices=["b", "c", "d"], help="run one stage on JSONL inputs")
    ap.add_argument("--inputs", nargs="*", default=[], help="JSONL input files (stage d: shadow rows first, tracker rows second)")
    ap.add_argument("--out", help="JSONL output path (must be under research/claude_architect/reports/)")
    args = ap.parse_args(argv)
    here = os.path.dirname(os.path.abspath(__file__))
    if args.selftest:
        return 0 if selftest(os.path.join(here, "tests")) else 1
    if not args.stage or not args.out:
        ap.print_help()
        return 2
    if "research/claude_architect/reports/" not in os.path.abspath(args.out).replace(os.sep, "/"):
        print("refusing to write outside research/claude_architect/reports/", file=sys.stderr)
        return 2
    rows = [r for path in args.inputs for r in read_jsonl(path)]
    if args.stage == "b":
        result = stage_b(rows)
    elif args.stage == "c":
        result = stage_c([r for r in rows if r.get("kind") in ("sg", "sp", "final")])
    else:
        result = stage_d([r for r in rows if "schema" in r], [r for r in rows if "l" in r])
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in result:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("%d rows -> %s" % (len(result), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""CLA-254 possession-type shadow prototype: Python port of the four jq stages.

NOT EXECUTED in the research session (python3 was refused in that runner).
The jq programs in this folder are what produced every output and number.
Before trusting this port, run:

    python3 ptype_shadow.py --selftest tests
    python3 -m unittest test_ptype_shadow -v

Both compare this port with the jq outputs saved under tests/.

Shadow only: every row carries action "none", p_adj 0, stake_usd 0.
Reads JSON files; never opens a database; never writes outside the paths given.
"""
import json
import re
import sys
import time

SPORT = {
    "nba": {"reg": 4, "plen": 720, "ot": 300, "w1": 8, "w2": 16, "min_plays": 101},
    "ncaab": {"reg": 2, "plen": 1200, "ot": 300, "w1": 10, "w2": 20, "min_plays": 0},
}
CUTS = {
    "nba": {"tr": 0.021, "hl": 0.045, "trd": 0.014, "gts": 0.009, "trp": 0.05, "lcp": 0.055, "stale": 7},
    "ncaab": {"tr": 0.044, "hl": 0.064, "trd": 0.029, "gts": 0.005, "trp": 0.05, "lcp": 0.055, "stale": 10},
}
K = ["n", "p", "nt", "ns", "ne", "nl", "pt", "pl"]
SCHEMA = "cla254.ptype.v1"
PM_SCHEMA = "cla254.ptype.pm.v1"
SOURCE = "espn_pbp_ptype_twin_v2"


def r4(x):
    """jq rounds half away from zero; Python's round() is banker's rounding."""
    v = x * 10000.0
    return (int(v + 0.5) if v >= 0 else -int(-v + 0.5)) / 10000.0


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def _clock(play):
    dv = (play.get("clock") or {}).get("displayValue") or "0:00"
    parts = dv.split(":")
    if len(parts) == 2:
        return _num(parts[0]) * 60 + _num(parts[1])
    return _num(parts[0])


def _pstart(p, cfg):
    if p <= cfg["reg"]:
        return (p - 1) * cfg["plen"]
    return cfg["reg"] * cfg["plen"] + (p - cfg["reg"] - 1) * cfg["ot"]


def _elapsed(play, cfg):
    p = (play.get("period") or {}).get("number") or 1
    c = _clock(play)
    span = cfg["plen"] if p <= cfg["reg"] else cfg["ot"]
    return _pstart(p, cfg) + span - c


def _kind(play, sport):
    t = (play.get("type") or {}).get("text") or ""
    if sport == "nba":
        if "Free Throw" in t:
            return "F"
        if play.get("shootingPlay"):
            return "S"
        if "Turnover" in t or t == "Traveling":
            return "T"
        if t == "Offensive Rebound":
            return "O"
        if t == "Defensive Rebound":
            return "d" if "team rebound" in (play.get("text") or "") else "D"
        return "-"
    if "FreeThrow" in t:
        return "F"
    if "Shot" in t and t != "Block Shot":
        return "S"
    if "Turnover" in t:
        return "T"
    if t == "Offensive Rebound":
        return "O"
    if t == "Defensive Rebound":
        return "D"
    if t == "Steal":
        return "L"
    return "-"


def _ptype(st, first, w1, w2):
    if first is None or first < 0:
        return "U"
    if st == "L" and first <= w1:
        return "TS"
    if st == "D" and first <= w1:
        return "TD"
    if st == "M" and first <= w1:
        return "EM"
    if first <= w1:
        return "HE"
    if first <= w2:
        return "HM"
    return "HL"


def slate_of(tip_utc):
    """Tip time minus ten hours, as a date string."""
    base = time.strptime(tip_utc[:16] + ":00Z", "%Y-%m-%dT%H:%M:%SZ")
    import calendar
    return time.strftime("%Y-%m-%d", time.gmtime(calendar.timegm(base) - 36000))


def _score(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) else f


def classify_game(summary, sport):
    """Stage A. Returns two team-game rows, or [] if the game is not usable."""
    cfg = SPORT[sport]
    comp = summary["header"]["competitions"][0]
    plays = summary.get("plays") or []
    if len(plays) < cfg["min_plays"]:
        return []
    if comp["status"]["type"]["name"] != "STATUS_FINAL":
        return []
    names = {}
    for grp in (summary.get("boxscore") or {}).get("players") or []:
        stats = grp.get("statistics") or [{}]
        for a in stats[0].get("athletes") or []:
            names[a["athlete"]["id"]] = a["athlete"].get("displayName")
    ev = []
    for pl in plays:
        k = _kind(pl, sport)
        x = (pl.get("team") or {}).get("id")
        if k == "-" or x is None:
            continue
        parts = pl.get("participants") or []
        ev.append({
            "k": k, "x": x, "t": _elapsed(pl, cfg),
            "p": (pl.get("period") or {}).get("number") or 1,
            "sc": bool(pl.get("scoringPlay")), "v": pl.get("scoreValue") or 0,
            "a": ((parts[0].get("athlete") or {}).get("id") if parts else None),
            "stl": "steals" in (pl.get("text") or ""),
        })
    if sport == "ncaab":  # a Steal listed before its own turnover at the same second
        for i in range(len(ev) - 1):
            if ev[i]["k"] == "L" and ev[i + 1]["k"] == "T" and ev[i]["t"] == ev[i + 1]["t"]:
                ev[i], ev[i + 1] = ev[i + 1], ev[i]
    agg, pls = {}, {}
    s = {"cur": None, "per": 0, "start": 0, "st": "P", "first": None, "y": "U", "last": 0, "lk": "-", "pts": 0}

    def close():
        if s["cur"] is None:
            return
        cell = agg.setdefault(s["cur"], {}).setdefault(s["y"], [0, 0])
        cell[0] += 1
        cell[1] += s["pts"]

    for e in ev:
        if s["cur"] is None or e["p"] != s["per"] or e["x"] != s["cur"]:
            close()
            prev_per, prev_last, prev_lk = s["per"], s["last"], s["lk"]
            s.update(cur=e["x"], first=None, y="U", pts=0)
            if e["p"] != prev_per:
                s.update(st="P", start=_pstart(e["p"], cfg))
            elif e["k"] == "D":
                s.update(st="D", start=e["t"])
            elif sport == "nba" and e["k"] == "d":
                s.update(st="d", start=e["t"])
            elif sport == "ncaab" and e["k"] == "L":
                s.update(st="L", start=e["t"])
            elif sport == "nba" and prev_lk == "L":
                s.update(st="L", start=prev_last)
            elif prev_lk == "M":
                s.update(st="M", start=prev_last)
            else:
                s.update(st="X", start=prev_last)
            s["per"] = e["p"]
        if s["first"] is None and e["k"] in ("S", "F", "T"):
            s["first"] = e["t"] - s["start"]
            s["y"] = _ptype(s["st"], s["first"], cfg["w1"], cfg["w2"])
        made = e["k"] in ("S", "F") and e["sc"]
        pv = (1 if e["k"] == "F" else e["v"]) if made else 0
        s["pts"] += pv
        if sport == "nba" and e["k"] in ("S", "F") and e["a"] is not None:
            p = pls.setdefault(e["a"], {"t": e["x"], "pts": 0, "fga": 0, "tp": 0, "tf": 0, "ep": 0, "ef": 0, "lp": 0, "lf": 0})
            fg = 1 if e["k"] == "S" else 0
            p["pts"] += pv
            p["fga"] += fg
            if s["y"] in ("TS", "TD"):
                p["tp"] += pv
                p["tf"] += fg
            elif s["y"] in ("EM", "HE"):
                p["ep"] += pv
                p["ef"] += fg
            elif s["y"] == "HL":
                p["lp"] += pv
                p["lf"] += fg
        s["last"] = e["t"]
        if e["k"] in ("S", "F"):
            s["lk"] = "M" if e["sc"] else "m"
        elif sport == "nba" and e["k"] == "T":
            s["lk"] = "L" if e["stl"] else "T"
        else:
            s["lk"] = e["k"]
    close()
    teams = [{"id": c["team"]["id"], "ab": c["team"].get("abbreviation"), "ha": c.get("homeAway"), "sc": _score(c.get("score"))}
             for c in comp["competitors"]]
    rows = []
    for me in teams:
        op = [t for t in teams if t["id"] != me["id"]][0]
        key = (lambda t: t["ab"]) if sport == "nba" else (lambda t: t["id"])
        rows.append({
            "sport": sport, "g": summary["header"]["id"], "dt": comp["date"], "slate": slate_of(comp["date"]),
            "k": key(me), "ok": key(op), "ab": me["ab"], "oab": op["ab"], "ha": me["ha"], "sc": me["sc"], "osc": op["sc"],
            "c": agg.get(me["id"], {}), "oc": agg.get(op["id"], {}),
            "pl": [dict({"id": pid, "nm": names.get(pid)}, **{k: v for k, v in p.items() if k != "t"})
                   for pid, p in sorted(pls.items()) if p["t"] == me["id"]],  # jq emits object keys sorted
        })
    return rows


def _side(c):
    def b(y):
        return c.get(y, [0, 0])
    n = p = 0
    for cell in c.values():  # plain left fold, like jq add
        n += cell[0]
        p += cell[1]
    return {"n": n, "p": p, "nt": b("TS")[0] + b("TD")[0], "ns": b("TS")[0], "ne": b("EM")[0] + b("HE")[0],
            "nl": b("HL")[0], "pt": b("TS")[1] + b("TD")[1], "pl": b("HL")[1]}


def _rt(a, b, dflt):
    return a / b if b > 0 else dflt


def _sh(num, den, k, l):
    return ((num or 0) + k * l) / ((den or 0) + k)


def _league(S):
    return {"tr": _rt(S["nt"], S["n"], 0.2), "ts": _rt(S["ns"], S["n"], 0.07), "em": _rt(S["ne"], S["n"], 0.06),
            "hl": _rt(S["nl"], S["n"], 0.28), "pt": _rt(S["pt"], S["nt"], 1.2),
            "ph": _rt(S["p"] - S["pt"], S["n"] - S["nt"], 1.05), "pp": _rt(S["p"], S["n"], 1.08)}


def _tf(s, L):
    if s is None or s["g"] < 4:
        return None
    return {"g": s["g"], "ldt": s["ldt"], "n": s["n"],
            "tr_o": _sh(s["nt"], s["n"], 150, L["tr"]), "ts_o": _sh(s["ns"], s["n"], 150, L["ts"]),
            "em_o": _sh(s["ne"], s["n"], 150, L["em"]), "hl_o": _sh(s["nl"], s["n"], 150, L["hl"]),
            "pt_o": _sh(s["pt"], s["nt"], 225, L["pt"]), "ph_o": _sh(s["p"] - s["pt"], s["n"] - s["nt"], 225, L["ph"]),
            "pp_o": _sh(s["p"], s["n"], 225, L["pp"]),
            "tr_d": _sh(s["ont"], s["on"], 150, L["tr"]), "ts_d": _sh(s["ons"], s["on"], 150, L["ts"]),
            "em_d": _sh(s["one"], s["on"], 150, L["em"]), "hl_d": _sh(s["onl"], s["on"], 150, L["hl"]),
            "pt_d": _sh(s["opt"], s["ont"], 225, L["pt"]), "ph_d": _sh(s["op"] - s["opt"], s["on"] - s["ont"], 225, L["ph"]),
            "pp_d": _sh(s["op"], s["on"], 225, L["pp"]), "pace": (s["n"] + s["on"]) / (2 * s["g"])}


def _mf(a, b, L):
    if a is None or b is None:
        return None
    m = {k: a[k + "_o"] + b[k + "_d"] - L[k] for k in ("tr", "ts", "em", "hl", "pt", "ph", "pp")}
    m["tdep"] = a["tr_o"] * a["pt_o"] / a["pp_o"]
    m["deny"] = (a["tr_o"] - L["tr"]) * (L["tr"] - b["tr_d"])
    m["P"] = (a["pace"] + b["pace"]) / 2
    m["mixpp"] = m["tr"] * m["pt"] + (1 - m["tr"]) * m["ph"]
    m["mixd"] = m["mixpp"] - m["pp"]
    return m


def _pfeat(s, LP):
    if s is None or s["g"] < 5:
        return None
    return {"g": s["g"], "ldt": s["ldt"], "ppg": s["pts"] / s["g"], "tppg": s["tp"] / s["g"],
            "trp": (s["tp"] + 60 * LP["tr"]) / (s["pts"] + 60), "lcp": (s["lp"] + 60 * LP["lc"]) / (s["pts"] + 60),
            "trf": (s["tf"] + 30 * LP["trf"]) / (s["fga"] + 30)}


def stage_b(rows):
    """Stage B. rows: stage A rows, target rows (tg 1) and optional context rows (cx 1)."""
    ctx = {r["g"]: r for r in rows if r.get("cx") == 1}
    out = []
    data = [r for r in rows if r.get("cx") != 1]
    for sport in sorted({r["sport"] for r in data}):
        T, P = {}, {}
        S = {k: 0 for k in K}
        SP = {"pts": 0, "tp": 0, "lp": 0, "fga": 0, "tf": 0}
        mine = [r for r in data if r["sport"] == sport]
        for slate in sorted({r["slate"] for r in mine}):
            L = _league(S)
            LP = {"tr": _rt(SP["tp"], SP["pts"], 0.17), "lc": _rt(SP["lp"], SP["pts"], 0.3), "trf": _rt(SP["tf"], SP["fga"], 0.15)}
            pending = []
            for r in [x for x in mine if x["slate"] == slate]:
                istg = r.get("tg", 0) == 1
                o = None if istg else _side(r["c"])
                d = None if istg else _side(r["oc"])
                if not istg:
                    cx = ctx.get(r["g"])
                    if not ((cx is None or cx.get("d1") is True) and o["n"] >= 40 and d["n"] >= 40):
                        continue
                fa, fb = _tf(T.get(r["k"]), L), _tf(T.get(r["ok"]), L)
                out.append({
                    "sport": sport, "g": r["g"], "dt": r.get("dt"), "slate": slate, "tg": 1 if istg else 0,
                    "k": r["k"], "ok": r["ok"], "ab": r.get("ab"), "oab": r.get("oab"), "ha": r.get("ha"),
                    "L": L, "LP": LP, "f": fa, "of": fb, "m": _mf(fa, fb, L), "om": _mf(fb, fa, L),
                    "act": None if istg else dict(o, sc=r.get("sc"), osc=r.get("osc")),
                    "pl": [{"id": p["id"], "nm": p.get("nm"), "inj": p.get("inj"), "pm": p.get("pm"),
                            "a": _pfeat(P.get(p["id"]), LP),
                            "act": None if istg else {"pts": p["pts"], "tp": p["tp"], "lp": p["lp"], "fga": p["fga"]}}
                           for p in r.get("pl") or []],
                })
                if not istg:
                    pending.append((r, o, d))
            for r, o, d in pending:  # state moves only after the whole slate is emitted
                s = T.setdefault(r["k"], {"g": 0})
                s["g"] += 1
                s["ldt"] = slate
                for k in K:
                    s[k] = s.get(k, 0) + o[k]
                    s["o" + k] = s.get("o" + k, 0) + d[k]
                    S[k] += o[k]
                for p in r.get("pl") or []:
                    q = P.setdefault(p["id"], {"g": 0, "pts": 0, "tp": 0, "ep": 0, "lp": 0, "fga": 0, "tf": 0, "lf": 0})
                    q["g"] += 1
                    q["ldt"] = slate
                    for k in ("pts", "tp", "ep", "lp", "fga", "tf", "lf"):
                        q[k] += p[k]
                    for k in ("pts", "tp", "lp", "fga", "tf"):
                        SP[k] += p[k]
    return out


def name_key(name):
    return re.sub("[^a-z]", "", (name or "").lower())


def kalshi_key(name):
    toks = [t for t in name.replace(".", "").split(" ") if t not in ("Jr", "Sr", "II", "III", "IV")]
    return re.sub("[^A-Z]", "", (toks[0][:1] + toks[-1]).upper())


def _days(a, b):
    import calendar
    f = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d")) / 86400.0
    return f(a) - f(b)


def stage_c(rows, written_utc=None):
    """Stage C. Shadow rows for every target row of stage B output."""
    out = []
    for r in rows:
        if r.get("tg") != 1:
            continue
        c = CUTS[r["sport"]]
        f, of, m, om, L, LP = r["f"], r["of"], r["m"], r["om"], r["L"], r["LP"]
        if f is None:
            status = "NO_HISTORY"
        elif of is None:
            status = "OPP_NO_HISTORY"
        elif _days(r["slate"], f["ldt"]) > c["stale"]:
            status = "OK_STALE"
        elif f["g"] < 8:
            status = "THIN"
        else:
            status = "OK"
        e = None
        if m is not None:
            e = {"tr_c": m["tr"] - L["tr"], "hl_c": m["hl"] - L["hl"], "ts_c": m["ts"] - L["ts"],
                 "opp_tr_allow_c": of["tr_d"] - L["tr"],
                 "g_tr_c": (m["tr"] + om["tr"]) / 2 - L["tr"], "g_ts_c": (m["ts"] + om["ts"]) / 2 - L["ts"],
                 "g_hl_c": (m["hl"] + om["hl"]) / 2 - L["hl"]}
        tf = []
        if e is not None:
            checks = [("TR_ENV_HI", e["tr_c"] >= c["tr"]), ("TR_ENV_LO", e["tr_c"] <= -c["tr"]),
                      ("LATE_CLOCK_HI", e["hl_c"] >= c["hl"]), ("OPP_TR_ALLOW_HI", e["opp_tr_allow_c"] >= c["trd"]),
                      ("OPP_TR_DENY", e["opp_tr_allow_c"] <= -c["trd"]), ("STEAL_ENV_HI", e["g_ts_c"] >= c["gts"]),
                      ("STEAL_ENV_LO", e["g_ts_c"] <= -c["gts"])]
            tf = [n for n, ok in checks if ok]
        base = {"schema": SCHEMA, "source": SOURCE, "sport": r["sport"], "game_id": r["g"], "tip_utc": r["dt"],
                "slate": r["slate"], "team": r["ab"], "opp": r["oab"], "team_key": r["k"], "opp_key": r["ok"],
                "is_home": r["ha"] == "home"}
        if written_utc is not None:
            base["written_utc"] = written_utc
        ldt = lambda x: (x or {}).get("ldt")
        team = dict(base, kind="team", status=status, asof_team=ldt(f), asof_opp=ldt(of),
                    g_prior_team=(f or {}).get("g", 0), g_prior_opp=(of or {}).get("g", 0),
                    n_poss_prior_team=(f or {}).get("n", 0), n_poss_prior_opp=(of or {}).get("n", 0),
                    leak_ok=((ldt(f) or "") < r["slate"]) and ((ldt(of) or "") < r["slate"]),
                    league={k: r4(v) for k, v in L.items()},
                    exp=None if m is None else {k: r4(m[s]) for k, s in (("tr", "tr"), ("ts", "ts"), ("em", "em"), ("hl", "hl"),
                                                                         ("pt", "pt"), ("ph", "ph"), ("pp", "pp"), ("mixd", "mixd"),
                                                                         ("tdep", "tdep"), ("deny", "deny"), ("pace", "P"))},
                    centred=None if e is None else {k: r4(v) for k, v in e.items()},
                    flags=tf, action="none", p_adj=0, stake_usd=0)
        out.append(team)
        for p in r["pl"]:
            a = p["a"]
            if a is None:
                ps = "NO_HISTORY"
            elif e is None:
                ps = "TEAM_NO_FEATURES"
            elif _days(r["slate"], a["ldt"]) > c["stale"]:
                ps = "OK_STALE"
            elif a["g"] < 10:
                ps = "THIN"
            else:
                ps = "OK"
            pc = None if a is None else {"tr_dep_c": a["trp"] - LP["tr"], "late_c": a["lcp"] - LP["lc"]}
            pf = []
            if pc is not None and pc["tr_dep_c"] >= c["trp"]:
                pf.append("TR_DEP_HI")
            if pc is not None and pc["late_c"] >= c["lcp"]:
                pf.append("LATE_SCORER")
            if pc is not None and e is not None and pc["tr_dep_c"] >= c["trp"] and e["opp_tr_allow_c"] <= -c["trd"]:
                pf.append("TR_DEP_DENIED")
            if pc is not None and e is not None and pc["tr_dep_c"] >= c["trp"] and e["opp_tr_allow_c"] >= c["trd"]:
                pf.append("TR_DEP_FED")
            if p["inj"] == "Out":
                pf.append("LISTED_OUT")
            elif p["inj"] in ("Questionable", "Day-To-Day", "Doubtful"):
                pf.append("LISTED_UNCERTAIN")
            pf += tf
            rr = lambda v: None if v is None else r4(v)
            out.append(dict(
                base, kind="player", athlete_id=p["id"], player=p["nm"], name_key=name_key(p["nm"]),
                kalshi_key=None if p["nm"] is None else kalshi_key(p["nm"]), inj=p["inj"], proj_min=p["pm"], status=ps,
                asof_player=ldt(a), g_prior=(a or {}).get("g", 0), leak_ok=(ldt(a) or "") < r["slate"],
                ppg=rr((a or {}).get("ppg")), tr_ppg=rr((a or {}).get("tppg")), tr_pts_share=rr((a or {}).get("trp")),
                late_pts_share=rr((a or {}).get("lcp")), tr_fga_share=rr((a or {}).get("trf")),
                tr_dep_c=rr((pc or {}).get("tr_dep_c")), late_c=rr((pc or {}).get("late_c")),
                tr_c=rr((e or {}).get("tr_c")), hl_c=rr((e or {}).get("hl_c")), opp_tr_allow_c=rr((e or {}).get("opp_tr_allow_c")),
                flags=pf,
                hints={"prot_yes_floor": "shadow_tailwind" if "OPP_TR_ALLOW_HI" in pf else "none",
                       "no_ceiling": "shadow_tailwind" if ("TR_DEP_HI" in pf and a["ppg"] >= 10) else "none",
                       "dabble_16": "none"},
                action="none", p_adj=0, stake_usd=0))
    return out


def stage_d(shadow_rows, legs):
    """Stage D. Tag graded legs {game_id, athlete_id | name_key, market, side, ask, hit}."""
    idx = {}
    for s in shadow_rows:
        if s.get("kind") == "player":
            idx[s["game_id"] + ":" + s["name_key"]] = s
            idx[s["game_id"] + ":#" + s["athlete_id"]] = s
    out = []
    for r in legs:
        key = r["game_id"] + (":#" + r["athlete_id"] if r.get("athlete_id") is not None else ":" + r["name_key"])
        s = idx.get(key)
        fl = (s or {}).get("flags", [])
        hi = s is not None and r["ask"] >= 0.9
        cells = []
        if hi and r["side"] == "no" and "TR_DEP_HI" in fl:
            cells.append("L1_NO_TRDEP")
        if hi and r["side"] == "yes" and "TR_ENV_HI" in fl:
            cells.append("L2_YES_TRENV_HI")
        if hi and r["side"] == "yes" and "OPP_TR_ALLOW_HI" in fl:
            cells.append("L3_YES_OPP_ALLOW")
        if s is None:
            tag = "NO_ROW"
        elif r["hit"] == 1:
            tag = "HIT_IN_LEAD_CELL" if cells else "HIT"
        elif cells:
            tag = "MISS_IN_LEAD_CELL"
        elif r["side"] == "yes" and "TR_ENV_LO" in fl:
            tag = "MISS_LOW_TRANSITION_ENV"
        elif r["side"] == "yes" and "LATE_CLOCK_HI" in fl:
            tag = "MISS_LATE_CLOCK_ENV"
        elif r["side"] == "no" and "TR_DEP_FED" in fl:
            tag = "MISS_TRANSITION_FED"
        else:
            tag = "MISS_NO_PTYPE_SIGNAL"
        first = lambda *v: next((x for x in v if x is not None), None)
        out.append({"schema": PM_SCHEMA, "game_id": r["game_id"], "slate": (s or {}).get("slate"),
                    "athlete_id": first((s or {}).get("athlete_id"), r.get("athlete_id")),
                    "name_key": first((s or {}).get("name_key"), r.get("name_key")),
                    "market": r.get("market"), "src": r.get("src"), "side": r["side"], "ask": r["ask"], "hit": r["hit"],
                    "row_status": "NO_ROW" if s is None else s["status"], "flags": fl, "cells": cells, "pm_tag": tag,
                    "action": "none", "stake_usd": 0})
    return out


def validate_row(row):
    """Reader-side guard. Returns a list of problems; empty means usable."""
    bad = []
    if row.get("schema") != SCHEMA:
        bad.append("schema")
    if row.get("action") != "none" or row.get("stake_usd") != 0 or row.get("p_adj") != 0:
        bad.append("non_shadow_action")
    if row.get("leak_ok") is not True:
        bad.append("leak")
    if row.get("status") not in ("OK", "OK_STALE"):
        bad.append("status_" + str(row.get("status")))
    return bad


def load_shadow(path):
    """Index a shadow file for the three readers."""
    idx = {"team": {}, "athlete": {}, "name": {}, "kalshi": {}}
    for line in open(path):
        r = json.loads(line)
        if r["kind"] == "team":
            idx["team"][(r["game_id"], r["team_key"])] = r
        else:
            idx["athlete"][(r["game_id"], r["athlete_id"])] = r
            idx["name"][(r["game_id"], r["name_key"])] = r
            idx["kalshi"][(r["game_id"], r["kalshi_key"])] = r
    return idx


def read_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def approx_equal(a, b, tol=1e-9):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(approx_equal(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(approx_equal(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        return a == b
    return abs(a - b) <= tol


def selftest(d):
    ok = True
    for sport in ("nba", "ncaab"):
        got = classify_game(json.load(open("%s/fixture_summary_%s.json" % (d, sport))), sport)
        ok &= approx_equal(got, read_jsonl("%s/out_stage_a_%s.jsonl" % (d, sport)))
    b = stage_b(read_jsonl(d + "/fixture_stage_b_in.jsonl"))
    key = lambda r: (r["sport"], r["slate"], r["g"], r["k"], r["tg"])
    ok &= approx_equal(sorted(b, key=key), sorted(read_jsonl(d + "/out_stage_b.jsonl"), key=key))
    c = stage_c(read_jsonl(d + "/out_stage_b.jsonl"))
    ok &= approx_equal(c, read_jsonl(d + "/out_stage_c.jsonl"))
    dd = stage_d(read_jsonl(d + "/out_stage_c.jsonl"), read_jsonl(d + "/fixture_pm_legs.jsonl"))
    ok &= approx_equal(dd, read_jsonl(d + "/out_stage_d.jsonl"))
    print("selftest", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    print(__doc__)

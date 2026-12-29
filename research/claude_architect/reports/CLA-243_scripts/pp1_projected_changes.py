#!/usr/bin/env python3
"""CLA-243 prototype: pregame projected PP1 unit changes (catalog item NHL-05).

STATUS: NOT EXECUTED. python3 was refused by the runner in the session that
wrote this file. Every number in the CLA-243 report came from the single-line
jq stage programs saved beside this module (stage_a_games.jq ... stage_e_postmortem.jq).
This module is a port of those programs; test_pp1_projected_changes.py asserts
equality with the saved jq outputs. Run the tests before trusting the port.

Shadow only. Reads JSON / JSONL / gzipped HTML files and writes JSON lines.
It opens no database, places nothing, creates no RFQ and is not imported by
production code. Every output row carries applied=False, p_adjustment=0 and
stake_usd_change=0.

Stages
  A  parse_espn_summary   ESPN NHL summary -> game row with power-play seconds
  B  build_asof           games + schedule -> as-of unit state per team-game
  C  shadow_rows          state + forecast + (optional) DailyFaceoff rows -> feed
  D  annotate_legs        feed + leg requests -> pre-bet audit rows
  E  postmortem           audit rows + realised panel -> graded rows
  parse_dfo_page          saved DailyFaceoff line-combination page -> projection row

Usage
  python3 pp1_projected_changes.py --selftest
  python3 pp1_projected_changes.py stage-a data/raw/grading/espn_nhl_*.json > stage_a_games.jsonl
  python3 pp1_projected_changes.py stage-b --cutoff 2026-12-27 sched243.jsonl stage_a_games.jsonl > stage_b_asof.jsonl
  python3 pp1_projected_changes.py dfo --cap-day 2026-12-26 data/raw/lineups/dailyfaceoff/2026-12-26/*.html.gz > dfo_2026-12-26.jsonl
  python3 pp1_projected_changes.py stage-c --forecast data/predictions/nhl_2026-12-27.json \
      sched243.jsonl stage_b_asof.jsonl data/raw/lineups/runs/2026-12-26.json dfo_2026-12-26.jsonl
  python3 pp1_projected_changes.py stage-d shadow_nhl05_2026-12-27.jsonl legs.jsonl
"""
import argparse
import datetime as _dt
import gzip
import json
import re
import sys

SCHEMA_FEED = "cla243.nhl05.v1"
SCHEMA_LEG = "cla243.nhl05.leg.v1"
SCHEMA_PM = "cla243.nhl05.postmortem.v1"

MIN_TEAM_PP_SEC = 120      # a unit is defined only when the team had 2+ minutes of power play
UNIT_SIZE = 5
BASE_MIN_GAMES = 3         # base unit needs 3 of the 5 games before the previous one
LINE_GROUPS = ("f1", "f2", "f3", "f4", "d1", "d2", "d3", "d4")

ESPN_CODE = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
DFO_CODE = {"LA": "LAK", "L.A": "LAK", "NJ": "NJD", "N.J": "NJD", "SJ": "SJS",
            "S.J": "SJS", "TB": "TBL", "T.B": "TBL", "UTAH": "UTA"}

# [ascii letter, first code point, last code point]; same table as the jq `fold`
_FOLD = [(97, 192, 197), (97, 224, 229), (97, 256, 261), (99, 199, 199), (99, 231, 231),
         (99, 262, 269), (100, 270, 273), (101, 200, 203), (101, 232, 235), (101, 274, 283),
         (105, 204, 207), (105, 236, 239), (105, 296, 305), (108, 313, 322), (110, 209, 209),
         (110, 241, 241), (110, 323, 328), (111, 210, 214), (111, 216, 216), (111, 242, 246),
         (111, 248, 248), (111, 332, 337), (114, 340, 345), (115, 223, 223), (115, 346, 353),
         (116, 354, 359), (117, 217, 220), (117, 249, 252), (117, 360, 371), (121, 221, 221),
         (121, 253, 255), (122, 377, 382)]


def fold(s):
    out = []
    for ch in s:
        c = ord(ch)
        if c >= 128:
            for base, lo, hi in _FOLD:
                if lo <= c <= hi:
                    c = base
                    break
        out.append(chr(c))
    return "".join(out)


def _ascii_lower(s):
    return "".join(chr(ord(ch) + 32) if "A" <= ch <= "Z" else ch for ch in s)


def name_key(name):
    """Letters-only lower-case key with accents folded: 'Juraj Slafkovsky' forms match."""
    return re.sub(r"[^a-z]", "", _ascii_lower(fold(name)))


def espn_code(ab):
    return ESPN_CODE.get(ab, ab)


def dfo_code(ab):
    return DFO_CODE.get(ab, ab)


def slate_date(dt):
    """ESPN start 'YYYY-MM-DDTHH:MMZ' -> slate date (UTC start minus 10 hours)."""
    t = _dt.datetime.strptime(dt[:16] + ":00Z", "%Y-%m-%dT%H:%M:%SZ") - _dt.timedelta(hours=10)
    return t.strftime("%Y-%m-%d")


# ----------------------------------------------------------------- stage A
def _sec(v):
    if v is None:
        return 0
    parts = str(v).split(":")
    if len(parts) != 2:
        return 0
    return int(parts[0]) * 60 + int(parts[1])


def _num(v):
    if v is None:
        return 0
    try:
        f = float(str(v))
    except ValueError:
        return 0
    return int(f) if f == int(f) else f


def parse_espn_summary(doc):
    comp = doc["header"]["competitions"][0]
    pick = (doc.get("pickcenter") or [None])[0] or {}
    out = {"eid": doc["header"]["id"], "dt": comp["date"], "st": comp["status"]["type"]["name"],
           "tm": [{"ab": c["team"]["abbreviation"], "ha": c["homeAway"], "sc": _num(c.get("score"))}
                  for c in comp["competitors"]],
           "ou": pick.get("overUnder"), "pl": []}
    for side in doc["boxscore"]["players"]:
        sk = []
        for grp in side["statistics"]:
            if grp.get("name") == "goalies":
                continue
            keys = grp["keys"]
            ix = {k: keys.index(k) for k in
                  ("timeOnIce", "powerPlayTimeOnIce", "goals", "assists", "shotsTotal")}
            for ath in grp["athletes"]:
                st = ath.get("stats") or []
                if not st:
                    continue
                row = {"id": ath["athlete"]["id"], "n": ath["athlete"]["displayName"],
                       "pos": (ath["athlete"].get("position") or {}).get("abbreviation"),
                       "grp": grp["name"], "toi": _sec(st[ix["timeOnIce"]]),
                       "pp": _sec(st[ix["powerPlayTimeOnIce"]]), "g": _num(st[ix["goals"]]),
                       "a": _num(st[ix["assists"]]), "s": _num(st[ix["shotsTotal"]])}
                if row["toi"] > 0:
                    sk.append(row)
        out["pl"].append({"ab": side["team"]["abbreviation"], "sk": sk})
    return out


# ----------------------------------------------------------------- stage B
def team_pp_sec(sk):
    return sum(p["pp"] for p in sk) / 5


def unit(sk):
    """Top five skaters by power-play seconds (ties: ice time, then key); None under 120 s."""
    if team_pp_sec(sk) < MIN_TEAM_PP_SEC:
        return None
    return [p["k"] for p in sorted(sk, key=lambda p: (-p["pp"], -p["toi"], p["k"]))[:UNIT_SIZE]]


def _agg(games):
    acc = {}
    for g in games:
        for p in g["sk"]:
            a = acc.setdefault(p["k"], {"pp": 0, "n": 0, "toi": 0})
            a["pp"] += p["pp"]
            a["n"] += 1
            a["toi"] += p["toi"]
    return acc


def build_asof(games, sched, cutoff):
    """One row per team and game index i (state before game i), plus one current row
    (i = number of covered games, sd = cutoff). Mirrors stage_b_asof.jq."""
    tg = []
    for g in games:
        sd = slate_date(g["dt"])
        for side in g["pl"]:
            t = espn_code(side["ab"])
            opp = [espn_code(x["ab"]) for x in g["tm"] if espn_code(x["ab"]) != t]
            ha = [x["ha"] for x in g["tm"] if espn_code(x["ab"]) == t]
            tg.append({"t": t, "opp": opp[0] if opp else None,
                       "home": (ha[0] if ha else None) == "home", "eid": g["eid"], "dt": g["dt"],
                       "sd": sd,
                       "sk": [{"k": name_key(p["n"]), "n": p["n"], "d": p["grp"] == "defenses",
                               "toi": p["toi"], "pp": p["pp"], "g": p["g"], "a": p["a"], "s": p["s"]}
                              for p in side["sk"]]})
    out = []
    for t in sorted({r["t"] for r in tg}):
        T = sorted((r for r in tg if r["t"] == t), key=lambda r: (r["sd"], r["dt"]))
        N = len(T)
        sdays = [s["d"] for s in sched if s["h"] == t or s["a"] == t]
        units = [unit(r["sk"]) for r in T]
        for i in range(N + 1):
            sd = T[i]["sd"] if i < N else cutoff
            js = [x for x in range(i) if units[x] is not None]
            j = js[-1] if js else None
            lu = units[j] if j is not None else None
            lusd = T[j]["sd"] if j is not None else None
            lua = i - j if j is not None else None
            gap = None
            if j is not None:
                gap = len([d for d in sdays if lusd < d < sd]) - (lua - 1)
            B = T[max(i - 6, 0):max(i - 1, 0)]
            bu = None
            if len(B) >= BASE_MIN_GAMES:
                ba = _agg(B)
                bu = [k for k, _ in sorted(ba.items(),
                                           key=lambda kv: (-kv[1]["pp"], -kv[1]["toi"], kv[0]))[:UNIT_SIZE]]
            R = _agg(T[max(i - 5, 0):i])
            prev = [p["k"] for p in T[i - 1]["sk"]] if i > 0 else []
            U = {p["k"]: {"pp": p["pp"], "toi": p["toi"], "d": p["d"]} for p in T[j]["sk"]} if j is not None else {}
            NM = {}
            dup = set()
            for g in T[max(i - 6, 0):i]:
                seen = set()
                for p in g["sk"]:
                    NM[p["k"]] = {"n": p["n"], "d": p["d"]}
                    if p["k"] in seen:
                        dup.add(p["k"])
                    seen.add(p["k"])
            out.append({"t": t, "i": i, "cur": i == N, "sd": sd,
                        "eid": T[i]["eid"] if i < N else None, "opp": T[i]["opp"] if i < N else None,
                        "home": T[i]["home"] if i < N else None, "n_cov": i, "lua": lua, "gap": gap,
                        "lu_sd": lusd, "lu_tpp": team_pp_sec(T[j]["sk"]) if j is not None else None,
                        "lu": lu, "bu": bu, "nb": len(B), "prev": prev, "dup": sorted(dup),
                        "U": U, "R": R, "NM": NM,
                        "tonight": ({"tpp": team_pp_sec(T[i]["sk"]), "unit": units[i], "sk": T[i]["sk"]}
                                    if i < N else None)})
    return out


def pp1_classes(st, dressed):
    """CLA-153 class labels from the as-of state and a pre-game dressed list [{k, d}].
    NA / UPV / UPL / INCV / STAY / DNL / RET / NONE."""
    dm = {p["k"] for p in dressed}
    lu = st.get("lu") or []
    bu = st.get("bu") or []
    lum, bum, pm = set(lu), set(bu), set(st.get("prev") or [])
    vac = [k for k in lu if k not in dm]
    promoted = {}
    for v in vac:
        vd = (st["U"].get(v) or {}).get("d")
        cands = []
        for p in dressed:
            k = p["k"]
            if p["d"] == vd and k not in lum and k not in promoted:
                r = st["R"].get(k) or {}
                cands.append((-(r.get("pp", 0) / max(r.get("n", 1), 1)), k))
        if cands:
            promoted[sorted(cands)[0][1]] = v
    cls = {}
    for p in dressed:
        k = p["k"]
        if st.get("lu") is None or st.get("bu") is None:
            c = "NA"
        elif k in promoted:
            c = "UPV"
        elif k in lum and k not in bum:
            c = "UPL"
        elif k in lum and len(vac) >= 1:
            c = "INCV"
        elif k in lum:
            c = "STAY"
        elif k in bum and k in pm:
            c = "DNL"
        elif k in bum:
            c = "RET"
        else:
            c = "NONE"
        cls[k] = c
    return {"vac": vac, "promoted": promoted, "cls": cls}


def panel_rows(states):
    """Historical skater-game rows with labels built from tonight's box (validation only)."""
    out = []
    for st in states:
        if st["cur"]:
            continue
        sk = st["tonight"]["sk"]
        lb = pp1_classes(st, [{"k": p["k"], "d": p["d"]} for p in sk])
        tu = st["tonight"]["unit"]
        for p in sk:
            k = p["k"]
            r = st["R"].get(k) or {}
            out.append({"eid": st["eid"], "sd": st["sd"], "t": st["t"], "opp": st["opp"],
                        "home": st["home"], "i": st["i"], "lua": st["lua"], "gap": st["gap"],
                        "k": k, "n": p["n"], "d": p["d"], "c": lb["cls"][k],
                        "il": None if st["lu"] is None else k in st["lu"],
                        "ib": None if st["bu"] is None else k in st["bu"],
                        "inow": None if tu is None else k in tu,
                        "vacn": len(lb["vac"]), "pr": k in lb["promoted"],
                        "toi": p["toi"], "pp": p["pp"], "g": p["g"], "a": p["a"], "s": p["s"],
                        "tpp": st["tonight"]["tpp"], "lpp": (st["U"].get(k) or {}).get("pp"),
                        "ltp": st["lu_tpp"], "pp5": r.get("pp", 0), "n5": r.get("n", 0)})
    return out


# ----------------------------------------------------------------- DailyFaceoff page
def parse_dfo_page(raw, cap_day):
    """raw: bytes of a saved line-combination page (gzip or plain HTML).
    Field names follow models/nhl_r2/capture.py:48-57 (props.pageProps.combinations)."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    html = raw.decode("utf-8", "replace")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    comb = None
    if m:
        try:
            comb = json.loads(m.group(1))["props"]["pageProps"].get("combinations")
        except (ValueError, KeyError):
            comb = None
    if not comb:
        return {"cap_day": cap_day, "team": None, "updated_at": None, "source": None,
                "source_name": None, "isize_ok": True, "n_players": 0, "players": []}
    players = [{"name": p.get("name"), "pid": p.get("playerId"), "pos": p.get("positionIdentifier"),
                "grp": p.get("groupIdentifier"), "cat": p.get("categoryIdentifier"),
                "inj": p.get("injuryStatus"), "gtd": p.get("gameTimeDecision")}
               for p in comb.get("players", [])]
    return {"cap_day": cap_day, "team": comb.get("teamAbbreviation"), "updated_at": comb.get("updatedAt"),
            "source": comb.get("source"), "source_name": comb.get("sourceName"), "isize_ok": True,
            "n_players": len(players), "players": players}


# ----------------------------------------------------------------- stage C
def _band(q):
    if q >= 0.98:
        return "98+"
    if q >= 0.95:
        return "95-98"
    if q >= 0.90:
        return "90-95"
    return None


def _rungs(m, name, kmax):
    if not m or not isinstance(m.get("pmf"), list):
        return []
    pmf = m["pmf"]
    out = []
    for k in range(1, kmax + 1):
        if len(pmf) <= k:
            continue
        y = 1 - sum(pmf[0:k])
        cls = "floor" if y >= 0.9 else ("ceiling" if y <= 0.1 else "mid")
        out.append({"market": name, "k": k, "dabble_line": k - 0.5, "p_yes": y, "p_no": 1 - y,
                    "class": cls,
                    "band": _band(y) if cls == "floor" else (_band(1 - y) if cls == "ceiling" else None)})
    return out


def shadow_rows(sched, states, forecast, runs, dfo_rows, now_utc=None):
    """Mirror of stage_c_shadow.jq. `states` may be the full stage B file; only rows whose
    sd equals the forecast date are used, and their `tonight` block is dropped first."""
    slate = forecast["date"]
    SG = [s for s in sched if s["d"] == slate]
    ST = {}
    for r in states:
        if r["sd"] == slate:
            r = dict(r)
            r.pop("tonight", None)
            ST[r["t"]] = r
    RUN = {r["day"]: r for r in runs}
    DF = {}
    for c in sorted((c for c in dfo_rows if c.get("team") is not None), key=lambda c: c["cap_day"]):
        DF.setdefault(dfo_code(c["team"]), []).append(c)
    PL = [{"pl": v, "k": name_key(v["display"])} for v in forecast["players"].values()]
    TK = {}
    for e in PL:
        TK.setdefault(e["pl"]["team"], []).append(e["k"])
    nowz = now_utc or _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for e in PL:
        pl, k = e["pl"], e["k"]
        t = pl["team"]
        st = ST.get(t)
        gs = [s for s in SG if s["h"] == t or s["a"] == t]
        g = gs[0] if gs else None
        dfo = None
        if g is not None and g.get("st") is not None:
            for c in DF.get(t, []):
                run = RUN.get(c["cap_day"])
                if run is None:
                    continue
                fin = (run.get("finished_at") or run["started_at"])[:19]
                if g["st"][:19] > fin:
                    dfo = dict(c, captured_utc=fin + "Z")
        dps = None
        if dfo:
            dps = [dict(p, k=name_key(p["name"]), inj=None if p.get("inj") in ("none", "") else p.get("inj"))
                   for p in dfo["players"]]
        outk = sorted({p["k"] for p in dps if p["inj"] in ("out", "ir")}) if dps is not None else []
        me = [p for p in dps if p["k"] == k] if dps is not None else None
        # projected first unit, minus anyone the same page lists as out or on injured reserve
        dpp1 = sorted({p["k"] for p in dps if p["grp"] == "pp1"} - set(outk)) if dps is not None else None
        nk = len([x for x in TK[t] if x == k])
        if dps is not None:
            dressed, seen = [], set()
            for p in sorted(dps, key=lambda p: p["k"]):   # stable, so the first listing per key wins
                if p["grp"] in LINE_GROUPS and p["k"] not in outk and p["k"] not in seen:
                    seen.add(p["k"])
                    dressed.append({"k": p["k"], "d": (p["grp"] or "").startswith("d")})
        else:
            nm = (st or {}).get("NM") or {}
            dressed = [{"k": x, "d": bool((nm.get(x) or {}).get("d", False))} for x in sorted(set(TK[t]))]
        lb = pp1_classes(st, dressed) if st is not None else None
        il = None if st is None or st["lu"] is None else k in st["lu"]
        ib = None if st is None or st["bu"] is None else k in st["bu"]
        gsu = None if st is None or st["lua"] is None else st["gap"] + st["lua"] - 1
        fresh = gsu == 0
        grps = [p["grp"] for p in me] if me is not None else None
        onpp1 = ("pp1" in grps and k not in outk) if me is not None else None
        pageage = None
        if dfo is not None and dfo.get("updated_at") is not None:
            fmt = "%Y-%m-%dT%H:%M:%S"
            pageage = (_dt.datetime.strptime(dfo["captured_utc"][:19], fmt)
                       - _dt.datetime.strptime(dfo["updated_at"][:19], fmt)).total_seconds() / 3600
        proj = onpp1 if dfo is not None else il
        if il is None or proj is None:
            chg = None
        elif proj and il:
            chg = "STAY"
        elif proj:
            chg = "PROMOTED"
        elif il:
            chg = "DEMOTED"
        else:
            chg = "OFF"
        cls = lb["cls"].get(k) if lb is not None else None
        if g is None:
            status = "NO_SCHEDULE"
        elif nk > 1 or k in ((st or {}).get("dup") or []):
            status = "AMBIGUOUS_NAME"
        elif st is None or st["lu"] is None:
            status = "NO_UNIT_HISTORY"
        elif dfo is not None:
            status = "OK_PROJECTED"
        elif fresh:
            status = "OK_CARRY_FORWARD"
        else:
            status = "STALE_UNIT"
        use = status in ("OK_PROJECTED", "OK_CARRY_FORWARD", "STALE_UNIT")
        fill = cls == "UPV" and (dfo is None or onpp1 is True)
        flags = []
        if use and chg == "PROMOTED":
            flags.append("PP1_PROJ_PROMOTED")
        if use and chg == "DEMOTED":
            flags.append("PP1_PROJ_DEMOTED")
        if use and cls == "UPL":
            flags.append("PP1_PROMOTED_LAST_GAME")
        if use and cls == "DNL":
            flags.append("PP1_DEMOTED_LAST_GAME")
        if use and fill:
            flags.append("PP1_VACANCY_FILL")
        if use and cls == "INCV":
            flags.append("PP1_UNIT_MATE_OUT")
        if use and cls == "RET":
            flags.append("PP1_RETURNING")
        if status == "STALE_UNIT" or (status == "OK_PROJECTED" and not fresh):
            flags.append("PP1_STALE_REALIZED_UNIT")
        if dfo is None:
            flags.append("PP1_NO_PREGAME_PROJECTION")
        if dfo is None and len(DF.get(t, [])) > 0:
            flags.append("PP1_PROJECTION_NOT_PREGAME")
        if pageage is not None and pageage > 48:
            flags.append("PP1_PROJECTION_PAGE_OLD")
        if me is not None and "pp1" in grps and k in outk:
            flags.append("PP1_PROJ_PLAYER_OUT")
        if status == "AMBIGUOUS_NAME":
            flags.append("PP1_NAME_AMBIGUOUS")
        if me is not None and any(p["inj"] not in (None, "") for p in me):
            flags.append("PP1_DFO_INJURY_TAG")
        mk = pl.get("markets") or {}
        rungs = _rungs(mk.get("player_points"), "points", 3) + _rungs(mk.get("player_shots_on_goal"), "shots_on_goal", 5)
        for r in rungs:
            tag = None
            if use and r["market"] == "points" and r["class"] == "ceiling":
                if chg == "PROMOTED" or cls == "UPL" or fill:
                    tag = "NO_CEILING_ROLE_RISING_CAUTION"
                elif cls == "DNL" or chg == "DEMOTED":
                    tag = "NO_CEILING_DEMOTED_WATCH"
                elif proj is True:
                    tag = "NO_CEILING_PP1_MEMBER_WATCH"
            r["shadow_tag"] = tag
        R = ((st or {}).get("R") or {}).get(k) or {}
        row = {"schema": SCHEMA_FEED, "generated_at_utc": nowz, "slate_date": slate,
               "forecast_generated_utc": forecast.get("generated"), "game_id": str(pl["event_id"]),
               "start_utc": g.get("st") if g else None, "team": t,
               "opp": None if g is None else (g["a"] if g["h"] == t else g["h"]),
               "is_home": None if g is None else g["h"] == t,
               "athlete_id": str(pl["athlete_id"]), "player": pl["display"], "player_key": k,
               "status": status,
               "unit_source": "dfo_projected" if dfo is not None else (
                   "carry_forward" if st is not None and st["lu"] is not None else "none"),
               "proj_pp1": proj if use else None, "proj_change": chg if use else None,
               "pp1_class": cls if use else None,
               "realized": {"last_unit_date": (st or {}).get("lu_sd"), "games_since_unit": gsu,
                            "fresh": None if gsu is None else fresh, "in_last_unit": il,
                            "in_base_unit": ib,
                            "last_pp_sec": (((st or {}).get("U") or {}).get(k) or {}).get("pp"),
                            "last_team_pp_sec": (st or {}).get("lu_tpp"),
                            "pp_sec_per_game_last5": (R["pp"] / R["n"]) if R.get("n", 0) > 0 else None,
                            "games_last5": R.get("n", 0), "covered_games": (st or {}).get("n_cov", 0)},
               "projection": None if dfo is None else {
                   "source": "dailyfaceoff", "cap_day": dfo["cap_day"], "captured_utc": dfo["captured_utc"],
                   "page_updated_at": dfo.get("updated_at"), "page_age_hours": pageage,
                   "pregame_ok": True, "listed": len(me) > 0,
                   "groups": grps, "on_pp1": onpp1, "on_pp2": "pp2" in grps,
                   "injury": next((p["inj"] for p in me if p["inj"] is not None), None),
                   "game_time_decision": next((p["gtd"] for p in me if p["gtd"] is not None), None),
                   "open_pp1_slots": 5 - len(dpp1)},
               "team_last_unit": (st or {}).get("lu"), "team_base_unit": (st or {}).get("bu"),
               "team_proj_pp1": dpp1 if dfo is not None else (st or {}).get("lu"),
               "team_vacancies": lb["vac"] if lb is not None else None,
               "flags": flags, "rungs": rungs, "prot_required_on_yes": True,
               "applied": False, "p_adjustment": 0, "stake_usd_change": 0}
        out.append(row)
    out.sort(key=lambda r: (r["game_id"], r["team"], r["player_key"]))
    return out


# ----------------------------------------------------------------- stage D
def annotate_legs(feed, legs):
    """Pre-bet audit rows. Accepts tracker rows (ticker/side/threshold/player/team/logged_at/
    cal_p/model_p) or the short form (tk/sd/th/pl/tm/la/cp/mp)."""
    SH = {r["team"] + "|" + r["player_key"]: r for r in feed}
    byk = {}
    for r in feed:
        byk.setdefault(r["player_key"], []).append(r)
    BYK = {k: v[0] for k, v in byk.items() if len(v) == 1}
    out = []
    for q in legs:
        tk = q.get("ticker") or q.get("tk")
        side = q.get("side") or q.get("sd")
        th = q.get("threshold") if q.get("threshold") is not None else q.get("th")
        pl = q.get("player") or q.get("pl")
        tm = dfo_code(q.get("team") or q.get("tm"))
        qt = q.get("logged_at") or q.get("la")
        cp = q.get("cal_p") if q.get("cal_p") is not None else q.get("cp")
        mp = q.get("model_p") if q.get("model_p") is not None else q.get("mp")
        ask, bid, tip = q.get("ask"), q.get("bid"), q.get("tip")
        amb = "(" in pl
        k = name_key(pl)
        r = SH.get(tm + "|" + k) or BYK.get(k)
        rg = None
        if r is not None:
            rr = [x for x in r["rungs"] if x["market"] == "points" and x["k"] == th]
            rg = rr[0] if rr else None
        ok = r is not None and not amb
        fl = r["flags"] if ok else []
        tag = None
        if ok and side == "no":
            if r["proj_change"] == "PROMOTED" or "PP1_PROMOTED_LAST_GAME" in fl or "PP1_VACANCY_FILL" in fl:
                tag = "NO_CEILING_ROLE_RISING_CAUTION"
            elif "PP1_DEMOTED_LAST_GAME" in fl or r["proj_change"] == "DEMOTED":
                tag = "NO_CEILING_DEMOTED_WATCH"
            elif r["proj_pp1"] is True:
                tag = "NO_CEILING_PP1_MEMBER_WATCH"
        out.append({"schema": SCHEMA_LEG, "ticker": tk, "side": side, "market": "points",
                    "threshold": th, "player": pl, "player_key": k, "team": tm,
                    "slate_date": r["slate_date"] if r is not None else None, "tip": tip,
                    "quote_time": qt, "ask": ask, "bid": bid,
                    "mid": ask if bid is None else (ask + bid) / 2,
                    "tracker_cal_p": cp, "tracker_model_p": mp,
                    "join": "AMBIGUOUS_NAME" if amb else ("NO_SHADOW_ROW" if r is None else "OK"),
                    "status": r["status"] if ok else None,
                    "unit_source": r["unit_source"] if ok else None,
                    "proj_pp1": r["proj_pp1"] if ok else None,
                    "proj_change": r["proj_change"] if ok else None,
                    "pp1_class": r["pp1_class"] if ok else None,
                    "in_last_unit": r["realized"]["in_last_unit"] if ok else None,
                    "games_since_unit": r["realized"]["games_since_unit"] if ok else None,
                    "flags": fl,
                    "prod_p_side": None if (rg is None or not ok) else (rg["p_yes"] if side == "yes" else rg["p_no"]),
                    "shadow_tag": tag,
                    "audit": {"prot_required": side == "yes",
                              "yes_without_prot": side == "yes" and "PROT" not in tk,
                              "quote_before_tip": None if tip is None or qt is None else tip > qt,
                              "unit_source_fresh": ok and r["status"] in ("OK_PROJECTED", "OK_CARRY_FORWARD")},
                    "action": "LOG_ONLY", "applied": False, "p_adjustment": 0, "stake_usd_change": 0})
    return out


# ----------------------------------------------------------------- stage E
def postmortem(leg_rows, panel):
    slates = [r["slate_date"] for r in leg_rows if r["slate_date"] is not None]
    slate = slates[0] if slates else None
    B = {p["t"] + "|" + p["k"]: p for p in panel if p["sd"] == slate}
    out = []
    for r in leg_rows:
        b = B.get(r["team"] + "|" + r["player_key"])
        gr = b is not None and r["join"] == "OK"
        pts = (b["g"] + b["a"]) if gr else None
        if not gr:
            won = None
        elif r["side"] == "yes":
            won = 1 if pts >= r["threshold"] else 0
        else:
            won = 1 if r["threshold"] > pts else 0
        call = None
        if gr and b["inow"] is not None and r["proj_pp1"] is not None:
            call = "RIGHT" if r["proj_pp1"] == b["inow"] else "WRONG"
        row = dict(r)
        row.update({"schema": SCHEMA_PM, "graded": gr,
                    "void_reason": None if gr else (r["join"] if r["join"] != "OK" else "NOT_IN_BOX"),
                    "points": pts, "won": won, "pp_sec_tonight": b["pp"] if gr else None,
                    "team_pp_sec_tonight": b["tpp"] if gr else None,
                    "in_unit_tonight": b["inow"] if gr else None, "unit_call": call})
        out.append(row)
    return out


# ----------------------------------------------------------------- self-test and CLI
def _selftest():
    def game(pp, n):
        sk = [{"id": k, "n": k.upper() + k + k, "pos": "C", "grp": "forwards", "toi": 900, "pp": v,
               "g": 0, "a": 0, "s": 1} for k, v in pp.items()]
        return {"eid": "e%d" % n, "dt": "2026-12-%02dT00:00Z" % (11 + 2 * n), "st": "STATUS_FINAL",
                "tm": [{"ab": "AAA", "ha": "home", "sc": 1}, {"ab": "CCC", "ha": "away", "sc": 0}],
                "ou": 6.5, "pl": [{"ab": "AAA", "sk": sk}]}
    base = {"a": 200, "b": 200, "c": 200, "d": 200, "e": 200, "f": 40, "g": 40, "h": 40}
    prev = {"a": 200, "b": 200, "c": 200, "d": 200, "e": 40, "f": 200, "g": 40, "h": 40}
    games = [game(base, n) for n in range(5)] + [game(prev, 5)]
    sched = [{"id": n + 1, "d": "2026-12-%02d" % (10 + 2 * n), "h": "AAA", "a": "CCC", "st": None} for n in range(6)]
    st = [r for r in build_asof(games, sched, "2026-12-27") if r["cur"]][0]
    assert sorted(st["lu"]) == ["aaa", "bbb", "ccc", "ddd", "fff"], st["lu"]
    assert sorted(st["bu"]) == ["aaa", "bbb", "ccc", "ddd", "eee"], st["bu"]
    assert st["gap"] == 0 and st["lua"] == 1
    got = pp1_classes(st, [{"k": k * 3, "d": False} for k in "bcdefgh"])
    want = {"bbb": "INCV", "ccc": "INCV", "ddd": "INCV", "eee": "UPV", "fff": "UPL", "ggg": "NONE", "hhh": "NONE"}
    assert got["cls"] == want, got["cls"]
    assert got["vac"] == ["aaa"] and got["promoted"] == {"eee": "aaa"}, got
    full = pp1_classes(st, [{"k": k * 3, "d": False} for k in "abcdefgh"])["cls"]
    assert full["eee"] == "DNL" and full["fff"] == "UPL" and full["aaa"] == "STAY", full
    early = [r for r in build_asof(games[:2], sched, "2026-12-27") if r["cur"]][0]
    assert pp1_classes(early, [{"k": "bbb", "d": False}])["cls"]["bbb"] == "NA"
    assert name_key("Juraj Slafkovský") == "jurajslafkovsky"
    assert name_key("Elias Pettersson (#25)") == "eliaspettersson"
    print("selftest ok")


def _read_any(paths):
    vals = []
    for p in paths:
        with open(p, "r", encoding="utf-8") as fh:
            text = fh.read()
        try:
            vals.append(json.loads(text))
        except ValueError:
            vals.extend(json.loads(line) for line in text.splitlines() if line.strip())
    return vals


def _emit(rows):
    for r in rows:
        sys.stdout.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("stage-a"); a.add_argument("files", nargs="+")
    b = sub.add_parser("stage-b"); b.add_argument("--cutoff", required=True); b.add_argument("files", nargs="+")
    d = sub.add_parser("dfo"); d.add_argument("--cap-day", required=True); d.add_argument("files", nargs="+")
    c = sub.add_parser("stage-c"); c.add_argument("--forecast", required=True); c.add_argument("files", nargs="+")
    dd = sub.add_parser("stage-d"); dd.add_argument("files", nargs="+")
    e = sub.add_parser("stage-e"); e.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    if args.selftest:
        _selftest()
        return 0
    if args.cmd == "stage-a":
        _emit(parse_espn_summary(v) for v in _read_any(args.files))
    elif args.cmd == "stage-b":
        vals = _read_any(args.files)
        _emit(build_asof([v for v in vals if "eid" in v], [v for v in vals if "id" in v and "h" in v], args.cutoff))
    elif args.cmd == "dfo":
        rows = []
        for p in args.files:
            with open(p, "rb") as fh:
                rows.append(parse_dfo_page(fh.read(), args.cap_day))
        _emit(rows)
    elif args.cmd == "stage-c":
        with open(args.forecast, "r", encoding="utf-8") as fh:
            forecast = json.load(fh)
        vals = [v for v in _read_any(args.files) if isinstance(v, dict)]
        _emit(shadow_rows([v for v in vals if "id" in v and "h" in v], [v for v in vals if "cur" in v],
                          forecast, [v for v in vals if "started_at" in v and "day" in v],
                          [v for v in vals if "cap_day" in v]))
    elif args.cmd == "stage-d":
        vals = _read_any(args.files)
        _emit(annotate_legs([v for v in vals if v.get("schema") == SCHEMA_FEED],
                            [v for v in vals if "tk" in v or ("ticker" in v and "schema" not in v)]))
    elif args.cmd == "stage-e":
        vals = _read_any(args.files)
        _emit(postmortem([v for v in vals if v.get("schema") == SCHEMA_LEG], [v for v in vals if "pp5" in v]))
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())

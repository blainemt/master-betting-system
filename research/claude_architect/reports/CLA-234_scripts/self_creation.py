#!/usr/bin/env python3
"""CLA-234 prototype: NBA-07 self-created shot creation and efficiency (shadow only).

STATUS: this Python port was NOT executed in the authoring session (the runner refused
every python3 form). The logic that produced every number in the report is the set of
jq stage programs saved beside this file (stage_a .. stage_f *.jq). This module mirrors
them one for one; test_self_creation.py asserts equality with the jq outputs under
tests/. Run the tests before any other use:

    cd research/claude_architect/reports/CLA-234_scripts
    python3 -m unittest test_self_creation -v

Safety: reads JSON/JSONL files given on the command line and prints JSONL to stdout.
No database, no network, no production import, no order or RFQ path. Every output row
carries promoted=false, action="NONE" and a $0 stake change.

Stages
  parse      ESPN summary JSON files -> player-game creation counts   (stage A)
  history    prior table + player-games -> strictly-earlier features  (stage B)
  state      prior table + player-games + cutoff -> as-of state rows  (stage C1)
  shadow     state + vendor + slate + scoreboards -> shadow feed      (stage C2)
  legs       shadow feed + leg list -> leg views and ticket rows      (stage D)
  scorecard  leg ledger -> calibration cells and promotion criteria   (stage E)
  switch     leg views + request -> different-player ceiling list     (stage F)
"""
import argparse
import json
import math
import re
import sys
import time
from datetime import datetime, timedelta, timezone

SCHEMA = "cla234.nba07.v1"
VENDOR_SNAPSHOT = "2026-12-26"          # the only Basketball Index snapshot on disk
SEASON_START = "2026-10-20"
STAR_MEAN = 20.0                        # last-20 points mean for the star-creator flag
MIN_GAMES = 8
# 2025-26 league table: class+value -> (makes, assisted makes); u = 1 - assisted / makes
UT = {"AO2": (2823, 2823), "AO3": (1, 1), "CUT2": (6826, 6782), "DR2": (24634, 11301), "DR3": (7, 2),
      "FL2": (1528, 1275), "FL3": (4, 0), "PB2": (5936, 1), "PB3": (0, 0), "POST2": (6393, 2438),
      "POST3": (76, 48), "PU2": (7935, 3068), "PU3": (7750, 3414), "RIM2": (3806, 3057),
      "RUN2": (9281, 5943), "RUN3": (2392, 2371), "SET2": (1464, 1204), "SET3": (22549, 22148)}
KS = ["fga", "fgm", "a3", "m3", "um2", "um3", "am2", "am3", "pba", "pbm", "npa", "sca", "oda", "odm", "odu", "pts"]
SHOT_KEYS = ["fga", "fgm", "a3", "m3", "um2", "um3", "am2", "am3", "pba", "pbm", "npa", "sca", "oda", "odm", "odu"]
CUTS = {"sca_sh": [0.2273986272490989, 0.33996193935843677], "sc_efg": [0.47062436869073676, 0.5090482883392137]}
OD = ("PU", "DR", "POST", "FL")
KT = {"WSH": "WAS", "UTAH": "UTA", "NO": "NOP", "NY": "NYK", "GS": "GSW", "SA": "SAS"}
MON = {"01": "JAN", "02": "FEB", "03": "MAR", "04": "APR", "05": "MAY", "06": "JUN", "10": "OCT", "11": "NOV", "12": "DEC"}


# ---------------------------------------------------------------- small helpers
def jround(x):
    """jq round: half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def r2(x):
    return None if x is None else jround(x * 100) / 100


def mean(xs):
    return None if len(xs) == 0 else sum(xs) / len(xs)


def med(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    return s[(n - 1) // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2


def u(key):
    made, ast = UT.get(key, (0, 0))
    return 1.0 if made == 0 else 1 - ast / made


def shot_class(type_text):
    """ESPN type.text -> creation class. Order matters; None = dropped (heave)."""
    s = type_text.lower()
    if "heave" in s or "no shot" in s:
        return None
    if "putback" in s or "tip" in s:
        return "PB"
    if "alley oop" in s:
        return "AO"
    if "cutting" in s:
        return "CUT"
    if "pullup" in s or "pull-up" in s or "step back" in s:
        return "PU"
    if "driving" in s:
        return "DR"
    if "turnaround" in s or "fade away" in s or "fadeaway" in s or "hook" in s:
        return "POST"
    if "floating" in s:
        return "FL"
    if "running" in s:
        return "RUN"
    if "jump shot" in s or "jump bank" in s:
        return "SET"
    return "RIM"


def text_value(text):
    """Shot value when pointsAttempted is absent: says three point, or 22 feet or more."""
    s = text.lower()
    if "three point" in s:
        return 3
    m = re.search(r"([0-9]+)-foot", s)
    return 3 if (m and int(m.group(1)) >= 22) else 2


def ts(s):
    return datetime.strptime(s[:16] + ":00Z", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def slate_date(dt):
    """Slate date = (UTC tip - 10 hours).date()."""
    return (ts(dt) - timedelta(hours=10)).strftime("%Y-%m-%d")


def dnum(d):
    return datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() / 86400


_DIA = [("č|ć", "c"), ("š", "s"), ("ž", "z"), ("ö|ó|ō", "o"), ("ü|ū|ú", "u"), ("é|è|ē", "e"), ("á|ā", "a"),
        ("í|ī", "i"), ("ñ|ņ", "n"), ("ģ", "g"), ("ķ", "k"), ("đ", "d")]


def _ascii_downcase(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def dia0(s):
    s = _ascii_downcase(s)
    for pat, rep in _DIA:
        s = re.sub(pat, rep, s)
    return s


def toks(name):
    s = re.sub(r"[^a-z ]", "", dia0(name))
    s = re.sub(r" (jr|sr|ii|iii|iv)$", "", s)
    return [t for t in s.split(" ") if t]


def pka(name):
    t = toks(name)
    return (t[0][0:1] + t[-1]).upper()


def pkb(name):
    t = toks(name)
    return (t[0][0:1] + "".join(t[1:])).upper()


def dnorm(name):
    s = dia0(name).replace("-", " ")
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(t for t in s.split(" ") if t)


def kt(abbr):
    return KT.get(abbr, abbr)


# ---------------------------------------------------------------- stage A
def _zero_shots():
    return {k: 0 for k in SHOT_KEYS}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0


def parse_summary(d):
    """One ESPN summary -> one row per player with box minutes above zero."""
    comp = d["header"]["competitions"][0]
    if (((comp.get("status") or {}).get("type") or {}).get("completed", True)) is False:
        return []
    teams = {c["team"]["id"]: {"a": c["team"]["abbreviation"], "ha": c["homeAway"]} for c in comp["competitors"]}
    sd = slate_date(comp["date"])
    per = {}
    for p in d.get("plays") or []:
        if p.get("shootingPlay") is not True:
            continue
        tt = (p.get("type") or {}).get("text") or ""
        if tt.startswith("Free Throw") or "Rebound" in tt:
            continue
        parts = p.get("participants") or []
        if not parts:
            continue
        c = shot_class(tt)
        if c is None:
            continue
        x = p.get("text") or ""
        made = p.get("scoringPlay") is True
        pa = p.get("pointsAttempted")
        v = pa if pa in (2, 3) else text_value(x)
        ast = made and ("assists)" in x) and len(parts) > 1
        aid = (parts[0].get("athlete") or {}).get("id")
        r = per.setdefault(aid if aid is not None else "null", _zero_shots())
        m = 1 if made else 0
        r["fga"] += 1
        r["fgm"] += m
        if v == 3:
            r["a3"] += 1
            r["m3"] += m
        if c == "PB":
            r["pba"] += 1
            r["pbm"] += m
            continue
        r["npa"] += 1
        if made:
            if ast:
                r["am3" if v == 3 else "am2"] += 1
            else:
                r["um3" if v == 3 else "um2"] += 1
                r["sca"] += 1
        else:
            r["sca"] += u(c + str(v))
        if c in OD:
            r["oda"] += 1
            r["odm"] += m
            r["odu"] += 1 if (made and not ast) else 0
    out = []
    for tp in (d.get("boxscore") or {}).get("players") or []:
        tid = tp["team"]["id"]
        st = tp["statistics"][0]
        im, ip = st["names"].index("MIN"), st["names"].index("PTS")
        for a in st.get("athletes") or []:
            stats = a.get("stats") or []
            if not stats:
                continue
            mn = _num(stats[im])
            if mn <= 0:
                continue
            row = {"g": str(d["header"]["id"]), "sd": sd, "se": "2526" if sd < "2026-08-01" else "2627",
                   "id": a["athlete"]["id"], "t": tid, "ta": teams[tid]["a"],
                   "o": ([k for k in sorted(teams) if k != tid] or [None])[0], "ha": teams[tid]["ha"],
                   "nm": a["athlete"].get("displayName"),
                   "pos": ((a["athlete"].get("position") or {}).get("abbreviation")),
                   "st": a.get("starter") is True, "min": mn, "pts": _num(stats[ip])}
            row.update(per.get(a["athlete"]["id"], _zero_shots()))
            out.append(row)
    return out


# ---------------------------------------------------------------- stages B and C1
def zero():
    d = {k: 0 for k in KS}
    d["gp"] = 0
    return d


def zero2():
    d = zero()
    d.update({"wp": [], "wf": [], "wm": []})
    return d


def addrow(c, r):
    for k in KS:
        c[k] += r.get(k) or 0
    c["gp"] += 1


def npm(c):
    return c["um2"] + c["um3"] + c["am2"] + c["am3"]


def lgv(lg):
    return {"uas": (lg["um2"] + lg["um3"]) / npm(lg) if npm(lg) > 0 else 0.32,
            "sca_sh": lg["sca"] / lg["npa"] if lg["npa"] > 0 else 0.32,
            "sc_efg": (lg["um2"] + 1.5 * lg["um3"]) / lg["sca"] if lg["sca"] > 0 else 0.5,
            "scp_sh": (2 * lg["um2"] + 3 * lg["um3"]) / lg["pts"] if lg["pts"] > 0 else 0.24,
            "od_sh": lg["oda"] / lg["fga"] if lg["fga"] > 0 else 0.49}


def rate(num, den, k, r0):
    return (num + k * r0) / (den + k)


def feats(c, pv, L):
    """Shrunk season-to-date features. pv = previous-season sums or None; L = league values."""
    def pr(name, num, den, mn):
        if pv is not None and den(pv) >= mn:
            return num(pv) / den(pv)
        return L[name]
    return {"n": c["gp"],
            "uas": rate(c["um2"] + c["um3"], npm(c), 20, pr("uas", lambda d: d["um2"] + d["um3"], npm, 60)),
            "sca_sh": rate(c["sca"], c["npa"], 40, pr("sca_sh", lambda d: d["sca"], lambda d: d["npa"], 150)),
            "sc_efg": rate(c["um2"] + 1.5 * c["um3"], c["sca"], 60,
                           pr("sc_efg", lambda d: d["um2"] + 1.5 * d["um3"], lambda d: d["sca"], 80)),
            "scp_sh": rate(2 * c["um2"] + 3 * c["um3"], c["pts"], 100,
                           pr("scp_sh", lambda d: 2 * d["um2"] + 3 * d["um3"], lambda d: d["pts"], 300)),
            "od_sh": rate(c["oda"], c["fga"], 40, pr("od_sh", lambda d: d["oda"], lambda d: d["fga"], 150)),
            "v_fgm": npm(c), "v_npa": c["npa"], "v_sca": c["sca"],
            "prior_src": "prior_season" if (pv is not None and pv["npa"] >= 150) else "league"}


def band(v, q):
    return "low" if v <= q[0] else ("mid" if v <= q[1] else "high")


def _push(c, r):
    addrow(c, r)
    c["wp"] = (c["wp"] + [r["pts"]])[-20:]
    c["wf"] = (c["wf"] + [r["fga"]])[-20:]
    c["wm"] = (c["wm"] + [r["min"]])[-20:]
    c["last"] = r["sd"]


def history_features(prior, rows):
    """Stage B: one row per player-game with features from strictly earlier slate dates."""
    lg = dict(prior["lg"])
    cur, df, out = {}, {}, []
    dates = sorted({r["sd"] for r in rows})
    by_date = {d: [r for r in rows if r["sd"] == d] for d in dates}
    for d in dates:
        L = lgv(lg)
        for r in by_date[d]:
            c = cur.get(r["id"]) or zero2()
            f = feats(c, prior["players"].get(r["id"]), L)
            o = df.get(r["o"]) or zero()
            mu = mean(c["wp"])
            us = f["n"] >= MIN_GAMES
            b = band(f["sca_sh"], CUTS["sca_sh"])
            f.update({"pm20": mu, "fga_pg20": mean(c["wf"]), "min20": mean(c["wm"]), "last": c.get("last"),
                      "band": b if us else None, "efg_band": band(f["sc_efg"], CUTS["sc_efg"]) if us else None,
                      "star": bool(us and b == "high" and mu is not None and mu >= STAR_MEAN),
                      "lowfl": bool(us and b == "low")})
            out.append({"g": r["g"], "sd": r["sd"], "id": r["id"], "nm": r["nm"], "ta": r["ta"], "o": r["o"],
                        "min": r["min"], "pts": r["pts"], "fga": r["fga"], "f": f, "L": L,
                        "O": {"d_sc_efg": rate(o["um2"] + 1.5 * o["um3"], o["sca"], 300, L["sc_efg"]),
                              "d_sca_sh": rate(o["sca"], o["npa"], 300, L["sca_sh"])}})
        for r in by_date[d]:
            addrow(lg, r)
            _push(cur.setdefault(r["id"], zero2()), r)
            addrow(df.setdefault(r["o"], zero()), r)
    return out


def build_state(prior, rows, cutoff):
    """Stage C1: league, team and player rows from games with slate date < cutoff."""
    H = sorted([r for r in rows if r["sd"] < cutoff], key=lambda r: (r["sd"], r["g"]))
    lg = dict(prior["lg"])
    cur, df, tm = {}, {}, {}
    for r in H:
        addrow(lg, r)
        c = cur.setdefault(r["id"], zero2())
        _push(c, r)
        c["nm"], c["ta"] = r["nm"], r["ta"]
        addrow(df.setdefault(r["o"], zero()), r)
        t = tm.setdefault(r["t"], {"g": {}})
        t["a"], t["last"] = r["ta"], r["sd"]
        t["g"][r["g"]] = 1
    L = lgv(lg)
    gids = sorted({r["g"] for r in H})
    out = [{"row": "league", "cutoff": cutoff, "games": len(gids), "game_ids": gids, "L": L}]
    for tid in sorted(tm):
        o = df.get(tid) or zero()
        out.append({"row": "team", "cutoff": cutoff, "tid": tid, "team": tm[tid]["a"], "games": len(tm[tid]["g"]),
                    "last_d": tm[tid]["last"], "d_sc_efg": rate(o["um2"] + 1.5 * o["um3"], o["sca"], 300, L["sc_efg"]),
                    "d_sca_sh": rate(o["sca"], o["npa"], 300, L["sca_sh"]), "def_npa": o["npa"]})
    for pid in sorted(cur):
        c = cur[pid]
        f = feats(c, prior["players"].get(pid), L)
        mu = mean(c["wp"])
        us = f["n"] >= MIN_GAMES
        b = band(f["sca_sh"], CUTS["sca_sh"])
        out.append({"row": "player", "cutoff": cutoff, "id": pid, "nm": c["nm"], "ta": c["ta"], "last": c["last"],
                    "f": f, "pm20": mu, "md20": med(c["wp"]), "fga_pg20": mean(c["wf"]), "min20": mean(c["wm"]),
                    "band": b if us else None, "efg_band": band(f["sc_efg"], CUTS["sc_efg"]) if us else None,
                    "star": bool(us and b == "high" and mu is not None and mu >= STAR_MEAN),
                    "lowfl": bool(us and b == "low")})
    return out


# ---------------------------------------------------------------- stage C2
def _wmean(rows, key):
    xs = [r for r in rows if r.get(key) is not None and r.get("min") is not None]
    if not xs:
        return None
    return sum(r[key] * r["min"] for r in xs) / sum(r["min"] for r in xs)


def build_shadow(state_rows, vendor_rows, pred, scoreboards, now=None):
    """Stage C2: one shadow row per player on the slate in the prediction file."""
    LG = [r for r in state_rows if r.get("row") == "league"][0]
    TM = {r["team"]: r for r in state_rows if r.get("row") == "team"}
    PL = {r["id"]: r for r in state_rows if r.get("row") == "player"}
    slate = pred["date"]
    vok = VENDOR_SNAPSHOT < slate and LG["cutoff"] == slate      # as-of guard for the paid snapshot
    VN = {v["id"]: v for v in vendor_rows if v.get("src") == "bbi"}
    EV = {}
    for sb in scoreboards:
        for e in sb.get("events") or []:
            if e["id"] in EV:
                continue
            EV[e["id"]] = {"id": e["id"], "sd": slate_date(e["date"]), "st": e["status"]["type"]["name"],
                           "teams": [{"a": c["team"]["abbreviation"], "ha": c["homeAway"]}
                                     for c in e["competitions"][0]["competitors"]]}
    events = [EV[k] for k in sorted(EV)]
    GD = set(LG["game_ids"])
    MISS = {}
    for e in events:
        if (e["sd"] < slate and e["sd"] >= SEASON_START and e["id"] not in GD
                and e["st"] not in ("STATUS_POSTPONED", "STATUS_CANCELED")):
            for t in e["teams"]:
                MISS.setdefault(t["a"], []).append(e["sd"])
    SL = {e["id"]: e for e in events if e["sd"] == slate}
    players = [pred["players"][k] for k in sorted(pred["players"])]
    OV = {}
    grp = {}
    for v in players:
        if v.get("injury_status") != "Out" and VN.get(v["athlete_id"]) is not None:
            grp.setdefault(v["team"], []).append(VN[v["athlete_id"]])
    for team, vs in grp.items():
        OV[team] = {"n": len(vs), "piso": _wmean(vs, "piso_pct"), "rimdet": _wmean(vs, "rimdet")}
    dc = slate[2:4] + MON[slate[5:7]] + slate[8:10]
    gen = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now if now is not None else time.time()))
    out = []
    for pkey in sorted(pred["players"]):
        v = pred["players"][pkey]
        e = SL.get(v.get("event_id"))
        if e is None:
            continue
        me = ([t for t in e["teams"] if t["a"] == v["team"]] or [None])[0]
        op = ([t for t in e["teams"] if t["a"] != v["team"]] or [None])[0]
        ak = kt([t for t in e["teams"] if t["ha"] == "away"][0]["a"])
        hk = kt([t for t in e["teams"] if t["ha"] == "home"][0]["a"])
        p = PL.get(v["athlete_id"])
        hn = p["f"]["n"] if p else 0
        miss = MISS.get(v["team"], [])
        tlast = (TM.get(v["team"]) or {}).get("last_d")
        recent = [d for d in miss if tlast is None or d > tlast]
        if v.get("injury_status") == "Out":
            status = "PLAYER_OUT"
        elif hn == 0:
            status = "NO_HISTORY"
        elif hn < MIN_GAMES:
            status = "HISTORY_LT_8"
        elif recent:
            status = "STALE_HISTORY"
        else:
            status = "OK"
        us = hn >= MIN_GAMES
        star = bool(p and p["star"])
        lowfl = bool(p and p["lowfl"])
        o = TM.get(op["a"]) if op else None
        ov = OV.get(op["a"]) if op else None
        pmf = ((v.get("markets") or {}).get("player_points") or {}).get("pmf")
        vn = VN.get(v["athlete_id"]) if vok else None
        rungs = []
        for k in range(5, 45, 5):
            py = None if pmf is None else max(1 - sum(pmf[0:k]), 0)
            if p is None or p["md20"] is None:
                region = None
            elif k <= p["md20"]:
                region = "floor"
            elif k > p["pm20"]:
                region = "ceil"
            else:
                region = "mid"
            rungs.append({"k": k, "region": region, "prod_p_yes": r4(py),
                          "prod_p_no": None if py is None else r4(1 - py), "bp87_points_no_window": k >= 35})
        pmn = v.get("projected_minutes_adjusted")
        if pmn is None:
            pmn = v.get("projected_minutes")
        row = {
            "schema_version": SCHEMA, "feature_set": "nba07_self_created_shot_creation", "mode": "shadow",
            "generated_at_utc": gen, "sport": "NBA", "slate_date": slate, "espn_event_id": v["event_id"],
            "tip_utc": v.get("game_tip_utc"), "kalshi_game_code": dc + ak + hk, "kalshi_teams": ak + hk,
            "team": v["team"], "team_kalshi": kt(v["team"]), "opponent": op["a"] if op else None,
            "home_away": me["ha"] if me else None, "athlete_id": v["athlete_id"], "player_name": v["display"],
            "player_norm": dnorm(v["display"]), "pred_key": pkey,
            "kalshi_player_tokens": sorted({kt(v["team"]) + pka(v["display"]), kt(v["team"]) + pkb(v["display"])}),
            "injury_status": v.get("injury_status"), "prod_projected_minutes": pmn, "status": status,
            "history": {"n_games": hn, "last_game_date": p["last"] if p else None,
                        "days_since_last_game": (dnum(slate) - dnum(p["last"])) if p else None,
                        "team_last_game_on_disk": tlast, "team_recent_games_not_on_disk": len(recent),
                        "team_games_not_on_disk": len(miss), "team_missing_dates": miss,
                        "prior_source": p["f"]["prior_src"] if p else None},
            "features": None if p is None else {
                "sca_sh": r4(p["f"]["sca_sh"]), "uas": r4(p["f"]["uas"]), "sc_efg": r4(p["f"]["sc_efg"]),
                "scp_sh": r4(p["f"]["scp_sh"]), "od_sh": r4(p["f"]["od_sh"]), "pts_mean_20": r2(p["pm20"]),
                "pts_median_20": p["md20"], "fga_pg_20": r2(p["fga_pg20"]), "min_mean_20": r2(p["min20"]),
                "v_fgm": p["f"]["v_fgm"], "v_npa": p["f"]["v_npa"], "v_sca": r2(p["f"]["v_sca"]),
                "lg_sca_sh": r4(LG["L"]["sca_sh"]), "lg_sc_efg": r4(LG["L"]["sc_efg"])},
            "bands": {"sca_band": p["band"] if p else None, "sc_efg_band": p["efg_band"] if p else None,
                      "cuts_version": "cuts144_fixed_before_2026-12-01"},
            "opponent_context": {"opp_d_sc_efg": r4(o["d_sc_efg"]) if o else None,
                                 "opp_d_sca_sh": r4(o["d_sca_sh"]) if o else None,
                                 "opp_vendor_piso_pct_minw": r2(ov["piso"]) if (vok and ov) else None,
                                 "opp_vendor_rimdet_minw": r2(ov["rimdet"]) if (vok and ov) else None,
                                 "opp_vendor_players": (ov["n"] if ov else 0) if vok else 0},
            "vendor": {"source": "bball_index", "snapshot_date": VENDOR_SNAPSHOT, "usable_for_slate": vn is not None,
                       "usable_for_backtest": False,
                       "overall_shot_creation": vn.get("sc") if vn else None,
                       "rim_shot_creation": vn.get("rsc") if vn else None,
                       "on_ball_gravity": vn.get("grav") if vn else None,
                       "self_created_shot_making_eff": vn.get("scsme") if vn else None,
                       "off_archetype": vn.get("arch") if vn else None, "off_role": vn.get("orole") if vn else None,
                       "minutes": vn.get("min") if vn else None},
            "rungs": rungs,
            "leg_views": {
                "points_yes_floor": {"shadow_flag": "SC_LOW_CREATION_FLOOR" if lowfl else None, "prot_required": True},
                "points_no_ceiling": {"shadow_flag": "SC_STAR_CREATOR_NO_CEILING" if star else None,
                                      "switch_rank_key": r4(p["f"]["sca_sh"]) if us else None,
                                      "switch_eligible": bool(us and not star and v.get("injury_status") != "Out")},
                "dabble_points_more": {"shadow_flag": "SC_LOW_CREATION_FLOOR" if lowfl else None},
                "dabble_points_less": {"shadow_flag": "SC_STAR_CREATOR_NO_CEILING" if star else None}},
            "flags": (["SC_STAR_CREATOR_NO_CEILING"] if star else []) + (["SC_LOW_CREATION_FLOOR"] if lowfl else [])
                     + (["SC_HISTORY_STALE"] if recent else []),
            "applies_to": ["nba_points_yes_floor", "nba_points_no_ceiling", "dabble_points_more", "dabble_points_less"],
            "promoted": False, "action": "NONE", "leg_adjust_pp": 0, "max_stake_change_usd": 0,
            "notes": "shadow only; play-by-play twin of self-created shot share; never changes a leg"}
        out.append(row)
    return out


# ---------------------------------------------------------------- stage D
_TICKER = re.compile(r"^(?P<ser>KXNBAPTS)(?P<prot>PROT)?-(?P<gm>[0-9A-Z]+)-(?P<tm>[A-Z]{3})(?P<pl>[A-Z]+)(?P<j>[0-9]*)-(?P<k>[0-9]+)$")


def annotate_legs(feed, legs):
    """Stage D: leg views (cla234.nba07.leg.v1) then ticket rows (cla234.nba07.ticket.v1)."""
    KX, DX = {}, {}
    for r in feed:
        for t in r["kalshi_player_tokens"]:
            KX.setdefault(r["kalshi_game_code"] + "|" + t, []).append(r)
        DX.setdefault(r["slate_date"] + "|" + r["player_norm"], []).append(r)
    views = []
    for l in legs:
        base = {"leg_id": l["leg_id"], "book": l.get("book"),
                "ticket_id": l.get("ticket_id") or l.get("slip_id"), "slate_date": l.get("slate_date"),
                "ask": l.get("ask"), "bid": l.get("bid"), "y": l.get("y")}
        q = None
        if l.get("book") == "kalshi":
            m = _TICKER.match(l.get("ticker") or "")
            if m is None:
                q = {"why": "market_not_covered"}
            else:
                key = m.group("gm") + "|" + m.group("tm")
                cand = KX.get(key + m.group("pl")) or KX.get(key + re.sub(r"(PG|SG|SF|PF)$", "", m.group("pl"))) or []
                q = {"k": int(m.group("k")), "side": _ascii_downcase(l["side"]), "prot": m.group("prot") is not None,
                     "cand": cand}
        elif l.get("book") == "dabble":
            if _ascii_downcase(l.get("stat") or "") != "points":
                q = {"why": "market_not_covered"}
            else:
                sd = _ascii_downcase(l["side"])
                q = {"k": int(math.floor(l["line"] + 0.5)), "side": "yes" if sd in ("more", "over") else "no",
                     "prot": None, "cand": DX.get((l.get("slate_date") or "") + "|" + dnorm(l["player"])) or []}
        else:
            q = {"why": "book_not_covered"}
        if q.get("why"):
            views.append(dict(base, schema_version="cla234.nba07.leg.v1", matched=False, why=q["why"]))
            continue
        if len(q["cand"]) != 1:
            views.append(dict(base, schema_version="cla234.nba07.leg.v1", matched=False,
                              why="player_not_in_feed" if len(q["cand"]) == 0 else "no_unique_player",
                              side=q["side"], k=q["k"], prot=q["prot"]))
            continue
        r, k, side = q["cand"][0], q["k"], q["side"]
        ft = r.get("features") or {}
        mu, md = ft.get("pts_mean_20"), ft.get("pts_median_20")
        rg = ([x for x in r["rungs"] if x["k"] == k] or [None])[0]
        star = "SC_STAR_CREATOR_NO_CEILING" in r["flags"]
        low = "SC_LOW_CREATION_FLOOR" in r["flags"]
        stale = "SC_HISTORY_STALE" in r["flags"]
        if mu is None:
            cls = None
        elif side == "yes":
            cls = "points_yes_floor" if k <= md else ("points_yes_breakout" if k > mu else "points_yes_mid")
        else:
            cls = "points_no_ceiling" if k > mu else ("points_no_fade" if k <= md else "points_no_mid")
        ask, bid = l.get("ask"), l.get("bid")
        kal = l.get("book") == "kalshi"
        flags = ((["SC_STAR_CREATOR_NO_CEILING"] if (side == "no" and star) else [])
                 + (["SC_LOW_CREATION_FLOOR"] if (side == "yes" and low and cls == "points_yes_floor") else [])
                 + (["SC_HISTORY_STALE"] if stale else []))
        notes = ((["YES_PROP_WITHOUT_PROT"] if (kal and side == "yes" and not q["prot"]) else [])
                 + (["POINTS_NO_BELOW_35_OUTSIDE_BP87"] if (kal and side == "no" and k < 35) else [])
                 + (["WATCH_STAR_CREATOR_35PLUS_NO"] if (side == "no" and star and k >= 35) else [])
                 + (["PLAYER_LISTED_OUT"] if r["status"] == "PLAYER_OUT" else [])
                 + (["NO_SHADOW_FEATURES"] if r["status"] in ("NO_HISTORY", "HISTORY_LT_8") else []))
        views.append(dict(base, schema_version="cla234.nba07.leg.v1", slate_date=r["slate_date"], matched=True, why=None,
                          athlete_id=r["athlete_id"], player_name=r["player_name"], team=r["team"], market="points",
                          side=side, k=k, prot=q["prot"], leg_class=cls, status=r["status"],
                          n_games=r["history"]["n_games"], sca_sh=ft.get("sca_sh"), sca_band=r["bands"]["sca_band"],
                          star_creator=star, low_creation=low, pts_mean_20=mu, fga_pg_20=ft.get("fga_pg_20"),
                          prod_p_side=None if rg is None else (rg["prod_p_yes"] if side == "yes" else rg["prod_p_no"]),
                          mid=r4((ask + bid) / 2) if (ask is not None and bid is not None) else None,
                          quote_ok=bool(ask is not None and bid is not None and (ask - bid) < 0.05),
                          flags_applicable=flags, audit_notes=notes,
                          switch_rank_key=r["leg_views"]["points_no_ceiling"]["switch_rank_key"],
                          promoted=False, action="NONE", leg_adjust_pp=0, max_stake_change_usd=0))
    tickets = {}
    for v in views:
        if v["ticket_id"] is not None:
            tickets.setdefault(v["ticket_id"], []).append(v)
    out = list(views)
    for tid in sorted(tickets):
        g = tickets[tid]
        mt = [v for v in g if v["matched"]]
        out.append({"schema_version": "cla234.nba07.ticket.v1", "ticket_id": tid, "book": g[0]["book"],
                    "n_legs": len(g), "n_matched": len(mt),
                    "n_flagged": len([v for v in mt if [f for f in v["flags_applicable"] if f != "SC_HISTORY_STALE"]]),
                    "dabble_sixteen_ok": (len(g) == 16) if g[0]["book"] == "dabble" else None,
                    "kalshi_yes_without_prot": len([v for v in mt if "YES_PROP_WITHOUT_PROT" in v["audit_notes"]]),
                    "star_creator_no_legs": len([v for v in mt if "SC_STAR_CREATOR_NO_CEILING" in v["flags_applicable"]]),
                    "promoted": False, "action": "NONE", "max_stake_change_usd": 0})
    return out


# ---------------------------------------------------------------- stage E
def _solve(A, b):
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for i in range(n):
        p = M[i][i]
        nrow = [x / p for x in M[i]]
        M = [nrow if r == i else [M[r][c] - M[r][i] * nrow[c] for c in range(n + 1)] for r in range(n)]
    return [M[i][n] for i in range(n)]


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(len(a)))


def _groups(rows, key):
    g = {}
    for r in rows:
        g.setdefault(key(r), []).append(r)
    return [g[k] for k in sorted(g)]


def _cs(rows, f, key):
    n = len(rows)
    m = sum(f(r) for r in rows) / n
    dd = [sum(f(r) for r in g) - len(g) * m for g in _groups(rows, key)]
    C = len(dd)
    se = None if C < 2 else math.sqrt(sum(x * x for x in dd) * C / (C - 1)) / n
    return m, se, C


def _zz(m, se):
    return None if (se is None or se == 0) else r2(m / se)


def _cell(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    m, se, C = _cs(rows, lambda r: r["y"] - r["mid"], lambda r: r["d"])
    m2, se2, C2 = _cs(rows, lambda r: r["y"] - r["mid"], lambda r: r["id"])
    return {"n": n, "dates": C, "players": C2, "hits": sum(r["y"] for r in rows), "hit": r4(mean([r["y"] for r in rows])),
            "ask": r4(mean([r["ask"] for r in rows])), "mid": r4(mean([r["mid"] for r in rows])),
            "gap_ask_pp": r2(mean([r["y"] - r["ask"] for r in rows]) * 100), "gap_mid_pp": r2(m * 100),
            "se_date_pp": None if se is None else r2(se * 100), "z_date": _zz(m, se), "z_player": _zz(m2, se2),
            "brier_ask": r4(mean([(r["y"] - r["ask"]) ** 2 for r in rows])),
            "brier_mid": r4(mean([(r["y"] - r["mid"]) ** 2 for r in rows]))}


def _slope(rows, f, h, key):
    if len(rows) < 3:
        return None
    mx, my = mean([f(r) for r in rows]), mean([h(r) for r in rows])
    sxx = sum((f(r) - mx) ** 2 for r in rows)
    if sxx == 0:
        return None
    b = sum((f(r) - mx) * (h(r) - my) for r in rows) / sxx
    uu = [sum((f(r) - mx) * ((h(r) - my) - b * (f(r) - mx)) for r in g) for g in _groups(rows, key)]
    C = len(uu)
    return {"b": b, "se": None if C < 2 else math.sqrt(sum(x * x for x in uu) * C / (C - 1)) / sxx, "C": C}


def _ols(rows, key):
    K = len(rows[0]["x"])
    XX = [[sum(r["x"][a] * r["x"][b] for r in rows) for b in range(K)] for a in range(K)]
    Xy = [sum(r["x"][a] * r["y"] for r in rows) for a in range(K)]
    w = _solve(XX, Xy)
    inv = [_solve(XX, [1 if i == j else 0 for i in range(K)]) for j in range(K)]
    S = [[sum(r["x"][a] * (r["y"] - _dot(w, r["x"])) for r in g) for a in range(K)] for g in _groups(rows, key)]
    C = len(S)
    M = [[sum(s[a] * s[b] for s in S) for b in range(K)] for a in range(K)]
    se = [math.sqrt(_dot(inv[a], [_dot(M[b], inv[a]) for b in range(K)]) * C / (C - 1)) for a in range(K)]
    return {"w": w, "se": se, "C": C, "n": len(rows)}


def _sig(x):
    return 1 / (1 + math.exp(-x))


def _lgt(p):
    p = min(max(p, 0.001), 0.999)
    return math.log(p / (1 - p))


def _fitoff(rows, lam):
    K = len(rows[0]["x"])
    w = [0.0] * K
    for _ in range(25):
        ps = [_sig(r["off"] + _dot(w, r["x"])) for r in rows]
        g = [sum(r["x"][a] * (r["y"] - p) for r, p in zip(rows, ps)) - lam * w[a] for a in range(K)]
        Hs = [[sum(r["x"][a] * r["x"][b] * p * (1 - p) for r, p in zip(rows, ps)) + (lam if a == b else 0)
               for b in range(K)] for a in range(K)]
        dl = _solve(Hs, g)
        w = [w[a] + dl[a] for a in range(K)]
    return w


def _norm(r):
    if "schema_version" in r:
        return {"m": r.get("matched"), "n": r.get("n_games") or 0, "d": r.get("slate_date"), "id": r.get("athlete_id"),
                "side": r.get("side"), "k": r.get("k"), "ask": r.get("ask"), "bid": r.get("bid"), "y": r.get("y"),
                "band": r.get("sca_band"), "star": r.get("star_creator"), "lowfl": r.get("low_creation"),
                "pm20": r.get("pts_mean_20"), "sca_sh": r.get("sca_sh")}
    return r


def scorecard(rows, cfg=None):
    """Stage E: calibration cells and the CLA-144 section 10.4 promotion criteria on a leg ledger."""
    if cfg is None:                                   # jq form: an optional {"cfg": {...}} row in the stream
        cfg = next((r["cfg"] for r in rows if "cfg" in r), None)
    mind = (cfg or {}).get("min_date") or "0000-00-00"
    Q = []
    for r in rows:
        if "cfg" in r or "ticket" in (r.get("schema_version") or ""):
            continue
        r = _norm(r)
        if (r.get("y") is not None and r.get("m") is True and (r.get("n") or 0) >= MIN_GAMES and r.get("ask") is not None
                and r.get("bid") is not None and (r["ask"] - r["bid"]) < 0.05 and r["d"] >= mind):
            Q.append(dict(r, mid=(r["ask"] + r["bid"]) / 2))
    NO = [r for r in Q if r["side"] == "no" and r["ask"] >= 0.9]
    YES = [r for r in Q if r["side"] == "yes" and r["ask"] >= 0.9]
    HL = [r for r in NO if r["band"] in ("high", "low")]
    ind = lambda r: 1 if r["band"] == "high" else 0
    gap = lambda r: r["y"] - r["mid"]
    c2d = _slope(HL, ind, gap, lambda r: r["d"])
    c2p = _slope(HL, ind, gap, lambda r: r["id"])
    R3 = [{"x": [1, (r["sca_sh"] - 0.32) / 0.12, (r["pm20"] - 15) / 7], "y": r["y"] - r["mid"], "d": r["d"], "id": r["id"]}
          for r in NO]
    c3 = _ols(R3, lambda r: r["d"]) if (len(R3) >= 30 and len({r["d"] for r in R3}) >= 3) else None
    c4 = _cell([r for r in NO if r["band"] == "high" and r["pm20"] < 20])
    dates = sorted({r["d"] for r in NO})
    WF = []
    for i in range(5, len(dates)):
        mk = lambda r: {"off": _lgt(r["mid"]), "y": r["y"], "z": (r["sca_sh"] - 0.32) / 0.12}
        tr = [mk(r) for r in NO if r["d"] < dates[i]]
        te = [mk(r) for r in NO if r["d"] == dates[i]]
        if len(tr) < 50 or not te:
            continue
        w0 = _fitoff([dict(r, x=[1]) for r in tr], 0.1)
        w1 = _fitoff([dict(r, x=[1, r["z"]]) for r in tr], 0.1)
        WF.append({"d": dates[i], "n": len(te),
                   "b0": sum((r["y"] - _sig(r["off"] + w0[0])) ** 2 for r in te),
                   "b1": sum((r["y"] - _sig(r["off"] + w1[0] + w1[1] * r["z"])) ** 2 for r in te),
                   "braw": sum((r["y"] - _sig(r["off"])) ** 2 for r in te), "c": w1[1]})
    lf = _cell([r for r in YES if r["band"] == "low"])
    nd, nh = len(dates), len([r for r in NO if r["band"] == "high"])
    wins = len([w for w in WF if w["b1"] < w["b0"]])
    tn = sum(w["n"] for w in WF)

    def bucket(rows_, lo, hi):
        c = _cell([r for r in rows_ if lo <= r["ask"] < hi])
        c["ask_lo"] = lo
        return c
    bk = [(0.9, 0.93), (0.93, 0.96), (0.96, 1.01)]
    c2ok = bool(c2d and c2p and c2d["se"] is not None and c2p["se"] is not None and c2d["b"] <= -0.03
                and c2d["b"] / c2d["se"] <= -2.5 and c2p["b"] / c2p["se"] <= -2)
    out = {
        "schema_version": "cla234.nba07.scorecard.v1",
        "window": {"min_date": mind, "first": min([r["d"] for r in Q]) if Q else None,
                   "last": max([r["d"] for r in Q]) if Q else None, "dates": len({r["d"] for r in Q}), "legs": len(Q)},
        "calibration": {"points_yes": [bucket(YES, a, b) for a, b in bk], "points_no": [bucket(NO, a, b) for a, b in bk],
                        "all_yes": _cell(YES), "all_no": _cell(NO)},
        "bands": {"points_no_ask90": {b: _cell([r for r in NO if r["band"] == b]) for b in ("low", "mid", "high")},
                  "points_yes_ask90": {"low": lf, "mid": _cell([r for r in YES if r["band"] == "mid"]),
                                       "high": _cell([r for r in YES if r["band"] == "high"])}},
        "flags": {"star_no": _cell([r for r in NO if r["star"]]), "not_star_no": _cell([r for r in NO if not r["star"]]),
                  "star_no_35plus": _cell([r for r in NO if r["star"] and r["k"] >= 35]),
                  "star_no_below35": _cell([r for r in NO if r["star"] and r["k"] < 35]),
                  "high_under20_no": c4, "low_floor_yes": lf},
        "criteria": {
            "c1_sample": {"dates": nd, "flagged_legs": nh, "need_dates": 30, "need_legs": 400,
                          "pass": nd >= 30 and nh >= 400},
            "c2_high_minus_low": {"gap_pp": None if c2d is None else r2(c2d["b"] * 100),
                                  "z_date": None if c2d is None else _zz(c2d["b"], c2d["se"]),
                                  "z_player": None if c2p is None else _zz(c2p["b"], c2p["se"]), "pass": c2ok},
            "c3_slope_with_points_mean": {"pass": False} if c3 is None else {
                "sca_slope_pp": r2(c3["w"][1] * 100), "sca_z": _zz(c3["w"][1], c3["se"][1]),
                "pm20_slope_pp": r2(c3["w"][2] * 100), "pm20_z": _zz(c3["w"][2], c3["se"][2]),
                "pass": (c3["w"][1] / c3["se"][1]) <= -2},
            "c4_under20_gap": {"n": c4["n"], "gap_mid_pp": c4.get("gap_mid_pp"),
                               "pass": c4["n"] > 0 and c4["gap_mid_pp"] <= -2},
            "c5_second_stage": {"test_dates": len(WF), "test_legs": tn, "wins": wins,
                                "win_share": r4(wins / len(WF)) if WF else None,
                                "brier_raw_mid": r4(sum(w["braw"] for w in WF) / tn) if WF else None,
                                "brier_recal_mid": r4(sum(w["b0"] for w in WF) / tn) if WF else None,
                                "brier_with_sca": r4(sum(w["b1"] for w in WF) / tn) if WF else None,
                                "pass": bool(WF) and wins / len(WF) >= 0.7}},
        "low_floor_rule": {"dates": len({r["d"] for r in YES}), "flagged_legs": lf["n"],
                           "gap_mid_pp": lf.get("gap_mid_pp"), "z_date": lf.get("z_date"), "need_dates": 30,
                           "need_legs": 300},
        "promoted": False, "action": "NONE", "max_stake_change_usd": 0}
    cr = out["criteria"]
    if not cr["c1_sample"]["pass"]:
        vs = "SHADOW_INSUFFICIENT_SAMPLE"
    elif not cr["c2_high_minus_low"]["pass"]:
        vs = "RETIRE"
    elif not (cr["c3_slope_with_points_mean"]["pass"] and cr["c4_under20_gap"]["pass"]):
        vs = "HAND_TO_BP87_REVIEW"
    elif not cr["c5_second_stage"]["pass"]:
        vs = "SHADOW_KEEP"
    else:
        vs = "ELIGIBLE_FOR_WARNING_REVIEW"
    lr = out["low_floor_rule"]
    if lr["dates"] < 30 or lr["flagged_legs"] < 300:
        vl = "SHADOW_INSUFFICIENT_SAMPLE"
    elif lr["gap_mid_pp"] <= -3 and lr["z_date"] is not None and lr["z_date"] <= -2.5:
        vl = "ELIGIBLE_FOR_WARNING_REVIEW"
    else:
        vl = "RETIRE"
    out["verdict_star_flag"], out["verdict_low_floor_flag"] = vs, vl
    return out


# ---------------------------------------------------------------- stage F
def switch_candidates(leg_views, rq):
    """Stage F: when a NO ceiling is at its exposure cap, list different-player ceilings at the same
    or a safer rung floor. Never proposes a tighter rung. Advisory only."""
    kmin, pmin = rq.get("min_k") or 35, rq.get("min_p") or 0.92
    capped = set(rq.get("capped_athlete_ids") or [])
    out = []
    for v in leg_views:
        if not (v.get("schema_version") == "cla234.nba07.leg.v1" and v.get("matched") is True and v.get("book") == "kalshi"
                and v.get("side") == "no" and v.get("leg_class") == "points_no_ceiling" and v["k"] >= kmin):
            continue
        if v["athlete_id"] in capped or v["status"] in ("PLAYER_OUT", "NO_HISTORY", "HISTORY_LT_8"):
            continue
        if not (v["quote_ok"] and v["prod_p_side"] is not None):
            continue
        pa = min(v["prod_p_side"], v["mid"])
        out.append({"schema_version": "cla234.nba07.switch.v1", "leg_id": v["leg_id"], "slate_date": v["slate_date"],
                    "athlete_id": v["athlete_id"], "player_name": v["player_name"], "team": v["team"], "side": v["side"],
                    "k": v["k"], "ask": v["ask"], "bid": v["bid"], "mid": v["mid"], "prod_p_side": v["prod_p_side"],
                    "p_anchor": pa, "p_bucket": int(math.floor(pa * 100 + 0.000001)), "meets_min_p": pa >= pmin,
                    "star_creator": v["star_creator"], "switch_rank_key": v["switch_rank_key"],
                    "sca_band": v["sca_band"], "pts_mean_20": v["pts_mean_20"], "status": v["status"],
                    "advisory_only": True, "promoted": False, "action": "NONE", "max_stake_change_usd": 0})
    out.sort(key=lambda r: (0 if r["meets_min_p"] else 1, 1 if r["star_creator"] else 0, -r["p_bucket"],
                            r["switch_rank_key"]))
    for i, r in enumerate(out):
        r["rank"] = i + 1
    return out


# ---------------------------------------------------------------- CLI
def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def read_json(path):
    with open(path) as f:
        return json.load(f)


def _emit(rows):
    for r in rows:
        sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-234 NBA-07 shadow prototype (prints JSONL; writes no files)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("parse"); s.add_argument("summaries", nargs="+")
    s = sub.add_parser("history"); s.add_argument("--prior", required=True); s.add_argument("--pg", required=True)
    s = sub.add_parser("state"); s.add_argument("--prior", required=True); s.add_argument("--pg", required=True)
    s.add_argument("--cutoff", required=True)
    s = sub.add_parser("shadow"); s.add_argument("--state", required=True); s.add_argument("--vendor", required=True)
    s.add_argument("--pred", required=True); s.add_argument("--scoreboard", nargs="+", required=True)
    s = sub.add_parser("legs"); s.add_argument("--feed", required=True); s.add_argument("--legs", required=True)
    s = sub.add_parser("scorecard"); s.add_argument("--ledger", required=True); s.add_argument("--min-date")
    s = sub.add_parser("switch"); s.add_argument("--views", required=True); s.add_argument("--capped", nargs="+", required=True)
    s.add_argument("--min-k", type=int, default=35); s.add_argument("--min-p", type=float, default=0.92)
    a = ap.parse_args(argv)
    if a.cmd == "parse":
        for path in a.summaries:
            try:
                _emit(parse_summary(read_json(path)))
            except (ValueError, KeyError) as ex:          # corrupt or partial summary: skip, report on stderr
                sys.stderr.write("skip %s: %s\n" % (path, ex))
    elif a.cmd == "history":
        _emit(history_features(read_json(a.prior), read_jsonl(a.pg)))
    elif a.cmd == "state":
        _emit(build_state(read_json(a.prior), read_jsonl(a.pg), a.cutoff))
    elif a.cmd == "shadow":
        _emit(build_shadow(read_jsonl(a.state), read_jsonl(a.vendor), read_json(a.pred), [read_json(p) for p in a.scoreboard]))
    elif a.cmd == "legs":
        _emit(annotate_legs(read_jsonl(a.feed), read_jsonl(a.legs)))
    elif a.cmd == "scorecard":
        _emit([scorecard(read_jsonl(a.ledger), {"min_date": a.min_date} if a.min_date else None)])
    elif a.cmd == "switch":
        _emit(switch_candidates(read_jsonl(a.views), {"capped_athlete_ids": a.capped, "min_k": a.min_k, "min_p": a.min_p}))


if __name__ == "__main__":
    main()

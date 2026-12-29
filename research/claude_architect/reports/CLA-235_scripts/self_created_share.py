#!/usr/bin/env python3
"""CLA-235 prototype: self-created share of all shot attempts (catalog NBA-08).

STATUS: this file is a line-for-line port of the jq stages in this folder
(stage1..stage8 plus defs_*.jq). The jq stages were executed and produced
every number in the report. THIS PYTHON FILE HAS NEVER BEEN EXECUTED: the
research runner refuses python3. Run

    python3 -m unittest test_self_created_share -v

in this folder before any use. The tests compare this module with the jq
outputs saved under tests/.

Research and shadow use only. Reads ESPN NBA summary JSON, the production
forecast JSON and ESPN scoreboard JSON. Opens no database, edits no production
module, places no bet, sends no RFQ. Every shadow row has promoted = False,
action = "NONE", leg_adjust_pp = 0 and max_stake_change_usd = 0.

Definitions (report section 3):
  u[type]  league share of made shots of an ESPN shot type that carried no
           assist, from games on earlier Pacific dates only (0.30 until the
           type has 30 makes); tips, putbacks and heaves are left out
  sc       unassisted non-tip makes + sum over non-tip misses of u[type]
  scs20    sum sc / sum attempts over the previous 20 games   (the twin)
  um20     unassisted non-tip makes / non-tip makes           (free proxy)
  scm20    estimated self-created misses / non-tip misses
"""
import argparse
import calendar
import glob
import json
import math
import re
import time

SCHEMA_ROW = "cla235.nba08.v1"
SCHEMA_LEG = "cla235.nba08.leg.v1"
SCHEMA_TABLE = "cla235.league_type_rates.v1"
FALLBACK_U = 0.3
MIN_TYPE_MAKES = 30
WINDOW = 20
SHORT_WINDOW = 5
MIN_SHORT_ATTEMPTS = 30
MIN_PRIOR_GAMES = 8
MIN_MEAN_MINUTES = 15
MIN_WINDOW_ATTEMPTS = 60
MIN_THREES_FOR_SHARE = 20
TIER_CUTS = (0.19, 0.34)
DRIFT_CUT = 0.05
RUNGS = tuple(range(5, 41, 5))
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
KALSHI_TEAM = {"WSH": "WAS", "UTAH": "UTA", "NO": "NOP", "NY": "NYK", "GS": "GSW", "SA": "SAS"}
SIDE_ALIASES = {"over": "yes", "more": "yes", "under": "no", "less": "no"}
APPLIES_TO = ["nba_points_yes_floor", "nba_points_no_ceiling", "nba_threes_yes_floor",
              "nba_threes_no_ceiling", "dabble_points_over", "dabble_points_under"]
NOTES = "shadow only; twin of charted self-created share; no probability or gate effect"
_DIA = (("č|ć", "c"), ("š", "s"), ("ž", "z"), ("ö|ó|ō", "o"), ("ü|ū|ú", "u"), ("é|è|ē", "e"),
        ("á|ā", "a"), ("í|ī", "i"), ("ñ|ņ", "n"), ("ģ", "g"), ("ķ", "k"), ("đ", "d"))


# ---------------------------------------------------------------- helpers

def jround(x):
    """jq round(): half away from zero (Python round() is half-to-even)."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def r2(x):
    return None if x is None else jround(x * 100) / 100


def _num(v):
    try:
        f = float(v if v is not None else "0")
    except (TypeError, ValueError):
        return 0
    return int(f) if f == int(f) else f


def _pair(v):
    out = []
    for part in str(v if v is not None else "0-0").split("-"):
        try:
            f = float(part)
            out.append(int(f) if f == int(f) else f)
        except ValueError:
            out.append(0)
    return out


def epoch(iso):
    return calendar.timegm(time.strptime(iso[:16], "%Y-%m-%dT%H:%M"))


def pacific_date(iso):
    return time.strftime("%Y-%m-%d", time.gmtime(epoch(iso) - 28800))


def day_number(date):
    return calendar.timegm(time.strptime(date, "%Y-%m-%d")) / 86400


def mean(xs):
    return None if len(xs) == 0 else sum(xs) / len(xs)


def sample_sd(xs):
    if len(xs) < 2:
        return 0
    m = mean(xs)
    return math.sqrt(sum((x - m) * (x - m) for x in xs) / (len(xs) - 1))


def clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def sig(x):
    return 1 / (1 + math.exp(-x))


def dot(w, x):
    return sum(w[j] * x[j] for j in range(len(w)))


# ---------------------------------------------------------------- stage 1

def stage1(summary):
    """ESPN summary -> one game row with box lines and field-goal attempts."""
    comp = summary["header"]["competitions"][0]
    teams = [{"tid": c["team"]["id"], "a": c["team"]["abbreviation"], "ha": c["homeAway"],
              "s": _num(c.get("score"))} for c in comp["competitors"]]
    abbr = {t["tid"]: t["a"] for t in teams}
    box = []
    for team in (summary.get("boxscore") or {}).get("players") or []:
        tid = team["team"]["id"]
        stats = team["statistics"][0]
        names = stats.get("names") or []
        for a in stats.get("athletes") or []:
            vals = a.get("stats") or []
            st = {names[i]: (vals[i] if i < len(vals) else None) for i in range(len(names))}
            fg, tp, ft = _pair(st.get("FG")), _pair(st.get("3PT")), _pair(st.get("FT"))
            others = [t["a"] for t in teams if t["tid"] != tid]
            box.append({
                "id": a["athlete"]["id"], "n": a["athlete"]["displayName"], "t": abbr.get(tid),
                "opp": others[0] if others else None,
                "pos": ((a["athlete"].get("position") or {}).get("abbreviation")),
                "st": a.get("starter"), "min": _num(st.get("MIN")), "pts": _num(st.get("PTS")),
                "fgm": fg[0], "fga": fg[1] if len(fg) > 1 else None,
                "tpm": tp[0], "tpa": tp[1] if len(tp) > 1 else None,
                "ftm": ft[0], "fta": ft[1] if len(ft) > 1 else None})
    shots = []
    for p in summary.get("plays") or []:
        text = p.get("text") or ""
        pa = p.get("pointsAttempted")
        if pa is None or pa is False:
            pa = 1 if "free throw" in text else 3 if "three point" in text else 2
        if p.get("shootingPlay") is not True or pa < 2:
            continue
        parts = p.get("participants") or []
        shooter = ((parts[0].get("athlete") or {}).get("id")) if parts else None
        made = 1 if p.get("scoringPlay") is True else 0
        shots.append([shooter, (p.get("team") or {}).get("id"), (p.get("type") or {}).get("text"),
                      pa, made, 1 if (made and " assists" in text) else 0,
                      1 if "blocks" in text else 0, (p.get("period") or {}).get("number")])
    return {"g": summary["header"]["id"], "dt": comp["date"], "d": pacific_date(comp["date"]),
            "teams": teams, "box": box, "sh": shots}


# ---------------------------------------------------------------- stage 2

def _is_tip(shot):
    return re.search("Tip|Putback", shot[2] or "") is not None


def _counts(shots):
    out = {}
    for s in shots:
        out[s[2]] = out.get(s[2], 0) + 1
    return out


_ZERO = {"fa": 0, "fm": 0, "am": 0, "ta": 0, "tm": 0, "um": 0, "a3": 0, "m3": 0, "um3": 0,
         "mx": {}, "kx": {}, "mx3": {}}


def stage2(game):
    """Game row -> one row per player who played (box minutes above zero)."""
    per = {}
    for s in game["sh"]:
        if s[0] is None or re.search("Heave|No Shot", s[2] or ""):
            continue
        per.setdefault(s[0], []).append(s)
    rows = []
    for b in game["box"]:
        if not b["min"] > 0:
            continue
        ss = per.get(b["id"])
        if ss is None:
            c = {k: (dict(v) if isinstance(v, dict) else v) for k, v in _ZERO.items()}
        else:
            nt = [s for s in ss if not _is_tip(s)]
            c = {"fa": len(ss), "fm": sum(s[4] for s in ss), "am": sum(s[5] for s in ss),
                 "ta": sum(1 for s in ss if _is_tip(s)),
                 "tm": sum(s[4] for s in ss if _is_tip(s)),
                 "um": sum(1 for s in nt if s[4] == 1 and s[5] == 0),
                 "a3": sum(1 for s in ss if s[3] == 3),
                 "m3": sum(1 for s in ss if s[3] == 3 and s[4] == 1),
                 "um3": sum(1 for s in ss if s[3] == 3 and s[4] == 1 and s[5] == 0),
                 "mx": _counts([s for s in nt if s[4] == 0]),
                 "kx": _counts([s for s in nt if s[4] == 1]),
                 "mx3": _counts([s for s in ss if s[3] == 3 and s[4] == 0])}
        row = {"g": game["g"], "dt": game["dt"], "d": game["d"]}
        row.update(b)
        row.update(c)
        rows.append(row)
    return rows


# ---------------------------------------------------------------- stage 3

def _rate(acc):
    return {t: (jround((c["m"] - c["a"]) / c["m"] * 10000) / 10000 if c["m"] >= MIN_TYPE_MAKES else None)
            for t, c in acc.items()}


def league_table(games):
    """As-of table: dates[d] uses only games on Pacific dates before d."""
    by_date = {}
    for g in games:
        by_date.setdefault(g["d"], []).append(g)
    acc, dates = {}, {}
    for d in sorted(by_date):
        dates[d] = _rate(acc)
        for g in by_date[d]:
            for s in g["sh"]:
                if s[0] is None or re.search("Heave|No Shot|Tip|Putback", s[2] or ""):
                    continue
                c = acc.setdefault(s[2], {"m": 0, "a": 0})
                c["m"] += s[4]
                c["a"] += s[5]
    return {"schema": SCHEMA_TABLE, "last_game_date": max(by_date) if by_date else None,
            "dates": dates, "final": _rate(acc), "final_counts": acc}


def table_for_slate(table, slate):
    """Table at the first game date on or after the slate, else the final table."""
    later = sorted(d for d in table["dates"] if d >= slate)
    return table["dates"][later[0]] if later else table["final"]


# ---------------------------------------------------------------- stage 4

def wt(counts, u):
    """Sum of type counts weighted by the league unassisted share (keys in sorted order, as jq)."""
    total = 0
    for t in sorted(counts or {}):
        rate = u.get(t)
        total += counts[t] * (FALLBACK_U if rate is None else rate)
    return total


def _sm(rows, f):
    return sum((f(r) or 0) for r in rows)


def feats(h, u):
    """Features from a player's earlier games h (sorted by tip time) and the as-of table u."""
    w = h[-WINDOW:]
    n = len(w)
    M = _sm(w, lambda r: r["min"])
    FA = _sm(w, lambda r: r["fa"])
    UM = _sm(w, lambda r: r["um"])
    SX = _sm(w, lambda r: wt(r["mx"], u))
    KX = _sm(w, lambda r: wt(r["kx"], u))
    NM = _sm(w, lambda r: r["fm"] - r["tm"])
    TA = _sm(w, lambda r: r["ta"])
    A3 = _sm(w, lambda r: r["a3"])
    FAS = _sm(h, lambda r: r["fa"])
    v = h[-SHORT_WINDOW:]
    FA5 = _sm(v, lambda r: r["fa"])
    return {
        "np": len(h), "n20": n, "m20": _sm(w, lambda r: r["pts"]) / n,
        "sdp": sample_sd([r["pts"] for r in w]), "min20": M / n,
        "l3": mean([r["min"] for r in h[-3:]]),
        "str": mean([1 if r["st"] else 0 for r in h[-5:]]),
        "fga20": FA / n, "fta20": _sm(w, lambda r: r["fta"]) / n,
        "tp20": _sm(w, lambda r: r["tpm"]) / n,
        "a3sh": (A3 / FA) if FA > 0 else None,
        "scs": ((UM + SX) / FA) if FA > 0 else None,
        "um": (UM / NM) if NM > 0 else None,
        "scd": ((SX + KX) / FA) if FA > 0 else None,
        "scm": (SX / (FA - TA - NM)) if (FA - TA - NM) > 0 else None,
        "tipsh": (TA / FA) if FA > 0 else None,
        "sc36": (36 * (UM + SX) / M) if M > 0 else None,
        "sc3s": ((_sm(w, lambda r: r["um3"]) + _sm(w, lambda r: wt(r["mx3"], u))) / A3)
                if A3 >= MIN_THREES_FOR_SHARE else None,
        "scsS": ((_sm(h, lambda r: r["um"]) + _sm(h, lambda r: wt(r["mx"], u))) / FAS) if FAS > 0 else None,
        "fa20": FA, "fa5": FA5,
        "scs5": ((_sm(v, lambda r: r["um"]) + _sm(v, lambda r: wt(r["mx"], u))) / FA5)
                if FA5 >= MIN_SHORT_ATTEMPTS else None,
        "m5": mean([r["pts"] for r in v]), "min5": mean([r["min"] for r in v]),
        "last": h[-1]["d"]}


def eligible(f):
    return f["np"] >= MIN_PRIOR_GAMES and f["min20"] >= MIN_MEAN_MINUTES and f["fa20"] >= MIN_WINDOW_ATTEMPTS


def feature_replay(pg_rows, table):
    """Strictly-prior feature row for every qualifying player-game (stage 4)."""
    by_player = {}
    for r in pg_rows:
        by_player.setdefault(r["id"], []).append(r)
    out = []
    for pid in sorted(by_player):
        a = sorted(by_player[pid], key=lambda r: r["dt"])
        for i, c in enumerate(a):
            h = a[:i]
            if len(h) < MIN_PRIOR_GAMES:
                continue
            u = table["dates"].get(c["d"]) or {}
            f = feats(h, u)
            if not (f["min20"] >= MIN_MEAN_MINUTES and f["fa20"] >= MIN_WINDOW_ATTEMPTS):
                continue
            row = {"g": c["g"], "d": c["d"], "id": c["id"], "nm": c["n"], "t": c["t"], "opp": c["opp"],
                   "pos": c["pos"], "st": c["st"], "min": c["min"], "pts": c["pts"], "tpm": c["tpm"],
                   "fga": c["fga"]}
            row.update(f)
            row.update({"t_fa": c["fa"], "t_sc": c["um"] + wt(c["mx"], u), "t_um": c["um"],
                        "t_nm": c["fm"] - c["tm"]})
            out.append(row)
    return out


# ---------------------------------------------------------------- ladder

def zk(f, k):
    return (k - 0.5 - f["m20"]) / (1.6 * math.sqrt(f["m20"] + 1))


def region(f, k):
    z = zk(f, k)
    if z <= -0.7:
        return "floor"
    if 0.7 <= z <= 4:
        return "ceil"
    return None


def xvec(f, k):
    s = 1.6 * math.sqrt(f["m20"] + 1)
    z = zk(f, k)
    return [1, z, z * z, math.log(f["m20"] + 1) - 2.6, clip((f["l3"] - f["min20"]) / 5, -2, 2),
            (f["min20"] - 28) / 8, f["sdp"] / s - 1, f["str"]]


def f2(f):
    return clip((f["scs"] - 0.275) / 0.13, -3, 3)


def tier(f):
    return "low" if f["scs"] < TIER_CUTS[0] else "high" if f["scs"] >= TIER_CUTS[1] else "mid"


def rung_probs(f, k, weights):
    """(region, P_base(points >= k), P_twin(points >= k)); probabilities None outside a region."""
    rg = region(f, k)
    if rg is None:
        return None, None, None
    w = weights["final"][rg]
    x = xvec(f, k)
    return rg, sig(dot(w["w0"], x)), sig(dot(w["w2"], x + [f2(f)]))


def miss_tag(f, c):
    """Post-mortem label for a missed floor. c = {"min", "fa", "t_sc"} from the game that missed."""
    if c["min"] < 0.75 * f["min20"]:
        return "minutes"
    if (c["fa"] / c["min"]) < 0.75 * (f["fga20"] / f["min20"]):
        return "volume"
    if c["fa"] >= 8 and (c["t_sc"] / c["fa"]) <= f["scs"] - 0.10:
        return "role"
    return "efficiency"


# ---------------------------------------------------------------- names

def dia0(s):
    s = s.lower()
    for pat, rep in _DIA:
        s = re.sub(pat, rep, s)
    return s


def toks(name):
    s = re.sub("[^a-z ]", "", dia0(name))
    s = re.sub(" (jr|sr|ii|iii|iv)$", "", s)
    return [t for t in s.split(" ") if t]


def pka(name):
    t = toks(name)
    return (t[0][0:1] + t[-1]).upper()


def pkb(name):
    t = toks(name)
    return (t[0][0:1] + "".join(t[1:])).upper()


def dnorm(name):
    s = re.sub("[^a-z ]", "", dia0(name).replace("-", " "))
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(t for t in s.split(" ") if t)


def kt(team):
    return KALSHI_TEAM.get(team, team)


def date_code(slate):
    return slate[2:4] + MONTHS[int(slate[5:7]) - 1] + slate[8:10]


# ---------------------------------------------------------------- stage 6

def shadow_row(entry, h, u, weights, table_through, slate, generated_at_utc):
    """One feed row. entry = normalised slate input (see tests/fixture_slate.json)."""
    teams = entry["event_teams"]
    me = next((t for t in teams if t["a"] == entry["team"]), None)
    op = next((t for t in teams if t["a"] != entry["team"]), None)
    away = kt(next(t["a"] for t in teams if t["ha"] == "away"))
    home = kt(next(t["a"] for t in teams if t["ha"] == "home"))
    hn = len(h)
    f0 = feats(h, u) if hn > 0 else None
    miss = entry.get("team_missing_dates") or []
    if hn == 0:
        status = "NO_HISTORY"
    elif hn < MIN_PRIOR_GAMES:
        status = "HISTORY_LT_8"
    elif f0["min20"] < MIN_MEAN_MINUTES:
        status = "LOW_MINUTES"
    elif f0["fa20"] < MIN_WINDOW_ATTEMPTS:
        status = "LOW_ATTEMPTS"
    elif len(miss) > 0:
        status = "STALE_HISTORY"
    else:
        status = "OK"
    f = f0 if status in ("OK", "STALE_HISTORY") else None
    lok = f is not None and f["um"] is not None and f["scm"] is not None
    pmf = entry.get("points_pmf")
    pmn = entry.get("projected_minutes_adjusted")
    if pmn is None:
        pmn = entry.get("projected_minutes")
    rungs = []
    if lok:
        for k in RUNGS:
            rg, p0, p2 = rung_probs(f, k, weights)
            rungs.append({"k": k, "region": rg, "p_base_yes": r4(p0),
                          "p_base_no": None if p0 is None else r4(1 - p0),
                          "p_twin_yes": r4(p2),
                          "twin_delta_pp": None if p0 is None else r2((p2 - p0) * 100),
                          "prod_p_yes": None if pmf is None else r4(1 - sum(pmf[0:k]))})
    dr = None if (f is None or f["scs5"] is None) else f["scs5"] - f["scs"]
    flags = []
    if len(miss) > 0:
        flags.append("SC_HISTORY_STALE")
    if f is not None and pmn is not None and (pmn - f["min20"]) <= -5:
        flags.append("SC_MINUTES_BELOW_WINDOW")
    if dr is not None and dr >= DRIFT_CUT:
        flags.append("SC_ROLE_DRIFT_UP")
    elif dr is not None and dr <= -DRIFT_CUT:
        flags.append("SC_ROLE_DRIFT_DOWN")
    floors = [r["k"] for r in rungs if r["region"] == "floor" and r["p_base_yes"] >= 0.90]
    ceils = [r["k"] for r in rungs if r["region"] == "ceil" and r["p_base_no"] >= 0.90]
    features = None
    if f is not None:
        features = {"scs20": r4(f["scs"]), "um20": r4(f["um"]), "scm20": r4(f["scm"]), "scd20": r4(f["scd"]),
                    "sc36": r2(f["sc36"]), "sc3s20": r4(f["sc3s"]), "tipsh20": r4(f["tipsh"]),
                    "a3sh20": r4(f["a3sh"]), "scs_season": r4(f["scsS"]), "scs5": r4(f["scs5"]),
                    "scs_drift5": r4(dr), "fa20": f["fa20"], "fa5": f["fa5"], "n20": f["n20"],
                    "min20": r2(f["min20"]), "min_l3": r2(f["l3"]), "start5": r2(f["str"]),
                    "pts_mean20": r2(f["m20"]), "pts_sd20": r2(f["sdp"]), "fga20": r2(f["fga20"]),
                    "fta20": r2(f["fta20"]), "tier": tier(f)}
    name = entry["display"]
    return {
        "schema_version": SCHEMA_ROW, "feature_set": "nba08_self_created_attempt_share", "mode": "shadow",
        "generated_at_utc": generated_at_utc, "sport": "NBA", "slate_date": slate,
        "espn_event_id": entry["event_id"], "tip_utc": entry["game_tip_utc"],
        "kalshi_game_code": date_code(slate) + away + home, "team": entry["team"],
        "team_kalshi": kt(entry["team"]), "opponent": op["a"] if op else None,
        "home_away": me["ha"] if me else None, "athlete_id": entry["athlete_id"], "player_name": name,
        "player_norm": dnorm(name), "pred_key": entry["pred_key"],
        "kalshi_player_tokens": sorted({kt(entry["team"]) + pka(name), kt(entry["team"]) + pkb(name)}),
        "position": h[-1]["pos"] if hn > 0 else None, "injury_status": entry.get("injury_status"),
        "prod_projected_minutes": pmn, "prod_points_mean": entry.get("points_mean"), "status": status,
        "ladder_fit_through": weights["fit_through"], "league_table_through": table_through,
        "history": {"n_games": hn, "last_game_date": h[-1]["d"] if hn > 0 else None,
                    "days_since_last_game": None if hn == 0 else day_number(slate) - day_number(h[-1]["d"]),
                    "team_games_not_on_disk": len(miss), "team_missing_dates": miss},
        "features": features,
        "ladder_inputs": ({"m20": f["m20"], "sdp": f["sdp"], "min20": f["min20"], "l3": f["l3"],
                           "str": f["str"], "scs": f["scs"]} if lok else None),
        "points_rungs": rungs,
        "base_floor_k90": max(floors) if floors else None,
        "base_ceiling_k90": min(ceils) if ceils else None,
        "flags": flags, "applies_to": list(APPLIES_TO), "promoted": False, "action": "NONE",
        "leg_adjust_pp": 0, "max_stake_change_usd": 0, "notes": NOTES}


# ---------------------------------------------------------------- stage 8

def leg_view(row, leg, weights):
    """Per-leg shadow record for the parlay builder, the Dabble builder and the pre-bet audit.

    leg = {"venue": "kalshi"|"dabble", "market": "points"|"threes", "side": yes/no/over/under,
           "k": integer rung or "line": half-point line, "ticker", "bid", "ask", "model_p"}.
    Never changes a probability, a gate or a stake.
    """
    side = SIDE_ALIASES.get(leg["side"], leg["side"])
    k = leg.get("k")
    if k is None:
        k = math.floor(leg["line"] + 0.5)
    f = row.get("ladder_inputs")
    rg = p0 = p2 = None
    if leg["market"] == "points" and f is not None:
        rg, p0, p2 = rung_probs(f, k, weights)
    p0s = None if p0 is None else (p0 if side == "yes" else 1 - p0)
    p2s = None if p2 is None else (p2 if side == "yes" else 1 - p2)
    prot = "PROT" in (leg.get("ticker") or "")
    pok = leg["venue"] != "kalshi" or side != "yes" or prot
    ft = row.get("features") or {}
    notes = []
    if not pok:
        notes.append("PROT_REQUIRED")
    if row.get("features") is None:
        notes.append("NO_FEATURE")
    if row.get("injury_status") == "Out":
        notes.append("PLAYER_LISTED_OUT")
    if "SC_HISTORY_STALE" in (row.get("flags") or []):
        notes.append("FEATURE_STALE")
    if leg["market"] == "points" and side == "no" and k >= 35 and ft.get("tier") == "high":
        notes.append("PTS_NO_35PLUS_HIGH_CREATION_WATCH")
    if leg["market"] == "points" and side == "yes" and k >= 30 and ft.get("tier") == "low":
        notes.append("LOW_CREATION_30PLUS_YES")
    return {
        "schema_version": SCHEMA_LEG, "slate_date": row["slate_date"], "espn_event_id": row["espn_event_id"],
        "athlete_id": row["athlete_id"], "player_name": row["player_name"], "venue": leg["venue"],
        "ticker": leg.get("ticker"), "market": leg["market"], "side": side, "rung": k,
        "line": leg.get("line"), "prot": prot, "prot_rule_ok": pok, "bid": leg.get("bid"),
        "ask": leg.get("ask"), "model_p": leg.get("model_p"), "status": row["status"],
        "tier": ft.get("tier"), "scs20": ft.get("scs20"), "um20": ft.get("um20"), "scm20": ft.get("scm20"),
        "sc36": ft.get("sc36"), "sc3s20": ft.get("sc3s20"), "scs_drift5": ft.get("scs_drift5"),
        "fa20": ft.get("fa20"), "n20": ft.get("n20"), "region": rg,
        "validated_rung": rg is not None and k % 5 == 0,
        "p_base_side": r4(p0s), "p_twin_side": r4(p2s),
        "twin_delta_pp": None if p0s is None else r2((p2s - p0s) * 100),
        "audit_notes": notes, "p_adjust": 0, "gate_effect": "none", "stake_change_usd": 0,
        "result": None, "actual": None, "minutes": None, "t_scs": None, "miss_tag": None}


# ---------------------------------------------------------------- I/O (not covered by golden tests)

def load_games(summary_dir):
    games = []
    for path in sorted(glob.glob(summary_dir.rstrip("/") + "/*.json")):
        if path.endswith(".receipt.json"):
            continue
        with open(path) as fh:
            games.append(stage1(json.load(fh)))
    return games


def load_slate_entries(pred_path, scoreboard_paths, history_game_ids, slate, now_epoch):
    """Normalised slate entries from the production forecast file and ESPN scoreboards."""
    with open(pred_path) as fh:
        pred = json.load(fh)
    events = {}
    for path in scoreboard_paths:
        with open(path) as fh:
            for e in json.load(fh).get("events") or []:
                events.setdefault(e["id"], {
                    "id": e["id"], "sd": pacific_date(e["date"]),
                    "teams": [{"a": c["team"]["abbreviation"], "ha": c["homeAway"]}
                              for c in e["competitions"][0]["competitors"]]})
    missing = {}
    for e in events.values():
        if e["sd"] < slate and e["id"] not in history_game_ids:
            for t in e["teams"]:
                missing.setdefault(t["a"], []).append(e["sd"])
    out = []
    for key, v in pred["players"].items():
        e = events.get(v.get("event_id"))
        if e is None or e["sd"] != slate or epoch(v["game_tip_utc"]) <= now_epoch:
            continue
        pts = (v.get("markets") or {}).get("player_points") or {}
        out.append({"pred_key": key, "display": v["display"], "team": v["team"], "event_id": v["event_id"],
                    "athlete_id": v["athlete_id"], "injury_status": v.get("injury_status"),
                    "game_tip_utc": v["game_tip_utc"], "projected_minutes": v.get("projected_minutes"),
                    "projected_minutes_adjusted": v.get("projected_minutes_adjusted"),
                    "points_mean": pts.get("mean"), "points_pmf": pts.get("pmf"),
                    "event_teams": e["teams"], "team_missing_dates": missing.get(v["team"], [])})
    return out


def build_feed(summary_dir, pred_path, scoreboard_paths, weights_path, slate, now_epoch=None):
    now_epoch = time.time() if now_epoch is None else now_epoch
    games = load_games(summary_dir)
    table = league_table(games)
    pg = [r for g in games for r in stage2(g)]
    with open(weights_path) as fh:
        weights = json.load(fh)
    u = table_for_slate(table, slate)
    hist = {}
    for r in pg:
        if r["d"] < slate:
            hist.setdefault(r["id"], []).append(r)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_epoch))
    rows = []
    for entry in load_slate_entries(pred_path, scoreboard_paths, {g["g"] for g in games}, slate, now_epoch):
        h = sorted(hist.get(entry["athlete_id"], []), key=lambda r: r["dt"])
        rows.append(shadow_row(entry, h, u, weights, table["last_game_date"], slate, stamp))
    return rows


def main():
    ap = argparse.ArgumentParser(description="CLA-235 self-created share shadow feed (research only)")
    ap.add_argument("--slate", required=True, help="slate date YYYY-MM-DD (Pacific)")
    ap.add_argument("--summary-dir", default="data/raw/nba_v2/summary")
    ap.add_argument("--predictions", help="default data/predictions/nba_<slate>.json")
    ap.add_argument("--scoreboard-glob", default="data/raw/nba_v2/scoreboard/*.json")
    ap.add_argument("--weights", default="research/claude_architect/reports/CLA-235_scripts/ladder_weights.json")
    ap.add_argument("--out", help="output JSONL path; rows are printed as a count only when omitted")
    args = ap.parse_args()
    pred = args.predictions or "data/predictions/nba_%s.json" % args.slate
    lo = time.strftime("%Y-%m-%d", time.gmtime((day_number(args.slate) - 7) * 86400))
    boards = [p for p in sorted(glob.glob(args.scoreboard_glob)) if lo <= p.split("/")[-1][:10] <= args.slate]
    rows = build_feed(args.summary_dir, pred, boards, args.weights, args.slate)
    if args.out:
        with open(args.out, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps({"slate": args.slate, "rows": len(rows)}))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CLA-229 prototype: contested vs uncontested rebound share (catalog item NBA-02).

STATUS: this file is a line-for-line port of three jq programs that DID run in the
CLA-229 worker session (stage_a_context.jq, stage_b_asof.jq, stage_c_shadow.jq).
The Python itself was NOT executed there (python3 was refused by the runner).
Before trusting it, run:

    python3 research/claude_architect/reports/CLA-229_scripts/reb_contest_share.py --selftest
    python3 -m unittest research/claude_architect/reports/CLA-229_scripts/test_reb_contest_share.py

Both compare this code with the jq outputs saved under tests/ (goldens).

Research / shadow only. Standard library only. Reads JSON files, writes JSONL.
Opens no database, places no bet, sends no RFQ, edits no production file.
Every emitted row is inert: promoted=False, action="NONE", 0.0 pp, $0.00.

Two tiers:
  pbp_twin        each rebound is classed by the miss it came from (ESPN play-by-play).
                  This is what is on disk and what every number in the report uses.
  tracking_exact  NBA Stats contested / uncontested rebound counts. Not on disk.
                  Loader, header check and snapshot differencing are provided and
                  covered by fixture tests only. Header names are UNVERIFIED.
"""
import argparse
import datetime as _dt
import glob
import json
import math
import os
import re
import sys

SCHEMA_VERSION = "cla229.nba02.v1"
PROMOTED = False  # do not change without the promotion tests in the report (section 9)

# Frozen thresholds (CLA-139 section 8.2; four decimals, see the rounded-cut trap).
CUT_CTW_HI = 0.156
CUT_CTW_LO = -0.231
CUT_OPP_CRASH = 0.2936
CUT_OPP_SOFT = 0.256
SHRINK_ALL = 40.0
SHRINK_DREB = 30.0
MIN_OPP_GAMES = 5
MIN_GAMES = 8
MIN_REBOUNDS = 20
STALE_DAYS = 3
LAST_N = 10

KALSHI_TEAM = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
RIM_RE = re.compile(r"Layup|Dunk|Tip|Hook|Finger Roll|Putback|Alley")
FOOT_RE = re.compile(r"([0-9]+)-foot")

FLAGS = ("CTW_HI", "CTW_LO", "GUARD_CTW_HI", "OPP_CRASH", "OPP_SOFT", "STALE_PLAYER_WINDOW",
         "STALE_OPP_WINDOW", "TEAM_CHANGED", "POS_DEFAULTED", "LISTED_OUT")
STATUSES = ("OK", "OK_STALE", "THIN_SAMPLE", "NO_HISTORY")
TIERS = ("pbp_twin", "tracking_exact", "none")
APPLIES_TO = ["KXNBAREB", "KXNBAREBPROT", "KXNBAPRA", "dabble:player_rebounds",
              "dabble:player_rebounds_alternate", "dabble:player_points_rebounds_assists",
              "dabble:player_points_rebounds", "dabble:player_rebounds_assists"]
NOTES = ("shadow only; play-by-play twin of contested share (rebound classed by the miss), "
         "not NBA tracking; no leg, rung, price or stake may change on this row")
ROW_KEYS = ["schema_version", "generated_at_utc", "sport", "slate_date", "espn_event_id", "tip_utc",
            "team", "opponent", "home_away", "kalshi_teams", "player_id", "player_name", "player_key",
            "kalshi_player_prefix", "position", "tier", "status", "asof_last_player_slate",
            "asof_last_opp_slate", "days_since_player_game", "days_since_opp_game", "games_prior",
            "features", "context", "flags", "applies_to", "promoted", "action", "leg_adjust_pp",
            "max_stake_change_usd", "notes"]
FEATURE_KEYS = ["n_reb_prior", "oreb_prior", "dreb_prior", "dreb_contested_like_prior",
                "contested_like_prior", "ctw_share_raw", "unc_share_raw", "ctw_share_l10",
                "pos_mean_asof", "ctw_z10", "orsh_z10", "cdsh_z10", "reb_per36_prior",
                "min_mean_prior", "opp_orb_asof", "opp_games_prior", "team_drb_asof", "lg_orb_asof",
                "reb_contest_pct_exact", "dreb_contest_pct_exact", "oreb_contest_pct_exact"]

# NBA Stats leaguedashptstats, PtMeasureType=Rebounding, PerMode=Totals.
# UNVERIFIED: taken from memory of the nba_api endpoint documentation; no pull has succeeded
# from this repo. validate_tracking_headers() fails closed if any of these is absent.
EXACT_REQUIRED = ("PLAYER_ID", "OREB", "OREB_CONTEST", "OREB_UNCONTEST",
                  "DREB", "DREB_CONTEST", "DREB_UNCONTEST")


# ---------------------------------------------------------------- helpers

def r4(x):
    """Round to 4 decimals, half away from zero (matches jq round)."""
    if x is None:
        return None
    v = math.copysign(math.floor(abs(x) * 10000 + 0.5), x) / 10000
    return 0.0 if v == 0 else v


def _num(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        try:
            return float(s)
        except (TypeError, ValueError):
            return 0


def slate_of(tip_utc):
    """US slate date = date of (tip minus 10 hours). '2026-12-11T03:30Z' -> '2026-12-10'."""
    t = _dt.datetime.strptime(tip_utc[:16], "%Y-%m-%dT%H:%M")
    return (t - _dt.timedelta(hours=10)).strftime("%Y-%m-%d")


def days_between(a, b):
    if a is None or b is None:
        return None
    return (_dt.date.fromisoformat(a) - _dt.date.fromisoformat(b)).days


def kalshi_team(code):
    return KALSHI_TEAM.get(code, code)


def _clean(name):
    return "".join(ch for ch in (name or "") if ch not in "'’.").lower()


def _drop_suffix(tokens):
    return [t for t in tokens if t and t not in SUFFIXES]


def player_key(name):
    """Dabble-compatible key: build_dabble16_v2.norm() without the NFKD step.
    The jq feed cannot strip accents; this port does not either, so the two agree.
    Consumers that hold accented names must pass them through norm() and compare
    after stripping accents on both sides."""
    return " ".join(_drop_suffix(_clean(name).replace("-", " ").split(" ")))


def kalshi_player_prefix(name, team):
    """Kalshi ticker player segment without the jersey number: team + first initial + surname.
    'Karl-Anthony Towns', 'NY' -> 'NYKKTOWNS'. Matched 243 of 243 real tickers in the panel."""
    k = _drop_suffix(_clean(name).split(" "))
    if not k:
        return kalshi_team(team)
    body = (k[0][:1] + "".join(k[1:])).upper()
    return kalshi_team(team) + re.sub(r"[^A-Z]", "", body)


# ---------------------------------------------------------------- stage A

def classify_game(summary):
    """One ESPN summary -> one row per player with minutes > 0 (stage_a_context.jq)."""
    comp = summary["header"]["competitions"][0]
    if not ((comp.get("status") or {}).get("type") or {}).get("completed", False):
        return []
    g = summary["header"]["id"]
    dt = comp["date"]
    slate = slate_of(dt)
    ha = {c["team"]["abbreviation"]: c.get("homeAway") for c in comp["competitors"]}
    miss = None
    out = {}
    for e in summary.get("plays") or []:
        tt = (e.get("type") or {}).get("text") or ""
        text = e.get("text") or ""
        parts = e.get("participants") or []
        if e.get("shootingPlay") is True and e.get("scoringPlay") is not True:
            m = FOOT_RE.search(text)
            miss = {"ft": "Free Throw" in tt, "p3": e.get("pointsAttempted") == 3,
                    "blk": "blocks" in text, "d": int(m.group(1)) if m else None,
                    "rim": bool(RIM_RE.search(tt)),
                    "sh": ((parts[0].get("athlete") or {}).get("id") if parts else None)}
        elif "Rebound" in tt and len(parts) > 0:
            pid = parts[0]["athlete"]["id"]
            side = "d" if "Defensive" in tt else "o"
            if miss is None:
                ctx = "u"
            elif miss["ft"]:
                ctx = "f"
            elif miss["blk"]:
                ctx = "b"
            elif miss["p3"]:
                ctx = "3"
            elif miss["d"] is not None and miss["d"] >= 10:
                ctx = "j"
            elif miss["d"] is not None:
                ctx = "p"
            elif miss["rim"]:
                ctx = "p"
            else:
                ctx = "j"
            c = out.setdefault(pid, {})
            c[side + ctx] = c.get(side + ctx, 0) + 1
            if side == "o" and miss is not None and miss["sh"] == pid:
                c["os"] = c.get("os", 0) + 1
            miss = None
    rows = []
    box = (summary.get("boxscore") or {}).get("players") or []
    teams = [tb["team"]["abbreviation"] for tb in box]
    for tb in box:
        t = tb["team"]["abbreviation"]
        others = [x for x in teams if x != t]
        opp = others[0] if others else None
        st = tb["statistics"][0]
        keys = st["keys"]
        im, ir = keys.index("minutes"), keys.index("rebounds")
        io, idd = keys.index("offensiveRebounds"), keys.index("defensiveRebounds")
        for a in st["athletes"]:
            stats = a.get("stats") or []
            if len(stats) == 0:
                continue
            mins = _num(stats[im])
            if not mins > 0:
                continue
            ath = a["athlete"]
            rows.append({"g": g, "dt": dt, "slate": slate, "id": ath["id"], "nm": ath["displayName"],
                         "t": t, "opp": opp, "ha": ha.get(t),
                         "pos": ((ath.get("position") or {}).get("abbreviation") or "F"),
                         "st": 1 if a.get("starter") else 0, "min": mins,
                         "reb": _num(stats[ir]), "oreb": _num(stats[io]), "dreb": _num(stats[idd]),
                         "c": out.get(ath["id"], {})})
    return rows


# ---------------------------------------------------------------- stage B

def _tot(c, pfx):
    return sum(v for k, v in c.items() if k.startswith(pfx) and k != "os")


def _prep(r):
    if r.get("tg") == 1:
        return dict(r)
    c = r.get("c") or {}
    x = dict(r)
    x["O"], x["D"] = _tot(c, "o"), _tot(c, "d")
    x["cd"] = c.get("dp", 0) + c.get("db", 0)
    x["df"], x["d3"], x["os"] = c.get("df", 0), c.get("d3", 0), c.get("os", 0)
    x["n"] = x["O"] + x["D"]
    x["cl"] = x["O"] + x["cd"]
    return x


def asof_rows(rows):
    """Stage-A rows plus optional target rows (tg == 1) -> one as-of feature row per input row.
    A row sees only games on EARLIER slates. Targets never update the state (stage_b_asof.jq)."""
    prep = [_prep(r) for r in rows if "legs" not in r]
    prep.sort(key=lambda r: r["slate"])  # stable, like jq group_by
    P, M, T = {}, {}, {}
    L = {"O": 0, "xD": 0}
    out = []
    i = 0
    while i < len(prep):
        j = i
        while j < len(prep) and prep[j]["slate"] == prep[i]["slate"]:
            j += 1
        grp = prep[i:j]
        for r in grp:
            p = P.get(r["id"]) or {}
            m = M.get(r["pos"]) or {}
            o = T.get(r["opp"]) or {}
            me = T.get(r["t"]) or {}
            is_tg = r.get("tg") == 1
            h = p.get("h") or []
            gms = p.get("gms", 0)
            row = {"g": r.get("g"), "slate": r["slate"], "id": r["id"], "nm": r.get("nm"), "t": r["t"],
                   "opp": r["opp"], "ha": r.get("ha"), "pos": r["pos"], "tg": 1 if is_tg else 0,
                   "gms": gms, "n": p.get("n", 0), "O": p.get("O", 0), "D": p.get("D", 0),
                   "cd": p.get("cd", 0), "cl": p.get("cl", 0), "df": p.get("df", 0),
                   "d3": p.get("d3", 0), "os": p.get("os", 0),
                   "n10": sum(x[0] for x in h), "cl10": sum(x[1] for x in h),
                   "pmin": (p["min"] / gms) if gms > 0 else None,
                   "r36": (p["reb"] / p["min"] * 36) if p.get("min", 0) > 0 else None,
                   "last": p.get("last"), "last_t": p.get("t"),
                   "m_csh": (m["cl"] / m["n"]) if m.get("n", 0) > 0 else None,
                   "m_orsh": (m["O"] / m["n"]) if m.get("n", 0) > 0 else None,
                   "m_cdsh": (m["cd"] / m["D"]) if m.get("D", 0) > 0 else None,
                   "opp_gms": o.get("gms", 0),
                   "opp_orb": (o["O"] / (o["O"] + o["xD"])) if o.get("gms", 0) >= MIN_OPP_GAMES else None,
                   "opp_last": o.get("last"),
                   "team_gms": me.get("gms", 0),
                   "team_drb": (me["D"] / (me["D"] + me["xO"])) if me.get("gms", 0) >= MIN_OPP_GAMES else None,
                   "lg_orb": (L["O"] / (L["O"] + L["xD"])) if (L["O"] + L["xD"]) > 0 else None,
                   "act": None if is_tg else {"min": r["min"], "reb": r["reb"], "oreb": r["oreb"],
                                              "dreb": r["dreb"], "st": r["st"]},
                   "tgx": ({"dt": r.get("dt"), "inj": r.get("inj"), "pm": r.get("pm"),
                            "pos_known": r.get("pos_known"),
                            "forecast_generated": r.get("forecast_generated")} if is_tg else None)}
            if row["m_csh"] is None or row["m_cdsh"] is None:
                row.update({"csh": None, "cz": None, "oz": None, "dz": None})
            else:
                n, D = row["n"], row["D"]
                row["csh"] = (row["cl"] / n) if n > 0 else None
                row["cz"] = (((row["cl"] + SHRINK_ALL * row["m_csh"]) / (n + SHRINK_ALL)) - row["m_csh"]) * 10
                row["oz"] = (((row["O"] + SHRINK_ALL * row["m_orsh"]) / (n + SHRINK_ALL)) - row["m_orsh"]) * 10
                row["dz"] = (((row["cd"] + SHRINK_DREB * row["m_cdsh"]) / (D + SHRINK_DREB)) - row["m_cdsh"]) * 10
            out.append(row)
        hist = [r for r in grp if r.get("tg") != 1]
        for r in hist:
            q = P.get(r["id"]) or {}
            P[r["id"]] = {"gms": q.get("gms", 0) + 1, "n": q.get("n", 0) + r["n"], "O": q.get("O", 0) + r["O"],
                          "D": q.get("D", 0) + r["D"], "cd": q.get("cd", 0) + r["cd"],
                          "cl": q.get("cl", 0) + r["cl"], "df": q.get("df", 0) + r["df"],
                          "d3": q.get("d3", 0) + r["d3"], "os": q.get("os", 0) + r["os"],
                          "min": q.get("min", 0) + r["min"], "reb": q.get("reb", 0) + r["reb"],
                          "last": r["slate"], "t": r["t"],
                          "h": ((q.get("h") or []) + [[r["n"], r["cl"]]])[-LAST_N:]}
            mm = M.get(r["pos"]) or {}
            M[r["pos"]] = {"n": mm.get("n", 0) + r["n"], "cl": mm.get("cl", 0) + r["cl"],
                           "O": mm.get("O", 0) + r["O"], "cd": mm.get("cd", 0) + r["cd"],
                           "D": mm.get("D", 0) + r["D"]}
        tg = {}
        for r in hist:
            k = r["g"] + "|" + r["t"]
            x = tg.setdefault(k, {"g": r["g"], "t": r["t"], "opp": r["opp"], "sl": r["slate"], "O": 0, "D": 0})
            x["O"] += r["O"]
            x["D"] += r["D"]
        for k in sorted(tg):
            x = tg[k]
            y = tg.get(x["g"] + "|" + str(x["opp"]))
            if y is None:
                continue
            tt = T.get(x["t"]) or {}
            T[x["t"]] = {"gms": tt.get("gms", 0) + 1, "O": tt.get("O", 0) + x["O"], "D": tt.get("D", 0) + x["D"],
                         "xO": tt.get("xO", 0) + y["O"], "xD": tt.get("xD", 0) + y["D"], "last": x["sl"]}
            L["O"] += x["O"]
            L["xD"] += y["D"]
        i = j
    return out


# ---------------------------------------------------------------- stage C

def shadow_rows(asof, now_utc=None):
    """As-of rows -> shadow rows for slate targets only (stage_c_shadow.jq)."""
    now_utc = now_utc or _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for r in asof:
        tgx = r.get("tgx") or {}
        if r.get("tg") != 1 or tgx.get("forecast_generated") is None:
            continue
        dp = days_between(r["slate"], r.get("last"))
        do = days_between(r["slate"], r.get("opp_last"))
        dpx = 99 if dp is None else dp
        dox = 99 if do is None else do
        if r["gms"] == 0:
            status = "NO_HISTORY"
        elif r["gms"] < MIN_GAMES or r["n"] < MIN_REBOUNDS:
            status = "THIN_SAMPLE"
        elif dpx > STALE_DAYS or dox > STALE_DAYS:
            status = "OK_STALE"
        else:
            status = "OK"
        elig = status in ("OK", "OK_STALE")
        cz, orb = r.get("cz"), r.get("opp_orb")
        flags = []
        if elig and cz is not None and cz >= CUT_CTW_HI:
            flags.append("CTW_HI")
        if elig and cz is not None and cz < CUT_CTW_LO:
            flags.append("CTW_LO")
        if elig and cz is not None and cz >= CUT_CTW_HI and r["pos"] == "G":
            flags.append("GUARD_CTW_HI")
        if orb is not None and orb >= CUT_OPP_CRASH:
            flags.append("OPP_CRASH")
        if orb is not None and orb < CUT_OPP_SOFT:
            flags.append("OPP_SOFT")
        if dpx > STALE_DAYS and r["gms"] > 0:
            flags.append("STALE_PLAYER_WINDOW")
        if dox > STALE_DAYS:
            flags.append("STALE_OPP_WINDOW")
        if r.get("last_t") is not None and r["last_t"] != r["t"]:
            flags.append("TEAM_CHANGED")
        if not tgx.get("pos_known"):
            flags.append("POS_DEFAULTED")
        if tgx.get("inj") == "Out":
            flags.append("LISTED_OUT")
        kt_me, kt_opp = kalshi_team(r["t"]), kalshi_team(r["opp"])
        csh = r.get("csh")
        row = {"schema_version": SCHEMA_VERSION, "generated_at_utc": now_utc, "sport": "NBA",
               "slate_date": r["slate"], "espn_event_id": r["g"], "tip_utc": tgx.get("dt"),
               "team": r["t"], "opponent": r["opp"], "home_away": r.get("ha"),
               "kalshi_teams": (kt_opp + kt_me) if r.get("ha") == "home" else (kt_me + kt_opp),
               "player_id": r["id"], "player_name": r["nm"], "player_key": player_key(r["nm"]),
               "kalshi_player_prefix": kalshi_player_prefix(r["nm"], r["t"]), "position": r["pos"],
               "tier": "pbp_twin" if r["gms"] > 0 else "none", "status": status,
               "asof_last_player_slate": r.get("last"), "asof_last_opp_slate": r.get("opp_last"),
               "days_since_player_game": dp, "days_since_opp_game": do, "games_prior": r["gms"],
               "features": {"n_reb_prior": r["n"], "oreb_prior": r["O"], "dreb_prior": r["D"],
                            "dreb_contested_like_prior": r["cd"], "contested_like_prior": r["cl"],
                            "ctw_share_raw": r4(csh),
                            "unc_share_raw": None if csh is None else r4(1 - csh),
                            "ctw_share_l10": r4(r["cl10"] / r["n10"]) if r["n10"] > 0 else None,
                            "pos_mean_asof": r4(r.get("m_csh")), "ctw_z10": r4(cz),
                            "orsh_z10": r4(r.get("oz")), "cdsh_z10": r4(r.get("dz")),
                            "reb_per36_prior": r4(r.get("r36")), "min_mean_prior": r4(r.get("pmin")),
                            "opp_orb_asof": r4(orb), "opp_games_prior": r["opp_gms"],
                            "team_drb_asof": r4(r.get("team_drb")), "lg_orb_asof": r4(r.get("lg_orb")),
                            "reb_contest_pct_exact": None, "dreb_contest_pct_exact": None,
                            "oreb_contest_pct_exact": None},
               "context": {"injury_status": tgx.get("inj"), "projected_minutes": r4(tgx.get("pm")),
                           "forecast_generated": tgx.get("forecast_generated")},
               "flags": flags, "applies_to": list(APPLIES_TO),
               "promoted": PROMOTED, "action": "NONE", "leg_adjust_pp": 0.0,
               "max_stake_change_usd": 0.0, "notes": NOTES}
        validate_row(row)
        out.append(row)
    return out


def validate_row(row):
    """Raise ValueError if a row could change a bet or is malformed. Call before writing."""
    if list(row.keys()) != ROW_KEYS:
        raise ValueError("unexpected key set or order")
    if list(row["features"].keys()) != FEATURE_KEYS:
        raise ValueError("unexpected feature keys")
    if row["schema_version"] != SCHEMA_VERSION:
        raise ValueError("schema_version")
    if row["sport"] != "NBA":
        raise ValueError("sport must be NBA")
    if row["promoted"] is not False or row["action"] != "NONE":
        raise ValueError("row is not inert")
    if row["leg_adjust_pp"] != 0.0 or row["max_stake_change_usd"] != 0.0:
        raise ValueError("non-zero adjustment or dollars")
    if row["status"] not in STATUSES or row["tier"] not in TIERS:
        raise ValueError("unknown status or tier")
    if any(f not in FLAGS for f in row["flags"]):
        raise ValueError("unknown flag")
    exact = [row["features"][k] for k in ("reb_contest_pct_exact", "dreb_contest_pct_exact",
                                          "oreb_contest_pct_exact")]
    if row["tier"] != "tracking_exact" and any(v is not None for v in exact):
        raise ValueError("exact fields set on a twin row")
    if row["status"] in ("THIN_SAMPLE", "NO_HISTORY") and any(
            f in row["flags"] for f in ("CTW_HI", "CTW_LO", "GUARD_CTW_HI")):
        raise ValueError("player flag on an ineligible row")
    return True


# ---------------------------------------------------------------- exact tier (fixture-tested only)

def validate_tracking_headers(headers):
    missing = [h for h in EXACT_REQUIRED if h not in headers]
    if missing:
        raise ValueError("tracking payload lacks required headers: " + ", ".join(missing))
    return True


def parse_ptstats(payload):
    """NBA Stats resultSets payload (PerMode=Totals) -> {player_id: counts}."""
    rs = payload["resultSets"][0]
    headers = rs["headers"]
    validate_tracking_headers(headers)
    ix = {h: headers.index(h) for h in EXACT_REQUIRED}
    out = {}
    for row in rs["rowSet"]:
        out[str(row[ix["PLAYER_ID"]])] = {h: (row[ix[h]] or 0) for h in EXACT_REQUIRED if h != "PLAYER_ID"}
    return out


def exact_shares(counts):
    """Contested shares from season-to-date totals pulled with DateTo = slate date minus one day."""
    o, d = counts["OREB"], counts["DREB"]
    oc, dc = counts["OREB_CONTEST"], counts["DREB_CONTEST"]
    if oc + counts["OREB_UNCONTEST"] != o or dc + counts["DREB_UNCONTEST"] != d:
        raise ValueError("contested + uncontested does not equal the rebound count")
    n = o + d
    return {"reb_contest_pct_exact": r4((oc + dc) / n) if n > 0 else None,
            "dreb_contest_pct_exact": r4(dc / d) if d > 0 else None,
            "oreb_contest_pct_exact": r4(oc / o) if o > 0 else None}


def attach_exact(row, counts, snapshot_date_to):
    """Return a copy of a shadow row upgraded to the exact tier.
    Refuses a snapshot that is not strictly before the slate (the single-snapshot leak)."""
    if not snapshot_date_to < row["slate_date"]:
        raise ValueError("snapshot DateTo must be before the slate date")
    new = json.loads(json.dumps(row))
    new["features"].update(exact_shares(counts))
    new["tier"] = "tracking_exact"
    validate_row(new)
    return new


# ---------------------------------------------------------------- targets and CLI

def build_targets(scoreboard, predictions, stage_a):
    """Scoreboard + production forecast file + stage-A rows -> target rows for one slate."""
    ev = {}
    for e in scoreboard.get("events", []):
        ev[e["id"]] = {"tip": e["date"], "teams": [{"ab": c["team"]["abbreviation"], "ha": c.get("homeAway")}
                                                    for c in e["competitions"][0]["competitors"]]}
    pos = {}
    for r in stage_a:
        pos[r["id"]] = r["pos"]
    out = []
    for p in predictions.get("players", {}).values():
        e = ev.get(p.get("event_id"))
        if e is None:
            continue
        abs_ = [t["ab"] for t in e["teams"]]
        others = [a for a in abs_ if a != p["team"]]
        mine = [t for t in e["teams"] if t["ab"] == p["team"]]
        out.append({"tg": 1, "g": p["event_id"], "dt": e["tip"], "slate": slate_of(e["tip"]),
                    "id": p["athlete_id"], "nm": p["display"], "t": p["team"],
                    "opp": others[0] if others else None, "ha": mine[0]["ha"] if mine else None,
                    "pos": pos.get(p["athlete_id"], "F"), "pos_known": p["athlete_id"] in pos,
                    "inj": p.get("injury_effective_status"), "pm": p.get("projected_minutes"),
                    "forecast_generated": predictions.get("generated")})
    return out


def _jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def selftest():
    here = os.path.dirname(os.path.abspath(__file__))
    t = os.path.join(here, "tests")
    with open(os.path.join(t, "fixture_summary.json"), encoding="utf-8") as fh:
        a = classify_game(json.load(fh))
    assert a == _jsonl(os.path.join(t, "out_stage_a.jsonl")), "stage A differs from the jq golden"
    b = asof_rows(_jsonl(os.path.join(t, "fixture_stage_a_rows.jsonl")) + _jsonl(os.path.join(t, "fixture_targets.jsonl")))
    gb = _jsonl(os.path.join(t, "out_stage_b.jsonl"))
    assert len(b) == len(gb) == 57
    for x, y in zip(b, gb):
        for k in y:
            if isinstance(y[k], float) or isinstance(x.get(k), float):
                assert x[k] is not None and abs(x[k] - y[k]) < 1e-9, (k, x[k], y[k])
            else:
                assert x[k] == y[k], (k, x[k], y[k])
    c = shadow_rows(b, now_utc="T")
    gc = _jsonl(os.path.join(t, "out_stage_c.jsonl"))
    assert len(c) == len(gc) == 6
    for x, y in zip(c, gc):
        y = dict(y, generated_at_utc="T")
        assert x == y, (x["player_id"], x, y)
    print("selftest ok: stages A, B, C equal the jq goldens (4, 57 and 6 rows)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-229 contested-share twin, shadow rows (research only)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--summaries", help="glob of ESPN NBA summary JSON files")
    ap.add_argument("--scoreboard", help="ESPN scoreboard JSON for the slate")
    ap.add_argument("--predictions", help="data/predictions/nba_<date>.json")
    ap.add_argument("--out", help="output JSONL path (must be under research/claude_architect/reports/)")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if not (a.summaries and a.scoreboard and a.predictions and a.out):
        ap.error("need --summaries, --scoreboard, --predictions and --out (or --selftest)")
    if "research/claude_architect/reports/" not in os.path.abspath(a.out).replace(os.sep, "/"):
        ap.error("--out must stay under research/claude_architect/reports/")
    stage_a = []
    for path in sorted(glob.glob(a.summaries)):
        try:
            with open(path, encoding="utf-8") as fh:
                stage_a.extend(classify_game(json.load(fh)))
        except (ValueError, KeyError) as exc:  # corrupt or partial file: skip, report
            print("skipped %s: %s" % (path, exc), file=sys.stderr)
    with open(a.scoreboard, encoding="utf-8") as fh:
        sb = json.load(fh)
    with open(a.predictions, encoding="utf-8") as fh:
        pr = json.load(fh)
    rows = shadow_rows(asof_rows(stage_a + build_targets(sb, pr, stage_a)))
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("wrote %d shadow rows to %s" % (len(rows), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

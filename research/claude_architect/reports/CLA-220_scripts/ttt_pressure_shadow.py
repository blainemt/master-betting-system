#!/usr/bin/env python3
"""CLA-220 prototype: NFL-04 time-to-throw vs opponent pressure (SHADOW ONLY).

Python port of the executed jq pipeline in this folder (stage_a_parse.jq,
stage_b_windows.jq, stage_c_shadow.jq).

    NOT EXECUTED in the CLA-220 runner: every python3 call was refused there.
    The jq pipeline is the tested reference. Before any use, run
        python3 -m unittest research/claude_architect/reports/CLA-220_scripts/test_ttt_pressure_shadow.py
    which compares this module with the jq goldens (fixtures and all 544 rows of
    shadow_offence_2026.jsonl). Treat any difference as a bug in this file.

What it does
    Reads the nflverse weekly player CSVs and the nflverse games CSV, builds
    strictly-prior windows for every offence on the slate, and writes one shadow
    row per offence (schema cla220.nfl04.v1). Standard library only. No database,
    no network, no trading call. PROMOTED is a constant False and every row
    carries promoted=false and decision_used=false.

True time to throw is not readable on disk in this runner (NGS gzip, PFF single
snapshot), so `hold_z` is the CLA-130 box-score twin (r 0.76 with PFF time to
throw across 37 quarterbacks). It is a twin, not the measured stat.

Usage
    python3 ttt_pressure_shadow.py build --season 2026 \
        --games data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv \
        --weekly data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv \
        --generated-at 2026-12-27T13:45:00Z --upcoming-only \
        --out research/claude_architect/shadow/cla220_nfl04_2026w16.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone

try:  # Python 3.9+
    from zoneinfo import ZoneInfo
    _ET = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover - only on interpreters without tzdata
    _ET = None

SCHEMA_VERSION = "cla220.nfl04.v1"
PROMOTED = False  # hard constant: this prototype may not move a probability

# --- constants frozen in CLA-130 (2020-2021 seasons only; nothing later enters) ---
PRIOR = 150.0                      # dropbacks of league-rate shrinkage
K_SACK, K_CARRY, K_AIR, K_QBHIT = 9.12, 14.4, 1173.0, 22.5   # 150 x league rate
Z = {                              # mean, SD
    "qsk": (0.05895, 0.01335), "qscr": (0.09325, 0.03903), "adot": (7.885, 0.6032),
    "dqh": (0.15009, 0.01943), "dsk": (0.06024, 0.01111),
    "oqh": (0.14815, 0.02416), "osk": (0.0589, 0.01243),
}
W_SCR, W_SK, W_ADOT = 0.5, 0.3, 0.2
HOLD_MU, HOLD_SD = 0.000078, 0.72381
WINDOW, MIN_Q_GAMES, MIN_TEAM_GAMES, MIN_ATT = 8, 6, 4, 15

# --- thresholds tested in CLA-130 and re-tested in CLA-220 ---
RISK_Z, CLEAN_Z, SLOW_Z, HEAT_Z = 1.0, -0.5, 1.0, 0.5

# --- shadow log-odds delta for defender under-0.5-sacks legs ---
# Offset-logit fit on 27,939 walk-forward legs, 2022-2026 (CLA-220 bt1): a + b * qsk_z.
SACK_UNDER_A, SACK_UNDER_B, SACK_UNDER_CLIP = 0.0534, -0.1459, 0.5

KALSHI_CODE = {"JAX": "JAC", "LA": "LAR"}   # nflverse -> Kalshi; 164 of 164 placed legs joined


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _num(v):
    """nflverse cell -> float; blank, NA and junk count as 0 (same as the jq n())."""
    if v is None or v == "" or v == "NA":
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _opt(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def r4(x):
    """Round to 4 places, halves away from zero (jq `round`, not Python banker's rounding)."""
    return math.copysign(math.floor(abs(x) * 10000.0 + 0.5), x) / 10000.0


def _tidy(x):
    """Whole floats print as ints so the JSON matches the jq output."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def kickoff_utc(day, kick):
    """nflverse gameday + gametime are US Eastern wall-clock; return an aware UTC datetime."""
    naive = datetime.strptime(day + " " + kick, "%Y-%m-%d %H:%M")
    if _ET is None:
        raise RuntimeError("zoneinfo/tzdata unavailable; cannot convert kickoff times")
    return naive.replace(tzinfo=_ET).astimezone(timezone.utc)


def _parse_utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- #
# stage A: parse
# --------------------------------------------------------------------------- #
def parse_weekly(paths):
    """Team-game sums and quarterback game rows from nflverse weekly player CSVs."""
    tg, q = {}, {}
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                pid, gid = r.get("player_id") or "", r.get("game_id") or ""
                if not pid.startswith("00-") or not gid:
                    continue
                season, week = int(_num(r.get("season"))), int(_num(r.get("week")))
                t = season * 100 + week
                row = tg.setdefault(gid + "|" + r["team"], {
                    "g": gid, "s": season, "t": t, "tm": r["team"], "opp": r["opponent_team"],
                    "att": 0.0, "sk": 0.0, "dqh": 0.0, "dsk": 0.0})
                att, sk = _num(r.get("attempts")), _num(r.get("sacks_suffered"))
                row["att"] += att
                row["sk"] += sk
                row["dqh"] += _num(r.get("def_qb_hits"))
                row["dsk"] += _num(r.get("def_sacks"))
                if r.get("position") == "QB" and r.get("position_group") == "QB" and att > 0:
                    q.setdefault(pid, []).append({
                        "t": t, "s": season, "att": att, "sk": sk,
                        "car": _num(r.get("carries")), "pay": _num(r.get("passing_air_yards"))})
    return tg, q


def parse_games(path, season):
    """Schedule rows for one season from the nflverse games CSV (file order kept)."""
    gm = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if int(_num(r.get("season"))) != season:
                continue
            gm.append({
                "g": r["game_id"], "s": season, "w": int(_num(r.get("week"))),
                "day": r["gameday"], "kick": r["gametime"],
                "away": r["away_team"], "home": r["home_team"],
                "scored": (r.get("away_score") or "") != "",
                "espn": r.get("espn") or "",
                "sp": _opt(r.get("spread_line")), "tl": _opt(r.get("total_line")),
                "aq": r.get("away_qb_id") or "", "hq": r.get("home_qb_id") or "",
                "aqn": r.get("away_qb_name") or "", "hqn": r.get("home_qb_name") or ""})
    return gm


# --------------------------------------------------------------------------- #
# stage B: strictly-prior windows
# --------------------------------------------------------------------------- #
def build_windows(a, generated_at_utc):
    """One window row per offence per scheduled game. `a` = {"gm": [...], "tg": {...}, "q": {...}}.

    Every history lookup is t' < t and season >= season - 1, with t = season * 100 + week,
    so the game being predicted and anything later can never enter a window.
    """
    now = _parse_utc(generated_at_utc)
    tg = a["tg"]
    rows = []
    for r in tg.values():
        made = tg.get(r["g"] + "|" + r["opp"])       # QB hits by the opponent = hits allowed
        rows.append(dict(r, qha=(made["dqh"] if made else 0.0)))
    by_off, by_def = {}, {}
    for r in rows:
        by_off.setdefault(r["tm"], []).append(r)
        by_def.setdefault(r["opp"], []).append(r)
    for table in (by_off, by_def):
        for v in table.values():
            v.sort(key=lambda x: x["t"])

    def missing(team, week):
        return [g["g"] for g in a["gm"]
                if team in (g["away"], g["home"]) and g["w"] < week and (g["g"] + "|" + team) not in tg]

    def total(seq, key):
        return _tidy(float(sum(x[key] for x in seq)))

    out = []
    for g in a["gm"]:
        t = g["s"] * 100 + g["w"]
        ku = kickoff_utc(g["day"], g["kick"])
        sides = ((g["away"], g["home"], 0, g.get("aq") or "", g.get("aqn") or ""),
                 (g["home"], g["away"], 1, g.get("hq") or "", g.get("hqn") or ""))
        for off, dfn, home, qid, qnm in sides:
            def prior(r, _t=t, _s=g["s"]):
                return r["t"] < _t and r["s"] >= _s - 1
            op = [r for r in by_off.get(off, []) if prior(r)][-WINDOW:]
            dp = [r for r in by_def.get(dfn, []) if prior(r)][-WINDOW:]
            qall = sorted(a["q"].get(qid, []), key=lambda x: x["t"]) if qid else []
            qp = [r for r in qall if prior(r) and r["att"] >= MIN_ATT][-WINDOW:]
            miss = missing(off, g["w"]) + missing(dfn, g["w"])
            ts = [r["t"] for r in op + dp + qp]
            out.append({
                "g": g["g"], "s": g["s"], "w": g["w"], "t": t, "espn": g.get("espn"),
                "day": g["day"], "kick": g["kick"], "kick_utc": _iso(ku),
                "now_utc": generated_at_utc, "played": ku <= now,
                "off": off, "dfn": dfn, "home": home,
                "qid": qid or None, "qnm": qnm or None,
                "sp": g.get("sp"), "tl": g.get("tl"),
                "asof": max(ts) if ts else None, "gap": len(miss) > 0, "missing": miss,
                "W": {"qn": len(qp), "qatt": total(qp, "att"), "qsk": total(qp, "sk"),
                      "qcar": total(qp, "car"), "qpay": total(qp, "pay"),
                      "on": len(op), "oatt": total(op, "att"), "osk": total(op, "sk"),
                      "oqha": total(op, "qha"),
                      "dn": len(dp), "datt": total(dp, "att"), "dsk": total(dp, "sk"),
                      "dqha": total(dp, "qha")}})
    return out


# --------------------------------------------------------------------------- #
# stage C: features, tags, shadow row
# --------------------------------------------------------------------------- #
def _z(value, key):
    mean, sd = Z[key]
    return (value - mean) / sd


def features(w, has_starter=True):
    """Feature dict from one window. Keys are absent when their window is too thin."""
    okq = has_starter and w["qn"] >= MIN_Q_GAMES
    okd = w["dn"] >= MIN_TEAM_GAMES
    oko = w["on"] >= MIN_TEAM_GAMES
    f = {}
    if okq:
        f["qsk_z"] = _z((w["qsk"] + K_SACK) / (w["qatt"] + w["qsk"] + PRIOR), "qsk")
        f["qscr_z"] = _z((w["qcar"] + K_CARRY) / (w["qatt"] + w["qsk"] + w["qcar"] + PRIOR), "qscr")
        f["adot_z"] = _z((w["qpay"] + K_AIR) / (w["qatt"] + PRIOR), "adot")
        f["hold_z"] = (W_SCR * f["qscr_z"] + W_SK * f["qsk_z"] + W_ADOT * f["adot_z"] - HOLD_MU) / HOLD_SD
    if okd:
        faced = w["datt"] + w["dsk"] + PRIOR
        f["def_qbhit_z"] = _z((w["dqha"] + K_QBHIT) / faced, "dqh")
        f["def_sack_z"] = _z((w["dsk"] + K_SACK) / faced, "dsk")
    if oko:
        own = w["oatt"] + w["osk"] + PRIOR
        f["ol_qbhit_allowed_z"] = _z((w["oqha"] + K_QBHIT) / own, "oqh")
        f["ol_sack_allowed_z"] = _z((w["osk"] + K_SACK) / own, "osk")
    if okq and okd and oko:
        f["hxd"] = f["hold_z"] * f["def_qbhit_z"]
        f["txp"] = f["hxd"] + f["ol_qbhit_allowed_z"]
        f["mis"] = (f["hold_z"] + f["def_qbhit_z"] + f["ol_qbhit_allowed_z"]) / 1.732
    return f, okq, okd, oko


def sack_under_tag(f, okq):
    if not okq:
        return "UNKNOWN"
    if f["qsk_z"] >= RISK_Z or f["hold_z"] >= RISK_Z:
        return "RISK"
    if f["qsk_z"] <= CLEAN_Z and f["hold_z"] <= CLEAN_Z:
        return "CLEAN"
    return "NEUTRAL"


def sack_under_lo_delta(f, okq):
    """Shadow log-odds shift for a defender under-0.5-sacks leg against this offence."""
    if not okq:
        return None
    raw = SACK_UNDER_A + SACK_UNDER_B * f["qsk_z"]
    return r4(max(-SACK_UNDER_CLIP, min(SACK_UNDER_CLIP, raw)))


def apply_lo_delta(p, delta):
    """p_shadow = sigmoid(logit(p) + delta). For logging only while PROMOTED is False."""
    if delta is None:
        return p
    p = min(max(p, 1e-6), 1 - 1e-6)
    return 1.0 / (1.0 + math.exp(-(math.log(p / (1.0 - p)) + delta)))


def shadow_row(x):
    """Window row (stage B shape) -> shadow row (schema cla220.nfl04.v1)."""
    w, qid, gap = x["W"], x.get("qid"), bool(x.get("gap"))
    f, okq, okd, oko = features(w, has_starter=qid is not None)
    tags = []
    if qid is None:
        tags.append("NO_LISTED_STARTER")
    elif not okq:
        tags.append("NO_QB_HISTORY")
    if not okd:
        tags.append("THIN_DEFENCE_HISTORY")
    if not oko:
        tags.append("THIN_OFFENCE_HISTORY")
    if gap:
        tags.append("STALE_INPUTS")
    if okq and (f["qsk_z"] >= RISK_Z or f["hold_z"] >= RISK_Z):
        tags.append("OPP_QB_SACK_RISK")
    if okq and f["qsk_z"] <= CLEAN_Z and f["hold_z"] <= CLEAN_Z:
        tags.append("OPP_QB_QUICK_CLEAN")
    if okq and f["hold_z"] >= SLOW_Z:
        tags.append("QB_SLOW_HOLD_CEIL")
    if okq and okd and f["hold_z"] >= HEAT_Z and f["def_qbhit_z"] >= HEAT_Z:
        tags.append("SLOW_VS_HEAT")
    if qid is None:
        status = "NO_LISTED_STARTER"
    elif not okq:
        status = "NO_QB_HISTORY"
    elif gap:
        status = "STALE_INPUTS"
    elif not (okd and oko):
        status = "THIN_TEAM_HISTORY"
    else:
        status = "OK"
    home = x.get("home") == 1
    away_team, home_team = (x["dfn"], x["off"]) if home else (x["off"], x["dfn"])
    espn = x.get("espn") or None
    return {
        "schema_version": SCHEMA_VERSION, "generated_at_utc": x.get("now_utc"), "sport": "NFL",
        "season": x.get("s"), "week": x.get("w"), "game_id": x.get("g"),
        "espn_event_id": x.get("espn"),
        "context_key": ("nfl:" + espn) if espn else None,
        "kalshi_teams": KALSHI_CODE.get(away_team, away_team) + KALSHI_CODE.get(home_team, home_team),
        "kickoff_utc": x.get("kick_utc"), "kicked_off": x.get("played"),
        "offence": x["off"], "defence": x["dfn"], "offence_is_home": home,
        "starter_qb_id": qid, "starter_qb_name": x.get("qnm"),
        "starter_source": "nflverse_games_file",
        "status": status, "feature_asof_t": x.get("asof"),
        "stale_inputs": gap, "missing_games": x.get("missing"),
        "windows": w, "features": {k: r4(v) for k, v in f.items()}, "tags": tags,
        "sack_under_tag": sack_under_tag(f, okq),
        "sack_under_lo_delta": sack_under_lo_delta(f, okq),
        "promoted": PROMOTED, "decision_used": False}


# --------------------------------------------------------------------------- #
# consumer helpers (read side)
# --------------------------------------------------------------------------- #
def usable(row):
    """A consumer may log a row only if the game has not kicked off and inputs are complete."""
    return row.get("kicked_off") is False and row.get("status") == "OK"


def row_for_defender(rows, espn_event_id, defender_team):
    """Row that applies to a defender sack-under leg: the offence that defender faces."""
    for r in rows:
        if r.get("espn_event_id") == str(espn_event_id) and r.get("defence") == defender_team:
            return r
    return None


def row_for_offence_player(rows, kalshi_teams, kalshi_team_code):
    """Row that applies to a quarterback or receiver leg, from Kalshi ticker parts."""
    for r in rows:
        if r.get("kalshi_teams") == kalshi_teams and KALSHI_CODE.get(r["offence"], r["offence"]) == kalshi_team_code:
            return r
    return None


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build(games, weekly, season, generated_at, upcoming_only=False):
    tg, q = parse_weekly(weekly)
    a = {"season": season, "gm": parse_games(games, season), "tg": tg, "q": q}
    rows = [shadow_row(x) for x in build_windows(a, generated_at)]
    if upcoming_only:
        rows = [r for r in rows if r["kicked_off"] is False]
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write shadow rows for one season")
    b.add_argument("--games", required=True, help="nflverse games CSV")
    b.add_argument("--weekly", nargs="+", required=True,
                   help="nflverse weekly player CSVs: previous season and current season")
    b.add_argument("--season", type=int, required=True)
    b.add_argument("--generated-at", required=True, help="UTC, e.g. 2026-12-27T13:45:00Z")
    b.add_argument("--upcoming-only", action="store_true", help="drop games that have kicked off")
    b.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    rows = build(args.games, args.weekly, args.season, args.generated_at, args.upcoming_only)
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    print("wrote %d rows to %s" % (len(rows), args.out))


if __name__ == "__main__":
    main()

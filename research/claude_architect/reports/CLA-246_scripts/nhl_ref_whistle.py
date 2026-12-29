#!/usr/bin/env python3
"""CLA-246: NHL referee whistle rate (power-play chances per 60), shadow prototype.

Python port of the jq stages saved beside this file (stage_*.jq). The jq programs produced
every output and every number in the report. THIS FILE HAS NEVER BEEN EXECUTED: Python is
refused in the research runner. First step wherever Python runs:

    python3 -m unittest test_nhl_ref_whistle -v

Shadow only. Nothing here gates, resizes or reprices a bet: every row carries
promoted=false, weight=0, p_shift=0, stake_delta_usd=0, action="NONE".
Reads JSON/JSONL only. Never opens a database, never calls the network.

Usage (each stage reads JSONL rows on stdin and writes JSONL on stdout, like the jq stages):

    cat pbp/*.json           | python3 nhl_ref_whistle.py a1 > res.jsonl
    cat rightrail_slim/*.json| python3 nhl_ref_whistle.py a2 > rr.jsonl
    cat hist.jsonl ot.jsonl res.jsonl rr.jsonl pregame.jsonl | python3 nhl_ref_whistle.py a3 > games.jsonl
    cat games.jsonl          | python3 nhl_ref_whistle.py b  > ref_asof.jsonl
    cat context/2026-12-*.json | python3 nhl_ref_whistle.py c0 > pregame.jsonl
    cat ref_asof.jsonl pregame.jsonl clock.json | python3 nhl_ref_whistle.py c > shadow_games.jsonl
    cat shadow_games.jsonl leg_requests.jsonl   | python3 nhl_ref_whistle.py d > shadow_legs.jsonl
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

PARAMS: Dict[str, Any] = {"K": 100, "Kt": 8, "m0": 30, "dec": 0.6, "fl": 10,
                          "sd_fixed": 0.2102, "ot_mins": 63}
# Pregame source name -> NHL API name (normalised). One alias found on disk (report section 4.4).
ALIASES = {"tjluxmore": "thomasjohnluxmore"}
GAME_SCHEMA = "cla246.nhl_ref_whistle.game.v1"
LEG_SCHEMA = "cla246.nhl_ref_whistle.leg.v1"
FEATURE_SET = "nhl_ref_whistle_pp60"
# BP-88 thresholds as read from research/live_snipe/tail_total_boosters.py lines 40-42, 60.
BP88_MAX_Z, BP88_MAX_PP_IDX, BP88_MAX_PIM_IDX, EPS = 1.0, 0.15, 0.75, 1e-9
# Whistle sign by market: more whistles -> more power-play time -> more points, shots, goals.
MARKET_SIGN = {"points": 1, "goals": 1, "assists": 1, "shots_on_goal": 1, "power_play_points": 1,
               "total": 1, "team_total": 1, "spread": 0, "moneyline": 0}
SHADOW_COEF = 0.0  # stays 0 until the promotion criteria in the report are met
STALE_DAYS = 14
PP_SEC_PER_Z = 18.0  # CLA-156: one crew SD = +18 s of power-play time per team


# ---------------------------------------------------------------- helpers
def r4(x: Optional[float]) -> Optional[float]:
    """Round to 4 places, half away from zero (jq `round`)."""
    if x is None:
        return None
    v = math.floor(abs(x) * 10000 + 0.5) / 10000
    v = -v if x < 0 else v
    return 0 if v == 0 else v


def norm_ref(name: str) -> str:
    key = re.sub("[^a-z]", "", name.lower())
    return ALIASES.get(key, key)


def k2(code: str) -> str:
    """Team key shared by NHL (TBL, NJD) and ESPN/Kalshi (TB, NJ) codes."""
    return code[:3] if code[:2] == "NY" else code[:2]


def lt16(a: Optional[str], b: Optional[str]) -> Optional[bool]:
    """True when timestamp a precedes b; None when either is missing or offsets differ."""
    if a is None or b is None or a[-6:] != b[-6:]:
        return None
    return a[:16] < b[:16]


def _days(later: str, earlier: str) -> int:
    return (date.fromisoformat(later) - date.fromisoformat(earlier)).days


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _logit(p: float) -> float:
    p = min(max(p, 0.001), 0.999)
    return math.log(p / (1 - p))


# ---------------------------------------------------------------- stage A1: play-by-play
def _man_minutes(tc: Optional[str], du: float) -> float:
    if tc in ("MIN", "BEN"):
        return du
    if tc in ("MAJ", "MAT"):
        return 5
    return 0  # misconducts, game misconducts and penalty shots cost no manpower


def parse_pbp(g: Dict[str, Any]) -> Dict[str, Any]:
    """NHL api-web play-by-play -> one result row with an estimated power-play chance count.

    Penalties called at the same period and clock time are netted: equal man-minutes on both
    sides give no power play; otherwise the less-penalised side gets one chance.
    """
    hid = g["homeTeam"]["id"]
    pens = []
    for p in g.get("plays") or []:
        if p.get("typeDescKey") != "penalty":
            continue
        pd = p.get("periodDescriptor") or {}
        if pd.get("periodType") == "SO":
            continue
        d = p.get("details") or {}
        pens.append({"p": pd.get("number"), "t": p.get("timeInPeriod"),
                     "o": d.get("eventOwnerTeamId"), "tc": d.get("typeCode"),
                     "du": d.get("duration") or 0})
    groups: Dict[Any, List[Dict[str, Any]]] = {}
    for x in pens:
        groups.setdefault((x["p"], x["t"]), []).append(x)
    nets = [sum(_man_minutes(x["tc"], x["du"]) for x in grp if x["o"] == hid)
            - sum(_man_minutes(x["tc"], x["du"]) for x in grp if x["o"] != hid)
            for grp in groups.values()]
    lpt = (g.get("gameOutcome") or {}).get("lastPeriodType")
    row = {"src": "res", "gid": str(g["id"]), "d": g["gameDate"], "s": g["season"] // 10000,
           "h": g["homeTeam"]["abbrev"], "a": g["awayTeam"]["abbrev"],
           "hg": g["homeTeam"].get("score"), "ag": g["awayTeam"].get("score"),
           "lpt": lpt, "ot": (lpt or "REG") != "REG",
           "pen": sum(1 for x in pens if x["du"] >= 2 and x["tc"] != "PS"),
           "pim": sum(x["du"] for x in pens),
           "ppo_h": sum(1 for n in nets if n < 0), "ppo_a": sum(1 for n in nets if n > 0),
           "tcs": sorted({x["tc"] for x in pens})}
    row["ppo_est"] = row["ppo_h"] + row["ppo_a"]
    return row


# ---------------------------------------------------------------- stage A2: right-rail
def _den(v: Any) -> Optional[float]:
    parts = str(v).split("/")
    return float(parts[1]) if len(parts) > 1 else None


def parse_rightrail(r: Dict[str, Any]) -> Dict[str, Any]:
    stats = r.get("teamGameStats") or []
    pp = next((s for s in stats if s.get("category") == "powerPlay"), None)
    pm = next((s for s in stats if s.get("category") == "pim"), None)
    refs_raw = r.get("referees") or []
    ppo_h = _den(pp["homeValue"]) if pp else None
    ppo_a = _den(pp["awayValue"]) if pp else None
    row = {"src": "rr", "gid": str(r["gid"]), "fetched": r.get("fetched"), "refs_raw": refs_raw,
           "refs": [norm_ref(x) for x in refs_raw], "ppo_h": ppo_h, "ppo_a": ppo_a,
           "pim": (pm["homeValue"] + pm["awayValue"]) if pm else None}
    row["ppo"] = None if ppo_h is None or ppo_a is None else ppo_h + ppo_a
    return row


# ---------------------------------------------------------------- stage A3: assemble
def assemble_games(rows: Iterable[Dict[str, Any]], current_season: int = 2026,
                   ot_mins: float = PARAMS["ot_mins"]) -> List[Dict[str, Any]]:
    """History rows (sp=nhl), overtime flags (src=ot), result rows (src=res), right-rail rows
    (src=rr) and pregame crews (src=ctx) -> one game row per finished game.

    Power-play chances: the official count when a right-rail row exists, else the
    play-by-play estimate. Crew: right-rail when present, else the pregame assignment.
    """
    rows = list(rows)
    ot = {r["gid"]: r["ot"] for r in rows if r.get("src") == "ot"}
    rr = {r["gid"]: r for r in rows if r.get("src") == "rr"}
    cx = {c["slate"] + "|" + k2(c["home"]) + "|" + k2(c["away"]): c
          for c in rows if c.get("src") == "ctx" and len(c.get("refs") or []) >= 2}
    out: List[Dict[str, Any]] = []
    for r in rows:
        if r.get("sp") == "nhl" and r.get("s", 9999) < current_season and r.get("w") is not None:
            gid = str(r["gid"])
            out.append({"src": "game", "gid": gid, "d": r["d"], "s": r["s"], "h": r["h"], "a": r["a"],
                        "ppo": r["w"], "pim": r.get("f"), "ot": bool(ot.get(gid, False)),
                        "y_src": "official", "refs": r["refs"],
                        "crew_src": "rightrail" if len(r["refs"]) >= 2 else None})
    for g in rows:
        if g.get("src") != "res":
            continue
        r = rr.get(g["gid"])
        c = cx.get(g["d"] + "|" + k2(g["h"]) + "|" + k2(g["a"]))
        official = r is not None and r.get("ppo") is not None
        rr_crew = r is not None and len(r.get("refs") or []) >= 2
        out.append({"src": "game", "gid": g["gid"], "d": g["d"], "s": g["s"], "h": g["h"], "a": g["a"],
                    "ppo": r["ppo"] if official else g["ppo_est"], "ppo_est": g["ppo_est"],
                    "pen": g["pen"], "pim": g["pim"], "tot": g["hg"] + g["ag"], "ot": g["ot"],
                    "y_src": "official" if official else "pbp_est",
                    "refs": r["refs"] if rr_crew else (c["refs"] if c else []),
                    "crew_src": "rightrail" if rr_crew else ("pregame" if c else None),
                    "crew_fetched_at": c.get("fa") if c else None, "tip": c.get("tip") if c else None,
                    "ctx_key": c.get("k") if c else None})
    for o in out:
        o["mins"] = ot_mins if o["ot"] else 60
        o["y"] = o["ppo"] * 60 / o["mins"]
    return out


# ---------------------------------------------------------------- stage B: as-of rater
def _mst(m: Dict[str, float]) -> Dict[str, float]:
    mu = m["s"] / m["n"]
    return {"n": m["n"], "mu": mu, "sd": math.sqrt(m["ss"] / m["n"] - mu * mu)}


def _zsel(st: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if st["M"]["n"] >= 100:
        return dict(_mst(st["M"]), src="season")
    if st["MP"] is not None:
        return dict(st["MP"], src="prior")
    return None


def rate_games(rows: Iterable[Dict[str, Any]], params: Dict[str, Any] = PARAMS,
               keep_snaps: int = 40) -> List[Dict[str, Any]]:
    """Strictly as-of referee ratings.

    Every game on a date is scored from the state before that date; updates happen after the
    whole date. League and team baselines learn from every finished game; referee ratings
    only from games with a known two-referee crew. Returns game rows, the last `keep_snaps`
    per-date snapshots of the latest season, and one final state row.
    """
    p = params
    seen: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r.get("src") == "game" and r.get("y") is not None and r["gid"] not in seen:
            seen[r["gid"]] = r
    games = sorted(seen.values(), key=lambda g: (g["d"], g["gid"]))
    if not games:
        return []
    smax = max(g["s"] for g in games)
    by_date: Dict[str, List[Dict[str, Any]]] = {}
    for g in games:
        by_date.setdefault(g["d"], []).append(g)
    st: Dict[str, Any] = {"L": {"n": 0, "s": 0}, "T": {}, "R": {}, "P": None,
                          "M": {"n": 0, "s": 0, "ss": 0}, "MP": None, "cs": None,
                          "asof": None, "rasof": None, "gc": 0}
    out: List[Dict[str, Any]] = []
    snaps: List[Dict[str, Any]] = []
    for d in sorted(by_date):
        day = by_date[d]
        s = day[0]["s"]
        if st["cs"] is not None and st["cs"] != s:  # season change
            st["P"] = st["L"]["s"] / st["L"]["n"]
            st["L"] = {"n": 0, "s": 0}
            st["T"] = {}
            st["gc"] = 0
            if st["M"]["n"] >= 100:
                st["MP"] = _mst(st["M"])
            st["M"] = {"n": 0, "s": 0, "ss": 0}
            st["R"] = {k: {"n": v["n"] * p["dec"], "s": v["s"] * p["dec"]} for k, v in st["R"].items()}
        st["cs"] = s
        ms = _zsel(st)
        if st["P"] is None:
            lg = st["L"]["s"] / st["L"]["n"] if st["L"]["n"] > 0 else sum(g["y"] for g in day) / len(day)
        else:
            lg = (st["L"]["s"] + p["m0"] * st["P"]) / (st["L"]["n"] + p["m0"])
        staged = []
        for g in day:  # features for every game on the date before any update
            th_s = st["T"].get(g["h"], {"n": 0, "s": 0})
            ta_s = st["T"].get(g["a"], {"n": 0, "s": 0})
            th = th_s["s"] / (th_s["n"] + p["Kt"])
            ta = ta_s["s"] / (ta_s["n"] + p["Kt"])
            rr = [st["R"].get(x, {"n": 0, "s": 0}) for x in g["refs"]]
            has = len(g["refs"]) >= 2
            idx = sum(x["s"] / (x["n"] + p["K"]) for x in rr) if has else None
            nmin = min(x["n"] for x in rr) if has else None
            e = g["y"] - lg - th - ta
            rated = bool(has and nmin >= p["fl"])
            row = {"kind": "game", "gid": g["gid"], "d": g["d"], "s": s, "h": g["h"], "a": g["a"],
                   "refs": g["refs"], "crew_src": g.get("crew_src"), "y": g["y"], "y_src": g.get("y_src"),
                   "lg": lg, "th": th, "ta": ta, "idx": idx, "nmin": nmin, "rated": rated,
                   "z": None if idx is None or ms is None else (idx - ms["mu"]) / ms["sd"],
                   "z_fixed": None if idx is None else idx / p["sd_fixed"],
                   "zsrc": ms["src"] if ms else None, "e": e, "pen": g.get("pen"), "pim": g.get("pim"),
                   "tot": g.get("tot"), "ot": g.get("ot")}
            staged.append((g, has, g["y"] - lg, e, row))
        for g, has, dl, e, row in staged:  # updates only after the whole date is scored
            st["L"]["n"] += 1
            st["L"]["s"] += g["y"]
            for t in (g["h"], g["a"]):
                cur = st["T"].setdefault(t, {"n": 0, "s": 0})
                cur["n"] += 1
                cur["s"] += dl
            if has:
                st["rasof"] = g["d"]
                st["gc"] += 1
                for ref in g["refs"]:
                    cur = st["R"].setdefault(ref, {"n": 0, "s": 0})
                    cur["n"] += 1
                    cur["s"] += e
            if row["rated"]:
                st["M"]["n"] += 1
                st["M"]["s"] += row["idx"]
                st["M"]["ss"] += row["idx"] * row["idx"]
            out.append(row)
        st["asof"] = d
        if s == smax:
            prior = st["P"] if st["P"] is not None else st["L"]["s"] / st["L"]["n"]
            snaps.append({"kind": "snap", "asof": d, "ref_asof": st["rasof"], "season": s, "par": dict(p),
                          "lg_next": (st["L"]["s"] + p["m0"] * prior) / (st["L"]["n"] + p["m0"]),
                          "games_season": st["L"]["n"], "games_with_crew": st["gc"], "zs": _zsel(st),
                          "T": {k: {"n": v["n"], "b": v["s"] / (v["n"] + p["Kt"])} for k, v in st["T"].items()},
                          "R": {k: dict(v) for k, v in st["R"].items()}})
    state = {"kind": "state", "asof": st["asof"], "ref_asof": st["rasof"], "season": st["cs"], "par": dict(p),
             "L": st["L"], "P": st["P"], "M": st["M"], "MP": st["MP"], "T": st["T"], "R": st["R"]}
    return out + snaps[-keep_snaps:] + [state]


# ---------------------------------------------------------------- stage C0: context snapshot
def parse_context(ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """research/context/<date>.json -> one pregame crew row per NHL game."""
    out = []
    for key, g in (ctx.get("games") or {}).items():
        if g.get("league") != "NHL":
            continue
        o = g.get("officials") or {}
        raw = [x for x in (o.get("referees") or []) if x]
        prod = o.get("crew_index_asof")
        if prod is not None:
            prod = {k: v for k, v in prod.items() if k != "note"}
        out.append({"src": "ctx", "k": key, "slate": ctx.get("date"), "ev": str(g.get("espn_event_id")),
                    "home": g.get("home"), "away": g.get("away"), "tip": g.get("tip_pt"),
                    "fa": o.get("fetched_at"), "st": g.get("officials_status"), "refs_raw": raw,
                    "refs": [norm_ref(x) for x in raw], "lines_raw": o.get("linespersons") or [],
                    "source_url": o.get("source_url"), "prod": prod})
    return out


# ---------------------------------------------------------------- stage C: shadow game rows
def bp88_veto_replica(prod: Optional[Dict[str, Any]]) -> Optional[bool]:
    """What check_nhl_referees would decide from the production crew index.
    None = no index at all, which the deployed function treats as fail-closed."""
    pr = prod or {}
    pz, mz = pr.get("pp_opp_z"), pr.get("pim_z")
    pi, mi = pr.get("pp_opp_idx_per_game"), pr.get("pim_idx_per_game")
    if all(v is None for v in (pz, mz, pi, mi)):
        return None
    return bool((pz is not None and pz + EPS >= BP88_MAX_Z) or (mz is not None and mz + EPS >= BP88_MAX_Z)
                or (pi is not None and pi > BP88_MAX_PP_IDX + EPS) or (mi is not None and mi > BP88_MAX_PIM_IDX + EPS))


def shadow_game_row(g: Dict[str, Any], snaps: List[Dict[str, Any]], generated_at_utc: Optional[str]) -> Dict[str, Any]:
    """Score one pregame crew with the latest snapshot dated strictly before the slate."""
    earlier = [s for s in sorted(snaps, key=lambda s: s["asof"]) if s["asof"] < g["slate"]]
    snap = earlier[-1] if earlier else None
    refs = g.get("refs") or []
    R = (snap or {}).get("R") or {}
    rr = [R.get(x, {"n": 0, "s": 0}) for x in refs]
    p = (snap or {}).get("par") or {"K": 100, "fl": 10, "sd_fixed": 0.2102, "dec": 0.6}
    zs = (snap or {}).get("zs")
    ix = None
    if len(refs) >= 2 and snap is not None:
        each = [x["s"] / (x["n"] + p["K"]) for x in rr]
        ix = {"idx": sum(each), "nmin": min(x["n"] for x in rr), "each": each}
    pre = lt16(g.get("fa"), g.get("tip"))
    age = _days(g["slate"], snap["asof"]) if snap else None
    rage = _days(g["slate"], snap["ref_asof"]) if snap and snap.get("ref_asof") else None
    T = (snap or {}).get("T") or {}

    def team_adj(code: str) -> float:
        for key, val in T.items():
            if k2(key) == k2(code):
                return val["b"]
        return 0

    th, ta = team_adj(g["home"]), team_adj(g["away"])
    if len(refs) < 2:
        status = "CREW_MISSING"
    elif snap is None:
        status = "STATE_MISSING"
    elif zs is None:
        status = "STATE_UNSCALED"
    elif pre is False:
        status = "CREW_POSTTIP"
    elif ix["nmin"] < p["fl"]:
        status = "CREW_UNRATED"
    else:
        status = "RATED"
    rated = status == "RATED"
    z = None if ix is None or zs is None else (ix["idx"] - zs["mu"]) / zs["sd"]
    zf = None if ix is None else ix["idx"] / p["sd_fixed"]
    pr = g.get("prod") or {}
    veto = bp88_veto_replica(g.get("prod"))
    flags: List[str] = []
    if rated and z >= 1:
        flags.append("HIGH_WHISTLE")
    if rated and z <= -1:
        flags.append("LOW_WHISTLE")
    if rage is not None and rage > STALE_DAYS:
        flags.append("STATE_STALE")
    if pre is None and len(refs) >= 2:
        flags.append("FETCH_TIME_UNKNOWN")
    if ix is not None and any(x["n"] == 0 for x in rr):
        flags.append("UNKNOWN_REF")
    pz = pr.get("pp_opp_z")
    if rated and pz is not None and z * pz < 0 and abs(z - pz) >= 1:
        flags.append("PROD_INDEX_DISAGREES")
    if veto is True:
        flags.append("BP88_NHL_REF_VETO")
    if veto is None:
        flags.append("BP88_NHL_REF_FAIL_CLOSED")
    warn = rated and any(f in ("HIGH_WHISTLE", "LOW_WHISTLE", "PROD_INDEX_DISAGREES") for f in flags)
    return {
        "schema_version": GAME_SCHEMA, "feature_set": FEATURE_SET, "mode": "shadow",
        "generated_at_utc": generated_at_utc, "sport": "NHL", "slate_date": g["slate"], "game_key": g["k"],
        "event_id": g.get("ev"), "home": g["home"], "away": g["away"], "tip_local": g.get("tip"),
        "ref_names": g.get("refs_raw"), "ref_keys": refs, "linespersons": g.get("lines_raw") or [],
        "ref_source": "research/context", "ref_source_url": g.get("source_url"),
        "ref_fetched_at": g.get("fa"), "ref_known_pregame": pre,
        "baseline_asof": snap["asof"] if snap else None, "baseline_age_days": age,
        "ref_state_asof": snap.get("ref_asof") if snap else None, "ref_state_age_days": rage,
        "crew_coverage_season": r4(snap["games_with_crew"] / snap["games_season"]) if snap else None,
        "shrink_k": p["K"], "season_carry": p["dec"], "min_ref_games": p["fl"],
        "ref_n": [r4(x["n"]) for x in rr],
        "ref_rating_pp60": [r4(x) for x in ix["each"]] if ix else None,
        "ref_n_min": r4(ix["nmin"]) if ix else None, "ref_idx_pp60": r4(ix["idx"]) if ix else None,
        "ref_z": r4(z), "ref_z_fixed": r4(zf),
        "z_ref_src": zs["src"] if zs else None, "z_ref_n": zs["n"] if zs else None,
        "z_ref_mu": r4(zs["mu"]) if zs else None, "z_ref_sd": r4(zs["sd"]) if zs else None,
        "league_pp60": r4(snap["lg_next"]) if snap else None, "team_adj_home": r4(th), "team_adj_away": r4(ta),
        "exp_pp_chances_60": r4(snap["lg_next"] + th + ta + ix["idx"]) if ix else None,
        "exp_pp_sec_shift_per_team": r4(PP_SEC_PER_Z * zf) if zf is not None else None,
        "status": status, "rated": rated, "usable_prebet": bool(rated and pre is True),
        "flag_high_whistle": bool(rated and z >= 1), "flag_low_whistle": bool(rated and z <= -1),
        "flags": flags, "prod_pp_opp_z": pr.get("pp_opp_z"), "prod_pim_z": pr.get("pim_z"),
        "prod_veto_would_fire": veto, "promoted": False, "weight": 0, "p_shift": 0, "stake_delta_usd": 0,
        "action": "NONE", "gate_effect": "none", "audit_status": "WARN" if warn else "INFO",
        "pp_chances_actual": None, "pp_chances_resid": None, "graded_utc": None,
    }


def shadow_games(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = list(rows)
    snaps = [r for r in rows if r.get("kind") == "snap"]
    clock = next((r for r in rows if r.get("kind") == "clock"), {})
    return [shadow_game_row(r, snaps, clock.get("generated_at_utc")) for r in rows if r.get("src") == "ctx"]


# ---------------------------------------------------------------- stage D: shadow leg rows
def _leg_game_ref(l: Dict[str, Any]) -> str:
    return l.get("game_key") or ("ev:" + str(l.get("event_id") or ""))


def shadow_legs(rows: Iterable[Dict[str, Any]], coef: float = SHADOW_COEF) -> List[Dict[str, Any]]:
    """Leg requests + shadow game rows -> one shadow leg row per request.

    Leg request: {src:"leg", leg_key, ticket_id, platform, game_key or event_id, market, side,
    player, player_id, rung, ticker, pp_role ("pp1"|"pp2"|"none"|null), p_base, ask, bid, quote_ts}.
    """
    rows = list(rows)
    G: Dict[str, Dict[str, Any]] = {}
    for g in rows:
        if g.get("schema_version") == GAME_SCHEMA:
            G[g["game_key"]] = g
            G["ev:" + str(g.get("event_id"))] = g
    legs = [r for r in rows if r.get("src") == "leg"]
    cnt: Dict[str, int] = {}
    for l in legs:
        if (l.get("market") == "points" and l.get("side") in ("no", "less", "under")
                and l.get("pp_role") in ("pp1", "pp2")):
            key = (l.get("ticket_id") or "batch") + "|" + _leg_game_ref(l)
            cnt[key] = cnt.get(key, 0) + 1
    out = []
    for l in legs:
        g = G.get(l.get("game_key") or "") or G.get("ev:" + str(l.get("event_id") or ""))
        m = MARKET_SIGN.get(l.get("market"), 0)
        sd = 1 if l.get("side") in ("yes", "more", "over") else -1
        is_player = l.get("player") is not None
        rw = 0 if (is_player and l.get("pp_role") == "none") else 1
        ok = bool(g is not None and g.get("usable_prebet") is True)
        ws = m * sd * rw
        ws = 0 if ws == 0 else ws
        x = None
        if ok:
            x = ws * g["ref_z"]
            x = 0 if x == 0 else x
        platform = l.get("platform") or "kalshi"
        p_base = l.get("p_base")
        if p_base is None:
            p_shadow = None
        elif x is None or coef == 0:
            p_shadow = r4(p_base)
        else:
            p_shadow = r4(_sig(_logit(p_base) + coef * x))
        ask, bid = l.get("ask"), l.get("bid")
        out.append({
            "schema_version": LEG_SCHEMA, "feature_set": FEATURE_SET, "mode": "shadow",
            "generated_at_utc": g.get("generated_at_utc") if g else None, "leg_key": l.get("leg_key"),
            "ticket_id": l.get("ticket_id"), "platform": platform, "sport": "NHL",
            "slate_date": (g.get("slate_date") if g else None) or l.get("slate_date"),
            "game_key": (g.get("game_key") if g else None) or l.get("game_key"),
            "event_id": g.get("event_id") if g else None, "market": l.get("market"), "side": l.get("side"),
            "player": l.get("player"), "player_id": l.get("player_id"), "rung": l.get("rung"),
            "ticker": l.get("ticker"),
            "prot_required": bool(platform == "kalshi" and sd == 1 and is_player),
            "pp_role": l.get("pp_role"), "pp_role_known": l.get("pp_role") is not None,
            "ref_status": g.get("status") if g else "NO_GAME_ROW", "ref_usable_prebet": ok,
            "ref_z": g.get("ref_z") if g else None, "ref_z_fixed": g.get("ref_z_fixed") if g else None,
            "ref_n_min": g.get("ref_n_min") if g else None, "game_flags": (g.get("flags") if g else None) or [],
            "whistle_sign": ws, "signed_z": r4(x), "ref_aligned_against": bool(x is not None and x <= -1),
            "advisory": ("NONE" if x is None else "WHISTLE_TAILWIND" if x >= 1
                         else "WHISTLE_HEADWIND" if x <= -1 else "NEUTRAL"),
            "same_game_no_pts_legs": cnt.get((l.get("ticket_id") or "batch") + "|" + _leg_game_ref(l), 0),
            "exp_pp_sec_shift_team": g.get("exp_pp_sec_shift_per_team") if ok else None,
            "coef": coef, "p_base": r4(p_base), "ask": ask, "bid": bid,
            "width": r4(ask - bid) if ask is not None and bid is not None else None,
            "quote_ts": l.get("quote_ts"), "p_shadow": p_shadow, "p_shift": 0, "stake_delta_usd": 0,
            "promoted": False, "action": "NONE", "gate_effect": "none",
            "audit_status": "WARN" if (x is not None and x <= -1) else "INFO",
            "outcome": l.get("outcome"), "actual": l.get("actual"),
        })
    return out


# ---------------------------------------------------------------- CLI
def _read_stdin() -> List[Dict[str, Any]]:
    """Accepts JSONL or concatenated JSON documents (as `cat a.json b.json` gives)."""
    text = sys.stdin.read()
    dec = json.JSONDecoder()
    out, i, n = [], 0, len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        obj, i = dec.raw_decode(text, i)
        out.append(obj)
    return out


def main(argv: List[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("a1", "a2", "a3", "b", "c0", "c", "d"):
        sys.stderr.write(__doc__ or "")
        return 2
    rows = _read_stdin()
    stage = argv[1]
    if stage == "a1":
        res = [parse_pbp(r) for r in rows]
    elif stage == "a2":
        res = [parse_rightrail(r) for r in rows]
    elif stage == "a3":
        res = assemble_games(rows)
    elif stage == "b":
        res = rate_games(rows)
    elif stage == "c0":
        res = [x for r in rows for x in parse_context(r)]
    elif stage == "c":
        res = shadow_games(rows)
    else:
        res = shadow_legs(rows)
    for r in res:
        sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

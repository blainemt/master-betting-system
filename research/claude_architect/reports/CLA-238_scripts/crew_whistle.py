#!/usr/bin/env python3
"""CLA-238 referee crew whistle rate: shadow prototype (Python port).

STATUS: NEVER EXECUTED. Python is refused in the research runner that wrote
this file. Every number and output file in the CLA-238 report came from the
five jq programs beside this file (stage_a_games.jq, stage_b_rater.jq,
stage_c0_context.jq, stage_c_shadow_games.jq, stage_d_shadow_legs.jq). This
module is a line-for-line port of those programs. First step wherever Python
runs:

    python3 -m unittest test_crew_whistle -v

The tests compare this port with the jq golden outputs in tests/ and with the
real outputs (crew_nba.jsonl, shadow_crew_games_dec2026.jsonl).

Research only. Reads JSON/JSONL files, writes JSONL. Opens no database, calls
no network, places nothing, gates nothing: every output row carries
weight 0, p_shift 0, stake_delta_usd 0 and action "NONE".

Stages
  A  ESPN summary (NBA or NCAAB)        -> finished-game row
  B  finished-game rows (one sport)     -> as-of crew index per game, rating
                                           snapshots per date, final state
  C0 research/context/<date>.json       -> pregame crew rows
  C  snapshots + pregame crew rows      -> shadow game rows  (cla238...game.v1)
  D  shadow game rows + leg requests    -> shadow leg rows   (cla238...leg.v1)
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_GAME = "cla238.crew_whistle.game.v1"
SCHEMA_LEG = "cla238.crew_whistle.leg.v1"
FEATURE_SET = "ref_crew_whistle"

# K: referee shrinkage games. Kt: team shrinkage games. m0: prior-season league
# weight in games. dec: carry-over of a referee's history across seasons.
# reg: regulation minutes. fl: minimum (decayed) games of the least-seen
# referee for a crew to count as rated.
PARAMS: Dict[str, Dict[str, float]] = {
    "nba": {"K": 100, "Kt": 8, "m0": 30, "dec": 0.6, "reg": 48, "fl": 10},
    "nhl": {"K": 100, "Kt": 8, "m0": 30, "dec": 0.6, "reg": 60, "fl": 10},
    "ncaab": {"K": 40, "Kt": 4, "m0": 30, "dec": 0.6, "reg": 40, "fl": 5},
}
CREW_SIZE = {"nba": 3, "nhl": 2, "ncaab": 3}
MIN_Z_GAMES = 100      # rated games needed before the season's own centre/scale is used
STALE_DAYS = 14        # state older than this raises STATE_STALE
EPS = 1e-9
# BP-88 thresholds copied from research/live_snipe/tail_total_boosters.py lines 40-52
BP88_NHL_MAX_Z = 1.0
BP88_NHL_MAX_PP_IDX = 0.15
BP88_NHL_MAX_PIM_IDX = 0.75
BP88_NBA_FAST_PACE_Z = 1.0
# Hypothesised direction of "more whistles" on a YES / over / more leg.
# 0 = no stated direction (the leg still gets a row, with x_signed 0).
WHISTLE_SIGN: Dict[str, Dict[str, int]] = {
    "NBA": {"points": 1, "total": 1, "team_total": 1, "threes": 0, "rebounds": 0, "assists": 0},
    "NHL": {"points": 1, "goals": 1, "assists": 1, "shots_on_goal": 1, "total": 1},
    "NCAAB": {"points": 1, "total": 1},
}
LEG_COEF = 0.0         # logit shift per unit of x_signed. Stays 0 until promotion.
KEYS = ("w", "f", "t")  # whistles, free throws (NHL: penalty minutes), points (NHL: goals)


# ----------------------------------------------------------------- helpers
def norm_name(name: Optional[str]) -> str:
    """Lower-case letters only: 'J.T. Orr' -> 'jtorr'."""
    return re.sub(r"[^a-z]", "", (name or "").lower())


def jq_round(x: float) -> float:
    """jq's round: half away from zero (Python's round is half to even)."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def r4(x: Optional[float]) -> Optional[float]:
    return None if x is None else jq_round(x * 10000.0) / 10000.0


def jq_tostring(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, str):
        return v
    return json.dumps(v)


def _acc() -> Dict[str, float]:
    return {"n": 0.0, "w": 0.0, "f": 0.0, "t": 0.0}


def _m0() -> Dict[str, float]:
    return {"n": 0.0, "w": 0.0, "f": 0.0, "t": 0.0, "ww": 0.0, "ff": 0.0, "tt": 0.0}


def _shr(table: Dict[str, Dict[str, float]], key: str, k: float) -> Dict[str, float]:
    o = table.get(key) or _acc()
    den = o["n"] + k
    return {"n": o["n"], "w": o["w"] / den, "f": o["f"] / den, "t": o["t"] / den}


def _upd(table: Dict[str, Dict[str, float]], key: str, e: Dict[str, float]) -> None:
    o = table.setdefault(key, _acc())
    o["n"] += 1
    for k in KEYS:
        o[k] += e[k]


def _mst(m: Dict[str, float]) -> Dict[str, Any]:
    n = m["n"]
    mu = {k: m[k] / n for k in KEYS}
    sd = {k: math.sqrt(max(0.0, m[k + k] / n - mu[k] * mu[k])) for k in KEYS}
    return {"n": n, "mu": mu, "sd": sd}


def _zsel(m: Dict[str, float], mp: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Centre and scale for z: this season's rated games once there are 100,
    otherwise last season's, otherwise none."""
    if m["n"] >= MIN_Z_GAMES:
        d = _mst(m)
        d["src"] = "season"
        return d
    if mp is not None:
        d = dict(mp)
        d["src"] = "prior"
        return d
    return None


# ----------------------------------------------------------------- stage A
def stage_a_game_row(summary: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One ESPN summary (NBA or men's college basketball) -> finished-game row."""
    header = summary.get("header") or {}
    comps = header.get("competitions") or []
    if not comps:
        return None
    comp = comps[0]
    if (((comp.get("status") or {}).get("type") or {}).get("name")) != "STATUS_FINAL":
        return None
    competitors = comp.get("competitors") or []
    home = next((c for c in competitors if c.get("homeAway") == "home"), None)
    away = next((c for c in competitors if c.get("homeAway") == "away"), None)
    if home is None or away is None:
        return None
    is_nba = ((header.get("league") or {}).get("abbreviation") or "") == "NBA"
    sp, reg, nper = ("nba", 48, 4) if is_nba else ("ncaab", 40, 2)
    mins = reg + 5 * max(0, len(home.get("linescores") or []) - nper)

    def tstat(name: str) -> List[str]:
        out: List[str] = []
        for team in ((summary.get("boxscore") or {}).get("teams") or []):
            for st in (team.get("statistics") or []):
                if st.get("name") == name:
                    out.append(st.get("displayValue"))
        return out

    fouls = tstat("fouls")
    fts = tstat("freeThrowsMade-freeThrowsAttempted")
    if len(fouls) != 2 or len(fts) != 2:
        return None
    pf = sum(float(v) for v in fouls)
    fta = sum(float(v.split("-")[1]) for v in fts)
    pts = float(home["score"]) + float(away["score"])
    refs = [norm_name(o.get("fullName")) for o in ((summary.get("gameInfo") or {}).get("officials") or [])]
    ts = comp["date"]
    local = datetime.strptime(ts, "%Y-%m-%dT%H:%MZ") - timedelta(hours=8)  # fixed UTC-8 slate date
    key = "abbreviation" if is_nba else "id"
    return {
        "sp": sp, "gid": str(header["id"]), "d": local.strftime("%Y-%m-%d"), "ts": ts,
        "s": header["season"]["year"] - 1, "h": home["team"][key], "a": away["team"][key],
        "refs": refs, "mins": mins, "pf": pf, "fta": fta, "pts": pts,
        "w": pf * reg / mins, "f": fta * reg / mins, "t": pts * reg / mins,
    }


# ----------------------------------------------------------------- stage B
def stage_b(rows: Iterable[Dict[str, Any]], sport: Optional[str] = None
            ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """As-of crew index for every finished game of one sport.

    Returns (game rows, rating snapshots of the latest season (last 30 dates),
    final state). A game's index uses only games on earlier dates: every game
    of a date is scored before any of that date's results are added.
    """
    rows = list(rows)
    sp = sport or next((r.get("sp") for r in rows if r.get("sp") is not None), "nba")
    p = PARAMS[sp]
    seen = set()
    uniq: List[Dict[str, Any]] = []
    for r in rows:                       # first row per game id wins
        gid = jq_tostring(r.get("gid"))
        if gid in seen:
            continue
        seen.add(gid)
        uniq.append(r)
    games: List[Dict[str, Any]] = []
    for r in uniq:
        if len(r.get("refs") or []) < 2:
            continue
        g = dict(r)
        g["gid"] = jq_tostring(r.get("gid"))
        if g.get("w") is None and g.get("pf") is not None and (g.get("mins") or 0) > 0:
            g["w"] = g["pf"] * p["reg"] / g["mins"]
            g["f"] = g["fta"] * p["reg"] / g["mins"]
            g["t"] = g["pts"] * p["reg"] / g["mins"]
        if g.get("w") is None:
            continue
        games.append(g)
    games.sort(key=lambda g: (g["d"], g["gid"]))
    if not games:
        return [], [], None
    smax = max(g["s"] for g in games)

    L = _acc()
    T: Dict[str, Dict[str, float]] = {}
    R: Dict[str, Dict[str, float]] = {}
    P: Optional[Dict[str, float]] = None
    M = _m0()
    MP: Optional[Dict[str, Any]] = None
    cs: Optional[int] = None
    asof: Optional[str] = None
    out: List[Dict[str, Any]] = []
    snaps: List[Dict[str, Any]] = []

    i = 0
    while i < len(games):
        d = games[i]["d"]
        day: List[Dict[str, Any]] = []
        while i < len(games) and games[i]["d"] == d:
            day.append(games[i])
            i += 1
        s = day[0]["s"]
        if cs is not None and cs != s:                      # season roll
            P = {k: L[k] / L["n"] for k in KEYS}
            L = _acc()
            T = {}
            if M["n"] >= MIN_Z_GAMES:
                MP = _mst(M)
            M = _m0()
            for o in R.values():
                for k in ("n", "w", "f", "t"):
                    o[k] *= p["dec"]
        cs = s
        ms = _zsel(M, MP)
        if P is None:
            if L["n"] > 0:
                lg = {k: L[k] / L["n"] for k in KEYS}
            else:                                           # very first date only
                lg = {k: sum(g[k] for g in day) / len(day) for k in KEYS}
        else:
            lg = {k: (L[k] + p["m0"] * P[k]) / (L["n"] + p["m0"]) for k in KEYS}

        scored = []
        for g in day:                                       # score first ...
            th = _shr(T, g["h"], p["Kt"])
            ta = _shr(T, g["a"], p["Kt"])
            rr = [_shr(R, ref, p["K"]) for ref in g["refs"]]
            c = {k: sum(x[k] for x in rr) for k in KEYS}
            dl = {k: g[k] - lg[k] for k in KEYS}
            e = {k: g[k] - lg[k] - th[k] - ta[k] for k in KEYS}
            row = {
                "sp": sp, "gid": g["gid"], "d": g["d"], "s": s, "h": g["h"], "a": g["a"],
                "refs": g["refs"], "cw": c["w"], "cf": c["f"], "ct": c["t"],
                "zw": None if ms is None else (c["w"] - ms["mu"]["w"]) / ms["sd"]["w"],
                "zf": None if ms is None else (c["f"] - ms["mu"]["f"]) / ms["sd"]["f"],
                "zt": None if ms is None else (c["t"] - ms["mu"]["t"]) / ms["sd"]["t"],
                "zsrc": None if ms is None else ms["src"],
                "nmin": min(x["n"] for x in rr), "nav": sum(x["n"] for x in rr) / len(rr),
                "nh": th["n"], "na": ta["n"], "w": g["w"], "f": g["f"], "t": g["t"],
                "lgw": lg["w"], "lgf": lg["f"], "lgt": lg["t"],
            }
            scored.append((g, dl, e, row))
        for g, dl, e, row in scored:                        # ... then update
            L["n"] += 1
            for k in KEYS:
                L[k] += g[k]
            _upd(T, g["h"], dl)
            _upd(T, g["a"], dl)
            for ref in g["refs"]:
                _upd(R, ref, e)
            if row["nmin"] >= p["fl"]:
                M["n"] += 1
                M["w"] += row["cw"]
                M["f"] += row["cf"]
                M["t"] += row["ct"]
                M["ww"] += row["cw"] * row["cw"]
                M["ff"] += row["cf"] * row["cf"]
                M["tt"] += row["ct"] * row["ct"]
            full = dict(row)
            full.update({"ew": e["w"], "ef": e["f"], "et": e["t"]})
            out.append(full)
        asof = d
        if s == smax:
            snaps.append({"kind": "snap", "sp": sp, "asof": d, "season": s, "K": p["K"],
                          "fl": p["fl"], "zs": _zsel(M, MP), "R": copy.deepcopy(R)})

    state = {"kind": "state", "sp": sp, "asof": asof, "season": cs, "par": dict(p),
             "L": L, "P": P, "M": M, "MP": MP, "T": T, "R": R}
    return out, snaps[-30:], state


# ---------------------------------------------------------------- stage C0
def context_rows(ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """research/context/<date>.json -> pregame crew rows (one per game)."""
    rows: List[Dict[str, Any]] = []
    for key, g in (ctx.get("games") or {}).items():
        o = g.get("officials") or {}
        if g.get("league") == "NBA":
            raw = [o.get("crew_chief"), o.get("referee"), o.get("umpire")]
            prod = o.get("crew_index_asof_through_2025_26")
        else:
            raw = o.get("referees") or []
            prod = o.get("crew_index_asof")
        raw = [x for x in raw if x is not None and x != ""]
        rows.append({
            "src": "ctx", "k": key, "sp": (g.get("league") or "").lower(), "slate": ctx.get("date"),
            "ev": jq_tostring(g.get("espn_event_id")), "home": g.get("home"), "away": g.get("away"),
            "tip": g.get("tip_pt"), "fa": o.get("fetched_at"), "st": g.get("officials_status"),
            "refs_raw": raw, "refs": [norm_name(x) for x in raw], "prod": prod,
        })
    return rows


# ----------------------------------------------------------------- stage C
def _lt16(a: Optional[str], b: Optional[str]) -> Optional[bool]:
    """True if local timestamp a is before b. Both must carry the same UTC
    offset; otherwise the answer is unknown (None)."""
    if a is None or b is None:
        return None
    if a[-6:] != b[-6:]:
        return None
    return a[:16] < b[:16]


def _num(v: Any, default: float = -99.0) -> float:
    return default if v is None or v is False else v


def stage_c(snaps: Iterable[Dict[str, Any]], crews: Iterable[Dict[str, Any]],
            generated_at_utc: Optional[str] = None) -> List[Dict[str, Any]]:
    """Score pregame crews with the latest rating snapshot dated before the slate."""
    by_sp: Dict[str, List[Dict[str, Any]]] = {}
    for s in snaps:
        if s.get("kind") == "snap":
            by_sp.setdefault(s["sp"], []).append(s)
    for lst in by_sp.values():
        lst.sort(key=lambda s: s["asof"])
    out: List[Dict[str, Any]] = []
    for g in crews:
        if g.get("src") != "ctx":
            continue
        sp = g.get("sp")
        if sp not in CREW_SIZE:
            continue                                        # not a covered sport
        fl = PARAMS[sp]["fl"]
        cands = [s for s in by_sp.get(sp, []) if s["asof"] < g["slate"]]
        snap = cands[-1] if cands else None
        refs = g.get("refs") or []
        table = (snap or {}).get("R") or {}
        rr = [table.get(r) or _acc() for r in refs]
        k = (snap or {}).get("K") or 100
        zs = (snap or {}).get("zs")
        ix: Optional[Dict[str, float]] = None
        if len(refs) >= 2 and snap is not None:
            ix = {key: sum(x[key] / (x["n"] + k) for x in rr) for key in KEYS}
            ix["nmin"] = min(x["n"] for x in rr)
            ix["nav"] = sum(x["n"] for x in rr) / len(rr)
        pre = _lt16(g.get("fa"), g.get("tip"))
        age = None if snap is None else (date.fromisoformat(g["slate"]) - date.fromisoformat(snap["asof"])).days
        if len(refs) < 2:
            status = "CREW_MISSING"
        elif snap is None:
            status = "STATE_MISSING"
        elif zs is None:
            status = "STATE_UNSCALED"
        elif pre is False:
            status = "CREW_POSTTIP"
        elif ix["nmin"] < fl:
            status = "CREW_UNRATED"
        else:
            status = "RATED"
        rated = status == "RATED"
        z = None
        if ix is not None and zs is not None:
            z = {key: (ix[key] - zs["mu"][key]) / zs["sd"][key] for key in KEYS}
        pr = g.get("prod") or {}
        vnhl: Optional[bool] = None
        vnba: Optional[bool] = None
        if sp == "nhl":
            vals = [pr.get("pp_opp_z"), pr.get("pim_z"), pr.get("pp_opp_idx_per_game"), pr.get("pim_idx_per_game")]
            if not all(v is None for v in vals):
                vnhl = bool(_num(vals[0]) + EPS >= BP88_NHL_MAX_Z or _num(vals[1]) + EPS >= BP88_NHL_MAX_Z
                            or _num(vals[2]) > BP88_NHL_MAX_PP_IDX + EPS or _num(vals[3]) > BP88_NHL_MAX_PIM_IDX + EPS)
        if sp == "nba" and pr.get("pace_z") is not None:
            vnba = bool(pr["pace_z"] + EPS >= BP88_NBA_FAST_PACE_Z)
        pz = pr.get("whistle_z") if sp == "nba" else pr.get("pp_opp_z")
        flags: List[str] = []
        if rated and z["w"] >= 1:
            flags.append("HIGH_WHISTLE")
        if rated and z["w"] <= -1:
            flags.append("LOW_WHISTLE")
        if rated and z["f"] >= 1:
            flags.append("HIGH_FT_OR_PIM")
        if rated and z["f"] <= -1:
            flags.append("LOW_FT_OR_PIM")
        if age is not None and age > STALE_DAYS:
            flags.append("STATE_STALE")
        if pre is None and len(refs) >= 2:
            flags.append("FETCH_TIME_UNKNOWN")
        if rated and pz is not None and z["w"] * pz < 0 and abs(z["w"] - pz) >= 1:
            flags.append("PROD_INDEX_DISAGREES")
        if vnhl is True:
            flags.append("BP88_NHL_REF_VETO")
        if vnba is True:
            flags.append("BP88_NBA_FAST_PACE_VETO")
        if ix is not None and any(x["n"] == 0 for x in rr):
            flags.append("UNKNOWN_REF")
        prod_index = None
        if g.get("prod") is not None:
            prod_index = {a: b for a, b in g["prod"].items() if a != "note"}
        warn = rated and any(f in ("HIGH_WHISTLE", "LOW_WHISTLE", "PROD_INDEX_DISAGREES") for f in flags)
        out.append({
            "schema_version": SCHEMA_GAME, "feature_set": FEATURE_SET, "mode": "shadow",
            "generated_at_utc": generated_at_utc, "sport": sp.upper(), "slate_date": g["slate"],
            "game_key": g.get("k"), "event_id": g.get("ev"), "home": g.get("home"), "away": g.get("away"),
            "tip_local": g.get("tip"), "crew_names": g.get("refs_raw"), "crew_keys": refs,
            "crew_size": len(refs), "crew_expected": CREW_SIZE[sp], "crew_source": "research/context",
            "crew_fetched_at": g.get("fa"), "crew_known_pretip": pre,
            "state_asof": None if snap is None else snap["asof"], "state_age_days": age, "shrink_k": k,
            "z_ref_src": None if zs is None else zs.get("src"), "z_ref_n": None if zs is None else zs.get("n"),
            "z_ref_mu_w": None if zs is None else r4(zs["mu"]["w"]),
            "z_ref_sd_w": None if zs is None else r4(zs["sd"]["w"]),
            "ref_n": [r4(x["n"]) for x in rr],
            "crew_n_min": None if ix is None else r4(ix["nmin"]),
            "crew_n_avg": None if ix is None else r4(ix["nav"]),
            "cw_idx": None if ix is None else r4(ix["w"]),
            "cf_idx": None if ix is None else r4(ix["f"]),
            "ct_idx": None if ix is None else r4(ix["t"]),
            "cw_z": None if z is None else r4(z["w"]),
            "cf_z": None if z is None else r4(z["f"]),
            "ct_z": None if z is None else r4(z["t"]),
            "status": status, "rated": rated, "usable_prebet": bool(rated and pre is True), "flags": flags,
            "prod_whistle_z": pz, "prod_index": prod_index,
            "bp88_nhl_ref_veto": vnhl, "bp88_nba_fast_pace_veto": vnba,
            "promoted": False, "weight": 0, "p_shift": 0, "stake_delta_usd": 0, "action": "NONE",
            "audit_status": "WARN" if warn else "INFO",
            "whistle_actual": None, "whistle_resid": None, "graded_utc": None,
        })
    return out


# ----------------------------------------------------------------- stage D
def _logit(p: float) -> float:
    p = min(max(p, 0.001), 0.999)
    return math.log(p / (1.0 - p))


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def stage_d(game_rows: Iterable[Dict[str, Any]], legs: Iterable[Dict[str, Any]],
            coef: float = LEG_COEF) -> List[Dict[str, Any]]:
    """Attach the crew features to leg requests. With coef 0 (the only value
    allowed before promotion) p_shadow equals p_base exactly."""
    games: Dict[str, Dict[str, Any]] = {}
    for g in game_rows:
        if g.get("schema_version") == SCHEMA_GAME:
            games[g["event_id"]] = g
    out: List[Dict[str, Any]] = []
    for l in legs:
        if l.get("src") != "leg":
            continue
        ev = jq_tostring(l.get("event_id"))
        g = games.get(ev)
        sport = (l.get("sport") or "").upper()
        m = (WHISTLE_SIGN.get(sport) or {}).get(l.get("market")) or 0
        sd = 1 if l.get("side") in ("yes", "more", "over") else -1
        ok = bool(g is not None and g.get("rated") and g.get("crew_known_pretip") is True)
        ws = m * sd
        if ws == 0:
            ws = 0
        x: Optional[float] = None
        if ok:
            x = ws * g["cw_z"]
            if x == 0:
                x = 0
        platform = l.get("platform") or "kalshi"
        p_base = l.get("p_base")
        if p_base is None:
            p_shadow = None
        elif x is None or coef == 0:
            p_shadow = p_base
        else:
            p_shadow = r4(_sigmoid(_logit(p_base) + coef * x))
        if x is None:
            advisory = "NONE"
        elif x >= 1:
            advisory = "WHISTLE_TAILWIND"
        elif x <= -1:
            advisory = "WHISTLE_HEADWIND"
        else:
            advisory = "NEUTRAL"
        outcome = l.get("outcome")
        out.append({
            "schema_version": SCHEMA_LEG, "feature_set": FEATURE_SET, "mode": "shadow",
            "generated_at_utc": None if g is None else g.get("generated_at_utc"),
            "leg_key": l.get("leg_key"), "platform": platform, "sport": sport,
            "slate_date": (g or {}).get("slate_date") or l.get("slate_date"),
            "event_id": ev, "market": l.get("market"), "side": l.get("side"),
            "player": l.get("player"), "rung": l.get("rung"), "ticker": l.get("ticker"),
            "prot_required": bool(platform == "kalshi" and sd == 1 and l.get("player") is not None),
            "crew_status": (g or {}).get("status") or "NO_GAME_ROW", "crew_usable_prebet": ok,
            "cw_z": None if g is None else g.get("cw_z"), "cf_z": None if g is None else g.get("cf_z"),
            "game_flags": (g or {}).get("flags") or [],
            "whistle_sign": ws, "x_signed": r4(x), "advisory": advisory, "coef": coef,
            "p_base": p_base, "ask": l.get("ask"), "bid": l.get("bid"), "p_shadow": p_shadow,
            "p_shift": 0, "stake_delta_usd": 0, "promoted": False, "action": "NONE",
            "audit_status": "WARN" if (x is not None and x <= -1) else "INFO",
            "outcome": None if outcome is False else outcome,
        })
    return out


# --------------------------------------------------------------------- CLI
def read_jsonl(path: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str, rows: Iterable[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-238 referee crew whistle shadow prototype")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("games", help="stage A: ESPN summaries -> game rows")
    a.add_argument("--summaries", nargs="+", required=True)
    a.add_argument("--out", required=True)
    b = sub.add_parser("rate", help="stage B: game rows -> as-of index, snapshots, state")
    b.add_argument("--games", nargs="+", required=True)
    b.add_argument("--sport", choices=sorted(PARAMS))
    b.add_argument("--out", required=True)
    c0 = sub.add_parser("context", help="stage C0: context snapshots -> pregame crew rows")
    c0.add_argument("--context", nargs="+", required=True)
    c0.add_argument("--out", required=True)
    c = sub.add_parser("score", help="stage C: snapshots + pregame crews -> shadow game rows")
    c.add_argument("--snaps", nargs="+", required=True)
    c.add_argument("--crews", required=True)
    c.add_argument("--generated-at-utc")
    c.add_argument("--out", required=True)
    d = sub.add_parser("legs", help="stage D: shadow game rows + leg requests -> shadow leg rows")
    d.add_argument("--games", required=True)
    d.add_argument("--legs", required=True)
    d.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "games":
        rows = []
        for path in args.summaries:
            with open(path, "r", encoding="utf-8") as fh:
                row = stage_a_game_row(json.load(fh))
            if row is not None:
                rows.append(row)
        write_jsonl(args.out, rows)
    elif args.cmd == "rate":
        games: List[Dict[str, Any]] = []
        for path in args.games:
            games.extend(read_jsonl(path))
        out, snaps, state = stage_b(games, args.sport)
        write_jsonl(args.out, out + snaps + ([state] if state else []))
    elif args.cmd == "context":
        rows = []
        for path in args.context:
            with open(path, "r", encoding="utf-8") as fh:
                rows.extend(context_rows(json.load(fh)))
        write_jsonl(args.out, rows)
    elif args.cmd == "score":
        snaps = []
        for path in args.snaps:
            snaps.extend(r for r in read_jsonl(path) if r.get("kind") == "snap")
        stamp = args.generated_at_utc or datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        write_jsonl(args.out, stage_c(snaps, read_jsonl(args.crews), stamp))
    elif args.cmd == "legs":
        write_jsonl(args.out, stage_d(read_jsonl(args.games), read_jsonl(args.legs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

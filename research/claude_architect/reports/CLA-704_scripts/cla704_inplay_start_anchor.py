"""CLA-704 prototype: start-time verification, in-play anchor floor and miss tags.

Add-on to CLA-671 gate v2 (`CLA-671_scripts/cla671_live_sharp_gate.py`). Run this check
AFTER the CLA-671 scope/news/book/steam checks and BEFORE its floor check, or use it alone
for the start/in-play/floor decision. Research/shadow only: nothing here places orders,
sends RFQs or reads any database.

Executed reference: the jq program `gate704.jq` (same folder) produced
`fixtures704_expected.jsonl` and `poolgate704.jsonl`. This Python port mirrors it line by
line. It was NOT executed in the CLA-704 session (python3 was refused there); run
`python3 -m unittest discover -s <this dir> -p "test_cla704*.py"` to check equality.

Evidence (CLA-704 report):
  * 180 rows (128 legs, 17 games) in 88 pool snapshots (Dec 26 19:19 to Dec 28 04:31 PT)
    were stamped pregame while already in play. 122 of those rows (70 legs, 15 games)
    were in play by 19 to 172 min, because `start_utc` came from the Kalshi
    occurrence fallback, which ran 2.78 to 3.00 h late against the Odds API commence of
    the same game. The other 58 rows were 0 min in. Recomputing in-play from
    `start_utc` (CLA-671 P1) does not catch the 122.
  * In play: the hit-minus-ask shortfall does not scale with the rise since pregame
    (slope -0.16, SE 0.35, n 180). min(mid, anchor) fixes the level (-0.06 pp
    walk-forward), and a flat trailing haircut fixes most of it where no anchor exists
    (-3.8 pp to -1.9 pp). Neither beats the ask on Brier, so they are FLOOR inputs only,
    never ranking inputs.
  * Pregame: risers are calibrated to the CURRENT mid (x90 cross: -0.3 pp vs mid, n 190),
    and the first quote is stale (+12.4 pp, t 3.4, for legs up 5c+). So no pregame anchor.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla704.inplay_start_anchor.v1"
CORE = ["nba", "nfl", "nhl", "ncaaf", "mlb", "ncaab"]      # ncaab: research/shadow only
VERIFIED_SOURCE = "odds_api_commence"
FALLBACK_SHIFT_S = 10800        # Kalshi occurrence fallback ran 2.78-3.00 h late; shift by 3 h
ANCHOR_MAX_AGE_S = 14400        # anchor must be quoted within 240 min before the start
CHASE_TAG_C = 3                 # ask - anchor >= 3c -> in_play_ask_rose
POSTED_CAP = 25                 # in-play legs only on posted < 25x tickets (shadow path)
H_DEFAULT = 0.04                # trailing in-play shortfall (Dec 22-26 trailing value 0.036-0.041)
H_MIN_LEGS = 20
H_CLIP = (0.0, 0.08)


def jround(v: float) -> float:
    """jq/C round(): half away from zero (Python round() is banker's rounding)."""
    return math.copysign(math.floor(abs(v) + 0.5), v)


def r4(v: Optional[float]) -> Optional[float]:
    return None if v is None else jround(v * 10000) / 10000


def kmid(a: float, b: Optional[float]) -> float:
    return (a + b) / 2 if (b is not None and b > 0) else a


def trailing_h(history: Iterable[Dict[str, Any]], before_day: str) -> float:
    """Flat in-play haircut = mean(ask - hit) over graded in-play legs on days before `before_day`."""
    L = [x for x in history if x.get("d") is not None and x["d"] < before_day
         and x.get("lead") is not None and x["lead"] < 0 and x.get("hit") is not None and x.get("a") is not None]
    if len(L) < H_MIN_LEGS:
        return H_DEFAULT
    h = sum(x["a"] - x["hit"] for x in L) / len(L)
    return min(max(h, H_CLIP[0]), H_CLIP[1])


def gate704(x: Dict[str, Any]) -> Dict[str, Any]:
    """Mirror of gate704 in gate704.jq. Input keys: see fixtures704.jsonl."""
    sp = x.get("sp")
    core = sp in CORE
    pp = x.get("kind") in ("player_prop", "prot_prop")
    ver = x.get("start_source") == VERIFIED_SOURCE
    # espn_start: ESPN scheduled start (CLA-700: Odds API commence runs ~10 min after the ESPN NBA tip,
    # so the trusted clock is min(ESPN, Odds API)). Optional; absent in fixtures and in the pool replay.
    C = [v for v in ([x.get("start_utc")] if ver else []) + [x.get("game_oc"), x.get("hist_min_start"), x.get("espn_start")]
         if v is not None]
    sv = len(C) > 0
    if sv:
        se = min(C)
    elif x.get("start_utc") is not None:
        se = x["start_utc"] - FALLBACK_SHIFT_S
    else:
        se = None
    ip = (x["now"] >= se) if se is not None else None
    m = kmid(x["a"], x.get("b"))
    am, ats = x.get("anchor_mid"), x.get("anchor_ts")
    av = (am is not None and ats is not None and se is not None and se > ats and ANCHOR_MAX_AGE_S >= (se - ats))
    ch = jround((x["a"] - am) * 100) if (ip is True and av) else None
    if ip is True:
        pf = min(m, am) if av else (m - x["h"])
    else:
        pf = m
    mode = x.get("mode")
    if not core:
        act = ("BLOCK", "SCOPE_SPORT")
    elif sp == "ncaab" and mode != "shadow":
        act = ("BLOCK", "SCOPE_NCAAB_LIVE")
    elif pp and x.get("s") == "yes" and not x.get("prot"):
        act = ("BLOCK", "YES_PROP_NOT_PROT")
    elif se is None:
        act = ("BLOCK", "START_UNKNOWN")
    elif mode != "shadow" and not sv:
        act = ("BLOCK", "START_UNVERIFIED")
    elif mode != "shadow" and ip:
        act = ("BLOCK", "PREGAME_ONLY")
    elif ip and (((x.get("posted") or 0) >= POSTED_CAP) or ((x.get("same_game_n") or 0) > 0)):
        act = ("BLOCK", "INPLAY_TICKET_SHAPE")
    elif x["floor"] > pf:
        act = ("BLOCK", "BELOW_FLOOR")
    else:
        act = ("PASS", None)
    b = x.get("b")
    flags: List[str] = []
    if (not sv) and se is not None:
        flags.append("START_FALLBACK_MINUS_3H")
    if ip is True and not av:
        flags.append("NO_ANCHOR_FLAT_HAIRCUT")
    if ip is False:
        flags.append("PREGAME_CURRENT_MID")
    if b is None or 0 >= b:
        flags.append("ONE_SIDED_BOOK_ASK_USED")
    tags: List[str] = []
    if ip is True and ch is not None and ch >= CHASE_TAG_C:
        tags.append("in_play_ask_rose")
    if ip is True and ch is not None and CHASE_TAG_C > ch:
        tags.append("in_play_flat_or_fell")
    if ip is True and not av:
        tags.append("in_play_no_anchor")
    if ip is False and am is not None and (x["a"] - am) >= 0.03:
        tags.append("pregame_riser_info_only")
    if not sv:
        tags.append("start_unverified")
    return {
        "schema": SCHEMA, "case": x.get("case"), "mode": mode, "action": act[0], "reason": act[1],
        "start_source": x.get("start_source"), "start_verified": sv, "start_eff_utc": se,
        "start_shift_h": (r4((x["start_utc"] - se) / 3600) if (se is not None and x.get("start_utc") is not None) else None),
        "in_play": ip, "min_in": (r4((x["now"] - se) / 60) if ip is True else None),
        "k_mid": r4(m), "anchor_used": bool(ip is True and av), "chase_c": ch, "p_floor": r4(pf), "p_rank": r4(m),
        "flags": flags, "tags": tags,
    }


def _ep(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    from datetime import datetime, timezone
    return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def asof_pool_inputs(rows: List[Dict[str, Any]], mode: str = "live_ticket", floor: float = 0.85,
                     h: float = H_DEFAULT, lag_s: int = 0):
    """Replay of the jq pool pass: rows are poolsnap704.jsonl records (one per leg per pool build).

    As-of rules (no look-ahead): `game_oc` is the earliest Odds API commence seen for the game in
    this or an earlier build; the anchor is the leg's mid in the latest EARLIER build taken before
    that commence. Yields (row, gate output)."""
    by_gu: Dict[float, List[Dict[str, Any]]] = {}
    for r in rows:
        by_gu.setdefault(r["gu"], []).append(r)
    OC: Dict[str, float] = {}
    AN: Dict[str, tuple] = {}
    for gu in sorted(by_gu):
        G = by_gu[gu]
        for r in G:
            if r.get("ss") == VERIFIED_SOURCE and r.get("su") is not None:
                OC[r["gk"]] = min(OC.get(r["gk"], r["su"]), r["su"])
        for r in G:
            key = r["tk"] + ":" + r["s"]
            an = AN.get(key)
            x = {"mode": mode, "now": r["gu"] + lag_s, "sp": (r.get("sp") or "").lower(), "s": r["s"],
                 "kind": r.get("kind"), "prot": r.get("prot"), "start_utc": r.get("su"),
                 "start_source": r.get("ss"), "game_oc": OC.get(r["gk"]), "hist_min_start": None,
                 "a": r["a"], "b": r.get("b"), "anchor_mid": an[1] if an else None,
                 "anchor_ts": an[0] if an else None, "floor": floor, "h": h, "posted": None, "same_game_n": 0}
            yield r, gate704(x)
        for r in G:
            if OC.get(r["gk"]) is not None and OC[r["gk"]] > r["gu"] and r.get("a") is not None:
                AN[r["tk"] + ":" + r["s"]] = (r["gu"], kmid(r["a"], r.get("b")))


def to_shadow_row(leg: Dict[str, Any], out: Dict[str, Any], cla671_row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Merge into the CLA-671 shadow row (schema cla671.live_sharp_gate.v1) under key `cla704`.
    The stricter action wins: BLOCK > HOLD > REQUOTE > REPRICE > PASS."""
    rank = {"BLOCK": 4, "HOLD": 3, "REQUOTE": 2, "REPRICE": 1, "PASS": 0}
    base = dict(cla671_row or {})
    base["cla704"] = {k: out[k] for k in ("action", "reason", "start_source", "start_verified", "start_eff_utc",
                                          "start_shift_h", "in_play", "min_in", "anchor_used", "chase_c",
                                          "p_floor", "p_rank", "flags", "tags")}
    a671 = base.get("action", "PASS")
    base["action_combined"] = a671 if rank.get(a671, 0) >= rank[out["action"]] else out["action"]
    base["ticker"] = base.get("ticker", leg.get("tk") or leg.get("ticker"))
    base["result"] = base.get("result")      # filled by the grader after settlement
    return base

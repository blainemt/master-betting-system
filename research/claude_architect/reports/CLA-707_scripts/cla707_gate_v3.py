#!/usr/bin/env python3
"""CLA-707 gate v3: consolidated live/sharp leg gate, ticket feasibility, vig share and Dabble-16 shadow.

Research prototype only. Pure functions; no network, no database, no order or RFQ path.
It reads pool JSON or the CLA-673 pool_join extract from disk and writes shadow JSONL.

Merges, in one place:
  CLA-648 L0-L5 (gap_live.v1), CLA-673 D1-D3 (verified clock, anchor window, re-quote/switch),
  CLA-696 D5 (null quote block) and D6 (one game-line unit per game),
  and adds CLA-707 features: rho (vig share of the posted log-multiple), ticket ev_at_posted,
  rung feasibility against the placer's posted targets, and a Dabble-16 accuracy-first list.

Usage:
  python3 -I cla707_gate_v3.py --selftest
  python3 -I cla707_gate_v3.py --pool /workspace/master-betting/data/prewarm_pool/latest_pool.json --out /tmp/v3.jsonl
  python3 -I cla707_gate_v3.py --replay-join ../CLA-673_scripts/pool_join.jsonl --out /tmp/v3_replay.jsonl

Status: NOT EXECUTED in the CLA-707 run (python3 needed approval in the architect runner).
All numbers in the report come from the equivalent inline jq (README.md, programs J1-J6).
The self-test's expected actions are the jq results on real pool rows.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA_LEG = "cla707.gap_live.v3"
SCHEMA_TICKET = "cla707.ticket_audit.v1"
SCHEMA_DABBLE = "cla707.dabble16.v1"

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAF", "MLB", "NCAAB")
LIVE_EXCLUDED = ("NCAAB",)  # standing order: no CBB/NCAAB legs on live tickets
GAME_LINE_NO = ("spread_no", "tail_total_no", "game_total_no", "team_total_no")
PROP_YES_UNPROT = ("prop_yes", "player_yes_floor", "standard_yes_prop")  # never pooled today
PROP_NO = ("prop_no_ceiling", "player_no_ceiling")

PROT_MIN_ASK = 0.96
MAX_WIDTH = 0.0401          # 4c, with float slack (CLA-699 5c float trap)
MIN_BID = 0.30
CORE_MIN_MID = 0.90
BOOSTER_MIN_MID = 0.85
INPLAY_MIN = 2.0
WINDOW_LATE = 60.0
WINDOW_EARLY = 720.0
KALSHI_SHIFT_MIN = 180.0
MAX_ANCHOR_REQUOTES = 2
RHO_EFFICIENT = 0.15         # shadow tie-break threshold (report section 3.4)

# fast_parlay_placer.py DEFAULT_POSTED_TARGETS; other rungs use rung * 2.2 (build_ladder)
POSTED_TARGETS = {50.0: 110.0, 100.0: 220.0, 250.0: 650.0, 500.0: 1600.0, 1000.0: 2200.0}
LATE_SLATE_MAX_LEGS = 26
# Descriptive RFQ markup over the ask product, pregame tickets with placement mids (report 3.5):
# mean log(P / prod ask) = 0.450 on 62 tickets. Used only for an estimate, never as a gate.
RFQ_LOG_MARKUP_PREGAME = 0.450


# ----------------------------------------------------------------------------- helpers

def _num(x: Any) -> Optional[float]:
    if x is None or x == "":
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def parse_iso(s: Any) -> Optional[datetime]:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def mid_of(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None or bid is None:
        return None
    return (ask + bid) / 2.0


def rho_of(ask: Optional[float], mid: Optional[float]) -> Optional[float]:
    """Vig share of the posted log-multiple: ln(ask/mid) / ln(1/ask).

    0 = the posted multiple is all fair odds; 1 = the leg's posted multiple equals the EV it costs.
    Defined only for 0 < mid <= ask < 1.
    """
    if ask is None or mid is None or not (0.0 < mid <= ask < 1.0):
        return None
    return math.log(ask / mid) / -math.log(ask)


def player_token(ticker: str) -> str:
    parts = str(ticker).split("-")
    return parts[2] if len(parts) >= 3 else str(ticker)


def indep_unit(leg: Mapping[str, Any]) -> str:
    """CLA-696 D6: a game-line leg's unit is its game; a prop's unit is game + player."""
    gk = str(leg.get("game_key") or "")
    if leg.get("prot") or str(leg.get("leg_type", "")).startswith("prot"):
        return gk + "|" + player_token(str(leg.get("ticker", "")))
    return gk + "|GL"


def build_window(m: Optional[float]) -> Optional[str]:
    if m is None:
        return None
    if m < INPLAY_MIN:
        return "in_play"
    if m < WINDOW_LATE:
        return "late"
    if m <= WINDOW_EARLY:
        return "preferred"
    return "too_early"


# ----------------------------------------------------------------------------- clock (CLA-673 D1)

def verified_start(leg: Mapping[str, Any]) -> tuple:
    """Return (start_utc, source, shifted). Kalshi occurrence times are 3 h late (CLA-649)."""
    src = str(leg.get("start_source") or "")
    st = parse_iso(leg.get("sharp_commence_utc")) or (parse_iso(leg.get("start_utc")) if src == "odds_api_commence" else None)
    if st is not None:
        return st, "odds_api_commence", False
    espn = parse_iso(leg.get("espn_scheduled_utc"))
    if espn is not None:
        plus = 10 if str(leg.get("sport", "")).upper() == "NBA" else 0
        return espn + timedelta(minutes=plus), "espn_scheduled_plus_%d" % plus, False
    occ = parse_iso(leg.get("occurrence_utc") or leg.get("start_utc"))
    if occ is not None and src.startswith("kalshi_occurrence"):
        return occ - timedelta(minutes=KALSHI_SHIFT_MIN), "kalshi_occurrence_minus_180", True
    return None, None, False


def pool_says_live(leg: Mapping[str, Any]) -> bool:
    ph = str(leg.get("phase") or leg.get("pool_phase") or "").lower()
    return bool(leg.get("live")) or bool(leg.get("is_live")) or ph in ("live", "inplay", "in_play")


# ----------------------------------------------------------------------------- leg gate

def leg_action(leg: Mapping[str, Any], vmin: Optional[float], anchor_requotes: int = 0) -> str:
    """First match wins. Same order as the jq program J1 in README.md."""
    sport = str(leg.get("sport", "")).upper()
    lt = str(leg.get("leg_type", ""))
    ask, bid = _num(leg.get("ask")), _num(leg.get("bid"))
    if sport not in CORE_SPORTS:
        return "BLOCK_SPORT"
    if sport in LIVE_EXCLUDED:
        return "BLOCK_NCAAB"
    if ask is None or bid is None:
        return "BLOCK_NO_QUOTE"                                   # D5, before any comparison
    if vmin is None:
        return "BLOCK_NO_CLOCK"
    if vmin < INPLAY_MIN or pool_says_live(leg):
        return "BLOCK_INPLAY"                                     # D1
    width = ask - bid
    mid = (ask + bid) / 2.0
    if leg.get("prot"):
        if ask < PROT_MIN_ASK:
            return "BLOCK_PROT_UNDER_96"
        if bid < MIN_BID:
            return "BLOCK_ONE_SIDED"
        if width > MAX_WIDTH:
            return "HOLD_REQUOTE" if anchor_requotes < MAX_ANCHOR_REQUOTES else "SWITCH_PLAYER"   # D3
        return "ANCHOR_OK"
    if lt in PROP_YES_UNPROT or (leg.get("side") == "yes" and leg.get("kind") == "prop"):
        return "BLOCK_UNPROT_YES"
    if lt in PROP_NO:
        return "BLOCK_PROP_NO_CEILING"
    if bid < MIN_BID:
        return "BLOCK_ONE_SIDED"
    if width > MAX_WIDTH:
        return "HOLD_WIDE"
    if mid >= CORE_MIN_MID:
        return "CORE_OK"
    if lt in GAME_LINE_NO and mid >= BOOSTER_MIN_MID:
        return "BOOSTER_OK"
    return "BELOW_FLOOR"


def is_ok(action: str) -> bool:
    return action in ("ANCHOR_OK", "CORE_OK", "BOOSTER_OK")


def shadow_leg(leg: Mapping[str, Any], vmin: Optional[float], src: Optional[str], shifted: bool,
               pool_min: Optional[float] = None, run: Optional[str] = None, anchor_requotes: int = 0) -> dict:
    ask, bid = _num(leg.get("ask")), _num(leg.get("bid"))
    mid = mid_of(ask, bid)
    act = leg_action(leg, vmin, anchor_requotes)
    rho = rho_of(ask, mid)
    return {
        "schema": SCHEMA_LEG, "run": run, "ticker": leg.get("ticker"), "side": leg.get("side", "yes"),
        "sport": leg.get("sport"), "leg_type": leg.get("leg_type"), "prot": bool(leg.get("prot")),
        "ask": ask, "bid": bid, "width": None if mid is None else round(ask - bid, 4), "mid": mid,
        "start_source": src, "start_shifted": shifted, "pool_phase": leg.get("phase") or leg.get("pool_phase"),
        "pool_min_to_start": pool_min, "verified_min_to_start": vmin,
        "clock_disagree_min": None if (pool_min is None or vmin is None) else round(pool_min - vmin, 1),
        "build_window": build_window(vmin), "game_key": leg.get("game_key"), "indep_unit": indep_unit(leg),
        "action": act, "rho": None if rho is None else round(rho, 4),
        "rho_efficient": (rho is not None and rho <= RHO_EFFICIENT),
        "anchor_requotes": anchor_requotes,
    }


# ----------------------------------------------------------------------------- ticket level

def select_units(rows: Sequence[Mapping[str, Any]], mode: str = "multiplier") -> List[dict]:
    """D6: keep one OK leg per independent unit. mode: multiplier (min ask), accuracy (max mid),
    efficiency (min rho). Rows must be shadow legs."""
    best: Dict[str, dict] = {}
    for r in rows:
        if not is_ok(r["action"]):
            continue
        u = r["indep_unit"]
        cur = best.get(u)
        if cur is None:
            best[u] = dict(r)
            continue
        if mode == "accuracy":
            better = r["mid"] > cur["mid"]
        elif mode == "efficiency":
            better = (r["rho"] if r["rho"] is not None else 9.0) < (cur["rho"] if cur["rho"] is not None else 9.0)
        else:
            better = r["ask"] < cur["ask"]
        if better:
            best[u] = dict(r)
    return sorted(best.values(), key=lambda r: (r["indep_unit"], str(r["ticker"])))


def ticket_audit(legs: Sequence[Mapping[str, Any]], *, window_only: bool = True,
                 log_markup: float = RFQ_LOG_MARKUP_PREGAME) -> dict:
    """Audit a candidate ticket built from shadow legs. Reports posted/fair multiples,
    ev_at_posted = prod(mid/ask), an RFQ-fill estimate and which placer rungs are reachable."""
    use = [l for l in legs if (not window_only) or (l.get("build_window") in ("late", "preferred"))]
    ok = [l for l in use if is_ok(l["action"])]
    blocked = [l for l in use if not is_ok(l["action"])]
    units: Dict[str, int] = {}
    for l in ok:
        units[l["indep_unit"]] = units.get(l["indep_unit"], 0) + 1
    dup_units = sorted(u for u, c in units.items() if c > 1)
    log_post = sum(-math.log(l["ask"]) for l in ok)
    log_fair = sum(-math.log(l["mid"]) for l in ok)
    posted, fair = math.exp(log_post), math.exp(log_fair)
    ev_posted = math.exp(log_post - log_fair) if ok else None     # prod(mid/ask)
    fill_est = posted * math.exp(-log_markup) if ok else None
    ev_fill_est = (fill_est / fair) if ok else None
    first_start = min((l["verified_min_to_start"] for l in use if l.get("verified_min_to_start") is not None), default=None)
    n_anchor = sum(1 for l in ok if l["action"] == "ANCHOR_OK")
    if n_anchor:
        anchor_status = "ANCHOR_PRESENT"
    elif first_start is not None and first_start > WINDOW_EARLY:
        anchor_status = "NO_ANCHOR_YET_REBUILD_INSIDE_720"
    else:
        anchor_status = "NO_PROTECTED_ANCHOR_PASSES"
    if blocked:
        verdict = "BLOCK"
    elif dup_units:
        verdict = "BLOCK_DUP_UNIT"
    elif not n_anchor:
        verdict = anchor_status
    else:
        verdict = "PASS"
    reach = {("%dX" % r): posted >= t for r, t in sorted(POSTED_TARGETS.items())}
    return {
        "schema": SCHEMA_TICKET, "n_legs": len(use), "n_ok": len(ok), "n_anchor": n_anchor,
        "n_units": len(units), "dup_units": dup_units, "n_blocked": len(blocked),
        "first_block": blocked[0]["action"] if blocked else None,
        "posted_mult": round(posted, 3), "fair_mult_mid": round(fair, 3),
        "ev_at_posted": None if ev_posted is None else round(ev_posted, 4),
        "fill_mult_est": None if fill_est is None else round(fill_est, 3),
        "ev_at_fill_est": None if ev_fill_est is None else round(ev_fill_est, 4),
        "p_win_mid": None if not ok else round(1.0 / fair, 6),
        "exp_miss_ok": round(sum(1 - l["mid"] for l in ok), 4),
        "exp_miss_blocked_at_ask": round(sum(1 - l["ask"] for l in blocked if l.get("ask") is not None), 4),
        "rungs_reachable_posted": reach, "over_late_slate_cap": len(ok) > LATE_SLATE_MAX_LEGS,
        "ticket_anchor_status": anchor_status, "ticket_verdict": verdict,
        "protected_picks_required": True,
    }


def max_compliant_ticket(rows: Sequence[Mapping[str, Any]], mode: str = "multiplier",
                         max_legs: Optional[int] = None) -> dict:
    """Largest fully compliant ticket a run can build: window 2-720 min, OK legs, one per unit."""
    pool = [r for r in rows if r.get("build_window") in ("late", "preferred")]
    sel = select_units(pool, mode)
    if max_legs is not None:
        sel = sorted(sel, key=lambda r: r["ask"])[:max_legs]
    out = ticket_audit(sel)
    out["mode"] = mode
    out["legs"] = [r["ticker"] for r in sel]
    return out


# ----------------------------------------------------------------------------- Dabble 16

def dabble16(rows: Sequence[Mapping[str, Any]], n: int = 16, per_game: int = 1) -> dict:
    """Accuracy-first 16-leg list (Blaine places Dabble himself). One leg per unit and at most
    `per_game` legs per game; highest mid first. Exactly 16 or status SHORT (never fewer legs)."""
    cand = [r for r in rows if is_ok(r["action"]) and r.get("build_window") in ("late", "preferred")]
    cand.sort(key=lambda r: (-r["mid"], r["ask"], str(r["ticker"])))
    used_u, per_g, pick = set(), {}, []
    for r in cand:
        if r["indep_unit"] in used_u or per_g.get(r["game_key"], 0) >= per_game:
            continue
        pick.append(r)
        used_u.add(r["indep_unit"])
        per_g[r["game_key"]] = per_g.get(r["game_key"], 0) + 1
        if len(pick) == n:
            break
    status = "OK_16" if len(pick) == n else "SHORT"
    p_all = math.prod(r["mid"] for r in pick) if pick else None
    return {"schema": SCHEMA_DABBLE, "status": status, "n": len(pick), "legs": [r["ticker"] for r in pick],
            "exp_hits": round(sum(r["mid"] for r in pick), 3), "p_all_mid": None if p_all is None else round(p_all, 5),
            "per_game_cap": per_game, "note": "NHL: finalize after goalie/injury reports (~2:30 PM PT)"}


# ----------------------------------------------------------------------------- readers

def legs_from_pool(path: Path, now: Optional[datetime] = None, run: Optional[str] = None) -> List[dict]:
    doc = json.loads(Path(path).read_text())
    legs = doc.get("legs", doc) if isinstance(doc, dict) else doc
    gen = parse_iso(doc.get("generated_pt") or doc.get("generated")) if isinstance(doc, dict) else None
    now = now or gen or datetime.now(timezone.utc)
    out = []
    for l in legs:
        if isinstance(l, str):
            l = {"ticker": l}
        leg = dict(l)
        leg.setdefault("ask", l.get("side_ask"))
        leg.setdefault("bid", l.get("side_bid"))
        leg.setdefault("prot", bool(l.get("protected")) or "PROT" in str(l.get("series", "")))
        st, src, shifted = verified_start(leg)
        vmin = None if st is None else (st - now).total_seconds() / 60.0
        pool_st = parse_iso(l.get("start_utc"))
        pool_min = None if pool_st is None else round((pool_st - now).total_seconds() / 60.0, 1)
        out.append(shadow_leg(leg, None if vmin is None else round(vmin, 1), src, shifted, pool_min, run))
    return out


def legs_from_pool_join(path: Path) -> List[dict]:
    """CLA-673 pool_join.jsonl rows: verified clock m0 and source src are already joined."""
    out = []
    with open(path) as fh:
        for line in fh:
            j = json.loads(line)
            leg = {"ticker": j["t"], "side": j["sd"], "sport": j["sport"], "leg_type": j["lt"], "prot": j["prot"],
                   "ask": j["ask"], "bid": j["bid"], "phase": j["ph"], "game_key": j["gk"]}
            out.append(shadow_leg(leg, j.get("m0"), j.get("src"), j.get("src") == "kalshi_occurrence_minus_180",
                                  j.get("pm"), j.get("run")))
    return out


# ----------------------------------------------------------------------------- self-test

GOLDEN = [  # real pool rows; expected action = jq program J1 output
    ({"ticker": "KXNBAREBPROT-26DEC27OKCHOU-HOUASENGUN28-4", "sport": "NBA", "leg_type": "prot_yes_floor", "prot": True,
      "ask": 0.96, "bid": 0.93, "phase": "pregame", "game_key": "26DEC27OKCHOU"}, 916.4, "ANCHOR_OK"),
    ({"ticker": "KXNBAGAME-26DEC27OKCHOU-HOU", "sport": "NBA", "leg_type": "moneyline_yes", "prot": False,
      "ask": 0.88, "bid": 0.87, "phase": "pregame", "game_key": "26DEC27OKCHOU"}, 1041.0, "BELOW_FLOOR"),
    ({"ticker": "KXNBASTOCKPROT-26DEC26DETCHI-DETATHOMPSON9-2", "sport": "NBA", "leg_type": "prot_yes_floor", "prot": True,
      "ask": 0.99, "bid": 0.98, "phase": "pregame", "game_key": "26DEC26DETCHI"}, -129.1, "BLOCK_INPLAY"),
    ({"ticker": "KXNBAREBPROT-26DEC26MEMLAC-LACBINGRAM7-2", "sport": "NBA", "leg_type": "prot_yes_floor", "prot": True,
      "ask": 0.95, "bid": 0.90, "phase": "pregame", "game_key": "26DEC26MEMLAC"}, 20.9, "BLOCK_PROT_UNDER_96"),
    ({"ticker": "KXNHLSPREAD-26DEC27BOSNJ-BOS3", "side": "no", "sport": "NHL", "leg_type": "spread_no", "prot": False,
      "ask": 0.90, "bid": 0.87, "phase": "pregame", "game_key": "26DEC27BOSNJ"}, 1241.0, "BOOSTER_OK"),
    ({"ticker": "KXNFLTEAMTOTAL-26DEC27CARPIT-CAR4", "sport": "NFL", "leg_type": "team_total_yes", "prot": False,
      "ask": 0.99, "bid": 0.97, "phase": "pregame", "game_key": "26DEC27CARPIT"}, 881.0, "CORE_OK"),
    ({"ticker": "KXNBAREBPROT-26DEC26MEMLAC-LACAGORDON32-2", "sport": "NBA", "leg_type": "prot_yes_floor", "prot": True,
      "ask": 0.97, "bid": 0.92, "phase": "pregame", "game_key": "26DEC26MEMLAC"}, 20.9, "HOLD_REQUOTE"),
    ({"ticker": "KXNBATEAMTOTAL-26DEC27PHILAC-LAC88", "sport": "NBA", "leg_type": "team_total_yes", "prot": False,
      "ask": 0.99, "bid": 0.93, "phase": "pregame", "game_key": "26DEC27PHILAC"}, 1371.0, "HOLD_WIDE"),
]

# J1 action counts on all 24,577 pool_join rows (report 3.1)
REPLAY_COUNTS = {"ANCHOR_OK": 931, "BELOW_FLOOR": 918, "BLOCK_INPLAY": 2672, "BLOCK_PROT_UNDER_96": 13234,
                 "BOOSTER_OK": 645, "CORE_OK": 4387, "HOLD_REQUOTE": 623, "HOLD_WIDE": 1167}


def _mk(t, act, ask, bid, gk, prot=False, vmin=300.0):
    leg = {"ticker": t, "sport": "NBA", "leg_type": "prot_yes_floor" if prot else "spread_no", "prot": prot,
           "ask": ask, "bid": bid, "phase": "pregame", "game_key": gk}
    r = shadow_leg(leg, vmin, "odds_api_commence", False)
    assert r["action"] == act, (t, r["action"], act)
    return r


def selftest(join_path: Optional[Path] = None) -> int:
    fails = 0
    for leg, vmin, want in GOLDEN:
        got = leg_action(leg, vmin)
        if got != want:
            print("FAIL golden", leg["ticker"], got, want)
            fails += 1
    # D5: null quote never compared
    if leg_action({"sport": "NBA", "prot": True, "ask": None, "bid": 0.9}, 300) != "BLOCK_NO_QUOTE":
        print("FAIL D5"); fails += 1
    # sport scope and NCAAB
    if leg_action({"sport": "EPL", "ask": 0.95, "bid": 0.94}, 300) != "BLOCK_SPORT":
        print("FAIL sport"); fails += 1
    if leg_action({"sport": "NCAAB", "ask": 0.95, "bid": 0.94}, 300) != "BLOCK_NCAAB":
        print("FAIL ncaab"); fails += 1
    # pool live key alias wins over a positive clock
    if leg_action({"sport": "NBA", "prot": True, "ask": 0.97, "bid": 0.96, "is_live": True}, 300) != "BLOCK_INPLAY":
        print("FAIL live alias"); fails += 1
    # D3: wide anchor after two re-quotes -> SWITCH_PLAYER
    if leg_action({"sport": "NBA", "prot": True, "ask": 0.97, "bid": 0.90}, 300, anchor_requotes=2) != "SWITCH_PLAYER":
        print("FAIL D3"); fails += 1
    # Kalshi fallback shifted by -180 min
    st, src, sh = verified_start({"start_source": "kalshi_occurrence_datetime(unreliable)", "start_utc": "2026-12-29T06:30:00+00:00"})
    if not (sh and src == "kalshi_occurrence_minus_180" and st == parse_iso("2026-12-29T03:30:00+00:00")):
        print("FAIL kalshi shift"); fails += 1
    # rho math: ask 0.97 bid 0.96 -> ln(0.97/0.965)/ln(1/0.97) = 0.1696
    if abs(rho_of(0.97, 0.965) - 0.1696) > 5e-4:
        print("FAIL rho", rho_of(0.97, 0.965)); fails += 1
    if rho_of(0.99, None) is not None or rho_of(1.0, 0.99) is not None:
        print("FAIL rho domain"); fails += 1
    # ticket audit: two anchors in one game, one game-line unit each in two games
    a1 = _mk("KXNBAPTSPROT-26DEC28AAABBB-AAAP1-20", "ANCHOR_OK", 0.97, 0.95, "26DEC28AAABBB", prot=True)
    a2 = _mk("KXNBAPTSPROT-26DEC28AAABBB-BBBP2-10", "ANCHOR_OK", 0.96, 0.95, "26DEC28AAABBB", prot=True)
    g1 = _mk("KXNBASPREAD-26DEC28AAABBB-AAA12", "CORE_OK", 0.93, 0.92, "26DEC28AAABBB")
    g2 = _mk("KXNBASPREAD-26DEC28CCCDDD-CCC12", "BOOSTER_OK", 0.89, 0.88, "26DEC28CCCDDD")
    t = ticket_audit([a1, a2, g1, g2])
    want_post = 1 / (0.97 * 0.96 * 0.93 * 0.89)
    if not (t["ticket_verdict"] == "PASS" and t["n_units"] == 4 and abs(t["posted_mult"] - want_post) < 1e-3):
        print("FAIL ticket pass", t); fails += 1
    g1b = _mk("KXNBATEAMTOTAL-26DEC28AAABBB-AAA130", "CORE_OK", 0.95, 0.94, "26DEC28AAABBB")
    if ticket_audit([a1, g1, g1b])["ticket_verdict"] != "BLOCK_DUP_UNIT":
        print("FAIL D6 dup unit"); fails += 1
    if select_units([g1, g1b], "accuracy")[0]["ticker"] != g1b["ticker"] or select_units([g1, g1b], "multiplier")[0]["ticker"] != g1["ticker"]:
        print("FAIL select modes"); fails += 1
    early = _mk("KXNBASPREAD-26DEC28EEEFFF-EEE9", "CORE_OK", 0.93, 0.92, "26DEC28EEEFFF", vmin=800.0)
    if ticket_audit([early], window_only=False)["ticket_anchor_status"] != "NO_ANCHOR_YET_REBUILD_INSIDE_720":
        print("FAIL D2 window"); fails += 1
    # rung feasibility: a 4-leg compliant ticket cannot reach the 50X posted target
    if t["rungs_reachable_posted"]["50X"]:
        print("FAIL rung"); fails += 1
    # Dabble: never returns a partial list labelled OK
    d = dabble16([a1, a2, g1, g2])
    if d["status"] != "SHORT" or d["n"] != 2:     # per_game=1 keeps one leg from AAABBB and one from CCCDDD
        print("FAIL dabble", d); fails += 1
    # optional full replay against the jq counts
    if join_path is not None and Path(join_path).exists():
        rows = legs_from_pool_join(Path(join_path))
        counts: Dict[str, int] = {}
        for r in rows:
            counts[r["action"]] = counts.get(r["action"], 0) + 1
        if counts != REPLAY_COUNTS:
            print("FAIL replay counts", counts); fails += 1
    print("PASS" if not fails else "FAILURES: %d" % fails)
    return 1 if fails else 0


# ----------------------------------------------------------------------------- CLI

def write_jsonl(rows: Iterable[Mapping[str, Any]], out: Optional[str]) -> None:
    fh = open(out, "w") if out else sys.stdout
    try:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    finally:
        if out:
            fh.close()


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pool", help="prewarm pool JSON (list or {legs: [...]})")
    ap.add_argument("--replay-join", help="CLA-673 pool_join.jsonl")
    ap.add_argument("--now", help="ISO time to evaluate the clock at (default: pool generated time)")
    ap.add_argument("--out", help="leg shadow JSONL path (default stdout)")
    ap.add_argument("--ticket-out", help="per-run ticket feasibility JSONL path")
    args = ap.parse_args(argv)
    here = Path(__file__).resolve().parent
    if args.selftest:
        return selftest(here.parent / "CLA-673_scripts" / "pool_join.jsonl")
    if args.pool:
        rows = legs_from_pool(Path(args.pool), parse_iso(args.now) if args.now else None, run=Path(args.pool).stem)
    elif args.replay_join:
        rows = legs_from_pool_join(Path(args.replay_join))
    else:
        ap.error("need --selftest, --pool or --replay-join")
        return 2
    write_jsonl(rows, args.out)
    if args.ticket_out:
        by_run: Dict[str, List[dict]] = {}
        for r in rows:
            by_run.setdefault(str(r.get("run")), []).append(r)
        tickets = []
        for run, rr in sorted(by_run.items()):
            for mode in ("multiplier", "accuracy", "efficiency"):
                t = max_compliant_ticket(rr, mode)
                t["run"] = run
                t.pop("legs", None)
                tickets.append(t)
            d = dabble16(rr)
            d["run"] = run
            tickets.append(d)
        write_jsonl(tickets, args.ticket_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

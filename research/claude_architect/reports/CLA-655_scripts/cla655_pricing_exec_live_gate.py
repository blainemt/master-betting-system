#!/usr/bin/env python3
"""CLA-655 shadow prototype: pricing, devig and execution gate x live sharp-book steam,
injury news and in-game state.

RESEARCH / SHADOW ONLY.  NOT EXECUTED in the CLA-655 session (python3 needed approval in the
parallel-worker runner); every number in the report came from the inline jq passes saved
beside this file.  This module never places orders, never sends or accepts RFQs, never opens
any SQLite database, never reads environment variables and never imports live code.  It reads
a pool JSON (list of legs or {"legs": [...]}) plus optional side files and writes one shadow
JSONL row per leg (schema cla655.pricing_exec_live.v1).

Gate order (first failing gate decides; NOT_EVALUATED is never PASS):
  G0 scope        sport in core 6; NCAAB legs flagged EXCLUDED_LIVE (betting exclusion).
  G1 anchor       p_leg = tight Kalshi mid (bid >= 0.30, width <= 0.05).  bid < 0.30 -> ask.
                  width > 0.05 -> NOT_PRICEABLE.  *PROT YES under 0.96 -> BLOCK (standing rule).
  G2 kalshi age   last Kalshi quote age at decision > 15 min -> HOLD_REQUOTE.
  G3 phase        in-play leg: no live quote <= 2 min -> BLOCK_INPLAY_STALE; live ask minus last
                  pregame mid >= 3c -> BLOCK_CUSHION_CHASE; else SHADOW_INPLAY (never boosted).
  G4 kalshi move  p_leg already = current mid (move weight w = 1.0 walk-forward).  No offset.
                  Screened 0.90+ leg whose mid fell >= 2c since screen -> RESCREEN at new mid.
  G5 book steam   needs a per-bookmaker last_update (NOT the poll stamp, NOT cache mtime).
                  Missing -> NOT_EVALUATED.  Devigged sharp move >= 3 win-chance points within
                  15 min against our side and Kalshi mid unmoved (< 1c) -> HOLD_REQUOTE 5 min.
                  Never boosts.
  G6 news         status change for player or a 20+ min teammate in last 30 min -> HOLD_REQUOTE.
                  Player not found in the injury report -> BLOCK_NOT_FOUND.  injury_status None
                  -> NOT_EVALUATED (must not pass silently).
  G7 tail model   in-game tail re-price by a symmetric normal is shadow-only (skew trap,
                  halftime NCAAB NO-ceiling vs YES-floor asymmetry 4.7 pp).  MLB pregame normal
                  tail on NO Over ceilings carries the 0.42-run mean-median gap (CLA-191).
  G8 execution    taker tax per leg = ln(ask/mid); ticket shadow accept rule from CLA-470:
                  fair ticks >= 5 and prod(anchor)/quote >= 0.35.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional

SCHEMA = "cla655.pricing_exec_live.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_ALIASES = {"cbb": "ncaab", "cfb": "ncaaf"}

# Thresholds (all from pre-Dec-27 evidence; see report section 5)
MIN_BID_FOR_MID = 0.30           # CLA-470 empty-book trap
MAX_WIDTH = 0.05                 # CLA-125 / CLA-470; preplacement_gate uses 0.04 OOS
PROT_YES_MIN = 0.96              # standing *PROT YES floor (CLA-276 / CLA-296)
KALSHI_MAX_AGE_MIN = 15          # re-quote at placement (CLA-645, CLA-607 >2h stale -2..-3.5 pp)
INPLAY_MAX_QUOTE_AGE_MIN = 2
CUSHION_CHASE_C = 0.03           # CLA-655 P4: live ask +7.6c over last pregame mid, -10.4 pp
RESCREEN_FALL_C = 0.02           # CLA-645 screened-90 legs falling 2c+: 87.7 vs 93.2 ask
BOOK_STEAM_PTS = 0.03            # win-chance points (gap-audit item 8)
BOOK_STEAM_WINDOW_MIN = 15
KALSHI_UNMOVED_C = 0.01
NEWS_WINDOW_MIN = 30
ACCEPT_MIN_FAIR_TICKS = 5        # CLA-470 shadow accept rule
ACCEPT_MIN_RATIO = 0.35


def _f(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _ts(x: Any) -> Optional[datetime]:
    if x in (None, ""):
        return None
    if isinstance(x, (int, float)):
        return datetime.fromtimestamp(float(x), tz=timezone.utc)
    s = str(x).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _minutes(a: Optional[datetime], b: Optional[datetime]) -> Optional[float]:
    if a is None or b is None:
        return None
    return (a - b).total_seconds() / 60.0


@dataclass
class GateRow:
    schema: str
    ticker: str
    side: str
    sport: Optional[str]
    klass: str
    decided_at: str
    phase: str
    bid: Optional[float]
    ask: Optional[float]
    width: Optional[float]
    p_leg: Optional[float]
    anchor: str
    taker_tax_log: Optional[float]
    kalshi_age_min: Optional[float]
    mid_screen: Optional[float]
    mid_move_since_screen: Optional[float]
    book_move_pts: Optional[float]
    book_last_update_age_min: Optional[float]
    news_age_min: Optional[float]
    gates: Dict[str, str] = field(default_factory=dict)
    action: str = "PASS"
    reasons: List[str] = field(default_factory=list)
    boost: float = 0.0               # always 0.0: no gate in this spec boosts p


def leg_class(leg: Mapping[str, Any]) -> str:
    t = str(leg.get("ticker", "")).upper()
    side = str(leg.get("side", "yes")).lower()
    lt = str(leg.get("leg_type") or "")
    if "PROT" in t.split("-")[0] or t.split("-")[0].endswith("PROT"):
        return "prot_yes" if side == "yes" else "prot_no"
    if lt.startswith("tail_total") or "TOTAL" in t.split("-")[0]:
        return "tail_total_" + side
    if any(k in t for k in ("SPREAD", "GAME")):
        return "game_line_" + side
    return "prop_" + side


def is_inplay(leg: Mapping[str, Any], now: datetime) -> bool:
    flags = (leg.get("is_live"), leg.get("live"))
    if any(bool(f) for f in flags) or str(leg.get("phase", "")).lower() == "live":
        return True                      # CLA-650: pool phase key and gate is_live disagree
    st = _ts(leg.get("start_utc") or leg.get("start") or leg.get("tip"))
    return st is not None and now >= st


def evaluate_leg(leg: Mapping[str, Any], now: datetime, side_info: Mapping[str, Any]) -> GateRow:
    sport = str(leg.get("sport") or "").lower() or None
    sport = SPORT_ALIASES.get(sport, sport) if sport else None
    side = str(leg.get("side", "yes")).lower()
    bid = _f(leg.get("side_bid", leg.get("bid")))
    ask = _f(leg.get("side_ask", leg.get("ask")))
    width = (ask - bid) if (ask is not None and bid is not None) else None
    klass = leg_class(leg)
    row = GateRow(schema=SCHEMA, ticker=str(leg.get("ticker")), side=side, sport=sport,
                  klass=klass, decided_at=now.isoformat(), phase="pregame", bid=bid, ask=ask,
                  width=width, p_leg=None, anchor="none", taker_tax_log=None,
                  kalshi_age_min=None, mid_screen=_f(leg.get("mid_screen")),
                  mid_move_since_screen=None, book_move_pts=None,
                  book_last_update_age_min=None, news_age_min=None)

    def decide(gate: str, status: str, action: Optional[str] = None, why: Optional[str] = None):
        row.gates[gate] = status
        if action and row.action == "PASS":
            row.action = action
        if why:
            row.reasons.append(f"{gate}:{why}")

    # G0 scope
    if sport not in CORE6:
        decide("G0_scope", "FAIL", "BLOCK_SCOPE", f"sport={sport}")
    elif sport == "ncaab":
        decide("G0_scope", "FLAG", "EXCLUDED_LIVE", "ncaab excluded from live tickets")
    else:
        decide("G0_scope", "PASS")

    # G1 anchor
    if ask is None:
        decide("G1_anchor", "NOT_EVALUATED", "BLOCK_NO_QUOTE", "no ask")
    elif bid is None or bid < MIN_BID_FOR_MID:
        row.p_leg, row.anchor = ask, "ask_empty_book"
        decide("G1_anchor", "FLAG", None, "bid<0.30 so anchor=ask")
    elif width is not None and width > MAX_WIDTH + 1e-9:
        decide("G1_anchor", "FAIL", "NOT_PRICEABLE", f"width={width:.3f}")
    else:
        row.p_leg, row.anchor = 0.5 * (bid + ask), "tight_mid"
        row.taker_tax_log = math.log(ask / row.p_leg) if row.p_leg else None
        decide("G1_anchor", "PASS")
    if klass == "prot_yes" and ask is not None and ask < PROT_YES_MIN:
        decide("G1_prot", "FAIL", "BLOCK_PROT_UNDER_96", f"ask={ask:.2f}")

    # G2 Kalshi quote age
    qts = _ts(leg.get("quote_ts") or leg.get("kalshi_quote_ts"))
    row.kalshi_age_min = _minutes(now, qts)
    if row.kalshi_age_min is None:
        decide("G2_kalshi_age", "NOT_EVALUATED", "HOLD_REQUOTE", "no quote timestamp")
    elif row.kalshi_age_min > KALSHI_MAX_AGE_MIN:
        decide("G2_kalshi_age", "FAIL", "HOLD_REQUOTE", f"age={row.kalshi_age_min:.0f}m")
    else:
        decide("G2_kalshi_age", "PASS")

    # G3 phase
    if is_inplay(leg, now):
        row.phase = "inplay"
        live_age = row.kalshi_age_min
        pre_mid = _f(leg.get("last_pregame_mid"))
        if live_age is None or live_age > INPLAY_MAX_QUOTE_AGE_MIN:
            decide("G3_phase", "FAIL", "BLOCK_INPLAY_STALE", "no live quote <=2m")
        elif pre_mid is not None and ask is not None and ask - pre_mid >= CUSHION_CHASE_C:
            decide("G3_phase", "FAIL", "BLOCK_CUSHION_CHASE", f"ask-pregame_mid={ask - pre_mid:.3f}")
        else:
            decide("G3_phase", "FLAG", "SHADOW_INPLAY", "in-play legs ~85% whatever the ask")
    else:
        decide("G3_phase", "PASS")

    # G4 Kalshi own move (no offset; re-screen at new mid)
    if row.mid_screen is not None and row.p_leg is not None:
        row.mid_move_since_screen = row.p_leg - row.mid_screen
        if row.mid_screen >= 0.90 and row.mid_move_since_screen <= -RESCREEN_FALL_C:
            decide("G4_kalshi_move", "FLAG", "RESCREEN", f"fell {row.mid_move_since_screen:+.3f}")
        else:
            decide("G4_kalshi_move", "PASS")
    else:
        decide("G4_kalshi_move", "NOT_EVALUATED")

    # G5 book steam (Odds API)
    book = side_info.get("book", {}).get(row.ticker) if side_info else None
    if not book or _ts(book.get("bookmaker_last_update")) is None:
        decide("G5_book_steam", "NOT_EVALUATED", None, "no per-book last_update")
    else:
        row.book_last_update_age_min = _minutes(now, _ts(book.get("bookmaker_last_update")))
        p_now, p_prev = _f(book.get("devig_p_now")), _f(book.get("devig_p_15m_ago"))
        k_prev = _f(book.get("kalshi_mid_15m_ago"))
        if p_now is None or p_prev is None:
            decide("G5_book_steam", "NOT_EVALUATED")
        else:
            row.book_move_pts = p_now - p_prev
            kalshi_unmoved = (k_prev is not None and row.p_leg is not None
                              and abs(row.p_leg - k_prev) < KALSHI_UNMOVED_C)
            if row.book_move_pts <= -BOOK_STEAM_PTS and kalshi_unmoved:
                decide("G5_book_steam", "FAIL", "HOLD_REQUOTE", f"book {row.book_move_pts:+.3f}, kalshi flat")
            else:
                decide("G5_book_steam", "PASS")

    # G6 news
    news = side_info.get("news", {}).get(row.ticker) if side_info else None
    inj = leg.get("injury_status", "MISSING")
    if leg.get("player") and inj is None:
        decide("G6_news", "NOT_EVALUATED", "BLOCK_NOT_FOUND", "injury_status None (CLA-650)")
    elif news:
        row.news_age_min = _minutes(now, _ts(news.get("last_status_change_ts")))
        if row.news_age_min is not None and row.news_age_min <= NEWS_WINDOW_MIN:
            decide("G6_news", "FAIL", "HOLD_REQUOTE", f"status change {row.news_age_min:.0f}m ago")
        else:
            decide("G6_news", "PASS")
    else:
        decide("G6_news", "NOT_EVALUATED")

    # G7 tail model (shadow-only flag)
    if row.phase == "inplay" and klass.startswith("tail_total"):
        decide("G7_tail_model", "FLAG", None, "no symmetric-normal in-game re-price; use live mid")
    if sport == "mlb" and klass == "tail_total_no" and leg.get("prob_source") in ("sharp", "model+sharp"):
        decide("G7_tail_model", "FLAG", None, "normal_tail_under mean=median; ~-2.3 pp on MLB ceilings")
    return row


def ticket_accept(rows: Iterable[GateRow], quote_multiple: Optional[float]) -> Dict[str, Any]:
    """CLA-470 shadow accept rule, evaluated on the anchors that survived the gates."""
    ps = [r.p_leg for r in rows if r.p_leg]
    if not ps or not quote_multiple:
        return {"accept": "NOT_EVALUATED"}
    fair = 1.0 / math.prod(ps)
    ticks = math.log(fair) / math.log(1.10)       # ticks of 10% (CLA-394 grid)
    ratio = quote_multiple / fair
    ok = ticks >= ACCEPT_MIN_FAIR_TICKS and ratio >= ACCEPT_MIN_RATIO
    return {"accept": "PASS" if ok else "FLAG", "fair_multiple": round(fair, 2),
            "fair_ticks": round(ticks, 2), "quote_over_fair": round(ratio, 3),
            "sum_taker_tax_log": round(sum(r.taker_tax_log or 0.0 for r in rows), 4)}


def dabble16(rows: List[GateRow]) -> Dict[str, Any]:
    """Exactly 16 legs: rank PASS legs by p_leg (current mid), one leg per player."""
    ok = [r for r in rows if r.action == "PASS" and r.p_leg is not None]
    ok.sort(key=lambda r: r.p_leg, reverse=True)
    seen, pick = set(), []
    for r in ok:
        key = r.ticker.rsplit("-", 1)[0]
        if key in seen:
            continue
        seen.add(key)
        pick.append(r)
        if len(pick) == 16:
            break
    return {"n": len(pick), "complete": len(pick) == 16,
            "expected_hits": round(sum(r.p_leg for r in pick), 2),
            "legs": [r.ticker + ":" + r.side for r in pick]}


def load_legs(path: str) -> List[Mapping[str, Any]]:
    with open(path) as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("legs", [])
    return [d if isinstance(d, dict) else {"ticker": d, "side": "yes"} for d in data]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pool", required=True)
    ap.add_argument("--side-info", help="JSON {book:{ticker:{...}}, news:{ticker:{...}}}")
    ap.add_argument("--now", help="ISO time; default now (UTC)")
    ap.add_argument("--quote-multiple", type=float)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    now = _ts(a.now) if a.now else datetime.now(timezone.utc)
    side = json.load(open(a.side_info)) if a.side_info else {}
    rows = [evaluate_leg(l, now, side) for l in load_legs(a.pool)]
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(asdict(r), sort_keys=True) + "\n")
        fh.write(json.dumps({"schema": SCHEMA + ".summary",
                             "ticket": ticket_accept([r for r in rows if r.action == "PASS"], a.quote_multiple),
                             "dabble16": dabble16(rows)}) + "\n")
    print(f"wrote {len(rows)} shadow rows to {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

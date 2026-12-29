#!/usr/bin/env python3
"""CLA-672 source-status gate v2 (shadow only; research prototype).

Corrects the CLA-646 prototype (`CLA-646_scripts/cla646_source_status.py`). NOT EXECUTED: python3 needs
approval in the parallel-worker shell. Before any use run:  python3 cla672_source_status_v2.py --selftest

Changes vs v1 (defect ids from the CLA-672 report, section 4):
  D1  G0 compliance gate added (non-*PROT YES player prop, ticket protected_picks false, NCAAB on a live
      ticket, Dabble slip not exactly 16 legs).
  D2  G5 now applies to every YES player prop, not only to legs already flagged `protected`.
  D3  Shadow writer passes the pool's generated time as the book-read time, so Q2 no longer fires on
      every leg (v1 returned REQUOTE on 100% of non-blocked pool rows = no signal).
  D4  Availability tier is read from the leg's own `injury_status` when no ESPN snapshot is supplied.
  D5  Start time: prefer Odds API commence time over the Kalshi fallback start (CLA-649: fallback 3 h late).
  D6  Teammate news with no known quote-change time is "unknown", not "unabsorbed".
  D7  NEWS-ABS-1 2c haircut removed: with the in-force quote the absorbed-YES effect is -0.1 pp (CLA-672).
  D8  G7 (sharp steam veto) only for game-line legs (moneyline / spread / game total), where a QUOTED
      book price exists; it can never fire on player props or alt tail totals.
  D9  Dabble path: Kalshi-book gates (G2-G5, Q1-Q2) are skipped when the leg has no Kalshi reference.
This gate never raises a leg probability. p_shadow == mid always.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "cla672.source_status.v2"
ONE_SIDED_BID = 0.30
WIDE_CENTS = 5
PLACER_MAX_SPREAD_C = 8
PROT_YES_MIN_ASK = 0.96
ESPN_MAX_AGE_MIN = 180
SHARP_POLL_MAX_MIN = 5
STEAM_BLOCK_CENTS = 4
ABSORB_FRACTION = 0.5
REQUOTE_CHANGE_AGE_MIN = 90
BOOK_READ_MAX_S = 60
PREGAME_CUTOFF_MIN = 5
QUOTED_SHARP = {"odds_api_h2h", "odds_api_spreads:exact", "odds_api_totals:exact"}
GAME_LINE_TYPES = {"moneyline_yes", "spread_no", "spread_yes", "game_total_no", "game_total_yes"}
TIER_FROM_INJURY_STATUS = {
    "not listed": "NOT_LISTED", "out": "OUT", "doubtful": "DOUBTFUL", "questionable": "Q_FRESH",
    "day-to-day": "Q_FRESH", "probable": "PROBABLE", "active": "ACTIVE_CLEARED",
    "injured reserve": "OUT",
}


def ts(s):
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def mid_anchor(ask, bid):
    if ask is None:
        return None
    return ask if (bid is None or bid < ONE_SIDED_BID) else (ask + bid) / 2.0


def is_player_prop(leg):
    lt, kind = leg.get("leg_type") or "", leg.get("kind") or ""
    return "prop" in kind or lt.startswith("prot_") or "player" in lt


@dataclass
class Status:
    schema: str = SCHEMA
    as_of_utc: str = ""
    path: str = "placer"
    ticket_label: str | None = None
    ticker: str = ""
    side: str = "yes"
    sport: str = ""
    leg_type: str = ""
    player: str | None = None
    protected: bool = False
    prot_compliant: bool | None = None
    ask: float | None = None
    bid: float | None = None
    width_c: int | None = None
    one_sided: bool | None = None
    mid: float | None = None
    book_read_age_s: float | None = None
    quote_change_age_min: float | None = None
    sharp_class: str = "NONE"
    sharp_p: float | None = None
    sharp_cache_age_min: float | None = None
    sharp_poll_age_min: float | None = None
    sharp_steam_c: float | None = None
    kalshi_move_c: float | None = None
    sharp_veto_eligible: bool = False
    start_source: str | None = None
    minutes_to_start: float | None = None
    phase: str = "pregame"
    espn_snapshot_age_min: float | None = None
    player_tier: str = "UNVERIFIED"
    tier_source: str | None = None
    teammate_news: str = "none"           # none / absorbed / unabsorbed / unknown  (telemetry only)
    teammate_news_n: int = 0
    teammate_news_rel: bool | None = None  # news player had Kalshi props in the prior 14 days
    creator_tier: str | None = None        # CLA-609 high / mid / low (telemetry only)
    decision: str = "PASS"
    reasons: list = field(default_factory=list)
    telemetry: list = field(default_factory=list)
    p_shadow: float | None = None
    outcome: str | None = None
    void: bool | None = None
    graded_at_utc: str | None = None


def sharp_class(src):
    if not src:
        return "NONE"
    if src in QUOTED_SHARP:
        return "QUOTED"
    if src.startswith("odds_api_props"):
        return "PROPS_ONE_SIDED"
    if any(m in src for m in ("ml_margin", "derived", "normal_shift")):
        return "DERIVED"
    return "OTHER"


def evaluate(leg, now, *, path="placer", ticket=None, book_read_ts=None, quote_change_ts=None,
             espn=None, teammate_events=(), sharp_poll_age=None, sharp_steam_c=None, kalshi_move_c=None):
    ticket = ticket or {}
    s = Status(as_of_utc=datetime.fromtimestamp(now, timezone.utc).isoformat(), path=path,
               ticket_label=ticket.get("label"), ticker=leg.get("ticker", ""), side=leg.get("side") or "yes",
               sport=(leg.get("sport") or "").upper(), leg_type=leg.get("leg_type") or "",
               player=leg.get("player"), protected=bool(leg.get("protected")),
               creator_tier=leg.get("creator_tier"))
    has_book = leg.get("side_ask") is not None or path != "dabble"
    s.ask, s.bid = leg.get("side_ask"), leg.get("side_bid")
    if s.ask is not None and s.bid is not None:
        s.width_c = int(round((s.ask - s.bid) * 100))
    if s.ask is not None:
        s.one_sided = s.bid is None or s.bid < ONE_SIDED_BID
    s.mid = mid_anchor(s.ask, s.bid)
    if book_read_ts is not None:
        s.book_read_age_s = now - book_read_ts
    if quote_change_ts is not None:
        s.quote_change_age_min = (now - quote_change_ts) / 60

    # D5: prefer the book commence time; the Kalshi fallback start can be 3 h late (CLA-649)
    st = ts(leg.get("sharp_commence_utc"))
    s.start_source = "odds_api" if st is not None else None
    if st is None:
        st = ts(leg.get("start_utc"))
        s.start_source = "kalshi" if st is not None else None
    if st is not None:
        s.minutes_to_start = (st - now) / 60
    s.phase = "live" if (leg.get("phase") == "live" or (s.minutes_to_start is not None and s.minutes_to_start < 0)) else "pregame"

    # availability (D4)
    if espn is not None:
        s.espn_snapshot_age_min, s.player_tier, s.tier_source = espn.get("age_min"), espn.get("tier", "NOT_LISTED"), "espn"
    elif leg.get("injury_status"):
        s.player_tier = TIER_FROM_INJURY_STATUS.get(str(leg["injury_status"]).lower(), "UNVERIFIED")
        s.tier_source = "leg_injury_status"
    fresh = s.espn_snapshot_age_min is not None and s.espn_snapshot_age_min <= ESPN_MAX_AGE_MIN

    ev = list(teammate_events)
    s.teammate_news_n = len(ev)
    if ev:
        e_max = max(e["e"] for e in ev)
        s.teammate_news = "unknown" if quote_change_ts is None else ("absorbed" if quote_change_ts >= e_max else "unabsorbed")
        s.teammate_news_rel = any(bool(e.get("rel")) for e in ev)

    prop = is_player_prop(leg)
    R, T, C, Q = s.reasons, s.telemetry, [], []
    # G0 compliance (D1, D2)
    if prop and s.side == "yes":
        s.prot_compliant = ("PROT" in s.ticker.split("-")[0]) and s.protected and ticket.get("protected_picks", True)
        if path != "dabble" and not s.prot_compliant:
            R.append("G0_YES_PROP_NOT_PROT")
    if path != "dabble" and s.sport == "NCAAB":
        R.append("G0_NCAAB_ON_LIVE_TICKET")
    if path == "dabble" and ticket.get("n_legs") not in (None, 16):
        R.append("G0_DABBLE_NOT_16")
    # G1 phase
    if s.phase == "live" or (s.minutes_to_start is not None and s.minutes_to_start < PREGAME_CUTOFF_MIN):
        R.append("G1_PHASE_STARTED")
    # Kalshi-book gates (D9: skipped for Dabble legs with no Kalshi reference)
    if has_book:
        if s.ask is None:
            R.append("G2_NO_ASK")
        elif s.one_sided:
            R.append("G3_ONE_SIDED_BOOK")
        if s.width_c is not None and s.width_c > PLACER_MAX_SPREAD_C:
            R.append("G4_WIDTH_OVER_PLACER_CAP")
        if prop and s.side == "yes" and s.ask is not None and s.ask < PROT_YES_MIN_ASK:
            R.append("G5_PROT_YES_UNDER_96C")
    if s.player_tier in ("OUT", "DOUBTFUL") and (fresh or s.tier_source == "leg_injury_status"):
        R.append("G6_SWAP_OUT_DOUBTFUL")
    # G7 sharp steam veto: QUOTED book price, fresh poll, pregame, game-line legs only (D8)
    s.sharp_class = sharp_class(leg.get("sharp_source"))
    s.sharp_p, s.sharp_cache_age_min = leg.get("sharp_p"), leg.get("sharp_age_min")
    s.sharp_poll_age_min, s.sharp_steam_c, s.kalshi_move_c = sharp_poll_age, sharp_steam_c, kalshi_move_c
    s.sharp_veto_eligible = (s.sharp_class == "QUOTED" and s.leg_type in GAME_LINE_TYPES and s.phase == "pregame"
                             and sharp_poll_age is not None and sharp_poll_age <= SHARP_POLL_MAX_MIN)
    if s.sharp_veto_eligible and sharp_steam_c is not None and sharp_steam_c <= -STEAM_BLOCK_CENTS:
        if kalshi_move_c is None or kalshi_move_c > ABSORB_FRACTION * sharp_steam_c:
            R.append("G7_UNABSORBED_STEAM_AGAINST")
    # confirm / requote
    if s.player_tier == "Q_FRESH":
        C.append("C1_QUESTIONABLE")
    if s.player_tier in ("OUT", "DOUBTFUL") and not fresh and s.tier_source == "espn":
        C.append("C3_STALE_OUT_RECHECK")
    if prop and s.player_tier == "UNVERIFIED":
        C.append("C2_NO_AVAILABILITY_SOURCE")
    if has_book and s.quote_change_age_min is not None and s.quote_change_age_min > REQUOTE_CHANGE_AGE_MIN \
            and s.width_c is not None and s.width_c > WIDE_CENTS:
        Q.append("Q1_STALE_AND_WIDE")
    if has_book and path != "shadow_pool" and (s.book_read_age_s is None or s.book_read_age_s > BOOK_READ_MAX_S):
        Q.append("Q2_BOOK_NOT_READ_IN_LAST_60S")
    # telemetry only
    if s.sharp_class in ("DERIVED", "PROPS_ONE_SIDED", "OTHER"):
        T.append("T_SHARP_NOT_QUOTED")
    if s.teammate_news != "none":
        T.append("T_TEAMMATE_NEWS_" + s.teammate_news.upper())
    if s.player_tier == "ACTIVE_CLEARED":
        T.append("T_NFL_ACTIVE_LISTED_CLEARED")

    if R:
        s.decision = "SWAP" if set(R) == {"G6_SWAP_OUT_DOUBTFUL"} else "BLOCK"
    elif Q:
        s.decision, s.reasons = "REQUOTE", Q
    elif C:
        s.decision, s.reasons = "CONFIRM", C
    s.p_shadow = s.mid                      # D7: never adjusted
    return s


def run_pool(pool_path, out_path):
    pool = json.loads(Path(pool_path).read_text())
    legs = pool["legs"] if isinstance(pool, dict) else pool
    now = ts(pool.get("generated_pt")) if isinstance(pool, dict) else None
    now = now or datetime.now(timezone.utc).timestamp()
    n = 0
    with open(out_path, "w") as fh:
        for leg in legs:
            if isinstance(leg, dict):
                st = evaluate(leg, now, path="shadow_pool", book_read_ts=now)   # D3: the pool read the book at generation
                fh.write(json.dumps(asdict(st), sort_keys=True) + "\n")
                n += 1
    return n


def _selftest():
    now = ts("2026-12-28T12:00:00Z")
    base = {"ticker": "KXNBAPTSPROT-26DEC28AAABBB-AAAXPLAYER1-10", "side": "yes", "sport": "NBA",
            "leg_type": "prot_yes_floor", "kind": "prot_prop", "protected": True, "side_ask": 0.97,
            "side_bid": 0.95, "start_utc": "2026-12-28T20:00:00Z", "injury_status": "Not listed"}
    ok = lambda leg, **k: evaluate(leg, now, book_read_ts=now - 5, **k)
    assert ok(base).decision == "PASS"
    assert ok({**base, "side_ask": 0.93}).reasons == ["G5_PROT_YES_UNDER_96C"]
    assert "G0_YES_PROP_NOT_PROT" in ok({**base, "ticker": "KXNBAPTS-26DEC28AAABBB-AAAXPLAYER1-10"}).reasons
    assert "G0_YES_PROP_NOT_PROT" in ok(base, ticket={"protected_picks": False}).reasons
    assert ok({**base, "sport": "NCAAB"}).decision == "BLOCK"
    assert ok({**base, "injury_status": "Out"}).decision == "SWAP"
    assert ok(base, espn={"age_min": 400, "tier": "OUT"}).decision == "CONFIRM"
    assert ok({**base, "injury_status": "Questionable"}).decision == "CONFIRM"
    assert ok({**base, "injury_status": None}).reasons == ["C2_NO_AVAILABILITY_SOURCE"]
    assert ok({**base, "start_utc": "2026-12-28T11:00:00Z"}).decision == "BLOCK"
    # D5: Kalshi fallback start says 3 h away, book commence says started
    late = {**base, "start_utc": "2026-12-28T14:00:00Z", "sharp_commence_utc": "2026-12-28T11:30:00Z"}
    assert "G1_PHASE_STARTED" in ok(late).reasons
    assert evaluate(base, now).decision == "REQUOTE"                    # no book read at submission
    assert evaluate(base, now, path="shadow_pool", book_read_ts=now).decision == "PASS"
    ml = {"ticker": "KXNBAGAME-26DEC28AAABBB-AAA", "side": "yes", "sport": "NBA", "leg_type": "moneyline_yes",
          "side_ask": 0.90, "side_bid": 0.89, "start_utc": "2026-12-28T20:00:00Z", "sharp_source": "odds_api_h2h"}
    assert "G7_UNABSORBED_STEAM_AGAINST" in ok(ml, sharp_poll_age=1, sharp_steam_c=-5, kalshi_move_c=-1).reasons
    assert ok(ml, sharp_poll_age=1, sharp_steam_c=-5, kalshi_move_c=-3).decision == "PASS"
    assert ok(ml, sharp_poll_age=9, sharp_steam_c=-9, kalshi_move_c=0).decision == "PASS"   # stale poll: no veto
    pr = ok({**base, "sharp_source": "odds_api_h2h"}, sharp_poll_age=1, sharp_steam_c=-9, kalshi_move_c=0)
    assert pr.decision == "PASS" and not pr.sharp_veto_eligible                            # D8
    tm = ok(base, teammate_events=[{"e": now - 3600, "rel": True}])
    assert tm.teammate_news == "unknown" and tm.p_shadow == tm.mid                         # D6, D7
    dab = evaluate({**base, "side_ask": None, "side_bid": None}, now, path="dabble", ticket={"n_legs": 16})
    assert dab.decision == "PASS", dab                                                     # D9
    assert evaluate({**base, "side_ask": None}, now, path="dabble", ticket={"n_legs": 15}).decision == "BLOCK"
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--out", default="/tmp/cla672_shadow.jsonl")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.pool:
        _selftest()
    else:
        print(run_pool(a.pool, a.out), "legs written (shadow)")

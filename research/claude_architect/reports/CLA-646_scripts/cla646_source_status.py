#!/usr/bin/env python3
"""CLA-646 prototype: per-leg source-status vector and pre-placement gate (SHADOW ONLY).

NOT EXECUTED (python3 is refused in the parallel-worker shell). Research prototype: it reads local JSON
files only, never opens a database, never calls Kalshi or The Odds API, and never places, cancels or
quotes anything. Output is a shadow JSONL file; nothing here feeds a live ticket until Blaine approves.

Usage (shadow):
  python3 cla646_source_status.py --pool data/prewarm_pool/latest_pool.json \
      --odds-cache data/prewarm_pool/odds_cache --odds-history /path/to/odds_snapshots.jsonl \
      --espn-labels research/claude_architect/reports/CLA-300_scripts/espn_labels.jsonl \
      --kalshi-history /path/to/kalshi_quote_changes.jsonl --now-utc 2026-12-28T12:31:00Z \
      --out /tmp/cla646_shadow.jsonl

Schema: cla646.source_status.v1 (see the report, section 6).
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

SCHEMA = "cla646.source_status.v1"

# ---- thresholds (all from the report; change only with a ledger entry) ----
ONE_SIDED_BID = 0.30          # CLA-637: bid < 0.30 -> mid anchor is the ask; no price, news veto
WIDE_CENTS = 5                # CLA-461/637: width > 5c is the only status flag with a WF Brier gain
PLACER_MAX_SPREAD = 0.08      # fast_parlay_placer default --max-spread
PROT_YES_MIN_ASK = 0.96       # CLA-276/296/635: *PROT YES under 96c hit ~6 pp under ask
ESPN_MAX_AGE_MIN = 180        # CLA-300/370: tier only informative with a snapshot under ~180 min
SHARP_POLL_MAX_MIN = 5        # Odds API book poll stamp must be this fresh to act as a veto
SHARP_LINE_DIFF_MAX_MIN = 10  # consecutive snapshots used for steam must be at most this far apart
STEAM_BLOCK_CENTS = 4         # CLA-640: unabsorbed book move >= 4c against the leg blocks
ABSORB_FRACTION = 0.5         # Kalshi mid must have moved >= half the book move to count as absorbed
REQUOTE_CHANGE_AGE_MIN = 90   # CLA-629/638: quote unchanged 90+ min AND wide -> re-fetch book
NEWS_WINDOW_S = 86400         # teammate news window for the absorption class
PREGAME_CUTOFF_MIN = 5        # no pregame-ticket legs within 5 min of scheduled start or after it

QUOTED_SHARP = {"odds_api_h2h", "odds_api_spreads:exact"}
DERIVED_MARKERS = ("ml_margin", "derived_team_total", "normal_shift")


def parse_ts(s) -> float | None:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s).timestamp()
    except ValueError:
        return None


def mid_anchor(ask, bid):
    if ask is None:
        return None
    if bid is None or bid < ONE_SIDED_BID:
        return ask
    return (ask + bid) / 2.0


def sharp_class(sharp_source: str | None) -> str:
    if not sharp_source:
        return "NONE"
    if sharp_source in QUOTED_SHARP:
        return "QUOTED"
    if sharp_source.startswith("odds_api_props"):
        return "PROPS_ONE_SIDED"
    if any(m in sharp_source for m in DERIVED_MARKERS):
        return "DERIVED"
    return "OTHER"


@dataclass
class Status:
    schema: str = SCHEMA
    as_of_utc: str = ""
    ticker: str = ""
    side: str = "yes"
    sport: str = ""
    leg_type: str = ""
    protected: bool = False
    player: str | None = None
    # S1 Kalshi book
    ask: float | None = None
    bid: float | None = None
    width_c: int | None = None
    one_sided: bool = False
    mid: float | None = None
    quote_change_age_min: float | None = None   # time since the quote last CHANGED (tracker semantics)
    book_fetch_age_min: float | None = None     # time since the orderbook was last READ
    # S2 sharp books
    sharp_class: str = "NONE"
    sharp_p: float | None = None
    sharp_cache_age_min: float | None = None    # file mtime age (what the pool calls sharp_age_min)
    sharp_poll_age_min: float | None = None     # now - max(bookmaker last_update) for the event
    sharp_steam_c: float | None = None          # signed book move toward the leg over the last window
    kalshi_move_c: float | None = None          # signed Kalshi mid move over the same window
    steam_unabsorbed_against: bool = False
    sharp_gap_c: float | None = None            # sharp_p - mid, in cents
    sharp_veto_eligible: bool = False
    # S3 availability
    espn_snapshot_age_min: float | None = None
    player_tier: str = "UNVERIFIED"             # OUT/DOUBTFUL/Q_FRESH/Q_OLD/PROBABLE/DTD_OTHER/NOT_LISTED/UNVERIFIED
    teammate_news: str = "none"                 # none / absorbed / unabsorbed
    teammate_news_n: int = 0
    # S4 game state
    minutes_to_start: float | None = None
    phase: str = "pregame"
    # gate result
    decision: str = "PASS"                      # PASS / CONFIRM / REQUOTE / SWAP / BLOCK
    reasons: list = field(default_factory=list)
    telemetry: list = field(default_factory=list)
    p_adj_shadow: float | None = None           # never used live; always <= mid


def kalshi_move_since(history: list[dict], ticker_side: str, t0: float, t1: float) -> float | None:
    """history rows: {l: 'TICKER:side', t: epoch, a: ask, b: bid}. Signed mid move in cents."""
    rows = sorted((r for r in history if r.get("l") == ticker_side and r["t"] <= t1), key=lambda r: r["t"])
    if not rows:
        return None
    before = [r for r in rows if r["t"] <= t0]
    start = before[-1] if before else rows[0]
    m0, m1 = mid_anchor(start["a"], start["b"]), mid_anchor(rows[-1]["a"], rows[-1]["b"])
    if m0 is None or m1 is None:
        return None
    return (m1 - m0) * 100.0


def evaluate(leg: dict, now: float, *, sharp_poll_age=None, sharp_steam_c=None, kalshi_move_c=None,
             espn=None, teammate_events: Iterable[dict] = (), quote_change_ts=None,
             book_fetch_ts=None) -> Status:
    s = Status(as_of_utc=datetime.fromtimestamp(now, timezone.utc).isoformat(), ticker=leg.get("ticker", ""),
               side=leg.get("side") or "yes", sport=leg.get("sport", ""), leg_type=leg.get("leg_type", ""),
               protected=bool(leg.get("protected")), player=leg.get("player"))
    s.ask, s.bid = leg.get("side_ask"), leg.get("side_bid")
    if s.ask is not None and s.bid is not None:
        s.width_c = int(round((s.ask - s.bid) * 100))
    s.one_sided = s.bid is None or s.bid < ONE_SIDED_BID
    s.mid = mid_anchor(s.ask, s.bid)
    if quote_change_ts:
        s.quote_change_age_min = (now - quote_change_ts) / 60
    if book_fetch_ts:
        s.book_fetch_age_min = (now - book_fetch_ts) / 60

    s.sharp_class = sharp_class(leg.get("sharp_source"))
    s.sharp_p = leg.get("sharp_p")
    s.sharp_cache_age_min = leg.get("sharp_age_min")
    s.sharp_poll_age_min = sharp_poll_age
    s.sharp_steam_c, s.kalshi_move_c = sharp_steam_c, kalshi_move_c
    if s.sharp_p is not None and s.mid is not None:
        s.sharp_gap_c = (s.sharp_p - s.mid) * 100

    start = parse_ts(leg.get("start_utc") or leg.get("sharp_commence_utc"))
    if start is not None:
        s.minutes_to_start = (start - now) / 60
    s.phase = "live" if (leg.get("phase") == "live" or (s.minutes_to_start is not None and s.minutes_to_start < 0)) else "pregame"

    # S3 availability
    if espn is not None:
        s.espn_snapshot_age_min = espn.get("age_min")
        s.player_tier = espn.get("tier", "NOT_LISTED")
    ev = list(teammate_events)
    s.teammate_news_n = len(ev)
    if ev:
        e_max = max(e["e"] for e in ev)
        s.teammate_news = "absorbed" if (quote_change_ts is not None and quote_change_ts >= e_max) else "unabsorbed"

    # ---------------- gates (order = precedence) ----------------
    R, T = s.reasons, s.telemetry
    if s.phase == "live" or (s.minutes_to_start is not None and s.minutes_to_start < PREGAME_CUTOFF_MIN):
        R.append("G1_PHASE_STARTED")                       # CLA-635/641: -4 to -5.5 pp vs ask
    if s.ask is None:
        R.append("G2_NO_ASK")
    elif s.one_sided:
        R.append("G3_ONE_SIDED_BOOK")                      # CLA-637: 34-80% hit at a 93-97c anchor
    if s.width_c is not None and s.width_c > PLACER_MAX_SPREAD * 100:
        R.append("G4_WIDTH_OVER_PLACER_CAP")
    if s.protected and s.side == "yes" and s.ask is not None and s.ask < PROT_YES_MIN_ASK:
        R.append("G5_PROT_YES_UNDER_96C")
    fresh_espn = s.espn_snapshot_age_min is not None and s.espn_snapshot_age_min <= ESPN_MAX_AGE_MIN
    if s.player_tier in ("OUT", "DOUBTFUL") and fresh_espn:
        R.append("G6_SWAP_OUT_DOUBTFUL")                   # CLA-370: 63/63 NBA 85%+ legs voided
    if s.sharp_poll_age_min is not None and s.sharp_poll_age_min <= SHARP_POLL_MAX_MIN and s.phase == "pregame":
        s.sharp_veto_eligible = s.sharp_class == "QUOTED"
    if (s.sharp_veto_eligible and s.sharp_steam_c is not None and s.sharp_steam_c <= -STEAM_BLOCK_CENTS):
        absorbed = s.kalshi_move_c is not None and s.kalshi_move_c <= ABSORB_FRACTION * s.sharp_steam_c
        s.steam_unabsorbed_against = not absorbed
        if s.steam_unabsorbed_against:
            R.append("G7_UNABSORBED_STEAM_AGAINST")        # CLA-640: -8.3% EV at c 0.9, z -3.39

    confirm, requote = [], []
    if s.player_tier == "Q_FRESH" and fresh_espn:
        confirm.append("C1_QUESTIONABLE_FRESH")            # CLA-577: confirm, not swap
    if s.player_tier in ("OUT", "DOUBTFUL") and not fresh_espn:
        confirm.append("C3_STALE_OUT_RECHECK")             # a stale OUT is never "cleared"
    if s.player_tier == "UNVERIFIED" and "prop" in (leg.get("kind") or ""):
        confirm.append("C2_NO_AVAILABILITY_SOURCE")
    if s.sport == "NFL" and (leg.get("injury_status") or "") == "Active":
        T.append("T_NFL_ACTIVE_LISTED_CLEARED")            # CLA-370 shadow lead, -5.2 pp (SE 3.4)
    if (s.quote_change_age_min is not None and s.quote_change_age_min > REQUOTE_CHANGE_AGE_MIN
            and s.width_c is not None and s.width_c > WIDE_CENTS):
        requote.append("Q1_STALE_AND_WIDE")
    if s.book_fetch_age_min is None or s.book_fetch_age_min > 1.0:
        requote.append("Q2_BOOK_NOT_READ_IN_LAST_60S")
    if s.sharp_class in ("DERIVED", "PROPS_ONE_SIDED", "OTHER"):
        T.append("T_SHARP_NOT_QUOTED")                     # telemetry only, never a veto
    if s.sharp_cache_age_min is not None and s.sharp_cache_age_min > 60:
        T.append("T_SHARP_CACHE_OVER_60MIN")
    if s.teammate_news == "absorbed":
        T.append("T_TEAMMATE_NEWS_ABSORBED")               # NEWS-ABS-1 shadow: no boost on YES floors
    elif s.teammate_news == "unabsorbed":
        T.append("T_TEAMMATE_NEWS_UNABSORBED")             # null vs mid; telemetry

    if R:
        s.decision = "SWAP" if R == ["G6_SWAP_OUT_DOUBTFUL"] else "BLOCK"
    elif requote:
        s.decision = "REQUOTE"
        s.reasons += requote
    elif confirm:
        s.decision = "CONFIRM"
        s.reasons += confirm

    # shadow probability: the mid, never raised; NEWS-ABS-1 shadow haircut on absorbed YES floors
    if s.mid is not None:
        p = s.mid
        if s.teammate_news == "absorbed" and s.side == "yes" and s.leg_type.endswith("floor"):
            p = max(0.01, p - 0.02)
        s.p_adj_shadow = round(min(p, s.mid), 4)
    return s


def run(pool_path: Path, out_path: Path, now: float) -> int:
    pool = json.loads(pool_path.read_text())
    legs = pool["legs"] if isinstance(pool, dict) else pool
    n = 0
    with out_path.open("w") as fh:
        for leg in legs:
            if not isinstance(leg, dict):
                continue
            st = evaluate(leg, now)
            fh.write(json.dumps(asdict(st), sort_keys=True) + "\n")
            n += 1
    return n


def _selftest():
    now = parse_ts("2026-12-28T12:00:00Z")
    base = {"ticker": "KXNBAPTSPROT-26DEC28AAABBB-AAAXPLAYER1-10", "side": "yes", "sport": "NBA",
            "leg_type": "prot_yes_floor", "kind": "prot_prop", "protected": True,
            "side_ask": 0.97, "side_bid": 0.95, "start_utc": "2026-12-28T20:00:00Z"}
    s = evaluate(base, now, espn={"age_min": 30, "tier": "NOT_LISTED"}, quote_change_ts=now - 600,
                 book_fetch_ts=now - 10)
    assert s.decision == "PASS", s
    assert evaluate({**base, "side_ask": 0.93}, now, espn={"age_min": 30, "tier": "NOT_LISTED"},
                    book_fetch_ts=now - 10).decision == "BLOCK"
    assert evaluate(base, now, espn={"age_min": 30, "tier": "OUT"}, book_fetch_ts=now - 10).decision == "SWAP"
    assert evaluate(base, now, espn={"age_min": 400, "tier": "OUT"}, book_fetch_ts=now - 10).decision == "CONFIRM"
    assert evaluate({**base, "start_utc": "2026-12-28T11:00:00Z"}, now).decision == "BLOCK"
    assert evaluate({**base, "side_bid": 0.20}, now, espn={"age_min": 30, "tier": "NOT_LISTED"},
                    book_fetch_ts=now - 10).decision == "BLOCK"
    q = evaluate(base, now, espn={"age_min": 30, "tier": "Q_FRESH"}, book_fetch_ts=now - 10)
    assert q.decision == "CONFIRM", q
    st = evaluate({**base, "sharp_source": "odds_api_h2h", "sharp_p": 0.95}, now, sharp_poll_age=1.0,
                  sharp_steam_c=-5.0, kalshi_move_c=-1.0, espn={"age_min": 30, "tier": "NOT_LISTED"},
                  book_fetch_ts=now - 10)
    assert "G7_UNABSORBED_STEAM_AGAINST" in st.reasons and st.decision == "BLOCK"
    ab = evaluate({**base, "sharp_source": "odds_api_h2h", "sharp_p": 0.95}, now, sharp_poll_age=1.0,
                  sharp_steam_c=-5.0, kalshi_move_c=-3.0, espn={"age_min": 30, "tier": "NOT_LISTED"},
                  book_fetch_ts=now - 10)
    assert ab.decision == "PASS"
    der = evaluate({**base, "sharp_source": "odds_api_spreads:ml_margin_model", "sharp_p": 0.80}, now,
                   sharp_poll_age=1.0, sharp_steam_c=-9.0, kalshi_move_c=0.0,
                   espn={"age_min": 30, "tier": "NOT_LISTED"}, book_fetch_ts=now - 10)
    assert der.decision == "PASS" and "T_SHARP_NOT_QUOTED" in der.telemetry
    tm = evaluate(base, now, espn={"age_min": 30, "tier": "NOT_LISTED"}, quote_change_ts=now - 600,
                  teammate_events=[{"e": now - 3600}], book_fetch_ts=now - 10)
    assert tm.teammate_news == "absorbed" and tm.p_adj_shadow <= tm.mid
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--out", default="/tmp/cla646_shadow.jsonl")
    ap.add_argument("--now-utc")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.pool:
        _selftest()
    else:
        now = parse_ts(a.now_utc) if a.now_utc else datetime.now(timezone.utc).timestamp()
        print(run(Path(a.pool), Path(a.out), now), "legs written (shadow)")

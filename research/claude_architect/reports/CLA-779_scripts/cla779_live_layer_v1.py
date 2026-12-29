"""cla779.live_layer.v1 -- live/sharp/news layer on top of cla727.leg_rules.v1.

Research prototype only (CLA-779, 2026-12-28). NOT EXECUTED in the parallel runner
(python3 needs approval there). Stdlib only. No network, no orders, no RFQs, no
database. Callers pass in already-fetched snapshots:

  leg        -- a prewarm pool leg (same keys as data/prewarm_pool/latest_pool.json legs)
  book       -- submit-time Kalshi orderbook GET for the leg: {"ts": epoch, "bid": float, "ask": float}
                (two-sided top of book on the leg's side) or None if the GET failed
  pool_quote -- the quote the leg was selected on: {"ts": epoch, "bid": float, "ask": float}
  sharp      -- Odds API snapshot for the game: {"fetch_ts": epoch, "p": float|None}
  news       -- injury/goalie state: {"espn_ts": epoch|None, "fresh_items": int,
                "goalie_confirmed": bool|None, "player_status": str|None}
  start      -- {"utc_epoch": float, "source": str}; trusted only if source is an
                Odds API commence or ESPN schedule (CLA-649/704/745)
  now        -- epoch seconds at evaluation

Design rule (CLA-779 evidence): the live layer NEVER changes a leg probability
(p_used == submit-time mid, CLA-697 G11) and NEVER adds a leg. It returns one of
PASS / REQUOTE / HOLD / BLOCK. REQUOTE means: re-read the book, re-run
cla727 leg_vetoes on the new mid, keep the leg only if it still passes.
"""

from __future__ import annotations

RULESET = "cla779.live_layer.v1"

# Timing (minutes relative to trusted start; positive = before start)
EARLY_REQUOTE_MIN = 360        # L4: legs selected > 6 h out are re-quoted inside T-6h..T-10min (CLA-679/765)
SUBMIT_CLOSE_MIN = 10          # L4: no new submissions inside T-10 min (CLA-679 window)
INPLAY_BLOCK_MIN = 0           # L5: lead <= 0 -> BLOCK for every class except K10-compliant NO ceilings
INPLAY_EARLY_WINDOW = 20       # L5: first 20 min of play -> BLOCK even for K10 legs until 2 more slates confirm (CLA-745)

# Staleness
BOOK_MAX_AGE_S = 60            # L1: submit-time Kalshi GET must be <= 60 s old
POOL_QUOTE_MAX_AGE_MIN = 120   # L1: pool quote older than 120 min -> REQUOTE (CLA-675)
SHARP_MAX_FETCH_AGE_MIN = 15   # L2: Odds API snapshot fetch age (last_update == poll stamp, so fetch time is the only clock)
NEWS_MAX_AGE_MIN = 10          # L3: ESPN injury snapshot must be <= 10 min old (CLA-708: detection lag median 128 min otherwise)
NEWS_HOLD_MIN = 20             # L3: hold a player leg 20 min after fresh team news (CLA-765 L2)

# Steam (integer cents; CLA-718 float trap -> compute in cents, never (a+b)/2 floats)
STEAM_REQUOTE_CENTS = 2        # L2: mid moved >= 2c (either way) since selection -> REQUOTE


def _cents(x):
    return None if x is None else int(round(x * 100))


def _mid2(q):
    """Mid in half-cents as an int (bid_c + ask_c), or None."""
    if not q or q.get("bid") is None or q.get("ask") is None:
        return None
    return _cents(q["bid"]) + _cents(q["ask"])


def is_player_leg(leg):
    return bool(leg.get("player"))


def lead_minutes(start, now):
    if not start or start.get("utc_epoch") is None:
        return None
    src = (start.get("source") or "").lower()
    if "unreliable" in src or not ("odds_api" in src or "espn" in src):
        return None
    return (start["utc_epoch"] - now) / 60.0


def live_layer(leg, *, book, pool_quote, sharp, news, start, now, k_verdict):
    """Return {"action", "codes", "p_used", ...}. k_verdict is cla727 leg_vetoes() output (list)."""
    codes = []
    if k_verdict:                                  # cla727 veto already fired: live layer is moot
        return {"ruleset": RULESET, "action": "BLOCK", "codes": ["K:" + v for v in k_verdict], "p_used": None}

    lead = lead_minutes(start, now)
    sport = (leg.get("sport") or "").upper()
    lt = leg.get("leg_type") or ""

    # L0 start check, fail closed (CLA-745: 38% of placed legs had no start)
    if lead is None:
        return {"ruleset": RULESET, "action": "HOLD", "codes": ["L0_START_UNVERIFIED"], "p_used": None}

    # L5 in-game state
    if lead <= INPLAY_BLOCK_MIN:
        in_play_min = -lead
        if lt != "prop_ceiling_no":
            return {"ruleset": RULESET, "action": "BLOCK", "codes": ["L5_INPLAY_CLASS"], "p_used": None}
        if in_play_min <= INPLAY_EARLY_WINDOW:
            return {"ruleset": RULESET, "action": "BLOCK", "codes": ["L5_INPLAY_FIRST_20"], "p_used": None}
        codes.append("L5_INPLAY_K10_ONLY")          # K10 (mid >= 0.90) re-checked on the live book below

    # L4 timing
    if lead < SUBMIT_CLOSE_MIN and lead > 0:
        return {"ruleset": RULESET, "action": "HOLD", "codes": ["L4_SUBMIT_WINDOW_CLOSED"], "p_used": None}
    if lead > EARLY_REQUOTE_MIN:
        codes.append("L4_EARLY_REQUOTE_6H")

    # L1 submit-time book: the only price that counts (CLA-771)
    if book is None or _mid2(book) is None:
        return {"ruleset": RULESET, "action": "BLOCK", "codes": codes + ["L1_BOOK_GET_FAILED"], "p_used": None}
    if now - book["ts"] > BOOK_MAX_AGE_S:
        return {"ruleset": RULESET, "action": "REQUOTE", "codes": codes + ["L1_BOOK_STALE"], "p_used": None}
    m_now = _mid2(book)
    m_sel = _mid2(pool_quote)
    if pool_quote and (now - pool_quote["ts"]) / 60.0 > POOL_QUOTE_MAX_AGE_MIN:
        codes.append("L1_POOL_QUOTE_OLD")

    # L2 steam: re-quote only; never block or boost on direction (CLA-779 P1/P2)
    steam_c = None if (m_sel is None) else (m_now - m_sel) / 2.0
    if steam_c is not None and abs(steam_c) >= STEAM_REQUOTE_CENTS:
        codes.append("L2_STEAM_REQUOTE_%s" % ("AGAINST" if steam_c < 0 else "WITH"))

    # L2 sharp freshness (boosters only; K4 sharp-gap check uses this p)
    if leg.get("kind") == "booster" or lt in {"tail_total_no", "team_total_no", "team_total_yes", "spread_no", "total_no"}:
        if not sharp or sharp.get("p") is None:
            codes.append("L2_SHARP_MISSING")        # K4 treats as NOT_EVALUATED; cla727 K4 decides
        elif (now - sharp["fetch_ts"]) / 60.0 > SHARP_MAX_FETCH_AGE_MIN:
            codes.append("L2_SHARP_REFETCH")

    # L3 news / goalie
    if is_player_leg(leg):
        if not news or news.get("espn_ts") is None or (now - news["espn_ts"]) / 60.0 > NEWS_MAX_AGE_MIN:
            return {"ruleset": RULESET, "action": "HOLD", "codes": codes + ["L3_NEWS_FEED_STALE"], "p_used": None}
        if news.get("fresh_items", 0) > 0:
            return {"ruleset": RULESET, "action": "HOLD", "codes": codes + ["L3_TEAM_NEWS_HOLD_20"], "p_used": None}
        if (news.get("player_status") or "").lower() in {"out", "doubtful", "questionable", "game-time decision"}:
            return {"ruleset": RULESET, "action": "BLOCK", "codes": codes + ["L3_PLAYER_STATUS"], "p_used": None}
    if sport == "NHL" and (not news or news.get("goalie_confirmed") is not True):
        return {"ruleset": RULESET, "action": "HOLD", "codes": codes + ["L3_G6_GOALIE_HOLD"], "p_used": None}

    action = "REQUOTE" if any(c.startswith(("L2_STEAM_REQUOTE", "L4_EARLY", "L1_POOL_QUOTE_OLD", "L2_SHARP_REFETCH")) for c in codes) else "PASS"
    return {"ruleset": RULESET, "action": action, "codes": codes, "p_used": m_now / 200.0,
            "lead_min": round(lead, 1), "steam_c": steam_c}


def shadow_row(leg, result, *, build_ts, slate):
    """Shadow schema cla779.live_layer.v1 (one row per leg per evaluation)."""
    return {"ruleset": RULESET, "kind": "leg_live", "build_ts": build_ts, "slate": slate,
            "ticker": leg.get("ticker"), "side": leg.get("side", "yes"), "sport": leg.get("sport"),
            "leg_type": leg.get("leg_type"), "player": leg.get("player"), "game_key": leg.get("game_key"),
            "action": result["action"], "codes": result["codes"], "p_used": result.get("p_used"),
            "lead_min": result.get("lead_min"), "steam_c": result.get("steam_c"),
            "evidence": "NOT_EVALUATED" if any(c.endswith("MISSING") for c in result["codes"]) else "EVALUATED"}


if __name__ == "__main__":
    # Synthetic checks only (no real data). Times in epoch seconds.
    now = 1_800_000_000
    start = {"utc_epoch": now + 300 * 60, "source": "odds_api_commence"}
    leg = {"ticker": "X-PROT", "leg_type": "prot_yes_floor", "player": "A", "sport": "NBA"}
    book = {"ts": now - 5, "bid": 0.95, "ask": 0.98}
    pq = {"ts": now - 30 * 60, "bid": 0.95, "ask": 0.98}
    news = {"espn_ts": now - 120, "fresh_items": 0, "player_status": "Not listed"}
    r = live_layer(leg, book=book, pool_quote=pq, sharp=None, news=news, start=start, now=now, k_verdict=[])
    assert r["action"] == "PASS" and abs(r["p_used"] - 0.965) < 1e-9, r
    r = live_layer(leg, book={"ts": now, "bid": 0.93, "ask": 0.96}, pool_quote=pq, sharp=None, news=news,
                   start=start, now=now, k_verdict=[])
    assert r["action"] == "REQUOTE" and "L2_STEAM_REQUOTE_AGAINST" in r["codes"], r
    r = live_layer(leg, book=book, pool_quote=pq, sharp=None, news=dict(news, fresh_items=1), start=start, now=now, k_verdict=[])
    assert r["action"] == "HOLD", r
    r = live_layer(leg, book=book, pool_quote=pq, sharp=None, news=news,
                   start={"utc_epoch": now - 5 * 60, "source": "espn"}, now=now, k_verdict=[])
    assert r["codes"] == ["L5_INPLAY_CLASS"], r
    r = live_layer(leg, book=book, pool_quote=pq, sharp=None, news=news,
                   start={"utc_epoch": now, "source": "kalshi_occurrence_datetime(unreliable)"}, now=now, k_verdict=[])
    assert r["action"] == "HOLD" and r["codes"] == ["L0_START_UNVERIFIED"], r
    print("ok")

#!/usr/bin/env python3
"""CLA-651 shadow gate: Dec 24 discovery "Verdict" x live/sharp/in-game state.

STATUS: research prototype, UNEXECUTED in the CLA-651 runner (python3 needed approval).
Every number it relies on was measured with the jq passes in README.md.

What it does: reads a prewarm pool JSON (quotes only), optional Odds API cache files,
an optional live-state tape file and an optional injury-change file, and writes one
shadow row per leg to stdout (JSONL). It never calls Kalshi, never builds orders or RFQs,
never opens SQLite, and never reads environment variables.

Verdict encoded here:
  * Steam, news and live state GATE or RE-QUOTE a leg. Nothing BOOSTS a leg.
  * Leg probability p_use = min(selection mid, current mid, model_p if present).
  * Leg count adds no markup term; the in-play share does (CLA-641), so in-play legs are blocked.
  * In-game near-expiry calibration step: absent on the mid (CLA-651 A1); the ask's premium over
    the hit rate triples in the final regulation minute (NBA candle grid, 157 games), so live
    legs are never bought in the final 60 s even on live-only tickets.

Usage (shadow only):
  python3 -I cla651_verdict_gate.py --pool data/prewarm_pool/latest_pool.json \
      --odds-cache data/prewarm_pool/odds_cache --now 2026-12-28T12:31:01Z > shadow.jsonl
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys

GATE_VERSION = "cla651_v1"

# ---- thresholds (each one cites the brief that measured it) ----
PROT_YES_MIN_ASK = 0.96          # CLA-635/296: *PROT YES under 96c hit 0.840 vs 0.892
MAX_WIDTH = 0.05                 # CLA-125/637: width > 5c quotes are untrustworthy anchors
MIN_BID_ONE_SIDED = 0.30         # CLA-637: bid < 0.30 books hit 34-80%
KALSHI_QUOTE_MAX_AGE_MIN = 5     # placer refreshes; anything older than 5 min is re-quoted
LAST_QUOTE_STALE_MIN = 90        # CLA-607/629/637: quotes > 90-120 min old = requote trigger
POOL_MAX_AGE_MIN = 15            # prewarm --loop interval; older pool => rebuild before submit
BOOK_MAX_AGE_MIN = 10            # per-book last_update must be this fresh to use book steam
PROP_CACHE_MAX_AGE_MIN = 60      # CLA-636: prop sharp cache was up to 720 min old
UNABSORBED_STEAM_BLOCK = 0.04    # CLA-640: unabsorbed steam >= 4c against => -8% EV, block
NEWS_HOLD_MIN = 20               # CLA-114/638: Kalshi lags ESPN 10-20 min
START_VERIFY_WINDOW_MIN = 180    # CLA-375/303: unreliable start_source within 3h => verify
TAPE_STALE_S = 120               # CLA-638/124: last play > 120 s or mismatch flag => stale
FINAL_MINUTE_S = 60              # CLA-651 A3: ask-hit premium 2.2 pp in Q4 1-0 vs 0.7-0.9 earlier
LIVE_P_CAP = 0.85                # CLA-644/635: placed in-game legs hit ~0.85 whatever the ask
DABBLE_P_FLOOR = 0.92            # CLA-466: Dabble 16 failure is leg-level; floor on p_use
NO_SPORTS = {"ncaab", "cbb"}     # live-ticket exclusion (standing order)
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def parse_ts(s):
    if s in (None, ""):
        return None
    if isinstance(s, (int, float)):
        return dt.datetime.fromtimestamp(float(s), dt.timezone.utc)
    s = str(s).replace("Z", "+00:00")
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def minutes(a, b):
    return None if a is None or b is None else (a - b).total_seconds() / 60.0


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_book_ages(cache_dir, now):
    """Per (sport_key) list of per-book market ages in minutes, from Odds API last_update stamps."""
    out = {}
    if not cache_dir:
        return out
    for p in sorted(glob.glob(os.path.join(cache_dir, "*.json"))):
        try:
            events = json.load(open(p))
        except (OSError, ValueError):
            continue
        for ev in events if isinstance(events, list) else []:
            for bk in ev.get("bookmakers", []):
                for mk in bk.get("markets", []):
                    age = minutes(now, parse_ts(mk.get("last_update")))
                    key = (ev.get("home_team"), ev.get("away_team"), mk.get("key"))
                    out.setdefault(key, []).append((bk.get("key"), age))
    return out


def load_jsonl(path):
    rows = []
    if path and os.path.exists(path):
        for line in open(path):
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass  # capture tape has a few truncated lines
    return rows


def evaluate(leg, now, pool_age_min, tape_by_event, news_by_key, ticket_kind):
    """Return a shadow row. ticket_kind in {"kalshi_pregame", "kalshi_live", "dabble"}."""
    sport = str(leg.get("sport") or "").lower()
    side = str(leg.get("side") or "yes").lower()
    ask, bid = f(leg.get("side_ask")), f(leg.get("side_bid"))
    width = None if ask is None or bid is None else ask - bid
    mid_now = None if width is None else (ask + bid) / 2
    mid_sel = f(leg.get("selection_mid")) or mid_now    # mid when the leg was first picked
    model_p = f(leg.get("best_p") if leg.get("prob_source") == "model" else None)
    start = parse_ts(leg.get("start_utc"))
    lead_min = minutes(start, now)
    start_src = str(leg.get("start_source") or "")
    block, hold, requote, flags = [], [], [], []

    # G0 scope and standing orders
    if sport not in CORE:
        block.append("G0_non_core_sport")
    if ticket_kind != "dabble" and sport in NO_SPORTS:
        block.append("G0_ncaab_live_ticket_excluded")
    is_prop = str(leg.get("leg_type") or leg.get("kind") or "").startswith("player")
    series = str(leg.get("series") or "")
    if ticket_kind != "dabble" and is_prop and side == "yes":
        if not series.endswith("PROT"):
            block.append("G0_yes_prop_not_PROT")
        elif ask is not None and ask < PROT_YES_MIN_ASK:
            block.append("G0_PROT_yes_under_96c")
    if ticket_kind != "dabble" and is_prop and side == "no" and leg.get("ceiling_trap"):
        block.append("G0_player_no_ceiling_trap")

    # G1 phase recomputed at submission (pool phase is stale by construction)
    in_play = lead_min is not None and lead_min <= 0
    if lead_min is None:
        block.append("G1_no_start_time")
    elif ticket_kind in ("kalshi_pregame", "dabble") and in_play:
        block.append("G1_in_play_on_pregame_ticket")
    elif "unreliable" in start_src and lead_min < START_VERIFY_WINDOW_MIN:
        ev = tape_by_event.get(leg.get("game_key"))
        if not ev or ev.get("status") not in ("pre", "scheduled"):
            block.append("G1_unverified_start_within_3h")

    # G2 quote freshness: re-quote triggers, never a probability shift
    q_age = minutes(now, parse_ts(leg.get("quote_ts")))
    if q_age is None or q_age > KALSHI_QUOTE_MAX_AGE_MIN:
        requote.append("G2_kalshi_quote_age")
    if pool_age_min is not None and pool_age_min > POOL_MAX_AGE_MIN:
        requote.append("G2_pool_age")
    lq = f(leg.get("last_quote_change_min"))
    if lq is not None and lq > LAST_QUOTE_STALE_MIN:
        requote.append("G2_quiet_quote")

    # G3 book quality at the anchor
    if width is None:
        block.append("G3_no_two_sided_quote")
    else:
        if width > MAX_WIDTH + 1e-9:
            block.append("G3_width_over_5c")
        if bid is not None and bid < MIN_BID_ONE_SIDED:
            block.append("G3_one_sided_book")

    # G4 steam: Kalshi steam is absorbed by mid_now; book steam only counts with real stamps
    book_move = f(leg.get("book_p_now"))
    book_prev = f(leg.get("book_p_at_selection"))
    book_age = f(leg.get("book_age_min"))          # from per-book last_update, NOT sharp_age_min
    if book_move is not None and book_prev is not None:
        if book_age is None or book_age > BOOK_MAX_AGE_MIN:
            flags.append("G4_book_stamp_stale_ignored")
        else:
            book_d = book_move - book_prev
            kal_d = (mid_now or 0) - (mid_sel or 0)
            unabsorbed = book_d - kal_d
            if unabsorbed <= -UNABSORBED_STEAM_BLOCK:
                block.append("G4_unabsorbed_book_steam_against")
    if is_prop and f(leg.get("prop_cache_age_min")) is not None and \
            f(leg.get("prop_cache_age_min")) > PROP_CACHE_MAX_AGE_MIN:
        flags.append("G4_prop_sharp_cache_stale_ignored")

    # G5 news: hold, then re-quote; never boost
    nk = news_by_key.get(leg.get("game_key")) or {}
    n_age = minutes(now, parse_ts(nk.get("ts")))
    if n_age is not None and n_age < NEWS_HOLD_MIN:
        hold.append("G5_news_hold_20m")
    if nk.get("player_out") and nk.get("player_out") == leg.get("player"):
        block.append("G5_leg_player_out")

    # G6 live state (only reachable on explicit live-only tickets)
    p_live_cap = None
    if in_play and ticket_kind == "kalshi_live":
        st = tape_by_event.get(leg.get("game_key")) or {}
        if (f(st.get("last_play_age_s")) or 1e9) > TAPE_STALE_S or st.get("score_mismatch_sb_vs_pbp"):
            block.append("G6_stale_tape")
        sr = f(st.get("sec_remaining"))
        if sr is not None and 0 < sr <= FINAL_MINUTE_S:
            block.append("G6_final_minute_ask_premium")
        p_live_cap = LIVE_P_CAP
        flags.append("G6_live_leg_UNMODELED")

    # probability actually used for floors, ranking and parlay math
    cands = [x for x in (mid_sel, mid_now, model_p, p_live_cap) if x is not None]
    p_use = min(cands) if cands else None
    if ticket_kind == "dabble" and (p_use is None or p_use < DABBLE_P_FLOOR):
        block.append("G7_dabble_p_floor_0.92")

    verdict = "BLOCK" if block else ("HOLD" if hold else ("REQUOTE" if requote else "ELIGIBLE"))
    return {
        "gate_version": GATE_VERSION, "ts_eval": now.isoformat(), "ticket_kind": ticket_kind,
        "ticker": leg.get("ticker"), "side": side, "sport": sport, "game_key": leg.get("game_key"),
        "series": series, "player": leg.get("player"), "is_prop": is_prop,
        "start_utc": leg.get("start_utc"), "start_source": start_src, "lead_min": lead_min,
        "in_play": in_play, "ask": ask, "bid": bid, "width": width, "mid_now": mid_now,
        "mid_sel": mid_sel, "model_p": model_p, "p_use": p_use, "quote_age_min": q_age,
        "pool_age_min": pool_age_min, "book_age_min": book_age, "news_age_min": n_age,
        "verdict": verdict, "block": block, "hold": hold, "requote": requote, "flags": flags,
        "boost": 0.0,  # verdict: no input boosts a leg
        "y": None, "graded_ts": None,  # filled by the post-mortem grader after settlement
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--odds-cache")
    ap.add_argument("--tape", help="live_state_v1 JSONL for today (optional)")
    ap.add_argument("--news", help="JSONL of {game_key, ts, player_out} changes (optional)")
    ap.add_argument("--now", help="UTC ISO time; default = current time")
    ap.add_argument("--ticket-kind", default="kalshi_pregame",
                    choices=["kalshi_pregame", "kalshi_live", "dabble"])
    a = ap.parse_args()
    now = parse_ts(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    pool = json.load(open(a.pool))
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    gen = parse_ts(pool.get("generated_pt")) if isinstance(pool, dict) else None
    pool_age = minutes(now, gen)
    tape = {}
    for r in load_jsonl(a.tape):
        tape[str(r.get("event_id"))] = r   # last row per event wins
    news = {r.get("game_key"): r for r in load_jsonl(a.news)}
    _ = load_book_ages(a.odds_cache, now)  # audit only; per-leg book_age_min is joined upstream
    for leg in legs:
        if isinstance(leg, str):
            leg = {"ticker": leg}
        sys.stdout.write(json.dumps(evaluate(leg, now, pool_age, tape, news, a.ticket_kind)) + "\n")


if __name__ == "__main__":
    main()

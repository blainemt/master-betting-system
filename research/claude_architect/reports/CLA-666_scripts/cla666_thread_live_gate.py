#!/usr/bin/env python3
"""CLA-666 prototype: thread-derived live/sharp/injury gate stage (SHADOW ONLY).

NEVER EXECUTED in the CLA-666 session (python3 needs approval in the research runner).
Research/spec code. It must not be wired into fast_parlay_placer.py, prewarm_pool.py or
any live path until Blaine signs off. It reads JSON/JSONL files passed on the command line
and writes one shadow JSONL file. It opens no database, sends no order and no RFQ, and
never reads environment variables.

Inputs (all optional except --legs):
  --legs     JSONL, one leg per row: ticker, side, sport, market, game_id, tip_ts (epoch s),
             is_prot (bool), player (str|None), team (str|None), class
             ("prop_yes_floor", "prop_no_ceiling", "game_yes", "game_no", "tail_total_no", ...),
             screen quote: t_screen, ask_screen, bid_screen, cal_p_screen, model_p_screen
  --quotes   JSONL of placement-time orderbook reads: ticker, side, t, ask, bid
  --book     JSONL of The Odds API polls already devigged (power devig, CLA-188):
             game_id, market_key, outcome_key, t_poll, p_consensus, n_books, changed
             ("changed" = consensus moved since the previous poll; Odds API last_update is
             a poll stamp, so freshness is measured by change detection, not that field)
  --news     JSONL of injury/status events: t, player, team, game_id, status_from, status_to,
             source ("espn", "odds_api", ...)
  --now      epoch seconds of the simulated submit (default: max quote t)
  --floor    Blaine's requested probability floor (default 0.90)
  --out      output JSONL path

Output schema: cla666.thread_live_gate.v1 (see report section 6).
"""
import argparse
import json
import math
from collections import defaultdict

SCHEMA = "cla666.thread_live_gate.v1"

# Thresholds (report section 4). Every one is a pre-registered constant; changing one is a
# new tested version and must be logged in the multiple-testing ledger.
MIN_LEAD_S = 300            # G0: submit at least 5 min before tip; recompute at submit
MAX_QUOTE_AGE_S = 120       # G1: placement quote must be this fresh at submit
MIN_BID = 0.30              # G2: one-sided book guard (CLA-637)
MAX_WIDTH = 0.05            # G2: width cap (CLA-652)
MAX_WIDTH_PROT = 0.04       # G2: width cap for *PROT YES
PROT_YES_MIN_MID = 0.96     # G3: *PROT YES floor on the mid (CLA-276/296/652)
DRIFT_RESCREEN = -0.02      # G4: mid fell 2c+ since screen -> re-screen on current mid
NEWS_HOLD_S = 20 * 60       # G5: Kalshi lags ESPN 10-20 min (CLA-114)
BOOK_MOVE_AGAINST = 0.02    # G6: devigged consensus moved 2 pp+ against since last Kalshi change
BOOK_STALE_S = 30 * 60      # G6: ... while the Kalshi quote has not changed for 30 min
WIDE_SCREEN = 0.03          # flag only: wide screen quotes drift 2.5-3x more often (T4)
EARLY_SCREEN_S = 12 * 3600  # flag only: screens 12h+ out drop 2c+ on 10% of legs (T3)

ACTIVE_STATUSES = {"active", "available", "probable", None}


def load_jsonl(path):
    if not path:
        return []
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def mid(ask, bid):
    if ask is None or bid is None:
        return None
    return (ask + bid) / 2.0


def latest_quote(quotes_by_key, key, now):
    rows = [q for q in quotes_by_key.get(key, []) if q["t"] <= now]
    return max(rows, key=lambda q: q["t"]) if rows else None


def last_change_time(quotes_by_key, key, now):
    """Time of the most recent quote whose ask or bid differs from the one before it."""
    rows = sorted((q for q in quotes_by_key.get(key, []) if q["t"] <= now), key=lambda q: q["t"])
    t_change = rows[0]["t"] if rows else None
    for prev, cur in zip(rows, rows[1:]):
        if (cur["ask"], cur["bid"]) != (prev["ask"], prev["bid"]):
            t_change = cur["t"]
    return t_change


def book_move_against(book_rows, leg, since, now):
    """Change in devigged consensus for the leg's side between `since` and `now`.

    Negative = the books moved against the leg. None = no book coverage (NOT_EVALUATED).
    """
    rows = sorted(
        (b for b in book_rows if b["game_id"] == leg.get("game_id")
         and b.get("market_key") == leg.get("book_market_key")
         and b.get("outcome_key") == leg.get("book_outcome_key")
         and b["t_poll"] <= now),
        key=lambda b: b["t_poll"],
    )
    if not rows:
        return None, None
    before = [b for b in rows if b["t_poll"] <= since] or rows[:1]
    p0 = before[-1]["p_consensus"]
    p1 = rows[-1]["p_consensus"]
    age = now - max((b["t_poll"] for b in rows if b.get("changed")), default=rows[0]["t_poll"])
    return p1 - p0, age


def news_hits(news_rows, leg, now):
    """Status changes within NEWS_HOLD_S that touch the leg's player, team or game."""
    hits = []
    for e in news_rows:
        if e["t"] > now or now - e["t"] > NEWS_HOLD_S:
            continue
        if e.get("status_to") in ACTIVE_STATUSES and e.get("status_from") in ACTIVE_STATUSES:
            continue
        if e.get("player") and e.get("player") == leg.get("player"):
            hits.append(("self", e))
        elif e.get("team") and e.get("team") == leg.get("team"):
            hits.append(("teammate", e))
        elif e.get("game_id") == leg.get("game_id"):
            hits.append(("opponent", e))
    return hits


def gate_leg(leg, quotes_by_key, book_rows, news_rows, now, floor):
    key = (leg["ticker"], leg.get("side", "yes"))
    tip = leg["tip_ts"]
    is_prot_yes = bool(leg.get("is_prot")) and leg.get("side", "yes") == "yes"
    reasons = []
    action = "KEEP"

    def worst(new):
        order = ["KEEP", "FLAG", "REQUOTE", "HOLD", "DROP", "BLOCK"]
        return new if order.index(new) > order.index(action) else action

    # G0 phase, recomputed at submit (CLA-641/644/651: in-play legs ~85% whatever the ask)
    lead_s = tip - now
    if lead_s < MIN_LEAD_S:
        action = worst("BLOCK")
        reasons.append("G0_IN_PLAY_OR_TOO_LATE")

    # G1 placement quote freshness
    q = latest_quote(quotes_by_key, key, now)
    q_age = None if q is None else now - q["t"]
    if q is None or q_age > MAX_QUOTE_AGE_S:
        action = worst("REQUOTE")
        reasons.append("G1_NO_FRESH_QUOTE")

    ask_p = q["ask"] if q else None
    bid_p = q["bid"] if q else None
    m_place = mid(ask_p, bid_p)
    width = None if q is None else ask_p - bid_p

    # G2 clean book
    wcap = MAX_WIDTH_PROT if is_prot_yes else MAX_WIDTH
    if q is not None:
        if bid_p < MIN_BID:
            action = worst("DROP")
            reasons.append("G2_ONE_SIDED")
        elif width > wcap + 1e-9:
            action = worst("DROP")
            reasons.append("G2_WIDE")

    # G3 floor on the mid, *PROT YES floor
    p_leg = m_place
    if leg.get("sport") == "ncaab" and leg.get("cal_p_place") is not None and ask_p is not None:
        p_leg = min(leg["cal_p_place"], ask_p)  # G7 NCAAB cap re-check (research/Dabble only)
        reasons.append("G7_NCAAB_CAP_APPLIED")
    if p_leg is not None:
        if p_leg < floor:
            action = worst("DROP")
            reasons.append("G3_BELOW_FLOOR_ON_MID")
        if is_prot_yes and m_place < PROT_YES_MIN_MID:
            action = worst("DROP")
            reasons.append("G3_PROT_YES_UNDER_96")

    # G4 drift since the screen: never price off the screen; re-screen on the current mid
    m_screen = mid(leg.get("ask_screen"), leg.get("bid_screen"))
    drift = None if (m_place is None or m_screen is None) else m_place - m_screen
    clv_vs_screen_ask = None if (m_place is None or leg.get("ask_screen") is None) else m_place - leg["ask_screen"]
    if drift is not None and drift <= DRIFT_RESCREEN:
        reasons.append("G4_DRIFT_AGAINST_RESCREENED")  # action already set by G3 on the current mid

    # G5 injury/status news hold
    hits = news_hits(news_rows, leg, now)
    if hits:
        t_change = last_change_time(quotes_by_key, key, now)
        newest = max(e["t"] for _, e in hits)
        if t_change is None or t_change < newest:
            action = worst("HOLD")
            reasons.append("G5_NEWS_NOT_YET_IN_QUOTE:" + ",".join(sorted({h for h, _ in hits})))

    # G6 sharp-book move against while the Kalshi quote is stale
    t_change = last_change_time(quotes_by_key, key, now)
    book_dp, book_age = (None, None)
    if t_change is not None:
        book_dp, book_age = book_move_against(book_rows, leg, t_change, now)
    if book_dp is None:
        reasons.append("G6_NOT_EVALUATED")  # never PASS when blind (CLA-650)
    elif book_dp <= -BOOK_MOVE_AGAINST and (now - t_change) >= BOOK_STALE_S:
        action = worst("REQUOTE")
        reasons.append("G6_BOOK_MOVED_AGAINST_STALE_KALSHI")

    # Flags only (re-quote priority, no probability change)
    flags = []
    if leg.get("ask_screen") is not None and leg.get("bid_screen") is not None \
            and leg["ask_screen"] - leg["bid_screen"] > WIDE_SCREEN:
        flags.append("WIDE_SCREEN")
    if leg.get("t_screen") is not None and tip - leg["t_screen"] >= EARLY_SCREEN_S:
        flags.append("EARLY_SCREEN")
    mp = leg.get("model_p_screen")
    if leg.get("sport") == "ncaab" and mp is not None and m_screen is not None and mp - m_screen <= -0.02:
        flags.append("S666_1_NCAAB_DISSENT")  # shadow lead only
    if flags and action == "KEEP":
        action = "FLAG"

    return {
        "schema": SCHEMA,
        "ticker": leg["ticker"],
        "side": leg.get("side", "yes"),
        "sport": leg.get("sport"),
        "market": leg.get("market"),
        "leg_class": leg.get("class"),
        "is_prot_yes": is_prot_yes,
        "game_id": leg.get("game_id"),
        "player": leg.get("player"),
        "t_submit": now,
        "lead_min": round(lead_s / 60.0, 1),
        "t_screen": leg.get("t_screen"),
        "ask_screen": leg.get("ask_screen"),
        "bid_screen": leg.get("bid_screen"),
        "mid_screen": m_screen,
        "t_quote": None if q is None else q["t"],
        "quote_age_s": q_age,
        "ask_place": ask_p,
        "bid_place": bid_p,
        "mid_place": m_place,
        "width_place": None if width is None else round(width, 4),
        "drift": None if drift is None else round(drift, 4),
        "clv_vs_screen_ask": None if clv_vs_screen_ask is None else round(clv_vs_screen_ask, 4),
        "kalshi_last_change_age_s": None if t_change is None else now - t_change,
        "book_dp": None if book_dp is None else round(book_dp, 4),
        "book_change_age_s": book_age,
        "news_hits": [{"rel": h, "t": e["t"], "player": e.get("player"), "to": e.get("status_to"),
                       "src": e.get("source")} for h, e in hits],
        "floor": floor,
        "p_leg": None if p_leg is None else round(p_leg, 4),
        "action": action,
        "reasons": reasons,
        "flags": flags,
        "y": None,  # filled by the post-mortem joiner after settlement
    }


def ticket_summary(rows, stake_usd):
    """Ticket-level take check: true multiplier needed to break even, in dollars."""
    kept = [r for r in rows if r["action"] in ("KEEP", "FLAG")]
    if not kept or any(r["p_leg"] is None for r in kept):
        return None
    p = 1.0
    for r in kept:
        p *= r["p_leg"]
    return {
        "schema": SCHEMA + ".ticket",
        "legs_kept": len(kept),
        "legs_dropped": len(rows) - len(kept),
        "p_ticket": round(p, 6),
        "break_even_multiplier": round(1.0 / p, 3) if p > 0 else None,
        "stake_usd": stake_usd,
        "fair_payout_usd": round(stake_usd / p, 2) if p > 0 else None,
        "games": len({r["game_id"] for r in kept}),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--quotes")
    ap.add_argument("--book")
    ap.add_argument("--news")
    ap.add_argument("--now", type=float)
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--stake-usd", type=float, default=5.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    legs = load_jsonl(a.legs)
    quotes = load_jsonl(a.quotes)
    book = load_jsonl(a.book)
    news = load_jsonl(a.news)
    qk = defaultdict(list)
    for q in quotes:
        qk[(q["ticker"], q.get("side", "yes"))].append(q)
    now = a.now if a.now is not None else max((q["t"] for q in quotes), default=0)

    rows = [gate_leg(l, qk, book, news, now, a.floor) for l in legs]
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
        t = ticket_summary(rows, a.stake_usd)
        if t:
            fh.write(json.dumps(t, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()

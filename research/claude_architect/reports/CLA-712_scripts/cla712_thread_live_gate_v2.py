#!/usr/bin/env python3
"""CLA-712 prototype: thread-derived live/sharp gate stage v2 (SHADOW ONLY).

NOT EXECUTED. Python needed approval in the CLA-712 research runner, so this port was
written against the executed jq stage `programs/stage_gate_v2.jq` and its fixture outputs
`fixtures/expected_{research,kalshi,dabble}.jsonl`. Run the unittest file before any use.

Research/spec code. It must not be wired into fast_parlay_placer.py, prewarm_pool.py,
preplacement_gate.py or any live path until Blaine signs off. It reads JSONL files named on
the command line and writes one JSONL file. It opens no database, sends no order or RFQ,
makes no network call and never reads environment variables.

Changes from CLA-666 v1 (`CLA-666_scripts/cla666_thread_live_gate.py`); see
`desk_check_cla666_v1.md` for line references:
  * p_leg = placement mid for every sport (no NCAAB min(cal_p, ask) cap: CLA-691/702).
  * NCAAB BLOCKed for kalshi and dabble products (standing order), INFO only in research.
  * A stale or missing quote yields REQUOTE only; G2/G3 never run on a stale quote.
  * *PROT detected from the SERIES (first ticker segment ends with PROT), never from a
    substring of the full ticker (Aliaksei Protas tickers contain "PROT").
  * kalshi product: YES player prop that is not *PROT -> BLOCK (G9); player NO ceiling ->
    BLOCK (G10); sport outside the core 6 -> BLOCK in every product (G8).
  * START_UNVERIFIED -> BLOCK (pool start_utc +3 h trap, CLA-649/704).
  * Integer-cent arithmetic for widths, mids, drift and floors (no float edge traps).
  * S666-1 flag removed (retired in CLA-712: game-level -1.7 pp, SE 2.0).
  * G5/G6 vocabulary and fallback defects fixed; absent inputs -> *_NOT_EVALUATED.
  * Ticket summary carries the fee, duplicate, same-player-rung, Protected Picks and
    Dabble-16 checks.
"""
import argparse
import json
import math

SCHEMA = "cla712.thread_live_gate.v2"
CORE6 = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")

# Pre-registered constants. Changing any one is a new tested version (ledger entry).
MIN_LEAD_S = 300             # G0
MAX_QUOTE_AGE_S = 120        # G1: fresh means age < 121 s (jq: 121 > age)
MIN_BID_C = 30               # G2 one-sided guard
MAX_WIDTH_C = 5              # G2
MAX_WIDTH_PROT_YES_C = 4     # G2 for *PROT YES
PROT_YES_MIN_MID_C = 96      # G3
DRIFT_LOG_C = -2             # G4 log when drift_c <= -2 (jq: 0 > drift + 1.9)
WIDE_SCREEN_C = 3            # flag when screen width > 3c
EARLY_SCREEN_S = 43200       # flag when tip - t_screen >= 12 h (jq: > 43199)
NEWS_HOLD_S = 1200           # G5
BOOK_MOVE_BP = -200          # G6: consensus moved 2 pp or more against
BOOK_STALE_S = 1800          # G6: Kalshi quote unchanged for 30 min
MIN_BOOKS = 3                # G6: consensus needs at least 3 books

SEVERITY = {"KEEP": 0, "FLAG": 1, "REQUOTE": 2, "HOLD": 3, "DROP": 4, "BLOCK": 5}
SEVERE_STATUS = {"doubtful", "out"}


def jq_round(x):
    """jq round(): half away from zero (Python round() is half-to-even)."""
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def cents(p):
    return None if p is None else jq_round(p * 100)


def worst(actions):
    out = "KEEP"
    for a in actions:
        if SEVERITY[a] > SEVERITY[out]:
            out = a
    return out


def series_of(ticker):
    return str(ticker or "").split("-")[0]


def is_prot_series(ticker):
    return series_of(ticker).endswith("PROT")


def leg_class(mk, side):
    if (mk or "").startswith("player_"):
        return "prop_yes_floor" if side == "yes" else "prop_no_ceiling"
    if mk == "total":
        return "total_yes" if side == "yes" else "total_no"
    return "game_yes" if side == "yes" else "game_no"


def from645(row):
    """Normalise one CLA-645 e645.jsonl row (submit at the last pre-tip quote)."""
    t, s = row["l"].split(":")[0], row["l"].split(":")[-1]
    return {"ticker": t, "side": s, "sport": row.get("s"), "mk": row.get("mk"),
            "game_id": row.get("g"), "tip": row.get("tip"), "t_screen": row.get("t0"),
            "ask_screen": row.get("a0"), "bid_screen": row.get("b0"),
            "model_p_screen": row.get("mp0"), "t_quote": row.get("t1"), "ask": row.get("a1"),
            "bid": row.get("b1"), "now": row.get("t1"), "start_verified": True,
            "news": None, "book": None, "y": row.get("y"), "d": row.get("d")}


# ---------------------------------------------------------------- G5 news hold
def norm_status(s):
    return (s or "not listed").strip().lower()


def news_hits(news, leg, now):
    """Severe status changes within NEWS_HOLD_S touching the leg.

    Counts only transitions to Doubtful/Out or from Out. self = same player;
    teammate = same team and same game; opponent = same game, different team.
    """
    hits = []
    me = (leg.get("player") or "").strip().lower()
    my_team = (leg.get("team") or "").strip().lower()
    for e in news or []:
        t = e.get("t")
        if t is None or t > now or now - t > NEWS_HOLD_S:
            continue
        to, fr = norm_status(e.get("status_to")), norm_status(e.get("status_from"))
        if not (to in SEVERE_STATUS or fr == "out"):
            continue
        p = (e.get("player") or "").strip().lower()
        tm = (e.get("team") or "").strip().lower()
        same_game = e.get("game_id") is not None and e.get("game_id") == leg.get("game_id")
        if me and p == me:
            hits.append(("self", e))
        elif my_team and tm == my_team and same_game:
            hits.append(("teammate", e))
        elif same_game and tm and my_team and tm != my_team:
            hits.append(("opponent", e))
    return hits


def g5(leg, now):
    """Returns (reason or None, action or None, hits). news None -> NOT_EVALUATED."""
    news = leg.get("news")
    if news is None:
        return "G5_NOT_EVALUATED", "KEEP", []
    hits = news_hits(news, leg, now)
    if not hits:
        return None, None, []
    newest = max(e["t"] for _, e in hits)
    t_change = leg.get("kalshi_last_change_t")
    if t_change is None or t_change < newest:
        rels = ",".join(sorted({h for h, _ in hits}))
        return "G5_NEWS_NOT_YET_IN_QUOTE:" + rels, "HOLD", hits
    return None, None, hits


# ---------------------------------------------------------------- G6 book move
def book_move(book, since, now):
    """Devigged consensus change (p_now - p_at_since) for the leg side.

    Uses only polls with n_books >= MIN_BOOKS. Returns None when there is no poll at or
    before `since` (never measured from a later poll) or no poll at or before `now`.
    """
    rows = sorted((b for b in book or [] if b.get("t_poll") is not None
                   and (b.get("n_books") or 0) >= MIN_BOOKS and b["t_poll"] <= now),
                  key=lambda b: b["t_poll"])
    before = [b for b in rows if b["t_poll"] <= since]
    if not before or not rows:
        return None
    return rows[-1]["p_consensus"] - before[-1]["p_consensus"]


def g6(leg, now):
    """Returns (reason or None, action or None, dp). book None -> NOT_EVALUATED."""
    book = leg.get("book")
    if book is None:
        return "G6_NOT_EVALUATED", "KEEP", None
    since = leg.get("kalshi_last_change_t")
    dp = None if since is None else book_move(book, since, now)
    if dp is None:
        return "G6_NOT_EVALUATED", "KEEP", None
    if jq_round(dp * 10000) <= BOOK_MOVE_BP and now - since >= BOOK_STALE_S:
        return "G6_BOOK_MOVED_AGAINST_STALE_KALSHI", "REQUOTE", dp
    return None, None, dp


# ---------------------------------------------------------------- gate
def gate(L, prod="research", fl=0.90):
    ser = series_of(L["ticker"])
    prot = ser.endswith("PROT")
    side = L.get("side", "yes")
    cls = leg_class(L.get("mk"), side)
    py = prot and side == "yes"
    now = L["now"]
    tip = L.get("tip")
    lead = None if tip is None else tip - now
    qa = None if L.get("t_quote") is None else now - L["t_quote"]
    fr = qa is not None and 0 <= qa < MAX_QUOTE_AGE_S + 1 and L.get("ask") is not None \
        and L.get("bid") is not None
    ac = cents(L["ask"]) if fr else None
    bc = cents(L["bid"]) if fr else None
    mc = (ac + bc) / 2 if fr else None
    sa, sb = cents(L.get("ask_screen")), cents(L.get("bid_screen"))
    ms = (sa + sb) / 2 if sa is not None and sb is not None else None
    dr = mc - ms if mc is not None and ms is not None else None
    fc = jq_round(fl * 100)

    R = []
    if lead is None or lead < MIN_LEAD_S:
        R.append(("BLOCK", "G0_IN_PLAY_OR_TOO_LATE"))
    if L.get("start_verified") is False:
        R.append(("BLOCK", "G0_START_UNVERIFIED"))
    if not fr:
        R.append(("REQUOTE", "G1_NO_FRESH_QUOTE"))
    if fr and bc < MIN_BID_C:
        R.append(("DROP", "G2_ONE_SIDED"))
    elif fr and (ac - bc) > (MAX_WIDTH_PROT_YES_C if py else MAX_WIDTH_C):
        R.append(("DROP", "G2_WIDE"))
    if fr and fc > mc:
        R.append(("DROP", "G3_BELOW_FLOOR_ON_MID"))
    if fr and py and PROT_YES_MIN_MID_C > mc:
        R.append(("DROP", "G3_PROT_YES_UNDER_96"))
    if L.get("sport") not in CORE6:
        R.append(("BLOCK", "G8_SPORT_OUT_OF_SCOPE"))
    if L.get("sport") == "ncaab":
        R.append(("KEEP", "G8_NCAAB_INFO") if prod == "research" else ("BLOCK", "G8_NCAAB_OFF_LIVE"))
    if prod == "kalshi" and cls == "prop_yes_floor" and not prot:
        R.append(("BLOCK", "G9_YES_PROP_NOT_PROT"))
    if prod == "kalshi" and cls == "prop_no_ceiling":
        R.append(("BLOCK", "G10_PLAYER_NO_CEILING"))
    if dr is not None and dr <= DRIFT_LOG_C:
        R.append(("KEEP", "G4_DRIFT_AGAINST_LOGGED"))
    r5, a5, hits = g5(L, now)
    if r5:
        R.append((a5, r5))
    r6, a6, dp = g6(L, now)
    if r6:
        R.append((a6, r6))

    F = []
    if sa is not None and sb is not None and (sa - sb) > WIDE_SCREEN_C:
        F.append("WIDE_SCREEN")
    if L.get("t_screen") is not None and tip is not None and tip - L["t_screen"] >= EARLY_SCREEN_S:
        F.append("EARLY_SCREEN")
    a0 = worst(a for a, _ in R)
    act = "FLAG" if a0 == "KEEP" and F else a0

    out = {}
    if "id" in L:
        out["id"] = L["id"]
    out.update({
        "schema": SCHEMA, "ticker": L["ticker"], "side": side, "sport": L.get("sport"),
        "market": L.get("mk"), "leg_class": cls, "series": ser, "is_prot": prot,
        "is_prot_yes": py, "game_id": L.get("game_id"), "product": prod, "t_submit": now,
        "lead_min": None if lead is None else jq_round(lead / 60 * 10) / 10,
        "start_verified": L.get("start_verified"), "t_screen": L.get("t_screen"),
        "ask_screen": L.get("ask_screen"), "bid_screen": L.get("bid_screen"),
        "mid_screen": None if ms is None else ms / 100,
        "width_screen_c": None if sa is None or sb is None else sa - sb,
        "t_quote": L.get("t_quote"), "quote_age_s": qa,
        "ask_place": ac / 100 if fr else None, "bid_place": bc / 100 if fr else None,
        "mid_place": mc / 100 if fr else None, "width_place_c": ac - bc if fr else None,
        "drift_c": dr, "clv_vs_screen_ask_c": mc - sa if fr and sa is not None else None,
        "floor": fl, "p_leg": mc / 100 if fr else None, "action": act,
        "reasons": [c for _, c in R], "flags": F, "rq_priority": len(F),
        "y": L.get("y"), "d": L.get("d"),
    })
    if L.get("news") is not None:
        out["news_hits"] = [{"rel": h, "t": e.get("t"), "player": e.get("player"),
                             "to": e.get("status_to"), "src": e.get("source")} for h, e in hits]
    if L.get("book") is not None:
        out["book_dp"] = None if dp is None else round(dp, 4)
    return out


# ---------------------------------------------------------------- ticket summary
def player_key(row):
    """series without PROT + event + player segment, for player props only."""
    if not str(row.get("leg_class", "")).startswith("prop_"):
        return None
    parts = str(row["ticker"]).split("-")
    if len(parts) < 4:
        return None
    ser = parts[0][:-4] if parts[0].endswith("PROT") else parts[0]
    return "|".join([ser, parts[1], parts[2]])


def ticket_summary(rows, product="kalshi", stake_usd=5.0, fee=0.0, protected_picks=True):
    kept = [r for r in rows if r["action"] in ("KEEP", "FLAG")]
    errors = []
    tickers = [r["ticker"] + ":" + r["side"] for r in kept]
    if len(set(tickers)) != len(tickers):
        errors.append("DUPLICATE_LEG")
    pk = [k for k in (player_key(r) for r in kept) if k is not None]
    if len(set(pk)) != len(pk):
        errors.append("SAME_PLAYER_MULTI_RUNG")  # switch player, never a tighter rung
    if product == "kalshi" and protected_picks is not True:
        errors.append("PROTECTED_PICKS_OFF")
    if product == "dabble" and len(kept) != 16:
        errors.append("DABBLE_NOT_16")
    if not kept or any(r["p_leg"] is None for r in kept):
        errors.append("NO_PRICE")
        p = None
    else:
        p = 1.0
        for r in kept:
            p *= r["p_leg"]
    return {
        "schema": SCHEMA + ".ticket", "product": product, "legs_kept": len(kept),
        "legs_dropped": len(rows) - len(kept), "p_ticket": None if p is None else round(p, 6),
        "fee": fee,
        "break_even_multiplier": None if not p else round((1.0 / p) * (1.0 + fee), 3),
        "stake_usd": stake_usd,
        "fair_payout_usd": None if not p else round(stake_usd / p, 2),
        "games": len({r.get("game_id") for r in kept}),
        "protected_picks": protected_picks, "errors": errors, "ok": not errors,
    }


# ---------------------------------------------------------------- CLI
def load_jsonl(path):
    out = []
    if path:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    return out


def main():
    ap = argparse.ArgumentParser(description="CLA-712 shadow gate v2 (research only)")
    ap.add_argument("--legs", required=True, help="normalised legs JSONL (or e645 rows with --e645)")
    ap.add_argument("--e645", action="store_true", help="input rows are CLA-645 e645.jsonl rows")
    ap.add_argument("--product", default="research", choices=["research", "kalshi", "dabble"])
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--news", help="news JSONL attached to every leg (filtered per leg)")
    ap.add_argument("--book", help="devigged book polls JSONL with ticker and side keys")
    ap.add_argument("--stake-usd", type=float, default=5.0)
    ap.add_argument("--fee", type=float, default=0.0)
    ap.add_argument("--ticket", action="store_true", help="append one ticket summary row")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    legs = load_jsonl(a.legs)
    if a.e645:
        legs = [from645(r) for r in legs if r.get("a0") is not None and r.get("a1") is not None]
    news = load_jsonl(a.news) if a.news else None
    book_rows = load_jsonl(a.book) if a.book else None
    for L in legs:
        if news is not None:
            L["news"] = news
        if book_rows is not None:
            L["book"] = [b for b in book_rows
                         if b.get("ticker") == L["ticker"] and b.get("side", "yes") == L.get("side")]
    rows = [gate(L, a.product, a.floor) for L in legs]
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
        if a.ticket:
            fh.write(json.dumps(ticket_summary(rows, a.product, a.stake_usd, a.fee)) + "\n")


if __name__ == "__main__":
    main()

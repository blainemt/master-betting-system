#!/usr/bin/env python3
"""CLA-659 shadow gate: reverse-engineered top-trader rules x live sharp steam x injury news
x live in-game state. SHADOW ONLY: emits one JSON row per candidate leg and never changes
a pool, ticket, order or RFQ. No network, no DB, no credentials.

Decision vocabulary (ordered, first match wins):
  BLOCK_RULE       standing rule broken (sport, *PROT, NCAAB, player NO on Kalshi, ...)
  BLOCK_INPLAY     leg's game has started at submit time (phase recomputed here)
  HOLD_NEWS        injury/status change for the player or a teammate newer than the Kalshi
                   quote's last update, or inside the news window: wait for a re-quote
  HOLD_REQUOTE     Kalshi quote older than QUOTE_MAX_AGE_MIN, or width > MAX_WIDTH, or
                   one-sided book (bid < 0.30)
  BLOCK_STEAM      sharp-book move AGAINST our side >= STEAM_BLOCK_PP since the Kalshi
                   quote's last update and not absorbed by the Kalshi mid
  SHADOW_VETO      as-of sportsbook probability <= ask - VETO_GAP_PP (CLA-659 lead VT-659-1;
                   *PROT YES and NO legs 90-96c). Logged only until promoted.
  PASS             every evaluated check passed
  NOT_EVALUATED    a required input is missing (never treated as PASS)
Boosts: none. Every top-trader "buy" rule (book - ask >= 3 pp, 50-70c band, conviction
size, probe-then-maker) is null or untestable on disk; they are logged as fields only.
"""
import json, math, sys
from datetime import datetime, timezone

SCHEMA = "cla659.tt_live_leg.v1"
# --- frozen parameters (fit on tracked tight NBA legs, Dec 15-20, 2026; see report s4)
NB_SIZE = {"points": 8.0, "rebounds": 48.0, "assists": 512.0, "threes": 512.0}
LOGIT_SHIFT = {"yes": -0.2484, "no": 0.2724}
VETO_GAP_PP = 0.03
VETO_BAND = (0.90, 0.96)
# --- live/sharp thresholds carried from earlier briefs (report s5)
QUOTE_MAX_AGE_MIN = 90.0      # CLA-629 / CLA-607
MAX_WIDTH = 0.05              # CLA-652 (mid calibrated at width <= 5c), CLA-637
MIN_BID = 0.30                # CLA-637 one-sided book trap
STEAM_BLOCK_PP = 0.04         # CLA-640 unabsorbed steam >= 4c against
STEAM_ABSORB_FRAC = 0.75      # Kalshi mid moved >= 75% of the book move -> absorbed
NEWS_WINDOW_MIN = 20.0        # CLA-114 Kalshi lags ESPN 10-20 min
BOOK_MAX_AGE_MIN = 15.0       # book snapshot must be a fresh poll (diffed), not a cache mtime
CORE = {"nba", "nfl", "nhl", "ncaaf", "mlb", "ncaab"}


def _sig(z):
    return 1.0 / (1.0 + math.exp(-z))


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def nb_sf(n, mu, r):
    """P(X >= n), X ~ NB(mean mu, size r); pure python (no scipy) for portability."""
    if n <= 0:
        return 1.0
    p = r / (r + mu)
    lp = math.log(p)
    lq = math.log(1 - p) if p < 1 else -1e300
    cdf, k = 0.0, 0
    logpmf = r * lp  # k = 0
    while k <= n - 1:
        cdf += math.exp(logpmf)
        logpmf += math.log((k + r) / (k + 1)) + lq
        k += 1
    return max(0.0, 1.0 - cdf)


def solve_mu(n0, p0, r):
    lo, hi = 1e-3, 200.0
    p0 = min(max(p0, 0.02), 0.98)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if nb_sf(n0, mid, r) < p0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def book_asof_p(fam, side, rung_n, main_n, main_p_over):
    """Our-side probability for rung 'stat >= rung_n' from a two-way main line
    (main_p_over = power-devigged P(stat >= main_n))."""
    r = NB_SIZE.get(fam)
    if r is None or main_n is None or main_p_over is None:
        return None
    mu = solve_mu(main_n, main_p_over, r)
    p_yes = nb_sf(rung_n, mu, r)
    p = p_yes if side == "yes" else 1 - p_yes
    return _sig(_logit(p) + LOGIT_SHIFT[side])


def _ts(s):
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()


def evaluate(leg, now):
    """leg: dict (see report s6.1 input contract). now: epoch seconds at SUBMIT time."""
    out = {"schema": SCHEMA, "ticker": leg.get("ticker"), "side": leg.get("side"),
           "sport": leg.get("sport"), "evaluated_at": now, "checks": {}, "missing": []}
    ck, miss = out["checks"], out["missing"]
    sport, side, ask, bid = leg.get("sport"), leg.get("side"), leg.get("ask"), leg.get("bid")
    is_prop = bool(leg.get("is_player_prop"))
    # 1. standing rules
    rule = []
    if sport not in CORE:
        rule.append("non-core sport")
    if sport == "ncaab" and leg.get("venue") == "kalshi":
        rule.append("NCAAB excluded on live Kalshi tickets")
    if is_prop and side == "yes" and not leg.get("is_prot"):
        rule.append("YES player prop without *PROT")
    if is_prop and side == "no" and leg.get("venue") == "kalshi":
        rule.append("player NO ceiling not allowed on Kalshi")
    ck["rules"] = rule
    # 2. phase recomputed at submit
    start = _ts(leg.get("start_utc"))
    if start is None:
        miss.append("start_utc")
    ck["in_play"] = (start is not None and start <= now)
    # 3. news
    q_upd = _ts(leg.get("kalshi_quote_updated_utc"))
    news = _ts(leg.get("last_status_change_utc"))  # player or listed teammate, any source
    if q_upd is None:
        miss.append("kalshi_quote_updated_utc")
    ck["news_after_quote"] = bool(news is not None and q_upd is not None and news > q_upd)
    ck["news_recent"] = bool(news is not None and (now - news) / 60 < NEWS_WINDOW_MIN)
    if leg.get("injury_status") is None and is_prop:
        miss.append("injury_status")  # CLA-650: the pool gate fails open on None
    ck["player_out"] = str(leg.get("injury_status") or "").lower() in ("out", "injured reserve", "suspended", "doubtful")
    # 4. quote hygiene
    width = None if (ask is None or bid is None) else round(ask - bid, 4)
    ck["width"] = width
    ck["quote_age_min"] = None if q_upd is None else round((now - q_upd) / 60, 1)
    ck["requote"] = bool((ck["quote_age_min"] or 0) > QUOTE_MAX_AGE_MIN or (width is not None and width > MAX_WIDTH + 1e-9)
                         or (bid is not None and bid < MIN_BID))
    if bid is None:
        miss.append("bid")
    mid = None if width is None else (ask + bid) / 2
    # 5. steam since the Kalshi quote's last update (book p polled and diffed, our side)
    b_now, b_then = leg.get("book_p_now"), leg.get("book_p_at_quote")
    b_age = leg.get("book_poll_age_min")
    if b_now is None or b_then is None or b_age is None or b_age > BOOK_MAX_AGE_MIN:
        miss.append("fresh_book_path")
        ck["steam_against"] = None
    else:
        move = b_now - b_then
        mid_then = leg.get("kalshi_mid_at_quote")
        k_move = None if (mid is None or mid_then is None) else mid - mid_then
        absorbed = bool(k_move is not None and move < 0 and k_move <= STEAM_ABSORB_FRAC * move)
        ck["book_move"] = round(move, 4)
        ck["kalshi_move"] = None if k_move is None else round(k_move, 4)
        ck["steam_against"] = bool(move <= -STEAM_BLOCK_PP and not absorbed)
    # 6. as-of book veto (VT-659-1)
    pb = None
    if is_prop and sport == "nba":
        pb = book_asof_p(leg.get("fam"), side, leg.get("rung_n"), leg.get("book_main_n"), leg.get("book_main_p_over"))
        bts = _ts(leg.get("book_main_ts"))
        if pb is not None and (bts is None or (q_upd is not None and bts > now)):
            pb = None  # never use a book stamp later than the decision time
    ck["book_asof_p"] = None if pb is None else round(pb, 4)
    ck["book_gap"] = None if (pb is None or ask is None) else round(pb - ask, 4)
    in_band = ask is not None and VETO_BAND[0] <= ask < VETO_BAND[1]
    ck["veto_eligible"] = bool(in_band and ((side == "yes" and leg.get("is_prot")) or side == "no"))
    ck["veto"] = bool(ck["veto_eligible"] and ck["book_gap"] is not None and ck["book_gap"] <= -VETO_GAP_PP)
    # 7. logged-only top-trader fields (no decision effect)
    out["tt_fields"] = {"entry_band_50_70": ask is not None and 0.50 <= ask <= 0.70,
                        "under_30c": ask is not None and ask < 0.30,
                        "swisstony_buy": ck["book_gap"] is not None and ck["book_gap"] >= 0.03,
                        "leg_p_of_record": mid if mid is not None else ask}
    # decision
    if rule:
        d = "BLOCK_RULE"
    elif ck["in_play"]:
        d = "BLOCK_INPLAY"
    elif ck["player_out"]:
        d = "BLOCK_RULE"
        ck["rules"].append("player listed out/doubtful")
    elif ck["news_after_quote"] or ck["news_recent"]:
        d = "HOLD_NEWS"
    elif ck["requote"]:
        d = "HOLD_REQUOTE"
    elif ck.get("steam_against"):
        d = "BLOCK_STEAM"
    elif ck["veto"]:
        d = "SHADOW_VETO"
    elif any(m in miss for m in ("start_utc", "kalshi_quote_updated_utc", "bid", "injury_status")):
        d = "NOT_EVALUATED"
    else:
        d = "PASS"
    out["decision"] = d
    out["steam_evaluated"] = "fresh_book_path" not in miss
    return out


def lint_dabble(slip):
    legs = slip.get("legs") or []
    probs = []
    if len(legs) != 16:
        probs.append("Dabble slip must have exactly 16 legs (has %d)" % len(legs))
    if any(l.get("sport") not in CORE for l in legs):
        probs.append("non-core sport on slip")
    return probs


def lint_ticket(t):
    probs = []
    if not t.get("protected_picks"):
        probs.append("Protected Picks off")
    for l in t.get("legs") or []:
        if l.get("is_player_prop") and l.get("side") == "yes" and not l.get("is_prot"):
            probs.append("YES prop without *PROT: %s" % l.get("ticker"))
        if l.get("sport") == "ncaab":
            probs.append("NCAAB leg: %s" % l.get("ticker"))
    teams = {}
    for l in t.get("legs") or []:
        if l.get("sport") == "nhl" and l.get("team"):
            teams[l["team"]] = teams.get(l["team"], 0) + 1
    probs += ["NHL same-team cap 2 exceeded: %s" % k for k, v in teams.items() if v > 2]
    return probs


def _selftest():
    now = datetime(2026, 12, 20, 1, 0, tzinfo=timezone.utc).timestamp()
    base = {"ticker": "KXNBAPTSPROT-X-1", "side": "yes", "sport": "nba", "venue": "kalshi", "is_player_prop": True,
            "is_prot": True, "fam": "rebounds", "rung_n": 6, "book_main_n": 9, "book_main_p_over": 0.50,
            "book_main_ts": now - 9 * 3600, "ask": 0.93, "bid": 0.91, "start_utc": now + 3 * 3600,
            "kalshi_quote_updated_utc": now - 10 * 60, "kalshi_mid_at_quote": 0.92, "injury_status": "active",
            "book_p_now": 0.92, "book_p_at_quote": 0.92, "book_poll_age_min": 3}
    r = evaluate(dict(base), now)
    assert r["decision"] in ("PASS", "SHADOW_VETO"), r
    p = book_asof_p("rebounds", "yes", 6, 9, 0.5)
    assert 0.80 < p < 0.97, p
    assert evaluate(dict(base, start_utc=now - 60), now)["decision"] == "BLOCK_INPLAY"
    assert evaluate(dict(base, is_prot=False), now)["decision"] == "BLOCK_RULE"
    assert evaluate(dict(base, last_status_change_utc=now - 5 * 60), now)["decision"] == "HOLD_NEWS"
    assert evaluate(dict(base, kalshi_quote_updated_utc=now - 120 * 60, last_status_change_utc=None), now)["decision"] == "HOLD_REQUOTE"
    assert evaluate(dict(base, bid=0.25), now)["decision"] == "HOLD_REQUOTE"
    st = evaluate(dict(base, book_p_now=0.86, book_p_at_quote=0.92), now)
    assert st["decision"] == "BLOCK_STEAM", st
    ab = evaluate(dict(base, book_p_now=0.86, book_p_at_quote=0.92, kalshi_mid_at_quote=0.97), now)
    assert ab["decision"] != "BLOCK_STEAM", ab  # Kalshi mid moved 5c of a 6c book move: absorbed
    ne = evaluate(dict(base, book_p_now=None), now)
    assert ne["steam_evaluated"] is False and ne["decision"] in ("PASS", "SHADOW_VETO")
    v = evaluate(dict(base, fam="points", rung_n=15, book_main_n=22, book_main_p_over=0.5), now)
    assert v["checks"]["veto_eligible"] and v["checks"]["book_gap"] is not None
    hi = evaluate(dict(base, ask=0.97, bid=0.96), now)
    assert hi["checks"]["veto_eligible"] is False
    assert evaluate(dict(base, injury_status=None), now)["decision"] in ("NOT_EVALUATED", "SHADOW_VETO")
    assert lint_dabble({"legs": [{"sport": "nba"}] * 15})
    assert not lint_dabble({"legs": [{"sport": "nba"}] * 16})
    assert lint_ticket({"protected_picks": True, "legs": [{"sport": "nhl", "team": "BOS"}] * 3})
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        _selftest()
    elif len(sys.argv) > 2:
        now = float(sys.argv[2]) if len(sys.argv) > 3 else datetime.now(timezone.utc).timestamp()
        for line in open(sys.argv[1]):
            print(json.dumps(evaluate(json.loads(line), now)))
    else:
        print("usage: cla659_tt_live_gate.py --selftest | <legs.jsonl> <now_epoch>")

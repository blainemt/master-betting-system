"""CLA-679 shadow gate v2 for Kalshi RFQ tickets and Dabble slips (schema cla679.rfq_live_gate.v2).

UNEXECUTED PORT. python3 was refused in the CLA-679 runner (2026-12-28), so this file and
test_cla679_rfq_live_gate_v2.py have never been run. The CLA-679 numbers came from inline jq
(see README.md). Pure functions, stdlib only: no I/O, no network, no API, no RFQ, no orders.
Shadow only: `promotes` is always False and nothing here gates live placement.

Layers (each reason carries one):
  B  build / standing order   -> decides build_verdict (REBUILD vs BUILD_OK)
  C  clock (trusted start)    W  width / anchor          N  news (injury)
  S  sharp-book steam         K  Kalshi path since build
Leg states, ordered: PASS < FLAG < NOT_EVALUATED < REQUOTE < SWAP < BLOCK.
Ticket live verdicts, ordered: ACCEPT_OK < WARN < TRIM < DEFER < REFUSE; final verdict is
REBUILD when the build layer fails, else the live verdict.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA = "cla679.rfq_live_gate.v2"

# ---------------------------------------------------------------- constants
EPS = 1e-6
MAX_SPREAD_C = 5                    # BLOCK when round(spread*100, 6) >= 5
EMPTY_BID = 0.30                    # anchor = mid if bid >= 0.30 else ask
PROT_MIN_ASK = 0.96                 # *PROT YES passes when ask >= 0.96 - EPS
MIN_START_MIN = 10                  # leg starting within 10 min (inclusive) -> BLOCK
WINDOW_PREF_MAX_MIN = 480           # earliest leg >= 8 h out -> WARN
WINDOW_WARN_MAX_MIN = 720           # any leg >= 12 h out -> DEFER
HIDDEN_BUDGET = -math.log(0.70)     # sum ln(ask/anchor) above this -> TRIM
EV_MID_WARN = 0.30                  # $ per $1 all-in at the mid
STEAM_FLAG_PP = 2
STEAM_ACT_PP = 4
CATCHUP_WAIT_MIN = 20
SHARP_GAME_MAX_AGE_MIN = 20         # measured from the book's own last_update
SHARP_PROP_MAX_AGE_MIN = 60
INJ_SNAPSHOT_MAX_MIN = 180
REREAD_MAX_S = 15
REREAD_MOVE_C = 2
KALSHI_DROP_C = 5
KNEE_POSTED = 3000
NHL_GOALIE_PT_HOUR = 14.5           # Dabble NHL slates finalize after 2:30 PM PT
MIN_FILL_RATIO = 0.5
CURVE_B = (0.0802, 0.0289, 0.5339)  # CLA-639 K0 fit: lm = ln(posted/fill)
CURVE_KNEE = 300.0
PLATEAU_FILL = 800.0
DABBLE_LEGS = 16

CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
SPORT_ALIASES = {"NCAAMB": "NCAAB", "CBB": "NCAAB", "NCAAM": "NCAAB", "CFB": "NCAAF",
                 "NCAAFB": "NCAAF", "BASKETBALL_NBA": "NBA", "ICEHOCKEY_NHL": "NHL",
                 "AMERICANFOOTBALL_NFL": "NFL", "BASEBALL_MLB": "MLB"}
TRUSTED_START_SOURCES = ("odds_api_commence", "tracker_tip", "espn")
TEAM_SERIES = {"GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "ML", "MONEYLINE", "1HSPREAD",
               "1HTOTAL", "1HWINNER", "F5TOTAL", "F5SPREAD", "RL", "PL", "OT"}
PLAYER_SERIES = {"PTS", "REB", "AST", "3PT", "STL", "BLK", "PRA", "PR", "PA", "RA", "2D", "3D",
                 "DD", "TD", "SOG", "GOAL", "GOALS", "SAVES", "SAVE", "HIT", "HITS", "KS", "K",
                 "TB", "HR", "RBI", "OUTS", "RSHYDS", "RECYDS", "PASSYDS", "PASSTDS", "REC",
                 "ANYTD", "RUSHYDS", "RECEPTIONS", "SACKS", "PTSNHL"}
SPORT_TOKENS = ("NCAAMB", "NCAAFB", "NCAAF", "NCAAB", "NBA", "NFL", "NHL", "MLB")

LEG_ORDER = ["PASS", "FLAG", "NOT_EVALUATED", "REQUOTE", "SWAP", "BLOCK"]
TICKET_ORDER = ["ACCEPT_OK", "WARN", "TRIM", "DEFER", "REFUSE"]


# ---------------------------------------------------------------- helpers
def _rank(state: str) -> int:
    return LEG_ORDER.index(state)


def _worst(states: Iterable[str], order: Sequence[str]) -> str:
    out = order[0]
    for s in states:
        if order.index(s) > order.index(out):
            out = s
    return out


def _f(x: Any) -> Optional[float]:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def parse_ts(x: Any) -> Optional[float]:
    """Epoch seconds from an epoch number or an ISO string ('Z' or '+00:00')."""
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def hour_pt(ts: float) -> float:
    """Pacific hour of day; PST (UTC-8), valid for the December slates this was built on."""
    return ((ts - 28800) % 86400) / 3600.0


def norm_sport(s: Any) -> str:
    u = str(s or "").upper()
    return SPORT_ALIASES.get(u, u)


def series_of(ticker: str) -> str:
    return (ticker or "").split("-")[0].upper()


def is_prot_ticker(ticker: str) -> bool:
    return "PROT" in series_of(ticker)


def series_stat(ticker: str) -> str:
    """'KXNBA2DPROT' -> '2D'; 'KXNHLSPREAD' -> 'SPREAD'."""
    s = series_of(ticker)
    if s.startswith("KX"):
        s = s[2:]
    for tok in SPORT_TOKENS:
        if s.startswith(tok):
            s = s[len(tok):]
            break
    return s.replace("PROT", "")


def is_player_leg(leg: Mapping[str, Any]) -> bool:
    """Explicit is_player wins; else series stat; unknown series fail closed as player."""
    if leg.get("is_player") is not None:
        return bool(leg["is_player"])
    stat = series_stat(leg.get("ticker", ""))
    if stat in TEAM_SERIES:
        return False
    if stat in PLAYER_SERIES:
        return True
    return True  # unknown series: treated as player so the NO / *PROT rules fail closed


def anchor_p(ask: Optional[float], bid: Optional[float]) -> Dict[str, Any]:
    """Probability anchor: mid when bid >= 0.30 and bid <= ask, else ask (flagged)."""
    if ask is None:
        return {"anchor": None, "flag": "NO_ASK"}
    if bid is None:
        return {"anchor": ask, "flag": "ASK_ONLY_ANCHOR"}
    if bid > ask + EPS:
        return {"anchor": ask, "flag": "CROSSED_BOOK"}
    if bid >= EMPTY_BID - EPS:
        return {"anchor": (ask + bid) / 2.0, "flag": None}
    return {"anchor": ask, "flag": "EMPTY_BID_ASK_ANCHOR"}


def curve_fill(posted: float) -> float:
    """Expected maker fill multiple from posted multiple, capped at the plateau."""
    if posted is None or posted <= 1:
        return posted
    lnf = math.log(posted)
    lm = CURVE_B[0] + CURVE_B[1] * lnf + CURVE_B[2] * max(0.0, lnf - math.log(CURVE_KNEE))
    return min(posted * math.exp(-lm), PLATEAU_FILL)


def _r(reasons: List[dict], layer: str, state: str, text: str) -> None:
    reasons.append({"layer": layer, "state": state, "text": text})


# ---------------------------------------------------------------- leg layers
def _layer_b(leg, venue, reasons):
    sport = norm_sport(leg.get("sport"))
    side = str(leg.get("side") or "yes").lower()
    player = is_player_leg(leg)
    prot = bool(leg.get("prot")) if leg.get("prot") is not None else is_prot_ticker(leg.get("ticker", ""))
    ask = _f(leg.get("side_ask"))
    if sport not in CORE6:
        _r(reasons, "B", "BLOCK", "sport %s not in core 6" % (sport or "?"))
    if sport == "NCAAB" and venue == "kalshi":
        _r(reasons, "B", "BLOCK", "NCAAB excluded from Kalshi tickets (allowed on Dabble)")
    if player and side == "no":
        _r(reasons, "B", "BLOCK", "player NO ceiling (standing order)")
    if venue == "kalshi" and player and side == "yes":
        if not prot:
            _r(reasons, "B", "BLOCK", "YES player prop without *PROT")
        elif ask is None or ask < PROT_MIN_ASK - EPS:
            _r(reasons, "B", "SWAP", "*PROT YES ask %s < 0.96: switch player, never a tighter rung"
               % ("?" if ask is None else "%.3f" % ask))
    return player, prot, side


def _layer_c(leg, now_ts, trusted_starts, pregame_ticket, reasons):
    rec = parse_ts(leg.get("start_utc"))
    src = str(leg.get("start_source") or "")
    trusted = any(src.startswith(t) for t in TRUSTED_START_SOURCES)
    lookup = parse_ts((trusted_starts or {}).get(leg.get("game_key"))) if trusted_starts else None
    start, shift = None, None
    if trusted and rec is not None:
        start = rec
        if lookup is not None:
            shift = (rec - lookup) / 60.0
    elif lookup is not None:
        start = lookup
        if rec is not None:
            shift = (rec - lookup) / 60.0
        src = src or "unknown"
    clock = {"start_source": src or None, "trusted": start is not None, "shift_min": shift,
             "start_ts": start}
    if start is None:
        _r(reasons, "C", "NOT_EVALUATED", "no trusted start (source %s); fail closed -> ticket DEFER"
           % (src or "missing"))
        return None, clock
    m = (start - now_ts) / 60.0
    if m <= EPS and pregame_ticket:
        _r(reasons, "C", "BLOCK", "game started (pregame ticket)")
    elif m < MIN_START_MIN + EPS and m > EPS:
        _r(reasons, "C", "BLOCK", "starts within %d min (%.1f)" % (MIN_START_MIN, m))
    if shift is not None and abs(shift) > 1:
        _r(reasons, "C", "PASS", "recorded start shifted %.0f min vs trusted start" % shift)
    return m, clock


def _layer_w(leg, reasons):
    ask, bid = _f(leg.get("side_ask")), _f(leg.get("side_bid"))
    a = anchor_p(ask, bid)
    anc = a["anchor"]
    if ask is None:
        _r(reasons, "W", "NOT_EVALUATED", "no ask recorded")
        return None, None
    if bid is None:
        _r(reasons, "W", "NOT_EVALUATED", "no bid recorded: width unknown (neither wide nor tight)")
    else:
        spread = _f(leg.get("spread"))
        if spread is None:
            spread = ask - bid
        if a["flag"] == "CROSSED_BOOK":
            _r(reasons, "W", "FLAG", "bid above ask: anchor = ask")
        elif round(spread * 100, 6) >= MAX_SPREAD_C:
            _r(reasons, "W", "BLOCK", "side spread %.0fc >= %dc" % (spread * 100, MAX_SPREAD_C))
        if a["flag"] == "EMPTY_BID_ASK_ANCHOR":
            _r(reasons, "W", "FLAG", "bid < 30c: anchor = ask")
    hidden = math.log(ask / anc) if (anc and ask) else 0.0
    return anc, hidden


def _layer_n(leg, player, prot, side, reasons):
    if not player:
        return
    inj = leg.get("injury") or {}
    tier = str(inj.get("tier") or "").strip().lower()
    age = _f(inj.get("snapshot_age_min"))
    if tier in ("out", "doubtful"):
        _r(reasons, "N", "SWAP", "player %s: swap to another player" % tier)
        return
    if age is None or age >= INJ_SNAPSHOT_MAX_MIN - EPS:
        if prot and side == "yes":
            _r(reasons, "N", "REQUOTE", "injury snapshot missing or >= 180 min: *PROT floor fails closed")
        else:
            _r(reasons, "N", "NOT_EVALUATED", "injury snapshot missing or >= 180 min")
    elif tier == "questionable":
        _r(reasons, "N", "REQUOTE", "questionable: confirm status, re-quote")
    if inj.get("teammate_out_since_build"):
        _r(reasons, "N", "REQUOTE", "teammate ruled out since build: re-quote (Kalshi lags 10-20 min)")


def _sharp_fresh(age, max_age):
    return age is not None and age <= max_age + EPS


def _layer_s(leg, reasons):
    sh = leg.get("sharp") or {}
    kind = str(sh.get("kind") or "none").lower()
    booster = bool(leg.get("booster"))
    miss_state = "REQUOTE" if booster else "NOT_EVALUATED"
    out = {"kind": kind, "steam_pp": None, "kalshi_move_pp": None, "unabsorbed_pp": None}
    if kind not in ("direct", "derived"):
        _r(reasons, "S", miss_state, "no sharp read (steam NOT_EVALUATED, not PASS)")
        return out
    max_age = SHARP_PROP_MAX_AGE_MIN if sh.get("market_class") == "prop" else SHARP_GAME_MAX_AGE_MIN
    now_p, b_p = _f(sh.get("now")), _f(sh.get("at_build"))
    fresh = _sharp_fresh(_f(sh.get("now_age_min")), max_age) and _sharp_fresh(_f(sh.get("build_age_min")), max_age)
    same = sh.get("same_derivation", True)
    mid_now, mid_b = _f(leg.get("mid_now")), _f(leg.get("mid_at_build"))
    if kind == "derived" and now_p is not None and mid_now is not None:
        _r(reasons, "S", "PASS", "DERIVED_LEVEL_GAP %+.1f pp (logged, never used)" % ((now_p - mid_now) * 100))
    if now_p is None or b_p is None or not fresh or not same or mid_now is None or mid_b is None:
        _r(reasons, "S", miss_state, "sharp or Kalshi reads missing/stale (book last_update age)")
        return out
    steam = (now_p - b_p) * 100.0
    kmove = (mid_now - mid_b) * 100.0
    un = steam - kmove
    out.update(steam_pp=steam, kalshi_move_pp=kmove, unabsorbed_pp=un)
    if un <= -STEAM_ACT_PP + EPS:
        waited = _f(leg.get("waited_min")) or 0.0
        if waited >= CATCHUP_WAIT_MIN - EPS:
            _r(reasons, "S", "SWAP", "unabsorbed steam %.1f pp after %.0f min wait: swap" % (un, waited))
        else:
            _r(reasons, "S", "REQUOTE", "unabsorbed steam %.1f pp: wait up to 20 min for Kalshi catch-up" % un)
    elif un <= -STEAM_FLAG_PP + EPS:
        _r(reasons, "S", "FLAG", "steam against %.1f pp" % un)
    elif un >= STEAM_FLAG_PP - EPS:
        _r(reasons, "S", "PASS", "favourable steam %+.1f pp logged only, never a boost" % un)
    return out


def _layer_k(leg, reasons):
    mid_now, mid_b = _f(leg.get("mid_now")), _f(leg.get("mid_at_build"))
    if mid_now is None or mid_b is None:
        return None
    drop = (mid_b - mid_now) * 100.0
    if drop >= KALSHI_DROP_C - EPS:
        _r(reasons, "K", "REQUOTE", "Kalshi mid fell %.1fc since build" % drop)
    return drop


def gate_leg(leg: Mapping[str, Any], now_ts: float, *, venue: str = "kalshi",
             trusted_starts: Optional[Mapping[str, Any]] = None, pregame_ticket: bool = True) -> dict:
    reasons: List[dict] = []
    player, prot, side = _layer_b(leg, venue, reasons)
    m, clock = _layer_c(leg, now_ts, trusted_starts, pregame_ticket, reasons)
    anc, hidden = _layer_w(leg, reasons)
    _layer_n(leg, player, prot, side, reasons)
    steam = _layer_s(leg, reasons)
    kdrop = _layer_k(leg, reasons)
    verdict = _worst([r["state"] for r in reasons], LEG_ORDER)
    return {"ticker": leg.get("ticker"), "side": side, "verdict": verdict, "reasons": reasons,
            "player": player, "prot": prot, "booster": bool(leg.get("booster")),
            "ask": _f(leg.get("side_ask")), "anchor": anc, "hidden": hidden, "m_true": m,
            "clock": clock, "steam": steam, "kalshi_drop_c": kdrop}


# ---------------------------------------------------------------- ticket
def _has(lr: Sequence[dict], layer: str, state: str) -> bool:
    return any(r["layer"] == layer and r["state"] == state for g in lr for r in g["reasons"])


def gate_ticket(leg_results: Sequence[dict], ticket: Mapping[str, Any], now_ts: float) -> dict:
    venue = ticket.get("venue", "kalshi")
    reasons: List[dict] = []
    tr = lambda st, layer, text: reasons.append({"layer": layer, "state": st, "text": text})
    n = len(leg_results)

    b_fail = any(r["layer"] == "B" and r["state"] in ("SWAP", "BLOCK") for g in leg_results for r in g["reasons"])
    build_verdict = "REBUILD" if b_fail else "BUILD_OK"

    ms = [g["m_true"] for g in leg_results if g["m_true"] is not None]
    m_first = min(ms) if ms else None
    share12 = (sum(1 for m in ms if m >= WINDOW_WARN_MAX_MIN - EPS) / len(ms)) if ms else None

    # REFUSE
    if _has(leg_results, "C", "BLOCK") and any("game started" in r["text"] for g in leg_results for r in g["reasons"]):
        tr("REFUSE", "C", "a leg is already in play on a pregame ticket")
    if venue == "dabble" and n != DABBLE_LEGS:
        tr("REFUSE", "B", "Dabble slip has %d legs; must be exactly 16" % n)

    H = sum(g["hidden"] or 0.0 for g in leg_results)
    pi_ask = math.exp(sum(math.log(g["ask"]) for g in leg_results if g["ask"])) if n else None
    pi_anc = math.exp(sum(math.log(g["anchor"]) for g in leg_results if g["anchor"])) if n else None
    posted = _f(ticket.get("posted")) or ((1.0 / pi_ask) if pi_ask else None)
    target = _f(ticket.get("target_multiple"))
    qm = _f(ticket.get("quote_mult"))
    curve = _f(ticket.get("curve_mult")) or (curve_fill(posted) if posted else None)
    stake, fee = _f(ticket.get("stake")), _f(ticket.get("fee"))
    ev = None
    if venue == "kalshi":
        if qm is not None and target is not None and qm < target * MIN_FILL_RATIO - EPS:
            tr("REFUSE", "Q", "quote %.1fx below 50%% of target %.0fx" % (qm, target))
        if qm is not None and curve and qm < curve * MIN_FILL_RATIO - EPS:
            tr("REFUSE", "Q", "quote %.1fx under half the curve (%.1fx): maker outlier, re-RFQ" % (qm, curve))
        qts = parse_ts(ticket.get("quote_created_ts"))
        for sib in ticket.get("siblings") or []:
            st, sq, sts = _f(sib.get("target")), _f(sib.get("quote_mult")), parse_ts(sib.get("quote_created_ts"))
            if (qm is not None and st is not None and target is not None and sq is not None
                    and st < target - EPS and sib.get("filled") and qts is not None and sts is not None
                    and sts <= qts + EPS and sq >= qm - EPS):
                tr("REFUSE", "Q", "DOMINATED_RUNG: %.0fx sibling filled at %.1fx >= this quote %.1fx" % (st, sq, qm))
        if qm is not None and pi_anc is not None:
            fr = (fee / stake) if (stake and fee is not None) else 0.0
            ev = qm * pi_anc * (1.0 - fr)

    # DEFER
    if _has(leg_results, "C", "NOT_EVALUATED"):
        tr("DEFER", "C", "leg clock untrusted: fetch a trusted start first")
    if share12 is not None and share12 > 0:
        tr("DEFER", "W", "%.0f%% of legs start 12 h+ out (wait until inside T-12h)" % (share12 * 100))
    if any(r["layer"] == "C" and r["state"] == "BLOCK" and "within" in r["text"] for g in leg_results for r in g["reasons"]):
        tr("DEFER", "C", "earliest leg inside T-10 min")
    if any(g["verdict"] == "REQUOTE" or any(r["state"] == "REQUOTE" for r in g["reasons"]) for g in leg_results):
        tr("DEFER", "N/S/K", "leg(s) need a re-quote")
    if any(r["layer"] in ("N", "S") and r["state"] == "SWAP" for g in leg_results for r in g["reasons"]):
        tr("DEFER", "N/S", "news/steam swap needed before the RFQ")
    if venue == "kalshi":
        rr = ticket.get("reread")
        if not rr:
            tr("DEFER", "R", "no leg re-read before accept")
        else:
            age = _f(rr.get("age_s"))
            asks = rr.get("asks") or {}
            covered = [g for g in leg_results if g["ticker"] in asks]
            if age is None or age > REREAD_MAX_S + EPS:
                tr("DEFER", "R", "re-read age %s s (> 15 s or missing)" % ("?" if age is None else "%.1f" % age))
            if not covered:
                tr("DEFER", "R", "re-read covers no ticket leg")
            for g in covered:
                na = _f(asks[g["ticker"]])
                if na is not None and g["ask"] is not None and abs(na - g["ask"]) * 100 >= REREAD_MOVE_C - EPS:
                    tr("DEFER", "R", "%s ask moved %.0fc since build" % (g["ticker"], (na - g["ask"]) * 100))
                    break
    if venue == "dabble" and ticket.get("slate_has_nhl") and hour_pt(now_ts) < NHL_GOALIE_PT_HOUR - EPS:
        tr("DEFER", "N", "NHL slate: finalize after the ~2:30 PM PT goalie report")

    # TRIM
    if venue == "kalshi":
        if H > HIDDEN_BUDGET + EPS:
            tr("TRIM", "W", "hidden spread %.3f > budget %.3f (prod anchor/ask %.2f < 0.70)" % (H, HIDDEN_BUDGET, math.exp(-H)))
        if posted is not None and posted > KNEE_POSTED + EPS:
            tr("TRIM", "Q", "posted %.0fx above the ~3,000x knee" % posted)
        if _has(leg_results, "W", "BLOCK"):
            tr("TRIM", "W", "drop or swap legs with 5c+ spreads")

    # WARN
    if m_first is not None and m_first >= WINDOW_PREF_MAX_MIN - EPS:
        tr("WARN", "W", "earliest leg %.0f min out (preferred window T-8h..T-1h)" % m_first)
    if ev is not None and ev < EV_MID_WARN - EPS:
        tr("WARN", "Q", "EV at the mid $%.2f per $1 all-in" % ev)
    if any(r["state"] == "FLAG" for g in leg_results for r in g["reasons"]):
        tr("WARN", "S/W", "leg flag(s)")
    if any(r["state"] == "NOT_EVALUATED" and r["layer"] != "C" and not g["booster"] for g in leg_results for r in g["reasons"]):
        tr("WARN", "W/N/S", "leg check(s) NOT_EVALUATED")

    live = _worst([r["state"] for r in reasons], TICKET_ORDER)
    return {"verdict": "REBUILD" if b_fail else live, "build_verdict": build_verdict, "live_verdict": live,
            "reasons": reasons, "H": H, "pi_anchor_over_ask": (pi_anc / pi_ask) if (pi_anc and pi_ask) else None,
            "posted": posted, "curve_mult": curve, "quote_mult": qm, "target": target,
            "ev_per_dollar_mid_allin": ev, "m_first_true": m_first, "share_over_12h": share12}


# ---------------------------------------------------------------- trim plan
def trim_plan(legs: Sequence[Mapping[str, Any]], target: float) -> dict:
    """Drop legs with the highest hidden cost per log-multiple while posted stays >= target.
    Each leg needs 'ask' and 'anchor'. Falls back to a two-ticket split (CLA-670)."""
    def cost(l):
        a, c = float(l["ask"]), float(l["anchor"])
        return math.log(a / c) / (-math.log(a)) if 0 < a < 1 else 0.0
    keep = list(legs)
    dropped = []
    H = lambda ls: sum(math.log(float(l["ask"]) / float(l["anchor"])) for l in ls)
    post = lambda ls: math.exp(-sum(math.log(float(l["ask"])) for l in ls)) if ls else 1.0
    for l in sorted(legs, key=cost, reverse=True):
        if H(keep) <= HIDDEN_BUDGET + EPS:
            break
        trial = [x for x in keep if x is not l]
        if post(trial) >= target - EPS:
            keep, dropped = trial, dropped + [l]
    if H(keep) <= HIDDEN_BUDGET + EPS:
        return {"action": "TRIM" if dropped else "NONE", "keep": keep, "dropped": dropped,
                "H": H(keep), "posted": post(keep)}
    a, b = [], []
    for l in sorted(legs, key=lambda x: -math.log(float(x["ask"])), reverse=True):
        (a if -sum(math.log(float(x["ask"])) for x in a) <= -sum(math.log(float(x["ask"])) for x in b) else b).append(l)
    return {"action": "SPLIT", "tickets": [{"legs": a, "H": H(a), "posted": post(a)},
                                            {"legs": b, "H": H(b), "posted": post(b)}]}


# ---------------------------------------------------------------- shadow row
def shadow_row(legs: Sequence[Mapping[str, Any]], ticket: Mapping[str, Any], now_ts: float, *,
               trusted_starts: Optional[Mapping[str, Any]] = None) -> dict:
    venue = ticket.get("venue", "kalshi")
    lr = [gate_leg(l, now_ts, venue=venue, trusted_starts=trusted_starts,
                   pregame_ticket=not ticket.get("live_ticket", False)) for l in legs]
    t = gate_ticket(lr, ticket, now_ts)
    clocks = [g["clock"] for g in lr]
    shifts = [c["shift_min"] for c in clocks if c["shift_min"] is not None]
    srcs = sorted({c["start_source"] or "missing" for c in clocks})
    counts = {s: sum(1 for g in lr if g["verdict"] == s) for s in LEG_ORDER}
    return {
        "schema": SCHEMA, "mode": "shadow", "promotes": False,
        "as_of_utc": datetime.fromtimestamp(now_ts, timezone.utc).isoformat(),
        "slate_date": ticket.get("slate_date"), "wave": ticket.get("wave"),
        "ticket_id": ticket.get("ticket_id"), "venue": venue,
        "verdict": t["verdict"], "build_verdict": t["build_verdict"], "live_verdict": t["live_verdict"],
        "reasons": t["reasons"], "counts": counts,
        "clock": {"start_source": srcs, "trusted": all(c["trusted"] for c in clocks) if clocks else False,
                  "shift_min": (max(shifts, key=abs) if shifts else None)},
        "window": {"m_first_true": t["m_first_true"], "share_over_12h": t["share_over_12h"],
                   "hour_pt": round(hour_pt(now_ts), 3)},
        "hidden": {"H": t["H"], "budget": HIDDEN_BUDGET, "pi_anchor_over_ask": t["pi_anchor_over_ask"]},
        "quote": {"target": t["target"], "quote_mult": t["quote_mult"], "curve_mult": t["curve_mult"],
                  "posted": t["posted"]},
        "ev_per_dollar_mid_allin": t["ev_per_dollar_mid_allin"],
        "legs": [{"ticker": g["ticker"], "side": g["side"], "verdict": g["verdict"],
                  "reasons": g["reasons"], "anchor": g["anchor"], "hidden": g["hidden"],
                  "m_true": g["m_true"], "steam": g["steam"], "kalshi_drop_c": g["kalshi_drop_c"]}
                 for g in lr],
    }

"""BP-92: shared requote loop, tag cap, per-leg probability floor and ladder-inversion
helpers for the Kalshi placers (research/live_snipe/fast_parlay_placer.py and
scripts/place_combo.py).

Pure decision helpers plus one RFQ loop that talks to Kalshi only through a caller
supplied request(method, path, body) callable, so tests drive it with a mock.

Defaults (all configurable by the callers):
  * requote: up to 3 RFQ rounds or 60 s total, whichever comes first;
    a round-1 best quote with fill_over_fair >= 0.85 is accepted immediately.
  * tag cap: stop adding legs once the posted multiple reaches 1.25 x the tag.
  * per-leg probability floor: model_p >= 0.85; fallback is also 0.85.
There is no quote-rejection floor here: the loop always returns the best quote it
saw, so a ticket is never left unfilled because of requoting.
"""
from __future__ import annotations

import math
import time
from typing import Any, Callable, Iterable, Mapping, Optional, Sequence

TRADE = "/trade-api/v2"

DEFAULT_REQUOTE_ROUNDS = 3
DEFAULT_REQUOTE_TIME_CAP_S = 60.0
DEFAULT_EARLY_ACCEPT_FILL_FAIR = 0.85
EARLY_ACCEPT_FEE_GAP = 0.05  # RT-20261230-03: fallback haircut when no all-in multiple is computable
DEFAULT_TAG_CAP_RATIO = 1.25
DEFAULT_PROB_FLOOR = 0.85
FALLBACK_PROB_FLOOR = 0.85
DEFAULT_TIER_BUILD_RATIO = 1.0


def _f(x: Any) -> Optional[float]:
    if x in (None, ""):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def side_of(leg: Mapping[str, Any]) -> str:
    return str(leg.get("side") or "yes").strip().lower()


def leg_key(leg: Mapping[str, Any]) -> tuple:
    return (str(leg.get("ticker") or leg.get("market_ticker") or ""), side_of(leg))


def game_of(leg: Mapping[str, Any]) -> str:
    if leg.get("game_key"):
        return str(leg["game_key"])
    ev = str(leg.get("event_ticker") or leg.get("ticker") or "")
    parts = ev.split("-")
    if len(parts) >= 2:
        return parts[1]
    parts = str(leg.get("ticker") or "").split("-")
    return parts[1] if len(parts) >= 2 else ev


def side_ask_of(leg: Mapping[str, Any]) -> Optional[float]:
    for k in ("side_ask", "ask", "ask_at_place"):
        v = _f(leg.get(k))
        if v is not None and v > 0:
            return v
    side = side_of(leg)
    for k in (("yes_ask", "yes_ask_dollars") if side == "yes" else ("no_ask", "no_ask_dollars")):
        v = _f(leg.get(k))
        if v is not None and v > 0:
            return v
    return None


def model_p_of(leg: Mapping[str, Any]) -> Optional[float]:
    """Our model probability for the leg's side. Never falls back to the market price."""
    return _f(leg.get("model_p"))


def leg_prob(leg: Mapping[str, Any]) -> float:
    """Ranking probability: model_p when present, else the side ask (ranking only)."""
    mp = model_p_of(leg)
    if mp is not None:
        return mp
    a = side_ask_of(leg)
    return a if a is not None else 0.0


def posted_multiplier(legs: Sequence[Mapping[str, Any]]) -> Optional[float]:
    p = 1.0
    for l in legs:
        a = side_ask_of(l)
        if a is None:
            return None
        p /= a
    return p if legs else None


def quote_yes_price(q: Mapping[str, Any]) -> Optional[float]:
    y = _f(q.get("yes_price"))
    if y is not None and 0 < y < 1:
        return y
    nb = _f(q.get("no_bid_dollars"))
    if nb is not None and 0 < nb < 1:
        return 1.0 - nb
    return None


def quote_fill_mult(q: Mapping[str, Any]) -> Optional[float]:
    """Gross payout multiple of a quote: contracts / all_in when both are known,
    else 1 / yes price."""
    c = None
    for k in ("no_contracts_fp", "contracts", "count_fp", "yes_contracts_fp"):
        c = _f(q.get(k))
        if c is not None and c > 0:
            break
        c = None
    a = None
    for k in ("all_in", "cost"):
        a = _f(q.get(k))
        if a is not None and a > 0:
            break
        a = None
    if c and a:
        return c / a
    y = quote_yes_price(q)
    return (1.0 / y) if y else None


def quote_metrics(q: Mapping[str, Any], fair_mult: Optional[float]) -> dict:
    fm = quote_fill_mult(q)
    fof = (fm / fair_mult) if (fm is not None and fair_mult) else None
    return {"fill_mult": fm, "fair_mult": fair_mult, "fill_over_fair": fof}


def allin_fill_over_fair(entry: Optional[Mapping[str, Any]], stake: Optional[float] = None) -> Optional[float]:
    """RT-20261230-03: all-in (after taker fee) fill / fair for a quote entry.

    Uses quote_allin_mult (fee = ceil_to_centicent taker fee via kalshi_taker_fee).
    When no all-in multiple can be computed, falls back to the pre-fee fill_over_fair
    minus EARLY_ACCEPT_FEE_GAP (Dec 30 median pre-fee minus all-in gap was 0.048).
    """
    if not entry:
        return None
    fair = _f(entry.get("fair_mult"))
    am = None
    try:
        am = quote_allin_mult(entry.get("quote") or {}, stake)
    except Exception:
        am = None
    if am is not None and am > 0 and fair:
        return am / fair
    fof = _f(entry.get("fill_over_fair"))
    if fof is None:
        return None
    return fof - EARLY_ACCEPT_FEE_GAP


def _rank_key(entry: Mapping[str, Any]) -> tuple:
    # BP-95 / RT-20261230-03: rank on the all-in (after-fee) fill/fair when known.
    aof = entry.get("allin_fill_over_fair")
    if aof is None:
        aof = allin_fill_over_fair(entry)
    fof = entry.get("fill_over_fair")
    fm = entry.get("fill_mult")
    return (aof if aof is not None else -1.0, fof if fof is not None else -1.0,
            fm if fm is not None else -1.0)


def best_quote(quotes: Iterable[Mapping[str, Any]], fair_mult: Optional[float]) -> Optional[dict]:
    """Best open quote: highest all-in (after-fee) fill/fair, then fill_over_fair, then fill_mult."""
    best = None
    for q in quotes:
        m = quote_metrics(q, fair_mult)
        if m["fill_mult"] is None:
            continue
        e = dict(m, quote=dict(q))
        e["allin_fill_over_fair"] = allin_fill_over_fair(e)
        if best is None or _rank_key(e) > _rank_key(best):
            best = e
    return best


def is_better(a: Optional[Mapping[str, Any]], b: Optional[Mapping[str, Any]]) -> bool:
    if a is None:
        return False
    if b is None:
        return True
    return _rank_key(a) > _rank_key(b)


def open_quotes(body: Any, rfq_id: Optional[str] = None) -> list:
    qs = [dict(q) for q in ((body or {}).get("quotes") or []) if isinstance(q, Mapping)]
    out = []
    for q in qs:
        if q.get("status") not in (None, "open"):
            continue
        if rfq_id is not None and q.get("rfq_id") not in (None, "") and str(q.get("rfq_id")) != str(rfq_id):
            continue
        if quote_yes_price(q) is None:
            continue
        out.append(q)
    return out


# ------------------------------------------------------------------ per-leg probability floor

def pool_has_model_p(legs: Iterable[Mapping[str, Any]]) -> bool:
    return any(model_p_of(l) is not None for l in legs)


def filter_prob_floor(legs: Iterable[Mapping[str, Any]], floor: float) -> tuple:
    """Keep legs whose model_p >= floor. Legs without model_p are dropped (no market
    fallback). Returns (kept, dropped_records)."""
    kept, dropped = [], []
    for l in legs:
        mp = model_p_of(l)
        if mp is not None and mp >= floor - 1e-12:
            kept.append(l)
        else:
            dropped.append({"ticker": l.get("ticker"), "side": side_of(l), "model_p": mp,
                            "reasons": ["model_p %s below per-leg floor %.2f" % (
                                "missing" if mp is None else "%.4f" % mp, floor)],
                            "stage": "prob_floor"})
    return kept, dropped


def choose_prob_floor(legs: Sequence[Mapping[str, Any]], buildable: Callable[[list], bool], *,
                      floor: float = DEFAULT_PROB_FLOOR, fallback: float = FALLBACK_PROB_FLOOR) -> dict:
    """Pick the per-leg floor for one tier: floor (0.85) unless the tier cannot be
    built at that floor, then fallback (0.85).

    When no leg carries model_p the floor cannot be evaluated; the legs are kept
    unchanged and prob_floor_used is None (logged as model_p_unavailable)."""
    legs = list(legs)
    if not pool_has_model_p(legs):
        return {"legs": legs, "dropped": [], "prob_floor_used": None,
                "prob_floor_note": "model_p_unavailable: no leg carries model_p; floor not applied",
                "fallback_used": False}
    kept, dropped = filter_prob_floor(legs, floor)
    if buildable(kept):
        return {"legs": kept, "dropped": dropped, "prob_floor_used": float(floor),
                "prob_floor_note": "built at model_p >= %.2f" % floor, "fallback_used": False}
    kept2, dropped2 = filter_prob_floor(legs, fallback)
    return {"legs": kept2, "dropped": dropped2, "prob_floor_used": float(fallback),
            "prob_floor_note": "fallback to model_p >= %.2f: tier not buildable at %.2f (%d legs at %.2f)" % (
                fallback, floor, len(kept), floor),
            "fallback_used": True, "legs_at_primary_floor": len(kept)}


# ------------------------------------------------------------------ tag cap

def cap_legs_to_tag(legs: Sequence[Mapping[str, Any]], tag: Optional[float], *,
                    ratio: Optional[float] = DEFAULT_TAG_CAP_RATIO, min_legs: int = 2,
                    fair_mult: Optional[float] = None) -> tuple:
    """Stop a ticket overshooting its tag: while the posted (or fair) multiple exceeds
    ratio x tag and more than min_legs remain, drop the leg that adds the most payout
    (lowest side ask). Never trims below the tag itself. Returns (kept, dropped, info)."""
    legs = list(legs)
    info: dict = {"tag": tag, "tag_cap_ratio": ratio, "posted_before": None, "posted_after": None,
                  "cap": None, "trimmed": 0}
    pm = posted_multiplier(legs)
    info["posted_before"] = round(pm, 2) if pm is not None else None
    if not tag or not ratio or ratio <= 0 or pm is None:
        info["posted_after"] = info["posted_before"]
        return legs, [], info
    cap = float(tag) * float(ratio)
    info["cap"] = round(cap, 2)
    current = pm
    if fair_mult is not None and fair_mult > current:
        current = fair_mult
    dropped: list = []
    while current > cap + 1e-9 and len(legs) > max(min_legs, 1):
        idx = min(range(len(legs)), key=lambda i: (side_ask_of(legs[i]) or 1.0, str(legs[i].get("ticker"))))
        victim = legs[idx]
        trial = legs[:idx] + legs[idx + 1:]
        tpm = posted_multiplier(trial)
        if tpm is None or tpm < float(tag) - 1e-9:
            break  # never trim a ticket below its own tag
        legs = trial
        current = tpm
        dropped.append({"ticker": victim.get("ticker"), "side": side_of(victim), "title": victim.get("title"),
                        "reasons": ["tag cap: posted multiple above %.2fx tag %.4gx (cap %.2fx)" % (
                            ratio, tag, cap)],
                        "stage": "tag_cap"})
    pa = posted_multiplier(legs)
    info["posted_after"] = round(pa, 2) if pa is not None else None
    info["trimmed"] = len(dropped)
    return legs, dropped, info


# ------------------------------------------------------------------ swaps

def haircut_driver_order(legs: Sequence[Mapping[str, Any]]) -> list:
    """Indices of legs most likely to drive a maker haircut, worst first:
    legs in same-game stacks first (largest stacks, lowest probability first),
    then YES legs by ascending probability, then the rest."""
    counts: dict = {}
    for l in legs:
        counts[game_of(l)] = counts.get(game_of(l), 0) + 1

    def key(i):
        l = legs[i]
        g = game_of(l)
        stacked = counts[g] > 1
        return (0 if stacked else (1 if side_of(l) == "yes" else 2),
                -counts[g] if stacked else 0, leg_prob(l), str(l.get("ticker")))
    return sorted(range(len(legs)), key=key)


def propose_swaps(legs: Sequence[Mapping[str, Any]], candidates: Sequence[Mapping[str, Any]], *,
                  max_swaps: int = 2, tried: Optional[set] = None,
                  leg_ok: Optional[Callable[[Mapping[str, Any]], bool]] = None,
                  combo_ok: Optional[Callable[[list], bool]] = None,
                  prob_floor: Optional[float] = None) -> tuple:
    """Replace up to max_swaps haircut-driver legs with unused candidates of equal or
    higher model probability that pass every gate. Returns (new_legs, swaps)."""
    legs = [dict(l) for l in legs]
    tried = tried if tried is not None else set()
    in_combo = {leg_key(l) for l in legs}
    games_in: dict = {}
    for l in legs:
        games_in[game_of(l)] = games_in.get(game_of(l), 0) + 1
    pool = []
    for c in candidates:
        k = leg_key(c)
        if k in in_combo or k in tried:
            continue
        if leg_ok is not None and not leg_ok(c):
            continue
        mp = model_p_of(c)
        if prob_floor is not None and mp is not None and mp < prob_floor - 1e-12:
            continue
        if prob_floor is not None and mp is None and pool_has_model_p(candidates):
            continue
        pool.append(c)
    swaps: list = []
    used: set = set()
    for i in haircut_driver_order(legs):
        if len(swaps) >= max_swaps:
            break
        victim = legs[i]
        if leg_key(victim) in tried:
            continue
        v_mp = model_p_of(victim)
        v_prob = leg_prob(victim)
        v_game = game_of(victim)
        v_stacked = games_in.get(v_game, 0) > 1
        opts = []
        for c in pool:
            if leg_key(c) in used:
                continue
            c_mp = model_p_of(c)
            if v_mp is not None:
                if c_mp is None or c_mp < v_mp - 1e-12:
                    continue
            elif leg_prob(c) < v_prob - 1e-12:
                continue
            c_game = game_of(c)
            if c_game != v_game and games_in.get(c_game, 0) > 0 and v_stacked:
                continue
            opts.append(c)
        opts.sort(key=lambda c: (games_in.get(game_of(c), 0) > 0 and game_of(c) != v_game,
                                 -leg_prob(c),
                                 abs((side_ask_of(c) or 0) - (side_ask_of(victim) or 0))))
        for c in opts:
            trial = list(legs)
            trial[i] = dict(c)
            if combo_ok is not None and not combo_ok(trial):
                continue
            legs = trial
            used.add(leg_key(c))
            tried.add(leg_key(victim))
            tried.add(leg_key(c))
            games_in[v_game] = games_in.get(v_game, 1) - 1
            games_in[game_of(c)] = games_in.get(game_of(c), 0) + 1
            swaps.append({"out": victim.get("ticker"), "out_side": side_of(victim),
                          "out_model_p": v_mp, "out_game": v_game, "out_same_game_stack": v_stacked,
                          "in": c.get("ticker"), "in_side": side_of(c), "in_model_p": model_p_of(c),
                          "in_game": game_of(c)})
            break
    return legs, swaps


# ------------------------------------------------------------------ RFQ plumbing

def delete_rfq(request, rfq_id: Optional[str], log: Optional[list] = None) -> Optional[int]:
    if not rfq_id:
        return None
    try:
        s, _ = request("DELETE", "%s/communications/rfqs/%s" % (TRADE, rfq_id))
    except Exception as exc:  # never let cleanup abort placement
        if log is not None:
            log.append({"rfq_id": rfq_id, "delete_error": "%s: %s" % (type(exc).__name__, exc)})
        return None
    if log is not None:
        log.append({"rfq_id": rfq_id, "delete_status": int(s)})
    return int(s)


def create_rfq(request, market_ticker: str, stake: Optional[float] = None) -> tuple:
    if stake is None:
        try:
            from research.bankroll.stake_schedule import default_stake
            stake = default_stake()
        except Exception:
            stake = 5.0 if __import__("datetime").datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().isoformat() >= "2026-12-31" else 2.50
    s, b = request("POST", "%s/communications/rfqs" % TRADE,
                   dict(market_ticker=market_ticker, target_cost_centi_cents=int(round(stake * 10000)),
                        rest_remainder=False))
    rid = (b or {}).get("id") if isinstance(b, Mapping) else None
    return s, rid, b


def poll_quotes(request, rfq_id: str, *, wait_s: float, user_id: Optional[str] = None,
                deadline: Optional[float] = None, sleep=None, clock=None,
                poll_s: float = 1.5, min_wait_s: float = 5.0) -> list:
    """Poll quotes for one RFQ until quotes arrive and min_wait elapsed, wait_s elapsed,
    or the loop deadline is reached."""
    sleep = sleep or time.sleep
    clock = clock or time.monotonic
    start = clock()
    qs: list = []
    path = "%s/communications/quotes?rfq_id=%s&limit=100" % (TRADE, rfq_id)
    if user_id:
        path += "&rfq_creator_user_id=%s" % user_id
    while True:
        sleep(poll_s)
        try:
            s, b = request("GET", path)
        except Exception:
            s, b = 0, {}
        qs = open_quotes(b, rfq_id)
        el = clock() - start
        if (qs and el >= min(min_wait_s, wait_s)) or el >= wait_s:
            break
        if deadline is not None and clock() >= deadline:
            break
    return qs


# ------------------------------------------------------------------ BP-94 shorter-ticket check

DEFAULT_SHORTEN_DROP_LEGS = 5
SHORTEN_FALLBACK_DROP_LEGS = 3
DEFAULT_SHORTEN_PAYOUT_TOLERANCE = 0.10
DEFAULT_SHORTEN_FILL_FAIR = 0.85


def _round(v: Optional[float], digits: int = 4) -> Optional[float]:
    return round(v, digits) if v is not None and math.isfinite(v) else None


def calibrated_p_of(leg: Mapping[str, Any]) -> Optional[float]:
    for k in ("p_cal", "cal_p", "model_p_cal", "alt_ladder_cal_p", "calibrated_p", "model_p"):
        v = _f(leg.get(k))
        if v is not None:
            return v
    return None


def quote_allin_mult(q: Mapping[str, Any], stake: Optional[float] = None) -> Optional[float]:
    """Payout per $1 all-in, including fees."""
    for k in ("allin_mult", "all_in_mult", "allin_multiple"):
        v = _f(q.get(k))
        if v is not None and v > 0:
            return v
    c = None
    for k in ("no_contracts_fp", "contracts", "count_fp", "yes_contracts_fp"):
        v = _f(q.get(k))
        if v is not None and v > 0:
            c = v
            break
    a = _f(q.get("all_in"))
    if c and a is not None and a > 0:
        return c / a
    y = quote_yes_price(q)
    cost = None
    for k in ("cost", "taker_cost_dollars"):
        v = _f(q.get(k))
        if v is not None and v > 0:
            cost = v
            break
    fee = None
    for k in ("fee", "fee_cost", "fee_dollars", "fees"):
        v = _f(q.get(k))
        if v is not None and v >= 0:
            fee = v
            break
    if y is None:
        if c and cost is not None and fee is not None:
            return c / (cost + fee)
        return None
    if not c:
        st = _f(stake)
        if st is not None and st > 0:
            # Estimate contracts bought by a target-cost RFQ including the taker fee.
            c = st / (y + 0.07 * y * (1.0 - y))
        else:
            c = 1.0
    if cost is None:
        cost = c * y
    if fee is None:
        try:
            from research.live_snipe.preplacement_check import kalshi_taker_fee
            fee = kalshi_taker_fee(y, c)
        except Exception:
            fee = 0.07 * c * y * (1.0 - y)
    total = cost + fee
    return c / total if total > 0 else None


def attempt_log_fields(legs: Sequence[Mapping[str, Any]], entry: Optional[Mapping[str, Any]],
                       stake: Optional[float] = None) -> dict:
    return {
        "leg_count": len(legs),
        "allin_mult": _round(quote_allin_mult(entry.get("quote") or {}, stake)) if entry else None,
        "posted_mult": _round(posted_multiplier(legs)),
        "fill_mult": _round(entry.get("fill_mult")) if entry else None,
        "fill_over_fair": _round(entry.get("fill_over_fair")) if entry else None,
    }


def shorten_legs(legs: Sequence[Mapping[str, Any]], drop: int = DEFAULT_SHORTEN_DROP_LEGS,
                 min_legs: int = 2) -> tuple:
    """Drop lowest calibrated-probability legs, highest leg payout first on ties.
    Preserve the order of retained legs and never go below min_legs (at least 2)."""
    legs = list(legs)
    floor = max(2, int(min_legs))
    n = min(max(0, int(drop)), max(0, len(legs) - floor))
    if n <= 0:
        return legs, []

    def key(i):
        l = legs[i]
        p = calibrated_p_of(l)
        a = side_ask_of(l)
        payout = 1.0 / a if a else 0.0
        return (p if p is not None else -1.0, -payout, -i)

    idx = sorted(range(len(legs)), key=key)[:n]
    removed = set(idx)
    kept = [l for i, l in enumerate(legs) if i not in removed]
    dropped = []
    for i in idx:
        l = legs[i]
        a = side_ask_of(l)
        dropped.append({"ticker": leg_key(l)[0], "side": side_of(l), "title": l.get("title"),
                        "calibrated_p": calibrated_p_of(l), "leg_payout": _round(1.0 / a) if a else None})
    return kept, dropped


def shortened_target_problem(legs: Sequence[Mapping[str, Any]], target: Any) -> Optional[str]:
    t = _f(target)
    if t is None or t < 25.0:
        return None
    p = posted_multiplier(legs)
    if p is None or p < round(0.5 * t, 4) - 1e-9:
        return "under_target: posted %s < 0.5 x target %g" % (
            "unknown" if p is None else "%.4f" % p, t)
    return None


def skipped_shorten_check(reason: str, chosen: Optional[str] = "full") -> dict:
    return {"ran": False, "reason": reason, "dropped_legs": [], "full_allin_mult": None,
            "short_allin_mult": None, "chosen": chosen}


def validate_shorten_config(drop: Optional[int], tolerance: float) -> None:
    if drop is not None:
        if isinstance(drop, bool) or int(drop) != drop or int(drop) < 1:
            raise ValueError("shorten_drop_legs must be a positive integer")
    t = _f(tolerance)
    if t is None or t < 0 or t > 1:
        raise ValueError("shorten_payout_tolerance must be between 0 and 1")

# ------------------------------------------------------------------ the requote loop

def _base_requote_loop(*, legs: Sequence[Mapping[str, Any]], first_round: Mapping[str, Any],
                 request, open_round: Callable[[list], Mapping[str, Any]],
                 swap: Optional[Callable[[list, int], tuple]] = None,
                 fair_mult_of: Optional[Callable[[list], Optional[float]]] = None,
                 max_rounds: int = DEFAULT_REQUOTE_ROUNDS,
                 time_cap_s: float = DEFAULT_REQUOTE_TIME_CAP_S,
                 early_accept_fill_fair: float = DEFAULT_EARLY_ACCEPT_FILL_FAIR,
                 clock=None, start: Optional[float] = None,
                 context: Optional[Mapping[str, Any]] = None,
                 stake: Optional[float] = None) -> dict:
    """Run the requote loop and return the best quote seen. Never accepts or rejects.

    first_round: {"rfq_id", "quotes", "legs", ...} for the RFQ already opened (round 1).
    open_round(legs): open a collection + RFQ for legs and poll its quotes; returns
        {"rfq_id", "quotes", "legs", ...}. Must not raise for ordinary failures.
    swap(legs, round_no): returns (new_legs, swaps) to try before the next round.
    Superseded RFQs (every RFQ except the one holding the best quote) are deleted.
    """
    clock = clock or time.monotonic
    t0 = clock() if start is None else start
    fair_mult_of = fair_mult_of or posted_multiplier
    attempts: list = []
    rounds: list = []
    rnd = dict(first_round)
    pending_swaps: list = []
    stop_reason = "max_rounds"
    best_idx: Optional[int] = None
    best_entry: Optional[dict] = None
    first_entry: Optional[dict] = None
    n = 0
    max_rounds = max(1, int(max_rounds))
    while True:
        n += 1
        r_legs = list(rnd.get("legs") or legs)
        fair = fair_mult_of(r_legs)
        qs = list(rnd.get("quotes") or [])
        b = best_quote(qs, fair)
        rounds.append({"rfq_id": rnd.get("rfq_id"), "legs": r_legs, "best": b, "extra": dict(rnd)})
        if b is not None and is_better(b, best_entry):
            best_entry, best_idx = b, len(rounds) - 1
        if n == 1:
            first_entry = b
        attempts.append({
            "round": n,
            "rfq_id": rnd.get("rfq_id"),
            "quote_count": len(qs),
            "best_fill_mult": round(b["fill_mult"], 4) if b and b["fill_mult"] is not None else None,
            "fair_mult": round(fair, 4) if fair else None,
            "fill_over_fair": round(b["fill_over_fair"], 4) if b and b["fill_over_fair"] is not None else None,
            "swaps": list(pending_swaps),
            "n_legs": len(r_legs),
            "elapsed_s": round(clock() - t0, 3),
        })
        attempts[-1].update(attempt_log_fields(r_legs, b, stake))
        if rnd.get("error"):
            attempts[-1]["error"] = rnd.get("error")
        # RT-20261230-03: judge the round-1 early accept on the all-in (fee-inclusive)
        # ratio. Dec 30: 9 of 15 early accepts had pre-fee fill_over_fair >= 0.85 but
        # all-in fill_to_fair < 0.85. Still best-effort: if later rounds do not improve,
        # the best quote seen is returned at the end of the loop.
        _ea_ratio = allin_fill_over_fair(b, stake) if b is not None else None
        attempts[-1]["allin_fill_over_fair"] = _round(_ea_ratio)
        if n == 1 and _ea_ratio is not None and _ea_ratio >= early_accept_fill_fair - 1e-12:
            stop_reason = "early_accept_fill_fair"
            break
        if n >= max_rounds:
            stop_reason = "max_rounds"
            break
        if clock() - t0 >= time_cap_s:
            stop_reason = "time_cap"
            break
        pending_swaps = []
        next_legs = r_legs
        if swap is not None:
            try:
                cand_legs, sw = swap(r_legs, n)
                if sw:
                    next_legs, pending_swaps = list(cand_legs), list(sw)
            except Exception as exc:
                pending_swaps = [{"swap_error": "%s: %s" % (type(exc).__name__, exc)}]
        if clock() - t0 >= time_cap_s:
            stop_reason = "time_cap"
            break
        try:
            rnd = dict(open_round(next_legs))
        except Exception as exc:
            rnd = {"rfq_id": None, "quotes": [], "legs": next_legs,
                   "error": "%s: %s" % (type(exc).__name__, exc)}
        rnd.setdefault("legs", next_legs)

    deleted: list = []
    best_rfq = rounds[best_idx]["rfq_id"] if best_idx is not None else None
    for i, r in enumerate(rounds):
        rid = r["rfq_id"]
        if not rid:
            continue
        if best_idx is not None and (i == best_idx or rid == best_rfq):
            continue
        delete_rfq(request, rid, deleted)
    chosen_round = rounds[best_idx] if best_idx is not None else None
    improved = bool(best_entry is not None and (first_entry is None or is_better(best_entry, first_entry)))
    out = {
        "requote_attempts": attempts,
        "requote_rounds": len(attempts),
        "requote_improved": improved,
        "requote_stop_reason": stop_reason,
        "requote_elapsed_s": round(clock() - t0, 3),
        "requote_deleted_rfqs": deleted,
        "best": best_entry,
        "best_rfq_id": best_rfq,
        "best_round": (best_idx + 1) if best_idx is not None else None,
        "best_legs": chosen_round["legs"] if chosen_round else list(legs),
        "best_round_extra": chosen_round["extra"] if chosen_round else {},
        "any_quote": best_entry is not None,
    }
    if context:
        out["requote_context"] = dict(context)
    return out


def requote_loop(*, legs: Sequence[Mapping[str, Any]], first_round: Mapping[str, Any],
                 request, open_round: Callable[[list], Mapping[str, Any]],
                 swap: Optional[Callable[[list, int], tuple]] = None,
                 fair_mult_of: Optional[Callable[[list], Optional[float]]] = None,
                 max_rounds: int = DEFAULT_REQUOTE_ROUNDS,
                 time_cap_s: float = DEFAULT_REQUOTE_TIME_CAP_S,
                 early_accept_fill_fair: float = DEFAULT_EARLY_ACCEPT_FILL_FAIR,
                 clock=None, start: Optional[float] = None,
                 context: Optional[Mapping[str, Any]] = None,
                 shorten_check: bool = True,
                 shorten_drop_legs: Optional[int] = None,
                 shorten_payout_tolerance: float = DEFAULT_SHORTEN_PAYOUT_TOLERANCE,
                 min_legs: int = 2, target_multiple: Optional[float] = None,
                 shorten_validate: Optional[Callable[[list, Optional[dict]], Optional[str]]] = None,
                 shorten_open_round: Optional[Callable[[list], Mapping[str, Any]]] = None,
                 stake: Optional[float] = None,
                 shorten_defer_cleanup: bool = False) -> dict:
    """Run the normal requote loop, then optionally compare a validated shorter ticket."""
    clock = clock or time.monotonic
    t0 = clock() if start is None else start
    out = _base_requote_loop(
        legs=legs, first_round=first_round, request=request, open_round=open_round,
        swap=swap, fair_mult_of=fair_mult_of, max_rounds=max_rounds, time_cap_s=time_cap_s,
        early_accept_fill_fair=early_accept_fill_fair, clock=clock, start=t0, context=context,
        stake=stake)
    full = out.get("best")
    info = skipped_shorten_check("disabled", "full" if full is not None else None)
    out["shorten_check"] = info
    if full is not None:
        info["full_allin_mult"] = _round(quote_allin_mult(full["quote"], stake))
        info["full_leg_count"] = len(out["best_legs"])
    if not shorten_check:
        return out
    if full is None:
        info["reason"] = "no_full_quote"
        return out
    fof = full.get("fill_over_fair")
    if fof is None:
        info["reason"] = "fill_over_fair_unavailable"
        return out
    if fof >= DEFAULT_SHORTEN_FILL_FAIR - 1e-12:
        info["reason"] = "fill_over_fair_at_or_above_0.85"
        return out

    fair_mult_of = fair_mult_of or posted_multiplier
    full_legs = list(out["best_legs"])
    full_rfq = out.get("best_rfq_id")
    full_allin = quote_allin_mult(full["quote"], stake)
    deleted = out["requote_deleted_rfqs"]
    short_rounds: list = []
    selected: Optional[dict] = None
    failures: list = []
    opened_short_ids: list = []

    def cleanup(rid):
        if not rid or rid == full_rfq:
            return
        if selected is not None and rid == selected["round"].get("rfq_id"):
            return
        if any(d.get("rfq_id") == rid for d in deleted):
            return
        delete_rfq(request, rid, deleted)

    def check(candidate, rnd=None):
        try:
            if len(candidate) < max(2, int(min_legs)):
                return "min_legs"
            base_keys = [leg_key(l) for l in full_legs]
            keys = [leg_key(l) for l in candidate]
            if len(set(keys)) != len(keys):
                return "duplicate_legs"
            if not set(keys) <= set(base_keys):
                return "not_subset_of_vetted_legs"
            problem = shortened_target_problem(candidate, target_multiple)
            if problem:
                return problem
            if shorten_validate is not None:
                problem = shorten_validate(candidate, rnd)
                if problem:
                    return str(problem)
            return None
        except Exception as exc:
            return "validation_error: %s: %s" % (type(exc).__name__, exc)

    try:
        validate_shorten_config(shorten_drop_legs, shorten_payout_tolerance)
        tolerance = float(shorten_payout_tolerance)
        info.update(payout_tolerance=tolerance, min_legs=max(2, int(min_legs)))
        drops = ([int(shorten_drop_legs), int(shorten_drop_legs)] if shorten_drop_legs is not None
                 else [DEFAULT_SHORTEN_DROP_LEGS, SHORTEN_FALLBACK_DROP_LEGS])
        opener = shorten_open_round or open_round
        best_short = None

        for attempt_no, drop in enumerate(drops):
            if len(short_rounds) >= 2:
                break
            if clock() - t0 >= time_cap_s:
                if not info["ran"]:
                    info["reason"] = "time_cap"
                break
            candidate, dropped = shorten_legs(full_legs, drop, min_legs)
            if not dropped:
                info["reason"] = "min_legs"
                break
            if attempt_no == 0:
                info["dropped_legs"] = dropped
            pre = check(candidate)
            if pre:
                failures.append({"drop_count": len(dropped), "reason": pre, "stage": "pre_rfq"})
                info["reason"] = pre
                continue
            if clock() - t0 >= time_cap_s:
                info["reason"] = "time_cap"
                break
            info["ran"] = True
            info["dropped_legs"] = dropped
            try:
                rnd = dict(opener(list(candidate)))
            except Exception as exc:
                rnd = {"rfq_id": None, "quotes": [], "legs": list(candidate),
                       "error": "%s: %s" % (type(exc).__name__, exc)}
            opened_short_ids.append(rnd.get("rfq_id"))
            rnd["legs"] = list(rnd.get("legs") or candidate)
            sleges = rnd["legs"]
            fair = fair_mult_of(sleges)
            qs = list(rnd.get("quotes") or [])
            entry = None
            for q in qs:
                m = quote_metrics(q, fair)
                if m["fill_mult"] is None:
                    continue
                am = quote_allin_mult(q, stake)
                if am is None:
                    continue
                if entry is None or (am, _rank_key(m)) > (
                        quote_allin_mult(entry["quote"], stake), _rank_key(entry)):
                    entry = dict(m, quote=dict(q))
            post = None
            if rnd.get("rfq_id") and rnd.get("rfq_id") == full_rfq:
                post = "short_rfq_matches_full_rfq"
            elif [leg_key(l) for l in sleges] != [leg_key(l) for l in candidate]:
                post = "collection_changed_short_legs"
            elif entry is not None:
                post = check(sleges, dict(rnd, chosen=entry))
            attempt = {
                "round": len(out["requote_attempts"]) + 1,
                "rfq_id": rnd.get("rfq_id"),
                "quote_count": len(qs),
                "best_fill_mult": _round(entry["fill_mult"]) if entry else None,
                "fair_mult": _round(fair) if fair else None,
                "swaps": [],
                "n_legs": len(sleges),
                "elapsed_s": round(clock() - t0, 3),
                "shorten": True,
            }
            attempt.update(attempt_log_fields(sleges, entry, stake))
            if rnd.get("error"):
                attempt["error"] = rnd["error"]
            if post:
                attempt["shorten_rejected"] = post
                failures.append({"drop_count": len(dropped), "reason": post, "stage": "post_rfq"})
            out["requote_attempts"].append(attempt)
            rec = {"round": rnd, "entry": entry, "attempt": attempt, "dropped": dropped,
                   "problem": post}
            short_rounds.append(rec)
            if entry is not None and rnd.get("rfq_id"):
                am = quote_allin_mult(entry["quote"], stake)
                valid = post is None
                # Keep the best valid candidate; otherwise retain a rejected one for logging.
                rank = (valid, am if am is not None else -1)
                if best_short is None or rank > best_short["_rank"]:
                    rec["_rank"] = rank
                    best_short = rec
                if valid and full_allin is not None and am is not None and (
                        am >= (1.0 - tolerance) * full_allin - 1e-9):
                    # With the default adaptive range, the larger reduction is tried first.
                    break
            # A retry of an explicit fixed drop is useful only when the previous RFQ
            # produced no quote; still allow the default adaptive second (smaller) drop.

        if best_short is not None:
            entry = best_short["entry"]
            short_allin = quote_allin_mult(entry["quote"], stake)
            info["short_allin_mult"] = _round(short_allin)
            info["short_leg_count"] = len(best_short["round"]["legs"])
            info["dropped_legs"] = best_short["dropped"]
            if best_short["problem"]:
                info["reason"] = best_short["problem"]
            elif full_allin is not None and short_allin is not None and (
                    short_allin >= (1.0 - tolerance) * full_allin - 1e-9):
                selected = best_short
                info["chosen"] = "short"
                info["reason"] = "short_payout_within_tolerance"
            else:
                info["reason"] = "short_payout_below_tolerance"
        elif info["ran"] and not info.get("reason") == "time_cap":
            info["reason"] = "no_short_quote"
        if info["ran"] and not short_rounds:
            info["ran"] = False
    except Exception as exc:
        selected = None
        info["chosen"] = "full"
        info["reason"] = "shorten_error: %s: %s" % (type(exc).__name__, exc)

    if failures:
        info["validation_failures"] = failures
    info["rfq_attempts"] = len(short_rounds)
    if selected is not None:
        rnd = selected["round"]
        fallback = {k: out.get(k) for k in (
            "best", "best_rfq_id", "best_round", "best_legs", "best_round_extra")}
        out.update({
            "best": selected["entry"],
            "best_rfq_id": rnd.get("rfq_id"),
            "best_round": selected["attempt"]["round"],
            "best_legs": list(rnd["legs"]),
            "best_round_extra": dict(rnd),
            "any_quote": True,
        })
        if shorten_defer_cleanup and full_rfq:
            out["_shorten_fallback"] = fallback
        elif full_rfq and full_rfq != rnd.get("rfq_id"):
            delete_rfq(request, full_rfq, deleted)
    for rid in opened_short_ids:
        cleanup(rid)
    out["requote_rounds"] = len(out["requote_attempts"])
    out["requote_elapsed_s"] = round(clock() - t0, 3)
    return out


REQUOTE_LOG_KEYS = ("requote_attempts", "requote_rounds", "requote_improved", "requote_stop_reason",
                    "prob_floor_used", "prob_floor_note", "ladder_inversion_rebuild", "tag_cap",
                    "chosen_quote_summary", "shorten_check")


def requote_log_fields(res: Mapping[str, Any]) -> dict:
    return {k: res.get(k) for k in REQUOTE_LOG_KEYS if k in res}


# ------------------------------------------------------------------ ladder inversion

def inversion_check(tier: float, best_mult: Optional[float], lower: Optional[tuple]) -> Optional[dict]:
    """lower = (lower_tier, lower_multiple). Returns an inversion record or None."""
    if lower is None or best_mult is None:
        return None
    lt, lm = lower
    if lm is None or lt is None or float(tier) <= float(lt):
        return None
    if best_mult < lm - 1e-9:
        return {"inverted": True, "tier": tier, "best_mult": round(best_mult, 4),
                "lower_tier": lt, "lower_multiple": round(lm, 4)}
    return None

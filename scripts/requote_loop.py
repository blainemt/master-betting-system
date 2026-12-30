"""BP-92: shared requote loop, tag cap, per-leg probability floor and ladder-inversion
helpers for the Kalshi placers (research/live_snipe/fast_parlay_placer.py and
scripts/place_combo.py).

Pure decision helpers plus one RFQ loop that talks to Kalshi only through a caller
supplied request(method, path, body) callable, so tests drive it with a mock.

Defaults (all configurable by the callers):
  * requote: up to 3 RFQ rounds or 60 s total, whichever comes first;
    a round-1 best quote with fill_over_fair >= 0.85 is accepted immediately.
  * tag cap: stop adding legs once the posted multiple reaches 1.25 x the tag.
  * per-leg probability floor: model_p >= 0.90, falling back to 0.85 only when a
    tier cannot be built at 0.90.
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
DEFAULT_TAG_CAP_RATIO = 1.25
DEFAULT_PROB_FLOOR = 0.90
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


def _rank_key(entry: Mapping[str, Any]) -> tuple:
    fof = entry.get("fill_over_fair")
    fm = entry.get("fill_mult")
    return (fof if fof is not None else -1.0, fm if fm is not None else -1.0)


def best_quote(quotes: Iterable[Mapping[str, Any]], fair_mult: Optional[float]) -> Optional[dict]:
    """Best open quote: highest fill_over_fair, then highest fill_mult."""
    best = None
    for q in quotes:
        m = quote_metrics(q, fair_mult)
        if m["fill_mult"] is None:
            continue
        e = dict(m, quote=dict(q))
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
    """Pick the per-leg floor for one tier: floor (0.90) unless the tier cannot be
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
            stake = 2.50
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


# ------------------------------------------------------------------ the requote loop

def requote_loop(*, legs: Sequence[Mapping[str, Any]], first_round: Mapping[str, Any],
                 request, open_round: Callable[[list], Mapping[str, Any]],
                 swap: Optional[Callable[[list, int], tuple]] = None,
                 fair_mult_of: Optional[Callable[[list], Optional[float]]] = None,
                 max_rounds: int = DEFAULT_REQUOTE_ROUNDS,
                 time_cap_s: float = DEFAULT_REQUOTE_TIME_CAP_S,
                 early_accept_fill_fair: float = DEFAULT_EARLY_ACCEPT_FILL_FAIR,
                 clock=None, start: Optional[float] = None,
                 context: Optional[Mapping[str, Any]] = None) -> dict:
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
        if rnd.get("error"):
            attempts[-1]["error"] = rnd.get("error")
        if (n == 1 and b is not None and b.get("fill_over_fair") is not None
                and b["fill_over_fair"] >= early_accept_fill_fair - 1e-12):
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


REQUOTE_LOG_KEYS = ("requote_attempts", "requote_rounds", "requote_improved", "requote_stop_reason",
                    "prob_floor_used", "prob_floor_note", "ladder_inversion_rebuild", "tag_cap",
                    "chosen_quote_summary")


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

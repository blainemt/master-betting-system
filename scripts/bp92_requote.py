"""BP-92: place_combo side of the shared requote loop (scripts/requote_loop.py).

place_combo calls requote_before_selection() on live placements after its first RFQ's
quotes are fetched and before quotes are selected/accepted. Dry runs never call it.
"""
from __future__ import annotations

import time
from typing import Any, Mapping, Optional, Sequence

from scripts import requote_loop as rq

TRADE = "/trade-api/v2"


def prob_floor_note(legs: Sequence[Mapping[str, Any]], floor: float = 0.90, fallback: float = 0.85) -> dict:
    """place_combo receives an already-built ticket, so it logs which per-leg floor the
    ticket satisfies instead of rebuilding it."""
    mps, missing = [], 0
    for l in legs:
        if not isinstance(l, Mapping):
            continue
        v = rq.model_p_of(l)
        if v is None:
            missing += 1
        else:
            mps.append(v)
    if not mps:
        return {"prob_floor_used": None,
                "prob_floor_note": "model_p_unavailable: no leg carries model_p; floor not applied"}
    lo = min(mps)
    if lo >= floor - 1e-12 and missing == 0:
        return {"prob_floor_used": floor, "prob_floor_note": "all legs model_p >= %.2f" % floor}
    if lo >= fallback - 1e-12:
        return {"prob_floor_used": fallback,
                "prob_floor_note": "ticket uses legs below %.2f (min model_p %.4f, missing %d); floor %.2f" % (
                    floor, lo, missing, fallback)}
    return {"prob_floor_used": fallback,
            "prob_floor_note": "ticket has legs below fallback %.2f (min model_p %.4f, missing %d)" % (
                fallback, lo, missing)}


def requote_before_selection(pc, client, result, *, enriched, our_rfq_id, quotes, market_ticker, stake,
                             collection_ticker, our_user_id, max_rounds, time_cap_s, early_accept,
                             quote_wait_s, swap_candidates, sleep, writes, allow_under_target,
                             ladder_lower_tier, ladder_rebuild_legs, target_multiple,
                             shorten_check=True, shorten_drop_legs=None,
                             shorten_payout_tolerance=0.10, shorten_min_legs=2,
                             shorten_validate=None) -> dict:
    sleep = sleep or time.sleep
    legs0 = [dict(l) for l in enriched]

    def req(method, path, body=None):
        st, b = pc._client_req(client, method, path, body)
        if method.upper() != "GET":
            writes.append("%s %s %s" % (method.upper(), path.split("?")[0].replace(TRADE, ""), st))
        return st, b

    def open_round(new_legs):
        selected = [dict(market_ticker=pc.market_ticker_of(l), event_ticker=pc.event_ticker_of(l),
                         side=pc.leg_side(l)) for l in new_legs]
        st, b = req("POST", "%s/multivariate_event_collections/%s" % (TRADE, collection_ticker),
                    dict(selected_markets=selected, with_market_payload=False))
        if st != 200 or not (b or {}).get("market_ticker"):
            return {"rfq_id": None, "quotes": [], "legs": list(new_legs),
                    "error": "collection_failed status=%s" % st}
        mt = b["market_ticker"]
        st, rid, b = rq.create_rfq(req, mt, float(stake or 1.0))
        if st not in (200, 201) or not rid:
            return {"rfq_id": None, "quotes": [], "legs": list(new_legs), "market_ticker": mt,
                    "error": "rfq_failed status=%s" % st}
        qs = rq.poll_quotes(req, rid, wait_s=float(quote_wait_s), user_id=our_user_id, sleep=sleep)
        return {"rfq_id": rid, "quotes": qs, "legs": list(new_legs), "market_ticker": mt}

    bp94_start = time.monotonic()

    def shorten_open_round(new_legs):
        # Create the shortened collection and poll only for the time left in the budget.
        deadline = bp94_start + float(time_cap_s)
        selected = [dict(market_ticker=pc.market_ticker_of(l), event_ticker=pc.event_ticker_of(l),
                         side=pc.leg_side(l)) for l in new_legs]
        st, b = req("POST", "%s/multivariate_event_collections/%s" % (TRADE, collection_ticker),
                    dict(selected_markets=selected, with_market_payload=False))
        if st != 200 or not (b or {}).get("market_ticker"):
            return {"rfq_id": None, "quotes": [], "legs": list(new_legs),
                    "error": "collection_failed status=%s" % st}
        mt = b["market_ticker"]
        if time.monotonic() >= deadline:
            return {"rfq_id": None, "quotes": [], "legs": list(new_legs), "market_ticker": mt,
                    "error": "time_cap"}
        st, rid, b = rq.create_rfq(req, mt, float(stake or 1.0))
        if st not in (200, 201) or not rid:
            return {"rfq_id": None, "quotes": [], "legs": list(new_legs), "market_ticker": mt,
                    "error": "rfq_failed status=%s" % st}
        try:
            qs = rq.poll_quotes(req, rid, wait_s=float(quote_wait_s), user_id=our_user_id,
                                sleep=sleep, deadline=deadline)
        except Exception as exc:
            return {"rfq_id": rid, "quotes": [], "legs": list(new_legs), "market_ticker": mt,
                    "error": "%s: %s" % (type(exc).__name__, exc)}
        return {"rfq_id": rid, "quotes": qs, "legs": list(new_legs), "market_ticker": mt}

    tried: set = set()

    def swap(cur, n):
        return rq.propose_swaps(cur, list(swap_candidates or []), max_swaps=2, tried=tried)

    first = {"rfq_id": our_rfq_id,
             "quotes": [dict(q) for q in (quotes or []) if isinstance(q, Mapping)],
             "legs": legs0, "market_ticker": market_ticker}
    verdict = (result.prebet_audit or {}).get("verdict")
    loop = rq.requote_loop(legs=legs0, first_round=first, request=req, open_round=open_round,
                           swap=swap if swap_candidates else None, max_rounds=max_rounds,
                           time_cap_s=time_cap_s, early_accept_fill_fair=early_accept,
                           start=bp94_start, stake=stake,
                           shorten_check=shorten_check, shorten_drop_legs=shorten_drop_legs,
                           shorten_payout_tolerance=shorten_payout_tolerance,
                           min_legs=shorten_min_legs, target_multiple=target_multiple,
                           shorten_validate=shorten_validate,
                           shorten_open_round=shorten_open_round,
                           shorten_defer_cleanup=True,
                           context={"prebet_audit_verdict": verdict, "runs_on_block_verdict": True,
                                    "allow_under_target": bool(allow_under_target)})
    out = {k: loop.get(k) for k in ("requote_attempts", "requote_rounds", "requote_improved",
                                   "requote_stop_reason", "requote_deleted_rfqs")}
    out["shorten_check"] = loop.get("shorten_check")
    out.update(prob_floor_note(legs0))
    best = loop.get("best")
    if best is None:
        out["best_rfq_id"] = None  # existing no_open_quotes path reports as before
        return out
    extra = loop.get("best_round_extra") or {}
    best_rfq = loop.get("best_rfq_id")
    best_legs = list(loop.get("best_legs") or legs0)
    best_mult = best.get("fill_mult")

    if ladder_lower_tier and best_mult is not None and target_multiple:
        inv = rq.inversion_check(float(target_multiple), best_mult, tuple(ladder_lower_tier))
        if inv:
            inv = dict(inv, rebuilt=False)
            if ladder_rebuild_legs:
                rb = open_round([dict(l) for l in ladder_rebuild_legs])
                rb_best = rq.best_quote(rb.get("quotes") or [], rq.posted_multiplier(rb["legs"]))
                inv["rebuilt"] = True
                inv["rebuild_kind"] = "fresh_leg_set"
                rb_mult = rb_best["fill_mult"] if rb_best else None
                inv["rebuild_best_mult"] = rb_mult
                if rb_best is not None and rb_mult > best_mult:
                    if best_rfq and best_rfq != rb.get("rfq_id"):
                        rq.delete_rfq(req, best_rfq)
                    best, best_rfq, best_legs, best_mult = rb_best, rb.get("rfq_id"), rb["legs"], rb_mult
                    extra = rb
                    inv["outcome"] = "rebuild_kept"
                else:
                    if rb.get("rfq_id"):
                        rq.delete_rfq(req, rb["rfq_id"])
                    inv["outcome"] = "original_kept"
            else:
                inv["outcome"] = "not_rebuilt: no ladder_rebuild_legs supplied"
            inv["final_mult"] = best_mult
            inv["resolved"] = bool(best_mult is not None and best_mult >= float(ladder_lower_tier[1]) - 1e-9)
            out["ladder_inversion_rebuild"] = inv

    def quote_output(best, best_rfq, best_legs, extra, round_no):
        q = best["quote"]
        changed = [rq.leg_key(l) for l in best_legs] != [rq.leg_key(l) for l in legs0]
        return {
            "best_rfq_id": best_rfq,
            "best_quotes": [dict(x, rfq_id=x.get("rfq_id") or best_rfq)
                            for x in (extra.get("quotes") or [q])],
            "best_market_ticker": extra.get("market_ticker"),
            "best_legs": best_legs if changed else None,
            "chosen_quote_summary": {
                "rfq_id": best_rfq, "quote_id": q.get("id") or q.get("quote_id"),
                "round": round_no,
                "fill_mult": round(best["fill_mult"], 4) if best.get("fill_mult") is not None else None,
                "fair_mult": round(best["fair_mult"], 4) if best.get("fair_mult") else None,
                "fill_over_fair": (round(best["fill_over_fair"], 4)
                                   if best.get("fill_over_fair") is not None else None),
            },
        }

    fb = loop.get("_shorten_fallback")
    if fb:
        out["_shorten_fallback"] = quote_output(
            fb["best"], fb["best_rfq_id"], list(fb["best_legs"]),
            fb.get("best_round_extra") or {}, fb.get("best_round"))
        # An inversion rebuild that replaced the shortened ticket supersedes both.
        if best_rfq != loop.get("best_rfq_id"):
            fq = fb["best_rfq_id"]
            if fq and fq != best_rfq:
                rq.delete_rfq(req, fq, out["requote_deleted_rfqs"])
            out.pop("_shorten_fallback", None)
            info = dict(out.get("shorten_check") or {})
            info.update(chosen="rebuild", reason="ladder_inversion_rebuild")
            out["shorten_check"] = info

    q = best["quote"]
    changed = [rq.leg_key(l) for l in best_legs] != [rq.leg_key(l) for l in legs0]
    out.update({
        "best_rfq_id": best_rfq,
        "best_quotes": [dict(x, rfq_id=x.get("rfq_id") or best_rfq)
                        for x in (extra.get("quotes") or [q])],
        "best_market_ticker": extra.get("market_ticker"),
        "best_legs": best_legs if changed else None,
        "chosen_quote_summary": {
            "rfq_id": best_rfq, "quote_id": q.get("id") or q.get("quote_id"),
            "round": loop.get("best_round"),
            "fill_mult": round(best["fill_mult"], 4) if best.get("fill_mult") is not None else None,
            "fair_mult": round(best["fair_mult"], 4) if best.get("fair_mult") else None,
            "fill_over_fair": (round(best["fill_over_fair"], 4)
                               if best.get("fill_over_fair") is not None else None),
        },
    })
    result.notes.append("bp92 requote: rounds=%s stop=%s improved=%s best_rfq=%s" % (
        out.get("requote_rounds"), out.get("requote_stop_reason"), out.get("requote_improved"), best_rfq))
    return out


def place_ladder(tiers, **shared):
    """Place a ladder of place_combo tickets low -> high in one run with the inversion guard.

    Each item in tiers is a dict of place_combo kwargs plus 'target_multiple' and optional
    'rebuild_legs'. A higher tier whose best quote is below the multiple of the tier beneath
    it is rebuilt once from 'rebuild_legs'."""
    from scripts.place_combo import place_combo
    out, lower = [], None
    for item in sorted(tiers, key=lambda d: float(d.get("target_multiple") or 0)):
        kw = dict(shared)
        kw.update({k: v for k, v in item.items() if k not in ("target_multiple", "rebuild_legs")})
        row = kw.get("combo_row")
        if isinstance(row, Mapping) and row.get("target_multiple") is None:
            row = dict(row, target_multiple=item.get("target_multiple"))
            kw["combo_row"] = row
        if lower is not None:
            kw["ladder_lower_tier"] = lower
            if item.get("rebuild_legs"):
                kw["ladder_rebuild_legs"] = item["rebuild_legs"]
        res = place_combo(**kw)
        out.append(res)
        mult = None
        if res.contracts and res.all_in:
            try:
                mult = float(res.contracts) / float(res.all_in)
            except (TypeError, ValueError, ZeroDivisionError):
                mult = None
        if mult is None and isinstance(res.requote, Mapping):
            mult = (res.requote.get("chosen_quote_summary") or {}).get("fill_mult")
        if mult is not None:
            lower = (float(item.get("target_multiple") or 0), mult)
    return out

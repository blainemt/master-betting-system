"""Shared combo placement entry point. Every new placer must call this.

Flow: create an RFQ, fetch quotes, run the per-leg placer gate and the
ticket-level quote check, then accept only if every check passes.

Ticket-level rule (Blindspots pass 7): refuse unless

    Π(cal_p) × contracts / all-in  ≥  1.05

where cal_p comes from engine.alt_ladder.cal_prob (not raw model p and
not a stored model_joint). The per-leg placer_gate check stays as a
floor (calibrated p < fill ask + exact fee + 1¢, no missing p, ≤2
same-game legs on a safe ticket).

Also required of the winning quote, matching standing placement rules:

- fresh: quote age < 90 seconds
- fills at the best available quote; minimum fill ratios apply only when explicitly requested
- all-in (contracts × price + exact taker fee) stays ≥ $1.00 if the
  yes price improves by 5 ticks
- the RFQ is one we created in this run (or passed in as our_rfq_id);
  never accept a foreign or leftover RFQ, and never accept our own maker quote

Default mode is dry_run=True: no Kalshi writes. Live placement requires
explicit live=True from a placer script, and then only an injected or
lazily loaded client is used. Tests must pass a mock client and must
never touch real endpoints. This module is not wired into the live
scanner, the auto-placer, the 90/90 standing bar, or its registry.

    from scripts.place_combo import place_combo

    result = place_combo(legs, ticket_id="A14", placer="my_night/place.py")
    # dry run; inspect result.allowed / result.reasons

    result = place_combo(
        legs, ticket_id="A14", placer="my_night/place.py",
        live=True,  # the only way to send RFQ / accept
    )
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

from engine.alt_ladder import cal_prob, load_params
from research.live_snipe.preplacement_check import (
    ASK_FIELDS as _BASE_ASK_FIELDS,
    kalshi_taker_fee,
    _first_field,
)

# Pass 174 (BUG-057): receipts log the canonical 'side_ask' (standing orders) and some placers log
# 'ask_at_place'. place_combo only looked at the preplacement_check names, so side_ask-only legs
# failed with missing_cal_p / missing_posted_mult. Canonical name first.
ASK_FIELDS = ("side_ask",) + tuple(f for f in _BASE_ASK_FIELDS if f != "side_ask") + ("ask_at_place",)
from scripts.kalshi_order_validator import (  # CoS-039 shared pre-placement validator
    MIN_FILL_FAIR,
    NCAAB_EXCLUDED_SPORTS,
    KalshiOrderValidationError,
    check_order as _validator_check_order,
    fill_fair_ratio as _validator_fill_fair_ratio,
    side_ask_of as _validator_side_ask_of,
)
from research.live_snipe.preplacement_gate import (  # CoS-039 / BP-52 / CoS-085B shared gate (default on)
    validate_calibration_provenance as _ppg_calibration,
    DEFAULT_MAX_LEGS_PER_GAME,
    DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG,
    DEFAULT_OOS_MIN_DATES,
    DEFAULT_OOS_MIN_SAMPLES,
    PreplacementGateRefusal,
    validate_negative_edge_legs as _ppg_negative_edge,
    validate_oos_tier_gate as _ppg_oos_tier,
    validate_pregame_ticket as _ppg_pregame,
    validate_receipt_schema as _ppg_receipt,
    sanitize_receipt_logging as sanitize_receipt_logging,
    receipt_leg_is_unmodeled as _receipt_leg_unmodeled,
    receipt_under_target_details as _receipt_under_target_details,
    validate_rfq_quote as _ppg_rfq,
    validate_wave_exposure as _ppg_wave_exposure,
    ticket_has_live_legs as _ppg_ticket_has_live_legs,  # CoS-086
    load_wave_history_tickets as _ppg_load_history,  # CoS-086
    rank_legs_for_strategy as _ppg_rank_legs,  # BP-87
    select_legs_for_strategy as _ppg_select_legs,  # BP-87
    DEFAULT_STRATEGY_MODE as _PPG_DEFAULT_STRATEGY_MODE,  # BP-87
    MAX_TICKETS_PER_NO_LEG_SLATE,  # BP-87
)
from research.live_snipe import tail_total_boosters as _ttb  # BP-88
from research.live_snipe.tail_total_boosters import (  # BP-88 re-exports
    build_protected_parlay_with_tail_boosters,
    enforce_mandatory_prot_on_yes_player_props,
    evaluate_tail_total_booster,
    select_tail_total_boosters,
)
from research.live_snipe.preplacement_gate import (  # CoS-094
    filter_cos094_anchor_pool as _ppg_cos094_pool_filter,
)
from scripts.placer_gate import (
    MARGIN,
    PT,
    PlacerGateResult,
    _append_ledger,
    check_placeable,
    load_kq,
)

QUOTE_EV_MIN = 1.05  # 1 + m with m >= 0.05; callers may raise this, not lower it
MAX_QUOTE_AGE_S = 90.0
ABSOLUTE_MIN_FILL_FAIR = 0.0  # Blaine: fill every ticket promptly at the best available quote
MIN_PCT_OF_POSTED = ABSOLUTE_MIN_FILL_FAIR
MIN_ALL_IN = 1.00
# BUG-059: a $1.00 requested stake whose Kalshi all-in lands a hair under $1 (e.g. $0.9998) is accepted
# when the quoted all-in is >= $0.99. Below $0.99 is still refused. The 5-tick buffer rule is unchanged
# for quotes whose all-in is >= $1.00.
MIN_ALL_IN_ROUNDED = 0.99
# BUG-059 (owner_requested=True only): same-day forecast fetched at/after 1:00 PM PT (post injury cutoff).
OWNER_FORECAST_CUTOFF_HOUR_PT = 13
OWNER_FILL_FAIR_MIN_UNDER_100X = 0.0
OWNER_FILL_FAIR_MIN_100X_PLUS = ABSOLUTE_MIN_FILL_FAIR
OWNER_HIGH_MULTIPLE = 100.0
TICK_BUFFER = 5
COLLECTION = "KXMVECROSSCATEGORY-R"
TRADE = "/trade-api/v2"

REPO_ROOT = Path(__file__).resolve().parents[1]
COMBOS_JSONL = REPO_ROOT / "data" / "real_kalshi_combos.jsonl"
MAX_LEG_P = 0.999  # reject legs whose model/cal p is >= this (Blindspots 2026-12-01)
NO_INJURY_PULL = "no fresh injury pull supplied"
MAX_FORECAST_AGE_BEFORE_TIP_S = 90 * 60  # Blindspots pass 19: forecast must be <= 90 min before the leg's tip

# BP-64 (Blindspots QA-2026-12-25-1356): refuse a quote whose implied filled multiple
# (contracts / all_in) is below min_target_ratio * combo_row.target_multiple when the
# target is >= 25x. owner_requested / best_effort_fill never relax this.
MIN_TARGET_MULTIPLE_GUARD = 25.0
QUOTE_FAR_BELOW_TARGET = "quote_far_below_target_multiple"
# Acceptable sources for a precomputed cal_p. Stored model_joint is never one.
CAL_P_SOURCES = ("alt_ladder.cal_prob", "engine.alt_ladder.cal_prob", "alt_ladder")


class PlaceComboError(ValueError):
    """Raised for caller errors (flag conflicts, missing mock in tests, etc.)."""


class ComboRowRefusal(PlaceComboError):
    """Raised when a row for real_kalshi_combos.jsonl has no ticker (and no mve)."""


def _refusal_row(reason: str, *, ticket_id: Any = None, placer: Any = None, leg: Any = None,
                 leg_index: Any = None, extra: Optional[Mapping[str, Any]] = None) -> dict:
    row = {
        "ts_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ticket_id": ticket_id,
        "placer": placer,
        "leg_ticker": None if leg is None else (leg.get("ticker") or leg.get("market_ticker")),
        "leg_index": leg_index,
        "reason": reason,
        "source": "place_combo",
    }
    if extra:
        row.update(extra)
    return row


def ensure_combo_ticker(row: Mapping[str, Any]) -> dict:
    """Return a copy of `row` with a non-empty 'ticker'.

    A row that has 'mve' but no (or an empty) 'ticker' gets ticker = mve.
    Raises ComboRowRefusal if neither is present.
    """
    out = dict(row)
    ticker = out.get("ticker")
    if isinstance(ticker, str) and ticker.strip():
        return out
    mve = out.get("mve")
    if isinstance(mve, str) and mve.strip():
        out["ticker"] = mve.strip()
        return out
    raise ComboRowRefusal("combo row has no ticker and no mve; refusing to append")


def append_combo_row(
    row: Mapping[str, Any],
    *,
    path: Optional[Union[str, Path]] = None,
    ledger_path: Optional[Union[str, Path]] = None,
    ticket_id: Optional[str] = None,
    placer: Optional[str] = None,
) -> dict:
    """Append one row to data/real_kalshi_combos.jsonl, guarded on 'ticker'.

    On refusal, logs a line to the placer refusal ledger (reason
    'missing_ticker') and raises ComboRowRefusal; nothing is written to the
    combos file. Returns the row as written.
    """
    try:
        fixed = ensure_combo_ticker(row)
    except ComboRowRefusal:
        _append_ledger(
            [_refusal_row(
                "missing_ticker",
                ticket_id=ticket_id or row.get("ticket_id") or row.get("id"),
                placer=placer,
                extra={"target": "real_kalshi_combos.jsonl"},
            )],
            ledger_path,
        )
        raise
    if path is None and os.environ.get("PYTEST_CURRENT_TEST"):
        # BUG-058: a pytest run must never append (KXMVE-TEST) rows to the real ledger.
        raise PlaceComboError(
            "refusing to append to data/real_kalshi_combos.jsonl under pytest; pass combos_path=tmp_path"
        )
    _stub_problems = _combo_fill_row_problems(fixed)
    if _stub_problems:
        # BP-59: never write a pre-fill stub combo_fill row (no order_id / no legs).
        _append_ledger(
            [_refusal_row(
                "combo_fill_stub_row:" + ",".join(_stub_problems),
                ticket_id=ticket_id or fixed.get("ticket_id") or fixed.get("id"),
                placer=placer,
                extra={"target": "real_kalshi_combos.jsonl"},
            )],
            ledger_path,
        )
        raise ComboRowRefusal(
            "combo_fill row is a pre-fill stub (" + ",".join(_stub_problems) + "); refusing to append"
        )
    # BP-79: sanitize new fill records only; historical rows are never rewritten.
    if str(fixed.get("event") or "") == "combo_fill":
        fixed = sanitize_receipt_logging(fixed)
        # CoS-101: the bet may already be filled, so keep the record but flag invalid provenance.
        _fl = fixed.get("legs") if isinstance(fixed.get("legs"), (list, tuple)) else []
        _flags = list(_ppg_calibration(_fl, ticket=fixed, receipt=True).reasons)
        for _f in ("fill_to_fair", "fill_over_fair"):
            _v = _stored_float(fixed.get(_f))
            if _v is not None and _v < ABSOLUTE_MIN_FILL_FAIR - 1e-12:
                _flags.append(f"receipt_{_f}_below_absolute_floor ({_v:.4f} < {ABSOLUTE_MIN_FILL_FAIR:.2f})")
        if any(isinstance(l, Mapping) and l.get("alt_ladder_cal_p") is not None for l in _fl):
            _rv = fixed.get("rfq_validation")
            if not (isinstance(_rv, Mapping)
                    and _rv.get("validator") == "preplacement_gate.validate_rfq_quote"
                    and _rv.get("allowed") is True):
                _flags.append("receipt_rfq_validation_unverified")
        if _flags:
            fixed["placement_audit_flags"] = _flags
            fixed["receipt_schema_valid"] = False if any(
                f != "receipt_rfq_validation_unverified" for f in _flags
            ) else fixed.get("receipt_schema_valid", False)
        if _receipt_under_target_details(fixed) or fixed.get("allow_under_target") is True:
            _override_problems = []
            if fixed.get("allow_under_target") is not True:
                _override_problems.append("under_target_requires_allow_under_target")
            if not any(isinstance(fixed.get(f), str) and fixed[f].strip()
                       for f in ("allow_under_target_reason", "under_target_override_reason")):
                _override_problems.append("under_target_requires_override_reason")
            if _override_problems:
                _append_ledger(
                    [_refusal_row(",".join(_override_problems),
                                  ticket_id=ticket_id or fixed.get("ticket_id") or fixed.get("id"),
                                  placer=placer, extra={"target": "real_kalshi_combos.jsonl"})],
                    ledger_path,
                )
                raise ComboRowRefusal("; ".join(_override_problems))
    target = Path(path) if path is not None else COMBOS_JSONL
    if str(fixed.get("event") or "") == "combo_fill":
        from scripts.leg_tags import tag_logged_row
        fixed = tag_logged_row(fixed)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(fixed, default=str) + "\n")
    return fixed


# ------------------------------------------------------------------ BP-59 fill-row logging

def _combo_fill_row_problems(row: Mapping[str, Any]) -> list[str]:
    """BP-59: a combo_fill row must be a real post-fill record: order_id and a non-empty legs list."""
    if str(row.get("event") or "") != "combo_fill":
        return []
    problems = []
    oid = row.get("order_id")
    if not (isinstance(oid, str) and oid.strip()) and not (oid is not None and not isinstance(oid, str)):
        problems.append("missing_order_id")
    legs = row.get("legs")
    if not isinstance(legs, (list, tuple)) or not legs:
        problems.append("missing_or_empty_legs")
    return problems


def _receipt_preflight_copy(
    combo_row: Mapping[str, Any],
    *,
    owner_requested: bool,
    override_reason: Optional[str],
    min_target_ratio: float,
    best_effort_fill: bool,
    evaluation: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Validate the same cleaned receipt that logging will write, before accepting."""
    row = dict(combo_row)
    if min_target_ratio < 0.50:
        row["min_target_ratio"] = min_target_ratio
    if best_effort_fill and owner_requested:
        row["best_effort_fill"] = True
    accepted_reason = None
    if evaluation:
        ff = evaluation.get("fill_fair_ratio")
        if ff is not None:
            row["fill_over_fair"] = ff
            row["fill_to_fair"] = ff
        if evaluation.get("contracts") and evaluation.get("all_in"):
            row["fill_multiple_net"] = float(evaluation["contracts"]) / float(evaluation["all_in"])
        if evaluation.get("under_target_override"):
            row["under_target_override"] = True
            row["under_target_override_reason"] = evaluation["under_target_override"]["reason"]
        details = _receipt_under_target_details(row)
        if details:
            accepted_reason = "Accepted quote passed placement checks with " + "; ".join(details)
    return sanitize_receipt_logging(
        row, owner_requested=owner_requested, override_reason=override_reason,
        accepted_reason=accepted_reason,
    )


def build_combo_fill_row(
    combo_row: Mapping[str, Any],
    *,
    legs: Sequence[Mapping[str, Any]],
    ticket_id: Any,
    placer: Any,
    chosen_quote: Optional[Mapping[str, Any]] = None,
    order: Optional[Mapping[str, Any]] = None,
    fills: Optional[Sequence[Mapping[str, Any]]] = None,
    fill_fair_ratio: Optional[float] = None,
    fill_fair_floor: Optional[float] = None,
    owner_requested: bool = False,
    protected_picks: bool = False,
    now: Optional[datetime] = None,
    contracts: Optional[float] = None,
    all_in: Optional[float] = None,
    override_reason: Optional[str] = None,
    accepted_reason: Optional[str] = None,
) -> dict:
    """BP-59: complete a caller combo_row into a full post-fill combo_fill row.

    Fills only missing/empty fields (caller values are never overwritten):
    event=combo_fill, ts_pt, placer, ticket_id, legs (the placed legs, with side_ask
    copied from ask aliases when absent), chosen_quote, order, fills, order_id,
    protected_picks, and fill/fair logging (fill_fair_floor, fill_fair_override,
    override_reason). Never fabricates order/quote/fill objects.
    """
    row = dict(combo_row)
    row.setdefault("event", "combo_fill")
    if not row.get("ts_pt"):
        row["ts_pt"] = (now or datetime.now(PT)).astimezone(PT).isoformat()
    if not row.get("placer"):
        row["placer"] = placer
    if not row.get("ticket_id"):
        row["ticket_id"] = ticket_id
    if not row.get("tag"):
        row["tag"] = ticket_id
    if not isinstance(row.get("legs"), (list, tuple)) or not row.get("legs"):
        out_legs = []
        for l in legs:
            d = dict(l)
            if d.get("side_ask") is None:
                for f in ASK_FIELDS:
                    if d.get(f) is not None:
                        d["side_ask"] = d[f]
                        break
            if not d.get("event_ticker") and d.get("event"):
                d["event_ticker"] = d["event"]
            out_legs.append(d)
        row["legs"] = out_legs
    if not row.get("chosen_quote") and isinstance(chosen_quote, Mapping):
        row["chosen_quote"] = {k: v for k, v in chosen_quote.items() if k != "creator_id"}
    if not row.get("order") and isinstance(order, Mapping):
        row["order"] = dict(order)
    if not row.get("fills") and fills:
        row["fills"] = [dict(f) for f in fills]
    if not row.get("order_id"):
        for src in (row.get("order"), (row.get("fills") or [None])[0] if isinstance(row.get("fills"), list) else None,
                    row.get("chosen_quote")):
            if isinstance(src, Mapping):
                oid = src.get("order_id") or src.get("rfq_creator_order_id")
                if oid:
                    row["order_id"] = oid
                    break
    # BP-64: per-leg p_cal <-> cal_p alias so every logged leg carries p_cal.
    _norm_legs = []
    for l in row["legs"]:
        if isinstance(l, Mapping):
            d = dict(l)
            if d.get("p_cal") is None and d.get("cal_p") is not None:
                d["p_cal"] = d["cal_p"]
            elif d.get("cal_p") is None and d.get("p_cal") is not None:
                d["cal_p"] = d["p_cal"]
            _norm_legs.append(d)
        else:
            _norm_legs.append(l)
    row["legs"] = _norm_legs
    # QA-1356: caller receipt legs often lack cal_p/p_cal while the placed (enriched) legs
    # carry the alt_ladder cal_p. Copy it by (ticker, side); never invent a value.
    _placed_cal: dict = {}
    for _pl in legs or []:
        if isinstance(_pl, Mapping):
            _cv = _pl.get("p_cal") if _pl.get("p_cal") is not None else _pl.get("cal_p")
            if _cv is not None:
                _pk = (str(_pl.get("ticker") or _pl.get("market_ticker") or "").upper(),
                       str(_pl.get("side") or "").strip().lower())
                _placed_cal.setdefault(_pk, (_cv, _pl.get("cal_p_source")))
    for _d in row["legs"]:
        if isinstance(_d, dict) and _d.get("p_cal") is None:
            _pk = (str(_d.get("ticker") or _d.get("market_ticker") or "").upper(),
                   str(_d.get("side") or "").strip().lower())
            if _pk in _placed_cal:
                _cv, _csrc = _placed_cal[_pk]
                _d["p_cal"] = _cv
                if _d.get("cal_p") is None:
                    _d["cal_p"] = _cv
                if _csrc and not _d.get("cal_p_source"):
                    _d["cal_p_source"] = _csrc
    # CoS-101: write the actual alt-ladder calibration of the placed legs into the receipt.
    _placed_alt: dict = {}
    for _pl in legs or []:
        if isinstance(_pl, Mapping) and _pl.get("alt_ladder_cal_p") is not None                 and _pl.get("alt_ladder_cal_source") in CAL_P_SOURCES:
            _pk = (str(_pl.get("ticker") or _pl.get("market_ticker") or "").upper(),
                   str(_pl.get("side") or "").strip().lower())
            _placed_alt.setdefault(_pk, _pl)
    _alt_written = False
    for _d in row["legs"]:
        if isinstance(_d, dict):
            _pk = (str(_d.get("ticker") or _d.get("market_ticker") or "").upper(),
                   str(_d.get("side") or "").strip().lower())
            _pl = _placed_alt.get(_pk)
            if _pl is not None:
                _d["alt_ladder_cal_p"] = _pl["alt_ladder_cal_p"]
                _d["alt_ladder_cal_source"] = _pl["alt_ladder_cal_source"]
                if _d.get("cal_source") in (None, "") and _pl.get("cal_source") not in (None, ""):
                    _d["cal_source"] = _pl["cal_source"]
                if _pl.get("calibration_note"):
                    _d["calibration_note"] = _pl["calibration_note"]
                _alt_written = True
    if _alt_written and row["legs"] and all(
            isinstance(_d, Mapping) and _num_or_none(_d.get("alt_ladder_cal_p")) is not None
            for _d in row["legs"]):
        _alt_joint = float(math.prod(float(_d["alt_ladder_cal_p"]) for _d in row["legs"]))
        _old_joint = _num_or_none(row.get("cal_joint"))
        if _old_joint is not None and not math.isclose(_old_joint, _alt_joint, rel_tol=0.01, abs_tol=1e-9):
            row.setdefault("caller_cal_joint", row.get("cal_joint"))
        row["cal_joint"] = _alt_joint
        row["cal_joint_source"] = "alt_ladder.cal_prob"
        if row.get("calibrated_ev") is not None:
            _c = _num_or_none(contracts if contracts is not None else row.get("contracts"))
            _a = _num_or_none(all_in if all_in is not None else row.get("all_in"))
            if _c and _a and _a > 0:
                row["calibrated_ev"] = _alt_joint * _c / _a

    # BP-79: carry unmodeled markers from the placed legs into caller-supplied receipt legs.
    _placed_unmodeled = {}
    for _pl in legs or []:
        if isinstance(_pl, Mapping) and _receipt_leg_unmodeled(_pl):
            _pk = (str(_pl.get("ticker") or _pl.get("market_ticker") or "").upper(),
                   str(_pl.get("side") or "").strip().lower())
            _placed_unmodeled[_pk] = True
    for _d in row["legs"]:
        if isinstance(_d, dict):
            _pk = (str(_d.get("ticker") or _d.get("market_ticker") or "").upper(),
                   str(_d.get("side") or "").strip().lower())
            if _pk in _placed_unmodeled:
                _d["has_model"] = False
    if owner_requested:
        row["owner_requested"] = True
    row = sanitize_receipt_logging(row)
    # BP-59: ticket-level side_ask / model_p summaries (mean / min over legs) when the caller omitted them.
    _leg_asks = [_num_or_none(l.get("side_ask")) for l in row["legs"] if isinstance(l, Mapping)]
    _leg_mps = [_num_or_none(l.get("model_p")) for l in row["legs"] if isinstance(l, Mapping)]
    if row.get("side_ask") is None and _leg_asks and all(a is not None for a in _leg_asks):
        row["side_ask"] = round(sum(_leg_asks) / len(_leg_asks), 4)
    if row.get("model_p") is None and _leg_mps and all(m is not None for m in _leg_mps):
        row["model_p"] = round(min(_leg_mps), 4)
    if row.get("n_legs") is None:
        row["n_legs"] = len(row["legs"])
    if protected_picks:
        row["protected_picks"] = True
    if "protected_picks" not in row:
        row["protected_picks"] = any(
            isinstance(l, Mapping) and (l.get("protected_picks") is True or is_protected_pick_leg(l))
            for l in row["legs"]
        )
    if fill_fair_ratio is not None and row.get("fill_to_fair") is None:
        row["fill_to_fair"] = fill_fair_ratio
    # BP-63: top-level stake / all_in / allin / contracts / payout and the under_target tag.
    _populate_fill_amounts(row, contracts=contracts, all_in=all_in)
    if fill_fair_floor is not None:
        row["fill_fair_floor"] = float(fill_fair_floor)
        if float(fill_fair_floor) < float(MIN_FILL_FAIR) - 1e-12:
            row["fill_fair_override"] = True
            if not row.get("override_reason"):
                row["override_reason"] = (
                    "owner_requested=True tiered fill/fair floor %.2f below default %.2f (BUG-059)"
                    % (float(fill_fair_floor), float(MIN_FILL_FAIR))
                    if owner_requested else
                    "caller min_fill_fair %.2f below default %.2f" % (float(fill_fair_floor), float(MIN_FILL_FAIR))
                )
        else:
            row.setdefault("fill_fair_override", False)
    from scripts.leg_tags import tag_logged_row
    return tag_logged_row(sanitize_receipt_logging(row, override_reason=override_reason, accepted_reason=accepted_reason))


def _fill_amounts_from_fills(fills: Any) -> tuple[Optional[float], Optional[float]]:
    """BP-63: (contracts, all_in) summed from executed Kalshi fill records.

    contracts = sum(count_fp); all_in = sum(count_fp * held-side price + fee_cost).
    Returns (None, None) when fills are absent or unusable.
    """
    if not isinstance(fills, (list, tuple)) or not fills:
        return None, None
    total_n = 0.0
    total_cost = 0.0
    for f in fills:
        if not isinstance(f, Mapping):
            return None, None
        n = _num_or_none(f.get("count_fp", f.get("count")))
        side = str(f.get("outcome_side") or f.get("side") or "").lower()
        px = _num_or_none(f.get("no_price_dollars")) if side == "no" else _num_or_none(f.get("yes_price_dollars"))
        if n is None or n <= 0 or px is None:
            return None, None
        fee = _num_or_none(f.get("fee_cost")) or 0.0
        total_n += n
        total_cost += n * px + fee
    if total_n <= 0 or total_cost <= 0:
        return None, None
    return round(total_n, 4), round(total_cost, 4)


def _populate_fill_amounts(
    row: dict,
    *,
    contracts: Optional[float] = None,
    all_in: Optional[float] = None,
) -> None:
    """BP-63: fill missing top-level stake, all_in, allin, contracts, payout on a combo_fill row,
    compute filled_mult when absent, and set under_target whenever filled_mult and
    target_multiple are both present. Caller values are never overwritten (except the
    derived under_target flag, which must describe the actual fill)."""
    f_n, f_cost = _fill_amounts_from_fills(row.get("fills"))
    n = f_n if f_n is not None else _num_or_none(contracts)
    cost = f_cost if f_cost is not None else _num_or_none(all_in)
    if row.get("contracts") is None and n is not None and n > 0:
        row["contracts"] = n
    if row.get("all_in") is None and cost is not None and cost > 0:
        row["all_in"] = cost
    ai = _num_or_none(row.get("all_in"))
    if row.get("allin") is None and ai is not None:
        row["allin"] = ai
    if row.get("stake") is None:
        st = _num_or_none(row.get("allin"))
        if st is None:
            st = ai
        if st is not None and st > 0:
            row["stake"] = st
    cn = _num_or_none(row.get("contracts"))
    if row.get("payout") is None and cn is not None and cn > 0:
        # Each combo contract pays $1.00 if the combo wins.
        row["payout"] = cn
    payout = _num_or_none(row.get("payout"))
    stake = _num_or_none(row.get("stake"))
    if stake is None:
        stake = ai
    if row.get("filled_mult") is None and payout and stake and stake > 0:
        row["filled_mult"] = round(payout / stake, 4)
    fm = _num_or_none(row.get("filled_mult"))
    tm = _num_or_none(row.get("target_multiple"))
    if fm is not None and tm is not None and tm > 0:
        row["under_target"] = bool(fm < tm)
        if row["under_target"]:
            row.setdefault("under_target_note", f"filled {fm:g}x below target {tm:g}x")
    # BP-64: top-level aliases fill_multiple / fill_over_fair.
    if row.get("fill_multiple") is None and row.get("filled_mult") is not None:
        row["fill_multiple"] = row["filled_mult"]
    if row.get("fill_over_fair") is None and row.get("fill_to_fair") is not None:
        row["fill_over_fair"] = row["fill_to_fair"]
    # QA-1356: compute fill_to_fair / fill_over_fair when absent and computable:
    # filled multiple / posted (ask-product) multiple.
    if row.get("fill_to_fair") is None or row.get("fill_over_fair") is None:
        _fm2 = _num_or_none(row.get("filled_mult"))
        if _fm2 is None:
            _fm2 = _num_or_none(row.get("fill_multiple"))
        _posted2 = None
        for _f in ("posted_mult", "fair_mult", "ask_mult"):
            _posted2 = _num_or_none(row.get(_f))
            if _posted2 is not None and _posted2 > 0:
                break
            _posted2 = None
        if _posted2 is None:
            _asks2 = []
            for _l in row.get("legs") or []:
                if not isinstance(_l, Mapping):
                    _asks2 = []
                    break
                _a2 = None
                for _af in ASK_FIELDS:
                    _a2 = _num_or_none(_l.get(_af))
                    if _a2 is not None:
                        break
                if _a2 is None or not 0.0 < _a2 < 1.0:
                    _asks2 = []
                    break
                _asks2.append(_a2)
            if _asks2:
                _posted2 = 1.0 / math.prod(_asks2)
        if _fm2 is not None and _posted2 is not None and _posted2 > 0:
            _ftf2 = round(_fm2 / _posted2, 4)
            if row.get("fill_to_fair") is None:
                row["fill_to_fair"] = _ftf2
            if row.get("fill_over_fair") is None:
                row["fill_over_fair"] = row["fill_to_fair"]


def fetch_post_fill_records(client: Any, market_ticker: Optional[str]) -> tuple[Optional[dict], list]:
    """BP-59: read-only GET of the executed order (with initial_count_fp) and fills for the combo market."""
    if not market_ticker or client is None:
        return None, []
    order = None
    fills: list = []
    try:
        st, body = _client_req(client, "GET", f"{TRADE}/portfolio/orders?ticker={market_ticker}&limit=5")
        if st == 200 and isinstance(body, Mapping) and body.get("orders"):
            _match = [o for o in body["orders"] if isinstance(o, Mapping)
                      and (o.get("ticker") or o.get("market_ticker")) in (None, market_ticker)]
            if _match:
                order = dict(_match[0])
    except Exception:  # noqa: BLE001
        order = None
    try:
        st, body = _client_req(client, "GET", f"{TRADE}/portfolio/fills?ticker={market_ticker}&limit=5")
        if st == 200 and isinstance(body, Mapping) and body.get("fills"):
            fills = [dict(f) for f in body["fills"]]
    except Exception:  # noqa: BLE001
        fills = []
    return order, fills


def _norm_name(value: Any) -> str:
    return " ".join(str(value).strip().lower().split())


def _norm_set(values: Any) -> set:
    if values is None:
        return set()
    if isinstance(values, (str, bytes)):
        return {_norm_name(values)}
    return {_norm_name(v) for v in values}


def _is_nba_leg(leg: Mapping[str, Any]) -> bool:
    sport = str(leg.get("sport") or leg.get("league") or "").lower()
    if sport:
        return sport == "nba"
    return str(leg.get("ticker") or leg.get("market_ticker") or "").upper().startswith("KXNBA")


def _parse_aware(value: Any) -> Optional[datetime]:
    """Parse an ISO timestamp (or datetime) that carries a timezone; None if missing/naive/invalid."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return dt if dt.tzinfo is not None else None


def _team_keys(team: Any, team_name: Any = None) -> list:
    return [_norm_name(t) for t in (team, team_name) if t]


def load_forecast_injuries(source: Union[str, Path, Mapping[str, Any]]) -> dict:
    """Derive place_combo injury inputs from a data/predictions/nba_<date>.json forecast.

    `source` is the path to the file or its parsed dict. Returns
    {'forecast_out': team -> [display names Out], 'forecast_fetched_at': top-level
    fetched_at (falls back to injuries_asof), 'team_starters': team -> [names] or None
    when no player carries a truthy pregame_starter}.

    A player is Out when injury_effective_status (falling back to injury_status,
    then injury_raw_status) is 'Out'; the raw status alone is not used, because
    the refetch reclassifies 'Out' rows with probable/questionable wording to
    Questionable. Teams are keyed by both the abbreviation (team) and team_name.
    """
    data = source if isinstance(source, Mapping) else json.loads(Path(source).read_text(encoding="utf-8"))
    out: dict = {}
    starters: dict = {}
    for key, pl in (data.get("players") or {}).items():
        status = (pl.get("injury_effective_status") or pl.get("injury_status")
                  or pl.get("injury_raw_status") or "")
        name = pl.get("display") or key
        keys = _team_keys(pl.get("team"), pl.get("team_name"))
        if str(status).strip().lower() == "out":
            for k in keys:
                out.setdefault(k, []).append(name)
        if pl.get("pregame_starter"):
            for k in keys:
                starters.setdefault(k, []).append(name)
    return {
        "forecast_out": out,
        "forecast_fetched_at": data.get("fetched_at") or data.get("injuries_asof"),
        "team_starters": starters or None,
    }


def check_leg_prechecks(
    legs: Iterable[Mapping[str, Any]],
    *,
    live: bool = False,
    forecast_out: Optional[Mapping[str, Iterable[Any]]] = None,
    fresh_out: Optional[Union[Iterable[Any], Mapping[str, Iterable[Any]]]] = None,
    team_starters: Optional[Mapping[str, Iterable[Any]]] = None,
    forecast_fetched_at: Any = None,
    max_forecast_age_s: float = MAX_FORECAST_AGE_BEFORE_TIP_S,
    max_p: float = MAX_LEG_P,
    ticket_id: Optional[str] = None,
    placer: Optional[str] = None,
    ledger_path: Optional[Union[str, Path]] = None,
    log_refusals: bool = True,
    owner_same_day_forecast_ok: bool = False,
) -> tuple[list[dict], list[str]]:
    """Per-leg pre-placement checks. Returns (failures, warnings).

    1. Reject any leg whose model_p / p_model / uncalibrated_p / cal_p /
       calibrated_p / p is >= max_p (0.999): a near-certain p is a zeroed
       or stale input, not an edge.
    2. NBA legs, stale-injury rule: forecast_out maps team -> players Out in
       the model's forecast snapshot; fresh_out is the set of players Out in
       a fresh pre-tip pull (a flat iterable, or a team -> players mapping).
       Reject an NBA leg whose own player, or any same-team starter, is Out
       in forecast_out but not in fresh_out. team_starters (team -> starters)
       narrows the same-team check to starters; when omitted every
       forecast-out player on the team is treated as a starter (conservative).
       Legs carry 'team' and/or 'player'. If forecast_out or fresh_out is not
       supplied, an NBA leg is refused with 'no fresh injury pull supplied'
       when live=True and only warned about otherwise.
    3. Symmetric (late scratch): also reject an NBA leg whose own player, or a
       same-team starter, is Out in the fresh pull but not Out in forecast_out.
       Same-team fresh Outs are taken from fresh_out[team] when fresh_out is a
       mapping, else from team_starters[team] intersected with the flat set
       (with a flat fresh_out and no team_starters only the leg's own player
       can be checked).
    4. Freshness: forecast_fetched_at (ISO with tz) must be at most
       max_forecast_age_s (90 min) before the leg's own tip (leg['tip'] or
       leg['start_time'], ISO with tz), and not after it. A missing or
       unparseable timestamp refuses the NBA leg when live=True and only warns
       otherwise.
    """
    failures: list[dict] = []
    warnings: list[str] = []
    rows = list(legs)

    def fail(idx: int, leg: Mapping[str, Any], reason: str, **extra: Any) -> None:
        failures.append({"leg_index": idx, "ticker": leg.get("ticker") or leg.get("market_ticker"),
                         "reason": reason, **extra})

    fresh_flat: set = set()
    if isinstance(fresh_out, Mapping):
        for names in fresh_out.values():
            fresh_flat |= _norm_set(names)
    elif fresh_out is not None:
        fresh_flat = _norm_set(fresh_out)
    forecast = {_norm_name(t): _norm_set(v) for t, v in (forecast_out or {}).items()}
    starters = None if team_starters is None else {
        _norm_name(t): _norm_set(v) for t, v in team_starters.items()
    }
    fresh_by_team = ({_norm_name(t): _norm_set(v) for t, v in fresh_out.items()}
                     if isinstance(fresh_out, Mapping) else None)
    have_inputs = forecast_out is not None and fresh_out is not None

    fc_flat: set = set()
    for names in forecast.values():
        fc_flat |= names
    fetched_dt = _parse_aware(forecast_fetched_at)

    def _check_injury(idx: int, leg: Mapping[str, Any]) -> None:
        if not have_inputs:
            if live:
                fail(idx, leg, NO_INJURY_PULL)
            else:
                warnings.append(f"leg {idx}: NBA leg without injury inputs ({NO_INJURY_PULL}); warning only in dry_run")
            return
        team = leg.get("team") or leg.get("player_team")
        player = leg.get("player") or leg.get("player_name")
        if not team and not player:
            fail(idx, leg, "nba_leg_missing_team_and_player")
            return
        if not team:
            # Locate the player's team from the forecast; otherwise cannot clear the leg.
            pn = _norm_name(player)
            team_keys = [t for t, names in forecast.items() if pn in names]
            if not team_keys:
                warnings.append(f"leg {idx}: no team on leg; player not Out in forecast")
                team_keys = []
        else:
            team_keys = [_norm_name(team)]
        stale_names: set = set()
        late_names: set = set()
        own = {_norm_name(player)} if player else set()
        for tk in team_keys:
            out_fc = forecast.get(tk, set())
            if starters is None:
                check = set(out_fc)
            else:
                check = out_fc & (starters.get(tk, set()) | own)
            check |= own & out_fc
            stale_names |= {n for n in check if n not in fresh_flat}
            # Reverse direction: Out in the fresh pull, not Out in the forecast.
            if fresh_by_team is not None:
                fresh_team = fresh_by_team.get(tk, set())
            elif starters is not None:
                fresh_team = fresh_flat & starters.get(tk, set())
            else:
                fresh_team = set()
            if starters is not None:
                fresh_team = fresh_team & (starters.get(tk, set()) | own)
            late_names |= {n for n in (fresh_team | (own & fresh_flat)) if n not in out_fc}
        # A leg with no team: the own player can still be a late scratch.
        if not team_keys:
            late_names |= {n for n in (own & fresh_flat) if n not in fc_flat}
        if stale_names:
            fail(idx, leg, "stale_injury_forecast_out_not_in_fresh_pull", stale_out=sorted(stale_names))
        if late_names:
            fail(idx, leg, "late_scratch_fresh_out_not_in_forecast_out", late_out=sorted(late_names))

    def _check_freshness(idx: int, leg: Mapping[str, Any]) -> None:
        raw_tip = leg.get("tip") or leg.get("start_time")
        tip_dt = _parse_aware(raw_tip)
        if fetched_dt is None:
            if live:
                fail(idx, leg, "nba_forecast_fetched_at_missing")
            else:
                warnings.append(f"leg {idx}: NBA leg without forecast_fetched_at; warning only in dry_run")
        if tip_dt is None:
            if live:
                fail(idx, leg, "nba_leg_tip_missing")
            else:
                warnings.append(f"leg {idx}: NBA leg without a tz-aware tip/start_time; warning only in dry_run")
        if fetched_dt is None or tip_dt is None:
            return
        gap = (tip_dt - fetched_dt).total_seconds()
        if gap < 0:
            fail(idx, leg, "nba_forecast_fetched_after_tip", gap_s=gap)
        elif gap > max_forecast_age_s:
            if owner_same_day_forecast_ok:
                # BUG-059: owner_requested + forecast from the tip's PT date at/after 1:00 PM PT.
                warnings.append(
                    f"leg {idx}: nba_forecast_older_than_90min_before_tip allowed "
                    f"(owner_requested: same-day forecast at/after 1:00 PM PT)")
            else:
                fail(idx, leg, "nba_forecast_older_than_90min_before_tip",
                     gap_min=round(gap / 60.0, 1), max_min=round(max_forecast_age_s / 60.0, 1))

    for idx, leg in enumerate(rows):
        for name in ("model_p", "p_model", "uncalibrated_p", "cal_p", "calibrated_p", "p"):
            raw = leg.get(name)
            if raw is None:
                continue
            try:
                val = float(raw)
            except (TypeError, ValueError):
                continue
            if val >= max_p:
                fail(idx, leg, f"leg_p_ge_{max_p}", p_field=name, p=val)
                break

        if not _is_nba_leg(leg):
            continue
        _check_injury(idx, leg)
        _check_freshness(idx, leg)

    if log_refusals and failures:
        _append_ledger(
            [_refusal_row(f["reason"], ticket_id=ticket_id, placer=placer, leg=rows[f["leg_index"]],
                          leg_index=f["leg_index"],
                          extra={k: v for k, v in f.items() if k not in ("reason", "leg_index", "ticker")})
             for f in failures],
            ledger_path,
        )
    return failures, warnings


@dataclass
class PlaceComboResult:
    decision: str
    allowed: bool
    placed: bool
    dry_run: bool
    live: bool
    reasons: list[str] = field(default_factory=list)
    ticket_id: Optional[str] = None
    placer: Optional[str] = None
    gate: Optional[PlacerGateResult] = None
    cal_joint: Optional[float] = None
    quote_ev: Optional[float] = None
    ev_min: float = QUOTE_EV_MIN
    quote: Optional[dict] = None
    quote_age_s: Optional[float] = None
    pct_of_posted: Optional[float] = None
    all_in: Optional[float] = None
    all_in_tick_buffer: Optional[float] = None
    contracts: Optional[float] = None
    yes_price: Optional[float] = None
    posted_mult: Optional[float] = None
    rfq_id: Optional[str] = None
    market_ticker: Optional[str] = None
    writes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    protected_picks: bool = False  # BUG-058: any leg is a '*PROT' Protected Picks market
    owner_requested: bool = False  # BUG-058: explicit Blaine placement request (relaxes only the per-leg margin)
    owner_requested_relaxed_legs: list[int] = field(default_factory=list)
    prebet_receipt_path: Optional[str] = None  # BP-89
    prebet_audit: Optional[dict] = None  # BP-89
    requote: Optional[dict] = None  # BP-92 requote loop log

    def to_dict(self) -> dict:
        return {
            "decision": self.decision,
            "allowed": self.allowed,
            "placed": self.placed,
            "dry_run": self.dry_run,
            "live": self.live,
            "reasons": list(self.reasons),
            "ticket_id": self.ticket_id,
            "placer": self.placer,
            "gate": None if self.gate is None else self.gate.to_dict(),
            "cal_joint": self.cal_joint,
            "quote_ev": self.quote_ev,
            "ev_min": self.ev_min,
            "quote": self.quote,
            "quote_age_s": self.quote_age_s,
            "pct_of_posted": self.pct_of_posted,
            "all_in": self.all_in,
            "all_in_tick_buffer": self.all_in_tick_buffer,
            "contracts": self.contracts,
            "yes_price": self.yes_price,
            "posted_mult": self.posted_mult,
            "rfq_id": self.rfq_id,
            "market_ticker": self.market_ticker,
            "writes": list(self.writes),
            "notes": list(self.notes),
            "protected_picks": self.protected_picks,
            "owner_requested": self.owner_requested,
            "owner_requested_relaxed_legs": list(self.owner_requested_relaxed_legs),
            "prebet_receipt_path": self.prebet_receipt_path,
            "prebet_audit": self.prebet_audit,
            "requote": self.requote,
        }


def combo_all_in(price: float, contracts: float) -> float:
    """Contracts × price + exact general taker fee (one fee on the combo price)."""
    return float(contracts) * float(price) + kalshi_taker_fee(price, contracts)


def tick_size(price: float) -> float:
    return 0.0001 if price < 0.1 else 0.001


def parse_ts(value: Any) -> datetime:
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    ts = datetime.fromisoformat(text)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def quote_yes_price(quote: Mapping[str, Any]) -> Optional[float]:
    if quote.get("yes_price") is not None:
        try:
            y = float(quote["yes_price"])
            return y if 0 < y < 1 else None
        except (TypeError, ValueError):
            return None
    if quote.get("no_bid_dollars") is not None:
        try:
            y = 1.0 - float(quote["no_bid_dollars"])
            return y if 0 < y < 1 else None
        except (TypeError, ValueError):
            return None
    return None


def quote_contracts(quote: Mapping[str, Any]) -> Optional[float]:
    for name in ("no_contracts_fp", "contracts", "count_fp", "yes_contracts_fp"):
        if quote.get(name) is not None:
            try:
                n = float(quote[name])
                return n if n > 0 else None
            except (TypeError, ValueError):
                return None
    return None


def posted_multiplier(legs: Sequence[Mapping[str, Any]], posted_mult: Optional[float] = None) -> Optional[float]:
    if posted_mult is not None:
        return float(posted_mult)
    asks = []
    for leg in legs:
        ask, _ = _first_field(leg, ASK_FIELDS)
        if ask is None or ask <= 0:
            return None
        asks.append(ask)
    if not asks:
        return None
    prod = math.prod(asks)
    return None if prod <= 0 else 1.0 / prod


def event_ticker_of(leg: Mapping[str, Any]) -> str:
    for name in ("event_ticker", "event", "ev"):
        value = leg.get(name)
        if isinstance(value, str) and value.startswith("KX") and "-" in value:
            return value
    ticker = str(leg.get("ticker") or leg.get("market_ticker") or "")
    parts = ticker.split("-")
    if len(parts) >= 2 and parts[0].startswith("KX"):
        return parts[0] + "-" + parts[1]
    raise PlaceComboError(f"cannot derive event ticker from leg {leg.get('ticker')!r}")


def market_ticker_of(leg: Mapping[str, Any]) -> str:
    ticker = leg.get("ticker") or leg.get("market_ticker")
    if not ticker:
        raise PlaceComboError("leg is missing ticker")
    return str(ticker)


def leg_side(leg: Mapping[str, Any]) -> str:
    side = str(leg.get("side") or "yes").lower()
    return side if side in ("yes", "no") else "yes"


# BUG-053 (Dec 16 2026): engine.alt_ladder.family() calls a leg a prop only when its market label starts with
# 'PROP' (pick_log labels are 'PROP:player_points'). Live placer legs carry the Kalshi series instead
# ('KXNBAPTS', 'KXNBAREB', ...), so every prop was scored as a game line, and every game-line cell in
# alt_ladder_v1.json has w=0, i.e. cal_p = ask. place_combo's EV gate (>= 1.05) could then never pass.
# Map known labels to the alt_ladder vocabulary; an unknown label gets no cal_p (refuse) instead of the ask.
_ALT_PROP_SERIES = frozenset({
    'KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBASTL', 'KXNBABLK', 'KXNBAPRA',
    'KXNBAPR', 'KXNBAPA', 'KXNBARA', 'KXNBASTOCK',
    'KXNHLPTS', 'KXNHLGOAL', 'KXNHLAST', 'KXNHLSOG',
    'KXNFLPASSYDS', 'KXNFLPASSCOMP', 'KXNFLPASSINT', 'KXNFLPASSTDS', 'KXNFLRSHYDS',
    'KXNFLRECYDS', 'KXNFLREC', 'KXNFLANYTD', 'KXNFL2TD',
})
_ALT_PROP_WORDS = frozenset({
    'points', 'rebounds', 'assists', 'threes', 'steals', 'blocks', 'pra', 'pts', 'reb', 'ast',
    'goals', 'sog', 'shots', 'player_points', 'player_rebounds', 'player_assists', 'player_threes',
})
_ALT_GAME_WORDS = frozenset({'ML', 'SPREAD', 'TOTAL', 'MONEYLINE'})
_ALT_GAME_SERIES_SUFFIXES = ('GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL')


# BUG-058 (Dec 23 2026): Kalshi Protected Picks list the same player prop under a '*PROT' series
# ('KXNBAPTSPROT', 'KXNBAREBPROT', 'KXNBAASTPROT', 'KXNBA3PTPROT', 'KXNFLRECPROT', ...). The series is not
# in _ALT_PROP_SERIES, so every PROT leg got market=None and the ticket failed with missing_cal_p.
# Map '<SERIES>PROT' to its underlying prop series when that series is a known alt_ladder prop series.
def prot_underlying_series(label: Any) -> Optional[str]:
    """'KXNBAPTSPROT' -> 'KXNBAPTS' when KXNBAPTS is a known prop series; else None."""
    if not isinstance(label, str):
        return None
    u = label.strip().upper()
    if u.startswith("KX") and u.endswith("PROT") and u[:-4] in _ALT_PROP_SERIES:
        return u[:-4]
    return None


def _leg_labels(leg: Mapping[str, Any]) -> list:
    labels = []
    for name in ("market", "series", "ser"):
        v = leg.get(name)
        if v not in (None, ""):
            labels.append(str(v).strip())
    for name in ("ticker", "market_ticker", "t"):
        v = leg.get(name)
        if isinstance(v, str) and v.upper().startswith("KX") and "-" in v:
            labels.append(v.split("-", 1)[0].strip())
            break
    return labels


def is_protected_pick_leg(leg: Mapping[str, Any]) -> bool:
    """True when the leg is a Kalshi Protected Picks ('*PROT') market."""
    if not isinstance(leg, Mapping):
        return False
    if leg.get("protected_picks") is True:
        return True
    return any(prot_underlying_series(lab) is not None for lab in _leg_labels(leg))



# BP-85 (Blaine Dec 26 2026 2:04-2:05 PM PT, t3154u/t3152u): Protected Picks (*PROT) are ON by
# default for YES legs. A standard YES player-prop leg is moved to its Protected Picks market
# only when the caller supplies that market (leg['prot_ticker'] / 'protected_ticker' /
# 'protected_market_ticker', or prot_ticker_map[ticker]) or marks it prot_available=True
# (then the '<SERIES>PROT' ticker is derived). NO legs and pure-NO slips are never changed.
PROTECTED_PICKS_YES_DEFAULT = True

# BP-87 (Grok Bot / Blaine, Dec 26 2026 3:08 PM PT, ask-aph7iq): default ticket strategy is
# Blaine's Protected YES star-floor strategy. Leg ranking puts *PROT YES star-floor legs first,
# then other YES legs, then NO ceiling legs, each class by highest calibrated hit probability.
# Other modes are opt-in only: strategy_mode="highest_probability" / "input_order", or
# prefer_protected_yes_star_floors=False.
DEFAULT_STRATEGY_MODE = _PPG_DEFAULT_STRATEGY_MODE
PREFER_PROTECTED_YES_STAR_FLOORS = True


def rank_legs_for_strategy(legs, *, strategy_mode: str = DEFAULT_STRATEGY_MODE,
                           prefer_protected_yes_star_floors: bool = PREFER_PROTECTED_YES_STAR_FLOORS):
    """BP-87: rank candidate legs (default Protected YES star-floor first)."""
    return _ppg_rank_legs(legs, strategy_mode=strategy_mode,
                          prefer_protected_yes_star_floors=prefer_protected_yes_star_floors)


def select_legs_for_strategy(pool, n_legs, *, strategy_mode: str = DEFAULT_STRATEGY_MODE,
                             prefer_protected_yes_star_floors: bool = PREFER_PROTECTED_YES_STAR_FLOORS):
    """BP-87: pick the top n_legs from the strategy ranking."""
    return _ppg_select_legs(pool, n_legs, strategy_mode=strategy_mode,
                            prefer_protected_yes_star_floors=prefer_protected_yes_star_floors)


def _prot_ticker_for(leg: Mapping[str, Any], prot_ticker_map: Optional[Mapping[str, str]] = None) -> Optional[str]:
    for name in ("prot_ticker", "protected_ticker", "protected_market_ticker"):
        v = leg.get(name)
        if isinstance(v, str) and v.strip():
            return v.strip()
    tk = str(leg.get("ticker") or leg.get("market_ticker") or "")
    if prot_ticker_map and tk in prot_ticker_map and prot_ticker_map[tk]:
        return str(prot_ticker_map[tk])
    if leg.get("prot_available") is True and "-" in tk:
        series, rest = tk.split("-", 1)
        if series.upper().startswith("KX") and not series.upper().endswith("PROT") \
                and prot_underlying_series(series.upper() + "PROT") is not None:
            return f"{series}PROT-{rest}"
    return None


def apply_protected_picks_default(
    legs: Sequence[Any],
    *,
    enabled: bool = PROTECTED_PICKS_YES_DEFAULT,
    prot_ticker_map: Optional[Mapping[str, str]] = None,
) -> tuple[list, list[str]]:
    """Return (legs, notes). YES legs are moved to their *PROT market when it is known."""
    out: list = []
    notes: list[str] = []
    for leg in legs:
        if not isinstance(leg, Mapping):
            out.append(leg)
            continue
        row = dict(leg)
        if enabled and leg_side(row) == "yes" and not is_protected_pick_leg(row):
            pt = _prot_ticker_for(row, prot_ticker_map)
            if pt:
                orig = row.get("ticker") or row.get("market_ticker")
                row["std_ticker"] = orig
                if row.get("ticker") is not None or row.get("market_ticker") is None:
                    row["ticker"] = pt
                if row.get("market_ticker") is not None:
                    row["market_ticker"] = pt
                if isinstance(row.get("event"), str) and "-" in row["event"]:
                    es, er = row["event"].split("-", 1)
                    if not es.upper().endswith("PROT"):
                        row["event"] = f"{es}PROT-{er}"
                if isinstance(row.get("event_ticker"), str) and "-" in row["event_ticker"]:
                    es, er = row["event_ticker"].split("-", 1)
                    if not es.upper().endswith("PROT"):
                        row["event_ticker"] = f"{es}PROT-{er}"
                if isinstance(row.get("series"), str) and not row["series"].upper().endswith("PROT"):
                    row["series"] = row["series"] + "PROT"
                row["protected_picks"] = True
                notes.append(f"protected_picks default: YES {orig} -> {pt}")
        out.append(row)
    return out, notes

def alt_ladder_market(leg: Mapping[str, Any]) -> Optional[str]:
    """Market label in alt_ladder's vocabulary: 'PROP:<x>' for props, the label itself for game lines.

    Returns None when the leg's market cannot be classified (caller must not fall back to the ask).
    """
    labels = []
    for name in ("market", "series", "ser"):
        v = leg.get(name)
        if v not in (None, ""):
            labels.append(str(v).strip())
    for name in ("ticker", "market_ticker", "t"):
        v = leg.get(name)
        if isinstance(v, str) and v.upper().startswith("KX") and "-" in v:
            labels.append(v.split("-", 1)[0].strip())
            break
    st = leg.get("stat_type")
    if st not in (None, ""):
        labels.append(str(st).strip())
    for lab in labels:
        if lab.upper().startswith("PROP"):
            return lab
    for lab in labels:
        u = lab.upper()
        if u in _ALT_PROP_SERIES or lab.lower() in _ALT_PROP_WORDS:
            return "PROP:" + lab
    for lab in labels:  # BUG-058: Protected Picks series -> underlying prop series label
        base = prot_underlying_series(lab)
        if base is not None:
            return "PROP:" + base
    for lab in labels:
        u = lab.upper()
        if u in _ALT_GAME_WORDS or (u.startswith("KX") and u.endswith(_ALT_GAME_SERIES_SUFFIXES)):
            return lab
    return None


def _stored_float(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def enrich_cal_p(
    legs: Sequence[Mapping[str, Any]],
    params: Optional[Mapping[str, Any]] = None,
) -> tuple[list[dict], Optional[float], list[str]]:
    """Attach alt_ladder cal_p to a shallow copy of each leg; return (legs, joint, notes)."""
    params = load_params() if params is None else params
    out: list[dict] = []
    values: list[float] = []
    notes: list[str] = []
    for index, leg in enumerate(legs):
        row = dict(leg)
        ask, _ = _first_field(row, ASK_FIELDS)
        sport = str(row.get("sport") or row.get("league") or "").lower()
        protected = is_protected_pick_leg(row)
        if protected:
            row["protected_picks"] = True
            if not sport:  # receipts often carry only the series; infer the league from it
                ser = " ".join(_leg_labels(row)).upper()
                for pre, lg in (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl")):
                    if pre in ser:
                        sport = lg
                        break
        market = alt_ladder_market(row) or ""
        model_for_cal = None
        for name in ("model_p", "p_model", "uncalibrated_p"):
            if row.get(name) is not None:
                try:
                    model_for_cal = float(row[name])
                except (TypeError, ValueError):
                    model_for_cal = None
                break
        computed = None
        if params is not None and sport and market and ask is not None:
            computed = cal_prob(model_for_cal, ask, sport, market, params)
        if computed is not None:
            row["cal_p"] = float(computed)
            row["cal_p_source"] = "alt_ladder.cal_prob"
            row["alt_ladder_cal_p"] = float(computed)
            row["alt_ladder_cal_source"] = "alt_ladder.cal_prob"
            # cal_source describes the retained p_cal when the caller supplied one.
            if row.get("cal_source") in (None, ""):
                if row.get("p_cal") is not None and str(row.get("cal_status") or "") == "family_table_shrink":
                    row["cal_source"] = "family_table_shrink"
                elif row.get("p_cal") is None:
                    row["cal_source"] = "alt_ladder.cal_prob"
            if row.get("calibration_note"):
                row["calibration_note"] = (
                    "alt_ladder_cal_p and cal_p were computed by engine.alt_ladder.cal_prob"
                    + (f"; p_cal retains its original calibration ({row.get('cal_source') or row.get('cal_status') or 'unspecified'})."
                       if row.get("p_cal") is not None else ".")
                )
            values.append(float(computed))
        else:
            stored = row.get("cal_p")
            source = str(row.get("cal_p_source") or "")
            alt_source = row.get("alt_ladder_cal_source")
            bad_alt_source = alt_source is not None and str(alt_source) not in CAL_P_SOURCES
            if stored is not None and source in CAL_P_SOURCES and not bad_alt_source:
                try:
                    stored_value = float(stored)
                except (TypeError, ValueError):
                    notes.append(f"leg {index}: stored cal_p is not numeric")
                    return out, None, notes
                if row.get("alt_ladder_cal_p") is not None:
                    alt_value = _stored_float(row.get("alt_ladder_cal_p"))
                    if alt_value is None or abs(alt_value - stored_value) > 1e-4:
                        notes.append(f"leg {index}: alt_ladder_cal_p conflicts with stored cal_p")
                        return out, None, notes
                row["alt_ladder_cal_p"] = stored_value
                row["alt_ladder_cal_source"] = source
                values.append(stored_value)
            else:
                notes.append(
                    f"leg {index}: no alt_ladder cal_p "
                    f"(sport={sport!r} market={market!r} ask={ask!r}"
                    + ("; market not recognized as a prop or game line, not scored as the ask"
                       if not market else "")
                    + ")"
                )
                return out, None, notes
        out.append(row)
    return out, (float(math.prod(values)) if values else None), notes


def quote_ev(cal_joint: float, contracts: float, all_in: float) -> float:
    if all_in <= 0 or contracts <= 0:
        raise PlaceComboError("contracts and all-in must be positive")
    return float(cal_joint) * float(contracts) / float(all_in)


def evaluate_quote(
    quote: Mapping[str, Any],
    *,
    cal_joint: float,
    posted_mult: float,
    our_rfq_id: str,
    self_creator_prefix: Optional[str] = None,
    ev_min: float = QUOTE_EV_MIN,
    max_quote_age_s: float = MAX_QUOTE_AGE_S,
    min_pct_of_posted: float = MIN_PCT_OF_POSTED,
    min_all_in: float = MIN_ALL_IN,
    tick_buffer: int = TICK_BUFFER,
    now: Optional[datetime] = None,
) -> dict:
    """Pure quote + ticket-EV checks. No network."""
    if not (ev_min >= QUOTE_EV_MIN):
        raise PlaceComboError(f"ev_min must be >= {QUOTE_EV_MIN}, got {ev_min}")
    reasons: list[str] = []
    rfq_id = quote.get("rfq_id")
    if rfq_id is None or str(rfq_id) != str(our_rfq_id):
        reasons.append("foreign_or_leftover_rfq")
    if quote.get("status") not in (None, "open"):
        reasons.append("quote_not_open")
    creator = str(quote.get("creator_id") or "")
    if self_creator_prefix and creator.startswith(str(self_creator_prefix)):
        reasons.append("own_maker_quote")

    y = quote_yes_price(quote)
    n = quote_contracts(quote)
    age = None
    pct = None
    all_in = None
    all_in_buf = None
    ev = None
    if y is None:
        reasons.append("missing_yes_price")
    if n is None:
        reasons.append("missing_contracts")
    if y is not None and n is not None:
        all_in = combo_all_in(y, n)
        tick = tick_size(y)
        y_buf = max(y - tick_buffer * tick, tick)
        all_in_buf = combo_all_in(y_buf, n)
        # BUG-059: $1.00 floor with a rounding tolerance down to $0.99 on the quoted all-in.
        all_in_floor = min(min_all_in, MIN_ALL_IN_ROUNDED) if min_all_in == MIN_ALL_IN else min_all_in
        if all_in < all_in_floor - 1e-9:
            reasons.append("all_in_below_floor")
        rounding_shortfall = all_in_floor - 1e-9 <= all_in < min_all_in
        if all_in_buf < min_all_in and not rounding_shortfall:
            reasons.append("all_in_tick_buffer_below_floor")
        if posted_mult and posted_mult > 0:
            pct = (1.0 / y) / float(posted_mult)
            requested_pct = _stored_float(min_pct_of_posted)
            effective_pct = max(ABSOLUTE_MIN_FILL_FAIR, requested_pct) if requested_pct is not None else float("inf")
            if not pct >= effective_pct:
                reasons.append("pct_of_posted_below_60")
        ev = quote_ev(cal_joint, n, all_in)
        if not (ev >= ev_min):
            reasons.append("quote_ev_below_min")
    created = quote.get("created_ts") or quote.get("created_time") or quote.get("ts")
    if created is None:
        reasons.append("missing_quote_ts")
    else:
        stamp = now or datetime.now(timezone.utc)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        age = (stamp.astimezone(timezone.utc) - parse_ts(created)).total_seconds()
        if age >= max_quote_age_s:
            reasons.append("stale_quote")
    return {
        "allowed": not reasons,
        "reasons": reasons,
        "yes_price": y,
        "contracts": n,
        "all_in": all_in,
        "all_in_tick_buffer": all_in_buf,
        "pct_of_posted": pct,
        "quote_ev": ev,
        "quote_age_s": age,
    }


# BUG-058: owner-requested placements keep every safety gate except the per-leg margin. These two
# standing checks (injury status, bid/ask spread < 10c) were enforced by builders, not by place_combo;
# they are enforced here on every call (owner-requested or not) whenever the leg carries the field.
INJURY_STATUS_FIELDS = ("injury_status", "injury_effective_status", "player_status", "availability_status")
BLOCKED_INJURY_STATUSES = frozenset({
    "out", "doubtful", "questionable", "gtd", "game time decision", "game-time decision",
    "dtd", "day-to-day", "day to day", "injured", "ir", "injured reserve", "suspended", "suspension",
})
BID_FIELDS = ("side_bid", "bid", "market_bid", "best_bid")
MAX_LEG_SPREAD = 0.10  # spread < 10c


def _num_or_none(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def check_leg_status_and_spread(legs: Sequence[Mapping[str, Any]]) -> list[str]:
    """Refuse legs whose recorded injury status is Out/Doubtful/Questionable/GTD/DTD (etc.) and legs
    whose recorded side bid/ask spread is >= 10c. Legs without the field are not judged here."""
    reasons: list[str] = []
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping):
            continue
        for f in INJURY_STATUS_FIELDS:
            v = leg.get(f)
            if isinstance(v, str) and " ".join(v.strip().lower().split()) in BLOCKED_INJURY_STATUSES:
                reasons.append(f"leg_injury_status[{i}]:{v.strip()}")
                break
        bid = _num_or_none(leg.get("side_bid"))
        side = str(leg.get("side") or "yes").strip().lower()
        if bid is None and side != "no":  # a bare 'bid' is the YES bid; only compare it on YES legs
            for f in BID_FIELDS[1:]:
                bid = _num_or_none(leg.get(f))
                if bid is not None:
                    break
        ask, _ = _first_field(leg, ASK_FIELDS)
        if bid is not None and ask is not None:
            spread = float(ask) - bid
            if spread >= MAX_LEG_SPREAD - 1e-9:
                reasons.append(f"leg_spread_ge_10c[{i}]:{spread:.4f}")
    return reasons


def owner_same_day_post_cutoff_forecast(forecast_fetched_at: Any, legs: Sequence[Mapping[str, Any]]) -> bool:
    """BUG-059: True when the forecast was fetched on the PT date of every NBA leg's tip, at or after
    1:00 PM PT. False when the timestamp is missing/naive or any NBA leg has no tz-aware tip."""
    fetched = _parse_aware(forecast_fetched_at)
    if fetched is None:
        return False
    f_pt = fetched.astimezone(PT)
    if f_pt.hour < OWNER_FORECAST_CUTOFF_HOUR_PT:
        return False
    nba = [l for l in legs if isinstance(l, Mapping) and _is_nba_leg(l)]
    if not nba:
        return False
    for leg in nba:
        tip = _parse_aware(leg.get("tip") or leg.get("start_time"))
        if tip is None or tip.astimezone(PT).date() != f_pt.date():
            return False
    return True


def owner_fill_fair_floor(combo_row: Optional[Mapping[str, Any]], posted_mult: Optional[float]) -> tuple:
    """BUG-059 tiered fill/fair floor for owner_requested=True.

    Multiple used: the receipt's target_multiple (the ladder tier, e.g. 100x/250x) when combo_row
    carries a positive number; otherwise the posted multiplier 1 / prod(leg side asks).
    >= 100x -> 0.60, < 100x -> 0.80. Unknown multiple -> 0.80 (the stricter tier).
    """
    mult = None
    source = "unknown"
    if isinstance(combo_row, Mapping):
        mult = _num_or_none(combo_row.get("target_multiple"))
        if mult is not None and mult > 0:
            source = "combo_row.target_multiple"
        else:
            mult = None
    if mult is None and posted_mult is not None and posted_mult > 0:
        mult, source = float(posted_mult), "posted_mult"
    floor = OWNER_FILL_FAIR_MIN_100X_PLUS if (mult is not None and mult >= OWNER_HIGH_MULTIPLE)         else OWNER_FILL_FAIR_MIN_UNDER_100X
    return floor, mult, source


def _resolve_mode(live: bool, dry_run: Optional[bool]) -> tuple[bool, bool]:
    if dry_run is None:
        dry_run = not live
    if live and dry_run:
        raise PlaceComboError("live=True cannot be combined with dry_run=True")
    if not live:
        dry_run = True
    return live, dry_run


def _bind_client(live: bool, client: Any) -> Any:
    if not live:
        return client
    if client is not None:
        return client
    if "pytest" in sys.modules:
        raise PlaceComboError(
            "tests must pass a mock client; refused to load the real Kalshi helper"
        )
    return load_kq()


def _client_req(client: Any, method: str, path: str, body: Any = None) -> tuple[int, Any]:
    if client is None:
        raise PlaceComboError("a Kalshi client is required for this step")
    req = client.req if hasattr(client, "req") else client
    return req(method, path, body)


def _select_open_quotes(
    quotes: Iterable[Mapping[str, Any]],
    our_rfq_id: str,
    self_creator_prefix: Optional[str],
) -> list[dict]:
    out = []
    for raw in quotes:
        quote = dict(raw)
        if str(quote.get("rfq_id") or "") != str(our_rfq_id):
            continue
        if quote.get("status") not in (None, "open"):
            continue
        creator = str(quote.get("creator_id") or "")
        if self_creator_prefix and creator.startswith(str(self_creator_prefix)):
            continue
        if quote_yes_price(quote) is None or quote_contracts(quote) is None:
            continue
        out.append(quote)
    out.sort(key=lambda q: quote_yes_price(q) or 1.0)
    return out


# BP-89: mandatory pre-bet audit and immutable receipt.
from research.live_snipe.preplacement_gate import (
    audit_ticket_prebet as audit_ticket_prebet,
    write_prebet_receipt as write_prebet_receipt,
    verify_prebet_receipt as verify_prebet_receipt,
)

_PREBET_TEMP_DIR: Optional[Path] = None
_PREBET_AUDIT_OPTIONS = frozenset({
    "sharp_mode", "sharp_payloads", "sharp_lookup", "sharp_cache_dir",
    "injury_index", "goalie_confirmations", "game_states", "context",
    "market_status", "rfq", "repo_root",
})


def _prebet_temp_dir() -> Path:
    global _PREBET_TEMP_DIR
    if _PREBET_TEMP_DIR is None:
        import atexit
        import shutil
        import tempfile
        _PREBET_TEMP_DIR = Path(tempfile.mkdtemp(prefix="place_combo_prebet_"))
        atexit.register(shutil.rmtree, str(_PREBET_TEMP_DIR), True)
    return _PREBET_TEMP_DIR


def _run_prebet_audit(result: "PlaceComboResult", ticket: dict, *, live: bool,
                      receipt_dir: Optional[Union[str, Path]], audit_kwargs: dict,
                      input_error: Optional[str] = None) -> bool:
    """Audit and persist before any client call. Return False to refuse placement."""
    import logging
    log = logging.getLogger(__name__)
    errors: list[str] = []
    audit: dict = {}
    directory: Optional[Path] = None
    try:
        if receipt_dir is not None:
            directory = Path(receipt_dir)
        elif os.environ.get("PYTEST_CURRENT_TEST") or "pytest" in sys.modules:
            directory = _prebet_temp_dir() / "pytest"
        elif not live:
            # Dry runs must not write into the production receipt directory.
            directory = _prebet_temp_dir() / "dry_run"
        else:
            directory = REPO_ROOT / "research" / "preflight" / "receipts"
    except Exception as exc:
        errors.append(f"prebet_audit:receipt_dir_error:{type(exc).__name__}")

    try:
        if input_error is not None:
            raise PlaceComboError(input_error)
        raw = audit_ticket_prebet(ticket, **audit_kwargs)
        if not isinstance(raw, Mapping):
            raise TypeError("audit did not return a mapping")
        audit = dict(raw)
    except Exception as exc:
        errors.append(f"prebet_audit:error:{type(exc).__name__}: {exc}")
        audit = {
            "schema": "prebet_audit_receipt_v1",
            "immutable": True,
            "stage": "pre_bet",
            "ticket_id": ticket.get("ticket_id"),
            "venue": "kalshi",
            "slate_date": ticket.get("slate_date") or datetime.now(PT).date().isoformat(),
            "audited_at_utc": datetime.now(timezone.utc).isoformat(),
            "audited_at_pt": datetime.now(PT).isoformat(),
            "verdict": "BLOCK",
            "blocks": [{"check": "audit_error", "status": "BLOCK",
                        "detail": f"{type(exc).__name__}: {exc}"}],
            "flags": [], "unverified": [], "pillars": {},
        }
        try:
            import hashlib
            snap = json.loads(json.dumps(ticket, default=str))
            audit["ticket_snapshot"] = snap
            canonical = json.dumps(snap, sort_keys=True, separators=(",", ":"),
                                   default=str, ensure_ascii=False)
            audit["ticket_snapshot_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        except Exception:
            pass

    verdict = audit.get("verdict")
    blocks = audit.get("blocks") or []
    flags = audit.get("flags") or []
    unverified = audit.get("unverified") or []
    pillars = audit.get("pillars") or {}
    try:
        pillar_status = {str(k): (v.get("status") if isinstance(v, Mapping) else v)
                         for k, v in pillars.items()}
        block_list = list(blocks)
        summary = {
            "verdict": verdict,
            "allowed": False,
            "pillars": pillar_status,
            "blocks": block_list,
            "n_blocks": len(block_list),
            "n_flags": len(flags),
            "n_unverified": len(unverified),
            "audited_at_utc": audit.get("audited_at_utc"),
            "audited_at_pt": audit.get("audited_at_pt"),
        }
    except Exception as exc:
        errors.append(f"prebet_audit:invalid_result:{type(exc).__name__}")
        block_list = []
        pillar_status = {}
        summary = {"verdict": verdict, "allowed": False}

    if verdict == "BLOCK" or block_list or "BLOCK" in pillar_status.values():
        if not block_list:
            errors.append("prebet_audit:BLOCK")
        for b in block_list:
            if isinstance(b, Mapping):
                idx = f"[{b['leg_index']}]" if b.get("leg_index") is not None else ""
                msg = f"prebet_audit:{b.get('check') or 'BLOCK'}{idx}"
                result.notes.append(f"{msg}: {b.get('ticker') or ''} {b.get('detail') or ''}".strip())
            else:
                msg = f"prebet_audit:{b}"
            if msg not in errors:
                errors.append(msg)
    elif verdict not in ("PASS", "FLAG", "UNVERIFIED"):
        errors.append(f"prebet_audit:invalid_verdict:{verdict}")

    if directory is not None:
        try:
            to_write = dict(audit)
            to_write.pop("receipt_write", None)
            to_write["placement_note"] = (
                "place_combo enforces this audit: BLOCK, audit errors and receipt failures refuse placement")
            to_write["placement_dry_run"] = not live
            written = write_prebet_receipt(to_write, directory)
            if not isinstance(written, Mapping):
                raise TypeError("receipt writer did not return a mapping")
            if written.get("error"):
                raise PlaceComboError(str(written["error"]))
            path = written.get("path")
            if not path or not Path(path).is_file():
                raise PlaceComboError("pre-bet receipt was not written")
            verified = verify_prebet_receipt(path)
            if not verified.get("ok") or not verified.get("ticket_snapshot_ok"):
                raise PlaceComboError("pre-bet receipt verification failed")
            if written.get("content_sha256") != verified.get("content_sha256"):
                raise PlaceComboError("pre-bet receipt hash mismatch")
            result.prebet_receipt_path = str(path)
            summary["content_sha256"] = written.get("content_sha256")
            summary["receipt_log_path"] = written.get("log_path")
        except Exception as exc:
            errors.append(f"prebet_audit:receipt_error:{type(exc).__name__}: {exc}")

    summary["allowed"] = not errors
    result.prebet_audit = summary
    note = (f"prebet_audit: verdict={verdict} allowed={not errors} "
            f"receipt={result.prebet_receipt_path}")
    result.notes.append(note)
    if errors:
        result.allowed = False
        result.placed = False
        result.reasons.extend(errors)
        result.decision = "refuse" if live else "dry_run_refuse"
        log.warning("%s; %s", note, "; ".join(errors))
        return False
    log.info(note)
    return True


_DEFAULT_TARGET_COST = None
_DEFAULT_COMBO_MAX_STAKE = -1.0


def default_ticket_stake() -> float:
    try:
        from research.bankroll.stake_schedule import default_stake
        return float(default_stake())
    except Exception as exc:
        from datetime import datetime as _dt
        from zoneinfo import ZoneInfo as _ZI
        fb = 5.0 if _dt.now(_ZI("America/Los_Angeles")).date().isoformat() >= "2026-12-31" else 2.50
        print("stake schedule unavailable (%s); using $%.2f per ticket" % (type(exc).__name__, fb), file=sys.stderr)
        return fb


def place_combo(
    legs: Iterable[Mapping[str, Any]],
    *,
    ticket_id: str,
    placer: str,
    ticket_name: Optional[str] = None,
    safe: bool = False,
    posted_mult: Optional[float] = None,
    target_cost_centi_cents: Optional[int] = _DEFAULT_TARGET_COST,
    quote: Optional[Mapping[str, Any]] = None,
    quotes: Optional[Sequence[Mapping[str, Any]]] = None,
    our_rfq_id: Optional[str] = None,
    market_ticker: Optional[str] = None,
    client: Any = None,
    live: bool = False,
    dry_run: Optional[bool] = None,
    ev_min: float = QUOTE_EV_MIN,
    max_quote_age_s: float = MAX_QUOTE_AGE_S,
    min_pct_of_posted: float = MIN_PCT_OF_POSTED,
    min_all_in: float = MIN_ALL_IN,
    tick_buffer: int = TICK_BUFFER,
    now: Optional[datetime] = None,
    alt_ladder_params: Optional[Mapping[str, Any]] = None,
    ledger_path: Optional[Union[str, Path]] = None,
    our_user_id: Optional[str] = None,
    self_creator_prefix: Optional[str] = None,
    collection_ticker: str = COLLECTION,
    accepted_side: str = "no",
    forecast_out: Optional[Mapping[str, Iterable[Any]]] = None,
    fresh_out: Optional[Union[Iterable[Any], Mapping[str, Iterable[Any]]]] = None,
    team_starters: Optional[Mapping[str, Iterable[Any]]] = None,
    forecast_fetched_at: Any = None,
    combo_row: Optional[Mapping[str, Any]] = None,
    combos_path: Optional[Union[str, Path]] = None,
    model_floor: Optional[float] = None,
    approval_waiver: Any = None,
    excluded_series_prefixes: Optional[Sequence[str]] = None,
    min_fill_fair: Optional[float] = MIN_FILL_FAIR,
    preplacement_gate: bool = True,
    stake: Optional[float] = None,
    cash_before: Optional[float] = None,
    blaine_request_id: Optional[str] = None,
    max_stake: float = _DEFAULT_COMBO_MAX_STAKE,
    prior_wave_legs: Optional[Iterable[Any]] = None,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    wave_history_path: Optional[Union[str, Path]] = None,
    wave_id: Optional[str] = None,
    max_wave_exposure_per_leg: int = DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG,
    max_wave_exposure_per_game: Optional[int] = None,
    ticket_live: Optional[bool] = None,
    max_legs_per_game: Optional[int] = DEFAULT_MAX_LEGS_PER_GAME,
    receipt_schema_gate: bool = True,
    owner_requested: bool = False,
    best_effort_fill: bool = False,
    min_target_ratio: float = 0.0,
    allow_under_target: bool = False,
    under_target_override_reason: Optional[str] = None,
    oos_calibration_path: Optional[Union[str, Path]] = None,
    oos_calibration_table: Optional[Mapping[str, Any]] = None,
    oos_min_samples: int = DEFAULT_OOS_MIN_SAMPLES,
    oos_min_dates: int = DEFAULT_OOS_MIN_DATES,
    oos_require_lcb: bool = False,
    allow_quarantined_lowcount_no: bool = False,
    quarantined_lowcount_no_override_reason: Optional[str] = None,
    cos094_spec_path: Optional[Union[str, Path]] = None,
    protected_picks_default: bool = PROTECTED_PICKS_YES_DEFAULT,
    prot_ticker_map: Optional[Mapping[str, str]] = None,
    enforce_late_news_gate: Optional[bool] = None,
    injury_reports: Optional[Mapping[str, Any]] = None,
    nhl_goalie_confirmations: Optional[Mapping[str, Any]] = None,
    allow_early_placement: bool = False,
    early_placement_reason: Optional[str] = None,
    late_news_repo_root: Optional[Union[str, Path]] = None,
    strategy_mode: str = DEFAULT_STRATEGY_MODE,
    prefer_protected_yes_star_floors: bool = PREFER_PROTECTED_YES_STAR_FLOORS,
    existing_tickets: Optional[Iterable[Any]] = None,
    prior_tickets: Optional[Iterable[Any]] = None,
    slate_combos_path: Optional[Union[str, Path]] = None,
    load_slate_history: Optional[bool] = None,
    include_tail_total_boosters: Optional[bool] = None,  # BP-88
    mandatory_prot_yes_player_props: Optional[bool] = None,  # BP-88
    tail_total_context: Optional[Mapping[str, Any]] = None,  # BP-88
    prebet_receipt_dir: Optional[Union[str, Path]] = None,  # BP-89
    prebet_audit_kwargs: Optional[Mapping[str, Any]] = None,  # BP-89
    requote: bool = True,  # BP-92
    requote_rounds: int = 3,  # BP-92
    requote_time_cap_s: float = 60.0,  # BP-92
    requote_early_accept: float = 0.85,  # BP-92
    requote_quote_wait_s: float = 8.0,  # BP-92
    swap_candidates: Optional[Sequence[Mapping[str, Any]]] = None,  # BP-92
    requote_sleep: Any = None,  # BP-92 (tests inject a fake clock sleep)
    ladder_lower_tier: Optional[tuple] = None,  # BP-92 (lower_tier, lower_multiple)
    ladder_rebuild_legs: Optional[Sequence[Mapping[str, Any]]] = None,  # BP-92
    shorten_check: bool = True,  # BP-94
    shorten_drop_legs: Optional[int] = None,  # BP-94
    shorten_payout_tolerance: float = 0.10,  # BP-94
    shorten_min_legs: int = 2,  # BP-94
) -> PlaceComboResult:
    """Create RFQ, fetch quotes, gate, and (only if live=True) accept.

    CoS-039: scripts.kalshi_order_validator runs first. A ticket with a leg missing
    model_p / side ask / model_floor (ticket-level model_floor or combo_row counts),
    a leg from an explicitly excluded series, or more than 2 legs from an
    uncertified/paper-only model without approval_waiver is refused before any client
    call. Quotes with fill/fair < min_fill_fair (0.85) are skipped; there is no upper
    target-multiple cap (Pass 173). model_floor: ticket-level floor when legs do not
    carry one.

    BP-52: research.live_snipe.preplacement_gate is the default gate
    (preplacement_gate=True). validate_pregame_ticket runs before any client
    call (NCAAB ban, model_p required, stake <= $1 unless blaine_request_id,
    cash floor when cash_before is known, wave overlap with lock-leg repeats,
    duplicate tickets); validate_rfq_quote runs on every candidate quote before
    it can be accepted (fill_to_fair >= 0.85, cal_joint > price paid, cal_ev and
    ask_ev logged in result.notes); validate_receipt_schema runs on combo_row
    before a live accept (receipt_schema_gate=True) so a bad receipt blocks the
    order instead of being written. Gate refusals are returned as
    result.reasons entries prefixed 'preplacement_gate:'.

    Writes happen only when live=True (and therefore dry_run is False).

    forecast_out / fresh_out / team_starters feed the NBA stale-injury leg
    check (see check_leg_prechecks); forecast_fetched_at plus each NBA leg's
    'tip'/'start_time' feed its 90-minute freshness rule (required when
    live). combo_row, if given, is appended to
    data/real_kalshi_combos.jsonl (or combos_path) after a successful live
    accept, only through the ticker guard (ticker = mve when ticker is
    absent). A row with neither ticker nor mve is refused before any write.
    """
    _bp94_pregame_kwargs: dict = {}
    live, dry_run = _resolve_mode(live, dry_run)
    if target_cost_centi_cents is None:
        _requested_stake = stake
        if _requested_stake is None and isinstance(combo_row, Mapping):
            _requested_stake = combo_row.get("requested_stake")
        if _requested_stake is None:
            _requested_stake = default_ticket_stake()
        _sv = _num_or_none(_requested_stake)
        if _sv is None or _sv <= 0:
            raise PlaceComboError(f"stake must be a positive number of dollars, got {_requested_stake!r}")
        target_cost_centi_cents = int(round(_sv * 10000))
        stake = _sv
    if max_stake == _DEFAULT_COMBO_MAX_STAKE:
        from research.live_snipe.preplacement_gate import SCHEDULED_MAX_STAKE
        max_stake = SCHEDULED_MAX_STAKE
    if min_fill_fair is None:
        min_fill_fair = 0.0
    if isinstance(min_fill_fair, (int, float)) and not isinstance(min_fill_fair, bool) and min_fill_fair < 0:
        raise PlaceComboError("min_fill_fair must be >= 0")
    if isinstance(min_pct_of_posted, (int, float)) and min_pct_of_posted < 0:
        raise PlaceComboError("min_pct_of_posted must be >= 0")
    if max_stake is not None and isinstance(max_stake, float) and math.isnan(max_stake):
        raise PlaceComboError("max_stake must be finite")
    if min_fill_fair is not None and _num_or_none(min_fill_fair) is None:
        raise PlaceComboError(f"min_fill_fair must be a finite number or None, got {min_fill_fair!r}")
    if not isinstance(owner_requested, bool):
        raise PlaceComboError(f"owner_requested must be a bool, got {owner_requested!r}")
    if not isinstance(best_effort_fill, bool):
        raise PlaceComboError(f"best_effort_fill must be a bool, got {best_effort_fill!r}")
    # BP-64: minimum-multiple abort guard parameters.
    if not isinstance(allow_under_target, bool):
        raise PlaceComboError(f"allow_under_target must be a bool, got {allow_under_target!r}")
    _mtr = _num_or_none(min_target_ratio)
    if _mtr is None or _mtr < 0:
        raise PlaceComboError(f"min_target_ratio must be a non-negative number, got {min_target_ratio!r}")
    min_target_ratio = _mtr
    _under_target_override_ok = bool(allow_under_target) and isinstance(under_target_override_reason, str)         and bool(under_target_override_reason.strip())
    _target_multiple_guard = None
    if isinstance(combo_row, Mapping):
        _tm_guard = _num_or_none(combo_row.get("target_multiple"))
        if _tm_guard is None:  # QA-1356: accept the target_mult alias
            _tm_guard = _num_or_none(combo_row.get("target_mult"))
        if _tm_guard is not None and _tm_guard >= MIN_TARGET_MULTIPLE_GUARD:
            _target_multiple_guard = _tm_guard
    # CoS-101: best_effort_fill no longer relaxes the posted-multiplier or fill/fair floor.
    _best_effort_active = bool(owner_requested) and bool(best_effort_fill)
    if not (ev_min >= QUOTE_EV_MIN):
        raise PlaceComboError(f"ev_min must be >= {QUOTE_EV_MIN}, got {ev_min}")
    # BP-89: both the existing gate and the pre-bet audit inspect prior tickets.
    if existing_tickets is not None:
        existing_tickets = list(existing_tickets)
    if prior_tickets is not None:
        prior_tickets = list(prior_tickets)
    if prior_wave_tickets is not None:
        prior_wave_tickets = list(prior_wave_tickets)
    rows = list(legs)
    rows, _prot_notes = apply_protected_picks_default(
        rows, enabled=bool(protected_picks_default), prot_ticker_map=prot_ticker_map)
    # Pass 174 (BUG-057): scripts.placer_gate reads the preplacement_check ask names only. Give legs that
    # carry just 'side_ask' / 'ask_at_place' an 'ask' copy (on a copy of the leg) so the per-leg gate sees it.
    rows = [
        dict(l, ask=_first_field(l, ASK_FIELDS)[0])
        if isinstance(l, Mapping) and l.get("ask") is None and _first_field(l, ASK_FIELDS)[0] is not None
        else l
        for l in rows
    ]
    result = PlaceComboResult(
        decision="refuse",
        allowed=False,
        placed=False,
        dry_run=dry_run,
        live=live,
        ticket_id=ticket_id,
        placer=placer,
        ev_min=ev_min,
        rfq_id=our_rfq_id,
        market_ticker=market_ticker,
    )
    result.owner_requested = owner_requested
    if best_effort_fill and not owner_requested:
        result.notes.append(
            "best_effort_fill: true ignored; requires owner_requested=True; pct_of_posted_below_60 stays strict")
    result.protected_picks = any(is_protected_pick_leg(l) for l in rows)
    # BP-87: record the strategy mode and the strategy ranking of this ticket's legs.
    _strategy_mode = str(strategy_mode or DEFAULT_STRATEGY_MODE)
    result.notes.append(
        f"strategy_mode: {_strategy_mode} (prefer_protected_yes_star_floors={bool(prefer_protected_yes_star_floors)})")
    try:
        _ranked = rank_legs_for_strategy(
            [l for l in rows if isinstance(l, Mapping)], strategy_mode=_strategy_mode,
            prefer_protected_yes_star_floors=bool(prefer_protected_yes_star_floors))
        result.notes.append("strategy_ranking: " + ", ".join(
            f"{l.get('ticker') or l.get('market_ticker')}|{leg_side(l)}" for l in _ranked))
    except ValueError as _st_exc:
        result.notes.append(f"strategy_ranking error: {_st_exc}")
    if result.protected_picks:
        result.notes.append("protected_picks: true")
    result.notes.extend(_prot_notes)
    if protected_picks_default and any(
            isinstance(l, Mapping) and leg_side(l) == "yes" and not is_protected_pick_leg(l) for l in rows):
        result.notes.append("protected_picks default ON for YES legs; standard YES legs kept because no "
                            "*PROT market was supplied for them")

    # Pass 174 (BUG-057): a live call must carry the receipt row and the cash before betting, or the
    # receipt schema check, the JSONL receipt write and the hard cash floor are all skipped.
    if live:
        _live_missing = []
        if combo_row is None:
            _live_missing.append("live_missing_combo_row")
        _cash_known = cash_before
        if _cash_known is None and isinstance(combo_row, Mapping):
            _cash_known = combo_row.get("cash_before", combo_row.get("balance_before"))
        if _cash_known is None:
            _live_missing.append("live_missing_cash_before")
        if _live_missing:
            result.reasons.extend(_live_missing)
            result.notes.append("live placement refused before any API call: " + ", ".join(_live_missing))
            result.decision = "refuse"
            return result

    # CoS-039: shared validator before any gate work and before any API submission.
    _vticket = dict(combo_row) if isinstance(combo_row, Mapping) else {}
    if model_floor is not None:
        _vticket["model_floor"] = model_floor
    _vkw: dict = {}
    if excluded_series_prefixes is not None:
        _vkw["excluded_series_prefixes"] = tuple(excluded_series_prefixes)
        # Preserve explicit NCAAB exclusion, including legs identified only by sport.
        if any(p and str(p).upper().startswith("KXNCAAMB") for p in _vkw["excluded_series_prefixes"]):
            _vkw["excluded_sports"] = NCAAB_EXCLUDED_SPORTS
    _vrep = _validator_check_order(rows, ticket=_vticket, approval_waiver=approval_waiver, **_vkw)
    if not _vrep["ok"]:
        _verr = KalshiOrderValidationError(_vrep["violations"], ticket_id=ticket_id)
        for v in _verr.violations:
            result.reasons.append(f"validator:{v.get('code')}" + (f"[{v['leg_index']}]" if "leg_index" in v else ""))
        result.notes.append(str(_verr))
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        return result
    if _vrep.get("waiver"):
        result.notes.append(f"validator: paper-cap waiver accepted ({_vrep['waiver']})")

    _ss = check_leg_status_and_spread(rows)
    if _ss:
        result.reasons.extend(_ss)
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        return result

    # CoS-101: refuse mislabeled calibration before any RFQ, even if optional gates are disabled.
    _prov = _ppg_calibration([l for l in rows if isinstance(l, Mapping)], params=alt_ladder_params)
    _prov_reasons = list(_prov.reasons)
    if isinstance(combo_row, Mapping) and isinstance(combo_row.get("legs"), (list, tuple)):
        _prov_row = _ppg_calibration(combo_row["legs"], params=alt_ladder_params)
        for _r in _prov_row.reasons:
            if _r not in _prov_reasons:
                _prov_reasons.append(_r)
    if _prov_reasons:
        result.reasons.extend(f"preplacement_gate:{r}" for r in _prov_reasons)
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        return result

    if preplacement_gate:
        _pp_ticket: dict = dict(combo_row) if isinstance(combo_row, Mapping) else {}
        _pp_ticket["legs"] = rows
        _pp_ticket["ticket_id"] = ticket_id
        if model_floor is not None:
            _pp_ticket["model_floor"] = model_floor
        elif "model_floor" not in _pp_ticket:
            _lf = [l.get("model_floor") for l in rows if isinstance(l, Mapping) and l.get("model_floor") is not None]
            if _lf:
                _pp_ticket["model_floor"] = min(float(x) for x in _lf)
        _pp_stake = stake
        if _pp_stake is None:
            for _f in ("stake", "allin", "all_in", "actual_allin_cost"):
                if _pp_ticket.get(_f) is not None:
                    _pp_stake = _pp_ticket[_f]
                    break
        if _pp_stake is None:
            _pp_stake = float(target_cost_centi_cents) / 10000.0
        _pp_ticket["stake"] = _pp_stake
        _pp_cash = cash_before
        if _pp_cash is None:
            _pp_cash = _pp_ticket.get("cash_before", _pp_ticket.get("balance_before"))
        _eff_wave_history: Optional[Union[str, Path]] = wave_history_path
        if _eff_wave_history is None and combos_path is not None and Path(combos_path).exists():
            _eff_wave_history = combos_path
        elif _eff_wave_history is None and live and COMBOS_JSONL.exists():
            _eff_wave_history = COMBOS_JSONL
        # CoS-086: a live placement that logs to a scratch combos_path (bp66 D25W3 used
        # /tmp/d25w3_place_combo_scratch.jsonl) must still count the real ledger's open
        # same-slate tickets toward the <= 2/leg cap. Skipped under pytest so tests stay
        # isolated from the real ledger.
        _wave_history_paths: list = [_eff_wave_history] if _eff_wave_history is not None else []
        if (live and not os.environ.get("PYTEST_CURRENT_TEST") and COMBOS_JSONL.exists()
                and (_eff_wave_history is None
                     or Path(_eff_wave_history).resolve() != COMBOS_JSONL.resolve())):
            _wave_history_paths.append(COMBOS_JSONL)
        if len(_wave_history_paths) > 1:
            _merged_hist: list = []
            _seen_hist: set = set()
            for _hp in _wave_history_paths:
                for _hr in _ppg_load_history(_hp, slate_date=_pp_ticket.get("slate_date")):
                    _hk = str(_hr.get("tag") or _hr.get("ticket_id") or "") or json.dumps(_hr, sort_keys=True, default=str)
                    if _hk in _seen_hist:
                        continue
                    _seen_hist.add(_hk)
                    _merged_hist.append(_hr)
            _pp_prior_tickets = list(prior_wave_tickets or []) + _merged_hist
            _eff_wave_history = None
        else:
            _pp_prior_tickets = prior_wave_tickets
        # BP-87: slate-wide NO reuse cap (1 ticket) and cross-ticket contradiction check read
        # every already-placed same-slate ticket from data/real_kalshi_combos.jsonl by default
        # in production (live or dry-run), plus combos_path / wave_history_path when given.
        # Under pytest the live ledger is read only when a path is explicitly supplied.
        _b87_paths: list = []
        for _bp in (slate_combos_path, combos_path, wave_history_path):
            if _bp is not None and Path(_bp).exists() and Path(_bp) not in _b87_paths:
                _b87_paths.append(Path(_bp))
        _b87_explicit = bool(_b87_paths) or existing_tickets is not None or prior_tickets is not None
        if not os.environ.get("PYTEST_CURRENT_TEST") and COMBOS_JSONL.exists() \
                and COMBOS_JSONL not in _b87_paths:
            _b87_paths.append(COMBOS_JSONL)
        _b87_load = load_slate_history
        if _b87_load is None:
            if os.environ.get("PYTEST_CURRENT_TEST"):
                _b87_load = bool(_b87_paths) or slate_combos_path is not None
            else:
                _b87_load = True
        _b87_primary = _b87_paths[0] if _b87_paths else slate_combos_path
        _b87_extra: list = []
        _b87_seen: set = set()
        for _bp in _b87_paths[1:]:
            for _br in _ppg_load_history(_bp, slate_date=_pp_ticket.get("slate_date"), open_only=False):
                _bk = str(_br.get("tag") or _br.get("ticket_id") or "") or json.dumps(_br, sort_keys=True, default=str)
                if _bk in _b87_seen:
                    continue
                _b87_seen.add(_bk)
                _b87_extra.append(_br)
        _b87_existing = list(existing_tickets or []) + _b87_extra
        def _bp94_pregame(ticket, **kwargs):
            _bp94_pregame_kwargs.update(kwargs)
            return _ppg_pregame(ticket, **kwargs)

        _pp = _bp94_pregame(
            _pp_ticket,
            existing_tickets=_b87_existing or None,
            prior_tickets=prior_tickets,
            slate_combos_path=_b87_primary,
            load_slate_history=_b87_load,
            prior_wave_legs=prior_wave_legs,
            prior_wave_tickets=_pp_prior_tickets,
            wave_history_path=_eff_wave_history,
            slate_date=_pp_ticket.get("slate_date"),
            wave_id=wave_id or _pp_ticket.get("wave_id"),
            max_wave_exposure_per_leg=max_wave_exposure_per_leg,
            max_wave_exposure_per_game=max_wave_exposure_per_game,
            max_stake=max_stake,
            blaine_request_id=blaine_request_id or _pp_ticket.get("blaine_request_id"),
            cash_before=_pp_cash,
            require_cash=True if live else _pp_cash is not None,
            max_legs_per_game=max_legs_per_game,
            live=(True if (ticket_live or _ppg_ticket_has_live_legs(_pp_ticket, rows)
                           or _ppg_ticket_has_live_legs(combo_row if isinstance(combo_row, Mapping) else None))
                  else ticket_live),
            oos_calibration_path=oos_calibration_path,
            oos_calibration_table=oos_calibration_table,
            oos_min_samples=oos_min_samples,
            oos_min_dates=oos_min_dates,
            oos_now=now,
            oos_require_lcb=oos_require_lcb,
            allow_quarantined_lowcount_no=allow_quarantined_lowcount_no,
            quarantined_lowcount_no_override_reason=quarantined_lowcount_no_override_reason,
            cos094_spec_path=cos094_spec_path,
            enforce_late_news_gate=enforce_late_news_gate,
            late_news_now=now,
            injury_reports=injury_reports,
            nhl_goalie_confirmations=nhl_goalie_confirmations,
            allow_early_placement=allow_early_placement,
            early_placement_reason=early_placement_reason,
            late_news_repo_root=late_news_repo_root,
            include_tail_total_boosters=include_tail_total_boosters,
            mandatory_prot_yes_player_props=mandatory_prot_yes_player_props,
            tail_total_context=tail_total_context,
            prot_ticker_map=prot_ticker_map,
        )
        # BP-88: note vetted tail-total NO boosters on this ticket (informational).
        try:
            _tt_legs = [l for l in rows if isinstance(l, Mapping)
                        and _ttb.is_tail_total_series_leg(l) and leg_side(l) == "no"]
            if _tt_legs:
                result.notes.append("tail_total_no_legs: " + ", ".join(
                    str(l.get("ticker") or l.get("market_ticker")) for l in _tt_legs))
        except Exception as _tt_exc:
            result.notes.append(f"tail_total_boosters note error: {type(_tt_exc).__name__}")
        # CoS-094: anchor-pool view of this ticket's legs (quarantined / capped / repeated
        # low-count NO legs). Informational; the gate above is the fail-closed refusal.
        try:
            _c94_kept, _c94_dropped = _ppg_cos094_pool_filter(
                [l for l in rows if isinstance(l, Mapping)],
                ticket_leg_count=len(rows),
                prior_wave_legs=prior_wave_legs,
                prior_wave_tickets=_pp_prior_tickets,
                spec_path=cos094_spec_path,
            )
            for _lg, _why in _c94_dropped:
                _tk = _lg.get("ticker") or _lg.get("market_ticker")
                result.notes.append(f"cos094_pool_filter drop: {_tk}|{_lg.get('side')} ({_why})")
        except Exception as _c94_exc:  # never mask the gate verdict
            result.notes.append(f"cos094_pool_filter error: {type(_c94_exc).__name__}")
        # place_combo supports single-market checks elsewhere; the parlay-only
        # rule is reported, not used to change existing single-leg behaviour.
        _pp_reasons = [r for r in _pp.reasons if r != "single_leg_not_a_parlay"]
        result.notes.extend(f"preplacement_gate warn: {w}" for w in _pp.warnings)
        if _pp_reasons:
            for r in _pp_reasons:
                result.reasons.append(f"preplacement_gate:{r}")
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            return result
        result.notes.append("preplacement_gate: pregame ticket passed")
    else:
        # CoS-104 is a hard block even when the caller disables the general gate.
        try:
            from research.live_snipe.preplacement_gate import (
                validate_same_side_game_line_stacking as _cos104_validate,
            )
            _cos104_rows = [
                dict(l, side=leg_side(l)) if isinstance(l, Mapping) else l
                for l in rows
            ]
            _cos104 = _cos104_validate(_cos104_rows)
            _cos104_reasons = list(_cos104.reasons)
            if not _cos104.allowed and not _cos104_reasons:
                _cos104_reasons = ["same_side_game_line_unparseable (validation refused)"]
        except Exception as _cos104_exc:
            _cos104_reasons = [
                f"same_side_game_line_unparseable (validation error: {type(_cos104_exc).__name__})"
            ]
        if _cos104_reasons:
            result.reasons.extend(f"preplacement_gate:{r}" for r in _cos104_reasons)
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            return result

    enriched, cal_joint, cal_notes = enrich_cal_p(rows, alt_ladder_params)
    result.notes.extend(cal_notes)
    result.cal_joint = cal_joint
    if cal_joint is None:
        result.reasons.append("missing_cal_p")
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        return result

    # CoS-085B Guardrails 2 & 3 post-enrichment check (catches cal_p shrunk below side_ask
    # or into an unverified OOS bin by enrich_cal_p; never bypassed by owner_requested / best_effort_fill).
    if preplacement_gate:
        _ne_post = _ppg_negative_edge(enriched)
        if not _ne_post.allowed:
            for r in _ne_post.reasons:
                result.reasons.append(f"preplacement_gate:{r}")
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            return result
        _oos_ticket = dict(combo_row) if isinstance(combo_row, Mapping) else {}
        if model_floor is not None:
            _oos_ticket["model_floor"] = model_floor
        _oos_post = _ppg_oos_tier(
            _oos_ticket,
            legs=enriched,
            model_floor=model_floor,
            oos_calibration_path=oos_calibration_path,
            oos_calibration_table=oos_calibration_table,
            min_samples=oos_min_samples,
            min_dates=oos_min_dates,
            now=now,
            require_lcb=oos_require_lcb,
        )
        if not _oos_post.allowed:
            for r in _oos_post.reasons:
                result.reasons.append(f"preplacement_gate:{r}")
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            return result

    gate = check_placeable(
        enriched or rows,
        ticket_id=ticket_id,
        ticket_name=ticket_name,
        placer=placer,
        safe=safe,
        ledger_path=ledger_path,
        log_refusals=True,
    )
    result.gate = gate
    if not gate.allowed:
        failing = list(gate.failing_legs)
        only_margin = bool(failing) and all(
            f.reason == "p_lt_ask_plus_fee_plus_margin" for f in failing
        ) and not any("same game" in n for n in gate.notes)
        if owner_requested and only_margin:
            # BUG-058: explicit Blaine request relaxes ONLY the per-leg p >= ask + fee + 1c rule.
            result.owner_requested_relaxed_legs = [f.index for f in failing]
            result.notes.append(
                "owner_requested: true; per-leg p_lt_ask_plus_fee_plus_margin relaxed for leg(s) "
                + ",".join(str(f.index) for f in failing)
            )
        else:
            result.reasons.append("per_leg_gate")
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            return result

    leg_fail, leg_warn = check_leg_prechecks(
        enriched or rows,
        live=live,
        forecast_out=forecast_out,
        fresh_out=fresh_out,
        team_starters=team_starters,
        forecast_fetched_at=forecast_fetched_at,
        ticket_id=ticket_id,
        placer=placer,
        ledger_path=ledger_path,
        owner_same_day_forecast_ok=bool(owner_requested) and owner_same_day_post_cutoff_forecast(
            forecast_fetched_at, enriched or rows),
    )
    result.notes.extend(leg_warn)
    if leg_fail:
        for f in leg_fail:
            result.reasons.append(f"leg_precheck[{f['leg_index']}]: {f['reason']}")
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        return result

    if combo_row is not None:
        try:
            ensure_combo_ticker(combo_row)
        except ComboRowRefusal:
            _append_ledger(
                [_refusal_row("missing_ticker", ticket_id=ticket_id, placer=placer,
                              extra={"target": "real_kalshi_combos.jsonl"})],
                ledger_path,
            )
            result.reasons.append("combo_row_missing_ticker")
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            return result

    if live and preplacement_gate and receipt_schema_gate:
        # Pass 174 (BUG-057): validate the receipt before any RFQ / accept, not only before the PUT.
        _rs0 = _ppg_receipt(_receipt_preflight_copy(
            combo_row, owner_requested=owner_requested,
            override_reason=under_target_override_reason if _under_target_override_ok else None,
            min_target_ratio=min_target_ratio, best_effort_fill=best_effort_fill))
        if not _rs0.allowed:
            result.reasons = [f"preplacement_gate:receipt:{r}" for r in _rs0.reasons]
            result.decision = "refuse"
            result.notes.append("preplacement_gate: receipt schema refused before any API call")
            return result

    posted = posted_multiplier(enriched, posted_mult)
    result.posted_mult = posted
    if posted is None or posted <= 0:
        result.reasons.append("missing_posted_mult")
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        return result

    # BP-89: mandatory audit + immutable receipt before binding the client or
    # making any collection / RFQ / order API call. Independent of preplacement_gate.
    _audit_ticket = dict(combo_row) if isinstance(combo_row, Mapping) else {}
    _audit_ticket["ticket_id"] = str(ticket_id)
    _audit_ticket["placer"] = placer
    _audit_ticket["venue"] = "kalshi"
    if model_floor is not None:
        _audit_ticket["model_floor"] = model_floor
    if stake is not None:
        _audit_ticket["stake"] = stake
    _audit_legs = []
    for _al in (enriched or rows):
        _ac = dict(_al)
        _ac["ticker"] = market_ticker_of(_al)
        _ac["side"] = leg_side(_al)
        if ticket_live:
            _ac["live"] = True
        _audit_legs.append(_ac)
    _audit_ticket["legs"] = _audit_legs

    _audit_kwargs: dict = {
        "venue": "kalshi", "now": now, "write": False, "stage": "pre_bet",
        "sharp_mode": "offline",
    }
    _audit_prior: list = []
    _audit_prior.extend(prior_wave_tickets or [])
    _audit_prior.extend(existing_tickets or [])
    _audit_prior.extend(prior_tickets or [])
    for _embedded in ("existing_tickets", "prior_tickets"):
        if isinstance(_audit_ticket.get(_embedded), (list, tuple)):
            _audit_prior.extend(_audit_ticket[_embedded])
    _audit_testing = bool(os.environ.get("PYTEST_CURRENT_TEST")) or "pytest" in sys.modules
    _audit_paths: list[Path] = []
    for _ap in (slate_combos_path, combos_path, wave_history_path):
        if _ap is not None and Path(_ap) not in _audit_paths:
            _audit_paths.append(Path(_ap))
    if not _audit_testing and COMBOS_JSONL not in _audit_paths:
        _audit_paths.append(COMBOS_JSONL)
    _audit_load = load_slate_history
    if _audit_load is None:
        _audit_load = bool(_audit_paths)
    if _audit_load and not _audit_paths and not _audit_testing:
        _audit_paths.append(COMBOS_JSONL)
    _audit_history_error = None
    try:
        if _audit_load and _audit_paths:
            from research.live_snipe.preplacement_gate import load_bp87_slate_tickets as _load_audit_history
            _audit_prior.extend(_load_audit_history(
                slate_date=_audit_ticket.get("slate_date") or _audit_ticket.get("date"),
                legs=_audit_legs, combos_path=_audit_paths[0], extra_paths=_audit_paths[1:]))
        _normalized_prior = []
        for _pt in _audit_prior:
            if isinstance(_pt, Mapping):
                _pc = dict(_pt)
                if isinstance(_pc.get("legs"), tuple):
                    _pc["legs"] = list(_pc["legs"])
                _normalized_prior.append(_pc)
            elif isinstance(_pt, (list, tuple)):
                _normalized_prior.append(list(_pt))
        _audit_kwargs["prior_tickets"] = _normalized_prior
    except Exception as _hist_exc:
        _audit_history_error = _hist_exc
    _audit_kwargs["load_slate_history"] = False

    if nhl_goalie_confirmations is not None:
        _audit_kwargs["goalie_confirmations"] = nhl_goalie_confirmations
    if late_news_repo_root is not None:
        _audit_kwargs["repo_root"] = late_news_repo_root
    if _audit_testing:
        _test_root = _prebet_temp_dir() / "empty_root"
        _audit_kwargs.setdefault("repo_root", _test_root)
        _audit_kwargs["sharp_mode"] = "none"
        if _audit_kwargs["repo_root"] == _test_root:
            _audit_kwargs.update(injury_index={}, game_states={}, context={})
            _audit_kwargs.setdefault("goalie_confirmations", {})
    if quotes is not None and not isinstance(quotes, (list, tuple)):
        quotes = list(quotes)
    _audit_quotes = [dict(quote)] if quote is not None else [
        dict(q) for q in (quotes or []) if isinstance(q, Mapping)]
    if _audit_quotes or our_rfq_id is not None:
        _audit_kwargs["rfq"] = {"rfq_id": our_rfq_id, "quotes": _audit_quotes}
    _audit_option_error = None
    if prebet_audit_kwargs is not None:
        if not isinstance(prebet_audit_kwargs, Mapping):
            _audit_option_error = "prebet_audit_kwargs must be a mapping"
        else:
            _unknown_opts = set(prebet_audit_kwargs) - _PREBET_AUDIT_OPTIONS
            if _unknown_opts:
                _audit_option_error = "unsupported prebet_audit_kwargs: " + ", ".join(sorted(map(str, _unknown_opts)))
            else:
                _audit_kwargs.update(prebet_audit_kwargs)
    _audit_input_error = None
    if _audit_history_error is not None or _audit_option_error is not None:
        _audit_input_error = str(_audit_history_error or _audit_option_error)
    if not _run_prebet_audit(result, _audit_ticket, live=live,
                             receipt_dir=prebet_receipt_dir, audit_kwargs=_audit_kwargs,
                             input_error=_audit_input_error):
        return result

    client = _bind_client(live, client)
    writes: list[str] = []

    if live:
        if our_rfq_id is None or market_ticker is None:
            selected = [
                dict(
                    market_ticker=market_ticker_of(leg),
                    event_ticker=event_ticker_of(leg),
                    side=leg_side(leg),
                )
                for leg in enriched
            ]
            status, body = _client_req(
                client,
                "POST",
                f"{TRADE}/multivariate_event_collections/{collection_ticker}",
                dict(selected_markets=selected, with_market_payload=False),
            )
            writes.append(f"POST collection {status}")
            if status != 200 or not (body or {}).get("market_ticker"):
                result.reasons.append("collection_create_failed")
                result.writes = writes
                result.decision = "refuse"
                result.notes.append(f"collection status={status}")
                return result
            market_ticker = body["market_ticker"]
            result.market_ticker = market_ticker
            status, body = _client_req(
                client,
                "POST",
                f"{TRADE}/communications/rfqs",
                dict(
                    market_ticker=market_ticker,
                    target_cost_centi_cents=int(target_cost_centi_cents),
                    rest_remainder=False,
                ),
            )
            writes.append(f"POST rfq {status}")
            if status not in (200, 201) or not (body or {}).get("id"):
                result.reasons.append("rfq_create_failed")
                result.writes = writes
                result.decision = "refuse"
                result.notes.append(f"rfq status={status}")
                return result
            our_rfq_id = body["id"]
            result.rfq_id = our_rfq_id
        if quotes is None and quote is None:
            user = our_user_id
            path = f"{TRADE}/communications/quotes?rfq_id={our_rfq_id}&limit=100"
            if user:
                path += f"&rfq_creator_user_id={user}"
            status, body = _client_req(client, "GET", path)
            raw = (body or {}).get("quotes") or []
            quotes = raw
            result.notes.append(f"fetched {len(raw)} quotes status={status}")

    if our_rfq_id is None:
        result.reasons.append("missing_our_rfq_id")
        result.decision = "dry_run_refuse" if dry_run else "refuse"
        result.writes = writes
        return result
    result.rfq_id = our_rfq_id

    # BP-92: requote loop before quote selection/acceptance (live only; dry runs never write).
    _bp92_log: dict = {}
    if live and requote and quote is None and our_rfq_id is not None:
        try:
            from scripts import bp92_requote as _bp92
            _tm = None
            if isinstance(combo_row, Mapping):
                _tm = _num_or_none(combo_row.get("target_multiple", combo_row.get("target_mult")))
            _bp94_audit_original = (result.prebet_audit, result.prebet_receipt_path)
            _bp94_short_cal = {}
            _bp94_valid_audits = {}

            def _bp94_validate(candidate, rnd):
                from research.live_snipe import fast_parlay_placer as _fp
                from scripts import requote_loop as _rq94
                keys = [(market_ticker_of(l), leg_side(l)) for l in candidate]
                if len(set(keys)) != len(keys):
                    return "duplicate_legs"
                short_posted = posted_multiplier(candidate, None)
                ticket = dict(combo_row) if isinstance(combo_row, Mapping) else {}
                ticket["legs"] = list(candidate)
                ticket["ticket_id"] = ticket_id
                if short_posted is not None:
                    ticket["posted_mult"] = short_posted
                if model_floor is not None:
                    ticket["model_floor"] = model_floor

                if rnd is not None:
                    mt = rnd.get("market_ticker")
                else:
                    mt = None
                day = ticket.get("slate_date") or ticket.get("date") or datetime.now(PT).date().isoformat()
                day = str(day)[:10]
                paths = []
                for ap in (slate_combos_path, combos_path, wave_history_path):
                    if ap is not None and Path(ap) not in paths:
                        paths.append(Path(ap))
                if not (os.environ.get("PYTEST_CURRENT_TEST") or "pytest" in sys.modules):
                    if COMBOS_JSONL not in paths:
                        paths.append(COMBOS_JSONL)
                ls = _fp.combo_leg_set(candidate)
                for ap in paths:
                    ledger = _fp.load_same_day_combos(ap, day)
                    if ls in ledger["leg_sets"]:
                        return "duplicate_combo: same-day leg set in %s" % ledger["leg_sets"][ls]
                    if mt and str(mt) in ledger["tickers"]:
                        return "duplicate_combo: same-day market ticker %s" % mt
                for prior in _audit_prior:
                    if isinstance(prior, Mapping):
                        prior_legs = prior.get("legs") or prior.get("combo_selected") or []
                        prior_mt = prior.get("market_ticker")
                        prior_id = prior.get("ticket_id") or prior.get("ticket") or prior.get("tag")
                        if prior_legs and isinstance(prior_legs, (list, tuple)) and _fp.combo_leg_set(prior_legs) == ls:
                            return "duplicate_combo: %s" % (prior_id or "prior ticket")
                        if mt and prior_mt and str(prior_mt) == str(mt):
                            return "duplicate_combo: market ticker %s" % mt
                    elif isinstance(prior, (list, tuple)) and _fp.combo_leg_set(prior) == ls:
                        return "duplicate_combo: prior ticket"

                if rnd is None:
                    original_rows = {(market_ticker_of(l), leg_side(l)): l for l in rows if isinstance(l, Mapping)}
                    raw_candidate = [original_rows.get((market_ticker_of(l), leg_side(l)), l) for l in candidate]
                    vr = _validator_check_order(raw_candidate, ticket=dict(ticket, legs=list(raw_candidate)),
                                                approval_waiver=approval_waiver, **_vkw)
                    if not vr["ok"]:
                        return "validator: %s" % vr.get("violations")
                    status_bad = check_leg_status_and_spread(candidate)
                    if status_bad:
                        return "leg_status: %s" % status_bad
                    prov = _ppg_calibration(candidate, params=alt_ladder_params)
                    if prov.reasons:
                        return "calibration: %s" % list(prov.reasons)
                    if preplacement_gate:
                        pp_ticket = dict(_pp_ticket)
                        pp_ticket["legs"] = list(raw_candidate)
                        if short_posted is not None and "posted_mult" in pp_ticket:
                            pp_ticket["posted_mult"] = short_posted
                        pp = _ppg_pregame(pp_ticket, **_bp94_pregame_kwargs)
                        if pp.reasons:
                            return "preplacement_gate: %s" % list(pp.reasons)
                    else:
                        from research.live_snipe.preplacement_gate import (
                            validate_same_side_game_line_stacking as _stacking)
                        st = _stacking([dict(l, side=leg_side(l)) for l in candidate])
                        if not st.allowed:
                            return "same_side_game_line_stacking: %s" % list(st.reasons)
                    se, sj, _ = enrich_cal_p(candidate, alt_ladder_params)
                    if sj is None:
                        return "missing_cal_p"
                    _bp94_short_cal[ls] = sj
                    if preplacement_gate:
                        ne = _ppg_negative_edge(se)
                        if not ne.allowed:
                            return "negative_edge: %s" % list(ne.reasons)
                        oo = _ppg_oos_tier(
                            dict(_oos_ticket, legs=list(candidate)), legs=se, model_floor=model_floor,
                            oos_calibration_path=oos_calibration_path,
                            oos_calibration_table=oos_calibration_table,
                            min_samples=oos_min_samples, min_dates=oos_min_dates, now=now,
                            require_lcb=oos_require_lcb)
                        if not oo.allowed:
                            return "oos_tier: %s" % list(oo.reasons)
                    g = check_placeable(se, ticket_id=ticket_id, ticket_name=ticket_name, placer=placer,
                                        safe=safe, ledger_path=ledger_path, log_refusals=False)
                    if not g.allowed:
                        failing = list(g.failing_legs)
                        only_margin = bool(failing) and all(
                            f.reason == "p_lt_ask_plus_fee_plus_margin" for f in failing
                        ) and not any("same game" in n for n in g.notes)
                        if not (owner_requested and only_margin):
                            return "per_leg_gate"
                    lf, _ = check_leg_prechecks(
                        se, live=live, forecast_out=forecast_out, fresh_out=fresh_out,
                        team_starters=team_starters, forecast_fetched_at=forecast_fetched_at,
                        ticket_id=ticket_id, placer=placer, ledger_path=ledger_path,
                        log_refusals=False,
                        owner_same_day_forecast_ok=bool(owner_requested) and
                        owner_same_day_post_cutoff_forecast(forecast_fetched_at, se))
                    if lf:
                        return "leg_precheck: %s" % lf
                    at = dict(_audit_ticket)
                    at["legs"] = [dict(l, ticker=market_ticker_of(l), side=leg_side(l)) for l in candidate]
                    if short_posted is not None and "posted_mult" in at:
                        at["posted_mult"] = short_posted
                    ak = dict(_audit_kwargs)
                    ak.pop("rfq", None)
                    import copy
                    ar = copy.copy(result)
                    ar.notes = []
                    ar.reasons = []
                    if not _run_prebet_audit(ar, at, live=live, receipt_dir=prebet_receipt_dir,
                                             audit_kwargs=ak, input_error=_audit_input_error):
                        return "prebet_audit: %s" % (ar.reasons or ar.prebet_audit)
                    _bp94_valid_audits[ls] = (ar.prebet_audit, ar.prebet_receipt_path)
                    return None

                # Validate the selected shortened quote against the same live quote gates.
                # If the shorter ticket fails, the loop retains the full ticket.
                chosen_q = dict((rnd.get("chosen") or {}).get("quote") or {})
                rid = rnd.get("rfq_id")
                chosen_q["rfq_id"] = chosen_q.get("rfq_id") or rid
                if not (chosen_q.get("id") or chosen_q.get("quote_id")):
                    return "missing_quote_id"
                sj = _bp94_short_cal.get(ls)
                ev = evaluate_quote(
                    chosen_q, cal_joint=sj, posted_mult=short_posted, our_rfq_id=rid,
                    self_creator_prefix=self_creator_prefix, ev_min=ev_min,
                    max_quote_age_s=max_quote_age_s, min_pct_of_posted=min_pct_of_posted,
                    min_all_in=min_all_in, tick_buffer=tick_buffer, now=now)
                if not ev.get("allowed"):
                    return "quote_gate: %s" % list(ev.get("reasons") or [])
                return None

            _bp92_log = _bp92.requote_before_selection(
                sys.modules[__name__], client, result, target_multiple=_tm, enriched=enriched, our_rfq_id=our_rfq_id, quotes=quotes,
                market_ticker=market_ticker, stake=(stake if stake else target_cost_centi_cents / 10000.0),
                collection_ticker=collection_ticker, our_user_id=our_user_id,
                max_rounds=requote_rounds, time_cap_s=requote_time_cap_s,
                early_accept=requote_early_accept, quote_wait_s=requote_quote_wait_s,
                swap_candidates=swap_candidates, sleep=requote_sleep, writes=writes,
                allow_under_target=bool(allow_under_target),
                ladder_lower_tier=ladder_lower_tier, ladder_rebuild_legs=ladder_rebuild_legs,
                shorten_check=shorten_check, shorten_drop_legs=shorten_drop_legs,
                shorten_payout_tolerance=shorten_payout_tolerance,
                shorten_min_legs=shorten_min_legs, shorten_validate=_bp94_validate)
            if _bp92_log.get("best_rfq_id"):
                _bp94_full_enriched = list(enriched)
                _bp94_full_posted = posted
                our_rfq_id = _bp92_log["best_rfq_id"]
                result.rfq_id = our_rfq_id
                quotes = _bp92_log.get("best_quotes") or quotes
                if _bp92_log.get("best_market_ticker"):
                    market_ticker = _bp92_log["best_market_ticker"]
                    result.market_ticker = market_ticker
                if _bp92_log.get("best_legs"):
                    enriched = list(_bp92_log["best_legs"])
                    posted = posted_multiplier(enriched, None)
                    result.posted_mult = posted
                if _bp92_log.get("_shorten_fallback"):
                    from research.live_snipe import fast_parlay_placer as _fp94
                    _ls94 = _fp94.combo_leg_set(enriched)
                    _bp94_original_cal = cal_joint
                    cal_joint = _bp94_short_cal.get(_ls94, cal_joint)
                    result.cal_joint = cal_joint
                    if _ls94 in _bp94_valid_audits:
                        result.prebet_audit, result.prebet_receipt_path = _bp94_valid_audits[_ls94]
                    _bp94_original_combo_row = combo_row
                    if isinstance(combo_row, Mapping):
                        from scripts import requote_loop as _rq95
                        _kept95 = {_rq95.leg_key(l) for l in enriched}
                        _cr95 = dict(combo_row)
                        if isinstance(_cr95.get("legs"), (list, tuple)):
                            _filtered95 = [l for l in _cr95["legs"] if isinstance(l, Mapping)
                                           and _rq95.leg_key(l) in _kept95]
                            _cr95["legs"] = ([dict(l) for l in _filtered95]
                                             if len(_filtered95) == len(enriched)
                                             else [dict(l) for l in enriched])
                        if "combo_selected" in _cr95:
                            _cr95["combo_selected"] = [dict(l) for l in enriched]
                        _cr95["n_legs"] = len(enriched)
                        _cr95["posted_mult"] = posted
                        _cr95["cal_joint"] = cal_joint
                        for _mk95 in ("ticker", "market_ticker", "mve"):
                            if _mk95 in _cr95:
                                _cr95[_mk95] = market_ticker
                        combo_row = _cr95
                    # Use the shortened quote selected by the all-in comparison.
                    _sid94 = (_bp92_log.get("chosen_quote_summary") or {}).get("quote_id")
                    _sq94 = [q for q in quotes if (q.get("id") or q.get("quote_id")) == _sid94]
                    if _sq94:
                        quotes = _sq94
        except Exception as exc:  # never let requoting block a fill
            result.notes.append(f"bp92 requote loop error (kept original RFQ): {type(exc).__name__}: {exc}")
            _bp92_log = {"requote_error": f"{type(exc).__name__}: {exc}"}
    if _bp92_log:
        result.requote = {k: v for k, v in _bp92_log.items()
                          if k not in ("best_quotes", "best_legs", "_shorten_fallback")}

    _bp94_fallback = _bp92_log.get("_shorten_fallback")

    def _bp94_delete(rid):
        if rid:
            from scripts import requote_loop as _rqd
            def _rqdel(method, path, body=None):
                st94, b94 = _client_req(client, method, path, body)
                writes.append("%s %s %s" % (method, path.replace(TRADE, ""), st94))
                return st94, b94
            _rqd.delete_rfq(_rqdel, rid, _bp92_log.setdefault("requote_deleted_rfqs", []))

    def _bp94_restore(reason):
        nonlocal _bp94_fallback, our_rfq_id, quotes, market_ticker, enriched, posted, cal_joint, combo_row
        if not _bp94_fallback:
            return False
        fb = _bp94_fallback
        _bp94_fallback = None
        if our_rfq_id != fb.get("best_rfq_id"):
            _bp94_delete(our_rfq_id)
        our_rfq_id = fb["best_rfq_id"]
        result.rfq_id = our_rfq_id
        quotes = fb.get("best_quotes") or []
        market_ticker = fb.get("best_market_ticker")
        result.market_ticker = market_ticker
        if fb.get("best_legs"):
            enriched = list(fb["best_legs"])
            posted = posted_multiplier(enriched, None)
        else:
            enriched = list(_bp94_full_enriched)
            posted = _bp94_full_posted
        result.posted_mult = posted
        cal_joint = _bp94_original_cal
        result.cal_joint = cal_joint
        combo_row = _bp94_original_combo_row
        result.prebet_audit, result.prebet_receipt_path = _bp94_audit_original
        result.reasons = []
        result.allowed = False
        info = dict(_bp92_log.get("shorten_check") or {})
        info.update(chosen="full", reason="short_ticket_final_check_failed: %s" % reason)
        _bp92_log["shorten_check"] = info
        _bp92_log["chosen_quote_summary"] = fb.get("chosen_quote_summary")
        _bp92_log["best_rfq_id"] = our_rfq_id
        _bp92_log["best_market_ticker"] = market_ticker
        result.requote["chosen_quote_summary"] = fb.get("chosen_quote_summary")
        result.requote["best_rfq_id"] = our_rfq_id
        result.requote["best_market_ticker"] = market_ticker
        result.requote["shorten_check"] = info
        result.notes.append("bp94: kept full ticket after shortened ticket failed: %s" % reason)
        return True

    for _bp94_pass in range(2):
        candidates: list[dict]
        if quote is not None:
            candidates = [dict(quote)]
        else:
            candidates = _select_open_quotes(quotes or [], our_rfq_id, self_creator_prefix)
        if not candidates:
            result.reasons.append("no_open_quotes")
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            result.writes = writes
            if _bp94_restore( ",".join(str(x) for x in result.reasons)):
                continue
            return result

        chosen = None
        chosen_eval = None
        last_eval = None
        # Default 0 fills at the best available quote; an explicit caller minimum is enforced.
        if min_fill_fair is not None and _num_or_none(min_fill_fair) is None:
            raise PlaceComboError(f"min_fill_fair must be a finite number or None, got {min_fill_fair!r}")
        _ff_floor = 0.0 if min_fill_fair is None else float(min_fill_fair)
        for cand in candidates:
            evl = evaluate_quote(
                cand,
                cal_joint=cal_joint,
                posted_mult=posted,
                our_rfq_id=our_rfq_id,
                self_creator_prefix=self_creator_prefix,
                ev_min=ev_min,
                max_quote_age_s=max_quote_age_s,
                min_pct_of_posted=min_pct_of_posted,
                min_all_in=min_all_in,
                tick_buffer=tick_buffer,
                now=now,
            )
            # CoS-101: owner_requested and best_effort_fill no longer relax fill/fair or quote EV.
            if evl.get("contracts") and evl.get("all_in"):
                # CoS-039 / QA-0757: fill/fair floor. fill/fair = (contracts / all_in) * prod(leg side asks).
                # Lower bound only: no upper target-multiple cap (Pass 173).
                _ff = _validator_fill_fair_ratio(evl["contracts"], evl["all_in"],
                                                [_validator_side_ask_of(l) for l in enriched])
                evl["fill_fair_ratio"] = _ff
                if _ff is not None and _ff < float(_ff_floor) - 1e-12:
                    evl["reasons"] = list(evl["reasons"]) + ["fill_fair_below_min"]
                    evl["allowed"] = False
                elif _ff is None or not math.isfinite(float(_ff)):
                    evl["reasons"] = list(evl["reasons"]) + ["fill_fair_unavailable"]
                    evl["allowed"] = False
            if evl.get("contracts") and evl.get("all_in"):
                _q = dict(cand)
                _q["contracts"] = evl["contracts"]
                _q["all_in"] = evl["all_in"]
                if evl.get("yes_price") is not None:
                    _q["yes_price"] = evl["yes_price"]
                _rq = _ppg_rfq(
                    _q,
                    legs=enriched,
                    **({"alt_ladder_params": alt_ladder_params} if alt_ladder_params is not None else {}),
                    cal_joint=cal_joint,
                    posted_mult=posted,
                    # CoS-086: live-mix tickets (some legs live) and legs tagged "live": true
                    # were classified live=False by all(... is_live), skipping the live rules.
                    live=bool(ticket_live) or _ppg_ticket_has_live_legs(
                        combo_row if isinstance(combo_row, Mapping) else None, enriched or rows),
                    min_fill_to_fair=float(_ff_floor) if _ff_floor is not None else 0.85,
                )
                evl["preplacement_rfq"] = _rq.to_dict()
                _rq_reasons = list(_rq.reasons)
                if owner_requested:
                    # Same tier as fill_fair_below_min; every other preplacement RFQ reason still refuses.
                    _rq_ftf = (_rq.metrics or {}).get("fill_to_fair")
                    _rq_aj = (_rq.metrics or {}).get("ask_joint")
                    _rq_fm = (_rq.metrics or {}).get("filled_mult")
                    _absolute_ok = (
                        _rq_ftf is not None and _rq_ftf >= ABSOLUTE_MIN_FILL_FAIR - 1e-9
                        and (_rq_aj is None or _rq_fm is None
                             or _rq_fm * _rq_aj >= ABSOLUTE_MIN_FILL_FAIR - 1e-9)
                    )
                    _rq_reasons = [r for r in _rq_reasons if not (
                        r.startswith("fill_to_fair_below_floor") and _absolute_ok
                        and evl.get("fill_fair_ratio") is not None
                        and evl["fill_fair_ratio"] >= float(_ff_floor) - 1e-12)]
                if _rq_reasons or (not _rq.allowed and not owner_requested):
                    evl["reasons"] = list(evl["reasons"]) + [f"preplacement_gate:{r}" for r in _rq_reasons]
                    evl["allowed"] = False
            # BP-64: minimum-multiple abort guard (Dec 25 Wave 1 filled 2.57x-8.41x on 50x-1000x targets).
            if _target_multiple_guard is not None and evl.get("contracts") and evl.get("all_in"):
                try:
                    _fm = float(evl["contracts"]) / float(evl["all_in"])
                except (TypeError, ValueError, ZeroDivisionError):
                    _fm = None
                if _fm is not None and math.isfinite(_fm):
                    evl["filled_mult"] = _fm
                    _min_mult = float(min_target_ratio) * _target_multiple_guard
                    if _fm < _min_mult - 1e-12:
                        if _under_target_override_ok:
                            evl["under_target_override"] = {
                                "filled_mult": round(_fm, 4), "target_multiple": _target_multiple_guard,
                                "min_multiple": round(_min_mult, 4),
                                "reason": under_target_override_reason.strip()}
                        else:
                            evl["reasons"] = list(evl["reasons"]) + [QUOTE_FAR_BELOW_TARGET]
                            evl["allowed"] = False
                            evl["far_below_target"] = {
                                "filled_mult": round(_fm, 4), "target_multiple": _target_multiple_guard,
                                "min_multiple": round(_min_mult, 4)}
            last_eval = evl
            if evl["allowed"]:
                chosen, chosen_eval = cand, evl
                break
        evl = chosen_eval or last_eval or {}
        _fill_note = "fill ratio %s: fill/fair=%s pct_of_posted=%s minimum=%.4f" % (
            ticket_id, evl.get("fill_fair_ratio"), evl.get("pct_of_posted"), float(_ff_floor))
        result.notes.append(_fill_note)
        import logging
        logging.getLogger(__name__).info(_fill_note)
        result.quote = None if chosen is None else {k: v for k, v in chosen.items() if k != "creator_id"}
        result.quote_age_s = evl.get("quote_age_s")
        result.pct_of_posted = evl.get("pct_of_posted")
        result.all_in = evl.get("all_in")
        result.all_in_tick_buffer = evl.get("all_in_tick_buffer")
        result.contracts = evl.get("contracts")
        result.yes_price = evl.get("yes_price")
        result.quote_ev = evl.get("quote_ev")
        if evl.get("owner_cal_joint_relaxed"):
            result.notes.append(
                "owner_requested: true; preplacement_gate cal_joint_not_above_price_paid relaxed (%s)"
                % (evl.get("owner_cal_joint_relaxed"),))
        if evl.get("best_effort_pct_relaxed"):
            result.notes.append(
                "best_effort_fill: true; owner_requested: true; pct_of_posted_below_40 relaxed (pct_of_posted=%s)"
                % (evl.get("pct_of_posted"),))
        if evl.get("owner_quote_ev_relaxed"):
            result.notes.append(
                "owner_requested: true; quote_ev_below_min relaxed (cal_ev/quote_ev=%s)" % (evl.get("quote_ev"),))
        if evl.get("far_below_target"):
            _fb = evl["far_below_target"]
            result.notes.append(
                "quote_far_below_target_multiple: filled %.4gx vs target %.4gx (min %.4gx = %.2f x target); "
                "owner_requested/best_effort_fill do not relax this; needs allow_under_target=True plus a "
                "non-empty under_target_override_reason" % (
                    _fb["filled_mult"], _fb["target_multiple"], _fb["min_multiple"], float(min_target_ratio)))
            if allow_under_target and not _under_target_override_ok:
                result.notes.append("allow_under_target: true ignored; under_target_override_reason is empty")
        if evl.get("under_target_override"):
            _uo = evl["under_target_override"]
            result.notes.append(
                "under_target_override: allow_under_target=True; filled %.4gx vs target %.4gx (min %.4gx); reason: %s"
                % (_uo["filled_mult"], _uo["target_multiple"], _uo["min_multiple"], _uo["reason"]))
        _prm = (evl.get("preplacement_rfq") or {}).get("metrics") or {}
        if _prm:
            result.notes.append(
                "preplacement_gate rfq: fill_to_fair=%s cal_ev=%s ask_ev=%s cal_joint=%s price_paid=%s" % (
                    _prm.get("fill_to_fair"), _prm.get("cal_ev"), _prm.get("ask_ev"),
                    _prm.get("cal_joint"), _prm.get("price_paid")))
        if chosen is None:
            result.reasons.extend(evl.get("reasons") or ["no_passing_quote"])
            result.decision = "dry_run_refuse" if dry_run else "refuse"
            result.writes = writes
            if _bp94_restore( ",".join(str(x) for x in result.reasons)):
                continue
            return result

        result.allowed = True
        result.reasons = []
        if dry_run:
            result.decision = "dry_run_accept"
            result.placed = False
            result.writes = writes
            result.notes.append("dry_run: would accept this quote, no Kalshi write")
            if _bp94_restore( ",".join(str(x) for x in result.reasons)):
                continue
            return result

        # BP-95 / RT-20261230-01: a higher ladder tier whose inversion is still unresolved
        # after the BP-92 rebuild is not accepted as that tier.
        _bp95_inv = (result.requote or {}).get("ladder_inversion_rebuild") if isinstance(result.requote, Mapping) else None
        if isinstance(_bp95_inv, Mapping) and _bp95_inv.get("resolved") is False:
            result.allowed = False
            result.placed = False
            result.decision = "skip_unresolved_inversion"
            result.reasons = ["unresolved_inversion"]
            result.writes = writes
            result.notes.append(
                "BP-95: unresolved ladder inversion after rebuild (best %s vs lower tier %s at %s); quote not accepted"
                % (_bp95_inv.get("final_mult"), _bp95_inv.get("lower_tier"), _bp95_inv.get("lower_multiple")))
            try:
                result.skipped_reason = "unresolved_inversion"
            except Exception:
                pass
            return result

        # live accept
        if preplacement_gate and receipt_schema_gate and combo_row is not None:
            _rs = _ppg_receipt(_receipt_preflight_copy(
                combo_row, owner_requested=owner_requested,
                override_reason=under_target_override_reason if _under_target_override_ok else None,
                min_target_ratio=min_target_ratio, best_effort_fill=best_effort_fill,
                evaluation=evl))
            if not _rs.allowed:
                result.allowed = False
                result.placed = False
                result.reasons = [f"preplacement_gate:receipt:{r}" for r in _rs.reasons]
                result.decision = "refuse"
                result.writes = writes
                result.notes.append("preplacement_gate: receipt schema refused; quote not accepted")
                if _bp94_restore( ",".join(str(x) for x in result.reasons)):
                    continue
                return result
            result.notes.append("preplacement_gate: receipt schema passed")
        qid = chosen.get("id") or chosen.get("quote_id")
        if not qid:
            result.allowed = False
            result.reasons.append("missing_quote_id")
            result.decision = "refuse"
            result.writes = writes
            if _bp94_restore( ",".join(str(x) for x in result.reasons)):
                continue
            return result
        path = f"{TRADE}/communications/rfqs/{our_rfq_id}/quotes/{qid}/accept"
        try:
            status, body = _client_req(client, "PUT", path, {"accepted_side": accepted_side})
        except Exception:
            # Acceptance outcome is unknown; do not send a second acceptance.
            if _bp94_fallback:
                _bp94_delete(_bp94_fallback.get("best_rfq_id"))
                _bp94_fallback = None
            raise
        writes.append(f"PUT accept {status}")
        result.writes = writes
        result.notes.append(f"accept status={status}")
        # BUG-19: Kalshi's RFQ quote /accept returns HTTP 204 (No Content) on success.
        if status not in (200, 201, 204):
            result.allowed = False
            result.placed = False
            result.reasons.append("accept_failed")
            result.decision = "refuse"
            if _bp94_fallback and not (isinstance(status, int) and 400 <= status < 500):
                # Ambiguous server failure: discard the unused full RFQ and do not retry.
                _bp94_delete(_bp94_fallback.get("best_rfq_id"))
                _bp94_fallback = None
            if _bp94_restore( ",".join(str(x) for x in result.reasons)):
                continue
            return result
        result.placed = True
        result.decision = "accepted"
        break

    if _bp94_fallback:
        if _bp94_fallback.get("best_rfq_id") != our_rfq_id:
            _bp94_delete(_bp94_fallback.get("best_rfq_id"))
        _bp94_fallback = None
    if combo_row is not None:
        # The bet is already placed; a write failure here must not mask that.
        try:
            # BP-59: never log the caller's pre-fill stub. Complete the row with the placed
            # legs, chosen quote, and (read-only) executed order/fills before appending.
            _order_obj, _fills_list = (None, [])
            _caller_order_fill_shaped = False
            _needs_order = not (isinstance(combo_row.get("order"), Mapping)
                                and combo_row["order"].get("initial_count_fp") is not None
                                and combo_row.get("order_id"))
            if _needs_order:
                _order_obj, _fills_list = fetch_post_fill_records(client, market_ticker or combo_row.get("ticker")
                                                                 or combo_row.get("mve"))
                if (isinstance(combo_row.get("order"), Mapping) and _order_obj is not None
                        and combo_row["order"].get("initial_count_fp") is None
                        and _order_obj.get("initial_count_fp") is not None
                        and (not combo_row.get("order_id") or _order_obj.get("order_id") == combo_row.get("order_id"))):
                    # caller stored the fill record as 'order'; keep it, log the real order object.
                    _caller_order_fill_shaped = True
            _log_source = dict(combo_row)
            if evl.get("under_target_override"):
                _log_source["under_target_override"] = True
                _log_source["under_target_override_reason"] = evl["under_target_override"]["reason"]
            if min_target_ratio < 0.50:
                _log_source["min_target_ratio"] = min_target_ratio
            if _best_effort_active:
                _log_source["best_effort_fill"] = True
            _log_details = _receipt_under_target_details(_receipt_preflight_copy(
                combo_row, owner_requested=owner_requested, override_reason=None,
                min_target_ratio=min_target_ratio, best_effort_fill=best_effort_fill,
                evaluation=evl))
            _row_to_write = build_combo_fill_row(
                _log_source,
                override_reason=under_target_override_reason if _under_target_override_ok else None,
                accepted_reason=("Accepted quote passed placement checks with " + "; ".join(_log_details)
                                 if _log_details else "Accepted quote recorded below BP-64 0.50 ratio"),
                legs=enriched or rows,
                ticket_id=ticket_id,
                placer=placer,
                chosen_quote=chosen,
                order=_order_obj,
                fills=_fills_list or None,
                fill_fair_ratio=evl.get("fill_fair_ratio"),
                fill_fair_floor=_ff_floor,
                owner_requested=bool(owner_requested),
                protected_picks=bool(result.protected_picks),
                contracts=result.contracts,
                all_in=result.all_in,
            )
            if _caller_order_fill_shaped and _order_obj is not None:
                _row_to_write.setdefault("order_fill_record", combo_row.get("order"))
                _row_to_write["order"] = dict(_order_obj)
                if not _row_to_write.get("order_id") and _order_obj.get("order_id"):
                    _row_to_write["order_id"] = _order_obj["order_id"]
            _rq_record = evl.get("preplacement_rfq") or {}
            _row_to_write["rfq_validation"] = {
                "validator": "preplacement_gate.validate_rfq_quote",
                "allowed": bool(evl.get("allowed")),
                "rfq_id": our_rfq_id,
                "quote_id": qid,
                "quote_ev": evl.get("quote_ev"),
                "ev_min": float(ev_min),
                "fill_fair_ratio": evl.get("fill_fair_ratio"),
                "fill_fair_floor": float(_ff_floor),
                "reasons": list(_rq_record.get("reasons") or []),
            }
            if owner_requested:
                _row_to_write["owner_requested"] = True
            if evl.get("under_target_override"):
                _uo = evl["under_target_override"]
                _row_to_write["under_target_override"] = True
                _row_to_write["under_target_override_reason"] = _uo["reason"]
                _row_to_write["under_target"] = True
            _row_to_write["prebet_receipt_path"] = result.prebet_receipt_path
            _row_to_write["prebet_audit"] = dict(result.prebet_audit or {})
            if result.requote:
                for _k in ("requote_attempts", "requote_rounds", "requote_improved",
                           "requote_stop_reason", "prob_floor_used", "prob_floor_note",
                           "ladder_inversion_rebuild", "chosen_quote_summary", "shorten_check"):
                    if _k in result.requote:
                        _row_to_write[_k] = result.requote[_k]
            _problems = _combo_fill_row_problems(_row_to_write)
            if _problems:
                _append_ledger(
                    [_refusal_row("combo_fill_row_incomplete_not_written:" + ",".join(_problems),
                                  ticket_id=ticket_id, placer=placer,
                                  extra={"target": "real_kalshi_combos.jsonl", "order_placed": True,
                                         "market_ticker": market_ticker})],
                    ledger_path,
                )
                result.notes.append(
                    "combo row NOT appended: pre-fill/incomplete combo_fill row (" + ",".join(_problems)
                    + "); bet is placed, write the full receipt manually")
            else:
                append_combo_row(_row_to_write, path=combos_path, ledger_path=ledger_path,
                                 ticket_id=ticket_id, placer=placer)
                result.notes.append("combo row appended")
        except Exception as exc:  # noqa: BLE001
            result.notes.append(f"combo row append failed: {exc}")
    return result


def build_arg_parser():
    """BUG-058: CLI for dry-run checks. Never places: live placement stays a library call."""
    import argparse
    ap = argparse.ArgumentParser(description="Dry-run place_combo checks on a legs JSON file.")
    ap.add_argument("--legs-json", required=True, help="JSON file: list of legs, or {legs: [...], ...}")
    ap.add_argument("--ticket-id", default="cli")
    ap.add_argument("--placer", default="scripts/place_combo.py:cli")
    ap.add_argument("--owner-requested", action="store_true", default=False,
                    help="explicit Blaine placement request: relax ONLY the per-leg "
                         "p >= ask + fee + 1c rule (default off)")
    ap.add_argument("--allow-early-placement", action="store_true", default=False,
                    help="BP-85: explicit Blaine request to place ahead of late injury reports / "
                         "NHL starting goalie confirmations (requires --early-placement-reason)")
    ap.add_argument("--early-placement-reason", default=None,
                    help="BP-85: non-empty audit reason for --allow-early-placement")
    ap.add_argument("--no-protected-picks-default", action="store_true", default=False,
                    help="BP-85: disable the default move of YES legs onto supplied *PROT markets")
    ap.add_argument("--prebet-receipt-dir", default=None,
                    help="directory for immutable pre-bet audit receipts")
    ap.add_argument("--best-effort-fill", action="store_true", default=False,
                    help="compatibility flag; default is to fill at the best available quote")
    ap.add_argument("--min-fill-ratio", "--min-fill-fair", dest="min_fill_fair", type=float, default=0.0,
                    help="optional minimum fill/fair ratio (default 0)")
    ap.add_argument("--min-target-ratio", type=float, default=0.0,
                    help="optional minimum fraction of the target multiple (default 0)")
    ap.add_argument("--stake", type=float, default=None,
                    help="dollars per ticket (default: stake schedule; fallback $2.50)")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    payload = json.loads(Path(args.legs_json).read_text())
    legs = payload.get("legs") if isinstance(payload, Mapping) else payload
    import tempfile
    # dry-run CLI check: keep its gate refusals out of the production refusal ledger
    cli_ledger = Path(tempfile.gettempdir()) / "place_combo_cli_refusals.jsonl"
    res = place_combo(legs or [], ticket_id=args.ticket_id, placer=args.placer,
                      owner_requested=bool(args.owner_requested),
                      best_effort_fill=bool(args.best_effort_fill), ledger_path=cli_ledger,
                      allow_early_placement=bool(args.allow_early_placement),
                      early_placement_reason=args.early_placement_reason,
                      protected_picks_default=not bool(args.no_protected_picks_default),
                      enforce_late_news_gate=None,
                      prebet_receipt_dir=args.prebet_receipt_dir,
                      min_fill_fair=args.min_fill_fair,
                      min_target_ratio=args.min_target_ratio,
                      stake=args.stake)
    print(json.dumps(res.to_dict(), default=str, indent=2))
    return 0 if res.allowed else 1


if __name__ == "__main__":
    sys.exit(main())

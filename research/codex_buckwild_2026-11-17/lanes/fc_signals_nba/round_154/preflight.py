"""Offline, fail-closed metadata screen for round-139 F3; no I/O or authentication.

All timestamps are ISO-8601 with explicit offsets. Timestamp fields are objects
{"time": ..., "uncertainty_seconds": ...}. Uncertainty is a symmetric bound.
The caller must independently establish every asserted identity and receipt.
Passing is necessary only for this conservative aid, not study eligibility.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import math


def interval(value):
    if not isinstance(value, dict) or set(value) != {"time", "uncertainty_seconds"}:
        raise ValueError("timestamp and uncertainty required")
    t = datetime.fromisoformat(value["time"].replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("timezone required")
    u = value["uncertainty_seconds"]
    if isinstance(u, bool) or not isinstance(u, (float, int)) or not math.isfinite(u) or not 0 <= u <= 86400:
        raise ValueError("invalid clock uncertainty")
    t = t.astimezone(timezone.utc)
    return t - timedelta(seconds=u), t + timedelta(seconds=u)


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError("invalid number")
    try:
        x = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid number") from exc
    if not x.is_finite():
        raise ValueError("nonfinite number")
    return x


def stressed_cost(ask):
    """Cost per contract under the preregistered fee proxy and +1c stress."""
    p = number(ask)
    if not 0 < p < 1 or p + Decimal('.01') > 1:
        raise ValueError("unavailable stressed price")
    p += Decimal('.01')
    return p + Decimal('.07') * p * (1-p)


def screen(row):
    """Return all detected reasons; empty means only internal screen passed."""
    reasons = []
    if not isinstance(row, dict):
        return ["row_not_object"]
    for name in ("nba_unique_game", "exact_moneyline", "sides_complementary",
                 "binary_terms_include_overtime", "voids_excluded",
                 "source_version_authenticated", "derivation_authenticated",
                 "schedule_authenticated", "books_authenticated", "scraped_before_tip"):
        if row.get(name) is not True:
            reasons.append("missing_or_false_" + name)
    if row.get("source_type") not in ("actionnetwork", "covers"):
        reasons.append("source_type_invalid_or_close_only")
    try:
        money, bets = number(row["pct_money"]), number(row["pct_bets"])
        if not (0 <= money <= 100 and 0 <= bets <= 100 and money-bets >= 15):
            reasons.append("signal_outside_f3_threshold")
    except (KeyError, TypeError, ValueError):
        reasons.append("invalid_signal")
    times = {}
    for name in ("tip", "schedule_receipt", "source_known", "source_receipt", "derivation_receipt", "follow_quote", "fade_quote"):
        try:
            times[name] = interval(row[name])
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            reasons.append("invalid_time_" + name)
    if "tip" in times:
        # decision is an interval when authenticated tip itself is uncertain.
        decision = tuple(t - timedelta(minutes=30) for t in times["tip"])
        for name in ("schedule_receipt", "source_known", "source_receipt", "derivation_receipt", "follow_quote", "fade_quote"):
            if name in times and times[name][1] > decision[0]:
                reasons.append(name + "_not_certainly_before_decision")
        for name, seconds in (("source_known", 3600), ("follow_quote", 60), ("fade_quote", 60)):
            if name in times and (decision[1] - times[name][0]).total_seconds() > seconds:
                reasons.append(name + "_possibly_stale")
    if "source_known" in times and "source_receipt" in times and times["source_known"][1] > times["source_receipt"][0]:
        reasons.append("source_known_not_certainly_before_receipt")
    if "source_receipt" in times:
        for name in ("derivation_receipt", "follow_quote", "fade_quote"):
            if name in times and times["source_receipt"][1] > times[name][0]:
                reasons.append(name + "_not_certainly_after_source_receipt")
    for side in ("follow", "fade"):
        book = row.get(side + "_book")
        if not isinstance(book, dict):
            reasons.append(side + "_book_missing")
            continue
        if book.get("active") is not True:
            reasons.append(side + "_not_active")
        try:
            bid, ask, size = (number(book[k]) for k in ("bid", "ask", "ask_size"))
            if not (0 <= bid <= ask and 0 < ask < 1 and size >= 1 and size == size.to_integral_value()):
                reasons.append(side + "_invalid_book")
        except (KeyError, TypeError, ValueError):
            reasons.append(side + "_invalid_book")
    return reasons

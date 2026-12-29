"""Pure evidence gate; inputs are facts, not prices, settlements, or a grader."""
from dataclasses import dataclass
from datetime import datetime, timezone
import math

EMBARGO_UTC = datetime(2026, 12, 4, 20, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Evidence:
    now: datetime
    threshold_seconds: float | None
    threshold_frozen_before_capture: bool
    side_quote_timestamp_proven: bool
    quote_age_seconds: float | None
    selector_implemented_before_capture: bool
    market_terminal: bool
    settlement_terms_authenticated: bool


def blockers(e: Evidence) -> tuple[str, ...]:
    """Fail closed on every missing prerequisite, with no outcome access."""
    missing = []
    valid_threshold = (isinstance(e.threshold_seconds, (float, int))
                       and not isinstance(e.threshold_seconds, bool)
                       and math.isfinite(e.threshold_seconds)
                       and e.threshold_seconds > 0)
    if not valid_threshold or not e.threshold_frozen_before_capture:
        missing.append("no_frozen_numerical_freshness_rule")
    if not e.side_quote_timestamp_proven:
        missing.append("no_side_specific_quote_timestamp")
    valid_age = (isinstance(e.quote_age_seconds, (float, int))
                 and not isinstance(e.quote_age_seconds, bool)
                 and math.isfinite(e.quote_age_seconds)
                 and e.quote_age_seconds >= 0)
    if not valid_age:
        missing.append("no_valid_quote_age")
    elif valid_threshold and e.quote_age_seconds > e.threshold_seconds:
        missing.append("quote_too_old")
    if not e.selector_implemented_before_capture:
        missing.append("selector_not_frozen_before_capture")
    if e.now.tzinfo is None or e.now.utcoffset() is None:
        missing.append("time_not_timezone_aware")
    elif e.now.astimezone(timezone.utc) < EMBARGO_UTC:
        missing.append("embargo_active")
    if not e.market_terminal:
        missing.append("market_not_terminal")
    if not e.settlement_terms_authenticated:
        missing.append("settlement_terms_not_authenticated")
    return tuple(missing)

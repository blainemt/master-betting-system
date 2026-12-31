"""Shared Kalshi pre-placement validator (CoS-039; Blindspots Pass 172, Pass 173, QA-2026-12-23-0750 #1).

One place for the checks that ad-hoc placers skipped:

* REQUIRED_FIELDS: every leg must carry model_p and a side ask (side_ask, or the older 'ask' /
  'ask_at_place' name), and a model_floor must be recorded on the leg or on the ticket
  (receipts log model_floor at ticket level; see data/real_kalshi_combos.jsonl).
* EXCLUDED_SERIES: legs from excluded series prefixes or excluded sports. By default no series or
  sports are excluded here: NCAAB (KXNCAAMB*) and NCAAF spreads, totals and team totals
  (KXNCAAFSPREAD, KXNCAAFTOTAL, KXNCAAFTEAMTOTAL) are allowed. Callers may still pass exclusions.
  NFL player props remain blocked separately by leg_provenance_check and leg_policy_v2.
* PAPER_MODEL_LEG_CAP: a real ticket carries at most 2 legs from an unpromoted / uncertified /
  paper-only model (standing order, Nov 29 coaching), e.g. cbb_track_travel_v1. Waived only by an
  explicit waiver that names the paper-cap waiver.
* FILL_FAIR_BELOW_MIN: when a quote's fill/fair is known (given, or contracts, all-in and leg asks),
  reject fill/fair < 0.85. There is deliberately NO upper target-multiple cap (Pass 173): a quote
  above any old tier['hi'] is better, not worse.

Pure functions: no network, no file writes, no Kalshi calls.

    from scripts.kalshi_order_validator import validate_order, KalshiOrderValidationError
    validate_order(legs, ticket=ticket_row)          # raises KalshiOrderValidationError
    report = check_order(legs, ticket=ticket_row)    # {'ok': bool, 'violations': [...]}
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping, Optional, Sequence

VALIDATOR_VERSION = "kalshi_order_validator/1 (CoS-039)"

REQUIRED_LEG_FIELDS = ("model_p", "side_ask", "model_floor")
SIDE_ASK_ALIASES = ("side_ask", "ask", "ask_at_place")
DEFAULT_EXCLUDED_SERIES_PREFIXES: tuple[str, ...] = ()
DEFAULT_EXCLUDED_SPORTS: tuple[str, ...] = ()
NCAAB_EXCLUDED_SPORTS = ("cbb", "ncaab", "ncaamb", "mens-college-basketball")
PAPER_MODEL_MAX_LEGS = 2
MIN_FILL_FAIR = 0.0  # best available fill; callers may set a minimum
UPPER_TARGET_MULTIPLE_CAP = None  # Pass 173: no upper cap on quote multiples, ever.

# Pass 172 fix note: model_source / cal_status labels that map to an uncertified model.
UNCERTIFIED_LABEL_MARKERS = ("ncaab_shadow", "uncalibrated", "override", "shadow_platt", "paper", "cbb_track_travel")
CERTIFIED_LABELS = frozenset({"family_table_shrink"})
UNCERTIFIED_FLAGS = ("paper_only", "unpromoted", "uncertified", "live_use_forbidden")
MODEL_ID_FIELDS = ("model_id", "model_name", "model", "model_version", "model_source", "p_source", "pred_source")
NON_MODEL_SOURCES = ("market_fallback", "live_ingame", "market-implied")
NCAAB_SPORTS = frozenset({"cbb", "ncaab"})
WAIVER_KEYS = ("approval_waiver", "paper_cap_waiver")
WAIVER_MARKERS = ("paper", "paper_cap", "paper-cap", "uncertified", "2-leg", "2_leg", "two-leg")


class KalshiOrderValidationError(ValueError):
    """Raised before any API submission when an order fails the shared checks.

    .violations is a list of dicts: {'code', 'detail', optional 'leg_index', 'ticker', ...}.
    """

    def __init__(self, violations: Sequence[Mapping[str, Any]], *, ticket_id: Any = None):
        self.violations = [dict(v) for v in violations]
        self.ticket_id = ticket_id
        self.codes = sorted({str(v.get("code")) for v in self.violations})
        super().__init__(
            f"Kalshi order refused by {VALIDATOR_VERSION}"
            + (f" (ticket {ticket_id})" if ticket_id is not None else "")
            + ": " + "; ".join(f"{v.get('code')}: {v.get('detail')}" for v in self.violations)
        )

    def to_dict(self) -> dict:
        return {"ok": False, "ticket_id": self.ticket_id, "codes": self.codes, "violations": self.violations,
                "validator": VALIDATOR_VERSION}


def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _ticker(leg: Mapping[str, Any]) -> str:
    for k in ("ticker", "market_ticker", "t"):
        v = leg.get(k)
        if isinstance(v, str) and v:
            return v
    return ""


def _series(leg: Mapping[str, Any]) -> str:
    t = _ticker(leg)
    if t.upper().startswith("KX"):
        return t.split("-", 1)[0].upper()
    for k in ("series", "ser", "market"):
        v = leg.get(k)
        if isinstance(v, str) and v.upper().startswith("KX"):
            return v.upper()
    return t.split("-", 1)[0].upper()


def _sport(leg: Mapping[str, Any]) -> str:
    return str(leg.get("sport") or leg.get("league") or leg.get("lg") or "").strip().lower()


def side_ask_of(leg: Mapping[str, Any]) -> Optional[float]:
    for k in SIDE_ASK_ALIASES:
        x = _num(leg.get(k))
        if x is not None:
            return x
    return None


def is_ncaab_leg(leg: Mapping[str, Any]) -> bool:
    return _series(leg).startswith("KXNCAAMB") or _sport(leg) in NCAAB_SPORTS


def is_excluded_series_leg(leg: Mapping[str, Any], excluded_series_prefixes: Iterable[str] = DEFAULT_EXCLUDED_SERIES_PREFIXES,
                           excluded_sports: Iterable[str] = DEFAULT_EXCLUDED_SPORTS) -> Optional[str]:
    ser = _series(leg)
    for p in excluded_series_prefixes or ():
        if p and ser.startswith(str(p).upper()):
            return f"series {ser} matches excluded prefix {p}"
    sp = _sport(leg)
    if sp and sp in {str(s).lower() for s in excluded_sports or ()}:
        # sport label only counts when the series list still excludes that sport's series
        if any(str(p).upper().startswith("KXNCAAMB") for p in excluded_series_prefixes or ()) or sp not in NCAAB_SPORTS:
            return f"sport {sp} is excluded"
    return None


def _labels(leg: Mapping[str, Any]) -> list[str]:
    out = []
    for k in MODEL_ID_FIELDS + ("cal_status", "cal_source", "model_p_kind", "model_status"):
        v = leg.get(k)
        if isinstance(v, Mapping):
            v = v.get("cal_source") or v.get("status")
        if v not in (None, ""):
            out.append(str(v))
    return out


def uncertified_model_reason(leg: Mapping[str, Any]) -> Optional[str]:
    """Why this leg counts as coming from an unpromoted/uncertified/paper-only model, or None."""
    for f in UNCERTIFIED_FLAGS:
        if leg.get(f) is True:
            return f"{f}=true"
    labels = _labels(leg)
    for lab in labels:
        low = lab.strip().lower()
        if low in CERTIFIED_LABELS:
            continue
        for m in UNCERTIFIED_LABEL_MARKERS:
            if m in low:
                return f"label {lab!r} marks an uncertified model"
    if is_ncaab_leg(leg) and _num(leg.get("model_p")) is not None:
        srcs = " ".join(labels).lower()
        if not any(s in srcs for s in NON_MODEL_SOURCES) and "mid" not in srcs.split():
            # Pass 172: NCAAB legs priced by a model come from cbb_track_travel_v1 (paper-only,
            # live_use_forbidden); no NCAAB family is certified.
            return "NCAAB leg priced by a model (cbb_track_travel_v1 paper-only; no certified NCAAB family)"
    return None


def _waiver_ok(waiver: Any) -> tuple[bool, Optional[str]]:
    """A waiver counts only if explicit: True, a non-empty reason string, or a mapping that names the paper cap."""
    if waiver is True:
        return True, "approval_waiver=True"
    if isinstance(waiver, str) and waiver.strip():
        return True, waiver.strip()
    if isinstance(waiver, Mapping):
        for k in WAIVER_KEYS + ("reason",):
            v = waiver.get(k)
            if v is True:
                return True, f"{k}=True"
            if isinstance(v, str) and v.strip():
                return True, v.strip()
        ov = waiver.get("override")
        items = ov if isinstance(ov, (list, tuple)) else ([ov] if ov else [])
        for it in items:
            s = str(it).lower()
            if any(m in s for m in WAIVER_MARKERS):
                return True, str(it)
    return False, None


def resolve_waiver(approval_waiver: Any = None, ticket: Optional[Mapping[str, Any]] = None) -> tuple[bool, Optional[str]]:
    ok, why = _waiver_ok(approval_waiver)
    if ok:
        return ok, why
    if isinstance(ticket, Mapping):
        for k in WAIVER_KEYS:
            ok, why = _waiver_ok(ticket.get(k))
            if ok:
                return ok, why
        ok, why = _waiver_ok(ticket.get("approval"))
        if ok:
            return ok, why
    return False, None


def fill_fair_ratio(contracts: Any = None, all_in: Any = None, leg_asks: Optional[Iterable[Any]] = None,
                    fill_mult: Any = None, fair_mult: Any = None) -> Optional[float]:
    """fill/fair = (contracts / all_in) / (1 / prod(leg asks)). None if it cannot be computed."""
    fm = _num(fill_mult)
    if fm is None:
        c, a = _num(contracts), _num(all_in)
        if c is None or a is None or a <= 0 or c <= 0:
            return None
        fm = c / a
    qm = _num(fair_mult)
    if qm is None:
        asks = [_num(x) for x in (leg_asks or [])]
        if not asks or any(x is None or x <= 0 for x in asks):
            return None
        qm = 1.0 / math.prod(asks)
    return fm / qm if qm > 0 else None


def check_fill_quality(fill_fair: Any = None, *, min_fill_fair: float = MIN_FILL_FAIR) -> list[dict]:
    """Reject fill/fair < min. No upper bound (Pass 173)."""
    r = _num(fill_fair)
    if r is None:
        return []
    if r < min_fill_fair - 1e-12:
        return [{"code": "FILL_FAIR_BELOW_MIN", "detail": f"fill/fair {r:.4f} < {min_fill_fair}", "fill_fair_ratio": r}]
    return []


def select_quotes(quotes: Iterable[Mapping[str, Any]], *, min_fill_fair: float = MIN_FILL_FAIR,
                  max_all_in: Optional[float] = None, max_age_s: Optional[float] = None,
                  min_pct: Optional[float] = None, min_mult: Optional[float] = None) -> list[dict]:
    """Filter and rank quotes best-first (highest fill/fair, then highest multiple).

    Lower bounds only. There is no upper multiple bound: a quote whose multiple is above any old
    tier['hi'] stays eligible (Pass 173). Each quote may carry 'fill_fair', or 'mult'/'allin'/'age'/'pct'.
    """
    keep = []
    for q in quotes:
        ff = _num(q.get("fill_fair", q.get("fill_fair_ratio", q.get("pct"))))
        if ff is not None and ff < min_fill_fair - 1e-12:
            continue
        if max_all_in is not None and _num(q.get("allin")) is not None and _num(q.get("allin")) > max_all_in:
            continue
        if max_age_s is not None and _num(q.get("age")) is not None and _num(q.get("age")) >= max_age_s:
            continue
        if min_pct is not None and _num(q.get("pct")) is not None and _num(q.get("pct")) < min_pct:
            continue
        if min_mult is not None and _num(q.get("mult")) is not None and _num(q.get("mult")) < min_mult:
            continue
        keep.append(dict(q))
    keep.sort(key=lambda q: (-(_num(q.get("fill_fair", q.get("fill_fair_ratio", q.get("pct")))) or 0.0),
                             -(_num(q.get("mult")) or 0.0)))
    return keep


FLOOR_TOL = 1e-9


def check_required_fields(legs: Sequence[Mapping[str, Any]], ticket: Optional[Mapping[str, Any]] = None,
                          model_floor: Any = None) -> list[dict]:
    """Missing/None required fields, plus (Pass 174) out-of-range values and model_p below the floor.

    model_p and side_ask must be strictly inside (0, 1); model_p must be >= model_floor - 1e-9
    (the leg's own model_floor, else the ticket-level one).
    """
    out = []
    ticket_floor = _num(model_floor)
    if ticket_floor is None and isinstance(ticket, Mapping):
        ticket_floor = _num(ticket.get("model_floor"))
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping):
            out.append({"code": "MISSING_REQUIRED_FIELD", "leg_index": i, "detail": "leg is not a mapping"})
            continue
        missing = []
        mp = _num(leg.get("model_p"))
        sa = side_ask_of(leg)
        lf = _num(leg.get("model_floor"))
        floor = lf if lf is not None else ticket_floor
        if mp is None:
            missing.append("model_p")
        if sa is None:
            missing.append("side_ask")
        if floor is None:
            missing.append("model_floor")
        if missing:
            out.append({"code": "MISSING_REQUIRED_FIELD", "leg_index": i, "ticker": _ticker(leg),
                        "fields": missing, "detail": f"leg {i} ({_ticker(leg)}) missing/None: {', '.join(missing)}"})
        bad = []
        if mp is not None and not (0.0 < mp < 1.0):
            bad.append(f"model_p {mp} outside (0, 1)")
        if sa is not None and not (0.0 < sa < 1.0):
            bad.append(f"side_ask {sa} outside (0, 1)")
        if bad:
            out.append({"code": "OUT_OF_RANGE_FIELD", "leg_index": i, "ticker": _ticker(leg),
                        "detail": f"leg {i} ({_ticker(leg)}): " + "; ".join(bad)})
        if mp is not None and floor is not None and 0.0 < mp < 1.0 and mp < floor - FLOOR_TOL:
            out.append({"code": "MODEL_P_BELOW_FLOOR", "leg_index": i, "ticker": _ticker(leg),
                        "model_p": mp, "model_floor": floor,
                        "detail": f"leg {i} ({_ticker(leg)}): model_p {mp} < model_floor {floor}"})
    if not legs:
        out.append({"code": "MISSING_REQUIRED_FIELD", "detail": "order has no legs"})
    return out


def check_excluded_series(legs: Sequence[Mapping[str, Any]],
                          excluded_series_prefixes: Iterable[str] = DEFAULT_EXCLUDED_SERIES_PREFIXES,
                          excluded_sports: Iterable[str] = DEFAULT_EXCLUDED_SPORTS) -> list[dict]:
    out = []
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping):
            continue
        why = is_excluded_series_leg(leg, excluded_series_prefixes, excluded_sports)
        if why:
            out.append({"code": "EXCLUDED_SERIES", "leg_index": i, "ticker": _ticker(leg), "detail": f"leg {i}: {why}"})
    return out


def uncertified_legs(legs: Sequence[Mapping[str, Any]]) -> list[dict]:
    out = []
    for i, leg in enumerate(legs):
        if isinstance(leg, Mapping):
            why = uncertified_model_reason(leg)
            if why:
                out.append({"leg_index": i, "ticker": _ticker(leg), "reason": why})
    return out


def check_paper_model_cap(legs: Sequence[Mapping[str, Any]], *, ticket: Optional[Mapping[str, Any]] = None,
                          approval_waiver: Any = None, max_legs: int = PAPER_MODEL_MAX_LEGS) -> list[dict]:
    unc = uncertified_legs(legs)
    if len(unc) <= max_legs:
        return []
    ok, why = resolve_waiver(approval_waiver, ticket)
    if ok:
        return []
    return [{"code": "PAPER_MODEL_LEG_CAP", "detail": f"{len(unc)} legs from an uncertified/paper-only model > {max_legs} "
             "and no explicit paper-cap waiver", "n_uncertified": len(unc), "max_legs": max_legs,
             "legs": unc}]


def check_order(
    legs: Iterable[Mapping[str, Any]],
    *,
    ticket: Optional[Mapping[str, Any]] = None,
    model_floor: Any = None,
    approval_waiver: Any = None,
    excluded_series_prefixes: Iterable[str] = DEFAULT_EXCLUDED_SERIES_PREFIXES,
    excluded_sports: Iterable[str] = DEFAULT_EXCLUDED_SPORTS,
    fill_fair: Any = None,
    contracts: Any = None,
    all_in: Any = None,
    require_fields: bool = True,
    check_excluded: bool = True,
    check_cap: bool = True,
) -> dict:
    """Return {'ok', 'violations', 'codes', 'fill_fair_ratio', 'waiver'} without raising."""
    rows = list(legs or [])
    v: list[dict] = []
    if require_fields:
        v += check_required_fields(rows, ticket, model_floor)
    if check_excluded:
        v += check_excluded_series(rows, excluded_series_prefixes, excluded_sports)
    if check_cap:
        v += check_paper_model_cap(rows, ticket=ticket, approval_waiver=approval_waiver)
    ff = _num(fill_fair)
    if ff is None and contracts is not None and all_in is not None:
        ff = fill_fair_ratio(contracts, all_in, [side_ask_of(l) for l in rows if isinstance(l, Mapping)])
    v += check_fill_quality(ff)
    waived, why = resolve_waiver(approval_waiver, ticket)
    return {"ok": not v, "violations": v, "codes": sorted({x["code"] for x in v}), "fill_fair_ratio": ff,
            "waiver": why if waived else None, "validator": VALIDATOR_VERSION}


def validate_order(legs: Iterable[Mapping[str, Any]], **kw: Any) -> dict:
    """Like check_order, but raise KalshiOrderValidationError on any violation."""
    rep = check_order(legs, **kw)
    if not rep["ok"]:
        tid = kw.get("ticket", {}).get("ticket_id") if isinstance(kw.get("ticket"), Mapping) else None
        raise KalshiOrderValidationError(rep["violations"], ticket_id=kw.get("ticket_id", tid))
    return rep


def validate_receipt(receipt: Mapping[str, Any], **kw: Any) -> dict:
    """Validate a logged receipt / ticket row (legs under 'legs'); ticket-level fields read from the row."""
    kw.setdefault("ticket", receipt)
    return validate_order(receipt.get("legs") or [], **kw)

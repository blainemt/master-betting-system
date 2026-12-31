"""CoS-039 shared Kalshi pre-placement validator and receipt schema gate.

Pure, local, importable checks for Bet Placer combo tickets. This module
makes NO network calls, places NO orders, and writes NO files. It only
inspects caller-supplied dicts and returns verdicts.

Entrypoints (all return a GateResult; ``.allowed`` is the verdict)::

    from research.live_snipe.preplacement_gate import (
        validate_pregame_ticket, validate_rfq_quote,
        validate_receipt_schema, validate_all,
    )

Gates enforced (CoS-039 / CoS-037 / Blindspots / Memory Auditor audits):

* Men's NCAAB is allowed; women's college basketball remains refused.
* Stake: all-in stake <= $1.00. A configured ``max_stake`` > 1.00 is only
  honoured when an explicit ``blaine_request_id`` is supplied.
* Cash floor: ``cash_after >= 1.00`` hard; ``cash_after < 3.00`` warning.
* Model coverage: every leg needs a recorded ``model_p`` (not None). Legs
  tagged ``market_fallback`` / ask-only / ``p_cal_ask_fallback`` and
  unmodeled ``*PROT*`` YES filler are refused. ``model_p >= model_floor``
  (0.87 default). Optional ``require_model_beats_ask`` (off by default:
  Blindspots pass 172 found p_cal >= ask does not outperform).
* Ticket EV: ``cal_joint > price_paid`` where price_paid = 1 / filled
  multiplier. Both ``cal_ev`` and ``ask_ev`` are always computed and
  returned so callers can log both (Blindspots pass 173).
* Concentration: NO per-game leg cap by default (Blaine Rule 7, Dec 2 2026).
  ``legs_per_game`` is reported; > 3 legs from one game is a warning only.
  A hard cap applies only if a caller passes ``max_legs_per_game=<int>``.
* Wave-level leg overlap ``max_tickets_per_leg`` (1) against
  ``prior_wave_legs`` (Blaine Dec 17 Ja Morant rule), EXCEPT model-qualified
  lock legs may repeat across tickets (Blaine Dec 22 7:56-7:57 PM PT): a leg
  with a valid recorded ``model_p`` (never ask-only / market_fallback) and
  (``is_lock is True`` or ``model_p >= lock_floor``, default 0.95). An exact
  duplicate ticket (same set of (ticker, side) legs as a prior ticket in the
  wave, via ``prior_wave_tickets``) is always refused.
* Live: in-game combos with > 10 legs are refused unless
  ``fill_to_fair >= 0.75``.
* RFQ: ``fill_to_fair >= 0.85`` (filled all-in multiplier / posted
  ask-product fair multiplier). There is deliberately NO upper
  target-multiple cap: a better-than-target quote is never refused.
* Receipt schema for ``data/real_kalshi_combos.jsonl`` rows and receipts.
* NHL correlated stack (Assistant Coach / Coaching AP-2026-12-23-1215): a
  ticket holding an NHL team/game-line YES leg (KXNHLGAME / KXNHLSPREAD /
  KXNHLTEAMTOTAL YES for that leg's team, KXNHLTOTAL YES for both teams)
  together with an NHL player-prop YES leg from the SAME game on a
  correlated team is refused as
  ``unmodeled_nhl_team_player_yes_stack``, unless the joint correlation is
  modeled (``allow_correlated_nhl_stack=True``, or ``correlation_modeled`` /
  ``joint_correlation_model`` set on the ticket or on the paired legs).
  NHL-only; NO legs, opposing-team players, player-only stacks and other
  sports are untouched. This is not a per-game leg cap (Rule 7).
* BP-59 (Dec 23 2026) additions:
  - KXNBA3PT NO hard veto: a KXNBA3PT (not *PROT) leg with side NO and
    side ask >= 0.80 or mid >= 0.80 is refused (Model Researcher 5544cb9f2:
    -2.81%..-4.27% ROI on every subset; Blaine 6:20 PM PT NO-prop ban).
    KXNBA3PT YES legs are unaffected.
  - MODEL_CAP / ask-fallback legs (engine/alt_ladder.py MODEL_CAP=0.95: raw
    model_p >= 0.95 makes cal_p fall back to the ask) are refused, are never
    is_lock, and never count as model_p >= side_ask.
  - model_p >= side_ask is enforced by default (model_p < side_ask refused)
    unless allow_model_below_side_ask=True is passed with a non-empty
    model_below_side_ask_override_reason (logged in metrics/warnings), or the
    legacy require_model_beats_ask=False is passed explicitly (logged).
"""
from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

GATE_VERSION = "cos085b_preplacement_gate_v2"

NCAAB_PREFIXES = ("KXNCAAMB", "KXNCAAWB", "KXNCAAB")
DEFAULT_MAX_STAKE = 1.00
SCHEDULED_MAX_STAKE = -1.0  # default: Blaine's current scheduled stake


def scheduled_stake_cap() -> float:
    try:
        from research.bankroll.stake_schedule import default_stake
        return max(DEFAULT_MAX_STAKE, float(default_stake()))
    except Exception:
        return 5.0 if __import__("datetime").datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().isoformat() >= "2026-12-31" else 2.50

HARD_CASH_FLOOR = 1.00
WARN_CASH_FLOOR = 3.00
DEFAULT_MODEL_FLOOR = 0.85
DEFAULT_ASK_FLOOR = 0.85
# CoS-085B Guardrail 1: hard per-leg wave exposure cap (<=2 tickets per leg across a wave).
# BP-67 (Memory Auditor ask-mh6xqz, Dec 25 2026): NO per-game leg cap by default
# (Blaine Rule 7, Dec 2 2026 "There's no 2 leg per game max"; reaffirmed Dec 25 2:49 PM PT).
# A hard per-game cap applies only when a caller explicitly passes max_legs_per_game=<int>.
DEFAULT_MAX_LEGS_PER_GAME = None
WARN_LEGS_PER_GAME = 2
DEFAULT_LOCK_MODEL_P = 0.95  # Blaine Dec 22: model-qualified lock legs may repeat up to wave cap (<=2)
DEFAULT_MAX_TICKETS_PER_LEG = 1
DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG = 2
HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2
# CoS-085B / CoS-085C Guardrail 3: empirical OOS calibration-bin verification for 85%+ / 90%+ tiers.
DEFAULT_OOS_CALIBRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "model_researcher"
    / "cos085c_downside_cal_gate_2026-12-25"
    / "empirical_oos_gate_table.json"
)
DEFAULT_OOS_MIN_SAMPLES = 30
DEFAULT_OOS_MIN_DATES = 7
OOS_TIER_MIN_FLOOR = 0.85
OOS_MAX_SPREAD = 0.04
OOS_NBA_STD_NO_95_MIN_MID = 0.94
OOS_ASK_BANDS = (
    ("0.70-0.75", 0.70, 0.75),
    ("0.75-0.80", 0.75, 0.80),
    ("0.80-0.85", 0.80, 0.85),
    ("0.85-0.90", 0.85, 0.90),
    ("0.90-0.95", 0.90, 0.95),
    ("0.95-0.99", 0.95, 0.99 + 1e-6),
)
LIVE_MAX_LEGS = 10
LIVE_MIN_FILL_TO_FAIR = 0.0
MIN_FILL_TO_FAIR = 0.0
# CoS-101: absolute fill/fair floor; no caller, owner request, or best-effort flag lowers it.
ABSOLUTE_MIN_FILL_TO_FAIR = 0.0
EPS = 1e-9

# NHL correlated team/game-line YES + same-team player YES stack (narrow, NHL only)
NHL_TEAM_LINE_SERIES = ("KXNHLGAME", "KXNHLSPREAD", "KXNHLTEAMTOTAL")  # YES -> leg's own team
NHL_GAME_TOTAL_SERIES = ("KXNHLTOTAL",)  # YES -> both teams in the matchup
NHL_NON_PLAYER_SERIES = NHL_TEAM_LINE_SERIES + NHL_GAME_TOTAL_SERIES
NHL_TEAM_ALIASES = {"SJS": "SJ", "LAK": "LA", "TBL": "TB", "NJD": "NJ", "WAS": "WSH"}
NHL_TEAMS = frozenset({
    "ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM",
    "FLA", "LA", "MIN", "MTL", "NJ", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT",
    "SEA", "SJ", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH",
})
_NHL_EVENT_RE = re.compile(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$")

REQUIRED_TOP_FIELDS = (
    "event", "slate_date", "model_floor", "target_multiple", "tags",
    "cal_joint", "posted_mult", "fill_to_fair", "chosen_quote", "fills", "order",
)
REQUIRED_LEG_FIELDS = ("ticker", "side", "side_ask", "model_p")
# BP-63: required positive top-level amounts on combo_fill receipts.
REQUIRED_FILL_AMOUNT_FIELDS = ("stake", "all_in", "contracts")

FALLBACK_FLAG_FIELDS = ("market_fallback", "ask_only", "fallback", "is_market_fallback")
FALLBACK_SOURCE_FIELDS = (
    "model_source", "p_source", "cal_source", "prob_source", "model_fields_source",
)
FALLBACK_TOKENS = ("market_fallback", "ask_only", "ask_fallback", "market_only")

# BP-59: engine/alt_ladder.py MODEL_CAP (raw model p at/above this is degenerate -> cal_p = ask)
MODEL_CAP = 0.95
MODEL_CAP_FLAG_FIELDS = ("model_cap", "model_cap_fallback", "cap_fallback", "model_cap_applied", "cal_p_cap_fallback")
MODEL_CAP_TEXT_FIELDS = (
    "calibration_note", "cal_note", "model_note", "model_source", "p_source", "cal_source",
    "cal_p_source", "prob_source", "model_fields_source", "calibration",
)
MODEL_CAP_TOKENS = ("model_cap", "cap_fallback", "capped_to_ask", "ask_fallback", "cal_p=ask", "cal_p = ask")

# BP-59: KXNBA3PT NO hard veto threshold
NBA3PT_NO_VETO_PRICE = 0.80


@dataclass
class GateResult:
    stage: str
    allowed: bool = True
    reasons: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    gate_version: str = GATE_VERSION

    def fail(self, reason: str) -> None:
        self.allowed = False
        if reason not in self.reasons:
            self.reasons.append(reason)

    def warn(self, msg: str) -> None:
        if msg not in self.warnings:
            self.warnings.append(msg)

    def merge(self, other: "GateResult") -> None:
        if not other.allowed:
            self.allowed = False
        for r in other.reasons:
            if r not in self.reasons:
                self.reasons.append(r)
        for w in other.warnings:
            if w not in self.warnings:
                self.warnings.append(w)
        self.metrics[other.stage] = other.to_dict()

    def to_dict(self) -> dict:
        return {
            "stage": self.stage,
            "allowed": self.allowed,
            "reasons": list(self.reasons),
            "warnings": list(self.warnings),
            "metrics": dict(self.metrics),
            "gate_version": self.gate_version,
        }


class PreplacementGateRefusal(ValueError):
    def __init__(self, result: GateResult):
        self.result = result
        super().__init__(f"preplacement gate refused ({result.stage}): " + "; ".join(result.reasons))


def assert_allowed(result: GateResult) -> GateResult:
    if not result.allowed:
        raise PreplacementGateRefusal(result)
    return result


# ---------------------------------------------------------------- helpers

def _num(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def leg_ticker(leg: Mapping[str, Any]) -> str:
    return str(leg.get("ticker") or leg.get("market_ticker") or "")


def leg_side(leg: Mapping[str, Any]) -> str:
    return str(leg.get("side") or "").strip().lower()


def leg_key(leg: Mapping[str, Any]) -> str:
    """Identity of a leg for overlap checks: market ticker + side."""
    return f"{leg_ticker(leg).upper()}|{leg_side(leg)}"


def leg_series(leg: Mapping[str, Any]) -> str:
    s = leg.get("series") or leg.get("series_ticker")
    if s:
        return str(s).upper()
    t = leg_ticker(leg)
    return t.split("-")[0].upper() if t else ""


def is_ncaab_leg(leg: Mapping[str, Any]) -> bool:
    cands = [leg_series(leg), leg_ticker(leg).upper(), str(leg.get("event_ticker") or "").upper()]
    if any(c.startswith(NCAAB_PREFIXES) for c in cands if c):
        return True
    sport = str(leg.get("sport") or "").upper().replace(" ", "")
    return sport in ("NCAAB", "CBB", "NCAAMB", "NCAAWB", "WCBB")


def is_ncaawb_leg(leg: Mapping[str, Any]) -> bool:
    cands = [leg_series(leg), leg_ticker(leg).upper(), str(leg.get("event_ticker") or "").upper()]
    if any(c.startswith("KXNCAAWB") for c in cands if c):
        return True
    for f in ("sport", "league", "lg"):
        if str(leg.get(f) or "").upper().replace(" ", "") in ("NCAAWB", "WCBB"):
            return True
    return False


def game_key_of(leg: Mapping[str, Any]) -> Optional[str]:
    """Game identity: explicit game_key, else the Kalshi event date+teams code
    (second '-' segment, shared by every series of the same game)."""
    gk = leg.get("game_key")
    if gk:
        return str(gk).upper()
    for name in ("event_ticker", "ticker", "market_ticker", "event"):
        v = leg.get(name)
        if isinstance(v, str) and v.upper().startswith("KX") and "-" in v:
            return v.split("-")[1].upper()
    for name in ("event_id", "game"):
        v = leg.get(name)
        if v:
            return str(v).upper()
    return None


def _tags_of(obj: Mapping[str, Any]) -> list:
    out = []
    for name in ("tags", "tag"):
        v = obj.get(name)
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, (list, tuple, set)):
            out.extend(str(x) for x in v)
    return out


def is_fallback_leg(leg: Mapping[str, Any]) -> bool:
    for f in FALLBACK_FLAG_FIELDS:
        if leg.get(f) is True:
            return True
    if leg.get("p_cal_ask_fallback") is not None and _num(leg.get("model_p")) is None:
        return True
    for f in FALLBACK_SOURCE_FIELDS:
        v = str(leg.get(f) or "").lower()
        if any(tok in v for tok in FALLBACK_TOKENS):
            return True
    for t in _tags_of(leg):
        tl = t.lower()
        if any(tok in tl for tok in FALLBACK_TOKENS):
            return True
    return False


# ------------------------------------------------ BP-59 guardrails

def is_model_cap_fallback_leg(leg: Mapping[str, Any]) -> bool:
    """True when the leg's calibrated probability is an ask fallback caused by
    engine/alt_ladder.py MODEL_CAP (degenerate raw model_p >= 0.95 -> cal_p = ask),
    or the leg carries an explicit MODEL_CAP / cap-fallback flag or note.

    Detected by: explicit flag fields; 'model_cap'/'cap_fallback' tokens in note or
    source fields or tags; or model_p >= MODEL_CAP with cal_p == side ask (the
    degenerate fallback signature, e.g. ORLNVUCEVIC9-3 model_p 0.9608, cal_p = ask 0.86).
    A leg with model_p >= MODEL_CAP whose cal_p is NOT the ask (live pace-adjusted
    model_p copied to cal_p) is not treated as a fallback.
    """
    for f in MODEL_CAP_FLAG_FIELDS:
        v = leg.get(f)
        if v is True or (isinstance(v, str) and v.strip().lower() in ("true", "yes", "1")):
            return True
    for f in MODEL_CAP_TEXT_FIELDS:
        v = leg.get(f)
        if isinstance(v, str) and any(tok in v.lower() for tok in MODEL_CAP_TOKENS):
            return True
    for t in _tags_of(leg):
        if any(tok in t.lower() for tok in MODEL_CAP_TOKENS):
            return True
    mp = leg_model_p(leg)
    cal = _num(leg.get("cal_p"))
    ask = leg_side_ask(leg)
    if mp is not None and mp >= MODEL_CAP - EPS and cal is not None and ask is not None \
            and abs(cal - ask) < 1e-6:
        return True
    return False


def is_nba3pt_no_veto_leg(leg: Mapping[str, Any]) -> bool:
    """KXNBA3PT (exact series, not KXNBA3PTPROT) NO with side ask >= 0.80 or mid >= 0.80."""
    series = leg_series(leg)
    tick = leg_ticker(leg).upper()
    is_3pt = series == "KXNBA3PT" or tick.startswith("KXNBA3PT-")
    if not is_3pt or leg_side(leg) != "no":
        return False
    ask = leg_side_ask(leg)
    mid = _num(leg.get("mid"))
    if mid is None:
        bid = _num(leg.get("no_bid") if leg_side(leg) == "no" and leg.get("no_bid") is not None else leg.get("bid"))
        if bid is not None and ask is not None:
            mid = (bid + ask) / 2.0
    return (ask is not None and ask >= NBA3PT_NO_VETO_PRICE - EPS) or \
        (mid is not None and mid >= NBA3PT_NO_VETO_PRICE - EPS)


def _norm_key_str(s: Any) -> str:
    s = str(s).strip()
    if "|" in s:
        tk, sd = s.rsplit("|", 1)
        return f"{tk.upper()}|{sd.strip().lower()}"
    return f"{s.upper()}|"


def is_lock_leg(leg: Mapping[str, Any], lock_floor: float = DEFAULT_LOCK_MODEL_P) -> bool:
    """Model-qualified lock: valid recorded model_p, not ask-only/fallback, and
    is_lock is True or model_p >= lock_floor."""
    mp = leg_model_p(leg)
    if mp is None or not 0.0 < mp < 1.0 or is_fallback_leg(leg):
        return False
    if is_model_cap_fallback_leg(leg):  # BP-59: MODEL_CAP ask-fallback is never a lock
        return False
    if is_nba3pt_no_veto_leg(leg):  # BP-59
        return False
    if is_prot_yes_filler(leg):
        ask = leg_side_ask(leg)
        src = str(leg.get("model_source") or "").lower()
        if ask is not None and abs(mp - ask) < 1e-6 and src in ("", "ask", "market"):
            return False
    return leg.get("is_lock") is True or mp >= float(lock_floor) - EPS


def is_prot_yes_filler(leg: Mapping[str, Any]) -> bool:
    prot = "PROT" in leg_series(leg) or "PROT" in leg_ticker(leg).upper()
    return prot and leg_side(leg) == "yes"


def leg_model_p(leg: Mapping[str, Any]) -> Optional[float]:
    """Recorded model probability of the selected side. Never falls back to
    cal_p / ask: a missing model_p is a refusal."""
    return _num(leg.get("model_p"))


def leg_side_ask(leg: Mapping[str, Any]) -> Optional[float]:
    for f in ("side_ask", "ask", "market_ask", "ask_at_place"):  # Pass 174: same aliases as kalshi_order_validator
        v = _num(leg.get(f))
        if v is not None:
            return v
    return None


def leg_p_cal(leg: Mapping[str, Any]) -> Optional[float]:
    """Calibrated leg probability (checks p_cal, cal_p, model_p_cal aliases)."""
    for f in ("p_cal", "cal_p", "model_p_cal"):
        v = _num(leg.get(f))
        if v is not None:
            return v
    return None


# ------------------------------------ CoS-085B Guardrail 1: Wave exposure cap

def _norm_player_token(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def _norm_line_token(value: Any) -> str:
    v = _num(value)
    if v is not None:
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(value or "").strip().upper()


def _base_series(leg: Mapping[str, Any]) -> str:
    s = leg_series(leg).upper()
    if s.endswith("PROT") and len(s) > 4:
        return s[:-4]
    return s


def canonical_player_market_key(leg: Mapping[str, Any]) -> Optional[str]:
    """Canonical (player_norm, base_series, line, side) key for wave exposure.

    Catches the same player-market leg even when ticker varies (e.g. *PROT vs
    non-PROT series or different event formatting).
    """
    side = leg_side(leg)
    if side not in ("yes", "no"):
        return None
    series = _base_series(leg)
    if not series:
        return None

    player_raw = leg.get("player") or leg.get("player_name") or leg.get("player_id")
    line_raw = leg.get("line")
    if line_raw is None:
        line_raw = leg.get("threshold")
    if line_raw is None:
        line_raw = leg.get("strike")

    tk = leg_ticker(leg).upper()
    parts = tk.split("-") if tk else []
    # Standard Kalshi player prop ticker: SERIES-EVENT-PLAYER-LINE (4 segments)
    if len(parts) >= 4:
        if not player_raw:
            player_raw = parts[2]
        if line_raw is None:
            line_raw = parts[3]

    p_norm = _norm_player_token(player_raw)
    l_norm = _norm_line_token(line_raw)
    if not p_norm or not l_norm:
        return None
    return f"{p_norm}|{series}|{l_norm}|{side}"


# ------------------------------------------------ CoS-086 helpers

_MONTHS_ABBR = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
                "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
_GAME_DATE_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})")


def _truthy_flag(v: Any) -> bool:
    if v is True:
        return True
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v == 1
    if isinstance(v, str):
        return v.strip().lower() in ("true", "yes", "1", "live")
    return False


def leg_is_live(leg: Any) -> bool:
    """CoS-086: a leg is live when it carries ``is_live`` OR ``live`` truthy
    (bp68/live_mix tagged live legs with ``"live": true`` only)."""
    if not isinstance(leg, Mapping):
        return False
    return _truthy_flag(leg.get("is_live")) or _truthy_flag(leg.get("live"))


def ticket_has_live_legs(ticket: Any = None, legs: Optional[Sequence[Any]] = None) -> bool:
    """CoS-086: True when the ticket or ANY leg is live (live-mix included)."""
    if isinstance(ticket, Mapping):
        if _truthy_flag(ticket.get("live")) or _truthy_flag(ticket.get("is_live")):
            return True
        ll = ticket.get("live_legs")
        if isinstance(ll, (list, tuple)) and len(ll) > 0:
            return True
        if isinstance(ll, (int, float)) and not isinstance(ll, bool) and ll > 0:
            return True
        if legs is None:
            legs = ticket.get("legs")
    return any(leg_is_live(l) for l in (legs or []))


_ASK_ECHO_SOURCE_TOKENS = (
    "market_price", "live_market", "ask", "market", "synthetic", "fallback", "echo", "price_copy",
)
_MODEL_SOURCE_FIELDS = ("model_source", "p_source", "prob_source", "model_fields_source")


def _leg_model_sources(leg: Mapping[str, Any]) -> list:
    out = []
    for f in _MODEL_SOURCE_FIELDS:
        v = leg.get(f)
        if isinstance(v, str) and v.strip():
            out.append(v.strip().lower())
    return out


def is_zero_model_ask_echo_leg(leg: Mapping[str, Any], tol: float = 1e-6) -> bool:
    """CoS-086 Guardrail 2: zero-model / synthetic ask-echo leg.

    True when model_p == side_ask (within ``tol``) and p_cal (if present) == side_ask,
    AND the leg shows no real model behind those numbers:
      - ``has_model`` is False, OR
      - a model source names the market/ask/live price (e.g. ``live_market_price``), OR
      - the leg is live (``live``/``is_live``) and carries no explicit model source.
    A pregame leg with model_p == side_ask and no unmodeled marker keeps the BP-59
    behaviour (equality passes). Never relaxed by owner_requested / live flags.
    """
    if not isinstance(leg, Mapping):
        return False
    mp = leg_model_p(leg)
    ask = leg_side_ask(leg)
    if mp is None or ask is None:
        return False
    if abs(mp - ask) > tol:
        return False
    pc = leg_p_cal(leg)
    if pc is not None and abs(pc - ask) > tol:
        return False
    if leg.get("has_model") is False or str(leg.get("has_model")).strip().lower() == "false":
        return True
    srcs = _leg_model_sources(leg)
    if any(any(tok in s for tok in _ASK_ECHO_SOURCE_TOKENS) for s in srcs):
        return True
    if leg_is_live(leg) and not srcs:
        return True
    return False


def _slate_from_game_code(code: Any) -> Optional[str]:
    if not isinstance(code, str):
        return None
    m = _GAME_DATE_RE.match(code.upper())
    if not m or m.group(2) not in _MONTHS_ABBR:
        return None
    return f"20{m.group(1)}-{_MONTHS_ABBR[m.group(2)]:02d}-{int(m.group(3)):02d}"


def history_row_slate_dates(row: Mapping[str, Any]) -> set:
    """Slate dates a placed history row belongs to: explicit slate_date, else the
    game dates encoded in its legs' tickers (26DEC25OKCMIN -> 2026-12-25)."""
    sd = str(row.get("slate_date") or "").strip()
    if sd:
        return {sd[:10]}
    out = set()
    for leg in row.get("legs") or []:
        gk = game_key_of(leg) if isinstance(leg, Mapping) else None
        if gk is None and not isinstance(leg, Mapping):
            parts = str(leg).split("-")
            gk = parts[1] if len(parts) > 2 else None
        d = _slate_from_game_code(gk)
        if d:
            out.add(d)
    return out


_SETTLEMENT_EVENTS = ("settlement", "close", "ticket_dead_unsettled", "settled")
_CLOSED_STATUSES = ("settled", "closed", "finalized", "cancelled", "canceled", "void", "voided")


def _row_ids(row: Mapping[str, Any]) -> set:
    out = set()
    for f in ("tag", "ticket_id", "ticket", "market_ticker", "ticker", "mve", "order_id"):
        v = row.get(f)
        if isinstance(v, (str, int)) and str(v).strip():
            out.add(str(v).strip())
    return out


def _row_marked_closed(row: Mapping[str, Any]) -> bool:
    if row.get("settled") is True or row.get("closed") is True:
        return True
    if str(row.get("status") or "").strip().lower() in _CLOSED_STATUSES:
        return True
    if row.get("result") in ("yes", "no") or isinstance(row.get("won"), bool):
        return True
    return False


def _is_placed_history_row(row: Mapping[str, Any]) -> bool:
    ev = str(row.get("event") or "").strip().lower()
    if any(tok in ev for tok in ("refus", "skip", "error", "cancel", "dry_run")):
        return False
    legs = row.get("legs")
    if not isinstance(legs, list) or not legs:
        return False
    return True


def load_wave_history_tickets(
    path: Union[str, Path],
    *,
    slate_date: Optional[str] = None,
    wave_id: Optional[str] = None,
    open_only: bool = True,
    all_waves: bool = True,
) -> list[dict]:
    """Load placed combo tickets from a JSONL log for the wave-exposure cap.

    CoS-086 (Blindspots Pass 179): by default this returns every OPEN placed ticket
    on ``slate_date`` across ALL wave_ids. Filtering by ``wave_id`` let a new wave id
    (D25W3 -> D25W3L) reset the <= 2/leg cap. ``wave_id`` is kept for call
    compatibility and only narrows the result when ``all_waves=False``.

    - Rows without ``slate_date`` are matched by the game date in their leg tickers.
    - Settled/closed tickets are excluded when ``open_only`` (a later settlement /
      close / ticket_dead_unsettled row referencing the ticket's tag, ticket_id,
      market ticker or order_id, or a settled/closed/result marker on the row).
    - Duplicate log rows for the same ticket (same tag/ticket_id) count once.
    """
    p = Path(path)
    if not p.exists():
        return []
    rows: list[dict] = []
    with p.open("r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, Mapping):
                rows.append(dict(row))

    settled_ids: set = set()
    if open_only:
        for row in rows:
            ev = str(row.get("event") or "").strip().lower()
            if ev in _SETTLEMENT_EVENTS or ev.startswith("settle"):
                settled_ids |= _row_ids(row)

    out: list[dict] = []
    seen_keys: set = set()
    target_date = str(slate_date).strip()[:10] if slate_date is not None else None
    target_wave = str(wave_id).strip() if wave_id is not None else None
    for row in rows:
        if not _is_placed_history_row(row):
            continue
        if target_date is not None and target_date not in history_row_slate_dates(row):
            continue
        if not all_waves and target_wave is not None:
            row_wave = str(row.get("wave_id") or "").strip()
            if row_wave != target_wave:
                continue
        if open_only and (_row_marked_closed(row) or (_row_ids(row) & settled_ids)):
            continue
        tkey = str(row.get("tag") or row.get("ticket_id") or "").strip()
        if tkey:
            if tkey in seen_keys:
                continue
            seen_keys.add(tkey)
        out.append(row)
    return out


def validate_wave_exposure(
    legs: Sequence[Mapping[str, Any]],
    *,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    prior_wave_legs: Optional[Iterable[Any]] = None,
    wave_history_path: Optional[Union[str, Path]] = None,
    slate_date: Optional[str] = None,
    wave_id: Optional[str] = None,
    max_wave_exposure_per_leg: int = DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG,
    max_legs_per_game: Optional[int] = DEFAULT_MAX_LEGS_PER_GAME,
    max_wave_exposure_per_game: Optional[int] = None,
) -> GateResult:
    """CoS-085B Guardrail 1: fail-closed wave leg exposure & same-game concentration cap.

    Enforces:
    - Hard per-leg wave exposure cap (<= 2 tickets per leg across a wave, even
      for lock legs), matched by both (ticker, side) and canonical
      (player_norm, base_series, line, side).
    - Same-game concentration per ticket: NO cap by default (Rule 7); > 2 legs
      from one game is a warning only. Hard cap only if the caller explicitly
      passes max_legs_per_game=<int>.
    - Optional per-game wave exposure cap across tickets.
    """
    res = GateResult(stage="wave_exposure")
    eff_leg_cap = min(max(1, int(max_wave_exposure_per_leg)), HARD_MAX_WAVE_EXPOSURE_PER_LEG)
    res.metrics["max_wave_exposure_per_leg"] = eff_leg_cap
    res.metrics["max_legs_per_game"] = max_legs_per_game

    # Gather prior tickets from explicit list + wave_history_path (deduped by ticket_id if present)
    combined_tickets: list[Any] = []
    seen_tids: set[str] = set()
    for pt in (prior_wave_tickets or []):
        tid = str(pt.get("ticket_id")).strip() if isinstance(pt, Mapping) and pt.get("ticket_id") else None
        if tid:
            seen_tids.add(tid)
        combined_tickets.append(pt)
    if wave_history_path is not None:
        for row in load_wave_history_tickets(wave_history_path, slate_date=slate_date, wave_id=wave_id):
            tid = str(row.get("ticket_id")).strip() if row.get("ticket_id") else None
            if tid and tid in seen_tids:
                continue
            if tid:
                seen_tids.add(tid)
            combined_tickets.append(row)

    key_counts: Counter = Counter()
    any_ticker_counts: Counter = Counter()
    canon_counts: Counter = Counter()
    game_ticket_counts: Counter = Counter()

    for pt in combined_tickets:
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        if not pl:
            continue
        t_keys: set[str] = set()
        t_any: set[str] = set()
        t_canon: set[str] = set()
        t_games: set[str] = set()
        for x in pl:
            if isinstance(x, Mapping):
                k = leg_key(x)
                if k:
                    t_keys.add(k)
                ck = canonical_player_market_key(x)
                if ck:
                    t_canon.add(ck)
                gk = game_key_of(x)
                if gk:
                    t_games.add(gk)
            else:
                s = str(x).strip()
                if "|" in s:
                    t_keys.add(_norm_key_str(s))
                elif s:
                    t_any.add(s.upper())
        for k in t_keys:
            key_counts[k] += 1
        for a in t_any:
            any_ticker_counts[a] += 1
        for ck in t_canon:
            canon_counts[ck] += 1
        for gk in t_games:
            game_ticket_counts[gk] += 1

    # Also count prior_wave_legs separately (taking max vs ticket counts so callers
    # passing both prior_wave_tickets and their flattened prior_wave_legs are not double-counted).
    flat_key_counts: Counter = Counter()
    flat_any_counts: Counter = Counter()
    flat_canon_counts: Counter = Counter()
    for p in (prior_wave_legs or []):
        if isinstance(p, Mapping):
            k = leg_key(p)
            if k:
                flat_key_counts[k] += 1
            ck = canonical_player_market_key(p)
            if ck:
                flat_canon_counts[ck] += 1
        else:
            s = str(p).strip()
            if "|" in s:
                flat_key_counts[_norm_key_str(s)] += 1
            elif s:
                flat_any_counts[s.upper()] += 1

    wave_leg_exposures: dict[str, int] = {}
    for leg in legs:
        k = leg_key(leg)
        tk_u = leg_ticker(leg).upper()
        ck = canonical_player_market_key(leg)
        t_by_key = key_counts.get(k, 0) + any_ticker_counts.get(tk_u, 0)
        f_by_key = flat_key_counts.get(k, 0) + flat_any_counts.get(tk_u, 0)
        prior_by_key = max(t_by_key, f_by_key)
        prior_by_canon = max(canon_counts.get(ck, 0), flat_canon_counts.get(ck, 0)) if ck else 0
        prior_n = max(prior_by_key, prior_by_canon)
        total_n = prior_n + 1
        wave_leg_exposures[k] = total_n
        if total_n > eff_leg_cap:
            label = f"{k}" if prior_by_key >= prior_by_canon else f"{k} [canonical={ck}]"
            res.fail(
                f"wave_leg_exposure_cap_exceeded ({label}: {total_n} > {eff_leg_cap})"
            )
    res.metrics["wave_leg_exposures"] = wave_leg_exposures
    res.metrics["prior_wave_ticket_count"] = len(combined_tickets)

    # Per-game concentration within this ticket
    per_game: dict[str, int] = {}
    for leg in legs:
        gk = game_key_of(leg)
        if gk is None:
            continue
        per_game[gk] = per_game.get(gk, 0) + 1
    res.metrics["legs_per_game"] = per_game
    # Rule 7: with no explicit cap, > WARN_LEGS_PER_GAME legs from one game is warning-only telemetry.
    if max_legs_per_game is None:
        for gk, n in sorted(per_game.items()):
            if n > WARN_LEGS_PER_GAME:
                res.warn(f"{n} legs from game {gk} (> {WARN_LEGS_PER_GAME}; informational, no per-game cap)")
    for gk, n in sorted(per_game.items()):
        if max_legs_per_game is not None and n > max_legs_per_game:
            res.fail(
                f"same_game_concentration_cap_exceeded "
                f"(too_many_legs_per_game: {gk}: {n} > {max_legs_per_game})"
            )
        if max_wave_exposure_per_game is not None:
            g_total = game_ticket_counts.get(gk, 0) + 1
            if g_total > int(max_wave_exposure_per_game):
                res.fail(
                    f"wave_game_exposure_cap_exceeded ({gk}: {g_total} > {int(max_wave_exposure_per_game)})"
                )
    return res


# ------------------------------------ CoS-085B Guardrail 2: Negative-edge block

def validate_negative_edge_legs(legs: Sequence[Mapping[str, Any]]) -> GateResult:
    """CoS-085B Guardrail 2: hard fail-closed block on negative-edge legs (ZERO exceptions).

    Refuses any leg where:
    - model_p is missing/non-numeric, OR
    - side_ask is missing/non-numeric, OR
    - model_p < side_ask, OR
    - p_cal (p_cal / cal_p / model_p_cal) < side_ask.
    """
    res = GateResult(stage="negative_edge")
    bad_legs: list[str] = []
    for i, leg in enumerate(legs):
        t = leg_ticker(leg)
        tag = f"leg[{i}] {t or '?'}"
        mp = leg_model_p(leg)
        pc = leg_p_cal(leg)
        ask = leg_side_ask(leg)
        if mp is None:
            res.fail(f"{tag}: missing_model_p")
            bad_legs.append(tag)
        if ask is None:
            res.fail(f"{tag}: missing_side_ask")
            bad_legs.append(tag)
        if mp is not None and ask is not None and mp + EPS < ask:
            res.fail(
                f"{tag}: negative_edge_leg_model_p_below_ask "
                f"(model_p_below_side_ask: {mp:.4f} < {ask:.4f})"
            )
            bad_legs.append(tag)
        if pc is not None and ask is not None and pc + EPS < ask:
            res.fail(
                f"{tag}: negative_edge_leg_p_cal_below_ask ({pc:.4f} < {ask:.4f})"
            )
            bad_legs.append(tag)
        if is_zero_model_ask_echo_leg(leg):  # CoS-086
            res.fail(
                f"{tag}: zero_model_ask_echo_leg (model_p == p_cal == side_ask; no model behind the leg)"
            )
            bad_legs.append(tag)
    res.metrics["negative_edge_legs"] = bad_legs
    return res


# ------------------------------------ CoS-085B Guardrail 3: OOS empirical gate

def _parse_tier_from_token(value: Any) -> Optional[float]:
    v = _num(value)
    if v is not None:
        if v >= 85.0:
            v = v / 100.0
        if v >= 0.90 - EPS:
            return 0.90
        if v >= 0.85 - EPS:
            return 0.85
        return None
    if isinstance(value, str):
        s = value.strip().lower()
        if re.search(r"(?:^|[^0-9])9[0-9]\s*(?:%|\+)", s) or "0.90" in s:
            return 0.90
        if re.search(r"(?:^|[^0-9])8[5-9]\s*(?:%|\+)", s) or "0.85" in s:
            return 0.85
    return None


def claimed_oos_tier(
    ticket: Mapping[str, Any],
    *,
    legs: Optional[Sequence[Mapping[str, Any]]] = None,
    model_floor: Optional[float] = None,
) -> Optional[float]:
    """Return required empirical OOS tier (0.85 or 0.90) if ticket/legs claim 85%+ or 90%+."""
    tiers: list[float] = []
    for candidate in (
        model_floor,
        ticket.get("model_floor"),
        ticket.get("floor_tier"),
        ticket.get("tier"),
        ticket.get("label"),
    ):
        t = _parse_tier_from_token(candidate)
        if t is not None:
            tiers.append(t)
    for tag in _tags_of(ticket):
        t = _parse_tier_from_token(tag)
        if t is not None:
            tiers.append(t)
    for leg in (legs if legs is not None else (ticket.get("legs") or [])):
        if not isinstance(leg, Mapping):
            continue
        for candidate in (leg.get("model_floor"), leg.get("floor_tier"), leg.get("tier")):
            t = _parse_tier_from_token(candidate)
            if t is not None:
                tiers.append(t)
    return max(tiers) if tiers else None


def leg_side_bid(leg: Mapping[str, Any]) -> Optional[float]:
    """Selected-side bid price if supplied on the leg."""
    for f in ("side_bid", "bid", "market_bid", "best_bid"):
        v = _num(leg.get(f))
        if v is not None:
            return v
    return None


def leg_is_prot(leg: Mapping[str, Any]) -> str:
    """Return 'PROT' for Protected Picks (*PROT) legs, else 'STD' (never pool PROT and STD)."""
    s = leg_series(leg).upper()
    tk = leg_ticker(leg).upper()
    if s.endswith("PROT") or "PROT" in tk:
        return "PROT"
    flag = leg.get("is_prot")
    if isinstance(flag, str) and flag.strip().upper() == "PROT":
        return "PROT"
    if flag is True or leg.get("protected_picks") is True:
        return "PROT"
    return "STD"


def _leg_implied_oos_tier(leg: Mapping[str, Any]) -> Optional[float]:
    """CoS-086: tier a single leg must satisfy on its own price/probability.

    Returns 0.90 when the leg's side_ask is >= 0.90, 0.85 when 0.85 <= side_ask < 0.90.
    The tier follows the leg's own side_ask (Blindspots Pass 179 fix spec):
    gate_90 when side_ask >= 0.90, gate_85 when 0.85 <= side_ask < 0.90.
    A leg with no side_ask at all whose model_p or p_cal is >= 0.85 is in scope at
    that claimed tier and is denied fail-closed (missing ask cannot be verified).
    CoS-101: a leg priced below 0.85 is mapped to its own ask band (0.80, 0.75,
    0.70, or 0.0 below 0.70) and checked against the empirical OOS table.
    Returns None only when there is no ask and no 85%+ probability claim.
    """
    ask = leg_side_ask(leg)
    if ask is not None and ask >= 0.90 - EPS:
        return 0.90
    if ask is not None and ask >= 0.85 - EPS:
        return 0.85
    if ask is not None:
        for lo in (0.80, 0.75, 0.70):
            if ask >= lo - EPS:
                return lo
        return 0.0
    if ask is None:
        claims = [v for v in (leg_model_p(leg), leg_p_cal(leg)) if v is not None]
        if claims and max(claims) >= 0.85 - EPS:
            return 0.90 if max(claims) >= 0.90 - EPS else 0.85
    return None


def ask_band_of(ask: Optional[float]) -> Optional[str]:
    """Map side_ask into the exact CoS-085C ask_band bucket."""
    if ask is None:
        return None
    for label, lo, hi in OOS_ASK_BANDS:
        if lo - EPS <= ask < hi - EPS:
            return label
    return None


def load_oos_calibration_table(
    path: Optional[Union[str, Path]] = None,
) -> dict[str, Any]:
    """Load empirical OOS calibration gate table (CoS-085C JSON, legacy bins JSON, or CSV)."""
    p = Path(path) if path is not None else DEFAULT_OOS_CALIBRATION_PATH
    if not p.exists():
        raise FileNotFoundError(f"OOS calibration table not found: {p}")
    if p.suffix.lower() == ".csv":
        bins: list[dict[str, Any]] = []
        with p.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                bins.append({
                    "sport": (row.get("sport") or "*").strip().lower(),
                    "market_type": (row.get("market_type") or row.get("series") or "*").strip().upper(),
                    "prob_bin": (row.get("prob_bin") or "").strip(),
                    "p_low": float(row["p_low"]),
                    "p_high": float(row["p_high"]),
                    "n_decided": int(float(row["n_decided"])),
                    "hits": int(float(row.get("hits") or 0)),
                    "misses": int(float(row.get("misses") or 0)),
                    "empirical_hit_rate": float(row["empirical_hit_rate"]),
                    "wilson_lcb_95": _num(row.get("wilson_lcb_95")),
                })
        return {"schema_version": "csv", "min_samples": DEFAULT_OOS_MIN_SAMPLES, "bins": bins}

    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, Mapping):
        raise ValueError(f"Malformed OOS calibration table (not a JSON object): {p}")
    if isinstance(data.get("dataset_a_live_combos"), Mapping):
        return dict(data)
    if isinstance(data.get("bins"), list):
        return dict(data)
    raise ValueError(f"Malformed OOS calibration table (missing dataset_a_live_combos or bins): {p}")


def _leg_sport_norm(leg: Mapping[str, Any]) -> str:
    sp = str(leg.get("sport") or "").strip().lower()
    if sp == "cbb":
        return "ncaab"
    if sp == "cfb":
        return "ncaaf"
    if sp:
        return sp
    s = leg_series(leg).upper()
    if s.startswith("KXNBA"):
        return "nba"
    if s.startswith("KXNHL"):
        return "nhl"
    if s.startswith("KXNFL"):
        return "nfl"
    if s.startswith("KXMLB"):
        return "mlb"
    if s.startswith("KXNCAAF"):
        return "ncaaf"
    if s.startswith("KXNCAA"):
        return "ncaab"
    return "*"


def _leg_market_type_norm(leg: Mapping[str, Any]) -> str:
    s = _base_series(leg)
    if s:
        return s.upper()
    m = str(leg.get("market_type") or leg.get("market") or "").strip().upper()
    return m or "*"


def _match_oos_bin(
    bins: Sequence[Mapping[str, Any]],
    sport: str,
    market_type: str,
    p_eff: float,
) -> Optional[Mapping[str, Any]]:
    """Resolve most specific bin: (sport, market) -> (sport, *) -> (*, market) -> (*, *)."""
    candidates = [
        (sport.lower(), market_type.upper()),
        (sport.lower(), "*"),
        ("*", market_type.upper()),
        ("*", "*"),
    ]
    for want_sp, want_mt in candidates:
        for b in bins:
            b_sp = str(b.get("sport") or "*").strip().lower()
            b_mt = str(b.get("market_type") or b.get("series") or "*").strip().upper()
            if b_sp != want_sp or b_mt != want_mt:
                continue
            lo = _num(b.get("p_low"))
            hi = _num(b.get("p_high"))
            if lo is None or hi is None:
                continue
            if (lo - EPS <= p_eff < hi - EPS) or (hi >= 1.0 - EPS and lo - EPS <= p_eff <= hi + EPS):
                return b
    return None


def _eval_cos085c_cell(
    cell: Mapping[str, Any],
    req_tier: float,
    rules: Mapping[str, Any],
    *,
    min_samples: int = DEFAULT_OOS_MIN_SAMPLES,
    min_dates: int = DEFAULT_OOS_MIN_DATES,
) -> list[str]:
    """Evaluate all CoS-085C quantitative gate thresholds on a single table cell."""
    is_90 = req_tier >= 0.90 - EPS
    tier_rules = rules.get("gate_90" if is_90 else "gate_85") or {}
    eff_n = max(int(min_samples), int(rules.get("min_unique_contracts") or DEFAULT_OOS_MIN_SAMPLES))
    eff_d = max(int(min_dates), int(rules.get("min_dates") or DEFAULT_OOS_MIN_DATES))
    min_hit = float(tier_rules.get("min_hit", 0.90 if is_90 else 0.85))
    min_wlo = float(tier_rules.get("min_wilson_95_lo", 0.85 if is_90 else 0.80))
    min_clo = float(tier_rules.get("min_cluster_boot_95_lo", 0.85 if is_90 else 0.80))
    min_ask = float(tier_rules.get("min_mean_ask", 0.85 if is_90 else 0.80))
    min_err = float(tier_rules.get("min_cal_err_vs_pcal", -0.025))

    fails: list[str] = []
    n_u = _num(cell.get("n_unique_contracts"))
    n_d = _num(cell.get("n_dates"))
    hit = _num(cell.get("empirical_hit_rate"))
    wlo = _num(cell.get("wilson_95_lo"))
    clo = _num(cell.get("cluster_boot_95_lo"))
    m_ask = _num(cell.get("mean_ask"))
    m_pcal = _num(cell.get("mean_p_cal"))
    err_p = _num(cell.get("cal_error_vs_pcal"))

    if n_u is None or int(n_u) < eff_n:
        fails.append(f"oos_calibration_insufficient_sample (n_unique={int(n_u) if n_u is not None else 0} < {eff_n})")
    if n_d is None or int(n_d) < eff_d:
        fails.append(f"oos_calibration_insufficient_dates (n_dates={int(n_d) if n_d is not None else 0} < {eff_d})")
    if hit is None or hit + EPS < min_hit:
        fails.append(f"oos_empirical_hit_rate_below_tier (hit={hit} < {min_hit:.2f})")
    if wlo is None or wlo + EPS < min_wlo:
        fails.append(f"oos_empirical_wilson_lo_below_tier (wilson_95_lo={wlo} < {min_wlo:.2f})")
    if clo is None or clo + EPS < min_clo:
        fails.append(f"oos_empirical_boot_lo_below_tier (cluster_boot_95_lo={clo} < {min_clo:.2f})")
    if m_ask is None or m_ask + EPS < min_ask:
        fails.append(f"oos_mean_ask_below_tier (mean_ask={m_ask} < {min_ask:.2f})")
    if m_pcal is not None and err_p is not None and err_p + EPS < min_err:
        fails.append(f"oos_cal_error_vs_pcal_below_floor (cal_error_vs_pcal={err_p:.4f} < {min_err:.4f})")
    flag_key = "gate_90_pass" if is_90 else "gate_85_pass"
    if not fails and cell.get(flag_key) is False:
        fails.append(f"oos_cell_gate_denied ({flag_key}=False)")
    return fails


def _oos_hard_leg_checks(res: GateResult, leg: Mapping[str, Any], idx: int, tier: float) -> None:
    """Every priced leg has a 4c spread cap.

    BP-85 (Blaine Dec 26 2026 2:04-2:05 PM PT, t3154u/t3152u): the bot-made CoS-085C /
    CoS-101 hard deny of ``*PROT`` YES legs is removed. Protected Picks YES legs are
    allowed by default and judged on the same checks as the underlying standard leg.
    """
    tag = f"leg[{idx}] {leg_ticker(leg) or '?'}"
    ask = leg_side_ask(leg)
    if ask is None:
        return
    bid = leg_side_bid(leg)
    mid = _num(leg.get("mid"))
    if bid is not None:
        if not (0.0 < bid <= ask < 1.0):
            res.fail(f"{tag}: oos_bad_bid_ask (bid={bid:.4f}, ask={ask:.4f})")
        elif ask - bid > OOS_MAX_SPREAD + EPS:
            res.fail(f"{tag}: oos_spread_exceeds_4c (ask={ask:.4f} - bid={bid:.4f} = {ask - bid:.4f} > {OOS_MAX_SPREAD:.2f})")
    elif mid is not None:
        implied = 2.0 * (ask - mid)
        if implied > OOS_MAX_SPREAD + EPS:
            res.fail(f"{tag}: oos_spread_exceeds_4c (implied spread={implied:.4f} > {OOS_MAX_SPREAD:.2f})")
    spread = _num(leg.get("spread"))
    if spread is not None and spread > OOS_MAX_SPREAD + EPS:
        res.fail(f"{tag}: oos_spread_exceeds_4c (spread={spread:.4f} > {OOS_MAX_SPREAD:.2f})")


def _eval_low_oos_cell(
    cell: Mapping[str, Any],
    tier: float,
    rules: Mapping[str, Any],
    *,
    min_samples: int,
    min_dates: int,
) -> list[str]:
    """CoS-101: evaluate a sub-0.85 ask band; never reuse gate_85/gate_90 flags."""
    eff_n = max(int(min_samples), int(rules.get("min_unique_contracts") or DEFAULT_OOS_MIN_SAMPLES))
    eff_d = max(int(min_dates), int(rules.get("min_dates") or DEFAULT_OOS_MIN_DATES))
    fails: list[str] = []
    n = _num(cell.get("n_unique_contracts"))
    d = _num(cell.get("n_dates"))
    hit = _num(cell.get("empirical_hit_rate"))
    if n is None or int(n) < eff_n:
        fails.append(f"oos_calibration_insufficient_sample (n_unique={int(n) if n is not None else 0} < {eff_n})")
    if d is None or int(d) < eff_d:
        fails.append(f"oos_calibration_insufficient_dates (n_dates={int(d) if d is not None else 0} < {eff_d})")
    if hit is None or hit + EPS < tier:
        fails.append(f"oos_empirical_hit_rate_below_tier (hit={hit} < {tier:.2f})")
    err_p = _num(cell.get("cal_error_vs_pcal"))
    if err_p is not None and err_p + EPS < -0.025:
        fails.append(f"oos_cal_error_vs_pcal_below_floor (cal_error_vs_pcal={err_p:.4f} < -0.0250)")
    err_a = _num(cell.get("cal_error_vs_ask"))
    if err_a is not None and err_a + EPS < -0.02:
        fails.append(f"oos_cal_error_vs_ask_below_floor (cal_error_vs_ask={err_a:.4f} < -0.0200)")
    roi = _num(cell.get("net_taker_roi_ceil"))
    if roi is None:
        roi = _num(cell.get("net_taker_roi_cont"))
    if roi is None:
        fails.append("oos_net_taker_roi_missing")
    elif roi <= EPS:
        fails.append(f"oos_negative_net_taker_roi (net_taker_roi={roi:.4f})")
    return fails


def _validate_low_oos_leg(
    res: GateResult,
    checked: list,
    leg: Mapping[str, Any],
    idx: int,
    tier: float,
    table: Mapping[str, Any],
    *,
    min_samples: int,
    min_dates: int,
) -> None:
    tag = f"leg[{idx}] {leg_ticker(leg) or '?'}"
    rules = table.get("gate_rules") or {}
    ds_a = table.get("dataset_a_live_combos") or {}
    ds_b = table.get("dataset_b_forward_tracker") or {}
    sport, side = _leg_sport_norm(leg), leg_side(leg)
    ask = leg_side_ask(leg)
    band = ask_band_of(ask)
    k_ft = f"{sport}|{side}|{band}"
    _prot_yes_low = leg_is_prot(leg) == "PROT" and side == "yes"  # BP-85: judge on STD / base series
    k_prot = f"{sport}|{'STD' if _prot_yes_low else leg_is_prot(leg)}|{side}|{band}"
    k_ser = f"{sport}|{_base_series(leg) if _prot_yes_low else leg_series(leg).upper()}|{side}|{band}"
    if band is None:
        res.fail(f"{tag}: oos_calibration_bin_missing (sport={sport}, side={side}, ask={ask})")
        return
    cells = [
        ("", k_ft, (ds_a.get("by_sport_side_ask") or {}).get(k_ft)),
        ("", k_prot, (ds_a.get("by_sport_prot_side_ask") or {}).get(k_prot)),
    ]
    found = any(isinstance(c, Mapping) for _, _, c in cells)
    checked.append({"leg": leg_ticker(leg), "k_prot": k_prot, "k_ser": k_ser, "k_ft": k_ft,
                    "found": found, "tier": tier})
    if not found:
        res.fail(f"{tag}: oos_calibration_bin_missing ({k_ft})")
    eff_n = max(int(min_samples), int(rules.get("min_unique_contracts") or DEFAULT_OOS_MIN_SAMPLES))
    ser = (ds_a.get("by_series_side_ask") or {}).get(k_ser)
    if isinstance(ser, Mapping) and (_num(ser.get("n_unique_contracts")) or 0) >= eff_n:
        cells.append(("oos_series_override_denied", k_ser, ser))
    cells.append(("oos_dataset_b_forward_tracker_disagreement", k_ft,
                  (ds_b.get("by_sport_side_ask") or {}).get(k_ft)))
    for prefix, key, cell in cells:
        if not isinstance(cell, Mapping):
            continue
        fails = _eval_low_oos_cell(cell, tier, rules, min_samples=min_samples, min_dates=min_dates)
        if prefix:
            if fails:
                res.fail(f"{tag}: {prefix} ({key}: {'; '.join(fails)})")
        else:
            for f in fails:
                res.fail(f"{tag}: {f} [{key}]")


def _validate_oos_tier_cos085c(
    res: GateResult,
    leg_list: Sequence[Mapping[str, Any]],
    req_tier: float,
    table: Mapping[str, Any],
    *,
    min_samples: int = DEFAULT_OOS_MIN_SAMPLES,
    min_dates: int = DEFAULT_OOS_MIN_DATES,
    leg_tiers: Optional[Sequence[Optional[float]]] = None,
    leg_indices: Optional[Sequence[int]] = None,
) -> GateResult:
    """Enforce exact CoS-085C stratified empirical OOS gate (GATE_SPEC.md).

    ``leg_tiers`` (CoS-086): optional per-leg required tier, used when the ticket
    itself claims no 85%+/90%+ tier; each leg is then judged at its own tier.
    ``leg_indices``: original leg positions for reason tags when ``leg_list`` is a subset.
    """
    is_90 = req_tier >= 0.90 - EPS
    rules = table.get("gate_rules") or {}
    ds_a = table.get("dataset_a_live_combos") or {}
    ds_b = table.get("dataset_b_forward_tracker") or {}
    by_prot = ds_a.get("by_sport_prot_side_ask") or {}
    by_ser = ds_a.get("by_series_side_ask") or {}
    ds_b_ask = ds_b.get("by_sport_side_ask") or {}
    ds_b_pcal = ds_b.get("by_sport_side_pcal") or {}
    eff_n = max(int(min_samples), int(rules.get("min_unique_contracts") or DEFAULT_OOS_MIN_SAMPLES))
    res.metrics["oos_gate_spec"] = "cos085c"
    res.metrics["oos_min_samples"] = eff_n

    checked: list[dict[str, Any]] = []
    for i, leg in enumerate(leg_list):
        if leg_tiers is not None:
            lt = leg_tiers[i]
            if lt is None:
                continue
            is_90 = lt >= 0.90 - EPS
            req_tier = lt
        idx = leg_indices[i] if leg_indices is not None else i
        if leg_tiers is not None and req_tier < OOS_TIER_MIN_FLOOR - EPS:
            _validate_low_oos_leg(res, checked, leg, idx, req_tier, table,
                                  min_samples=min_samples, min_dates=min_dates)
            continue
        t = leg_ticker(leg)
        tag = f"leg[{idx}] {t or '?'}"
        sport = _leg_sport_norm(leg)
        is_prot = leg_is_prot(leg)
        side = leg_side(leg)
        series = leg_series(leg).upper()
        ask = leg_side_ask(leg)
        bid = leg_side_bid(leg)
        explicit_mid = _num(leg.get("mid"))

        # Hard ban on floor=0.70 / 0.75 legs in 85%+ / 90%+ tickets
        for ff in ("floor", "builder_floor", "source_floor"):
            fv = _num(leg.get(ff))
            if fv is not None and fv <= 0.75 + EPS:
                res.fail(f"{tag}: oos_low_floor_banned ({ff}={fv:.2f} <= 0.75)")

        # BP-85: *PROT YES legs are allowed by default (Blaine Dec 26 2026 t3154u). They are
        # judged on the underlying STD / base-series OOS cells (same contract, injury-protected),
        # so the sparse PROT-only cells cannot act as a de-facto ban. Spread, ask-floor, mid,
        # negative-edge and exposure checks still apply unchanged.
        prot_yes = is_prot == "PROT" and side == "yes"
        cell_prot_kind = "STD" if prot_yes else is_prot
        cell_series = _base_series(leg) if prot_yes else series

        if ask is None:
            res.fail(f"{tag}: oos_calibration_missing_ask")
            continue

        # Pre-check ask floor (0.85 for 85%+, 0.90 for 90%+)
        min_ask_floor = 0.90 if is_90 else 0.85
        if ask + EPS < min_ask_floor:
            res.fail(f"{tag}: oos_ask_below_tier_floor (ask={ask:.4f} < {min_ask_floor:.2f})")

        # Pre-check spread <= 0.04 and mid floor (when bid or mid is supplied)
        mid_eff: Optional[float] = None
        if bid is not None:
            if not (0.0 < bid <= ask < 1.0):
                res.fail(f"{tag}: oos_bad_bid_ask (bid={bid:.4f}, ask={ask:.4f})")
            else:
                spread = ask - bid
                if spread > OOS_MAX_SPREAD + EPS:
                    res.fail(f"{tag}: oos_spread_exceeds_4c (ask={ask:.4f} - bid={bid:.4f} = {spread:.4f} > {OOS_MAX_SPREAD:.2f})")
                mid_eff = 0.5 * (bid + ask)
        elif explicit_mid is not None:
            mid_eff = explicit_mid
            implied_spread = 2.0 * (ask - mid_eff)
            if implied_spread > OOS_MAX_SPREAD + EPS:
                res.fail(f"{tag}: oos_spread_exceeds_4c (implied spread={implied_spread:.4f} > {OOS_MAX_SPREAD:.2f})")

        if mid_eff is not None:
            min_mid = 0.88 if is_90 else 0.83
            if mid_eff + EPS < min_mid:
                res.fail(f"{tag}: oos_mid_below_tier_floor (mid={mid_eff:.4f} < {min_mid:.2f})")

        band = ask_band_of(ask)
        if band is None:
            res.fail(f"{tag}: oos_calibration_bin_missing (sport={sport}, is_prot={is_prot}, side={side}, ask={ask:.4f})")
            continue

        k_prot = f"{sport}|{cell_prot_kind}|{side}|{band}"
        k_ser = f"{sport}|{cell_series}|{side}|{band}"
        k_ft = f"{sport}|{side}|{band}"

        # Special GATE_SPEC.md §3 rule: nba|STD|no|0.95-0.99 requires mid >= 0.94
        if k_prot == "nba|STD|no|0.95-0.99":
            if mid_eff is None or mid_eff + EPS < OOS_NBA_STD_NO_95_MIN_MID:
                res.fail(
                    f"{tag}: oos_nba_std_no_95_requires_mid_ge_94 "
                    f"(mid={mid_eff} < {OOS_NBA_STD_NO_95_MIN_MID:.2f})"
                )

        cell_prot = by_prot.get(k_prot)
        checked.append({"leg": t, "k_prot": k_prot, "k_ser": k_ser, "k_ft": k_ft, "found": cell_prot is not None})
        if cell_prot is None:
            res.fail(f"{tag}: oos_calibration_bin_missing ({k_prot})")
            continue

        prot_fails = _eval_cos085c_cell(cell_prot, req_tier, rules, min_samples=min_samples, min_dates=min_dates)
        for f in prot_fails:
            res.fail(f"{tag}: {f} [{k_prot}]")

        # Series-level override (n_unique >= 30 in by_series_side_ask cannot be masked by sport rollup)
        cell_ser = by_ser.get(k_ser)
        if isinstance(cell_ser, Mapping) and (_num(cell_ser.get("n_unique_contracts")) or 0) >= eff_n:
            ser_fails = _eval_cos085c_cell(cell_ser, req_tier, rules, min_samples=min_samples, min_dates=min_dates)
            if ser_fails:
                res.fail(f"{tag}: oos_series_override_denied ({k_ser}: {'; '.join(ser_fails)})")

        # Dataset B forward-tracker cross-check
        if k_prot == "nba|STD|no|0.95-0.99":
            # GATE_SPEC.md §3: passes Dataset B by p_cal_band (when mid >= 0.94 above)
            cell_ft = ds_b_pcal.get(k_ft)
        else:
            cell_ft = ds_b_ask.get(k_ft)
        if isinstance(cell_ft, Mapping):
            ft_fails = _eval_cos085c_cell(cell_ft, req_tier, rules, min_samples=min_samples, min_dates=min_dates)
            if ft_fails:
                res.fail(f"{tag}: oos_dataset_b_forward_tracker_disagreement ({k_ft}: {'; '.join(ft_fails)})")

    res.metrics["oos_checked_bins"] = checked
    return res


def validate_oos_tier_gate(
    ticket: Mapping[str, Any],
    *,
    legs: Optional[Sequence[Mapping[str, Any]]] = None,
    model_floor: Optional[float] = None,
    oos_calibration_path: Optional[Union[str, Path]] = None,
    oos_calibration_table: Optional[Mapping[str, Any]] = None,
    min_samples: int = DEFAULT_OOS_MIN_SAMPLES,
    min_dates: int = DEFAULT_OOS_MIN_DATES,
    now: Optional[datetime] = None,
    require_lcb: bool = False,
) -> GateResult:
    """CoS-085B / CoS-085C Guardrail 3: empirical OOS hit-rate gate for 85%+ / 90%+ tiers.

    Supports both the verified CoS-085C stratified gate table (default:
    empirical_oos_gate_table.json) and custom flat ``bins`` JSON/CSV tables.
    Always fails closed (DENY) for missing, sparse, stale, or failing cells.
    """
    res = GateResult(stage="oos_tier_gate")
    leg_list = list(legs if legs is not None else (ticket.get("legs") or []))
    req_tier = claimed_oos_tier(ticket, legs=leg_list, model_floor=model_floor)
    res.metrics["claimed_oos_tier"] = req_tier
    # CoS-086 (Blindspots Pass 179): Guardrail 3 used to return allowed=True here whenever
    # the ticket-level model_floor was < 0.85, skipping every leg. Now legs that are
    # themselves at 85%+ / 90%+ are still checked, each at its own tier.
    per_leg_only = req_tier is None or req_tier < OOS_TIER_MIN_FLOOR - EPS
    leg_tiers: Optional[list[Optional[float]]] = None
    # CoS-101: hard rules apply to every leg, independent of ticket floor and table format.
    for i, l in enumerate(leg_list):
        if not isinstance(l, Mapping):
            continue
        lt0 = _leg_implied_oos_tier(l)
        hard_tier = req_tier if not per_leg_only else lt0
        if hard_tier is not None:
            _oos_hard_leg_checks(res, l, i, hard_tier)
        elif leg_is_prot(l) == "PROT" and leg_side(l) == "yes":
            _oos_hard_leg_checks(res, l, i, 0.0)
    if per_leg_only:
        leg_tiers = [
            _leg_implied_oos_tier(l) if isinstance(l, Mapping) else None for l in leg_list
        ]
        if not any(t is not None for t in leg_tiers):
            return res
        res.metrics["oos_per_leg_scope"] = True
        req_tier = max(t for t in leg_tiers if t is not None)
        # GATE_SPEC.md section 2: hard ban on floor 0.70 / 0.75 tickets that carry 85%+ legs.
        if req_tier >= OOS_TIER_MIN_FLOOR - EPS:
            for fname, fv in (("model_floor", _num(model_floor)), ("ticket.model_floor", _num(ticket.get("model_floor")))):
                if fv is not None and fv <= 0.75 + EPS:
                    res.fail(f"oos_low_floor_banned ({fname}={fv:.4f} <= 0.75 with 85%+ legs)")
                    break

    table: Optional[Mapping[str, Any]] = oos_calibration_table
    if table is None:
        try:
            table = load_oos_calibration_table(oos_calibration_path)
        except Exception as exc:
            res.fail(f"oos_calibration_table_missing ({exc})")
            return res

    # Staleness check if table defines max_age_days and generated_at(_utc)
    max_age_days = _num(table.get("max_age_days"))
    gen_at_raw = table.get("generated_at") or table.get("generated_at_utc")
    if max_age_days is not None and isinstance(gen_at_raw, str) and gen_at_raw.strip():
        try:
            gen_dt = datetime.fromisoformat(gen_at_raw.replace("Z", "+00:00"))
            if gen_dt.tzinfo is None:
                gen_dt = gen_dt.replace(tzinfo=timezone.utc)
            ref_now = now if now is not None else datetime.now(timezone.utc)
            if ref_now.tzinfo is None:
                ref_now = ref_now.replace(tzinfo=timezone.utc)
            age_days = (ref_now - gen_dt).total_seconds() / 86400.0
            res.metrics["oos_table_age_days"] = round(age_days, 2)
            if age_days > max_age_days:
                res.fail(
                    f"oos_calibration_table_stale (age={age_days:.1f}d > max_age_days={max_age_days:.1f}d)"
                )
                return res
        except Exception:
            res.fail("oos_calibration_table_missing (unparseable generated_at)")
            return res

    # CoS-085C stratified empirical OOS table path (default)
    if isinstance(table.get("dataset_a_live_combos"), Mapping):
        return _validate_oos_tier_cos085c(
            res, leg_list, req_tier, table, min_samples=min_samples, min_dates=min_dates,
            leg_tiers=leg_tiers,
        )

    # A custom flat table does not replace the empirical sub-0.85 ask-band checks.
    low_checked: list[dict[str, Any]] = []
    if leg_tiers is not None and any(t is not None and t < OOS_TIER_MIN_FLOOR - EPS for t in leg_tiers):
        try:
            default_oos = load_oos_calibration_table()
        except Exception as exc:
            res.fail(f"oos_calibration_table_missing ({exc})")
            return res
        for i, l in enumerate(leg_list):
            lt0 = leg_tiers[i]
            if lt0 is not None and lt0 < OOS_TIER_MIN_FLOOR - EPS and isinstance(l, Mapping):
                _validate_low_oos_leg(res, low_checked, l, i, lt0, default_oos,
                                      min_samples=min_samples, min_dates=min_dates)

    # Backward-compatible flat bins JSON / CSV table path
    bins = table.get("bins")
    if not isinstance(bins, list) or not bins:
        res.fail("oos_calibration_table_missing (empty bins)")
        return res

    table_min = _num(table.get("min_samples"))
    eff_min_samples = max(int(min_samples), int(table_min) if table_min is not None else 0)
    res.metrics["oos_min_samples"] = eff_min_samples

    checked_bins: list[dict[str, Any]] = []
    for i, leg in enumerate(leg_list):
        leg_req_tier = req_tier
        if leg_tiers is not None:
            if leg_tiers[i] is None:
                continue
            leg_req_tier = leg_tiers[i]
        t = leg_ticker(leg)
        tag = f"leg[{i}] {t or '?'}"
        mp = leg_model_p(leg)
        pc = leg_p_cal(leg)
        if mp is None and pc is None:
            res.fail(f"{tag}: oos_calibration_missing_leg_prob")
            continue
        p_eff = min(mp, pc) if (mp is not None and pc is not None) else (pc if pc is not None else mp)
        assert p_eff is not None
        sp = _leg_sport_norm(leg)
        mt = _leg_market_type_norm(leg)
        matched = _match_oos_bin(bins, sp, mt, p_eff)
        if matched is None:
            res.fail(f"{tag}: oos_calibration_bin_missing (sport={sp}, market={mt}, p={p_eff:.4f})")
            continue
        n_dec = _num(matched.get("n_decided"))
        emp_hr = _num(matched.get("empirical_hit_rate"))
        lcb = _num(matched.get("wilson_lcb_95"))
        b_label = matched.get("prob_bin") or f"{matched.get('p_low')}-{matched.get('p_high')}"
        checked_bins.append({
            "leg": t,
            "prob_bin": b_label,
            "n_decided": n_dec,
            "empirical_hit_rate": emp_hr,
            "wilson_lcb_95": lcb,
        })
        if n_dec is None or int(n_dec) < eff_min_samples:
            res.fail(
                f"{tag}: oos_calibration_insufficient_sample "
                f"(bin={b_label}, n={int(n_dec) if n_dec is not None else 0} < {eff_min_samples})"
            )
            continue
        if emp_hr is None or emp_hr + EPS < leg_req_tier:
            res.fail(
                f"{tag}: oos_empirical_hit_rate_below_tier "
                f"(bin={b_label}, empirical={emp_hr if emp_hr is not None else 'None'} < tier={leg_req_tier:.2f}, n={int(n_dec)})"
            )
            continue
        if require_lcb and (lcb is None or lcb + EPS < leg_req_tier):
            res.fail(
                f"{tag}: oos_empirical_lcb_below_tier "
                f"(bin={b_label}, wilson_lcb_95={lcb} < tier={leg_req_tier:.2f}, n={int(n_dec)})"
            )
    res.metrics["oos_checked_bins"] = checked_bins + low_checked
    return res

# ------------------------------------------- NHL correlated YES stack (narrow)

def _nhl_event_segment(leg: Mapping[str, Any]) -> Optional[str]:
    for name in ("ticker", "market_ticker", "event_ticker"):
        v = leg.get(name)
        if isinstance(v, str) and v.upper().startswith("KXNHL") and "-" in v:
            return v.split("-")[1].upper()
    return None


def is_nhl_leg(leg: Mapping[str, Any]) -> bool:
    if leg_series(leg).startswith("KXNHL") or leg_ticker(leg).upper().startswith("KXNHL"):
        return True
    return str(leg.get("event_ticker") or "").upper().startswith("KXNHL")


def nhl_game_id(leg: Mapping[str, Any]) -> Optional[str]:
    """NHL game identity from the ticker event segment (date + matchup), so a
    caller-supplied ``game_key`` like ``LIVE_WPGNSH`` cannot split one game."""
    ev = _nhl_event_segment(leg)
    if ev:
        return ev
    return game_key_of(leg)


def nhl_matchup_teams(leg: Mapping[str, Any]) -> tuple:
    ev = _nhl_event_segment(leg)
    m = _NHL_EVENT_RE.match(ev or "")
    if not m:
        return ()
    s = m.group(1)
    splits = [(s[:i], s[i:]) for i in range(2, len(s) - 1)
              if s[:i] in NHL_TEAMS and s[i:] in NHL_TEAMS and s[:i] != s[i:]]
    return splits[0] if len(splits) == 1 else ()


def _nhl_suffix(leg: Mapping[str, Any]) -> str:
    parts = leg_ticker(leg).upper().split("-")
    return parts[2] if len(parts) >= 3 else ""


def _nhl_explicit_team(leg: Mapping[str, Any], teams: Sequence[str]) -> Optional[str]:
    v = leg.get("team")
    if not isinstance(v, str) or not v.strip():
        return None
    t = NHL_TEAM_ALIASES.get(v.strip().upper(), v.strip().upper())
    if teams and t not in teams:
        return None
    return t if t in NHL_TEAMS else None


def _nhl_team_from_suffix(suffix: str, teams: Sequence[str]) -> Optional[str]:
    cands = sorted(teams or NHL_TEAMS, key=len, reverse=True)
    for c in cands:
        if suffix.startswith(c):
            return c
    return None


def nhl_leg_team(leg: Mapping[str, Any]) -> Optional[str]:
    """Team of an NHL GAME/SPREAD/TEAMTOTAL leg or NHL player-prop leg."""
    teams = nhl_matchup_teams(leg)
    t = _nhl_team_from_suffix(_nhl_suffix(leg), teams)
    if t is None:
        t = _nhl_explicit_team(leg, teams)
    return t


def _correlation_flagged(obj: Any) -> bool:
    if not isinstance(obj, Mapping):
        return False
    if obj.get("correlation_modeled") is True:
        return True
    j = obj.get("joint_correlation_model")
    if isinstance(j, str):
        return j.strip().lower() not in ("", "false", "none", "no", "0")
    return bool(j) and j is not False


def find_unmodeled_nhl_yes_stacks(ticket: Mapping[str, Any]) -> list:
    """Return descriptions of NHL team/game-line YES + correlated player YES
    stacks on the ticket that are not covered by a joint correlation model."""
    legs = [l for l in (ticket.get("legs") or []) if isinstance(l, Mapping)]
    ticket_modeled = _correlation_flagged(ticket)
    lines: dict = {}
    players: dict = {}
    for leg in legs:
        if not is_nhl_leg(leg) or leg_side(leg) != "yes":
            continue
        gid = nhl_game_id(leg)
        if gid is None:
            continue
        series = leg_series(leg)
        if series in NHL_GAME_TOTAL_SERIES:
            teams = nhl_matchup_teams(leg)
            lines.setdefault(gid, []).append((leg, frozenset(teams) if teams else None))
        elif series in NHL_TEAM_LINE_SERIES:
            t = nhl_leg_team(leg)
            lines.setdefault(gid, []).append((leg, frozenset([t]) if t else None))
        elif series.startswith("KXNHL") and series not in NHL_NON_PLAYER_SERIES:
            players.setdefault(gid, []).append((leg, nhl_leg_team(leg)))
    hits = []
    for gid, llist in lines.items():
        for pleg, pteam in players.get(gid, []):
            for lleg, lteams in llist:
                # lteams/pteam None = could not identify the team: fail closed.
                if lteams is not None and pteam is not None and pteam not in lteams:
                    continue
                if ticket_modeled or (_correlation_flagged(lleg) and _correlation_flagged(pleg)):
                    continue
                hits.append(f"{gid}: {leg_ticker(lleg)} YES + {leg_ticker(pleg)} YES")
    return hits


# ------------------------------------------------------- pregame ticket


# ------------------------------------------------------------- CoS-094
# CoS-094 (Model Researcher d56dc726f, lowcount_no_thresholds.json): volatile
# low-count Poisson NO props. Fail-closed.
COS094_SPEC_PATH = (
    Path(__file__).resolve().parents[2]
    / "research" / "model_researcher" / "cos094_lowcount_no_audit_2026-12-25"
    / "lowcount_no_thresholds.json"
)
COS094_ANCHOR_MIN_LEGS = 8  # spec applies_to: anchor pools (tickets with >= 8 legs)
COS094_DEFAULT_MAX_PER_TICKET = 2
COS094_DEFAULT_SPREAD_MAX = 0.04
# Low-count families used only to recognise an UNLISTED low-count series, which the
# spec quarantines (fail-closed). High-count anchors (PTS/REB/AST-NBA/PRA/yardage) never match.
_COS094_LOWCOUNT_PATTERNS = (
    re.compile(r"^KXNBA(STL|BLK|STOCK)"),
    re.compile(r"^KXNBA3PT"),
    re.compile(r"^KXNFL.*(TD|INT)"),
    re.compile(r"^KXNFLREC(?!YDS)"),
    re.compile(r"^KXNHL(GOAL|PTS|AST|SOG|ATGS)"),
)


def _cos094_strip_prot(series: str) -> str:
    s = str(series or "").upper()
    if s.endswith("PROT") and len(s) > 4:
        return s[:-4]
    return s


def load_cos094_spec(path: Optional[Union[str, Path]] = None) -> tuple:
    """Load lowcount_no_thresholds.json. Returns (spec, error). error is set when
    the file is missing or malformed (callers fail closed on low-count NO legs)."""
    p = Path(path) if path is not None else COS094_SPEC_PATH
    try:
        spec = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # missing / unreadable / invalid JSON
        return None, f"cos094_spec_unavailable ({p.name}: {type(exc).__name__})"
    if not isinstance(spec, Mapping) or not isinstance(spec.get("series"), Mapping) \
            or not isinstance(spec.get("global_rules"), Mapping):
        return None, f"cos094_spec_malformed ({p.name}: missing series/global_rules)"
    for s, rule in spec["series"].items():
        if not isinstance(rule, Mapping) or str(rule.get("recommended_class") or "").upper() not in (
                "QUARANTINE", "CAPPED", "ALLOWED_STD"):
            return None, f"cos094_spec_malformed ({p.name}: bad class for {s})"
    return spec, None


def cos094_base_series(leg_or_ticker: Any) -> str:
    if isinstance(leg_or_ticker, Mapping):
        s = leg_series(leg_or_ticker)
    else:
        s = str(leg_or_ticker or "").upper().split("-")[0]
    return _cos094_strip_prot(s)


def cos094_series_class(base: str, spec: Mapping[str, Any]) -> Optional[str]:
    """Class of a NO leg's base series: QUARANTINE / CAPPED / ALLOWED_STD, or None
    when the series is not a low-count family at all."""
    series = spec.get("series") or {}
    rule = series.get(base)
    if isinstance(rule, Mapping):
        return str(rule.get("recommended_class")).upper()
    absent = {str(x).upper() for x in (spec.get("absent_series_on_disk") or [])}
    if base in absent or any(p.search(base) for p in _COS094_LOWCOUNT_PATTERNS):
        return "QUARANTINE"  # unknown low-count NO series: fail-closed
    return None


def _cos094_prior_parts(p: Any) -> Optional[tuple]:
    """(base_series, contract_ids, side or None) for a prior leg dict / 'TICKER|side' / bare ticker."""
    if isinstance(p, Mapping):
        tk = leg_ticker(p).upper()
        side = leg_side(p) or None
        base = cos094_base_series(p)
    else:
        s = str(p or "").strip()
        if not s:
            return None
        if "|" in s:
            tk, sd = s.rsplit("|", 1)
            tk, side = tk.upper(), sd.strip().lower()
        else:
            tk, side = s.upper(), None
        base = _cos094_strip_prot(tk.split("-")[0])
    ids = set()
    parts = tk.split("-") if tk else []
    if parts:
        ids.add("-".join([_cos094_strip_prot(parts[0])] + parts[1:]))
    if isinstance(p, Mapping):
        ck = canonical_player_market_key(p)
        if ck:
            ids.add("canon:" + ck)
    elif len(parts) >= 4:
        ids.add("canon:" + f"{_norm_player_token(parts[2])}|{base}|{_norm_line_token(parts[3])}|{side or 'no'}")
    return base, ids, side


def _cos094_ids(leg: Mapping[str, Any]) -> set:
    ids = set()
    tk = leg_ticker(leg).upper()
    parts = tk.split("-") if tk else []
    if parts:
        ids.add("-".join([_cos094_strip_prot(parts[0])] + parts[1:]))
    ck = canonical_player_market_key(leg)
    if ck:
        ids.add("canon:" + ck)
    return ids


def _cos094_bid(leg: Mapping[str, Any]) -> Optional[float]:
    bid = leg_side_bid(leg)
    if bid is None and leg_side(leg) == "no":
        bid = _num(leg.get("no_bid"))
    return bid


def leg_has_model_flag(leg: Mapping[str, Any]) -> Optional[bool]:
    """CoS-094: False when the leg has no admitted model (explicit has_model false,
    or model_p merely echoes the side ask with no model marker); True when an
    admitted model is recorded; None when unknown."""
    hm = leg.get("has_model")
    if hm is False or str(hm).strip().lower() == "false":
        return False
    mp, ask = leg_model_p(leg), leg_side_ask(leg)
    if mp is not None and ask is not None and abs(mp - ask) < 1e-6 and not _leg_model_sources(leg):
        return False
    if hm is True or str(hm).strip().lower() == "true":
        return True
    if mp is not None and (ask is None or abs(mp - ask) >= 1e-6):
        return True
    return None


def validate_cos094_lowcount_no(
    legs: Sequence[Mapping[str, Any]],
    *,
    prior_wave_legs: Optional[Iterable[Any]] = None,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    spec_path: Optional[Union[str, Path]] = None,
    allow_quarantined_lowcount_no: bool = False,
    quarantined_lowcount_no_override_reason: Optional[str] = None,
) -> GateResult:
    """CoS-094 low-count NO guardrails (fail-closed).

    On anchor tickets (>= 8 legs), NO legs only:
    - QUARANTINE series (and any unlisted low-count series): refused unless
      allow_quarantined_lowcount_no=True with a non-empty override reason.
    - CAPPED series: side ask >= min_ask (0.90), spread <= 0.04 when bid/mid known,
      <= max_per_ticket (2) per series.
    - Missing side ask: refused. At most max_low_count_no_per_ticket (2) low-count
      NO legs per ticket in total.
    Any ticket size:
    - 0 repeats: a low-count NO contract already on ANY prior ticket/leg in the wave
      or slate (PROT and non-PROT are the same contract) is refused.
    Legs with has_model false are flagged in metrics (never silently treated as modeled).
    """
    res = GateResult(stage="cos094_lowcount_no")
    legs = [l for l in legs if isinstance(l, Mapping)]
    spec, err = load_cos094_spec(spec_path)
    anchor = len(legs) >= COS094_ANCHOR_MIN_LEGS
    res.metrics["cos094_anchor_ticket"] = anchor
    res.metrics["cos094_spec_error"] = err

    low_no: list = []  # (index, leg, base, class)
    for i, leg in enumerate(legs):
        if leg_side(leg) != "no":
            continue
        base = cos094_base_series(leg)
        if err is not None:
            # Spec unusable: treat every potential low-count family as low-count.
            if base in ("KXNBASTL", "KXNBABLK", "KXNBASTOCK", "KXNBA3PT", "KXNHLPTS") or \
                    any(p.search(base) for p in _COS094_LOWCOUNT_PATTERNS):
                low_no.append((i, leg, base, "SPEC_ERROR"))
            continue
        cls = cos094_series_class(base, spec)
        if cls is not None:
            low_no.append((i, leg, base, cls))

    res.metrics["cos094_lowcount_no_legs"] = [
        {"ticker": leg_ticker(l), "series": b, "class": c} for _, l, b, c in low_no
    ]
    flagged = []
    for i, leg, base, cls in low_no:
        if leg_has_model_flag(leg) is False:
            flagged.append(leg_ticker(leg))
    res.metrics["cos094_has_model_false_legs"] = flagged
    for tk in flagged:
        res.warn(f"cos094_has_model_false ({tk}: no admitted model; market-priced only)")

    override_ok = bool(allow_quarantined_lowcount_no) and bool(
        str(quarantined_lowcount_no_override_reason or "").strip())
    res.metrics["cos094_quarantine_override"] = (
        str(quarantined_lowcount_no_override_reason) if override_ok else None)
    if allow_quarantined_lowcount_no and not override_ok:
        res.warn("cos094: quarantine override ignored (needs non-empty quarantined_lowcount_no_override_reason)")

    if anchor:
        if err is not None and low_no:
            res.fail(f"{err}: fail-closed on {len(low_no)} low-count NO leg(s)")
        gr = (spec or {}).get("global_rules") or {}
        max_total = int(_num(gr.get("max_low_count_no_per_ticket")) or COS094_DEFAULT_MAX_PER_TICKET)
        spread_max = _num(gr.get("spread_max_when_bid_known"))
        if spread_max is None:
            spread_max = COS094_DEFAULT_SPREAD_MAX
        per_series: Counter = Counter()
        for i, leg, base, cls in low_no:
            tag = f"leg[{i}] {leg_ticker(leg) or '?'}"
            if cls == "SPEC_ERROR":
                continue
            ask = leg_side_ask(leg)
            if ask is None:
                res.fail(f"{tag}: cos094_lowcount_no_missing_side_ask")
            if cls == "QUARANTINE":
                if override_ok:
                    res.warn(f"{tag}: cos094_quarantined_lowcount_no allowed by owner override "
                             f"({quarantined_lowcount_no_override_reason})")
                else:
                    res.fail(f"{tag}: cos094_quarantined_lowcount_no ({base} NO quarantined in anchor pools)")
                continue
            if cls == "CAPPED":
                rule = (spec.get("series") or {}).get(base) or {}
                min_ask = _num(rule.get("min_ask"))
                if min_ask is None:
                    min_ask = 0.90
                per_series[base] += 1
                if ask is not None and ask + EPS < min_ask:
                    res.fail(f"{tag}: cos094_capped_lowcount_no_ask_below_min ({base} NO ask={ask:.4f} < {min_ask:.2f})")
                bid = _cos094_bid(leg)
                mid = _num(leg.get("mid"))
                spread = None
                if bid is not None and ask is not None:
                    spread = ask - bid
                elif mid is not None and ask is not None:
                    spread = 2.0 * (ask - mid)
                if spread is not None and spread > spread_max + EPS:
                    res.fail(f"{tag}: cos094_capped_lowcount_no_spread_exceeds ({base} NO spread={spread:.4f} > {spread_max:.2f})")
                smax = int(_num(rule.get("max_per_ticket")) or COS094_DEFAULT_MAX_PER_TICKET)
                if per_series[base] > smax:
                    res.fail(f"{tag}: cos094_capped_lowcount_no_series_cap_exceeded ({base} NO: {per_series[base]} > {smax})")
        if len(low_no) > max_total:
            res.fail(f"cos094_lowcount_no_per_ticket_cap_exceeded ({len(low_no)} low-count NO legs > {max_total})")
        res.metrics["cos094_lowcount_no_count"] = len(low_no)

    # Hard rule: 0 repeats of any low-count NO contract across tickets (any ticket size).
    prior_ids: list = []
    prior_items: list = list(prior_wave_legs or [])
    for pt in (prior_wave_tickets or []):
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        if isinstance(pl, (list, tuple)):
            prior_items.extend(pl)
    for p in prior_items:
        pp = _cos094_prior_parts(p)
        if pp is None:
            continue
        base, ids, side = pp
        if side not in (None, "no"):
            continue
        prior_ids.append((base, ids))

    repeats = []
    seen_ids: list = []
    for i, leg, base, cls in low_no:
        ids = _cos094_ids(leg)
        hit = any(ids & pids for _, pids in prior_ids)
        if not hit and any(ids & s for s in seen_ids):
            hit = True  # same contract twice on this ticket (e.g. PROT + non-PROT)
        seen_ids.append(ids)
        if hit:
            repeats.append(leg_key(leg))
            res.fail(f"leg[{i}] {leg_ticker(leg)}: cos094_lowcount_no_repeated_across_tickets "
                     f"({leg_key(leg)}; hard rule 0 repeats, PROT == non-PROT)")
    res.metrics["cos094_lowcount_no_repeats"] = repeats
    return res


def filter_cos094_anchor_pool(
    pool: Sequence[Mapping[str, Any]],
    *,
    ticket_leg_count: Optional[int] = None,
    prior_wave_legs: Optional[Iterable[Any]] = None,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    spec_path: Optional[Union[str, Path]] = None,
) -> tuple:
    """CoS-094 anchor-pool filter. Returns (kept, dropped) where dropped is a list of
    (leg, reason). Removes quarantined low-count NO legs, capped NO legs below
    min_ask / above the spread cap, and low-count NO contracts already used on a
    prior ticket. YES legs and non-low-count legs are always kept. When
    ticket_leg_count is given and < 8, only the 0-repeat rule applies."""
    spec, err = load_cos094_spec(spec_path)
    anchor = ticket_leg_count is None or int(ticket_leg_count) >= COS094_ANCHOR_MIN_LEGS
    kept, dropped = [], []
    prior_ids = []
    items = list(prior_wave_legs or [])
    for pt in (prior_wave_tickets or []):
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        if isinstance(pl, (list, tuple)):
            items.extend(pl)
    for p in items:
        pp = _cos094_prior_parts(p)
        if pp is not None and pp[2] in (None, "no"):
            prior_ids.append(pp[1])
    for leg in pool:
        if not isinstance(leg, Mapping) or leg_side(leg) != "no":
            kept.append(leg)
            continue
        base = cos094_base_series(leg)
        if err is not None:
            cls = "QUARANTINE" if any(p.search(base) for p in _COS094_LOWCOUNT_PATTERNS) else None
        else:
            cls = cos094_series_class(base, spec)
        if cls is None:
            kept.append(leg)
            continue
        reason = None
        if any(_cos094_ids(leg) & pids for pids in prior_ids):
            reason = "cos094_lowcount_no_repeated_across_tickets"
        elif anchor and err is not None:
            reason = err
        elif anchor and cls == "QUARANTINE":
            reason = f"cos094_quarantined_lowcount_no ({base})"
        elif anchor and cls == "CAPPED":
            rule = (spec.get("series") or {}).get(base) or {}
            min_ask = _num(rule.get("min_ask")) or 0.90
            ask = leg_side_ask(leg)
            bid = _cos094_bid(leg)
            if ask is None:
                reason = "cos094_lowcount_no_missing_side_ask"
            elif ask + EPS < min_ask:
                reason = f"cos094_capped_lowcount_no_ask_below_min ({ask:.4f} < {min_ask:.2f})"
            elif bid is not None and ask - bid > COS094_DEFAULT_SPREAD_MAX + EPS:
                reason = f"cos094_capped_lowcount_no_spread_exceeds ({ask - bid:.4f})"
        if reason:
            dropped.append((leg, reason))
        else:
            kept.append(leg)
    return kept, dropped

# ------------------------------------- CoS-104 same-side game-line stacking

_COS104_GAME_RE = re.compile(
    r"^(\d{2}(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2})"
    r"(?:\d{4})?([A-Z][A-Z0-9]*)$"
)


def _cos104_series(series: Any) -> Optional[tuple]:
    """Return (sport, GAME|SPREAD) for directional game-line series."""
    s = str(series or "").strip().upper()
    if not s.startswith("KX"):
        return None
    if s.endswith("PROT"):
        s = s[:-4]
    for kind in ("SPREAD", "GAME"):
        if s.endswith(kind):
            sport = s[2:-len(kind)]
            # Half/quarter/period game lines still refer to the same game.
            sport = re.sub(r"(?:[12]H|[1-4]Q|[1-3]P)$", "", sport)
            if not sport:
                return None
            if sport in ("NCAAMB", "NCAAB", "CBB"):
                sport = "NCAAB"
            return sport, kind
    return None


def _cos104_parse(leg: Mapping[str, Any]) -> Optional[tuple]:
    identifiers = []
    for name in ("ticker", "market_ticker"):
        v = leg.get(name)
        if v:
            t = str(v).strip().upper()
            if t not in identifiers:
                identifiers.append(t)
    directional = [t for t in identifiers if _cos104_series(t.split("-")[0])]
    if not directional:
        if not identifiers:
            for name in ("event_ticker", "series", "series_ticker"):
                v = str(leg.get(name) or "").strip().upper()
                if v and _cos104_series(v.split("-")[0]):
                    raise ValueError("missing game-line market ticker")
        return None
    if len(identifiers) != 1:
        raise ValueError("conflicting ticker and market_ticker")

    ticker = directional[0]
    parts = ticker.split("-")
    sport, kind = _cos104_series(parts[0])
    if len(parts) != 3:
        raise ValueError("malformed game-line ticker")
    game_code, suffix = parts[1], parts[2]
    gm = _COS104_GAME_RE.fullmatch(game_code)
    if not gm:
        raise ValueError("malformed game code")
    matchup = gm.group(2)
    if kind == "SPREAD":
        sm = re.fullmatch(r"([A-Z]+)\d+(?:\.\d+)?", suffix)
        if not sm:
            raise ValueError("malformed spread team or line")
        team = sm.group(1)
    else:
        if not re.fullmatch(r"[A-Z]+", suffix):
            raise ValueError("malformed moneyline team")
        team = suffix

    side = leg_side(leg)
    if side not in ("yes", "no"):
        raise ValueError(f"missing or bad side {side!r}")

    splits = []
    if matchup.startswith(team) and len(matchup) > len(team):
        splits.append((team, matchup[len(team):]))
    if matchup.endswith(team) and len(matchup) > len(team):
        split = (matchup[:-len(team)], team)
        if split not in splits:
            splits.append(split)

    if len(splits) > 1:
        away = str(leg.get("away_team") or "").strip().upper()
        home = str(leg.get("home_team") or "").strip().upper()
        if away and home:
            narrowed = [sp for sp in splits if sp == (away, home)]
            if narrowed:
                splits = narrowed
    if len(splits) != 1:
        raise ValueError("ambiguous team in game code" if splits else "team does not match game code")

    away, home = splits[0]
    if not re.fullmatch(r"[A-Z]+", away) or not re.fullmatch(r"[A-Z]+", home) or away == home:
        raise ValueError("malformed matchup")
    team_is_away = team == away
    backed_is_away = team_is_away if side == "yes" else not team_is_away
    backed = away if backed_is_away else home
    return sport, game_code, backed, ("away" if backed_is_away else "home")


def parse_game_line_direction(leg: Mapping[str, Any]) -> Optional[tuple]:
    """Parse a GAME/SPREAD leg into (sport, game_code, backed_team_direction).

    Returns None for totals, player props and other non-directional markets.
    Raises ValueError when a directional leg cannot be parsed unambiguously.
    """
    parsed = _cos104_parse(leg)
    return None if parsed is None else parsed[:3]


def validate_same_side_game_line_stacking(legs: Sequence[Mapping[str, Any]]) -> GateResult:
    """CoS-104: hard-block two or more GAME/SPREAD legs backing the same team
    direction in the same game. No override. Unparseable game lines fail closed."""
    res = GateResult(stage="same_side_game_line_stacking")
    try:
        if legs is None or isinstance(legs, (str, bytes, Mapping)):
            raise ValueError("legs must be a sequence")
        seen: dict = {}
        parsed_rows = []
        for i, leg in enumerate(legs):
            if not isinstance(leg, Mapping):
                res.fail(f"same_side_game_line_unparseable (leg[{i}]: leg is not a mapping)")
                continue
            ticker = leg_ticker(leg).strip().upper()
            try:
                parsed = _cos104_parse(leg)
            except Exception as exc:
                res.fail(f"same_side_game_line_unparseable ({ticker or f'leg[{i}]'}: {exc})")
                continue
            if parsed is None:
                continue
            sport, game_code, backed, position = parsed
            side = leg_side(leg)
            desc = f"{ticker} {side.upper()}"
            parsed_rows.append({
                "ticker": ticker, "side": side, "sport": sport,
                "game_code": game_code, "backed_team_direction": backed,
            })
            # Match on away/home position too, so inconsistent splits of one
            # matchup cannot hide a stack.
            keys = [(sport, game_code, "team", backed), (sport, game_code, "position", position)]
            previous = next((seen[k] for k in keys if k in seen), None)
            if previous is not None:
                res.fail(
                    f"same_side_game_line_stack ({previous} and {desc} both back "
                    f"{sport} {game_code} {backed})"
                )
            for k in keys:
                seen.setdefault(k, desc)
        res.metrics["same_side_game_lines"] = parsed_rows
    except Exception as exc:
        res.fail(f"same_side_game_line_unparseable (validation error: {type(exc).__name__}: {exc})")
    return res


def validate_pregame_ticket(
    ticket: Mapping[str, Any],
    *,
    prior_wave_legs: Optional[Iterable[Any]] = None,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    wave_history_path: Optional[Union[str, Path]] = None,
    slate_date: Optional[str] = None,
    wave_id: Optional[str] = None,
    max_wave_exposure_per_leg: int = DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG,
    max_wave_exposure_per_game: Optional[int] = None,
    lock_floor: float = DEFAULT_LOCK_MODEL_P,
    allow_lock_leg_repeats: bool = True,
    require_cash: bool = True,
    allow_ncaab: bool = True,
    max_stake: float = SCHEDULED_MAX_STAKE,
    blaine_request_id: Optional[str] = None,
    cash_before: Optional[float] = None,
    cash_floor: float = HARD_CASH_FLOOR,
    warn_cash_floor: Optional[float] = WARN_CASH_FLOOR,
    model_floor: Optional[float] = None,
    require_model_beats_ask: Optional[bool] = None,
    allow_model_below_side_ask: bool = False,
    model_below_side_ask_override_reason: Optional[str] = None,
    max_legs_per_game: Optional[int] = DEFAULT_MAX_LEGS_PER_GAME,
    max_tickets_per_leg: int = DEFAULT_MAX_TICKETS_PER_LEG,
    live: Optional[bool] = None,
    fill_to_fair: Optional[float] = None,
    allow_correlated_nhl_stack: bool = False,
    oos_calibration_path: Optional[Union[str, Path]] = None,
    oos_calibration_table: Optional[Mapping[str, Any]] = None,
    oos_min_samples: int = DEFAULT_OOS_MIN_SAMPLES,
    oos_min_dates: int = DEFAULT_OOS_MIN_DATES,
    oos_now: Optional[datetime] = None,
    oos_require_lcb: bool = False,
    allow_quarantined_lowcount_no: bool = False,
    quarantined_lowcount_no_override_reason: Optional[str] = None,
    cos094_spec_path: Optional[Union[str, Path]] = None,
    enforce_late_news_gate: Optional[bool] = None,
    late_news_now: Optional[datetime] = None,
    injury_reports: Optional[Mapping[str, Any]] = None,
    nhl_goalie_confirmations: Optional[Mapping[str, Any]] = None,
    allow_early_placement: bool = False,
    early_placement_reason: Optional[str] = None,
    late_news_repo_root: Optional[Union[str, Path]] = None,
    existing_tickets: Optional[Iterable[Any]] = None,
    prior_tickets: Optional[Iterable[Any]] = None,
    slate_combos_path: Optional[Union[str, Path]] = None,
    load_slate_history: Optional[bool] = None,
    max_tickets_per_no_leg: int = 1,  # BP-87 MAX_TICKETS_PER_NO_LEG_SLATE
    enforce_bp87_slate_guards: bool = True,
    include_tail_total_boosters: Optional[bool] = None,  # BP-88
    mandatory_prot_yes_player_props: Optional[bool] = None,  # BP-88
    tail_total_context: Optional[Mapping[str, Any]] = None,  # BP-88
    prot_ticker_map: Optional[Mapping[str, str]] = None,  # BP-88
) -> GateResult:
    """Validate a ticket BEFORE sending an RFQ.

    ``ticket`` needs ``legs`` and the all-in ``stake`` (or ``allin``).
    ``prior_wave_legs``: legs already used on earlier tickets in this round,
    as leg dicts, ``TICKER|side`` keys, or bare tickers (bare = any side).
    """
    res = GateResult(stage="pregame")
    legs = list(ticket.get("legs") or [])
    if not legs:
        res.fail("no_legs")
        return res
    if len(legs) < 2:
        res.fail("single_leg_not_a_parlay")

    # CoS-104: unconditional hard block on same-side ML/spread stacking.
    _cos104 = validate_same_side_game_line_stacking(legs)
    for _r in _cos104.reasons:
        res.fail(_r)
    res.metrics["same_side_game_lines"] = _cos104.metrics.get("same_side_game_lines", [])

    floor = _num(model_floor)
    if floor is None:
        floor = _num(ticket.get("model_floor"))
    if floor is None:
        floor = DEFAULT_MODEL_FLOOR
    res.metrics["model_floor"] = floor
    res.metrics["n_legs"] = len(legs)

    # CoS-085B Guardrail 2: hard block on negative-edge filler legs (ZERO exceptions).
    # allow_model_below_side_ask and require_model_beats_ask=False can NEVER relax this.
    strict_beats_ask = True
    res.metrics["require_model_beats_ask_effective"] = True
    res.metrics["model_below_side_ask_override_reason"] = None
    if allow_model_below_side_ask or require_model_beats_ask is False:
        res.warn("CoS-085B: negative-edge override ignored; model_p >= side_ask and p_cal >= side_ask are strictly enforced with zero exceptions")

    model_ps, asks = [], []
    for i, leg in enumerate(legs):
        t = leg_ticker(leg)
        tag = f"leg[{i}] {t or '?'}"
        if not t:
            res.fail(f"{tag}: missing_ticker")
        if is_ncaawb_leg(leg):
            res.fail(f"{tag}: ncaawb_excluded")
        elif not allow_ncaab and is_ncaab_leg(leg):
            res.fail(f"{tag}: ncaab_banned_cos037")
        side = leg_side(leg)
        if side not in ("yes", "no"):
            res.fail(f"{tag}: missing_or_bad_side")
        mp = leg_model_p(leg)
        ask = leg_side_ask(leg)
        if is_fallback_leg(leg):
            res.fail(f"{tag}: market_fallback_or_ask_only")
        if mp is None:
            res.fail(f"{tag}: missing_model_p")
            if is_prot_yes_filler(leg):
                res.fail(f"{tag}: unmodeled_prot_yes_filler")
        else:
            if not 0.0 < mp < 1.0:
                res.fail(f"{tag}: model_p_out_of_range")
            if mp < floor - EPS:
                res.fail(f"{tag}: model_p_below_floor ({mp:.4f} < {floor:.4f})")
            if is_model_cap_fallback_leg(leg):
                res.fail(f"{tag}: model_cap_ask_fallback_leg (MODEL_CAP degenerate model_p / cal_p = ask; "
                         "never a lock, never counts as model_p >= side_ask)")
            if is_zero_model_ask_echo_leg(leg):  # CoS-086 Guardrail 2: zero-model ask echo
                res.fail(f"{tag}: zero_model_ask_echo_leg (model_p == p_cal == side_ask "
                         f"{ask if ask is not None else '?'}; has_model={leg.get('has_model')!r} "
                         f"model_source={leg.get('model_source')!r}; never relaxed by live/owner_requested)")
            if ask is not None and mp + EPS < ask:
                res.fail(
                    f"{tag}: negative_edge_leg_model_p_below_ask "
                    f"(model_p_below_side_ask: {mp:.4f} < {ask:.4f})"
                )
            pc = leg_p_cal(leg)
            if pc is not None and ask is not None and pc + EPS < ask:
                res.fail(
                    f"{tag}: negative_edge_leg_p_cal_below_ask ({pc:.4f} < {ask:.4f})"
                )
            src = str(leg.get("model_source") or "").lower()
            if is_prot_yes_filler(leg) and ask is not None and abs(mp - ask) < 1e-6 \
                    and src in ("", "ask", "market"):
                res.fail(f"{tag}: unmodeled_prot_yes_filler")
            model_ps.append(mp)
        if ask is None:
            res.fail(f"{tag}: missing_side_ask")
        elif not 0.0 < ask < 1.0:
            res.fail(f"{tag}: side_ask_out_of_range")
        else:
            asks.append(ask)
            if floor >= DEFAULT_MODEL_FLOOR - EPS and ask < DEFAULT_ASK_FLOOR - EPS:
                res.fail(f"{tag}: side_ask_below_floor ({ask:.4f} < {DEFAULT_ASK_FLOOR:.4f})")
        if mp is None and is_model_cap_fallback_leg(leg):
            res.fail(f"{tag}: model_cap_ask_fallback_leg (MODEL_CAP degenerate model_p / cal_p = ask)")
        if is_nba3pt_no_veto_leg(leg):
            res.fail(f"{tag}: nba3pt_no_ge_80c_hard_veto (KXNBA3PT NO ask={leg_side_ask(leg)} "
                     f"mid={leg.get('mid')}; Model Researcher 5544cb9f2 + Blaine 6:20 PM PT NO-prop ban)")

    res.metrics["cal_joint"] = math.prod(model_ps) if len(model_ps) == len(legs) else None
    res.metrics["ask_joint"] = math.prod(asks) if len(asks) == len(legs) else None

    # stake
    stake = None
    for f in ("stake", "allin", "all_in", "actual_allin_cost", "stake_all_in"):
        stake = _num(ticket.get(f))
        if stake is not None:
            break
    req_id = blaine_request_id or ticket.get("blaine_request_id")
    eff_max = scheduled_stake_cap()
    if max_stake == SCHEDULED_MAX_STAKE:
        pass  # current scheduled stake is the default cap
    elif max_stake > eff_max + EPS:
        if req_id:
            eff_max = float(max_stake)
        elif max_stake <= scheduled_stake_cap() + EPS:
            eff_max = float(max_stake)
        else:
            res.fail("max_stake_override_requires_blaine_request_id")
    res.metrics["stake"] = stake
    res.metrics["effective_max_stake"] = eff_max
    res.metrics["blaine_request_id"] = req_id
    if stake is None:
        res.fail("missing_stake")
    elif stake <= 0:
        res.fail("nonpositive_stake")
    elif stake > eff_max + EPS:
        res.fail(f"stake_above_cap ({stake:.4f} > {eff_max:.2f})")

    # cash floor
    cb = _num(cash_before)
    if cb is None:
        cb = _num(ticket.get("cash_before"))
    if cb is None:
        cb = _num(ticket.get("balance_before"))
    cash_after = None
    if cb is not None and stake is not None:
        cash_after = cb - stake
    if cash_after is None:
        cash_after = _num(ticket.get("cash_after"))
    res.metrics["cash_before"] = cb
    res.metrics["cash_after"] = cash_after
    hard_floor = max(float(cash_floor), HARD_CASH_FLOOR)
    if cash_after is None and not require_cash:
        res.warn("cash_after unknown (no cash_before supplied); cash floor not checked")
    elif cash_after is None:
        res.fail("missing_cash_before")
    else:
        if cash_after < hard_floor - EPS:
            res.fail(f"cash_after_below_floor ({cash_after:.4f} < {hard_floor:.2f})")
        elif warn_cash_floor is not None and cash_after < float(warn_cash_floor) - EPS:
            res.warn(f"cash_after below warn floor ({cash_after:.4f} < {float(warn_cash_floor):.2f})")

    # per-game missing_game_key check + CoS-085B Guardrail 1 (wave exposure + same-game cap)
    for leg in legs:
        if game_key_of(leg) is None:
            res.fail(f"leg {leg_ticker(leg) or '?'}: missing_game_key")

    eff_slate_date = slate_date or ticket.get("slate_date")
    eff_wave_id = wave_id or ticket.get("wave_id")
    wave_res = validate_wave_exposure(
        legs,
        prior_wave_tickets=prior_wave_tickets,
        prior_wave_legs=prior_wave_legs,
        wave_history_path=wave_history_path,
        slate_date=eff_slate_date,
        wave_id=eff_wave_id,
        max_wave_exposure_per_leg=max_wave_exposure_per_leg,
        max_legs_per_game=max_legs_per_game,
        max_wave_exposure_per_game=max_wave_exposure_per_game,
    )
    for _r in wave_res.reasons:
        res.fail(_r)
    res.warnings.extend(wave_res.warnings)
    res.metrics["legs_per_game"] = wave_res.metrics.get("legs_per_game", {})
    res.metrics["wave_leg_exposures"] = wave_res.metrics.get("wave_leg_exposures", {})
    res.metrics["max_wave_exposure_per_leg"] = wave_res.metrics.get("max_wave_exposure_per_leg")
    res.metrics["max_legs_per_game"] = max_legs_per_game

    # wave-level overlap (non-lock legs still capped at max_tickets_per_leg=1; lock legs capped at <=2 above)
    prior_exact_counts: Counter = Counter()
    prior_any_counts: Counter = Counter()
    for p in (prior_wave_legs or []):
        if isinstance(p, Mapping):
            prior_exact_counts[leg_key(p)] += 1
        else:
            s = str(p).strip()
            if "|" in s:
                tk, sd = s.rsplit("|", 1)
                prior_exact_counts[f"{tk.upper()}|{sd.strip().lower()}"] += 1
            elif s:
                prior_any_counts[s.upper()] += 1
    overlaps = []
    lock_repeats = []
    seen_in_ticket = set()
    for leg in legs:
        k = leg_key(leg)
        prior_n = prior_exact_counts.get(k, 0) + prior_any_counts.get(leg_ticker(leg).upper(), 0)
        if prior_n and prior_n + 1 > max_tickets_per_leg:
            if allow_lock_leg_repeats and is_lock_leg(leg, lock_floor):
                lock_repeats.append(k)
            else:
                overlaps.append(k)
        if k in seen_in_ticket:
            res.fail(f"duplicate_leg_within_ticket ({k})")
        seen_in_ticket.add(k)
    res.metrics["wave_overlap_legs"] = overlaps
    res.metrics["lock_leg_repeats_allowed"] = lock_repeats
    for k in lock_repeats:
        res.warn(f"model-qualified lock leg repeated across tickets (allowed up to wave cap <=2): {k}")
    for k in overlaps:
        res.fail(f"leg_repeated_across_tickets ({k}; max_tickets_per_leg={max_tickets_per_leg})")

    # CoS-085B Guardrail 3: empirical OOS hit-rate validation gate for 85%+ / 90%+ tiers
    oos_res = validate_oos_tier_gate(
        ticket,
        legs=legs,
        model_floor=floor,
        oos_calibration_path=oos_calibration_path,
        oos_calibration_table=oos_calibration_table,
        min_samples=oos_min_samples,
        min_dates=oos_min_dates,
        now=oos_now,
        require_lcb=oos_require_lcb,
    )
    for _r in oos_res.reasons:
        res.fail(_r)
    res.warnings.extend(oos_res.warnings)
    res.metrics["claimed_oos_tier"] = oos_res.metrics.get("claimed_oos_tier")
    res.metrics["oos_checked_bins"] = oos_res.metrics.get("oos_checked_bins", [])

    # exact duplicate ticket in the wave: always refused (even all-lock tickets)
    mine = frozenset(leg_key(l) for l in legs)
    dup = []
    for j, pt in enumerate(prior_wave_tickets or []):
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        if not pl:
            continue
        keys = frozenset(
            leg_key(x) if isinstance(x, Mapping) else _norm_key_str(x) for x in pl
        )
        if keys == mine:
            label = pt.get("ticket_id") if isinstance(pt, Mapping) else None
            dup.append(label or f"prior_wave_tickets[{j}]")
    res.metrics["duplicate_of_prior_tickets"] = dup
    for d in dup:
        res.fail(f"exact_duplicate_ticket (same legs as {d})")

    # CoS-094: low-count Poisson NO guardrails (quarantine / caps / 0 cross-ticket repeats)
    _c94_prior_tickets = list(prior_wave_tickets or [])
    if wave_history_path is not None:
        _c94_prior_tickets += load_wave_history_tickets(
            wave_history_path, slate_date=slate_date or ticket.get("slate_date"),
            wave_id=wave_id or ticket.get("wave_id"))
    c94 = validate_cos094_lowcount_no(
        legs,
        prior_wave_legs=prior_wave_legs,
        prior_wave_tickets=_c94_prior_tickets,
        spec_path=cos094_spec_path,
        allow_quarantined_lowcount_no=allow_quarantined_lowcount_no,
        quarantined_lowcount_no_override_reason=quarantined_lowcount_no_override_reason,
    )
    for _r in c94.reasons:
        res.fail(_r)
    res.warnings.extend(w for w in c94.warnings if w not in res.warnings)
    for _k, _v in c94.metrics.items():
        res.metrics[_k] = _v

    # NHL correlated team/game-line YES + same-team player YES stack (narrow)
    nhl_stacks = find_unmodeled_nhl_yes_stacks(ticket)
    res.metrics["nhl_correlated_yes_stacks"] = nhl_stacks
    res.metrics["allow_correlated_nhl_stack"] = bool(allow_correlated_nhl_stack)
    if nhl_stacks and not allow_correlated_nhl_stack:
        for h in nhl_stacks:
            res.fail(f"unmodeled_nhl_team_player_yes_stack ({h})")
    elif nhl_stacks:
        res.warn("NHL team/player YES stack allowed by allow_correlated_nhl_stack=True")

    for reason in validate_calibration_provenance(legs, ticket=ticket).reasons:
        res.fail(reason)
    # A pregame ticket that already carries a fill ratio must meet the absolute floor.
    for ff_value in (fill_to_fair, ticket.get("fill_to_fair"), ticket.get("fill_over_fair")):
        if ff_value is None:
            continue
        ff_num = _num(ff_value)
        if ff_num is None or ff_num < ABSOLUTE_MIN_FILL_TO_FAIR - EPS:
            res.fail(f"fill_to_fair_below_floor ({ff_value} < {ABSOLUTE_MIN_FILL_TO_FAIR:.2f})")

    # live leg-count rule (CoS-086: live-mix and "live": true legs count as live;
    # an explicit live=False never hides a live leg)
    is_live = bool(live) if live is not None else False
    if not is_live and ticket_has_live_legs(ticket, legs):
        is_live = True
    res.metrics["live"] = bool(is_live)
    if is_live and len(legs) > LIVE_MAX_LEGS:
        ftf = _num(fill_to_fair)
        if ftf is None:
            ftf = _num(ticket.get("fill_to_fair"))
        if ftf is None or ftf < LIVE_MIN_FILL_TO_FAIR - EPS:
            res.fail(f"live_combo_over_{LIVE_MAX_LEGS}_legs_needs_fill_to_fair>={LIVE_MIN_FILL_TO_FAIR} "
                     f"(legs={len(legs)}, fill_to_fair={ftf})")

    # BP-87 (Dec 26 2026 3:08 PM PT): extreme-tail NBA REB/PTS NO, slate-wide NO reuse
    # cap of 1 ticket, and cross-ticket contradictions on the same slate.
    if enforce_bp87_slate_guards:
        _b87_prior, _b87_loaded = resolve_bp87_prior_tickets(
            ticket, legs,
            prior_wave_tickets=prior_wave_tickets,
            existing_tickets=existing_tickets,
            prior_tickets=prior_tickets,
            slate_date=eff_slate_date,
            combos_path=slate_combos_path,
            wave_history_path=wave_history_path,
            load_slate_history=load_slate_history,
        )
        res.metrics["bp87_slate_history_loaded"] = _b87_loaded
        res.metrics["bp87_prior_tickets"] = len(_b87_prior)
        for _b87 in (
            validate_bp87_extreme_tail_no(legs),
            validate_no_leg_slate_reuse(
                legs, prior_tickets=_b87_prior, prior_legs=prior_wave_legs,
                max_tickets_per_no_leg=max_tickets_per_no_leg),
            validate_cross_ticket_contradictions(
                legs, prior_tickets=_b87_prior, prior_legs=prior_wave_legs),
        ):
            for _r in _b87.reasons:
                res.fail(_r)
            res.warnings.extend(w for w in _b87.warnings if w not in res.warnings)
            for _k, _v in _b87.metrics.items():
                res.metrics[_k] = _v

    # BP-85 (Blaine Dec 26 2026 2:04 PM PT): wait for late injury reports and confirmed
    # NHL starting goalies. Default on; under pytest it runs only when explicitly
    # requested or when late-news inputs are supplied, so legacy fixtures stay isolated.
    _ln_on = enforce_late_news_gate
    if _ln_on is None:
        _ln_on = ticket.get("enforce_late_news_gate")
    if _ln_on is None:
        import os as _os
        _ln_on = (not _os.environ.get("PYTEST_CURRENT_TEST")) or injury_reports is not None \
            or nhl_goalie_confirmations is not None
    res.metrics["late_news_gate_enforced"] = bool(_ln_on)
    if _ln_on:
        _ln = validate_late_news_gate(
            ticket, legs,
            now=late_news_now if late_news_now is not None else oos_now,
            injury_reports=injury_reports if injury_reports is not None else ticket.get("injury_reports"),
            nhl_goalie_confirmations=(nhl_goalie_confirmations if nhl_goalie_confirmations is not None
                                      else ticket.get("nhl_goalie_confirmations")),
            allow_early_placement=bool(allow_early_placement or ticket.get("allow_early_placement")),
            early_placement_reason=early_placement_reason or ticket.get("early_placement_reason"),
            repo_root=late_news_repo_root,
        )
        for _r in _ln.reasons:
            res.fail(_r)
        res.warnings.extend(w for w in _ln.warnings if w not in res.warnings)
        for _k, _v in _ln.metrics.items():
            res.metrics[_k] = _v

    # BP-88 (Grok Bot Dec 26 2026 4:54 PM PT, ask-46azzt): optional checks for protected
    # builds. Off unless requested (kwarg or ticket field), so existing callers are
    # unchanged. Tail-total NO legs (KXNHLTOTAL / KXNBATOTAL / KXNFLTOTAL) are vetted by
    # research.live_snipe.tail_total_boosters; they are team-level and exempt from the
    # *PROT requirement, and still obey BP-85 / BP-87 above.
    _tt_on = include_tail_total_boosters
    if _tt_on is None:
        _tt_on = ticket.get("include_tail_total_boosters")
    _mp_on = mandatory_prot_yes_player_props
    if _mp_on is None:
        _mp_on = ticket.get("mandatory_prot_yes_player_props")
    res.metrics["tail_total_boosters_checked"] = bool(_tt_on)
    res.metrics["mandatory_prot_yes_player_props"] = bool(_mp_on)
    if _tt_on or _mp_on:
        try:
            from research.live_snipe import tail_total_boosters as _ttb
        except Exception as _tt_exc:  # fail closed when the check was requested
            _ttb = None
            res.fail(f"bp88_module_unavailable ({type(_tt_exc).__name__})")
        if _ttb is not None and _mp_on:
            _pmap = prot_ticker_map if prot_ticker_map is not None else ticket.get("prot_ticker_map")
            _, _pf, _ = _ttb.enforce_mandatory_prot_on_yes_player_props(
                [l for l in legs if isinstance(l, Mapping)], prot_ticker_map=_pmap)
            for _r in _pf:
                res.fail(_r)
        if _ttb is not None and _tt_on:
            _ctx = dict(tail_total_context if tail_total_context is not None
                        else (ticket.get("tail_total_context") or {}))
            if nhl_goalie_confirmations is not None and "goalie_confirmations" not in _ctx:
                _ctx["goalie_confirmations"] = nhl_goalie_confirmations
            if not _ctx:
                _dates = _late_slate_dates(legs, ticket)
                if _dates:
                    _ctx = _ttb.load_local_tail_total_context(_dates, late_news_repo_root)
            _ctx = {k: v for k, v in _ctx.items() if k in (
                "goalie_confirmations", "goalie_roles", "consensus", "xg_data", "ref_data",
                "nba_context", "slate_games", "strict_xg", "strict_refs")}
            _tt_reasons = _ttb.validate_tail_total_boosters_on_ticket(legs, **_ctx)
            res.metrics["tail_total_booster_reasons"] = list(_tt_reasons)
            for _r in _tt_reasons:
                res.fail(_r)
    return res


# ------------------------------------------------ CoS-101 calibration provenance

_ALT_CAL_SOURCES = ("alt_ladder.cal_prob", "engine.alt_ladder.cal_prob", "alt_ladder")


def validate_calibration_provenance(
    legs: Sequence[Mapping[str, Any]],
    *,
    ticket: Optional[Mapping[str, Any]] = None,
    params: Optional[Mapping[str, Any]] = None,
    receipt: bool = False,
) -> GateResult:
    """Verify recorded alt_ladder_cal_p values against engine.alt_ladder.cal_prob.

    Family-table probabilities may remain in p_cal with their own source; they must
    never be presented as alt-ladder calibration.
    """
    res = GateResult(stage="calibration_provenance")
    relevant = []
    for i, leg in enumerate(legs or []):
        if not isinstance(leg, Mapping):
            continue
        if leg.get("alt_ladder_cal_p") is not None or leg.get("alt_ladder_cal_source") is not None:
            relevant.append((i, leg))
    if not relevant:
        return res

    try:
        from scripts import place_combo as _pc
        P = params if params is not None else _pc.load_params()
    except Exception as exc:
        res.fail(f"alt_ladder_calibration_unavailable ({type(exc).__name__}: {exc})")
        return res

    expected_values: list[float] = []
    for i, leg in relevant:
        tag = f"leg[{i}] {leg_ticker(leg) or '?'}"
        if receipt and receipt_leg_is_unmodeled(leg, ticket) and leg.get("alt_ladder_cal_p") is None:
            continue
        source = leg.get("alt_ladder_cal_source")
        if source is not None and str(source) not in _ALT_CAL_SOURCES:
            res.fail(f"{tag}: alt_ladder_cal_p_wrong_source ({source})")
        value = _num(leg.get("alt_ladder_cal_p"))
        sport = str(leg.get("sport") or leg.get("league") or "").lower()
        if not sport:
            sport = _leg_sport_norm(leg)
        market = _pc.alt_ladder_market(leg) or ""
        ask, _ = _pc._first_field(leg, _pc.ASK_FIELDS)
        model = None
        for name in ("model_p", "p_model", "uncalibrated_p"):
            if leg.get(name) is not None:
                model = _num(leg.get(name))
                break
        expected = None
        try:
            if P is not None and sport and market and ask is not None:
                expected = _pc.cal_prob(model, ask, sport, market, P)
        except (TypeError, ValueError, KeyError, ZeroDivisionError):
            expected = None
        if expected is None or _num(expected) is None:
            res.fail(f"{tag}: alt_ladder_cal_p_unverifiable")
            continue
        expected_values.append(float(expected))
        if value is None or abs(value - float(expected)) > 1e-4:
            origin = source or leg.get("cal_source") or leg.get("cal_status") or "unknown"
            res.fail(
                f"{tag}: alt_ladder_cal_p_mismatch (recorded={leg.get('alt_ladder_cal_p')!r}, "
                f"engine.alt_ladder.cal_prob={float(expected):.6f}, source={origin})"
            )

    if expected_values and len(expected_values) == len(legs or []):
        joint = float(math.prod(expected_values))
        res.metrics["alt_ladder_cal_joint"] = joint
        if receipt and isinstance(ticket, Mapping):
            cj = _num(ticket.get("cal_joint"))
            if cj is not None and not math.isclose(cj, joint, rel_tol=0.01, abs_tol=1e-9):
                res.fail(f"receipt_cal_joint_not_alt_ladder (recorded={cj:.8g}, expected={joint:.8g})")
            ev = _num(ticket.get("calibrated_ev"))
            mult = _num(ticket.get("fill_multiple_net"))
            if mult is None:
                mult = _num(ticket.get("fill_multiple"))
            if ev is not None and mult is not None:
                if not math.isclose(ev, joint * mult, rel_tol=0.01, abs_tol=1e-6):
                    res.fail(f"receipt_calibrated_ev_not_alt_ladder (recorded={ev:.6g}, expected={joint * mult:.6g})")
    return res


# ------------------------------------------------------------- RFQ quote

def compute_fill_to_fair(
    *,
    contracts: Optional[float],
    all_in: Optional[float],
    posted_mult: Optional[float],
) -> Optional[float]:
    if not contracts or not all_in or not posted_mult or all_in <= 0 or posted_mult <= 0:
        return None
    return (float(contracts) / float(all_in)) / float(posted_mult)


def validate_rfq_quote(
    quote: Mapping[str, Any],
    *,
    legs: Optional[Sequence[Mapping[str, Any]]] = None,
    cal_joint: Optional[float] = None,
    ask_joint: Optional[float] = None,
    posted_mult: Optional[float] = None,
    target_multiple: Optional[float] = None,
    min_fill_to_fair: float = MIN_FILL_TO_FAIR,
    live: bool = False,
    n_legs: Optional[int] = None,
    require_positive_cal_ev: bool = True,
    alt_ladder_params: Optional[Mapping[str, Any]] = None,
) -> GateResult:
    """Validate an RFQ quote before accepting it.

    ``quote``: combo YES price (``yes_price`` / ``yes_price_dollars``),
    ``contracts`` (or ``no_contracts_fp``), optional ``all_in`` / ``fee``.
    filled multiplier = contracts / all_in; fill_to_fair = filled / posted.
    No upper multiple cap is applied.
    """
    res = GateResult(stage="rfq")
    legs = list(legs or [])
    n = n_legs if n_legs is not None else (len(legs) or None)

    y = None
    for f in ("yes_price", "yes_price_dollars", "price", "combo_yes_price"):
        y = _num(quote.get(f))
        if y is not None:
            break
    contracts = None
    for f in ("contracts", "no_contracts_fp", "yes_contracts_fp", "count"):
        contracts = _num(quote.get(f))
        if contracts is not None:
            break
    all_in = _num(quote.get("all_in"))
    if all_in is None and y is not None and contracts is not None:
        fee = _num(quote.get("fee")) or 0.0
        all_in = y * contracts + fee

    pm = _num(posted_mult)
    if pm is None and legs:
        a = [leg_side_ask(l) for l in legs]
        if a and all(x is not None and x > 0 for x in a):
            pm = 1.0 / math.prod(a)  # type: ignore[arg-type]

    filled_mult = (contracts / all_in) if (contracts and all_in and all_in > 0) else None
    ftf = compute_fill_to_fair(contracts=contracts, all_in=all_in, posted_mult=pm)
    price_paid = (1.0 / filled_mult) if filled_mult else None

    cj = _num(cal_joint)
    if cj is None and legs:
        mps = [leg_model_p(l) for l in legs]
        if mps and all(m is not None for m in mps):
            cj = math.prod(mps)  # type: ignore[arg-type]
    aj = _num(ask_joint)
    if aj is None and legs:
        a = [leg_side_ask(l) for l in legs]
        if a and all(x is not None for x in a):
            aj = math.prod(a)  # type: ignore[arg-type]

    cal_ev = (cj / price_paid) if (cj is not None and price_paid) else None
    ask_ev = (aj / price_paid) if (aj is not None and price_paid) else None
    requested_floor = _num(min_fill_to_fair)
    effective_floor = ABSOLUTE_MIN_FILL_TO_FAIR
    if requested_floor is None:
        res.fail(f"invalid_min_fill_to_fair ({min_fill_to_fair!r})")
    else:
        effective_floor = max(requested_floor, ABSOLUTE_MIN_FILL_TO_FAIR)
        if requested_floor < ABSOLUTE_MIN_FILL_TO_FAIR - EPS:
            res.warn(f"min_fill_to_fair {requested_floor:.2f} raised to absolute floor {ABSOLUTE_MIN_FILL_TO_FAIR:.2f}")
    min_fill_to_fair = effective_floor

    res.metrics.update({
        "yes_price": y, "contracts": contracts, "all_in": all_in,
        "filled_mult": filled_mult, "posted_mult": pm, "fill_to_fair": ftf,
        "price_paid": price_paid, "cal_joint": cj, "ask_joint": aj,
        "cal_ev": cal_ev, "ask_ev": ask_ev, "target_multiple": target_multiple,
        "min_fill_to_fair": min_fill_to_fair,
    })

    if y is None:
        res.fail("missing_yes_price")
    if contracts is None:
        res.fail("missing_contracts")
    if filled_mult is None:
        res.fail("cannot_compute_filled_multiplier")
    if pm is None:
        res.fail("missing_posted_mult")
    if ftf is not None and ftf < float(min_fill_to_fair) - EPS:
        res.fail(f"fill_to_fair_below_floor ({ftf:.4f} < {float(min_fill_to_fair):.2f})")
    # CoS-101: a caller-supplied posted multiple cannot hide a fill below 60% of leg-ask fair value.
    if filled_mult is not None and aj is not None and aj > 0:
        actual_ftf = filled_mult * aj
        if actual_ftf < float(min_fill_to_fair) - EPS:
            res.fail(f"fill_to_fair_below_floor ({actual_ftf:.4f} < {float(min_fill_to_fair):.2f})")

    provenance = validate_calibration_provenance(legs, params=alt_ladder_params)
    for reason in provenance.reasons:
        res.fail(reason)
    alt_joint = provenance.metrics.get("alt_ladder_cal_joint")
    if alt_joint is not None and cj is not None and not math.isclose(cj, alt_joint, rel_tol=0.01, abs_tol=1e-9):
        res.fail(f"rfq_cal_joint_not_alt_ladder (recorded={cj:.8g}, expected={alt_joint:.8g})")

    if cj is None:
        res.fail("missing_cal_joint")
    elif price_paid is not None and require_positive_cal_ev and not cj > price_paid:
        res.fail(f"cal_joint_not_above_price_paid ({cj:.6g} <= {price_paid:.6g})")

    if live and n is not None and n > LIVE_MAX_LEGS:
        if ftf is None or ftf < LIVE_MIN_FILL_TO_FAIR - EPS:
            res.fail(f"live_combo_over_{LIVE_MAX_LEGS}_legs_needs_fill_to_fair>={LIVE_MIN_FILL_TO_FAIR}")

    # Deliberately no upper cap on filled_mult / target_multiple.
    if target_multiple and filled_mult and filled_mult + EPS < float(target_multiple):
        res.warn(f"filled_mult {filled_mult:.2f} below target {float(target_multiple):.2f} (not a refusal)")
    return res


# --------------------------------------------------------- receipt schema

_TARGET_RE = re.compile(r"(?:^|[_\-])(\d{2,5})(?:[A-Z])?(?=$|[_\-])")


def target_from_ticket_id(ticket_id: Any) -> Optional[float]:
    if not ticket_id:
        return None
    m = _TARGET_RE.findall(str(ticket_id).upper())
    if not m:
        return None
    try:
        return float(m[-1])
    except ValueError:
        return None


def _missing(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


# ------------------------------------------- BP-79 receipt calibration hygiene

RECEIPT_MODEL_FIELDS = ("model_p", "p_cal", "cal_p", "model_floor")
RECEIPT_MODEL_ALIASES = (
    "model_p_cal", "alt_ladder_cal_p", "calibrated_p", "p_model", "uncalibrated_p",
    "model_prob", "p_adj", "cal_use",
)
RECEIPT_JOINT_ALIASES = ("model_joint", "model_p_joint", "p_cal_joint", "cal_ev", "corrected_ev")
RECEIPT_MIN_TARGET_RATIO = 0.0
_RECEIPT_MARKET_SOURCE_RE = re.compile(
    r"(market_implied|market_fallback|market_price|live_market|market_only|"
    r"ask_only|ask_fallback|side_ask|no_admitted|no_model|unmodeled|price_copy)"
)


def _receipt_false(v: Any) -> bool:
    return v is False or (isinstance(v, str) and v.strip().lower() == "false")


def _receipt_explicit_unmodeled(obj: Mapping[str, Any]) -> bool:
    if _receipt_false(obj.get("has_model")) or obj.get("unmodeled") is True:
        return True
    if any(obj.get(f) is True for f in FALLBACK_FLAG_FIELDS):
        return True
    for f in FALLBACK_SOURCE_FIELDS + ("model_p_basis",):
        v = obj.get(f)
        if isinstance(v, str) and _RECEIPT_MARKET_SOURCE_RE.search(v.strip().lower()):
            return True
    return False


def _receipt_owner(obj: Mapping[str, Any]) -> bool:
    if obj.get("owner_requested") is True:
        return True
    tags = obj.get("tags")
    return isinstance(tags, (list, tuple)) and "owner_requested" in tags


def receipt_leg_is_unmodeled(leg: Mapping[str, Any], receipt: Optional[Mapping[str, Any]] = None) -> bool:
    """Classify a receipt leg without treating every owner-requested model as absent."""
    receipt = receipt or {}
    if _receipt_explicit_unmodeled(leg) or _receipt_explicit_unmodeled(receipt):
        return True
    # An owner card may omit model values entirely. Preserve real model values on
    # owner-requested cards, and never let owner_requested excuse a modeled null.
    if (_receipt_owner(leg) or _receipt_owner(receipt)) and leg.get("has_model") is not True:
        return _missing(leg.get("model_p")) and _missing(leg.get("p_cal")) and _missing(leg.get("cal_p"))
    return False


def _receipt_reason(v: Any) -> Optional[str]:
    return v.strip() if isinstance(v, str) and v.strip() else None


def receipt_under_target_details(receipt: Mapping[str, Any]) -> list[str]:
    """BP-64: reasons a receipt needs a documented under-target override."""
    details: list[str] = []
    for f in ("fill_over_fair", "fill_to_fair"):
        v = _num(receipt.get(f))
        if v is not None and v < RECEIPT_MIN_TARGET_RATIO - EPS:
            details.append(f"{f}={v:.4f} < 0.50")
            break
    mtr = _num(receipt.get("min_target_ratio"))
    if mtr is not None and mtr < RECEIPT_MIN_TARGET_RATIO - EPS:
        details.append(f"min_target_ratio={mtr:g} < 0.50")
    tm = _num(receipt.get("target_multiple"))
    if tm is None:
        tm = _num(receipt.get("target_mult"))
    fm = None
    for f in ("fill_multiple_net", "fill_multiple", "filled_mult"):
        fm = _num(receipt.get(f))
        if fm is not None:
            break
    if fm is None:
        cn, ai = _num(receipt.get("contracts")), _num(receipt.get("all_in"))
        if cn is not None and ai is not None and ai > 0:
            fm = cn / ai
    if tm is not None and tm >= 25.0 and fm is not None and fm < RECEIPT_MIN_TARGET_RATIO * tm - EPS:
        details.append(f"filled multiple {fm:.4f} < 0.50 x target {tm:g}")
    if receipt.get("under_target_override"):
        details.append("under_target_override")
    return details


def sanitize_receipt_logging(
    receipt: Mapping[str, Any],
    *,
    owner_requested: bool = False,
    override_reason: Optional[str] = None,
    accepted_reason: Optional[str] = None,
) -> dict:
    """Return a copy suitable for logging; never mutate the caller's receipt."""
    row = dict(receipt)
    if owner_requested:
        row["owner_requested"] = True
    legs = row.get("legs")
    if isinstance(legs, (list, tuple)):
        flags = [
            isinstance(l, Mapping) and receipt_leg_is_unmodeled(l, row)
            for l in legs
        ]
        if any(flags):
            out = []
            for l, unmodeled in zip(legs, flags):
                if unmodeled:
                    d = dict(l)
                    for f in RECEIPT_MODEL_FIELDS:
                        d[f] = None
                    for f in RECEIPT_MODEL_ALIASES:
                        if f in d:
                            d[f] = None
                    d["has_model"] = False
                    out.append(d)
                else:
                    out.append(dict(l) if isinstance(l, Mapping) else l)
            row["legs"] = out
            all_unmodeled = all(flags)
            row["cal_joint"] = None
            for f in RECEIPT_JOINT_ALIASES:
                if f in row:
                    row[f] = None
            if all_unmodeled:
                row["has_model"] = False
                for f in RECEIPT_MODEL_FIELDS + RECEIPT_MODEL_ALIASES:
                    if f in RECEIPT_MODEL_FIELDS or f in row:
                        row[f] = None
            else:
                modeled = [l for l, u in zip(out, flags) if isinstance(l, Mapping) and not u]
                for f in ("model_p", "p_cal", "cal_p"):
                    if f in row:
                        vals = [_num(l.get(f)) for l in modeled]
                        row[f] = round(min(vals), 4) if vals and all(v is not None for v in vals) else None
                for f in RECEIPT_MODEL_ALIASES:
                    if f in row:
                        row[f] = None

    details = receipt_under_target_details(row)
    if details or row.get("allow_under_target") is True:
        nested = row.get("under_target_override")
        candidates = [
            override_reason,
            row.get("allow_under_target_reason"),
            row.get("under_target_override_reason"),
            nested.get("reason") if isinstance(nested, Mapping) else None,
            row.get("override_reason"),
        ]
        reason = next((r for r in (_receipt_reason(c) for c in candidates) if r), None)
        if reason is None:
            reason = _receipt_reason(accepted_reason)
        if reason is None and details:
            desc = "; ".join(details)
            if _receipt_owner(row):
                req = row.get("blaine_request_id")
                reason = "owner_requested card" + (f" ({req})" if req else "")
                if row.get("best_effort_fill") is True:
                    reason += ", best_effort_fill"
                reason += f": recorded fill below BP-64 threshold ({desc})"
            elif row.get("best_effort_fill") is True:
                reason = f"best_effort_fill: recorded fill below BP-64 threshold ({desc})"
        if reason is not None:
            row["allow_under_target"] = True
            row["allow_under_target_reason"] = reason
    return row


def _validate_receipt_model_and_override(receipt: Mapping[str, Any], res: GateResult) -> None:
    legs = receipt.get("legs")
    legs = legs if isinstance(legs, (list, tuple)) else []
    flags = [isinstance(l, Mapping) and receipt_leg_is_unmodeled(l, receipt) for l in legs]
    any_unmodeled = any(flags)
    all_unmodeled = bool(legs) and all(flags)

    for i, (leg, unmodeled) in enumerate(zip(legs, flags)):
        if not isinstance(leg, Mapping):
            continue
        if unmodeled:
            for f in RECEIPT_MODEL_FIELDS + RECEIPT_MODEL_ALIASES:
                if leg.get(f) is not None:
                    res.fail(f"leg[{i}]:unmodeled_leg_has_model_value:{f}")
            continue
        mp = leg.get("model_p")
        if not _missing(mp) and _num(mp) is None:
            res.fail(f"leg[{i}]:invalid_leg_field:model_p")
        # Legacy receipts may omit calibration aliases or inherit the ticket floor.
        # Any explicitly recorded value must still be numeric.
        cal_present = [f for f in ("p_cal", "cal_p") if f in leg]
        if cal_present:
            cal_values = [leg.get(f) for f in cal_present]
            if all(v is None for v in cal_values):
                res.fail(f"leg[{i}]:missing_leg_field:p_cal")
            for f in cal_present:
                if leg.get(f) is not None and _num(leg.get(f)) is None:
                    res.fail(f"leg[{i}]:invalid_leg_field:{f}")
        if "model_floor" in leg and _num(leg.get("model_floor")) is None:
            res.fail(f"leg[{i}]:invalid_leg_field:model_floor")

    if all_unmodeled:
        for f in RECEIPT_MODEL_FIELDS + RECEIPT_MODEL_ALIASES + ("cal_joint",) + RECEIPT_JOINT_ALIASES:
            if receipt.get(f) is not None:
                res.fail(f"unmodeled_receipt_has_model_value:{f}")
    else:
        floor = receipt.get("model_floor")
        modeled = [l for l, u in zip(legs, flags) if isinstance(l, Mapping) and not u]
        inherited = (
            any_unmodeled and floor is None and bool(modeled)
            and all(_num(l.get("model_floor")) is not None for l in modeled)
        )
        if not _missing(floor) and _num(floor) is None:
            res.fail("invalid_top_field:model_floor")
        if _missing(floor) and any_unmodeled and not inherited:
            res.fail("missing_top_field:model_floor")
        if any_unmodeled:
            for f in ("cal_joint",) + RECEIPT_JOINT_ALIASES:
                if receipt.get(f) is not None:
                    res.fail(f"unmodeled_receipt_has_model_value:{f}")

    if receipt_under_target_details(receipt) or receipt.get("allow_under_target") is True:
        if receipt.get("allow_under_target") is not True:
            res.fail("under_target_requires_allow_under_target")
        if not (
            _receipt_reason(receipt.get("allow_under_target_reason"))
            or _receipt_reason(receipt.get("under_target_override_reason"))
        ):
            res.fail("under_target_requires_override_reason")


def validate_receipt_schema(
    receipt: Mapping[str, Any],
    *,
    target_mismatch_ratio: float = 2.0,
) -> GateResult:
    """Validate a placement receipt / real_kalshi_combos.jsonl row schema."""
    res = GateResult(stage="receipt")
    _rl = receipt.get("legs")
    _rl = _rl if isinstance(_rl, (list, tuple)) else []
    _unmodeled = [isinstance(l, Mapping) and receipt_leg_is_unmodeled(l, receipt) for l in _rl]
    for f in REQUIRED_TOP_FIELDS:
        if f not in receipt or _missing(receipt.get(f)):
            if f in receipt and receipt.get(f) is None:
                if f == "cal_joint" and any(_unmodeled):
                    continue
                if f == "model_floor" and any(_unmodeled):
                    continue
            res.fail(f"missing_top_field:{f}")
    if receipt.get("tags") is not None and not isinstance(receipt.get("tags"), (list, tuple)):
        res.fail("tags_must_be_list")
    # BP-63: a combo_fill receipt must carry top-level stake, all_in and contracts as positive numbers
    # (Dec 25 Wave 2 rows were logged without them).
    if str(receipt.get("event") or "") == "combo_fill":
        for f in REQUIRED_FILL_AMOUNT_FIELDS:
            v = _num(receipt.get(f))
            if f not in receipt or _missing(receipt.get(f)) or v is None:
                res.fail(f"missing_top_field:{f}")
            elif v <= 0:
                res.fail(f"non_positive_top_field:{f}")

    cq = receipt.get("chosen_quote")
    if isinstance(cq, Mapping):
        for f in ("created_ts", "no_contracts_fp"):
            if _missing(cq.get(f)):
                res.fail(f"missing_chosen_quote_field:{f}")
    elif cq is not None:
        res.fail("chosen_quote_must_be_object")

    fills = receipt.get("fills")
    if isinstance(fills, (list, tuple)):
        if not fills:
            res.fail("fills_empty")
        for i, fl in enumerate(fills):
            if not isinstance(fl, Mapping) or _missing(fl.get("created_time")):
                res.fail(f"missing_fill_field:fills[{i}].created_time")
    elif fills is not None:
        res.fail("fills_must_be_list")

    order = receipt.get("order")
    if isinstance(order, Mapping):
        if _missing(order.get("initial_count_fp")):
            res.fail("missing_order_field:initial_count_fp")
    elif order is not None:
        res.fail("order_must_be_object")

    legs = receipt.get("legs")
    ncaab = 0
    if not isinstance(legs, (list, tuple)) or not legs:
        res.fail("missing_or_empty:legs")
    else:
        for i, leg in enumerate(legs):
            if not isinstance(leg, Mapping):
                res.fail(f"leg[{i}]:not_an_object")
                continue
            for f in REQUIRED_LEG_FIELDS:
                if f == "model_p" and _unmodeled[i] and leg.get(f) is None:
                    continue
                if f not in leg or _missing(leg.get(f)):
                    res.fail(f"leg[{i}]:missing_leg_field:{f}")
            if _missing(leg.get("game_key")) and _missing(leg.get("event_ticker")):
                res.fail(f"leg[{i}]:missing_leg_field:game_key_or_event_ticker")
            if is_ncaab_leg(leg):
                ncaab += 1
            if is_ncaawb_leg(leg):
                res.fail(f"leg[{i}]:ncaawb_excluded_in_receipt")
    res.metrics["ncaab_legs"] = ncaab
    _validate_receipt_model_and_override(receipt, res)
    for reason in validate_calibration_provenance(_rl, ticket=receipt, receipt=True).reasons:
        res.fail(reason)

    tid = receipt.get("ticket_id") or receipt.get("tag")
    label = target_from_ticket_id(tid)
    tm = _num(receipt.get("target_multiple"))
    res.metrics["ticket_id_target_label"] = label
    # BP-72: target_multiple must be a positive payout multiple. Null (Wave 4 PROT rows
    # 1817-1819), <= 0, and non-numeric values are rejected. A missing/null key is still
    # reported as missing_top_field:target_multiple above; this adds the explicit reason.
    if "target_multiple" in receipt:
        raw_tm = receipt.get("target_multiple")
        if tm is None or tm <= 0:
            res.fail(f"invalid_target_multiple (target_multiple={raw_tm!r} must be a positive payout multiple)")
    # BP-72: leg-count requests (e.g. D25W4_45 = 45 legs) carry the leg count in the
    # ticket id. When the row records leg_count == that label and says its
    # target_multiple is the fair payout multiple, the id label is not a payout target.
    leg_count_label = (
        receipt.get("target_multiple_basis") == "fair_payout_multiple"
        and label is not None
        and _num(receipt.get("leg_count")) == label
    )
    res.metrics["ticket_id_label_is_leg_count"] = bool(leg_count_label)
    if label and tm and tm > 0 and not leg_count_label:
        ratio = max(label / tm, tm / label)
        if ratio >= target_mismatch_ratio:
            res.fail(f"target_multiple_mismatch (ticket_id {tid} implies {label:g}, target_multiple={tm:g})")

    stake = None
    for f in ("allin", "all_in", "actual_allin_cost", "stake", "cost_dollars"):
        stake = _num(receipt.get(f))
        if stake is not None:
            break
    res.metrics["stake"] = stake
    if (stake is not None and stake > DEFAULT_MAX_STAKE + 0.005 and not receipt.get("blaine_request_id")
            and stake > scheduled_stake_cap() + 0.005):
        res.fail(f"receipt_stake_above_1 ({stake:.4f}) without blaine_request_id")

    ba = _num(receipt.get("balance_after"))
    if ba is None:
        ba = _num(receipt.get("cash_after"))
    if ba is not None and ba < HARD_CASH_FLOOR - EPS:
        res.fail(f"receipt_cash_after_below_floor ({ba:.4f})")

    ftf = _num(receipt.get("fill_to_fair"))
    if ftf is not None and ftf < MIN_FILL_TO_FAIR - EPS:
        res.warn(f"receipt fill_to_fair {ftf:.4f} below {MIN_FILL_TO_FAIR}")
    for f in ("fill_to_fair", "fill_over_fair"):
        v = _num(receipt.get(f))
        if v is not None and v < ABSOLUTE_MIN_FILL_TO_FAIR - EPS:
            res.fail(f"receipt_{f}_below_absolute_floor ({v:.4f} < {ABSOLUTE_MIN_FILL_TO_FAIR:.2f})")
    if any(isinstance(l, Mapping) and l.get("alt_ladder_cal_p") is not None for l in _rl):
        rv = receipt.get("rfq_validation")
        if not (isinstance(rv, Mapping) and rv.get("validator") == "preplacement_gate.validate_rfq_quote"
                and rv.get("allowed") is True):
            res.warn("receipt_rfq_validation_unverified: no passing validate_rfq_quote record")
    return res


# ------------------------------------------------ post-placement fill check

def _fill_contracts(fl: Mapping[str, Any]) -> float:
    for k in ("count_fp", "count", "contracts"):
        v = _num(fl.get(k))
        if v is not None:
            return v
    return 0.0


def verify_post_placement_fills(
    fills: Optional[Sequence[Any]],
    expected_order_id: Optional[str] = None,
    expected_contracts: Optional[float] = None,
    *,
    market_ticker: Optional[str] = None,
    contract_tolerance: float = 0.02,
) -> GateResult:
    """Verify live Kalshi API fills on a combo market_ticker after an RFQ accept.

    BP-72 (Memory Auditor ask-ixfl64): Wave 4 PROT logged one order per ticker while
    the API showed 7 fills on NSWF33GF5 and 3 on MZNGRATHN. Call this with the fills
    returned by GET /portfolio/fills?ticker=<market_ticker> before reporting a fill.

    Flags ``extra_fills_detected`` when any fill belongs to an order other than
    ``expected_order_id`` (or, with no expected order, when fills span >1 order), or
    when total contracts exceed ``expected_contracts``. Read-only: inspects the
    supplied fill list and never calls the exchange.
    """
    res = GateResult(stage="post_placement_fills")
    rows = [f for f in (fills or []) if isinstance(f, Mapping)]
    if market_ticker:
        rows = [f for f in rows if (f.get("market_ticker") or f.get("ticker")) in (None, market_ticker)]
    order_ids = []
    for f in rows:
        oid = f.get("order_id")
        if oid and oid not in order_ids:
            order_ids.append(oid)
    extra = []
    if expected_order_id:
        extra = [f for f in rows if f.get("order_id") != expected_order_id]
    elif len(order_ids) > 1:
        extra = [f for f in rows if f.get("order_id") != order_ids[0]]
    total = sum(_fill_contracts(f) for f in rows)
    extra_ids = {id(f) for f in extra}
    own = sum(_fill_contracts(f) for f in rows if id(f) not in extra_ids)
    res.metrics.update({
        "fill_count": len(rows),
        "order_ids": order_ids,
        "extra_fill_count": len(extra),
        "extra_order_ids": [f.get("order_id") for f in extra],
        "total_contracts": round(total, 4),
        "expected_order_contracts": round(own, 4),
    })
    exp = _num(expected_contracts)
    over = exp is not None and total > exp + contract_tolerance
    if extra or over:
        detail = f"{len(extra)} fill(s) from other order(s)" if extra else ""
        if over:
            detail = (detail + "; " if detail else "") + f"total contracts {total:.2f} > expected {exp:.2f}"
        res.fail(f"extra_fills_detected ({detail})")
    if not rows:
        res.warn("no_fills_found_for_ticker")
    elif expected_order_id and not any(f.get("order_id") == expected_order_id for f in rows):
        res.fail(f"expected_order_not_found ({expected_order_id})")
    return res


# --------------------------------------------------------------- all-in-one

def validate_all(
    ticket: Mapping[str, Any],
    *,
    quote: Optional[Mapping[str, Any]] = None,
    receipt: Optional[Mapping[str, Any]] = None,
    prior_wave_legs: Optional[Iterable[Any]] = None,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    **kwargs: Any,
) -> GateResult:
    """Run the pregame gate, plus the RFQ and receipt gates when supplied.

    ``kwargs`` go to validate_pregame_ticket; ``min_fill_to_fair`` and
    ``require_positive_cal_ev`` are routed to validate_rfq_quote.
    """
    res = GateResult(stage="all")
    rfq_kwargs = {}
    for k in ("min_fill_to_fair", "require_positive_cal_ev"):
        if k in kwargs:
            rfq_kwargs[k] = kwargs.pop(k)
    pre = validate_pregame_ticket(ticket, prior_wave_legs=prior_wave_legs,
                                  prior_wave_tickets=prior_wave_tickets, **kwargs)
    res.merge(pre)
    if quote is not None:
        _rfq_legs = list(ticket.get("legs") or [])
        _rfq_cj = pre.metrics.get("cal_joint") or _num(ticket.get("cal_joint"))
        if _rfq_legs and all(isinstance(l, Mapping) and l.get("alt_ladder_cal_p") is not None for l in _rfq_legs):
            _alt = [_num(l.get("alt_ladder_cal_p")) for l in _rfq_legs]
            if all(v is not None for v in _alt):
                _rfq_cj = float(math.prod(_alt))
        rfq = validate_rfq_quote(
            quote,
            legs=ticket.get("legs"),
            cal_joint=_rfq_cj,
            ask_joint=pre.metrics.get("ask_joint"),
            posted_mult=_num(ticket.get("posted_mult")),
            target_multiple=_num(ticket.get("target_multiple")),
            live=bool(pre.metrics.get("live")),
            **rfq_kwargs,
        )
        res.merge(rfq)
    if receipt is not None:
        res.merge(validate_receipt_schema(receipt))
    return res


# ------------------------------------------- BP-85 late injury / NHL goalie gate
# Blaine Dec 26 2026 2:04-2:05 PM PT (t3154u, via Grok Bot ask-bw5imm): for all future
# Kalshi slips, wait until late injury reports and NHL starting goalies are confirmed
# for the games on the ticket; do not place ahead of those updates unless Blaine
# explicitly asks for one now. Fail-closed. Local file reads only, no network.

LATE_NEWS_WINDOW_MIN = 90.0          # a report counts as "late" only inside T-90 before tip
LATE_NEWS_MAX_REPORT_AGE_MIN = 120.0  # ...and the report itself must be <= 120 min old
LATE_NEWS_SPORTS = ("nba", "nfl", "nhl")
_LATE_REPO = Path(__file__).resolve().parents[2]
_LATE_MONTHS = {m: i for i, m in enumerate(
    ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}
_LATE_NHL_ALIAS = {"TB": "TBL", "NJ": "NJD", "LA": "LAK", "SJ": "SJS", "WAS": "WSH", "UTAH": "UTA"}
try:
    from zoneinfo import ZoneInfo as _ZoneInfo
    _LATE_PT = _ZoneInfo("America/Los_Angeles")
    _LATE_ET = _ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    _LATE_PT = timezone(timedelta(hours=-8))
    _LATE_ET = timezone(timedelta(hours=-5))


def _late_dt(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=_LATE_PT)
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=_LATE_PT)


def _late_event_code(leg: Mapping[str, Any]) -> Optional[str]:
    for name in ("event_ticker", "ticker", "market_ticker", "event", "game_key"):
        v = leg.get(name)
        if isinstance(v, str) and "-" in v and v.upper().startswith("KX"):
            return v.split("-")[1].upper()
    gk = leg.get("game_key")
    return str(gk).upper() if gk else None


def _late_event_date(code: Optional[str]):
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", code or "")
    if not m or m.group(2) not in _LATE_MONTHS:
        return None
    try:
        return datetime(2000 + int(m.group(1)), _LATE_MONTHS[m.group(2)], int(m.group(3))).date()
    except ValueError:
        return None


def _late_leg_tip(leg: Mapping[str, Any]) -> Optional[datetime]:
    for name in ("tip", "start_time", "tip_time", "game_start", "start_time_pt", "commence_time"):
        dt = _late_dt(leg.get(name))
        if dt is not None:
            return dt
    return None


def _late_nhl_norm(team: str) -> str:
    t = str(team or "").upper()
    return _LATE_NHL_ALIAS.get(t, t)


def _late_nhl_teams(code: Optional[str]) -> tuple:
    m = re.match(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$", code or "")
    if not m:
        return ()
    s = m.group(1)
    teams = {_late_nhl_norm(t) for t in NHL_TEAMS} | set(_LATE_NHL_ALIAS.values())
    splits = [(_late_nhl_norm(s[:i]), _late_nhl_norm(s[i:])) for i in range(2, len(s) - 1)
              if _late_nhl_norm(s[:i]) in teams and _late_nhl_norm(s[i:]) in teams]
    return splits[0] if len(splits) == 1 else ()


def _late_slate_dates(legs: Sequence[Any], ticket: Mapping[str, Any]) -> list:
    dates = set()
    for leg in legs:
        if isinstance(leg, Mapping):
            d = _late_event_date(_late_event_code(leg))
            if d is None:
                tip = _late_leg_tip(leg)
                d = tip.astimezone(_LATE_PT).date() if tip else None
            if d is not None:
                dates.add(d)
    sd = ticket.get("slate_date")
    if not dates and isinstance(sd, str):
        try:
            dates.add(datetime.fromisoformat(sd[:10]).date())
        except ValueError:
            pass
    return sorted(dates)


def load_repo_injury_reports(slate_dates: Sequence[Any], repo_root: Optional[Union[str, Path]] = None) -> dict:
    """Newest saved injury report per sport for the slate date(s).

    NBA: official NBA injury report editions saved by the availability watcher
    (research/availability/snapshots/<date>/nba_official_<HH_MMPM>_<HHMM>PT.*), edition time ET.
    NFL / NHL (and NBA fallback): ESPN injury snapshots <sport>_inj_<HHMM>PT.json (PT).
    Returns {sport: {"reported_at": iso, "source": path}}.
    """
    root = Path(repo_root) if repo_root is not None else _LATE_REPO
    out: dict = {}

    def keep(sport: str, dt: datetime, src: Path) -> None:
        cur = out.get(sport)
        if cur is None or dt > _late_dt(cur["reported_at"]):
            out[sport] = {"reported_at": dt.isoformat(), "source": str(src.relative_to(root)) if src.is_relative_to(root) else str(src)}

    for d in slate_dates:
        ds = d.isoformat() if hasattr(d, "isoformat") else str(d)
        snap = root / "research" / "availability" / "snapshots" / ds
        if snap.is_dir():
            for f in snap.iterdir():
                m = re.match(r"^nba_official_(\d{2})_(\d{2})(AM|PM)_\d{4}PT\.(?:pdf|txt)$", f.name)
                if m:
                    hh = int(m.group(1)) % 12 + (12 if m.group(3) == "PM" else 0)
                    keep("nba", datetime(d.year, d.month, d.day, hh, int(m.group(2)), tzinfo=_LATE_ET), f)
                    continue
                m = re.match(r"^(nba|nfl|nhl)_inj_(\d{2})(\d{2})PT\.json$", f.name)
                if m and not (m.group(1) == "nba" and "nba" in out and "nba_official" in out["nba"]["source"]):
                    keep(m.group(1), datetime(d.year, d.month, d.day, int(m.group(2)), int(m.group(3)), tzinfo=_LATE_PT), f)
        if "nhl" not in out:
            nt = root / "research" / "nhl" / "near_tip" / f"nhl_near_tip_{ds}.json"
            if nt.exists():
                try:
                    data = json.loads(nt.read_text(encoding="utf-8"))
                    ts = _late_dt(((data.get("sources") or {}).get("espn_injuries") or {}).get("timestamp"))
                    if ts is not None and (data.get("sources") or {}).get("espn_injuries", {}).get("ok"):
                        keep("nhl", ts, nt)
                except Exception:
                    pass
    return out


def load_repo_nhl_goalies(slate_dates: Sequence[Any], repo_root: Optional[Union[str, Path]] = None) -> dict:
    """Starting-goalie status per NHL game from saved DailyFaceoff / near-tip data.

    Sources: research/nhl/near_tip/nhl_near_tip_<date>.json (games refreshed near tip) and
    research/nhl/pregame_<date>/dfo_goalies_<mmdd>.html (DailyFaceoff __NEXT_DATA__).
    Returns {"AWAY@HOME": {"away_status", "home_status", "away_goalie", "home_goalie",
    "source", "as_of"}}; the newest observation per game wins.
    """
    root = Path(repo_root) if repo_root is not None else _LATE_REPO
    out: dict = {}

    def put(away: str, home: str, rec: dict) -> None:
        key = f"{_late_nhl_norm(away)}@{_late_nhl_norm(home)}"
        cur = out.get(key)
        a_new, a_cur = _late_dt(rec.get("as_of")), _late_dt(cur.get("as_of")) if cur else None
        if cur is None or (a_new is not None and (a_cur is None or a_new >= a_cur)):
            out[key] = rec

    def status_of(strength: Any, name: Any) -> str:
        if not name:
            return "UNKNOWN"
        s = str(strength or "").strip().lower()
        if s == "confirmed" or ("confirm" in s and "un" not in s):
            return "CONFIRMED"
        if "likely" in s or "probable" in s:
            return "LIKELY"
        return "UNCONFIRMED"

    for d in slate_dates:
        ds = d.isoformat() if hasattr(d, "isoformat") else str(d)
        dfo = root / "research" / "nhl" / f"pregame_{ds}" / f"dfo_goalies_{d.strftime('%m%d') if hasattr(d, 'strftime') else ds}.html"
        if dfo.exists():
            try:
                html = dfo.read_text(encoding="utf-8", errors="replace")
                m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
                rows = json.loads(m.group(1))["props"]["pageProps"]["data"] if m else []
                as_of = datetime.fromtimestamp(dfo.stat().st_mtime, tz=_LATE_PT).isoformat()
                for g in rows:
                    if not isinstance(g, Mapping):
                        continue
                    put(g.get("awayTeamAbbreviation"), g.get("homeTeamAbbreviation"), {
                        "away_goalie": g.get("awayGoalieName"),
                        "away_status": status_of(g.get("awayNewsStrengthName"), g.get("awayGoalieName")),
                        "home_goalie": g.get("homeGoalieName"),
                        "home_status": status_of(g.get("homeNewsStrengthName"), g.get("homeGoalieName")),
                        "source": str(dfo), "as_of": as_of,
                    })
            except Exception:
                pass
        nt = root / "research" / "nhl" / "near_tip" / f"nhl_near_tip_{ds}.json"
        if nt.exists():
            try:
                data = json.loads(nt.read_text(encoding="utf-8"))
                for g in (data.get("games") or {}).values():
                    if not isinstance(g, Mapping):
                        continue
                    ag, hg = g.get("away_goalie"), g.get("home_goalie")
                    if not isinstance(ag, Mapping) and not isinstance(hg, Mapping):
                        continue  # window-only sidecar has not refreshed this game
                    ag = ag if isinstance(ag, Mapping) else {}
                    hg = hg if isinstance(hg, Mapping) else {}
                    put(g.get("away"), g.get("home"), {
                        "away_goalie": ag.get("name"), "away_status": str(ag.get("status") or "UNKNOWN").upper(),
                        "home_goalie": hg.get("name"), "home_status": str(hg.get("status") or "UNKNOWN").upper(),
                        "source": str(nt), "as_of": g.get("snapshot_pt") or data.get("generated_pt"),
                    })
            except Exception:
                pass
    return out


def _late_goalie_lookup(confirmations: Mapping[str, Any], code: Optional[str], teams: tuple) -> Optional[Mapping[str, Any]]:
    norm = {}
    for k, v in (confirmations or {}).items():
        kk = str(k).upper().replace(" ", "")
        norm[kk] = v
        if isinstance(v, Mapping) and v.get("away") and v.get("home"):
            norm[f"{_late_nhl_norm(v['away'])}@{_late_nhl_norm(v['home'])}"] = v
    if code and code in norm:
        return norm[code]
    if teams:
        key = f"{teams[0]}@{teams[1]}"
        if key in norm:
            return norm[key]
        for kk, v in norm.items():
            if kk.endswith(teams[0] + teams[1]) or kk.endswith(key):
                return v
    return None


def _late_goalie_confirmed(rec: Optional[Mapping[str, Any]]) -> tuple:
    if not isinstance(rec, Mapping):
        return False, "no goalie data"
    if rec.get("confirmed") is True:
        return True, "confirmed=True"
    a = str(rec.get("away_status") or "").upper()
    h = str(rec.get("home_status") or "").upper()
    if a == "CONFIRMED" and h == "CONFIRMED":
        return True, "both CONFIRMED"
    return False, f"away={a or 'UNKNOWN'} home={h or 'UNKNOWN'}"


def validate_late_news_gate(
    ticket: Mapping[str, Any],
    legs: Optional[Sequence[Any]] = None,
    *,
    now: Optional[datetime] = None,
    injury_reports: Optional[Mapping[str, Any]] = None,
    nhl_goalie_confirmations: Optional[Mapping[str, Any]] = None,
    allow_early_placement: bool = False,
    early_placement_reason: Optional[str] = None,
    load_repo_data: bool = True,
    repo_root: Optional[Union[str, Path]] = None,
    window_min: float = LATE_NEWS_WINDOW_MIN,
    max_report_age_min: float = LATE_NEWS_MAX_REPORT_AGE_MIN,
) -> GateResult:
    """BP-85 fail-closed late-news gate.

    (a) For every NBA / NFL / NHL game on the ticket: placement must be inside the late
        window (<= ``window_min`` before that game's tip, tip required), and the newest
        injury report for that sport must be a late one (issued at/after tip - window,
        not after ``now``) and fresh (<= ``max_report_age_min`` old).
    (b) For every NHL game on the ticket: both starting goalies must be CONFIRMED.
    (c) ``allow_early_placement=True`` plus a non-empty ``early_placement_reason`` is the
        only override, strictly for when Blaine explicitly asks to place now.
    Live (in-game) legs are exempt: their lineups and goalies are already known.
    """
    res = GateResult(stage="late_news")
    leg_list = list(legs if legs is not None else (ticket.get("legs") or []))
    ref_now = _late_dt(now) if now is not None else datetime.now(timezone.utc)
    override = bool(allow_early_placement) and bool(str(early_placement_reason or "").strip())
    res.metrics["late_news_override"] = override
    if allow_early_placement and not override:
        res.warn("late_news: allow_early_placement ignored without a non-empty early_placement_reason")
    if override:
        res.metrics["early_placement_reason"] = str(early_placement_reason).strip()

    games: dict = {}
    for i, leg in enumerate(leg_list):
        if not isinstance(leg, Mapping):
            continue
        sport = _leg_sport_norm(leg)
        if sport not in LATE_NEWS_SPORTS:
            continue
        if leg_is_live(leg):
            continue
        code = _late_event_code(leg) or game_key_of(leg) or f"leg{i}"
        g = games.setdefault((sport, code), {"tips": set(), "legs": []})
        tip = _late_leg_tip(leg)
        if tip is not None:
            g["tips"].add(tip)
        g["legs"].append(i)
    res.metrics["late_news_games"] = [f"{s}:{c}" for (s, c) in games]
    if not games:
        return res

    dates = _late_slate_dates(leg_list, ticket)
    reports = injury_reports
    if reports is None and load_repo_data:
        reports = load_repo_injury_reports(dates, repo_root)
    reports = {str(k).lower(): v for k, v in (reports or {}).items()}
    goalies = nhl_goalie_confirmations
    if goalies is None and load_repo_data:
        goalies = load_repo_nhl_goalies(dates, repo_root)
    goalies = goalies or {}

    problems: list[str] = []
    details: list[dict] = []
    for (sport, code), g in games.items():
        d: dict = {"sport": sport, "game": code}
        tips = g["tips"]
        tip = min(tips) if tips else None
        if tip is None and sport == "nhl":
            pass
        if tip is None:
            problems.append(f"late_injury_tip_missing ({sport} {code}: leg needs tz-aware tip/start_time)")
        else:
            d["tip"] = tip.isoformat()
            mins_to_tip = (tip - ref_now).total_seconds() / 60.0
            d["minutes_to_tip"] = round(mins_to_tip, 1)
            if mins_to_tip > window_min:
                problems.append(
                    f"late_injury_report_window_not_open ({sport} {code}: {mins_to_tip:.0f} min to tip > {window_min:.0f}; "
                    "wait for late injury reports)")
            rep = reports.get(sport)
            rep_dt = _late_dt(rep.get("reported_at")) if isinstance(rep, Mapping) else _late_dt(rep)
            if rep_dt is None:
                problems.append(f"late_injury_report_missing ({sport} {code}: no injury report timestamp)")
            else:
                d["injury_reported_at"] = rep_dt.isoformat()
                if isinstance(rep, Mapping) and rep.get("source"):
                    d["injury_source"] = rep.get("source")
                if rep_dt > ref_now + timedelta(minutes=5):
                    problems.append(f"late_injury_report_after_now ({sport} {code}: report {rep_dt.isoformat()} > now)")
                late_from = tip - timedelta(minutes=window_min)
                if rep_dt < late_from:
                    problems.append(
                        f"late_injury_report_not_late ({sport} {code}: report {rep_dt.astimezone(_LATE_PT).strftime('%H:%M PT')} "
                        f"is before T-{window_min:.0f} {late_from.astimezone(_LATE_PT).strftime('%H:%M PT')})")
                age = (ref_now - rep_dt).total_seconds() / 60.0
                if age > max_report_age_min:
                    problems.append(f"late_injury_report_stale ({sport} {code}: report age {age:.0f} min > {max_report_age_min:.0f})")
        if sport == "nhl":
            teams = _late_nhl_teams(code)
            rec = _late_goalie_lookup(goalies, code, teams)
            ok, why = _late_goalie_confirmed(rec)
            d["goalies"] = why
            if not ok:
                problems.append(f"nhl_starting_goalies_unconfirmed ({code}{' ' + '@'.join(teams) if teams else ''}: {why})")
        details.append(d)
    res.metrics["late_news_details"] = details
    if problems:
        if override:
            res.warn("late_news override (explicit Blaine early-placement request: "
                     f"{str(early_placement_reason).strip()}): " + "; ".join(problems))
        else:
            for p in problems:
                res.fail(p)
    return res


# ============================================================================
# BP-87 (Grok Bot / Blaine, Dec 26 2026 3:08 PM PT, ask-aph7iq):
# Dyson Daniels 12+ rebounds NO busted 7 tickets, Naz Reid 25+ points NO busted 2,
# and Dyson Daniels 10+ rebounds YES (protected 500x/1000x) contradicted the
# 12+ rebounds NO on other same-slate tickets.
#   1. Default strategy: Protected YES star-floor (rank_legs_for_strategy).
#   2. NO legs: slate-wide cap of 1 ticket (max_tickets_per_no_leg = 1).
#   3. NBA rebounds / points NO legs only on a genuinely extreme tail.
#   4. Cross-ticket contradiction check across the same slate.
# All fail-closed. No network, no orders, no writes.
# ============================================================================

BP87_DEFAULT_COMBOS_JSONL = Path(__file__).resolve().parents[2] / "data" / "real_kalshi_combos.jsonl"

DEFAULT_STRATEGY_MODE = "protected_yes_star_floor"
STRATEGY_MODES = ("protected_yes_star_floor", "highest_probability", "input_order")
MAX_TICKETS_PER_NO_LEG_SLATE = 1  # BP-87: a NO leg is used on at most ONE ticket per slate

# BP-87 extreme-tail thresholds for NBA rebounds / points NO legs.
# The "N+" rung is the integer in the ticker suffix (KXNBAREB-...-ATLDDANIELS5-12 -> 12+),
# which equals line + 0.5 when the leg stores the half-point line (11.5).
# A KXNBAREB NO leg passes only if rung >= 16 AND side ask >= 0.92 AND model_p >= 0.92.
# A KXNBAPTS NO leg passes only if rung >= 35 AND side ask >= 0.92 AND model_p >= 0.92.
# So 12+ reb NO (Dyson Daniels) and 25+ pts NO (Naz Reid) are blocked; 16+ reb NO and
# 40+ pts NO pass only when priced and modeled at >= 92c / 0.92. *PROT variants count
# as the same series. Missing rung / ask / model_p fails closed.
BP87_EXTREME_TAIL_NO_MIN_RUNG = {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}
BP87_EXTREME_TAIL_NO_MIN_ASK = 0.92
BP87_EXTREME_TAIL_NO_MIN_MODEL_P = 0.92


def _bp87_in_pytest() -> bool:
    import os as _os
    return bool(_os.environ.get("PYTEST_CURRENT_TEST"))


def _bp87_strip_prot_ticker(ticker: Any) -> str:
    tk = str(ticker or "").upper()
    if "-" not in tk:
        s = tk
        return s[:-4] if s.endswith("PROT") and len(s) > 4 else s
    s, rest = tk.split("-", 1)
    if s.endswith("PROT") and len(s) > 4:
        s = s[:-4]
    return f"{s}-{rest}"


def _bp87_ticker_parts(leg: Mapping[str, Any]) -> list:
    return _bp87_strip_prot_ticker(leg_ticker(leg)).split("-")


def bp87_leg_game_code(leg: Mapping[str, Any]) -> Optional[str]:
    """Game code from the ticker/event ticker (date + teams, e.g. 26DEC26CHAATL).

    Preferred over the free-form 'game' field, which some receipts store without the
    date ('CHAATL')."""
    for name in ("ticker", "market_ticker", "event_ticker", "event"):
        v = leg.get(name)
        if isinstance(v, str) and v.upper().startswith("KX") and "-" in v:
            parts = v.upper().split("-")
            if len(parts) >= 2 and parts[1]:
                return parts[1]
    return game_key_of(leg)


def bp87_player_tokens(leg: Mapping[str, Any]) -> set:
    """Player identity tokens: the ticker player segment (e.g. ATLDDANIELS5) and the
    normalized player name. Two legs are the same player when the token sets intersect."""
    out = set()
    parts = _bp87_ticker_parts(leg)
    if len(parts) >= 4 and parts[2]:
        out.add("tk:" + _norm_player_token(parts[2]))
    for f in ("player", "player_name"):
        v = leg.get(f)
        if isinstance(v, str) and v.strip():
            out.add("nm:" + _norm_player_token(v))
    return {t for t in out if len(t) > 3}


def bp87_no_leg_identity(leg: Mapping[str, Any]) -> set:
    """Identity keys of a NO leg for the slate-wide reuse cap (PROT stripped)."""
    ids = set()
    tk = _bp87_strip_prot_ticker(leg_ticker(leg))
    if tk:
        ids.add("tk:" + tk)
    ck = canonical_player_market_key(leg)
    if ck:
        ids.add("canon:" + ck)
    return ids


def _bp87_prior_leg_items(prior_tickets: Optional[Iterable[Any]], prior_legs: Optional[Iterable[Any]] = None) -> list:
    items: list = []
    for p in (prior_legs or []):
        items.append(p)
    for pt in (prior_tickets or []):
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        if isinstance(pl, (list, tuple)):
            items.extend(pl)
    return items


def _bp87_as_leg(p: Any, default_side: Optional[str] = None) -> Optional[dict]:
    if isinstance(p, Mapping):
        return dict(p)
    s = str(p or "").strip()
    if not s:
        return None
    if "|" in s:
        tk, sd = s.rsplit("|", 1)
        return {"ticker": tk.strip(), "side": sd.strip().lower()}
    d = {"ticker": s}
    if default_side:
        d["side"] = default_side
    return d


def load_bp87_slate_tickets(
    *,
    slate_date: Optional[str] = None,
    legs: Optional[Sequence[Any]] = None,
    combos_path: Optional[Union[str, Path]] = None,
    extra_paths: Optional[Iterable[Union[str, Path]]] = None,
) -> list[dict]:
    """Placed same-slate tickets from the combos JSONL (all placed rows with legs,
    settled or not: a settled ticket still used its legs on this slate)."""
    dates: set = set()
    if slate_date:
        dates.add(str(slate_date).strip()[:10])
    else:
        for leg in legs or []:
            if isinstance(leg, Mapping):
                d = _slate_from_game_code(bp87_leg_game_code(leg))
                if d:
                    dates.add(d)
    paths = [Path(combos_path) if combos_path is not None else BP87_DEFAULT_COMBOS_JSONL]
    for p in extra_paths or []:
        if p is not None and Path(p) not in paths:
            paths.append(Path(p))
    out: list[dict] = []
    seen: set = set()
    for p in paths:
        if not p.exists():
            continue
        rows: list[dict] = []
        try:
            with p.open("r", encoding="utf-8") as fh:
                for raw in fh:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        row = json.loads(raw)
                    except Exception:
                        continue
                    if isinstance(row, Mapping):
                        rows.append(dict(row))
        except Exception:
            continue
        for row in rows:
            if not _is_placed_history_row(row):
                continue
            if dates and not (dates & history_row_slate_dates(row)):
                continue
            key = str(row.get("tag") or row.get("ticket_id") or "") or json.dumps(row, sort_keys=True, default=str)
            if key in seen:
                continue
            seen.add(key)
            out.append(row)
    return out


def resolve_bp87_prior_tickets(
    ticket: Optional[Mapping[str, Any]],
    legs: Sequence[Any],
    *,
    prior_wave_tickets: Optional[Iterable[Any]] = None,
    existing_tickets: Optional[Iterable[Any]] = None,
    prior_tickets: Optional[Iterable[Any]] = None,
    slate_date: Optional[str] = None,
    combos_path: Optional[Union[str, Path]] = None,
    wave_history_path: Optional[Union[str, Path]] = None,
    load_slate_history: Optional[bool] = None,
) -> tuple[list, bool]:
    """Prior tickets for the BP-87 slate-wide checks: caller-supplied prior/existing
    tickets plus same-slate placed rows from the combos JSONL.

    The JSONL is read by default in production. Under pytest it is read only when
    explicitly requested (load_slate_history=True or an explicit combos_path), so
    legacy unit tests stay isolated from the live ledger."""
    prior: list = list(prior_wave_tickets or [])
    prior += list(existing_tickets or [])
    prior += list(prior_tickets or [])
    if isinstance(ticket, Mapping):
        for f in ("existing_tickets", "prior_tickets"):
            v = ticket.get(f)
            if isinstance(v, (list, tuple)):
                prior += list(v)
    load = load_slate_history
    if load is None and isinstance(ticket, Mapping):
        load = ticket.get("load_slate_history")
    if load is None:
        load = (combos_path is not None) or (not _bp87_in_pytest())
    if load:
        sd = slate_date or (ticket.get("slate_date") if isinstance(ticket, Mapping) else None)
        extra = [wave_history_path] if wave_history_path is not None else []
        loaded = load_bp87_slate_tickets(slate_date=sd, legs=legs, combos_path=combos_path, extra_paths=extra)
        # Drop a history row that is this same ticket (same tag / ticket_id), e.g. a re-check
        # of an already-logged ticket, so it is not compared against itself.
        mine = set()
        if isinstance(ticket, Mapping):
            mine = {str(ticket.get(f)).strip() for f in ("tag", "ticket_id") if ticket.get(f)}
        for row in loaded:
            ids = {str(row.get(f)).strip() for f in ("tag", "ticket_id") if row.get(f)}
            if mine and (mine & ids):
                continue
            prior.append(row)
    # De-duplicate prior tickets logged/passed more than once (same tag/ticket_id).
    out: list = []
    seen: set = set()
    for pt in prior:
        key = None
        if isinstance(pt, Mapping):
            key = str(pt.get("tag") or pt.get("ticket_id") or "").strip() or None
        if key is not None:
            if key in seen:
                continue
            seen.add(key)
        out.append(pt)
    return out, bool(load)


def validate_no_leg_slate_reuse(
    legs: Sequence[Mapping[str, Any]],
    *,
    prior_tickets: Optional[Iterable[Any]] = None,
    prior_legs: Optional[Iterable[Any]] = None,
    max_tickets_per_no_leg: int = 1,  # BP-87 MAX_TICKETS_PER_NO_LEG_SLATE
) -> GateResult:
    """BP-87 rule 2: any NO leg may appear on at most 1 ticket per slate.

    Counts distinct prior tickets holding the same NO leg (PROT == non-PROT, matched
    by PROT-stripped ticker or canonical player|series|line|side). prior_legs entries
    each count as one prior use. YES legs are untouched (existing <= 2 cap applies)."""
    res = GateResult(stage="bp87_no_leg_slate_reuse")
    cap = max(1, int(max_tickets_per_no_leg))
    res.metrics["max_tickets_per_no_leg"] = cap
    prior_sets: list = []
    for pt in (prior_tickets or []):
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        if not isinstance(pl, (list, tuple)):
            continue
        ids: set = set()
        for x in pl:
            xl = _bp87_as_leg(x, default_side="no")
            if xl is None:
                continue
            sd = leg_side(xl)
            if sd and sd != "no":
                continue
            ids |= bp87_no_leg_identity(xl)
        prior_sets.append(ids)
    flat_sets: list = []
    for p in (prior_legs or []):
        xl = _bp87_as_leg(p, default_side="no")
        if xl is None:
            continue
        sd = leg_side(xl)
        if sd and sd != "no":
            continue
        flat_sets.append(bp87_no_leg_identity(xl))
    exposures: dict = {}
    seen_here: list = []
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping) or leg_side(leg) != "no":
            continue
        ids = bp87_no_leg_identity(leg)
        n_t = sum(1 for s in prior_sets if ids & s)
        n_f = sum(1 for s in flat_sets if ids & s)
        prior_n = max(n_t, n_f)
        if any(ids & s for s in seen_here):
            prior_n += 1
        seen_here.append(ids)
        total = prior_n + 1
        exposures[leg_key(leg)] = total
        if total > cap:
            res.fail(f"leg[{i}] {leg_ticker(leg)}: no_leg_reused_across_slate_tickets "
                     f"({leg_key(leg)}: on {total} tickets > max_tickets_per_no_leg={cap}; "
                     f"BP-87 slate-wide NO cap, PROT == non-PROT)")
    res.metrics["no_leg_slate_exposures"] = exposures
    res.metrics["bp87_prior_ticket_count"] = len(prior_sets)
    return res


def bp87_no_rung(leg: Mapping[str, Any]) -> Optional[float]:
    """The 'N+' rung of a player-prop leg: integer ticker suffix, else threshold,
    else line + 0.5 for a half-point line, else the line itself."""
    parts = _bp87_ticker_parts(leg)
    if len(parts) >= 4:
        v = _num(parts[-1])
        if v is not None:
            return v
    v = _num(leg.get("threshold"))
    if v is not None:
        return v
    v = _num(leg.get("line"))
    if v is None:
        v = _num(leg.get("strike"))
    if v is None:
        return None
    if abs(v - round(v) - 0.5) < 1e-9 or abs(v - round(v) + 0.5) < 1e-9:
        return v + 0.5
    return v


def validate_bp87_extreme_tail_no(legs: Sequence[Mapping[str, Any]]) -> GateResult:
    """BP-87 rule 3: NBA rebounds / points NO legs only on a genuinely extreme tail."""
    res = GateResult(stage="bp87_extreme_tail_no")
    checked = []
    for i, leg in enumerate(legs):
        if not isinstance(leg, Mapping) or leg_side(leg) != "no":
            continue
        base = _base_series(leg)
        if not base and leg_ticker(leg):
            base = _bp87_strip_prot_ticker(leg_ticker(leg)).split("-")[0]
        min_rung = BP87_EXTREME_TAIL_NO_MIN_RUNG.get(base)
        if min_rung is None:
            continue
        tag = f"leg[{i}] {leg_ticker(leg) or '?'}"
        rung = bp87_no_rung(leg)
        ask = leg_side_ask(leg)
        mp = leg_model_p(leg)
        checked.append({"ticker": leg_ticker(leg), "series": base, "rung": rung, "side_ask": ask, "model_p": mp})
        probs = []
        if rung is None:
            probs.append("rung unknown")
        elif rung + EPS < min_rung:
            probs.append(f"rung {rung:g}+ < {min_rung:g}+")
        if ask is None:
            probs.append("side ask missing")
        elif ask + EPS < BP87_EXTREME_TAIL_NO_MIN_ASK:
            probs.append(f"side_ask {ask:.4f} < {BP87_EXTREME_TAIL_NO_MIN_ASK:.2f}")
        if mp is None:
            probs.append("model_p missing")
        elif mp + EPS < BP87_EXTREME_TAIL_NO_MIN_MODEL_P:
            probs.append(f"model_p {mp:.4f} < {BP87_EXTREME_TAIL_NO_MIN_MODEL_P:.2f}")
        if probs:
            res.fail(f"{tag}: bp87_no_not_extreme_tail ({base} NO on rebounders/scorers blocked unless "
                     f"extreme tail: {'; '.join(probs)})")
    res.metrics["bp87_extreme_tail_no_checked"] = checked
    return res


def _bp87_contract_key(leg: Mapping[str, Any]) -> Optional[tuple]:
    game = bp87_leg_game_code(leg)
    players = bp87_player_tokens(leg)
    base = _base_series(leg)
    if not base:
        base = _bp87_strip_prot_ticker(leg_ticker(leg)).split("-")[0]
    if not game or not players or not base:
        return None
    return game, players, base


def _bp87_same_contract_family(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    ka, kb = _bp87_contract_key(a), _bp87_contract_key(b)
    if ka is None or kb is None:
        # fall back to the PROT-stripped ticker when identity is incomplete
        ta, tb = _bp87_strip_prot_ticker(leg_ticker(a)), _bp87_strip_prot_ticker(leg_ticker(b))
        return bool(ta) and ta == tb
    ga, pa, ba = ka
    gb, pb, bb = kb
    if ba != bb:
        return False
    if not (pa & pb):
        return False
    if ga == gb:
        return True
    # tolerate a missing date prefix on one side (CHAATL vs 26DEC26CHAATL)
    return ga.endswith(gb) or gb.endswith(ga)


def validate_cross_ticket_contradictions(
    legs: Sequence[Mapping[str, Any]],
    *,
    prior_tickets: Optional[Iterable[Any]] = None,
    prior_legs: Optional[Iterable[Any]] = None,
) -> GateResult:
    """BP-87 rule 4: refuse a leg that takes the opposite side of a leg already on
    another same-slate ticket (or on this ticket) for the same game + player + stat
    series (PROT stripped). E.g. existing KXNBAREBPROT-...-ATLDDANIELS5-10 YES vs
    candidate KXNBAREB-...-ATLDDANIELS5-12 NO."""
    res = GateResult(stage="bp87_cross_ticket_contradictions")
    prior: list = []  # (label, leg)
    for j, pt in enumerate(prior_tickets or []):
        pl = pt.get("legs") if isinstance(pt, Mapping) else pt
        label = (pt.get("tag") or pt.get("ticket_id")) if isinstance(pt, Mapping) else None
        label = label or f"prior_tickets[{j}]"
        if isinstance(pl, (list, tuple)):
            for x in pl:
                xl = _bp87_as_leg(x)
                if xl is not None:
                    prior.append((str(label), xl))
    for x in (prior_legs or []):
        xl = _bp87_as_leg(x)
        if xl is not None and leg_side(xl) in ("yes", "no"):
            prior.append(("prior_legs", xl))
    hits = []
    cand = [l for l in legs if isinstance(l, Mapping)]
    for i, leg in enumerate(cand):
        side = leg_side(leg)
        if side not in ("yes", "no"):
            continue
        opp = "no" if side == "yes" else "yes"
        for label, pl in prior:
            if leg_side(pl) != opp:
                continue
            if _bp87_same_contract_family(leg, pl):
                hits.append(f"leg[{i}] {leg_ticker(leg)} {side.upper()} contradicts {leg_ticker(pl)} "
                            f"{opp.upper()} on {label}")
        for k, other in enumerate(cand[:i]):
            if leg_side(other) == opp and _bp87_same_contract_family(leg, other):
                hits.append(f"leg[{i}] {leg_ticker(leg)} {side.upper()} contradicts {leg_ticker(other)} "
                            f"{opp.upper()} on this ticket")
    res.metrics["bp87_cross_ticket_contradictions"] = hits
    res.metrics["bp87_contradiction_prior_legs"] = len(prior)
    for h in hits:
        res.fail(f"cross_ticket_contradiction ({h})")
    return res


def _bp87_leg_prob(leg: Mapping[str, Any]) -> float:
    for v in (leg_p_cal(leg), leg_model_p(leg)):
        if v is not None:
            return v
    return -1.0


def strategy_leg_class(leg: Mapping[str, Any]) -> tuple:
    """(class_rank, label) for the default Protected YES star-floor strategy:
    0 = *PROT YES, 1 = other YES, 2 = NO."""
    side = leg_side(leg)
    if side == "yes":
        if leg_is_prot(leg) == "PROT":
            return 0, "prot_yes"
        return 1, "yes"
    return 2, "no"


def rank_legs_for_strategy(
    legs: Sequence[Any],
    *,
    strategy_mode: str = DEFAULT_STRATEGY_MODE,
    prefer_protected_yes_star_floors: bool = True,
) -> list:
    """BP-87 rule 1: order candidate legs for ticket building.

    Default strategy_mode 'protected_yes_star_floor' (prefer_protected_yes_star_floors=True):
    *PROT YES star-floor legs first, then other YES legs, then NO ceiling legs; within
    each class by highest calibrated hit probability (p_cal, else model_p).
    Opt-in modes: 'highest_probability' (probability only, side-neutral) and
    'input_order' (unchanged). prefer_protected_yes_star_floors=False falls back to
    'highest_probability'. Stable for ties."""
    mode = str(strategy_mode or DEFAULT_STRATEGY_MODE).strip().lower()
    if mode not in STRATEGY_MODES:
        raise ValueError(f"unknown strategy_mode {strategy_mode!r}; expected one of {STRATEGY_MODES}")
    if not prefer_protected_yes_star_floors and mode == DEFAULT_STRATEGY_MODE:
        mode = "highest_probability"
    items = list(legs)
    if mode == "input_order":
        return items
    if mode == "highest_probability":
        return sorted(items, key=lambda l: -_bp87_leg_prob(l) if isinstance(l, Mapping) else 1.0)
    return sorted(items, key=lambda l: (strategy_leg_class(l)[0], -_bp87_leg_prob(l))
                  if isinstance(l, Mapping) else (3, 0.0))


def select_legs_for_strategy(
    pool: Sequence[Any],
    n_legs: int,
    *,
    strategy_mode: str = DEFAULT_STRATEGY_MODE,
    prefer_protected_yes_star_floors: bool = True,
) -> list:
    """Take the first n_legs of the strategy ranking (does not itself gate legs)."""
    return rank_legs_for_strategy(pool, strategy_mode=strategy_mode,
                                  prefer_protected_yes_star_floors=prefer_protected_yes_star_floors)[:max(0, int(n_legs))]


# ============================================================================
# PFC-2 (Grok Bot Dec 26 2026 5:38 PM PT, ask-q3dghb): 4-pillar pre-bet audit +
# immutable receipt. Thin wrappers only: the rules and the receipt schema live in
# research/preflight/prebet_audit.py (single source of truth, shared with
# research/preflight/preflight.py `audit` mode). Nothing above changes: existing
# validators, verdicts and signatures are untouched, and the audit never blocks
# or delays placement.
# ============================================================================

def _pfc2_audit_module():
    try:
        from research.preflight import prebet_audit as _pa
    except ImportError:
        import importlib.util as _ilu
        _p = Path(__file__).resolve().parents[1] / "preflight" / "prebet_audit.py"
        _spec = _ilu.spec_from_file_location("prebet_audit", _p)
        _pa = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_pa)
    return _pa


def audit_ticket_prebet(ticket: Mapping[str, Any], **kwargs: Any) -> dict:
    """4-pillar pre-bet audit (standing rules, probability/sharp consensus,
    availability/context timestamps, microstructure/portfolio). Returns the receipt
    dict; pass write=True to save the immutable snapshot + hash-chained log.
    Audit only: never changes validate_pregame_ticket verdicts."""
    return _pfc2_audit_module().audit_ticket(ticket, **kwargs)


def write_prebet_receipt(receipt: Mapping[str, Any], receipt_dir: Optional[Union[str, Path]] = None) -> dict:
    """Write-once, content-addressed (SHA-256), chmod-444 snapshot + append-only chained log."""
    return _pfc2_audit_module().write_receipt(receipt, receipt_dir)


def verify_prebet_receipt(path: Union[str, Path]) -> dict:
    """Recompute a snapshot's SHA-256 and report tampering / write permissions."""
    return _pfc2_audit_module().verify_receipt(path)

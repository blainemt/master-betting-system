"""Shared read-only helpers for the Nov 11, 2026 model-audit suite.

Never writes under data/. Never places bets. Never starts services.
"""
from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
REPO = ROOT
DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent
RESULTS = OUT / "results"
PT = ZoneInfo("America/Los_Angeles")

PAPER_TRIAL = DATA / "paper_trial_2026-11-06_to_2026-12-05"
REAL_BETS = DATA / "real_bets"
PREDICTIONS = DATA / "predictions"
DABBLE_SLIPS = ROOT / "research" / "dabble_tracking" / "slips"
LOCKED_PANEL = (
    ROOT / "research" / "grok_work" / "minutes_gap_shrink_2026-11-10"
    / "panel_nov10_frozen.jsonl.gz"
)


def parse_dt(ts: Any) -> Optional[datetime]:
    if ts is None or ts == "":
        return None
    s = str(ts).strip()
    if not s or s.lower() in {"none", "null"}:
        return None
    s = s.replace("Z", "+00:00")
    # "2026-11-10 16:00:00-08:00" already iso; "2026-11-10T16:00:00-08:00" too
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(s[:19], fmt)
                break
            except ValueError:
                dt = None
        if dt is None:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def as_utc(ts: Any) -> Optional[datetime]:
    dt = parse_dt(ts)
    return dt.astimezone(timezone.utc) if dt else None


def as_pt(ts: Any) -> Optional[datetime]:
    dt = parse_dt(ts)
    return dt.astimezone(PT) if dt else None


def iso(ts: Any) -> Optional[str]:
    dt = as_utc(ts)
    return dt.isoformat() if dt else None


def ro_connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def master() -> sqlite3.Connection:
    return ro_connect(DATA / "master.db")


def snapshots() -> sqlite3.Connection:
    return ro_connect(DATA / "snapshots.db")


def game_lines() -> sqlite3.Connection:
    return ro_connect(DATA / "game_lines.db")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text())


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=_json_default) + "\n")


def _json_default(o: Any) -> Any:
    if isinstance(o, datetime):
        return o.isoformat()
    if hasattr(o, "__dataclass_fields__"):
        return asdict(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(type(o))


def kalshi_taker_fee(price: float, contracts: float = 1.0) -> float:
    """Kalshi taker fee, July 7 2026 schedule, per research/harness/finance.py.

    Fee = 0.07 * contracts * p * (1-p), then total cost rounded up to 0.0001.
    For a one-contract paper EV we use the same rule.
    """
    if price is None or not (0 < float(price) < 1) or contracts <= 0:
        return 0.0
    from decimal import Decimal, ROUND_CEILING

    p = Decimal(str(price))
    n = Decimal(str(contracts))
    fee = Decimal("0.07") * n * p * (1 - p)
    total = (n * p + fee).quantize(Decimal("0.0001"), rounding=ROUND_CEILING)
    return float(total - n * p)


def all_in_cost(price: float, contracts: float = 1.0, fee: Optional[float] = None) -> float:
    p = float(price)
    n = float(contracts)
    f = kalshi_taker_fee(p, n) if fee is None else float(fee)
    return n * p + f


def ev_per_dollar(p_hit: float, cost: float, payout: float = 1.0) -> Optional[float]:
    """Expected net per $1 risked: p * (payout/cost) - 1. payout is gross return on a win."""
    if p_hit is None or cost is None or cost <= 0 or payout is None:
        return None
    return float(p_hit) * (float(payout) / float(cost)) - 1.0


def no_vig_two_sided(ask_yes: Optional[float], ask_no: Optional[float]) -> Optional[float]:
    """Proportional devig of two Kalshi-style asks (implied probabilities)."""
    try:
        a = float(ask_yes)
        b = float(ask_no)
    except (TypeError, ValueError):
        return None
    if a <= 0 or b <= 0 or a + b <= 0:
        return None
    return a / (a + b)


def clamp_p(p: Any) -> Optional[float]:
    try:
        x = float(p)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    if x < 0 or x > 1:
        return None
    return x


def log_loss(p: float, y: int) -> float:
    p = min(max(float(p), 1e-12), 1 - 1e-12)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


@dataclass
class Finding:
    check: str
    severity: str  # leak | warning | info | clean
    dataset: str
    title: str
    n: int = 0
    n_checked: int = 0
    detail: str = ""
    examples: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def event_starts(con: Optional[sqlite3.Connection] = None) -> dict[str, datetime]:
    """event_id -> start_utc from events and pick_log (first non-null)."""
    own = con is None
    if own:
        con = master()
    out: dict[str, datetime] = {}
    try:
        for r in con.execute("SELECT event_id, start_utc FROM events WHERE start_utc IS NOT NULL"):
            dt = as_utc(r["start_utc"])
            if r["event_id"] is not None and dt:
                out[str(r["event_id"])] = dt
        for r in con.execute(
            "SELECT event_id, start_utc FROM pick_log "
            "WHERE event_id IS NOT NULL AND start_utc IS NOT NULL"
        ):
            if str(r["event_id"]) in out:
                continue
            dt = as_utc(r["start_utc"])
            if dt:
                out[str(r["event_id"])] = dt
    finally:
        if own:
            con.close()
    return out


# Observed Nov 10 RFQ fill / posted ratios by stack length (research, not a quote).
# Used only to illustrate how posted/illustrative combo EV changes under realistic execution.
RFQ_FILL_FRAC_BY_LEGS = (
    (10, 0.95),   # short tickets filled near posted (e.g. 99.5x ~ posted)
    (14, 0.85),
    (18, 0.63),   # tonight's 18-leg stacks filled at ~61-64% of posted
    (22, 0.25),
    (28, 0.14),   # 28-30 legs at 11-16% of posted
    (36, 0.05),   # 36-leg stack at 5% of posted
)


def estimated_rfq_fill_frac(n_legs: int) -> float:
    prev_n, prev_f = 1, 1.0
    for n, f in RFQ_FILL_FRAC_BY_LEGS:
        if n_legs <= n:
            # linear in leg count between knots
            if n == prev_n:
                return f
            t = (n_legs - prev_n) / (n - prev_n)
            return prev_f + t * (f - prev_f)
        prev_n, prev_f = n, f
    return RFQ_FILL_FRAC_BY_LEGS[-1][1]

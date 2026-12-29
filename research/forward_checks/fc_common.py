"""Shared helpers for forward_checks trackers.

Kalshi access is public GET only (no auth, no orders). Never writes to live
DBs or scans data/.

NO-leg price convention (same rule as research/strategy_lab/exp157_floor_tier_score_v2.ask_of,
documented in IDEA212_ASK_SIDE_AUDIT_2026-12-03.md):

  1. Use side_ask when present. That is the place-time ask of the bought side.
  2. Else if side == no: 1 - bid_at_place, because ask_at_place / bid_at_place
     on current receipts hold the YES quote even on NO legs. Buying NO at
     place time costs 1 - yes_bid. Fall back to the pool-time side-correct
     fields ask / live_ask.
  3. Else (YES): ask_at_place, then live_ask, then ask.

Never use raw ask_at_place as the NO-leg ask. On Dec 3 receipts it is the
YES price (e.g. a 0.88 NO ask is stored as ask_at_place=0.14).
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PT = ZoneInfo("America/Los_Angeles")
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
SETTLED_STATUS = {"finalized", "settled", "determined"}
SETTLED_RESULT = {"yes", "no"}


def now_pt() -> datetime:
    return datetime.now(PT)


def now_pt_iso() -> str:
    return now_pt().isoformat(timespec="seconds")


def fnum(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def ask_of(leg) -> float | None:
    """Quote-time ask of the bought side. See module docstring."""
    sa = fnum(leg.get("side_ask"))
    if sa is not None:
        return sa
    side = str(leg.get("side") or "yes").lower()
    if side == "no":
        bp = fnum(leg.get("bid_at_place"), leg.get("yes_bid_at_place"))
        if bp is not None:
            return 1.0 - bp
        return fnum(leg.get("ask"), leg.get("live_ask"), leg.get("no_ask"))
    return fnum(leg.get("ask_at_place"), leg.get("live_ask"), leg.get("ask"),
                leg.get("yes_ask"), leg.get("yes_ask_at_place"))


def ask_source_of(leg) -> str:
    """Which field supplied ask_of, for the audit trail."""
    if fnum(leg.get("side_ask")) is not None:
        return "side_ask"
    side = str(leg.get("side") or "yes").lower()
    if side == "no":
        if fnum(leg.get("bid_at_place"), leg.get("yes_bid_at_place")) is not None:
            if fnum(leg.get("bid_at_place")) is not None:
                return "1-bid_at_place"
            return "1-yes_bid_at_place"
        if fnum(leg.get("ask")) is not None:
            return "ask"
        if fnum(leg.get("live_ask")) is not None:
            return "live_ask"
        return "unresolved"
    if fnum(leg.get("ask_at_place")) is not None:
        return "ask_at_place"
    if fnum(leg.get("live_ask")) is not None:
        return "live_ask"
    if fnum(leg.get("ask")) is not None:
        return "ask"
    return "unresolved"


def ask_resolution_note(leg, resolved: float | None, source: str) -> str:
    side = str(leg.get("side") or "").lower()
    raw = fnum(leg.get("ask_at_place"))
    yes_ask = fnum(leg.get("yes_ask_at_place"))
    yes_bid = fnum(leg.get("yes_bid_at_place"), leg.get("bid_at_place"))
    implied = (1.0 - yes_bid) if (side == "no" and yes_bid is not None) else None
    live = fnum(leg.get("live_ask"), leg.get("ask"))
    parts = [f"NO-leg convention used {source}={resolved}."]
    if side == "no":
        parts.append(
            f"ask_at_place={raw} is the YES quote (yes_ask_at_place={yes_ask}); "
            f"do not grade against it."
        )
        if implied is not None:
            parts.append(f"1-yes_bid_at_place={implied:.4g}.")
        if live is not None:
            parts.append(f"live_ask/ask={live}.")
    else:
        parts.append(f"YES leg: ask_at_place={raw}, live_ask={live}.")
    return " ".join(parts)


def cbb_kind(leg) -> str:
    market = str(leg.get("market") or leg.get("ticker") or "").upper()
    side = str(leg.get("side") or "").upper()
    if "SPREAD" in market:
        family = "SPREAD"
    elif "TOTAL" in market:
        family = "TOTAL"
    elif "ML" in market or market.endswith("GAME") or "NCAAMBGAME" in market:
        family = "ML"
    else:
        family = "OTHER"
    return f"{family} {side}".strip()


def is_cbb(leg) -> bool:
    sport = str(leg.get("sport") or "").lower()
    market = str(leg.get("market") or "")
    ticker = str(leg.get("ticker") or "")
    return sport == "cbb" or "NCAAMB" in market or "KXNCAAMB" in ticker


def is_nhl_points(leg) -> bool:
    sport = str(leg.get("sport") or "").lower()
    market = str(leg.get("market") or "")
    ticker = str(leg.get("ticker") or "")
    return sport == "nhl" or "KXNHLPTS" in ticker or market == "KXNHLPTS"


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl_atomic(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def append_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


def public_market(ticker: str) -> dict:
    """GET one market. Public, unauthenticated, read-only."""
    url = f"{KALSHI}/markets/{ticker}"
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(
                url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                d = json.load(resp)
            return d.get("market") or d
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"market fetch failed for {ticker}: {last}")


def grade_row(row: dict, market: dict, now: str | None = None) -> dict:
    """Fill result/hit on a copy when the market has settled yes/no. Leave pending alone."""
    out = dict(row)
    status = str(market.get("status") or "")
    result = str(market.get("result") or "").lower()
    out["market_status"] = status or out.get("market_status")
    if result in SETTLED_RESULT and status in SETTLED_STATUS:
        if out.get("result") in SETTLED_RESULT:
            return out  # already graded; do not rewrite
        side = str(out.get("side") or "").lower()
        out["result"] = result
        out["hit"] = int(result == side)
        out["settled_time"] = market.get("settlement_ts") or market.get("close_time")
        out["graded_at_pt"] = now or now_pt_iso()
        out["market_status"] = status
    elif result in {"void", "invalidated", "cancelled", "canceled"} or status in {
        "void", "invalidated", "cancelled", "canceled",
    }:
        if out.get("result") not in SETTLED_RESULT:
            out["result"] = result or status
            out["hit"] = None
            out["settled_time"] = market.get("settlement_ts") or market.get("close_time")
            out["graded_at_pt"] = now or now_pt_iso()
            out["void"] = True
    return out


def jeffreys(k, n, alpha=0.05):
    """Beta(0.5, 0.5) two-sided interval. k may be fractional (game-level)."""
    if n is None or n <= 0:
        return None, None
    from scipy.stats import beta
    lo = float(beta.ppf(alpha / 2, k + 0.5, n - k + 0.5))
    hi = float(beta.ppf(1 - alpha / 2, k + 0.5, n - k + 0.5))
    return lo, hi


def wilson(k, n, z=1.96):
    if n is None or n <= 0:
        return None, None
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / den
    half = z * ((p * (1.0 - p) + z * z / (4.0 * n)) / n) ** 0.5 / den
    return center - half, center + half


def summarize(rows: list[dict], label: str) -> dict:
    """Per-kind (or overall) hit rate vs resolved ask. Graded rows only (hit 0/1)."""
    graded = [r for r in rows if r.get("hit") in (0, 1)]
    pending = [r for r in rows if r.get("hit") not in (0, 1) and not r.get("void")]
    voided = [r for r in rows if r.get("void")]
    n = len(graded)
    games = sorted({str(r.get("game") or r.get("ticker")) for r in graded})
    n_games = len(games)
    if n == 0:
        return {
            "kind": label,
            "n": 0,
            "n_pending": len(pending),
            "n_void": len(voided),
            "games": 0,
            "hits": 0,
            "hit_rate": None,
            "mean_ask": None,
            "gap": None,
            "wilson_95": None,
            "jeffreys_95": None,
            "cons_gap_lo": None,
            "cons_gap_hi": None,
            "small": True,
            "note": "no settled legs yet",
        }
    hits = sum(int(r["hit"]) for r in graded)
    asks = [float(r["ask"]) for r in graded]
    mean_ask = sum(asks) / n
    hit_rate = hits / n
    gap = hit_rate - mean_ask
    wlo, whi = wilson(hits, n)
    jlo, jhi = jeffreys(hits, n)
    # Conservative gap: Jeffreys on game-level hit share minus mean ask
    # (same idea as research/forward_tracker/grader.py).
    by = {}
    for r in graded:
        by.setdefault(str(r.get("game") or r.get("ticker")), []).append(r)
    game_hits = sum(sum(int(x["hit"]) for x in g) / len(g) for g in by.values())
    glo, ghi = jeffreys(game_hits, n_games)
    small = n < 30 or n_games < 10
    return {
        "kind": label,
        "n": n,
        "n_pending": len(pending),
        "n_void": len(voided),
        "games": n_games,
        "hits": hits,
        "hit_rate": round(hit_rate, 6),
        "mean_ask": round(mean_ask, 6),
        "gap": round(gap, 6),
        "wilson_95": [round(wlo, 6), round(whi, 6)],
        "jeffreys_95": [round(jlo, 6), round(jhi, 6)],
        "cons_gap_lo": round(glo - mean_ask, 6),
        "cons_gap_hi": round(ghi - mean_ask, 6),
        "small": small,
        "note": (
            "SMALL: n<30 or games<10; do not treat CBB legs as trusted at the ask "
            "until n>=200 ask-matched graded legs. Gap CI is game-clustered Jeffreys "
            "minus mean ask; Wilson/Jeffreys are leg-level hit-rate intervals."
            if small
            else "Gap CI is game-clustered Jeffreys minus mean ask."
        ),
    }


def fmt_summary(s: dict) -> str:
    if s["n"] == 0:
        return (
            f"{s['kind']}: graded 0, pending {s['n_pending']}"
            + (f", void {s['n_void']}" if s["n_void"] else "")
            + " (no hit-rate yet)"
        )
    wr = s["wilson_95"]
    return (
        f"{s['kind']}: graded {s['n']}/{s['n'] + s['n_pending']} "
        f"({s['games']} games), hit {s['hit_rate']:.3f} vs mean ask {s['mean_ask']:.3f}, "
        f"gap {s['gap']:+.3f}, Wilson 95% [{wr[0]:.3f}, {wr[1]:.3f}], "
        f"cons. gap [{s['cons_gap_lo']:+.3f}, {s['cons_gap_hi']:+.3f}]"
        + (" SMALL" if s["small"] else "")
    )

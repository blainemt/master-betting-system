#!/usr/bin/env python3
"""Load real Kalshi ticket legs from jsonl + receipt files, joined to stored model p.

This is the PLACER_LEGS_TABLE / Exp 66 join: data/real_kalshi_combos.jsonl
points at legs_file or receipt files; where those are missing, also read
data/real_bets/*_legs.json receipts that can be tied to a placed ticket.
Model p is the first numeric in (0, 1) of model_p > p > model > model_live.
Price is ask.fillna(price).fillna(ask_now), with ask = first of entry_ask,
live_ask, ask, yes_ask (not used on NO), ask_drafted.

Outcomes come from a stored result on the leg, then on-disk market-result
caches. This module does not place, amend, or cancel anything, and it does
not invent legs or probabilities.

Ticket-leg is the unit (a ticker on two tickets counts twice), matching
Exp 66 / pass 4. The daily reliability table may dedupe after this.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ROOT = Path(__file__).resolve().parents[1]
JSONL = ROOT / "data" / "real_kalshi_combos.jsonl"
REAL_BETS = ROOT / "data" / "real_bets"
RECEIPT_RESULTS = ROOT / "data" / "iteration" / "real_receipt_results_2026-11-05.json"
CACHE_OUT = ROOT / "research" / "calibration" / "market_results_cache.json"
SL_CACHE = ROOT / "research" / "strategy_lab" / "cache" / "kalshi_markets.json"
GRADED_LEGS = ROOT / "research" / "strategy_lab" / "real_legs_graded.json"
MAX_LAG_DAYS = 3
BOOT_SEED = 4
BOOT_B = 2000

LEAG = [
    ("KXNCAAMB", "cbb"),
    ("KXNCAAWB", "cbbw"),
    ("KXNCAAF", "cfb"),
    ("KXNBA", "nba"),
    ("KXNHL", "nhl"),
    ("KXNFL", "nfl"),
    ("KXMLB", "mlb"),
]
MON = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}
P_KEYS = ("model_p", "p", "model", "model_live")
ASK_KEYS = ("entry_ask", "live_ask", "ask", "yes_ask", "ask_drafted")
PATH_FIELDS = ("legs_file", "receipt", "legs_path", "receipt_path")


def num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if 1 < x <= 100:
        x /= 100
    return x if 0 < x < 1 else None


def first(row, keys, side=None):
    for key in keys:
        if key == "yes_ask" and str(side or "").lower() == "no":
            continue
        x = num(row.get(key) if isinstance(row, dict) else None)
        if x is not None:
            return x
    return None


def parse_dt(value):
    if not value:
        return None
    s = str(value).strip().replace("Z", "+00:00")
    if " " in s and "T" not in s:
        s = s.replace(" ", "T", 1)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT)


def parse_date(value):
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    dt = parse_dt(value)
    if dt:
        return dt.date()
    s = str(value)[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def sport_of(ticker):
    t = ticker or ""
    return next((league for prefix, league in LEAG if t.startswith(prefix)), "other")


def game_of(ticker):
    parts = (ticker or "").split("-")
    return parts[1] if len(parts) > 1 else (ticker or "unknown")


def game_day(ticker):
    parts = (ticker or "").split("-")
    m = re.search(r"26(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d\d)", parts[1] if len(parts) > 1 else ticker or "")
    if not m:
        return None
    return f"2026-{MON[m.group(1)]}-{m.group(2)}"


def load_legs_payload(path: Path):
    raw = json.loads(path.read_text())
    if isinstance(raw, list):
        return [row for row in raw if isinstance(row, dict)], {}
    meta = raw if isinstance(raw, dict) else {}
    legs = meta.get("legs")
    if legs is None:
        legs = raw
    if isinstance(legs, dict):
        legs = list(legs.values())
    return [row for row in (legs or []) if isinstance(row, dict)], meta


def resolve_repo_path(value, root=ROOT):
    if not value:
        return None
    p = Path(str(value))
    if not p.is_absolute():
        p = root / p
    return p if p.exists() else None


def _combo_ids(row):
    ids = set()
    for key in ("market_ticker", "ticker", "mve"):
        if row.get(key):
            ids.add(str(row[key]))
    return ids


def _index_jsonl(rows):
    by_ticker = defaultdict(list)
    for row in rows:
        for tid in _combo_ids(row):
            by_ticker[tid].append(row)
    return by_ticker


def load_jsonl(path=None):
    path = Path(path) if path else JSONL
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _ticket_placed(ticket, meta=None):
    sources = [ticket]
    if meta:
        sources.append(meta)
    for src in sources:
        for key in (
            "placed_at", "placed_pt", "fill_pt", "ts_pt", "fill_time_utc",
            "fill_ts_utc", "executed_ts", "date",
        ):
            dt = parse_dt(src.get(key))
            if dt:
                return dt
    return None


def _leg_result(leg, side, results):
    """Return hit (0/1) or None. Never invents a grade."""
    if not isinstance(leg, dict):
        return None
    raw = leg.get("result")
    if raw in ("yes", "no"):
        return int(raw == side)
    if raw in ("win", "loss"):
        return int(raw == "win")
    outcome = leg.get("outcome")
    if outcome in ("hit", "miss"):
        return int(outcome == "hit")
    if outcome in ("win", "loss"):
        return int(outcome == "win")
    ticker = leg.get("ticker") or leg.get("kalshi_ticker") or leg.get("market_ticker") or ""
    market = results.get(ticker) or {}
    res = market.get("result") if isinstance(market, dict) else None
    if res in ("yes", "no"):
        return int(res == side)
    return None


def load_result_caches(extra_paths=None, root=ROOT):
    """Union ticker -> {result, status} from on-disk caches. First result wins."""
    out = {}
    candidates = [
        root / "research" / "calibration" / "market_results_cache.json",
        root / "research" / "strategy_lab" / "cache" / "kalshi_markets.json",
        Path("/workspace/scratch/blindspots_2026-12-01/p4/exp66_cache/markets.json"),
        Path("/workspace/scratch/blindspots_2026-12-01/p4/cache/kalshi_markets.json"),
    ]
    if extra_paths:
        candidates = list(extra_paths) + candidates
    for path in candidates:
        if not path or not Path(path).exists():
            continue
        try:
            raw = json.loads(Path(path).read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        for ticker, rec in raw.items():
            if ticker in out:
                continue
            if isinstance(rec, dict) and rec.get("result") in ("yes", "no", "scalar"):
                out[ticker] = {"result": rec["result"], "status": rec.get("status")}
    graded = root / "research" / "strategy_lab" / "real_legs_graded.json"
    if graded.exists():
        try:
            rows = json.loads(graded.read_text())
        except (OSError, json.JSONDecodeError):
            rows = []
        if isinstance(rows, list):
            for row in rows:
                if not isinstance(row, dict):
                    continue
                ticker = row.get("ticker")
                if not ticker or ticker in out:
                    continue
                hit = row.get("hit")
                side = str(row.get("side") or "yes").lower()
                if hit not in (0, 1) or side not in ("yes", "no"):
                    continue
                if side == "yes":
                    out[ticker] = {"result": "yes" if hit == 1 else "no", "status": "from_graded_legs"}
                else:
                    out[ticker] = {"result": "no" if hit == 1 else "yes", "status": "from_graded_legs"}
    return out


def write_market_results_cache(cache, path=None):
    path = Path(path) if path else CACHE_OUT
    path.parent.mkdir(parents=True, exist_ok=True)
    compact = {t: {"result": r.get("result"), "status": r.get("status")} for t, r in sorted(cache.items())}
    path.write_text(json.dumps(compact, indent=0, sort_keys=True) + "\n")
    return path


def _receipt_results_index(path=None):
    path = Path(path) if path else RECEIPT_RESULTS
    if not path.exists():
        return {}
    doc = json.loads(path.read_text())
    out = {}
    for ticket in doc.get("results") or []:
        tickers = set()
        for leg in ticket.get("legs") or []:
            if isinstance(leg, dict) and leg.get("ticker"):
                tickers.add(leg["ticker"])
        if tickers:
            out[frozenset(tickers)] = ticket
    return out


def _placed_unref_legs_files(jsonl_rows, root=ROOT, already=None):
    """*_legs.json receipts that jsonl does not already point at, if placed."""
    already = {Path(p).resolve() for p in (already or set())}
    receipt_idx = _receipt_results_index(root / "data" / "iteration" / "real_receipt_results_2026-11-05.json")
    found = []
    bets = root / "data" / "real_bets"
    if not bets.exists():
        return found
    for path in sorted(bets.glob("*_legs.json")):
        if path.resolve() in already:
            continue
        legs, meta = load_legs_payload(path)
        if not legs:
            continue
        sibling = path.with_name(path.name.replace("_legs.json", "_receipt.json"))
        placed = bool(meta.get("order_id") or meta.get("placed_at") or meta.get("placed_pt") or meta.get("rfq_id") or meta.get("fill_time_utc"))
        if sibling.exists():
            placed = True
        tickers = frozenset(
            t for t in ((leg.get("ticker") or leg.get("kalshi_ticker") or leg.get("market_ticker")) for leg in legs) if t
        )
        receipt_ticket = receipt_idx.get(tickers) if tickers else None
        if receipt_ticket:
            placed = True
        if not placed:
            continue
        found.append((path, legs, meta, receipt_ticket))
    return found


def _ticket_sources(jsonl_rows, root=ROOT):
    """Yield (ticket_id, ticket_row, legs, meta, path_or_label) without inventing legs."""
    seen_files = set()
    seen_inline = set()

    def take_file(path, ticket):
        resolved = path.resolve()
        if resolved in seen_files:
            return None
        seen_files.add(resolved)
        legs, meta = load_legs_payload(path)
        return path, legs, meta, ticket

    for row in jsonl_rows:
        used_file = False
        for key in PATH_FIELDS:
            path = resolve_repo_path(row.get(key), root=root)
            if path is None:
                continue
            taken = take_file(path, row)
            if taken:
                yield taken
                used_file = True
        inline = row.get("legs")
        if isinstance(inline, list) and any(isinstance(x, dict) for x in inline) and not used_file:
            key = tuple(sorted(_combo_ids(row))) or ("inline", id(row))
            if key in seen_inline:
                continue
            seen_inline.add(key)
            legs = [x for x in inline if isinstance(x, dict)]
            yield None, legs, {}, row

    already = set(seen_files)
    for path, legs, meta, receipt_ticket in _placed_unref_legs_files(jsonl_rows, root=root, already=already):
        ticket = receipt_ticket or meta or {}
        yield path, legs, meta, ticket


def iter_real_ticket_legs(jsonl_rows=None, *, root=ROOT, results=None):
    """Ticket-leg records with stored model p and a yes/no grade when available."""
    root = Path(root)
    if jsonl_rows is None:
        jsonl_rows = load_jsonl(root / "data" / "real_kalshi_combos.jsonl")
    if results is None:
        results = load_result_caches(root=root)
    recs = []
    excl = defaultdict(int)
    for path, legs, meta, ticket in _ticket_sources(jsonl_rows, root=root):
        ticket_label = None
        if path is not None:
            try:
                ticket_label = str(path.resolve().relative_to(Path(root).resolve()))
            except ValueError:
                ticket_label = str(path)
        if not ticket_label:
            ticket_label = next(iter(_combo_ids(ticket)), "inline")
        placed = _ticket_placed(ticket, meta)
        for leg in legs:
            ticker = leg.get("ticker") or leg.get("kalshi_ticker") or leg.get("market_ticker") or ""
            if not ticker or "MVE" in ticker:
                excl["no leg ticker"] += 1
                continue
            side = str(leg.get("side") or "yes").lower()
            p = first(leg, P_KEYS)
            if p is None:
                excl["missing model p"] += 1
                continue
            hit = _leg_result(leg, side, results)
            start = parse_dt(leg.get("start_utc") or leg.get("start") or leg.get("tip_pt") or leg.get("tip"))
            ask = first(leg, ASK_KEYS, side)
            price = num(leg.get("price"))
            ask_now = num(leg.get("ask_now"))
            price_used = ask if ask is not None else (price if price is not None else ask_now)
            day = game_day(ticker)
            placed_date = placed.date().isoformat() if placed else None
            recs.append({
                "ticket": ticket_label,
                "ticker": ticker,
                "side": side,
                "p": p,
                "ask": ask,
                "price": price,
                "asknow": ask_now,
                "price_used": price_used,
                "hit": hit,
                "game": game_of(ticker),
                "day": day,
                "placed_date": placed_date,
                "placed_at": placed.isoformat() if placed else None,
                "start_utc": start.isoformat() if start else None,
                "in_game": bool(
                    (placed and start and placed >= start)
                    or leg.get("live") or leg.get("in_game") or leg.get("placed_in_game") or leg.get("live_ask")
                ),
                "sport": sport_of(ticker),
                "league": sport_of(ticker),
            })
            if hit is None:
                excl["ungraded/unsettled"] += 1
    return recs, dict(excl)


def priced_graded(recs, *, start=None, end=None, date_field="day"):
    """Legs with a model p, a stored grade, and a price, optionally date-filtered."""
    out = []
    for rec in recs:
        if rec.get("hit") not in (0, 1) or rec.get("price_used") is None or rec.get("p") is None:
            continue
        when = rec.get(date_field) or rec.get("day") or rec.get("placed_date")
        if start and (not when or when < start):
            continue
        if end and (not when or when > end):
            continue
        out.append(rec)
    return out


def game_clustered_mean_ci(rows, col, *, seed=BOOT_SEED, draws=BOOT_B):
    import numpy as np
    if not rows:
        return None, None
    games = defaultdict(list)
    for rec in rows:
        games[rec.get("game") or rec["ticker"]].append(rec[col])
    sums = []
    sizes = []
    for vals in games.values():
        sums.append(sum(vals))
        sizes.append(len(vals))
    s = np.array(sums, dtype=float)
    n = np.array(sizes, dtype=float)
    rng = np.random.default_rng(seed)
    k = rng.integers(0, len(s), (draws, len(s)))
    v = s[k].sum(1) / n[k].sum(1)
    lo, hi = (float(q) for q in np.percentile(v, [2.5, 97.5]))
    return lo, hi


def brier_model_vs_price(rows, *, seed=BOOT_SEED, draws=BOOT_B):
    if not rows:
        return {
            "n": 0, "games": 0, "tickets": 0,
            "brier_model": None, "brier_price": None, "diff": None,
            "ci": None,
        }
    recs = []
    for rec in rows:
        p = rec["p"]
        price = rec["price_used"]
        hit = rec["hit"]
        recs.append({
            **rec,
            "brier_model": (p - hit) ** 2,
            "brier_price": (price - hit) ** 2,
            "bd": (p - hit) ** 2 - (price - hit) ** 2,
        })
    n = len(recs)
    brier_model = sum(r["brier_model"] for r in recs) / n
    brier_price = sum(r["brier_price"] for r in recs) / n
    diff = sum(r["bd"] for r in recs) / n
    # Ticker-derived identifiers have not been validated as physical games.
    ci = None
    return {
        "n": n,
        "games": None,  # Unknown until physical game identity is validated.
        "tickets": len({r.get("ticket") for r in recs}),
        "brier_model": brier_model,
        "brier_price": brier_price,
        "diff": diff,
        "ci": ci,
        "mean_p": sum(r["p"] for r in recs) / n,
        "mean_price": sum(r["price_used"] for r in recs) / n,
        "hit": sum(r["hit"] for r in recs) / n,
    }


def n_by_placed_week(rows):
    weeks = defaultdict(int)
    for rec in rows:
        d = rec.get("placed_date") or rec.get("day")
        if not d:
            weeks["unknown"] += 1
            continue
        day = date.fromisoformat(d)
        week_start = day - timedelta(days=day.weekday())
        weeks[week_start.isoformat()] += 1
    return dict(sorted(weeks.items()))


def load_real_kalshi_rows_for_reliability(recs=None, *, root=ROOT, pregame_only=True, results=None):
    """Convert ticket-leg records into daily-reliability real_kalshi rows.

    Unique key is (ticker, side) at this stage; the caller may setdefault.
    Pregame filter matches the existing receipt loader: skip when placed_at
    is at or after start_utc. Legs with no start are kept if graded.
    """
    if recs is None:
        recs, _ = iter_real_ticket_legs(root=root, results=results)
    out = []
    seen = set()
    for rec in recs:
        if rec.get("hit") not in (0, 1):
            continue
        if pregame_only and rec.get("placed_at") and rec.get("start_utc"):
            placed = parse_dt(rec["placed_at"])
            start = parse_dt(rec["start_utc"])
            if placed and start and placed >= start:
                continue
        key = ("R-JSONL", rec["ticker"], rec["side"])
        if key in seen:
            continue
        seen.add(key)
        day = rec.get("placed_date") or rec.get("day")
        if not day:
            continue
        out.append(dict(
            source="real_kalshi",
            league=rec.get("league") or rec.get("sport") or "unknown",
            mtype=f"{rec.get('sport') or 'unknown'} @Kalshi",
            p=rec["p"],
            y=int(rec["hit"]),
            be=rec.get("price_used"),
            date=day,
            key=key,
            version="jsonl+receipts",
            game=rec.get("game"),
            gate_ask=rec.get("ask"),
            gate_placed_at=rec.get("placed_at"),
            gate_start_utc=rec.get("start_utc"),
            gate_game_day=rec.get("day"),
            gate_in_game=rec.get("in_game"),
        ))
    return out


def newest_settled_jsonl_date(jsonl_rows=None, *, root=ROOT, path=None):
    """Date (PT) of the newest settled jsonl ticket.

    Uses placed_at when a placement row can be joined by ticker; otherwise
    the settlement timestamp in America/Los_Angeles. Open tickets are ignored.
    """
    if jsonl_rows is None:
        jsonl_rows = load_jsonl(path or (Path(root) / "data" / "real_kalshi_combos.jsonl"))
    by_ticker = _index_jsonl(jsonl_rows)
    dates = []
    for row in jsonl_rows:
        is_settled = row.get("event") == "settlement" or row.get("result") in ("yes", "no", "sold", "scalar")
        if not is_settled:
            continue
        tickers = _combo_ids(row)
        placed = _ticket_placed(row)
        if placed is None:
            for tid in tickers:
                for other in by_ticker.get(tid, []):
                    placed = _ticket_placed(other)
                    if placed:
                        break
                if placed:
                    break
        settled = parse_dt(row.get("settled_time") or row.get("closed_time") or row.get("graded_at"))
        when = placed or settled
        if when:
            dates.append(when.date())
    return max(dates) if dates else None


def newest_real_kalshi_date(rows):
    dates = [parse_date(r.get("date")) for r in rows if r.get("source") == "real_kalshi"]
    dates = [d for d in dates if d]
    return max(dates) if dates else None


class RealKalshiStaleError(SystemExit):
    """Non-zero daily-run failure when real_kalshi lags settled jsonl tickets."""


def check_real_kalshi_freshness(
    rows,
    *,
    jsonl_rows=None,
    jsonl_path=None,
    root=ROOT,
    max_lag_days=MAX_LAG_DAYS,
    stream=None,
):
    """Fail the daily run if newest real_kalshi is > max_lag_days older than newest settled jsonl ticket."""
    stream = sys.stderr if stream is None else stream
    newest_real = newest_real_kalshi_date(rows)
    newest_settled = newest_settled_jsonl_date(jsonl_rows, root=root, path=jsonl_path)
    if newest_settled is None:
        return {"ok": True, "newest_real": newest_real, "newest_settled": None, "lag_days": None}
    if newest_real is None:
        msg = (
            "real_kalshi freshness check failed: no real_kalshi rows, "
            f"but newest settled jsonl ticket is {newest_settled.isoformat()} "
            f"(max lag {max_lag_days} days)."
        )
        print(msg, file=stream)
        raise RealKalshiStaleError(msg)
    lag = (newest_settled - newest_real).days
    info = {"ok": lag <= max_lag_days, "newest_real": newest_real, "newest_settled": newest_settled, "lag_days": lag}
    if lag > max_lag_days:
        msg = (
            "real_kalshi freshness check failed: newest real_kalshi row is "
            f"{newest_real.isoformat()} ({lag} days older than newest settled "
            f"jsonl ticket {newest_settled.isoformat()}; max allowed is {max_lag_days} days)."
        )
        print(msg, file=stream)
        raise RealKalshiStaleError(msg)
    return info


def format_brier_report(stats, label):
    if stats["n"] == 0:
        return f"{label}: n=0 (no priced graded legs)"
    return (
        f"{label}: n={stats['n']:,} legs, physical games unknown, {stats['tickets']} tickets; "
        f"Brier(model)={stats['brier_model']:.4f} vs Brier(price)={stats['brier_price']:.4f}; "
        f"model − price = {stats['diff']:+.4f}, game-clustered 95% CI unavailable "
        "(physical-game identifiers not validated)"
    )


def report_brier_windows(recs=None, *, root=ROOT, results=None, stream=None):
    stream = sys.stdout if stream is None else stream
    if recs is None:
        recs, excl = iter_real_ticket_legs(root=root, results=results)
    else:
        excl = {}
    all_priced = priced_graded(recs)
    nov = priced_graded(recs, start="2026-11-01", end="2026-11-30", date_field="day")
    lines = [
        format_brier_report(brier_model_vs_price(all_priced), "all priced graded (loader sample)"),
        format_brier_report(brier_model_vs_price(nov), "Nov 1–30 by game day"),
        "n by placed-date week (Nov 1–30 priced graded): " + json.dumps(n_by_placed_week(nov)),
        "exclusions: " + json.dumps(excl),
    ]
    text = "\n".join(lines)
    print(text, file=stream)
    return {"all": brier_model_vs_price(all_priced), "nov": brier_model_vs_price(nov), "weeks": n_by_placed_week(nov), "excl": excl, "text": text}


if __name__ == "__main__":
    report_brier_windows()

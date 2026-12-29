#!/usr/bin/env python3
"""Score already-captured forward slates vs public Kalshi settlements. Paper only; no bets.

Writes new files under research/codex_manager/grades/. Never overwrites frozen
round_*/forward_* captures. Skips a market unless its tip is at least GRACE
hours in the past and the Kalshi market is settled or finalized with yes/no.

Also enforces each round's PREREG scoring gate: official scores are not written
before GRADE_AFTER, and not written if any selected market is still unsettled.
Partial-window outcome peeks are forbidden by the source preregs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

UTC = dt.timezone.utc
REPO = Path("/workspace/master-betting")
BUCK = REPO / "research/codex_buckwild_2026-11-17"
OUT = REPO / "research/codex_manager/grades"
GRACE = dt.timedelta(hours=5)
API = "https://api.elections.kalshi.com/trade-api/v2/markets"

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    PT = dt.timezone(dt.timedelta(hours=-8))

# Official scoring gates, taken from each round's PREREG.md (read Dec 1 2026).
# r191/r209/r213: capture Nov 25–Dec 8 inclusive; do not inspect or score any
# forward outcomes until all selected games in the full window are final.
# r202 waits for r191's full-settlement gate. r217 waits for r209's.
# First attempt is Dec 9 6:00 AM PT so Dec 8 late games can settle + GRACE.
# r223: explicit embargo, no outcome inspection before noon PT Dec 11 2026.
GRADE_AFTER = {
    "191": dt.datetime(2026, 12, 9, 6, 0, tzinfo=PT),
    "209": dt.datetime(2026, 12, 9, 6, 0, tzinfo=PT),
    "202": dt.datetime(2026, 12, 9, 6, 0, tzinfo=PT),
    "213": dt.datetime(2026, 12, 9, 6, 0, tzinfo=PT),
    "217": dt.datetime(2026, 12, 9, 6, 0, tzinfo=PT),
    "223": dt.datetime(2026, 12, 11, 12, 0, tzinfo=PT),
}


def now_utc() -> dt.datetime:
    return dt.datetime.now(UTC)


def parse_ts(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError(f"naive timestamp: {s}")
    return t.astimezone(UTC)


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n")
    tmp.replace(path)


def fetch_event(event_ticker: str) -> dict:
    out: dict[str, dict] = {}
    cursor = ""
    while True:
        q = urllib.parse.urlencode(
            {"event_ticker": event_ticker, "limit": 1000, **({"cursor": cursor} if cursor else {})}
        )
        req = urllib.request.Request(API + "?" + q, headers={"User-Agent": "codex-manager-settlement-grade/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        for m in data.get("markets") or []:
            tk = m.get("ticker")
            if tk:
                out[tk] = {
                    "status": m.get("status"),
                    "result": m.get("result"),
                    "ticker": tk,
                }
        cursor = data.get("cursor") or ""
        if not cursor:
            return out


_event_cache: dict[str, dict] = {}


def settlements_for(event_ticker: str) -> dict:
    if event_ticker not in _event_cache:
        try:
            _event_cache[event_ticker] = fetch_event(event_ticker)
        except Exception as e:
            _event_cache[event_ticker] = {"_error": repr(e)}
        time.sleep(0.15)
    return _event_cache[event_ticker]


def event_from_ticker(ticker: str, event_ticker: str | None = None) -> str | None:
    if event_ticker:
        return event_ticker
    # Kalshi tickers are EVENT-CONTRACT; event is the prefix before the last hyphen group is unreliable,
    # so prefer an explicit event_ticker. Fallback: split off the last two hyphen parts if needed.
    if not ticker or "-" not in ticker:
        return None
    # e.g. KXNHLPTS-26NOV25WPGBOS-BOSCMCAVOY73-2 -> KXNHLPTS-26NOV25WPGBOS
    parts = ticker.split("-")
    if len(parts) >= 3:
        return "-".join(parts[:2]) if parts[0].startswith("KX") else None
    return None


def grade_leg(ticker: str, tip, as_of: dt.datetime, event_ticker: str | None, side: str | None, ask: float | None) -> dict:
    rec = {
        "ticker": ticker,
        "event_ticker": event_ticker or event_from_ticker(ticker),
        "tip": tip.isoformat() if isinstance(tip, dt.datetime) else tip,
        "side": side,
        "ask": ask,
        "status": "pending",
    }
    if not rec["event_ticker"]:
        rec["status"] = "no_event_ticker"
        return rec
    if tip is None:
        rec["status"] = "no_tip"
        return rec
    if as_of < tip + GRACE:
        rec["status"] = "too_early"
        rec["eligible_at"] = (tip + GRACE).isoformat()
        return rec
    ev = settlements_for(rec["event_ticker"])
    if "_error" in ev:
        rec["status"] = "fetch_error"
        rec["error"] = ev["_error"]
        return rec
    m = ev.get(ticker)
    if not m:
        rec["status"] = "ticker_not_in_event"
        return rec
    rec["market_status"] = m.get("status")
    rec["market_result"] = m.get("result")
    if m.get("status") not in ("settled", "finalized") or m.get("result") not in ("yes", "no"):
        rec["status"] = "unsettled"
        return rec
    rec["status"] = "settled"
    if side in ("yes", "no"):
        rec["hit"] = int(m["result"] == side)
    rec["hit_yes"] = int(m["result"] == "yes")
    rec["hit_no"] = int(m["result"] == "no")
    return rec


def collect_from_191_style(data: dict) -> list[dict]:
    """r191/r209/r213: selection[].legs[] with ticker, tip/start, event_ticker, asks, optional side."""
    rows = []
    for sel in data.get("selection") or []:
        start = parse_ts(sel.get("start"))
        for leg in sel.get("legs") or []:
            tip = parse_ts(leg.get("tip") or leg.get("start") or sel.get("start"))
            side = (leg.get("side") or "").lower() or None
            ask = leg.get("ask")
            if ask is None:
                if side == "no":
                    ask = leg.get("no_ask")
                elif side == "yes":
                    ask = leg.get("yes_ask")
                else:
                    ask = leg.get("no_ask") or leg.get("yes_ask")
                    if side is None and leg.get("no_ask") is not None:
                        side = "no"  # these forward slates stored NO asks as the priced side when no side field
            rows.append(
                {
                    "game": sel.get("game") or leg.get("event_id"),
                    "start": start,
                    "ticker": leg.get("ticker"),
                    "event_ticker": leg.get("event_ticker"),
                    "tip": tip,
                    "side": side,
                    "ask": ask,
                    "forecast": sel.get("forecast") or sel.get("forecasts"),
                }
            )
    return rows


def collect_from_202_style(data: dict) -> list[dict]:
    rows = []
    for pred in data.get("predictions") or []:
        start = parse_ts(pred.get("start"))
        tickers = pred.get("tickers") or []
        asks = pred.get("asks") or []
        for i, tk in enumerate(tickers):
            ask = asks[i] if i < len(asks) else None
            rows.append(
                {
                    "game": pred.get("game"),
                    "start": start,
                    "ticker": tk,
                    "event_ticker": event_from_ticker(tk),
                    "tip": start,
                    "side": "no",  # r202 asks were recorded as the r191 NO-side pair asks
                    "ask": ask,
                    "forecast": pred.get("challenger") or pred.get("r191_forecast"),
                }
            )
    return rows


def collect_from_217_style(data: dict) -> list[dict]:
    rows = []
    for g in data.get("games") or []:
        start = parse_ts(g.get("start"))
        tickers = g.get("tickers") or []
        asks = g.get("asks") or []
        for i, tk in enumerate(tickers):
            ask = asks[i] if i < len(asks) else None
            rows.append(
                {
                    "game": g.get("game"),
                    "start": start,
                    "ticker": tk,
                    "event_ticker": event_from_ticker(tk),
                    "tip": start,
                    "side": "no",
                    "ask": ask,
                    "forecast": g.get("pair_forecasts"),
                }
            )
    return rows


def collect_from_223_style(data: dict) -> list[dict]:
    rows = []
    for sel in data.get("selected") or []:
        start = parse_ts(sel.get("scheduled_start"))
        for key in ("first_half", "full_game"):
            blk = sel.get(key) or {}
            tk = blk.get("ticker")
            if not tk:
                continue
            rows.append(
                {
                    "game": sel.get("schedule_id"),
                    "start": start,
                    "ticker": tk,
                    "event_ticker": event_from_ticker(tk),
                    "tip": start,
                    "side": "yes",  # these were team-win / team 1H asks in the cohort
                    "ask": blk.get("ask"),
                    "market": key,
                    "forecast": sel.get("forecasts"),
                    "team_key": sel.get("team_key"),
                }
            )
    return rows


COLLECTORS = {
    "191": collect_from_191_style,
    "209": collect_from_191_style,
    "213": collect_from_191_style,
    "202": collect_from_202_style,
    "217": collect_from_217_style,
    "223": collect_from_223_style,
}

SOURCE_GLOBS = {
    "191": "forward_*_results.json",
    "209": "forward_*_results.json",
    "213": "forward_*_results.json",
    "202": "forward_*.json",
    "217": "forward_*.json",
    "223": "20??-??-??.cohort.json",
}


def brier(y, p):
    return float((y - p) ** 2)


def logloss(y, p):
    p = min(1 - 1e-9, max(1e-9, p))
    return float(-(y * math.log(p) + (1 - y) * math.log(1 - p)))


def summarize(graded: list[dict]) -> dict:
    settled = [g for g in graded if g.get("status") == "settled" and "hit" in g and isinstance(g.get("ask"), (int, float))]
    n = len(settled)
    if n == 0:
        return {"n_settled_scored": 0}
    hits = sum(g["hit"] for g in settled)
    asks = [float(g["ask"]) for g in settled]
    ys = [g["hit"] for g in settled]
    mean_ask = sum(asks) / n
    return {
        "n_settled_scored": n,
        "hits": hits,
        "hit_rate": hits / n,
        "mean_ask": mean_ask,
        "hit_minus_ask": hits / n - mean_ask,
        "brier_at_ask": sum(brier(y, p) for y, p in zip(ys, asks)) / n,
        "logloss_at_ask": sum(logloss(y, p) for y, p in zip(ys, asks)) / n,
    }


def window_pending(round_id: str, as_of: dt.datetime) -> dict | None:
    gate = GRADE_AFTER.get(round_id)
    if gate is None:
        return None
    gate_utc = gate.astimezone(UTC)
    if as_of < gate_utc:
        return {
            "round": round_id,
            "status": "PENDING_WINDOW",
            "as_of_utc": as_of.isoformat(),
            "grade_after_utc": gate_utc.isoformat(),
            "grade_after_pt": gate.isoformat(),
            "reason": (
                f"r{round_id} PREREG forbids inspecting or scoring forward outcomes before {gate.isoformat()}. "
                "No settlements were fetched and no official grade files were written."
            ),
            "files": [],
        }
    return None


def grade_round(round_id: str, as_of: dt.datetime) -> dict:
    blocked = window_pending(round_id, as_of)
    if blocked:
        dest = OUT / f"round_{round_id}" / f"PENDING_WINDOW_{as_of.strftime('%Y%m%dT%H%M%SZ')}.json"
        write_json(dest, blocked)
        blocked["files"] = [{"wrote": str(dest.relative_to(REPO)), "status": "PENDING_WINDOW"}]
        return blocked
    src_dir = BUCK / f"round_{round_id}"
    out_dir = OUT / f"round_{round_id}"
    collect = COLLECTORS[round_id]
    files = sorted(src_dir.glob(SOURCE_GLOBS[round_id]))
    # r202/r217 also have .claim files; glob forward_*.json should not include claims
    files = [f for f in files if not f.name.endswith(".claim") and "pilot" not in f.name]
    built = []
    for f in files:
        data = json.loads(f.read_text())
        if data.get("pilot") is True:
            continue
        rows = collect(data)
        graded = []
        for row in rows:
            if not row.get("ticker"):
                continue
            g = grade_leg(row["ticker"], row.get("tip") or row.get("start"), as_of, row.get("event_ticker"), row.get("side"), row.get("ask"))
            g["game"] = row.get("game")
            g["market"] = row.get("market")
            graded.append(g)
        summary = summarize(graded)
        report = {
            "source": str(f.relative_to(REPO)),
            "day": data.get("day") or data.get("target_date") or f.name,
            "protocol": data.get("protocol"),
            "as_of_utc": as_of.isoformat(),
            "grace_hours": GRACE.total_seconds() / 3600,
            "n_legs": len(graded),
            "counts": {
                "settled": sum(1 for g in graded if g["status"] == "settled"),
                "unsettled": sum(1 for g in graded if g["status"] == "unsettled"),
                "too_early": sum(1 for g in graded if g["status"] == "too_early"),
                "other": sum(1 for g in graded if g["status"] not in ("settled", "unsettled", "too_early")),
            },
            "summary": summary,
            "legs": graded,
            "source_settlement_read_flag": data.get("settlement_read"),
            "note": "Frozen capture files were not modified. settlement_read in the source remains False until a later authorized rewrite.",
        }
        built.append((f, report))
    # Preregs forbid scoring a partial cohort. If any selected leg is not terminal, write
    # counts only (no hit flags / market results) and do not write official per-day grades.
    all_legs = [g for _, report in built for g in report.get("legs") or []]
    incomplete = [g for g in all_legs if g.get("status") in ("unsettled", "too_early", "fetch_error")]
    if all_legs and incomplete:
        counts = {
            "settled": sum(1 for g in all_legs if g["status"] == "settled"),
            "unsettled": sum(1 for g in all_legs if g["status"] == "unsettled"),
            "too_early": sum(1 for g in all_legs if g["status"] == "too_early"),
            "other": sum(1 for g in all_legs if g["status"] not in ("settled", "unsettled", "too_early")),
        }
        pending = {
            "round": round_id,
            "status": "PENDING_INCOMPLETE",
            "as_of_utc": as_of.isoformat(),
            "reason": (
                "Source PREREG forbids inspecting or scoring partial outcomes. "
                "At least one selected market is still unsettled, too early for GRACE, or failed to fetch. "
                "No official per-day settlement files with hit flags were written."
            ),
            "counts": counts,
            "n_source_files": len(built),
            "files": [],
        }
        dest = out_dir / f"PENDING_INCOMPLETE_{as_of.strftime('%Y%m%dT%H%M%SZ')}.json"
        write_json(dest, pending)
        pending["files"] = [{"wrote": str(dest.relative_to(REPO)), "status": "PENDING_INCOMPLETE", "counts": counts}]
        return pending
    reports = []
    for f, report in built:
        dest = out_dir / (f.stem + "_settlement.json")
        write_json(dest, report)
        reports.append({"wrote": str(dest.relative_to(REPO)), "day": report["day"], "counts": report["counts"], "summary": report["summary"]})
    return {"round": round_id, "status": "GRADED", "as_of_utc": as_of.isoformat(), "files": reports}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", default="191,209,202,213,217,223")
    ap.add_argument("--as-of", default=None, help="ISO UTC timestamp; default now. Must not be used to peek early; grace still applies.")
    args = ap.parse_args()
    as_of = parse_ts(args.as_of) if args.as_of else now_utc()
    if as_of > now_utc() + dt.timedelta(seconds=2):
        print("refusing future --as-of", file=sys.stderr)
        return 2
    out = {"job": "settlement_forward_slates", "started_utc": now_utc().isoformat(), "rounds": []}
    for rid in [x.strip().lstrip("r") for x in args.rounds.split(",") if x.strip()]:
        if rid not in COLLECTORS:
            out["rounds"].append({"round": rid, "error": "unknown round"})
            continue
        out["rounds"].append(grade_round(rid, as_of))
    out["finished_utc"] = now_utc().isoformat()
    stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
    dest = OUT / f"settlement_summary_{stamp}.json"
    write_json(dest, out)
    print(json.dumps({"wrote": str(dest), "rounds": [
        {"round": r.get("round"), "n_files": len(r.get("files") or []), "error": r.get("error")}
        for r in out["rounds"]
    ]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Idempotent backfill of research/telemetry/ from existing repo artifacts.

Reads ONLY (never mutates master.db, pm.db, snapshots.db, or source files).
Uses deterministic event_ids and checks already-indexed event_ids in telemetry.db
so repeated runs only emit genuinely new events.
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import json
import os
import re
import sqlite3
import subprocess
from collections import Counter
from pathlib import Path

from .emit import DEFAULT_EVENTS_DIR, REPO_ROOT, emit_batch
from .index import DEFAULT_DB_PATH, sync_index
from .schema import (
    PT,
    build_envelope,
    deterministic_id,
    market_group_from_ticker,
    now_pt_iso,
    slate_date_from_ticker,
    sport_from_ticker,
)


def _load_seen_ids(db_path: Path) -> set[str]:
    if not db_path.exists():
        return set()
    try:
        conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True, timeout=5.0)
        ids = {r[0] for r in conn.execute("SELECT event_id FROM events")}
        conn.close()
        return ids
    except Exception:
        return set()


def _ts_from_mtime(path: Path) -> str:
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime, tz=PT).isoformat(timespec="seconds")
    except OSError:
        return now_pt_iso()


def _minutes_to_start(start_utc: str | None, ts_pt: str | None) -> float | None:
    if not start_utc or not ts_pt:
        return None
    try:
        t_start = dt.datetime.fromisoformat(str(start_utc).replace("Z", "+00:00"))
        t_now = dt.datetime.fromisoformat(str(ts_pt).replace("Z", "+00:00"))
        if t_now.tzinfo is None:
            t_now = t_now.replace(tzinfo=PT)
        return round((t_start - t_now).total_seconds() / 60.0, 2)
    except Exception:
        return None


def _sf_map(root: Path) -> dict[tuple[str, str], dict]:
    """Load side-first evaluations from research/accel/grader/side_first/*.jsonl."""
    out: dict[tuple[str, str], dict] = {}
    sf_dir = root / "research" / "accel" / "grader" / "side_first"
    if not sf_dir.exists():
        return out
    for p in sorted(sf_dir.glob("*.jsonl")):
        try:
            for line in p.read_text(errors="replace").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                tk, side = r.get("ticker"), str(r.get("side") or "").lower()
                if tk and side:
                    out[(tk, side)] = r
        except Exception:
            continue
    return out


class _Collector:
    def __init__(self, seen: set[str]):
        self.seen = seen
        self.envelopes: list[dict] = []
        self.counts: Counter = Counter()

    def add(
        self,
        event_type: str,
        payload: dict,
        *,
        event_id: str,
        ts_pt: str | None = None,
        slate_date: str | None = None,
        source: str = "backfill",
    ) -> bool:
        if event_id in self.seen:
            return False
        self.seen.add(event_id)
        env = build_envelope(
            event_type,
            payload,
            ts_pt=ts_pt,
            slate_date=slate_date,
            source=source,
            event_id=event_id,
        )
        self.envelopes.append(env)
        self.counts[event_type] += 1
        return True


def _backfill_real_bets(root: Path, col: _Collector, sf: dict) -> None:
    rb_dir = root / "data" / "real_bets"
    if not rb_dir.exists():
        return
    for p in sorted(rb_dir.glob("*.json")):
        try:
            d = json.loads(p.read_text(errors="replace"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        from .games import source_time
        recovered, _ = source_time(d)
        ts = d.get("ts_pt") or d.get("placed_at") or (
            recovered.astimezone(PT).isoformat(timespec="seconds") if recovered else _ts_from_mtime(p))
        ticket_id = str(d.get("ticket_id") or d.get("ticket") or d.get("tag") or p.stem)
        sdate = d.get("slate_date") or (p.name[:10] if len(p.name) >= 10 and p.name[4] == "-" else None)
        legs = d.get("legs") or []
        if not isinstance(legs, list):
            legs = []

        # Ticket event
        col.add(
            "ticket",
            {
                "ticket_id": ticket_id,
                "tier": d.get("actual_multiple_label") or d.get("target_multiple") or d.get("target_mult"),
                "target_multiple": d.get("target_multiple") or d.get("target_mult"),
                "n_legs": d.get("n_legs") or len(legs),
                "legs": [
                    {
                        "ticker": l.get("ticker") or l.get("market_ticker"),
                        "side": str(l.get("side") or "").lower(),
                        "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                        "model_p": l.get("model_p"),
                        "p_cal": l.get("p_cal"),
                    }
                    for l in legs
                    if isinstance(l, dict)
                ],
                "quoted_multiple": d.get("quote_multiple") or d.get("fill_multiple"),
                "filled_multiple": d.get("filled_mult") or d.get("fill_multiple"),
                "posted_multiple": d.get("posted_mult"),
                "stake": d.get("all_in") if d.get("all_in") is not None else d.get("stake"),
                "fee": d.get("fee"),
                "contracts": d.get("contracts"),
                "decision": d.get("decision"),
                "placed": bool(d.get("placed", True)),
                "placer": d.get("placer"),
                "receipt_path": str(p.relative_to(root)),
            },
            event_id=deterministic_id("ticket", "real_bets", p.name),
            ts_pt=ts,
            slate_date=sdate,
            source="backfill:real_bets",
        )

        # Fill event
        if d.get("rfq_id") or d.get("order_id") or d.get("fills") or d.get("contracts"):
            col.add(
                "fill",
                {
                    "ticket_id": ticket_id,
                    "rfq_id": d.get("rfq_id"),
                    "quote_id": (d.get("chosen_quote") or {}).get("id") if isinstance(d.get("chosen_quote"), dict) else d.get("quote_id"),
                    "order_id": d.get("order_id"),
                    "market_ticker": d.get("market_ticker") or d.get("ticker"),
                    "contracts": d.get("contracts"),
                    "cost": d.get("cost"),
                    "fee": d.get("fee"),
                    "all_in": d.get("all_in") if d.get("all_in") is not None else d.get("stake"),
                    "quoted_multiple": d.get("quote_multiple") or d.get("fill_multiple"),
                    "filled_multiple": d.get("filled_mult") or d.get("fill_multiple"),
                    "fill_ratio": d.get("fill_to_fair"),
                    "requote_attempts": d.get("requote_attempts"),
                    "requote_stop_reason": d.get("requote_stop_reason"),
                },
                event_id=deterministic_id("fill", "real_bets", p.name, d.get("rfq_id") or d.get("order_id")),
                ts_pt=ts,
                slate_date=sdate,
                source="backfill:real_bets",
            )

        # Per-leg candidate_leg + leg_decision(taken)
        for l in legs:
            if not isinstance(l, dict):
                continue
            tk = l.get("ticker") or l.get("market_ticker")
            side = str(l.get("side") or "").lower()
            if not tk or not side:
                continue
            lsdate = slate_date_from_ticker(tk) or sdate
            sf_rec = l.get("side_first") if isinstance(l.get("side_first"), dict) else sf.get((tk, side), {})
            sf_status = sf_rec.get("status") or sf_rec.get("side_first_status")
            sf_comp = (
                True if sf_status == "aligned"
                else False if sf_status == "rejected"
                else sf_rec.get("compliant")
            )
            col.add(
                "candidate_leg",
                {
                    "ticker": tk,
                    "side": side,
                    "sport": sport_from_ticker(tk, l.get("sport")),
                    "market_group": market_group_from_ticker(tk, l.get("kind")),
                    "line": l.get("line") if l.get("line") is not None else l.get("floor_strike"),
                    "main_line": sf_rec.get("main_line") or l.get("main_line"),
                    "model_p": l.get("model_p"),
                    "p_cal": l.get("p_cal") if l.get("p_cal") is not None else l.get("p_recal"),
                    "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                    "bid": l.get("side_bid") if l.get("side_bid") is not None else l.get("bid"),
                    "spread": l.get("spread"),
                    "volume": l.get("volume"),
                    "open_interest": l.get("open_interest"),
                    "minutes_to_start": _minutes_to_start(l.get("start_utc"), ts),
                    "model_source": l.get("prob_source") or l.get("model_source"),
                    "model_version": l.get("model_version"),
                    "side_first_lean": sf_rec.get("lean") or sf_rec.get("main_line_lean"),
                    "side_first_status": sf_status,
                    "side_first_compliant": sf_comp,
                    "protected": bool(l.get("protected") or "PROT" in str(tk).upper()),
                    "features": {
                        k: l.get(k)
                        for k in ("phase", "leg_type", "sharp_p", "watch_item", "watch_reason", "edge")
                        if l.get(k) is not None
                    },
                },
                event_id=deterministic_id("candidate_leg", "real_bets", p.name, tk, side),
                ts_pt=ts,
                slate_date=lsdate,
                source="backfill:real_bets",
            )
            col.add(
                "leg_decision",
                {
                    "ticker": tk,
                    "side": side,
                    "decision": "taken",
                    "gate": "placed",
                    "reason": f"placed on {ticket_id}",
                    "stage": "live_placement",
                    "ticket_id": ticket_id,
                },
                event_id=deterministic_id("leg_decision", "real_bets", p.name, tk, side),
                ts_pt=ts,
                slate_date=lsdate,
                source="backfill:real_bets",
            )


def _backfill_combos_jsonl(root: Path, col: _Collector) -> None:
    p = root / "data" / "real_kalshi_combos.jsonl"
    if not p.exists():
        return
    from .games import source_time
    for idx, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if not isinstance(r, dict):
            continue
        ev = str(r.get("event") or r.get("source") or r.get("mode") or "")
        recovered, _ = source_time(r)
        ts = r.get("ts_pt") or r.get("placed_at") or r.get("settled_at") or r.get("graded_at") or (
            recovered.astimezone(PT).isoformat(timespec="seconds") if recovered else _ts_from_mtime(p))
        ticket_id = str(r.get("ticket_id") or r.get("ticket") or r.get("id") or r.get("tag") or f"row_{idx}")
        sdate = r.get("slate_date") or (str(ts)[:10] if ts else None)

        if ev in ("combo_fill", "accept_fill", "accept_fill_reconstructed", "kalshi_api_fill", "combo"):
            legs = r.get("legs") or []
            col.add(
                "ticket",
                {
                    "ticket_id": ticket_id,
                    "tier": r.get("actual_multiple_label") or r.get("target_multiple") or r.get("target_mult"),
                    "target_multiple": r.get("target_multiple") or r.get("target_mult"),
                    "n_legs": r.get("n_legs") or (len(legs) if isinstance(legs, list) else None),
                    "legs": [
                        {
                            "ticker": l.get("ticker") or l.get("market_ticker"),
                            "side": str(l.get("side") or "").lower(),
                            "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                            "model_p": l.get("model_p"),
                            "p_cal": l.get("p_cal"),
                        }
                        for l in legs
                        if isinstance(l, dict)
                    ] if isinstance(legs, list) else None,
                    "quoted_multiple": r.get("quote_multiple") or r.get("fill_multiple"),
                    "filled_multiple": r.get("filled_mult") or r.get("fill_multiple"),
                    "posted_multiple": r.get("posted_mult"),
                    "stake": r.get("all_in") if r.get("all_in") is not None else r.get("stake"),
                    "fee": r.get("fee") if r.get("fee") is not None else r.get("fees"),
                    "contracts": r.get("contracts"),
                    "decision": r.get("decision") or "filled",
                    "placed": True,
                    "placer": r.get("placer") or r.get("source"),
                },
                event_id=deterministic_id("ticket", "combos", idx, ticket_id),
                ts_pt=ts,
                slate_date=sdate,
                source="backfill:real_kalshi_combos",
            )
            col.add(
                "fill",
                {
                    "ticket_id": ticket_id,
                    "rfq_id": r.get("rfq_id"),
                    "quote_id": r.get("quote_id"),
                    "order_id": r.get("order_id"),
                    "market_ticker": r.get("market_ticker") or r.get("ticker"),
                    "contracts": r.get("contracts"),
                    "cost": r.get("cost"),
                    "fee": r.get("fee") if r.get("fee") is not None else r.get("fees"),
                    "all_in": r.get("all_in") if r.get("all_in") is not None else r.get("stake"),
                    "quoted_multiple": r.get("quote_multiple") or r.get("fill_multiple"),
                    "filled_multiple": r.get("filled_mult") or r.get("fill_multiple"),
                    "fill_ratio": r.get("fill_to_fair"),
                    "requote_attempts": r.get("requote_attempts"),
                    "requote_stop_reason": r.get("requote_stop_reason"),
                },
                event_id=deterministic_id("fill", "combos", idx, r.get("rfq_id") or ticket_id),
                ts_pt=ts,
                slate_date=sdate,
                source="backfill:real_kalshi_combos",
            )
        elif ev in ("settlement", "close"):
            res_raw = str(r.get("result") or r.get("status") or r.get("outcome") or "").lower()
            if res_raw in ("won", "win", "yes", "hit", "cashed_out_win"):
                res_norm = "hit"
            elif res_raw in ("lost", "loss", "no", "miss"):
                res_norm = "miss"
            elif res_raw in ("void", "canceled", "cancelled"):
                res_norm = "void"
            else:
                res_norm = res_raw or "pending"
            col.add(
                "outcome",
                {
                    "entity_type": "ticket",
                    "ticket_id": ticket_id,
                    "result": res_norm,
                    "kalshi_result": r.get("result") or r.get("status"),
                    "payout": r.get("payout") if r.get("payout") is not None else r.get("revenue"),
                    "pnl": r.get("pnl") if r.get("pnl") is not None else r.get("profit"),
                    "graded_at": ts,
                    "grade_source": "real_kalshi_combos:" + ev,
                },
                event_id=deterministic_id("outcome", "combos_ticket", idx, ticket_id),
                ts_pt=ts,
                slate_date=sdate,
                source="backfill:real_kalshi_combos",
            )
        elif "leg_grade" in ev or "missed_legs" in ev:
            tk = r.get("ticker") or r.get("market_ticker")
            side = str(r.get("side") or "").lower()
            grade_raw = str(r.get("grade") or r.get("result") or r.get("outcome") or "").lower()
            if tk and side and grade_raw:
                res_norm = "hit" if grade_raw in ("hit", "win", "won", "1", "true") else "miss" if grade_raw in ("miss", "loss", "lost", "0", "false") else grade_raw
                col.add(
                    "outcome",
                    {
                        "entity_type": "leg",
                        "ticker": tk,
                        "side": side,
                        "ticket_id": r.get("ticket_id") or r.get("ticket"),
                        "result": res_norm,
                        "kalshi_result": r.get("market_result") or r.get("kalshi_result"),
                        "graded_at": ts,
                        "grade_source": "real_kalshi_combos:" + ev,
                    },
                    event_id=deterministic_id("outcome", "combos_leg", idx, tk, side),
                    ts_pt=ts,
                    slate_date=slate_date_from_ticker(tk) or sdate,
                    source="backfill:real_kalshi_combos",
                )


def _backfill_pools(root: Path, col: _Collector, sf: dict) -> None:
    pool_files: list[Path] = []
    prewarm = root / "data" / "prewarm_pool"
    if prewarm.exists():
        pool_files.extend(sorted(prewarm.glob("pool_*.json")))
    snaps = root / "research" / "accel" / "grader" / "pool_snapshots"
    if snaps.exists():
        pool_files.extend(sorted(snaps.glob("*/*.json")))

    seen_pool_keys: set[tuple[str, str, str]] = set()
    for pf in pool_files:
        try:
            d = json.loads(pf.read_text(errors="replace"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        ts = d.get("generated_pt") or _ts_from_mtime(pf)
        pool_name = pf.name

        # Model run event per pool build
        if d.get("markets_scanned") or d.get("pool_legs"):
            col.add(
                "model_run",
                {
                    "model_name": "prewarm_pool",
                    "version": "live",
                    "sport": "multi",
                    "data_freshness_s": d.get("scan_s"),
                    "n_predictions": d.get("model_p_legs") or d.get("pool_legs"),
                    "status": "ok",
                    "artifacts": {"pool_file": pool_name, "markets_scanned": d.get("markets_scanned")},
                },
                event_id=deterministic_id("model_run", "pool", pool_name),
                ts_pt=ts,
                source="backfill:prewarm_pool",
            )

        # Kept legs (passed_gate)
        for l in d.get("legs") or []:
            if not isinstance(l, dict):
                continue
            tk = l.get("ticker") or l.get("market_ticker")
            side = str(l.get("side") or "").lower()
            if not tk or not side:
                continue
            lsdate = slate_date_from_ticker(tk) or (d.get("slate_dates") or [None])[0]
            dedup_k = (lsdate or "", tk, side)
            if dedup_k in seen_pool_keys:
                continue
            seen_pool_keys.add(dedup_k)
            sf_rec = sf.get((tk, side), {})
            sf_status = sf_rec.get("side_first_status") or sf_rec.get("status")
            col.add(
                "candidate_leg",
                {
                    "ticker": tk,
                    "side": side,
                    "sport": sport_from_ticker(tk, l.get("sport")),
                    "market_group": market_group_from_ticker(tk, l.get("kind")),
                    "line": l.get("line") if l.get("line") is not None else l.get("floor_strike"),
                    "main_line": sf_rec.get("main_line") or l.get("main_line"),
                    "model_p": l.get("model_p"),
                    "p_cal": l.get("p_cal") if l.get("p_cal") is not None else l.get("p_recal"),
                    "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                    "bid": l.get("side_bid") if l.get("side_bid") is not None else l.get("bid"),
                    "spread": l.get("spread"),
                    "volume": l.get("volume"),
                    "open_interest": l.get("open_interest"),
                    "minutes_to_start": _minutes_to_start(l.get("start_utc"), ts),
                    "model_source": l.get("prob_source") or l.get("model_source"),
                    "model_version": l.get("model_version"),
                    "side_first_lean": sf_rec.get("main_line_lean") or sf_rec.get("lean"),
                    "side_first_status": sf_status,
                    "side_first_compliant": sf_rec.get("compliant"),
                    "protected": bool(l.get("protected") or "PROT" in str(tk).upper()),
                    "features": {
                        k: l.get(k)
                        for k in ("phase", "leg_type", "sharp_p", "watch_item", "edge")
                        if l.get(k) is not None
                    },
                },
                event_id=deterministic_id("candidate_leg", "pool_kept", lsdate, tk, side),
                ts_pt=ts,
                slate_date=lsdate,
                source="backfill:prewarm_pool",
            )
            col.add(
                "leg_decision",
                {
                    "ticker": tk,
                    "side": side,
                    "decision": "passed_gate",
                    "gate": "prewarm_pool",
                    "reason": "kept_in_pool",
                    "stage": "pool_build",
                },
                event_id=deterministic_id("leg_decision", "pool_kept", lsdate, tk, side),
                ts_pt=ts,
                slate_date=lsdate,
                source="backfill:prewarm_pool",
            )

        # Dropped legs (skipped with exact gate/reason)
        dropped_list = []
        if isinstance(d.get("dropped_detail"), dict):
            for stage, items in d["dropped_detail"].items():
                if isinstance(items, list):
                    for it in items:
                        if isinstance(it, dict):
                            it_copy = dict(it)
                            it_copy.setdefault("stage", stage)
                            dropped_list.append(it_copy)
        if isinstance(d.get("dropped"), list):
            for it in d["dropped"]:
                if isinstance(it, dict):
                    dropped_list.append(it)

        for l in dropped_list:
            tk = l.get("ticker") or l.get("market_ticker")
            side = str(l.get("side") or "").lower()
            if not tk or not side:
                continue
            lsdate = slate_date_from_ticker(tk) or (d.get("slate_dates") or [None])[0]
            stage = str(l.get("stage") or l.get("drop_stage") or "pool_drop")
            from .pool_capture import reason_of
            reason = reason_of(l, stage)
            sf_rec = sf.get((tk, side), {})
            col.add(
                "candidate_leg",
                {
                    "ticker": tk,
                    "side": side,
                    "sport": sport_from_ticker(tk, l.get("sport")),
                    "market_group": market_group_from_ticker(tk, l.get("kind")),
                    "line": l.get("line") if l.get("line") is not None else l.get("floor_strike"),
                    "main_line": sf_rec.get("main_line"),
                    "model_p": l.get("model_p"),
                    "p_cal": l.get("p_cal") if l.get("p_cal") is not None else l.get("p_recal"),
                    "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                    "bid": l.get("side_bid") if l.get("side_bid") is not None else l.get("bid"),
                    "model_source": l.get("prob_source") or l.get("model_source"),
                    "side_first_lean": sf_rec.get("main_line_lean"),
                    "side_first_status": sf_rec.get("side_first_status"),
                    "side_first_compliant": sf_rec.get("compliant"),
                    "protected": bool("PROT" in str(tk).upper()),
                },
                event_id=deterministic_id("candidate_leg", "pool_drop", lsdate, tk, side),
                ts_pt=ts,
                slate_date=lsdate,
                source="backfill:prewarm_pool",
            )
            col.add(
                "leg_decision",
                {
                    "ticker": tk,
                    "side": side,
                    "decision": "skipped",
                    "gate": stage,
                    "reason": reason,
                    "stage": stage,
                },
                event_id=deterministic_id("leg_decision", "pool_drop", lsdate, tk, side, stage),
                ts_pt=ts,
                slate_date=lsdate,
                source="backfill:prewarm_pool",
            )


def _backfill_grader_outcomes(root: Path, col: _Collector) -> None:
    # 1. results_cache.json
    for cache_p in (
        root / "research" / "accel" / "grader" / "results_cache.json",
        root / "research" / "accel" / "market_results.json",
    ):
        if not cache_p.exists():
            continue
        try:
            cache = json.loads(cache_p.read_text(errors="replace"))
        except Exception:
            continue
        if not isinstance(cache, dict):
            continue
        ts = _ts_from_mtime(cache_p)
        for tk, info in cache.items():
            res = info.get("result") if isinstance(info, dict) else info
            res_s = str(res or "").lower()
            if res_s not in ("yes", "no", "void", "scalar"):
                continue
            sdate = slate_date_from_ticker(tk)
            for side in ("yes", "no"):
                grade = "void" if res_s == "void" else "scalar" if res_s == "scalar" else ("hit" if res_s == side else "miss")
                col.add(
                    "outcome",
                    {
                        "entity_type": "leg",
                        "ticker": tk,
                        "side": side,
                        "result": grade,
                        "kalshi_result": res_s,
                        "graded_at": ts,
                        "grade_source": f"kalshi_cache:{cache_p.name}",
                    },
                    event_id=deterministic_id("outcome", "kalshi_cache", tk, side, res_s),
                    ts_pt=ts,
                    slate_date=sdate,
                    source="backfill:grader_cache",
                )

    # 2. leg_grades_latest.json
    lg_p = root / "research" / "accel" / "grader" / "leg_grades_latest.json"
    if lg_p.exists():
        try:
            lg = json.loads(lg_p.read_text(errors="replace"))
        except Exception:
            lg = {}
        ts = _ts_from_mtime(lg_p)
        if isinstance(lg, dict):
            for k, v in lg.items():
                if not isinstance(v, dict):
                    continue
                g = str(v.get("grade") or "").lower()
                if g not in ("hit", "miss", "void", "scalar"):
                    continue
                tk = v.get("ticker")
                side = str(v.get("side") or "").lower()
                if not tk or not side:
                    continue
                col.add(
                    "outcome",
                    {
                        "entity_type": "leg",
                        "ticker": tk,
                        "side": side,
                        "ticket_id": v.get("receipt"),
                        "result": g,
                        "graded_at": ts,
                        "grade_source": "auto_grader:leg_grades_latest",
                    },
                    event_id=deterministic_id("outcome", "auto_grader", tk, side, g),
                    ts_pt=ts,
                    slate_date=v.get("slate") or slate_date_from_ticker(tk),
                    source="backfill:auto_grader",
                )


def _backfill_cashout_shadow(root: Path, col: _Collector) -> None:
    p = root / "research" / "live_tracker" / "cashout_thesis_recommendations.json"
    if not p.exists():
        return
    try:
        d = json.loads(p.read_text(errors="replace"))
    except Exception:
        return
    ts = (d.get("generated_pt") if isinstance(d, dict) else None) or _ts_from_mtime(p)
    items = d if isinstance(d, list) else (d.get("recommendations") or d.get("tickets") or d.get("rows") or [])
    if not isinstance(items, list):
        return
    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        tid = str(it.get("ticket_id") or it.get("ticket") or it.get("tag") or f"idx_{idx}")
        col.add(
            "cashout_shadow",
            {
                "ticket_id": tid,
                "recommendation": it.get("recommendation") or it.get("action") or it.get("decision"),
                "rule_version": it.get("rule_version") or (d.get("rule_version") if isinstance(d, dict) else "H9"),
                "reason": it.get("reason") or it.get("rationale"),
                "current_quote": it.get("current_quote") or it.get("quote_usd") or it.get("cashout_value"),
                "max_payout": it.get("max_payout"),
                "stake": it.get("stake") or it.get("cost"),
                "dead_leg": it.get("dead_leg"),
                "ev_hold": it.get("ev_hold"),
                "ev_sell": it.get("ev_sell"),
            },
            event_id=deterministic_id("cashout_shadow", tid, ts[:16], it.get("recommendation") or it.get("action")),
            ts_pt=ts,
            slate_date=it.get("slate_date") or str(ts)[:10],
            source="backfill:cashout_thesis",
        )



    # 2. research/cashout_thesis/timeline_scores.json (historical shadow evaluations)
    ts_p = root / "research" / "cashout_thesis" / "timeline_scores.json"
    if ts_p.exists():
        try:
            td = json.loads(ts_p.read_text(errors="replace"))
        except Exception:
            td = {}
        rules = td.get("rules") if isinstance(td, dict) else {}
        if isinstance(rules, dict):
            for rname, rdata in rules.items():
                if not isinstance(rdata, dict):
                    continue
                for idx, it in enumerate(rdata.get("rows") or []):
                    if not isinstance(it, dict):
                        continue
                    tid = str(it.get("ticket") or it.get("ticket_id") or f"idx_{idx}")
                    its = it.get("ts_pt") or _ts_from_mtime(ts_p)
                    col.add(
                        "cashout_shadow",
                        {
                            "ticket_id": tid,
                            "recommendation": "sell" if it.get("fired") else "hold",
                            "rule_version": rname,
                            "reason": it.get("reason") or it.get("thesis"),
                            "current_quote": it.get("net"),
                            "max_payout": it.get("hold_paid"),
                            "ev_hold": it.get("hold_paid"),
                            "ev_sell": it.get("net"),
                        },
                        event_id=deterministic_id("cashout_shadow", "timeline", rname, tid, idx),
                        ts_pt=its,
                        slate_date=str(its)[:10],
                        source="backfill:cashout_timeline_scores",
                    )


def _backfill_cashout_daemon(root: Path, col: _Collector) -> None:
    p = root / "research" / "cashout_thesis" / "decisions.jsonl"
    if not p.exists():
        return
    from .lane_hooks import cashout_envelope
    with open(p, errors="replace") as f:
        for line in f:
            try:
                rec = json.loads(line)
                if not isinstance(rec, dict) or not rec.get("ts_pt"):
                    continue
                env = cashout_envelope(rec, live=False)
            except (ValueError, TypeError, AttributeError):
                continue
            eid = env["event_id"]
            if eid not in col.seen:
                col.seen.add(eid)
                col.envelopes.append(env)
                col.counts["cashout_shadow"] += 1


def _backfill_research_tests(root: Path, col: _Collector, max_exp_rows: int = 50000) -> None:
    # 1. research/freebuff_runs/experiment_log.jsonl
    exp_p = root / "research" / "freebuff_runs" / "experiment_log.jsonl"
    if exp_p.exists():
        count = 0
        with open(exp_p, "r", errors="replace") as fh:
            for idx, line in enumerate(fh, 1):
                if count >= max_exp_rows:
                    break
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                ts = r.get("ts_pt") or _ts_from_mtime(exp_p)
                col.add(
                    "research_test",
                    {
                        "study_id": r.get("study_id"),
                        "variant_id": r.get("variant_id"),
                        "family": r.get("family"),
                        "status": r.get("status"),
                        "n": r.get("n"),
                        "brier": r.get("brier"),
                        "roi_post_fee": r.get("roi_post_fee"),
                        "p_value": r.get("p_value"),
                        "bh_pass": r.get("bh_pass"),
                        "ledger_path": "research/freebuff_runs/experiment_log.jsonl",
                    },
                    event_id=deterministic_id("research_test", "exp_log", idx, r.get("study_id"), r.get("variant_id")),
                    ts_pt=ts,
                    source="backfill:experiment_log",
                )
                count += 1

    # 2. multiple_testing_ledger.csv files
    for csv_p in sorted(root.glob("research/**/*multiple_testing_ledger*.csv")):
        ts = _ts_from_mtime(csv_p)
        rel = str(csv_p.relative_to(root))
        try:
            with open(csv_p, "r", errors="replace", newline="") as fh:
                reader = csv.DictReader(fh)
                for idx, r in enumerate(reader, 1):
                    col.add(
                        "research_test",
                        {
                            "study_id": r.get("study_id") or r.get("study") or csv_p.parent.name,
                            "variant_id": r.get("variant_id") or r.get("variant") or r.get("hypothesis") or f"row_{idx}",
                            "family": r.get("family") or r.get("sport"),
                            "status": r.get("status") or r.get("decision") or r.get("verdict"),
                            "n": r.get("n") or r.get("n_obs"),
                            "brier": r.get("brier"),
                            "roi_post_fee": r.get("roi_post_fee") or r.get("roi"),
                            "p_value": r.get("p_value") or r.get("p_val"),
                            "bh_pass": 1 if str(r.get("bh_pass") or r.get("bh_rejected") or "").lower() in ("1", "true", "yes") else 0,
                            "ledger_path": rel,
                        },
                        event_id=deterministic_id("research_test", "mt_csv", rel, idx),
                        ts_pt=ts,
                        source="backfill:mt_ledger_csv",
                    )
        except Exception:
            continue



    # 3. multiple_testing_ledger*.jsonl files
    for jp in sorted(root.glob("research/**/*multiple_testing_ledger*.jsonl")):
        ts = _ts_from_mtime(jp)
        rel = str(jp.relative_to(root))
        try:
            for idx, line in enumerate(jp.read_text(errors="replace").splitlines(), 1):
                if not line.strip():
                    continue
                r = json.loads(line)
                if not isinstance(r, dict):
                    continue
                col.add(
                    "research_test",
                    {
                        "study_id": r.get("study_id") or r.get("study") or jp.parent.name,
                        "variant_id": r.get("variant_id") or r.get("rule") or r.get("hypothesis") or f"row_{idx}",
                        "family": r.get("family") or r.get("sport"),
                        "status": r.get("status") or r.get("verdict") or ("pass" if r.get("bh_pass") else "tested"),
                        "n": r.get("n") or r.get("n_tickets"),
                        "brier": r.get("brier"),
                        "roi_post_fee": r.get("roi_post_fee") or r.get("mean_delta"),
                        "p_value": r.get("p_value") or r.get("boot_p"),
                        "bh_pass": 1 if (r.get("bh_pass") or r.get("bh_pass_q10")) else 0,
                        "ledger_path": rel,
                    },
                    event_id=deterministic_id("research_test", "mt_jsonl", rel, idx),
                    ts_pt=r.get("ts_pt") or ts,
                    source="backfill:mt_ledger_jsonl",
                )
        except Exception:
            continue


def _backfill_compute_and_agents(root: Path, col: _Collector) -> None:
    # 1. Claude architect runs.jsonl
    cla_p = root / "research" / "claude_architect" / "runs.jsonl"
    if cla_p.exists():
        with open(cla_p, "r", errors="replace") as fh:
            for idx, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("event") not in ("end", "recover"):
                    continue
                ts = r.get("ts_pt") or now_pt_iso()
                col.add(
                    "compute_usage",
                    {
                        "lane": "claude",
                        "job_id": r.get("id"),
                        "status": r.get("outcome") or r.get("subtype") or ("ok" if r.get("rc") == 0 else "err"),
                        "duration_s": r.get("duration_s"),
                        "cost_usd": r.get("total_cost_usd"),
                        "model": r.get("model"),
                    },
                    event_id=deterministic_id("compute_usage", "claude_runs", idx, r.get("id")),
                    ts_pt=ts,
                    source="backfill:claude_architect",
                )

    # 2. LLM routine dispatcher ledger
    disp_p = root / "research" / "ops" / "llm_routine_dispatcher" / "dispatch_ledger.jsonl"
    if disp_p.exists():
        with open(disp_p, "r", errors="replace") as fh:
            for idx, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                ts = r.get("at") or now_pt_iso()
                col.add(
                    "agent_action",
                    {
                        "agent": str(r.get("lane") or "dispatcher"),
                        "action_type": "routine_run",
                        "ref_id": r.get("job") or r.get("slot"),
                        "summary": f"{r.get('slot')} -> {r.get('result')}",
                        "status": r.get("result"),
                    },
                    event_id=deterministic_id("agent_action", "dispatch", idx, r.get("job")),
                    ts_pt=ts,
                    source="backfill:dispatch_ledger",
                )
                col.add(
                    "compute_usage",
                    {
                        "lane": str(r.get("lane") or "unknown").lower(),
                        "job_id": r.get("job"),
                        "status": r.get("result"),
                    },
                    event_id=deterministic_id("compute_usage", "dispatch", idx, r.get("job")),
                    ts_pt=ts,
                    source="backfill:dispatch_ledger",
                )

    # 3. Fleet runtime state + runpod health
    fstate_p = root / "research" / "ops" / "fleet_runtime" / "state.json"
    if fstate_p.exists():
        try:
            fs = json.loads(fstate_p.read_text(errors="replace"))
        except Exception:
            fs = {}
        ts = _ts_from_mtime(fstate_p)
        idle_map = fs.get("queue_idle_since") or {}
        refill_map = fs.get("refill_last") or {}
        for lane in sorted(set(list(idle_map.keys()) + list(refill_map.keys()))):
            idle_ep = idle_map.get(lane)
            idle_iso = dt.datetime.fromtimestamp(idle_ep, tz=PT).isoformat(timespec="seconds") if idle_ep else None
            col.add(
                "compute_usage",
                {
                    "lane": lane,
                    "status": "idle" if idle_iso else "active",
                    "idle_since": idle_iso,
                },
                event_id=deterministic_id("compute_usage", "fleet_state", lane, ts[:13]),
                ts_pt=ts,
                source="backfill:fleet_runtime",
            )

    rp_p = root / "research" / "ops" / "fleet_runtime" / "runpod_health_state.json"
    if rp_p.exists():
        try:
            rp = json.loads(rp_p.read_text(errors="replace"))
        except Exception:
            rp = {}
        ts = _ts_from_mtime(rp_p)
        col.add(
            "compute_usage",
            {
                "lane": "runpod",
                "status": str(rp.get("status") or rp.get("state") or "checked"),
            },
            event_id=deterministic_id("compute_usage", "runpod_health", ts[:13]),
            ts_pt=ts,
            source="backfill:runpod_health",
        )

    # 4. Git log -> agent_action (last 500 commits)
    try:
        proc = subprocess.run(
            ["git", "log", "-n", "500", "--date=iso-strict", "--pretty=format:%H%x1f%an%x1f%ad%x1f%s"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                parts = line.split("\x1f")
                if len(parts) != 4:
                    continue
                sha, author, cdate, subj = parts
                col.add(
                    "agent_action",
                    {
                        "agent": author,
                        "action_type": "commit",
                        "ref_id": sha[:10],
                        "summary": subj,
                        "status": "committed",
                    },
                    event_id=deterministic_id("agent_action", "git", sha[:12]),
                    ts_pt=cdate,
                    source="backfill:git_log",
                )
    except Exception:
        pass


def _backfill_reviews_and_fix_queue(root: Path, col: _Collector) -> None:
    # 1. nightly_fix_queue.md -> agent_action + review_verdict
    fq_p = root / "research" / "ops" / "nightly_fix_queue.md"
    if fq_p.exists():
        text = fq_p.read_text(errors="replace")
        blocks = re.split(r"(?m)^##\s+", text)
        ts_default = _ts_from_mtime(fq_p)
        for blk in blocks[1:]:
            lines = blk.strip().splitlines()
            if not lines:
                continue
            item_id = lines[0].strip()
            kv = {}
            for ln in lines[1:]:
                m = re.match(r"^-\s*([^:]+):\s*(.*)$", ln.strip())
                if m:
                    kv[m.group(1).strip().lower()] = m.group(2).strip()
            if not kv.get("id"):
                continue
            found_at = kv.get("found_at") or ts_default
            status = kv.get("fix status") or "open"
            col.add(
                "agent_action",
                {
                    "agent": kv.get("owner") or "pessimist",
                    "action_type": "fix_queue",
                    "ref_id": kv.get("id") or item_id,
                    "summary": kv.get("hole") or item_id,
                    "status": status,
                },
                event_id=deterministic_id("agent_action", "fix_queue", item_id, status),
                ts_pt=found_at if len(found_at) >= 10 and found_at[4] == "-" else ts_default,
                source="backfill:nightly_fix_queue",
            )
            col.add(
                "review_verdict",
                {
                    "reviewer_level": "redteam",
                    "target": kv.get("area") or item_id,
                    "verdict": status,
                    "issues_found": 1,
                    "summary": kv.get("hole") or item_id,
                },
                event_id=deterministic_id("review_verdict", "fix_queue", item_id, status),
                ts_pt=found_at if len(found_at) >= 10 and found_at[4] == "-" else ts_default,
                source="backfill:nightly_fix_queue",
            )

    # 2. Audit leg verdicts & promotion verdicts
    for vp in sorted(root.glob("research/nba_specialist/audit_*/audit_legs_verdicts.json")):
        ts = _ts_from_mtime(vp)
        try:
            d = json.loads(vp.read_text(errors="replace"))
        except Exception:
            continue
        items = d if isinstance(d, list) else (d.get("verdicts") or d.get("legs") or [])
        if isinstance(items, dict):
            items = [{"target": k, **(v if isinstance(v, dict) else {"verdict": v})} for k, v in items.items()]
        for idx, it in enumerate(items[:500]):
            if not isinstance(it, dict):
                continue
            target = str(it.get("ticker") or it.get("target") or f"{vp.parent.name}_{idx}")
            verdict = str(it.get("verdict") or it.get("status") or "reviewed")
            col.add(
                "review_verdict",
                {
                    "reviewer_level": "audit",
                    "target": target,
                    "verdict": verdict,
                    "issues_found": 1 if verdict.upper() in ("BLOCK", "REJECT", "FAIL") else 0,
                    "summary": str(it.get("reason") or it.get("note") or "")[:300],
                },
                event_id=deterministic_id("review_verdict", "nba_audit", vp.parent.name, target),
                ts_pt=ts,
                source=f"backfill:{vp.parent.name}",
            )

    pv_p = root / "research" / "bettor_society" / "round3" / "promotion_verdicts.json"
    if pv_p.exists():
        ts = _ts_from_mtime(pv_p)
        try:
            d = json.loads(pv_p.read_text(errors="replace"))
        except Exception:
            d = {}
        items = d if isinstance(d, list) else (d.get("verdicts") or [{"target": k, **(v if isinstance(v, dict) else {"verdict": v})} for k, v in d.items()])
        for idx, it in enumerate(items):
            if not isinstance(it, dict):
                continue
            target = str(it.get("strategy") or it.get("target") or f"round3_{idx}")
            verdict = str(it.get("verdict") or it.get("decision") or "reviewed")
            col.add(
                "review_verdict",
                {
                    "reviewer_level": "manager",
                    "target": target,
                    "verdict": verdict,
                    "issues_found": 0 if verdict.upper() in ("PROMOTE", "PASS", "APPROVE") else 1,
                    "summary": str(it.get("reason") or it.get("summary") or "")[:300],
                },
                event_id=deterministic_id("review_verdict", "bettor_r3", target),
                ts_pt=ts,
                source="backfill:bettor_society_r3",
            )


def run_backfill(
    root: str | Path = REPO_ROOT,
    events_dir: str | Path = DEFAULT_EVENTS_DIR,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    root_p = Path(root)
    edir = Path(events_dir)
    dpath = Path(db_path)

    # First ensure any already-written JSONL is indexed so _load_seen_ids is complete
    if edir.exists() and (any(edir.glob("*.jsonl")) or any(edir.glob("*.jsonl.gz"))):
        sync_index(edir, dpath)

    seen = _load_seen_ids(dpath)
    col = _Collector(seen)
    sf = _sf_map(root_p)

    _backfill_real_bets(root_p, col, sf)
    _backfill_combos_jsonl(root_p, col)
    _backfill_pools(root_p, col, sf)
    _backfill_grader_outcomes(root_p, col)
    _backfill_cashout_shadow(root_p, col)
    _backfill_cashout_daemon(root_p, col)
    _backfill_research_tests(root_p, col)
    _backfill_compute_and_agents(root_p, col)
    _backfill_reviews_and_fix_queue(root_p, col)

    written = emit_batch(col.envelopes, events_dir=edir, raise_on_error=True) if col.envelopes else 0
    idx_res = sync_index(edir, dpath)
    return {
        "emitted_new": written,
        "by_type": dict(col.counts),
        "index": idx_res,
    }


if __name__ == "__main__":
    print(json.dumps(run_backfill(), indent=2))

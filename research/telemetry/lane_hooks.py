"""Lightweight, non-blocking telemetry hooks for cash-out and compute lanes.

Only allowlisted metadata is recorded; prompts, arguments, errors and credentials are not copied.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import time
import uuid

from .attribution import LANE_AGENTS, normalize_agent
from .emit import emit, emit_batch
from .schema import PT, build_envelope, deterministic_id, slate_date_from_ticker


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _time(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return dt.datetime.fromtimestamp(v, tz=PT).isoformat(timespec="seconds")
    return dt.datetime.now(PT).isoformat(timespec="seconds")


def cashout_envelope(rec, *, live=True):
    raw_ticket = str(rec.get("ticket") or rec.get("ticket_id") or "")
    ticket_id = raw_ticket.split(" · ")[0].strip() or raw_ticket
    ts = rec.get("ts_pt") or _time(None)
    legs = rec.get("legs") if isinstance(rec.get("legs"), list) else []
    reasons = rec.get("reasons") or rec.get("reason") or ""
    if isinstance(reasons, list):
        reasons = "; ".join(str(x) for x in reasons)
    dead = rec.get("dead_legs") or []
    if not dead:
        dead = [l.get("ticker") for l in legs if isinstance(l, dict) and l.get("state") == "lost"]
    dates = [slate_date_from_ticker(l.get("ticker")) for l in legs if isinstance(l, dict)]
    dates = [d for d in dates if d]
    payload = {
        "ticket_id": ticket_id,
        "ticket_label": raw_ticket,
        "market_ticker": rec.get("ticker"),
        "recommendation": rec.get("decision"),
        "rule_version": rec.get("rule_version") or "cashout_thesis_shadow",
        "reason": reasons,
        "reason_code": rec.get("reason_code"),
        "current_quote": _num(rec.get("sell_net")),
        "sell_bid": _num(rec.get("sell_bid")),
        "sell_source": rec.get("sell_source"),
        "max_payout": _num(rec.get("payout")),
        "stake": _num(rec.get("stake")),
        "dead_leg": ",".join(str(x) for x in dead) if isinstance(dead, list) and dead else (dead or None),
        "ev_hold": _num(rec.get("hold_ev")),
        "ev_sell": _num(rec.get("sell_net")),
        "model_ticket_p": _num(rec.get("our_ticket_p")),
        "tracker_stale": rec.get("tracker_stale"),
        "thesis": rec.get("thesis"),
        "weakest_leg": rec.get("weakest_leg"),
        "near_max": rec.get("near_max"),
        "legs": legs,
        "candidates": rec.get("candidates"),
        "shadow": True,
        "agent": "Live Tracker",
        "agent_attribution": "inferred:cashout_shadow_daemon",
    }
    eid = deterministic_id("cashout_shadow", "shadow_daemon", raw_ticket, rec.get("ticker"), ts,
                           json.dumps(rec.get("decision"), default=str))
    return build_envelope("cashout_shadow", payload, ts_pt=ts,
                          slate_date=min(dates) if dates else str(ts)[:10],
                          source="hook:cashout_shadow" if live else "backfill:cashout_shadow_daemon",
                          event_id=eid)


def emit_cashout(rec):
    try:
        env = cashout_envelope(rec, live=True)
        # Index ignores repeated event ids; using the same id also deduplicates historical backfill.
        return emit_batch([env])
    except Exception:
        return 0


def compute_envelope(lane, job_id, *, status, duration_s=None, cost_usd=None, cost_kind=None,
                     agent=None, agent_attribution=None, ts_pt=None, event_key=None, **extra):
    lane = str(lane).lower()
    explicit = normalize_agent(agent)
    owner = explicit or LANE_AGENTS.get(lane) or "unattributed"
    payload = {
        "lane": lane,
        "job_id": str(job_id),
        "status": str(status or "unknown"),
        "outcome": str(status or "unknown"),
        "duration_s": _num(duration_s),
        "cost_usd": _num(cost_usd),
        "cost_kind": (cost_kind or "estimated") if _num(cost_usd) is not None else "unknown",
        "agent": owner,
        "agent_attribution": (agent_attribution or "explicit:agent") if explicit else
                             ("inferred:lane_owner" if lane in LANE_AGENTS else "unattributed"),
        "per_job": True,
    }
    for k, v in extra.items():
        if k not in payload:
            payload[k] = v
    ts = ts_pt or _time(None)
    eid = deterministic_id("compute_usage", "job", lane, event_key if event_key is not None else
                           f"{job_id}|{uuid.uuid4().hex}")
    return build_envelope("compute_usage", payload, ts_pt=ts, source="hook:compute:" + lane, event_id=eid)


def emit_compute(**kw):
    try:
        return emit_batch([compute_envelope(**kw)])
    except Exception:
        return 0


def emit_batch_compute(lane, summary):
    """One event per job in an Agent37 or Runpod batch summary."""
    try:
        import os
        jobs = summary.get("jobs") or []
        batch = str(summary.get("batch_id") or uuid.uuid4().hex)
        pending = set(summary.get("_telemetry_skip") or [])
        included = [j for i, j in enumerate(jobs) if isinstance(j, dict) and i not in pending]
        batch_cost = _num(summary.get("estimated_cost_usd"))
        durations = [_num(j.get("job_seconds")) if _num(j.get("job_seconds")) is not None
                     else _num(j.get("runtime_seconds")) for j in included]
        total_duration = sum(d for d in durations if d is not None and d > 0)
        envs = []
        for pos, j in enumerate(included):
            duration = durations[pos]
            duration_kind = "job" if _num(j.get("job_seconds")) is not None else "runtime"
            if duration is None and len(included) == 1:
                duration = _num(summary.get("runtime_seconds"))
                duration_kind = "batch"
            if duration is None:
                duration_kind = "unknown"
            cost = _num(j.get("estimated_cost_usd"))
            cost_kind = "estimated"
            if cost is None and batch_cost is not None and included:
                # Shared pod: allocate its whole cost across jobs without exceeding the batch total.
                active = [k for k, x in enumerate(included) if x.get("status") != "not_started"]
                if not active:
                    active = list(range(len(included)))
                if pos in active:
                    if total_duration > 0:
                        active_total = sum((durations[k] or 0) for k in active)
                        weight = ((durations[pos] or 0) / active_total) if active_total else 1 / len(active)
                    else:
                        weight = 1 / len(active)
                    cost = round(batch_cost * weight, 8)
                else:
                    cost = 0.0
                cost_kind = "estimated_allocation"
            agent = j.get("agent") or summary.get("agent") or os.environ.get("TELEMETRY_AGENT")
            idx = j.get("index", pos)
            envs.append(compute_envelope(
                lane, f"{batch}:{idx}",
                status=j.get("status") or "unknown",
                duration_s=duration,
                cost_usd=cost,
                cost_kind=cost_kind if cost is not None else None,
                agent=agent,
                event_key=f"{batch}:{idx}",
                batch_id=batch,
                job_name=j.get("name"),
                exit_code=j.get("exit_code"),
                duration_kind=duration_kind,
                batch_runtime_seconds=_num(summary.get("runtime_seconds")),
                batch_cost_usd=batch_cost,
                deleted=j.get("deleted"),
            ))
        return emit_batch(envs) if envs else 0
    except Exception:
        return 0


def emit_daex(name, cur, elapsed, now=None):
    try:
        cur = cur or {}
        status = cur.get("status")
        outcome = "completed" if status == "active" else str(status or "completed")
        return emit_compute(
            lane="daex",
            job_id=cur.get("task"),
            status=outcome,
            duration_s=elapsed,
            cost_usd=_num(cur.get("cost_usd")),
            cost_kind="reported" if _num(cur.get("cost_usd")) is not None else None,
            agent=cur.get("agent"),
            ts_pt=_time(now),
            event_key=f"{cur.get('task')}|{cur.get('sent_at')}",
            worker=name,
            completion_evidence="cloud_chat_idle",
        )
    except Exception:
        return 0


def emit_freebuff(data):
    try:
        state = str(data.get("state") or "")
        if state in ("", "submitted", "running", "starting", "queued"):
            return 0
        import os
        return emit_compute(
            lane="freebuff",
            job_id=data.get("session"),
            status=state,
            duration_s=data.get("elapsed_s"),
            cost_usd=_num(data.get("cost_usd")),
            cost_kind="reported" if _num(data.get("cost_usd")) is not None else None,
            agent=os.environ.get("TELEMETRY_AGENT"),
            wallet_confirms=data.get("wallet_confirms"),
            limit_seen=data.get("limit_seen"),
            done_file_exists=data.get("done_file_exists"),
        )
    except Exception:
        return 0

"""Minimal, strictly non-blocking telemetry hooks for placer, prewarm_pool, and auto_grader.

Every hook swallows all exceptions so telemetry can NEVER block placement, pool building, or grading.
Updated 2026-12-30 (Step 2): records pregame snapshot_ts, ask, model_p, side, normalized line N,
actual skip_reason, pmf_at_n, minutes_forecast, and pre-tip injury/lineup/teammate-out status
for EVERY candidate leg (taken AND skipped).
"""
from __future__ import annotations

from pathlib import Path

from .emit import emit_batch
from .pregame_context import PregameSnapshotCache, enrich_leg_for_telemetry
from .schema import (
    build_envelope,
    deterministic_id,
    market_group_from_ticker,
    now_pt_iso,
    slate_date_from_ticker,
    sport_from_ticker,
)


def _record_tip(p, l):
    from .games import iso, leg_tips
    f = p.setdefault("features", {})
    if f.get("tip_ts"):
        f["recorded_tip_utc"] = f["tip_ts"]
        f["recorded_tip_source"] = f.get("tip_source") or "tip_ts"
        return
    if l:
        tips = leg_tips(l)
        if tips:
            f["recorded_tip_utc"] = iso(tips[0][0])
            f["recorded_tip_source"] = tips[0][1]


def emit_placer_fill(full_row: dict, legs: list[dict], slate_date: str | None = None) -> int:
    """Emit ticket, fill, and per-leg candidate_leg + leg_decision(taken) after log_fill."""
    from .pregame_full import FullPregameCache
    cache = FullPregameCache()
    try:
        ts = full_row.get("ts_pt") or now_pt_iso()
        ticket_id = str(full_row.get("ticket_id") or full_row.get("ticket") or full_row.get("tag") or "unknown")
        sdate = slate_date or full_row.get("slate_date") or str(ts)[:10]
        envs = [
            build_envelope(
                "ticket",
                {
                    "ticket_id": ticket_id,
                    "tier": full_row.get("actual_multiple_label") or full_row.get("target_multiple") or full_row.get("target_mult"),
                    "target_multiple": full_row.get("target_multiple") or full_row.get("target_mult"),
                    "n_legs": full_row.get("n_legs") or len(legs),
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
                    "quoted_multiple": full_row.get("quote_multiple") or full_row.get("fill_multiple"),
                    "filled_multiple": full_row.get("filled_mult") or full_row.get("fill_multiple"),
                    "posted_multiple": full_row.get("posted_mult"),
                    "stake": full_row.get("all_in") if full_row.get("all_in") is not None else full_row.get("stake"),
                    "fee": full_row.get("fee"),
                    "contracts": full_row.get("contracts"),
                    "decision": full_row.get("decision"),
                    "placed": bool(full_row.get("placed", True)),
                    "placer": full_row.get("placer"),
                },
                ts_pt=ts,
                slate_date=sdate,
                source="hook:fast_parlay_placer",
                event_id=deterministic_id("ticket", "live_placer", sdate, ticket_id, ts),
            ),
            build_envelope(
                "fill",
                {
                    "ticket_id": ticket_id,
                    "rfq_id": full_row.get("rfq_id"),
                    "quote_id": (full_row.get("chosen_quote") or {}).get("id") if isinstance(full_row.get("chosen_quote"), dict) else full_row.get("quote_id"),
                    "order_id": full_row.get("order_id"),
                    "market_ticker": full_row.get("market_ticker") or full_row.get("ticker"),
                    "contracts": full_row.get("contracts"),
                    "cost": full_row.get("cost"),
                    "fee": full_row.get("fee"),
                    "all_in": full_row.get("all_in") if full_row.get("all_in") is not None else full_row.get("stake"),
                    "quoted_multiple": full_row.get("quote_multiple") or full_row.get("fill_multiple"),
                    "filled_multiple": full_row.get("filled_mult") or full_row.get("fill_multiple"),
                    "fill_ratio": full_row.get("fill_to_fair"),
                    "requote_attempts": full_row.get("requote_attempts"),
                    "requote_stop_reason": full_row.get("requote_stop_reason"),
                },
                ts_pt=ts,
                slate_date=sdate,
                source="hook:fast_parlay_placer",
                event_id=deterministic_id("fill", "live_placer", sdate, ticket_id, ts),
            ),
        ]
        for l in legs:
            if not isinstance(l, dict):
                continue
            tk = l.get("ticker") or l.get("market_ticker")
            side = str(l.get("side") or "").lower()
            if not tk or not side:
                continue
            lsdate = slate_date_from_ticker(tk) or sdate
            sp = sport_from_ticker(tk, l.get("sport"))
            sf = l.get("side_first") if isinstance(l.get("side_first"), dict) else {}
            norm_line, mins_to_start, ctx = enrich_leg_for_telemetry(
                l, sport=sp, snapshot_ts=ts, skip_reason=None, cache=cache
            )
            envs.append(
                build_envelope(
                    "candidate_leg",
                    {
                        "ticker": tk,
                        "side": side,
                        "sport": sp,
                        "market_group": market_group_from_ticker(tk, l.get("kind")),
                        "line": norm_line,
                        "main_line": sf.get("main_line") or l.get("main_line"),
                        "model_p": l.get("model_p"),
                        "p_cal": l.get("p_cal") if l.get("p_cal") is not None else l.get("p_recal"),
                        "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                        "bid": l.get("side_bid") if l.get("side_bid") is not None else l.get("bid"),
                        "spread": l.get("spread"),
                        "volume": l.get("volume"),
                        "open_interest": l.get("open_interest"),
                        "minutes_to_start": mins_to_start,
                        "model_source": l.get("prob_source") or l.get("model_source"),
                        "side_first_lean": sf.get("lean"),
                        "side_first_status": sf.get("status"),
                        "side_first_compliant": True if sf.get("status") == "aligned" else (False if sf.get("status") == "rejected" else None),
                        "protected": bool(l.get("protected") or "PROT" in str(tk).upper()),
                        "features": ctx,
                    },
                    ts_pt=ts,
                    slate_date=lsdate,
                    source="hook:fast_parlay_placer",
                    event_id=deterministic_id("candidate_leg", "live_placer", sdate, ticket_id, tk, side),
                )
            )
            envs.append(
                build_envelope(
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
                    ts_pt=ts,
                    slate_date=lsdate,
                    source="hook:fast_parlay_placer",
                    event_id=deterministic_id("leg_decision", "live_placer", sdate, ticket_id, tk, side),
                )
            )
        from .attribution import explicit_agent, ticket_agent
        ticket_info = ticket_agent(full_row, "hook:fast_parlay_placer")
        originals = {}
        for l in legs:
            if isinstance(l, dict):
                originals[(str(l.get("ticker") or l.get("market_ticker")), str(l.get("side") or "").lower())] = l
        for env in envs:
            p = env["payload"]
            if env["event_type"] in ("candidate_leg", "leg_decision"):
                l = originals.get((str(p.get("ticker")), str(p.get("side"))), {})
                a, b = explicit_agent(l)
                if not a:
                    a, b = ticket_info
                p["agent"], p["agent_attribution"] = a, b
                if env["event_type"] == "candidate_leg":
                    _record_tip(p, l)
        return emit_batch(envs, raise_on_error=False)
    except Exception:
        return 0
    finally:
        cache.close()


def emit_prewarm_pool(latest: dict) -> int:
    """Emit model_run + candidate_leg + leg_decision (kept AND dropped/skipped) after prewarm_pool writes."""
    from .pregame_full import FullPregameCache
    cache = FullPregameCache()
    try:
        from .pool_capture import expand, reason_of
        latest = expand(latest)
        ts = latest.get("generated_pt") or now_pt_iso()
        slates = latest.get("slate_dates") or []
        default_slate = slates[0] if slates else str(ts)[:10]
        envs = [
            build_envelope(
                "model_run",
                {
                    "model_name": "prewarm_pool",
                    "version": "live",
                    "sport": "multi",
                    "data_freshness_s": latest.get("scan_s"),
                    "n_predictions": latest.get("model_p_legs") or latest.get("pool_legs"),
                    "status": "ok",
                    "artifacts": {"markets_scanned": latest.get("markets_scanned"), "pool_legs": latest.get("pool_legs")},
                },
                ts_pt=ts,
                slate_date=default_slate,
                source="hook:prewarm_pool",
                event_id=deterministic_id("model_run", "prewarm_live", ts),
            )
        ]
        for l in latest.get("legs") or []:
            if not isinstance(l, dict):
                continue
            tk = l.get("ticker") or l.get("market_ticker")
            side = str(l.get("side") or "").lower()
            if not tk or not side:
                continue
            lsdate = slate_date_from_ticker(tk) or default_slate
            sp = sport_from_ticker(tk, l.get("sport"))
            sf = l.get("side_first") if isinstance(l.get("side_first"), dict) else {}
            norm_line, mins_to_start, ctx = enrich_leg_for_telemetry(
                l, sport=sp, snapshot_ts=ts, skip_reason=None, cache=cache
            )
            envs.append(
                build_envelope(
                    "candidate_leg",
                    {
                        "ticker": tk,
                        "side": side,
                        "sport": sp,
                        "market_group": market_group_from_ticker(tk, l.get("kind")),
                        "line": norm_line,
                        "main_line": sf.get("main_line") or l.get("main_line"),
                        "model_p": l.get("model_p"),
                        "p_cal": l.get("p_cal") if l.get("p_cal") is not None else l.get("p_recal"),
                        "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                        "bid": l.get("side_bid") if l.get("side_bid") is not None else l.get("bid"),
                        "spread": l.get("spread"),
                        "volume": l.get("volume"),
                        "open_interest": l.get("open_interest"),
                        "minutes_to_start": mins_to_start,
                        "model_source": l.get("prob_source") or l.get("model_source"),
                        "side_first_lean": sf.get("lean"),
                        "side_first_status": sf.get("status"),
                        "side_first_compliant": True if sf.get("status") == "aligned" else (False if sf.get("status") == "rejected" else None),
                        "protected": bool(l.get("protected") or "PROT" in str(tk).upper()),
                        "features": ctx,
                    },
                    ts_pt=ts,
                    slate_date=lsdate,
                    source="hook:prewarm_pool",
                    event_id=deterministic_id("candidate_leg", "prewarm_live", lsdate, tk, side, ts[:13]),
                )
            )
            envs.append(
                build_envelope(
                    "leg_decision",
                    {
                        "ticker": tk,
                        "side": side,
                        "decision": "passed_gate",
                        "gate": "prewarm_pool",
                        "reason": "kept_in_pool",
                        "stage": "pool_build",
                    },
                    ts_pt=ts,
                    slate_date=lsdate,
                    source="hook:prewarm_pool",
                    event_id=deterministic_id("leg_decision", "prewarm_live", lsdate, tk, side, ts[:13]),
                )
            )
        dd = latest.get("dropped_detail") or {}
        if isinstance(dd, dict):
            for stage, items in dd.items():
                if not isinstance(items, list):
                    continue
                for l in items:
                    if not isinstance(l, dict):
                        continue
                    tk = l.get("ticker") or l.get("market_ticker")
                    raw_side = l.get("side")
                    side = str(raw_side).lower() if raw_side else "unknown"
                    if not tk:
                        continue
                    lsdate = slate_date_from_ticker(tk) or default_slate
                    sp = sport_from_ticker(tk, l.get("sport"))
                    skip_reason = reason_of(l, str(stage))
                    norm_line, mins_to_start, ctx = enrich_leg_for_telemetry(
                        l, sport=sp, snapshot_ts=ts, skip_reason=skip_reason, cache=cache
                    )
                    skip_model = l.get("model_p")
                    skip_model_source = l.get("prob_source") or l.get("model_source")
                    derived = ctx.pop("telemetry_model_p", None)
                    derived_source = ctx.pop("telemetry_model_source", None)
                    if derived is not None:
                        # Keep the decision-time probability intact; record any recovered value separately.
                        if skip_model is None:
                            skip_model = derived
                            skip_model_source = derived_source
                            ctx["model_p_recovered_from_pregame_data"] = True
                    from .attribution import process_agent, normalize_agent, env_agent, explicit_agent as _explicit
                    skip_agent = normalize_agent(l.get("skip_agent"))
                    skip_basis = "explicit:skip_agent"
                    if not skip_agent:
                        skip_agent, skip_basis = env_agent()
                    if skip_agent in (None, "unattributed"):
                        skip_agent, skip_basis = _explicit(latest)
                    if skip_agent in (None, "unattributed"):
                        skip_agent, skip_basis = "process:prewarm_pool", "process:prewarm_pool"
                    skip_values = {
                        "tip_ts": ctx.get("tip_ts"),
                        "line": norm_line,
                        "model_p": skip_model,
                        "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                    }
                    ctx["missing_decision_fields"] = [
                        k for k, v in skip_values.items()
                        if v is None and not (k == "line" and market_group_from_ticker(tk, l.get("kind")).endswith("moneyline"))
                    ]
                    ctx["skip_agent"] = skip_agent
                    if l.get("sharp_p") is not None:
                        ctx["sharp_p"] = l.get("sharp_p")
                    if l.get("best_p") is not None:
                        ctx["best_p"] = l.get("best_p")
                    # Emit full candidate_leg for skipped legs too (closes post-mortem gap)
                    envs.append(
                        build_envelope(
                            "candidate_leg",
                            {
                                "ticker": tk,
                                "side": side,
                                "sport": sp,
                                "market_group": market_group_from_ticker(tk, l.get("kind")),
                                "line": norm_line,
                                "model_p": skip_model,
                                "p_cal": l.get("p_cal") if l.get("p_cal") is not None else l.get("p_recal"),
                                "ask": l.get("side_ask") if l.get("side_ask") is not None else l.get("ask"),
                                "bid": l.get("side_bid") if l.get("side_bid") is not None else l.get("bid"),
                                "spread": l.get("spread"),
                                "volume": l.get("volume"),
                                "open_interest": l.get("open_interest"),
                                "minutes_to_start": mins_to_start,
                                "model_source": skip_model_source,
                                "tip_ts": ctx.get("tip_ts"),
                                "team": ctx.get("team"),
                                "player": ctx.get("player"),
                                "agent": skip_agent,
                                "agent_attribution": skip_basis,
                                "skip_agent": skip_agent,
                                "protected": bool(l.get("protected") or "PROT" in str(tk).upper()),
                                "features": ctx,
                            },
                            ts_pt=ts,
                            slate_date=lsdate,
                            source="hook:prewarm_pool_drop",
                            event_id=deterministic_id("candidate_leg", "prewarm_drop", lsdate, tk, side, stage, ts[:13]),
                        )
                    )
                    envs.append(
                        build_envelope(
                            "leg_decision",
                            {
                                "ticker": tk,
                                "side": side,
                                "decision": "skipped",
                                "gate": str(stage),
                                "reason": skip_reason,
                                "stage": str(stage),
                                "agent": skip_agent,
                                "agent_attribution": skip_basis,
                                "skip_agent": skip_agent,
                                **skip_values,
                            },
                            ts_pt=ts,
                            slate_date=lsdate,
                            source="hook:prewarm_pool",
                            event_id=deterministic_id("leg_decision", "prewarm_drop", lsdate, tk, side, stage, ts[:13]),
                        )
                    )
        from .attribution import env_agent, explicit_agent, ensure_event_agent
        originals = {}
        pool_items = list(latest.get("legs") or [])
        for l in pool_items:
            if isinstance(l, dict):
                originals[(str(l.get("ticker") or l.get("market_ticker")),
                           str(l.get("side") or "unknown").lower())] = l
        pool_agent = explicit_agent(latest)
        if not pool_agent[0]:
            ea = env_agent()
            if ea[0] != "unattributed":
                pool_agent = ea
        for i, env in enumerate(envs):
            p = env["payload"]
            skipped = env.get("source") == "hook:prewarm_pool_drop" or p.get("decision") == "skipped"
            l = originals.get((str(p.get("ticker")), str(p.get("side"))), {})
            if not skipped:
                a, b = explicit_agent(l)
                if not a:
                    a, b = pool_agent
                if not a and p.get("agent") not in (None, "unattributed"):
                    a, b = p["agent"], p.get("agent_attribution")
                if a:
                    p["agent"], p["agent_attribution"] = a, b
            if env["event_type"] == "candidate_leg":
                ctx = p.setdefault("features", {})
                derived = ctx.pop("telemetry_model_p", None)
                derived_source = ctx.pop("telemetry_model_source", None)
                if derived is not None and p.get("model_p") is None:
                    ctx["available_pregame_model_p"] = derived
                    ctx["available_pregame_model_source"] = derived_source
                _record_tip(p, {} if skipped else l)
                if not skipped and l.get("phase"):
                    ctx["phase"] = l["phase"]
            envs[i] = ensure_event_agent(env)
        if latest.get("dropped") and isinstance(latest.get("dropped"), dict):
            expected = {str(k): int(v) for k, v in latest["dropped"].items() if isinstance(v, (int, float))}
            if latest.get("tail_vet_dropped") is not None:
                expected["tail_vet"] = int(latest.get("tail_vet_dropped") or 0)
            actual = {
                str(k): len(v) for k, v in (latest.get("dropped_detail") or {}).items()
                if isinstance(v, list)
            }
            envs[0]["payload"]["artifacts"]["skipped_expected"] = expected
            envs[0]["payload"]["artifacts"]["skipped_logged"] = actual
        return emit_batch(envs, raise_on_error=False)

    except Exception:
        return 0
    finally:
        cache.close()


def emit_grader_outcomes(grades: dict) -> int:
    """Emit settled leg outcomes from auto_grader.cycle()."""
    try:
        ts = now_pt_iso()
        envs = []
        for v in (grades or {}).values():
            if not isinstance(v, dict):
                continue
            g = str(v.get("grade") or "").lower()
            if g not in ("hit", "miss", "void", "scalar"):
                continue
            tk = v.get("ticker")
            side = str(v.get("side") or "").lower()
            if not tk or not side:
                continue
            envs.append(
                build_envelope(
                    "outcome",
                    {
                        "entity_type": "leg",
                        "ticker": tk,
                        "side": side,
                        "ticket_id": v.get("receipt"),
                        "result": g,
                        "graded_at": ts,
                        "grade_source": "hook:auto_grader",
                    },
                    ts_pt=ts,
                    slate_date=v.get("slate") or slate_date_from_ticker(tk),
                    source="hook:auto_grader",
                    event_id=deterministic_id("outcome", "auto_grader", tk, side, g),
                )
            )
        return _emit_changed_grader_outcomes(envs)
    except Exception:
        return 0


def _emit_changed_grader_outcomes(envs):
    """Persist grader state so unchanged settlements are not rewritten every cycle or restart."""
    import fcntl
    import json
    import os

    from .emit import DEFAULT_EVENTS_DIR, _events_dir

    directory = _events_dir()
    directory.mkdir(parents=True, exist_ok=True)
    state_path = directory / ".grader_state.json"
    with open(directory / ".grader_state.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            state = json.loads(state_path.read_text())
            if not isinstance(state, dict):
                state = {}
        except (OSError, ValueError):
            state = {}
            if directory.resolve() == Path(DEFAULT_EVENTS_DIR).resolve():
                from .index import DEFAULT_DB_PATH, open_ro
                try:
                    conn = open_ro(DEFAULT_DB_PATH)
                    try:
                        for eid, payload in conn.execute(
                            "SELECT event_id,payload_json FROM events "
                            "WHERE event_type='outcome' AND source='hook:auto_grader' ORDER BY rowid"
                        ):
                            p = json.loads(payload)
                            state[json.dumps([p.get("ticker"), p.get("side")])] = eid
                    finally:
                        conn.close()
                except Exception:
                    state = {}

        changed = []
        updated = dict(state)
        for env in envs:
            p = env["payload"]
            key = json.dumps([p.get("ticker"), p.get("side")])
            if updated.get(key) == env["event_id"]:
                continue
            changed.append(env)
            updated[key] = env["event_id"]
        written = emit_batch(changed, raise_on_error=False) if changed else 0
        if (changed and written == len(changed)) or (not state_path.exists() and not changed):
            tmp = state_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(updated, separators=(",", ":")))
            os.replace(tmp, state_path)
        return written

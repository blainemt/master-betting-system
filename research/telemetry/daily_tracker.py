"""Daily company-wide telemetry tracker (Markdown + JSON).

Generates:
  research/telemetry/daily_tracker_<date>.md
  research/telemetry/daily_tracker_<date>.json
  research/telemetry/daily_tracker_latest.md
  research/telemetry/daily_tracker_latest.json

Read by the morning brief, nightly director review, and Sunday board meeting.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path

from .emit import REPO_ROOT
from .grade_and_join import (
    query_calibration_and_breakdowns,
    query_funnel,
    query_skipped_winners,
    query_taken_misses,
)
from .index import DEFAULT_DB_PATH, open_ro
from .schema import PT, now_pt, now_pt_iso


def _parse_fix_queue(root: Path) -> list[dict]:
    p = root / "research" / "ops" / "nightly_fix_queue.md"
    if not p.exists():
        return []
    text = p.read_text(errors="replace")
    items = []
    for blk in re.split(r"(?m)^##\s+", text)[1:]:
        lines = blk.strip().splitlines()
        if not lines:
            continue
        kv = {}
        for ln in lines[1:]:
            m = re.match(r"^-\s*([^:]+):\s*(.*)$", ln.strip())
            if m:
                kv[m.group(1).strip().lower()] = m.group(2).strip()
        if not kv.get("id"):
            continue
        items.append({
            "id": kv.get("id") or lines[0].strip(),
            "area": kv.get("area") or "",
            "hole": kv.get("hole") or "",
            "owner": kv.get("owner") or "",
            "status": kv.get("fix status") or "open",
            "found_at": kv.get("found_at") or "",
        })
    return items


def _idle_compute_snapshot(root: Path, db_path: Path) -> dict:
    lanes: dict[str, dict] = {}
    fstate_p = root / "research" / "ops" / "fleet_runtime" / "state.json"
    if fstate_p.exists():
        try:
            fs = json.loads(fstate_p.read_text(errors="replace"))
            idle_map = fs.get("queue_idle_since") or {}
            refill_map = fs.get("refill_last") or {}
            now_ep = now_pt().timestamp()
            for lane in sorted(set(list(idle_map.keys()) + list(refill_map.keys()))):
                idle_ep = idle_map.get(lane)
                lanes[lane] = {
                    "status": "idle" if idle_ep else "active",
                    "idle_minutes": round((now_ep - idle_ep) / 60.0, 1) if idle_ep else 0.0,
                    "last_refill_pt": (
                        dt.datetime.fromtimestamp(refill_map[lane], tz=PT).isoformat(timespec="seconds")
                        if refill_map.get(lane)
                        else None
                    ),
                }
        except Exception:
            pass

    rp_p = root / "research" / "ops" / "fleet_runtime" / "runpod_health_state.json"
    if rp_p.exists():
        try:
            rp = json.loads(rp_p.read_text(errors="replace"))
            lanes["runpod"] = {
                "status": str(rp.get("status") or rp.get("state") or "checked"),
                "detail": rp,
            }
        except Exception:
            pass

    if db_path.exists():
        conn = open_ro(db_path)
        try:
            rows = conn.execute(
                """
                SELECT lane, COUNT(*) AS runs, SUM(COALESCE(duration_s, 0)) AS total_s,
                       SUM(COALESCE(cost_usd, 0)) AS total_usd, MAX(ts_pt) AS last_ts
                FROM compute_usage
                GROUP BY lane
                """
            ).fetchall()
            for r in rows:
                l = r["lane"] or "unknown"
                lanes.setdefault(l, {"status": "tracked"})
                lanes[l].update({
                    "tracked_runs": r["runs"],
                    "total_duration_s": round(float(r["total_s"] or 0.0), 1),
                    "total_cost_usd": round(float(r["total_usd"] or 0.0), 2),
                    "last_event_pt": r["last_ts"],
                })
        finally:
            conn.close()
    return lanes


def _agent_activity_summary(day: str, db_path: Path) -> dict:
    if not db_path.exists():
        return {"day": day, "total_actions": 0, "by_type": {}, "by_agent": {}, "recent": []}
    conn = open_ro(db_path)
    try:
        by_type = {
            r["action_type"]: r["n"]
            for r in conn.execute(
                "SELECT action_type, COUNT(*) AS n FROM agent_actions WHERE day = ? GROUP BY action_type",
                (day,),
            ).fetchall()
        }
        by_agent = {
            r["agent"]: r["n"]
            for r in conn.execute(
                "SELECT agent, COUNT(*) AS n FROM agent_actions WHERE day = ? GROUP BY agent ORDER BY n DESC LIMIT 15",
                (day,),
            ).fetchall()
        }
        recent = [
            dict(r)
            for r in conn.execute(
                "SELECT ts_pt, agent, action_type, ref_id, status, summary FROM agent_actions WHERE day = ? ORDER BY ts_pt DESC LIMIT 15",
                (day,),
            ).fetchall()
        ]
        total = sum(by_type.values())
        return {
            "day": day,
            "total_actions": total,
            "by_type": by_type,
            "by_agent": by_agent,
            "recent": recent,
        }
    finally:
        conn.close()


def _db_event_counts(db_path: Path) -> dict:
    if not db_path.exists():
        return {}
    conn = open_ro(db_path)
    try:
        return {
            r["event_type"]: r["n"]
            for r in conn.execute("SELECT event_type, COUNT(*) AS n FROM events GROUP BY event_type ORDER BY n DESC").fetchall()
        }
    finally:
        conn.close()


def _tracking_extra(day: str, db_path: Path) -> dict:
    if not db_path.exists():
        return {}
    from collections import Counter
    from .credits import has_canonical, latest_reviews
    conn = open_ro(db_path)
    try:
        if not has_canonical(conn):
            return {}
        row = conn.execute("SELECT value FROM canonical_meta WHERE key='audit'").fetchone()
        groups = {}

        def get(agent, basis):
            basis = "explicit" if str(basis).startswith("explicit") else (
                "inferred" if str(basis).startswith("inferred") else str(basis or "unattributed"))
            k = (agent or "unattributed", basis)
            return groups.setdefault(k, {
                "agent": k[0], "basis": k[1], "taken": 0, "skipped": 0,
                "hits": 0, "graded": 0, "pnl_usd": 0.0,
            })

        for r in conn.execute(
            "SELECT agent,agent_attribution,decision,result FROM canonical_legs "
            "WHERE slate_date=? AND pregame_status='pregame'", (day,)
        ):
            g = get(r["agent"], r["agent_attribution"])
            g["taken" if r["decision"] == "taken" else "skipped"] += 1
            if r["result"] in ("hit", "miss"):
                g["graded"] += 1
                g["hits"] += int(r["result"] == "hit")
        for r in conn.execute(
            "SELECT agent,agent_attribution,pnl FROM canonical_tickets WHERE status='placed' AND slate_date=?",
            (day,),
        ):
            g = get(r["agent"], r["agent_attribution"])
            g["pnl_usd"] = round(g["pnl_usd"] + float(r["pnl"] or 0), 2)
        reviews = Counter()
        for r in latest_reviews(conn):
            if r.get("day") == day:
                reviews[f"{r['reviewer_level']}:{r['verdict']}"] += 1
        return {
            "deduplication_audit": json.loads(row[0]) if row else {},
            "reviews_day": dict(reviews),
            "credited_agents_day": sorted(groups.values(), key=lambda x: (-(x["taken"] + x["skipped"]), x["agent"])),
        }
    finally:
        conn.close()


def _fmt_bucket(b: dict) -> str:
    if not b or b.get("total", 0) == 0:
        return "0"
    g = b.get("graded", 0)
    if g == 0:
        return f"{b['total']} (0 graded)"
    hr = b.get("hit_rate")
    hr_s = f"{100.0 * hr:.1f}%" if hr is not None else "n/a"
    mp = b.get("mean_pred")
    mp_s = f", pred {100.0 * mp:.1f}%" if mp is not None else ""
    return f"{b['hits']}/{g} ({hr_s}{mp_s})"


def build_daily_tracker(
    date_str: str | None = None,
    *,
    root: str | Path = REPO_ROOT,
    db_path: str | Path = DEFAULT_DB_PATH,
    out_dir: str | Path | None = None,
) -> dict:
    root_p = Path(root)
    dpath = Path(db_path)
    day = date_str or now_pt().date().isoformat()
    target_dir = Path(out_dir) if out_dir else (root_p / "research" / "telemetry")
    target_dir.mkdir(parents=True, exist_ok=True)

    funnel_day = query_funnel(day, db_path=dpath) if dpath.exists() else {}
    funnel_all = query_funnel(None, db_path=dpath) if dpath.exists() else {}
    cal_day = query_calibration_and_breakdowns(day, db_path=dpath) if dpath.exists() else {}
    cal_all = query_calibration_and_breakdowns(None, db_path=dpath) if dpath.exists() else {}
    skipped_winners = query_skipped_winners(day, db_path=dpath, limit=25) if dpath.exists() else []
    taken_misses = query_taken_misses(day, db_path=dpath, limit=25) if dpath.exists() else []
    compute = _idle_compute_snapshot(root_p, dpath)
    agents = _agent_activity_summary(day, dpath)
    fix_queue = _parse_fix_queue(root_p)
    open_fixes = [f for f in fix_queue if "fixed" not in f["status"].lower()]
    event_counts = _db_event_counts(dpath)

    summary = {
        "schema_version": "1.0",
        "date": day,
        "generated_pt": now_pt_iso(),
        "event_store_counts": event_counts,
        "funnel_day": funnel_day,
        "funnel_all_time": funnel_all,
        "calibration_day": cal_day,
        "calibration_all_time": cal_all,
        "skipped_winners_day": skipped_winners,
        "taken_misses_day": taken_misses,
        "compute_lanes": compute,
        "agent_activity_day": agents,
        "fix_queue": {
            "total": len(fix_queue),
            "open_count": len(open_fixes),
            "open_items": open_fixes,
            "all_items": fix_queue,
        },
    }

    lines = [
        f"# Daily Telemetry Tracker - {day}",
        "",
        f"Generated: {summary['generated_pt']} PT | Total indexed events: {sum(event_counts.values()):,}",
        "",
        "## 1. Funnel (Candidates -> Passed Gate -> Placed -> Filled -> Hit)",
        "",
        "Taken and skipped hit rates below use verified pregame legs in the inclusive 0.85–0.95 ask band.",
        "",
        "| Scope | Candidates | Passed Gate | Placed Legs | Tickets Placed | Fills | Stake ($) | Taken Hit Rate | Skipped Hit Rate |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for label, fn in ((f"Slate {day}", funnel_day), ("All-Time", funnel_all)):
        if not fn:
            continue
        t_hr = (
            f"{fn['hit_taken_legs']}/{fn['graded_taken_legs']} ({100*fn['hit_taken_legs']/fn['graded_taken_legs']:.1f}%)"
            if fn.get("graded_taken_legs") else "0 graded"
        )
        s_hr = (
            f"{fn['hit_skipped_legs']}/{fn['graded_skipped_legs']} ({100*fn['hit_skipped_legs']/fn['graded_skipped_legs']:.1f}%)"
            if fn.get("graded_skipped_legs") else "0 graded"
        )
        stake_s = f"${fn['total_stake_usd']:.2f}"
        lines.append(
            f"| {label} | {fn['candidates']} | {fn['passed_gate']} | {fn['placed_legs']} | {fn['tickets_placed']} | {fn['fills']} | {stake_s} | {t_hr} | {s_hr} |"
        )

    for title, cal in ((f"Slate {day}", cal_day), ("All-Time", cal_all)):
        if not cal:
            continue
        ov = cal.get("overall") or {}
        if cal.get("by_ask_band") is not None:
            lines += [
                "", f"## Ask-Band Comparison ({title})", "",
                "Only verified pregame snapshots are included. Each ticker and side counts once. "
                "Legs from the same game are correlated; game counts are shown in the JSON report.",
                "",
                "| Pregame ask | Group | Taken | Skipped | Taken mean ask | Skipped mean ask |",
                "|---|---|---|---|---|---|",
            ]
            labels = {
                "0.85-0.95": ("0.85–0.95", "Main comparison"),
                "below_0.85": ("Below 0.85", "Outside current band"),
                "above_0.95": ("Above 0.95", "Above price cap"),
                "no_ask": ("No ask", "No recorded price"),
            }
            def price(b):
                return f"{b['mean_ask']:.3f}" if b.get("mean_ask") is not None else "n/a"
            for k, v in cal["by_ask_band"].items():
                label, group = labels.get(k, (k, ""))
                lines.append(
                    f"| {label} | {group} | {_fmt_bucket(v['taken'])} | {_fmt_bucket(v['skipped'])} | "
                    f"{price(v['taken'])} | {price(v['skipped'])} |"
                )
            excluded = cal.get("excluded_timing") or {}
            lines += ["", "Excluded from pregame comparisons:"]
            for k, v in excluded.items():
                lines.append(f"- {k}: taken {v['taken']['total']}, skipped {v['skipped']['total']}")
            if not excluded:
                lines.append("- none")
        lines += [
            "",
            f"## 2. Hit Rate & Calibration ({title}) — pregame ask 0.85–0.95",
            "",
            f"- **Taken:** {_fmt_bucket(ov.get('taken'))} | Brier: {ov.get('taken', {}).get('brier')}",
            f"- **Skipped:** {_fmt_bucket(ov.get('skipped'))} | Brier: {ov.get('skipped', {}).get('brier')}",
            f"- **Overall ECE:** {ov.get('ece')}",
            "",
            "### By Probability Band",
            "",
            "| Band | Taken | Skipped |",
            "|---|---|---|",
        ]
        for k, v in (cal.get("by_band") or {}).items():
            lines.append(f"| {k} | {_fmt_bucket(v['taken'])} | {_fmt_bucket(v['skipped'])} |")

        if cal.get("by_probability_source"):
            lines += ["", "### By Probability Source (0.85–0.95)", "", "| Source | Taken | Skipped |", "|---|---|---|"]
            for k, v in cal["by_probability_source"].items():
                lines.append(f"| {k} | {_fmt_bucket(v['taken'])} | {_fmt_bucket(v['skipped'])} |")
        if cal.get("by_postgame_condition") or cal.get("box_coverage"):
            lines += [
                "", "### Post-game Conditions (0.85–0.95)", "",
                f"Box-score coverage: {json.dumps(cal.get('box_coverage') or {})}. "
                "These conditions describe what happened; they are not pregame features.",
                "", "| Condition | Taken | Skipped |", "|---|---|---|",
            ]
            for k, v in (cal.get("by_postgame_condition") or {}).items():
                lines.append(f"| {k} | {_fmt_bucket(v['taken'])} | {_fmt_bucket(v['skipped'])} |")

        lines += ["", "### By Sport", "", "| Sport | Taken | Skipped |", "|---|---|---|"]
        for k, v in (cal.get("by_sport") or {}).items():
            lines.append(f"| {k} | {_fmt_bucket(v['taken'])} | {_fmt_bucket(v['skipped'])} |")

        lines += ["", "### By Market", "", "| Market | Taken | Skipped |", "|---|---|---|"]
        for k, v in (cal.get("by_market") or {}).items():
            lines.append(f"| {k} | {_fmt_bucket(v['taken'])} | {_fmt_bucket(v['skipped'])} |")

    lines += [
        "",
        f"## 3. Skipped Winners & Taken Misses ({day})",
        "",
        f"- **Skipped winners ({len(skipped_winners)} shown):**",
    ]
    for w in skipped_winners[:10]:
        pred = w["p_cal"] if w["p_cal"] is not None else w["model_p"]
        lines.append(
            f"  - {w['ticker']} ({w['side']}, {w['sport']} {w['market_group']}) pred={pred} ask={w['ask']} gate={w['skip_gate'] or w['decision']} reason={w['skip_reason']}"
        )
    lines.append(f"- **Taken misses ({len(taken_misses)} shown):**")
    for m in taken_misses[:10]:
        pred = m["p_cal"] if m["p_cal"] is not None else m["model_p"]
        lines.append(
            f"  - {m['ticker']} ({m['side']}, {m['sport']} {m['market_group']}) pred={pred} ask={m['ask']} ticket={m['ticket_id']}"
        )

    lines += [
        "",
        "## 4. Compute Lanes & Idle Status",
        "",
        "| Lane | Status | Idle (min) | Tracked Runs | Total Cost ($) | Last Event (PT) |",
        "|---|---|---:|---:|---:|---|",
    ]
    for lane, info in sorted(compute.items()):
        lines.append(
            f"| {lane} | {info.get('status', 'unknown')} | {info.get('idle_minutes', '-')} | {info.get('tracked_runs', 0)} | {info.get('total_cost_usd', 0.0):.2f} | {info.get('last_event_pt') or info.get('last_refill_pt') or '-'} |"
        )

    lines += [
        "",
        f"## 5. Agent Activity ({day})",
        "",
        f"- Total actions logged: **{agents['total_actions']}** | By type: {json.dumps(agents['by_type'])}",
        f"- Top agents: {json.dumps(agents['by_agent'])}",
    ]

    extra = _tracking_extra(day, dpath)
    summary.update(extra)
    if extra:
        au = extra.get("deduplication_audit") or {}
        lines += [
            "",
            "## Audit, Reviews & Attribution",
            "",
            f"- Ticket events: {au.get('raw_ticket_events', 0):,}; fill events: {au.get('raw_fill_events', 0):,}; "
            f"unique placed tickets: {(au.get('canonical_ticket_status') or {}).get('placed', 0):,}; "
            f"unique fills: {au.get('canonical_fills', 0):,} (all time).",
            f"- Candidate events: {au.get('raw_candidate_events', 0):,}; unique ticker/side legs: {au.get('canonical_legs', 0):,}.",
            f"- Review verdicts on {day}: {json.dumps(extra.get('reviews_day') or {})}",
            "",
            "| Agent | Attribution basis | Taken legs | Skipped legs | Graded hits | Settled ticket P&L ($) |",
            "|---|---|---:|---:|---:|---:|",
        ]
        for a in extra.get("credited_agents_day") or []:
            lines.append(
                f"| {a['agent']} | {a['basis']} | {a['taken']} | {a['skipped']} | "
                f"{a['hits']}/{a['graded']} | {a['pnl_usd']:.2f} |"
            )
        lines += ["", "Full credited results: research/telemetry/credited_results.jsonl."]

    lines += [
        "",
        "## 6. Open Fix Queue",
        "",
        f"- Open items: **{len(open_fixes)}** / {len(fix_queue)} total",
    ]
    for item in open_fixes:
        lines.append(f"  - **{item['id']}** [{item['status']}] ({item['owner']}): {item['hole'][:160]}")
    if not open_fixes:
        lines.append("  - None (all queued items verified fixed).")

    md_text = "\n".join(lines) + "\n"

    def _atomic(path: Path, content: str) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(content)
        os.replace(tmp, path)

    json_path = target_dir / f"daily_tracker_{day}.json"
    md_path = target_dir / f"daily_tracker_{day}.md"
    _atomic(json_path, json.dumps(summary, indent=2, default=str))
    _atomic(md_path, md_text)
    _atomic(target_dir / "daily_tracker_latest.json", json.dumps(summary, indent=2, default=str))
    _atomic(target_dir / "daily_tracker_latest.md", md_text)

    return {
        "date": day,
        "md_path": str(md_path),
        "json_path": str(json_path),
        "event_counts": event_counts,
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    args = ap.parse_args()
    print(json.dumps(build_daily_tracker(args.date), indent=2))

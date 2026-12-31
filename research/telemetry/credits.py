"""File export of deduplicated credited results for consumers that never open databases."""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from .attribution import UNATTRIBUTED, path_agent
from .emit import REPO_ROOT
from .index import DEFAULT_DB_PATH, open_ro
from .schema import now_pt_iso


def attribution_overlay(conn):
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='attribution_backfill'"
    ).fetchone()
    if not exists:
        return {}
    return {k: (a, b) for k, a, b in conn.execute(
        "SELECT record_key,agent,agent_attribution FROM attribution_backfill")}


def has_canonical(conn):
    return bool(conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='canonical_legs'"
    ).fetchone())


def latest_reviews(conn):
    out = {}
    for r in conn.execute(
        "SELECT event_id,ts_pt,day,payload_json FROM events WHERE event_type='review_verdict' "
        "AND source IN ('review:manager','review:director','review:vp','review:board') ORDER BY rowid"
    ):
        p = json.loads(r["payload_json"])
        p = dict(p, event_id=r["event_id"], ts_pt=r["ts_pt"], day=r["day"])
        out[p.get("review_item") or r["event_id"]] = p
    return list(out.values())


def research_summary(conn):
    """Count research tests after collapsing copied ledger rows."""
    total = conn.execute("SELECT COUNT(*) FROM research_tests").fetchone()[0]
    sql = """
    SELECT COUNT(*) FROM (
      SELECT 1 FROM research_tests
      GROUP BY study_id, variant_id, family, status, n, brier, roi_post_fee, p_value, bh_pass
    )"""
    unique = conn.execute(sql).fetchone()[0]
    return {"raw_events": total, "unique_tests": unique, "duplicate_events": total - unique}


def export_credits(root=REPO_ROOT, db_path=DEFAULT_DB_PATH, out_dir=None, *, include_research_summary=True):
    root = Path(root)
    target = Path(out_dir) if out_dir else root / "research/telemetry"
    target.mkdir(parents=True, exist_ok=True)
    conn = open_ro(db_path)
    rows = []
    try:
        if not has_canonical(conn):
            raise RuntimeError("canonical telemetry tables have not been built")
        for r in conn.execute(
            "SELECT * FROM canonical_legs WHERE result IN ('hit','miss','void','scalar') ORDER BY slate_date,ticker,side"
        ):
            rows.append({
                "credit_id": f"leg:{r['ticker']}:{r['side']}",
                "result_type": "leg_outcome",
                "date": r["slate_date"],
                "agent": r["agent"] or UNATTRIBUTED,
                "agent_attribution": r["agent_attribution"] or "unattributed",
                "placed_by": r["placed_by"],
                "ticker": r["ticker"], "side": r["side"], "sport": r["sport"],
                "market_group": r["market_group"], "game_key": r["game_key"],
                "decision": r["decision"], "result": r["result"],
                "ask": r["ask"], "model_p": r["model_p"], "p_cal": r["p_cal"],
                "probability_kind": r["probability_kind"],
                "pregame_status": r["pregame_status"],
                "eligible_for_credit": bool(
                    r["agent"] and r["agent"] != UNATTRIBUTED
                    and str(r["agent_attribution"] or "").startswith("explicit")
                    and r["pregame_status"] == "pregame" and r["result"] in ("hit", "miss")
                ),
            })
        for r in conn.execute("SELECT * FROM canonical_tickets WHERE status='placed' ORDER BY slate_date,canonical_id"):
            rows.append({
                "credit_id": "ticket:" + r["canonical_id"],
                "result_type": "ticket",
                "date": r["slate_date"],
                "agent": r["agent"] or UNATTRIBUTED,
                "agent_attribution": r["agent_attribution"] or "unattributed",
                "ticket_id": r["ticket_id"], "result": r["result"] or "pending",
                "stake_usd": r["stake"], "pnl_usd": r["pnl"],
                "eligible_for_credit": bool(
                    r["agent"] and r["agent"] != UNATTRIBUTED
                    and str(r["agent_attribution"] or "").startswith("explicit")
                    and r["result"] is not None and r["pnl"] is not None
                ),
            })
        for p in latest_reviews(conn):
            rows.append({
                "credit_id": "review:" + str(p["review_item"]),
                "result_type": "review",
                "date": p["day"],
                "agent": p.get("agent") or UNATTRIBUTED,
                "agent_attribution": p.get("agent_attribution") or "unattributed",
                "reviewer": p.get("reviewer"), "reviewer_level": p.get("reviewer_level"),
                "target": p.get("target"), "result": p.get("verdict"),
                "review_path": p.get("review_path"),
                "eligible_for_credit": bool(
                    p.get("agent") and p.get("agent") != UNATTRIBUTED
                    and str(p.get("agent_attribution") or "").startswith("explicit")
                    and p.get("verdict") != "UNKNOWN"
                ),
            })

        for r in conn.execute(
            "SELECT event_id,ts_pt,day,source,payload_json FROM events "
            "WHERE event_type='compute_usage' AND source LIKE 'hook:compute:%' ORDER BY rowid"
        ):
            p = json.loads(r["payload_json"])
            rows.append({
                "credit_id": "compute:" + r["event_id"], "result_type": "compute_job",
                "date": r["day"], "agent": p.get("agent") or UNATTRIBUTED,
                "agent_attribution": p.get("agent_attribution") or "unattributed",
                "lane": p.get("lane"), "job_id": p.get("job_id"), "result": p.get("status"),
                "duration_s": p.get("duration_s"), "cost_usd": p.get("cost_usd"),
                "eligible_for_credit": False,
            })
        research = None
        if include_research_summary:
            research = research_summary(conn)
            lanes = defaultdict(lambda: {"raw_events": 0})
            overlay = attribution_overlay(conn)
            if overlay:
                for r in conn.execute("SELECT ledger_path,study_id,COUNT(*) n FROM research_tests GROUP BY ledger_path,study_id"):
                    a, b = path_agent(r["ledger_path"])
                    v = overlay.get("research:" + json.dumps([r["ledger_path"], r["study_id"]], separators=(",", ":")))
                    if a == UNATTRIBUTED and v:
                        a, b = v
                    lanes[str(a) + "|" + b]["raw_events"] += r["n"]
            else:
                for r in conn.execute("SELECT ledger_path,COUNT(*) n FROM research_tests GROUP BY ledger_path"):
                    a, b = path_agent(r["ledger_path"])
                    lanes[str(a) + "|" + b]["raw_events"] += r["n"]
            research["by_agent"] = [
                {"agent": k.split("|")[0], "agent_attribution": k.split("|")[1], **v}
                for k, v in sorted(lanes.items())
            ]
        overlay = attribution_overlay(conn)
        if overlay:
            evidence = {k: e for k, e in conn.execute("SELECT record_key,evidence FROM attribution_backfill")}
            reviews = {"review:" + str(p["review_item"]): "event:" + p["event_id"]
                       for p in latest_reviews(conn)}
            for row in rows:
                k = row["credit_id"]
                if row["result_type"] == "compute_job":
                    k = "event:" + k[len("compute:"):]
                elif row["result_type"] == "review":
                    k = reviews.get(k, k)
                v = overlay.get(k)
                if not v:
                    continue
                current = row.get("agent") or UNATTRIBUTED
                if current == UNATTRIBUTED or (
                    row["result_type"] == "compute_job"
                    and str(row.get("agent_attribution") or "").startswith("inferred")
                ):
                    row["agent"], row["agent_attribution"] = v
                    row["eligible_for_credit"] = False
                if row.get("agent") == v[0]:
                    row["agent_evidence"] = evidence.get(k)
    finally:
        conn.close()

    path = target / "credited_results.jsonl"
    tmp = path.with_suffix(".jsonl.tmp")
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":"), default=str) + "\n")
    os.replace(tmp, path)

    summary = defaultdict(Counter)
    for r in rows:
        k = r["agent"]
        summary[k][r["result_type"]] += 1
        if r["eligible_for_credit"]:
            summary[k]["eligible_for_credit"] += 1
    meta = {
        "generated_pt": now_pt_iso(),
        "path": str(path),
        "records": len(rows),
        "by_agent": {k: dict(v) for k, v in sorted(summary.items())},
        "research_tests": research,
        "credit_policy": "Only explicit maker attribution is eligible for automatic credit; inferred and unattributed records remain visible.",
    }
    mp = target / "credited_results_summary.json"
    tmp = mp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(meta, indent=2, default=str))
    os.replace(tmp, mp)
    return meta

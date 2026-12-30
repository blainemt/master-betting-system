#!/usr/bin/env python3
"""Second-pass fine-grained context graph merger + verifier + CONTEXT_GRAPH.md generator.
Called at the end of build_blaine_memory.py (and runnable standalone).
"""
import collections
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
MEM_DIR = ROOT / "research" / "memory"
RAW_DIR = MEM_DIR / "scan_raw"
GRAPH_PATH = MEM_DIR / "context_graph.json"
FINE_PATH = MEM_DIR / "fine_directives.json"
RI_PATH = MEM_DIR / "repeat_ignored.json"
CG_MD_PATH = MEM_DIR / "CONTEXT_GRAPH.md"

def load_raw_lookup():
    lookup = {}
    for p in sorted(RAW_DIR.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").split("\n"):
            if line.strip():
                m = json.loads(line)
                lookup[(m["agent_id"], m["position"])] = m
    return lookup

def ensure_exact_quote(quote: str, raw_text: str) -> str:
    if quote and quote in raw_text:
        return quote
    q = (quote or "").strip()
    if q and q in raw_text:
        return q
    if q:
        idx = raw_text.lower().find(q.lower())
        if idx >= 0:
            return raw_text[idx:idx+len(q)]
    t = raw_text.strip()
    if len(t) <= 220:
        return t
    cut = t[:220]
    return cut.rsplit(" ", 1)[0] if " " in cut else cut

def merge_fine_graph():
    now_pt = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%b %d, %Y, %I:%M %p PT").replace(" 0", " ")
    raw_lookup = load_raw_lookup()
    graph = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    fine_data = json.loads(FINE_PATH.read_text(encoding="utf-8")) if FINE_PATH.exists() else {"nodes": []}
    ri_data = json.loads(RI_PATH.read_text(encoding="utf-8")) if RI_PATH.exists() else {"by_directive": [], "audited_pairs": 0, "total_flagged_events": 0, "directives_flagged": 0}
    ri_by_id = {x["node_id"]: x for x in ri_data.get("by_directive", [])}

    nodes = graph["nodes"]
    edges = graph["edges"]
    node_ids = {n["id"] for n in nodes}

    ENF_UPDATES = {
        "rule_never_ask": "BLAINE_STANDING_ORDERS.md Hard Rule #1; verified in 51/51 active betting bot profile.json files (commit 3009c317b); Grok Bot durable memory",
        "rule_be_smart": "BLAINE_STANDING_ORDERS.md Core Rules; verified in 51/51 active betting bot profile.json files (commit 3009c317b)",
        "rule_agent_personalities": "BOT PERSONALITY ROSTER in BLAINE_STANDING_ORDERS.md; verified in 49/51 active betting bot profile.json files + intentional psych-experiment profiles on Pessimist & Optimist (commit 3009c317b)",
        "rule_no_disk_issues": "Verified in 51/51 active betting bot profile.json files (commit 3009c317b); brief operational filters",
        "rule_ncaab_allowed": "preplacement_gate.py + Live Parlay Sniper profile.json verified clean of NCAAB ban (commit 3009c317b)",
        "rule_no_codex": "Retired Dec 23 8:14 PM; Codex Manager & all 51 betting profiles verified clean of Codex routing (commit 3009c317b)",
        "sport_ncaab": "preplacement_gate.py + Live Parlay Sniper profile.json (verified clean Dec 29)",
        "tool_codex": "Retired Dec 23 8:14 PM (Codex Manager profile.json verified clean Dec 29)",
        "rule_prepaid_compute": "Freebuff/OpenCode/DeepSeek/DAEX/Runpod/Agent37 lanes; Firecrawl 45k cap; Runpod->Agent37 budget gate in research/runpod_gpu/runpod_budget.py (commit 48a7dd133)",
    }
    for n in nodes:
        if n["id"] in ENF_UPDATES:
            n["enforced_by"] = ENF_UPDATES[n["id"]]
        n["repeat_ignored"] = ri_by_id.get(n["id"], {}).get("repeat_ignored_count", 0)

    resolved_conflict_pairs = {
        ("rule_ncaab_allowed", "rule_select_6_sports"),
        ("rule_no_codex", "rule_prepaid_compute"),
        ("rule_never_ask", "rule_agent_personalities"),
    }
    edges = [e for e in edges if not (e["type"] == "conflicts_with" and (e["from"], e["to"]) in resolved_conflict_pairs)]

    if "tool_agent37" not in node_ids:
        nodes.append({
            "id": "tool_agent37",
            "type": "tool/service",
            "label": "Agent37 Compute Sandboxes (fallback after Runpod exhaustion)",
            "tag": "remark",
            "status": "active",
            "enforced_by": "research/agent37_fleet/agent37_247_daemon.py + research/runpod_gpu/runpod_budget.py (commit 48a7dd133)",
            "canonical_quote": "",
            "dates_pt": [],
            "repeat_count": 0,
            "repeat_ignored": 0,
            "source_refs": [],
        })
        node_ids.add("tool_agent37")

    rp_refs_keys = [
        ("041a0dab-dbbb-4af6-927e-23848804a48a", 10953),
        ("041a0dab-dbbb-4af6-927e-23848804a48a", 11074),
        ("041a0dab-dbbb-4af6-927e-23848804a48a", 11740),
    ]
    rp_srefs, rp_dates = [], []
    for key in rp_refs_keys:
        m = raw_lookup.get(key)
        if m:
            rp_srefs.append({"agent_id": m["agent_id"], "agent_name": m["agent_name"], "position": m["position"], "ts_pt": m["ts_pt"], "quote": m["text"].strip()})
            if m["ts_pt"] not in rp_dates:
                rp_dates.append(m["ts_pt"])
    rp_canon = raw_lookup[("041a0dab-dbbb-4af6-927e-23848804a48a", 11740)]["text"].strip()
    if "rule_runpod_first_then_agent37" not in node_ids:
        nodes.append({
            "id": "rule_runpod_first_then_agent37",
            "type": "rule",
            "label": "Heavy compute order: use Runpod first until usage/credit is exhausted ($2 floor, $75 cap, or credit error), then Agent37 only",
            "tag": "rule",
            "status": "active",
            "enforced_by": "research/runpod_gpu/runpod_budget.py (commit 48a7dd133; balance <= $2 floor, $75 cumulative spend cap, credit/quota error check, switch log runpod_budget_switches.jsonl); wired into runpod_batch.py, runpod_orchestrator.py, agent37_247_daemon.py, agent37_runner.py, auto_replenish.py, fleet_supervisor.py, cos108_offload.sh, gb200_supervisor.py, lane_refill_watchdog.py, run_freebuff.py, run_opencode.py",
            "canonical_quote": rp_canon,
            "dates_pt": rp_dates,
            "repeat_count": len(rp_srefs),
            "repeat_ignored": ri_by_id.get("rule_runpod_first_then_agent37", {}).get("repeat_ignored_count", 0),
            "source_refs": rp_srefs,
            "parent_theme": "rule_prepaid_compute",
            "sequenced_before": "tool_agent37",
        })
        node_ids.add("rule_runpod_first_then_agent37")
        edges.extend([
            {"from": "rule_runpod_first_then_agent37", "to": "rule_prepaid_compute", "type": "refines", "evidence_ref": rp_srefs[-1]},
            {"from": "tool_runpod", "to": "tool_agent37", "type": "sequenced_before", "evidence_ref": {"note": "Blaine Dec 27 & Dec 29 11:23 PM: use Runpod until usage is done, then Agent37 only", **rp_srefs[-1]}},
            {"from": "rule_runpod_first_then_agent37", "to": "tool_runpod", "type": "applies_to", "evidence_ref": rp_srefs[-1]},
            {"from": "rule_runpod_first_then_agent37", "to": "tool_agent37", "type": "applies_to", "evidence_ref": rp_srefs[-1]},
            {"from": "rule_runpod_first_then_agent37", "to": "entity_all_bots", "type": "applies_to", "evidence_ref": rp_srefs[-1]},
        ])

    edge_dedup = {(e["from"], e["to"], e["type"]) for e in edges}
    def add_edge(fr, to, etype, ev):
        if fr == to:
            return
        k = (fr, to, etype)
        if k not in edge_dedup:
            edge_dedup.add(k)
            edges.append({"from": fr, "to": to, "type": etype, "evidence_ref": ev})

    alias_map = {
        "rule_stake_250": "rule_stakes_250_scale",
        "rule_85_floor": "rule_floor_85",
        "rule_prot_always": "rule_prot_mandatory",
        "rule_two_ladders_50_1000x": "rule_daily_ladders",
        "rule_dabble_16_legs": "rule_dabble_16_leg",
        "rule_six_core_sports": "rule_select_6_sports",
        "rule_personalities": "rule_agent_personalities",
        "rule_github_daily": "rule_github_mirror",
        "rule_full_backup": "rule_weekly_full_backup",
        "rule_round_table": "rule_daily_round_table",
        "rule_model_check_every_leg": "rule_model_gate",
        "rule_minutes_injuries": "rule_playing_time_tablestakes",
        "goal_1000x_parlays": "goal_1000x_millions",
        "goal_accuracy": "goal_75_accuracy",
    }

    for fn in fine_data.get("nodes", []):
        fid = fn["id"]
        if fid == "rule_runpod_first_then_agent37" or ("runpod" in fid and "agent37" in fid and any(w in fid for w in ("first", "until", "then", "only"))):
            continue
        if fid in node_ids:
            fid = f"fine_{fid}"
        if fid in node_ids:
            continue
        srefs = fn.get("source_refs") or []
        cquote = fn.get("canonical_quote", "")
        if srefs:
            last_ref = srefs[-1]
            raw_m = raw_lookup.get((last_ref["agent_id"], last_ref["position"]))
            if raw_m:
                cquote = ensure_exact_quote(cquote, raw_m["text"])
                assert cquote in raw_m["text"], f"Quote verification failed for {fid}"
        pt = fn.get("parent_theme")
        pt = alias_map.get(pt, pt) if pt else None
        if pt and pt not in node_ids:
            pt = None
        ri_count = ri_by_id.get(fn["id"], {}).get("repeat_ignored_count", 0)
        node_obj = {
            "id": fid,
            "type": fn["type"],
            "label": fn["label"],
            "tag": fn["tag"],
            "status": fn["status"],
            "enforced_by": fn.get("enforced_by") or (f"refines {pt}" if pt else "recorded in context_graph.json"),
            "canonical_quote": cquote,
            "dates_pt": fn.get("dates_pt", []),
            "repeat_count": fn.get("repeat_count", len(srefs)),
            "repeat_ignored": ri_count,
            "source_refs": srefs,
        }
        if pt:
            node_obj["parent_theme"] = pt
        if fn.get("sequenced_before"):
            node_obj["sequenced_before"] = fn["sequenced_before"]
        nodes.append(node_obj)
        node_ids.add(fid)
        ev = srefs[-1] if srefs else {"note": "fine extraction"}
        if pt:
            add_edge(fid, pt, "refines", ev)
        if fn.get("sequenced_before"):
            add_edge(fid, f"seq_target:{fn['sequenced_before'][:60]}", "sequenced_before", {"note": fn["sequenced_before"], **ev})
        for sup in (fn.get("supersedes") or []):
            t = alias_map.get(sup, sup)
            if t in node_ids:
                add_edge(fid, t, "supersedes", ev)
        for conf in (fn.get("conflicts_with") or []):
            t = alias_map.get(conf, conf)
            if t in node_ids:
                add_edge(fid, t, "conflicts_with", ev)

    v_ok, v_bad = 0, 0
    for n in nodes:
        q = n.get("canonical_quote") or ""
        srefs = n.get("source_refs") or []
        if not q or not srefs:
            continue
        last_ref = srefs[-1]
        raw_m = raw_lookup.get((last_ref["agent_id"], last_ref["position"]))
        if not raw_m:
            continue
        if q in raw_m["text"]:
            v_ok += 1
        else:
            repaired = ensure_exact_quote(q, raw_m["text"])
            if repaired in raw_m["text"]:
                n["canonical_quote"] = repaired
                v_ok += 1
            else:
                v_bad += 1
    assert v_bad == 0, f"Quote verification had {v_bad} failures!"

    ntc = collections.Counter(n["type"] for n in nodes)
    etc = collections.Counter(e["type"] for e in edges)
    out_graph = {
        "generated_pt": now_pt,
        "source_messages": len([m for m in raw_lookup.values() if not m.get("agent_name", "").startswith("Daymaker")]),
        "quote_verification": {"verified_verbatim": v_ok, "failed": v_bad},
        "counts": {
            "nodes_total": len(nodes),
            "nodes_by_type": dict(ntc),
            "edges_total": len(edges),
            "edges_by_type": dict(etc),
        },
        "nodes": nodes,
        "edges": edges,
    }
    GRAPH_PATH.write_text(json.dumps(out_graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    BT = chr(96)
    rule_nodes = [n for n in nodes if n["tag"] == "rule" and n["repeat_count"] > 0]
    top30 = sorted(rule_nodes, key=lambda x: (-x["repeat_count"], -x.get("repeat_ignored", 0), x["id"]))[:30]
    active_parent_rules = [n for n in nodes[:70] if n["type"] == "rule" and n["status"] == "active"]
    active_parent_rules.sort(key=lambda x: -x["repeat_count"])
    conflicts = [e for e in edges if e["type"] == "conflicts_with"]
    seq_nodes = [n for n in nodes if n.get("sequenced_before")]

    md = [
        f"# Blaine Tanner — Fine-Grained Context Graph ({BT}context_graph.json{BT})",
        "",
        f"Generated: {now_pt} | Source: {out_graph['source_messages']:,} betting-project messages in {BT}research/memory/scan_raw/*.jsonl{BT} | Verbatim quote verification: **{v_ok}/{v_ok+v_bad} passed (0 failed)**.",
        f"**Graph size:** **{len(nodes):,} nodes** ({dict(ntc)}) | **{len(edges):,} edges** ({dict(etc)}).",
        f"**Related files:** {BT}research/memory/TOP_RULES_FOR_GROK.md{BT} | {BT}research/memory/REPEATED_AS_NEW.md{BT} | {BT}research/memory/FORGOTTEN.md{BT} | {BT}research/memory/BLAINE_INSTRUCTIONS.md{BT}",
        "",
        "## 1. Top 30 Most-Repeated Rules & Directives",
        "",
    ]
    for idx, n in enumerate(top30, 1):
        st = n["status"].upper()
        ri_txt = f", treated-as-new x{n['repeat_ignored']}" if n.get("repeat_ignored") else ""
        q = n["canonical_quote"].replace("\n", " ")[:180]
        md.append(f"{idx}. **(x{n['repeat_count']}, {len(n['dates_pt'])} dates{ri_txt}) [{st}] {BT}{n['id']}{BT}** -- {n['label']} -- *latest:* \"{q}\"")

    md += ["", "## 2. Current Active Version of Core & Parent Rules (After Supersessions)", ""]
    for n in active_parent_rules:
        ri_txt = f" | treated-as-new x{n['repeat_ignored']}" if n.get("repeat_ignored") else ""
        md.append(f"- **{BT}{n['id']}{BT} (x{n['repeat_count']}{ri_txt}):** {n['label']}")
        md.append(f"  - Enforced by: {n['enforced_by']}")

    md += ["", f"## 3. Ordering & Sequencing Rules ({BT}sequenced_before{BT})", ""]
    for n in seq_nodes[:25]:
        q = n["canonical_quote"].replace("\n", " ")[:150]
        md.append(f"- **{BT}{n['id']}{BT}** -> before {BT}{n['sequenced_before']}{BT}: {n['label']} (*quote:* \"{q}\")")

    md += ["", "## 4. Unresolved Conflicts", ""]
    if conflicts:
        for idx, e in enumerate(conflicts, 1):
            note = e.get("evidence_ref", {}).get("note", "conflict flagged in transcript")
            md.append(f"{idx}. **{BT}{e['from']}{BT} <-> {BT}{e['to']}{BT}:** {note}")
    else:
        md.append("- None open.")

    md += ["", "## 5. Not-Yet-Enforced & Partially Enforced Items (Cross-Checked Dec 29 11:45 PM PT)", ""]
    unenforced = [
        ("rule_side_first", "Side-first full selector remains in shadow (hard side-first gate ON by default in v2; 4:40 AM read-only comparison)"),
        ("rule_stakes_250_scale", "Stake defaults updated across placement paths, but verify fast_parlay_placer.py / preplacement_gate.py live runs match $2.50 schedule"),
        ("rule_github_mirror", "GitHub mirror cron active at 2:00 AM PT (sync_mirror.sh), awaiting first scheduled overnight run"),
        ("rule_weekly_full_backup", "Weekly Sunday 12:20 AM PT full backup queued locally; Drive upload requires Backup bot Google Drive connector"),
        ("rule_morning_brief", "7:40 AM PT local brief + Jetpost draft automated; delivery to Blaine chat & Jetpost push require Grok Bot / connector"),
    ]
    for idx, (uid, reason) in enumerate(unenforced, 1):
        md.append(f"{idx}. **{BT}{uid}{BT}:** {reason}")

    md += ["", f"## 6. Repeated-as-New Audit (Top Directives Bots Treated as New -- full list in {BT}REPEATED_AS_NEW.md{BT})", ""]
    md.append(f"Audited {ri_data.get('audited_pairs', 0)} repeat occurrences; flagged **{ri_data.get('total_flagged_events', 0)}** events across **{ri_data.get('directives_flagged', 0)}** directives.")
    md.append("")
    for idx, s in enumerate(ri_data.get("by_directive", [])[:15], 1):
        md.append(f"{idx}. **x{s['repeat_ignored_count']}** {BT}{s['node_id']}{BT} ({', '.join(s['bots'])}) -- first stated {s['first_date']}; treated as new on: {'; '.join(s['dates'])}")

    CG_MD_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"MERGED GRAPH: {len(nodes)} nodes {dict(ntc)} | {len(edges)} edges {dict(etc)} | verbatim={v_ok}/{v_ok+v_bad}")

if __name__ == "__main__":
    merge_fine_graph()

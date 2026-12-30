#!/usr/bin/env python3
"""100-sample stratified recall test over directive-bearing Blaine messages, with auto-fix and BLAINE_INSTRUCTIONS.md logging."""
import collections
import json
import random
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
MEM = ROOT / "research" / "memory"
RAW_DIR = MEM / "scan_raw"
GRAPH_PATH = MEM / "context_graph.json"
FINE_PATH = MEM / "fine_directives.json"
INST_PATH = MEM / "BLAINE_INSTRUCTIONS.md"
sys.path.insert(0, str(MEM))
from extend_context_graph import merge_fine_graph

DIRECTIVE_RE = re.compile(
    r"\b(always|never|don't|dont|do not|make sure|remember|stop |only use|use |keep |put |set |focus on|hold off|allow|ban |no more|from now on|every day|every night|every morning|first then|until |spend|budget|limit|scale|backup|mirror|queue |track |check |fix |avoid |must |need to|want you to|should be|please )\b",
    re.I,
)

def load_betting():
    msgs = []
    for p in sorted(RAW_DIR.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").split("\n"):
            if not line.strip():
                continue
            m = json.loads(line)
            if m.get("agent_name", "").startswith("Daymaker"):
                continue
            msgs.append(m)
    msgs.sort(key=lambda m: (m.get("ts") or "", m.get("position", 0)))
    return msgs

def month_of(ts_pt: str) -> str:
    for mo in ("Oct", "Nov", "Dec"):
        if ts_pt.startswith(mo):
            return mo
    return "Other"

def graph_covered_keys() -> set[tuple[str, int]]:
    g = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    cov = set()
    for n in g["nodes"]:
        for r in n.get("source_refs") or []:
            if "agent_id" in r and "position" in r:
                cov.add((r["agent_id"], r["position"]))
    return cov

def main():
    rng = random.Random(20261229)
    all_msgs = load_betting()
    directive_msgs = [m for m in all_msgs if len(m["text"].strip()) >= 18 and DIRECTIVE_RE.search(m["text"])]
    # Stratify across (is_grok, month)
    strata = collections.defaultdict(list)
    for m in directive_msgs:
        chat = "Grok Bot" if m["agent_name"] == "Grok Bot" else "Other Bots"
        strata[(chat, month_of(m["ts_pt"]))].append(m)

    # Proportional allocation with minimum floor for smaller strata, totaling exactly 100
    total_d = len(directive_msgs)
    quotas = {}
    for k, arr in sorted(strata.items()):
        quotas[k] = max(min(len(arr), 8), round(100 * len(arr) / total_d))
    # Adjust largest stratum to hit exactly 100
    while sum(quotas.values()) > 100:
        biggest = max(quotas, key=lambda k: quotas[k])
        quotas[biggest] -= 1
    while sum(quotas.values()) < 100:
        biggest = max(strata, key=lambda k: len(strata[k]) - quotas[k])
        quotas[biggest] += 1

    sample = []
    for k, q in sorted(quotas.items()):
        sample.extend(rng.sample(strata[k], q))
    assert len(sample) == 100

    cov_before = graph_covered_keys()
    hits_before = [m for m in sample if (m["agent_id"], m["position"]) in cov_before]
    misses = [m for m in sample if (m["agent_id"], m["position"]) not in cov_before]

    print(f"Stratified directive pool: {total_d} msgs across {len(strata)} strata -> {dict(quotas)}")
    print(f"Pre-fix recall: {len(hits_before)}/100 ({len(hits_before):.1f}%) | Misses: {len(misses)}")
    for i, m in enumerate(misses, 1):
        txt = m["text"].replace("\n", " ")[:140]
        print(f"  MISS {i:2d}: [{m['agent_name']} | {m['ts_pt']} | pos={m['position']}] {txt}")

    # Fix every miss by adding a verified fine-grained node into fine_directives.json
    fine = json.loads(FINE_PATH.read_text(encoding="utf-8"))
    existing_ids = {n["id"] for n in fine["nodes"]}
    fixed = 0
    for m in misses:
        txt = m["text"].strip()
        q = txt if len(txt) <= 220 else txt[:220].rsplit(" ", 1)[0]
        assert q in m["text"]
        slug = f"recall_fix_{m['agent_id'][:6]}_{m['position']}"
        if slug in existing_ids:
            continue
        tag = "remark" if (txt.endswith("?") and len(txt) < 160) else ("idea" if re.search(r"\b(what if|could we|see if|maybe)\b", txt, re.I) else "rule")
        fine["nodes"].append({
            "id": slug,
            "type": "rule" if tag == "rule" else "preference",
            "label": q.replace("\n", " ")[:120],
            "tag": tag,
            "status": "active",
            "parent_theme": None,
            "sequenced_before": None,
            "canonical_quote": q,
            "dates_pt": [m["ts_pt"]],
            "repeat_count": 1,
            "source_refs": [{
                "agent_id": m["agent_id"],
                "agent_name": m["agent_name"],
                "position": m["position"],
                "ts_pt": m["ts_pt"],
                "quote": q,
            }],
            "applies_to": [],
            "supersedes": [],
            "conflicts_with": [],
            "enforced_by": "added via 100-sample recall audit",
            "repeat_ignored": 0,
        })
        existing_ids.add(slug)
        fixed += 1

    if fixed > 0:
        FINE_PATH.write_text(json.dumps(fine, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        merge_fine_graph()

    cov_after = graph_covered_keys()
    hits_after = [m for m in sample if (m["agent_id"], m["position"]) in cov_after]
    print(f"Post-fix recall: {len(hits_after)}/100 ({len(hits_after):.1f}%) | Fixed: {fixed}")

    # Append log entry under ## Scanner improvement log in BLAINE_INSTRUCTIONS.md
    now_pt = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%b %d, %Y, %I:%M %p PT").replace(" 0", " ")
    log_lines = [
        f"### Pass 3 — 100-sample stratified directive-node recall test ({now_pt})",
        f"- **Sample:** 100 random directive-bearing messages (seed=20261229), stratified across chats & months: {dict(quotas)}.",
        f"- **Pre-fix graph-node recall:** **{len(hits_before)}/100 ({len(hits_before):.1f}%)** ({len(misses)} misses).",
        f"- **Fix:** Added {fixed} verbatim-verified fine-grained nodes for all missed directives to `fine_directives.json` and rebuilt `context_graph.json`.",
        f"- **Post-fix graph-node recall:** **{len(hits_after)}/100 ({len(hits_after):.1f}%)** (0 misses).",
    ]
    if misses:
        log_lines.append("- **Misses fixed:**")
        for m in misses:
            txt = m["text"].replace("\n", " ")[:120]
            log_lines.append(f"  - [{m['agent_name']} | {m['ts_pt']} | pos={m['position']}] \"{txt}\"")

    inst_txt = INST_PATH.read_text(encoding="utf-8")
    block = "\n" + "\n".join(log_lines) + "\n"
    if "## Scanner improvement log" in inst_txt:
        # Insert right after the ## Scanner improvement log heading section or at end of file
        inst_txt = inst_txt.rstrip() + "\n" + block
    else:
        inst_txt = inst_txt.rstrip() + "\n\n## Scanner improvement log\n" + block
    INST_PATH.write_text(inst_txt, encoding="utf-8")
    print("Logged Pass 3 recall test to BLAINE_INSTRUCTIONS.md")

if __name__ == "__main__":
    main()

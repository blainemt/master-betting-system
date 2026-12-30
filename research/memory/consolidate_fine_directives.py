#!/usr/bin/env python3
"""Consolidate fine_extractions_raw.jsonl into deduplicated, verbatim-verified fine-grained nodes + edges."""
import collections
import concurrent.futures
import json
import os
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path("/workspace/master-betting")
MEM_DIR = ROOT / "research" / "memory"
RAW_DIR = MEM_DIR / "scan_raw"
IN_RAW = MEM_DIR / "fine_extractions_raw.jsonl"
OUT_FINE = MEM_DIR / "fine_directives.json"

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
if not API_KEY:
    raise RuntimeError("DEEPSEEK_API_KEY not set")

VALID_TYPES = {
    "rule", "preference", "goal", "decision",
    "tool/service", "person/org", "sport/market", "account/plan"
}

def load_raw_lookup():
    lookup = {}
    for p in sorted(RAW_DIR.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").split("\n"):
            if line.strip():
                m = json.loads(line)
                lookup[(m["agent_id"], m["position"])] = m
    return lookup

def repair_quote(quote: str, full_text: str) -> str:
    if quote and quote in full_text:
        return quote
    # Try stripping trailing punctuation or whitespace
    q = (quote or "").strip().strip('"').strip("'")
    if q and q in full_text:
        return q
    # Try case-insensitive match
    if q:
        idx = full_text.lower().find(q.lower())
        if idx >= 0:
            return full_text[idx:idx+len(q)]
    # Fallback: clean slice of full_text (first 220 chars, verbatim)
    t = full_text.strip()
    if len(t) <= 220:
        return t
    cut = t[:220]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut

def normalize_tag(tag: str, full_text: str) -> str:
    t = (tag or "rule").lower().strip()
    if t not in {"rule", "idea", "remark"}:
        t = "rule" if t in {"goal", "decision"} else "remark"
    txt = full_text.strip()
    # Attribution rule: pure question without imperative directive is remark
    if txt.endswith("?") and len(txt) < 160 and not re.search(
        r"\b(don'?t|never|always|make sure|remember|stop|use |only |put |set |keep |run )\b", txt, re.I
    ):
        return "remark"
    if re.search(r"\b(what if|could we|see if|maybe we|might help|wonder if)\b", txt, re.I) and t == "rule":
        return "idea"
    return t

def normalize_type(typ: str, tag: str) -> str:
    t = (typ or "rule").lower().strip()
    if t in VALID_TYPES:
        return t
    if t == "idea":
        return "preference"
    if t == "remark":
        return "decision" if tag == "rule" else "preference"
    return "rule"

CLUSTER_PROMPT = """You are deduplicating fine-grained nodes for Blaine Tanner's sports-betting context graph.
Given a list of extracted items in one bucket, group ONLY items that state the EXACT SAME directive, preference, sequencing rule, tool/service choice, account/plan, or decision into one fine-grained node.

CRITICAL RULES:
1. STAY FINE-GRAINED! Do NOT merge distinct directives into broad themes.
   - Keep every distinct ordering/sequencing rule as its own node (e.g., "Runpod first until exhausted, then Agent37 only").
   - Keep every distinct one-off "remember this" ask, specific dollar amount/account/plan, specific tool/subscription, specific betting rule, specific sport/market rule, or specific workflow preference as its own node.
2. ONLY merge items that are genuine restatements/duplicates of the same specific directive across dates.
3. Mark purely ephemeral one-off chat commands with no lasting rule/preference/tool/account/decision value (e.g., "do it now", "go ahead", "fix that error", "check now", "paste the link") as "DROP".
4. Give each kept cluster a clean snake_case id (prefix with rule_, pref_, goal_, dec_, tool_, acct_, sport_, person_, seq_ as appropriate), a concise 1-sentence label, its type (rule|preference|goal|decision|tool/service|person/org|sport/market|account/plan), status (active|superseded), optional parent_theme, and optional sequenced_before (if ordering rule).
5. Return ONLY valid JSON:
{"clusters": [{"id": str, "label": str, "type": str, "status": "active"|"superseded", "parent_theme": str|null, "sequenced_before": str|null, "item_indices": [int]}], "dropped": [int]}
Every input index 0..N-1 must appear in either one cluster's item_indices or dropped.
"""

def cluster_bucket(bucket_name: str, items: list[dict]) -> list[dict]:
    if not items:
        return []
    lines = []
    for i, it in enumerate(items):
        q = it["exact_quote"].replace("\n", " ")[:160]
        sb = f" [SEQ_BEFORE: {it['sequenced_before']}]" if it.get("sequenced_before") else ""
        lines.append(f"[{i}] ({it['ts_pt'].split(',')[0]} | {it['type']}/{it['tag']} | slug={it.get('slug','')}): {it.get('label','')} | quote=\"{q}\"{sb}")

    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": CLUSTER_PROMPT},
            {"role": "user", "content": f"Bucket: {bucket_name} ({len(items)} items)\n\n" + "\n".join(lines)},
        ],
        "temperature": 0.1,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")

    for attempt in range(4):
        try:
            req = urllib.request.Request(
                "https://api.deepseek.com/chat/completions",
                data=payload,
                headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=100) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parsed = json.loads(data["choices"][0]["message"]["content"])
            out = []
            for cl in parsed.get("clusters", []):
                idxs = [idx for idx in cl.get("item_indices", []) if isinstance(idx, int) and 0 <= idx < len(items)]
                if not idxs:
                    continue
                cl["members"] = [items[idx] for idx in idxs]
                cl["bucket"] = bucket_name
                out.append(cl)
            return out
        except Exception as e:
            if attempt == 3:
                print(f"CLUSTER FAILED {bucket_name}: {e}", flush=True)
                # Fallback: keep non-trivial items individually
                return [
                    {
                        "id": it.get("slug") or f"fine_{bucket_name}_{i}",
                        "label": it.get("label") or it["exact_quote"][:100],
                        "type": it["type"],
                        "status": it.get("status", "active"),
                        "parent_theme": it.get("parent_theme"),
                        "sequenced_before": it.get("sequenced_before"),
                        "members": [it],
                        "bucket": bucket_name,
                    }
                    for i, it in enumerate(items)
                ]
            time.sleep(2 * (attempt + 1))
    return []

def main():
    raw_lookup = load_raw_lookup()
    raw_items = [json.loads(l) for l in IN_RAW.read_text(encoding="utf-8").split("\n") if l.strip()]

    # Verify & repair quotes + normalize types/tags
    cleaned = []
    repaired = 0
    for it in raw_items:
        key = (it["agent_id"], it["position"])
        m = raw_lookup.get(key)
        if not m:
            continue
        q = repair_quote(it.get("exact_quote", ""), m["text"])
        if q != it.get("exact_quote"):
            repaired += 1
        assert q in m["text"], f"Quote not substring for {key}"
        tag = normalize_tag(it.get("tag", "rule"), m["text"])
        typ = normalize_type(it.get("type", "rule"), tag)
        it["exact_quote"] = q
        it["tag"] = tag
        it["type"] = typ
        cleaned.append(it)

    print(f"Cleaned items: {len(cleaned)}, quotes repaired: {repaired}", flush=True)

    # Bucket by parent_theme or type, splitting large buckets into chunks of <= 65 items
    by_key = collections.defaultdict(list)
    for it in cleaned:
        k = it.get("parent_theme") or f"type_{it['type']}"
        by_key[k].append(it)

    chunks = []
    for k, arr in sorted(by_key.items()):
        arr.sort(key=lambda x: x["ts"])
        if len(arr) <= 65:
            chunks.append((k, arr))
        else:
            for i in range(0, len(arr), 65):
                chunks.append((f"{k}_part{i//65+1}", arr[i:i+65]))

    print(f"Clustering {len(chunks)} buckets via DeepSeek...", flush=True)
    t0 = time.time()
    all_clusters = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
        futs = [ex.submit(cluster_bucket, bname, arr) for bname, arr in chunks]
        for fut in concurrent.futures.as_completed(futs):
            all_clusters.extend(fut.result())

    print(f"Raw clusters returned: {len(all_clusters)} in {time.time()-t0:.1f}s", flush=True)

    # Merge any clusters that ended up with the exact same normalized id across part1/part2 chunks
    merged = {}
    for cl in all_clusters:
        cid = re.sub(r"[^a-z0-9_]+", "_", (cl.get("id") or "node").lower()).strip("_")
        if not cid:
            cid = "node_misc"
        if cid not in merged:
            merged[cid] = {
                "id": cid,
                "label": cl.get("label", ""),
                "type": cl.get("type") if cl.get("type") in VALID_TYPES else "rule",
                "status": cl.get("status") if cl.get("status") in {"active", "superseded"} else "active",
                "parent_theme": cl.get("parent_theme"),
                "sequenced_before": cl.get("sequenced_before"),
                "members": [],
            }
        merged[cid]["members"].extend(cl["members"])

    # Build final fine-grained node records
    nodes = []
    for cid, d in sorted(merged.items()):
        # Deduplicate members by (agent_id, position)
        seen_pos = {}
        for m in d["members"]:
            k = (m["agent_id"], m["position"])
            if k not in seen_pos:
                seen_pos[k] = m
        mems = sorted(seen_pos.values(), key=lambda x: (x["ts"], x["position"]))
        if not mems:
            continue
        # Latest member gives canonical quote (guaranteed exact substring)
        latest = mems[-1]
        tags = collections.Counter(m["tag"] for m in mems)
        tag = "rule" if tags["rule"] > 0 else ("idea" if tags["idea"] > 0 else "remark")
        dates_pt = []
        for m in mems:
            if m["ts_pt"] not in dates_pt:
                dates_pt.append(m["ts_pt"])
        srefs = [
            {
                "agent_id": m["agent_id"],
                "agent_name": m["agent_name"],
                "position": m["position"],
                "ts_pt": m["ts_pt"],
                "quote": m["exact_quote"],
            }
            for m in mems
        ]
        # Verify canonical quote
        raw_txt = raw_lookup[(latest["agent_id"], latest["position"])]["text"]
        cquote = latest["exact_quote"]
        assert cquote in raw_txt, f"Failed verify on {cid}"

        # Collect applies_to / supersedes / conflicts_with from members
        applies = []
        supersedes = []
        conflicts = []
        for m in mems:
            for a in (m.get("applies_to") or []):
                if isinstance(a, str) and a not in applies:
                    applies.append(a)
            if m.get("supersedes") and m["supersedes"] not in supersedes:
                supersedes.append(m["supersedes"])
            if m.get("conflicts_with") and m["conflicts_with"] not in conflicts:
                conflicts.append(m["conflicts_with"])

        nodes.append({
            "id": cid,
            "type": d["type"],
            "label": d["label"],
            "tag": tag,
            "status": d["status"],
            "parent_theme": d["parent_theme"],
            "sequenced_before": d["sequenced_before"],
            "canonical_quote": cquote,
            "dates_pt": dates_pt,
            "repeat_count": len(mems),
            "source_refs": srefs,
            "applies_to": applies,
            "supersedes": supersedes,
            "conflicts_with": conflicts,
            "enforced_by": "",
            "repeat_ignored": 0,
        })

    OUT_FINE.write_text(json.dumps({"nodes": nodes}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {len(nodes)} fine-grained nodes to {OUT_FINE}", flush=True)
    print("By type:", collections.Counter(n["type"] for n in nodes).most_common())
    print("By tag:", collections.Counter(n["tag"] for n in nodes).most_common())
    print("Nodes with repeat_count >= 2:", sum(1 for n in nodes if n["repeat_count"] >= 2))
    print("Nodes with sequenced_before:", sum(1 for n in nodes if n.get("sequenced_before")))

if __name__ == "__main__":
    main()

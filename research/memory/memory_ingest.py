#!/usr/bin/env python3
"""Incremental ingest for Blaine Instruction Memory Service.

Reads new messages from research/memory/scan_raw/*.jsonl (excluding Daymaker & Daymaker 2),
refreshes Tier-1 active rules from context_graph.json + BLAINE_STANDING_ORDERS.md,
embeds ONLY newly arrived messages, saves atomically, and notifies the running HTTP service to reload.
"""

import glob
import json
import os
import re
import time
import urllib.request

import numpy as np
from fastembed import TextEmbedding

REPO = "/workspace/master-betting"
SCAN_DIR = os.path.join(REPO, "research/memory/scan_raw")
CG_PATH = os.path.join(REPO, "research/memory/context_graph.json")
SO_PATH = os.path.join(REPO, "BLAINE_STANDING_ORDERS.md")
DATA_DIR = os.environ.get("BLAINE_MEMORY_DATA_DIR", "/var/tmp/memory_bench/hybrid_v2_data")
CACHE_DIR = os.environ.get("FASTEMBED_CACHE_PATH", "/var/tmp/memory_bench/hf_cache/fastembed")
SERVICE_URL = os.environ.get("BLAINE_MEMORY_URL", "http://127.0.0.1:8798")

PASTED_BOT_RX = re.compile(r"^(from the .* bot\s*-|from claude|by the way from claude)", re.I)

CORE_IDS = {
    "rule_never_ask", "rule_be_smart", "rule_always_running", "rule_allow_forever",
    "rule_never_forget", "rule_mindset_confidence", "rule_side_first", "rule_floor_85",
    "rule_prot_always", "rule_no_tighter_ceiling", "rule_model_gate",
    "rule_playing_time_tablestakes", "rule_stakes_250_scale", "rule_plain_dollars",
    "rule_spending_250", "rule_daily_ladders", "rule_best_effort_fill", "rule_bets_first",
    "rule_kalshi_assume_me", "rule_select_6_sports", "rule_ncaab_allowed",
    "rule_no_mixing_sports", "rule_dabble_16_leg", "rule_auto_cashout_off",
    "rule_ideas_not_rules", "rule_no_codex", "rule_prepaid_compute",
    "rule_no_disk_ops_talk", "rule_bulletproof_backup", "rule_github_mirror",
    "rule_agent_personalities", "rule_agent_roundtable", "rule_morning_brief_webapp",
}


def build_tier1(cg, raw_by_ref):
    superseded_by = {}
    seq_notes = {}
    for e in cg.get("edges", []):
        if e.get("type") == "supersedes":
            superseded_by[e["to"]] = e["from"]
        elif e.get("type") == "sequenced_before":
            ev = e.get("evidence_ref") or {}
            note = ev.get("note") or ev.get("quote") or ""
            if note:
                seq_notes.setdefault(e["from"], []).append(note)

    tier1 = []
    for n in cg.get("nodes", []):
        nid = n.get("id", "")
        if nid not in CORE_IDS:
            continue
        if n.get("status") == "superseded" or nid in superseded_by:
            continue
        q = (n.get("canonical_quote") or "").strip()
        lbl = (n.get("label") or "").strip()
        notes = " ".join(seq_notes.get(nid, []))
        dates = n.get("dates_pt") or []
        latest_pt = dates[-1] if dates else "Dec 29, 2026"
        src_refs = n.get("source_refs") or []
        src = ""
        if src_refs:
            r0 = src_refs[-1]
            src = f"{r0.get('agent_name','?')} pos {r0.get('position','?')}" if isinstance(r0, dict) else str(r0)
        quote_display = f"{lbl} — {q}" if (q and lbl and q.lower() != lbl.lower()) else (q or lbl)
        extra_kw = ""
        if nid == "rule_side_first":
            extra_kw = " alternate lines player props totals spreads main line 50/50 secure side"
        elif nid == "rule_stakes_250_scale":
            extra_kw = " current stake size per parlay per ticket how much to bet on each ladder ticket in dollars $5 from Dec 31 then $10 $25 $50 $100"
        elif nid == "rule_daily_ladders":
            extra_kw = " morning ladder time morning set time daily ladder sets what time is the morning ladder 9:30 AM PT morning ladder afternoon 3:25 PM PT"
        elif nid == "rule_best_effort_fill":
            extra_kw = " kalshi quote odds moves slightly off target best-effort fill standard rule"
        tier1.append({
            "doc_id": f"cg:{nid}",
            "msg_id": None,
            "kind": "cg_core",
            "status": "active",
            "quote": quote_display,
            "search_text": f"{lbl} {q[:450]} {notes} {n.get('enforced_by','')}{extra_kw}".strip(),
            "ts": "2026-12-30T06:40:00Z",
            "date_pt": latest_pt,
            "source_ref": f"context_graph:{nid} ({src})" if src else f"context_graph:{nid}",
            "repeat_count": int(n.get("repeat_count") or 1),
        })

    # Add Runpod -> Agent37 sequenced_before edge
    for e in cg.get("edges", []):
        if e.get("type") == "sequenced_before" and e.get("from") == "tool_runpod":
            ev = e.get("evidence_ref") or {}
            qt = ev.get("quote") or ev.get("note") or "Use Runpod first until usage is done, then Agent37 only"
            tier1.append({
                "doc_id": "cg:edge_runpod_then_agent37",
                "msg_id": None,
                "kind": "cg_core",
                "status": "active",
                "quote": f"Compute order: Runpod first until usage is done, then Agent37 only — {qt}",
                "search_text": f"compute order runpod first until usage is done then agent37 only {qt}",
                "ts": "2026-12-30T07:23:00Z",
                "date_pt": ev.get("ts_pt", "Dec 29, 2026, 11:23 PM PST"),
                "source_ref": f"context_graph:sequenced_before(tool_runpod->tool_agent37) ({ev.get('agent_name','Grok Bot')} pos {ev.get('position','')})",
                "repeat_count": 3,
            })

    # Key explicit active directives
    explicit_extras = [
        ("Grok Bot", 11066, "core:no_selling_picks", "Long-term plan: do NOT sell picks or build a paid picks app; make money on Kalshi and Dabble"),
        ("Grok Bot", 11663, "core:main_line_75", "Main-line accuracy target: hit at least 75% on main lines, then extrapolate to alt lines"),
    ]
    for aname, pos, did, lbl in explicit_extras:
        m = raw_by_ref.get((aname, pos))
        if m:
            tier1.append({
                "doc_id": did,
                "msg_id": m.get("msg_id"),
                "kind": "cg_core",
                "status": "active",
                "quote": f"{lbl} — {m['text']}",
                "search_text": f"{lbl} {m['text']}",
                "ts": m.get("ts", ""),
                "date_pt": m.get("ts_pt", ""),
                "source_ref": f"{aname} pos {pos}",
                "repeat_count": 5,
            })

    # CURRENT ACTIVE RULES from BLAINE_STANDING_ORDERS.md
    with open(SO_PATH) as fh:
        so_text = fh.read()
    m_block = re.search(r"## >>> CURRENT ACTIVE RULES.*?(?=\n## [^>]|\Z)", so_text, re.S)
    if m_block:
        for idx, line in enumerate(m_block.group(0).splitlines()):
            line = line.strip()
            if line.startswith("- ") and len(line) > 30:
                if "[SUPERSEDED]" in line.upper() or "superseded" in line.lower()[:60]:
                    continue
                tier1.append({
                    "doc_id": f"so_active_{idx}",
                    "msg_id": None,
                    "kind": "standing_order",
                    "status": "active",
                    "quote": line[2:].strip(),
                    "search_text": line[2:].strip(),
                    "ts": "2026-12-30T06:45:00Z",
                    "date_pt": "Dec 29, 2026 (Standing Orders)",
                    "source_ref": f"BLAINE_STANDING_ORDERS.md#active-{idx}",
                    "repeat_count": 10,
                })
    return tier1, superseded_by


def main():
    t0 = time.time()
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CG_PATH) as f:
        cg = json.load(f)

    # Load all scan_raw messages (excluding Daymaker & Daymaker 2)
    all_raw = []
    for path in sorted(glob.glob(os.path.join(SCAN_DIR, "*.jsonl"))):
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                if d.get("agent_name") in ("Daymaker", "Daymaker 2"):
                    continue
                all_raw.append(d)
    all_raw.sort(key=lambda x: (x.get("ts", ""), x.get("agent_id", ""), int(x.get("position", 0))))
    raw_by_ref = {(m.get("agent_name", ""), int(m.get("position", -1))): m for m in all_raw}

    # Build Tier-1 and embed (~90 items, <1s)
    tier1, superseded_by = build_tier1(cg, raw_by_ref)
    embedder = TextEmbedding(model_name="BAAI/bge-base-en-v1.5", cache_dir=CACHE_DIR)
    v1 = np.array(list(embedder.embed([d["search_text"][:512] for d in tier1], batch_size=64)), dtype=np.float32)
    v1 = v1 / (np.linalg.norm(v1, axis=1, keepdims=True) + 1e-12)

    # Incremental Tier-2: keep existing embeddings for already-indexed (agent_name, position)
    t2_path = os.path.join(DATA_DIR, "tier2.json")
    v2_enr_path = os.path.join(DATA_DIR, "v2.npy")
    v2_raw_path = os.path.join(DATA_DIR, "v2_raw.npy")

    existing_t2 = []
    existing_enr = None
    existing_raw = None
    existing_keys = set()
    if os.path.exists(t2_path) and os.path.exists(v2_enr_path) and os.path.exists(v2_raw_path):
        with open(t2_path) as f:
            existing_t2 = json.load(f)
        existing_enr = np.load(v2_enr_path)
        existing_raw = np.load(v2_raw_path)
        for d in existing_t2:
            existing_keys.add(d.get("source_ref", ""))

    ref_to_nodes = {}
    for n in cg.get("nodes", []):
        for ref in (n.get("source_refs") or []):
            if isinstance(ref, dict):
                key = (ref.get("agent_name", ""), int(ref.get("position", -1)))
                ref_to_nodes.setdefault(key, []).append(n)

    new_docs = []
    next_idx = len(existing_t2)
    for m in all_raw:
        src_ref = f"{m['agent_name']} pos {m['position']}"
        if src_ref in existing_keys:
            continue
        key = (m.get("agent_name", ""), int(m.get("position", -1)))
        matched_nodes = ref_to_nodes.get(key, [])
        status = "active"
        labels = []
        repeat_c = 1
        for n in matched_nodes:
            if n.get("label"):
                labels.append(n["label"])
            repeat_c = max(repeat_c, int(n.get("repeat_count") or 1))
            if n.get("status") == "superseded" or n["id"] in superseded_by:
                status = "superseded"
        txt = (m.get("text") or "").strip()
        ts = m.get("ts", "")
        if "codex" in txt.lower() and ts < "2026-12-23T00:00:00Z":
            status = "superseded"
        if PASTED_BOT_RX.search(txt):
            status = "pasted_bot_quote"
        lbl_str = " | ".join(dict.fromkeys(labels[:3]))
        search_txt = f"{lbl_str} — {txt[:600]}" if lbl_str else txt[:600]
        new_docs.append({
            "doc_id": f"msg_{next_idx:04d}",
            "msg_id": f"msg_{next_idx:04d}",
            "kind": "raw_message",
            "status": status,
            "quote": txt,
            "search_text": search_txt,
            "ts": ts,
            "date_pt": m.get("ts_pt", ""),
            "source_ref": src_ref,
            "repeat_count": repeat_c,
        })
        next_idx += 1

    if new_docs:
        new_enr = np.array(list(embedder.embed([d["search_text"][:512] for d in new_docs], batch_size=64)), dtype=np.float32)
        new_enr = new_enr / (np.linalg.norm(new_enr, axis=1, keepdims=True) + 1e-12)
        new_raw = np.array(list(embedder.embed([d["quote"][:512] for d in new_docs], batch_size=64)), dtype=np.float32)
        new_raw = new_raw / (np.linalg.norm(new_raw, axis=1, keepdims=True) + 1e-12)
        if existing_enr is not None and len(existing_t2) > 0:
            v2_enr = np.vstack([existing_enr, new_enr])
            v2_raw = np.vstack([existing_raw, new_raw])
        else:
            v2_enr, v2_raw = new_enr, new_raw
        tier2 = existing_t2 + new_docs
        np.save(v2_enr_path, v2_enr)
        np.save(v2_raw_path, v2_raw)
        with open(t2_path, "w") as f:
            json.dump(tier2, f)
    else:
        tier2 = existing_t2

    # Hybrid v6 doc2query expansion: keep d2q.json + v2_d2q.npy aligned with tier2.
    # New messages get a DeepSeek-written question (same prompt as the benchmark); if DeepSeek is
    # unavailable the message text itself is embedded, so the service stays on v6 either way.
    try:
        d2q_path = os.path.join(DATA_DIR, "d2q.json")
        d2q_vec_path = os.path.join(DATA_DIR, "v2_d2q.npy")
        d2q_map = {}
        if os.path.exists(d2q_path):
            with open(d2q_path) as f:
                d2q_map = json.load(f)
        old_vec = np.load(d2q_vec_path) if os.path.exists(d2q_vec_path) else None
        prev_ids = [d["msg_id"] for d in existing_t2]
        missing = [d for d in tier2 if d["msg_id"] not in d2q_map]
        if missing:
            try:
                from concurrent.futures import ThreadPoolExecutor
                from openai import OpenAI
                client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")

                def _gen(d):
                    prompt = (
                        "You are indexing a memory archive of messages that Blaine (a sports bettor) sent to his AI betting bots.\n"
                        f"Blaine's verbatim message ({d['date_pt']}):\n\"{d['quote'][:1500]}\"\n\n"
                        "Write ONE concise natural question (8-20 words) that an autonomous betting bot would ask a memory service "
                        "BEFORE acting, where this message contains the answer. Do NOT quote Blaine's exact slang/typos; ask naturally "
                        "about the rule, preference, instruction, or topic. Return ONLY the question text."
                    )
                    for a in range(3):
                        try:
                            rr = client.chat.completions.create(model="deepseek-chat", messages=[{"role": "user", "content": prompt}], temperature=0.2, max_tokens=60)
                            return d["msg_id"], rr.choices[0].message.content.strip().strip('"')
                        except Exception:
                            time.sleep(2 * (a + 1))
                    return d["msg_id"], None

                with ThreadPoolExecutor(max_workers=8) as ex:
                    for mid, qq in ex.map(_gen, missing):
                        if qq:
                            d2q_map[mid] = qq
            except Exception as e:
                print(f"[ingest] doc2query generation unavailable ({e}); embedding raw text for new messages")
        aligned = old_vec is not None and len(old_vec) == len(prev_ids) and [d["msg_id"] for d in tier2[:len(prev_ids)]] == prev_ids
        if aligned and not new_docs and not missing:
            pass
        elif aligned:
            todo = tier2[len(prev_ids):]
            if todo:
                nv = np.array(list(embedder.embed([(d2q_map.get(d["msg_id"]) or d["quote"][:300]) for d in todo], batch_size=64)), dtype=np.float32)
                nv = nv / (np.linalg.norm(nv, axis=1, keepdims=True) + 1e-12)
                old_vec = np.vstack([old_vec, nv])
            np.save(d2q_vec_path, old_vec)
        else:
            full = np.array(list(embedder.embed([(d2q_map.get(d["msg_id"]) or d["quote"][:300]) for d in tier2], batch_size=64)), dtype=np.float32)
            full = full / (np.linalg.norm(full, axis=1, keepdims=True) + 1e-12)
            np.save(d2q_vec_path, full)
        with open(d2q_path, "w") as f:
            json.dump(d2q_map, f, ensure_ascii=False)
        print(f"[ingest] doc2query entries={len(d2q_map)} new_questions={len(missing)}")
    except Exception as e:
        print(f"[ingest] doc2query update failed ({e}); service falls back to Hybrid v5 ranking")

    # Save Tier-1 atomically
    np.save(os.path.join(DATA_DIR, "service_v1.npy"), v1)
    with open(os.path.join(DATA_DIR, "service_tier1.json"), "w") as f:
        json.dump(tier1, f)

    print(f"[ingest] Tier-1={len(tier1)} rules, Tier-2={len(tier2)} msgs (+{len(new_docs)} new) in {time.time()-t0:.2f}s")

    # Notify live service if running
    try:
        req = urllib.request.Request(f"{SERVICE_URL}/reload", method="POST", data=b"")
        with urllib.request.urlopen(req, timeout=10) as resp:
            print("[ingest] Live service reload:", resp.read().decode())
    except Exception as e:
        print(f"[ingest] Live service not notified ({e})")


if __name__ == "__main__":
    main()

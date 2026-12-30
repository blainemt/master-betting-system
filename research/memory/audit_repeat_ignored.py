#!/usr/bin/env python3
"""Audit repeated Blaine directives where a bot replied as if the directive were new."""
import collections
import concurrent.futures
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path("/workspace/master-betting")
MEM = ROOT / "research" / "memory"
API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")

SYSTEM_PROMPT = """You are auditing AI bot replies to Blaine Tanner's repeated instructions.
Blaine had ALREADY stated this directive on an earlier date (given as first_date).
Look at Blaine's repeat message and the bot's immediate reply.
Did the bot treat Blaine's directive as if it were BRAND NEW (e.g. "Got it, from now on...", "New rule...", "New standing rule...", "I've saved that...", "Good idea, I'll start...", "Adding that now...", "Noted, I'll begin...") WITHOUT acknowledging that Blaine had already told it this before?

Be strict and accurate:
- flagged = true ONLY when the bot clearly responds as if hearing/adopting the rule for the first time (e.g. "Got it", "New rule", "Saved as a standing rule", "I'll start doing X from now on", "Switching to that now", "Noted, adding that").
- flagged = false if the bot explicitly acknowledges it was already a rule ("You're right, we missed/forgot", "That's already in standing orders", "Fixing our violation of your existing rule") OR if the bot reply is unrelated/empty.

Return ONLY valid JSON:
{"results": [{"idx": int, "flagged": bool, "evidence_phrase": str, "reason": str}]}
"""

def judge_batch(batch: list[dict]) -> list[dict]:
    lines = []
    for i, item in enumerate(batch):
        btxt = (item["blaine_text"] or "").replace("\n", " ")[:240]
        rtxt = (item["bot_reply"] or "").replace("\n", " ")[:420]
        lines.append(
            f"[{i}] Directive: {item['label']} | First stated: {item['first_date']} | Repeat ({item['ts_pt']}, {item['agent_name']}): "
            f"Blaine: \"{btxt}\" || Bot reply: \"{rtxt}\""
        )
    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "\n".join(lines)},
        ],
        "temperature": 0.0,
        "max_tokens": 2500,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")

    for attempt in range(4):
        try:
            req = urllib.request.Request(
                "https://api.deepseek.com/chat/completions",
                data=payload,
                headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=80) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            res = json.loads(d["choices"][0]["message"]["content"]).get("results", [])
            out = []
            for r in res:
                idx = r.get("idx")
                if isinstance(idx, int) and 0 <= idx < len(batch) and r.get("flagged"):
                    it = dict(batch[idx])
                    it["evidence_phrase"] = r.get("evidence_phrase", "")
                    it["reason"] = r.get("reason", "")
                    out.append(it)
            return out
        except Exception as e:
            if attempt == 3:
                print("Batch failed:", e, flush=True)
                return []
            time.sleep(2 * (attempt + 1))
    return []

def main():
    cand_data = json.loads(Path("/tmp/repeat_candidates.json").read_text(encoding="utf-8"))
    replies = json.loads(Path("/tmp/repeat_replies.json").read_text(encoding="utf-8"))

    pairs = []
    for c in cand_data["candidates"]:
        k = f"{c['agent_id']}:{c['position']}"
        rep = replies.get(k, {})
        if not rep.get("bot_reply"):
            continue
        pairs.append({
            **c,
            "blaine_text": rep.get("blaine_text", ""),
            "bot_reply": rep.get("bot_reply", ""),
            "reply_pos": rep.get("reply_pos"),
        })

    batches = [pairs[i:i+15] for i in range(0, len(pairs), 15)]
    print(f"Auditing {len(pairs)} repeat-reply pairs in {len(batches)} DeepSeek batches...", flush=True)
    flagged = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(judge_batch, b) for b in batches]
        for fut in concurrent.futures.as_completed(futs):
            flagged.extend(fut.result())

    # Group by node_id and sort by count descending
    by_node = collections.defaultdict(list)
    for f in flagged:
        by_node[f["node_id"]].append(f)

    summary = []
    for nid, events in by_node.items():
        events.sort(key=lambda x: (x["ts_pt"], x["position"]))
        summary.append({
            "node_id": nid,
            "label": events[0]["label"],
            "first_date": events[0]["first_date"],
            "repeat_ignored_count": len(events),
            "bots": sorted({e["agent_name"] for e in events}),
            "dates": [e["ts_pt"] for e in events],
            "events": [
                {
                    "agent_name": e["agent_name"],
                    "agent_id": e["agent_id"],
                    "position": e["position"],
                    "reply_pos": e["reply_pos"],
                    "ts_pt": e["ts_pt"],
                    "blaine_quote": e["blaine_text"][:220],
                    "bot_reply_excerpt": e["bot_reply"][:260],
                    "evidence_phrase": e["evidence_phrase"],
                    "reason": e["reason"],
                }
                for e in events
            ],
        })
    summary.sort(key=lambda x: (-x["repeat_ignored_count"], x["node_id"]))

    (MEM / "repeat_ignored.json").write_text(json.dumps({
        "audited_pairs": len(pairs),
        "total_flagged_events": len(flagged),
        "directives_flagged": len(summary),
        "by_directive": summary,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Write REPEATED_AS_NEW.md
    md = [
        "# Repeated Directives Treated as New by Bots (REPEATED_AS_NEW)",
        "",
        f"Audited {len(pairs)} repeat occurrences of directives Blaine had previously stated. Flagged **{len(flagged)}** instances across **{len(summary)}** directives where a bot replied as if the rule were brand new.",
        "",
        "Sorted by how many times the directive was treated as new:",
        "",
        "| Count | Directive | Node ID | First Stated | Bots Flagged | Dates Treated as New |",
        "|---:|---|---|---|---|---|",
    ]
    for s in summary:
        dts = "; ".join(s["dates"])
        bots = ", ".join(s["bots"])
        lbl = s["label"].replace("|", "/")[:95]
        md.append(f"| {s['repeat_ignored_count']} | {lbl} | `{s['node_id']}` | {s['first_date']} | {bots} | {dts} |")

    md.append("")
    md.append("## Detailed Evidence")
    md.append("")
    for s in summary:
        md.append(f"### {s['label']} (`{s['node_id']}`) — treated as new ×{s['repeat_ignored_count']}")
        md.append(f"- **First stated:** {s['first_date']}")
        for ev in s["events"]:
            bq = ev["blaine_quote"].replace("\n", " ")
            br = ev["bot_reply_excerpt"].replace("\n", " ")
            md.append(f"- **{ev['ts_pt']} — {ev['agent_name']} (pos {ev['position']} → {ev['reply_pos']})**:")
            md.append(f"  - Blaine: \"{bq}\"")
            md.append(f"  - Bot replied: \"{br}\"")
            md.append(f"  - Evidence: `{ev['evidence_phrase']}` — {ev['reason']}")
        md.append("")

    (MEM / "REPEATED_AS_NEW.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Flagged {len(flagged)} events across {len(summary)} directives. Wrote REPEATED_AS_NEW.md", flush=True)
    for s in summary[:12]:
        print(f"  x{s['repeat_ignored_count']} | {s['node_id']} | bots={s['bots']} | dates={s['dates']}")

if __name__ == "__main__":
    main()

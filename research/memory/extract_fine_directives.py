#!/usr/bin/env python3
"""DeepSeek fine-grained directive extractor over all betting-project Blaine messages."""
import concurrent.futures
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path("/workspace/master-betting")
MEM_DIR = ROOT / "research" / "memory"
RAW_DIR = MEM_DIR / "scan_raw"
OUT_RAW = MEM_DIR / "fine_extractions_raw.jsonl"

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
if not API_KEY:
    raise RuntimeError("DEEPSEEK_API_KEY not set")

PHATIC_RE = re.compile(
    r"^(ok|okay|k|kk|yes|yeah|yep|yup|no|nope|nah|thanks|thank you|thx|ty|cool|nice|great|awesome|good|bet|sure|sounds good|got it|lol|lmao|haha|wow|hmm|hm|wait|what|why|how|huh|\?+|\.+|!+|👍|🙏|🔥)+$",
    re.I,
)

PARENT_THEMES = [
    "rule_never_ask", "rule_be_smart", "rule_always_running", "rule_allow_forever",
    "rule_never_forget", "rule_stake_250", "rule_85_floor", "rule_best_effort_fill",
    "rule_no_auto_cashout", "rule_prot_always", "rule_side_first", "rule_no_tighter_no_ceiling",
    "rule_two_ladders_50_1000x", "rule_ncaab_allowed", "rule_dabble_16_legs",
    "rule_six_core_sports", "rule_prepaid_compute", "rule_no_codex", "rule_personalities",
    "rule_no_disk_issues", "rule_github_daily", "rule_full_backup", "rule_morning_brief",
    "rule_round_table", "rule_plain_dollars", "rule_model_check_every_leg", "rule_minutes_injuries",
    "rule_research_ideas", "rule_spend_authority", "goal_accuracy", "goal_1000x_parlays",
]

SYSTEM_PROMPT = """You are an archivist extracting EVERY distinct directive, preference, ordering/sequencing rule, one-off "remember this" ask, tool/service choice, account/plan/amount, sport/market choice, person/org note, goal, or decision from Blaine Tanner's messages to his sports-betting AI bots.

Rules:
1. Be FINE-GRAINED. Do NOT collapse distinct directives into broad themes. For example:
   - "use Runpod until its usage is done then we only use agent37" -> its own sequencing rule (parent_theme: "rule_prepaid_compute", sequenced_before: "use agent37 only after runpod exhausted").
   - "I upgraded to GitHub Pro" / "I added $50 to runpod" / "I already have kenpom" / "hold off Vercel until you need it" / "never lose tasks that u queue" -> each is its own distinct node!
   - One-off "remember this" asks, specific workflow orders (X first, then Y), specific dollar amounts, specific websites/tools/subscriptions, specific betting mechanics -> each gets its own item.
2. Follow the ATTRIBUTION RULE strictly:
   - "rule": explicit directive, order, constraint, standing preference, or decision Blaine gave.
   - "idea": exploratory suggestion ("what if", "see if", "could we", "maybe try").
   - "remark": pure question, status check, factual info, or casual comment (NEVER tag a pure question as "rule").
3. CRITICAL: "exact_quote" MUST be a VERBATIM substring copied character-for-character from the message text (20 to 240 chars, or the full message if shorter). Never paraphrase or fix typos in exact_quote.
4. Skip messages that are purely conversational filler with zero directive, preference, tool, account, decision, goal, or factual project info.
5. Return ONLY valid JSON: {"items": [ { "msg_idx": int, "slug": str, "type": "rule"|"preference"|"goal"|"decision"|"tool/service"|"person/org"|"sport/market"|"account/plan", "label": str, "tag": "rule"|"idea"|"remark", "status": "active"|"superseded", "parent_theme": str|null, "exact_quote": str, "sequenced_before": str|null, "supersedes": str|null, "conflicts_with": str|null, "applies_to": [str] } ]}
"""

def load_betting_msgs():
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

def is_substantive(text: str) -> bool:
    t = text.strip()
    if not t:
        return False
    if PHATIC_RE.match(t):
        return False
    if len(t) < 8 and not re.search(r"\b(stop|halt|pause|do it|go|yes do|no don)\b", t, re.I):
        return False
    return True

def call_deepseek(batch_id: int, batch: list[dict]) -> tuple[int, list[dict]]:
    lines = []
    for i, m in enumerate(batch):
        txt = m["text"].replace("\r", " ").strip()
        if len(txt) > 900:
            txt = txt[:900] + " ...[truncated]"
        lines.append(f"[{i}] ({m['ts_pt']} | {m['agent_name']} pos={m['position']}): {txt}")
    user_msg = (
        f"Parent themes for optional parent_theme linking: {', '.join(PARENT_THEMES)}\n\n"
        f"Extract all distinct directives/preferences/rules/sequencing/tools/accounts/plans/decisions/ideas from these {len(batch)} messages:\n\n"
        + "\n".join(lines)
    )
    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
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
                headers={
                    "Authorization": f"Bearer {API_KEY}",
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            items = parsed.get("items", [])
            out = []
            for it in items:
                idx = it.get("msg_idx")
                if isinstance(idx, int) and 0 <= idx < len(batch):
                    m = batch[idx]
                    it["agent_id"] = m["agent_id"]
                    it["agent_name"] = m["agent_name"]
                    it["position"] = m["position"]
                    it["ts"] = m["ts"]
                    it["ts_pt"] = m["ts_pt"]
                    it["batch_id"] = batch_id
                    out.append(it)
            return batch_id, out
        except Exception as e:
            if attempt == 3:
                print(f"BATCH {batch_id} FAILED: {e}", flush=True)
                return batch_id, []
            time.sleep(2 * (attempt + 1))
    return batch_id, []

def main():
    msgs = load_betting_msgs()
    sub = [m for m in msgs if is_substantive(m["text"])]
    batch_size = 30
    batches = [sub[i:i+batch_size] for i in range(0, len(sub), batch_size)]
    print(f"Total betting msgs: {len(msgs)}, substantive: {len(sub)}, batches: {len(batches)}", flush=True)

    done_batches = set()
    if OUT_RAW.exists():
        for line in OUT_RAW.read_text(encoding="utf-8").split("\n"):
            if line.strip():
                try:
                    done_batches.add(json.loads(line).get("batch_id"))
                except Exception:
                    pass
    todo = [(i, b) for i, b in enumerate(batches) if i not in done_batches]
    print(f"Already done batches: {len(done_batches)}, remaining: {len(todo)}", flush=True)

    t0 = time.time()
    total_items = 0
    with OUT_RAW.open("a", encoding="utf-8") as f:
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
            futs = [ex.submit(call_deepseek, bid, b) for bid, b in todo]
            completed = 0
            for fut in concurrent.futures.as_completed(futs):
                bid, items = fut.result()
                for it in items:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
                f.flush()
                total_items += len(items)
                completed += 1
                if completed % 15 == 0 or completed == len(todo):
                    print(f"  Progress: {completed}/{len(todo)} batches ({total_items} new items, {time.time()-t0:.1f}s)", flush=True)
    print(f"DONE in {time.time()-t0:.1f}s. Added {total_items} raw extracted items.", flush=True)

if __name__ == "__main__":
    main()

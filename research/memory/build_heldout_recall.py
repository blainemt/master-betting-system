#!/usr/bin/env python3
"""Build a fresh held-out 100-message raw recall set, same method as build_benchmarks.py, excluding the original 100."""
import json, os, random, re, time, glob
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI

random.seed(20261230)
msgs = []
for path in sorted(glob.glob("/workspace/master-betting/research/memory/scan_raw/*.jsonl")):
    for line in open(path):
        if line.strip():
            d = json.loads(line)
            if d.get("agent_name") in ("Daymaker", "Daymaker 2"):
                continue
            msgs.append(d)
msgs.sort(key=lambda x: (x.get("ts", ""), x.get("agent_id", ""), int(x.get("position", 0))))
for i, m in enumerate(msgs):
    m["svc_msg_id"] = f"msg_{i:04d}"
print("messages", len(msgs))
orig = json.load(open("/var/tmp/memory_bench/data/recall_100.json"))
orig_ids = {o["msg_id"] for o in orig}
orig_norm = {re.sub(r"\W+", " ", o["expected_quote"].lower()).strip()[:80] for o in orig}

DIRECTIVE_RX = re.compile(
    r"\b(make sure|never |always |don't |dont |stop |need to|should |must |rule|remember|every |focus on|use |no longer|instead|first |priorit|keep |set |turn |toggle |put |do not|want you|figure out|build |run |save |update)",
    re.I,
)
SKIP_RX = re.compile(r"^(from claude|by the way from claude|here's MLB|MLBBM —|http|https://)", re.I)
cands = []
for m in msgs:
    t = (m.get("text") or "").strip()
    if len(t) < 28 or len(t) > 420 or SKIP_RX.search(t):
        continue
    if '"' in t and len(t) > 220 and ("My disk" in t or "I read the hub" in t):
        continue
    if m["svc_msg_id"] in orig_ids:
        continue
    if DIRECTIVE_RX.search(t):
        cands.append(m)
print("held-out candidates", len(cands))

def pick_unique(pool, n, seen):
    out = []; pool = list(pool); random.shuffle(pool)
    for m in pool:
        nm = re.sub(r"\W+", " ", m["text"].lower()).strip()[:80]
        if nm in seen: continue
        seen.add(nm); out.append(m)
        if len(out) >= n: break
    return out

seen = set(orig_norm)
non_grok = [m for m in cands if m.get("agent_name") != "Grok Bot"]
sel = pick_unique(non_grok, 22, seen)
mc = {ym: sum(1 for m in sel if m.get("ts", "").startswith(ym)) for ym in ("2026-10", "2026-11", "2026-12")}
for ym, tgt in (("2026-10", 20), ("2026-11", 25)):
    sel += pick_unique([m for m in cands if m.get("agent_name") == "Grok Bot" and m.get("ts", "").startswith(ym)], max(0, tgt - mc[ym]), seen)
sel += pick_unique([m for m in cands if m.get("agent_name") == "Grok Bot" and m.get("ts", "").startswith("2026-12")], 100 - len(sel), seen)
sel = sel[:100]
print("selected", len(sel), {ym: sum(1 for m in sel if m.get("ts","").startswith(ym)) for ym in ("2026-10","2026-11","2026-12")}, "non-grok", sum(1 for m in sel if m.get("agent_name") != "Grok Bot"))

client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")
def make_question(idx_m):
    idx, m = idx_m
    prompt = (
        "You are building a realistic memory-retrieval benchmark for AI betting agents.\n"
        f"Blaine's verbatim message ({m['ts_pt']}, chat: {m['agent_name']}):\n"
        f'"{m["text"]}"\n\n'
        "Write ONE concise natural question (10-20 words) that an autonomous betting bot would ask "
        "a memory service BEFORE acting, where this message contains the answer. "
        "Do NOT quote Blaine's exact slang/typos; ask naturally about the rule, preference, or constraint. "
        "Return ONLY the question text."
    )
    for attempt in range(3):
        try:
            resp = client.chat.completions.create(model="deepseek-chat", messages=[{"role": "user", "content": prompt}], temperature=0.2, max_tokens=60)
            return idx, resp.choices[0].message.content.strip().strip('"')
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return idx, f"What did Blaine instruct regarding {m['text'][:60]}?"

qs = {}
with ThreadPoolExecutor(max_workers=10) as ex:
    for f in as_completed([ex.submit(make_question, (i, m)) for i, m in enumerate(sel)]):
        i, q = f.result(); qs[i] = q
out = [{"id": f"H{i+1:03d}", "msg_id": m["svc_msg_id"], "ts": m["ts"], "ts_pt": m["ts_pt"], "agent_name": m["agent_name"], "position": m["position"], "question": qs[i], "expected_quote": m["text"]} for i, m in enumerate(sel)]
json.dump(out, open("/var/tmp/memory_bench/data/recall_heldout_100.json", "w"), indent=2, ensure_ascii=False)
print("wrote held-out", len(out))

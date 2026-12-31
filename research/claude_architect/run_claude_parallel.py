#!/usr/bin/env python3
"""Parallel Claude Max worker — claims one queued CLA-* brief atomically and executes it with `claude -p`.
Allows 3+ concurrent Claude Architect workers to drain queue.json simultaneously without stepping on each other.
"""
import argparse, datetime as dt, fcntl, json, os, re, subprocess, sys, time
from pathlib import Path

REPO = Path("/workspace/master-betting")
BASE = REPO / "research" / "claude_architect"
QUEUE = BASE / "queue.json"
CLAIM_LOCK = Path("/tmp/claude_architect_claim.lock")
COOLDOWN_FILE = Path("/tmp/claude_parallel_rate_limit_until.epoch")
LOGS = BASE / "logs"
LOGS.mkdir(parents=True, exist_ok=True)
PT = dt.timezone(dt.timedelta(hours=-8))
RATE_RE = re.compile(
    r"rate.?limit|\b429\b|usage limit|5-hour limit|weekly limit|hit your .*limit|limit.*resets|limit reached|quota|too many requests|overloaded|\b529\b",
    re.I,
)

def now_pt():
    return dt.datetime.now(PT).isoformat(timespec="seconds")

def cooldown_remaining() -> float:
    try:
        until = float(COOLDOWN_FILE.read_text().strip())
        return max(0.0, until - time.time())
    except Exception:
        return 0.0

def set_cooldown(seconds: int = 300):
    try:
        COOLDOWN_FILE.write_text(f"{time.time() + seconds:.1f}\n")
    except Exception:
        pass

def write_queue(q: dict):
    """Atomic replace so readers never observe a partially written queue.json."""
    tmp = QUEUE.with_name(f"queue.json.w{os.getpid()}.tmp")
    tmp.write_text(json.dumps(q, indent=2) + "\n")
    os.replace(tmp, QUEUE)

def claim_next(worker_id: int):
    with open(CLAIM_LOCK, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        if cooldown_remaining() > 0:
            return None
        q = json.loads(QUEUE.read_text())
        eligible = [x for x in q["items"] if x.get("status") in ("queued", "rate_limited")]
        eligible.sort(key=lambda x: (x.get("priority", 99), x["id"]))
        if not eligible:
            return None
        item = eligible[0]
        item["status"] = "in_progress"
        item["started_pt"] = now_pt()
        item["updated_pt"] = now_pt()
        item["worker_id"] = worker_id
        item["attempts"] = item.get("attempts", 0) + 1
        q["updated_pt"] = now_pt()
        write_queue(q)
        return dict(item)

def finish_item(item_id: str, status: str, outcome: str, duration_s: int, refund_attempt: bool = False):
    with open(CLAIM_LOCK, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        q = json.loads(QUEUE.read_text())
        for x in q["items"]:
            if x["id"] == item_id:
                x["status"] = status
                x["last_outcome"] = outcome
                x["last_duration_s"] = duration_s
                x["updated_pt"] = now_pt()
                if refund_attempt and x.get("attempts", 0) > 0:
                    x["attempts"] = x["attempts"] - 1
                if status == "completed":
                    x["completed_pt"] = now_pt()
                break
        q["updated_pt"] = now_pt()
        write_queue(q)

PERSONALITY = (
    "PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.\n"
    "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
    "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
)

def _with_personality(prompt, identity=""):
    ident = str(identity).lower()
    if "psych_experiment" in ident or re.search(r"(^|[/_.-])(optimist|pessimist)([/_.-]|$)", ident):
        return prompt
    if "PERSONALITY: The " in prompt and "MINDSET: WE hit the targets" in prompt:
        return prompt
    return prompt + "\n\n" + PERSONALITY

def run_brief(item: dict, worker_id: int) -> int:
    cid = item["id"]
    report = item["report"]
    model = item.get("model", "fable")
    effort = item.get("effort", "xhigh")
    max_turns = str(item.get("max_turns", 75))
    inputs_str = "\n".join(f"- {p}" for p in item.get("inputs", []))
    prompt = (
        f"You are Claude Architect (Worker {worker_id}) working on {cid}: {item['title']}.\n"
        f"Write your complete, publication-grade quantitative report to `{report}` inside `/workspace/master-betting`.\n"
        f"HARD RULES: Never print secrets/env vars. Never open live SQLite DBs (`master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`). "
        f"Never edit production code, never restart daemons, never git push. You may run read-only DuckDB/Python queries on parquet/CSV/markdown files.\n\n"
        f"Key reference inputs:\n{inputs_str}\n\n"
        f"Brief:\n{item['brief']}\n"
    )
    prompt = _with_personality(prompt, str(cid) + "/" + str(report))
    ts = dt.datetime.now(PT).strftime("%Y%m%dT%H%M%S")
    log_file = LOGS / f"{cid}_w{worker_id}_{ts}.log"
    cmd = [
        "/home/box/.local/bin/claude", "-p",
        "--model", model,
        "--fallback-model", "opus,sonnet",
        "--effort", effort,
        "--permission-mode", "acceptEdits",
        "--max-turns", max_turns,
        prompt,
    ]
    t0 = time.time()
    print(f"[{now_pt()}] w{worker_id} START {cid} ({model}/{effort}) -> {report}", flush=True)
    with open(log_file, "w") as lf:
        proc = subprocess.run(cmd, cwd=str(REPO), stdout=lf, stderr=subprocess.STDOUT, timeout=3600)
    dur = int(time.time() - t0)
    out_txt = log_file.read_text(errors="ignore")[-4000:]
    report_path = REPO / report
    if RATE_RE.search(out_txt):
        set_cooldown(300)
        finish_item(cid, "rate_limited", f"rate_limited_rc_{proc.returncode}", dur, refund_attempt=True)
        print(f"[{now_pt()}] w{worker_id} RATE_LIMIT {cid} ({dur}s) — shared 5m cooldown set", flush=True)
        return 4
    if report_path.exists() and report_path.stat().st_size > 500:
        finish_item(cid, "completed", "completed", dur)
        print(f"[{now_pt()}] w{worker_id} DONE {cid} ({dur}s, {report_path.stat().st_size}B)", flush=True)
        return 0
    finish_item(cid, "failed", f"rc_{proc.returncode}_no_report", dur)
    print(f"[{now_pt()}] w{worker_id} FAIL {cid} rc={proc.returncode} ({dur}s)", flush=True)
    return 1



# CB-6 (Dec 30 2026): reversible pause gate for plan-billed Claude CLI work.
# While research/claude_architect/CLAUDE_CLI_PAUSE.json exists with "paused": true and now < until_epoch,
# this process does not claim or start any brief. Delete the file (or set paused=false) to resume.
def cb6_cli_paused() -> bool:
    import json as _j, time as _t
    try:
        p = Path("/workspace/master-betting/research/claude_architect/CLAUDE_CLI_PAUSE.json")
        if not p.exists():
            return False
        d = _j.loads(p.read_text())
        if not d.get("paused", False):
            return False
        until = d.get("until_epoch")
        return until is None or _t.time() < float(until)
    except Exception:
        return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker-id", type=int, required=True)
    args = ap.parse_args()
    while True:
        if cb6_cli_paused():
            print(f"[{now_pt()}] w{args.worker_id} CB-6 pause active (CLAUDE_CLI_PAUSE.json); not claiming briefs, sleeping 60s", flush=True)
            time.sleep(60)
            continue
        rem = cooldown_remaining()
        if rem > 0:
            time.sleep(min(60, rem + 1))
            continue
        item = claim_next(args.worker_id)
        if not item:
            print(f"[{now_pt()}] w{args.worker_id} queue empty or cooldown active, sleeping 60s", flush=True)
            time.sleep(60)
            continue
        try:
            rc = run_brief(item, args.worker_id)
        except Exception as e:
            finish_item(item["id"], "failed", f"exc:{e}", 0)
            rc = 1
        time.sleep(300 if rc == 4 else 10)

if __name__ == "__main__":
    main()

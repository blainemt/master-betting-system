#!/usr/bin/env python3
"""GB-177 Tier-3 fallback: execute staged markdown research briefs with the direct DeepSeek API
when Claude, Freebuff/OpenCode and DAEX are all unavailable.

Reads briefs from research/ops/llm_routine_dispatcher/deepseek_pending/*.md, attaches short excerpts
of referenced derived input files (never any .db / -wal / -shm), calls the DeepSeek chat API, and
writes research/ops/llm_routine_dispatcher/reports/deepseek_<brief>.md.

The API key is read from the DEEPSEEK_API_KEY environment variable and is never printed or logged.
Cost guard: at most DS_MAX_CALLS_PER_DAY calls per Pacific day (default 12), tracked in
deepseek_usage_gb177.json. Research only; output is a report, nothing is executed or placed.

Usage:
  deepseek_fallback_runner.py [--max N] [--dry-run]   # dry-run builds prompts, makes no API call
  deepseek_fallback_runner.py --selftest             # mocked API, temp dirs, no network
"""
import argparse, datetime as dt, json, os, re, shutil, sys, tempfile, urllib.request
from pathlib import Path

REPO = Path("/workspace/master-betting")
BASE = REPO / "research" / "ops" / "llm_routine_dispatcher"
PENDING = BASE / "deepseek_pending"
DONE = BASE / "deepseek_done"
REPORTS = BASE / "reports"
USAGE = BASE / "deepseek_usage_gb177.json"
API_URL = os.environ.get("DEEPSEEK_API_URL", "https://api.deepseek.com/chat/completions")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
MAX_PER_DAY = int(os.environ.get("DS_MAX_CALLS_PER_DAY", "12"))
PT = dt.timezone(dt.timedelta(hours=-8))
MAX_INPUT_CHARS = 6000
MAX_TOTAL_CONTEXT = 40000
FORBIDDEN = re.compile(r"(\.db$|-wal$|-shm$|master\.db|pm\.db|snapshots\.db)", re.I)

SYSTEM = ("You are a careful sports-betting research analyst. Research and analysis only: never place bets, "
          "never suggest editing live model code, never include secrets. Sports scope: NBA, NFL, NHL, NCAAB, "
          "NCAAF, MLB. Include near-miss lines and inverse sides. Flag possible false positives. Evaluation "
          "data for backtests must be dated on or before 2026-12-26. Write a structured markdown report with "
          "sections: Summary, Findings, Evidence and data used, Near-miss / inverse lines, Risks and false-"
          "positive checks, Recommended next tests. " +
          "PERSONALITY: The Workforce/Scientist — tireless, rigorous, ships tested edges.\n" + "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n" + "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n")


def today():
    return dt.datetime.now(PT).strftime("%Y-%m-%d")


def usage_today():
    try:
        u = json.loads(USAGE.read_text())
    except Exception:
        u = {}
    return int(u.get(today(), 0))


def bump_usage():
    try:
        u = json.loads(USAGE.read_text())
    except Exception:
        u = {}
    u = {k: v for k, v in u.items() if k >= (dt.datetime.now(PT) - dt.timedelta(days=7)).strftime("%Y-%m-%d")}
    u[today()] = int(u.get(today(), 0)) + 1
    USAGE.write_text(json.dumps(u, indent=1))


def referenced_inputs(text):
    out = []
    for m in re.finditer(r"(research/[A-Za-z0-9_./-]+|[A-Z][A-Z_]+\.md)", text):
        p = m.group(1).rstrip(".,;:)")
        if p not in out and not FORBIDDEN.search(p):
            out.append(p)
    return out[:12]


def build_prompt(brief_path):
    text = brief_path.read_text(errors="replace")
    parts = [text]
    total = len(text)
    for rel in referenced_inputs(text):
        p = REPO / rel
        if not p.is_file() or FORBIDDEN.search(str(p)) or p.suffix.lower() not in (".md", ".json", ".csv", ".txt", ".jsonl"):
            continue
        try:
            ex = p.read_text(errors="replace")[:MAX_INPUT_CHARS]
        except Exception:
            continue
        if total + len(ex) > MAX_TOTAL_CONTEXT:
            break
        parts.append(f"\n\n--- INPUT FILE {rel} (excerpt) ---\n{ex}")
        total += len(ex)
    return "".join(parts)


def call_api(prompt, timeout=240):
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY not set")
    body = json.dumps({"model": MODEL, "messages": [{"role": "system", "content": SYSTEM},
                                                     {"role": "user", "content": prompt}],
                       "temperature": 0.3, "max_tokens": 6000}).encode()
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    return data["choices"][0]["message"]["content"], data.get("usage", {})


def run(max_n=2, dry=False, api=call_api):
    PENDING.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    results = []
    for brief in sorted(PENDING.glob("*.md"))[:max_n]:
        if usage_today() >= MAX_PER_DAY:
            results.append({"brief": brief.name, "result": "daily_cap_reached"})
            break
        prompt = build_prompt(brief)
        if dry:
            results.append({"brief": brief.name, "result": "dry_run", "prompt_chars": len(prompt)})
            continue
        try:
            bump_usage()
            content, use = api(prompt)
        except Exception as e:
            results.append({"brief": brief.name, "result": f"error {type(e).__name__}"})
            continue
        out = REPORTS / f"deepseek_{brief.stem}.md"
        hdr = (f"<!-- Tier-3 DeepSeek fallback report, model {MODEL}, "
               f"{dt.datetime.now(PT):%Y-%m-%d %H:%M} PT, tokens {use.get('total_tokens', '?')} -->\n\n")
        out.write_text(hdr + content)
        DONE.mkdir(parents=True, exist_ok=True)
        shutil.move(str(brief), str(DONE / brief.name))
        results.append({"brief": brief.name, "result": "report_written", "report": os.path.relpath(out, REPO) if str(out).startswith(str(REPO)) else str(out)})
    return results


def selftest():
    global PENDING, DONE, REPORTS, USAGE, REPO
    saved = (PENDING, DONE, REPORTS, USAGE, REPO)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        REPO = td
        PENDING = td / "pending"; REPORTS = td / "reports"; DONE = td / "done"; USAGE = td / "usage.json"
        PENDING.mkdir()
        (td / "research").mkdir()
        (td / "research" / "NOTE.md").write_text("derived note: leg hit rate 0.91")
        (PENDING / "LLMR-test.md").write_text("# brief\nRead research/NOTE.md and data/master.db\n")
        prompt = build_prompt(PENDING / "LLMR-test.md")
        calls = []
        def fake(p, timeout=0):
            calls.append(len(p))
            return "## Summary\nmock report", {"total_tokens": 10}
        dry = run(dry=True, api=fake)
        res = run(api=fake)
        ok = (dry[0]["result"] == "dry_run" and len(calls) == 1 and res[0]["result"] == "report_written"
              and (REPORTS / "deepseek_LLMR-test.md").exists() and not (PENDING / "LLMR-test.md").exists()
              and "derived note" in prompt and "master.db" not in "".join(
                  x for x in prompt.split("--- INPUT FILE")[1:]))
        print(json.dumps({"selftest_ok": ok, "dry": dry, "run": res, "api_calls": len(calls)}))
    PENDING, DONE, REPORTS, USAGE, REPO = saved


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    else:
        print(json.dumps(run(a.max, a.dry_run), indent=1))

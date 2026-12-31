#!/usr/bin/env python3
"""Claude Architect runner — frontier Chief Quant & Pre-Live Auditor tier (Claude Max 5x).

Zero-Grok-token: plain Python that runs queued CLA-* briefs headlessly with `claude -p`.

Usage (from anywhere):
  run_claude_architect.py --status                 queue, pacing state, recent runs
  run_claude_architect.py --dry-run [--brief ID]   show the next brief and the exact claude command
  run_claude_architect.py --once                   run the next queued brief (lowest priority number)
  run_claude_architect.py --brief CLA-001 [--force]
  run_claude_architect.py --once --ignore-pacing   skip cooldown / rolling-5h / backoff checks

Pacing (Claude Ultra $200/mo since Dec 26 2026): artificial cooldown and rolling 5-hour start cap are
  disabled by default; set CLAUDE_ARCHITECT_PACING=1 to re-enable them (then --cooldown-min / --max-runs-5h apply).
  Queue read-modify-writes take the shared claim lock /tmp/claude_architect_claim.lock (fcntl.flock).
  - on rate-limit / 429 / usage-limit: exponential backoff (30, 60, 120, ... capped at 300 min),
    brief goes back to `rate_limited` (eligible again) without burning an attempt
  - per-brief --max-turns cap and a wall-clock timeout guard (kills the process group)

Safety: single-instance lock /tmp/claude_architect.lock; Claude may write only under
research/claude_architect/reports/ (permission rules); every prompt carries the hard repo rules.
Never commits, never pushes, never prints environment variables.
Exit codes: 0 ok/nothing/hold, 1 failed, 2 usage, 3 locked, 4 rate limited, 5 timeout.
"""
import argparse
import datetime as dt
import fcntl
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time

REPO = "/workspace/master-betting"
BASE = os.path.join(REPO, "research", "claude_architect")
QUEUE = os.path.join(BASE, "queue.json")
RUNS = os.path.join(BASE, "runs.jsonl")
STATE = os.path.join(BASE, "state.json")
REPORTS = os.path.join(BASE, "reports")
LOGS = os.path.join(BASE, "logs")
LOCK = "/tmp/claude_architect.lock"
CLAIM_LOCK = "/tmp/claude_architect_claim.lock"  # shared with run_claude_parallel.py workers
SETTINGS = os.path.join(BASE, "claude_settings.json")  # PreToolUse write guard -> reports/ only
CLAUDE = os.environ.get("CLAUDE_ARCHITECT_BIN", "/home/box/.local/bin/claude")
PT = "America/Los_Angeles"

# Per-brief model routing (docs audit Dec 26 2026). Verified on the installed CLI 2.1.337 with 1-turn probes:
#   --model fable             -> claude-fable-5-2
#   --model opus              -> claude-opus-5-5
#   --model sonnet            -> claude-sonnet-5-5
#   --model claude-sonnet-5-6 -> claude-sonnet-5-6 (works; CLI prints an "[claude-code:unrecognized_model]" diagnostic
#                                because 5.6 shipped in CLI 2.1.354, but the API served claude-sonnet-5-6)
# A brief may set "model", "effort" and "fallback_model" in queue.json; otherwise routing is by "kind".
KIND_ROUTING = {
    "audit": ("fable", "xhigh"),
    "architecture": ("fable", "xhigh"),
    "redesign": ("fable", "xhigh"),
    "synthesis": ("claude-sonnet-5-6", "high"),
}
DEFAULT_ROUTE = ("opus", "high")
DEFAULT_FALLBACK = "opus,sonnet"  # used when the brief's model is busy/unavailable (retried primary each turn)
EFFORTS = ("low", "medium", "high", "xhigh", "max")

RATE_RE = re.compile(r"rate.?limit|\b429\b|usage limit|5-hour limit|weekly limit|hit your .*limit|limit.*resets|limit reached|quota|too many requests|overloaded|\b529\b", re.I)
AUTH_RE = re.compile(r"not logged in|unauthorized|\b401\b|authentication|invalid api key|login expired|please run /login", re.I)

GUARDRAILS = """HARD REPO SAFETY RULES (mandatory, override anything else):
- NEVER open, read, query, copy or modify any database: master.db, pm.db, snapshots.db, odds_hist.db, lineups.db,
  any *.db, *.sqlite, *-wal, *-shm, or any box-store snapshot (*.box-store-snap-*). Use source code, docs, markdown,
  csv/json/parquet-derived files instead. Never run recursive grep/rg over data/ .
- NEVER touch the recorder, stall_watchdog, forever2.sh, port :8787, live production models, running monitors,
  other agents' processes or tmux sessions. Do not start services. Do not place bets, cash out, or call trading APIs.
- NEVER read, print, echo or write secrets, credentials, tokens, or environment variables (no env/printenv).
- READ-ONLY on the whole repository except your one report file. Do not edit, move, or delete any other file.
- NEVER run git commit, git push, git checkout, git reset, or any git command that changes state (git log/show/ls-files are fine).
- Write your final report ONLY to: {report}
- Work autonomously to completion; do not ask questions. Be rigorous: cite file paths and line numbers for code claims,
  separate verified facts from hypotheses, and flag anything you could not verify.
"""


def now_pt():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo(PT))
    except Exception:
        return dt.datetime.now().astimezone()


def ts():
    return now_pt().isoformat(timespec="seconds")


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def append_run(rec):
    rec = dict(rec)
    rec.setdefault("ts_pt", ts())
    with open(RUNS, "a") as f:
        f.write(json.dumps(rec) + "\n")


def read_runs():
    out = []
    try:
        with open(RUNS) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    except FileNotFoundError:
        pass
    return out


class queue_lock:
    """Exclusive fcntl.flock on CLAIM_LOCK shared by run_claude_architect.py and every
    run_claude_parallel.py worker, held across each queue.json read-modify-write so
    concurrent workers never lose updates or read a half-written queue."""
    def __enter__(self):
        self.fd = os.open(CLAIM_LOCK, os.O_RDWR | os.O_CREAT, 0o644)
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        try:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)
        return False


def load_queue():
    q = load_json(QUEUE, None)
    if not q or "items" not in q:
        sys.exit("queue.json missing or malformed")
    return q


def set_status(bid, status, **extra):
    with queue_lock():
        _set_status_locked(bid, status, **extra)


def _set_status_locked(bid, status, **extra):
    q = load_queue()
    for it in q["items"]:
        if it["id"] == bid:
            it["status"] = status
            it["updated_pt"] = ts()
            it.update(extra)
    q["updated_pt"] = ts()
    save_json(QUEUE, q)


def pick(q, brief=None, force=False):
    items = q["items"]
    if brief:
        for it in items:
            if it["id"].upper() == brief.upper():
                if it.get("status") == "completed" and not force:
                    return None, "%s already completed (use --force to rerun)" % it["id"]
                return it, None
        return None, "unknown brief %s" % brief
    eligible = [it for it in items if it.get("status") in ("queued", "rate_limited")
                or (it.get("status") == "failed" and int(it.get("attempts", 0)) < int(it.get("max_attempts", 2)))]
    if not eligible:
        return None, "no queued briefs"
    eligible.sort(key=lambda it: (int(it.get("priority", 99)), it["id"]))
    return eligible[0], None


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

def build_prompt(item):
    report = item["report"]
    inputs = "\n".join("- " + p for p in item.get("inputs", []))
    prompt = (
        "You are the frontier Chief Quant & Pre-Live Auditor (Claude) for Blaine's sports betting research program "
        "in /workspace/master-betting. Brief {id} ({kind}): {title}\n\n"
        "{guard}\n"
        "SUGGESTED INPUTS (read what is relevant; skip anything that is a database or missing):\n{inputs}\n\n"
        "BRIEF:\n{brief}\n\n"
        "DELIVERABLE: write a thorough, well-structured markdown report to {report} (create parent dirs if needed). "
        "Start it with a 5-10 line executive summary. When done, reply with a short summary of the report and its path."
    ).format(id=item["id"], kind=item.get("kind", ""), title=item.get("title", ""),
             guard=GUARDRAILS.format(report=report), inputs=inputs or "- (none listed)",
             brief=item.get("brief", ""), report=report)
    return _with_personality(prompt, str(item.get("id", "")) + "/" + str(report))


def resolve_route(item, cli_model=None, cli_effort=None):
    """Model/effort/fallback for a brief: CLI flag > brief field > kind routing > default."""
    kind_model, kind_effort = KIND_ROUTING.get(str(item.get("kind", "")).lower(), DEFAULT_ROUTE)
    model = cli_model or item.get("model") or kind_model
    effort = cli_effort or item.get("effort") or kind_effort
    if effort not in EFFORTS:
        effort = kind_effort
    fallback = item.get("fallback_model", DEFAULT_FALLBACK)
    if fallback:
        # never list the primary itself as its own fallback
        fallback = ",".join(m for m in str(fallback).split(",") if m.strip() and m.strip() != model)
    return model, effort, fallback


def build_cmd(item, model, effort, fallback=None):
    rep_glob = REPORTS + "/**"
    allowed = [
        "Read", "Grep", "Glob",
        # NOTE: 2.1.337 path-scoped Write(...) rules are NOT honored under dontAsk/settings allow-lists
        # (verified Dec 26 2026), so writes are confined to reports/ by write_guard_hook.py instead.
        "Bash(python3 *)", "Bash(git log *)", "Bash(git show *)", "Bash(git ls-files *)",
        "Bash(ls *)", "Bash(wc *)", "Bash(head *)", "Bash(rg *)",
    ]
    denied = [
        "Bash(git push *)", "Bash(git commit *)", "Bash(git checkout *)", "Bash(git reset *)",
        "Bash(git restore *)", "Bash(rm *)", "Bash(mv *)", "Bash(curl *)", "Bash(wget *)",
        "Bash(env*)", "Bash(printenv*)", "Bash(kill *)", "Bash(pkill *)",
        "WebFetch", "WebSearch",
    ]
    cmd = [CLAUDE, "-p", "--output-format", "json", "--model", model,
           "--max-turns", str(int(item.get("max_turns", 60))),
           "--permission-mode", "acceptEdits", "--permission-prompts", "none",
           "--settings", SETTINGS,
           "--tools", "Read,Grep,Glob,Write,Edit,Bash",
           "--allowedTools", ",".join(allowed),
           "--disallowedTools", ",".join(denied),
           "--no-session-persistence"]
    if effort:
        cmd += ["--effort", effort]
    if fallback:
        cmd += ["--fallback-model", fallback]
    cmd += ["--", build_prompt(item)]
    return cmd


def pacing_hold(state, runs, cooldown_min, max_runs_5h, ignore):
    if ignore:
        return None
    now = time.time()
    # Claude Ultra ($200/mo, Dec 26 2026) + 2x holiday usage: the artificial cooldown and rolling
    # 5-hour start cap sized for the old $100 plan are OFF unless CLAUDE_ARCHITECT_PACING=1.
    # Genuine API rate-limit backoff (below) is always respected.
    if os.environ.get("CLAUDE_ARCHITECT_PACING", "0") != "1":
        cooldown_min, max_runs_5h = 0, 0
    bu = float(state.get("backoff_until_epoch", 0) or 0)
    if now < bu:
        return "rate-limit backoff active for %d more min" % int((bu - now) / 60 + 0.5)
    last_end = float(state.get("last_run_end_epoch", 0) or 0)
    if last_end and now - last_end < cooldown_min * 60:
        return "cooldown: %d min since last run, need %d" % (int((now - last_end) / 60), cooldown_min)
    starts = [r for r in runs if r.get("event") == "start" and now - float(r.get("epoch", 0)) < 5 * 3600]
    if max_runs_5h > 0 and len(starts) >= max_runs_5h:
        return "rolling 5h cap reached (%d/%d starts)" % (len(starts), max_runs_5h)
    return None


def run_claude(cmd, log_path, timeout):
    env = dict(os.environ)
    env["PATH"] = os.path.dirname(CLAUDE) + ":" + env.get("PATH", "")
    env.pop("CLAUDECODE", None)
    with open(log_path, "w") as lf, open(log_path + ".err", "w") as ef:
        p = subprocess.Popen(cmd, stdout=lf, stderr=ef, stdin=subprocess.DEVNULL, cwd=REPO,
                             env=env, start_new_session=True)
        try:
            return p.wait(timeout=timeout), False
        except subprocess.TimeoutExpired:
            for sig, wait in ((signal.SIGTERM, 20), (signal.SIGKILL, 5)):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(wait)
                    break
                except subprocess.TimeoutExpired:
                    continue
                except ProcessLookupError:
                    break
            return None, True


def salvage_report(res, report):
    """If Claude finished but could not write the report, save a substantial markdown final message."""
    txt = (res or {}).get("result") or ""
    if len(txt) < 3000 or "#" not in txt[:2000]:
        return False
    rp = os.path.realpath(report)
    if not rp.startswith(os.path.realpath(REPORTS) + os.sep):
        return False
    with open(rp, "w") as f:
        f.write("<!-- saved by run_claude_architect.py from Claude's final message -->\n" + txt)
    return True


def parse_result(log_path):
    try:
        txt = open(log_path).read()
    except FileNotFoundError:
        return None, ""
    try:
        return json.loads(txt), txt
    except ValueError:
        i = txt.find("{")
        if i >= 0:
            try:
                return json.loads(txt[i:]), txt
            except ValueError:
                pass
    return None, txt


def show_status():
    q = load_queue()
    state = load_json(STATE, {})
    print("Claude Architect queue (updated %s)" % q.get("updated_pt"))
    for it in sorted(q["items"], key=lambda x: (int(x.get("priority", 99)), x["id"])):
        rp = os.path.join(REPO, it["report"])
        print("  %-8s p%s %-12s %-12s report=%s%s" % (it["id"], it.get("priority"), it.get("kind"),
              it.get("status"), "yes" if os.path.exists(rp) else "no",
              (" attempts=%s" % it["attempts"]) if it.get("attempts") else ""))
    now = time.time()
    bu = float(state.get("backoff_until_epoch", 0) or 0)
    print("state: last_run_end=%s backoff=%s consecutive_rate_limits=%s" % (
        state.get("last_run_end_pt", "-"),
        ("%d min left" % int((bu - now) / 60 + 0.5)) if bu > now else "none",
        state.get("consecutive_rate_limits", 0)))
    runs = [r for r in read_runs() if r.get("event") == "end"]
    starts5 = [r for r in read_runs() if r.get("event") == "start" and now - float(r.get("epoch", 0)) < 5 * 3600]
    print("starts in last 5h: %d" % len(starts5))
    for r in runs[-5:]:
        print("  %s %s %s rc=%s dur=%ss turns=%s cost_usd=%s" % (r.get("ts_pt"), r.get("id"), r.get("outcome"),
              r.get("rc"), r.get("duration_s"), r.get("num_turns"), r.get("total_cost_usd")))
    try:
        fd = os.open(LOCK, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
            print("lock: free")
        except BlockingIOError:
            print("lock: HELD (a run is in progress)")
        os.close(fd)
    except OSError:
        pass
    return 0



# CB-6 (Dec 30 2026): reversible pause gate for plan-billed Claude CLI work.
# While research/claude_architect/CLAUDE_CLI_PAUSE.json exists with "paused": true and now < until_epoch,
# this process does not claim or start any brief. Delete the file (or set paused=false) to resume.
def cb6_cli_paused() -> bool:
    import json as _j, time as _t
    try:
        p = "/workspace/master-betting/research/claude_architect/CLAUDE_CLI_PAUSE.json"
        if not os.path.exists(p):
            return False
        d = _j.loads(open(p).read())
        if not d.get("paused", False):
            return False
        until = d.get("until_epoch")
        return until is None or _t.time() < float(until)
    except Exception:
        return False

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true")
    g.add_argument("--once", action="store_true")
    g.add_argument("--brief")
    ap.add_argument("--dry-run", action="store_true", help="show the next (or --brief) item and command; combinable with --brief")
    ap.add_argument("--force", action="store_true", help="rerun a completed brief (with --brief)")
    ap.add_argument("--model", default=os.environ.get("CLAUDE_ARCHITECT_MODEL") or None,
                    help="override the brief/kind model routing (e.g. fable, opus, claude-sonnet-5-6)")
    ap.add_argument("--effort", default=os.environ.get("CLAUDE_ARCHITECT_EFFORT") or None,
                    choices=["low", "medium", "high", "xhigh", "max", ""],
                    help="override the brief/kind effort routing")
    ap.add_argument("--timeout", type=int, default=int(os.environ.get("CLAUDE_ARCHITECT_TIMEOUT", "2700")))
    ap.add_argument("--cooldown-min", type=float, default=float(os.environ.get("CLAUDE_ARCHITECT_COOLDOWN_MIN", "20")))
    ap.add_argument("--max-runs-5h", type=int, default=int(os.environ.get("CLAUDE_ARCHITECT_MAX_RUNS_5H", "6")))
    ap.add_argument("--ignore-pacing", action="store_true")
    a = ap.parse_args()

    os.makedirs(REPORTS, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)

    if a.status:
        return show_status()
    if not (a.dry_run or a.once or a.brief):
        ap.error("choose one of --status, --dry-run, --once, --brief")

    q = load_queue()
    brief = a.brief
    item, why = pick(q, brief, a.force)
    state = load_json(STATE, {})
    runs = read_runs()

    if a.dry_run:
        if not item:
            print("dry-run:", why)
            return 0
        hold = pacing_hold(state, runs, a.cooldown_min, a.max_runs_5h, a.ignore_pacing)
        model, effort, fallback = resolve_route(item, a.model, a.effort)
        cmd = build_cmd(item, model, effort, fallback)
        shown = cmd[:-1] + ["<prompt %d chars>" % len(cmd[-1])]
        print("dry-run: would run %s (%s) -> %s" % (item["id"], item.get("kind"), item["report"]))
        print("route: model=%s effort=%s fallback=%s" % (model, effort, fallback or "none"))
        print("pacing:", hold or "clear")
        print("command:", " ".join(shlex.quote(c) for c in shown))
        print("timeout_s:", a.timeout)
        return 0

    if not item:
        print(why)
        return 0 if not brief or "completed" in (why or "") else 2

    lock_fd = os.open(LOCK, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another claude_architect run holds", LOCK)
        return 3

    if cb6_cli_paused():
        print("pacing hold: CB-6 pause active (CLAUDE_CLI_PAUSE.json); plan-billed Claude CLI paused")
        return 0
    hold = pacing_hold(state, runs, a.cooldown_min, a.max_runs_5h, a.ignore_pacing)
    if hold:
        print("pacing hold:", hold)
        append_run({"event": "hold", "id": item["id"], "reason": hold, "epoch": time.time()})
        return 0

    # Re-pick and claim under the shared claim lock so a parallel worker cannot grab the same brief
    # between our unlocked pick above and the status write (and so we never clobber its update).
    with queue_lock():
        q = load_queue()
        item, why = pick(q, brief, a.force)
        if item and not brief and item.get("status") in ("in_progress", "running"):
            item = None
        if not item:
            print(why or "no queued briefs")
            return 0
        bid = item["id"]
        _set_status_locked(bid, "running", started_pt=ts())
    report = os.path.join(REPO, item["report"])
    prev_mtime = os.path.getmtime(report) if os.path.exists(report) else None
    stamp = now_pt().strftime("%Y%m%dT%H%M%S")
    log_path = os.path.join(LOGS, "%s_%s.json" % (bid, stamp))
    model, effort, fallback = resolve_route(item, a.model, a.effort)
    cmd = build_cmd(item, model, effort, fallback)

    append_run({"event": "start", "id": bid, "model": model, "effort": effort, "fallback_model": fallback,
                "epoch": time.time(),
                "log": os.path.relpath(log_path, REPO)})
    t0 = time.time()
    rc, timed_out = run_claude(cmd, log_path, a.timeout)
    dur = int(time.time() - t0)
    res, raw = parse_result(log_path)
    err_txt = ""
    try:
        err_txt = open(log_path + ".err").read()
    except FileNotFoundError:
        pass
    blob = (raw or "") + "\n" + err_txt + "\n" + (json.dumps(res) if res else "")
    salvaged = False
    if not (os.path.exists(report) and os.path.getsize(report) > 500):
        salvaged = salvage_report(res, report)
    report_ok = os.path.exists(report) and os.path.getsize(report) > 500 and (
        prev_mtime is None or os.path.getmtime(report) != prev_mtime or not a.force)
    is_err = bool(res.get("is_error")) if res else (rc != 0)
    rate = (not report_ok) and bool(RATE_RE.search(blob)) and (is_err or rc not in (0,))
    if not rate and not report_ok and res and RATE_RE.search(str(res.get("result", ""))) and is_err:
        rate = True
    auth = (not report_ok) and bool(AUTH_RE.search(blob))

    state = load_json(STATE, {})
    state["last_run_end_epoch"] = time.time()
    state["last_run_end_pt"] = ts()
    attempts = int(item.get("attempts", 0))

    if timed_out:
        outcome, status, code = "timeout", ("completed" if report_ok else "failed"), 5
        attempts += 1
    elif report_ok and not is_err:
        outcome, status, code = "completed", "completed", 0
        attempts += 1
        state["consecutive_rate_limits"] = 0
    elif rate:
        n = int(state.get("consecutive_rate_limits", 0)) + 1
        back = min(300, 30 * (2 ** (n - 1)))
        state["consecutive_rate_limits"] = n
        state["backoff_until_epoch"] = time.time() + back * 60
        state["backoff_until_pt"] = (now_pt() + dt.timedelta(minutes=back)).isoformat(timespec="seconds")
        outcome, status, code = "rate_limited", "rate_limited", 4
    elif auth:
        outcome, status, code = "auth_error", "queued", 1
    else:
        outcome, status, code = ("failed_no_report" if not report_ok else "error_with_report"), "failed", 1
        attempts += 1

    extra = {"attempts": attempts, "last_outcome": outcome, "last_duration_s": dur}
    if status == "completed":
        extra["completed_pt"] = ts()
    set_status(bid, status, **extra)
    rec = {"event": "end", "id": bid, "model": model, "effort": effort, "rc": rc, "timed_out": timed_out, "duration_s": dur,
           "outcome": outcome, "report_written": report_ok, "salvaged_from_final_text": salvaged, "epoch": time.time(),
           "log": os.path.relpath(log_path, REPO)}
    if res:
        for k in ("subtype", "num_turns", "total_cost_usd", "stop_reason", "session_id", "api_error_status"):
            if k in res:
                rec[k] = res[k]
        mu = res.get("modelUsage")
        if isinstance(mu, dict):
            rec["models_used"] = sorted(mu.keys())
        den = res.get("permission_denials")
        if isinstance(den, list):
            rec["permission_denials"] = len(den)
    if code == 4:
        rec["backoff_until_pt"] = state.get("backoff_until_pt")
    append_run(rec)
    save_json(STATE, state)
    print(outcome, bid, "rc=%s" % rc, "dur=%ss" % dur, "report=%s" % ("yes" if report_ok else "no"))
    return code


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Run ONE claimed FBQ-* research prompt headlessly with OpenCode, with 3-tier model routing.

Usage: run_opencode.py --id FBQ-001 --prompt-file queue/launched/FBQ-001_x.txt --report <path>
                       [--model M] [--tier auto|go_plus|free_overflow|deepseek_fallback] [--timeout 7200]

- Auth: OPENCODE_API_KEY / DEEPSEEK_API_KEY from the process environment only (never written to disk / logs).
- Tier 1 go_plus: verified US/EU-hosted lightweight opencode-go/* models, only while the Go Plus pacing gate allows.
- Tier 2 free_overflow: OpenCode $0 free models (opencode_tiers.FREE_MODELS). Used when the daemon asks for it
  (Go Plus pacing_hold / dedicated free worker), or when a Go Plus run hits a quota/429 limit or the gate closes.
- Tier 3 deepseek_fallback: deepseek/* only if Tier 1 is held AND Tier 2 is exhausted, DeepSeek balance > 0 and
  today's DeepSeek spend < $2.00 (opencode_tiers.deepseek_allowed, checked before every DeepSeek attempt).
- If no tier can run, exits 6 (budget hold) so the daemon requeues the item without counting an attempt.
- Writes logs/opencode_<id>.log (JSON event stream), logs/opencode_<id>.status.json.
- Never touches fb_* Freebuff tmux sessions.
"""
import argparse, json, os, re, signal, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import opencode_usage
import opencode_tiers as tiers

BASE = "/workspace/master-betting/research/freebuff_runs"
REPO = "/workspace/master-betting"
LOGS = os.path.join(BASE, "logs")
OPENCODE = os.path.expanduser("~/.opencode/bin/opencode")

MODELS = list(tiers.GO_MODELS)
if os.environ.get("OPENCODE_ALLOW_HEAVY") == "1":
    MODELS = MODELS + tiers.HEAVY_MODELS

SAFETY = (
    "HARD RULES: Research only. Treat every database (*.db, *.db-wal, *.db-shm, e.g. master.db, "
    "odds_hist.db, pm.db, snapshots.db) as STRICTLY READ-ONLY: open SQLite only with URI "
    "'file:<path>?mode=ro' if you must, never write/INSERT/UPDATE/VACUUM/checkpoint them. Prefer "
    "existing derived files (parquet/pkl/csv/json/md). Never run recursive grep over data/ or on *.db. "
    "Do not touch recorders, scripts/kalshi_refresh_loop.sh, stall_watchdog, port 8787, forever2.sh, "
    "live models, other agents' processes, or any Freebuff (fb_*) tmux session. Do not place bets or call "
    "trading APIs. Do not git commit or push. Write all new files (scripts, outputs, report) only inside "
    "/workspace/master-betting/research/freebuff_runs/. Never read, print, echo, or write secrets or "
    "environment variables. Disk is tight: keep intermediate files small (<200 MB total). "
    "Work autonomously to completion; do not ask questions. "
    "NO-OVERWRITE GUARD: NEVER overwrite, truncate, or modify any existing study report (*.md, *.json) that is already committed in git (check git ls-files --error-unmatch <path> first); if a target report is already git-tracked, do not overwrite it (write a new versioned filename or stop cleanly). VALIDATION GUARDRAILS (CoS-064, MANDATORY): (1) BAN SYNTHETIC-ASK ROI CLAIMS: never claim taker/maker ROI or EDGE=True from fs_parlay_legs.parquet translated_main_fair (fair == ask, zero-vig) rows; always gate and report real-vig consensus_main or real Kalshi asks separately. (2) ET SLATE-DATE JOINS & FULL F3 COVERAGE: never slice raw UTC timestamps ([:10]) on nba_box/*.json or box-score JSONs -- convert UTC timestamps to America/New_York ET game dates (slate_date) before joining, and require full multi-date quote_time_log + results.jsonl Dec-2026 F3 coverage (15+ dates, 23k+ legs; never single-date real_kalshi_combos.jsonl alone). (3) EMPIRICAL MAKER ADVERSE-SELECTION SIM: any maker-priced ROI/EDGE claim must run FBQ-400's reusable research/freebuff_runs/maker_fill_simulator.py against research/freebuff_runs/fbq404_work/shadow_sim.parquet (raw shadow_quotes.db was offloaded by Backup Bot -- do not bail looking for shadow_quotes.db) for fill-conditional adverse-selection simulation (E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in. "
    "COMPUTE-PLANE OFFLOAD (CoS-108, MANDATORY — Dec 26 2026): The 15 GiB shared box is strictly the control plane (keep MemAvailable >= 3 GiB at all times). Offload ALL heavy Python compute (large joins, walk-forward sweeps, Monte Carlo/bootstrap loops, GBDT/MLP training, feature rebuilds) to Runpod first until its usage/credit is exhausted, then Agent37 only (Dec 29 2026, 11:23 PM PT), via the automatic router `python3 /workspace/master-betting/research/agent37_fleet/agent37_runner.py run-batch --script <script.py> --input <file_or_dir> --pip <pkg> --memory 8 --output-dir <out_dir>` (or `--manifest <jobs.json> --parallel N` for parallel sweeps; script reads `AGENT37_INPUT_DIR` and writes to `AGENT37_OUTPUT_DIR`, with `AGENT37_SHARD_INDEX`/`AGENT37_SHARD_COUNT`, <=100 MB upload cap, exported research files only — see `research/agent37_fleet/README.md`; `research/runpod_gpu/` for GPU training). Keep any local Python strictly lightweight (<512 MB RAM, small summaries/formatting only) and read concise printed/JSON result summaries (never dump huge tables to stdout).\n\n"
)

REGION_RE = re.compile(r"hosted outside Europe and the United States|Allow models hosted in China", re.I)
LIMIT_RE = re.compile(r"rate.?limit|quota|usage limit|429|too many requests|limit exceeded|insufficient", re.I)
AUTH_RE = re.compile(r"401|403|unauthorized|invalid api key|authentication", re.I)
FREE_UNAVAIL_RE = re.compile(r"unavailable|not found|no endpoints|trains on request data|overloaded|capacity", re.I)


PERSONALITY = (
    "PERSONALITY: The Workforce/Scientist — tireless, rigorous, ships tested edges.\n"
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

def now():
    return time.strftime("%Y-%m-%d %H:%M:%S %Z")


def scan(log_path, offset=0):
    """Scan only the part of the log written by the latest attempt (from byte offset)."""
    try:
        with open(log_path, "rb") as f:
            f.seek(offset)
            txt = f.read().decode(errors="replace")
    except Exception:
        return {}
    errs = re.findall(r'"type":"error".*', txt) + re.findall(r'error\.error=.*', txt)
    e = "\n".join(errs)
    tools = len(re.findall(r'"type":"tool_use"', txt))
    steps = len(re.findall(r'"type":"step_finish"', txt))
    return {"region": bool(REGION_RE.search(e)), "limit": bool(LIMIT_RE.search(e)),
            "auth": bool(AUTH_RE.search(e)), "unavailable": bool(FREE_UNAVAIL_RE.search(e)),
            "errors": len(errs), "tool_events": tools, "steps": steps,
            "last_error": (errs[-1][:300] if errs else None)}


def log_size(p):
    try:
        return os.path.getsize(p)
    except Exception:
        return 0


def run_once(model, prompt, log_path, timeout, tier):
    cmd = [OPENCODE, "run", "--auto", "--format", "json", "-m", model,
           "--title", "oc-research", "--dir", REPO, prompt]
    env = dict(os.environ)
    env["PATH"] = os.path.expanduser("~/.opencode/bin") + ":" + env.get("PATH", "")
    with open(log_path, "a") as lf:
        lf.write("\n===== %s start model=%s tier=%s\n" % (now(), model, tier)); lf.flush()
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             cwd=REPO, env=env, start_new_session=True)
        capped = {"hit": False}
        stop_watch = threading.Event()
        if tier == "deepseek_fallback":
            def watch():
                while not stop_watch.wait(60):
                    sp = tiers.deepseek_spend_today().get("spend_usd")
                    if sp is None or sp >= tiers.DS_DAILY_CAP_USD:
                        capped["hit"] = True
                        try:
                            os.killpg(p.pid, signal.SIGTERM)
                        except Exception:
                            pass
                        return
            threading.Thread(target=watch, daemon=True).start()
        try:
            rc = p.wait(timeout=timeout)
            return rc, False, capped["hit"]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
            return None, True, capped["hit"]
        finally:
            stop_watch.set()


def rotate(lst, first):
    if first and first in lst:
        i = lst.index(first)
        return lst[i:] + lst[:i]
    return list(lst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--tier", default="auto", choices=["auto", "go_plus", "free_overflow", "deepseek_fallback"])
    ap.add_argument("--timeout", type=int, default=7200)
    a = ap.parse_args()
    os.makedirs(LOGS, exist_ok=True)
    tag = a.id.lower().replace("-", "")
    log_path = os.path.join(LOGS, "opencode_%s.log" % tag)
    status_path = os.path.join(LOGS, "opencode_%s.status.json" % tag)
    report = a.report if os.path.isabs(a.report) else os.path.join(REPO, a.report)

    def status(**kw):
        kw.update(id=a.id, pid=os.getpid(), updated=now())
        tmp = status_path + ".tmp"
        json.dump(kw, open(tmp, "w"), indent=1)
        os.replace(tmp, status_path)

    if not os.environ.get("OPENCODE_API_KEY"):
        status(state="no_api_key_in_env")
        return 4
    prompt = SAFETY + "You are the OpenCode research worker for %s.\n\n" % a.id + open(a.prompt_file).read().strip()
    prompt = _with_personality(prompt, a.id + "/" + str(a.prompt_file))

    forced_tier = tiers.tier_of(a.model) if a.model else (None if a.tier == "auto" else a.tier)
    attempts = []
    t0 = time.time()
    go_limit_hit = False

    def elapsed():
        return int(time.time() - t0)

    def attempt(model, tier):
        """Run one model. Returns 'done' | 'timeout' | 'next'."""
        off = log_size(log_path)
        status(state="running", tier=tier, model=model, attempts=attempts, elapsed_s=elapsed())
        rc, timed_out, capped = run_once(model, prompt, log_path, max(60, a.timeout - elapsed()), tier)
        info = scan(log_path, off)
        attempts.append(dict(model=model, tier=tier, rc=rc, timed_out=timed_out, deepseek_cap_hit=capped, **info))
        if os.path.exists(report):
            if tier == "free_overflow":
                tiers.mark_free_result(model, True)
            status(state="done", tier=tier, model=model, attempts=attempts, report=report, elapsed_s=elapsed())
            print("done", a.id, tier, model)
            return "done"
        if timed_out:
            status(state="timeout", tier=tier, model=model, attempts=attempts, elapsed_s=elapsed())
            print("timeout", a.id)
            return "timeout"
        if tier == "free_overflow" and (info.get("limit") or info.get("unavailable") or info.get("errors") or not info.get("steps")):
            tiers.mark_free_result(model, False, info.get("last_error") or "no steps rc=%s" % rc)
        return "next"

    # ---- decide starting tier
    tier = forced_tier
    if tier in (None, "go_plus"):
        stop_now, u = opencode_usage.hard_stop()
        ok = (not stop_now) and opencode_usage.gate(kind="runner_rotate")[0]
        if ok and tier is None or (ok and tier == "go_plus"):
            tier = "go_plus"
        elif forced_tier == "go_plus" and a.model and not ok:
            tier = "free_overflow"  # explicit Go model requested but Go Plus is held -> overflow
        else:
            tier = "overflow"
    if tier in ("overflow",):
        tier = tiers.choose_overflow_tier() or "none"

    # ---- Tier 1
    if tier == "go_plus":
        order = rotate(MODELS, a.model if a.model in MODELS else None)
        if a.model and a.model not in MODELS and tiers.tier_of(a.model) == "go_plus":
            order = [a.model] + order
        for i, model in enumerate(order):
            stop_now, u = opencode_usage.hard_stop()
            if stop_now or (i and not opencode_usage.gate(kind="runner_rotate")[0]):
                go_limit_hit = bool(u.get("limit_seen_30m"))
                break  # fall through to overflow tiers
            res = attempt(model, "go_plus")
            if res == "done":
                return 0
            if res == "timeout":
                return 5
            if attempts[-1].get("limit"):
                opencode_usage.mark_limit("run_opencode:%s:%s" % (a.id, model))
                go_limit_hit = True
                break  # never rotate into another Go Plus model on a quota/429 error; overflow instead
        tier = tiers.choose_overflow_tier() or "none"

    # ---- Tier 2
    if tier == "free_overflow":
        free = tiers.free_available()
        order = rotate(free, a.model if a.model in free else None)
        for model in order:
            res = attempt(model, "free_overflow")
            if res == "done":
                return 0
            if res == "timeout":
                return 5
        # Tier 3 only if Go Plus is (still) held and Tier 2 is exhausted
        held = not opencode_usage.gate(kind="runner_rotate")[0]
        if held and tiers.free_tier_exhausted() and tiers.deepseek_allowed()[0]:
            tier = "deepseek_fallback"
        else:
            tier = "none"

    # ---- Tier 3
    if tier == "deepseek_fallback":
        held = not opencode_usage.gate(kind="runner_rotate")[0]
        for model in (tiers.DEEPSEEK_MODELS if held else []):
            allowed, ds = tiers.deepseek_allowed()
            if not allowed:
                break
            res = attempt(model, "deepseek_fallback")
            tiers.deepseek_allowed()
            if res == "done":
                return 0
            if res == "timeout":
                return 5
            if attempts[-1].get("deepseek_cap_hit"):
                break

    overflow_only_infra = attempts and all(x.get("tier") != "go_plus" and (x.get("limit") or x.get("unavailable") or x.get("errors")) for x in attempts)
    if any(x.get("limit") for x in attempts if x.get("tier") == "go_plus") or go_limit_hit or not attempts or overflow_only_infra:
        status(state="budget_hold", attempts=attempts, elapsed_s=elapsed(),
               note="Go Plus held/limited and overflow tiers unavailable or exhausted")
        print("budget_hold", a.id)
        return 6
    status(state="failed_no_report", attempts=attempts, elapsed_s=elapsed())
    print("failed_no_report", a.id)
    return 1


if __name__ == "__main__":
    sys.exit(main())

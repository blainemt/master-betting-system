#!/usr/bin/env python3
"""OpenCode Go Plus research daemon: runs FBQ-* queue items in parallel with Freebuff.

- Single instance: fcntl.flock on logs/opencode_daemon.lock; PID in logs/opencode_daemon.pid.
- Concurrency: OPENCODE_WORKERS (default 1) concurrent run_opencode.py workers, OPENCODE_COOLDOWN (default 120s)
  between a worker finishing and the next claim.
- Usage gate (opencode_usage.py): before every claim, reads the OpenCode Go usage endpoint (fallback: read-only
  ~/.local/share/opencode/opencode.db spend vs calibrated caps in opencode_budget.json). Holds claiming
  ("pacing_hold") when rolling 5h >= 75% until it drops below 65%, weekly >= 80% or ahead of pace, monthly >= 85%,
  or any 429/quota error in the last 30 min. At rolling >= 95% running workers are stopped and requeued.
  Live numbers: logs/opencode_usage.json.
- Adopts run_opencode.py workers left running by a previous daemon instance (counted toward the worker cap).
- Atomic claiming shared with Freebuff's nonstop_daemon.py: Freebuff claims a queue/*.txt by
  os.rename/shutil.move into queue/launched/. We do the same rename under queue/.claim.lock.
  rename() of a given source succeeds for exactly one process, so an item can never be claimed
  twice. Items whose queue.json status is not "queued" are skipped. After claiming we set
  status="running_opencode", claimed_by="opencode", and write queue/launched/<file>.claim.json.
- Never touches fb_* tmux sessions or Freebuff processes.
- On failure (no report) the prompt is returned to queue/ (max 2 attempts), else marked failed.
- If OPENCODE_API_KEY is absent from the environment, no items are claimed.
- 3-tier routing (Dec 16 2026, opencode_tiers.py): Tier 1 go_plus lightweight models while the pacing gate allows.
  When Go Plus is in pacing_hold (or a recent 429), the main worker slot keeps claiming but launches the runner
  with --tier free_overflow (Tier 2, OpenCode $0 free models), or --tier deepseek_fallback (Tier 3) only if every
  free model is cooling down AND DeepSeek has a positive balance AND today's DeepSeek spend < $2.00.
  Optional dedicated free worker(s): OPENCODE_FREE_WORKERS (default: 1 only if MemAvailable > 2.5 GiB and
  1-min load < 20, else 0); they always run Tier 2. Go Plus hard stops only stop Tier 1 workers.
- Log: logs/opencode_daemon.log
"""
import re
import fcntl, glob, json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import opencode_usage
import opencode_tiers as tiers
import queue_lock  # atomic locked queue.json access (see HARNESS_CONTRACT.md)

BASE = "/workspace/master-betting/research/freebuff_runs"
REPO = "/workspace/master-betting"
LOGS = os.path.join(BASE, "logs")
QUEUE = os.path.join(BASE, "queue")
LAUNCHED = os.path.join(QUEUE, "launched")
QJSON = os.path.join(QUEUE, "queue.json")
CLAIM_LOCK = os.path.join(QUEUE, ".claim.lock")
LOG_PATH = os.path.join(LOGS, "opencode_daemon.log")
WORKERS = int(os.environ.get("OPENCODE_WORKERS", "1"))
COOLDOWN = int(os.environ.get("OPENCODE_COOLDOWN", "120"))
POLL = 20
TIMEOUT = 7200
FREE_SLOT_BASE = 100


def mem_available_gib():
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1048576.0
    except Exception:
        pass
    return 0.0


def free_workers_target():
    env = os.environ.get("OPENCODE_FREE_WORKERS")
    if env is not None and env.strip() != "":
        return max(0, int(env))
    try:
        load1 = os.getloadavg()[0]
    except Exception:
        load1 = 99
    return 1 if (mem_available_gib() > 2.5 and load1 < 20) else 0
MAX_ATTEMPTS = 2
# Cheapest strong models first (measured $/step in opencode.db Dec 16 2026); heavy grok-4.7 / gemini-4-argon
# reserved (OPENCODE_ALLOW_HEAVY=1). gemini-4-argon cost ~$0.12/step vs ~$0.002 for gpt-6-luna.
MODEL_ROTATION = ["opencode-go/gpt-6-luna", "opencode-go/claude-haiku-5-5", "opencode-go/gpt-5.6-luna"]
if os.environ.get("OPENCODE_ALLOW_HEAVY") == "1":
    MODEL_ROTATION += ["opencode-go/grok-4.7", "opencode-go/gemini-4-argon"]
for d in (LOGS, QUEUE, LAUNCHED):
    os.makedirs(d, exist_ok=True)


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S %Z")


def log(*a):
    with open(LOG_PATH, "a") as f:
        print(now(), *a, file=f, flush=True)


class ClaimLock:
    def __enter__(self):
        self.f = open(CLAIM_LOCK, "a+")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self
    def __exit__(self, *e):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def load_q():
    try:
        return queue_lock.read()  # consistent snapshot under the shared queue locks
    except Exception:
        return None


def save_q(q):
    # Locked + atomic (tmp + fsync + os.replace) + canonical indent=2 via queue_lock.
    with queue_lock.locked():
        queue_lock.save(q)


def update_item(item_id, **fields):
    # Whole read-modify-write happens under queue/.queue.lock + legacy queue/.claim.lock.
    with queue_lock.locked():
        q = load_q()
        if not q:
            return
        for it in q.get("items", []):
            if it.get("id") == item_id:
                it.update(fields)
        save_q(q)


def report_path(item, prompt_name):
    rp = item.get("output_report") if item else None
    if not rp:
        rp = "research/freebuff_runs/" + os.path.splitext(prompt_name)[0].lower().replace("-", "") + "_report.md"
    return rp if os.path.isabs(rp) else os.path.join(REPO, rp)


def attempts_of(fn):
    p = os.path.join(LAUNCHED, fn + ".claim.json")
    try:
        return json.load(open(p)).get("attempts", 0)
    except Exception:
        return 0


def claim_next(worker_slot):
    """Atomically claim the highest-priority queued FBQ prompt. Returns dict or None."""
    with ClaimLock():
        q = load_q()
        items = {os.path.basename(i.get("prompt_file", "")): i for i in (q or {}).get("items", [])}
        cands = []
        for fn in os.listdir(QUEUE):
            p = os.path.join(QUEUE, fn)
            if not os.path.isfile(p) or not re.sub(r"^\d+_", "", fn).upper().startswith(("FBQ-", "SLQ-", "DISC-", "GH-", "XRES-", "EXT-", "NFL-")) or not fn.endswith(".txt"):
                continue
            if time.time() - os.path.getmtime(p) < 10:
                continue
            it = items.get(fn)
            if it is not None and it.get("status", "queued") != "queued":
                continue
            # Allow re-queued prompts (only skip if queue.json explicitly says not queued)
            prio = it.get("priority", 999) if it else 999
            blob = fn
            try:
                with open(p, "r", errors="ignore") as f:
                    blob += "\n" + f.read(2500)
            except Exception:
                pass
            cos_tier = 0 if re.search(r"cos[-_ ]?065\b", blob, re.I) else (1 if re.search(r"cos[-_ ]?061\b", blob, re.I) else 2)
            cands.append((cos_tier, prio, fn, it))
        cands.sort(key=lambda x: (x[0], x[1], x[2]))
        for _cos_tier, prio, fn, it in cands:
            dst_fn = f"{int(time.time())}_{fn}" if os.path.exists(os.path.join(LAUNCHED, fn)) else fn
            src, dst = os.path.join(QUEUE, fn), os.path.join(LAUNCHED, dst_fn)
            try:
                os.rename(src, dst)  # atomic: fails if Freebuff already moved it
            except FileNotFoundError:
                continue
            item_id = it["id"] if it else fn.split("_")[0].upper()
            att = attempts_of(fn) + 1
            rp = report_path(it, fn)
            json.dump({"id": item_id, "claimed_by": "opencode", "claimed_pt": now(), "attempts": att,
                       "prompt": os.path.relpath(dst, BASE), "report": rp, "slot": worker_slot},
                      open(dst + ".claim.json", "w"), indent=1)
            update_item(item_id, status="running_opencode", claimed_by="opencode", claimed_pt=now(),
                        opencode_attempts=att)
            log("claimed", item_id, fn, "->", os.path.relpath(dst, BASE), "attempt", att, "slot", worker_slot)
            return {"id": item_id, "fn": fn, "prompt": dst, "report": rp, "attempts": att}
    return None


def finish(job, rc):
    fn, item_id = job["fn"], job["id"]
    dst = os.path.join(LAUNCHED, fn)
    done = os.path.exists(job["report"])
    with ClaimLock():
        if not done and rc in (6, -9, -15) and os.path.exists(dst):
            os.rename(dst, os.path.join(QUEUE, fn))
            cj = dst + ".claim.json"
            if os.path.exists(cj):
                os.rename(cj, cj + ".budget_hold")
            update_item(item_id, status="queued", claimed_by=None, opencode_last_rc=rc, note_throttle="budget hold " + now())
            log("requeued (budget hold, attempt not counted)", item_id, "rc=", rc)
            return
        if done:
            update_item(item_id, status="done_opencode", finished_pt=now())
            log("finished", item_id, "report exists:", os.path.relpath(job["report"], REPO))
        elif job["attempts"] < MAX_ATTEMPTS and os.path.exists(dst):
            os.rename(dst, os.path.join(QUEUE, fn))
            update_item(item_id, status="queued", claimed_by=None, opencode_last_rc=rc)
            log("requeued", item_id, "rc=", rc, "attempt", job["attempts"])
        else:
            update_item(item_id, status="failed_opencode", opencode_last_rc=rc, finished_pt=now())
            log("FAILED", item_id, "rc=", rc, "after", job["attempts"], "attempts")


class Adopted:
    """A run_opencode.py worker started by a previous daemon instance."""
    def __init__(self, pid):
        self.pid = pid
    def poll(self):
        try:
            st = open("/proc/%d/stat" % self.pid).read().split(")")[-1].split()[0]
            return 0 if st == "Z" else None
        except Exception:
            return 0  # gone; finish() decides by report existence


def adopt_orphans():
    jobs = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            argv = open("/proc/%s/cmdline" % d, "rb").read().decode(errors="replace").split("\0")
        except Exception:
            continue
        if not any(x.endswith("run_opencode.py") for x in argv) or "--id" not in argv:
            continue
        g = lambda k: argv[argv.index(k) + 1] if k in argv else None
        prompt, rep = g("--prompt-file"), g("--report")
        fn = os.path.basename(prompt or "")
        tier = g("--tier") or tiers.tier_of(g("--model")) or "go_plus"
        jobs.append((Adopted(int(d)), {"id": g("--id"), "fn": fn, "prompt": prompt, "report": rep,
                                       "attempts": attempts_of(fn) or 1, "tier": tier}))
    return jobs


def stop_worker(p, job):
    """Hard budget stop: kill runner (so it cannot rotate models) then its opencode child session."""
    kids = []
    try:
        kids = [int(x) for x in subprocess.run(["pgrep", "-P", str(p.pid)], capture_output=True, text=True).stdout.split()]
    except Exception:
        pass
    for pid in [p.pid] + kids:
        try:
            os.kill(pid, signal.SIGKILL if pid == p.pid else signal.SIGTERM)
        except Exception:
            pass
    for k in kids:
        try:
            os.killpg(k, signal.SIGTERM)
        except Exception:
            pass


def main():
    lockf = open(os.path.join(LOGS, "opencode_daemon.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another opencode_daemon.py holds the lock; exiting", file=sys.stderr)
        return 1
    open(os.path.join(LOGS, "opencode_daemon.pid"), "w").write(str(os.getpid()) + "\n")
    log("opencode daemon start pid=%d workers=%d key_in_env=%s" % (os.getpid(), WORKERS, bool(os.environ.get("OPENCODE_API_KEY"))))
    running = {}  # slot -> (Popen, job)
    for i, (p, job) in enumerate(adopt_orphans()):
        running[i] = (p, job)
        log("adopted running worker", job["id"], "pid", p.pid)
    launches = 0
    free_launches = [0]
    last_pub = [0]
    last_finish = time.time() if running else 0
    last_usage = 0
    hold_logged = 0
    last_hb = 0
    stop = {"flag": False}
    signal.signal(signal.SIGTERM, lambda *a: stop.update(flag=True))
    while not stop["flag"]:
        try:
            for slot, (p, job) in list(running.items()):
                rc = p.poll()
                if rc is not None:
                    finish(job, rc)
                    del running[slot]
                    last_finish = time.time()
            if time.time() - last_usage >= 60:
                last_usage = time.time()
                if os.environ.get("OPENCODE_ALLOW_HEAVY") != "1":
                    for slot, (p, job) in list(running.items()):
                        if job.get("tier", "go_plus") != "go_plus":
                            continue
                        try:
                            kids = subprocess.run(["pgrep", "-P", str(p.pid)], capture_output=True, text=True).stdout.split()
                            cmd = " ".join(open("/proc/%s/cmdline" % k, "rb").read().decode(errors="replace").replace("\0", " ")[:400] for k in kids)
                        except Exception:
                            cmd = ""
                        if "opencode-go/grok-4.7" in cmd or "opencode-go/gemini-4-argon" in cmd:
                            log("heavy model rotation blocked: stopping", job["id"], "and requeueing")
                            stop_worker(p, job)
                            time.sleep(2)
                            finish(job, -9)
                            del running[slot]
                stop_now, u = opencode_usage.hard_stop()
                go_running = [s for s, (p, j) in running.items() if j.get("tier", "go_plus") == "go_plus"]
                if stop_now and go_running:
                    log("HARD_STOP rolling=%s%% limit=%s: stopping %d worker(s) and requeueing" % (
                        u.get("rolling_pct"), u.get("limit_seen_30m"), len(running)))
                    for slot in go_running:
                        p, job = running[slot]
                        stop_worker(p, job)
                        time.sleep(2)
                        finish(job, -9)
                        del running[slot]
                    last_finish = time.time()
            if time.time() - last_hb >= 300 or last_hb == 0:
                uu = opencode_usage.load_json(opencode_usage.USAGE_JSON, {}) or {}
                log("heartbeat: running=%d/%d rolling=%s%% weekly=%s%% monthly=%s%%" % (len(running), WORKERS,
                    uu.get("rolling_pct"), uu.get("weekly_pct"), uu.get("monthly_pct")),
                    [(s, j["id"], p.pid) for s, (p, j) in sorted(running.items())])
                last_hb = time.time()
            if not os.environ.get("OPENCODE_API_KEY"):
                if time.time() - last_hb < 1:
                    log("OPENCODE_API_KEY not in environment; not claiming")
                time.sleep(POLL)
                continue
            n_main = sum(1 for sl in running if sl < FREE_SLOT_BASE)
            n_free = sum(1 for sl in running if sl >= FREE_SLOT_BASE)
            main_tier = None
            if n_main < WORKERS and time.time() - last_finish >= COOLDOWN:
                ok, why, u = opencode_usage.gate(kind="claim")
                if ok:
                    main_tier = "go_plus"
                    if hold_logged:
                        log("pacing_resume: rolling=%s%% weekly=%s%%" % (u.get("rolling_pct"), u.get("weekly_pct")))
                        hold_logged = 0
                else:
                    main_tier = tiers.choose_overflow_tier()
                    if time.time() - hold_logged >= 600:
                        log("pacing_hold:", why, "| rolling=%s%% weekly=%s%% monthly=%s%% resets=%s | overflow_tier=%s" % (
                            u.get("rolling_pct"), u.get("weekly_pct"), u.get("monthly_pct"), u.get("rolling_resets"), main_tier))
                        hold_logged = time.time()
            launches_now = []
            if main_tier:
                slot = next(sl for sl in range(WORKERS) if sl not in running)
                launches_now.append((slot, main_tier))
            fw = free_workers_target()
            if n_free < fw and tiers.free_available():
                slot = next(sl for sl in range(FREE_SLOT_BASE, FREE_SLOT_BASE + fw) if sl not in running)
                launches_now.append((slot, "free_overflow"))
            launched_main = False
            for slot, tier in launches_now:
                job = claim_next(slot)
                if not job:
                    break
                job["tier"] = tier
                if tier == "go_plus":
                    model = MODEL_ROTATION[launches % len(MODEL_ROTATION)]
                    launches += 1
                elif tier == "free_overflow":
                    fa = tiers.free_available()
                    model = fa[free_launches[0] % len(fa)]
                    free_launches[0] += 1
                else:
                    model = tiers.DEEPSEEK_MODELS[0]
                tag = job["id"].lower().replace("-", "")
                out = open(os.path.join(LOGS, "opencode_%s.runner.out" % tag), "a")
                p = subprocess.Popen([sys.executable, os.path.join(BASE, "run_opencode.py"), "--id", job["id"],
                                      "--prompt-file", job["prompt"], "--report", job["report"],
                                      "--model", model, "--tier", tier, "--timeout", str(TIMEOUT)],
                                     stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     cwd=BASE, env=dict(os.environ), start_new_session=True)
                running[slot] = (p, job)
                log("launched", job["id"], "slot", slot, "runner_pid", p.pid, "model", model, "tier", tier)
                launched_main = True
            if launched_main:
                last_finish = time.time()  # cooldown also spaces consecutive launches
            if time.time() - last_pub[0] >= 60:
                last_pub[0] = time.time()
                try:
                    tiers.deepseek_allowed()
                    act = sorted({j.get("tier", "go_plus") for _, (p, j) in running.items()})
                    tiers.publish_status("+".join(act) if act else "idle",
                                         {"free_workers_target": fw, "main_workers": WORKERS,
                                          "go_plus_gate_holding": bool((opencode_usage.load_json(opencode_usage.USAGE_JSON, {}) or {}).get("holding_claim"))})
                except Exception as e:
                    log("routing status error:", repr(e))
            time.sleep(POLL)
        except Exception as e:
            log("ERROR in loop:", repr(e))
            time.sleep(POLL)
    log("daemon stopping; leaving", len(running), "workers running")
    return 0


if __name__ == "__main__":
    sys.exit(main())

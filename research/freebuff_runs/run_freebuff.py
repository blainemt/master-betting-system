#!/usr/bin/env python3
"""Headless Freebuff runner (tmux-backed TUI automation).

Usage:
  python3 run_freebuff.py --name run1 --prompt-file run1_prompt.txt [--timeout 1800]
         [--done-file rfq_execution_study.md] [--cwd DIR] [--keep] [--session-name NAME]

Starts `freebuff --cwd <cwd>` in a detached tmux session "fb_<name>", waits for the
input box, pastes the prompt via a tmux buffer, presses Enter, then polls the pane
and writes a cleaned text log to logs/<name>.log every few seconds.

Completion = (done-file exists, stable for 60s, and the agent is idle)
             OR (agent idle for --idle-done seconds after it started working).
On completion the tmux session is killed unless --keep is given.

Safety: a read-only rules prefix is prepended to every prompt (disable with --no-safety).
"""
import argparse, os, re, subprocess, sys, time, json

BASE = "/workspace/master-betting/research/freebuff_runs"
FREEBUFF = "/home/box/.local/bin/freebuff"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")
WALLET_CONFIRM_RE = re.compile(
    r"from your wallet|spend wallet hours|Today's hours are spent|"
    r"Claim earned hours on admission|Earned hours will be claimed on admission",
    re.I,
)
PAYWALL_RE = re.compile(r"Not enough hours|Enter opens plans|freebuff\.com/plans", re.I)
CONCURRENT_LIMIT_RE = re.compile(r"concurrent-session limit|Enter:\s*take over", re.I)

SAFETY = (
    "HARD RULES: Research only. Treat every database (*.db, *.db-wal, *.db-shm, e.g. master.db, "
    "odds_hist.db, pm.db, snapshots.db) as STRICTLY READ-ONLY: open SQLite only with URI "
    "'file:<path>?mode=ro' if you must, never write/INSERT/UPDATE/VACUUM/checkpoint them. Prefer "
    "existing derived files (parquet/pkl/csv/json/md). Never run recursive grep over data/ or on *.db. "
    "Do not touch recorders, scripts/kalshi_refresh_loop.sh, stall_watchdog, port 8787, forever2.sh, "
    "live models, or any running process. Do not place bets or call trading APIs. Do not git commit or push. "
    "Write all new files (scripts, outputs, report) only inside /workspace/master-betting/research/freebuff_runs/. "
    "Never read or print credential files. "
    "DISK HYGIENE: once frozen_evaluator.py (and blind_recompute.py, if applicable) finishes, DELETE all "
    "intermediate/non-winner raw prediction CSV/parquet dumps (*_preds.csv, *_oos_predictions.parquet, "
    "*_predictions.csv, *_predictions.parquet, variant prediction dumps, etc.) so only compact eval JSONs, "
    "markdown reports, and scripts remain (gzip a dump only if it belongs to a certified EDGE winner that "
    "needs raw preds kept). Never delete shared input parquets (fs_*.parquet, ncaab_legs.parquet, etc.) "
    "or files of other studies. "
    "NO-OVERWRITE GUARD: NEVER overwrite, truncate, or modify any existing study report (*.md, *.json) that is already committed in git (check git ls-files --error-unmatch <path> first); if a target report is already git-tracked, do not overwrite it (write a new versioned filename or stop cleanly). VALIDATION GUARDRAILS (CoS-064, MANDATORY): (1) BAN SYNTHETIC-ASK ROI CLAIMS: never claim taker/maker ROI or EDGE=True from fs_parlay_legs.parquet translated_main_fair (fair == ask, zero-vig) rows; always gate and report real-vig consensus_main or real Kalshi asks separately. (2) ET SLATE-DATE JOINS & FULL F3 COVERAGE: never slice raw UTC timestamps ([:10]) on nba_box/*.json or box-score JSONs -- convert UTC timestamps to America/New_York ET game dates (slate_date) before joining, and require full multi-date quote_time_log + results.jsonl Dec-2026 F3 coverage (15+ dates, 23k+ legs; never single-date real_kalshi_combos.jsonl alone). (3) EMPIRICAL MAKER ADVERSE-SELECTION SIM: any maker-priced ROI/EDGE claim must run FBQ-400's reusable research/freebuff_runs/maker_fill_simulator.py against research/freebuff_runs/fbq404_work/shadow_sim.parquet (raw shadow_quotes.db was offloaded by Backup Bot -- do not bail looking for shadow_quotes.db) for fill-conditional adverse-selection simulation (E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in. "
    "COMPUTE-PLANE OFFLOAD (CoS-108, MANDATORY — Dec 26 2026): The 15 GiB shared box is strictly the control plane (keep MemAvailable >= 3 GiB at all times). Offload ALL heavy Python compute (large joins, walk-forward sweeps, Monte Carlo/bootstrap loops, GBDT/MLP training, feature rebuilds) to Runpod first until its usage/credit is exhausted, then Agent37 only (Dec 29 2026, 11:23 PM PT), via the automatic router `python3 /workspace/master-betting/research/agent37_fleet/agent37_runner.py run-batch --script <script.py> --input <file_or_dir> --pip <pkg> --memory 8 --output-dir <out_dir>` (or `--manifest <jobs.json> --parallel N` for parallel sweeps; script reads `AGENT37_INPUT_DIR` and writes to `AGENT37_OUTPUT_DIR`, with `AGENT37_SHARD_INDEX`/`AGENT37_SHARD_COUNT`, <=100 MB upload cap, exported research files only — see `research/agent37_fleet/README.md`; `research/runpod_gpu/` for GPU training). Keep any local Python strictly lightweight (<512 MB RAM, small summaries/formatting only) and read concise printed/JSON result summaries (never dump huge tables to stdout).\n\n"
)


def tm(*args, check=True):
    return subprocess.run(["tmux", *args], capture_output=True, text=True, check=check)


def pane(sess):
    r = tm("capture-pane", "-p", "-J", "-t", sess, "-S", "-3000", check=False)
    return ANSI.sub("", r.stdout)


def idle(text):
    return "Enter a coding task or / for commands" in text


def maybe_confirm_wallet(sess, txt, wstate):
    """Per Blaine standing instruction (Dec 23 2026): auto-confirm Freebuff wallet hours
    whenever daily usage runs out instead of pausing. Never presses Enter on a paywall."""
    if not txt or PAYWALL_RE.search(txt) or CONCURRENT_LIMIT_RE.search(txt) or not WALLET_CONFIRM_RE.search(txt):
        return False
    now = time.time()
    if wstate["count"] >= 6 or now - wstate["last"] < 5:
        return False
    tm("send-keys", "-t", sess, "Enter", check=False)
    wstate["count"] += 1
    wstate["last"] = now
    return True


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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--cwd", default=BASE)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--done-file", default=None)
    ap.add_argument("--idle-done", type=int, default=180)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--no-safety", action="store_true")
    a = ap.parse_args()

    os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
    os.makedirs(os.path.join(BASE, "prompts"), exist_ok=True)
    sess = "fb_" + a.name
    log = os.path.join(BASE, "logs", a.name + ".log")
    status_path = os.path.join(BASE, "logs", a.name + ".status.json")
    prompt = open(a.prompt_file).read().strip()
    if not a.no_safety:
        prompt = SAFETY + prompt
    prompt = _with_personality(prompt, a.name + "/" + str(a.prompt_file))
    flat = " ".join(line.strip() for line in prompt.splitlines() if line.strip())
    buf_file = os.path.join(BASE, "prompts", a.name + ".flat.txt")
    open(buf_file, "w").write(flat)

    def set_status(**kw):
        kw["session"] = sess
        kw["updated"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
        json.dump(kw, open(status_path, "w"), indent=1)
        try:
            import sys as _tsys
            from pathlib import Path as _TPath
            _troot = str(_TPath(__file__).resolve().parents[2])
            if _troot not in _tsys.path:
                _tsys.path.append(_troot)
            from research.telemetry.lane_hooks import emit_freebuff
            emit_freebuff(kw)
        except Exception:
            pass

    tm("kill-session", "-t", sess, check=False)
    # GB-115 (Dec 18 2026): the daemon's environment points DBUS at /tmp/xdg-runtime-box-3, which does not
    # exist, so Freebuff could not read its keychain-stored login ("Press ENTER to login..."). If the
    # configured bus socket is missing, fall back to the working session bus.
    launch_cmd = f"nice -n 15 {FREEBUFF} --cwd {a.cwd}"
    bus = os.environ.get("DBUS_SESSION_BUS_ADDRESS", "")
    bus_path = bus.split("unix:path=", 1)[1].split(",", 1)[0] if "unix:path=" in bus else ""
    good_bus = "/tmp/xdg-runtime-box/bus"
    # Dec 21 2026: the tmux server's global env can point DBUS at a missing bus (xdg-runtime-box-2)
    # even when this runner's own env is fine, so always pin the working bus when it exists.
    if os.path.exists(good_bus):
        launch_cmd = f"env DBUS_SESSION_BUS_ADDRESS=unix:path={good_bus} XDG_RUNTIME_DIR=/tmp/xdg-runtime-box OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 " + launch_cmd
    tm("new-session", "-d", "-s", sess, "-x", "220", "-y", "70", launch_cmd)

    t0 = time.time()
    wstate = {"count": 0, "last": 0.0}
    while time.time() - t0 < 90:
        txt = pane(sess)
        if CONCURRENT_LIMIT_RE.search(txt):
            open(log, "w").write(txt)
            set_status(state="concurrent_limit", elapsed_s=int(time.time() - t0), limit_seen=True)
            tm("kill-session", "-t", sess, check=False)
            print("concurrent_limit")
            return 2
        if maybe_confirm_wallet(sess, txt, wstate):
            time.sleep(2)
            continue
        if idle(txt):
            break
        time.sleep(2)
    else:
        set_status(state="startup_timeout")
        print("startup timeout; pane:\n", pane(sess)[-3000:])
        return 3
    txt = pane(sess)
    if re.search(r"log in to|sign in to|please log in", txt, re.I):
        set_status(state="login_required")
        print("LOGIN REQUIRED")
        return 2

    tm("load-buffer", "-b", sess, buf_file)
    tm("paste-buffer", "-p", "-b", sess, "-t", sess)
    time.sleep(2.5)
    tm("send-keys", "-t", sess, "Enter")
    set_status(state="submitted")

    done_path = a.done_file if (a.done_file and a.done_file.startswith("/")) else (os.path.join(BASE, a.done_file) if a.done_file else None)
    last_idle_start = None
    was_busy = False
    submit_ts = time.time()
    submit_retries = 0
    result = "timeout"
    limit_seen = False
    while time.time() - t0 < a.timeout:
        time.sleep(10)
        txt = pane(sess)
        open(log, "w").write(txt)
        if maybe_confirm_wallet(sess, txt, wstate):
            set_status(state="running", elapsed_s=int(time.time() - t0), limit_seen=limit_seen, wallet_confirms=wstate["count"],
                       done_file_exists=bool(done_path and os.path.exists(done_path)))
            continue
        is_idle = idle(txt)
        if not is_idle:
            was_busy = True
            last_idle_start = None
        elif was_busy:
            last_idle_start = last_idle_start or time.time()
        else:
            # Prompt pasted but not yet submitted (e.g. bracketed-paste TUI race):
            # retry Enter twice, then fail fast so daemon re-queues instead of squatting a slot.
            if time.time() - submit_ts >= 20 and submit_retries < 2:
                tm("send-keys", "-t", sess, "Enter", check=False)
                submit_retries += 1
                submit_ts = time.time()
            elif time.time() - submit_ts >= 75 and submit_retries >= 2:
                result = "submit_failed"
                break
        if done_path and os.path.exists(done_path):
            age = time.time() - os.path.getmtime(done_path)
            if age > 60 and is_idle:
                result = "done_file"
                break
        if last_idle_start and time.time() - last_idle_start > a.idle_done:
            result = "idle"
            break
        if PAYWALL_RE.search(txt):  # Daily bar shows 0:00/130:00 even while smoothly spending wallet hours
            limit_seen = True
        set_status(state="running", elapsed_s=int(time.time() - t0), limit_seen=limit_seen, wallet_confirms=wstate["count"],
                   done_file_exists=bool(done_path and os.path.exists(done_path)))

    txt = pane(sess)
    open(log, "w").write(txt)
    set_status(state=result, elapsed_s=int(time.time() - t0), limit_seen=limit_seen, wallet_confirms=wstate["count"],
               done_file_exists=bool(done_path and os.path.exists(done_path)))
    if not a.keep:
        try:
            pr = tm("list-panes", "-t", sess, "-F", "#{pane_pid}", check=False)
            for line in (pr.stdout or "").splitlines():
                if line.strip().isdigit():
                    ppid = line.strip()
                    subprocess.run(["pkill", "-TERM", "-P", ppid], check=False)
            time.sleep(0.5)
            for line in (pr.stdout or "").splitlines():
                if line.strip().isdigit():
                    ppid = line.strip()
                    subprocess.run(["pkill", "-KILL", "-P", ppid], check=False)
                    subprocess.run(["kill", "-9", ppid], check=False)
        except Exception:
            pass
        tm("kill-session", "-t", sess, check=False)
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""GB-177: zero-Grok + zero-Claude failover for LLM research/coordination briefs.

Tier chain (each tier is used only if every earlier tier is unavailable):
  Tier 0  Claude Architect queue      research/claude_architect/queue.json        (ids LLMR-*)
  Tier 1  Freebuff / OpenCode queue   research/freebuff_runs/queue/00_FBQ-LLMR-*.txt
          (Freebuff nonstop_daemon claims any .md/.txt; OpenCode daemon claims only .txt whose name,
           after an optional NN_ prefix, starts with FBQ-/SLQ-/DISC-/GH-/XRES-/EXT-/NFL-; so the
           00_FBQ-LLMR-*.txt name is claimable by BOTH.)
  Tier 2  DAEX Cloud queue            research/daex_cloud/queue/00_LLMR-*.md
          (shared by all DAEX lanes incl. lane5-32gb-opencode; '00_' sorts ahead of 'auto-*'.)
  Tier 3  Direct DeepSeek API runner  research/ops/deepseek_fallback_runner.py (briefs staged in
          research/ops/llm_routine_dispatcher/deepseek_pending/)

Claude is "unavailable" when any of:
  * its shared backoff (state.json backoff_until_epoch) is active AND no worker finished a job in 30 min
  * rate-limit hits in the last 30 min with zero completions in the last 30 min
  * no Claude worker/drain process is alive
  * LLMR briefs queued > 20 min while Claude completed nothing in 20 min (alive but stalled)
Fable: workers already fall back to Opus when Fable is limited, so a Fable limit alone does not make
Claude unavailable. Fable reset state is read from an optional marker file if one exists
(research/claude_architect/fable_reset_state.json); otherwise it is reported as unknown.

Research/ops only. Never places bets, never edits live model code, never opens any SQLite DB,
never prints secrets, never sends messages.
"""
import datetime as dt, fcntl, json, os, re, subprocess, sys, time
from pathlib import Path

REPO = Path("/workspace/master-betting")
BASE = REPO / "research" / "ops" / "llm_routine_dispatcher"
REPORTS = BASE / "reports"
CLA_DIR = REPO / "research" / "claude_architect"
CLA_QUEUE = CLA_DIR / "queue.json"
CLA_STATE = CLA_DIR / "state.json"
CLA_LOCK = Path("/tmp/claude_architect_claim.lock")
FABLE_MARK = CLA_DIR / "fable_reset_state.json"
FB_DIR = REPO / "research" / "freebuff_runs"
FB_QUEUE = FB_DIR / "queue"
FB_LAUNCHED = FB_QUEUE / "launched"
FB_LOGS = FB_DIR / "logs"
DAEX_DIR = REPO / "research" / "daex_cloud"
DAEX_QUEUE = DAEX_DIR / "queue"
DAEX_DISPATCHED = DAEX_DIR / "dispatched"
DAEX_LOG = DAEX_DIR / "daex_247_daemon.log"
DS_PENDING = BASE / "deepseek_pending"
DS_RUNNER = REPO / "research" / "ops" / "deepseek_fallback_runner.py"
LEDGER = BASE / "failover_ledger.jsonl"
STATUS = BASE / "failover_status.json"
PT = dt.timezone(dt.timedelta(hours=-8))

STALL_MIN = 20          # queued this long with no completions => stalled
RATE_WINDOW_MIN = 30
MAX_SPILL_PER_CYCLE = 4
MAX_SPEC_SPILL = 2      # non-LLMR Claude specs spilled per cycle when Claude is unavailable
MAX_PENDING_FB_LLMR = 6
MAX_PENDING_DAEX_LLMR = 4

GUARD_NOTE = ("Failover note: this brief was rerouted from the Claude Architect queue because Claude was "
              "unavailable. You have no tools beyond your own environment; if a referenced input file is not "
              "available to you, say so and reason from what is.")


def now():
    return dt.datetime.now(PT)


def _parse_pt(s):
    if not s:
        return None
    try:
        d = dt.datetime.fromisoformat(str(s).replace(" PST", "").replace(" PT", ""))
        return d if d.tzinfo else d.replace(tzinfo=PT)
    except Exception:
        return None


def _read_json(p, default):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def _tail(p, nbytes=200_000):
    try:
        with open(p, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - nbytes))
            return f.read().decode("utf-8", "replace").splitlines()
    except Exception:
        return []


def _proc_alive(pattern):
    try:
        r = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True, timeout=10)
        return bool(r.stdout.strip())
    except Exception:
        return False


def _mtime_age_min(p):
    try:
        return (time.time() - os.path.getmtime(p)) / 60
    except Exception:
        return None


# ---------------------------------------------------------------- health probes
_TS_RE = re.compile(r"\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:[+-]\d\d:\d\d)?)\]")


def claude_health(t=None):
    t = t or now()
    done_recent = {"20": 0, "30": 0}
    rl_recent = 0
    last_done = None
    logs = sorted(CLA_DIR.glob("worker*.log"))
    for lg in logs:
        for line in _tail(lg, 60_000):
            m = _TS_RE.search(line)
            ts = _parse_pt(m.group(1)) if m else None
            if ts is None:
                continue
            age = (t - ts).total_seconds() / 60
            if " DONE " in line:
                if last_done is None or ts > last_done:
                    last_done = ts
                if 0 <= age <= 20:
                    done_recent["20"] += 1
                if 0 <= age <= 30:
                    done_recent["30"] += 1
            if "RATE_LIMIT" in line and 0 <= age <= RATE_WINDOW_MIN:
                rl_recent += 1
    st = _read_json(CLA_STATE, {})
    backoff_active = float(st.get("backoff_until_epoch") or 0) > t.timestamp()
    workers_alive = _proc_alive("run_claude_parallel.py") or _proc_alive("run_claude_architect.py --once")
    q = _read_json(CLA_QUEUE, {"items": []}).get("items", [])
    pending = [x for x in q if x.get("status") in ("queued", "rate_limited")]
    llmr_pending = [x for x in pending if str(x.get("id", "")).startswith("LLMR-")]
    rl_items = [x for x in q if x.get("status") == "rate_limited"]

    def waited_min(x):
        a = _parse_pt(x.get("added_pt"))
        return (t - a).total_seconds() / 60 if a else 0

    stalled_llmr = [x for x in llmr_pending if waited_min(x) > STALL_MIN]
    reasons = []
    if not workers_alive:
        reasons.append("no_claude_worker_process")
    if backoff_active and done_recent["30"] == 0:
        reasons.append("backoff_active_no_completions_30m")
    if rl_recent > 0 and done_recent["30"] == 0:
        reasons.append(f"rate_limited_{rl_recent}x_no_completions_30m")
    if rl_items and done_recent["30"] == 0:
        reasons.append(f"{len(rl_items)}_items_rate_limited")
    if stalled_llmr and done_recent["20"] == 0:
        reasons.append(f"{len(stalled_llmr)}_llmr_queued_over_{STALL_MIN}m_no_completions_20m")
    if pending and done_recent["30"] == 0 and last_done and (t - last_done).total_seconds() / 60 > 45:
        reasons.append("queue_pending_no_completion_45m")
    fable = _read_json(FABLE_MARK, None)
    return {
        "available": not reasons, "reasons": reasons,
        "completions_20m": done_recent["20"], "completions_30m": done_recent["30"],
        "rate_limit_hits_30m": rl_recent, "backoff_active": backoff_active,
        "consecutive_rate_limits": st.get("consecutive_rate_limits"),
        "workers_alive": workers_alive, "queued": len(pending), "llmr_pending": len(llmr_pending),
        "last_done_pt": last_done.isoformat(timespec="seconds") if last_done else None,
        "fable_reset": fable if fable is not None else "unknown_no_marker (workers fall back to Opus)",
    }


def _fb_pending_llmr():
    return sorted(p for p in FB_QUEUE.glob("*FBQ-LLMR-*") if p.is_file()) + \
        sorted(p for p in FB_QUEUE.glob("00_LLMR-*") if p.is_file())


def freebuff_health(t=None):
    t = t or now()
    fb_alive = _proc_alive("freebuff_runs/nonstop_daemon.py")
    oc_alive = _proc_alive("freebuff_runs/opencode_daemon.py")
    st = _read_json(FB_LOGS / "nonstop_daemon.state.json", {})
    fb_backoff = float(st.get("backoff_until") or 0) > t.timestamp()
    # recent Freebuff limit: look at newest session status files
    limit_recent = 0
    try:
        stats = sorted(FB_LOGS.glob("*.status.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:12]
        for p in stats:
            if (time.time() - p.stat().st_mtime) / 60 > 60:
                continue
            s = _read_json(p, {})
            if s.get("limit_seen") is True:
                limit_recent += 1
    except Exception:
        pass
    oc_use = _read_json(FB_LOGS / "opencode_usage.json", {})
    oc_limited = bool(oc_use.get("limit_seen_30m")) and oc_use.get("active_tier") not in ("free_overflow",)
    # completions: reports written by freebuff/opencode in last 90 min
    cutoff = time.time() - 90 * 60
    recent_reports = 0
    try:
        for p in FB_DIR.iterdir():
            if p.is_file() and p.suffix in (".md", ".csv") and p.stat().st_mtime >= cutoff:
                recent_reports += 1
    except Exception:
        pass
    pend = _fb_pending_llmr()
    stuck = [p for p in pend if (time.time() - p.stat().st_mtime) / 60 > STALL_MIN]
    reasons = []
    fb_ok = fb_alive and not fb_backoff
    oc_ok = oc_alive and not oc_limited
    if not fb_ok and not oc_ok:
        reasons.append("freebuff_and_opencode_daemons_unavailable")
    if stuck and recent_reports == 0:
        reasons.append(f"{len(stuck)}_llmr_unclaimed_over_{STALL_MIN}m_no_reports_90m")
    if len(pend) >= MAX_PENDING_FB_LLMR:
        reasons.append("freebuff_llmr_backlog_full")
    return {"available": not reasons, "reasons": reasons, "freebuff_daemon": fb_alive,
            "freebuff_backoff": fb_backoff, "freebuff_backoff_reason": st.get("backoff_reason"),
            "freebuff_limit_sessions_60m": limit_recent, "opencode_daemon": oc_alive,
            "opencode_limited": oc_limited, "reports_90m": recent_reports,
            "pending_llmr": [p.name for p in pend], "stuck_llmr": [p.name for p in stuck]}


def daex_health(t=None):
    t = t or now()
    alive = _proc_alive("daex_cloud/daex_247_daemon.py")
    log_age = _mtime_age_min(DAEX_LOG)
    pend = sorted(p for p in DAEX_QUEUE.glob("*LLMR-*") if p.is_file())
    stuck = [p for p in pend if (time.time() - p.stat().st_mtime) / 60 > 45]
    reasons = []
    if not alive:
        reasons.append("daex_daemon_not_running")
    elif log_age is not None and log_age > 60:
        reasons.append(f"daex_log_silent_{int(log_age)}m")
    if stuck:
        reasons.append(f"{len(stuck)}_llmr_not_dispatched_45m")
    if len(pend) >= MAX_PENDING_DAEX_LLMR:
        reasons.append("daex_llmr_backlog_full")
    return {"available": not reasons, "reasons": reasons, "daemon_alive": alive,
            "log_age_min": round(log_age, 1) if log_age is not None else None,
            "pending_llmr": [p.name for p in pend]}


def deepseek_health():
    key = bool(os.environ.get("DEEPSEEK_API_KEY"))
    return {"available": key and DS_RUNNER.exists(), "key_present": key, "runner_present": DS_RUNNER.exists()}


def choose_tier(health):
    if health["freebuff"]["available"]:
        return "freebuff"
    if health["daex"]["available"]:
        return "daex"
    if health["deepseek"]["available"]:
        return "deepseek"
    return None


# ---------------------------------------------------------------- brief rendering
def _brief_text(item):
    title = item.get("title") or item.get("id")
    inputs = item.get("inputs") or []
    body = item.get("brief") or ""
    return (f"# [Failover] {title}\n\nOriginal Claude job id: {item.get('id')}\n\n{body}\n\n"
            + ("Reference inputs (read-only):\n" + "\n".join(f"- {p}" for p in inputs) + "\n\n" if inputs else "")
            + GUARD_NOTE + "\n"
            + ("" if "PERSONALITY: The " in body and "MINDSET: WE hit the targets" in body else (
                "\n"
                "PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.\n"
                "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
                "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
            )))


def _safe(s):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(s))


def deliver(item, tier, dry=False):
    """Write the brief to the chosen tier. Idempotent by filename / staged marker."""
    cid = _safe(item.get("id"))
    if tier == "freebuff":
        fname = f"00_FBQ-LLMR-{cid.removeprefix('LLMR-')}.txt"
        dest = FB_QUEUE / fname
        report = f"research/ops/llm_routine_dispatcher/reports/{fname[:-4]}.md"
        text = _brief_text(item) + f"\nDeliverable: write your markdown report to {report}\n"
        exists = dest.exists() or any(FB_LAUNCHED.glob(f"*{fname}"))
    elif tier == "daex":
        fname = f"00_LLMR-{cid.removeprefix('LLMR-')}.md"
        dest = DAEX_QUEUE / fname
        text = _brief_text(item) + ("\nDeliverable: write the report as outputs/" + f"llmr_{cid.lower()}.md "
                                    "in your working directory.\n")
        exists = dest.exists() or (DAEX_DISPATCHED / fname).exists()
    elif tier == "deepseek":
        fname = f"{cid}.md"
        dest = DS_PENDING / fname
        text = _brief_text(item)
        exists = dest.exists() or (REPORTS / f"deepseek_{cid}.md").exists()
    else:
        return None, "no_tier"
    if exists:
        return fname, "exists"
    if dry:
        return fname, "dry_run"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{fname}.tmp"
    tmp.write_text(text)
    os.replace(tmp, dest)
    return fname, "queued"


def _mark_claude(ids, tier, dry):
    if dry or not ids:
        return
    with open(CLA_LOCK, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        q = _read_json(CLA_QUEUE, {"items": []})
        changed = False
        for x in q.get("items", []):
            if x.get("id") in ids and x.get("status") in ("queued", "rate_limited"):
                x["status"] = "rerouted_failover"
                x["failover_tier"] = tier
                x["failover_pt"] = now().isoformat(timespec="seconds")
                changed = True
        if changed:
            q["updated_pt"] = now().isoformat(timespec="seconds")
            tmp = CLA_QUEUE.with_name(f"queue.json.failover{os.getpid()}.tmp")
            tmp.write_text(json.dumps(q, indent=2) + "\n")
            os.replace(tmp, CLA_QUEUE)


def _ledger(rec):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, "a") as f:
        f.write(json.dumps(rec) + "\n")


def _age_min(p, t):
    return (t.timestamp() - p.stat().st_mtime) / 60


def run_failover(dry=False, force_claude_down=False, log=None):
    """One failover pass. Returns dict summary. dry=True writes nothing."""
    t = now()
    health = {"claude": claude_health(t), "freebuff": freebuff_health(t),
              "daex": daex_health(t), "deepseek": deepseek_health()}
    if force_claude_down:
        health["claude"]["available"] = False
        health["claude"]["reasons"].append("forced_for_test")
    actions = []
    # 1) Claude unavailable -> spill pending LLMR briefs (and a few queued specs) to next healthy tier
    if not health["claude"]["available"]:
        tier = choose_tier(health)
        q = _read_json(CLA_QUEUE, {"items": []}).get("items", [])
        pend = [x for x in q if x.get("status") in ("queued", "rate_limited")]
        llmr = [x for x in pend if str(x.get("id", "")).startswith("LLMR-")]
        specs = [x for x in pend if not str(x.get("id", "")).startswith("LLMR-")
                 and x.get("kind") in (None, "research", "routine", "analysis")]
        specs.sort(key=lambda x: (x.get("priority", 99), str(x.get("id"))))
        batch = (llmr + specs[:MAX_SPEC_SPILL])[:MAX_SPILL_PER_CYCLE]
        moved = []
        for x in batch:
            if tier is None:
                actions.append(f"{x.get('id')} no_healthy_tier")
                continue
            fname, res = deliver(x, tier, dry)
            actions.append(f"{x.get('id')} -> {tier}:{fname} {res}")
            if res in ("queued", "exists"):
                moved.append(x.get("id"))
        if tier in ("freebuff", "daex", "deepseek"):
            _mark_claude(set(moved), tier, dry)
    # 2) Tier-1 LLMR briefs stuck unclaimed -> move on to DAEX or DeepSeek
    fb_stuck = [FB_QUEUE / n for n in health["freebuff"]["stuck_llmr"]]
    fb_stuck += [p for p in FB_QUEUE.glob("00_LLMR-*") if p.is_file() and _age_min(p, t) > STALL_MIN
                 and health["freebuff"]["reports_90m"] == 0]
    if fb_stuck and (not health["freebuff"]["available"] or health["freebuff"]["reports_90m"] == 0):
        tier = "daex" if health["daex"]["available"] else ("deepseek" if health["deepseek"]["available"] else None)
        for p in fb_stuck[:MAX_SPILL_PER_CYCLE]:
            if tier is None:
                actions.append(f"{p.name} stuck_in_freebuff no_healthy_tier")
                continue
            cid = re.sub(r"^(00_)?(FBQ-)?LLMR-", "", p.stem)
            item = {"id": cid, "title": f"Rerouted {cid}", "brief": p.read_text(errors="replace")}
            fname, res = deliver(item, tier, dry)
            actions.append(f"{p.name} (stuck tier1) -> {tier}:{fname} {res}")
            if res in ("queued", "exists") and not dry:
                hold = BASE / "failover_hold"
                hold.mkdir(parents=True, exist_ok=True)
                os.replace(p, hold / p.name)
    # 3) Tier-2 LLMR briefs not dispatched -> DeepSeek
    for n in health["daex"]["pending_llmr"]:
        p = DAEX_QUEUE / n
        if p.exists() and _age_min(p, t) > 45 and health["deepseek"]["available"]:
            cid = re.sub(r"^00_LLMR-", "", p.stem)
            item = {"id": cid, "title": f"Rerouted {cid}", "brief": p.read_text(errors="replace")}
            fname, res = deliver(item, "deepseek", dry)
            actions.append(f"{n} (stuck tier2) -> deepseek:{fname} {res}")
            if res in ("queued", "exists") and not dry:
                hold = BASE / "failover_hold"
                hold.mkdir(parents=True, exist_ok=True)
                os.replace(p, hold / p.name)
    # 4) DeepSeek pending briefs -> run the fallback runner (bounded)
    ds_pending = sorted(DS_PENDING.glob("*.md")) if DS_PENDING.exists() else []
    if ds_pending and health["deepseek"]["available"] and not dry:
        try:
            r = subprocess.run([sys.executable, str(DS_RUNNER), "--max", "2"], capture_output=True,
                               text=True, timeout=600)
            actions.append(f"deepseek_runner rc={r.returncode} {r.stdout.strip()[-200:]}")
        except Exception as e:
            actions.append(f"deepseek_runner error {type(e).__name__}")
    elif ds_pending:
        actions.append(f"deepseek_pending={len(ds_pending)} dry={dry} available={health['deepseek']['available']}")
    summary = {"at": t.isoformat(timespec="seconds"), "dry": dry, "health": health, "actions": actions}
    if not dry:
        STATUS.write_text(json.dumps(summary, indent=1) + "\n")
        for a in actions:
            _ledger({"at": summary["at"], "action": a})
    if log:
        for a in actions:
            log(("FAILOVER DRY " if dry else "FAILOVER ") + a)
    return summary


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--force-claude-down", action="store_true", help="dry-run only")
    a = ap.parse_args()
    if a.health:
        t = now()
        print(json.dumps({"claude": claude_health(t), "freebuff": freebuff_health(t),
                          "daex": daex_health(t), "deepseek": deepseek_health()}, indent=1))
    else:
        if a.force_claude_down and not a.dry_run:
            sys.exit("--force-claude-down is allowed only with --dry-run")
        print(json.dumps(run_failover(dry=a.dry_run, force_claude_down=a.force_claude_down), indent=1))

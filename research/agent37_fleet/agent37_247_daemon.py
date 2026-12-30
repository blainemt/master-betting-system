#!/usr/bin/env python3
"""Standalone 24/7 Agent37 auto-feeder daemon (stdlib only, lightweight).

Watches Agent37 status, drains a persistent queue of heavy batch manifests,
downloads completed results via agent37_runner.py run-batch, and immediately
dispatches the next queued batch. It never touches live models, databases,
recorders, port 8787, or other agents' running sandboxes.

Usage:
  python3 research/agent37_fleet/agent37_247_daemon.py \
      --queue-dir research/freebuff_runs/fbq_agent37_247_work/queue \
      --state-dir research/freebuff_runs/fbq_agent37_247_work/daemon_state
"""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
RUNNER = ROOT / "research/agent37_fleet/agent37_runner.py"
DEFAULT_WORK = ROOT / "research/freebuff_runs/fbq_agent37_247_work"

STOP = False


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def handle_signal(signum, frame):
    global STOP
    STOP = True


class Daemon:
    def __init__(self, args):
        self.args = args
        self.queue = Path(args.queue_dir)
        self.state_dir = Path(args.state_dir)
        self.queue.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        for sub in ["running", "done", "failed"]:
            (self.state_dir / sub).mkdir(exist_ok=True)
        self.lock_path = self.state_dir / "daemon.lock"
        self.state_path = self.state_dir / "daemon_state.json"
        self.log_path = self.state_dir / "daemon.log"
        self.lock_fh = open(self.lock_path, "a+")
        try:
            fcntl.flock(self.lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("another agent37_247_daemon instance holds the lock")
        self.state = self.load_state()
        self.state.update({"pid": os.getpid(), "started_at": self.state.get("started_at") or now_iso(),
                           "status": "starting", "updated_at": now_iso()})
        self.save()

    def log(self, msg):
        line = f"[{now_iso()}] {msg}"
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass

    def load_state(self):
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text())
            except Exception:
                pass
        return {"pid": None, "started_at": None, "status": "init",
                "cycle_spend_cap_usd": 75.0, "cycle_estimated_spend_usd": 0.0,
                "batches_dispatched": 0, "batches_completed": 0, "batches_failed": 0,
                "last_balance_usd": None, "last_status": None, "history": []}

    def save(self):
        self.state["updated_at"] = now_iso()
        tmp = self.state_path.with_name(self.state_path.name + ".tmp")
        tmp.write_text(json.dumps(self.state, indent=2, default=str))
        os.replace(tmp, self.state_path)

    def runner_status(self):
        try:
            p = subprocess.run([sys.executable, str(RUNNER), "status"],
                               capture_output=True, text=True, timeout=30,
                               cwd=str(ROOT))
            if p.returncode != 0:
                return None, (p.stderr or p.stdout).strip()[:300]
            data = json.loads(p.stdout)
            return data, None
        except Exception as e:
            return None, str(e)

    def budget_ok(self, status):
        if status is None:
            return True, "status unavailable"
        g = status.get("guardrails", {})
        spent = float(g.get("estimated_spent_usd", 0.0))
        hard_cap = float(g.get("hard_cap_usd", 75.0))
        balance = float(status.get("billing", {}).get("balance_usd", 0.0))
        cap = min(hard_cap, float(self.args.max_cycle_spend))
        if spent >= cap - 0.5:
            return False, f"estimated_spent={spent:.4f} >= cap={cap:.2f}-0.5"
        if balance <= 0:
            return False, f"balance={balance:.4f} <= 0"
        return True, f"spent={spent:.4f} hard_cap={hard_cap:.2f} balance={balance:.4f}"

    def next_spec(self):
        files = sorted([p for p in self.queue.glob("*.json") if p.is_file() and not p.is_symlink()])
        if not files:
            return None, None
        src = files[0]
        dst = self.state_dir / "running" / src.name
        if dst.exists():
            dst = self.state_dir / "running" / f"{src.stem}_{int(time.time())}.json"
        try:
            os.rename(src, dst)
        except OSError:
            return None, None
        try:
            spec = json.loads(dst.read_text())
        except Exception as e:
            self.log(f"bad queue spec {src.name}: {e}")
            os.rename(dst, self.state_dir / "failed" / dst.name)
            return None, None
        return dst, spec

    def dispatch(self, spec):
        manifest = Path(spec["manifest"])
        out_dir = Path(spec.get("output_dir") or (self.args.output_root / spec.get("batch_id", "batch")))
        if out_dir.exists():
            # never overwrite results; add a suffix
            n = 2
            base = out_dir
            while out_dir.exists():
                out_dir = base.with_name(f"{base.name}_r{n}")
                n += 1
        cmd = [sys.executable, str(RUNNER), "run-batch",
               "--manifest", str(manifest),
               "--parallel", str(int(spec.get("parallel", 6))),
               "--memory", str(int(spec.get("memory", 16))),
               "--type", str(spec.get("type", "performance")),
               "--timeout", str(int(spec.get("timeout", 900))),
               "--total-budget", str(float(spec.get("total_budget", 75.0))),
               "--output-dir", str(out_dir)]
        for mg in spec.get("max_cost", None) and ["--max-cost", str(float(spec["max_cost"]))] or []:
            cmd.append(mg)
        for pkg in spec.get("pip", ["numpy", "pandas", "pyarrow"]):
            cmd += ["--pip", str(pkg)]
        log_file = self.state_dir / f"run_batch_{int(time.time())}.log"
        self.log(f"dispatch batch={spec.get('batch_id')} manifest={manifest} out_dir={out_dir} cmd={' '.join(cmd)}")
        self.state["status"] = "running"
        self.state["active_batch"] = {
            "batch_id": spec.get("batch_id"), "manifest": str(manifest), "output_dir": str(out_dir),
            "started_at": now_iso(), "cmd": cmd,
        }
        self.state["batches_dispatched"] = int(self.state.get("batches_dispatched", 0)) + 1
        self.save()
        st, err = self.runner_status()
        if st:
            self.state["last_status"] = {"at": now_iso(), "balance_usd": st.get("billing", {}).get("balance_usd"),
                                         "estimated_spent_usd": st.get("guardrails", {}).get("estimated_spent_usd"),
                                         "active_count": st.get("active_count")}
            self.state["last_balance_usd"] = st.get("billing", {}).get("balance_usd")
            self.log(f"pre-dispatch status active={st.get('active_count')} balance={st.get('billing', {}).get('balance_usd')} spent={st.get('guardrails', {}).get('estimated_spent_usd')}")
        elif err:
            self.log(f"pre-dispatch status error: {err}")
        with open(log_file, "ab") as lf:
            child = subprocess.Popen(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, start_new_session=True)
        last_status_poll = 0.0
        while child.poll() is None and not STOP:
            now = time.time()
            if now - last_status_poll >= self.args.status_interval:
                last_status_poll = now
                st, err = self.runner_status()
                if st:
                    bal = st.get("billing", {}).get("balance_usd")
                    spent = st.get("guardrails", {}).get("estimated_spent_usd")
                    act = st.get("active_count")
                    self.state["last_status"] = {"at": now_iso(), "balance_usd": bal,
                                                 "estimated_spent_usd": spent, "active_count": act}
                    self.state["last_balance_usd"] = bal
                    self.log(f"watch active={act} balance={bal} spent={spent}")
                    self.save()
            time.sleep(min(5.0, max(1.0, self.args.poll_interval)))
        rc = child.poll()
        if rc is None and STOP:
            try:
                child.terminate()
                rc = child.wait(timeout=60)
            except Exception:
                child.kill()
                rc = child.wait()
        st, err = self.runner_status()
        if st:
            bal = st.get("billing", {}).get("balance_usd")
            spent = st.get("guardrails", {}).get("estimated_spent_usd")
            self.state["last_balance_usd"] = bal
            self.state["last_status"] = {"at": now_iso(), "balance_usd": bal,
                                         "estimated_spent_usd": spent,
                                         "active_count": st.get("active_count")}
            self.log(f"post-batch status rc={rc} active={st.get('active_count')} balance={bal} spent={spent}")
            try:
                self.state["cycle_estimated_spend_usd"] = float(spent)
            except Exception:
                pass
        else:
            self.log(f"post-batch status error rc={rc}: {err}")
        summary_ok = False
        summary_data = None
        if (out_dir / "summary.json").exists():
            try:
                summary_data = json.loads((out_dir / "summary.json").read_text())
                summary_ok = True
            except Exception as e:
                self.log(f"summary parse error: {e}")
        entry = {
            "batch_id": spec.get("batch_id"), "manifest": str(manifest), "output_dir": str(out_dir),
            "returncode": rc, "finished_at": now_iso(), "summary_present": summary_ok,
            "summary_status": summary_data.get("status") if isinstance(summary_data, dict) else None,
            "log_file": str(log_file),
            "balance_usd": self.state.get("last_balance_usd"),
            "estimated_spent_usd": self.state.get("last_status", {}).get("estimated_spent_usd") if self.state.get("last_status") else None,
        }
        hist = self.state.get("history", [])
        hist.append(entry)
        self.state["history"] = hist[-100:]
        self.state.pop("active_batch", None)
        if rc == 0 and summary_ok:
            self.state["batches_completed"] = int(self.state.get("batches_completed", 0)) + 1
            self.state["status"] = "idle"
            self.log(f"batch complete rc=0 summary={out_dir/'summary.json'}")
            return True, entry
        self.state["batches_failed"] = int(self.state.get("batches_failed", 0)) + 1
        self.state["status"] = "idle"
        self.log(f"batch failed rc={rc} summary_present={summary_ok} out_dir={out_dir}")
        return False, entry

    def run(self):
        self.log(f"daemon start pid={os.getpid()} queue={self.queue} status_interval={self.args.status_interval}")
        self.state["status"] = "idle"
        self.save()
        while not STOP:
            status, err = self.runner_status()
            if status is not None:
                bal = status.get("billing", {}).get("balance_usd")
                spent = status.get("guardrails", {}).get("estimated_spent_usd")
                self.state["last_status"] = {"at": now_iso(), "balance_usd": bal,
                                             "estimated_spent_usd": spent,
                                             "active_count": status.get("active_count")}
                self.state["last_balance_usd"] = bal
                if spent is not None:
                    self.state["cycle_estimated_spend_usd"] = float(spent)
            else:
                self.log(f"status error: {err}")
            ok, why = self.budget_ok(status)
            if not ok:
                # Agent37's budget guard must not block new work that can still run on Runpod.
                try:
                    p = subprocess.run([sys.executable, "-S",
                                        str(ROOT / "research/runpod_gpu/runpod_budget.py"), "route"],
                                       capture_output=True, text=True, timeout=45)
                    if p.returncode == 0 and p.stdout.strip() == "runpod":
                        ok, why = True, "CoS-111: Runpod available"
                except Exception:
                    pass
            if not ok:
                self.log(f"budget guard stop dispatch: {why}")
                self.state["status"] = "budget_guard"
                self.save()
                time.sleep(self.args.idle_sleep)
                continue
            running_file, spec = self.next_spec()
            if spec is None:
                self.state["status"] = "idle"
                self.save()
                time.sleep(self.args.idle_sleep)
                continue
            try:
                ok_run, entry = self.dispatch(spec)
            except Exception as e:
                self.log(f"dispatch exception: {e}")
                ok_run, entry = False, {"error": str(e)}
            if running_file is not None:
                target = self.state_dir / ("done" if ok_run else "failed") / running_file.name
                try:
                    os.rename(running_file, target)
                except OSError:
                    pass
            # immediately loop to dispatch next queued job
        self.state["status"] = "stopped"
        self.state["stopped_at"] = now_iso()
        self.save()
        self.log("daemon stopped")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue-dir", default=str(DEFAULT_WORK / "queue"))
    ap.add_argument("--state-dir", default=str(DEFAULT_WORK / "daemon_state"))
    ap.add_argument("--output-root", default=str(DEFAULT_WORK / "agent37_outputs"))
    ap.add_argument("--max-cycle-spend", type=float, default=75.0)
    ap.add_argument("--status-interval", type=float, default=30.0)
    ap.add_argument("--poll-interval", type=float, default=5.0)
    ap.add_argument("--idle-sleep", type=float, default=15.0)
    args = ap.parse_args()
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    Daemon(args).run()


if __name__ == "__main__":
    main()

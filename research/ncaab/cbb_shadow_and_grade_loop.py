#!/usr/bin/env python3
"""CBB/NCAAB 24/7 zero-Grok Python loop (GB-173, Dec 28 2026). Paper only.

Replaces three Grok routines paused Dec 23 2026 to save usage:
  * "NCAAB shadow capture (paper)"  hourly 7 AM-10 PM PT -> research/cbb_track_2026-11-30/shadow_capture.py --once
  * "MR-59 CBB alt-spread NO forward score" daily 8 AM PT -> research/model_continuous/mr59_cbb_altspread_no_fwd_2026-12-11/score.py
  * deterministic parts of "NCAAB specialist 2-hour loop" (every 2h 8 AM-10 PM PT):
        research/ncaab/c1_shadow/shadow_c1.py  + capture-health/freshness logging
        nightly (>= 9 PM PT, once per day): ncaab_leg_grid.py --refresh (runs build_event_map.py + settle.py)

Safety: never opens SQLite DBs, never touches live models; children run niced with timeouts;
heavy nightly refresh is skipped when MemAvailable < 3.5 GiB or /workspace free < 5 GiB.
Logs: research/ncaab/pyloop/loop.log (rotated at 1 MB, 2 backups), status.json, history.jsonl (capped).
"""
from __future__ import annotations

import argparse, fcntl, json, os, shutil, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/ncaab/pyloop"
LOG = HERE / "loop.log"
STATUS = HERE / "status.json"
HISTORY = HERE / "history.jsonl"
STATE = HERE / "state.json"
LOCK = HERE / "loop.lock"
PIDF = HERE / "loop.pid"
MR59_DIR = ROOT / "research/model_continuous/mr59_cbb_altspread_no_fwd_2026-12-11"
SHADOW_RUNS = ROOT / "research/cbb_track_2026-11-30/shadow/runs"
SHADOW_CACHE = ROOT / "research/cbb_track_2026-11-30/shadow/http_cache"

ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")


def now_pt():
    return datetime.now(PT)


def rotate(path: Path, cap=1_000_000, keep=2):
    try:
        if path.exists() and path.stat().st_size > cap:
            for i in range(keep, 0, -1):
                src = path if i == 1 else path.with_suffix(path.suffix + f".{i-1}")
                dst = path.with_suffix(path.suffix + f".{i}")
                if src.exists():
                    os.replace(src, dst)
    except OSError:
        pass


def log(msg):
    HERE.mkdir(parents=True, exist_ok=True)
    rotate(LOG)
    with LOG.open("a") as f:
        f.write(f"{now_pt().strftime('%Y-%m-%d %H:%M:%S %Z')} {msg}\n")


def mem_avail_gib():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024 / 1024
    return 0.0


def disk_free_gib():
    return shutil.disk_usage("/workspace").free / 1024**3


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save_state(st):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1))
    tmp.replace(STATE)


def run(name, cmd, timeout, min_mem=3.0):
    m = mem_avail_gib()
    if m < min_mem:
        log(f"SKIP {name}: MemAvailable {m:.2f} GiB < {min_mem} GiB")
        return {"rc": None, "skipped": "low_memory", "mem_gib": round(m, 2)}
    t0 = time.time()
    try:
        p = subprocess.run(["nice", "-n", "15", "timeout", str(timeout)] + cmd, cwd=ROOT, env=ENV,
                           capture_output=True, text=True, timeout=timeout + 60)
        rc, out, err = p.returncode, p.stdout, p.stderr
    except Exception as e:  # noqa
        rc, out, err = 98, "", repr(e)
    tail = (out.strip().splitlines() or [""])[-3:]
    res = {"rc": rc, "secs": int(time.time() - t0), "tail": [t[:400] for t in tail]}
    if rc != 0:
        res["err"] = err.strip()[-400:]
    log(f"RUN {name} rc={rc} {res['secs']}s :: {' | '.join(res['tail'])[:600]}" + (f" ERR {res.get('err','')[:300]}" if rc else ""))
    return res


def age_min(path: Path):
    try:
        return round((time.time() - path.stat().st_mtime) / 60, 1)
    except OSError:
        return None


def health():
    cap = ROOT / "research/ncaab/capture"
    fc = sorted((cap / "forecasts").glob("forecast_*.parquet"))
    h = {
        "kalshi_ask_capture_loop_out_age_min": age_min(cap / "loop.out"),
        "forecast_loop_out_age_min": age_min(cap / "forecast_loop.out"),
        "latest_forecast_age_min": age_min(fc[-1]) if fc else None,
        "cbb_game_lines_db_age_min": age_min(ROOT / "data/raw/gap_capture/cbb_game_lines.sqlite3"),
        "cbb_games_parquet_age_min": age_min(ROOT / "data/cbb/games.parquet"),
        "forward_tracker_log_age_min": age_min(ROOT / "research/forward_tracker/log.jsonl"),
        "forward_tracker_results_age_min": age_min(ROOT / "research/forward_tracker/results.jsonl"),
        "c1_shadow_log_age_min": age_min(ROOT / "research/ncaab/c1_shadow/shadow_log.jsonl"),
        "leg_grid_results_age_min": age_min(ROOT / "research/ncaab/leg_grid/RESULTS.md"),
    }
    runs = sorted(SHADOW_RUNS.glob("*.json"))
    h["shadow_capture_last_run"] = runs[-1].stem if runs else None
    procs = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
    h["daemons_alive"] = {k: (k in procs) for k in (
        "research/ncaab/capture/run_loop.sh", "research/ncaab/capture/forecast_loop.sh",
        "research/cbb/daily_collect_loop.sh", "cbb_game_lines.sqlite3")}
    # stat only; the CBB game-lines sqlite is not opened
    return h


def compress_old_shadow_cache(days=2):
    """gzip shadow http_cache files older than `days` (capture never rereads past hours). Keeps custody, saves disk."""
    n = 0
    cutoff = time.time() - days * 86400
    if not SHADOW_CACHE.is_dir():
        return 0
    for p in SHADOW_CACHE.iterdir():
        if p.suffix == ".json" and p.stat().st_mtime < cutoff:
            subprocess.run(["gzip", "-6", str(p)], capture_output=True)
            n += 1
    return n


def hourly(st, tag):
    r = {}
    r["shadow_capture"] = run("shadow_capture", ["python3", "research/cbb_track_2026-11-30/shadow_capture.py", "--once"], 1200)
    # shadow_c1.py maps events via capture/event_game_map.json; refresh it when older than 3h so new slates map.
    emap = ROOT / "research/ncaab/capture/event_game_map.json"
    if (age_min(emap) or 1e9) > 180:
        r["event_map"] = run("build_event_map", ["python3", "research/ncaab/capture/build_event_map.py"], 1800, min_mem=3.3)
    r["c1_shadow"] = run("c1_shadow", ["python3", "research/ncaab/c1_shadow/shadow_c1.py"], 600)
    r["health"] = health()
    st.setdefault("last", {})["hourly"] = {"pt": now_pt().isoformat(), "tag": tag, **r}
    return r


def daily(st, tag):
    r = {}
    r["mr59"] = run("mr59_score", ["python3", str(MR59_DIR / "score.py")], 1800)
    try:
        s = json.loads((MR59_DIR / "score_forward.json").read_text())
        p = s.get("primary_3h", {})
        r["mr59_summary"] = {"status": s.get("status"), "n": p.get("n"), "games": p.get("games"), "dates": p.get("dates"),
                             "r": p.get("r"), "r_ci_game": p.get("r_ci_game"), "r_ci_date": p.get("r_ci_date"),
                             "by_date": p.get("by_date"), "unsettled_3h": s.get("counts_3h", {}).get("unsettled")}
    except Exception as e:
        r["mr59_summary"] = {"error": repr(e)}
    # snapshot the frozen scorer output per day (tiny)
    try:
        snap = HERE / f"mr59_score_{now_pt().strftime('%Y-%m-%d')}.json"
        shutil.copyfile(MR59_DIR / "score_forward.json", snap)
    except Exception:
        pass
    r["gz_cache_files"] = compress_old_shadow_cache()
    st.setdefault("last", {})["daily"] = {"pt": now_pt().isoformat(), "tag": tag, **r}
    return r


def nightly(st, tag):
    r = {}
    if disk_free_gib() < 5:
        r["leg_grid_refresh"] = {"skipped": "low_disk", "free_gib": round(disk_free_gib(), 1)}
        log("SKIP leg_grid_refresh: low disk")
    else:
        r["leg_grid_refresh"] = run("leg_grid_refresh", ["python3", "research/ncaab/leg_grid/ncaab_leg_grid.py", "--refresh"], 3600, min_mem=3.5)
    st.setdefault("last", {})["nightly"] = {"pt": now_pt().isoformat(), "tag": tag, **r}
    return r


def write_status(st):
    out = {"updated_pt": now_pt().isoformat(), "pid": os.getpid(), "mem_avail_gib": round(mem_avail_gib(), 2),
           "workspace_free_gib": round(disk_free_gib(), 1), "done": st.get("done", {}), "last": st.get("last", {})}
    STATUS.write_text(json.dumps(out, indent=1, default=str))
    rotate(HISTORY, cap=500_000, keep=1)
    with HISTORY.open("a") as f:
        f.write(json.dumps({"pt": out["updated_pt"], "done": out["done"]}, default=str) + "\n")


def tick(st, force_catchup=False):
    now = now_pt()
    today = now.strftime("%Y-%m-%d")
    done = st.setdefault("done", {})
    changed = False
    if force_catchup:
        log("CATCHUP start (Dec 24-28 gap)")
        hourly(st, "catchup")
        daily(st, "catchup")
        nightly(st, "catchup")
        if 7 <= now.hour <= 22:
            done["hourly"] = now.strftime("%Y-%m-%dT%H")
        if now.hour >= 8:
            done["daily"] = today
        if now.hour >= 21:
            done["nightly"] = today
        log("CATCHUP done")
        changed = True
    else:
        slot = now.strftime("%Y-%m-%dT%H")
        if 7 <= now.hour <= 22 and done.get("hourly") != slot:
            hourly(st, slot)
            done["hourly"] = slot
            changed = True
        if now.hour >= 8 and done.get("daily") != today:
            daily(st, today)
            done["daily"] = today
            changed = True
        if now.hour >= 21 and done.get("nightly") != today:
            nightly(st, today)
            done["nightly"] = today
            changed = True
    if changed:
        save_state(st)
        write_status(st)
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--catchup", action="store_true", help="run hourly+daily+nightly once now")
    ap.add_argument("--once", action="store_true", help="evaluate schedule once")
    a = ap.parse_args()
    HERE.mkdir(parents=True, exist_ok=True)
    if a.catchup and not a.loop:
        st = load_state()
        tick(st, force_catchup=True)
        return 0
    if a.once:
        tick(load_state())
        return 0
    lockf = open(LOCK, "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("cbb loop already running", file=sys.stderr)
        return 0
    PIDF.write_text(str(os.getpid()) + "\n")
    log(f"loop start pid={os.getpid()}")
    if a.catchup:
        tick(load_state(), force_catchup=True)
    while True:
        try:
            tick(load_state())
        except Exception as e:  # never die on a tick error
            log(f"ERROR tick {e!r}")
        time.sleep(60)


if __name__ == "__main__":
    sys.exit(main() or 0)

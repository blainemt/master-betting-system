#!/usr/bin/env python3
"""Make sure every core-sport prop forecast is fresh before the 4:30 AM and 3:25 PM PT ladders.

Why: nba_injury_scheduler.py only refreshes 75 minutes before a tip cluster, and no process on the
box was scheduled to build NBA or NHL forecasts before 4:30 AM. This fills that gap.

  python3 research/live_snipe/ensure_forecasts.py            # check only (default)
  python3 research/live_snipe/ensure_forecasts.py --run      # refresh stale sports, then build the pool
  python3 research/live_snipe/ensure_forecasts.py --loop     # run at 3:45 AM and 2:55 PM PT daily

Exit code 1 means at least one sport with games today has no fresh forecast. The v2 placer then
excludes that sport's props instead of pricing them from nothing.
"""
import argparse, glob, json, subprocess, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PT = ZoneInfo("America/Los_Angeles")
SLOTS = ((3, 45), (14, 55))
MAX_AGE_H = 2.0
SKIP = ("No regular-season games", "No dated NHL games", "No pre-game events remain")


def _ts(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else None
    except ValueError:
        return None


def status(sport, day, root=ROOT, now=None, max_age_h=MAX_AGE_H):
    now = now or datetime.now(timezone.utc)
    files = [f for f in glob.glob(str(Path(root) / "data/predictions" / ("%s_%s*.json" % (sport, day))))
             if not f.endswith(".provenance.json")]
    if not files:
        return {"sport": sport, "fresh": False, "why": "missing"}
    f = max(files, key=lambda x: Path(x).stat().st_mtime)
    try:
        d = json.loads(Path(f).read_text())
    except (OSError, ValueError):
        return {"sport": sport, "fresh": False, "why": "unreadable", "file": f}
    t = _ts(d.get("generated"))
    inj = _ts(d.get("fetched_at")) if sport == "nba" else t
    if not d.get("players") or t is None or inj is None:
        return {"sport": sport, "fresh": False, "why": "empty or undated", "file": f}
    age = (now - min(t, inj)).total_seconds() / 3600
    return {"sport": sport, "fresh": age <= max_age_h, "age_h": round(age, 2), "players": len(d["players"]),
            "file": f, "why": "" if age <= max_age_h else "stale"}


def ensure(day, run=False, root=ROOT, sports=("nba", "nhl"), runner=subprocess.run):
    res = []
    for s in sports:
        st = status(s, day, root)
        if run and not st["fresh"]:
            cur = Path(root) / "data/predictions" / ("%s_%s.json" % (s, day))
            if cur.exists():
                arc = cur.parent / "archive"
                arc.mkdir(exist_ok=True)
                (arc / ("%s_%s_pre%d.json" % (s, day, int(cur.stat().st_mtime)))).write_bytes(cur.read_bytes())
            for _ in range(2):
                try:
                    r = runner([sys.executable, "models/v2/%s/predict_daily.py" % s, "--date", day],
                               cwd=str(root), capture_output=True, text=True, timeout=900)
                    out, rc = (r.stdout or "") + (r.stderr or ""), r.returncode
                except (OSError, subprocess.TimeoutExpired) as e:
                    out, rc = str(e), 1
                if rc == 0 or any(k in out for k in SKIP):
                    break
            if rc and any(k in out for k in SKIP):
                st = {"sport": s, "fresh": True, "why": "no games"}
            else:
                st = status(s, day, root)
                if rc:
                    st.update(fresh=False, why="predict_daily failed: " + out[-300:])
        res.append(st)
    ok = all(x["fresh"] for x in res)
    doc = {"slate": day, "checked_pt": datetime.now(PT).isoformat(timespec="seconds"), "ok": ok, "sports": res}
    if run:
        cmd = [sys.executable, "research/live_snipe/prewarm_pool.py", "--date", day, "--all-rungs",
               "--min-price", "0.85", "--max-price", "0.98", "--max-spread", "0.08"]
        try:
            r = runner(cmd, cwd=str(root), capture_output=True, text=True, timeout=600)
            doc["pool_ok"] = r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            doc["pool_ok"] = False
        doc["ok"] = ok = ok and doc["pool_ok"]
        out_p = Path(root) / "data/prewarm_pool/all_rungs/readiness.json"
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(doc, indent=1))
    return doc


def next_slot(now):
    for add in (0, 1):
        d = (now + timedelta(days=add)).date()
        for h, m in SLOTS:
            t = datetime(d.year, d.month, d.day, h, m, tzinfo=PT)
            if t > now:
                return t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--loop", action="store_true")
    a = ap.parse_args(argv)
    while a.loop:
        t = next_slot(datetime.now(PT))
        while (left := (t - datetime.now(PT)).total_seconds()) > 0:
            time.sleep(min(left, 300))
        print(json.dumps(ensure(t.date().isoformat(), run=True)), flush=True)
    doc = ensure(a.date or datetime.now(PT).date().isoformat(), run=a.run)
    print(json.dumps(doc, indent=1))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

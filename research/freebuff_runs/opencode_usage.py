#!/usr/bin/env python3
"""OpenCode Go Plus usage gate (shared by opencode_daemon.py, run_opencode.py, opencode_cron.py).

Ground truth: GET https://opencode.ai/zen/go/v1/usage (Bearer OPENCODE_API_KEY from env; the key is never
printed, logged or written). Returns rolling (5h block) / weekly / monthly percent + resetsAt.
Fallback when the endpoint fails: local spend from ~/.local/share/opencode/opencode.db (opened ?mode=ro)
divided by the calibrated caps in opencode_budget.json.
Auto-tighten: if a 429 / rate-limit / quota error appears in any logs/opencode_*.log within 30 min, the gate
holds and the 5h $ cap in opencode_budget.json is tightened to the spend observed at that moment.
Writes live numbers to logs/opencode_usage.json. CLI: python3 opencode_usage.py [--refresh]
"""
import glob, json, os, re, sqlite3, sys, time, urllib.request
from datetime import datetime, timezone

BASE = "/workspace/master-betting/research/freebuff_runs"
LOGS = os.path.join(BASE, "logs")
USAGE_JSON = os.path.join(LOGS, "opencode_usage.json")
BUDGET_JSON = os.path.join(BASE, "opencode_budget.json")
DB = os.path.expanduser("~/.local/share/opencode/opencode.db")
URL = "https://opencode.ai/zen/go/v1/usage"
LIMIT_RE = re.compile(r"rate.?limit|quota|usage limit|\b429\b|too many requests|limit exceeded", re.I)

# Gate thresholds (percent of the provider's window)
ROLL_HOLD, ROLL_RESUME, ROLL_HARD = 75.0, 65.0, 95.0
WEEK_HOLD, WEEK_RESUME = 80.0, 75.0
MONTH_HOLD = 85.0
PACE_SLACK = 20.0  # weekly/monthly % may run at most this far ahead of elapsed-time pace


def _now():
    return time.time()


def load_json(p, default=None):
    try:
        return json.load(open(p))
    except Exception:
        return default


def save_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp.%d" % os.getpid()
    json.dump(obj, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, p)


def fetch_remote(timeout=15):
    key = os.environ.get("OPENCODE_API_KEY")
    if not key:
        return None, "no_key_in_env"
    req = urllib.request.Request(URL, headers={"Authorization": "Bearer " + key, "User-Agent": "mb-usage-gate/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode()).get("usage"), None
    except Exception as e:  # never include headers/key in error text
        return None, type(e).__name__ + ":" + str(getattr(e, "code", ""))


def db_spend(since_ms_5h=None):
    """Local spend from opencode.db (read-only). Returns dict with 5h/7d cost + tokens by model."""
    now_ms = _now() * 1000
    out = {"cost_5h": 0.0, "cost_7d": 0.0, "tokens_5h": 0, "tokens_7d": 0, "by_model_5h": {}, "ok": False}
    try:
        c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
        rows = c.execute("select time_created, data from message where time_created > ?", (now_ms - 7 * 86400e3,)).fetchall()
        c.close()
    except Exception as e:
        out["error"] = type(e).__name__
        return out
    start5 = since_ms_5h if since_ms_5h else now_ms - 5 * 3600e3
    for tc, d in rows:
        try:
            j = json.loads(d)
        except Exception:
            continue
        if j.get("role") != "assistant":
            continue
        cost = j.get("cost") or 0.0
        t = j.get("tokens") or {}
        ca = t.get("cache") or {}
        tok = t.get("input", 0) + t.get("output", 0) + t.get("reasoning", 0) + ca.get("read", 0) + ca.get("write", 0)
        out["cost_7d"] += cost
        out["tokens_7d"] += tok
        if tc >= start5:
            out["cost_5h"] += cost
            out["tokens_5h"] += tok
            m = out["by_model_5h"].setdefault(j.get("modelID") or "?", {"steps": 0, "cost": 0.0, "tokens": 0})
            m["steps"] += 1; m["cost"] += cost; m["tokens"] += tok
    for m in out["by_model_5h"].values():
        m["cost"] = round(m["cost"], 4)
        m["cost_per_step"] = round(m["cost"] / max(1, m["steps"]), 5)
    out["cost_5h"] = round(out["cost_5h"], 4); out["cost_7d"] = round(out["cost_7d"], 4)
    out["ok"] = True
    return out


def limit_seen(minutes=30):
    cutoff = _now() - minutes * 60
    hits = []
    for p in glob.glob(os.path.join(LOGS, "opencode_*.log")):
        try:
            if os.path.getmtime(p) < cutoff:
                continue
            with open(p, "rb") as f:
                f.seek(max(0, os.path.getsize(p) - 200000))
                tail = f.read().decode(errors="replace")
        except Exception:
            continue
        for line in tail.splitlines():
            if ('"type":"error"' in line or "error.error=" in line) and LIMIT_RE.search(line):
                hits.append(os.path.basename(p))
                break
    st = load_json(USAGE_JSON, {}) or {}
    marked = st.get("limit_marked_ts", 0)
    if marked and marked >= cutoff:
        hits.append("marked")
    return hits


def mark_limit(source="runner"):
    st = load_json(USAGE_JSON, {}) or {}
    st["limit_marked_ts"] = _now(); st["limit_marked_by"] = source
    save_json(USAGE_JSON, st)


def _pace(resets_at_iso, period_s):
    try:
        reset = datetime.fromisoformat(resets_at_iso.replace("Z", "+00:00")).timestamp()
        return max(0.0, min(1.0, 1 - (reset - _now()) / period_s))
    except Exception:
        return None


def get_usage(max_age=60, force=False):
    prev = load_json(USAGE_JSON, {}) or {}
    if not force and prev.get("ts") and _now() - prev["ts"] < max_age and prev.get("rolling_pct") is not None:
        return prev
    budget = load_json(BUDGET_JSON, {}) or {}
    remote, err = fetch_remote()
    spend = db_spend()
    cap5 = budget.get("cap_5h_usd") or 13.5
    cap7 = budget.get("cap_7d_usd_est") or cap5 * 2.5
    u = dict(prev)
    u.update(ts=_now(), updated_pt=time.strftime("%Y-%m-%d %H:%M:%S %Z"), db=spend, remote_error=err,
             cap_5h_usd=cap5, cap_7d_usd_est=cap7)
    if remote:
        r, w, m = remote.get("rolling") or {}, remote.get("weekly") or {}, remote.get("monthly") or {}
        u.update(source="opencode_usage_endpoint", rolling_pct=r.get("percent"), rolling_resets=r.get("resetsAt"),
                 rolling_status=r.get("status"), weekly_pct=w.get("percent"), weekly_resets=w.get("resetsAt"),
                 weekly_status=w.get("status"), monthly_pct=m.get("percent"), monthly_resets=m.get("resetsAt"),
                 monthly_status=m.get("status"))
        u["weekly_pace_pct"] = None if _pace(w.get("resetsAt", ""), 7 * 86400) is None else round(100 * _pace(w.get("resetsAt", ""), 7 * 86400), 1)
        u["monthly_pace_pct"] = None if _pace(m.get("resetsAt", ""), 30 * 86400) is None else round(100 * _pace(m.get("resetsAt", ""), 30 * 86400), 1)
    else:
        u.update(source="local_db_estimate", rolling_pct=round(100 * spend["cost_5h"] / cap5, 1) if spend["ok"] else prev.get("rolling_pct"),
                 weekly_pct=round(100 * spend["cost_7d"] / cap7, 1) if spend["ok"] else prev.get("weekly_pct"))
    hits = limit_seen()
    u["limit_seen_30m"] = hits
    if hits and spend["ok"] and spend["cost_5h"] > 0 and spend["cost_5h"] < cap5:
        budget["cap_5h_usd"] = round(spend["cost_5h"], 3)
        budget.setdefault("tighten_events", []).append({"pt": u["updated_pt"], "new_cap_5h_usd": budget["cap_5h_usd"], "hits": hits})
        save_json(BUDGET_JSON, budget)
    save_json(USAGE_JSON, u)
    return u


def gate(kind="claim", max_age=60, roll_hold=None, roll_resume=None):
    """Returns (ok, reason, usage). Hysteresis: once holding, stay held until rolling < resume."""
    u = get_usage(max_age=max_age)
    rh = roll_hold if roll_hold is not None else ROLL_HOLD
    rr = roll_resume if roll_resume is not None else ROLL_RESUME
    rp, wp, mp = u.get("rolling_pct"), u.get("weekly_pct"), u.get("monthly_pct")
    hk = "holding_" + kind
    holding = bool(u.get(hk))
    reasons = []
    if u.get("limit_seen_30m"):
        reasons.append("limit_error_seen_30m")
    if rp is None:
        reasons.append("usage_unknown")
    else:
        if rp >= rh or (holding and rp >= rr):
            reasons.append("rolling_5h=%s%% (hold>=%s resume<%s)" % (rp, rh, rr))
    if wp is not None:
        if wp >= WEEK_HOLD or (holding and wp >= WEEK_RESUME and "weekly" in str(u.get(hk + "_reason"))):
            reasons.append("weekly=%s%%" % wp)
        pace = u.get("weekly_pace_pct")
        if pace is not None and wp >= 40 and wp > pace + PACE_SLACK:
            reasons.append("weekly_ahead_of_pace %s%%>%s%%+%s" % (wp, pace, PACE_SLACK))
    if mp is not None:
        if mp >= MONTH_HOLD:
            reasons.append("monthly=%s%%" % mp)
        pace = u.get("monthly_pace_pct")
        if pace is not None and mp >= 40 and mp > pace + PACE_SLACK:
            reasons.append("monthly_ahead_of_pace")
    ok = not reasons
    u[hk] = not ok
    u[hk + "_reason"] = "; ".join(reasons)
    save_json(USAGE_JSON, u)
    return ok, "; ".join(reasons), u


def hard_stop():
    u = get_usage(max_age=60)
    rp = u.get("rolling_pct") or 0
    return rp >= ROLL_HARD or bool(u.get("limit_seen_30m")), u


if __name__ == "__main__":
    u = get_usage(force="--refresh" in sys.argv)
    keep = {k: u.get(k) for k in ("updated_pt", "source", "rolling_pct", "rolling_resets", "weekly_pct", "weekly_pace_pct",
                                  "weekly_resets", "monthly_pct", "monthly_resets", "limit_seen_30m", "cap_5h_usd", "remote_error")}
    keep["db_cost_5h"] = u["db"].get("cost_5h"); keep["db_cost_7d"] = u["db"].get("cost_7d")
    print(json.dumps(keep, indent=1))

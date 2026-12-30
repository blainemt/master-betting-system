#!/usr/bin/env python3
"""CoS-111 Runpod-first heavy-compute budget gate (stdlib only).

CLI:
  runpod_budget.py status [--refresh]   print cached/live budget state
  runpod_budget.py route                print runpod or agent37
  runpod_budget.py record-connector --balance 16.22 --spend-per-hour 0.59 --spent 33.24

Runpod is exhausted at balance <= $2, at the Dec 26 $75 cumulative spend cap,
or on credit/quota errors. Check failures route to Agent37.
"""
from __future__ import annotations

import argparse, contextlib, fcntl, json, math, os, re, subprocess, sys, tempfile, time
import urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
BASE = Path(os.environ.get("RUNPOD_BUDGET_DIR", str(ROOT / "research/runpod_gpu")))
STATE = BASE / "runpod_budget_state.json"
CONNECTOR = BASE / "runpod_connector_balance.json"
LOCK = BASE / "runpod_budget.lock"
SWITCH_LOG = BASE / "runpod_budget_switches.jsonl"

BALANCE_FLOOR_USD = 2.0
SPEND_CAP_USD = 75.0
TTL_SECONDS = 180
ERROR_TTL_SECONDS = 120
SSH_KEY = "/workspace/runpod_gpu_keys/id_ed25519_runpod"
BILLING_START = "2026-12-27T00:00:00Z"  # Dec 26 4 PM PT, before the DAWG directive
KEY_FILES = [
    Path("/home/box/.runpod_api_key"),
    Path("/home/box/.config/mb_secrets/runpod.env"),
    Path("/home/box/.runpod/config.toml"),
]

CREDIT_RE = re.compile(
    r"insufficient[\s_-]*(?:balance|credit|credits|funds)|not enough[\s_-]*(?:credit|credits|funds|balance)|"
    r"out of credits?|no credits?|(?:credit|credits|balance)[\s_-]*(?:exhausted|depleted)|"
    r"quota[\s_-]*(?:exceeded|exhausted)|exceeded.{0,20}quota|payment required|"
    r"spending limit|spend limit exceeded|billing limit", re.I)


class CheckError(RuntimeError):
    pass


def iso(t=None):
    return datetime.fromtimestamp(time.time() if t is None else t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_json(path, default=None):
    try:
        d = json.loads(Path(path).read_text())
        return d if isinstance(d, dict) else ({} if default is None else default)
    except (OSError, ValueError):
        return {} if default is None else default


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".runpod-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)


@contextlib.contextmanager
def locked():
    BASE.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def number(v):
    if isinstance(v, bool):
        raise CheckError("invalid numeric value")
    x = float(v)
    if not math.isfinite(x):
        raise CheckError("invalid numeric value")
    return x


def is_credit_error(error, status=None):
    return status == 402 or bool(CREDIT_RE.search(str(error or "")))


def api_key():
    key = os.environ.get("RUNPOD_API_KEY", "").strip()
    if key:
        return key
    for p in KEY_FILES:
        try:
            text = p.read_text()
        except OSError:
            continue
        if p.name == ".runpod_api_key" and text.strip():
            return text.strip()
        m = re.search(r'''(?m)^\s*(?:export\s+)?(?:RUNPOD_API_KEY|apikey|api_key)\s*=\s*["']?([^"'\s]+)''', text)
        if m:
            return m.group(1)
    return None


def pod():
    d = read_json(ROOT / "research/compute_lanes_gb175/watchdog_state.json").get("runpod") or {}
    return {
        "pod_id": str(d.get("pod_id") or "tnxn88y9pb1y45"),
        "host": str(d.get("host") or "194.68.245.204"),
        "port": int(d.get("port") or 22134),
    }


def ssh_command(rp=None):
    rp = rp or pod()
    return ["ssh", "-o", "BatchMode=yes", "-i", SSH_KEY, "-p", str(rp["port"]),
            "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
            "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=10",
            "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3",
            "root@" + rp["host"]]


def request(url, key, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json",
                                          "User-Agent": "master-betting-runpod-budget/1"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read(4000).decode(errors="replace")
        if is_credit_error(detail, e.code):
            raise CheckError("credit_or_quota_error: quota exceeded (HTTP %d)" % e.code) from None
        raise CheckError("Runpod API HTTP %d" % e.code) from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise CheckError("Runpod API check failed: " + type(e).__name__) from None


def fetch_api(key, previous, connector):
    q = "query { myself { clientBalance currentSpendPerHr spendLimit } }"
    d = request("https://api.runpod.io/graphql", key, {"query": q})
    if not isinstance(d, dict):
        raise CheckError("unexpected Runpod response")
    errors = d.get("errors") or []
    if errors:
        msg = " ".join(str(e.get("message", "")) for e in errors if isinstance(e, dict))
        if is_credit_error(msg):
            raise CheckError("credit_or_quota_error: quota exceeded")
        raise CheckError("Runpod GraphQL returned an error")
    me = (d.get("data") or {}).get("myself")
    if not isinstance(me, dict):
        raise CheckError("Runpod response has no account data")
    balance = number(me["clientBalance"])
    rate = number(me.get("currentSpendPerHr") or 0)

    # Estimate cumulative spend from observed balance decreases, seeded by the
    # last authoritative billing snapshot. Top-ups never reduce recorded spend.
    anchors = []
    if previous.get("last_observed_at") is not None:
        anchors.append((float(previous["last_observed_at"]), previous.get("last_observed_balance_usd"),
                        previous.get("last_observed_spent_usd")))
    if connector:
        anchors.append((float(connector["recorded_at"]), connector.get("balance_usd"), connector.get("spent_usd")))
    anchors = [a for a in anchors if a[1] is not None and a[2] is not None]
    spent = 0.0
    if anchors:
        _, old_balance, old_spent = max(anchors, key=lambda a: a[0])
        spent = number(old_spent) + max(0.0, number(old_balance) - balance)
    prior_max = [number(a[2]) for a in anchors]
    if prior_max:
        spent = max(spent, max(prior_max))

    billing_source = "observed_balance_changes"
    try:
        from urllib.parse import urlencode
        params = urlencode({"bucketSize": "day", "startTime": BILLING_START, "endTime": iso()})
        rows = request("https://rest.runpod.io/v1/billing/pods?" + params, key)
        if isinstance(rows, dict):
            rows = rows.get("records", rows.get("data"))
        if isinstance(rows, list) and rows:
            billed = 0.0
            for row in rows:
                amount = row.get("totalAmount", row.get("amount"))
                if amount is None:
                    raise CheckError("billing row has no amount")
                billed += number(amount)
            spent = max(spent, billed)
            billing_source = "runpod_billing_api"
    except CheckError as e:
        if is_credit_error(e):
            raise
        # The balance itself was read successfully; retain observed spend tracking.
    return {"source": "runpod_api", "balance_usd": balance, "spend_per_hour_usd": rate,
            "spent_usd": spent, "spend_source": billing_source, "estimated": False}


def fetch_connector(connector):
    if not connector:
        raise CheckError("RUNPOD_API_KEY is not configured and no connector balance is recorded")
    now = time.time()
    recorded = number(connector["recorded_at"])
    balance0 = number(connector["balance_usd"])
    rate = number(connector["spend_per_hour_usd"])
    spent0 = number(connector.get("spent_usd", 0))
    used = max(0.0, now - recorded) / 3600.0 * max(0.0, rate)
    balance = balance0 - used
    result = {"source": "connector_estimate", "balance_usd": round(balance, 6),
              "spend_per_hour_usd": rate, "spent_usd": round(spent0 + used, 6),
              "spend_source": "connector_billing_plus_elapsed_cost", "estimated": True,
              "connector_recorded_at": iso(recorded)}
    if balance <= BALANCE_FLOOR_USD or result["spent_usd"] >= SPEND_CAP_USD:
        return result
    try:
        args = ssh_command()
        args.insert(1, "-n")
        p = subprocess.run(args + ["echo RUNPOD_SSH_OK"], capture_output=True, text=True, timeout=18)
    except (OSError, subprocess.SubprocessError) as e:
        raise CheckError("Runpod pod check failed: " + type(e).__name__) from None
    if p.returncode != 0 or "RUNPOD_SSH_OK" not in p.stdout:
        if is_credit_error(p.stderr):
            raise CheckError("credit_or_quota_error: quota exceeded")
        raise CheckError("Runpod pod is unreachable")
    return result


def save_decision(previous, state):
    old = previous.get("provider")
    new = state["provider"]
    if old != new:
        entry = {"at": iso(), "from": old, "to": new, "reason": state.get("reason"),
                 "balance_usd": state.get("balance_usd"), "spent_usd": state.get("spent_usd"),
                 "source": state.get("source")}
        with open(SWITCH_LOG, "a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        print("CoS-111 compute switch: %s -> %s (%s)" % (old or "initial", new, state.get("reason")),
              file=sys.stderr, flush=True)
        state["switched_at"] = entry["at"]
    else:
        state["switched_at"] = previous.get("switched_at")
    write_json(STATE, state)
    return state


def evaluate(previous, info, now):
    balance = number(info["balance_usd"])
    spent = number(info["spent_usd"])
    reason = "runpod_available"
    exhausted = False
    if spent >= SPEND_CAP_USD:
        exhausted, reason = True, "spend_cap_reached"
    elif balance <= BALANCE_FLOOR_USD:
        exhausted, reason = True, "balance_at_or_below_floor"
    elif float(previous.get("credit_hold_until") or 0) > now:
        # A newer top-up clears a credit error; otherwise wait for the hold to expire.
        old_balance = previous.get("credit_error_balance_usd")
        if old_balance is None or balance <= float(old_balance) + 0.01:
            exhausted, reason = True, "credit_or_quota_error"
    state = dict(info)
    state.update({"provider": "agent37" if exhausted else "runpod", "exhausted": exhausted,
                  "reason": reason, "checked_at": now, "checked_at_utc": iso(now),
                  "ttl_seconds": TTL_SECONDS, "balance_floor_usd": BALANCE_FLOOR_USD,
                  "spend_cap_usd": SPEND_CAP_USD,
                  "last_observed_at": now, "last_observed_balance_usd": balance,
                  "last_observed_spent_usd": spent})
    if reason == "credit_or_quota_error":
        state["credit_hold_until"] = previous.get("credit_hold_until")
        state["credit_error_balance_usd"] = previous.get("credit_error_balance_usd")
    return state


def get_state(force=False):
    previous = {}
    try:
        with locked():
            previous = read_json(STATE)
            connector = read_json(CONNECTOR)
            now = time.time()
            checked = float(previous.get("checked_at") or 0)
            ttl = float(previous.get("ttl_seconds") or TTL_SECONDS)
            fresh = 0 <= now - checked < ttl
            if connector and float(connector.get("recorded_at") or 0) > checked:
                fresh = False
            key = api_key()
            if key and previous.get("source") == "connector_estimate":
                fresh = False
            if not key and previous.get("source") == "runpod_api":
                fresh = False
            if fresh and previous.get("provider") == "runpod":
                projected = float(previous.get("balance_usd") or 0) - (
                    (now - checked) / 3600.0 * float(previous.get("spend_per_hour_usd") or 0))
                projected_spent = float(previous.get("spent_usd") or 0) + (
                    (now - checked) / 3600.0 * float(previous.get("spend_per_hour_usd") or 0))
                if projected <= BALANCE_FLOOR_USD or projected_spent >= SPEND_CAP_USD:
                    fresh = False
            if fresh and not force and previous.get("provider") in ("runpod", "agent37"):
                return previous
            try:
                info = fetch_api(key, previous, connector) if key else fetch_connector(connector)
                state = evaluate(previous, info, time.time())
            except Exception as e:
                credit = is_credit_error(e)
                detail = str(e) if isinstance(e, CheckError) else type(e).__name__
                state = {"provider": "agent37", "exhausted": credit,
                         "reason": "credit_or_quota_error" if credit else "check_error",
                         "error": detail, "source": "runpod_api" if key else "connector_estimate",
                         "balance_usd": None, "checked_at": time.time(), "checked_at_utc": iso(),
                         "ttl_seconds": ERROR_TTL_SECONDS, "balance_floor_usd": BALANCE_FLOOR_USD,
                         "spend_cap_usd": SPEND_CAP_USD}
                for k in ("last_observed_at", "last_observed_balance_usd", "last_observed_spent_usd",
                          "credit_hold_until", "credit_error_balance_usd"):
                    if k in previous:
                        state[k] = previous[k]
            return save_decision(previous, state)
    except Exception as e:
        return {"provider": "agent37", "exhausted": False, "reason": "check_error",
                "error": type(e).__name__, "balance_usd": None}


def select_provider(force=False):
    try:
        return "runpod" if get_state(force=force).get("provider") == "runpod" else "agent37"
    except Exception:
        return "agent37"


def report_error(error, status=None):
    """Record a launch/execution error. Returns True if routing was switched."""
    credit = is_credit_error(error, status)
    if not credit:
        return False
    try:
        with locked():
            previous = read_json(STATE)
            now = time.time()
            state = dict(previous)
            balance = previous.get("balance_usd")
            if balance is None:
                balance = previous.get("last_observed_balance_usd")
            state.update({"provider": "agent37", "exhausted": True, "reason": "credit_or_quota_error",
                          "checked_at": now, "checked_at_utc": iso(now), "ttl_seconds": TTL_SECONDS,
                          "credit_hold_until": now + TTL_SECONDS,
                          "credit_error_balance_usd": balance})
            save_decision(previous, state)
        return True
    except Exception:
        return True


def record_connector(balance, spend_per_hour, spent):
    with locked():
        data = {"recorded_at": time.time(), "balance_usd": number(balance),
                "spend_per_hour_usd": number(spend_per_hour), "spent_usd": number(spent)}
        write_json(CONNECTOR, data)
        # A fresh, authoritative connector reading should be evaluated against
        # cumulative spend, including any newer anchor.
        previous = read_json(STATE)
        if previous:
            previous.update({"last_observed_at": data["recorded_at"],
                             "last_observed_balance_usd": data["balance_usd"],
                             "last_observed_spent_usd": max(data["spent_usd"],
                                                           float(previous.get("last_observed_spent_usd") or 0))})
            previous["checked_at"] = 0
            write_json(STATE, previous)
    return get_state(force=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("status")
    s.add_argument("--refresh", action="store_true")
    sub.add_parser("route")
    r = sub.add_parser("record-connector")
    r.add_argument("--balance", type=float, required=True)
    r.add_argument("--spend-per-hour", type=float, required=True)
    r.add_argument("--spent", type=float, required=True, help="Cumulative Runpod spend since Dec 26 2026")
    a = ap.parse_args()
    if a.cmd == "route":
        print(select_provider())
    elif a.cmd == "record-connector":
        print(json.dumps(record_connector(a.balance, a.spend_per_hour, a.spent), indent=2, sort_keys=True))
    else:
        print(json.dumps(get_state(force=bool(getattr(a, "refresh", False))), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

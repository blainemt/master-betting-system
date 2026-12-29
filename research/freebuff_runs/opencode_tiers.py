#!/usr/bin/env python3
"""3-tier model routing for the OpenCode research daemon/runner (added Dec 16 2026).

Tier 1  go_plus           opencode-go/gpt-6-luna -> claude-haiku-5-5 -> gpt-5.6-luna (heavy grok-4.7 / gemini-4-argon
                          only with OPENCODE_ALLOW_HEAVY=1), while the Go Plus pacing gate allows it.
Tier 2  free_overflow     OpenCode $0 free models (verified Dec 16 2026 21:46-21:50 PT: tool call OK, cost 0,
                          Go Plus 5h/weekly/monthly usage unchanged at 64/25/12%).
Tier 3  deepseek_fallback deepseek/* via DEEPSEEK_API_KEY from env, only when Tier 1 is in pacing_hold AND Tier 2 is
                          exhausted/cooling, the DeepSeek balance is positive, and today's DeepSeek spend < $5.00.

Secrets: DEEPSEEK_API_KEY is read from the environment only to call DeepSeek's balance endpoint; it is never
printed, logged or written.
"""
import json, os, sqlite3, time, urllib.request
from datetime import datetime

BASE = "/workspace/master-betting/research/freebuff_runs"
LOGS = os.path.join(BASE, "logs")
USAGE_JSON = os.path.join(LOGS, "opencode_usage.json")
DS_JSON = os.path.join(LOGS, "deepseek_usage.json")
FREE_STATE = os.path.join(LOGS, "opencode_free_state.json")
DB = os.path.expanduser("~/.local/share/opencode/opencode.db")

GO_MODELS = ["opencode-go/gpt-6-luna", "opencode-go/claude-haiku-5-5", "opencode-go/gpt-5.6-luna"]
HEAVY_MODELS = ["opencode-go/grok-4.7", "opencode-go/gemini-4-argon"]

# Verified working with tool calls, $0 cost, no Go Plus usage change (Dec 16 2026).
FREE_MODELS = [
    "opencode/deepseek-v4.1-flash-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/hy4-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/nemotron-3.5-super-vl-free",
    "opencode/iceman-free",
    "opencode/flint-v1.1-free",
    "opencode/muse-ember-1.1-free",
]
FREE_MODELS_FAILED = {
    "opencode/tidepool-alpha-free": "400 Model is unavailable (Dec 16 2026 21:48 PT)",
    "opencode-go/iceman-contributor-free": "blocked: provider trains on request data (privacy setting)",
    # Removed from rotation Dec 26 2026 (docs audit): no longer listed by `opencode models`, and the
    # Dec 26 01:33 PT attempts failed with "Unexpected server error". Re-add if they reappear in the catalog.
    "opencode/subq-savant-1.4-free": "absent from `opencode models` catalog (Dec 26 2026 ~03:15 PT); server errors",
    "opencode-go/subq-savant-1.4-free": "absent from `opencode models` catalog (Dec 26 2026 ~03:15 PT); server errors",
}
DEEPSEEK_MODELS = ["deepseek/deepseek-flash", "deepseek/deepseek-v4-pro"]
# USD per 1M tokens (OpenCode model catalog, Dec 16 2026); used only if opencode.db records cost 0.
DS_PRICE = {"deepseek-flash": (0.15, 0.60, 0.003), "deepseek-v4-pro": (0.66, 1.98, 0.022)}
DS_DAILY_CAP_USD = 5.00
FREE_COOLDOWN_S = 30 * 60


def tier_of(model):
    if not model:
        return None
    if model.startswith("deepseek/"):
        return "deepseek_fallback"
    if model.endswith("-free"):
        return "free_overflow"
    return "go_plus"


def load_json(p, default=None):
    try:
        return json.load(open(p))
    except Exception:
        return default


def save_json(p, obj):
    tmp = p + ".tmp.%d" % os.getpid()
    json.dump(obj, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, p)


# ---------------- Tier 2 free-model health ----------------
def free_state():
    return load_json(FREE_STATE, {}) or {}


def free_available(now=None):
    now = now or time.time()
    st = free_state()
    return [m for m in FREE_MODELS if (st.get(m) or {}).get("cooldown_until", 0) <= now]


def mark_free_result(model, ok, reason=None):
    st = free_state()
    e = st.setdefault(model, {})
    e["last_pt"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    if ok:
        e["cooldown_until"] = 0
        e["ok_count"] = e.get("ok_count", 0) + 1
    else:
        e["cooldown_until"] = time.time() + FREE_COOLDOWN_S
        e["fail_count"] = e.get("fail_count", 0) + 1
        e["last_fail_reason"] = (reason or "")[:200]
    save_json(FREE_STATE, st)


def free_tier_exhausted():
    return not free_available()


# ---------------- Tier 3 DeepSeek guards ----------------
def deepseek_balance(max_age=900):
    """Returns dict(ok, is_available, total_balance, checked_pt). Never exposes the key."""
    st = load_json(DS_JSON, {}) or {}
    b = st.get("balance") or {}
    if b.get("checked_ts") and time.time() - b["checked_ts"] < max_age:
        return b
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        b = {"ok": False, "reason": "DEEPSEEK_API_KEY not in env"}
    else:
        req = urllib.request.Request("https://api.deepseek.com/user/balance",
                                     headers={"Authorization": "Bearer " + key, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode())
            infos = d.get("balance_infos") or []
            tot = sum(float(i.get("total_balance") or 0) for i in infos)
            b = {"ok": bool(d.get("is_available")) and tot > 0, "is_available": d.get("is_available"),
                 "total_balance_usd": tot}
        except Exception as e:
            b = {"ok": False, "reason": type(e).__name__ + ":" + str(getattr(e, "code", ""))}
    b["checked_ts"] = time.time()
    b["checked_pt"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    st["balance"] = b
    save_json(DS_JSON, st)
    return b


def deepseek_spend_today():
    """DeepSeek (provider 'deepseek') spend since local midnight, from opencode.db read-only."""
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000
    spend, steps, toks = 0.0, 0, 0
    try:
        c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
        rows = c.execute("select data from message where time_created >= ?", (midnight,)).fetchall()
        c.close()
    except Exception as e:
        return {"error": type(e).__name__, "spend_usd": None}
    for (d,) in rows:
        try:
            j = json.loads(d)
        except Exception:
            continue
        if j.get("role") != "assistant" or j.get("providerID") != "deepseek":
            continue
        t = j.get("tokens") or {}
        ca = t.get("cache") or {}
        pin, pout, pcr = DS_PRICE.get(j.get("modelID"), (0.66, 1.98, 0.022))
        est = ((t.get("input", 0) + ca.get("write", 0)) * pin + (t.get("output", 0) + t.get("reasoning", 0)) * pout
               + ca.get("read", 0) * pcr) / 1e6
        spend += max(float(j.get("cost") or 0), est)
        steps += 1
        toks += t.get("input", 0) + t.get("output", 0) + t.get("reasoning", 0) + ca.get("read", 0) + ca.get("write", 0)
    return {"spend_usd": round(spend, 4), "steps": steps, "tokens": toks, "day": datetime.now().strftime("%Y-%m-%d")}


def deepseek_allowed(force_balance=False):
    """(allowed, status_dict). Requires key, positive balance, and spend today < $5.00."""
    st = load_json(DS_JSON, {}) or {}
    bal = deepseek_balance(max_age=0 if force_balance else 900)
    sp = deepseek_spend_today()
    reasons = []
    if not os.environ.get("DEEPSEEK_API_KEY"):
        reasons.append("no_deepseek_key_in_env")
    if not bal.get("ok"):
        reasons.append("balance_unavailable_or_zero (is_available=%s total=%s)" % (bal.get("is_available"), bal.get("total_balance_usd")))
    if sp.get("spend_usd") is None or sp["spend_usd"] >= DS_DAILY_CAP_USD:
        reasons.append("daily_cap_reached_or_unknown")
    allowed = not reasons
    st = load_json(DS_JSON, {}) or {}
    st.update(daily_cap_usd=DS_DAILY_CAP_USD, spend_today=sp, balance=bal, allowed=allowed,
              blocked_reasons=reasons, models=DEEPSEEK_MODELS, updated_pt=time.strftime("%Y-%m-%d %H:%M:%S %Z"))
    save_json(DS_JSON, st)
    return allowed, st


# ---------------- routing status for logs/opencode_usage.json ----------------
def publish_status(active_tier, extra=None):
    u = load_json(USAGE_JSON, {}) or {}
    ds = load_json(DS_JSON, {}) or {}
    u["active_tier"] = active_tier
    u["verified_free_models"] = FREE_MODELS
    u["free_models_available_now"] = free_available()
    u["free_models_failed_tests"] = FREE_MODELS_FAILED
    u["deepseek"] = {"allowed": ds.get("allowed"), "blocked_reasons": ds.get("blocked_reasons"),
                     "daily_cap_usd": DS_DAILY_CAP_USD, "spend_today_usd": (ds.get("spend_today") or {}).get("spend_usd"),
                     "balance_usd": (ds.get("balance") or {}).get("total_balance_usd"),
                     "balance_is_available": (ds.get("balance") or {}).get("is_available")}
    if extra:
        u.update(extra)
    u["routing_updated_pt"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    save_json(USAGE_JSON, u)


def choose_overflow_tier():
    """Tier when Go Plus is in pacing_hold: free_overflow if any free model is not cooling, else deepseek if guarded-OK."""
    if free_available():
        return "free_overflow"
    ok, _ = deepseek_allowed()
    return "deepseek_fallback" if ok else None

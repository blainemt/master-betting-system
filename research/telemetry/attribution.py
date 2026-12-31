"""Agent attribution for credited telemetry results.

Explicit makers win. Route/role mappings are labelled inferred. Unknown makers are
always the literal value "unattributed" and never receive incentive credit.
"""
from __future__ import annotations

import os
import re

UNATTRIBUTED = "unattributed"
LANE_AGENTS = {
    "agent37": "Agent37 Fleet Lead",
    "daex": "DAEX Cloud Lead",
    "freebuff": "Freebuff",
    "runpod": "Runpod GPU Lead",
    "claude": "Claude Bridge",
}
SPORT_AGENTS = {
    "NBA": "NBA Specialist", "NFL": "NFL Specialist", "NHL": "NHL Specialist",
    "NCAAB": "NCAAB Specialist", "NCAAF": "NCAAF Specialist", "MLB": "MLB Specialist",
}
ALIASES = {
    "bet_placer": "Bet Placer", "bet-placer": "Bet Placer", "bet placer": "Bet Placer",
    "freebuff": "Freebuff", "agent37": "Agent37 Fleet Lead", "daex": "DAEX Cloud Lead",
    "runpod": "Runpod GPU Lead", "claude": "Claude Bridge", "grok bot": "Grok Bot",
    "blaine": "Blaine",
}


def normalize_agent(v):
    if not isinstance(v, str):
        return None
    s = v.strip().strip("*" + chr(96) + " ")
    if not s or s.lower() in ("unknown", "none", "null", "n/a", "unattributed", "unknown (receipt only)"):
        return None
    low = s.lower()
    # Kalshi receipts use 'maker' for a counterparty identifier, not one of our bots.
    if re.fullmatch(r'[0-9a-f]{16,}', low) or re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', low):
        return None
    if low in ALIASES:
        return ALIASES[low]
    if low.startswith("grok bot"):
        return "Grok Bot"
    if low.startswith("blaine manual"):
        return "Blaine"
    return s


def explicit_agent(d):
    if not isinstance(d, dict):
        return None, None
    for k in ("maker_agent", "maker", "agent", "bot", "owner_bot", "attributed_agent"):
        a = normalize_agent(d.get(k))
        if a:
            basis = d.get("agent_attribution") if k == "agent" and d.get("agent_attribution") else "explicit:" + k
            return a, basis
    f = d.get("features")
    if isinstance(f, dict):
        for k in ("maker_agent", "maker", "agent", "bot"):
            a = normalize_agent(f.get(k))
            if a:
                return a, "explicit:features." + k
    return None, None


def ticket_agent(d, source=None):
    a, basis = explicit_agent(d)
    if a:
        return a, basis
    p = (d or {}).get("placer")
    if isinstance(p, str) and p.strip():
        low = p.lower().strip()
        if low in ("bet_placer", "bet-placer", "bet placer"):
            return "Bet Placer", "explicit:placer"
        if low.startswith("grok bot"):
            return "Grok Bot", "explicit:placer"
        if low.startswith("blaine manual"):
            return "Blaine", "explicit:placer"
        if "fast_parlay_placer" in low:
            return "Bet Placer", "inferred:fast_parlay_placer"
        if re.search(r"^(bp\d+|dec\d+_hp)|/live_snipe/|_place|place_.*\.py|/place\.py", low):
            return "Bet Placer", "inferred:placement_script"
    if source == "hook:fast_parlay_placer":
        return "Bet Placer", "inferred:fast_parlay_placer"
    return UNATTRIBUTED, "unattributed"


def leg_agent(d):
    a, basis = explicit_agent(d)
    if a:
        return a, basis
    ms = str((d or {}).get("model_source") or (d or {}).get("prob_source") or "").lower()
    if ms == "live_ingame":
        return "Live-Game Model", "inferred:model_source"
    return UNATTRIBUTED, "unattributed"


def path_agent(path):
    p = str(path or "").lower()
    for token, agent in (
        ("freebuff", "Freebuff"), ("agent37", "Agent37 Fleet Lead"), ("daex", "DAEX Cloud Lead"),
        ("runpod", "Runpod GPU Lead"), ("claude_architect", "Claude Bridge"),
    ):
        if token in p:
            return agent, "inferred:lane_path"
    return UNATTRIBUTED, "unattributed"


def env_agent():
    a = normalize_agent(os.environ.get("TELEMETRY_AGENT"))
    return (a, "explicit:TELEMETRY_AGENT") if a else (UNATTRIBUTED, "unattributed")


def stamp(payload, agent_info):
    """Add agent fields without replacing an existing explicit attribution."""
    old, _ = explicit_agent(payload)
    if old and payload.get("agent"):
        return payload
    a, basis = agent_info if not old else explicit_agent(payload)
    payload["agent"] = a or UNATTRIBUTED
    payload["agent_attribution"] = basis
    return payload


SOURCE_PROCESSES = {
    "hook:fast_parlay_placer": "Bet Placer",
    "hook:prewarm_pool": "process:prewarm_pool",
    "hook:prewarm_pool_drop": "process:prewarm_pool",
    "hook:auto_grader": "process:auto_grader",
    "telemetry:auto_grade": "process:telemetry_auto_grade",
    "telemetry:box_enrichment": "process:telemetry_box_enrichment",
    "backfill:prewarm_pool": "process:prewarm_pool",
    "review:manager": "process:manager_review",
    "review:director": "process:director_review",
    "review:vp": "process:vp_review",
    "review:board": "process:board_review",
}


def process_agent(env):
    """Identify the known source or writing process of a newly written event."""
    p = env.get("payload") if isinstance(env.get("payload"), dict) else {}
    src = str(env.get("source") or p.get("source") or "")
    decision = str(p.get("decision") or "").lower()
    skipped = decision == "skipped" or src == "hook:prewarm_pool_drop"

    sa = normalize_agent(p.get("skip_agent"))
    if skipped and sa:
        return sa, "process:skip_decision"

    ea, eb = env_agent()

    if src.startswith("hook:compute:"):
        lane = src.split(":", 2)[2].lower()
        if lane in LANE_AGENTS:
            return LANE_AGENTS[lane], "process:compute_lane"
        return "process:" + (lane or "compute"), "process:source"

    if ea != UNATTRIBUTED and (skipped or env.get("event_type") != "outcome"):
        return ea, eb

    if src in SOURCE_PROCESSES:
        return SOURCE_PROCESSES[src], "process:" + src

    if src.startswith("hook:cashout") or src == "backfill:cashout_shadow_daemon":
        return "process:cashout_shadow_daemon", "process:" + src

    if src.startswith("review:"):
        return "process:" + src.split(":", 1)[1] + "_review", "process:" + src

    # Historical imports must identify the importing process rather than invent a maker.
    if src.startswith("backfill:"):
        return "process:" + src.replace(":", ".", 1), "process:" + src

    if src:
        safe = re.sub(r"[^A-Za-z0-9_.:/-]+", "_", src).strip("_")
        if safe and safe != "live":
            return "process:" + safe, "process:source"

    import sys
    from pathlib import PurePath
    argv0 = str((sys.argv or [""])[0] or "")
    name = PurePath(argv0).stem
    if name:
        return "process:" + name, "process:writer"
    return "process:telemetry", "process:writer"


def ensure_event_agent(env):
    """Guarantee attribution on a new event without changing historical files."""
    env = dict(env)
    p = dict(env.get("payload") or {})
    a = normalize_agent(p.get("agent"))
    if not a:
        a, b = process_agent(env)
        p["agent"] = a
        p["agent_attribution"] = b
    env["agent"] = p["agent"]
    env["payload"] = p
    return env

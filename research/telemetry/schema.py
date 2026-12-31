"""Schema definitions for research/telemetry (v1.0)."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from zoneinfo import ZoneInfo

SCHEMA_VERSION = "1.1"
PT = ZoneInfo("America/Los_Angeles")

EVENT_TYPES = frozenset({
    "candidate_leg",
    "leg_decision",
    "ticket",
    "fill",
    "cashout_shadow",
    "outcome",
    "model_run",
    "agent_action",
    "compute_usage",
    "research_test",
    "review_verdict",
})

_MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_TICKER_DATE_RE = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")


def now_pt() -> dt.datetime:
    return dt.datetime.now(PT)


def now_pt_iso() -> str:
    return now_pt().isoformat(timespec="seconds")


def day_from_ts(ts_pt: str | None) -> str:
    if ts_pt and len(ts_pt) >= 10 and ts_pt[4] == "-" and ts_pt[7] == "-":
        return ts_pt[:10]
    return now_pt().date().isoformat()


def slate_date_from_ticker(ticker: str | None) -> str | None:
    if not ticker:
        return None
    m = _TICKER_DATE_RE.search(str(ticker))
    if not m:
        return None
    mon = _MON.get(m.group(2))
    if not mon:
        return None
    return f"20{m.group(1)}-{mon:02d}-{int(m.group(3)):02d}"


def sport_from_ticker(ticker: str | None, sport: str | None = None) -> str:
    if sport:
        s = str(sport).upper().strip()
        if s in ("CBB", "NCAAMB", "NCAAM"):
            return "NCAAB"
        return s
    prefix = str(ticker or "").split("-")[0].upper()
    for key, val in (
        ("NCAAMB", "NCAAB"),
        ("NCAAB", "NCAAB"),
        ("NCAAF", "NCAAF"),
        ("NBA", "NBA"),
        ("NHL", "NHL"),
        ("NFL", "NFL"),
        ("MLB", "MLB"),
    ):
        if key in prefix:
            return val
    return "other"


def market_group_from_ticker(ticker: str | None, kind: str | None = None) -> str:
    prefix = str(ticker or "").split("-")[0].upper()
    k = str(kind or "").lower()
    if "PROT" in prefix or k in ("prop", "prot_prop", "player_prop"):
        return "player_prop" if "PROT" in prefix else "player_prop_unprotected"
    for ptag in ("1Q", "2Q", "3Q", "4Q", "1H", "2H", "1P", "2P", "3P"):
        if ptag in prefix:
            base = (
                "team_total" if prefix.endswith("TEAMTOTAL")
                else "game_total" if prefix.endswith("TOTAL")
                else "spread" if prefix.endswith("SPREAD")
                else "moneyline" if (prefix.endswith("GAME") or prefix.endswith(ptag))
                else "other"
            )
            return f"{ptag}_{base}"
    if prefix.endswith("TEAMTOTAL") or k == "team_total":
        return "team_total"
    if prefix.endswith("TOTAL") or k == "game_total":
        return "game_total"
    if prefix.endswith("SPREAD") or k == "spread":
        return "spread"
    if prefix.endswith("GAME") or k == "moneyline":
        return "moneyline"
    return k or "other"


def deterministic_id(event_type: str, *parts: object) -> str:
    raw = "|".join([event_type] + ["" if p is None else str(p) for p in parts])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


def build_envelope(
    event_type: str,
    payload: dict,
    *,
    ts_pt: str | None = None,
    slate_date: str | None = None,
    source: str | None = None,
    event_id: str | None = None,
) -> dict:
    if event_type not in EVENT_TYPES:
        raise ValueError(f"Unknown telemetry event_type: {event_type!r}")
    ts = ts_pt or payload.get("ts_pt") or now_pt_iso()
    day = day_from_ts(ts)
    sdate = slate_date or payload.get("slate_date") or slate_date_from_ticker(payload.get("ticker") or payload.get("market_ticker"))
    src = source or payload.get("source") or "live"
    eid = event_id or payload.get("event_id")
    if not eid:
        eid = hashlib.sha1(
            f"{event_type}|{ts}|{src}|{json.dumps(payload, sort_keys=True, default=str)}".encode("utf-8")
        ).hexdigest()[:24]
    payload = dict(payload)
    from .attribution import (UNATTRIBUTED, LANE_AGENTS, env_agent, explicit_agent,
                              leg_agent, path_agent, ticket_agent)
    agent, basis = explicit_agent(payload)
    if not agent:
        if event_type in ("ticket", "fill"):
            agent, basis = ticket_agent(payload, src)
        elif event_type == "compute_usage" and str(payload.get("lane") or "").lower() in LANE_AGENTS:
            agent, basis = LANE_AGENTS[str(payload["lane"]).lower()], "inferred:lane_owner"
        elif event_type == "research_test":
            agent, basis = path_agent(payload.get("ledger_path"))
        elif event_type == "candidate_leg":
            agent, basis = leg_agent(payload)
        if not agent and event_type not in ("outcome",):
            a, b = env_agent()
            if a != UNATTRIBUTED:
                agent, basis = a, b
    payload["agent"] = agent or UNATTRIBUTED
    payload["agent_attribution"] = basis if agent else (basis or "unattributed")
    # Preserve explicit tips and recording time for auditing future pregame snapshots.
    if event_type == "candidate_leg" and not payload.get("timestamp_verified") and str(src).startswith("hook:"):
        payload["timestamp_verified"] = True
    return {
        "schema_version": SCHEMA_VERSION,
        "event_id": eid,
        "event_type": event_type,
        "ts_pt": ts,
        "day": day,
        "slate_date": sdate,
        "source": src,
        "payload": payload,
    }

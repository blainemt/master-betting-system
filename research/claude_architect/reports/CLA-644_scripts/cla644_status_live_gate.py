#!/usr/bin/env python3
"""CLA-644 shadow gate: evidence status x live/sharp state, applied before placement.

RESEARCH / SHADOW ONLY. NOT EXECUTED in the CLA-644 run (python3 needed approval in the
parallel runner). It reads a prewarm pool JSON (list of legs or {"legs": [...]}) plus an
optional status table, and writes one shadow verdict per leg as JSONL. It never places
orders, never sends RFQs, never opens any SQLite file, and never reads environment secrets.

Usage (read-only):
    python3 cla644_status_live_gate.py --pool data/prewarm_pool/latest_pool.json \
        --status research/claude_architect/reports/CLA-644_scripts/status_table.json \
        --out research/claude_architect/reports/CLA-644_scripts/shadow_cla644_<stamp>.jsonl

status_table.json maps own_key -> {"n_own": int, "verdict": "none|null|priced|edge|veto"}.
own_key = sport|series|side|band, the CLA-551 key (bands 80,85,90,96; "lo" under 0.80).
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "cla644.status_live_gate.v1"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Thresholds (section 5 of the report). Every number is a measured or cited value.
LIVE_HIT_CAP = 0.85          # live NBA legs hit ~0.85 whatever the ask (p7: 0.842 at 90c+, 0.850 under 90c)
LIVE_HAIRCUT = 0.05          # walk-forward haircut on 12/23 (p7 h_by_date); shadow only
PROT_YES_MIN = 0.96          # CLA-296/452/459: *PROT YES under 96c fails
MAX_WIDTH = 0.05             # CLA-125/637: tight books only for evidence
ONE_SIDED_BID = 0.30         # CLA-637: bid under 0.30 means the anchor is the ask, a news veto
SHARP_STAMP_MAX_MIN = 30     # sharp veto needs a real book stamp; pool sharp_age_min is cache mtime (CLA-635)
REQUOTE_MAX_MIN = 90         # CLA-629/607: last quote older than ~90 min before tip means re-quote
INJURY_LAG_MIN = 20          # CLA-114: Kalshi lags ESPN injury news 10-20 min
STATUS_SNAPSHOT_MAX_MIN = 30 # evidence/status ledger read must be this fresh at placement


def band(a: float) -> str:
    if a < 0.80:
        return "lo"
    if a < 0.85:
        return "80"
    if a < 0.90:
        return "85"
    if a < 0.96:
        return "90"
    return "96"


def tier(n_own: int) -> str:
    return "U0" if n_own == 0 else ("T1" if n_own < 30 else "E30")


def sport_of(ticker: str) -> str:
    s = ticker.split("-")[0].upper()
    for k, v in (("NCAAMB", "ncaab"), ("NCAAF", "ncaaf"), ("NBA", "nba"), ("NFL", "nfl"),
                 ("NHL", "nhl"), ("MLB", "mlb")):
        if s.startswith("KX" + k):
            return v
    return "other"


def parse_iso(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def leg_class(series: str, side: str) -> str:
    if "PROT" in series and side == "yes":
        return "prot_floor_yes"
    if any(x in series for x in ("TOTAL", "SPREAD", "GAME", "WINMARGIN")):
        return "game_line"
    return "prop_no_ceiling" if side == "no" else "std_prop_yes"


def verdict(leg: dict, status: dict, now: datetime, status_age_min: float) -> dict:
    t = str(leg.get("ticker") or "")
    side = str(leg.get("side") or "yes").lower()
    series = t.split("-")[0]
    sp = sport_of(t)
    ask = float(leg.get("side_ask") or leg.get("ask") or 0)
    bid = leg.get("side_bid")
    bid = float(bid) if bid is not None else None
    width = float(leg.get("spread") or 0)
    key = "%s|%s|%s|%s" % (sp, series, side, band(ask))
    st = status.get(key, {"n_own": 0, "verdict": "none"})
    tr = tier(int(st.get("n_own", 0)))
    start = parse_iso(leg.get("start_utc"))
    phase = leg.get("phase") or ("live" if start and start <= now else "pregame")
    mins_to_start = (start - now).total_seconds() / 60 if start else None
    q_t = parse_iso(leg.get("quote_ts"))
    quote_age = (now - q_t).total_seconds() / 60 if q_t else None
    sharp_stamp = parse_iso(leg.get("sharp_book_last_update"))  # real book stamp; absent today
    sharp_age = (now - sharp_stamp).total_seconds() / 60 if sharp_stamp else None
    cls = leg_class(series, side)

    flags, action = [], "pass"
    p_shadow = (ask + bid) / 2 if (bid is not None and width <= MAX_WIDTH) else ask

    def block(f):
        nonlocal action
        flags.append(f)
        action = "block"

    def hold(f):
        nonlocal action
        flags.append(f)
        if action == "pass":
            action = "hold"

    if sp not in CORE:
        block("non_core_sport")
    if sp == "ncaab":
        block("ncaab_excluded_live")
    if side == "yes" and cls not in ("game_line",) and "PROT" not in series:
        block("yes_prop_not_prot")
    if cls == "prot_floor_yes" and ask < PROT_YES_MIN:
        block("prot_yes_under_96c")
    if bid is not None and bid < ONE_SIDED_BID:
        block("one_sided_book_news_veto")
    if width > MAX_WIDTH:
        hold("wide_book_requote")
    if status_age_min > STATUS_SNAPSHOT_MAX_MIN:
        hold("status_ledger_stale")
    if st.get("verdict") in ("none", None) and tr == "U0":
        hold("untested_class_no_stake")          # CLA-459 binding status, process control
    if phase == "live":
        p_shadow = min(p_shadow - LIVE_HAIRCUT, LIVE_HIT_CAP)
        flags.append("live_leg_capped")
        if leg.get("pregame_ticket", True):
            block("live_leg_on_pregame_ticket")  # CLA-635: keep live legs out of pregame combos
    if quote_age is not None and mins_to_start is not None and mins_to_start > 0 and quote_age > REQUOTE_MAX_MIN:
        hold("quote_older_than_90m_requote")
    if leg.get("injury_changed_min") is not None and float(leg["injury_changed_min"]) < INJURY_LAG_MIN:
        hold("injury_news_inside_kalshi_lag")
    if leg.get("sharp_p") is not None:
        if sharp_age is None:
            flags.append("sharp_unstamped_ignored")
        elif sharp_age <= SHARP_STAMP_MAX_MIN and float(leg["sharp_p"]) < ask - 0.04:
            block("sharp_veto_4c_below_ask")
    steam = leg.get("kalshi_steam_2h")
    if steam is not None:
        flags.append("steam_%s" % ("with" if steam >= 0.02 else "against" if steam <= -0.02 else "flat"))
        # steam x status: walk-forward null (p5); no boost, record only

    return {"schema": SCHEMA, "ts": now.isoformat(), "ticker": t, "side": side, "sport": sp,
            "series": series, "cls": cls, "own_key": key, "n_own": int(st.get("n_own", 0)), "tier": tr,
            "status_verdict": st.get("verdict"), "status_age_min": round(status_age_min, 1),
            "phase": phase, "mins_to_start": None if mins_to_start is None else round(mins_to_start, 1),
            "ask": ask, "bid": bid, "width": width, "quote_age_min": quote_age,
            "sharp_p": leg.get("sharp_p"), "sharp_age_min_real": sharp_age,
            "sharp_age_min_pool": leg.get("sharp_age_min"), "kalshi_steam_2h": steam,
            "p_shadow": round(max(0.0, min(1.0, p_shadow)), 4), "action": action, "flags": flags}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--status", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    raw = json.loads(Path(args.pool).read_text())
    legs = raw.get("legs", raw) if isinstance(raw, dict) else raw
    legs = [l if isinstance(l, dict) else {"ticker": l} for l in legs]
    status, status_age = {}, 1e9
    if args.status:
        p = Path(args.status)
        status = json.loads(p.read_text())
        status_age = (time.time() - p.stat().st_mtime) / 60
    now = datetime.now(timezone.utc)
    with open(args.out, "w") as fh:
        for l in legs:
            fh.write(json.dumps(verdict(l, status, now, status_age)) + "\n")


if __name__ == "__main__":
    main()

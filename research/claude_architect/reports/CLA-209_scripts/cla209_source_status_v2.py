#!/usr/bin/env python3
"""CLA-209 source-status sidecar, version 2 (shadow only).

NOT EXECUTED: Python is refused in the research runner. Run `--selftest` before any use.
The same logic was executed in jq to produce shadow_dec25_26.jsonl (see README.md).

Changes from the CLA-182 prototype:
  * The tracker writes a row only when ask, bid, model_p or cal_p changed
    (research/forward_tracker/ft_common.py, append_rows). The age of a leg's last
    row is therefore "time since the quote last changed", not "time since it was
    last fetched". Version 2 reports both: quote_change_age_min (from the row) and
    look_age_min (from runs.jsonl, last logger run covering the sport).
  * QUOTE_STALE_90M is replaced by LOOK_STALE_90M (no logger run for 90 minutes).
  * last_change_kind and QUOTE_SETTLING are logged as telemetry.
  * One row per ticket-leg decision, not per unique leg.

Read-only: reads JSONL files, writes one JSONL file. Places no orders. action is always "none".
"""
import argparse
import json
from datetime import datetime, timezone

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
ALIAS = {"cbb": "ncaab", "cfb": "ncaaf"}
SCHEMA = "cla209.source_status.v2"


def ep(s):
    """ISO-8601 string (with offset or Z) to epoch seconds; None stays None."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()


def iso(t):
    return None if t is None else datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def mid_of(row):
    if row is None or row.get("ask") is None:
        return None
    b = row.get("bid")
    return (row["ask"] + b) / 2.0 if b else row["ask"]


def std_leg(ticker, side):
    """Tracker key for a placed ticker: *PROT series map to the standard series."""
    return ticker.replace("PROT", "") + ":" + side


def change_kind(cur, prev):
    if cur is None:
        return None
    if prev is None:
        return "first"
    if prev.get("ask") == cur.get("ask") and prev.get("bid") == cur.get("bid"):
        return "model_only"
    m1, m0 = mid_of(cur), mid_of(prev)
    if m1 is None or m0 is None or m1 == m0:
        return "px_flat"
    return "px_up" if m1 > m0 else "px_dn"


def status_row(ticker, side, sport, asof, rows, run_times, live_p=None, ticket_tag=None, ask_paid=None):
    """rows: tracker rows for std_leg(ticker, side), any order, each with
    logged_at, tip, ask, bid, cal_p, model_generated (ISO strings or epochs).
    run_times: epoch seconds of logger runs that covered this sport.
    live_p: a live (in-game) probability if one is attached to the leg, else None."""
    sport = ALIAS.get(sport, sport)
    if sport not in CORE:
        return None
    asof = ep(asof)
    past = sorted((r for r in rows if ep(r["logged_at"]) <= asof), key=lambda r: ep(r["logged_at"]))
    cur = past[-1] if past else None
    prev = past[-2] if len(past) > 1 else None
    tip = ep(rows[0]["tip"]) if rows else None
    looks = [t for t in run_times if t <= asof]
    look = max(looks) if looks else None

    mtt = None if tip is None else (tip - asof) / 60.0
    phase = "unknown" if mtt is None else ("pre" if mtt >= 0 else ("tipping" if mtt >= -15 else "live"))
    ca = None if cur is None else (asof - ep(cur["logged_at"])) / 60.0
    la = None if look is None else (asof - look) / 60.0
    mg = None if cur is None else ep(cur.get("model_generated"))
    mage = None if mg is None else (asof - mg) / 3600.0
    kind = change_kind(cur, prev)
    width = None if cur is None or not cur.get("bid") else cur["ask"] - cur["bid"]

    flags = []
    if phase == "live" and live_p is None:
        flags.append("PHASE_LIVE_NO_LIVE_P")
    if phase == "tipping":
        flags.append("PHASE_TIPPING")
    if cur is None:
        flags.append("NO_TRACKER_QUOTE")
    if la is None or la > 90:
        flags.append("LOOK_STALE_90M")
    if ca is not None and ca <= 35 and kind in ("px_dn", "first"):
        flags.append("QUOTE_SETTLING")
    if width is not None and width >= 0.045:
        flags.append("QUOTE_WIDE_5C")
    if mage is not None and mage >= 6:
        flags.append("MODEL_STALE_6H")
    if cur is not None and cur.get("cal_p") is None:
        flags.append("NO_MODEL_P")

    status = "RED" if "PHASE_LIVE_NO_LIVE_P" in flags else ("AMBER" if flags else "GREEN")
    return {
        "schema": SCHEMA, "asof_utc": iso(asof), "leg": ticker + ":" + side, "ticker": ticker,
        "sport": sport, "side": side, "prot": "PROT" in ticker.split("-")[0], "ticket_tag": ticket_tag,
        "tip_utc": iso(tip), "min_to_tip": mtt, "phase": phase,
        "quote_changed_utc": None if cur is None else iso(ep(cur["logged_at"])),
        "quote_change_age_min": ca, "last_look_utc": iso(look), "look_age_min": la,
        "model_generated_utc": iso(mg), "model_age_h": mage,
        "ask_paid": ask_paid, "trk_ask": None if cur is None else cur.get("ask"),
        "trk_bid": None if cur is None else cur.get("bid"), "p_ref": mid_of(cur),
        "p_model": None if cur is None else cur.get("cal_p"), "p_live": live_p,
        "last_change_kind": kind, "flags": flags, "status": status,
        "action": "none", "stake_usd": 0, "result": None,
    }


def selftest():
    tip = "2026-12-26T19:00:00-08:00"
    def row(t, a, b, cp=0.93, mg="2026-12-26T15:00:00-08:00"):
        return {"logged_at": t, "tip": tip, "ask": a, "bid": b, "cal_p": cp, "model_generated": mg}
    runs = [ep("2026-12-26T16:00:00-08:00"), ep("2026-12-26T17:00:00-08:00"), ep("2026-12-26T17:30:00-08:00")]
    rows = [row("2026-12-26T15:30:00-08:00", 0.93, 0.91), row("2026-12-26T16:00:00-08:00", 0.92, 0.90)]

    # 1. unchanged for 105 minutes but looked at 15 minutes ago: GREEN, not stale
    r = status_row("KXNBAREB-26DEC26AAABBB-AAAPLAYER1-10", "no", "nba", "2026-12-26T17:45:00-08:00", rows, runs)
    assert r["status"] == "GREEN" and r["flags"] == [], r
    assert round(r["quote_change_age_min"]) == 105 and round(r["look_age_min"]) == 15, r
    assert r["last_change_kind"] == "px_dn" and abs(r["p_ref"] - 0.91) < 1e-9, r

    # 2. price fell 10 minutes ago: QUOTE_SETTLING (telemetry), AMBER
    r = status_row("KXNBAREB-26DEC26AAABBB-AAAPLAYER1-10", "no", "nba", "2026-12-26T16:10:00-08:00", rows, runs)
    assert "QUOTE_SETTLING" in r["flags"] and r["status"] == "AMBER", r

    # 3. no logger run for two hours: LOOK_STALE_90M
    r = status_row("KXNBAREB-26DEC26AAABBB-AAAPLAYER1-10", "no", "nba", "2026-12-26T17:45:00-08:00", rows, runs[:1])
    assert "LOOK_STALE_90M" in r["flags"], r

    # 4. placed 40 minutes after scheduled tip with no live probability: RED
    r = status_row("KXNBAREBPROT-26DEC26AAABBB-AAAPLAYER1-4", "yes", "nba", "2026-12-26T19:40:00-08:00", rows, runs)
    assert r["status"] == "RED" and r["phase"] == "live" and r["prot"] is True, r

    # 5. same placement with a live probability attached: not RED
    r = status_row("KXNBAREBPROT-26DEC26AAABBB-AAAPLAYER1-4", "yes", "nba", "2026-12-26T19:40:00-08:00", rows, runs, live_p=0.97)
    assert "PHASE_LIVE_NO_LIVE_P" not in r["flags"], r

    # 6. a quote logged after the decision is ignored
    late = rows + [row("2026-12-26T18:30:00-08:00", 0.80, 0.78)]
    r = status_row("KXNBAREB-26DEC26AAABBB-AAAPLAYER1-10", "no", "nba", "2026-12-26T17:45:00-08:00", late, runs)
    assert r["trk_ask"] == 0.92, r

    # 7. college label normalised; non-core sport dropped
    assert status_row("KXNCAABSPREAD-26DEC26AAABBB-AAA9", "no", "cbb", "2026-12-26T17:45:00-08:00", rows, runs)["sport"] == "ncaab"
    assert status_row("KXEPLGAME-26DEC26AAABBB-AAA", "yes", "soccer", "2026-12-26T17:45:00-08:00", rows, runs) is None

    # 8. leg never in the tracker
    r = status_row("KXNHLPTS-26DEC26AAABBB-AAAPLAYER9-2", "no", "nhl", "2026-12-26T17:45:00-08:00", [], runs)
    assert "NO_TRACKER_QUOTE" in r["flags"] and r["phase"] == "unknown", r
    print("selftest ok (8 cases)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
    else:
        print(json.dumps({"schema": SCHEMA, "note": "library only; call status_row() per ticket-leg decision"}))

#!/usr/bin/env python3
"""CLA-567: cross-sport audit fields for the "Niche open models / repos" recipes.

UNEXECUTED PORT. This runner allowed only inline jq. Run selftest() before any use.
Shadow only: this writes JSONL for research. It never reads a database, sends an order or RFQ,
or changes a live ticket. Python standard library only.

Input: a JSON list of candidate or placed legs, or {"legs": [...]}. Each leg needs:
  ticker, side, sport, game, ask (0-1), mid (0-1) and, optionally, model_p, cal_p, prot (bool), close_mid.
Output: one cla567_xsport_repo_audit.v1 row per leg and one ticket row (see report section 7.3).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}  # standing betting exclusion; research rows are still written

# Per-leg mean log(model / mid) on placed unique legs, Dec 3-26 (report T6). None = no measurement.
OVERCLAIM_BASELINE = {"nba": 0.0162, "nhl": 0.0314, "ncaab": 0.0362, "nfl": 0.0180, "ncaaf": None, "mlb": None}

# Status of each repo recipe by sport (report section 4). Display and lint only.
REPO_STATUS = {
    "isotonic_ev":       {s: "REJECT" for s in CORE6},
    "category_autoblock": {s: "REJECT" for s in CORE6},
    "kelly_ev_gate":     {s: "REJECT" for s in CORE6},
    "clv_postmortem":    {"nba": "AUDIT", "nhl": "AUDIT", "ncaab": "AUDIT",
                          "nfl": "NO_CLOSE_DATA", "ncaaf": "NO_CLOSE_DATA", "mlb": "OFF_SEASON"},
    "shadow_fill":       {s: "NOT_TESTABLE" for s in CORE6},
}

PROT_FLOOR = 0.96
TICKET_OVERCLAIM_WARN = 1.50  # prod(model)/prod(mid) at or above this -> MODEL_OVERCLAIM_WARN


def _f(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def leg_row(leg: dict, slate: str) -> dict:
    sport = str(leg.get("sport", "")).lower()
    ask, mid = _f(leg.get("ask")), _f(leg.get("mid"))
    mp, cp = _f(leg.get("model_p")), _f(leg.get("cal_p"))
    mdl = max(v for v in (mp, cp) if v is not None) if (mp is not None or cp is not None) else None
    side = str(leg.get("side", "yes")).lower()
    prot = bool(leg.get("prot")) or str(leg.get("ticker", "")).upper().endswith("PROT")
    is_player_yes_prop = bool(leg.get("is_player_prop")) and side == "yes"
    flags: list[str] = []
    if sport not in CORE6:
        flags.append("NON_CORE_SPORT")
    if sport in LIVE_EXCLUDED:
        flags.append("LIVE_EXCLUDED_SPORT")
    if is_player_yes_prop and not prot:
        flags.append("NEEDS_PROT_TWIN")
    prot_floor_ok = (ask is not None and ask >= PROT_FLOOR) if (prot and side == "yes") else None
    if prot_floor_ok is False:
        flags.append("PROT_BELOW_96C")
    log_oc = math.log(mdl / mid) if (mdl and mid and mdl > 0 and mid > 0) else None
    base = OVERCLAIM_BASELINE.get(sport)
    close = _f(leg.get("close_mid"))
    return {
        "schema": "cla567_xsport_repo_audit.v1",
        "slate_date": slate,
        "ticker": leg.get("ticker"),
        "side": side,
        "sport": sport,
        "game": leg.get("game"),
        "ask": ask,
        "mid": mid,
        "leg_p": mid,                      # the leg probability is the tight-quote mid
        "model_p_display": mdl,            # display only; never used for admission, ranking or stake
        "model_gap_c": round((mdl - ask) * 100, 2) if (mdl is not None and ask is not None) else None,
        "log_overclaim": round(log_oc, 5) if log_oc is not None else None,
        "log_overclaim_vs_sport_base": round(log_oc - base, 5) if (log_oc is not None and base is not None) else None,
        "prot": prot,
        "prot_floor_ok": prot_floor_ok,
        "clv_c_postmortem": round((close - ask) * 100, 2) if (close is not None and ask is not None) else None,
        "clv_status": REPO_STATUS["clv_postmortem"].get(sport, "NON_CORE"),
        "flags": flags,
    }


def ticket_row(rows: list[dict], slate: str, label: str, stake_usd: float | None,
               selection_reasons: list[str]) -> dict:
    lm = [r["log_overclaim"] for r in rows if r["log_overclaim"] is not None]
    mids = [r["mid"] for r in rows if r["mid"]]
    asks = [r["ask"] for r in rows if r["ask"]]
    overclaim = math.exp(sum(lm)) if lm else None
    lint: list[str] = []
    banned = ("model_minus_ask", "iso_ev", "kelly", "category_record", "auto_block")
    for reason in selection_reasons:
        if any(b in reason.lower() for b in banned):
            lint.append(f"REPO_RECIPE_IN_SELECTION:{reason}")
    if any("NON_CORE_SPORT" in r["flags"] for r in rows):
        lint.append("NON_CORE_SPORT_LEG")
    if any("NEEDS_PROT_TWIN" in r["flags"] for r in rows):
        lint.append("YES_PROP_WITHOUT_PROT")
    if any("PROT_BELOW_96C" in r["flags"] for r in rows):
        lint.append("PROT_YES_BELOW_96C")
    if any("LIVE_EXCLUDED_SPORT" in r["flags"] for r in rows):
        lint.append("NCAAB_LEG_ON_LIVE_TICKET")
    warn = []
    if overclaim is not None and overclaim >= TICKET_OVERCLAIM_WARN:
        warn.append("MODEL_OVERCLAIM_WARN")
    return {
        "schema": "cla567_xsport_repo_ticket.v1",
        "slate_date": slate,
        "label": label,
        "stake_usd": stake_usd,
        "n_legs": len(rows),
        "sports": sorted({r["sport"] for r in rows}),
        "p_win_mid": math.prod(mids) if mids else None,
        "ask_product": math.prod(asks) if asks else None,
        "model_overclaim_x": round(overclaim, 4) if overclaim is not None else None,
        "lint": lint,
        "warn": warn,
        "lint_pass": not lint,
    }


def selftest() -> None:
    legs = [
        {"ticker": "KXNBAPTS-X-PROT", "side": "yes", "sport": "nba", "game": "g1", "ask": 0.97, "mid": 0.965,
         "model_p": 0.98, "prot": True, "is_player_prop": True},
        {"ticker": "KXNHLGOAL-Y", "side": "yes", "sport": "nhl", "game": "g2", "ask": 0.90, "mid": 0.89,
         "cal_p": 0.95, "is_player_prop": True},
        {"ticker": "KXNBAPTS-Z-PROT", "side": "yes", "sport": "nba", "game": "g3", "ask": 0.92, "mid": 0.915,
         "prot": True, "is_player_prop": True},
        {"ticker": "KXATP-W", "side": "yes", "sport": "tennis", "game": "g4", "ask": 0.9, "mid": 0.9},
    ]
    rows = [leg_row(x, "2026-12-26") for x in legs]
    assert rows[0]["prot_floor_ok"] is True and rows[0]["flags"] == []
    assert "NEEDS_PROT_TWIN" in rows[1]["flags"]
    assert rows[2]["prot_floor_ok"] is False and "PROT_BELOW_96C" in rows[2]["flags"]
    assert "NON_CORE_SPORT" in rows[3]["flags"]
    assert abs(rows[1]["log_overclaim"] - math.log(0.95 / 0.89)) < 1e-4
    t = ticket_row(rows, "2026-12-26", "TEST", 2.5, ["rank_by_mid", "iso_ev>=2c"])
    assert not t["lint_pass"]
    assert any(x.startswith("REPO_RECIPE_IN_SELECTION") for x in t["lint"])
    assert {"NON_CORE_SPORT_LEG", "YES_PROP_WITHOUT_PROT", "PROT_YES_BELOW_96C"} <= set(t["lint"])
    print("selftest ok")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--slate")
    ap.add_argument("--label", default="SHADOW")
    ap.add_argument("--stake-usd", type=float)
    ap.add_argument("--reason", action="append", default=[], help="selection reasons used to build the ticket")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not (a.legs and a.slate and a.out):
        ap.error("--legs, --slate and --out are required")
    if a.slate >= "2026-12-27" and "results" in a.legs.lower():
        sys.exit("holdout lock: no results for games on or after 2026-12-27")
    with open(a.legs) as fh:
        data = json.load(fh)
    legs = data["legs"] if isinstance(data, dict) else data
    rows = [leg_row(x, a.slate) for x in legs if isinstance(x, dict)]
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
        fh.write(json.dumps(ticket_row(rows, a.slate, a.label, a.stake_usd, a.reason)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

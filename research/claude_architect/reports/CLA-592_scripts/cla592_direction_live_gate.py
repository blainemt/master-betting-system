#!/usr/bin/env python3
"""CLA-592 shadow gate: NFL-02 miss direction x sharp steam x injury/QB news x live state.

RESEARCH PROTOTYPE. NOT EXECUTED in this run (python3 script execution was refused
in the Claude Architect parallel runner). Pure standard library. It reads files,
writes ONE shadow JSONL file, and never places orders, sends RFQs, or touches any
SQLite database. It reads no environment variables and no credentials.

Inputs (all optional except --legs):
  --legs     candidate legs: list of {ticker, side, ask, bid, model_p, series, game_key,
             player, team, cls, rung, is_prot, kickoff_utc, t_ref_utc}
  --steam    CLA-090 scanner lookup (sharp_leg_signals.jsonl rows keyed by ticker+side)
  --qbstat   QB identity file: {game_key: {team: {expected_qb, listed_status,
             status_item_utc, seen_utc, active_qb_live, active_qb_seen_utc}}}
  --tape     live_state_v1 rows (research/live_game/capture/YYYY-MM-DD.jsonl), reduced
             to the latest row per event
  --dirtag   pregame direction tags from the CLA-218 tagger {qb_key: tag}
  --out      shadow output path

Status words follow the pre-bet audit: PASS, FLAG, BLOCK, UNVERIFIED.
The direction tag NEVER changes status (weight 0, see report section 3.4 rule D0).
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone

CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
PASS_CLASSES = {"pass_qb", "pass_rec"}          # QB and receiving legs depend on the passer
FRESH_BOOK_S_LATE = 120                         # provider age limit inside T-90m (CLA-090 2.4)
FRESH_BOOK_S_EARLY = 300
QB_STATUS_MAX_AGE_MIN = 30                      # QB identity must be re-read within 30 min of placement
TAPE_MAX_AGE_S = 120                            # live state older than this is stale
SHARP_FLAG_PP = -2.0                            # CLA-090 2.7
SHARP_BLOCK_PP = -4.0
VENUE_FLAG_C = -0.02
VENUE_BLOCK_C = -0.05
PROT_YES_MIN_ASK = 0.96                         # standing leg rule for *PROT YES floors (CLA-276/296)
SPREAD_MAX = 0.05                               # quote-width trap (CLA-125)


def _ts(s):
    if s is None:
        return None
    s = str(s).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s).astimezone(timezone.utc)
    except ValueError:
        return None


def _load_json(path, default):
    if not path:
        return default
    with open(path, "r", encoding="utf-8") as fh:
        txt = fh.read().strip()
    if not txt:
        return default
    if txt.startswith("[") or txt.startswith("{"):
        try:
            return json.loads(txt)
        except json.JSONDecodeError:
            pass
    rows = []
    for line in txt.splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # tape has truncated lines; skip them (live-game-tape trap)
    return rows


def sport_of(leg):
    s = (leg.get("series") or leg.get("ticker", "")).upper()
    for key, sp in (("KXNFL", "NFL"), ("KXNCAAF", "NCAAF"), ("KXNBA", "NBA"), ("KXNCAAMB", "NCAAB"),
                    ("KXNCAAB", "NCAAB"), ("KXNHL", "NHL"), ("KXMLB", "MLB")):
        if s.startswith(key):
            return sp
    return leg.get("sport")


def leg_phase(leg, now):
    ko = _ts(leg.get("kickoff_utc"))
    if ko is None:
        return "UNK"
    return "LIVE" if now >= ko else "PRE"


def qb_identity_check(leg, qbstat, now):
    """Returns (flag or None, status or None, detail)."""
    if leg.get("cls") not in PASS_CLASSES:
        return None, None, {}
    g = qbstat.get(leg.get("game_key"), {}).get(leg.get("team"), {})
    if not g:
        return "QB_STATUS_UNKNOWN", "UNVERIFIED", {}
    seen = _ts(g.get("seen_utc"))
    age_min = (now - seen).total_seconds() / 60 if seen else None
    detail = {"expected_qb": g.get("expected_qb"), "listed_status": g.get("listed_status"),
              "qb_status_age_min": None if age_min is None else round(age_min, 1)}
    if age_min is None or age_min > QB_STATUS_MAX_AGE_MIN:
        return "QB_STATUS_STALE", "UNVERIFIED", detail
    if g.get("listed_status") in {"OUT", "DOUBTFUL", "INACTIVE"}:
        return "QB_CHANGED", "BLOCK", detail
    if g.get("listed_status") in {"QUESTIONABLE", "GTD"}:
        return "QB_UNCERTAIN", "FLAG", detail
    live_qb = g.get("active_qb_live")
    if live_qb and g.get("expected_qb") and live_qb != g.get("expected_qb"):
        return "QB_CHANGED_LIVE", "BLOCK", detail
    return None, None, detail


def steam_check(leg, steam_by_key):
    row = steam_by_key.get((leg.get("ticker"), leg.get("side", "yes")))
    if row is None:
        return "NO_FRESH_QUOTE", "UNVERIFIED", {}
    dp_book = row.get("dp_book")
    dp_venue = row.get("dp_venue")
    conf = bool(row.get("venue_move_confirmed"))
    st, fl = "PASS", None
    if dp_book is not None and dp_book <= SHARP_FLAG_PP / 100:
        st, fl = "FLAG", "SHARP_MOVED_AGAINST"
    if dp_book is not None and dp_book <= SHARP_BLOCK_PP / 100:
        st = "BLOCK"
    if conf and dp_venue is not None and dp_venue <= VENUE_FLAG_C:
        fl = fl or "VENUE_MOVED_AGAINST"
        st = "BLOCK" if dp_venue <= VENUE_BLOCK_C else max(st, "FLAG", key=_rank)
    itt_drop = row.get("itt_drop_pts")            # sharp-consensus implied team total drop since t_ref
    if leg.get("cls") in PASS_CLASSES and itt_drop is not None and itt_drop >= 2.5:
        fl = fl or "ITT_IDENTITY_ALARM"           # CLA-591: 22 of 32 such drops were starter changes
        st = max(st, "FLAG", key=_rank)
    return fl, st, {"dp_book": dp_book, "dp_venue": dp_venue, "steam_severity": row.get("severity"),
                    "itt_drop_pts": itt_drop}


_ORDER = {"PASS": 0, "FLAG": 1, "UNVERIFIED": 2, "BLOCK": 3}


def _rank(s):
    return _ORDER.get(s, 0)


def live_state_check(leg, tape_by_event, now):
    ev = tape_by_event.get(leg.get("game_key"))
    if ev is None:
        return "LIVE_STATE_MISSING", "UNVERIFIED", {}
    fetched = _ts(ev.get("fetched_utc"))
    age = (now - fetched).total_seconds() if fetched else math.inf
    detail = {"period": ev.get("period"), "sec_remaining": ev.get("sec_remaining"),
              "tape_age_s": None if age == math.inf else int(age)}
    if age > TAPE_MAX_AGE_S or ev.get("score_mismatch_sb_vs_pbp"):
        return "LIVE_STATE_STALE", "UNVERIFIED", detail
    # Every live leg is UNMODELED (LIVE_LEG_STATUS.md). Passing legs get BLOCK because the
    # real-ticket record (report 2.3) is 71.1% hit vs 87.0% ask on 83 legs, 5 games.
    if leg.get("cls") in PASS_CLASSES:
        return "LIVE_PASSING_UNMODELED", "BLOCK", detail
    return "LIVE_UNMODELED", "FLAG", detail


def price_checks(leg):
    out = []
    ask, bid = leg.get("ask"), leg.get("bid")
    if ask is not None and bid is not None and ask - bid > SPREAD_MAX:
        out.append(("WIDE_QUOTE", "FLAG"))
    if leg.get("is_prot") and leg.get("side", "yes") == "yes" and ask is not None and ask < PROT_YES_MIN_ASK:
        out.append(("PROT_YES_UNDER_96C", "FLAG"))
    if leg.get("cls", "").startswith(("pass", "rush", "rec")) and leg.get("side", "yes") == "yes" and not leg.get("is_prot"):
        out.append(("YES_PROP_NOT_PROT", "BLOCK"))       # standing order: *PROT mandatory on YES props
    return out


def evaluate(legs, steam_rows, qbstat, tape_rows, dirtag, now):
    steam_by_key = {(r.get("ticker"), r.get("side", "yes")): r for r in steam_rows}
    tape_by_event = {}
    for r in tape_rows:
        k = r.get("game_key") or r.get("event_key")
        if k is None:
            continue
        prev = tape_by_event.get(k)
        if prev is None or (_ts(r.get("fetched_utc")) or now) >= (_ts(prev.get("fetched_utc")) or now):
            tape_by_event[k] = r
    per_player = {}
    out = []
    for leg in legs:
        sp = sport_of(leg)
        row = {"schema": "cla592_dir_live_gate_v1", "evaluated_utc": now.isoformat(),
               "ticker": leg.get("ticker"), "side": leg.get("side", "yes"), "sport": sp,
               "cls": leg.get("cls"), "player": leg.get("player"), "team": leg.get("team"),
               "game_key": leg.get("game_key"), "ask": leg.get("ask"), "bid": leg.get("bid"),
               "model_p": leg.get("model_p"), "is_prot": bool(leg.get("is_prot")),
               "phase": leg_phase(leg, now), "flags": [], "status": "PASS",
               "dir_tag": None, "dir_weight": 0.0, "detail": {}, "keep_prot": True,
               "dabble_keep_16": True, "replace_hint": None, "outcome": None}
        if sp not in CORE:
            row["flags"].append("NON_CORE_SPORT")
            row["status"] = "UNVERIFIED"
            out.append(row)
            continue
        if sp in {"NFL", "NCAAF"} and leg.get("cls") in PASS_CLASSES:
            row["dir_tag"] = dirtag.get(f"{leg.get('game_key')}|{leg.get('team')}", "DIR_NONE")
        checks = []
        checks.append(qb_identity_check(leg, qbstat, now) if sp in {"NFL", "NCAAF"} else (None, None, {}))
        checks.append(steam_check(leg, steam_by_key))
        if row["phase"] == "LIVE":
            checks.append(live_state_check(leg, tape_by_event, now))
        for fl, st, det in checks:
            if fl:
                row["flags"].append(fl)
            if st and _rank(st) > _rank(row["status"]):
                row["status"] = st
            row["detail"].update(det)
        for fl, st in price_checks(leg):
            row["flags"].append(fl)
            if _rank(st) > _rank(row["status"]):
                row["status"] = st
        pk = (leg.get("game_key"), leg.get("player"))
        per_player[pk] = per_player.get(pk, 0) + 1
        if leg.get("player") and per_player[pk] > 1:
            row["flags"].append("SAME_PLAYER_STACK")      # CLA-407/313: same-player r 0.55
            if _rank("FLAG") > _rank(row["status"]):
                row["status"] = "FLAG"
        if row["status"] == "BLOCK":
            row["replace_hint"] = {"rule": "different_player_same_rung_class",
                                   "exclude_team_passing": any(f.startswith("QB_CHANGED") for f in row["flags"]),
                                   "keep_prot": True, "dabble_keep_16": True}
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--steam")
    ap.add_argument("--qbstat")
    ap.add_argument("--tape")
    ap.add_argument("--dirtag")
    ap.add_argument("--now", help="ISO UTC; default = current time")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    legs = _load_json(a.legs, [])
    if isinstance(legs, dict):
        legs = legs.get("legs", [])
    now = _ts(a.now) if a.now else datetime.now(timezone.utc)
    rows = evaluate(legs, _load_json(a.steam, []), _load_json(a.qbstat, {}),
                    _load_json(a.tape, []), _load_json(a.dirtag, {}), now)
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(json.dumps({"rows": len(rows), "status_counts": counts}))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CLA-112 prototype: shadow settlement audit for Dabble 16-leg slips.

Research only. Reads JSONL extracts (slip legs, box rows) and writes shadow rows.
Never opens a database, never places anything, never edits the results ledger.

NOT EXECUTED in the research runner (Python was denied there). Run
    python3 cla112_settlement_audit.py --selftest
first and expect PASS. Golden values in the self-test come from the inline jq
runs recorded in README.md.

Inputs (same schemas as the files beside this script):
    --legs   slip_legs.jsonl   one row per slip leg
    --boxes  box_nba.jsonl box_nhl.jsonl ...   ESPN player rows (primary source)
    --alt    nhlapi_dec.jsonl ...              league API skater rows (secondary source)
    --out    directory for legs_audit.jsonl and slips_audit.jsonl
"""
import argparse
import json
import os
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone

AUDIT_VERSION = "cla112-0.1"
HEDGE = {  # data/dabble_payouts.json, standard picks, keyed by active legs then misses
    16: {0: 10000, 1: 250, 2: 20, 3: 8, 4: 3, 5: 1, 6: 0.5},
    15: {0: 2500, 1: 200, 2: 50, 3: 5, 4: 2, 5: 0.5},
    14: {0: 1000, 1: 100, 2: 25, 3: 5, 4: 1.5, 5: 0.5},
}
NHL_TEAM = {"LA": "LAK", "TB": "TBL", "NJ": "NJD", "SJ": "SJS", "UTAH": "UTA"}
STAT_ALIAS = {"three-made": "threes", "shots": "shots_on_goal",
              "assists_points": "points_assists", "assists_rebounds": "rebounds_assists"}
START_TOLERANCE_MIN = 20      # largest slip-vs-box start gap seen on 523 legs
KNIFE_EDGE = 0.5              # |actual - line| at which one stat correction flips the leg


def norm_name(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))
    s = re.sub(r"[^a-z ]", "", s.lower())
    s = re.sub(r" (jr|sr|ii|iii|iv)$", "", s)
    return s.replace(" ", "")


def norm_stat(s):
    s = (s or "").replace("PROP:player_", "")
    return STAT_ALIAS.get(s, s)


def pt_date(utc_iso):
    """Pacific calendar date of a UTC start. 2026 daylight time ended Nov 1 09:00 UTC."""
    t = datetime.strptime(utc_iso[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    off = 7 if t < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) else 8
    return (t - timedelta(hours=off)).date().isoformat()


def _n(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def stat_value(box, stat):
    """box: one player row. Returns float or None (None = unsupported, never zero)."""
    if box.get("lg") == "nba":
        v = {k: _n(box.get(k)) for k in ("pts", "reb", "ast", "stl", "blk", "tpm")}
        combos = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes": ("tpm",),
                  "steals": ("stl",), "blocks": ("blk",), "points_rebounds_assists": ("pts", "reb", "ast"),
                  "points_rebounds": ("pts", "reb"), "points_assists": ("pts", "ast"),
                  "rebounds_assists": ("reb", "ast")}
        if stat in ("double_double", "triple_double"):
            n10 = sum(1 for k in ("pts", "reb", "ast", "stl", "blk") if v[k] is not None and v[k] >= 10)
            return float(n10 >= (2 if stat == "double_double" else 3))
        if stat not in combos or any(v[k] is None for k in combos[stat]):
            return None
        return sum(v[k] for k in combos[stat])
    if box.get("lg") == "nhl":
        if box.get("grp") == "goalies":
            return None
        g, a, s = _n(box.get("g")), _n(box.get("a")), _n(box.get("s"))   # ESPN "S" = shots on goal
        table = {"goals": g, "assists": a, "shots_on_goal": s,
                 "points": None if g is None or a is None else g + a, "blocks": _n(box.get("bs"))}
        return table.get(stat)
    return None


def grade_value(value, line, side):
    if value is None:
        return "UNRESOLVED"
    if abs(value - float(line)) < 1e-9:
        return "PUSH"                      # tie drops out, never a More win
    over = value > float(line)
    return "WIN" if over == (side.lower() in ("more", "over", "yes")) else "LOSS"


def grade_leg(leg, box, box_exists_for_event, alt_value=None):
    """Return the shadow leg row. box = primary player row or None."""
    stat, side, line = norm_stat(leg.get("stat")), (leg.get("side") or "").lower(), leg.get("line")
    flags, value, reason = [], None, None
    if leg.get("period") not in (None, "full_game"):
        result, reason = "UNRESOLVED", "period_stat_needed"
        flags.append("PERIOD_LEG")
    elif box is None and box_exists_for_event:
        result, reason = "VOID", "not_dressed_in_final_box"      # Dabble voids a DNP; do not leave unresolved
        flags.append("VOID_NOT_DRESSED")
    elif box is None:
        result, reason = "UNRESOLVED", "no_final_box"
    elif box.get("done") is not True:
        result, reason = "UNRESOLVED", "box_not_final"
    elif box.get("dnp") or not box.get("nstats") or box.get("min") in ("0", "0:00"):
        result, reason = "VOID", "explicit_dnp_or_zero_minutes"
        flags.append("VOID_DNP")
    else:
        value = stat_value(box, stat)
        result = grade_value(value, line, side)
        reason = "final_box_stat" if value is not None else "unsupported_stat"
    knife = value is not None and abs(abs(value - float(line)) - KNIFE_EDGE) < 1e-9
    source_status, alt_result = "SINGLE_SOURCE", None
    if value is not None and alt_value is not None:
        alt_result = grade_value(alt_value, line, side)
        source_status = ("AGREE" if alt_value == value else
                         "DIFF_SAME_SIDE" if alt_result == result else "DIFF_FLIP")
        if source_status == "DIFF_FLIP":
            flags.append("DISPUTED_STAT_SOURCE")
    if box is not None and leg.get("date") and box.get("utc"):
        if pt_date(box["utc"]) != leg["date"]:
            flags.append("EVENT_DATE_MISMATCH")
        if leg.get("start"):
            t0 = datetime.strptime(leg["start"][:16], "%Y-%m-%dT%H:%M")
            t1 = datetime.strptime(box["utc"][:16], "%Y-%m-%dT%H:%M")
            if abs((t0 - t1).total_seconds()) / 60 > START_TOLERANCE_MIN:
                flags.append("START_TIME_MISMATCH")
    if leg.get("main_line") is not None and leg["main_line"] != line:
        flags.append("ALT_LINE")
    quality = ("C" if result == "UNRESOLVED" or "DISPUTED_STAT_SOURCE" in flags else
               "A" if source_status in ("AGREE", "DIFF_SAME_SIDE") else "B")
    return {"audit_version": AUDIT_VERSION, "slip_id": leg.get("slip"), "slip_date_pt": leg.get("date"),
            "leg_number": leg.get("i"), "league": leg.get("lg"), "player": leg.get("player"),
            "stat_norm": stat, "period": leg.get("period"), "line": line, "main_line": leg.get("main_line"),
            "side": side, "event_id": leg.get("ev"), "event_start_utc": box.get("utc") if box else None,
            "primary_source": "espn_summary", "primary_value": value,
            "primary_minutes": (box.get("min") or box.get("toi")) if box else None,
            "secondary_value": alt_value, "secondary_result": alt_result, "result": result,
            "result_reason": reason, "knife_edge": knife, "source_status": source_status,
            "label_quality": quality, "flags": flags, "p_est": leg.get("pe"), "market_novig_p": leg.get("q")}


def settle_slip(results, stake_usd=None, quoted_multiple=None, ledger_misses=None, ledger_payout_usd=None):
    """results: list of leg result strings. Returns the shadow slip row (payouts are brackets, not app truth)."""
    c = defaultdict(int)
    for r in results:
        c[r] += 1
    active = len(results) - c["VOID"] - c["PUSH"]
    misses = c["LOSS"]
    flags = []
    if len(results) != 16:
        flags.append("NOT_16_LEGS_AT_ENTRY")
    if active != len(results):
        flags.append("VOID_RETIER")
    table = HEDGE.get(active)
    tier = None if (c["UNRESOLVED"] or table is None) else table.get(misses, 0)
    scaled = unscaled = None
    if tier is not None and stake_usd is not None:
        top = table[0]
        scaled = stake_usd * tier * ((quoted_multiple or top) / top)
        unscaled = stake_usd * min(tier, quoted_multiple or top)
    if ledger_misses is not None and ledger_misses != misses:
        flags.append("LEDGER_MISS_COUNT_DIFFERS")
    if ledger_payout_usd is not None and scaled is not None and abs(ledger_payout_usd - scaled) > 0.006:
        flags.append("PAYOUT_CONVENTION_MISMATCH")
    return {"audit_version": AUDIT_VERSION, "original_legs": len(results), "active_legs": active,
            "wins": c["WIN"], "losses": misses, "pushes": c["PUSH"], "voids": c["VOID"],
            "unresolved": c["UNRESOLVED"], "table_picks": active if table else None, "tier_x_standard": tier,
            "payout_usd_scaled": None if scaled is None else round(scaled, 3),
            "payout_usd_unscaled": None if unscaled is None else round(unscaled, 3),
            "payout_usd_ledger": ledger_payout_usd, "payout_usd_dabble_actual": None, "flags": flags}


def selftest():
    # 1. tie is a push, not a More win (compute.py line 896 treats a whole-number line as >=)
    assert grade_value(2.0, 2.0, "more") == "PUSH" and grade_value(2.0, 2.5, "less") == "WIN"
    # 2. Clayton Keller, Oct 29: ESPN 2 shots, league box 3, Less 2.5 -> disputed
    box = {"lg": "nhl", "grp": "forwards", "done": True, "dnp": False, "nstats": 21, "g": "0", "a": "0",
           "s": "2", "toi": "18:00", "utc": "2026-10-30T02:00Z"}
    leg = {"slip": "x", "date": "2026-10-29", "stat": "shots_on_goal", "line": 2.5, "side": "less"}
    row = grade_leg(leg, box, True, alt_value=3.0)
    assert row["result"] == "WIN" and row["source_status"] == "DIFF_FLIP" and row["label_quality"] == "C"
    assert row["knife_edge"] and "EVENT_DATE_MISMATCH" not in row["flags"]
    # 3. player missing from a final box is a void, not unresolved (Nov 30 `1058`: 9 W, 5 L, 2 absent)
    s = settle_slip(["WIN"] * 9 + ["LOSS"] * 5 + ["VOID"] * 2)
    assert s["active_legs"] == 14 and s["tier_x_standard"] == 0.5 and "VOID_RETIER" in s["flags"]
    # 4. the 12 ledger rows: stake, quoted multiple, final misses, ledger payout
    rows = [(2.0, 10000, 9, 0.0), (2.0, 500, 4, 0.3), (2.0, 10000, 5, 2.0), (2.0, 500, 6, 0.05),
            (1.0, 500, 6, 0.03), (2.0, 300, 4, 0.18), (2.0, 500, 3, 0.8), (1.0, 500, 3, 0.4),
            (2.0, 500, 7, 0.0), (2.0, 300, 5, 0.06), (2.0, 1000, 6, 1.0), (2.23, 4500, 8, 0.0)]
    out = [settle_slip(["WIN"] * (16 - k) + ["LOSS"] * k, st, m, None, pay) for st, m, k, pay in rows]
    assert abs(sum(o["payout_usd_scaled"] for o in out) - 3.915) < 1e-6
    assert abs(sum(o["payout_usd_unscaled"] for o in out) - 42.5) < 1e-6
    assert [i for i, o in enumerate(out) if "PAYOUT_CONVENTION_MISMATCH" in o["flags"]] == [10]
    assert pt_date("2026-12-09T00:00Z") == "2026-12-08" and pt_date("2026-10-30T02:00Z") == "2026-10-29"
    assert norm_name("Tim Stützle") == "timstutzle" and norm_name("Derrick Jones Jr.") == "derrickjones"
    print("PASS")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs")
    ap.add_argument("--boxes", nargs="*", default=[])
    ap.add_argument("--alt", nargs="*", default=[])
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    by_ev, events = {}, set()
    for path in a.boxes:
        for line in open(path):
            b = json.loads(line)
            by_ev.setdefault((b["ev"], norm_name(b["player"])), b)
            events.add(b["ev"])
    alt = {}
    for path in a.alt:           # league API rows: gd (ET date), team, nm "S. Aho", sog, assists, goals
        for line in open(path):
            r = json.loads(line)
            parts = re.sub(r"[^a-z ]", "", unicodedata.normalize("NFKD", r["nm"]).encode("ascii", "ignore").decode().lower()).split()
            alt.setdefault((r["gd"], r["team"], parts[0][:1], "".join(parts[1:])), []).append(r)
    legs_out, by_slip = [], defaultdict(list)
    for line in open(a.legs):
        leg = json.loads(line)
        box = by_ev.get((leg.get("ev"), norm_name(leg.get("player"))))
        alt_value = None
        if box and box.get("lg") == "nhl":
            et = (datetime.strptime(box["utc"][:16], "%Y-%m-%dT%H:%M") - timedelta(hours=5)).date().isoformat()
            parts = re.sub(r"[^a-z ]", "", unicodedata.normalize("NFKD", box["player"]).encode("ascii", "ignore").decode().lower()).split()
            c = alt.get((et, NHL_TEAM.get(box["team"], box["team"]), parts[0][:1], "".join(parts[1:])), [])
            if len({x["gid"] for x in c}) == 1:
                o = c[0]
                alt_value = {"goals": o["goals"], "assists": o["assists"], "shots_on_goal": o["sog"],
                             "points": o["goals"] + o["assists"]}.get(norm_stat(leg.get("stat")))
        row = grade_leg(leg, box, leg.get("ev") in events, alt_value)
        legs_out.append(row)
        by_slip[leg.get("slip")].append(row["result"])
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "legs_audit.jsonl"), "w") as f:
        for r in legs_out:
            f.write(json.dumps(r) + "\n")
    with open(os.path.join(a.out, "slips_audit.jsonl"), "w") as f:
        for slip, res in by_slip.items():
            f.write(json.dumps(dict(slip_id=slip, **settle_slip(res))) + "\n")


if __name__ == "__main__":
    main()

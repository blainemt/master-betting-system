#!/usr/bin/env python3
"""cla327.v1 leg-selection rules for NBA-05 (opponent corner / above-the-break three allowance).

SHADOW ONLY. This module tags legs and tickets. It never adds, drops, re-rungs, re-prices or
re-sizes a leg, never talks to Kalshi, and never reads a database. Inputs are plain dicts:
pool or ticket legs (ticker, side, side_ask, side_bid, player, game_key, sport) and the
CLA-232 shadow player rows (schema cla232.nba05.v1).

Usage
    python3 -B leg_rules_cla327.py --selftest
    python3 -B leg_rules_cla327.py --shadow <shadow_nba05_SLATE.jsonl> --tickets '<glob>' \
        --out-legs <legs.jsonl> --out-tickets <tickets.jsonl> --out-exposure <exposure.jsonl>
"""
import argparse
import glob
import json
import math
import re
import sys
from collections import defaultdict

SCHEMA = "cla327.nba05.rules.v1"
ZONE_CUT = 0.03                 # frozen in CLA-142; HI >= +0.03, LO <= -0.03 on log_idx_zone
ZONE_WEIGHT = 0.0               # rule Z0: the index never moves a probability, rank, rung or stake
BP59_PRICE = 0.80               # mirror of preplacement_gate.NBA3PT_NO_VETO_PRICE (plain KXNBA3PT NO)
PHI_SAME_PLAYER = 0.34          # miss correlation, 1+ threes floor x points floor, same player-game
PHI_OTHER_PLAYER = 0.0          # teammates / opponents / same defence: 0.008 +/- 0.031, treated as 0
INFO_SAME_DEFENCE = 4           # information line when a ticket holds this many YES threes legs v one defence
CAP_UNIT_SHARE = 0.40           # shadow variance policy: one player-night unit on <= 40% of slate dollars
CAP_TIGHT_RUNG_SHARE = 0.20     # shadow variance policy: a YES threes rung above 1+ on <= 20% of slate dollars
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_EXCLUDED_SPORTS = {"NCAAB"}
PLAYER_PROP_PREFIXES = ("KXNBA3PT", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBASTL", "KXNBABLK",
                        "KXNBAPRA", "KXNBA2D", "KXNBASTOCK")
BANNED_KEY_PARTS = ("acc", "pct", "makes_allowed", "3pm_allowed")


def parse_ticker(ticker):
    """KXNBA3PTPROT-26DEC27MILORL-ORLDBANE3-2 -> series, teams, player prefix, rung."""
    parts = str(ticker or "").split("-")
    out = {"series": parts[0] if parts else None, "teams": None, "prefix": None, "rung": None,
           "game_key": parts[1] if len(parts) > 1 else None}
    if len(parts) > 1 and len(parts[1]) > 7:
        out["teams"] = parts[1][7:]
    if len(parts) > 2:
        out["prefix"] = re.sub(r"\d+$", "", parts[2])
    if len(parts) > 3:
        try:
            out["rung"] = float(parts[3])
        except ValueError:
            out["rung"] = None
    return out


def side_of(leg):
    return str(leg.get("side") or "yes").lower()


def is_player_prop(series):
    return bool(series) and series.startswith(PLAYER_PROP_PREFIXES)


def leg_class(leg):
    s = leg.get("series") or parse_ticker(leg.get("ticker"))["series"] or ""
    sd = side_of(leg)
    if s in ("KXNBA3PT", "KXNBA3PTPROT"):
        return "threes_yes_floor" if sd == "yes" else "threes_no_ceiling"
    if s in ("KXNBAPTS", "KXNBAPTSPROT"):
        return "points_yes_floor" if sd == "yes" else "points_no_ceiling"
    if s in ("KXNBATOTAL", "KXNBATEAMTOTAL"):
        return "total_" + sd
    return "other"


def zone_class(lz):
    if lz is None:
        return "NA"
    return "HI" if lz >= ZONE_CUT else ("LO" if lz <= -ZONE_CUT else "MID")


def mid_of(leg):
    """Leg probability anchor: the tight mid; ask minus 1c when no bid is on record."""
    a, b = leg.get("side_ask"), leg.get("side_bid")
    if a is None:
        return None
    if b is not None and 0 < a - b < 0.05:
        return round((a + b) / 2.0, 4)
    return round(a - 0.01, 4)


def feature_ok(row, slate_date):
    """Rule Z1: when may the zone index be shown at all."""
    if not row:
        return False, "NO_ROW"
    if row.get("status") not in ("OK", "OK_STALE"):
        return False, row.get("status") or "NO_STATUS"
    f = row.get("features") or {}
    if any(part in k.lower() for k in f for part in BANNED_KEY_PARTS):
        return False, "BANNED_ACCURACY_FIELD"
    if (row.get("feature_max_game_date") or "") >= slate_date:
        return False, "FEATURE_NOT_ASOF"
    if f.get("log_idx_zone") is None:
        return False, "NO_INDEX"
    return True, "OK"


def zone_fields(leg, shadow_index, slate_date):
    t = parse_ticker(leg.get("ticker"))
    row = shadow_index.get((t["teams"], t["prefix"]))
    ok, why = feature_ok(row, slate_date)
    out = {"zone_status": why, "zone_class": "NA", "log_idx_zone": None, "idx_flat": None,
           "opponent": row.get("opponent") if row else None, "zone_favourable": None,
           "ub_dp_pp": None, "data_flags": [], "h1_player": False}
    if not ok:
        return out
    f = row["features"]
    c = zone_class(f["log_idx_zone"])
    cls = leg_class(leg)
    fav = None
    if cls in ("threes_yes_floor", "points_yes_floor"):
        fav = {"HI": True, "LO": False}.get(c)
    elif cls in ("threes_no_ceiling", "points_no_ceiling"):
        fav = {"LO": True, "HI": False}.get(c)
    ub = None
    if cls == "threes_yes_floor" and (leg.get("rung") or t["rung"]) == 1 and f.get("ub_dp_yes_1plus") is not None:
        ub = round(100 * f["ub_dp_yes_1plus"], 2)
    out.update(zone_class=c, log_idx_zone=f["log_idx_zone"], idx_flat=f.get("idx_flat"), zone_favourable=fav,
               ub_dp_pp=ub, h1_player="H1_PLAYER" in (row.get("flags") or []),
               data_flags=[x for x in (row.get("flags") or []) if x.startswith(("STALE", "INCOMPLETE", "TWIN_VENDOR",
                                                                                   "TEAM_CHANGED", "LISTED_OUT"))])
    return out


def standing_checks(leg):
    """Standing-rule checks restated (nothing new). Codes ending _BLOCK mirror existing rules."""
    out = []
    t = parse_ticker(leg.get("ticker"))
    s = leg.get("series") or t["series"] or ""
    sd = side_of(leg)
    sport = (leg.get("sport") or "").upper()
    if sport and sport not in CORE_SPORTS:
        out.append("NON_CORE_SPORT_BLOCK")
    if sport in LIVE_EXCLUDED_SPORTS:
        out.append("NCAAB_LIVE_BLOCK")
    if is_player_prop(s) and sd == "yes" and not s.endswith("PROT"):
        out.append("YES_PROP_NOT_PROT_BLOCK")
    a = leg.get("side_ask")
    if s == "KXNBA3PT" and sd == "no" and a is not None and a >= BP59_PRICE - 1e-9:
        out.append("BP59_PLAIN_3PT_NO_BLOCK")
    if is_player_prop(s) and sd == "no":
        out.append("PLAYER_NO_CEILING_REVIEW")
    return out


def unit_key(leg):
    t = parse_ticker(leg.get("ticker"))
    gk = leg.get("game_key") or t["game_key"]
    if leg.get("player"):
        return (gk, leg["player"])
    if is_player_prop(leg.get("series") or t["series"] or ""):
        return (gk, t["prefix"])
    return (gk, leg.get("ticker"))


def joint_hit(p1, p2, phi):
    """P(both hit) for two legs whose miss indicators have correlation phi."""
    v = p1 * p2 + phi * math.sqrt(p1 * (1 - p1) * p2 * (1 - p2))
    return max(0.0, min(v, min(p1, p2)))


def tag_leg(leg, shadow_index, slate_date):
    t = parse_ticker(leg.get("ticker"))
    z = zone_fields(leg, shadow_index, slate_date)
    cls = leg_class(leg)
    rung = leg.get("rung") if leg.get("rung") is not None else t["rung"]
    notes = []
    if cls == "threes_yes_floor" and rung is not None and rung > 1:
        notes.append("TIGHT_RUNG_YES_THREES")
    row = {"schema_version": SCHEMA, "slate_date": slate_date, "ticker": leg.get("ticker"), "side": side_of(leg),
           "series": leg.get("series") or t["series"], "leg_class": cls, "rung": rung,
           "unit": "|".join(str(x) for x in unit_key(leg)),
           "side_ask": leg.get("side_ask"), "side_bid": leg.get("side_bid"), "p_anchor": mid_of(leg),
           "is_prot": str(leg.get("series") or t["series"] or "").endswith("PROT"),
           "standing": standing_checks(leg), "notes": notes,
           "zone_weight": ZONE_WEIGHT, "zone_action": "NONE", "p_adjust_pp": 0.0,
           "promoted": False, "gate_decision_changed": False, "max_stake_change_usd": 0.0, "result": None}
    row.update(z)
    return row


def audit_ticket(ticket, shadow_index, slate_date):
    legs = ticket.get("legs") or []
    rows = [tag_leg(l, shadow_index, slate_date) for l in legs]
    units = defaultdict(list)
    for r in rows:
        units[r["unit"]].append(r)
    stacks = [u for u, rs in units.items()
              if any(x["leg_class"].startswith("threes") for x in rs) and any(x["leg_class"].startswith("points") for x in rs)]
    multi_rung = [u for u, rs in units.items()
                  if len({x["rung"] for x in rs if x["leg_class"].startswith("threes")}) > 1]
    per_def = defaultdict(int)
    for r in rows:
        if r["leg_class"] == "threes_yes_floor":
            per_def[(parse_ticker(r["ticker"])["teams"], r["opponent"])] += 1
    mx = max(per_def.values(), default=0)
    cls = defaultdict(int)
    for r in rows:
        if r["leg_class"].startswith("threes"):
            cls[r["leg_class"] + ":" + r["zone_class"]] += 1
    info = []
    if mx >= INFO_SAME_DEFENCE:
        info.append("SAME_DEFENCE_%d_YES_THREES" % mx)
    if stacks:
        info.append("SAME_PLAYER_STACKS_%d" % len(stacks))
    if multi_rung:
        info.append("SAME_PLAYER_TWO_THREES_RUNGS_%d" % len(multi_rung))
    blocks = sorted({c for r in rows for c in r["standing"] if c.endswith("_BLOCK")})
    reviews = sorted({c for r in rows for c in r["standing"] if c.endswith("_REVIEW")})
    exp_miss = sum(1 - r["p_anchor"] for r in rows if r["p_anchor"] is not None)
    summary = {"schema_version": SCHEMA, "row_type": "ticket", "slate_date": slate_date, "tag": ticket.get("tag"),
               "stake_usd": ticket.get("stake_usd"), "target_multiple": ticket.get("target_multiple"),
               "n_legs": len(rows), "n_units": len(units), "expected_misses_at_anchor": round(exp_miss, 2),
               "threes_by_class": dict(cls), "max_yes_threes_vs_one_defence": mx,
               "same_player_stacks": len(stacks), "same_player_two_threes_rungs": len(multi_rung),
               "tight_rung_yes_threes": sum(1 for r in rows if "TIGHT_RUNG_YES_THREES" in r["notes"]),
               "threes_no_ceilings": sum(1 for r in rows if r["leg_class"] == "threes_no_ceiling"),
               "standing_blocks": blocks, "standing_reviews": reviews, "info": info,
               "zone_action": "NONE", "verdict_changed_by_zone": False, "max_stake_change_usd": 0.0}
    return rows, summary


def wave_exposure(tickets_rows, cap_unit=CAP_UNIT_SHARE, cap_tight=CAP_TIGHT_RUNG_SHARE):
    """tickets_rows: list of (stake_usd, leg rows). Dollars of tickets that carry each unit / leg."""
    total = sum(s for s, _ in tickets_rows)
    unit_d, unit_n, leg_d, meta = defaultdict(float), defaultdict(int), defaultdict(float), {}
    for stake, rows in tickets_rows:
        for u in {r["unit"] for r in rows}:
            unit_d[u] += stake
            unit_n[u] += 1
        for k in {(r["ticker"], r["side"]) for r in rows}:
            leg_d[k] += stake
        for r in rows:
            meta[(r["ticker"], r["side"])] = r
    out = []
    for u, d in unit_d.items():
        out.append({"schema_version": SCHEMA, "row_type": "unit_exposure", "unit": u, "tickets": unit_n[u],
                    "dollars": round(d, 2), "share_of_slate": round(d / total, 4) if total else None,
                    "over_shadow_cap": bool(total and d / total > cap_unit + 1e-9), "cap_share": cap_unit,
                    "action": "NONE"})
    for k, d in leg_d.items():
        r = meta[k]
        if r["leg_class"].startswith("threes"):
            tight = "TIGHT_RUNG_YES_THREES" in r["notes"]
            out.append({"schema_version": SCHEMA, "row_type": "threes_leg_exposure", "ticker": k[0], "side": k[1],
                        "leg_class": r["leg_class"], "rung": r["rung"], "zone_class": r["zone_class"],
                        "opponent": r["opponent"], "side_ask": r["side_ask"], "dollars": round(d, 2),
                        "share_of_slate": round(d / total, 4) if total else None, "tight_rung": tight,
                        "over_shadow_cap": bool(total and tight and d / total > cap_tight + 1e-9),
                        "action": "NONE"})
    return total, out


def next_leg_switch_player(candidates, capped_units, held_units):
    """Rule X1. candidates: dicts with unit, rung_rank (1 = safest rung of that ladder), p_anchor.
    A unit at its cap is skipped entirely: its tighter rungs are never offered."""
    pool = [c for c in candidates if c["rung_rank"] == 1 and c["unit"] not in capped_units
            and c["unit"] not in held_units]
    pool.sort(key=lambda c: (-c["p_anchor"], c["unit"]))
    return pool[0] if pool else None


def validate(row):
    bad = []
    if row.get("zone_action", "NONE") != "NONE":
        bad.append("zone_action must be NONE while unpromoted")
    if row.get("max_stake_change_usd", 0.0) != 0.0:
        bad.append("stake change must be 0")
    if row.get("p_adjust_pp", 0.0) != 0.0:
        bad.append("probability adjustment must be 0")
    if row.get("row_type") is None and row.get("promoted") is not False:
        bad.append("promoted must be false")
    if any(part in k.lower() for k in row for part in BANNED_KEY_PARTS):
        bad.append("accuracy-allowed field present")
    return bad


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


PREBET_KEYS = ("ticker", "side", "series", "side_ask", "side_bid", "model_p", "phase", "game_key", "player",
               "rung", "sport")


def load_ticket(path):
    """Reads pre-bet fields only: leg list, quotes at placement, stake. No settlement field is touched."""
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    if not d.get("placed"):
        return None
    return {"tag": d.get("tag"), "stake_usd": d.get("all_in") or d.get("stake") or 0.0,
            "target_multiple": d.get("target_multiple"),
            "legs": [{k: l.get(k) for k in PREBET_KEYS} for l in d.get("legs", [])]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--shadow")
    ap.add_argument("--tickets")
    ap.add_argument("--slate")
    ap.add_argument("--out-legs")
    ap.add_argument("--out-tickets")
    ap.add_argument("--out-exposure")
    a = ap.parse_args(argv)
    if a.selftest:
        import unittest
        import test_leg_rules_cla327 as t
        res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromModule(t))
        return 0 if res.wasSuccessful() else 1
    sh = {(r["kalshi_teams"], r["kalshi_player_prefix"]): r for r in read_jsonl(a.shadow)
          if r.get("row_type") == "player"}
    slate = a.slate
    leg_rows, tix, pairs = [], [], []
    for p in sorted(glob.glob(a.tickets)):
        t = load_ticket(p)
        if not t:
            continue
        rows, summ = audit_ticket(t, sh, slate)
        for r in rows:
            r["ticket_tag"] = t["tag"]
        leg_rows += rows
        tix.append(summ)
        pairs.append((t["stake_usd"], rows))
    total, exp = wave_exposure(pairs)
    bad = [b for r in leg_rows + tix + exp for b in validate(r)]
    if bad:
        print("refusing to write:", bad[:5], file=sys.stderr)
        return 2
    write_jsonl(a.out_legs, leg_rows)
    write_jsonl(a.out_tickets, tix)
    write_jsonl(a.out_exposure, exp)
    print(f"tickets {len(tix)} legs {len(leg_rows)} slate dollars {total:.2f} exposure rows {len(exp)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""CLA-334: NHL shots-on-goal (SOG) leg rules. Shadow only: never places, sizes or blocks a bet.

NOT EXECUTED. python3 is refused in the Claude Architect worker session (2026-12-27), so this
file is a desk-checked port of three jq stages that did run inline:

  rule_rows(rows, fixed=False)  <- stage_r_rules.jq        (the program behind shadow_rules_2026-12-27.jsonl)
  rule_rows(rows, fixed=True)   <- stage_r_rules_fixed.jq  (seven defects corrected; see README.md)
  pm_classify(row)              <- stage_pm_classify.jq
  ticket_lint(rows)             <- stage_t_ticket_lint.jq

Before trusting it, run:
  python3 cla334_sog_leg_rules.py --selftest
  python3 -m unittest test_cla334_sog_leg_rules -v
Both compare against tests/expected_*.jsonl, which are jq outputs.

jq behaviours mirrored on purpose:
  * `a // b` treats null AND false as missing (_alt).
  * jq orders null < false < true < numbers < strings < arrays (_jqkey); `[x, null] | min` is null.
  * sort_by and group_by are stable; group_by returns groups in key order.
  * min_by keeps the first minimal element (Python min does the same).
  * jq round is half away from zero; _r4 uses floor(x + 0.5) (inputs here are never negative).
  * `tostring` leaves strings alone; ids should be strings or integers (a float id prints
    differently in jq 1.6 and Python).
Input rows are read only; no database, network or production module is touched.
"""
import argparse
import json
import math
import os
import sys

SOG = "player_shots_on_goal"
P_EMIT, P_BAR, P_CORE = 0.85, 0.90, 0.93
ATT_MIN, CONV_MIN, CONV_HI, FRESH_DAYS = 5.5, 0.986, 1.030, 14
HIT_CORE, HIT_WATCH = 0.976, 0.912          # in-sample class hit rates, report section 4
TEAM_CAP, GAME_CAP = 2, 3
WATCH_BANNED = ("dabble_16", "kalshi_250x", "kalshi_500x", "kalshi_1000x")
ELIGIBLE = ("CORE", "WATCH")


def _alt(x, default):
    return default if (x is None or x is False) else x


def _ts(x):
    if x is None:
        return "null"
    if x is True:
        return "true"
    if x is False:
        return "false"
    if isinstance(x, str):
        return x
    return json.dumps(x)


def _jqkey(v):
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    if isinstance(v, list):
        return (5, [_jqkey(x) for x in v])
    raise TypeError("unsupported sort key: %r" % (v,))


def _group_by(rows, keyf):
    keyed = [(_jqkey(keyf(r)), r) for r in rows]
    out = []
    for k in sorted(set(k for k, _ in keyed)):
        out.append([r for kk, r in keyed if kk == k])
    return out


def _sort_by(rows, keyf):
    return sorted(rows, key=lambda r: _jqkey(keyf(r)))


def _r4(x):
    return math.floor(x * 10000 + 0.5) / 10000


def _cat(a, b):
    return ("" if a is None else a) + "|" + ("" if b is None else b)


def rule_rows(rows, fixed=False):
    out = []
    for r in rows:
        if not isinstance(r, dict) or r.get("row_type") != "player":
            continue
        rungs = (r.get("sog") or {}).get("rungs") or []
        if fixed:
            k1 = next((x for x in rungs if isinstance(x, dict) and x.get("k") == 1), None)
        else:
            k1 = rungs[0] if rungs else None
        if not k1 or k1.get("p_prod") is None:
            continue
        pp, pb = k1.get("p_prod"), k1.get("p_blend")
        if pb is None:
            pmin = pp if fixed else None
        else:
            pmin = min(pp, pb)
        if pmin is None or not (pmin >= P_EMIT):
            continue
        feat = r.get("features") or {}
        att, cr = feat.get("att_pg"), feat.get("conv_ratio")
        stalewin = "STALE_PLAYER_WINDOW" in _alt(r.get("flags"), [])
        gen, start = r.get("prod_generated_utc"), r.get("start_utc")
        c = {"c_p90": pmin >= P_BAR, "c_p93": pmin >= P_CORE}
        if fixed:
            c["c_blend"] = pb is not None
        c["c_att"] = att is not None and att >= ATT_MIN
        c["c_conv"] = cr is not None and cr >= CONV_MIN
        c["c_fresh"] = (_alt(r.get("days_since_player_game"), 99) <= FRESH_DAYS) and not stalewin
        c["c_pregame"] = gen is not None and start is not None and gen[0:19] < start[0:19]
        if not c["c_p90"]:
            tier = "BELOW_BAR"
        elif (not c["c_fresh"]) or (not c["c_pregame"]) or (fixed and not c["c_blend"]):
            tier = "HOLD"
        elif c["c_p93"] and c["c_att"] and c["c_conv"]:
            tier = "CORE"
        else:
            tier = "WATCH"
        reasons = []
        if not c["c_p90"]:
            reasons.append("P_MIN_LT_090")
        if c["c_p90"] and not c["c_p93"]:
            reasons.append("P_MIN_LT_093")
        if fixed and not c["c_blend"]:
            reasons.append("P_BLEND_MISSING")
        if fixed and att is None:
            reasons.append("ATT_PG_MISSING")
        elif not c["c_att"]:
            reasons.append("ATT_PG_LT_5_5")
        if fixed and cr is None:
            reasons.append("CONV_MISSING")
        elif not c["c_conv"]:
            reasons.append("CONV_LO")
        if not c["c_fresh"]:
            reasons.append("STALE_OR_RETURNING")
        if not c["c_pregame"]:
            reasons.append("FORECAST_NOT_PREGAME")
        if cr is None:
            conv_class = None
        elif cr < CONV_MIN:
            conv_class = "LO"
        elif cr > CONV_HI:
            conv_class = "HI"
        else:
            conv_class = "MID"
        out.append({
            "schema_version": "cla334.rules.v1", "row_type": "leg", "sport": "nhl",
            "slate_date": r.get("slate_date"), "event_id": r.get("event_id"),
            "start_utc": start, "team": r.get("team"), "opponent": r.get("opponent"),
            "player_id": r.get("player_id"), "player_name": r.get("player_name"),
            "position": r.get("position"), "market": SOG, "side": "yes", "rung": 1,
            "dabble_line": 0.5, "p_prod": pp, "p_blend": pb, "p_min": pmin,
            "att_pg": att, "conv_ratio": cr, "conv_class": conv_class,
            "opp_block_idx": feat.get("opp_block_idx"), "blocked_share": feat.get("blocked_share"),
            "missed_share": feat.get("missed_share"), "source_status": r.get("status"),
            "days_since_player_game": r.get("days_since_player_game"), "checks": c,
            "tier": tier, "reasons": reasons,
            "class_hit_backtest": HIT_CORE if tier == "CORE" else (HIT_WATCH if tier == "WATCH" else None),
            "venue": {"kalshi": "NO_SERIES", "dabble": "LINE_NOT_SEEN"},
            "action": "NONE", "promoted": False, "gate_decision_changed": False,
            "leg_adjust_pp": 0, "max_stake_change_usd": 0, "result": None,
        })

    def pkey(x):
        return _ts(x["event_id"]) + "|" + _ts(x["player_id"])

    def tflag(x):
        return 0 if x["tier"] == "CORE" else 1

    if fixed:
        out = [min(g, key=lambda x: x["p_min"]) for g in _group_by(out, pkey)]
        team_key = lambda x: _ts(x["event_id"]) + "|" + _alt(x["team"], "")
        game_key = lambda x: _ts(x["event_id"])
        rank_key = lambda x: [tflag(x), 0 - x["p_min"], _ts(x["player_id"])]
    else:
        team_key = lambda x: _cat(x["event_id"], x["team"])
        game_key = lambda x: x["event_id"]
        rank_key = lambda x: [tflag(x), 0 - x["p_min"]]

    e1 = []
    for g in _group_by([x for x in out if x["tier"] in ELIGIBLE], team_key):
        for i, x in enumerate(_sort_by(g, rank_key)):
            e1.append(dict(x, team_rank=i + 1))
    e2 = []
    for g in _group_by(e1, game_key):
        for i, x in enumerate(_sort_by(g, rank_key)):
            e2.append(dict(x, game_rank=i + 1))
    rest = [dict(x, team_rank=None, game_rank=None) for x in out if x["tier"] not in ELIGIBLE]

    res = []
    if fixed:
        capped = {}
        for g in _group_by([x for x in e2 if x["team_rank"] <= TEAM_CAP], game_key):
            for i, x in enumerate(_sort_by(g, rank_key)):
                capped[pkey(x)] = i + 1
        for x in e2 + rest:
            grc = capped.get(pkey(x))
            res.append(dict(x, game_rank_capped=grc, cap_ok=(grc is not None and grc <= GAME_CAP)))
        return _sort_by(res, lambda x: [x["start_utc"], _ts(x["event_id"]), x["team"],
                                        _alt(x["team_rank"], 99), _ts(x["player_id"])])
    for x in e2 + rest:
        ok = x["team_rank"] is not None and x["team_rank"] <= TEAM_CAP and x["game_rank"] <= GAME_CAP
        res.append(dict(x, cap_ok=ok))
    return _sort_by(res, lambda x: [x["start_utc"], x["event_id"], x["team"], _alt(x["team_rank"], 99)])


def pm_classify(row):
    k, y, att, blk, mis, short = (row.get(f) for f in ("k", "y", "att", "blk", "mis", "short"))
    if y >= k:
        cls = "HIT"
    elif att < k:
        cls = "MISS_VOLUME"
    elif mis == 0:
        cls = "MISS_CONV_BLOCKED"
    elif blk == 0:
        cls = "MISS_CONV_MISSED"
    else:
        cls = "MISS_CONV_MIXED"
    toi_short = None if short is None else (short == 1)
    return dict(row, pm_class=cls, toi_short=toi_short, pbp_sog_gt_box=((att - blk - mis) > y))


def ticket_lint(rows):
    rules = {}
    for r in rows:
        if isinstance(r, dict) and r.get("row_type") == "leg":
            rules[_ts(r.get("event_id")) + "|" + _ts(r.get("player_id"))] = (r.get("tier"), r.get("class_hit_backtest"))
    out = []
    for t in rows:
        if not isinstance(t, dict) or t.get("row_type") != "ticket":
            continue
        legs = _alt(t.get("legs"), [])
        sog = [l for l in legs if l.get("market") == SOG]
        sog_yes = [l for l in sog if l.get("side") == "yes"]
        joined = [rules.get(_ts(l.get("event_id")) + "|" + _ts(l.get("player_id")), (None, None)) for l in sog_yes]
        product = t.get("product")
        is_kalshi = str(_alt(product, "")).startswith("kalshi")
        n_watch = sum(1 for tier, _ in joined if tier == "WATCH")

        def over(keys, cap):
            return any(keys.count(k) > cap for k in set(keys))

        v = []
        if over([_ts(l.get("player_id")) for l in legs if l.get("player_id") is not None], 1):
            v.append("SAME_PLAYER_STACK")
        if any(_alt(l.get("rung"), 1) >= 2 for l in sog_yes):
            v.append("SOG_RUNG_GT_1")
        if any(tier in (None, "BELOW_BAR", "HOLD") for tier, _ in joined):
            v.append("SOG_NOT_IN_RULES")
        if over([_ts(l.get("event_id")) + "|" + _alt(l.get("team"), "") for l in sog], TEAM_CAP):
            v.append("SOG_TEAM_CAP")
        if over([_ts(l.get("event_id")) for l in sog], GAME_CAP):
            v.append("SOG_GAME_CAP")
        if n_watch > 1 or (n_watch > 0 and product in WATCH_BANNED):
            v.append("SOG_WATCH_CAP")
        if (is_kalshi and len(sog) > 3) or (product == "dabble_16" and len(sog) > 6):
            v.append("SOG_COUNT_CAP")
        if product == "dabble_16" and len(legs) != 16:
            v.append("DABBLE_NOT_16")
        if is_kalshi and any(l.get("side") == "no" for l in sog):
            v.append("SOG_NO_ON_KALSHI")
        exp_miss, block = 0, 1
        for _, h in joined:
            hh = _alt(h, 0.90)
            exp_miss = exp_miss + (1 - hh)
            block = block * hh
        out.append({
            "schema_version": "cla334.ticket.v1", "ticket_id": t.get("ticket_id"), "product": product,
            "stake_usd": t.get("stake_usd"), "n_legs": len(legs), "n_sog_legs": len(sog),
            "violations": sorted(set(v)), "sog_expected_misses": _r4(exp_miss), "sog_block_hit": _r4(block),
            "verdict": "FLAG" if v else "PASS", "action": "NONE",
            "gate_decision_changed": False, "max_stake_change_usd": 0,
        })
    return out


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def same(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


def selftest(base=None):
    tdir = os.path.join(base or os.path.dirname(os.path.abspath(__file__)), "tests")
    rd = lambda name: read_jsonl(os.path.join(tdir, name))
    players = rd("fixture_shadow_players.jsonl")
    cases = [
        ("stage_r original", rule_rows(players, fixed=False), rd("expected_stage_r.jsonl")),
        ("stage_r fixed", rule_rows(players, fixed=True), rd("expected_stage_r_fixed.jsonl")),
        ("pm_classify", [pm_classify(r) for r in rd("fixture_pm.jsonl")], rd("expected_pm.jsonl")),
        ("ticket_lint", ticket_lint(rd("expected_stage_r_fixed.jsonl") + rd("fixture_rule_rows_extra.jsonl")
                                    + rd("fixture_tickets.jsonl")), rd("expected_tickets.jsonl")),
    ]
    bad = 0
    for name, got, want in cases:
        ok = same(got, want)
        bad += 0 if ok else 1
        print("%-18s %s (%d rows, expected %d)" % (name, "PASS" if ok else "FAIL", len(got), len(want)))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-334 SOG leg rules (shadow only)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--stage", choices=["rules", "rules_fixed", "pm", "tickets"])
    ap.add_argument("inputs", nargs="*", help="JSONL inputs, concatenated in order")
    a = ap.parse_args(argv)
    if a.selftest:
        return 1 if selftest() else 0
    if not a.stage:
        ap.error("give --selftest or --stage")
    rows = [r for p in a.inputs for r in read_jsonl(p)]
    if a.stage == "pm":
        res = [pm_classify(r) for r in rows]
    elif a.stage == "tickets":
        res = ticket_lint(rows)
    else:
        res = rule_rows(rows, fixed=(a.stage == "rules_fixed"))
    for r in res:
        sys.stdout.write(json.dumps(r, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

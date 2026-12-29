#!/usr/bin/env python3
"""CLA-336 arena / official-scorer SOG rule stage, slip lint and grader.

Port of the jq bodies stage5_rules(.jq|_v2.jq), stage6_sliplint(.jq|_v2.jq) and
stage7_grade(.jq|_v2.jq). Research/shadow only: reads JSONL files, writes JSONL,
never opens a database, never touches the network, places nothing.

STATUS: written in a session where every python3 form was refused, so this file
and its tests have NOT been executed. The jq goldens in tests/ are the reference.

version="v1" reproduces the bodies that produced rules336_<date>.jsonl;
version="v2" (default) applies the fixes listed in README.md (floor rung choice,
raw-probability ranking, null guards, stat-label normalisation).
"""
import argparse
import json
import math
import os
import re
import sys

HI = 0.008
LO = -0.008
RHO_SAME_GAME = 0.03
SOG_RE = re.compile(r"[^a-z]")


def c_round(y):
    """C round(): half away from zero (what jq `round` does)."""
    f = math.floor(y)
    d = y - f
    if d > 0.5:
        return f + 1
    if d < 0.5:
        return f
    return f + 1 if y > 0 else f


def r4(x):
    if x is None:
        return None
    return c_round(x * 10000) / 10000


def jkey(v):
    """jq sort order: null < false < true < numbers < strings < arrays < objects."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v.encode("utf-8"))
    if isinstance(v, (list, tuple)):
        return (5, tuple(jkey(x) for x in v))
    return (6, json.dumps(v, sort_keys=True))


def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def dump_jsonl(rows, path):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def _bucket(r):
    v = r.get("arena_v_own_k82")
    if r.get("neutral_site") is True or v is None:
        return "na"
    if v >= HI:
        return "high"
    if v <= LO:
        return "low"
    return "mid"


def _pick(rungs, pred, highest):
    c = [x for x in rungs if pred(x)]
    if not c:
        return None
    ks = [x["k"] for x in c]
    k = max(ks) if highest else min(ks)
    # jq max_by keeps the last maximal element, min_by the first minimal one
    m = [x for x in c if x["k"] == k]
    return m[-1] if highest else m[0]


def build_rules(feed_rows, version="v2"):
    out = []
    for r in feed_rows:
        if r.get("status") != "OK":
            continue
        v = r.get("arena_v_own_k82")
        b = _bucket(r)
        rungs = [x for x in (r.get("rungs") or []) if x.get("p_yes") is not None]
        f85 = _pick(rungs, lambda x: x["p_yes"] >= 0.85, True)
        if version == "v1":
            f = f85
        else:
            f90 = _pick(rungs, lambda x: x["p_yes"] >= 0.90, True)
            f = f90 if f90 is not None else f85
        o = _pick(rungs, lambda x: x["k"] >= 2 and x["p_yes"] >= 0.80, True)
        c = _pick(rungs, lambda x: (1 - x["p_yes"]) >= 0.92, False)
        cands = []
        if f is not None:
            cands.append(("FLOOR_90" if f["p_yes"] >= 0.90 else "FLOOR_85", "more",
                          f["k"], f["p_yes"], f.get("p_yes_tilt_own82")))
        if o is not None and (f is None or o["k"] != f["k"]):
            cands.append(("OVER_80", "more", o["k"], o["p_yes"], o.get("p_yes_tilt_own82")))
        if c is not None:
            t = c.get("p_yes_tilt_own82")
            cands.append(("UNDER_92", "less", c["k"], 1 - c["p_yes"], None if t is None else 1 - t))
        home_rink = r.get("home_rink") or {}
        away_rink = r.get("away_rink") or {}
        is_home = r.get("is_home") is True
        seen = r.get("kalshi_sog_series_seen") is True
        neutral = r.get("neutral_site") is True
        e_away = away_rink.get("e82")
        for role, direction, k, p, pt in cands:
            flags = []
            if role == "FLOOR_90" and b == "high" and p < 0.93:
                flags.append("S1_HIGH_RINK_THIN_FLOOR")
            if version == "v1":
                low_home = e_away is None or e_away <= LO  # jq: null <= number is true
            else:
                low_home = e_away is not None and e_away <= LO
            if direction == "less" and not is_home and low_home:
                flags.append("S2_ROAD_LOW_HOME_RINK_CEILING")
            if neutral:
                flags.append("NEUTRAL_SITE_RINK_NA")
            if (r.get("team_games_missing") or 0) > 0 or (r.get("opp_games_missing") or 0) > 0:
                flags.append("RINK_STATE_STALE")
            if seen:
                kv = "PAPER_ONLY_NEW_CATEGORY_PROT_REQUIRED" if direction == "more" else "BLOCK_NO_CEILING"
            else:
                kv = "NOT_LISTED"
            if role == "FLOOR_90":
                dv = "ANCHOR_OK"
            elif role in ("FLOOR_85", "OVER_80"):
                dv = "FILLER_ONLY"
            else:
                dv = "FILLER_LAST_RESORT"
            out.append({
                "schema": "cla336.rules.v1", "slate_date": r.get("slate_date"),
                "game_id": r.get("game_id"), "start_utc": r.get("start_utc"),
                "venue": r.get("venue"), "home": r.get("home"), "away": r.get("away"),
                "athlete_id": r.get("athlete_id"), "player": r.get("player"),
                "team": r.get("team"), "is_home": r.get("is_home"),
                "stat": "shots_on_goal", "role": role, "direction": direction, "k": k,
                "dabble_line": k - 0.5, "p_model": r4(p), "p_used": r4(p),
                "p_rink_tilt_info": r4(pt), "rink_bucket": b, "rink_v_own_k82": r4(v),
                "host_e82": r4(home_rink.get("e82")),
                "own_home_e82": r4(home_rink.get("e82") if is_home else e_away),
                "neutral_site": neutral, "kalshi_sog_series_seen": seen,
                "kalshi_verdict": kv, "dabble_verdict": dv, "shadow_flags": flags,
                "rink_action": "NONE", "stake_usd_change": 0,
                "prot_required_on_yes": True, "_p_raw": p,
            })
    # group_by([game_id, direction]) is a stable sort on that key
    out.sort(key=lambda x: jkey([x["game_id"], x["direction"]]))
    ranked = []
    i = 0
    while i < len(out):
        j = i
        gk = jkey([out[i]["game_id"], out[i]["direction"]])
        while j < len(out) and jkey([out[j]["game_id"], out[j]["direction"]]) == gk:
            j += 1
        grp = out[i:j]
        if version == "v1":
            grp.sort(key=lambda x: jkey([0 - x["p_model"], x["player"]]))
        else:
            grp.sort(key=lambda x: jkey([0 - x["_p_raw"], x["player"], x["athlete_id"], x["k"]]))
        for n, row in enumerate(grp):
            row = dict(row)
            del row["_p_raw"]
            row["game_dir_rank"] = n + 1
            ranked.append(row)
        i = j
    ranked.sort(key=lambda x: jkey([x["game_id"], x["direction"], x["game_dir_rank"]]))
    return ranked


def _is_sog(leg, version):
    if version == "v1":
        return leg.get("stat") == "shots_on_goal"
    t = SOG_RE.sub("", (leg.get("stat") or "").lower())
    return t == "sog" or "shotsongoal" in t


def lint_slip(slip, version="v2"):
    if version == "v1":
        legs = slip["legs"]  # v1 fails on a slip without legs, as the jq body does
    else:
        legs = slip.get("legs") or []
    sog = [x for x in legs if _is_sog(x, version)]
    groups = {}
    for x in sorted(sog, key=lambda x: jkey(x.get("game_id"))):
        groups.setdefault(json.dumps(x.get("game_id")), []).append(x)
    glist = list(groups.values())
    pairs = [(g[i], g[j]) for g in glist for i in range(len(g)) for j in range(i + 1, len(g))]
    missing_p = any(x.get("p") is None for x in legs)

    def lt(p, t):
        if p is None:
            return version == "v1"  # jq: null < number is true
        return p < t

    vio = []
    if version != "v1" and missing_p:
        vio.append("L0_LEG_MISSING_P")
    if len(legs) != 16:
        vio.append("L1_NOT_16_LEGS")
    if len(sog) > 4:
        vio.append("L2_SOG_OVER_SLIP_CAP_4")
    if any(len(g) > 2 for g in glist):
        vio.append("L3_SOG_SAME_GAME_OVER_2")
    if any(a.get("direction") != b.get("direction") for a, b in pairs):
        vio.append("L4_SOG_OVER_UNDER_SAME_GAME")
    if any(lt(x.get("p"), 0.80) for x in sog):
        vio.append("L5_SOG_LEG_BELOW_80")
    if version == "v1":
        names = [jkey(x.get("player")) for x in sog]
    else:
        names = [x.get("player") for x in sog if x.get("player") is not None]
    if len(set(names)) < len(names):
        vio.append("L6_SAME_PLAYER_TWICE")
    if any(x.get("direction") == "less" and lt(x.get("p"), 0.92) for x in sog):
        vio.append("L7_SOG_UNDER_BELOW_92")
    if any(x.get("rink_action") is not None and x.get("rink_action") != "NONE" for x in sog):
        vio.append("L8_RINK_USED_AS_SIGNAL")

    if missing_p and version != "v1":
        p_all = None
    else:
        prod = 1
        for x in legs:
            prod = prod * x["p"]  # v1 raises on a missing p, as the jq body does
        p_all = r4(prod)
    fac = 1
    for a, b in pairs:
        pa, pb = a.get("p"), b.get("p")
        if version != "v1" and (pa is None or pb is None or pa <= 0 or pb <= 0):
            f = 1
        else:
            sg = 1 if a.get("direction") == b.get("direction") else -1
            f = 1 + sg * RHO_SAME_GAME * math.sqrt(((1 - pa) * (1 - pb)) / (pa * pb))
        fac = fac * f
    fac = r4(fac)
    return {
        "schema": "cla336.sliplint.v1", "slip_id": slip.get("slip_id"),
        "n_legs": len(legs), "n_sog": len(sog),
        "sog_legs": [{"player": x.get("player"), "game_id": x.get("game_id"),
                      "direction": x.get("direction"), "line": x.get("line"),
                      "p": x.get("p")} for x in sog],
        "violations": vio, "p_all_independent": p_all, "sog_pair_factor": fac,
        "p_all_adjusted": None if p_all is None else r4(p_all * fac),
        "verdict": "PASS" if not vio else "FAIL",
    }


def _idkey(v, version):
    if version == "v1":
        return v
    if isinstance(v, str):
        return v
    return json.dumps(v)  # jq tostring


def grade_rules(rule_rows, pm_rows, version="v2"):
    pm = {}
    for r in pm_rows:
        if r.get("schema") == "cla241.nhl03.pm.v1":
            pm[_idkey(r.get("athlete_id"), version)] = {"status": r.get("status"), "sog": r.get("actual_sog")}
    out = []
    for r in rule_rows:
        g = pm.get(_idkey(r.get("athlete_id"), version))
        status = "NO_BOX" if g is None else g["status"]
        sog = None if g is None else g["sog"]
        k = r.get("k")
        if status != "GRADED" or sog is None or (version != "v1" and k is None):
            hit = None
        elif r.get("direction") == "more":
            hit = sog >= k
        else:
            hit = sog < k
        out.append({
            "schema": "cla336.rules.pm.v1", "slate_date": r.get("slate_date"),
            "game_id": r.get("game_id"), "athlete_id": r.get("athlete_id"),
            "player": r.get("player"), "team": r.get("team"), "is_home": r.get("is_home"),
            "role": r.get("role"), "direction": r.get("direction"), "k": k,
            "p_used": r.get("p_used"), "rink_bucket": r.get("rink_bucket"),
            "shadow_flags": r.get("shadow_flags"), "game_dir_rank": r.get("game_dir_rank"),
            "grade_status": status, "actual_sog": sog, "leg_hit": hit,
        })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-336 rule stage, slip lint and grader (shadow only)")
    ap.add_argument("--feed", help="CLA-241 shadow feed JSONL (cla241.nhl03.v1)")
    ap.add_argument("--slip", help="JSONL of slips, each with slip_id and legs")
    ap.add_argument("--rules", help="rule rows JSONL (for grading)")
    ap.add_argument("--postmortem", help="CLA-241 post-mortem JSONL (cla241.nhl03.pm.v1)")
    ap.add_argument("--out", help="output JSONL path (default stdout)")
    ap.add_argument("--stage-version", default="v2", choices=["v1", "v2"])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        import unittest
        here = os.path.dirname(os.path.abspath(__file__))
        suite = unittest.defaultTestLoader.discover(here, pattern="test_cla336_rules.py")
        res = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if res.wasSuccessful() else 1
    if a.feed:
        rows = build_rules(load_jsonl(a.feed), a.stage_version)
    elif a.slip:
        rows = [lint_slip(s, a.stage_version) for s in load_jsonl(a.slip)]
    elif a.rules and a.postmortem:
        rows = grade_rules(load_jsonl(a.rules), load_jsonl(a.postmortem), a.stage_version)
    else:
        ap.error("give --feed, or --slip, or --rules with --postmortem, or --selftest")
    if a.out:
        dump_jsonl(rows, a.out)
    else:
        for r in rows:
            sys.stdout.write(json.dumps(r, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

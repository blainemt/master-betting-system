#!/usr/bin/env python3
"""CLA-110 prototype: NHL goalie-confirmation and backup-goalie risk features.

STATUS: research prototype. NOT EXECUTED in the research runner (Python is refused
there). Run `python3 cla110_goalie_risk_proto.py --selftest` before any use; the golden
values in the self-test are the jq numbers quoted in the CLA-110 report.

Reads nothing by itself. Callers pass plain dicts. No database, no network, no orders.
Shadow use only: nothing here may gate or size a live ticket until the promotion
criteria in the report (section 10) are met and the owner approves.

Inputs the caller must supply, all known before puck drop:
  goalie_rows : chronological goalie game rows
                {"s","gid","d","id","n","t","gs","ga","sa","toi"} (CLA-060 goalie_games)
  schedule    : {team: [iso dates of this season's games]} (for the next-day flag)
  status feed : DailyFaceoff / near-tip status per side: CONFIRMED | LIKELY | UNCONFIRMED
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

Q_PRIOR_SHOTS = 600.0          # shrink goals-against-per-shot toward the league rate
LEAGUE_RATE_DEFAULT = 0.100    # used until 5,000 shots are in the running league sum
BACKUP_GP_SHARE = 0.50         # same cut as tail_total_boosters.NHL_BACKUP_GP_SHARE
WEAK_Q = 0.1083                # weak starter: pre-game goals against per shot at or above
WEAK_PAIR_GQ = 0.2050          # sum of both starters' q; about the top third of games
P_DUAL_PLAN_MAX = 0.20         # planning screen on the dual-backup probability

# P(rolling No.1 starts) and P(a builder-backup starts) by schedule slot and No.1 share.
# Measured on 5,966 team-games, 2024-25 to 2026-12-22 (report section 4.2).
P_N1 = {
    ("none", "hi"): 0.728, ("none", "mid"): 0.666, ("none", "lo"): 0.361,
    ("L1", "hi"): 0.638, ("L1", "mid"): 0.572, ("L1", "lo"): 0.359,
    ("L2n1", "hi"): 0.109, ("L2n1", "mid"): 0.067, ("L2n1", "lo"): 0.089,
    ("L2o", "hi"): 0.962, ("L2o", "mid"): 0.847, ("L2o", "lo"): 0.575,
}
P_BK = {
    ("none", "hi"): 0.208, ("none", "mid"): 0.136, ("none", "lo"): 0.163,
    ("L1", "hi"): 0.262, ("L1", "mid"): 0.161, ("L1", "lo"): 0.158,
    ("L2n1", "hi"): 0.678, ("L2n1", "mid"): 0.439, ("L2n1", "lo"): 0.144,
    ("L2o", "hi"): 0.038, ("L2o", "mid"): 0.141, ("L2o", "lo"): 0.400,
}

# Calibrated NO-side probabilities for KXNHLTOTAL by rung and goalie state [report 3.6].
P_NO_OVER = {
    # rung: (clean, weak confirmed pair, dual backup)
    # clean and weak-pair values at rungs 10 and 11 are measured on 1,740 walk-forward
    # test games; every dual-backup value and the rung-12 weak value are judgment shrinks
    10: (0.934, 0.916, 0.900),
    11: (0.959, 0.928, 0.925),
    12: (0.985, 0.980, 0.975),
}


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


def slot(b2b2: bool, n1prev: bool, b2b1: bool) -> str:
    """Schedule slot of a team-game. L2n1 = second leg and the No.1 started yesterday."""
    if b2b2 and n1prev:
        return "L2n1"
    if b2b2:
        return "L2o"
    if b2b1:
        return "L1"
    return "none"


def band(n1share: Optional[float]) -> str:
    if n1share is None:
        return "mid"
    if n1share <= 0.5:
        return "lo"
    return "mid" if n1share < 0.8 else "hi"


def build_team_game_features(goalie_rows: Iterable[Dict[str, Any]],
                             schedule: Optional[Dict[str, List[str]]] = None) -> List[Dict[str, Any]]:
    """One row per team-game with strictly pre-game goalie features (mirror of tg.jsonl).

    State is updated only after the row for a game is emitted, so no feature can see the
    game it describes. Rows must cover every game in order; a gap corrupts the windows.
    """
    by_tg: Dict[tuple, List[Dict[str, Any]]] = defaultdict(list)
    for r in goalie_rows:
        by_tg[(r["d"], r["gid"], r["t"], r["s"])].append(r)
    team: Dict[str, Dict[str, Any]] = {}
    goalie: Dict[int, Dict[str, Any]] = defaultdict(
        lambda: {"ga": 0, "sa": 0, "gs": 0, "last": None, "lastst": None})
    lg = {"ga": 0, "sa": 0}
    out: List[Dict[str, Any]] = []
    for (d, gid, t, s) in sorted(by_tg):
        rows = by_tg[(d, gid, t, s)]
        st = team.get(t)
        if st is None or st["s"] != s:
            st = {"s": s, "games": [], "gp": defaultdict(int)}
        starters = [r for r in rows if r.get("gs") == 1] or [max(rows, key=lambda r: r.get("toi", 0))]
        sid = starters[0]["id"]
        n = len(st["games"])
        last10 = [g["st"] for g in st["games"][-10:]]
        n1 = None
        if last10:
            counts: Dict[int, List[int]] = defaultdict(list)
            for i, x in enumerate(last10):
                counts[x].append(i)
            n1 = max(counts, key=lambda x: (len(counts[x]), counts[x][-1]))  # ties: most recent
        prev = st["games"][-1] if st["games"] else None
        rest = _days(d, prev["d"]) if prev else None
        nxt = None
        if schedule and t in schedule:
            later = [x for x in schedule[t] if x > d]
            nxt = min(later) if later else None
        lgr = lg["ga"] / lg["sa"] if lg["sa"] >= 5000 else LEAGUE_RATE_DEFAULT

        def q(gid_: Optional[int]) -> Optional[float]:
            if gid_ is None:
                return None
            g = goalie[gid_]
            return (g["ga"] + Q_PRIOR_SHOTS * lgr) / (g["sa"] + Q_PRIOR_SHOTS)

        top = max(st["gp"].values()) if st["gp"] else 0
        n1prev = bool(prev and n1 is not None and prev["st"] == n1)
        row = {
            "gid": gid, "s": s, "d": d, "t": t, "st": sid, "n": n,
            "rest": rest, "b2b2": rest == 1, "b2b1": bool(nxt and _days(nxt, d) == 1),
            "n1id": n1, "n1share": (len([x for x in last10 if x == n1]) / len(last10)) if last10 else None,
            "isn1": n1 is not None and n1 == sid, "n1prev": n1prev,
            "gp_share": (st["gp"].get(sid, 0) / top) if top >= 5 else None,
            "st_lgs": goalie[sid]["gs"], "qst": q(sid), "qn1": q(n1),
            "st_b2b": goalie[sid]["lastst"] is not None and _days(d, goalie[sid]["lastst"]) == 1,
        }
        row["slot"] = slot(row["b2b2"], n1prev, row["b2b1"])
        row["band"] = band(row["n1share"])
        out.append(row)
        st["games"].append({"d": d, "st": sid})
        for r in rows:
            if r.get("toi", 0) > 0:
                st["gp"][r["id"]] += 1
                g = goalie[r["id"]]
                g["ga"] += r["ga"]; g["sa"] += r["sa"]; g["gs"] += r.get("gs", 0); g["last"] = d
                if r.get("gs") == 1:
                    g["lastst"] = d
            lg["ga"] += r["ga"]; lg["sa"] += r["sa"]
        team[t] = st
    return out


def role(gp_share: Optional[float]) -> str:
    """As-of role. Unlike the production loader, a goalie with no share counts as backup."""
    if gp_share is None:
        return "unknown"
    return "starter" if gp_share >= BACKUP_GP_SHARE else "backup"


def p_dual_backup(slot_h: str, band_h: str, slot_a: str, band_a: str) -> float:
    """Dual-backup chance from schedule and usage alone (no status yet)."""
    return P_BK[(slot_h, band_h)] * P_BK[(slot_a, band_a)]


LIKELY_TRUST = 0.90            # a LIKELY name started 13 of 14 times (CLA-060 section 2.1)


def p_backup_side(status: str, role_named: str, slot_: str, band_: str) -> float:
    """Chance that this side's starter is a backup, given the status known now.
    The game value is p_backup_side(home) * p_backup_side(away)."""
    ind = 1.0 if role_named in ("backup", "unknown") else 0.0
    if status == "CONFIRMED":
        return ind
    if status == "LIKELY":
        return LIKELY_TRUST * ind + (1.0 - LIKELY_TRUST) * P_BK[(slot_, band_)]
    return P_BK[(slot_, band_)]


def total_leg_decision(rung: int, status_h: str, status_a: str, role_h: str, role_a: str,
                       q_h: Optional[float], q_a: Optional[float], p_dual: float,
                       minutes_to_puck: float, changed_inside_120: bool = False,
                       likely_side_on_b2b: bool = False) -> Dict[str, Any]:
    """Shadow decision for a KXNHLTOTAL NO leg. rung 10 = Over 9.5.
    p_dual is the product of p_backup_side for the two sides."""
    reasons: List[str] = []
    if rung not in P_NO_OVER:
        return {"decision": "REFUSE", "p_cal": None, "reasons": ["rung_below_10_or_unknown"]}
    clean, weak, dual = P_NO_OVER[rung]
    both_conf = status_h == "CONFIRMED" and status_a == "CONFIRMED"
    is_dual = role_h in ("backup", "unknown") and role_a in ("backup", "unknown") and both_conf
    gq = (q_h + q_a) if (q_h is not None and q_a is not None) else None
    if both_conf:
        p = dual if is_dual else (weak if (gq is not None and gq >= WEAK_PAIR_GQ) else clean)
    else:
        p = clean - p_dual * (clean - dual)          # mixture over the unknown starters
        if gq is not None and gq >= WEAK_PAIR_GQ:
            p = min(p, weak)
    if minutes_to_puck > 90:
        reasons.append("outside_T90_window (BP-85a)")
    if not both_conf:
        reasons.append("goalies_not_both_confirmed (BP-85b)")
    if is_dual:
        reasons.append("dual_backup_confirmed")
    if changed_inside_120:
        reasons.append("goalie_changed_inside_T120_recheck")
    if p_dual >= P_DUAL_PLAN_MAX and not both_conf:
        reasons.append("p_dual_backup_at_or_above_0.20")
    binding = [r for r in reasons if "BP-85" in r or r == "dual_backup_confirmed"]
    # tier B is the relaxation proposed for the owner: LIKELY allowed off a back-to-back
    tier_b_ok = (minutes_to_puck <= 90 and not is_dual and p_dual < P_DUAL_PLAN_MAX
                 and "UNCONFIRMED" not in (status_h, status_a) and not changed_inside_120
                 and not likely_side_on_b2b)
    return {"decision": "READY" if not binding else "HOLD", "would_place_tier_b": tier_b_ok,
            "p_cal": round(p, 4), "reasons": reasons}


def skater_leg_decision(market: str, side: str, rung: int, opp_status: str, opp_role: str,
                        opp_q: Optional[float], opp_alt_q: Optional[float], opp_slot: str,
                        top_tier: bool) -> Dict[str, Any]:
    """Shadow flags for one skater leg. market: 'points' or 'sog'. Returns a probability
    shift in points (to be added to the calibrated NO probability) and veto flags."""
    flags: List[str] = []
    shift = 0.0
    confirmed = opp_status == "CONFIRMED"
    worst_q = max([x for x in (opp_q, opp_alt_q) if x is not None], default=None)
    q_used = opp_q if confirmed else worst_q
    if market == "points" and side == "no":
        if rung >= 3 and (opp_role in ("backup", "unknown") or not confirmed):
            flags.append("no3_vs_backup_or_unconfirmed: switch player")
        if rung == 2 and top_tier and q_used is not None and q_used >= WEAK_Q:
            flags.append("no2_top_tier_vs_weak_goalie: switch player")
    if market == "sog" and side == "no" and opp_slot in ("L2n1", "L2o"):
        shift = {3: -2.0, 4: -1.5, 5: -1.0}.get(rung, 0.0)
        if shift:
            flags.append("sog_ceiling_vs_second_leg_opponent")
    return {"veto": any("switch player" in f for f in flags), "p_shift_pts": shift, "flags": flags}


def shadow_row(game: Dict[str, Any], leg: Dict[str, Any], decision: Dict[str, Any]) -> Dict[str, Any]:
    """Flat JSON row for research/live_snipe/boosters/shadow/nhl_goalie_risk_shadow.jsonl."""
    return {"schema": "cla110.v1", **game, **leg, **decision}


def _selftest() -> int:
    ok = True

    def chk(name: str, got: Any, want: Any, tol: float = 1e-4) -> None:
        nonlocal ok
        good = abs(got - want) <= tol if isinstance(want, float) else got == want
        ok = ok and good
        print(("PASS " if good else "FAIL ") + name, got, want)

    chk("slot second leg after No.1", slot(True, True, False), "L2n1")
    chk("slot first leg", slot(False, True, True), "L1")
    chk("band", band(0.8), "hi")
    chk("p_dual both L2n1 hi", p_dual_backup("L2n1", "hi", "L2n1", "hi"), 0.4597, 1e-3)
    chk("p_dual typical", p_dual_backup("none", "mid", "none", "mid"), 0.0185, 1e-3)
    chk("likely starter side", p_backup_side("LIKELY", "starter", "none", "hi"), 0.0208, 1e-4)
    chk("confirmed backup side", p_backup_side("CONFIRMED", "backup", "none", "hi"), 1.0)
    chk("unconfirmed side", p_backup_side("UNCONFIRMED", "starter", "L2n1", "hi"), 0.678, 1e-4)
    d = total_leg_decision(10, "CONFIRMED", "CONFIRMED", "starter", "starter", 0.095, 0.098, 0.02, 60)
    chk("clean ready", d["decision"], "READY"); chk("clean p", d["p_cal"], 0.934)
    d = total_leg_decision(10, "CONFIRMED", "CONFIRMED", "backup", "backup", 0.1, 0.1, 0.3, 60)
    chk("dual hold", d["decision"], "HOLD"); chk("dual p", d["p_cal"], 0.900)
    d = total_leg_decision(10, "LIKELY", "CONFIRMED", "starter", "starter", 0.095, 0.098, 0.04, 60)
    chk("likely hold", d["decision"], "HOLD"); chk("likely tier b", d["would_place_tier_b"], True)
    chk("likely p", d["p_cal"], 0.9326, 1e-4)
    s = skater_leg_decision("points", "no", 3, "CONFIRMED", "backup", 0.1, None, "none", True)
    chk("no3 backup veto", s["veto"], True)
    s = skater_leg_decision("sog", "no", 3, "LIKELY", "starter", 0.1, None, "L2n1", True)
    chk("sog shift", s["p_shift_pts"], -2.0)
    rows = [
        {"s": 2026, "gid": i, "d": "2026-10-%02d" % (2 * i + 1), "id": 1 if i % 3 else 2, "n": "x",
         "t": "AAA", "gs": 1, "ga": 3, "sa": 30, "toi": 3600} for i in range(1, 9)]
    feats = build_team_game_features(rows)
    chk("rows out", len(feats), 8)
    chk("first row has no history", feats[0]["n1id"], None)
    chk("no lookahead in q", feats[0]["qst"], LEAGUE_RATE_DEFAULT)
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    print(__doc__)

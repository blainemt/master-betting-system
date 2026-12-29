#!/usr/bin/env python3
"""CLA-614 opponent shot-blocking (NHL-02) live/sharp annotation prototype.

RESEARCH SHADOW ONLY. NEVER EXECUTED in the authoring runner (python3 refused).
Run `python3 cla614_block_live_gate.py --selftest` before any other use.

Every function returns action == "none": the brief found no gate or boost value.
It writes rows of schema cla614.blk_live.v1 for post-mortem grading only.
No network, no database, no order placement.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

NHL_CUTS = (0.977859, 1.022401)      # blk_idx terciles (full-panel, sort only)
NBA_CUTS = (0.09567, 0.10540)        # odbr terciles (CLA-521)
AST_H2_SHARE = 0.4805                # CLA-610 second-half share, assists
MAX_PLAY_AGE_S = 120.0
MAX_ASOF_LAG_DAYS = 2
RIM_SHARE_MIN = 0.25


def tercile(x: Optional[float], cuts) -> Optional[str]:
    if x is None:
        return None
    if x < cuts[0]:
        return "lo"
    if x < cuts[1]:
        return "mid"
    return "hi"


def poisson_ge(n: int, lam: float) -> float:
    if n <= 0:
        return 1.0
    term, s = math.exp(-lam), 0.0
    for i in range(n):
        s += term
        term *= lam / (i + 1)
    return 1.0 - s


@dataclass
class Leg:
    sport: str
    leg: str
    date: date
    opp: str
    market: str
    side: str
    mid: float
    thr: int = 0
    mean: Optional[float] = None
    tags: dict = field(default_factory=dict)


def nhl_block_annotation(leg: Leg, asof: dict) -> dict:
    """asof[(date, team)] -> {"idx": float, "asof_date": date}."""
    d = asof.get((leg.date, leg.opp))
    if d is None or (leg.date - d["asof_date"]).days > MAX_ASOF_LAG_DAYS:
        return {"blk_idx": None, "blk_tercile": None, "stale": True, "action": "none"}
    return {"blk_idx": d["idx"], "blk_tercile": tercile(d["idx"], NHL_CUTS),
            "stale": False, "action": "none"}


def nhl_intermission_state(snaps: list, side_is_home: bool) -> dict:
    """snaps: live_state_v1 dicts for one game, any order."""
    s = sorted(snaps, key=lambda r: r["fetched_at"])
    p2 = [r for r in s if r.get("status") == "in" and r.get("period") == 2]
    p3 = [r for r in s if r.get("status") == "in" and r.get("period") == 3]
    if not p2 or not p3:
        return {"tape_ok": False, "action": "none"}
    l2, f3 = p2[-1], p3[0]
    ok = ((l2["home_score"], l2["away_score"]) == (f3["home_score"], f3["away_score"])
          and (f3.get("last_play_age_s") or 1e9) < MAX_PLAY_AGE_S
          and not f3.get("score_mismatch_sb_vs_pbp"))
    if not ok:
        return {"tape_ok": False, "action": "none"}
    lead = f3["home_score"] - f3["away_score"]
    return {"tape_ok": True, "lead2": lead if side_is_home else -lead,
            "bs12": None,  # deliberately unused (report 3.1)
            "action": "none"}


def f521_tag(leg: Leg, odbr_asof: dict, rim: Optional[dict] = None,
             rim_status: Optional[str] = None, odbr_ex_rim: Optional[float] = None) -> Optional[dict]:
    if leg.sport != "nba" or leg.market != "player_assists" or leg.side != "no" or leg.mid < 0.90:
        return None
    r = odbr_asof.get((leg.date, leg.opp))
    rim_out = bool(rim and rim_status == "Out" and rim.get("share", 0) >= RIM_SHARE_MIN)
    if rim_out and odbr_ex_rim is not None:
        r = odbr_ex_rim
    tag = tercile(r, NBA_CUTS)
    leg.tags["F521_TAG"] = tag
    return {"F521_TAG": tag, "rim_out": rim_out, "use": "dabble_order_shadow", "action": "none"}


def at_halftime(leg: Leg, h1: int) -> dict:
    leg.tags.pop("F521_TAG", None)          # report 3.5: tercile adds nothing after H1
    if leg.mean is None:
        return {"p_live": None, "action": "none"}
    need = leg.thr - h1
    p_yes = poisson_ge(need, leg.mean * AST_H2_SHARE)
    p = p_yes if leg.side == "yes" else 1.0 - p_yes
    return {"p_live": p, "F521_TAG": None, "action": "none"}


def shadow_row(leg: Leg, phase: str, read_ts: str, **kw) -> dict:
    row = {"schema": "cla614.blk_live.v1", "read_ts": read_ts, "phase": phase,
           "sport": leg.sport, "leg": leg.leg, "mid": leg.mid, "action": "none"}
    row.update(kw)
    return row


def _selftest() -> None:
    d = date(2026, 12, 20)
    leg = Leg("nhl", "KXNHLPTS-X:no", d, "CHI", "player_points", "no", 0.9)
    a = nhl_block_annotation(leg, {(d, "CHI"): {"idx": 0.95, "asof_date": date(2026, 12, 19)}})
    assert a["blk_tercile"] == "lo" and a["action"] == "none" and not a["stale"]
    a = nhl_block_annotation(leg, {(d, "CHI"): {"idx": 0.95, "asof_date": date(2026, 12, 10)}})
    assert a["stale"] and a["blk_idx"] is None
    snaps = [
        {"fetched_at": "1", "status": "in", "period": 2, "home_score": 1, "away_score": 2,
         "last_play_age_s": 30, "score_mismatch_sb_vs_pbp": False},
        {"fetched_at": "2", "status": "in", "period": 3, "home_score": 1, "away_score": 2,
         "last_play_age_s": 40, "score_mismatch_sb_vs_pbp": False},
    ]
    st = nhl_intermission_state(snaps, side_is_home=True)
    assert st["tape_ok"] and st["lead2"] == -1 and st["bs12"] is None
    snaps[1]["home_score"] = 2
    assert not nhl_intermission_state(snaps, True)["tape_ok"]
    nb = Leg("nba", "KXNBAAST-X:no", d, "DEN", "player_assists", "no", 0.93, thr=8, mean=4.0)
    t = f521_tag(nb, {(d, "DEN"): 0.090})
    assert t["F521_TAG"] == "lo" and nb.tags["F521_TAG"] == "lo"
    h = at_halftime(nb, 3)
    assert "F521_TAG" not in nb.tags and 0.0 < h["p_live"] < 1.0
    # need 5 more with lambda 1.922 -> NO prob about 0.954
    assert abs(h["p_live"] - (1 - poisson_ge(5, 4.0 * AST_H2_SHARE))) < 1e-12
    assert f521_tag(Leg("nba", "x", d, "DEN", "player_assists", "no", 0.85), {}) is None
    print(json.dumps({"selftest": "ok"}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        _selftest()
    else:
        ap.print_help()

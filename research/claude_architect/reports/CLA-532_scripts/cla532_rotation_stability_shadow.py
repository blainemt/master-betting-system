#!/usr/bin/env python3
"""CLA-532 cross-sport rotation / minutes-stability shadow tagger (research only).

NOT EXECUTED in the CLA-532 session (python needed approval in the worker
runner). The jq programs in README.md are the reference implementation; run
`python3 cla532_rotation_stability_shadow.py --selftest` before any use.

It never places bets, never sends RFQs, never opens SQLite files and never
changes a live model. Output rows are log-only shadow tags (schema
`cla532.rotation.v1`). No tag here is a veto or a probability input.

Features (all strictly from games on EARLIER slate dates than the leg):
  NBA/NCAAB  minutes window (last 10): mean, SD, start share   (CLA-161/346)
  NHL        TOI window (last 10, seconds): mean, SD, CV; team bottom-six
             forward TOI share (forwards ranked 7+ by TOI) mean and SD over
             the team's last 8 games
  NFL        offensive snap share window (last 6): mean, SD, min
  NCAAF      carry share window (all earlier games): mean, SD
  MLB        starter pitch-count window (last 6 starts of 50+ pitches,
             same season): mean, SD, min
Cuts are the 80th percentile of the feature over rows on earlier dates
(expanding), or a frozen cut from earlier seasons (NFL 0.1622 snap-share SD,
from 2023-2025).
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from dataclasses import dataclass, asdict
from typing import Iterable, Optional, Sequence

SCHEMA = "cla532.rotation.v1"

# Frozen thresholds (CLA-532 report section 6). Changing any of them is a new
# tested version and must be logged in the multiple-testing ledger.
NFL_SNAP_SD_CUT = 0.1622        # 80th pct of as-of snap-share SD, 2023-2025
NFL_COMMITTEE_MIN = 0.40        # any of last 6 snap shares below 0.40
NHL_STAR_TOI_S = 1080           # 18:00 as-of mean TOI
NHL_DEEP_B6_PCTL = 0.80         # team bottom-six share, expanding cut
MLB_PITCH_SD_PCTL = 0.80        # starter pitch-count SD, expanding cut
NBA_VOL_STARTER_SD = 6.0        # CLA-161/346 volatile-starter minutes SD
MIN_HISTORY = {"NBA": 5, "NCAAB": 5, "NHL": 5, "NFL": 4, "NCAAF": 3, "MLB": 3}


def mean(xs: Sequence[float]) -> Optional[float]:
    return sum(xs) / len(xs) if xs else None


def sd(xs: Sequence[float]) -> Optional[float]:
    return statistics.stdev(xs) if len(xs) >= 2 else None


def quantile_floor(xs: Sequence[float], p: float) -> float:
    """Same rule as the jq `q($p)`: sorted[floor((n-1)*p)]."""
    s = sorted(xs)
    return s[int(math.floor((len(s) - 1) * p))]


@dataclass
class Window:
    n: int
    m: Optional[float]
    s: Optional[float]
    lo: Optional[float]

    @classmethod
    def of(cls, xs: Sequence[float]) -> "Window":
        return cls(len(xs), mean(xs), sd(xs), min(xs) if xs else None)


def nhl_bottom_six_share(forward_toi_s: Iterable[int]) -> Optional[float]:
    """Share of team forward TOI played by forwards ranked 7+ by TOI tonight."""
    f = sorted(forward_toi_s, reverse=True)
    tot = sum(f)
    if tot <= 0:
        return None
    return sum(f[6:]) / tot


@dataclass
class ShadowTag:
    schema: str
    sport: str
    leg_ticker: str
    side: str
    slate_date: str
    player_id: str
    team: str
    window: dict
    team_window: Optional[dict]
    tags: list
    cut_values: dict
    mid_at_tag: Optional[float]
    result: Optional[int] = None  # filled by the post-mortem job only


def tag_leg(sport: str, leg: dict, pw: Window, tw: Optional[Window], cuts: dict) -> ShadowTag:
    """Return log-only tags. `leg` keys: ticker, side, date, player_id, team,
    market (e.g. 'points','sog','rec_yds'), mid. pw/tw are as-of windows."""
    tags = []
    if pw.n >= MIN_HISTORY[sport] and pw.s is not None:
        if sport in ("NBA", "NCAAB"):
            if leg.get("start_share", 0) >= 0.5 and pw.s >= NBA_VOL_STARTER_SD and leg["side"] == "no":
                tags.append("VOL_STARTER_NO")          # CLA-161: panel -5.7, placed neutral
        elif sport == "NHL":
            if pw.m and pw.s / pw.m >= cuts["nhl_cv"]:
                tags.append("NHL_VOL_TOI")              # CLA-532: null
            if (tw and tw.m is not None and tw.m >= cuts["nhl_b6m"] and pw.m >= NHL_STAR_TOI_S
                    and leg["side"] == "yes" and leg["market"] == "points"):
                tags.append("NHL_DEEP_STAR_PTS_YES")    # CLA-532 shadow S532-1
        elif sport == "NFL":
            if pw.s >= NFL_SNAP_SD_CUT:
                tags.append("NFL_VOL_SNAP")
            if pw.lo is not None and pw.lo < NFL_COMMITTEE_MIN and leg["side"] == "yes":
                tags.append("NFL_COMMITTEE_YES")        # CLA-532 shadow S532-2
        elif sport == "NCAAF":
            tags.append("NCAAF_LOG_ONLY")               # no priced panel
        elif sport == "MLB":
            if pw.s >= cuts["mlb_ps"]:
                tags.append("MLB_UNSTABLE_LEASH")       # mechanism real, priced
    return ShadowTag(SCHEMA, sport, leg["ticker"], leg["side"], leg["date"], str(leg["player_id"]),
                     leg.get("team", ""), asdict(pw), asdict(tw) if tw else None, tags,
                     cuts, leg.get("mid"))


def _selftest() -> None:
    assert abs(nhl_bottom_six_share([1200] * 6 + [600] * 6) - (3600 / 10800)) < 1e-12
    assert quantile_floor([5, 1, 4, 2, 3], 0.8) == 4
    w = Window.of([0.9, 0.3, 0.8, 0.85])
    assert w.n == 4 and abs(w.lo - 0.3) < 1e-12 and w.s > NFL_SNAP_SD_CUT
    leg = {"ticker": "T", "side": "yes", "date": "2026-12-20", "player_id": 1, "market": "rec_yds", "mid": 0.9}
    t = tag_leg("NFL", leg, w, None, {})
    assert t.tags == ["NFL_VOL_SNAP", "NFL_COMMITTEE_YES"], t.tags
    nleg = {"ticker": "N", "side": "yes", "date": "2026-12-20", "player_id": 2, "market": "points", "mid": 0.7}
    t2 = tag_leg("NHL", nleg, Window.of([1150, 1100, 1200, 1180, 1090]), Window(8, 0.42, 0.02, 0.38),
                 {"nhl_cv": 0.2, "nhl_b6m": 0.41})
    assert t2.tags == ["NHL_DEEP_STAR_PTS_YES"], t2.tags
    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of legs with precomputed windows (pw, tw, cuts)")
    ap.add_argument("--out", help="shadow JSONL output path")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        return
    if not (a.legs and a.out):
        ap.error("--legs and --out required")
    with open(a.legs) as fi, open(a.out, "w") as fo:
        for line in fi:
            r = json.loads(line)
            if r["date"] >= "2026-12-27" and r.get("result") is not None:
                raise SystemExit("holdout: results on/after 2026-12-27 are sealed")
            pw = Window(**r["pw"])
            tw = Window(**r["tw"]) if r.get("tw") else None
            fo.write(json.dumps(asdict(tag_leg(r["sport"], r, pw, tw, r.get("cuts", {})))) + "\n")


if __name__ == "__main__":
    main()

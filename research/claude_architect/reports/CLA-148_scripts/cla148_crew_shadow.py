#!/usr/bin/env python3
"""CLA-148 crew whistle shadow rater (PROTOTYPE, NOT EXECUTED).

Python is refused in the runner that produced the CLA-148 report, so this file
has never been run. The jq program in README.md is the reference
implementation; check this against nba_crew.jsonl before relying on it.

Research only. Reads JSONL game tables, writes shadow rows. It gates nothing,
opens no database and places no bets.

Input rows (one per finished game, any order):
    {"gid": str, "d": "YYYY-MM-DD", "s": int season start year,
     "h": str, "a": str, "refs": [str, ...], "w": float}
`w` is whistles per regulation length (NBA fouls per 48, NCAAB fouls per 40,
NHL power-play opportunities).

Upcoming games use the same layout without `w`; pass them with --upcoming.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

PARAMS = {
    #         K ref   K team  league prior  season carry  n floor  index SD
    "nba":   (100.0,  8.0,    30.0,         0.6,          10.0,    0.70),
    "nhl":   (100.0,  8.0,    30.0,         0.6,          10.0,    0.21),
    "ncaab": (40.0,   4.0,    0.0,          0.6,          5.0,     1.46),
}
IDX_VERSION = "cla148_v1"


def norm_name(name: str) -> str:
    return re.sub(r"[^a-z]", "", (name or "").lower())


class Acc:
    __slots__ = ("n", "s")

    def __init__(self) -> None:
        self.n = 0.0
        self.s = 0.0

    def add(self, v: float) -> None:
        self.n += 1.0
        self.s += v

    def shrunk(self, k: float) -> float:
        return self.s / (self.n + k)


class CrewRater:
    def __init__(self, sport: str) -> None:
        self.sport = sport
        (self.k_ref, self.k_team, self.m0, self.carry,
         self.n_floor, self.idx_sd) = PARAMS[sport]
        self.league = Acc()
        self.prev_mean: Optional[float] = None
        self.team: Dict[str, Acc] = defaultdict(Acc)
        self.ref: Dict[str, Acc] = defaultdict(Acc)
        self.season: Optional[int] = None
        self.asof: Optional[str] = None

    def _roll_season(self, season: int) -> None:
        if self.season is not None and season != self.season:
            if self.league.n > 0:
                self.prev_mean = self.league.s / self.league.n
            self.league = Acc()
            self.team = defaultdict(Acc)
            for acc in self.ref.values():
                acc.n *= self.carry
                acc.s *= self.carry
        self.season = season

    def _league_mean(self, fallback: Optional[float]) -> Optional[float]:
        if self.prev_mean is not None and self.m0 > 0:
            return (self.league.s + self.m0 * self.prev_mean) / (self.league.n + self.m0)
        if self.league.n > 0:
            return self.league.s / self.league.n
        return fallback

    def features(self, g: dict, fallback: Optional[float] = None) -> dict:
        """Features for one game from the current state. Call before update()."""
        refs = [norm_name(r) for r in g.get("refs") or [] if r]
        lg = self._league_mean(fallback)
        th = self.team[g["h"]].shrunk(self.k_team)
        ta = self.team[g["a"]].shrunk(self.k_team)
        ratings = [self.ref[r].shrunk(self.k_ref) for r in refs]
        counts = [self.ref[r].n for r in refs]
        n_min = min(counts) if counts else 0.0
        idx = sum(ratings) if len(refs) >= 2 else None
        usable = idx is not None and n_min >= self.n_floor
        z = (idx / self.idx_sd) if idx is not None else None
        return {
            "sport": self.sport, "event_id": g["gid"], "date": g["d"],
            "crew_names": refs, "asof_through": self.asof,
            "crew_n_min": n_min,
            "crew_n_avg": (sum(counts) / len(counts)) if counts else 0.0,
            "cw_idx": idx, "cw_z": z,
            "flag_high_whistle": bool(usable and z >= 1.0),
            "flag_low_whistle": bool(usable and z <= -1.0),
            "league_base": lg, "team_adj": th + ta,
            "idx_version": IDX_VERSION,
        }

    def run_date(self, games: List[dict]) -> List[dict]:
        """Score every game of one date, then update. No same-date leakage."""
        self._roll_season(games[0]["s"])
        day_mean = sum(g["w"] for g in games) / len(games)
        scored = []
        for g in games:
            row = self.features(g, fallback=day_mean)
            scored.append((g, row))
        for g, row in scored:
            lg = row["league_base"]
            delta = g["w"] - lg
            resid = delta - row["team_adj"]
            self.league.add(g["w"])
            self.team[g["h"]].add(delta)
            self.team[g["a"]].add(delta)
            for r in row["crew_names"]:
                self.ref[r].add(resid)
            row["resid_w"] = resid
        self.asof = games[0]["d"]
        return [row for _, row in scored]


def read_jsonl(path: str) -> Iterable[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def shadow_probability(p_base: float, side_sign: int, cw_z: Optional[float], c: float = 0.0) -> float:
    """p_shadow = sigmoid(logit(p_base) + c * s * cw_z). c stays 0 until promotion."""
    if cw_z is None:
        return p_base
    p = min(max(p_base, 0.01), 0.99)
    logit = math.log(p / (1.0 - p)) + c * side_sign * cw_z
    return 1.0 / (1.0 + math.exp(-logit))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sport", required=True, choices=sorted(PARAMS))
    ap.add_argument("--games", required=True, help="finished games JSONL")
    ap.add_argument("--upcoming", help="games to score without updating")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rater = CrewRater(args.sport)
    seen = set()
    by_date: Dict[str, List[dict]] = defaultdict(list)
    for g in read_jsonl(args.games):
        if g["gid"] in seen or g.get("w") is None or len(g.get("refs") or []) < 2:
            continue
        seen.add(g["gid"])
        by_date[g["d"]].append(g)

    rows: List[dict] = []
    for d in sorted(by_date):
        rows.extend(rater.run_date(by_date[d]))

    if args.upcoming:
        rows = []
        for g in read_jsonl(args.upcoming):
            rater._roll_season(g["s"])
            row = rater.features(g)
            row["crew_fetched_at"] = g.get("fetched_at")
            row["tip_utc"] = g.get("tip_utc")
            row["crew_known_pretip"] = bool(
                g.get("fetched_at") and g.get("tip_utc") and g["fetched_at"] < g["tip_utc"])
            rows.append(row)

    with open(args.out, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()

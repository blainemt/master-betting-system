"""CLA-504 reference port (UNEXECUTED: Python was refused in the runner that wrote it).

Cross-sport "first-read / primary-option share" shadow feature.
Research only: writes shadow rows, never touches live code, tickets, RFQs or databases.
Golden values for a future test are the jq outputs in this folder.
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, asdict

SCHEMA = "cla504.first_read_xsport.v1"
WINDOW = {"nba": 8, "ncaab": 6, "nfl": 8, "ncaaf": 4, "nhl": 10, "mlb": 15}
SUFFIX = {"JR", "SR", "II", "III", "IV"}


def name_key(full_name: str) -> str:
    toks = ["".join(c for c in t.upper() if "A" <= c <= "Z") for t in full_name.split()]
    toks = [t for t in toks if t and t not in SUFFIX]
    return toks[0][:1] + "".join(toks[1:]) if toks else ""


def opportunity_units(sport: str, row: dict) -> float:
    """Per-sport 'first-read' opportunity unit for one player-game."""
    if sport in ("nba", "ncaab"):
        return row["fga"] + 0.44 * row["fta"] + row["tov"]
    if sport in ("nfl", "ncaaf"):
        # charted first-read targets when available (FTN read_thrown == "1"), else all targets
        return row.get("first_read_targets", row["targets"])
    if sport == "nhl":
        return row["pp_toi_sec"]  # power-play share; shots on goal are the even-strength twin
    if sport == "mlb":
        return row["pa"]  # lineup-slot PA share; batting order 1-3 is the 'first read'
    raise ValueError(sport)


@dataclass
class ShadowRow:
    schema_version: str
    sport: str
    slate_date: str
    team: str
    player_key: str
    asof_cutoff_utc: str
    team_games_used: int
    games_played_in_window: int
    share: float
    rank_strict: int
    rank_bucket: str
    leg_ticker: str | None = None
    leg_side: str | None = None
    leg_mid: float | None = None
    flag_low_option_yes_80_85: bool = False
    p_shadow: float | None = None
    promoted: bool = False
    action: str = "NONE"
    stake_usd: float = 0.0


def rank_bucket(rank: int) -> str:
    return "r1-2" if rank <= 2 else ("r3-5" if rank <= 5 else "r6+")


def strict_ranks(sport: str, games: list[dict], team: str, cutoff_utc: str) -> list[dict]:
    """games: [{'g','ts','team','players':[{...}]}]; only games strictly before cutoff are used."""
    prev = sorted((g for g in games if g["team"] == team and g["ts"] < cutoff_utc), key=lambda g: g["ts"])
    prev = prev[-WINDOW[sport]:]
    tot, gp = defaultdict(float), defaultdict(int)
    for g in prev:
        for p in g["players"]:
            k = name_key(p["name"])
            tot[k] += opportunity_units(sport, p)
            gp[k] += 1
    team_total = sum(tot.values()) or 1.0
    ranked = sorted(tot.items(), key=lambda kv: -kv[1])
    return [{"k": k, "share": v / team_total, "rank": i + 1, "gp": gp[k], "ng": len(prev)}
            for i, (k, v) in enumerate(ranked)]


def shadow_rows(sport: str, games: list[dict], legs: list[dict], slate_date: str) -> list[ShadowRow]:
    cutoff = slate_date + "T12:00Z"
    cache: dict[str, list[dict]] = {}
    out = []
    for leg in legs:
        team = leg["team"]
        if team not in cache:
            cache[team] = strict_ranks(sport, games, team, cutoff)
        token = leg["ticker"].split("-")[2].rstrip("0123456789")
        cands = [r for r in cache[team] if r["k"] and token.endswith(r["k"])]
        if not cands:
            continue
        r = max(cands, key=lambda c: len(c["k"]))
        mid = leg.get("mid")
        flag = (leg.get("side") == "yes" and r["rank"] >= 6 and mid is not None and 0.80 <= mid < 0.85)
        out.append(ShadowRow(SCHEMA, sport, slate_date, team, r["k"], cutoff, r["ng"], r["gp"],
                             round(r["share"], 4), r["rank"], rank_bucket(r["rank"]),
                             leg["ticker"], leg.get("side"), mid, flag, mid))  # p_shadow = mid: no offset promoted
    return out


if __name__ == "__main__":
    import sys
    sport, games_path, legs_path, date = sys.argv[1:5]
    games = [json.loads(l) for l in open(games_path)]
    legs = [json.loads(l) for l in open(legs_path)]
    for row in shadow_rows(sport, games, legs, date):
        print(json.dumps(asdict(row)))

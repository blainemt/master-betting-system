"""CLA-515 cross-sport self-creation shadow tagger (research prototype, NOT EXECUTED).

Shadow-only: it writes rows under schema `cla515.selfcreate.v1`. It never changes a probability,
a stake, a ticket or a Dabble slip, and it never touches a live model. It reads only JSON/JSONL
extracts that a caller passes in. It opens no database.

Parity reference: the jq programs in README.md (P2, P4, P5, P6). This port has not been executed in the
CLA-515 runner (python3 needed approval). Before any use, run it against `nhl_asof515.jsonl` and check
that `tipf`, `apg` and the tercile tags match the jq outputs row for row.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from typing import Iterable, Optional

SCHEMA = "cla515.selfcreate.v1"

# Fixed cut points (frozen from pre-test windows; do not refit on test data)
NHL_TIPF_CUTS_F = (0.122, 0.19)      # forwards, production rows before 2026-11-15
NFL_YACF_CUTS = (0.325, 0.42)        # WR/TE/RB rows, 2022-2023
NCAAB_LEAGUE_UAF = 0.4651            # pre-holdout league unassisted share of made FG
NFL_LEAGUE_YACF = 0.4750
NHL_TIP_TYPES = {"tip-in", "deflected", "bat"}


def tercile(x: Optional[float], cuts: tuple[float, float]) -> Optional[int]:
    if x is None:
        return None
    return 0 if x < cuts[0] else (1 if x < cuts[1] else 2)


@dataclass
class ShadowRow:
    schema: str
    sport: str
    slate_date: str
    entity: str            # player id or team id
    ticker: Optional[str]
    side: Optional[str]
    market: str            # e.g. KXNHLPTS, KXNFLRECYDS, NCAAB_TOTAL
    rung: Optional[float]
    mid_or_cp: Optional[float]
    feature: str           # tipf | own_eff | yacf | uaf_combined | selfatt_combined
    value: Optional[float]
    tier: Optional[int]    # 0 low, 1 mid, 2 high (frozen cuts)
    window_n: int          # games in window
    flags: list[str]
    as_of_utc: str         # latest source timestamp used; must be < first pitch / puck drop / tip


def nhl_asof(shot_rows: Iterable[dict], player_id: int, slate_date: str, window: int = 20,
             min_games: int = 8) -> Optional[dict]:
    """shot_rows: nhl_shots515-shaped dicts (p, d, n, tip, sog, tsog, g, gt). Strictly earlier dates only."""
    w = sorted((r for r in shot_rows if r["p"] == player_id and r["d"] < slate_date), key=lambda r: r["d"])[-window:]
    if len(w) < min_games:
        return None
    n = sum(r["n"] for r in w)
    own_sog = sum(r["sog"] - r["tsog"] for r in w)
    return {
        "kw": len(w), "an": n, "apg": n / len(w),
        "tipf": sum(r["tip"] for r in w) / n if n else None,
        "own_eff": (sum(r["g"] - r["gt"] for r in w) / own_sog) if own_sog > 0 else None,
    }


def nhl_leg_flags(leg: dict, feat: dict, pos: str) -> list[str]:
    """Shadow lead NHL_TIP_FINISHER_NO (see report section 4.4). Audit-only."""
    flags: list[str] = []
    if pos != "F" or feat is None or feat["an"] < 30:
        return flags
    if leg.get("side") == "no" and (leg.get("cp") or 0) >= 0.85 and feat["tipf"] >= NHL_TIPF_CUTS_F[1]:
        flags.append("NHL_TIP_FINISHER_NO")
        if feat["apg"] < 3.0:
            flags.append("NHL_TIP_FINISHER_NO_LOWVOL")
    return flags


def nfl_yacf(rows: Iterable[dict], pid: str, season: int, week: int, window: int = 8) -> Optional[float]:
    """rows: nfl_yac-shaped dicts with s, w, tgt, recy, yac for one player. Same or previous season."""
    h = sorted((r for r in rows if r["pid"] == pid and r["tgt"] > 0 and r["s"] >= season - 1
                and (r["s"] * 100 + r["w"]) < (season * 100 + week)), key=lambda r: r["s"] * 100 + r["w"])[-window:]
    if len(h) < 4:
        return None
    return (sum(r["yac"] for r in h) + 50 * NFL_LEAGUE_YACF) / (sum(r["recy"] for r in h) + 50)


def ncaab_team_uaf(team_games: Iterable[dict], team_id: str, tip_utc: str, window: int = 10) -> Optional[float]:
    g = sorted((r for r in team_games if r["t"] == team_id and r["d"] < tip_utc), key=lambda r: r["d"])[-window:]
    if len(g) < 4:
        return None
    fgm = sum(r["fgm"] for r in g)
    ua = sum(r["fgm"] - r["ast"] for r in g)
    return (ua + 20 * NCAAB_LEAGUE_UAF) / (fgm + 20)


def write_rows(rows: Iterable[ShadowRow], path: str) -> int:
    k = 0
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(asdict(r)) + "\n")
            k += 1
    return k

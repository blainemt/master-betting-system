"""CLA-897 shadow logger for NFL-05 (opponent blitz rate and QB response).

NOT EXECUTED. Python was refused in the research runner on 2026-12-30, so this
file is a port of the jq stages S1-S3 in README.md and has never run. Its first
job is to reproduce s3_feat.jsonl (2,971 rows) from the weekly files.

Research only. It reads CSV files and writes one JSONL shadow file. It places no
bet, opens no database, and changes no probability: every row has
promoted=False, action="NONE", p_shift=0.0, stake_change_usd=0.0.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla897.nfl05.qbresp.v1"
SHRINK_DB = 150.0    # pseudo-dropbacks for hit and sack rates
SHRINK_ATT = 300.0   # pseudo-attempts for interception rates
MIN_GAMES = 4
QB_MIN_ATT = 15
HOLDOUT_FROM = "2026-12-27"   # results on or after this date stay sealed


def _num(v: Optional[str]) -> float:
    return 0.0 if v in (None, "", "NA") else float(v)


def read_weekly(paths: Iterable[str]) -> List[dict]:
    """S1: passer rows (k='o') and defender rows (k='d')."""
    rows: List[dict] = []
    for path in paths:
        with open(path, newline="") as fh:
            for r in csv.DictReader(fh):
                base = {"s": int(_num(r["season"])), "w": int(_num(r["week"])),
                        "g": r["game_id"], "tm": r["team"], "opp": r["opponent_team"]}
                if _num(r["attempts"]) > 0 or _num(r["sacks_suffered"]) > 0:
                    rows.append({**base, "k": "o", "pid": r["player_id"],
                                 "nm": r["player_name"],
                                 "cmp": _num(r["completions"]), "att": _num(r["attempts"]),
                                 "py": _num(r["passing_yards"]),
                                 "it": _num(r["passing_interceptions"]),
                                 "sk": _num(r["sacks_suffered"])})
                if (_num(r["def_sacks"]) > 0 or _num(r["def_qb_hits"]) > 0
                        or _num(r["def_interceptions"]) > 0):
                    rows.append({**base, "k": "d", "pg": r["position_group"],
                                 "dsk": _num(r["def_sacks"]), "dqh": _num(r["def_qb_hits"]),
                                 "dit": _num(r["def_interceptions"])})
    return rows


def team_games(rows: List[dict]) -> List[dict]:
    """S2: one row per defence team-game, keyed game|defence."""
    tg: Dict[str, dict] = {}

    def slot(g: str, d: str, o: str, s: int, w: int) -> dict:
        return tg.setdefault(g + "|" + d, {
            "g": g, "d": d, "o": o, "s": s, "w": w, "t": s * 100 + w,
            "qh": 0.0, "sk": 0.0, "dit": 0.0, "dbqh": 0.0,
            "att": None, "osk": 0.0, "ps": {}, "q": None, "qa": -1.0})

    for r in rows:
        if r["k"] == "d":
            x = slot(r["g"], r["tm"], r["opp"], r["s"], r["w"])
            x["qh"] += r["dqh"]
            x["sk"] += r["dsk"]
            x["dit"] += r["dit"]
            if r["pg"] == "DB":
                x["dbqh"] += r["dqh"]
        else:
            x = slot(r["g"], r["opp"], r["tm"], r["s"], r["w"])
            x["att"] = (x["att"] or 0.0) + r["att"]
            x["osk"] += r["sk"]
            x["ps"][r["pid"]] = {k: r[k] for k in ("nm", "att", "cmp", "py", "it", "sk")}
            if r["att"] > x["qa"]:
                x["qa"], x["q"] = r["att"], r["pid"]
    out = [x for x in tg.values() if x["att"] is not None]
    for x in out:
        x["db"] = x["att"] + x["osk"]
    return out


def _rank(values: List[float], v: float) -> float:
    """Share of the week's defences strictly below v (0 to 1)."""
    return sum(1 for u in values if u < v) / (len(values) - 1)


def features(tg: List[dict]) -> List[dict]:
    """S3: strictly prior defence twins and expected-starter windows."""
    prior = [x for x in tg if x["s"] <= 2021]
    db = sum(x["db"] for x in prior)
    lgb = sum(x["dbqh"] for x in prior) / db
    lgp = sum(x["qh"] for x in prior) / db
    lgs = sum(x["sk"] for x in prior) / db
    lgi = sum(x["dit"] for x in prior) / sum(x["att"] for x in prior)

    by_def: Dict[str, List[dict]] = defaultdict(list)
    for x in sorted(tg, key=lambda r: r["t"]):
        by_def[x["d"]].append(x)
    dval: Dict[str, dict] = {}
    for games in by_def.values():
        for i, c in enumerate(games):
            h = [x for x in games[:i] if c["s"] - x["s"] <= 1]
            h8, h16 = h[-8:], h[-16:]
            if len(h8) < MIN_GAMES:
                continue
            dval[c["g"] + "|" + c["d"]] = {
                "t": c["t"],
                "bz16": (sum(x["dbqh"] for x in h16) + SHRINK_DB * lgb)
                / (sum(x["db"] for x in h16) + SHRINK_DB),
                "pr": (sum(x["qh"] for x in h8) + SHRINK_DB * lgp)
                / (sum(x["db"] for x in h8) + SHRINK_DB),
                "ds": (sum(x["sk"] for x in h8) + SHRINK_DB * lgs)
                / (sum(x["db"] for x in h8) + SHRINK_DB),
                "di": (sum(x["dit"] for x in h16) + SHRINK_ATT * lgi)
                / (sum(x["att"] for x in h16) + SHRINK_ATT)}
    by_week: Dict[int, List[dict]] = defaultdict(list)
    for v in dval.values():
        by_week[v["t"]].append(v)
    for week in by_week.values():
        if len(week) < 8:
            for v in week:
                v["ranked"] = False
            continue
        for raw, ranked in (("bz16", "bz16r"), ("pr", "prr"), ("ds", "dsr"), ("di", "dir")):
            vals = [v[raw] for v in week]
            for v in week:
                v[ranked] = _rank(vals, v[raw])
        for v in week:
            v["ranked"] = True

    starts: Dict[str, List[dict]] = defaultdict(list)   # games as primary passer
    by_off: Dict[str, List[dict]] = defaultdict(list)
    for x in sorted(tg, key=lambda r: r["t"]):
        starts[x["q"]].append({"t": x["t"], "s": x["s"], **x["ps"][x["q"]]})
        by_off[x["o"]].append(x)

    out: List[dict] = []
    for games in by_off.values():
        for i in range(1, len(games)):
            x, eqb = games[i], games[i - 1]["q"]      # expected starter
            act = x["ps"].get(eqb)
            dv = dval.get(x["g"] + "|" + x["d"])
            if act is None or dv is None or not dv.get("ranked"):
                continue
            h = [r for r in starts[eqb]
                 if r["t"] < x["t"] and x["s"] - r["s"] <= 1 and r["att"] >= QB_MIN_ATT]
            h8, h16 = h[-8:], h[-16:]
            if len(h8) < MIN_GAMES:
                continue
            out.append({
                "g": x["g"], "s": x["s"], "w": x["w"], "t": x["t"], "tm": x["o"], "d": x["d"],
                "qb": eqb, "nm": act["nm"], "n8": len(h8),
                "cmp8": sum(r["cmp"] for r in h8) / len(h8),
                "att8": sum(r["att"] for r in h8) / len(h8),
                "py8": sum(r["py"] for r in h8) / len(h8),
                "qir": (sum(r["it"] for r in h16) + SHRINK_ATT * lgi)
                / (sum(r["att"] for r in h16) + SHRINK_ATT),
                "qsr": (sum(r["sk"] for r in h16) + SHRINK_DB * lgs)
                / (sum(r["att"] + r["sk"] for r in h16) + SHRINK_DB),
                "bz16r": dv["bz16r"], "prr": dv["prr"], "dsr": dv["dsr"], "dir": dv["dir"],
                "y": {k: act[k] for k in ("cmp", "att", "py", "it", "sk")}})
    return out


def bucket(rank: float) -> str:
    return "lo" if rank < 0.3334 else ("mid" if rank < 0.6667 else "hi")


def shadow_row(f: dict, gameday: str, built_at: str) -> dict:
    """One inert shadow row per expected starter. Never changes a probability."""
    sealed = gameday >= HOLDOUT_FROM
    return {
        "schema": SCHEMA, "built_at": built_at, "game_id": f["g"], "gameday": gameday,
        "offence": f["tm"], "defence": f["d"], "qb_id": f["qb"], "qb_name": f["nm"],
        "blitz_twin_rank": round(f["bz16r"], 4), "blitz_bucket": bucket(f["bz16r"]),
        "pressure_rank": round(f["prr"], 4), "pressure_bucket": bucket(f["prr"]),
        "def_sack_rank": round(f["dsr"], 4), "def_int_rank": round(f["dir"], 4),
        "qb_cmp8": round(f["cmp8"], 2), "qb_att8": round(f["att8"], 2),
        "qb_py8": round(f["py8"], 1), "qb_int_rate": round(f["qir"], 4),
        "qb_sack_rate": round(f["qsr"], 4),
        "qb_volume_cluster": f["g"] + "|" + f["tm"],   # yards, completions, attempts = one bet
        "lead_tags": [t for t, on in (
            ("L1_DEF_INT_HI", f["dir"] >= 0.6667),
            ("L2_DEF_SACK_HI", f["dsr"] >= 0.6667),
            ("L4_PRESSURE_HI", f["prr"] >= 0.6667)) if on],
        "source_tier": "BOX_TWIN", "charting": "NO_CHARTING",
        "outcome_sealed": sealed, "outcome": None if sealed else f["y"],
        "p_shift": 0.0, "action": "NONE", "promoted": False, "stake_change_usd": 0.0}


def write_shadow(feats: List[dict], gamedays: Dict[str, str], built_at: str, path: str) -> int:
    n = 0
    with open(path, "w") as fh:
        for f in feats:
            fh.write(json.dumps(shadow_row(f, gamedays[f["g"]], built_at)) + "\n")
            n += 1
    return n

#!/usr/bin/env python3
"""CLA-321 rushing leg rules: Python port of s1_leg_tagger.jq and s2_ticket_audit.jq.

NEVER EXECUTED in the runner that wrote it. python3 was refused there on
2026-12-27, so this file is a desk port of the two jq stages. The jq programs
are the reference; tests/expected_tagger.jsonl and tests/expected_audit.jsonl
hold their outputs. Run

    python3 -m unittest test_rush_leg_rules -v

from this folder before relying on anything here. A failure is a port bug.

Shadow only. Nothing in this module places, sizes or blocks a bet, and it
reads no database. Inputs are JSONL rows already on disk.

The port mirrors the shipped jq behaviour on purpose, including the edge
behaviours listed in README.md ("Defects and edge behaviours"). Do not "fix"
one side without the other, or the equality tests stop meaning anything.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

# ---------------------------------------------------------------- constants
# Identical to the jq stages.
NX_LOW_CUT = 3.31          # nx8 below this is "low"
NX_HIGH_CUT = 3.83         # nx8 at or above this is "high"
MIN_CARRIES = 30           # season carries below this is "thin" (S1 only)
LIGHT_ROLE_CARRIES_L4 = 10  # carries per game over the last four, below = light role
STUFF_VETO = 0.20
STUFF_CLEAN = 0.15

# Walk-forward cell results at the 0.85 floor, 2023-2026 (rule_eval.jsonl).
CELL_REF: Dict[str, Dict[str, Any]] = {
    "LD": {"hit": 0.8313, "rated": 0.8992, "n": 160},
    "LN": {"hit": 0.9016, "rated": 0.8947, "n": 193},
    "ND": {"hit": 0.9068, "rated": 0.9004, "n": 311},
    "NN": {"hit": 0.9433, "rated": 0.9004, "n": 476},
}
# Residual correlation of the floor with the back's own team winning, by bucket.
SCRIPT_R: Dict[str, float] = {"low": 0.27, "mid": 0.11, "high": 0.04, "thin": 0.12}
CAPS: Dict[str, Any] = {
    "max_rush_floors_per_game": 1,
    "max_rungs_per_back_per_ticket": 1,
    "max_ticket_share_per_back": 0.25,
}
TAGGER_SCHEMA = "cla321.rush_rules.v1"
AUDIT_SCHEMA = "cla321.ticket_audit.v1"
ML_SPREAD = ("KXNFLGAME", "KXNFLSPREAD")


def _lt(a: Optional[float], b: float) -> bool:
    """jq ordering: null sorts below every number, so `null < x` is true."""
    if a is None:
        return True
    return a < b


def _s(x: Any) -> str:
    """jq string concatenation treats null as the empty string."""
    return "" if x is None else x


# ------------------------------------------------------------ stage 1: tagger
def eff_bucket(nx8: Optional[float], carries_std: Optional[float] = MIN_CARRIES) -> str:
    """thin / low / mid / high.

    S1 passes the feed's season carries (a null count is thin, as in jq).
    S2 has no carry count and leaves the default, so only a null nx8 is thin.
    """
    if _lt(carries_std, MIN_CARRIES) or nx8 is None:
        return "thin"
    if nx8 < NX_LOW_CUT:
        return "low"
    if nx8 < NX_HIGH_CUT:
        return "mid"
    return "high"


def script_side(spread_fav: Optional[float]) -> str:
    if spread_fav is None:
        return "unknown"
    return "dog" if spread_fav < 0 else "notdog"


def cell(eff: str, spread_fav: Optional[float], null_fav_is_dog: bool = False) -> str:
    """Two letters: L or N (efficiency), D or N (underdog).

    S1 (null_fav_is_dog False): an unknown spread is NOT an underdog.
    S2 (null_fav_is_dog True): mirrors jq `.fav < 0`, where null < 0 is true.
    The two stages therefore disagree on a matched back with a null spread;
    see README. No shipped row has a null spread.
    """
    first = "L" if eff == "low" else "N"
    if spread_fav is None:
        dog = null_fav_is_dog
    else:
        dog = spread_fav < 0
    return first + ("D" if dog else "N")


def tag_leg(row: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
    """One CLA-226 feed row (schema cla226.nfl10.v1) -> one shadow row."""
    feat = row.get("features") or {}
    ctx = row.get("context") or {}
    mkt = row.get("market") or {}
    nx = feat.get("nx8")
    fav = ctx.get("team_spread_fav")
    stuff = feat.get("stuff_rate")
    c4 = ctx.get("carries_l4")
    eff = eff_bucket(nx, feat.get("carries_std"))
    sc = script_side(fav)
    cl = cell(eff, fav, null_fav_is_dog=False)
    light = _lt(c4, LIGHT_ROLE_CARRIES_L4)

    flags: List[str] = []
    if eff == "low":
        flags.append("EFF_LOW")
    if eff == "high":
        flags.append("EFF_HIGH")
    if eff == "thin":
        flags.append("THIN_SAMPLE")
    if sc == "dog":
        flags.append("UNDERDOG")
    if stuff is not None and stuff >= STUFF_VETO:
        flags.append("STUFF_VETO")
    if stuff is not None and stuff < STUFF_CLEAN:
        flags.append("STUFF_CLEAN")
    if light:
        flags.append("ROLE_LIGHT")
    if eff == "low":
        flags.append("SCRIPT_LEG")
    flags.append("NO_EXACT_YBC")

    if cl == "LD":
        action = "SWITCH_PLAYER"
    elif cl == "NN":
        action = "RANK_DOWN" if light else "ELIGIBLE"
    else:
        action = "RANK_DOWN"

    forbidden = ["OPP_ML_YES", "OPP_SPREAD_YES", "SAME_TEAM_RB_FLOOR"]
    if sc == "dog":
        forbidden.append("SAME_GAME_NO_OVER")

    ts = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    ref = dict(CELL_REF[cl])
    ref.update({"T": 0.85, "seasons": "2023-2026"})

    return {
        "schema_version": TAGGER_SCHEMA,
        "generated_at_utc": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "shadow",
        "promoted": False,
        "stake_change_usd": 0,
        "sport": "NFL",
        "catalog_id": "NFL-10",
        "game_id": row.get("game_id"),
        "team": row.get("team"),
        "opponent": row.get("opponent"),
        "kickoff_utc": row.get("kickoff_utc"),
        "player_id": row.get("player_id"),
        "player_name": row.get("player_name"),
        "features": {
            "nx8": nx,
            "nx_low_cut": NX_LOW_CUT,
            "nx_high_cut": NX_HIGH_CUT,
            "stuff_rate": stuff,
            "carries_std": feat.get("carries_std"),
            "carries_l4": c4,
            "team_spread_fav": fav,
            "ybc_att8": None,
            "eff_src": "weekly_twin_nx8",
        },
        "eff_bucket": eff,
        "script": sc,
        "cell": cl,
        "flags": flags,
        "shadow_action": action,
        "script_cluster_id": _s(row.get("game_id")) + "|" + _s(row.get("team")) + "|SCRIPT",
        "script_r": SCRIPT_R[eff],
        "cell_ref": ref,
        "caps": dict(CAPS),
        "forbidden_partners": forbidden,
        "market": {
            "series_yes_prot": "KXNFLRSHYDSPROT",
            "lowest_rung_std": mkt.get("lowest_rung"),
            "lowest_rung_mid_std": mkt.get("lowest_rung_mid"),
            "prot_listed": False,
        },
        "source_feed": "cla226.nfl10.v1",
    }


# ------------------------------------------------------ stage 2: ticket audit
def build_leg_map(shadow_rows: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """ticker|side -> leg attributes. Later rows overwrite earlier ones."""
    out: Dict[str, Dict[str, Any]] = {}
    for r in shadow_rows:
        out[_s(r.get("ticker")) + "|" + _s(r.get("side"))] = {
            "sg": r.get("stat_group"),
            "series": r.get("series"),
            "prot": r.get("is_prot"),
            "gid": r.get("game_id"),
            "tm": r.get("team"),
            "thr": r.get("threshold"),
            "ig": r.get("placed_in_game"),
        }
    return out


def build_rb_lookup(panel_rows: Iterable[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """game|team -> running-back rows in input order (2026 panel rows only)."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in panel_rows:
        if r.get("ks") is None or r.get("s") != 2026:
            continue
        key = _s(r.get("g")) + "|" + _s(r.get("tm"))
        out.setdefault(key, []).append(
            {"nm": r.get("nm"), "nx": r.get("nx"), "fav": r.get("fav"), "st": r.get("st")}
        )
    return out


def match_back(leg: Dict[str, Any], rb: Dict[str, List[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
    """First panel row on the leg's game and team whose name the ledger
    player string starts with. Prefix collisions return the first row."""
    cands = rb.get(_s(leg.get("gid")) + "|" + _s(leg.get("tm")), [])
    player = leg.get("player")
    for c in cands:
        if player is None:
            raise ValueError("ledger player is null (jq startswith would fail too)")
        if player.startswith(c["nm"]):
            return c
    return None


def _name(leg: Dict[str, Any]) -> Any:
    """jq `.b.nm // .player`."""
    b = leg.get("b") or {}
    nm = b.get("nm")
    return nm if nm not in (None, False) else leg.get("player")


def audit_ticket(legs: List[Dict[str, Any]], rb: Dict[str, List[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
    """legs: the ticket's ledger rows already merged with build_leg_map values.
    Returns None for a ticket with no rushing leg."""
    rush = [l for l in legs if l.get("sg") == "rushing"]
    if not rush:
        return None
    rx: List[Dict[str, Any]] = []
    for l in rush:
        b = match_back(l, rb)
        eff = "thin" if b is None else eff_bucket(b.get("nx"))
        fav = None if b is None else b.get("fav")
        x = dict(l)
        x.update({"b": b, "eff": eff, "fav": fav})
        x["cell"] = "NA" if b is None else cell(eff, fav, null_fav_is_dog=True)
        rx.append(x)
    yes = [l for l in rx if l.get("side") == "yes"]
    no = [l for l in rx if l.get("side") == "no"]
    game = [l for l in legs if l.get("sg") == "game"]

    def groups(rows: List[Dict[str, Any]], keyf) -> Dict[Any, List[Dict[str, Any]]]:
        out: Dict[Any, List[Dict[str, Any]]] = {}
        for r in rows:
            out.setdefault(keyf(r), []).append(r)
        return out

    nested = sum(1 for g in groups(rx, lambda r: _s(_name(r)) + "|" + _s(r.get("side"))).values() if len(g) > 1)
    band = sum(1 for g in groups(rx, _name).values() if len({r.get("side") for r in g}) > 1)
    multi = sum(1 for g in groups(yes, lambda r: r.get("gid")).values() if len({_name(r) for r in g}) > 1)

    anti = aligned = dog_no_over = 0
    for y in yes:
        for g in game:
            if g.get("gid") != y.get("gid"):
                continue
            ser, side, tm = g.get("series"), g.get("side"), g.get("tm")
            if side == "yes" and ser in ML_SPREAD and tm is not None and tm != y.get("tm"):
                anti += 1
            if (side == "yes" and ser in ML_SPREAD and tm == y.get("tm")) or (
                side == "no" and ser == "KXNFLSPREAD" and tm is not None and tm != y.get("tm")
            ):
                aligned += 1
            if ser == "KXNFLTOTAL" and side == "no" and y.get("fav") is not None and y["fav"] < 0:
                dog_no_over += 1

    flags = {
        "RUSH_YES_NOT_PROT": sum(1 for l in yes if not l.get("prot")),
        "RUSH_NO_CEILING": len(no),
        "NESTED_RUNG": nested,
        "BAND": band,
        "MULTI_RUSH_FLOOR_GAME": multi,
        "ANTI_SCRIPT_PAIR": anti,
        "ALIGNED_PAIR": aligned,
        "DOG_RB_NO_OVER": dog_no_over,
        "LD_CELL": sum(1 for l in yes if l.get("cell") == "LD"),
        "IN_GAME": sum(1 for l in rx if l.get("ig") is True),
        "RUSH_FLOOR_PLAYERS": len({_name(l) for l in yes}),
    }
    hard = flags["RUSH_YES_NOT_PROT"] + flags["RUSH_NO_CEILING"] + flags["NESTED_RUNG"] + flags["BAND"]
    soft = flags["ANTI_SCRIPT_PAIR"] + flags["DOG_RB_NO_OVER"] + flags["LD_CELL"] + flags["MULTI_RUSH_FLOOR_GAME"]
    status = "FAIL_STANDING_RULE" if hard > 0 else ("WARN_SHADOW" if soft > 0 else "PASS")
    first = legs[0]
    return {
        "schema_version": AUDIT_SCHEMA,
        "mode": "shadow",
        "combo": first.get("combo"),
        "date": first.get("date"),
        "ticket_won": first.get("ticket_won"),
        "n_legs": first.get("ticket_n_legs"),
        "n_missed": first.get("ticket_n_missed"),
        "rush_yes": len(yes),
        "rush_no": len(no),
        "yes_legs": [
            {
                "player": _name(l), "tm": l.get("tm"), "thr": l.get("thr"), "prot": l.get("prot"),
                "ask": l.get("ask"), "cell": l.get("cell"), "eff": l.get("eff"), "fav": l.get("fav"),
                "result": l.get("result"),
            }
            for l in yes
        ],
        "no_legs": [
            {"player": _name(l), "tm": l.get("tm"), "thr": l.get("thr"), "ask": l.get("ask"), "result": l.get("result")}
            for l in no
        ],
        "flags": flags,
        "rush_misses": sum(1 for l in rx if l.get("result") == "miss"),
        "audit_status": status,
    }


def audit_tickets(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """rows: the three input shapes mixed in one list, as the jq stage reads
    them. Shadow rows carry `feature_set`, ledger rows carry `combo`, panel
    rows carry `ks`. Output is ordered by combo, like jq group_by."""
    rows = list(rows)
    leg_map = build_leg_map(r for r in rows if r.get("feature_set") is not None)
    rb = build_rb_lookup(rows)
    by_combo: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        if r.get("combo") is None:
            continue
        merged = dict(r)
        merged.update(leg_map.get(_s(r.get("ticker")) + "|" + _s(r.get("side")), {}))
        by_combo.setdefault(r["combo"], []).append(merged)
    out = []
    for combo in sorted(by_combo):
        a = audit_ticket(by_combo[combo], rb)
        if a is not None:
            out.append(a)
    return out


def player_key_from_ticker(ticker: Optional[str]) -> Optional[str]:
    """NOT used by the port (the jq stage does not use it either). Suggested
    replacement for the name key: the third dash-separated ticker segment,
    for example KCPMAHOMES15. It survives ledger strings that carry the rung
    text and backs with no panel row. See README defect D3."""
    if not ticker:
        return None
    parts = ticker.split("-")
    return parts[2] if len(parts) > 2 else None


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv: List[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("tag", "audit"):
        print("usage: rush_leg_rules.py tag FEED.jsonl | audit FILE.jsonl [FILE.jsonl ...]", file=sys.stderr)
        return 2
    if argv[1] == "tag":
        for row in read_jsonl(argv[2]):
            print(json.dumps(tag_leg(row), separators=(",", ":")))
    else:
        rows: List[Dict[str, Any]] = []
        for p in argv[2:]:
            rows.extend(read_jsonl(p))
        for a in audit_tickets(rows):
            print(json.dumps(a, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

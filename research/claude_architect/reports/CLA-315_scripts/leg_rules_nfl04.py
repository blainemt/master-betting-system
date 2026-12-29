#!/usr/bin/env python3
"""CLA-315 NFL-04 leg-selection rules (time to throw vs opponent pressure).

Python port of the executed jq stages r1 (leg rules), r2 (ticket picker and
ladder allocator) and r3 (ticket validator), plus ladder and Dabble checks
that exist only here.

STATE: NEVER EXECUTED. Every python3 call was refused in the runner that
produced the jq outputs. The jq files beside this module are the tested
reference; this port was desk-checked against them line by line. First job
where Python runs:

    python3 -m unittest research/claude_architect/reports/CLA-315_scripts/test_leg_rules_nfl04.py

Research and shadow only. Standard library only. Opens no database, calls no
trading API, places nothing. Every row keeps promoted = False and
decision_used = False. Stakes are plain dollars.
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_VERSION = "cla315.nfl04.rules.v1"
LADDER = ("100", "250", "500", "1000")
SVH = "SLOW_VS_HEAT"
GROUP_FAMILIES = ("qb_floor", "rc_floor")
K5B_CAP, K5B_CAP_TIGHT = 2, 1
K5C_SHARE, K5C_SHARE_TIGHT = 0.50, 0.25
D1_MIN_P = 0.95
D3_PER_DEFENCE, D3_PER_RISK_DEFENCE, D3_PER_SLIP = 2, 1, 4
DABBLE_LEGS = 16
EPS = 1e-9


# ----------------------------------------------------------------- helpers
def read_jsonl(path: str) -> List[dict]:
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def kalshi_code(team: Optional[str]) -> Optional[str]:
    """nflverse team code to the code Kalshi uses in tickers."""
    return {"JAX": "JAC", "LA": "LAR"}.get(team, team)


def jq_round(x: float) -> int:
    """jq round: half away from zero (Python round is half to even)."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def num_str(x: Any) -> str:
    """jq tostring for a number: no trailing .0 on whole values."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float) and x == int(x) and abs(x) < 1e17:
        return str(int(x))
    return repr(x)


def _prod(values: Iterable[Optional[float]]) -> Optional[float]:
    out = 1.0
    for v in values:
        if v is None:  # jq would raise on number * null; report None instead
            return None
        out = out * v
    return out


def is_tight(row: dict) -> bool:
    """Group-level flag used by K5: usable row carrying SLOW_VS_HEAT."""
    return row.get("nfl04_status") == "OK" and SVH in (row.get("nfl04_tags") or [])


# ------------------------------------------------------------ r1 leg rules
def load_slate_rows(rows: Iterable[dict]) -> Dict[str, List[dict]]:
    """cla220.nfl04.v1 rows -> {kalshi_teams: [slim rows in file order]}."""
    out: Dict[str, List[dict]] = {}
    for r in rows:
        if r.get("schema_version") is None or r.get("kalshi_teams") is None:
            continue
        out.setdefault(r["kalshi_teams"], []).append({
            "kcode": kalshi_code(r.get("offence")),
            "off": r.get("offence"),
            "gid": r.get("game_id"),
            "st": r.get("status"),
            "tags": r.get("tags"),
            "f": r.get("features"),
            # not in the jq slim row; carried for the optional pre-game guard
            "kicked_off": r.get("kicked_off"),
            "gen": r.get("generated_at_utc"),
        })
    return out


def match_row(slate: Dict[str, List[dict]], teams: str, player_seg: str) -> Optional[dict]:
    """jq: map(select(startswith kcode)) | sort_by(.kcode | length) | last."""
    best = None
    for x in slate.get(teams, []):
        if x["kcode"] and player_seg.startswith(x["kcode"]):
            if best is None or len(x["kcode"]) >= len(best["kcode"]):
                best = x
    return best


def family_of(series: str) -> str:
    if "PASS" in series:
        return "qb_floor"
    if "REC" in series:
        return "rc_floor"
    if "RSH" in series:
        return "rush_floor"
    return "td"


def price_band(ask: Optional[float]) -> str:
    """K2. A missing ask sorts below every number, as null does in jq."""
    if ask is None:
        return "BELOW_85"
    if ask >= 0.96:
        return "SECURE_96"
    if ask >= 0.9:
        return "BAND_90_95"
    if ask >= 0.85:
        return "BAND_85_89"
    return "BELOW_85"


def leg_rules(leg: dict, slate: Dict[str, List[dict]], require_pregame: bool = False) -> dict:
    """One pool leg (r0 extract: tk, gk, ser, side, prot, ask, bid, title,
    start, gp) -> one cla315.nfl04.rules.v1 shadow row.

    require_pregame=False reproduces r1 exactly. True adds the CLA-220
    consumer guard that r1 lacks: a row marked kicked_off, or generated at or
    after the leg start, is treated as not usable.
    """
    t = leg["tk"].split("-")
    if len(t) < 3:
        raise ValueError("ticker has no player segment: %r" % leg["tk"])
    teams = leg["gk"][7:]
    row = match_row(slate, teams, t[2])
    fam = family_of(leg["ser"])
    tags = (row.get("tags") if row is not None else None) or []
    svh = SVH in tags
    ok = row is not None and row.get("st") == "OK"
    if ok and require_pregame:
        gen, start = row.get("gen"), leg.get("start")
        if row.get("kicked_off") is True or (gen is not None and start is not None and gen[:19] >= start[:19]):
            ok = False
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = jq_round((ask + bid) / 2 * 1000) / 1000 if bid is not None else None
    width = jq_round((ask - bid) * 100) / 100 if bid is not None else None
    feats = (row.get("f") if row is not None else None) or {}
    status = row.get("st") if row is not None else None
    if not ok:
        action = "NO_TAG_LOG_STATUS"
    elif svh and fam == "rc_floor":
        action = "TIEBREAK_LAST"
    elif svh:
        action = "LOG_ONLY"
    else:
        action = "NONE"
    if fam == "qb_floor":
        cap = 1
    elif fam == "rc_floor":
        cap = 1 if (ok and svh) else 2
    else:
        cap = None
    return {
        "schema_version": SCHEMA_VERSION,
        "pool_generated_pt": leg.get("gp"),
        "ticker": leg["tk"],
        "side": leg.get("side"),
        "series": leg["ser"],
        "family": fam,
        "game_key": leg["gk"],
        "kalshi_teams": teams,
        "offence": row.get("off") if row is not None else None,
        "qb_group": None if row is None else row["gid"] + ":" + row["off"],
        "player_seg": t[2],
        "title": leg.get("title"),
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "width": width,
        "start_utc": leg.get("start"),
        "nfl04_status": status if status is not None else "NO_ROW",
        "nfl04_tags": tags,
        "hold_z": feats.get("hold_z"),
        "def_qbhit_z": feats.get("def_qbhit_z"),
        "checks": {
            "S2_prot_yes": leg.get("side") == "yes" and leg.get("prot") is True,
            "K1_row_usable": ok,
            "K2_price_band": price_band(ask),
            "K3_tag_action": action,
            "K4_group_cap_per_ticket": cap,
        },
        "rank_penalty": 1 if (ok and svh and fam == "rc_floor") else 0,
        "promoted": False,
        "decision_used": False,
    }


# ------------------------------------------- r2 ticket picker and ladder
def candidates(rows: Iterable[dict], ask_floor: float = 0.9) -> List[dict]:
    """jq cands: protected YES quarterback and receiver floors at or above the
    ask floor, ordered by effective ask (ask minus 1c per rank penalty)
    descending, then width ascending (missing = 1), then ticker."""
    out = []
    for r in rows:
        ask = r.get("ask")
        if ask is None or not ask >= ask_floor:
            continue
        if r.get("family") not in GROUP_FAMILIES or not r["checks"]["S2_prot_yes"]:
            continue
        c = dict(r)
        c["eff"] = ask - 0.01 * r["rank_penalty"]
        c["tight"] = is_tight(r)
        out.append(c)
    out.sort(key=lambda c: (0 - c["eff"], c["width"] if c.get("width") is not None else 1, c["ticker"]))
    return out


def _new_ticket() -> dict:
    return {"legs": [], "g": {}, "pl": {}}


def _why(T: dict, l: dict) -> Optional[str]:
    g = T["g"].get(l.get("qb_group")) or {"q": 0, "r": 0}
    fam = l["family"]
    if T["pl"].get(l["player_seg"]) is not None:
        return "ONE_LEG_PER_PLAYER"
    if fam == "qb_floor" and g["q"] >= 1:
        return "K4a_ONE_QB_LEG"
    if fam == "qb_floor" and g["r"] >= 1:
        return "K4b_QB_WITH_RECEIVER"
    if fam == "rc_floor" and g["q"] >= 1:
        return "K4b_QB_WITH_RECEIVER"
    if fam == "rc_floor" and g["r"] >= l["checks"]["K4_group_cap_per_ticket"]:
        return "K4c_RECEIVER_CAP"
    return None


def _add(T: dict, l: dict) -> None:
    g = T["g"].get(l.get("qb_group")) or {"q": 0, "r": 0}
    T["legs"].append(l)
    T["pl"][l["player_seg"]] = 1
    if l["family"] == "qb_floor":
        T["g"][l.get("qb_group")] = {"q": g["q"] + 1, "r": g["r"]}
    else:
        T["g"][l.get("qb_group")] = {"q": g["q"], "r": g["r"] + 1}


def show(legs: Iterable[dict]) -> List[str]:
    return [" ".join([l["ticker"][5:], l.get("offence") or "", num_str(l["ask"]), "SVH" if l["tight"] else "-"])
            for l in legs]


def pick_ticket(rows: Iterable[dict], n: int, ask_floor: float = 0.9) -> dict:
    """Greedy single-ticket block under K4. Skips are logged only until the
    block is full, as in the jq."""
    T, skipped = _new_ticket(), []
    for l in candidates(rows, ask_floor):
        if len(T["legs"]) >= n:
            continue
        w = _why(T, l)
        if w is None:
            _add(T, l)
        else:
            skipped.append({"t": l["ticker"][5:], "why": w})
    return {
        "picked": show(T["legs"]),
        "skipped": skipped,
        "prod_ask": _prod(l["ask"] for l in T["legs"]),
        "prod_mid": _prod(l.get("mid") for l in T["legs"]),
        "legs": T["legs"],  # extra: the rows themselves
    }


def naive_ticket(rows: Iterable[dict], n: int, ask_floor: float = 0.9) -> dict:
    """Top-n by ask with no rule applied (the comparison block)."""
    pool = [r for r in rows
            if r.get("ask") is not None and r["ask"] >= ask_floor and r.get("family") in GROUP_FAMILIES]
    pool.sort(key=lambda r: (0 - r["ask"], r["width"] if r.get("width") is not None else 1, r["ticker"]))
    top = pool[:n]
    groups: Dict[Any, List[dict]] = {}
    for r in top:
        groups.setdefault(r.get("qb_group"), []).append(r)
    stacked = [{"g": g, "n": len(v), "q": sum(1 for r in v if r["family"] == "qb_floor")}
               for g, v in sorted(groups.items(), key=lambda kv: kv[0] or "") if len(v) >= 2]
    return {
        "picked": [" ".join([r["ticker"][5:], r.get("offence") or "", num_str(r["ask"])]) for r in top],
        "stacked_groups": stacked,
        "prod_ask": _prod(r["ask"] for r in top),
        "legs": top,
    }


def deal_ladder(rows: Iterable[dict], need: Dict[str, int], ask_floor: float = 0.9) -> dict:
    """Allocate candidates across the four ladder tickets. Each candidate is
    placed at most once (K5a), per-ticket K4 applies, and a QB group may sit
    in at most 2 tickets, 1 when tight (K5b). The emptiest ticket relative to
    its need is tried first."""
    T = {name: _new_ticket() for name in LADDER}
    gt: Dict[Any, List[str]] = {}
    skipped = []
    for l in candidates(rows, ask_floor):
        order = [name for name in LADDER if len(T[name]["legs"]) < need[name]]
        order.sort(key=lambda name: len(T[name]["legs"]) / need[name])
        if not order:
            continue
        grp = l.get("qb_group")
        gts = gt.get(grp, [])
        cap = K5B_CAP_TIGHT if l["tight"] else K5B_CAP
        chosen = None
        for name in order:
            if _why(T[name], l) is None and (name in gts or len(gts) < cap):
                chosen = name
                break
        if chosen is None:
            skipped.append({"t": l["ticker"][5:], "why": "NO_TICKET_FITS"})
        else:
            _add(T[chosen], l)
            gt[grp] = sorted(set(gts + [chosen]))
    return {
        "tickets": [{"rung": name, "n": len(T[name]["legs"]), "legs": show(T[name]["legs"]),
                     "prod_ask": _prod(l["ask"] for l in T[name]["legs"])} for name in LADDER],
        "group_tickets": gt,
        "skipped": skipped,
        "ticket_rows": {name: T[name]["legs"] for name in LADDER},  # extra
    }


# ------------------------------------------------------ r3 ticket validator
def check_ticket(rows: List[dict]) -> dict:
    """K4a, K4b, K4c and one leg per player on one ticket (port of r3)."""
    by_player: Dict[str, int] = {}
    for r in rows:
        by_player[r["player_seg"]] = by_player.get(r["player_seg"], 0) + 1
    viol = [{"rule": "ONE_LEG_PER_PLAYER", "player_seg": p, "n": n}
            for p, n in sorted(by_player.items()) if n > 1]
    groups: Dict[str, List[dict]] = {}
    for r in rows:
        if r.get("qb_group") is not None and r.get("family") in GROUP_FAMILIES:
            groups.setdefault(r["qb_group"], []).append(r)
    for g in sorted(groups):
        legs = groups[g]
        q = sum(1 for r in legs if r["family"] == "qb_floor")
        rc = [r for r in legs if r["family"] == "rc_floor"]
        if q > 1:
            viol.append({"rule": "K4a_ONE_QB_LEG", "group": g, "q": q})
        if q >= 1 and len(rc) >= 1:
            viol.append({"rule": "K4b_QB_WITH_RECEIVER", "group": g, "q": q, "r": len(rc)})
        if rc:
            cap = min(r["checks"]["K4_group_cap_per_ticket"] for r in rc)
            if len(rc) > cap:
                viol.append({"rule": "K4c_RECEIVER_CAP", "group": g, "r": len(rc), "cap": cap})
    return {"n_legs": len(rows), "violations": viol, "ok": len(viol) == 0}


# ------------------------------------------------------------ K5 ladder check
def check_ladder(tickets: Dict[str, List[dict]], stakes: Optional[Dict[str, float]] = None) -> dict:
    """K5 across the tickets of one wave.

    tickets: rung name -> shadow rows on that ticket.
    stakes:  rung name -> dollars staked on that ticket (optional; K5c only).
    K5a a ticker sits in at most 1 ticket. K5b a QB group sits in at most 2
    tickets, 1 when tight. K5c the dollars on tickets holding a group are at
    most 50% of the wave stake, 25% when tight.
    Warning only (not in the rule set): one player in two tickets on
    different markets, which K5a does not catch.
    """
    by_ticker: Dict[str, set] = {}
    by_player: Dict[str, dict] = {}
    by_group: Dict[str, set] = {}
    tight: Dict[str, bool] = {}
    for rung, legs in tickets.items():
        for l in legs:
            by_ticker.setdefault(l["ticker"], set()).add(rung)
            p = by_player.setdefault(l["player_seg"], {"rungs": set(), "tickers": set()})
            p["rungs"].add(rung)
            p["tickers"].add(l["ticker"])
            if l.get("qb_group") is not None and l.get("family") in GROUP_FAMILIES:
                by_group.setdefault(l["qb_group"], set()).add(rung)
                tight[l["qb_group"]] = tight.get(l["qb_group"], False) or is_tight(l)
    viol, warn = [], []
    for tk in sorted(by_ticker):
        if len(by_ticker[tk]) > 1:
            viol.append({"rule": "K5a_TICKER_COPY", "ticker": tk, "tickets": sorted(by_ticker[tk])})
    wave = sum(stakes.values()) if stakes else None
    for g in sorted(by_group):
        rungs = sorted(by_group[g])
        cap = K5B_CAP_TIGHT if tight[g] else K5B_CAP
        if len(rungs) > cap:
            viol.append({"rule": "K5b_GROUP_TICKETS", "group": g, "tickets": rungs, "cap": cap})
        if wave:
            dollars = sum(stakes.get(r, 0.0) for r in rungs)
            share_cap = K5C_SHARE_TIGHT if tight[g] else K5C_SHARE
            if dollars / wave > share_cap + EPS:
                viol.append({"rule": "K5c_GROUP_DOLLARS", "group": g, "dollars": round(dollars, 2),
                             "wave_dollars": round(wave, 2), "share": dollars / wave, "cap": share_cap})
    for p in sorted(by_player):
        if len(by_player[p]["rungs"]) > 1 and len(by_player[p]["tickers"]) > 1:
            warn.append({"note": "SAME_PLAYER_MULTI_TICKET", "player_seg": p,
                         "tickets": sorted(by_player[p]["rungs"]), "tickers": sorted(by_player[p]["tickers"])})
    return {"violations": viol, "warnings": warn, "ok": len(viol) == 0}


# ------------------------------------------------------- Dabble (dormant)
def sack_under_tag(qsk_z: Optional[float], hold_z: Optional[float]) -> str:
    """Tag of the defence facing this quarterback (CLA-220 thresholds)."""
    if qsk_z is None or hold_z is None:
        return "UNKNOWN"
    if qsk_z >= 1.0 or hold_z >= 1.0:
        return "RISK"
    if qsk_z <= -0.5 and hold_z <= -0.5:
        return "CLEAN"
    return "NEUTRAL"


# CLEAN before NEUTRAL before RISK. UNKNOWN is ranked with NEUTRAL: the rule
# set is silent on it and CLA-220 found no penalty for a missing window.
PREF_RANK = {"CLEAN": 0, "NEUTRAL": 1, "UNKNOWN": 1, "RISK": 2}


def dabble_sack_under_verdict(leg: dict, opp_features: Optional[dict] = None, promoted: bool = False) -> dict:
    """D1 and D2 for one defender under-0.5-sacks leg.

    leg: {player, pos_group, p, defence, game_id, sack_under_tag?}; p is the
    probability the builder would use. opp_features: the CLA-220 features of
    the offence this defence faces (qsk_z, hold_z); used when the leg carries
    no tag. promoted stays False until Blaine says yes; while False a RISK
    leg is logged and nothing is swapped.
    """
    tag = leg.get("sack_under_tag")
    if tag is None:
        f = opp_features or {}
        tag = sack_under_tag(f.get("qsk_z"), f.get("hold_z"))
    p = leg.get("p")
    d1 = leg.get("pos_group") == "DB" and p is not None and p >= D1_MIN_P
    if not d1:
        action = "EXCLUDE_D1"
    elif tag == "RISK":
        action = "SWAP_PLAYER" if promoted else "LOG_ONLY_RISK"
    else:
        action = "INCLUDE"
    return {"player": leg.get("player"), "sack_under_tag": tag, "D1_include": d1,
            "pref_rank": PREF_RANK.get(tag, 1), "action": action,
            "promoted": False, "decision_used": False}


def check_dabble_slip(legs: List[dict]) -> dict:
    """D1 and D3 to D5 on a finished slip.

    Each leg: {kind, player, ...}. kind "sack_under" needs pos_group, p,
    defence, game_id, sack_under_tag. kinds "qb_floor" and "rc_floor" need
    qb_group. Anything else is counted for D5 only.
    """
    viol = []
    if len(legs) != DABBLE_LEGS:
        viol.append({"rule": "D5_SIXTEEN_LEGS", "n": len(legs)})
    su = [l for l in legs if l.get("kind") == "sack_under"]
    for l in su:
        p = l.get("p")
        if not (l.get("pos_group") == "DB" and p is not None and p >= D1_MIN_P):
            viol.append({"rule": "D1_DB_AND_95", "player": l.get("player"),
                         "pos_group": l.get("pos_group"), "p": p})
    if len(su) > D3_PER_SLIP:
        viol.append({"rule": "D3_SLIP_CAP", "n": len(su), "cap": D3_PER_SLIP})
    by_def: Dict[str, List[dict]] = {}
    for l in su:
        by_def.setdefault("%s:%s" % (l.get("game_id"), l.get("defence")), []).append(l)
    for d in sorted(by_def):
        n = len(by_def[d])
        risk = any(l.get("sack_under_tag") == "RISK" for l in by_def[d])
        cap = D3_PER_RISK_DEFENCE if risk else D3_PER_DEFENCE
        if n > cap:
            viol.append({"rule": "D3_DEFENCE_CAP", "defence": d, "n": n, "cap": cap, "risk": risk})
    groups: Dict[str, dict] = {}
    for l in legs:
        if l.get("kind") in GROUP_FAMILIES and l.get("qb_group") is not None:
            g = groups.setdefault(l["qb_group"], {"q": 0, "r": 0})
            g["q" if l["kind"] == "qb_floor" else "r"] += 1
    for g in sorted(groups):
        if groups[g]["q"] >= 1 and groups[g]["r"] >= 1:
            viol.append({"rule": "D4_QB_WITH_RECEIVER", "group": g, "q": groups[g]["q"], "r": groups[g]["r"]})
    return {"n_legs": len(legs), "violations": viol, "ok": len(viol) == 0}


# ------------------------------------------------------------------- CLI
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-315 NFL-04 leg rules (shadow only; writes JSONL, places nothing)")
    ap.add_argument("--slate", required=True, help="cla220.nfl04.v1 slate JSONL")
    ap.add_argument("--pool-legs", required=True, help="r0 extract JSONL (tk, gk, ser, side, prot, ask, bid, ...)")
    ap.add_argument("--out", required=True, help="output JSONL of cla315.nfl04.rules.v1 rows")
    ap.add_argument("--require-pregame", action="store_true")
    a = ap.parse_args(argv)
    slate = load_slate_rows(read_jsonl(a.slate))
    with open(a.out, "w", encoding="utf-8") as fh:
        for leg in read_jsonl(a.pool_legs):
            fh.write(json.dumps(leg_rules(leg, slate, a.require_pregame), separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""CLA-330 leg-rule tagger and ticket audit for catalog item NBA-08
(self-created share of shot attempts). Shadow only.

NEVER EXECUTED. Python is refused in the runner that wrote this file
(2026-12-27). It is a line-by-line port of two jq programs that did run:

    stage_a_leg_rules.jq  ->  run_stage_a()   schema cla330.rules.v1
    stage_b_audit.jq      ->  run_stage_b()   schema cla330.audit.v1

The expected files under tests/ are jq outputs. Run
`python3 -m unittest test_leg_rules_nba08 -v` in this folder before trusting
anything here.

What it does: reads a pre-game scoreboard (spreads only), a CLA-235 shadow feed
(schema cla235.nba08.v1) and a list of pre-bet candidate legs, and writes one
row per unique leg with context fields and flags. Every row carries
p_shift = 0, stake_delta_usd = 0 and action = "NONE". Nothing here places,
sizes, prices or blocks a bet, and nothing reads a result field.

Differences from the jq, all deliberate:
  * the recency cut for primary-creator candidates is slate date minus 16 days
    (the jq hard-codes "2026-12-11", which is the same day for the 2026-12-27
    slate) and slate_date comes from --slate (the jq hard-codes it);
  * a spread line whose second token is not a number is skipped (in the jq that
    case resets the accumulator and silently drops every spread read before it);
  * missing optional containers (no competitors, no tokens) are tolerated
    where the jq would stop with an error.
Kept identical on purpose, although they are known limits (see README.md):
  * two feed rows that share a token in one game: the later row wins;
  * requested floor is 0.90 if any ticket tag holding the leg contains "90".
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import re
import sys
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_RULES = "cla330.rules.v1"
SCHEMA_AUDIT = "cla330.audit.v1"
RECENCY_DAYS = 16
SPREAD_CUT = 8.0
SERIES_MARKET = {
    "KXNBAPTSPROT": "pts", "KXNBA3PTPROT": "3pt", "KXNBAASTPROT": "ast",
    "KXNBAREBPROT": "reb", "KXNBAPRAPROT": "pra", "KXNBASTLPROT": "stl",
    "KXNBABLKPROT": "blk", "KXNBA2DPROT": "dd2", "KXNBA3DPROT": "td3",
    "KXNBAPTS": "pts", "KXNBA3PT": "3pt", "KXNBAAST": "ast", "KXNBAREB": "reb",
}
SUFFIX_RE = re.compile(r"(PG|SG|SF|PF|C)$")
NUMBER_RE = re.compile(r"^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$")
NO_CEILING_MARKETS = ("pts", "3pt", "ast", "reb")


def jq_round(x: float) -> float:
    """jq's round: C round(), halves away from zero (not banker's rounding)."""
    if x < 0:
        return -jq_round(-x)
    f = math.floor(x)
    return float(f + 1) if (x - f) >= 0.5 else float(f)


def spread_bucket(sp: Optional[float]) -> str:
    """Team spread (negative = favoured) -> fav8 / close / dog8 / na."""
    if sp is None:
        return "na"
    if sp <= -SPREAD_CUT:
        return "fav8"
    if sp >= SPREAD_CUT:
        return "dog8"
    return "close"


def recency_cut(slate_date: str, days: int = RECENCY_DAYS) -> str:
    d = _dt.date.fromisoformat(slate_date) - _dt.timedelta(days=days)
    return d.isoformat()


def requested_floor(tags: Iterable[str]) -> float:
    return 0.90 if any("90" in t for t in tags) else 0.85


def parse_spreads(scoreboard: Dict[str, Any]) -> Dict[str, float]:
    """ESPN scoreboard -> {team abbreviation: team spread}. Reads only
    competitions[0].odds[0].details and the two team abbreviations."""
    sp: Dict[str, float] = {}
    for ev in scoreboard.get("events") or []:
        comps = ev.get("competitions") or []
        if not comps:
            continue
        c = comps[0]
        odds = c.get("odds") or []
        details = ""
        if odds and isinstance(odds[0], dict):
            details = odds[0].get("details") or ""
        pp = details.split(" ")
        if len(pp) != 2 or not NUMBER_RE.match(pp[1]):
            continue
        line = float(pp[1])
        for comp in c.get("competitors") or []:
            t = (comp.get("team") or {}).get("abbreviation")
            sp[t] = line if t == pp[0] else (0 - line)
    return sp


def index_feed(feed_rows: Iterable[Dict[str, Any]], cut: str):
    """Returns (F, PC): F maps "game|token" to a feed row (later row wins);
    PC maps team to its primary creator among players with features whose last
    game on disk is on or after `cut`."""
    F: Dict[str, Dict[str, Any]] = {}
    T: Dict[Any, List[Dict[str, Any]]] = {}
    for r in feed_rows:
        for k in r.get("kalshi_player_tokens") or []:
            F[r["kalshi_game_code"] + "|" + k] = r
        ft = r.get("features")
        last = (r.get("history") or {}).get("last_game_date")
        if ft is not None and last is not None and last >= cut:
            T.setdefault(r.get("team"), []).append({
                "nm": r.get("player_name"),
                "id": r.get("athlete_id"),
                "scpg": ft["sc36"] * ft["min20"] / 36,
                "inj": r.get("injury_status"),
            })
    PC = {team: sorted(c, key=lambda x: 0 - x["scpg"])[0] for team, c in T.items()}
    return F, PC


def lookup_feed_row(F: Dict[str, Dict[str, Any]], game_key: str, ticker: str):
    tok = re.sub(r"[0-9]", "", ticker.split("-")[2])
    f = F.get(game_key + "|" + tok)
    if f is None and SUFFIX_RE.search(tok):
        f = F.get(game_key + "|" + SUFFIX_RE.sub("", tok, count=1))
    return f


def _alt(a: Any, b: Any) -> Any:
    """jq's `a // b`: b when a is null or false."""
    return b if (a is None or a is False) else a


def tag_leg(rows: List[Dict[str, Any]], F, PC, sp, slate_date: str) -> Dict[str, Any]:
    """rows: every ticket row holding one leg (same ticker and side)."""
    l = rows[0]
    riding = sum(r["stake"] for r in rows)
    tags = sorted(set(r["tag"] for r in rows))
    f = lookup_feed_row(F, l["game_key"], l["ticker"])
    ft = f.get("features") if f is not None else None
    team = f.get("team") if f is not None else None
    pc = PC.get(team if team is not None else "")
    spv = sp.get(team if team is not None else "")
    sb = spread_bucket(spv)
    series = l["series"]
    side = l["side"]
    mk = SERIES_MARKET.get(series, "other")
    if ft is None:
        star = None
    else:
        pm = ft.get("pts_mean20")
        star = bool(ft.get("tier") == "high" and pm is not None and pm >= 20)
    cout = bool(pc is not None and f is not None and pc["inj"] == "Out"
                and pc["id"] != f.get("athlete_id"))
    ask = l["ask"]
    bid = l.get("bid")
    mid = jq_round((ask + bid) / 2 * 1000) / 1000 if bid is not None else None
    floor = requested_floor(tags)
    rung = l.get("rung")
    model_p = l.get("model_p")
    tier = ft.get("tier") if ft is not None else None
    inj = f.get("injury_status") if f is not None else None

    flags: List[str] = []
    if side == "yes" and not series.endswith("PROT"):
        flags.append("I1_PROT_REQUIRED")
    if f is None:
        flags.append("NO_FEED_ROW")
    elif ft is None:
        flags.append("NO_FEATURE")
    if f is not None and inj == "Out":
        flags.append("I2_PLAYER_LISTED_OUT")
    elif f is not None and inj in ("Day-To-Day", "Questionable"):
        flags.append("I2_PLAYER_LISTED_DTD")
    if bid is None or (ask - bid) >= 0.05 or bid < 0.30:
        flags.append("I3_WIDE_OR_ONE_SIDED_QUOTE")
    if mid is not None and mid < floor:
        flags.append("I4_MID_BELOW_REQUESTED_FLOOR")
    if star is True and mk == "pts" and ((side == "yes" and sb == "dog8")
                                         or (side == "no" and sb == "fav8")):
        flags.append("S1_STAR_CREATOR_AGAINST_SCRIPT")
    if cout and mk == "ast" and side == "yes":
        flags.append("S2_CREATOR_OUT_TEAMMATE_AST_YES")
    if cout and mk == "pts" and side == "no" and ft is not None and tier != "low":
        flags.append("S3_CREATOR_OUT_TEAMMATE_PTS_NO")
    if (mk == "pts" and side == "yes" and rung is not None and rung >= 30
            and ft is not None and tier == "low"):
        flags.append("S4_LOW_CREATION_30PLUS_YES")
    if (mk == "pts" and side == "no" and rung is not None and rung >= 35
            and ft is not None and tier == "high"):
        flags.append("S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH")
    if side == "no" and mk in NO_CEILING_MARKETS:
        flags.append("V2_PLAYER_NO_CEILING")
    if cout and model_p is not None and mid is not None and (model_p - mid) >= 0.03:
        flags.append("A1_MODEL_ABOVE_MID_CREATOR_OUT")

    return {
        "schema": SCHEMA_RULES,
        "mode": "shadow",
        "slate_date": slate_date,
        "ticker": l["ticker"],
        "side": side,
        "series": series,
        "mk": mk,
        "prot": series.endswith("PROT"),
        "player": l.get("player"),
        "team": team,
        "game": l["game_key"],
        "rung": rung,
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "model_p": model_p,
        "tier": _alt(tier, None),
        "scs20": None if ft is None else jq_round(ft["scs20"] * 1000) / 1000,
        "scpg": None if ft is None else jq_round(ft["sc36"] * ft["min20"] / 36 * 10) / 10,
        "pts_mean20": _alt(ft.get("pts_mean20"), None) if ft is not None else None,
        "star_creator": star,
        "feed_status": _alt(f.get("status"), None) if f is not None else None,
        "injury_status": _alt(inj, l.get("inj")),
        "team_spread": spv,
        "sb": sb,
        "pc_name": _alt(pc["nm"], None) if pc is not None else None,
        "pc_injury": _alt(pc["inj"], None) if pc is not None else None,
        "is_pc": bool(pc is not None and f is not None and pc["id"] == f.get("athlete_id")),
        "creator_out": cout,
        "n_tickets": len(tags),
        "stake_riding": jq_round(riding * 100) / 100,
        "requested_floor": floor,
        "flags": flags,
        "p_leg": mid,
        "p_shift": 0,
        "stake_delta_usd": 0,
        "action": "NONE",
    }


def run_stage_a(scoreboard: Dict[str, Any], feed_rows: Iterable[Dict[str, Any]],
                legs: Iterable[Dict[str, Any]], slate_date: str) -> List[Dict[str, Any]]:
    """One row per unique (ticker, side), ordered by "ticker|side"."""
    sp = parse_spreads(scoreboard)
    F, PC = index_feed(feed_rows, recency_cut(slate_date))
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for l in legs:
        groups.setdefault(l["ticker"] + "|" + l["side"], []).append(l)
    return [tag_leg(groups[k], F, PC, sp, slate_date) for k in sorted(groups)]


def _null_first(v: Any):
    """Sort key matching jq's order for null and strings."""
    return (0, "") if v is None else (1, v)


def _group(items: List[Dict[str, Any]], keyfn) -> List[List[Dict[str, Any]]]:
    """jq group_by for null-or-string keys: groups sorted by key, input order kept."""
    buckets: Dict[Any, List[Dict[str, Any]]] = {}
    for it in items:
        buckets.setdefault(keyfn(it), []).append(it)
    return [buckets[k] for k in sorted(buckets, key=_null_first)]


def _x(row: Dict[str, Any], field: str) -> Any:
    x = row.get("x")
    return x.get(field) if x is not None else None


def _has_flag(row: Dict[str, Any], flag: str) -> bool:
    return flag in (_x(row, "flags") or [])


def run_stage_b(shadow_rows: Iterable[Dict[str, Any]], legs: Iterable[Dict[str, Any]],
                slate_date: str) -> Dict[str, Any]:
    K = {r["ticker"] + "|" + r["side"]: r for r in shadow_rows}
    J = [dict(l, x=K.get(l["ticker"] + "|" + l["side"])) for l in legs]
    by_tag = _group(J, lambda r: r["tag"])
    T = [{"tag": g[0]["tag"], "stake": g[0]["stake"], "tm": g[0].get("tm"), "n": len(g)}
         for g in by_tag]
    tot = sum(t["stake"] for t in T)
    n_slots = len(J)

    players = []
    for g in _group(J, lambda r: r.get("player")):
        stake = jq_round(sum(tg[0]["stake"] for tg in _group(g, lambda r: r["tag"])) * 100) / 100
        players.append({
            "player": g[0].get("player"),
            "team": _x(g[0], "team"),
            "tier": _x(g[0], "tier"),
            "star": _x(g[0], "star_creator"),
            "sb": _x(g[0], "sb"),
            "is_pc": _x(g[0], "is_pc"),
            "creator_out": _x(g[0], "creator_out"),
            "legs": len(set(r["ticker"] + "|" + r["side"] for r in g)),
            "tickets": len(set(r["tag"] for r in g)),
            "stake": stake,
            "share": jq_round(stake / tot * 1000) / 10,
        })
    players.sort(key=lambda p: 0 - p["stake"])

    per_ticket = []
    for g in by_tag:
        by_player = _group(g, lambda r: r.get("player"))
        per_ticket.append({
            "tag": g[0]["tag"],
            "stake": g[0]["stake"],
            "props": len(g),
            "star_legs": sum(1 for r in g if _x(r, "star_creator") is True),
            "creator_out_legs": sum(1 for r in g if _x(r, "creator_out")),
            "s1": sum(1 for r in g if _has_flag(r, "S1_STAR_CREATOR_AGAINST_SCRIPT")),
            "s2": sum(1 for r in g if _has_flag(r, "S2_CREATOR_OUT_TEAMMATE_AST_YES")),
            "s5": sum(1 for r in g if _has_flag(r, "S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH")),
            "i4": sum(1 for r in g if _has_flag(r, "I4_MID_BELOW_REQUESTED_FLOOR")),
            "max_legs_one_player": max(len(pg) for pg in by_player),
            "players_3plus": sum(1 for pg in by_player if len(pg) >= 3),
            "same_team_max": max(len(tg) for tg in _group(g, lambda r: _x(r, "team"))),
        })

    return {
        "schema": SCHEMA_AUDIT,
        "slate_date": slate_date,
        "tickets": len(T),
        "slate_stake": jq_round(tot * 100) / 100,
        "nba_prop_slots": n_slots,
        "unique_legs": len(K),
        "slot_share_by_tier": [
            {"tier": _x(g[0], "tier"), "slots": len(g),
             "share": jq_round(len(g) / n_slots * 1000) / 10}
            for g in _group(J, lambda r: _x(r, "tier"))],
        "slot_share_by_mk": [
            [(_x(g[0], "mk") or "") + "|" + g[0]["side"], len(g)]
            for g in _group(J, lambda r: (_x(r, "mk") or "") + "|" + r["side"])],
        "players": players,
        "per_ticket": per_ticket,
    }


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-330 NBA-08 leg-rule tagger (shadow only)")
    ap.add_argument("--slate", required=True, help="slate date, YYYY-MM-DD")
    ap.add_argument("--feed", required=True, help="CLA-235 shadow feed JSONL (cla235.nba08.v1)")
    ap.add_argument("--legs", required=True, help="pre-bet candidate legs JSONL (one row per ticket slot)")
    ap.add_argument("--scoreboard", required=True, help="pre-game ESPN scoreboard JSON (spreads only)")
    ap.add_argument("--out", required=True, help="output JSONL of leg rows")
    ap.add_argument("--audit-out", default=None, help="optional output JSON of the ticket audit")
    a = ap.parse_args(argv)

    with open(a.scoreboard, "r", encoding="utf-8") as fh:
        scoreboard = json.load(fh)
    legs = read_jsonl(a.legs)
    rows = run_stage_a(scoreboard, read_jsonl(a.feed), legs, a.slate)
    with open(a.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(_dump(r) + "\n")
    if a.audit_out:
        with open(a.audit_out, "w", encoding="utf-8") as fh:
            fh.write(_dump(run_stage_b(rows, legs, a.slate)) + "\n")
    print("wrote %d leg rows (shadow; no probability, gate or stake effect)" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())

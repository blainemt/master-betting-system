"""CLA-408 receiving-leg pre-bet lint and post-mortem attribution (research prototype).

NEVER EXECUTED: python3 was refused in the Claude Architect parallel runner that
wrote this file. Every expected value in test_rec_postmortem_lint.py comes from
the jq stages that did run (s1_prebet_lint_fixed.jq, s2_attribution.jq). Run the
tests before trusting anything here.

Research only. Not wired to production: it does not import or modify
fast_parlay_placer.py, prewarm_pool.py or any live module, places nothing,
sends no RFQs, and opens no database. Standard library only.

Parts
  (a) lint_pool_leg      -> S1 pre-bet lint of one pool leg (schema cla408.rec_prebet_lint.v1)
  (b) attribute_leg      -> S2 post-mortem attribution of one graded leg (schema cla408.rec_attrib.v1)
  (c) lint_ticket        -> ticket caps: TEAM_GAME_CAP, PLAYER_CAP on YES receiving legs
  (d) main()             -> CLI: pool JSON(s) + nx_asof_dec26.jsonl -> JSONL

Port of s1_prebet_lint_fixed.jq: team split uses the 3-letter prefix only when the
game string has at least 2 letters left after removing it (fixes SFKC -> "SFK").
The originally run s1_prebet_lint.jq lacks that guard (see README, defect D1).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any, Dict, Iterable, List, Optional, Tuple

LINT_SCHEMA = "cla408.rec_prebet_lint.v1"
ATTRIB_SCHEMA = "cla408.rec_attrib.v1"

PROT_YES_MIN_ASK = 0.90          # VETO_PROT_BELOW_90 when ask < 0.90
STD_YES_MIN_ASK = 0.85           # S2 STD_BELOW_85 (historical standard YES legs)
WIDE_QUOTE = 0.05001             # REVIEW_WIDE_QUOTE when ask - bid > this
TEAM_VOLUME_LOW = 0.75           # team WR/TE targets / prior-4 average
TEAM_VOLUME_HIGH = 1.25
PLAYER_VOLUME_LOW = 0.6          # player targets < 0.6 * vol4
PLAYER_VOLUME_SPIKE = 1.5        # player targets > 1.5 * vol4
CATCH_GAP = 0.20                 # realized catch rate < cr8 - 0.20

TEAM_ALIAS = {"JAC": "JAX", "LAR": "LA"}
_SUFFIX = re.compile(r"^(Jr\.?|Sr\.?|II|III|IV|V)$")


def r3(x: float) -> float:
    """jq: (. * 1000 | round / 1000). jq round is half away from zero."""
    v = x * 1000
    rounded = int(v + 0.5) if v >= 0 else -int(-v + 0.5)
    return rounded / 1000


def name_key(name: str) -> str:
    parts = [p for p in name.split(" ") if not _SUFFIX.match(p)]
    if not parts:
        return ""
    raw = parts[0][0:1] + "".join(parts[1:])
    return re.sub(r"[^A-Z]", "", raw.upper())


def team_alias(code: str) -> str:
    return TEAM_ALIAS.get(code, code)


def split_team(game: str, player_code: str) -> Tuple[str, str]:
    """Return (team, name_key) from e.g. game 'SFKC', code 'SFKALLEN'."""
    pn = re.sub(r"[0-9]", "", player_code)
    room3 = len(game) - 3 >= 2
    p3 = pn[0:3]
    if room3 and (game.startswith(p3) or game.endswith(p3)):
        return p3, pn[3:]
    return pn[0:2], pn[2:]


def rung_index(market: str, rung: float) -> Optional[int]:
    if market == "rec":
        if rung <= 2:
            return 0
        if rung <= 3:
            return 1
        if rung <= 4:
            return 2
        return None
    if rung <= 15:
        return 0
    if rung <= 25:
        return 1
    if rung <= 40:
        return 2
    return None


def _num(x: Any) -> Any:
    """Render integral floats as ints, as jq prints them."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def build_nx_index(nx_rows: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Last row wins per name key, as jq reduce does (see README defect D2)."""
    out: Dict[str, Dict[str, Any]] = {}
    for f in nx_rows:
        if f.get("kind") == "nx":
            out[name_key(f["nm"])] = f
    return out


# (a) S1 -----------------------------------------------------------------------

def lint_pool_leg(leg: Dict[str, Any], nx: Dict[str, Dict[str, Any]], generated_pt: Optional[str]) -> Dict[str, Any]:
    sg = leg["ticker"].split("-")
    game = sg[1][7:]
    team, nk = split_team(game, sg[2])
    market = "recy" if "YDS" in sg[0] else "rec"
    rung = float(sg[3])
    ri = rung_index(market, rung)
    f = nx.get(name_key(leg.get("player") or "")) or nx.get(nk)
    ask = leg.get("side_ask")
    bid = leg.get("side_bid")
    prot = (leg.get("protected") is True) or ("PROT" in sg[0])
    side = leg.get("side")

    veto: List[str] = []
    if side == "no":
        veto.append("VETO_PLAYER_NO_CEILING")
    if side == "yes" and not prot:
        veto.append("VETO_YES_NOT_PROT")
    if ask is None:
        veto.append("VETO_NO_PRICE")
    if side == "yes" and prot and ask is not None and ask < PROT_YES_MIN_ASK:
        veto.append("VETO_PROT_BELOW_90")
    if side == "yes" and ri is None:
        veto.append("VETO_NONFLOOR_RUNG")
    if leg.get("phase") != "pregame":
        veto.append("VETO_NOT_PREGAME")

    review: List[str] = []
    if ask is not None and bid is not None and (ask - bid) > WIDE_QUOTE:
        review.append("REVIEW_WIDE_QUOTE")
    if f is None or not f.get("elig"):
        review.append("REVIEW_NO_VOLUME_HISTORY")
    if f is not None and f.get("tm") != team_alias(team):
        review.append("REVIEW_TEAM_MISMATCH")

    mid = r3((ask + bid) / 2) if ask is not None and bid is not None else None
    width = r3(ask - bid) if ask is not None and bid is not None else None
    feats = None
    if f is not None:
        feats = {
            "vol4": _num(f["vol4"]),
            "last4_tgt": f.get("last4_tgt"),
            "np": f.get("np"),
            "cr8": r3(f["cr8"]),
            "catch_heat_third": f.get("third"),
            "profile_cold_catch": f.get("prof"),
            "exp_catchable_tgts": r3(f["vol4"] * f["cr8"]),
            "last_g": f.get("last_g"),
        }
    if ask is not None and bid is not None:
        order_key = 0 - (ask + bid) / 2
    else:
        order_key = 0 - (ask or 0)
    return {
        "schema": LINT_SCHEMA, "promoted": False, "generated_pt": generated_pt,
        "ticker": leg["ticker"], "side": side, "protected": prot, "market": market,
        "rung": _num(rung), "rung_index": ri, "player": leg.get("player"), "team": team,
        "game_key": leg.get("game_key"), "start_utc": leg.get("start_utc"), "phase": leg.get("phase"),
        "ask": ask, "bid": bid, "mid": mid, "width": width, "model_p": leg.get("best_p"),
        "team_game": f"{leg.get('game_key')}:{team}", "shadow_features": feats,
        "veto": veto, "review": review,
        "decision": "VETO" if veto else ("REVIEW" if review else "PASS"),
        "order_key": order_key, "result": None,
    }


def lint_pools(pools: List[Dict[str, Any]], nx: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """jq: collect NFLREC legs from every pool, unique_by(ticker|side|gen) (sorted by that key)."""
    rows: Dict[str, Tuple[Dict[str, Any], Optional[str]]] = {}
    for pool in pools:
        gen = pool.get("generated_pt")
        for leg in pool.get("legs") or []:
            if not str(leg.get("ticker", "")).startswith("KXNFLREC"):
                continue
            key = f"{leg['ticker']}|{leg.get('side')}|{gen}"
            rows.setdefault(key, (leg, gen))
    return [lint_pool_leg(leg, nx, gen) for _, (leg, gen) in sorted(rows.items())]


# (b) S2 -----------------------------------------------------------------------

def attribute_leg(leg: Dict[str, Any], team_ratio: Optional[float], act: Optional[Dict[str, Any]],
                  team_cluster: bool, has_box: bool) -> Dict[str, Any]:
    """leg keys: side, prot, ask, rung_index, vol4, cr8, third. act: tgt, rec (f2 box rows only).

    team_cluster: two or more different players on this team-game missed YES legs (slate-level input).
    has_box: the leg joined to an as-of feature row (jq: $l.f != null).
    """
    side, ask, prot = leg["side"], leg.get("ask"), bool(leg.get("prot"))
    vol4, cr8 = leg.get("vol4"), leg.get("cr8")
    tags: List[str] = []
    if side == "yes":
        if ask is None:
            tags.append("NO_PRICE")
        if ask is not None and prot and ask < PROT_YES_MIN_ASK:
            tags.append("PROT_BELOW_90")
        if ask is not None and not prot and ask < STD_YES_MIN_ASK:
            tags.append("STD_BELOW_85")
        if leg.get("rung_index") is None:
            tags.append("NONFLOOR_RUNG")
        if team_cluster:
            tags.append("TEAM_CLUSTER")
        if team_ratio is not None and team_ratio < TEAM_VOLUME_LOW:
            tags.append("TEAM_VOLUME_LOW")
        if act is not None and act["tgt"] < PLAYER_VOLUME_LOW * vol4:
            tags.append("PLAYER_VOLUME_LOW")
        if (act is not None and act["tgt"] >= PLAYER_VOLUME_LOW * vol4 and act["tgt"] > 0
                and act["rec"] / act["tgt"] < cr8 - CATCH_GAP):
            tags.append("CATCH_SHORTFALL")
        if not has_box:
            tags.append("NO_BOX_JOIN")
        if "NO_PRICE" in tags:
            primary = "pre_bet:NO_PRICE"
        elif "PROT_BELOW_90" in tags or "STD_BELOW_85" in tags:
            primary = "pre_bet:PRICE_FLOOR"
        elif "NONFLOOR_RUNG" in tags:
            primary = "pre_bet:NONFLOOR_RUNG"
        elif "TEAM_VOLUME_LOW" in tags:
            primary = "game:TEAM_VOLUME_LOW"
        elif "PLAYER_VOLUME_LOW" in tags:
            primary = "game:PLAYER_VOLUME_LOW"
        elif "CATCH_SHORTFALL" in tags:
            primary = "game:CATCH_SHORTFALL"
        elif "NO_BOX_JOIN" in tags:
            primary = "unknown:NO_BOX_JOIN"
        else:
            primary = "game:EFFICIENCY"
    else:
        if act is not None and act["tgt"] > PLAYER_VOLUME_SPIKE * vol4:
            tags.append("PLAYER_VOLUME_SPIKE")
        if team_ratio is not None and team_ratio > TEAM_VOLUME_HIGH:
            tags.append("TEAM_VOLUME_HIGH")
        if has_box and leg.get("third") == "cold":
            tags.append("COLD_STREAK_FLAG")
        if not has_box:
            tags.append("NO_BOX_JOIN")
        if "PLAYER_VOLUME_SPIKE" in tags:
            primary = "game:PLAYER_VOLUME_SPIKE"
        elif "TEAM_VOLUME_HIGH" in tags:
            primary = "game:TEAM_VOLUME_HIGH"
        elif "NO_BOX_JOIN" in tags:
            primary = "unknown:NO_BOX_JOIN"
        else:
            primary = "game:EFFICIENCY"
    return {"schema": ATTRIB_SCHEMA, "tags": tags, "primary": primary}


# (c) ticket lint --------------------------------------------------------------

def lint_ticket(legs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """legs: lint rows (or dicts with ticker, side, team_game, player).

    TEAM_GAME_CAP: more than one YES receiving leg from one team-game.
    PLAYER_CAP: more than one receiving leg (any side) for one player.
    Variance policy only: placed-leg same-team r = 0.05 +/- 0.11 (CLA-408), 0.03 +/- 0.045 (CLA-314).
    """
    per_tg: Dict[str, int] = {}
    per_pl: Dict[str, int] = {}
    for leg in legs:
        if not str(leg.get("ticker", "")).startswith("KXNFLREC"):
            continue
        sg = leg["ticker"].split("-")
        pl_key = f"{sg[1]}:{re.sub(r'[0-9]', '', sg[2])}"
        per_pl[pl_key] = per_pl.get(pl_key, 0) + 1
        if leg.get("side") == "yes":
            tg = leg.get("team_game")
            if tg is None:
                team, _ = split_team(sg[1][7:], sg[2])
                tg = f"{sg[1]}:{team}"
            per_tg[tg] = per_tg.get(tg, 0) + 1
    flags: List[str] = []
    over_tg = sorted(k for k, v in per_tg.items() if v > 1)
    over_pl = sorted(k for k, v in per_pl.items() if v > 1)
    if over_tg:
        flags.append("TEAM_GAME_CAP")
    if over_pl:
        flags.append("PLAYER_CAP")
    return {"flags": flags, "team_games_over_cap": over_tg, "players_over_cap": over_pl,
            "max_yes_per_team_game": max(per_tg.values()) if per_tg else 0}


# (d) CLI ----------------------------------------------------------------------

def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-408 receiving pre-bet lint (research shadow only)")
    ap.add_argument("--pool", action="append", required=True, help="prewarm pool JSON; repeatable")
    ap.add_argument("--nx", required=True, help="nx_asof_dec26.jsonl (as-of WR/TE features)")
    ap.add_argument("--out", default="-", help="output JSONL path or - for stdout")
    a = ap.parse_args(argv)
    nx = build_nx_index(_read_jsonl(a.nx))
    pools = []
    for p in a.pool:
        with open(p, encoding="utf-8") as fh:
            pools.append(json.load(fh))
    rows = lint_pools(pools, nx)
    fh = sys.stdout if a.out == "-" else open(a.out, "w", encoding="utf-8")
    try:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    finally:
        if fh is not sys.stdout:
            fh.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

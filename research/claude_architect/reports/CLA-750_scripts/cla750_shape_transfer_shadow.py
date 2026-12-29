#!/usr/bin/env python3
"""CLA-750 shadow prototype: cross-sport team-ladder shape flags and same-game pair rules.

RESEARCH ONLY. Not executed in the CLA-750 run (python3 script.py is refused in the
Claude Architect runner). It reads a pool JSON plus an optional book-close sidecar and
writes one shadow row per leg (schema "cla750.shape.v1"). It never places orders, never
sends RFQs, never edits production files, and it never changes p_leg: p_leg is always
the Kalshi mid.

Inputs
  --pool     data/prewarm_pool/latest_pool.json (quotes only)
  --closes   JSONL sidecar, one row per game:
             {"game_key", "sport", "home", "away", "T" (close total), "mh" (home expected margin),
              "close_ts"}  -- must be stamped before the decision time.
  --maps     JSON with per-sport sorted standardized residual arrays and sigmas:
             {"<sport>": {"sig_team", "sig_margin", "zt": [...], "zm": [...], "n_team", "n_margin",
                          "source": "own|nfl_transfer|normal"}}
             Built walk-forward from data stamped before the decision time.
  --out      shadow JSONL
"""
import argparse
import bisect
import json
import math
from collections import defaultdict

SCHEMA = "cla750.shape.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}
WIDTH_MAX = 0.05
PROT_MIN_MID = 0.96
TEAM_BAND_MIN = 0.85
NEG_COST_VETO = 0.003

# Map source per sport, fixed before any forward look (CLA-750 section 4).
#   own           : the sport's own multi-season empirical map (MLB; NFL)
#   nfl_transfer  : the NFL standardized map (NCAAF; NBA ranking only)
#   normal        : fixed-SD Normal is adequate (NCAAB)
#   poisson       : as-of team-rate Poisson (NHL)
MAP_SOURCE = {"nfl": "own", "mlb": "own", "ncaaf": "nfl_transfer", "nba": "nfl_transfer",
              "ncaab": "normal", "nhl": "poisson"}
SHAPE_FLAG_PP = 0.02      # map p minus mid at or above this -> REVIEW_SHAPE_FLOOR
MLB_CEIL_GAP_PP = 0.015   # Normal p minus map p at or above this on an MLB NO ceiling -> REVIEW_MLB_CEIL
BIG_FAV = {"nba": 9.5, "ncaab": 14.5, "ncaaf": 14.0, "nfl": 7.0}


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def emp_upper(arr, z):
    """Share of the sorted array strictly above z, with the (+0.5)/(n+1) shrink."""
    n = len(arr)
    return (n - bisect.bisect_right(arr, z) + 0.5) / (n + 1)


def emp_lower(arr, z):
    n = len(arr)
    return (bisect.bisect_left(arr, z) + 0.5) / (n + 1)


def pois_ge(lam, t):
    if t <= 0:
        return 1.0
    return 1.0 - sum(math.exp(-lam + j * math.log(lam) - math.lgamma(j + 1)) for j in range(t))


def parse_leg(leg):
    t = leg.get("ticker", "")
    parts = t.split("-")
    series = parts[0] if parts else ""
    sport = (leg.get("sport") or "").lower()
    kind = leg.get("kind") or ""
    side = (leg.get("side") or "yes").lower()
    ask = leg.get("side_ask")
    bid = leg.get("side_bid")
    mid = (ask + bid) / 2.0 if ask is not None and bid is not None else None
    width = (ask - bid) if ask is not None and bid is not None else None
    tail = parts[-1] if parts else ""
    team = tail.rstrip("0123456789") or None
    digits = tail[len(team or ""):]
    line = int(digits) if digits.isdigit() else None
    return {"ticker": t, "series": series, "sport": sport, "kind": kind, "side": side,
            "mid": mid, "width": width, "team": team, "line": line,
            "game_key": leg.get("game_key") or leg.get("event_ticker"),
            "protected": bool(leg.get("protected") or series.endswith("PROT")),
            "player": leg.get("player")}


def team_shape(row, close, maps):
    """Map and Normal probability for a team-total leg. Kalshi rung 'TEAMk' = team scores k or more."""
    sp = row["sport"]
    m = maps.get(sp) or {}
    src = MAP_SOURCE.get(sp, "normal")
    if close is None or row["line"] is None or row["team"] is None:
        return None
    home = row["team"] == close["home"]
    imp = (close["T"] + close["mh"]) / 2.0 if home else (close["T"] - close["mh"]) / 2.0
    if sp == "nhl":
        lam = close.get("lam_home" if home else "lam_away")
        if lam is None:
            return None
        p_yes = pois_ge(lam, row["line"])
        return {"imp": lam, "p_normal": None, "p_map": p_yes if row["side"] == "yes" else 1 - p_yes,
                "map_source": "poisson"}
    sig = m.get("sig_team")
    if not sig:
        return None
    x = row["line"] - 0.5 - imp            # YES iff residual > x
    p_norm_yes = 1.0 - phi(x / sig)
    if src == "normal" or not m.get("zt"):
        p_map_yes = p_norm_yes
    else:
        p_map_yes = emp_upper(m["zt"], x / sig)
    if row["side"] == "yes":
        return {"imp": imp, "p_normal": p_norm_yes, "p_map": p_map_yes, "map_source": src}
    return {"imp": imp, "p_normal": 1 - p_norm_yes, "p_map": 1 - p_map_yes, "map_source": src}


def neg_pairs(rows):
    """Same game, same team X: (spread NO X) with (team-total YES X or ML YES X)."""
    by_game = defaultdict(list)
    for r in rows:
        by_game[r["game_key"]].append(r)
    for g, legs in by_game.items():
        for a in legs:
            a.setdefault("neg_partners", [])
            a.setdefault("pace_partners", [])
            if a["mid"] is None:
                continue
            for b in legs:
                if b is a or b["mid"] is None:
                    continue
                spread_no = a["kind"] == "spread" and a["side"] == "no"
                yes_same = (b["kind"] in ("team_total", "moneyline") and b["side"] == "yes"
                            and b["team"] == a["team"])
                if spread_no and yes_same:
                    cost = (1 - a["mid"]) * (1 - b["mid"])
                    a["neg_partners"].append([b["ticker"], round(cost, 5)])
                    b.setdefault("neg_partners", []).append([a["ticker"], round(cost, 5)])
                # S750-3: same-game basketball/NFL team totals on both teams, same side -> pace-coupled
                if (a["sport"] in ("nba", "ncaab", "nfl") and a["kind"] == "team_total"
                        and b["kind"] == "team_total" and a["side"] == b["side"]
                        and a["team"] != b["team"]):
                    a["pace_partners"].append(b["ticker"])


def decide(r):
    if r["sport"] not in CORE6:
        return "VETO_SCOPE"
    if r["sport"] in LIVE_EXCLUDED:
        return "VETO_NCAAB_LIVE"
    if r["mid"] is None or r["width"] is None or r["width"] > WIDTH_MAX:
        return "REQUOTE"
    if r["kind"] == "prot_prop" or r["player"]:
        if r["side"] == "no":
            return "VETO_PLAYER_NO_CEILING"
        if not r["protected"]:
            return "VETO_NOT_PROT"
        if r["mid"] < PROT_MIN_MID:
            return "VETO_PROT_LT96"
        return "PASS"
    neg = max([c for _, c in r.get("neg_partners", [])] or [0.0])
    if neg >= NEG_COST_VETO:
        return "VETO_NEG_PAIR"
    if r["mid"] < TEAM_BAND_MIN:
        return "INFO_BELOW_BAND"
    if r.get("pace_partners"):
        return "PASS_STACK_UNIT"
    return "PASS"


def review_flags(r, shape, close):
    flags = []
    if shape is None:
        return flags
    if r["kind"] == "team_total" and r["side"] == "yes" and r["sport"] in ("nfl", "ncaaf", "nba", "mlb"):
        if shape["p_map"] - r["mid"] >= SHAPE_FLAG_PP:
            flags.append("S750_1_SHAPE_FLOOR")
    if r["kind"] == "team_total" and r["side"] == "no" and r["sport"] == "mlb":
        if shape["p_normal"] is not None and shape["p_normal"] - shape["p_map"] >= MLB_CEIL_GAP_PP:
            flags.append("S750_2_MLB_CEIL_TRAP")
    if close is not None and r["kind"] == "spread" and r["side"] == "no" and r["sport"] in BIG_FAV:
        fav_home = close["mh"] >= 0
        fav = close["home"] if fav_home else close["away"]
        if abs(close["mh"]) >= BIG_FAV[r["sport"]]:
            if r["team"] == fav:
                flags.append("S750_4_BIGFAV_NO_FAV_BY_K")       # runs 2-3 pp under N: REVIEW
            elif r["sport"] in ("nfl", "ncaaf"):
                flags.append("S750_4_BIGFAV_NO_DOG_BY_K_PLUS")  # runs +3.4/+3.6 pp: REVIEW (rank only)
    return flags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--closes")
    ap.add_argument("--maps")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pool = json.load(open(a.pool))
    legs = pool["legs"] if isinstance(pool, dict) and "legs" in pool else pool
    closes = {}
    if a.closes:
        for line in open(a.closes):
            c = json.loads(line)
            closes[c["game_key"]] = c
    maps = json.load(open(a.maps)) if a.maps else {}
    rows = [parse_leg(l if isinstance(l, dict) else {"ticker": l}) for l in legs]
    neg_pairs(rows)
    with open(a.out, "w") as f:
        for r in rows:
            close = closes.get(r["game_key"])
            shape = team_shape(r, close, maps) if r["kind"] == "team_total" else None
            out = {
                "schema": SCHEMA, "ticker": r["ticker"], "side": r["side"], "sport": r["sport"],
                "kind": r["kind"], "game_key": r["game_key"], "team": r["team"], "line": r["line"],
                "mid": r["mid"], "width": r["width"], "p_leg": r["mid"],
                "imp": shape and shape["imp"], "p_normal": shape and shape["p_normal"],
                "p_map": shape and shape["p_map"], "map_source": shape and shape["map_source"],
                "close_ts": close and close.get("close_ts"),
                "neg_partners": r.get("neg_partners", []), "pace_partners": r.get("pace_partners", []),
                "decision_shadow": decide(r), "review_flags": review_flags(r, shape, close),
                "outcome": None,
            }
            f.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()

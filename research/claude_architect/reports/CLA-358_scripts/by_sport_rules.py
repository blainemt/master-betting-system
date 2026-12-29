"""CLA-358 by-sport leg-selection rules: prototype (UNEXECUTED; python was refused in the runner).

Research/spec only. Reads a pool file (list of legs with ticker, side, ask, bid, optional lty)
and writes shadow rows (schema cla358.by_sport_rules.v1). Never places orders, never sends RFQs,
never opens any SQLite database.

Parity target: CLA-358_scripts/README.md section 8 (jq greedy build) -> pool_build_v1.json
(155 eligible legs on the Dec 27 pool; 100x build not reached at 75 legs / 35 games / 22.6x).

Usage (research only):
    python3 by_sport_rules.py --pool in_pool_dec27.jsonl --ladders 100,250,500,1000 --out shadow.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict

SCHEMA = "cla358.by_sport_rules.v1"
EPS = 1e-9

# Order matters: longer prefixes first (KXNCAAMB before KXNCAAF is fine because of distinct text).
SPORT_PREFIX = [("KXNCAAMB", "ncaab"), ("KXNCAAWB", "ncaab"), ("KXNCAAF", "ncaaf"),
                ("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")]
# Allow-list of game-line series suffixes (after the sport prefix). Fail closed otherwise.
GAME_LINE_SUFFIX = {"GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "TOTALPRECISE", "1HSPREAD", "1HTOTAL",
                    "1QSPREAD", "1QTOTAL", "1PSPREAD", "1PTOTAL", "WINMARGIN", "OT"}
# Season futures and other non-leg series.
NON_LEG_SERIES = {"KXNCAAF", "KXNCAAFFINALIST", "KXNCAAFSF"}
# Per sport: (game-line legs per game, PROT YES per game, NO ceilings per game, all legs per game)
CAPS = {"nba": (1, 3, 3, 4), "nfl": (1, 2, 2, 4), "nhl": (2, 0, 3, 4),
        "ncaaf": (1, 0, 0, 2), "mlb": (1, 0, 0, 2)}
LEG_FLOOR_MID = 0.85
PROT_ASK_FLOOR = 0.96
CEILING_MID_FLOOR = 0.90
MAX_ASK = 0.985
MAX_WIDTH = 0.05
WAVE_REUSE_CAP = 2
# Pending owner approval: emitted as WARN until set True.
OWNER_APPROVED_CLA358 = False


def sport_of(ticker: str) -> str | None:
    for pre, sp in SPORT_PREFIX:
        if ticker.startswith(pre):
            return sp
    return None


def class_of(ticker: str, side: str, sport: str) -> str:
    series = ticker.split("-")[0]
    if series in NON_LEG_SERIES:
        return "not_a_leg"
    pre = next(p for p, s in SPORT_PREFIX if ticker.startswith(p))
    suffix = series[len(pre):]
    if suffix in GAME_LINE_SUFFIX:
        return "game_line"
    if series.endswith("PROT"):
        return "prot_floor_yes" if side == "yes" else "prot_no"
    return "std_prop_yes" if side == "yes" else "prop_no_ceiling"


def keys(ticker: str) -> tuple[str, str, str]:
    parts = ticker.split("-")
    series, game = parts[0], parts[1] if len(parts) > 1 else ""
    pk = re.sub(r"[0-9]+$", "", parts[2]) if len(parts) > 2 else ""
    return game, f"{game}|{series}|{pk}", f"{game}|{pk}"


def enrich(leg: dict) -> dict:
    t, sd = leg["ticker"], leg.get("side", "yes")
    sp = sport_of(t)
    out = dict(leg, side=sd, sport=sp)
    out["class"] = class_of(t, sd, sp) if sp else "out_of_scope"
    a, b = float(leg["ask"]), float(leg["bid"])
    out["mid"], out["width"] = (a + b) / 2.0, a - b
    out["game_key"], out["player_stat_key"], out["player_key"] = keys(t)
    return out


def leg_verdict(leg: dict, floor: float = LEG_FLOOR_MID) -> tuple[str, list[str], list[str]]:
    sp, cls = leg["sport"], leg["class"]
    ask, mid, w = leg["ask"], leg["mid"], leg["width"]
    block, warn = [], []
    if sp not in CAPS:
        block.append("B1_scope_or_ncaab")
    if cls in ("not_a_leg", "out_of_scope"):
        block.append("B0_not_a_leg")
    if cls == "std_prop_yes":
        block.append("B2_nhl_yes_prop_no_prot_series" if sp == "nhl" else "B3_yes_prop_not_prot")
    if w > MAX_WIDTH + EPS:
        block.append("W_width_over_5c")
    if ask > MAX_ASK + EPS:
        block.append("B5_above_0985")
    if mid < floor - EPS:
        block.append("B4_below_floor")
    if cls == "prop_no_ceiling" and mid < CEILING_MID_FLOOR - EPS:
        block.append("B9_ceiling_below_090")
    if cls == "prot_floor_yes" and ask < PROT_ASK_FLOOR - EPS:
        (block if OWNER_APPROVED_CLA358 else warn).append("B6_prot_below_096")
    if cls == "prot_no":
        (block if OWNER_APPROVED_CLA358 else warn).append("B8_no_on_prot_series")
    return ("BLOCK" if block else ("WARN" if warn else "PASS")), block, warn


def cap_bucket(cls: str) -> int:
    return {"game_line": 0, "prot_floor_yes": 1, "prop_no_ceiling": 2}.get(cls, 0)


def build_ticket(cands: list[dict], target: float, wave_uses: dict) -> dict:
    """Greedy by mid. cands must be eligible, one row per player_stat_key (safest rung)."""
    per_game = defaultdict(lambda: [0, 0, 0, 0])  # gl, prot, ceil, all
    players: set[str] = set()
    legs, s = [], 0.0
    goal = math.log(target)
    for c in cands:
        if s >= goal:
            break
        if wave_uses.get(c["ticker"], 0) >= WAVE_REUSE_CAP:
            continue  # capped: the next candidate is a different player, never a tighter rung
        # jq parity: the key applies to game lines too (game|team), so one line per team per game.
        if c["player_key"] in players:
            continue
        caps = CAPS[c["sport"]]
        g = per_game[c["game_key"]]
        bkt = cap_bucket(c["class"])
        if g[3] >= caps[3] or g[bkt] >= caps[bkt]:
            continue
        legs.append(c)
        s += -math.log(c["ask"])
        g[bkt] += 1
        g[3] += 1
        players.add(c["player_key"])
    for c in legs:
        wave_uses[c["ticker"]] = wave_uses.get(c["ticker"], 0) + 1
    p_mid = math.exp(sum(math.log(c["mid"]) for c in legs)) if legs else 0.0
    mult = math.exp(s)
    return {"ladder": target, "reached": s >= goal - EPS, "legs": legs, "posted_mult": mult,
            "mid_product": p_mid, "value_at_mid_posted": p_mid * mult,
            "games": len({c["game_key"] for c in legs})}


def ladder_verdict(ladder: int, value_at_mid_filled: float | None, fill_to_posted: float | None,
                   owner_requested: bool) -> tuple[str, list[str]]:
    r = []
    if ladder >= 500 and not owner_requested:
        r.append("L1_500x_plus_owner_request_only")
    if fill_to_posted is not None and ladder >= 250 and fill_to_posted < 0.60 - EPS:
        r.append("L2_fill_to_posted_below_060")
    if value_at_mid_filled is not None and ladder <= 100 and value_at_mid_filled < 0.30 - EPS:
        r.append("L3_value_at_mid_below_030")
    return ("BLOCK" if r else "PASS"), r


def run(pool_rows: list[dict], ladders: list[int], slate: str, floor: float) -> list[dict]:
    rows, eligible = [], []
    for raw in pool_rows:
        leg = enrich({"ticker": raw.get("ticker") or raw["t"], "side": raw.get("side") or raw.get("sd", "yes"),
                      "ask": raw.get("ask", raw.get("a")), "bid": raw.get("bid", raw.get("b"))})
        v, blk, wrn = leg_verdict(leg, floor)
        leg.update(verdict=v, reasons=blk, warn=wrn)
        rows.append(leg)
        if v != "BLOCK" and not wrn:
            eligible.append(leg)
    best: dict[str, dict] = {}
    for c in eligible:
        k = c["player_stat_key"]
        if k not in best or c["mid"] > best[k]["mid"]:
            best[k] = c
    cands = sorted(best.values(), key=lambda c: (-c["mid"], c["ask"] - c["mid"]))
    uses: dict[str, int] = {}
    tickets = [build_ticket(cands, m, uses) for m in ladders]
    out = []
    for leg in rows:
        out.append({"schema": SCHEMA, "row": "leg", "slate": slate, "ticker": leg["ticker"], "side": leg["side"],
                    "sport": leg["sport"], "class": leg["class"], "game_key": leg["game_key"],
                    "player_key": leg["player_key"], "ask": leg["ask"], "bid": leg["bid"],
                    "mid": round(leg["mid"], 4), "width": round(leg["width"], 4), "verdict": leg["verdict"],
                    "reasons": leg["reasons"], "warn": leg["warn"],
                    "selected_for": [t["ladder"] for t in tickets if leg in t["legs"]],
                    "outcome": None, "settle_type": None})
    for t in tickets:
        gl = defaultdict(int)
        per = defaultdict(int)
        for c in t["legs"]:
            per[c["game_key"]] += 1
            if c["class"] == "game_line":
                gl[c["game_key"]] += 1
        by_sport = defaultdict(int)
        for c in t["legs"]:
            by_sport[c["sport"]] += 1
        out.append({"schema": SCHEMA, "row": "ticket", "slate": slate, "ladder": t["ladder"],
                    "reachable": t["reached"], "legs": len(t["legs"]), "games": t["games"],
                    "max_legs_per_game": max(per.values(), default=0),
                    "max_game_lines_per_game": max(gl.values(), default=0), "by_sport": dict(by_sport),
                    "posted_mult": round(t["posted_mult"], 1), "mid_product": t["mid_product"],
                    "value_at_mid_posted": round(t["value_at_mid_posted"], 4), "filled_mult": None,
                    "fill_to_posted": None, "value_at_mid_filled": None, "stake_usd": None})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--ladders", default="100,250,500,1000")
    ap.add_argument("--slate", default="")
    ap.add_argument("--floor", type=float, default=LEG_FLOOR_MID)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.pool) as f:
        rows = [json.loads(x) for x in f if x.strip()]
    res = run(rows, [int(x) for x in a.ladders.split(",")], a.slate, a.floor)
    with open(a.out, "w") as f:
        for r in res:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()

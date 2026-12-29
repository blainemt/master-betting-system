#!/usr/bin/env python3
"""CLA-450 combo-eligibility lint: research prototype, NEVER EXECUTED.

The worker that wrote this could not run Python (the runner refused it). Every
number in the CLA-450 report comes from the jq programs in README.md. Before using
this file, run:

    python3 cla450_combo_elig_lint.py --selftest
    python3 cla450_combo_elig_lint.py flags ../CLA-439_scripts/legs439.jsonl > /tmp/x.jsonl
    # then compare /tmp/x.jsonl field f with legs450.jsonl (same order, same flags)

Shadow / log-only. It places nothing, sends no RFQ, reads no database and changes
no live code. Live behaviour stays as it is until Blaine signs off (see the report,
section 9).

Leg input (one JSON object per line): ticker or tk, side or sd, ask or a,
sport, cls (placed-ledger class) or leg_type (prewarm pool), protected (pool),
game or game_key, ticket (optional).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

PROT_FAMILIES = {
    "nba": {"PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "STOCK", "2D", "3D"},
    "nfl": {"PASSYDS", "PASSTDS", "PASSINT", "REC", "RECYDS", "RSHYDS", "RRYDS", "TD"},
}
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_PREFIXES = ("NCAAMB", "NCAAB", "NCAAF", "NBA", "NFL", "NHL", "MLB")

# thresholds (report section 7)
G1_PROT_MIN_ASK = 0.96      # shadow gate: protected YES floors below this are demoted
G2_ALTSPREAD_MIN_ASK = 0.90  # shadow gate: alt-spread NO below this is demoted
H5_MIN_ASK = 0.80           # placer default floor; legs below are not boosters
W1_REQUOTE_ASK = 0.99       # re-quote and confirm the best maker still quotes
W3_WIDE = 0.05              # bid-ask width above this is a wide quote
MAX_TICKETS_PER_LEG = 3     # exposure cap per unique leg per wave (report R5)


def series_of(ticker: str) -> str:
    return ticker.split("-")[0]


def family_of(ticker: str) -> str:
    s = series_of(ticker)
    if s.startswith("KX"):
        s = s[2:]
    for p in SPORT_PREFIXES:
        if s.startswith(p):
            s = s[len(p):]
            break
    return s.replace("PROT", "")


def has_prot_twin(sport: str, ticker: str) -> bool:
    return family_of(ticker) in PROT_FAMILIES.get(sport, set())


def _get(leg: dict, *names, default=None):
    for n in names:
        if n in leg and leg[n] is not None:
            return leg[n]
    return default


def leg_flags(leg: dict, same_game_rank: int = 0) -> list[str]:
    """E1-E9 flags exactly as stage 1 of README.md (legs450.jsonl field f)."""
    sport = str(_get(leg, "sport", default="")).lower()
    cls = _get(leg, "cls", default="")
    ticker = _get(leg, "tk", "ticker", "market_ticker", default="")
    ask = _get(leg, "a", "ask", "side_ask")
    twin = has_prot_twin(sport, ticker)
    f = []
    if sport == "ncaab":
        f.append("E1_ncaab")
    if cls == "STD_PROP_YES" and twin:
        f.append("E2_unprot_yes_twin")
    if cls == "STD_PROP_YES" and not twin:
        f.append("E3_yes_no_prot_series")
    if cls == "PROP_CEILING_NO":
        f.append("E4_player_no_ceiling")
    if ask is not None and ask < H5_MIN_ASK:
        f.append("E5_sub80")
    if cls == "PROT_FLOOR_YES" and ask is not None and ask < G1_PROT_MIN_ASK:
        f.append("E6_prot_sub96")
    if same_game_rank > 0:
        f.append("E7_same_game_extra")
    if ask is not None and ask >= W1_REQUOTE_ASK:
        f.append("E8_ask99")
    if ask is None:
        f.append("E9_no_ask")
    return f


def flag_ticket_legs(legs: list[dict]) -> list[dict]:
    """Group by ticket then game, rank by ask descending (stable), attach flags.

    Mirrors stage 1: group_by(.ticket)[] | group_by(.game)[] | sort_by(-ask).
    Output order follows jq group_by ordering (sorted keys)."""
    by_t = defaultdict(list)
    for leg in legs:
        by_t[_get(leg, "ticket", default="")].append(leg)
    out = []
    for t in sorted(by_t, key=lambda k: json.dumps(k)):
        by_g = defaultdict(list)
        for leg in by_t[t]:
            by_g[_get(leg, "game", "game_key")].append(leg)
        for g in sorted(by_g, key=lambda k: (k is not None, json.dumps(k))):
            grp = sorted(by_g[g], key=lambda l: -(_get(l, "a", "ask", "side_ask", default=0) or 0))
            for rank, leg in enumerate(grp):
                row = dict(leg)
                row.update(gr=rank, gn=len(grp), f=leg_flags(leg, rank))
                out.append(row)
    return out


def shadow_pool_row(leg: dict, game_counts: dict, generated_pt: str | None) -> dict:
    """cla450.combo_elig_shadow.v1 row for one prewarm-pool leg (quotes only)."""
    lt = leg.get("leg_type") or leg.get("kind") or ""
    sp = str(leg.get("sport", "")).lower()
    side = leg.get("side")
    ask = leg.get("side_ask")
    hard, soft = [], []
    if sp == "ncaab":
        hard.append("H1_NCAAB_BLOCK")
    if sp not in CORE_SPORTS:
        hard.append("H0_NON_CORE_SPORT")
    is_prop_floor = ("prop" in lt) or ("floor" in lt)
    if side == "yes" and is_prop_floor and leg.get("protected") is not True:
        hard.append("H2_YES_PROP_NOT_PROT")
    if sp == "nhl" and side == "yes" and is_prop_floor:
        hard.append("H3_NHL_NO_PROT_SERIES")
    if side == "no" and "ceiling" in lt:
        hard.append("H4_PLAYER_NO_CEILING")
    if ask is not None and ask < H5_MIN_ASK:
        hard.append("H5_SUB80")
    if lt == "prot_yes_floor" and ask is not None and ask < G1_PROT_MIN_ASK:
        soft.append("G1_PROT_SUB96")
    if lt == "spread_no" and ask is not None and ask < G2_ALTSPREAD_MIN_ASK:
        soft.append("G2_ALTSPREAD_NO_SUB90")
    if ask is not None and ask >= W1_REQUOTE_ASK:
        soft.append("W1_ASK99_REQUOTE")
    if game_counts.get(leg.get("game_key"), 1) > 1:
        soft.append("W2_SAME_GAME_POOL")
    if (leg.get("spread") or 0) > W3_WIDE:
        soft.append("W3_WIDE_QUOTE")
    if hard:
        shadow = "block"
    elif any(s.startswith("G") for s in soft):
        shadow = "shadow_demote"
    else:
        shadow = "eligible"
    return {
        "schema": "cla450.combo_elig_shadow.v1",
        "pool_generated_pt": generated_pt,
        "ticker": leg.get("ticker"), "side": side, "sport": sp, "leg_type": lt,
        "game": leg.get("game_key"), "protected": leg.get("protected") is True,
        "ask": ask, "bid": leg.get("side_bid"), "width": leg.get("spread"),
        "start_utc": leg.get("start_utc"), "sharp_p": leg.get("sharp_p"),
        "hard": hard, "soft": soft,
        "live_action": "block" if hard else "eligible",
        "shadow_action": shadow, "graded": False,
    }
    # NOTE: H0_NON_CORE_SPORT is an addition over the jq shadow program, which had no
    # non-core legs to see. Remove it when diffing against shadow_cla450_pool_20261228.jsonl
    # if a pool ever carries soccer/tennis/etc. (it should not reach the pool at all).


def ticket_lint(legs: list[dict], exposure: dict | None = None) -> dict:
    """Ticket-level shadow verdict (report section 7, rules T1-T4)."""
    flagged = flag_ticket_legs(legs)
    games = defaultdict(int)
    for r in flagged:
        games[r.get("game") or r.get("game_key")] += 1
    asks = [(_get(r, "a", "ask", "side_ask")) for r in flagged]
    priced = [a for a in asks if a is not None]
    posted = 1.0
    for a in priced:
        posted *= 1.0 / a
    exp_miss = sum(1.0 - a for a in priced) + 0.15 * (len(asks) - len(priced))
    hard = sorted({f for r in flagged for f in r["f"] if f in ("E1_ncaab", "E2_unprot_yes_twin", "E3_yes_no_prot_series", "E5_sub80")})
    gate = sorted({f for r in flagged for f in r["f"] if f == "E6_prot_sub96"})
    over_cap = []
    if exposure is not None:
        for r in flagged:
            key = f'{_get(r, "tk", "ticker")}|{_get(r, "sd", "side")}'
            if exposure.get(key, 0) >= MAX_TICKETS_PER_LEG:
                over_cap.append(key)
    return {
        "schema": "cla450.combo_elig_ticket.v1",
        "n_legs": len(flagged), "n_games": len(games),
        "same_game_extra": sum(1 for r in flagged if r["gr"] > 0),
        "max_legs_one_game": max(games.values()) if games else 0,
        "no_ask_legs": len(asks) - len(priced),
        "posted_mult_naive": round(posted, 4),
        "exp_miss_at_ask": round(exp_miss, 3),
        "hard_flags": hard, "gate_flags": gate, "over_exposure_cap": over_cap,
        "T1_audit_block": (len(asks) - len(priced)) > 0,
        "T2_shadow_verdict": "block" if hard else ("shadow_demote" if gate or over_cap else "pass"),
    }


def _selftest() -> None:
    legs = [
        {"ticket": "T", "game": "G1", "tk": "KXNBAREBPROT-26DEC21CHIMIA-X-8", "sd": "yes", "a": 0.92, "sport": "nba", "cls": "PROT_FLOOR_YES"},
        {"ticket": "T", "game": "G1", "tk": "KXNBAPTS-26DEC21CHIMIA-Y-20", "sd": "yes", "a": 0.95, "sport": "nba", "cls": "STD_PROP_YES"},
        {"ticket": "T", "game": "G2", "tk": "KXNHLPTS-26DEC21NYICOL-Z-1", "sd": "yes", "a": 0.85, "sport": "nhl", "cls": "STD_PROP_YES"},
        {"ticket": "T", "game": "G3", "tk": "KXNCAAMBTOTAL-26DEC21AB-140", "sd": "yes", "a": 0.79, "sport": "ncaab", "cls": "TOTAL_FLOOR_YES"},
        {"ticket": "T", "game": "G4", "tk": "KXNHLTOTAL-26DEC21PITCAR-9", "sd": "no", "a": 0.99, "sport": "nhl", "cls": "TAIL_TOTAL_NO"},
        {"ticket": "T", "game": "G5", "tk": "KXNBAAST-26DEC21DENLAC-W-4", "sd": "no", "a": None, "sport": "nba", "cls": "PROP_CEILING_NO"},
    ]
    rows = {r["tk"]: r for r in flag_ticket_legs(legs)}
    assert rows["KXNBAPTS-26DEC21CHIMIA-Y-20"]["f"] == ["E2_unprot_yes_twin"], rows
    assert rows["KXNBAREBPROT-26DEC21CHIMIA-X-8"]["f"] == ["E6_prot_sub96", "E7_same_game_extra"]
    assert rows["KXNHLPTS-26DEC21NYICOL-Z-1"]["f"] == ["E3_yes_no_prot_series"]
    assert rows["KXNCAAMBTOTAL-26DEC21AB-140"]["f"] == ["E1_ncaab", "E5_sub80"]
    assert rows["KXNHLTOTAL-26DEC21PITCAR-9"]["f"] == ["E8_ask99"]
    assert rows["KXNBAAST-26DEC21DENLAC-W-4"]["f"] == ["E4_player_no_ceiling", "E9_no_ask"]
    assert family_of("KXNFLRSHYDSPROT-26DEC26WASMIN-X-50") == "RSHYDS"
    assert family_of("KXNCAAMBSPREAD-26DEC09UNHMARQ-MARQ50") == "SPREAD"
    t = ticket_lint(legs, exposure={"KXNHLTOTAL-26DEC21PITCAR-9|no": 3})
    assert t["T2_shadow_verdict"] == "block" and t["T1_audit_block"] and t["same_game_extra"] == 1
    assert t["over_exposure_cap"] == ["KXNHLTOTAL-26DEC21PITCAR-9|no"]
    pool_leg = {"ticker": "KXNBAPTSPROT-26DEC28NOPTOR-A-10", "side": "yes", "sport": "NBA", "leg_type": "prot_yes_floor",
                "protected": True, "side_ask": 0.93, "side_bid": 0.90, "spread": 0.03, "game_key": "26DEC28NOPTOR"}
    r = shadow_pool_row(pool_leg, {"26DEC28NOPTOR": 2}, "2026-12-27T22:38:07-08:00")
    assert r["live_action"] == "eligible" and r["shadow_action"] == "shadow_demote"
    assert r["soft"] == ["G1_PROT_SUB96", "W2_SAME_GAME_POOL"]
    print("selftest ok")


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        _selftest()
        return 0
    if len(argv) >= 3 and argv[1] == "flags":
        with open(argv[2]) as fh:
            legs = [json.loads(line) for line in fh if line.strip()]
        for row in flag_ticket_legs(legs):
            print(json.dumps(row, separators=(",", ":")))
        return 0
    if len(argv) >= 3 and argv[1] == "pool":
        with open(argv[2]) as fh:
            pool = json.load(fh)
        legs = pool["legs"] if isinstance(pool, dict) else pool
        counts = defaultdict(int)
        for leg in legs:
            counts[leg.get("game_key")] += 1
        gen = pool.get("generated_pt") if isinstance(pool, dict) else None
        for leg in legs:
            print(json.dumps(shadow_pool_row(leg, counts, gen), separators=(",", ":")))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

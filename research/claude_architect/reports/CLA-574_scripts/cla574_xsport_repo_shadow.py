#!/usr/bin/env python3
"""CLA-574 cross-sport repo-idea shadow writer (UNEXECUTED prototype, stdlib only).

Research/shadow only. Reads a candidate leg pool JSON, writes one shadow row per leg
and one per ticket. It never changes a leg's admission, rank or stake, never touches
Kalshi, never opens a database.

Leg probability everywhere is the tight-quote Kalshi mid. The only new field with
any evidence is the tail-total NO shadow lead F574-1 (NBA/NHL/NFL, mid 0.80-0.97).
"""
import argparse
import json
import math
import sys

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}
TT_NO_LEAD_SPORTS = {"nba", "nhl", "nfl"}   # NCAAB ran the opposite sign (-9.3 pp)
TT_NO_MID_LO, TT_NO_MID_HI = 0.80, 0.97
MAX_WIDTH_C = 5
# Walk-forward half-shift shown for display only; re-estimated nightly from graded,
# un-sealed dates. Value at Dec 26 (pooled NBA/NHL/NFL, 115 legs): delta = +0.080.
DEFAULT_DELTA = 0.080
SELECTION_REASONS_BANNED = (
    "model_minus_ask", "isotonic_ev", "kelly", "category_record", "auto_block",
    "elo_form", "hot_streak", "consensus_top3", "dropping_odds",
)


def leg_row(leg, slate_date, delta=DEFAULT_DELTA):
    sport = str(leg.get("sport", "")).lower()
    cls = leg.get("cls", "")
    ask = leg.get("ask")
    bid = leg.get("bid")
    mid = leg.get("mid")
    if mid is None and ask is not None and bid is not None:
        mid = (ask + bid) / 2.0
    width_c = None if (ask is None or bid is None) else round((ask - bid) * 100)
    pe = leg.get("p_engine")
    cpt = leg.get("cal_p")
    if cpt is not None and ask is not None and abs(cpt - ask) < 1e-9:
        cpt = None  # builder copied the ask into cal_p (CLA-463 trap)
    flags = []
    if sport not in CORE6:
        flags.append("NON_CORE_SPORT")
    if sport in LIVE_EXCLUDED:
        flags.append("LIVE_EXCLUDED_SPORT")
    ticker = leg.get("ticker", "")
    is_prop_yes = leg.get("side", "yes") == "yes" and cls in ("STD_PROP_YES", "PROT_FLOOR_YES")
    if is_prop_yes and "PROT" not in ticker.split("-")[0]:
        flags.append("YES_PROP_WITHOUT_PROT")
    if cls == "PROT_FLOOR_YES" and ask is not None and ask < 0.96:
        flags.append("PROT_YES_BELOW_96C")
    if width_c is not None and width_c > MAX_WIDTH_C:
        flags.append("WIDE_QUOTE")
    tt_lead = (
        cls == "TAIL_TOTAL_NO" and sport in TT_NO_LEAD_SPORTS and mid is not None
        and TT_NO_MID_LO <= mid <= TT_NO_MID_HI
        and (width_c is None or width_c <= MAX_WIDTH_C)
    )
    if cls == "TAIL_TOTAL_NO" and sport == "ncaab":
        flags.append("TT_NO_NCAAB_OPPOSITE_SIGN")
    disagree_c = None if (pe is None or cpt is None) else round(abs(pe - cpt) * 100, 1)
    band = None
    if disagree_c is not None:
        band = "ZEN" if disagree_c < 2 else ("DRAMA" if disagree_c < 6 else "MELTDOWN")
    return {
        "schema": "cla574_xsport_repo_leg.v1",
        "slate_date": slate_date, "ticker": ticker, "side": leg.get("side", "yes"),
        "sport": sport, "cls": cls, "series": ticker.split("-")[0], "game": leg.get("game"),
        "ask": ask, "bid": bid, "mid": mid, "width_c": width_c,
        "leg_p": mid,
        "tt_no_lead_f574_1": bool(tt_lead),
        "tt_no_shift_display": (min(0.99, mid + delta / 2.0) if tt_lead else None),
        "model_disagree_c": disagree_c, "model_disagree_band": band,
        "flags": flags,
    }


def ticket_row(rows, label, stake_usd, reasons):
    lint = []
    for r in reasons:
        if any(b in r for b in SELECTION_REASONS_BANNED):
            lint.append("REPO_RECIPE_IN_SELECTION:" + r)
    for r in rows:
        for f in r["flags"]:
            if f in ("NON_CORE_SPORT", "YES_PROP_WITHOUT_PROT", "PROT_YES_BELOW_96C", "LIVE_EXCLUDED_SPORT"):
                lint.append(f + ":" + r["ticker"])
    mids = [r["mid"] for r in rows if r["mid"]]
    p_win_mid = math.prod(mids) if len(mids) == len(rows) else None
    players = {}
    for r in rows:
        key = r["ticker"].rsplit("-", 1)[0]
        players[key] = players.get(key, 0) + 1
    return {
        "schema": "cla574_xsport_repo_ticket.v1",
        "label": label, "stake_usd": stake_usd, "n_legs": len(rows),
        "sports": sorted({r["sport"] for r in rows}),
        "p_win_mid": p_win_mid,
        "n_tt_no_lead": sum(r["tt_no_lead_f574_1"] for r in rows),
        "max_legs_same_market_stem": max(players.values()) if players else 0,
        "lint": lint, "lint_pass": not lint,
    }


def selftest():
    pool = [
        {"ticker": "KXNBATOTAL-26DEC30AAABBB-250", "side": "no", "sport": "nba",
         "cls": "TAIL_TOTAL_NO", "ask": 0.87, "bid": 0.85, "game": "g1", "p_engine": 0.86},
        {"ticker": "KXNCAAMBTOTAL-26DEC30CCCDDD-170", "side": "no", "sport": "ncaab",
         "cls": "TAIL_TOTAL_NO", "ask": 0.88, "bid": 0.86, "game": "g2"},
        {"ticker": "KXNBAPTS-26DEC30AAABBB-PLAYER1-10", "side": "yes", "sport": "nba",
         "cls": "STD_PROP_YES", "ask": 0.93, "bid": 0.91, "game": "g1"},
        {"ticker": "KXNBAPTSPROT-26DEC30AAABBB-PLAYER2-10", "side": "yes", "sport": "nba",
         "cls": "PROT_FLOOR_YES", "ask": 0.97, "bid": 0.95, "game": "g1"},
    ]
    rows = [leg_row(l, "2026-12-30") for l in pool]
    assert rows[0]["tt_no_lead_f574_1"] and abs(rows[0]["leg_p"] - 0.86) < 1e-9
    assert not rows[1]["tt_no_lead_f574_1"] and "TT_NO_NCAAB_OPPOSITE_SIGN" in rows[1]["flags"]
    assert "YES_PROP_WITHOUT_PROT" in rows[2]["flags"]
    assert "PROT_YES_BELOW_96C" not in rows[3]["flags"]
    t = ticket_row(rows, "SELFTEST", 2.50, ["rank_by_mid", "consensus_top3"])
    assert not t["lint_pass"] and t["n_tt_no_lead"] == 1
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs")
    ap.add_argument("--slate")
    ap.add_argument("--label", default="SHADOW")
    ap.add_argument("--stake-usd", type=float, default=0.0)
    ap.add_argument("--reason", action="append", default=[])
    ap.add_argument("--delta", type=float, default=DEFAULT_DELTA)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    with open(a.legs) as fh:
        pool = json.load(fh)
    legs = pool["legs"] if isinstance(pool, dict) else pool
    rows = [leg_row(l, a.slate, a.delta) for l in legs if isinstance(l, dict)]
    out = sys.stdout if not a.out else open(a.out, "w")
    for r in rows:
        out.write(json.dumps(r) + "\n")
    out.write(json.dumps(ticket_row(rows, a.label, a.stake_usd, a.reason)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""CLA-195 shadow fields for the reverse-engineered top-trader rules.

NOT EXECUTED in the authoring run (Python is refused in the parallel runner).
First test before any use: `selftest` must reproduce the report's section 4.5
pooled row from CLA-119_scripts/kal_tot2.jsonl: 105 legs with book >= ask,
103 hits, mean ask 0.942; 685 legs with book < ask, 650 hits, mean ask 0.969.

Shadow only: every row carries decision_effect == "none". Reads JSONL files,
never a database. Writes nothing unless --out is given.
"""
import argparse
import json
from bisect import bisect_left, bisect_right

EDGE_PP = 3.0        # buy / disagree threshold, percentage points
TAIL_PTS = 25.0      # NCAAB tail-total distance from the book total


def band(ask):
    for hi, name in ((0.30, "lt30"), (0.50, "30-50"), (0.70, "50-70"),
                     (0.90, "70-90"), (0.95, "90-95")):
        if ask < hi:
            return name
    return "95+"


def moneyline_fair(home_novig, team_is_home):
    return home_novig if team_is_home else 1.0 - home_novig


def spread_fair(resid_sorted, thr, home_spread_close, team_is_home):
    """P(team wins by more than thr).

    resid_sorted: sorted (home margin + closing home spread) from games strictly
    before the slate date. home_spread_close is negative when home is favoured.
    """
    n = len(resid_sorted)
    if team_is_home:
        return 1.0 - bisect_right(resid_sorted, thr + home_spread_close) / n
    return bisect_left(resid_sorted, home_spread_close - thr) / n


def tt_fields(leg, book_fair=None, book_ts=None, model_p=None):
    """leg: dict with ask, bid (may be None), side, quote_ts (epoch s), dist_pts."""
    ask, bid = leg["ask"], leg.get("bid")
    out = {
        "tt_band": band(ask),
        "tt_side_no": int(leg["side"] == "no"),
        "tt_mid": None if bid is None else (ask + bid) / 2.0,
        "tt_width": None if bid is None else ask - bid,
        "tt_book_fair": None, "tt_book_age_min": None, "tt_edge_pp": None,
        "tt_edge_buy": None, "tt_book_agree": None, "tt_book_disagree": None,
        "tt_conviction_pp": None if model_p is None else 100.0 * (model_p - ask),
        "tt_tail25": int(abs(leg.get("dist_pts") or 0.0) >= TAIL_PTS),
        "decision_effect": "none",
    }
    if book_fair is not None and book_ts is not None:
        age = (leg["quote_ts"] - book_ts) / 60.0
        if age >= 0:  # never use a book line newer than the Kalshi quote
            edge = 100.0 * (book_fair - ask)
            out.update(tt_book_fair=book_fair, tt_book_age_min=age, tt_edge_pp=edge,
                       tt_edge_buy=int(edge >= EDGE_PP), tt_book_agree=int(edge >= 0.0),
                       tt_book_disagree=int(edge <= -EDGE_PP))
    return out


def score(rows, flag, value=1, ref="ask"):
    """Hit minus reference for rows where row[flag] == value; game-clustered SE."""
    sel = [r for r in rows if r.get(flag) == value and r.get("result") in (0, 1)]
    if not sel:
        return None
    mu = sum(r["result"] - r[ref] for r in sel) / len(sel)
    by_game = {}
    for r in sel:
        by_game[r["game_id"]] = by_game.get(r["game_id"], 0.0) + (r["result"] - r[ref] - mu)
    g = len(by_game)
    se = ((sum(v * v for v in by_game.values()) * g / max(g - 1, 1)) ** 0.5) / len(sel)
    return {"n": len(sel), "games": g, "hits": sum(r["result"] for r in sel),
            "ref_mean": sum(r[ref] for r in sel) / len(sel),
            "diff_pp": 100.0 * mu, "se_pp": 100.0 * se}


def selftest(path):
    """Reproduce report section 4.5 from CLA-119_scripts/kal_tot2.jsonl.

    That file's ptab uses the DraftKings close, which is later than the Kalshi
    quote, so the age guard is bypassed here on purpose (book_ts = quote_ts).
    """
    rows = []
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if None in (r.get("ptab"), r.get("la"), r.get("lm"), r.get("hit")):
                continue
            if abs(r["off"]) < TAIL_PTS:
                continue
            f = tt_fields({"ask": r["la"], "bid": 2 * r["lm"] - r["la"], "side": r["sd"],
                           "quote_ts": 0, "dist_pts": r["off"]},
                          book_fair=r["ptab"], book_ts=0)
            f.update(result=r["hit"], ask=r["la"], game_id=r["gid"])
            rows.append(f)
    return {"book_ge_ask": score(rows, "tt_book_agree", 1),
            "book_lt_ask": score(rows, "tt_book_agree", 0)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", help="path to CLA-119_scripts/kal_tot2.jsonl")
    args = ap.parse_args()
    if args.selftest:
        print(json.dumps(selftest(args.selftest), indent=1))

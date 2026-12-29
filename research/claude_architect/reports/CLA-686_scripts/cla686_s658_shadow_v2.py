#!/usr/bin/env python3
"""CLA-686 shadow scorer v2 for the CLA-658 sharp/live gate (research only).

NEVER EXECUTED: python3 needed approval in the CLA-686 runner. Every number in the
CLA-686 report came from inline jq (see README.md). First job for anyone with
Python: `python3 cla686_s658_shadow_v2.py --selftest` (expects "selftest ok"), then
`--replay s1_rows.jsonl` must reproduce README check values PD/PF.

Reads JSONL only. Opens no database, makes no network call, places nothing, and
never writes outside the --out path.

Changes from CLA-658 cla658_sharp_live_gate.py (see desk_check_cla658_prototype.md):
  D1  one-sided calibration: delta applied to logit(raw implied Over), not raw/1.07
  D2  G-MOVE measured from the book at the last Kalshi quote change, own market only
      (CLA-686 PG: a game-total move against an NBA prop is not a trigger)
  D3  G-STEAM re-screens on the new mid and blocks only if it fails the floor
  D4-7,13  every missing input -> NOT_EVALUATED, never PASS
  D8  book freshness from per-book last_update (bk_age_s), not fetch time
  D9  news events bounded above by the evaluation time
  D14 *PROT YES admission floor 0.96 on the protected ask
  D15 NCAAB never ranked for live tickets
  S658-1 is evaluated at placement (t_x) only and stays rank-only (CLA-686 verdict)
"""
import json
import math
import sys

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
DELTA = {"yes": -0.26979397892409906, "no": -0.4889908446575646}  # CLA-285, fit Dec 15-20
K_S658 = 0.6178          # CLA-658 W1 fit; shadow only
PROT_FLOOR = 0.96
STEAM_C = 0.02
MOVE_PP = 0.02
GAP_PP = 0.03
AGE_S = 5400
SYNC_S = 300
NEWS_KINDS = {"OUT", "DOUBTFUL", "GTD_NEW"}
NEWS_SETTLE_S = 1200


def clip(p, lo=0.001, hi=0.999):
    return min(hi, max(lo, p))


def logit(p):
    p = clip(p)
    return math.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def one_sided_book(raw_over, side):
    """Calibrated our-side probability from a median raw implied alt Over (0<p<1)."""
    if raw_over is None or not (0.0 < raw_over < 1.0):
        return None
    p_over = sigmoid(logit(raw_over) + DELTA[side])          # D1
    return p_over if side == "yes" else 1.0 - p_over


def mid(q):
    if not q or q.get("ask") is None or q.get("bid") is None:
        return None
    return (q["ask"] + q["bid"]) / 2.0


def evaluate(leg, t_x, floor):
    """Return (verdict, gate, not_evaluated, features) at submit time t_x (epoch s)."""
    ne = []
    sport = leg.get("sport")
    if sport not in CORE:
        return "REJECT", "SPORT", ne, {}
    sub = leg.get("submit")                                   # fresh re-quote at t_x
    scr = leg.get("screen")
    if not sub or mid(sub) is None:
        return "BLOCK", "NO-QUOTE", ne, {}                     # D5
    f = {"k_mid": mid(sub), "k_ask": sub["ask"], "k_w": sub["ask"] - sub["bid"]}
    f["k_age_s"] = t_x - sub["last_change_ts"] if sub.get("last_change_ts") is not None else None
    f["k_move"] = (f["k_mid"] - mid(scr)) if scr and mid(scr) is not None else None
    st = leg.get("game_status")                               # normalised: pre/live/final
    if st is None:
        ne.append("G-INPLAY")
    if st in ("live", "final") or (leg.get("start_ts") is not None and t_x >= leg["start_ts"] - 60):
        return "BLOCK", "G-INPLAY", ne, f
    if leg.get("leg_class") == "prot_yes" and f["k_ask"] < PROT_FLOOR:   # D14
        return "BLOCK", "PROT-96", ne, f
    if f["k_w"] > 0.05:
        return "REQUOTE", "G-WIDTH", ne, f
    if f["k_age_s"] is None:
        ne.append("G-AGE")
    # D17: quote age is null once width <= 5c (CLA-637), and wider books already
    # returned G-WIDTH above, so an old but tight quote is logged, not re-quoted.
    f["age_flag"] = f["k_age_s"] is not None and f["k_age_s"] > AGE_S
    if f["k_move"] is None:
        ne.append("G-STEAM")                                  # D4
    if f["k_mid"] < floor:
        return "BLOCK", "FLOOR", ne, f                        # D3: re-screen on new mid
    bk = leg.get("book_own_market") or {}                     # D2: own market only
    b_now, b_ref = bk.get("p_now"), bk.get("p_at_last_k_change")
    age = bk.get("age_s")                                     # from per-book last_update, D8
    if b_now is None or b_ref is None or age is None or age > SYNC_S:
        ne.append("G-MOVE")
    else:
        f["bk_move"] = b_now - b_ref
        if f["bk_move"] <= -MOVE_PP:
            return "REQUOTE", "G-MOVE", ne, f
    news = leg.get("news")
    if news is None:
        ne.append("G-NEWS")
    else:
        ev = [e for e in news if e.get("kind") in NEWS_KINDS and e.get("ts") is not None
              and e["ts"] <= t_x and e["ts"] >= t_x - 6 * 3600]          # D9, D11
        if ev:
            last_news = max(e["ts"] for e in ev)
            if sub.get("last_change_ts") is None or sub["last_change_ts"] < last_news + NEWS_SETTLE_S:
                return "HOLD", "G-NEWS", ne, f                # D10 release rule
    if sport == "nhl" and leg.get("goalie_sensitive") is not False:
        g = leg.get("nhl") or {}
        if g.get("goalie_confirmed") is None:
            ne.append("G-GOALIE")                             # D13
        elif not g["goalie_confirmed"] and (g.get("p1_start") is None or g["p1_start"] < 0.60):
            return "HOLD", "G-GOALIE", ne, f
    return ("PASS_WITH_NE" if ne else "PASS"), "PASS", ne, f


def s658_flag(leg, f):
    """CLA-686: rank-only. Needs a one-sided book whose own last_update is <= 300 s old at t_x."""
    if leg.get("sport") != "nba" or not leg.get("is_prop"):
        return False, None, None
    bk = leg.get("book_one_sided") or {}
    if bk.get("age_s") is None or bk["age_s"] > SYNC_S:
        return False, None, None
    pb = one_sided_book(bk.get("raw_over_median"), leg["side"])
    if pb is None:
        return False, None, None
    gap = pb - f["k_mid"]
    return gap >= GAP_PP, pb, gap


def shadow_row(leg, t_x, floor):
    verdict, gate, ne, f = evaluate(leg, t_x, floor)
    flag, pb, gap = (False, None, None)
    if f:
        flag, pb, gap = s658_flag(leg, f)
    k_mid = f.get("k_mid")
    return {
        "schema": "cla686.s658_shadow.v2", "eval_ts": t_x, "slate_date": leg.get("slate_date"),
        "sport": leg.get("sport"), "ticker": leg.get("ticker"), "side": leg.get("side"),
        "leg_class": leg.get("leg_class"), "verdict": verdict, "gate": gate, "not_evaluated": ne,
        "k_mid": k_mid, "k_ask": f.get("k_ask"), "k_w": f.get("k_w"), "k_age_s": f.get("k_age_s"),
        "k_move": f.get("k_move"), "bk_move": f.get("bk_move"), "bk_p": pb, "gap": gap,
        "p_leg": k_mid,                                         # never shifted
        "s658_flag": flag,
        "p_shadow": sigmoid(logit(k_mid) + K_S658) if flag else None,
        "rank_eligible": verdict == "PASS" and leg.get("sport") != "ncaab",   # D6, D15
        "outcome": None,
    }


def rank(rows):
    ok = [r for r in rows if r["rank_eligible"]]
    return sorted(ok, key=lambda r: (-math.floor(r["p_leg"] * 20 + 1e-9), not r["s658_flag"], -r["p_leg"]))


def replay(path):
    """Brier of mid vs fixed-k shadow on CLA-686 s1_rows (window W2, lag 0-180, mid >= 0.85)."""
    n = bm = bs = 0.0
    for line in open(path):
        r = json.loads(line)
        if r.get("src") == "plc" or r["w"] != "W2" or not (0 <= r["lag"] <= 180) or r["m"] < 0.85:
            continue
        ps = sigmoid(logit(r["m"]) + K_S658) if r["gap"] >= GAP_PP else r["m"]
        n += 1
        bm += (r["m"] - r["y"]) ** 2
        bs += (ps - r["y"]) ** 2
    return {"n": int(n), "brier_mid": bm / n, "brier_shadow": bs / n}   # expect 1396, 0.0845, 0.0840


def selftest():
    assert abs(one_sided_book(0.963, "yes") - sigmoid(logit(0.963) - 0.26979397892409906)) < 1e-12
    assert abs(one_sided_book(0.963, "yes") - 0.9524) < 0.001        # not 0.873 (CLA-658 D1)
    leg = {"sport": "nba", "is_prop": True, "side": "yes", "leg_class": "std_yes",
           "submit": {"ask": 0.89, "bid": 0.87, "last_change_ts": 1000},
           "screen": {"ask": 0.89, "bid": 0.87}, "game_status": "pre", "start_ts": 99999,
           "news": [], "book_own_market": {"p_now": 0.95, "p_at_last_k_change": 0.95, "age_s": 60},
           "book_one_sided": {"raw_over_median": 0.97, "age_s": 60}}
    row = shadow_row(leg, 2000, 0.85)
    assert row["verdict"] == "PASS" and row["s658_flag"] and abs(row["p_leg"] - 0.88) < 1e-9
    leg["leg_class"] = "prot_yes"
    assert shadow_row(leg, 2000, 0.85)["gate"] == "PROT-96"
    leg["leg_class"] = "std_yes"
    leg["book_own_market"] = {"p_now": 0.92, "p_at_last_k_change": 0.95, "age_s": 60}
    assert shadow_row(leg, 2000, 0.85)["gate"] == "G-MOVE"
    del leg["news"]
    leg["book_own_market"] = None
    r2 = shadow_row(leg, 2000, 0.85)
    assert r2["verdict"] == "PASS_WITH_NE" and not r2["rank_eligible"]
    leg["sport"] = "soccer"
    assert shadow_row(leg, 2000, 0.85)["verdict"] == "REJECT"
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--replay" in sys.argv:
        print(json.dumps(replay(sys.argv[sys.argv.index("--replay") + 1])))
    else:
        print(__doc__)

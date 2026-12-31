#!/usr/bin/env python3
"""CLA-944 shadow layer for the GB-145 "Practical rule from the experiments" (pass 4).

Research prototype. NOT EXECUTED in the CLA-944 runner (python3 needs approval there);
the numbers in the report came from inline jq. Run `python3 -I cla944_rule_shadow.py`
to execute the self-test before relying on it.

What it does, per candidate ticket, before any quote request:
  1. counts structure: games G, same-game different-entity extras SGD, same-entity extras SE
  2. forecasts survival as the product of leg mids (never the ask product, never an offset)
  3. forecasts the fill multiple with the frozen two-term model A
  4. attaches rule labels (labels only; no probability is ever shifted)
After the fill it scores the forecast; after settlement it scores survival.

It reads no database, sends no order or RFQ, and edits nothing. Input is a list of leg
dicts: {"ticker", "side", "ask", "bid", "player" (optional)}.
"""
import json
import math
import sys

SCHEMA = "cla944.rule_wf_shadow.v1"

# Frozen 2026-12-30 from 131 pregame fills, Dec 23-29 (a3/a5 outputs). Do not refit in place.
B_LEG = -0.0014          # log maker ratio per leg
B_HINGE = -0.5474        # per log-unit of posted multiple above the knot
HINGE_KNOT = 250.0       # posted multiple (1 / product of asks)
# Model H (stacking interaction, a6 output): ln(posted) * ln(legs per game) plus the hinge.
B_STACK = -0.0219
B_STACK_HINGE = -0.4847
FEE = 0.07               # inferred from fills in CLA-884, not checked against Kalshi terms
BAND_LO, BAND_HI = 0.85, 0.97
MAX_WIDTH = 0.05
PROT_FLOOR_90 = 0.96     # a *PROT YES leg counts as a 90%+ leg only at this ask or higher
LONGSHOT = 1000.0        # posted multiple above which no structure was paid in full


def series(ticker):
    return ticker.split("-")[0]


def game(ticker):
    return ticker.split("-")[1]


def is_player_prop(leg):
    return bool(leg.get("player"))


def entity(leg):
    """Same player, or same line series, inside one game."""
    return leg.get("player") or series(leg["ticker"])


def mid(leg):
    b = leg.get("bid")
    if b is None or b <= 0 or leg.get("ask") is None:
        return None
    return (leg["ask"] + b) / 2.0


def structure(legs):
    n = len(legs)
    g = len({game(x["ticker"]) for x in legs})
    e = len({(game(x["ticker"]), entity(x)) for x in legs})
    return {"n": n, "G": g, "SGD": e - g, "SE": n - e, "X": n - g}


def fill_multiple(p):
    """Buyer multiple for combo price p, fee included."""
    return 1.0 / (p * (1.0 + FEE * (1.0 - p)))


def price_from_multiple(fm):
    return (1.07 - math.sqrt(1.07 ** 2 - 0.28 / fm)) / 0.14


def fill_forecast(legs):
    ask_prod = 1.0
    for x in legs:
        ask_prod *= x["ask"]
    posted = 1.0 / ask_prod
    hinge = max(0.0, math.log(posted / HINGE_KNOT))
    lmk_hat = B_LEG * len(legs) + B_HINGE * hinge
    games = len({game(x["ticker"]) for x in legs})
    lmk_hat_stack = (B_STACK * math.log(posted) * math.log(len(legs) / games)
                     + B_STACK_HINGE * hinge)
    p_hat = min(0.9999, ask_prod / math.exp(lmk_hat))
    return {"ask_prod": ask_prod, "posted": posted, "lmk_hat": lmk_hat,
            "lmk_hat_stack": lmk_hat_stack,
            "p_hat": p_hat, "fill_mult_hat": fill_multiple(p_hat),
            "eff_hat": fill_multiple(p_hat) * ask_prod}


def survival_forecast(legs):
    mids = [mid(x) for x in legs]
    if any(m is None for m in mids):
        return None
    out = 1.0
    for m in mids:
        out *= m
    return out


def leg_labels(leg):
    lab = []
    m = mid(leg)
    s = series(leg["ticker"])
    if m is None:
        lab.append("NO_MID")
    else:
        if m < BAND_LO:
            lab.append("BELOW_BAND")
        if m > BAND_HI:
            lab.append("PADDING")
        if leg["ask"] - leg["bid"] > MAX_WIDTH + 1e-9:
            lab.append("WIDE")
    if is_player_prop(leg) and leg.get("side", "yes") == "yes":
        if not s.endswith("PROT"):
            lab.append("YES_PROP_NOT_PROT")          # standing rule, hard
        elif leg["ask"] < PROT_FLOOR_90:
            lab.append("PROT_YES_UNDER_96")          # do not count as a 90%+ leg
    if s.startswith("KXNCAAMB") or s.startswith("KXNCAAWB"):
        lab.append("NCAAB_LEG")                      # standing rule: not on live tickets
    return lab


def shadow_row(ticket_id, slate_date, legs, ts=None):
    st = structure(legs)
    ff = fill_forecast(legs)
    labs = [leg_labels(x) for x in legs]
    flat = sorted({l for ls in labs for l in ls})
    ticket_labels = list(flat)
    if st["SE"] > 0:
        ticket_labels.append("SAME_ENTITY_EXTRAS")
    if ff["posted"] > LONGSHOT:
        ticket_labels.append("LONGSHOT_ZONE")
    hard = [l for l in ticket_labels if l in ("YES_PROP_NOT_PROT", "NCAAB_LEG")]
    return {"schema": SCHEMA, "ticket_id": ticket_id, "slate_date": slate_date, "ts": ts,
            **st, "posted": ff["posted"], "ask_prod": ff["ask_prod"],
            "mid_prod": survival_forecast(legs), "lmk_hat": ff["lmk_hat"],
            "lmk_hat_stack": ff["lmk_hat_stack"],
            "fill_mult_hat": ff["fill_mult_hat"], "eff_hat": ff["eff_hat"],
            "labels": ticket_labels, "hard_block": hard,
            "one_per_game": st["X"] == 0,
            "fill_mult": None, "lmk": None, "lmk_resid": None, "survived": None}


def score_fill(row, stake, payout):
    fm = payout / stake
    p = price_from_multiple(fm)
    row = dict(row)
    row["fill_mult"] = fm
    row["lmk"] = math.log(row["ask_prod"] / p)
    row["lmk_resid"] = row["lmk"] - row["lmk_hat"]
    return row


def _self_test():
    legs = [
        {"ticker": "KXNBAREBPROT-27JAN05AAABBB-AAAPLAYER1-4", "side": "yes", "ask": 0.97, "bid": 0.95, "player": "P1"},
        {"ticker": "KXNBAPTSPROT-27JAN05AAABBB-AAAPLAYER1-10", "side": "yes", "ask": 0.93, "bid": 0.91, "player": "P1"},
        {"ticker": "KXNBAAST-27JAN05AAABBB-BBBPLAYER2-8", "side": "no", "ask": 0.92, "bid": 0.90, "player": "P2"},
        {"ticker": "KXNHLTOTAL-27JAN05CCCDDD-9", "side": "no", "ask": 0.94, "bid": 0.92},
    ]
    st = structure(legs)
    assert st == {"n": 4, "G": 2, "SGD": 1, "SE": 1, "X": 2}, st
    row = shadow_row("T1", "2027-01-05", legs)
    assert "PROT_YES_UNDER_96" in row["labels"] and "SAME_ENTITY_EXTRAS" in row["labels"]
    assert row["hard_block"] == [] and row["one_per_game"] is False
    assert abs(row["mid_prod"] - 0.96 * 0.92 * 0.91 * 0.93) < 1e-12
    # below the knot the hinge is zero, so the forecast is the leg term only
    assert abs(row["lmk_hat"] - 4 * B_LEG) < 1e-12
    # stack forecast: 4 legs over 2 games, no hinge
    assert abs(row["lmk_hat_stack"] - B_STACK * math.log(row["posted"]) * math.log(2.0)) < 1e-12
    # fee formula round trip
    for p in (0.5, 0.01, 0.0019):
        assert abs(price_from_multiple(fill_multiple(p)) - p) < 1e-9
    # Dec 29 one-per-game ticket, 48 legs, posted 99.026x, filled 126.355x (report section 4)
    ap = 1.0 / 99.026
    lmk = math.log(ap / price_from_multiple(126.355))
    assert abs(lmk - 0.311) < 0.005, lmk
    # long-shot hinge: posted 38,301x and 73 legs forecasts a fill far under the posted multiple
    hinge = math.log(38301.22 / HINGE_KNOT)
    lmk_hat = B_LEG * 73 + B_HINGE * hinge
    assert -3.0 < lmk_hat < -2.7, lmk_hat
    bad = shadow_row("T2", "2027-01-05", [
        {"ticker": "KXNBAPTS-27JAN05AAABBB-AAAPLAYER1-10", "side": "yes", "ask": 0.93, "bid": 0.91, "player": "P1"},
        {"ticker": "KXNCAAMBTOTAL-27JAN05EEEFFF-150", "side": "no", "ask": 0.92, "bid": 0.90}])
    assert set(bad["hard_block"]) == {"YES_PROP_NOT_PROT", "NCAAB_LEG"}
    print("PASS")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _self_test()
    else:
        for line in open(sys.argv[1]):
            t = json.loads(line)
            print(json.dumps(shadow_row(t["ticket_id"], t["slate_date"], t["legs"], t.get("ts"))))

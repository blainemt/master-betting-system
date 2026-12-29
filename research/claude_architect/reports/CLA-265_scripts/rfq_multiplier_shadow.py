#!/usr/bin/env python3
"""CLA-265 prototype: RFQ multiplier shadow feed (GB-145 section 3).

NEVER EXECUTED: python3 is refused in the worker session that wrote this.
It is a port of the jq stages in this folder (stage_a_rfq_replay.jq,
stage_c_leg_shadow.jq, stage_d_ticket_shadow.jq), which did run. Before
anything imports it:

    python3 -I rfq_multiplier_shadow.py selftest
    python3 -I -m unittest test_rfq_multiplier_shadow -v

Research only. Reads JSON files; opens no database, sends no RFQ, places
no order. Standard library only.
"""
import json
import math
import os
import sys

CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
# Frozen through 2026-12-26 (stage_b_curve_wf.json, key "final"); r1 uses the product rule.
CURVE = {"r1": (-0.002, 1.0), "r2": (-0.0029, 0.938), "r3": (2.0262, 0.571), "r4": (5.113, 0.18)}
FEE = 0.07
WIDE = 0.0505          # width above 5c
EMPTY_BID = 0.30
KAPPA_MIN = 0.60
NEAR_CERTAIN = 0.99
PROT_HAIRCUT = 0.04    # protected YES floor with no twin mid
MODEL_GAP = 0.03


def jround(x):
    """jq round(): half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def r6(x):
    return None if x is None else jround(x * 1000000) / 1000000


def region(posted):
    if posted < 20:
        return "r1"
    if posted < 300:
        return "r2"
    if posted < 3000:
        return "r3"
    return "r4"


def series_sport(series):
    for prefix, sport in (("KXNHL", "nhl"), ("KXNBA", "nba"), ("KXNFL", "nfl"),
                          ("KXNCAAF", "ncaaf"), ("KXNCAAMB", "ncaab"), ("KXMLB", "mlb")):
        if series.startswith(prefix):
            return sport
    return "other"


# ---------------------------------------------------------------- stage C
def leg_shadow(row):
    """One candidate leg -> cla265.rfq_leg.v1 row.

    row keys: sport, tk, side, ask, bid, cal_p, logged_at, tip, and optionally
    twin_mid, g, teams, player, market, thr.
    """
    s = {"cbb": "ncaab", "cfb": "ncaaf"}.get(row["sport"], row["sport"])
    ask, bid, tk, side = row["ask"], row.get("bid"), row["tk"], row["side"]
    parts = tk.split("-")
    mid = (ask + bid) / 2 if bid is not None and bid > 0 else None
    w = jround((ask - bid) * 1000) / 1000 if bid is not None else None
    prot = "PROT-" in tk
    player = len(parts) >= 4
    if mid is not None:
        p, src = mid, ("mid" if bid >= EMPTY_BID and w <= WIDE else "mid_wide")
    else:
        p, src = ask - 0.01, "ask_less_1pp"
    twin = row.get("twin_mid")
    if prot and side == "yes" and twin is not None:
        p, src = min(p, twin), src + "+prot_twin_mid"
    elif prot and side == "yes":
        p, src = min(p, ask - PROT_HAIRCUT), src + "+prot_class_haircut"
    cal = row.get("cal_p")
    gate = min(cal, p) if cal is not None else p
    kap = None
    if mid is not None and 0 < mid < 1 and ask < 1:
        kap = math.log(ask) / math.log(mid)
    flags = []
    if s not in CORE:
        flags.append("OUT_OF_SCOPE_SPORT")
    if row["logged_at"] >= row["tip"]:
        flags.append("IN_PLAY")
    if bid is None or bid < EMPTY_BID:
        flags.append("EMPTY_BOOK")
    if w is not None and w > WIDE:
        flags.append("WIDE_QUOTE")
    if ask >= NEAR_CERTAIN:
        flags.append("NEAR_CERTAIN_ASK")
    if kap is not None and kap < KAPPA_MIN:
        flags.append("LOW_KAPPA")
    if player and side == "yes" and not prot:
        flags.append("YES_PROP_NEEDS_PROT")
    if prot and side == "yes" and twin is None:
        flags.append("PROT_NO_TWIN_MID")
    if s == "ncaab":
        flags.append("NCAAB_KALSHI_EXCLUDED")
    if cal is not None and mid is not None and cal < mid - MODEL_GAP:
        flags.append("MODEL_BELOW_MID")
    if p < 0.90:
        flags.append("P_BELOW_90")
    u = -math.log(ask)
    sc = -math.log(p) if 0 < p < 1 else None
    hard = ("OUT_OF_SCOPE_SPORT", "IN_PLAY", "EMPTY_BOOK", "WIDE_QUOTE", "NCAAB_KALSHI_EXCLUDED")
    if any(f in flags for f in hard):
        action = "EXCLUDE"
    elif "YES_PROP_NEEDS_PROT" in flags:
        action = "SWAP_TO_PROT"
    elif "NEAR_CERTAIN_ASK" in flags:
        action = "REQUOTE_CHECK"
    else:
        action = "OK"
    return {
        "schema": "cla265.rfq_leg.v1", "feed": "GB145-3", "scope": "leg", "shadow_only": True,
        "as_of": row["logged_at"], "slate": row["tip"][0:10], "sport": s,
        "game_id": row.get("g"), "teams": row.get("teams"), "tip": row["tip"],
        "ticker": tk, "side": side, "leg": tk + ":" + side,
        "unit": parts[2] if player else "-".join(parts[0:2]),
        "ladder": "-".join(parts[:-1]),
        "player": row.get("player"), "market": row.get("market"), "thr": row.get("thr"),
        "is_prot": prot, "ask": ask, "bid": bid, "mid": r4(mid), "width": w, "cal_p": cal,
        "p_hit": r4(p), "p_hit_src": src, "p_gate": r4(gate), "kappa_mid": r4(kap),
        "leg_u": r4(u), "surv_cost": r4(sc),
        "breakeven_p": {r: r4(ask ** b) for r, (_, b) in CURVE.items()},
        "eff": None if sc is None or sc <= 0 else {r: r4(b * u / sc) for r, (_, b) in CURVE.items()},
        "flags": flags,
        "label": "L1_INEFF" if any(f in flags for f in ("EMPTY_BOOK", "WIDE_QUOTE", "LOW_KAPPA")) else "L2_OK",
        "kalshi_action": action,
        "dabble_action": "EXCLUDE" if ("OUT_OF_SCOPE_SPORT" in flags or "IN_PLAY" in flags) else "USE_P_HIT_ONLY",
    }


# ---------------------------------------------------------------- stage D
def predict_price(posted_product, anchor=0.0):
    """Buyer price per contract before fee. anchor = same-day mean residual in log units."""
    u = -math.log(posted_product)
    a, b = CURVE[region(1 / posted_product)]
    return min(math.exp(-(a + b * u + anchor)), 0.999)


def contract_cost(price):
    """All-in dollars per contract, rounded up to $0.0001."""
    return math.ceil(price * (1 + FEE * (1 - price)) * 10000) / 10000


def ticket_shadow(ticket, anchor=0.0):
    """ticket = {ticket_id, stake_usd, legs: [stage C rows]} -> cla265.rfq_ticket.v1 row."""
    legs = ticket["legs"]
    stake = ticket["stake_usd"]
    A = 1.0
    for l in legs:
        A *= l["ask"]
    r = region(1 / A)
    P = predict_price(A, anchor)
    c = contract_cost(P)
    n = math.floor(stake / c * 100) / 100
    S = 1.0
    for l in legs:
        S *= l["p_hit"]
    counts = {}
    for l in legs:
        counts[l["unit"]] = counts.get(l["unit"], 0) + 1
    dup = sorted(k for k, v in counts.items() if v > 1)
    flags = []
    if dup:
        flags.append("SAME_UNIT_PAIR")
    if any(l["kalshi_action"] == "EXCLUDE" for l in legs):
        flags.append("HAS_EXCLUDED_LEG")
    if any(l["kalshi_action"] == "SWAP_TO_PROT" for l in legs):
        flags.append("NEEDS_PROT_SWAP")
    if any(l["kalshi_action"] == "REQUOTE_CHECK" for l in legs):
        flags.append("HAS_NEAR_CERTAIN_LEG")
    if any(l["label"] == "L1_INEFF" for l in legs):
        flags.append("HAS_L1_LEG")
    if r in ("r3", "r4"):
        flags.append("STOP_ADDING_LEGS")
    if any(f in flags for f in ("SAME_UNIT_PAIR", "HAS_EXCLUDED_LEG", "NEEDS_PROT_SWAP")):
        verdict = "FAIL"
    elif flags:
        verdict = "REVIEW"
    else:
        verdict = "PASS"
    weakest = min(legs, key=lambda l: l["p_hit"])
    with_eff = [l for l in legs if l.get("eff") is not None]
    least = min(with_eff, key=lambda l: l["eff"][r]) if with_eff else None
    return {
        "schema": "cla265.rfq_ticket.v1", "feed": "GB145-3", "scope": "ticket", "shadow_only": True,
        "ticket_id": ticket["ticket_id"], "as_of": max(l["as_of"] for l in legs),
        "n_legs": len(legs), "n_units": len(counts),
        "n_games": len({l["ticker"].split("-")[1] for l in legs}),
        "posted_product": r6(A), "posted_mult": jround(1 / A * 100) / 100, "region": r,
        "credit_slope": CURVE[r][1], "pred_price": r6(P), "pred_mult": jround(1 / P * 100) / 100,
        "cost_per_contract": c, "stake_usd": stake, "contracts": n, "payout_usd": n,
        "allin_mult": jround(n / stake * 100) / 100, "p_survive": r6(S),
        "exp_misses": r4(sum(1 - l["p_hit"] for l in legs)),
        "exp_return_per_usd": r4(S * n / stake), "same_units": dup, "flags": flags,
        "audit_verdict": verdict,
        "weakest_leg": {"leg": weakest["leg"], "p_hit": weakest["p_hit"]},
        "least_efficient_leg": None if least is None else {"leg": least["leg"], "eff": least["eff"][r]},
        "legs": [{"leg": l["leg"], "ask": l["ask"], "p_hit": l["p_hit"],
                  "breakeven_p": l["breakeven_p"][r],
                  "shortfall_pp": jround((l["breakeven_p"][r] - l["p_hit"]) * 1000) / 10,
                  "eff": None if l.get("eff") is None else l["eff"][r],
                  "kalshi_action": l["kalshi_action"]} for l in legs],
    }


def leg_budget(target, ask, p):
    """Posted multiple and leg count needed for the curve to quote `target`."""
    q = math.log(target)
    u1, u2 = q + 0.002, (q + 0.0029) / 0.938
    u3, u4 = (q - 2.0262) / 0.571, (q - 5.113) / 0.18
    if u1 < math.log(20):
        r, u = "r1", u1
    elif u2 < math.log(300):
        r, u = "r2", max(u2, math.log(20))
    elif u3 < math.log(3000):
        r, u = "r3", max(u3, math.log(300))
    else:
        r, u = "r4", max(u4, math.log(3000))
    legs = math.ceil(u / -math.log(ask))
    return {"region": r, "posted_needed": jround(math.exp(u)), "legs": legs,
            "p_survive": p ** legs, "exp_misses": legs * (1 - p)}


# ---------------------------------------------------------------- stage A
def rfq_observations(rfqs, round2_start_s=61980):
    """Saved RFQ records (rfq_round*_results.json, concatenated) -> cla265.rfq_obs.v1 rows.

    A base is an RFQ with exactly four legs; added legs are legs[4:].
    Controls use earlier RFQs only.
    """
    def secs(ts):
        h, m, s = (int(x) for x in ts[11:19].split(":"))
        return h * 3600 + m * 60 + s

    rows = sorted(rfqs, key=lambda r: secs(r["ts_pt"]))
    lastb, prevb, wins = {}, {}, {}
    best_l = best_p = t_last = ref = None
    base_games, out = [], []
    for r in rows:
        t = secs(r["ts_pt"])
        legs = []
        for l in r["legs"]:
            yes = l["side"] == "yes"
            legs.append({"tk": l["ticker"], "ser": l["ticker"].split("-")[0],
                         "game": l["event_ticker"].split("-")[1][7:], "side": l["side"],
                         "ask": l["yes_ask"] if yes else l["no_ask"],
                         "bid": l["yes_bid"] if yes else l["no_bid"]})
        A = 1.0
        for l in legs:
            A *= l["ask"]
        quotes = [{"m": q["creator_id"][0:8], "p": 1 - float(q["no_bid_dollars"])} for q in r["quotes"]]
        real = [q for q in quotes if q["p"] < 0.995]
        best = min(real, key=lambda q: q["p"]) if real else None
        is_base = len(legs) == 4
        added = [dict(l, sport=series_sport(l["ser"]), w=jround((l["ask"] - l["bid"]) * 1000) / 1000,
                      same_game=l["game"] in base_games) for l in legs[4:]]
        add_u = sum(-math.log(l["ask"]) for l in added)
        lr = math.log(best["p"] / A) if best else None
        makers = []
        for q in real:
            ln_rho = math.log(q["p"] / A)
            makers.append({"m": q["m"], "p": q["p"], "ln_rho": ln_rho,
                           "d_own": ln_rho - lastb[q["m"]] if q["m"] in lastb else None})
        rf = next((m for m in makers if m["m"] == ref), None)
        drift = None
        if ref is not None and ref in prevb and ref in lastb:
            drift = abs(lastb[ref] - prevb[ref])
        d_ref = None if is_base or rf is None else rf["d_own"]
        d_best = None if is_base or lr is None or best_l is None else lr - best_l
        out.append({
            "schema": "cla265.rfq_obs.v1", "name": r["name"], "t": t, "hms": r["ts_pt"][11:19],
            "round": 2 if t >= round2_start_s else 1, "is_base": is_base, "n_legs": len(legs),
            "posted_product": A, "posted_mult": 1 / A, "n_quotes": len(quotes),
            "n_real_quotes": len(real), "best_price": best["p"] if best else None,
            "best_maker": best["m"] if best else None, "best_mult": 1 / best["p"] if best else None,
            "ln_rho_best": lr, "ref_maker_asof": ref,
            "ref_present": None if ref is None else rf is not None,
            "ln_rho_ref": rf["ln_rho"] if rf else None,
            "control_gap_s": None if t_last is None else t - t_last, "control_drift": drift,
            "control_stable": drift is None or drift <= 0.005,
            "d_best": d_best, "d_ref": d_ref,
            "credit_ref": None if d_ref is None or add_u < 0.02 else 1 - d_ref / add_u,
            "credit_best": None if d_best is None or add_u < 0.02 else 1 - d_best / add_u,
            "mult_vs_last_base": None if is_base or best is None or best_p is None else best_p / best["p"],
            "makers": makers, "added": added, "add_u": add_u,
            "same_game": any(l["same_game"] for l in added),
            "in_scope": all(l["sport"] != "other" for l in added),
            "max_add_ask": max((l["ask"] for l in added), default=None),
        })
        if is_base and lr is not None:
            prevb = dict(lastb)
            for m in makers:
                lastb[m["m"]] = m["ln_rho"]
            best_l, best_p, t_last = lr, best["p"], t
            wins[best["m"]] = wins.get(best["m"], 0) + 1
            top = max(wins.values())
            ref = sorted(k for k, v in wins.items() if v == top)[-1]
            base_games = [l["game"] for l in legs]
    return out


# ---------------------------------------------------------------- stage B
def fit_line(rows):
    """Least squares q = a + b*u; None with fewer than 8 rows."""
    n = len(rows)
    if n < 8:
        return None
    mu = sum(r["u"] for r in rows) / n
    mq = sum(r["q"] for r in rows) / n
    sxx = sum((r["u"] - mu) ** 2 for r in rows)
    if sxx <= 0:
        return None
    b = sum((r["u"] - mu) * (r["q"] - mq) for r in rows) / sxx
    return {"a": mq - b * mu, "b": b, "n": n}


def day_anchor(earlier_same_day):
    """earlier_same_day: residuals q - q_pred of earlier fills that day, same region."""
    return sum(earlier_same_day) / (len(earlier_same_day) + 1)


# ---------------------------------------------------------------- self-test
def _close(a, b, tol=1e-9):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) <= tol
    return a == b


def _same(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return _close(a, b)


def selftest(tests_dir=None):
    d = tests_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")

    def rows(name):
        with open(os.path.join(d, name)) as fh:
            return [json.loads(x) for x in fh if x.strip()]

    bad = []
    legs_out = [leg_shadow(r) for r in rows("fixture_legs.jsonl")]
    for got, want in zip(legs_out, rows("out_stage_c.jsonl")):
        if not _same(got, want):
            bad.append(("leg", want["ticker"]))
    for t, want in zip(rows("fixture_tickets.jsonl"), rows("out_stage_d.jsonl")):
        if not _same(ticket_shadow(t), want):
            bad.append(("ticket", want["ticket_id"]))
    print(json.dumps({"checked": len(legs_out) + 3, "mismatch": bad}))
    return not bad


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        sys.exit(0 if selftest(sys.argv[2] if len(sys.argv) > 2 else None) else 1)
    for line in sys.stdin:
        if line.strip():
            obj = json.loads(line)
            print(json.dumps(ticket_shadow(obj) if "legs" in obj else leg_shadow(obj)))

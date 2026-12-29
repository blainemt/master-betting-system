#!/usr/bin/env python3
"""CLA-301 prototype: RFQ multiplier shadow feed, version 2 (follow-through on CLA-265).

EXECUTED on 2026-12-27 (python3 ran in this session). Standard library only.
Research only: reads JSON / JSONL files, opens no database, sends no RFQ,
places no order.

What changed against CLA-265's rfq_multiplier_shadow.py (which passes its own
23 tests unmodified, see run_cla265_port_asis.py):

  1. Times are compared as instants. v1 compared ISO strings, which is only
     valid when both stamps carry the same UTC offset; pool and receipt legs
     carry start_utc (+00:00) while placement stamps are Pacific.
  2. leg_from_pool(): adapter from prewarm-pool / receipt legs (side_ask,
     side_bid, protected, start_utc) to the stage C input row.
  3. Real *PROT twin lookup (standard-series quote of the same player and
     rung) with twin_ticker(), build_twin_lookup().
  4. Stage B walk-forward is ported in full (curve_walk_forward) and matches
     the jq golden.
  5. Stage D prices a ticket three ways (product, CLA-265 curve, additive
     dollar floor) and reports the floor's marginal credit A / (A + f), a
     smooth replacement for the 300x knot. The 2026-12-27 forward test
     (forward_test.py) decides which one is shown first.
  6. Game-leg unit is series-event-TEAM, so the two sides of one spread are
     different units and two rungs of one team's ladder are the same unit.

    python3 -B -I rfq_shadow_v2.py selftest
"""
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone

SCHEMA_LEG = "cla301.rfq_leg.v2"
SCHEMA_TICKET = "cla301.rfq_ticket.v2"
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
# Frozen through 2026-12-26 by CLA-265 (stage_b_curve_wf.json, key "final").
CURVE = {"r1": (-0.002, 1.0), "r2": (-0.0029, 0.938), "r3": (2.0262, 0.571), "r4": (5.113, 0.18)}
FLOOR_F = 0.0014448845436420051      # median (price - product) at posted 100x+, dollars per contract
FLOOR_A_MAX = 0.05                   # the floor applies below this product (posted 20x+)
FEE = 0.07
WIDE = 0.0505
EMPTY_BID = 0.30
KAPPA_MIN = 0.60
NEAR_CERTAIN = 0.99
PROT_HAIRCUT = 0.04
MODEL_GAP = 0.03
NEAR_START_MIN = 30
PT = timezone(timedelta(hours=-8))


# ------------------------------------------------------------------ helpers
def jround(x):
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def r6(x):
    return None if x is None else jround(x * 1000000) / 1000000


def epoch(ts):
    """ISO-8601 stamp with any offset (or trailing Z) -> seconds since the epoch."""
    if ts is None:
        return None
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


def pt_date(ts):
    return datetime.fromtimestamp(epoch(ts), PT).strftime("%Y-%m-%d")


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


def is_prot_ticker(tk):
    return tk.split("-")[0].endswith("PROT")


def twin_ticker(tk):
    """Standard-series twin of a *PROT ticker (same event, player and rung); None otherwise."""
    parts = tk.split("-")
    if not parts[0].endswith("PROT"):
        return None
    return "-".join([parts[0][:-4]] + parts[1:])


def leg_unit(tk):
    """One leg per unit on a ticket. Player legs: the player code. Game legs:
    series-event-TEAM when the last segment starts with letters (a team ladder), else series-event."""
    parts = tk.split("-")
    if len(parts) >= 4:
        return parts[2]
    base = "-".join(parts[0:2])
    if len(parts) == 3:
        team = "".join(ch for ch in parts[2] if ch.isalpha())
        if team:
            return base + "-" + team
    return base


def build_twin_lookup(rows):
    """Tracker rows {tk, side, ask, bid, logged_at} -> {standard ticker: {yes_mid, as_of}}.
    A NO-side row is converted to the YES mid (1 - NO mid)."""
    out = {}
    for r in rows:
        if r.get("ask") is None or not r.get("bid"):
            continue
        mid = (r["ask"] + r["bid"]) / 2
        yes_mid = mid if r["side"] == "yes" else 1 - mid
        cur = out.get(r["tk"])
        if cur is None or (r["side"] == "yes" and cur["src_side"] != "yes"):
            out[r["tk"]] = {"yes_mid": yes_mid, "as_of": r.get("logged_at"), "src_side": r["side"],
                            "width": r["ask"] - r["bid"]}
    return out


def leg_from_pool(leg, as_of, twins=None):
    """Prewarm-pool or receipt leg -> stage C input row."""
    tk = leg["ticker"]
    row = {"sport": (leg.get("sport") or series_sport(tk.split("-")[0])).lower(), "tk": tk,
           "side": leg["side"], "ask": leg["side_ask"], "bid": leg.get("side_bid"),
           "cal_p": leg.get("model_p"), "logged_at": as_of, "tip": leg.get("start_utc"),
           "g": leg.get("game_key"), "player": leg.get("player"), "market": leg.get("leg_type") or leg.get("kind"),
           "thr": leg.get("rung") if leg.get("rung") is not None else leg.get("line")}
    tw = twin_ticker(tk)
    if twins and tw and tw in twins and leg["side"] == "yes":
        row["twin_mid"] = twins[tw]["yes_mid"]
        row["twin_as_of"] = twins[tw]["as_of"]
    return row


# ------------------------------------------------------------------ stage C
def leg_shadow(row):
    """One candidate leg -> cla301.rfq_leg.v2 row (the 36 keys of cla265.rfq_leg.v1 plus 5).

    row keys: sport, tk, side, ask, bid, cal_p, logged_at, tip and optionally
    twin_mid, twin_as_of, g, teams, player, market, thr. tip may be None
    (unknown start): the leg is then flagged START_UNKNOWN and not treated as in play.
    """
    s = {"cbb": "ncaab", "cfb": "ncaaf"}.get(row["sport"], row["sport"])
    ask, bid, tk, side = row["ask"], row.get("bid"), row["tk"], row["side"]
    parts = tk.split("-")
    mid = (ask + bid) / 2 if bid is not None and bid > 0 else None
    w = jround((ask - bid) * 1000) / 1000 if bid is not None else None
    prot = is_prot_ticker(tk)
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
    t_log, t_tip = epoch(row["logged_at"]), epoch(row.get("tip"))
    mins = None if t_tip is None else (t_tip - t_log) / 60
    flags = []
    if s not in CORE:
        flags.append("OUT_OF_SCOPE_SPORT")
    if mins is not None and mins <= 0:
        flags.append("IN_PLAY")
    if mins is None:
        flags.append("START_UNKNOWN")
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
    if mins is not None and 0 < mins < NEAR_START_MIN:
        flags.append("STARTS_WITHIN_30M")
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
    if player:
        cls = ("PROT_YES_FLOOR" if prot and side == "yes" else "PROT_NO" if prot
               else "STD_YES_PROP" if side == "yes" else "NO_CEILING")
    else:
        cls = "TEAM_YES" if side == "yes" else "TEAM_NO"
    return {
        "schema": SCHEMA_LEG, "feed": "GB145-3", "scope": "leg", "shadow_only": True,
        "as_of": row["logged_at"], "slate": None if row.get("tip") is None else pt_date(row["tip"]),
        "sport": s, "game_id": row.get("g"), "teams": row.get("teams"), "tip": row.get("tip"),
        "ticker": tk, "side": side, "leg": tk + ":" + side,
        "unit": leg_unit(tk), "ladder": "-".join(parts[:-1]),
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
        # v2 additions
        "leg_class": cls, "twin_ticker": twin_ticker(tk), "twin_mid": r4(twin),
        "prot_premium": None if (twin is None or mid is None) else r4(mid - twin),
        "mins_to_start": None if mins is None else jround(mins),
    }


# ------------------------------------------------------------------ stage D
def price_product(A):
    return min(A * 1.002, 0.999)


def price_curve(A, anchor=0.0):
    a, b = CURVE[region(1 / A)]
    return min(math.exp(-(a + b * -math.log(A) + anchor)), 0.999)


def price_floor(A, f=FLOOR_F):
    """Product below 20x posted; product plus a dollar floor above."""
    return price_product(A) if A >= FLOOR_A_MAX else min(A + max(f, 0.0), 0.999)


def floor_credit(A, f=FLOOR_F):
    """Share of an added leg's ask that the floor rule passes into the price: A / (A + f)."""
    return 1.0 if A >= FLOOR_A_MAX else A / (A + max(f, 0.0))


def floor_anchor(earlier_gaps, prior=FLOOR_F, k=1.0):
    """Same-day dollar floor: earlier fills' (price - product), shrunk to the frozen prior."""
    return (prior * k + sum(earlier_gaps)) / (k + len(earlier_gaps))


def contract_cost(price):
    return math.ceil(price * (1 + FEE * (1 - price)) * 10000 - 1e-9) / 10000


def ticket_shadow(ticket, anchor=0.0, floor_f=FLOOR_F, primary="floor"):
    """ticket = {ticket_id, stake_usd, legs: [stage C rows]} -> cla301.rfq_ticket.v2 row.

    primary: which price model feeds pred_price / payout_usd ("floor", "curve" or "product").
    The other two are reported under price_models.
    """
    legs, stake = ticket["legs"], ticket["stake_usd"]
    A = 1.0
    for l in legs:
        A *= l["ask"]
    r = region(1 / A)
    models = {"product": price_product(A), "curve": price_curve(A, anchor), "floor": price_floor(A, floor_f)}
    P = models[primary]
    c = contract_cost(P)
    n = math.floor(stake / c * 100) / 100
    S = 1.0
    for l in legs:
        S *= l["p_hit"]
    counts, games = {}, {}
    for l in legs:
        counts[l["unit"]] = counts.get(l["unit"], 0) + 1
        g = l["ticker"].split("-")[1]
        games[g] = games.get(g, 0) + 1
    dup = sorted(k for k, v in counts.items() if v > 1)
    n_yes = sum(l["side"] == "yes" for l in legs)
    credit = floor_credit(A, floor_f)
    mins = [l["mins_to_start"] for l in legs if l.get("mins_to_start") is not None]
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
    if credit < 0.5:
        flags.append("PRICE_FLOOR_BINDING")
    if mins and min(mins) < NEAR_START_MIN:
        flags.append("FIRST_START_WITHIN_30M")
    if any(f in flags for f in ("SAME_UNIT_PAIR", "HAS_EXCLUDED_LEG", "NEEDS_PROT_SWAP")):
        verdict = "FAIL"
    elif any(f in flags for f in ("HAS_NEAR_CERTAIN_LEG", "HAS_L1_LEG", "STOP_ADDING_LEGS", "PRICE_FLOOR_BINDING")):
        verdict = "REVIEW"
    else:
        verdict = "PASS"
    weakest = min(legs, key=lambda l: l["p_hit"])
    with_eff = [l for l in legs if l.get("eff") is not None]
    least = min(with_eff, key=lambda l: l["eff"][r]) if with_eff else None
    return {
        "schema": SCHEMA_TICKET, "feed": "GB145-3", "scope": "ticket", "shadow_only": True,
        "ticket_id": ticket["ticket_id"], "as_of": max(l["as_of"] for l in legs),
        "n_legs": len(legs), "n_units": len(counts), "n_games": len(games),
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
                  "kalshi_action": l["kalshi_action"],
                  "breakeven_p_floor": r4(l["ask"] ** credit)} for l in legs],
        # v2 additions
        "price_primary": primary,
        "price_models": {k: {"price": r6(v), "gross_mult": jround(1 / v * 100) / 100} for k, v in models.items()},
        "floor_f_usd": r6(floor_f), "floor_credit": r4(credit),
        "n_yes": n_yes, "yes_share": r4(n_yes / len(legs)),
        "n_prot_yes": sum(l.get("leg_class") == "PROT_YES_FLOOR" for l in legs),
        "max_per_game": max(games.values()),
        "mins_to_first_start": min(mins) if mins else None,
        "p_survive_at_ask": r6(A), "p_survive_at_mid": r6(math.prod(l["mid"] if l.get("mid") else l["ask"] for l in legs)),
    }


# ------------------------------------------------------------------ stage B (full port)
def fit_line(rows):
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


def median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs)
    return xs[(m - 1) // 2] if m % 2 else (xs[m // 2 - 1] + xs[m // 2]) / 2


def day_anchor(earlier_same_day):
    return sum(earlier_same_day) / (len(earlier_same_day) + 1)


def curve_rows(obs):
    out = []
    for o in obs:
        if o.get("all_core") and o.get("A") and o.get("P") and o.get("day") and o["A"] > 0 and o["P"] > 0:
            out.append({"day": o["day"], "ts": o.get("ts"), "tk": o.get("ticker"), "src": o.get("src"),
                        "A": o["A"], "P": o["P"], "u": -math.log(o["A"]), "q": -math.log(o["P"]),
                        "r": region(1 / o["A"])})
    return out


def fit_regions(rows):
    F = {}
    for r in sorted({x["r"] for x in rows}):
        F[r] = fit_line([x for x in rows if x["r"] == r])
    return F


def curve_walk_forward(obs, first_test_index=5):
    """Port of stage_b_curve_wf.jq. Each test day is predicted from strictly earlier days."""
    R = curve_rows(obs)
    D = sorted({x["day"] for x in R})
    T, fits = [], []
    for d in D[first_test_index:]:
        tr = [x for x in R if x["day"] < d]
        F = fit_regions(tr)
        f = median([x["P"] - x["A"] for x in tr if x["A"] < 0.01])
        day = []
        for x in R:
            if x["day"] != d:
                continue
            ft = F.get(x["r"])
            qf = x["u"] if ft is None else ft["a"] + ft["b"] * x["u"]
            if x["A"] >= 0.05 or f is None:
                qa = -math.log(x["A"] * 1.002)
            else:
                qa = -math.log(x["A"] + max(f, 0))
            day.append(dict(x, qf=qf, qa=qa))
        for x in day:
            E = [e for e in day if x["ts"] is not None and e["ts"] is not None and e["ts"] < x["ts"]
                 and e["r"] == x["r"] and e["tk"] != x["tk"]]
            x["ancf"] = sum(e["q"] - e["qf"] for e in E) / (len(E) + 1)
            x["anca"] = sum(e["q"] - e["qa"] for e in E) / (len(E) + 1)
        T.extend(day)
        fits.append({"day": d, "F": F, "f": f})

    def mae(rows, fn):
        return None if not rows else jround(sum(fn(x) for x in rows) / len(rows) * 1000) / 1000

    def summ(k, rows):
        return {"k": k, "n": len(rows),
                "rule": mae(rows, lambda x: abs(x["q"] - x["u"])),
                "fit": mae(rows, lambda x: abs(x["q"] - x["qf"])),
                "addf": mae(rows, lambda x: abs(x["q"] - x["qa"])),
                "fit_anchor": mae(rows, lambda x: abs(x["q"] - x["qf"] - x["ancf"])),
                "addf_anchor": mae(rows, lambda x: abs(x["q"] - x["qa"] - x["anca"])),
                "bias_rule": mae(rows, lambda x: x["q"] - x["u"]),
                "bias_fit": mae(rows, lambda x: x["q"] - x["qf"]),
                "bias_addf": mae(rows, lambda x: x["q"] - x["qa"])}

    summary = [summ("ALL", T)] + [summ(r, [x for x in T if x["r"] == r]) for r in sorted({x["r"] for x in T})]
    summary.append(summ("ge20", [x for x in T if x["r"] != "r1"]))
    return {"n_rows": len(R), "n_days": len(D), "first_day": D[0], "last_day": D[-1],
            "test_rows": len(T), "test_days": len(fits), "first_test_day": fits[0]["day"],
            "summary": summary, "fits": fits,
            "final": {"F": fit_regions(R), "f": median([x["P"] - x["A"] for x in R if x["A"] < 0.01]),
                      "n": len(R), "through": D[-1]}}


# ------------------------------------------------------------------ stage A (as CLA-265, verified on the real files)
def rfq_observations(rfqs, round2_start_s=61980):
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


# ------------------------------------------------------------------ comparison helpers and self-test
def close(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    return a == b


def same(a, b, tol=1e-9):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return close(a, b, tol)


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def selftest():
    here = os.path.dirname(os.path.abspath(__file__))
    v1 = os.path.join(os.path.dirname(here), "CLA-265_scripts", "tests")
    bad = []
    v1_keys = None
    for row, want in zip(read_jsonl(os.path.join(v1, "fixture_legs.jsonl")),
                         read_jsonl(os.path.join(v1, "out_stage_c.jsonl"))):
        got = leg_shadow(row)
        v1_keys = set(want)
        for k in want:
            if k in ("schema", "unit"):
                continue
            if not same(got[k], want[k]):
                bad.append(("leg", want["ticker"], k))
    print(json.dumps({"v1_leg_keys": len(v1_keys), "v2_leg_keys": len(got), "mismatch": bad}))
    return not bad


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        sys.exit(0 if selftest() else 1)
    for line in sys.stdin:
        if line.strip():
            obj = json.loads(line)
            print(json.dumps(ticket_shadow(obj) if "legs" in obj else leg_shadow(obj)))

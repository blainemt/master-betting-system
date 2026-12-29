#!/usr/bin/env python3
"""CLA-271 gap-context shadow prototype (research only).

Implements, as one importable module, the logic that CLA-181 and CLA-208 specified
for the "Gap context" paragraph of research/discovery/2026-12-26_discovery.md:

  1. real-ask calibration of 90%+ legs  -> price-capped leg probability (NCAAB), quote-width
                                           fields, audit hit-rate estimate
  2. proxy-to-ask transfer              -> price_basis and model-minus-ask fields and flags
  3. RFQ haircut and leg-count markup   -> additive fill-price predictor (one expanding constant)
  4. calibrator drift                   -> walk-forward drift state per sport (monitor, no correction)

It reads JSONL extracts only. It never opens a database, never calls a network or trading
endpoint, and writes only to the output directory given on the command line.

Commands (run from research/claude_architect/reports/):
  python3 -I CLA-271_scripts/cla271_gap_context.py replay <panel.jsonl> <fills_sp.jsonl> <legs_u.jsonl> <out_dir>
  python3 -I CLA-271_scripts/cla271_gap_context.py today  <tracker_rows.jsonl> <panel.jsonl> <fills_sp.jsonl> <out_dir> <YYYY-MM-DD>
"""
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime
from statistics import median

SCHEMA_LEG = "cla271_gap_context.leg.v1"
SCHEMA_TICKET = "cla271_gap_context.ticket.v1"
SCHEMA_DABBLE = "cla271_gap_context.dabble.v1"
SCHEMA_DRIFT = "cla271_gap_context.drift.v1"
SCHEMA_RFQ = "cla271_gap_context.rfq.v1"

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
ALIASES = {"cbb": "ncaab", "cfb": "ncaaf", "ncaamb": "ncaab", "ncaafb": "ncaaf"}
CAP_SPORTS = ("ncaab",)                      # the price cap is promoted for NCAAB only
NO_PROT_SPORTS = ("nhl", "mlb", "ncaab", "ncaaf")   # no *PROT series exists (CLA-267, GB-145)

SCREEN = 0.90           # the 0.90 leg screen
ASK_MAX = 0.995         # asks at or above this are not usable quotes
TIGHT = 0.02            # width at or below this: the ask is read as the hit-rate estimate
WIDE = 0.08             # width at or above this: wide-quote warning
NO_QUOTE_CAP = 0.945    # fallback cap for an NCAAB 0.90+ leg with no usable ask
MODEL_ABOVE = 0.05      # model more than this above the ask: disagreement warning
WIDE_FRACTION = 0.37    # shadow only (CLA-208 4.6)
PROT_SAFE_BAND = 0.96   # protected YES floors asked below this ran 5-9 pp under the ask
FLOOR_FROM = 25.0       # fair multiple where the additive RFQ floor starts
FIT_FROM = 100.0        # fair multiple used to fit the constant
K_DEFAULT = 0.0006      # unfitted rule, dollars per contract
K_MIN_FILLS = 5
DABBLE_LEGS = 16
SPLIT_SPORTS_AT = 3     # FBQ-016 split rule stays in force: flag tickets with 3+ sports

# drift monitor thresholds (written before the replay was run; see report section 6)
DRIFT_WINDOW_DAYS = 7
DRIFT_MIN_LEGS = 300
DRIFT_MIN_DATES = 3
DRIFT_GAP_MODEL = -0.02
DRIFT_GAP_USED = -0.025
DRIFT_Z = -2.0


# --------------------------------------------------------------------------- helpers
def norm_sport(sport):
    s = (sport or "").strip().lower()
    return ALIASES.get(s, s)


def usable_ask(ask):
    return ask is not None and 0.0 < ask < ASK_MAX


def width_bucket(ask, bid):
    if not usable_ask(ask):
        return "no_quote"
    if bid is None:
        return "no_bid"
    w = round(ask - bid, 4)
    if w <= TIGHT:
        return "le2c"
    if w <= 0.05:
        return "3to5c"
    if w < WIDE:
        return "6to7c"
    return "8c_plus"


def leg_class(series, side, market=None):
    """PROT_YES, YES_PROP, NO_CEIL, TAIL or ML. Series is the Kalshi series ticker."""
    s = (series or "").upper()
    m = (market or "").lower()
    side = (side or "").lower()
    if any(k in s for k in ("SPREAD", "TOTAL")) or m in ("spread", "total", "totals", "team_total"):
        return "TAIL"
    if m in ("moneyline", "ml", "winner") or s.endswith("GAME") or s.endswith("WIN"):
        return "ML"
    if "PROT" in s and side == "yes":
        return "PROT_YES"
    return "YES_PROP" if side == "yes" else "NO_CEIL"


def cluster_mean_se(rows, f, key="d"):
    """Date-clustered mean and standard error; same estimator as the CLA-181 `cs` program."""
    groups = defaultdict(lambda: [0.0, 0])
    for r in rows:
        g = groups[r[key]]
        g[0] += f(r)
        g[1] += 1
    n = sum(g[1] for g in groups.values())
    if n == 0:
        return None, None
    e = sum(g[0] for g in groups.values()) / n
    d = len(groups)
    if d < 2:
        return e, None
    ss = sum((g[0] - e * g[1]) ** 2 for g in groups.values())
    return e, math.sqrt(ss * d / (d - 1)) / n


Z_CAP = 99.0            # reported when every date has the same gap (standard error of zero)


def _z(mean, se):
    if mean is None or se is None:
        return None
    if se == 0:
        return None if mean == 0 else math.copysign(Z_CAP, mean)
    return max(-Z_CAP, min(Z_CAP, mean / se))


# --------------------------------------------------------------------------- leg level
def leg_features(sport, cal_p, ask, bid=None, series=None, side=None, market=None,
                 hours_to_tip=None, ticker=None):
    """All gap-context fields for one candidate leg, from the quote the builder reads.

    cal_p may be None (no tracked model for this leg: price-only leg)."""
    sp = norm_sport(sport)
    flags = []
    in_scope = sp in CORE_SPORTS
    if not in_scope:
        flags.append("out_of_scope_sport")
    cls = leg_class(series, side, market)
    is_prot = "PROT" in (series or "").upper()
    if cls == "YES_PROP":
        flags.append("yes_prop_no_prot_series" if sp in NO_PROT_SPORTS else "prot_missing")
    has_ask = usable_ask(ask)
    width = mid = None
    if has_ask and bid is not None:
        width = round(ask - bid, 4)
        mid = (ask + bid) / 2.0
    if not has_ask:
        flags.append("no_usable_ask")
    elif bid is None:
        flags.append("no_bid")
    if width is not None and width >= WIDE:
        flags.append("wide_quote")
    if cls == "PROT_YES" and has_ask and ask < PROT_SAFE_BAND:
        flags.append("prot_yes_under_96c")

    audit_est = None
    if has_ask:
        audit_est = ask if (width is None or width <= TIGHT) else mid
    wide_est = (ask - WIDE_FRACTION * width) if (width is not None and width >= WIDE) else None

    p_cap_ask = p_cap_q = p_cap_mid = model_minus_ask = None
    if cal_p is None:
        flags.append("no_tracked_model")
        p_used, rule = audit_est, "price_only"
        raw90 = cap90 = bool(audit_est is not None and audit_est >= SCREEN)
    else:
        if has_ask:
            p_cap_ask = min(cal_p, ask)
            p_cap_q = p_cap_ask if width is None else min(cal_p, ask - width / 4.0)
            p_cap_mid = p_cap_ask if mid is None else min(cal_p, mid)
            model_minus_ask = round(cal_p - ask, 4)
            if sp in CAP_SPORTS and model_minus_ask > MODEL_ABOVE:
                flags.append("model_above_price_5pp")
        raw90 = cal_p >= SCREEN
        if sp in CAP_SPORTS and raw90:
            if has_ask:
                p_used, rule = p_cap_ask, "min_calp_ask"
            else:
                p_used, rule = min(cal_p, NO_QUOTE_CAP), "no_quote_cap_0945"
        else:
            p_used, rule = cal_p, "model"
        cap90 = raw90 and p_used >= SCREEN

    if not in_scope:
        k_action, d_action = "BLOCK_SCOPE", "EXCLUDE_SCOPE"
    elif "prot_missing" in flags:
        k_action, d_action = "BLOCK_PROT_MISSING", "USE_MODEL_P"
    elif raw90 and not cap90:
        # failed the capped screen: replace with a different player or game, never a tighter rung
        k_action, d_action = "SWAP_DIFFERENT_PLAYER_OR_GAME", "USE_MODEL_P"
    else:
        k_action, d_action = "KEEP_USE_P_USED", "USE_MODEL_P"

    return {
        "sport": sp, "in_scope": in_scope, "ticker": ticker, "series": series, "side": side,
        "leg_class": cls, "is_prot": is_prot,
        "cal_p": cal_p, "ask": ask, "bid": bid, "width": width, "mid": mid,
        "width_bucket": width_bucket(ask, bid), "hours_to_tip": hours_to_tip,
        "price_basis": "kalshi_ask" if has_ask else "none",
        "p_used": p_used, "p_used_rule": rule,
        "p_cap_ask": p_cap_ask, "p_cap_q": p_cap_q, "p_cap_mid": p_cap_mid,
        "model_minus_ask": model_minus_ask, "audit_est": audit_est, "wide_est": wide_est,
        "counts_as_90_raw": raw90, "counts_as_90_capped": cap90,
        "flags": flags, "kalshi_action": k_action, "dabble_action": d_action,
    }


def rank_key(leg):
    """Deterministic ranking: cal_p descending, ask descending, ticker ascending (CLA-208 5.2)."""
    return (-(leg.get("cal_p") or 0.0), -(leg.get("ask") or 0.0), leg.get("ticker") or "")


def rank_legs(legs):
    out = sorted(legs, key=rank_key)
    for i, leg in enumerate(out, 1):
        leg["rank_in_slate"] = i
    return out


def five_leg_check(legs, p_key="p_used"):
    """legs: graded rows of ONE date with cal_p, ask, ticker, game, y and p_key.
    Best leg per game under rank_key, blocks of five. Returns (tickets, won, predicted)."""
    best = {}
    for leg in sorted(legs, key=rank_key):
        best.setdefault(leg["game"], leg)
    chosen = sorted(best.values(), key=rank_key)
    tickets = won = 0
    predicted = 0.0
    for i in range(0, len(chosen) - len(chosen) % 5, 5):
        block = chosen[i:i + 5]
        tickets += 1
        won += int(all(l["y"] == 1 for l in block))
        predicted += math.prod(l[p_key] for l in block)
    return tickets, won, predicted


# --------------------------------------------------------------------------- drift monitor
def drift_state(prior_rows, as_of_date, sport, window_days=DRIFT_WINDOW_DAYS):
    """Walk-forward calibration state for one sport on one build date.

    prior_rows: graded legs with cal_p >= 0.90 dated STRICTLY before as_of_date, each with
    d (YYYY-MM-DD), y, cal_p, p_used and ask. Rows on or after as_of_date raise ValueError."""
    for r in prior_rows:
        if r["d"] >= as_of_date:
            raise ValueError("drift_state: row dated %s is not before %s" % (r["d"], as_of_date))
    day0 = datetime.strptime(as_of_date, "%Y-%m-%d").toordinal()
    win = [r for r in prior_rows
           if day0 - datetime.strptime(r["d"], "%Y-%m-%d").toordinal() <= window_days]
    out = {"schema": SCHEMA_DRIFT, "sport": norm_sport(sport), "as_of_date": as_of_date,
           "window_days": window_days, "alerts": []}
    for tag, rows in (("win", win), ("exp", prior_rows)):
        n = len(rows)
        out["n_" + tag] = n
        out["dates_" + tag] = len({r["d"] for r in rows})
        if n == 0:
            for k in ("hit", "gap_model", "se_model", "z_model", "gap_used", "se_used", "z_used", "gap_ask"):
                out[k + "_" + tag] = None
            continue
        out["hit_" + tag] = sum(r["y"] for r in rows) / n
        gm, sm = cluster_mean_se(rows, lambda r: r["y"] - r["cal_p"])
        gu, su = cluster_mean_se(rows, lambda r: r["y"] - r["p_used"])
        ga, _ = cluster_mean_se([r for r in rows if r.get("ask") is not None], lambda r: r["y"] - r["ask"])
        out.update({"gap_model_" + tag: gm, "se_model_" + tag: sm, "z_model_" + tag: _z(gm, sm),
                    "gap_used_" + tag: gu, "se_used_" + tag: su, "z_used_" + tag: _z(gu, su),
                    "gap_ask_" + tag: ga})
    enough = out["n_win"] >= DRIFT_MIN_LEGS and out["dates_win"] >= DRIFT_MIN_DATES
    out["enough_data"] = enough
    if enough:
        zm, zu = out["z_model_win"], out["z_used_win"]
        if out["gap_model_win"] <= DRIFT_GAP_MODEL and zm is not None and zm <= DRIFT_Z:
            out["alerts"].append("MODEL_OVERCONFIDENT_90")
        if out["gap_used_win"] <= DRIFT_GAP_USED and zu is not None and zu <= DRIFT_Z:
            out["alerts"].append("P_USED_OVERCONFIDENT_90")
    return out


# --------------------------------------------------------------------------- RFQ price
def fit_k100(prior_fills):
    """Median of (fill price - product of asks) over earlier fills at fair multiple >= 100.
    prior_fills: dicts with P (price per contract) and A (product of asks)."""
    gaps = [f["P"] - f["A"] for f in prior_fills if f["A"] > 0 and 1.0 / f["A"] >= FIT_FROM]
    return median(gaps) if len(gaps) >= K_MIN_FILLS else K_DEFAULT


def price_hat(product_of_asks, k100):
    """Predicted fill price per contract: product of asks plus one additive constant from 25x."""
    fair = 1.0 / product_of_asks
    return product_of_asks + (k100 if fair >= FLOOR_FROM else 0.0)


def price_hat_0006(product_of_asks):
    fair = 1.0 / product_of_asks
    return product_of_asks + (K_DEFAULT if fair >= FIT_FROM else 0.0)


def delivered_payout(stake_usd, price):
    """Contracts (= payout in dollars) bought by an all-in stake; fee form checked in CLA-080."""
    all_in = math.ceil(round(price * (1 + 0.07 * (1 - price)) * 10000, 6)) / 10000
    return math.floor(stake_usd / all_in)


# --------------------------------------------------------------------------- ticket level
def ticket_audit(ticket_id, legs, stake_usd, protected_picks=None, prior_fills=None, as_of=None):
    """Pre-bet audit row for one Kalshi combo. legs: outputs of leg_features()."""
    flags = []
    if protected_picks is not True:
        flags.append("PROTECTED_PICKS_OFF" if protected_picks is False else "PROTECTED_PICKS_UNKNOWN")
    counts = defaultdict(int)
    for l in legs:
        for f in l["flags"]:
            counts[f] += 1
    if counts.get("prot_missing"):
        flags.append("PROT_MISSING_ON_YES_PROP")
    if counts.get("out_of_scope_sport"):
        flags.append("OUT_OF_SCOPE_SPORT")
    sports = sorted({l["sport"] for l in legs})
    if len(sports) >= SPLIT_SPORTS_AT:
        flags.append("THREE_SPORT_TICKET_SPLIT_RULE")
    if counts.get("wide_quote"):
        flags.append("HAS_WIDE_QUOTE_LEG")
    if counts.get("model_above_price_5pp"):
        flags.append("HAS_MODEL_ABOVE_PRICE_LEG")
    swaps = [l["ticker"] for l in legs if l["kalshi_action"] == "SWAP_DIFFERENT_PLAYER_OR_GAME"]
    priced = all(usable_ask(l["ask"]) for l in legs)
    product = math.prod(l["ask"] for l in legs) if priced else None
    modeled = all(l["p_used"] is not None for l in legs)
    joint_used = math.prod(l["p_used"] for l in legs) if modeled else None
    raw_ok = all(l["cal_p"] is not None for l in legs)
    joint_raw = math.prod(l["cal_p"] for l in legs) if raw_ok else None
    est = [l["audit_est"] for l in legs]
    joint_audit = math.prod(est) if all(e is not None for e in est) else None
    exp_miss = sum(1 - e for e in est) if all(e is not None for e in est) else None
    k100 = fit_k100(prior_fills or [])
    row = {
        "schema": SCHEMA_TICKET, "shadow_only": True, "ticket_id": ticket_id, "as_of": as_of,
        "n_legs": len(legs), "n_games": None, "sports": sports, "stake_usd": stake_usd,
        "protected_picks": protected_picks,
        "joint_p_raw": joint_raw, "joint_p_used": joint_used, "joint_p_audit": joint_audit,
        "expected_misses_audit": exp_miss,
        "weakest_leg": None, "product_of_asks": product, "fair_multiple": None,
        "k100": k100, "price_hat": None, "price_hat_0006": None,
        "payout_usd_at_price_hat": None, "expected_return_usd_audit": None,
        "leg_flag_counts": dict(counts), "swap_legs": swaps, "ticket_flags": flags,
    }
    ranked = [l for l in legs if l["audit_est"] is not None]
    if ranked:
        w = min(ranked, key=lambda l: (l["audit_est"], l["ticker"] or ""))
        row["weakest_leg"] = {"ticker": w["ticker"], "audit_est": w["audit_est"]}
    if product:
        row["fair_multiple"] = 1.0 / product
        row["price_hat"] = price_hat(product, k100)
        row["price_hat_0006"] = price_hat_0006(product)
        pay = delivered_payout(stake_usd, row["price_hat"])
        row["payout_usd_at_price_hat"] = pay
        if joint_audit is not None:
            row["expected_return_usd_audit"] = round(joint_audit * pay - stake_usd, 4)
    return row


# --------------------------------------------------------------------------- Dabble
def dabble_slip(slip_id, legs):
    """legs: dicts with sport, player, stat, line, side, model_p and optional novig_p.
    A Dabble slip is exactly 16 legs. Returns (slip_row, leg_rows)."""
    if len(legs) != DABBLE_LEGS:
        raise ValueError("Dabble slip must have exactly %d legs, got %d" % (DABBLE_LEGS, len(legs)))
    rows, flags = [], []
    for l in legs:
        sp = norm_sport(l.get("sport"))
        q = l.get("novig_p")
        p = l["model_p"]
        lf = []
        if sp not in CORE_SPORTS:
            lf.append("out_of_scope_sport")
        if q is not None and p - q > MODEL_ABOVE:
            lf.append("model_above_novig_5pp")
        rows.append({"schema": SCHEMA_DABBLE, "shadow_only": True, "slip_id": slip_id, "sport": sp,
                     "player": l.get("player"), "stat": l.get("stat"), "line": l.get("line"),
                     "side": l.get("side"), "model_p": p, "novig_p": q,
                     "min_p": p if q is None else min(p, q),
                     "p_hit": p,                      # the min rule is rejected for Dabble (CLA-208 4.7)
                     "flags": lf, "result": l.get("result")})
    if any("out_of_scope_sport" in r["flags"] for r in rows):
        flags.append("OUT_OF_SCOPE_SPORT")
    players = [(r["player"], r["stat"]) for r in rows if r["player"]]
    if len(players) != len(set(players)):
        flags.append("DUPLICATE_PLAYER_STAT")
    ps = [r["p_hit"] for r in rows]
    slip = {"schema": SCHEMA_DABBLE + ".slip", "shadow_only": True, "slip_id": slip_id, "n_legs": len(rows),
            "expected_hits": sum(ps), "p_all_16_independent": math.prod(ps),
            "expected_hits_min_p": sum(r["min_p"] for r in rows),
            "weakest_leg_p": min(ps), "slip_flags": flags}
    return slip, rows


# --------------------------------------------------------------------------- promotion checks
def promotion_checks(rows, min_dates=6, min_legs=1500):
    """CLA-208 section 6 checks for the NCAAB cap. rows: graded NCAAB legs with cal_p >= 0.90
    and a usable ask: d, y, cal_p, ask, p_used, game, ticker."""
    n = len(rows)
    dates = sorted({r["d"] for r in rows})
    if n == 0:
        return {"n": 0, "dates": 0, "evaluable": False}
    d_br, se_br = cluster_mean_se(rows, lambda r: (r["y"] - r["p_used"]) ** 2 - (r["y"] - r["cal_p"]) ** 2)
    gap, _ = cluster_mean_se(rows, lambda r: r["y"] - r["p_used"])
    big = good = 0
    lifts = []
    for d in dates:
        day = [r for r in rows if r["d"] == d]
        if len(day) < 200:
            continue
        kept = [r for r in day if r["p_used"] >= SCREEN]
        if not kept:
            continue
        big += 1
        lift = sum(r["y"] for r in kept) / len(kept) - sum(r["y"] for r in day) / len(day)
        lifts.append(lift)
        good += int(lift >= 0.01)
    kept_all = [r for r in rows if r["p_used"] >= SCREEN]
    pooled_lift = (sum(r["y"] for r in kept_all) / len(kept_all) - sum(r["y"] for r in rows) / n) if kept_all else None
    t = w = 0
    pred = 0.0
    for d in dates:
        a, b, c = five_leg_check([r for r in rows if r["d"] == d])
        t, w, pred = t + a, w + b, pred + c
    z = _z(d_br, se_br)
    c1 = bool(d_br <= -0.0015 and z is not None and z <= -2)
    c2 = bool(abs(gap) <= 0.025)
    c3 = bool(big > 0 and good / big >= 0.8)
    c4 = bool(w > 0 and abs(pred - w) / w <= 0.15)
    return {"n": n, "dates": len(dates), "evaluable": len(dates) >= min_dates and n >= min_legs,
            "d_brier": d_br, "se": se_br, "z": z, "gap_used": gap,
            "big_dates": big, "big_dates_lift_ok": good, "min_big_date_lift": min(lifts) if lifts else None,
            "pooled_screen_lift": pooled_lift,
            "five_leg": {"tickets": t, "won": w, "predicted": pred},
            "check1_brier": c1, "check2_gap": c2, "check3_screen_lift": c3, "check4_five_leg": c4,
            "all_pass": c1 and c2 and c3 and c4}


# --------------------------------------------------------------------------- io
def safe_path(path):
    low = path.lower()
    if low.endswith((".db", ".sqlite", "-wal", "-shm")) or ".box-store-snap-" in low:
        raise ValueError("refusing to open a database file: " + path)
    return path


def read_jsonl(path):
    out = []
    with open(safe_path(path)) as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def panel_rows(panel, checkpoint, sport=None, min_cal_p=None, need_bid=True):
    """Flatten the CLA-185 checkpoint panel into graded leg rows at one checkpoint."""
    out = []
    for r in panel:
        sp = norm_sport(r["s"])
        if sport and sp != sport:
            continue
        q = r.get(checkpoint)
        if r.get("y") is None or not q or q.get("cp") is None or q.get("a") is None:
            continue
        if need_bid and q.get("b") is None:
            continue
        if not usable_ask(q["a"]):
            continue
        if min_cal_p is not None and q["cp"] < min_cal_p:
            continue
        series = r["tk"].split("-")[0]
        f = leg_features(sp, q["cp"], q["a"], q.get("b"), series=series, side=r["sd"], market=r.get("m"),
                         hours_to_tip=round((r["tip"] - q["t"]) / 3600.0, 2), ticker=r["l"])
        f.update({"d": r["d"], "y": r["y"], "game": r["g"]})
        out.append(f)
    return out


def _brier(rows, key):
    return sum((r["y"] - r[key]) ** 2 for r in rows) / len(rows)


def _cell(rows):
    """Hit rate, calibration, Brier and sample sizes for one set of leg rows (cal_p >= 0.90)."""
    if not rows:
        return {"n": 0}
    n = len(rows)
    out = {"n": n, "dates": len({r["d"] for r in rows}), "hit": sum(r["y"] for r in rows) / n,
           "mean_cal_p": sum(r["cal_p"] for r in rows) / n, "mean_ask": sum(r["ask"] for r in rows) / n}
    for name, key in (("raw", "cal_p"), ("used", "p_used"), ("ask", "ask"), ("cap_ask", "p_cap_ask"),
                      ("cap_q", "p_cap_q"), ("cap_mid", "p_cap_mid"), ("audit", "audit_est")):
        g, s = cluster_mean_se(rows, lambda r, k=key: r["y"] - r[k])
        d, ds = cluster_mean_se(rows, lambda r, k=key: (r["y"] - r[k]) ** 2 - (r["y"] - r["cal_p"]) ** 2)
        out[name] = {"mean_p": sum(r[key] for r in rows) / n, "gap": g, "gap_se": s,
                     "brier": _brier(rows, key), "d_brier_vs_raw": d, "d_brier_se": ds, "z": _z(d, ds)}
    kept = [r for r in rows if r["counts_as_90_capped"]]
    drop = [r for r in rows if not r["counts_as_90_capped"]]
    out["screen"] = {"keep_n": len(kept), "keep_hit": (sum(r["y"] for r in kept) / len(kept)) if kept else None,
                     "drop_n": len(drop), "drop_hit": (sum(r["y"] for r in drop) / len(drop)) if drop else None}
    return out


SPLIT_DATE = "2026-12-16"      # claim window ends here; forward window starts Dec 17


def replay(panel_path, fills_path, dabble_path, out_dir):
    panel = read_jsonl(panel_path)
    res = {"inputs": {"panel": panel_path, "fills": fills_path, "dabble": dabble_path},
           "panel_rows": len(panel)}

    # 1. cap table: sport x checkpoint x window, legs with cal_p >= 0.90
    cap = {}
    flat = {}
    for ck in ("c6", "c3", "L"):
        flat[ck] = panel_rows(panel, ck, min_cal_p=SCREEN)
        for sp in ("nba", "ncaab", "nhl"):
            rows = [r for r in flat[ck] if r["sport"] == sp]
            cap["%s|%s|claim" % (sp, ck)] = _cell([r for r in rows if r["d"] <= SPLIT_DATE])
            cap["%s|%s|fwd" % (sp, ck)] = _cell([r for r in rows if r["d"] > SPLIT_DATE])
    res["cap_table"] = cap

    # 2. five-leg check under the fixed tie order, NCAAB
    five = {}
    for ck in ("c6", "c3", "L"):
        for win in ("claim", "fwd"):
            rows = [r for r in flat[ck] if r["sport"] == "ncaab" and ((r["d"] <= SPLIT_DATE) == (win == "claim"))]
            t = w = 0
            pu = pr = 0.0
            for d in sorted({r["d"] for r in rows}):
                day = [r for r in rows if r["d"] == d]
                a, b, c = five_leg_check(day, "p_used")
                _, _, c2 = five_leg_check(day, "cal_p")
                t, w, pu, pr = t + a, w + b, pu + c, pr + c2
            five["%s|%s" % (ck, win)] = {"tickets": t, "won": w, "pred_used": pu, "pred_raw": pr}
    res["five_leg"] = five

    # 3. rolling six-date promotion checks, NCAAB
    promo = {}
    for ck in ("c3", "L"):
        rows = [r for r in flat[ck] if r["sport"] == "ncaab"]
        ds = sorted({r["d"] for r in rows})
        wins = []
        for i in range(0, len(ds) - 5):
            w = set(ds[i:i + 6])
            pc = promotion_checks([r for r in rows if r["d"] in w])
            pc.update({"from": ds[i], "to": ds[i + 5]})
            wins.append(pc)
        promo[ck] = {"windows": len(wins),
                     "pass_c1": sum(x["check1_brier"] for x in wins), "pass_c2": sum(x["check2_gap"] for x in wins),
                     "pass_c3": sum(x["check3_screen_lift"] for x in wins),
                     "pass_c4": sum(x["check4_five_leg"] for x in wins),
                     "pass_all": sum(x["all_pass"] for x in wins),
                     "pass_all_evaluable": sum(x["all_pass"] and x["evaluable"] for x in wins),
                     "evaluable": sum(x["evaluable"] for x in wins), "detail": wins}
    res["promotion_windows"] = promo

    # 4. drift monitor, walk-forward, at the 3 h checkpoint
    drift_rows, drift_sum = [], {}
    for sp in ("nba", "ncaab", "nhl"):
        rows = [r for r in flat["c3"] if r["sport"] == sp]
        ds = sorted({r["d"] for r in rows})
        per = []
        for d in ds:
            st = drift_state([r for r in rows if r["d"] < d], d, sp)
            day = [r for r in rows if r["d"] == d]
            st["day_n"] = len(day)
            st["day_gap_model"] = sum(r["y"] - r["cal_p"] for r in day) / len(day)
            st["day_gap_used"] = sum(r["y"] - r["p_used"] for r in day) / len(day)
            st["day_sum_model"] = sum(r["y"] - r["cal_p"] for r in day)
            st["day_sum_used"] = sum(r["y"] - r["p_used"] for r in day)
            per.append(st)
        drift_rows += per

        def agg(sel):
            n = sum(x["day_n"] for x in sel)
            return {"dates": len(sel), "n": n,
                    "gap_model": (sum(x["day_sum_model"] for x in sel) / n) if n else None,
                    "gap_used": (sum(x["day_sum_used"] for x in sel) / n) if n else None}
        ready = [x for x in per if x["enough_data"]]
        drift_sum[sp] = {"dates": len(per), "ready_dates": len(ready),
                         "model_alert_on": agg([x for x in ready if "MODEL_OVERCONFIDENT_90" in x["alerts"]]),
                         "model_alert_off": agg([x for x in ready if "MODEL_OVERCONFIDENT_90" not in x["alerts"]]),
                         "used_alert_dates": [x["as_of_date"] for x in ready if "P_USED_OVERCONFIDENT_90" in x["alerts"]]}
    res["drift"] = drift_sum
    write_jsonl(os.path.join(out_dir, "shadow_drift_replay.jsonl"), drift_rows)

    # 5. audit estimate by width bucket: legs with ask >= 0.90 at the checkpoint, any model value
    width = {}
    for ck in ("c6", "c3", "L"):
        rows = [r for r in panel_rows(panel, ck) if r["ask"] >= SCREEN]
        for win in ("claim", "fwd"):
            for b in ("le2c", "3to5c", "6to7c", "8c_plus"):
                sel = [r for r in rows if r["width_bucket"] == b and ((r["d"] <= SPLIT_DATE) == (win == "claim"))]
                if not sel:
                    continue
                ga, sa = cluster_mean_se(sel, lambda r: r["y"] - r["ask"])
                gm, sm = cluster_mean_se(sel, lambda r: r["y"] - r["mid"])
                ge, se = cluster_mean_se(sel, lambda r: r["y"] - r["audit_est"])
                width["%s|%s|%s" % (ck, win, b)] = {"n": len(sel), "hit": sum(r["y"] for r in sel) / len(sel),
                                                    "gap_ask": ga, "se_ask": sa, "gap_mid": gm, "se_mid": sm,
                                                    "gap_audit": ge, "se_audit": se}
        for win in ("claim", "fwd"):
            sel = [r for r in rows if (r["d"] <= SPLIT_DATE) == (win == "claim")]
            ga, sa = cluster_mean_se(sel, lambda r: r["y"] - r["ask"])
            ge, se = cluster_mean_se(sel, lambda r: r["y"] - r["audit_est"])
            width["%s|%s|all" % (ck, win)] = {"n": len(sel), "dates": len({r["d"] for r in sel}),
                                              "hit": sum(r["y"] for r in sel) / len(sel),
                                              "gap_ask": ga, "se_ask": sa, "gap_audit": ge, "se_audit": se,
                                              "brier_ask": _brier(sel, "ask"), "brier_audit": _brier(sel, "audit_est")}
    res["width_table"] = width

    # 6. RFQ price predictor, constants refit before each fill date
    fills = sorted([f for f in read_jsonl(fills_path) if f["date"] >= "2026-12-01"], key=lambda f: f["date"])
    scored = []
    for d in sorted({f["date"] for f in fills}):
        prior = [f for f in fills if f["date"] < d]
        if len(prior) < 30:
            continue
        k = fit_k100(prior)
        for f in fills:
            if f["date"] != d:
                continue
            ph, p6 = price_hat(f["A"], k), price_hat_0006(f["A"])
            scored.append({"schema": SCHEMA_RFQ, "shadow_only": True, "ticket_id": f["mve"], "date": d,
                           "stake_usd": f["stake"], "n_legs": f["n"], "n_games": f["ng"], "n_sports": f["nsp"],
                           "product_of_asks": f["A"], "fair_multiple": f["F"], "k100": k,
                           "price_hat": ph, "price_hat_0006": p6, "fill_price": f["P"],
                           "log_error": math.log(f["P"] / ph), "log_error_0006": math.log(f["P"] / p6),
                           "log_error_product": f["lm"],
                           "three_sport_flag": f["nsp"] >= SPLIT_SPORTS_AT, "won": f["won"]})
    write_jsonl(os.path.join(out_dir, "shadow_rfq_replay.jsonl"), scored)

    def rfq_cell(rows):
        if not rows:
            return {"n": 0}
        n = len(rows)
        st = sum(r["stake_usd"] for r in rows)
        dd, ds_ = cluster_mean_se(rows, lambda r: abs(r["log_error"]) - abs(r["log_error_0006"]), key="date")
        dp, dps = cluster_mean_se(rows, lambda r: abs(r["log_error"]) - abs(r["log_error_product"]), key="date")
        return {"n": n, "dates": len({r["date"] for r in rows}), "stake_usd": round(st, 2),
                "mae_product": sum(abs(r["log_error_product"]) for r in rows) / n,
                "mae_0006": sum(abs(r["log_error_0006"]) for r in rows) / n,
                "mae_k100": sum(abs(r["log_error"]) for r in rows) / n,
                "bias_k100": sum(r["log_error"] for r in rows) / n,
                "bias_0006": sum(r["log_error_0006"] for r in rows) / n,
                "mae_0006_stake_w": sum(abs(r["log_error_0006"]) * r["stake_usd"] for r in rows) / st,
                "mae_k100_stake_w": sum(abs(r["log_error"]) * r["stake_usd"] for r in rows) / st,
                "k100_minus_0006": dd, "k100_minus_0006_se": ds_, "k100_minus_product": dp,
                "k100_minus_product_se": dps}
    res["rfq"] = {"all": rfq_cell(scored), "fwd": rfq_cell([r for r in scored if r["date"] > SPLIT_DATE]),
                  "three_sport": rfq_cell([r for r in scored if r["three_sport_flag"]]),
                  "one_two_sport": rfq_cell([r for r in scored if not r["three_sport_flag"]]),
                  "k100_last": scored[-1]["k100"] if scored else None,
                  "k100_all_fills": fit_k100(fills)}

    # 7. Dabble: the min rule stays a log, not a rule
    dab = [l for l in read_jsonl(dabble_path) if l.get("hit") is not None and l.get("pm") is not None and l.get("q") is not None]
    dres = {}
    for name, lo, hi in (("to_nov30", "", "2026-11-30"), ("dec01_16", "2026-12-01", "2026-12-16"), ("after_dec16", "2026-12-17", "9999")):
        sel = [l for l in dab if lo <= l["date"] <= hi]
        if not sel:
            continue
        n = len(sel)
        bm = sum((l["hit"] - l["pm"]) ** 2 for l in sel) / n
        bq = sum((l["hit"] - l["q"]) ** 2 for l in sel) / n
        bn = sum((l["hit"] - min(l["pm"], l["q"])) ** 2 for l in sel) / n
        dres[name] = {"n": n, "hit": sum(l["hit"] for l in sel) / n, "brier_model": bm, "brier_novig": bq,
                      "brier_min": bn, "d_min_vs_model": bn - bm}
    res["dabble_min"] = dres

    # 7b. Dabble 16-leg slips: run dabble_slip() on every graded slip that has exactly 16 modelled legs
    slips = defaultdict(list)
    for l in read_jsonl(dabble_path):
        if l.get("hit") is not None and l.get("pm") is not None and l.get("in16"):
            slips[l["slip"]].append(l)
    srows, skipped = [], 0
    for sid, ls in sorted(slips.items()):
        if len(ls) != DABBLE_LEGS:
            skipped += 1
            continue
        slip, legs = dabble_slip(sid, [{"sport": l["lg"], "player": l["player"], "stat": l["stat"], "line": l["line"],
                                        "side": l["side"], "model_p": l["pm"], "novig_p": l.get("q"),
                                        "result": l["hit"]} for l in ls])
        slip.update({"date": ls[0]["date"], "hits": sum(l["hit"] for l in ls)})
        srows.append(slip)
    write_jsonl(os.path.join(out_dir, "shadow_dabble_replay.jsonl"), srows)
    d16 = {"slips_16": len(srows), "slips_other_size": skipped}
    for name, sel in (("to_dec16", [x for x in srows if x["date"] <= SPLIT_DATE]),
                      ("after_dec16", [x for x in srows if x["date"] > SPLIT_DATE])):
        if sel:
            k = len(sel)
            d16[name] = {"slips": k, "legs": 16 * k, "expected_hits": sum(x["expected_hits"] for x in sel) / k,
                         "expected_hits_min_p": sum(x["expected_hits_min_p"] for x in sel) / k,
                         "hits": sum(x["hits"] for x in sel) / k,
                         "slips_14_plus": sum(x["hits"] >= 14 for x in sel), "slips_16_of_16": sum(x["hits"] == 16 for x in sel),
                         "flagged": sum(bool(x["slip_flags"]) for x in sel)}
    res["dabble_16"] = d16

    # 8. reliability of p_used against raw cal_p, legs with cal_p >= 0.90 at the 3 h checkpoint
    rel = {}
    edges = (0.0, 0.90, 0.92, 0.94, 0.96, 0.98, 1.01)
    for sp in ("nba", "ncaab", "nhl"):
        for win in ("claim", "fwd"):
            rows = [r for r in flat["c3"] if r["sport"] == sp and ((r["d"] <= SPLIT_DATE) == (win == "claim"))]
            for key in ("cal_p", "p_used"):
                for lo, hi in zip(edges[:-1], edges[1:]):
                    sel = [r for r in rows if lo <= r[key] < hi]
                    if sel:
                        rel["%s|%s|%s|%.2f" % (sp, win, key, lo)] = {
                            "n": len(sel), "mean_p": sum(r[key] for r in sel) / len(sel),
                            "hit": sum(r["y"] for r in sel) / len(sel)}
    res["reliability"] = rel

    # shadow leg rows for the forward window at the 3 h checkpoint (cal_p >= 0.90 or ask >= 0.90)
    shadow = []
    for r in panel_rows(panel, "c3", need_bid=False):
        if r["d"] > SPLIT_DATE and (r["cal_p"] >= SCREEN or r["ask"] >= SCREEN):
            row = {"schema": SCHEMA_LEG, "shadow_only": True, "checkpoint": "c3", "slate_date": r["d"]}
            row.update({k: v for k, v in r.items() if k not in ("d", "y")})
            row["result"] = r["y"]
            shadow.append(row)
    for d in sorted({r["slate_date"] for r in shadow}):
        for sp in ("nba", "ncaab", "nhl"):
            rank_legs([r for r in shadow if r["slate_date"] == d and r["sport"] == sp])
    write_jsonl(os.path.join(out_dir, "shadow_legs_replay.jsonl"), shadow)
    res["shadow_rows"] = {"legs": len(shadow), "drift": len(drift_rows), "rfq": len(scored)}
    with open(os.path.join(out_dir, "res_replay.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    return res


def today(tracker_path, panel_path, fills_path, out_dir, slate_date):
    """Shadow rows for an ungraded slate from raw forward-tracker rows (latest row per leg)."""
    latest = {}
    for r in read_jsonl(tracker_path):
        if not str(r.get("tip", "")).startswith(slate_date):
            continue
        k = r["leg"]
        if k not in latest or r["logged_at"] > latest[k]["logged_at"]:
            latest[k] = r
    panel = read_jsonl(panel_path)
    hist = panel_rows(panel, "c3", min_cal_p=SCREEN)
    drift = {sp: drift_state([r for r in hist if r["sport"] == sp and r["d"] < slate_date], slate_date, sp)
             for sp in ("nba", "ncaab", "nhl")}
    fills = [f for f in read_jsonl(fills_path) if "2026-12-01" <= f["date"] < slate_date]
    k100 = fit_k100(fills)
    rows = []
    for r in latest.values():
        tip = datetime.fromisoformat(r["tip"])
        at = datetime.fromisoformat(r["logged_at"])
        f = leg_features(r["sport"], r.get("cal_p"), r.get("ask"), r.get("bid"), series=r["ticker"].split("-")[0],
                         side=r["side"], market=r.get("market"),
                         hours_to_tip=round((tip - at).total_seconds() / 3600.0, 2), ticker=r["leg"])
        row = {"schema": SCHEMA_LEG, "shadow_only": True, "ts_pt": r["logged_at"], "slate_date": slate_date,
               "game": r.get("game_id"), "player": r.get("player"), "market": r.get("market"),
               "threshold": r.get("threshold")}
        row.update(f)
        row["drift_alerts"] = drift.get(f["sport"], {}).get("alerts", [])
        row["result"] = None
        rows.append(row)
    for sp in CORE_SPORTS:
        rank_legs([r for r in rows if r["sport"] == sp])
    write_jsonl(os.path.join(out_dir, "shadow_legs_%s.jsonl" % slate_date), rows)
    write_jsonl(os.path.join(out_dir, "shadow_drift_%s.jsonl" % slate_date), list(drift.values()))
    summ = {"slate_date": slate_date, "legs": len(rows), "k100_as_of": k100, "prior_fills": len(fills),
            "by_sport": {}, "drift": drift}
    for sp in sorted({r["sport"] for r in rows}):
        sel = [r for r in rows if r["sport"] == sp]
        c = defaultdict(int)
        for r in sel:
            for fl in r["flags"]:
                c[fl] += 1
        summ["by_sport"][sp] = {"legs": len(sel), "raw90": sum(r["counts_as_90_raw"] for r in sel),
                                "capped90": sum(r["counts_as_90_capped"] for r in sel),
                                "ask90": sum(1 for r in sel if usable_ask(r["ask"]) and r["ask"] >= SCREEN),
                                "swap": sum(r["kalshi_action"] == "SWAP_DIFFERENT_PLAYER_OR_GAME" for r in sel),
                                "flags": dict(c),
                                "hours_to_tip_min": min(r["hours_to_tip"] for r in sel),
                                "hours_to_tip_max": max(r["hours_to_tip"] for r in sel)}
    with open(os.path.join(out_dir, "res_today_%s.json" % slate_date), "w") as fh:
        json.dump(summ, fh, indent=1)
    return summ


def main(argv):
    if len(argv) >= 6 and argv[1] == "replay":
        res = replay(argv[2], argv[3], argv[4], argv[5])
        print(json.dumps({k: res[k] for k in ("panel_rows", "five_leg", "shadow_rows")}, indent=1))
        return 0
    if len(argv) >= 7 and argv[1] == "today":
        s = today(argv[2], argv[3], argv[4], argv[5], argv[6])
        print(json.dumps({k: s[k] for k in ("slate_date", "legs", "k100_as_of", "by_sport")}, indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

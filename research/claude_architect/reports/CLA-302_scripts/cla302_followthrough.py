#!/usr/bin/env python3
"""CLA-302 follow-through on CLA-266: marginal effect of adding one leg (v2).

NOT EXECUTED. The research runner refuses python3, so this file was written
against the jq reference (core_v2.jq and the stage_*.jq programs in this
folder), which produced every number. Run
    python3 -I test_cla302_followthrough.py -v
from this folder before any use.

Research / shadow only. Standard library only. Reads JSON files given on the
command line, prints to stdout, writes a file only when --out is given. No
network, no database, no order or RFQ endpoint.

All prices are dollars per contract (0.92 = 92 cents).

Public functions
    jq_round(x, n)                      round half away from zero, like jq
    leg_features_v2(leg, f)             cla302 leg fields (own-mid fallback for *PROT)
    max_base_posted_eff60(ask, p, f)    largest base posted multiple with eff >= 0.60
    rung_plan(targets, f)               cla302.rung_plan.v1
    floor_for_day(prior, diffs)         same-day shrunk dollar floor
    loo_records(ticket_legs, f, meta)   cla302.marginal_loo.v2
    ticket_audit(ticket_meta, loo_rows) cla302.ticket_audit.v1
    rung_pairs(tickets)                 cla302.rung_pair.v1
    price_forward(tickets, prior)       cla302.price_forward.v1
    dabble_slip_audit(slip)             cla302.dabble_slip_audit.v1 (exactly 16 legs)
    feed_row(pool_leg, asof, f)         cla302.leg_feed.v2 (stage G)
    audit_day(tickets, twin_quotes, prior)   stage F for one slate
"""
import json
import math
import re
import sys

PRIOR_FLOOR = 0.001525      # walk-forward prior entering 2026-12-27 (CLA-266)
C297_CONSTANT = 0.0010362   # comparator constant frozen by CLA-297
WIDTH_MAX = 0.0505          # 5 cents plus float slack
EFF_MIN = 0.6
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "cfb", "mlb")
LADDER_BASES = (5, 20, 100, 250, 500, 1000)

_TEAM_RE = re.compile("GAME|SPREAD|TOTAL|MARGIN|1H|1Q|1P|WINNER|ML")
_TAIL_RE = re.compile("TOTAL|SPREAD|MARGIN")
_RUNG_RE = re.compile(r"_([0-9]+)X$")


# ---------------------------------------------------------------- helpers

def jq_round(x, n=0):
    """Mirror of jq `. * 10^n | round / 10^n` (C round: half away from zero).

    Python's built-in round() rounds half to even and must not be used here.
    """
    scale = 10 ** n
    m = x * scale
    a = abs(m)
    fl = math.floor(a)
    r = fl + 1 if (a - fl) >= 0.5 else fl
    return math.copysign(r, m) / scale


def _add(xs):
    """Left-to-right float sum, like jq `add`.

    Python 3.12+ sum() uses compensated summation for floats and can differ
    from jq in the last bits, so it is not used.
    """
    acc = 0.0
    first = True
    for x in xs:
        if first:
            acc = x
            first = False
        else:
            acc = acc + x
    return acc


def _prod(xs):
    acc = 1
    for x in xs:
        acc = acc * x
    return acc


def _exp_sum_log(xs):
    return math.exp(_add([math.log(x) for x in xs]))


def _clip(p):
    if p > 0.995:
        return 0.995
    if p < 0.005:
        return 0.005
    return p


def _median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _series(leg):
    s = leg.get("series")
    if s is None:
        s = leg["ticker"].split("-")[0]
    return s


def _is_prot_yes(leg):
    return _series(leg).endswith("PROT") and leg.get("side") == "yes"


def _twin_mid(leg):
    """Mid of the standard-series twin, or None when there is no usable twin."""
    ta, tb = leg.get("twin_ask"), leg.get("twin_bid")
    if (_is_prot_yes(leg) and ta is not None and tb is not None
            and tb > 0 and (ta - tb) <= WIDTH_MAX):
        return (ta + tb) / 2
    return None


def _p_raw(leg):
    """Unrounded leg probability: min(twin mid or own mid, ask), clipped."""
    m = (leg["ask"] + leg["bid"]) / 2
    tm = _twin_mid(leg)
    if tm is not None:
        return _clip(min(tm, leg["ask"]))
    return _clip(min(m, leg["ask"]))


def leg_class(series, side):
    """CLA-176 class rule with the CLA-266 fix (KXMLB prefix reduced first)."""
    s = re.sub("^KXMLB", "KX", series)
    if s.endswith("PROT") and side == "yes":
        return "PROT_YES"
    if _TEAM_RE.search(s):
        if side == "no" and _TAIL_RE.search(s):
            return "TAIL_NO"
        if "TOTAL" in s:
            return "TOTAL_YES"
        return "TEAM_YES"
    if side == "no":
        return "PLAYER_NO"
    return "PLAYER_YES_STD"


def kalshi_block(sport, cls):
    if sport not in CORE_SPORTS:
        return "OUT_OF_SCOPE"
    if sport == "ncaab":
        return "NCAAB_EXCLUDED"
    if cls == "PLAYER_YES_STD":
        if sport in ("nba", "nfl"):
            return "YES_PLAYER_NEEDS_PROT"
        return "YES_PLAYER_NO_PROT_SERIES"
    return None


# ---------------------------------------------------------------- core

def max_base_posted_eff60(ask, p, f):
    """Largest posted multiple of the base ticket at which the leg has eff >= 0.60.

    eff = ln((A+f)/(A*ask+f)) / -ln(p) >= 0.6  <=>  1/A <= (1 - ask*e) / (f*(e-1)),
    e = p^-0.6. Returns 0 when the leg is never efficient.
    """
    e = math.pow(p, -0.6)
    if ask * e >= 1 or e <= 1:
        return 0
    return jq_round((1 - ask * e) / (f * (e - 1)), 1)


def leg_features_v2(leg, f=PRIOR_FLOOR):
    """Leg fields of core_v2.jq `legf2`.

    Input keys: ticker, side, sport (lower case), ask, bid; optional series,
    game, player, leg, twin_ask, twin_bid. Returns a copy with added fields.
    """
    ask, bid = leg["ask"], leg["bid"]
    m = (ask + bid) / 2
    w = ask - bid
    ser = _series(leg)
    py = _is_prot_yes(leg)
    tm = _twin_mid(leg)
    p = _p_raw(leg)
    k = None if ask >= 1 else math.log(ask) / math.log(p)
    c = leg_class(ser, leg.get("side"))
    if w > WIDTH_MAX:
        label = "WIDE_QUOTE"
    elif ask >= 0.99:
        label = "MAKER_CHECK"
    elif py and tm is not None and ask >= 0.9 and tm < 0.9:
        label = "PROT_TWIN_LT90"
    elif py and tm is None and ask >= 0.9 and m < 0.9:
        label = "PROT_MID_LT90"
    elif k is not None and k < EFF_MIN:
        label = "ADD_INEFFICIENT"
    else:
        label = "ADD_OK"
    out = dict(leg)
    out.update({
        "series": ser,
        "mid": jq_round(m, 4),
        "width": jq_round(w, 4),
        "cls": c,
        "prot_yes": py,
        "twin_mid": None if tm is None else jq_round(tm, 4),
        "p_hat": jq_round(p, 4),
        "p_src": ("twin_mid" if tm is not None else "prot_mid") if py else "mid",
        "kappa_mid": None if k is None else jq_round(k, 4),
        "label": label,
        "kalshi_block": kalshi_block(leg.get("sport"), c),
        "f_used": f,
        "max_base_posted_eff60": max_base_posted_eff60(ask, p, f),
    })
    return out


def rung_plan(targets, f):
    """Can a ladder rung reach its target paid multiple at dollar floor f?

    paid = 1 / (A + f), so the paid multiple is capped at 1/f. For a target T
    the needed product of asks is A = 1/T - f.
    """
    rows = []
    for T in targets:
        c = 1 - f * T
        ok = (1 / T) > f
        needed = (1 / ((1 / T) - f)) if ok else None
        if c >= EFF_MIN:
            verdict = "OK"
        elif c > 0:
            verdict = "SIZE_INEFFICIENT"
        else:
            verdict = "TARGET_ABOVE_CAP"
        rows.append({
            "schema": "cla302.rung_plan.v1",
            "target": T,
            "f_used": f,
            "paid_cap": jq_round(1 / f, 1),
            "credit_at_target": jq_round(c, 4),
            "needed_posted": None if needed is None else jq_round(needed, 1),
            "posted_over_target": None if needed is None else jq_round(needed / T, 4),
            "verdict": verdict,
        })
    return rows


def floor_for_day(prior, diffs):
    """Same-day shrunk floor: (n * median(diffs) + prior) / (n + 1)."""
    n = len(diffs)
    if n == 0:
        return prior
    return (_median(diffs) * n + prior) / (n + 1)


def loo_records(ticket_legs, f, meta=None):
    """Leave-one-out marginal record for every leg of a ticket (stage F).

    `p_hat` here is stage F's `p_audit`; `label` is stage F's `label_v2`.
    """
    A = _exp_sum_log([l["ask"] for l in ticket_legs])
    rows = []
    for l in ticket_legs:
        pa = _p_raw(l)
        lf = leg_features_v2(l, f)
        Ab = A / l["ask"]
        g = math.log((Ab + f) / (A + f))
        du = 0 - math.log(l["ask"])
        eff = g / (0 - math.log(pa))
        be = math.exp(0 - g)
        row = {"schema": "cla302.marginal_loo.v2"}
        if meta is not None:
            row.update({"d": meta.get("slate"), "tag": meta.get("tag"), "ts": meta.get("ts")})
        leg_id = l.get("leg")
        if leg_id is None:
            leg_id = l["ticker"] + ":" + l["side"]
        row.update({
            "leg": leg_id,
            "sport": l.get("sport"),
            "series": lf["series"],
            "game": l.get("game"),
            "player": l.get("player"),
            "leg_type": l.get("leg_type"),
            "ask": l["ask"],
            "bid": l["bid"],
            "mid": lf["mid"],
            "width": lf["width"],
            "twin_mid": lf["twin_mid"],
            "p_hat": lf["p_hat"],
            "p_src": lf["p_src"],
            "label": lf["label"],
            "f_used": jq_round(f, 6),
            "base_posted": jq_round(1 / Ab, 2),
            "credit_hat": jq_round(g / du, 4),
            "gain_hat_pct": jq_round(100 * (math.exp(g) - 1), 4),
            "naive_gain_pct": jq_round(100 * (1 / l["ask"] - 1), 4),
            "breakeven_p": jq_round(be, 4),
            "eff": jq_round(eff, 4),
            "margin_pp": jq_round(100 * (pa - be), 4),
            "size_label": "SIZE_INEFFICIENT" if eff < EFF_MIN else "SIZE_OK",
        })
        rows.append(row)
    return rows


def ticket_audit(ticket_meta, loo_rows):
    """One pre-bet audit row per ticket, from its (rounded) leave-one-out rows.

    ticket_meta keys: slate, tag, ts, stake, fee, contracts, fill_multiple.
    surv_p and ev_per_usd treat legs as independent; legs from one game are
    not, so read them as relative measures across rungs.
    """
    L = loo_rows
    n = len(L)
    A = _exp_sum_log([r["ask"] for r in L])
    S = _exp_sum_log([r["p_hat"] for r in L])
    f = L[0]["f_used"]
    labels = {}
    for r in L:
        labels[r["label"]] = labels.get(r["label"], 0) + 1
    x = ticket_meta
    return {
        "schema": "cla302.ticket_audit.v1",
        "d": x.get("slate"),
        "tag": x.get("tag"),
        "ts": x.get("ts"),
        "n_legs": n,
        "n_games": len(set(r.get("game") for r in L)),
        "stake_usd": x["stake"],
        "fee_usd": x.get("fee"),
        "win_usd": x["contracts"],
        "posted": jq_round(1 / A, 0),
        "paid": jq_round(x["fill_multiple"], 1),
        "f_used": f,
        "paid_hat": jq_round(1 / (A + f), 1),
        "ln_err": jq_round(math.log((1 / (A + f)) / x["fill_multiple"]), 4),
        "surv_ask": jq_round(A, 6),
        "surv_p": jq_round(S, 6),
        "exp_miss": jq_round(_add([1 - r["p_hat"] for r in L]), 2),
        "ev_per_usd": jq_round(S * x["contracts"] / x["stake"], 4),
        "labels": labels,
        "n_size_ineff": len([r for r in L if r["size_label"] == "SIZE_INEFFICIENT"]),
        "mean_credit": jq_round(_add([r["credit_hat"] for r in L]) / n, 4),
        "mean_breakeven": jq_round(_add([r["breakeven_p"] for r in L]) / n, 4),
        "mean_p": jq_round(_add([r["p_hat"] for r in L]) / n, 4),
        "mean_ask": jq_round(_add([r["ask"] for r in L]) / n, 4),
        "mean_margin_pp": jq_round(_add([r["margin_pp"] for r in L]) / n, 2),
        "n_twin": len([r for r in L if r["p_src"] == "twin_mid"]),
        "n_prot_mid": len([r for r in L if r["p_src"] == "prot_mid"]),
    }


def _leg_key(l):
    return l["ticker"] + ":" + l["side"]


def _mid(l):
    return (l["ask"] + l["bid"]) / 2


def rung_pair(lo, hi):
    kl = set(_leg_key(l) for l in lo["legs"])
    kh = set(_leg_key(l) for l in hi["legs"])
    add = [l for l in hi["legs"] if _leg_key(l) not in kl]
    drop = [l for l in lo["legs"] if _leg_key(l) not in kh]
    dln_posted = math.log(hi["posted_mult"] / lo["posted_mult"])
    dln_paid = math.log(hi["fill_multiple"] / lo["fill_multiple"])
    return {
        "schema": "cla302.rung_pair.v1",
        "n_lo": lo["n_legs"],
        "n_hi": hi["n_legs"],
        "added": len(add),
        "dropped": len(drop),
        "posted_lo": jq_round(lo["posted_mult"], 0),
        "posted_hi": jq_round(hi["posted_mult"], 0),
        "paid_lo": jq_round(lo["fill_multiple"], 0),
        "paid_hi": jq_round(hi["fill_multiple"], 0),
        "dln_posted": jq_round(dln_posted, 3),
        "dln_paid": jq_round(dln_paid, 3),
        "credit": jq_round(dln_paid / dln_posted, 3),
        "add_mean_ask": jq_round(_add([l["ask"] for l in add]) / len(add), 4) if add else None,
        "add_surv_mid": jq_round(_exp_sum_log([_mid(l) for l in add]), 4) if add else None,
        "drop_surv_mid": jq_round(_exp_sum_log([_mid(l) for l in drop]), 4) if drop else 1,
        "stake_hi": hi["stake"],
        "win_lo_usd": jq_round(lo["contracts"], 0),
        "win_hi_usd": jq_round(hi["contracts"], 0),
    }


def rung_pairs(tickets):
    """Adjacent rungs of each ticket family (tag minus its _<n>X suffix)."""
    fams = {}
    for t in tickets:
        m = _RUNG_RE.search(t["tag"])
        if m is None:
            continue
        fam = _RUNG_RE.sub("", t["tag"])
        fams.setdefault(fam, []).append((int(m.group(1)), t))
    rows = []
    for fam in sorted(fams):
        ladder = sorted(fams[fam], key=lambda rt: rt[0])
        for i in range(1, len(ladder)):
            (rl, lo), (rh, hi) = ladder[i - 1], ladder[i]
            row = rung_pair(lo, hi)
            row["fam"] = fam
            row["pair"] = str(rl) + "->" + str(rh)
            rows.append(row)
    return rows


def price_forward(tickets, prior=PRIOR_FLOOR, c297=C297_CONSTANT):
    """Score the dollar-floor price formula on one day's fills, in fill order.

    Ticket keys: tag, ts, n_legs, P (price per contract, fee excluded),
    fill_multiple, legs[{ask, bid}]. Errors are ln(predicted price / paid price).
    """
    T = sorted(tickets, key=lambda t: t["ts"])
    A = [_exp_sum_log([l["ask"] for l in t["legs"]]) for t in T]
    M = [_exp_sum_log([_mid(l) for l in t["legs"]]) for t in T]
    rows = []
    for i, x in enumerate(T):
        sd = [T[j]["P"] - A[j] for j in range(i) if A[j] < 0.05]
        fd = floor_for_day(prior, sd)
        lp = math.log(x["P"])
        rows.append({
            "schema": "cla302.price_forward.v1",
            "tag": x["tag"],
            "fam": _RUNG_RE.sub("", x["tag"]),
            "n": x["n_legs"],
            "posted": jq_round(1 / A[i], 0),
            "paid": jq_round(x["fill_multiple"], 0),
            "mids_mult": jq_round(1 / M[i], 0),
            "diff": jq_round(x["P"] - A[i], 5),
            "fd": jq_round(fd, 5),
            "e_rule": jq_round(math.log(A[i]) - lp, 3),
            "e_f": jq_round(math.log(A[i] + prior) - lp, 3),
            "e_fd": jq_round(math.log(A[i] + fd) - lp, 3),
            "e_c297": jq_round(math.log(A[i] + c297) - lp, 3),
            "e_mid_f": jq_round(math.log(M[i] + prior) - lp, 3),
        })
    return rows


def dabble_slip_audit(slip):
    """Audit a Dabble slip. A slip is always exactly 16 legs; anything else raises.

    Leg keys: id, player, p, optional label (from the leg feed, joined by ticker).
    """
    if len(slip) != 16:
        raise ValueError("slip must have exactly 16 legs")
    counts = {}
    for l in slip:
        counts[l.get("player")] = counts.get(l.get("player"), 0) + 1
    dup = sorted(p for p, c in counts.items() if c > 1 and p is not None)
    nf = len([l for l in slip if l.get("label") is not None and l.get("label") != "ADD_OK"])
    weakest = min(slip, key=lambda l: l["p"])
    if dup:
        action = "REJECT_DUPLICATE_PLAYER"
    elif nf > 0:
        action = "REVIEW_FLAGGED"
    else:
        action = "OK"
    return {
        "schema": "cla302.dabble_slip_audit.v1",
        "n_legs": 16,
        "expected_hits": jq_round(_add([l["p"] for l in slip]), 4),
        "p_all16": jq_round(_prod([l["p"] for l in slip]), 6),
        "weakest_leg": weakest["id"],
        "n_flagged": nf,
        "duplicate_players": dup,
        "action": action,
    }


# ---------------------------------------------------------------- stage adapters

def feed_row(pool_leg, asof, f=PRIOR_FLOOR):
    """One cla302.leg_feed.v2 row from a prewarm-pool leg (stage G), or None.

    The pool stores the sport in upper case; it is lower-cased here.
    """
    a, b = pool_leg.get("side_ask"), pool_leg.get("side_bid")
    if pool_leg.get("phase") != "pregame" or a is None or b is None or not (0 < a <= 1):
        return None
    series = pool_leg.get("series")
    if series is None:
        series = pool_leg["ticker"].split("-")[0]
    base = {
        "schema": "cla302.leg_feed.v2",
        "asof": asof,
        "leg": pool_leg["ticker"] + ":" + pool_leg["side"],
        "ticker": pool_leg["ticker"],
        "side": pool_leg["side"],
        "sport": pool_leg["sport"].lower(),
        "series": series,
        "game": pool_leg.get("game_key"),
        "player": pool_leg.get("player"),
        "leg_type": pool_leg.get("leg_type"),
        "start_utc": pool_leg.get("start_utc"),
        "ask": a,
        "bid": b,
        "best_p": pool_leg.get("best_p"),
        "prob_source": pool_leg.get("prob_source"),
    }
    lf = leg_features_v2(base, f)
    p = _p_raw(base)
    ladder = []
    for M in LADDER_BASES:
        A = 1 / M
        g = math.log((A + f) / (A * a + f))
        ladder.append({
            "base_posted": M,
            "credit": jq_round(A / (A + f), 4),
            "gain_hat_pct": jq_round(100 * (math.exp(g) - 1), 4),
            "breakeven_p": jq_round(math.exp(0 - g), 4),
            "eff": jq_round(g / (0 - math.log(p)), 4),
        })
    row = dict(base)
    for k in ("mid", "width", "cls", "prot_yes", "p_hat", "p_src", "kappa_mid", "label", "kalshi_block"):
        row[k] = lf[k]
    row["f_used"] = f
    row["f_src"] = "prior_wf_median"
    row["max_base_posted_eff60"] = lf["max_base_posted_eff60"]
    row["ladder"] = ladder
    return row


def build_feed(pool, f=PRIOR_FLOOR):
    asof = pool.get("generated_pt")
    rows = []
    for leg in pool.get("legs", []):
        r = feed_row(leg, asof, f)
        if r is not None:
            rows.append(r)
    return rows


def audit_day(tickets, twin_quotes, prior=PRIOR_FLOOR):
    """Stage F for one slate: returns (loo_rows, ticket_audit_rows).

    Tickets are processed in fill order. Each ticket's floor is the prior shrunk
    toward the day's earlier fills at 20x posted or more. A *PROT YES leg takes
    its twin from the latest tracker slot logged at or before the ticket time
    (twin_quotes rows: ticker, slot, ask, bid, logged_at as HH:MM:SS). Only
    pre-bet fields are read.
    """
    T = sorted(tickets, key=lambda t: t["ts"])
    slot_time = {}
    Q = {}
    for q in twin_quotes:
        Q[(q["slot"], q["ticker"])] = q
        if q["slot"] not in slot_time or q["logged_at"] > slot_time[q["slot"]]:
            slot_time[q["slot"]] = q["logged_at"]
    A = [_exp_sum_log([l["ask"] for l in t["legs"]]) for t in T]
    loo_all, audits = [], []
    for i, x in enumerate(T):
        sd = [T[j]["P"] - A[j] for j in range(i) if A[j] < 0.05]
        f = floor_for_day(prior, sd)
        hms = x["ts"][11:19]
        slot = None
        for s, t in slot_time.items():
            if t <= hms and (slot is None or t > slot_time[slot]):
                slot = s
        legs = []
        for l in x["legs"]:
            leg = dict(l)
            if _is_prot_yes(leg) and slot is not None:
                tw = Q.get((slot, leg["ticker"].replace("PROT-", "-", 1)))
                if tw is not None:
                    leg["twin_ask"], leg["twin_bid"] = tw["ask"], tw["bid"]
            legs.append(leg)
        rows = loo_records(legs, f, meta=x)
        loo_all.extend(rows)
        audits.append(ticket_audit(x, rows))
    return loo_all, audits


# ---------------------------------------------------------------- CLI

def _read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv):
    out_path = None
    if "--out" in argv:
        i = argv.index("--out")
        out_path = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if len(argv) < 2:
        print("usage: feed <pool.json> | audit <tickets.jsonl> <twin.jsonl> | plan <f> <targets...>  [--out path]")
        return 2
    cmd = argv[1]
    if cmd == "feed":
        with open(argv[2], "r", encoding="utf-8") as fh:
            rows = build_feed(json.load(fh))
    elif cmd == "audit":
        loo, rows = audit_day(_read_jsonl(argv[2]), _read_jsonl(argv[3]))
        if out_path is not None:
            with open(out_path, "w", encoding="utf-8") as fh:
                for r in loo:
                    fh.write(json.dumps(r) + "\n")
            out_path = None
    elif cmd == "plan":
        rows = rung_plan([float(t) for t in argv[3:]], float(argv[2]))
    else:
        print("unknown command: " + cmd)
        return 2
    if out_path is not None:
        with open(out_path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
    else:
        for r in rows:
            print(json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

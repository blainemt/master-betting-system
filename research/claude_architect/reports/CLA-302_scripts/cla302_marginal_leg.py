#!/usr/bin/env python3
"""CLA-302 corrected copy of the CLA-266 port: marginal effect of adding one leg (best quote).

STATUS: NOT EXECUTED. python3 is refused in the research runner, so this file was
written and desk-checked by reading it against the jq reference in
../CLA-266_scripts/ (core_vectors.jq, stage_a_rfq_marginal.jq, stage_b_leg_feed.jq,
stage_c_loo.jq). The findings are in desk_check_cla266_port.md beside this file.
Run the tests before any use:

    python3 -I test_cla302_marginal_leg.py -v          (from this folder)

Changes against ../CLA-266_scripts/cla266_marginal_leg.py (nothing else differs):

  1. jq_round(): exact C round() semantics (half away from zero). The old helper
     used floor(|x| * k + 0.5), which is wrong for one value (just under 0.5).
  2. leg_features(): the sport label is lower-cased before the scope test. The
     prewarm pool and the placer receipts write "NBA"; the tracker writes "nba".
     The jq reference compares lower-case names only, so a jq caller must apply
     ascii_downcase first. Without this every pool leg came out OUT_OF_SCOPE.
     The ledger label "cbb" (CLA-175/176 ticket-leg tables) is mapped to "ncaab",
     so those legs read NCAAB_EXCLUDED instead of OUT_OF_SCOPE.
  3. loo_leg(): an ask outside (0, 1) returns null fields instead of raising
     ZeroDivisionError.
  4. rfq_marginal(): a row with no quotes is skipped instead of raising ValueError.
  5. build_feed(): a tracker row with no "leg" key is skipped instead of raising
     TypeError in sorted().
  6. ticket_summary(): adds "exp_survival_is_partial" (true when a leg has no
     p_hat and is therefore left out of exp_survival).

Shadow only. Standard library, no database, no network, no orders, no RFQs.
The CLI prints JSON lines to stdout and writes no files:

    python3 -I cla302_marginal_leg.py feed <tracker.jsonl> <slot>
    python3 -I cla302_marginal_leg.py marginal      (stdin: {"base": [...], "cand": {...}, "f": 0.001525})
    python3 -I cla302_marginal_leg.py rfq <rfq_round1_results.json> <rfq_round2_results.json>

Leg input: {"leg", "ask", "bid", "series", "side", "sport", "game", "player"}
plus optional "twin_ask" / "twin_bid" (standard twin of a *PROT YES leg, same read).
"""
import json
import math
import sys

F_PRIOR = 0.001525       # $ per contract: median (quote - product of asks) at 20x+ posted, days before 2026-12-27
WIDE = 0.0505            # quote wider than 5c (plus float slack): CLA-125 width trap
MAKER_CHECK_ASK = 0.99   # GB-145 finding 3: the best maker may stop quoting
NEAR_CERTAIN = 0.97
KAPPA_FLOOR = 0.60       # leg buys under 0.6 log-payout per log-survival
EFF_FLOOR = 0.60         # same floor after the size credit is applied
PROT_LINE = 0.90
SAME_GAME_LN = 0.057     # marker for ONE same-game addition; never compound it over a ticket
P_LO, P_HI = 0.005, 0.995
LADDER = (5, 20, 100, 250, 500, 1000)
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "cfb", "mlb"}
PROT_SPORTS = {"nba", "nfl"}
REF_MAKER = "3bfc7aa4"
_CORE_PREFIX = ("KXNBA", "KXNHL", "KXNFL", "KXNCAAF", "KXNCAAMB", "KXMLB")
_TEAM = ("GAME", "SPREAD", "TOTAL", "MARGIN", "1H", "1Q", "1P", "WINNER", "ML")
_TAIL = ("TOTAL", "SPREAD", "MARGIN")


def jq_round(x, n=4):
    """jq `. * 10^n | round / 10^n`: C round(), half away from zero. None passes through.

    Python's built-in round() rounds half to even and must not be used here.
    """
    if x is None:
        return None
    if math.isnan(x) or math.isinf(x):
        return x
    k = 10.0 ** n
    y = abs(x) * k
    r = float(math.floor(y))
    if y - r >= 0.5:
        r += 1.0
    return math.copysign(r, x) / k


_r = jq_round


_SPORT_ALIAS = {"cbb": "ncaab"}   # CLA-175/176 ticket-leg tables write college basketball as "cbb"


def norm_sport(sport):
    """Lower-case sport label ("NBA" in the pool and receipts, "nba" in the tracker),
    with the ledger alias "cbb" mapped to "ncaab"."""
    if sport is None:
        return None
    s = str(sport).strip().lower()
    return _SPORT_ALIAS.get(s, s)


def _clip(p):
    return P_HI if p > P_HI else (P_LO if p < P_LO else p)


def _prod(values):
    out = 1.0
    for v in values:
        out *= v
    return out


def _median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return None
    return s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def leg_class(series, side):
    """CLA-176 class rule with one fix: the sport prefix KXMLB is reduced to KX first,
    because the moneyline token "ML" otherwise matches every MLB series."""
    if series.startswith("KXMLB"):
        series = "KX" + series[5:]
    if series.endswith("PROT") and side == "yes":
        return "PROT_YES"
    if any(tok in series for tok in _TEAM):
        if side == "no" and any(tok in series for tok in _TAIL):
            return "TAIL_NO"
        return "TOTAL_YES" if "TOTAL" in series else "TEAM_YES"
    return "PLAYER_NO" if side == "no" else "PLAYER_YES_STD"


def _quote_core(ask, bid, series, side, twin_ask=None, twin_bid=None):
    """Returns (mid, width, prot_yes, twin_mid, p, kappa, label), all unrounded."""
    mid = (ask + bid) / 2.0
    width = ask - bid
    prot_yes = series.endswith("PROT") and side == "yes"
    twin_mid = None
    if twin_ask is not None and twin_bid is not None and twin_bid > 0 and (twin_ask - twin_bid) <= WIDE:
        twin_mid = (twin_ask + twin_bid) / 2.0
    if prot_yes:
        p = None if twin_mid is None else _clip(min(twin_mid, ask))
    else:
        p = _clip(min(mid, ask))
    kappa = None
    if p is not None and 0.0 < ask < 1.0:
        kappa = math.log(ask) / math.log(p)
    if width > WIDE:
        label = "WIDE_QUOTE"
    elif ask >= MAKER_CHECK_ASK:
        label = "MAKER_CHECK"
    elif prot_yes and p is None:
        label = "PROT_TWIN_MISSING"
    elif prot_yes and ask >= PROT_LINE and twin_mid < PROT_LINE:
        # twin_mid cannot be None here: for a protected YES leg p is None exactly when twin_mid is None
        label = "PROT_TWIN_LT90"
    elif kappa is not None and kappa < KAPPA_FLOOR:
        label = "ADD_INEFFICIENT"
    else:
        label = "ADD_OK"
    return mid, width, prot_yes, twin_mid, p, kappa, label


def leg_features(leg):
    """Copy of `leg` plus the leg-level shadow fields (jq `legf`).

    The copy keeps the caller's "sport" spelling; only the scope test is case-blind.
    """
    ask, series, side = leg["ask"], leg["series"], leg["side"]
    sport = norm_sport(leg.get("sport"))
    mid, width, prot_yes, twin_mid, p, kappa, label = _quote_core(
        ask, leg["bid"], series, side, leg.get("twin_ask"), leg.get("twin_bid"))
    cls = leg_class(series, side)
    if sport not in CORE_SPORTS:
        block = "OUT_OF_SCOPE"
    elif sport == "ncaab":
        block = "NCAAB_EXCLUDED"
    elif cls == "PLAYER_YES_STD":
        block = "YES_PLAYER_NEEDS_PROT" if sport in PROT_SPORTS else "YES_PLAYER_NO_PROT_SERIES"
    else:
        block = None
    if prot_yes:
        p_src = None if twin_mid is None else "twin_mid"
    else:
        p_src = "mid"
    out = dict(leg)
    out.update({
        "mid": _r(mid), "width": _r(width), "cls": cls, "prot_yes": prot_yes,
        "twin_mid": _r(twin_mid), "p_hat": _r(p), "p_src": p_src, "kappa_mid": _r(kappa),
        "near_certain": ask >= NEAR_CERTAIN, "label": label, "kalshi_block": block,
    })
    return out


def credit(A, f):
    """Share of an added leg's log-odds the quote pays when the posted price is A and the floor is f."""
    return A / (A + f)


def ladder(feat, f=F_PRIOR):
    """Base-agnostic size table for one leg (uses the rounded p_hat, as the jq does)."""
    p = feat.get("p_hat")
    out = []
    for m in LADDER:
        A = 1.0 / m
        g = math.log((A + f) / (A * feat["ask"] + f))
        out.append({
            "base_posted": m, "credit": _r(A / (A + f)),
            "gain_hat_pct": _r(100.0 * (math.exp(g) - 1.0)), "breakeven_p": _r(math.exp(-g)),
            "eff": None if p is None else _r(g / (0.0 - math.log(p))),
        })
    return out


def floor_for_day(prior, same_day_diffs):
    """Shrunk floor: (median of today's earlier quote-minus-product values * n + prior) / (n + 1)."""
    d = list(same_day_diffs)
    if not d:
        return prior
    return (_median(d) * len(d) + prior) / (len(d) + 1.0)


def marginal_record(base, cand, f=F_PRIOR):
    """Shadow record for adding `cand` to the ticket `base` (jq `marg`). Refuses nothing.

    As in the jq, two legs whose "game" is both missing count as the same game.
    Give every leg a game key before calling.
    """
    if "label" not in cand:
        cand = leg_features(cand)
    A = _prod(l["ask"] for l in base)
    A2 = A * cand["ask"]
    same_game = any(l.get("game") == cand.get("game") for l in base)
    same_player = any(l.get("player") is not None and l.get("player") == cand.get("player") for l in base)
    g = math.log((A + f) / (A2 + f)) - (SAME_GAME_LN if same_game else 0.0)
    du = 0.0 - math.log(cand["ask"])
    p = cand.get("p_hat")
    eff = None if p is None else g / (0.0 - math.log(p))
    be = math.exp(-g)
    label = cand["label"]
    if label != "ADD_OK":
        action = label
    elif same_player:
        action = "SAME_PLAYER"
    elif same_game:
        action = "SAME_GAME_REQUOTE"
    elif eff is not None and eff < EFF_FLOOR:
        action = "SIZE_INEFFICIENT"
    else:
        action = "ADD_OK"
    return {
        "schema": "cla266.marginal.v1", "leg": cand.get("leg"), "base_legs": len(base),
        "base_posted": _r(1.0 / A), "f_used": f,
        "paid_before_hat": _r(1.0 / (A + f)), "paid_after_hat": _r((1.0 / (A + f)) * math.exp(g)),
        "credit_hat": _r(g / du) if du > 0 else None,
        "dln_posted": _r(du, 6), "dln_quote_hat": _r(g, 6),
        "naive_gain_pct": _r(100.0 * (1.0 / cand["ask"] - 1.0)),
        "gain_hat_pct": _r(100.0 * (math.exp(g) - 1.0)), "breakeven_p": _r(be),
        "p_hat": p, "dln_surv": None if p is None else _r(math.log(p), 6),
        "eff": _r(eff), "margin_pp": None if p is None else _r(100.0 * (p - be)),
        "same_game": same_game, "same_player": same_player, "leg_label": label, "action": action,
    }


def loo_leg(ask, base_posted, f):
    """Post-mortem view of one placed leg: the rest of its ticket is the base (Stage C).

    Stage C only scores asks in [0.80, 0.995). An ask outside (0, 1) has no log
    payout to credit, so every field comes back None.
    """
    if not (0.0 < ask < 1.0) or base_posted <= 0:
        return {"credit_hat": None, "gain_hat_pct": None, "naive_gain_pct": None,
                "breakeven_p": None, "size_label": None}
    Ab = 1.0 / base_posted
    g = math.log((Ab + f) / (Ab * ask + f))
    du = 0.0 - math.log(ask)
    c = g / du
    return {
        "credit_hat": _r(c), "gain_hat_pct": _r(100.0 * (math.exp(g) - 1.0)),
        "naive_gain_pct": _r(100.0 * (1.0 / ask - 1.0)), "breakeven_p": _r(math.exp(-g)),
        "size_label": "SIZE_INEFFICIENT" if c < EFF_FLOOR else "SIZE_OK",
    }


def ticket_summary(legs, f=F_PRIOR):
    """Ticket-level fields from leg_features records. Not part of the jq reference.

    exp_survival multiplies only the legs that have a p_hat. When
    exp_survival_is_partial is true it overstates survival and must not be read
    as the ticket's survival.
    """
    A = _prod(l["ask"] for l in legs)
    known = [l["p_hat"] for l in legs if l.get("p_hat") is not None]
    return {
        "n_legs": len(legs), "posted": _r(1.0 / A), "paid_hat": _r(1.0 / (A + f)),
        "credit_at_size": _r(credit(A, f)),
        "exp_survival": _r(_prod(known), 6) if known else None,
        "legs_without_p_hat": len(legs) - len(known),
        "exp_survival_is_partial": len(known) != len(legs),
        "paid_cap_at_eff_floor": _r((1.0 - EFF_FLOOR) / f),
    }


def dabble_swap(slip, cand):
    """Replace the weakest of exactly 16 Dabble legs with `cand` (jq `dswap`). Legs: {id, player, p, dec}.

    The jq returns {"error": ...} for any other slip length; this raises ValueError.
    """
    if len(slip) != 16:
        raise ValueError("slip must have exactly 16 legs")
    w = min(slip, key=lambda l: l["p"])
    dup = any(l["player"] == cand["player"] for l in slip if l["id"] != w["id"])
    S = _prod(l["p"] for l in slip)
    if dup:
        action = "REJECT_SAME_PLAYER"
    elif cand["p"] <= w["p"]:
        action = "KEEP"
    else:
        action = "SWAP"
    return {
        "schema": "cla266.dabble_swap.v1", "n_legs": 16, "out_leg": w["id"], "in_leg": cand["id"],
        "p_out": w["p"], "p_in": cand["p"],
        "dln_surv": _r(math.log(cand["p"] / w["p"]), 6), "dln_payout": _r(math.log(cand["dec"] / w["dec"]), 6),
        "slip_survival_before": _r(S, 6), "slip_survival_after": _r(S * cand["p"] / w["p"], 6),
        "same_player_conflict": dup, "action": action,
    }


def _sec(ts):
    h, mi, s = (int(x) for x in ts[11:19].split(":"))
    return h * 3600 + mi * 60 + s


def _side_px(leg):
    if leg["side"] == "yes":
        return leg["yes_ask"], leg["yes_bid"]
    return leg["no_ask"], leg["no_bid"]


def _game(leg):
    return leg["event_ticker"].split("-")[1][7:]


def _ref_px(row):
    px = [q["px"] for q in row["qs"] if q["mk"] == REF_MAKER]
    return min(px) if px else None


def _interp(bases, t, fn):
    lo = [b for b in bases if b["t"] <= t]
    hi = [b for b in bases if b["t"] > t]
    lo = lo[-1] if lo else None
    hi = hi[0] if hi else None
    if lo is None:
        return fn(hi)
    if hi is None:
        return fn(lo)
    a, b = fn(lo), fn(hi)
    if a is None or b is None:
        return None
    return a + (b - a) * (t - lo["t"]) / (hi["t"] - lo["t"])


def rfq_marginal(round1_rows, round2_rows):
    """Stage A: measured credit of each GB-145 RFQ variant against the base re-quotes.

    credit_time uses the base best price interpolated in time (the GB-145 definition);
    credit_drift uses the base quote-to-posted ratio, so base-leg ask drift cancels.
    A row with no quotes is skipped (none of the 40 rows on disk is empty).
    """
    rows = []
    for rnd, src in ((1, round1_rows), (2, round2_rows)):
        for r in src:
            x = dict(r)
            x["round"] = rnd
            x["t"] = _sec(r["ts_pt"])
            x["qs"] = [{"mk": q["creator_id"][0:8], "px": 1.0 - float(q["no_bid_dollars"])} for q in r["quotes"]]
            if not x["qs"]:
                continue
            x["best"] = min(x["qs"], key=lambda q: q["px"])
            x["base"] = "+" not in r["name"]
            x["posted_prod"] = _prod(_side_px(l)[0] for l in r["legs"])
            rows.append(x)
    bases = sorted((x for x in rows if x["base"]), key=lambda x: x["t"])
    out = []
    if not bases:
        return out
    for v in rows:
        if v["base"]:
            continue
        bg = [_game(l) for l in v["legs"][0:4]]
        add = []
        for l in v["legs"][4:]:
            a, b = _side_px(l)
            series = l["ticker"].split("-")[0]
            mid, width, py, _tm, p, k, label = _quote_core(a, b, series, l["side"])
            add.append({
                "tk": l["ticker"], "ser": series, "side": l["side"], "game": _game(l), "ask": a, "bid": b,
                "width": _r(width), "mid": _r(mid), "prot_yes": py, "p_hat": _r(p), "kappa_mid": _r(k),
                "same_game": _game(l) in bg, "in_scope": l["ticker"].startswith(_CORE_PREFIX), "label": label,
            })
        if not add:
            continue
        pa = _prod(x["ask"] for x in add)
        px = v["best"]["px"]
        bpx = _interp(bases, v["t"], lambda b: b["best"]["px"])
        rb = math.exp(_interp(bases, v["t"], lambda b: math.log(b["best"]["px"] / b["posted_prod"])))
        rv = px / v["posted_prod"]
        rp = _ref_px(v)
        rbp = _interp(bases, v["t"], _ref_px)
        out.append({
            "schema": "cla266.rfq_marginal.v1", "name": v["name"], "round": v["round"],
            "hms": v["ts_pt"][11:19], "t": v["t"], "n_add": len(add), "added": add,
            "add_ask_prod": _r(pa), "base_posted": _r(1.0 / (v["posted_prod"] / pa)),
            "n_quotes": len(v["qs"]), "best_px": _r(px), "best_maker": v["best"]["mk"],
            "best_mult": _r(1.0 / px), "raw_best_yes_price": v.get("best_yes_price"),
            "base_px_interp": _r(bpx), "marginal_ratio": _r(bpx / px), "naive_ratio": _r(1.0 / pa),
            "credit_time": _r(bpx / px * pa), "rho_base": _r(rb), "rho_v": _r(rv),
            "credit_drift": _r(rb / rv), "ref_present": rp is not None,
            "credit_ref": None if (rp is None or rbp is None) else _r(rbp / rp * pa),
            "same_game": any(x["same_game"] for x in add), "in_scope": all(x["in_scope"] for x in add),
            "max_width": max(x["width"] for x in add), "max_ask": max(x["ask"] for x in add),
            "labels": [x["label"] for x in add],
        })
    return out


def build_feed(tracker_rows, f=F_PRIOR):
    """Stage B: one cla266.leg_feed.v1 row per leg from forward-tracker rows of ONE slot."""
    latest = {}
    for r in tracker_rows:
        k = r.get("leg")
        if k is None:
            continue
        if k not in latest or (r.get("logged_at") or "") >= (latest[k].get("logged_at") or ""):
            latest[k] = r
    out = []
    for k in sorted(latest):
        r = latest[k]
        ask, bid = r.get("ask"), r.get("bid")
        if ask is None or bid is None or not (0 < ask <= 1):
            continue
        ticker = r["ticker"]
        series = ticker.split("-")[0]
        feat = leg_features({
            "schema": "cla266.leg_feed.v1", "asof": r.get("logged_at"), "slot": r.get("slot"),
            "leg": r.get("leg"), "ticker": ticker, "side": r.get("side"), "sport": r.get("sport"),
            "series": series, "game": r.get("game_id"), "teams": r.get("teams"), "tip": r.get("tip"),
            "player": r.get("player"), "market": r.get("market"), "threshold": r.get("threshold"),
            "ask": ask, "bid": bid, "cal_p": r.get("cal_p"), "injury": r.get("injury"),
        })
        if feat["kalshi_block"] == "OUT_OF_SCOPE":
            continue
        needs_prot = feat["kalshi_block"] == "YES_PLAYER_NEEDS_PROT"
        p = feat["p_hat"]
        feat.update({
            "f_used": f, "f_src": "prior_wf_median",
            "naive_gain_pct": _r(100.0 * (1.0 / ask - 1.0)), "dln_posted": _r(0.0 - math.log(ask)),
            "dln_surv": None if p is None else _r(math.log(p)),
            "prot_ticker": (series + "PROT-" + ticker[len(series) + 1:]) if needs_prot else None,
            "twin_mid_lt90": (feat["mid"] < PROT_LINE) if needs_prot else None,
            "ladder": ladder(feat, f),
        })
        out.append(feat)
    return out


def _main(argv):
    if len(argv) >= 4 and argv[1] == "feed":
        rows = []
        with open(argv[2]) as fh:
            for line in fh:
                if argv[3] in line:
                    r = json.loads(line)
                    if r.get("slot") == argv[3]:
                        rows.append(r)
        for rec in build_feed(rows):
            print(json.dumps(rec))
    elif len(argv) >= 2 and argv[1] == "marginal":
        payload = json.load(sys.stdin)
        print(json.dumps(marginal_record(payload["base"], payload["cand"], payload.get("f", F_PRIOR))))
    elif len(argv) >= 4 and argv[1] == "rfq":
        with open(argv[2]) as fa, open(argv[3]) as fb:
            for rec in rfq_marginal(json.load(fa), json.load(fb)):
                print(json.dumps(rec))
    else:
        print("usage: cla302_marginal_leg.py feed <tracker.jsonl> <slot> | marginal | rfq <round1.json> <round2.json>")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv))

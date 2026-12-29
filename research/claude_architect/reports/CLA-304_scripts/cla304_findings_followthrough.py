#!/usr/bin/env python3
"""CLA-304: follow-through on the CLA-267 GB-145 "Findings" rule engine (shadow only).

STATUS: NOT EXECUTED. python3 was refused in the authoring session (2026-12-27), so
this file has never run. The executed reference is the set of jq stage programs
s0..s8 beside this file; this module is a port of them, and the test file asserts
parity with their stored outputs (fwd_shadow.jsonl, chord_trim.jsonl, waves.jsonl,
nested_fwd.jsonl, res_s0.json, res_s6b.json, res_s7.json). Run the tests first.

What v4 adds to cla267_findings_shadow.v3:
  * receipt adapter that copies a whitelist of pre-bet fields only (stage s1)
  * holdout guard: slates on or after HOLDOUT_FROM keep every outcome field null
  * leg_class is side-aware: NO on a *PROT series is `prot_no` (v3 called it prot_yes)
  * quote width in integer cents (0.87/0.82 and 0.92/0.87 are both 5 cents)
  * named-rung check (rung_named, rung_self -> RUNG_NOT_NAMED)
  * PLAYER_NO_LEG count (standing rule: no player NO ceiling traps)
  * return_per_dollar_at_ask / return_per_dollar_at_mid per ticket
  * ladder check per wave: elasticity to the previous rung, LADDER_DOMINATED, LADDER_FLAT
  * chord trim: price a trimmed ticket off the previous rung of the same wave (stage s8)

Reads JSONL / JSON extracts only. Never opens a database, never calls an API, never
places an order or an RFQ. Standard library only.

Usage:
  python3 -I cla304_findings_followthrough.py forward <rc.jsonl> [out.jsonl]
  python3 -I cla304_findings_followthrough.py ladder-replay <obs.jsonl>
  python3 -I cla304_findings_followthrough.py selftest
"""
import json
import math
import re
import sys
from collections import defaultdict

SCHEMA = "cla304_findings_shadow.v4"
FEED = "GB145-FINDINGS"
B_FROZEN = (0.14911780613018039, 0.28440204825143955, 0.40730584549206184)   # s0: 344 tickets, <= Dec 26 6:52 PM PT
B_WF_DEC26 = (0.1599, 0.2694, 0.4225)                                         # CLA-267 walk_forward<2026-12-26
CURVE_SRC = "frozen<=2026-12-26T18:52"
KNOTS = (math.log(20), math.log(300), math.log(3000))
NAMED_RUNGS = (50, 100, 250, 500, 1000)
CORE_SPORTS = ("nba", "nfl", "nhl", "cbb", "cfb", "mlb")
HOLDOUT_FROM = "2026-12-27"      # results for slates on or after this date stay sealed
ASK_CAP = 0.985
PROT_BAND = 0.95
MARGIN = 0.08
MIN_OVER = 1.05
WIDE_CENTS = 5
FLAT_ELASTICITY = 0.25
MIN_DU = 0.01                    # smallest log-posted gap for an elasticity
DOM_DU = 0.05                    # smallest log-posted gap for a dominance call
BLOCKED_SUFFIXES = (".db", ".sqlite", ".sqlite3", "-wal", "-shm")
PROP_RE = re.compile(r"^KX(NBA|NFL|NHL|MLB|NCAAMB|NCAAF)(PTS|REB|AST|3PT|PRA|STL|BLK|STOCK|2D|3D|"
                     r"PASSYDS|PASSTDS|PASSINT|REC|RECYDS|RSHYDS|RRYDS|TD|GOAL|SOG|KS|HITS|HR|TB)")
RUNG_TAG_RE = re.compile(r"_[0-9]+X$")
RUNG_LAB_RE = re.compile(r"_([0-9]+)X$")
FAMILY_RE = re.compile(r"_?[0-9]+[A-Za-z]?X?[A-Za-z]?$")
OUTCOME_KEY_RE = re.compile(r"result|outcome|settle|revenue|won|grade|missed|pnl", re.I)
# stage s1 whitelist: receipt key -> ticket key, and receipt leg key -> leg key
RECEIPT_TOP = (("slate_date", "day"), ("ts_pt", "ts"), ("market_ticker", "mt"), ("posted_mult", "posted_logged"),
               ("target_multiple", "target"), ("fill_multiple", "fm"), ("stake", "stake"), ("contracts", "contracts"),
               ("protected_picks", "pp"), ("under_target", "ut"), ("prebet_audit_verdict", "audit"),
               ("collection", "coll"))
RECEIPT_LEG = (("ticker", "t"), ("side", "s"), ("side_ask", "a"), ("side_bid", "b"), ("series", "ser"),
               ("sport", "sp"), ("game_key", "g"), ("player", "pl"), ("protected", "prot"), ("start_utc", "st"),
               ("phase", "ph"), ("kind", "k"), ("leg_type", "lt"), ("model_p", "mp"))


class HoldoutError(ValueError):
    """Raised when a caller asks for an outcome field on a sealed slate."""


# ---------------------------------------------------------------- io and numeric helpers
def safe_path(path):
    low = str(path).lower()
    if low.endswith(BLOCKED_SUFFIXES) or "box-store-snap" in low:
        raise ValueError("refusing database-like path: %s" % path)
    return path


def read_jsonl(path):
    with open(safe_path(path), "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def jq_round(x):
    """C round(): halves away from zero, as jq does. Python's round() is banker's rounding."""
    if x >= 0:
        f = math.floor(x)
        return f + 1 if (x - f) >= 0.5 else f
    c = math.ceil(x)
    return c - 1 if (c - x) >= 0.5 else c


def r4(x):
    return jq_round(x * 10000) / 10000


def r2(x):
    return jq_round(x * 100) / 100


def _nsum(xs):
    """Plain left-to-right float sum (jq `add`). Python 3.12+ sum() is compensated, so it is not used."""
    s = 0.0
    for x in xs:
        s += x
    return s


def price6(p):
    return jq_round(p * 1000000) / 1000000


# ---------------------------------------------------------------- price curve
def markup(u, b=B_FROZEN):
    return max(u - KNOTS[0], 0) * b[0] + max(u - KNOTS[1], 0) * b[1] + max(u - KNOTS[2], 0) * b[2]


def tick(p):
    return 0.0001 if p < 0.00995 else 0.001


def grid(p):
    """Buyer price rounded up to the fill grid. Mirrors the jq exactly: no 6-decimal clean-up,
    so values such as 0.0018000000000000002 appear (CLA-267 rounded to 6 decimals)."""
    t = tick(p)
    return math.ceil((p / t) - 0.000001) * t


def p_hat(u, resid=0.0, b=B_FROZEN):
    return grid(math.exp(0 - (u - markup(u, b) - resid)))


def _solve3(mat, vec):
    m = [mat[r][:] + [vec[r]] for r in range(3)]
    for i in range(3):
        piv = m[i][i]
        m[i] = [v / piv for v in m[i]]
        snap = [row[:] for row in m]
        for j in range(3):
            if j != i:
                f = snap[j][i]
                m[j] = [snap[j][c] - f * snap[i][c] for c in range(4)]
    return [m[i][3] for i in range(3)]


def hinges(u):
    return [max(u - k, 0) for k in KNOTS]


def load_panel(obs_path):
    """Stage s0 filter: core-sport tickets with every leg ask known (344 rows through Dec 26)."""
    rows = []
    for r in read_jsonl(obs_path):
        if r.get("src") == "gb145" or r.get("all_core") is not True or r.get("n") is None:
            continue
        if r.get("n_priced") != r.get("n") or r.get("A") is None or r.get("day") is None:
            continue
        if not (r.get("P") or 0) > 0:
            continue
        u = 0 - math.log(r["A"])
        rows.append({"day": r["day"], "src": r.get("src"), "tag": r.get("tag"), "u": u,
                     "y": math.log(r["P"] / r["A"]), "x": hinges(u)})
    return rows


def fit_curve(rows):
    """OLS of y = ln(P/A) on the three hinges, no intercept, ridge 1e-6 (stage s0)."""
    mat = [[_nsum(r["x"][i] * r["x"][j] for r in rows) + (0.000001 if i == j else 0) for j in range(3)]
           for i in range(3)]
    vec = [_nsum(r["x"][i] * r["y"] for r in rows) for i in range(3)]
    return tuple(_solve3(mat, vec))


# ---------------------------------------------------------------- leg features
def sport_of(series):
    s = series or ""
    for pre, sp in (("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"),
                    ("KXNCAAMB", "cbb"), ("KXNCAAB", "cbb"), ("KXNCAAF", "cfb")):
        if s.startswith(pre):
            return sp
    return "other"


def leg_class(series, side):
    """Side-aware: a NO leg on a *PROT series is prot_no (CLA-267 labelled it prot_yes)."""
    s = series or ""
    if "PROT" in s:
        return "prot_yes" if side == "yes" else "prot_no"
    if "TEAMTOTAL" in s:
        return "team_total"
    if "TOTAL" in s:
        return "game_total"
    if "SPREAD" in s:
        return "spread"
    if re.search(r"GAME|1H|RACE|WINMARGIN", s):
        return "moneyline"
    return "prop_yes" if side == "yes" else "prop_no"


def band(ask):
    for hi, name in ((0.85, "<85"), (0.90, "85-90"), (0.93, "90-93"), (0.95, "93-95"), (0.97, "95-97")):
        if ask < hi:
            return name
    return "97+"


def width_cents(ask, bid):
    """Quote width in whole cents; None when there is no usable bid."""
    if bid is None or not bid > 0:
        return None
    return jq_round((ask - bid) * 100)


def kappa_mid(ask, bid):
    wc = width_cents(ask, bid)
    if wc is None or not wc < WIDE_CENTS or not bid <= ask or not ask < 1:
        return None
    mid = (ask + bid) / 2
    return r4(math.log(ask) / math.log(mid))


def leg_rule_flags(series, side, ask, bid=None, role="core"):
    """Standing-rule and quote flags for one leg, in the order stage s2 emits them.
    Note: unlike v3, a YES prop in a sport with no *PROT series is also PROT_MISSING here."""
    ser = series or ""
    cls = leg_class(ser, side)
    sp = sport_of(ser)
    prop = bool(PROP_RE.search(ser))
    wc = width_cents(ask, bid)
    flags = []
    if cls == "prot_yes" and ask < PROT_BAND:
        flags.append("PROT_YES_BELOW_95")
    if side == "yes" and "PROT" not in ser and prop:
        flags.append("PROT_MISSING")
    if side == "no" and prop:
        flags.append("PLAYER_NO_LEG")
    if sp == "other":
        flags.append("NON_CORE_SPORT")
    if sp == "cbb":
        flags.append("NCAAB_KALSHI_POOL_EXCLUDED")
    if ask >= ASK_CAP:
        flags.append("SURPLUS_ASK_985" if role == "surplus" else "CORE_ASK_985")
    if wc is not None and wc >= WIDE_CENTS:
        flags.append("WIDE_QUOTE")
    return flags


def rung_named(target, named=NAMED_RUNGS):
    return any(target == r for r in named)


def rung_self(target, posted):
    """True when the logged target is the ticket's own posted multiple (not a rung)."""
    return abs((target / posted) - 1) < 0.002


# ---------------------------------------------------------------- R1' trim (curve + residual)
def _leg_key(l):
    return l["t"] + ":" + l["s"]


def trim_to_rung(legs, price, rung, b=B_FROZEN, margin=MARGIN, min_over=MIN_OVER):
    """legs: dicts with t, s, a. Drop highest ask first while the predicted price of the
    shorter ticket still clears rung * (1 + margin). Mirrors `trim` in stage s2."""
    u = 0 - _nsum(math.log(l["a"]) for l in legs)
    if math.exp(u) < rung * 0.999999:
        return {"valid": False, "n_surplus": 0, "surplus": [], "p_hat_after": None, "gain": None}
    res = math.log(price) + u - markup(u, b)
    over = (1 / price) / rung
    uk, stopped, drop = u, over < min_over, []
    for l in sorted(legs, key=lambda l: (0 - l["a"], l["t"])):
        u2 = uk + math.log(l["a"])
        if not stopped and (1 / p_hat(u2, res, b)) >= rung * (1 + margin) * 0.999999:
            drop.append(_leg_key(l))
            uk = u2
        else:
            stopped = True
    return {"valid": True, "n_surplus": len(drop), "surplus": drop,
            "p_hat_after": p_hat(uk, res, b) if drop else price, "gain": r4(math.exp(u - uk))}


# ---------------------------------------------------------------- waves and the ladder check
def wave_key(tag, ts):
    """Stage s2 key: tag without its trailing _NNNX rung label, plus date and clock hour.
    A wave that straddles an hour boundary is split; family_key + within_minutes is the safer form."""
    if RUNG_TAG_RE.search(tag):
        return RUNG_TAG_RE.sub("", tag) + "|" + ts[0:13]
    return tag


def family_key(tag):
    """Stage s7 key for older tag styles (D17_LAD_250, K10a, GB500b, D26_80_100X)."""
    return FAMILY_RE.sub("", tag or "", count=1)


def minutes_of(ts):
    return int(ts[11:13]) * 60 + int(ts[14:16])


def same_family_wave(a, b, max_minutes=60):
    """Documented 60-minute variant: same family, same calendar date, a placed before b, gap <= max_minutes."""
    return (family_key(a["tag"]) == family_key(b["tag"]) and a["ts"][0:10] == b["ts"][0:10]
            and a["ts"][0:19] < b["ts"][0:19] and (minutes_of(b["ts"]) - minutes_of(a["ts"])) <= max_minutes
            and a.get("tk", a["tag"]) != b.get("tk", b["tag"]))


def ladder_check(r, rows):
    """r and rows: dicts with ticket_id, wave, as_of, price and _u (ln posted multiple).
    A rung is dominated when an earlier, shorter rung of the same wave already filled within
    one tick of this rung's price: same payout, lower chance."""
    # "earlier" means an earlier whole second: tickets stamped inside one second are simultaneous
    prior = [s for s in rows if s["wave"] == r["wave"] and s["as_of"][0:19] < r["as_of"][0:19]]
    dom = sorted((s for s in prior if (s["_u"] + DOM_DU) < r["_u"]
                  and r["price"] >= (s["price"] - tick(s["price"]) - 0.0000001)), key=lambda s: s["_u"])
    prev = sorted((s for s in prior if s["_u"] < r["_u"]), key=lambda s: s["_u"])
    d = dom[0] if dom else None
    pv = prev[-1] if prev else None
    el = None
    if pv is not None and (r["_u"] - pv["_u"]) > MIN_DU:
        el = r4(math.log(pv["price"] / r["price"]) / (r["_u"] - pv["_u"]))
    flag = "LADDER_DOMINATED" if d is not None else ("LADDER_FLAT" if el is not None and el < FLAT_ELASTICITY else None)
    return {"prev_rung": pv["ticket_id"] if pv is not None else None, "elasticity": el,
            "dominated_by": d["ticket_id"] if d is not None else None,
            "lower_rung_price": d["price"] if d is not None else None,
            "win_chance_ratio": r4(math.exp(r["_u"] - d["_u"])) if d is not None else None}, flag


def chord_trim(r, pv, margin=MARGIN, min_over=MIN_OVER):
    """Stage s8. r, pv: dicts with tag, P, u, rung, stake, legs[{t,s,a}]. The trimmed price is read
    off the straight line between the previous rung and this quote in (ln posted, ln price);
    it never extrapolates below the previous rung."""
    if pv is None or (r["u"] - pv["u"]) <= MIN_DU:
        return {"tag": r["tag"], "chord": False, "n_surplus": 0, "surplus": [], "p_hat_after": r["P"],
                "gain": 1, "stake": r.get("stake")}
    over = (1 / r["P"]) / r["rung"]
    sl = (math.log(r["P"]) - math.log(pv["P"])) / (r["u"] - pv["u"])
    uk, stopped, drop = r["u"], over < min_over, []
    for l in sorted(r["legs"], key=lambda l: (0 - l["a"], l["t"])):
        u2 = uk + math.log(l["a"])
        ph = grid(math.exp(math.log(pv["P"]) + (u2 - pv["u"]) * sl))
        if not stopped and u2 >= pv["u"] and (1 / ph) >= r["rung"] * (1 + margin) * 0.999999:
            drop.append(_leg_key(l))
            uk = u2
        else:
            stopped = True
    return {"tag": r["tag"], "chord": True, "prev": pv["tag"], "slope": r4(0 - sl), "n_surplus": len(drop),
            "surplus": drop,
            "p_hat_after": grid(math.exp(math.log(pv["P"]) + (uk - pv["u"]) * sl)) if drop else r["P"],
            "gain": r4(math.exp(r["u"] - uk)), "stake": r.get("stake")}


# ---------------------------------------------------------------- receipt adapter and holdout guard
def is_sealed(slate_date):
    return slate_date is None or slate_date >= HOLDOUT_FROM


def ticket_from_receipt(rec, extra_fields=()):
    """Stage s1: copy the whitelist of pre-bet fields from one data/real_bets receipt.
    Returns None for a receipt that was not placed. Raises HoldoutError if the caller asks
    for any outcome-like field on a slate on or after HOLDOUT_FROM (or with no slate date)."""
    if rec.get("placed") is not True or rec.get("fill_multiple") is None:
        return None
    day = rec.get("slate_date")
    for k in extra_fields:
        if OUTCOME_KEY_RE.search(k) and is_sealed(day):
            raise HoldoutError("outcome field %r requested for sealed slate %r" % (k, day))
    tag = rec.get("tag")
    if tag is None or tag is False:
        tag = rec.get("ticket_id")
    out = {"tag": tag}
    for src, dst in RECEIPT_TOP:
        out[dst] = rec.get(src)
    out["P"] = 1 / rec["fill_multiple"]
    out["legs"] = [{dst: leg.get(src) for src, dst in RECEIPT_LEG} for leg in (rec.get("legs") or [])]
    for k in extra_fields:
        out[k] = rec.get(k)
    return out


def is_forward(t):
    """The forward set of this brief: late Dec 26 tickets and every Dec 27 ticket."""
    return str(t.get("tag") or "").startswith("D26LATE") or t.get("day") == "2026-12-27"


# ---------------------------------------------------------------- shadow rows (schema v4)
def shadow_ticket_v4(t, b=B_FROZEN, named=NAMED_RUNGS, margin=MARGIN, curve_src=CURVE_SRC):
    """One shadow row from one stage-s1 ticket. The row carries `_u` for the ladder pass;
    forward() fills `ladder`, appends the ladder flag and removes `_u`."""
    target, day, ts, tag = t["target"], t.get("day"), t.get("ts"), t["tag"]
    P = price6(t["P"])
    L = []
    for l in t["legs"]:
        l = dict(l)
        if l.get("ser") is None:
            l["ser"] = l["t"].split("-")[0]
        L.append(l)
    u = 0 - _nsum(math.log(l["a"]) for l in L)
    res = math.log(P) + u - markup(u, b)
    reach = math.exp(u) >= target * 0.999999
    over = (1 / P) / target
    self_ = rung_self(target, math.exp(u))
    nm = rung_named(target, named)
    t0 = trim_to_rung(L, P, target, b, 0)
    t8 = trim_to_rung(L, P, target, b, margin)
    sur = set(t8["surplus"])
    legs = []
    for l in L:
        a, bid, ser, side = l["a"], l.get("b"), l["ser"], l["s"]
        mid = (a + bid) / 2 if (bid is not None and bid > 0) else None
        wc = jq_round((a - bid) * 100) if mid is not None else None
        role = "surplus" if _leg_key(l) in sur else "core"
        fl = leg_rule_flags(ser, side, a, bid, role)
        legs.append({"ticker": l["t"], "side": side, "sport": sport_of(ser), "cls": leg_class(ser, side),
                     "is_prot": "PROT" in ser, "player": l.get("pl"), "game": l.get("g"), "ask": a, "bid": bid,
                     "mid": r4(mid) if mid is not None else None, "width_c": wc, "band": band(a),
                     "kappa_mid": (r4(math.log(a) / math.log(mid))
                                   if (wc is not None and wc < WIDE_CENTS and bid <= a and a < 1) else None),
                     "p_hit_shadow": r4(min(a, mid)) if mid is not None else None,
                     "role": role, "flags": fl,
                     "kalshi_action": ("BLOCK" if "SURPLUS_ASK_985" in fl
                                       else ("DROP_SURPLUS" if role == "surplus" else "KEEP")),
                     "dabble_action": "USE_P_HIT_ONLY", "outcome": None})
    per_game = defaultdict(int)
    for l in legs:
        per_game[l["game"]] += 1
    mp = math.exp(_nsum(math.log(l["p_hit_shadow"] if l["p_hit_shadow"] is not None else l["ask"]) for l in legs))
    tf = []
    if res > 0.30:
        tf.append("QUOTE_DEAR")
    if res < (0 - 0.30):
        tf.append("QUOTE_CHEAP")
    if t.get("pp") is False:
        tf.append("PROTECTED_PICKS_OFF")
    if (not nm) or self_:
        tf.append("RUNG_NOT_NAMED")
    if not reach:
        tf.append("RUNG_UNREACHABLE")
    if reach and over < 0.95:
        tf.append("SHORT_OF_RUNG")      # builder: add a leg from a different player or game, never a tighter rung
    if t8["n_surplus"] > 0:
        tf.append("TRIM_AVAILABLE")
    flag_counts, cls_counts = defaultdict(int), defaultdict(int)
    for l in legs:
        cls_counts[l["cls"]] += 1
        for f in l["flags"]:
            flag_counts[f] += 1
    widths = [l["width_c"] for l in legs if l["width_c"] is not None]
    stake = t.get("stake")
    phases = [l.get("ph") for l in L]
    return {"schema": SCHEMA, "feed": FEED, "shadow_only": True, "ticket_id": tag, "market_ticker": t.get("mt"),
            "as_of": ts, "slate_date": day, "sealed_outcomes": bool(day is None or day >= HOLDOUT_FROM),
            "wave": wave_key(tag, ts), "_u": u,
            "n_legs": len(L), "n_games": len(per_game), "max_per_game": max(per_game.values()) if per_game else None,
            "ask_product": math.exp(0 - u), "posted_multiple": r4(math.exp(u)), "posted_logged": t.get("posted_logged"),
            "price": P, "gross_multiple": r4(1 / P), "stake_usd": stake,
            "payout_usd": r2(stake / P) if stake is not None else None,
            "rung": target, "rung_named": nm, "rung_self": self_, "rung_valid": reach, "over_ratio": r4(over),
            "curve_b": [r4(x) for x in b], "curve_src": curve_src, "resid": r4(res),
            "y_ask_product": r4(math.log(P) + u), "mid_product": mp, "fair_multiple_at_mid": r4(1 / mp),
            "return_per_dollar_at_ask": r4(math.exp(0 - u) / P), "return_per_dollar_at_mid": r4(mp / P),
            "n_two_sided": sum(1 for l in legs if l["mid"] is not None),
            "max_leg_width_c": max(widths) if widths else None,
            "n_kappa": sum(1 for l in legs if l["kappa_mid"] is not None),
            "trim": {"margin": margin, "n_surplus": t8["n_surplus"], "surplus_tickers": t8["surplus"],
                     "p_hat_after": t8["p_hat_after"], "win_chance_gain": t8["gain"],
                     "payout_after_usd": (r2(stake / t8["p_hat_after"])
                                          if (stake is not None and t8["p_hat_after"] is not None) else None),
                     "requote_price": None, "requote_reached_rung": None},
            "trim_margin0": {"n_surplus": t0["n_surplus"], "p_hat_after": t0["p_hat_after"],
                             "win_chance_gain": t0["gain"]},
            "protected_picks": t.get("pp"), "prebet_audit_verdict": t.get("audit"),
            "leg_flag_counts": dict(flag_counts), "cls_counts": dict(cls_counts), "ticket_flags": tf,
            "legs": legs, "placed": True, "result": None, "revenue_usd": None, "graded_at_pt": None,
            # v3 fields the jq rows do not carry (kept so v3 readers do not break)
            "pregame_all": (all(p == "pregame" for p in phases) if phases and all(p is not None for p in phases) else None),
            "quotes": None, "n_quotes_received": None,
            "surcharge_test": {"leg": None, "y_base": [], "y_with": [], "result": None}}


def forward(rc_path, select=is_forward, b=B_FROZEN):
    """Stage s2 end to end: shadow rows for the selected tickets, with the ladder pass."""
    rows = [shadow_ticket_v4(t, b) for t in read_jsonl(rc_path) if select(t)]
    out = []
    for r in rows:
        lad, flag = ladder_check(r, rows)
        row = dict(r, ladder=lad, ticket_flags=list(r["ticket_flags"]) + ([flag] if flag else []))
        del row["_u"]
        out.append(row)
    return out


def chord_trims(rc_path, select=is_forward, margin=MARGIN):
    """Stage s8 end to end."""
    R = []
    for t in read_jsonl(rc_path):
        if not select(t):
            continue
        R.append({"tag": t["tag"], "ts": t["ts"], "wave": wave_key(t["tag"], t["ts"]), "P": price6(t["P"]),
                  "rung": t["target"], "stake": t.get("stake"),
                  "legs": [{"t": l["t"], "s": l["s"], "a": l["a"]} for l in t["legs"]],
                  "u": 0 - _nsum(math.log(l["a"]) for l in t["legs"])})
    out = []
    for r in R:
        prev = sorted((s for s in R if s["wave"] == r["wave"] and s["ts"][0:19] < r["ts"][0:19] and s["u"] < r["u"]),
                      key=lambda s: s["u"])
        out.append(chord_trim(r, prev[-1] if prev else None, margin))
    return out


def block_summary(rows):
    """Subset of stage s6b for one block of shadow rows."""
    n = len(rows)
    if not n:
        return {"n": 0}
    ok = [r for r in rows if r["rung_valid"]]
    return {"n": n, "mae_curve": r4(_nsum(abs(r["resid"]) for r in rows) / n),
            "mae_askprod": r4(_nsum(abs(r["y_ask_product"]) for r in rows) / n),
            "bias_curve": r4(_nsum(r["resid"] for r in rows) / n),
            "dear": sum(1 for r in rows if r["resid"] > 0.30), "cheap": sum(1 for r in rows if r["resid"] < -0.30),
            "named": sum(1 for r in rows if r["rung_named"] and not r["rung_self"]),
            "unreachable": n - len(ok), "short": sum(1 for r in ok if r["over_ratio"] < 0.95),
            "near": sum(1 for r in ok if 0.95 <= r["over_ratio"] < 1.05),
            "over": sum(1 for r in ok if r["over_ratio"] >= 1.05),
            "trim8_tickets": sum(1 for r in rows if r["trim"]["n_surplus"] > 0),
            "trim8_legs": sum(r["trim"]["n_surplus"] for r in rows),
            "trim0_tickets": sum(1 for r in rows if r["trim_margin0"]["n_surplus"] > 0),
            "trim0_legs": sum(r["trim_margin0"]["n_surplus"] for r in rows)}


# ---------------------------------------------------------------- same-wave and nested-pair tests (s3, s4)
def _slim(t):
    legs = t["legs"]
    return {"tag": t["tag"], "day": t.get("day"), "ts": t["ts"], "P": price6(t["P"]), "target": t.get("target"),
            "stake": t.get("stake"), "keys": [_leg_key(l) for l in legs],
            "asks": {_leg_key(l): l["a"] for l in legs},
            "u": 0 - _nsum(math.log(l["a"]) for l in legs), "n": len(legs), "fwd": is_forward(t)}


def same_wave_tests(tickets):
    """Stage s4. Waves are tickets whose tag ends in _NNNX, keyed by tag stem and clock hour.
    adj: each rung predicted from the next rung up (carry residual, curve only, elasticity).
    loo: each interior rung predicted from its two neighbours by a straight line in (u, ln P)."""
    T = []
    for t in tickets:
        if not RUNG_TAG_RE.search(t["tag"]):
            continue
        s = _slim(t)
        s["wave"] = RUNG_TAG_RE.sub("", t["tag"]) + "|" + t["ts"][11:13]
        s["lab"] = int(RUNG_LAB_RE.search(t["tag"]).group(1))
        T.append(s)
    groups = defaultdict(list)
    for s in T:
        groups[s["wave"]].append(s)
    out = []
    for wave in sorted(groups):
        w = sorted(groups[wave], key=lambda s: s["u"])
        if len(w) < 2:
            continue
        f = w[0]["fwd"]
        b = B_FROZEN if f else B_WF_DEC26
        rungs = [{"lab": s["lab"], "n": s["n"], "posted": r4(math.exp(s["u"])), "g": r4(1 / s["P"]),
                  "res": r4(math.log(s["P"]) + s["u"] - markup(s["u"], b)), "y": r4(math.log(s["P"]) + s["u"]),
                  "ts": s["ts"][11:19], "stake": s["stake"]} for s in w]
        adj = []
        for i in range(1, len(w)):
            S, Lg = w[i - 1], w[i]
            rl = math.log(Lg["P"]) + Lg["u"] - markup(Lg["u"], b)
            lset = set(Lg["keys"])
            du = Lg["u"] - S["u"]
            adj.append({"S": S["lab"], "L": Lg["lab"], "share": r4(sum(1 for k in S["keys"] if k in lset) / S["n"]),
                        "nadd": Lg["n"] - S["n"], "du": r4(du),
                        "elast": r4(math.log(S["P"] / Lg["P"]) / du) if du > MIN_DU else None,
                        "err_carry": r4(0 - (S["u"] - markup(S["u"], b) - rl) - math.log(S["P"])),
                        "err_curve": r4(0 - (S["u"] - markup(S["u"], b)) - math.log(S["P"])),
                        "dominated": Lg["P"] >= S["P"], "later": Lg["ts"] > S["ts"], "stakeL": Lg["stake"]})
        loo = []
        for i in range(1, len(w) - 1):
            A, M, C = w[i - 1], w[i], w[i + 1]
            rc = math.log(C["P"]) + C["u"] - markup(C["u"], b)
            pi = math.log(A["P"]) + ((M["u"] - A["u"]) / (C["u"] - A["u"])) * (math.log(C["P"]) - math.log(A["P"]))
            loo.append({"M": M["lab"], "err_interp": r4(pi - math.log(M["P"])),
                        "err_carry": r4(0 - (M["u"] - markup(M["u"], b) - rc) - math.log(M["P"])),
                        "err_curve": r4(0 - (M["u"] - markup(M["u"], b)) - math.log(M["P"]))})
        out.append({"wave": wave, "fwd": f, "n": len(w), "rungs": rungs, "adj": adj, "loo": loo})
    return out


def nested_pairs(tickets):
    """Stage s3: same-day pairs where one ticket's legs are a strict subset of the other's."""
    T = [_slim(t) for t in tickets]
    out = []
    for S in T:
        for Lg in T:
            if not (S["day"] == Lg["day"] and S["tag"] != Lg["tag"] and S["n"] < Lg["n"]):
                continue
            lset = set(Lg["keys"])
            if any(k not in lset for k in S["keys"]):
                continue
            fwd = bool(S["fwd"] and Lg["fwd"])
            b = B_FROZEN if fwd else B_WF_DEC26
            rl = math.log(Lg["P"]) + Lg["u"] - markup(Lg["u"], b)
            act = math.log(S["P"])
            du = Lg["u"] - S["u"]
            out.append({"day": S["day"], "S": S["tag"], "L": Lg["tag"], "fwd": fwd, "tsS": S["ts"][11:19],
                        "tsL": Lg["ts"][11:19], "nS": S["n"], "nadd": Lg["n"] - S["n"],
                        "postedS": r4(math.exp(S["u"])), "postedL": r4(math.exp(Lg["u"])),
                        "gS": r4(1 / S["P"]), "gL": r4(1 / Lg["P"]),
                        "ask_drift": r4(_nsum(math.log(Lg["asks"][k]) - math.log(S["asks"][k]) for k in S["keys"])),
                        "err_carry": r4(0 - (S["u"] - markup(S["u"], b) - rl) - act),
                        "err_curve": r4(0 - (S["u"] - markup(S["u"], b)) - act),
                        "err_full": r4(math.log(Lg["P"]) + (Lg["u"] - S["u"]) - act),
                        "elast": r4(math.log(S["P"] / Lg["P"]) / du) if du > MIN_DU else None,
                        "dominated": Lg["P"] >= S["P"]})
    out.sort(key=lambda p: (p["day"], p["S"], p["nadd"]))
    return out


# ---------------------------------------------------------------- stage s7: ladder replay on older fills
def ladder_replay(obs_path):
    """Dominated-rung and flat-ladder checks on the targeted fills of CLA-079 obs.jsonl
    (slates through Dec 26, so reading `outcome` there is inside the holdout rule)."""
    R = []
    for r in read_jsonl(obs_path):
        if r.get("src") != "fill" or r.get("target") is None or r.get("day") is None:
            continue
        if r.get("A") is None or r.get("ts") is None or not (r.get("P") or 0) > 0:
            continue
        if r["day"] >= HOLDOUT_FROM:
            raise HoldoutError("obs row dated %s is inside the holdout" % r["day"])
        oc = r.get("outcome") or {}
        ts = r["ts"]
        R.append({"tag": r.get("tag"), "tk": r.get("ticker"), "ts": ts, "mins": minutes_of(ts), "d": ts[0:10],
                  "fam": family_key(r.get("tag")), "P": r["P"], "u": 0 - math.log(r["A"]),
                  "cost": r.get("cost") if r.get("cost") is not None else 0,   # jq `add` skips nulls
                  "won": bool(oc.get("won") or False), "rev": oc.get("revenue") or 0, "target": r["target"]})
    X = []
    for r in R:
        prior = [s for s in R if s["fam"] == r["fam"] and s["d"] == r["d"] and s["ts"][0:19] < r["ts"][0:19]
                 and (r["mins"] - s["mins"]) <= 60 and s["tk"] != r["tk"]]
        dom = sorted((s for s in prior if (s["u"] + DOM_DU) < r["u"]
                      and r["P"] >= (s["P"] - tick(s["P"]) - 0.0000001)), key=lambda s: s["u"])
        prev = sorted((s for s in prior if s["u"] < r["u"]), key=lambda s: s["u"])
        d = dom[0] if dom else None
        pv = prev[-1] if prev else None
        el = (math.log(pv["P"] / r["P"]) / (r["u"] - pv["u"])) if (pv is not None and (r["u"] - pv["u"]) > MIN_DU) else None
        X.append(dict(r, n_prior=len(prior), dom_by=d["tag"] if d else None, dom_u=d["u"] if d else None,
                      dom_P=d["P"] if d else None, dom_won=d["won"] if d else None, el=el))
    D = [x for x in X if x["dom_by"] is not None]
    E = [x for x in X if x["el"] is not None]

    def zone(x):
        return 0 if x["u"] < KNOTS[1] else (1 if x["u"] < KNOTS[2] else 2)

    zones = []
    for z, name in ((0, "under300"), (1, "300to3000"), (2, "over3000")):
        g = [x for x in E if zone(x) == z]
        if g:
            els = sorted(x["el"] for x in g)
            zones.append({"zone": name, "n": len(g), "mean_el": r4(_nsum(x["el"] for x in g) / len(g)),
                          "med_el": r4(els[len(els) // 2]), "le0": sum(1 for x in g if x["el"] <= 0.02)})
    return {"fills": len(X), "days": len({x["d"] for x in X}), "with_prior": sum(1 for x in X if x["n_prior"] > 0),
            "with_el": len(E), "n_dom": len(D), "dom_stake": r4(_nsum(x["cost"] for x in D)) if D else None,
            "dom_days": len({x["d"] for x in D}), "dom_wins": sum(1 for x in D if x["won"]),
            "dominator_wins": sum(1 for x in D if x["dom_won"]),
            "dom_expwins_ask": _nsum(math.exp(0 - x["u"]) for x in D) if D else None,
            "dominator_expwins_ask": _nsum(math.exp(0 - x["dom_u"]) for x in D) if D else None,
            "dom_ret_ask_usd": r4(_nsum(x["cost"] * math.exp(0 - x["u"]) / x["P"] for x in D)) if D else None,
            "swap_ret_ask_usd": r4(_nsum(x["cost"] * math.exp(0 - x["dom_u"]) / x["dom_P"] for x in D)) if D else None,
            "n_flat": sum(1 for x in X if x["dom_by"] is None and x["el"] is not None and x["el"] < FLAT_ELASTICITY),
            "all_wins": sum(1 for x in X if x["won"]), "all_stake": r4(_nsum(x["cost"] for x in X)),
            "all_rev": r4(_nsum(x["rev"] for x in X)), "el_by_zone": zones,
            "dom_list": [{"tag": x["tag"], "d": x["d"][5:10], "by": x["dom_by"], "cost": x["cost"],
                          "g": jq_round(1 / x["P"]), "g_by": jq_round(1 / x["dom_P"]),
                          "posted": jq_round(math.exp(x["u"])), "posted_by": jq_round(math.exp(x["dom_u"])),
                          "wcr": r4(math.exp(x["u"] - x["dom_u"])), "target": x["target"]} for x in D]}


# ---------------------------------------------------------------- Dabble
def dabble16_check(legs):
    """Dabble slips are exactly 16 legs, one leg per player, six core sports. No combo-pricing
    field of this module applies to Dabble; only per-leg p_hit is read."""
    flags = []
    if len(legs) != 16:
        flags.append("NOT_16_LEGS")
    players = [l.get("player") for l in legs if l.get("player")]
    if len(players) != len(set(players)):
        flags.append("DUPLICATE_PLAYER")
    if any((l.get("sport") or "other") not in CORE_SPORTS for l in legs):
        flags.append("NON_CORE_SPORT")
    ps = [l["p_hit"] for l in legs if l.get("p_hit") is not None]
    p_all = math.exp(_nsum(math.log(p) for p in ps)) if ps and len(ps) == len(legs) else None
    return {"n_legs": len(legs), "flags": flags, "ok": not flags,
            "p_all_hit_indep": round(p_all, 5) if p_all else None, "weakest_p_hit": min(ps) if ps else None}


# ---------------------------------------------------------------- CLI
def selftest():
    b3 = (0.149, 0.284, 0.407)
    assert abs(markup(math.log(1000), b3) - 0.9248) < 5e-4
    assert abs(p_hat(math.log(1000), 0.0, b3) - 0.0026) < 1e-9
    assert markup(math.log(19.9)) == 0
    assert width_cents(0.87, 0.82) == 5 and width_cents(0.92, 0.87) == 5
    assert leg_class("KXNBAPTSPROT", "no") == "prot_no"
    assert leg_rule_flags("KXNBAPTSPROT", "no", 0.93, 0.91) == ["PLAYER_NO_LEG"]
    assert jq_round(2.5) == 3 and jq_round(0.5) == 1
    return "selftest ok"


def main(argv):
    if len(argv) >= 3 and argv[1] == "forward":
        rows = forward(argv[2])
        if len(argv) >= 4:
            with open(safe_path(argv[3]), "w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row, separators=(",", ":")) + "\n")
        print(json.dumps({"rows": len(rows), "all": block_summary(rows),
                          "d27": block_summary([r for r in rows if r["slate_date"] == "2026-12-27"]),
                          "ladder_flags": [[r["ticket_id"], f] for r in rows for f in r["ticket_flags"]
                                           if f.startswith("LADDER_")]}, indent=1))
    elif len(argv) == 3 and argv[1] == "ladder-replay":
        print(json.dumps(ladder_replay(argv[2]), indent=1))
    elif len(argv) == 2 and argv[1] == "selftest":
        print(selftest())
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)

#!/usr/bin/env python3
"""CLA-284 sharp-recipe shadow sidecar (research prototype, shadow only).

Topic: "Niche Models & Reverse-Engineered Sharp Accounts"
(research/discovery/external_models_gap_audit_2026-12-23.md, lines 45-62).

What this module does
---------------------
Turns the reverse-engineered trader mechanics and the niche-repo ideas into
per-leg telemetry that three consumers can read:

  * the Kalshi parlay builder      -> leg_row()      (p_leg, flags, advice)
  * the Dabble 16-leg builder      -> slip_audit()   (p_rank_dabble, 16-leg check)
  * the pre-bet / post-mortem audit-> ticket_audit() (standing-rule lint, flag counts,
                                                      multiplier efficiency, CLV)

and reproduces the two jq data stages that built the CLA-284 sportsbook panel:

  * book_row_fair()  == stages/stageA_book_fair.jq  (devig one Odds API prop row)
  * join_book()      == stages/stageB_join.jq       (join fair rows to tracked Kalshi legs)
  * book_as_of()     sets the timestamps so leg_row() marks look-ahead books

It never changes a probability, never blocks a leg, never talks to an exchange,
never opens a database. The probability of record is the fresh Kalshi mid.

Status: written against the jq reference programs; NOT executed in the CLA-284
runner (python3 was refused there). Parity fixtures and expected outputs were
computed by jq; see test_sharp_recipes.py and README.md.

Mechanics covered
-----------------
  1. entry band (50-70c "88M" band, under-30c exclusion)       -> entry_band, flags
  2. probe-then-rest maker fill (shadow-fill replay)            -> rest_px, shadow_fill
  3. devigged sportsbook fair minus market price ("Swisstony")  -> book_fair, book_gap
  4. NO-maker against YES flow                                  -> opp_longshot_px
  5. conviction sizing                                          -> stake_concentration()
  6. niche repos: CLV tracking, shadow fill, risk-gate lint     -> clv_points, ticket_audit()

Thresholds are frozen as of 2026-12-27 (see the CLA-284 report, section 9).

Output schemas: leg v1, ticket v1, slip v1 (field sets unchanged from the first
draft; ticket_audit gained the violation value NCAAB_LEG_ON_KALSHI_TICKET, no new
field). New record type: cla284.sharp_recipes.book_fair.v1 (book_row_fair) and
the stage-B join row (join_book), whose fields mirror stages/joined.jsonl.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from datetime import datetime, timezone

SCHEMA_LEG = "cla284.sharp_recipes.leg.v1"
SCHEMA_TICKET = "cla284.sharp_recipes.ticket.v1"
SCHEMA_SLIP = "cla284.sharp_recipes.slip.v1"
SCHEMA_BOOK_FAIR = "cla284.sharp_recipes.book_fair.v1"

CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
SPORT_ALIASES = {"cbb": "ncaab", "cfb": "ncaaf", "ncaam": "ncaab", "ncaamb": "ncaab"}

# ---- frozen constants (2026-12-27) -----------------------------------------
TIGHT_W = 0.0501            # a quote is "tight" at 5c or less
TICK = 0.01
BOOK_EDGE = 0.03            # "Swisstony" buy-zone threshold, probability points
BOOK_MAX_AGE_MIN = 20.0     # a book read older than this vs the Kalshi quote is stale
BOOK_MIN_BOOKS = 2          # fewer books than this = thin consensus
ONE_SIDED_MARGIN = 0.07     # assumed two-way overround behind a one-sided alt price
                            # (measured median two-way prop overround: 6.8%, n=65,659)
DABBLE_EDGE = 0.03
DABBLE_LEGS = 16            # standing rule: a Dabble slip is exactly 16 legs
PROT_YES_NOTE_FLOOR = 0.96  # inherited note (CLA-210/CLA-276); not re-validated here
SHARP_BOOKS = ("pinnacle", "circasports", "betonlineag")   # preference order
PT_OFFSET_S = 28800         # stage A dates a book row by UTC date of (tip - 8 h)

FAM_FROM_MARKET = {"player_points": "points", "player_rebounds": "rebounds",
                   "player_assists": "assists", "player_threes": "threes"}


# ---- rounding identical to jq -------------------------------------------------
def _cround(y):
    """C round(): half away from zero. jq's `round` is C round()."""
    if y < 0:
        return -_cround(-y)
    f = math.floor(y)
    return f + 1.0 if (y - f) >= 0.5 else float(f)


def _r(x, k):
    """Round x to k decimals exactly as jq `((x * pow(10;k)) | round) / pow(10;k)`.

    Python's built-in round() is round-half-even on the binary value and can
    differ from jq in the last kept digit; this keeps the jq fixtures exact.
    """
    s = 10.0 ** k
    return _cround(x * s) / s


# ---- small helpers -----------------------------------------------------------
def norm_sport(s):
    s = (s or "").strip().lower()
    return SPORT_ALIASES.get(s, s)


def american_to_implied(a):
    """Implied probability (with vig) of an American price."""
    if a is None:
        return None
    a = float(a)
    if a == 0:
        return None
    return 100.0 / (a + 100.0) if a > 0 else (-a) / (100.0 - a)


def decimal_to_implied(d):
    if d is None or d <= 1.0:
        return None
    return 1.0 / float(d)


def devig_two_way(over_american, under_american):
    """Proportional devig of a two-way market. Returns P(over)."""
    io, iu = american_to_implied(over_american), american_to_implied(under_american)
    if io is None or iu is None or io + iu <= 0:
        return None
    return io / (io + iu)


def _logit(p):
    return math.log(p / (1.0 - p))


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(0.0 - x))


_ONE_SIDED_SHIFT = _logit(1.07 / 2)   # jq: lg(1.07/2); equals logit((1 + 0.07) / 2)


def devig_one_sided(implied, margin=ONE_SIDED_MARGIN, method="logit_shift"):
    """Remove vig from a single posted price when the other side is not posted.

    logit_shift: subtract d = logit((1 + margin) / 2) in log-odds, so a 50/50
                 market with overround `margin` maps back to 0.5.
    multiplicative: implied / (1 + margin).
    raw: no adjustment.
    """
    if implied is None:
        return None
    p = min(max(float(implied), 1e-6), 1.0 - 1e-6)
    if method == "raw":
        return p
    if method == "multiplicative":
        return p / (1.0 + margin)
    d = _ONE_SIDED_SHIFT if margin == ONE_SIDED_MARGIN else _logit((1.0 + margin) / 2.0)
    return _sigmoid(_logit(p) - d)


def _median(xs):
    s = sorted(xs)
    k = len(s)
    if k == 0:
        return None
    return s[(k - 1) // 2] if k % 2 == 1 else (s[k // 2 - 1] + s[k // 2]) / 2


def book_consensus(books, margin=ONE_SIDED_MARGIN, method="logit_shift", margin_by_book=None):
    """Consensus fair P(stat >= rung) from several books.

    books: {book: {"o": american over price, "u": american under price or None}}
    Two-way prices use the proportional devig; one-sided prices use devig_one_sided.
    Returns {fair_yes, n_books, n_two_way, sharp_fair_yes, sharp_book} or None.
    """
    fair, two_way, sharp = [], 0, {}
    for name, px in (books or {}).items():
        o, u = px.get("o"), px.get("u")
        if o is None:
            continue
        if u is not None:
            p = devig_two_way(o, u)
            two_way += 1 if p is not None else 0
        else:
            m = (margin_by_book or {}).get(name, margin)
            p = devig_one_sided(american_to_implied(o), m, method)
        if p is None:
            continue
        fair.append(p)
        if name in SHARP_BOOKS:
            sharp[name] = p
    if not fair:
        return None
    sb = next((b for b in SHARP_BOOKS if b in sharp), None)
    return {"fair_yes": _median(fair), "n_books": len(fair), "n_two_way": two_way,
            "sharp_fair_yes": sharp.get(sb), "sharp_book": sb}


def entry_band(px):
    if px is None:
        return None
    for hi, name in ((0.30, "00-30"), (0.50, "30-50"), (0.70, "50-70"),
                     (0.90, "70-90"), (0.95, "90-95")):
        if px < hi:
            return name
    return "95+"


def taker_fee(px):
    """Kalshi taker fee per contract before per-order rounding."""
    return 0.07 * px * (1.0 - px)


def maker_fee(px):
    return 0.0175 * px * (1.0 - px)


def rest_price(first_ask, first_bid):
    """Probe-then-rest price: one tick above the first bid, never touching the ask."""
    if first_ask is None or first_bid is None or first_bid <= 0:
        return None
    if first_bid + TICK + 0.0001 < first_ask - 0.0001:
        return _r(first_bid + TICK, 4)
    return _r(first_bid, 4)


def is_player_prop(market):
    m = (market or "").lower()
    return m.startswith("player") or m in ("prop", "player_prop")


# ---- names and tickers (parity with the jq `fold`/`codes` defs and `kc`) ------
# Letters NFKD does not decompose but the jq fold maps; applied before NFKD.
_FOLD_EXTRA = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "ı": "i"})


def strip_accents(s):
    s = (s or "").translate(_FOLD_EXTRA)
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


_SUFFIX = {"JR", "SR", "II", "III", "IV", "V"}


def _ascii_upper(s):
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in s)


def name_codes(player):
    """Kalshi-style player codes for a full name: first initial + last name(s).

    "Buddy Hield" -> {"BHIELD"}; "Jaren Jackson Jr" -> {"JJACKSONJR", "JJACKSON"}.
    Same steps as the jq `codes` def: fold accents, ASCII upper-case, hyphen to
    space, drop everything but A-Z and space, split on single spaces.
    """
    s = re.sub(r"[^A-Z ]", "", _ascii_upper(strip_accents(player or "")).replace("-", " "))
    toks = [t for t in s.split(" ") if t]
    if len(toks) < 2:
        return set()
    out = {toks[0][0] + "".join(toks[1:])}
    core = [t for t in toks[1:] if t not in _SUFFIX]
    if core:
        out.add(toks[0][0] + "".join(core))
        out.add(toks[0][0] + core[-1])
    return out


def kalshi_player_code(ticker):
    """"KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25" -> "JHOLIDAY" (team prefix and jersey removed).

    Prefix lengths are tried in the order 3, 2, 4 (stage B). The earlier order
    4, 3, 2 mis-parsed 456 of 17,742 legs, e.g. PHIASIMONS in PHIATL -> SIMONS.
    """
    parts = (ticker or "").split(":")[0].split("-")
    if len(parts) < 3 or len(parts[1]) < 7:
        return None
    game = parts[1][7:]
    seg = re.sub(r"[0-9]+$", "", parts[2])
    for k in (3, 2, 4):
        pre = seg[:k]
        if len(seg) > k and (game.startswith(pre) or game.endswith(pre)):
            return seg[k:]
    return None


# ---- stage A: one Odds API prop row -> fair row --------------------------------
def book_row_fair(row, sport="nba"):
    """Devig one row of book_props_<sport>.jsonl exactly as stages/stageA_book_fair.jq.

    row: {sp?, ev, kind (open|close), snap, tip, fam, player, n, books: {book: {o, u, ...}}}
    Returns None when no book posts an over price.
    """
    f = []
    for bk, v in (row.get("books") or {}).items():
        o = v.get("o")
        if o is None:
            continue
        io = american_to_implied(o)
        if v.get("u") is not None:
            iu = american_to_implied(v["u"])
            p = io / (io + iu)
            two = True
        else:
            p = _sigmoid(_logit(io) - _ONE_SIDED_SHIFT)
            two = False
        f.append({"bk": bk, "two": two, "p": p})
    if not f:
        return None
    tip = row.get("tip")

    def first_bk(name):
        return next((x["p"] for x in f if x["bk"] == name), None)

    return {
        "sp": row.get("sp", sport), "ev": row.get("ev"), "kind": row.get("kind"),
        "snap": row.get("snap"), "tip": tip,
        "pd": datetime.fromtimestamp(tip - PT_OFFSET_S, timezone.utc).strftime("%Y-%m-%d"),
        "fam": row.get("fam"), "n": row.get("n"), "pl": row.get("player"),
        "ks": sorted(name_codes(row.get("player"))),
        "p": _median([x["p"] for x in f]), "nb": len(f),
        "n2": sum(1 for x in f if x["two"]),
        "p2": _median([x["p"] for x in f if x["two"]]),
        "pbol": first_bk("betonlineag"), "pdk": first_bk("draftkings"), "pfd": first_bk("fanduel"),
    }


# ---- stage B: join fair rows to tracked Kalshi legs ---------------------------
def _num_str(v):
    """jq `tostring` for a JSON number (2.0 prints as 2)."""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _side(p, sd):
    if p is None:
        return None
    return p if sd == "yes" else 1 - p


def _book_block(src, sd):
    if not src:
        return None
    return {"p": _side(src.get("p"), sd), "p2": _side(src.get("p2"), sd),
            "pbol": _side(src.get("pbol"), sd), "pdk": _side(src.get("pdk"), sd),
            "snap": src.get("snap"), "nb": src.get("nb"), "n2": src.get("n2")}


def build_book_index(fair_rows):
    """key sport|pd|code|fam|n|kind -> fair row (copy). A key reached by two
    different player names is marked amb=True (first row kept)."""
    idx = {}
    for r in fair_rows:
        base = {k: v for k, v in r.items() if k != "ks"}
        for c in r.get("ks") or []:
            k = "|".join([r["sp"], r["pd"], c, r["fam"], _num_str(r["n"]), r["kind"]])
            if k not in idx:
                idx[k] = dict(base)
            elif idx[k].get("pl") != r.get("pl"):
                idx[k]["amb"] = True
    return idx


def join_book(legs, fair_rows):
    """Join tracked legs (CLA-185 featx rows: l, s, m, sd, th, d, ...) to fair rows.

    Mirrors stages/stageB_join.jq: NBA and NHL legs only; our side's probability is
    p for a YES leg and 1 - p for a NO leg. Yields one row per leg, in input order.
    """
    idx = build_book_index(fair_rows)
    for x in legs:
        if x.get("s") not in ("nba", "nhl"):
            continue
        code = kalshi_player_code(x.get("l"))
        fam = FAM_FROM_MARKET.get(x.get("m"))
        k0 = "|".join([x["s"], x.get("d") or "", code or "", fam or "", _num_str(x.get("th"))])
        o, cl = idx.get(k0 + "|open"), idx.get(k0 + "|close")
        out = {k: x.get(k) for k in ("l", "s", "c", "sd", "th", "d", "tip", "y", "a", "b", "mid",
                                      "w", "hz", "look", "fa", "fmid", "fhz")}
        out.update({
            "code": code, "fam": fam, "pl": (o or cl or {}).get("pl"),
            "amb": bool((o or {}).get("amb", False)) or bool((cl or {}).get("amb", False)),
            "bo": _book_block(o, x.get("sd")), "bc": _book_block(cl, x.get("sd")),
        })
        yield out


def kalshi_info_ts(tip, look_h):
    """Time the Kalshi quote is known: the last tracker run, tip - look hours."""
    return tip - look_h * 3600


def book_as_of(leg, book_block, info_ts, kind=None):
    """Copy a leg_row input and attach a book read with its timestamp.

    leg_row() then flags BOOK_AFTER_QUOTE when book_block["snap"] > info_ts
    (look-ahead; such rows are never scored) and BOOK_STALE when the book is
    more than 20 minutes older than the quote.
    """
    y = dict(leg)
    if book_block:
        y.update({"book_fair": book_block.get("p"), "book_ts": book_block.get("snap"),
                  "book_n_books": book_block.get("nb"), "book_kind": kind})
    y["quote_ts"] = info_ts
    return y


def joined_to_leg_input(j, kind="close", amin=None):
    """Map one stage-B row to a leg_row input (the mapping used for fixtures/fx_legs.jsonl)."""
    bk = j.get("bo") if kind == "open" else j.get("bc")
    fb = None
    if j.get("fmid") is not None and j.get("fa") is not None:
        fb = _r(2 * j["fmid"] - j["fa"], 2)
    leg = {"leg_id": j.get("l"), "sport": j.get("s"), "market": "player_" + (j.get("fam") or ""),
           "side": j.get("sd"), "ask": j.get("a"), "bid": j.get("b"),
           "is_prot": "PROT" in (j.get("l") or "").split("-")[0],
           "first_ask": j.get("fa"), "first_bid": fb, "min_ask_since_first": amin,
           "entry_price": j.get("fa"), "close_mid": j.get("mid")}
    y = book_as_of(leg, bk, kalshi_info_ts(j["tip"], j["look"]), kind if bk else None)
    if not bk:
        y.update({"book_fair": None, "book_ts": None, "book_n_books": None, "book_kind": None})
    return y


# ---- the leg row -------------------------------------------------------------
def leg_row(leg):
    """One shadow row for one candidate leg. Returns None for out-of-scope sports.

    Required: leg_id, ask. Optional: bid, sport, market, side, is_prot,
    first_ask, first_bid, min_ask_since_first, quote_ts (epoch seconds),
    book_fair (OUR side), book_ts, book_n_books, book_kind,
    model_p, dabble_dec, rung_at_cap, entry_price, close_mid.
    """
    sport = norm_sport(leg.get("sport"))
    if sport and sport not in CORE:
        return None
    ask, bid = leg.get("ask"), leg.get("bid")
    if ask is None:
        return None
    has_bid = bid is not None and bid > 0
    mid = (ask + bid) / 2.0 if has_bid else None
    width = (ask - bid) if has_bid else None
    tight = width is not None and width <= TIGHT_W
    side = (leg.get("side") or "").lower() or None
    is_prot = bool(leg.get("is_prot")) or "PROT" in str(leg.get("leg_id") or "").split("-")[0]
    flags, advice = [], []

    row = {
        "schema": SCHEMA_LEG, "leg_id": leg.get("leg_id"), "sport": sport or None,
        "market": leg.get("market"), "side": side, "is_prot": is_prot,
        "ask": ask, "bid": bid, "mid": mid, "width": width, "tight": tight,
        "p_leg": mid if tight else None,                 # probability of record; never altered
        "p_leg_source": "kalshi_mid" if tight else None,
        "entry_band": entry_band(ask),
        "opp_longshot_px": _r(1.0 - bid, 4) if has_bid else None,
        "taker_fee": _r(taker_fee(ask), 5),
    }
    if not tight:
        flags.append("NO_TIGHT_QUOTE")

    # 1. entry band
    if ask < 0.30:
        flags.append("ENTRY_BELOW_30C")
    elif 0.50 <= ask < 0.70:
        flags.append("ENTRY_50_70C")

    # 2. probe-then-rest shadow fill
    fa, fb, amin = leg.get("first_ask"), leg.get("first_bid"), leg.get("min_ask_since_first")
    r = rest_price(fa, fb)
    row.update({"first_ask": fa, "first_bid": fb, "rest_px": r, "shadow_fill": None,
                "rest_saving": None, "maker_fee": None})
    if r is not None and amin is not None:
        filled = amin <= r + 0.0001
        row["shadow_fill"] = filled
        row["rest_saving"] = _r(fa - r, 4)
        row["maker_fee"] = _r(maker_fee(r), 5)
        if filled:
            flags.append("ASK_FELL_TO_REST_PX")

    # 3. sportsbook fair minus Kalshi price
    bf = leg.get("book_fair")
    row.update({"book_fair": bf, "book_gap": None, "book_age_min": None,
                "book_n_books": leg.get("book_n_books"), "book_kind": leg.get("book_kind"),
                "book_scorable": False})
    if bf is not None:
        row["book_gap"] = _r(bf - ask, 4)
        age = None
        if leg.get("book_ts") is not None and leg.get("quote_ts") is not None:
            age = (leg["quote_ts"] - leg["book_ts"]) / 60
            row["book_age_min"] = _r(age, 1)
        nb = leg.get("book_n_books")
        if age is not None and age < 0:
            flags.append("BOOK_AFTER_QUOTE")          # look-ahead: never score this row
        elif age is None or age > BOOK_MAX_AGE_MIN:
            flags.append("BOOK_STALE")
        if nb is not None and nb < BOOK_MIN_BOOKS:
            flags.append("BOOK_THIN")
        row["book_scorable"] = (age is not None and 0 <= age <= BOOK_MAX_AGE_MIN
                                and (nb is None or nb >= BOOK_MIN_BOOKS))
        if bf - ask > BOOK_EDGE:
            flags.append("BOOK_EDGE_GT3")
        if mid is not None and mid >= 0.90 and bf < 0.90:
            flags.append("BOOK_DISAGREES_90")

    # Dabble
    imp = decimal_to_implied(leg.get("dabble_dec"))
    mp = leg.get("model_p")
    row.update({"dabble_implied": _r(imp, 4) if imp is not None else None,
                "dabble_model_edge": None, "p_rank_dabble": None})
    if imp is not None:
        row["p_rank_dabble"] = _r(imp if mp is None else min(mp, imp), 4)
        if mp is not None:
            row["dabble_model_edge"] = _r(mp - imp, 4)
            if mp - imp > DABBLE_EDGE:
                flags.append("DABBLE_MODEL_EDGE_GT3")

    # standing-rule hooks (labels only)
    row["prot_required"] = bool(side == "yes" and is_player_prop(leg.get("market")))
    if row["prot_required"] and not is_prot:
        flags.append("YES_PROP_WITHOUT_PROT")
    if row["prot_required"] and is_prot and ask < PROT_YES_NOTE_FLOOR:
        flags.append("PROT_YES_UNDER_96C")           # inherited note, CLA-210 / CLA-276
    if leg.get("rung_at_cap"):
        advice.append("SWAP_PLAYER_SAME_RUNG")       # never drop to a tighter rung

    # post-mortem: closing-line value in probability points
    ep_, cm = leg.get("entry_price"), leg.get("close_mid")
    row["clv_points"] = _r((cm - ep_) * 100, 2) if (ep_ is not None and cm is not None) else None

    row["flags"], row["advice"], row["action"] = flags, advice, "NONE"
    return row


# ---- ticket and slip audits ---------------------------------------------------
def _prod(xs):
    p = 1
    for x in xs:
        p = p * x
    return p


def ticket_audit(ticket):
    """Pre-bet / post-mortem audit row for one Kalshi parlay.

    ticket: {ticket_id, protected_picks (bool), stake_usd, price (ticket cost per $1
             payout, 0-1, optional), legs: [leg inputs]}
    Violations (labels only, never a block): NON_CORE_SPORT_LEG,
    NCAAB_LEG_ON_KALSHI_TICKET, PROTECTED_PICKS_OFF, YES_PROP_WITHOUT_PROT.
    """
    rows = [leg_row(x) for x in ticket.get("legs", [])]
    out_of_scope = sum(1 for r in rows if r is None)
    rows = [r for r in rows if r is not None]
    viol = []
    if out_of_scope:
        viol.append("NON_CORE_SPORT_LEG")
    if any(r["sport"] == "ncaab" for r in rows):
        viol.append("NCAAB_LEG_ON_KALSHI_TICKET")    # standing order: no NCAAB on live Kalshi tickets
    if not ticket.get("protected_picks", False):
        viol.append("PROTECTED_PICKS_OFF")
    if any("YES_PROP_WITHOUT_PROT" in r["flags"] for r in rows):
        viol.append("YES_PROP_WITHOUT_PROT")
    ps = [r["p_leg"] for r in rows if r["p_leg"] is not None]
    priced_all = len(ps) == len(rows) and len(rows) > 0
    p_indep = _prod(ps) if priced_all else None
    price = ticket.get("price")
    counts = {}
    for r in rows:
        for f in r["flags"]:
            counts[f] = counts.get(f, 0) + 1
    weakest = sorted((r for r in rows if r["p_leg"] is not None), key=lambda r: r["p_leg"])[:3]
    return {
        "schema": SCHEMA_TICKET, "ticket_id": ticket.get("ticket_id"), "venue": "kalshi",
        "n_legs": len(rows), "stake_usd": ticket.get("stake_usd"),
        "protected_picks": bool(ticket.get("protected_picks", False)),
        "standing_rule_violations": viol, "standing_rules_ok": not viol,
        "legs_without_p": len(rows) - len(ps),
        "p_all_hit_indep": _r(p_indep, 6) if p_indep is not None else None,
        "expected_misses": _r(sum(1 - p for p in ps), 4) if ps else None,
        "ticket_price": price,
        "mult_offered": _r(1 / price, 3) if price else None,
        "mult_fair_indep": _r(1 / p_indep, 3) if p_indep else None,
        "mult_efficiency": _r(p_indep / price, 4) if (p_indep and price) else None,
        "weakest_legs": [{"leg_id": r["leg_id"], "p_leg": r["p_leg"]} for r in weakest],
        "flag_counts": counts, "advice": sorted({a for r in rows for a in r["advice"]}),
        "action": "NONE", "legs": rows,
    }


def slip_audit(slip):
    """Audit row for one Dabble slip. slip: {slip_id, stake_usd, legs: [leg inputs]}."""
    rows = []
    for x in slip.get("legs", []):
        y = dict(x)
        y.setdefault("ask", decimal_to_implied(x.get("dabble_dec")))
        rows.append(leg_row(y))
    out_of_scope = sum(1 for r in rows if r is None)
    rows = [r for r in rows if r is not None]
    viol = []
    if len(rows) + out_of_scope != DABBLE_LEGS:
        viol.append("NOT_EXACTLY_16_LEGS")
    if out_of_scope:
        viol.append("NON_CORE_SPORT_LEG")
    pr = [r["p_rank_dabble"] for r in rows if r["p_rank_dabble"] is not None]
    edge = sum(1 for r in rows if "DABBLE_MODEL_EDGE_GT3" in r["flags"])
    return {
        "schema": SCHEMA_SLIP, "slip_id": slip.get("slip_id"), "venue": "dabble",
        "n_legs": len(rows) + out_of_scope, "stake_usd": slip.get("stake_usd"),
        "standing_rule_violations": viol, "standing_rules_ok": not viol,
        "legs_without_p": len(rows) - len(pr),
        "expected_hits": _r(sum(pr), 3) if pr else None,
        "p_16_of_16_indep": _r(_prod(pr), 6) if len(pr) == DABBLE_LEGS else None,
        "n_model_edge_gt3": edge,
        "weakest_legs": [{"leg_id": r["leg_id"], "p_rank_dabble": r["p_rank_dabble"]}
                         for r in sorted((r for r in rows if r["p_rank_dabble"] is not None),
                                         key=lambda r: r["p_rank_dabble"])[:3]],
        "action": "NONE", "legs": rows,
    }


def stake_concentration(stakes, top_share=0.05):
    """Share of dollars in the largest `top_share` of tickets (the "88M" wallet: 51.5%)."""
    s = sorted((x for x in stakes if x and x > 0), reverse=True)
    if not s:
        return None
    k = max(1, math.ceil(len(s) * top_share))
    return sum(s[:k]) / sum(s)


# ---- scoring helpers used by the backtest and the post-mortem ------------------
def clustered_mean(rows, f, key=lambda r: r["d"]):
    """Mean of f(row) with a cluster-robust (by date) standard error. Returns (mean, se, n, clusters)."""
    n = len(rows)
    if n == 0:
        return (None, None, 0, 0)
    vals = [f(r) for r in rows]
    m = sum(vals) / n
    cl = {}
    for r, v in zip(rows, vals):
        cl[key(r)] = cl.get(key(r), 0.0) + (v - m)
    d = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * d / (d - 1)) / n if d > 1 else None
    return (m, se, n, d)


def clustered_contrast(rows, flag, f, key=lambda r: r["d"]):
    """Flagged-minus-unflagged difference in mean f(row), date-clustered SE."""
    a = [r for r in rows if flag(r)]
    b = [r for r in rows if not flag(r)]
    if not a or not b:
        return None
    m1 = sum(f(r) for r in a) / len(a)
    m0 = sum(f(r) for r in b) / len(b)
    cl = {}
    for r in rows:
        v = (f(r) - m1) / len(a) if flag(r) else -(f(r) - m0) / len(b)
        cl[key(r)] = cl.get(key(r), 0.0) + v
    d = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * d / (d - 1)) if d > 1 else None
    return {"n_flag": len(a), "n_other": len(b), "mean_flag": m1, "mean_other": m0,
            "diff": m1 - m0, "se": se, "clusters": d}


def fit_logit_blend(rows, iters=25, clip=0.005):
    """One-parameter offset logistic of stages/t4_wf_blend.jq:
    logit p = logit(mid) + lam * (logit(book) - logit(mid)); Newton from lam = 0.
    rows: [{"mid", "book", "y"}]."""
    def lgo(p):
        q = min(max(p, clip), 1 - clip)
        return math.log(q / (1 - q))
    zx = [(lgo(r["mid"]), lgo(r["book"]) - lgo(r["mid"]), r["y"]) for r in rows]
    lam = 0.0
    for _ in range(iters):
        g = h = 0.0
        for z, x, y in zx:
            p = _sigmoid(z + lam * x)
            g += (y - p) * x
            h += p * (1 - p) * x * x
        if h > 0:
            lam = lam + g / h
    return lam


def reliability(rows, p, y=lambda r: r["y"], edges=(0.5, 0.7, 0.8, 0.9, 0.95, 1.0001)):
    """Calibration table: one row per probability bucket."""
    out, lo = [], 0.0
    for hi in edges:
        g = [r for r in rows if lo <= p(r) < hi]
        if g:
            out.append({"lo": lo, "hi": min(hi, 1.0), "n": len(g),
                        "mean_p": sum(p(r) for r in g) / len(g),
                        "hit": sum(y(r) for r in g) / len(g)})
        lo = hi
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("legs", "ticket", "slip", "book_fair"))
    ap.add_argument("--inp", help="JSONL input (default stdin)")
    ap.add_argument("--sport", default="nba", help="book_fair mode: sport tag when a row has no sp")
    a = ap.parse_args()
    if a.mode == "book_fair":
        fn = lambda r: book_row_fair(r, a.sport)  # noqa: E731
    else:
        fn = {"legs": leg_row, "ticket": ticket_audit, "slip": slip_audit}[a.mode]
    src = open(a.inp) if a.inp else sys.stdin
    for line in src:
        line = line.strip()
        if line:
            row = fn(json.loads(line))
            if row is not None:
                sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()

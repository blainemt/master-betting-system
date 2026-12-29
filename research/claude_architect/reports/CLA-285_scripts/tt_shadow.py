#!/usr/bin/env python3
"""CLA-285 reverse-engineered top-trader shadow sidecar (research prototype, shadow only).

Topic: "Reverse-engineered top traders" in
research/discovery/external_models_gap_audit_2026-12-23.md (lines 47-50), validated in
CLA-195 and prototyped here.

STATUS: written against the jq stage programs in this folder (stage_a_book_rows.jq,
stage_b_join_legs.jq, analysis_*.jq). Python was refused in the runner, so this file has
NEVER BEEN EXECUTED. First job for anyone with Python:

    python3 test_tt_shadow.py
    python3 tt_shadow.py --selftest

then reproduce the 85-leg / 95.3% protected-YES "book agrees" row from
legs_book_nba.jsonl (see README.md).

What it does
------------
Per Kalshi (or Dabble) candidate leg, it computes the trader-rule fields:
  * 88M wallet:   entry band (tt_band), under-30c flag (tt_under30)
  * Swisstony:    devigged sportsbook probability of our side (tt_book_p), edge vs ask
                  (tt_edge_pp), buy zone (tt_edge_buy), agreement (tt_book_agree),
                  disagreement (tt_book_disagree)
  * Kalshi flow:  side flag (tt_side_no)
  * CLA-285 lead: tt_prot_book_agree / tt_prot_book_warn for *PROT YES floors at 90c+
  * conviction:   tt_conviction_pp (model minus ask; logged only)
plus ticket lint (standing rules), a Dabble 16-leg picker and a scorecard.

It never changes a probability, never blocks a leg, never talks to an exchange or a
sportsbook API, never opens a database. The leg probability of record is the Kalshi mid
(p_leg). decision_effect is always "none".

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from datetime import datetime, timezone

SCHEMA_LEG = "cla285.tt_leg.v1"
SCHEMA_TICKET = "cla285.tt_ticket.v1"
SCHEMA_DABBLE = "cla285.tt_dabble16.v1"
SCHEMA_SCORE = "cla285.tt_scorecard.v1"

# ---- frozen constants (2026-12-27) -------------------------------------------------
ONE_SIDED_MARGIN = 1.07          # raw one-sided implied / 1.07 (stage A field p1)
# Walk-forward logit shift fitted on tracked tight legs Dec 15-20 (2,594 rows),
# applied to logit(raw one-sided implied Over). Keyed by our side.
DELTA = {"yes": -0.26979397892409906, "no": -0.4889908446575646}
EDGE_BUY_PP = 3.0
DISAGREE_PP = -3.0
PROT_BAND = 0.90
PROT_WARN_TOP = 0.96             # warn only for 0.90 <= ask < 0.96 (96c+ went 48 of 48)
TIGHT_W = 0.0501
DABBLE_LEGS = 16
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
MON = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
       "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
FMAP = {"PTS": "points", "REB": "rebounds", "AST": "assists", "3PT": "threes"}
SPORT_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAB", "ncaab"), ("KXNCAAF", "ncaaf"),
                ("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"))
NON_PROP_TOKENS = ("GAME", "SPREAD", "TOTAL", "WINNER")


# ---- pricing helpers ----------------------------------------------------------------
def american_to_implied(odds):
    """American odds to implied probability (vig included). Matches jq imp."""
    odds = float(odds)
    if odds < 0:
        return -odds / (-odds + 100.0)
    return 100.0 / (odds + 100.0)


def proportional_devig(io, iu):
    return io / (io + iu)


def power_devig(io, iu, lo=0.3, hi=4.0, iters=40):
    """Find k with io**k + iu**k = 1 by bisection (jq pwr); return io**k."""
    for _ in range(iters):
        k = (lo + hi) / 2.0
        if io ** k + iu ** k > 1.0:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2.0
    return io ** k


def _median(xs):
    xs = list(xs)
    return statistics.median(xs) if xs else None


def book_prob_over(books, onesided_margin=ONE_SIDED_MARGIN):
    """books: {book: {"o": american_over, "u": american_under or None, ...}}.

    Returns (p_over, src, n_books). Two-way books: median power devig. Otherwise the
    median of one-sided implied Over / margin (uncalibrated; see calibrate_one_sided).
    """
    two, one = [], []
    for b in (books or {}).values():
        o, u = b.get("o"), b.get("u")
        if o is None:
            continue
        if u is not None:
            two.append(power_devig(american_to_implied(o), american_to_implied(u)))
        else:
            one.append(american_to_implied(o) / onesided_margin)
    if two:
        return _median(two), "two_way_power", len(two)
    if one:
        return _median(one), "one_sided_raw", len(one)
    return None, None, 0


def _logit(p):
    p = min(max(p, 0.001), 0.999)
    return math.log(p / (1.0 - p))


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def calibrate_one_sided(p_raw_over, side, delta=None):
    """p_raw_over = raw implied Over (vig included, i.e. p1 * 1.07 in stage A terms).

    Returns the calibrated probability of OUR side: sigmoid(logit(ro) + delta[side]) for
    YES, one minus that for NO. Matches analysis_wf_calibrated_book.jq (cal).
    """
    delta = DELTA if delta is None else delta
    p_over = _sigmoid(_logit(p_raw_over) + delta[side])
    return p_over if side == "yes" else 1.0 - p_over


def our_side(p_over, side):
    if p_over is None:
        return None
    return p_over if side == "yes" else 1.0 - p_over


# ---- names and tickers ----------------------------------------------------------------
def _ascii_lower(s):
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in s)


def name_keys(player):
    """Matches jq nk: set of {initial+last, initial+rest-joined}; empty if one token."""
    s = re.sub(r"[^a-z ]", "", _ascii_lower(player or ""))
    toks = [t for t in s.split(" ") if t and t not in SUFFIXES]
    if len(toks) < 2:
        return set()
    i = toks[0][0:1]
    return {i + toks[-1], i + "".join(toks[1:])}


def _num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None


def _jq_tostring(n):
    if isinstance(n, float) and n.is_integer():
        return str(int(n))
    return str(n)


def parse_kalshi_prop_ticker(t):
    """Matches jq tparse. Returns dict(fam, prot, d, code, n); fam None if not an NBA
    points/rebounds/assists/threes series."""
    p = (t or "").split("-")
    s0 = re.sub(r"^KXNBA", "", p[0])
    prot = "PROT" in s0
    s = s0.replace("PROT", "", 1)
    g = p[1] if len(p) > 1 else ""
    d = "20" + g[0:2] + "-" + MON.get(g[2:5], "00") + "-" + g[5:7]
    code = re.sub(r"[0-9]", "", p[2] if len(p) > 2 else "").lower()
    n = _num(p[3]) if len(p) > 3 else None
    return {"fam": FMAP.get(s), "prot": prot, "d": d, "code": code, "n": n}


def series_of(t):
    return (t or "").split("-")[0]


def sport_of(t, default=None):
    s = series_of(t)
    for pre, sp in SPORT_PREFIX:
        if s.startswith(pre):
            return sp
    return default or "other"


def is_player_prop(t):
    s = series_of(t)
    for pre, _ in SPORT_PREFIX:
        if s.startswith(pre):
            rest = s[len(pre):].replace("PROT", "")
            return bool(rest) and not any(tok in rest for tok in NON_PROP_TOKENS)
    return False


# ---- stage A: book rows ---------------------------------------------------------------
def pt_date(epoch):
    return datetime.fromtimestamp(epoch - 28800, timezone.utc).strftime("%Y-%m-%d")


def build_book_row(raw):
    """CLA-284 book_props row -> stage A row (stage_a_book_rows.jq). None if no name key."""
    keys = name_keys(raw.get("player"))
    if not keys:
        return None
    tw, one = [], []
    for b in (raw.get("books") or {}).values():
        o, u = b.get("o"), b.get("u")
        if o is None:
            continue
        if u is not None:
            tw.append((american_to_implied(o), american_to_implied(u)))
        else:
            one.append(american_to_implied(o))
    s = re.sub(r"[^a-z ]", "", _ascii_lower(raw["player"]))
    toks = [x for x in s.split(" ") if x and x not in SUFFIXES]
    return {
        "d": pt_date(raw["tip"]), "fam": raw["fam"], "n": raw["n"], "kind": raw["kind"],
        "k1": toks[0][0:1] + toks[-1], "k2": toks[0][0:1] + "".join(toks[1:]),
        "pl": raw["player"], "home": raw.get("home"), "away": raw.get("away"),
        "p2": _median(a / (a + b) for a, b in tw),
        "pw2": _median(power_devig(a, b) for a, b in tw), "nb2": len(tw),
        "p1": _median(x / ONE_SIDED_MARGIN for x in one), "raw1": _median(one),
        "nb1": len(one), "snap": raw["snap"], "tip": raw["tip"],
    }


class BookIndex:
    """Index of stage A rows, mirroring the bk / pk objects of stage_b_join_legs.jq."""

    def __init__(self):
        self.bk = {}   # "d|fam|n|key" -> {"open": row, "close": row}
        self.pk = {}   # "d|key" -> set(players)

    def add(self, r):
        base = "%s|%s|%s" % (r["d"], r["fam"], _jq_tostring(r["n"]))
        for k in sorted({r["k1"], r["k2"]}):
            self.pk.setdefault(r["d"] + "|" + k, set()).add(r["pl"])
            slot = self.bk.setdefault(base + "|" + k, {})
            old = slot.get(r["kind"])
            if old is None or (old["nb2"] + old["nb1"]) < (r["nb2"] + r["nb1"]):
                slot[r["kind"]] = r


def match_book(index, ticker):
    """Returns ({"open": row|None, "close": row|None}, ambiguous) or (None, ambiguous)."""
    P = parse_kalshi_prop_ticker(ticker)
    if P["fam"] is None or P["n"] is None:
        return None, False
    base = "%s|%s|%s" % (P["d"], P["fam"], _jq_tostring(P["n"]))
    kk = None
    for c in (P["code"][2:], P["code"][3:], P["code"][4:]):
        if (base + "|" + c) in index.bk:
            kk = c
            break
    if kk is None:
        return None, False
    np_ = len(index.pk.get(P["d"] + "|" + kk, ()))
    if np_ != 1:
        return None, True
    return index.bk[base + "|" + kk], False


# ---- stage B: shadow leg row -------------------------------------------------------------
def band(ask):
    for hi, name in ((0.30, "lt30"), (0.50, "30-50"), (0.70, "50-70"), (0.90, "70-90"),
                     (0.95, "90-95")):
        if ask < hi:
            return name
    return "95+"


def leg_class(leg):
    if leg.get("leg_class"):
        return leg["leg_class"]
    t = leg.get("ticker", "")
    if is_player_prop(t):
        if leg.get("side") == "no":
            return "no_ceiling"
        return "prot_yes" if "PROT" in series_of(t) else "std_yes"
    return "tail_total" if "TOTAL" in series_of(t) else "game_line"


def book_side_prob(row, side):
    """Our-side probability from one stage A row. Two-way: power devig, not recalibrated.
    One-sided: calibrate_one_sided on raw implied Over (= p1 * 1.07)."""
    if row is None:
        return None, None, 0
    if (row.get("nb2") or 0) > 0 and row.get("pw2") is not None:
        return our_side(row["pw2"], side), "two_way_power", row["nb2"]
    if row.get("p1") is not None:
        return calibrate_one_sided(row["p1"] * ONE_SIDED_MARGIN, side), "one_sided_cal", row["nb1"]
    return None, None, 0


def tt_leg(leg, book_row_open=None, book_row_close=None, quote_ts=None, model_p=None,
           require_asof=False):
    """leg: dict(ticker, side, ask, bid, slate_date, sport, game_id, dist_pts, result).

    Book choice: the latest of (close, open) whose snapshot is at or before quote_ts.
    Without a quote_ts the close is used (research replay, as in the CLA-285 tables) and
    tt_book_asof is None. With require_asof=True a later-than-quote book is discarded.
    """
    side = leg.get("side", "yes")
    ask, bid = leg.get("ask"), leg.get("bid")
    cls = leg_class(leg)
    mid = None if (bid is None or ask is None) else (ask + bid) / 2.0
    row, asof = None, None
    cands = [r for r in (book_row_close, book_row_open) if r is not None]
    if quote_ts is not None:
        ok = [r for r in cands if r["snap"] <= quote_ts]
        if ok:
            row, asof = max(ok, key=lambda r: r["snap"]), True
        elif cands and not require_asof:
            row, asof = cands[0], False
    elif cands and not require_asof:
        row = cands[0]
    bp, src, nb = book_side_prob(row, side)
    edge = None if (bp is None or ask is None) else 100.0 * (bp - ask)
    prot90 = cls == "prot_yes" and ask is not None and ask >= PROT_BAND
    dist = leg.get("dist_pts")
    return {
        "schema": SCHEMA_LEG,
        "slate_date": leg.get("slate_date") or parse_kalshi_prop_ticker(leg.get("ticker", ""))["d"],
        "sport": leg.get("sport") or sport_of(leg.get("ticker")),
        "game_id": leg.get("game_id"),
        "ticker": leg.get("ticker"), "side": side, "leg_class": cls,
        "ask": ask, "bid": bid, "tt_mid": mid,
        "tt_width": None if mid is None else ask - bid,
        "tt_band": None if ask is None else band(ask),
        "tt_under30": None if ask is None else ask < 0.30,
        "tt_side_no": side == "no",
        "tt_book_p": bp, "tt_book_src": src, "tt_book_n": nb,
        "tt_book_ts": None if row is None else row["snap"],
        "tt_book_kind": None if row is None else row.get("kind"),
        "tt_book_asof": asof,
        "tt_book_age_min": (None if (row is None or quote_ts is None)
                            else (quote_ts - row["snap"]) / 60.0),
        "tt_edge_pp": edge,
        "tt_edge_buy": None if edge is None else edge >= EDGE_BUY_PP,
        "tt_book_agree": None if edge is None else edge >= 0.0,
        "tt_book_disagree": None if edge is None else edge <= DISAGREE_PP,
        "tt_prot_book_agree": bool(prot90 and edge is not None and edge >= 0.0),
        "tt_prot_book_warn": bool(prot90 and ask < PROT_WARN_TOP and edge is not None
                                  and edge < 0.0),
        "tt_conviction_pp": None if (model_p is None or ask is None) else 100.0 * (model_p - ask),
        "tt_tail25": (cls == "tail_total" and dist is not None and abs(dist) >= 25),
        "p_leg": mid if mid is not None else ask,
        "decision_effect": "none",
        "result": leg.get("result"),
    }


# ---- stage C: ticket audit -----------------------------------------------------------------
def tt_ticket(legs, stake_usd, protected_picks):
    """legs: tt_leg rows. Lint only; verdict is always SHADOW_ONLY."""
    lint = []
    if protected_picks is not True:
        lint.append("PROTECTED_PICKS_OFF")
    prod_ask, p_all, exp_hits, kappas = 1.0, 1.0, 0.0, []
    for L in legs:
        t, sp = L.get("ticker") or "", L.get("sport") or sport_of(L.get("ticker"))
        if L.get("side") == "yes" and is_player_prop(t) and "PROT" not in series_of(t):
            lint.append("YES_PROP_NOT_PROT:" + t)
        if sp == "ncaab":
            lint.append("NCAAB_ON_KALSHI:" + t)
        if sp not in CORE:
            lint.append("NON_CORE_SPORT:" + t)
        if L.get("ask") is not None and L["ask"] < 0.30:
            lint.append("UNDER30_LEG:" + t)
        a, p = L.get("ask"), L.get("p_leg")
        if a is not None:
            prod_ask *= a
        if p is not None:
            p_all *= p
            exp_hits += p
        kappas.append(math.log(a) / math.log(p) if (a and p and 0 < p < 1 and 0 < a < 1) else None)
    mult = None if prod_ask <= 0 else 1.0 / prod_ask
    return {
        "schema": SCHEMA_TICKET, "n_legs": len(legs),
        "product_of_asks": prod_ask, "posted_multiple": mult,
        "exp_hits_mid": exp_hits, "p_all_mid": p_all,
        "stake_usd": round(float(stake_usd), 2),
        "payout_usd_at_product_of_asks": None if mult is None else round(float(stake_usd) * mult, 2),
        "n_prot_book_warn": sum(1 for L in legs if L.get("tt_prot_book_warn")),
        "n_book_disagree": sum(1 for L in legs if L.get("tt_book_disagree")),
        "kappa": kappas, "lint": lint, "verdict": "SHADOW_ONLY", "decision_effect": "none",
    }


# ---- stage D: Dabble 16 ---------------------------------------------------------------------
def tt_dabble16(cands):
    """cands: dicts with game_id, ticker/id, and p_novig (Dabble no-vig) or p_leg.

    Ranks by probability only (never edge or conviction, never the 50-70c band). One leg
    per game first, then fills to exactly 16. Fewer than 16 eligible -> NO_SLIP.
    """
    pool = [c for c in cands if (c.get("sport") or "nba") in CORE]

    def rk(c):
        return c.get("p_novig") if c.get("p_novig") is not None else c.get("p_leg")

    pool = [c for c in pool if rk(c) is not None]
    if len(pool) < DABBLE_LEGS:
        return {"schema": SCHEMA_DABBLE, "status": "NO_SLIP", "n_candidates": len(pool), "legs": []}
    pool.sort(key=lambda c: (-rk(c), str(c.get("ticker") or c.get("id"))))
    picked, seen, used = [], set(), set()
    for i, c in enumerate(pool):
        if c.get("game_id") not in seen:
            seen.add(c.get("game_id"))
            picked.append(c)
            used.add(i)
        if len(picked) == DABBLE_LEGS:
            break
    for i, c in enumerate(pool):
        if len(picked) == DABBLE_LEGS:
            break
        if i not in used:
            picked.append(c)
            used.add(i)
    p_all = 1.0
    for c in picked:
        p_all *= rk(c)
    return {"schema": SCHEMA_DABBLE, "status": "SLIP", "n_candidates": len(pool),
            "legs": picked, "n_legs": len(picked), "p_all": p_all,
            "exp_hits": sum(rk(c) for c in picked), "decision_effect": "none"}


# ---- scorecard --------------------------------------------------------------------------------
FLAGS = ("tt_book_agree", "tt_prot_book_agree", "tt_prot_book_warn", "tt_edge_buy",
         "tt_book_disagree")


def _gap(rows, ref):
    n = len(rows)
    mu = sum(r["result"] - r[ref] for r in rows) / n
    by = {}
    for r in rows:
        by[r["slate_date"]] = by.get(r["slate_date"], 0.0) + (r["result"] - r[ref] - mu)
    D = len(by)
    se = (math.sqrt(sum(v * v for v in by.values()) * D / (D - 1)) / n) if D > 1 else None
    return 100.0 * mu, (None if se is None else 100.0 * se)


def scorecard(rows):
    out = {"schema": SCHEMA_SCORE, "flags": {}}
    for f in FLAGS:
        sel = [r for r in rows if r.get(f) is True and r.get("result") in (0, 1)
               and r.get("ask") is not None]
        if not sel:
            out["flags"][f] = {"n": 0}
            continue
        d_pp, se_pp = _gap(sel, "ask")
        wb = [r for r in sel if r.get("tt_book_p") is not None]
        wp = [r for r in sel if r.get("p_leg") is not None]
        out["flags"][f] = {
            "n": len(sel), "dates": len({r["slate_date"] for r in sel}),
            "hits": sum(r["result"] for r in sel),
            "hit": sum(r["result"] for r in sel) / len(sel),
            "mean_ask": sum(r["ask"] for r in sel) / len(sel),
            "mean_p_leg": (sum(r["p_leg"] for r in wp) / len(wp)) if wp else None,
            "hit_minus_ask_pp": d_pp, "se_pp": se_pp,
            "brier_p_leg": (sum((r["result"] - r["p_leg"]) ** 2 for r in wp) / len(wp)) if wp else None,
            "brier_book": (sum((r["result"] - r["tt_book_p"]) ** 2 for r in wb) / len(wb)) if wb else None,
        }
    return out


# ---- CLI ----------------------------------------------------------------------------------------
def _read_jsonl(path):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def run(legs_path, book_path, out_path, raw_book=False, require_asof=False):
    idx = BookIndex()
    for r in _read_jsonl(book_path):
        row = build_book_row(r) if raw_book else r
        if row is not None:
            idx.add(row)
    n = 0
    with open(out_path, "w") as fo:
        for leg in _read_jsonl(legs_path):
            hit, amb = match_book(idx, leg.get("ticker", ""))
            row = tt_leg(leg, (hit or {}).get("open"), (hit or {}).get("close"),
                         leg.get("quote_ts"), leg.get("model_p"), require_asof)
            row["tt_book_ambiguous"] = amb
            fo.write(json.dumps(row) + "\n")
            n += 1
    return n


def selftest():
    assert abs(american_to_implied(-110) - 110 / 210) < 1e-12
    assert abs(power_devig(110 / 210, 110 / 210) - 0.5) < 1e-9
    P = parse_kalshi_prop_ticker("KXNBAREBPROT-26DEC21DENLAC-DENJMURRAY27-8")
    assert P == {"fam": "rebounds", "prot": True, "d": "2026-12-21", "code": "denjmurray", "n": 8}
    assert name_keys("Jaren Jackson Jr.") == {"jjackson"}
    L = tt_leg({"ticker": "KXNBAREBPROT-26DEC21DENLAC-DENJMURRAY27-8", "side": "yes",
                "ask": 0.92, "bid": None},
               book_row_close={"snap": 1, "kind": "close", "nb2": 0, "pw2": None,
                               "p1": 0.95 / 1.07, "nb1": 1})
    assert L["leg_class"] == "prot_yes" and L["tt_book_src"] == "one_sided_cal"
    assert L["decision_effect"] == "none"
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--legs")
    ap.add_argument("--book", help="stage A rows (book_rows_nba.jsonl) or raw CLA-284 rows with --raw-book")
    ap.add_argument("--raw-book", action="store_true")
    ap.add_argument("--require-asof", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if not (a.legs and a.book and a.out):
        ap.error("--legs, --book and --out are required")
    n = run(a.legs, a.book, a.out, a.raw_book, a.require_asof)
    print(json.dumps({"rows": n, "out": a.out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

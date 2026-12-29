#!/usr/bin/env python3
"""CLA-286 niche open models / repos: shadow-flag prototype (research only).

Stdlib-only port of the jq stage programs saved beside this file:

    s1_cell_state.jq     -> cell_state(ledger_rows)
    s2_wf_placed.jq      -> wf_placed(records)      records = s1 output + ledger rows
    s4_trk_flags.jq      -> trk_flags(rows)
    s5_ticket_replay.jq  -> tickets(records)        records = s1 output + ticket inputs
    s6_forward_seed.jq   -> forward_seed(records)   records = s1 output + candidate legs
    (post-game)          -> postmortem_fill(row, last_pregame_mid, result)
    (summaries.md)       -> gap_summary(rows, price_key, cluster_key, cr1=True)

The fields come from what survived CLA-196 (walk-forward validation of the
same audit section):
  * NEW_CATEGORY  - the evidence-gate half of ryanfrigo/kalshi-ai-trading-bot:
                    fewer than 30 earlier graded placed legs in the sport x class
                    cell, *PROT YES excluded. Shadow flag only, never a veto.
  * MODEL_GAP_WARN / MODEL_GAP_WARN5 - edge-nba style "model minus ask" gap at
                    2c / 5c with ask >= 80c. Logged only; never a reason to add a leg.
  * clv_c / CLV_NEG - SharpLab-style closing-line value of a Kalshi leg
                    (last pre-game mid minus entry ask, in cents). Post-mortem only.
  * PROT_FLOOR_OK - *PROT YES legs qualify only at ask >= 96c.
  * p_leg         - the leg probability is the mid on a tight quote, else None.

Semantics mirror jq exactly: jq round (half away from zero), jq ordering for
comparisons with null (null < any number), `//` (null and false are missing),
`+` with null, and string-substring `inside`.

Safety: this module only reads and writes local JSON lines. It never places
orders, never sends or accepts RFQs, never loads exchange credentials, imports
no exchange client and opens no database.

Not executed in the session that wrote it (python3 was refused there); the jq
stages were executed and the fixtures under tests/ are their outputs.
"""

import argparse
import functools
import json
import math
import sys

# ---- thresholds (module constants) ----
NEW_CAT_N = 30          # cell_prior_n < NEW_CAT_N -> NEW_CATEGORY
TIGHT_WIDTH = 0.0501    # s4: 2 * (ask - mid) <= TIGHT_WIDTH -> tight quote
TIGHT_WIDTH_C = 5       # s6: width_c <= TIGHT_WIDTH_C -> tight quote (missing width -> 99)
GAP_WARN = 0.02         # MODEL_GAP_WARN: cal_p - ask >= GAP_WARN and ask >= WARN_MIN_ASK
GAP_WARN5 = 0.05        # MODEL_GAP_WARN5
WARN_MIN_ASK = 0.80
PROT_FLOOR = 0.96       # *PROT YES qualifies at ask >= PROT_FLOOR
CLV_NEG_C = -2.0        # clv_c <= CLV_NEG_C -> CLV_NEG / bucket "neg"
CLV_POS_C = 2.0         # clv_c >= CLV_POS_C -> bucket "pos"
FORWARD_ASOF = "2026-12-27"
LIVE_SPORTS = ["nba", "nfl", "nhl", "ncaaf", "mlb"]   # NCAAB excluded from live tickets
CORE_SPORTS = ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]


# ---- jq semantics helpers ----
def jround(x):
    """jq round: half away from zero (C round), returned as float."""
    if x is None or isinstance(x, bool):
        raise TypeError("round of non-number")
    a = abs(x)
    f = math.floor(a)
    r = f + 1 if (a - f) >= 0.5 else f
    return math.copysign(float(r), x)


def _rank(v):
    if v is None:
        return 0
    if v is False:
        return 1
    if v is True:
        return 2
    if isinstance(v, (int, float)):
        return 3
    if isinstance(v, str):
        return 4
    if isinstance(v, list):
        return 5
    return 6


def jcmp(a, b):
    ra, rb = _rank(a), _rank(b)
    if ra != rb:
        return -1 if ra < rb else 1
    if ra in (0, 1, 2):
        return 0
    if ra in (3, 4):
        return (a > b) - (a < b)
    if ra == 5:
        for x, y in zip(a, b):
            c = jcmp(x, y)
            if c:
                return c
        return (len(a) > len(b)) - (len(a) < len(b))
    raise TypeError("object comparison not supported in this port")


def jlt(a, b):
    return jcmp(a, b) < 0


def jle(a, b):
    return jcmp(a, b) <= 0


def jge(a, b):
    return jcmp(a, b) >= 0


def jeq(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    return a == b


def jadd(a, b):
    """jq `+`: null is the identity."""
    if a is None:
        return b
    if b is None:
        return a
    return a + b


def jsum(xs):
    """jq add: left fold of `+` starting from null (None for an empty list)."""
    acc = None
    for x in xs:
        acc = jadd(acc, x)
    return acc


def alt(v, d):
    """jq `v // d`: null and false count as missing."""
    return d if (v is None or v is False) else v


def jsorted(xs):
    return sorted(xs, key=functools.cmp_to_key(jcmp))


def junique(xs):
    out = []
    for x in jsorted(xs):
        if not out or jcmp(out[-1], x) != 0:
            out.append(x)
    return out


def jgroup_by(rows, key):
    """jq group_by(.key): stable sort by key in jq order, then consecutive groups."""
    srt = sorted(rows, key=functools.cmp_to_key(lambda r1, r2: jcmp(r1.get(key), r2.get(key))))
    groups = []
    for r in srt:
        if groups and jcmp(groups[-1][0], r.get(key)) == 0:
            groups[-1][1].append(r)
        else:
            groups.append((r.get(key), [r]))
    return groups


def _jcontains(a, b):
    """jq jv_contains for scalars and strings (substring for strings)."""
    if _rank(a) != _rank(b):          # jq kinds differ (true and false are separate kinds)
        return False
    if isinstance(a, str):
        return b in a
    if isinstance(a, list):
        return all(any(_jcontains(x, y) for x in a) for y in b)
    if isinstance(a, dict):
        return all(k in a and _jcontains(a[k], v) for k, v in b.items())
    return jeq(a, b)


def jinside(small_list, big_list):
    """jq `small | inside(big)` for two arrays."""
    return all(any(_jcontains(x, y) for x in big_list) for y in small_list)


# ---- s1: as-of cell state from placed legs ----
def cell_state(ledger_rows, forward_asof=FORWARD_ASOF):
    P = []
    for r in ledger_rows:
        if jeq(r.get("src"), "plc"):
            r2 = dict(r)
            r2["cs"] = jadd(jadd(r.get("sp"), "|"), r.get("c5"))
            P.append(r2)
    D = junique([r.get("d") for r in P]) + [forward_asof]
    out = []
    for A in D:
        sub = [r for r in P if jlt(r.get("d"), A)]
        for cs, grp in jgroup_by(sub, "cs"):
            n = len(grp)
            hits = jsum([r.get("y") for r in grp])
            ask_sum = jround(jsum([r.get("a") for r in grp]) * 10000) / 10000
            row = {
                "asof": A, "cs": cs, "n": n,
                "nd": len(junique([r.get("d") for r in grp])),
                "hits": hits, "ask_sum": ask_sum,
            }
            row["gap_pp"] = jround((hits - ask_sum) / n * 10000) / 100
            out.append(row)
    return out


# ---- s2: walk-forward NEW_CATEGORY flag on placed legs ----
def wf_placed(records):
    S = {}
    rows = []
    for r in records:
        if "asof" in r:
            S[jadd(jadd(r.get("asof"), "|"), r.get("cs"))] = r.get("n")
        elif jeq(r.get("src"), "plc"):
            rows.append(r)
    D = junique([r.get("d") for r in rows])
    out = []
    for r in rows:
        cs = jadd(jadd(r.get("sp"), "|"), r.get("c5"))
        dd = r.get("d")
        di = next((i for i, x in enumerate(D) if jcmp(x, dd) == 0), None)
        o = {
            "d": dd, "sp": r.get("sp"), "c5": r.get("c5"), "cs": cs,
            "prot": r.get("prot"), "a": r.get("a"), "y": r.get("y"), "g": r.get("g"),
            "fam": r.get("fam"), "sd": r.get("sd"), "di": di,
            "n_prior": alt(S.get(jadd(jadd(dd, "|"), cs)), 0),
        }
        o["NEW_CATEGORY"] = jlt(o["n_prior"], NEW_CAT_N) and not jeq(o["c5"], "PROT_YES")
        o["PROT_FLOOR_OK"] = jge(o["a"], PROT_FLOOR) if jeq(o["c5"], "PROT_YES") else None
        out.append(o)
    return out


# ---- s4: tracked-leg flags and CLV ----
def trk_flags(rows):
    out = []
    for r in rows:
        la, lm, fa, c1 = r.get("la"), r.get("lm"), r.get("fa"), r.get("c1")
        if la is None or lm is None or fa is None:
            continue
        o = dict(r)
        o["tight"] = jle(2 * (la - lm), TIGHT_WIDTH)
        o["p_leg"] = lm if o["tight"] else None
        o["model_gap"] = None if c1 is None else jround((c1 - la) * 10000) / 10000
        mg = o["model_gap"]
        o["MODEL_GAP_WARN"] = mg is not None and jge(mg, GAP_WARN) and jge(la, WARN_MIN_ASK)
        o["MODEL_GAP_WARN5"] = mg is not None and jge(mg, GAP_WARN5) and jge(la, WARN_MIN_ASK)
        o["clv_c"] = jround(100 * (lm - fa) * 100) / 100
        if jle(o["clv_c"], CLV_NEG_C):
            o["clv_b"] = "neg"
        elif jge(o["clv_c"], CLV_POS_C):
            o["clv_b"] = "pos"
        else:
            o["clv_b"] = "flat"
        o["CLV_NEG"] = jle(o["clv_c"], CLV_NEG_C)
        out.append(o)
    return out


# ---- s5: ticket-level shadow rows for the pre-bet audit ----
def leg_class5(leg):
    cls = leg.get("cls")
    if jeq(cls, "NO_CEIL"):
        return "NO_PROP"
    if jeq(cls, "PROT_YES") or jeq(cls, "YES_PROP"):
        return cls
    parts = leg["leg"].split(":")
    last = parts[-1] if parts else None
    return jadd("LINE_", last)


def tickets(records):
    S = {}
    T = []
    for r in records:
        if "asof" in r:
            S[jadd(jadd(r.get("asof"), "|"), r.get("cs"))] = r.get("n")
        else:
            T.append(r)
    out = []
    for t in T:
        D = t.get("slate")
        legs = []
        if t.get("legs") is None:
            raise TypeError("Cannot iterate over null (legs)")   # jq .legs[] on null errors too
        for l in t["legs"]:
            c5 = leg_class5(l)
            cs = jadd(jadd(l.get("sport"), "|"), c5)
            lg = {"cs": cs, "c5": c5, "ask": l.get("ask"), "y": l.get("y"),
                  "n_prior": alt(S.get(jadd(jadd(D, "|"), cs)), 0)}
            lg["NEW_CATEGORY"] = jlt(lg["n_prior"], NEW_CAT_N) and not jeq(lg["c5"], "PROT_YES")
            lg["PROT_SUB96"] = jeq(lg["c5"], "PROT_YES") and jlt(lg["ask"], PROT_FLOOR)
            legs.append(lg)
        o = {
            "schema": "cla286.niche_repo.ticket.v1",
            "ticket_id": t.get("ticket_id"), "slate": D, "tag": t.get("tag"),
            "stake_usd": jround(t.get("stake_usd") * 100) / 100,
            "n_legs": len(t["legs"]),
            "legs": legs,
        }
        o["n_new_cat"] = sum(1 for lg in legs if lg["NEW_CATEGORY"])
        o["n_prot_sub96"] = sum(1 for lg in legs if lg["PROT_SUB96"])
        o["exp_misses_ask"] = jround(jsum([1 - lg["ask"] for lg in legs]) * 1000) / 1000
        prod = 1
        for lg in legs:
            prod = prod * lg["ask"]
        o["p_all_ask"] = jround(prod * 100000) / 100000
        o["won"] = all(jeq(lg["y"], 1) for lg in legs)
        o["misses"] = sum(1 for lg in legs if jeq(lg["y"], 0))
        out.append(o)
    return out


# ---- s6: forward shadow leg rows for the parlay builder, Dabble builder, pre-bet audit ----
def forward_seed(records, asof=FORWARD_ASOF):
    S = {}
    rows = []
    for r in records:
        if "asof" in r:
            if jeq(r.get("asof"), asof):
                S[r.get("cs")] = r
        else:
            rows.append(r)
    out = []
    for r in rows:
        cs = jadd(jadd(r.get("sport"), "|"), r.get("class5"))
        c = alt(S.get(cs), {"n": 0, "nd": 0, "gap_pp": None})
        tight = jle(alt(r.get("width_c"), 99), TIGHT_WIDTH_C)
        cal_p, ask = r.get("cal_p"), r.get("ask")
        mg = None if cal_p is None else jround((cal_p - ask) * 10000) / 10000
        cls = r.get("class5")
        sport = r.get("sport")
        o = {
            "schema": "cla286.niche_repo.leg.v1", "shadow_only": True, "asof_date": asof,
            "leg_id": r.get("leg_id"), "ticker": r.get("ticker"), "side": r.get("side"),
            "sport": sport, "family": r.get("family"), "player": r.get("player"),
            "game_id": r.get("game_id"), "tip": r.get("tip"), "quote_t": r.get("quote_t"),
            "is_prot": r.get("is_prot"), "class5": cls, "cell": cs,
            "ask": ask, "bid": r.get("bid"), "mid": r.get("mid"), "width_c": r.get("width_c"),
            "tight_quote": tight,
            "p_leg": r.get("mid") if tight else None,
            "p_leg_src": "mid" if tight else "none_wide_quote",
            "cal_p": cal_p, "model_gap": mg,
            "MODEL_GAP_WARN": mg is not None and jge(mg, GAP_WARN) and jge(ask, WARN_MIN_ASK),
            "MODEL_GAP_WARN5": mg is not None and jge(mg, GAP_WARN5) and jge(ask, WARN_MIN_ASK),
            "cell_prior_n": c.get("n"), "cell_prior_dates": c.get("nd"),
            "cell_track_gap_pp": c.get("gap_pp"),
            "NEW_CATEGORY": jlt(c.get("n"), NEW_CAT_N) and not jeq(cls, "PROT_YES"),
            "PROT_FLOOR_OK": jge(ask, PROT_FLOOR) if jeq(cls, "PROT_YES") else None,
            "NEEDS_PROT_TWIN": jeq(cls, "YES_PROP"),
            "LIVE_EXCLUDED_SPORT": jeq(sport, "ncaab") or not jinside([sport], LIVE_SPORTS),
            "clv_c": None, "CLV_NEG": None, "result": None,
        }
        out.append(o)
    return out


# ---- post-game fill (same CLV arithmetic as s4) ----
def postmortem_fill(row, last_pregame_mid, result):
    row = dict(row)
    if last_pregame_mid is None or row.get("ask") is None:
        row["clv_c"] = None
        row["CLV_NEG"] = None
    else:
        row["clv_c"] = jround(100 * (last_pregame_mid - row["ask"]) * 100) / 100
        row["CLV_NEG"] = jle(row["clv_c"], CLV_NEG_C)
    row["result"] = result
    return row


# ---- date-clustered gap summary (summaries.md `st`) ----
def gap_summary(rows, price_key, cluster_key, cr1=True):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    m = jsum([r["y"] - r[price_key] for r in rows]) / n
    groups = jgroup_by(rows, cluster_key)
    G = len(groups)
    ss = jsum([s * s for s in (jsum([r["y"] - r[price_key] - m for r in g]) for _, g in groups)])
    fac = math.sqrt(G / (G - 1)) if (cr1 and G > 1) else 1
    return {
        "n": n,
        "nd": len(junique([r.get("d") for r in rows])),
        "ng": len(junique([r.get("g") for r in rows])),
        "hit": jround(jsum([r["y"] for r in rows]) / n * 10000) / 100,
        "price": jround(jsum([r[price_key] for r in rows]) / n * 10000) / 100,
        "gap_pp": jround(m * 10000) / 100,
        "se_pp": jround(math.sqrt(ss) / n * fac * 10000) / 100,
    }


# ---- I/O ----
def read_jsonl(paths):
    out = []
    for p in paths:
        with open(p) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    return out


def write_jsonl(rows, fh):
    for r in rows:
        fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-286 shadow prototype (research only; never places orders)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, hlp in [
        ("cell-state", "s1: ledger.jsonl -> cell state"),
        ("wf-placed", "s2: cell_state.jsonl ledger.jsonl -> walk-forward placed legs"),
        ("trk-flags", "s4: tracked first/last panels -> flags"),
        ("tickets", "s5: cell_state.jsonl ticket_inputs.jsonl -> ticket shadow rows"),
        ("seed", "s6: cell_state.jsonl candidates.jsonl -> forward shadow leg rows"),
    ]:
        sp = sub.add_parser(name, help=hlp)
        sp.add_argument("inputs", nargs="+")
    sm = sub.add_parser("summary", help="date-clustered gap summary of a JSONL file")
    sm.add_argument("input")
    sm.add_argument("--price", default="a")
    sm.add_argument("--cluster", default="d")
    sm.add_argument("--flag", default=None, help="keep rows where this field is true")
    sm.add_argument("--cr0", action="store_true", help="no G/(G-1) correction")
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        rows = read_jsonl([a.input])
        if a.flag:
            rows = [r for r in rows if r.get(a.flag) is True]
        print(json.dumps(gap_summary(rows, a.price, a.cluster, cr1=not a.cr0)))
        return 0
    recs = read_jsonl(a.inputs)
    fn = {"cell-state": cell_state, "wf-placed": wf_placed, "trk-flags": trk_flags,
          "tickets": tickets, "seed": forward_seed}[a.cmd]
    write_jsonl(fn(recs), sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())

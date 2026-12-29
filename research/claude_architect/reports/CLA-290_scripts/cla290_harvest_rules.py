#!/usr/bin/env python3
"""CLA-290 prototype: the "top actionable discoveries across the harvest" rules.

Shadow-only, standard library only. NOT EXECUTED in the parallel runner (python3
was refused); every number in the CLA-290 report came from the jq stages saved
beside this file. This port mirrors those stages line for line, and the unittest
file checks parity against fixtures that were produced by running the jq.

What it computes (all stake_usd 0.0, acted_on False):
  leg_shadow(row)          Stage A  per-leg anchor, p_rank, p_price, p_fair, class, flags
  asof_haircut_map(rows)   Stage B  walk-forward ask-band haircut (tested; not better than the mid)
  score / paired_brier_diff        Stage B2/B3 scoring with date-clustered SE
  selection_audit(rows)    Stage C  promotion gate for any cell/class/flag (CLA-200 6.2)
  ticket_audit(legs, fill) Stage D  pre-bet / post-mortem ticket audit, value per $ of a fill
  dabble16(cands)          Stage E  exactly-16 picker, one leg per player, 3 per game,
                                    capped player skipped entirely (never a tighter rung)

Input rows use the CLA-188 dv_rows field names:
  l leg id, se series, sd side, sp sport, d date, g game, a ask, b bid,
  m mid, w width in cents, c production cal_p, y result (0/1).

jq semantics reproduced on purpose (see README "jq quirks"):
  * null < 5 is true in jq, so a row with a bid but a null width counts as tight.
  * jq round() rounds half away from zero (C round), not to even.
  * [x, null] | min is null in jq.
"""
import argparse
import json
import math
import os
import sys
from collections import OrderedDict

SCHEMA = "cla290.leg_shadow.v1"
CORE6 = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
LIVE5 = ("nba", "nfl", "nhl", "ncaaf", "mlb")  # NCAAB legs excluded from live tickets
S3_SERIES = ("KXNBAPTS", "KXNBAAST", "KXNBAPTSPROT", "KXNBAASTPROT")
PROT_HAIRCUT = 0.06      # protected YES quote under 96c (CLA-269, CLA-283; re-measured CLA-290 D3/D4)
PROT_HAIRCUT_BELOW = 0.96
ASK_ONLY_OFFSET = 0.01   # ask - 1c stands in for the mid when no tight quote (CLA-290 Stage B)
TIGHT_WIDTH_C = 5


# ----------------------------------------------------------------- jq helpers
def jround(x):
    """jq round(): half away from zero."""
    if x is None:
        return None
    return math.copysign(math.floor(abs(x) + 0.5), x)


def jlt(x, y):
    """jq comparison x < y where null sorts below every number."""
    if x is None:
        return y is not None
    if y is None:
        return False
    return x < y


def jmin(values):
    """jq min over a list: null is the smallest value."""
    if any(v is None for v in values):
        return None
    return min(values)


def _has(series, *tokens):
    return any(t in series for t in tokens)


def band7(a):
    c = jround(a * 100)
    for cut, name in ((98, "98"), (96, "96"), (94, "94"), (92, "92"), (90, "90"), (85, "85")):
        if c >= cut:
            return name
    return "80"


def band4(a):
    if a < 0.85:
        return "80"
    if a < 0.90:
        return "85"
    if a < 0.95:
        return "90"
    return "95"


def is_tight(row):
    return jlt(row.get("w"), TIGHT_WIDTH_C) and row.get("b") is not None


# ----------------------------------------------------------------- Stage A
def leg_shadow(row):
    """Mirror of stage_a_leg_shadow.jq. Field order matches the jq output."""
    se, sd, sp = row["se"], row["sd"], row.get("sp")
    a, m, c = row.get("a"), row.get("m"), row.get("c")
    prot = "PROT" in se
    prop = not _has(se, "TOTAL", "SPREAD", "GAME")
    tight = is_tight(row)
    if tight:
        anc = m
    elif a is not None:
        anc = a - ASK_ONLY_OFFSET
    else:
        anc = None
    hc = PROT_HAIRCUT if (prot and sd == "yes" and anc is not None and anc < PROT_HAIRCUT_BELOW) else 0
    if prop and sd == "yes":
        cls = "prot_floor"
    elif prop:
        cls = "no_ceiling"
    elif "TOTAL" in se:
        cls = "tail_total"
    elif "SPREAD" in se:
        cls = "alt_spread"
    else:
        cls = "game_line"
    out = OrderedDict()
    out["schema"] = SCHEMA
    out["leg"] = row.get("l")
    out["date"] = row.get("d")
    out["sport"] = sp
    out["series"] = se
    out["side"] = sd
    out["game"] = row.get("g")
    out["ask"] = a
    out["bid"] = row.get("b")
    out["mid"] = m
    out["width_c"] = row.get("w")
    out["cal_p"] = c
    out["y"] = row.get("y")
    out["tight"] = tight
    out["prop"] = prop
    out["prot"] = prot
    out["leg_class"] = cls
    out["anchor"] = anc
    out["anchor_src"] = "mid" if tight else ("ask_minus_1c" if a is not None else "none")
    out["p_rank"] = anc
    # p_price: conservative min(cal_p, anchor) form, LOGGED ONLY (loses to the mid in Stage B)
    out["p_price"] = None if anc is None else jmin([c if c is not None else anc, anc]) - hc
    # p_fair: the leg probability for ticket math and audits
    out["p_fair"] = None if anc is None else anc - hc
    out["ask_haircut_pp"] = jround((a - m) * 1000) / 10 if tight else None
    out["band"] = band7(a)
    out["s3_cell"] = bool(sp == "nba" and sd == "yes" and se in S3_SERIES
                          and a >= 0.90 and a < 0.96 and tight)
    out["placement_series"] = se + "PROT" if (prop and sd == "yes" and not prot) else se
    out["scope_ok"] = sp in CORE6
    out["live_ok"] = (sp in LIVE5) and not (prop and sd == "no")
    out["stake_usd"] = 0
    out["acted_on"] = False
    return out


def shadow_record(row, extra=None):
    """One shadow line for the parlay builder, Dabble builder and pre-bet audit."""
    rec = leg_shadow(row)
    if extra:
        for k, v in extra.items():
            if k in ("stake_usd", "acted_on"):
                continue
            rec[k] = v
    rec["stake_usd"] = 0.0
    rec["acted_on"] = False
    return rec


# ----------------------------------------------------------------- Stage B
def asof_haircut_map(rows, burn_in=7, min_n=100):
    """Mirror of stage_b_wf_haircut.jq: for each date after burn_in dates, the
    ask-band haircut mean(a - y) from strictly earlier tight rows."""
    R = []
    for r in rows:
        if is_tight(r):
            r2 = dict(r)
            r2["bd"] = band7(r["a"])
            R.append(r2)
    dates = sorted(set(r["d"] for r in R))
    out = []
    for t in dates[burn_in:]:
        E = [r for r in R if r["d"] < t]
        H = {}
        for r in E:
            s = H.setdefault(r["bd"], [0, None])
            s[0] += 1
            s[1] = (r["a"] - r["y"]) if s[1] is None else s[1] + (r["a"] - r["y"])
        H = {k: {"n": v[0], "h": v[1] / v[0]} for k, v in H.items()}
        tot = None
        for r in E:
            tot = (r["a"] - r["y"]) if tot is None else tot + (r["a"] - r["y"])
        h0 = tot / len(E)
        for r in R:
            if r["d"] != t:
                continue
            hb = H.get(r["bd"], {"n": 0, "h": h0})
            o = OrderedDict((k, r.get(k)) for k in ("l", "d", "sp", "se", "sd", "bd", "y", "a", "m", "c"))
            o["nb"] = hb["n"]
            o["hb"] = hb["h"] if hb["n"] >= min_n else h0
            o["p_wf"] = o["a"] - o["hb"]
            o["p_min"] = jmin([o["c"], o["m"]])
            o["p_ask1"] = o["a"] - ASK_ONLY_OFFSET
            out.append(o)
    return out


def _jsum(xs):
    s = None
    for x in xs:
        s = x if s is None else s + x
    return s


def score(rows, pcol):
    """n, hit, mean p, bias (hit - p) in points, Brier. Mirrors st(p) in stage_b2."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    h = _jsum(r["y"] for r in rows) / n
    pm = _jsum(r[pcol] for r in rows) / n
    br = _jsum((r[pcol] - r["y"]) * (r[pcol] - r["y"]) for r in rows) / n
    return {"n": n, "hit": jround(h * 1000) / 10, "p": jround(pm * 1000) / 10,
            "bias_pp": jround((h - pm) * 1000) / 10, "brier": jround(br * 10000) / 10000}


def paired_brier_diff(rows, p, q, cluster="d"):
    """Brier(p) - Brier(q) in units of 1e-4 with a cluster-robust SE. Negative = p better."""
    n = len(rows)
    x = [((r[p] - r["y"]) * (r[p] - r["y"])) - ((r[q] - r["y"]) * (r[q] - r["y"])) for r in rows]
    mu = _jsum(x) / n
    groups = OrderedDict()
    for i, r in sorted(enumerate(rows), key=lambda t: (str(t[1][cluster]), t[0])):
        groups.setdefault(r[cluster], []).append(x[i] - mu)
    s = [_jsum(v) for v in groups.values()]
    D = len(s)
    out = {"d_brier_x1e4": jround(mu * 10000 * 100) / 100}
    if D > 1:
        out["se_x1e4"] = jround((math.sqrt((D / (D - 1)) * _jsum(v * v for v in s)) / n) * 10000 * 100) / 100
    else:
        out["se_x1e4"] = None
    return out


# ----------------------------------------------------------------- Stage C
def selection_audit(rows, top_k=3, min_n=100, burn_in=7, cell=None):
    """Mirror of stage_c_selection_audit.jq (CLA-200 P5). Ranks every cell with
    min_n+ earlier legs by hit - ask on earlier dates, scores the best and worst
    top_k cells on the next date. A proposal passes only if its picked cells beat
    all legs forward by >= 1.5 points with z >= 2 on >= 60% of dates (see report)."""
    if cell is None:
        cell = lambda r: r["se"] + ":" + r["sd"] + ":" + band4(r["a"])
    R = [{"d": r["d"], "k": cell(r), "r": r["y"] - r["a"]} for r in rows if jlt(r.get("w"), TIGHT_WIDTH_C)]
    dates = sorted(set(r["d"] for r in R))
    folds = []
    for t in dates[burn_in:]:
        agg = OrderedDict()
        for r in sorted([r for r in R if r["d"] < t], key=lambda z: z["k"]):
            agg.setdefault(r["k"], []).append(r["r"])
        st = [{"k": k, "n": len(v), "mu": _jsum(v) / len(v)} for k, v in agg.items() if len(v) >= min_n]
        st.sort(key=lambda z: z["mu"])  # stable, ties keep key order like jq sort_by
        top = [z["k"] for z in st[-top_k:]]
        bot = [z["k"] for z in st[:top_k]]
        today = [r for r in R if r["d"] == t]

        def grp(sel):
            v = [r["r"] for r in today if sel(r)]
            return {"n": len(v), "s": _jsum(v) if v else 0}
        folds.append({"top_prior": _jsum(z["mu"] for z in st[-top_k:]) / top_k,
                      "bot_prior": _jsum(z["mu"] for z in st[:top_k]) / top_k,
                      "top": grp(lambda r: r["k"] in top),
                      "bot": grp(lambda r: r["k"] in bot),
                      "all": grp(lambda r: True)})

    def pool(g):
        n = _jsum(f[g]["n"] for f in folds)
        s = _jsum(f[g]["s"] for f in folds)
        mu = s / n
        e = [f[g]["s"] - f[g]["n"] * mu for f in folds]
        D = len(folds)
        return {"n": n, "pp": jround(mu * 1000) / 10,
                "se": jround(math.sqrt((D / (D - 1)) * _jsum(v * v for v in e)) / n * 1000) / 10}
    F = len(folds)
    return {"folds": F,
            "top_prior_pp": jround(_jsum(f["top_prior"] for f in folds) / F * 1000) / 10,
            "bot_prior_pp": jround(_jsum(f["bot_prior"] for f in folds) / F * 1000) / 10,
            "top_fwd": pool("top"), "bot_fwd": pool("bot"), "all_fwd": pool("all")}


def selection_audit_pass(proposal_fwd_pp, all_fwd_pp, se_diff, share_dates_positive):
    """Promotion gate for a proposed cell/class/flag (fixed before data)."""
    diff = proposal_fwd_pp - all_fwd_pp
    return diff >= 1.5 and se_diff > 0 and diff / se_diff >= 2.0 and share_dates_positive >= 0.60


# ----------------------------------------------------------------- Stage D
def _prod(xs):
    p = 1
    for x in xs:
        p = p * x
    return p


def ticket_audit(legs, fill=None, min_value_per_usd=0.90):
    """Pre-bet / post-mortem audit of one ticket. legs: dv-format rows (ask-only
    rows are fine: anchor = ask - 1c). fill: {price, contracts, stake} in dollars.
    Uses p_fair (never p_price) for ticket probability and value."""
    S = [leg_shadow(r) for r in legs]
    p_fair = [s["p_fair"] for s in S]
    pa = _prod(s["ask"] for s in S)
    pf = _prod(p_fair)
    out = OrderedDict()
    out["n_legs"] = len(S)
    out["p_ticket_asks"] = pa
    out["p_ticket_fair"] = pf
    out["breakeven_multiplier"] = 1 / pf
    out["posted_multiplier"] = (fill["contracts"] / fill["stake"]) if fill else None
    out["value_per_usd"] = (pf * fill["contracts"] / fill["stake"]) if fill else None
    out["price_over_asks"] = (fill["price"] / pa) if fill else None
    out["expected_misses"] = _jsum(1 - p for p in p_fair)
    out["prot_violations"] = sum(1 for s in S if s["prop"] and s["side"] == "yes" and not s["prot"])
    out["ncaab_legs"] = sum(1 for s in S if s["sport"] == "ncaab")
    out["no_ceiling_legs"] = sum(1 for s in S if s["prop"] and s["side"] == "no")
    out["out_of_scope_legs"] = sum(1 for s in S if not s["scope_ok"])
    ys = [s["y"] for s in S]
    out["all_hit"] = (min(ys) == 1) if all(y is not None for y in ys) else None
    out["p_fair_legs"] = p_fair
    flags = []
    if out["prot_violations"]:
        flags.append("BLOCK_PROT_MISSING")
    if out["ncaab_legs"]:
        flags.append("BLOCK_NCAAB_LIVE")
    if out["out_of_scope_legs"]:
        flags.append("BLOCK_OUT_OF_SCOPE")
    if out["no_ceiling_legs"]:
        flags.append("FLAG_NO_CEILING")
    if fill and out["value_per_usd"] < min_value_per_usd:
        flags.append("FLAG_LOW_VALUE")
    out["verdict_flags"] = flags
    out["stake_usd"] = 0.0
    out["acted_on"] = False
    return out


# ----------------------------------------------------------------- Stage E
def _pk(c):
    return c.get("pk") or c["leg"].split("-")[2]


def dabble_pool(shadow_rows, date):
    """Stage E candidate filter: tight NBA/NHL player props asked 80c+ with cal_p."""
    out = []
    for s in shadow_rows:
        if (s["date"] == date and s["tight"] and s["prop"] and s["sport"] in ("nba", "nhl")
                and s["ask"] >= 0.80 and s["cal_p"] is not None):
            c = dict(s)
            c["pk"] = _pk(c)
            out.append(c)
    return out


def dabble16(cands, key="p_rank", per_game=3, caps=None, n=16):
    """Exactly n legs or ValueError. One leg per player; at most per_game per game.
    A player in caps (pk -> True) is skipped entirely: no tighter rung is taken."""
    caps = caps or {}
    ranked = sorted(cands, key=lambda c: -c[key])  # stable, like jq sort_by(0 - k)
    out, seen, games = [], set(), {}
    for c in ranked:
        if len(out) >= n:
            break
        pk = _pk(c)
        if pk in seen:
            continue
        if caps.get(pk):
            seen.add(pk)
            continue
        g = c["game"]
        if games.get(g, 0) >= per_game:
            continue
        out.append(c)
        seen.add(pk)
        games[g] = games.get(g, 0) + 1
    if len(out) != n:
        raise ValueError("dabble16: %d legs available, slip needs exactly %d" % (len(out), n))
    return out


# ----------------------------------------------------------------- CLI
HERE = os.path.dirname(os.path.abspath(__file__))


def _read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def selftest():
    fin = _read_jsonl(os.path.join(HERE, "fixtures_in.jsonl"))
    fexp = _read_jsonl(os.path.join(HERE, "fixtures_expected.jsonl"))
    for r, e in zip(fin, fexp):
        got = leg_shadow(r)
        for k, v in e.items():
            g = got[k]
            if isinstance(v, float) or isinstance(g, float):
                assert v is not None and g is not None and abs(g - v) < 1e-9, (r["l"], k, g, v)
            else:
                assert g == v, (r["l"], k, g, v)
    with open(os.path.join(HERE, "fixtures_ticket.json")) as f:
        ft = json.load(f)
    t = ticket_audit(_read_jsonl(os.path.join(HERE, ft["legs_in"])), ft["fill"])
    for k, v in ft["expected"].items():
        if isinstance(v, list):
            assert all(abs(a - b) < 1e-9 for a, b in zip(t[k], v)), k
        elif isinstance(v, float):
            assert abs(t[k] - v) < 1e-9, k
        else:
            assert t[k] == v, (k, t[k], v)
    with open(os.path.join(HERE, "fixtures_dabble.json")) as f:
        fd = json.load(f)
    picks = [c["leg"] for c in dabble16(fd["candidates"], per_game=fd["per_game"])]
    assert picks == fd["expected_picks"], picks
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--legs", help="dv_rows-format JSONL input")
    ap.add_argument("--out", help="shadow JSONL output (schema cla290.leg_shadow.v1)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if not (a.legs and a.out):
        ap.error("--legs and --out are required unless --selftest")
    rows = _read_jsonl(a.legs)
    bad = [r.get("l") for r in rows if r.get("sp") not in CORE6]
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(shadow_record(r)) + "\n")
    print(json.dumps({"rows": len(rows), "out_of_scope": len(bad), "out": a.out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

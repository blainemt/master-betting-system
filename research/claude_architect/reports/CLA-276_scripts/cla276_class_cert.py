#!/usr/bin/env python3
"""CLA-276 class-certificate shadow feed: Python port of the jq stages.

STATUS: NOT EXECUTED in the research runner (python3 was refused there). The reference
implementation is the three jq programs beside this file (s1_ledger.jq, s2_cert_state.jq,
s3_leg_rows.jq); every number in the CLA-276 report came from those. Run
`python3 test_cla276_class_cert.py` first: it asserts equality with the jq outputs saved
in tests/golden_*.jsonl. Do not trust any output of this file until that passes.

Research and shadow only. Reads JSONL, writes JSONL. Never opens a database, never calls
a trading API, never changes which legs are placed or how much is staked.

Ledger rows (Stage 1 output schema), one settled leg per line:
    src  "plc" (placed, scored on the ask) | "trk" (tracked, scored on the mid)
    d    slate date YYYY-MM-DD        y   1 hit, 0 miss
    sp   sport (six core sports)      sd  yes | no
    fam  series or market family      prot  true for a *PROT contract
    a    own-side ask   m  own-side mid (trk only)   p  score (ask or mid)
    ct   score in whole cents         c5  five-class label   cs  sport-split class

Candidate rows (schema cla276.candidate.v1): slate, leg, ticker, side, sport, fam, prot,
ask, bid, cal_p, player, market, thr, g, tip, quote_t, y.

Usage:
    python3 cla276_class_cert.py --selftest
    python3 cla276_class_cert.py state --ledger ledger.jsonl --asof 2026-12-27 --out cert_state.jsonl
    python3 cla276_class_cert.py legs --state cert_state.jsonl --cand cand_2026-12-27.jsonl \
        --asof 2026-12-27 --out shadow_legs_2026-12-27.jsonl
"""
import argparse
import json
import math
import re
import sys

Z90 = 1.2816                      # one-sided 90%
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
TARGET = 0.90
GRID_TOP, GRID_BOTTOM = 97, 80    # walk-down grid in cents
MIN_DATES = 3
MAX_WIDTH = 0.0501                # two-sided quote if ask - bid <= 5c
LINE_RE = re.compile("SPREAD|TOTAL|GAME|WIN|spread|total|moneyline")
LEG_SCHEMA = "cla276.class_cert.leg.v1"
CAND_SCHEMA = "cla276.candidate.v1"


# ---------- small helpers that mirror jq behaviour ----------

def jq_round(x):
    """jq `round` is half away from zero; Python round() is half to even."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def r3(x):
    return None if x is None else jq_round(x * 1000) / 1000


def r6(x):
    return None if x is None else jq_round(x * 1000000) / 1000000


def cents(p):
    return int(math.floor(p * 100 + 0.000001))


def _jq_tostring(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def k5(prot, fam, sd):
    """Five-class label. prot wins; then game-line series; then prop by side."""
    if prot:
        return "PROT_YES"
    if LINE_RE.search(fam or ""):
        return "LINE_" + sd
    return "YES_PROP" if sd == "yes" else "NO_PROP"


def class_cs(sport, c5):
    return "PROT_YES" if c5 == "PROT_YES" else "%s|%s" % (sport, c5)


def ledger_row(src, d, sp, sd, fam, prot, a, m, y, g, leg=None):
    """Stage 1 normalisation of one settled leg; returns None if the leg is filtered out.
    plc: 0.5 <= ask < 1, score = ask.  trk: ask - mid <= 0.0251 and mid >= 0.5, score = mid."""
    if src == "plc":
        if a is None or not (0.5 <= a < 1):
            return None
        p, m_out, prot_out = a, None, bool(prot)
    else:
        if a is None or m is None or (a - m) > 0.0251 or m < 0.5:
            return None
        p, m_out, prot_out = m, m, False
    c5 = k5(prot_out, fam, sd)
    return {"src": src, "d": d, "leg": leg, "sp": sp, "sd": sd, "fam": fam, "prot": prot_out,
            "a": a, "m": m_out, "p": p, "y": y, "g": g, "c5": c5, "ct": cents(p),
            "cs": class_cs(sp, c5)}


# ---------- bounds ----------

def wilson_lb(k, n, z=Z90):
    if n == 0:
        return 0.0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt((p * (1 - p) / n) + (z * z / (4 * n * n)))) / (1 + z * z / n)


def cluster_lb(per_date, z=Z90):
    """per_date: list of (n_j, k_j), one entry per slate date (zero-count dates included).
    Ratio-estimator lower bound with a date-clustered SE and the D/(D-1) factor."""
    big_n = sum(n for n, _ in per_date)
    if big_n == 0:
        return 0.0
    d = len(per_date)
    if d < 2:
        return 0.0
    p = sum(k for _, k in per_date) / big_n
    ss = sum((k - p * n) * (k - p * n) for n, k in per_date)
    return p - z * math.sqrt((d / (d - 1)) * ss) / big_n


def cum_by_date(rows):
    """date -> {level: (n, k)} for levels 80..99: legs scored at or above the level."""
    by = {}
    for r in rows:
        by.setdefault(r["d"], []).append(r)
    out = {}
    for d, legs in by.items():
        out[d] = {}
        for level in range(80, 100):
            sel = [x["y"] for x in legs if x["ct"] >= level]
            out[d][level] = (len(sel), sum(sel))
    return out


def lb_at(cum, dates, level, mode):
    v = [cum[d].get(level, (0, 0)) for d in dates]
    big_n = sum(n for n, _ in v)
    if big_n == 0:
        return 0.0
    if mode == "iid":
        return wilson_lb(sum(k for _, k in v), big_n)
    return cluster_lb(v)


def walk_down(cum, dates, target=TARGET, mode="cl"):
    """Fixed-sequence gate: walk the cut down from 97c to 80c, stop at the first failure.
    Returns the last cut that passed, or None if 97c itself fails."""
    lam = None
    for level in range(GRID_TOP, GRID_BOTTOM - 1, -1):
        if lb_at(cum, dates, level, mode) >= target:
            lam = level
        else:
            break
    return lam


# ---------- Stage 2: as-of certificate state ----------

def cert_state(ledger_rows, asof):
    """Same rows, in the same order, as s2_cert_state.jq for one as-of date."""
    hist = [r for r in ledger_rows if r["d"] < asof and r.get("y") is not None]
    out = []
    for src in ("plc", "trk"):
        for keying in ("c5", "cs"):
            groups = {}
            for r in hist:
                if r["src"] == src:
                    groups.setdefault(r[keying], []).append(r)
            for cls in sorted(groups):
                g = groups[cls]
                cum = cum_by_date(g)
                dates = sorted(cum)
                nd = len(dates)
                n90 = sum(cum[d][90][0] for d in dates)
                k90 = sum(cum[d][90][1] for d in dates)
                n95 = sum(cum[d][95][0] for d in dates)
                k95 = sum(cum[d][95][1] for d in dates)
                lam_w = walk_down(cum, dates, TARGET, "iid") if nd >= MIN_DATES else None
                lam_c = walk_down(cum, dates, TARGET, "cl") if nd >= MIN_DATES else None
                lb90 = lb_at(cum, dates, 90, "cl") if nd >= 2 else None
                out.append({
                    "asof": asof, "src": src, "keying": keying, "cls": cls, "nd": nd,
                    "first_d": dates[0], "last_d": dates[-1], "n_all": len(g),
                    "n90": n90, "k90": k90, "n95": n95, "k95": k95,
                    "lam_w": lam_w, "lam_c": lam_c, "lb90": lb90,
                    "ok_w": nd >= MIN_DATES and lam_w is not None and lam_w <= 90,
                    "ok_c": nd >= MIN_DATES and lam_c is not None and lam_c <= 90,
                    "ok_d": nd >= MIN_DATES and lb90 is not None and lb90 >= 0.90,
                })
    bins = {}
    for r in hist:
        if r["src"] == "trk":
            x = jq_round(r["p"] * 200)
            b = bins.setdefault(x, [0, 0])
            b[0] += 1
            b[1] += r["y"]
    out.append({"asof": asof, "src": "trk", "keying": "va_hist",
                "hist": [{"x": x, "n": bins[x][0], "k": bins[x][1]} for x in sorted(bins)]})
    return out


# ---------- Venn-Abers on a histogram ----------

def pav(points):
    """points: list of {x, n, k} sorted by x. Pool-adjacent-violators; returns blocks."""
    blocks = []
    for p in points:
        blocks.append({"n": p["n"], "k": p["k"], "x0": p["x"], "x1": p["x"]})
        while len(blocks) >= 2 and not (blocks[-2]["k"] * blocks[-1]["n"] <= blocks[-1]["k"] * blocks[-2]["n"]):
            b = blocks.pop()
            a = blocks.pop()
            blocks.append({"n": a["n"] + b["n"], "k": a["k"] + b["k"], "x0": a["x0"], "x1": b["x1"]})
    return blocks


def iso_at(blocks, x):
    for b in blocks:
        if b["x0"] <= x <= b["x1"]:
            return b["k"] / b["n"]
    return None


def venn_abers(hist, x):
    """hist: list of {x, n, k}, or dict x -> [n, k]. Returns (p0, p1): the isotonic value at
    bin x with the test point added as a miss, then as a hit."""
    if isinstance(hist, dict):
        hist = [{"x": b, "n": v[0], "k": v[1]} for b, v in hist.items()]
    same = [e for e in hist if e["x"] == x]
    base = [dict(e) for e in hist if e["x"] != x] + [dict(same[0]) if same else {"x": x, "n": 0, "k": 0}]
    base.sort(key=lambda e: e["x"])
    out = []
    for label in (0, 1):
        pts = [dict(e, n=e["n"] + 1, k=e["k"] + label) if e["x"] == x else e for e in base]
        out.append(iso_at(pav(pts), x))
    return out[0], out[1]


# ---------- Stage 3: shadow leg rows ----------

def _pick(m, order, cls):
    a = m.get("%s/cs/%s" % (order[0], cls))
    b = m.get("%s/cs/%s" % (order[1], cls))
    if a is not None and a["nd"] >= MIN_DATES:
        return a
    if b is not None and b["nd"] >= MIN_DATES:
        return b
    return a if a is not None else b


def _is_two_sided(c):
    return c.get("bid") is not None and (c["ask"] - c["bid"]) <= MAX_WIDTH


def leg_rows(state_rows, candidates, asof):
    """Same rows, in candidate order, as s3_leg_rows.jq (schema cla276.class_cert.leg.v1)."""
    state = [r for r in state_rows if "keying" in r and r.get("asof") == asof]
    vh = None
    m = {}
    for r in state:
        if r["keying"] == "va_hist":
            if vh is None:
                vh = r["hist"]
        else:
            m["%s/%s/%s" % (r["src"], r["keying"], r["cls"])] = r
    cands = [c for c in candidates
             if c.get("schema") == CAND_SCHEMA and c.get("slate") == asof
             and c.get("ask") is not None and c.get("sport") in CORE]
    va = {}
    for c in cands:
        if _is_two_sided(c):
            hb = jq_round((c["ask"] + c["bid"]) * 100)
            if hb not in va:
                if vh is None:
                    raise ValueError("no va_hist state row for as-of %s" % asof)
                va[hb] = venn_abers(vh, hb)
    out = []
    for c in cands:
        two = _is_two_sided(c)
        p = (c["ask"] + c["bid"]) / 2 if two else c["ask"]
        ct = cents(p)
        c5 = k5(c.get("prot"), c.get("fam"), c["side"])
        cs = class_cs(c["sport"], c5)
        order = ("trk", "plc") if two else ("plc", "trk")
        s1 = _pick(m, order, cs)
        s0 = m.get("trk/cs/" + cs) if two else m.get("plc/c5/" + c5)
        ok0 = bool(s0 is not None and s0["ok_w"])
        ok1 = bool(s1 is not None and s1["ok_c"])
        ok2 = bool(s1 is not None and s1["ok_d"])
        if s1 is None or s1["nd"] < MIN_DATES:
            reason = "sparse"
        elif ok1:
            reason = "ok"
        else:
            reason = "lb_below_target"
        band = 90 <= ct < 95
        v = va[jq_round((c["ask"] + c["bid"]) * 100)] if two else None
        twin = None
        if c5 == "YES_PROP":
            t = m.get("plc/cs/PROT_YES")
            if t is not None:
                twin = {"leg_class": "PROT_YES", "n_class_dates": t["nd"], "n_ge90": t["n90"],
                        "k_ge90": t["k90"], "n_ge95": t["n95"], "k_ge95": t["k95"],
                        "cert_lambda_cluster_c": t["lam_c"], "cert_ok_v1": t["ok_c"],
                        "min_price_c": 90 if t["ok_c"] else 95}
        have_v = v is not None and v[0] is not None
        dabble_key = None
        if c.get("player") is not None:
            name = "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in c["player"])
            name = re.sub("[^a-z]", "", name)
            parts = [c.get("sport"), name, c.get("market"), _jq_tostring(c.get("thr")), c.get("side")]
            dabble_key = "|".join("" if x is None else x for x in parts)
        flag = (not ok1) and band
        out.append({
            "schema": LEG_SCHEMA, "shadow_only": True, "asof_date": asof,
            "leg_id": c.get("leg"), "ticker": c.get("ticker"), "side": c.get("side"),
            "sport": c.get("sport"), "family": c.get("fam"), "player": c.get("player"),
            "market": c.get("market"), "threshold": c.get("thr"), "game_id": c.get("g"),
            "tip": c.get("tip"), "quote_t": c.get("quote_t"), "is_prot": c.get("prot"),
            "leg_class": cs, "class5": c5, "ask": c.get("ask"), "bid": c.get("bid"),
            "mid": r3(p) if two else None,
            "width_c": jq_round((c["ask"] - c["bid"]) * 100) if c.get("bid") is not None else None,
            "score_type": "mid" if two else "ask", "score_c": ct,
            "p_ref": r3(p if two else c["ask"] - 0.01), "cal_p": c.get("cal_p"),
            "state_src": s1["src"] if s1 is not None else None,
            "n_class_dates": (s1["nd"] if s1 is not None else 0) or 0,
            "n_class_legs_ge90": (s1["n90"] if s1 is not None else 0) or 0,
            "class_hit_ge90": r3(s1["k90"] / s1["n90"]) if (s1 is not None and s1["n90"] > 0) else None,
            "class_lb90_cluster": r3(s1["lb90"]) if s1 is not None else None,
            "cert_lambda_wilson_c": s0["lam_w"] if s0 is not None else None,
            "cert_lambda_cluster_c": s1["lam_c"] if s1 is not None else None,
            "cert_ok_v0": ok0, "cert_ok_v1": ok1, "cert_ok_v2": ok2, "cert_reason": reason,
            "flag_uncertified_sub95": flag, "flag_v0": (not ok0) and band, "flag_v2": (not ok2) and band,
            "min_price_c": 90 if ok1 else 95, "prot_twin": twin,
            "va_p0": r6(v[0]) if v is not None else None,
            "va_p1": r6(v[1]) if v is not None else None,
            "va_p": r6(v[1] / (1 - v[0] + v[1])) if have_v else None,
            "va_width": r6(v[1] - v[0]) if have_v else None,
            "dabble_key": dabble_key,
            "consumers": {"parlay_builder": "log_only", "dabble16": "log_only",
                          "prebet_audit": "info_line" if flag else "none"},
            "y": c.get("y"), "settled_ts": None,
        })
    return out


# ---------- ticket-level Kelly audit and the equal-count harness ----------

def kelly_fraction(p, m):
    """Kelly fraction for win probability p at payout multiple m (payout / all-in stake)."""
    if m is None or m <= 1:
        return None
    return (p * m - 1) / (m - 1)


def ticket_kelly_audit(leg_asks, leg_p_refs, multiple):
    """Audit line only. The action is always flat_stake_only: this never raises a stake."""
    prod_ask = 1.0
    for a in leg_asks:
        prod_ask *= a
    prod_ref = 1.0
    for p in leg_p_refs:
        prod_ref *= p
    k_ask = kelly_fraction(prod_ask, multiple)
    k_ref = kelly_fraction(prod_ref, multiple)
    return {"n_legs": len(leg_asks), "multiple": multiple,
            "prod_ask": prod_ask, "prod_p_ref": prod_ref,
            "kelly_ask": k_ask, "kelly_p_ref": k_ref,
            "kelly_positive_ask": bool(k_ask is not None and k_ask > 0),
            "kelly_positive_p_ref": bool(k_ref is not None and k_ref > 0),
            "action": "flat_stake_only"}


def equal_count_top_n(rows, n, key="p", y="y"):
    """Expected hits of the n highest rows by `key`, sharing ties at the cut (jq topn)."""
    if n == 0:
        return 0
    s = sorted(rows, key=lambda r: -r[key])
    v = s[n - 1][key]
    above = [r for r in s if r[key] > v]
    ties = [r for r in s if r[key] == v]
    return sum(r[y] for r in above) + (n - len(above)) * (sum(r[y] for r in ties) / len(ties))


# ---------- CLI ----------

def _read(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write(path, rows):
    with open(path, "w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def selftest():
    assert abs(wilson_lb(90, 100) - 0.8549) < 1e-3
    assert wilson_lb(0, 0) == 0.0
    assert cluster_lb([(10, 9)]) == 0.0
    assert abs(cluster_lb([(100, 95), (100, 95), (100, 95)]) - 0.95) < 1e-9
    p0, p1 = venn_abers({180: [100, 90], 190: [100, 95]}, 185)
    assert p0 <= p1
    assert k5(True, "KXNBAPTSPROT", "yes") == "PROT_YES"
    assert k5(False, "KXNBATOTAL", "no") == "LINE_no"
    assert k5(False, "player_points", "no") == "NO_PROP"
    assert jq_round(2.5) == 3 and jq_round(184.99999) == 185
    assert kelly_fraction(0.02, 40) < 0
    assert ticket_kelly_audit([0.9, 0.9], [0.89, 0.89], 1.2)["action"] == "flat_stake_only"
    rows = [{"p": 0.97, "y": 1}, {"p": 0.95, "y": 1}, {"p": 0.95, "y": 0}, {"p": 0.93, "y": 1}]
    assert abs(equal_count_top_n(rows, 2) - 1.5) < 1e-12
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-276 class-certificate shadow feed (research only)")
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("state", help="ledger -> as-of certificate state")
    s.add_argument("--ledger", required=True)
    s.add_argument("--asof", required=True)
    s.add_argument("--out", required=True)
    g = sub.add_parser("legs", help="state + candidates -> shadow leg rows")
    g.add_argument("--state", required=True)
    g.add_argument("--cand", required=True)
    g.add_argument("--asof", required=True)
    g.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.cmd == "state":
        rows = cert_state(_read(args.ledger), args.asof)
        _write(args.out, rows)
        print("wrote %d state rows" % len(rows))
        return 0
    if args.cmd == "legs":
        rows = leg_rows(_read(args.state), _read(args.cand), args.asof)
        _write(args.out, rows)
        print("wrote %d shadow leg rows" % len(rows))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())

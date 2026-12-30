#!/usr/bin/env python3
"""CLA-841 prototype: absence-family post-mortem for graded Kalshi tickets.

Research / shadow only. Stdlib only. Reads JSONL, writes JSONL. Never places
orders, never opens SQLite, never reads env vars. NOT EXECUTED in the worker
that wrote it (python3 needed approval); run `python3 -I pm841.py --selftest`
before use.

Mirrors the inline jq programs in README.md:
  flags(leg)                -> absence-family flags (CLA-720/752/791 rules)
  ticket_counterfactual()   -> drop / placebo / swap per flag, two-sided
  walk_forward()            -> rolling-origin shrunk offset, Brier + log loss
  shadow_row()              -> cla841.abs_pm.v1 row (prod_decision UNCHANGED)
"""
import json
import math
import sys
from collections import defaultdict

HOLDOUT_MAX_DATE = "2026-12-26"   # research may not score Dec 27+ outcomes
NHL_TOP_CAP = 10                  # own/opp == 10 => empty box (data defect)

FAMILY = ("NHL_OWN", "NHL_OPP", "NHL_TT_ABS", "S752_YES", "S690", "NBA_NO_TMN")


def _g(d, *ks, default=None):
    for k in ks:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
    return default if d is None else d


def nhl_ok(leg):
    n = leg.get("nhl")
    return bool(n) and not (n.get("own") == NHL_TOP_CAP or n.get("opp") == NHL_TOP_CAP)


def flags(leg):
    """Exact flag definitions (CLA-841 §3). Oracle fields for NHL/NCAAB."""
    f = []
    sp, cls, sd, a = leg.get("sport"), leg.get("cls"), leg.get("sd"), leg.get("a") or 0
    if sp == "nhl" and nhl_ok(leg):
        own, opp, gtop = _g(leg, "nhl", "own", default=0), _g(leg, "nhl", "opp", default=0), _g(leg, "nhl", "gtop", default=0)
        if cls == "PROP_CEILING_NO":
            f.append("NHL_OWN" if own >= 1 else "NHL_OWN0")
            if opp >= 1:
                f.append("NHL_OPP")
        if cls == "TAIL_TOTAL_NO":
            f.append("NHL_TT_ABS" if gtop >= 1 else "NHL_TT_NOABS")
        if cls == "ALT_SPREAD_NO":
            f.append("NHL_SPR_OWN" if own >= 1 else "NHL_SPR_OWN0")
    if sp == "ncaab" and leg.get("ncaab"):
        big = _g(leg, "ncaab", "big")
        if big is not None:
            if cls == "TOTAL_FLOOR_YES":
                f.append("S752_YES" if big else "S752_YES0")
            if cls == "TAIL_TOTAL_NO":
                f.append("S752_NO" if big else "S752_NO0")
            if cls == "ALT_SPREAD_NO" and big:
                f.append("S752_SPR")
    if sp == "nba" and leg.get("nba") is not None:
        tma, tmn = _g(leg, "nba", "tmA"), _g(leg, "nba", "tmN", default=0)
        if sd == "yes" and a >= 0.85 and tma is not None and 180 <= tma < 360:
            f.append("S690")
        if cls == "PROP_CEILING_NO":
            f.append("NBA_NO_TMN" if tmn > 0 else "NBA_NO_TMN0")
    if any(x in FAMILY for x in f):
        f.append("FAMILY")
    return f


def placebo_rescue(n, k, m):
    """P(a random k-of-n drop removes all m misses)."""
    if m > k:
        return 0.0
    p = 1.0
    for i in range(m):
        p *= (k - i) / (n - i)
    return p


def price(leg):
    return leg.get("mid") or leg.get("a") or 0.9


def ticket_counterfactual(legs, flag):
    by_t = defaultdict(list)
    for l in legs:
        by_t[l["ticket"]].append(l)
    out = dict(touched=0, legs=0, missed_caught=0, passed_winners=0, rescued=0,
               placebo=0.0, placebo_var=0.0, win_touched=0, exp_wins_swap=0.0)
    for t in by_t.values():
        n = len(t)
        m = sum(1 for l in t if l["y"] == 0)
        x = [l for l in t if flag in flags(l)]
        k = len(x)
        mx = sum(1 for l in x if l["y"] == 0)
        out["legs"] += k
        out["missed_caught"] += mx
        out["passed_winners"] += k - mx
        if k:
            out["touched"] += 1
        if m > 0 and k > 0:
            p = placebo_rescue(n, k, m)
            out["placebo"] += p
            out["placebo_var"] += p * (1 - p)
            if mx == m:
                out["rescued"] += 1
        if m == 0 and k > 0:
            out["win_touched"] += 1
        if m == mx:  # swap flagged legs for unflagged legs hitting at their price
            out["exp_wins_swap"] += math.exp(sum(math.log(price(l)) for l in x))
    sd = math.sqrt(out["placebo_var"]) or float("nan")
    out["z_vs_placebo"] = (out["rescued"] - out["placebo"]) / sd if sd == sd else None
    return out


def _clip(p, lo=0.01, hi=0.995):
    return min(hi, max(lo, p))


def walk_forward(legs, flag, direction=lambda l: 1, k_shrink=30, cap=0.05, warmup=3):
    """Rolling origin on unique (d, tk, sd) contracts. Returns scored test rows."""
    seen, uniq = set(), []
    for l in sorted(legs, key=lambda r: r["d"]):
        key = (l["d"], l["tk"], l["sd"])
        if key in seen or l.get("a") is None:
            continue
        seen.add(key)
        uniq.append(dict(l, p=price(l), f=flags(l)))
    dates = sorted({u["d"] for u in uniq})
    rows = []
    for D in dates[warmup:]:
        prior = [u for u in uniq if u["d"] < D and flag in u["f"]]
        if prior:
            r = sum((u["y"] - u["p"]) * direction(u) for u in prior) / len(prior)
            g = len({u["game"] for u in prior})
            off = max(-cap, min(cap, r * g / (g + k_shrink)))
        else:
            off = 0.0
        for u in uniq:
            if u["d"] == D and flag in u["f"]:
                rows.append(dict(u, q=_clip(u["p"] + off * direction(u)), off=off))
    return rows


def score(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    bp = sum((r["y"] - r["p"]) ** 2 for r in rows) / n
    bq = sum((r["y"] - r["q"]) ** 2 for r in rows) / n
    ll = lambda f: -sum(math.log(f(r) if r["y"] else 1 - f(r)) for r in rows) / n
    m = bp - bq
    by_g = defaultdict(float)
    cnt = defaultdict(int)
    for r in rows:
        by_g[r["game"]] += (r["y"] - r["p"]) ** 2 - (r["y"] - r["q"]) ** 2
        cnt[r["game"]] += 1
    G = len(by_g)
    se = math.sqrt(sum((v - cnt[g] * m) ** 2 for g, v in by_g.items())) / n
    if G > 1:
        se *= math.sqrt(G / (G - 1))
    return dict(n=n, games=G, brier_p=bp, brier_q=bq, dB_t=(m / se if se > 0 else None),
                ll_p=ll(lambda r: r["p"]), ll_q=ll(lambda r: r["q"]))


def shadow_row(leg, quote_utc, stamp_utc=None, source="oracle_box"):
    """cla841.abs_pm.v1 row. A stamped feature counts only if stamp_utc <= quote_utc."""
    stamped_ok = stamp_utc is not None and stamp_utc <= quote_utc
    return {
        "schema": "cla841.abs_pm.v1",
        "ticket": leg.get("ticket"), "tk": leg.get("tk"), "sd": leg.get("sd"),
        "slate_date": leg.get("d"), "sport": leg.get("sport"), "cls": leg.get("cls"),
        "abs_flags": flags(leg),
        "abs_source": "stamped_lineup" if stamped_ok else source,
        "abs_usable_pregame": stamped_ok,
        "nhl_box_empty": bool(leg.get("nhl")) and not nhl_ok(leg),
        "prod_decision": "UNCHANGED",
        "cla841_action": "LOG_ONLY",  # absence veto forbidden (S841-0)
    }


def _selftest():
    base = dict(ticket="T1", d="2026-12-10", game="G1", sd="no", a=0.9, mid=0.9, y=1)
    nhl_own = dict(base, tk="A", sport="nhl", cls="PROP_CEILING_NO", nhl=dict(own=1, opp=0, gtop=1))
    assert "NHL_OWN" in flags(nhl_own) and "FAMILY" in flags(nhl_own)
    empty = dict(nhl_own, nhl=dict(own=10, opp=10, gtop=20))
    assert flags(empty) == []
    s690 = dict(base, tk="B", sport="nba", sd="yes", cls="PROT_FLOOR_YES", a=0.9, nba=dict(tmN=1, tmA=200))
    assert "S690" in flags(s690)
    assert abs(placebo_rescue(10, 2, 1) - 0.2) < 1e-12 and placebo_rescue(10, 1, 2) == 0.0
    miss = dict(nhl_own, tk="C", y=0)
    plain = dict(base, tk="D", sport="nfl", cls="PROT_FLOOR_YES", sd="yes")
    cf = ticket_counterfactual([miss, plain], "NHL_OWN")
    assert cf["rescued"] == 1 and abs(cf["placebo"] - 0.5) < 1e-12
    row = shadow_row(nhl_own, quote_utc=100, stamp_utc=150)
    assert row["abs_usable_pregame"] is False and row["prod_decision"] == "UNCHANGED"
    legs = [dict(nhl_own, d=f"2026-12-{10 + i:02d}", tk=f"K{i}", game=f"G{i}", y=i % 2) for i in range(6)]
    sc = score(walk_forward(legs, "NHL_OWN"))
    assert sc["n"] == 3
    for l in [ln for ln in legs]:
        assert l["d"] <= HOLDOUT_MAX_DATE
    print("selftest ok (7 asserts)")


def main(argv):
    if "--selftest" in argv:
        _selftest()
        return 0
    if len(argv) < 2:
        print("usage: pm841.py <p841.jsonl> | --selftest")
        return 2
    legs = [json.loads(x) for x in open(argv[1]) if x.strip()]
    legs = [l for l in legs if l.get("d", "") <= HOLDOUT_MAX_DATE and l.get("y") is not None]
    for f in FAMILY + ("FAMILY",):
        print(json.dumps({"flag": f, **ticket_counterfactual(legs, f)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

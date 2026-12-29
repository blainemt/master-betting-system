#!/usr/bin/env python3
"""CLA-544 by-sport transfer shadow writer (research only, UNEXECUTED).

Python was not available in the runner that wrote this file. Every number in
the report came from the jq programs in README.md. Before using this file, run

    python3 by_sport_transfer_shadow.py --score \
        research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl

and check that the arm table equals res_t1b_wf_placed.json to 5 decimals.

Modes
  --shadow POOL.jsonl --prior GRADED.jsonl  -> one cla544.by_sport_shadow.v1 row per leg (stdout)
  --score GRADED.jsonl                      -> walk-forward arm table + S544 flag cells (stdout)

Input leg fields: ticker (or t), sd (side), sp (sport), a (ask), m (mid, optional),
bid (optional), y (0/1, graded only), d (game date YYYY-MM-DD), gk (game key).
wf_plc.jsonl rows with kind != "leg" are skipped.

No live effect: p_leg is the standing anchor (mid if bid >= 0.30 else ask) and is
never adjusted by the shifts, which are logged only. No network, no database.
"""
import argparse
import json
import math
import re
import sys
from collections import defaultdict

K_SHRINK = 50
CLIP_LO, CLIP_HI = 0.5, 0.995
GAME_LINE_RE = re.compile(r"GAME|SPREAD|TOTAL|WINMARGIN|1H|1Q|ML")
CORE4 = {"nba", "nhl", "nfl", "ncaaf"}


def band(a):
    if a < 0.85:
        return "80"
    if a < 0.90:
        return "85"
    if a < 0.96:
        return "90"
    return "96"


def series(leg):
    return (leg.get("ticker") or leg.get("t") or "").split("-")[0]


def cls(leg):
    if leg.get("cls"):
        return leg["cls"]
    s = series(leg)
    if "PROT" in s:
        return "prot_floor_yes" if leg["sd"] == "yes" else "prot_no"
    if GAME_LINE_RE.search(s):
        return "game_line"
    return "prop_no_ceiling" if leg["sd"] == "no" else "std_prop_yes"


def gl_sub(leg):
    s = series(leg)
    if "TEAMTOTAL" in s:
        return "team_total"
    if "TOTAL" in s:
        return "total"
    if "SPREAD" in s or "WINMARGIN" in s:
        return "spread"
    return "ml"


def clip(p):
    return max(CLIP_LO, min(CLIP_HI, p))


def shrink(n, r):
    return r / (n + K_SHRINK)


def flags(leg):
    out = []
    sp, a, sd = leg["sp"], leg["a"], leg["sd"]
    if cls(leg) == "game_line" and gl_sub(leg) in ("total", "team_total") and sd == "no" and a >= 0.85:
        if sp in CORE4:
            out.append("F_TTNO85")
        elif sp == "ncaab":
            out.append("F_TTNO85_PLACEBO")
    if sp == "nhl" and sd == "no" and 0.80 <= a < 0.85 and "KXNHLPTS" in series(leg):
        out.append("F_NHLPTSNO80")
    return out


def eligible(leg):
    return leg.get("kind", "leg") == "leg" and leg.get("a") is not None and 0.80 <= leg["a"] < 0.99


def load(path):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


class Acc:
    """Prior-date residual sums keyed like the jq program (own|sp|cell, all|cell, sp|sp)."""

    def __init__(self):
        self.n = defaultdict(int)
        self.r = defaultdict(float)

    def get(self, k):
        return self.n[k], self.r[k]

    def add(self, leg):
        cell = cell_key(leg)
        res = leg["y"] - leg["a"]
        for k in (f"own|{leg['sp']}|{cell}", f"all|{cell}", f"sp|{leg['sp']}"):
            self.n[k] += 1
            self.r[k] += res


def cell_key(leg):
    return f"{cls(leg)}|{leg['sd']}|{band(leg['a'])}"


def arm_preds(leg, acc):
    cell = cell_key(leg)
    on, orr = acc.get(f"own|{leg['sp']}|{cell}")
    an, ar = acc.get(f"all|{cell}")
    sn, sr = acc.get(f"sp|{leg['sp']}")
    cn, cr = an - on, ar - orr
    a = leg["a"]
    return {
        "p_own": clip(a + shrink(on, orr)),
        "p_all": clip(a + shrink(an, ar)),
        "p_cross": clip(a + shrink(cn, cr)),
        "p_sport": clip(a + shrink(sn, sr)),
        "s_own": shrink(on, orr), "s_cross": shrink(cn, cr),
        "s_pool": shrink(an, ar), "s_sport": shrink(sn, sr),
        "n_own": on, "n_cross": cn,
    }


def walk_forward(legs):
    """Group by game date; score each day with sums from strictly earlier days only."""
    by_day = defaultdict(list)
    for leg in legs:
        by_day[leg["d"]].append(leg)
    acc, out = Acc(), []
    for d in sorted(by_day):
        day = by_day[d]
        for leg in day:
            out.append({**leg, **arm_preds(leg, acc)})
        for leg in day:
            acc.add(leg)
    return out


def clustered(rows, f, key="gk"):
    """Mean of per-leg Brier difference vs ask, game-clustered z (jq sc())."""
    e = [((r["y"] - r[f]) ** 2 - (r["y"] - r["a"]) ** 2, r[key]) for r in rows]
    n = len(e)
    if n == 0:
        return None
    m = sum(x for x, _ in e) / n
    g = defaultdict(float)
    for x, k in e:
        g[k] += x
    ss = sum(v * v for v in g.values())
    z = (m / (math.sqrt(ss) / n)) if ss > 0 else None
    return {"d": round(m, 5), "z": None if z is None else round(z, 2)}


def block(rows):
    n = len(rows)
    return {
        "n": n,
        "G": len({r["gk"] for r in rows}),
        "brier_ask": round(sum((r["y"] - r["a"]) ** 2 for r in rows) / n, 5),
        "own": clustered(rows, "p_own"),
        "pooled": clustered(rows, "p_all"),
        "cross": clustered(rows, "p_cross"),
        "sport_only": clustered(rows, "p_sport"),
    }


def flag_cells(legs, anchor="a"):
    cells = defaultdict(list)
    for leg in legs:
        for f in flags(leg):
            cells[f].append(leg)
    out = {}
    for f, rows in cells.items():
        n = len(rows)
        h = sum(r["y"] for r in rows)
        pa = sum(r[anchor] for r in rows) / n
        g = defaultdict(float)
        for r in rows:
            g[r["gk"]] += r["y"] - r[anchor]
        ss = sum(v * v for v in g.values())
        out[f] = {
            "n": n, "G": len(g), "hits": h, "anchor": anchor,
            "mean_anchor": round(pa, 3),
            "d_pp": round((h / n - pa) * 100, 1),
            "z_game": round((h / n - pa) / (math.sqrt(ss) / n), 2) if ss > 0 else None,
            "p_up": round(binom_upper(n, h, pa), 4),
        }
    return out


def binom_upper(n, k, p):
    lp, lq = math.log(p), math.log(1 - p)
    tot = 0.0
    for i in range(k, n + 1):
        tot += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
    return tot


def p_leg(leg):
    bid, mid = leg.get("bid"), leg.get("m")
    if mid is not None and bid is not None and bid >= 0.30:
        return mid, "mid"
    return leg["a"], "ask"


def shadow_rows(pool, graded, built_at):
    acc = Acc()
    for leg in sorted((g for g in graded if eligible(g) and g.get("y") is not None), key=lambda x: x["d"]):
        acc.add(leg)
    for leg in pool:
        if not eligible(leg):
            continue
        pl, src = p_leg(leg)
        arms = arm_preds(leg, acc)
        yield {
            "schema": "cla544.by_sport_shadow.v1",
            "built_at": built_at,
            "slate_date": leg.get("d"),
            "ticker": leg.get("ticker") or leg.get("t"),
            "side": leg["sd"],
            "sport": leg["sp"],
            "game_key": leg.get("gk"),
            "cls": cls(leg),
            "gl_sub": gl_sub(leg) if cls(leg) == "game_line" else None,
            "band": band(leg["a"]),
            "ask": leg["a"], "bid": leg.get("bid"), "mid": leg.get("m"),
            "p_leg": pl, "p_leg_source": src,
            "s_own": round(arms["s_own"], 4), "s_cross": round(arms["s_cross"], 4),
            "s_pool": round(arms["s_pool"], 4), "s_sport": round(arms["s_sport"], 4),
            "n_own": arms["n_own"], "n_cross": arms["n_cross"],
            "flags": flags(leg),
            "live_effect": "none",
            "outcome": None,
        }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--score")
    ap.add_argument("--shadow")
    ap.add_argument("--prior")
    ap.add_argument("--built-at", default="")
    ap.add_argument("--wf-start", default="2026-12-01", help="score legs with game date > this")
    args = ap.parse_args(argv)
    if args.score:
        legs = [leg for leg in load(args.score) if eligible(leg) and leg.get("y") is not None]
        preds = [r for r in walk_forward(legs) if r["d"] > args.wf_start]
        by_sport = defaultdict(list)
        for r in preds:
            by_sport[r["sp"]].append(r)
        out = {"all": block(preds), "by_sport": [{"sp": s, **block(rs)} for s, rs in sorted(by_sport.items())],
               "flags_vs_ask": flag_cells(legs, "a")}
        print(json.dumps(out))
        return 0
    if args.shadow:
        graded = list(load(args.prior)) if args.prior else []
        for row in shadow_rows(load(args.shadow), graded, args.built_at):
            print(json.dumps(row))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())

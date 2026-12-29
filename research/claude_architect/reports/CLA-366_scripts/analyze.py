"""CLA-366 lane 26b: dominant-side alt lines on Kalshi 85-95c game legs.

Usage: python3 -I analyze.py <jsonl> <out_dir>

PRE-DECLARED BEFORE ANY OUTCOME WAS READ (written 2026-12-27, after structure checks that used no outcomes):

Definitions
  * profit per $1 contract = hit - ask - 0.07*ask*(1-ask); entry at the ask.
  * dominant team of a game, for a leg quoted q minutes before the start = the team backed by an ML row
    (YES on the team, or NO on its opponent) with ask 0.85-0.95, ML quote width <= 5c, and ML quote time at or
    before the leg's quote time (ML minutes-before-start >= q). No such row -> the leg is not in the ML universe.
  * Spread leg direction: DOM when the leg backs the dominant team (YES "DOM wins by N+", or NO on
    "NON wins by N+"), NON when it backs the other team (NO on "DOM wins by N+").
  * bands: lo = ask 0.85-0.89, hi = ask 0.90-0.95. quote filter: all = every row, tight = ask-bid <= 5c.
  * splits: train <= 2026-09-30, test = 2026-10-01..2026-11-30, holdout = 2026-12-01..2026-12-26,
    oos = test+holdout pooled (reported for power only; it is not a fourth independent split).
  * SE: influence-function cluster SE by game and by date (G/(G-1) correction); the larger one is reported.

Variant families (all counted in the ledger, every split):
  B  baselines: Spread legs in every game / in games with no as-of ML row; Total NO and YES in every game.
  S  Spread: DOM mean, NON mean, DOM-NON difference by sport x band x quote filter;
     DOM split into YES and NO sub-types; by ML-ask strength; YES-rows-only dominance definition;
     game-equal-weight version.
  T  Total: NO and YES in ML games, NO-YES, NO (and YES) in ML games minus the same side in games with no
     as-of ML row, by sport x band x quote filter; NO by ML-ask strength.

Decision rule
  * Headline tests: S-DIFF (all sports, both bands, all quotes) and T-NOdiff (NCAAB+NCAAF, both bands, all quotes).
  * NOMINATE a headline only when its sign is the same in test and holdout and |t| >= 2.0 in BOTH.
  * NOMINATE a profitability claim (a leg class with positive after-fee profit) only when mean > 0 with
    t >= 2.0 in BOTH test and holdout.
  * Any other cell (sport, band, quote filter, sub-type) is exploratory and needs |t| >= 3.0 in BOTH test and
    holdout with the same sign.
  * Train-chosen rule: among Spread DOM / NON cells and Total NO cells with train n >= 20, the cell with the
    highest train mean profit is carried to test and holdout and judged by the profitability rule.
  * Anything else -> KILL.
"""
import csv
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder from sys.path
import cla366_lib as L  # noqa: E402

SPLIT_COLS = ("train", "test", "holdout", "oos")


def build_legs(rows):
    """One record per Spread/Total leg with direction tags. Returns (legs, skip_counts)."""
    games = L.group_games(rows)
    legs = []
    skips = defaultdict(int)
    for g, fam in games.items():
        teams = L.teams_string(g)
        for r in fam["Spread"] + fam["Total"]:
            q = r["quote_minutes_before_start"]
            band = L.band_of(r["ask"])
            if band is None:
                skips["ask outside band"] += 1
                continue
            dom, mlask = L.dominant_asof(fam["ML"], teams, q)
            dom_yes, _ = L.dominant_asof(fam["ML"], teams, q, yes_only=True)
            if dom == "CONFLICT":
                skips["ML conflict"] += 1
                continue
            rec = {
                "game": g, "date": r["date"], "sport": r["sport"], "split": L.split_of(r["date"]),
                "fam": r["stat_family"], "side": r["side"], "ask": r["ask"], "bid": r["bid"],
                "hit": r["outcome_hit"], "y": L.profit(r["outcome_hit"], r["ask"]),
                "band": band, "tight": L.is_tight(r), "ml": dom is not None, "mlask": mlask,
                "mlband": L.band_of(mlask) if mlask is not None else None,
                "ticker": r["kalshi_ticker"], "dir": None, "dir_yesdef": None, "kind": None,
            }
            if r["stat_family"] == "Spread":
                t, n = L.spread_ticker_team(r["kalshi_ticker"], teams)
                if t is None:
                    skips["Spread ticker team unresolved"] += 1
                    continue
                backed = t if r["side"] == "yes" else L.other_team(teams, t)
                rec["rung"] = n
                if dom is not None:
                    rec["dir"] = "DOM" if backed == dom else "NON"
                    rec["kind"] = rec["dir"] + "_" + r["side"]
                if dom_yes not in (None, "CONFLICT"):
                    rec["dir_yesdef"] = "DOM" if backed == dom_yes else "NON"
            legs.append(rec)
    return legs, dict(skips)


def in_split(rec, s):
    return rec["split"] == s or (s == "oos" and rec["split"] in ("test", "holdout"))


class Ledger:
    def __init__(self, legs):
        self.legs = legs
        self.rows = []      # long format
        self.order = []     # variant ids in order
        self.rule = {}

    def _emit(self, vid, rule, split, st, kind):
        row = {"variant": vid, "rule": rule, "split": split, "kind": kind}
        row.update(st)
        self.rows.append(row)
        if vid not in self.rule:
            self.rule[vid] = rule
            self.order.append(vid)

    def mean(self, vid, rule, pred):
        for s in SPLIT_COLS:
            recs = [r for r in self.legs if in_split(r, s) and pred(r)]
            st = L.mean_stats(recs)
            if recs:
                st["hit"] = sum(r["hit"] for r in recs) / len(recs)
                st["avg_ask"] = sum(r["ask"] for r in recs) / len(recs)
            self._emit(vid, rule, s, st, "mean")

    def diff(self, vid, rule, pred_a, pred_b):
        for s in SPLIT_COLS:
            a = [r for r in self.legs if in_split(r, s) and pred_a(r)]
            b = [r for r in self.legs if in_split(r, s) and pred_b(r)]
            self._emit(vid, rule, s, L.diff_stats(a, b), "diff")

    def custom(self, vid, rule, split, st, kind):
        self._emit(vid, rule, split, st, kind)


def game_equal_weight(legs, split, pred_a, pred_b):
    """Collapse to one record per game and direction (mean profit of its legs), then compare."""
    def collapse(pred):
        acc = defaultdict(list)
        for r in legs:
            if in_split(r, split) and pred(r):
                acc[(r["game"], r["date"])].append(r["y"])
        return [{"game": g, "date": d, "y": sum(v) / len(v)} for (g, d), v in acc.items()]
    a, b = collapse(pred_a), collapse(pred_b)
    return L.mean_stats(a), L.mean_stats(b), L.diff_stats(a, b)


def run(legs):
    led = Ledger(legs)
    sp = lambda r: r["fam"] == "Spread"   # noqa: E731
    to = lambda r: r["fam"] == "Total"    # noqa: E731

    def q_ok(r, qf):
        return qf == "all" or r["tight"]

    def b_ok(r, band):
        return band == "all" or r["band"] == band

    def s_ok(r, sport):
        if sport == "ALL":
            return True
        if sport == "CB+CF":
            return r["sport"] in ("NCAAB", "NCAAF")
        return r["sport"] == sport

    # ---- B baselines ----
    for qf in ("all", "tight"):
        led.mean("B-SP-every|%s" % qf, "Spread legs, every game, quotes=%s" % qf, lambda r, qf=qf: sp(r) and q_ok(r, qf))
        led.mean("B-SP-noML|%s" % qf, "Spread legs, games with no as-of ML row, quotes=%s" % qf,
                 lambda r, qf=qf: sp(r) and not r["ml"] and q_ok(r, qf))
        led.mean("B-TOT-NO-every|%s" % qf, "Total NO legs, every game, quotes=%s" % qf,
                 lambda r, qf=qf: to(r) and r["side"] == "no" and q_ok(r, qf))
        led.mean("B-TOT-YES-every|%s" % qf, "Total YES legs, every game, quotes=%s" % qf,
                 lambda r, qf=qf: to(r) and r["side"] == "yes" and q_ok(r, qf))

    # ---- S Spread: DOM / NON / DIFF by sport x band x quote ----
    for sport in ("ALL", "NCAAB", "NCAAF", "NBA", "NFL"):
        for band in ("all", "lo", "hi"):
            for qf in ("all", "tight"):
                tag = "%s|%s|%s" % (sport, band, qf)
                desc = "sport=%s band=%s quotes=%s" % (sport, band, qf)
                base = lambda r, sport=sport, band=band, qf=qf: sp(r) and r["ml"] and s_ok(r, sport) and b_ok(r, band) and q_ok(r, qf)  # noqa: E731
                pa = lambda r, base=base: base(r) and r["dir"] == "DOM"   # noqa: E731
                pb = lambda r, base=base: base(r) and r["dir"] == "NON"   # noqa: E731
                led.mean("S-DOM|" + tag, "Spread legs backing the dominant team; " + desc, pa)
                led.mean("S-NON|" + tag, "Spread legs backing the non-dominant team; " + desc, pb)
                led.diff("S-DIFF|" + tag, "DOM minus NON; " + desc, pa, pb)

    # ---- S sub-types ----
    for sport in ("ALL", "NCAAB", "NCAAF"):
        for qf in ("all", "tight"):
            tag = "%s|all|%s" % (sport, qf)
            desc = "sport=%s band=all quotes=%s" % (sport, qf)
            base = lambda r, sport=sport, qf=qf: sp(r) and r["ml"] and s_ok(r, sport) and q_ok(r, qf)  # noqa: E731
            py = lambda r, base=base: base(r) and r["kind"] == "DOM_yes"  # noqa: E731
            pn = lambda r, base=base: base(r) and r["kind"] == "DOM_no"   # noqa: E731
            pb = lambda r, base=base: base(r) and r["dir"] == "NON"       # noqa: E731
            led.mean("S-DOMyes|" + tag, "YES on dominant team wins by N+; " + desc, py)
            led.mean("S-DOMno|" + tag, "NO on non-dominant team wins by N+; " + desc, pn)
            led.diff("S-DIFFyes|" + tag, "DOM YES minus NON; " + desc, py, pb)
            led.diff("S-DIFFno|" + tag, "DOM NO minus NON; " + desc, pn, pb)

    # ---- S by ML strength ----
    for mlb in ("lo", "hi"):
        tag = "ALL|all|all|ml=%s" % mlb
        desc = "all sports, band=all, quotes=all, dominant ML ask band=%s" % mlb
        base = lambda r, mlb=mlb: sp(r) and r["ml"] and r["mlband"] == mlb  # noqa: E731
        pa = lambda r, base=base: base(r) and r["dir"] == "DOM"   # noqa: E731
        pb = lambda r, base=base: base(r) and r["dir"] == "NON"   # noqa: E731
        led.mean("S-DOM|" + tag, "Spread DOM; " + desc, pa)
        led.mean("S-NON|" + tag, "Spread NON; " + desc, pb)
        led.diff("S-DIFF|" + tag, "DOM minus NON; " + desc, pa, pb)

    # ---- S YES-rows-only dominance definition ----
    pa = lambda r: sp(r) and r["dir_yesdef"] == "DOM"  # noqa: E731
    pb = lambda r: sp(r) and r["dir_yesdef"] == "NON"  # noqa: E731
    led.mean("S-DOM|ALL|all|all|yesdef", "Spread DOM, dominance from ML YES rows only; all sports, band=all, quotes=all", pa)
    led.mean("S-NON|ALL|all|all|yesdef", "Spread NON, dominance from ML YES rows only; all sports, band=all, quotes=all", pb)
    led.diff("S-DIFF|ALL|all|all|yesdef", "DOM minus NON, dominance from ML YES rows only", pa, pb)

    # ---- S game-equal-weight ----
    for qf in ("all", "tight"):
        pa = lambda r, qf=qf: sp(r) and r["ml"] and r["dir"] == "DOM" and q_ok(r, qf)  # noqa: E731
        pb = lambda r, qf=qf: sp(r) and r["ml"] and r["dir"] == "NON" and q_ok(r, qf)  # noqa: E731
        for s in SPLIT_COLS:
            ma, mb, d = game_equal_weight(legs, s, pa, pb)
            led.custom("S-DOM|ALL|all|%s|gameEW" % qf, "Spread DOM, one equal-weight record per game; quotes=%s" % qf, s, ma, "mean")
            led.custom("S-NON|ALL|all|%s|gameEW" % qf, "Spread NON, one equal-weight record per game; quotes=%s" % qf, s, mb, "mean")
            led.custom("S-DIFF|ALL|all|%s|gameEW" % qf, "DOM minus NON, one equal-weight record per game and side; quotes=%s" % qf, s, d, "diff")

    # ---- T Totals ----
    for sport in ("ALL", "CB+CF", "NCAAB", "NCAAF", "NBA", "NFL"):
        for band in ("all", "lo", "hi"):
            for qf in ("all", "tight"):
                tag = "%s|%s|%s" % (sport, band, qf)
                desc = "sport=%s band=%s quotes=%s" % (sport, band, qf)
                base = lambda r, sport=sport, band=band, qf=qf: to(r) and s_ok(r, sport) and b_ok(r, band) and q_ok(r, qf)  # noqa: E731
                no_ml = lambda r, base=base: base(r) and r["ml"] and r["side"] == "no"        # noqa: E731
                yes_ml = lambda r, base=base: base(r) and r["ml"] and r["side"] == "yes"      # noqa: E731
                no_ref = lambda r, base=base: base(r) and not r["ml"] and r["side"] == "no"   # noqa: E731
                yes_ref = lambda r, base=base: base(r) and not r["ml"] and r["side"] == "yes"  # noqa: E731
                led.mean("T-NO-ML|" + tag, "Total NO legs in games with a dominant side; " + desc, no_ml)
                led.mean("T-YES-ML|" + tag, "Total YES legs in games with a dominant side; " + desc, yes_ml)
                led.diff("T-NOvYES-ML|" + tag, "Total NO minus Total YES, games with a dominant side; " + desc, no_ml, yes_ml)
                led.mean("T-NO-ref|" + tag, "Total NO legs in games with no as-of ML row; " + desc, no_ref)
                led.diff("T-NOdiff|" + tag, "Total NO: dominant-side games minus no-ML games; " + desc, no_ml, no_ref)
                led.mean("T-YES-ref|" + tag, "Total YES legs in games with no as-of ML row; " + desc, yes_ref)
                led.diff("T-YESdiff|" + tag, "Total YES: dominant-side games minus no-ML games; " + desc, yes_ml, yes_ref)

    # ---- T by ML strength ----
    plo = lambda r: to(r) and r["ml"] and r["side"] == "no" and r["mlband"] == "lo"  # noqa: E731
    phi = lambda r: to(r) and r["ml"] and r["side"] == "no" and r["mlband"] == "hi"  # noqa: E731
    led.mean("T-NO-ML|ALL|all|all|ml=lo", "Total NO, dominant ML ask 0.85-0.89; all sports, band=all, quotes=all", plo)
    led.mean("T-NO-ML|ALL|all|all|ml=hi", "Total NO, dominant ML ask 0.90-0.95; all sports, band=all, quotes=all", phi)
    led.diff("T-NO-MLhi-lo|ALL|all|all", "Total NO: ML ask 0.90-0.95 games minus ML ask 0.85-0.89 games", phi, plo)
    return led


def fmt(x, nd=4):
    if x is None or x != x:
        return ""
    return ("%+." + str(nd) + "f") % x


def write_outputs(led, legs, skips, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    cols = ["variant", "rule", "kind", "split", "n", "na", "nb", "mean", "mean_a", "mean_b", "se_game", "se_date",
            "se", "which", "t", "n_games", "n_dates", "hit", "avg_ask"]
    with open(os.path.join(out_dir, "ledger_long.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in led.rows:
            w.writerow(r)
    by = defaultdict(dict)
    for r in led.rows:
        by[r["variant"]][r["split"]] = r
    lines = ["| # | variant id | rule | train n | train mean | train t | test n | test mean | test t | holdout n | holdout mean | holdout t | oos n | oos mean | oos t |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, vid in enumerate(led.order, 1):
        cells = []
        for s in SPLIT_COLS:
            r = by[vid].get(s, {})
            n = r.get("n", 0)
            if r.get("kind") == "diff" and n:
                ns = "%d/%d" % (r.get("na", 0), r.get("nb", 0))
            else:
                ns = str(n)
            cells += [ns, fmt(r.get("mean")), fmt(r.get("t"), 2)]
        lines.append("| %d | `%s` | %s | %s |" % (i, vid, led.rule[vid], " | ".join(cells)))
    with open(os.path.join(out_dir, "ledger_wide.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(out_dir, "ledger.json"), "w") as f:
        json.dump({"variants": len(led.order), "cells": len(led.rows), "skips": skips, "rows": led.rows}, f)
    # stage file: tagged legs (public quotes plus tags only)
    keep = ["date", "sport", "game", "ticker", "fam", "side", "bid", "ask", "hit", "y", "split", "band", "tight",
            "ml", "mlask", "mlband", "dir", "dir_yesdef", "kind"]
    with open(os.path.join(out_dir, "legs_tagged.jsonl"), "w") as f:
        for r in legs:
            f.write(json.dumps({k: r.get(k) for k in keep}) + "\n")


def main():
    path, out_dir = sys.argv[1], sys.argv[2]
    rows = L.load_rows(path)
    legs, skips = build_legs(rows)
    led = run(legs)
    write_outputs(led, legs, skips, out_dir)
    print("legs tagged", len(legs), "skips", skips)
    print("variants", len(led.order), "ledger cells", len(led.rows))


if __name__ == "__main__":
    main()

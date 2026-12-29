"""CLA-366 extension E: favourite read from Kalshi's own Spread ladder (OUTSIDE the brief's moneyline definition).

Usage: python3 -I extension.py <jsonl> <out_dir>

Why: the brief's rule needs a moneyline row, and the file only holds 85-95c asks, so NBA, NFL and NHL have
almost no labelled games. This extension labels a favourite in every game that has enough Spread rows.

PRE-DECLARED BEFORE ANY EXTENSION OUTCOME WAS READ (2026-12-27):
  For a leg quoted q minutes before the start, use only Spread rows of the same game that are 5c wide or
  tighter and quoted at or before the leg (row minutes-before-start >= q).
  Rule (i)  YES rows: if exactly one team has an in-band YES row ("team wins by N+" at 0.85-0.95), that team is
            the favourite, strength class S2. Both teams -> no label.
  Rule (ii) otherwise, each team's anchor = its NO row with ask closest to 0.90 (ties: smaller N). Both teams
            need an anchor. Favourite = larger anchor N; equal N -> lower anchor ask; still equal -> no label.
            gap = favourite N - other N. Class S1 when gap >= the sport's median gap over all rule-(ii)
            game/quote labels in the file (prices only, no outcomes), else S0.
  strong = S1 or S2.
  Spread legs: DOM = backs the favourite, NON = backs the other team (same tags as the main study).
  Totals: Total NO in strong-favourite games vs weak-favourite (S0) games.
  Bar: exploratory only. A cell needs the same sign and |t| >= 3.0 in BOTH test and holdout. Otherwise KILL.
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder from sys.path
import cla366_lib as L  # noqa: E402
import analyze as A  # noqa: E402


def ladder_label(spread_rows, teams, q):
    """Return (favourite, rule, gap) for a leg quoted q minutes before start, or (None, reason, None)."""
    yes_teams = set()
    anchors = {}
    for r in spread_rows:
        if r["quote_minutes_before_start"] + L.EPS < q or not L.is_tight(r):
            continue
        t, n = L.spread_ticker_team(r["kalshi_ticker"], teams)
        if t is None:
            continue
        if r["side"] == "yes":
            yes_teams.add(t)
        else:
            key = (abs(r["ask"] - 0.90), n)
            if t not in anchors or key < anchors[t][0]:
                anchors[t] = (key, n, r["ask"])
    if len(yes_teams) == 1:
        return next(iter(yes_teams)), "yes", None
    if len(yes_teams) == 2:
        return None, "yes-conflict", None
    if len(anchors) < 2:
        return None, "one-sided", None
    (ta, (_, na, aa)), (tb, (_, nb, ab)) = sorted(anchors.items())
    if na != nb:
        fav = ta if na > nb else tb
    elif abs(aa - ab) > L.EPS:
        fav = ta if aa < ab else tb
    else:
        return None, "tie", None
    return fav, "no", abs(na - nb)


def build(rows):
    games = L.group_games(rows)
    labels = {}
    gaps = defaultdict(list)
    for g, fam in games.items():
        teams = L.teams_string(g)
        for q in set(r["quote_minutes_before_start"] for r in fam["Spread"] + fam["Total"]):
            lab = ladder_label(fam["Spread"], teams, q)
            labels[(g, q)] = lab
            if lab[1] == "no":
                gaps[g.split(":")[0]].append(lab[2])
    med = {}
    for s, v in gaps.items():
        v = sorted(v)
        med[s] = v[len(v) // 2]
    legs = []
    agree = Counter()
    rules = Counter()
    for g, fam in games.items():
        teams = L.teams_string(g)
        sport = g.split(":")[0]
        for r in fam["Spread"] + fam["Total"]:
            q = r["quote_minutes_before_start"]
            fav, rule, gap = labels[(g, q)]
            rules[(L.split_of(r["date"]), sport, r["stat_family"], rule)] += 1
            if fav is None:
                continue
            cls = "S2" if rule == "yes" else ("S1" if gap >= med[sport] else "S0")
            rec = {"game": g, "date": r["date"], "sport": r["sport"], "split": L.split_of(r["date"]),
                   "fam": r["stat_family"], "side": r["side"], "ask": r["ask"], "hit": r["outcome_hit"],
                   "y": L.profit(r["outcome_hit"], r["ask"]), "band": L.band_of(r["ask"]), "tight": L.is_tight(r),
                   "cls": cls, "strong": cls in ("S1", "S2"), "dir": None}
            if r["stat_family"] == "Spread":
                t, n = L.spread_ticker_team(r["kalshi_ticker"], teams)
                if t is None:
                    continue
                backed = t if r["side"] == "yes" else L.other_team(teams, t)
                rec["dir"] = "DOM" if backed == fav else "NON"
                dom_ml, _ = L.dominant_asof(fam["ML"], teams, q)
                if dom_ml not in (None, "CONFLICT"):
                    agree[(cls, dom_ml == fav)] += 1
            legs.append(rec)
    return legs, med, agree, rules


def run(legs):
    led = A.Ledger(legs)
    sp = lambda r: r["fam"] == "Spread"  # noqa: E731

    def ok(r, sport, strength, qf, band="all"):
        if sport != "ALL" and r["sport"] != sport:
            return False
        if strength == "strong" and not r["strong"]:
            return False
        if strength == "weak" and r["strong"]:
            return False
        if qf == "tight" and not r["tight"]:
            return False
        return band == "all" or r["band"] == band

    for sport in ("ALL", "NBA", "NFL", "NHL", "NCAAB", "NCAAF"):
        for strength in ("any", "strong"):
            for qf in ("all", "tight"):
                tag = "%s|all|%s|fav=%s" % (sport, qf, strength)
                desc = "ladder favourite (%s); sport=%s band=all quotes=%s" % (strength, sport, qf)
                pa = lambda r, s=sport, st=strength, qf=qf: sp(r) and ok(r, s, st, qf) and r["dir"] == "DOM"  # noqa: E731
                pb = lambda r, s=sport, st=strength, qf=qf: sp(r) and ok(r, s, st, qf) and r["dir"] == "NON"  # noqa: E731
                led.mean("E-DOM|" + tag, "Spread legs backing the " + desc, pa)
                led.mean("E-NON|" + tag, "Spread legs against the " + desc, pb)
                led.diff("E-DIFF|" + tag, "DOM minus NON, " + desc, pa, pb)
    for band in ("lo", "hi"):
        tag = "ALL|%s|all|fav=any" % band
        desc = "ladder favourite (any); all sports, band=%s, quotes=all" % band
        pa = lambda r, b=band: sp(r) and ok(r, "ALL", "any", "all", b) and r["dir"] == "DOM"  # noqa: E731
        pb = lambda r, b=band: sp(r) and ok(r, "ALL", "any", "all", b) and r["dir"] == "NON"  # noqa: E731
        led.mean("E-DOM|" + tag, "Spread legs backing the " + desc, pa)
        led.mean("E-NON|" + tag, "Spread legs against the " + desc, pb)
        led.diff("E-DIFF|" + tag, "DOM minus NON, " + desc, pa, pb)
    for sport in ("ALL", "NBA", "NFL", "NHL", "NCAAB", "NCAAF"):
        for qf in ("all", "tight"):
            tag = "%s|all|%s" % (sport, qf)
            desc = "sport=%s band=all quotes=%s" % (sport, qf)
            ps = lambda r, s=sport, qf=qf: r["fam"] == "Total" and r["side"] == "no" and ok(r, s, "strong", qf)  # noqa: E731
            pw = lambda r, s=sport, qf=qf: r["fam"] == "Total" and r["side"] == "no" and ok(r, s, "weak", qf)    # noqa: E731
            led.mean("E-TNO-strong|" + tag, "Total NO legs, strong ladder favourite; " + desc, ps)
            led.mean("E-TNO-weak|" + tag, "Total NO legs, weak ladder favourite; " + desc, pw)
            led.diff("E-TNOdiff|" + tag, "Total NO: strong-favourite games minus weak-favourite games; " + desc, ps, pw)
    return led


def main():
    path, out_dir = sys.argv[1], sys.argv[2]
    rows = L.load_rows(path)
    legs, med, agree, rules = build(rows)
    led = run(legs)
    A.write_outputs(led, [], {}, out_dir)
    os.remove(os.path.join(out_dir, "legs_tagged.jsonl"))
    with open(os.path.join(out_dir, "label_checks.json"), "w") as f:
        json.dump({"median_gap_by_sport": med,
                   "agreement_with_ML_label_spread_legs": {"%s|%s" % k: v for k, v in sorted(agree.items())},
                   "label_rule_counts": {"|".join(k): v for k, v in sorted(rules.items())}}, f, indent=1)
    print("labelled legs", len(legs), "variants", len(led.order), "cells", len(led.rows))
    print("median gap by sport", med)
    print("agreement with the ML-based label (Spread legs)", sorted(agree.items()))
    c = Counter()
    for r in legs:
        c[(r["fam"], r["split"], r["sport"], r["cls"])] += 1
    for k in sorted(c):
        print("  ", k, c[k])
    tot = Counter()
    for k, v in rules.items():
        tot[(k[2], k[3])] += v
    print("label rule counts by family", sorted(tot.items()))


if __name__ == "__main__":
    main()

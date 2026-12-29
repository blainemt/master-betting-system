#!/usr/bin/env python3
"""CLA-327 part D/E: price-band, rung and player-volume splits for threes floors, and the
composition (pre-bet fields only) of the Dec 27 placed tickets against the NBA-05 shadow feed.

No results for games on or after 2026-12-27 are read: the ticket files are used for leg
lists, pre-bet quotes and stakes only.
"""
import glob
import json
import math
import re
import sys
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports/"
LEGS = R + "CLA-232_scripts/legs232.jsonl"
SHADOW = R + "CLA-232_scripts/shadow_nba05_2026-12-27.jsonl"
SHLEGS = R + "CLA-232_scripts/shadow_legs_nba05_2026-12-27.jsonl"
BETS = "/workspace/master-betting/data/real_bets/2026-12-27_*.json"
HOLDOUT_FROM = "2026-12-27"
CUT = 0.03
PREBET_LEG_KEYS = ("ticker", "side", "series", "side_ask", "side_bid", "model_p", "phase", "start_utc",
                   "game_key", "player", "player_team", "rung", "leg_type", "kind", "protected", "sport")


def rj(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def zc(lz):
    if lz is None:
        return "NA"
    return "HI" if lz >= CUT else ("LO" if lz <= -CUT else "MID")


def st(rows, key):
    n = len(rows)
    if n == 0:
        return "n=0"
    hit = sum(r["hit"] for r in rows) / n
    ask = sum(r["ask"] for r in rows) / n
    d = [r["hit"] - r["ask"] for r in rows]
    m = sum(d) / n
    g = defaultdict(float)
    for r, x in zip(rows, d):
        g[key(r)] += x - m
    C = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * C / (C - 1)) / n if C > 1 else float("nan")
    return (f"n={n:4d} cl={C:3d} miss={n - sum(r['hit'] for r in rows):3d} hit={hit:.4f} ask={ask:.4f} "
            f"d={m:+.4f} se={se:.4f} brier={sum(x * x for x in d) / n:.5f}")


def part_d():
    legs = [r for r in rj(LEGS) if r.get("sd", "") < HOLDOUT_FROM and r.get("ask") is not None
            and r.get("hit") in (0, 1)]
    trk = [r for r in legs if r["src"] == "trk" and r.get("bid") is not None and r["ask"] - r["bid"] < 0.05]
    plc = [r for r in legs if r["src"] == "plc"]
    kd = lambda r: r["sd"]
    kg = lambda r: (r["sd"], r.get("opp"), r.get("nm"))
    bands = ((0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01))
    print("D1 placed KXNBA3PTPROT YES by ask band (all statuses)")
    p3 = [r for r in plc if r["ser"] == "KXNBA3PTPROT" and r["side"] == "yes"]
    for lo, hi in bands:
        print(f"  {lo:.2f}-{hi:.2f}", st([r for r in p3 if lo <= r["ask"] < hi], kg))
    print("  all      ", st(p3, kg), "dates", sorted({r["sd"] for r in p3}))
    print("D1 placed KXNBA3PTPROT YES by rung")
    for k in sorted({r["k"] for r in p3}):
        print(f"  rung {k}+", st([r for r in p3 if r["k"] == k], kg))
    print("D1 placed KXNBAPTSPROT YES by ask band")
    pp = [r for r in plc if r["ser"] == "KXNBAPTSPROT" and r["side"] == "yes"]
    for lo, hi in bands:
        print(f"  {lo:.2f}-{hi:.2f}", st([r for r in pp if lo <= r["ask"] < hi], kg))
    print("  all      ", st(pp, kg))
    print("D2 tracked plain KXNBA3PT YES (width < 5c) by rung and band")
    t3 = [r for r in trk if r["ser"] == "KXNBA3PT" and r["side"] == "yes"]
    for k in (1, 2, 3):
        for lo, hi in ((0.80, 0.85), (0.85, 0.90), (0.90, 1.01)):
            print(f"  rung {k}+ {lo:.2f}-{hi:.2f}", st([r for r in t3 if r["k"] == k and lo <= r["ask"] < hi], kd))
    # D3 player-side splits on tracked threes YES at 85c+ (needs features)
    f3 = [r for r in t3 if r["ask"] >= 0.85 and r.get("st") == "OK" and r.get("a3") is not None]
    print("D3 tracked plain threes YES 85c+ with features:", st(f3, kd))
    for lab, f in (("attempts/game < 5", lambda r: r["a3"] < 5), ("attempts/game 5 to 7", lambda r: 5 <= r["a3"] < 7),
                   ("attempts/game >= 7", lambda r: r["a3"] >= 7),
                   ("minutes < 28", lambda r: r["pmin"] < 28), ("minutes 28 to 33", lambda r: 28 <= r["pmin"] < 33),
                   ("minutes >= 33", lambda r: r["pmin"] >= 33),
                   ("corner share >= 0.40", lambda r: r["cs"] >= 0.40), ("corner share 0.25 to 0.40", lambda r: 0.25 <= r["cs"] < 0.40),
                   ("corner share < 0.25", lambda r: r["cs"] < 0.25),
                   ("made/game < 2.0", lambda r: r["mu3"] < 2.0), ("made/game 2.0 to 3.0", lambda r: 2.0 <= r["mu3"] < 3.0),
                   ("made/game >= 3.0", lambda r: r["mu3"] >= 3.0),
                   ("opp window stale > 3 d", lambda r: (r.get("d_opp") or 0) > 3),
                   ("opp window fresh <= 3 d", lambda r: (r.get("d_opp") or 0) <= 3)):
        print(f"  {lab:28s}", st([r for r in f3 if f(r)], kd))
    # same on new-only dates
    print("D3b same splits, 1+ rung only, corner share x zone class")
    for cs_lab, cf in (("corner >= 0.40", lambda r: r["cs"] >= 0.40), ("corner < 0.40", lambda r: r["cs"] < 0.40)):
        for c in ("HI", "MID", "LO"):
            print(f"  {cs_lab:16s} {c:4s}", st([r for r in f3 if cf(r) and zc(r["lz"]) == c], kd))


def seg_prefix(ticker):
    parts = ticker.split("-")
    if len(parts) < 3:
        return None, None
    gk = parts[1]
    return gk[7:], re.sub(r"\d+$", "", parts[2])


def part_e():
    sh = {}
    for r in rj(SHADOW):
        if r.get("row_type") == "player":
            sh[(r["kalshi_teams"], r["kalshi_player_prefix"])] = r
    h1 = {r["ticker"] for r in rj(SHLEGS) if r.get("flag_h1")}
    h1_keys = {seg_prefix(t) for t in h1}
    print("E0 shadow player rows", len(sh), "H1-flagged plain tickers", sorted(h1))
    tickets = []
    for path in sorted(glob.glob(BETS)):
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        legs = [{k: l.get(k) for k in PREBET_LEG_KEYS} for l in d.get("legs", [])]
        tickets.append(dict(tag=d.get("tag"), ts=d.get("ts_pt"), stake=d.get("all_in") or d.get("stake") or 0.0,
                            req=d.get("requested_stake"), mult=d.get("target_multiple"), fill=d.get("fill_multiple"),
                            placed=d.get("placed"), verdict=d.get("prebet_audit_verdict"), legs=legs))
    tickets = [t for t in tickets if t["placed"]]
    tot = sum(t["stake"] for t in tickets)
    print(f"E1 placed Dec 27 tickets: {len(tickets)}; all-in dollars ${tot:.2f}; audit verdicts",
          dict((v, sum(1 for t in tickets if t["verdict"] == v)) for v in {t["verdict"] for t in tickets}))
    unit_dollars = defaultdict(float)     # player-night unit -> dollars of tickets that carry it
    unit_tix = defaultdict(int)
    leg_dollars = defaultdict(float)
    def_dollars = defaultdict(float)
    cls_legs = defaultdict(int)
    info = {}
    for t in tickets:
        L = t["legs"]
        ser = defaultdict(int)
        for l in L:
            ser[(l["series"], l["side"])] += 1
        y3 = [l for l in L if l["series"] in ("KXNBA3PTPROT", "KXNBA3PT") and l["side"] == "yes"]
        n3no = [l for l in L if l["series"] == "KXNBA3PT" and l["side"] == "no"]
        per_def = defaultdict(list)
        stacks = 0
        units = defaultdict(set)
        for l in L:
            if l.get("sport") == "NBA" and l.get("player"):
                units[(l["game_key"], l["player"])].add(l["series"])
        for u, s in units.items():
            unit_dollars[u] += t["stake"]
            unit_tix[u] += 1
            if any("3PT" in x for x in s) and any("PTS" in x for x in s):
                stacks += 1
        classes = defaultdict(int)
        for l in y3:
            teams, pref = seg_prefix(l["ticker"])
            row = sh.get((teams, pref))
            c = zc(row["features"]["log_idx_zone"]) if row and row["status"] in ("OK", "OK_STALE") else "NA"
            opp = row["opponent"] if row else "?"
            per_def[(teams, opp)].append(l)
            classes[c] += 1
            leg_dollars[l["ticker"]] += t["stake"]
            info[l["ticker"]] = dict(c=c, opp=opp, ask=l["side_ask"], mp=l["model_p"], player=l["player"],
                                     rung=l["rung"], phase=l["phase"], lz=row["features"]["log_idx_zone"] if row else None,
                                     st=row["status"] if row else None, h1=(teams, pref) in h1_keys,
                                     flags=row["flags"] if row else None, idx_flat=row["features"]["idx_flat"] if row else None,
                                     ub=row["features"]["ub_dp_yes_1plus"] if row else None)
        for k, v in per_def.items():
            def_dollars[k] += t["stake"]
        for c, n in classes.items():
            cls_legs[c] += n
        mx = max((len(v) for v in per_def.values()), default=0)
        print(f"  {t['tag']:26s} ${t['stake']:5.2f} x{t['mult']:<5} legs={len(L):3d} units={len(units):3d} "
              f"3PT-YES={len(y3):2d} (PROT {sum(1 for l in y3 if l['series'].endswith('PROT')):2d}) 3PT-NO={len(n3no):2d} "
              f"class={dict(classes)} max-vs-one-defence={mx} same-player 3PT+PTS stacks={stacks} "
              f"live-phase legs={sum(1 for l in L if l.get('phase') != 'pregame')}")
    print("E2 YES threes ticket-legs by zone class", dict(cls_legs))
    print("E3 distinct YES threes legs on tickets:", len(leg_dollars))
    for tk, dlr in sorted(leg_dollars.items(), key=lambda x: -x[1]):
        i = info[tk]
        print(f"  ${dlr:6.2f} {tk:48s} {i['player'][:22]:22s} {i['rung']}+ ask={i['ask']} model={i['mp']} "
              f"opp={i['opp']} class={i['c']} lz={i['lz']} idx_flat={i['idx_flat']} ub_pp={i['ub']} st={i['st']} "
              f"h1_player_band={i['h1']} phase={i['phase']}")
    print("E4 dollars on tickets with at least one YES threes leg against a defence")
    for k, v in sorted(def_dollars.items(), key=lambda x: -x[1]):
        print(f"  {k[0]} vs {k[1]}: ${v:.2f}")
    top = sorted(unit_dollars.items(), key=lambda x: -x[1])[:12]
    print("E5 player-night units: n =", len(unit_dollars), "; top by dollars of tickets carrying them")
    for u, v in top:
        print(f"  ${v:6.2f} on {unit_tix[u]:2d} tickets  {u}")
    vals = sorted(unit_dollars.values())
    print("   median unit dollars", vals[len(vals) // 2], "max", vals[-1], "share of slate stake at max",
          round(vals[-1] / tot, 3))


if __name__ == "__main__":
    parts = sys.argv[1:] or ["D", "E"]
    if "D" in parts:
        part_d()
    if "E" in parts:
        part_e()

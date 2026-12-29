#!/usr/bin/env python3
"""CLA-632 prototype: MLB-04 quick-hook index x Kalshi steam x rest/IL news x live third-pass state.

RESEARCH / SHADOW ONLY. Never executed by its author (python3 is refused in the
Claude Architect parallel runner); every number in the report came from the inline
jq programs listed in README.md. This port reproduces those passes so a
Python-capable session can check them, and writes shadow rows in the schema of
report section 9. It opens no database, makes no network call, places nothing.

Inputs (all jq-built JSONL extracts, read-only):
  CLA-632_scripts/j632s.jsonl   23,898 Kalshi K legs (May-Sep 2026) + as-of cell + steam
  CLA-632_scripts/all632.jsonl  28,034 Kalshi K legs (Mar-Sep 2026) + rest gap + outcome
  CLA-496_scripts/f496_wf.jsonl 3,556 starts with as-of team cell and pitcher leash

Usage:
  python3 cla632_hook_live_sharp_shadow.py --check        # recompute r1/r5/r6 headline numbers
  python3 cla632_hook_live_sharp_shadow.py --shadow OUT   # write shadow rows (2026 replay)
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

R = Path("/workspace/master-betting/research/claude_architect/reports")
J632S = R / "CLA-632_scripts" / "j632s.jsonl"
ALL632 = R / "CLA-632_scripts" / "all632.jsonl"
F496 = R / "CLA-496_scripts" / "f496_wf.jsonl"

STEAM_DOWN = -0.10   # ladder-sum mid move T-6h -> T-1min, in strikeouts
STEAM_UP = 0.15
SHRINK_LEG = 200     # haircut shrinkage (legs)
SHRINK_SURV = 50     # survival-rate shrinkage (starts)
REQUOTE_CENTS = 0.03 # re-quote trigger on any leg between pool build and placement
MAX_QUOTE_AGE_MIN = 60
MAX_ODDS_AGE_MIN = 10


def load(p: Path):
    with p.open() as fh:
        return [json.loads(x) for x in fh if x.strip()]


def steam_bucket(s6):
    if s6 is None:
        return "na"
    if s6 <= STEAM_DOWN:
        return "D"
    if s6 >= STEAM_UP:
        return "U"
    return "F"


def gap_class(gap):
    if gap is None:
        return "G0_first"
    if gap <= 3:
        return "G1_le3"
    if gap <= 7:
        return "G2_4to7"
    if gap <= 19:
        return "G3_8to19"
    return "G4_IL20p"


def leg_side(m, y):
    """Fold a ladder leg onto the side a ticket would hold. Returns (cls, hit, p)."""
    if m >= 0.85:
        return "F85", y, m
    if m <= 0.15:
        return "C85", 1 - y, 1 - m   # NO ceiling: diagnostic only, banned on tickets
    return "mid", y, m


def clustered_z(rows, key="date"):
    """sum(e) / sqrt(sum over clusters of (sum e)^2), as in the jq passes."""
    tot = sum(r["e"] for r in rows)
    by = defaultdict(float)
    for r in rows:
        by[r[key]] += r["e"]
    den = math.sqrt(sum(v * v for v in by.values()))
    return None if den == 0 or len(rows) < 5 else tot / den


def summarize(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    return {
        "n": n,
        "hit": round(100 * sum(r["h"] for r in rows) / n, 1),
        "mid": round(100 * sum(r["p"] for r in rows) / n, 1),
        "exc_pts": round(100 * sum(r["e"] for r in rows) / n, 2),
        "z": None if (z := clustered_z(rows)) is None else round(z, 2),
    }


def pass_r1(legs):
    out = defaultdict(list)
    for x in legs:
        cls, h, p = leg_side((x["a"] + x["b"]) / 2, x["y"])
        row = {"date": x["date"], "h": h, "p": p, "e": h - p}
        sb = steam_bucket(x.get("s6"))
        out[f"{cls}|{sb}"].append(row)
        if cls != "mid":
            out[f"{cls}|{x['cell']}|{sb}"].append(row)
    return {k: summarize(v) for k, v in sorted(out.items())}


def leash_third(row, lo, hi):
    if row.get("pn", 0) < 5:
        return "P0"
    if row["ppa"] <= lo:
        return "Ps"
    if row["ppa"] >= hi:
        return "Pl"
    return "Pm"


def pass_r5(starts):
    """Walk-forward live third-pass survival: league vs team cell vs pitcher leash vs both."""
    res = {}
    for a, b in ((18, 22), (21, 25)):
        preds = []
        for mo in ("06", "07", "08", "09"):
            cut = f"2026-{mo}-01"
            train = [s for s in starts if s["date"] < cut]
            q = sorted(s["ppa"] for s in train if s.get("pn", 0) >= 5)
            lo, hi = q[int(len(q) * 0.333)], q[int(len(q) * 0.667)]
            tt = [s for s in train if s["pa"] >= a]
            y_of = lambda s: 1 if s["pa"] >= b else 0  # noqa: E731
            b0 = sum(y_of(s) for s in tt) / len(tt)

            def shrunk(group, base):
                return (sum(y_of(s) for s in group) + SHRINK_SURV * base) / (len(group) + SHRINK_SURV)

            g_cell, g_pt, g_both = defaultdict(list), defaultdict(list), defaultdict(list)
            for s in tt:
                pt = leash_third(s, lo, hi)
                g_cell[s["cell"]].append(s)
                g_pt[pt].append(s)
                g_both[(pt, s["cell"])].append(s)
            pc = {k: shrunk(v, b0) for k, v in g_cell.items()}
            p1 = {k: shrunk(v, b0) for k, v in g_pt.items()}
            p2 = {k: shrunk(v, p1[k[0]]) for k, v in g_both.items()}
            for s in starts:
                if s["date"][5:7] != mo or s["pa"] < a:
                    continue
                pt = leash_third(s, lo, hi)
                preds.append({"date": s["date"], "y": y_of(s), "p0": b0,
                              "pc": pc.get(s["cell"], b0), "p1": p1.get(pt, b0),
                              "p2": p2.get((pt, s["cell"]), p1.get(pt, b0))})

        def brier(k):
            return sum((r["y"] - r[k]) ** 2 for r in preds) / len(preds)

        def gain_z(ka, kb):
            rows = [{"date": r["date"], "e": (r["y"] - r[ka]) ** 2 - (r["y"] - r[kb]) ** 2} for r in preds]
            return round(clustered_z(rows), 2)

        res[f"{a}->{b}"] = {"n": len(preds), "brier": {k: round(brier(k), 4) for k in ("p0", "pc", "p1", "p2")},
                            "z_cell_vs_league": gain_z("p0", "pc"), "z_leash_vs_league": gain_z("p0", "p1"),
                            "z_both_vs_leash": gain_z("p1", "p2")}
    return res


def pass_r6(legs):
    """Walk-forward NO-ceiling haircut by cell x steam (shrunk n+200), Brier vs the mid."""
    c = []
    for x in legs:
        m = (x["a"] + x["b"]) / 2
        if m <= 0.15:
            c.append({**x, "h": 1 - x["y"], "p": 1 - m, "sb": steam_bucket(x.get("s6"))})
    preds = []
    for mo in ("06", "07", "08", "09"):
        cut = f"2026-{mo}-01"
        g = defaultdict(list)
        for x in c:
            if x["date"] < cut:
                g[(x["cell"], x["sb"])].append(x["h"] - x["p"])
        hc = {k: sum(v) / (len(v) + SHRINK_LEG) for k, v in g.items()}
        for x in c:
            if x["date"][5:7] == mo:
                q = min(0.995, max(0.01, x["p"] + hc.get((x["cell"], x["sb"]), 0.0)))
                preds.append({"date": x["date"], "e": (x["h"] - x["p"]) ** 2 - (x["h"] - q) ** 2})
    return {"n": len(preds), "z_cell_x_steam_vs_mid": round(clustered_z(preds), 2)}


# --------------------------------------------------------------------------- shadow writer
def shadow_row(leg, start, ctx):
    """One shadow row per candidate MLB pitcher leg (schema: report section 9).

    `ctx` carries feed facts at evaluation time: odds_age_min, kalshi_quote_age_min,
    pool_mid, starter_confirmed, lineup_confirmed, live (dict or None).
    """
    m = (leg["a"] + leg["b"]) / 2
    cls, _, p_side = leg_side(m, 0)
    sb = steam_bucket(leg.get("s6"))
    gc = gap_class(start.get("gap"))
    flags, action = [], "pass"
    if not ctx.get("starter_confirmed", True):
        flags.append("STARTER_UNCONFIRMED"); action = "hold"
    if ctx.get("kalshi_quote_age_min", 0) > MAX_QUOTE_AGE_MIN:
        flags.append("STALE_KALSHI_QUOTE"); action = "requote"
    if ctx.get("odds_age_min", 0) > MAX_ODDS_AGE_MIN:
        flags.append("STALE_ODDS_SNAPSHOT")
    if ctx.get("pool_mid") is not None and abs(m - ctx["pool_mid"]) >= REQUOTE_CENTS:
        flags.append("MOVED_SINCE_POOL"); action = "requote"
    if cls == "C85":
        flags.append("NO_CEILING_BANNED"); action = "veto"
    if gc == "G0_first" and start["date"][5:7] in ("03", "04"):
        flags.append("SEASON_FIRST_START")
    if gc == "G4_IL20p":
        flags.append("IL_RETURN_PRICED")
    if start.get("cell") == "L" and sb != "D":
        flags.append("LONG_LEASH_NO_DOWN_STEAM_SHADOW")
    return {
        "schema": "cla632_shadow_v1", "date": leg["date"], "game_pk": leg["gp"], "pitcher": leg["pid"],
        "rung": leg["r"], "side": "yes" if cls != "C85" else "no", "leg_class": cls,
        "mid": round(m, 4), "p_side_mid": round(p_side, 4), "p_used": round(p_side, 4),
        "steam_s6_k": leg.get("s6"), "steam_bucket": sb, "team_cell": start.get("cell"),
        "leash_ppa": start.get("ppa"), "rest_gap_days": start.get("gap"), "gap_class": gc,
        "live": ctx.get("live"), "flags": flags, "action": action,
        "note": "shadow only; p_used = mid (no MLB-04 adjustment is promoted)",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--shadow")
    a = ap.parse_args()
    legs = load(J632S)
    if a.check:
        r1 = pass_r1(legs)
        print(json.dumps({k: r1[k] for k in ("C85|D", "C85|F", "C85|L|D", "C85|L|F", "F85|D", "F85|U")}, indent=1))
        print(json.dumps(pass_r5(load(F496)), indent=1))
        print(json.dumps(pass_r6(legs), indent=1))
    if a.shadow:
        gaps = {(x["date"], x["gp"], x["pid"]): x.get("gap") for x in load(ALL632)}
        with open(a.shadow, "w") as fh:
            for x in legs:
                st = {"date": x["date"], "cell": x["cell"], "ppa": x["ppa"], "gap": gaps.get((x["date"], x["gp"], x["pid"]))}
                fh.write(json.dumps(shadow_row(x, st, {"starter_confirmed": True})) + "\n")


if __name__ == "__main__":
    main()

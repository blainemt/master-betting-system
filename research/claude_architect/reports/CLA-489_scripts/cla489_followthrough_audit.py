#!/usr/bin/env python3
"""CLA-489 follow-through audit prototype (research / shadow only).

NOT EXECUTED in the authoring runner (python3 was unavailable); the inline jq
programs in README.md are the reference. Standard library only. Reads JSONL,
writes JSONL beside this file. Never touches SQLite, never places orders,
never reads credentials.

Modes
  legs        --in legs453.jsonl [--date 2026-12-26] [--floor 0.80]
              -> cla489.gap_leg.v2 rows (G2, G3, G4, G5 flags)
  tickets     --in <legs v2 jsonl>
              -> cla489.gap_ticket.v2 rows (p_clean_anchor, rfq posted_pred, verdict)
  fair-needed --target 250 [--single] [--stack]
              -> fair multiple a requested posted multiple needs under the RFQ fit
  rfq-cells   --in fills_sp.jsonl
              -> date-clustered residual cells (single sport, stacking)

Parity target (legs mode, --date 2026-12-26, default floor 0.80):
  1,548 rows, 34 tickets, 395 unique legs; G2 231, G3 88, G4 690, G5 39;
  G5 unique legs 27 hitting 0.889 vs anchor 0.834.
"""
import argparse
import json
import math
import re
import sys
from collections import defaultdict

TWO_SIDED = {"TIGHT", "WIDE_5_7C", "WIDE_BID_BACKED"}
BOOSTER_WHITELIST = {"TAIL_TOTAL_NO"}  # only when added as a vetted booster
FLOOR_RE = re.compile(r"_([789][05])(?:_|X|$)")
RFQ_A, RFQ_B = -0.541, 0.203          # CLA-460 fit, Dec 1-16
C_SINGLE_CONSERVATIVE = 0.25          # CLA-460 split halves
C_SINGLE_CONTRAST = 0.33              # CLA-489 date-clustered contrast
C_STACK = 0.48                        # CLA-489 date mean, > 6 legs per game


def read_jsonl(path):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def tag_floor(tag):
    m = FLOOR_RE.search(tag or "")
    return int(m.group(1)) / 100.0 if m else None


def leg_row(r, default_floor=0.80, requested_floor=None):
    a = r.get("a")
    if a is None:
        return None
    pm = r.get("cp") if r.get("cp") is not None else r.get("p_engine")
    two = r.get("qc") in TWO_SIDED and r.get("mid") is not None
    p_anchor = r["mid"] if two else a
    fl = requested_floor if requested_floor is not None else tag_floor(r.get("tag"))
    floor_eff = fl if fl is not None else default_floor
    b = r.get("b")
    g5 = (a >= floor_eff - 0.001) and (p_anchor < floor_eff - 0.001)
    if r.get("cls") in BOOSTER_WHITELIST and r.get("booster_vetted"):
        g5 = False
    return {
        "schema": "cla489.gap_leg.v2",
        "d": r.get("d"), "ticket": r.get("ticket"), "tag": r.get("tag"),
        "tk": r.get("tk"), "sd": r.get("sd"), "sport": r.get("sport"),
        "cls": r.get("cls"), "qc": r.get("qc"), "game": r.get("game"),
        "ask": a, "bid": b, "mid": r.get("mid"),
        "width_c": round((a - b) * 100) if b is not None else None,
        "p_model": pm, "p_anchor": p_anchor,
        "anchor_src": "mid" if two else "ask",
        "floor_eff": floor_eff,
        "G2_model_over_2c": (pm is not None) and (pm - p_anchor >= 0.0199),
        "G3_floor_on_proxy": a < floor_eff - 0.001,
        "G5_floor_on_anchor": g5,
        "G4_prot_lt96_ref": bool(r.get("prot_below_96")) and r.get("sd") == "yes",
        "y": r.get("y"),
    }


def lm_pred(fair, single=False, stack=False, c_single=C_SINGLE_CONSERVATIVE):
    if fair < 25:
        return 0.0
    return RFQ_A + RFQ_B * math.log(fair) - c_single * single + C_STACK * stack


def fair_needed(target, single=False, stack=False, c_single=C_SINGLE_CONSERVATIVE):
    # posted = F * exp(-lm) = exp(-a) * F^(1-b) * exp(c), c = c_single*single - C_STACK*stack
    c = c_single * single - C_STACK * stack
    return (target / math.exp(-RFQ_A + c)) ** (1.0 / (1.0 - RFQ_B))


def game_of(leg):
    if leg.get("game"):
        return leg["game"]
    parts = (leg.get("tk") or "").split("-")
    return parts[1] if len(parts) > 1 else None


def ticket_rows(legs):
    by_t = defaultdict(list)
    for l in legs:
        by_t[l["ticket"]].append(l)
    for t, rows in by_t.items():
        p_anchor = math.exp(sum(math.log(max(r["p_anchor"], 1e-9)) for r in rows))
        fair = math.exp(-sum(math.log(max(r["ask"], 1e-9)) for r in rows))
        sports = {r["sport"] for r in rows}
        per_game = defaultdict(int)
        for r in rows:
            per_game[game_of(r)] += 1
        mlpg = max(per_game.values())
        single, stack = len(sports) == 1, mlpg > 6
        lm = lm_pred(fair, single, stack)
        pm_ok = all(r["p_model"] is not None for r in rows)
        claim = (math.exp(sum(math.log(max(r["p_model"], 1e-9)) for r in rows)) / p_anchor) if pm_ok else None
        if any(r["G3_floor_on_proxy"] for r in rows):
            verdict = "BLOCK"
        elif any(r["G4_prot_lt96_ref"] or r["G5_floor_on_anchor"] for r in rows) or stack:
            verdict = "WARN"
        else:
            verdict = "PASS"
        yield {
            "schema": "cla489.gap_ticket.v2", "ticket": t, "tag": rows[0]["tag"],
            "d": rows[0]["d"], "n_legs": len(rows), "n_sports": len(sports),
            "max_legs_per_game": mlpg, "p_clean_anchor": p_anchor,
            "exp_misses_anchor": sum(1 - r["p_anchor"] for r in rows),
            "fair_multiple": fair, "lm_pred": lm, "posted_pred": fair * math.exp(-lm),
            "model_claim_ratio_display": claim,
            "n_G3": sum(r["G3_floor_on_proxy"] for r in rows),
            "n_G4": sum(r["G4_prot_lt96_ref"] for r in rows),
            "n_G5": sum(r["G5_floor_on_anchor"] for r in rows),
            "verdict": verdict,
        }


def rfq_cells(fills):
    rows = []
    for f in fills:
        if not (f.get("date", "") >= "2026-12-01" and f.get("P") and f.get("A")):
            continue
        fair = 1.0 / f["A"]
        if fair < 25:
            continue
        res = f["lm"] - (RFQ_A + RFQ_B * math.log(fair))
        cell = "single" if f["nsp"] == 1 else ("multi_stack" if f["lpg"] > 6 else "multi_unstacked")
        rows.append((cell, f["date"], res))
    out = {}
    for cell in sorted({c for c, _, _ in rows}):
        by_d = defaultdict(list)
        for c, d, r in rows:
            if c == cell:
                by_d[d].append(r)
        dm = [sum(v) / len(v) for v in by_d.values()]
        k = len(dm)
        mu = sum(dm) / k
        se = math.sqrt(sum((x - mu) ** 2 for x in dm) / (k - 1) / k) if k > 1 else None
        out[cell] = {"fills": sum(len(v) for v in by_d.values()), "dates": k,
                     "date_mean": round(mu, 3), "date_se": round(se, 3) if se else None}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["legs", "tickets", "fair-needed", "rfq-cells"])
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--date")
    ap.add_argument("--floor", type=float, default=0.80)
    ap.add_argument("--requested-floor", type=float)
    ap.add_argument("--target", type=float)
    ap.add_argument("--single", action="store_true")
    ap.add_argument("--stack", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "legs":
        for r in read_jsonl(a.inp):
            if a.date and r.get("d") != a.date:
                continue
            row = leg_row(r, a.floor, a.requested_floor)
            if row:
                print(json.dumps(row))
    elif a.mode == "tickets":
        for t in ticket_rows(list(read_jsonl(a.inp))):
            print(json.dumps(t))
    elif a.mode == "fair-needed":
        print(json.dumps({"target": a.target, "single": a.single, "stack": a.stack,
                          "fair_needed": round(fair_needed(a.target, a.single, a.stack), 1)}))
    else:
        print(json.dumps(rfq_cells(read_jsonl(a.inp))))
    return 0


if __name__ == "__main__":
    sys.exit(main())

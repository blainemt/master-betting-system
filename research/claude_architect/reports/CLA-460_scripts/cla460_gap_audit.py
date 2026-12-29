#!/usr/bin/env python3
"""CLA-460 gap-context pre-bet / post-mortem audit (research prototype, shadow only).

NOT EXECUTED in the CLA-460 session (python3 needed approval in the parallel runner).
It is a port of the inline jq stages recorded in README.md (pass K and the RFQ fit of
pass J).  Parity target: run

    python3 cla460_gap_audit.py legs --in ../CLA-453_scripts/legs453.jsonl --date 2026-12-26

and compare with shadow_cla460_dec26_legs.jsonl (1,548 rows, 34 tickets, 395 unique legs;
unique-leg Brier anchor 0.11665, model 0.11586, blend 0.11630, ask 0.11678).

Never places orders, never sends RFQs, never opens a database.  Reads JSONL, writes JSONL.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from typing import Iterable

SCHEMA_LEG = "cla460.gap_leg.v1"
SCHEMA_TICKET = "cla460.gap_ticket.v1"

TWO_SIDED_CLASSES = {"TIGHT", "WIDE_5_7C", "WIDE_BID_BACKED"}

# Shadow model weights on (model - anchor).  Promotion value for every sport is 0
# until a forward test clears t >= 3 (see report section 9).
SHADOW_MODEL_WEIGHT = {"nhl": 0.5, "nba": 0.25}
MODEL_OVER_FLAG = 0.0199          # G2: model at least 2c above the anchor
FLOOR_RE = re.compile(r"_(?P<f>[789][05])_")

# RFQ price fit (pass J): ln(P/A) = a + b * ln(fair multiple), fitted Dec 1-16, scored Dec 17-26.
RFQ_A = -0.541
RFQ_B = 0.203
RFQ_SINGLE_SPORT_SHADOW = -0.25   # stable both halves (-0.29, -0.24); shadow only
RFQ_STACK_SHADOW = 0.30           # legs per game > 6; sign stable, size not; shadow only


def anchor(leg: dict) -> tuple[float, str]:
    """Leg probability anchor: two-sided mid when a real quote exists, else the ask."""
    if leg.get("qc") in TWO_SIDED_CLASSES and leg.get("mid") is not None:
        return float(leg["mid"]), "mid"
    return float(leg["a"]), "ask"


def ticket_floor(tag: str | None) -> float | None:
    m = FLOOR_RE.search(tag or "")
    return int(m.group("f")) / 100.0 if m else None


def leg_row(leg: dict) -> dict:
    p_model = leg.get("cp")
    if p_model is None:
        p_model = leg.get("p_engine")
    p_anchor, src = anchor(leg)
    w = SHADOW_MODEL_WEIGHT.get(leg.get("sport"), 0.0)
    p_blend = p_anchor + w * (p_model - p_anchor)
    fl = ticket_floor(leg.get("tag"))
    ask = float(leg["a"])
    return {
        "schema": SCHEMA_LEG,
        "d": leg.get("d"),
        "ticket": leg.get("ticket"),
        "tag": leg.get("tag"),
        "tk": leg.get("tk"),
        "sd": leg.get("sd"),
        "sport": leg.get("sport"),
        "cls": leg.get("cls"),
        "qc": leg.get("qc"),
        "ask": ask,
        "bid": leg.get("b"),
        "mid": leg.get("mid"),
        "p_model": p_model,
        "p_engine": leg.get("p_engine"),
        "p_anchor": p_anchor,
        "anchor_src": src,
        "w_model": w,
        "p_blend": round(p_blend, 4),
        "gap_model_minus_anchor": round(p_model - p_anchor, 3),
        "G1_ncaab": leg.get("sport") == "ncaab",
        "G2_model_over_2c": (p_model - p_anchor) >= MODEL_OVER_FLAG,
        "G3_floor_on_proxy": fl is not None and ask < fl - 0.001,
        "G4_prot_lt96_ref": bool(leg.get("prot_below_96")) and leg.get("sd") == "yes",
        "y": leg.get("y"),
    }


def rfq_predicted_price(fair_product: float, n_sports: int, legs_per_game: float, shadow: bool) -> float:
    """Predicted combo price P given the product of leg asks A."""
    x = math.log(1.0 / fair_product)
    lm = RFQ_A + RFQ_B * x
    if shadow:
        if n_sports == 1:
            lm += RFQ_SINGLE_SPORT_SHADOW
        if legs_per_game > 6:
            lm += RFQ_STACK_SHADOW
    if 1.0 / fair_product < 25:
        lm = 0.0                    # under 25x fair, fills sit on the product
    return fair_product * math.exp(lm)


def ticket_rows(legs: list[dict]) -> list[dict]:
    by_t: dict[str, list[dict]] = defaultdict(list)
    for r in legs:
        by_t[r["ticket"]].append(r)
    out = []
    for t, rows in sorted(by_t.items()):
        log_anchor = sum(math.log(r["p_anchor"]) for r in rows)
        log_model = sum(math.log(max(r["p_model"], 1e-9)) for r in rows)
        log_ask = sum(math.log(r["ask"]) for r in rows)
        sports = {r["sport"] for r in rows}
        games = {r["tk"].split("-")[1] for r in rows if "-" in (r["tk"] or "")}
        lpg = len(rows) / max(len(games), 1)
        A = math.exp(log_ask)
        p_pred = rfq_predicted_price(A, len(sports), lpg, shadow=True)
        blocks = []
        if any(r["G3_floor_on_proxy"] for r in rows):
            blocks.append("G3_FLOOR_ON_PROXY")
        warns = []
        if any(r["G1_ncaab"] for r in rows):
            warns.append("G1_NCAAB_RETIRED")
        if any(r["G4_prot_lt96_ref"] for r in rows):
            warns.append("G4_PROT_LT96")
        if (log_model - log_anchor) > math.log(1.5):
            warns.append("MODEL_CLAIM_GT_1_5X_ANCHOR")
        out.append({
            "schema": SCHEMA_TICKET,
            "ticket": t,
            "tag": rows[0]["tag"],
            "d": rows[0]["d"],
            "n_legs": len(rows),
            "n_sports": len(sports),
            "legs_per_game": round(lpg, 2),
            "p_clean_anchor": round(math.exp(log_anchor), 6),
            "p_clean_model": round(math.exp(log_model), 6),
            "model_claim_ratio": round(math.exp(log_model - log_anchor), 3),
            "exp_misses_anchor": round(sum(1 - r["p_anchor"] for r in rows), 2),
            "fair_multiple": round(1 / A, 1),
            "rfq_pred_multiple_shadow": round(1 / p_pred, 1),
            "rfq_pred_efficiency_shadow": round(A / p_pred, 3),
            "n_G2": sum(r["G2_model_over_2c"] for r in rows),
            "n_G3": sum(r["G3_floor_on_proxy"] for r in rows),
            "n_G4": sum(r["G4_prot_lt96_ref"] for r in rows),
            "verdict": "BLOCK" if blocks else ("WARN" if warns else "PASS"),
            "blocks": blocks,
            "warns": warns,
            "graded_clean": all(r["y"] == 1 for r in rows) if all(r["y"] is not None for r in rows) else None,
        })
    return out


def drift_monitor(panel: Iterable[dict], min_n: int = 150) -> list[dict]:
    """Weekly hit-minus-mid for ask 0.90+ two-sided tracker legs, by sport.

    Alert when |hit - mid| >= 2 pp with a binomial z >= 2 for two consecutive weeks.
    """
    cells: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in panel:
        if r.get("a") is None or r.get("m") is None or r.get("y") is None:
            continue
        if r["a"] < 0.90:
            continue
        wk = r["d"][:8] + ("01" if r["d"][8:] < "10" else "10" if r["d"][8:] < "17" else "17" if r["d"][8:] < "22" else "22")
        cells[(r["sp"], wk)].append(r)
    out = []
    for (sp, wk), rows in sorted(cells.items()):
        n = len(rows)
        hit = sum(r["y"] for r in rows) / n
        mid = sum(r["m"] for r in rows) / n
        se = math.sqrt(max(mid * (1 - mid), 1e-9) / n)
        out.append({"sp": sp, "week": wk, "n": n, "hit_minus_mid_pp": round(100 * (hit - mid), 2),
                    "z": round((hit - mid) / se, 2), "flag": n >= min_n and abs(hit - mid) >= 0.02 and abs((hit - mid) / se) >= 2})
    return out


def _read(path: str) -> list[dict]:
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["legs", "tickets", "drift"])
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--date")
    a = ap.parse_args(argv)
    rows = _read(a.inp)
    if a.mode == "drift":
        for r in drift_monitor(rows):
            print(json.dumps(r))
        return 0
    legs = [leg_row(r) for r in rows if r.get("a") is not None and (a.date is None or r.get("d") == a.date)]
    if a.mode == "legs":
        for r in legs:
            print(json.dumps(r))
    else:
        for r in ticket_rows(legs):
            print(json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

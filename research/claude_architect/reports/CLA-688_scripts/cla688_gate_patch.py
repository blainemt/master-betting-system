#!/usr/bin/env python3
"""CLA-688 patch over the CLA-654 shadow gate (research/shadow only; DESK-CHECKED, NOT EXECUTED).

python3 was refused in the parallel-worker runner, so this file was not run. The jq outputs in
this folder are the reference. It fixes the port defects in CLA-688 report section 8 and adds the
Y688-1 / S688-2 shadow flags. It never changes p_leg upward, ranking or placement; action stays log_only.

D1 ESPN->Kalshi NBA team codes (6 of 30 teams differ; without this G3 fails open to PASS)
D2 qualifying status set matches the CLA-654 jq reference (Out/OUT) plus the other OUT short codes
D3 G6 relabelled info-only (it can never fire independently of G2)
D4 missing placement quote -> G3 NOT_EVALUATED instead of a TypeError
D5 p_leg requires mid in [0.05, 0.98]
All timestamps are TRUE epoch seconds (CLA-654 section 2 clock trap).
"""
from __future__ import annotations

import importlib.util
import os
from typing import Any, Dict

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, "..", "CLA-654_scripts", "cla654_modeling_live_gate.py")
_spec = importlib.util.spec_from_file_location("cla654", _SRC)
cla654 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cla654)  # type: ignore[union-attr]

SCHEMA = "cla688.modeling_live.wf.leg.v1"
ESPN_TO_KALSHI = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
OUT_STATES = {"Out/OUT", "Day-To-Day/OUT", "Suspension/OUT"}
Y688_BAND = (0.85, 0.98)
Y688_DISSENT = 0.05
S688_STEAM = 0.04
MAX_RANK_MODEL_WEIGHT = 0.25


def norm_events(events):
    out = []
    for e in events:
        team = ESPN_TO_KALSHI.get(e.get("team"), e.get("team"))
        st = str(e.get("to_state", ""))
        # cla654.news_class keeps events whose to_state startswith("Out"); GTD-type rows are renamed so they drop out
        out.append({**e, "team": team, "to_state": "Out" if st in OUT_STATES else "GTD:" + st})
    return out


def rank_model_weight(prob_source: str) -> float:
    """Effective model weight in prewarm_pool.leg_rank_p (0.5*best_p + 0.5*ask)."""
    return {"model+sharp": 0.25, "model": 0.5}.get(prob_source, 0.0)


def evaluate_v2(leg: Dict[str, Any], first_seen: Dict[str, Any]) -> Dict[str, Any]:
    leg = dict(leg)
    q = leg.get("quote")
    if not q or q.get("ts") is None or q.get("ask") is None or q.get("bid") is None:
        leg["news_events"] = None          # D4 -> G3 NOT_EVALUATED, never PASS
        leg["quote"] = None
    elif leg.get("news_events") is not None:
        leg["news_events"] = norm_events(leg["news_events"])
    rec = cla654.evaluate(leg)
    g = rec["gates"]
    if "G6_steam" in g:
        g["G6_steam_info"] = g.pop("G6_steam")
    m1 = rec["mid_last"]
    if rec["p_leg"] is not None and not (0.05 <= m1 <= 0.98):
        rec["p_leg"] = None
    mp_f, mid_f = first_seen.get("model_p"), first_seen.get("mid")
    d0 = None if (mp_f is None or mid_f is None) else round(mp_f - mid_f, 4)
    rec.update(schema=SCHEMA, parent_schema=cla654.SCHEMA, dis0_first=d0, clock_base="true_epoch",
               first_seen_ts=first_seen.get("ts"),
               rank_model_weight=rank_model_weight(leg.get("prob_source", "")))
    nba_yes_prop = rec["sport"] == "nba" and rec["side"] == "yes" and rec["market"].startswith("player_")
    if (nba_yes_prop and rec["p_leg"] is not None and Y688_BAND[0] <= m1 <= Y688_BAND[1]
            and d0 is not None and d0 >= Y688_DISSENT):
        rec["shadow_flags"].append("Y688-1")
    if (nba_yes_prop and rec["p_leg"] is not None and m1 < Y688_BAND[0]
            and rec["mid_first"] is not None and m1 - rec["mid_first"] >= S688_STEAM):
        rec["shadow_flags"].append("S688-2")
    if rec["rank_model_weight"] > MAX_RANK_MODEL_WEIGHT:
        rec["shadow_flags"].append("RANK_MODEL_WEIGHT_GT_0.25")
    rec["action"] = "log_only"
    return rec


def validate_v2(rec: Dict[str, Any]) -> list:
    errs = [e for e in cla654.validate({**rec, "schema": cla654.SCHEMA}) if e != "schema"]
    if rec.get("schema") != SCHEMA:
        errs.append("schema")
    if rec.get("clock_base") != "true_epoch":
        errs.append("clock_base")
    w = rec.get("rank_model_weight")
    if w is None or not (0.0 <= w <= 1.0):
        errs.append("rank_model_weight")
    return errs


def selfcheck() -> None:
    tip = 1796346000
    leg = {"ticker": "KXNBAREB-26DEC10GSWNOP-GSWXPLAYER0-4", "side": "yes", "sport": "nba",
           "market": "player_rebounds", "team": "GSW", "tip_ts": tip, "now_ts": tip - 3000,
           "first_quote": {"ask": 0.90, "bid": 0.82, "ts": tip - 30000},
           "quote": {"ask": 0.90, "bid": 0.87, "ts": tip - 3100},
           "model_p": 0.93, "model_generated_ts": tip - 4000, "prob_source": "model+sharp",
           "news_events": [{"ts": tip - 3050, "team": "GS", "to_state": "Out/OUT", "b10": 30.0}]}
    r = evaluate_v2(leg, {"ts": tip - 30000, "mid": 0.86, "model_p": 0.92})
    assert r["gates"]["G3_news"] == "HOLD_REQUOTE", r["gates"]       # D1: GS maps to GSW, event after quote
    assert "Y688-1" in r["shadow_flags"], r["shadow_flags"]
    assert r["p_leg"] == 0.885
    assert not validate_v2(r), validate_v2(r)
    leg2 = dict(leg, quote=None)
    r2 = evaluate_v2(leg2, {"ts": tip - 30000, "mid": 0.86, "model_p": 0.92})
    assert r2["gates"]["G3_news"] == "NOT_EVALUATED" and r2["gates"]["G2_quote"] == "NOT_EVALUATED"
    print("selfcheck ok")


if __name__ == "__main__":
    selfcheck()

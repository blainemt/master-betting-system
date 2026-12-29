#!/usr/bin/env python3
"""C2 Step 2 — score ONCE from the saved v2 collection (research only).

Uses the frozen scoring functions in c2_step2_resting_limit.py unchanged
(build_scored_records, build_psg_obs, summarize_obs, evaluate_side, decision table).
Score = closing two-sided mid after the fill and before the scheduled start, minus
entry price, minus maker fee (primary $0; stress 0.0175*P*(1-P)). No settlement or
result field is read anywhere: the score is closing-line value only.

Decision universe (ruled Dec 27 before results): the 41,459 qualifying markets,
excluding every 26DEC16LALMIN market. The CORRECTED fills (order start =
max(T0, candle end)) count; as-run is shown as a labelled comparison only.
"""
import json, sys
from collections import Counter
from pathlib import Path

FR = Path(__file__).resolve().parent
sys.path.insert(0, str(FR))
import c2_step2_resting_limit as S  # noqa: E402

D = FR / "c2_rerun"
EXCLUDE_EVENT = "26DEC16LALMIN"
OUT_JSON = FR / "c2_step2_score_once.json"


def load():
    universe = {}
    with open(D / "universe.jsonl") as f:
        for line in f:
            u = json.loads(line)
            universe[u["ticker"]] = u
    recs = {}
    with open(D / "trades_and_fills.jsonl") as f:
        for line in f:
            r = json.loads(line)
            u = universe.get(r["tk"])
            if u is None or r.get("params") != [u["T0"], u["tip"], u["bid0"], u["ask0"], u["order_start_ts"]]:
                continue
            recs[r["tk"]] = r
    closing = {"as_run": {}, "corrected": {}}
    with open(D / "closing.jsonl") as f:
        for line in f:
            e = json.loads(line)
            if e.get("error"):
                raise SystemExit(f"closing error event {e['event']}; stop before scoring")
            for row in e["rows"]:
                ver, vkey = row["variant"].split(":", 1)
                closing[ver][(row["tk"], vkey)] = row["q"]
    return universe, recs, closing


def main():
    universe, recs, closing = load()
    assert len(universe) == 41459, len(universe)
    assert len(recs) == 41459 and not any(r.get("error") for r in recs.values())
    assert all(u["slate_et"] <= "2026-12-26" for u in universe.values())
    keep = {tk for tk, u in universe.items() if u["event_code"] != EXCLUDE_EVENT}
    excluded = len(universe) - len(keep)
    out = {"study": "C2 Step 2 resting limit, scored once", "markets_total": len(universe),
           "markets_excluded_26DEC16LALMIN": excluded, "markets_scored_universe": len(keep),
           "settlements_read": False, "versions": {}}
    for ver in ("corrected", "as_run"):
        tr = {tk: {"fills": recs[tk][ver] or {}} for tk in keep}
        uni = {tk: universe[tk] for tk in keep}
        res = {side: S.evaluate_side(side, uni, tr, closing[ver]) for side in ("YES", "NO")}
        # by series (only NBA props exist; "by sport" = NBA), harsh PSG, description only
        for side in ("YES", "NO"):
            hr = S.build_scored_records(side, "harsh", uni, tr, closing[ver])
            psg = S.build_psg_obs(hr, "score_primary_c")
            res[side]["by_series_harsh_psg"] = S.split_table(psg, lambda o: o["series"])
            gr = S.build_scored_records(side, "generous", uni, tr, closing[ver])
            gpsg = S.build_psg_obs(gr, "score_primary_c")
            res[side]["by_series_generous_psg"] = S.split_table(gpsg, lambda o: o["series"])
        out["versions"][ver] = res
    out["counts_label"] = "corrected counts; as_run is comparison only and cannot rescue a fail"
    OUT_JSON.write_text(json.dumps(out, indent=1, default=str))
    for ver in ("corrected", "as_run"):
        for side in ("YES", "NO"):
            r = out["versions"][ver][side]
            print(ver, side, r["decision"], "|", r["decision_reason"], flush=True)


if __name__ == "__main__":
    main()

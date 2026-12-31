#!/usr/bin/env python3
"""GB200-005 refill3 red-team diagnostics (derived/read-only, no new hypotheses).

- Collapse game 401910213 Q4 trajectory (holdout) and discovery Q4 blowup losses.
- Consolidated prior frozen near97/band verdicts and loss-event concentration.
- Live quote ask-bucket descriptive table (no ROI/EDGE claim).
"""
import collections
import csv
import json
import os
import sys

import numpy as np

WORK = "/workspace/master-betting/research/freebuff_runs/gb200_005_refill3_work"
sys.path.insert(0, WORK)
import prep3 as P

PRIOR = "/workspace/master-betting/research/freebuff_runs"


def summarize_prior(tag, fname, csvname):
    p = f"{PRIOR}/gb200_005_{tag}_work/{csvname}"
    if not os.path.exists(p):
        return None
    rows = list(csv.DictReader(open(p)))
    out = collections.Counter()
    losses = collections.Counter()
    by_tier = collections.defaultdict(collections.Counter)
    for r in rows:
        t = r.get("tier", "prior")
        v = r.get("verdict", r.get("verdict_13", ""))
        out[v] += 1
        by_tier[t][v] += 1
        le = r.get("hold_loss_events", "").strip()
        if le and le != "nan":
            for e in le.split(";"):
                if e:
                    losses[e] += 1
    return dict(rows=len(rows), verdicts=dict(out),
                by_tier={k: dict(v) for k, v in by_tier.items()},
                loss_events=dict(losses))


def main():
    hs, hmeta, hrows = P.load_holdout_states()
    st, meta, srows = P.load_discovery_states(include_ot=True)
    qh, qmeta = P.load_quotes(hs, P.HOLDOUT_PRICE_FILES, "holdout")
    qd, dqmeta = P.load_quotes(st, P.DISCOVERY_PRICE_FILES, "discovery")

    # ---- 1) collapse trajectory ----
    print("=== collapse game 401910213 Q4 trajectory (holdout) ===")
    rows = [r for r in hrows if r["event_id"] == "401910213" and r["period"] == 4]
    if rows:
        print("teams", rows[0]["away"], "@", rows[0]["home"],
              "final_margin_home", rows[0]["final_margin"])
        # print snapshots where sec <= 420 (~every state, compact)
        for r in rows:
            if r["sec"] <= 420 and (r["sec"] % 1 == 0):
                req = r["margin"] / max(r["sec"] / 60.0, 1.0 / 60.0)
                print("sec=%6.1f lead=%2.0f req=%5.2f safety=%5.1f leader=%s won=%d" % (
                    r["sec"], r["margin"], req, r["margin"] - 2 * r["sec"] / 60.0,
                    r["leader"], r["leader_won"]))
    else:
        print("not found")

    # ---- 2) discovery Q4 collapse losses ----
    print("\n=== discovery Q4 losses with lead>=8 & sec<=300 at entry ===")
    mask = (st["period"] == 4) & (st["sec"] <= 300) & (st["margin"] >= 8)
    res = P.eval_mask(st, mask, quotes=None, p0s=(0.97, 0.80))
    print("entry games", res["disc_games"], "game_hits", res["disc_hits"],
          "game_hit_rate", round(res["disc_game_hit"], 4),
          "snapshot hit", round(res["disc_hit"], 4))
    idxs = np.flatnonzero(mask)
    ev = st["event_code"][idxs]
    uniq, first = np.unique(ev, return_index=True)
    eidx = idxs[first]
    losers = []
    for i in eidx:
        if int(st["leader_won"][i]) == 0:
            losers.append((st["event_ids"][st["event_code"][i]],
                           st["slate_date"][i], round(float(st["sec"][i]), 1),
                           float(st["margin"][i]), int(st["period"][i]),
                           round(float(st["total_points"][i]), 1),
                           round(float(st["safety"][i]), 1)))
    print("losing entry events", len(losers), losers)

    # ---- 3) prior frozen consolidation ----
    print("\n=== prior frozen holdout verdicts ===")
    for tag, fname, csvname in [
        ("refill1", "frozen_refill1.json", "holdout_results_refill1.csv"),
        ("refill2", "frozen_refill2.json", "holdout_results_refill2.csv"),
        ("refill3", "frozen_refill3.json", "holdout_results_refill3.csv"),
    ]:
        s = summarize_prior(tag, fname, csvname)
        print(tag, s)

    # v1 R3/R5 recheck on holdout
    print("\n=== v1 R3/R5 recheck on 13-game holdout ===")
    for vid, T, M in [("R3", 300, 12), ("R5", 180, 10), ("R1", 300, 10)]:
        spec = dict(kind="R_v1", T=T, M=M)
        m = P.rule_mask(hs, spec)
        hr = P.eval_mask(hs, m, quotes=None, p0s=(0.97,))
        ps = P.price_stats(hs, qh, m)
        print(vid, "n", hr["disc_n"], "hit", round(hr["disc_hit"], 4),
              "games", hr["disc_games"], "game_hit", round(hr["disc_game_hit"], 4),
              "price n", ps["pn"], "price hit", (None if np.isnan(ps["phit"]) else round(ps["phit"], 3)),
              "ask", (None if np.isnan(ps["pask"]) else round(ps["pask"], 3)))

    # ---- 4) live price ask-bucket descriptive ----
    print("\n=== live quote ask buckets (leader YES, real paired asks) ===")
    out = {}
    for label, q in [("discovery", qd), ("holdout", qh)]:
        print("--", label, "n", q["n"], "games", len(set(q["event_id"].tolist())),
              "dates", len(set(q["slate_date"].tolist())))
        buckets = [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95),
                   (0.95, 0.97), (0.97, 0.99), (0.99, 1.001)]
        tab = []
        for lo, hi in buckets:
            sel = (q["ask_yes"] >= lo) & (q["ask_yes"] < hi)
            if sel.sum() == 0:
                tab.append(dict(lo=lo, hi=hi, n=0))
                continue
            tab.append(dict(lo=lo, hi=hi, n=int(sel.sum()),
                            hit=round(float(q["y_yes"][sel].mean()), 4),
                            ask=round(float(q["ask_yes"][sel].mean()), 4),
                            diff=round(float(q["y_yes"][sel].mean() - q["ask_yes"][sel].mean()), 4),
                            games=len(set(q["event_id"][sel].tolist()))))
        print(tab)
        out[label] = tab

    with open(os.path.join(WORK, "redteam_diag_refill3.json"), "w") as f:
        json.dump(dict(collapse_rows=len(rows),
                       discovery_q4_losers=losers,
                       price_buckets=out), f, indent=1, default=str)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""GB200-005 refill pass 2 - single frozen holdout score (13 games / 2 ET dates)."""
import csv
import hashlib
import json
import os
import resource
import sys
import time

import numpy as np

WORK = "/workspace/master-betting/research/freebuff_runs/gb200_005_refill3_work"
sys.path.insert(0, WORK)
import prep3 as P


def verdict_for(tier, hold_games, hold_hit, hold_game_hit):
    if hold_games == 0:
        return "INCONCLUSIVE"
    if tier == "near97":
        if hold_games >= 10 and hold_hit >= 0.97 and hold_game_hit >= 0.97:
            return "CONFIRMED"
        if (hold_games >= 10 and (hold_hit < 0.97 or hold_game_hit < 0.97)) or \
           (hold_games >= 3 and hold_game_hit < 0.90):
            return "NOT CONFIRMED"
        return "INCONCLUSIVE"
    if hold_games >= 10 and hold_hit >= 0.80 and hold_game_hit >= 0.80:
        return "CONFIRMED"
    if (hold_games >= 10 and (hold_hit < 0.80 or hold_game_hit < 0.80)) or \
       (hold_games >= 5 and (hold_hit < 0.75 or hold_game_hit < 0.75)):
        return "NOT CONFIRMED"
    return "INCONCLUSIVE"


def main():
    t0 = time.time()
    with open(os.path.join(WORK, "frozen_refill3.json")) as f:
        frozen = json.load(f)
    rules = frozen["near97_frozen"] + frozen["band80_frozen"]
    hs, hmeta, _ = P.load_holdout_states()
    qh, qmeta = P.load_quotes(hs, P.HOLDOUT_PRICE_FILES, "holdout")
    print("HOLDOUT states", hs["n"], "games", hmeta["holdout_games"],
          "dates", hmeta["holdout_dates"], "dropped", hmeta["dropped"],
          "ot_excluded", hmeta["ot_states_excluded"])
    print("HOLDOUT quotes", qh["n"], "games", qmeta["n_events"], "dates", qmeta["n_dates"],
          "outcome_mismatch", qmeta["n_outcome_mismatch"],
          "spread_max", qmeta["spread_max"], "by_date",
          {d: int((qh["slate_date"] == d).sum()) for d in sorted(set(qh["slate_date"].tolist()))})

    rows = []
    for r in rules:
        mask = P.rule_mask(hs, r["spec"])
        hres = P.eval_mask(hs, mask, quotes=None, p0s=(0.97, 0.80))
        ps_h = P.price_stats(hs, qh, mask)
        idxs = np.flatnonzero(mask)
        ev = hs["event_code"][idxs]
        uniq, first = np.unique(ev, return_index=True)
        eidx = idxs[first]
        loss_events = [hs["event_ids"][hs["event_code"][i]] for i in eidx
                       if int(hs["leader_won"][i]) == 0]
        # per-date holdout hit
        d28 = mask & (hs["slate_date"] == "2026-12-28")
        d29 = mask & (hs["slate_date"] == "2026-12-29")
        h28 = float(hs["leader_won"][d28].mean()) if d28.any() else float("nan")
        h29 = float(hs["leader_won"][d29].mean()) if d29.any() else float("nan")
        msig = hashlib.md5(",".join(hres["entry_game_ids"]).encode()).hexdigest()[:12]
        v = verdict_for(r["tier"], hres["disc_games"], hres["disc_hit"], hres["disc_game_hit"])
        dp = r["disc_price"]
        row = dict(
            tier=r["tier"], variant_id=r["variant_id"], family=r["family"], rule=r["rule"],
            disc_n=r["disc_n"], disc_hit=r["disc_hit"], disc_games=r["disc_games"],
            disc_game_hit=r["disc_game_hit"], disc_wilson_lo=r["disc_wilson_lo"],
            disc_game_wilson_lo=r["disc_game_wilson_lo"],
            F1_hit=r["folds"]["F1"]["hit"], F1_game_hit=r["folds"]["F1"]["game_hit"],
            F2_hit=r["folds"]["F2"]["hit"], F2_game_hit=r["folds"]["F2"]["game_hit"],
            F3_hit=r["folds"]["F3"]["hit"], F3_game_hit=r["folds"]["F3"]["game_hit"],
            p_cons_97=r["p_cons_97"], bh_pass_97=r["bh_pass_97"],
            p_cons_80=r["p_cons_80"], bh_pass_80=r["bh_pass_80"],
            disc_price_n=dp["n"], disc_price_hit=dp["hit"], disc_price_ask=dp["ask"],
            disc_price_diff=dp["diff"],
            hold_n=hres["disc_n"], hold_hit=hres["disc_hit"],
            hold_wilson_lo=hres["disc_wilson_lo"],
            hold_games=hres["disc_games"], hold_dates=hres["disc_dates"],
            hold_game_hit=hres["disc_game_hit"],
            hold_game_wilson_lo=hres["disc_game_wilson_lo"],
            hold_d28_hit=h28, hold_d29_hit=h29,
            hold_loss_events=";".join(loss_events),
            hold_price_n=ps_h["pn"], hold_price_games=ps_h["pg"],
            hold_price_dates=ps_h["pd"], hold_price_hit=ps_h["phit"],
            hold_price_ask=ps_h["pask"], hold_price_diff=ps_h["pdiff"],
            hold_mask_sig=msig, verdict=v,
        )
        rows.append(row)

    cols = list(rows[0].keys()) if rows else []
    with open(os.path.join(WORK, "holdout_results_refill3.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    summary = dict(
        holdout_meta=hmeta, holdout_price_meta=qmeta,
        n_rules=len(rows),
        verdict_counts={t: {vv: sum(1 for r in rows if r["tier"] == t and r["verdict"] == vv)
                            for vv in ("CONFIRMED", "NOT CONFIRMED", "INCONCLUSIVE")}
                        for t in ("near97", "band80")},
        rows=rows,
        runtime_s=round(time.time() - t0, 2),
        maxrss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
    )
    with open(os.path.join(WORK, "holdout_summary_refill3.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    print("verdicts", summary["verdict_counts"])
    for r in rows:
        print("%-7s %-7s %-16s disc n=%d hit=%.4f g=%d/%.4f | hold n=%d hit=%.4f g=%d/%.4f | price d %d %.3f/%.3f h %d %.3f/%.3f | %s" % (
            r["tier"], r["variant_id"], r["family"],
            r["disc_n"], r["disc_hit"], r["disc_games"], r["disc_game_hit"],
            r["hold_n"], r["hold_hit"], r["hold_games"], r["hold_game_hit"],
            r["disc_price_n"], r["disc_price_hit"], r["disc_price_ask"],
            r["hold_price_n"], r["hold_price_hit"], r["hold_price_ask"],
            r["verdict"]))
    print("runtime_s", summary["runtime_s"], "maxrss_mb", summary["maxrss_mb"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""GB200-005 refill pass 2 - red-team of prior v2 band CONFIRMED masks on the
updated 13-game holdout, plus re-check of refill1 band80 CONFIRMED rules.

All inputs are derived/read-only extracts. Research only; no DB writes.
"""
import csv
import json
import os
import resource
import sys
import time

import numpy as np

WORK = "/workspace/master-betting/research/freebuff_runs/gb200_005_refill2_work"
sys.path.insert(0, WORK)
import prep2 as P

PRIOR = "/workspace/master-betting/research/freebuff_runs"


def verdict_band(hold_games, hold_hit, hold_game_hit, n_bar=10):
    if hold_games == 0:
        return "INCONCLUSIVE"
    if hold_games >= n_bar and hold_hit >= 0.80 and hold_game_hit >= 0.80:
        return "CONFIRMED"
    if (hold_games >= n_bar and (hold_hit < 0.80 or hold_game_hit < 0.80)) or \
       (hold_games >= 5 and (hold_hit < 0.75 or hold_game_hit < 0.75)):
        return "NOT CONFIRMED"
    return "INCONCLUSIVE"


def mask_eval_hold(hs, mask):
    res = P.eval_mask(hs, mask, quotes=None, p0s=(0.80,))
    return dict(n=res["disc_n"], hit=res["disc_hit"], games=res["disc_games"],
                game_hit=res["disc_game_hit"], entry_game_ids=res["entry_game_ids"])


def main():
    t0 = time.time()
    hs, hmeta, _ = P.load_holdout_states()
    qh, qmeta = P.load_quotes(hs, P.HOLDOUT_PRICE_FILES, "holdout")
    st, meta, _ = P.load_discovery_states(include_ot=True)
    print("HOLDOUT states", hs["n"], "games", hmeta["holdout_games"],
          "dates", hmeta["holdout_dates"])

    # ---- prior v2 frozen band candidates (unique masks) ----
    frozen = json.load(open(PRIOR + "/gb200_005_work/band_candidates_frozen.json"))
    prior_rows = frozen["band_state_frozen_param"]
    prior_csv = {}
    with open(PRIOR + "/gb200_005_work/holdout_band_results.csv") as f:
        for r in csv.DictReader(f):
            prior_csv[r["variant_id"]] = r
    # corrected discovery p/q over the prior 715 grid (refill1 red-team)
    corr = {}
    with open(PRIOR + "/gb200_005_refill1_work/redteam_prior_v1_715.csv") as f:
        for r in csv.DictReader(f):
            corr[r["variant_id"]] = r

    seen = {}
    for r in prior_rows:
        sig = r.get("mask_sig")
        if sig in seen:
            continue
        seen[sig] = r
    print("prior v2 frozen params", len(prior_rows), "unique masks", len(seen))

    out_rows = []
    for sig, r in seen.items():
        spec = dict(kind="prior_v1", scope=r["scope"], T=int(r["T"]), M=int(r["M"]))
        mask = P.rule_mask(hs, spec)
        he = mask_eval_hold(hs, mask)
        ps_h = P.price_stats(hs, qh, mask)
        prior = prior_csv.get(r["variant_id"], {})
        cr = corr.get(r["variant_id"], {})
        v13 = verdict_band(he["games"], he["hit"], he["game_hit"])
        v12 = prior.get("verdict_12game_placeholder")
        # prior verdict column in holdout_band_results.csv is the 12-game verdict
        v12 = prior.get("verdict", "")
        # Also evaluate prior-v2 12-game subsets: recompute using the 12 old events?
        # holdout 12-game subset = drop event 401910219 (added in 12/29 file).
        h12_mask = mask.copy()
        if "401910219" in hs["event_ids"]:
            code = hs["event_ids"].index("401910219")
            h12_mask &= (hs["event_code"] != code)
        h12 = mask_eval_hold(hs, h12_mask)
        v12_calc = verdict_band(h12["games"], h12["hit"], h12["game_hit"])
        out_rows.append(dict(
            variant_id=r["variant_id"], rule=r["rule"], mask_sig=sig,
            scope=r["scope"], T=r["T"], M=r["M"],
            disc_n=r["disc_n"], disc_games=r["disc_games"],
            disc_hit=r["disc_hit"], disc_game_hit=r.get("disc_game_hit"),
            prior_v2_p_cons=r.get("p_cons"),
            corrected_p_cons_80=cr.get("corrected_p_cons_80"),
            corrected_bh_q_80=cr.get("corrected_bh_q_80"),
            corrected_bh_pass_80=cr.get("corrected_bh_pass_80"),
            prior_verdict_12game=v12, recomputed_verdict_12game=v12_calc,
            hold_n_13=he["n"], hold_hit_13=he["hit"], hold_games_13=he["games"],
            hold_game_hit_13=he["game_hit"], hold_verdict_13=v13,
            hold_price_n=ps_h["pn"], hold_price_games=ps_h["pg"],
            hold_price_hit=ps_h["phit"], hold_price_ask=ps_h["pask"],
            hold_price_diff=ps_h["pdiff"],
        ))
    with open(os.path.join(WORK, "redteam_prior_v2_band.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        for r in out_rows:
            w.writerow(r)

    def tally(key):
        d = {"CONFIRMED": 0, "NOT CONFIRMED": 0, "INCONCLUSIVE": 0}
        for r in out_rows:
            d[r[key]] = d.get(r[key], 0) + 1
        return d

    # ---- refill1 band80 CONFIRMED re-check (RT031, RO112) on 13 games ----
    r1 = json.load(open(PRIOR + "/gb200_005_refill1_work/frozen_refill1.json"))
    r1_rules = r1["band80_frozen"] + r1["near97_frozen"]
    r1_rows = []
    for r in r1["band80_frozen"]:
        mask = P.rule_mask(hs, r["spec"])
        he = mask_eval_hold(hs, mask)
        ps_h = P.price_stats(hs, qh, mask)
        r1_rows.append(dict(
            variant_id=r["variant_id"], family=r["family"], rule=r["rule"],
            disc_n=r["disc_n"], disc_hit=r["disc_hit"], disc_games=r["disc_games"],
            disc_game_hit=r["disc_game_hit"], tb=r["tier"],
            hold_n=he["n"], hold_hit=he["hit"], hold_games=he["games"],
            hold_game_hit=he["game_hit"],
            verdict_13=verdict_band(he["games"], he["hit"], he["game_hit"]),
            hold_price_n=ps_h["pn"], hold_price_hit=ps_h["phit"],
            hold_price_ask=ps_h["pask"],
        ))

    summary = dict(
        holdout_meta=hmeta, holdout_price_meta=qmeta,
        prior_v2_unique_masks=len(out_rows),
        prior_v2_counts_prior_verdict=tally("prior_verdict_12game"),
        prior_v2_counts_recomputed_12game=tally("recomputed_verdict_12game"),
        prior_v2_counts_13game=tally("hold_verdict_13"),
        prior_v2_flips_12to13=sum(1 for r in out_rows
                                 if r["recomputed_verdict_12game"] != r["hold_verdict_13"]),
        prior_v2_corrected_bh80_pass=sum(1 for r in out_rows
                                         if str(r["corrected_bh_pass_80"]).lower() == "true"),
        refill1_band80_recheck=r1_rows,
        rows=out_rows,
        runtime_s=round(time.time() - t0, 2),
        maxrss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
    )
    with open(os.path.join(WORK, "redteam_summary_refill2.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    print("prior v2 unique masks", len(out_rows))
    print("prior verdict (12g)", summary["prior_v2_counts_prior_verdict"])
    print("recomputed 12g", summary["prior_v2_counts_recomputed_12game"])
    print("13g", summary["prior_v2_counts_13game"],
          "flips", summary["prior_v2_flips_12to13"],
          "corrected bh80 pass", summary["prior_v2_corrected_bh80_pass"])
    for r in out_rows:
        if r["hold_verdict_13"] != r["recomputed_verdict_12game"] or r["prior_verdict_12game"] != r["hold_verdict_13"]:
            print("  FLIP", r["variant_id"], r["rule"], "12:", r["recomputed_verdict_12game"],
                  "13:", r["hold_verdict_13"],
                  "g13", r["hold_games_13"], "ghit", round(r["hold_game_hit_13"], 3))
    print("refill1 band80 recheck:", r1_rows)
    print("runtime_s", summary["runtime_s"], "maxrss_mb", summary["maxrss_mb"])


if __name__ == "__main__":
    main()

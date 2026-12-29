# Exp 231 SPEC (full spec written 7:10 AM PT Dec 9 2026; number claimed by stub in the earlier commit): IDEA-304 + V-304a veto overlap, cal_p source check, V-283d
Paper only. Script exp231_veto_overlap.py (score). Outputs exp231_veto_overlap_results.json/.md. Hash-locked in exp231_SHA256.txt BEFORE the run.
## Data and universe
Forward tracker legs (research/forward_tracker/log.jsonl, read-only, same source and last-row-<=3h rule as research/web_scout/scout240_mid70s_near_tip.py via exp228 near_tip_rows): last row per (ticker, side) with 0<lead<=3h, 0<bid<ask<0.99, real cal_p logged. Settled yes/no only (tracker results, then public GET). Universe U = cal_p >= 0.80. Dates are Dec 3-onward tracker data: in-sample for #240/Exp 217 (<= Dec 8) and forward (>= Dec 9); reported pooled plus by window. n_days<14 = TOO SHORT.
## Vetoes (a veto DROPS the legs it flags; KEPT = the rest of U)
- Veto A (285): cal_p - ask >= 0.03.
- Veto B (#240): cal_p >= .80 (all of U) and market p < .80, market p = mid if spread<=2c else bid + 0.85*spread.
- V-304a: Veto B with the ask in place of market p (ask < .80).
Per veto: VETOED vs KEPT arms, ONE LEG PER GAME (per arm, per game the leg with the smallest sha1(20261209|ticker|side); deterministic, not outcome-based), e = y - a - 0.07a(1-a) at the near-tip ask a, game-clustered bootstrap 2000. KEPT minus VETOED with CI. Also all-legs versions. A veto is SUPPORTED iff KEPT-VETOED CI lower > 0; nothing is promoted on TOO SHORT data.
Overlap: A only / B only / both / neither partition of U (counts, games, e per cell, opg and all legs); same with V-304a (A vs ask<.80, opg).
Sensitivity: Veto A on the Exp 217 IDEA-285 universe (cal_p>=.80 and ask .80-.95).
## cal_p source check
Why did 285 "lose" outside the first sample? Candidates tested: (1) tracker cal_p (calibrated) vs raw model_p on the same tracker legs, Veto A rerun with each p (each its own p>=.80 universe), same ask and outcomes; (2) pick_log p (data/real_kalshi_combos.jsonl leg_grades p_cal, placed-ticket legs, e at side_ask) Veto A before vs from 2026-11-30, with the share of rows where p_cal == model_p (the claim: pick_log cal_p equals raw model_p since Nov 30); (3) legs present in both LG and tracker: pick_log p vs tracker cal_p and Veto A flag agreement at the tracker ask. No refit of anything.
## V-283d
IDEA-283 forward ledger = exp217_forward_ledger.py definition (ncaab totals, cal_p>=.80, deepest rung per game-side, NO minus YES), recomputed READ-ONLY (that script's log is not written). Scout #241 definition: research/web_scout/scout241_yes_no_side.py (near-tip YES vs NO hit minus mid at mid>=0.70; CBB totals under lean = NO better than YES). Pre-stated sub-test: under lean supported iff NO-YES hit-mid CI lower >0 at >=300 legs per side and >=10 dates, else not enough. Dec 2-8 shown as scout #241's own (in-sample) window. Adds 0 cells to m (counted once with 283 in Exp 217).
## m
Starts at 3,773 (3,753 + Exp 230's 20). Cells counted by the script registry.
## Counterarguments stated before running
A veto that removes legs can only help if the removed legs are worse at the ask; the universe is tiny (days not weeks), CBB-heavy, and the forward window is 1 day. Tracker cal_p for CBB is synthetic-relative calibrated (cbb_rel), not a fitted probability: "real cal_p" means logged, not validated. Overlap cells can be tiny.

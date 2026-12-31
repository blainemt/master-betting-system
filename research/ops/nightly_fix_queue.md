# Nightly fix queue

Created by Pessimist red-team cycle 1, Wednesday Dec 30, 2026, about 9:45 PM PT.
The 11:30 PM nightly recap should run each entry's verification step and update fix status.
Statuses: open / patch-proposed / routed / fixed-verified.

Entry format (one block per hole):

- ID: RT-YYYYMMDD-NN
- found_at: ISO time PT
- area:
- hole:
- evidence:
- impact:
- owner:
- proposed fix:
- fix status:
- verification:

---

## RT-20261230-01

- ID: RT-20261230-01
- found_at: 2026-12-30T21:40:00-08:00
- area: placer/builder bugs; rule drift vs CURRENT_RULES_SHORT.md (ordered ladder)
- hole: Dec 30 ladder rungs were labeled 50x-1000x but posted far below those labels, higher rungs sometimes paid less than lower rungs, and unresolved inversions were still filled.
- evidence: research/ops/redteam/patches/RT-20261230-01_repro_output.txt from data/real_kalshi_combos.jsonl combo_fill rows. 23 Dec 30 fills, $59.97 staked. Posted < 50% of rung target on 22/23; posted/target median 0.049 (min 0.0016, max 0.644). Examples: D30_AM_500X posted 1.44x on 4 legs; D30_AM_1000X posted 1.60x on 5 legs; D30_PM_LADDER_100X posted 6.95x (17 legs) vs D30_PM_LADDER_250X posted 4.55x (14 legs). Inversion detected but unresolved and filled anyway on 6 tickets: D30_AM_100X, D30_RERUN_100X, D30_RERUN_250X, D30_GB214_LIVE_500X, D30_PM_LADDER_100X, D30_PM_LADDER_250X. PM 100X inversion record: inverted true, best_mult 5.52 vs lower_multiple 33.33, outcome "not_rebuilt: no alternative legs". Dec 29 comparison: 47 fills, posted < 50% of target 11/47, posted/target median 0.832; D29_PM_1000X posted 1398.6. Ordered-ladder commit 8755b9790 landed 15:54 PT, after the last Dec 30 fill at 15:40 PT, so no later fill proves the live fix. GB-214 allows a best-effort fill below target if the ticket is labeled with the actual multiple; the hole is the mislabeled/inverted/unrebuilt rung, not a below-target fill by itself. Code: research/live_snipe/fast_parlay_placer.py around the inversion block (lines ~3257-3335) sets resolved=false and still calls accept_one.
- impact: Tickets sold as 500x/1000x paid about 1.4x-23x. A 250x label paid less than the 100x label on the PM ladder. Stake stayed about $2.50 except D30_MAX_1000X at $4.998.
- owner: Bet Placer
- proposed fix: If ladder_inversion_rebuild.resolved is false, do not accept that quote as the higher rung. Rebuild with a distinct leg set, or skip that rung and record it as not a ladder rung. Keep best-effort fills only when the actual multiple is not below the previous rung's actual multiple. Do not treat a short near-even-money ticket as a ladder rung. No tracked-source edit in this cycle; no diff written because the accept path is shared with best-effort fill policy and needs the owner's call.
- fix status: fixed (BP-95, commit b8c27739b, Dec 30 2026 ~10:30 PM PT): before accept each rung logs label_original/label_adjusted (relabel to real posted multiple rounded down to a clean tag when posted < label); a relabeled rung that is the same combo (identical leg set or market ticker) as a lower rung accepted in the wave is skipped with skipped_reason=duplicate_after_relabel; a higher rung whose all-in payout is below a lower accepted rung, or whose ladder_inversion_rebuild.resolved is false, is skipped with skipped_reason=unresolved_inversion (fast_parlay_placer; place_combo refuses skip_unresolved_inversion before live accept). Distinct relabeled tickets still fill (GB-214).
- verification: Re-run python3 research/ops/redteam/patches/RT-20261230-01_repro.py after the next slate that fills a ladder. Pass if every filled higher rung has an actual multiple >= the previous filled rung, and no fill has ladder_inversion_rebuild.resolved false. Also check whether any fill exists after commit 8755b9790 (Dec 30 15:54 PT).

## RT-20261230-02

- ID: RT-20261230-02
- found_at: 2026-12-30T21:40:00-08:00
- area: correlation blind spots; near-duplicate tickets
- hole: ComboRegistry.check_legs rejects only exact leg-set duplicates, so near-duplicate tickets that share most legs are placed. One missed shared leg then kills many tickets together.
- evidence: research/ops/redteam/patches/RT-20261230-02_repro_current.txt and _patched.txt. On Dec 30 fills, identical pairs caught by the exact guard: 4 (D30_MAX_250X == D30_MAX_50X, 21 legs; D30_MAX_100X == D30_MAX_500X == D30_MAX_1000X, 20 legs). Near-duplicate pairs (overlap >= 0.80 of the smaller leg set, not identical): 25, caught by a near guard: 0. Examples: D30_PM_LADDER_R2_50X vs R2_1000X overlap 0.846 (22 shared of 27/26); RERUN pairs about 0.90-1.00; D30_AM_500X is a subset of AM_50X (overlap 1.000, not identical). Shared misses, latest leg_grades, lost tickets killed only by misses shared with another lost ticket: Dec 26 29/40, Dec 27 24/28, Dec 28 29/30, Dec 29 19/36, Dec 30 2/3 graded. Top shared miss Dec 26: LACBINGRAM7-2 AST YES on 16 tickets. research/live_snipe/ordered_ladder.py build() makes lower tiers prefixes of one ordered list, so nested overlap is structural. Patch: research/ops/redteam/patches/RT-20261230-02_near_duplicate_guard.diff (git apply --check passed; patched copy compiles; not applied to tracked source).
- impact: Same-night tickets are not independent bets. A single leg miss takes out most of the slate: 29 of 30 lost tickets on Dec 28.
- owner: Bet Placer; Correlation Analyst
- proposed fix: Add ComboRegistry.check_near_duplicate at overlap >= 0.80 of the smaller leg set. On a hit, swap to a distinct combination or label the ticket as a near-duplicate. Still best-effort fill; do not silently drop the stake. Apply only after Bet Placer reviews the diff.
- fix status: fixed (BP-95, commit b8c27739b): ComboRegistry.check_near_duplicate at overlap >= 0.80 of the smaller leg set, checked against this run's bought rungs and open same-day ledger rows; replay of Dec 30 catches 25/25 near-duplicate pairs. A hit triggers vetted swap, else shorter ticket (>= 90% of all-in), else best quote, and labels near_duplicate; it does not refuse (best-effort fill). Exact duplicate refusal unchanged.
- verification: python3 research/ops/redteam/patches/RT-20261230-02_repro.py against current placer, and again on a copy with the diff applied. Pass when near-duplicate pairs caught equals near-duplicate pairs found (patched copy: 25/25). After a live change, count Dec next-slate fill pairs with overlap >= 0.80 that were placed without a near-duplicate label.

## RT-20261230-03

- ID: RT-20261230-03
- found_at: 2026-12-30T21:41:00-08:00
- area: line-move and fill-discount leaks
- hole: Round-1 early accept in scripts/requote_loop.py stops requotes when quote fill_over_fair >= 0.85, but that ratio is pre-fee. The logged all-in fill_to_fair is lower, so the loop accepts quotes that are below 0.85 all-in.
- evidence: research/ops/redteam/patches/RT-20261230-03_repro_output.txt. Dec 30: 23 fills. early_accept_fill_fair on 15; of those, 9 had all-in fill_to_fair < 0.85 while quote fill_over_fair >= 0.85. Examples: D30_AM_50X quote 0.8933 vs all-in 0.8452; D30_MAX_100X/500X/1000X quote 0.8545 vs all-in 0.8025; D30_RERUN_500X 0.8839 vs 0.8294. Median gap 0.0481. All-in fill_to_fair < 0.85 on 17/23. Staked $59.97; EV given up vs fair, if legs are fair at the asks, $12.08. Patch: research/ops/redteam/patches/RT-20261230-03_early_accept_allin.diff. git apply --check passed and the patched copy compiles. best_quote entries include fair_mult and quote, and stake is a parameter of requote_loop, so the all-in path can run. Not behavior-tested against live quote objects. Not applied to tracked source.
- impact: About $12 of expected value given up on $59.97 staked on Dec 30, from stopping the requote on a pre-fee ratio.
- owner: Bet Placer; Kalshi Market Scout
- proposed fix: Judge round-1 early accept on all-in multiple / fair when quote_allin_mult returns a value; otherwise use fill_over_fair - 0.05. If later rounds do not improve, still accept the best quote at the end (best-effort).
- fix status: fixed (BP-95, commit b8c27739b): round-1 early accept and best-quote ranking use all-in (after taker fee) fill/fair via quote_allin_mult; fallback pre-fee fill_over_fair - 0.05 when no all-in multiple is computable. Replay: 0 of the 9 Dec 30 early accepts with all-in < 0.85 would stop at round 1. Loop still returns the best quote (no rejection floor).
- verification: python3 research/ops/redteam/patches/RT-20261230-03_repro.py. After the patch is applied on a copy, replay the 9 early-accept fills and confirm those with all-in fill_to_fair < 0.85 would not have stopped at round 1. On the next slate, count early_accept_fill_fair fills whose all-in fill_to_fair is < 0.85; pass if that count is 0.

## RT-20261230-04

- ID: RT-20261230-04
- found_at: 2026-12-30T21:44:00-08:00
- area: idle lanes/bots; compute routing
- hole: DAEX lanes 1-3 accept queue files but finish in 2-3 minutes and then back off 1800s, and their outputs are not harvested back to a local path a later cycle can read. Claude Duet has no local dispatch; the handoff is a Drive/Jetpost pack, which is an external send.
- evidence: research/daex_cloud/daex_247_daemon.log on Dec 30: lane3 finished daex247_01607 after 2 minutes at 21:10:45 PT and backed off 1800s; lane1 finished daex247_01608 after 2 minutes at 21:20:43 PT; lane2 finished daex247_01609 after 3 minutes at 21:27:46 PT. Later log lines repeat "is asleep; waking" through 21:42 PT. research/daex_cloud/outputs newest dir is wave9 at 20:58 PT Dec 30; no local file named for daex247_01609. Lanes 4/5 (owdxcbmeb7, tilsgsykn9) were in cooldown. Claude CLI pause: research/claude_architect/CLAUDE_CLI_PAUSE.json until 2027-01-06 01:00 PT, set by Claude Bridge CB-6. Duet pack: /workspace/claude_bridge_duet_cb6/DUET_RESEARCH_QUEUE_20261230.md asks finished reports to be saved to Drive and noted on Jetpost.
- impact: A 4-hour dispatch/collect cycle cannot rely on DAEX 1-3 or Duet for a result it can collect next cycle.
- owner: Issues
- proposed fix: Have the DAEX daemon copy each finished task's outputs/daex247_* report back under research/daex_cloud/outputs/, and stop treating a 2-3 minute finish as done if no report was written. Give Duet a local inbox under research/ that Claude Bridge pulls, so this bot does not send to Drive or Jetpost.
- fix status: partial (79f6ec61d): DAEX daemon never collected cloud outputs and treated failed Copilot turns as finished; it now saves reports and logs missing ones after an Issues restart. Duet has a local inbox for Claude Bridge, but no direct Duet API/CLI. | RE-CHECK Dec 31 00:20 PT (Pessimist cycle 2): still partial. The new collector (commit at 00:16:19 PT) immediately logged REPORT MISSING for all 3 collected lane tasks (daex247_01638, 01643, 01644) at 00:17:53-00:17:55 with "cloud turn failed: Execution failed: model resolution leaf failed: GenericFailure, Session was not created with authentication info". research/daex_cloud/daex_247_daemon.log since Dec 30 20:00: 45 dispatches, 0 saved reports; newest research/daex_cloud/outputs dir still wave9 (Dec 30 20:58). DAEX lanes 1-3 are burning dispatches on an unauthenticated cloud session; Issues must restore the DAEX cloud session auth.
- verification: ls -lt research/daex_cloud/outputs and grep "finished quickly" research/daex_cloud/daex_247_daemon.log. Pass if a task dispatched after this entry has a local report file, and quick-finish backoffs are no longer the normal completion.

## Notes not filed as holes

- Calibration: model_p 0.85-0.95 all distinct decided leg-sides n=3197, realized 0.893 vs mean pred 0.897. Since 2026-12-23, model_p 0.90-0.95 n=550 realized 0.905 CI [0.878, 0.927] vs pred 0.922, not flagged. p_cal all-time 0.90-0.95 n=780 realized 0.895 vs pred 0.921, OVERCONFIDENT. side_ask since 12/23 0.85-0.90 n=716 realized 0.846 vs mean ask 0.871, OVERCONFIDENT. See research/ops/redteam/calibration_bands_output.txt.
- Sharp-sourced legs: 40 of 97 distinct Dec 30 placed leg-sides had prob_source=sharp and raw_model_p missing. Replaying mandatory_model_gate.check_leg admitted them via game_line_model, matching recorded gate model_p on 40/40. Gate model_p averaged +0.0334 above logged leg model_p. Graded outcomes are still sparse (3 misses, all model+sharp). Follow-up queued to Freebuff as FBQ-RT-20261230-C1.
- Durant OUT miss on D30_RERUN is BUG-077, already fixed by Bugs at 7:05 PM PT Dec 30. Not refiled.


# Nightly recap additions — 2026-12-30 23:49 PT

## N-20261230-01
- ID: N-20261230-01
- found_at: 2026-12-30T23:49:14-08:00
- area: Modeling
- hole: Clear main-line accuracy gap and implausible team projections.
- evidence: research/main_line_75/FINDINGS.md reaches 75% mainly on selected moneylines; true near-50/50 spreads, totals and NBA props remain lower (NBA props roughly 61-66%). Auburn was projected at 22.0 points against a 34.5 main line; Auburn scored 61. Oakland was projected to lose by 4.6 and won by 15.
- owner: Model Researcher
- proposed fix: Trace the Auburn projection through gameline_sim and models/sport_priors/team_scores.py, checking team orientation, units and fallback values. Add pregame tests for implausible team projections across NBA, NFL, NHL, NCAAB, NCAAF and MLB. Build shadow features for bowl opt-outs, recent 3/5/10 form, minutes, foul trouble and overtime. Fit only before Dec 28; keep holdout descriptive.
- fix status: partial (GB-228, Dec 31 2026 ~1 AM PT): cause traced (research/ops/gb228/AUBURN_TRACE.md). Home/away orientation and units are correct. The stale 2023-trained CFB ridge (joint-team-scores-recovery-v1, cutoff 2024-01-08) was fed bowl-season games-played/rest features 1.7-2.5 SD out of range (about -4.4 pts) and had no LOU opt-out data. New pregame sanity check research/live_snipe/projection_sanity.py (flag MB_PROJECTION_SANITY, default ON) runs in mandatory_model_gate for all sports with per-sport limits set a priori (holdout not used for tuning). Dec 31 dry run flagged 1 leg (NCAAB UCSD spread -14.7 vs 1.5; it also failed recal, so the pool is unchanged). STILL OPEN: CFB model refresh/clipping, opt-out and form shadow features, main-line accuracy-by-sport report.
- verification: Before the Dec 31 9:30 AM PT ladder, report the cause of the 22-point projection and run a dry-run sanity check on Dec 31 forecasts. Report main-line accuracy by sport and market with coverage and game-clustered intervals.

## N-20261230-02
- ID: N-20261230-02
- found_at: 2026-12-30T23:49:14-08:00
- area: Modeling
- hole: Logged leg probability and mandatory-gate probability disagree.
- evidence: Of 97 distinct Dec 30 placed legs, all recorded gates passed the 85% floor and fee test, but 62 recorded leg-level model_p below the ask: 40 prob_source=sharp (NBA/NHL) and 22 prob_source=model. NCAAB calibrated probabilities were above sharp on 18 of 19 legs in Blindspots pass 187.
- owner: Model Researcher; Bet Placer
- proposed fix: Choose one canonical in-house forward-recalibrated probability, save its source at build and acceptance, and use it consistently for grading. Compare disagreements on pre-holdout walk-forward data, then forward shadow. Prefer re-pricing over narrowing; do not lower the 85% floor.
- fix status: fixed (GB-228): mandatory_model_gate stamps the canonical in-house forward-recalibrated probability (canonical_inhouse_recal_v1) into leg model_p/canonical_p on pass, with source fields, the originals kept in pre_canonical, and the v2 market-anchored cal_p kept as a cross-check only. The same number feeds build ranking (ordered_ladder.probability), the kq acceptance gate and the logged grading fields. Flag MB_CANONICAL_P (default ON). Verification: paired Dec 31 dry runs had 0 legs with saved model_p != gate prob (vs 15 with flags off), and identical ladders on all 5 rungs.
- verification: Dry-run the next ladder and show zero unexplained differences between saved leg probability and acceptance-gate probability.

## N-20261230-03
- ID: N-20261230-03
- found_at: 2026-12-30T23:49:14-08:00
- area: Modeling
- hole: Too few modeled markets qualify for larger ladder multipliers.
- evidence: 9:24 AM PT saved pool: 37 distinct markets passed across 21 games; 3:27 PM PT: 37 across 13 games. In-band unmodeled counts were 146 and 163 respectively. Skipped unmodeled legs hit 227/235 (96.6%, correlated rungs). Best all-in fill was 23.43x; 0 of 23 tickets reached 50x.
- owner: Model Researcher; Slate Planner
- proposed fix: Extend in-house models first to unmodeled NBA/NHL spreads and team totals, then NFL/MLB and player props. Target at least 38 compatible legs for 50x at 0.90, 44 for 100x, 53 for 250x, 59 for 500x and 66 for 1000x, plus margin for RFQ discounts. Keep the 85% floor and 0.95 ask cap.
- fix status: open
- verification: For Dec 31 morning dry run, log distinct modeled markets and games passing each stage and the expected all-in multiple per tier.

## N-20261230-04
- ID: N-20261230-04
- found_at: 2026-12-30T23:49:14-08:00
- area: Trading/Execution
- hole: Afternoon ladders were discarded when one leg failed the final fee check.
- evidence: /workspace/d30_pm_ladder/summary.json: 50x ticket (29 legs, posted 50.29x) failed because recal_p 0.9001 < 0.9000 + 0.0063; 1000x ticket failed on one similar leg. 500x was refused for an unverified audit.
- owner: Bet Placer; Slate Planner
- proposed fix: When the final acceptance check rejects individual legs, replace only those legs with another qualifying leg and request a fresh audit and quote. Never relax the fee rule. Investigate why the audit was unverified while keeping real audit refusals.
- fix status: fixed (GB-228): fast_parlay_placer re-reads live asks before the final gate; when the pre-accept gate or the kq accept gate (ModelGateRejected, raised before any order is sent) rejects legs, only those legs are replaced via _ordered_repair_model, followed by a fresh audit, fresh quote and re-gate (max 2 rounds). If no replacement qualifies, it records refuse_final_check_no_replacement with a reason. The fee rule is unchanged. Tests: tests/test_gb228_nightly_fixes.py harness cases (one-leg kq failure -> all 5 rungs placed with fresh PASS audit; no-replacement -> recorded refusal). The 500x UNVERIFIED-audit root cause was not investigated.
- verification: Unit-test a final-check failure of one leg: repaired ticket passes every current gate and reaches a fresh audit; if no replacement exists, record the refusal.

## N-20261230-05
- ID: N-20261230-05
- found_at: 2026-12-30T23:49:14-08:00
- area: Risk
- hole: Nine tickets were placed despite BLOCK prebet audits, concentrating exposure.
- evidence: All 9 BLOCK receipts cited no_duplicate_no_legs_across_tickets. Two Auburn team-total lines lost together and killed the first three morning tickets (-$7.49). Shamet appeared on all four afternoon tickets. Starting Dec 31, $5 x 10 scheduled tickets = $50 per day before reruns.
- owner: Risk & Bankroll; Bet Placer
- proposed fix: Verify BP-95 duplicate protection applies to every placement route. Record an explicit reason whenever a BLOCK audit is overridden, and show dollars exposed to each shared game and player before accepting. Prefer swapping in other modeled legs to spread exposure while preserving a wide pool.
- fix status: partial (GB-228): the 9 BLOCK placements (08:47-09:24 PT Dec 30) predate commit 744d89174 (09:48), which refuses BLOCK/UNVERIFIED by default; no override was recorded. Added: a defense-in-depth final audit check after repairs (an override needs a non-empty reason, and the final verdict is recorded), plus a shared_exposure record (research/live_snipe/exposure_report.py: dollars on each shared game/player, including prior same-day fills and this wave) logged on every accepted ticket. Multiple legs per game remain allowed; nothing is refused for exposure. place_combo already refuses BLOCK without override; requote_loop never accepts. STILL OPEN: shared-exposure logging in place_combo, and swap-to-diversify preference.
- verification: Dry-run duplicate and near-duplicate tickets through fast_parlay_placer, place_combo and requote_loop; each uses $5 on Dec 31 and logs shared-game exposure.

## N-20261230-06
- ID: N-20261230-06
- found_at: 2026-12-30T23:49:14-08:00
- area: Data & Ops
- hole: Injury and feature feeds can appear healthy while empty or behind.
- evidence: The NCAAB injury snapshot reported ok with an empty injuries list (149 bytes). At 17:50 PT, research/data_arch/alerts/dq_status.md marked NBA, NCAAB, NFL, NHL and NCAAF gold tables PASS although their latest date was Dec 28. Availability report for Dec 31 was written at 6:03 PM PT.
- owner: Data Guardian
- proposed fix: Mark an empty injury response as unverified unless a second source confirms no absences; fall back to official conference/team reports. Refresh gold tables through the latest completed games and refresh availability before 9:30 AM and 3:25 PM PT ladders. KenPom had a Dec 30 snapshot at 6:32 AM PT; refresh it before tomorrow's morning ladder.
- fix status: open
- verification: Show updated capture timestamps and nonzero injury or verified-zero status for every sport, and latest completed-game dates, before the 9:30 AM PT ladder.

## N-20261230-07
- ID: N-20261230-07
- found_at: 2026-12-30T23:49:14-08:00
- area: Data & Ops
- hole: Process heartbeats hide stale work and idle research lanes.
- evidence: 23:44 PT fleet health: all 36 daemons GREEN; forward_tracker_daily_grading heartbeat 812.2 min, blaine_clone_247 205.0 min, cbb_shadow_grade_supervisor 104.6 min. DAEX 0 busy lanes, 3 errors in one hour. Three routines transferred to DAEX produced no report. Freebuff requeued jobs had not launched as of 23:46 PT; memory was low.
- owner: Data Guardian; Issues
- proposed fix: Alert on expected output age as well as process existence. Harvest DAEX outputs locally (existing RT-20261230-04), confirm the four FBQ-NIGHTLY-1230 jobs launch and write reports, and fail any routine that ends without its report. Keep Claude CLI pause and route heavy work to prepaid Agent37/Freebuff.
- fix status: open
- verification: Confirm all four requeued jobs have output files; simulate a live process with an old output and confirm health turns non-green.

## N-20261230-08
- ID: N-20261230-08
- found_at: 2026-12-30T23:49:14-08:00
- area: Trading/Execution
- hole: Twelve preplacement gate tests fail.
- evidence: Broader run: 150 passed, 12 failed, all in tests/test_preplacement_gate.py. Failures include old $1 stake limits and expected fill_to_fair_below_floor rejection reasons.
- owner: Bet Placer; Risk & Bankroll
- proposed fix: Update fixtures to the current date-dependent stake ($5 from Dec 31 PT), and test both rejection above the current cap and acceptance within it. Preserve the current rule that tickets must have calibrated joint probability above price paid; retain best-available RFQ fill behavior.
- fix status: fixed (GB-228): tests/test_preplacement_gate.py pins the date-dependent stake ($5); covers rejection above cap, acceptance at/below cap and the 2.5/5/10 schedule; replaces fill_to_fair_below_floor expectations with cal_joint_not_above_price_paid (GB-214 best-available fill kept); place_combo cases use *PROT legs so the mandatory *PROT audit still applies. 129 pass in that file; 247 pass across placer/gate/ladder/side-first/prewarm/stake suites.
- verification: Run tests/test_preplacement_gate.py, tests/test_nightly_dec31_stake.py and related placement tests; all pass.

## N-20261230-09
- ID: N-20261230-09
- found_at: 2026-12-30T23:49:14-08:00
- area: Research
- hole: Most analyses finished today had no manager review.
- evidence: Inventory of 277 candidate documents changed in the last 24 hours found existing manager reviews for only a small subset. Agent37 keyword screening covered 235; the nightly worker reviewed priority analyses and recorded document-level triage for the rest.
- owner: Analysis Manager (The Auditor)
- proposed fix: Require a manager review before an analysis is marked finished. Use prepaid Freebuff/Agent37 to complete deep independent reviews of every document marked SENT BACK in research/review/REVIEW_2026-12-30_nightly_*.md, prioritizing any document proposing a live change. Add missing checklist evidence before promotion.
- fix status: open
- verification: Every analysis dated Dec 31 has a manager review before reporting; each send-back below is resolved or explicitly remains blocked.

## N-20261230-10
- ID: N-20261230-10
- found_at: 2026-12-30T23:49:14-08:00
- area: Research
- hole: Sent-back research and shadow conclusions remain unresolved.
- evidence: Existing reviews failed the causal analysis, leg-veto live promotion and shadow-model promotion. Causal autopsy explanations must not be promoted as proven causes. H9 cash-out remains shadow; earlier iterations reused Dec 30 holdout data.
- owner: Strategy Lab; Agent37
- proposed fix: Complete the fixes requested in REVIEW_2026-12-30_causal.md, REVIEW_2026-12-30_leg_veto.md and REVIEW_2026-12-30_shadow_models.md. Keep R1/R4 leg vetoes and H9 cash-out in shadow. Preserve R7 *PROT routing. Test new features on pre-Dec 28 data and preregister forward shadow evaluation.
- fix status: open
- verification: Each of the three reviews has a follow-up documenting fixes; live config still shows R1 and R4 disabled, R7 enabled, and live auto-cash-out off.

## N-20261230-11
- ID: N-20261230-11
- found_at: 2026-12-30T23:49:14-08:00
- area: Risk
- hole: Cash-out and probability reports need consistent final accounting.
- evidence: Early Dec 30 preflight and calibration reports covered only morning settlements. Existing RT-20261230-01 recorded $59.97 staked for Dec 30; current ledger all-in stake is $57.466, returned $475.759, P&L +$418.293, and the regenerated execution audit agrees.
- owner: Results & Grading; Bet Placer
- proposed fix: Regenerate end-of-day reports after the final settlement. Use current ledger values and record the row count. Reconcile the $59.97 discrepancy in RT-20261230-01 without changing money records. Keep cash-out comparisons descriptive.
- fix status: open
- verification: Next evening report matches ledger stake, return and corrected P&L to the cent.

## N-20261230-12
- ID: N-20261230-12
- found_at: 2026-12-30T23:49:14-08:00
- area: Risk
- hole: The restored autopsy loader still covers only loss-oriented grading records.
- evidence: research/loss_autopsy/build_legs.py now loads 405 tickets after commit a82a56070, but 39 have no legs and only 7 Dec 30 tickets were loaded. Its legacy selection starts from final regrades and losing settlements.
- owner: Results & Grading
- proposed fix: Extend the loader to all settled tickets, including wins and cash-outs, without duplicating money or losing partial corrections. Compare resulting ticket and leg counts with the nightly post-mortem.
- fix status: open
- verification: Load all 23 Dec 30 tickets or every eligible unique combo market, distinguish cash-outs from final sports results, and include all 97 distinct legs.

## From energy/psych review FAIL (21bbcda92, 2026-12-31 00:13 PT)
- N-20261231-EP1: Shadow scorer gives no features to 853/869 legs and falls back to market price. Fix feature coverage.
- N-20261231-EP2: Shadow scorer writes telemetry by hand. Route it through research.telemetry.emit.
- N-20261231-EP3: Source pregame prop market lines for MLB and NCAAB so player form can be tested against the market.
- N-20261231-EP4: Forward shadow-log the NFL receiving-yards hot-form fade (-7.45pp vs market). Shadow only.
- N-20261231-EP5: MLB data ends 2025-09-28. Load the 2026 season before spring.

## RT-20261231-01

- ID: RT-20261231-01
- found_at: 2026-12-31T00:20:00-08:00
- area: side-first errors
- hole: The live side-first gate only checks lean direction. It passes a leg with no side_first block at all, and it passes legs whose "secure side" of the main line is a coin flip or is below the market.
- evidence: python3 research/ops/redteam/patches/RT-20261231-01_repro.py 2026-12-30 (output in research/ops/redteam/patches/RT-20261231-01_repro_output.txt), plain read of data/real_kalshi_combos.jsonl combo_fill rows. Dec 30 slate: 97 distinct placed leg-sides; 96 side_first status aligned; 1 with no side_first block (KXNCAAMBSPREAD-26DEC30MOREUTM-MORE2 NO on D30_MAX_250X). 12 aligned legs had main_conviction < 0.05 (main-side model p < 0.55), minimum 0.0031 on KXNBA1HSPREAD-26DEC30HOUGSW-HOU18 NO (D30_GB214_LIVE_500X); 9 of the 12 are NBA spread/team-total legs from gameline_sim. 2 legs had negative main_line_edge: KXNBAREBPROT-26DEC30HOUGSW-HOUKDURANT7-2 YES (-0.0029) and KXNBAREBPROT-26DEC30NOPDET-DETATHOMPSON9-4 YES (-0.0333), both on D30_RERUN_500X. Code: research/live_snipe/leg_policy_v2.py sweet_spot_eligible (~L667-679) runs the side-first check only "if isinstance(sf, dict)" and tests lean/side/line, never main_conviction or main_line_edge (main_conviction is only a 0.2-weight ranking term, ~L610-616). Outcomes for the 13 NBA/NCAAB legs were not yet in leg_grades_latest.jsonl (built Dec 30 21:28 PT) except ARMY24 NO = no.
- impact: CURRENT_RULES_SHORT.md says side-first decides the secure side of the main line first. A missing block silently skips the rule, and a 50.3% main side is not a secure side. Same weak lean (NYK 1H spread, conviction 0.022) was reused on 3 tickets (D30_PM_LADDER_100X, _250X, _R2_50X), so one wrong lean busts several tickets together. Loss impact is unproven until C2 scores outcomes.
- owner: Slate Planner; Bet Placer
- proposed fix: research/ops/redteam/patches/RT-20261231-01_side_first_fail_closed.diff (not applied). Fail closed when side_first is missing on a directional leg (config flag side_first_fail_closed). Add optional side_first_min_conviction and side_first_min_main_edge floors, unset until FBQ-RT-20261231-C2 shows weak-conviction legs miss more.
- fix status: open (lane analysis queued: research/freebuff_runs/queue/FBQ-RT-20261231-C2_side_first_conviction_outcomes.txt)
- verification: Re-run the repro on the newest placed slate: pass if "no side_first block 0". Then read research/ops/redteam/lane_results/RT-20261231-C2_side_first_conviction_outcomes.md and set floors only if its verdict is DEPLOYABLE FIX.

## From shadow models v2 review CONDITIONAL (1f94ac604, 2026-12-31 00:21 PT)
- N-20261231-SM1: Start forward shadow logging of the residual-vs-market model on every slate from Dec 31, using the promotion gate in REVIEW_2026-12-30_shadow_models_v2.md. Log a verified pre-tip ask timestamp on each leg and exclude asks recorded after tip (336 of 1,260 were post-tip and 191 had no timestamp).
- N-20261231-SM2: H2a expected-blowout is downgraded (q=0.060 across 26 pregame tests; absent on taken legs and props). Do not add it as a prop feature. Mark it in research/crack/HYPOTHESES.md.
- N-20261231-SM3: Backfill the KenPom archive through the signed-in box browser; only Dec 26 snapshots exist today.

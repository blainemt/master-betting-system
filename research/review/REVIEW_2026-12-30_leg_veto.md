# Manager Review: leg_veto / GB-219 high-confidence leg forensics (2026-12-30)

Reviewer: Analysis Manager (The Auditor). Reviewed Dec 30 2026, ~10:45 PM PT.
Reviewed: `research/leg_veto/FINDINGS_2026-12-30.md`, `run_forensics.py`, `run_forensics_deep.py`, `run_modeling.py`, `run_modeling_compact.py`, `veto_gate.py`, `model_params_v1.json`, `multiple_testing_ledger.jsonl`, `pre_holdout_ge85.jsonl`, and the later live wiring `live_rules.py`, `live_rules_config.json`, and the GB-219 hooks in `research/live_snipe/fast_parlay_placer.py` (read only).
Checklist: `research/review/ANALYSIS_REVIEW_CHECKLIST.md`.
Reviewer scripts (scratch, not committed): `/workspace/gb222_review/lv_check.py`, `blend.py`, `blend2.py`, `live.py`.

## Verdict: FAIL for live promotion (analysis itself: PASS WITH FIXES)

The descriptive forensics mostly reproduce and the widening findings are useful. But the headline recalibrator is 70% Kalshi ask, the "100% OOS at >= 0.97" claim does not hold up, the integer-threshold "bug" is not a bug, and rules from this study are already wired into the live placer **default ON** while the report says shadow-only. Those must be fixed or switched off before the Dec 31 9:30 AM PT ladder.

## URGENT: what is live right now
- `fast_parlay_placer.py` imports `research.leg_veto.live_rules` and calls `apply_live_repricing` and `route_yes_props_to_prot`. `live_rules_config.json` has `"enabled": true`; only env `GB219_LIVE_RULES=0` disables it. The placer change is uncommitted (working tree diff, +27 lines). `live_rules.py` is untracked.
- `shadow_live_factors.jsonl` shows 39 runs at about 10:18 PM PT Dec 30 (labels T, FAST, GB219_AFTER): 1,877 legs in, 28 repriced by R4, 0 dropped. So R4 is already changing live model_p values (and therefore ranking and the model >= ask check) on Dec 31 markets.
- R4 example from that log: KXNCAAMBTOTAL-26DEC31LTCCAR-162 NO, model_p 0.9761 -> 0.9336 with ask 0.92. The new value is 0.2424*model + 0.7576*ask, i.e. about 76% Kalshi price.

## Verified (re-computed by reviewer from pre_holdout_ge85.jsonl)
| Claim | Report | Reviewer | Status |
|---|---|---|---|
| Pre-holdout n, hit rate, misses | 3,311 / 90.06% / 329 | 3,311 / 90.06% / 329; dates 2026-11-04..2026-12-27, 29 dates; no duplicate (ticker, side); outcome matches hit flag | Verified |
| Disagreement model_p - ask >= 3pp | n 770, 84.81%, 35.6% of misses | 770, 84.81%, 35.6% | Verified |
| edge >= 7pp | 179, 81.01% | 179, 81.01% | Verified |
| side_ask < 0.85 | 379, 81.27% | 379, 81.27% | Verified |
| NCAAB totals YES | 131, 76.34% | 128, 76.56% (KXNCAAMBTOTAL YES) | Close; 3-leg discrepancy, not material |
| NCAAB totals YES at model_p >= 0.95 | 14, 57.14% | 14, 57.14% | Verified (tiny n) |
| Unprotected YES props / *PROT YES props / NO props | 573, 88.83% / 91.48% / 91.78% | same | Verified |
| NFL rushing yards | 25, 72.00% | 25 non-PROT (31 incl. 6 PROT, 74.19%) | Verified if non-PROT only; scope not stated |
| NBA spreads | 50, 80.00% | same | Verified |
| B2B | 473, 93.45% vs 90.43% | same | Verified |
| Altitude | 30, 83.33% | same | Verified |
| OT on NO legs | 93, 87.10% | same | Verified |
| Walk-forward OOS window | Dec 2 - Dec 27, 13 dates, n 2,509 | same | Verified |
| AUC raw / blend_pen | 0.5866 / 0.6596 | 0.5866 / 0.6596 | Verified |
| Tradeoff curve 0.85 / 0.94 / 0.97 | 2,165 @ 91.73% / 322 @ 98.45% / 112 @ 100% | same | Numbers reproduce; interpretation does not (below) |
| Near-miss <= 1.5 units | 167/232 = 72.0% | same | Verified |
| Unit tests | pass | 11 passed (test_leg_veto.py + test_live_rules.py) | Verified |

## Errors found

### E1 (changes a live rule): the recalibrator is mostly the Kalshi price
- `calibrated_blend_pen_v1` = logit(0.30*model_p + 0.70*side_ask) plus fixed penalties. The compact logreg gives logit_ask coefficient 0.902 vs logit_mp 0.097.
- Reviewer weight sweep on the same OOS window (penalties held fixed): model weight 0.0 (pure ask + penalties) AUC 0.6605; 0.1 0.6608; 0.3 0.6596; 0.5 0.6545; 1.0 (model only + penalties) 0.6183. Our model's own probability adds essentially nothing on top of the ask in this recalibrator. Its ranking power is the market price.
- Using this as the leg probability, or ranking by it, conflicts with Blaine's rule: grade every leg with our own model's odds, never Kalshi prices alone; never blindly follow Kalshi.
- The live R4 "winner's curse" shrink (0.7576) moves model_p to ~76% ask whenever model_p - ask > 5pp, while its docstring says "Our model stays primary; no ask blend." That statement is false in effect.
- The disagreement finding is still a real clue, but it needs a sports explanation (what did the market know: lineup, minutes, role, matchup) and a model fix, not a price blend.

### E2 (changes a conclusion): "100% OOS at >= 0.97" is overfit / selection-driven
- Reproduced: 112 legs, 0 misses. But:
  - 82 of the 112 are from one slate (Dec 23); only 5 dates contribute.
  - They sit in 35 games, so effective n is far below 112.
  - 111 of 112 had side_ask >= 0.97 and all 112 had ask >= 0.96; mean ask 0.9846. The tier is "legs the market already priced at 97%+".
  - Ask alone >= 0.97 hit 183/185 = 98.9% OOS, so the tier is not evidence of model skill.
  - On the earlier pre-OOS window (before Dec 2), the same >= 0.97 rule went 8 of 9; >= 0.94 went 94.9% (vs 98.45% OOS). Not stable.
  - Wilson 95% lower bound for 112/112 is 96.7% treating legs as independent; with 35 game clusters it is about 91.8%. "100%" cannot be claimed.
- The threshold 0.97 was read off a grid of 14 thresholds on the same OOS data (selection effect), and the ledger does not record the tier thresholds as tested variants.

### E3 (changes a conclusion and a P0 build item): integer-threshold "continuity error" is not supported
- Settlement claim is right: Kalshi "N+" means X >= N. Leg text confirms it ("Ayo Dosunmu: 8+"), and result = yes when expiration_value = 8.
- But the live model already prices it correctly: `mandatory_model_gate._pmf_ge` and `prewarm_pool._pmf_ge` use k = ceil(rung) and sum pmf[k:], i.e. P(X >= N). `prewarm_pool.prop_player_and_rung` reads the "N+" title or floor(floor_strike)+1. `live_rules.py` itself notes "Integer threshold: verified already correct".
- The evidence offered (6 of 7 NBA 95%+ NO misses landed exactly on the line) is what a correct model produces: a NO on "N+" loses only when X >= N, and X = N is the single most likely way to lose. Base rate: 70 of 136 NO prop misses (51%) landed exactly on the line; YES misses can never land on the line because X = N is a YES win. 6/7 vs 51% on n = 7 is weak.
- Risk: applying the proposed "N - 0.5 continuity fix" on top of correct math would shift every integer line by one and break calibration. Do not ship it. Heavy-tail modeling (negative binomial) remains a reasonable separate idea to test.

### E4 (changes live behavior): "re-price, don't drop" is implemented as a drop
- Findings recommend R1 and R4 as re-pricing that keeps the pool wide. `apply_live_repricing` drops a repriced leg if adjusted model_p < 0.85 or < side_ask.
- Reviewer replay of the live rules on the OOS window: 217 of 2,509 legs dropped (8.6%); 175 of the 217 dropped legs were hits. R1 dropped 123 of 128 NCAAB totals YES legs (dropped legs hit 78.9%). R4 dropped 94 legs (hit 83.0%).
- That is a veto in effect, against widening-first, and it removes most NCAAB totals YES legs (NCAAB is allowed). On tonight's logged runs 0 were dropped, but the mechanism will drop on slates with NCAAB YES totals.

### E5: shadow vs live mislabeled
- Report section 6 says the placer hook is shadow, default OFF, never drops or mutates live legs. True for `veto_gate.py`, but the later `live_rules.py` path is default ON and mutates model_p. The report was not updated.

### E6: steam feature is mislabeled and may look ahead
- Findings row 11: "Strict Pre-Tip Steam Against (ask dropped >= 3c before 21:30 UTC)". Code builds ask_move from MIN(fetched_at) to MAX(fetched_at) of all quotes for the ticker, with no pre-tip or pre-placement cutoff, and the code comment calls it "POST-CAPTURE ASK MOVEMENT". Not usable as a pregame feature as built.

### E7: dedup and provenance
- Dedup keeps the first row in file order, not the earliest placement; placed_at is empty for 2,632 of 3,311 rows. Outcome is unaffected, but any time-based split by placed_at would be wrong (the study splits by game_date, OK).
- 2,414 of 3,311 legs have no model_source ("none/legacy"); 78 legs have model_p exactly equal to side_ask. Market-fallback exclusion relies on the source string, so unlabeled price copies may remain. Small, but should be checked.
- 82 legs come from `blend50(model,book_nb)`, partly book-derived.

### E8: minor count mismatches
- NCAAB totals YES 131 vs 128; NFL rush 25 excludes PROT without saying so.

## Checklist coverage
| Area | Status |
|---|---|
| Data integrity | Mostly OK; dedup order and unlabeled sources not addressed (E7) |
| Leakage | Holdout sealed and walk-forward by date: OK. Penalty sizes and 0.30/0.70 weights appear hand-set; not shown to be chosen out of window. Steam feature look-ahead risk (E6). OT/blowout used only for forensics: OK |
| Stats | No CIs anywhere in the report. Ledger has 40 variants with BH flags for hard rules, but calibrator variants and tier thresholds have no FDR entry. Legs are correlated: 453 games, mean 7.3 legs/game, max 73; 205 multi-rung groups (460 legs). No cluster CIs. No base-rate framing for the 0.97 tier |
| Sports causality | Partial. Minutes, injuries, OT, altitude, blowouts, pace examples for NCAAB totals are discussed. The #1 factor is still framed as "market-implied hidden information" without naming the sports cause per miss. No box-score post-mortem per miss |
| Full 2x2 | Missing. Only placed legs analyzed. Unmodeled high-ask legs (2,042, 89.91%) are a widening pool, but skipped legs are not split into skipped-hit vs skipped-miss with reasons |
| Niche factors | Listed as candidates (refs, altitude, goalies) but not investigated on actual misses; no matchup/defender data |
| Six-sport extrapolation | Good matrix across all six sports. But the data has zero MLB legs and only 32 NCAAF legs, which is not stated |
| Widening-first | Stated, and the +62% unmodeled pool is the right direction. But the tradeoff curve is a veto curve, and live R1/R4 drop legs (E4). Pool size is shown in the curve |
| Blaine's rules | Blend and R4 conflict with own-model rule (E1). *PROT routing is aligned. 85% floor kept. Side-first not discussed |
| Recommendations | Build list has priorities and rough impact, but no owners |
| Shadow vs live | Mislabeled (E5) |

## Prioritized fixes

### Must-fix before the Dec 31 9:30 AM PT ladder
1. Turn GB-219 live rules off until reviewed: set `research/leg_veto/live_rules_config.json` `"enabled": false` or run with `GB219_LIVE_RULES=0`. Owner: Bet Placer / leg_veto lane. (Reviewer did not change anything.)
2. Do not use `calibrated_blend_pen_v1` or the 0.30/0.70 blend as a leg probability or ranking key. If market disagreement is used, use it only as a flag that triggers a sports check (lineup, minutes, role, news), keeping our model as the probability. Owner: leg_veto lane + Right-Tail & Calibration Lead.
3. Replace R4 with a model-side fix or a shadow flag; if any shrink stays, cap the market weight well below 50% and validate walk-forward that it beats model-only. Owner: leg_veto lane.
4. R1: re-price NCAAB totals YES but do not drop them when they fall under the floor unless a forward shadow shows the drop helps; report pool size. Better: add KenPom tempo/efficiency features (Blaine has KenPom). Owner: NCAAB Specialist.
5. Do not ship the integer "N - 0.5 continuity fix". Close it as "already correct" unless a specific historical model file is shown to use P(X > N). Owner: Bugs / Model Researcher.
6. Withdraw "100% OOS at >= 0.97". Restate as "112 legs, 35 games, 5 dates, 0 misses, market-priced >= 0.96; not distinguishable from the ask". Keep 0.92/0.94/0.97 tiers shadow-only. Owner: leg_veto lane.
7. Update FINDINGS section 6 to say which rules are live. Owner: leg_veto lane.

### Nice-to-have
- Add Wilson and game-cluster bootstrap CIs to every table.
- Add tier thresholds and calibrator variants to the ledger with FDR.
- Rebuild steam as strictly pre-placement quote movement.
- Check the 78 model_p == ask legs and the unlabeled sources.
- Full 2x2 on taken vs skipped legs with sports reasons; per-miss box-score post-mortems; matchup/defender tracking.
- State MLB/NCAAF coverage gaps; assign owners to the build list.
- Dedup by earliest placement rather than file order.

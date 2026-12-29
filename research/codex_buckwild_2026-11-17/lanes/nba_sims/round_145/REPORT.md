# Head coach: R144 checked settlements but left the blend calculation exposed

R144 identified synthetic payout-field ambiguity, but a valid settlement still does not ensure a valid interpretation of every reported statistic. R140's scorer computes its two blend weights from the **baseline** simulator even though the round's central intervention is the downside-minutes mixture. This round demonstrates how that distinction can reverse a diagnostic. Next drill: when the original outcome gates open, independently authenticate finality, identities, terms and settlement, then explicitly compute and label both baseline and mixture blend diagnostics without changing the frozen protocol or treating validation-fitted weights as OOS evidence.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high in the code-level finding and the three artificial demonstrations; unknown in the sign or size of its effect on the real cohort or any model edge. No model, betting rule, feature, or ticket is promoted. This is not a scored economic test: **0 economic tests**, no effects or confidence intervals estimated from real outcomes, and no new preregistration or cohort. The round therefore does not meet the economic-test objective.

## Existing preregistrations formally reported

| Existing study | Frozen NBA points contracts / physical games | Current status |
|---|---:|---|
| R137 prior projected-minutes scenario | 12 / 1 | WAITING until Dec 2 10:00 AM PT and every selected game and venue market is final. |
| R138 scoring simulator | 12 / 1 | WAITING under the same clock and finality gates. |
| R140 downside-minutes mixture | 27 / 3 | WAITING under the same gates. |

The cohorts overlap and are not 51 independent observations. The committed original protocols require further identity, terms, settlement and finality review; their sample sizes are below the respective inferential/promotion thresholds. R139's empty capture has already been reported. A calendar deadline by itself is not a finality check. The Dec 8–21 replication and all other named holdouts remain sealed.

The lane has three unscored frozen cohorts, exceeding the manager's two-cohort limit. Accordingly, the explicit close-as-many-as-you-open restriction prevents a new economic preregistration even though the generic round instructions request one. This report formally describes three existing studies; it does **not** count them as scored or retired, and it does not release the cap. No PREREG.md was created, amended, or committed. The unambiguous next economic action is to score an eligible original study once its original gates pass, rather than create a replacement forward test.

## Synthetic diagnostic: baseline versus mixture

The [R140 preregistration](../round_140/PREREG.md) makes the mixture the central intervention and describes the blend weight only as validation-fitted and exploratory. Its [grader](../round_140/grade.py) constructs `blends` and `blends_ask` using `p_sim`, the baseline; its primary paired mixture differences use `p_adjusted`. The emitted fields `descriptive_blend_weight_mid` and `descriptive_blend_weight_ask` do not name the model. Therefore they are correct as *baseline* descriptive blends but cannot be attributed to the mixture. This does not establish an error in its paired Brier or log-loss formulas, and it does not establish an incorrect real result: the grader has not been run here on real outcomes.

The [offline test](test_blend_diagnostic.py) parses only the two actual blend expressions from the grader and evaluates them on entirely invented data, then checks an independently coded 0.01-grid reference for both model keys. It never imports or executes the grader, opens a cohort or reads a settlement. Three fixtures cover both signs and the identical-model control; each has four repeated artificial rows and is not four independent games.

| Invented outcomes, baseline p=0.20, mixture p=0.80 | R140 output vs mid / ask | Independent mixture reference vs mid / ask |
|---|---:|---:|
| All four win | 0 / 0 | 1 / 1 |
| All four lose | 1 / 1 | 0 / 0 |
| Identical models (both p=0.70), all four win | 1 / 1 | 1 / 1 |

Both comparators were fixed at artificial midpoint 0.50 and ask 0.60; the synthetic outcomes are deliberately extreme to show direction, not to estimate frequency. The [results and source hash](synthetic_blend_results.json) reproduce all six comparisons and the baseline reference. Each actual result matches the baseline reference; the two different-model examples disagree with the mixture reference. Bounds of the unit interval, the 0.01 grid, score clipping and smallest-weight tie choice match the original expression. None of this demonstrates how the two real weights will differ after settlement.

After release, preserve original outputs, explicitly label these fields **baseline-versus-mid** and **baseline-versus-ask**, and compute mixture-versus-mid and mixture-versus-ask independently on the same authenticated binary cohort as separately labeled descriptive diagnostics. Disclose that this is a scoring clarification, not a newly preregistered economic hypothesis. Do not select or deploy a blend on this same evaluation set. The selection-universe, normal-finality and payout-field limitations documented in R141–R144 remain unresolved; do not run the original grader blindly or modify it, the original receipts or the frozen selections.

## Scoreboard and parlay readiness

| Sport / market | Newly settled eligible legs | Model / Kalshi ask log loss, Brier and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA player points, R137/R138/R140 | 0 | Unknown; outcome gates not reached | Unknown / unknown |
| NBA other props and game lines | Not assessed | Unknown | Unknown |
| Other sports and market types | Not assessed | Unknown | Unknown |

New 75–<85% / 85–<95% model legs graded: **0 / 0**; hit rates, CIs and adjusted p-values are not estimable. R140 planned two tests, **0 run**; no BH/BY q-values can be calculated. The exposed selected mixed-sport Nov 13–15 reference (n=473) reports model/ask log loss **0.375 / 0.313**, and hit/model/ask **89.6% / 79.8% / 90.6%**. An older exposed NBA reference reports ask/raw-model Brier **0.18101 / 0.1872** and approximately zero model blend weight; neither validates these cohorts.

Round-built ≥750x paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated joint probability, actual payout and haircut are unknown. Gross break-even before fees is **0.133333% at 750x** and **0.100000% at 1000x**; no calibrated joint exists for a gap comparison. No 99%-versus-50% edge was established.

Future OPEN idea, not a new preregistration: a downside-minutes mixture may improve individual NO-side calibration while its YES-side results worsen, or the market may already price the risk. Test both directions only in a separately preregistered, genuinely forward, adequately powered priced cohort after the lane cap permits it; retain selection rules, game clusters, fees and +1¢ stress. This round provides no evidence for either direction.

Paper only; no bets, orders, RFQs, tickets, pushes or protected-service edits. No target outcome or sealed holdout was read. The 748 prior main-loop report byte streams were read and fingerprinted in [the manifest](prior_reports_manifest.json); automated verdict triage is not an individual substantive review of every report.

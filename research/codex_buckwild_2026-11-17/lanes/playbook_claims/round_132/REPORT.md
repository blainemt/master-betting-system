# Head coach review: a losing quote is not yet a mechanism

Round 131 correctly found negative NO fee-proxy returns, but the archive was selected, book timing and depth were unauthenticated, and the analysis did not separate a midpoint forecast error from the price of crossing the spread. Drill that separation on the exposed sample. Next, stop reusing this archive as if more slices supplied fresh evidence: authenticate point-in-time game IDs, two-sided quote timestamps and size, and settlement, then enroll a separately committed prospective cohort.

**Verdict: NOT_GO for promotion; C1.8 and C5.5 remain OPEN and need independent forward data.** The two wide-minus-narrow NO net differences are negative in this archive, but neither passes the prespecified BY correction across all four tests. Confidence is moderate in arithmetic for this selected file and low in generalization; execution and independent model advantage are unknown. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `503a40666` before outcomes. This is a preregistered discovery variant, not either frozen claim's original ECE or validation test.

## What the split found

Source: 304 nominal 1+ and 471 nominal 2+ NBA threes ticker pairs, 43 game proxies overall, six exposed dates Nov 6 and Nov 10–14. Selected YES mids are 20–80¢; the archive omits the highest-probability soft floors. Width medians were fixed from quotes alone at 4¢ and 1¢, respectively, with ties in the narrow group. Neither quote time, quantity, physical game identity, settlement nor DNP/void rules have been independently authenticated. Both sides and complementary grades were required.

| Rung and comparison (wide minus narrow) | n narrow / wide; game proxies narrow / wide | Effect, 95% game-block CI | Date-block sensitivity CI | Two-sided p; BH q; BY q |
|---|---:|---:|---:|---:|
| 1+ YES hit − midpoint | 175 / 129; 42 / 39 | +8.73 pp [−2.95, +19.42] | [−2.08, +18.65] pp | .1222; .1222; .2545 |
| 1+ NO net per contract | 175 / 129; 42 / 39 | −12.30¢ [−23.27, −0.28] | [−21.76, −1.25]¢ | .0348; .0645; .1344 |
| 2+ YES hit − midpoint | 240 / 231; 43 / 42 | +7.48 pp [−0.08, +14.68] | [−1.89, +17.87] pp | .0484; .0645; .1344 |
| 2+ NO net per contract | 240 / 231; 43 / 42 | −8.99¢ [−16.23, −1.48] | [−19.47, +0.30]¢ | .0182; .0645; .1344 |

Five thousand bootstrap draws resampled game proxies with the split fixed; the six-date resampling is a separate fragile sensitivity check. Two-sided centered p values and BH/BY use the four preregistered tests. The nominal 95% game intervals and BH values are not a BY-corrected pass: all BY q > .10. Prior adaptive research is not included in these local q values. Contract weighting, repeated players/teams, varying midpoint distributions, selected ticker populations, data-derived boundaries and uncertain game identity all constrain inference. The observed wide-NO loss mixes midpoint residual, half-spread and rounded fee mechanically; it does not identify width as the cause, and a midpoint is not a fill.

[Results](results.json) and [study](study.py) preserve all cell counts, benchmark log losses, Brier scores, residuals and stressed ROI. Independent [verification](verification.json) passed 24 point/fee/multiplicity checks, with zero paired-side ask-identity mismatches; it does not recompute bootstrap intervals or authenticate source data.

## Parlay readiness and next drill

[Scoreboard](SCOREBOARD_ENTRY.md) records the exposed NBA threes groups. There are zero newly scored independent model legs and no model-versus-market log-loss result for this sample. This round built zero paper 750x+ constructs and observed no maker quotes, paper settlements or hits; whole-day counts are unknown. Gross break-even is 0.133333% at 750x and 0.100000% at 1000x. There is no reliable joint probability, fill haircut or actual-price EV.

The new [OURS] adjacent-rung depth-inversion candidate, its two-sided mechanisms and equivalence/opposite-direction falsifier are in the preregistration; it is not enrolled or tested and archive-wide novelty is unknown. The prereg describes the equivalence margin inconsistently as both “0.02 probability points” and 0.02 probability (two percentage points); resolve this in a new prospective prereg before enrollment, without retroactively amending this one. A practical forward test needs independently custodied forecasts, simultaneous sized quotes and complete native settlement, with a fixed fair-value baseline and independent date blocks before any promotion. The requested multi-season historical predictive test was not completed in this round.

The explicit round-only write boundary prohibits editing the shared playbook, registry, integration map, class outline, feature universe and engine; [handoff](PLAYBOOK_HANDOFF.md) records the proposed updates. The shared scoreboard already contains concurrent staged changes, so the round's entry is appended separately without committing other lanes' work. The requested hundreds of prior main-round reports were not substantively reviewed in full. During required background reading, the mass-search leaderboard displayed previously published aggregate sealed-holdout summaries; this was inadvertent and those summaries were not used in this diagnostic. No protected raw pool or frozen validation/holdout rows were read for this study. No bet, order, RFQ, venue ticket, deletion, protected-service edit or push occurred.

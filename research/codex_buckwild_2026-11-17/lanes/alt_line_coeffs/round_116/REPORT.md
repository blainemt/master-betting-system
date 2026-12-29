# Round 116 — college team-total fatigue × form interaction

## Head-coach review

Round 115's opponent-defense proxy beat a simple spread baseline, but it lacked verified pregame timing, prices and a strong opponent-aware comparator. That is not a betting edge. This round tested a distinct interaction against a comparator that already includes both main effects.

## Verdict: NOT_GO for this historical interaction

The fatigue × recent-form interaction did **not** improve college team-total probabilities. In an exposed retrospective 2022–23 season, four chronological monthly evaluation folds included **18,044 manufactured threshold events from 4,609 games**. Negative differences would favor the interaction; both Holm-adjusted p-values are 1.000.

| Proper score | Main effects | With interaction | Difference [95% game-clustered CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.563959797 | 0.563959826 | +0.000000029 [−0.000000102, +0.000000161] | 1.000 |
| Brier | 0.188895367 | 0.188895375 | +0.000000008 [−0.000000037, +0.000000056] | 1.000 |

The final fold's interaction coefficient was **+0.00129**, with a conditional training-game bootstrap 95% interval **[−0.00345, +0.00675]**; 499 of 500 refits succeeded. This penalized logit coefficient is not a causal effect. The interaction was very heavily shrunk, so this result evaluates the fixed ridge specification rather than ruling out every possible interaction.

The baseline used a team's previous scores and manufactured 65+ and 80+ point thresholds. The comparator added a previous-day-game fatigue proxy and prior EWM3 scoring form; the candidate added their product. November supplied training history, then each December–March fold trained only on earlier months with a two-day boundary. YES and NO are complements and are counted once per event. Whole-game resampling keeps both teams and thresholds together. The intervals condition on fitted predictions; they do not capture all training uncertainty, repeated-team or date dependence, or the larger adaptive research search.

## Limits and next drill

These are previously exposed historical box scores, not independently blinded or prospectively timestamped observations. Back-to-back is a schedule proxy, not actual rest or travel. Venue, opponent quality, roster changes, corrections and exchange contract availability were not authenticated. No executable ask or fill was available, so market log loss, one-cent stress, fees, ROI and 750x+ ticket EV are unavailable. No model was promoted or wired. A prospective priced cohort and a stronger baseline are needed before considering a betting application; do not rerun this scored look.

## Custody and verification

The [preregistration](PREREG.md) was committed as `400d4a09f`, and the planned exploratory look was appended to the shared ledger before the historical outcomes were read. The [scorer](study.py), [synthetic tests](test_reference.py), and local planned registration were committed as `5a446150d` before the single score. Five synthetic tests passed, covering outcome cutoff, reciprocal game validation, complementary sides, degenerate fitting and the initial fold. [Results](results.json) include fold coefficients, selected-column source hash and exclusions; [look records](LOOK_RECORDS.jsonl) preserve the planned and scored entries. Three conflicting team-games were excluded. The shared ledger has unrelated working-tree changes, so this round's entries are appended there and preserved locally without committing other lanes' changes. No fwd_dec3 gate, sealed cohort, live database, real-bet data, placement code or protected process was touched.

# Round 156 — exploratory NBA shot-attempt interactions

## Head-coach review

Round 155 fixed a college input revision boundary but did not deliver an empirical result. Round 154's form and opponent-volume gains beat an unpriced baseline that lacked those inputs. The next drill is incremental prediction: test interactions beyond their main effects without reopening the closed 2002–03 sample.

## Result: tiny fatigue × form improvement, no matchup-orientation improvement

On **37,588 manufactured 5+ and 10+ field-goal-attempt events across 964 games**, monthly walk-forward on the exposed 2001–02 NBA season produced the following candidate-minus-main-effects differences. Negative means lower loss. The 95% intervals resample whole games; p-values are Holm-adjusted across all four planned interaction-by-metric tests.

| Interaction | Log-loss difference [95% CI]; Holm p | Brier difference [95% CI]; Holm p |
|---|---|---|
| Back-to-back × EWM3 recent form | −0.00000976 [−0.00001592, −0.00000383]; 0.0100 | −0.00000279 [−0.00000444, −0.00000116]; 0.0100 |
| Opponent attempts allowed × baseline-favored orientation | +0.00004305 [−0.00003411, +0.00011861]; 0.2869 | +0.00002426 [−0.00000267, +0.00005286]; 0.1779 |

The fatigue × form interaction passed the preregistered exploratory criterion, but its absolute improvement is extremely small. Its main-effects versus interaction log loss was **0.42560917 versus 0.42559942**, and Brier was **0.13141706 versus 0.13141427**. The matchup interaction did not pass: comparator versus candidate log loss was **0.41546120 versus 0.41550425**, Brier **0.13033707 versus 0.13036133**. The baseline without either term was log loss **0.42617954** and Brier **0.13150638** on these events.

The last training fold's fatigue × form coefficient was **+0.02865** on the logit scale per unit of the product, with game-bootstrap 95% CI **[+0.01213, +0.04598]**. The matchup-orientation coefficient was **−0.02406 [−0.07770, +0.03562]**. All 200 bootstrap training refits succeeded for each interval. These are associations with predictors as defined, not causal effects. Score CIs condition on the fitted predictions and do not include retraining uncertainty, repeated players and teams, date dependence or the wider adaptive search.

## Limits and decision

**NEEDS_FORWARD_DATA for economic use.** The archive is old and exposed; its original receipt times, revisions, player availability, actual contract listings and settlement terms are not authenticated. Back-to-back is inferred from prior recorded appearances; the opponent-volume variable mixes pace, personnel and defense. YES and NO are exact mathematical complements, counted once. The second interaction uses whether the baseline probability is above 50%, not the actually selected side; it does not establish a YES/NO market effect.

There were no matched Kalshi asks or fills, so market log loss, calibration on selected legs, fee-adjusted ROI, one-cent stress and 750x+ joint ticket EV are unknown. No paper tickets were built or graded, and no coefficient was promoted or wired. A meaningful next test needs an independently timed, priced forward cohort with a stronger baseline, authenticated availability and game/date-aware uncertainty, within all existing family and sample caps.

## Custody and verification

The [preregistration](PREREG.md) was committed as `74e0e90ff`, then the planned exploratory look was appended to the shared ledger before obtaining outcomes. The [scorer](study.py), [synthetic tests](test_study.py), and local planned ledger record were committed as `9bc3768f3` before the one scoring run. Three new checks and five existing assembler checks passed; combined collection initially failed because the two test modules share a filename, then each suite passed independently. The [results](results.json) record raw, selected-source and dependency hashes, fold counts, estimates and intervals. [Look records](LOOK_RECORDS.jsonl) preserve both planned and scored entries; the scored entry was also appended to the shared ledger without staging other lanes' changes. No forward gate, sealed cohort, live database, real-bet data, protected process or placement code was accessed.

# Round 27816 — Relief pitcher strikeout recency: preregistration

## Coach review and selection

R27815 found a log-loss improvement over independence on exposed data, but no matched market prices and no proof that its fixed dependence is correct. The recent sequence relies heavily on repeatedly explored historical box scores and weak comparators; it must not be sold as independent or economic evidence. A substantive individual critique of all earlier rounds remains unfinished.

Considered six ideas: recent form for relief-pitcher strikeout counts; fatigue and coaching coefficients with authenticated as-of data; in-game clock interactions; pitching workload and opponent run dependence; same-team target competition; and calibrated correlation under uncertain marginals. Select the first, an untested application of B-FORM-01's time-decayed last-ten form from `BLAINE_IDEA_BACKLOG.md`. Its practical value is bounded by absence of a pregame appearance forecast and executable prices. The as-of A1/A3/A4 preregistration is formally reported unfit and unscored under its unchanged 30-slate and coverage gates; this does not retire or alter it.

## Fixed research protocol

Use the same historical relief-appearance sample and filtering as round 27812 (`study.py` `prepare`): valid, unique MLB regular-season final game and pitcher rows for 2022–25; exclude starters and duplicate pitcher-date rows. Evaluation is encoded 2024–25; 2022–23 initialize history. Every forecast uses the same pitcher's last at most ten strictly earlier-date qualifying relief appearances, at least five; earlier appearances in the evaluation seasons may update later forecasts. The sample and seasons are previously exposed; each observation is held out of its own preceding input history, but this is not a globally blind or untouched season and cannot support promotion.

Both probability models use the R27812 negative-binomial count distribution, variance mu + 0.15 mu². Baseline mu is the equal-weight mean of those prior counts. Candidate mu is their exponentially weighted mean, with weight 2^(-k/4) for the kth preceding appearance, k=0 for most recent; normalize over observed history. Half-life four is fixed from B-FORM-01 before this test. Compare probabilities of 1+ and 2+ strikeouts only. Zero means yield probability zero. Binary log loss clips to [.001,.999], Brier remains unclipped. Report row-weighted candidate minus baseline (negative favors candidate); 95% intervals and two-sided centered-null bootstrap p-values use 5,000 whole-game resamples, seed 27816. Holm adjust across all four threshold-by-metric comparisons. Declare an improvement only for negative difference with Holm p<.05. No other thresholds, half-lives, subgroup inference, tuning or sensitivity looks.

Report sample sizes, per-season counts, input hashes, prediction vs hit rates and descriptive candidate 70–90% bands. Game clustering does not address repeated pitchers or common dates. Recorded appearances condition on future participation; pregame lineup, stat revision timing, settlement/void rules and actual market prices are not established. No claim of market edge, ROI, independent validation or promotion.

## Custody and cap

Register family `mlb|relief_pitcher_strikeout_count|last10_half_life4_recency_vs_equal_mean` and sample `MLB-RELIEF-STRIKEOUTS-2024-2025-PRIOR10`: the latter is the second scored look after R27812, with at most one later sample look. Check family and sample ledger before scoring, preserve the earlier protocol, commit this prereg and planned record first, then record a scored look. Do not inspect fwd_dec3 gates or sealed outcomes, access live databases or real-bet files, change placement code, or touch protected processes. Paper only.

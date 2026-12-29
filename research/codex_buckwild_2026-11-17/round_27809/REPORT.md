# Round 27809 — MLB opposing team scoring joint

## Head-coach review

R27808's fixed joint adjustment worsened both scores on exposed data with miscalibrated marginals and no prices. A string of retrospective formula comparisons is not evidence that a parlay is profitable. Earlier rounds too often recycled outcomes, chose weak baselines or treated status checks as progress. The [preregistration](PREREG.md) considered six ideas and chose one joint equation; individual substantive critiques of every earlier round remain unfinished.

## Result

**The fixed positive-dependence candidate worsened both scores versus independence.** The event is both MLB teams scoring at least three runs. For each side, the marginal is R27807's negative-binomial probability using a mean built from up to 20 strictly earlier team games, minimum ten. The baseline multiplies the two marginals; the candidate multiplies that product by `1 + 0.5(1−p)(1−q)`. The coefficient is an assumption, not a fitted dependence estimate.

| Metric | Independence | Candidate | Candidate − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.255403 | 0.258187 | +0.002783 | [+0.002267, +0.003316] | 0.000400 |
| Log loss | 0.704316 | 0.710043 | +0.005727 | [+0.004679, +0.006818] | 0.000400 |

Lower is better. Both adjusted comparisons favor the independent baseline; neither meets the registered improvement rule. Mean marginal probability was 73.20% against 69.12% observed. Mean joint probability was 53.58% under independence and 55.42% under the candidate, versus 46.18% observed. **Overestimated marginals can explain part of the difference**; this does not identify the true team-score dependence or rule out all positive-dependence models.

The 4,736 games comprise 2,367 from 2024 and 2,369 from 2025, with 2022–23 initializing histories. Source data and evaluation seasons were already exposed in R27807, which supplied the marginal model; this is prior-only, out-of-fit historical research, not independently blinded validation. Earlier evaluation games can enter later forecasts. A same-date team conflict excludes both teams in that game; 322 source games were excluded by that rule and 192 failed scope or validity checks. There were no unpaired evaluation sides. [Results](results.json) include source and preparation-code hashes and full counts.

Intervals are unadjusted percentiles from 5,000 game resamples; Holm covers the two prespecified comparisons. Shared dates, repeated teams, uncertainty in marginal model choice and the wider adaptive research program are not separately accounted for. Historical data and correction receipt times were not authenticated. No timestamp-matched Kalshi asks, terms, depth, fees or fills were joined, so market log loss, ask-based paper ROI and executable joint value are unavailable. No model was promoted or wired live.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27809_TEAM_JOINT_LOOK.jsonl) were committed as `1b3f8c0e7` before scoring. The [scored look](../../codex_manager/look_ledger/MLB_R27809_TEAM_JOINT_SCORED.jsonl) is this distinct family's first and conservatively the **second** on R27807's overlapping team-run sample; one sample look remains, subject to all other rules. The [study](study.py) verifies committed registration, requires precisely the prior R27807 scored record, refuses a second score and records hashes. Two synthetic tests passed for pairing, rejecting duplicate team records, joint arithmetic, score and Holm output; R27807's existing preparation code supplies the strictly earlier-date features.

The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) records the scores without committing unrelated existing shared-scoreboard edits. No priced 750x+ paper ticket or hit was produced; joint fill-adjusted EV is unknown. Gross fair break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x before fees. The already-open as-of A1/A3/A4 preregistration remains unchanged under its original 30-slate and coverage gates. No fwd_dec3 gate, sealed outcomes, live database, protected process, real-bet data or placement code was accessed. Disk free ranged from approximately 5.5 to 22 GiB, below the 25 GB trigger; this round made no bulky derived files to archive and deleted nothing.

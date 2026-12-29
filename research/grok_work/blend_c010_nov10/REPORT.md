# Nov 10 fixed-blend grade on Grok frozen panel (22:55 PT, paper only, promotion=false)
Panel: minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz (sha e8ddbcd9, frozen 20:36 UTC, before all 6 starts); 1,367 graded over-side Kalshi prop lines, DNP void. Market = no-vig asks (= calibaudit_58's "normalized asks" convention). Formulas fixed in advance (50/50; form C c=0.10), no fitting.
Caveat: run after the minutes-gap grade on the same panel had shown market LL < model LL, so this is not blind; treat as a disjoint-date replication of the fixed formulas, not a fresh discovery.
Criterion (stated in run.py before scoring): blend beats model LL with game-cluster 95% CI excluding 0.

| | LL | Brier | dLL vs model (CI) | games better than model |
|---|---|---|---|---|
| model | 0.4889 | 0.1598 | – | – |
| 50/50 | 0.4743 | 0.1553 | −0.0146 (−0.034..+0.0003) | 4/6 |
| form C c=0.10 | 0.4713 | 0.1543 | −0.0176 (−0.045..+0.004) | 3/6 |
| market | 0.4713 | 0.1542 | −0.0176 (−0.048..+0.006) | 3/6 |

- success=false for both (CIs touch 0), although both point estimates improve on the model; 50/50 just misses.
- MIA@UTAH (late Outs) drives much of the gain. Excluding NY/MIA/UTAH: 50/50 0.4670 < formC 0.4674 < market 0.4677 < model 0.4730. So 50/50 is the most robust column off the late-Out games.
- Mid-range p∈(0.15,0.85), n 933: model 0.5978 vs market 0.5793. The mid-range gap replicates (tail_calib plan item 1, on this larger panel rather than the 2-game file).
- Form C ≈ the market here (it reaches m whenever |p−m|≥0.10), so it adds nothing beyond deferring to market.
Next: Nov 11 frozen panel, same fixed columns, aiming for CI exclusion over ≥2 dates pooled (Nov 10+11, game-clustered).

## CORRECTION (2026-11-11 00:05 PT)
Herro plays for MIL, not MIA. The declared late-Out sensitivity should have excluded NY/MIL/UTAH, not NY/MIA/UTAH. Corrected numbers are in ../lateout_retro/REPORT.md. Qualitative minutes-gap conclusion stands; the "50/50 best off late-Out games" claim does not (market ≈ form C ≈ 50/50 there).

# Head coach: round 128 fixed a schedule blind spot but still could not beat a price

Round 128's joint compression feature failed and the seven-game identity audit did not authenticate the schedule or any market edge. This round drills an actual team-scoring change against the same penalty-controlled baseline; the result does not clear the bar either. **Verdict: NOT_GO for this fixed historical feature; NEEDS_FORWARD_DATA for market economics.** Confidence is high in the reproduced arithmetic, moderate in the historical feature conditional on the source files, and unknown for executable market edge.

## P17 recent scoring shock

The [preregistration](PREREG.md) was committed as `d25131edd` before scoring. For each team, the feature takes the last-three average of full-game points scored plus conceded minus the last-ten average; it sums the teams and residualizes against the discovery baseline. Thus it measures a recent scoring environment, not actual possession pace. The baseline already includes prior-ten scoring and conceding, back-to-back rest and schedule compression. Both sides of each synthetic threshold are complementary and the two-sided analysis permits either direction.

Discovery used 1,738 eligible 2022–24 games. Development validation used 952 games in 2024–25 and 1,058 in 2025–26, 2,010 total across 288 dates. The past seasons have already been searched; 2026–27 remains sealed and was not scored. Games enter features only after their dates and histories with source gaps are excluded.

| Synthetic total | Baseline / challenger pooled LL | Gain: baseline minus challenger [95% game CI]; [95% date CI] | Gain 2024–25 / 2025–26 | BH / BY q |
|---|---:|---:|---:|---:|
| Over 210.5 | .436987 / .436756 | +.000231 [−.000657, +.001137]; [−.000677, +.001133] | −.000447 / +.000840 | 1 / 1 |
| Over 240.5 | .566660 / .566811 | −.000151 [−.002068, +.001826]; [−.002250, +.001900] | −.000821 / +.000453 | 1 / 1 |

Both fail the prespecified seasonal sign-consistency, confidence-interval and BY gates. For 210.5, pooled observed / baseline / challenger were 82.786% / 82.988% / 83.004%, and Brier .135414 / .135280. For 240.5 they were 27.711% / 27.563% / 27.590%, and Brier .191205 / .191317. Two predictive tests ran; the four unavailable native-priced sides count as p=1 in the six-slot family. This local correction excludes extensive prior adaptive research. Bootstrap intervals condition on fitted models and do not include source or model-selection uncertainty. These results do not establish a causal fatigue or pace effect.

The [verifier](verify.py) independently recomputed predictions, fitted gradients, union counts and 200 sampled team-side histories including the three-versus-ten feature; see [verification](verification.json), [study](study.py), [results](results.json), and [compressed audit](feature_audit.csv.gz). It uses the same source files, so this is not independent source authentication. The 2024–25 box file has seven period-only IDs, and the historical release times, corrected-score chronology and complete official schedule remain unverified. The two thresholds are synthetic, not authenticated available Kalshi rungs.

## Market scoreboard and paper readiness

| Sport / market | Model vs native mid/ask LL, Brier and calibration | Paper ROI at ask + fee / +1¢ |
|---|---|---|
| NBA full-game total YES / NO | Unknown; zero independently custodied, feature-matched, priced and settled forecasts | Unknown / unknown; n=0 |
| NBA moneyline, spreads, team totals and other sports | Not newly tested | Not newly tested |

The planned fee proxy is .07 × ask × (1 − ask); venue rounding, quote persistence and execution remain unverified. New independently graded model 75–<85% / 85–<95% legs: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint probability, maker payout and haircut remain unknown. Gross 750x / 1000x break-even is **.133333% / .100000%** before fees, and the gap from a calibrated joint probability is unknown. The selected, exposed mixed-sport Nov 13–15 reference has n=473, model / ask LL .375 / .313 and observed / model / ask 89.6% / 79.8% / 90.6%; it is not a fresh NBA validation.

Round 125's [offline watch](../round_125/README_WATCH.md) is still incomplete: it cannot autonomously discover every NBA rung, produce independent full-universe forecasts, authenticate sizes or verify final settlements. The requested forward all-rung watch and Nov 25 freeze therefore remain unmet; a freeze cannot be backdated. No bets, orders, RFQs or venue tickets were created and no model was promoted.

## Next drill

Trace the seven missing box IDs through the round-50 fetch path and obtain dated independent archives before asserting source chronology. For a new factor, use fresh preregistration, opponent-adjusted recent possession pace rather than this raw score trend, and a genuinely nonsealed prospective sample with committed pre-quote forecasts and matched sized native asks. Finish the autonomous paper watch only with verified market discovery, settlement mapping and full-rung forecasts; don't claim this exposed replay demonstrates value.

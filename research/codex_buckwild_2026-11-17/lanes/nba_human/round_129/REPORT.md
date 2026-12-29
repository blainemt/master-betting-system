# Head coach: a better control helps, but the data still set the ceiling

Round 128 exposed a weak baseline but stopped before comparing its residual features with the same lower-penalty baseline. That left the most useful question unanswered. This round closes that comparison: all three 20+ point features retain small gains on repeatedly exposed historical data; none of the 10+ variants passes. The next drill is to rebuild and verify the historical game spine and minute units, then make predictions before games and compare them with independently recorded, sized Kalshi asks. Do not treat a local significance test on reused seasons as a market win.

**Verdict: NOT_GO for promotion; NEEDS_FORWARD_DATA for feature-matched economics.** Three 20+ features pass the fixed *developmental* gate, subject to source and adaptive-search limitations. Confidence is moderate in the calculation on these input files, low in their generalization, and unknown for executable profitability. No model change or bet was made. The [preregistration](PREREG.md) was committed as `c56a46b77` before this round's computations.

## P12: matched baseline

Discovery was 45,413 appearing-player games in 2022–24; development validation was 43,671 player-games in 2,095 games across 296 dates in 2024–26. Each season and November 2025 were already exposed. November alone has 3,180 player-games across 161 games. The forecasts are conditional on a player appearing; pregame availability and inactive settlement were not modeled. Current 2026–27 outcomes and named sealed pools were not inspected.

Each feature was residualized using discovery only, then added separately to a .01-ridge logistic baseline with the same .01 penalty on each non-intercept coefficient. Positive gain means lower challenger log loss. Results show the pooled game-cluster 95% interval; the date-cluster intervals are in [predictive.json](predictive.json).

| Next-game points | Prior-three-team-game feature | Baseline minus challenger LL [95% game CI] | BY q, 14 slots | Development gate |
|---|---|---:|---:|---|
| 10+ | Rotation-share variability | −0.000070 [−0.000147, +0.000005] | 1.000 | fail |
| 10+ | Largest win margin | −0.000075 [−0.000171, +0.000023] | 1.000 | fail |
| 10+ | Largest loss margin | −0.000059 [−0.000178, +0.000058] | 1.000 | fail |
| 20+ | Rotation-share variability | +0.000238 [+0.000136, +0.000340] | 0.0046 | pass |
| 20+ | Largest win margin | +0.000329 [+0.000146, +0.000512] | 0.0121 | pass |
| 20+ | Largest loss margin | +0.000280 [+0.000128, +0.000434] | 0.0114 | pass |

All three 20+ gains were positive in each validation season, and their date-cluster intervals also excluded zero. Their November 2025 gains were +0.000376, +0.000273 and +0.000375, respectively. For pooled 20+, observed hit rate was 16.12%, baseline mean 16.64%, and challenger means 16.60%–16.64%; baseline LL/Brier was .309893/.095222 and challengers ranged .309564–.309655 / .095111–.095158. The 10+ baseline LL/Brier was .509228/.169196; all three challengers worsened both. These small, correlated improvements do not prove a causal coach or motivation effect.

The combined [multiplicity table](multiplicity.json) corrects six predictive comparisons, two real-price diagnostics and six unavailable feature-specific economic sides, assigning p=1 to the latter. Its BH/BY values supersede the standalone correction blocks in the two input JSON files. It does not correct earlier adaptive rounds. Game and date cluster intervals condition on discovery-fitted parameters and do not fully address player/team dependence, selection, model tuning or source revisions. An independent Newton-score refit reproduced all six pooled point estimates within 1.9×10⁻¹⁰; it did not independently validate the input histories or bootstrap ([verification](verification.json)).

## Input integrity: source format changes and a missing game spine

The [internal source audit](source_audit.json) found all 25,687 and 26,095 recorded player-minute rows in the 2022–23 and 2023–24 box files are whole numbers; their team-game minute sums have a median of 235, below regulation's 240. This is consistent with truncation but does not establish the original upstream encoding. In 2024–25 and 2025–26, interpreting fractional values as minutes:seconds gives sums within one minute of 240 or 265 for 2,424/2,446 and 2,444/2,460 team-game groups, respectively, compared with 8 and 5 under a simple decimal-minute interpretation. The latter check deliberately only considers regulation and one overtime. However, 55 and 77 raw rows respectively have fractional base-100 seconds of 60 or more; those records require source-level investigation, not an assumption about the clock. The R127 construction excluded games failing its own checks.

The period feed includes seven 2024–25 regular-season game IDs absent from the box source; the other three examined seasons have no ID difference between these two feeds. Neither is an authenticated complete schedule. Since the R127 features use the last three *retained* team games, intervening missing games can change features without being flagged. This confirms the need for a union spine, explicit gap propagation, clock-source authentication and availability coverage before treating the positive historical comparisons as trustworthy in deployment.

## NBA points copied-price economic diagnostic

This separate replay does **not** use the tested rotation features. It repeats previously examined copied paper candidates and grades from Nov 10–28, selecting one deterministic points ticker per game/date before pairing both sides. It is a real archived-price diagnostic, but the ask depth, independent custody, execution and final settlement have not been verified. The 117 paired observations cover 17 dates and are not fresh OOS evidence. ROI includes the preregistered fee proxy .07 × ask × (1−ask), per contract; +1¢ stresses entry.

| Side | Hit / model / copied ask | Model / ask LL | Model / ask Brier | ROI at ask [95% game CI] | ROI +1¢ |
|---|---|---|---|---|---|
| Higher-model side | 80/117; 68.38% / 69.52% / 70.30% | .5818 / .5537 | .1983 / .1871 | −4.53% [−15.84%, +6.17%] | −5.80% |
| Opposite side | 37/117; 31.62% / 30.48% / 32.14% | .5818 / .5528 | .1983 / .1862 | −5.67% [−28.79%, +17.62%] | −8.47% |

The date-cluster ROI intervals are [−14.39%, +4.25%] and [−24.35%, +15.22%]; two-sided maximum game/date p values are .422 and .647, both BY q=1. Neither side demonstrates an edge. The two sides are dependent and the selection was previously seen. This diagnostic cannot answer whether the historical feature candidates would beat actual asks. No matched feature forecasts, sized quotes or authenticated fills were available.

## Scoreboard and parlay readiness

NBA points feature-matched independent model/ask LL, Brier, calibration and fee-adjusted ask ROI: **unknown; n=0**. Other sport/market types were not newly assessed. Prior context only: selected Nov 13–15 mixed-sport legs n=473, model/ask LL .375/.313, observed/model/ask 89.6%/79.8%/90.6%; that is not this round's independent evidence. Newly independently graded model 75–<85% / 85–<95% legs: 0 / 0.

This round built **0** 750x+ paper tickets, with 0 maker-priced, 0 proven positive EV, 0 settled and 0 hits. Whole-day totals, calibrated joint chance, actual payout and fill haircut are unknown. Gross payout-implied chances at 750x and 1000x are 0.133333% and 0.100000%, before fees; the calibrated model-to-break-even gap is unknown. No executable 99%-versus-50% gap was established.

Next round: reconstruct the union schedule and preserve missing-game markers; independently authenticate minute unit and target-day availability; rerun a fixed historical comparison only after those repairs. Separately preregister and capture future model forecasts, native sized asks, settlement and +1¢/fee economics for both sides. No sealed holdout, protected process, frozen list, real-bet data or deployed model was changed. No orders, RFQs, venue tickets or bets were placed; commits are local only.

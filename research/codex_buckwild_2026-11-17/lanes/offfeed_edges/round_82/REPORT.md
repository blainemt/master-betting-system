# Head coach: the last rink test missed, and this referee drill missed too

Round 81's rink correction did not pass its later-season test and was not a player forecast. This round changed the question: could a referee crew's past free-throw tendency improve a prediction of individual free-throw attempts, especially for players who draw fouls? **Not under the fixed test.** Next drill: obtain timestamped crew assignments and test a separately frozen points-prop forecast with genuine pregame availability and native Kalshi asks. Do not keep retuning the same exposed games to manufacture a result.

## NBA free-throw attempts: NOT_GO for both fixed tests

We committed the [plan](PREREG.md) as `c635eca006258c73b3d23c160bf3e33eb05ac06e` before calculating outcomes. We trained on 2023–24, checked 2024–25 and replayed 2025–26. The comparison adds a player foul-drawing × crew free-throw tendency term to a model that already knows both factors and the player's recent attempt rate. A positive gain means lower, better log loss. We tested effects in either direction; the local BY correction covers six tests, including four unavailable economic comparisons.

| Attempts floor | Players' game appearances in 2024–25 / 2025–26 | Log-loss gain, 2024–25 / 2025–26 | Pooled gain, 95% date-cluster interval | BY q |
|---|---:|---:|---:|---:|
| 2+ | 15,125 / 15,595 | +0.000000092 / −0.000000114 | −0.000000012 [−0.000000676, +0.000000660] | 1.000 |
| 5+ | 15,125 / 15,595 | −0.000000045 / −0.000000014 | −0.000000029 [−0.000000059, +0.000000001] | 0.793 |

The pooled sample covers 2,140 games on 288 dates. At 2+, baseline/challenger log loss was .602226139/.602226151 and Brier .207905157/.207905100; actual and challenger-average probabilities were 54.18% and 54.25%. At 5+, log loss was .362134548/.362134577 and Brier .110653402/.110653413; actual and challenger-average probabilities were 16.91% and 16.88%. The fixed regularization and the small interaction scale make this a narrow test, not proof that officials never matter. Both seasons were previously exposed; assignments are retrospective, selection and opponent styles can confound the referee signal, the sample only includes players who played, and date clustering does not fully cover repeat players and officials. Attempts are not points. Confidence is **high** that both fixed diagnostics missed their gates, and **unknown** for market value.

[Study and results](results.json) retain counts and coefficients; [verification](verification.json) passes 27 source-hash, prereg-ancestry and arithmetic checks. This verification does not independently reconstruct histories, refit models or audit assignments. The shared team-game pickle was deserialized in full before its 2023–25 filter; it may contain later-season rows. No later-season rows were inspected or scored, but this was not an isolated season-only read. Future rounds must use season-partitioned data or filtering at the source. Neither model-versus-ask loss, calibrated executable gap, fee-adjusted ROI nor +1¢ ROI is known: no eligible matched native prices, prequote forecasts, depth and settlement were tested. No feature was promoted or wired.

## Existing forward paper: NEEDS_FORWARD_DATA

The standard status script was run through a [read-only local wrapper](refresh_status.py), writing [only here](results/STATUS.md). At the 6:24 AM PT refresh it still reported zero internally graded paper entries. A separate read-only check found no new relevant paper entries after the prior reconciliation; the following are **reused round 80 saved-receipt results**, not independent new results or verified fills. Quote age, displayed depth, identity and settlement treatment remain unresolved.

| Wind test | NFL wins / games | CFB wins / games | Saved-ask ROI at fee / with +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted wind | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m model rungs | 27/32 entries in 2 games | 115/212 entries in 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

Each sport requires at least 40 eligible windy games and its other frozen conditions; the CFB late-under game-cluster interval spans −13.32% to +80.84%. W1m rungs from one game are dependent. See [round 80's reconciliation](../round_80/reconciliation.json) for calculations.

NBA S1L previously reconciled 2,611 binary rungs in 25 games: adjusted / market-mid log loss .460480 / .460415, difference +.000065 [−.001107, +.001187] by game; actual / model / midpoint averages 42.05% / 41.82% / 41.94%. The count exceeds 150 but cohort eligibility, game identity and scalar settlements need verification before the fixed verdict; midpoint is not ask. S1P had 10 wins in 23 picks across 12 games, saved-ask ROI −10.70% [−38.67%, +25.30%], −12.57% at +1¢; model / ask log loss .61848 / .60004. The 150-pick gate is unmet. N1b has 0 signals and 0 follow-ups versus 100 required. N1c has no newly authenticated first-public confirmation with exact-side quote against 60 required; its 35 saved pages do not establish when the news first became public. CLV is unknown for both.

## Parlay readiness and next sources

This round built **0** 750x+ paper combinations, obtained **0** maker prices, and settled **0/0** priced combinations. Whole-day totals, calibrated joint chance, fill haircut, and joint-minus-break-even gap are unknown. Before fees a 750x payout breaks even at 0.133333%, and 1000x at 0.100000%. Newly independently graded legs in the 75–85% and 85–95% bands: zero each. [Scoreboard entry](SCOREBOARD_ENTRY.md) separates market evidence from this synthetic historical test.

Five ranked source ideas and one falsifiable open claim are in [the handoff](IDEAS_AND_CLAIM.md). This round's explicit write boundary excludes the shared catalog, playbook, integration table and live collector database; no claim or shadow feature was changed. Firecrawl used **0 credits** for this round; [live balance](credit_balance.json) was **57,721** at 6:25 AM PT, above the 15,000 floor and subject to concurrent use. The offfeed collector was alive and left alone. No bets, orders, RFQs, exchange tickets, pushes, named sealed-pool access, or current-season outcomes inspected or scored. The whole-pickle read limitation is described above.

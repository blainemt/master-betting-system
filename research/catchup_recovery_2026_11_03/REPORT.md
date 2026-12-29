# Blaine: catch-up, grades and model repair

Updated 2026-11-04T08:32:43-08:00. Results cover November 2–3; the recovered next slate is November 4.

**All 14 recorded November 2–3 Kalshi tickets lost. All November 3 game outcomes on those tickets are now graded; 70 leg appearances belong to November 4 games and remain pending. Those future legs cannot rescue a ticket with a settled losing leg. Dabble had partial-hit results that may qualify for Hedge payouts; actual Dabble receipts are still needed to confirm dollars.**

I repaired CFB grading, added one-leg-per-game controls and a market-fallback rejection, tested calibration and player-prior changes out of sample, and built independent game-line models for NBA, NHL, NFL and CFB. The tests support narrow improvements. They do not support increasing stakes across all models.

## What is graded

Every November 2–3 Kalshi leg file and its receipt was reconciled, including nested receipts and the combined November 3 receipt file. Outcomes use public finalized Kalshi markets. No real-bet source was changed.

| November 3 ticket | Saved quote multiple, before fees | Won / lost / future legs | Ticket result | Recorded stake, including fees |
|---|---:|---|---|---:|
| LARGE2 | 66.7x | 22 / 1 / 22 | Lost; official payout $0 | $1.7927 |
| SMALL | 4.1x | 7 / 1 / 8 | Lost; official payout $0 | $1.7989 |
| X300B | 588.2x | 5 / 1 / 20 | Lost; official payout $0 | $1.4359 |
| X500B | 714.3x | 5 / 1 / 20 | Lost; official payout $0 | $1.4979 |

November 3 cost **$6.5254 including fees**, with $0 official payout. SMALL busted on OHIO–Akron first-half Over 13.5. LARGE2 busted on California Baptist moneyline. X300B and X500B both busted on North Florida–California Baptist Over 147.5. That shared loss illustrates portfolio concentration.

November 2: A, B and C each missed one leg; BIG1, BIG2 and SAFE25 each missed four. The six pregame tickets were 227/242 leg appearances (93.8%); the four live tickets were 57/66 (86.4%). These exact-file counts differ from the earlier coaching note. Eight November 2 parent markets confirm $0 payout. LIVE2 and LIVE3A have truncated parent tickers in their saved receipts: their component losses establish recorded-ticket losses, but exact parent settlement/fees cannot be reconciled from those shortened identifiers. Saved stakes total $15.811, including two rounded amounts with separately unknown fees.

Full ticket grades, individual busts and receipt pricing: [Kalshi grades](grading_v3/kalshi_grades.json), [forensics](receipt_forensics.json). The remaining 52 distinct contracts / 70 appearances are all dated November 4, not missing November 3 results.

| Dabble manifest | Final hits | Standard unadjusted Hedge table scenario |
|---|---:|---|
| Nov 2 d16 | 14/16 | 20x; actual return unverified |
| Nov 3 delivered8 | 3/8 | 0x |
| Nov 3 delivered16 | 9/16 | 0x |
| Nov 3 delivered16b, saved as delivered11b | 9/11 | 5x; actual return unverified |
| Nov 3 additional five-leg dabble manifest | 2/5 | 0x |

The CFB receiving-yard parser was missing. Riley Neer recorded 54 yards, so Less 60.5 wins; this now grades consistently in all three manifests containing him. All archived Dabble slips were graded, including earlier revisions and candidate cohorts kept separate from delivered picks.

**The 11-versus-7 uncertainty is preserved.** The file named delivered16b already contains 11 legs, with the unavailable CAR–NSH and ANA–VAN goal Less legs absent. Blaine may have trimmed again to seven. Without that exact seven-leg receipt, its possible hit count is 5–7 of seven. I did not choose a winning subset after seeing results or count the hypothetical subset as another placed slip. Boosts, shields, correlated payouts and final entry size can change the table scenarios above.

[Dabble grades](grading_v2/dabble_grades.json) and [leg ledger](grading_v2/dabble_legs.json) retain each manifest and its status. Across October 25–November 3, unique delivered full-game picks are **135/216 = 62.5%**, Wilson 95% **55.9–68.7%**, plus one void and zero unresolved. This is delivered-manifest accuracy, including the uncertain 11-leg revision; it is not a verified placed-bet ROI.

## Normal-line More / Less scorecard

The larger comparison below uses the first pregame forecast per exact game/player/stat/normal strike/side, matching a saved Dabble main line. It excludes easy-alt substitutions, live entries, pushes and voids. Board forecasts are separate from delivered slips; both cohorts and every sport/stat cell are in the linked scorecard.

| Sport | Side | W / N | Hit rate | Wilson 95% |
|---|---|---:|---:|---|
| NBA | Less | 2822/4482 | 63.0% | 61.5%–64.4% |
| NBA | More | 1518/3087 | 49.2% | 47.4%–50.9% |
| NFL | Less | 144/283 | 50.9% | 45.1%–56.7% |
| NFL | More | 168/287 | 58.5% | 52.8%–64.1% |
| NHL | Less | 1511/2320 | 65.1% | 63.2%–67.0% |
| NHL | More | 628/1106 | 56.8% | 53.8%–59.7% |

Break-even references: **52.38% at -110; 57.74% for an independent standard two-pick 3x entry; 52.92% under the saved standard 16-pick Hedge table, including partial payouts.** Actual taps and same-game adjustments require the entry payout. A Kalshi contract needs its own ask plus fees, not a universal hit-rate threshold. Wilson intervals here are descriptive: repeated players, opposite sides and shared games remain dependent.

The strongest normal-board cells include NBA assists Less 489/718 (68.1%; 64.6–71.4%), points Less 493/757 (65.1%; 61.7–68.4%), rebounds Less 473/741 (63.8%; 60.3–67.2%) and PRA Less 462/740 (62.4%; 58.9–65.8%). NBA points More is 215/471 (45.6%; 41.2–50.2%). NFL receptions More is promising at 54/82 (65.9%; 55.1–75.2%), but its interval still crosses the two-pick reference. NHL SOG Less is 561/939 (59.7%; 56.6–62.8%); NHL goals Less accuracy is heavily affected by adjusted payout availability. CFB has only the one delivered receiving-yard Less observation, which cannot establish sharpness.

All stat types, More/Less directions, sample sizes, Wilson intervals and reference comparisons: [SCORECARD.md](SCORECARD.md), [CSV](normal_line_scorecard.csv). Neither a high hit rate nor a nominally significant cell alone establishes an executable edge.

## What improved, and what stayed in research

NBA probability correction was fitted using only issues and grades available before October 28. October 28–30 validated the fixed maps; October 31–November 3 tested them unchanged. On 2,424 eligible held-out forecasts, log loss improved from 0.6795 to 0.6710 and calibration error from 6.3% to 4.0%. The original 80–90% bucket had only 30 observations: 84.0% predicted versus 70.0% won; the correction averaged 76.5%. That reduces the error but does not eliminate it.

Only Dabble NBA PRA More and PRA Less passed positive paired date-cluster confidence limits on both validation and test. Their holdout log losses improved 0.7446→0.7035 (199 More forecasts) and 0.7001→0.6709 (361 Less forecasts). These maps remain version-scoped. November 4 uses different current model identifiers, so the export does not silently apply a historical map to that new model. NHL/NFL lacked enough earlier resolved issued evidence for the same chronological test; CFB had none.

For live NBA, an October 21 scan-only fit was tested on 48 distinct earliest recorded November 2 live contracts, across five games. Log loss improved 0.4631→0.4410. Mean forecast fell only from 93.6% to 92.3%, against 85.4% realized. The remaining error is material. One test night cannot validate live betting; repeated copies of a leg were not treated as additional independent evidence.

Rookie/new-player work adds an optional minute-weighted prior: six tiny appearances receive less weight than six full games. A returning veteran who missed last season can retain older career history. Last-season/position/role priors and separate three-point attempts/accuracy remain intact. On 28,408 held-out NBA player-games, average gains were tiny and most date intervals crossed zero. No reliable new-player improvement was proved; the default served policy was not replaced. Timestamped draft/college profiles remain supported, without inventing scouting inputs.

NHL, NFL and CFB research distributions also received a separate 2025-fit / 2026-test calibration study, preserving complementary More/Less probabilities. NHL points and CFB pass completions showed small positive date-cluster gains; several other cells regressed, including NFL pass yards/receptions and NHL goals/saves. Full results are retained; no across-the-board recalibration was promoted. These coverage models previously lost some comparisons with the actual incumbents.

New joint team-score models cover **moneyline, spread/puck line, total and both team totals for all four sports**. They train on official cached scores through the 2023 season, calibrate on 2024, and test on 2025/2026. Whole-date updates keep target-game scores out of features. Paired residual scores retain home/away dependence; integer probabilities preserve pushes and complementary sides. Older retired SBR-trained NBA/NHL artifacts remain retired.

On actual captured pregame lines, there are only 20 NBA games, 40 NHL games and 11 NFL games. NBA ML/spread and NHL ML/total do not beat captured paired no-vig market forecasts. NBA totals and NFL ML/spreads look better on these small cohorts, but do not prove a scalable edge. No current captured team-total or CFB quote cohort exists. Fixed team-total tests are model diagnostics, not substitutes for real lines. None of these game-line categories is certified for betting or mixed into a real ticket. Ninety exact saved NBA/NHL book-side candidates for November 4 demonstrate usable model coverage; they are marked research-only, with missing Kalshi tickers and no invented team-total offers.

Evidence: [calibration](calibration_results.json), [rookie priors](prior_model_results.json), [other-sport calibration](cross_sport_calibration_results.json), [game tests](game_model_results_v2.json), [Nov 4 game candidates](nov4_game_line_candidates.json). The tested adapters and models are committed; serving artifacts were not hot-swapped.

## Combo construction and what to bet more / less of

The shared selector now accepts `max_per_game=1`; the read-only live selector and normal-line builder expose `--one-leg-per-game`. Props and game lines share the same cap. Infeasible payout targets stay infeasible. The builders also reject explicitly market-implied fallback probabilities; a market-only live-total estimator cannot masquerade as our model. Existing availability, player uniqueness and probability/value rules remain in force.

Blaine’s 22% versus 70–90% maker-retention observation is now an explicit pricing stress scenario, not a fabricated fitted relationship. A posted 500x becomes about 110x at 22% retention, versus 350–450x at 70–90%, before fees. November 3 accepted-fill retention was 89.6% SMALL, 72.9% LARGE2, 93.6% X300B and 87.7% X500B. Accepted receipts do not include every rejected maker quote, so they cannot independently prove the full same-game effect. Actual fee-inclusive multipliers were lower than the quoted headline multiples.

**Favor for further standard-payout selection:** NBA assists/points/rebounds/PRA Less, with current role and injury checks. Prefer fewer normal-line legs across distinct games and actual maker quotes that meet the payout floor. NFL receptions More deserves more tracked selections before larger stakes. NHL props and new-player tails remain smaller research allocations until their exact selected markets validate.

**Cut back:** NBA points/PRA More without stronger evidence; high-rung rebound ladders and uncertain role-player minutes; live totals/ML from a big lead; same-game stacks with poor maker retention; shared universal anchors across tickets; and unsupported market-fallback legs. Do not force unavailable NHL goals Less into a slip or assume their hit rates carry standard payouts. TD stays More-only under Blaine’s rule despite historical Less results.

For a multi-ticket portfolio, retain the earlier wheel study’s exposure principle: no universal leg, track player/game overlap across tickets, and compare equal total stakes using actual joint maker pricing. One leg per game within each ticket does not diversify the same game repeated across every ticket. No simulated wheel win rate or guessed product-of-asks return is presented as realized profit.

## November 4 recovery and verification

The existing read-only daily builder exported **140 frozen forecasts: 100 NBA and 40 NHL**. The general daily-top50, NFL and CFB snapshots were missing. No old slate was substituted. These are ranked research forecasts, including rows that fail value or availability rules, with no refreshed quotes/injuries. [Recovered list](nov4_daily_top_bets.md), [full JSON](nov4_daily_top_bets.json). This completes the manual list recovery; the external Grok scheduling/usage failure itself was not reconfigured.

**85 targeted tests passed**, covering CFB outcomes, missing/DNP evidence, integer pushes, chronological features, calibration scope/version, priors and combo caps; existing grading, prior, selector, settlement and daily-report tests also pass. Protocols, source receipts, exact rows and output checks accompany the results.

All task grades and snapshots are new files. The previous root report is preserved beside the recovery artifacts. Existing real-bet and slip-manifest hashes match the initial snapshot. Some frozen-list renders changed concurrently in the running environment; this task did not write, restore or stage them, and the protection audit records those changes. No file was deleted, no bet/RFQ/order was submitted, and no command restarted :8787 or the recorder. Only this task’s code, report and evidence are committed locally; nothing is pushed.

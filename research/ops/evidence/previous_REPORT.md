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

Full ticket grades, individual busts and receipt pricing: [Kalshi grades](research/catchup_recovery_2026_11_03/grading_v3/kalshi_grades.json), [forensics](research/catchup_recovery_2026_11_03/receipt_forensics.json). The remaining 52 distinct contracts / 70 appearances are all dated November 4, not missing November 3 results.

| Dabble manifest | Final hits | Standard unadjusted Hedge table scenario |
|---|---:|---|
| Nov 2 d16 | 14/16 | 20x; actual return unverified |
| Nov 3 delivered8 | 3/8 | 0x |
| Nov 3 delivered16 | 9/16 | 0x |
| Nov 3 delivered16b, saved as delivered11b | 9/11 | 5x; actual return unverified |
| Nov 3 additional five-leg dabble manifest | 2/5 | 0x |

The CFB receiving-yard parser was missing. Riley Neer recorded 54 yards, so Less 60.5 wins; this now grades consistently in all three manifests containing him. All archived Dabble slips were graded, including earlier revisions and candidate cohorts kept separate from delivered picks.

**The 11-versus-7 uncertainty is preserved.** The file named delivered16b already contains 11 legs, with the unavailable CAR–NSH and ANA–VAN goal Less legs absent. Blaine may have trimmed again to seven. Without that exact seven-leg receipt, its possible hit count is 5–7 of seven. I did not choose a winning subset after seeing results or count the hypothetical subset as another placed slip. Boosts, shields, correlated payouts and final entry size can change the table scenarios above.

[Dabble grades](research/catchup_recovery_2026_11_03/grading_v2/dabble_grades.json) and [leg ledger](research/catchup_recovery_2026_11_03/grading_v2/dabble_legs.json) retain each manifest and its status. Across October 25–November 3, unique delivered full-game picks are **135/216 = 62.5%**, Wilson 95% **55.9–68.7%**, plus one void and zero unresolved. This is delivered-manifest accuracy, including the uncertain 11-leg revision; it is not a verified placed-bet ROI.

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

All stat types, More/Less directions, sample sizes, Wilson intervals and reference comparisons: [SCORECARD.md](research/catchup_recovery_2026_11_03/SCORECARD.md), [CSV](research/catchup_recovery_2026_11_03/normal_line_scorecard.csv). Neither a high hit rate nor a nominally significant cell alone establishes an executable edge.

## What improved, and what stayed in research

NBA probability correction was fitted using only issues and grades available before October 28. October 28–30 validated the fixed maps; October 31–November 3 tested them unchanged. On 2,424 eligible held-out forecasts, log loss improved from 0.6795 to 0.6710 and calibration error from 6.3% to 4.0%. The original 80–90% bucket had only 30 observations: 84.0% predicted versus 70.0% won; the correction averaged 76.5%. That reduces the error but does not eliminate it.

Only Dabble NBA PRA More and PRA Less passed positive paired date-cluster confidence limits on both validation and test. Their holdout log losses improved 0.7446→0.7035 (199 More forecasts) and 0.7001→0.6709 (361 Less forecasts). These maps remain version-scoped. November 4 uses different current model identifiers, so the export does not silently apply a historical map to that new model. NHL/NFL lacked enough earlier resolved issued evidence for the same chronological test; CFB had none.

For live NBA, an October 21 scan-only fit was tested on 48 distinct earliest recorded November 2 live contracts, across five games. Log loss improved 0.4631→0.4410. Mean forecast fell only from 93.6% to 92.3%, against 85.4% realized. The remaining error is material. One test night cannot validate live betting; repeated copies of a leg were not treated as additional independent evidence.

Rookie/new-player work adds an optional minute-weighted prior: six tiny appearances receive less weight than six full games. A returning veteran who missed last season can retain older career history. Last-season/position/role priors and separate three-point attempts/accuracy remain intact. On 28,408 held-out NBA player-games, average gains were tiny and most date intervals crossed zero. No reliable new-player improvement was proved; the default served policy was not replaced. Timestamped draft/college profiles remain supported, without inventing scouting inputs.

NHL, NFL and CFB research distributions also received a separate 2025-fit / 2026-test calibration study, preserving complementary More/Less probabilities. NHL points and CFB pass completions showed small positive date-cluster gains; several other cells regressed, including NFL pass yards/receptions and NHL goals/saves. Full results are retained; no across-the-board recalibration was promoted. These coverage models previously lost some comparisons with the actual incumbents.

New joint team-score models cover **moneyline, spread/puck line, total and both team totals for all four sports**. They train on official cached scores through the 2023 season, calibrate on 2024, and test on 2025/2026. Whole-date updates keep target-game scores out of features. Paired residual scores retain home/away dependence; integer probabilities preserve pushes and complementary sides. Older retired SBR-trained NBA/NHL artifacts remain retired.

On actual captured pregame lines, there are only 20 NBA games, 40 NHL games and 11 NFL games. NBA ML/spread and NHL ML/total do not beat captured paired no-vig market forecasts. NBA totals and NFL ML/spreads look better on these small cohorts, but do not prove a scalable edge. No current captured team-total or CFB quote cohort exists. Fixed team-total tests are model diagnostics, not substitutes for real lines. None of these game-line categories is certified for betting or mixed into a real ticket. Ninety exact saved NBA/NHL book-side candidates for November 4 demonstrate usable model coverage; they are marked research-only, with missing Kalshi tickers and no invented team-total offers.

Evidence: [calibration](research/catchup_recovery_2026_11_03/calibration_results.json), [rookie priors](research/catchup_recovery_2026_11_03/prior_model_results.json), [other-sport calibration](research/catchup_recovery_2026_11_03/cross_sport_calibration_results.json), [game tests](research/catchup_recovery_2026_11_03/game_model_results_v2.json), [Nov 4 game candidates](research/catchup_recovery_2026_11_03/nov4_game_line_candidates.json). The tested adapters and models are committed; serving artifacts were not hot-swapped.

## Combo construction and what to bet more / less of

The shared selector now accepts `max_per_game=1`; the read-only live selector and normal-line builder expose `--one-leg-per-game`. Props and game lines share the same cap. Infeasible payout targets stay infeasible. The builders also reject explicitly market-implied fallback probabilities; a market-only live-total estimator cannot masquerade as our model. Existing availability, player uniqueness and probability/value rules remain in force.

Blaine’s 22% versus 70–90% maker-retention observation is now an explicit pricing stress scenario, not a fabricated fitted relationship. A posted 500x becomes about 110x at 22% retention, versus 350–450x at 70–90%, before fees. November 3 accepted-fill retention was 89.6% SMALL, 72.9% LARGE2, 93.6% X300B and 87.7% X500B. Accepted receipts do not include every rejected maker quote, so they cannot independently prove the full same-game effect. Actual fee-inclusive multipliers were lower than the quoted headline multiples.

**Favor for further standard-payout selection:** NBA assists/points/rebounds/PRA Less, with current role and injury checks. Prefer fewer normal-line legs across distinct games and actual maker quotes that meet the payout floor. NFL receptions More deserves more tracked selections before larger stakes. NHL props and new-player tails remain smaller research allocations until their exact selected markets validate.

**Cut back:** NBA points/PRA More without stronger evidence; high-rung rebound ladders and uncertain role-player minutes; live totals/ML from a big lead; same-game stacks with poor maker retention; shared universal anchors across tickets; and unsupported market-fallback legs. Do not force unavailable NHL goals Less into a slip or assume their hit rates carry standard payouts. TD stays More-only under Blaine’s rule despite historical Less results.

For a multi-ticket portfolio, retain the earlier wheel study’s exposure principle: no universal leg, track player/game overlap across tickets, and compare equal total stakes using actual joint maker pricing. One leg per game within each ticket does not diversify the same game repeated across every ticket. No simulated wheel win rate or guessed product-of-asks return is presented as realized profit.

## November 4 recovery and verification

The existing read-only daily builder exported **140 frozen forecasts: 100 NBA and 40 NHL**. The general daily-top50, NFL and CFB snapshots were missing. No old slate was substituted. These are ranked research forecasts, including rows that fail value or availability rules, with no refreshed quotes/injuries. [Recovered list](research/catchup_recovery_2026_11_03/nov4_daily_top_bets.md), [full JSON](research/catchup_recovery_2026_11_03/nov4_daily_top_bets.json). This completes the manual list recovery; the external Grok scheduling/usage failure itself was not reconfigured.

**85 targeted tests passed**, covering CFB outcomes, missing/DNP evidence, integer pushes, chronological features, calibration scope/version, priors and combo caps; existing grading, prior, selector, settlement and daily-report tests also pass. Protocols, source receipts, exact rows and output checks accompany the results.

All task grades and snapshots are new files. The previous root report is preserved beside the recovery artifacts. Existing real-bet and slip-manifest hashes match the initial snapshot. Some frozen-list renders changed concurrently in the running environment; this task did not write, restore or stage them, and the protection audit records those changes. No file was deleted, no bet/RFQ/order was submitted, and no command restarted :8787 or the recorder. Only this task’s code, report and evidence are committed locally; nothing is pushed.


---

## November 4 large-parlay strategy study

The dated strategy report follows. The earlier catch-up report above is preserved in full.

# Large Kalshi parlays: what the evidence supports

November 4, 2026. Outcomes stop at November 3; November 4 games remain future/pending. **No strategy is promoted to production. The research allocation for tonight is $0.** This study found a promising historical live-rebound slice and genuinely high historical NFL score-tail hit rates. It did not establish a profitable 30–50x or 300–1500x portfolio at executable prices.

## Ranked recommendations

1. **Fix confidence before adding legs.** In the later-date app-pick sample, raw model probabilities of at least 92% won 73/83, or 88.0%; the ordinary Wilson lower bound is only 79.2%. Calling these near-locks compounds the model's error. The new offline classifier recalibrates our own probabilities and abstains when its independent calibration cell cannot support the claimed floor. It certifies no current pregame type.
2. **Put the next price-validation effort into live NBA rebounds.** The previously fixed rule won 160/165 test games, with a 93.1% Wilson lower bound. It supports a narrow historical 92% claim; it does not support a 95–97% claim or a current-price profit claim. Keep it paper-only until the separate validation-size and synchronized quote gates pass.
3. **Use overlap as loss coverage, with an explicit payout gate.** A 12-ticket wheel with at most four uses of a leg leaves at least eight tickets after one leg fails and four after two fail. The historical wheels still lost money under conservative settlement treatment. All later-date third-pool and quarter-pool wheels failed the 30x minimum in the 80%-retention scenario. Do not buy lower payouts just because more tickets cash.
4. **Keep at most one leg from each physical game in a ticket and cap game exposure across the portfolio.** Positive correlation alone does not create value. Our selected same-game history has few independent games and no adequate historical pair-quote panel. No star-points/team-total mispricing is identified. Preserve same-game stacks as a research comparator, not a promoted strategy.
5. **Research NFL alternate game lines next, rather than assuming player props are safest.** Historical home spreads with 23.5 or 27.5 extra points have strong later-season hit rates. These were virtual thresholds around retrospective closing lines, without alternate prices or an independent entry-time forecast. They are a useful model-development lead, not tonight's picks.
6. **Scale from measured edge, not from one large cash.** Cash competes in every growth calculation. The early-data optimizer preferred a tiny-payout two-leg arm; it found no qualifying large-payout solution. Its fitted 5% stake is an overfit research result and is not a staking recommendation.

## Data, timing and honest uncertainty

The audit reads the three databases with SQLite `mode=ro`, `query_only`, and read transactions. Sealed compressed extracts permit offline replay. It uses:

- All 54 archived Kalshi leg packets through November 3: 1,393 appearances; 746 distinct ticker/side selections, or 747 when pregame/live modes are separated. There are 693 binary mode-specific selections, 567 wins, and 54 pending/scalar selections. Repeated ticket appearances are shared exposures.
- The complete reliability inventory: 23,565 source-specific observations, comprising 11,263 forecasts, 11,412 app picks, and 890 frozen-list observations. Those sources overlap and are not added together as independent trials.
- 11,377 earliest own-model, prestart app selections after deduplicating displays and venues. Model-source metadata and live-placement exclusions follow the existing reliability audit. Market-derived probabilities are rejected. Original model versions differ across this history.
- 1,038,274 relevant line snapshots, 16,153 lineup rows, 2,585 news events and 520,294 news-lag records; recorded game lines/finals; and the existing fixed-rule historical live calibration/test outputs.

The main classifier fits event dates through October 27, embargoes October 28, calibrates October 29–30 decisions after 6 AM PT on October 29, and evaluates October 31–November 3 decisions after 6 AM PT on October 31. This prevents a forecast offered before the previous slate finished from borrowing its labels. There are 2,807 fitting rows, 2,284 calibration rows and 4,705 evaluation rows across 69 games and four dates. Market probabilities never enter its features or calibration.

Portfolio strategy and stake-fraction selection use only packets placed before October 31 Pacific. The later window contains 28 packets on four decision dates. October 31 and November 1 share future NFL outcomes, leaving only **three connected outcome clusters** for portfolio uncertainty. Budgets are equal per decision date and divided equally among that date's packets. Pools remain inside their original packet; later quotes or candidates are never pooled backward into earlier decisions.

This is **retrospective chronological evaluation**, not a new blind trial: prior reports already exposed aggregate outcomes, and this archive has been repeatedly researched. The protocol was written before this extraction, then amended to document the timing embargo. Multiple strategy searches, changing models and very few slates limit inference. Wilson bounds on rows containing several players or rungs from one game are optimistic if interpreted as independent-trial guarantees. The live first-per-game rule and NFL one-game trials have cleaner units.

## Which legs are actually near-locks?

| Pregame evidence in the later window | Wins / trials | Hit rate | Wilson 95% lower |
|---|---:|---:|---:|
| App own-model p ≥92%, all sports | 73/83 | 88.0% | 79.2% |
| App own-model p ≥95%, all sports | 37/41 | 90.2% | 77.5% |
| App own-model p ≥97%, all sports | 13/15 | 86.7% | 62.1% |
| Archived NBA 2+ assists, unique selected contracts | 29/31 | 93.5% | 79.3% |
| Archived NBA 2+ rebounds, unique selected contracts | 39/42 | 92.9% | 81.0% |
| Archived NBA 4+ rebounds, unique selected contracts | 27/30 | 90.0% | 74.4% |
| Archived NBA 10+ points, unique selected contracts | 15/19 | 78.9% | 56.7% |

The archived-contract rows are selected-leg diagnostics, not population estimates; their shared games make the uncertainty greater than a naive row count suggests. Two rebounds and two assists are research priorities, but neither clears a 92% lower bound. Naming a player a star or starter does not fix that uncertainty.

Taking only the first raw ≥92% app leg in each game reduces that sample to **20/24**, or 83.3%, with a 64.1% Wilson lower bound. That is a cleaner warning about the effective evidence size than treating 83 rungs as independent games.

As-of lineup joins are also thin: high-probability NBA picks with a confirmed starter record went 4/4 across just two games, with a 51.0% lower bound. Projected starters went 92/104, with an 80.9% lower bound. Projected and confirmed statuses remain distinct. The current data do not justify a universal near-lock category for steady starters, role players, rookies or absence beneficiaries.

For line distance, the study bins the selected threshold relative to the archived own projected mean at ≤35%, 35–50%, 50–70%, 70–100% and above 100%. Most high-probability imported real-bet rows lack that original projection. We do not reconstruct it from their market prices or final stats. No quoted pregame distance/role cell establishes a 92–97% floor. Absolute rung tables and missing-projection counts are retained in the result files.

The new [classifier](research/codex_parlay_strategy_2026-11-04/near_lock.py) uses own-model logit, sport, stat, side and distance to the own projection, then a separate logistic calibration window. A near-lock additionally needs a matching calibration cell with at least 50 distinct player/stat trials, 30 games, two dates, and a Wilson lower bound above its claimed floor. These are minimum research gates, not production certification. Alternate rungs do not create extra trials inside a cell. No calibrated evaluation prediction reaches 92%, and no cell is admitted.

Against the archived raw probabilities, evaluation Brier improves from **0.23848 to 0.23302**, and log loss from **0.67042 to 0.65806**. The equal-date Brier improvement is 0.00519, with a four-date bootstrap interval of 0.00139–0.00906. This is a useful diagnostic improvement against archived raw forecasts; it is not a comparison against every stronger current calibrator, and it does not establish large-parlay ROI. Serving models remain untouched.

### The narrow live rule

The fixed historical rule evaluates only elapsed minutes 12, 24, 30, 36, 40, 44, 46 and 47, taking the first qualifying leg per family per game. Its prop conditions are calibrated p between 92% and 97%, a starter currently on court, fewer than four fouls, at least five prior games, absolute score margin below 15, at least three designated teammates still starting/on court, valid reconstructed lineups, one or two stats still needed, and at least four minutes remaining. Use the existing [PBP evaluator](research/codex_live_2026-11-03/evaluate.py) as the authoritative implementation. This does not validate continuous scanning, bench legs or new rungs.

| Live family | Separate Feb 8–28 validation | Mar–Apr test | Test Wilson lower |
|---|---:|---:|---:|
| Rebounds | 56/56 | 160/165 | **93.1%** |
| Points | 71/75 | 211/229 | 87.9% |
| Assists | 37/43 | 108/116 | 87.0% |
| Team total | 66/72 | 206/219 | 90.1% |
| Game total | 47/49 | 123/130 | 89.3% |
| Winner | 19/20 | 57/61 | 84.3% |
| Threes | 1/2 | 7/8 | 52.9% |

Rebounds clear a 92% Wilson floor in both windows. They still miss the existing minimum of 100 validation games and lack synchronized current-season native-rung quotes. At 160/165 the point estimate is 97.0%, but the justified lower-floor label is 92%, not 97%. Keep every live admission flag off. A near-settled leg can cost nearly $1 and destroy the ticket's value even when it is very likely to win.

### NFL distance experiment: strong hit rates, missing trading evidence

Cushions were selected mechanically on 1999–2018 NFL games to reach the specified training Wilson floor; 2019–21 is separate validation and 2022–26 is the later test. There are 5,316 training games, 821 validation games and 1,232 test games per family. These are **virtual thresholds around documented historical closing spreads/totals**. No alternate price, entry-time quote or quoted Kalshi contract is invented. Home spread uses the stored home-team handicap; positive is points received. Ties lose in this strict-greater diagnostic.

| Virtual rule | Extra cushion | Later test hits | Hit rate | Wilson lower |
|---|---:|---:|---:|---:|
| Home spread + cushion | 19.5 pts | 1,161/1,232 | 94.2% | 92.8% |
| Home spread + cushion | 23.5 pts | 1,203/1,232 | 97.6% | 96.6% |
| Home spread + cushion | 27.5 pts | 1,218/1,232 | 98.9% | 98.1% |
| Over total after lowering threshold | 18.5 pts | 1,159/1,232 | 94.1% | 92.6% |
| Over total after lowering threshold | 21.5 pts | 1,193/1,232 | 96.8% | 95.7% |
| Over total after lowering threshold | 24.5 pts | 1,208/1,232 | 98.1% | 97.1% |
| Under total after raising threshold | 29.5 pts | 1,202/1,232 | 97.6% | 96.5% |

The over-total 18.5-point cushion clears a 92% lower bound in both validation and test. Other displayed high-floor candidates do not all clear their target in validation; for example the 27.5-point spread cushion has only a 96.0% validation lower bound. Do not cherry-pick the stronger final window. Under-tail performance also deteriorates: the training-selected 95% under cushion has only a 93.6% test lower bound.

This establishes that some game-score tails can be very safe across seasons. It does not establish independent model forecasts, an attainable entry anchor, pricing advantage or profit. A close is unavailable before it happens. The next test must use a fixed prestart time, our own score distribution, actual native alternate strikes, price/depth and a later untouched slate. Neither CFB nor CBB has corresponding data in `game_lines.db`. The current observed-pregame NBA/NHL/NFL store contains no ≥92% central-market favorite sample and no selected team-total tail validation. Do not use the larger retrospective inventory to paper over that gap.

## Leg count, payout and bankroll growth

For a counterfactual ticket let A be the product of saved selected-side asks, r the retained fraction of posted payout, q=A/r, and M the all-in payout multiple:

    cost per $1 contract = q + 0.07*q*(1-q)
    M = 1 / cost
    P = product(calibrated leg probabilities), only as an independence scenario
    Kelly = max(0, (P*M - 1)/(M - 1))
    expected log growth = P*log(1 + f*(M-1)) + (1-P)*log(1-f)

Invalid q≥1 is an infeasible quote and holds cash. We do not cap its cost and pretend that a quote existed. New-subset prices use r=.70/.80/.90; .22 is an adverse same-game-stack scenario. The 7% quadratic coefficient is a **sensitivity approximation**; actual fills use recorded total fees. Small-order rounding, available size and historical RFQ availability are not established for subsets. The trader requesting an RFQ is not necessarily the fee-schedule maker. Check the actual role, series schedule and debit. Kalshi documents [live RFQ pricing and scalar settlement](https://help.kalshi.com/en/articles/13823820-combos) and its [fee schedule](https://kalshi.com/fee-schedule); multiplying asks does not produce an executable combination price.

At 95% true probability and a 95-cent ask, with r=.80 and this fee scenario:

| Target all-in payout | Legs required | Independent ticket hit chance | Expected ROI | Kelly |
|---|---:|---:|---:|---:|
| 30x | 72 | 2.49% | −25.1% | 0 |
| 50x | 82 | 1.49% | −25.1% | 0 |
| 300x | 117 | 0.248% | −25.2% | 0 |
| 1,500x | 149 | 0.048% | −25.2% | 0 |

These are mathematical scenarios, not claims that such ticket lengths are supported or quoted. At 95% true probability **priced at 90 cents**, 36 legs would pay about 33.25x and hit 15.8%; 57 legs would pay 303.37x and hit 5.37%. That would be an edge if the true probabilities and prices were established. Our current tail evidence does not establish them. High accuracy alone cannot replace the gap between probability and all-in price.

Forty independent 95% legs win only 12.85% of the time and have two expected misses. Forty 85% legs win about 0.15% of the time. Near misses are consistent with ordinary compounding; they do not prove positive value. A 40-leg ticket winning 90% of the time would require roughly 99.737% per-leg probability under independence.

The policy search tests 270 combinations of leg count, probability floor, ticket structure and game-cap treatment. Probabilities receive a prior-only sport/mode residual correction; only settlements before the packet's Pacific decision date can update it. Model-less November 3 legs are excluded from this selection search. Counts are 2/4/6/8/12/16/20/30/40; floors are .85/.90/.92/.95/.97; structures are one ticket, three disjoint tickets and a 12-ticket wheel. Single-game and stacked pricing are tested separately.

These search floors apply to an experimental bias correction, not the new evidence-certified near-lock gate. Requiring the latter makes every current pregame arm abstain. The grid is a diagnostic of leg count and pricing, not an alternative certification of its input probabilities.

The early-window optimizer chose **two legs, adjusted p≥85%, one game per leg**, at about **1.22x** in the later window. It activated on 17/28 packets and held cash on the rest. Later equal-slate ROI is +10.5%, with a connected-cluster interval of **0.0% to +20.9%**; its early-fitted 5% allocation grows modeled wealth 2.12% over the four later decision dates. The interval includes zero. Three clusters, modeled prices and unmeasured model uncertainty do not establish a population edge, and the arm misses the payout goal. It is not promoted. No active probability-gated arm even averages a 30x minimum-ticket multiple in that window. There is no identified long-run Kelly optimum for the desired large-parlay strategy.

## Does Blaine's overlapping portfolio work?

The wheel construction randomizes among the least-loaded ticket slots using a fixed outcome-blind seed. Every leg has exactly three or four appearances, and ticket lengths differ by at most one. Tests verify distinct membership in representative larger pools. Small pools can repeat membership or contain empty slots; replay retains that exposure and treats an empty slot as cash. Future proposals must reject duplicate or empty tickets. It is a balanced heuristic, not a proof of the globally optimal covering design. Stakes are equal, with the same total packet budget for every arm.

| Later-date construction, r=.80 | Packets with a confirmed cash / 28 | Oct 31–Nov 2 ROI, all outcomes settled | Oct 31–Nov 3 ROI, lower to upper |
|---|---:|---:|---:|
| One original ticket | 0 | −100.0% | −100.0% |
| Three disjoint tickets | 12 | **−6.6%** | −29.9% to +40.3% |
| Twelve-ticket wheel, four uses/leg | 15 | −18.4% | −38.8% to +43.6% |
| Twelve-ticket wheel, three uses/leg | 22 | −21.7% | −40.7% to +13.2% |
| Every leave-one-out ticket | 6 | −47.0% | −60.2% to +133.3% |

The fully settled comparison has 24 packets. November 3 adds future November 4 legs; those legs remain in every counterfactual. Lower bounds treat unresolved legs as losses; upper bounds treat them as wins. These are settlement bounds, not confidence intervals. The observed lost parent combos are already final losses, regardless of future component results. No pending leg is removed to create a winner.

The four-use wheel's fully settled lower-return bootstrap interval is **−37.6% to +19.9%**, based on only two connected clusters. Raising its assumed retention to 90% still leaves the broader later-window lower-bound ROI at −31.3%; at 70% it is −46.3%, and at 22% it is −59.9%. Sparse optimistic upper outcomes do not establish profitability.

**The payout constraint is binding.** At 80% retention, none of the later third-pool or quarter-pool wheel tickets qualifies for even 30x. Applying the 30x floor holds those allocations in cash: zero active packets, zero trading return. This is infeasibility, not a winning strategy. Leave-one-out designs retain larger payouts but cash only when the pool has at most one failure; two misses destroy every ticket. Their ≥30x later replay has −40.9% lower-bound ROI and wide unresolved upper bounds.

For 12 tickets of k legs, allowing at most four uses of a leg needs at least **3k distinct legs**. Requiring one game per ticket and at most one-third portfolio stake exposed to any physical game needs at least **3k distinct games**. For 20-leg tickets that means 60 independent game opportunities. A 16-game slate cannot supply that breadth merely by adding player names from the same games. The three-use wheel needs at least 4k opportunities and guarantees 9/6/3 survivors after any 1/2/3 leg failures. These guarantees concern surviving tickets, not net portfolio profit. With equal stakes, one winner must pay more than 12x all-in to recover the whole 12-ticket budget; several tiny wins may still lose money.

Recorded actual fills are separate from these counterfactuals: 53 matched fills have **$142.2107 outlay and $35.1590 proceeds, −75.3% stake-weighted ROI**. Two older live stakes were recorded only as rounded amounts, so the total inherits that precision. The eight-date equal-slate return is −90.0%; sizing and denominators differ. Every one of the 28 later-date original fills lost. The earlier scalar combo's fractional payout is retained. The one unmatched/unverified packet stays in the mechanical replay but is absent from this dollar-fill total.

Original pools already contain same-game stacks and selected opportunities; wheel replays do not create a broader original candidate universe. Tiny divisible research allocations, subset RFQ availability, contract increments and quote latency remain unverified. The prospective comparator should be three disjoint tickets versus a balanced 12-ticket wheel versus a giant control versus cash, with identical all-in budgets and the requested payout floors. The current evidence favors neither wheel profits nor increased stakes.

## Same-game correlation and maker pricing

The pair audit excludes repeated rungs of the same player/stat and exact duplicate selections. It retains selected-contract game clusters, rather than pretending thousands of pair combinations are independent. Pregame NBA points/rebounds has 89 pairs but only ten games; its game-cluster residual covariance interval crosses zero. Points/spread has only three games. There is no adequate own-model star-points/team-total pair sample, and no historical exact pair RFQ panel to establish a mispriced joint tail. Overconfident marginal models can also masquerade as correlation.

The correct trade test is **joint probability above total contract cost**, not simply positive correlation. For forty 95%-probability legs also priced at 95 cents, independence gives 12.85%. At .22 payout retention, the scenario cost including fees is about 60.1 cents: the joint chance would need to exceed 60.1%, roughly 4.7 times the independent estimate. Positive dependence of unspecified strength does not clear that hurdle. Conversely, a specific well-calibrated joint model and an exact quote could establish value; nothing in this study rules it out mathematically.

Recorded fill-to-snapshot retention is not a universal maker tax. Across the three historical one-leg-per-game records with sufficient fields, the median is 93.6%; among 36 records with at least four legs in one game, it is 60.4%, with a very wide 33.7–88.7% interquartile range. Snapshot and RFQ clocks differ, and some ratios exceed 100%. These tiny/confounded groups do not prove stacking caused the discount. Use .70–.90 and .22 as explicit sensitivities, and require exact quote evidence for an actual decision. Scalar/DNP components are not binary wins or automatic refunds; combo value follows the product of component settlement values under Kalshi's documented rules.

## Entry timing, scratches, movement and quote shopping

The tested timing groups are descriptive, not causal: NBA picks within 30 minutes hit 75/108, versus 1,404/2,313 more than two hours out. They differ in games, markets and probability mix; neither approaches a near-lock claim. Replacing early legs with late legs after seeing results would be hindsight.

For 280 later-window selections with matching source/side/player/market/strike and usable timestamps, raw selected-side implied-price movement averages **+0.022 percentage points** by date, with a three-date interval of **−0.039 to +0.056 pp**. Vig is not removed. This neither proves a timing advantage nor substitutes for exact Kalshi combo CLV.

The news store has 49,553 rows with a detected move and a median reported lag of about 14.3 minutes. Rows repeat across books/monitoring times, non-moves are censored, and the detector does not establish fills after a scratch. No late-scratch or teammate-absence betting edge is promoted. Confirmed participation, restrictions and the distinction between projected/confirmed lineups are necessary data checks; their incremental ROI is unmeasured.

The quote audit finds 99 historical RFQs in saved logs, but only one RFQ with an explicit multiple-quote panel. Most logs retain the selected/best quote or acceptance attempt. An attempt is not a fill. We cannot estimate the gain from shopping all makers, or from waiting longer, from winner-selected quotes. Future authorized quoting studies should preserve all received quotes, their times, complete leg sets, depth, rejects, nonresponses and actual fees, then compare a fixed first-quote policy with fixed short quote windows. This task sent no RFQ.

## Exact rules for tonight and subsequent builds

These rules are saved in [build_policy.json](research/codex_parlay_strategy_2026-11-04/build_policy.json). They change this research proposal only; no serving builder, model or existing ticket is modified.

1. **Tonight: no new promoted strategy and $0 research stake.** Preserve existing tickets and pending outcomes. Emit “no qualifying build” when the evidence or payout rules fail. Current pregame certified-type allowlist is empty. Do not relabel an existing low-payout ticket SAFE or add weaker legs to reach a requested multiple.
2. **Probability gate:** use only our own predecision forecast, its sport/stat/side/rung-specific OOS calibration and its uncertainty. Never copy asks into p, substitute a market fallback, or convert an arbitrary 5pp haircut into a confidence bound. Paper core legs need calibrated p≥.92 and a matching near-lock Wilson lower≥.92. The separate large-payout exploratory arm has a hard calibrated .85 floor. Both remain research-only; raw p≥.85 alone is insufficient. The existing CBB/CFB market-derived November 3 pools cannot qualify.
3. **Participation gate:** verify player team, actual game/start, native threshold and selected side. Preserve projected versus confirmed lineups, recent role/minutes/TOI evidence, participation conditions and scalar rules. Reject unresolved injury/minutes restrictions, unverified role changes or a newcomer without a usable prior. A model/market disagreement over 15 percentage points triggers exclusion and investigation; the market may veto, never supply model p. Live rebounds may enter the fixed historical paper replay only under the precise state rule above. No live-production admission is enabled.
4. **Construction gate:** paper controls are one giant ticket, three disjoint tickets, the 12-ticket/four-use balanced wheel and cash. Every future candidate ticket gets at most one leg per physical game, including props plus game lines together. Cap each leg/player/game at one-third of total portfolio stake; never impose only a player-name cap. For a chosen k require ≥3k distinct eligible games; otherwise abstain. A three-use wheel is an additional concentration stress test, requiring ≥4k games. Test all budgets and stakes after contract/fee rounding.
5. **Payout/value gate:** user-requested core payout is 30–50x+, and the exploratory longshot arm is 300–1500x. Evaluate **actual payout divided by all-in outlay**, not a product-of-ask headline. This request's core target supersedes the older coaching note's ≥250x-only preference for this study. Without an exact valid quote, label the result a scenario and keep its real allocation zero. Retain rejected/unfilled opportunities in the denominator. Require a conservative joint probability above all-in cost and positive adverse-case expected log growth; a positive marginal model score is insufficient.
6. **Staking after a future genuine promotion:** optimize all tickets jointly with shared outcome draws and cash. Use at most quarter-Kelly and cap total slate outlay at 1% of bankroll, with tighter risk caps if parameter uncertainty demands it. This is a proposed ceiling, not a measured optimum. Never add independent ticket Kelly fractions for overlapping tickets. An adverse-case loss, unvalidated joint tail or failed quote gate means zero allocation. A large one-off hit does not trigger scaling.

For a future promotion, freeze code, model parameters, exact candidate universe, rejection reasons and decision times before outcomes. Obtain at least 100 independent validation games for each promoted near-lock cell and at least 30 independent slates for initial quote/execution review; those minima do not guarantee adequate statistical power. Require its Wilson lower above the claimed floor, positive exact-fee ROI lower bound by event-connected slate, positive synchronized exact-line CLV, calibrated selected thresholds, and improvement against the current incumbent. Then confirm prospectively. Multiplicity and shared game/season shocks must remain in the uncertainty estimate. No candidate here passes that complete set of gates.

An exceptional test to run first is **same underlying opportunities, fixed decision times**: freeze the live-rebound rule and NFL score-tail challenger, compare native-rung prices at T−30/T−10 or the original fixed live clocks, and compare the three-disjoint and wheel allocations at the same all-in payout floor. Preserve all unavailable quotes and scratches. This distinguishes a priceable model edge from a compelling retrospective hit rate. It requires future observations; none are represented as already completed.

## Files, reproduction and protection

The principal artifacts are [classifier results](research/codex_parlay_strategy_2026-11-04/classifier_results.json), [live results](research/codex_parlay_strategy_2026-11-04/live_results.json), [NFL distances](research/codex_parlay_strategy_2026-11-04/nfl_distance_results.json), [portfolio results](research/codex_parlay_strategy_2026-11-04/backtest_results.json), [correlation](research/codex_parlay_strategy_2026-11-04/correlation_results.json), [timing/news](research/codex_parlay_strategy_2026-11-04/creative_results.json), [quote evidence](research/codex_parlay_strategy_2026-11-04/quote_audit.json), [all-source reliability](research/codex_parlay_strategy_2026-11-04/all_source_reliability.json), and [source manifest](research/codex_parlay_strategy_2026-11-04/source_manifest.json). Full packet-level grid returns and mechanical replays are in `backtest_packets.json.gz`; the fitted classifier coefficients and calibration cells are in `classifier_artifact.json`. The original large raw news export remains locally intact; replay uses the smaller payload-free `news_features.json.gz` extract.

Offline reproduction from the sealed extracts:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_parlay_strategy_2026-11-04/study.py
OPENBLAS_NUM_THREADS=1 python3 research/codex_parlay_strategy_2026-11-04/extra_checks.py
OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/codex_parlay_strategy_2026-11-04 -p 'test_strategy.py' -v
```

`--extract` is for a fresh study folder: extraction refuses to overwrite sealed inputs. `extra_checks.py` replays the sealed NFL rows and reads existing local quote logs; their hashes are recorded. It does not query the exchange.

The [candidate classifier CLI](research/codex_parlay_strategy_2026-11-04/classify_candidates.py) accepts only explicit model-source probability and timestamp provenance, refuses existing output names, and writes only in this research folder. The included historical input/output is a smoke test, not tonight's candidate list. For example, with a new output name:

```bash
OPENBLAS_NUM_THREADS=1 python3 research/codex_parlay_strategy_2026-11-04/classify_candidates.py \
  --input research/codex_parlay_strategy_2026-11-04/historical_classifier_input.json \
  --output research/codex_parlay_strategy_2026-11-04/historical_classifier_review_002.json \
  --as-of 2026-11-04T00:15:00Z
```

Ten focused tests cover distinct wheel membership and every three-failure combination in representative pools, equal exposure, payout-retention direction, fees, unresolved outcomes, missing-model rejection, prior-only settlement cutoff, DST, no-edge Kelly, slate aggregation and infeasible quote abstention. The CLI smoke test admits zero real candidates. Validation is completed before the local commit.

No bet, RFQ, push, deletion or service/recorder restart was performed. No frozen list or real-bet source was edited. The final protected-source audit detects 13 concurrent list-file changes, enumerated in the validation artifact; they are external to this task, left untouched and excluded from its commit. No original protected file is missing. The existing root report is retained in full, with this study added as an appendix.

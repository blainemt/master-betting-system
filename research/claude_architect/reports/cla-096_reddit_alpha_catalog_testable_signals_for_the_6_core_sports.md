# CLA-096: Reddit Alpha Catalog: Testable Signals for the 6 Core Sports

**Author:** Claude (Chief Quant & Pre-Live Auditor) · **Date:** 2026-12-26 · **Status:** research / spec / prototype only. No bets, RFQs, production edits, database access, commits or web requests.

**Second pass (from 22:26 PST).** The first draft of this report was written earlier the same evening. This version re-ran and re-checked it, added two robustness tests (NFL wind, the NBA YES-floor cell) and two new tests (sections 2.8 and 2.9), and corrected twelve statements. Section 12 lists every check and its result.

## Executive summary

1. The harvest (5,102 threads, 400 subreddits) holds about 40 claims that touch NBA, NFL, NHL, NCAAB, NCAAF or MLB. I turned them into 37 candidate signals, tested nine groups of them with data on disk, and ranked the top 15 (section 4).
2. **Most of the catalog's headline ideas are nulls.** Referee and crew tendencies fail in every sport tested: an NFL referee's season mean against the closing total has a year-over-year correlation of −0.11 (345 referee-season pairs), and the Reddit NBA crew-chief claim (+10.9 / −10.0 points against the total) is the spread that shuffled labels produce (observed extremes +8.2 / −11.4, shuffled +9.8 / −10.0).
3. **One signal survives with size: wind in NFL games.** With observed wind of 10 mph or more outdoors, NO Over (close + 17.5) hit 93.1% against 88.7% in calm or indoor games (692 against 2,281 walk-forward games, 2014–2025; 10 of 12 seasons). The gap is 4.4 points with a week-clustered z of 3.4, and 4.1 to 4.3 points after controlling for the closing total, cold, and outdoor-only comparison. Floors in wind of 15+ run 2.7 to 3.8 points low, which is not significant on its own (z −1.3 to −1.5). The production NFL booster only logs weather (`research/live_snipe/tail_total_boosters.py:1029-1030`).
4. **The Reddit "which prop type hits most" claims do not survive executable prices.** On 25,712 tracked Kalshi legs no sport-family-side cell beats its ask by more than about one standard error. One cell runs low: NBA YES floors on points and assists asked at 0.90–0.96 hit 88.1% against a 92.1% ask (336 legs, 102 games). It is not a wide-quote effect, but it is z −3.2 clustered by date and only −1.9 clustered by game, so it is a shadow demotion, not a rule.
5. The strongest thing the catalog offers is agreement from independent builders that models lose to the closing price (six separate negative results). That supports using `min(cal_p, mid)`, rank 1 here because it removes a measured 12-point error on NCAAB legs where the model sits 5+ points above the mid (83% hit against 95% claimed, n = 1,191).
6. **The MLB plate-umpire claim, the catalog's top item, is now tested at box-score level** (6,878 games, 2024–2026, walk-forward, shuffled-umpire control). An umpire's earlier strikeout tendency predicts walks (z 4.1) and runs against the closing total (−0.39 runs per unit, z −2.5, placebo p 0.007). On legs it is worth about 1 point on strikeout floors and 1.8 on NO Over close+6.5 between extreme umpire thirds (no contrast above z 2), nothing on strikeout ceilings, and the strikeout slope was zero in 2026. It stays a small shadow number, never a selector.
7. **NHL role change is half-tested and half-null.** A 2-minute jump in ice time adds nothing beyond the production model (+0.4 points, SE 2.1, 10,550 player-games). On NO points legs asked at 0.85+ for those skaters the hit rate was 81.8% against an 89.8% ask, but on 55 legs. The power-play half of the claim cannot be tested: no per-skater power-play time is on disk.
8. Two referee vetoes of the Reddit kind are already live in the tail-total booster (NHL high-penalty crew, NBA crew pace), and neither is supported by this repo's own tests. That is an audit finding, not a new signal (section 2.2).
9. Catcher framing and bullpen fatigue remain untested (no pitch-level or reliever data on disk); arithmetic puts each under half a point on a tail leg. Coverage is uneven: almost nothing usable for NCAAF (r/CFB: 78 threads, none high-signal) and little for NHL.
10. Nothing here is ready for live use. Every item ships as a shadow field with $0 at risk, the schema in section 6 and the promotion rule in section 7.

---

## 0. Scope, method and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Soccer, tennis and UFC threads in the catalog (rows 5–8 and 32 of `catalog_notes.md` §2, among others) were excluded and none of their numbers is used.

**Inputs read.** `research/discovery/reddit_alpha/catalog.md` (796 lines), `catalog_notes.md` (92 lines), `links_index.json` (2,083 links), `README.md`, and the thread text and captured comments in `posts.jsonl`. No web request was made, so every thread claim rests on the harvested text.

**Tags.** [M] measured in this run from files on the box. [R] taken from an earlier report or artifact in this repo. [C] a claim made in a Reddit thread, not verified. [D] arithmetic on other numbers. [H] my judgment. [U] not verified.

**Tests run.** Python was available in this session, and so was pyarrow, which made the MLB parquet extracts under `research/freebuff_runs/fbq529_work/` readable for the first time in this series of briefs. Scripts and raw outputs are in `research/claude_architect/reports/CLA-096_scripts/` (section 11). Every feature in the tests uses only games dated before the scored game, and splits are chronological.

**Standing rules carried through.** Protected Picks stays enabled on every Kalshi parlay and *PROT stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player; never drop to a tighter rung. Hit probability and calibration rank above quote EV. No stake changes are proposed: every item is shadow-only, with $0 at risk.

---

## 1. What the harvest contains

| Fact | Value | Tag |
|---|---|---|
| Threads scored / subreddits | 5,102 / 400 | [M] |
| Sport tags | MLB 1,007 · NBA 938 · NFL 304 · NHL 179 · NCAAB 107 · NCAAF 78 · betting 632 · prediction markets 575 | [M] |
| Excluded by rule | soccer 82 · tennis 82 · MMA 85 | [M] |
| High-signal threads (score ≥ 12) | r/Sabermetrics 123 · r/algobetting 76 · r/NBAanalytics 72 · r/NFLstatheads 16 · r/CollegeBasketball 2 · r/CFB 0 · r/HockeyAnalytics 0 | [M, `catalog.md:102-136`] |
| Threads with comments captured | r/Sabermetrics 23 · r/algobetting 18 · r/NBAanalytics 12 · NFL 1 · NHL 0 · college 0 | [M, same table] |

Three things follow.

- **The catalog is an MLB and NBA catalog.** NCAAF has no thread with a testable claim. NHL has one role-usage thread and one execution thread. Section 3 says so per sport instead of padding.
- **Most "profitable model" posts are self-reported, and the best-scored one was shown in its own comments to leak.** The top thread (1r21vru, 59.0% on NFL totals over 290 picks) had ranking leakage and hindsight bin selection, which the author accepted [C].
- **The negative results are the most reliable content.** About 1,000 model configurations across 34 markets failed out of sample, including all ten MLB prop markets against FanDuel closes; strikeouts were best at −2.55% ROI over 1,168 holdout picks (1upss5h) [C]. Six walk-forward NBA/NCAAB models stayed at weight zero behind a 300-bet gate (1ymk169) [C]. Kalshi college underdog, thin-market and first-quarter-line ideas all died at the ask plus fee (1ylswcs) [C].

**Disposition of the 35 curated rows** (`catalog_notes.md:56-90`):

| Rows | Disposition |
|---|---|
| 1, 2, 18, 20–23, 25 | MLB signals R-01 to R-09 |
| 3, 9, 26, 27 | NBA signals R-10 to R-20 |
| 4, 29, 30 | NFL signals R-21 to R-28 |
| 28 | NCAAB R-35 |
| 10, 11, 12, 13, 14, 33, 34 | Method and price-anchor evidence (M-1 to M-6) |
| 15, 16, 17 | Kalshi execution; not a hit-probability signal (M-4) |
| 19, 24, 31, 35 | Data tooling; no signal |
| 5, 6, 7, 8, 32 | Soccer and tennis; excluded by rule |

---

## 2. Tests run for this brief

### 2.1 NFL referee total tendency: no signal [M]

Source: `data/raw/nfl_games.csv` (7,504 games with a closing total, 1999 to 2026). Residual = final total − closing total (SD 13.23 since 2010). Index = sum of the referee's residuals over the prior three seasons plus season to date, divided by (games + 60). Script `bt_nfl.py`.

| Check | Result |
|---|---|
| Residual on the as-of index, 2010–2026, referee with 30+ prior games (n = 3,784; 342 season-week clusters) | slope −0.32, SE 0.27, z −1.19, correlation −0.020 |
| Same by era | 2010–15: −0.56 (z −1.4) · 2016–20: +0.56 (z 1.1) · 2021–26: −1.18 (z −2.2). The sign flips |
| Year-over-year correlation of a referee's season mean residual (345 pairs, 10+ games each season) | **−0.11** |
| SD of referee-season means against what noise alone gives | 3.34 against 3.31 |
| Extreme referee-seasons next year | bottom tenth −5.08 → +1.46 · top tenth +6.90 → −0.16 |
| Walk-forward NO Over (close + 10.5) by index third, test seasons 2012–2026 (n = 3,280) | 77.4% / 77.1% / 78.0% · Brier 0.17449 with the base rate, 0.17488 with index cells (worse) |
| NO Over (close + 17.5) by index third, pooled 2012+ (n = 3,112) | 89.8% / 88.7% / 90.0% |

A referee's record against the total is noise. A "crew O/U record" table has no place in an NFL leg filter.

### 2.2 NBA crew-chief over/under tendency: the Reddit numbers are what noise produces [M]

Claim (1ruguog): in 2025-26, Ed Malloy's games averaged 10.9 points above the posted total and Mark Lindsay's 10.0 below, minimum 10 games [C]. Test on 2026-27: 344 games through Dec 25, officials from ESPN summaries (`CLA-067_scripts/pg.jsonl`), DraftKings close from `CLA-078_scripts/nba_2027_ou.jsonl`. I took the first-listed official as crew chief [U]. Script `bt_nba_ref.py`.

| Check | Result |
|---|---|
| Game residual against the close | mean −0.19, SD 17.44 |
| Crew chiefs with 8+ games | 22 (mean 12.1 games each) |
| SD of crew-chief mean residuals | 5.33 observed · 5.08 when residuals are shuffled across games (4,000 shuffles; one-sided p = 0.37) |
| Largest and smallest crew-chief mean | +8.2 / −11.4 observed · +9.8 / −10.0 expected under shuffling |
| The two named officials in 2026-27 | Malloy: 15 games as chief, mean +1.7 · Lindsay: 10 games as chief, mean +1.6 |
| As-of shrunk index (K = 30) against tonight's residual (n = 163) | slope 1.18, SE 0.96, correlation 0.10 |
| Odd/even split-half correlation (22 chiefs) · first half against second half (19 chiefs) | 0.44 · 0.36, same sign in 58% |

With about 12 games per official and a game SD of 17 points, the luckiest and unluckiest official land near ±10 by chance. Both named officials returned to about zero. The split-half figure (0.44 on 22 officials, 95% interval roughly 0.02 to 0.73) is the one mildly positive number; it does not agree with the spread test, and I read it as small-sample noise until a full season says otherwise.

The repo's larger test agrees [R, `research/context/ref_history/nba_ref_results.json`]: trained on 2,334 games and held out on 1,225, the crew whistle index has a holdout correlation of 0.054, the crew pace index has a training slope of 0.13 with SE 0.43, and on 6,543 holdout points contracts the log-loss gain is 0.00011 per row with a 95% interval that includes zero. CLA-022 concluded "do not add a crew alpha feature".

**Audit finding.** Two vetoes of this kind are live in the booster code:

- `check_nhl_referees` (`research/live_snipe/tail_total_boosters.py:899-935`) vetoes a high-penalty crew and, with `strict=True`, fails closed when crew data is missing (`:911-912`). CLA-084 measured NO Over 9.5 at 92.6% / 93.1% / 92.7% by crew third on 3,042 games and called the crew filter "not supported" [R].
- The NBA crew pace veto (`:52`, `:1021-1022`) fires at `pace_z ≥ 1.0`, on an index whose measured relation to pace is zero [R].

Neither raises hit probability by measurement; both remove eligible legs. I recommend the owner move both to log-only after the pre-registered check in section 7. I changed nothing.

### 2.3 NFL wind: ceilings gain, floors lose [M]

The catalog's wind threads are about MLB (1u45t5a: wind direction matters more than speed; 1yf7jy5 comment: the market mis-weights wind) [C]. The mechanism carries to NFL, where the data is on disk. Wind is the **observed** game-time value in nflverse, not a forecast, so these are upper bounds. Script `bt_nfl2.py`.

Regular season, 2018–2025:

| Cell | Games | Mean residual | NO Over close+10.5 | +14.5 | +17.5 | NO Under close−10.5 | −14.5 |
|---|---|---|---|---|---|---|---|
| Indoor | 640 | +1.83 | 75.6% | 83.9% | 87.7% | 82.7% | 90.0% |
| Outdoor, wind under 10 | 871 | +0.97 | 75.7% | 83.4% | 88.8% | 79.3% | 88.6% |
| Outdoor, wind 10–14 | 299 | −1.31 | 82.3% | 90.3% | 94.0% | 78.3% | 88.6% |
| Outdoor, wind 15+ | 153 | −1.73 | 86.3% | 88.9% | 91.5% | 74.5% | 83.7% |
| Outdoor, wind missing | 164 | −0.97 | 81.7% | 88.4% | 90.9% | 79.3% | 87.2% |

The 2010–2017 cells point the same way with a smaller gap (+17.5: 90.9% and 92.9% in the two windy cells against 88.0% outdoor calm and 89.1% indoor).

Walk-forward, test seasons 2014–2025 (3,151 games; cell rates from earlier seasons only, shrunk toward the base rate with 200 pseudo-games):

| Rung | Windy 10+ (n = 692): hit | Calm or indoor (n = 2,281): hit | Base-rate prediction | Brier, base → wind cells | Seasons improved |
|---|---|---|---|---|---|
| NO Over close+10.5 | 82.8% | 76.2% | 76.9% | 0.17206 → 0.17196 | 5 of 12 |
| NO Over close+14.5 | 89.9% | 84.2% | 84.8% | 0.12277 → 0.12260 | 8 of 12 |
| NO Over close+17.5 | **93.1%** | **88.7%** | 88.7% | 0.09239 → 0.09231 | 7 of 12 |

- The windy group beat the base rate at +17.5 in 10 of 12 seasons (2020 and 2025 were the exceptions, at 87.9% and 87.8%).
- The gap at +17.5 is 4.4 points. Its binomial SE is 1.2; clustered by season-week (209 clusters) it is 1.3, so z = 3.4. Second-pass checks on the same 2,973 games with wind known or a roof (script `bt_nfl3.py`), each cell the windy-minus-comparison gap in points with (SE; z):

| Check | close+10.5 | close+14.5 | close+17.5 |
|---|---|---|---|
| Windy minus calm-or-indoor, week-clustered | +6.6 (1.7; 3.9) | +5.7 (1.5; 3.9) | +4.4 (1.3; 3.4) |
| Same, controlling for the closing total | +6.3 (1.7; 3.6) | +5.4 (1.5; 3.6) | +4.3 (1.3; 3.3) |
| Against outdoor calm only, controlling for the close | +6.8 (2.0; 3.5) | +5.8 (1.7; 3.4) | +4.2 (1.4; 3.0) |
| Outdoor games with a temperature (n = 2,091), controlling for the close and for 32°F or colder | +6.8 (2.0; 3.4) | +5.7 (1.7; 3.4) | +4.1 (1.4; 3.0) |
| Wind labels shuffled within season 4,000 times, one-sided p | not run | 0.0002 | 0.002 |

- So the result is not a by-product of lower closing totals, of domes, or of cold.
- By closing-total band at +17.5 the windy group is ahead in all four bands, but most of the gap sits in one: under 41.5, 90.9% (n = 154) against 87.8% outdoor calm; 41.5–44.5, 97.4% (n = 233) against 88.6%; 45–48, 91.6% (n = 191) against 90.1%; 48.5 and over, 89.5% (n = 114) against 88.1%. A rule tuned to one band would be hindsight, so the flag stays band-free.
- **Floors are weaker than the 2018–2025 table suggests.** Over 2010–2025, NO Under (close − 10.5) hit 3.8 points less in wind of 15+ than in outdoor calm (336 against 1,849 games; week-clustered SE 2.6, z −1.5), and NO Under (close − 14.5) hit 2.7 points less (SE 2.1, z −1.3). The 2010–2017 gaps were 3.0 and 0.7 points. The direction is steady; the size is not established by this file. CLA-086 set the floor block from its own offsets [R].
- **Slate clustering.** Games with wind of 10+ fell in 193 of the 209 season-weeks, and 135 weeks had three or more [M]. For wind of 15+ over all seasons, CLA-086 counted 684 games in 333 weeks, 95 of them with three or more [R, `cla-086_…boosters.md:365`].
- The Brier gain is small because the cells were shrunk hard and windy games are 22% of the sample. The calibration gap is the useful number: the shrunk cell predicted 89.7% and the windy games hit 93.1%.
- CLA-086 already found the 15+ effect and set "floor block enforced; ceilings preference only" [R]. This run adds that the ceiling gain starts at 10 mph and that it holds season by season.
- **Data gap.** nflverse wind is blank for 91 of 187 outdoor regular-season games in 2022, 41 of 191 in 2023 and 117 of 161 in 2026 [M]. A live rule needs a forecast feed captured before kickoff. CLA-026 found a 15+ forecast fires on about 4% of outdoor games against 11% observed [R], so the live flag will be rarer than these tables suggest.

### 2.4 NFL overtime rule, early season, rest: nulls [M]

| Reddit idea | Test | Result |
|---|---|---|
| Overtime under the both-teams-possess rule changes outcomes (1qj8l2c) | Overtime games by era, regular season | Share 6.5% (2012–16), 5.5% (2017–24), 5.8% (2025–26). Mean residual in overtime games +5.5 / +7.0 / +7.5. P(final > close + 10.5) in overtime games 31% / 34% / 34% (n = 83 / 117 / 29). No visible change, on 29 games |
| Overtime is a close-spread risk | Share of overtime when the spread is 3 or less | 6.4% / 5.1% / 5.5%, no higher than overall. An NFL "overtime trap" veto on the spread has no support |
| Models do better early in the season, so the market is weaker then (1r21vru) | Closing-total error by week, 2010+ | MAE 10.45 (weeks 1–3, n = 815), 10.30 (weeks 4–9), 10.54 (weeks 10–18). The close is equally accurate. The thread's early-season edge is better explained by its leak |
| Rest matters | Post-bye (n = 504) and short week (n = 259) against standard rest (n = 3,088) | NO Over close+10.5: 80.4% (SE 1.8) and 76.8% (SE 2.6) against 77.5%. Mean residual −0.02 and +0.27 against +0.59. Nothing clears two standard errors |

### 2.5 NBA rest and back-to-backs: no per-minute effect, no leg effect [M]

Claim (1rsftm6, pysl3f, and a reviewer in the comments): days of rest no longer carries signal [C]. Test: 2,050 player-games of 2026-27 (baseline 20+ minutes, 10+ earlier games, played, did not miss the previous team game) from `CLA-058_scripts/pg2.jsonl`; standard errors clustered by slate date. Script `bt_nba_rest_panel.py`.

| Measure | Back-to-back (n = 308, 15 dates) minus 1–3 days rest (n = 1,300, 27 dates) | z |
|---|---|---|
| Points per minute, ratio to own baseline | +0.008 | 0.4 |
| Minutes against own 10-game baseline | +1.07 | 2.1 |
| Points against own 20-game mean | +0.53 | 1.6 |
| Rebounds against own 20-game mean | +0.31 | 2.3 |
| Points floor rung (own 10th percentile) hit | 91.9% against 87.9% | 2.8 |
| Rebound and assist floor rungs | −0.5 and −1.4 points | −0.3, −0.4 |

- **The claim holds per minute.** There is no rate penalty on a back-to-back.
- The positive minutes and points numbers are a survivorship effect [H]: on the second night some rotation players sit, and the ones who dress with a stable role play more. Eleven comparisons were made, so the four with |z| above 2 are a hypothesis, not a finding.
- **At leg level nothing shows.** On 10,685 real Kalshi NBA legs joined to rest (only 3 back-to-back dates), NO legs ran +0.7 points against the ask on back-to-backs (SE 1.2, n = 537) against −0.9 otherwise; YES legs ran −1.0 (SE 2.4, n = 299) against −0.8. A back-to-back is not a veto in either direction. The model already carries `rest_days` and `back_to_back` (`models/v2/nba/features.py:89`).

### 2.6 Prop type and side at executable prices: Reddit hit-rate claims do not survive the ask [M]

Claim (1ra8gnw): rebounds are the most predictable prop (80.5%), overs beat unders (74.3% against 60.4%), NBA beats NCAAB (69.9% against 62.4%), on 51,144 picks that mix standard and alternate lines [C]. Hit rate on mixed rungs measures rung choice, not skill. The test that matters is hit minus price. Source: `CLA-103_scripts/panel_trk.jsonl`, 25,712 tracked Kalshi legs, Dec 3–25, last pre-game ask; SE clustered by date.

| Cell (all asks) | n | Hit | Ask | Hit − ask (SE) | Brier: ask / production `cal_p` |
|---|---|---|---|---|---|
| NBA points YES | 1,053 | 78.4% | 80.9% | **−2.5 (1.3)** | 0.1627 / 0.1622 |
| NBA points NO | 2,063 | 83.1% | 83.6% | −0.5 (0.6) | 0.1316 / 0.1314 |
| NBA rebounds YES | 1,364 | 83.1% | 83.7% | −0.6 (0.8) | 0.1337 / 0.1336 |
| NBA rebounds NO | 2,001 | 84.5% | 83.9% | +0.6 (0.9) | 0.1257 / 0.1254 |
| NBA assists YES | 789 | 84.0% | 84.1% | 0.0 (1.0) | 0.1314 / 0.1313 |
| NBA assists NO | 1,515 | 84.4% | 84.9% | −0.5 (1.0) | 0.1238 / 0.1235 |
| NBA threes YES | 969 | 81.5% | 81.0% | +0.5 (0.9) | 0.1461 / 0.1461 |
| NBA threes NO | 2,160 | 83.8% | 84.7% | −0.9 (0.8) | 0.1285 / 0.1285 |
| NHL points NO | 1,842 | 82.8% | 82.9% | 0.0 (1.1) | 0.1326 / 0.1329 |
| NCAAB spread NO | 4,476 | 85.6% | 86.6% | −0.9 (0.6) | 0.1059 / 0.1172 |
| NCAAB total YES | 3,547 | 80.4% | 81.5% | −1.1 (1.3) | 0.1452 / 0.1537 |
| NCAAB total NO | 2,613 | 87.1% | 87.2% | −0.1 (1.4) | 0.1083 / 0.1121 |

At an ask of 0.90 or more:

| Cell | n | Hit | Ask | Hit − ask (SE) |
|---|---|---|---|---|
| NBA assists YES | 261 | 90.4% | 93.6% | **−3.2 (1.1)** |
| NBA assists NO | 566 | 93.5% | 94.2% | −0.7 (0.8) |
| NBA points NO | 670 | 92.5% | 93.4% | −0.8 (0.7) |
| NBA rebounds NO | 661 | 93.7% | 93.9% | −0.2 (0.9) |
| NBA rebounds YES | 397 | 92.7% | 92.4% | +0.3 (1.0) |
| NBA threes NO | 779 | 92.7% | 93.6% | −0.9 (1.0) |
| NHL points NO | 516 | 92.1% | 92.4% | −0.3 (1.2) |
| NCAAB spread NO | 2,455 | 94.9% | 95.9% | −1.1 (0.4) |
| NCAAB total NO | 1,262 | 92.2% | 93.6% | −1.4 (1.0) |
| NCAAB total YES | 1,238 | 91.8% | 93.6% | −1.7 (1.0) |

- **No cell beats its ask by more than about one standard error.** The largest positive cell in the script output, NCAAB spread YES at 0.90+, is +1.4 with SE 1.4 on 339 legs. Rebounds are not "more predictable" once the price is paid.
- **Overs do not beat unders against price.** The weakest cell is a YES cell (points YES, −2.5).
- **One candidate demotion, weaker than the first draft said.** NBA assists YES at 0.90+ runs 3.2 points under the ask. Second-pass checks (script `bt_s3_width.py`):

| Check | Result |
|---|---|
| Wide quotes (the CLA-125 trap) | Not the cause. 258 of the 261 legs are inside 5c of width and run −3.4 points against the ask and −2.5 against the mid. No leg at 0.90+ in this panel is 8c wide |
| Clustering | The 261 legs sit in 100 games. SE is 1.1 clustered by date (z −3.0) and 1.8 clustered by game (z −1.8). The larger one is the honest one |
| Time | Negative in all three chronological thirds (−2.7, −3.9, −3.0) and on 12 of 17 dates |
| Ask band, inside 5c | 0.90–0.93: −4.8 (n = 101) · 0.93–0.96: −3.8 (n = 94) · 0.96+: −0.4 (n = 63) |
| Points YES at 0.90+ (142 legs inside 5c; under the first draft's 150-leg minimum, so not shown above) | −3.6 (SE 2.3) |
| Pooled after seeing the rows above: points and assists YES asked at 0.90–0.96 | 88.1% hit against a 92.1% ask and a 91.3% mid. n = 336 in 102 games: −4.0 points, SE 1.25 by date (z −3.2), 2.1 by game (z −1.9) |
| Contrasts in the same band | Rebounds and threes YES: +0.2 (n = 506). Points and assists NO: −0.8 (n = 874, SE 0.9) |

  With 16 NBA cells examined, the date-clustered figure is borderline after correction (p ≈ 0.05) and the game-clustered figure is not significant [D]. The pooled cell was defined after looking, so it is a hypothesis with a pre-registered forward test (section 7), not a finding. It enters as a shadow demotion (S3). The panel has no protection flag, so I could not split it by *PROT [U]; CLA-103 found Protected and standard YES props equally weak on the four dates it could compare [R].
- **NCAAB is where the model is worse than the market**, by 0.004 to 0.011 in Brier in these cells; in NBA and NHL the model and the ask are level. That matches the Reddit sport ordering and CLA-103 [R].

### 2.7 Rolling-window length: recency for the mean, the whole season for rung frequencies [M]

Claim (1rsftm6): a 10–20 game window beats season-to-date, which is "too stale" [C]. Test: 2025-26 player-games from `CLA-033_scripts/pq_2025_26.jsonl`, players with 30+ earlier games, predictions from earlier games only. Points in that file match the box on 89.6% of player-games [R], so read the points row with that caveat. Script `bt_window.py`.

| Stat (n) | MAE: L5 | L10 | L20 | Season | EWMA, half-life 10 | Floor-rung Brier: L10 | L20 | Season |
|---|---|---|---|---|---|---|---|---|
| Rebounds (8,290) | 2.300 | 2.234 | 2.206 | 2.205 | **2.182** | 0.1368 | 0.1327 | **0.1317** |
| Assists (3,954) | 2.126 | 2.071 | 2.050 | 2.040 | **2.025** | 0.1445 | 0.1411 | **0.1386** |
| Points (7,784) | 5.670 | 5.472 | 5.405 | 5.437 | **5.347** | 0.1641 | 0.1598 | **0.1591** |

- A plain 10-game window is worse than season-to-date for all three stats. The claim is wrong as stated.
- An exponentially weighted mean is best for the mean by 0.7% to 1.7%. Production already uses these (`models/v2/nba/features.py:100`, `min_ewma3/5/10/25`), so there is nothing to change.
- For the frequency of clearing a floor rung (own 20th percentile), the longest window is best, and a 10-game count is about 4 points under-confident (80.3% predicted against 84.2% hit for rebounds, with add-one smoothing). **Rule: never estimate a rung probability from a last-10 hit rate.**

### 2.8 NHL role change: the ice-time half is already in the model [M]

Claim (1xhloz6): deployment changes lead results (Ovechkin's power-play share 85% → 65% and ice time 17.5 → 14.0; Gauthier's share 52% → 73%) [C]. This test was only planned in the first draft; the second pass ran it (script `bt_nhl_role.py`).

- **Flag.** Section 5.3, ice-time rule only: mean of the last 3 games against a decayed mean with a 10-game half-life, ±2.0 minutes; 10+ earlier games and 3 in the last 10 days; strictly earlier games. Ice time comes from the 600 cached box scores in `research/nhl/cos050_cos051_2026-12-22/phys/box`.
- **Scored against** the production v3 points pmf (`CLA-068_scripts/joined.jsonl`: 10,550 eligible player-games on 49 dates, Oct 21–Dec 21) and real Kalshi points legs (`CLA-060_scripts/ft_legs.jsonl` with results: 1,980 graded legs inside 5c of width on 14 dates). SE clustered by date.

| Group (share of player-games) | Player-games | Ice time tonight minus decayed baseline (SE) | Model P(1+ point) | Hit | Hit minus model (SE) |
|---|---|---|---|---|---|
| Role up (6.3%) | 661 | +1.06 min (0.15) | 34.0% | 36.9% | +3.0 (2.0) |
| No flag (89.8%) | 9,475 | +0.01 (0.02) | 35.1% | 37.6% | +2.6 (0.65) |
| Role down (3.9%) | 414 | −0.96 (0.11) | 32.0% | 34.8% | +2.8 (2.8) |

- **The flag carries role information.** About half of the 2-minute shift is still there tonight.
- **The model already has it.** Role up minus no flag: +0.4 points (SE 2.1, z 0.2). Role down minus no flag: +0.2 (SE 2.9). Slope of the residual on the ice-time change: +0.20 points per minute (SE 0.39). Production carries decayed ice time at half-lives of 3, 7 and 14 games (`models/v2/nhl/v3_features.py:9,44-45`), which is the same information.
- Forwards only: role up +3.8 (SE 2.7, z 1.4), role down −3.4 (SE 3.4, z −1.0). The signs match the claim, but role up is +1.6 in the first chronological half and −0.3 in the second.
- **By-product.** The production pmf under-predicts P(1+ point) by 2.6 points in every group (z ≈ 4), so its NO-side probability runs high by the same amount. The mid does not share this (NHL points NO in section 2.6: hit minus mid +0.8), which is one more argument for S1.

Real NO legs (only 41 YES legs joined, none of them flagged):

| Cell | Role up: n · hit · ask · hit − ask (SE) | No flag | Role down |
|---|---|---|---|
| NO, all asks | 104 · 82.7% · 83.9% · −1.2 (5.1) | 1,763 · 83.1% · 83.1% · 0.0 (1.2) | 72 · 84.7% · 83.0% · +1.8 (5.2) |
| NO, ask 0.85+ | 55 · 81.8% · 89.8% · −7.9 (6.9) | 929 · 89.7% · 90.1% · −0.5 (0.9) | 35 · 91.4% · 88.7% · +2.7 (5.9) |

- The cell that matters for ceilings (NO asked at 0.85+ on a role-up skater) has the claimed sign on 55 legs and 11 dates: z = −1.1. It is worth logging and cannot be acted on.
- **Not tested: the power-play half of the claim.** The cached box scores carry total ice time only, and shift charts are not on disk [R, CLA-068]. The thread's own examples are power-play share changes, so the claim is half-tested.

### 2.9 MLB plate umpire: a real but small effect at outcome level, and a far larger shrinkage constant than the pitch-level one [M]

Claim (1yja7zz and `catalog_notes.md:1-50`): the umpire's zone is a stable skill (year-over-year r 0.55 to 0.71 for pitch-level metrics), and an expanded edge means more strikeouts, fewer walks and slightly fewer runs [C]. The first draft and CLA-095 could not open the four seasons of plate-umpire assignments in `research/freebuff_runs/fbq529_work/games_2023..2026.parquet`. They are readable with pyarrow in this session, so this is the first multi-season walk-forward umpire test in the repo (script `bt_mlb_ump.py`).

**What was tested.** Not BUM or SELL: multi-season pitch locations with an umpire are still not on disk. The test uses an outcome-level index built from starter box lines:

```
kres_g  = Σ over the two starters (K − BF × pK_asof) − league mean of that sum to date        # centred
pK_asof = (K_prior + 0.225 × 150) / (BF_prior + 150), prior = this season to date + previous season
ump_k9  = Σ over the umpire's earlier games of kres_g / (n + 9)                               # 9 = the CLA-095 constant
```

The walk index `ump_bb9` is built the same way. Every pitcher baseline, league mean and umpire index uses strictly earlier dates, and 2023 is burn-in. Evaluation: 6,878 regular-season games in 2024–2026 whose plate umpire had 20+ earlier plate games; the index has SD 0.41 strikeouts per game. SE clustered by date. Placebo: umpires shuffled among games within a season, 300 times.

| Test | Result |
|---|---|
| Tonight's starter-strikeout residual on `ump_k9` | slope 0.155 (SE 0.091, z 1.7). By season 0.18, 0.24 and 0.00 (2026). Placebo p = 0.06 |
| Tonight's starter-walk residual on `ump_bb9` | slope 0.381 (SE 0.092, z 4.1). By season 0.44, 0.21, 0.49. Placebo p = 0.003 |
| Runs minus closing total on `ump_k9` (3,778 games with a clean close, 2024 to August 2025) | −0.39 runs per unit (SE 0.16, z −2.5); 2024 −0.34, 2025 −0.46. Placebo p = 0.007. One SD of the index is −0.16 runs |
| Runs minus closing total on `ump_bb9` | +0.59 (SE 0.27, z 2.2) |
| Year-over-year correlation of umpire-season means (232 pairs, 15+ games in each season) | strikeouts 0.09 · walks 0.18 · runs 0.11 |
| True spread between umpires, per game, after removing noise | 0.16 starter strikeouts · 0.12 starter walks · 0.24 runs |
| Shrinkage constant implied by one-season reliability (6.7%, 11.1%, 7.2%) | about 390 plate games for strikeouts, 230 for walks, 365 for runs |

Legs by umpire-index third (cut points from earlier seasons only):

| Leg | Low third | Middle | High third | High − low (SE; z) |
|---|---|---|---|---|
| Starter strikeouts YES 2+ (12,240 starts) | 92.5% | 93.8% | 93.4% | +0.9 (0.6; 1.5) |
| YES 3+ | 82.5% | 83.9% | 83.7% | +1.2 (0.9; 1.4) |
| YES 4+ | 69.1% | 70.2% | 69.8% | +0.7 (1.1; 0.6) |
| NO 8+ | 84.7% | 85.1% | 85.0% | +0.3 (0.9; 0.4) |
| NO 9+ | 91.4% | 91.5% | 91.6% | +0.3 (0.7; 0.4) |
| NO 10+ | 96.0% | 95.9% | 95.5% | −0.5 (0.5; −1.0) |
| NO Over close+4.5 (3,778 games) | 81.0% | 80.6% | 83.8% | +2.8 (1.6; 1.8) |
| NO Over close+6.5 | 88.9% | 89.7% | 90.6% | +1.8 (1.3; 1.4); placebo p = 0.08 |
| NO Under close−4.5 | 87.3% | 86.8% | 86.5% | −0.8 (1.4; −0.6) |

Poisson rung model with and without the umpire term (paired Brier gain with date-clustered z; positive is better):

| Rung | Base Brier | Hit / base prediction | Term at full weight (the 9-game constant) | Term at 0.15 weight (what the slope supports) |
|---|---|---|---|---|
| 2+ | 0.06000 | 93.3% / 94.4% | +0.00003 (z 0.5) | +0.00002 (z 1.8) |
| 3+ | 0.12992 | 83.4% / 84.6% | −0.00005 (z −0.3) | +0.00005 (z 2.2) |
| 4+ | 0.19570 | 69.8% / 69.8% | −0.00044 (z −1.7) | +0.00006 (z 1.5) |
| 6+ | 0.21473 | 38.3% / 36.5% | −0.00095 (z −3.2) | 0.00000 (z 0.0) |
| 8+ | 0.11915 | 15.0% / 13.6% | −0.00045 (z −3.1) | −0.00002 (z −0.7) |
| 9+ | 0.07396 | 8.5% / 7.4% | −0.00019 (z −2.3) | −0.00001 (z −0.4) |

Real 2026 Kalshi strikeout legs (`kalshi_k_quotes.parquet`: last pre-game quote, width under 5c, favoured side asked at 0.85+):

| Side | Legs · dates | Hit / mid | Hit minus mid by third (low / middle / high) | High − low (SE; z) | Slope on the index, points per unit (z by date · by game) |
|---|---|---|---|---|---|
| YES floors | 3,120 · 181 | 89.1% / 89.2% | 0.0 / −0.4 / +0.3 | +0.3 (1.6; 0.2) | +3.1 (2.0 · 1.8) |
| NO ceilings | 6,658 · 184 | 90.6% / 91.1% | +0.3 / −0.9 / −0.9 | −1.1 (1.2; −0.9) | −0.7 (−0.5 · −0.5) |

Reading:
- **The umpire effect exists, and the closing total does not fully carry it.** Walks and runs-against-the-close pass the shuffled-umpire control (p = 0.003 and 0.007), and the totals slope has the same sign in both seasons that have a close.
- **On legs it is worth about a point, on floors and total ceilings only.** No single leg contrast reaches z = 2. Strikeout NO ceilings show nothing. On real Kalshi legs the mid sits within a point of the hit rate in every third.
- **2026 is a warning.** The strikeout slope was zero in the first season with ball-strike challenges, which fits the thread's own report that umpires "reshuffled" after the 2026 All-Star break [C].
- **Do not put the 9-game constant on box-score outcomes.** It is right for pitch-level metrics [R, CLA-095] and about 40 times too small here. At that weight the term made every rung from 4+ upward worse.
- **The totals slope is probably overstated.** Umpires differ by a true 0.24 runs and 0.16 starter strikeouts per game, so even a perfect link between the two allows at most 1.5 runs per strikeout of true umpire effect. For an umpire with 60 to 100 earlier games that caps the slope on this index near 0.23 to 0.34 [D]. The measured 0.39 sits at or above the cap, about one standard error high. Shadow use takes half of it (section 5.5).
- **This is an argument for the pitch-level rebuild, not a substitute for it.** Outcome-level stability (0.09 to 0.18) is far below what the thread reports for pitch-level metrics (0.55 to 0.71), so the same umpire information should arrive with much less noise from called pitches.
- Limits: five headline statistics were examined and two pass the placebo at p < 0.01; totals cover 2024 to August 2025 only; the Poisson base model is 1.1 points high on the 2+ and 3+ rungs and is a yardstick, not the specialist model; whether the plate umpire is known before the decision time is unverified [U].

---

## 3. Candidate signal catalog

Priority: **P0** act in shadow now, data on disk · **P1** shadow next, modest build · **P2** pre-registered test when data arrives · **P3** log only · **DROP** tested null or no leg mapping. "Leak" names the specific way the test could cheat.

### 3.1 MLB (first games late March 2027; CLA-103's leg panels hold no MLB legs, but 2026 Kalshi strikeout quotes with results are in `research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet` and are used in 2.9)

| ID | Claim and source | Data needed | Falsifiable test | Leak risk | Priority |
|---|---|---|---|---|---|
| R-01 | Plate-umpire zone is a stable skill: BUM year-over-year r 0.71, framing susceptibility (SELL) 0.55; an expanded edge means more called strikes, more strikeouts, fewer walks (1yja7zz) [C] | Pitch-level: called pitches with umpire, 2022–2026 (one day on disk [R, CLA-095]). Outcome-level: plate umpire and starter lines for 2023–2026 are on disk (`research/freebuff_runs/fbq529_work/*.parquet`). Assignments with a posting timestamp are not | Outcome-level done, section 2.9: walks z 4.1, runs against the close z −2.5 (placebo p 0.007); about 1 point on strikeout floors and 1.8 on NO Over close+6.5 between extreme thirds, none above z 2. Pitch-level still open: add the called-strike index (section 5.5) to the K-rung model, walk-forward by season. Pass: paired Brier gain with a 95% interval above zero and flagged tenth off by 1.5+ points | Using the current-season index including tonight's game; using the overturned call instead of the original; an assignment learned after the decision time; a shrink constant borrowed from pitch-level work; an index that is not centred | P1 (outcome index in shadow from opening day) · P2 (pitch-level rebuild) |
| R-02 | A good framing catcher adds 1–2 points of strikeout probability per plate appearance and 0.5–0.8 strikeouts a game; books do not adjust (1s26jte) [C] | Catcher framing by pitch (same Statcast need), confirmed lineups with timestamps | Same design with a catcher index. The claim's size fails arithmetic: "+2 framing runs" is about 16 extra strikes a season, or 0.1 a game [D] | Confirmed catcher known only near first pitch; post-2026 challenge system changes the effect | P2 |
| R-03 | Bullpen fatigue (rest × recent pitch load) is the top variable in close games; the sixth inning is the highest-variance inning (1u45t5a); books are weakest when the bullpen enters (1w0d9kh, 61.6% self-reported, live) [C] | Reliever pitch counts for the prior three days (not on disk [R]) | Totals tails: already null once the close is known (Brier 0.06126 against 0.06124) [R, CLA-121]. Open test: tired bullpen → longer starter leash → starter outs rungs | Using the day's own box to count relief pitches; live-only edge described as pre-game | P2 (outs), DROP (totals) |
| R-04 | Wind direction relative to the park matters more than speed (1u45t5a, 1u2j070) [C] | Wind vector and park bearing, forecast with timestamp | Already measured: wind out 10+ mph lowers NO Over total+7 to 90.9% from about 93.1% (z ≈ 1.9) [R, CLA-086] | Observed instead of forecast weather; one park supplies a fifth of strong-out-wind games | P1 |
| R-05 | Stack of nine weak home-run signals (pitch-mix-weighted HR/FB, FIP−xFIP gap, park, wind, temperature) (1u2j070); batter-versus-pitcher history is over-weighted (1ud4s7q) [C] | Statcast, weather | Only useful as a veto on high-probability "no home run" legs if Kalshi lists them [U]. Test: flagged NO-HR legs under-hit by 2+ points | Weights tuned by hand on the same season | P3 |
| R-06 | Pitcher strikeouts are the "best" MLB prop and still lose to FanDuel closes (−2.55% over 1,168 picks) (1upss5h); log5 K model with expected batters faced (1s2r6rb) [C] | Closing prop prices | Policy test: specialist K/outs probability against the devigged close, walk-forward; require the model never to exceed the close in the 0.90+ tier. Already visible on 2026 Kalshi strikeout quotes: on the 2+ rung the mid was within 0.3 points (88.9% against 89.1% realised, 1,504 legs) while the walk-forward models ran 1.6 to 2.1 points high [R, CLA-095 summary item 10] | Close captured after lineup news the model did not have | P1 (anchor) |
| R-07 | Some pitchers repeatably earn extra called strikes (odd/even r 0.65) (1yja7zz comments) [C] | Same as R-01 | Interaction term with R-01 only if R-01 passes | Named list is in-sample | P3 |
| R-08, R-09 | In-game fatigue index (1vmszp5); challenge-decision EV (1so3tp9) [C] | — | No pre-game leg mapping | — | DROP |

### 3.2 NBA

| ID | Claim and source | Data needed | Falsifiable test | Leak risk | Priority |
|---|---|---|---|---|---|
| R-10 | Crew chiefs have over/under tendencies (1ruguog, u8t9fp) [C] | On disk | Done, section 2.2: noise | Minimum-games filter picks extremes after the fact | DROP |
| R-11 | Days of rest carry no signal (1rsftm6, pysl3f) [C] | On disk | Done, section 2.5: holds per minute and at leg level | Conditioning on who played | DROP as veto; S14 shadow |
| R-12 | "Vacancy inflation" does not help (1rsftm6) against with/without-teammate splits (1yoqdmg: 12.0 rebounds without a teammate against 7.5 with, but opponents ranked 23.6 against 14.0 in rebounds allowed) [C] | On disk (CLA-082, CLA-109 panels) | Already measured: vacancy and opportunity flags do not make NO ceilings under-hit the ask, and flagged YES legs still out-hit it [R, CLA-082, CLA-109, CLA-058] | Splits not opponent-adjusted; absence known only after the price moved (Kalshi reprices 10–20 minutes after the ESPN stamp [R, CLA-114]) | P3 |
| R-13 | 10–20 game windows beat the season (1rsftm6) [C] | On disk | Done, section 2.7: false for plain windows; EWMA already in production | — | Rule only (S10) |
| R-14 | NBA Cup games distort minutes and should be scrubbed (1rsftm6) [C]. Mechanism: point differential is a group tiebreaker, so starters stay in during blowouts [H] | Cup schedule (not on disk [U]) | Starters' minutes in games decided by 15+: Cup against other games, same players. Pass: +2.0 minutes with date-clustered z ≥ 2, then leg check | Cup dates fixed in advance, so low; knockout games differ from group games | P2 |
| R-15 | Defence by position group and unit (1rsftm6); zone-specific matchup rank (1ylod4s) [C] | Play-by-play shot zones (on disk for 344 games) | Walk-forward ablation on `CLA-067_scripts/feat.jsonl`; earlier pool and pace features were null [R, CLA-109] | Season-to-date opponent ranks that include tonight | P3 |
| R-16 | Rebounds most predictable, overs beat unders (1ra8gnw) [C] | On disk | Done, section 2.6: false against price; YES floors on points and assists asked at 0.90–0.96 are the weak cells | Mixed standard and alternate lines; several rungs of one player-game counted as independent | S3 shadow |
| R-17 | Extreme model confidence under-performs moderate confidence (1r21vru) [C] | On disk | Already measured and capped: `engine/alt_ladder.py:41` (`MODEL_CAP = 0.95`; model .992, ask .604, hit .603) [R]; live radar over-confident above 97% [R, CLA-100] | — | Keep (S1) |
| R-18 | Game environment sets stat volatility; blowout risk (1qft4sg, 1ymjgot) [C] | On disk | Garbage-time features add nothing pre-game [R, CLA-117]; `MINUTES_ADJUSTMENT_ENABLED = False` (`engine/blowout.py:11`) | Final margin used as a pre-game feature | P3 |
| R-19, R-20 | Hot hand (1vped59; 1kj678m is a "heat index" app with no claim); Huber loss (1ra8gnw); guard rails against same-game data (1hw38vo) [C] | — | No quantified leg claim; modelling hygiene. A last-20 hit-streak feature was null against real asks [R, CLA-125] | — | DROP / note |

### 3.3 NFL

| ID | Claim and source | Data needed | Falsifiable test | Leak risk | Priority |
|---|---|---|---|---|---|
| R-21 | Referee crews differ in penalties and totals (`catalog_notes.md:47`; 12.9 penalties a game league-wide, 1xbxy5d) [C] | On disk | Done, section 2.1: null on totals | Season table that includes the game | DROP |
| R-22 | Wind is mispriced in the tails (carried over from the MLB wind threads) [H] | Forecast wind with issue time; roof status | Done on observed wind, section 2.3. Live test: forecast wind 10+ at issue time ≥ 60 minutes before kickoff, NO Over tail legs | Observed wind; roof decided late; weather clusters by week | **P0** |
| R-23 | Receiving first wins 57.7% of overtimes under the new rule (1qj8l2c) [C] | On disk | Done, section 2.4: no change in overtime totals on 29 games | — | Monitor |
| R-24 | One game says little: week-1 point differential explains 7.6% of the rest of the season (1m8z91); early season is "easier" (1r21vru) [C] | On disk | Done for the market, section 2.4: no early-season weakness. Player model already shrinks every rate toward a prior (`models/v2/nfl/v3_features.py:23-31`) | — | P3 |
| R-25 | Streaks add nothing beyond record (12t6lj) [C] | — | Negative result; do not add short-form features | — | DROP |
| R-26, R-27 | Predict the close, not the game (1i65n8a); 50-model totals ensemble (1r21vru, leak found) [C] | — | Method evidence (M-1, M-3) | — | Method |

### 3.4 NHL

| ID | Claim and source | Data needed | Falsifiable test | Leak risk | Priority |
|---|---|---|---|---|---|
| R-29 | High-penalty crews raise totals (`catalog_notes.md:48`) [C] | On disk | Already null: 92.6 / 93.1 / 92.7 by crew third on 3,042 games [R, CLA-084] | — | DROP; audit the live veto |
| R-30 | Role changes drive scoring before results show it: Ovechkin's power-play share 85% → 65% and ice time 17.5 → 14.0; Gauthier 52% → 73% (1xhloz6) [C] | Total ice time by game is on disk (600 box scores). Power-play ice time by skater is not | Ice-time half done, section 2.8: flagged minus unflagged residual +0.4 points (SE 2.1), so the pass rule (2+ points, z ≥ 2) fails; NO legs at 0.85+ on role-up skaters −7.9 (SE 6.9, n = 55). Power-play half: same test once shift data exists | Using tonight's deployment; line combinations posted after the decision | P3 (ice time) · P2 (power-play share) |
| R-31 | Sharp-book consensus prices NHL props well (+2.0 points of closing-line value on 2,252 shadow bets); Kalshi NHL props are thin (155 shadow bets, −3.2%); median edge life 10 minutes on Kalshi (1ymk169) [C] | Sharp prop prices with timestamps | Does a devigged sharp anchor beat `cal_p` on NHL points NO legs? Here the ask is already slightly better than `cal_p` (Brier 0.1326 against 0.1329, section 2.6) | Anchor polled after the Kalshi quote | P1 (S5) |
| R-32 | Public expected-goals models (1yqie7e, AUC 0.78) [C] | — | Tooling; the booster already uses Evolving-Hockey inputs (`tail_total_boosters.py:37-39`) | — | P3 |

No goalie thread in the harvest carries a number.

### 3.5 NCAAB and NCAAF

| ID | Claim and source | Data needed | Falsifiable test | Leak risk | Priority |
|---|---|---|---|---|---|
| R-34 | College basketball is less predictable than NBA (1ra8gnw); college totals ran 2.8 SD under closing-line expectation on 31 bets (1yri958); Kalshi college underdogs show +2.5¢ before costs and nothing after (1ylswcs) [C] | On disk | Already measured: NCAAB `cal_p` at 0.90+ is 3.0 points over-confident, all of it where `cal_p − mid` exceeds 5 points (83% hit against 95% claimed, n = 1,191); the mid is calibrated [R, CLA-103]. Confirmed in section 2.6 | Calibrator fit on placed legs | **P0** (S1) |
| R-35 | C-ARC player impact for college (1ukyjqa) [C] | Play-by-play stints | Only as an absence adjustment to game lines; expect null against the close | Snapshot ratings that include later games [R, CLA-085] | P3 |
| R-36 | Static KenPom totals model, "50% some days, 80% others" (1qn10wy) [C] | — | Already null: adjusted tempo and efficiency add nothing beyond distance to the close [R, CLA-119] | — | DROP |
| R-37 | NCAAF: the harvest has no testable claim. Proposed transfer of R-22 | College closes plus forecast wind (`engine/matchup/cfb_weather.py` exists) | Same design as section 2.3 on college totals | Observed weather | P2 |

Scope note: `catalog_notes.md:83` labels NCAAB "research-only (excluded from Kalshi parlays)" while this brief's standing rules treat all six sports as in scope. I treated NCAAB as in scope for research and leave the placement policy to the owner [U].

### 3.6 Method and execution evidence (not hit-probability signals)

| ID | What the threads show | Use here |
|---|---|---|
| M-1 | Leaks found in public pipelines: ranking leakage and hindsight bin selection (1r21vru); calibrator fit on the evaluation window (1upss5h comments); a testing bug behind "incredible" results (1l0r0vs) [C] | Checklist in section 8 |
| M-2 | Isotonic handles the tails better than Platt for strikeout probabilities (1s26jte) [C] | On our NCAAB legs both recover only 11–15% of the gap to the mid [R, CLA-103]; a calibrator does not replace the price |
| M-3 | "Predict the close, not the outcome" (1i65n8a); closes beat about 1,000 configurations (1upss5h) [C] | Supports S1 |
| M-4 | Kalshi taker fee is `ceil(0.07 × contracts × P × (1 − P))` cents; rounding taxes small orders; makers do better than takers (1yoy7r6, 1xk9jdd) [C] | Execution only; outside this brief's hit-probability scope |
| M-5 | Kalshi reacts to injury news faster than a polled sharp book; prop edges last a median 10 minutes on Kalshi (1ymk169) [C] | Agrees with the 10–20 minute repricing measured in CLA-114 [R]; supports S5 |
| M-6 | Report in two-week blocks with errors grouped by game day; raise the bar when testing several ideas (1ylswcs, 1yri958) [C] | Adopted in section 7 |

---

## 4. Top 15, ranked by expected impact on leg hit probability

Ranking = size of the effect on affected legs × share of our legs affected × my confidence that it is real. The first two columns of evidence are measured or cited; the confidence column is judgment [H]. Ranks 7 to 15 are small or unproven, and I would not defend their exact order. The second pass changed the order: the NHL role flag fell from 4 to 8 after its test (2.8), the umpire index rose from 11 to 7 after its test (2.9), and the MLB price anchor moved above MLB wind on the 2026 Kalshi strikeout evidence.

| Rank | Signal | Effect on affected legs | Legs affected | Confidence | Component it modifies |
|---|---|---|---|---|---|
| 1 | **S1 Price anchor**: use `min(cal_p, mid)`; flag model more than 5 points above the mid (R-34, R-17, M-3) | Removes a 12-point overstatement on flagged NCAAB legs (83% hit against 95% claimed, n = 1,191) [R]; NBA about 0; NHL points NO: the model's P(1+ point) is 2.6 points low (2.8) while the mid is level [M] | All NCAAB lines; any leg where the model exceeds the mid | High | `engine/cal_blend.py:26` (`cal_prob`); `engine/alt_ladder.py:41,48`; `research/live_snipe/preplacement_gate.py:1397` (`validate_oos_tier_gate`). The Dabble selector already ranks on the market anchor alone since v2.1 (`research/dabble_tracking/build_dabble16_v2.py:574-583`; the v2.0 headroom constants are at `:53-54`) |
| 2 | **S2 NFL wind**: forecast 10+ mph outdoors confirms NO Over ceilings; 15+ blocks floors (R-22) | +4.4 points at the 88.7% rung on observed wind, week-clustered z 3.4, 4.1 to 4.3 with controls [M]; expect +2 to +3 on forecast wind [H]. Floors −2.7 to −3.8 at 15+ over 2010–2025 (z −1.3 to −1.5) [M]; the floor block itself is CLA-086's rule [R] | About 22% of NFL games by observed wind, fewer by forecast | Medium-high | `research/live_snipe/tail_total_boosters.py:984-1031` (NFL branch logs weather only, `:1029-1030`); thresholds `:54-57` |
| 3 | **S3 NBA YES floors on points and assists asked at 0.90–0.96**: demote (R-16) | −4.0 points against the ask and −3.2 against the mid (336 legs, 102 games; z −3.2 by date, −1.9 by game). Not a wide-quote effect. Rebounds and threes YES in the same band: +0.2 [M] | 1.3% of tracked legs (336 of 25,712); every YES points or assists floor in that price band | Medium-low | Calibration table read by `preplacement_gate.py:992` (`load_oos_calibration_table`) and `:1087` (`_eval_cos085c_cell`) |
| 4 | **S5 Freshness guard**: Kalshi quote no older than 5 minutes, sharp anchor no older than 10; a status change within 20 minutes holds the leg (R-31, M-5, R-12) | Avoids legs priced before news; size not measured here. Kalshi reprices 10 to 20 minutes after the ESPN stamp [R] | All player props near tip | Medium | `engine/quote_freshness.py:8` (`MAX_QUOTE_AGE_MINUTES = 5`, a paper review gate today); `engine/injury_gate.py:16,65,76` (6-hour, same-day allowance) |
| 5 | **S7 MLB K/outs market anchor** before opening day (R-06) | On 2026 Kalshi strikeout 2+ legs the mid was within 0.3 points while walk-forward models ran 1.6 to 2.1 points high [R, CLA-095]. Floors asked at 0.85+ hit 0.1 under the mid and 1.1 under the ask (3,120 legs) [M, 2.9]. Reddit's best K model lost 2.55% to the close [C] | All MLB pitcher props | Medium-high | `research/mlb_specialist/backtests/k_outs_walkforward.py`, `kalshi_edge_test.py` |
| 6 | **S6 MLB wind out 10+ mph**: demote ceilings (R-04) | −2.2 points at total+7 (z ≈ 1.9) [R] | MLB tail totals, 2027 | Medium-low | MLB has no entry in `TAIL_TOTAL_SERIES` (`tail_total_boosters.py:32`); goes into the CLA-121 model as a shadow term |
| 7 | **S11 MLB plate-umpire index** (R-01), outcome-level now, pitch-level when rebuilt | Runs against the close: −0.39 per unit of the index (z −2.5, shuffled-umpire p 0.007). Between extreme umpire thirds: NO Over close+6.5 +1.8 points (z 1.4), strikeout 2+ and 3+ floors +0.9 and +1.2 (z 1.5, 1.4), ceilings 0 [M, 2.9]. CLA-095's arithmetic for the pitch-level metric: 0.15 to 0.3 points on floors, 0.2 on the tail total per one-SD umpire [R] | Every MLB game whose plate umpire is known in time and has 20+ earlier plate games (6,878 games in 2024–2026 qualified [M]) | Low-medium | `research/mlb_specialist/features/starter_features_v3.py` for strikeout floors; the CLA-121 tail-total model for totals |
| 8 | **S4 NHL role change** (R-30) | Ice-time half: +0.4 points at model level (SE 2.1), so no model change. NO legs asked at 0.85+ on role-up skaters: −7.9 against the ask on 55 legs (z −1.1). Power-play half untested [M, 2.8] | 6.3% of skater-games flag up and 3.9% down [M] | Low | `models/v2/nhl/v3_features.py:9,42-45` already holds the ice-time information; a veto would sit in the leg selector, not the model |
| 9 | **S8 NCAAF wind** transfer of S2 (R-37) | Unknown; same sign expected [H] | Bowl and 2027 college totals | Low-medium | `engine/matchup/cfb_weather.py` (48-hour forecast, km/h, off by default) |
| 10 | **S9 NBA Cup flag** (R-14) | Unknown; ±1 to 2 points on minutes-driven legs in Cup blowouts [H] | About 7 group nights plus knockouts a season | Low-medium | `engine/blowout.py:22` (`probability`), `:110` (`adjusted_minutes`, currently disabled at `:11`) |
| 11 | **S10 Rung-frequency rule**: no last-10 hit rates; season-long frequency, EWMA mean (R-13) | Removes about 4 points of under-confidence where a 10-game count is used; Brier 0.1317 against 0.1368 [M] | Any empirical rung estimate; production means already use EWMA | High, small scope | `engine/floor_cal.py:10` (`probability`); `models/v2/nba/features.py:100` (no change needed) |
| 12 | **S13 Bullpen fatigue → starter leash** (R-03) | Unknown on outs rungs; zero on totals tails [R] | Starter outs rungs | Low | `research/mlb_specialist/features/starter_features_v3.py`; CLA-031 hook model |
| 13 | **S12 MLB catcher framing index** (R-02) | Under 0.5 point [D]; the thread's size fails arithmetic | Pitcher K rungs | Low | Same file |
| 14 | **S14 NBA back-to-back minutes bump** for players who dress (R-11) | +1.07 minutes (z 2.1) at stat level; zero at leg level on 3 dates [M] | About 15% of player-games | Low | `models/v2/nba/features.py:89`; `models/v2/nba/predict_daily.py:233` |
| 15 | **S15 NBA zone-specific matchup** for points ceilings (R-15) | Unknown; earlier matchup features were null [R] | NBA points legs | Low | `engine/matchup/nba_granular.py` |

**Tested and not ranked (nulls):** NFL referee tendency, NBA crew-chief tendency, NHL crew penalty rate, NFL overtime rule, NFL early-season weakness, NFL rest, NBA rest as a veto, plain 10–20 game windows, team momentum, static KenPom totals, NHL ice-time role change as a model input, an umpire term on strikeout NO ceilings.

---

## 5. Specifications

### 5.1 S1 Price anchor (all six sports)

```
mid         = (best_bid + best_ask) / 2 on the leg's side, last pre-game quote, quote age ≤ 5 min
              # 5 min matches the existing review gate, engine/quote_freshness.py:8 (MAX_QUOTE_AGE_MINUTES = 5);
              # the first draft said 10 min, which was looser than code already in the repo
usable_mid  = side spread ≤ 0.04                      # same 4c guardrail as tail_total_boosters.py:59 and preplacement_gate.py:107
p_use       = min(cal_p, mid) if usable_mid else cal_p
flag_model_over_market = usable_mid and (cal_p − mid) > 0.05
tier        = tier implied by p_use, never by cal_p alone
```

Threshold source: CLA-103 [R]. No new fit. Where a sharp devigged prop price exists, log it beside the mid as `p_sharp`; it does not replace the mid until it beats it on Brier.

### 5.2 S2 NFL wind

```
roof_open   = roof in {"outdoors", "open"}            # retractable roof with unknown status -> not open
wind_fc     = forecast sustained wind (mph) at the stadium for kickoff hour,
              from the latest forecast issued at least 60 min before kickoff; store forecast_issued_ts
wind_cell   = "indoor" | "calm" (<10) | "breezy" (10–14.9) | "windy" (>=15) | "unknown"
ceiling_confirm = roof_open and wind_fc >= 10         # NO Over tail total
floor_block     = roof_open and wind_fc >= 15         # YES Over / NO Under tail total  (CLA-086 rule)
```

- **Use while in shadow:** `ceiling_confirm` is a tie-break preference between otherwise eligible NO Over legs; the leg probability is **not** raised. `floor_block` follows CLA-086.
- **Shadow probability:** `p_shadow = min(p_use + 0.02, 0.97)` for `ceiling_confirm`, `p_use − 0.03` for windy floors. The +0.02 is about half the measured gap, to allow for forecast error [H].
- **Exposure.** Windy games share a cause on one slate: at 10+ mph, 135 of 209 season-weeks had three or more [M]. Cap wind-preferred ceilings at 2 per slate.
- **Units and lead time.** The repo's college weather module works in km/h on a fixed 48-hour forecast lead and never falls back to observed weather (`engine/matchup/cfb_weather.py:1,12-22,26`). Use the same source and convention: 10 mph = 16.1 km/h, 15 mph = 24.1 km/h. Log `forecast_lead_h`; the 60-minute minimum above is a floor, not a target.
- **Expected live rate.** Observed wind of 10+ occurred in about 58 games a season. A 15+ forecast fired on 4% of outdoor games against 11% observed [R, CLA-026], so the 10+ forecast flag will fire on well under 58.

### 5.3 S4 NHL role change

```
pp_share[g]  = player PP ice time / team PP ice time in game g        # 0 if the team had no PP time
pp_dec       = decayed mean of pp_share over earlier games, half-life 10 games
               # production holds decayed PP minutes at half-lives 3, 7 and 14 games (v3_features.py:9,44-45)
               # and a peer-relative PP share (:43), not this ratio
pp_l3        = mean of pp_share over the last 3 games played
toi_dec, toi_l3 = same for total ice time (minutes)
role_up      = (pp_l3 − pp_dec >= 0.15) or (toi_l3 − toi_dec >= 2.0)
role_down    = (pp_l3 − pp_dec <= −0.15) or (toi_l3 − toi_dec <= −2.0)
require      = at least 10 earlier games and 3 games in the last 10 days
```

Use in shadow (log only): `role_up` marks a NO points ceiling on that skater as a would-be veto; `role_down` marks a YES points floor. If the rule is ever promoted, a vetoed ceiling is replaced by **a different player**, never by a tighter rung on the same skater.

Backtest: the ice-time rule was run in section 2.8 and is null at model level, so the `toi` flags are logged and nothing more. The `pp_share` rule needs power-play ice time by skater per game (shift charts or the league's time-on-ice report), which is not on disk. When it is, run the same two tests: model residual by flag, then NO legs asked at 0.85+ against the mid.

### 5.4 S3 and S5

```
S3 cell      = sport == "nba" and family in {"player_points", "player_assists"} and side == "yes"
               and 0.90 <= ask < 0.96 and (ask − bid) < 0.05
S3 p_shadow  = min(p_use, ask − 0.03)                 # measured: −4.0 against the ask, −3.2 against the mid; logged with the PROT flag
S5 hold      = quote_age_s > 300                      # engine/quote_freshness.py:8
            or sharp_anchor_age_s > 600
            or (player or listed teammate had a status change in the last 20 min and the quote predates it)
```

S5 is a hold, not a reprice: the leg is re-read after a fresh quote. The 20 minutes comes from CLA-114 [R]; the 10 minutes for the sharp anchor from 1ymk169 [C]; the 5 minutes is the existing review gate. The injury gate's own allowance is 6 hours on the game's date (`engine/injury_gate.py:16,65,76`), far looser than the 10 to 20 minutes in which Kalshi reprices.

A leg held or demoted by S3 or S5 keeps *PROT if it is a YES player prop. If the replacement's safer ceiling rung is at its exposure cap, the replacement is a different player.

### 5.5 MLB definitions for the 2027 pre-season (S6, S7, S11–S13)

```
# Umpire and catcher indices: built from taken pitches only, original call before any challenge overturn
d            = signed distance (in) from the pitch to the zone edge at mid-plate; zone top/bottom 53.5% / 27.0%
               of batter height; ball radius 1.45 in                         # thread 1yja7zz geometry
g(d, edge, side, count_class, season) = league called-strike rate in 0.25-in bins, from earlier dates only
               # count_class is required: two strikes −11.7 and three balls +19.8 called strikes per 100 close takes [R, CLA-095]
close        = |d| <= 2.0
cs_x100(ump) = 100 × Σ_close (called_strike − g) / n_close
ump_idx      = n_close / (n_close + 330) × cs_x100       # 330 close takes ≈ 9 plate games at about 36 a game [R, CLA-095; C]
                                                          # the first draft's 1,500 is about 41 games, not 12
prior_2027   = second-half 2026 value                                        # thread: first-to-second-half r 0.39 in 2026
ump_known    = assignment present in the feed before the decision, with ump_known_ts
catcher_idx  = same construction by catcher, shrink constant 3000 close takes [H]

# Outcome-level umpire index: buildable today from fbq529_work/games_*.parquet and box_starters_*.parquet (tested in 2.9)
kres_g, bbres_g = centred two-starter strikeout and walk residuals for game g (definition in 2.9)
ump_k_out    = Σ earlier kres_g  / (n + 390)             # the measured constant; NOT 9
ump_bb_out   = Σ earlier bbres_g / (n + 230)
               # centre on the as-of league mean before summing, or the index carries a level error (section 12)
               # check [D]: the 0.155 slope on the 9-game index equals a 390-game constant at about 60 plate games
# Bullpen
bp_pitches_3d = relief pitches by the team on days d−1..d−3
bp_b2b_arms   = relievers who pitched on both d−1 and d−2
bp_fatigue_z  = z-score of bp_pitches_3d against the team's previous 30 days
# Wind (S6)
wind_out_fc   = forecast wind component toward centre field, mph, issue time ≥ 60 min before first pitch
ceiling_demote = roofless park and wind_out_fc >= 10
```

- S7 rule: in the 0.90+ tier an MLB K or outs leg uses `min(model_p, devigged close or Kalshi mid)`.
- S11 and S12 enter as a number in the probability model, capped at ±0.5 point on the leg, never as a veto (the same form CLA-121 chose [R]).
- S11 in shadow from opening day: `ump_k_out` shifts the strikeout mean by `1.0 × ump_k_out` split across the two starters by batters faced, and the game total by `−0.20 × (n + 390) / (n + 9) × ump_k_out` runs, capped at ±0.3 runs [D: half the measured −0.39, for the reason given in 2.9]. It applies to strikeout YES floors and to NO Over tail totals only. Strikeout NO ceilings get no umpire term (2.9: zero).
- Pre-registered tests: S11 outcome-level on 2027 games (section 7). S11 pitch-level, S12 and S13 walk-forward by season on 2023–2026 once pitch-level and reliever archives are restored.

### 5.6 S9, S10, S14

```
S9  cup_game      = game is on the NBA Cup schedule (group or knockout)       # schedule file needed [U]
    cup_blowout   = cup_game and group stage and |closing spread| >= 9
    shadow effect = starter minutes +2.0 in cup_blowout (hypothesis); log only
S10 rule          = rung frequency uses all same-season games (min 30) with add-one smoothing;
                    the location uses an EWMA with half-life 10 games; a count over fewer than 20 games is never a probability
S14 b2b_dressed   = team rest < 1.5 days and player not ruled out; shadow minutes +1.0; log only
```

### 5.7 Prototype (not executed; the `bt_*.py` scripts in section 11 were executed)

```python
def anchor_p(cal_p, bid, ask, quote_age_s):
    """S1: probability used for tiering. Returns (p_use, flag_model_over_market)."""
    if bid is None or ask is None or quote_age_s is None or quote_age_s > 300 or ask - bid > 0.04:
        return cal_p, False                          # 300 s = engine/quote_freshness.py:8
    mid = 0.5 * (bid + ask)
    return min(cal_p, mid), (cal_p - mid) > 0.05

def nfl_wind_flags(roof, wind_fc_mph, forecast_issued_ts, kickoff_ts):
    """S2: returns (wind_cell, ceiling_confirm, floor_block). Fails to 'unknown' with no flags."""
    if roof in ("dome", "closed"):
        return "indoor", False, False
    if roof not in ("outdoors", "open") or wind_fc_mph is None or forecast_issued_ts is None:
        return "unknown", False, False
    if kickoff_ts - forecast_issued_ts < 3600:       # forecast must predate the decision window
        return "unknown", False, False
    cell = "calm" if wind_fc_mph < 10 else "breezy" if wind_fc_mph < 15 else "windy"
    return cell, wind_fc_mph >= 10, wind_fc_mph >= 15

def nhl_role_flags(history):
    """S4: history = earlier games, oldest first, dicts with pp_share and toi (minutes)."""
    if len(history) < 10:
        return False, False
    w = [0.5 ** ((len(history) - 1 - i) / 10.0) for i in range(len(history))]
    dec = lambda k: sum(wi * h[k] for wi, h in zip(w, history)) / sum(w)
    l3 = lambda k: sum(h[k] for h in history[-3:]) / 3.0
    d_pp, d_toi = l3("pp_share") - dec("pp_share"), l3("toi") - dec("toi")
    return (d_pp >= 0.15 or d_toi >= 2.0), (d_pp <= -0.15 or d_toi <= -2.0)

def shadow_p(p_use, bid, ask, sport, family, side, wind=None, role=None):
    """Shadow probability and action. Never used for live sizing or tiering."""
    p, action = p_use, "none"
    if (sport == "nba" and family in ("player_points", "player_assists") and side == "yes"
            and 0.90 <= ask < 0.96 and bid is not None and ask - bid < 0.05):
        p, action = min(p, ask - 0.03), "demote"
    if sport == "nfl" and family == "total" and wind:
        cell, confirm, block = wind
        if side == "no_over" and confirm:
            p, action = min(p + 0.02, 0.97), "prefer"
        if side in ("yes_over", "no_under") and block:
            p, action = p - 0.03, "block"
    if sport == "nhl" and family == "player_points" and role:
        up, down = role
        if (side == "no" and up) or (side == "yes" and down):
            action = "veto_switch_player"            # logged only; the ice-time flag is null at model level (2.8)
    return p, action

def ump_outcome_index(prior_centred_residuals, k):
    """S11: prior_centred_residuals = this umpire's earlier game residuals, each already centred on the
    as-of league mean. k = 390 for strikeouts, 230 for walks. Returns 0.0 with no history."""
    n = len(prior_centred_residuals)
    return sum(prior_centred_residuals) / (n + k) if n else 0.0
```

---

## 6. Shadow-output schema

One JSON line per leg per signal, appended before the game starts and graded afterwards. Proposed path: `research/claude_architect/shadow/cla096_signals.jsonl` [H].

| Field | Type | Meaning |
|---|---|---|
| `ts`, `slate` | string | Write time (UTC) and slate date |
| `sport`, `family`, `side`, `rung` | string, string, string, number | Core sports only; `side` as quoted |
| `leg_ticker`, `game_id`, `player_id` | string | `player_id` null for game legs |
| `venue` | string | `kalshi` or `dabble` |
| `prot` | bool | True on every YES player prop; a YES prop with `prot` false is a logging error |
| `bid`, `ask`, `mid`, `quote_age_s` | number | Side quote at write time |
| `quote_width`, `wide_quote` | number, bool | `ask − bid`; `wide_quote` true at 0.05 or more. Wide rows are written but excluded from every promotion test [R, CLA-125] |
| `forecast_lead_h`, `ump_known_ts` | number, string | Weather forecast lead (S2, S6, S8) and the time the plate umpire was first seen (S11); null elsewhere |
| `cal_p`, `p_use` | number | Production probability and the anchored probability (S1) |
| `signal_id`, `signal_version` | string | `S1` … `S15`, `cla096.1` |
| `feature` | object | Raw inputs, for example `{"wind_fc_mph": 14, "roof": "outdoors"}` |
| `feature_asof_ts` | string | Time the newest input was published; must be earlier than `ts` |
| `flag` | string | `ceiling_confirm`, `floor_block`, `role_up`, `model_over_market`, `demote_cell`, `hold_stale`, `none` |
| `p_shadow`, `action_shadow` | number, string | What the signal would do: `none`, `prefer`, `demote`, `block`, `veto_switch_player`, `hold` |
| `action_live` | string | Always `none` until promoted |
| `replacement_leg` | string | For a veto: the different-player leg chosen instead (never a tighter rung) |
| `y`, `graded_ts`, `void` | 0/1, string, bool | Outcome; protected or voided legs carry `void` true and are scored separately |
| `block_id` | string | Two-week block label used in the promotion test |

Rows with `flag = none` are written too, so the unflagged base rate comes from the same file.

---

## 7. Promotion and demotion criteria

Fixed before any shadow outcome is read. Standard errors are computed twice, clustered by slate date and clustered by game, and the larger one is used: several rungs on one player-game are not independent, and the S3 cell moved from z −3.2 to z −1.9 on that choice alone (section 2.6). Rows with `wide_quote` true are excluded.

| Signal type | Minimum sample | Pass rule | Also required |
|---|---|---|---|
| Veto or block (S2 floor, S4, S5) | 300 flagged legs on 20+ dates | Flagged legs hit at least 2.0 points below unflagged legs in the same sport, family and ask band, z ≤ −2 | Same sign in at least 2 of 3 chronological thirds |
| Demotion of a cell (S3, S6) | 600 new legs in the cell on 25+ dates | Hit minus ask ≤ −1.5 points, z ≤ −2 | Split by `prot`; both halves same sign |
| Probability change (S1, S2 ceiling, S11–S13) | 1,000 scored legs, 200 flagged | Paired Brier gain against `p_use` with a 95% interval above zero; hit within ±1 point of `p_shadow` in every 5-point bin holding 200+ legs | No two-week block worse than baseline by more than 0.0005 Brier |
| Preference only (S2 ceiling while in shadow, S9, S14) | none | May be used as a tie-break between already eligible legs | Probability and tier unchanged |

- **S3 cell is fixed now.** NBA, points or assists, YES, 0.90 ≤ ask < 0.96, width under 0.05. The 336 legs already seen chose the cell and do not count toward the 600; neither do legs dated before 2026-12-27.
- **S4.** The ice-time flag cannot be promoted: it failed at model level. The NO-leg result (55 legs) needs 300 flagged NO legs asked at 0.85+ under the veto rule, scored against the mid. The power-play flag has no test until per-skater power-play time is archived.
- **S11 (2027).** Outcome-level index with the constants in 5.5, fixed now. Pass: on 3,000+ Kalshi strikeout YES floors, the slope of hit-minus-mid on `ump_k_out` is positive with z ≥ 2 by game, the paired Brier gain interval is above zero, and the 2027 strikeout slope in the 2.9 regression is positive. If the 2027 slope is zero again, as in 2026, the strikeout use is dropped and only the totals term stays in shadow.
- **Negative control.** Each test is re-run with the feature shuffled within slate (for umpires: shuffled among games within the season). The shuffled version must show no gain; if it does, the test leaks.
- **Multiple testing.** Fifteen signals are in shadow. A promotion z of 2 on one of fifteen is expected by chance about a third of the time, so each promotion also needs the "same sign in two of three thirds" condition, and no more than two signals are promoted per month.
- **Demotion.** A promoted signal returns to shadow after two consecutive two-week blocks in which its flagged legs fail the pass rule's sign.
- **S2 cannot be promoted on forward data inside one season.** Observed-wind games run about 58 a season [D], fewer by forecast. Promotion of the probability change needs a replay on archived forecasts (200 flagged games). Until then it stays a preference.
- **Referee vetoes already live (section 2.2).** Apply the veto rule in reverse: if, over 300 vetoed legs, the vetoed legs hit within 2.0 points of the passed legs, the veto moves to log-only. The existing three-season NHL table already meets that bar (92.7% against 92.6%) [R].
- **Stakes.** Nothing here changes a dollar stake. If a signal is promoted, the first month runs at the current dollar stake per ticket with no increase.

---

## 8. Leakage checklist (from the threads' own failures and this repo's traps)

1. **Timestamp every feature** and require `feature_asof_ts < ts`. The top-scored thread's "strict" walk-forward still ranked models using same-day results (1r21vru).
2. **No hindsight selection of bins, cells or minimum-game filters.** The NBA crew-chief claim is a minimum-10-games filter applied after the season (section 2.2).
3. **Three windows, not two:** fit, calibrate, evaluate, in time order (1upss5h comments).
4. **Vendor snapshots leak.** A single season-end file inflates effects by four times or more [R, CLA-118, CLA-085]. Rebuild as-of values from game logs.
5. **Observed weather is not forecast weather** (sections 2.3, 3.1).
6. **Grade against the executable ask plus fee**, not the midpoint; most Kalshi "edges" died there (1ylswcs).
7. **Hit rate is not skill** when rungs are mixed (section 2.6). Always report hit minus price.
8. **Count every pick.** One thread's record changed after hidden exclusions were restored (1s66qzz, a soccer thread, cited for the method only).
9. **Cluster by date and by game.** Games on one night share causes, and rungs on one player-game share an outcome; iid standard errors overstate z (sections 2.3, 2.5, 2.6).
10. **Shuffled-feature control** on every promotion test (section 7).
11. **Centre every index on the as-of league mean.** An uncentred umpire index produced a Brier "gain" at z 3.3 that was a level correction and vanished once centred (section 12).
12. **Do not carry a shrinkage constant across measurement levels.** Nine games suits pitch-level umpire metrics; box-score outcomes need 230 to 390 (section 2.9).
13. **Drop wide quotes.** Asks on quotes 5c or wider overstate hit rates [R, CLA-125].

---

## 9. How the standing rules apply to these signals

- **Protected Picks and *PROT.** No signal removes protection. S3 and S4 act on YES props only by demoting or vetoing them; a surviving YES prop still carries *PROT, and the schema records it.
- **Ceiling at its exposure cap.** S4's `role_up` veto and any wind-driven swap choose a different player or game. The schema's `replacement_leg` field makes a tighter-rung substitution visible as an error.
- **Dabble, exactly 16 legs.** The selector covers NBA and NHL only (`research/dabble_tracking/build_dabble16_v2.py:65`, `N_LEGS = 16` at `:79`, six backups at `:80`) and since v2.1 ranks on the market anchor alone (`:574-583`), so S1 is already in force there. A shadow veto must name a backup so the slip stays at 16; a slip is never shipped at 15. The Dabble-relevant signals are S3, S4, S10 and S14.
- **Hit probability over quote EV.** The Kalshi fee and maker findings (M-4) are recorded but not ranked.
- **Six sports only.** Soccer, tennis and UFC material was excluded; the one soccer thread cited (item 8 above) is cited for a method lesson, not a signal.

---

## 10. Not verified, and limits

- **Thread claims.** No web request was made. Every [C] number is as harvested; linked repositories and sites were not opened.
- **Crew chief identity.** I assumed the first official in the ESPN summary is the crew chief. If that is wrong, section 2.2 still tests "first-listed official", and the repo's larger crew test stands on its own.
- **NFL overtime rule date.** I treated 2025 as the first regular season with a guaranteed possession for both teams, following the thread [C, U]. The result (no change) does not depend on the exact year.
- **Wind.** Observed, with large gaps in 2022, 2023 and 2026. Whether the live NFL booster applies any wind rule outside `evaluate_basketball_football_tail_total` was not traced beyond lines 984–1032 [U].
- **MLB.** S11 is measured at box-score level only (section 2.9); S6 and S7 rest on earlier reports plus the 2.9 Kalshi table; S12 and S13 are not measured. Umpire posting times ("1–2 days ahead" in `catalog_notes.md:38`) are unverified, and the parquet does not say when each assignment became known. The 2.9 closing totals stop in August 2025, and its Kalshi legs are 2026 only.
- **MLB umpire, many looks.** Section 2.9 reports more than 40 statistics. Two pass a shuffled-umpire control at p < 0.01; the leg-level contrasts at z 1.4 to 1.8 are hypotheses.
- **NHL role change.** Only the ice-time half was tested, on 49 dates of one season. Box scores hold total ice time, not power-play time.
- **S3.** The cell was widened from "assists at 0.90+" to "points and assists at 0.90–0.96" after seeing the data. Section 7 therefore starts its count from new legs only.
- **NBA Cup.** Schedule dates are not on disk; S9 is a mechanism and a test design only.
- **Protection split.** The tracked panel has no *PROT flag, so S3 could not be split by protection.
- **Sample windows.** Leg-level results cover Dec 3–25, 2026 (14 to 19 dates per sport). The back-to-back leg check has 3 back-to-back dates.
- **`MAX_AGE_HOURS`** in `engine/injury_gate.py:16` is used at `:65` and `:76` (feed fetched within 6 hours and dated the game's Pacific date). Which callers enforce the gate was not traced [U].
- **Rolling-window test** uses a play-by-play extract without minutes; games where a player did not appear are absent.
- **Line numbers** were re-checked on 2026-12-26 between 22:30 and 22:45 PST, and `git diff --stat` on the cited files was empty at that time. Other agents edit these files; re-check before acting.
- **No web request** was made in either pass, although web tools appeared in the session; the program withholds web access for these briefs.

---

## 11. Files written and how to reproduce

All under `research/claude_architect/reports/CLA-096_scripts/`. Run from the repo root with `python3 <script>`; each reads only CSV, JSON, JSONL or parquet files and prints JSON. `bt_mlb_ump.py` needs pyarrow, so run it without `-I`.

| File | Purpose | Output |
|---|---|---|
| `list_core.py`, `show.py` | List and print core-sport threads from `posts.jsonl` | stdout |
| `bt_nfl.py` | NFL referee index, overtime eras, week buckets, rest, wind (section 2.1, 2.4) | `out_nfl.json` |
| `bt_nfl2.py` | NFL wind cells by era, walk-forward wind test, referee thirds at higher rungs (2.1, 2.3) | `out_nfl2.json` |
| `bt_nba_ref.py` | NBA crew-chief residuals against a shuffle null (2.2) | `out_nba_ref.json` |
| `bt_nba_rest_panel.py` | NBA rest on player-games and on real legs; hit minus ask by family and side (2.5, 2.6) | `out_rest_panel.json` |
| `bt_window.py` | Rolling-window comparison (2.7) | `out_window.json` |
| `verify_claims.py` (second pass) | Checks harvest counts and about 130 quoted phrases from 40 threads against `posts.jsonl` | stdout |
| `bt_s3_width.py` (second pass) | NBA YES-floor cell by quote width, date and game clustering, time thirds, ask band; pooled cell and contrasts (2.6) | `out_s3_width.json` |
| `bt_nfl3.py` (second pass) | NFL wind: week-clustered SE, controls for close and cold, outdoor-only, within-season permutation, closing-total bands, floors (2.3) | `out_nfl3.json` |
| `bt_nhl_role.py`, `peek_nhl_box.py` (second pass) | NHL ice-time role flag against the production pmf and against real Kalshi points legs (2.8) | `out_nhl_role.json` |
| `bt_mlb_ump.py`, `peek_ump_parquet.py`, `peek_ump_parquet2.py` (second pass) | MLB outcome-level plate-umpire index: slopes, stability, strikeout rungs, Kalshi legs, totals against the close, shuffled-umpire placebo (2.9) | `out_mlb_ump.json` |
| `splice_section.py`, `section4_second_pass.md` (second pass) | Helper that replaced section 4 of this report, and the text it inserted | none |
| `README.md` (second pass) | Reuse notes: how to run, which parquet files are readable, results and traps. Kept here because the runner's write guard blocks the session memory folder | none |

Inputs reused from earlier briefs: `CLA-033_scripts/pq_2025_26.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-058_scripts/pg2.jsonl`, `CLA-067_scripts/pg.jsonl`, `CLA-078_scripts/nba_2027_ou.jsonl`, `CLA-103_scripts/panel_trk.jsonl`, `CLA-068_scripts/joined.jsonl`, `CLA-120_scripts/kl.jsonl`, `research/nhl/cos050_cos051_2026-12-22/phys/box/*.json`, `research/freebuff_runs/fbq529_work/*.parquet`, and `data/raw/nfl_games.csv`. No database was opened and no file outside the report path and this scripts folder was written.

---

## 12. Second-pass verification log

What was re-checked after the first draft, and what came of it.

| Check | Method | Result |
|---|---|---|
| Tables in 2.1 to 2.7 | Every number compared with the saved `out_*.json`; `bt_window.py` re-run from scratch | Pass. All match; the re-run reproduced the same digits |
| Harvest counts | `verify_claims.py` on `posts.jsonl` | Pass. 5,102 threads, 400 subreddits, sport tags as reported |
| Thread quotes | About 130 phrases from 40 cited threads searched in the harvested text | 38 of 40 threads confirmed. Two failed and were corrected: thread 1kj678m is a "heat index" app with no hot-hand claim, and 1hw38vo warns about same-game leakage but says nothing about log-loss (rows R-19, R-20) |
| Code citations | Each cited file and line re-read | Pass for 29 line citations in 11 files. Three corrected: the NFL feature lines (`models/v2/nfl/v3_features.py:23-31`), the NHL power-play description (decayed minutes at three half-lives, not a share at one), and the Dabble selector (v2.1 already uses the market anchor at `:574-583`) |
| Earlier-report citations | CLA-022, 026, 084, 086, 095, 121 and `nba_ref_results.json` re-read | Pass, with one correction: "684 windy games in 333 weeks" in CLA-086 refers to wind of 15+ across all seasons, not this test's 10+ sample |
| NFL wind z | Re-computed with week clusters, controls and a permutation | The first draft's z ≈ 3.8 was a binomial figure. Week-clustered it is 3.4; the effect holds under every control (2.3). The floor claim was softened |
| NBA assists YES cell | Width filter, two clusterings, time thirds, ask bands, neighbours | Not a wide-quote artefact (258 of 261 legs inside 5c). Weaker by game clustering. Cell redefined and pre-registered (2.6, section 7) |
| Quote-age threshold | Compared with existing gates | The first draft's 10 minutes was looser than the existing 5-minute review gate (`engine/quote_freshness.py:8`). Changed to 5 |
| Umpire shrink constant | Arithmetic against the thread's own sample | The first draft's "1,500 close pitches ≈ 12 games" was wrong (about 41 games). Replaced in 5.5 |
| "MLB cannot be backtested" | Tried the parquet extracts with pyarrow | Wrong for the umpire item. Test run and reported in 2.9 |
| Umpire test, first version | Inspected the index mean | Fail, then fixed. The index was not centred (mean −0.19), so Poisson Brier gains at the 2+ and 3+ rungs (z 3.3 and 2.7) were a level correction. After centring on the as-of league mean the full-weight gains vanished; a shuffled-umpire placebo was added. Only the centred results are reported |
| NHL role change | New test (2.8) | Ice-time half is null at model level; the first draft's rank of 4 was not supported. Moved to 8 |
| Files changed | `git diff --stat` on cited production files | Empty. Nothing outside this report and its scripts folder was written |

Not re-checked: the linked repositories and sites behind the threads (no web access), and the callers of the injury gate.

# CLA-046: MLB historical sharp-book lines and pitcher/batter prop baseline for the 2027 pre-build

## Executive summary

1. **There is no MLB sharp-book history on the box.** `data/odds_api_historical/` holds NBA, NFL, NHL, NCAAB and NCAAF only; there is no `sport=mlb` directory (§1.1). The running harvester is in NHL phase 2 and will reach its phase-2 cap during NCAAB, so MLB will not be pulled under current settings (§5.1).
2. **A usable retail closing-line history does exist locally.** `research/freebuff_runs/fbq530_work/raw/sbr_odds.json` holds open and close moneyline, run line and total from six US retail books, with final scores, for 2021 through 2025-08-16 (11,040 regular-season games). It has no Pinnacle, no alternates, no team totals and no props (§1.2).
3. **That cache has a defect that inflates calibration.** About 3% of games (326 of 11,000) carry in-game prices in the "current line" field; 199 of them sit in September–October 2021. On those games the "close" scores a log loss of 0.460. Left in, they lower the full-sample moneyline log loss from 0.6740 to 0.6673. A filter is specified in §2 and used for every number below.
4. **Retail closing lines are well calibrated on 10,453 clean games** (§3).
   - Moneyline: calibration slope 0.95 (SE 0.05); log loss 0.6740 at the close against 0.6749 at the open and 0.6908 for a constant. No favourite bucket is off by more than 2 SE except one of nine.
   - Totals: the mean result is 0.41 runs above the closing line and the median is exactly on it (the distribution is right-skewed). Overs won 48.7% of non-push games against a de-vigged 49.9% (z = −2.4, driven by 2025).
   - Run line: de-vigged prices are within about 1 point of cover rates on both sides.
5. **MLB game markets supply few 85%+ legs, and all of them are alternates** (§4). Base rates: over with a 4.5-run cushion below the close 88.0%; under with a 6.5-run cushion 91.2%; favourite +3.5 84.8%; a team scoring at least one run 93.4%; a team staying under 8.5 runs 89.4%. No moneyline reaches 80%. None of these has a price history yet, so they are base rates, not edges.
6. **Pitcher strikeout floors are calibrated in the existing walk-forward model but not against a sportsbook.** "Over 1.5 K" rated 95–100% hit 96.8% against 97.2% predicted (n = 6,481 starts). The only K prices on record are Kalshi 2026, where 90c+ asks hit 91.6% against a 92.7c ask. No sportsbook K, outs or batter prop price exists locally (§4.4, §4.5).
7. **Backfill specification** (§5): 2026 first, in three budget levels. Core (2026 game lines with Pinnacle, alternates, team totals, twelve closing prop markets including the K ladder) is about 618k credits. Extended (adds 2025 closing lines and K ladders for 2024–2025) is about 925k. Full is about 1.26M. Eight harvester changes are listed as a proposed change set; none was applied.
8. **A 16-item data-readiness checklist is in §6.** One item is ready, eight are missing or blocked, and seven are not yet built or decided. The two that cannot be recovered later are the forward capture of starters and lineups, and the pre-registration of the 2026 prop panel before it is pulled.

---

- **Author:** Claude Architect, Worker 2. Research and specification only, 2026-12-26 15:48–16:12 PT. No production file edited, no SQLite database opened, no daemon touched, no network call made, nothing committed or pushed, no bet placed.
- **Coordination:** this report extends `CLA-014_mlb_opening_day_2027_blueprint.md` (blockers B2–B4, §2.3, tasks M14-02, M14-03, M14-15, M14-16). It does not restate that architecture. It also uses `cla-031` (K ladder and Kalshi lock-zone prices) and `cla-032` (totals and weather).
- **Tools:** `jq` only. Python and DuckDB were refused in this runner, so no parquet was read. Every computed number comes from JSON or JSONL with the commands in Appendix A.
- **Labels:** **[V]** read or computed by me in this session. **[D]** arithmetic on [V] values. **[C14]**, **[C31]**, **[C32]** taken from the earlier Claude report named, not recomputed. **[P]** assumed input. **[U]** outside fact from memory or repo notes, not verified here (web access was not used). **[H]** proposal.

## 0. Definitions

- **Close** = the last pre-game price. **Open** = the first posted price.
- **De-vig**: proportional. For two-way American prices converted to decimal `a` and `b`, `p = (1/a) / (1/a + 1/b)`.
- **Consensus** = median across books of the de-vigged probability (moneyline), or the modal line with the median de-vigged probability among books at that line (run line, total).
- **Cushion** = distance in runs between an alternate line and the closing main line, in the direction that makes the leg easier.
- **ITT** = implied team total (defined in §4.3).
- **Log loss** uses natural logs. **SE** is the iid binomial or sample standard error unless stated; games on one date are not independent, so true errors are somewhat larger.

## 1. Inventory of local MLB odds history

### 1.1 Odds API historical store [V]

| Item | State at 15:14–15:55 PT |
|---|---|
| Sports on disk under `events/`, `game_snapshots/`, `event_odds/`, `targets/` | `nba`, `ncaab`, `ncaaf`, `nfl`, `nhl`. No `mlb` |
| Harvester status (`manifest.json`) | `running`; 494,056 credits spent (phase 1: 70,772; phase 2: 423,284); 4,505,321 remaining on the API |
| Position (`harvest.log`, 15:55) | Phase 2, NHL 2024-25 game snapshots done (1,767 calls, 1,403 events) |
| MLB probes in `_probes/probes/` | `ev_baseball_mlb.json` (1 event, 2026-10-29), `ev_mlb_sep.json` (15 events, 2026-09-20), `mlb_event.json` (one event's closing props) |

What the three probes establish:

- The historical events endpoint serves MLB 2026 through the last World Series date (Brewers at Rays, 2026-10-29) with 5-minute snapshot spacing.
- The historical event-odds endpoint returned 10 US books for Phillies at Mets, 10.4 minutes before first pitch: FanDuel, Fanatics, MyBookie, BetOnline, DraftKings, Caesars (`williamhill_us`), BetUS, BetMGM, Bovada, BetRivers.
- Nine distinct markets came back: `alternate_spreads`, `alternate_totals`, `pitcher_strikeouts`, `pitcher_outs`, `batter_hits`, `batter_total_bases`, `batter_home_runs`, `batter_rbis`, `batter_runs_scored`. `pitcher_hits_allowed` is in the harvester's list and was not returned by any book.
- Books disagree on the main strikeout line (one starter was 6.5 at four books and 5.5 at BetMGM), and BetRivers posted one-sided "Over" quotes for outs. Main-line-only pulls cannot be compared across books; the ladder is needed.
- The request used `regions=us`, so Pinnacle is absent from every prop and alternate row.

### 1.2 SBR retail cache [V]

`research/freebuff_runs/fbq530_work/raw/sbr_odds.json` (80 MB, written 2026-12-25 by the FBQ-530 study). One record per game per date, 2021-04-01 to 2025-08-16.

| Field | Content |
|---|---|
| Books | bet365, Caesars, DraftKings, FanDuel (each in 99% of games); BetMGM and BetRivers NY (79% and 78%) |
| Markets | Moneyline, run line ("pointspread"), total. Opening and current line for each |
| Outcomes | Final scores and status (extra-inning games flagged) |
| Not present | Pinnacle or any low-margin book, alternates, team totals, first-five lines, props |

Coverage of regular-season games with a final score:

| Season | Games in cache | Share of a 2,430-game season [D] | Books per game | Moneyline overround (median book, mean over games) |
|---|---:|---:|---:|---:|
| 2021 | 2,196 | 90% | 4.0 | 1.038 |
| 2022 | 2,361 | 97% | 5.9 | 1.043 |
| 2023 | 2,389 | 98% | 5.9 | 1.044 |
| 2024 | 2,397 | 99% | 6.0 | 1.045 |
| 2025 (to Aug 16) | 1,697 | 70% | 6.0 | 1.046 |

Another 312 rows have game type "Unknown" (154 in 2021, 157 in 2025 including spring games from February 22) and were excluded. The retail moneyline overround rose from 3.8% to 4.6% over the five seasons.

### 1.3 Other MLB price sources [V unless tagged]

| Source | Content | State |
|---|---|---|
| `research/mlb_specialist/data/` | 2018–2026 closing ML, run line, total at 99.4–100% coverage (SBR archive, an SBR-derived dataset, ESPN core odds); Kalshi 2026 settled markets and candles [C14] | **Empty.** `find` returns no file. Offloaded to Drive on Dec 16 (CLA-014 B1) |
| `research/mlb_specialist/backtests/*.json` | Walk-forward K, outs and batter reliability by rung; Kalshi 2026 taker and maker tests on 1,800–2,500 sampled rungs per series | Present; used in §4.4–4.5 |
| `research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet` | 28,482 `KXMLBKS` rungs with pre-game bid and ask [C31] | Present; parquet, not readable in this runner |
| `research/freebuff_runs/fbq530_work/raw/sched_202{3,4,5}.json` | Stats API schedules with line scores and weather | Present |
| `research/claude_architect/reports/CLA-032_scripts/panel.jsonl` | 2023–2025 games joined to the SBR closing total | Present; built without the §2 filter |
| `data/odds_hist.db`, `data/game_lines.db` | No MLB rows per `research/odds_api_backfill/PLAN.md:17-20` and the FBQ-529 audit | Not opened (SQLite) |

### 1.4 What does not exist anywhere locally

Sharp-book (Pinnacle) MLB lines for any season. Any sportsbook price for pitcher strikeouts, outs, walks, earned runs or any batter prop. Any alternate total, alternate run line or team-total price. Any first-five-innings line. Any MLB game-line history for 2025-08-17 onward, including all of 2026.

## 2. Data-quality finding: in-game prices in the SBR "current line"

### 2.1 Evidence [V]

For finished games the cache's `currentLine` should be the closing price. For a minority it is an in-game price.

| Check on 11,000 regular-season final games with a moneyline | Count |
|---|---:|
| Run line not ±1.5 (values from 2.5 to 9.5) | 121 |
| De-vigged home probability moved more than 12 points open to close | 222 |
| Total moved 2 or more runs open to close | 77 |
| Closing total outside 5 to 14.5 (range in file: 1.5 to 19.5) | 30 |
| **Any flag** | **326 (3.0%)** |
| Flagged games by season, 2021 / 2022 / 2023 / 2024 / 2025 | 207 / 37 / 24 / 29 / 29 |
| Flagged games in September 2021 / October 2021 | 167 of 352 / 32 of 42 |
| Dates with three or more flagged games | 24 (217 flagged games) |

Example rows: 2021-09-15 Cleveland at Minnesota, final 12–3, home "closing" probability 0.265 against 0.506 at the open, run line 8.5. 2021-09-14 Yankees at Baltimore, final 7–2, home probability 0.134 against 0.261, run line 5.5.

| Set | n | Log loss, "close" | Log loss, open |
|---|---:|---:|---:|
| All games | 11,000 | 0.6673 | 0.6738 |
| Flagged games only | 326 | **0.4604** | 0.6454 |
| After game-level flags | 10,674 | 0.6736 | 0.6747 |
| After also dropping the 24 dates and all of Sept–Oct 2021 (**analysis set**) | 10,453 | 0.6740 | 0.6749 |

A pre-game price cannot score 0.46 on any sample of baseball games. The flagged rows are in-game quotes.

### 2.2 Filter used in this report

Keep a game only if all hold: game type `R`; status starts with "Final"; moneyline, run line and total present at open and close; consensus run line is ±1.5; |close − open| of the de-vigged home probability ≤ 0.12; |close − open| of the total < 2; closing total between 5 and 14.5; the date has fewer than three flagged games; the date is outside 2021-09-01 to 2021-10-31.

Sensitivity: tightening the moneyline-move threshold to 0.08, 0.06 and 0.04 gives closing log loss 0.6741, 0.6739 and 0.6742. The result does not depend on the threshold.

Two limits. A small in-game move cannot be told from a pre-game move, so some contamination may remain. The filter also removes genuine large pre-game moves (starter scratches), which makes the cleaned close look slightly worse than the true close. Both effects are small next to the 0.0067 gap the filter removes.

### 2.3 Consequences for earlier work

- `CLA-032_scripts/panel.jsonl` and FBQ-530 take `currentLine // openingLine` without this filter. Their seasons (2023–2025) hold 82 flagged games, 1.3% of the 6,466 rows with lines, so cell means in CLA-032 §3 should move little. Any rerun should apply the filter, and CLA-032's planned confirmation on 2021 must drop September–October 2021.
- The same failure can occur in the Odds API pull. The harvester takes the snapshot 60 seconds before the listed `commence_time`; if a game starts early or the listed time is stale, a live price is stored as the close. Acceptance check A3 in §5.6 covers this.

## 3. Closing-line calibration, 2021–2025 (analysis set, n = 10,453) [V]

### 3.1 Moneyline

| Season | n | Home win rate | Mean closing home p | Log loss, close | Log loss, open | Brier, close |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 1,788 | 0.5447 | 0.5338 | 0.6719 | 0.6730 | 0.2396 |
| 2022 | 2,300 | 0.5330 | 0.5339 | 0.6682 | 0.6684 | 0.2377 |
| 2023 | 2,365 | 0.5239 | 0.5315 | 0.6767 | 0.6779 | 0.2420 |
| 2024 | 2,347 | 0.5232 | 0.5322 | 0.6750 | 0.6761 | 0.2411 |
| 2025 | 1,653 | 0.5554 | 0.5350 | 0.6793 | 0.6803 | 0.2433 |
| **All** | **10,453** | **0.5343** | **0.5331** | **0.6740** | **0.6749** | **0.2406** |

- A constant forecast at the home win rate scores 0.6908. The close removes 0.0168 of log loss. That is the whole information content of an MLB moneyline.
- Close beats open by 0.0009 (paired SE 0.0005). The specialist's check on the offloaded lines gave 0.669–0.674 (`research/mlb_specialist/PLAN.md:77`), the same range.
- Logistic recalibration of the outcome on the closing logit: slope 0.9505 (SE 0.052), intercept +0.011 (SE 0.021). The slope is not distinguishable from 1. For the open: 0.960 (SE 0.054).
- Home teams won 2.0 points more than priced in 2025 (SE about 1.2 points). One season of five; not a finding.

Favourite-side reliability:

| De-vigged favourite p | n | Mean p | Win rate | SE | Home share of favourites |
|---|---:|---:|---:|---:|---:|
| 0.500–0.525 | 1,927 | 0.5124 | 0.5086 | 0.0114 | 58% |
| 0.525–0.550 | 1,603 | 0.5377 | 0.5483 | 0.0124 | 58% |
| 0.550–0.575 | 1,803 | 0.5618 | 0.5674 | 0.0117 | 61% |
| 0.575–0.600 | 1,521 | 0.5882 | 0.5740 | 0.0127 | 63% |
| 0.600–0.625 | 1,203 | 0.6121 | 0.5835 | 0.0142 | 65% |
| 0.625–0.650 | 916 | 0.6366 | 0.6321 | 0.0159 | 72% |
| 0.650–0.700 | 1,051 | 0.6715 | 0.6832 | 0.0144 | 78% |
| 0.700–0.750 | 386 | 0.7171 | 0.7124 | 0.0230 | 92% |
| 0.750 and up | 43 | 0.7640 | 0.7442 | 0.0665 | 95% |

- One bucket of nine (0.600–0.625) is 2.0 SE low. Favourites at 0.60 or more: n = 3,599, mean p 0.6488, won 0.6407 (0.8 points low, 1.0 SE [D]).
- **Only 43 games in five seasons (0.4%) had a favourite at 0.75 or more.** An MLB moneyline cannot be a "safe leg" under any floor of 0.80.

Book comparison (closing log loss on games where all named books quoted):

| Set | n | Consensus | bet365 | Caesars | DraftKings | FanDuel | BetMGM | BetRivers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Four books | 10,340 | 0.6737 | 0.6746 | 0.6736 | 0.6739 | 0.6740 | | |
| Six books | 8,424 | 0.6742 | 0.6750 | 0.6742 | 0.6745 | 0.6746 | 0.6743 | 0.6725 |

- The books are within 0.0025 of each other and the median consensus is as good as the best of the four full-coverage books. No retail book is a "sharp" reference here.
- The books still disagree game by game: the range of de-vigged home probability across the four books averages 2.3 points, with a 90th percentile of 4.4 points. "The closing price" depends on the book, by more than the size of most claimed edges.
- Line moves of 3 points or more (2,130 games, 20%): when the price moved toward the home team (n = 1,334; 0.521 to 0.565) the home team won 0.568. When it moved away (n = 796; 0.523 to 0.479) the home team won 0.499 (1.1 SE above the close [D]). The close is the better forecast in both directions.

### 3.2 Totals

| Season | n | Mean close | Mean runs | Runs − close (SE) | Push | Over, ex-push | De-vigged p(over) | MAE close | MAE open |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2021 | 1,788 | 8.65 | 9.08 | +0.42 (0.11) | 4.3% | 49.0% | 49.9% | 3.453 | 3.481 |
| 2022 | 2,300 | 8.21 | 8.58 | +0.36 (0.09) | 4.4% | 48.1% | 49.9% | 3.324 | 3.333 |
| 2023 | 2,365 | 8.74 | 9.21 | +0.47 (0.09) | 3.6% | 49.7% | 49.9% | 3.563 | 3.575 |
| 2024 | 2,347 | 8.33 | 8.79 | +0.46 (0.09) | 3.9% | 49.6% | 49.9% | 3.336 | 3.372 |
| 2025 | 1,653 | 8.41 | 8.69 | +0.28 (0.11) | 4.1% | 46.8% | 49.9% | 3.530 | 3.563 |
| **All** | **10,453** | **8.46** | **8.87** | **+0.41 (0.04)** | **4.0%** | **48.7%** | **49.9%** | **3.435** | **3.458** |

- **The closing total is a median, not a mean.** Results average 0.41 runs above it; the median result is exactly on it; the residual SD is 4.39 runs. 11.3% of games reach 15 or more runs and 10.1% finish with 3 or fewer. Any model that anchors a run distribution on the market total must match the median (or the over probability), then add the skew. Matching the mean to the line gives a distribution 0.4 runs too low. This is the size of error CLA-014's M-ANC arm (§3.5) avoids by solving on P(over).
- Overs won 48.7% of 10,033 non-push games against a de-vigged 49.9%: 1.2 points low, z = −2.4 [D]. 2025 alone is 3.1 points low (n = 1,585). This is one look of many in this report and is not strong enough to act on, but it argues against any default lean to overs.
- The close beats the open by 0.023 runs of mean absolute error. Where the total moved up (n = 2,263) the result averaged 1.07 runs above the open and 0.50 above the close; where it moved down (n = 2,812), −0.14 against the open and +0.43 against the close. After the move the residual is the same in both groups.

By de-vigged price at the consensus line:

| p(over) band | n | Mean p | Over rate | SE |
|---|---:|---:|---:|---:|
| under 0.48 | 1,170 | 0.4766 | 0.4581 | 0.0146 |
| 0.48–0.50 | 3,503 | 0.4892 | 0.4787 | 0.0084 |
| 0.50–0.52 | 4,344 | 0.5076 | 0.4929 | 0.0076 |
| 0.52 and up | 1,016 | 0.5227 | 0.5266 | 0.0157 |

The juice on a total carries information (the over rate rises 6.9 points across the bands) and the level sits about 1 point low in three of four bands.

By closing line:

| Line | n | Over | Under | Push | Runs − line |
|---|---:|---:|---:|---:|---:|
| 7 or less | 818 | 45.5% | 43.9% | 10.6% | +0.54 |
| 7.5 | 1,724 | 49.7% | 50.3% | 0 | +0.61 |
| 8 | 1,795 | 44.1% | 48.5% | 7.4% | +0.39 |
| 8.5 | 2,630 | 49.2% | 50.8% | 0 | +0.37 |
| 9 | 1,733 | 41.8% | 48.4% | 9.8% | +0.12 |
| 9.5 | 935 | 49.6% | 50.4% | 0 | +0.49 |
| 10 or more | 818 | 47.2% | 49.0% | 3.8% | +0.52 |

Integer lines push 7–10% of the time (9 is the most common total after 7 [C32 §3.5]). A Kalshi-style "over 8.5" rung has no push; a book line of 9 does. Map every line to an integer threshold before comparing venues.

### 3.3 Run line (±1.5)

| De-vigged p(home covers) | n | Mean p | Cover rate | SE | Home is −1.5 |
|---|---:|---:|---:|---:|---:|
| under 0.36 | 405 | 0.3518 | 0.3160 | 0.0231 | 99% |
| 0.36–0.40 | 1,827 | 0.3801 | 0.3673 | 0.0113 | 99% |
| 0.40–0.44 | 1,655 | 0.4196 | 0.4048 | 0.0121 | 93% |
| 0.44–0.50 | 1,829 | 0.4689 | 0.4768 | 0.0117 | 72% |
| 0.50–0.56 | 1,972 | 0.5283 | 0.5512 | 0.0112 | 37% |
| 0.56–0.60 | 1,512 | 0.5816 | 0.5642 | 0.0128 | 10% |
| 0.60–0.64 | 1,190 | 0.6171 | 0.6101 | 0.0141 | 3% |
| 0.64 and up | 63 | 0.6452 | 0.6349 | 0.0607 | 5% |

- Home −1.5 (n = 5,983): priced 0.4315, covered 0.4217 (1.0 point low, 1.5 SE). Home +1.5 (n = 4,470): priced 0.5600, covered 0.5647. Log loss 0.6763. The run line is calibrated to about a point, with a mild tilt against the plus-money −1.5 side.
- 28.4% of games are decided by one run. That mass is what the ±1.5 line trades.
- The best main-line run-line leg (+1.5 on the underdog side) tops out near 0.64. It is not an 80% leg either.

## 4. Baselines for safe MLB legs

Everything in §4.1–4.3 is a **base rate conditional on the closing main line**. No price exists locally for any of these legs, so nothing here is a calibration of a price or a claim of edge. The Odds API alternates in §5 supply the prices.

### 4.1 Alternate totals by cushion [V]

Hit rate of "over (close − cushion)" and "under (close + cushion)". Half-point closes take integer cushions; integer closes take half cushions, so no row has pushes.

| Cushion (runs) | n | Over hits | Over, by season (2021→2025) | Under hits | Under, by season |
|---:|---:|---:|---|---:|---|
| 2 | 5,807 | 68.2% | 68.4 / 68.8 / 68.1 / 69.7 / 65.2 | 68.1% | 69.6 / 69.7 / 67.0 / 67.2 / 67.1 |
| 3 | 5,807 | 77.3% | 77.1 / 77.9 / 77.3 / 78.4 / 75.2 | 74.9% | 76.5 / 76.0 / 73.2 / 74.8 / 74.4 |
| 3.5 | 4,646 | 80.7% | 80.4 / 80.7 / 80.3 / 82.4 / 79.1 | 78.4% | 78.5 / 79.8 / 76.2 / 78.7 / 78.8 |
| 4 | 5,807 | 85.6% | 85.1 / 86.4 / 85.1 / 86.2 / 84.6 | 80.5% | 82.0 / 81.9 / 79.1 / 79.8 / 80.0 |
| 4.5 | 4,646 | 88.0% | 88.3 / 88.4 / 86.8 / 89.5 / 86.6 | 83.6% | 82.4 / 84.7 / 81.9 / 84.4 / 84.7 |
| 5 | 5,807 | 91.6% | 91.0 / 92.8 / 90.3 / 92.4 / 91.0 | 85.1% | 86.0 / 85.1 / 84.3 / 85.3 / 85.2 |
| 5.5 | 4,646 | 93.7% | | 87.9% | |
| 6 | 5,807 | 96.1% | | 88.8% | |
| 6.5 | 4,646 | 97.4% | | 91.2% | |
| 7.5 | 4,646 | 99.0% | | 93.6% | |
| 8 | 5,807 | 99.8% | | 93.9% | |

- SEs are 0.4–0.6 points per pooled row [D]. The season spread at a fixed cushion is about 3 points, which is larger than sampling error alone would give; treat ±2 points as the season-level uncertainty of any rung.
- **The two sides are not symmetric.** At a 5-run cushion the over hits 91.6% and the under 85.1%. The right tail is fat (§3.2). To match an over's hit rate an under needs 1 more run of cushion at 85%, 1.5 more at 91% and 2 more at 94%.
- **Cushion is worth more at low totals.** At 4.5 runs, the over hits 92.3% when the close is 7.5 or less (n = 635), 88.8% at 8–8.5 and 86.2% at 9 or more. Unders show no such gradient (84.3%, 83.3%, 83.6%). An over rung should be defined by its absolute threshold as well as its distance.
- This agrees with CLA-032 §3.5, which found that neither side reaches 85% within 4 rungs of the line on 2023–2025, and extends the ladder to where 85–95% legs begin.

### 4.2 Alternate run lines [V]

"Favourite" is the side with closing de-vigged p ≥ 0.5.

| Favourite | Strength | n | Wins | −1.5 | +1.5 | +2.5 | +3.5 | Dog +2.5 | Dog +3.5 | Dog +4.5 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Home | 0.50–0.55 | 2,049 | 53.0% | 34.4% | 64.0% | 73.5% | 80.2% | 75.1% | 82.3% | 87.6% |
| Home | 0.55–0.60 | 2,047 | 56.7% | 38.5% | 68.2% | 77.2% | 83.6% | 70.9% | 77.8% | 85.0% |
| Home | 0.60–0.65 | 1,443 | 60.6% | 44.6% | 72.0% | 80.0% | 85.9% | 65.6% | 74.6% | 81.5% |
| Home | 0.65 and up | 1,210 | 70.3% | 53.1% | 78.4% | 85.0% | 89.1% | 58.4% | 68.5% | 77.3% |
| Away | 0.50–0.55 | 1,481 | 52.2% | 41.0% | 69.5% | 78.4% | 83.7% | 68.3% | 77.0% | 83.7% |
| Away | 0.55–0.60 | 1,277 | 57.6% | 44.8% | 73.6% | 81.4% | 86.8% | 64.6% | 73.1% | 80.7% |
| Away | 0.60–0.65 | 676 | 60.2% | 47.9% | 77.7% | 84.9% | 90.5% | 61.2% | 70.6% | 79.6% |
| Away | 0.65 and up | 270 | 64.8% | 54.8% | 75.9% | 81.9% | 87.0% | 56.3% | 64.8% | 70.0% |
| **All** | | **10,453** | **58.0%** | **42.4%** | **70.7%** | **79.1%** | **84.8%** | **67.4%** | **75.7%** | **82.7%** |

- **Side matters as much as strength.** A home team that leads after eight and a half innings does not bat again, so home wins are by smaller margins. At equal moneyline strength an away favourite covers −1.5 more often than a home favourite: by 6.6 and 6.3 points in the two weaker bands (41.0% against 34.4% in the first) and by 3.3 and 1.7 points in the two stronger ones. An away underdog covers +2.5 to +4.5 about 4–7 points more often than a home underdog when the favourite is under 0.60. Any alternate-run-line model needs a home/away term in the margin distribution, not only a win probability.
- 85%+ legs here: favourite +3.5 for favourites at 0.60 or more; home favourite at 0.65 or more with +2.5; away underdog +4.5 against a home favourite under 0.60.
- By season the pooled favourite +2.5 rate ran 79.3 / 80.8 / 78.6 / 78.3 / 78.2% and underdog +3.5 ran 74.7 / 75.8 / 74.9 / 76.3 / 76.7%.

### 4.3 Team totals by implied team total [V]

No team-total price exists locally. ITT is derived from the two main lines: `ITT = total/2 ± b·(p_home − 0.5)/2`, with `b = 9.42` runs of margin per unit of home win probability, fitted through the origin on this sample. Home teams averaged 4.47 runs and away teams 4.40.

| ITT bucket | Team-games | Mean ITT | Mean runs | ≥ 1 run | ≥ 2 | ≥ 3 | ≤ 6 | ≤ 7 | ≤ 8 | ≤ 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 3.25 | 1,468 | 3.00 | 3.31 | 88.4% | 72.8% | 55.1% | 88.3% | 92.2% | 95.0% | 97.3% |
| 3.25–3.75 | 3,587 | 3.53 | 3.72 | 90.4% | 76.9% | 61.2% | 84.7% | 89.5% | 93.5% | 95.9% |
| 3.75–4.25 | 5,822 | 4.01 | 4.23 | 92.8% | 80.9% | 67.2% | 79.7% | 85.6% | 90.4% | 93.9% |
| 4.25–4.75 | 5,497 | 4.48 | 4.65 | 94.7% | 84.9% | 73.0% | 75.4% | 83.4% | 88.3% | 92.2% |
| 4.75–5.25 | 3,113 | 4.96 | 5.16 | 96.3% | 88.9% | 77.8% | 70.7% | 79.5% | 86.1% | 89.8% |
| 5.25–5.75 | 1,000 | 5.45 | 5.64 | 96.4% | 90.1% | 81.2% | 65.1% | 73.9% | 81.5% | 86.1% |
| 5.75 and up | 419 | 6.12 | 6.26 | 99.1% | 95.5% | 86.9% | 59.2% | 68.7% | 75.9% | 81.9% |
| **All** | **20,906** | **4.23** | **4.44** | **93.4%** | **82.6%** | **69.5%** | **77.6%** | **84.3%** | **89.4%** | **92.8%** |

- Mean runs exceed the derived ITT by about 0.2 in every bucket: the same median-against-mean gap as §3.2, split across two teams. A market team-total line should be read as a median.
- "Team over 0.5 runs" is the highest-probability MLB game-market leg (93.4% overall; a shutout happens in 6.6% of team-games). It reaches 96%+ only when the ITT is 4.75 or more.
- "Team under 8.5" hits 89.4% overall and 93.5–95.0% when the ITT is under 3.75.
- By season the pooled rates moved by 1–3 points: ≥ 1 run 94.0 / 93.1 / 93.6 / 93.5 / 92.8%; ≥ 2 runs 83.6 / 81.7 / 83.9 / 82.8 / 80.9%; ≤ 8 runs 89.2 / 90.2 / 88.6 / 89.4 / 89.4%.
- CLA-014 §1.2 notes that simple count models were over-confident by 5.6 points on "team 3+ runs" in the 70–90% band (R27807). The table above gives the empirical target such a model must hit by ITT.

### 4.4 Pitcher strikeout and outs floors

No sportsbook price exists, so the baseline has three parts: the realised rate, the existing model's reliability, and Kalshi 2026 prices.

**Realised rates, all starts, 2024 / 2025 / 2026** [C14 §4.1]: K ≥ 2: 91.6 / 92.1 / 90.6%. K ≥ 3: 81.6 / 81.1 / 80.0%. K ≥ 4: 68.0 / 67.3 / 65.8%. Outs ≥ 10: 90.8 / 90.8 / 87.9%. Outs ≥ 12: 86.9 / 87.2 / 83.9%. Every floor fell in 2026.

**Model reliability per rung** (walk-forward LightGBM `raw_v2`, test seasons 2024–2026 pooled; one row per start within a rung) [V, `k_outs_results_raw_v2.json`]:

| Rung | Model band | Starts | Predicted | Actual | Gap | SE [D] |
|---|---|---:|---:|---:|---:|---:|
| K ≥ 2 (over 1.5) | 85–90 | 1,974 | 87.92% | 88.45% | +0.5 | 0.7 |
| K ≥ 2 | 90–95 | 4,746 | 92.82% | 92.69% | −0.1 | 0.4 |
| K ≥ 2 | 95–100 | 6,481 | 97.17% | 96.83% | −0.3 | 0.2 |
| K ≥ 3 (over 2.5) | 85–90 | 2,878 | 87.57% | 87.56% | 0.0 | 0.6 |
| K ≥ 3 | 90–95 | 3,077 | 92.48% | 91.48% | **−1.0** | 0.5 |
| K ≥ 3 | 95–100 | 1,432 | 96.43% | 96.16% | −0.3 | 0.5 |
| K ≥ 4 (over 3.5) | 85–90 | 1,526 | 87.46% | 87.22% | −0.2 | 0.9 |
| K ≥ 4 | 90–95 | 965 | 92.20% | 93.06% | +0.9 | 0.8 |
| Outs ≥ 10 (over 9.5) | 90–95 | 6,091 | 93.05% | 93.43% | +0.4 | 0.3 |
| Outs ≥ 10 | 95–100 | 6,029 | 96.51% | 95.75% | **−0.8** | 0.3 |
| Outs ≥ 12 (over 11.5) | 90–95 | 6,250 | 92.61% | 92.19% | −0.4 | 0.3 |
| Outs ≥ 12 | 95–100 | 2,270 | 96.11% | 95.68% | −0.4 | 0.4 |

- The floors are calibrated to within a point. Two cells are 2 SE or more over-confident: K ≥ 3 at 90–95% and outs ≥ 10 at 95–100%. CLA-031 §3.2 pooled these rungs and reached the same reading; its §4 attributes the outs gap to early exits, which rose from 9.2% to 12.2% of starts in 2026.
- The model uses the realised lineup, observed weather and the realised umpire (CLA-014 A1–A3), so these are close-time numbers.
- A strikeout floor is a bet that the starter stays in the game (CLA-014 §4.3). The safe supply is large: 6,481 of 14,836 starts (44%) had "over 1.5 K" rated 95% or more.

**Kalshi 2026, first-pitch prices** (sampled rungs) [V for the JSON values; bucket table C31 §3.3]:

| Series | Rungs | Buy every YES: cost, P/L (SE) | Buy every NO: cost, P/L (SE) | YES cost + NO cost − 1 [D] |
|---|---:|---|---|---:|
| `KXMLBKS` strikeouts | 2,462 | 0.471, −2.3c (0.9) | 0.587, −3.4c (0.9) | 5.8c |
| `KXMLBOUTS` outs | 2,237 | 0.527, −3.1c (1.0) | 0.545, −4.1c (1.0) | 7.2c |
| `KXMLBHIT` hits | 1,827 | 0.309, −2.0c (0.9) | 0.748, −3.7c (0.9) | 5.7c |
| `KXMLBTB` total bases | 1,862 | 0.234, −3.3c (0.9) | 0.840, −4.2c (0.9) | 7.4c |
| `KXMLBHR` home runs | 1,940 | 0.083, −2.0c (0.5) | 0.948, −1.2c (0.5) | 3.2c |
| `KXMLBHRR` hits+runs+RBI | 1,964 | 0.366, −2.5c (1.0) | 0.731, −7.2c (1.0) | 9.7c |

Costs are as stored by the specialist, which reports them as ask plus taker fee (`backtests/REPORT.md:73-75`). The last column is the all-in round trip: a leg must beat the opposite side by that much before it is worth taking. In the K lock zone, YES asks of 90c or more hit 91.6% against a mean ask of 92.7c (n = 237), and 70–90c asks hit 78.6% against 80.5c (n = 472) [C31]. Kalshi outs asks sit at 30–70c, so outs floors exist only on pick'em boards [C14 §4.4].

### 4.5 Batter tails [V, `batter_results_v1.json`, pooled 2024–2026]

Safe batter legs are NO-side tails (CLA-014 §5.1). Model reliability where the model puts the YES probability under 20%:

| NO leg | Model P(YES) band | Batter-games | Predicted NO | Actual NO | Gap |
|---|---|---:|---:|---:|---:|
| NO home run | 0–10% | 52,418 | 93.1% | 92.9% | −0.2 |
| NO home run | 10–20% | 71,414 | 86.1% | 86.5% | +0.4 |
| NO 2+ hits | 10–20% | 49,501 | 83.6% | 83.8% | +0.2 |
| NO 2+ hits | 0–10% | 1,398 | 91.9% | 90.2% | **−1.7** |
| NO 3+ hits | 0–10% | 129,829 | 95.5% | 95.5% | 0.0 |
| NO 3+ total bases | 10–20% | 57,227 | 83.8% | 84.1% | +0.3 |
| NO 3+ total bases | 0–10% | 3,048 | 91.6% | 90.5% | **−1.2** |
| NO 4+ total bases | 0–10% | 25,117 | 92.2% | 92.0% | −0.2 |
| NO 4+ total bases | 10–20% | 86,507 | 85.3% | 85.7% | +0.4 |
| NO 5+ total bases | 0–10% | 108,970 | 94.0% | 94.1% | +0.1 |
| NO 4+ H+R+RBI | 10–20% | 84,013 | 84.7% | 84.7% | 0.0 |
| NO 4+ H+R+RBI | 0–10% | 9,308 | 91.7% | 90.8% | **−0.9** |
| NO 5+ H+R+RBI | 0–10% | 73,618 | 92.9% | 92.8% | −0.1 |

- Large cells are calibrated to within half a point.
- The three bold cells share a pattern: the model rates the event under 10% in a market whose base rate is 17–22%, the cell is small, and it runs 0.9–1.7 points over-confident (2–3 SE [D]). That is selection on an extreme forecast. Apply the CLA-014 A8 shrink to any batter NO leg rated more than about 8 points above its market base rate.
- The only YES-side cell with volume, "1+ H+R+RBI" at 80–100%, hit 80.5% against 81.9% predicted (n = 3,780).
- This model uses the confirmed lineup and the closing total (CLA-014 A3, A4). Every MLB low-count NO series is quarantined under CoS-094 until the audit in CLA-014 §7.3 is run.

### 4.6 Where 85%+ MLB legs come from

| Family | Leg | Base rate | Price history today | After backfill |
|---|---|---:|---|---|
| Pitcher | Over 1.5 K, model ≥ 95% | 96.8% | Kalshi 2026 sample only | Sportsbook ladder, 2024–2026 |
| Pitcher | Over 9.5 outs, model ≥ 95% | 95.8% | None in the lock zone | Main line only; ladder if offered |
| Batter | NO home run, model ≤ 10% | 92.9% | Kalshi 2026 sample | Sportsbook 2026 |
| Batter | NO 3+ hits / NO 5+ total bases | 95.5% / 94.1% | Kalshi 2026 sample | Alternates if pulled (Full level) |
| Team total | Over 0.5 runs | 93.4% | None | `team_totals`, `alternate_team_totals` |
| Team total | Under 8.5, ITT under 3.75 | 93.5–95.0% | None | Same |
| Alt total | Over, cushion ≥ 4.5 | 88.0%+ | None | `alternate_totals` |
| Alt total | Under, cushion ≥ 6.5 | 91.2%+ | None | `alternate_totals` |
| Alt run line | Favourite (≥ 0.60) +3.5 | 86–90% | None | `alternate_spreads` |
| Moneyline, ±1.5 run line, main total | None reaches 80% | | SBR retail 2021–2025 | Pinnacle 2024–2026 |

## 5. Backfill specification

### 5.1 Why MLB will not be pulled under current settings [V for the mechanism, D for sizes]

- The run was started with `sports=['nba','nfl','nhl','ncaab','ncaaf','mlb']`, phases 1–3 (`harvest.log`, first line). Phase 2 walks sports in that order (`harvest_historical_odds.py:508-516`). MLB is last and is skipped in phase 1 (`:498-499`).
- Phase 2 has spent 423,284 of its 1,000,000 cap on NBA (310,776 for 3,039 events, 102 per event) and NFL (112,508 for 801 events, 140 per event).
- NHL 2024-25 game snapshots alone were 1,767 calls at 60 credits, about 106k. Three NHL windows will cost about 315k [D on P event counts], taking phase 2 to about 740k.
- NCAAB cost 68 credits per event in phase 1 (25,314 for 373 events). One full season is several thousand events [P], more than the roughly 260k that will be left. The cap is reached in the first NCAAB season.
- A cap raises `BudgetStop`, which ends the whole run (`:562-564`). NCAAF, MLB and all of phase 3 do not start. This confirms CLA-014 B2 with current numbers.

### 5.2 Cost model for MLB [V inputs, D totals]

| Input | Value | Source |
|---|---|---|
| Featured-market snapshot (`h2h,spreads,totals`, regions `us,eu`) | 60 credits per call | `PLAN.md:9`; NBA measured 249,180 / 4,153 |
| Event odds | 10 credits per market returned per region; nothing for markets not offered | `PLAN.md:10`, harvester header `:17-18` |
| Unique scheduled start times per regular season | 1,746 / 1,781 / 1,803 (2023 / 2024 / 2025), 0.73 per game | Stats API schedule cache |
| Events per season window, with postseason | about 2,475 | [P] |
| Markets returned at the close with the current list | 9 of 10, so 90 credits | `mlb_event.json` probe |

The harvester takes one snapshot per role per distinct start time. MLB start times are more staggered than NBA's (the probe day had 12 distinct times for 15 games), so MLB costs more per game than NBA.

| Component | Calls or events | Credits per season |
|---|---:|---:|
| Game lines, open + close, `us,eu` | about 3,640 calls | 219k |
| Game lines, close only | about 1,820 calls | 109k |
| Closing alternates, 2 markets | 2,475 events × 20 | 49.5k |
| Closing props, current 10-market list | 2,475 × 90 | 223k |

**As coded, the MLB plan costs about 1.03M credits** (three seasons of phase 2 at about 268k each, plus 223k for 2026 props). CLA-014 estimated 0.64–0.76M for phase 2; the measured start-time count puts it nearer 0.80M.

### 5.3 What to pull, in priority order [H]

Endpoints: `GET /v4/historical/sports/baseball_mlb/events` (discovery), `GET /v4/historical/sports/baseball_mlb/odds` (featured markets by snapshot), `GET /v4/historical/sports/baseball_mlb/events/{id}/odds` (props, alternates, team totals). Market keys marked † are from memory and must pass the probe in §5.4 before a season is requested.

| Tier | Date range (commence, UTC) | Endpoint and snapshot | Markets | Regions | Credits |
|---|---|---|---|---|---:|
| T0 | Three 2026 dates (April, July, September) | Probes, §5.4 | One key per request | `us`; one `us,eu` | ≤ 3k |
| T1a | 2026-03-15 to 2026-11-05 | `/odds` at open (T−24h) and close (T−60s) | `h2h`, `spreads`, `totals` | `us,eu` | 219k |
| T1b | Same | Event odds at close | `alternate_spreads`, `alternate_totals`, `team_totals`†, `alternate_team_totals`† | `us` | 99k |
| T2 | Same | Event odds at close | `pitcher_strikeouts`, `pitcher_strikeouts_alternate`†, `pitcher_outs`, `pitcher_hits_allowed`, `pitcher_walks`†, `pitcher_earned_runs`†, `batter_hits`, `batter_total_bases`, `batter_home_runs`, `batter_hits_runs_rbis`†, `batter_rbis`, `batter_runs_scored` | `us` | ≤ 297k |
| T3a | 2025-03-15 to 2025-11-05 | `/odds` at close only; event odds at close | `h2h`, `spreads`, `totals`; `alternate_spreads`, `alternate_totals` | `us,eu`; `us` | 158.5k |
| T4 | 2024-03-15 to 2025-11-05 | Event odds at close | `pitcher_strikeouts`, `pitcher_strikeouts_alternate`†, `pitcher_outs` | `us` | 148.5k |
| T2b | 2026 window | Event odds at close | `batter_hits_alternate`†, `batter_total_bases_alternate`†, `batter_home_runs_alternate`† | `us` | 74k |
| T3b | 2024-03-15 to 2024-11-05 | As T3a | As T3a | | 158.5k |
| T5 | 2026 window | Event odds at T−6h, falling back to T−3h | `pitcher_strikeouts`, `pitcher_strikeouts_alternate`†, `batter_hits`, `batter_total_bases` | `us` | 99k |

| Level | Tiers | Credits [D] | What it buys |
|---|---|---:|---|
| **Core** | T0, T1a, T1b, T2 | **618k** | A Pinnacle-anchored 2026 game-line panel; prices for every safe-leg family in §4.6; the one-look 2026 prop panel CLA-014 needs for M14-16 |
| **Extended** | + T3a, T4 | **925k** | A second season of sharp closes and alternates; a three-season sportsbook K-floor panel across the 2026 early-exit shift |
| **Full** | + T2b, T3b, T5 | **1,256k** | Batter NO-tail ladders; a third season; an early snapshot for closing-line-value work |

Why this order:

- **2026 first.** It is the only season with Kalshi prices and the season nearest the 2027 regime. The harvester lists MLB seasons oldest first (`:51`).
- **Alternates and team totals before more main-line seasons.** §3 already calibrates main lines on 10,453 games. The safe-leg families of §4 have no price at all.
- **The K ladder for three seasons.** Starter length fell in 2026 [C14, C31]. Whether sportsbook K floors priced that shift can only be seen across seasons. Prop history begins 2023-05-03 (`PLAN.md:13`), so 2024 is the earliest full season.
- **Open snapshots for 2026 only.** SBR already has retail open and close for 2021–2025.

Sample sizes. A 2-point Wilson half-width needs 1,225 independent legs at p = 0.85 and 864 at 0.90 [C14 §7.2]. One season gives about 4,900 starts, 2,430 games and 4,860 team-games, so each Core family reaches that precision in its main bucket from 2026 alone. Count starts and games, not rungs.

Fit against the allowance [D]. API remaining 4,505,321, less the 576,716 left under the phase-2 cap, less the 1,500,000 floor, leaves about 2.43M. The harvester's own `--max-spend` of 2,400,000 leaves about 1.33M after phase 2 completes. Core fits under both. Core plus the planned 1.15M of phase-3 props for the other sports needs `--max-spend` raised by about 0.44M and still clears the floor. Full plus that phase 3 clears the floor by only about 22k, so the last tiers should wait for the next monthly allowance. The reset date is not recorded in the repo [U].

A possible halving of T1a and T3: the repo's Odds API notes say the `bookmakers` parameter overrides `regions` and bills each started group of ten books as one region (`research/FREE_ODDS_SOURCES.md:241`). Requesting `pinnacle` plus nine US books by name would then cost 30 per snapshot. That note covers the live endpoints; whether the historical endpoints bill the same way is unverified [U] and is probe P5.

### 5.4 Tier-0 probes (run before any season) [H]

| # | Probe | Pass condition | Decides |
|---|---|---|---|
| P1 | Each † key alone on one 2026 event at the close | HTTP 200 and at least one book returns it | Which keys enter T1b, T2, T2b, T4 |
| P2 | `pitcher_hits_allowed` on three dates | Returned on at least one | Keep or drop the key |
| P3 | `pitcher_strikeouts` with `regions=us,eu` on three dates | Pinnacle rows present | Whether a sharp K anchor exists at all |
| P4 | `pitcher_strikeouts`, `batter_hits` at T−12h, T−6h, T−3h, T−1h for five events | First time at which three or more books quote | Snapshot time for T5 |
| P5 | `/odds` with `bookmakers=pinnacle,draftkings,fanduel,betmgm,williamhill_us,bovada,betonlineag,betrivers,fanatics,espnbet` | `x-requests-last` shows 30, and Pinnacle is present | Whether T1a and T3 cost half |
| P6 | One 2024 and one 2025 event for the T4 keys | Ladder present | Whether T4 is worth running |
| P7 | A doubleheader date | Two event ids with distinct start times | Mapping rule for M14-15 |

Log the cost header for every probe. A key that is not offered costs nothing (`PLAN.md:10`); an invalid key may fail the whole request, which is why P1 sends one key at a time.

### 5.5 Harvester changes (proposed change set; nothing was edited)

| # | Where | Change |
|---|---|---|
| H1 | Invocation | Run MLB alone after the current run exits: `--sports mlb --phases 2,3`. Phase spend appears to be cumulative across runs (`phase_spent`, `:141`), so set `--phase-caps` above what is already spent; confirm before launch |
| H2 | `SEASONS["mlb"]`, `:51` | 2026 first |
| H3 | `PROPS_CLOSE["mlb"]`, `:65-66` | Add the keys that pass P1. Remove `alternate_spreads` and `alternate_totals` from the phase-3 list, because phase 2 already fetches them as `close_alts` (`:515`); as coded they are paid for twice, about 49.5k per season |
| H4 | `PHASE3_SEASONS["mlb"]`, `:82` | Add 2024 and 2025 with the three-key K list (T4) |
| H5 | `event_odds`, `:395` | `regions` is fixed to `us`, so Pinnacle never appears in props or alternates. Add an optional `bookmakers` list if P3 or P5 passes |
| H6 | `run_phase2`, `:512` | Allow a close-only role list for T3 |
| H7 | `PROPS_OPEN["mlb"]`, `:74`, and the candidate walk, `:389` | The walk from T−24h keeps going while a response has rows but no props (`:407-411`), and each such response is billed for the alternates it returned. For MLB start at T−6h and drop the two alternates from the open list |
| H8 | Flattened rows | Keep `book_last_update` (already a column, `:423-424`) and use it in check A3 |

### 5.6 Acceptance checks when the data lands [H]

| # | Check | Pass |
|---|---|---|
| A1 | `events/sport=mlb` row count per season | Within 1% of the Stats API schedule, postseason included |
| A2 | Pinnacle coverage at the close | At least 95% of regular-season events |
| A3 | No in-game prices | Under 1.5% of events move more than 12 points of de-vigged home probability open to close; no main `spreads` line other than ±1.5; no quote with `book_last_update` after the Stats API first-pitch time |
| A4 | Reproduce §3 on the 2024–2025 overlap | US-book consensus log loss within 0.003 of 0.6750 (2024) and 0.6793 (2025); push rate on totals 3.5–4.5% |
| A5 | Props | A two-sided K main line from three or more books for at least 90% of starts; one-sided rows flagged, not de-vigged |
| A6 | Mapping to `game_pk` | At least 99% of regular-season events; doubleheaders by start order (CLA-014 §2.3) |
| A7 | Secrets | No key in any file, log or manifest |

### 5.7 Pre-registered first look at the 2026 panel

CLA-014 B4 requires a hashed PREREG before the MLB prop files exist. The following belongs in it so that the first read of the panel is a calibration read, fixed in advance:

1. **K floors.** For each start, each book's de-vigged P(K ≥ k) at every ladder rung. Reliability by band (80–85, 85–90, 90–95, 95+) and rung, counted by starts, with Wilson intervals. Pass: every band with 800 or more starts within 2 points.
2. **Alternate totals.** De-vigged price against hit rate by cushion, over and under separately, with §4.1 as the base-rate reference. Report the price minus base-rate gap at each cushion.
3. **Team totals.** Market team-total line against the derived ITT of §4.3, and reliability of the 0.5, 1.5, 7.5 and 8.5 rungs.
4. **Alternate run lines.** Reliability by rung, split home and away favourite (§4.2).
5. **Batter NO tails.** NO home run and NO 2+ hits by de-vigged band.
6. **Sharpness.** Pinnacle against the US median on moneyline and total log loss, paired by game.
7. **Hold.** Overround by market and rung; this sets the hurdle for any leg.

No model-against-market comparison is in this list. That is CLA-014's V1 screen (M14-16) and stays one look under its own registration.

## 6. Data-readiness checklist for the MLB 2027 pre-build

| # | Item | Status today | Evidence | Action | CLA-014 task |
|---|---|---|---|---|---|
| 1 | Box scores, game table, Statcast aggregates 2018–2026 | **Blocked** | `research/mlb_specialist/data/` has no files | Restore from Drive, re-hash | M14-01 |
| 2 | Retail closing ML, run line, total 2021–Aug 2025 | **Ready with filter** | §1.2, §2 | Use `CLA-046_scripts/sbr_clean.jsonl`; apply §2.2 in any new study | |
| 3 | Retail closing lines 2018–2020 and Aug 2025–2026 | Blocked | In the offloaded specialist data [C14] | Restore with item 1; apply the §2 checks | M14-01 |
| 4 | Sharp-book (Pinnacle) game lines | **Missing** | No `sport=mlb` | T1a, T3 | M14-02 |
| 5 | Alternate total and run-line prices | **Missing** | §1.4 | T1b, T3 | M14-02 |
| 6 | Team-total prices | **Missing** | §1.4 | T1b after probe P1 | M14-02 |
| 7 | Sportsbook K, outs, walks, earned-run props and K ladder | **Missing** | §1.4 | T2, T4 | M14-02 |
| 8 | Sportsbook batter props | **Missing** | §1.4 | T2, T2b | M14-02 |
| 9 | Kalshi 2026 prop markets and candles | Blocked / partial | Offloaded; a 28,482-row K panel is local as parquet | Restore; run the full-ladder ask calibration (CLA-031 T01) | M14-21 |
| 10 | Kalshi 2026 game series (`KXMLBGAME`, `SPREAD`, `TOTAL`, `TEAMTOTAL`) calibration | Not done | No result file found | Same method as §3 once restored | M14-21 |
| 11 | Odds API event to `game_pk` mapping | Not built | | Build with A6 | M14-15 |
| 12 | PREREG for the 2026 prop panel | **Not written; time-critical** | CLA-014 B4 | Write and hash before T2 starts; include §5.7 | M14-03 |
| 13 | Harvester MLB configuration | Needs H1–H8 | §5.5 | Owner-approved change set | M14-02 |
| 14 | Forward capture: starters, lineups, officials, forecasts, boards | **Not started; cannot be backfilled** | CLA-014 §2.4 | Start at the first spring game | M14-27 |
| 15 | `mlb` gate bins, certification cells, low-count NO classes | None exist | CLA-014 §0.2 rows 8, 9, 11 | Build from items 7–9 | M14-20 to M14-22 |
| 16 | Settlement rules for scratches, shortened games, voided legs | Unknown | CLA-014 §9 | Owner reads the rulebooks | M14-08 |

Ready: 1 of 16 (item 2). Missing or blocked: 8 (items 1, 3–9). Not yet built, written or decided: 7 (items 10–16).

## 7. What this report changes in the CLA-014 plan

| CLA-014 item | Status after this report |
|---|---|
| B2 (harvester stops before MLB) | Confirmed with current spend. Phase-2 cost for MLB re-estimated at about 0.80M as coded, above the earlier 0.64–0.76M |
| B3 (prop list too narrow) | Confirmed. The probe shows `pitcher_hits_allowed` was not offered and that alternates are fetched twice (H3) |
| §2.3 (Odds API contract) | Tiers, date ranges, probes and acceptance checks supplied (§5.3–5.6). Props are `us`-only as coded, so the "Pinnacle anchor" applies to game lines only until H5 |
| §3.5 M-ANC (anchor the simulation on the market line) | Supported with a number: the closing total is a median 0.41 runs under the mean (§3.2). Anchor on P(over), never on the mean |
| §4.4, §5 (ladders) | Empirical game-market ladders added (§4.1–4.3) as acceptance targets for the simulation: alternate totals by cushion, margin ladder by side, team runs by ITT |
| §6.2 (`OP-TT` prior of 0 between opposing team totals) | Not tested here |
| M14-11 acceptance test | Add: simulated home and away margin ladders must reproduce the §4.2 side gap (an away favourite under 0.60 covers −1.5 about 6 points more often than a home favourite of equal strength) |
| M14-15, M14-16 | Add acceptance check A3 (no in-game prices) and the §5.7 list to the PREREG |
| CLA-032 §3 and its confirmation plan | Apply the §2.2 filter; drop September–October 2021 from the 2021 confirmation set |

## 8. Limits and what was not verified

- **No sharp book.** Every calibration in §3 is against US retail books. Whether Pinnacle is better calibrated, and by how much, is open until T1a lands.
- **No price for any §4 leg.** §4.1–4.3 are base rates given the main line. A book may already price them exactly.
- **2025 is partial** (through August 16) and **2026 is absent** from the game-line analysis.
- **The filter is a heuristic** (§2.2). I could not check start times against quote times because the cache has no quote timestamp.
- **SEs are iid.** Date clustering was not applied. Two findings sit near 2 SE and should be read as weak: the under lean on totals (z = −2.4) and home −1.5 covering 1 point under its price.
- **Model tables in §4.4–4.5** come from the specialist's result files and inherit its leaks (CLA-014 A1–A4) and its exposure of 2024–2026 outcomes (A7).
- **Not read:** any parquet (the Kalshi K panel, the Odds API store), any SQLite file, the Drive archive.
- **Unverified [U]:** the † market keys; billing of `bookmakers` on historical endpoints; whether Pinnacle posts MLB props in the feed; the monthly allowance reset date; the postseason event count; NCAAB and NHL event counts used in §5.1.
- **Timing.** Manifest values are from 15:14 PT and the log from 15:55 PT on 2026-12-26; the harvester was still running. Line numbers in `harvest_historical_odds.py` refer to the file as read at about 16:00 PT.

## Appendix A: reproduction

Run from the repo root. `S=research/claude_architect/reports/CLA-046_scripts` is shorthand; type the path in full where the runner rejects shell variables. Each program must be pasted as one line.

**A1. Per-game extract (`sbr_games.jsonl`, 11,352 rows).**

```sh
jq -c 'def am: if . == null then null elif (.|fabs) < 100 then null elif . > 0 then 1 + (. / 100) else 1 + 100 / (0 - .) end; def med: sort | if length==0 then null elif length%2==1 then .[length/2|floor] else (.[length/2-1] + .[length/2])/2 end; def dv($a;$b): ($a|am) as $x | ($b|am) as $y | if $x==null or $y==null then null else {p:((1/$x)/((1/$x)+(1/$y))), o:((1/$x)+(1/$y))} end; def mode: group_by(.) | if length==0 then null else (max_by(length) | .[0]) end; def r4: if . == null then null else (. * 10000 | round / 10000) end; to_entries[] | .key as $d | .value[] | select(.gameView.gameType=="R" or .gameView.gameType=="Unknown") | select(.gameView.homeTeamScore != null and .gameView.awayTeamScore != null) | . as $g | [ $g.odds.moneyline[]? | {b:.sportsbook, c:dv(.currentLine.homeOdds; .currentLine.awayOdds), o:dv(.openingLine.homeOdds; .openingLine.awayOdds)} ] as $ml | [ $g.odds.pointspread[]? | {b:.sportsbook, l:.currentLine.homeSpread, c:dv(.currentLine.homeOdds; .currentLine.awayOdds)} ] as $sp | [ $g.odds.totals[]? | {b:.sportsbook, l:.currentLine.total, c:dv(.currentLine.overOdds; .currentLine.underOdds), ol:.openingLine.total, o:dv(.openingLine.overOdds; .openingLine.underOdds)} ] as $tt | ([$sp[] | select(.c != null and .l != null) | .l] | mode) as $sl | ([$tt[] | select(.c != null and .l != null) | .l] | mode) as $tl | ([$tt[] | select(.o != null and .ol != null) | .ol] | mode) as $tol | {d:$d, sd:$g.gameView.startDate, gt:$g.gameView.gameType, st:$g.gameView.gameStatusText, a:$g.gameView.awayTeam.shortName, h:$g.gameView.homeTeam.shortName, as:$g.gameView.awayTeamScore, hs:$g.gameView.homeTeamScore, mlc:([$ml[] | select(.c != null) | .c.p] | med | r4), mln:([$ml[] | select(.c != null)] | length), mlo:([$ml[] | select(.o != null) | .o.p] | med | r4), mlvig:([$ml[] | select(.c != null) | .c.o] | med | r4), mlb:([$ml[] | select(.c != null) | {(.b): (.c.p|r4)}] | add), rl:$sl, rlp:([$sp[] | select(.c != null and .l == $sl) | .c.p] | med | r4), rln:([$sp[] | select(.c != null and .l == $sl)] | length), tl:$tl, tp:([$tt[] | select(.c != null and .l == $tl) | .c.p] | med | r4), tn:([$tt[] | select(.c != null and .l == $tl)] | length), tol:$tol, top:([$tt[] | select(.o != null and .ol == $tol) | .o.p] | med | r4), tb:([$tt[] | select(.c != null and .l != null) | {(.b): [.l, (.c.p|r4)]}] | add)}' research/freebuff_runs/fbq530_work/raw/sbr_odds.json > $S/sbr_games.jsonl
```

Fields: `mlc`, `mlo` consensus de-vigged home probability at close and open; `mlb` per-book close; `rl`, `rlp` home run line and de-vigged cover probability; `tl`, `tp` closing total and de-vigged over probability; `tol`, `top` the same at the open; `tb` per-book closing total and over probability.

**A2. Analysis set (`sbr_clean.jsonl`, 10,453 rows).**

```sh
jq -s -c 'def bad: (.rl != null and ((.rl|fabs) != 1.5)) or (.mlc != null and .mlo != null and (((.mlc - .mlo)|fabs) > 0.12)) or (.tl != null and .tol != null and (((.tl - .tol)|fabs) >= 2)) or (.tl != null and (.tl < 5 or .tl > 14.5)); [.[] | select(.gt=="R" and (.st|startswith("Final")))] as $a | ($a | group_by(.d) | map(select((map(select(bad))|length) >= 3) | .[0].d)) as $bd | $a[] | select(.mlc != null and .mlo != null and .rl != null and .rlp != null and .tl != null and .tol != null) | select(bad|not) | select(.d as $d | ($bd|index($d)) == null) | select(.d < "2021-09-01" or .d > "2021-10-31") | {d, s:.d[0:4], a, h, as, hs, y:(if .hs > .as then 1 else 0 end), t:(.hs + .as), m:(.hs - .as), mlc, mlo, mlb, rl, rlp, tl, tp, tol, top, tb}' $S/sbr_games.jsonl > $S/sbr_clean.jsonl
```

**A3. Tables.** Every table in §3 and §4.1–4.3 is a `jq -s` group-by over `sbr_clean.jsonl`. Two representative programs:

```sh
# 3.1 season table and favourite buckets
jq -s -c 'def r4: (. * 10000 | round / 10000); def ll($p;$y): if $y==1 then (0 - ($p|log)) else (0 - ((1 - $p)|log)) end; def mean: add/length; group_by(.s) | map({s:.[0].s, n:length, home:(map(.y)|mean|r4), llc:(map(ll(.mlc;.y))|mean|r4), llo:(map(ll(.mlo;.y))|mean|r4)})' $S/sbr_clean.jsonl

# 4.1 alternate totals by cushion
jq -s -c 'def r4: (. * 10000 | round / 10000); def mean: add/length; [.[] | . as $g | (if ((.tl*2) % 2) == 1 then (0,1,2,3,4,5,6,7,8) else (0.5,1.5,2.5,3.5,4.5,5.5,6.5,7.5) end) as $k | {k:$k, ov:(if $g.t > ($g.tl - $k) then 1 else 0 end), un:(if $g.t < ($g.tl + $k) then 1 else 0 end)}] | group_by(.k) | map({k:.[0].k, n:length, over:(map(.ov)|mean|r4), under:(map(.un)|mean|r4)})' $S/sbr_clean.jsonl
```

The calibration slope in §3.1 is ten Newton steps of a two-parameter logistic fit of the home win on `log(mlc/(1−mlc))`. The ITT slope in §4.3 is `Σ (mlc − 0.5)·m / Σ (mlc − 0.5)²`.

**A4. Model and Kalshi tables.** §4.4 reads `.k` and `.outs` → season → `per_threshold[].model_cal_buckets` in `research/mlb_specialist/backtests/k_outs_results_raw_v2.json`, pooled by n. §4.5 reads `.hit`, `.tb`, `.hr`, `.hrr` → season → `per_k[].model_buckets` in `batter_results_v1.json`. The Kalshi table reads `.results.*_pre.trades.all_yes` and `all_no` in `kalshi_edge2_raw_v2.json` and `kalshi_edge2_batter_v1.json`.

**A5. Start-time count.** `jq -s 'group_by(.y) | map({y:.[0].y, games:length, uniq_start:(map(.t)|unique|length)})' research/claude_architect/reports/CLA-032_scripts/games_2023_2025.jsonl`.

## Appendix B: files written by this brief

- `research/claude_architect/reports/cla-046_mlb_historical_sharp_book_lines___pitcher_batter.md` (this report).
- `research/claude_architect/reports/CLA-046_scripts/sbr_games.jsonl`: per-game consensus open and close lines with per-book closes, 11,352 rows, unfiltered.
- `research/claude_architect/reports/CLA-046_scripts/sbr_clean.jsonl`: the 10,453-game analysis set after the §2.2 filter.

# Referee / schedule factor tests (Officials & Context) — 2026-12-08 PT

**Verdict: NO factor is PROVEN. Everything below is UNPROVEN for model use.** Referee crews do move whistle/PP-opportunity counts a little and predictably, but that does not translate into a measurable edge against the prop prices we have. Nothing here should be added to the model.

Machine-readable: `factor_tests_summary.json`; scripts and data in `ref_history/` (`build_nba_ref_games.py`, `nba_ref_tests.py`, `nba_ref_lift.py`, `fetch_nhl_rightrail.py`, `nhl_ref_tests.py`). Tonight's crews: `2026-12-08.json`.

## Method (same for NBA and NHL)
- **As-of crew index:** for each game, each official's shrunk (k=30 games) average deviation of a game metric from a rolling 300-game league baseline, using only games on strictly earlier dates; crew index = mean over the crew (NBA: 3 officials; NHL: 2 referees). Metrics — NBA: fouls/100 poss (`whistle`), FTA/100 poss (`fta_rate`), pace, total points; NHL: PP opportunities/game (`pp_opp`), PIM/game, PP goals/game.
- **Split by date:** NBA train = 2023-24 + 2024-25, **holdout = 2025-26**. NHL train = 2023-24 + 2024-25, **holdout = 2025-26 + 2026-27 through ~Oct 20** (last priced props). No parameter was tuned on the holdout (thresholds in SD units come from train; k and baseline window fixed beforehand).
- **vs market:** (a) logistic model `logit(P(over)) = logit(market_p) + b0 + b·crew (+ b·crew×player_trait)` fit on train, scored on holdout log-loss vs market-only (+ train intercept), 95% CI by game-cluster bootstrap; (b) simple pre-specified bet rules at median book decimal price, reported as ROI **and lift vs the unconditional same-side ROI** (the over side has about -9 to -10% baseline ROI, unders about -3.5 to -4.5%, so raw ROI is misleading).
- Price data: repo `data/nba_factors/contracts.pkl` (19,787 NBA player_points contracts; 18,974 joined to a crew index) and `data/projection_cache/nhl_points_scored.pkl` modal contracts (6,678 joined; only ~34/104/96/143 games per season have prop prices, so NHL clusters are small). Referee history: NBA from repo ESPN officials cache (89 officials, 2023-24..2025-26); NHL fetched from api-web.nhle.com right-rail (4,354 games, 47 referees, 2023-24 through 2026-12-07).
- Limitation: historical crews are read from the finished game page, which is what the market could also see ~9 h pre-tip (NBA assignments post ~9 am ET; NHL day-of). Prop closes can predate that (look-ahead risk is on the favorable side for our tests, and we still find nothing).

## 1. Does the crew move the game at all? (no prices involved)
| Metric | Train slope (n=2,334) | Holdout slope (n=1,225) | Effect per +1 SD crew index (holdout) |
|---|---|---|---|
| NBA whistle (fouls/100 poss) | 2.03 ± 0.35 | 0.91 ± 0.49 | +0.35 fouls/100 poss (game SD 6.5) |
| NBA FTA/100 poss | 1.36 ± 0.39 | 0.83 ± 0.56 | +0.46 (game SD 10.8) |
| NBA pace | 0.13 ± 0.43 | -0.36 ± 0.74 | ~0 |
| NBA total points | -0.08 ± 0.43 | 0.37 ± 0.69 | +0.3 pts (game SD 19.9) |
| NHL PP opps/game | 1.07 ± 0.31 (n=2,514) | 1.49 ± 0.37 (n=1,459) | **+0.24 opps (game SD 2.3)** |
| NHL PIM/game | 0.24 ± 0.35 | 0.39 ± 0.51 | +0.28 (SD 14) |
| NHL PP goals/game | -0.22 ± 0.40 | 0.69 ± 0.52 | +0.04 (SD 1.1) |

Reading: NBA whistle and NHL PP-opportunity crew effects are real in both periods (NHL PP-opps t≈3.5 train and 4.0 holdout) but small: about 1/4 of a PP opportunity per game per SD, 0.3-0.5 fouls/FTA per game. Pace and total points: no signal. **NBA unpriced FT check:** per player-game, crew FTA index predicts extra FTA beyond the player's own as-of rate: +0.054 FTA per +1 SD (train, n=38,908) and +0.048 (holdout, n=21,882, t≈2.6 clustered); +0.06-0.07 for high-FT players (FTA/FGA ≥ .30). That is roughly +0.05 points per +1 SD, far below the ~1-3% prop-price resolution.

## 2. Beyond the market price? — NBA player points (O/U), holdout 2025-26
Log-loss gain vs market-only (positive = better; CI by game cluster), holdout n=6,543 (6,327 with FT rate):
| Model | gain/row | 95% CI | verdict |
|---|---|---|---|
| crew whistle | +0.00011 | [-0.00002, +0.00025] | UNPROVEN (tiny, CI spans 0) |
| crew whistle × player FT rate | +0.00007 | [-0.00021, +0.00033] | UNPROVEN |
| crew FTA rate | -0.00012 | [-0.00025, +0.00001] | no |
| crew FTA × FT rate | -0.00023 | [-0.00067, +0.00017] | no |
| pace / total-points crew | ≈0 (±0.0001) | spans 0 | no |

Bet rules (ROI at median price; **lift = ROI minus unconditional same-side ROI**; holdout n shown):
| Rule | Train n / lift | Holdout n / ROI / lift [95% CI] | Status |
|---|---|---|---|
| Under, crew whistle ≤ -1 SD | 2,760 / +1.4% | 1,071 / -1.6% / **+2.7%** [-1.5%, +6.8%] | UNPROVEN (same sign both periods, CI spans 0, ROI still negative) |
| Over, crew whistle ≥ +1 SD | 1,252 / +2.3% | 1,325 / -7.2% / +1.5% [-2.4%, +5.5%] | UNPROVEN |
| Over, crew FTA ≥ +1 SD | 1,938 / -0.7% | 1,454 / -6.1% / +2.7% [-1.1%, +6.4%] | UNPROVEN (sign flips train→holdout) |
| Under, crew pace ≤ -1 SD | 3,739 / 0.0% | 884 / -5.5% / -1.2% | no |
| Over, crew pace ≥ +1 SD (fast crews) | 848 / **-4.3%** | 693 / -12.5% / -3.8% [-9.8%, +2.6%] | no (negative both) |
| X1 (prereg): over, FT/FGA ≥ .35 & crew FTA ≥ +1 SD | 236 / ROI -10.0% | 176 / ROI -6.9% [-21%, +6%] | no |
| X2 (prereg): under, same players, crew FTA ≤ -1 SD | 270 / -1.5% | 108 / -5.2% | no |
| W3: over, FT/FGA ≥ .30 & crew whistle ≥ +1 SD | 287 / -10.1% | 337 / ROI -12.3% [-22.6%, -2.0%] (below the -8.8% over baseline) | no |
Whistle quintiles (over-hit minus market-implied, holdout): -2.8, -1.9, -1.9, -1.0, **+0.2** pts from lowest to highest-whistle crews — monotone in the expected direction, ~3 pts spread, but the spread is about the size of the vig-free noise at these n and the train period is not monotone. Direction is worth monitoring; not enough to trade. Consistent with the repo's earlier NS1 result (X1/X2: 0 survivors).

## 3. NHL (PP / player points props), holdout 2025-26 + early 2026-27
- Market-adjusted logit with crew PP-opp index: holdout gain **-0.0011/row, 95% CI [-0.0023, -0.00004]** (worse than market alone); with PP-TOI interaction -0.0014 [-0.0025, -0.0003]. Crew PIM: ≈0 / -0.0016.
- Rules (lift vs unconditional same side; props are only ~24-80 games per bucket, so very wide):
  - Over, high-PP-TOI skater & crew PP-opp ≥ +1 SD: train n=37 (7 games) lift -34%; holdout n=147 (24 games) +14% [0.0%, +28%] — **sign flips; train/holdout samples both tiny: UNPROVEN**.
  - Over, any skater & crew PP-opp ≥ +1 SD: train n=112 (7 games) -14%; holdout n=550 (26 games) +12% [+2.6%, +21%] — same flip, 26 games: UNPROVEN.
  - Under, low-PP-TOI & crew PP-opp ≤ -1 SD: train +4.5% (n=426), holdout -3.8% (n=348): UNPROVEN.
  - Under, any & crew PP-opp ≤ -1 SD: train +4.3% (n=1,297), holdout -1.0% (n=813): no.
  - Crew PIM rules (PM1/PM2): negative lift both periods.
- Unpriced: skater PP points vs own as-of average per +1 SD crew PP-opp index: +0.007 (train n=2,962) / +0.006 (holdout n=3,715), SE ≈ 0.07-0.08 per unit → ~zero; high-PP-TOI skaters -0.018 (holdout n=1,107). The 0.24 extra PP opps per game is spread across ~10 PP skaters per team, so it is invisible in player-level points.

## 4. Not tested / untestable (be honest)
- **NBA FTA / FTM player props and NHL "power-play points" as markets:** no priced lines in the repo (NBA contracts = points/rebounds/assists/threes; NHL = shots on goal + points). FT effect tested only unpriced (Section 1).
- Rest/travel/back-to-back/altitude vs graded legs: **not run** (secondary; the repo's NS1/NHL studies already scored these with 0 production survivors). Tonight's spots are recorded in `2026-12-08.json` for monitoring only.
- NCAAB/NFL/NCAAF referee/weather: no data pulled. 2026-27 NBA games after Oct 20 not in the NBA contract file (OOS data ends 2026-04-12).
- `data/real_kalshi_combos.jsonl` graded Kalshi legs were not used: leg-level Model % + outcome joins would require ticker parsing and the closing-line cache above is a cleaner market benchmark; this is a gap if Blaine wants Kalshi-price-specific tests.

## 5. Bottom line for the model
1. **Do not add any referee feature** — NBA crew effects on points and NHL crew effects on skater points do not beat the market on a date-based holdout; NHL logit is significantly worse than market.
2. **Monitor-only candidates** (re-test as data accrues; need roughly 3x the holdout n and same-sign lift in two consecutive seasons): NBA unders in low-whistle crews, NBA overs in high-whistle crews, NBA fast-pace crew overs are NEGATIVE (avoid as a thesis).
3. Tonight's high/low crews are flagged in the context file; treat as color only.

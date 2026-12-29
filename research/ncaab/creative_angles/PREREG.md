# PREREG: NCAAB creative angles — physicality matchups and favored-team alt-spread cushions

Written: 2026-12-22, ~10:20 PM PT, BEFORE any evaluation of either angle was run.
Requested by Assistant Coach (Blaine's Dec 22, 9:29 PM PT priority directive). Paper / research / calibration only while CoS-037 holds. No bets.

Frozen input: `research/ncaab/creative_angles/settled_snapshot_20261222_2150.parquet`
(byte copy of `research/ncaab/capture/settled_last_pretip.parquet` as rebuilt by the 9:47 PM PT loop; 37,287 legs, 954 games, PT dates Dec 1–22, 2026; sha256 05c8afd1...25c4).
Other inputs (read-only): `data/cbb/games.parquet`, `data/cbb/team_box_{2024..2027}.parquet`, `data/cbb/player_box_{2025..2027}.parquet`,
`data/cbb/rosters_{2025..2027}.parquet`, `data/cbb/oos_predictions.parquet` (official walk-forward means for 2025–26),
`research/ncaab/capture/forecasts/forecast_*.parquet` (official pre-tip snapshots for 2027).

Shared conventions
- Prices: YES ask = `ya`; NO ask = 1 − yes bid (`yb`). Verified on the snapshot: stored `na` == 1 − `yb` on 100% of rows.
- A quote is scorable for a side only if 0 < yes_bid ≤ yes_ask < 1 and the side's ask is in [0.01, 0.99].
- Fee-adjusted return per $1-payout contract, cents: r = (y − a − 0.07·a·(1 − a))·100.
- CIs: game-clustered bootstrap (resample game_id), 2,000 draws, seed 20261222. Brier/log-loss gaps: 95% CIs. Leg returns: 90% and 95% CIs.
- PT date = tip time in America/Los_Angeles. Any cell with < 14 PT dates is labeled TOO SHORT.
- Early/late split: at the median PT date of the cell's own dataset (early = date ≤ median).
- Fresh-quote sensitivity: last pre-tip quote observed ≤ 60 min before tip.
- Official model: last forecast snapshot with forecast_created_at < tip (2027); `mean_margin`, `sd_margin`, `mean_total`, `sd_total`. Probabilities via `research/cbb/model.py gt_probability`.

---------------------------------------------------------------------------------------------------

## Angle 1 — Physicality matchups

### Data inventory (done before writing this prereg; descriptive only, no outcomes examined)
PRESENT
- Team box scores `team_box_2024..2027`: offensive/defensive/total rebounds, fouls, FTA/FTM, FGA, 3PA, blocks, points_in_paint (100% numeric), turnovers. 2027 team boxes run through PT Dec 21 only (Dec 22 finals have no box yet); this does not affect pre-game features for Dec 22 games, which use earlier games.
- Player box scores `player_box_2023..2027` with minutes, position, rebounds, blocks, fouls, FTA.
- Rosters `rosters_2025..2027` with player height (string like `6' 8"`) and weight. Height non-null: 84.3% (2025), 94.9% (2026), 88.0% (2027). No rosters_2024 file.
  Height joined to players with minutes > 0: 62% of minute-rows in 2025, 99.1% in 2026, 97.3% in 2027.
- Conference id per team in `games.parquet` (home_conference / away_conference). Teams without a conference id are treated as non-D1 (same rule as segments).
MISSING
- No play-by-play-derived lineup size, no starting-lineup height feed, no historical roster snapshots (rosters are a current-season snapshot; height is a static player attribute, so leakage risk is negligible, but transfers are matched by athlete_id).
- Weight is only ~60% populated: not used.

### Features (all strictly pre-game)
Team rolling stats: mean over the team's last 5 boxed finals strictly before the game's tip (same construction family as `rolling_team_stats`: history starts at season 2024 and carries across seasons). Require ≥ 3 prior boxed games for BOTH teams, else the feature is missing.
Per team-game, with opponent row from the same game:
- oreb_rate = OREB / (OREB + opp DREB)
- dreb_rate = DREB / (DREB + opp OREB)
- reb_margin = (total rebounds − opp total rebounds) / possessions; possessions = FGA − OREB + TOV + 0.475·FTA
- fta_rate = FTA / FGA (foul drawing)
- opp_foul_rate = opponent fouls / possessions (fouls drawn proxy)
- foul_rate = team fouls / possessions
- two_share = (FGA − 3PA) / FGA
- paint_share = points_in_paint / team points
Height (size): minutes-weighted mean roster height (inches) of the team's players over the team's boxed games in the SAME season strictly before the game (season-to-date rotation size). Require ≥ 2 prior boxed games and ≥ 80% of those minutes matched to a roster height. Height features are therefore available for 2026 and 2027 only.
Conference tier: MAJOR = conference id in {2 ACC, 4 Big East, 7 Big Ten, 8 Big 12, 23 SEC}; NONMAJOR_D1 = other non-null id; NON_D1 = null id.

Declared mismatch features (sign convention: positive = favors home):
| id | definition | target | declared sign |
|---|---|---|---|
| P1 height_diff | home height − away height | margin | + |
| P2 reb_mismatch | home reb_margin − away reb_margin | margin | + |
| P3 oreb_mismatch | (home oreb_rate − away dreb_rate) − (away oreb_rate − home dreb_rate) | margin | + |
| P4 ft_draw_mismatch | (home fta_rate + away foul_rate) − (away fta_rate + home foul_rate) | margin | + |
| P5 interior_mismatch | home paint_share − away paint_share (style contrast) | margin | two-sided |
| P6 two_share_mismatch | home two_share − away two_share | margin | two-sided |
| P7 major_vs_nonmajor_signed | +1 home MAJOR & away not MAJOR; −1 away MAJOR & home not MAJOR; else 0 | margin | + |
| P8 major_x_height | P7 × (MAJOR team's height − other team's height), 0 when P7 = 0 | margin | + |
| P9 major_x_reb | P7 × (MAJOR team's reb_margin − other team's reb_margin), 0 when P7 = 0 | margin | + |
| T1 size_sum (total) | home height + away height | total | two-sided |
| T2 reb_sum (total) | home oreb_rate + away oreb_rate | total | + |
| T3 fta_sum (total) | home fta_rate + away fta_rate + home foul_rate + away foul_rate | total | + |
| T4 interior_sum (total) | home paint_share + away paint_share | total | two-sided |

Each feature is fit ALONE as an explicit coefficient on earlier seasons:
actual = a + b·official_mean + c·feature, OLS.
- Box-proxy and conference features: fit on 2025 + 2026 finals, official mean = walk-forward calibrated mean from `oos_predictions.parquet`.
- Height features (P1, P8, T1): fit on 2026 finals only (2025 height join only 62%; no 2024 rosters).
Evaluation is 2027 only (out of sample).
Adjusted mean = a + b·official custody mean + c·feature (official mean = pre-tip snapshot mean_margin / mean_total). Probabilities use the official sd.

### Scoring
A. vs actuals (all 2027 finals with the feature, unique games): OLS slope of (actual − official mean) on the feature, 95% game bootstrap CI; also RMSE(adj) − RMSE(official).
B. vs real pre-tip Kalshi asks (primary): contracts from the frozen snapshot, last pre-tip quote, 0 < yb ≤ ya < 1, fresh ≤ 60 min, pre-tip official forecast present, feature present.
   Markets: margin features → KXNCAAMBSPREAD (primary) and KXNCAAMBGAME (secondary). Total features → KXNCAAMBTOTAL.
   Report dBrier and dLogLoss of adjusted p vs ask and vs official p, 95% game-clustered CIs.
C. Trading view: for each contract buy the side the adjusted model favors vs the ask after fee (p_adj − ya − fee(ya) > 0 → YES; (1 − p_adj) − na − fee(na) > 0 → NO); report n legs, hit, mean r with 90/95% CIs. Also the same rule using official p, for comparison.
D. Dedicated mismatch check: subset of games where exactly one team is MAJOR and the other is not (NONMAJOR_D1 or NON_D1). Report B and C on that subset, plus realized cover of the MAJOR team vs the official model and vs the Kalshi-implied favorite, and the subset split by whether the MAJOR team has the height edge (P1 sign) — descriptive.

### Verdicts (per feature, primary market)
- PASS vs ask: dBrier and dLogLoss vs ask both have 95% CI upper < 0.
- FAIL: dBrier vs ask 95% CI lower > 0.
- OPEN: otherwise.
- TOO SHORT if < 14 PT dates. n_ask = 0 is never evidence.
Multiple looks: 13 features (9 margin, 4 total); report all, no winner-picking.

---------------------------------------------------------------------------------------------------

## Angle 2 — Favored-team alt-spread cushions

### Contract structure (verified descriptively before this prereg)
- Every KXNCAAMBSPREAD / KXNCAAMB1HSPREAD ticker is "TEAM wins by over X.5" (strike_type "greater", floor_strike ≥ 1.5; minimum strike in snapshot 1.5). There is NO direct "favorite +X.5" YES contract.
- Settlement check on snapshot: YES outcome == ((home − away)·side > strike) on 100% of 11,540 SPREAD and 2,795 1HSPREAD rows.
- Therefore a favorite +X.5 cushion = NO on the contract "UNDERDOG wins by over X.5". Verified: for rows where the listed team is the underdog, (1 − YES outcome) == (favorite margin > −X.5) on 100% of rows.
- NO on the contract "FAVORITE wins by over X.5" is NOT a favorite cushion; it is the underdog +X.5 (favorite fails to win by X.5). Verified 100%. This side is scored only as a labeled contrast, never mixed in.
- Availability: full-game spread ladders list the underdog in 695 of 857 games; among games with favorite ML ask ≥ 0.75, 297 of 459 have underdog-listed rungs. 1H spread ladders list the underdog in all 215 games.

### Favorite definition (strictly pre-tip)
- Full game: favorite = side with higher pre-tip moneyline mid (ya + yb)/2 on KXNCAAMBGAME; skip ties. Heavy thresholds on the favorite's moneyline YES ask: ≥ 0.75, ≥ 0.80, ≥ 0.85, ≥ 0.90.
- Market spread: favorite's implied spread = largest strike k on the favorite-listed ladder where the favorite "wins by over k" mid ≥ 0.5 (market says favorite wins by more than k). Thresholds ≥ 7.5, ≥ 10.5, ≥ 13.5. Games without a favorite-listed ladder are excluded from spread-threshold cells.
- 1H: same full-game moneyline favorite (1H has a tie contract; the full-game favorite is the pre-tip strength signal). Reported separately and labeled.

### Cushion legs
- Leg = NO on "underdog wins by over X.5", price a = 1 − underdog yes bid, y = 1 − YES outcome.
- Cushion bands by X.5: +1.5 to +3.5 | +4.5 to +7.5 | +8.5 to +12.5 | +13.5+.
- Ask bands: [0.80, 0.85) | [0.85, 0.90) | [0.90, 0.95) | [0.95, 0.99].
- Cross cells: favorite threshold × cushion band, and favorite threshold × ask band.
- Comparison floors: heavy-favorite moneyline YES (same thresholds), and favorite −1.5 YES (favorite wins by > 1.5).
- Scorable: 0 < yb ≤ ya < 1, NO ask in [0.01, 0.99]. Primary = all last pre-tip quotes; sensitivity = fresh ≤ 60 min.

### Metrics per cell
n_legs, n_games, n_dates (PT), true hit rate, mean real ask, fee-adjusted r (cents/$1), 90% and 95% game-clustered CIs, fresh-quote sensitivity, early/late split, TOO SHORT flag if n_dates < 14.

### Questions answered
1. Does any cushion band reach ≥ 90% or ≥ 95% true hit rate with r ≥ 0 (or least-negative r) over ≥ 14 PT dates?
2. Do cushions beat the heavy-favorite moneyline floor on r at comparable hit rates?
Candidate rule: hit ≥ 90%, r 90% CI lower bound > 0, ≥ 14 PT dates, same sign in early and late halves. Anything less is not a candidate. Every cell tried is counted.

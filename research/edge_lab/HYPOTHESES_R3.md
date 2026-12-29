# Edge Lab round 3 — frozen preregistration

Registered 2026-10-21 (PT), **before any R3 feature, fit, hit rate or ROI was computed.** Source ideas: `research/library/TESTABLE_IDEAS.md` (commit 9c564e9) ideas 1, 2, 4, 5, 6, 8, 10 (historical, $0) and idea 3 (coverage count + optional forward paper angle). Only availability/schema queries were run before this commit. The R2 contract panel (`edge_lab.r2.panel`, R2 code unchanged) was being rebuilt in the background at registration time; it produces R2 contracts/features only and no R3 quantity.

## 1. Common protocol (inherits R2 §1 unless overridden)

- **Population:** R2 panel modal contracts (`edge_lab.r2.panel`): latest valid two-sided quote ≥5 min before start per book/strike, one modal strike per player/event/market, played and unambiguously joined; DNP/missing abstain. Graded rows only.
- **Price:** primary = lower observed median book decimal price at the identical modal strike (R2 `price`), vig retained. Best price secondary only. Pushes refund and count in N.
- **Benchmark p0:** R2 `market_p` (mean paired multiplicative no-vig).
- **As-of features:** only games on UTC dates strictly earlier than the contract's earliest retained quote date. Fitted/learned quantities (indices, SD cutoffs, terciles, shrink targets, dispersion, ridge coefficients) use **seasons strictly earlier than the test season** (NBA/NHL season = start year, switch Jul 1; NFL switch Mar 1). First season without earlier data abstains.
- **Offset models:** R2 estimator `fit_residual` (logit(p)=logit(p0)+b0+zβ, ridge penalty 20, train-standardized, clip ±5), min 500 nonpush training rows / 50 games, gates e03/e05 = |p−p0| ≥ .03/.05, side by sign, plus positive median-price EV gate `p_side·d_median − 1 > 0`.
- **Inference:** R2 `summary`: 9,999 game-cluster bootstrap draws, seed 21021, percentile 95% CI, centered one-sided p for ROI>0; p=1 if <30 games or constant profit.
- **Multiplicity:** **one BH pass at q = .10 across all 27 R3 tests below** (unavailable/abandoned tests enter as p = 1). No other families.
- **SURVIVOR iff** q ≤ .10 AND N ≥ 300 settled bets AND ≥ 30 games AND 2025+ (season start ≥ 2025) median ROI > 0 with ≥ 1 settled 2025+ bet. Survivors become forward paper angles only; nothing goes live.
- Report N/games, median ROI [CI], hit − implied, best ROI, p, q, 2025+ separately. Every failure is appended to `research/NEGATIVE_RESULTS.md`. No post-hoc variants; any change needs a new ID registered before computation.

## 2. Test registry (27 tests)

### A1 NBA-AST-SCORER (4 tests) — NBA `player_assists`
- Arena = home team of the game (per season). LAC 2024 season (Intuit Dome opening) abstains; LAC 2025 uses 2024 only.
- Per team-game ratio r = team AST / team FGM (from cached box scores). Residual = r − that team's mean r over its games in the training seasons **excluding** games at the arena in question. Arena index = mean residual over all team-games (both teams) at that arena in the training seasons, shrunk ×n/(n+41) (n = games at arena). Require n ≥ 30.
- Cutoff SD = SD of shrunk arena indices across arenas (training seasons).
- **Kill criterion (pre-outcome):** Pearson r across arenas between unshrunk index from season 2023 only and from season 2024 only < .30 → all four A1 tests "abandoned", p = 1.
- A1-over: over on every assist prop in games at arenas with index ≥ +1 SD. A1-under: under where index ≤ −1 SD. A1-off-e03 / A1-off-e05: offset model, single feature = arena index, all assist props.

### A2 NBA-REF-CREW (4 tests) — NBA `player_points`; label "close-time-known"
- Officials from cached ESPN summaries `gameInfo.officials` (all listed; require ≥ 3).
- Game foul rate = (both teams PF + FTA) / (both teams possessions) × 100; possessions per team = FGA + .44·FTA − OREB + TO.
- Official index = (n·mean_rate_o + 30·league)/(n + 30) − league over training-season games (n = games officiated). Crew index = mean over the game's officials. Cutoff SD = SD of crew index over training-season games.
- Player FT share = FTM/PTS over the immediately previous season (≥ 10 games).
- A2-over: points over for FT-share ≥ 25% players when crew index ≥ +1 SD. A2-under: points under for the same players when ≤ −1 SD. A2-off-e03/e05: offset model on all points props, features [crew index, crew index × prior-season FT share (0 if unavailable)].
- **Known limitation:** cached summaries cover only seasons 2023 and 2024, so the only testable season is 2024 and 2025+ N = 0 ⇒ A2 cannot meet the survivor gate in this round. Registered anyway for an honest effect estimate; no fetch of new data in R3.

### A4 NHL-OPP-GOALIE (4 tests) — NHL `player_points`; label "close-time-known"
- Opposing starter = goalie with `starter=true` in the target game's box (known ~T-90m to T-30m in reality).
- Starter quality = shrunk save% over the previous season plus current season to date: (saves + 1500·lg)/(shots + 1500); lg = training-season league save%.
- Backup flag = starter made < 25% of his team's starts this season to date, requires ≥ 10 prior team games this season (else flag = false).
- Tercile cutoffs = 33.3/66.7 percentiles of starter-game quality in training seasons.
- A4-over: points over vs backup OR bottom-tercile starter. A4-under: points under vs top-tercile non-backup starter. A4-off-e03/e05: offset features [quality, backup flag].
- Descriptive control (not in BH): same A4-over/under rules on `player_shots_on_goal`.

### A5 NFL-QB-CHANGE (3 tests) — underpowered by declaration
- QB change = team's starting QB (`home_qb_id`/`away_qb_id`, nflverse) differs from the team's starter in its previous regular-season game of the same season (week-1 games excluded).
- Prior target share = mean nflverse weekly `target_share` over the player's prior games this season (≥ 3).
- A5-rec-under: WR/TE with prior target share ≥ .15, receptions under. A5-yds-under: same players, receiving yards under. A5-rb-rec-over: RB receptions over (no share filter).

### A6 NBA-REB-CHANNEL (2 tests) — NBA `player_rebounds`
- Prior 10 games required. min_hat = mean minutes last 10. Opp_miss_hat = opponent team's mean missed FG (FGA − FGM) over its last 10 games; own_miss_hat = own team's same.
- Chances per game: DREB chances = opp missed FG × player min/48; OREB chances = own missed FG × player min/48 (from prior boxes).
- Player DREB% = (Σ DREB + 100·L_d)/(Σ DREB chances + 100), OREB% likewise with L_o; L = training-season position (G/F/C) league rates.
- mu = (min_hat/48)·(opp_miss_hat·DREB% + own_miss_hat·OREB%). Dispersion φ = Σ(y−mu)²/Σmu on training seasons; NB var = φ·mu (Poisson if φ ≤ 1). Feature = logit(P(X>line | nonpush)) − logit(p0).
- A6-e03 / A6-e05: offset model with that one feature.

### A8 NFL-SCRIPT-SPREAD (8 tests)
- Team margin expectation = nflverse closing `spread_line` (positive = home favored) from the team's side. Fav ≥ 7: ≥ 7; dog ≥ 7: ≤ −7.
- RB1 = among the team's RBs with a `player_rush_yds` modal contract in that game, highest prior-this-season mean carries (≥ 2 prior games; ties abstain). WR = position WR with `player_receptions` contract.
- Tests (both sides of every cell): fav-RB1-rush-over, fav-RB1-rush-under, fav-WR-rec-under, fav-WR-rec-over, dog-WR-rec-over, dog-WR-rec-under, dog-RB1-rush-under, dog-RB1-rush-over.
- Buckets |spread| < 3, 3–6.5, 7–9.5, ≥ 10 are descriptive only (not in BH).

### A10 NBA-BLOWOUT-BENCH (2 tests)
- Proxy exactly as R1 C1: |difference of the two teams' expanding prior-game mean point differentials| ≥ 10, each team ≥ 10 prior games.
- Players with prior-10 mean minutes in [10, 22] and ≥ 10 prior games, either team.
- A10-pts-over (`player_points` over), A10-reb-over (`player_rebounds` over).

## 3. Idea 3 PICKEM-VS-SHARP — coverage count and forward angle (not in BH)
- Count, in `data/snapshots.db` `line_snapshot` (read-only), Dabble prop legs with a Pinnacle quote at the **identical event, market, player and strike** in the same recorder slot (Pinnacle capture within 10 minutes of the Dabble capture, both two-sided). Pinnacle fair probability via **power devig**; qualifying legs = either side p ≥ .58 (vs Dabble 2-leg break-even 57.74%).
- **Usable** iff ≥ 10 qualifying legs per slate-day on the observed data. If usable, register forward paper angle `paper:pinnacle_vs_dabble` (pregame only via `edge_log.log_legs`, graded by `models/pick_tracking.py`). Forward go rule = standing paper rule (N ≥ 200, CLV win-rate CI excludes 50%, ROI CI lower bound > 0) **and** hit rate CI lower bound > 57.74%.

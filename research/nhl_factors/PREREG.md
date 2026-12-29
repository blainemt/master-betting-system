# NHL situational & matchup factors — pre-registration (round `nhl_situ`, frozen 2026-10-21, committed before any result)

Features: `FEATURES.md`. Code: `models/nhl_situ/`. Nothing below has been computed against outcomes or prices at commit time.
Odds API spend: **zero**. Seed 20261021. Bootstrap 2,000 reps.

## Data
- **Game markets (G):** ESPN cached odds `data/raw/nhl_espn` (fetched by R2 worker). Providers excluding any "Live Odds" feed.
  Per game and market: no-vig probability per provider (proportional), **p_mkt = median across providers**; paper price =
  **median across providers of the decimal price on the chosen side** (best price reported secondarily). Markets:
  `ML` (home wins, OT/SO-inclusive), `PL` (favourite −1.5 covers; favourite = side posted at −1.5), `TOT` (over the posted
  close total; pushes on integer totals excluded). Close = ESPN `close` object; open = `open` object (secondary CLV test).
  Outcome = NHL box final score (includes the shootout goal, matching US book settlement).
- **Props (P):** modal contracts from `data/projection_cache/nhl_{sog,points}_scored.pkl` (projection v4 join of
  `odds_hist.db` closing-ish pregame snapshots ≥5 min before start), with per-book quotes re-joined through
  `odds_hist.eval.contracts(include_quotes=True)` for the median-book price. Pushes excluded.
- Seasons (start year): 2023 = training/warm-up only (features need history); 2024 = selection; **2025+ (2025-26 and
  2026-27 to date) = confirmatory, reported separately**. Where coverage is missing it is stated, not imputed.
- NHL game-line history before 2023-10 was dropped from `game_lines.db` (SBR-terms decision); ESPN cache is the only
  priced game-line history. Team totals, alt totals, alt puck lines, period lines: **no historical prices** → calibration-only
  plus forward paper tracking.

## Single-factor tests (one FDR family with the combined-model tests; BH q = 0.10)
Statistic: Spearman-free, scale-free **correlation between the signed factor s = dir·f and the market residual r = y − p_mkt**,
on all rows with the factor and market available from 2023-11-01 (≥10 team games of history) onward. One-sided p for
directional tests (H1: corr > 0), two-sided where marked (2s). p from a **game-clustered** bootstrap (props cluster =
game; game markets cluster = date) of the correlation under the null-centred bootstrap (re-centre r within each draw).

| test | market | factor (team orientation) | dir |
|---|---|---|---|
| G01 | ML | rest_home − rest_away | + |
| G02 | ML | b2b_home − b2b_away | − |
| G03 | TOT | b2b_home + b2b_away | + |
| G04 | ML | goalie_b2b_home − goalie_b2b_away | − |
| G05 | ML | backup_home − backup_away | − |
| G06 | TOT | goalie_b2b + backup, both teams | + |
| G07 | ML | away tz_shift | + |
| G08 | ML | away travel_km | + |
| G09 | ML | away trip_idx | + |
| G10 | ML | home homecoming | − |
| G11 | ML | three_in_four_home − three_in_four_away | − |
| G12 | TOT | divisional | − |
| G13 | TOT | ref_rate | + |
| G14 | TOT | en_gf + en_ga summed over both teams | + |
| G15 | PL | fav_en_combo | + |
| G16 | ML | comeback_home − comeback_away | + |
| G17 | ML | pdo10_home − pdo10_away | − |
| G18 | TOT | sh10_home + sh10_away | − |
| G19 | ML | shot_minus_goal_home − away | + |
| G20 | ML | g_workload_home − g_workload_away | − |
| G21 | ML | (miss_toi_F+miss_toi_D)_home − away | − |
| G22 | TOT | opp_block_rate mean of both teams | − |
| G23 | TOT | st_sum | + |
| G24 | ML | fo_pct_home − fo_pct_away | + |
| G25 | ML | hits_pg_home − hits_pg_away | 2s |
| G26 | PL | pdo10_fav − pdo10_dog | − |
| P01 | SOG | rink_sog (target arena) | + |
| P02 | SOG | oz_share | + |
| P03 | PTS | oz_share | + |
| P04 | SOG | team miss_toi in player's position group | + |
| P05 | PTS | team miss_toi in player's position group | + |
| P06 | PTS | ref_rate × player PP share (R2 definition, last 5) | + |
| P07 | SOG | ref_rate × player PP share | + |
| P08 | SOG | opponent opp_block_rate | − |
| P09 | PTS | opponent goalie_b2b | + |
| P10 | PTS | team_impl_vs_form | + |
| P11 | SOG | team_impl_vs_form | + |
| P12 | PTS | pp_promo | + |
| P13 | SOG | team bottom_share (forwards only, player in team top-6 F by TOI) | − |
| P14 | PTS | divisional | − |
| P15 | PTS | own team east_shift ≥ 2 or b2b with tz_shift ≥ 1 | − |

## Combined market-residual models (in the same FDR family)
Per market (ML, PL, TOT, SOG, PTS): features = that market's factor set above (all G-factors for G markets incl. both
teams' raw components; all P-factors plus the team G-factors for props). Walk-forward by season: the model scoring season
S is fit only on seasons < S (2025 fit on 2023–2024; 2026 fit on 2023–2025).
- **BASE** = p_mkt.
- **RIDGE** = logistic with offset logit(p_mkt), standardized features (scaling from training rows), L2 C ∈ {0.01, 0.1, 1}
  chosen by 2024 log loss when fit on 2023; frozen C for confirmatory fits.
- **GBM** = sklearn HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05, l2=1.0,
  min_samples_leaf=50) on features + logit(p_mkt); no tuning.
Tests C-<mkt>-RIDGE and C-<mkt>-GBM: one-sided H1 Δ log loss (BASE − model) > 0 on 2025+, game/date-clustered bootstrap. (10 tests.)

## GO rule (per test)
BH q < 0.10 across all 51 tests, **and** 2025+ correlation / ΔLL point estimate > 0, **and** paper betting:
single factor → bet the signed side when s is in the top tercile (tercile cut-points from seasons strictly before the
bet's season; bets from 2024 onward), combined → bet when |p − p_mkt| ≥ 0.03; **N ≥ 200 bets, ROI (median-book price)
bootstrap CI lower bound > 0**, 2025+ ROI point > 0. Otherwise NO-GO → `research/NEGATIVE_RESULTS.md`.
Secondary (game markets only, descriptive, not in family): open→close no-vig move vs signed factor (does the market move our way →
bet-at-open CLV), and ROI at the open price.

## Calibrated-gap analysis (descriptive; per Blaine's north star "50% line we rate 80%")
For each model — G: standalone team-goal model (below), RIDGE, GBM; P: projection-v4 C1 (NB) and C2 (market-anchored),
RIDGE, GBM — take the side the model prefers; **gap = model p(side) − no-vig implied(side)**; buckets 0–5, 5–10, 10–20,
20+ pts. Report n, mean model p, mean implied, realized hit rate (game-clustered bootstrap 95% CI), ROI at median price,
for all seasons ≥2024 and 2025+ separately. Big-gap buckets are expected to be model error; the table shows whether.
High-confidence calibration: bins of model side-probability 0.5–0.6 … 0.9–1.0, predicted vs realized with CI.

## Distribution / alt-ladder calibration (descriptive; no historical alt prices exist)
- **STANDALONE (SA)** team-goal model: home/away goals ~ Poisson(λ), log λ = μ + home + att_team − def_opp with EWMA
  (half-life 20 games) goal-for/against log-ratios shrunk (k=15 games) — μ, home, shrink fit on seasons < S.
- **MARKET-ANCHORED (MA)**: independent Poisson λ_h, λ_a solved from close no-vig P(over main total) and no-vig ML,
  OT split: P(home wins | regulation tie) = q fit on seasons < S; regulation-tie mass from the Poisson; SO goal added to winner.
- **MA-NB**: MA with goals overdispersion (NB, size fit on seasons < S) — candidate only if dispersion test supports it.
Thresholds: game total ≥ k (k = 3.5 … 9.5), home margin > k (k = −3.5 … 3.5, i.e. alt puck lines), team totals ≥ k (0.5 … 5.5).
Metrics per model and threshold on 2024 and 2025+: Brier, reliability (predicted vs realized by 0.1 bins), and **legs with
p ≥ 0.80: predicted mean vs realized hit rate with CI** — this is what matters for Kalshi alt-line parlays.
Adoption into Top lists of any alt-ladder pricer only if its 2025+ reliability at p ≥ 0.80 is within CI of nominal and MA
does not beat it (MA is the default; SA must beat it to be used).

## Survivor handling
GO → versioned model `nhl_situ-<test>-2026-10-21` (old forecasts untouched) + forward paper angle **`paper:nhl_situ`**
logged pregame only via `edge_log.log_legs` / `models/pick_tracking.py` (CLV vs last pregame quote). Feeds Top lists only if
out-of-sample improvement holds. Factors with |2025+ corr| point estimates in the predicted direction may be shown as
pick reasons (for/against) labelled "untested edge / context only", never as probability adjustments.

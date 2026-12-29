# NHL round 2 pre-registration — 2026-10-21 (committed before any result is computed)

Context: projection v4 (research/projection/RESULTS.md) showed NHL props roughly tie the close and NHL error is ~97–100% shot rate / randomness (opportunity share 3% SOG, ~0% points). This round attacks the rate with play-by-play and shift data.

## Data (all free, pregame-knowable only)
- api-web.nhle.com play-by-play and api.nhle.com shift charts, 2023-24 → Oct 2026 regular season (fetched politely, ~2.5 req/s, cached in data/raw/nhl_pbp, nhl_shifts). Both hosts' robots allow `/`; content signal `ai-train=no, use=reference` — we use the data for statistical modelling of our own bets, not AI training.
- ESPN NHL odds (moneyline, all returned providers) for expected score state. Caveat fixed in advance: ESPN values are close/current values known at or near puck drop, i.e. possibly later than some prop snapshots; reported as a timing caveat and also tested without this feature (ablation).
- Lines/prices/outcomes: data/odds_hist.db prop_lines (player_shots_on_goal, player_points) joined with odds_hist.eval.contracts (same join as prior rounds). Zero Odds API spend.

## Features (all computed from games strictly before the target game; nothing from the target game)
1. Usage: EV/PP/SH TOI (lag/EWMA), PP-unit membership = share of team 5v4/5v3 time on ice over the previous 5 team games, PP1 flag; linemates = most frequent EV forward/D partners over the previous 3 team games and their shot-attempt rates.
2. Individual shot generation: iCF/60 and iFF/60 at EV and PP (EWMA + empirical-Bayes shrink to position prior); attempt→SOG conversion (SOG/iCF) shrunk; for points: on-ice GF/60, primary assists/60, linemates' finishing.
3. Opponent: shot attempts and SOG allowed per 60 at 5v5 and on the PK, split by shooter position (F/D), shrunk, EWMA over prior games.
4. Game state: expected score state = no-vig closing moneyline win prob (median across providers) and implied total if present.
5. Goalies: the opposing team's starting goalie (from the box score of the target game — treated as pregame-knowable because starters are confirmed before puck drop; flagged as mild leakage and ablated) → his prior save%/shots-faced effect and starter-vs-backup flag; team's own goalie for points.
6. Rink scorer bias: home-rink SOG recording factor = (SOG recorded at that rink by both teams) / (same teams' SOG in their other games), prior games only, shrunk.
7. Schedule: rest days, back-to-back (both teams), road trip length, home/away.

## Walk-forward
Expanding monthly refits on strictly earlier dates. Blocks: 2023-24 = training only; 2024-25 = selection (model/hyperparameter choice, dispersion, blend coefficients warm-up); 2025-26 = confirmatory; Oct 2026 (2026-27 to date) = untouched holdout. Honesty note: R1 already scored projection-v4 on the Oct 2026 block; none of this round's features or models has been evaluated on it.

## Candidates (fixed, per market; 4 × 2 markets = 8 confirmatory tests)
- B1 baseline: EWMA iCF/60 × EWMA conversion × projected TOI (EWMA), NegBin.
- B2 ridge (log-rate, Poisson-type) on the feature set, NegBin dispersion fit on earlier OOF.
- X1 XGBoost (count:poisson, ≤400 trees, depth ≤4, chosen on selection block only) on the same features, NegBin.
- M1 market-anchored: logit(p)=a+b·logit(p_mkt)+c·z, z=(μ̂−line)/σ̂ from whichever of B1/B2/X1 has lowest selection-block log loss; a,b,c fit on strictly earlier dates.
Ablations (descriptive only, not in the FDR family): X1 without game-state, without goalie, without rink factor.

## Scoring
p_mkt = median across books of independently no-vigged pregame over/under pairs (as prior rounds). Metrics: log loss and Brier vs p_mkt, paired, date-clustered 95% CI (cluster t and 5000-rep date bootstrap, seed 20261021); paper bets at the median book decimal price when |p−p_mkt| ≥ 0.03, one per player-market-game at the modal line; ROI with date-bootstrap CI. Pushes excluded.

## GO rule (per market × candidate)
On 2025-26: log-loss improvement CI lower bound > 0 AND Benjamini–Hochberg q < 0.05 across the 8 tests AND ≥ 200 paper bets AND ROI CI lower bound > 0. AND on the untouched Oct 2026 holdout: point estimates of Δlog loss > 0 and ROI > 0. Otherwise NO-GO → research/NEGATIVE_RESULTS.md.
GO → new versioned model `nhl_r2-<market>-<candidate>-2026-10-21` (old forecasts/pick_log untouched) + paper angle `paper:nhl_r2_<market>`, tracked forward on CLV.

## Forward capture (not part of this test)
Start daily snapshots of DailyFaceoff line combinations / PP units (public team pages, robots allow except /api/ and /cms/) and RotoWire NBA projected minutes (public page, robots allow) so they can become features later. First-seen timestamps only; never backfilled.

---
## Addendum A1 — outcome leakage found in run 1; corrected re-run (2026-10-21 ~13:15 PT, before the corrected run)
Run 1 (results archived verbatim as `RESULTS_NHL_R2_run1_VOID_leak.md`, JSON in the ignored cache `nhl_r2_run1_VOID_leak.json`) is **void**. Cause: `features.espn_odds` medianed across all ESPN providers, including the "ESPN Bet - Live Odds" feed (present for 1,907 of 4,107 cached events), whose `current` moneyline/puckline for completed games is an in-game/settled price (e.g. puckline −3.5 at −290). That injects the result into `win_prob`. Evidence that it drove run 1: X1 points confirmatory ΔLL +0.016 vanished to +0.003 (CI spans 0) in the pre-registered `X1_no_state` ablation, and the holdout was negative.
Fix (post-hoc, mechanical, not tuned on any result): drop providers whose name contains "live" and any |American price| > 600. Everything else is unchanged: code, recipes, blocks, gates, seed and BH family of 8 at q<0.05. The corrected run is the confirmatory run of record. Honesty note: run 1 exposed 2025-26 and the Oct 2026 holdout once to leaky models. No model or hyperparameter is changed in response.

## Addendum A2 — R2b granular shot-rate extension (pre-registered before any R2b computation)
New features, all computed from strictly earlier games, appended to the R2 set:
- `oz_start_share`: the share of a player's EV shifts that begin within 2 s of an offensive-zone faceoff (PBP faceoff `zoneCode` from the shooter-team perspective + shift starts), EWMA with empirical-Bayes shrinkage toward 1/3.
- `icf_trail_60`, `icf_lead_60`, `icf_tied_60`: individual attempts per 60 by score state (trailing/leading/tied at the event, all strengths), shrunk. `icf_state_exp` = expected state-weighted rate using the corrected no-vig win probability (P(lead) ≈ wp, P(trail) ≈ 1−wp, fixed weights: tied 0.35, rest split by wp).
- `opp_dpair_ca_60`: opponent defensemen's on-ice 5v5 shot attempts against per 60, weighted by their EWMA 5v5 TOI (top 4 D by prior TOI). This approximates the pairs a skater will face, since pregame matchups are unknown. Also `opp_fwd_ca_60` for the top-6 opposing forwards.
- `pp_share_delta` = PP-unit share over the last 2 team games − share over the last 5, i.e. a PP unit promotion or demotion. `toi_last3` = mean shift-chart TOI over the last 3 games, and `toi_trend` = toi_last3 − EWMA TOI.
- Travel: `travel_km` from the previous game venue (models/nhl_situ/geo.py arena coordinates), `tz_shift` (hours, signed), for both teams.
- Rink scorekeeper bias is unchanged (already in R2).

Candidates (R2b family): **X2** = the X1 recipe on R2+R2b features. **M2** = the M1 blend using X2 as the source. Both run on SOG and points: 4 tests, one BH family at **q = 0.10** (the user's standing rule). The GO gate is otherwise identical to R2: LL CI lower bound > 0, ≥200 bets, ROI CI lower bound > 0 at the median book price, holdout point estimates > 0. CIs are date-clustered, and dates nest games, so this is at least as conservative as game clustering. Game-clustered bootstrap CIs are also reported. The corrected R2 table also reports q under a q=0.10 reading, labelled secondary.
Assists: odds_hist.db has no NHL player_assists lines (only points and SOG), so there is no market test. We report a descriptive MAE/Poisson-deviance comparison only.

Calibration (descriptive, reported for the best confirmatory candidate per market plus M2):
- **Gap buckets:** |p_model − p_mkt| in [0.03,0.05), [0.05,0.10), [0.10,0.15), ≥0.15 on the side the model prefers. Reports the hit rate vs the mean model p vs the mean market p, with a game-clustered CI. "Big gaps are real" requires hit rate − market p > 0 with CI lower bound > 0 in a bucket with n ≥ 200.
- **High-confidence bands:** model p on the chosen side in [0.80,0.85), [0.85,0.90), [0.90,0.95), ≥0.95. Reports realised hit rate (CI) vs mean model p.
- **Alt-strike tail reliability (SOG):** P(SOG ≥ k) for k = 1..7 from each NegBin model across all predicted player-games (no prices needed), binned by predicted probability (deciles + 0.90/0.95/0.98 tails). Also, at every non-modal book line in odds_hist (alt strikes), ΔLL vs the median no-vig market. Kalshi/Dabble SOG alt ladders have no history in our stores, so they are forward-only (paper angle `paper:nhl_sog_alt` only if a GO occurs).
Fit on 2023-24/2024-25 only for selection. Confirmatory = 2025-26 and holdout = Oct 2026, reported separately. A survivor becomes `nhl_r2b-<market>-<cand>-2026-10-21` + `paper:nhl_r2b_<market>`. Negatives go to research/NEGATIVE_RESULTS.md.

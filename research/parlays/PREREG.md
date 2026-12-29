# Parlay lab R1 — pre-registration (frozen 2026-10-21 PT, before any outcome analysis)

Owner: parlay workstream. Code: `parlay_lab/` (new package). Outputs: `research/parlays/RESULTS.md`, `research/parlays/results.json`.
No Odds API calls. No edits to research/projection, research/edge_lab PM files, X-latency docs, Top-50 UI files.

## Data (cached, real)
- Legs come from `data/projection_cache/{nba,nhl,nfl}_<market>_scored.pkl`. These are contracts built from `data/odds_hist.db` closing/near-close prop lines, joined to box scores.
  - Each row carries: consensus no-vig over probability `market_p` (median of independently de-vigged book pairs), median over/under decimals, one executable book quote (`actual_*`), the outcome `y` (over hit; pushes excluded upstream), `actual`, `line`, and the projection-v4 walk-forward blend `C2`.
  - 9 markets: NBA points/rebounds/assists/threes, NHL points/SOG, NFL receptions/rec yds/rush yds.
- Season: NBA/NHL = calendar year of the October start; NFL = season in game_id. **2025+** means season ≥ 2025, reported separately everywhere.
  - 2025+ is not blind: earlier projection work touched it.
- Fits (calibrators, dispersion, copula rho) use only data strictly before the scored block.
  - **Primary:** expanding walk-forward by month (NFL: week) with training date < block start.
  - **Strict variant:** training season < test season.
- Leg universe:
  - **MAIN:** each contract × {over, under}, with p_mkt(side) and p_C2(side).
  - **ALT (derived):** for the modal contract of each player-game-market, thresholds stepped away from the main line on the favored side. Overs go lower, unders go higher; steps are 1 for counts, 10 yd for yards. Keep a leg if its derived p is in [0.60, 0.97].
- ALT probability, method D-MKT:
  - Counts use a NegBin whose dispersion alpha is fit (MLE) on earlier data per market, with the mean solved so P(over main line) = market_p.
  - Yards use the earlier-data empirical distribution of actual/line, rescaled so P(over main line) = market_p.
  - ALT legs are graded on `actual`.
- Real alt prices are absent from the DB and are labeled ASSUMED.

## H1 Calibration and recalibration
- For p_mkt, p_C2 and ALT D-MKT, report the hit rate vs. mean p by bucket: [.50,.55,.60,.65,.70,.75,.80,.85,.90,.95,1].
  - Breakdowns: by sport, by sport×market, and pooled.
  - Each bucket gets a 95% game-clustered bootstrap CI on (hit − p).
  - Also report ECE.
- Recalibrators are fit walk-forward on earlier data only:
  - (a) Platt, i.e. logistic on logit p, per sport×market, pooled fallback when n < 500;
  - (b) isotonic, same grouping.
- Scores: Brier, log loss, and per-slate top-k hit rate for k = 10, 12, 16.
  - Slate = local game date (NFL: week). Top-k uses one leg per player and at least 2 games.
- Test: Δ Brier (recal − raw), paired, slate-clustered bootstrap.
- **Adoption gate for the app:** on 2025+, Δ Brier < 0 with the 95% CI excluding 0, and top-k hit rate not worse by more than 1 pp (point estimate). Otherwise the ranking keeps the raw probability.

## H2 High-probability leg reliability
- Heavy juice = p_mkt(side) ≥ 0.714 (−250 or steeper) on MAIN, plus ALT legs with D-MKT p ≥ 0.714. Also bands .714–.80, .80–.90, .90+.
- Per sport×market×side×band report:
  - N/games;
  - hit − no-vig implied (95% CI);
  - ROI at the executable actual price (MAIN);
  - ROI at the ASSUMED alt price = fair × (1 − h), h ∈ {4.5%, 8%} (ALT).
- A positive claim needs one-sided p for hit − implied > 0 to survive BH q ≤ .10 across the whole round. For MAIN, the ROI CI lower bound must also be > 0.

## H3 Dependence
- Pair types within a slate:
  - same player, different market (SP);
  - teammates, same market (TM-S); teammates, different market (TM-D);
  - opponents, same market (OP-S); opponents, different market (OP-D);
  - different games, same slate (XG, sampled);
  - NFL game total (nflverse close) over vs. player overs (GT);
  - same-player ALT ladder legs (LAD, descriptive; mechanically ~1).
- Use MAIN modal over legs.
- Metrics:
  - lift = Σ y1·y2 / Σ p1·p2 with walk-forward-calibrated p;
  - latent Gaussian-copula rho, MLE given (p1, p2, y1, y2), fit on earlier seasons and validated on 2025+ (log-likelihood vs. rho = 0);
  - game-clustered bootstrap CIs.
- Compare to the app's current `data/correlations.json`, which holds binary Pearson values used as latent rho.
- Ticket impact: for 10/12/16-leg tickets drawn by the H4 rules, report P_joint under independence vs. the fitted copula, and realized hits vs. both.

## H4 Construction rules (historical simulation)
- Per slate, the pool is MAIN ∪ ALT with walk-forward-calibrated p.
- One leg per player-market. Dabble's one-stat-per-player rule is applied to Dabble pricing only.
- Rules, at sizes 10 / 12 / 16, up to 3 disjoint tickets per slate per rule:
  - C0 random, p ≥ .70 (baseline);
  - C1 top calibrated p;
  - C2 top p with ≤ 1 leg per game (relax to 2 if short of games);
  - C3 positive-correlation stacking: greedy max copula joint p, allowing same-game legs with fitted rho > 0;
  - C4 negative-correlation avoidance: C1 but skip any pair with fitted rho < −.03;
  - C5 MAIN-only top p (sportsbook/Dabble-style main lines).
- Score:
  - realized ticket hit rate vs. predicted (independent and copula), as Σ realized/Σ predicted with a slate-clustered CI;
  - ROI at prices:
    - (P1) sportsbook: product of leg decimals. MAIN uses the actual executable quote; ALT uses ASSUMED fair × (1 − h), h = 4.5%. Same-game groups are priced at copula fair × (1 − 0.25) (ASSUMED SGP hold).
    - (P2) Dabble all-in table (`data/dabble_payouts.json`), MAIN legs only, 10/12 legs. 16 legs uses the hedge 0-miss tier. ASSUMED that Dabble offered the same line at a standard multiplier.
    - (P3) Kalshi: leg ask = p_mkt + 0.01, fee 0.07·ask·(1 − ask), combo priced as the product. ASSUMED, since there is no historical Kalshi combo quote.
- Tickets are rare-event outcomes and expected to be underpowered. Primary evidence is the ticket-probability calibration ratio and leg-level results.

## Inference
- 9,999 bootstrap reps, seed 20261021.
- Clusters: game for legs and pairs, slate for tickets.
- BH FDR q = .10 across every confirmatory test in this round: H1 gates, H2 cells, H3 rho ≠ 0 per pair type × sport, H4 ROI > 0.
- Cells with fewer than 30 games are labeled underpowered.

## App integration (only if gates pass)
- If the H1 gate passes: a versioned calibrator (`parlay_calib_v1`, fit on all data through 2026-10-20) feeds the "Most likely to hit" ranking and the Top 50 ordering. Already-frozen forecasts are never modified; new forecasts carry `calib_version`.
- Correlation-aware ticket probability (copula with fitted rho, `parlay_corr_v1`) is shown in the ticket view next to the independent probability, regardless of H1. It is labeled with the rho source and its CIs.

# FBQ-1008: NHL ZIP and ZINB models separating opportunity loss from conversion

**Study ID:** FBQ-1008 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git push.**
**Verdict:** **NO EDGE** · **Confidence:** high (adequate real-price OOS sample in 3 seasons plus 16 ET dates of F3 Kalshi asks; two-part ZIP/ZINB does not beat single NB2 or the market).

**Strongest counterargument (leads the verdict):** Most player-game zeros are ordinary count variation, and two-part models are weakly identified. Here the data agree with that counterargument: the ZINB gate pushes the zero-inflation probability near zero for points (alpha hits the lower bound 0.0067, i.e., ZINB collapses to ZIP/Poisson-like variance), and ZINB's OOS Brier gain over NB2 is at most 0.0004 (min paired p = 0.052, fails multiplicity), while every model loses to B1_market_close / Kalshi mid on Brier and log-loss in most folds. There is no fee-adjusted ROI proof: no cell has both game- and ET-date-clustered bootstrap CI lower bounds above 0 with consistent direction across folds.

## Objective and preregistered test

- **Primary H1:** a two-part ZIP/ZINB model with a pregame deployment gate (lagged TOI, shifts, power-play usage) predicts NHL points and shot unders better than a single NB2 model, at verified real prices.
- **H1 gate link:** zero gate linked to lagged `toi_mean10`, `shifts_mean10`, `ppg_mean10` / `pp_usage_per_toi10` (+ prior zero rates, position, home flag).
- **H2 count link:** count mean linked to opposing goalie prior save quality (`opp_goalie_savepct10`) and team `xGoalsFor` (`team_xgf10`, plus opponent xGA, high-danger and SOG context).
- **H3 pricing:** score only verified real prices; SOG has no Kalshi market, so SOG 2026-27 is an unpriced predictive diagnostic.
- **Counterargument retained:** zeros may be ordinary count variation; two-part models weakly identified.

## Data, joins, and coverage

All lake parquets were read with DuckDB/pyarrow (no SQLite files were opened, no writes to data).

- **Player panel:** `data/lake/sport=nhl/table=player_box/season=*/part.parquet` seasons 2018–2027, skaters only, 449,741 player-game rows; 444,064 with `gp_prior >= 3`. Outcomes: `shots_on_goal` (SOG, zero rate 24.1%), `points` (zero rate 65.6%). Holdout rows (`is_holdout=1`, 2026-12-28) excluded; 2026-11-29/28 excluded from all fitting.
- **Team/opponent context:** `moneypuck_games` 5on5, last-10 rolling pregame `xGoalsFor`, `highDangerShotsFor`, `shotsOnGoalFor`, `xGoalsAgainst`, `highDangerShotsAgainst`, `shotsOnGoalAgainst`, `goalsAgainst`. Opponent goalie prior save quality: team-level goalie saves/shots-against last-10 rolling from `player_box` goalie rows, shifted prior to the game. Recent seasons 2023+ have 0.0–0.1% missing context; older 2019–2021 training seasons miss 12–25% and are median-imputed.
- **Historical real prices (F1/F2):** `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet`, NHL `price_source='book_contract'` only (20,302 legs, 20,298 name/game-matched; 100% outcome agreement with `player_box`; no `translated_main_fair` rows used). 2024-25: points 3,850 / SOG 3,458 rows; 2025-26: points 3,196 / SOG 3,108 rows. Fold labels: 2024-25 = F1, 2025-26 = F2. Spread proxy filter `|ask - fair| <= 0.05` applied; real-vig ask and fair used; 2023-24 is training only.
- **F3 2026-27 real Kalshi asks (points only):** full `research/model_continuous/quote_time_log/log/snap_*.parquet` (654 snapshots, 21 ET dates of NHL `prop_points`, 223,402 pregame rows) joined to `research/forward_tracker/results.jsonl` (3,063 KXNHLPTS settled tickers), latest pregame snapshot per ticker/side, `ask_valid=true`, `minutes_to_tip>=0`, spread `yes_ask - yes_bid <= 0.05`, result yes/no only (scalar/void excluded), holdout dates 2026-12-28/29 excluded. Valid matched sample: **5,114 contract rows / 2,557 unique markets / 16 ET dates (2026-12-03..2026-12-27)**, result-vs-box-score agreement 99.96%. SOG has no Kalshi market; no SOG F3 price evaluation exists.
- **Holdouts:** 2026-11-28/29 never used for fitting; 2026-12-28/29 documented holdout not used anywhere. No Nov 28–29, 2026 fitting.

## Models and walk-forward splits

Chronological, seasonal expanding walk-forward (zero game overlap):
- F1: train seasons <= 2023-24 → test 2024-25.
- F2: train <= 2024-25 → test 2025-26.
- F3: train <= 2025-26 → test 2026-27 (Kalshi Dec-2026 points; SOG diagnostic only).
- Fitted separately for points and SOG: Poisson, NB2 (log-alpha), ZIP, ZINB (logit gate on 12 pregame features; count mean on 30 pregame features; L2 1e-4). All 24 fits converged (L-BFGS-B with analytic gradients).
- Metrics on the over event per unique player-line: Brier, log-loss, vs B1_market_close (`fair` novig for fs; Kalshi mid for F3). 1,000-draw game- and ET-date-clustered bootstrap CIs on paired differences. BH and Holm over all 212 collected tests (model×fold×metric p-values, ROI placebo p-values, and all candidate-variable tests).

## Primary results: Poisson / NB2 / ZIP / ZINB vs market

Negative d = model better than market; positive d = model worse. `n` is unique over events.

| Stat | Fold | Model | n | Brier | Market Brier | dBrier | p | LogLoss | Market LL | dLL | p |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| points | F1_2024-25 | poisson | 1506 | 0.2446 | 0.2421 | +0.0026 | 0.110 | 0.6823 | 0.6769 | +0.0054 | 0.108 |
| points | F1_2024-25 | nb2 | 1506 | 0.2447 | 0.2421 | +0.0026 | 0.108 | 0.6824 | 0.6769 | +0.0055 | 0.106 |
| points | F1_2024-25 | zip | 1506 | 0.2448 | 0.2421 | +0.0027 | 0.091 | 0.6827 | 0.6769 | +0.0058 | 0.086 |
| points | F1_2024-25 | zinb | 1506 | 0.2448 | 0.2421 | +0.0027 | 0.089 | 0.6827 | 0.6769 | +0.0058 | 0.083 |
| points | F2_2025-26 | poisson | 1565 | 0.2371 | 0.2393 | -0.0022 | 0.133 | 0.6669 | 0.6714 | -0.0045 | 0.144 |
| points | F2_2025-26 | nb2 | 1565 | 0.2370 | 0.2393 | -0.0023 | 0.115 | 0.6666 | 0.6714 | -0.0047 | 0.126 |
| points | F2_2025-26 | zip | 1565 | 0.2367 | 0.2393 | -0.0027 | 0.067 | 0.6659 | 0.6714 | -0.0055 | 0.074 |
| points | F2_2025-26 | zinb | 1565 | 0.2366 | 0.2393 | -0.0027 | 0.061 | 0.6657 | 0.6714 | -0.0056 | 0.068 |
| points | F3_2026-27 | poisson | 2533 | 0.1352 | 0.1319 | +0.0033 | 9.2e-05 | 0.4347 | 0.4242 | +0.0104 | 2.2e-04 |
| points | F3_2026-27 | nb2 | 2533 | 0.1352 | 0.1319 | +0.0033 | 8.7e-05 | 0.4346 | 0.4242 | +0.0104 | 2.1e-04 |
| points | F3_2026-27 | zip | 2533 | 0.1351 | 0.1319 | +0.0032 | 1.0e-04 | 0.4341 | 0.4242 | +0.0099 | 2.1e-04 |
| points | F3_2026-27 | zinb | 2533 | 0.1350 | 0.1319 | +0.0032 | 1.1e-04 | 0.4341 | 0.4242 | +0.0098 | 2.2e-04 |
| sog | F1_2024-25 | poisson | 1521 | 0.2524 | 0.2463 | +0.0061 | 0.012 | 0.6999 | 0.6858 | +0.0141 | 0.008 |
| sog | F1_2024-25 | nb2 | 1521 | 0.2511 | 0.2463 | +0.0048 | 0.041 | 0.6967 | 0.6858 | +0.0109 | 0.030 |
| sog | F1_2024-25 | zip | 1521 | 0.2519 | 0.2463 | +0.0056 | 0.017 | 0.6984 | 0.6858 | +0.0127 | 0.012 |
| sog | F1_2024-25 | zinb | 1521 | 0.2510 | 0.2463 | +0.0048 | 0.039 | 0.6966 | 0.6858 | +0.0108 | 0.029 |
| sog | F2_2025-26 | poisson | 1526 | 0.2474 | 0.2426 | +0.0048 | 0.026 | 0.6883 | 0.6781 | +0.0102 | 0.026 |
| sog | F2_2025-26 | nb2 | 1526 | 0.2465 | 0.2426 | +0.0039 | 0.057 | 0.6863 | 0.6781 | +0.0082 | 0.057 |
| sog | F2_2025-26 | zip | 1526 | 0.2471 | 0.2426 | +0.0045 | 0.031 | 0.6876 | 0.6781 | +0.0095 | 0.030 |
| sog | F2_2025-26 | zinb | 1526 | 0.2464 | 0.2426 | +0.0039 | 0.057 | 0.6862 | 0.6781 | +0.0081 | 0.057 |

**Primary two-part vs single NB2 (paired per-event):** points F1 ZINB−NB2 dBrier +0.00014 (p=0.558), F2 −0.00043 (p=0.052), F3 −0.00015 (p=0.207); SOG F1 −0.00004 (p=0.804), F2 −0.00005 (p=0.756). No fold gives a significant improvement; F1 points is slightly worse. **Primary hypothesis rejected.**

Market comparison: the models beat B1_market_close only in F2 points (small, p=0.06–0.13) and lose elsewhere (significantly worse on F3 Kalshi mid, Holm/BH significant). They never beat both B1_market_close and Kalshi mid on both Brier and log-loss.

### H1 and H2 coefficient checks (ZINB, standardized features)

H1 gate: structural-zero probability is tiny at the average player (gate intercept −2.55 points / −3.74 to −3.77 SOG; expit ≈ 7% and ≈ 2%). Negative lagged-TOI coefficients (−0.35 to −0.46 points; −0.36 to −0.41 SOG) and negative PP-usage/PP-goal coefficients (−0.13 to −0.16 `pp_usage_per_toi10`; −0.22 to −0.25 `ppg_mean10` for points) mean more TOI/PP usage lowers the structural-zero probability in the expected direction. Shifts are near zero/weak (points −0.08 to +0.17; SOG −0.02 to +0.03). Direction is fold-consistent, but the gate adds almost no OOS accuracy over NB2.

H2 count mean: for points, higher opposing goalie prior save% lowers the count mean (coef −0.027, −0.020, −0.019 across F1–F3) and higher team xGoalsFor raises it (+0.060, +0.053, +0.048), both fold-consistent. For SOG the same coefficients are near zero (goalie save% +0.001 to +0.005; team xGF +0.003 to +0.0002). H2 has the expected sign for points but weak/no support for SOG.

## ROI at real prices (fee-adjusted, dollars per $1 contract)

Rule: bet side if `p_model_side - (ask + fee) > 0.02`; fee = `ceil(0.07*ask*(1-ask)*100)/100`; 1,000-draw game- and ET-date-clustered 95% CIs; price/date-matched placebo (1,000 draws). Negative ROI = loss.

| Cell (stat|fold|model) | Bets | ET dates | ROI | game CI | date CI | placebo p |
|---|---:|---:|---:|---|---|---:|
| points|F1|poisson | 399 | 95 | -0.0039 | [-0.108, +0.108] | [-0.117, +0.119] | 0.038 |
| points|F1|nb2 | 396 | 95 | -0.0030 | [-0.102, +0.103] | [-0.100, +0.103] | 0.036 |
| points|F1|zip | 369 | 93 | +0.0134 | [-0.095, +0.118] | [-0.107, +0.136] | 0.028 |
| points|F1|zinb | 370 | 93 | +0.0055 | [-0.109, +0.118] | [-0.114, +0.123] | 0.034 |
| points|F2|poisson | 375 | 91 | +0.0712 | [-0.033, +0.175] | [-0.044, +0.179] | 0.000 |
| points|F2|nb2 | 372 | 91 | +0.0798 | [-0.023, +0.192] | [-0.025, +0.188] | 0.000 |
| points|F2|zip | 365 | 90 | +0.0689 | [-0.042, +0.183] | [-0.042, +0.177] | 0.000 |
| points|F2|zinb | 360 | 90 | +0.0815 | [-0.035, +0.194] | [-0.019, +0.187] | 0.000 |
| points|F3|poisson | 951 | 16 | -0.0321 | [-0.073, +0.010] | [-0.067, +0.003] | 0.539 |
| points|F3|nb2 | 950 | 16 | -0.0352 | [-0.076, +0.004] | [-0.068, +0.002] | 0.577 |
| points|F3|zip | 893 | 16 | -0.0397 | [-0.083, +0.002] | [-0.070, -0.003] | 0.645 |
| points|F3|zinb | 891 | 16 | -0.0424 | [-0.086, +0.002] | [-0.071, -0.009] | 0.685 |
| sog|F1|poisson | 659 | 96 | -0.0623 | [-0.134, +0.013] | [-0.131, +0.011] | 0.197 |
| sog|F1|nb2 | 632 | 96 | -0.0555 | [-0.130, +0.012] | [-0.126, +0.028] | 0.166 |
| sog|F1|zip | 629 | 96 | -0.0495 | [-0.128, +0.015] | [-0.129, +0.029] | 0.102 |
| sog|F1|zinb | 616 | 96 | -0.0620 | [-0.136, +0.015] | [-0.134, +0.010] | 0.220 |
| sog|F2|poisson | 615 | 92 | -0.0735 | [-0.152, -0.005] | [-0.151, -0.006] | 0.276 |
| sog|F2|nb2 | 578 | 92 | -0.0745 | [-0.151, +0.003] | [-0.145, +0.003] | 0.247 |
| sog|F2|zip | 593 | 92 | -0.0661 | [-0.152, +0.005] | [-0.139, +0.002] | 0.217 |
| sog|F2|zinb | 559 | 92 | -0.0850 | [-0.158, -0.004] | [-0.164, -0.018] | 0.365 |

- Every ROI cell fails the gate: no cell has both bootstrap CI lower bounds > 0. The only positive full-season cells (points F2, +6.9% to +8.2%) have negative CI lower bounds and flip to −3.2% to −4.2% on F3; direction is not consistent across folds. SOG ROI is negative in every fold and model.
- Placebo p = 0.000 for the F2 points positive cells (passes BH/Holm as a nominal test), but this does not satisfy the CI, fold-consistency, or market-Brier/log-loss gates.
- All ROI offsets use plain dollars per contract and exclude DNP/void rows (book-contract matched to played games; Kalshi excludes scalar/void).

## Multiplicity and autonomous feature discovery

**212 tests** were included in BH and Holm (24 model×fold×metric comparisons, 24 ROI-placebo tests, and 164 candidate-variable sign tests). Minimum BH q and Holm = 0.000 (several are exact-zero/very small: F2 points ROI placebo and F3 model-worse-than-market tests). **12 cells pass BH q<=0.05 and Holm<=0.05** — all are either (a) F2 points ROI placebo p=0.0 (positive ROI but CI includes negative) or (b) F3 points Brier/log-loss tests where the model is *worse* than Kalshi mid. No cell supporting an edge passes both corrections.

**Discovery candidates (17 candidate variables, all from local PBP/box and DuckDB-readable moneypuck tables; all added to count/gate features, logged, and included in BH/Holm):**
`blocked_mean10, hits_mean10, pim_mean10, giveaways_mean10, takeaways_mean10, faceoff_pct10, rest_days, b2b, is_home, pp_usage_per_toi10, zero_sog_rate10, zero_pts_rate10, team_hd_for10, team_sog_for10, opp_hd_against10, opp_goals_against10, opp_goalie_savepct10` (plus the H1/H2 core: `toi_mean10, shifts_mean10, ppg_mean10, team_xgf10, opp_xga10`).
All candidates were tested via walk-forward fold coefficient sign consistency (3 folds; minimum sign-test p = 0.25, so none passes BH/Holm). Largest fold-consistent count effects: `pp_usage_per_toi10` (+0.16 to +0.18 points), `blocked_mean10` (−0.069), `hits_mean10` (−0.055), `is_home` (+0.035); for the gate, lagged TOI dominates (see H1). Full per-candidate coefficients are in the JSON.

## F3 / Kalshi coverage statement

F3 uses the full Dec-2026 `quote_time_log` + `results.jsonl` resolution: 16 ET dates (>=15 required), 5,114 settled contract rows (2,557 markets) matched to the player panel. Kalshi NHL offers only `prop_points`, not SOG; therefore the SOG 2026-27 fold is predictive diagnostics only (no price/ROI claim). No synthetic rows, no `translated_main_fair`, no RFQ/nth-root smear, no maker-fill claim (no maker ROI claimed; shadow_quotes.db not opened).

## Why it failed / next branches

The two-part decomposition is empirically near-degenerate here: the estimated structural-zero share is small, ZINB alpha sits at the lower bound for points, and the gate/count covariates add almost nothing OOS over NB2. The market already prices the opponent-goalie and team-xG signal that the count mean captures; the residual model error is larger than the market's. SOG has no Kalshi market and the book-contract SOG model is worse than market with negative ROI.

**Next branches (2):**
1. **Role- and game-state-conditioned opportunity gate:** replace box-score proxies (PP goals, TOI) with true power-play time and line-deployment/PBP shift data, and test a hurdle only for depth/bench roles where structural zeros are actually plausible; require matched NB2 baseline and real-price ROI.
2. **Points-only market-relative recalibration with Kalshi:** test whether the F2 points model's small calibration edge (+7–8% ROI but CI crossing zero) survives an explicit market-residual shrinkage layer and a forward-only Kalshi paper book on points (15+ ET-date rolling window) before any edge claim.

## Limitations

- 2023-24 has no priced OOS fold in this split (training only by preregistration); SOG has no F3 Kalshi market.
- Book-contract `fair`/`ask` has no exchange bid/ask; spread was filtered by the half-spread proxy `|ask - fair| <= 0.05`, not a true book spread.
- Historical moneypuck team context is 12–25% missing for pre-2022 training seasons (median-imputed); recent seasons are ~0% missing.
- Player matching used last name + first initial + game (2026-27 also team); ambiguous duplicate keys were dropped (452 panel rows), and 4 fs legs were unmatched.
- No maker-fill adverse-selection claim is made. Candidate multiplicity sign tests have only 3 folds (minimum possible p=0.25); they are included as required but have low power.

## Verdict

**NO EDGE.** The two-part ZIP/ZINB hypothesis is rejected: all 24 fits converged, ZINB vs NB2 differences are tiny and non-significant, models do not beat B1_market_close/Kalshi mid on Brier and log-loss in most folds, and no real-price ROI cell passes the bootstrap-CI, fold-consistency, and multiplicity gates.

## Five-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)

1. **OOS metric:** ZINB points Brier 0.2448/0.2366/0.1350 vs market 0.2421/0.2393/0.1319 (F1/F2/F3); ZINB SOG Brier 0.2510/0.2464 vs market 0.2463/0.2426; ZINB−NB2 dBrier at most −0.00043 (p=0.052).
2. **95% CI:** all 20 ROI cells have either game- or ET-date-clustered 95% bootstrap CI lower bound <= 0 (best F2 points ZINB ROI +8.15%, game CI [-3.5%, +19.4%], date CI [-1.9%, +18.7%]).
3. **n:** 20,298 matched historical real-vig legs across F1/F2 (points/SOG) + 5,114 Kalshi F3 points contract rows (2,557 markets, 16 ET dates); ZINB bets 360–891 per cell.
4. **Verdict:** NO EDGE (high confidence); multiplicity BH/Holm min 0.000, 12 passing cells are non-edge (F2 ROI placebo or F3 model worse than market).
5. **Artifacts:** `research/freebuff_runs/fbq1008_stat_nhl_zip_zinb_goalie_adjusted_points.py`, `.json`, `.md`; work scripts/metrics in `research/freebuff_runs/fbq1008_work/`; raw prediction dump deleted per NO-EDGE disk hygiene.

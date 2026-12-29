# FBQ-892 — Dirichlet-Multinomial Player Share of Team Total vs Player PTS Ladder Asks

**Verdict: NO EDGE.** Child of FBQ-AC1228-3 (team-points conservation trigger NO EDGE). Strongest counterargument: bench points and unlisted rotation players make the ladder-median sum noisy, so a coherence gap can be a legitimate pricing difference rather than mispricing; the data confirm this — the gap does not survive fees, placebo, or multiplicity.

Research only. No orders. No protected DB opened. No live process or model touched. Nothing pushed.

## 1. What was tested

Hypothesis: games where the sum of ladder-implied player PTS medians deviates from the team-total line predict which side of player rungs is mispriced. Full-time coherence model: player points are a Dirichlet-multinomial share of the team total.

- **Shares:** prior player share q = prior player ppg / prior team ppg, strictly prior games (expanding, shift-1; ppg shrunk toward prior-season ppg with an 8-game pseudo-count so missed games do not bias the share down). Concentration A fit by marginal beta-binomial MLE on training-season full box (2023-24..2025-26 for historical folds; Dec 3-10 current-season box for the Dec test).
- **Model p:** p_model = P(pts > line) = BetaBinom.sf(floor(line), n=round(T_line), a=Aq, b=A(1-q)), anchored to the team-total line T_line.
- **Coherence gap:** gap = sum(player ladder medians) - c_train * T_team. Positive gap = player ladders collectively priced too high vs the team-total market (bet under); negative = too low (bet over).
- **Fixed split:** historical season WF (F1 train 2023-24 -> test 2024-25; F2 train 2023-24..24-25 -> test 25-26); Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27 ET. No Nov 28-29 data used.

## 2. Data coverage and guardrails

- Quote-time log snapshots read: 587. Full results.jsonl settled tickers (all sports/series): 33925. Settled KXNBAPTS tickers joined to results.jsonl: 4345 on 19 ET dates (4345 rung rows). Result counts: {'no': 2642, 'yes': 1719, 'scalar': 113}.
- Dec test ET dates with box coverage and DNP exclusion: ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'] (n=11). Full test window has 12 settled ET dates; Dec 27 lacks box scores here and is excluded from ROI cells.
- CoS-064: no translated_main_fair / zero-vig synthetic rows used. Dec cells use real Kalshi pre-tip asks with taker fee ceil(7 p (1-p) 100)/100, spread <= 0.05, DNP excluded. Historical diagnostics use real-vig book consensus po/pu.
- ET slate dates from America/New_York conversion (no UTC [:10] slicing). No maker-ROI claim was made (only taker asks; shadow quote maker sim not needed).
- Local compute only (small joins/MLE/bootstrap on <100k rows; no protected DB; no Agent37 upload needed).

## 3. Historical walk-forward (book-proxy diagnostics)

| Fold | Test season | A | c_train | Brier model | Brier close | LogLoss model | LogLoss close |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 2024-25 | 28.0 | 0.876 | 0.2687 | 0.2491 | 0.7399 | 0.6913 |
| F2 | 2025-26 | 29.3 | 0.860 | 0.2672 | 0.2495 | 0.7360 | 0.6921 |

Historical cells (fee-adjusted, book consensus po/pu, cluster CIs):

| Cell | n | Dates | Hit | Mean ask | ROI | CI lo (game) | CI lo (date) | p | BH q | Holm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1_gap_sign_all | 6560 | 162 | 0.502 | 0.534 | -9.5% | -11.4% | -11.4% | 1.000 | 1.000 | 1.000 |
| F1_gap_sign_star_high | 3327 | 156 | 0.509 | 0.534 | -8.2% | -10.8% | -10.7% | 1.000 | 1.000 | 1.000 |
| F1_gap_sign_star_low | 3233 | 153 | 0.495 | 0.534 | -10.8% | -13.4% | -13.3% | 1.000 | 1.000 | 1.000 |
| F1_gap_sign_3pm_high | 4720 | 159 | 0.502 | 0.534 | -9.6% | -11.6% | -11.7% | 1.000 | 1.000 | 1.000 |
| F1_gap_sign_3pm_low | 1840 | 128 | 0.503 | 0.534 | -9.3% | -12.8% | -12.9% | 1.000 | 1.000 | 1.000 |
| F1_gap_sign_b2b | 1001 | 74 | 0.510 | 0.534 | -8.0% | -12.9% | -13.5% | 0.999 | 1.000 | 1.000 |
| F1_gap_sign_rested | 5559 | 160 | 0.501 | 0.534 | -9.7% | -11.6% | -11.6% | 1.000 | 1.000 | 1.000 |
| F1_dirichlet_yes_0.03 | 1059 | 156 | 0.494 | 0.536 | -11.3% | -16.3% | -16.9% | 1.000 | 1.000 | 1.000 |
| F1_dirichlet_no_0.03 | 4200 | 162 | 0.519 | 0.534 | -6.4% | -8.7% | -8.6% | 1.000 | 1.000 | 1.000 |
| F1_dirichlet_yes_0.05 | 769 | 151 | 0.497 | 0.536 | -10.6% | -16.9% | -17.0% | 1.000 | 1.000 | 1.000 |
| F1_dirichlet_no_0.05 | 3697 | 162 | 0.513 | 0.534 | -7.5% | -9.9% | -9.9% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_all | 6397 | 161 | 0.504 | 0.534 | -9.1% | -10.9% | -11.0% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_star_high | 2771 | 151 | 0.508 | 0.535 | -8.4% | -11.4% | -11.4% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_star_low | 3626 | 157 | 0.500 | 0.534 | -9.7% | -12.2% | -12.3% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_3pm_high | 3664 | 153 | 0.502 | 0.534 | -9.3% | -11.8% | -11.7% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_3pm_low | 2733 | 149 | 0.505 | 0.534 | -8.9% | -11.7% | -11.5% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_b2b | 939 | 76 | 0.502 | 0.534 | -9.5% | -14.2% | -14.2% | 1.000 | 1.000 | 1.000 |
| F2_gap_sign_rested | 5458 | 160 | 0.504 | 0.534 | -9.1% | -11.2% | -11.1% | 1.000 | 1.000 | 1.000 |
| F2_dirichlet_yes_0.03 | 1219 | 158 | 0.499 | 0.532 | -9.6% | -14.3% | -14.0% | 1.000 | 1.000 | 1.000 |
| F2_dirichlet_no_0.03 | 3974 | 161 | 0.522 | 0.534 | -5.7% | -8.3% | -8.3% | 1.000 | 1.000 | 1.000 |
| F2_dirichlet_yes_0.05 | 951 | 154 | 0.493 | 0.531 | -10.6% | -16.2% | -15.6% | 1.000 | 1.000 | 1.000 |
| F2_dirichlet_no_0.05 | 3515 | 161 | 0.523 | 0.534 | -5.6% | -8.5% | -8.6% | 1.000 | 1.000 | 1.000 |

## 4. Dec-2026 Kalshi real-ask test (Dec 11-27 ET)

- A_dec (fit Dec 3-10) = 27.5 (n_fit=726); c_dec = 0.805; gap abs top-tercile threshold = 8.029.
- Test rungs (DNP excluded, valid book, box available): n=2209 over 81 games and 11 ET dates. Mean p_model=0.364, mean outcome yes=0.385, mean Kalshi mid=0.388.
- **Brier / log-loss (YES rungs):** model 0.1607 / 0.4989 vs Kalshi mid 0.1526 / 0.4772.
- **B1 market close subset** (sharp player_points main lines matched, n=248, 8 dates): model Brier/logloss 0.2417/0.6853 vs B1 0.2225/0.6365 vs Kalshi mid 0.2205.

Dec real-ask cells (fee-adjusted, spread<=0.05, DNP excluded, price-matched placebo):

| Cell | Kind | n | Games | Dates | Hit | Mean ask | ROI | CI lo (game) | CI lo (date) | p | BH q | Holm | Placebo ROI | p>placebo |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gap_sign_all | gap_sign | 2200 | 81 | 11 | 0.490 | 0.499 | -4.9% | -12.1% | -11.0% | 0.953 | 1.000 | 1.000 | -3.5% | 0.672 |
| gap_sign_abs_top_tercile | gap_sign | 978 | 52 | 11 | 0.512 | 0.502 | +2.5% | -9.3% | -8.9% | 0.355 | 1.000 | 1.000 | -2.9% | 0.154 |
| gap_sign_price_mid | gap_sign | 122 | 51 | 10 | 0.492 | 0.498 | -3.3% | -24.8% | -23.1% | 0.633 | 1.000 | 1.000 | -4.1% | 0.458 |
| dirichlet_yes_0.03 | dirichlet | 706 | 77 | 11 | 0.200 | 0.199 | -2.9% | -22.6% | -26.7% | 0.610 | 1.000 | 1.000 | -0.5% | 0.572 |
| dirichlet_no_0.03 | dirichlet | 949 | 81 | 11 | 0.412 | 0.414 | -0.8% | -11.7% | -10.0% | 0.556 | 1.000 | 1.000 | -5.2% | 0.199 |
| dirichlet_yes_0.05 | dirichlet | 495 | 71 | 11 | 0.206 | 0.201 | +2.5% | -21.7% | -22.3% | 0.424 | 1.000 | 1.000 | -0.6% | 0.408 |
| dirichlet_no_0.05 | dirichlet | 785 | 80 | 11 | 0.396 | 0.383 | +3.0% | -10.9% | -8.4% | 0.347 | 1.000 | 1.000 | -5.4% | 0.095 |
| gap_dirichlet_agree_003 | dirichlet+gap | 845 | 79 | 11 | 0.315 | 0.309 | -1.9% | -18.9% | -12.8% | 0.619 | 1.000 | 1.000 | -2.0% | 0.483 |
| gap_sign_star_high | feature | 1175 | 57 | 11 | 0.499 | 0.502 | +1.5% | -8.1% | -6.3% | 0.381 | 1.000 | 1.000 | -3.5% | 0.159 |
| gap_sign_star_low | feature | 1025 | 50 | 10 | 0.479 | 0.496 | -12.1% | -21.7% | -20.3% | 0.999 | 1.000 | 1.000 | -3.1% | 0.950 |
| gap_sign_3pm_high | feature | 1251 | 57 | 11 | 0.484 | 0.490 | -7.9% | -16.9% | -13.6% | 0.968 | 1.000 | 1.000 | -3.2% | 0.846 |
| gap_sign_3pm_low | feature | 949 | 47 | 10 | 0.496 | 0.511 | -0.8% | -12.8% | -13.1% | 0.591 | 1.000 | 1.000 | -2.9% | 0.328 |
| gap_sign_b2b | feature | 244 | 16 | 4 | 0.414 | 0.457 | -17.4% | -40.7% | -30.1% | 0.936 | 1.000 | 1.000 | -3.3% | 0.900 |
| gap_sign_rested | feature | 1956 | 77 | 11 | 0.499 | 0.504 | -3.3% | -10.8% | -11.1% | 0.801 | 1.000 | 1.000 | -4.3% | 0.428 |

## 5. Feature discovery (WF-tested candidate variables)

- **rest_days / back-to-back** (schedule/fatigue): split gap-sign strategy into rest<=1 and rest>=2. Reported as `*_b2b` and `*_rested` cells in both windows.
- **star_concentration** (prior top-2 share of team points): split high/low at the training median. Reported as `*_star_high` / `*_star_low`.
- **team_3pm_share** (prior 3PM points share of team points, shot-diet geometry): split high/low at the training median. Reported as `*_3pm_high` / `*_3pm_low`.
None of the feature-conditioned cells reaches a positive, multiplicity-surviving ROI in the Dec real-ask window (see table and BH/Holm columns).

## 6. Why it missed and next branches

1. **Weak coherence signal after fees.** Beta-binomial p_model anchored to the team total does not beat Kalshi mid on Brier/log-loss, and the gap-sign cells lose money after the taker fee. The ladder-median sum is dominated by which players the book/Kalshi happens to list, so bench points add noise rather than edge.
2. **Power and date coverage.** The fixed Dec test has fewer than 15 ET dates with box coverage, so the EDGE gate cannot be met even before ROI.
- **Next branch 1:** condition the Dirichlet model on full rotation/bench allocation (explicit minutes and unlisted-player residual), and evaluate on a larger multi-season real-ask archive.
- **Next branch 2:** capture pre-scratch, sub-minute quotes and test the NO side of over-biased ladders with an explicit minutes-reallocation model, using 15+ ET dates and pre-registered cells.

## 7. Confidence and files

- Confidence in **NO EDGE**: moderate-high for the Dec real-ask test (19 settled Dec dates overall; 12 in test, 11 with box); the model is fully OOS and all cells are reported with BH/Holm.
- Script: `research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.py`
- Metrics: `research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.json`
- OOS predictions CSV not written (verdict is not EDGE or DEPLOYABLE FIX).

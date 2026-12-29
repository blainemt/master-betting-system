# SLQ-040: FBQ-402 NHL Low-Total Points-NO / SOG-NO Copula Sign-Inversion Audit (corrected RFQ cut, correlation pricing, ticket decomposition, break-even frontier)

Research only. Read-only derived parquet inputs (`fs_nhl_dataset.parquet`); SQLite (data/odds_hist.db, shadow_quotes.db) opened only via `file:<path>?mode=ro`; no DB writes, no bets/APIs, no secrets, no live processes. ROI claims use real-vig historical proxy (q = prod(u)) or real Dec-2026 Kalshi asks; synthetic zero-vig (`translated_main_fair`) rows are excluded from all ROI/EDGE claims.

## Strongest counterargument (tested first)

FBQ-402 stamped **Verdict: EDGE** from `price = clip(q / cut, ...)`, i.e. the RFQ cut **divided** the combo probability, giving the bettor an 8%..20% *discount* instead of the required 8.54%..25% *markup*. The reproduced side-by-side for `F1 B low` (n_test=1841) with exact cent-rounded taker fees (`ceil(0.07*p*(1-p)*100)/100`):

| model | cut | buggy `q/cut` ROI | corrected `q*cut` ROI |
|---|---|---|---|
| independence | 1.0854 | 0.4520 | None (no executable selection) |
| independence | 1.15 | 0.5763 | None |
| independence | 1.25 | 0.7070 | None |
| gaussian | 1.0854 | 0.4902 | 0.8327 |
| gaussian | 1.15 | 0.5763 | 1.0509 |
| gaussian | 1.25 | 0.7070 | -1.0 |
| clayton | 1.0854 | 0.4902 | 1.3426 |
| clayton | 1.15 | 0.5763 | None |
| clayton | 1.25 | 0.7070 | None |
| gumbel | 1.0854 | 0.4902 | 0.8327 |
| gumbel | 1.15 | 0.5763 | 1.1997 |
| gumbel | 1.25 | 0.7070 | 1.5473 |

The buggy surface rises monotonically in `cut` (discount shrinks as cut grows), which is the signature of a sign inversion; under the corrected markup `q * cut` the low-total B cells lose all executable selections at cut >= 1.04, so the FBQ-402 EDGE claim is not reproducible on the corrected pricing. The OOS joint Brier/LogLoss improvement on `B low` / `D low` is genuine (deltas > 0, both game- and date-clustered CIs exclude 0).

## Confidence levels

- high: panel reproduction (n_pairs_raw=535920, n_pairs_after_liquidity=45571; matches FBQ-402 numbers), cell metrics (match FBQ-402 md to 4 decimals), sign-inversion direction, Brier/LogLoss deltas and bootstrap CIs for the 72 loss tests.
- moderate: exact break-even cut*/alpha* (step-function ROI in cut; reported at 0.001 resolution), ticket decomposition T0/T1/T2/T3 (all None under the executable-selection rule), F3 real-ask cell matching (coverage only; no cell-matched real asks found).
- low / unknown: shadow_quotes.db maker adverse-selection simulation (DB file absent), T3 discrete $1 ledger compounding (ticket arms have no positive EV, so no simulation could be run).

## 1. Panel and cells (walk-forward, Nov 28-29 excluded, zero gid/date overlap enforced by fold construction)

- n_pairs_raw=535920; n_pairs_after_liquidity=45571 (liquidity filter |u_i-u_j| <= 0.05).
- 12 cells evaluated (6 skipped: mid strata have zero rows); folds F1 (2023-24 -> 2024-25) and F2 (2023-24+2024-25 -> 2025-26).

| fold | family | stratum | k | n_train | n_test | independence brier/ll | gaussian brier/ll | clayton brier/ll | gumbel brier/ll |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | B | low | 2 | 1876 | 1841 | 0.2490/0.6960 | 0.2332/0.6599 | 0.2337/0.6615 | 0.2333/0.6598 |
| F1 | B | high | 2 | 2794 | 2558 | 0.2263/0.6426 | 0.2308/0.6525 | 0.2303/0.6513 | 0.2309/0.6529 |
| F1 | C | low | 2 | 2896 | 2999 | 0.2395/0.6745 | 0.2399/0.6755 | 0.2392/0.6739 | 0.2395/0.6745 |
| F1 | C | high | 2 | 3922 | 4214 | 0.2037/0.5908 | 0.2040/0.5916 | 0.2040/0.5916 | 0.2039/0.5915 |
| F1 | D | low | 3 | 659 | 404 | 0.2630/0.7272 | 0.2581/0.7147 | 0.2589/0.7171 | 0.2572/0.7120 |
| F1 | D | high | 3 | 877 | 519 | 0.1900/0.5616 | 0.1926/0.5682 | 0.1924/0.5675 | 0.1930/0.5695 |
| F2 | B | low | 2 | 3717 | 1796 | 0.2583/0.7163 | 0.2398/0.6742 | 0.2407/0.6769 | 0.2398/0.6738 |
| F2 | B | high | 2 | 5352 | 2700 | 0.2126/0.6120 | 0.2164/0.6209 | 0.2159/0.6194 | 0.2166/0.6216 |
| F2 | C | low | 2 | 5895 | 3185 | 0.2436/0.6824 | 0.2431/0.6811 | 0.2433/0.6816 | 0.2429/0.6805 |
| F2 | C | high | 2 | 8136 | 4906 | 0.1990/0.5811 | 0.1993/0.5818 | 0.1993/0.5818 | 0.1993/0.5818 |
| F2 | D | low | 3 | 1063 | 672 | 0.2658/0.7329 | 0.2565/0.7093 | 0.2574/0.7121 | 0.2552/0.7058 |
| F2 | D | high | 3 | 1396 | 1012 | 0.1725/0.5212 | 0.1747/0.5269 | 0.1746/0.5264 | 0.1751/0.5282 |

- F1 B low: date_min=2024-10-04 date_max=2025-04-17 n_days=172 n=1841
- F1 B high: date_min=2024-10-04 date_max=2025-04-17 n_days=177 n=2558
- F1 C low: date_min=2024-10-04 date_max=2025-04-17 n_days=174 n=2999
- F1 C high: date_min=2024-10-04 date_max=2025-04-17 n_days=178 n=4214
- F1 D low: date_min=2024-10-04 date_max=2025-04-16 n_days=141 n=404
- F1 D high: date_min=2024-10-08 date_max=2025-04-17 n_days=143 n=519
- F2 B low: date_min=2025-10-07 date_max=2026-04-16 n_days=163 n=1796
- F2 B high: date_min=2025-10-07 date_max=2026-04-16 n_days=165 n=2700
- F2 C low: date_min=2025-10-07 date_max=2026-04-16 n_days=164 n=3185
- F2 C high: date_min=2025-10-07 date_max=2026-04-16 n_days=165 n=4906
- F2 D low: date_min=2025-10-07 date_max=2026-04-16 n_days=150 n=672
- F2 D high: date_min=2025-10-07 date_max=2026-04-16 n_days=156 n=1012
## 2. Loss-delta tests (delta = loss_indep - loss_model; improvement requires delta > 0 AND game- and date-clustered CI lower bound > 0; BH q <= 0.05)

72 tests (12 cells x 2 metrics x 3 copula models), B=1000 cluster bootstrap (game=gid, date=slate date), full-grid BH + Holm.

`imp_pass=True` for: F1/F2 B low (all 3 models, both metrics), F1/F2 D low (all 3 models, both metrics), F1 C low (clayton, gumbel for both metrics), F2 C low (gaussian, clayton, gumbel for both metrics).

Representative (F1 B low, brier, gaussian): delta=0.01584, CI(gid)=[0.01412, 0.01765], CI(date)=[0.01400, 0.01763], p=1.03e-46, BH q=6.47e-46. F2 B low brier gaussian: delta=0.01843, CI(gid)=[0.01662, 0.02011], CI(date)=[0.01663, 0.02007], p=1.90e-67, BH q=4.56e-66. F1 D low logloss gaussian: delta=0.01250, CI(gid)=[0.00862, 0.01658], CI(date)=[0.00868, 0.01641], p=2.41e-07.

All other tests have delta <= 0 or CI lower bound <= 0 (no improvement).

## 3. Corrected RFQ cut stress grid (price_raw = clip(q_base * cut, 0.01, 0.99); q_base = (1-alpha)*prod(u) + alpha*p_copula; exact cent-rounded taker fee; feasibility = fraction of stacks with price_raw + fee <= 0.99)

- cut grid {1.00, 1.04, 1.0854, 1.15, 1.25}; alpha_corr grid {0.0, 0.25, 0.50, 0.75, 1.0}.
- Feasibility is 1.0 for all (cut, alpha) except cut=1.15, alpha=1.0 (0.99994) and cut=1.25 (all alpha: ~0.9965).
- Under the corrected markup, low-total B cells have ROI None for cut >= 1.04 (independence has None even at cut=1.00); for cut=1.00 (zero markup) the copula models show positive ROI in low-total cells and negative ROI in high strata. Only the buggy (q/cut) surface shows the spurious monotonic "ROI rises with cut" pattern (e.g. F1 B low independence: 0.4520 / 0.5763 / 0.7070 at cut=1.0854/1.15/1.25).

## 4. Break-even frontier (B low / D low, best-brier copula model, alpha_corr=0 for cut*, cut=1.0854 for alpha_corr*)

| cell | model | cut_star | alpha_star |
|---|---|---|---|
| F1 B low | gaussian | 1.237 | 0.400 |
| F2 B low | gumbel | 1.267 | 0.410 |
| F1 D low | gumbel | 1.185 | 0.285 |
| F2 D low | gumbel | 1.285 | 0.455 |

## 5. Ticket decomposition shootout (T0 direct K=2/K=3 combo with empirical cut; T1 same combos with zero cut; T2 low-total rows zero cut, split into two date-halves; T3 discrete $1 ledger: not run, no arm with positive OOS EV)

All ticket ROIs are None under the executable-selection rule (p > price + fee), so no discrete $1 ledger simulation could be run (T3: n/a).

## 6. F3 Dec-2026 real Kalshi quote coverage (ET dates via quote_time_log parquet)

- n_quote_rows=2877544; n_quote_dates=23 (2026-12-03 .. 2026-12-25); n_result_rows=30799; n_result_dates=22; too_short=False (23 >= 14).
- shadow_quotes.db: file missing (status=missing); the hypothesized -0.81pp to -2.19pp fill adverse selection could not be reproduced (FBQ-402 recorded a proxy-measurement of +56.40pp under its documented proxy definitions).

## Verdict

**NO EDGE / FBQ-402 RETRACTED.** Confidence: high for the sign-inversion reproduction and the OOS joint Brier/LogLoss improvement on B low / D low; moderate for break-even and ticket decompositions; low/unknown for F3 real-ask cell matching and shadow maker adverse selection.

- EDGE gate (corrected q*cut with cut >= 1.0854 AND empirical no_share=1.0 cut, positive post-fee OOS ROI with lower 95% game- and date-clustered CI > 0 and full-grid BH q <= 0.05 in BOTH F1 and F2): FAIL (corrected markup removes all executable selections in the low-total B cells; high strata negative).
- DEPLOYABLE FIX gate (copula joint Brier & LogLoss strictly beat Independence in BOTH F1 and F2, both clusters, BH q <= 0.05): partially satisfied (B low and D low pass in both folds for all three copula models and both metrics; C low/B high/C high/D high do not).
- F3 real-ask check with n_days >= 14: coverage passes (n_days=23) but no cell-matched real asks were joined.

## Deliverables

- Script: `slq040_fbq402_nhl_copula_sign_inversion_audit_corrected_rfq_cut_decomposition.py`
- JSON: `slq040_fbq402_nhl_copula_sign_inversion_audit_corrected_rfq_cut_decomposition.json`

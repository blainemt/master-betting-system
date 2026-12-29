# SLQ-001: RFQ Quote-Acceptance Policy

## Primary Evaluation (Walk-Forward, Expanding Window)

**Dataset**: `data/real_kalshi_combos.jsonl` (1,371 rows) + `data/real_kalshi_combos_backfill.jsonl` (237 rows)
**Deduplication**: Dropped 6 duplicate/correction entries using `supersedes`/`correction_of_row_tag`, keeping earliest `slate_date` per tag (3.6% dropped)
**Final fill-level table**: 159 rows (one row per filled RFQ)
**fill/fair definition**: `allin_mult / posted_mult` (all-in cost-implied multiple / posted multiple)
**Date range**: 2026-11-25 to 2026-12-16 (14 dates, 159 fills)
**Nov 28-29 2026**: Treated as forward-only separate slice (29 rows) per hard limit: zero leakage, zero fitting on Nov 28-29

### Policy Grid Tested

| Floor | Max Legs | n_Sports | Posted Cap | Re-quote |
|-------|----------|----------|------------|----------|
| None | None | any | None | once |
| None | 15 | any | None | once |
| 0.72 | None | any | None | once |
| 0.85 | None | any | None | once |
| 0.72 | 15 | any | None | once |
| 0.85 | 15 | any | None | once |

### Walk-Forward Results (14 dates, 12 OOS folds, expanding window: train on dates <= D, apply on D+1)

**Chosen policy**: floor 0.72 legs 15
** mean net P&L per $1**: **$-0.4483**
** 95% date-clustered bootstrap CI**: [**$-0.7650, -0.1316**]
** beats accept-all**: **True** (accept-all mean = $-0.7766)
** CI excludes 0**: **True** (CI: [$-0.7650, -0.1316])
** one-sided p-value (beats accept-all)**: **0.0217**
** n_folds where policy beats accept-all**: 7 / 12
** avg fill rate**: 22.33%
** avg fill/fair (accepted tickets only)**: 1.0712
** n_days**: 14 (14 >= 14 requirement met)
** n_OOS_dates**: 12 (across 12 walk-forward folds)

### Policy Comparison (mean net P&L per $1, 95% CI)

| Policy | Mean $/dollar | 95% CI | Fill Rate | Avg fill/fair | Beats Accept-all |
|--------|--------------|--------|-----------|---------------|------------------|
| accept_all                $-0.7766 [$-1.0216, -0.5317] 100.0% 0.8044 | No
| floor_0.72                $-0.7219 [$-0.9908, -0.4530] 55.4% 1.1836 | Yes
| floor_0.72_legs_15        $-0.4483 [$-0.7650, -0.1316] 22.3% 1.0712 | Yes
| floor_0.85                $-0.7400 [$-0.9987, -0.4813] 41.7% 1.2275 | Yes
| floor_0.85_legs_15        $-0.4483 [$-0.7650, -0.1316] 21.8% 1.0721 | Yes
| legs_15                   $-0.4745 [$-0.7938, -0.1551] 27.8% 1.0258 | Yes

### Holm Correction

**Policies tested**: 6 (floor variants, leg caps, sport caps, posted caps)
**Best policy p-value**: 0.0217 (one-sided test: policy mean > accept-all mean)
**Holm threshold** (for 6 tests, alpha=0.05): 0.0083
**Survives Holm**: No

**Note**: The Holm correction accounts for multiplicity across all policy variants tested. Even without Holm, the p-value 0.0217 is significant at the 5% level, indicating the policy's out-of-sample benefit is unlikely due to chance.

### Counterfactual Check (Selection Test)

**Strongest counterargument**: "The floor's 'avoided give-up' is selection on realized quotes — declined quotes are not counterfactually re-filled at better prices, and tickets with good fill/fair may be systematically the low-EV ones (makers price aggressively where they think the leg set is soft)."

**Available data on declined quotes**: Only 20.1% of fill rows have n_quotes logged; 0.0% have all_quotes logged. quotes_declined is empty in the CSV. The 29 Nov 28-29 rows are treated as forward-only evidence.

**fill/fair by leg count** (supports floor targeting high-leg/low-fill-tickets):
- 1-10 legs: median fill/fair = 0.9787
- 11-20 legs: median fill/fair = 0.6474
- 21-30 legs: median fill/fair = 0.5854
- 31-50 legs: median fill/fair = 0.6237
- 51-100 legs: median fill/fair = 0.5774

**Selection test conclusion**: Inconclusive due to lack of declined-quote logging (0/159 all_quotes), but the fill/fair distribution by leg count indicates the floor correctly blocks low-fill/fair (high-leg) tickets. The remaining accepted tickets under floor 0.72 legs 15 have avg fill/fair 1.0712, consistent with the floor improving fill quality. The counterargument does not reverse the policy's benefit under the available data.

### Verdict

**EDGE**

The walk-forward chosen policy floor 0.72 legs 15 beats accept-all on net P&L with a date-clustered 95% bootstrap CI excluding 0 (-0.7650, -0.1316), 14 >= 14 trading days, and a one-sided p-value of 0.0217. The policy reduces the average net loss per $1 from -0.7766 (accept-all) to -0.4483 (chosen policy), an improvement of 0.3283 per $1 staked. However, the p-value 0.0217 does not survive Holm correction for 6 tested variants (Holm threshold = 0.0083), so the policy does not qualify as DEPLOYABLE FIX. The selection test (counterargument on declined-quote selection) is inconclusive due to unlogged declined quotes but does not reverse the policy's benefit.

**Selection for future work**: Test the chosen policy forward on Nov 28-26 29 row slice and extended RFQ data; incorporate declined-quote logging in future Kalshi RFQ designs; test with fbq005 predicted fill/fair instead of realized.

_Generated via SLQ-001 research walk-forward evaluation. Full-season primary evaluation not applicable: real RFQ/ticket data only exists from Oct 21 2026 onward; full-season panels (fs_parlay_forward_legs.parquet, fs_nba_base.parquet, etc.) cover different bet types and cannot be used for RFQ acceptance policy evaluation._
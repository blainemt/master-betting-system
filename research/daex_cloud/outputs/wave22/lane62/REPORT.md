# Lane 62 — Synthetic combo-multiplier math under the 16-leg Dabble cap

**Verdict: REPRODUCED** against the earlier synthetic pattern: correlation adjustment and summed per-leg fees reorder within-sport rankings in all six core sports, while a single combo-contract fee does not reorder any sport.

**ALL RESULTS ARE SYNTHETIC.** Research only; no real market data, no real out-of-sample edge, no orders submitted, no network or database access, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane62/` was written. Synthetic dates span 2026-10-15 through 2026-12-19, all on or before 2026-12-26 and clear of the Dec 28 2026–Feb 25 2027 holdout window.

## Reorder findings by sport

| Sport | Correlation vs independence reorders? (inversions) | Single combo fee vs unfeed reorders? (inversions) | Summed per-leg fees vs unfeed reorder? (inversions) |
|---|---|---|---|
| NBA | Yes (10) | No (0) | Yes (4) |
| NFL | Yes (10) | No (0) | Yes (4) |
| NHL | Yes (10) | No (0) | Yes (4) |
| NCAAB | Yes (10) | No (0) | Yes (4) |
| NCAAF | Yes (10) | No (0) | Yes (4) |
| MLB | Yes (10) | No (0) | Yes (4) |

- Correlation adjustment reorders within-sport rankings in all six sports.
- Single combo-contract fee changes magnitudes but reorders no within-sport ranking in any sport; net multiple is monotone in gross multiple under the stated fee formula.
- Summed per-leg fees reorder within-sport rankings in all six sports because fee sum depends on leg-price dispersion/count, not only on the product of prices.

## 16-leg cap effect

- **Otherwise-legal routes over 16 legs rejected:** **12 total** (2 per core sport: one 17-leg and one 20-leg synthetic Dabble route; all other guards pass, rejected solely with `REJECT_OVER_16_LEG_CAP`).
- **Does enforcing exactly 16 legs change the selected ticket?** **Yes, in all six sports and under all four ranking metrics.**
  - Without the cap, the top synthetic route in every sport is `overcap_<SPORT>_n20_calm_balanced` (20 legs).
  - With the 16-leg cap, the top gross-independence and single-fee ticket in every sport is `rank_<SPORT>_n16_corr_loaded`; the top correlation-adjusted ticket is `rank_<SPORT>_n16_balanced_fee_heavy`.
  - For every sport, capped vs uncapped top selection differs for gross independence, correlation-adjusted, single-fee net, and summed-per-leg-fee net rankings.
- Hypothetical uncapped metric columns for over-cap rows exist only to measure this counterfactual; the actual status of those routes remains `REJECTED` and they are never treated as valid placements.
- Separately, 15-leg Dabble slips are rejected with `REJECT_DABBLE_LEG_COUNT`; valid Dabble slips in the ranking grid have exactly 16 legs.

## Summary tables

| Sport | Valid ranking tickets | Over-16 rejected | Uncapped top (gross) | Capped top (gross) | Capped top (correlation) |
|---|---:|---:|---|---|---|
| NBA | 16 | 2 | overcap_NBA_n20_calm_balanced | rank_NBA_n16_corr_loaded | rank_NBA_n16_balanced_fee_heavy |
| NFL | 16 | 2 | overcap_NFL_n20_calm_balanced | rank_NFL_n16_corr_loaded | rank_NFL_n16_balanced_fee_heavy |
| NHL | 16 | 2 | overcap_NHL_n20_calm_balanced | rank_NHL_n16_corr_loaded | rank_NHL_n16_balanced_fee_heavy |
| NCAAB | 16 | 2 | overcap_NCAAB_n20_calm_balanced | rank_NCAAB_n16_corr_loaded | rank_NCAAB_n16_balanced_fee_heavy |
| NCAAF | 16 | 2 | overcap_NCAAF_n20_calm_balanced | rank_NCAAF_n16_corr_loaded | rank_NCAAF_n16_balanced_fee_heavy |
| MLB | 16 | 2 | overcap_MLB_n20_calm_balanced | rank_MLB_n16_corr_loaded | rank_MLB_n16_balanced_fee_heavy |

- **Tests:** 28 deterministic `unittest` tests, **28/28 passed**.
- **Rows:** `ticket_cases.csv` records 153 synthetic tickets/cases (96 valid ranking tickets + 12 over-cap routes + 45 guard cases).

## Method

1. **Standalone implementation.** No imports from earlier lanes; no external data; standard library only.
2. **Ranking grid.** For each core sport: four synthetic profiles at each of 2, 5, 8, and 16 legs — 16 valid ranking tickets per sport, 96 total. Tickets at 2/5/8 legs are `KALSHI_COMBO` with `protected_picks_enabled=True`; tickets at 16 legs are `DABBLE_SLIP`. Each has a synthetic `$100` dollar stake and leg prices in `(0, 1]`.
3. **Over-cap routes.** For each sport, two otherwise-legal `DABBLE_SLIP` routes at 17 and 20 legs are generated and rejected by the 16-leg cap (`REJECT_OVER_16_LEG_CAP`), yielding 12 cap rejections total.
4. **Validation first.** Stakes and all leg prices are checked before multiplier math. NaN, +/−inf, zero, negative, bool, and non-numeric values are rejected; invalid prices above 1 are also rejected. Non-core sports (soccer, tennis, UFC) are rejected. Dates on or after 2026-12-27 are rejected. Every YES player prop requires exact `YES *PROT` (plain `NO` allowed; lowercase/missing/mixed/whitespace/bare/lowercase-suffix rejected as `REJECT_INVALID_SIDE`). Kalshi routes require `protected_picks_enabled=True`. Dabble slips require exactly 16 legs. Capped safer-ceiling rungs switch to a different player at the same tier (`L4`) via `OK_SAME_TIER_SWAP` and never use a tighter rung; no-alternative cases reject with `REJECT_NO_SAME_TIER_ALTERNATIVE`.
5. **Multiplier math.**
   - Independence: `P_ind = Π p_i`, `M_ind = 1/P_ind = Π(1/p_i)`.
   - Correlation: `corr_factor = 1 + rho*(N-1)` with synthetic `rho in [0,1)`, `P_corr = P_ind*corr_factor` kept below 1, `M_corr = 1/P_corr`.
   - Taker fee: `fee(P) = 0.07*P*(1-P)` dollars per `$1`-notional contract, P in dollars, never multiplied by 100. Example: `fee(0.50) = $0.0175`.
   - Single combo-contract fee: `fee_single = fee(P_combo)` where `P_combo = 1/M_ind`; net multiple `M_ind*(1-fee_single)`.
   - Summed per-leg fees: `fee_leg_sum = Σ fee(p_i)`; net multiple `M_ind*(1-fee_leg_sum)`.
   - Stake-scaled total fees recorded as `stake * M_ind * fee`.
6. **Synthetic profiles.**
   - `calm_balanced`: equal prices at sport base price, `rho=0`.
   - `corr_loaded`: slightly lower equal prices with positive `rho`, so gross independence multiplier rises over `calm_balanced` but correlation-adjusted multiplier falls below it.
   - `balanced_fee_heavy`: equal prices with product `0.89*b^N`; higher summed per-leg fee due to balanced dispersion.
   - `skew_fee_light`: one low-price leg and `N-1` higher-price legs with product `1.004*0.89*b^N`; slightly lower gross multiplier but lower summed fee, so summed-per-leg-fee net ranking flips versus its balanced peer.
   - Dates: NBA 2026-10-15, NFL 2026-10-28, NHL 2026-11-06, NCAAB 2026-11-20, NCAAF 2026-12-04, MLB 2026-12-19.

## Guard confirmations

- Invalid stakes (NaN, inf, zero, negative, bool, numeric string) and invalid leg prices rejected before multiplier math with metric fields empty.
- Soccer, tennis, and UFC rejected with `REJECT_UNSUPPORTED_SPORT`.
- Dates 2026-12-27 and later rejected with `REJECT_DATE_ON_OR_AFTER_2026_12_27`; 2026-12-26 accepted by the date guard.
- Kalshi without `protected_picks_enabled` rejected with `REJECT_KALSHI_PROTECTED_PICKS_REQUIRED`.
- 15-leg Dabble rejected with `REJECT_DABBLE_LEG_COUNT`; 16-leg Dabble valid; 17/20-leg routes rejected with `REJECT_OVER_16_LEG_CAP`.
- Capped player swapped to a different same-tier player despite an uncapped tighter-rung trap; no-same-tier alternative rejected; uncapped player kept.
- All 153 rows have `live_placement=False` and `synthetic=True`.

## Assumptions and limitations

1. Every ticket, stake, price, correlation, and date is synthetic illustration; no real market data or real edge is claimed.
2. Correlation uses the specified synthetic linear shared-factor formula, not a calibrated real probability model.
3. Single combo fee net multiple uses combo contract price `1/M_ind`; correlation-adjusted fee columns also computed and recorded for reference. Summed per-leg fees are illustrative dollars per combo contract.
4. The uncapped comparison uses hypothetical metrics only for otherwise-legal over-16 routes and never changes their rejected status.
5. Ranking is within sport by multiplier/net multiple per `$1` staked; stake scales fee dollars but not ranking order.

## Verified vs hypothesized

- **Verified (synthetic):** guards and fee arithmetic behave as specified; correlation and summed per-leg fees reorder all six sports; single combo-contract fee reorders none; 12 otherwise-legal over-16 routes are rejected; enforcing 16 legs changes the selected ticket in all six sports and all four metrics; 28/28 tests pass and `ticket_cases.csv` matches generated rows.
- **Hypothesized / not tested:** real market correlations, real venue fee rules/rounding, real fills, or profitability. No real out-of-sample edge is claimed.

## Recommended next step / preregistration

Freeze this grid and rules before a later strictly out-of-sample synthetic check using fresh dates on or before 2026-12-26. Preregister 100% agreement on validation status/reason codes, reorder flags, cap-rejection count, and selected-ticket changes, with any live order, network/database access, fee ×100 bug, or capped-player tighter-rung fallback scored as automatic failure. Any use of real data requires separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane62/combo_multiplier_leg_cap.py`
- `outputs/lane62/test_combo_multiplier_leg_cap.py` — 28 deterministic tests, all passing
- `outputs/lane62/ticket_cases.csv` — 153 synthetic rows
- `outputs/lane62/REPORT.md`

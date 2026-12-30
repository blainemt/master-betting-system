# Lane 56 — Synthetic combo-multiplier fee drag and correlation check

**ALL RESULTS ARE SYNTHETIC.** Research only; no real out-of-sample edge is claimed. No orders were submitted, no network or live database was touched, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane56/` was written. Synthetic dates run from 2026-11-03 through 2026-12-22, all on or before 2026-12-26 and outside the Dec 28 2026–Feb 25 2027 holdout window.

## Summary

- **Synthetic ranking grid:** 96 valid combo tickets — for each of the six core sports, four synthetic profiles at each of 2, 3, 5, and 8 legs (16 tickets per sport). All 96 evaluated successfully.
- **Guard-case grid:** 51 additional synthetic tickets recorded in `ticket_cases.csv` (valid/rejected Dabble, invalid stake/price/side, capped-player replacement, non-core sport).
- **Tests:** 25 deterministic `unittest` tests, **25/25 passed**.
- **CSV:** `ticket_cases.csv` contains all 147 synthetic tickets, with validation status, reason code, metrics, and within-sport ranks.

### Per-sport ranking findings (synthetic)

| Sport | Correlation adjustment reorders? (inversions) | Single combo-contract fee reorders? (inversions) | Summed per-leg fees reorder? (inversions) |
|---|---|---|---|
| NBA | Yes (10) | No (0) | Yes (4) |
| NFL | Yes (10) | No (0) | Yes (4) |
| NHL | Yes (8) | No (0) | Yes (4) |
| NCAAB | Yes (10) | No (0) | Yes (4) |
| NCAAF | Yes (10) | No (0) | Yes (4) |
| MLB | Yes (9) | No (0) | Yes (5) |

- **Correlation adjustment:** reorders within-sport rankings in all six sports. Higher assumed correlation lowers the correlation-adjusted multiplier more for longer combos and can move a higher-gross ticket below a lower-gross one. The single fee also preserves ordering against the correlation-adjusted baseline, so there are no single-fee inversions under either baseline.
- **Single combo-contract fee:** does **not** change within-sport rankings in any sport. With `P = 1/M`, net multiple is `M * (1 - 0.07*(1/M)*(1 - 1/M)) = M - 0.07 + 0.07/M`, a strictly increasing function of gross multiplier `M` for `M >= 1`; a monotone fee therefore cannot reorder a ranking. It changes magnitudes, not order.
- **Summed per-leg fees:** **do** change within-sport rankings in all six sports. The sum `Σ 0.07*p_i*(1-p_i)` depends on probability dispersion and leg count, not only on the product of leg prices, so profiles with almost identical gross multipliers can flip order after per-leg fees.

## Method and formulas

1. **Validation before any multiplier math.** Every synthetic ticket carries a dollar stake and each leg carries a dollar price in `(0, 1]`. NaN, +/−inf, zero, negative, bool, and non-numeric stakes or leg prices are rejected before products, multipliers, correlation factors, or fees are computed. Also validated: core-six sport only (soccer/tennis/UFC rejected), synthetic date cap/holdout exclusion, exact side `YES *PROT` for YES player props (plain `NO` allowed; lowercase/missing/mixed/whitespace/`YES` bare/lowercase `*prot` are `REJECT_INVALID_SIDE`), Dabble slips exactly 16 legs, and capped-player same-tier safer-ceiling replacement without ever using a tighter rung.
2. **Independence decimal-product multiplier.** For leg prices `p_i` in dollars, `P_ind = Π p_i` and `M_ind = 1 / P_ind = Π(1/p_i)`.
3. **Correlation-adjusted multiplier (synthetic assumption).** Each ticket has a synthetic positive shared-correlation parameter `rho ∈ [0,1)` and `corr_factor = 1 + rho*(N-1)`. The synthetic joint probability is `P_corr = P_ind * corr_factor` and `M_corr = 1/P_corr`. This is an explicit illustrative adjustment, not a calibrated real-world probability model. All generated tickets kept `P_corr < 1`.
4. **Taker fee.** `taker_fee(P) = 0.07 * P * (1 - P)` in **dollars per contract**, where `P` is the contract price in dollars. Fees are never multiplied by 100. Example: at `P = 0.50`, fee = `$0.0175` per contract.
5. **Two fee conventions.**
   - *Single combo-contract fee:* one fee on the combo contract at its dollar price (`P_ind` for independence or `P_corr` for correlation-adjusted): `fee_single = taker_fee(P_combo)`; `net_multiple = M * (1 - fee_single)` per `$1` of stake.
   - *Summed per-leg fees:* sum each leg's taker fee at its own dollar price: `fee_leg_sum = Σ taker_fee(p_i)` treated as dollars charged per combo contract; `net_multiple = M * (1 - fee_leg_sum)` per `$1` staked.
   - Stake-scaled fee totals are recorded as `stake * M * fee` (for a `$100` ranking-ticket stake). Ranking is by net payout multiple per `$1` staked.
6. **Synthetic ranking profiles.** For each sport and each leg count `N in {2,3,5,8}` four profiles are built:
   - `base_zero_corr`: equal leg prices at the sport base, `rho=0`.
   - `lower_price_high_corr`: equal lower leg prices (so higher gross independence multiplier) with positive `rho`; correlation adjustment flips it below the base profile.
   - `skew_fee_light`: one low-price leg and `N-1` higher-price legs with almost the same product as the balanced profile but a smaller summed fee.
   - `balanced_fee_heavy`: balanced leg prices with a tiny gross edge over `skew_fee_light` but a larger summed fee; per-leg fees flip their net order.

### Worked synthetic NBA 2-leg numbers

| Profile | `P_ind` | `M_ind` | `P_corr` / `M_corr` | Single fee/contract | Per-leg fee sum | Net (single) | Net (per-leg sum) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_zero_corr` | 0.31360 | 3.18878 | 0.31360 / 3.18878 | $0.015068 | $0.034496 | 3.14073 | 3.07878 |
| `lower_price_high_corr` | 0.29585 | 3.38010 | 0.33135 / 3.01795 | $0.014583 | $0.034730 | 3.33081 | 3.26271 |
| `skew_fee_light` | 0.28309 | 3.53249 | 0.28309 / 3.53249 | $0.014206 | $0.023187 | 3.48230 | 3.45058 |
| `balanced_fee_heavy` | 0.28224 | 3.54308 | 0.28224 / 3.54308 | $0.014181 | $0.034863 | 3.49284 | 3.41956 |

- `balanced_fee_heavy` outranks `skew_fee_light` on gross multiplier (3.54308 > 3.53249, ranks 13 vs 14 in NBA N=2), but summed per-leg fees reverse them (3.41956 < 3.45058, ranks 14 vs 13).
- `lower_price_high_corr` outranks `base_zero_corr` on gross independence (3.38010 > 3.18878), but correlation adjustment reverses them (3.01795 < 3.18878).
- Single combo fee leaves the gross order unchanged in both pairs and all sports.

## Ticket-rule guard checks (synthetic examples)

- Every core sport has a valid 16-leg Dabble slip (`VALID`), while 15-leg and 17-leg Dabble slips are rejected with `REJECT_DABBLE_LEG_COUNT`.
- Each core sport has an invalid side example rejected with `REJECT_INVALID_SIDE`; unit tests cover lowercase, missing, mixed-case, whitespace-padded, bare `YES`, lowercase suffix, and exact `YES *PROT` / `NO` acceptance.
- Each core sport has an invalid stake sample (NaN, inf, zero, negative, bool, numeric string across sports) and an invalid price sample (NaN, −inf, zero, negative, bool, numeric string), all rejected before multiplier math with metric columns left empty.
- Each core sport has a capped-player swap passing to a different same-tier player (`OK_SAME_TIER_SWAP`) and a capped-player no-same-tier-alternative example rejected with `REJECT_NO_SAME_TIER_ALT`, despite uncapped tighter-rung and tighter-tier traps. No synthetic ticket uses a tighter rung.
- Soccer, tennis, and UFC examples are rejected with `REJECT_UNSUPPORTED_SPORT`.

## Assumptions and limitations

1. All prices, stakes, probabilities, correlations, and dates are synthetic illustrations; no market quotes or real game outcomes were used.
2. Correlation is modeled with a simple positive shared-factor formula `1 + rho*(N-1)` rather than a calibrated copula or real historical correlation estimate.
3. The summed-per-leg fee convention is an illustrative dollar-per-combo-contract sum of per-leg taker fees; different contract scaling conventions would change fee magnitudes and possibly some rankings.
4. Ranking is within sport by gross/net payout multiplier per dollar staked; stake level ($100) scales fees but does not change the multiplier ranking.
5. Single combo-contract fee monotonicity is a mathematical property of the stated fee formula, not an empirical claim about real fee schedules or rounding.

## Verified vs hypothesized

- **Verified (synthetic):** validation guards reject invalid stakes/prices before multiplier math; exact `*PROT`, Dabble-16, and capped same-tier replacement rules behave as specified; fee formula is computed in dollars without ×100; all 96 ranking tickets evaluate and rank deterministically; correlation reorders all six sports; single combo-contract fee does not reorder any sport; summed per-leg fees reorder all six sports; 25/25 tests pass and `ticket_cases.csv` matches generated rows.
- **Hypothesized / not tested:** real-market correlation structure, real fee schedules/rounding, real fill probabilities, or any real expected-value or profitability edge. This report does not claim a real edge.

## Recommended next step / preregistration

Freeze these formulas, profiles, and ranking metrics before any later synthetic out-of-sample check. Preregister scoring on fresh synthetic tickets dated on or before 2026-12-26 not used here: 100% agreement on validation status/reason codes and ranking order for all variants, with any live order, network/database access, fee ×100 bug, or tighter-rung substitution scored as automatic failure. Any later test using real data would require separate authorization, strict holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane56/combo_fee_drag.py`
- `outputs/lane56/test_combo_fee_drag.py` — 25 deterministic tests, all passing
- `outputs/lane56/ticket_cases.csv` — 147 synthetic ticket/guard rows
- `outputs/lane56/REPORT.md`

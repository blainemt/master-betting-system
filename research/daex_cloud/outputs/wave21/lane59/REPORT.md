# Lane 59 — Independent synthetic audit of Lane 56 combo fee drag and correlation

**Verdict: REPRODUCED.** All three Lane 56 ranking claims held on an independently rebuilt synthetic ranking grid across all six core sports. **Disputed sports: none.**

**ALL RESULTS ARE SYNTHETIC.** Research only; no real out-of-sample edge is claimed. No orders were submitted, no network or live database was accessed, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane59/` was written. Synthetic dates span 2026-10-29 through 2026-12-21, all on or before 2026-12-26 and outside the Dec 28 2026–Feb 25 2027 holdout window.

## Summary

| Sport | Correlation vs independence reorders? (inversions) | Single combo fee vs unfeed reorders? (inversions) | Summed per-leg fees vs unfeed reorder? (inversions) |
|---|---|---|---|
| NBA | Yes (8) | No (0) | Yes (4) |
| NFL | Yes (8) | No (0) | Yes (4) |
| NHL | Yes (8) | No (0) | Yes (4) |
| NCAAB | Yes (9) | No (0) | Yes (5) |
| NCAAF | Yes (8) | No (0) | Yes (4) |
| MLB | Yes (8) | No (0) | Yes (4) |

- **Correlation adjustment:** reorders within-sport rankings in all six sports. With `M_ind = Π(1/p_i)`, synthetic `corr_factor = 1 + rho*(N-1)`, and `M_corr = M_ind / corr_factor`, a higher-correlation ticket that has higher gross independence multiplier can fall below a lower-correlation ticket after adjustment.
- **Single combo-contract fee:** changes magnitudes but reorders **no** within-sport ranking in any sport, under either the independence or correlation-adjusted baseline. For a combo price `P = 1/M`, the single-contract fee is `0.07*P*(1-P)` dollars and net multiple is `M*(1 - 0.07*(1/M)*(1 - 1/M)) = M - 0.07 + 0.07/M`, which is strictly increasing in gross multiple `M >= 1`; a monotone transformation cannot reorder.
- **Summed per-leg fees:** reorder within-sport rankings in all six sports. `Σ 0.07*p_i*(1-p_i)` depends on price dispersion and leg count, not only on `Π p_i`; a balanced ticket with a small gross edge can fall below a skew-priced ticket after summed leg fees.
- **Case-grid note:** Lane 56 reported the same yes/no pattern for all six sports. Exact inversion counts differ slightly because this audit uses fresh synthetic dates, base prices, correlation values, and price-dispersion profiles. No sport disagrees with any Lane 56 claim.
- **Tests:** 25 deterministic `unittest` tests, **25/25 passed**.
- **Rows:** `ticket_cases.csv` records 141 synthetic tickets (96 ranking tickets + 45 guard cases).

## Method

1. **Independent rebuild.** Reimplemented from the Lane 59 specification without importing or depending on Lane 56 files. New profile names, dates, base prices, correlation values, and ladder field names are used.
2. **Ranking grid.** For each of NBA, NFL, NHL, NCAAB, NCAAF, and MLB, four synthetic profiles at each of 2, 3, 5, and 8 legs: 16 ranking tickets per sport, 96 total, each with a `$100` synthetic dollar stake and leg prices in `(0, 1]`.
3. **Independence multiplier.** `P_ind = Π p_i` and `M_ind = 1/P_ind = Π(1/p_i)`.
4. **Correlation adjustment.** Each ticket carries synthetic `rho in [0, 1)`; `corr_factor = 1 + rho*(N-1)`; `P_corr = P_ind * corr_factor`; `M_corr = 1/P_corr`. All generated ranking tickets kept `P_corr < 1`.
5. **Taker fee.** `fee(P) = 0.07 * P * (1 - P)` in dollars per `$1`-notional contract, with `P` in dollars. Fees are **not** multiplied by 100. Example: `fee(0.50) = $0.0175`.
6. **Two fee conventions.**
   - *Single combo-contract fee:* `fee_single = fee(P_combo)` with `P_combo = 1/M`; net multiple per `$1` staked `= M * (1 - fee_single)`.
   - *Summed per-leg fees:* `fee_leg_sum = Σ fee(p_i)` dollars per combo contract; net multiple `= M * (1 - fee_leg_sum)`.
   - Stake-scaled total fee is recorded as `stake * M * fee_combo`.
7. **Ranking comparison.** Within each sport, sort the 16 valid ranking tickets descending by multiplier for each basis: gross independence, correlation-adjusted, net single-fee independence, net single-fee correlation, net per-leg-fee independence, and net per-leg-fee correlation. Tie-break is deterministic by case ID. Compare orderings and count pairwise inversions relative to the unfeed independence order.

### Synthetic profile construction

For each sport base price `b` and leg count `N`:

- `anchor_balanced`: all prices `b`, `rho=0`.
- `corr_loaded`: equal lower prices `p = b / ratio^(1/N)` where `factor = 1 + rho_high*(N-1)` and `ratio = 1 + 0.45*(factor-1)`, with `rho=rho_high`; gross multiplier rises versus anchor but correlation-adjusted multiplier falls below anchor.
- `balanced_fee_loaded`: equal prices with product `0.88*b^N`, `rho=0`; balanced dispersion produces a larger summed per-leg fee.
- `skew_low_fee`: one low-price leg and `N-1` higher-price legs with product `1.004*0.88*b^N` and smaller summed fee; slightly lower gross multiplier than `balanced_fee_loaded` but higher net multiplier after summed per-leg fees.

Fresh synthetic dates: NBA 2026-10-29, NFL 2026-11-08, NHL 2026-11-19, NCAAB 2026-12-02, NCAAF 2026-12-11, MLB 2026-12-21.

## Guard confirmations

- **Non-core sports rejected:** soccer, tennis, and UFC synthetic tickets return `REJECT_UNSUPPORTED_SPORT`; unit tests also reject lowercase `nba`.
- **Invalid stakes rejected before math:** NaN, positive/negative infinity, zero, negative, bool, non-numeric strings/None rejected with stake-specific reason codes and metric fields left empty. Invalid leg prices (NaN, infinity, zero, negative, bool, numeric string, above 1) are likewise rejected before math.
- **Dabble leg count:** 16-leg synthetic slips validate; 15-leg and 17-leg slips are rejected with `REJECT_DABBLE_LEG_COUNT`.
- **YES side rule:** only exact `YES *PROT` (or plain `NO`) valid; lowercase, missing, mixed-case, whitespace-padded, bare `YES`, and lowercase `*prot` suffix rejected with `REJECT_INVALID_SIDE`.
- **Capped safer ceiling:** each sport has a synthetic capped-player swap passing to a different player (`Audit <SPORT> Alt`) at the same tier (`T3`) despite an uncapped tighter-rung trap (`OK_SAME_TIER_SWAP`), and a no-same-tier-alternative case rejected with `REJECT_NO_SAME_TIER_ALT` despite tighter-rung and tighter-tier traps. No synthetic path uses a tighter rung.
- **Date guard:** dates through 2026-12-26 accepted; 2026-12-27 rejected as after cap; holdout-window dates explicitly rejected.
- **No live action:** all 141 rows have `live_placement=False` and `synthetic=True`.

## Assumptions and limitations

1. All tickets, prices, stakes, correlations, and dates are synthetic; no market or game data are used.
2. Correlation is the specified illustrative shared-factor formula `1 + rho*(N-1)`, not a calibrated real-world probability model.
3. Summed per-leg fees are treated as dollars per combo contract; alternative scaling conventions could alter magnitudes and possibly rankings.
4. Ranking metric is net payout multiple per `$1` staked within each sport; stake size scales total fees but not the multiplier ordering.
5. Single-fee non-reordering is a mathematical property of the stated fee formula and monotonic net-multiple mapping, not an empirical claim about real venue fee rules or rounding.

## Verified vs hypothesized

- **Verified (synthetic):** all validation/guard rules behave as specified; exact fee arithmetic matches `0.07*P*(1-P)` in dollars without ×100; correlation adjustment reorders all six sports; single combo fee reorders no sport; summed per-leg fees reorder all six sports; 25/25 deterministic tests pass; `ticket_cases.csv` matches generated results.
- **Hypothesized / not tested:** real-world correlation levels, real fee schedules/rounding, real fills, and any profitability or real out-of-sample edge. Nothing here claims a real edge.

## Recommended next step / preregistration

Freeze these formulas, profile construction, and ranking metrics before a later strictly out-of-sample synthetic check using fresh dates on or before 2026-12-26. Score 100% agreement on validation status/reason codes and ranking order for all three comparisons, with any live order, network/database access, fee ×100 bug, or tighter-rung fallback scored as automatic failure. Any use of real data would require separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane59/audit_lane56.py`
- `outputs/lane59/test_audit_lane56.py` — 25 deterministic tests, all passing
- `outputs/lane59/ticket_cases.csv` — 141 synthetic rows
- `outputs/lane59/REPORT.md`

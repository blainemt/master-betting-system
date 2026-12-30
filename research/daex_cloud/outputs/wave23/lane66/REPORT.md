# Lane 66 — Independent synthetic audit of Lane 62 combo-multiplier leg cap

**Verdict: REPRODUCED.** All four Lane 62 claims held on an independently rebuilt synthetic case grid across all six core sports. **No disputed sport.**

**ALL RESULTS ARE SYNTHETIC.** Research only; no real market data, no real out-of-sample edge, no orders submitted, no network or database access, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane66/` was written. Synthetic dates span 2026-09-18 through 2026-12-08, all on or before 2026-12-26 and clear of the Dec 28 2026–Feb 25 2027 holdout window.

## Reorder findings by sport

| Sport | Correlation vs independence reorders? (inversions) | Single combo fee vs unfeed reorders? (inversions) | Summed per-leg fees vs unfeed reorder? (inversions) |
|---|---|---|---|
| NBA | Yes (4) | No (0) | Yes (2) |
| NFL | Yes (4) | No (0) | Yes (2) |
| NHL | Yes (4) | No (0) | Yes (2) |
| NCAAB | Yes (4) | No (0) | Yes (2) |
| NCAAF | Yes (4) | No (0) | Yes (2) |
| MLB | Yes (4) | No (0) | Yes (2) |

- Correlation adjustment reorders within-sport rankings in all six sports.
- Single combo-contract fee changes magnitudes but reorders no within-sport ranking in any sport.
- Summed per-leg fees reorder within-sport rankings in all six sports.
- The exact inversion counts are smaller than Lane 62's because this audit intentionally uses a smaller fresh grid (2- and 16-leg profiles only); the reorder pattern is identical.

## 16-leg cap effect

- **Otherwise-legal routes over 16 legs rejected:** **12 total** (2 per sport: one 17-leg and one 20-leg synthetic Dabble route, all otherwise passing guards and rejected only with `REJECT_OVER_16_LEG_CAP`).
- **Does enforcing exactly 16 legs change the selected ticket?** **Yes, in all six sports and under all four ranking metrics.**
  - Uncapped top route in every sport: `overcap_<SPORT>_n20_calm_anchor` (20 legs).
  - Capped top under gross independence, single-fee net, and summed-per-leg-fee net: `rank_<SPORT>_n16_corr_jump`.
  - Capped top under correlation-adjusted multiplier: `rank_<SPORT>_n16_fee_heavy_balanced`.
  - Every sport's selected ticket changes from the 20-leg over-cap route to a 16-leg capped route under all four metrics.
- Hypothetical uncapped columns on over-cap rows exist only to measure this counterfactual; those rows remain `REJECTED` and are never treated as valid.
- 15-leg Dabble slips are separately rejected with `REJECT_DABBLE_LEG_COUNT`.

## Guard confirmations

- Invalid stakes (NaN, +inf/−inf, zero, negative, bool, non-numeric) and invalid leg prices rejected before any multiplier math, leaving metrics empty.
- Soccer, tennis, and UFC rejected with `REJECT_UNSUPPORTED_SPORT`; dates on or after 2026-12-27 rejected with `REJECT_DATE_ON_OR_AFTER_2026_12_27`; 2026-12-26 accepted.
- Every YES player prop requires exact `YES *PROT`; plain `NO` allowed. Lowercase, missing, mixed-case, whitespace-padded, bare `YES`, and lowercase `*prot` suffix rejected as `REJECT_INVALID_SIDE`.
- Kalshi routes without `protected_picks_enabled=True` rejected with `REJECT_KALSHI_PROTECTED_PICKS_REQUIRED`.
- Dabble slips valid only at exactly 16 legs; 15-leg rejected as count, 17/20-leg rejected as over-cap.
- Capped safer ceiling player switched to a different player at the same tier (`T5`) via `OK_SAME_TIER_SWAP` despite an uncapped tighter-rung trap; no-same-tier alternative rejected; uncapped player kept. No path used a tighter rung.
- All 70 rows have `live_placement=False` and `synthetic=True`; **23/23 deterministic tests passed**.

## Method

1. **Independent rebuild.** Reimplemented from the Lane 66 specification without importing or depending on Lane 62 files. Fresh dates, base prices, correlation values, profile names, and ladder field names are used.
2. **Ranking grid.** For each core sport: four synthetic profiles at 2 legs (`KALSHI_COMBO`, `protected_picks_enabled=True`) and at 16 legs (`DABBLE_SLIP`), giving 8 valid ranking tickets per sport (48 total). Each has a synthetic `$100` dollar stake and leg prices in `(0, 1]`.
3. **Over-cap routes.** Two otherwise-legal 17- and 20-leg `DABBLE_SLIP` routes per sport are rejected by the 16-leg cap, 12 total.
4. **Math.** `P_ind = Π p_i`, `M_ind = 1/P_ind`; `corr_factor = 1 + rho*(N-1)`, `P_corr = P_ind*corr_factor` kept below 1, `M_corr = 1/P_corr`; fee `0.07*P*(1-P)` dollars per `$1`-notional contract with no ×100 scaling. Single combo fee uses `P_combo = 1/M_ind` and net multiple `M_ind*(1-fee_single)`; summed per-leg fees use `Σ fee(p_i)` and net multiple `M_ind*(1-fee_legsum)`.
5. **Profiles.** `calm_anchor` (equal base prices, rho 0), `corr_jump` (slightly lower equal prices plus positive rho so gross multiplier rises but correlation-adjusted falls below anchor), `fee_heavy_balanced` (balanced product `0.90*b^N` with higher summed fee), `fee_light_skew` (one low leg plus higher legs with product `1.003*0.90*b^N` and lower summed fee). Dates: NBA 2026-09-18, NFL 2026-10-07, NHL 2026-10-21, NCAAB 2026-11-04, NCAAF 2026-11-18, MLB 2026-12-08.

## Verified vs hypothesized

- **Verified (synthetic):** all guards, fee arithmetic, reorder pattern, 12 over-cap rejections, and cap-driven change of selected ticket under every metric and sport; 70-row CSV matches generated results; 23/23 tests pass.
- **Hypothesized / not tested:** real market correlations, real fee schedules/rounding, real fills, or profitability. No real edge is claimed.

## Recommended next step

Freeze this independent grid and rules before a later strictly out-of-sample synthetic check using fresh dates on or before 2026-12-26. Preregister 100% agreement on guard statuses/reason codes, reorder flags, over-cap rejection count, and selected-ticket changes, with any live order, network/database access, fee ×100 bug, or tighter-rung fallback scored automatic failure. Any real-data use needs separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane66/audit_lane62.py`
- `outputs/lane66/test_audit_lane62.py` — 23 deterministic tests, all passing
- `outputs/lane66/ticket_cases.csv` — 70 synthetic rows
- `outputs/lane66/REPORT.md`

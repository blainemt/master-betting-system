# Lane 48 — Synthetic combo-multiplier and exposure-cap math audit

**Every number, price, outcome, ticket, and ranking in this report is SYNTHETIC research output. This audit does not use real market data, does not establish a real out-of-sample edge, and nothing here is approved for live use without Blaine's approval.** Research only: no bets were placed and no live database, recorder, or port 8787 was accessed.

## Scope and guardrails

- Core 6 sports only, kept separate: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, and UFC are rejected by validation.
- Synthetic dates run through **2026-12-26** only. The gate rejects any date on or after **2026-12-27**, including the Dec 28 2026–Feb 25 2027 holdout window.
- Python standard library only; LF endings; no `__pycache__` left behind.
- Kalshi combos always carry `protected_picks=True`. Every YES player prop ticker must end in `*PROT`; the validator rejects a missing suffix.
- Dabble slips must have **exactly 16 legs**; 15 and 17 legs are rejected.
- Dollar stakes only, never units. NaN, ±inf, zero, negative, bool, and non-numeric stakes are rejected **before** any multiplier or copula computation runs.

## Method and formulas (all synthetic)

For each sport, the script builds four synthetic Kalshi combos (`K1`–`K4`, 3–5 legs) and one synthetic 16-leg Dabble slip (`D16`), with sport-specific correlation `rho` and deterministic leg outcomes. Sports are never pooled.

- Raw product: `raw_product = Π p_i` for synthetic decimal dollar prices `p_i` in `(0, 1)`.
- Raw multiplier: `raw_multiplier = 1 / raw_product`.
- Correlation-adjusted joint probability: a deterministic trapezoidal quadrature of a Gaussian equicorrelation copula with sport-specific `rho` (0 means independence). `corr_adjusted_multiplier = 1 / corr_joint_prob`.
- Synthetic ticket ask: `ticket_ask = corr_joint_prob`.
- Taker fee per contract: `fee = 0.07 * P * (1 - P)` with `P` in dollars. Fees are never multiplied by 100.
- Net profit per contract: `profit = outcome_hit - ask - fee`. The ticket outcome is 1 only if every leg hits.
- Dollar stake sizing: `contracts_from_dollar_stake = stake_dollars / (ask + fee)`, and `sized_pnl_dollars = contracts_from_dollar_stake * profit`.
- Protected Picks is enforced as a mandatory combo flag. The ticket outcome here uses the plain all-legs-hit definition; no unstated Protected Picks insurance payout was assumed.
- Fee views reported separately:
  1. **Single combo-contract fee** on `ticket_ask` (`after_fee_multiplier_ticket`).
  2. **Conservative per-leg summed taker-fee diagnostic** (`leg_fee_sum = Σ 0.07 * p_i * (1 - p_i)`, `after_fee_multiplier_legsum = 1 / (ticket_ask + leg_fee_sum)`).

## Synthetic multiplier rankings

Ranking is within each sport only (D16, K1–K4; 1 = highest multiplier). Full per-ticket metrics are in `multiplier_cases.csv`.

| Sport | rho | Raw-multiplier ranking | Correlation-adjusted ranking | Ticket-fee rank change | Per-leg-fee rank change |
|---|---:|---|---|---|---|
| NBA | 0.24 | D16, K4, K3, K2, K1 | D16, K3, K4, K2, K1 | No | **Yes** |
| NFL | 0.22 | D16, K4, K3, K2, K1 | D16, K3, K4, K1, K2 | No | No |
| NHL | 0.20 | D16, K4, K3, K2, K1 | D16, K3, K4, K2, K1 | No | No |
| NCAAB | 0.28 | D16, K4, K3, K2, K1 | D16, K3, K4, K2, K1 | No | No |
| NCAAF | 0.26 | D16, K4, K3, K2, K1 | D16, K3, K4, K2, K1 | No | No |
| MLB | 0.18 | D16, K4, K3, K2, K1 | D16, K3, K4, K2, K1 | No | No |

Findings, synthetic only:

- **Correlation adjustment reorders synthetic tickets in all six sports.** For example, NBA `K4` has a higher raw multiplier than `K3` (`1.8441` vs `1.8324`) but a lower correlation-adjusted multiplier (`1.6532` vs `1.6686`) because its leg profile/prices interact differently with positive correlation. Similar raw-vs-adjusted reversals appear in NFL, NHL, NCAAB, NCAAF, and MLB.
- **Single combo-contract taker fee never changes the ranking.** The fee `0.07 * P * (1 - P)` makes total contract outlay `P + fee` strictly increasing in `P` on `(0, 1)`, so ranking by after-fee multiplier preserves the prepaid multiplier order. No sport shows a rank change under this convention.
- **The conservative per-leg summed-fee diagnostic changes the NBA ranking only.** In NBA, `K2` edges `K1` after correlation (`1.3327` vs `1.3307`) but `K1` edges `K2` after summed leg fees (`1.2981` vs `1.2976`) because `K2` has four legs and a larger summed fee (`0.02025` vs `0.01890`). The other five sports do not change rank under either fee view in this synthetic grid.

Example NBA synthetic rows (dollars, fee once per contract, no ×100):

| Ticket | Legs | Raw product | Raw mult. | Corr. mult. | Ticket fee | After-fee (ticket) | Leg-fee sum | After-fee (leg-sum) | Hit | Sized P&L ($) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA-K1 | 3 | 0.7290 | 1.3718 | 1.3307 | 0.01307 | 1.3080 | 0.01890 | 1.2981 | 1 | +7.6992 |
| NBA-K2 | 4 | 0.7211 | 1.3868 | 1.3327 | 0.01311 | 1.3098 | 0.02025 | 1.2976 | 0 | −15.0000 |
| NBA-K3 | 4 | 0.5457 | 1.8324 | 1.6686 | 0.01681 | 1.6231 | 0.03381 | 1.5795 | 1 | +12.4613 |
| NBA-K4 | 5 | 0.5423 | 1.8441 | 1.6532 | 0.01673 | 1.6087 | 0.03567 | 1.5611 | 0 | −10.0000 |
| NBA-D16 | 16 | 0.2084 | 4.7987 | 2.6362 | 0.01648 | 2.5264 | 0.09409 | 2.1123 | 1 | +15.2639 |

## Exposure-cap replacement behavior (synthetic)

Ladder tier 1 is the safest ceiling rung; larger tier numbers are tighter rungs. When the safer ceiling-rung player is at its synthetic exposure cap, `choose_ceiling_replacement` requires a **different player at the same ladder tier** and refuses to substitute a tighter rung. If no same-tier alternative exists, it raises instead of dropping down a rung (covered by tests).

| Sport | Selected before cap | Capped player (tier 1) | Replacement | Replacement tier | Selected after cap | Selected ticket changed? | Tighter rung available? |
|---|---|---|---|---:|---|---|---|
| NBA | NBA-K2 | NBA K2 Player 1 | NBA Replacement Player A | 1 | NBA-K2__CAPR | Yes | Yes (not used) |
| NFL | NFL-K1 | NFL K1 Player 1 | NFL Replacement Player A | 1 | NFL-K1__CAPR | Yes | Yes (not used) |
| NHL | NHL-K2 | NHL K2 Player 1 | NHL Replacement Player A | 1 | NHL-K2__CAPR | Yes | Yes (not used) |
| NCAAB | NCAAB-K2 | NCAAB K2 Player 1 | NCAAB Replacement Player A | 1 | NCAAB-K2__CAPR | Yes | Yes (not used) |
| NCAAF | NCAAF-K2 | NCAAF K2 Player 1 | NCAAF Replacement Player A | 1 | NCAAF-K2__CAPR | Yes | Yes (not used) |
| MLB | MLB-K1 | MLB K1 Player 1 | MLB Replacement Player A | 1 | MLB-K1__CAPR | Yes | Yes (not used) |

**The exposure-cap replacement rule changes the selected synthetic ticket in all six sports.** Every replacement stays at tier 1, uses a different player, and changes the selected ticket identity/leg composition; the available tighter rung is never chosen.

## Validation and tests

`test_combo_multiplier_audit.py` contains **22 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane48 -p 'test_*.py' -v`, 22 tests in 0.050s on the final run). Coverage includes:

- exact fee `0.07 * P * (1 - P)` in dollars and the absence of a ×100 error;
- rejection of invalid prices, stakes (NaN, ±inf, zero, negative, bool, non-numeric), and invalid `rho`;
- proof-by-mocking that invalid stakes raise before any multiplier/copula call;
- raw product vs correlation-adjusted multiplier and copula monotonicity;
- core-sport acceptance and soccer/tennis/UFC rejection;
- holdout and post-cutoff date rejection;
- mandatory Kalshi `protected_picks` and `*PROT` on YES player props;
- exact 16-leg Dabble validation;
- same-tier, different-player exposure replacement and refusal to drop to a tighter rung;
- cross-sport mixing rejection, all-legs outcome definition, dollar stake P&L, generated-case constraints, sport-separated parameters, and row-level ranking consistency.

## Caveats and next steps

These are synthetic arithmetic checks, not evidence about real Kalshi combos, real correlations, real fill ratios, or real profitability. The copula is a transparent synthetic sensitivity tool, not an estimated model. If a future study is authorized, preregister the sport-specific correlation model, fee convention (single combo-contract fee vs leg-level accounting), exposure caps, and ceiling-tier eligibility before looking at any real dated data, and keep the holdout window untouched. **No promotion and no live use without Blaine's approval.**

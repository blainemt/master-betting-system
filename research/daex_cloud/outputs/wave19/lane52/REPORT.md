# Lane 52 — Independent synthetic audit of Lane 48 combo-multiplier findings

**Verdict: REPRODUCED. No disputed claim.** All metrics here are **SYNTHETIC** research output. This audit uses no real market data, does not establish a real out-of-sample edge, and nothing is approved for live use without Blaine's approval. Research only: no bets, no databases, no recorder, no port 8787, no network.

## Independence and guardrails

- `audit_lane48.py` is a standalone standard-library reimplementation under `outputs/lane52/`; it does not import or read Lane 48 files.
- Core 6 sports only and never pooled: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, and UFC are rejected.
- Synthetic dates are **2026-12-18 through 2026-12-26** only. Any date on or after **2026-12-27**, including the Dec 28 2026–Feb 25 2027 holdout window, is rejected.
- Kalshi combos always keep `protected_picks=True`; every YES player prop must end in `*PROT`. Dabble slips must be exactly 16 legs.
- Dollar stakes only. NaN, ±inf, zero, negative, bool, and non-numeric stakes are rejected **before** multiplier/copula math.
- Python standard library only, LF endings, no `__pycache__` left behind.

## Method (synthetic)

For each sport separately, the audit builds four synthetic Kalshi combos (`C1`–`C4`, 3–5 legs) and one synthetic 16-leg Dabble slip (`S16`). Each sport has its own correlation `rho`, price shift, dates, and deterministic outcomes.

- Raw product: `raw_product = Π p_i`; raw multiplier `= 1 / raw_product`.
- Correlation-adjusted joint probability: deterministic trapezoidal quadrature of a Gaussian equicorrelation copula with sport-specific `rho`; `corr_adjusted_multiplier = 1 / corr_joint_prob`.
- Ticket ask: `ticket_ask = corr_joint_prob`.
- Taker fee: `fee = 0.07 * P * (1 - P)` with `P` in dollars, never multiplied by 100.
- Contract profit: `profit = outcome_hit - ask - fee`; ticket outcome is 1 only if all legs hit.
- Dollar stake sizing: `contracts_from_ticket_stake = stake_dollars / (ask + fee)`, `sized_pnl_dollars = contracts * profit`.
- Two fee conventions are checked: single combo-contract fee on `ticket_ask`, and conservative per-leg summed fee `Σ 0.07 * p_i * (1 - p_i)`.

## Claim-by-claim verdict

| Lane 48 claim | Independent synthetic result | Verdict |
|---|---|---|
| Correlation adjustment reorders synthetic rankings in all six sports | Raw-vs-correlation ranking changes in all 6/6 sports | **REPRODUCED** |
| Single combo-contract taker fee does not change rankings | No ranking change in any of 6 sports; total outlay `P + 0.07P(1-P)` is monotone in `P` on `(0,1)` | **REPRODUCED** |
| Per-leg summed-fee diagnostic changes the NBA ranking only | Only NBA ranking changes under summed leg fees (`C1`/`C2` swap); other 5 unchanged | **REPRODUCED** |
| Exposure-cap replacement changes selected synthetic ticket in all six sports and never drops to a tighter rung | Selected ticket changes in 6/6; every replacement is a different player at the same target tier; a tighter rung is available but never selected | **REPRODUCED** |

### Per-sport synthetic rankings

| Sport | Raw ranking | Correlation ranking | Ticket-fee change | Leg-sum-fee change |
|---|---|---|---|---|
| NBA | S16, C4, C3, C2, C1 | S16, C3, C4, C2, C1 | No | **Yes** (`C1`/`C2`) |
| NFL | S16, C4, C3, C2, C1 | S16, C3, C4, C1, C2 | No | No |
| NHL | S16, C4, C3, C2, C1 | S16, C3, C4, C2, C1 | No | No |
| NCAAB | S16, C4, C3, C2, C1 | S16, C3, C4, C2, C1 | No | No |
| NCAAF | S16, C4, C3, C2, C1 | S16, C3, C4, C2, C1 | No | No |
| MLB | S16, C3, C4, C2, C1 | S16, C3, C4, C1, C2 | No | No |

### Exposure-cap replacement (synthetic)

| Sport | Selected before cap | Capped player (tier 1) | Replacement (same tier) | Tier | Selected after cap | Changed? |
|---|---|---|---|---|---|---|
| NBA | NBA-C2 | NBA C2 Player 1 | NBA Alternate Player A | 1 | NBA-C2__CEILING_REPLACED | Yes |
| NFL | NFL-C1 | NFL C1 Player 1 | NFL Alternate Player A | 1 | NFL-C1__CEILING_REPLACED | Yes |
| NHL | NHL-C2 | NHL C2 Player 1 | NHL Alternate Player A | 1 | NHL-C2__CEILING_REPLACED | Yes |
| NCAAB | NCAAB-C2 | NCAAB C2 Player 1 | NCAAB Alternate Player A | 1 | NCAAB-C2__CEILING_REPLACED | Yes |
| NCAAF | NCAAF-C2 | NCAAF C2 Player 1 | NCAAF Alternate Player A | 1 | NCAAF-C2__CEILING_REPLACED | Yes |
| MLB | MLB-C1 | MLB C1 Player 1 | MLB Alternate Player A | 1 | MLB-C1__CEILING_REPLACED | Yes |

The replacement helper raises instead of substituting a tighter rung when no same-tier alternative exists; tests cover both the compliant replacement and refusal cases.

## Tests and caveats

`test_audit_lane48.py` has **22 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane52 -p 'test_*.py' -v`, 22 tests OK). They cover fee and profit formulas without ×100, rejection of invalid stakes before multiplier math, price/rho/date/sport validation, core-sport and holdout gates, `*PROT` and Protected Picks requirements, exact 16-leg Dabble slips, copula monotonicity, same-tier exposure replacement with refusal to drop rungs, dollar sizing, generated-case constraints, and all four verdict claims.

These results are synthetic arithmetic checks only and do not demonstrate a real edge or real-market profitability. Full per-ticket synthetic metrics are in `audit_cases.csv`.

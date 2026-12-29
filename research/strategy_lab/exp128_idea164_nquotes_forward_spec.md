# Exp 128 / IDEA-164 — Frozen forward-look spec: n_quotes slope with family fixed effect

**PAPER / SPEC ONLY.** This is not a formal preregistration. No RFQs are placed in this experiment. No builder, placer, ledger, or live log is edited here. The test is to be scored once, later, after 14 RFQ nights have been logged by whoever is already placing RFQs.

## Why this exists

Exp 124 (IDEA-160) fit after-fee PCT_best on log(n_quotes) + log_posted + n_legs, night-clustered. The primary slope was 0.151528 with a 95% CI [−0.132374, 0.351425] that includes 0 (INCONCLUSIVE_CONFOUNDED, high confidence). The 8+ quote bucket had mean after-fee PCT 0.737750 [0.625115, 0.882684], still below 0.95, and both primary accepts were Nov 11 NBA c1 with 9 quotes. Leg count cuts quote count (−0.118 per leg). A family fixed effect was not in that fit. The question stays confounded until a forward log is frozen and looked at once.

## Frozen look

- **One look only**, after **14 RFQ nights** with at least one logged requote round. Nights are calendar dates in America/Los_Angeles on which an RFQ was sent and the requote log has a complete round (n_quotes and all quotes present). Do not peek, subset, or retune before that count is reached.
- **Nov 28–29 2026**, if they appear in the forward log, are shown apart and are not used to pick or to decide the look.
- **IDEA-56:** print `date_min`, `date_max`, `n_days`, `n_games` (or n_rounds / n_families if games are not defined). If `n_days < 14` at the look, the result is **TOO SHORT** and cannot adopt a rule even if the slope CI excludes 0.

## Estimand

Night-clustered regression, one observation per requote round:

`after_fee_PCT_best ~ log(n_quotes) + log(posted) + n_legs + family_fixed_effect`

- `after_fee_PCT_best` uses the June 2026 Kalshi fee already used in Exp 94 / Exp 124: `PCT / (1 + 0.07*(1-p))` with `p = 1/(posted*PCT)`. Do not stack the fee twice.
- `n_quotes` is the count of distinct maker quotes in the round. `log(n_quotes)` is natural log.
- `posted` is the posted payout multiple of the ticket that was quoted. `log(posted)` is natural log.
- `n_legs` is the leg count of that ticket.
- `family` is the market family of the ticket (same family vocabulary as the requote / IDEA-155 log). Family is a fixed effect, not a random effect, and is not interacted in this look.
- Clustering: percentile bootstrap of nights, B=2000, a seed frozen at look time (recommended: 164). Report the `log(n_quotes)` slope and a 95% CI.

## Success / fail

- **Success:** the `log(n_quotes)` slope 95% CI excludes 0 after the family fixed effect is included, on the 14-night ex-barred window.
- A real slope still does not imply a +EV ticket: Exp 124's 8+ bucket was 0.74 after fees. This look does not adopt a quote-count rule on its own.
- If the CI includes 0: INCONCLUSIVE (or DEAD if the point is near 0 and the 8+ bucket remains < 0.95). Do not run a second unregistered look on the same nights.

## What the requote log must keep

This extends the IDEA-155 capture. Every logged RFQ round must store, at minimum:

1. **`n_quotes`** — integer count of maker quotes received in the round (not a later reconstruction).
2. **all quotes** — the full list of quote values for that round (price / PCT / posted payout as quoted, with timestamps), not just the best quote and not a summary.
3. **family**, **n_legs**, **posted**, sport / market type if already logged, night date (PT), and a stable round id.
4. Enough to recompute after-fee PCT_best with the formula above, from the stored quotes, without a new API call.

Quote-only: fills are not required for this look. Missing `n_quotes` or missing all-quote lists makes the round unscorable.

## Out of scope

- No RFQs are sent to “fill the 14 nights.”
- No formal preregistration packet, no live daemon change, no builder/placer edit in this experiment.
- Minutes-to-first-start is still not to be invented if the log does not already have it.

## Pointers

- Exp 124 results: `research/strategy_lab/exp124_idea160_results.json`
- IDEA-155 capture / requote log field list (read-only): Ideas / prior SL notes on requote capture.

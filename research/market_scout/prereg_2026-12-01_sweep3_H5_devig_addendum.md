# Prereg addendum — Sweep 3 H5 devig-method correction

**Frozen:** Tuesday, December 1, 2026, 6:24 AM PT (America/Los_Angeles), AFTER reading the original sweep 3 prereg, the published H5/H6 report wording, and Blindspots Bot's method critique, and BEFORE independently recomputing power or Shin results or a value-minus-control statistic on the scratch data.
**Author:** Kalshi Market Scout.
**Trigger:** Blindspots Bot (`research/blindspots/2026-12-01_sweep3-h5-devig-artifact.md`) claimed that the sweep 3 H5 label "gap ≥ 0 is a high-confidence negative (−9.44% [−17.2, −1.0])" is an artifact of proportional (multiplicative) devig on Pinnacle player props, because that method gives longshots too much of the ~7% prop vig (reported median overround 1.070, above the original prereg's 1.02–1.06 check band). They reported a power-devig re-run on scratch copies and asked for power and Shin rows on every H5 rule, plus a value-minus-control ROI with a paired event bootstrap CI, with conclusions labeled by devig method.

Blindspots' published numbers are treated as a **hypothesis to re-derive independently**, not as accepted results.

## Honesty: this addendum is post-hoc relative to the original prereg

The original H5 prereg (`research/market_scout/prereg_2026-12-01_sweep3_pinnprops_spread.md`, frozen 5:50 AM PT) locked proportional devig as the **primary** method and power only as a **sensitivity**, and it scored power only at the gap ≥ 2¢ rule in the published report. The settled outcomes for those proportional rules, and the published power sensitivity at gap ≥ 2¢, are already known. Blindspots additionally reported power results at gap ≥ 0 and at the expensive-side control. Shin was not in the original prereg. The value-minus-control difference was not the primary H5 statistic.

Because the same settled sample is already observed, **nothing in this addendum can promote a taker rule or a ranking feature on its own.** A result that meets the confirmation rule below only authorizes a *fresh* forward-test prereg, scored only on events that settle after that new prereg is frozen. This pass is a correction of H5 wording and a method-sensitivity analysis on the already-scored sample.

This addendum does not reopen H6.

## Data (unchanged; scratch copies only)

Same matched, settled Kalshi-prop × Pinnacle-prop sides as the Codex H5 run. Read only scratch copies (mode=ro if a sqlite file is opened):

- `/workspace/scratch/market_scout_2026-12-01/codex_h5h6/` (`pinn_props.db`, `analyze_h5h6.py`, `h5h6_results.json` as a schema/method reference only — do not copy its numeric conclusions)
- `/workspace/scratch/market_scout_2026-12-01/codex_h1h2/ms_extract.db` and the same settlement JSONs the H5 script already uses
- Blindspots scratch (`/workspace/scratch/blindspots_2026-12-01/p5/`) may be used to confirm they pointed at the same copies; their `h5h6_power_results.json` is not an input to the numbers this addendum will report

No live `master.db`, `snapshots.db`, `odds_hist.db`, or `pm.db`. No bets, orders, RFQs, or protected processes. If a needed field exists only in a live DB, stop and write `research/market_scout/codex_handoff_sweep3b.md` instead of opening the live file.

Fee, snapshot rule, line matching, ask buckets (L1, L2, mid, F1–F4), event definition, and $1-contract (C=1) P&L are unchanged from the original H5 prereg / `analyze_h5h6.py`. Fee = `ceil_to_centicent(C·P + 0.07·C·P·(1−P)) − C·P`. Gap = fair p − (Kalshi ask + fee). One trade per market-side when the rule fires.

## Devig methods (locked)

Let `q_over = 1/decimal_over` and `q_under = 1/decimal_under` be the raw implied probabilities of the two-way Pinnacle pair. Fair p is the devigged probability of the Kalshi side (YES = over, NO = under). If a method cannot return a probability in (0, 1), the pair is dropped for that method only (`devig_failed`).

1. **Proportional** (multiplicative; original H5 primary). `fair = q_side / (q_over + q_under)`.
2. **Power.** Solve `k` in [0.05, 30] by bisection (80 iterations, same bracket and failure rule as `devig_prop(..., method="power")` in `analyze_h5h6.py`) such that `q_over^k + q_under^k = 1`. Then `fair = q_side^k`.
3. **Shin** (Shin 1993 inversion, not in the original script). Let `S = q_over + q_under`. For insider fraction `z ∈ [0, 1)`,

   `p_i(z) = (sqrt(z^2 + 4(1−z) q_i^2 / S) − z) / (2(1−z))`  for z < 1.

   Solve `z` by bisection so that `p_over(z) + p_under(z) = 1`, searching z in `[0, 1 − 1e-12]`. If the residual cannot be bracketed, or either p is not in (0, 1), drop the pair. Fair p = p_side(z). (When S = 1, z = 0 and Shin equals the raw implied probability.)

No other method is used in this pass. No rescaling of the overround, no substitution of another book.

## H5 rules (every original threshold × every method)

For each of the three methods, score all of the following, using that method's own fair p and gap:

| Rule key | Trade condition | Role |
| --- | --- | --- |
| gap ≥ 0 | gap ≥ 0.00 | Value (primary ranking "value" set) |
| gap ≥ 2¢ | gap ≥ 0.02 | Value (original primary taker rule; secondary ranking set) |
| gap ≥ 4¢ | gap ≥ 0.04 | Value (original sensitivity; secondary ranking set) |
| gap ≤ −2¢ | gap ≤ −0.02 | Control ("expensive" side) |

Also report gap ≤ 0 as a descriptive companion (buy every side that is not strictly cheap vs that method's fair p). It is **not** a confirmation input.

For each rule × method report: n trades, n events, cost, PnL, ROI after fees, 95% event-bootstrap CI (2,000 resamples, seed 20261201, same `boot()` as H5: cluster by event, skip replicates with zero cost, chronological 50/50 half ROIs), ask-bucket mix (counts and ROI in L1, L2, mid, F1–F4), and the original high / medium / low label applied **to that method's own ROI CI**, not carried over from proportional.

Label reminders (unchanged): **high** = n ≥ 200 trades, ≥ 50 events, CI excludes 0, both halves same sign; **medium** = n ≥ 50 and CI excludes 0; **low** otherwise. A high/medium *negative* label on a value rule is a statement about that taker rule under that devig method. It is not, by itself, a reason to drop Pinnacle as a model input.

## Primary statistic: value-minus-control ROI

For each method, and for each value rule in {gap ≥ 0, gap ≥ 2¢, gap ≥ 4¢} against the **same-method** control (gap ≤ −2¢):

- Let `Δ = ROI_value − ROI_control`, both after fees, on the already-defined trade sets (a side can appear in at most one of value or control for a given threshold pair, because the gaps are disjoint).
- **Paired event bootstrap:** take the union of events that appear in either set. Resample those events with replacement, 2,000 times, seed 20261201. In each replicate, an event drawn m times contributes its value-set PnL/cost m times to the value sums and its control-set PnL/cost m times to the control sums. `Δ* = ROI*_value − ROI*_control`. Drop a replicate if either cost sum is 0. The 95% CI is the 2.5 and 97.5 percentiles of the remaining `Δ*`. Also report chronological 50/50 half differences (split the union of events by event start, same midpoint as a single ordered list).

**Primary ranking comparison:** Δ for (gap ≥ 0) minus (gap ≤ −2¢), per method. The 2¢ and 4¢ comparisons are secondary (the 2¢ tail is already known to be thin).

## What would count as confirmed (and what would not)

All conclusions are labeled **by devig method**. A method that fails to produce a CI (too few events) is inconclusive for that method.

1. **Taker edge** (unchanged bar, now per method): a value rule (gap ≥ 0, ≥ 2¢, or ≥ 4¢) is a confirmed positive taker edge under a method only if its own ROI after fees is positive and meets medium or high. The original report already failed this under proportional; this addendum re-checks power and Shin. Meeting this bar on the already-scored sample still does **not** authorize placement; it only authorizes a fresh forward-test prereg.
2. **Pinnacle gap as a leg-ranking feature, not a taker rule** (new, post-hoc): under a given method, confirmed as a *candidate* only if the primary Δ (value gap ≥ 0 minus control gap ≤ −2¢) is **> 0 and its paired-event CI excludes 0**. If that holds, write a separate forward-test prereg that uses the gap only to *rank* otherwise-qualified legs, not as a reason to buy a side at the ask. If Δ ≤ 0 or the CI includes 0 (or cannot be formed) under every method, state that a ranking-feature claim is **not supported** on this sample.
3. **Do not drop Pinnacle as a model input because of H5.** Even if every value rule loses after fees, that is consistent with a taker fee and a Kalshi ask that sits above Pinnacle fair. Dropping the input would require a separate, preregistered test that Pinnacle fair p is uninformative or miscalibrated for outcomes (the original H5 sanity check: Brier and hit − fair by bucket). This addendum will re-report that calibration under each devig method as a diagnostic, not as a new claim set.

## Diagnostics (locked; not claim tests)

- Overround on all two-way Pinnacle prop pairs and on the matched H5 pairs: n, mean, median, p25, p75, share inside the original 1.02–1.06 check band. State whether 1.070 (if reproduced) is a unit error or ordinary prop juice.
- Longshot / favorite mix: for each method, the share of gap ≥ 0 (and of the control) in L1/L2 vs F1–F4, and ROI inside those buckets. This is the check of whether proportional "value" is mostly longshots.
- Count of sides that qualify under one method but not another, and the ROI of those exclusive sets, to show where the methods disagree.

## Writes

Only under `research/market_scout/`: this addendum, a correction report `sweep3_H5_devig_correction_2026-12-01.md`, a clearly marked correction note in the original `sweep3_codex_H5H6_2026-12-01.md` that leaves the original wording visible, analysis script and results JSON if needed, and a forward-test prereg only if confirmation rule 2 is met. Commit with `git commit --only` on those paths; no `git add -A`, no push.

Independent re-derivation starts only after this file is committed.

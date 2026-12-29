# SLQ-080: Forward Confirmation of SLQ-077 Regime-A r=5 H2_seq vs H2_wait1 + Concentration Reality Check

**Status: INTERIM — forward window n_days < 14. Verdict: INSUFFICIENT_FORWARD_DATES (TOO SHORT).**
This study pre-registers the frozen SLQ-077 cell (Regime A, r=5.0, h_exit=6%, H2_seq - H2_wait1 delta E[log W] > 0, one-sided alpha 0.05, Holm over 2 contrasts: r=5.0 primary, r=2.0 secondary) and evaluates it once on ET slate dates >= 2026-12-26. No parameter was re-tuned. Strongest counterargument tested head-on: (a) the cell fails Holm and may regress to zero; (b) r=5 concentration essentially never occurs in real tickets; (c) a simpler Kelly-sized single rule dominates with zero exit fees.

## 1. Preregistration

- Study: SLQ-080; preregistration: `research/freebuff_runs/slq080_preregistration.json`
- Frozen SLQ-077 script: `/workspace/master-betting/research/freebuff_runs/slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.py`, sha256=2541b7c0c88e17d13de182a914b8347d9edade6f9ecee3dda0c5e25c393fffc2
- Frozen SLQ-077 metrics json sha256=6bcecf12d0ba2e7924dda87bb717ea844325744b143b6b22231480cb0b7cfe5e
- Primary: Regime A, spread_band=ALL, r=5.0, h_exit=6%, H2_seq - H2_wait1 delta E[log W] > 0 (one-sided). In-sample point +0.01962, CI_gid [+0.01137,+0.02814], p=0.0009, q_bh=0.0024, q_holm=0.498 (Holm FAIL in-sample).
- Secondary: same contrast at r=2.0 (in-sample CI crossed zero).
- Alpha 0.05 one-sided; Holm over the 2 pre-registered contrasts.
- Evaluation window: ET slate dates >= 2026-12-26 only; no fallback to in-sample dates for the verdict.
- Guardrails: translated_main_fair_used=0; real two-sided Kalshi quotes + results.jsonl only; exact taker fee ceil(0.07*q*(1-q)*100)/100 and CoS-093A RFQ fee; zero maker-priced ROI/EDGE claims; no maker_fill_simulator invocation required; no SQLite writes/live calls/secrets/git writes.

## 2. Forward evaluation (ET dates >= 2026-12-26)

- Forward n_days=0 (requires >= 14), n=0, date range None..None
- Settled F3 ET dates available >= 2026-12-26: ['2026-12-26']
- Earliest calendar date on which forward n_days reaches 14 (assuming daily F3 settlement): 2027-01-08 (2026-12-26 + 13 days); actual date to be confirmed at the next run once results exist.
- Forward verdict: **INSUFFICIENT_FORWARD_DATES** (TOO SHORT; TOO SHORT cells can never be EDGE). Never fell back to in-sample dates.

- No Regime A forward tickets available; no interim estimate computable.

## 3. In-sample stability diagnostic (Dec 3-25, NOT a verdict)

- Leave-one-ET-week-out folds over weeks ['2026-11-30', '2026-12-07', '2026-12-14', '2026-12-21']: sign/magnitude of H2_seq - H2_wait1 at r=5 and r=2:
  - exclude week 2026-11-30: r=5.0 n=14205 n_dates=13 delta=+0.01841 sign=+
  - exclude week 2026-11-30: r=2.0 n=14205 n_dates=13 delta=+0.00435 sign=+
  - exclude week 2026-12-07: r=5.0 n=11628 n_dates=11 delta=+0.01776 sign=+
  - exclude week 2026-12-07: r=2.0 n=11628 n_dates=11 delta=+0.00384 sign=+
  - exclude week 2026-12-14: r=5.0 n=13929 n_dates=14 delta=+0.02487 sign=+
  - exclude week 2026-12-14: r=2.0 n=13929 n_dates=14 delta=+0.00675 sign=+
  - exclude week 2026-12-21: r=5.0 n=12105 n_dates=13 delta=+0.01679 sign=+
  - exclude week 2026-12-21: r=2.0 n=12105 n_dates=13 delta=+0.00302 sign=+
  - first_half_Dec_3_14 (2026-12-03..2026-12-13): r=5.0 n=8745 n_dates=10 delta=+0.02406 sign=+
  - first_half_Dec_3_14 (2026-12-03..2026-12-13): r=2.0 n=8745 n_dates=10 delta=+0.00591 sign=+
  - second_half_Dec_15_25 (2026-12-16..2026-12-25): r=5.0 n=8544 n_dates=7 delta=+0.01508 sign=+
  - second_half_Dec_15_25 (2026-12-16..2026-12-25): r=2.0 n=8544 n_dates=7 delta=+0.00320 sign=+
- Sign stable (all folds positive): True

## 4. Concentration reality check (data/real_kalshi_combos.jsonl, read-only)

- Real placed tickets with known balance_before: 92; r = potential payout / balance_before (SLQ-077 convention)
- r stats: min=0.02, median=20.36, mean=60.04, p99=490.02, max=872.04
- share of tickets with r >= 1: 84.8% (78/92)
- share of tickets with r >= 2: 83.7% (77/92)
- share of tickets with r >= 5: 75.0% (69/92)
- pre_forward_Dec_17_25: n=72 (2026-12-17..2026-12-25), r median=34.48, shares r>=1/>=2/>=5 = {'1': 1.0, '2': 1.0, '5': 0.944444}
- forward_window_Dec_26_plus: n=20 (2026-12-26..2026-12-26), r median=0.84, shares r>=1/>=2/>=5 = {'1': 0.3, '2': 0.25, '5': 0.05}
- SLQ-077 tested r grid max = 5.0; real tickets extend far beyond (max r=872); per SLQ-077 decision rules, at r>=5 with h_exit=6% H1 cash-out beats H2_seq, so even where r>=5 occurs, H2_seq is not the best policy.

## 5. Dollar value of H2_seq advantage (illustrative, frozen in-sample estimate only)

- Frozen in-sample delta at r=5 (SLQ-077): +0.01962 nats per ticket
- Per $100 potential payout at r=5.0: bankroll = <redacted>; advantage = $0.3963/ticket at r=5
- Share of real tickets at r >= 5: 75.0% -> illustrative expected $0.2972/real ticket
- Observed ticket volume: ~186 tickets/month (all real_kalshi_combos records) -> illustrative $55.13/month
- Caveat: Illustrative only: applies the frozen in-sample r=5 point estimate (+0.01962 nats) forward; forward n_days<14 so this is NOT a confirmed edge; real tickets at r>>5 fall outside the tested grid where SLQ-077 ranks H1 cash-out above H2_seq at h_exit=6%.

## 6. Simpler-rule control: H0 hold vs Kelly-sized single vs H2_seq at r=5 (Regime A)

- Regime A tickets at r=5: n=17289
- E[log W]: H2_seq=+0.42228, H2_wait1=+0.40266, H0 hold at matched r=5 (zero exit fees)=+0.29162
- H2_seq minus H0 hold: +0.13066 nats per ticket -> holding (no exit fees) does NOT beat H2_seq at r=5 under the frozen convention.
- A true Kelly-sized single requires the ticket stake/price, which is not recorded in the panel, so it cannot be computed here; under the frozen convention H0 E[log]=p*log(1+r) is unbounded in r, so the 'size smaller' rule is not defined there and no finite log-optimal concentration exists.
- Conclusion: H2_seq's claimed domain is beating H2_wait1 at high r; vs H0 hold at matched concentration it is NOT redundant under the frozen convention (it adds ~+0.13 nats at r=5). Redundancy depends on the decision setting (conditional-on-holding exit vs ex-ante sizing), which SLQ-080 cannot resolve on n_days<14.

## 7. Holm multiplicity (pre-registered 2 contrasts)

- n_tests=2, one-sided p-values over forward cells: [1.0, 1.0]
- Holm q-values: [1.0, 1.0]; BH q-values: [1.0, 1.0]
- EDGE requires: forward CI>0 in both clusterings AND Holm q<0.05 AND n_days>=14 AND fee/haircut survival. n_days<14 -> no EDGE can be declared; verdict stands as INSUFFICIENT_FORWARD_DATES regardless of point estimates.

## 8. Guardrails

- translated_main_fair_used=0; maker_priced_roi_or_edge_claims=False; maker_fill_simulator_invoked=False
- ET slate_date strictly from game_start_utc -> America/New_York; no raw UTC [:10] slicing; Nov 28-29, Out/DNP, void/scalar legs excluded.
- Exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100; CoS-093A RFQ exit floor_to_centicent(C*g - 0.07*C*g*(1-g)).
- No SQLite/master.db/odds_hist.db writes; no recorders/:8787/live daemons; no bets/RFQs/API calls; no secrets logged; no git commit/push; all outputs under research/freebuff_runs/; NO-OVERWRITE guard respected (new files only).

## 9. Verdict & confidence

- **Verdict: INSUFFICIENT_FORWARD_DATES** — forward n_days=0 < 14; TOO SHORT, cannot be EDGE. Interim point estimate reported above; confirmation requires forward n_days>=14 (earliest possible 2027-01-08, actual date TBD at next run).
- Confidence: **low** on the forward confirmation (not yet testable); **moderate** on the concentration reality check (n=92 real tickets with known balance, but bimodal by period); **low** on the simpler-rule control (accounting-convention dependent).

---
Artifacts: slq080_preregistration.json, this script, .json, .md. Intermediate panel parquets under research/freebuff_runs/slq080_work/ (cache only, may be removed).

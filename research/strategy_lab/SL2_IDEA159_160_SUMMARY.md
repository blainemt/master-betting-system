# SL-2 IDEA-159 and IDEA-160 — Exps 123 and 124

Paper only, exploratory/unregistered, no builder/placer change, no new RFQs, no live ledger edit, no push. Exp 122 was already taken (Scout 142). Next free numbers were 123–124. Generated Wednesday, December 2, 2026, ~8:19–8:30 AM PT (America/Los_Angeles).

## Exp 123 — IDEA-159 orphan settlements: combo vs single, the 2 wins, cash reconcile

All 65 Exp 121 orphan settlements tagged from the three known fill files (union 828 fills by fill_id; tag source fill_ticker on 65/65). Combo = ticker contains MVE or CROSSCATEGORY (Exp 117 rule).

| | n | combo | single | wins | stake | pnl |
|---|---:|---:|---:|---:|---:|---:|
| All 65 (Exp 121 key) | 65 | 63 | 2 | 2 | $159.1081 | −$114.2227 |
| Duplicate of an existing jsonl order ticker | 50 | 48 | 2 | **2** | $110.2485 | −$75.0985 |
| True-orphan rows (no order ticker) | 15 | 15 | 0 | 0 | $48.8596 | −$39.1242 |
| True unique tickers (collapse 2 Nov 26 Blaine double rows) | 13 | 13 | 0 | 0 | $39.1242 | −$39.1242 |

The only two singles are the Kelce 20+ and Lamb 50+ NFL rec-yards backfills (both already have an order-ticker match; both losses, −$0.19 and −$0.1695). They are not the 2 wins. **63/65 orphans are combos**, against the prior guess that they were mostly single-leg API backfill.

### The 2 orphan wins, in full

Both are combos, both are **duplicate correcting-grade rows** for tickets already on a jsonl order id, both have one matched fill. They are not new wins.

1. `api_backfill_20261201__KXMVECROSSCATEGORY-S20262DPLG2GD2OPEYEIH-QOQU5M375` — ticker `KXMVECROSSCATEGORY-S20262DPLG2GD2OPEYEIH-QOQU5M375`. Settled 2026-10-30T04:47:13.700035Z, result **scalar**, stake $1.3884, payout/revenue $4.41, **pnl +$3.0216**. Already the order `kalshi_A2_strong_soft_20261029`.
2. `api_backfill_20261201__KXMVECROSSCATEGORY-S2026RPYB4H3EQEOZLVQZ-XNM7W2ECX` — ticker `KXMVECROSSCATEGORY-S2026RPYB4H3EQEOZLVQZ-XNM7W2ECX`. Settled 2026-10-22T05:02:27.750418Z, result **yes**, stake $8.5970, payout/revenue $30.74, **pnl +$22.1430**. Already the order `7dbffb7e-1249-4427-90c1-04be4e089bb3`.

Published Exp 121 tickets+orphans (−$722.8362, **7 wins**) therefore double-counts those two wins and the −$75.0985 of duplicate-grade pnl. Corrected VIEW (213 ticket families + 13 unique true-orphan tickers, all losses): **pnl −$647.7377, wins 5**, stake $841.0392.

True unique combo increment for an IDEA-104 payout-band restatement (do not append the 50 duplicates, including the two wins): 13 combos, stake $39.1242, pnl −$39.1242, 0 wins (H50/H100/H250b, Nov 29 250x/500x tickets, Nov 30 big44/safe90, two Oct 21 in-game parlays, two Nov 26 Blaine 13-leg NFL parlays). No true-orphan single remains after the Kelce/Lamb dups are recognized as already-in-book.

### Reconcile VIEW to raw fills + settlement revenue

Raw union: 828 fills, buy cost $3,457.3375 + fees $215.0054 = **$3,672.3429**; 20 sell fills, proceeds $34,331.3841 − fees $31.6357 = $34,299.7484. Union of raw + raw_live settlements: 277 rows, **revenue $52.90** (Kalshi `revenue` is integer cents; ÷100). Deposits applied <redacted> (fees $59.00), 2024-11-24 to 2026-11-30 PT. Withdrawals applied <redacted>. Live ending cash <redacted> + portfolio <redacted>.

VIEW-ticker fills (304): buy cost+fee **$842.7332**, settlement revenue $52.90, buy-only raw pnl **−$789.8332**.

Stake identity (order stake $801.9150 + unique true-orphan $39.1242 = $841.0392, minus view-ticker fill buy+fee $842.7332): **−$1.694** (fee/rounding/timing; under $2).

Pnl residual, buy-only: published −$722.8362 minus raw −$789.8332 = **+$66.997**; corrected −$647.7377 minus raw = **+$142.0955**. The $142 is almost entirely jsonl implied revenue (~$193 from corrected stake+pnl) versus the $52.90 actually paid in raw Kalshi settlements (gap ~$140) plus the $1.69 stake gap. The huge ~$32k–$33k residuals appear only if the 20 NO-side sell proceeds (including two 10,000 ct fills at ~0.999 on 2026-11-28) are treated as cash-in; those are cash-outs / opposite-side closes, also visible as yes_ct=no_ct=10,000 on raw settlement cost rows, and are not parlay winnings. Unmatched fills (ticker not in the VIEW): 524 fills, buy cost+fee $2,829.6097 (mostly hist 2024–mid-2026, 504 combo / 20 single); unmatched raw settlements: 0.

IDEA-56 all 65: date_min=2026-10-21, date_max=2026-12-01, n_days=12, n_games=n/a, **TOO SHORT**. True orphans: n_days=5, TOO SHORT. Barred Nov 28–29 (descriptive): one orphan-grade night 2026-11-29, TOO SHORT.

**Verdict: RECONCILED_WITH_DUPLICATE_WINS, high confidence.** No betting rule adopted. Live ledger not edited.

## Exp 124 — IDEA-160 after-fee PCT_best vs log(n_quotes)

Data: the Exp 120 159-round table. Primary n=65, 12 nights 2026-11-11..2026-11-27, IDEA-56 **TOO SHORT**. Night-clustered bootstrap B=2000 seed 124. Minutes-to-first-start is not in the Exp 120 table or its inputs (lpe legs are [ticker, side] only) and was not invented.

Primary OLS: `PCT_best_after_fee ~ log(n_quotes) + log(posted) + n_legs`

| coefficient | point | night-clustered 95% CI | excludes 0 |
|---|---:|---|---|
| intercept | 0.729754 | [0.329509, 1.450560] | yes |
| **log(n_quotes)** | **0.151528** | **[−0.132374, 0.351425]** | **no** |
| log(posted) | −0.087620 | [−0.120253, −0.039257] | yes (negative) |
| n_legs | 0.000444 | [−0.008240, 0.006577] | no |

Drop Nov 11: log(n_quotes) 0.172391 [−0.087877, 0.394726], still includes 0. Drop the two accepts: 0.139842 [−0.124149, 0.343315], still includes 0. Barred Nov 28–29 (descriptive only, 2 nights, TOO SHORT, not used to pick): log(n_quotes) 0.160627 [0.102565, 0.181458], excludes 0.

Mean after-fee PCT_best by n_quotes bucket (primary):

| bucket | n | nights | mean | 95% CI | accepts | of which Nov 11 / NBA c1 |
|---|---:|---:|---:|---|---:|---|
| 2–4 | 28 | 6 | 0.421623 | [0.347822, 0.491542] | 0 | 0 / 0 |
| 5–7 | 13 | 5 | 0.522602 | [0.350935, 0.663624] | 0 | 0 / 2 |
| 8+ | 24 | 7 | 0.737750 | [0.625115, 0.882684] | 2 | 8 / 9 |

8+ mean 0.74 is below the idea's 0.95 bar (nights ≥ 5 is met). Means rise with the bucket, but this is **confounded with NBA c1 / Nov 11**: Nov 11 mean n_quotes = 10.75 vs 6.053 on other nights; NBA mean n_quotes = 10.0 vs 5.944 non-NBA; both primary after-fee PCT_best≥1 rounds were Nov 11 NBA c1 with 9 quotes; 8 of 24 of the 8+ bucket are Nov 11.

What predicts n_quotes (primary OLS, night-clustered): n_legs −0.118008 [−0.163320, −0.050487] (more legs, fewer quotes, excludes 0). NBA_c1 +1.961761 [−1.464978, 4.918369] includes 0; Nov 11 +1.953712 [−0.000, 4.111486] includes 0; log_posted includes 0.

Idea success metric not met. **Verdict: INCONCLUSIVE_CONFOUNDED, high confidence.** No quote-count or construction rule adopted.

## Files

- `exp123_idea159_orphan_reconcile.py` → `exp123_idea159_results.json`
- `exp124_idea160_pct_vs_nquotes.py` → `exp124_idea160_results.json`

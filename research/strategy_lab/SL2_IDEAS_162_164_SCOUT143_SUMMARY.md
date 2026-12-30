# SL-2 Exps 126–129 (IDEA-162, 163, 164, Scout 143 k_legs) — 2026-12-02 ~10:13–10:25 AM PT

Paper only. Read-only. No live ledger/builder/placer edits, no RFQs, no push. Exp 125 (Scout 143 paper-trial / ask-band run, commit 44cb3c764) was left untouched; this cycle’s Scout 143 is Exp 129 on k_legs.

## Exp 126 — IDEA-162 unmatched fills and the true cash scoreboard

524 unmatched fills confirmed (504 combo / 20 single), all from `hist_fills`, 2024-11-25..2026-09-18 (168 days, IDEA-56 not too short). Buy+fee $2,829.6097. Nov 28–29 unmatched n=0 (shown apart).

Sell decode (all 20 sells are side=no): 14 YES cash-outs, proceeds = count×yes_price − fee = $604.2799; 6 opening NO buys (no prior YES fill), cost = count×no_price + fee = $1.0097. Naive NO-side “proceeds” $34,299.7484 are not cash-in (naive residual $33,544.5992).

Unmatched cash-outs $448.0769; unmatched settlement revenue in the current pull $0.00 (see coverage).

Deposits <redacted> (fees $59.00). Withdrawals <redacted> applied (15th row failed $1.00 on 2026-09-04, not counted). Latest raw_live snapshot 2026-12-02 06:02:43 AM PT: cash <redacted> + portfolio <redacted> = <redacted>.

**True lifetime P&L (cash+portfolio) = <redacted>**, beside the ledger-slice figure **<redacted>** (5 wins, stake $841.0392). Cash-only −$2,865.1937. The ledger slice is the jsonl VIEW (mostly Oct–Dec 2026). Most of the lifetime burn is the unmatched 2024–Sep 2026 book.

Fill-based identity residual after the correct sell decode: implied ending cash <redacted> vs observed cash+portfolio <redacted>, residual **−$151.879**. Settlement files cover 2026-09-24..2026-12-02 only; there is no hist_settlements pull; every unmatched fill is dated on or before 2026-09-18. Two IDEA-104 historical wins on unmatched tickers would have paid $200 and $10 (the $197 parlay is followed by <redacted> of withdrawals on 2026-03-12). The $151 residual is missing historical settlement revenue, itemized, not forced to zero.

**Verdict: RECONCILED_WITH_RESIDUAL, high confidence.**

## Exp 127 — IDEA-163 win cash vs the ~$140 gap

Every jsonl row with pnl>0 (n=13) has matching cash: 7 paid by settlement (pnl $37.3059, payout $52.90, matches raw settlement revenue exactly) and 6 paid by sale / cash-out (pnl $90.8011, proceeds $136.1821). No-cash jsonl wins: 0. Two further cash-outs have payout>0 but pnl≤0 (proceeds $20.0209).

Gap: jsonl-implied $193.3015 (stake $841.0392 + pnl −$647.7377) minus raw settlement $52.90 = **$140.4015**. Almost all of it is the $136.1821 of winning cash-out proceeds booked as payout in jsonl (raw settlement.revenue is $0 on those paired contracts). Remainder $4.2194. Adding the two losing cash-outs ($156.203 total proceeds) overshoots implied by $15.8015 — a leftover booking inconsistency, not missing formal settlements.

IDEA-104 published (Exp 67 all_excl_barred): **8 / 15.039 = 0.532**, night CI [0.228, 0.843], n=703, 209 nights 2024-11-25..2026-11-30, not too short. All 6 window-tier wins have cash. Two historical wins have no cash in this pull (BTCMINY-24DEC31-50000, 2024-11-25, <redacted>; parlay A31F584BCD9, 2026-03-11, +$197) because settlements start 2026-09-24; both have hist fills; the $197 win is consistent with the next-day <redacted> withdrawals. Coverage-sensitivity if those two are dropped: **6 / 14.070 = 0.4264**. That is not a finding they never paid, and IDEA-104 files were not edited.

**Verdict: GAP_ITEMIZED_HISTORICAL_COVERAGE_GAP, high confidence.**

## Exp 128 — IDEA-164 forward-look spec (low priority, spec only)

One look after 14 RFQ nights: after-fee PCT_best ~ log(n_quotes) + log(posted) + n_legs + family FE, night-clustered. Success: log(n_quotes) slope CI excludes 0. Requote log must keep n_quotes and all quotes (plus family, n_legs, posted, night, round id). No RFQs, no formal prereg, no live edits. IDEA-56 TOO SHORT if n_days<14 at the look; Nov 28–29 shown apart.

**Verdict: SPEC_WRITTEN, high confidence (spec only).**

## Exp 129 — Scout 143 on k_legs (Exp 125 untouched)

k_legs n=67,704; excluded 448 saturated (model_p_raw ≥0.999 or ≤0.001); eligible 64,188. No volume/OI and no minutes-since-listing; not invented. Regimes = league × mtype, rare train cells merged on train counts only. Frozen Exp 83 BLP used as the beta-pool comparator (train Nov 6–20, no test lookahead).

IDEA-56 all: 2026-11-06..11-29, 20 days, 295 games, n=64,188, not too short. Train 11 days / 157 games / 34,403 TOO SHORT. Test 7 days / 104 games / 22,342 TOO SHORT. Barred 2 days / 34 games / 7,443 TOO SHORT, shown apart.

Lambda 1000 (chronological train CV) shrinks regimes to the global fit (a=−0.016632, b=0.924461, c=0.080856). Every regime c_r game-bootstrap CI includes 0.

Held-out Brier / log loss: price 0.183109 / 0.545069; global blend 0.182772 / 0.544041; regime pool 0.182768 / 0.544026; Exp 83 beta pool 0.182909 / 0.544429; model 0.190361 / 0.563135.

ΔBrier regime−global −0.000004 [−0.000021, +0.000011], includes 0 (no CI-clear Brier gain). ΔBrier regime−price −0.000341 [−0.000633, −0.000071] excludes 0 but is not the kill comparison and is tiny.

**Verdict: KILL, high confidence.** (No CI-clear Brier gain vs the global blend, and c_r is about 0 in every regime.)

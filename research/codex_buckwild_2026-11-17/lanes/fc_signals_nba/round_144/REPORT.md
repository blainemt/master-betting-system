# Head coach: another count did not beat a price

Round 143 correctly exposed the F3 and F6 timing failures, but counted existing data without scoring a single authenticated Kalshi contract. The drill now is to close the gap between a fixed protocol and a trustworthy future score, while resisting another unscored cohort. This round formally reports the existing F3 prereg and supplies a synthetic-tested scorer; it does not deliver the economic result Blaine asked for.

**Verdict: NEEDS_FORWARD_DATA.** New real eligible signals / priced contracts / settled games / economic tests: **0 / 0 / 0 / 0**. Local BY **m=0**; effect sizes, game-cluster CIs, adjusted p-values, model-versus-market log loss and calibration, and ask-plus-fee and stressed ROI are **undefined**. Neither follow nor fade has been empirically established or refuted by this round. No feature was promoted. Confidence is high in the five passing bounded synthetic checks, but unknown for actual signal timing, market execution and profitability.

## Already-open F3 study: formal report

[Round 139](../round_139/REPORT.md) reports an existing fixed money-versus-ticket divergence test with follow and fade at each side's own native ask. Its prior per-day census found **4,246** schedule-linked discovery rows over **187** games and **868** validation rows over **59** games; every row failed the required pre-tip flag. The rows were labeled close-only and cannot support the specified 30-minute decision. These are prior bounded counts, not freshly verified source truth; the eligible-to-exact-Kalshi-ticker mapping rate is **undefined (0/0)**. Daily coverage is retained in [round 139's table](../round_139/coverage_daily.csv), with 90- and 5-minute preliminary results and detailed gate logic in its report. The lack of qualifying rows does not prove that no independent archive exists elsewhere.

The Oct 21–Nov 15 and Nov 16–23 discovery and validation windows are already exposed and could not alone establish an independent edge. The parent Nov 25–Dec 21 holdout remains sealed; none of its records, metadata, prices or results was inspected. F3's prospective extension begins Dec 22, with validation and confirmation later. Original parent prerequisites still apply. This cycle formally reports **one existing prereg**, opens **zero** new economic preregs and cohorts, and retires none. The round-only [protocol](PREREG.md) was committed at `af9424aaf` before synthetic scoring and does not amend the frozen original.

## Scorer for the existing protocol

The new lane-local [F3 scoring kernel](f3_scoring.py) takes only manually supplied pre-vetted binary rows, with one unique game ID per row. It computes the fixed midpoint ±3-point forecasts; paired midpoint and YES-ask log loss/Brier; follow and fade payoffs at their separate side asks; unrounded `0.07*P*(1-P)` fees; +1¢ stress with invalid stressed prices counted; game resampling; and four primary sign-flip tests with BY correction. ROI and its intervals resample total net and total ask cost together. Sign-flip exchangeability and independent games remain assumptions; the default 2,000 bootstrap and 10,000 sign-flip draws use the fixed seed 139. The scorer explicitly reports global family size unknown. One game cannot support its intervals; two games are merely a computational minimum, not a valid sample-size or promotion gate.

Five [synthetic checks](test_f3_scoring.py) pass: hand-computed follow/fade and proper scores; game-level ratio bootstrap against all two-game resample outcomes; BY step-up values; enumeration of the four two-game sign patterns with plus-one p-value; and stress exclusions plus duplicate/invalid-row rejection. The first run exposed two errors in the **test expectations**—fade arithmetic and an inappropriate four-point percentile interpolation—both corrected against hand calculations and a properly repeated discrete resample distribution before the passing run. These are fabricated games, not price or outcome evidence. The kernel does not authenticate timestamps, source/extraction receipts, exact identity, full two-sided books, contract terms, final settlement, quote persistence, fill, multiple-testing history or parent promotion gates. It is not wired to production or any cohort, and requires independent review before use on real cases.

[Collection handoff](REQUEST_UPDATE.md) specifies the missing receipt chain and failed-poll denominators. No Firecrawl request was made. The shared Firecrawl request file is outside the explicit write scope, so this handoff is local.

## Scoreboard and next drill

| Sport / market | New priced / settled | Model vs market log loss / calibration | Ask+fee ROI / +1¢ |
|---|---:|---|---|
| NBA F3 moneyline | 0 / 0 | Unknown / unknown | Unknown / unknown |
| NBA F1/F6 props and other game lines | 0 / 0 | Unknown / unknown | Unknown / unknown |
| Other sports | Not assessed | Unknown / unknown | Unknown / unknown |

Round-built 750x+ paper tickets / authenticated maker payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, actual payout-implied chance, calibrated model joint and fill haircut remain unknown. Gross pre-cost break-even probability is **0.133333% at 750x** and **0.100000% at 1000x**. The exposed selected Nov 13–15 mixed-sport reference is n=473, model/ask log loss .375/.313, hit/model/ask 89.6%/79.8%/90.6%; it is not a new OOS score. There is no evidence here of a 99%-versus-50% executable discrepancy.

Next obtain the already-requested source and extraction receipts, uniquely mapped event, independently timed sized native asks and final settlement under the existing F3/F1/F6 protocols. Score only when the applicable windows mature and every seal and settlement gate is satisfied, then require both-direction reporting, game-cluster inference, complete multiplicity accounting, fees, stress and independent confirmation. Do not launch a new lane cohort until one of the already-open frozen cohorts is graded or explicitly retired.

The 746 root-round reports present at inventory were mechanically read (4,105,911 bytes; path-and-content SHA-256 `a59629542b452c9209085221d9e3d99161533d8d9153c1ef565e176d4c4b0587`), not substantively reviewed in full. No betting, orders, RFQs, tickets, source calls, sealed holdout reads, protected services, frozen records, real-bet files, or deployed model changes. Local commits only.

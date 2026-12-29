# Head coach review: stop mistaking a waiting round for a score

Round 153 respected four seals but left the real-ticket calibration fix unfinished. We needed a working diagnostic with side-aware prices, missingness and settlement provenance; more coaching prompts alone do not improve the model. This round makes a limited diagnostic, not a daily-feed repair or an edge test. Next score the four original prospective cohorts only after their individual gates and all their own finality and settlement requirements are met; then build a complete, independently reconciled current feed.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is moderate in the arithmetic for the explicitly scoped, selected historical records; low in price provenance and complete coverage. No model, coefficient or betting rule was promoted. Zero new economic preregs, prospective outcomes, or hypothesis tests were opened or scored. The lane has four frozen unscored cohorts, so its two-cohort cap prevents opening the requested new prereg; the 3:09 AM PT manager rule forbids opening more than are closed. We did not retire or score any cohort to bypass it. This descriptive review of already-exposed real-ticket legs is not the requested preregistered OOS test.

## Calibration diagnostic — selected, exposed, not OOS

The new offline [script](reliability.py) reads the existing real-combo ledger and linked `data/real_bets/*_legs.json`, plus two existing settlement caches, read-only. It restricts results to **NBA player-prop events November 17–24**, before the manager's November 25–December 8 sealed windows; NFL and game lines are excluded, as are newer NBA lane cohorts. It issues no network calls. A record is a leg occurrence per distinct linked legs file; repeated ticker/sides across files remain repeated. The dates with eligible records are November 20–22, not a complete daily or 30-day sample. Some tickets/legs are missing or not linked; five ledger paths were outside the permitted directory and excluded. All 232 selected binary outcomes came from an existing cache marked finalized, not independently reauthenticated at the venue.

| Exposed NBA prop subset | n / games | Hit / model mean | Hit − model, game bootstrap 95% CI |
|---|---:|---:|---:|
| All linked occurrences | 232 / 19 | 90.52% / 80.42% | +10.10 pp [+4.62, +14.80] |
| Model 70–80% | 123 / 18 | 89.43% / 77.03% | +12.40 pp [+2.47, +19.40] |
| Model 80–90% | 103 / 19 | 92.23% / 83.78% | +8.46 pp [+3.55, +13.21] |
| Model 90–95% | 5 / 3 | 80.00% / 91.60% | −11.60 pp [−41.48, +9.79] |
| Model 95%+ | 1 / 1 | 100% / 95.40% | +4.60 pp; CI unavailable |

These are selected, repeatedly exposed records, not randomly sampled legs or new forward evidence. Intervals resample the 19 ticker-derived game IDs, 2,000 draws, seed 154; they do not correct for shared date shocks, adaptive research or uncertain model provenance. The first-occurrence unique-ticker/side sensitivity has 161 legs / 19 games and hit minus model +7.57 pp [+2.27, +12.44]. Ordering may change which duplicate's stored p is retained.

None of the 232 carries a qualifying strict side-aware ask under the Exp 66 field order. For 144 legs / 10 games / two dates, a `price` or `ask_now` builder field exists. On that **proxy-only subset**, model / proxy log loss is **0.3450 / 0.2563**, model / proxy Brier **0.0908 / 0.0672**, difference **+0.0236** [+0.0119, +0.0341] game-bootstrap CI. Hit / model / proxy are **92.36% / 79.51% / 88.29%**. One hypothetical contract per leg at this unverified proxy plus the unrounded fee 0.07 × price × (1 − price) gives **+$4.85 on $128.15 cost, ROI +3.78%** [−1.17%, +7.75%] game-bootstrap CI; +1¢ per leg gives **+$3.49, ROI +2.69%**. This is not an observed single-leg trade, authenticated timed ask, fill, actual ticket P&L, or evidence of profitability. The proxy is not necessarily a side-correct executable price. Results are in [JSON](reliability_results.json), including series breakdown and missingness.

This diagnostic cannot replace the daily monitor: it intentionally stops at November 24 to avoid protected windows, does not establish latest-settlement freshness, and its source linkage is incomplete. It excludes unpriced rows only from the price comparison, not from model calibration. The existing live daily job remains unchanged. Any real-ticket financial totals should be labeled **live-tier only, understates historical loss (−$2.8k lifetime)**; the hypothetical amounts above are not lifetime or realized P&L.

## Existing prospective studies — formally reported, not closed

| Study | Earliest permissible PT time | Status |
|---|---|---|
| [R137](../round_137/PREREG.md), ladder pairs | Dec 2, 4:00 AM | WAITING: authenticate contract identities and terms, finality, venue results and void handling. |
| [R138](../round_138/PREREG.md), recovery | Dec 2, 1:30 AM | WAITING: verify finality and settlement; one captured game is underpowered. |
| [R139](../round_139/PREREG.md), prior script | Dec 2, 4:00 AM | WAITING: verify identity, terms and final venue results. |
| [R140](../round_140/PREREG.md), workload | Dec 2, 4:00 AM | WAITING: validate original frozen rows and independent final settlement, including voids. |

A clock gate alone is not evidence all markets are final; the longer validation and held-out windows retain their original terms. Do not inspect H_SPREAD, R18F or any other protected cohort.

## Scoreboard and parlay readiness

| Sport / market | Newly graded prospective legs | OOS model / ask log loss, calibration, ROI at authenticated ask + fee |
|---|---:|---|
| NBA player props | 0 | Unknown; exposed proxy diagnostic above is not an OOS score. |
| NBA game lines and other sports | 0 | Not tested. |

Round-built 750x+ paper tickets / verified maker-priced / positive EV established / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Full-day counts, calibrated joint probability and fill haircut are unknown. Gross payout break-even is **0.133333% for 750x** and **0.100000% for 1000x**, before additional costs. No 99%-versus-50% claim.

Verification: synthetic checks cover eligibility/date boundaries, rejection of non-NBA and game-line tickers, NO-side YES-ask exclusion, invalid numbers, fee arithmetic, Brier difference, and empty cells; the run completed with no network or write to source data. These checks do not authenticate real quotes, model timestamps, missing tickets or settlement rules. The requested read of every previous main-loop report was not completed; no exhaustive novelty claim is made. Paper only; no orders, RFQs, tickets, protected service edits, or pushes.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; four studies formally waiting, zero new economic preregs or prospective scores; selected historical NBA prop diagnostic has no strict asks; no promotion.

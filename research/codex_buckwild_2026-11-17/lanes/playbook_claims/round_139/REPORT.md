# Head coach: fixing the selector is not finding an edge

Round 138 made the CBB rung distribution more balanced but failed its own completeness and exact-tie checks; one ungraded day could not validate anything. This round first made a different mistake: requiring literal equality of settlement text rejected every pair because each text contains its own threshold. We preserved that failure, preregistered a narrower normalization rule, found Dec 2 books were not yet listed, then preregistered a fresh Dec 1 quote screen. The resulting prices show no positive minimum-payoff margin in the sampled pairs. Next drill: collect a genuinely new multi-day cohort with rule text verified in advance, then measure realized returns and fill risk rather than repeating another same-slate snapshot.

**Verdict: NEEDS_FORWARD_DATA.** V3 screened **94 pairs across 47 scheduled CBB games** on a previously exposed date, 0 with a positive fee-adjusted binary-payoff lower bound, and 0 of 88 stressable pairs positive after adding 1¢ per leg. This is a two-direction price diagnostic, not a settled economic test, a fill, independent out-of-sample performance, or proof no positive-EV opportunities exist. Confidence is high in the independently rechecked quoted arithmetic, conditional on archived data; low for generalization, execution, identity and contract settlement. No model, rule or playbook claim was promoted.

## Three preregistered attempts

| Attempt | Scope and observation | Result |
|---|---|---|
| V1 | Dec 1 totals; prereg `06f26922f`, code `952effbfb`; capture 1:26:15–1:26:31 AM PT | 926 books requested, no reported retrieval errors; 375 candidate pairs rejected for literal rule mismatch; **0 qualified**. It did not test an economic effect. |
| V2 | Dec 2 totals; prereg `204a63940`, code `9ad8f42ae`; capture 1:27:21–1:27:24 AM PT | Complete metadata response but **0 target books requested**. No new-slate observations. |
| V3 | Dec 1 totals, fresh snapshot on previously exposed date; prereg `4e761a507`, code `f2cf842bd`; capture 1:28:05–1:28:22 AM PT | 926 books requested; no reported retrieval errors. After exact event/time/depth/normalized-rule and same-response filters, 375 candidate pairs; deterministic midpoint ranking selected 94 pairs in 47 games, at most two pairs per game. Nine events had ambiguous or missing matches, eight pairs crossed response batches and two markets lacked size; counts occur at different funnel levels. |

The complete series pagination and absence of reported request errors do not prove every listed market was returned: requested-vs-returned ticker completeness was not independently reconciled. A missing candidate book would be excluded. The v3 date and markets overlap prior research; its price snapshot is new and after the preregistration but is **not independent OOS replication**. V2's zero books are availability at that specific capture, not proof the slate will never list.

## Price bounds, not fills

For lower-threshold YES plus higher-threshold NO, if both markets have compatible binary settlement, the pair pays at least $1. With one paper contract each, margin = $1 minus the two contemporaneously displayed asks and the unrounded fee proxy `0.07 × price × (1 − price)` on each. This conditional floor does not cover voids/fair-value settlement, a price disappearing, sequential execution, or actual exchange fee rounding. Neither leg was ordered. Quotes were obtained in the same API response, but time-aligned books and displayed size do not establish simultaneous execution.

| Metric | CBB full-game totals |
|---|---:|
| Selected pairs / games / dates | 94 / 47 / 1 |
| Mean lower-bound margin, fee proxy | −$0.18247 per pair |
| Range of lower-bound margins | −$0.98139 to −$0.06469 |
| Positive lower-bound margins | 0 / 94 |
| Stressable pairs, +1¢ each leg | 88 / 94 |
| Mean base margin on those same 88 | −$0.12810 |
| Mean stressed margin on those same 88 | −$0.14796 |
| Positive stressed margins | 0 / 88 |

Six stressed pairs were excluded because at least one shocked ask would exceed 99¢. The best sampled floor is negative; a negative floor is **not** proof that the pair has negative expected return, since both legs can win. No calibrated probability for that middle interval or actual execution cost is supplied. No game-cluster CI is claimed for this descriptive, non-independent one-date screen.

The [compressed capture](capture_v3_2026-12-01.json.gz) retains exact bytes and hashes; the [frozen cohort](frozen_cohort_v3_2026-12-01.json) retains the selected quotes and full rule text. An independent arithmetic [verification](verification.json) rehashed 26 receipts, checked 94 pairs and unique tickers, reconstructed size and asks, recomputed margins, checked exact normalized rule equality and same-response timing. The shortest lead to scheduled tip was 391.66 minutes and the slowest selected response was 0.883 seconds. This check did **not** independently reconstruct eligibility and selection completeness, authenticate ESPN–Kalshi identities, exchange timestamps, official settlement semantics or real fills. A literal normalization match is not an independent rule review.

## Scoreboard and claim custody

| Sport / market | Newly settled legs | Model / ask log loss, calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB totals | 0 | Unknown: no independent forecast or outcome | Unknown / unknown |
| NBA, NHL, NFL, CFB and other markets | Not assessed | Unknown | Unknown |

All four settlement slots across V1 and V3 remain unscored; V2 enrolled none. Actual settled tests run **0**. Within each preregistered two-slot family the conservative placeholder is p=1 and BH/BY q=1; these are missing-test placeholders, not empirical p-values. Effects, settled ROI and confidence intervals are unavailable. The separate earlier selected Nov 13–15 mixed-sport sample was n=473, model/ask LL .375/.313, hit/model/ask 89.6%/79.8%/90.6%; it is not this cohort. No parlay-readiness bucket was newly graded.

Built this round: **0** paper 750x+ constructs, **0** authenticated maker payouts, **0** proven positive-EV tickets and **0/0** settled ticket hits; full-day counts are unknown. Gross break-even joint probability is **0.133333% at 750x** and **0.100000% at 1000x** before extra costs. Calibrated joint probability, actual payout, haircut and distance from break-even are unknown; there is no proven 99%-versus-50% gap.

Original C1.8 remains **OPEN / SPEC** under its frozen NBA/NFL/NHL protocol; this CBB price-floor screen is not that ECE/Brier test. C3.8's broad prior refutation is not reversed by a conditional quote screen. The new [OURS] claim and its two-sided falsifier and test are in [PREREG.md](PREREG.md), with separately committed revisions [V2](PREREG_V2.md) and [V3](PREREG_V3.md); [handoff](PLAYBOOK_HANDOFF.md) records the requested shared-playbook reconciliation. The explicit round-only write restriction prevented updates to shared playbook files, claims.json, integration, class outline, feature universe and engine. The shared scoreboard entry is appended separately; its unrelated dirty changes are not staged or committed.

V3's selected outcomes are embargoed until **Dec 2, 4:00 AM PT**, all selected markets are terminal, and a separate documented identity and official-rule review is linked to the cohort hash. Do not request even partial outcomes early. A future multi-date study must be preregistered and committed before its quotes, separately authenticated, scored against real asks with clustered uncertainty and fees, and replicated before any promotion.

The playbook registry, frozen test descriptions, integration map, recent lane reports, literature synthesis, historical trends and mass-search leaderboard were consulted. The hundreds of main-round reports and all other-lane reports were not exhaustively reviewed; novelty across the whole archive is not established. No underlying named sealed pool was accessed, no bets, orders, RFQs, venue tickets, pushes, deletions or protected-service changes occurred.

# FBQ-751 — Injury-exit beneficiary chains and cross-ticket dependence

**Verdict: INCONCLUSIVE**

## Strongest counterargument first

- The fixed F1/F2 folds cannot be reconstructed for substitution-chain features: the available player-level PBP is 2025-26 plus partial 2026-27; 2023-24/2024-25 substitution-event history is absent. Thus no season-by-season OOS model comparison vs parent and real-vig market exists.
- Dec-2026 quote/results audit: 28,500 settled NBA side-legs across 17 ET dates (['2026-12-03', '2026-12-25']); the quote-coverage gate is PASS.
- Actual archived Kalshi tickets: 266 placed rows, 46 ET dates, 0 rows placed in Dec 3-26. Ticket membership does not join to the complete Dec quote/results panel with beneficiary labels; no independent-product or nth-root combo proxy was used.
- The event-response targets are attempts and rebound counts, not prices for a matching beneficiary outcome. Therefore Brier/log-loss vs parent/market and fee-adjusted ROI are not estimable, and the predictions CSV is header-only rather than fabricated.

## Coverage and split audit

- Read-only box cache: 89,639 rows; seasons {"2023-24": 25975, "2024-25": 26026, "2025-26": 26173, "2026-27": 11465}.
- Player PBP parsed: 1,216 2025-26 games and 346 2026-27 games over 49 ET dates. Dates were converted from UTC timestamps to America/New_York before joins; Nov 28-29 excluded.
- F1 substitution chain: unavailable; F2 prior-season chain fit: unavailable; F3 frozen 2025-26 chain history to current season: event-level diagnostic only.
- No SQLite databases opened; no model/trading APIs, live processes, or environment variables accessed.

## H1 — direct substitution beneficiary vs shared-court teammates

For clean first-half exits, the direct sub-in was compared with other teammates present in the post-substitution lineup. The outcome is post-exit FGA/minute minus the player’s own prior-10-game FGA/minute, scaled per 36. This is a same-game descriptive diagnostic, not a predictive or causal estimate.
- Eligible F3 exit episodes with shared controls: 210.
- Direct-minus-shared excess FGA/36: -0.11342782390411663; game-cluster 95% CI [-0.9772337526669945, 0.7592312502931186]; date-cluster mean -0.11342782390411663, 95% CI [-1.0185295529100022, 0.7796127626057853].
- Interpretation is descriptive only: substitution order and non-foul/non-blowout halftime disappearance are imperfect injury proxies; rotation assignment is endogenous.

## H2 — opposing rim-protector exit

- Equal-duration pre/post PBP windows were available for 212 clean exits; 61 had exit-player prior blocks/36 at or above the training-only 75th percentile (1.029/36).
- In that upper-quartile subset, post-minus-pre opponent rim FGA/36 was -2.31 (game CI [-5.613528921023359, 1.4500403225806449]); rim makes/36 -0.96 (CI [-3.977840909090909, 2.0865432997881324]); OREB/36 -0.86 (CI [-4.233976574500768, 2.5507991803278642]). Point estimates are negative, while all three intervals include zero; confounding and the small event count limit interpretation.

## Creative feature scan (t2735u)

Five predeclared candidate families were scanned against the paired H1 response: direct-pair historical substitution rate (rotation), exiting-player blocks/36 (shot geometry), beneficiary usage/minute (opportunity quality), beneficiary rest days (fatigue), and beneficiary prior FGA-rate CV (hidden box-score variability). The historical chain-rate slope was -0.86 FGA/36 per SD (raw p=.017; BH q=.085; Holm p=.085); no candidate survives correction. This F3-only scan cannot satisfy the fixed F1/F2 model gate.

## H3 — cross-ticket beneficiary dependence

**Not estimable.** Actual ticket membership and settled outcomes could not be joined to the current Dec-2026 quote/results panel with a verified injury-beneficiary assignment. Leg-level `fs_parlay_legs` is not treated as ticket membership, and no synthetic combo prices or nth-root markup allocation were used.

## Gate and artifacts

- Verdict is **INCONCLUSIVE** because F1/F2 PBP coverage, a relevant priced beneficiary target, and complete F3 ticket-beneficiary labels are missing. No ROI, EDGE, or deployable fix claim is made.
- No `translated_main_fair` rows were used. No maker ROI claim was made; FBQ-400 maker simulator was not needed for non-ROI descriptive diagnostics.
- Script: `fbq751_corr_injury_exit_beneficiary_overlap.py`; metrics: `fbq751_corr_injury_exit_beneficiary_overlap.json`; predictions: `fbq751_corr_injury_exit_beneficiary_overlap_preds.csv` (header-only; no valid market-target predictions).

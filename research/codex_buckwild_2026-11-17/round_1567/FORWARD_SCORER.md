# DISABLED — preparation was outside the authorized scope

The Dec 4 pre-noon fallback limits NCAAB forward-test preparation to already-settled or due-and-unsealed samples. This cohort did not meet that condition. This preparation was therefore out of scope. The script is disabled and must not be used unless a later applicable instruction authorizes the work. The text below describes the attempted preparation, not permission to proceed. No outcomes were read or scored.

# Preparation for the existing NCAAB forward look

This is an **unscored preparation**, not a new hypothesis, freeze, registration or permission to inspect results. The binding protocol is [the existing manager preregistration](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md). No real scoring input was opened or generated here. The script is research code requiring independent review before use; it cannot prove source completeness, contract identity, a fill, seal release, or family eligibility by itself.

## Gates and custody

The earliest script-allowed date is **December 18, 2026, noon PT**, a conservative operational floor: the first 14 possible Pacific dates end December 17. This floor is necessary, not sufficient. The existing prereg requires at least 14 actual distinct eligible settled game dates and 200 distinct eligible settled games; every applicable seal must have lifted, closed or overlapping cohorts must be excluded without opening still-sealed material, all eligible games must be resolved or excluded, and the relevant hypothesis family must have capacity under the across-windows cap. Follow later or stricter dates if applicable. Do not perform interim scoring.

After all applicable gates are verified, independently construct a CSV with **all** eligible candidate contract sides, including negative apparent edges. Inputs must be assembled from the first frozen pre-tip forecast per game and the last independently archived valid pre-tip quote per contract, with contract mapping and settlement reviewed. For each side supply its actual side bid and ask (for NO, use actual NO ask or 1 minus YES bid and the corresponding NO bid); never infer execution or trade size. `p` is the frozen model's probability for that exact side and half-point strike. No synthetic price, post-tip quote, post-prereg backfilled forecast, void, push, unresolved result or uncertain mapping belongs in the CSV. Preserve the quote timestamp, source, settlement source and mapping evidence; report exclusions by reason in the clearance. The script rejects invalid rows instead of silently dropping them. It does **not** establish that a submitted file contains every eligible contract or that the reviewer correctly mapped its sides.

One row per `(game_id, family, ticker, side)`; `family` is `winner`, `spread` or `total`, `side` is uppercase `YES` or `NO`. Required CSV columns:

```
game_id,family,ticker,side,quote_source,mapping_evidence,settlement_source,start_utc,forecast_utc,quote_utc,settled_utc,p,bid,ask,outcome,strike
```

Timestamps must have explicit offsets; outcome is binary for the side. `strike` must be a half-point number for spread/total and may be blank for winner. Forecast and start times must agree across all rows for a game. Reviewer evidence must establish earliest forecast, last valid eligible quote, contract side/strike/settlement mapping, date and time consistency, exclusion of overlaps, and complete inclusion. Every eligible game must have a pre-tip forecast; missing independent prices make the priced sample smaller or zero. Do not use a provider-labeled close without an actual verified pre-tip observation timestamp.

Before allowing the program to open the CSV, create a clearance JSON with `sample_id` = `CBB-CM-2026-12-04-PRESAFE`, `prereg_sha256` = `d61501fe306af27794ff924c5d7371ad38ce13e2e833a20b021f60d9f07df9d2`, `input_sha256`, `family_id`, `reviewer`, `review_notes`, and a dictionary `exclusions` of counts/reasons. The following boolean fields must all be true: `all_applicable_seals_released`, `closed_and_sealed_overlaps_excluded`, `all_cohort_games_final_or_excluded`, `source_custody_and_completeness_reviewed`, `first_forecasts_and_last_eligible_quotes_verified`, and `hypothesis_family_open_under_three_look_cap`. These are reviewed attestations, **not automated proof**. The CSV hash can be calculated without examining its records.

After the clearance review and **before scoring**, register exactly one JSON line in `research/codex_manager/look_ledger/CBB_CM_20261204_PRESAFE_LOOK.jsonl` containing `sample_id`, `family_id`, `prereg_sha256`, `input_sha256`, `status` = `registered_before_scoring`, and a timezone-aware `registered_at_utc` reflecting the real clock. Check the shared ledger and all family/sample look histories first; this dedicated file does not independently enumerate previous looks. The existing PLANNED record is not a scored-look registration. Do not create this entry before the gates are met. Append a scored/closed ledger record immediately after the one official result and never rerun the look. The program rejects a ledger file containing more than one record for this sample, but cannot prevent someone from copying or deleting a ledger file; operational controls and review still matter.

When eligible, execute once with a new output file:

```
python3 -B research/codex_buckwild_2026-11-17/round_1567/score_forward.py \
  --clearance /path/to/reviewed_clearance.json \
  --ledger research/codex_manager/look_ledger/CBB_CM_20261204_PRESAFE_LOOK.jsonl \
  --input /path/to/reviewed_candidate_sides.csv \
  --output /path/to/new_official_result.json
```

## Output and checks

For each game/family the script chooses the largest model-minus-ask side, then ticker and YES-first to break ties, as specified. It emits model, ask, midpoint and fixed 50/50 blend scores and calibration, pooled and by family. Paper entries require a 5-cent model-minus-ask gap; per-contract fees use the preregistered rounded formula. The three ROI tests use a centered Pacific-date cluster bootstrap (10,000 draws, seed 20261204), with missing or degenerate tests assigned p=1 for Holm adjustment. Only Holm-adjusted p-values are emitted. Game-cluster bootstrap intervals are descriptive, with simultaneous Bonferroni coverage across six probability differences and separately across three ROI intervals; their seed is 1567. This adds no new hypothesis test. These intervals are not the preregistered date-cluster ROI tests. A zero-cost bootstrap replicate makes the ROI interval unavailable.

The scorer does not automate an assertion of promotion or fabricate ticket ROI. Apply every preregistered pass criterion, disclosure and independent review to the official report, and distinguish hypothetical fee-adjusted entries from fills. Model/market probability scores are price-selected. Same-game dependence and actual combo fill prices remain unmeasured.

Run `python3 -B research/codex_buckwild_2026-11-17/round_1567/test_score_forward.py` to test with generated synthetic rows only. The synthetic tests do not certify actual data custody, market availability or seal eligibility.

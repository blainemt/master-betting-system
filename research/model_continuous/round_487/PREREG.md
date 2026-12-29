# Round 487 preregistration — December 8 settled ticket legs

Written 2026-12-08 22:10 PT before this round opens ticket legs or the ledger's verified final results for scoring. This is an exposed audit of already seen results, not a prospective test. CURRENT 19 has priority. Read the published game-line backfill first; do not replay it or touch the sealed round 450 or other sealed captures. No betting, RFQs, spending, promotion, model fitting, or live database writes.

## Cohort and source

Take December 8 placed tickets in `data/real_kalshi_combos.jsonl`, using ticket-linked receipt data if needed. Include only exact binary contract sides whose own final results are verifiable from the December 8 finalized games listed in `research/bankroll_scaling/LEDGER.md` and source receipts or independently authenticated game finals. A settled parlay does not imply every individual leg has finished: grade the individual contract from its actual final and contract rule. Exclude pending, void, unresolvable, ambiguous identities/lines/rules or unsettled games. Preserve exclusion reasons and evidence. Deduplicate primary sample by exact ticker and side, with conflicting model p, ask or result retained as separate unscored conflicts; additionally report ticket-instance coverage. Never infer an ask from model p, the parlay fill, opposite-side ask, or current quotes. If model p is missing or probability provenance is ask-derived, disclose; no fabricated model. Preserve recorded p >= .95 in this audit as an observed printed value, not a valid `alt_ladder` model input, and identify it separately if present.

## Families and measures

Prespecified mutually exclusive categories: NCAAB game total OVER, NCAAB favorite-by-X NO, live_ingame margin/total NO, NHL player points, and other. Classify on the actual market/side and time, without using outcomes. Report all finalized resolvable legs by family with numbers and missingness, and, only for paired legitimate recorded model p and exact-side ask in [0,1], n, hits, means, hit-minus-p, Brier(model) minus Brier(ask) and log loss(model) minus log loss(ask). Clip only log-loss inputs to [0.001, 0.999]; negative differences favor recorded model. Family overconfidence is a descriptive mean p above observed hit rate, not a calibrated rule or causal claim. Distinguish repeated contracts and game correlation, and use no significance or beats-ask claims from one night. Report no made-up CIs if game identity or sample size cannot support them. Log the actual looks and overlaps according to the shared ledger; consult capacity before scoring. Do not reopen a closed sealed cohort, or any previously exhausted sample/factor family. This audit does not compare a new policy or tune any threshold.

Reconcile source totals and output a reproducible per-leg table with fields necessary to independently verify classification, probabilities, grade and source; report excluded or missing fields separately. Freeze the extraction inputs by explicit file hashes and time of read where practical. This sample may overlap previously exposed work: determine that before scoring, and identify any not-new results honestly. No held-out claim, and no prospective scoring from this retrospective selection.

## Required concurrent assignments

The December 8 reliability refresh already exists; cite it without rescoring. Run the frozen November 29 live-clock protocol only if a newly established eligible capture exists; later queue coaching explicitly forbids repeating its source screen otherwise. Do not open Nov 29 live-ticket settlements to fit or select a rule. The November 29 holdout stays as recorded under the repeated-blocker instruction; no earlier game is scored for it. Round 450 stays sealed until approximately December 14, at least 14 Pacific dates after freeze.

Write REPORT with exact exposed and held-out counts, missing fields, confidence, and 0 promotions. Hand findings to Strategy Lab and Bet Placer via a repository artifact; no external messages. Commit only round-owned files and the queue, using `git commit --only`.

## Timestamp correction

The stated 22:10 PT was a mistaken minute. The original file modification timestamp was 2026-12-08 22:09:02 PT; it was written before the source grades and before computation. This correction was appended after scoring; it does not change the study rules.

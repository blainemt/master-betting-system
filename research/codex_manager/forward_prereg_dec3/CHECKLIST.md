# Dec 4 noon PT forward scoring checklist

Paper only. Governing freeze: `FREEZE_SPEC.md` (commit `6721a5082`); lane implementation records: `lanes/alt_line_coeffs/round_2/PREREG.md` and `lanes/quant_equations/round_1/PREREG.md` under `research/codex_buckwild_2026-11-17/`. The minimum is **150 binary-settled eligible legs/games per test**, after noon PT; no results before a registered look. Leave all other seals intact. Never place orders or write to the live DB.

1. Recheck family closure, overlapping samples and existing registrations in `research/codex_manager/look_ledger/RULES.md`, `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl`, `research/model_continuous/LOOK_LEDGER.jsonl`, and `research/model_continuous/look_ledger/ledger.json`. At preparation time, neither `fwd_dec3_altcoef` nor `fwd_dec3_quant` appeared in those ledgers: their freeze is **not a registered scoring look**. Recheck immediately before action; another process may register one. Do not exceed the family-wide three-look cap or duplicate a look.
2. At or after 2026-12-04 12:00 PT, run the two commands below. They inspect captures and query only a binary-settled availability flag from the local settlement cache; they return counts by test, not YES/NO outcomes or performance. `mode=ro` leaves the database unchanged. Missing cache rows, pending, void/scalar, and nonbinary results are not counted. Check source coverage and eligibility. A count below 150 means `NEEDS_FORWARD_DATA` for that test; do not register a family look unless at least one permitted test reaches 150. A later reconciliation can reduce usable count; a registered look still counts even if results become unavailable.

   ```sh
   python3 research/codex_manager/forward_prereg_dec3/score_forward.py altcoef --gate-only
   python3 research/codex_manager/forward_prereg_dec3/score_forward.py quant --gate-only
   ```

3. **Before opening any individual result**, if the relevant gate is met and family capacity remains, register exactly one family look for that scoring occasion using `register_look` in `research/model_continuous/look_ledger.py`. Example below uses round `1600`; replace it with the actual unique round. This example is documentation only and was not executed in preparation. Recheck counts and coordinate with other workers immediately before registration: the library's capacity check and append are not one atomic reservation. The registration is an exposure record, not a result.

   ```sh
   python3 -c "from research.model_continuous.look_ledger import check_planned_looks, register_look; check_planned_looks({'fwd_dec3_altcoef': 1}); register_look('fwd_dec3_altcoef', '1600', 'frozen_family_look', None, None, None)"
   ```

   For quant, replace both `fwd_dec3_altcoef` occurrences with `fwd_dec3_quant`. Do not register seven or eight separate rows: there is one family look and a seven- or eight-test Holm correction.
4. Run `python3 research/codex_manager/forward_prereg_dec3/score_forward.py altcoef --round 1600` or the corresponding `quant` command with the registered round ID. The script refuses access to individual outcomes before noon, before a qualifying count, or without the latest matching unscored registration. Save its stdout in that round's own new report artifact. Do not rerun for a different decision rule or window under the same look.
5. Report missing data and both YES/NO descriptive breakdowns. Inference uses paired Brier/log-loss and fee-inclusive all-decision ROI and +1c stress, game-cluster sandwich standard errors with normal approximation, Holm-adjusted p values and inverted Holm intervals over all eight/seven prespecified tests (unavailable tests count p=1). Small numbers of independent games may make the normal approximation unreliable; zero cluster variance is unavailable. Fee is exactly `0.07*ask*(1-ask)`; ROI divides total profit by total ask plus fee. The ROI assumes a paper fill at every recorded ask and is not realized execution. Do not promote without the frozen GO conditions and valid interpretations.

## Known limitations to carry into the report

- Family A fitted **only A2**; A1, A3, A4 lack timestamp-certified inputs and fitted betas. A2's game-line training transfer to player rungs is unvalidated. Captures require the frozen beta hash, consistent calculated probability and feature/quote timestamps. No refits.
- Family B logger certified inputs only for B2 and B3. B1 has no certified calibrated model timestamp; B4 has no frozen combo formation; B5 has no frozen two-hour match tolerance; B6 lacks certified mean and strike/side semantics. Never invent those inputs. The family prereg also did not define an ROI selection rule, so quant `GO` is always unresolved; all-decision ROI is descriptive, not evidence of a valid strategy.
- The quant logger records repeated quote snapshots without a frozen deduplication rule. This tool selects the earliest valid captured ticker/side to prevent repeat-counting; that operational interpretation was not explicitly fixed in the governing spec, so disclose it and treat any inference as conditional, not promotion-ready. Do not explore alternative choices on the same outcomes.
- Captures cover recorder observations, not the complete market universe. Settlement cache may be incomplete; zero counts do not prove a slate was empty. No-fill assumption and missing/void counts should be reported. The scorer never fetches or invents settlements.
- The preparation at 9:30 AM PT Dec 4 used synthetic tests only. No outcome data were opened and no look was registered.

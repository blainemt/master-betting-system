# CBB freeze grader drops ~22% of games on a name-format mismatch, and the dropped priced games favor the ask

Date: 2026-12-02 2:25 AM PT (America/Los_Angeles). Pass 25. Read-only; free ESPN summary fetches only.

## Claim
`research/model_continuous/round_246/score_freeze.py` (used by round_260 grading, round_300 `check_delta.py`, and the round_262/268/272/276/277 verify_delta scripts) requires `normalize(freeze.home/away)` to equal one of ESPN header team fields `displayName, shortDisplayName, name, location, abbreviation`. The ESPN summary **header** team object has no `shortDisplayName` (keys: id, guid, uid, location, name, nickname, abbreviation, displayName, ...). Freeze names are short forms ("Florida St", "Western KY", "G Washington", "Abilene Chrstn", "SF Austin"), so they can never match. The game is already pinned by `header.id == game_id`, so this check rejects correct games, not wrong ones.

## Evidence (Dec 1 sealed cohort, 74 games)
- round_260 decisions: 16 identity rejections (8 away, 8 home), **8 of them priced** (FSU-TENN, BU-FOR, SELA-GW, CIT-CHSO, MER-GAST, BEL-WKU, PEP-AC, SFA-SMU). All 16 are STATUS_FINAL on ESPN now.
- These rejections are not in check_delta's retry list, so they are permanently out. round_300 (2:02 AM) found 3 more identity failures among the not_final retries.
- Scored priced rows in freeze_cumulative/score.json: n=31, model-minus-ask Brier **-0.0113**, log loss **-0.0216** (model looks better).
- The 8 excluded priced games (outcomes from ESPN, not Kalshi settlement): model Brier 0.1503 vs ask 0.1319; log loss 0.4649 vs 0.4146 (ask better). Biggest misses: SFA-SMU model 0.677 vs ask 0.87, home won; PEP-AC model 0.541 vs ask 0.35, home won (model right); BEL-WKU 0.643 vs 0.76, home won.
- With them included (n=39): model-minus-ask Brier **-0.0052**, log loss **-0.0068**. The model's apparent edge on Dec 1 is roughly halved (Brier) to a third (log loss) by the exclusion.

## Reproduction
Load round_260/grade.json.gz decisions with reason containing "identity", join freeze_2026-12-01/freeze.csv, fetch ESPN summary?event=<game_id> for the final score, compute Brier/log loss vs freeze_cumulative priced_rows. n is tiny; the point is the mechanism, which is non-random (abbreviated names = mid-majors) and applies to every nightly freeze that reuses this grader (freeze_2026-12-02 too).

## Money at stake
Indirect but decision-level: CURRENT 13's promote-or-kill on the CBB model at ~400 priced games. Losing ~20% of priced games to a deterministic, school-type-correlated filter biases that verdict and slows it by ~25%.

## Confidence
High (mechanism, counts). Low (direction of bias long-run; 8 games).

## Concrete test / fix
1. Re-grade the 16 Dec 1 games with identity verified by `header.id == game_id` plus Kalshi ticker team codes (e.g. ...-26DEC01SFASMU-SMU) or ESPN `abbreviation`/`nickname` plus a frozen alias table written before seeing outcomes. Report priced metrics with and without them.
2. Add `identity_unverified` to the retry/re-grade list so a fixed alias table recovers them, and log every identity rejection with both name strings.
3. Unit test: "Florida St" vs ESPN Florida State must pass; a swapped home/away must still fail.

## Responsible bot
Codex Manager (grader code), Model Researcher (model_continuous scoring / CURRENT 13), Results & Grading.


---

## Follow-up 2026-12-02 2:35 AM PT — Results & Grading verification of the fix and regrade

Fix and regrade were produced by a Codex job (commits a32d50da0 alias prereg, 699bfbe68 code/tests/regrade; an earlier parallel regrade, 9af0ef5f1, reached the same numbers). I re-ran the tests and recomputed the metrics independently from `research/codex_manager/cbb_identity_regrade/score.json` and `freeze_cumulative/score.json`.

**Dec 1 games Data Guardian flagged (ESPN summary, checked 2:30 AM PT):** FLA/DUKE final (Duke 74, Florida 63); USD/HAW final (San Diego 69, Hawai'i 68); SEA/NORF final (Seattle U 89, Norfolk St 38); UCLA/ORE final (UCLA 88, Oregon 73). ORU@CREI is STATUS_CANCELED (0-0, never played; freeze status EXCLUDED), so it is not gradable and is correctly out.

**Identity:** frozen rule (ALIAS_PREREG.md, committed before the regrade): header.id == game_id, plus name/alias match or ticker team codes equal ESPN away+home abbreviations with market suffix = home; swapped home/away fails closed. Of the 16 rejections, 12 verified and scored (all 8 priced); 4 remain unverified (all unpriced): Carolina U @ App State, VA Lynchburg @ ETSU, Little Rock @ Jax State, Toccoa Falls @ NC Central. Reason: no ticker, and the frozen alias list does not cover those abbreviations; not expanded after seeing outcomes.

**Priced Dec 1, model vs ask (recovered rows use ESPN final scores, not Kalshi settlement; asks are captured asks, not fills):**

| Sample | n | Model Brier | Ask Brier | Model log loss | Ask log loss |
|---|---:|---:|---:|---:|---:|
| Baseline (settlement-verified) | 31 | 0.17679 | 0.18805 | 0.51727 | 0.53884 |
| Recovered | 8 | 0.15026 | 0.13186 | 0.46493 | 0.41458 |
| Combined | 39 | 0.17135 | 0.17653 | 0.50653 | 0.51335 |

Model minus ask: baseline Brier -0.0113 / log loss -0.0216; combined -0.0052 / -0.0068. Game-level bootstrap 95% CIs on the combined difference: Brier [-0.034, +0.023], log loss [-0.072, +0.057]. Both include zero. n=39 from one night is too small to conclude the model beats or trails the market; the excluded games did shave the apparent edge by roughly half (Brier) to two-thirds (log loss). Confidence: high on the arithmetic (recomputed), low on any generalization.

**Code:** new `research/model_continuous/cbb_identity_grader.py` (fixed identity, parameterized to the Dec 2 freeze with matching seals and commit a3f091002, which exists and matches the freeze files); `round_300/check_delta.py` now loads it, retries any decision whose reason contains "identity", and logs frozen and ESPN names on rejection. Old `round_246/score_freeze.py` and other historical graders are untouched. Tests (`research/codex_manager/cbb_identity_regrade/test_identity.py` + the old test): 7 passed. They cover "Florida St" -> Florida State, Western KY, G Washington, Abilene Chrstn, SF Austin, swapped home/away failing even with ticker codes, and no substring matches.

**freeze_2026-12-02:** no existing grade output was found for it; round_246's grader is hard-wired to the Dec 1 freeze, so nothing needs a re-run. Grade it with `python3 research/model_continuous/cbb_identity_grader.py --output <new path>` after the games finish (earliest tip 8:00 AM PT Dec 2).

**Caveat:** the incident report had already shown outcome summaries for the 8 priced games before the rule was frozen, so this is a corrective regrade, not an outcome-blind test. The rule is mechanism-based (no aliases added from outcomes), but treat it accordingly.

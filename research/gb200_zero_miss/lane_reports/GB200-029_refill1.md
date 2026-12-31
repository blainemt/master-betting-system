# GB200-029-refill1 — NFL E_live_state refill pass 1: new live-state variants + red-team of prior 97%+ claims

**Lane:** GB200-029 (`E_live_state`, **NFL only**, never pooled with other sports) · **Refill pass 1** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

This is a new versioned report (`GB200-029_refill1.md`); the existing `GB200-029.md` and all other lane reports were read only and are unchanged. Work dir: `research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/` (script + compact result JSONs + variant ledger).

## Summary

- **Refill scope:** new NFL live-state variants not tested in the prior 1,084-variant grid (`GB200-029.md`): **1,541 new parameterizations / 1,516 non-empty variants** across 7 new families — margin bands (upper-bounded margin) 429, early-clock (`clock >= T`) 171, lead dynamics (lead age, shrink from peak, trailing-team recent scoring) 686, exact-margin cells 124, context (leader home/away, total points) 72, ESPN live win-probability filter 24, negative controls 10; 25 empty cells skipped. **0 name collisions** with the prior grid. 0 price variants.
- **Discovery universe:** 3,499 deduplicated NFL snapshots / 32 games / 9 ET dates (2026-12-10..2026-12-27), of which 2,860 non-tied leader states. ET slate date converted from `start_utc` via America/New_York (0 mismatches vs the supplied date field).
- **Holdout universe (not used to choose/tune anything, scored once):** 106 deduplicated states / **1 NFL game** (2026-12-28: DET 17-10 NYG, event `401873155`) / 1 ET date; 74 non-tied leader states. The 2026-12-29 capture has **0 NFL rows** (no new NFL holdout game).
- **Corrected multiple testing:** conservative p = max(exact binomial on states, exact binomial on game-entry first states, one-sided date-cluster z using null variance p0(1-p0)/G); BH q=0.10 and Bonferroni alpha=0.10/1516 across the 1,516 new variants: **0 pass H97** (leader-win <=0.97), **0 pass H80** (leader-win <=0.80), **0 Bonferroni**. Min corrected p097 = **0.413** (`ALL|leader_wp>=0.98`, 29/29 games, 0.97^29); min p080 = **0.093**.
- **New near-lock discovery candidates:** 100 variants meet the pre-registered point-estimate/fold gates (state hit >=0.97, game-entry hit >=0.97, n>=50, games>=8, dates>=5, fold gates). **21 representative rules were frozen before holdout scoring:** e.g. ESPN live `leader_wp>=0.98` (504 states / 29 games / 1.000 at both state and game level, 3 scopes), `Q4 margin>=7 & clock<=120s & lead held>=60s` (97 / 20g / 1.000), `H2 margin>=10 & reg_clock<=1200s & at peak (fall_eq0)` (434 / 19g / 1.000), `Q4 margin>=11 & period_clock>=300s` (early-clock, 263 / 16g / 1.000), `H2 margin_band[11,17] & reg_clock<=1200s` (271 / 15g / 1.000). All folds F1/F2/F3 are 1.000; game counts are 12-29, so the 95% game-level lower bound is capped (~0.78-0.90), not proof of 97%.
- **80-95% band (Blaine priority):** under the corrected conservative test **0 band rules pass the pre-registered BH q080<=0.10 gate** (with <=32 games, even 32/32 games at 0.80 gives game-level p=0.00079, above the BH threshold for 1,516 tests). Top discovery band cells are descriptive only and **were not frozen/scored on holdout**: `ALL|leader_wp>=0.80` n=1642 hit 0.8983 (31g, game_hit 0.806); `H2 margin>=1 & reg_clock<=1200s & held>=60s` n=1158 hit 0.8014 (30g, 0.767); `H2|leader_wp>=0.80` n=1131 hit 0.9160 (30g, 0.800); `H2 margin>=3 & held>=60s` n=1037 hit 0.8332 (30g, 0.800).
- **Holdout verdicts (31 frozen rules: 21 near97 + 10 negative controls):** **0 CONFIRMED, 0 NOT CONFIRMED, 31 INCONCLUSIVE.** Holdout has 1 game (bar is >=5); matching states in that game were 0-11 per rule and all won (DET led throughout). The 10 negative controls (early-quarter leads) also matched 0-12 states (all won; INCONCLUSIVE, never confirmable). **No new rule is confirmed on holdout.**
- **Red-team of prior `GB200-029.md` (major correction):** prior reported **96 BH pass H97 / 23 Bonferroni** and **599 BH pass H80 / 367 Bonferroni** across 1,084 variants. Re-testing the exact same 1,084 masks with the corrected conservative p gives **0/1,084 BH pass for both H97 and H80, and 0 Bonferroni**. Cause: prior `cluster_p_mean` took residual variance around the observed mean; for all-win variants the residual variance is 0, so it returned **p=0** for both game and date clusters (461 of 478 all-win variants had prior `p_game97==0.0`). Example: top prior rule `Q4_OT|margin>=10|period_clock<=300` (187 states / 19 games / 5 dates, 100%) had prior p097=0.0034 q=0.051; corrected conservative p = **0.497** (game-level 0.97^19, date cluster; q=1.0). The 97%+ points remain 100% across leave-one-game-out (LOO min state hit 1.0), but they are **underpowered, not BH-certified**: 19/19 games gives one-sided 95% lower bound 0.854; even 32/32 gives 0.911; **~99 games with 0 losses** are needed for a 95% lower bound of 0.97. Prior band point estimates also survive LOO (min game hit 0.83-0.91) but their BH certification was inflated by the same bug.
- **Live price coverage (real Kalshi quotes only): unchanged.** `data/snapshots.db` `kalshi_ladder_snapshot` contains **no KXNFLGAME moneyline series** (NFL series: PASSYDS, REC, RECYDS, RSHYDS, SPREAD, TOTAL); `kalshi_offer_capture` also has no KXNFLGAME. Post-start NFL game-line rows exist for only one event, `401873145` (CIN@IND, Dec 26): 27 KXNFLSPREAD + 19 KXNFLTOTAL = **46 rows**, one batch ~4.1 min after kickoff at 0-0 tied; **0 leader-side matched quotes**; holdout event `401873155` has **0 post-start rows**. **No live-price comparison is possible; no price edge/ROI claim is made.** No synthetic/fair `translated_main_fair` rows used; no maker-fill claim.
- **Measured progress toward the 80%+ target:** NFL live states identify the "right side" at 100% in discovery in tight late large-lead cells (`margin>=10` last 5 min, `margin>=7` last 2 min) and via ESPN live WP>=0.98 (29 games), consistent across all 3 folds; however 32 discovery games cannot establish a 97% floor, and the single-game holdout cannot confirm any rule. Band 80-95% cells are 80-92% in discovery but not BH-certified. There are no live NFL moneyline quotes in the recorders to test whether the market already prices these states.

## Data and method

- **Sport:** NFL only. No databases modified. Only derived extracts; read-only (`file:data/snapshots.db?mode=ro`) aggregate queries for quote coverage.
- **States:** discovery = NFL rows in `inputs/live_states_preholdout.jsonl` with `status=in`, not final, `period>=1`, non-null scores and `sec_remaining`, ET slate date <= 2026-12-27; holdout = same filter on `research/live_game/capture/2026-12-28..29.jsonl`, ET date >= 2026-12-28. Dedupe key = (event_id, period, sec_remaining, home_score, away_score), earliest kept. Tied states excluded from all variants.
- **Time axis (same as prior):** `period_clock` = seconds left in current quarter (`sec_remaining - 900*(4-period)` for Q1-Q4; OT clock in OT); `reg_clock` = `sec_remaining` for period<=4, 0 in OT; `rem_half` = `sec_remaining - 1800` for period<=2.
- **New derived features:** `lead_fallen` = running game peak |margin| minus current |margin| (0 = at peak); `lead_age_s` = wall-clock seconds since the current leader side first went ahead continuously (ties/lead change reset); `recent_delta_180/300` = change in the leading side's margin over the last 180/300 s (negative = trailing team scored/reduced lead); `total` = combined score; `leader_wp` = ESPN live win probability of the leading side (from `espn_wp_home`; available on 2,855/2,860 discovery non-tied states and 74/74 holdout states).
- **Outcome/hit:** leader at the state wins the final (incl. OT). Game-level hit = first qualifying state per game (entry). Folds: F1 ET <=2026-12-14 (3 dates), F2 2026-12-15..2026-12-26 (5 dates), F3 2026-12-27 (1 date).
- **Multiple testing:** every non-empty variant logged (`results/refill1_variant_ledger.jsonl`). For each variant: p = max(exact binomial on states, exact binomial on game-entry first states, one-sided date-cluster z-test with null variance p0(1-p0)/G) for H0 hit<=0.97 and H0 hit<=0.80; BH q=0.10 over the 1,516-variant family; Bonferroni alpha=0.10/1516.
- **Freeze (pre-registered, written before holdout scoring):** near97 = discovery hit>=0.97 AND game-entry hit>=0.97 AND n>=50 AND games>=8 AND dates>=5 AND all folds (n>=10 hit>=0.95; games>=5 game_hit>=0.90); band80 = 0.80<=hit<0.95 AND n>=50 AND games>=8 AND dates>=5 AND BH q080<=0.10 AND fold gates (n>=10 hit>=0.80; games>=5 game_hit>=0.70). Representative rules per family/gate capped at 24 near + 20 band; all negative controls frozen for diagnostics.
- **Verdict rule (pre-registered):** holdout games>=5: CONFIRMED if target state+game bar clears, else NOT CONFIRMED; holdout games 1-4: INCONCLUSIVE unless clear failure (near97 game_hit<0.90 / band80 game_hit<0.70 -> NOT CONFIRMED); 0 matching states: INCONCLUSIVE; negative controls never CONFIRMED.

## Candidate filter table — frozen new rules scored once on holdout (NFL only)

Columns: Sport | Rule | Discovery n / hit / price | Fold stability (F1 / F2 / F3 game-entry hit, games) | Holdout n / hit / price | Verdict.

| Sport | Rule | Discovery n / hit / price | Fold stability (F1 / F2 / F3) | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NFL | `ALL\|leader_wp>=0.98` | 504 / 1.0000 / no live quote | 1.0 (13g) / 1.0 (7g) / 1.0 (9g) | 4 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|leader_wp>=0.98` | 498 / 1.0000 / no live quote | 1.0 (13g) / 1.0 (7g) / 1.0 (9g) | 4 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|leader_wp>=0.98` | 403 / 1.0000 / no live quote | 1.0 (13g) / 1.0 (7g) / 1.0 (9g) | 4 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|held_ge60` | 97 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|held_ge120` | 97 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|held_ge300` | 97 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|held_ge60` | 97 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|held_ge120` | 97 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|held_ge300` | 97 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|no_trail_180` | 88 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|no_trail_180` | 88 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|no_trail_300` | 79 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|no_trail_300` | 79 / 1.0000 / no live quote | 1.0 (9g) / 1.0 (5g) / 1.0 (6g) | 11 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=10\|reg_clock<=1200\|fall_le3` | 513 / 1.0000 / no live quote | 1.0 (8g) / 1.0 (4g) / 1.0 (7g) | 8 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin>=10\|reg_clock<=1200\|fall_eq0` | 434 / 1.0000 / no live quote | 1.0 (8g) / 1.0 (4g) / 1.0 (7g) | 8 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=10\|period_clock<=600\|fall_le3` | 245 / 1.0000 / no live quote | 1.0 (7g) / 1.0 (4g) / 1.0 (7g) | 0 / n/a / no live quote | **INCONCLUSIVE** (0 matching states) |
| NFL | `Q4\|margin>=10\|period_clock<=600\|fall_eq0` | 207 / 1.0000 / no live quote | 1.0 (7g) / 1.0 (4g) / 1.0 (6g) | 0 / n/a / no live quote | **INCONCLUSIVE** (0 matching states) |
| NFL | `Q4\|margin>=11\|period_clock>=300` | 263 / 1.0000 / no live quote | 1.0 (7g) / 1.0 (3g) / 1.0 (6g) | 1 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4_OT\|margin>=11\|period_clock>=300` | 263 / 1.0000 / no live quote | 1.0 (7g) / 1.0 (3g) / 1.0 (6g) | 1 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `H2\|margin_band[11,17]\|reg_clock<=1200` | 271 / 1.0000 / no live quote | 1.0 (6g) / 1.0 (3g) / 1.0 (6g) | 8 / 1.0000 / no live quote | **INCONCLUSIVE** (1 holdout game) |
| NFL | `Q4\|margin>=3\|period_clock<=180\|leader_away` | 84 / 1.0000 / no live quote | 1.0 (5g) / 1.0 (4g) / 1.0 (3g) | 0 / n/a / no live quote | **INCONCLUSIVE** (0 matching states) |

All 21 frozen near-lock rules are INCONCLUSIVE on the single holdout game; 0 CONFIRMED, 0 NOT CONFIRMED. **Negative controls (10 frozen, diagnostic):** early-quarter leads (`Q1/Q2 margin>=7/10/14 & period_clock>=300/600`) discovery hit 0.843-0.917 on the larger cells (e.g. `Q1|margin>=7|period_clock>=300` n=102 hit 0.843, 14g; `Q2|margin>=7|period_clock>=300` n=246 hit 0.866, 20g; `Q2|margin>=10|period_clock>=300` n=108 hit 0.917, 13g) and 1.0 only on n<=44 tiny cells, consistent with not being near-locks; holdout matched 0-12 states, all won -> INCONCLUSIVE (negative controls are never confirmable).

**Discovery-only 80-95% band context (NOT frozen; not scored on holdout; 0 BH-certified band rules at 32 discovery games):**

| Sport | Rule | Discovery n / hit / price | Discovery games / game_hit | BH q080 | Holdout |
|---|---|---|---|---|---|
| NFL | `ALL\|leader_wp>=0.80` | 1642 / 0.8983 / no live quote | 31 / 0.8065 | 1.0 | not scored (not frozen) |
| NFL | `ALL\|leader_wp>=0.85` | 1383 / 0.9393 / no live quote | 31 / 0.8387 | 1.0 | not scored (not frozen) |
| NFL | `H2\|leader_wp>=0.80` | 1131 / 0.9160 / no live quote | 30 / 0.8000 | 1.0 | not scored (not frozen) |
| NFL | `H2\|margin>=1\|reg_clock<=1200\|held_ge60` | 1158 / 0.8014 / no live quote | 30 / 0.7667 | 1.0 | not scored (not frozen) |
| NFL | `H2\|margin>=1\|reg_clock<=1200\|held_ge300` | 1132 / 0.8083 / no live quote | 30 / 0.8000 | 1.0 | not scored (not frozen) |
| NFL | `H2\|margin>=3\|reg_clock<=1200\|held_ge60` | 1037 / 0.8332 / no live quote | 30 / 0.8000 | 1.0 | not scored (not frozen) |

## Red-team of prior GB200-029 claims (1,084-variant grid)

| Check | Prior claim | Corrected | Cause / note |
|---|---|---|---|
| BH q<=0.10 pass, H0 hit<=0.97 | 96 / 1084 | **0 / 1084** | Prior cluster test returned p=0 for all-win variants (residual variance 0); 461/478 all-win variants had prior `p_game97==0` |
| Bonferroni pass, H0 hit<=0.97 | 23 / 1084 | **0 / 1084** | Same; corrected min p097 = 0.496 (game-level binomial on 23 games) |
| BH q<=0.10 pass, H0 hit<=0.80 | 599 / 1084 | **0 / 1084** | Corrected min p080 = 0.132; BH threshold 0.10/1084 |
| Bonferroni pass, H0 hit<=0.80 | 367 / 1084 | **0 / 1084** | Same |
| Top prior rule `Q4_OT\|margin>=10\|period_clock<=300` (187 states / 19 games / 5 dates, hit 1.000) | p097=0.0034, q=0.051 (pass) | p097=0.497, q=1.0 (fail) | Game-level exact 0.97^19; date-cluster null-variance z; LOO min state hit 1.000, 95% game LB 0.854 |
| Prior frozen band rules LOO (14 rules) | fold-stable | LOO min state 0.888-0.942, min game 0.833-0.913 | Point estimates stable to dropping one game; significance inflated by same bug |

- **Power math:** with 0 losses, the one-sided 95% Clopper-Pearson lower bound reaches 0.97 only at **n>=99 games** (0.05^(1/n)>=0.97); 19 games gives 0.854, 32 games gives 0.911. The current 32-game discovery panel cannot statistically certify a 97% floor even at 100% observed hit.
- **ESPN live WP comparison (descriptive):** `leader_wp>=0.98` hit 1.000 over 29 games (504 states); prior 97% rule states mean ESPN leader WP ~0.990. This is a live model probability, not a market price.

## Live price coverage and comparison

- `kalshi_ladder_snapshot` (read-only): KXNFL series present are PASSYDS, REC, RECYDS, RSHYDS, SPREAD, TOTAL; **no KXNFLGAME moneyline rows** anywhere. `kalshi_offer_capture` also has no KXNFLGAME.
- Post-start NFL game-line rows for the 33 panel events: only event `401873145` (CIN@IND, Dec 26, kickoff 21:30Z): 27 KXNFLSPREAD rungs at 21:34:11Z + 19 KXNFLTOTAL rungs at 21:34:13Z = **46 rows**, matched state 0-0 tied; **0 leader-side matched quotes**, **0 holdout live quotes** (event `401873155` has 0 rows with fetched_at > start_utc; its 10,386 ladder rows are pregame).
- Therefore price columns are `no live quote`; **0 price variants tested or claimed**; no synthetic-ask ROI, no maker-fill simulation, no EDGE/ROI claim.

## Variant count and ledgers

- **New variants: 1,541 parameterizations, 1,516 non-empty tested, 25 empty skipped, 0 price variants.** By family (non-empty): margin_band 429, early_clock 171, lead_dynamics 686, exact_margin 124, context 72, espn_wp 24, negctrl 10. BH/Bonferroni: 0 pass H97, 0 pass H80.
- Discovery eligibility: 100 near97 (point-estimate/fold gates), 0 band80 (BH gate); frozen: 21 near97 + 10 negative controls = 31, scored once on holdout.
- Files: `research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/gb200_029_refill1.py`; `results/refill1_scan_summary.json`, `results/refill1_frozen_rules.json`, `results/refill1_holdout_results.json`, `results/refill1_redteam.json`, `results/refill1_variant_ledger.jsonl`; one summary record appended to `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.

## Guardrails

- Read-only on all inputs and databases (`file:data/snapshots.db?mode=ro`); no writes/vacuums; no recorder/watchdog/port/model/process touch; no git commit/push; no secrets read or printed.
- No `fs_parlay_legs.parquet` synthetic-ask rows used (no ROI/EDGE claim); no maker-priced claim; real Kalshi asks only in the quote-coverage check.
- ET slate-date joins throughout (`start_utc` -> America/New_York, 0 mismatches); no raw UTC `[:10]` slicing; holdout (1 game) reported separately and never used for tuning; full 9-date discovery panel (3,499 states / 32 games).
- Disk hygiene: no raw prediction CSV/parquet dumps were created; only compact eval JSONs, ledger JSONL, script, and this report remain in the refill work dir.

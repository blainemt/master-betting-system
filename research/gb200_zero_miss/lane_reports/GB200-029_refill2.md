# GB200-029-refill2 — NFL E_live_state refill pass 2: new causal variants + multi-season PBP validation + red-team

**Lane:** GB200-029 (`E_live_state`, **NFL only**, never pooled with other sports) · **Refill pass 2** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

This is a new versioned report (`GB200-029_refill2.md`). Existing `GB200-029.md`, `GB200-029_refill1.md` and all other lane reports were read only and are unchanged (git-checked untracked/new path). Work dir: `research/freebuff_runs/gb200_029_refill2_nfl_e_live_state_work/` (script, compact result JSONs, variant ledger).

## Summary

- **Refill scope (new variants only):** **1,315 non-empty new variants / 1,321 parameterizations** in 9 families (causal confirmation 598, safety margin 90, required rate 21, trailing-team drought / recent lead growth 240, lead history 200, WP×margin combos 90, score context 40, Q4 clock windows 30, negative controls 6); 2 name collisions with prior ledgers skipped, 4 empty cells skipped. **0 price variants.**
- **Discovery universe:** 2,860 non-tied NFL states / 32 games / 9 ET dates (2026-12-10..2026-12-27) from `inputs/live_states_preholdout.jsonl`; ET dates converted from `start_utc` via America/New_York (0 mismatches).
- **Holdout universe (untouched for tuning, scored once):** 74 non-tied states / **1 NFL game** (2026-12-28: DET 17-10 NYG, event `401873155`). The 2026-12-29 and 2026-12-30 captures contain **0 NFL rows**; holdout remains 1 game.
- **NEW independent historical validation (nflfastR play-by-play):** 2025 full season (272 REG + 13 POST) + 2026 games ET date <= 2026-12-09 (192) = **476 decisive NFL games, 60,649 deduplicated states, 106 dates** (2 ties excluded). Segments: 2025_REG 271g, 2026_PRE 192g, 2025_POST 13g. 2026-12-10..27 PBP rows were excluded from validation and used only for a pipeline QA check (45 games / 7,048 states; directionally matches the live panel).
- **Multiple testing (new family):** conservative p = max(exact binomial on states, exact binomial on game-entry first states, one-sided date-cluster z with null variance p0(1-p0)/G). **BH q=0.10: 0/1,315 pass H97 and 0/1,315 pass H80; Bonferroni: 0 and 0.** Min corrected p097 = 0.496, min p080 = 0.132 (32 discovery games cannot certify 97% or 80% at this multiplicity). **258** variants pass point/fold near97 gates (no BH requirement), **0** pass BH-gated band80.
- **Frozen before holdout/PBP scoring:** 23 near97 rules + 6 negative controls = 29 rules. **Holdout verdicts: 0 CONFIRMED, 0 NOT CONFIRMED, 29 INCONCLUSIVE** (1 holdout game; 16 rules matched 0 states, 13 matched 1-11 states, all won). No rule can clear the >=5-game confirmation bar in this holdout.
- **PBP replication of new frozen rules:** **8/23 near97 replicate** (games>=20, state+game hit >=0.97, every segment >=0.97); **15/23 fail**. Best replicated new rules: `H2|leader_wp>=0.98|margin>=3|reg_clock<=900` (discovery 401 states/23g, 1.000; PBP 6,301 states/436g, state 0.9965, game 0.9908, 4 loss games) and `Q4|leader_wp>=0.98|margin>=3|period_clock<=600` (412g, state 0.9961, game 0.9927, 3 loss games). Best new non-WP state rule: `Q4/OT|margin>=7|clock<=120|conf_prev1` (307-310g, state 0.993, game 0.987, 4 loss games), essentially the same as the prior `held_ge60` rule (no material gain). Safety margin (`margin-0.75*rem_min>=6`), drought>=600, held>=600 and grew300>=3 all **fail** PBP (game-level 0.929-0.960 or 0.860).
- **Red-team of prior claims (major correction):** the prior 97%+ discovery claims are **not zero-miss over 2 seasons**. `Q4_OT/Q4/H2|margin>=10|clock<=300` (discovery 19g, 1.000) -> PBP 283g, state 98.92%, game-entry **97.17%**, **8 loss games**, 2025_REG 96.95% (fails PBP segment bar; NOT CONFIRMED). `Q4_OT|margin>=8|clock<=240` -> 305g, game 97.70%, 7 losses (2026_PRE 96.88%, fails). `H2|margin>=11|reg_clock<=1200` -> 307g, state 96.19%, game 92.18%, 24 losses (clearly fails). `H2|margin_band[11,17]|clock<=1200` -> 255g, game 90.59% (fails). `Q4|margin>=11|clock>=300` -> 257g, game 93.00% (fails). `H2|margin>=10|<=1200|fall_eq0` -> 323g, game 90.71% (fails). Prior rules that replicate: `ALL/Q4|leader_wp>=0.98` (470/448g, state 0.9965, game 0.989/0.991, 4-5 losses; PBP uses nflfastR WP as proxy), `Q4|margin>=7|<=120s|held>=60/120/300` (290-306g, state 0.993, game 0.987-0.993, 2-5 losses), `no_trail_180/300` (272-292g, game 0.982-0.990) and extra mask `Q4_OT|margin>=9|<=240` (284g, state 0.9941, game 0.9894, 3 losses; passes PBP while margin>=8 fails a segment).
- **Red-team design trap caught and removed:** forward-looking confirmation gates (next snapshot / hold 120 s) were look-ahead: with clock<=120 s, "lead holds for 120 s" checks the final winner itself (would show 100% over 422 PBP games). The first exploratory run was discarded; the final ledger has **causal** confirmation only (prior ~30-60 s snapshot, recent 60/120 s margin trend). The shared ledger carries a supersede note.
- **Live price coverage (real Kalshi quotes only): unchanged.** Read-only check of `data/snapshots.db` `kalshi_ladder_snapshot` (max fetched 2026-12-30T22:53Z) finds **0 rows of KXNFLGAME** (any column), and no live NFL moneyline quote files exist. **0 price variants tested, 0 leader-side matched quotes, no price edge/ROI claim.**
- **Timeout diagnostic (PBP only, NOT a deployable rule):** within Q4/OT margin>=10 & clock<=300 s, trailing team with **0 timeouts** won 1.000 of 1,062 states / 113 games; 1 timeout 0.9774, 2 timeouts 0.9831, 3 timeouts 0.9888. Live capture has no timeout field, so this cannot be deployed today; recommend adding timeouts to the live capture.
- **Plain progress toward the 80%+ ladder target:** over two independent seasons, late large-lead states are ~98.7-99.3% at game level (not 100%; 2-8 losses per ~300 games), and the prior 100% discovery cells were optimistic samples. 80-95% discovery band cells measure ~92-96% state / ~91-93% game in PBP (higher than discovery); no new BH-certified band rule and no live NFL moneyline price exists to test market edge.

## Data and method

- **Sport:** NFL only. No databases modified. Derived extracts + historical nflfastR PBP parquet read only; `file:data/snapshots.db?mode=ro` aggregate query only for quote coverage.
- **Live states:** same construction as refill 1. Discovery = NFL rows in `inputs/live_states_preholdout.jsonl` with `status=in`, not final, `period>=1`, non-null scores/`sec_remaining`, ET date <= 2026-12-27; holdout = same on `research/live_game/capture/2026-12-28..30.jsonl` (ET date >= 2026-12-28). Dedupe key = `(event_id, period, sec_remaining, home_score, away_score)` earliest kept. Tied states excluded. `period_clock` = seconds left in current quarter; `reg_clock` = `sec_remaining` for Q1-Q4, 0 in OT; `rem_half` = `sec_remaining-1800` in H1.
- **PBP validation panel:** `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet` (2025 REG+POST) and `research/freebuff_runs/00_FBQ-UNIFIED_UPTIME_AND_EFFICI_work/nfl_pbp_2026.parquet` filtered to `game_date <= 2026-12-09`. State = score before each play (`total_home_score`, `total_away_score`), `qtr`, `game_seconds_remaining`; dedupe key as live (first kept); decisive games only; outcome = leader wins final (incl OT); tie games excluded. `leader_wp` proxy = nflfastR `home_wp` (not ESPN WP; flagged for WP rules). Game-elapsed time drives lead age / drought / recent delta and 60 s confirmation; PBP is play-dense, so **game-entry first-state hit is the primary metric** (state hit is play-weighted).
- **New causal features (no look-ahead):** `conf_prev1/prev2` = a prior state >=30 s (>=60 s) earlier had the same leader with margin>=1; `recent_delta_60/120` = leader-perspective margin change over last 60/120 s; `trail_drought` = game-elapsed seconds since trailing team last scored (or since kickoff); `wire_to_wire` = other side never led; `lead_changes`; `leader_score/trailing_score`; safety = `margin - k*rem_min`; rate = `margin/rem_min`.
- **New families:** confirm (M x clock x causal gate), safety (k,S), rate, drought (drought>=120/300/600; grew300>=3/7), history (held>=600/900/1200; wire; no_changes), wp_combo (WP>=w & margin>=M & clock<=T), score_context (trail_score<= / lead_score>=), clock_window (Q4_OT margin & [Tlo,Thi]), negctrl (early leads with causal confirm + Q3 early).
- **Multiple testing:** every non-empty variant logged in `results/refill2_variant_ledger.jsonl`; conservative p as above; BH q=0.10 and Bonferroni alpha=0.10/1,315 within the refill2 family. Folds: F1 ET <=2026-12-14, F2 2026-12-15..26, F3 2026-12-27. Freeze gates same as refill 1 (near97 point/fold gates; band80 also BH). Pre-registered PBP replication bar: PBP games>=20, state hit and game-entry hit >= target bar (0.97 / 0.80), every segment with >=5 games >= bar.
- **Verdict rule:** holdout games>=5 -> CONFIRMED if target bar clears; games 1-4 -> INCONCLUSIVE unless clear failure; 0 matching states -> INCONCLUSIVE; negative controls never confirmed. In addition, a rule that fails the independent multi-season PBP replication bar is marked **NOT CONFIRMED** (PBP red-team failure/report separately).

*Note on PBP overlap QA (2026-12-10..27 PBP vs live discovery):*

| Rule | PBP overlap n / hit / games / game hit | Live discovery n / hit / games / game hit |
|---|---|---|
| `Q4_OT\|margin>=10\|period_clock<=300` | 347 / 1.0000 / 28 / 1.0000 | 187 / 1.0000 / 19 / 1.0000 |
| `Q4_OT\|margin>=5\|period_clock<=300` | 618 / 0.8981 / 41 / 0.8537 | 293 / 0.9044 / 27 / 0.8519 |
| `Q4_OT\|margin>=7\|period_clock<=600` | 782 / 0.9066 / 36 / 0.8611 | 438 / 0.8950 / 25 / 0.8400 |

PBP overlap: 45 decisive games / 7048 states / 11 dates (1 tie excluded); live panel 32 games. Directionally consistent; PBP covers more games on these dates because live capture has partial slate coverage.

## Candidate filters — new frozen rules (NFL only)

Price = `no live quote` everywhere (0 live NFL moneyline quotes). Fold stability = discovery game-entry hit (games). Holdout price = no live quote. PBP = independent 2-season historical validation (n / games / state hit / game hit / loss games). Verdict per pre-declared rule: failed PBP bar -> NOT CONFIRMED; replicated PBP but holdout only 1 game -> INCONCLUSIVE.

| Sport | Rule | Discovery n / hit / price | Fold stability F1/F2/F3 | Holdout n / hit / price | PBP n / games / hit / game hit / losses | Verdict |
|---|---|---|---|---|---|---|
| NFL | `H2\|leader_wp>=0.98\|margin>=3\|reg_clock<=900` | 401 / 1.0000 / no live quote | F1 1.000 (10g); F2 1.000 (5g); F3 1.000 (8g) | 4 / 1.0000 / no live quote | 6301 / 436 / 0.9965 / 0.9908 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|leader_wp>=0.98\|margin>=3\|period_clock<=600` | 307 / 1.0000 / no live quote | F1 1.000 (10g); F2 1.000 (5g); F3 1.000 (8g) | 4 / 1.0000 / no live quote | 5092 / 412 / 0.9961 / 0.9927 / 3 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin-0.75*rem_min>=6` | 475 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (7g) | 5 / 1.0000 / no live quote | 9184 / 364 / 0.9811 / 0.9560 / 16 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin-0.75*rem_min>=6` | 419 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (7g) | 5 / 1.0000 / no live quote | 7961 / 357 / 0.9818 / 0.9552 / 16 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4_OT\|margin-0.75*rem_min>=6` | 419 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (7g) | 5 / 1.0000 / no live quote | 7972 / 360 / 0.9818 / 0.9556 / 16 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=8\|period_clock<=300\|held>=600` | 214 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a / no live quote | 4094 / 299 / 0.9834 / 0.9599 / 12 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=8\|reg_clock<=300\|held>=600` | 214 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a / no live quote | 4094 / 299 / 0.9834 / 0.9599 / 12 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|conf_prev1` | 97 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 / no live quote | 2051 / 307 / 0.9927 / 0.9870 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4_OT\|margin>=7\|period_clock<=120\|conf_prev1` | 97 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 / no live quote | 2071 / 310 / 0.9928 / 0.9871 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|conf_prev1` | 97 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 / no live quote | 2122 / 313 / 0.9887 / 0.9840 / 5 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4_OT\|margin>=7\|period_clock[0,120]` | 97 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 / no live quote | 2090 / 311 / 0.9928 / 0.9871 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=10\|reg_clock<=900\|drought>=600` | 311 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 1 / 1.0000 / no live quote | 5979 / 310 / 0.9659 / 0.9290 / 22 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=10\|period_clock<=600\|drought>=600` | 200 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a / no live quote | 4055 / 275 / 0.9850 / 0.9600 / 11 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=10\|period_clock<=300\|drought>=120` | 137 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a / no live quote | 3309 / 282 / 0.9891 / 0.9752 / 7 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=10\|reg_clock<=300\|drought>=120` | 137 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a / no live quote | 3309 / 282 / 0.9891 / 0.9752 / 7 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=8\|period_clock<=300\|held>=900` | 204 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (3g); F3 1.000 (7g) | 0 / n/a / no live quote | 3850 / 292 / 0.9823 / 0.9589 / 12 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=8\|reg_clock<=300\|held>=900` | 204 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (3g); F3 1.000 (7g) | 0 / n/a / no live quote | 3850 / 292 / 0.9823 / 0.9589 / 12 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=10\|period_clock<=300\|drought>=300` | 124 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (6g) | 0 / n/a / no live quote | 2903 / 274 / 0.9876 / 0.9745 / 7 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=10\|reg_clock<=300\|drought>=300` | 124 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (6g) | 0 / n/a / no live quote | 2903 / 274 / 0.9876 / 0.9745 / 7 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=1\|period_clock<=180\|grew300>=3` | 80 / 1.0000 / no live quote | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (6g) | 11 / 1.0000 / no live quote | 1891 / 243 / 0.8646 / 0.8601 / 37 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=1\|reg_clock<=120\|grew300>=3` | 55 / 1.0000 / no live quote | F1 1.000 (7g); F2 1.000 (4g); F3 1.000 (7g) | 10 / 1.0000 / no live quote | 1577 / 233 / 0.8732 / 0.8584 / 34 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|lead_score>=21` | 75 / 1.0000 / no live quote | F1 1.000 (9g); F2 1.000 (3g); F3 1.000 (3g) | 0 / n/a / no live quote | 1732 / 265 / 0.9960 / 0.9887 / 3 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=5\|period_clock<=120\|trail_score<=14` | 71 / 1.0000 / no live quote | F1 1.000 (4g); F2 1.000 (4g); F3 1.000 (6g) | 11 / 1.0000 / no live quote | 1249 / 193 / 0.9848 / 0.9845 / 3 | INCONCLUSIVE (holdout 1 game; PBP replicated) |

**New frozen near97 count:** 23; PBP-replicated 8; PBP-failed 15. Holdout: 1 game, 16 rules matched 0 states, 13 matched 1-11 states (all won).

### New negative controls (diagnostic only)

| Sport | Rule | Discovery n / hit | Fold stability | Holdout n / hit | PBP n / games / hit / game hit | Verdict |
|---|---|---|---|---|---|---|
| NFL | `Q1\|margin>=11\|period_clock>=300\|conf_prev1` | 5 / 1.0000 | F1 1.000 (1g); F2 n/a (0g); F3 n/a (0g) | 0 / n/a | 93 / 14 / 0.9140 / 0.9286 | INCONCLUSIVE (negative control; holdout 1 game) |
| NFL | `Q1\|margin>=8\|period_clock>=300\|conf_prev1` | 5 / 1.0000 | F1 1.000 (1g); F2 n/a (0g); F3 n/a (0g) | 0 / n/a | 201 / 31 / 0.7015 / 0.7742 | INCONCLUSIVE (negative control; holdout 1 game) |
| NFL | `Q2\|margin>=11\|period_clock>=300\|conf_prev1` | 73 / 1.0000 | F1 1.000 (4g); F2 1.000 (1g); F3 1.000 (2g) | 0 / n/a | 1659 / 128 / 0.8475 / 0.8516 | INCONCLUSIVE (negative control; holdout 1 game) |
| NFL | `Q2\|margin>=11\|period_clock>=600\|conf_prev1` | 31 / 1.0000 | F1 1.000 (4g); F2 n/a (0g); F3 1.000 (2g) | 0 / n/a | 696 / 84 / 0.8448 / 0.8214 | INCONCLUSIVE (negative control; holdout 1 game) |
| NFL | `Q2\|margin>=8\|period_clock>=300\|conf_prev1` | 139 / 0.8993 | F1 0.778 (9g); F2 0.500 (2g); F3 1.000 (4g) | 0 / n/a | 2844 / 192 / 0.7975 / 0.7917 | INCONCLUSIVE (negative control; holdout 1 game) |
| NFL | `Q2\|margin>=8\|period_clock>=600\|conf_prev1` | 59 / 0.9322 | F1 0.833 (6g); F2 n/a (0g); F3 1.000 (3g) | 0 / n/a | 1267 / 140 / 0.7901 / 0.7929 | INCONCLUSIVE (negative control; holdout 1 game) |

All 6 new negative controls show the expected weak PBP hit (0.70-0.91 state; Q2 early leads 0.79-0.85) vs discovery 0.899-1.000 on tiny cells.

## Red-team of prior GB200-029 / refill1 candidates on 2-season PBP

Prior holdout values are from the earlier frozen scoring (one holdout game, 2026-12-28; all prior holdout verdicts INCONCLUSIVE). PBP columns are new independent historical validation. Discovery folds are from prior reports. Extra masks were discovery-only in GB200-029 and were never scored on holdout.

| Sport | Rule (source) | Discovery n / hit (games / game hit) | Fold stability | Holdout n / hit (prior) | PBP n / games / state hit / game hit / losses | Verdict |
|---|---|---|---|---|---|---|
| NFL | `Q4_OT\|margin>=10\|period_clock<=300` (GB200-029 frozen) | 187 / 1.0000 (19g / 1.0000) | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a | 3703 / 283 / 0.9892 / 0.9717 / 8 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=10\|period_clock<=300` (GB200-029 frozen) | 187 / 1.0000 (19g / 1.0000) | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a | 3703 / 283 / 0.9892 / 0.9717 / 8 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=10\|reg_clock<=300` (GB200-029 frozen) | 187 / 1.0000 (19g / 1.0000) | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a | 3703 / 283 / 0.9892 / 0.9717 / 8 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `ALL\|leader_wp>=0.98` (refill1 frozen) | 504 / 1.0000 (29g / 1.0000) | F1 1.000 (13g); F2 1.000 (7g); F3 1.000 (9g) | 4 / 1.0000 | 7633 / 470 / 0.9965 / 0.9894 / 5 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|leader_wp>=0.98` (refill1 frozen) | 498 / 1.0000 (29g / 1.0000) | F1 1.000 (13g); F2 1.000 (7g); F3 1.000 (9g) | 4 / 1.0000 | 7475 / 470 / 0.9964 / 0.9894 / 5 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|leader_wp>=0.98` (refill1 frozen) | 403 / 1.0000 (29g / 1.0000) | F1 1.000 (13g); F2 1.000 (7g); F3 1.000 (9g) | 4 / 1.0000 | 6236 / 448 / 0.9965 / 0.9911 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|held_ge60` (refill1 frozen) | 97 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 2023 / 306 / 0.9926 / 0.9869 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|held_ge120` (refill1 frozen) | 97 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1975 / 298 / 0.9934 / 0.9933 / 2 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|held_ge300` (refill1 frozen) | 97 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1938 / 290 / 0.9933 / 0.9931 / 2 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|held_ge60` (refill1 frozen) | 97 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 2082 / 312 / 0.9890 / 0.9840 / 5 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|held_ge120` (refill1 frozen) | 97 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 2014 / 304 / 0.9911 / 0.9901 / 3 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|held_ge300` (refill1 frozen) | 97 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1940 / 291 / 0.9933 / 0.9931 / 2 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|no_trail_180` (refill1 frozen) | 88 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1711 / 286 / 0.9959 / 0.9895 / 3 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|no_trail_180` (refill1 frozen) | 88 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1799 / 292 / 0.9906 / 0.9863 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=7\|period_clock<=120\|no_trail_300` (refill1 frozen) | 79 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1649 / 272 / 0.9909 / 0.9853 / 4 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=120\|no_trail_300` (refill1 frozen) | 79 / 1.0000 (20g / 1.0000) | F1 1.000 (9g); F2 1.000 (5g); F3 1.000 (6g) | 11 / 1.0000 | 1737 / 278 / 0.9856 / 0.9820 / 5 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=10\|reg_clock<=1200\|fall_le3` (refill1 frozen) | 513 / 1.0000 (19g / 1.0000) | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 8 / 1.0000 | 9660 / 340 / 0.9499 / 0.9000 / 34 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin>=10\|reg_clock<=1200\|fall_eq0` (refill1 frozen) | 434 / 1.0000 (19g / 1.0000) | F1 1.000 (8g); F2 1.000 (4g); F3 1.000 (7g) | 8 / 1.0000 | 8408 / 323 / 0.9511 / 0.9071 / 30 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=10\|period_clock<=600\|fall_le3` (refill1 frozen) | 245 / 1.0000 (18g / 1.0000) | F1 1.000 (7g); F2 1.000 (4g); F3 1.000 (7g) | 0 / n/a | 4906 / 273 / 0.9759 / 0.9487 / 14 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=10\|period_clock<=600\|fall_eq0` (refill1 frozen) | 207 / 1.0000 (17g / 1.0000) | F1 1.000 (7g); F2 1.000 (4g); F3 1.000 (6g) | 0 / n/a | 4295 / 252 / 0.9772 / 0.9563 / 11 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=11\|period_clock>=300` (refill1 frozen) | 263 / 1.0000 (16g / 1.0000) | F1 1.000 (7g); F2 1.000 (3g); F3 1.000 (6g) | 1 / 1.0000 | 4829 / 257 / 0.9555 / 0.9300 / 18 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4_OT\|margin>=11\|period_clock>=300` (refill1 frozen) | 263 / 1.0000 (16g / 1.0000) | F1 1.000 (7g); F2 1.000 (3g); F3 1.000 (6g) | 1 / 1.0000 | 4829 / 257 / 0.9555 / 0.9300 / 18 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `H2\|margin_band[11,17]\|reg_clock<=1200` (refill1 frozen) | 271 / 1.0000 (15g / 1.0000) | F1 1.000 (6g); F2 1.000 (3g); F3 1.000 (6g) | 8 / 1.0000 | 5812 / 255 / 0.9410 / 0.9059 / 24 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4\|margin>=3\|period_clock<=180\|leader_away` (refill1 frozen) | 84 / 1.0000 (12g / 1.0000) | F1 1.000 (5g); F2 1.000 (4g); F3 1.000 (3g) | 0 / n/a | 2394 / 234 / 0.9236 / 0.8974 / 24 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q4_OT\|margin>=8\|period_clock<=240` (GB200-029 discovery-only) | 181 / 1.0000 (19g / 1.0000) | 1.000/1.000/1.000 (prior report) | not scored | 3392 / 305 / 0.9885 / 0.9770 / 7 | NOT CONFIRMED (PBP replication failed; not holdout-scored) |
| NFL | `Q4_OT\|margin>=9\|period_clock<=240` (GB200-029 discovery-only) | 169 / 1.0000 (19g / 1.0000) | 1.000/1.000/1.000 (prior report) | not scored | 3060 / 284 / 0.9941 / 0.9894 / 3 | INCONCLUSIVE (not holdout-scored; PBP replicated) |
| NFL | `Q4_OT\|margin>=11\|period_clock<=420` (GB200-029 discovery-only) | 207 / 1.0000 (17g / 1.0000) | 1.000/1.000/1.000 (prior report) | not scored | 4115 / 260 / 0.9930 / 0.9846 / 4 | NOT CONFIRMED (PBP replication failed; not holdout-scored) |
| NFL | `Q4_OT\|margin>=11\|period_clock<=600` (GB200-029 discovery-only) | 287 / 1.0000 (17g / 1.0000) | 1.000/1.000/1.000 (prior report) | not scored | 5517 / 274 / 0.9871 / 0.9562 / 12 | NOT CONFIRMED (PBP replication failed; not holdout-scored) |
| NFL | `Q4_OT\|margin>=11\|period_clock<=900` (GB200-029 discovery-only) | 423 / 1.0000 (17g / 1.0000) | 1.000/1.000/1.000 (prior report) | not scored | 7933 / 290 / 0.9723 / 0.9379 / 18 | NOT CONFIRMED (PBP replication failed; not holdout-scored) |
| NFL | `H2\|margin>=11\|reg_clock<=1200` (GB200-029 discovery-only) | 547 / 1.0000 (17g / 1.0000) | 1.000/1.000/1.000 (prior report) | not scored | 10272 / 307 / 0.9619 / 0.9218 / 24 | NOT CONFIRMED (PBP replication failed; not holdout-scored) |

### Prior band-80 rules re-tested on PBP

| Sport | Rule (source) | Discovery n / hit (games / game hit) | Fold stability | Holdout n / hit (prior) | PBP n / games / state hit / game hit / losses | Verdict |
|---|---|---|---|---|---|---|
| NFL | `Q4_OT\|margin>=5\|period_clock<=300` (GB200-029 frozen band) | 293 / 0.9044 (27g / 0.8519) | F1 0.850 (12g); F2 0.901 (7g); F3 1.000 (8g) | 13 / 1.0000 | 5700 / 389 / 0.9621 / 0.9280 / 28 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4_OT\|margin>=7\|period_clock<=600` (GB200-029 frozen band) | 438 / 0.8950 (25g / 0.8400) | F1 0.888 (11g); F2 0.802 (7g); F3 1.000 (7g) | 13 / 1.0000 | 8730 / 387 / 0.9565 / 0.9173 / 32 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=5\|period_clock<=300` (GB200-029 frozen band) | 293 / 0.9044 (27g / 0.8519) | F1 0.850 (12g); F2 0.901 (7g); F3 1.000 (8g) | 13 / 1.0000 | 5634 / 383 / 0.9625 / 0.9295 / 27 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q4\|margin>=7\|period_clock<=600` (GB200-029 frozen band) | 438 / 0.8950 (25g / 0.8400) | F1 0.888 (11g); F2 0.802 (7g); F3 1.000 (7g) | 13 / 1.0000 | 8642 / 382 / 0.9572 / 0.9162 / 32 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q3\|margin>=1\|period_clock<=60` (GB200-029 frozen band) | 64 / 0.9062 (27g / 0.8519) | F1 0.889 (13g); F2 0.818 (5g); F3 0.962 (9g) | 1 / 1.0000 | 1449 / 456 / 0.8268 / 0.8246 / 80 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q3\|margin>=3\|period_clock<=60` (GB200-029 frozen band) | 61 / 0.9016 (26g / 0.8462) | F1 0.889 (13g); F2 0.778 (4g); F3 0.960 (9g) | 1 / 1.0000 | 1368 / 432 / 0.8406 / 0.8380 / 70 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `Q3\|margin>=4\|period_clock<=60` (GB200-029 frozen band) | 58 / 0.9483 (24g / 0.9167) | F1 1.000 (11g); F2 0.778 (4g); F3 0.960 (9g) | 1 / 1.0000 | 1211 / 378 / 0.8514 / 0.8519 / 56 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q3\|margin>=5\|period_clock<=900` (GB200-029 frozen band) | 521 / 0.9175 (25g / 0.8000) | F1 0.888 (13g); F2 0.806 (4g); F3 1.000 (8g) | 17 / 1.0000 | 11245 / 412 / 0.8486 / 0.8155 / 78 | NOT CONFIRMED (PBP replication failed; holdout 1 game inconclusive) |
| NFL | `Q3\|margin>=7\|period_clock<=900` (GB200-029 frozen band) | 461 / 0.9176 (23g / 0.8261) | F1 0.894 (11g); F2 0.806 (4g); F3 1.000 (8g) | 17 / 1.0000 | 9987 / 373 / 0.8600 / 0.8204 / 68 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=5\|reg_clock<=300` (GB200-029 frozen band) | 293 / 0.9044 (27g / 0.8519) | F1 0.850 (12g); F2 0.901 (7g); F3 1.000 (8g) | 13 / 1.0000 | 5737 / 389 / 0.9613 / 0.9280 / 28 | INCONCLUSIVE (holdout 1 game; PBP replicated) |
| NFL | `H2\|margin>=7\|reg_clock<=600` (GB200-029 frozen band) | 438 / 0.8950 (25g / 0.8400) | F1 0.888 (11g); F2 0.802 (7g); F3 1.000 (7g) | 13 / 1.0000 | 8730 / 387 / 0.9565 / 0.9173 / 32 | INCONCLUSIVE (holdout 1 game; PBP replicated) |

Prior refill1 negative controls re-tested on PBP (10 rules): `Q1\|margin>=10\|period_clock>=300` PBP 28g/0.8214; `Q1\|margin>=14\|period_clock>=300` PBP 13g/0.9231; `Q1\|margin>=7\|period_clock>=300` PBP 216g/0.6528; `Q1\|margin>=7\|period_clock>=600` PBP 95g/0.6211; `Q2\|margin>=10\|period_clock>=300` PBP 183g/0.8033; `Q2\|margin>=10\|period_clock>=600` PBP 130g/0.7923; `Q2\|margin>=14\|period_clock>=300` PBP 83g/0.8675; `Q2\|margin>=14\|period_clock>=600` PBP 53g/0.8302; `Q2\|margin>=7\|period_clock>=300` PBP 311g/0.7428; `Q2\|margin>=7\|period_clock>=600` PBP 265g/0.7472.

### PBP collapse examples (loss games) for key prior 97%+ claims

| Rule | PBP loss games (game_id, ET date, final) |
|---|---|
| `Q4_OT\|margin>=8\|clock<=240` | 2025_01_BAL_BUF 2025-09-07 (41-40); 2025_03_GB_CLE 2025-09-21 (13-10); 2025_16_GB_CHI 2025-12-20 (22-16); 2026_05_BAL_ATL 2026-10-11 (23-30); 2026_08_ARI_DAL 2026-11-01 (30-33); 2026_12_PHI_DAL 2026-11-26 (38-39); 2026_13_PHI_ARI 2026-12-06 (39-38) |
| `Q4_OT\|margin>=10\|clock<=300` | 2025_01_BAL_BUF 2025-09-07 (41-40); 2025_03_GB_CLE 2025-09-21 (13-10); 2025_07_NYG_DEN 2025-10-19 (33-32); 2025_10_NYG_CHI 2025-11-09 (24-20); 2025_16_GB_CHI 2025-12-20 (22-16); 2025_19_GB_CHI 2026-01-10 (31-27); 2026_04_LA_PHI 2026-10-04 (20-24); 2026_08_ARI_DAL 2026-11-01 (30-33) |
| `Q4_OT\|margin>=11\|clock<=600` | 2025_01_BAL_BUF 2025-09-07 (41-40); 2025_07_NYG_DEN 2025-10-19 (33-32); 2025_08_NYJ_CIN 2025-10-26 (38-39); 2025_10_JAX_HOU 2025-11-09 (36-29); 2025_12_IND_KC 2025-11-23 (23-20); 2025_16_LA_SEA 2025-12-18 (38-37); 2025_16_NE_BAL 2025-12-21 (24-28); 2025_19_GB_CHI 2026-01-10 (31-27); 2026_08_KC_DEN 2026-11-01 (28-24); 2026_12_CHI_DET 2026-11-26 (35-39) |
| `H2\|margin>=11\|clock<=1200` | 2025_01_BAL_BUF 2025-09-07 (41-40); 2025_01_MIN_CHI 2025-09-08 (24-27); 2025_03_LA_PHI 2025-09-21 (33-26); 2025_05_DEN_PHI 2025-10-05 (17-21); 2025_05_TEN_ARI 2025-10-05 (21-22); 2025_07_NYG_DEN 2025-10-19 (33-32); 2025_08_NYJ_CIN 2025-10-26 (38-39); 2025_10_JAX_HOU 2025-11-09 (36-29); 2025_12_IND_KC 2025-11-23 (23-20); 2025_12_PHI_DAL 2025-11-23 (24-21) |
| `Q4\|margin>=5\|clock<=300` | 2025_01_BAL_BUF 2025-09-07 (41-40); 2025_02_TB_HOU 2025-09-15 (19-20); 2025_03_DEN_LAC 2025-09-21 (23-20); 2025_03_GB_CLE 2025-09-21 (13-10); 2025_03_LA_PHI 2025-09-21 (33-26); 2025_04_CHI_LV 2025-09-28 (24-25); 2025_04_IND_LA 2025-09-28 (27-20); 2025_05_TB_SEA 2025-10-05 (35-38); 2025_07_NYG_DEN 2025-10-19 (33-32); 2025_08_NYJ_CIN 2025-10-26 (38-39) |
| `Q4\|margin>=7\|clock<=600` | 2025_01_BAL_BUF 2025-09-07 (41-40); 2025_03_DEN_LAC 2025-09-21 (23-20); 2025_03_GB_CLE 2025-09-21 (13-10); 2025_04_IND_LA 2025-09-28 (27-20); 2025_05_DEN_PHI 2025-10-05 (17-21); 2025_05_TB_SEA 2025-10-05 (35-38); 2025_05_TEN_ARI 2025-10-05 (21-22); 2025_07_NYG_DEN 2025-10-19 (33-32); 2025_08_NYJ_CIN 2025-10-26 (38-39); 2025_10_JAX_HOU 2025-11-09 (36-29) |

Full loss-game detail is in `results/refill2_pbp_validation.json`.

## Discovery 80-95% band context (new families; NOT frozen, not scored on holdout)

Under the conservative test, **0 new band80 rules pass BH q=0.10** (32 games underpowered: even 32/32 games at 0.80 gives p ~0.0008 vs BH threshold 0.10/1,315). Top discovery band cells are descriptive only:

| Sport | Rule | Discovery n / hit / price | Discovery games / game hit | BH q080 | Holdout |
|---|---|---|---|---|---|
| NFL | `H2\|margin-0.5*rem_min>=0` | 1079 / 0.8758 / no live quote | 30 / 0.8000 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=3\|reg_clock<=1200\|conf_prev1` | 1026 / 0.8333 / no live quote | 30 / 0.8000 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=3\|reg_clock<=1200\|conf_prev2` | 1016 / 0.8337 / no live quote | 30 / 0.8000 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=3\|reg_clock<=1200\|conf_nono60` | 963 / 0.8318 / no live quote | 30 / 0.8000 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin-0.5*rem_min>=2` | 916 / 0.8985 / no live quote | 29 / 0.8276 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=3\|reg_clock<=1200\|conf_nono120` | 907 / 0.8390 / no live quote | 30 / 0.8000 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=5\|reg_clock<=1200\|conf_prev1` | 881 / 0.8831 / no live quote | 29 / 0.8276 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=5\|reg_clock<=1200\|conf_prev2` | 876 / 0.8836 / no live quote | 29 / 0.8276 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin-0.75*rem_min>=0` | 859 / 0.8871 / no live quote | 30 / 0.8000 | 1.000 | not scored (not frozen) |
| NFL | `H2\|margin>=3\|reg_clock<=1200\|held>=600` | 848 / 0.8738 / no live quote | 28 / 0.8214 | 0.698 | not scored (not frozen) |

Independent PBP context for the prior band-80 masks shows their actual historical rates are higher than discovery: `Q4_OT/Q4|margin>=5|<=300` PBP state 0.962 / game 0.928-0.930 (383-389g); `Q4_OT/Q4|margin>=7|<=600` PBP state 0.956-0.957 / game 0.916-0.917 (382-387g); Q3 late-lead cells 0.815-0.861 game hit (373-456g). These are 80-96% band states, not zero-miss states.

## Diagnostic: trailing-team timeouts (PBP only, NOT deployable in current live capture)

| Rule | Trailing team timeouts | States | Games | State hit |
|---|---|---|---|---|
| `Q4_OT\|margin>=10\|clock<=300` | 0 | 1062 | 113 | 1.0000 |
| `Q4_OT\|margin>=10\|clock<=300` | 1 | 531 | 129 | 0.9774 |
| `Q4_OT\|margin>=10\|clock<=300` | 2 | 771 | 148 | 0.9831 |
| `Q4_OT\|margin>=10\|clock<=300` | 3 | 1339 | 170 | 0.9888 |
| `Q4_OT\|margin>=11\|clock<=300` | 0 | 865 | 95 | 1.0000 |
| `Q4_OT\|margin>=11\|clock<=300` | 1 | 434 | 94 | 1.0000 |
| `Q4_OT\|margin>=11\|clock<=300` | 2 | 653 | 112 | 1.0000 |
| `Q4_OT\|margin>=11\|clock<=300` | 3 | 1162 | 131 | 0.9957 |
| `Q4_OT\|margin>=8\|clock<=240` | 0 | 1196 | 136 | 1.0000 |
| `Q4_OT\|margin>=8\|clock<=240` | 1 | 512 | 130 | 0.9844 |
| `Q4_OT\|margin>=8\|clock<=240` | 2 | 653 | 139 | 0.9694 |
| `Q4_OT\|margin>=8\|clock<=240` | 3 | 1031 | 150 | 0.9893 |
| `Q4_OT\|margin>=7\|clock<=120` | 0 | 1019 | 161 | 1.0000 |
| `Q4_OT\|margin>=7\|clock<=120` | 1 | 315 | 93 | 0.9873 |
| `Q4_OT\|margin>=7\|clock<=120` | 2 | 312 | 86 | 0.9712 |
| `Q4_OT\|margin>=7\|clock<=120` | 3 | 444 | 100 | 0.9955 |

These are state-level diagnostics (PBP is play-dense), not a frozen rule variant and not counted in the variant ledger. The live capture (`live_state_v1`) has no timeout field, so this cannot be used live until timeouts are captured.

## Variant count, multiple-testing ledger, and red-team of the look-ahead pass

- **This refill (valid causal grid):** 1321 parameterizations -> **1315 non-empty** (2 name collisions skipped, 4 empty). **0 price variants.**
- **By family (non-empty):** clock_window 30, confirm 598, drought 240, history 200, negctrl 6, rate 21, safety 90, score_context 40, wp_combo 90.
- **BH/Bonferroni:** BH q<=0.10 H97 0, H80 0; Bonferroni H97 0, H80 0; min p097 0.496, min p080 0.132.
- **Discovery eligibility / freeze:** 258 near97 point/fold eligible, 0 BH-gated band80 eligible; frozen 29 rules ({'near97': 23, 'negctrl': 6}).
- **Lane cumulative valid rule parameterizations:** GB200-029 1084 + refill1 1516 + refill2 1315 = **3915** (plus 0 price variants).
- **Superseded exploratory pass:** the first refill2 run (15:03 PT) included 600 forward-confirmation variants (next1/next2/hold60/hold120/keep) that were **look-ahead** for clock thresholds <= horizon (e.g. clock<=120 with hold120 checks the final winner). That grid is discarded and not used for any claim; the shared ledger summary from 15:03 is explicitly superseded by the 15:07 record.
- **Files written:** `results/refill2_scan_summary.json`, `results/refill2_frozen_rules.json` (frozen before holdout/PBP), `results/refill2_holdout_results.json`, `results/refill2_pbp_new_rules.json`, `results/refill2_pbp_validation.json`, `results/refill2_variant_ledger.jsonl` (1,315 rows), `gb200_029_refill2.py`, `write_report_refill2.py`, `run.log`, and this report.
- **Shared ledger:** one summary record appended to `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl` (key `GB200-029_refill2:NFL_E_live_state`, supersedes the discarded exploratory record).

## Guardrails and honest limits

- Read-only on all inputs and databases (`file:data/snapshots.db?mode=ro` aggregate query only); no writes/vacuums; no recorder/watchdog/port/live model/process touched; no git commit/push; no secrets read or printed; no bets/orders.
- No `fs_parlay_legs.parquet` synthetic-ask/fair rows used; no taker/maker ROI or EDGE=True claim; no maker-priced claim (maker-fill simulation not applicable). Live price columns are `no live quote` everywhere.
- ET slate dates throughout (live dates converted from `start_utc`, 0 mismatches; PBP `game_date` is ET). Holdout (1 game, 2026-12-28) was never used for tuning and scored once; 2026-12-29/30 captures had 0 NFL rows. Multi-season PBP validation is independent historical data (2025 + 2026 before 2026-12-10), not holdout, and was not used to choose variants (pre-registered bar applied after freezing).
- Disk hygiene: no raw prediction CSV/parquet dumps created; only compact JSON results, ledger JSONL, scripts and this report remain. No shared input parquet or other study file was modified or deleted.
- **Honest limits:** (1) holdout remains 1 NFL game, so no rule is CONFIRMED on holdout; (2) two PBP seasons give ~300-470 qualifying games per rule, enough to reject many 100% discovery claims but still ~2-8 loss games for the best 97%+ masks; (3) `leader_wp` rules use ESPN WP on discovery and nflfastR WP proxy on PBP, so WP-rule replication is approximate; (4) PBP has play-level states (not 60 s snapshots), so state-level hit is play-weighted and game-entry first-state hit is the primary comparison; (5) no live NFL moneyline quotes exist, so market pricing/edge cannot be assessed in this lane.


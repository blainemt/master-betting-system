# CLA-309 — Profitable 85–95c pregame Kalshi legs: an independent audit of AFL-25

**Status: FINAL (Dec 27, 2026, about 1:10 PM PT).** Worker 4. Research only: no bets, no live code or model changes, no external messages, no git push. No database was opened. Data cutoff is max_date ≤ 2026-12-26, and no Dec 27+ result or holdout row was read.

## 1. Bottom line

1. **No 85–90c or 90–95c rule has proven positive out-of-sample ROI after fees.** Every pooled walk-forward selection loses or is indistinguishable from zero. This holds in AFL-25's own run, in my replica with the correct fee, and in a deduplicated, stricter variant:

   | Pool | AFL-25 as run | Replica, 1c fee (V1) | Deduplicated (V2) |
   |---|---|---|---|
   | All sports | −1.7% (t −2.09) | −1.3% (t −1.45) | −0.5% (t −0.42) |
   | Core (NBA+NFL+NHL) | −1.0% (t −0.88) | −2.1% (t −1.76) | −2.1% (t −1.60) |
   | NFL, best sport | +3.0% (t 1.03) | +3.8% (t 1.13) | +1.7% (t 0.44) |

   With a train t ≥ 2 gate (V3), almost nothing is selected, and what is selected loses.
2. **The fee is not why AFL-25 failed.** AFL-25 charges the unrounded `0.07·p·(1−p)`. The correct per-order cent-rounded fee costs 0.2–0.6 percentage points (pp) more ROI on one- or two-contract orders. That changes no verdict.
3. **Freebuff's `win_on_85_95_legs.md` did not use the formula it states.** Its text says `ceil(7*p*(1-p)*100)/100`, which would be a 63–74c fee per contract. Its code uses `ceil(0.07*p*(1-p)*100)/100` (`fbqwin85_work/stage1_cells.py:12`, `finalize.py:17`, `ticket_sim_agent37.py:19`). That is the correct one-contract fee, 1c everywhere in 85–95c. The text is wrong; the numbers are right.
4. **The leading "winners" are mostly selection artefacts.**
   - AFL-25's `fixed_rule` OOS rows scan about 108 rules on the test window, so the best of them is chosen in-sample.
   - The NBA prop window (Dec 3–25, 17 dates) is the same one Freebuff already mined. There is no NBA prop history before Dec 3 to check against.
   - A split-half check on NBA props: the 16 cells that were profitable on Dec 3–11 made **+3.5% (t 4.73)** there and **−1.5% (t −1.64)** on Dec 12–25.
5. **Two rules are worth a forward paper test on regular single contracts.** Neither is promotable. Both were found after looking at this data, and neither passes family-wide multiple testing (Bonferroni p < 1.0e-5 for about 4,920 logged tests):
   - **R1 — NFL yardage YES floors, 85–90c.** `KXNFLPASSYDS` or `KXNFLRECYDS`, side YES, pregame ask in [0.85, 0.90).
     - Overall: 208 legs, 68 games, 28 dates. Hit 93.8% against an 86.8c ask. ROI **+6.8%** at the 1c fee (t 3.15, binomial p 0.003).
     - First 40% of dates (Sep 27–Nov 1): +3.9% (t 1.21).
     - Later dates (Nov 2–Dec 26): +10.3% (t 4.86, 3 misses against 11.6 expected at break-even).
   - **R2 — NBA rebounds 4+ YES, 85–95c.** `KXNBAREB`, ticker line 4, side YES.
     - Overall: 189 legs, 92 games, 17 dates. Hit 95.2% against a 90.0c ask. ROI **+4.65%** (t 2.84, binomial p 0.021).
     - Dec 3–11: +4.5%. Dec 12–25: +4.7%.
     - Neighbouring lines 2, 6 and 8 all lose.
6. **Data defects to fix before any rerun:**
   - 1,197 moneyline mirror pairs: YES on team A and NO on team B count as two legs for one outcome.
   - 12,594 entities carry 2–9 nested rungs.
   - `lead_min` is a placeholder 60 on 8,323 NCAAB and 6,798 NCAAF rows, so `early_entry` and `late_entry` are artefacts for those sports.
   - `steam` exists only on later dates (no NFL train rows at all).
   - There are no MLB rows and no `*PROT` rows. NHL has one player-YES row.

## 2. Inputs and method

| Input | Use |
|---|---|
| `research/agent37_fleet/jobs/afl25_highprob_corrected/legs.parquet` | Leg table. 50,375 rows, 31 columns. Byte-identical to the AFL-24 and AFL-26 copies (`cmp`). |
| `jobs/afl24_highprob/prepare.py` | Builder of that file. Board and matchup legs, pregame only, ask 0.85–0.95, `hit` in {0, 1}. |
| `jobs/afl25_highprob_corrected/afl25_worker.py` | AFL-25 logic, replicated in jq. |
| `outputs/afl25_highprob_corrected/00{0..6}/output/` | AFL-25 results. Folder 000 NBA, 001 NFL, 002 NHL, 003 CORE, 004 NCAAB, 005 NCAAF, 006 ALL. |
| `research/freebuff_runs/outputs/win_on_85_95_legs.md`, `fbqwin85_work/*.py` | Fee audit, and the source of the Freebuff candidates. |
| `research/agent37_fleet/jobs/afl19_versions/afl19_stage_final.py` | Leakage audit of the board features. |
| `research/claude_architect/C2_STEP2_FROZEN_SPEC.md` | Maker-side context only. C2 tests resting orders at the bid with a $0 maker fee, so none of its numbers enter this taker audit. |
| `research/runpod_gpu/batch19_build/data/` | Not needed. The AFL-25 legs already embed board19, the downstream product of batch19/AFL-19. |

**Tooling.** `python3` and `duckdb` are refused in this runner, so the parquet was decoded with od + jq (programs in `CLA-309_scripts/README_decode.md`). Every column's non-null count, minimum and maximum match the footer statistics. All analysis is single-line jq. Peak memory stayed well under 512 MB; the largest pass holds about 50,000 objects. No Agent37 job was needed: the heaviest pass, 21 walk-forwards, ran locally in under a minute.

**ROI convention.** One contract per leg: `ROI = Σ(hit − ask − fee) / Σ(ask + fee)`. Clustered t is the smaller in absolute value of the game-clustered and date-clustered t, as in AFL-25.

## 3. Fee audit

### 3.1 Which formula each study used

| Study | Fee as implemented | Verdict |
|---|---|---|
| AFL-24 | `7·p·(1−p)`, per its `INVALID.md` (100 times too large) | Invalid; ignored. Its 1,798 variants still count in the family. |
| AFL-25 | `fee = 0.07*ask*(1-ask)`, **unrounded** (`prepare.py:102`). Decode confirms `fee == 0.07·a·(1−a)` exactly on all 50,375 rows (0.33–0.89c) and `cost = ask + fee`, `profit = hit − cost`. | Correct rate, but no per-order rounding. The worker's note "conservative rounded taker fee" is false. The bias is slightly in AFL-25's favour. |
| Freebuff FBQ-WIN85 | Code: `np.ceil(0.07*p*(1-p)*100-1e-12)/100` per contract and per ticket. Text: `ceil(7*p*(1-p)*100)/100`. | The code is correct for one-contract orders; the text is a typo. Back-check: its NBA REB cell (hit 0.958, ask 0.884, ROI +7.3%) implies a 0.96c fee, not 74c. |

### 3.2 Correct fee by order size

The correct fee is `ceil(0.07·N·p·(1−p)·100)/100` per order of N contracts. Per contract:

| Ask | 1 contract | $2.50 order (N=2) | $10 order (N≈10–11) | Unrounded |
|---|---|---|---|---|
| 0.85 | 1.00c | 1.00c | 0.91c | 0.89c |
| 0.90 | 1.00c | 1.00c | 0.64c | 0.63c |
| 0.95 | 1.00c | 0.50c | 0.40c | 0.33c |

At 85–95c this costs 0.2–0.6 pp of ROI per leg on one- or two-contract orders, compared with AFL-25. Table 6 reports ROI under four fee conventions: unrounded, 1c, a $2.50 order and a $25 order. No sign changes. Kalshi parlay tickets are priced through RFQ, not this per-leg fee; CLA-311 covers tickets.

## 4. Data audit: duplicates, leakage, coverage

### 4.1 Duplicate contracts

| Check | Result |
|---|---|
| Exact duplicate (ticker, side) | 0 |
| Moneyline mirror pairs (YES team A ≡ NO team B) | **1,197 groups**, among 2,947 moneyline rows. Example: rows 0 and 1, `KXNCAAMBGAME-25NOV03AMERWAKE` AMER NO and WAKE YES. |
| Nested rungs: the same (game, family, player/team/side entity) at different lines | 25,251 entities for 50,375 rows; **12,594 entities have more than one rung**, up to 9 |

AFL-25 counts all of these as independent legs. Clustering by game fixes the standard error but not the n. Rules that pool ladder rungs overweight a few players and games.

My dedupe keeps one leg per economic entity, the highest ask in band. No outcome is used, and mirrors collapse to one moneyline leg.

### 4.2 Leakage

| Feature | Audit | Verdict |
|---|---|---|
| `prior_10g_hit_rate`, `floor_gap`, `starter_rate10`, `minutes_cv_last_10`, `min_mean10` | `afl19_stage_final.py:342-370`: `searchsorted(dates, dt, 'left')`, `assert hd < dt`, and placement-day ET history for tickets placed early (`:476-480`) | As-of; no leak |
| `injury_listed` | Last snapshot with time `< t` (`:500-503`) | As-of |
| `dominant`, `team_open`, `dominance` | Opening consensus (`prepare.py:96-99`). `team_close` and `close_home` are in the file, but no AFL-25 mask or model feature uses them. | No leak, provided they stay out of features |
| `steam` | Inherited from board19; non-null on only 5,505 rows. For NFL `positive_steam` there are **0 rows before the first test date**. | Not leakage, but no rule on it can be learned ex ante |
| `lead_min` | Exactly 60 on 8,323 NCAAB and 6,798 NCAAF rows: a placeholder | `early_entry` and `late_entry` are artefacts there. The NCAAF walk-forward picked `late_entry` in every fold. |
| Quote width | 1,455 rows have a spread over 20c (example: a 5c bid and a 95c ask). Their hit rate is 76.8% against a 91.6c ask, ROI −17%. | A dead-book trap. Rows within 2c lose −2.0%, within 3–5c −3.2%, 6–20c −5.9%. |
| Test-window rule scan | AFL-25 `fixed_rule` rows evaluate all of about 108 rules on the OOS window | Only `walk_forward_selected` rows are true OOS |
| BH scope | AFL-25 runs BH within each job (about 250 tests), not across its 7 jobs (1,798) or earlier studies | q-values are too small by a factor of 7 to 20 |

### 4.3 Coverage

| Sport | Dates | Games | Rows | Hit | Ask | ROI (1c) | Notes |
|---|---|---|---|---|---|---|---|
| NBA | 2026-10-21..12-26 (55) | 393 | 13,616 | 89.2% | 90.4c | −2.4% | Props only Dec 3–25 (17 dates) |
| NFL | 2026-09-27..12-26 (41) | 111 | 5,910 | 90.4% | 90.6c | −1.3% | Props Sep 27+, 82% of them player NO |
| NHL | 2026-10-21..12-26 (52) | 379 | 2,227 | 89.2% | 89.7c | −1.6% | 1 player-YES row; points NO from Dec 3 |
| NCAAB | 2025-11-03..2026-12-23 (179) | 3,054 | 17,631 | 88.4% | 90.6c | −3.4% | Game legs only |
| NCAAF | 2026-08-27..11-28 (58) | 1,335 | 10,991 | 87.1% | 90.1c | −4.4% | Game legs only |
| MLB | — | — | 0 | — | — | — | Absent |

## 5. Replication and corrected walk-forward

The design is AFL-25's expanding walk-forward. Cuts fall at the 40/55/70/85% date quantiles of each subset. Each fold takes the top 3 (band, rule) keys by `ROI·n/(n+100)`, with train n ≥ 40 and ≥ 15 games, and tests their union on the next window. The rule list and bands are AFL-25's (about 36 rules × 3 bands).

- **V1:** AFL-25 selection with the 1c fee.
- **V2:** V1 after mirror and nested-rung dedupe.
- **V3:** V2 plus a train date-clustered t ≥ 2.

| Subset | AFL-25 as run (n, ROI, t) | V1 (n, ROI, t) | V2 (n, ROI, t) | V3 (n, ROI, t) |
|---|---|---|---|---|
| ALL | 3,147, −1.7%, −2.09 | 2,397, −1.34%, −1.45 | 865, −0.46%, −0.42 | 0, none selected |
| CORE | 1,364, −1.0%, −0.88 | 1,189, −2.07%, −1.76 | 847, −2.07%, −1.60 | 23, −10.7%, −0.97 |
| NBA | 2,127, −1.0%, −1.14 | 1,833, −1.38%, −1.48 | 1,863, −1.13%, −1.34 | 0 |
| NFL | 215, +3.0%, +1.03 | 164, +3.78%, +1.13 | 115, +1.66%, +0.44 | 11, −11.1%, −0.82 |
| NHL | 379, −0.2%, −0.08 | 379, −0.42%, −0.23 | 442, −0.84%, −0.33 | 88, −4.6%, −0.99 |
| NCAAB | 4,459, −1.9%, −2.48 | 1,344, −0.19%, −0.19 | 0 | 0 |
| NCAAF | 174, −0.7%, −0.17 | 174, −1.20%, −0.28 | 71, +1.19%, +0.44 | 0 |

The V1 numbers differ a little from AFL-25 because the 1c fee changes which rules rank in the top 3. The conclusion does not change. The NFL folds kept picking `family_Passing` and `close_game` at 85–90c. That is the R1 pocket, and it fades to t 0.44 once deduplicated. Fold-by-fold choices are in `CLA-309_scripts/p3_wf_V1.jsonl` and `p3_wf_V23.jsonl`.

## 6. Leading candidates recomputed

The ROI columns use four fee conventions. "Ent" keeps one leg per entity and "game" one leg per game (highest ask). "w5" keeps quotes 5c wide or narrower. IS means dates before AFL-25's first cut: NFL 11-02, NBA 11-19, NHL 11-16, NCAAB 2026-01-17.

| Rule (AFL-25 name / Freebuff) | Period | n | Games | Dates | Hit | Ask | ROI unrounded | ROI 1c | ROI $2.50 | ROI $25 | t (1c) | Ent n / ROI / t | Game n / ROI / t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL stable_minutes_floor 85–90 | IS | 61 | 31 | 14 | 85.2% | 86.5 | −2.4% | −2.6% | −2.6% | −2.4% | −0.45 | 56 / −2.1% / −0.35 | 31 / −4.5% |
| | OOS | 53 | 21 | 12 | 96.2% | 86.9 | +9.7% | +9.5% | +9.5% | +9.7% | 3.38 | 46 / +8.7% / 2.70 | 21 / +12.8% (all-hit) |
| NFL positive_steam 90–95 | IS | **0** | — | — | — | — | — | — | — | — | — | — | — |
| | OOS | 98 | 23 | 9 | 98.0% | 92.8 | +5.0% | +4.4% | +4.7% | +5.0% | 2.93 | 46 / +3.1% / 1.35 | 23 / +4.6% |
| NFL dominant_player_floor 85–90 | IS | 115 | 38 | 16 | 87.8% | 86.8 | +0.2% | 0.0% | 0.0% | +0.2% | 0.00 | 96 / −0.6% | 38 / +0.7% |
| | OOS | 98 | 27 | 13 | 92.9% | 86.9 | +5.9% | +5.7% | +5.7% | +5.9% | 1.82 | 79 / +3.6% / 0.93 | 27 / −4.1% |
| NFL close_game 85–90 | IS | 117 | 22 | 13 | 91.5% | 87.0 | +4.2% | +4.0% | +4.0% | +4.2% | 0.98 | 105 / +3.9% | 22 / +1.6% |
| | OOS | 116 | 19 | 12 | 92.2% | 87.0 | +5.1% | +4.9% | +4.9% | +5.1% | 1.58 | 93 / +4.8% / 1.80 | 19 / −0.3% |
| NFL family_Passing 85–90 | IS | 53 | 34 | 13 | 90.6% | 87.1 | +3.1% | +2.8% | +2.8% | +3.0% | 0.52 | same | 34 / +3.2% |
| | OOS | 32 | 21 | 10 | 100% | 87.3 | +13.6% | +13.3% | +13.3% | +13.5% | all-hit | same | 21 / +12.8% |
| NBA family_3PM 85–90 | OOS only | 219 | 100 | 17 | 92.2% | 87.1 | +5.0% | +4.75% | +4.75% | +5.0% | 2.16 | 219 / +4.75% / 2.16 | 100 / +1.4% / 0.42 |
| NBA family_AST 85–90 | OOS only | 185 | 92 | 17 | 90.3% | 87.3 | +2.5% | +2.2% | +2.2% | +2.4% | 0.97 | same | 92 / +1.5% |
| Freebuff NBA REB 4+ YES, 85<a≤90 | OOS only | 102 | 71 | 17 | 96.1% | 88.4 | +7.8% | +7.5% | +7.5% | +7.8% | 3.59 | same | 71 / +8.3% / 3.81 |
| Freebuff NBA AST 4+ YES, 85<a≤90 | OOS only | 72 | 55 | 16 | 94.4% | 88.0 | +6.4% | +6.1% | +6.1% | +6.4% | 2.05 | same | 55 / +5.9% / 1.56 |
| Freebuff NBA 3PT 1+ YES, 85<a≤90 | OOS only | 220 | 100 | 17 | 92.7% | 88.2 | +4.3% | +4.0% | +4.0% | +4.3% | 2.00 | same | 100 / +2.5% / 0.84 |
| Freebuff NCAAB spread YES, 85<a≤90 | IS | 32 | 32 | 18 | 75.0% | 87.7 | −15.2% | −15.4% | −15.4% | −15.2% | −1.76 | | |
| | OOS | 345 | 331 | 46 | 86.1% | 88.1 | −3.1% | −3.4% | −3.4% | −3.1% | −1.51 | 331 / −3.7% | |

Reading the table:
- **NFL stable-minutes floor:** −2.6% in IS, +9.5% in OOS. A rule that loses in training would never have been chosen ex ante.
- **NFL positive steam:** has no training rows at all.
- **NBA 3PM:** collapses from +4.75% to +1.4% when restricted to one leg per game. The gain sat in multi-player games.
- **Freebuff NCAAB spread YES 85–90:** +6.1% on Freebuff's Dec 3–25 quote log, −3.4% over 46 dates of AFL-25 data. It does not transfer; NCAAB is excluded from live tickets anyway.

### 6.1 NBA split-half selection test (winner's curse)

The test covers NBA props in 38 cells (series × side × line × band, n ≥ 20), split at Dec 12: 8 dates in the first half, 9 in the second.

| Pool | n | Games | Dates | Hit | Ask | ROI 1c | t |
|---|---|---|---|---|---|---|---|
| 16 cells with H1 ROI > 0, evaluated on H1 | 735 | 34 | 8 | 93.5% | 89.3 | **+3.52%** | 4.73 |
| Same 16 cells on H2 | 1,530 | 75 | 9 | 89.2% | 89.6 | **−1.51%** | −1.64 |
| All NBA props, H2 | 4,144 | 75 | 9 | 89.0% | 89.9 | −2.11% | −3.57 |
| All NBA YES props, H2 | 1,428 | 75 | 9 | 88.8% | 89.7 | −2.07% | −1.87 |

Of the 16 cells, the ones still positive on H2 with t > 2 are REB 4+ YES 90–95 (+5.0%, t 2.74) and AST 4+ YES 85–90 (+7.9%, t 2.24). REB 4+ YES 85–90 gave +4.3% (t 0.96). PTS NO 15 at 85–90 turned to −15.5% (t −3.07).

## 7. The two forward-paper candidates (exact rules)

Neither rule may go into live parlays, Dabble slips or model code without Blaine's explicit yes (standing order). Both are regular single contracts. Live YES props must be `*PROT`, and earlier work (CLA-205, CLA-210, CLA-276) found `*PROT` YES below 96c hitting about 85% to 87%. So nothing here transfers to `*PROT` without its own test.

### R1 — NFL yardage YES floor, 85–90c

The rule: `series ∈ {KXNFLPASSYDS, KXNFLRECYDS}`, `side = yes`, pregame `0.85 ≤ ask < 0.90`, one rung per player-game (highest ask in band). Do not add `KXNFLRSHYDS`: rushing YES at 85–90 was −11.9% OOS (n 31). That exclusion was made after looking, and it counts as a degree of freedom. Including rushing, the OOS ROI would be about +5%.

| Slice | n | Misses | Games | Dates | Hit | Ask | ROI 1c | ROI unrounded | t | Binomial p (misses ≤ observed at break-even) | $ at $2.50/leg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| All, Sep 27–Dec 26 | 208 | 13 | 68 | 28 | 93.75% | 86.76 | **+6.83%** | +7.07% | 3.15 | 0.0033 | +$24.92 |
| IS (< Nov 2) | 113 | 10 | 39 | 15 | 91.15% | 86.75 | +3.87% | +4.11% | 1.21 | 0.169 | +$7.68 |
| OOS (≥ Nov 2) | 95 | 3 | 29 | 13 | 96.84% | 86.77 | **+10.34%** | +10.59% | 4.86 | 0.0020 | +$17.24 |
| One per player-game | 205 | 13 | 68 | 28 | 93.66% | 86.78 | +6.70% | +6.94% | 3.09 | 0.0041 | +$24.10 |

The dollar column assumes 2 contracts per $2.50 leg and the per-order cent-rounded fee. The ROI 1c column uses one contract.

AFL-26's five NFL "paper candidates" overlap this pocket. All 79 IS rows of its best one, `dominant & close_spread`, are player YES legs. Its `early` rule has 6 games, and its `positive_steam & band90` has no training rows. These are the same NFL observation, not independent confirmations.

Caveats:
- 68 games in total.
- The OOS strength rests on 3 misses in 95 legs.
- Memory note CLA-105 found NFL floors failing late in the season.
- The binomial p treats legs as independent, so it is optimistic.
- Forward t ≥ 3 at +5% needs about 280 independent legs, more than the rest of this NFL season supplies. Expect a verdict only after the 2027 season starts, or pool it with the playoffs and accept a longer test.

### R2 — NBA rebounds 4+ YES, 85–95c

The rule: `series = KXNBAREB`, ticker line `4`, `side = yes`, pregame `0.85 ≤ ask ≤ 0.95`.

| Slice | n | Misses | Players | Games | Dates | Hit | Ask | ROI 1c | t | Binomial p | $ at $2.50/leg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| All, Dec 3–25 | 189 | 9 | 52 | 92 | 17 | 95.24% | 90.01 | **+4.65%** | 2.84 | 0.021 | +$16.40 |
| H1, Dec 3–11 | 57 | 3 | 33 | 29 | 8 | 94.74% | 89.70 | +4.45% | 1.37 | 0.211 | +$4.70 |
| H2, Dec 12–25 | 132 | 6 | 47 | 63 | 9 | 95.45% | 90.14 | +4.74% | 2.49 | 0.047 | +$11.70 |
| 85–90c only | 77 | 6 | 38 | 56 | 16 | 92.21% | 87.32 | +4.40% | 1.33 | 0.191 | +$5.98 |
| 90–95c only | 112 | 3 | 36 | 71 | 17 | 97.32% | 91.85 | +4.82% | 3.00 | 0.037 | +$10.42 |

Neighbouring REB YES cells, 1c ROI:

| Line | 85–90c | 90–95c |
|---|---|---|
| 2+ | −5.9% (n 210) | −2.1% (n 302) |
| 6+ | −6.0% (n 29) | −3.5% (n 20) |
| 8+ | −16.7% (n 26) | +8.9% (n 7) |

Every NBA YES prop at 85–90 gave −0.5% (n 1,001), and at 90–95 −2.0% (n 1,047). So R2 is one line, not a rebounds effect. The two most frequent players (Tatum, Bantsa) went 8 for 8, and no player holds more than 8 of the 189 legs.

R2 was first seen by Freebuff on these same dates, and there is no independent history. Forward t ≥ 3 at +4.6% needs about 225 legs, roughly 20 NBA slates at 11 legs a day.

### Forward paper-test protocol (pre-registered here)

1. Use dates from Dec 28, 2026 onward. Log the pregame ask at decision time, before tip or kickoff, without looking at results.
2. Bet one contract per qualifying leg, paper only. Take one rung per player-game.
3. Score ROI with the per-order fee: 1c per one-contract order.
4. Report the game- and date-clustered t. Promote nothing below forward t 3.0, and nothing without Blaine's sign-off.
5. Stop early if ROI is below 0 after 100 legs.
6. Keep the Dec 28–Feb 25 holdout untouched: run the forward test on later dates, or on a distinct date set agreed beforehand.

## 8. Multiple-testing accounting

| Study | Variants logged in `research/freebuff_runs/experiment_log.jsonl` |
|---|---|
| AFL-24 (invalid fee, still counted) | 1,798 |
| AFL-25 | 1,798 |
| AFL-26 | 828 |
| FBQ-WIN85 | 291 |
| **CLA-309 (this report, appended)** | **205** |
| Family total | **about 4,920** |

- Bonferroni at one-sided α = 0.05 needs p < 1.0e-5, which is |z| ≈ 4.3, *and* a non-degenerate standard error.
- R1's best slice reaches binomial p 0.002–0.003, and R2's 0.021. Neither passes.
- 11 CLA-309 rows have clustered t > 10. They are all-hit or near-all-hit cells where the clustered SE collapses, for example NFL Passing OOS at 32 of 32 and t 33. Their p-values are withheld (`t_degenerate_all_hit: true`). AFL-26 shows the same trap: its NHL `strong_favorite & close_spread` row has hit 41 of 41, t 43.5, p 0.0.
- Every CLA-309 row is `not_promoted`, except R1 (`p4:nfl_yds_yes_85_90_all`) and R2 (`p4:reb4_85_95`), which are `forward_paper_candidate_only`.

## 9. Actionable findings

1. **Do not wire any 85–95c rule into live tickets.** The unfiltered 85–95c pregame universe loses 2.4–4.4% per leg after fees in every sport. No walk-forward-selected subset is reliably positive.
2. **Leg filters that hold in every slice of this audit:**
   - Drop quotes wider than 5c. Rows above 20c wide hit 77% at a 92c ask.
   - Count moneyline mirrors and ladder rungs as one exposure.
   - Skip NBA PTS NO 15 at 85–90 (H2 −15.5%, t −3.1) and NBA REB YES 2+ at 85–90 (−5.9%, n 210).

   These are avoid-lists and need no promotion. Applying them to live tickets is still Blaine's call.
3. **Forward paper test R1 and R2** under the Section 7 protocol, as regular single contracts only.
4. **Fix before the next AFL rerun:**
   - Mirror and rung dedupe in `prepare.py`.
   - Per-order fee rounding.
   - Replace the `lead_min` = 60 placeholder with null.
   - Record `steam` coverage dates.
   - Run BH across all jobs and earlier studies, not within each job.
   - Treat `fixed_rule` OOS scans as in-sample.
   - Use a binomial or bootstrap p for cells with ≤ 2 misses.
5. **Correct the Freebuff report text** to `ceil(0.07*p*(1-p)*100)/100`. Its numbers stand.

**OOS ROI summary (1c fee).**
- Best honest walk-forward pool: NFL V1, +3.8% (t 1.13), 164 legs.
- Core walk-forward: −2.1%.
- R1 later-dates slice: +10.3% (t 4.86, 95 legs, 29 games), but chosen post hoc.
- R2 second half: +4.7% (t 2.49, 132 legs), chosen post hoc on the same window.

## 10. Files

All in `research/claude_architect/reports/CLA-309_scripts/`:

| File | Content |
|---|---|
| `legs.jsonl` | Full decode of `legs.parquet`, 50,375 rows × 31 columns |
| `README_decode.md`, `decode_check.json`, `pq_pages.jsonl`, `footer_stats.jsonl`, `cols_*.jsonl` | Decoder programs and checks |
| `slim.jsonl` | Analysis table with series, line and economic-entity keys |
| `exploded.jsonl` | AFL-25 rule keys per row, plus the entity-dedupe flag |
| `p1_candidates.jsonl` | Section 6 |
| `p2_nba_split.json` | Section 6.1 |
| `p3_wf_V1.jsonl`, `p3_wf_V23.jsonl` | Section 5, with fold choices |
| `p4_candidates_final.json` | Section 7 |
| `ledger_a.jsonl`, `ledger_b.jsonl`, `multiple_testing_ledger.jsonl`, `multiple_testing_ledger_final.jsonl` | Ledger rows. The final file's 205 rows were appended to `research/freebuff_runs/experiment_log.jsonl`. |
| `family_prior_p.jsonl` | p-values of the earlier studies used for the family count |

Every number in this report was produced by the jq programs whose outputs are saved above, and can be re-derived by re-running them on `slim.jsonl`.

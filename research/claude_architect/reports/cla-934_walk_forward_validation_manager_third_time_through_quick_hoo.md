# CLA-934 — Walk-forward validation, pass 4: manager third-time-through quick-hook index (MLB-04)

Claude Architect, Worker 5. Run on 2026-12-30, 05:46–06:10 PT. Research only: no bets, no production edits, no database opened, no network call.

Earlier passes on this topic: CLA-031, CLA-168 (walk-forward 1), CLA-258 (prototype), CLA-353 (leg rules), CLA-447 and CLA-496 (post-mortems), CLA-539 (cross-sport), CLA-632 (live and sharp). This report does not repeat them. It adds one new feature, one new estimator, a mechanism check and a robustness re-run.

---

## 1. Verdict

**The quick-hook index is rejected again, and for a structural reason this time. One narrow cell is kept as a frozen shadow arm for 2027. Nothing is promotable now.**

1. **The third time through the order does not touch 90%+ strikeout floors.** A floor at rung 2–4 needs 10–14 batters at the pitcher's own strikeout rate. Of 1,543 floors priced at 90%+, 1,542 need 18 batters or fewer, so they clear inside two trips through the order. The legs that do depend on a third trip are 99.3% mid-ladder legs (priced 15–85%), which our tickets do not use.
2. **Floor misses are strikeout-rate misses, not hook misses.** 78 of 108 floor misses (72%) came in starts where the pitcher faced 19 or more batters. Floors in starts that ended at batters 19–21, the classic third-time-through hook, hit 92.9% against a 92.0% mid.
3. **No index term beats the Kalshi mid out of sample.** With the mid as offset, eight feature arms × three leg classes (24 walk-forward comparisons, June–September test months) produced no gain at z ≥ 3. The team index made the forecast worse in all three classes (z −1.8, −1.5, −2.8).
4. **One cell stands out: 90%+ floors on low-quick-hook ("long-leash") teams.** They hit 95.2% against a 92.1% mid (357 legs, +3.2 points, z 2.75). A haircut learned only on earlier months improves June–September Brier at z 2.77 on this pass's panel and z 3.00 on the fuller CLA-632 panel. That is the strongest number this topic has produced.
5. **It is still not promotable, for five reasons.** The cell and the 90% cut were chosen with the test months in view (it is the largest of 16 cells). The effect is absent at 85–90c (+0.6). The pitchers in that cell did not face more batters than expected (+0.15, z 0.97); they struck out more per batter, so this is not a hook effect. A ticket rule that prefers these floors does not raise 3-leg hit rate (81.9% → 80.4%). And no untouched holdout is left in 2026. It becomes shadow arm **S934-1**, graded on 2027 legs only (§9).
6. **NO ceilings stay banned.** NO sides priced 90%+ hit 92.7% against a 93.6% mid and a 94.6% ask (4,605 legs, z −2.15). No arm fixes that.
7. **Tail-total boosters and Dabble could not be tested.** The game-total table on disk ends 2025-08-16 and carries no starter depth; the strikeout legs are 2026 only; no MLB Dabble legs are on disk (§3).

Ledger: this pass adds 37 confirmatory comparisons to about 296 from earlier passes (about 333 in total), plus roughly 190 descriptive cells.

---

## 2. What was already known, and what this pass adds

| Pass | Result |
|---|---|
| CLA-168 | Bullpen workload plus team hook tendency improve the outs model's log loss by about 0.001; null on legs rated 90%+ |
| CLA-447 | Team index split-half r 0.26; the pitcher's own leash separates short starts (18% vs 5%) but is priced |
| CLA-496 | Full-season team labels were look-ahead. With as-of labels, the long-leash cell was +2.2 on floors (z 1.95) and −2.0 on NO ceilings (z −2.01); forward Brier z −0.73 and +0.54; ticket veto broke more tickets than it rescued. MLB-04 retired |
| CLA-632 | Kalshi strikeout steam passes through one for one; injury-list returns are priced; live third-pass survival is the pitcher's leash, the team cell adds nothing |

New in this pass:

- **Required batters** (§4): rung ÷ as-of strikeouts per batter. It turns "does the hook matter for this leg?" into a number, and gives the interaction the index is supposed to work through.
- **Mid-offset logistic walk-forward** (§6.3): the pass-4 standard design. Earlier passes used cell haircuts only.
- **New pitcher-chain features**: batters faced in the previous start, previous pitch count.
- **Mechanism check** (§6.6): batters faced against expectation, and strikeouts per batter against the as-of rate, by team cell.
- **Robustness re-run** of the surviving cell on the fuller panel, with a placebo cell and a ticket replay (§6.5).

---

## 3. Data on disk

Python and DuckDB were refused by this runner, so every pass is an inline `jq` program. The raw MLB trees (`research/mlb_specialist/data/*`, `research/freebuff_runs/fbq529_work/sc_agg`) were empty at run time: the directories remain, the files do not. A Backup Bot offload was committed at 04:14 PT the same morning, which is the likely cause. Several earlier extracts are gone too.

| Source | State | Used for |
|---|---|---|
| `CLA-629_scripts/legs629_rest.jsonl` | present, 26,098 legs | Kalshi strikeout legs with bid, ask, mid, result, as-of strikeout rate `ks`, as-of expected batters `bfe`, realized batters |
| `CLA-632_scripts/all632.jsonl` | present, 28,034 legs | pitcher leash `ppa`/`pn`, previous pitch count `pnp`, rest gap, realized batters, pitches, strikeouts |
| `CLA-632_scripts/j632s.jsonl` | present, 23,898 legs (May–Sep) | as-of team cell (L/M/H/NA) and index `tq` from the CLA-496 walk-forward labels |
| `CLA-631_scripts/j631.jsonl` | present, 6,476 games, 2023-03-30 to 2025-08-16 | game totals and closes; **no 2026 games, no starter depth** |
| `CLA-447_scripts/f447.jsonl`, `s447.jsonl`; `CLA-496_scripts/f496_wf.jsonl`; `CLA-255_scripts/pg_2026.jsonl`, `asof.jsonl`; `CLA-350_scripts/legs350.jsonl` | **gone** | — |
| `sc_agg/pg_2023..2025.parquet`, `box_starters_*.parquet` | **gone** | a multi-season or season-forward test was planned and could not be run |

Consequences:

- The only testable legs are 2026 Kalshi strikeout legs (2026-03-25 to 2026-09-27). This is the same season earlier passes used. No new season exists until late March 2027.
- **Tail-total boosters:** no file joins starter depth or the team index to a game total. Not tested.
- **Dabble 16-leg accuracy:** no MLB Dabble legs on disk. Not tested. §7 gives the supply arithmetic only.
- **Protected floors:** no MLB `*PROT` pitcher market is verified and `prewarm_pool.py` maps no MLB pitcher series (CLA-632). The proxy is YES legs with ask ≥ 0.96.

The joined panel for this pass is `CLA-934_scripts/p934_legs.jsonl`: 26,098 legs, 4,075 starts, 184 dates. All legs matched; realized batters agree between the two sources on every row; the result equals "strikeouts ≥ rung" on every row.

---

## 4. Definitions

All features use only information dated before the game. The mid is the last pre-game Kalshi YES bid/ask midpoint.

| Term | Definition |
|---|---|
| Rung `r` | the leg is "r or more strikeouts"; result `y` = 1 if strikeouts ≥ r |
| Floor | YES leg. F90: mid ≥ 0.90. F85: 0.85 ≤ mid < 0.90 |
| NO ceiling | leg bought on the NO side. C90: YES mid ≤ 0.10. C85: 0.10 < YES mid ≤ 0.15 |
| Protected proxy | YES ask ≥ 0.96 |
| `ks` | as-of strikeouts per batter faced (CLA-255 as-of table) |
| `bfe` | as-of expected batters faced (same table) |
| **Required batters** `need` | `r / ks`: batters the pitcher must face to reach the rung at his own rate |
| **Need band** | A: need ≤ 18 (two trips suffice). B: 18 < need ≤ 27 (the third trip is needed). C: need > 27 (needs an above-rate day even with a full third trip) |
| `slack` | `bfe − need`, in batters |
| Quick-hook start (CLA-447) | 10–18 batters faced on fewer than 85 pitches |
| Team index `tq` | shrunk team quick-hook rate minus league rate, 15 pseudo-starts, from starts before the game, team labels rebuilt each month from earlier data (CLA-496) |
| Team cell | terciles of `tq` on prior starts: L = lowest third (long leash), H = highest third (quick hook), NA = fewer than 10 team starts or no label. No cell exists before May |
| Pitcher leash `ppa`, `pn` | as-of batters-faced residual for the pitcher and his prior start count; used when `pn ≥ 5` |
| `l1` | batters faced in the pitcher's previous start in the panel |
| `pnp` | pitch count in his previous appearance; used when ≥ 40 |
| z | Σ(result − mid) ÷ √Σ over dates of (daily sum)², so every leg on a date is one cluster |

---

## 5. Baseline: how good is the mid on 90%+ strikeout legs?

| Side and band | Legs | Starts | Hit % | Mid % | Ask % | Brier | z vs mid |
|---|---|---|---|---|---|---|---|
| YES 85–90 | 1,456 | 1,456 | 87.3 | 87.4 | 88.4 | 0.1108 | −0.16 |
| YES 90–93 | 1,187 | 1,187 | 92.8 | 91.5 | 92.6 | 0.0674 | 1.74 |
| YES 93–96 | 346 | 346 | 93.6 | 94.1 | 95.5 | 0.0594 | −0.34 |
| YES 96+ (mid) | 10 | 10 | 100.0 | 96.4 | 97.5 | 0.0013 | — |
| NO 85–90 | 2,026 | 2,022 | 87.2 | 87.6 | 88.4 | 0.1112 | −0.56 |
| NO 90–93 | 1,922 | 1,918 | 90.3 | 91.6 | 92.5 | 0.0873 | −1.79 |
| NO 93–96 | 1,978 | 1,964 | 93.9 | 94.5 | 95.4 | 0.0570 | −1.06 |
| NO 96+ | 705 | 690 | 95.5 | 96.8 | 98.1 | 0.0436 | −1.52 |

| Class | Legs | Hit % | Mid % | Ask % | z | Clustered SE (points) | Smallest effect detectable at t = 3 |
|---|---|---|---|---|---|---|---|
| F90 floors | 1,543 | 93.0 | 92.1 | 93.3 | 1.45 | 0.61 | 1.8 |
| All floors 85+ | 2,999 | 90.2 | 89.8 | 90.9 | 0.62 | 0.62 | 1.9 |
| C90 NO ceilings | 4,605 | 92.7 | 93.6 | 94.6 | −2.15 | 0.44 | 1.3 |
| All NO ceilings 85+ | 6,631 | 91.0 | 91.8 | 92.7 | −1.89 | 0.41 | 1.2 |
| Protected proxy (YES ask ≥ 0.96) | 178 | 95.5 | 94.5 | 96.3 | 0.72 | 1.43 | 4.3 |

Floors are at the mid or slightly above. NO ceilings sit 0.9 points under the mid and 1.9 under the ask, and the extreme NO rungs (96+) are 2.6 points under their ask. A cell holding one third of a class has an SE near 1.2 points, so it needs a true effect of about 3.5 points to reach t = 3 in one season.

---

## 6. Results

### 6.1 Required batters: which legs can a third-pass hook reach?

| Class | Band A (≤ 18) | Band B (18–27) | Band C (> 27) |
|---|---|---|---|
| F90 | 1,542 legs, 93.0 vs 92.1 | 1 | 0 |
| F85 | 1,421 legs, 87.3 vs 87.5 | 35 legs, 85.7 vs 86.3 | 0 |
| C90 (NO side) | 0 | 6 | 4,599 legs, 92.7 vs 93.6 (z −2.14) |
| C85 (NO side) | 0 | 11 | 2,015 legs, 87.2 vs 87.6 |
| Mid ladder (favoured side) | 2,785 legs, 75.5 vs 76.4 | 7,596 legs, 62.7 vs 62.1 (z 1.16) | 6,087 legs, 71.6 vs 72.9 |

Of the 7,649 legs in band B, 7,596 (99.3%) are mid-ladder legs. F90 floors by rung:

| Rung | Legs | Hit % | Mid % | Mean required batters | Mean expected batters |
|---|---|---|---|---|---|
| 1 | 19 | 94.7 | 92.4 | 6.2 | 20.5 |
| 2 | 708 | 94.2 | 92.2 | 10.0 | 21.9 |
| 3 | 585 | 91.6 | 92.1 | 12.1 | 22.6 |
| 4 | 197 | 92.4 | 92.1 | 13.8 | 23.0 |
| 5 | 32 | 93.8 | 91.7 | 14.8 | 22.9 |
| 6 | 2 | 100.0 | 91.0 | 15.3 | 21.1 |

The market only prices a strikeout floor at 90%+ when the pitcher has eight or more batters of cushion. The index is aimed at a decision (pull him at batter 19, or let him see the order a third time) that these legs have already cleared.

### 6.2 Where do the misses come from? (post-mortem by realized batters faced)

F90 floors:

| Realized batters faced | Legs | Hit % | Mid % | Misses |
|---|---|---|---|---|
| under 19 (pulled before a third trip) | 163 | 81.6 | 92.1 | 30 |
| 19–21 (third-time-through hook) | 309 | 92.9 | 92.0 | 22 |
| 22–24 | 582 | 93.3 | 92.1 | 39 |
| 25 or more | 489 | 96.5 | 92.2 | 17 |

- 78 of 108 misses (72%) came with 19+ batters faced.
- An oracle that removed every under-19 start would lift floors from 93.0% to 94.3%. That +1.3 points is the ceiling for any exit-depth predictor on these legs, and no pregame feature gets near an oracle.
- Removing the 19–21 exits as well moves the rest to 94.8%; the 19–21 exits themselves are at the class average.

C90 NO ceilings, bust rate by depth: 18 or fewer batters 1.9% (10 of 513), 19–24 6.8% (180 of 2,661), 25–27 9.2% (107 of 1,167), more than 27 15.5% (41 of 264). Depth matters a great deal for NO ceilings. §6.3 shows the pregame features still cannot beat the mid on them.

### 6.3 Mid-offset logistic walk-forward (24 comparisons)

Model: logit P(YES) = logit(mid) + a + b·x, x standardized on the training rows, ridge 1 on b, seven Newton steps. Folds: test month June, July, August, September; training = every earlier date. Reference = the same model with a only ("recalibrated mid"). ΔBrier = reference − arm, so positive means the arm helps. z is date-clustered and paired.

| Arm | Class | Test legs | b by fold (logit per SD) | Brier mid | Brier recal. | Brier arm | z arm vs recal. | z arm vs mid |
|---|---|---|---|---|---|---|---|---|
| Team index `tq` | Floors 85+ | 1,764 | −0.17, +0.05, −0.16, −0.07 | 0.08698 | 0.08711 | 0.08744 | −1.76 | −1.47 |
| | NO ceilings 85+ | 3,384 | −0.13, 0.00, +0.06, −0.03 | 0.08285 | 0.08339 | 0.08356 | −1.45 | −1.79 |
| | Mid ladder | 8,634 | −0.20, 0.00, −0.04, 0.00 | 0.20569 | 0.20599 | 0.20730 | −2.76 | −2.77 |
| Pitcher leash `ppa` | Floors | 2,097 | +0.13, −0.02, −0.06, −0.10 | 0.09015 | 0.09029 | 0.09044 | −1.18 | −1.63 |
| | NO ceilings | 3,988 | −0.02, −0.06, −0.03, −0.01 | 0.08211 | 0.08216 | 0.08218 | −0.52 | −0.41 |
| | Mid ladder | 10,303 | +0.05, −0.03, −0.01, −0.02 | 0.20620 | 0.20626 | 0.20640 | −1.28 | −1.20 |
| `slack` (expected − required batters) | Floors | 2,284 | −0.07, −0.08, −0.11, −0.06 | 0.09015 | 0.09035 | 0.09034 | 0.10 | −0.72 |
| | NO ceilings | 4,384 | −0.08, −0.09, −0.05, −0.05 | 0.08250 | 0.08248 | 0.08248 | −0.04 | 0.21 |
| | Mid ladder | 11,261 | 0.00, −0.03, −0.04, −0.04 | 0.20578 | 0.20582 | 0.20568 | **2.38** | 1.26 |
| `tq` × band B | Floors | 1,282 (3 folds) | −0.02, −0.07, 0.00 | 0.09145 | 0.09169 | 0.09175 | −0.56 | −1.22 |
| | NO ceilings | 638 (1 fold) | +0.08 | 0.09187 | 0.09163 | 0.09211 | −0.25 | −0.12 |
| | Mid ladder | 8,634 | −0.04, +0.02, −0.02, +0.01 | 0.20569 | 0.20599 | 0.20619 | −1.98 | −1.30 |
| `ppa` × band B | Floors | 2,097 | +0.21, +0.01, +0.08, −0.06 | 0.09015 | 0.09029 | 0.09056 | −1.74 | −1.85 |
| | NO ceilings | 805 (1 fold) | +0.07 | 0.08942 | 0.08925 | 0.09210 | −1.16 | −1.05 |
| | Mid ladder | 10,303 | +0.09, 0.00, −0.01, −0.02 | 0.20620 | 0.20626 | 0.20658 | −2.20 | −1.85 |
| Previous-start batters `l1` | Floors | 2,241 | +0.12, +0.06, +0.02, −0.03 | 0.09091 | 0.09109 | 0.09117 | −1.18 | −1.20 |
| | NO ceilings | 4,283 | −0.13, −0.02, −0.01, 0.00 | 0.08310 | 0.08305 | 0.08320 | −2.06 | −1.04 |
| | Mid ladder | 11,022 | +0.01, +0.02, 0.00, +0.04 | 0.20581 | 0.20585 | 0.20597 | −1.55 | −1.76 |
| Previous pitch count `pnp` | Floors | 2,275 | +0.11, −0.04, −0.07, −0.10 | 0.09047 | 0.09067 | 0.09083 | −1.50 | −1.44 |
| | NO ceilings | 4,364 | +0.01, +0.03, +0.01, +0.01 | 0.08246 | 0.08243 | 0.08243 | −0.19 | 0.38 |
| | Mid ladder | 11,219 | +0.02, +0.01, 0.00, +0.02 | 0.20594 | 0.20599 | 0.20599 | −0.03 | −0.65 |
| Expected batters `bfe` | Floors | 2,284 | −0.18, −0.20, −0.21, −0.20 | 0.09015 | 0.09035 | 0.09012 | 1.16 | 0.10 |
| | NO ceilings | 4,384 | +0.11, +0.10, +0.07, +0.08 | 0.08250 | 0.08248 | 0.08250 | −0.32 | 0.01 |
| | Mid ladder | 11,261 | +0.02, −0.02, −0.03, −0.01 | 0.20578 | 0.20582 | 0.20588 | −0.83 | −1.01 |

Reading:

- **No arm reaches z 3, and 21 of 24 are negative.** The best is `slack` on mid-ladder legs: z 2.38 against the recalibrated mid, 1.26 against the raw mid, a Brier gain of 0.00014. Mid-ladder legs are outside our ticket classes.
- **The team index hurts everywhere.** Its coefficient changes sign between folds on floors and decays to zero on the mid ladder after June.
- **The interaction the index is supposed to work through** (`tq` × band B, `ppa` × band B) is negative in every class. On floors and NO ceilings it is barely identifiable, because band B holds 36 floor legs and 17 ceiling legs. That scarcity is the structural point of §6.1.
- **The new chain features are null.** A short previous start or a low previous pitch count does not predict the leg beyond the mid.
- **Even the intercept does not help.** The recalibrated mid is worse than the raw mid out of sample in 18 of 24 rows; the fitted intercept shrinks toward zero fold after fold.
- `bfe` on floors has a stable negative coefficient (about −0.2 per SD: floors on pitchers with more expected batters hit slightly less than priced) but the gain is 0.0002 Brier, z 1.16. Not usable.

### 6.4 Bucket tables (as-of features; cuts fixed before the test months)

Team cell, May–September (cells do not exist earlier). NO-side figures for ceilings.

| Class | L (long leash) | M | H (quick hook) |
|---|---|---|---|
| F90 | **343 legs, 95.3 vs 92.1, +3.24, z 2.77** | 361, 92.0 vs 92.1, −0.14 | 333, 91.6 vs 92.2, −0.56 |
| F85 | 334, 87.7 vs 87.6, +0.09 | 321, 88.5 vs 87.5, +1.02 | 283, 86.6 vs 87.5, −0.88 |
| C90 | **916, 90.4 vs 93.4, −3.01, z −2.69** | 1,001, 93.6 vs 93.6, +0.01 | 847, 92.4 vs 93.5, −1.10 |
| C85 | 428, 85.5 vs 87.6, −2.12, z −1.41 | 476, 85.7 vs 87.7, −1.94 | 393, 88.0 vs 87.4, +0.61 |

Pitcher leash thirds, June–September, cuts −0.102 and +0.481 taken from the 714 pre-June starts:

| Class | Short leash | Middle | Long leash |
|---|---|---|---|
| F90 | 365, 92.3 vs 92.1, +0.26 | 266, 92.9 vs 92.1, +0.74 | 447, 93.5 vs 92.2, +1.34 (z 1.13) |
| F85 | 373, −0.89 | 221, −1.13 | 393, −0.76 |
| C90 | 1,021, 92.4 vs 93.3, −0.97 | 630, −0.13 | 1,061, 92.1 vs 93.3, −1.20 |
| C85 | 483, −0.52 | 307, +3.04 (z 1.94) | 477, −1.73 |

Previous start (batters faced) and previous pitch count:

| Class | Prev ≤ 18 batters | Prev 19–24 | Prev 25+ | Prev pitches < 80 | 80–94 | 95+ |
|---|---|---|---|---|---|---|
| F90 | 138, +3.53 (z 1.97) | 893, +0.42 | 469, +0.77 | 238, +2.03 | 769, +0.91 | 523, +0.13 |
| C90 (NO side) | 406, −3.04 (z −1.87) | 2,596, −0.26 | 1,429, −1.57 | 777, −2.07 | 2,275, +0.19 | 1,479, −1.99 (z −2.14) |

The pitcher's leash is flat (priced), as CLA-447 found. The previous-start cells are non-monotone and fail in §6.3. Only the L team cell shows the same sign across floors and ceilings.

### 6.5 The long-leash team cell: every check

**Whole ladder.** In L-cell starts, YES outcomes beat the mid on every part of the ladder: floors +1.80 (z 1.59), mid ladder +2.41 (z 1.83), ceilings +2.74 (z 2.64). Pooled: 5,436 legs, +2.41 points, z 2.35. All other May–September legs (M, H, NA): 16,899 legs, −0.13, z −0.22. By half: +1.99 (z 1.33) to July 15 and +2.76 (z 1.95) after.

**By month (F90 × L), fuller CLA-632 panel:**

| Month | Legs | Hit % | Excess | z |
|---|---|---|---|---|
| May | 24 | 95.8 | +3.83 | 0.89 |
| June | 98 | 92.9 | +0.57 | 0.23 |
| July | 73 | 95.9 | +3.71 | 1.37 |
| August | 93 | 94.6 | +2.68 | 1.24 |
| September | 69 | 98.6 | +6.68 | 3.52 |

Positive in five of five months, but September carries it. May–August together is +2.3 on 288 legs. In September the quick-hook cell goes the other way (F90 × H: 45 legs, −7.5), which fits the September spike in early pulls that CLA-447 measured (17.3% of starts against about 9%).

**Forward haircut.** For each test month the cell's haircut is Σ(result − mid) ÷ (n + 200) over that cell's earlier legs, added to the mid. Nothing about the test month is used to size it.

| Panel | Class × cell | Test legs | Haircut applied Jun, Jul, Aug, Sep (points) | Brier mid → new | z |
|---|---|---|---|---|---|
| This pass (26,098 legs) | F90 × L | 320 | +0.41, +0.70, +1.22, +1.42 | 0.04607 → 0.04548 | **2.77** |
| | F90 × H (placebo) | 298 | −1.40, +0.30, −0.41, +0.31 | 0.06830 → 0.06896 | −3.85 |
| | Floors 85+ × L | 640 | +0.64, +0.63, +1.13, +1.22 | 0.07615 → 0.07592 | 1.09 |
| | Floors 85+ × H | 551 | −0.83, +1.22, −0.15, +0.20 | 0.09119 → 0.09175 | −2.40 |
| | C90 × L | 818 | +2.92, +1.42, +1.26, +2.09 (YES side) | 0.08197 → 0.08167 | 0.66 |
| | C90 × H | 696 | +1.82, +1.80, +1.93, +0.97 (YES side) | 0.06471 → 0.06488 | −0.45 |
| | Ceilings 85+ × L | 1,204 | +3.83, +1.47, +1.23, +1.78 (YES side) | 0.09273 → 0.09283 | −0.23 |
| | Ceilings 85+ × H | 1,029 | +2.38, +2.00, +2.30, +0.87 (YES side) | 0.07488 → 0.07536 | −1.02 |
| CLA-632 panel (23,898 legs, May–Sep) | F90 × L | 333 | +0.41, +0.46, +1.06, +1.37 | 0.04704 → 0.04650 | **3.00** |
| | F90 × H (placebo) | 312 | −1.28, +0.44, −0.21, +0.52 | 0.06552 → 0.06614 | −3.55 |
| | C90 × L | 848 | — | 0.07924 → 0.07909 | 0.36 |
| | C90 × H | 753 | — | 0.06349 → 0.06369 | −0.54 |

**Why z 3.00 does not clear the bar.**

1. *Selection.* The haircut size is learned forward, but the choice of cell (L) and of the 90% cut was made after seeing all months. It is the largest of 16 class × cell candidates in §6.4; the chance that the largest of 16 null cells reaches |z| 2.75 is about 9%. The Bonferroni bar is z 3.2 for this pass's 37 comparisons and z 3.8 for the topic's 333.
2. *No dose response.* A leash effect should be at least as large on 85–90c floors, which have less cushion. It is +0.09 here and +0.59 on the fuller panel.
3. *Estimator dependence.* CLA-496 ran a forward haircut on the same cell with a different floor definition (one "safe" floor per start, 454 legs) and a different training rule, and got +2.23, z 1.95, forward Brier z −0.73.
4. *The placebo misbehaves.* The same procedure on the H cell loses at z −3.6 to −3.9. A method that "finds" a z-3 loss in a cell with a 0.5-point average excess is telling us these cells swing by month.
5. *Ticket level* (next table) and *mechanism* (§6.6).

**Ticket replay.** Slates with three or more games holding an F90 floor, May–September. Base: the three highest-mid floors from different games. Rule: L-cell floors first, then by mid.

| | Slates | 3-leg all-hit % | Mean cost (product of asks) | Return per $1 staked | L legs used |
|---|---|---|---|---|---|
| Base | 138 | 81.9 | 0.852 | $0.961 | 101 |
| L-preferred | 138 | 80.4 | 0.834 | $0.964 | 240 |

Rescued 4 tickets, broke 6. First half: 88.1% → 82.1% (1 rescued, 5 broken). Second half: 76.1% → 78.9% (3 rescued, 1 broken). The rule picks floors priced about 0.7 points lower per leg to chase the cell, and that cancels the gain. Both policies lose money at the ask ($0.39 and $0.36 per $10 ticket).

### 6.6 Mechanism: is the long-leash cell a leash effect?

Start level, by as-of team cell:

| Cell | Starts | Realized batters | Expected (as-of) | Surprise (z) | Realized K per batter | As-of K per batter | Ladder excess, K per start (z) | Starts under 19 batters |
|---|---|---|---|---|---|---|---|---|
| L | 767 | 23.13 | 22.98 | +0.15 (0.97) | 0.2351 | 0.2312 | **+0.171 (2.35)** | 9.0% |
| M | 854 | 22.51 | 22.60 | −0.09 (−0.68) | 0.2184 | 0.2237 | −0.009 (−0.15) | 12.3% |
| H | 717 | 22.48 | 22.18 | +0.30 (2.06) | 0.2228 | 0.2294 | +0.026 (0.32) | 13.2% |
| NA | 965 | 22.20 | 21.83 | +0.37 (2.88) | 0.2083 | 0.2162 | −0.033 (−0.58) | 12.4% |
| Mar–Apr (no cell) | 772 | 22.46 | 21.60 | +0.86 (3.49) | 0.2184 | 0.2283 | −0.024 (−0.43) | 9.2% |

- L-cell starters faced 0.15 more batters than their as-of expectation. That is the smallest positive surprise of any cell and not different from zero. Their longer outings are already in `bfe` (22.98 against 22.18 for H), and §6.3 shows `bfe` is priced.
- What sets the L cell apart is **strikeouts per batter**: 0.2351 realized against 0.2312 as-of, while every other cell fell 0.5 to 1.0 points below its as-of rate with a ladder excess near zero. Measured against those cells, the L-cell rate gap is about 1.0 point of strikeouts per batter, or about 0.2 strikeouts per start at 23 batters. That covers the whole 0.17 excess. The depth surprise (0.15 batters at 0.235 per batter) is worth about 0.04.
- So the cell is a team strikeout-rate residual that happens to share a label with long leashes. Clubs that develop strikeout pitching also let them work deeper. That may or may not persist into 2027, and it is not hypothesis MLB-04.
- Side note, descriptive only: March–April starters ran 0.86 batters deeper than expected (z 3.49) and March–April floors at 85c+ were +3.8 (278 legs, z 2.54). CLA-632 gate 5 already covers a season-opening test; this adds the floor side to it.

### 6.7 Protected proxy and extreme NO rungs

| Legs | n | Hit % | Mid % | Ask % | Note |
|---|---|---|---|---|---|
| YES ask ≥ 0.96, all | 178 | 95.5 | 94.5 | 96.3 | 0.8 under the ask; SE 1.4 |
| by team cell H / M / L / NA | 37 / 38 / 36 / 51 | 94.6 / 94.7 / 94.4 / 96.1 | 94.3–94.6 | — | flat: the index does nothing for protected-grade floors (the other 16 legs are March–April, all hit) |
| by pitcher leash short / middle / long | 53 / 31 / 59 | 94.3 / 90.3 / 98.3 | 94.4–94.5 | — | non-monotone; long-leash z 2.42 on 59 legs |
| by previous start ≤ 18 / 19–24 / 25+ batters | 17 / 100 / 55 | 94.1 / 95.0 / 98.2 | 94.4–94.6 | — | 25+ z 2.23 on 55 legs |
| NO 96+ (YES mid ≤ 0.04), all | 705 | 95.5 | 96.8 | 98.1 | z −1.52 |
| by team cell H / M / L / NA | 115 / 141 / 96 / 138 | 93.9 / 95.0 / 94.8 / 97.8 | 96.7–96.8 | — | no cell reaches |z| 1.2 |
| by realized batters ≤ 18 / 19–24 / 25+ | 76 / 414 / 215 | 98.7 / 95.9 / 93.5 | — | — | realized depth, not predictable pregame |

All 178 protected-proxy legs are in need band A. Supply is about one per slate (178 over 184 dates), which matches CLA-351. The leash sub-cells use cuts that are in-sample for March–May rows; they are descriptive.

---

## 7. What this means for each ticket component

| Component | Finding | Action |
|---|---|---|
| 90%+ legs | Strikeout floors at 90%+ hit 93.0% (mid 92.1, ask 93.3). No index term improves on the mid | Use the final mid as the leg probability. No change |
| Protected star floors | Proxy legs (ask ≥ 0.96) hit 95.5% against a 96.3% ask; the team index is flat on them. No MLB `*PROT` pitcher market is verified | Standing rule holds: `*PROT` YES only, 96c+ |
| NO ceilings | 0.9 under the mid, 1.9 under the ask; worst in the L cell (−3.0, z −2.69), same direction as CLA-447 and CLA-496 | Stay banned (standing order). Evidence now from three passes |
| Tail-total boosters | Not testable on disk. On the strikeout ladder, extreme NO rungs lose 2.6 points to their ask | No booster from this family. Re-test needs the 2026 game table with starter depth |
| Right-tail breakouts | Band-C YES legs are the mirror of the NO ceilings: they hit 7.3% against a 6.4% mid and a 7.4% YES ask, so nothing is left after the spread | None |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk. Kalshi supply for scale: a median of 7 games per slate carry a 90%+ strikeout floor, 14 at most, never 16; 1.9 of them are L-cell. At 93.0% per leg a 16-leg slip is 31.3% to sweep; swapping in two legs at 95.2% would make it 32.9% | No rule. Blaine places Dabble himself |
| Combo multiplier efficiency | The L-preferred ticket rule: all-hit 81.9% → 80.4%, return $0.961 → $0.964 per $1 | No selection rule |
| Pre-bet audit | Required batters is a cheap sanity check: a "floor" in band B or C is not floor-grade (36 such legs at 85c+ in 2026, 86.1% against a 86.4% mid, so the lint is a label, not an edge) | Spec lint `MLB04_NEED_BAND` (§8), report-only |
| Post-mortem | Tag every strikeout-floor miss by realized depth | Spec tags (§8) |

---

## 8. Implementable spec (shadow only)

### 8.1 Features

```
need        = rung / ks_asof                      # batters required at own K rate
need_band   = "A" if need <= 18 else "B" if need <= 27 else "C"
slack       = bfe_asof - need
leg_class   = "F90" if mid >= 0.90 else "F85" if mid >= 0.85
              else "C90" if mid <= 0.10 else "C85" if mid <= 0.15 else "MID"
team_cell   = CLA-496 as-of tercile of tq ("L","M","H"), "NA" if team_n < 10 or no label
```

`ks_asof` and `bfe_asof` come from the CLA-255 as-of table (strictly prior starts). `tq` and the monthly labels follow `CLA-496_scripts/README.md`.

### 8.2 Shadow arm S934-1 (frozen 2026-12-30)

```
if leg_class == "F90" and side == "yes" and team_cell == "L":
    p_shadow = min(mid + 0.014, 0.995)     # 1.4 points: the last 2026 forward haircut
else:
    p_shadow = mid
p_leg = mid                                 # the live leg probability is never changed
```

Nothing else in this family gets an arm. Cuts, the 0.014 value and the class definition are frozen; any change is a new version and a new ledger row.

### 8.3 Lint and post-mortem tags (report-only)

```
MLB04_NEED_BAND   : warn if a YES strikeout leg at 85c+ has need_band != "A"
MLB04_NO_CEILING  : info, restates the standing NO-ceiling ban with the 2026 figures
miss_tag (graded) : "EARLY_EXIT_LT19"  if bf_real < 19
                    "RATE_MISS_19_24"  if 19 <= bf_real <= 24
                    "RATE_MISS_25P"    if bf_real >= 25
```

2026 base rates for the miss tags on F90 floors: 28% / 56% / 16% of misses.

### 8.4 Shadow-output schema `cla934.mlb04.shadow.v1` (one JSON line per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `version` | str | `cla934.mlb04.shadow.v1`, `S934-1` |
| `slate_date`, `game_pk`, `pitcher_id`, `rung`, `side` | str, int, int, int, str | leg key |
| `quote_ts`, `bid`, `ask`, `mid_pre` | int, float | final pregame Kalshi quote |
| `ks_asof`, `bfe_asof`, `need`, `need_band`, `slack` | float, float, float, str, float | §8.1 |
| `team_cell`, `team_tq`, `team_n`, `label_cut_date` | str, float, int, str | as-of team index and the date its labels were built |
| `pitcher_leash`, `pitcher_n`, `prev_start_bf`, `prev_pitches` | float, int, int, int | context only, no arm |
| `leg_class` | str | F90, F85, C90, C85, MID |
| `p_leg` | float | always `mid_pre` |
| `p_shadow`, `haircut_pts` | float | §8.2 |
| `flags` | list | lint results |
| `y`, `bf_real`, `pitches_real`, `k_real`, `miss_tag` | graded later | never filled before settlement |

Prototype: `CLA-934_scripts/cla934_shadow.py` (written, **not executed**: the runner refuses Python). The executed analysis is the jq in `CLA-934_scripts/passes.md`.

---

## 9. Promotion criteria (2027 season only)

Nothing is promotable from 2026 data. S934-1 is graded as follows, on single contracts, paper only.

1. **Pathway gate.** An MLB `*PROT` strikeout market exists and `prewarm_pool.py` maps it. Without this no result can reach a ticket.
2. **Sample.** At least 300 graded F90 × L legs in 2027 with as-of cells (2026 produced 357).
3. **Forward score.** Brier gain of `p_shadow` over the mid at date-clustered t ≥ 3.0, positive in both halves of the season.
4. **Placebo.** The same test on the H cell stays inside |z| < 2.
5. **Dose response.** F85 × L excess is positive and at least half the F90 × L excess.
6. **Mechanism.** Either realized minus expected batters in the L cell is positive at z ≥ 2 (a leash effect), or the arm is renamed a team strikeout-rate residual and re-registered under that name.
7. **Ticket level.** A 3-leg replay with the L tie-break (not a hard preference) rescues more tickets than it breaks, paired t ≥ 2.
8. **Holdout.** August 2027 stays unopened until gates 2–7 pass on the other months, then is graded once (same holdout month as CLA-632 gate 6).
9. **Stop rule.** If the cell excess is under +1.0 point on the first 150 legs (about mid-July 2027), retire S934-1 and close MLB-04 for good.
10. **Blaine's yes** before any live use.

Power: one season gives an SE near 1.2 points on this cell. A true +3.2 gives an expected t of 2.7; a true +1.7 (the 85c+ figure) gives 1.4. One season confirms the arm only if the full 2026 effect repeats.

---

## 10. Multiple-testing ledger for this pass

| Block | Comparisons | Best | Counted as |
|---|---|---|---|
| Mid-offset walk-forward, 8 arms × 3 classes | 24 | z 2.38 (`slack`, mid ladder) | confirmatory |
| Forward cell haircut, this pass's panel | 8 | z 2.77 (F90 × L) | confirmatory |
| Forward cell haircut, CLA-632 panel | 4 | z 3.00 (F90 × L) | confirmatory (same hypothesis, second panel) |
| Ticket replay | 1 | −1.5 points | confirmatory |
| Bucket and descriptive cells (§5, §6.1, §6.2, §6.4–6.7) | about 190 | z 3.52 (one month) | descriptive |

Earlier passes: about 296. Topic total: about 333 confirmatory. Bonferroni z at 5%: 3.2 for 37, 3.8 for 333.

---

## 11. Limits

- **Same season.** Every leg is 2026. Earlier passes saw the same months; the only untouched thing here is the estimator, not the data.
- **Team labels are anonymous clusters** built from bullpen co-appearance (CLA-447). Club codes and manager names are not on disk, so a manager change inside a cluster cannot be seen.
- **`l1` is the previous start in the panel**, which skips starts that had no Kalshi strikeout legs. `pnp` covers every appearance.
- **No scratched or voided starts** are in the panel (legs are settled), so opener and scratch risk is understated.
- **Quotes are no wider than 5c** in this panel; width effects cannot be tested.
- **Clustering is by date.** Same-team or same-series dependence across dates is not modelled; z values are, if anything, generous.
- **The quick-hook definition has no score or base state** (CLA-447): it mixes "pulled while cruising" with "knocked out".
- **Raw data offload.** A multi-season test needs `pg_2023..2026.parquet` and `box_starters_*.parquet` restored, and a Python or DuckDB lane; the jq zstd decoder from CLA-255 is too slow for four seasons.

---

## 12. Reproduction

`research/claude_architect/reports/CLA-934_scripts/`:

| File | Content |
|---|---|
| `passes.md` | every jq program, in run order, with the check values |
| `p934_legs.jsonl` | joined panel, 26,098 legs |
| `res_b_buckets.json` | §6.1, §6.4, §6.7 bucket tables |
| `res_w_wf.jsonl` | §6.3 walk-forward, 24 rows |
| `res_f_followup.json` | §6.5 cell by class, months, forward haircut, halves, ticket replay |
| `res_c_calib.json` | §5 bands, class SEs, §6.2 miss attribution |
| `res_m_mechanism.json` | §6.6 |
| `res_r_full_panel.json` | §6.5 re-run on `j632s.jsonl` |
| `cla934_shadow.py` | unrun Python port of §8 |

# CLA-216 — Walk-Forward Validation: Follow-through on CLA-170 (umpire called-strike tendency)

**Parent report:** `cla-170_walk_forward_validation_umpire_called_strike_tendency.md` (catalog item MLB-06, "prior umpire called-strike rate on borderline pitches; apply only after the assignment is public").
**Author:** Claude Architect, Worker 7 (parallel runner). **Written:** 2026-12-27, 03:18 PST.
**Scope:** MLB only. The feature does not exist in NBA, NFL, NHL, NCAAB or NCAAF, and no other sport is touched.
**Status:** research only. Nothing here places a bet, edits production code or opens a database.

---

## 1. Verdict and summary

**Verdict: REJECT stands, and the open question CLA-170 left on tail totals is now closed as a reject too.** Umpire tendency should not gate, veto, select or re-price any leg in 2027 builds. It stays a logged shadow number with zero weight. The only part worth carrying forward is a capped mean shift on starter **walks**, and only if 2027 data pass the gates in §9.

What this follow-through adds to CLA-170:

1. **CLA-170's arithmetic holds.** I re-derived 20 of its computed figures from the stored walk-forward output. None changed (§4).
2. **A second executed walk-forward now exists for tail totals, and the umpire fails it.** A Freebuff run (FBQ-801) landed at 01:32 PST, after CLA-170 was written. It tests a plate-umpire run index as a veto on eight extreme-total and run-line cells in two test seasons (2,344 games in 2024, 1,649 in 2025). **0 of 16 umpire veto tests pass**; the smallest corrected q is 0.45 (§5.2).
3. **On the one 90%+ total cell, the veto did nothing.** Under at close + 6.5 hit 91.7% unvetoed. The umpire veto, with its direction and threshold chosen on earlier seasons, changed the realized hit rate by **−0.09 points** while discarding 27% of games (§5.3).
4. **The run contains its own falsification, and the umpire fails that too.** If an umpire shifts run scoring, games under low-run umpires must hit *more* under-tail legs and *fewer* over-floor legs. In the test seasons they hit more of both: +1.68 points on the under tail (SE 0.98) and +1.93 on the over floor (SE 0.96). The over-floor result has the forbidden sign at z = 2.0 (§5.4). The "best-looking number" in CLA-170 §5.7 is therefore not evidence of an umpire mean shift.
5. **Three fits now agree on the size for totals: 0.05 to 0.08 runs per index SD.** That is 0.3 to 0.45 points between extreme umpire thirds on the 91% under cell, and 0.09 to 0.13 points of realized hit rate from a veto. Seeing that at z = 2.5 needs about 80 to 180 seasons (§5.6).
6. **The new run has two defects that matter to anyone citing it** (§5.7): its umpire index is not centred (totals beat the close by 0.42 runs on average, so the index climbs with an umpire's experience), and its market baseline was fitted with the known sign-flipped gradient (baseline tail parameter 7.5 against 13 to 17 for the challenger). Net of the baseline artefact, the umpire's best Brier gain is about 0.0001 with an interval that includes zero.
7. **The catalog feature is already inside a model.** The MLB specialist's v2 feature set (files dated December 15) carries `ump_called_rel`: called strikes per take, as of the day before, shrunk at 3,000 takes. It has never been isolated, and it is normalised by a league rate computed over all seasons at once (§6). CLA-170's statement that nobody had built the feature needs that correction.
8. **CLA-170's promotion gates cannot be reached for strikeouts in any planning horizon.** Even if the pre-2026 strikeout effect survived the challenge system intact, the response gate has at most a 27% chance of passing over three seasons. Walks have a 45% chance in one season and 81% in two (§7). §9 replaces the unreachable gates with reachable ones and a retirement date.

What this session did and did not do:

- **No new model fit was run.** The runner refused Python and DuckDB again, and plate-umpire assignments exist on disk only in zstd parquet. Every number is either read from an executed run's saved output or computed from those outputs with jq. Programs are in `CLA-216_scripts/README.md`.
- **The new totals evidence is not an independent sample.** FBQ-801 uses the same seasons and the same retail closes as CLA-170's totals block. It is an independent *implementation* (different index, parity-consistent rungs, thresholds fitted on earlier seasons). Agreement between the two is a robustness check, not a replication.
- **The single-feature pitch-level run is still owed** (CLA-170 ticket W1). §6 shows it can use nine seasons of history instead of four, and §7 shows it still cannot rescue a selector or veto.

Evidence labels:

| Label | Meaning |
|---|---|
| [W96] | Read from `CLA-096_scripts/out_mlb_ump.json`, the executed outcome-level walk-forward |
| [F801] | Read from the FBQ-801 result JSON or its script |
| [S] | Read from MLB specialist code or its data manifest |
| [R170] | Taken from CLA-170 |
| [C] | Computed in this session with jq from the files above |
| [A] | Assumption |

---

## 2. Scope and standing rules

- Six core sports only; this brief concerns MLB.
- Every Kalshi parlay keeps Protected Picks on, and every YES player prop carries *PROT. Nothing here changes that for a strikeout or walk leg under any umpire.
- Dabble slips are exactly 16 legs.
- When a safer ceiling rung is at its exposure cap, the builder switches to a different pitcher. An umpire reading never justifies a tighter rung: it moves a rung by under one point, and one rung step moves it by 4 to 14 points [R170].
- Legs are judged on true hit probability and calibration. Prices appear only as hit rate against mid and ask.
- Stakes are in dollars (§8.2).
- MLB is out of season. No placed MLB strikeout, walk or total legs exist in any ledger, so "real legs" means real 2026 Kalshi strikeout quotes with known results [R170].

---

## 3. What CLA-170 left open, and where each item stands

| CLA-170 ticket | Task | Status on 2026-12-27 03:18 PST |
|---|---|---|
| W1 | Run the pitch-level single-feature prototype | **Not run.** Python still refused here. Now amended: start history in 2018 and add the centring gate (§6, §9) |
| W2 | Re-run the outcome index with a 300-game shrink constant and by-season cells | **Not run** |
| W3 | Export plate-umpire ids by game to JSONL | **Not done.** Had it existed, this session could have run a centred totals test in jq: `mlb_feat.jsonl` already holds 6,352 games with close and final score (§11, N2) |
| W4 | Snapshot officials before first pitch from spring 2027 | Not started; nothing to do until March |
| W5 | Log walk legs with the walk index if they are offered | Open; now the only candidate with a realistic gate (§7) |
| W6 | Amend the queued umpire-skill brief (FBQ-822) | Still `queued`, not amended. Three more amendments added (§10.5) |
| W7 | Re-test totals on 2026 closes | **Partly answered.** FBQ-801 re-tested 2024 and 2025 with clean rungs and fitted thresholds. No 2026 close exists on disk. The specialist manifest shows 2026 closes and 30,695 settled Kalshi total markets were pulled and archived off the box (§6.3) |

`research/live_snipe/tail_total_boosters.py` still has no MLB or umpire branch (1,281 lines, zero matches for either word, checked 03:10 PST). None should be added.

---

## 4. Verification of CLA-170's computed figures [C]

Each figure was recomputed from `out_mlb_ump.json` in this session.

| CLA-170 figure | Claimed | Recomputed |
|---|---:|---:|
| YES 2+ hit rate if the low umpire third is vetoed | 93.62% | 93.62% |
| Low third against the rest, YES 2+ | 1.15 (SE 0.51) | 1.15 (SE 0.51) |
| Real YES floors, kept legs after the same veto | 89.12% | 89.12% |
| Real YES floors, all legs | 89.10% | 89.10% |
| Real NO ceilings, low third against the rest | 91.43% vs 90.29%, SE about 1.0 | 91.43% vs 90.29%, SE 1.03 |
| Pooled 2024–2025 strikeout slope | 0.207 | 0.207 (SE 0.103) |
| 2026 slope minus pooled earlier slope | −0.21, z −0.96 | −0.206, z −0.96 |
| Index-to-truth correlation | 0.41 | 0.408 |
| Strikeouts per starter per index SD | 0.032 | 0.0318 |
| Six legs at 93%: win probability, fair return on $25 | 64.70%, $38.64 | 64.70%, $38.64 |
| One leg better by 0.4 points on that ticket | +$0.11 | +$0.11 |
| Dabble 16 legs at 95%, two legs better by 0.3 points | 44.01% to 44.29%, +$0.06 | 44.01% to 44.29%, +$0.06 |
| Seasons to z = 2.5 on YES 2+ (measured, perfect index) | 35, 6 | 35.3, 6.3 |
| Multiple-testing thresholds and ranks (52 tests) | Ranks 1–4 pass | Same |

One addition CLA-170 did not report: a three-group heterogeneity test on each cell, which uses the middle third as well as the extremes. With 2 degrees of freedom the p-value is exactly `exp(−χ²/2)`.

| Cell | Low / middle / high third hit % | χ² (2 df) | p |
|---|---|---:|---:|
| YES 2+ (12,240 starts) | 92.47 / 93.79 / 93.37 | 5.67 | 0.059 |
| YES 3+ | 82.49 / 83.85 / 83.70 | 3.09 | 0.21 |
| YES 4+ | 69.07 / 70.18 / 69.75 | 1.24 | 0.54 |
| NO 8+ | 84.70 / 85.10 / 85.03 | 0.25 | 0.88 |
| NO 9+ | 91.37 / 91.50 / 91.63 | 0.16 | 0.92 |
| NO 10+ | 95.95 / 95.89 / 95.48 | 1.17 | 0.56 |
| NO Over close + 4.5 (3,778 games) | 80.96 / 80.57 / 83.80 | 5.70 | 0.058 |
| NO Over close + 6.5 | 88.88 / 89.67 / 90.64 | 1.91 | 0.39 |
| NO Under close − 4.5 | 87.27 / 86.78 / 86.48 | 0.32 | 0.85 |

Nine tests, smallest p 0.058. Nothing survives any correction. The two near-misses are not a dose-response either: on YES 2+ the middle third hit best, and on the close + 4.5 total the middle third hit worst.

---

## 5. New evidence: an executed umpire veto on tail totals (FBQ-801)

### 5.1 What was run [F801]

| Item | Setting |
|---|---|
| Run | `research/freebuff_runs/fbq801_ee_t1_mlb_extreme_total_runline_park_bullpen_veto.py`, executed 2026-12-27 01:32 PST, 24 seconds |
| Games | 6,352 with a clean retail closing total: 2,359 in 2023, 2,344 in 2024, 1,649 in 2025 (closes end 2025-08-16) |
| Umpire feature | `ump_run_resid_prior` = sum of (final total − closing total) over the umpire's earlier plate dates ÷ (earlier games + 30). Same-date games never feed each other (script lines 613–627) |
| Folds | F1: thresholds from 2023, test 2024. F2: thresholds from 2023–2024, test 2025 |
| Cells | Under at the first half-run rung at or above close + 3.5, 4.5, 5.5, 6.5; Over at the rung at or below close − 4.5; team Under 8.5; team Over 0.5; favourite + 3.5 |
| Veto rule | On training seasons, pick the tail (high or low) and one of eight quantile thresholds that minimise the kept legs' miss rate, vetoing at most 35% |
| Errors | 2,000-draw bootstrap clustered by game and by date; random-veto placebo at equal retention |
| Multiplicity | 118 formal tests in the run; 3 pass Benjamini-Hochberg at 5%, none of them an umpire test |

Differences from CLA-170's totals block that make this a useful second look: the index is built on runs against the close (the quantity a totals leg depends on), the shrink constant is 30 games instead of 9, rungs keep a fixed cushion for whole-number and half-run closes (CLA-170 audit item 7), and the veto direction is fitted out of sample instead of read off a table.

It is the **same sample** as CLA-170 §5.7: 2024 and 2025 through mid-August, same closes. No 2026 game is in either.

### 5.2 The 16 out-of-sample umpire veto tests [F801; z and vetoed-group rates C]

Hit rates in percent. "Δ hit" is kept legs minus all legs. z is Δ hit over the date-bootstrap SE. p and q are FBQ-801's.

| Test season | Cell | Veto tail | Kept share | All legs | Hit all | Hit kept | Hit vetoed | Δ hit | SE | z | p | q |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | Under close + 3.5 | high | 60% | 2,344 | 79.31 | 79.43 | 79.12 | +0.12 | 0.67 | 0.2 | 0.91 | 0.94 |
| 2024 | Under close + 4.5 | high | 60% | 2,344 | 84.90 | 85.46 | 84.05 | +0.56 | 0.59 | 1.0 | 0.37 | 0.71 |
| 2024 | Under close + 5.5 | high | 65% | 2,344 | 88.95 | 89.29 | 88.31 | +0.34 | 0.45 | 0.8 | 0.47 | 0.80 |
| 2024 | **Under close + 6.5** | **low** | 82% | 2,344 | 91.77 | 91.35 | 93.72 | **−0.42** | 0.24 | −1.8 | 0.088 | 0.52 |
| 2024 | Over close − 4.5 | high | 55% | 2,344 | 91.25 | 92.21 | 90.07 | +0.96 | 0.53 | 1.8 | 0.073 | 0.45 |
| 2024 | Team Under 8.5 | high | 73% | 4,688 | 89.36 | 89.59 | 88.72 | +0.23 | 0.27 | 0.9 | 0.41 | 0.72 |
| 2024 | Team Over 0.5 | low | 78% | 4,688 | 93.49 | 93.47 | 93.59 | −0.03 | 0.19 | −0.1 | 0.88 | 0.94 |
| 2024 | Favourite + 3.5 | high | 65% | 2,344 | 84.98 | 84.85 | 85.24 | −0.14 | 0.54 | −0.3 | 0.79 | 0.93 |
| 2025 | Under close + 3.5 | high | 56% | 1,649 | 79.44 | 80.65 | 77.91 | +1.21 | 0.85 | 1.4 | 0.18 | 0.52 |
| 2025 | Under close + 4.5 | high | 56% | 1,649 | 84.96 | 86.20 | 83.40 | +1.24 | 0.79 | 1.6 | 0.12 | 0.52 |
| 2025 | Under close + 5.5 | high | 56% | 1,649 | 88.66 | 89.57 | 87.52 | +0.91 | 0.70 | 1.3 | 0.20 | 0.54 |
| 2025 | **Under close + 6.5** | high | 60% | 1,649 | 91.51 | 91.88 | 90.95 | +0.37 | 0.57 | 0.6 | 0.53 | 0.82 |
| 2025 | Over close − 4.5 | high | 60% | 1,649 | 88.96 | 89.57 | 88.04 | +0.61 | 0.61 | 1.0 | 0.34 | 0.70 |
| 2025 | Team Under 8.5 | high | 60% | 3,298 | 89.42 | 89.87 | 88.73 | +0.45 | 0.45 | 1.0 | 0.32 | 0.67 |
| 2025 | Team Over 0.5 | high | 60% | 3,298 | 92.75 | 93.08 | 92.25 | +0.33 | 0.34 | 1.0 | 0.36 | 0.71 |
| 2025 | Favourite + 3.5 | high | 70% | 1,649 | 83.93 | 83.62 | 84.66 | −0.31 | 0.60 | −0.5 | 0.63 | 0.85 |

- No test reaches z = 2. The two with p under 0.10 are the 2024 over floor (wrong sign for the mechanism, §5.4) and the 2024 under at close + 6.5, where the fitted veto **cost** 0.42 points.
- The training samples themselves offered little: the best in-sample gain any fitted threshold found was 0.54 points, and one fitted rule had a negative in-sample gain (−0.02).
- The 2024 under at close + 6.5 shows the hazard of fitting direction on one season. The 2023 data said to veto *low*-run umpires. In 2024 that vetoed group was the best in the table: 93.72% on 414 games.

### 5.3 Pooled effect of the veto exactly as run [C]

Both test seasons, weighted by games.

| Cell | Hit rate, all legs | Kept share | Δ hit from the umpire veto |
|---|---:|---:|---:|
| Under close + 3.5 | 79.4% | 58% | +0.57 |
| Under close + 4.5 | 84.9% | 58% | +0.84 |
| Under close + 5.5 | 88.8% | 61% | +0.58 |
| **Under close + 6.5** | **91.7%** | 73% | **−0.09** |
| Over close − 4.5 | 90.3% | 57% | +0.82 |
| Team Under 8.5 | 89.4% | 68% | +0.32 |
| Team Over 0.5 | 93.2% | 71% | +0.12 |
| Favourite + 3.5 | 84.5% | 67% | −0.21 |

Read for the booster question: the only total cell at 90% or better on its own base rate is the under at close + 6.5, and there the umpire veto bought nothing for a quarter of the slate. The cells where the veto looks best sit at 79% to 89% and are not booster material.

### 5.4 The falsification pair [C]

A plate umpire who shifts run scoring by δ runs moves the two tails in opposite directions. Under a low-run umpire, a far under is safer and a far over floor is less safe. Any real mean shift must show **opposite signs** on the two.

Contrast below = hit rate under low-index umpires minus hit rate under high-index umpires, test seasons pooled by inverse variance. Binomial SEs; FBQ-801's game and date bootstraps agree closely, so date clustering adds little. Team cells hold two rows per game, so their SE is understated by up to 1.4 times.

| Cell | 2024 contrast (SE) | 2025 contrast (SE) | Pooled | SE | z | Sign a mean shift requires | Observed sign |
|---|---:|---:|---:|---:|---:|---|---|
| Under close + 3.5 | +0.31 (1.71) | +2.74 (2.01) | +1.33 | 1.30 | 1.0 | + | + |
| Under close + 4.5 | +1.41 (1.52) | +2.79 (1.79) | +1.99 | 1.16 | 1.7 | + | + |
| Under close + 5.5 | +0.97 (1.38) | +2.05 (1.59) | +1.43 | 1.04 | 1.4 | + | + |
| Under close + 6.5 | +2.37 (1.35) | +0.92 (1.42) | +1.68 | 0.98 | 1.7 | + | + |
| Team Under 8.5 | +0.87 (1.03) | +1.14 (1.11) | +1.00 | 0.76 | 1.3 | + | + |
| **Over close − 4.5** | +2.15 (1.19) | +1.53 (1.60) | **+1.93** | 0.96 | **2.0** | **−** | **+** |
| **Team Over 0.5** | +0.12 (0.87) | +0.82 (0.93) | +0.45 | 0.64 | 0.7 | **−** | **+** |
| Favourite + 3.5 | −0.39 (1.55) | −1.04 (1.96) | −0.64 | 1.22 | −0.5 | none | − |

Groups are whatever the fitted rule produced: in 2024 the low 18% and 22% against the rest for close + 6.5 and team Over 0.5; in every other row the low 55% to 73% against the high remainder.

- Every under cell has the mechanism's sign. So does CLA-170 §5.7. Read alone, that looks like support.
- **Both over-floor cells have the forbidden sign, in both seasons.** The total over floor is as strong against the mechanism (z = 2.0) as the 91% under cell is for it (z = 1.7).
- With a mean shift of the measured size (§5.6) the two contrasts should sum to about −0.2 points [A: over-floor density about 4 points per run]. They sum to +3.6 (SE 1.4). Low-index umpire games simply landed closer to the close on both sides in these two seasons.
- The four under rungs are nested on the same games and the team cells share them, so the table holds perhaps three independent looks, not eight. A both-tails pattern at z near 2.7 is a post-hoc contrast; I do not claim it as a dispersion effect. Its use here is narrower: **the totals evidence cannot be read as an umpire mean shift**, which is the only mechanism the feature has.

### 5.5 Slope and score test [F801; artefact adjustment C]

FBQ-801 also fits the umpire index as a location shift on (total − close) and scores it on the five-rung tail grid against a market baseline.

| Fold | Fit on | Shift (runs per index SD) | Test rung-rows | Δ Brier (negative helps) | 95% interval by game | p | q |
|---|---|---:|---:|---:|---|---:|---:|
| F1 | 2023 | +0.051 | 11,720 | −0.000049 | −0.00015 to +0.00006 | 0.36 | 0.71 |
| F2 | 2023–2024 | +0.076 | 8,245 | −0.000131 | −0.00025 to −0.00001 | 0.067 | 0.45 |

- The sign is the mechanism's in both fits. The size is small and fails the run's own multiplicity correction by a wide margin.
- For scale, the Brier of the under at close + 5.5 is 0.1013 [F801]. The better fold's gain is 0.13% of that.
- Part of that gain is not the umpire. See §5.7, defect 2: net of the baseline artefact the two gains are about −0.000052 and −0.000097, and the second interval becomes roughly −0.00022 to +0.00002.

### 5.6 Size of the run effect, three ways [C]

| Source | Index | Slope | Per index SD |
|---|---|---|---:|
| CLA-096 [W96] | Runs residual, shrink 9 | +0.119 runs per unit (z 1.0) | about 0.06 runs [A: index SD 0.50] |
| FBQ-801 fold 1 [F801] | Runs against close, shrink 30 | fitted per SD | 0.051 runs |
| FBQ-801 fold 2 [F801] | same | fitted per SD | 0.076 runs |
| CLA-096 strikeout index [W96] | Strikeout residual, shrink 9 | −0.390 runs per unit (z −2.5) | 0.16 runs |
| CLA-170 variance bound [R170] | any | | at most 0.10 runs |

The three runs-based fits agree at 0.05 to 0.08 runs per SD and sit inside the bound. The strikeout-index figure that made CLA-170's totals block look promising is two to three times larger than all of them and above the bound. That supports CLA-170's own reading that it was overstated.

What 0.05 to 0.08 runs per SD is worth on the 91% under cell. The cell's density is about 2.7 points per run (base rates fall 3.07 points from the + 5.5 to the + 6.5 cushion [F801]).

| Run shift per index SD | Points per SD | Extreme thirds apart | Kept minus vetoed, 60/40 veto | Δ realized hit rate | Seasons to see Δ at z = 2.5 |
|---:|---:|---:|---:|---:|---:|
| 0.050 | 0.14 | 0.29 | 0.22 | 0.09 | 183 |
| 0.076 | 0.21 | 0.45 | 0.33 | 0.13 | 79 |
| 0.100 (bound) | 0.27 | 0.59 | 0.44 | 0.17 | 46 |
| 0.160 (strikeout-index figure) | 0.43 | 0.94 | 0.70 | 0.28 | 18 |

Season counts assume a per-season SE of 0.47 points on Δ hit (FBQ-801's 2025 SE scaled to a full season). CLA-170 observed +1.76 points between thirds on its version of this cell. The runs-based estimate is a sixth to a quarter of that.

### 5.7 Two defects in FBQ-801's umpire test [F801, C]

**Defect 1: the index is not centred.** The residual is `total − close` with no league mean removed. Totals beat the close by **0.424 runs** on average in this panel (mean total 8.925, mean close 8.501), because a closing total is a median and run totals are right-skewed (CLA-191). An umpire with no effect at all therefore has an expected index of `0.424 × n / (n + 30)`, which rises with experience:

| Earlier plate games | 0 | 10 | 30 | 60 | 90 | 120 |
|---|---:|---:|---:|---:|---:|---:|
| Expected index, no umpire effect | 0.000 | 0.106 | 0.212 | 0.283 | 0.318 | 0.339 |
| Chance of being vetoed at the 2025 threshold (0.33), index as built | 0% | 26% | 39% | 45% | 49% | 51% |
| Same chance if the index were centred | 0% | 18% | 21% | 20% | 18% | 16% |

Residual SD 4.5 runs [A, from the fitted scale]. As built, the "high" veto never removes a first-game umpire and removes about half of long-serving ones. The veto is partly a veto on experience. The same fault produced a false gain at z = 3.3 in the first version of CLA-096's script and an unbalanced cell in FBQ-833 [R170]. This is the third occurrence.

**Defect 2: the market baseline is mis-fitted.** `fit_b1_t` (script lines 326–356) carries the sign-flipped gradient on its tail parameter that CLA-032 documented in this family of scripts. The analytic derivative has `+½ψ((ν+1)/2) − ½ψ(ν/2) − 1/(2ν)` where the likelihood needs the opposite signs. Its effect is visible in the output:

| Fold | Baseline scale, tail parameter (implied SD) | Challenger scale, tail parameter (implied SD) |
|---|---|---|
| F1 | 3.98, 7.5 (4.64 runs) | 4.23, 16.8 (4.51 runs) |
| F2 | 3.85, 7.5 (4.50 runs) | 4.04, 13.1 (4.39 runs) |

The baseline's tail parameter stalled near its starting value in both folds; every challenger was fitted without that gradient and moved to 13–17. Each "Δ Brier against the market baseline" in §6 of the FBQ-801 write-up therefore mixes the candidate's effect with a difference in tail shape. A candidate with almost no fitted shift (bullpen home-run rate, shifts −0.013 and −0.028) scored +0.0000035 and −0.0000337, which is a fair estimate of the artefact. The veto tests of §5.2 to §5.4 compare realized hit rates and are **not** affected.

---

## 6. New finding: the catalog feature already sits in the specialist's feature set

### 6.1 What exists [S]

`research/mlb_specialist/features/starter_features_v2.py`, lines 80–85:

```
gu  = called strikes and takes summed by game, joined to the plate umpire
lct = (all called strikes in the table) / (all takes in the table)
ump_called_rel = ((prior called + 3000·lct) / (prior takes + 3000)) / lct      as of the day before
```

That is catalog item MLB-06 on all takes (not borderline takes): an umpire's earlier called-strike rate on taken pitches, shrunk at 3,000 takes, relative to league. Three interaction terms ride along (two with temperature, one with wind). Version 1 of the same feature store has the outcome-level cousin, `ump_kbf_rel` (umpire strikeouts per batter faced, shrunk at 2,000 batters; `starter_features.py:76-80`).

CLA-170 §1 said the exact catalog feature "has not been tested by anyone" and that takes would have to be rebuilt as pitches minus swings. The take-based version already exists (files dated December 15) and is an input to the specialist's v2 strikeout and outs models.

### 6.2 What that does and does not tell us

- **It has never been isolated.** The specialist's saved results (`backtests/k_outs_results_raw_*.json`) hold log loss, Brier and calibration buckets per rung and season. They hold no feature importance and no ablation that separates the umpire terms. v1 to v2 added 52 features at once; the strikeout log loss in 2026 went from 0.4018 to 0.3970 with confirmed lineups and 0.4000 without [S, REPORT.md:186], so lineups carry most of the gain.
- **Its normaliser is a whole-sample constant.** `lct` is one league rate over every season in the table, including seasons after the game being scored. That is a small look-ahead in a constant, and more importantly it leaves the feature uncentred by season: when the league zone moves, as it did under the 2026 challenge system, every umpire's value moves together and the model reads a regime change as an umpire trait.
- **The models that carry it do not beat the price.** On real 2026 Kalshi strikeout legs the specialist's no-lineup v2 model scored Brier 0.1630 against 0.1621 for the mid (n 2,392) [S, REPORT.md:186]. FBQ-833's 43-feature bundle with eight umpire terms scored 0.1677 against 0.1612 [R170]. Nothing in either bundle rescued it.

### 6.3 What it changes for the owed run

The specialist's data manifest (`git show HEAD:research/mlb_specialist/data/MANIFEST.md`) lists what was pulled before the folders were archived off the box. The folders are empty on disk today.

| Archived table | Coverage | Why it matters here |
|---|---|---|
| `data/games/2018..2026.parquet` | 2,464 to 2,477 games a season (951 in 2020) | Plate umpires for **nine** seasons, against four in the tables CLA-096 and FBQ-801 used |
| `data/sc_agg/pg_2018..2026.parquet` | About 21,000 pitcher-games a season | Called strikes and takes per game, the catalog feature's raw input |
| `data/lines/espn_2018..` and `closing_lines.parquet` (214,403 rows) | Through 2026 by the manifest's file list | The 2026 closing totals that CLA-170 ticket W7 and FBQ-801 both report as missing |
| `data/kalshi/KXMLBTOTAL_settled.parquet` | 30,695 markets, 2025-10-01 to 2026-10-29 | Settled 2026 Kalshi game-total ladders. FBQ-801 states no such panel exists on the box; it does not, but it was pulled |
| `data/kalshi/KXMLBTEAMTOTAL_settled.parquet`, `KXMLBSPREAD_settled.parquet` | 33,866 and 21,496 markets | Team totals and run lines for 2026 |

I could not open any of these (empty folders; contents of the settled tables unverified). With history from 2018 an umpire can have up to about 270 earlier plate games instead of 120. For an outcome index that lifts reliability from 0.23 to 0.41 and the index-to-truth correlation from 0.41 to at most 0.64 [C]. The expected YES 2+ contrast between extreme thirds rises from 0.43 to about 0.65 points, and the seasons needed to see it at z = 2.5 fall from 35 to about 15. Better, and still far out of reach. Two cautions: the extra seasons are all pre-challenge-system, and a zone that changed in 2026 makes old history a biased prior for 2027.

---

## 7. Can CLA-170's promotion gates ever pass? [C]

CLA-170's response gate (C2) asks for a pooled slope at z ≥ 2.5, a placebo p ≤ 0.01, and a positive slope in each of the last three seasons. Per-season SE of the strikeout slope is 0.189 [W96, 2026] and of the walk slope about 0.16.

**Strikeouts**, three challenge-era seasons (2026–2028):

| If the true slope is | Chance the pooled slope reaches z = 2.5 | Chance all three seasons are positive | Seasons for an even chance at z = 2.5 |
|---|---:|---:|---:|
| 0 (2026's estimate) | 0.6% | 12% | never |
| 0.10 | 6% | 35% | 22 |
| 0.155 (pooled estimate) | 14% | 50% | 9 |
| 0.207 (pre-2026 estimate) | 27% | 64% | 5 |

The gate needs both conditions, so the joint chance is below the smaller number in each row. Even if the challenge system changed nothing, the strikeout gate most likely fails through 2028. The 2026 result itself is weak evidence either way: it favours "no effect" over "unchanged" by a likelihood ratio of 1.8.

**Walks:**

| If the true slope is | Chance of z ≥ 2.5 in one season | In two seasons |
|---|---:|---:|
| 0.212 (2025, the lowest season) | 12% | 27% |
| 0.381 (pooled) | 45% | 81% |
| 0.487 (2026) | 71% | 96% |

Walks are the only response with a gate that can be decided by the end of 2028. A walk leg would feel it this much: with 1.9 walks expected per start [A], NO on 4+ walks moves 17.1 points per walk of mean. A one-SD umpire known exactly is 0.06 walks per starter, about 1.0 point; the index available after 60 earlier games recovers 46% of that (0.47 points), after 120 games 59% (0.61 points). The same size as strikeouts, on a signal that is at least real.

**Leg-level gates** (CLA-170 C5 for vetoes, C6 for totals): 15 to 35 seasons for strikeout floors (§6.3), 46 to 183 seasons for the total veto (§5.6). They are not reachable. §9 removes them as paths to promotion and closes selector, veto and booster use for good.

---

## 8. Verdict by leg role

### 8.1 Role table

| Role | Evidence now | Size seen | Verdict |
|---|---|---|---|
| 90%+ legs, any class | CLA-170 §5.2–5.5; §4 here | Under 1 point; heterogeneity p ≥ 0.058 in nine cells | Reject as gate or selector |
| Protected YES floors (strikeouts 2+, 3+, *PROT) | 12,240 starts; 3,120 real legs [W96] | +0.90 (SE 0.59) all starts; hit − mid within 0.4 point in every umpire third | Reject. No veto, no rung change, *PROT unchanged |
| Right-tail breakouts (YES on high rungs) | 7,753 real legs under wide umpires [R170] | Hit 12.28% against ask 12.73% | Reject |
| NO ceilings (8+ to 10+) | 12,240 starts; 6,658 real legs [W96] | +0.33, +0.26, −0.47; unshrunk index harms Brier at 6+ to 9+ | Reject |
| Tail-total boosters | **New:** 10 out-of-sample veto tests on five total cells, 3,993 test games [F801] | Δ hit −0.09 on the 91% under cell; over floors move the wrong way at z 2.0 | **Reject (was "reject, re-test")** |
| Team totals and run line | **New:** 4 + 2 tests [F801] | +0.32 and +0.12 on team totals (z ≤ 1.0); −0.21 on the run line | Reject |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk | Same marginals | Reject as a leg chooser |
| Combo multiplier efficiency | - | The term changes no quote and no multiplier | Not applicable |
| Pre-bet audit | §10.4 | - | Print-only line; never blocks |
| Post-mortem audit | §10.4 | - | Informational tag, capped attribution |
| Starter walk legs | Walk slope z 4.1 [W96]; no walk-leg data | 0.5 to 0.6 point per index SD on NO 4+ walks | Not promoted; the one candidate with a decidable gate (§9) |

### 8.2 Dollars [C]

- **Kalshi combo, six legs at 93%, $25 stake** (64.70% to win, fair return $38.64). A strikeout leg better by 0.4 points adds $0.11 of expected value. A tail-total leg better by 0.13 points, the veto's best runs-based estimate, adds **$0.03**.
- **Dabble slip, 16 legs at 95%, $10 stake.** Two strikeout legs each better by 0.3 points lift the sweep chance from 44.01% to 44.29%, worth $0.06 at a fair return of $22.72.

These are the gains from being right. The costs of acting on the feature are larger and certain: the fitted total veto discards 27% to 43% of otherwise eligible games, and on the 91% cell it bought −0.09 points for that.

---

## 9. Promotion criteria, re-specified

CLA-170's C0 to C7 are kept where they can be decided and replaced where §7 shows they cannot. Fixed before any further run.

| # | Gate | Pass rule | Status today |
|---|---|---|---|
| G0 | Availability | Timestamped officials snapshot before the decision time on ≥ 98% of games, with first-seen lead time (CLA-170 C0) | Not measurable until spring 2027 |
| G1 | **Centring (new)** | As-of index mean within 0.05 SD of zero in every season, and bucket means for 0–19, 20–59 and 60+ earlier games within 0.10 SD of each other | **Fails** for FBQ-801's umpire feature (§5.7) and FBQ-833's [R170]. CLA-096's passes pooled (mean 0.012, SD 0.41); its by-season and bucket values were not output. Any result on an index that fails G1 is void |
| G2 | Persistence | Slope of the game called-strike residual on the as-of index, t ≥ 4, positive in every season including the latest (CLA-170 C1) | Not run |
| G3w | Response, walks | Walk-residual slope z ≥ 2.5 by date and placebo p ≤ 0.01 in 2027 alone, or pooled 2027–2028 | Pooled 2024–2026 would pass (z 4.1, p 0.003). Chance of passing on 2027 alone if the pooled slope is true: 45% |
| G3k | Response, strikeouts | Pooled 2026–2027 slope z ≥ 2.0, positive in both | Fails so far (2026 slope 0.00). Chance of meeting the z condition: 2% if no effect, 20% at the pooled estimate, 33% at the pre-2026 estimate |
| G4 | **Mean-shift consistency (new)** | On totals, the low-minus-high contrast is positive on the under tail and negative on the over floor, in each of two seasons | **Fails**: over floor +1.93 (SE 0.96), positive in both seasons (§5.4) |
| G5 | No harm on legs | No rung with a Brier harm at z ≤ −2; hit − predicted within ±1.0 point in each umpire third, floors and ceilings separately | Passes only for a term shrunk to the measured slope; an unshrunk index harms 6+, 8+ and 9+ [R170] |
| G6 | Multiplicity | The deciding test passes Benjamini-Hochberg at 5% across every test in its run | Only walks and two Brier harms pass in CLA-096; no umpire test passes in FBQ-801 |

**What passing buys.** G0, G1, G2, G3w, G5 and G6 together allow a capped mean shift inside the walk marginal (at most 0.10 walks per starter). Adding G3k allows the same inside the strikeout marginal (at most 0.15 strikeouts per starter [R170]). Adding G4 allows a shift of at most 0.10 runs on a game total. **No combination allows a veto, a selector, a rung change or a booster rule.** Those uses are closed: their evidence bar is 15 to 180 seasons away.

**Retirement rule.** On 2027-11-15, if the pooled 2026–2027 strikeout slope is below +0.10, drop the strikeout umpire term from the shadow log and the backlog and keep only the walk index. That rule retires a null effect 77% of the time and wrongly retires an intact pre-2026 effect 21% of the time. At the sizes involved (§8.2) a wrong retirement costs cents per ticket.

---

## 10. Implementable output

### 10.1 Feature definitions

All indices are per plate umpire `u`, read before any game on date `d` is added, and centred on a league mean that uses only earlier dates.

```
league_mean(x, d, S) = season-to-date mean of x over games before d in season S,
                       blended with season S−1's final mean with weight max(0, 1 − games_so_far/150)

r_close_g  = (final total − closing total) − league_mean(total − close, d, S)        runs, centred
bb_res_g   = starter walk residual − league_mean(same, d, S)                          [W96 definition]
k_res_g    = starter strikeout residual − league_mean(same, d, S)                     [W96 definition]
cs_take_g  = called_g − takes_g × league called-per-take rate (season to date before d)

idx_x(u, d) = Σ_{games of u before d} x_g / (n_u + K_x)
              K: r_close 365, bb_res 230, k_res 390, cs_take 30 games        [W96 implied constants; cs_take A]
third(u, d) = rank of idx among umpires with a plate game in the trailing 365 days; cut at 1/3 and 2/3
eligible    = n_u ≥ 20
```

Two rules that the three existing implementations each broke at least once:

- **Centre the residual, not the index.** Subtract the as-of league mean from each game before summing. Centring afterwards leaves the experience drift of §5.7.
- **One league rate per season, as of the date.** Never a whole-table constant (§6.2).

### 10.2 Prototype (unexecuted)

`CLA-216_scripts/cla216_ump_centred_falsifier_proto.py`. Never run: Python is refused in this runner. It builds the centred indices above, checks G1, and computes the G4 falsification pair with date-clustered errors. Core logic:

```
for each date d ascending:
    read league means and umpire sums              # state BEFORE today's games
    idx[g] = S_u / (n_u + K) for today's games
    then add today's centred residuals to league and umpire state
G1: mean(idx) / sd(idx) by season; bucket means by n_u in [0,20), [20,60), [60,inf)
G4: by season, low third vs high third:
      d_under = hit_under(low) − hit_under(high)      must be > 0
      d_over  = hit_over(low)  − hit_over(high)       must be < 0
    report d_under, d_over, d_under + d_over (expected near zero or negative), date-clustered SE
```

### 10.3 Shadow-output schema (`ump_cs_wf_v2`)

CLA-170's `ump_cs_wf_v1` stays as written. Version 2 adds five fields. Values are placeholders showing types.

```json
{
  "schema": "ump_cs_wf_v2",
  "idx": {
    "r_close": {"K": 365, "value": 0.0, "centred_on": "league_asof"},
    "centre_check": {"season_mean_over_sd": 0.0, "bucket_gap_sd": 0.0, "g1_pass": true},
    "n_prior_bucket": "20-59"
  },
  "leg": {
    "role": "tail_total_no_over",
    "mechanism_sign": 1,
    "pair_key": "MLB-<game_pk>-TOTAL"
  }
}
```

- `mechanism_sign` is +1 when a low-run (or low-walk, or high-strikeout) umpire should make the leg safer, −1 when he should make it less safe, 0 when there is no prediction (run line). YES strikeout floors under a high-strikeout umpire are +1; NO strikeout ceilings are −1; unders and NO-over legs are +1; over floors and team Over 0.5 are −1.
- `pair_key` links the under tail and the over floor of the same game so G4 can be computed weekly.
- `role` gains `team_total_under`, `team_total_over_floor`, `total_over_floor`, `run_line_fav`, `pitcher_bb_no`, `pitcher_bb_yes`.
- `p_shadow` equals `p_base` and `theta` is 0 until the gates of §9 pass. Rows are logged either way.
- Weekly roll-up by `role` × `third`: legs, games, hit rate, mean `p_base`, mean mid, mean ask, Brier for base and mid, game-clustered SE, and the G1 and G4 statistics.

### 10.4 Audit lines

Pre-bet, print only, unchanged from CLA-170 §9.3 apart from one suffix:

```
MLB <away>@<home>  HP: <name> (src=<posted|rotation|unknown>, prior games <n>)  walk idx pct <0–100>  third <low|mid|high>  [G1 <ok|FAIL>]
```

- No status, no block, no size change. `unknown` passes silently.
- If `G1 FAIL` prints, the index is mis-centred and the line is not to be read at all.

Post-mortem, unchanged from CLA-170 §9.4, plus one rule from §5.4: a missed under tail or NO-over leg may not be tagged to the umpire unless the game's called-strike residual was at or below −5.4 **and** the miss was by one run. A missed over floor is never tagged to a "tight zone"; the data show no such direction.

### 10.5 Fixes for other owners (specification only; no code edited)

| Where | Fix |
|---|---|
| FBQ-801 re-run | Centre `resid` on the as-of league mean before the cumulative sum; replace the analytic gradient in `fit_b1_t` with numerical differences (as `fit_shift_t` already does); report the umpire veto with the direction fixed by mechanism, not fitted |
| FBQ-822 brief (queued) | Add gates G1 and G4 to its verdict rule; forbid any "beats the market baseline" claim until `fit_b1_t` is fixed; require a 2026-only table; point it at the 2018–2026 archive for history |
| Specialist `starter_features_v2.py:84` | Replace the whole-table `lct` with the season-to-date league rate as of the day before |
| CLA-170 prototype (W1) | Start history in 2018 once the archive is restored; print the G1 block first and stop if it fails |

---

## 11. Tickets

| ID | Priority | Owner | Task | Done when |
|---|---|---|---|---|
| N1 | P1 | Freebuff | Re-run FBQ-801's umpire block with a centred index and a corrected baseline fit | Veto and score tables regenerated; G1 printed; the both-tails table of §5.4 reproduced or not |
| N2 | P1 | Ops or serial runner (Python) | Export `game_pk`, `official_date`, `hp_ump_id` for 2023–2026 to JSONL (CLA-170 W3). Restore the specialist archive tables of §6.3 or export them the same way | A jq-readable umpire key exists; 2026 closes and the settled Kalshi total table are on disk and their columns documented |
| N3 | P1 | Whoever runs N2 | Re-run the totals tests on 2026 games with G4 as the headline (CLA-170 W7) | Under-tail and over-floor contrasts for 2026 with date-clustered SE |
| N4 | P2 | Serial runner | Run the CLA-170 prototype (W1) with 2018 history and the G1 block | `out_ump_cs_wf.json` exists; G2 decided |
| N5 | P2 | Strategy Lab | Amend FBQ-822 before launch (§10.5) | Brief amended |
| N6 | P2 | Strategy Lab | From Opening Day 2027, log `ump_cs_wf_v2` rows for strikeout, walk and total legs | Weekly roll-up with G1 and G4 |
| N7 | P3 | Strategy Lab | Apply the retirement rule on 2027-11-15 | Strikeout term dropped or kept, with the pooled slope recorded |

No ticket touches production code. CLA-170's W2, W4 and W5 stay open as written.

---

## 12. Limitations

- **No new fit.** Everything rests on two executed runs by other workers. I read both scripts' umpire sections and checked internal consistency; I did not recompute from raw tables.
- **Same sample twice.** FBQ-801 and CLA-170's totals block share the 2024 and 2025 games and closes. Their agreement on a small run slope is not independent confirmation, and neither has a 2026 game.
- **Retail closes.** Both use a six-book retail consensus, not a sharp close, and no real alternate-total price exists for any of these cells. Hit rates are outcome base rates.
- **The falsification pair is post hoc.** I formed it after seeing the table. It is used only to deny a mean-shift reading, not to claim a dispersion effect.
- **Unclustered SEs in §5.4.** Binomial; team cells understate by up to 1.4 times. No conclusion depends on a z near 2.
- **Artefact estimate in §5.5** uses one near-zero-shift candidate as the reference. It is approximate.
- **Archive contents unverified.** §6.3 is read from a manifest; the folders are empty and I opened none of the tables.
- **Power figures** assume independent seasons with 2026's SE and an index as noisy as today's. Longer history would improve them by less than a factor of two (§6.3).
- **No Dabble or placed MLB legs exist**, so those rows of §8 are inferences from the marginals.

---

## Appendix A. Files

| Path | Role |
|---|---|
| `research/claude_architect/reports/cla-170_walk_forward_validation_umpire_called_strike_tendency.md` | Parent report |
| `research/claude_architect/reports/CLA-096_scripts/out_mlb_ump.json`, `bt_mlb_ump.py` | Executed outcome-level walk-forward (§4) |
| `research/freebuff_runs/fbq801_ee_t1_mlb_extreme_total_runline_park_bullpen_veto.json`, `.py`, `.md` | Executed umpire veto and score tests on tail totals (§5) |
| `research/mlb_specialist/features/starter_features_v2.py`, `starter_features.py` | Take-based and outcome-based umpire features (§6) |
| `research/mlb_specialist/backtests/REPORT.md`, `k_outs_results_raw_*.json` | Specialist results; no feature attribution |
| `git show HEAD:research/mlb_specialist/data/MANIFEST.md` | Archived table list (§6.3) |
| `research/agent37_fleet/jobs/afl12_hist_raw/research/agent37_fleet/jobs/afl4_priced_inputs/track_b_mlb/mlb_feat.jsonl` | jq-readable game table: 6,352 games 2023–Aug 2025 with close and final; no umpire id |
| `research/freebuff_runs/queue/FBQ-822_reddit_bum_umpire_skill_mlb.txt` | Queued umpire-skill brief |
| `research/claude_architect/reports/CLA-216_scripts/` | jq programs and the unexecuted prototype |

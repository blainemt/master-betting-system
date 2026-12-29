# CLA-288: Implementation prototype for "Queued for Freebuff Pro" (EXT-001 / EXT-002 / EXT-003)

**Author:** Claude (Chief Quant and Pre-Live Auditor) · **Written:** 2026-12-27, session about 13:41–14:05 PST · **Status:** research and shadow only. Nothing wired, nothing placed, shadow stake $0.00.
**Prototype and outputs:** `research/claude_architect/reports/CLA-288_scripts/` (README has every command and check value). Python ran in this session, so the prototype, the walk-forward, the market check and 30 unit tests were all executed.

## Executive summary

1. **Topic.** The heading lists three Freebuff studies that never reported (CLA-198 §2.1). CLA-198 tested all three and rejected EXT-002 and EXT-003 as leg inputs. The one part with value was EXT-001's claim that the main line is a median, so the two tails differ. This brief turns that into working code: a **line-relative, side-specific tail engine** for game totals and spreads in the six core sports, plus the EXT-002/003 audit tags and a shadow-row schema that the parlay builder, the Dabble builder and the pre-bet audit can read.
2. **Walk-forward (107,778 synthetic legs, strictly earlier games only).**
   - **MLB totals:** the side-specific engine is calibrated on both sides. The live symmetric formula is not. At a claimed 90%, MLB NO-over ceilings hit 87.5% and YES-over floors hit 93.9%. Brier improves by 5.8 and 13.4 ×10⁻⁴ (z −3.4, −6.9), and the engine wins in 4 of 4 and 3 of 4 seasons.
   - **NFL totals:** the engine fixes floors (92.9% hit against the formula's 89.9%; ΔBrier −8.2 ± 2.3 ×10⁻⁴; better in 8 of 9 seasons). It does not improve ceilings, where the formula is already within 0.5 pp.
   - **NBA, NCAAB, NCAAF, NHL:** side-specific tails add nothing or hurt. The engine reports the symmetric tail there.
3. **The market already prices it.** On the Dec 26 Kalshi NFL ladders, the engine and the tight mid agree to within 0.2–0.8 pp on all 74 total rungs at 85c+. So, as CLA-198 found, there is **no edge at a quoted rung**. The value is in grading and gating.
4. **What this changes in live code (verified, not wired).** `prewarm_pool.py:801-817` applies the symmetric formula only to **NO game-total legs**, which are ceilings. For NFL that is harmless. For **MLB in 2027** it rates NO-over ceilings about 2.5 pp too high: a formula 90% is really about 87.5%, under the 90% booster floor. This corrects CLA-198's framing that live grading under-rates NFL floors: the live path never grades YES floors with the formula.
5. **New: NFL spreads.** Kalshi's NFL spread ladders price a fatter favourite-blowout tail than underdog-cover tail (13.4% against 10.3% at 14.25 points). Fourteen seasons of closing spreads show the same shape (13.4 / 10.7). Out of sample, the side-specific spread engine beats the symmetric one only at the 85% rung (z −1.7), so it stays a candidate and is not switched on.
6. **Real placed legs:** too thin to test. There are 32 NFL total/spread legs and no MLB legs. On the 94 pregame total legs I could join, the engine agrees with the ask. The large miss on placed NCAAB totals (235 pregame YES legs hit 77.4% against an 84.4c ask, on 6 dates) is a slate-level problem, not a tail-shape one. It needs its own brief.
7. **Promote nothing now.** The mid stays the leg probability. The proposed path to promotion is in §9: a forward test on graded MLB and NFL total legs at 85c+ with t ≥ 3.0, using the 2026 NFL games from Dec 27 on as the untouched holdout. Protected Picks stays on for every Kalshi parlay, `*PROT` stays on every YES player prop, and Dabble stays at exactly 16 legs.

---

## 1. What the topic is and what was already known

`research/discovery/external_models_gap_audit_2026-12-23.md:64-67` reads:

```
## Queued for Freebuff Pro
- EXT-001 — Unabated median-to-mean inversion for alt-rung pricing
- EXT-002 — DARKO per-stat decay half-lives + NHL starting-goalie probability prior
- EXT-003 — Reverse-engineered sharp-trader execution: probe-then-maker accumulation, 50–70c entry band, <30c exclusion, maker-NO tail vs YES-biased flow
```

**Verified facts carried forward (CLA-198, `research/claude_architect/reports/cla-198_walk_forward_validation_queued_for_freebuff_pro.md`).**

- None of the three Freebuff sessions produced a result.
- EXT-002a (per-stat half-lives) and EXT-002b (NHL starter prior) lose to the mid on 90c+ legs. EXT-003's 50–70c band is calibrated (−0.3% ± 1.6% at the ask). The maker-fill replay selects worse legs: filled legs hit 91.4% against 93.2% for unfilled ones (CLA-194).
- EXT-001: the closing total is a median, and NFL and MLB have a fatter over-tail. Kalshi's NFL total ladder already prices this. CLA-198's sketch `cla198_ext_shadow_proto.py` was **never executed**.

**What this brief adds.** It executes the logic as code, extends it to spreads, scores it against the exact live formula on synthetic legs at the formula's own 85/90/95% rungs, reads the Kalshi spread ladders, checks which live code path actually uses the formula, and defines the shadow interface. It does not re-run the EXT-002/003 tests; those verdicts stand.

## 2. Data (all read-only; no database opened)

| Input | Rows | Span | Use |
|---|---:|---|---|
| `CLA-113_scripts/games_mlb.jsonl` | 10,453 | Apr 2021 – Aug 2025 | MLB totals (effective closing line `tc`, final `ft`) |
| `CLA-113_scripts/games_nfl.jsonl` | 3,256 | 2015 – Dec 25, 2026 | NFL totals and spreads (`sc` home spread, negative = home favoured; `hm` home margin) |
| `CLA-113_scripts/games_ncaab.jsonl` | 2,233 | Nov 1 – Dec 23, 2026 | NCAAB totals and spreads |
| `CLA-113_scripts/games_nba.jsonl` | 344 | Oct 20 – Dec 25, 2026 | NBA totals and spreads |
| `CLA-113_scripts/games_ncaaf.jsonl` | 309 | Oct 27 – Dec 26, 2026 | NCAAF totals and spreads |
| `CLA-113_scripts/games_nhl.jsonl` | 139 | Nov 27 – Dec 21, 2026 | NHL totals (effective line) |
| `data/raw/weekend_football/20261226T1820/` | 13 KXNFLTOTAL, 13 KXNFLSPREAD events and NCAAF twins | fetched 2026-12-26 18:25 UTC | market check, shadow rows |
| `CLA-190_scripts/nhl_goalie_start_wf.jsonl` | 3,184 team-games | 2025-10-27 – 2026-12-22 | EXT-002b tag table |
| `research/loss_autopsy/legs_all.jsonl` | 873 unique placed total/spread legs | Dec 1–25, 2026 | real-leg check |

No result from a game on or after Dec 27, 2026 was opened. The ladder engine is fitted on games dated before Dec 26.

## 3. The prototype (`cla288_ext_queue_engine.py`)

### 3.1 Feature definitions (EXT-001)

- **Residual, totals:** `r = final_total − closing_total`.
- **Residual, spreads (favourite-oriented):** with `sc` the closing home spread (negative = home favoured) and `hm` the home margin, `fav_line = |sc|` and `fav_margin = hm` if `sc < 0`, else `−hm`. Then `r = fav_margin − fav_line`. Pick'em games (`sc = 0`) are dropped. Unit tests check two real 2015 games: NE −7.5, won by 7 → `r = −0.5`; BUF +1, won by 13 → `r = −14`.
- **Leg classes:**
  - A **ceiling** at distance `d` hits when `r < d`: NO on "over close + d", or NO on "favourite wins by over fav_line + d".
  - A **floor** hits when `r > −d`: YES on "over close − d", or the favourite margin stays above `fav_line − d`, which may be NO on "underdog wins by over k".
  - Rungs sit on .5, so nothing pushes.
- **Weighted tails:** `U(d) = Σw·1[r > d] / Σw` and `L(d) = Σw·1[r < −d] / Σw`, over games strictly before the scoring date.
- **Symmetric tail (V1):** `S(d) = (n_eff · ½(U+L) + 50 · (1 − Φ(d/σ̂))) / (n_eff + 50)`. Here `σ̂` is the weighted residual SD and `n_eff = (Σw)² / Σw²`.
- **Side tail (V2, V3):** `T_side(d) = (n_eff · U_or_L + 400 · S(d)) / (n_eff + 400)`.
  - V2 gives every game weight 1.
  - V3 weights games by `0.5^((target_season − season)/3)`. It applies to multi-season sports only, so for single-season sports V3 = V2.
- **Engine probability:** `p_engine = 1 − T_side(d)` when `side_active`, else `1 − S(d)`.
  - `side_active` is true only for (total, NFL) and (total, MLB) with `n_eff ≥ 1000`. That set is the one the walk-forward in §4 supports.
- **Live formula (F):** an exact port of `prewarm_pool.normal_tail_under` (`prewarm_pool.py:893-897`, `TOTAL_SD` at line 863: NFL 13.5, MLB 4.3, NBA 18, NCAAB 16, NCAAF 16, NHL 2.2), with the main line at 50%.
  - For spreads, F is a symmetric normal centred on the spread with `MARGIN_SD` (line 864). This is an analogue: the live `normal_margin_cover` (lines 900–905) centres on a moneyline-implied mean.
- **All parameters were fixed before the walk-forward:** `SHRINK_K = 400`, `NORMAL_PRIOR_M = 50`, half-life 3 seasons, `MIN_SIDE_N = 1000`, flag gap 1.5 pp. None was tuned afterwards.

### 3.2 Pseudocode for one live leg

```
engine = TailEngine.fit(sport, market, residuals(games before slate_date), recency weights if >= 4 seasons)
center = Kalshi ladder 50% crossing (or closing consensus line)
d      = |rung - center|; leg_class = ceiling if (NO and rung > center) else floor
p_eng  = engine.p_leg(leg_class, d, use_side = side_active(market, sport, engine.n_eff))
row    = {p_leg_shadow: tight mid (fallback p_eng), p_engine: p_eng, p_live_formula: F(rung),
          flags: [formula_overrates_leg | formula_underrates_leg if |F - p_eng| >= 1.5 pp and engine reliable,
                  mid_engine_disagree_3pp, wide_quote_gt5c, engine_sample_small],
          shadow_stake_usd: 0.0}
```

### 3.3 Other modules

- **EXT-002b: `goalie_start_bucket(p)`.** Below 0.35 is `backup_likely`, 0.35–0.70 is `uncertain`, otherwise `no1_likely`. `load_goalie_start_table()` reads CLA-190's walk-forward file: 3,184 keys, of which 548 are backup_likely, 1,596 uncertain and 1,040 no1_likely. Kalshi codes TB, NJ, SJ and LA map to TBL, NJD, SJS and LAK. **Tag only**: CLA-198 §5.2 showed no calibration value at 90c+.
- **EXT-002a: `two_speed_projection(minutes, stat)`.** EWMA minutes (half-life 2 games) × minute-weighted EWMA per-minute rate (half-life 20). This is a model-side helper and **not a leg input** (CLA-189/190/198: it loses to the mid at 90c+).
- **EXT-003: `price_band(mid)` and `ticket_value(legs, stake_usd)`.** The second gives the payout at the product of asks, the probability that all legs hit at the mids, the expected return, and the half-spread cost in dollars. It assumes independent legs, so it is valid only across games. The CLA-198 example of sixteen legs at a 94.9c ask and a 94.0% hit, on a $10.00 ticket, returns $8.59; that value is a unit test.
- **Consumers (`cla288_consumers.py`).**
  - `parlay_builder_annotation` adds `p_engine`, the flags and a `model_p_note` to a leg, and never removes it.
  - `dabble_annotation` checks the 16-leg rule and records that the engine does not apply to Dabble, which has no game-line ladder.
  - `prebet_audit` checks that Protected Picks is on and that every YES player prop is `*PROT`, then attaches the engine fields, the goalie bucket, the price bands and the ticket value.

### 3.4 Tests

There are 30 unit tests in `test_cla288_engine.py` and `test_cla288_consumers.py`; all pass (`selftest`, 4 s). They cover:

- the formula port against CLA-198's numbers (85.4 / 89.9 / 94.2 at 14.25 / 17.25 / 21.25);
- spread orientation on real games;
- season keys, raw tails, shrinkage limits, weights and the side-active gate;
- **no look-ahead**: changing every 2019 result leaves every pre-2019 prediction identical;
- the half-point rungs, the clustered SE, and the total and spread ladder parsers (including the bid/ask flip when the underdog ladder is mapped onto the favourite's axis);
- the tags, the ticket value, the shadow-row contract, and the small-sample flag suppression;
- the consumer rules: Protected Picks off, a YES prop without `*PROT`, and the 16-leg Dabble check.

All 294 ladder rows and the example audit validate against `cla288_shadow_schema.json`.

## 4. Walk-forward results (synthetic legs at the formula's own rungs)

**Method.**

- For each test game, the rungs are placed where the live formula claims 85%, 90% and 95%: ceiling line `floor(close + σ·z_q) + 0.5`, floor line `floor(close − σ·z_q) + 0.5`.
- Training data is every earlier season (NFL tested 2018–2026, MLB 2022–2025), or every earlier block of five chronological blocks for the single-season sports.
- Brier differences are ×10⁻⁴, model minus benchmark, with SEs clustered by game date. Negative favours the model.
- Sample sizes are the test legs per cell; each game contributes one leg per class and target.

### 4.1 Totals

| Sport, class | q | Test legs (dates) | Hit % | F % | V1 % | V3 % | ΔBrier V3 − F (SE) | ΔBrier V3 − V1 (SE) |
|---|---|---:|---:|---:|---:|---:|---|---|
| MLB ceiling | 0.85 | 8,665 (685) | 82.9 | 84.9 | 85.6 | 83.2 | **−3.39 (1.38)** | **−7.16 (1.91)** |
| MLB ceiling | 0.90 | 8,665 (685) | 87.5 | 90.0 | 90.6 | 87.6 | **−5.81 (1.72)** | **−9.52 (2.14)** |
| MLB ceiling | 0.95 | 8,665 (685) | 92.3 | 94.9 | 95.4 | 92.5 | **−6.90 (1.41)** | **−10.02 (1.71)** |
| MLB floor | 0.85 | 8,665 (685) | 88.4 | 85.0 | 85.7 | 88.1 | **−10.37 (2.21)** | **−6.78 (1.69)** |
| MLB floor | 0.90 | 8,665 (685) | 93.9 | 90.1 | 90.7 | 93.7 | **−13.41 (1.95)** | **−9.98 (1.62)** |
| MLB floor | 0.95 | 8,665 (685) | 98.6 | 94.9 | 95.4 | 98.4 | **−13.73 (0.88)** | **−10.11 (0.74)** |
| NFL ceiling | 0.85 | 2,455 (535) | 84.4 | 84.7 | 86.0 | 85.6 | +1.43 (1.36) | −1.37 (0.86) |
| NFL ceiling | 0.90 | 2,455 (535) | 89.4 | 89.9 | 91.0 | 90.1 | +0.53 (0.43) | −2.01 (1.13) |
| NFL ceiling | 0.95 | 2,455 (535) | 94.3 | 95.0 | 95.4 | 94.7 | −0.18 (0.31) | −1.26 (0.65) |
| NFL floor | 0.85 | 2,455 (535) | 87.5 | 84.7 | 86.0 | 86.6 | **−7.94 (2.84)** | −1.84 (1.24) |
| NFL floor | 0.90 | 2,455 (535) | 92.9 | 89.9 | 91.0 | 92.0 | **−8.22 (2.33)** | −2.72 (1.15) |
| NFL floor | 0.95 | 2,455 (535) | 97.0 | 95.0 | 95.4 | 96.2 | **−3.92 (0.84)** | **−2.21 (0.55)** |
| NCAAB ceiling | 0.90 | 1,787 (43) | 90.1 | 90.5 | 90.1 | 90.1 | +0.44 (0.75) | +0.49 (0.40) |
| NCAAB floor | 0.90 | 1,787 (43) | 90.8 | 90.5 | 90.1 | 90.1 | +0.92 (0.91) | +0.54 (0.40) |
| NBA ceiling | 0.90 | 207 (32) | 91.3 | 89.9 | 90.0 | 90.1 | −1.35 (0.79) | +0.69 (1.32) |
| NBA floor | 0.90 | 207 (32) | 93.7 | 89.9 | 90.0 | 89.8 | +5.25 (2.14) | +3.66 (0.95) |
| NCAAF floor | 0.90 | 186 (23) | 94.6 | 90.5 | 90.9 | 91.5 | −8.69 (3.81) | −3.67 (1.46) |
| NHL (all cells) | — | 28 (5) | — | — | — | — | not estimable | not estimable |

Full 60-cell table: `python3 print_wf.py`. Per season at q = 0.90, V3 beats F as follows: **MLB ceilings 4 of 4, MLB floors 3 of 4, NFL floors 8 of 9, NFL ceilings 2 of 9.** The NFL ceiling losses are +0.4 to +1.6 ×10⁻⁴, so the formula fits the NFL upper tail.

Reading:

- **MLB.** The live symmetric formula is miscalibrated in opposite directions on the two sides by 2.5–3.7 pp. That is the line-as-median effect plus the right skew of run totals. The side-specific engine is within 0.3 pp of the hit rate in every MLB cell. This is the strongest result in the brief (z from −2.5 to −15.6).
- **NFL.** The floors are under-rated by about 3 pp by both the formula and the symmetric table, and the side-specific engine closes most of that gap. On ceilings the formula is already right; V3 is 0.4–1.2 pp high. Recency weighting (V3 against V2) changes little: −0.25 to +0.1 ×10⁻⁴ on the main cells.
- **NBA, NCAAB.** No side effect. The side tail is slightly worse (NBA floor +3.66 ± 0.95), as CLA-198 found.
- **NCAAF, NHL.** Too few games to set anything; the engine reports `engine_sample_small` there.

### 4.2 Spreads (new)

| Sport, class | q | Test legs (dates) | Hit % | F % | V1 % | V3 % | ΔBrier V3 − F (SE) | ΔBrier V2 − V1 (SE) |
|---|---|---:|---:|---:|---:|---:|---|---|
| NFL ceiling (favourite blowout NO) | 0.85 | 2,455 (535) | 86.2 | 84.6 | 87.7 | 87.2 | −0.82 (3.80) | −1.41 (0.81) |
| NFL ceiling | 0.90 | 2,455 (535) | 91.0 | 89.9 | 91.8 | 91.5 | −0.85 (1.94) | −0.30 (0.34) |
| NFL ceiling | 0.95 | 2,455 (535) | 95.8 | 95.0 | 95.8 | 95.8 | −0.24 (0.75) | +0.13 (0.09) |
| NFL floor (underdog does not cover by d) | 0.85 | 2,455 (535) | 88.4 | 84.6 | 87.7 | 88.2 | **−14.08 (4.41)** | −0.35 (0.79) |
| NFL floor | 0.90 | 2,455 (535) | 91.5 | 89.9 | 91.8 | 91.9 | −1.53 (2.32) | +0.47 (0.38) |
| NFL floor | 0.95 | 2,455 (535) | 95.5 | 95.0 | 95.8 | 95.7 | −0.12 (0.59) | +0.13 (0.10) |
| NCAAB ceiling | 0.95 | 1,787 (43) | 93.2 | 94.9 | 93.8 | 94.1 | **−2.50 (0.93)** | +0.31 (0.31) |
| NCAAB floor | 0.90 | 1,787 (43) | 88.5 | 89.8 | 88.8 | 88.5 | +0.52 (2.15) | +0.51 (0.45) |

Reading:

- **The NFL spread tails are thinner than a normal with SD 13.5 at 14 points.** The normal under-rates both 85% rungs, by 1.6 pp on the ceiling and 3.8 pp on the floor. Any empirical table (V1 or V3) fixes this; the side split adds little.
- **NCAAB spread rungs at the 95% claim hit only 93.2–93.5%.** The SD-11 normal is too thin there, and the empirical table cuts the error roughly in half.
- **Verdict.** For NFL spreads use the symmetric empirical engine, not side-specific. The side split is a ledgered candidate (§8), because the market prices a side gap (§5).

### 4.3 Calibration bins (V3, side-active cells)

Selected cells, with at least 600 legs per bin (`calib_bins.py`):

| Cell | Claimed | Hit |
|---|---:|---:|
| MLB ceiling | 86.5 | 86.7 |
| MLB ceiling | 92.5 | 92.3 |
| MLB floor | 89.4 | 90.0 |
| MLB floor | 92.4 | 92.6 |
| MLB floor | 95.0 | 95.0 |
| NFL floor | 92.1 | 92.9 |
| NFL floor | 96.2 | 97.0 |
| NFL ceiling | 90.1 | 89.4 |
| NFL ceiling | 94.7 | 94.3 |

The formula's own bins in the same cells are off by +2.9 to +4.2 pp on MLB floors, −2.0 to −3.3 on MLB ceilings and +2.0 to +3.0 on NFL floors.

## 5. Market check: Kalshi NFL and NCAAF ladders, Dec 26 pre-game snapshot

The market median is the point where the interpolated YES mid crosses 50%. The tails are read at equal distances from it, using tight quotes only (5c wide or less). Spreads merge both teams' "wins by over" ladders onto the favourite's margin axis.

| League, market | Distance | Games | Market upper / lower % | Engine (as reported) upper / lower % | Raw history upper / lower % | Market upper > lower |
|---|---|---:|---|---|---|---|
| NFL total | 14.25 | 12 | 14.9 / 12.4 | 15.0 / 11.6 | 15.3 / 11.3 | 12 of 12 |
| NFL total | 17.25 | 12 | 10.3 / 7.7 | 10.3 / 7.3 | 10.6 / 7.0 | 12 of 12 |
| NFL spread | 10.25 | 12 | 20.7 / 17.5 | 19.6 / 19.6 (symmetric) | 21.2 / 17.9 | 11 of 12 |
| NFL spread | 14.25 | 10 | 13.4 / 10.3 | 12.1 / 12.1 | 13.4 / 10.7 | 9 of 10 |
| NFL spread | 17.25 | 7 | 9.4 / 7.0 | 8.7 / 8.7 | 9.2 / 8.3 | 7 of 7 |
| NCAAF total | 14.25 | 5 | 16.8 / 12.7 | 18.6 / 18.6 | 19.9 / 17.9 | 5 of 5 |
| NCAAF spread | 14.25 | 9 | 16.5 / 14.2 | 17.5 / 17.5 | 17.3 / 17.6 | 9 of 9 |

Shadow rows: 294 tight rungs at 85c+ (`ladder_shadow_rows.jsonl`).

| Cell | Rows | Mid % | Engine % | Live formula % | Mid − engine (pp) | Formula − engine (pp) | Flags |
|---|---:|---:|---:|---:|---:|---:|---|
| NFL total ceiling, 70–90c | 14 | 87.2 | 87.7 | 87.6 | −0.42 | −0.05 | none |
| NFL total ceiling, 90–95c | 19 | 92.3 | 92.1 | 92.5 | +0.26 | +0.41 | none |
| NFL total floor, 70–90c | 10 | 86.9 | 87.2 | 84.2 | −0.27 | **−2.98** | formula_underrates_leg × 10 |
| NFL total floor, 90–95c | 17 | 92.5 | 93.0 | 90.1 | −0.54 | **−2.88** | formula_underrates_leg × 17 |
| NFL total floor, 95c+ | 13 | 96.0 | 96.2 | 93.9 | −0.19 | **−2.27** | formula_underrates_leg × 13 |
| NFL spread floor, 90–95c | 32 | 92.1 | 90.4 | 88.6 | +1.71 | −1.75 | formula_underrates_leg × 18; mid_engine_disagree_3pp × 7 |
| NFL spread ceiling, 90–95c | 9 | 92.0 | 92.4 | 91.3 | −0.38 | −1.13 | none |
| NCAAF, all cells | 129 | — | — | — | +0.6 to +7.7 | — | engine_sample_small on every row |

Reading:

- **NFL totals.** The market, the engine and twelve seasons of results agree. No quoted NFL total rung is mispriced by tail shape, which repeats CLA-198 §4.4 with the executed engine.
- **NFL spreads.** The market's favourite-blowout tail is fatter than its underdog-cover tail. Fourteen seasons of closes show the same gap (13.4 / 10.7 at 14.25). The symmetric engine therefore sits 1.7 pp under the mid on spread floors. The side-specific spread engine would match the market more closely. It stays off until a forward test supports it (§9, P2).
- **NCAAF.** The one-season engine is 3–7 pp under the mid at 90c+. That is a sample artefact, and the reliability gate suppresses every engine-based flag there.

This is a price comparison on one snapshot with no results attached. It is not a backtest.

## 6. Where the live code uses the formula (verified 2026-12-27; file at 1,290 lines, last commit c3203d137, 2026-12-26 20:48 PST)

- `research/live_snipe/prewarm_pool.py:801-817`: for `kind == "game_total"` **and `side == "no"`**, when the rung is not a main line, `sharp_p = normal_tail_under(main, line, sport, p_under_main)`, tagged `sharp_source = "odds_api_totals:normal_shift_from_main_…"`. YES total legs never get a formula `sharp_p`.
- `prewarm_pool.py:818-834`: team totals use `TOTAL_SD` and `MARGIN_SD` with a moneyline share. **Not tested here.**
- `prewarm_pool.py:900-905`: `normal_margin_cover` prices spread legs from the moneyline-implied mean with `MARGIN_SD`. Only an analogue was tested (§4.2).
- `research/live_snipe/tail_total_boosters.py:48-57`: the boosters are NO Over only. NBA needs line ≥ 255.5, margin ≥ 25, side ask ≥ 0.90 and model_p ≥ 0.90. NFL needs line ≥ 58.5, margin ≥ 12, ask ≥ 0.90 and model_p ≥ 0.90. There is no MLB booster series (`TAIL_TOTAL_SERIES` at line 32 covers NHL, NBA and NFL).

Consequences:

| Leg | Formula error out of sample | Live impact |
|---|---|---|
| NFL NO-over ceiling (booster side) | −0.3 to −0.7 pp; within noise | none. The NFL booster's model_p ≥ 0.90 gate is graded correctly to about 21 points |
| NFL YES-over floor | formula would be 2.3–3.0 pp low | none today: the live path does not grade YES totals with the formula. If a YES-total floor class is ever added, do not use `normal_tail_under` for it |
| **MLB NO-over ceiling** | **formula 2.5–2.6 pp high** (claim 90.0 → hit 87.5; 94.9 → 92.3) | **from the 2027 MLB season**: any MLB NO-total leg whose `sharp_p` comes from the normal shift is over-rated. A "90%" leg is about 87.5%, which fails a 90% floor |
| NCAAB totals | within ±1 pp (1,787 test games) | none |
| NBA totals | formula 1.4 pp low on ceilings and 3.8–5.4 pp low on floors, on 207 test games (32 dates); not significant at this size | the error is conservative on the booster side (NO ceilings), so no over-rating |
| NHL totals | not estimable (139 lined games) | NHL booster vetting stays as built (BP-88, CLA-084) |

This also corrects CLA-198 §4.5. It said that "any audit or gate that grades an NFL floor booster with this formula rates it about 2.5 points below its true hit rate". The arithmetic is right, but no live gate does that today.

## 7. Real placed legs (`placed_game_line_legs.py`, `placed_totals_engine_check.py`)

There are 873 unique placed total and spread legs (Dec 1–25), all graded. None is MLB. NFL has 32 (21 pregame and 2 in-game spread legs, 7 pregame and 2 in-game total legs).

| Series, side, timing | Legs | Dates | Hit % | Ask % |
|---|---:|---:|---:|---:|
| KXNCAAMBTOTAL YES, pregame | 235 | 6 | **77.4** | 84.4 |
| KXNCAAMBTOTAL NO, pregame | 68 | 5 | 80.9 | 87.9 |
| KXNCAAMBSPREAD NO, pregame | 195 | 7 | 85.6 | 87.1 |
| KXNBATOTAL NO, pregame | 40 | 5 | 92.5 | 86.8 |
| KXNBASPREAD NO, pregame | 62 | 6 | 91.9 | 86.8 |
| KXNHLTOTAL NO, pregame | 15 | 5 | 93.3 | 84.5 |
| KXNHLSPREAD NO, pregame | 22 | 5 | 72.7 | 80.7 |

**Engine on placed legs.** I joined legs to games on date ±1 and final total equal to the leg's recorded `actual`, keeping a leg only when exactly one game matched. That joined **94 of 364 pregame totals**; most NCAAB games share a final total with another game that day.

| Joined cell | Legs | Dates | Hit % | Ask % | Engine % | Brier, engine | Brier, ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| NCAAB | 55 | 6 | 61.8 | 85.8 | 84.2 | 0.2948 | 0.3004 |
| NBA | 28 | 4 | 85.7 | 85.7 | 84.6 | 0.1280 | 0.1281 |
| NHL | 11 | 2 | 90.9 | 85.4 | 82.8 | 0.0619 | 0.0632 |

On these legs the engine is within 2 pp of the ask, so it would not have warned about the NCAAB misses. Those misses come in slate-level clusters (six dates), which points at correlated same-slate exposure, not tail shape. **Unverified and out of scope:** why placed NCAAB pregame totals ran 7 pp under their asks. That should be its own loss-autopsy brief, starting with a team-code join instead of the final-total join used here.

## 8. Multiple-testing ledger entry (to be added to the desk ledger by its owner)

| ID | Hypothesis | Versions counted | Cells | Pre-declared | Result |
|---|---|---:|---:|---|---|
| CLA-288-A | Side-specific line-relative tail (V2) beats symmetric (V1) and the live formula (F) on game totals | 3 (V1, V2, V3) | 6 sports × 2 classes × 3 rungs = 36 | yes (§3.1) | MLB and NFL floors pass at z ≤ −2.8. NFL ceilings fail against F. NBA, NCAAB, NCAAF and NHL null or worse |
| CLA-288-B | The same on spreads | 3 | 4 sports × 2 × 3 = 24 | yes | NFL: empirical beats normal at the 85% rung. Side split null except at 85% (z −1.7). NCAAB: empirical better at the 95% claim |
| CLA-288-C | Recency weighting (half-life 3 seasons) beats equal weights | 1 | NFL, MLB | yes | null (≤ 0.3 ×10⁻⁴) |

That is seven tested versions in total. With 60 cells, a Bonferroni z of about 3.1 holds for every MLB cell against V1 (z −3.7 to −13.7). Against F it holds for every MLB cell except the ceiling at the 85% rung (z −2.5). It also holds for the NFL floor against F at the 90% rung (z −3.5) and against V1 at the 95% rung (z −4.0). The NFL floor against F at the 85% rung (z −2.8) does not survive it. **Untouched holdout:** every game from Dec 27, 2026 on (NFL weeks 17–18 and playoffs, the rest of NCAAB and NBA 2026-27), and the entire 2027 MLB season.

## 9. Promotion criteria (nothing promoted by this brief)

- **P1, audit replacement for NO-total `sharp_p` (MLB first, NFL optional).** Replace the normal shift at `prewarm_pool.py:813` with `p_engine` in shadow, logged beside it. Promote only if all of the following hold:
  - on forward graded Kalshi total legs at 85c+, at least 300 legs on at least 20 dates, engine Brier < formula Brier with **t ≥ 3.0**;
  - engine calibration within 1.5 pp of the hit rate;
  - the engine is not worse than the tight mid (the mid stays the leg probability);
  - Blaine has seen the result and said yes.

  Until then the shadow row only carries `p_live_formula` and the flags.
- **P2, side-specific NFL spread engine.** Switch on `("spread","nfl")` in `SIDE_ACTIVE` only if V2 beats V1 on forward NFL games with t ≥ 3.0 and narrows the engine–mid gap on Kalshi spread floors. Count it as a new ledger version.
- **P3, EXT-002b goalie tag and EXT-003 price band and quote role.** These stay log-only. They would need a new hypothesis and a new forward test to become inputs. None is proposed.
- **No change to ticket construction from any of these.**
  - Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. `prebet_audit` checks both.
  - Dabble slips stay at exactly 16 legs; `dabble_annotation` checks this. The engine does not apply to Dabble.
  - If a shadow flag ever argued against a booster rung that is at its exposure cap, the replacement is a different game, never a tighter rung on the same game. The consumers never move rungs.

## 10. Impact by priority area

| Priority | Effect of this prototype |
|---|---|
| Protected star floors | None. The engine covers game lines only; `prebet_audit` enforces `*PROT` on YES props and Protected Picks on the ticket |
| Right-tail breakouts | None. No player-level logic |
| Independent tail-total and spread boosters | **Grading.** NFL NO-over boosters are graded correctly by the live formula to about 21 points. MLB NO-over legs will be over-rated by about 2.5 pp when the season starts. NFL and NCAAB spread rungs are mis-graded by an SD-only normal (1.6–3.8 pp too low on NFL rungs at the 85% claim, 1.7 pp too high on NCAAB rungs at the 95% claim). No quoted rung is mispriced by the market |
| Dabble 16-leg accuracy | Not applicable (no game-line ladder). The 16-leg rule is checked |
| Combo multiplier efficiency | `ticket_value` prices the half-spread in dollars. The example $5.00 ticket (three cross-game NFL floors plus one `*PROT` prop) pays $6.21 at asks against $4.84 expected at mids, a $0.16 half-spread cost |
| Pre-bet and post-mortem audit | Shadow rows with `p_engine`, `p_live_formula`, flags, price band and goalie bucket, plus a `prebet_audit` block with rule checks |

## 11. What I could not verify

- Whether any MLB NO-total leg was ever placed with a formula-shifted `sharp_p`. There are no MLB legs in `legs_all.jsonl` (Dec 1–25), so the MLB finding is about the next season.
- The live spread pricer itself. I tested a spread-centred analogue, not `normal_margin_cover`'s moneyline-centred mean.
- Kalshi ladder results for Dec 26. No graded results for that snapshot were opened, so §5 compares prices only.
- NHL. There are 139 lined games of 2026-27 here; CLA-084's three-season NHL tables have exact scores but no closing totals readable in this session.
- The real-leg join covers 26% of pregame total legs (94 of 364).

## 12. Safety record

- No database, `-wal`/`-shm` file or box-store snapshot was opened, and there was no recursive scan of `data/`.
- No bets, RFQs, orders or cash-outs. No production file edited, no daemon touched, no git state changed. No secrets read or printed.
- Files written: this report and `research/claude_architect/reports/CLA-288_scripts/`, which holds the prototype, consumers, tests, schema, README, probes and outputs. `wf_legs.jsonl` is a 37 MB regenerable output.
- Two shell commands were refused by the session's permission layer: one with command substitution and one chaining `git -C … log`. Neither was needed for a result. The `prewarm_pool.py` commit ID in §6 comes from an earlier `git log` in this session.

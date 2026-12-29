# CLA-066 — NFL micro-process backtest: uncatchable throws, first reads, pressure splits and run blocking

**Author:** Claude Architect (Worker 6) | **Date:** 2026-12-26 (PT) | **Status:** research and spec only. No production code, database, daemon, order or commit was touched.

**Evidence tags:** [M] measured in this run; [V] verified by reading the file; [C] cited from another repo document; [P] my assumption or prior.

**Scope:** catalog items NFL-01 to NFL-11 (`research/discovery/niche_micro_stats_catalog.md`). The general PFF feed design is in CLA-050 and the coverage-shell model is in CLA-027; this report reuses both and does not repeat them.

---

## 1. Summary

1. **Most of the eleven micro-stats could not be backtested in this session, and I did not invent results for them.** The runner refused Python, DuckDB and every gzip reader. FTN charting, PFR advanced stats and NGS files are not inside the repo (the tactical builder reads them from `/workspace/nfl_cos050_051/raw`, which is outside the allowed directory) [V]. Play-by-play (`.csv.gz`) and participation (`.parquet`) are on disk but unreadable with the permitted tools. So NFL-03 (FTN catchable), NFL-05, NFL-07, NFL-08, NFL-09, NFL-10 and the man-coverage half of NFL-06 have **no new number here**. Section 8 gives the Freebuff jobs that run them.
2. **What I did run:** a walk-forward backtest in `jq` on nflverse weekly player stats, 2020–2026 (37,281 player-games, 69,247 legs), using labeled proxies: CPOE-based quarterback inaccuracy (NFL-01), receiver catch rate (NFL-03/11), sack-rate mismatch (NFL-04), quarterback rush share (NFL-06) and depth of target. Test seasons 2022–2026, 104 week clusters, 128 feature × leg-class tests.
3. **The proxies do not improve leg accuracy.** 2 of 128 tests improved the Brier score with a 95% interval below zero; 12 worsened it with an interval above zero; 36 improved at the point estimate. The quarterback inaccuracy proxy improved 0 of 16 leg classes and significantly worsened 2 (§5.2).
4. **The Anthony Richardson question, in leg terms:** when the expected starter is in the worst tenth for prior accuracy, his receivers' reception floors hit 91.3% against 91.7% for everyone else (difference −0.4 points, interval −2.6 to +1.9, 587 flagged legs). Receiving-yard floors hit 85.3% against 83.8%. No effect is detectable. The likely reason: a floor rung set from the receiver's own last 10 games already contains that quarterback's throws.
5. **Three things did move leg outcomes** (§5.4–5.5). All are leads for shadow tracking, not proven edges:
   - **New quarterback–receiver pairing** (exploratory): reception floors 89.7% vs 92.3% (−2.5 points, interval −4.5 to −0.6); receiving-yard floors 81.4% vs 84.9% (−3.5, −6.7 to −0.4). Whether the new quarterback is more or less accurate made no difference.
   - **Receiver on a hot catch-rate run** (top tenth relative to position): More at the trailing median hit 40.5% vs 45.1% (−4.6, −8.3 to −0.9), better than baseline in 5 of 5 folds; reception floors 89.1% vs 92.0% (−2.9, −5.4 to −0.3).
   - **Pressure mismatch** (sack-prone quarterback against a high-sack defense, top tenth): pass-yard floors 82.9% vs 88.2% (−5.3, −10.3 to −0.4). This is 1 of 12 pressure contrasts, so treat it as weak.
6. **PFF `accuracy_percent` is adjusted completion percentage, not ball-placement charting.** It equals (completions + drops) / aimed passes to within 0.05 points for every quarterback with 20+ aimed passes, and aimed passes = attempts − throwaways − spikes − batted − hit-as-thrown exactly [M]. So `100 − accuracy_percent` counts every aimed incompletion that was not a drop, including passes a defender broke up. Richardson's 31.4% is 27 of 86 aimed passes. The 21% Blaine saw must come from a narrower off-target definition; it sits at the best end of the PFF range (20.8% to 35.0% across 35 qualified quarterbacks).
7. **Directional overthrows and underthrows (NFL-02) exist in no local or free field.** They need new charting. §6.2 gives the charting schema.
8. **Baseline calibration found on the way** (§5.1): a floor at a player's 10-game minimum is a 90% leg for receptions (91.6%) and completions (89.8%), but not for pass yards (87.3%) or receiving yards (84.0%). Receiving-yard floors need the deeper rung (0.6 × the minimum) to reach 90.7%.
9. **Recommendation:** reject the aggregate inaccuracy proxy as a leg adjuster. Shadow three flags (`new_pairing`, `hot_catch`, `press_mismatch`). Run the FTN, PFR, NGS and participation jobs on Freebuff. Nothing here changes the live posture: NFL props stay excluded (`nfl_props.exclude_all = true`) [C: CLA-012 line 61].

---

## 2. What was and was not available

| Catalog item | Exact source | Local state in this run | Result here |
|---|---|---|---|
| NFL-01 QB off-target % | PFF `accuracy_percent`; PFR `passing_bad_throw_pct`; FTN `is_catchable_ball` | PFF: one snapshot (2026-12-26), no history. PFR and FTN: not in repo | Proxy only (CPOE) [M]; PFF definition audit [M] |
| NFL-02 Directional over/under | New charting | Does not exist | None. Schema in §6.2 |
| NFL-03 Catchable target rate | FTN `is_catchable_ball` | Not in repo | Proxy only (catch rate) [M] |
| NFL-04 Time-to-throw × pressure | PFF, NGS, PFR | PFF snapshot only | Proxy only (sack rates) [M] |
| NFL-05 Blitz rate and response | FTN `n_blitzers`, `read_thrown` | Not in repo | None new; prior null result cited (§5.6) |
| NFL-06 Scrambles vs man | PBP + participation | PBP gzip and participation parquet unreadable here; 2026 participation not published [C] | Rush-share proxy only [M] |
| NFL-07 First-read share | FTN `read_thrown` | Not in repo | None |
| NFL-08 Red-zone snap share | Participation `offense_players` | Unreadable here; no 2026 file | None |
| NFL-09 8+ box rate | NGS, FTN, participation | Not in repo / unreadable | None new; prior null result cited (§5.6) |
| NFL-10 Yards before contact | PFR rushing | Not in repo | None |
| NFL-11 Drops, contested, route role | PFF receiving | One snapshot | Proxy only (catch rate, depth) [M] |

Two schema facts I could verify without a parquet reader. The 2025 participation file's footer names `defenders_in_box`, `defense_man_zone_type`, `defense_coverage_type`, `number_of_pass_rushers`, `offense_players`, `route`, `time_to_throw` and `was_pressure` [V]. So for 2023–2025, time to throw, pressure and rusher counts are available at play level from participation as well as from FTN.

The paid PFF feed was used for a same-date definition check only (§3). It was not joined to any earlier game.

---

## 3. PFF accuracy: what the column measures [M]

Source: `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` (96 rows).

- `accuracy_percent = 100 × (completions + drops) / aimed_passes`. Largest absolute gap over quarterbacks with 20+ aimed passes: 0.049 points (rounding).
- `aimed_passes = attempts − thrown_aways − spikes − bats − hit_as_threw`. Largest gap: 0.
- Richardson: 53 completions + 6 drops = 59 of 86 aimed = 68.6%. His 39 incompletions split into 6 drops, 3 throwaways, 3 hit-as-thrown and 27 others. The 27 are the "inaccurate" 31.4%, and they include defended passes.
- nflverse agrees on volume: 53 of 92, attempt-weighted CPOE −6.1. His three starts were weeks 12, 14 and 15 (CPOE −8.1, −0.1, −9.4).
- Across the 35 quarterbacks with 150+ attempts (all 35 matched nflverse by name with identical attempts), PFF inaccuracy ranges 20.8% to 35.0%, mean 25.9%. Richardson's 31.4% would rank about fifth worst if he qualified.
- PFF inaccuracy correlates 0.83 with negative season CPOE and 0.91 with raw incompletion percentage. This supports CPOE as a stand-in for the aggregate measure. It is a same-date description, not a backtest.
- Mean time to throw is 2.89 s. It correlates 0.73 with scramble rate and 0.43 with sack rate across those 35.

Consequence for the store: keep three separate columns with provider and denominator (`pff_adj_incompletion`, `pfr_bad_throw`, `ftn_uncatchable`). They are different quantities. The catalog reports Richardson's PFR bad-throw rate as 20.7% in week 14 and 33.3% in week 15 [C]; I could not open that file.

---

## 4. Backtest design

**Data.** `data/raw/nfl_week_2020..2025.csv` and `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` (nflverse weekly player stats, regular season and playoffs, 2026 through week 16). 37,281 QB/RB/WR/TE player-games with at least one pass attempt, target or carry.

**Legs.** For each player-game with 10 prior games (no older than the previous season), three leg types are built from the player's own prior 10 values of the stat:

| Leg type | Rung | Stands for | Nominal rate |
|---|---|---|---|
| `floor` | stat ≥ 10-game minimum | 90%+ protected YES floor | 10/11 = 90.9% |
| `floor2` | stat ≥ 0.6 × minimum (rounded down) | Safer floor rung | above 90.9% |
| `ceil` | stat ≤ 10-game maximum | NO on a ceiling rung; a miss is a blow-up | 90.9% |
| `more` | stat > 10-game median (ties dropped) | Dabble More/Less at a naive line | 50% |

Markets: receptions and receiving yards (WR/TE averaging 4+ targets over the window), pass yards and completions (expected starters; window = last 10 games with 15+ attempts). Floors need a minimum of 1 reception, 10 receiving yards, 100 pass yards or 8 completions.

**Point-in-time rules.** Every feature uses games in strictly earlier weeks. The expected starter is the team's primary passer in its previous game, not the passer of the game being predicted. That rule matched the actual primary passer in 86.4% of team-games on the 2023–2026 subset. Quarterback features use his last 8 games and need 60+ attempts.

**Baseline.** Walk-forward base rate per market and leg type: `p0 = (hits + 1) / (n + 2)` on all earlier seasons. **This is not the production NFL model and not a closing line**; neither can be run or read here. It answers a narrower question: does the feature add anything to a rung already set from the player's own recent games?

**Ablation.** For each feature, tercile cutpoints come from the training seasons only. The feature model predicts the training hit rate of the tercile, shrunk toward `p0` with 50 pseudo-legs. Folds: test 2022, 2023, 2024, 2025, 2026, each trained on all earlier seasons.

**Metrics.** Hit rate, Brier score, log loss, feature coverage, and paired differences against the baseline with cluster-robust 95% intervals. Clusters are NFL weeks (season × week, 104 clusters). A week spans several game dates, so this is coarser than date clustering and gives intervals at least as wide.

**Features tested (all proxies).**

| Name | Formula (sums over the prior window) | Proxy for |
|---|---|---|
| `inacc` | −Σ(cpoe × att) / (Σatt + 150), expected starter, last 8 games | NFL-01 aggregate inaccuracy |
| `incomp` | 1 − (Σcmp + 96.75) / (Σatt + 150) | NFL-01, cruder |
| `qsk` | (Σsacks + 9.75) / (Σatt + Σsacks + 150) | NFL-04 QB side |
| `dsk` | sacks the opposing defense recorded / dropbacks it faced, its last 8 games | NFL-04 defense side |
| `press` | `qsk × dsk / 0.065` | NFL-04 interaction |
| `dcmp` | opponent Σcmp / Σatt allowed, last 8 | Coverage quality |
| `qrush` | Σcarries / (Σatt + Σsacks + Σcarries) | NFL-06 (designed runs included) |
| `catchrel` | receiver Σrec / Σtgt over 10 games − 2020 position mean | NFL-03 / NFL-11 |
| `adotrel` | receiver Σair yards / Σtgt − 2020 position mean | Depth adjustment |
| `dinacc` | `inacc` of expected starter − same quantity for the team passing in the receiver's 10 window games | QB change, signed |
| `new_pairing` | expected starter was primary passer in ≤ 3 of the receiver's 10 window games | QB change, unsigned |

---

## 5. Results

### 5.1 Baseline hit rate and calibration (test seasons 2022–2026) [M]

| Market | Leg | n | Hit rate | Baseline p0 | Brier | Log loss | Median rung |
|---|---|---:|---:|---:|---:|---:|---:|
| Receptions | floor | 5,443 | 91.6% | 91.8% | 0.0766 | 0.2876 | 1 |
| Receptions | floor2 | 2,495 | 97.2% | 97.5% | 0.0273 | 0.1283 | 1 |
| Receptions | ceil | 7,252 | 94.3% | 94.1% | 0.0541 | 0.2198 | 8 |
| Receptions | more | 6,505 | 44.5% | 45.5% | 0.2472 | 0.6876 | 4 |
| Receiving yards | floor | 3,169 | 84.0% | 84.9% | 0.1345 | 0.4401 | 18 |
| Receiving yards | floor2 | 1,734 | 90.7% | 91.3% | 0.0848 | 0.3112 | 15 |
| Receiving yards | ceil | 7,252 | 92.0% | 91.7% | 0.0740 | 0.2799 | 104 |
| Receiving yards | more | 7,209 | 46.1% | 46.1% | 0.2485 | 0.6902 | 43.5 |
| Pass yards | floor | 1,644 | 87.3% | 88.3% | 0.1106 | 0.3803 | 145 |
| Pass yards | floor2 | 464 | 96.6% | 97.4% | 0.0333 | 0.1509 | 112 |
| Pass yards | ceil | 1,924 | 91.4% | 91.6% | 0.0789 | 0.2944 | 340 |
| Pass yards | more | 1,918 | 48.5% | 45.7% | 0.2507 | 0.6945 | 237.5 |
| Completions | floor | 1,874 | 89.8% | 89.3% | 0.0920 | 0.3307 | 14 |
| Completions | floor2 | 997 | 98.5% | 98.5% | 0.0148 | 0.0781 | 9 |
| Completions | ceil | 1,924 | 92.0% | 92.1% | 0.0737 | 0.2792 | 29 |
| Completions | more | 1,863 | 48.5% | 47.7% | 0.2500 | 0.6931 | 21.5 |

Reading it:

- **Protected floors.** The walk-forward base rate is well calibrated on floors and ceilings (largest gap 1.0 point; the one larger gap in the table is 2.8 points on pass-yard More legs). Against the nominal 90.9%, reception and completion floors hold; pass-yard floors fall 3.6 points short and receiving-yard floors 6.9 points short. Yardage drifts more than counts.
- **Upper-tail misses.** A player beat his 10-game maximum in 5.7% of games for receptions, 8.0% for receiving yards, 8.0% for completions and 8.6% for pass yards (nominal 9.1%). Season by season the range was 4.8% to 6.6% for receptions and 6.6% to 10.2% for pass yards.
- **Interval coverage.** The 10-game minimum-to-maximum band held 88.0% of reception outcomes, 82.4% of receiving-yard, 81.9% of completion and 79.9% of pass-yard outcomes (nominal 81.8%).
- **More/Less.** More at the trailing median won 44.5% to 48.5%. That is regression in a sample selected for recent volume. It does not transfer to a book line, which already prices it.

### 5.2 Feature ablation, all 128 tests [M]

Negative ΔBrier means the feature helped. "Sig. better / worse" counts tests whose 95% interval excludes zero.

| Feature | Tests | Better at point estimate | Pooled ΔBrier | Sig. better | Sig. worse |
|---|---:|---:|---:|---:|---:|
| `inacc` (NFL-01 proxy) | 16 | 2 | +0.000102 | 0 | 2 |
| `incomp` | 16 | 7 | +0.000061 | 0 | 2 |
| `qsk` | 16 | 3 | +0.000174 | 0 | 4 |
| `dsk` | 16 | 1 | +0.000135 | 0 | 0 |
| `press` (NFL-04 proxy) | 16 | 4 | +0.000074 | 0 | 1 |
| `dcmp` | 16 | 5 | +0.000011 | 0 | 1 |
| `qrush` (NFL-06 proxy) | 16 | 4 | +0.000049 | 0 | 1 |
| `catchrel` (NFL-03/11 proxy) | 8 | 6 | −0.000148 | 1 | 0 |
| `adotrel` | 8 | 4 | +0.000014 | 1 | 1 |
| **Total** | **128** | **36** | | **2** | **12** |

With 128 tests, about 3 would fall below zero by chance alone. Two did. The two are `catchrel` on reception More legs and `adotrel` on the deeper receiving-yard floor. Log loss agrees: 1 test significantly better, 12 worse.

Feature coverage: 100% of quarterback legs; 97.5% to 98.4% of receiver legs for quarterback features (missing when the expected starter has under 60 prior attempts); 100% for defense and receiver features.

### 5.3 The quarterback inaccuracy proxy in detail [M]

Tercile hit rates are test-season outcomes, ordered most accurate → least accurate expected starter.

| Market | Leg | n | ΔBrier [95% interval] | ΔLog loss | Folds better | Hit rate by tercile |
|---|---|---:|---|---:|---:|---|
| Receptions | floor | 5,443 | +0.00005 [−0.00007, +0.00018] | +0.0004 | 2/5 | 91.8 / 91.3 / 91.8 |
| Receptions | floor2 | 2,495 | +0.00001 [−0.00005, +0.00008] | +0.0004 | 2/5 | 98.2 / 96.8 / 96.7 |
| Receptions | ceil | 7,252 | +0.00004 [−0.00004, +0.00011] | +0.0004 | 0/5 | 94.2 / 94.1 / 94.4 |
| Receptions | more | 6,505 | +0.00029 [+0.00006, +0.00051] | +0.0006 | 0/5 | 44.2 / 45.2 / 44.0 |
| Receiving yards | floor | 3,169 | +0.00025 [−0.00010, +0.00060] | +0.0011 | 3/5 | 84.4 / 84.6 / 83.1 |
| Receiving yards | floor2 | 1,734 | +0.00022 [−0.00002, +0.00045] | +0.0014 | 0/5 | 90.9 / 91.2 / 90.2 |
| Receiving yards | ceil | 7,252 | 0.00000 [−0.00005, +0.00006] | 0.0000 | 3/5 | 92.0 / 92.9 / 91.1 |
| Receiving yards | more | 7,209 | +0.00024 [+0.00010, +0.00039] | +0.0005 | 1/5 | 46.5 / 45.6 / 46.2 |
| Pass yards | floor | 1,644 | +0.00005 [−0.00016, +0.00026] | +0.0003 | 2/5 | 87.1 / 87.0 / 87.9 |
| Pass yards | floor2 | 464 | +0.00005 [−0.00025, +0.00035] | +0.0024 | 2/5 | 97.8 / 95.6 / 95.8 |
| Pass yards | ceil | 1,924 | +0.00010 [−0.00006, +0.00026] | +0.0007 | 3/5 | 92.3 / 91.9 / 90.0 |
| Pass yards | more | 1,918 | −0.00029 [−0.00107, +0.00049] | −0.0006 | 2/5 | 46.6 / 47.3 / 51.3 |
| Completions | floor | 1,874 | +0.00008 [−0.00021, +0.00037] | +0.0004 | 1/5 | 89.5 / 90.3 / 89.5 |
| Completions | floor2 | 997 | +0.00007 [−0.00005, +0.00019] | +0.0035 | 2/5 | 98.7 / 98.1 / 98.6 |
| Completions | ceil | 1,924 | +0.00016 [−0.00007, +0.00039] | +0.0011 | 2/5 | 93.1 / 91.6 / 91.3 |
| Completions | more | 1,863 | −0.00012 [−0.00067, +0.00043] | −0.0002 | 3/5 | 45.8 / 51.3 / 48.3 |

Two patterns are visible but neither clears the bar. The deeper reception floor falls from 98.2% to 96.7% as the starter gets less accurate. Inaccurate quarterbacks beat their own ceilings slightly more often (completions 93.1% → 91.3%, pass yards 92.3% → 90.0%), which is regression toward league-average accuracy.

**Worst-tenth contrast** (cutpoint from training seasons; flagged = least accurate tenth of expected starters):

| Market | Leg | Flagged n | Flagged hit | Rest hit | Difference [95% interval] |
|---|---|---:|---:|---:|---|
| Receptions | floor | 587 | 91.3% | 91.7% | −0.4 [−2.6, +1.9] |
| Receptions | floor2 | 319 | 96.6% | 97.3% | −0.7 [−2.9, +1.5] |
| Receiving yards | floor | 387 | 85.3% | 83.8% | +1.4 [−2.4, +5.3] |
| Receiving yards | floor2 | 218 | 89.9% | 90.9% | −1.0 [−5.4, +3.5] |
| Receptions | ceil | 731 | 94.3% | 94.3% | 0.0 [−1.8, +1.7] |
| Receiving yards | ceil | 731 | 90.6% | 92.2% | −1.6 [−4.1, +0.9] |
| Receptions | more | 670 | 43.6% | 44.6% | −1.0 [−5.1, +3.1] |
| Receiving yards | more | 728 | 46.2% | 46.1% | +0.1 [−3.6, +3.7] |
| Completions | floor | 223 | 89.7% | 89.8% | −0.1 [−4.4, +4.2] |
| Pass yards | floor | 201 | 88.6% | 87.2% | +1.4 [−3.0, +5.8] |
| Completions | ceil | 219 | 93.2% | 91.8% | +1.3 [−2.2, +4.8] |
| Pass yards | ceil | 219 | 90.4% | 91.5% | −1.1 [−5.3, +3.2] |

Restricting to games where the expected starter did start changes nothing (reception floor 91.5% vs 91.9%; the receiving-yard ceiling gap closes to 91.7% vs 91.8%).

**Power.** The reception-floor contrast has a standard error of about 1.15 points, so it would detect a true gap of roughly 3.2 points at 80% power. A smaller effect cannot be ruled out.

### 5.4 Catch rate, depth and pressure [M]

`catchrel` tercile hit rates, lowest → highest prior catch rate relative to position:

| Market | Leg | ΔBrier [95% interval] | Folds better | Hit rate by tercile |
|---|---|---|---:|---|
| Receptions | more | −0.00044 [−0.00079, −0.00009] | 5/5 | 48.2 / 43.7 / 41.8 |
| Receiving yards | more | −0.00028 [−0.00062, +0.00006] | 5/5 | 49.1 / 45.9 / 43.4 |
| Receiving yards | floor | −0.00024 [−0.00053, +0.00004] | 4/5 | 82.2 / 86.8 / 83.2 |
| Receptions | ceil | −0.00005 [−0.00012, +0.00003] | 4/5 | 93.0 / 94.7 / 95.1 |
| Receptions | floor | +0.00004 [−0.00007, +0.00015] | 3/5 | 91.7 / 92.7 / 90.6 |

Top-tenth contrasts:

| Flag (top tenth) | Market, leg | Flagged n | Flagged | Rest | Difference [95% interval] |
|---|---|---:|---:|---:|---|
| `catchrel` | Receptions, more | 781 | 40.5% | 45.1% | −4.6 [−8.3, −0.9] |
| `catchrel` | Receiving yards, more | 880 | 42.4% | 46.6% | −4.2 [−7.4, −1.0] |
| `catchrel` | Receptions, floor | 634 | 89.1% | 92.0% | −2.9 [−5.4, −0.3] |
| `catchrel` | Receiving yards, floor | 397 | 81.6% | 84.3% | −2.7 [−6.7, +1.3] |
| `catchrel` | Receptions, ceil | 886 | 95.6% | 94.1% | +1.5 [−0.1, +3.1] |
| `press` | Pass yards, floor | 263 | 82.9% | 88.2% | −5.3 [−10.3, −0.4] |
| `press` | Pass yards, more | 312 | 43.3% | 49.6% | −6.3 [−12.9, +0.3] |
| `press` | Completions, floor | 297 | 86.9% | 90.3% | −3.4 [−7.6, +0.8] |
| `press` | Receptions, floor | 872 | 90.1% | 91.9% | −1.8 [−3.9, +0.4] |
| `qsk` | Receiving yards, floor | 512 | 81.4% | 84.5% | −3.1 [−6.8, +0.6] |

Interpretation:

- **Catch rate regresses.** A receiver whose last 10 games show an unusually high catch rate goes under his trailing median more often, and his floor (set during the hot run) is less safe. This is the result closest to the catalog's logic that catch rate is partly luck (catchable balls × hands). It argues for building the FTN catchable-target version, which separates the receiver's part from the quarterback's.
- **Depth matters for yardage floors.** The deeper receiving-yard floor hit 93.1% for short-target receivers and 88.0% for deep-target receivers (ΔBrier −0.00038, interval −0.00075 to −0.00001, 4 of 5 folds).
- **Pressure mismatch** points the same way on every quarterback floor, but only one interval excludes zero.

### 5.5 Quarterback change (exploratory) [M]

I added this test after seeing §5.3, so it is not pre-registered. 51,414 receiver legs from 2020–2026; 20.8% are new pairings.

| Market | Leg | New pairing n | New pairing | Settled pairing | Difference [95% interval] |
|---|---|---:|---:|---:|---|
| Receptions | floor | 1,431 | 89.7% | 92.3% | −2.5 [−4.5, −0.6] |
| Receiving yards | floor | 748 | 81.4% | 84.9% | −3.5 [−6.7, −0.4] |
| Receptions | floor2 | 592 | 98.0% | 97.2% | +0.8 [−0.5, +2.1] |
| Receiving yards | floor2 | 367 | 89.9% | 91.3% | −1.3 [−4.4, +1.7] |
| Receptions | more | 1,752 | 42.6% | 45.7% | −3.1 [−5.7, −0.4] |
| Receiving yards | more | 1,925 | 43.7% | 46.9% | −3.1 [−6.0, −0.3] |
| Receptions | ceil | 1,936 | 94.3% | 94.2% | +0.1 [−1.2, +1.3] |
| Receiving yards | ceil | 1,936 | 91.7% | 92.0% | −0.3 [−1.7, +1.1] |

Direction does not matter. Among new pairings, when the incoming quarterback was at least 1 CPOE point *less* accurate than the passing in the receiver's window, reception floors hit 90.3% (n 445); when at least 1 point *more* accurate, 88.2% (n 527). Difference +2.1 [−1.4, +5.6], the wrong sign for the accuracy story. The signed delta `dinacc` as a tercile feature improved nothing and significantly worsened both first-rung floors.

So the usable signal is "the pairing is new", which also captures a receiver changing teams. It lowers first-rung floors by 2.5 to 3.5 points and does not raise blow-up risk.

### 5.6 Existing evidence on the charting features I could not run [C]

CoS-061 Track B already tested FTN blitz and box counts, NGS separation and 8+ box rate, and depth-of-target coverage proxies against a recalibrated closing line (`research/matchup_features/cos061_tactical/results.json`, 28,409 NFL rows, 2024 and 2025 folds, 388 games):

- Linear Track B: ΔBrier +0.001255 [+0.000441, +0.002044], 0 of 2 folds better.
- Gradient-boosted Track B: +0.000227 [−0.000208, +0.000669], 0 of 2 folds.
- Interaction terms against main effects: +0.000433 [+0.000141, +0.000726] (worse).
- Rush yards, combined model: −0.000442 [−0.001324, +0.000493].
- The 85–95% band had zero rows, so that study says nothing about protected floors.

CLA-027 lists two further nulls for coverage and pressure proxies (FBQ-366, FBQ-412). The prior for NFL-05 and NFL-09 as mean-shift terms against the close is therefore poor. Their open question is the tails, which no study has tested.

---

## 6. Exact feature formulas

Notation. `τ` = decision time (kickoff − 60 min). `G(q, N)` = the last N games of entity q with kickoff before τ and data published before τ. Sums run over `G`. `post(x, n; π, k) = (x + kπ) / (n + k)`. Every row stores provider, numerator, denominator and the first and last game date used.

### 6.1 NFL-01 Aggregate inaccuracy (three providers, never mixed)

```
pff_adj_incompletion = 1 − (Δcompletions + Δdrops) / Δaimed_passes          # weekly deltas of the snapshot, CLA-050 §4
pfr_bad_throw        = post(Σ passing_bad_throws, Σ(attempts − throwaways − spikes); π_lg, k = 150)   [P: PFR denominator]
ftn_uncatchable      = Σ 1[target ∧ ¬is_catchable_ball ∧ ¬is_throw_away ∧ ¬spike] / Σ 1[target ∧ ¬is_throw_away ∧ ¬spike]
qb_inacc_proxy       = − Σ(cpoe_g · att_g) / (Σ att_g + 150),  G(qb, 8), Σatt ≥ 60                      # tested in §5
inacc_depth_adj      = inacc − (a + b · aDOT),  (a, b) fitted on earlier seasons only
```

### 6.2 NFL-02 Directional misses (new charting required)

```
over_rate_b  = Σ 1[miss_dir = over  ∧ bucket = b] / Σ 1[aimed ∧ bucket = b]
under_rate_b = Σ 1[miss_dir = under ∧ bucket = b] / Σ 1[aimed ∧ bucket = b]
bucket b ∈ {behind LOS, 0–9, 10–19, 20+ air yards};  split again by was_pressure
```

Charting row: `game_id, play_id, passer_id, target_id, air_yards, miss_dir ∈ {none, over, under, wide_inside, wide_outside, behind}, was_pressure, charter_id, charted_ts`. Double-chart 10% of plays and require agreement κ ≥ 0.70 before use [P]. Direction must not be inferred from CPOE.

### 6.3 NFL-03 Catchable targets

```
rec_catchable_rate = post(Σ catchable targets, Σ charted targets; π_pos, k_pos)      # throwaways and spikes excluded
exp_catchable_tgts = projected_targets × rec_catchable_rate
catch_rate_rel     = Σ rec / Σ tgt over G(receiver, 10) − π_pos                       # tested in §5
hot_catch          = 1[catch_rate_rel ≥ 90th percentile of training seasons]
```

Starting `k_pos`: 47 targets (WR), 195 (TE) [C: CLA-050 §5.1]. FTN stores false on non-target plays, so the denominator is targets, not rows [C: catalog].

### 6.4 NFL-04 Time to throw × pressure

```
press_mismatch = qb_sack_rate × def_sack_rate / 0.065                                  # tested in §5 (sacks, not pressures)
ttt_x_press    = z(qb_avg_time_to_throw) × z(def_pressure_rate) + z(ol_pressure_allowed_rate)
def_pressure_rate = Σ team total_pressures / Σ team pass-rush snaps                    # sum counts first, then divide
```

### 6.5 NFL-05 Blitz

```
valid(play)    = 0 ≤ n_blitzers ≤ n_pass_rushers ≤ 11
def_blitz_rate = Σ 1[dropback ∧ valid ∧ n_blitzers ≥ 1] / Σ 1[dropback ∧ valid]
qb_chk_shift   = P(read_thrown ∈ {CHK, SD} | blitz) − P(read_thrown ∈ {CHK, SD} | no blitz)
```

**Anomalous counts.** The catalog reports blitzer counts of 52 and 63 in the 2026 file [C]; I could not open it. Rule: an invalid value becomes missing, never clipped, because clipping turns a typing error into a maximum blitz. Flag the play (`ftn_blitz_invalid = 1`). Drop a game from blitz features if more than 2% of its dropbacks are invalid [P]. Cross-check the trailing four-game team rate against PFR `times_blitzed / dropbacks` for the opposing quarterbacks, and use PFR if they differ by more than 10 points [P].

### 6.6 NFL-06 Scrambles against man coverage

```
r_man, r_zone = post(scrambles, dropbacks | coverage)          # 2023–2025 participation, per QB
m_def         = post(man snaps, coverage snaps; π_lg, k)        # opponent, prior season
exp_scr_rate  = s · (m_def · r_man + (1 − m_def) · r_zone)
s             = current-season scramble rate / career blended rate    # rescales to 2026 form
```

**Missing 2026 participation.** Labels are published after the postseason [C: CLA-027 §1]. Until then `m_def` comes from 2025 with weight 0.5, or 0.25 if the defensive coordinator changed [P], and the current scramble rate comes from 2026 play-by-play (`qb_scramble / qb_dropback`). Job J4 tests this fallback by hiding 2025 labels and predicting 2025 from 2024.

### 6.7 NFL-07 First-read share

```
first_read_share = Σ 1[target = player ∧ read_thrown = 1] / Σ 1[team target ∧ read_thrown = 1]
```

Screens (`SD`), checkdowns (`CHK`) and designed throws (`DES`) are kept as separate shares.

### 6.8 NFL-08 Red-zone snap share

```
rz_snap_share = Σ 1[player ∈ offense_players ∧ yardline_100 ≤ 20] / Σ 1[team offensive play ∧ yardline_100 ≤ 20]
i5_snap_share = same with yardline_100 ≤ 5
rz_opp_share  = (RZ targets + RZ carries) / (team RZ pass attempts + team RZ rushes)     # 2026 proxy, labeled as such
```

Store `rz_src ∈ {participation, pbp_touch_proxy}`. Report the 2023–2025 correlation between the two before the proxy is used.

### 6.9 NFL-09 and NFL-10 Run blocking

```
box8_rate      = Σ 1[rush ∧ box ≥ 8] / Σ 1[rush ∧ box > 0]            # zero = uncharted
box8_expected  = σ(logit(player box8_rate) + logit(def box8_rate) − logit(league box8_rate))
ybc_per_att    = post(Σ rushing_yards_before_contact, Σ carries; π_lg, k = 100)   [P]
yac_per_att    = post(Σ rushing_yards_after_contact,  Σ carries; π_lg, k = 100)
```

Box source: participation `defenders_in_box` for 2023–2025, FTN `n_defense_box` or NGS weekly for 2026.

### 6.10 NFL-11 and the pairing flag

```
tprr            = Δtargets / Δroutes                       # PFF only, forward only; PFF targets ≠ official targets [C: CLA-050]
contested_share = Δcontested_targets / Δtargets
adot_rel        = Σ air yards / Σ tgt − π_pos              # tested in §5
new_pairing     = 1[expected starter was primary passer in ≤ 3 of the receiver's last 10 games]   # tested in §5
```

---

## 7. Shadow output schema

One row per candidate leg per decision time. Written under `research/nfl_micro/shadow/<slate_date>/legs.parquet`. Read by nothing live.

| Column | Type | Note |
|---|---|---|
| `decision_ts`, `slate_date`, `season`, `week`, `game_id` | ts, date, int, int, str | Decision time is kickoff − 60 min |
| `player_id`, `player_name`, `team`, `opp`, `position` | str | gsis id; crosswalk per CLA-050 §3 |
| `venue` | str | `kalshi` or `dabble` |
| `market`, `rung`, `side` | str, float, str | `side ∈ {yes, no, more, less}` |
| `leg_class` | str | `protected_floor`, `ceiling_no`, `more_less` |
| `p_base` | float | Probability from the existing engine, copied unchanged |
| `expected_qb_id`, `expected_qb_src` | str | `prev_game_primary` or `depth_chart` |
| `qb_inacc_proxy`, `pff_adj_incompletion`, `pfr_bad_throw`, `ftn_uncatchable` | float | NULL when the source is absent |
| `catch_rate_rel`, `rec_catchable_rate`, `adot_rel`, `first_read_share` | float | |
| `press_mismatch`, `ttt_x_press`, `def_blitz_rate`, `qb_chk_shift` | float | |
| `exp_scr_rate`, `man_rate_src` | float, str | `man_rate_src ∈ {current, prior_season, league}` |
| `rz_snap_share`, `rz_src`, `box8_expected`, `ybc_per_att` | float, str, float, float | |
| `flag_new_pairing`, `flag_hot_catch`, `flag_press_mismatch`, `flag_deep_role` | int | 0/1; cutpoints frozen per season |
| `ftn_blitz_invalid_share` | float | Share of invalid blitz counts in the window |
| `p_shadow` | float | `p_base` shifted by the frozen log-odds table; never used for selection |
| `shadow_action` | str | `none`, `would_veto_floor`, `would_switch_player` |
| `src_vintage_json` | str | Provider, file hash, first and last game date, denominators |
| `outcome`, `stat_actual`, `graded_ts` | int, float, ts | Filled after settlement |

**Operating constraints the shadow layer must respect.** It is advisory and changes no ticket. If it is ever consumed:

- Protected Picks stays on for every Kalshi parlay.
- A Dabble slip stays at exactly 16 legs. A vetoed leg is replaced, never dropped.
- If the safer ceiling rung for a player is capped, the replacement is a different player at his safe rung. The rung is not tightened on the same player.

---

## 8. Freebuff backtest jobs

Freebuff has Python and network access; this runner does not. Any external download needs owner approval first [C: CLA-027 ticket C27-02]. All jobs share the settings below.

```yaml
common:
  mode: research_shadow            # writes no pick, no order
  decision_ts: kickoff - 60m
  split: walk_forward_by_season    # test 2023, 2024, 2025, 2026; train on all earlier seasons
  baselines:
    B0: order-statistic rungs from CLA-066_scripts (this report)
    B1: recalibrated closing line on research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  leg_classes: [protected_floor (p_base >= 0.90), ceiling_no, more_less]
  metrics: [hit_rate, band_calibration, paired_brier, paired_logloss, coverage, upper_tail_miss_rate]
  cluster: [game_date, game_id]    # report both; bootstrap 2000
  multiplicity: BH across every feature x leg_class in the job
  leak_checks: [future-row mutation test, same-game equality scan (CLA-027 L3), expected-QB uses previous game only]
  never: [master.db, pm.db, snapshots.db, port 8787, live models]
```

| Job | Inputs | Features | Question | Abort if |
|---|---|---|---|---|
| **J1** `nfl_micro_ftn_v1` | FTN charting 2022–2026, play-by-play 2022–2026 | NFL-01 `ftn_uncatchable`, NFL-03, NFL-05, NFL-07 | Does catchable-target rate beat raw catch rate on More legs and floors? Does first-read share add to target share? | Join rate FTN→PBP under 98%; invalid blitz share over 2% of dropbacks in any season |
| **J2** `nfl_micro_pfr_v1` | PFR weekly pass, rush, receive 2018–2026 | NFL-01 `pfr_bad_throw`, NFL-10 | Does charted bad-throw rate do what CPOE could not (§5.3)? Does yards before contact stabilize rush-yard floors? | PFR publish lag makes week-of rows unavailable at τ |
| **J3** `nfl_micro_ngs_v1` | NGS passing, rushing, receiving weekly | NFL-04 `ttt_x_press`, NFL-09, separation | Confirm or kill the pressure-mismatch lead on pass-yard floors | NGS minimum-attempt filter removes over 30% of legs |
| **J4** `nfl_micro_participation_v1` | Participation 2023–2025, play-by-play | NFL-06, NFL-08, box from `defenders_in_box` | Scramble split by coverage; red-zone snap share against touch proxy; **fallback test:** predict 2025 with 2024 labels only | Man/zone label coverage under 85% of dropbacks |
| **J5** `nfl_micro_confirm_v1` | Weekly stats, snap counts, real ladders (read-only export) | `new_pairing`, `hot_catch`, `adot_rel` | Pre-registered confirmation of §5.4–5.5, with zero-target games restored from snap counts and real rungs | Fewer than 500 flagged legs per class |
| **J6** `pff_accuracy_forward_v1` | Weekly PFF captures (CLA-050 capture layer) | `pff_adj_incompletion`, `tprr`, contested share | Forward only. No scoring until 6 weekly captures exist | Any use of the 2026-12-26 snapshot on earlier games |

Order: J5 first (cheap, uses data already in the repo), then J1 and J2, then J3 and J4. J6 waits for captures.

---

## 9. Wiring diffs for OpenCode (text only, not applied)

**D1. New research module; no production import.**

```
+ research/nfl_micro/__init__.py
+ research/nfl_micro/build_micro_features.py     # §6 formulas; input paths passed as arguments
+ research/nfl_micro/shadow_writer.py            # §7 schema; writes research/nfl_micro/shadow/<date>/legs.parquet
+ research/nfl_micro/tests/test_asof.py          # mutation test: poison week w, assert features for week w unchanged
+ research/nfl_micro/tests/test_ftn_validity.py  # 52 and 63 blitzers become missing, never clipped
```

**D2. `research/matchup_features/cos061_tactical/build_nfl_tactical.py` (research file).**

```
 FTN_COLS = [
     "nflverse_game_id", "nflverse_play_id",
     "n_defense_box", "n_blitzers", "is_contested_ball", "is_play_action", "is_screen_pass",
+    "n_pass_rushers", "is_catchable_ball", "is_throw_away", "is_drop", "read_thrown",
 ]
+def _valid_blitz(df):
+    ok = df.n_blitzers.between(0, 11) & df.n_pass_rushers.between(0, 11) & (df.n_blitzers <= df.n_pass_rushers)
+    df.loc[~ok, ["n_blitzers", "n_pass_rushers"]] = np.nan      # missing, not clipped
+    df["ftn_blitz_invalid"] = (~ok).astype(int)
+    return df
+# box counts of 0 are uncharted: exclude from box8 denominators
```

**D3. `models/v2/nfl/v3_sources.py` (production; proposal only, needs owner approval).**

```
  for season in range(2022,2027):
   m,p=fetch(f'.../ftn_charting/ftn_charting_{season}.csv','nfl','.csv');logs.append(m)
+ for kind in ('pass','rush','rec'):
+  for season in range(2018,2027):
+   m,p=fetch(f'.../pfr_advstats/advstats_week_{kind}_{season}.csv','nfl','.csv');logs.append(m)
+ for kind in ('passing','rushing','receiving'):
+  m,p=fetch(f'.../nextgen_stats/ngs_{kind}.csv.gz','nfl','.csv.gz');logs.append(m)
+ # every fetch log row keeps last_modified, so the as-of filter can prove vintage <= decision_ts
```

**D4. Shadow hook (research side only).** After the existing engine writes its candidate legs, `shadow_writer.py` reads that file, joins features, and writes the shadow parquet. It returns nothing to the engine. No change to ticket construction, Protected Picks settings or the 16-leg Dabble builder.

---

## 10. Promotion and rejection criteria

**Promote a feature from shadow to candidate only if all hold:**

1. Paired ΔBrier below zero with the date-clustered 95% upper bound below zero, pooled out of sample, and better in at least 4 of 5 folds.
2. Same sign against `B1` (the recalibrated close) on the clean panel.
3. For a floor flag: flagged-leg hit rate differs by at least 2 points, interval excluding zero, at least 500 flagged legs [P].
4. BH-adjusted q below 0.10 across the job's declared family.
5. Leak checks pass.
6. Six or more forward slate-weeks in shadow with the sign maintained.

**Reject if any holds:** the interval lies above zero; the point estimate is worse in 3 or more of 5 folds; feature coverage under 80%; the source vintage cannot be proven earlier than the decision time.

**Applied to today's results:**

| Feature | Verdict | Basis |
|---|---|---|
| `qb_inacc_proxy`, `incomp` as leg adjusters | **Reject** | 0 of 32 tests significantly better, 4 worse; worst-tenth floor gap −0.4 [−2.6, +1.9] |
| `qsk`, `dsk`, `dcmp`, `qrush` as tercile shifts | **Reject** | 0 significantly better, 6 worse |
| `dinacc` (signed QB change) | **Reject** | Wrong sign; both first-rung floors significantly worse |
| `new_pairing` flag | **Shadow**, confirm in J5 | Floors −2.5 and −3.5 points, intervals exclude zero; exploratory |
| `hot_catch` flag | **Shadow**, confirm in J5 | More −4.6 and −4.2; 5 of 5 folds; passes criteria 1 and 3 on B0 only |
| `adot_rel` on yard floors | **Shadow** | One significant class, 4 of 5 folds |
| `press_mismatch` top tenth | **Shadow**, test in J3 | One of 12 contrasts significant |
| NFL-02, -03 (FTN), -05, -07, -08, -09, -10 | **Untested** | Data not readable here |

No feature is promoted. None meets criterion 2, because the close could not be read in this run.

---

## 11. Limits of this report

- **Baseline.** B0 is a transparent rung baseline, not the production model and not a market price. A feature that fails against B0 could still matter elsewhere, and a feature that passes B0 may already be priced. No ROI is claimed anywhere.
- **Rungs are synthetic.** They are built from each player's last 10 games, not from Kalshi or Dabble ladders. Real Dabble lines sit near the market median, so the 44.5% to 48.5% More rate is not a tradable finding.
- **Proxies.** CPOE mixes quarterback placement with drops and coverage. Sack rate is not pressure rate. Quarterback rush share includes designed runs.
- **Expected starter.** The previous-game rule is right 86.4% of the time. A real depth-chart feed would be cleaner; the sensitivity check in §5.3 suggests it would not change the verdict.
- **Missing zero-stat games.** The weekly file has no row when a player records no stat. In 2025, 7 of 1,329 games (0.5%) in which a regular WR/TE played 20+ snaps had no row [M]. Floor hit rates are overstated by about that much.
- **Multiple testing.** Intervals are unadjusted. §5.5 was added after seeing §5.3.
- **Clusters** are NFL weeks, not single dates.
- **Tools.** All numbers come from `jq` in double precision. Parquet and gzip inputs were not read.

## 12. Files

All under `research/claude_architect/reports/CLA-066_scripts/`:

- `README.md` — the exact commands, in run order.
- `pg.jsonl` — player-game extract, 2020–2026.
- `legs.jsonl` — legs with features (QB and receiver markets).
- `legs_qbchg.jsonl` — receiver legs with the quarterback-change features.
- `eval_terciles.jsonl` — the 128 ablation rows behind §5.2–5.4.
- `eval_worst_decile.jsonl` — the top-tenth contrasts behind §5.3–5.4.

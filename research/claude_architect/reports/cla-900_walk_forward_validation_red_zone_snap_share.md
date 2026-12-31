# CLA-900 — Walk-forward validation: red-zone snap share (catalog NFL-08), pass 4

Claude Architect, Worker 3. Written 2026-12-30 (PT). Research, specification and shadow prototype only: no production code, database, order, RFQ, daemon or git state was touched.

Scope: NFL only (the feature exists only for the NFL). Standing rules are unchanged by this report: Protected Picks stay enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung is replaced by a different player, never by a tighter rung.

Evidence tags: **[M]** measured in this session from files on disk; **[C]** cited from an earlier on-disk report and not recomputed; **[P]** proposal or my reading.

This is the seventh brief on NFL-08. It builds on CLA-134 (first walk-forward), CLA-224 (prototype), CLA-319 (leg rules), CLA-413 (post-mortem), CLA-505 (cross-sport) and CLA-598 (live and sharp integration). It does not repeat their tests. It adds four things they could not do:

1. A frozen-specification **forward test on three untouched seasons (2024, 2025, 2026)** of the only cell that survived the first six briefs (CLA-598's low-snap touchdown result, found on 2022–2023).
2. A test of whether **2026 red-zone usage explains that cell** (the mechanism CLA-598 proposed).
3. A **perfect-information bound** on what any red-zone role feature could add to 90%+ yardage floors.
4. A check of whether **team red-zone finishing is a persistent trait**, using true red-zone trips from drive data (CLA-134's tail-total lead rested on a stand-in).

---

## 1. Verdict

**Reject red-zone snap share for promotion, for the seventh time. Withdraw the one candidate rule the family had produced. Keep one narrower model-calibration flag in shadow. $0 re-allocated.**

| Pipeline | Verdict | Basis (all [M] unless tagged) |
|---|---|---|
| 90%+ protected YES floors (yardage, receptions) | **Reject** | Even knowing the same game's red-zone allocation in advance moves a 91% scrimmage-yard floor by +1.3 ± 3.0 points (478 player-games). The as-of feature predicts that allocation at r = 0.07. Point estimate of the attainable gain is under 0.5 points |
| NO ceilings / NO anytime-touchdown at 85%+ | **Reject** | Model NO-touchdown legs at 85–90% hit 87.7% against 87.1% predicted on 2,193 forward legs. The low-snap split adds +1.0 ± 0.9 points forward. These are player NO ceilings, which the standing orders bar from live tickets in any case |
| CLA-598 rule G6 (block YES anytime-touchdown when last-4 snap share < 0.40) | **Withdraw as specified** | Discovery 2022–23: −3.3 ± 0.8 points (reproduced). Forward 2024–26: **−0.9 ± 0.7 points, z −1.37**, 2,635 legs. Walk-forward recalibration: Brier +0.00018 ± 0.00034 (no gain). It fails its own t ≥ 3.0 bar |
| Narrower flag: low-snap **receivers and tight ends** | **Shadow only** | Negative in both eras: −3.2 ± 1.1 (2022–23), **−4.2 ± 0.9, z −4.48** (2024–26, 1,066 legs). Walk-forward Brier change −0.0015 ± 0.0006 (z −2.64), short of 3.0. It is a defect of the box touchdown model, not a tested market edge: no priced panel exists |
| Red-zone tilt as the explanation of the snap effect | **Reject** | 2026: residual slope on red-zone tilt −0.31 ± 0.32 (z −0.98); on plain snap share +0.14 ± 0.05 (z 2.58). Inside the low-snap group, players with positive and negative red-zone tilt miss by the same amount |
| Tail-total and alt-spread boosters (CLA-134 finishing lead) | **Stays shadow; no further compute** | True red-zone touchdown rate by team: spread across teams 10.8 points against 11.3 expected from chance alone; split-half r = −0.04; prior rate against next game r = −0.04 (93 team-games) |
| Dabble 16-leg accuracy | **No change** | No leg class moved |
| Combo multiplier efficiency | **No change** | No leg probability changes, so no multiplier changes |
| Pre-bet audit and post-mortem | **One shadow field set, no gating** | Section 8 |

Four things to know before relying on the table:

1. **The exact catalog feature is still not computed, and its inputs are no longer on disk.** Section 2.
2. **Every touchdown result here is measured against the box model (the CLA-134 walk-forward logistic), not against a Kalshi quote.** The tracker panel holds no NFL legs, so there is no NFL mid to test against. Production anchors on min(model, mid), so a model defect only matters where the mid does not already correct it. That is untested.
3. **The receiver and tight-end refinement was not specified in advance.** The pre-registered pooled cell failed. The position split is one of about 60 looks in this pass; its z of −4.48 clears a 60-look correction (3.3) and the family-wide one (about 3.8 at 400 looks), but it should be treated as a new hypothesis with its own forward test (section 9).
4. **Floors in section 6 are proxy legs** (scrimmage yards against the player's own last-8 mean), not Kalshi rungs or prices.

---

## 2. What could and could not be run

| Item | Status |
|---|---|
| Python script file (`python3 <file>`) | Refused: "requires approval" in this non-interactive runner. Not run |
| Remote compute wrapper (`cos108_offload.sh`) | Refused the same way, including the read-only `ram` check. **No remote job was submitted and no heavy compute was run locally** |
| NFL participation files 2023–2025 (`pbp_participation_{season}.parquet`) | **Missing.** The folder CLA-134 cited, `research/nfl_specialist/ns9_cos028/raw/`, no longer exists, and a repo-wide name search found no NFL participation file |
| Play-by-play | `research/matchup_features/cos095b_impact/cache/play_by_play_{2024,2025}.parquet` and `data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz` exist but are unreadable without Python |
| Earlier extracts | The CLA-134, CLA-081, CLA-086 and CLA-413 extract files have been deleted. The ones needed were rebuilt from raw files into `CLA-900_scripts/` and match the earlier golden values (section 3.3) |
| Kalshi NFL quotes | The tracker leg panel (CLA-781 `g781.jsonl`, 32,100 legs) is 15,095 NBA, 14,605 NCAAB, 2,400 NHL and **0 NFL**. Placed touchdown legs before Dec 27 in `legs_all.jsonl`: 59 NO, 1 YES, 2 `*PROT` YES |

All numbers below come from inline single-line `jq` programs over CSV and JSON files. No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call was made.

**Holdout.** The ESPN grading folder now holds 105 unique NFL games, 10 of them from Dec 27–29. For those 10 only the header id, week and start time were read, to exclude them; every play and drive pass filters on start time before `2026-12-27T10:00Z` first. The game table is cut at game day ≤ Dec 26. The weekly and snap files were pulled on Dec 26 at 10:28 AM PT and hold nothing later. The two Dec 26 games have no score in any table used and are in no test row.

---

## 3. Data and definitions

### 3.1 Sources

| Source | Path | Use |
|---|---|---|
| Weekly player file 2020–2026 | `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Outcomes, carries, targets, touchdowns, short field goals |
| Snap counts 2020–2026 | `data/raw/nfl_v2/snap_counts_{season}.csv` | Whole-game offensive snap share |
| Game table | `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | Closing spread and total (replaces the deleted CLA-081 `gm.jsonl`) |
| ESPN game summaries, 2026 | `data/raw/grading/espn_nfl_*.json` plus two backfill folders | Play text with yards to the end zone; drive results. 95 unsealed games, weeks 7–16 |

### 3.2 Feature and outcome definitions

- **`sn4`** (CLA-598, unchanged): mean offensive snap share over the player's last four games with at least one offensive snap, same or previous season, strictly before the game. Bands: low `< 0.40`, mid `0.40–0.70`, high `≥ 0.70`.
- **Touchdown baseline `p`** (CLA-134, unchanged): logistic on prior touchdowns per game, carries, targets, yards, implied team total and position, refitted for each test season on earlier seasons only. Eligible rows: RB/WR/TE with 2+ opportunities per game over the last four.
- **Outcome `y1`**: 1 if the player scored a rushing or receiving touchdown.
- **Residual**: `y1 − p`, in points. Standard errors are clustered by team-game.
- **Red-zone tilt** (CLA-134, unchanged): shrunk share of the team's named red-zone carries and targets over the last six ESPN-covered games, minus the player's share of all carries and targets. `tilt5` is the inside-5 version.
- **Same-game ("oracle") tilt**: the player's share of the team's named red-zone opportunities in the game being predicted, minus his share of all opportunities in that game. It uses the outcome game and is a bound, never a feature.
- **Proxy floors**: floor A = scrimmage yards ≥ 25% of the player's last-8 mean; floor B = ≥ 40%.
- **Red-zone trip**: a drive with at least one scrimmage play starting at or inside the 20. **Finishing rate** = trips ending in a touchdown / trips.

### 3.3 Rebuild checks [M]

| Check | This session | Earlier golden value |
|---|---|---|
| Player-game rows 2020–2026 | 37,778 | 37,778 (CLA-134) |
| As-of touchdown feature rows | 32,385 | 32,385 |
| Walk-forward prediction rows, Brier | 21,258, 0.16304 | 21,258, 0.16304 |
| 2026-fold coefficients | identical to four decimals | CLA-134 README |
| Snap rows 2020–2023 with an offensive snap | 27,396 | 27,396 (CLA-598) |
| Discovery cell (non-QB, `sn4 < 0.40`, 2022–23) | 1,974 legs, 13.2% vs 16.4%, −3.3 ± 0.8, z −4.24 | 2,031 legs, 13.1% vs 16.4%, −3.3 ± 0.8, z −4.4 |
| ESPN parse | 95 games; 5,231 carries; 5,790 targets; 1,708 red-zone plays; 1,577 named | 94 games; 5,125; 5,668; 1,690; 1,560 |

The 57-leg difference in the discovery cell comes from the name join (the earlier snap extract is deleted). The effect is the same.

---

## 4. Test 1 — forward test of the low-snap touchdown cell

**Hypothesis as registered by CLA-598:** for non-quarterbacks with `sn4 < 0.40`, the touchdown rate is about 3 points under the box model. **Forward criterion (this pass):** same sign on 2024–2026 with team-game-clustered |t| ≥ 3.0. The seasons 2024, 2025 and 2026 were not used by CLA-598.

### 4.1 Pooled cell [M]

| Era | Snap band | Legs | Team-games | TD rate | Model | Residual ± SE | z |
|---|---|---:|---:|---:|---:|---:|---:|
| 2022–23 (discovery) | low | 1,974 | 990 | 13.2% | 16.4% | −3.3 ± 0.8 | −4.24 |
| | mid | 2,945 | 1,069 | 23.2% | 23.9% | −0.8 ± 0.7 | −1.04 |
| | high | 2,683 | 1,100 | 30.1% | 28.5% | +1.7 ± 0.8 | 1.96 |
| **2024–26 (forward)** | **low** | **2,635** | **1,361** | **15.0%** | **15.9%** | **−0.9 ± 0.7** | **−1.37** |
| | mid | 4,260 | 1,493 | 25.1% | 24.3% | +0.8 ± 0.6 | 1.36 |
| | high | 3,539 | 1,515 | 32.1% | 29.6% | +2.6 ± 0.7 | 3.47 |

Low-snap residual by season: 2022 −2.6 (969), 2023 −3.9 (1,005), **2024 −0.9 (1,007), 2025 −1.9 (939), 2026 +0.4 (689)**.

Restricted to model p ≥ 0.20: discovery −3.1 ± 2.2 (374 legs); forward **+2.0 ± 2.0** (469 legs).

**The pooled cell fails.** It shrank by about three quarters and the last season has the opposite sign.

### 4.2 Where it went: position [M]

| Low-snap cell | 2022–23 | 2024–26 | Seasons negative |
|---|---|---|---|
| RB | −3.3 ± 1.0 (1,139), z −3.20 | **+1.3 ± 0.9** (1,569), z 1.37 | 2 of 5 |
| WR | −3.1 ± 1.3 (595), z −2.34 | **−4.3 ± 1.1** (765), z −3.92 | 5 of 5 (−1.6, −4.4, −3.8, −6.0, −2.9) |
| TE | −3.4 ± 2.1 (240), z −1.64 | −3.7 ± 1.8 (301), z −2.09 | 4 of 5 (−1.1, −5.5, −6.5, −3.5, +0.2) |
| **WR + TE** | −3.2 ± 1.1 (835), z −2.89 | **−4.2 ± 0.9 (1,066), z −4.48** | — |

- The running-back half reversed. The change is +4.6 ± 1.35 points (z 3.4). The model's own running-back weight moved from −0.11 (2022 fold) to −0.22 (2024 fold), so part of the discovery-era bias was learned away by the baseline [P].
- The receiver and tight-end half held in both eras. Forward, 1,066 legs on 794 team-games scored on 11.0% against 15.1% predicted.
- High-snap receivers are under-priced by the model forward (+3.5 ± 1.0, z 3.71, 2,294 legs) and high-snap tight ends +3.3 ± 1.5. So for receivers and tight ends the model is missing playing time at both ends. CLA-224 found the same sign in all 16 fits and no Brier gain when added as one pooled term [C]; the pooled term fails because running backs go the other way.

Cut robustness, receivers and tight ends, forward: `sn4 < 0.30` −3.2 ± 1.3 (535); `< 0.40` −4.2 ± 0.9 (1,066); `< 0.50` −2.7 ± 0.8 (1,824). Running backs are positive forward at all three cuts.

### 4.3 Calibration buckets, low-snap receivers and tight ends [M]

| Model p band | 2022–23: legs, rate vs model, residual | 2024–26: legs, rate vs model, residual | Forward Brier |
|---|---|---|---:|
| < 10% | 31, 16.1% vs 9.3%, +6.9 ± 6.4 | 57, 1.8% vs 9.4%, −7.7 ± 1.7 | 0.0230 |
| 10–15% | 438, 11.2% vs 12.9%, −1.7 ± 1.5 | 513, 11.7% vs 12.8%, −1.1 ± 1.4 | 0.1031 |
| **15–20%** | **292, 9.3% vs 17.0%, −7.7 ± 1.7** | **399, 9.5% vs 17.1%, −7.6 ± 1.5 (z −5.2)** | 0.0923 |
| 20%+ | 74, 24.3% vs 22.8%, +1.6 ± 4.9 | 97, 18.6% vs 22.8%, −4.3 ± 3.9 | 0.1523 |

The model cannot rank low-snap receivers: between 10% and 20% predicted, the realised rate is flat at 9–12% in both eras. The miss sits almost entirely in the 15–20% band, with the same size in both eras.

### 4.4 Walk-forward recalibration [M]

Additive shift learned on earlier seasons only (`shift = Σ(y1 − p) / (n + 200)`), applied to the next season. Brier change against the unshifted model, clustered by team-game; negative is better.

| Rule | Shifts used (2023 → 2026), points | 2023 | 2024 | 2025 | 2026 | Forward 2024–26 |
|---|---|---:|---:|---:|---:|---|
| All low-snap non-QB (G6 as specified) | −2.2, −3.0, −2.3, −2.2 | −0.00122 | +0.00034 | −0.00036 | +0.00069 | **+0.00018 ± 0.00034 (z 0.54)**, 2,635 legs |
| Low-snap WR + TE | −1.0, −2.6, −3.1, −3.6 | −0.00082 | −0.00168 | −0.00229 | −0.00027 | **−0.00152 ± 0.00058 (z −2.64)**, 1,066 legs |
| High-snap WR + TE | +0.1, +1.4, +2.3, +2.5 | — | — | — | — | −0.00091 ± 0.00033 (z −2.80), 3,120 legs |

The receiver and tight-end shifts improve Brier in all four test seasons, but the forward z is 2.6 to 2.8, short of the 3.0 promotion bar.

### 4.5 The 85%+ and 90%+ lens: NO anytime-touchdown [M]

Touchdown YES legs never reach 85%. The only 85%+ legs in this family are NO anytime-touchdown, which are player NO ceilings and are barred from live tickets. They are reported for calibration only.

| Model NO probability | Era | Legs | NO hit | Model | Hit − model ± SE | Brier |
|---|---|---:|---:|---:|---:|---:|
| 85–90% | 2022–23 | 1,530 | 89.5% | 87.1% | +2.4 ± 0.8 | 0.0941 |
| 85–90% | 2024–26 | 2,193 | 87.7% | 87.1% | +0.6 ± 0.7 | 0.1074 |
| 90%+ | 2022–23 | 114 | 91.2% | 90.7% | +0.5 ± 2.7 | 0.0799 |
| 90%+ | 2024–26 | 254 | 92.9% | 90.9% | +2.0 ± 1.5 | 0.0665 |

NO legs at 85%+ by snap band, forward: low +1.0 ± 0.9 (1,352), mid +0.7 ± 1.1 (902), high −0.7 ± 2.5 (193). In discovery the same split read +2.6, +3.3 and −2.6. **The model's NO-touchdown legs are calibrated forward and the snap split adds nothing.** No row has a model NO probability of 95% or more.

---

## 5. Test 2 — does red-zone usage explain the snap effect? (2026)

CLA-598 proposed that the model over-rates low-snap players who are "used heavily in short yardage". If so, red-zone tilt should sort the residual, most of all inside the low-snap group.

1,042 non-quarterback legs in 86 games (weeks 9–16) carry the touchdown baseline, `sn4` and the as-of red-zone features [M].

| Regressor (residual = `y1 − p`) | SD | Slope ± SE | z | Points per SD |
|---|---:|---:|---:|---:|
| Red-zone tilt | 0.039 | −0.31 ± 0.32 | −0.98 | −1.2 |
| Inside-5 tilt | 0.069 | −0.24 ± 0.17 | −1.40 | −1.7 |
| Snap share `sn4` | 0.218 | +0.14 ± 0.05 | 2.58 | +3.1 |

| Low-snap group, 2026 | Legs | Residual ± SE |
|---|---:|---:|
| Red-zone tilt ≤ 0 | 156 | −3.5 ± 2.5 |
| Red-zone tilt > 0 | 95 | −2.7 ± 3.2 |

- Red-zone tilt has the wrong sign and no significance. Plain snap share carries the signal. The two are nearly unrelated (r = −0.08).
- Low-snap players who are red-zone-tilted miss by the same amount as those who are not (difference +0.8 ± 4.1). The short-yardage explanation is not supported.
- By stratum, the largest of eight tilt slopes is z −2.33 (mid/high-snap receivers, inside-5 tilt) and the low-snap receiver slope is z −2.14, both negative. Neither clears an eight-test correction (2.73). The sign matches CLA-134: for receivers a high red-zone reading marks a player the model already over-rates [C].

**The red-zone part of "red-zone snap share" contributes nothing. What exists is a whole-game playing-time effect for receivers and tight ends.**

---

## 6. Test 3 — perfect-information bound on yardage floors (2026)

CLA-134 measured +2.5 points (t 0.68) on 693 floor legs and could not rule out a 3-point effect. A different question settles it: how much would floors move if the game's red-zone allocation were known in advance?

478 player-games in 68 games: RB/WR/TE with a last-8 mean of 30+ scrimmage yards, 6+ opportunities in the feature window, and a team with 2+ named red-zone opportunities in the game [M].

| Sorted by | Floor | Bottom third | Middle | Top third | Top − bottom ± SE |
|---|---|---:|---:|---:|---:|
| As-of tilt (usable before the game) | A (91.4% overall) | 91.2% | 89.9% | 93.1% | +1.9 ± 3.3 |
| | B (82.4% overall) | 83.7% | 79.9% | 83.8% | +0.1 ± 4.5 |
| **Same-game tilt (not knowable)** | A | 92.5% | 88.1% | 93.8% | **+1.3 ± 3.0** |
| | B | 86.2% | 78.0% | 83.1% | −3.0 ± 4.0 |

Each third holds 159–160 player-games. Mean same-game tilt by third: −0.14, −0.02, +0.16.

- With perfect knowledge the top and bottom thirds differ by about a point and the pattern is U-shaped in all three positions (RB 96.7 / 86.9 / 91.8; WR 91.9 / 86.5 / 92.0; TE 95.8 / 87.5 / 100). It is the middle third, players with little red-zone involvement either way, that is lower. A red-zone role is not a floor risk.
- The as-of tilt predicts the same-game tilt at **r = 0.07**. CLA-134's share-level persistence coefficient was 0.39 for all positions and about zero for receivers and tight ends [C].
- Bound [P]: attainable gain ≈ persistence × perfect-information effect. Point estimate 0.07 × 1.3 = 0.1 point, or 0.5 with the 0.39 coefficient. Taking the 95% upper end of the perfect-information effect (+7.2), the bound is 0.5 to 2.8 points. A snap-based version cannot do better through this channel, because a red-zone snap without the ball produces no yards and no receptions.

**No red-zone role feature, exact or estimated, can add a testable amount to 90%+ yardage floors.** This closes the floor question without the participation data.

---

## 7. Test 4 — is team red-zone finishing a trait? (tail-total lead)

CLA-134 left one shadow lead: when both teams had been "finishing" (touchdowns rather than short field goals, a stand-in built from the weekly file), NO-Over and NO-blowout tail legs hit about 3 points less often (t −2.3 each, no Brier gain, fails an eight-test correction) [C]. No game has been unsealed since, so a forward test is not possible. What can be checked is the premise.

True red-zone trips from ESPN drive data: 95 games, 190 team-games, 2,086 drives, **618 red-zone trips (3.25 per team-game), 349 touchdowns (56.5%), 191 field goals** [M].

| Check | Result |
|---|---|
| Stand-in fidelity: CLA-134 finishing formula against true finishing rate, 32 teams, same games | r = 0.80 |
| Stand-in fidelity: touchdowns + short field goals against true trips | r = 0.78 by team, 0.69 by team-game |
| Spread of true finishing rate across teams (19.3 trips each) | SD 10.8 points; chance alone gives 11.3 |
| Split-half (odd against even games), finishing rate | r = −0.04 |
| Split-half, trips per game | r = 0.00 |
| Prior finishing rate (3+ games, shrunk) against this game's, 93 team-games | r = −0.04; high-prior half (64.3% prior) finished 53.3% of 167 trips; low-prior half (49.1% prior) finished 55.6% of 162 |

- The stand-in measures what it claims to measure.
- The thing it measures shows **no between-team spread beyond chance** over a six-game window and no carry-over to the next game.
- Limit: 32 teams with 19 trips each is a weak reliability test. A true spread of 5–6 points across teams would give a split-half r near 0.1, and −0.04 ± 0.18 cannot exclude that [P]. What the numbers do establish is that an eight-game finishing rate is mostly sampling noise, so CLA-134's top third was sorted largely on recent scoring luck. Its 3-point tail gap is more likely scoring level than a finishing trait [P].

**The lead stays in shadow as CLA-134 logged it. Nothing here supports spending more compute on it.**

---

## 8. Implementable output

### 8.1 Rules

| ID | Rule | Status |
|---|---|---|
| R0 | Do not use red-zone share, tilt, inside-5 share or the `rz_snap_est` twin as a veto, haircut or selector on any leg | Carried from CLA-413; reinforced |
| R1 | **Withdraw CLA-598 G6** (block YES anytime-touchdown at `sn4 < 0.40`, all positions). Replace with shadow flag W1 | New |
| W1 | Shadow flag `LOW_SNAP_WRTE_TD`: position WR or TE, `sn4 < 0.40`, `n4 ≥ 2`, leg is an anytime-touchdown market. Shadow probability = `clip(p − 0.036, 0.01, 0.99)` (the 2026-fold shift) | Shadow; log only |
| W2 | Shadow flag `HIGH_SNAP_WRTE_TD`: WR or TE, `sn4 ≥ 0.70`. Shadow probability = `clip(p + 0.025, 0.01, 0.99)` | Shadow; log only |
| R2 | Touchdown legs stay out of live tickets as the standing orders already require (YES is non-`*PROT` unless listed as `KXNFLTDPROT`; NO is a player NO ceiling). W1 and W2 never add a leg | Unchanged |

Neither flag gates, blocks, re-ranks or resizes anything. Dabble slips stay at 16 legs; a flagged leg is not removed or swapped by this layer.

### 8.2 Prototype (Python, **unexecuted**; file `CLA-900_scripts/cla900_td_snap_shadow.py`)

```python
LOW, HIGH = 0.40, 0.70
SHIFT_LOW, SHIFT_HIGH = -0.036, 0.025      # 2026-fold walk-forward shifts, section 4.4

def sn4(prior_snap_shares):
    """prior_snap_shares: offensive snap shares of the player's earlier games
    (same or previous season, games with >= 1 offensive snap), oldest first."""
    h = prior_snap_shares[-4:]
    return (sum(h) / len(h), len(h)) if h else (None, 0)

def td_snap_shadow(pos, prior_snap_shares, model_p, market):
    s, n4 = sn4(prior_snap_shares)
    row = {"schema": "cla900.td_snap_shadow.v1", "sn4": s, "n4": n4,
           "flag": None, "p_model": model_p, "p_shadow": model_p, "action": "LOG_ONLY"}
    if market != "anytime_td" or pos not in ("WR", "TE") or s is None or n4 < 2:
        return row
    if s < LOW:
        row.update(flag="LOW_SNAP_WRTE_TD", p_shadow=min(0.99, max(0.01, model_p + SHIFT_LOW)))
    elif s >= HIGH:
        row.update(flag="HIGH_SNAP_WRTE_TD", p_shadow=min(0.99, max(0.01, model_p + SHIFT_HIGH)))
    return row
```

### 8.3 Shadow-output schema `cla900.td_snap_shadow.v1`

| Field | Type | Meaning |
|---|---|---|
| `asof_ts` | ISO-8601 UTC | When the row was computed; must precede kickoff |
| `game_id`, `team`, `player_key`, `pos` | string | nflverse game id, team, lower-case letters of the full name, position |
| `ticker`, `side` | string | Kalshi contract and side when the leg exists; else null |
| `sn4`, `n4` | number, int | Section 3.2; `n4` is the number of games in the mean (0–4) |
| `flag` | string or null | `LOW_SNAP_WRTE_TD`, `HIGH_SNAP_WRTE_TD` or null |
| `p_model`, `p_shadow` | number | Box-model probability and the shifted shadow value |
| `bid`, `ask`, `mid`, `width_c` | number or null | Fresh quote at `asof_ts`; null when one side is missing |
| `action` | string | Always `LOG_ONLY` |
| `outcome` | 0/1 or null | Filled after settlement by the grader, never by this layer |
| `rz_tilt`, `rz_tilt5` | number or null | Kept for the post-mortem log only (R0) |

### 8.4 Pre-bet audit and post-mortem

- Pre-bet: add `sn4`, `n4` and `flag` to the NFL audit snapshot row for any touchdown-family leg. No block.
- Post-mortem: when a touchdown-family leg misses, record the flag and `p_shadow − mid`. Review after each NFL slate with at least 20 flagged quoted legs.
- Exposure and multipliers: unchanged. No stake moves; the dollar effect of this report is $0.

---

## 9. Promotion criteria

| Item | Criterion (single pre-registered test each) | Today |
|---|---|---|
| W1 as a live YES veto | On Kalshi anytime-touchdown YES legs with two-sided quotes at most 5c wide, flagged `LOW_SNAP_WRTE_TD`: hit − **mid** ≤ −3.0 points with team-game-clustered t ≤ −3.0, on ≥ 300 legs over ≥ 6 slates, with the same sign in both halves. Must be seen and approved by Blaine first | 0 quoted legs logged |
| W1 / W2 as a model term | Position-specific snap term (WR and TE only) in the touchdown model: walk-forward Brier change ≤ −0.0010 with clustered z ≤ −3.0 on a season not used here, and no worsening on running backs | z −2.64 and −2.80; not met |
| Any red-zone share rule | Not eligible. Reopen only if (a) participation files are restored, (b) the exact share beats `sn4` alone walk-forward by ≥ 0.001 Brier on touchdown legs, and (c) section 6's bound is shown not to apply | Not met |
| Finishing-rate tail lead | CLA-134's criterion stands: replication on 2010–2019 at t ≤ −2.73 on both tail classes | Not run; data not on disk |

Each of these counts as one look in a new ledger family (`CLA-900-W1`). The holdout from Dec 27, 2026 onward stays sealed for all of them.

---

## 10. Multiple-testing ledger

| Group | Looks | Largest |z| | Clears 60-look bar (3.34) |
|---|---:|---|---|
| Pre-registered pooled forward cell | 1 | 1.37 | No (and fails its own 3.0 bar) |
| Season, band and p ≥ 0.20 splits | 12 | 3.47 (high-snap, forward) | Yes |
| Position splits, low and high snap | 13 | 4.48 (low-snap WR + TE, forward) | Yes |
| Cut robustness | 4 | 3.49 | Yes |
| Walk-forward recalibration | 3 | 2.80 | No |
| Probability bands | 8 | 5.20 (15–20% band, forward) | Yes |
| NO-touchdown bands and splits | 11 | 3.18 (discovery only) | No forward |
| 2026 red-zone slopes and splits | 12 | 2.58 (`sn4`) | No |
| Proxy floors | 7 | 0.59 | No |
| Team finishing | 4 | — | No |
| **Total, this pass** | **about 60** | | |

Across the seven NFL-08 briefs the count is roughly 400 looks [P], for which the bar is about 3.8. Only the low-snap receiver and tight-end cell (4.48) and its 15–20% band (5.2) clear it, and both are model-relative.

---

## 11. Limits

1. The exact participation-based red-zone snap share remains uncomputed, and its source files are now missing from the box. Section 6 argues it cannot matter for floors; nothing here tests it on touchdown legs.
2. No NFL result is measured against a Kalshi quote. The receiver and tight-end finding may already be priced.
3. The receiver and tight-end split was chosen after seeing the forward data. It is supported by the discovery era (−3.2 ± 1.1) and by all cuts, but it needs its own forward test.
4. Tercile contrasts treat the two groups as independent although they share games; standard errors may be slightly off in either direction.
5. Red-zone and drive tests use 2026 only (86–95 games). The team-finishing check is underpowered for a small true effect.
6. The 2026 season rows end at the Dec 25 games (week 16, partial).
7. The prototype in 8.2 has not been executed, because Python is refused in this runner.

---

## 12. Reproduction

Folder: `research/claude_architect/reports/CLA-900_scripts/` (`README.md` lists the programs).

| File | Rows | Content |
|---|---:|---|
| `pgt.jsonl` | 37,778 | Player-games 2020–2026 |
| `gm900.jsonl` | 1,923 | Games 2020–2026 to Dec 26 with closing spread and total |
| `sn900.jsonl`, `snasof900.jsonl` | 49,838 / 46,786 | Snap rows; as-of `sn4` |
| `tdfeat900.jsonl`, `tdpred900.jsonl` | 32,385 / 21,263 | As-of features; walk-forward touchdown probabilities (5 coefficient rows) |
| `td_sn900.jsonl` | 21,258 | Predictions joined to `sn4` |
| `espn_rz_raw.jsonl`, `rz_tg.jsonl`, `rzf.jsonl` | 192 / 190 / 1,515 | 2026 play-text red-zone counts and as-of features |
| `j2026.jsonl` | — | 2026 join for sections 5 and 6 |
| `espn_drives900.jsonl`, `trz2026.jsonl` | 190 / — | True red-zone trips; weekly touchdowns and short field goals |
| `r1`…`r5` `.json` | — | Result tables behind sections 4–7 |
| `cla900_td_snap_shadow.py` | — | Shadow layer, unexecuted |

To compute the exact feature later, where Python is approved: restore nflverse participation for 2023–2025, run the unexecuted `CLA-224_scripts/rz_snap_share.py` through `research/model_researcher/cos108_offload.sh plan` and then `submit` (remote only), and apply the single fidelity test in section 9.

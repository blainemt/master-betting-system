# CLA-923 — Walk-forward validation, pass 4: offensive-zone start % (NHL-09)

Claude Architect worker 3, December 30, 2026, 4:59–5:40 AM PT. Research only. Seventh brief on catalog row NHL-09, after CLA-157 (walk-forward), CLA-247 (prototype), CLA-342 (leg rules), CLA-436 (post-mortem), CLA-528 (cross-sport) and CLA-621 (live and sharp).

## 1. Verdict

**Reject. Zone-start deployment does not improve hit rate or calibration for any of the four leg families, and nothing here goes to live tickets, Dabble slips or model code.** About 340 cells were scored in this pass and none is promoted.

| Leg family | Test in this pass | Result | Verdict |
|---|---|---|---|
| 90%+ legs (Kalshi points NO, mid ≥ 0.90) | Per-date expanding walk-forward with the tip − 30 min mid as offset, 230 out-of-fold legs | Index arm vs recalibrated mid: +0.8e-4 Brier, t 0.14. Top-8-per-slate selection: 82 of 88 with or without the index | Reject |
| Protected floors (`*PROT` YES) | None possible: the NHL tracker universe holds 61 YES legs, none at 90c+ | No evidence. CLA-436 covered the placed legs through Dec 26 and no later results are open | Reject (no data) |
| NO ceilings (points NO, all prices) | Same walk-forward, 1,164 out-of-fold legs on 11 slates | Index arm −4.3e-4 (t −0.39); team zone-edge arm −1.4e-4 (t −1.56); tier arm −6.2e-4 (t −0.40) | Reject |
| Tail-total and spread boosters | 136 test games with as-of tercile cuts | 10+ goals 12.2% / 10.0% / 8.5% by zone-edge tercile (6, 4 and 4 games); margins flat | Reject (no power, no pattern) |
| Dabble 16-leg | 562 unique graded NHL legs through Dec 26 joined to the index | The NHL "less" shortfall is present in the mid tier, the high tier and unindexed skaters alike; high-minus-low contrast z −1.1 | Reject as a slip rule |

Three things are worth keeping, all as tags only:

1. **The index has a stable in-sample coefficient that earns nothing out of fold.** The fitted coefficient is positive in all 11 folds (high zone-start forwards' points NO legs beat the mid), and survives a points-per-game control, yet the arm loses to the recalibrated mid overall. The gain sits at 85–90c (+17.6e-4, t 1.45) and is given back below 85c and on Dec 26, where the tier order reversed.
2. **The 90c+ low-tier shortfall that earlier briefs saw has not repeated.** It was 47 of 57 through Dec 12 (mid 91.8%). Since Dec 16 the low tier is 41 of 41 at 90c+.
3. **Two shadow leads, neither close to promotion:** L923-1 (high-tier forwards, 2+ points NO) and L923-2 (Dabble "more" on high-tier forwards). Section 9 has the forward gates.

**Recommendation:** close NHL-09 as a walk-forward topic. Do not queue another NHL-09 validation or rule brief until Blaine opens results for December 27 onward. No heavy compute was needed and none was submitted to Runpod.

## 2. What this pass adds

| Earlier brief | What it tested | What is new here |
|---|---|---|
| CLA-157 | Index vs the production pmf, walk-forward | The baseline is now the Kalshi mid at tip − 30 min, the strongest known leg probability |
| CLA-247 | Shadow feed, Dec 26 forward day vs the ask | Per-date expanding fits with out-of-fold scoring across 11 slates |
| CLA-342, CLA-436 | Tier tables on placed and tracker legs vs the ask | Tier cuts frozen from CLA-436 and re-scored, plus walk-forward cuts; points-per-game and rung controls |
| CLA-621 | ESPN faceoff-zone source, live state, steam | That ESPN source used pre-game: an as-of centre deployment share that is fresh on Dec 26, and an as-of team zone edge for game tails |
| CLA-436 (Dabble, 411 legs to Dec 17) | Tier by side | The newer ledger (562 unique legs to Dec 26) and the Dec 30 overnight under-bias finding, split by tier |

**No new outcomes exist.** Results for games from December 27 onward are sealed, and none was read. The gain in this pass is a stricter baseline and independent measurements, not a new forward window. Dec 26 is not an unseen slate: CLA-247, CLA-436 and CLA-621 all looked at it.

## 3. Data and method

Everything ran as inline `jq` on files on disk. `python3` is refused in this runner, so the Python in section 10 is unexecuted. No SQLite database was opened. Programs and golden values are in `CLA-923_scripts/README.md`.

### 3.1 Sources

| File (under `reports/`) | Rows | Role |
|---|---:|---|
| `CLA-916_scripts/nhl916.jsonl` | 2,400 | `KXNHLPTS` tracker legs, Dec 3–26 (15 slates), with result `y`, mid at tip − 30 min `m`, ask `a`, width `w` |
| `CLA-621_scripts/news621.jsonl` | 14,311 | Forward skater-games, Sep 29–Dec 22: as-of zone index `i30` (CLA-157 definition), points, production mean |
| `CLA-621_scripts/tg621.jsonl` | 634 | ESPN team-games, Oct 28–Dec 26: even-strength faceoffs by zone and period, goals, period scores, DraftKings total and close |
| `CLA-621_scripts/fo621.jsonl`, `ctr621.jsonl` | 4,317 + 1,216 | ESPN faceoff takers per game by zone; centre names |
| `CLA-436_scripts/boxtok.json` | 1 object | Ticker token → NHL player id |
| `data/iteration/dabble_2026-12-29/dabble_ledger.csv` | 818 NHL slip-legs before Dec 27 | Dabble graded legs; rows dated Dec 27 or later were filtered inside jq and never printed |

The NHL API play-by-play, and the CLA-157, CLA-247 and CLA-436 leg extracts, are gone from disk. The skater index therefore ends on December 22 and cannot be refreshed. Dec 26 legs carry an index stamped Dec 19–22 and are labelled `STALE`.

### 3.2 Feature definitions

| Feature | Definition | Available |
|---|---|---|
| `zi` | CLA-157 `i30`: the skater's as-of 5-on-5 offensive-zone start index, shrunk and centred on the position mean (CLA-157 section 10). Taken from the row for the leg's game date, else the latest earlier row | Forwards only |
| Frozen tier | 0 if `zi < −0.033`, 1 if `zi < 0.057`, else 2 (CLA-436 cuts, not re-estimated) | Forwards only |
| Walk-forward tier `tz` | Tercile of `zi` among training legs on strictly earlier slates (cuts about 0.017 and 0.090) | Out-of-fold legs |
| `tsh`, `te` | Team even-strength offensive-zone share of end-zone faceoffs, periods 1–3, over ESPN games before the slate: `(OZ + 150) / (OZ + DZ + 300)`. `te` = team minus opponent | All legs (11–22 prior games) |
| `csh` | Centre deployment share from ESPN draws taken before the slate: `(O + 30) / (O + D + 60)`, needing 5+ prior games | 831 legs, 126 centres |
| `ppg` | As-of points per game with 10 pseudo-games at 0.5 | Control only |
| Pace | Mean of the two teams' prior even-strength end-zone faceoffs per game | Games |

### 3.3 Join coverage

| Status | Legs | Note |
|---|---:|---|
| `SAME` (index row for that game) | 1,553 | Dec 3–21 |
| `STALE` (latest earlier row) | 190 | All on Dec 26 |
| `NO_IDX` | 577 | Token maps to a player with no forward index row, mainly defencemen |
| `NO_TOKEN` | 80 | Token absent from the box-score map |

NO legs with an index: 1,689. YES legs: 61 (54 with an index), all 1+ points, none at 90c+ and 3 at 80c+.

### 3.4 Walk-forward design

- Universe: NO-side forward legs with an index. `e` = mid clipped to [0.02, 0.98].
- For each slate from the fifth onward (11 test slates, Dec 7–26), fit on all strictly earlier slates (525 rising to 1,504 legs) and predict that slate. 1,164 out-of-fold legs.
- Logistic regression, 8 Newton steps, ridge 1 on every feature except the intercept and `logit(e)`.

| Arm | Features |
|---|---|
| `p1` recalibrated mid | 1, `logit(e)` |
| `p2` index | + `(zi − 0.05) / 0.08` |
| `p3` index + team | + `te / 0.02` |
| `p4` team only | 1, `logit(e)`, `te / 0.02` |
| `p5` tier | 1, `logit(e)`, low-tier dummy, high-tier dummy (walk-forward cuts) |

- Scoring: Brier gain of arm B over arm A is `Brier(A) − Brier(B)`, in units of 1e-4. The t-statistic is the mean of per-slate summed loss differences over its standard error (11 clusters). Cell z-scores use the mid-implied variance, because a sample standard error collapses when a cell is near 100%. Gaps are in percentage points with slate-clustered standard errors.

## 4. Results: Kalshi points NO legs

### 4.1 Out-of-fold Brier, arms against the recalibrated mid

Positive means the arm beat `p1`. Brier of the raw mid: 0.1308 overall, 0.0721 at 90c+.

| Scope | Legs | Hit | Mid | `p1` vs mid | Index `p2` (t) | Index + team `p3` (t) | Team `p4` (t) | Tier `p5` (t) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1,164 | 83.7% | 81.7% | 0.0 | −4.3 (−0.39) | −6.2 (−0.55) | −1.4 (−1.56) | −6.2 (−0.40) |
| Mid ≥ 0.90 | 230 | 92.2% | 92.0% | −1.5 | +0.8 (0.14) | −0.2 (−0.03) | −1.0 (−1.74) | −1.3 (−0.14) |
| Mid 0.85–0.90 | 290 | 89.0% | 87.6% | −3.2 | +17.6 (1.45) | +15.3 (1.25) | −1.5 (−1.88) | +15.3 (0.99) |
| Mid < 0.85 | 644 | 78.3% | 75.3% | +1.9 | −15.9 (−0.85) | −18.1 (−0.93) | −1.5 (−1.16) | −17.7 (−0.69) |
| Fresh index, Dec 7–21 | 979 | 82.9% | 81.5% | −2.5 | +2.4 (0.22) | +0.3 (0.02) | −1.9 (−1.92) | +3.5 (0.24) |
| Stale index, Dec 26 | 185 | 87.6% | 82.6% | +12.9 | −39.5 | −40.5 | +1.2 | −57.8 |
| Width ≤ 5c | 1,141 | 84.0% | 82.0% | −0.4 | −0.5 (−0.05) | −2.3 (−0.25) | −1.4 (−1.51) | −0.5 (−0.04) |
| Rung 2+ points | 890 | 84.5% | 82.4% | +0.7 | +7.3 (1.04) | +4.2 (0.56) | −2.2 (−1.65) | +5.4 (0.47) |
| Rung 1+ points | 120 | 71.7% | 65.9% | −6.2 | −103.6 (−1.38) | −103.0 (−1.36) | +0.6 (0.20) | −110.7 (−1.62) |
| Rung 3+ points | 154 | 88.3% | 89.5% | +0.3 | +6.5 (0.97) | +8.9 (1.39) | +1.4 (0.95) | +7.8 (0.56) |

Dec 26 is a single slate, so it has no t-statistic.

- No arm beats the recalibrated mid at |t| ≥ 2 in any scope. The best cell is the index at 85–90c (t 1.45).
- The team zone edge is slightly harmful everywhere (t −1.2 to −1.9). It carries no leg information beyond the mid.
- Recalibrating the mid itself gains nothing (slope 0.94–1.10 across folds).

### 4.2 Fold coefficients

| Quantity | Range across the 11 folds |
|---|---|
| Index coefficient in `p2` (per 0.08 index units) | +0.156 to +0.235, positive in every fold |
| Team-edge coefficient in `p3` (per 0.02) | −0.038 to +0.046 |
| Tier dummies in `p5` | low −0.69 to −0.34; high −0.01 to +0.40 |
| Walk-forward tercile cuts | 0.016–0.020 and 0.089–0.093 |

The sign is the opposite of the mechanism in the catalog: more offensive-zone starts should mean more points, so NO should miss more often. A positive coefficient says the market over-credits heavily sheltered forwards. That is a statement about pricing, not about deployment, and it does not pay out of fold.

### 4.3 Tier tables (out-of-fold legs, walk-forward terciles)

| Band | Tier | Hits / legs | Hit | Mid | z | Gap vs mid (pp) | Gap vs ask (pp) |
|---|---|---:|---:|---:|---:|---:|---:|
| ≥ 0.90 | Low | 88 / 98 | 89.8% | 92.0% | −0.82 | −2.2 ± 4.2 | −3.2 ± 4.2 |
| ≥ 0.90 | Mid | 70 / 73 | 95.9% | 92.0% | 1.22 | +3.9 ± 1.7 | +2.9 ± 1.7 |
| ≥ 0.90 | High | 54 / 59 | 91.5% | 92.0% | −0.13 | −0.4 ± 4.4 | −1.4 ± 4.4 |
| 0.85–0.90 | Low | 88 / 105 | 83.8% | 87.7% | −1.23 | −3.9 ± 4.0 | −4.7 ± 4.0 |
| 0.85–0.90 | Mid | 88 / 97 | 90.7% | 87.4% | 0.98 | +3.3 ± 3.4 | +2.5 ± 3.4 |
| 0.85–0.90 | High | 82 / 88 | 93.2% | 87.5% | 1.61 | +5.7 ± 2.2 | +4.9 ± 2.2 |
| < 0.85 | Low | 138 / 185 | 74.6% | 73.6% | 0.33 | +1.0 ± 4.9 | −1.3 ± 4.5 |
| < 0.85 | Mid | 183 / 230 | 79.6% | 76.9% | 0.98 | +2.7 ± 3.2 | +1.0 ± 3.0 |
| < 0.85 | High | 183 / 229 | 79.9% | 75.2% | 1.69 | +4.7 ± 2.1 | +3.4 ± 2.2 |
| All | Low | 314 / 388 | 80.9% | 82.1% | −0.60 | −1.1 ± 3.3 | −2.7 ± 3.2 |
| All | Mid | 341 / 400 | 85.3% | 82.2% | 1.64 | +3.1 ± 2.2 | +1.7 ± 2.0 |
| All | High | 319 / 376 | 84.8% | 80.7% | 2.10 | +4.2 ± 1.8 | +3.0 ± 1.8 |

With the frozen CLA-436 cuts the out-of-fold picture is the same: low 162 / 197 (82.2% vs 82.6%), mid 340 / 412 (82.5% vs 81.8%), high 472 / 555 (85.0% vs 81.2%, z 2.37; +3.8 ± 1.2 vs the mid, +2.7 ± 1.2 vs the ask). At 90c+ the frozen tiers are 54 / 60, 72 / 78 and 86 / 92.

**There is no usable gradient at 90c+.** The middle tier is the best and the two ends are level.

### 4.4 Is the high-tier cell real?

The high-tier cell is the only one in this pass with a slate-clustered t above 3 against the mid (+3.8 ± 1.2). It is not a finding to act on:

| Check | Result |
|---|---|
| Against the ask, slate-clustered | +2.7 ± 1.2 (t 2.3) |
| Full sample, all 15 slates, player-clustered, vs the ask | High +2.7 ± 1.4 (810 legs, 141 players, t 1.9); mid −1.1 ± 1.8; low −3.1 ± 2.0 |
| By rung (full sample, high tier) | 2+ points: 528 / 620, 85.2% vs mid 81.0% (z 2.71). 3+ points: 123 / 138, 89.1% vs 89.2% (z −0.04). 1+ points: 38 / 52 (z 1.18) |
| By slate (high tier vs ask) | Positive on 11 of 15 slates |
| Latest slate, Dec 26 | Order reversed: low +11.9 pp (30 legs), mid +4.7 (60), high +1.1 (95) vs the ask |
| As a model term out of fold | Loses to the recalibrated mid (section 4.1) |
| Independent measurement (centres, section 6) | Opposite direction: high-share centres 78.9% vs mid 80.4% |
| Multiple testing | About 340 cells in this pass; the Bonferroni bar is near z 3.8 |
| Design | Post hoc; tier cuts came from data that overlaps these slates |

It also lives at one rung (2+ points) and below 90c, so it says nothing about 90%+ legs.

### 4.5 The 90c+ low-tier shortfall did not repeat

| Period | Low tier | Mid tier | High tier |
|---|---:|---:|---:|
| Dec 7–12 | 47 / 57 (82.5% vs 91.8%, z −2.59) | 42 / 44 | 26 / 30 |
| Dec 16–21 | 21 / 21 | 19 / 19 | 11 / 12 |
| Dec 26 | 20 / 20 | 9 / 10 | 17 / 17 |

The same early-December cluster drove the shot-blocking flag that CLA-916 retired. Across all 15 slates, 90c+ forwards are 326 / 353 (92.4% vs mid 92.0%) and unindexed skaters 178 / 187 (95.2% vs 92.8%, z 1.25). **The mid is calibrated at 90c+ and no tier moves it.**

### 4.6 Points-per-game and rung controls

1,154 out-of-fold legs with 5+ prior scored games. corr(`zi`, `ppg`) = 0.30.

| Comparison | All (t) | Mid ≥ 0.90 (t) | Mid 0.85–0.90 (t) | Dec 7–21 (t) |
|---|---:|---:|---:|---:|
| `ppg` arm vs recalibrated mid | −1.5 (−1.36) | −1.8 (−0.99) | +1.4 (1.92) | −1.6 (−1.21) |
| Index added to `ppg` arm | −1.8 (−0.19) | +2.9 (0.65) | +13.9 (1.26) | +3.7 (0.40) |
| Rung dummies vs recalibrated mid | −0.7 (−0.19) | +6.2 (1.31) | −10.5 (−2.31) | −0.2 (−0.04) |
| Index added to rung dummies | −0.5 (−0.05) | +4.6 (0.79) | +20.0 (1.23) | +5.1 (0.44) |

The index coefficient stays at +0.14 to +0.21 with `ppg` in the model, and the `ppg` coefficient is about zero (−0.07 to +0.03). So the index is not a points-per-game proxy. It is still worthless out of fold.

### 4.7 Selection and calibration

| Selection rule | Hits / legs | Hit | Mean mid |
|---|---:|---:|---:|
| Top 8 per slate by mid (one leg per player) | 82 / 88 | 93.2% | 93.0% |
| Top 8 by index arm | 82 / 88 | 93.2% | 92.5% |
| Top 8 by index + team arm | 82 / 88 | 93.2% | 92.5% |
| Top 8 by tier arm | 81 / 88 | 92.0% | 92.2% |
| Top 4 by mid | 41 / 44 | 93.2% | 93.8% |
| Top 4 by index arm | 42 / 44 | 95.5% | 93.2% |
| 90c+ legs, 8 lowest index per slate | 74 / 82 | 90.2% | 92.0% |
| 90c+ legs, 8 highest index per slate | 74 / 82 | 90.2% | 91.8% |
| All legs with mid ≥ 0.90 | 212 / 230 | 92.2% | 92.0% |
| All legs with index arm ≥ 0.90 | 228 / 247 | 92.3% | 91.4% |
| In by index arm, out by mid | 57 / 62 | 91.9% | 88.8% |
| Out by index arm, in by mid | 41 / 45 | 91.1% | 91.1% |

The index changes which legs are picked, not how often they hit. The 17 extra legs are a volume gain at an unchanged rate (57 of 62 against 55 expected, z 0.8).

| Probability bin | Mid: legs, mean, hit | Index arm: legs, mean, hit |
|---|---|---|
| < 0.80 | 406, 71.1%, 72.9% | 387, 70.2%, 73.4% |
| 0.80–0.85 | 238, 82.6%, 87.4% | 222, 82.6%, 84.2% |
| 0.85–0.90 | 290, 87.6%, 89.0% | 309, 87.5%, 89.3% |
| 0.90–0.95 | 220, 91.9%, 91.8% | 221, 92.0%, 91.9% |
| ≥ 0.95 | 10, 95.5%, 100% | 25, 95.7%, 96.0% |

### 4.8 YES legs and Protected floors

The tracker holds 61 NHL YES legs, all 1+ points: 45 of 61 hit (73.8% vs mid 69.3%). High tier 26 / 33, others 15 / 21. None is at 90c+, so this universe cannot test a Protected floor. CLA-436 found no tier gradient on 1,084 placed NHL NO legs and its placed-leg join is no longer on disk. The standing result therefore holds: `*PROT` YES at 96c+ is the floor rule, and zone starts add nothing to it.

## 5. Results: tail-total and spread boosters

317 ESPN games, Oct 28–Dec 26. 179 have both teams with 8+ prior games. Each test game needs 40+ earlier eligible games for its tercile cuts, which leaves 136 test games on 18 slates (Nov 27–Dec 26).

Base rates in the test games: 10+ goals 14 (10.3%), 9+ 26 (19.1%), 8+ 39 (28.7%), 4 or fewer 31 (22.8%), over the DraftKings total 70 (51.5%), regulation margin 3+ 50 (36.8%) and 4+ 24 (17.6%).

| Split | Tercile | Games | 10+ goals | 8+ goals | ≤ 4 goals | Over DK line | Margin 3+ | Margin 4+ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Absolute zone edge | Low | 49 | 6 (12.2%) | 26.5% | 22.4% | 53.1% | 34.7% | 16.3% |
| | Mid | 40 | 4 (10.0%) | 27.5% | 27.5% | 47.5% | 30.0% | 20.0% |
| | High | 47 | 4 (8.5%) | 31.9% | 19.1% | 53.2% | 44.7% | 17.0% |
| End-zone faceoff pace | Low | 43 | 6 (14.0%) | 20.9% | 14.0% | 55.8% | 41.9% | 20.9% |
| | Mid | 42 | 4 (9.5%) | 33.3% | 28.6% | 57.1% | 31.0% | 11.9% |
| | High | 51 | 4 (7.8%) | 31.4% | 25.5% | 43.1% | 37.3% | 19.6% |

| Favourite's zone edge | Games | Favourite by 2+ | By 3+ | By 4+ | NO spread over 3.5 hits |
|---|---:|---:|---:|---:|---:|
| Low | 37 | 35.1% | 24.3% | 8.1% | 34 / 37 (91.9%) |
| Mid | 42 | 42.9% | 28.6% | 16.7% | 35 / 42 (83.3%) |
| High | 57 | 40.4% | 26.3% | 12.3% | 50 / 57 (87.7%) |

- NO Over 9.5 hit 122 of 136 (89.7%). By pace tercile it is 86.0%, 90.5% and 92.2%: a difference of two games per cell (z 0.95 between the ends).
- Nothing is monotone and no cell reaches z 2. With 14 tail games the test has almost no power, so this is "no evidence", not "evidence of none".
- Moneyline was not scored: the extract does not carry the shootout winner (26 of the 317 games). CLA-621 already showed the DraftKings close absorbs the team zone edge (r 0.22 with the open-to-close move).
- Booster rule unchanged: NHL tail-total NO legs stay filtered by goalies, expected goals and referees.

## 6. Results: independent centre deployment share

This uses ESPN faceoff coordinates, a different source from the skater index, and is fresh on Dec 26. 831 legs matched to 126 centres. On the 523 out-of-fold legs that have both measures they correlate at 0.83.

| Scope | Legs | Hit | Mid | Centre arm vs recalibrated mid (t) |
|---|---:|---:|---:|---:|
| All out-of-fold NO legs | 544 | 81.4% | 81.3% | −13.7 (−1.49) |
| Mid ≥ 0.90 | 116 | 89.7% | 92.0% | −4.8 (−0.44) |
| Mid 0.85–0.90 | 122 | 84.4% | 87.4% | +19.3 (1.29) |
| Dec 7–21 | 452 | 80.3% | 81.2% | −15.4 (−1.39) |
| Dec 26, fresh index | 92 | 87.0% | 82.1% | −5.2 |

| Tier (walk-forward) | All | Mid ≥ 0.90 | Dec 26 |
|---|---:|---:|---:|
| Low share | 160 / 191 (83.8% vs 81.9%) | 53 / 59 | 30 / 33 (90.9% vs 81.3%) |
| Mid | 122 / 149 (81.9% vs 82.0%) | 24 / 26 | 18 / 20 |
| High share | 161 / 204 (78.9% vs 80.4%) | 27 / 31 | 32 / 39 (82.1% vs 82.0%) |

The fold coefficient was +0.05 to +0.10 through Dec 12 and about zero afterwards. **The Dec 26 reversal in section 4.4 is therefore not an artefact of the stale index:** the fresh centre measure shows the same order on that slate. The two measures also disagree on direction across all slates, which is what noise looks like.

## 7. Results: Dabble 16-leg accuracy

Ledger `dabble_2026-12-29`, event dates before Dec 27. 818 NHL slip-legs reduce to 562 unique graded legs on 33 dates. 434 carry an index (32 stale); 11 names did not match and 1 was ambiguous. `model_p` is read only on rows with the standard 27 columns. Gaps are hit minus `model_p` in percentage points with game-clustered standard errors. Only 16 "less" legs are newer than CLA-436's window.

| Cell | Legs | Hit | Legs with `model_p` | Mean `model_p` | Gap (pp) |
|---|---:|---:|---:|---:|---:|
| All "less" | 430 | 68.1% | 282 | 69.5% | −8.2 ± 3.2 |
| "Less", low tier | 66 | 75.8% | 37 | 69.7% | +6.0 ± 7.1 |
| "Less", mid tier | 118 | 68.6% | 75 | 70.7% | −10.7 ± 6.4 |
| "Less", high tier | 148 | 65.5% | 104 | 69.2% | −7.7 ± 5.1 |
| "Less", no index | 98 | 66.3% | 66 | 68.6% | −14.1 ± 6.6 |
| "Less" SOG + points, low | 25 | 64.0% | 23 | 63.6% | +1.6 ± 10.7 |
| "Less" SOG + points, mid | 56 | 58.9% | 51 | 66.9% | −8.1 ± 7.7 |
| "Less" SOG + points, high | 103 | 56.3% | 90 | 68.1% | −11.5 ± 5.6 |
| "Less" assists, low / mid / high | 35 / 60 / 43 | 80.0% / 78.3% / 86.0% | 14 / 24 / 14 | | |
| "More", low | 10 | 40.0% | 6 | 54.3% | −4.3 ± 21.8 |
| "More", mid | 35 | 68.6% | 27 | 59.6% | +10.7 ± 7.8 |
| "More", high | 57 | 70.2% | 41 | 57.2% | +18.4 ± 6.1 |

- The under-bias found by the Dec 30 overnight pass is not a zone-start effect. It appears in the mid tier, the high tier and unindexed skaters. The high-minus-low contrast on SOG + points is −13.1 ± 12.1 (z −1.1), and the low tier has only 23 scored legs.
- "More" on high-tier forwards is +18.4 ± 6.1 (t 3.0 on 28 games). "More" legs as a whole already run above the model, the mid tier is +10.7, and this is one of about 40 Dabble cells. It is lead L923-2, not a rule.
- Slip guidance is unchanged: Dabble slips stay at exactly 16 legs, NHL "less" on SOG and points stays the weakest NHL leg type, and tier is not a reason to add or drop a leg.

## 8. Combo efficiency and auditing

- **Combo multiplier efficiency.** No arm beats the mid, so there is no probability to trade against quoted multiples. The index arm would have admitted 17 more legs into the 90%+ set at the same hit rate, which is too small and too uncertain to count.
- **Exposure rule.** If a safer ceiling rung is at its cap, switch player. Nothing here supports moving to a tighter rung for any tier: the 3+ rung shows no tier effect (123 of 138 vs mid 89.2% in the high tier).
- **Pre-bet audit.** Add no zone-start gate. The CLA-342 deployment-group dependence lint (same-tier forward teammates) is unaffected by this pass.
- **Post-mortem.** Keep the tier as a descriptive tag on missed NHL NO legs. Do not count it as a cause: CLA-436's best veto rescued less than one ticket.

## 9. Shadow leads and promotion criteria

| Lead | Definition (frozen now) | Evidence | Forward gate |
|---|---|---|---|
| L923-1 | `KXNHLPTS` NO, 2+ points rung, forward with frozen tier 2, mid at tip − 30 min in [0.70, 0.90), width ≤ 5c | 528 / 620 vs mid 81.0% (z 2.71), post hoc, reversed on Dec 26 | See below |
| L923-2 | Dabble NHL "more" on SOG or points, forward with frozen tier 2 | +18.4 ± 6.1 pp vs `model_p` on 41 legs | 150 forward legs, game-clustered t ≥ 3.0 vs `model_p` and ahead of mid-tier "more" legs |

Promotion criteria for L923-1, all required:

1. A refreshed skater index. The current one ends Dec 22, so a forward test needs the NHL API play-by-play pull restored or the ESPN centre share accepted as the frozen substitute. Without that, the lead cannot be tested at all.
2. Forward legs only, on slates after Blaine opens them. At +2.7 pp against the ask with about 82% hit rates, t ≥ 3.0 needs roughly 1,800 independent legs, or about 2,400 after a 1.3 clustering allowance. At about 95 high-tier legs per slate that is near 25 slates.
3. Slate-clustered t ≥ 3.0 against the **ask**, not the mid.
4. The index arm must beat the recalibrated mid out of fold in Brier on the same legs (it currently loses).
5. Paper-tested on single contracts first, entered in the multiple-testing ledger, one untouched holdout kept, and Blaine's sign-off before any ticket use.

Kill rule: drop either lead if the first 300 forward legs show a gap below +1 pp.

## 10. Shadow schema and prototype

Schema `cla923.nhl09.tag.v1`, one row per NHL player leg. It is tag-only by construction.

| Field | Type | Meaning |
|---|---|---|
| `leg` | string | `ticker:side` |
| `slate` | date | Pacific slate date |
| `p_ref` | float | Reference probability: mid at tip − 30 min, unchanged |
| `zi`, `zi_date`, `zi_status` | float, date, enum | Index, its stamp, `SAME` / `STALE` / `NO_IDX` / `NO_TOKEN` |
| `tier` | 0 / 1 / 2 / null | Frozen cuts −0.033 and 0.057 |
| `csh`, `c_games` | float, int | ESPN centre share and prior games (null for non-centres) |
| `team_edge` | float | `te` |
| `lead` | string / null | `L923-1`, `L923-2` or null |
| `action` | const | Always `"NONE"` |

Prototype (unexecuted in this runner; it mirrors the jq that produced `legs923.jsonl`):

```python
TIER_CUTS = (-0.033, 0.057)          # frozen from CLA-436

def tier(zi):
    if zi is None:
        return None
    return 0 if zi < TIER_CUTS[0] else 1 if zi < TIER_CUTS[1] else 2

def asof_index(rows, slate):
    """rows: [(date, i30)] for one skater. Never reads the slate's own game result."""
    same = [r for r in rows if r[0] == slate]
    if same:
        return same[0][1], slate, "SAME"
    prior = [r for r in rows if r[0] < slate]
    if not prior:
        return None, None, "NO_PRIOR"
    d, zi = max(prior)
    return zi, d, "STALE"

def team_share(oz, dz, k=300):
    return (oz + k / 2) / (oz + dz + k)      # prior games only

def tag(leg, idx_rows, slate):
    zi, zd, status = asof_index(idx_rows, slate) if idx_rows else (None, None, "NO_IDX")
    t = tier(zi)
    lead = None
    if (leg["series"] == "KXNHLPTS" and leg["side"] == "no" and leg["thr"] == 2
            and t == 2 and 0.70 <= leg["mid"] < 0.90 and leg["width_c"] <= 5):
        lead = "L923-1"
    return {"leg": leg["id"], "slate": slate, "p_ref": leg["mid"], "zi": zi,
            "zi_date": zd, "zi_status": status, "tier": t, "lead": lead, "action": "NONE"}
```

## 11. Multiple-testing ledger

Saved as `CLA-923_scripts/multiple_testing_ledger.jsonl`.

| Family | Cells | Best | Promoted |
|---|---:|---|---:|
| F1 walk-forward arms × scopes | 50 | Index at 85–90c, t 1.45 | 0 |
| F2 tier tables (walk-forward, frozen, time splits, team-edge sign) | 40 | Frozen high tier vs mid, t 3.2 post hoc | 0 |
| F3 selection and calibration | 20 | Top 4: 42 vs 41 of 44 | 0 |
| F4 robustness (by slate, rung, player cluster) | 45 | High tier 2+ rung, z 2.71 | 0 |
| F5 centre share | 25 | 85–90c, t 1.29 | 0 |
| F6 points-per-game and rung controls | 16 | Index on rung dummies at 85–90c, t 1.23 | 0 |
| F7 game tails and margins | 108 | Low pace, ≤ 4 goals 14.0% vs 25.5% | 0 |
| F8 Dabble by tier | 40 | "More" high tier, t 3.0 post hoc | 0 |
| **Total** | **about 340** | | **0** |

## 12. Limits

- The skater index ends Dec 22 and covers forwards only. 657 of 2,400 legs have no index.
- The tracker has no NHL legs for Dec 22 or 23, and the league was dark Dec 24–25, so the test window is 15 slates.
- Only `KXNHLPTS` is in the tracker universe. Goals, assists and SOG legs were covered on placed tickets by CLA-436 and could not be re-scored here.
- The centre name match ignores accents, so some centres are missed. One Dabble name was ambiguous and dropped.
- Slate-clustered t-statistics rest on 11 clusters (10 for the fresh-index scope).
- The game-tail test has 14 tail events.
- The Python in section 10 has not been run.

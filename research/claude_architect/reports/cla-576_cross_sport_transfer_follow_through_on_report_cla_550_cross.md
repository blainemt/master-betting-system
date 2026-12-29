# CLA-576: Cross-Sport Transfer follow-through on CLA-550 (blueprint for an all-sport booster engine)

**Worker:** Claude Architect, worker 6. **Written:** December 28, 2026, 02:41–03:05 PT.
**Status:** research, spec and prototype only. No bets, no RFQs, no production edits, and no SQLite database opened (`odds_hist.db` included). The December 27+ holdout stays sealed: every input ends at game date 2026-12-26 or earlier.
**Reference input:** `research/claude_architect/reports/cla-550_cross_sport_transfer_4_blueprint_all_sport_booster_engine.md`.
**Scripts and outputs:** `research/claude_architect/reports/CLA-576_scripts/` (the README holds every program body, golden values and traps).

> **Tooling note.** `python3` was refused in this runner (checked 02:41 PT), and so was `jq --slurpfile`. Every number below came from inline `jq`. The corrected prototype `cla576_booster_engine_v2.py` and its 14 tests have **never been executed**.

---

## 1. Bottom line

1. **CLA-550's base-rate layer does not beat the ask on the legs we actually buy.** I joined 100 placed tail-total NO legs (59 NBA, 41 NHL) to their closes and finals. Replacing the ask with the walk-forward base rate changes Brier by +0.00062 (SE 0.00439, z +0.14). A 50/50 blend changes it by −0.00063 (z −0.29). In NBA the ask wins outright: Brier 0.0636, against 0.0669 for the Normal-σ base and 0.0658 for the empirical one. **Keep `p_base` / `base_gap` as monitors only.** The CLA-550 forward test F550-2 is downgraded to a monitor check (F576-2).
2. **Placed NBA tail rungs sit much closer to the line than the blueprint assumed.** The median rung is **k = 1.09σ** above the close (quartiles 0.97 and 1.32; maximum 1.76), not the ≥ 1.55σ that CLA-550 section 5.1 specified. CLA-550's lookup table started at k = 1.5, so its `base_gap` monitor would have been blank for 53 of the 59 joined NBA legs (90%). The table is now extended down to k = 0.5 for every sport (section 4.3).
3. **The tail-total NO lead is real in the joined subset but rests on few slates.** The 100 joined legs had 6 misses against 12.2 expected at the ask (Poisson p = 0.041). One NBA slate that does not join (Dec 23) had **22 legs, 0 misses and 3.0 expected**. That single date supplies about a third of CLA-550's second-half shortfall (2 misses against 8.6 expected). F550-1 stays a shadow lead, and F576-1 now has to pass a leave-one-slate-out test.
4. **Count-sport totals have parity, and it transfers from NHL to MLB only.** Ties are impossible in NHL and MLB, so a game level after regulation ends with one extra goal or run. **68.3% of NHL finals and 59.2% of MLB finals are odd.** Basketball and football are at 50.6–52.7%. Both halves of each sample agree (NHL 66.8% and 69.7%; MLB 59.4% and 59.1%). The NHL part replicates CLA-084 and CLA-571 (0 of 336 Over-9.5 busts were OT-caused), and live `NHL_MIN_RUNG = 10` already keeps the 8.5 rung off tickets. What is new here is the MLB analog and the rung spacing. On the NHL ladder, **NO Over 10.5 adds only 2.6 pp over 9.5**, so paying more than about 2.6c to step up buys little safety. In MLB, 12.5 → 13.5 adds 5.9 pp but 13.5 → 14.5 only 3.4 pp. NO Over 9.5 ran 0.923–0.929 in each of four seasons, but only **0.911 on the 190 games of Nov 27 – Dec 21**, and CLA-560 measured 0.872 on 109 lined games in that window. Placed 9.5 legs at a mean ask of 0.909 (17 for 17; P(all hit at the ask) = 0.197) are therefore priced near this season's rate, not under it. Logged as **F576-3** (rung-spacing test). It needs an unselected ladder capture.
5. **The admission rules filter the right things on 7,272 placed legs (Nov 8 – Dec 26).** Admitted boosters: +0.8 pp against the ask (3,085 legs, z 1.35). Blocked `*PROT` YES under 96c: **−6.7 pp (699 legs, z −3.45)**, and NFL alone −17.8 pp (76 legs). Admitted `*PROT` YES at 96c+: **90 of 90 hit** at a mean ask of 0.974 (P(all hit at the ask) = 0.095). Blocked NCAAB: −2.9 pp (654 legs). Blocked unprotected YES: −0.1 pp, so that block costs no accuracy and enforces the standing order.
6. **The CLA-550 prototype had 11 defects (section 6).** Two of them broke standing rules: the copy cap and the "switch player, never a tighter rung" rule were never enforced, and team caps were never applied. The prototype also blocked winning-side moneyline anchors as "class_not_listed", priced team totals with the game σ, and rejected exact 5c quote widths through float error. The v2 prototype fixes all 11 and adds a test for each.
7. **Dabble NHL structural unders hold in both chronological halves** (+11.0 pp on 33 legs, then +2.9 pp on 73), at slate-clustered t 1.87 on only 11 slates, and the replay has none after December 3. F550-4 stands, with a fresh-data requirement.
8. **0 promotions.** Six forward tests are specified (section 10). Nothing changes on live tickets or Dabble slips.

---

## 2. What CLA-550 left open and what this brief did

| CLA-550 open item | This brief |
|---|---|
| Base-rate layer (`k_rung`, `p_base`) never compared with real asks | Joined 100 placed legs to closes and finals; Brier and k-band tests (4.1, 4.2) |
| P3 table only at k = 1.5, 2, 2.5 | Re-ran P3 at k = 0.5, 0.75, 1.0, 1.25, 1.5, 2.0; reproduces CLA-550 at 1.5 and 2 (4.3) |
| NHL σ measured around the expanding mean, flagged as weak | Replaced by an NHL line-keyed table; parity replicates CLA-084 and CLA-571 and transfers to MLB; season drift checked against CLA-560 (4.4) |
| Maya point 1: selection; no unselected team-market panel | Still blocked (no extract holds unselected NBA/NHL/NFL team-market ladders); quantified the slate concentration; specified the capture (F576-6) |
| Prototype never executed and never checked | Desk-checked against the jq replay: 11 defects; v2 written with 14 tests, still unexecuted (6, 7) |
| Admission rules never replayed on the placed panel | Replayed on all 7,272 legs by sport and verdict (4.5) |
| Dabble structural unders: one pooled number | Split by half and by stat (4.7) |

---

## 3. Data and method

### 3.1 Sources (read-only, all jq-readable, none from a database)

| Panel | Rows | Span | Used for |
|---|---|---|---|
| CLA-295 `wf_plc.jsonl`, placed unique Kalshi legs | 7,272 | Nov 8 – Dec 26 | Tail-total extract (b0), admission replay (b3), `*PROT` 96c+ check |
| CLA-085 `nba_feat.jsonl` | 344 games | Oct 20 – Dec 25 (missing Nov 22, Dec 23, Dec 26) | NBA close `ou`, home handicap `sp`, finals |
| CLA-084 `g_hist.jsonl` + `g_2026.jsonl` | 4,535 NHL finals | 2023-24 – Dec 22, 2026 | NHL line table, parity, leg join |
| CLA-550 `a3_games_unified.jsonl` | 18,178 games | 2010 – Dec 26, 2026 | Low-k σ table, parity by sport, MLB mass |
| CLA-269 `shadow_dabble16_replay.jsonl` | 39 slips, 480 graded legs | Oct 21 – Dec 25 | Dabble structural unders by half and stat |

### 3.2 Join and leakage controls

- **Ticker semantics.** A Kalshi total strike suffix N means "Over N − 0.5" (CLA-298 row `KXNHLTOTAL-…-10` has rung 9.5). Team totals carry team and strike, for example `-SEA21` is SEA Over 20.5. The game key is date + away + home.
- **NBA close.** `sp` in `nba_feat` is the home handicap (mean of margin + sp is −0.10 over 344 games). Home implied team total = (ou − sp)/2; away = (ou + sp)/2.
- **Walk-forward σ.** For each leg, σ is the SD of (final − close) over NBA games on strictly earlier dates (at least 160 prior games). The team σ uses both teams' residuals against implied totals: σ_team averages 11.47, against σ_game 17.57.
- **NHL base rate.** `p_365` is the share of NHL games in the 365 days before the leg date with total below the line. `p_season` uses this season only (at least 292 prior games). No same-day or future game enters.
- **Outcome check.** In every joined leg the final score agrees with the recorded outcome `y` (0 mismatches in NBA and 0 in NHL). The NHL total therefore counts the OT or shootout winner's goal, which is how `tot` is built.
- **Clustering.** SEs are clustered by game (`gk`), except Dabble, which is clustered by slate.
- **Holdout.** Every program filters `d < "2026-12-27"`.

### 3.3 Known limits

- 33 of 92 NBA game/team tail-total legs do not join, because `nba_feat` lacks the Nov 22, Dec 23 and Dec 26 slates. Five of the 41 NHL legs fall after Dec 22. Their outcomes are still used, and base rates use only earlier games.
- The placed panel is the builder's selection, so the same objection as CLA-550 applies.
- Seven NHL legs sit at lines (6.5, 7.5, 10.5, 12.5, 13.5) where the ask is far from the unconditional base rate. For example NO Over 13.5 traded at 0.935 against a 0.996 base, and NO Over 7.5 at 0.94 against 0.73. They look like in-game placements or illiquid quotes. The panel has no placement timestamp relative to puck drop, so those legs cannot be separated (Maya, section 12).

---

## 4. Results

### 4.1 Where the placed tail rungs sit, and whether the base rate beats the ask

**NBA (59 joined legs; 37 game totals, 22 team totals).**

| k band (σ above close) | Legs | Misses | Expected at ask | Expected at Normal | Mean ask | Mean Normal p |
|---|---|---|---|---|---|---|
| k < 1.0 | 18 | 3 | 2.9 | 3.6 | 0.837 | 0.800 |
| 1.0 ≤ k < 1.25 | 23 | 1 | 3.0 | 3.2 | 0.871 | 0.862 |
| 1.25 ≤ k < 1.5 | 12 | 0 | 1.0 | 1.0 | 0.919 | 0.914 |
| k ≥ 1.5 | 6 | 0 | 0.5 | 0.3 | 0.922 | 0.946 |
| **All** | **59** | **4** | **7.3** | **8.1** | **0.876** | **0.862** |

| Predictor | Brier | Mean p |
|---|---|---|
| Ask | **0.0636** | 0.876 |
| Normal at walk-forward σ | 0.0669 | 0.862 |
| Empirical standardised residual (prior games) | 0.0658 | 0.867 |

| Split | Legs | Misses | Expected at ask | Mean base − ask |
|---|---|---|---|---|
| Base ≤ ask | 44 | 4 | 5.6 | −2.4 pp |
| Base > ask | 15 | 0 | 1.7 | +1.7 pp |
| Game totals (σ 17.6, mean k 1.14) | 37 | 3 | 4.6 | — |
| Team totals (σ 11.5, mean k 1.11) | 22 | 1 | 2.7 | — |

**Reading.** The ask sits about 1.4 pp *above* the σ base on average. The market folds in pace, injuries and matchup information that a σ multiple cannot see, and it is the better probability. Both base-gap halves beat the ask, so the lead does not come from legs the base rate would have picked. The lead is also spread across the k bands rather than concentrated at far rungs. **"Push to a farther rung" is not where the NBA edge comes from.**

**NHL (41 game-total legs; base rates from strictly earlier games).**

| Line | Legs | Misses | Expected at ask | Mean ask | Base (365 d) | Base (season) |
|---|---|---|---|---|---|---|
| 6.5 | 1 | 0 | 0.2 | 0.830 | 0.520 | 0.517 |
| 7.5 | 2 | 1 | 0.1 | 0.940 | 0.731 | 0.726 |
| **8.5** | **16** | **1** | **2.5** | **0.842** | **0.816** | 0.812 |
| **9.5** | **17** | **0** | **1.5** | **0.909** | **0.924** | 0.924 |
| 10.5 | 2 | 0 | 0.3 | 0.870 | 0.948 | 0.941 |
| 12.5 | 1 | 0 | 0.1 | 0.900 | 0.992 | 0.990 |
| 13.5 | 2 | 0 | 0.1 | 0.935 | 0.996 | 0.994 |
| **All** | **41** | **2** | **4.85** | **0.882** | **0.869** | 0.867 |

Brier: ask 0.0532, 365-day base 0.0516, season base 0.0518. Base > ask: 17 legs, 0 misses against 1.7 expected (mean gap +4.2 pp). Base ≤ ask: 24 legs, 2 misses against 3.1 (gap −5.1 pp).

**Reading.** On the two rungs with real samples, the market prices **NO Over 8.5 above its base rate (0.842 against 0.816) and NO Over 9.5 below it (0.909 against 0.924)**. That is the shape expected if quotes are smoothed across a ladder whose true mass is lumpy (section 4.4). With 33 legs and 1 miss the difference between the rungs proves nothing. It is a mechanism worth an unselected test.

### 4.2 Pooled test (100 legs, 70 games)

| Arm | ΔBrier vs ask | SE (game-clustered) | z |
|---|---|---|---|
| Base rate (NBA empirical, NHL 365-day) | +0.00062 | 0.00439 | +0.14 |
| 50/50 blend of ask and base | −0.00063 | 0.00213 | −0.29 |
| NBA base only | +0.00221 | 0.00307 | +0.72 |
| NHL base only | −0.00166 | 0.00973 | −0.17 |
| NHL blend | −0.00242 | 0.00477 | −0.51 |

Chronological halves of the joined set (50 legs each): Nov 11 – Dec 11, 3 misses against 6.2 expected; Dec 11 – Dec 26, 3 against 5.9. In the joined subset, the lead appears in both halves. CLA-550's per-sport halves put it all after Dec 8 (NHL) and Dec 21 (NBA). The difference comes from which slates join: the unjoined NBA legs are **Nov 22 (8 legs, 2 misses, 0.9 expected), Dec 23 (22 legs, 0 misses, 3.0 expected) and Dec 26 (3 legs, 0 misses, 0.2 expected)**. Where the lead "sits" therefore depends on one or two slates. Its location is not robust, and neither is its size.

The regression slope of (y − ask) on (base − ask) is +0.42 (descriptive; no SE claimed at 6 misses).

### 4.3 Base-rate table extended to low k (walk-forward, through Dec 26)

P(NO Over hits) at line = close + kσ, where σ comes from strictly earlier games. The YES-floor mirror is in `b4_sigma_rungs_low_k.jsonl`.

| Sport | Games scored | σ (last) | k 0.5 | k 0.75 | k 1.0 | k 1.25 | k 1.5 | k 2.0 |
|---|---|---|---|---|---|---|---|---|
| Normal | — | — | 0.691 | 0.773 | 0.841 | 0.894 | 0.933 | 0.977 |
| NBA | 263 | 17.44 | 0.692 | 0.757 | 0.837 | **0.913** | 0.947 | 0.981 |
| NFL | 4,197 | 13.19 | 0.704 | 0.769 | 0.837 | 0.888 | 0.920 | 0.966 |
| NCAAB | 1,981 | 16.75 | 0.688 | 0.792 | 0.852 | 0.900 | 0.934 | 0.974 |
| NCAAF | 231 | 14.65 | 0.671 | 0.784 | 0.861 | 0.896 | 0.948 | 0.987 |
| MLB | 6,146 | 4.41 | 0.691 | 0.759 | 0.822 | 0.876 | 0.916 | 0.958 |
| NHL (σ around mean) | 4,332 | 2.32 | 0.750 | 0.756 | 0.824 | 0.927 | 0.927 | 0.952 |

The k = 1.5 and 2.0 columns reproduce CLA-550 P3 exactly, except MLB at k = 1.5 (0.916 here, 0.915 in CLA-550, a rounding difference). At k ≈ 1.1, where NBA legs actually sit, NBA is at Normal (0.837 at k = 1.0, 0.913 at k = 1.25). The NHL row steps in integer jumps (0.750, 0.756, 0.824, 0.927, 0.927), because σ = 2.3 goals moves the line across only one integer per 0.43σ. **A σ multiple is the wrong coordinate for NHL and MLB.** Use the line table in 4.4.

### 4.4 Parity: the count-sport structure the σ table cannot see

| Sport | Finals | Share of odd totals | Median total | P(median) | P(median + 1) | P(median − 1) |
|---|---|---|---|---|---|---|
| NHL | 4,535 | **0.683** | 6 | 0.111 | 0.203 | 0.223 |
| MLB | 6,352 | **0.592** | 8 | 0.072 | 0.101 | 0.112 |
| NFL | 4,403 | 0.527 | 44 | 0.038 | 0.025 | 0.037 |
| NCAAF | 311 | 0.527 | 52 | 0.035 | 0.010 | 0.032 |
| NCAAB | 2,233 | 0.517 | 149 | 0.030 | 0.020 | 0.015 |
| NBA | 344 | 0.506 | 226 | 0.017 | 0.038 | 0.020 |

**Mechanism.** In NHL and MLB a game cannot end level. A regulation tie (always an even total) gets one extra goal or run and becomes odd, and one-goal or one-run margins are the most common. Football and basketball have parity close to even. Football's lumpiness is key numbers (3 and 7) on margins, not parity on totals.

**NHL NO Over line table (P(total < line)) by season:**

| Season | Games | Mean | OT/SO share | 6.5 | 7.5 | 8.5 | 9.5 | 10.5 | 11.5 |
|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 1,312 | 6.23 | 0.207 | 0.543 | 0.751 | 0.820 | 0.924 | 0.949 | 0.988 |
| 2024-25 | 1,312 | 6.08 | 0.207 | 0.577 | 0.755 | 0.833 | 0.926 | 0.960 | 0.986 |
| 2025-26 | 1,311 | 6.25 | 0.248 | 0.532 | 0.749 | 0.821 | 0.929 | 0.950 | 0.983 |
| 2026-27 (to Dec 22) | 600 | 6.35 | 0.228 | 0.517 | 0.733 | 0.817 | 0.923 | 0.942 | 0.982 |

Mass per total (all four seasons): 7 goals 0.203, 8 goals 0.075, **9 goals 0.102**, 10 goals 0.026, 11 goals 0.034, 12 goals 0.008.
MLB mass (2023 – Aug 2025): 11 runs 0.073, 12 runs 0.049, **13 runs 0.059**, 14 runs 0.034, 15 runs 0.029.

**What this means for leg selection.**
- Each step up the NO Over ladder buys the probability of the total it newly covers. NHL 8.5 → 9.5 buys **+10.2 pp** (the 4-4 regulation ties that end 5-4). NHL 9.5 → 10.5 buys only **+2.6 pp**. If Kalshi spaces adjacent rungs smoothly, the odd-top rungs (7.5, 9.5, 11.5) are relatively cheap, and the even-top rungs (8.5, 10.5) are relatively dear.
- Corollary for ticket construction: **on NHL, prefer NO Over 9.5 to NO Over 10.5 unless the 10.5 rung costs less than about 2.6c more.** The 10.5 rung adds little safety and gives up multiplier. The same applies to MLB 12.5 → 13.5 (+5.9 pp) against 13.5 → 14.5 (+3.4 pp).
- This is a **pricing hypothesis, not a measured edge**. The placed asks fit it (8.5 above base, 9.5 below), but only on 33 legs, chosen by the builder, and in matchups the base rate does not condition on.

**Prior work and the current-season check.** NHL parity is not new. CLA-084 and CLA-571 found it: 0 of 336 Over-9.5 busts were OT-caused, while 8.5 and 10.5 are OT-exposed. Live `NHL_MIN_RUNG = 10` already excludes the 8.5 rung. This brief adds the six-sport comparison (only MLB shares the structure), the MLB tail masses, and the rung-spacing reading. The **level** of the 9.5 base rate has drifted down this season:

| Window (2026-27) | Games | P(total ≤ 9), NO Over 9.5 | P(total ≤ 8), NO Over 8.5 |
|---|---|---|---|
| Sep 29 – Nov 26 | 399 | 0.930 | 0.812 |
| Nov 27 – Dec 21 | 190 | **0.911** | 0.826 |
| Dec 8 – Dec 22 | 115 | 0.922 | 0.843 |
| CLA-560, 109 lined games, Nov 27 – Dec 21 | 109 | 0.872 | — |

The engine should therefore take the NHL line table from a **trailing 60-day window, shrunk toward the four-season value** (weight n/(n + 300)), not from the pooled 0.925. At 190 recent games that gives 0.911·0.39 + 0.925·0.61 ≈ 0.920. CLA-560's proposed rule R560-1, `min(empirical or count pmf, mid)` for booster qualification, is consistent with this. The v2 prototype's `LINE_CDF` holds the pooled values and needs this refresh before any shadow run.

### 4.5 Admission replay on every placed leg (pre-bet audit dry run)

CLA-550 rules plus the v2 anchor fix, applied to the 7,272 placed legs of Nov 8 – Dec 26 (`b3_admission_replay_cells.jsonl`).

| Verdict | Legs | Hit | Ask | Hit − ask (pp) | SE | z |
|---|---|---|---|---|---|---|
| Admitted booster (B1 total NO, B3 prop NO, 82–97c) | 3,085 | 0.904 | 0.896 | +0.8 | 0.6 | 1.35 |
| Admitted `*PROT` YES at 96c+ | 90 | 1.000 | 0.974 | +2.6 | — | all hit |
| Admitted winning-side moneyline anchor at 82c+ | 9 | 0.889 | 0.867 | +2.2 | 10.3 | 0.22 |
| Watch-only 98c+ booster | 76 | 1.000 | 0.984 | +1.6 | — | all hit |
| Blocked `*PROT` YES under 96c | 699 | 0.805 | 0.872 | **−6.7** | 1.9 | **−3.45** |
| Blocked unprotected YES prop | 1,411 | 0.838 | 0.839 | −0.1 | 1.1 | −0.07 |
| Blocked NCAAB (live exclusion) | 654 | 0.826 | 0.855 | −2.9 | 1.9 | −1.51 |
| Blocked booster under 82c | 649 | 0.750 | 0.758 | −0.8 | 1.9 | −0.43 |
| Shadow-only class (spread NO, total YES floor, spread YES, ML NO) | 573 | 0.813 | 0.820 | −0.7 | 2.3 | −0.29 |
| Blocked moneyline under 82c | 26 | 0.731 | 0.676 | +5.5 | 9.2 | 0.59 |

By sport (cells with 20+ legs):

| Sport | Verdict | Legs | Hit − ask (pp) | SE | z |
|---|---|---|---|---|---|
| NBA | admitted booster | 1,843 | +0.6 | 0.8 | 0.77 |
| NBA | `*PROT` YES 96c+ | 82 | +2.6 | — | all hit |
| NBA | blocked `*PROT` < 96c | 623 | −5.3 | 1.8 | −2.91 |
| NBA | blocked unprotected YES | 1,257 | −0.3 | 1.2 | −0.30 |
| NHL | admitted booster | 881 | **+2.0** | 1.2 | 1.63 |
| NHL | shadow-only class | 102 | −3.7 | 4.2 | −0.89 |
| NFL | admitted booster | 360 | −1.0 | 1.3 | −0.79 |
| NFL | blocked `*PROT` < 96c | 76 | **−17.8** | 8.0 | −2.22 |
| NFL | blocked unprotected YES | 121 | +2.4 | 4.5 | 0.53 |
| NCAAF | shadow-only class | 37 | +0.5 | 4.8 | 0.10 |
| NCAAB | blocked (live exclusion) | 654 | −2.9 | 1.9 | −1.51 |

**Reading.** The engine's blocks remove the one class that is clearly negative (`*PROT` YES under 96c) and leave admitted legs at or slightly above the ask in NBA and NHL. NFL admitted boosters run 1 pp under the ask (z −0.8), so NFL NO ceilings are filler, not boosters. All 90 `*PROT` YES legs at 96c+ hit, but they come from only 5 slates and 34 games, and P(all hit at the ask) is 0.095. That supports the 96c+ rule without showing anything beyond it.

### 4.6 `*PROT` floors by sport

| Sport | 96c+ legs | 96c+ hit | Under-96c legs | Under-96c hit − ask |
|---|---|---|---|---|
| NBA | 82 | 82 of 82 | 623 | −5.3 pp |
| NFL | 8 | 8 of 8 | 76 | −17.8 pp |
| NHL, NCAAF, MLB | no `*PROT` series | — | — | — |

NHL, NCAAF and MLB still have **no allowed YES player-prop leg**, because `*PROT` is mandatory and no such series exists. Their tickets use team-market NO legs, NO ceilings, and winning-side game YES anchors only.

### 4.7 Dabble 16-leg structural unders (CLA-269 replay, slate-clustered)

| League | Leg type | Legs | Slates | Hit | Model p | Hit − p (pp) | SE | t |
|---|---|---|---|---|---|---|---|---|
| NHL | structural under, all | 106 | 11 | 0.840 | 0.786 | +5.4 | 2.9 | 1.87 |
| NHL | structural under, Nov 3 – Nov 21 | 33 | 4 | 0.939 | 0.829 | +11.0 | 7.8 | 1.42 |
| NHL | structural under, Nov 25 – Dec 3 | 73 | 7 | 0.795 | 0.766 | +2.9 | 2.3 | 1.23 |
| NHL | structural under, assists "less" | 86 | 9 | 0.814 | 0.757 | +5.7 | 3.2 | 1.76 |
| NHL | structural under, goals "less" | 20 | 3 | 0.950 | 0.909 | +4.1 | 2.4 | 1.70 |
| NHL | other | 130 | 15 | 0.585 | 0.634 | −4.9 | 3.9 | −1.26 |
| NBA | structural under | 26 | 2 | 0.885 | 0.872 | +1.2 | 1.2 | 0.99 |
| NBA | other | 200 | 20 | 0.645 | 0.613 | +3.2 | 4.2 | 0.76 |
| NFL | other | 18 | 2 | 0.778 | 0.620 | +15.8 | 12.6 | 1.25 |

The NHL structural-under edge is positive in both halves and both stats, and it shrinks from the first half to the second. The replay has no structural-under slate after December 3. For a 16-leg slip, swapping three NHL "other" legs for structural unders is worth about +0.75 expected hits (CLA-550), with slip size fixed at 16.

---

## 5. Per-sport transfer cards (revised)

Each card gives the analog, the data, the expected effect on true leg hit probability against the mid when the engine admits the leg, and the test plan. The effects are planning values after shrinkage, not point estimates.

### 5.1 NBA
- **Analog.** Tail-total and team-total NO at the rungs the market actually offers in the 82–97c band, which is **k ≈ 0.9–1.5σ** (game σ 17.4, team σ 11.5), not ≥ 1.55σ. NO ceilings from other games are filler. Anchors are winning-side `KXNBAGAME` YES and `*PROT` floors at 96c+ only.
- **Data.** 59 joined tail legs (`b1`), 1,843 admitted boosters, 82 `*PROT` 96c+ legs, `nba_feat` 344 games (three slates missing; repair the extract before F576-1 scoring).
- **Expected effect.** Tail-total NO: **+1 pp** against the ask (observed +5.0 pp in CLA-550, but Dec 23 alone carries 3.0 expected misses at zero). Base-rate layer: **0** (Brier worse than the ask). NO ceilings: +0.6 pp (z 0.8), treated as 0. `*PROT` YES under 96c: −5.3 pp, blocked.
- **Test plan.** F576-1 (tail NO forward with leave-one-slate-out), F576-2 (base-gap monitor), F576-5 (`*PROT` 96c+ calibration).

### 5.2 NFL
- **Analog.** Tail-total NO at close + kσ (σ 13.2); spread NO beyond 19–24 points (CLA-106); wind ≥ 15 mph as an Over-side veto, only where weather is non-null. `*PROT` 96c+ anchors. Football totals have no parity effect (52.7% odd); key numbers act on margins, which is a spread-rung question.
- **Data.** 6 placed tail legs (too thin), 360 admitted boosters, 8 `*PROT` 96c+ legs, `nfl_feat` 4,403 regular-season games.
- **Expected effect.** Tail-total NO: 0 to +1 pp. NO ceilings: **−1 pp** (z −0.8): use them only as filler, below NHL and NBA ceilings in rank. `*PROT` under 96c: −17.8 pp, blocked.
- **Test plan.** F576-1 (pooled), F576-5. The base-rate table is from b4 (k = 1.0 → 0.837).

### 5.3 NHL
- **Analog.** KXNHLTOTAL NO Over 9.5 is the canonical booster; live `NHL_MIN_RUNG = 10` already sets it as the floor rung. Price it from a **trailing, shrunk line table**, not from σ: 0.923–0.929 per season, but 0.911 on Nov 27 – Dec 21. Prefer odd-top rungs (9.5, 11.5). NO Over 10.5 adds only 2.6 pp over 9.5. Keep the goalie confirmation, xG and referee checks as vetoes (CLA-084, CLA-120). NO ceilings capped at one per team. No `*PROT` series, so no YES player props.
- **Data.** 41 placed tail legs (36 joined), 881 admitted boosters, 4,535 finals with OT/SO flags.
- **Expected effect.** NO Over 9.5 at ask ≤ the shrunk trailing base (about 0.92): **0 to +1 pp** (lowered from CLA-550's +1 to +3 because of the season drift and CLA-560's 0.872). NO Over 9.5 at 94c+: −1 to −3 pp unless the goalie or xG filter moves the game. NO ceilings: **+2.0 pp observed (z 1.6), plan +1**. Dabble structural unders: +3 pp planned (observed +5.4).
- **Test plan.** F576-3 (parity rung pairs, unselected), F576-1, F576-4 (Dabble).

### 5.4 NCAAB (research only; never on a live Kalshi ticket)
- **Analog.** Tail NO at close + kσ (σ 16.8; Normal-like). Parity is 51.7%, so no effect.
- **Data.** 654 placed legs, which the replay blocks at −2.9 pp (z −1.5).
- **Expected effect on a live ticket:** not applicable. The data support the exclusion.
- **Test plan.** Shadow S550-NCAAB stays; it has no promotion path unless Blaine lifts the exclusion.

### 5.5 NCAAF
- **Analog.** Tail NO at close + kσ (σ 14.7), borrowing NFL's skew class. Bowl-season spread NO.
- **Data.** 37 placed legs, all in shadow classes (+0.5 pp); 311 games.
- **Expected effect.** 0 pp.
- **Test plan.** Folded into F576-1. Keep the `secure_unproven` label until 60 graded booster legs exist.

### 5.6 MLB (2027 season)
- **Analog.** NO Over from the **line table** with parity (59.2% odd; 13 runs 0.059 against 12 runs 0.049). Prefer odd-top rungs (12.5 → 13.5 buys +5.9 pp). Run-line NO on large favourites. Park and wind filters keyed by venue id. No `*PROT` series.
- **Data.** 6,352 games, 2023 – Aug 2025; 0 MLB series in the combo collection on Dec 26.
- **Expected effect.** Unknown against Kalshi asks. A smooth (Normal-σ) engine would mis-rank adjacent rungs by 1–3 pp.
- **Test plan.** F550-5 (opening week 2027: check for MLB series), plus F576-3 run on MLB ladders.

---

## 6. Desk-check of the CLA-550 prototype (defects)

Each defect was found by reading the CLA-550 code against the jq replay and the standing rules. None of the code was executed.

| ID | Defect in CLA-550 section 8 | Effect | v2 fix |
|---|---|---|---|
| D1 | `score_leg` never sets `ukey`; `assemble` falls back to the ticker | Two rungs of one player both pass the copy cap: **copy cap and "switch player" rule not enforced** | `ukey_of()` builds `player|id`, `game|total`, `game|teamtotal|team`, `game|margin` |
| D2 | `team` never set | NO-ceiling team caps (NBA 6, NFL 3, NHL 1) never applied | Team carried from the quote; props without a team get `prop_missing_team` |
| D3 | `width > 0.05` in floats | An exact 5c width (0.94 / 0.89 → 0.05000000000000004) is rejected | Integer cents |
| D4 | `B0_ml_yes` gets `class_not_listed` | Winning-side YES anchors, which the standing orders require, are blocked | Admitted at 82c+ as anchors |
| D5 | No maker-flight warning on 99–100c legs; 98c+ boosters blocked only implicitly | GB-145's warning missing | Named `watch_98c_plus` reason for boosters; `maker_flight_risk` monitor on every 99c+ leg |
| D6 | `(ask + bid)/2` with a missing bid | Crash, or a silent mid = ask/2 | `no_bid` reason |
| D7 | One σ per sport | Team totals priced with game σ 17.4 instead of team σ 11.5, so k understated by 35% | `SIGMA_TEAM` and `sigma_kind` |
| D8 | Table starts at k = 1.5 and returns None below | `base_gap` blank for 53 of 59 joined NBA legs (median k 1.09) | Table from k = 0.5 (b4) |
| D9 | NHL and MLB priced by σ multiple | Integer steps and parity ignored | `LINE_CDF` tables, `k_basis = "line_table"`, `parity_top` |
| D10 | Ranking loop could reach a tighter rung after the safer one was skipped | Violates "never move to a tighter rung" | Only the safest admitted rung per unit is eligible; a capped unit skips the whole player |
| D11 | Dabble writer and holdout constant declared but not coded | 16-leg rule and holdout guard untested | `dabble16()` raises unless exactly 16 legs and, on NHL slates, the goalie gate has passed; `grade()` refuses outcomes dated 2026-12-27+ |

Also checked and fine: `classify` tests `TOTAL` before prop tests (the TOTALPRECISE trap); `sport_of` tests `KXNCAAMB` and `KXNCAAF` before `KXNBA`; budget arithmetic.

---

## 7. Engine v2 specification

### 7.1 Leg features (exact definitions)

| Feature | Definition |
|---|---|
| `mid` | (best bid + best ask)/2 for the side bought, last quote at or before build time `tb` |
| `width_c` | `round(100·ask) − round(100·bid)`; admit only if ≤ 5 |
| `p_leg` | `min(mid, 0.965)` for B3 NO ceilings; `mid` otherwise (CLA-184/274: the mid is the leg probability) |
| `comp` | B0 moneyline, B1 total NO, B1y total YES, B2 spread NO, B3 prop NO, B4 `*PROT`, B5 unprotected YES |
| `ukey` | `player|<id>` for every prop class; `<game>|total`, `<game>|teamtotal|<team>`, `<game>|margin` |
| `k_basis` | `line_table` for NHL and MLB game totals; `sigma` otherwise |
| `k_rung` | `(line − L)/σ`, where L is the close (game) or the implied team total ((ou ∓ spread)/2) and σ is `SIGMA_GAME` or `SIGMA_TEAM`, refreshed weekly on strictly earlier games |
| `p_base` | `K_TABLE` interpolation (k ≥ 0.5) or `LINE_CDF[floor(line)]` |
| `parity_top` | `odd` / `even`: parity of `floor(line)`, the highest total the NO side still wins on |
| `base_gap` | `p_base − mid`; **monitor only** (section 4.2: z +0.14) |
| `rung_pair_gap` | For NHL/MLB with both neighbours quoted: (ask(L) − ask(L−1)) − (CDF(⌊L⌋) − CDF(⌊L⌋−1)); monitor for F576-3 |

### 7.2 Admission rules (all sports)

1. Core 6 only; **NCAAB never live**; series must be in the combo collection.
2. Boosters (B1, B3): 82c ≤ ask ≤ 97c; 98c+ is watch-only.
3. YES player props: `*PROT` **and** ask ≥ 96c; unprotected YES never; NHL, NCAAF and MLB have none.
4. Anchors: winning-side game YES at 82c+.
5. Shadow only: B2 spread NO, B1y total YES floors, B2y, moneyline NO.
6. One game-level leg per game; NO-ceiling team caps NBA 6, NFL 3, NHL 1, NCAAF 1, MLB 1.
7. Copy cap 1 per unit per wave. Only the safest admitted rung per player is eligible. If that unit is capped, **switch player**; never take a tighter rung.
8. Rank by keep ratio `ln(ask)/ln(mid)`, then `p_leg`. On NHL/MLB totals, break ties toward odd-top rungs (shadow tag only, until F576-3 passes).
9. Ticket budget: expected misses ≤ 0.69. Protected Picks on every ticket.

### 7.3 Per-sport parameter table v2 (frozen December 28, 2026; research values)

| Sport | σ game | σ team | Base table | Parity (odd share) | Tail pool | `*PROT` | Extra vetoes and monitors |
|---|---|---|---|---|---|---|---|
| NBA | 17.44 | 11.47 | k table | 0.506 | PRO | yes | none (OT veto null, CLA-179) |
| NFL | 13.19 | not measured | k table | 0.527 | PRO | yes | wind ≥ 15 mph Over side; weather-null flag |
| NHL | — | — | line table | **0.683** | PRO | no | goalie unconfirmed, backup goalie, pulled-goalie script |
| NCAAB | 16.75 | — | k table | 0.517 | NCAAB (separate; research only) | no | live exclusion |
| NCAAF | 14.65 | — | k table (NFL skew class) | 0.527 | PRO | no | opt-out list (priced) |
| MLB | — | — | line table | **0.592** | PRO | no | venue-id park factor; wind out ≥ 10 mph |

### 7.4 Pseudocode

```
for slate in slates:
    tb = first_non_ncaab_start - 30 min
    for q in last_quote_at_or_before(tb):            # every rung, admitted or not (F576-6 capture)
        row = score_leg(q)                           # features 7.1, reasons per rule 7.2
        write_shadow_leg(row)
    for wave in waves:
        t = assemble(admitted rows, prior_exposure = units used in earlier waves,
                     caps = 7.2 rules 6–7, budget = 0.69)
        t.audit = prebet_audit(t)                    # section 9
        write_shadow_ticket(t, stake_usd = 0.00)
        prior_exposure += units(t)
    if dabble_slate: write_dabble16(select_16(), nhl_goalie_gate_passed)   # raises unless 16
grade later only for dates the holdout has opened (Blaine)
```

The full prototype is `CLA-576_scripts/cla576_booster_engine_v2.py`: 14 unit tests covering D1–D11, the NCAAB block, `*PROT` 95c/96c, unprotected YES, the Dabble 16 assert and the holdout seal. It has never been executed.

---

## 8. Shadow-output schema v2

**Leg row, `cla576.booster_engine.sport_leg.v2`** (one JSONL per slate, written under `CLA-576_scripts/shadow/`, never to production paths):

```json
{
  "schema": "cla576.booster_engine.sport_leg.v2",
  "slate_date": "2026-12-28", "tb": "2026-12-28T15:30:00-08:00",
  "sport": "nhl", "comp": "B1_total_no",
  "ticker": "KXNHLTOTAL-26DEC28AAABBB-10", "side": "no", "game": "26DEC28AAABBB", "team": null,
  "ukey": "26DEC28AAABBB|total", "rung_rank": 2,
  "ask": 0.91, "bid": 0.89, "mid": 0.90, "width_c": 2, "p_leg": 0.90, "keep_ratio": 0.895,
  "k_basis": "line_table", "sigma_kind": null, "k_rung": null,
  "p_base": 0.926, "base_gap": 0.026, "parity_top": "odd",
  "rung_pair_gap": -0.035, "neighbour_asks": {"8.5": 0.84, "10.5": 0.95},
  "tail_pool": "PRO", "admit": true, "reasons": [],
  "monitors": ["base_gap_monitor_only", "goalie_status:confirmed"],
  "stake_usd": 0.00, "y": null
}
```

**Ticket row, `cla576.booster_engine.ticket.v2`:** `{schema, slate_date, wave_label, legs[], n_legs, n_games, comps{}, exp_misses, p_all_hit_indep, posted_mult, prot_compliant, protected_picks_required: true, same_game_max, dup_overlap_max, audit_verdict, audit_reasons[], stake_usd: 0.00}`.

**Dabble row, `cla576.booster_engine.dabble16.v2`:** `{slate_date, n_legs: 16, legs[{player, stat, line, side, sport, struct_under, p}], exp_hits, nhl_goalie_gate_passed}`. The writer refuses any slip that does not have exactly 16 legs.

**Ladder capture row, `cla576.ladder_capture.v1`** (needed for F576-3 and F576-6): `{slate_date, tb, series, game, team, rungs:[{line, yes_bid, yes_ask, no_bid, no_ask}], close_total, close_spread, source_file}`. Built by copying the rung lists that the existing prewarm output already contains. It needs no new Kalshi calls by research workers.

---

## 9. Pre-bet and post-mortem audit hooks v2

**Pre-bet (PASS / WARN / BLOCK per ticket):**
- BLOCK: unprotected YES player prop; `*PROT` YES under 96c; any NCAAB leg; a sport outside the core 6; a Dabble slip without exactly 16 legs; a tighter rung of a player whose safer rung is used or capped; a ticket without Protected Picks.
- WARN: expected misses > 0.69; more than one game-level leg per game; more than one NHL NO ceiling per team; same-game share above 30%; any 99–100c leg; NHL goalie unconfirmed at build; NFL Over-side leg with null weather; **NHL/MLB NO Over on an even-top rung when the odd-top rung one step down is quoted within 3c** (monitor wording only; it becomes a rule only if F576-3 passes).
- Monitors (never reasons): `base_gap`, `rung_pair_gap`, `parity_top`.

**Post-mortem (graded tickets, after the holdout opens):**
- Attribute each miss to `{sport, comp, k band or line, parity_top, same_game_n, veto present, slate}`.
- Tag NHL tail misses `regulation_tie_ot` (5-4 type), `empty_net_late` or `pulled_goalie`; MLB tail misses `extra_innings`. Parity predicts that misses on even-top NHL rungs (8.5, 10.5) include a large share of regulation-tie OT games.
- Report every class's misses against expected misses with a leave-one-slate-out column. Count cash-outs as cash-outs, not wins (the `legs_all.jsonl` trap).

---

## 10. Forward tests and promotion criteria

No change goes live until Blaine has seen it and said yes. Each test is scored once on post-holdout data, with the last 20% of forward slates kept untouched.

| ID | Hypothesis | Forward sample | Pass bar (all required) | Status |
|---|---|---|---|---|
| **F576-1** (supersedes F550-1) | Tail-total NO in NBA + NHL + NFL + NCAAF at 82–96c beats the ask | ≥ 150 legs, ≥ 15 slates, ≥ 3 sports | hit − ask ≥ +2.0 pp; game-clustered **t ≥ 3.0**; positive in both halves; **still ≥ +1.5 pp with t ≥ 2.5 after dropping the single best slate**; untouched holdout positive | shadow |
| **F576-2** (downgrades F550-2) | `p_base` (k table or line table) improves Brier over the ask | ≥ 300 total-market legs | ΔBrier < 0 with t ≤ −3.0 pooled; no sport worse. Otherwise `base_gap` stays a monitor permanently | monitor |
| **F576-3** (new) | NHL/MLB odd-top NO Over rungs beat the ask by more than even-top rungs (parity mispricing) | Unselected ladder capture: ≥ 300 rung-legs per parity class, ≥ 40 slates | (hit − ask)_odd − (hit − ask)_even ≥ +2 pp; game-clustered t ≥ 3.0; both halves positive; `rung_pair_gap` sign agrees | needs the ladder capture |
| **F576-4** (= F550-4) | NHL Dabble structural unders beat model p | ≥ 150 legs, ≥ 20 slates, all after Dec 3 | hit − p ≥ +3 pp, slate-clustered t ≥ 3.0; slips exactly 16 legs; goalie gate on | shadow |
| **F576-5** (extends F550-3) | `*PROT` YES at 96c+ is calibrated in NBA and NFL | ≥ 150 legs (≥ 40 NFL) | hit ≥ ask − 1 pp. A keep-the-rule check: under-96c stays blocked whatever the result | standing rule |
| **F576-6** (Maya point 1) | The tail-total NO lead is not a builder-selection artefact | Unselected capture, same slates as F576-1 | Unselected tail NO at 82–96c: hit − ask within 1 pp of the selected panel, or positive with t ≥ 2 | needs the ladder capture |
| F550-5 | MLB tail NO calibrated against Kalshi asks once listed | 30 slates after MLB series appear | measure only (no promotion before 100 legs) | 2027 season |

Promotion means a written proposal to Blaine with these numbers, not a code change.

---

## 11. Multiple-testing ledger entries

Contrasts examined in this brief:
- NBA: 4 k bands, 2 base-gap splits, 2 kinds, 3 Brier arms = 11.
- NHL: 7 lines, 2 base-gap splits, 3 Brier arms = 12.
- Pooled: 2 arms, 2 sport splits × 2 arms, 2 halves = 8.
- Admission replay: 28 cells.
- Low-k table: 36 descriptive rates (no hypothesis attached).
- Parity: 6 sports, plus 2 halves each for NHL and MLB = 10.
- Dabble: 9 cells.

That is about **114 contrasts** (about 264 with CLA-550's roughly 150). A family bar at α 0.05 is |z| ≈ 3.6. The only result past |z| 3 is the blocked `*PROT`-under-96c cell (z −3.45), and that confirms an existing rule rather than proposing a new one. Parity is a structural frequency (n = 4,535 and 6,352, stable in halves), not a betting contrast. Its betting test is F576-3. **0 promotions.**

---

## 12. Maya's red-team pass

1. **Selection is still unmeasured.** No extract holds unselected NBA, NHL or NFL team-market ladders before Dec 27 (CLA-544 confirmed the same gap). Every Kalshi number here is "legs the builder chose". F576-6 and the ladder-capture schema are the fix; nothing in this brief closes it.
2. **Slate concentration.** One unjoined NBA slate (Dec 23: 22 legs, 0 misses, 3.0 expected) is worth about a third of CLA-550's second-half shortfall. Any forward pass must survive leave-one-slate-out (built into F576-1).
3. **Base rate against matchup information.** The unconditional NHL table ignores goalies and pace. "Ask below base" can mean the market knows the game is high-scoring. On NBA, where the market's information was testable, the ask beat the base rate. Parity is a different claim: it is about the *shape* of adjacent rungs, which matchup information shifts but does not remove. That is why F576-3 compares rung pairs within a game rather than asks against a base level.
4. **Timestamps.** Several NHL legs at lines far from the pre-game distribution (7.5 at 0.94, 13.5 at 0.935) look in-game. The placed panel has no placement time relative to start, so pre-game and live legs mix. The shadow writer records `tb`; the forward panel will not have this problem.
5. **Missing joins.** 33 NBA legs (3 slates) and 5 NHL legs did not join. The Brier comparisons use only joined legs, while the lead counts use all legs. The two numbers are not on the same base, and section 4.2 says so.
6. **Code not run.** The v2 defects were found by reading the code, not by running it. The prototype is untested until a runner allows Python.
7. **Base-rate drift.** The NHL 9.5 rate moved from 0.930 (Sep 29 – Nov 26) to 0.911 (Nov 27 – Dec 21), and CLA-560's lined subset shows 0.872. A pooled four-season table would over-state NHL tail boosters this season by 1–5 pp. The trailing shrunk table (4.4) is mandatory, and F576-2 must score it as it stood on each date.

---

## 13. Caveats

- Holdout respected: no outcome dated December 27, 2026 or later was read.
- No SQLite database (including `odds_hist.db`) and no protected file was opened. `data/prewarm_pool/` was not read.
- No RFQs, no orders, no production code edits, no daemon restarts, no git commit or push.
- `python3` refused; all computation was inline jq. The v2 prototype and tests are unexecuted.
- Stakes in every schema are $0.00. This brief recommends no live stake.

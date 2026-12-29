# CLA-541 — Cross-Sport Transfer: Umpire Called-Strike Tendency (official "zone composition")

**Worker:** Claude Architect, Worker 8 · **Run:** 2026-12-28, 01:27–01:55 PT · **Mode:** research only (no bets, no RFQs, no production edits, no commits)
**Catalog row:** `research/discovery/niche_micro_stats_catalog.md:102` (MLB-06, "Prior umpire called-strike rate on borderline pitches. Apply only after the assignment is public.")
**Scripts and extracts:** `research/claude_architect/reports/CLA-541_scripts/` (README has every jq body and golden values)
**Personas:** Devon built the transfer index; Maya's audit is in §10; Sora's note is in §11.

---

## 0. Verdict

**0 promotions. No gate, veto, selector, rung chooser or stake rule.** This is the 16th officials brief (7 on MLB-06, 9 on referee whistles), and the first to test the part of the umpire idea that earlier whistle briefs skipped. Those briefs measured how *often* officials blow the whistle. MLB-06 is about *which way* an official rules on a borderline call once the decision is in front of them. I call that **composition**: the share of decisions that go the scoring-relevant way after whistle volume is removed. I built leak-free, as-of crew composition indices for NBA, NCAAB and NHL. For NFL I could only measure a referee split-half. NCAAF has no officials on disk, and MLB is the native case with seven earlier nulls.

| Sport | Analog of "called strike on a borderline take" | Persists? (as-of index vs next game) | Reaches the scoring line? | Reaches legs? |
|---|---|---|---|---|
| MLB (native) | Called strikes above expected on takes | Yes, weakly (CLA-095/170/260) | Walks yes (z 4.1); strikeouts z 1.7, 0.00 in 2026 | **No.** 7 nulls; −0.27 ± 0.68 pp/SD on 15,638 Kalshi K sides |
| NBA | FTA per foul beyond the league ratio (shooting-foul/and-one boundary) | **Barely:** r 0.049 (z 2.6, n 2,825; seasons −0.03 to 0.10) | **No:** as-of index vs points r 0.015; vs close r −0.07 (n 284) | **No:** points 85c+ +0.6 ± 0.9 pp/SD (1,075 legs); WF ΔBrier −0.00013 |
| NCAAB | FTA per foul beyond the league ratio | **Yes:** r 0.17–0.19 (z 5–6, n 720–1,233) | Against league mean r 0.12. **Against DraftKings close r 0.005–0.026 (priced)** | Not testable: no NCAAB on live tickets, no pregame officials on disk |
| NHL | Non-power-play penalty minutes per PP chance (coincidentals, majors, misconducts) | **No:** r 0.015 (n 3,598; seasons −0.005 to 0.035) | No: goals r −0.01; Over 9.5 by tercile 7.5 / 7.7 / 6.0 % | No (also no NHL Protected series) |
| NFL | Penalty first downs ÷ accepted penalties (drive-extending share) | **No:** referee split-half r −0.36 (15 referees with ≥4 games) | Realised only: +1.7 points per penalty first down (z 2.0, n 80) | Data-blocked: no multi-season penalty-type file |
| NCAAF | Same as NFL | Not testable: 0 of 314 summaries list officials | n/a | n/a |

The pattern from earlier cross-sport briefs holds again. A trait owned by the *context* (the official) rather than the *player on the leg* barely persists where volume is noisy (NBA, NHL, NFL). Where it does persist (NCAAB), the closing line already prices it. Realised composition matters a lot: NBA r 0.27–0.36 and NCAAB r 0.28 against points. The predictable part is about 1/20th of that. The mechanism bound on an NBA star points floor is **≈ 0.1–0.15 pp per crew SD**, far below what 23 days of legs can resolve.

**What to wire:** a log-only shadow tag (`cla541.crew_zone_comp.*`, §8) and a post-mortem `miss_cause = ft_composition_shortfall` field. Nothing reaches a ticket. The family should not be re-queued before the forward checkpoint in §9.

---

## 1. The idea and why composition, not volume

An MLB plate umpire does not choose how many pitches are taken; the batter does. What the umpire controls is the **conversion** of a borderline take into a strike or a ball. Close to the edge that is roughly a coin flip, and an umpire whose zone runs 1–2 called strikes per game larger than league shifts strikeouts by about +0.21 and walks by about −0.20 for each ball turned into a strike (CLA-095 count-leverage constants, matching the framing literature).

Every earlier cross-sport whistle brief (CLA-148, 156, 238, 246, 341, 427, 518, 519, 527, 530) transferred the **volume** half: fouls per game and penalties per game. Volume has a known ceiling. NBA split-half whistle reliability is about 0, and the crew explains 1.8% of game whistle variance (CLA-527). This brief transfers the **composition** half, which is the actual MLB-06 mechanism:

- **NBA / NCAAB.** Of the contact the officials do whistle, how much becomes free throws (shooting fouls, and-ones, flagrants), net of the league FTA-per-foul ratio. A "big-zone" crew in this sense calls the same contact as a shooting foul instead of a common foul or no-call. It is the closest analog to a called strike on a borderline take.
- **NHL.** Of the infractions called, how many become non-power-play outcomes (offsetting minors, fighting majors, misconducts). It is the referee's "even-up" or "let them settle it" boundary. A crew that converts infractions into 4-on-4 or offsetting penalties removes power-play goals from the game.
- **NFL / NCAAF.** Of the accepted flags, how many extend drives with an automatic first down (DPI, defensive holding, roughing) rather than pre-snap yardage. This is the drive-extension boundary.

**CLA-536's owner split predicts the sign.** The half of a "dominance" trait owned by the player on the leg keeps its sign out of sample (MLB swinging strikes, NFL QB sacks). The half owned by the opponent or the context flips or vanishes (MLB called strikes, NFL defence sacks). Officials are pure context, so the prior is that composition does not reach legs. This brief tests that prior directly in four sports.

---

## 2. Prior evidence carried forward (not re-derived)

| Brief | Sport | Result carried forward |
|---|---|---|
| CLA-095 | MLB | +0.21 K / −0.20 BB per ball turned into a strike. Shrinkage ≈ 9 plate games. One-SD umpire ≈ 0.15 pp on a K 2+ floor |
| CLA-170 | MLB | Executed outcome walk-forward, 6,878 games 2024–26: walk slope z 4.1 survives correction; strikeout z 1.7 and 0.00 in 2026. YES 2+ top − bottom third +0.90 (SE 0.59). Real floors within 0.4 pp of the mid in every third |
| CLA-199 | MLB | BUM grade ≈ CALL (r 0.98). Net called strikes = CALL + 2·(SELL + RB). Reject |
| CLA-216 | MLB | Umpire veto on tail totals 0 of 16 pass. Runs slope 0.05–0.08 per SD. FBQ-801 index uncentred |
| CLA-260 | MLB | 16,868 real 2026 Kalshi K sides: −0.27 ± 0.68 pp/SD. Brier mid 0.239898 vs mid + umpire 0.239917. ≈ 36 seasons to see the true slope at z 2.5 |
| CLA-355 / 449 | MLB | Floors 90c+ +0.87 pp/SD (t 1.6). Month-ahead shift worse on all 5 classes. Ticket simulator: vetoes −25 tickets on the test half |
| CLA-148 / 238 | NBA | Volume crew index → 90c+ legs Brier 0.06535 (mid) vs 0.06544 (crew). Pooled +0.84 pp/z, not promotable |
| CLA-156 / 246 / 341 | NHL | One crew SD = +0.46 PP chances per 60, +0.008 goals. A perfect whistle forecast is worth ≤ 0.4 pp on NO Over 9.5 |
| CLA-427 | NBA/NHL | 3.6% of placed-leg misses are whistle-consistent |
| CLA-518 / 527 | all | Whistle family dead for legs pre-bet. NCAAB halftime whistle +0.82 pts/SD is in-game only |
| CLA-536 | MLB/NFL/NHL | Owner-side half keeps its sign; context half flips |

---

## 3. Data, method and leak controls

### 3.1 Sources (all jq-readable extracts; no SQLite opened)

| Sport | Games | Window | Officials | Scoring line |
|---|---|---|---|---|
| NBA | 4,006 (3,662 hist + 344 current) | 2023-10-24 → 2026-12-25 | ESPN `gameInfo.officials` (via CLA-148) | ESPN pickcenter close (2026-27 only, via CLA-527 `nba_half`) |
| NCAAB | 2,757 | 2026-11-01 → 2026-12-24 | ESPN summaries (2,699 populated) | DraftKings close (CLA-044 table) |
| NHL | 4,535 | 2023-10-10 → 2026-12-22 | NHL right-rail + pregame context (CLA-246) | Goals (CLA-148 `nhl_g`, to 2026-11-28) |
| NFL | 80 (with close) / 81 | 2026-10-23 → 2026-12-26 | ESPN grading files, crew chief | ESPN close (CLA-527 `h_nfl`) |
| NBA legs | 10,685 of 13,215 | 2026-12-03 → 2026-12-25 | joined by ESPN game id | Kalshi side bid/ask (mid) |
| Dabble NBA legs | 262 | 2026-11-28 → 2026-12-11 | joined by ESPN event id | slip model `p` |

The Dec 27+ holdout stays sealed. Every game file stops at or before 2026-12-26, and NFL rows are filtered `d < 2026-12-27`.

### 3.2 Feature definitions (exact)

For game *g* on date *d* in season *s*:

- **Volume residual** `v_g = VOL_g − mean(VOL)` over the league reference set.
- **Composition residual** `c_g = OUT_g − R · VOL_g`, with `R = Σ OUT / Σ VOL` over the reference set.
  - NBA: `VOL = PF × 48/min`, `OUT = FTA × 48/min`.
  - NCAAB: `VOL = PF`, `OUT = FTA` (raw).
  - NHL: `VOL = PPO × 60/min`, `OUT = PIM × 60/min`.
- **League reference set.** Games of season *s* with date < *d*, once there are ≥ 100. Before that, all of season *s − 1*. Nothing from date *d* or later enters `R`.
- **Official state.** For official *o*: `n_o`, `S_c,o = Σ c`, `S_v,o = Σ v` over that official's games strictly before *d* (carried across seasons, no decay).
- **Shrunk official index** `ι_c,o = S_c,o / (n_o + 20)`; same for `ι_v,o`.
- **Crew index** `IC_g = mean_o∈crew ι_c,o`, `IV_g = mean_o∈crew ι_v,o`; `nmin_g = min_o n_o`.
- **Rated game:** `nmin ≥ 30` (NBA, NHL); `nmin ≥ 5` or `≥ 10` (NCAAB, one season only).
- **Centred z for legs:** `zc_g = (IC_g − m) / sd`, where (m, sd) come from 2026-27 rated games with date < *d* if there are ≥ 30, else from 2025-26 rated games. This is the CLA-238 centring rule; the seasonal offset is real (2025-26 mean IC = +0.294, not 0).
- **Signed leg exposure:** `x = sgn · zc`, with `sgn = +1` for YES/over/"more" and −1 for NO/"less". The hypothesis is that a high-composition crew helps overs.

### 3.3 Tests

1. **Persistence:** corr(IC_g, c_g) on rated games, pooled and by season. Comparator: corr(IV_g, v_g).
2. **Scoring link:** corr(IC_g, points − league mean) and corr(IC_g, points − close). Comparator: realised corr(c_g, points − close), which is the ceiling if the index were perfect.
3. **Leg slope:** OLS of `hit − mid` on `x`, date-clustered sandwich SE, by class.
4. **Walk-forward:** one-parameter offset logit `logit p = logit(mid) + b·x`. Fit on Dec 3–14 legs, score Dec 15–25 Brier against the mid alone. Composition and volume terms are fitted separately.
5. **Placebo:** cyclic shift of game-level `zc` across sorted game ids, k = 1..40 (step 1, per the CLA-148 trap).
6. **Dabble:** NBA Dabble slip legs joined on event id; slope of `hit − p` on `x`.

---

## 4. Results by sport

### 4.1 NBA (FTA-per-foul composition)

**Persistence (rated games, nmin ≥ 30)**

| Season | n | SD of c (FTA/48) | r(IC, c) | r(IV, v) | r(IC, IV) | r(IC, pts − lg) |
|---|---|---|---|---|---|---|
| 2023-24 | 308 | 5.72 | −0.028 | 0.085 | 0.282 | −0.092 |
| 2024-25 | 1,112 | 6.06 | 0.095 | 0.121 | 0.044 | 0.051 |
| 2025-26 | 1,121 | 6.68 | 0.034 | 0.058 | 0.051 | 0.035 |
| 2026-27 (to Dec 25) | 284 | 7.26 | 0.049 | 0.072 | −0.144 | −0.051 |
| **Pooled** | **2,825** | — | **0.049 (z 2.62)** | **0.086 (z 4.57)** | — | **0.015 (z 0.78)** |

- Crew composition SD is 0.337 index units and the slope of c on IC is 0.94. One crew SD therefore predicts **+0.32 FTA per 48 for the whole game**, about **+0.25 points total** at 0.80 points per extra FTA.
- **Realised** composition is a strong driver of the total: corr(c, points − league) is 0.266 (z 14.1, n 2,825), and corr(c, points − close) is 0.355 in 2026-27 (z 6.0, n 284; 0.85 points per FTA).
- The **as-of** index carries almost none of it: r 0.015 pooled against points, and **−0.070 against the close** (z −1.18, n 284, wrong sign). Volume does a bit better against the close (r 0.129, z 2.17, n 284), but CLA-148/238 already showed it is null on legs.

**Real Kalshi legs (Dec 3–25, nmin ≥ 30)**

| Class | n | mean hit − mid (pp) | slope (pp per crew SD) | SE | z |
|---|---|---|---|---|---|
| All points | 2,334 | +0.3 | +0.8 | 1.1 | 0.73 |
| Points 85c+ | 1,075 | +0.1 | +0.6 | 0.9 | 0.60 |
| Points YES 85c+ (`*PROT` floors and other YES) | 265 | +0.6 | **+2.6** | 1.3 | 2.02 |
| Points NO 85c+ | 810 | 0.0 | −0.1 | 1.1 | −0.05 |
| Rebounds + assists 85c+ (placebo) | 2,224 | +0.1 | −0.6 | 0.5 | −1.18 |
| Threes 85c+ | 1,143 | +1.4 | −1.1 | 0.9 | −1.28 |
| All 85c+ | 4,442 | +0.4 | −0.4 | 0.5 | −0.79 |

The YES points cell is the only one with |z| ≥ 2, and it does not survive:
- **Placebo:** 40 cyclic shifts give a slope SD of 2.43 pp/SD, and 11 of 40 are at least as large in absolute value. The date-clustered SE of 1.3 understates the noise because legs in the same game share one z.
- **Walk-forward:** a fit on Dec 3–14 makes Dec 15–25 worse (below).
- **Mechanism:** the observed slope is about 17× the bound in §5.
- **Multiplicity:** it is 1 of about 65 looks (§9).

**Walk-forward Brier (train Dec 3–14, test Dec 15–25)**

| Class | n train / test | b (composition) | Brier mid | Brier mid + comp | Brier mid + volume | Test hit % | Test mid % |
|---|---|---|---|---|---|---|---|
| Points 85c+ | 580 / 495 | 0.067 | 0.09155 | 0.09142 | 0.09215 | 89.3 | 89.1 |
| Points YES 85c+ | 136 / 129 | 0.316 | 0.10928 | **0.10968 (worse)** | 0.13025 | 87.6 | 87.1 |
| All 85c+ | 2,424 / 2,018 | −0.030 | 0.07605 | 0.07604 | 0.07618 | 91.3 | 89.8 |
| All 90c+ | 1,423 / 1,269 | 0.027 | 0.05928 | 0.05930 | 0.05964 | 93.3 | 92.1 |

- **Calibration:** the mid is calibrated to within 0.5 pp on points 85c+ in the test half. The all-85c+ and 90c+ classes ran 1.2–1.5 pp above the mid in Dec 15–25, which matches the "mid is the leg probability, slight under-pricing of safe legs" result in CLA-103/274.
- **Result:** the best composition gain is −0.00013 Brier on 495 legs. I computed no SE for it. It is the same size as the 0.0001–0.0005 gaps that the CLA-148/156/238 crew terms showed before they were rejected. The fitted b on the YES subset makes the test half worse. The volume term is worse in all four classes.

**Dabble NBA legs (Nov 28 – Dec 11, 262 legs):** slope +4.2 ± 3.1 pp/SD against the slip model `p` (z 1.35). Points-only n is 20, so no read. The z there is centred on 2025-26, not as-of, which is a documented weakness. Null.

### 4.2 NCAAB (FTA-per-foul composition; one season)

| Rated set | n | r(IC, c) | r(IV, v) | r(IC, pts − league) | r(IC, pts − DK close) | Realised r(c, pts − close) |
|---|---|---|---|---|---|---|
| nmin ≥ 5 | 1,233 | **0.173 (z 6.06)** | 0.272 (z 9.55) | 0.119 (z 4.19) | **0.026 (z 0.89, n 1,154)** | 0.281 (z 9.5) |
| nmin ≥ 10 | 720 | **0.187 (z 5.01)** | 0.232 (z 6.21) | 0.108 (z 2.89) | **0.005 (z 0.13, n 688)** | 0.277 (z 7.3) |

- This is the only sport where composition really persists. One crew SD (0.66–0.70 index units × slope 1.65) predicts **+1.1 FTA** per game, about **+0.8 points**.
- It predicts points against the league mean (r 0.12) but not against the DraftKings close (r 0.005–0.026). Either the close already prices it, or it is confounded with conference and tier. NCAAB crews are assigned within conferences, so crew composition partly tags the conference whistle style, and books price that.
- The bonus rule (1-and-1 at seven team fouls, two shots at ten) makes FTA convex in PF. The linear ratio residual therefore leaks some volume into composition, which is why r(IC, IV) is not near 0 here.
- **Live relevance is nil.** NCAAB is excluded from live tickets by standing order, and no pregame NCAAB officials exist on disk (CLA-238: `officials_status: not_covered_ncaab`).

### 4.3 NHL (non-PP penalty minutes per PP chance)

| Test | n | Value |
|---|---|---|
| r(IC, c), pooled | 3,598 | 0.015 (z 0.89) |
| r(IC, c) by season 2023 / 24 / 25 / 26 | 669 / 1,228 / 1,226 / 475 | −0.004 / 0.035 / 0.019 / −0.005 |
| r(IV, v), volume comparator | 3,598 | 0.098 (z 5.89) |
| r(IC, goals − league) | 3,525 | −0.010 |
| Realised r(c, goals − league) | 3,525 | 0.038 |

| Composition tercile | n | Over 9.5 % | Over 6.5 % | Under 4.5 % |
|---|---|---|---|---|
| Low (fewer non-PP minutes) | 1,175 | 7.5 | 45.8 | 21.5 |
| Mid | 1,175 | 7.7 | 44.3 | 22.1 |
| High | 1,175 | 6.0 | 44.3 | 21.5 |

- Composition does not persist (SD of c is 11.7 PIM per 60, dominated by fights and misconduct clusters that are player-driven), and even the realised value barely touches goals (r 0.038).
- The Over 9.5 spread across terciles (1.7 pp, SE ≈ 1.1) points the "fewer goals with more non-PP minutes" way, but it is not significant, and the tail cells have only 70–90 events.
- This is the 10th NHL whistle look. The CLA-341 bound (≤ 0.4 pp on NO Over 9.5 even with a perfect whistle forecast) applies again.

### 4.4 NFL (penalty first-down share)

| Test | n | Value |
|---|---|---|
| Mean penalty first downs ÷ accepted penalties | 80 games | 0.27 |
| Referee split-half of share (odd vs even games) | 15 referees with ≥ 4 games | **r −0.36** (z −1.40) |
| Referee split-half of penalty count | 15 | r 0.18 |
| Realised penalty first downs → total − close | 80 | +1.72 points each (r 0.23, z 2.04) |
| Realised penalties → total − close | 80 | +0.53 points each (r 0.15) |
| Referee identity → total − close, 1999–2026 (CLA-148) | ≈ 7,300 | r −0.02 |

Drive-extending flags matter in the game they happen in, but there is no sign that a crew chief carries a share from game to game. A real test needs a multi-season penalty-type file. nflverse play-by-play has `penalty_type` and `first_down_penalty`, but the 2026 `play_by_play_*.csv.gz` is unreadable in this runner, and FTN/PFR sit outside the allowed directory.

### 4.5 NCAAF

No officials appear in any of the 314 ESPN summaries on disk (CLA-148). Team-level committed penalties persist at r 0.20 (CLA-518; +1 SD ≈ 5 yards), which is a team trait, not an official one. **Data-blocked**, with an expected effect at or below NFL's: zero on legs.

### 4.6 MLB (native)

Nothing new was run. Seven executed nulls (§2) already settle the pre-bet case for 2026: −0.27 ± 0.68 pp/SD on 15,638 real Kalshi strikeout sides, and Brier gets worse with the umpire term. The composition framing adds one point. MLB is the only sport where the official's composition is the *entire* decision (takes are fixed by the batter), and even there the predictable umpire spread is 0.04–0.08 strikeouts per starter per SD. Every other sport mixes composition with player-driven volume, so its analog can only be weaker. The cross-sport results above match that ordering: NCAAB, where the officials' crew share of the whistle is largest (R² 0.10, CLA-527), is the only sport where composition persists.

---

## 5. Mechanism bounds (why legs cannot show it)

| Sport / leg | Predictable shift per crew SD | Leg probability effect per SD | Legs needed for z 2.5 at 85–90c |
|---|---|---|---|
| NBA star points floor (35% of team FTA) | +0.32 FTA per game → +0.056 FTA → +0.045 points for the player | **≈ 0.15 pp** (normal density at the 85% rung, SD 7 points) | ≈ 350,000 |
| NBA role player points floor (15% of team FTA) | +0.02 points | ≈ 0.07 pp | ≈ 1.6 million |
| NBA game total tail (NO Over close + 20, total SD ≈ 18) | +0.25 points | ≈ 0.3 pp | ≈ 80,000 games |
| NCAAB game total tail | +0.8 points (before close pricing) | ≈ 0.5 pp; ≈ 0 against the close | not identified |
| NHL NO Over 9.5 | ≈ 0 goals | ≤ 0.1 pp (CLA-341 perfect-forecast bound 0.4 pp) | not identified |
| MLB K 2+ floor | 0.04–0.08 K | 0.15–0.5 pp (CLA-170) | ≈ 35 seasons |

The observed YES-points slope of +2.6 pp/SD is about 17× the star bound. A real effect that size would need the crew to move a star's free throws by about 1.0 per game, against a measured 0.06. (Legs needed: n such that 2.5 · √(p(1 − p)/n) equals the effect, with p = 0.85–0.87.)

---

## 6. Impact on each leg family (brief priority list)

| Family | Effect of the composition tag | Action |
|---|---|---|
| **Protected star floors (`*PROT` YES points)** | ≤ 0.15 pp per SD by mechanism. Observed +2.6 ± 2.4 (placebo SD) fails walk-forward | Log only. Never a veto. CLA-276/296's `*PROT` < 96c cut remains the only floor rule that rescues tickets |
| **Right-tail breakouts (YES ceilings)** | A high-composition crew should slightly raise the star scoring tail. Bound ≈ 0.2 pp at 20–40c | No signal tested on quotes (too few right-tail legs with rated crews). Log only |
| **Independent extreme tail-total boosters** (NHL NO Over 9.5, NBA/MLB tail totals) | NHL composition does not persist. NBA as-of index vs close has the wrong sign (r −0.07). MLB umpire veto 0 of 16 (CLA-216) | No booster veto. The BP-88 NHL referee veto is already shown null (CLA-246/341); do not add a composition branch |
| **Dabble 16-leg accuracy** | 262 NBA Dabble legs: +4.2 ± 3.1 pp/SD (z 1.35) | No slip-building rule. A 16-leg slip at 0.15 pp per leg gains < 0.05 pp of slip hit rate |
| **Combo multiplier efficiency** | None: the tag carries no price information beyond the mid. Using it as a selector swaps in lower-mid legs (CLA-449 ticket simulator: −25 tickets on test) | Rank by mid only |
| **Pre-bet audit** | The crew is known only about 8:30–10:35 AM PT (NHL) or that morning (NBA); MLB posting time is unverified | Print the tag in the audit line; no BLOCK code |
| **Post-mortem** | Realised composition explains a large part of totals (NBA r 0.27–0.36) | **Wire** `miss_cause = ft_composition_shortfall` when a points-floor miss coincides with game c ≤ −1 SD and the player's FTA fell ≥ 2 below his as-of mean. This is descriptive, never used to pick legs |

Standing orders are untouched: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble exactly 16 legs, switch player rather than drop to a tighter rung when the safer rung is capped, and no NCAAB on live tickets.

---

## 7. Specification (shadow-only implementation)

### 7.1 Feature table

| Field | Type | Definition |
|---|---|---|
| `ic` | float | Crew mean of official composition indices, shrink K = 20, strictly prior dates |
| `iv` | float | Same for volume |
| `zc`, `zv` | float | As-of centred z (current-season rated games with earlier date, ≥ 30; else prior season) |
| `nmin` | int | Fewest earlier games among crew officials |
| `tier` | enum | `HI` if zc ≥ +1.0, `LO` if zc ≤ −1.0, `MID` otherwise; `UNRATED` if nmin < 30 (NBA/NHL) or < 10 (NCAAB); `MISSING` if crew not posted |
| `crew_src` | enum | `pregame_context` (from `research/context/<date>.json`), `postgame_espn` (research only, never live) |
| `crew_fetched_at` | ISO time | Pregame snapshot time; must be < leg `prebet_ts` |
| `leg_shift_pp` | float | Display only: `sgn · zc · β_sport` with β = 0.15 (NBA star), 0.07 (NBA other), 0 (NHL), 0.3 (MLB K, from CLA-170) |

### 7.2 Pseudocode (as-of rater)

```
state.off[o] = {n:0, sc:0, sv:0}; state.lg[season] = {n, vol, out, pts}
for day in sorted(dates):
    lg = state.lg[s] if state.lg[s].n >= 100 else state.lg[s-1]          # strictly earlier games only
    for g in games(day):
        R  = lg.out / lg.vol
        c  = OUT(g) - R*VOL(g);  v = VOL(g) - lg.vol/lg.n
        ic = mean(state.off[o].sc / (state.off[o].n + 20) for o in crew(g))
        iv = mean(state.off[o].sv / (state.off[o].n + 20) for o in crew(g))
        emit(g, ic, iv, nmin = min(state.off[o].n))
    for g in games(day): update state.off[o] += (1, c, v) for o in crew(g); state.lg[s] += g   # after the whole day
```

### 7.3 Prototype Python (unexecuted; the jq programs in `CLA-541_scripts/README.md` are the reference)

```python
"""cla541_crew_zone_comp.py — shadow-only crew composition tag. Never imported by live code."""
from collections import defaultdict
from statistics import mean, pstdev

K = 20
MIN_LEAGUE = 100

def rate_games(games, vol_key, out_key, per=None):
    """games: dicts with gid, d (YYYY-MM-DD), s (season int), refs (list), mins, vol_key, out_key, pts.
    Returns rows with c, v, ic, iv, nmin computed from strictly earlier dates only."""
    off = defaultdict(lambda: [0, 0.0, 0.0])           # n, sum_c, sum_v
    lg = defaultdict(lambda: [0, 0.0, 0.0])            # n, vol, out
    out_rows = []
    by_day = defaultdict(list)
    for g in games:
        if len(g.get("refs") or []) > 1:
            by_day[g["d"]].append(g)
    for d in sorted(by_day):
        day = by_day[d]
        s = day[0]["s"]
        cur, prv = lg[s], lg.get(s - 1)
        ref = cur if cur[0] >= MIN_LEAGUE else (prv if prv and prv[0] > 0 else (cur if cur[0] > 0 else None))
        rows = []
        for g in day:
            scale = (per / g["mins"]) if per else 1.0
            vol, out = g[vol_key] * scale, g[out_key] * scale
            c = v = None
            if ref:
                c = out - vol * ref[2] / ref[1]
                v = vol - ref[1] / ref[0]
            st = [off[o] for o in g["refs"]]
            rows.append(dict(gid=g["gid"], d=d, s=s, refs=g["refs"], vol=vol, out=out, c=c, v=v,
                             ic=mean(x[1] / (x[0] + K) for x in st),
                             iv=mean(x[2] / (x[0] + K) for x in st),
                             nmin=min(x[0] for x in st)))
        for r in rows:                                   # update after the whole day
            if r["c"] is not None:
                for o in r["refs"]:
                    off[o][0] += 1; off[o][1] += r["c"]; off[o][2] += r["v"]
            lg[s][0] += 1; lg[s][1] += r["vol"]; lg[s][2] += r["out"]
        out_rows.extend(rows)
    return out_rows

def centre(rows, season, d, min_rated=30, nmin_floor=30):
    cur = [r["ic"] for r in rows if r["s"] == season and r["d"] < d and r["nmin"] >= nmin_floor]
    if len(cur) < min_rated:
        cur = [r["ic"] for r in rows if r["s"] == season - 1 and r["nmin"] >= nmin_floor]
    return mean(cur), pstdev(cur)

def tier(zc, nmin, nmin_floor=30):
    if nmin is None:
        return "MISSING"
    if nmin < nmin_floor:
        return "UNRATED"
    return "HI" if zc >= 1.0 else ("LO" if zc <= -1.0 else "MID")
```

### 7.4 Shadow-output schemas

`cla541.crew_zone_comp.game.v1` (one row per game per slate, written to `research/shadow/cla541/games_<date>.jsonl`):
```
{schema, sport, gid, slate_date, crew:[ids], crew_src, crew_fetched_at, ic, iv, zc, zv, nmin, tier,
 league_ratio_R, centre_m, centre_sd, centre_src: "current"|"prior", built_at}
```

`cla541.crew_zone_comp.leg.v1` (one row per candidate leg; `legs541_nba.jsonl` is the historical form):
```
{schema, gid, d, mk, side, thr, player, ask, bid, mid, hit|null, zc, zv, nmin, sgn, tier,
 leg_shift_pp, action: "LOG_ONLY", prebet_ts}
```

Post-mortem field (graded legs only): `miss_cause ∈ {ft_composition_shortfall, none}`, plus `c_game_z`, `player_fta_minus_asof`.

**Hard rules for any implementer:** the tag never changes `p`, rank, eligibility, stake or rung. Pregame crews come only from `research/context/<date>.json` with `fetched_at` < bet time. Post-game ESPN crews are research-only. NCAAB rows are always `MISSING` live, and NCAAB stays off live tickets.

---

## 8. Promotion criteria and retirement

All gates must pass, on forward data only (2027 calendar games; the Dec 27, 2026+ holdout stays sealed):

1. **Mechanism gate:** forward persistence r(IC, c) ≥ 0.10 in NBA over ≥ 600 rated games. Currently 0.049.
2. **Price gate:** forward slope of (points − close) on IC with z ≥ 2.0, with correct sign, ≥ 300 games. Currently z −1.18.
3. **Leg gate:** forward walk-forward ΔBrier < 0 on ≥ 2,000 NBA 85c+ points legs, with a **forward t ≥ 3.0** on the per-leg Brier difference, a placebo rank in the top 5% of 40 cyclic shifts, and correct sign in ≥ 3 of 4 calendar months.
4. **Ticket gate:** in a top-k-by-mid ticket simulator (CLA-449 design: one leg per game, refill after a veto), the tag must lift ticket hit rate on the forward half. A leg-level gain that does not transfer to tickets fails.
5. **Blaine sign-off** before any live use. Paper test on single contracts first.

**Retirement:** if on **2027-04-15** (end of the 2026-27 NBA regular season) gate 1 is below 0.06 or gate 2 has the wrong sign, retire the NBA tag and stop writing shadow rows. MLB-06 keeps the existing 2027-11-15 checkpoint (CLA-216). NHL is retired now: composition r 0.015 over four seasons.

**Power note:** at the mechanism size (0.15 pp/SD), gate 3 has under 5% power on any plausible 2027 sample. These gates are designed to confirm retirement, not to find a promotion. That is the honest reading.

---

## 9. Multiple-testing ledger (this brief)

| Block | Looks | Smallest p (unadjusted) | Survives Bonferroni over 65? |
|---|---|---|---|
| NBA persistence (4 seasons + pooled, composition and volume, cross terms) | 15 | volume z 4.57; composition z 2.62 | volume yes (known from CLA-148); composition no (needs z ≥ 3.4) |
| NBA scoring link (league and close, IC/IV, realised) | 8 | realised only (not a prediction) | — |
| NBA leg slopes | 7 | YES points 85c+ z 2.02 | No; placebo rank 30th percentile |
| NBA walk-forward (4 classes × 2 terms) | 8 | none better than −0.00013 | No |
| NBA placebo | 1 | — | — |
| Dabble | 2 | z 1.35 | No |
| NCAAB (2 thresholds × 6) | 12 | persistence z 6.06; vs close z 0.89 | Persistence yes; price link no |
| NHL (pooled + 4 seasons + volume + 2 goal links + 3 tail cells) | 11 | volume z 5.89; composition z 0.89 | composition no |
| NFL (split-half × 2, realised × 2) | 4 | realised z 2.04 | No |
| **Total** | **≈ 68** | | **0 promotable** |

Record these 68 tested versions in the multiple-testing ledger under the existing officials/whistle family. I did not edit the ledger file; this brief writes only its report and scripts.

---

## 10. Maya (red-team audit)

1. **Look-ahead in the league ratio?** No. `R` uses strictly earlier dates of the season (≥ 100 games) or the prior season. Official sums update after the whole day. *Residual risk:* NHL league goal sums treat missing goals as 0. This affects only rows after Nov 28, 2026, whose own `p` is null, so correlations are unaffected.
2. **Seasonal offset trap (CLA-238).** Handled by as-of centring for legs. The 2025-26 mean IC is +0.294, so an uncentred threshold would have tagged most of 2026 HI.
3. **Volume leakage into composition.** NBA r(IC, IV) is −0.14 to 0.28 by season, which is acceptable. NCAAB's bonus convexity leaks volume into c, so NCAAB persistence partly re-measures whistle volume. That is another reason the close prices it.
4. **Same-game clustering.** Date-clustered SE understates noise for game-level z. The placebo SD (2.43) is the honest yardstick, and it kills the YES-points cell.
5. **Mid definition.** `mid = (ask + bid)/2` on side prices. CLA-341 warned that some pools book NO rows at the YES quote; `nba_legs_crew.jsonl` carries side bid/ask (NO Jrue Holiday 25: ask 0.94, bid 0.92), so it is not affected.
6. **Crew availability.** The leg test uses post-game ESPN crews as if known pre-bet. CLA-148 found pregame NBA crews equal ESPN crews in 59 of 60 games, so the bias is negligible, but the live path must use `research/context/` snapshots.
7. **Dabble centring.** Uses the 2025-26 centre, not as-of. It is a weakness, but irrelevant to a null.
8. **Garden of forking paths.** K = 20, nmin ≥ 30 and the ±1 SD tiers were set before looking at legs and copied from CLA-156/238 conventions. They were not tuned. No re-tuning is recommended: CLA-156 found correlation flat across K 25–200.

**Maya's verdict:** no defect changes the conclusion. The one tempting cell (YES points +2.6) is a placebo-level draw, fails walk-forward, and is 17× the mechanism.

---

## 11. Sora (open-exploration note)

- **Composition beats volume only where officials own the decision.** Ordering by how much the official controls the outcome (MLB takes > NCAAB > NBA > NHL > NFL) matches the ordering of persistence I measured (NCAAB 0.18 > NBA 0.05 > NHL 0.015 > NFL negative). In every sport, persistence lands in the price before it lands in legs.
- **Testable hypothesis for Maya (log only, needs an in-game tape):** the *realised* first-half composition residual in NCAAB (shooting-foul share) may carry into second-half points beyond whistle volume. CLA-527 found +0.82 points per SD for volume. Composition is r 0.28 with the full-game total, so a halftime split could add to it. This only matters if a live NCAAB Kalshi tape exists, NCAAB is cleared for live use and Blaine approves in-game placement, so it is parked.
- **Dead end recorded:** NHL "even-up" composition (non-PP minutes per PP chance) is driven by fights and misconducts, not referees.

---

## 12. Limitations

- One NBA leg window (Dec 3–25, 23 days). Forward 2027 is the only new information that can change this.
- NFL composition rests on 80 games and 15 referees. A multi-season penalty-type file would turn §4.4 into a real test; the expected result is null (CLA-148 referee identity r −0.02 over 27 seasons).
- MLB was not re-run. The pitch-level, single-feature umpire run owed since CLA-170 still needs the zstd takes parquet plus plate-umpire ids. No new 2026 data would change the 7-null verdict.
- No Python was executed. Every number comes from the inline jq in `CLA-541_scripts/README.md`, and the Python in §7.3 is an unexecuted port.

---

## 13. Reproduction

Run P1–P10 from `research/claude_architect/reports/CLA-541_scripts/README.md` in order. Golden values are listed at the end of that README: NBA pooled composition r 0.049 (n 2,825), NCAAB r 0.173 (n 1,233), NHL r 0.015 (n 3,598), NBA points 85c+ slope +0.6 ± 0.9, walk-forward 0.09155 → 0.09142, placebo SD 2.43.

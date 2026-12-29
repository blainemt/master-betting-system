# CLA-516: Cross-Sport Transfer of "Exact self-created share of all shot attempts" (catalog NBA-08)

Written 2026-12-28 by Claude Architect (Worker 4). Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database, `-wal`/`-shm` file or parquet file was opened. Results for games on or after 2026-12-27 stay sealed.

Programs, extracts and golden values are in `research/claude_architect/reports/CLA-516_scripts/README.md`.

- **[M]** marks a number measured in this session with an inline `jq` program; the README holds each body as run.
- **[C]** marks a number cited from an earlier brief.
- `python3` needed approval in this runner and was not used. The Python in §7 and in `CLA-516_scripts/cla516_selfgen_shadow.py` is an **unexecuted** port.

---

## 0. Verdict

1. **The NBA idea does not transfer as one rule with one sign.**
   - In every sport, "self-created share" (or its closest analog) is a stable role trait, with split-half r of 0.46 to 0.84 [M].
   - Wherever a real price or a walk-forward model exists, that role trait is already priced, with **one exception: NHL points NO ceilings**.
2. **NHL lead (shadow only).** The NHL analog is the non-derivative attempt share `nd`: the share of a skater's shot attempts that are **not** tips, deflections, bats or quick follow-ups of another player's shot.
   - On real Kalshi `KXNHLPTS` NO legs priced 85c to 99.5c (Dec 3 to 26; 1,265 legs, 312 players, 110 games) [M]:
     - Low-`nd` players (net-front and deflection shooters, tercile T1) hit **86.8% against a 90.2% mid** (−3.4 ± 1.9 pp, game-clustered).
     - High-`nd` players (T3) hit **92.6% against 90.8%** (+1.8 ± 1.3).
     - T3 − T1 is +5.2 pp, z ≈ 2.3.
   - The gap has the same sign in both date halves, at rungs 2+ and 3+, in both points-per-game bands, in both power-play-share strata, in both goal-share strata and in the 85–90c and 90–95c price bands.
   - On exact-join legs only it is −4.7 ± 2.2 vs +1.9 ± 1.4 (z ≈ 2.5).
   - The walk-forward offset is not significant: Brier 0.07883 vs 0.07907, Δ −0.00024 ± 0.00023, on only 5 test dates.
   - It fails Holm across this brief's roughly 140 looks (bar z ≈ 3.6).
   - **Registered as the log-only shadow flag `NHL_DERIV_NO_WATCH`.**
3. **NBA (four earlier briefs plus a mirror check here): still null.**
   - The twin adds nothing to floors, ceilings or breakouts once role and SD cushion are fixed [C: CLA-145/235/329/330/424].
   - The mirror check on NBA points NO legs points the *opposite* way to the NHL: high NBA self-creators' NO legs run −3.3 ± 2.6. That gap is all in Dec 3–14 (−6.4, then +0.5) and is the known rung-35 trap [M, C].
   - The only NBA creation lead still alive is CLA-330's star-creator assist floor (F3).
4. **NCAAB: stable but priced.**
   - The twin's split-half r is 0.84, and the free unassisted-make proxy's is 0.74 [M].
   - Totals: r(game share, total − close) = −0.026 on 1,553 games, while r(game share, close) = −0.275, so the market already prices team style [M].
   - Player floors: self-creators have a lower points CV (0.449 vs 0.507), but at a fixed SD distance the miss rates are identical (22.9 / 24.0 / 23.9% below mean − 1 SD) [M]. The SD cushion (CLA-329) already captures it.
   - NCAAB is excluded from live tickets in any case.
5. **NFL: stable but absorbed.**
   - The YAC share of receiving yards (the receiver's self-created yards) has split-half r 0.59 for WR, 0.55 for TE and 0.46 for RB, close to aDOT's reliability [M].
   - As a walk-forward offset on the CLA-081 receiving-yards ladder it makes the 2025–26 test Brier *worse* (0.19977 vs 0.19932) [M].
   - The only tercile cell that looked large flips sign between eras: the 75+ breakout cell for high-YAC receivers was +0.6 in 2022–23 and −1.3 ± 0.4 in 2024–26 [M].
6. **NCAAF and MLB: design only.** No jq-readable source carries the analog (no NCAAF YAC or scramble labels; no per-start K/outs table outside parquet). MLB has no slate until late March 2027.
7. **No live change is proposed.** The only deliverable that touches tickets is a log-only shadow flag plus a ticket lint line. It needs Blaine's sign-off and a forward t ≥ 3.0 before it could move a single leg.

---

## 1. What "transfer" means here

NBA-08 asks for the share of a player's field-goal attempts, misses included, that he created himself (no pass immediately before). CLA-145 rebuilt it from ESPN shot-type text.
- Plain "Jump Shot" makes are 97% assisted.
- Pull-ups and drives are about 52% unassisted.
- Cuts and alley-oops are about 0% unassisted.
- So each miss can be scored by its type's league unassisted rate [C].

The twin correlates 0.957 with the paid BBI creation grade and 0.97 with the free unassisted-make proxy. Four briefs found it adds nothing to leg probability beyond role, minutes and SD cushion [C].

The transferable idea has three layers. Each is tested in each sport:

| Layer | Basketball statement | Generic statement |
|---|---|---|
| L1 Trait | Self-creation share is stable | Is the "own-generated vs teammate-generated attempt" mix a persistent player trait? |
| L2 Dispersion | Self-creators' volume does not depend on a teammate, so floors should be steadier and ceilings fatter | Does the trait change the *shape* of the outcome distribution (floor misses, right tail) at a fixed mean? |
| L3 Price | The market prices points mean, not creation mix | Does the trait move hit rate relative to the Kalshi mid (or the best walk-forward model)? |

Following earlier briefs' lessons, the benchmark is the **mid**, not production models, which run 2–3 pp low on NHL points and SOG [C: CLA-511, CLA-507].

## 2. Data, splits and leakage controls

| Sport | Source (jq-readable) | Window | Outcome rows | Price rows |
|---|---|---|---|---|
| NHL | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 games) | Sep 29 to Dec 22 | 68,009 attempts; 19,661 skater-games [M] | 2,399 `KXNHLPTS` legs Dec 3–26 (CLA-511) [M]; 6,670 production SOG claims (CLA-507) [M] |
| NCAAB | `data/cbb/summaries/*.json` play text (2,757 games), filtered `< 2026-12-27T08:00Z` | Nov 3 to Dec 24 | 327,565 FGA [M] | 1,553 DraftKings closing totals (CLA-061) |
| NFL | `data/raw/nfl_week_2020…2026.csv` (REG, 2026 weeks < 17) | 2020 to 2026 | 36,248 WR/TE/RB weeks [M] | CLA-081 walk-forward ladder (model, not Kalshi) |
| NBA | CLA-145 `legs145.jsonl` | Dec 3–25 | — | 9,892 real Kalshi legs [C] |
| NCAAF | `data/raw/cfb/summary/*.json` (311 ESPN summaries) | — | not built (no analog fields) | — |
| MLB | `research/mlb_specialist/` backtests (bucketed) | 2023–2025 | not built (per-start table is parquet) | — |

Leakage rules applied:
- Every feature uses games on strictly earlier dates. The NHL window is the last 20 games; the NFL window is the last 8 weeks.
- Tercile cuts are fixed on early data and use feature values only. NHL legs use features dated before Dec 15; NHL production rows use rows before Nov 15. NCAAB and NFL cuts use Nov games and 2022–23 respectively.
- Walk-forward fits train on the early block and score the late block.
- Standard errors are clustered by game (NHL legs), player (NHL production), date (NCAAB) or week (NFL).

## 3. Sport by sport

### 3.1 NHL: non-derivative attempt share (main result)

**Analog.** Hockey play-by-play has no pass events, so "created by a pass" cannot be seen directly. Two make-side or type-side proxies were built:

- **`ugsh`, unassisted goals / goals.** This is the exact analog of the free NBA proxy, but it is degenerate. Only 247 of 3,763 goals (6.6%) are unassisted [M], and its split-half r is 0.22 [M]. Discarded.
- **`nd`, non-derivative attempt share** = 1 − (tip-in + deflected + bat + attempts within 3 s of a *different* player's attempt) / all attempts.
  - It mirrors the NBA logic: tips and deflections are created by a teammate's shot (0.6% and 4.3% of those goals are unassisted, against 8.5% for wrist shots [M]), just as NBA cuts and alley-oops are.
  - League mean 0.823. Split-half r **0.744** (436 players) [M].
  - For comparison: tip share alone r 0.746, slap share 0.781, attempts per game 0.85, own-rebound/own-takeaway share only 0.334 [M].
  - Correlation with attempts per game is r 0.29, and with blocked share r 0.34 (forwards) [M], so `nd` is not a disguised volume feature.

**L2/L3 on SOG (production benchmark, Dabble-relevant only; no Kalshi SOG series exists [C: CLA-334]).**
- Forwards in T1 out-hit the production 1+ SOG claim by more than T3 forwards: +7.5 ± 1.5 vs +4.3 ± 1.4 pp. The order is the same in Nov 15–30 (+6.1 vs +2.8) and in Dec (+8.7 vs +5.6) [M].
- Defence: no difference (+11.3 vs +10.5) [M].
- 90%+ SOG floors (production `q1 ≥ 0.90`, forwards from Nov 15):
  - T1: 94.0% hit vs 92.3% claim (n 67).
  - T2: 83.3% vs 91.9% (n 48).
  - T3: 94.8% vs 93.5% (n 154) [M].
  - No monotone signal.
- Production is biased low everywhere, so these are model-relative only. **Verdict: no SOG rule.**

**L3 on Kalshi points NO legs (`KXNHLPTS`, side NO, 0.85 ≤ cp < 0.995; n 1,265).** Cuts on `nd` are 0.772 and 0.873, fixed on features dated before Dec 15. `cp` is the mid and `w` the result [M].

| Tercile | n | Hit | Mid | Residual (pp) | Dec 3–14 | Dec 15–26 |
|---|---|---|---|---|---|---|
| T1 (net-front/deflection) | 425 | 86.8 | 90.2 | **−3.4 ± 1.9** | −3.7 | −2.7 ± 2.7 |
| T2 | 409 | 88.5 | 90.3 | −1.8 ± 1.6 | −3.1 | +1.7 |
| T3 (shooter generates own looks) | 431 | 92.6 | 90.8 | **+1.8 ± 1.3** | +1.7 | +1.8 ± 2.3 |

The tip share alone gives the mirror image: high tip share −3.5 ± 2.0, low +1.2 ± 1.3. The own-rebound/takeaway share points the same way (high −3.2 ± 1.7), but that feature is noisy (split-half r 0.33) [M].

Robustness (every row T1 vs T3 residual, pp) [M]:

| Stratum | T1 | T3 |
|---|---|---|
| Rung 2+ (n 357 / 298) | −2.7 ± 2.0 | +2.0 ± 1.6 |
| Rung 3+ (n 62 / 130) | −2.4 ± 4.3 | +1.0 ± 2.5 |
| L20 points/game < 0.55 | −5.5 ± 2.9 | +2.8 ± 1.8 |
| L20 points/game ≥ 0.55 | −1.9 ± 2.1 | +1.2 ± 1.6 |
| Mid 85–90c | −5.2 ± 2.8 | +2.5 ± 2.3 |
| Mid 90–95c | −2.0 ± 2.2 | +1.4 ± 1.6 |
| Mid 95c+ (n 20 / 24) | −0.7 ± 4.9 | −0.1 ± 4.1 |
| Low goal share of points | −3.1 ± 2.3 | +1.5 ± 1.4 |
| High goal share of points | −3.8 ± 2.6 | +2.9 ± 2.8 |
| Low power-play attempt share (pre-Dec 15) | −4.7 ± 2.6 | +1.4 ± 1.6 |
| High power-play attempt share | −2.6 ± 2.6 | +2.3 ± 2.2 |
| Exact as-of join only (n 363 / 363) | −4.7 ± 2.2 | +1.9 ± 1.4 |

- Goal share on its own is null (T1 +0.2 ± 1.5, T3 −1.2 ± 1.6), and r(nd, goal share) = −0.31 [M]. The lead is therefore not "goal scorers are bursty."
- The power-play check assumes `eventOwnerTeamId` on blocked shots is the blocking team (README trap note).

**Walk-forward.** One-coefficient logistic offset on logit(mid), train Dec 3–14 (900 legs), test Dec 15–26 (365 legs) [M]:
- Coefficient +0.132 per SD of `nd`, with intercept −0.17. With points-per-game and attempts-per-game controls the coefficient is +0.15.
- Test Brier: mid 0.07905, intercept-only 0.07907, `nd` 0.07883.
- Δ vs intercept −0.00024 ± 0.00023 (date-clustered over 5 test dates). **Not significant.**

**Mechanism (population, forwards, 8,832 skater-games) [M].**
- T1 forwards score fewer points (0.552 per game vs 0.684 for T3) but are more overdispersed: variance/mean 1.142 vs 1.095.
- Their P(2+ | 1+) is 28.4% against a Poisson 25.1%; T3's is 33.1% against 30.3%.
- Net-front points come in clusters: the screen-tip goal, the follow-up rebound goal, and the secondary assist on the same power-play sequence.
- A mid that prices from points per game with near-Poisson tails would under-price the 2+ tail for these players. The size of that excess (+0.5 pp in P(2+|1+)) explains only part of the 3–5 pp leg gap. Honest reading: **partly mechanism, partly noise in a 15-date sample.**

**Expected effect on leg hit probability.**
- NO ceilings on T1 players: −2 to −3 pp below the mid after shrinking the in-sample −3.4 by about a third.
- YES floors on T1 players (mirror): +1 to +3 pp. Only 61 YES points legs exist; T1 YES ran 81.3% vs 74.1% on n 16 [M], which is not usable.

### 3.2 NBA: the original (cited) plus a mirror check

- **Analog:** itself. **Data:** ESPN shot type text (free), BBI grades (paid). An exact feed is not worth a scraper [C: CLA-145].
- **Results [C]:**
  - No Brier change on 90%+ floors, 90%+ NO ceilings or 30+ breakouts.
  - Placed-ticket post-mortem: no creation veto rescues a ticket, and the V3 high-creator NO veto is harmful (+4.6 above the ask) [C: CLA-424].
  - Star-creator assist floors hit 98 of 101 vs a 91.7% ask (CLA-330 F3) and 37 of 39 in CLA-424. Still in-sample.
- **Mirror check here [M]** (`legs145.jsonl`, points legs, `scs` terciles cut before Dec 15):
  - NO 85c+: low creators +1.6 ± 1.4 (n 351); high creators −3.3 ± 2.6 (n 209; Dec 3–14 −6.4, Dec 15–25 +0.5).
  - YES 85c+: both tiers out-hit the mid (+3.8 ± 4.8, +3.3 ± 2.7), with no gap.
  - The high-creator NO cell is the rung-35 slice that CLA-145 showed collapses to −1.1 ± 1.4 with controls.
- **The sign is opposite to the NHL.** In basketball, the *self-creator* has the fat right tail (usage spikes). In hockey, the *derivative* shooter does (sequence clusters). So the shared principle is not "self-creation" but **role-specific overdispersion that the mid does not price.** That points to a dispersion parameter by role, not a creation flag (see §8, Sora hypothesis 1).

### 3.3 NCAAB: self-created attempt share twin

- **Analog:** identical to the NBA. ESPN NCAAB play text carries "(X assists)" and a shot descriptor. Unassisted share of makes by descriptor [M]:
  - three point jumper 0.123
  - layup 0.488
  - jumper 0.660
  - driving layup 0.789
  - pullup 0.806
  - step back 0.907
  - dunk 0.266
  - alley oop dunk 0.049
  - tip in layup 0.997 (a putback; scored 0 in the twin)
- **L1:** twin split-half r **0.839**, unassisted-make proxy 0.744, twin vs proxy 0.712 (613 players with 14+ games) [M]. Unlike the NBA (0.97), the proxy is a weaker stand-in here.
- **L2 (player points, FG points only, prior mean ≥ 8, 7,809 player-games) [M]:**
  - CV 0.507 / 0.463 / 0.449 from low to high creators.
  - Share below the prior mean minus 1 SD: 22.9 / 24.0 / 23.9%.
  - Self-creators are steadier in *raw* terms, but once the floor is stated in SD units there is no difference. The SD cushion `z = (mean − rung + 0.5)/max(sd, 0.3·mean)` already absorbs the trait.
- **L3 (team totals, booster lane) [M]:**
  - r(game self-created share, total − close) = −0.026, n 1,553.
  - Tercile mean residuals +1.05 ± 0.78, +0.41 ± 0.63, +0.24 ± 0.87. Over 15+: 18.9 / 18.0 / 15.9%. Under 15+: 16.1 / 19.3 / 16.8%.
  - Meanwhile r(share, close) = −0.275: high-creation (isolation) games already carry lower totals. **Priced.**
- **Live relevance:** none. NCAAB legs stay off live tickets by standing order. Keep the twin as an audit column only.

### 3.4 NFL: YAC share of receiving yards (self-created yards)

- **Analog.**
  - A receiver's yards after catch are the part of his production he creates after the ball arrives. Air yards are created by the QB and the route.
  - YAC share = Σ YAC / Σ receiving yards over the prior 8 games.
  - The QB analog, scrambles vs designed runs, is not in the weekly file; see §4.
- **Data:** nflverse weekly CSV, free and on disk; 36,248 player-weeks [M].
- **L1 [M]** (split-half within season, 10+ games):

  | Position | Players | Mean YAC share | r YAC share | r targets | r aDOT | r yards/target |
  |---|---|---|---|---|---|---|
  | WR | 741 | 0.341 | **0.592** | 0.831 | 0.638 | 0.198 |
  | TE | 352 | 0.476 | **0.553** | 0.828 | 0.595 | 0.172 |
  | RB | 300 | 1.064 | **0.456** | 0.659 | 0.513 | 0.230 |

  YAC share is about as stable as aDOT. It is nearly its complement, since short-aDOT receivers create more of their own yards.
- **L2/L3 against the CLA-081 walk-forward M2 ladder** (receiving yards; WR/TE; 65,331 rung rows; cuts 0.298 / 0.409 on 2022–23) [M]:

  | Region | T1 low YAC | T2 | T3 high YAC |
  |---|---|---|---|
  | Floors (p ≥ 0.85) | +0.6 ± 1.0 (n 1,449) | −0.4 ± 0.9 | +1.1 ± 0.9 (n 1,298) |
  | Middle (0.30–0.85) | 0.0 ± 0.7 | +0.7 ± 0.8 | +2.0 ± 0.7 (2022–23 +3.7; 2024–26 +0.9) |
  | 75+ breakouts (p < 0.30) | +0.4 ± 0.4 | +0.6 ± 0.4 | −0.6 ± 0.3 (2022–23 +0.6; 2024–26 −1.3) |

  Every cell is either null or flips sign between eras. Offset walk-forward (train 2022–24, test 2025–26, 12,263 rows): Brier 0.19977 with the offset vs 0.19932 without [M]. **Absorbed** by aDOT and the share features in M2.
- **Price test:** not run against Kalshi NFL receiving ladders (CLA-081's leg data is model-relative). Expected effect after the null above: under 1 pp.

### 3.5 NCAAF (design only)

- **Analog:** the YAC share of receiving yards (as in the NFL) and the QB scramble share of QB rush yards.
- **Data:** the ESPN box in `data/raw/cfb/summary/*.json` has receiving yards but no YAC and no air yards. Play text might label scrambles, but that is unverified here. Known trap: NCAAF rushing includes sack yardage, and ESPN writes "for 2 yards loss", so parse the trailing "loss" [C: CLA-503, CLA-507].
- **Expected effect:** null to small, given the NFL result and NCAAF's thin, noisy role stability (CLA-508: NCAAF defended share r 0.05).
- **Test plan:** parse play text for "scramble" and for "pass complete … for N yds". Build QB scramble share as of the prior 4 games. Check split-half r ≥ 0.4 before any price test. Then run a residual vs the Kalshi mid on QB rush-yard floors by tercile, bowl season only. Kill it if split-half r < 0.4.

### 3.6 MLB (design only)

- **Analogs.**
  - *Pitchers:* self-created outs = K / outs recorded, the outs that need no fielder.
  - *Batters:* the HR share of (R + RBI), the self-scored runs for HRR props, plus the SB share of bases.
- **Data:** the specialist's K/outs features (K per batter faced, last 3/5/10 starts, leash) live in a parquet feature store that was not read. One day of Statcast is on disk. The specialist's outs model loses to the Kalshi mid (Brier 0.2467 vs 0.2406) [C: `research/mlb_specialist/backtests/REPORT.md`].
- **Expected effect.**
  - High-K pitchers' outs should depend less on BABIP luck, so outs floors should be steadier at a fixed expected-outs mean.
  - But outs are bounded by the pitch-count leash, and high-K pitchers use *more* pitches per out. The two effects pull in opposite directions; the net is probably near zero.
  - The batter analog is mostly HR rate, already in every model.
- **Test plan (spring 2027):**
  1. Per-start table for 2023–2025.
  2. Split-half r of K/outs.
  3. Outs-floor residual vs the Kalshi mid by K-share tercile at fixed expected outs and a fixed pitch-count leash.
  4. Promote only on forward t ≥ 3.

## 4. Cross-sport scorecard

| Sport | Analog | L1 stability (split-half r) | L2 shape at fixed cushion | L3 vs price/model | Data on disk | Decision |
|---|---|---|---|---|---|---|
| NBA | Self-created FGA share (twin) | 0.89 [C] | null after SD cushion [C] | null; mirror −3.3 ± 2.6 is the rung-35 trap [M] | yes | retire as a selector; keep the star-creator AST F3 shadow [C] |
| NHL | Non-derivative attempt share `nd` | 0.744 [M] | T1 forwards slightly overdispersed (var/mean 1.14 vs 1.10) [M] | **points NO T1 −3.4 ± 1.9, T3 +1.8 ± 1.3** [M]; walk-forward Δ −0.00024 ± 0.00023 | yes (pbp to Dec 22) | **shadow flag `NHL_DERIV_NO_WATCH`** |
| NCAAB | Self-created FGA share (twin) | 0.839 [M] | equal at fixed SD [M] | totals r −0.026 (style priced, r −0.275 with close) [M] | yes | audit column only (NCAAB off live tickets) |
| NFL | YAC share of receiving yards | 0.46–0.59 [M] | null | offset worsens Brier [M] | yes | retire |
| NCAAF | YAC / scramble share | — | — | — | no YAC; scramble unverified | design only |
| MLB | K / outs; HR share of R+RBI | — | — | — | parquet only; no slate | design only (spring) |

## 5. Impact by leg type

| Leg type | Effect of this topic | Action |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | No sport shows a floor gain at a fixed SD cushion. NBA star floors are governed by cushion, minutes and the 96c rule [C: CLA-329, CLA-424]. NHL points YES legs are too few (61) to test. | None. Keep `*PROT` on every YES player prop, keep the 96c+ guidance [C], and keep NCAAB off. |
| **Right-tail breakouts** | NBA 30+ breakouts: null [C]. NFL 75+ receiving: sign flips [M]. NHL: T1 players' 2+ points tail is fatter than the mid assumes (that is the NO-ceiling result seen from the YES side). | Research only. The NHL 2+ points YES mirror needs a YES-side sample that does not exist yet. |
| **Independent extreme tail-total boosters** | NCAAB totals null and priced [M]. NBA team-style totals failed team-level units [C: CLA-145]. NHL team-level `nd` was not tested (thin DraftKings NHL total lines, CLA-509). | No booster rule. Do not build a creation-based totals filter. |
| **NHL NO ceilings** (the bulk of placed NHL legs [C]) | T1 players' NO ceilings run 3.4 pp under the mid. | **Shadow only.** If it promotes: never pick a T1 NO ceiling when a T3 player's NO ceiling at the same rung class and similar mid is available. This fits the standing rules: switch players, don't move to a tighter rung, no NO-ceiling traps. |
| **Dabble 16-leg accuracy** | Dabble NHL SOG lines (1.5/2.5) sit near the mean, where `nd` showed no monotone gap (production-relative only). Dabble points lines are rarely ladder-region [C: CLA-235]. | Tie-breaker at most, and only after promotion: prefer T3 over T1 players for "Less" NHL points legs. Slips stay exactly 16 legs. |
| **Combo multiplier efficiency** | Swapping a T1 NHL NO leg (86.8% hit at a 90.2c mid) for a T3 leg (92.6% at 90.8c) multiplies ticket hit probability by 0.926/0.868 ≈ 1.067. The payout factor changes by 0.902/0.908 ≈ 0.993, so net expected return is ×1.06 per swap in-sample. After shrinking the effect by a third, expect about ×1.03. On a $5.00 ticket with a $4.50 expected return, each swap is worth about $0.14 to $0.27. | Log the counterfactual per ticket in the shadow lint (§6.3). |
| **Pre-bet / post-mortem audit** | The `nd` tier is cheap and as-of. Post-mortems can split NHL NO-ceiling misses by tier. | Add `nd_tier` to the NHL pre-bet snapshot and the post-mortem table (log only). |

## 6. Implementable spec

### 6.1 Feature definitions (NHL, frozen)

For skater *i* before game *g* (strictly earlier dates, last 20 games, require ≥ 8 games and ≥ 20 attempts):
- `attempts` = count of `shot-on-goal` + `missed-shot` + `blocked-shot` + `goal` events with shooter *i*. Exclude shootouts and use regular season only.
- `deriv` = attempts with `shotType ∈ {tip-in, deflected, bat}` **or** with an attempt by a different player within the previous 3 seconds of game clock (same period clock arithmetic: seconds + 1200 × (period − 1)).
- `nd = 1 − deriv / attempts`.
- Tier, with frozen cuts from Kalshi-leg features dated Dec 3–14, 2026: `T1` if `nd < 0.772`, `T3` if `nd ≥ 0.873`, else `T2`.
- Diagnostics only: `tipsh` (cuts 0.058 / 0.128), `ownsh`, `apg`.

Flag `NHL_DERIV_NO_WATCH` = side NO, series `KXNHLPTS`, `0.85 ≤ mid < 0.995`, tier `T1`. Its partner tag `NHL_SELFGEN_NO_OK` = same conditions with tier `T3`.

Both tags are **log-only**. They must not change selection, sizing or ordering until promoted.

### 6.2 Pseudocode (shadow writer)

```
for each NHL game on slate_date (pregame, before first puck drop):
    for each skater on the projected roster:
        W = skater's last 20 regular-season games with date < slate_date (from pbp archive)
        if len(W) < 8 or attempts(W) < 20: tier = "NA"
        else: nd = 1 - deriv(W)/attempts(W); tier = T1/T2/T3 by frozen cuts
    for each KXNHLPTS leg in the candidate pool:
        attach nd, tier, n_games, n_att, source_max_date, stale_days = slate_date - source_max_date
        flag = NHL_DERIV_NO_WATCH if side=="no" and 0.85<=mid<0.995 and tier=="T1"
        if flag: list switch candidates = other T3 players' NO legs on the same slate,
                 same rung, |mid - leg.mid| <= 0.03, not already at their exposure cap
        write one JSON line (schema cla516.nhl.selfgen.v1); action = "log_only"
ticket lint: per pre-bet ticket, count flagged legs; counterfactual hit-prob ratio = Π(T3 rate / T1 rate) for flagged legs with a switch candidate
```

### 6.3 Shadow output schema `cla516.nhl.selfgen.v1` (one JSON line per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla516.nhl.selfgen.v1` |
| `slate_date`, `generated_at` | str | PT slate date; ISO time written (must be before the leg's game start) |
| `ticker`, `side`, `rung` | str, str, int | Kalshi leg |
| `bid`, `ask`, `mid` | float | Quote at snapshot |
| `game_id`, `player_id`, `player_name`, `team` | — | Join keys (resolve by name; Kalshi tokens can collide [C: CLA-329]) |
| `nd`, `tipsh`, `ownsh`, `apg` | float | As-of features |
| `n_games`, `n_att` | int | Window size |
| `tier` | str | T1 / T2 / T3 / NA |
| `source_max_date`, `stale_days` | str, int | Latest pbp date used; stale if > 3 |
| `flag` | str or null | `NHL_DERIV_NO_WATCH` / `NHL_SELFGEN_NO_OK` / null |
| `switch_candidates` | list | `[{ticker, player_name, mid, tier}]` |
| `action` | str | always `log_only` |
| `cuts` | list | `[0.772, 0.873]` (frozen) |

Ticket lint line, schema `cla516.nhl.selfgen.ticketlint.v1`: `{ticket_label, n_nhl_no_legs, n_flagged, n_switchable, cf_hit_ratio, action:"log_only"}`.

### 6.4 Prototype (unexecuted Python; saved as `CLA-516_scripts/cla516_selfgen_shadow.py`)

```python
"""CLA-516 NHL non-derivative attempt share shadow writer. UNEXECUTED (python3 refused in runner).
Reads NHL api-web play-by-play JSON files and a candidate leg pool; writes log-only JSONL."""
import json, sys, glob
from collections import defaultdict

ATT = {"shot-on-goal", "missed-shot", "blocked-shot", "goal"}
DERIV_TYPES = {"tip-in", "deflected", "bat"}
CUTS = (0.772, 0.873)

def clock(play):
    mm, ss = (play.get("timeInPeriod") or "0:0").split(":")
    return int(mm) * 60 + int(ss) + 1200 * ((play.get("periodDescriptor") or {}).get("number", 1) - 1)

def game_counts(g):
    plays = [p for p in g["plays"] if (p.get("periodDescriptor") or {}).get("periodType") != "SO"]
    out = defaultdict(lambda: [0, 0])  # player -> [attempts, deriv]
    hist = []  # (t, shooter) of earlier attempts
    for p in plays:
        k, d = p.get("typeDescKey"), p.get("details") or {}
        if k not in ATT:
            continue
        shooter = d.get("shootingPlayerId") or d.get("scoringPlayerId")
        if shooter is None:
            continue
        t = clock(p)
        follow = any(0 <= t - t0 <= 3 and s0 != shooter for t0, s0 in hist)
        deriv = d.get("shotType") in DERIV_TYPES or follow
        out[shooter][0] += 1
        out[shooter][1] += int(deriv)
        if k != "goal":
            hist.append((t, shooter))
    return out

def build_history(pbp_glob):
    rows = defaultdict(list)  # player -> [(date, att, deriv)]
    for f in sorted(glob.glob(pbp_glob)):
        g = json.load(open(f))
        if g.get("gameType") != 2:
            continue
        for pid, (a, dv) in game_counts(g).items():
            rows[pid].append((g["gameDate"], a, dv))
    return rows

def tier_for(rows, pid, slate_date):
    w = sorted(r for r in rows.get(pid, []) if r[0] < slate_date)[-20:]
    att = sum(r[1] for r in w)
    if len(w) < 8 or att < 20:
        return None, "NA", len(w), att, (w[-1][0] if w else None)
    nd = 1 - sum(r[2] for r in w) / att
    tier = "T1" if nd < CUTS[0] else ("T3" if nd >= CUTS[1] else "T2")
    return nd, tier, len(w), att, w[-1][0]

def tag(leg, nd_info):
    nd, tier, n, att, src = nd_info
    mid = (leg["bid"] + leg["ask"]) / 2
    flag = None
    if leg["ticker"].startswith("KXNHLPTS") and leg["side"] == "no" and 0.85 <= mid < 0.995:
        flag = {"T1": "NHL_DERIV_NO_WATCH", "T3": "NHL_SELFGEN_NO_OK"}.get(tier)
    return {"schema": "cla516.nhl.selfgen.v1", "ticker": leg["ticker"], "side": leg["side"],
            "rung": leg.get("rung"), "bid": leg["bid"], "ask": leg["ask"], "mid": round(mid, 4),
            "player_id": leg.get("player_id"), "player_name": leg.get("player_name"),
            "nd": nd, "tier": tier, "n_games": n, "n_att": att, "source_max_date": src,
            "flag": flag, "cuts": list(CUTS), "action": "log_only"}

if __name__ == "__main__":
    pbp_glob, pool_path, slate_date, out_path = sys.argv[1:5]
    hist = build_history(pbp_glob)
    legs = json.load(open(pool_path))
    legs = legs.get("legs", legs) if isinstance(legs, dict) else legs
    rows = [tag(l, tier_for(hist, l.get("player_id"), slate_date)) for l in legs
            if isinstance(l, dict) and str(l.get("ticker", "")).startswith("KXNHLPTS")]
    for r in rows:  # switch candidates: same rung, T3, mid within 3c
        if r["flag"] == "NHL_DERIV_NO_WATCH":
            r["switch_candidates"] = [{"ticker": o["ticker"], "player_name": o["player_name"], "mid": o["mid"]}
                                      for o in rows if o["tier"] == "T3" and o["side"] == "no"
                                      and o["rung"] == r["rung"] and abs(o["mid"] - r["mid"]) <= 0.03]
    with open(out_path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
```

Parity note: in this port, goals do not feed the 3-second follow-up history. The jq run counted follow-ups only after `shot-on-goal`, `missed-shot` or `blocked-shot`, so it matches. Pool legs need `player_id`; resolve it from the roster by name before running. The exposure-cap check for switch candidates belongs to the placer's exposure ledger and is not reproduced here.

## 7. Promotion criteria and forward test

The forward cell is pre-registered as of 2026-12-28 with frozen cuts 0.772 / 0.873. It is graded only from games that become eligible under the holdout policy. Nothing from Dec 27+ was opened here.

1. **Primary test:** residual (hit − mid) on T1 `KXNHLPTS` NO legs priced 85–99.5c, one row per unique leg, game-clustered SE. Promote only if **t ≤ −3.0**, the T3 − T1 contrast is positive in both halves of the forward window, and the walk-forward Brier of the `nd` offset beats intercept-only with a date-clustered z ≤ −2.
2. **Power:** the in-sample per-leg effective SD is 0.392 (SE 1.9 pp on 425 legs). At a true −3.4 pp that needs about **1,200 forward T1 legs**: about 28 per slate date, so roughly 43 slate dates, around mid-February 2027. At −1.7 pp it would need about 4,800, which is not reachable this season.
3. **Kill rule:** after 600 forward T1 legs, retire if the residual is above −1.0 pp. Sunset Feb 28, 2027 regardless.
4. **Multiple testing:** log this brief's ~140 looks (§9) in the ledger as one family. Keep one untouched holdout month (March 2027) for the final check.
5. **Paper first:** single-contract paper tracking of T3-for-T1 swaps before any ticket use. Then Blaine's explicit yes before the tag can reorder legs. Even then, it acts only as a "switch player" preference, never as a move to a tighter rung, never as a new NO-ceiling source, and never on NCAAB.

## 8. Devon / Maya / Sora

**Devon (builder):** built `nd` from free pbp in one pass; the as-of window, the leg join and the shadow schema are ready. Next build, if Blaine wants it: a daily pbp pull, which needs a fetch job outside the research runner.

**Maya (red team):**
1. *Sample:* 15 dates, 110 games, 312 players. The clustered SE treats games as independent, but the same players repeat across dates. Player-clustering would widen it.
2. *Forking paths:* `nd` was one of four NHL features tried, and the tip-share and own-share results are not independent of it. The family count is in §9, and Holm fails.
3. *Walk-forward:* the Brier gain is 1 SE on 5 test dates, and part of it is the intercept (NO legs ran under the mid in Dec 3–14). The intercept-only arm is the right control and was used.
4. *Inexact joins:* 365 of 2,399 legs (Dec 22–26) use the player's latest pre-Dec-22 window; the exact-only result is stronger, not weaker.
5. *Benchmark trap:* SOG results are production-relative, and production runs low. They are reported but not used.
6. *Sign inconsistency:* the NBA mirror has the opposite sign, so a "self-created share" story cannot be told across sports. Only a role-dispersion story can, and that is hypothesis 1 below, untested against price.

Verdict: shadow only. That is exactly what is proposed.

**Sora (three non-consensus hypotheses):**
1. **Role-specific overdispersion pricing (survival/count models).** Fit a negative-binomial dispersion parameter per role cluster (NHL `nd` tier; NBA creation tier × usage), and compare implied 2+/3+ tails with the Kalshi ladder's own spacing between rungs. If the market uses near-Poisson spacing, adjacent-rung mids should be mis-spaced for high-dispersion roles. Testable from quotes alone, with no outcomes needed until grading.
2. **Feeder-out network shock (lineup graph).** A net-front shooter's attempts are created by specific point shooters. When the team's top point-shot defenceman is listed out, T1 forwards' points NO legs should hit *more*, the mirror of CLA-330's "creator out" teammate effect. Needs as-of rosters plus pbp (shooter–tipper pairs within 3 s give the feeder graph directly).
3. **Market-maker adaptation lag (microstructure).** If `nd` is a real mispricing, Kalshi NHL points ceilings should drift toward the T1 YES side between open and close as sharp flow arrives. Test the open-to-close mid move by tier on the existing tracker tape. A move toward the outcome means the edge is being priced in, which would argue for early placement only.

Top candidates for Devon/Maya: hypotheses 1 and 2. Per the brief's write scope they are listed here, not queued.

## 9. Multiple-testing ledger (this brief)

| Block | Looks |
|---|---|
| NFL terciles (9 cells × all/early/late) + offset | 28 |
| NHL SOG (F/D × 3 folds × T1/T3 × 2 rungs) + 3 floor cells | 27 |
| NHL points NO: 4 features × 3 terciles, 2 offsets, 18 strata, goal share 6, exact 2, power play 6, YES 3 | 49 |
| NCAAB totals (9 + 6 tail rates) + dispersion 9 | 24 |
| NBA mirror | 10 |
| **Total** | **≈ 138** (Holm bar for the top look ≈ z 3.6; best here z ≈ 2.5) |

## 10. Limitations

- Partial seasons throughout. NHL pbp ends Dec 22, and the NHL legs cover only Dec 3–26.
- The NHL feature cannot see passes; tips and quick follow-ups are a proxy for "teammate-created."
- The NCAAB twin's league table is in-sample for November rows. NCAAB points exclude free throws.
- The NFL test is model-relative, not against Kalshi asks.
- NCAAF and MLB were not measured.
- The Python port was not run.
- Live use needs a daily pbp feed that the research runner cannot fetch.

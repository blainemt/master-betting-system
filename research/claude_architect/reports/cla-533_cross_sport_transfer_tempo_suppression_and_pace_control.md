# CLA-533 — Cross-Sport Transfer: Tempo Suppression and Pace Control

**Worker:** Claude Architect, Worker 8 · **Date:** 2026-12-28 (run 01:16–01:40 PT) · **Catalog row:** NCAAB-04 (`research/discovery/niche_micro_stats_catalog.md:89`)
**Roles:** Devon built the tables and tests, Maya red-teamed them (section 11), and Sora's mirror question was whether pace changes the *spread* of outcomes rather than their *level* (section 6.1).
**Status:** Research and spec only. No bets, no RFQs, no production edits, no database opened, no Dec 27+ results read. 0 promotions.

---

## 0. Bottom line

1. **The idea transfers as a description of the game but not as an edge on legs.** In every sport with data, a team's own tempo persists, and a defence that drags opponents into long or short games also persists, though more weakly. The two add up. No sport shows the specific NCAAB-04 claim that suppression bites harder against fast teams. The interaction term is null in NFL (z 0.31), NHL attempts (z −0.56), NHL SOG (z −1.77, wrong direction for the claim) and NBA possession length (z 0.30). This matches CLA-162's NCAAB result (z −0.9).
2. **The market already prices the level.** The as-of game pace index correlates with the closing total at r 0.28 (NFL) and 0.52 (NCAAF), and with the residual against that close at r 0.000 (NFL, 1,507 games), −0.046 (NCAAF, 158) and −0.09 (NBA, 266). NHL event pace predicts realised attempts (r 0.22) but barely predicts goals (r 0.06). NHL NO Over 9.5 hits 93.6 / 91.3 / 92.4% by event-pace third, which is flat.
3. **NHL SOG floors: null out of sample.** Against the production v3 SOG pmf, legs facing opponents that allow lots of shots ran +2.5 pp above model on 1+ floors priced 80%+, and legs facing stingy opponents ran −0.9 pp, in the Nov 8–Dec 22 window. The tune window showed no such gradient. Fitted walk-forward, the opponent-suppression slope does not beat an intercept-only recalibration under either split (z +1.18 / +2.51 / +1.88 worse with the Nov 8 split; −0.45 to −1.52 with the Dec 1 split, never significant). This agrees with CLA-512 and CLA-513. There are no Kalshi NHL SOG quotes on disk to price it.
4. **One new shadow lead: pace scales how wide the totals distribution is (F533-1).** In the NFL, as-of game pace (plays run plus plays faced, both teams) correlates with the *absolute* miss against the closing total at r +0.074 (1,507 games, z ≈ 2.9). The sign is positive in 5 of 7 seasons. The closing total itself barely does this (r +0.034). A pace-scaled spread fitted on 2020–2023 and tested on 2024–Dec 26, 2026 (628 games) improves Brier on fixed-distance alt-total legs (±10 points: z −0.81; ±14 points: z −1.46). That is the right direction but not significant. The implied spread runs from 11.5 points (pace p10) to 13.0 (p90), which moves a ±14 tail leg from about 88.9% to 85.8%. The direction repeats weakly in NCAAF (r +0.085, n 158), NBA (slow third SD 15.5 against 17.6–18.1; r +0.04, n 266) and NHL (SD 2.25 against 2.35–2.37). CLA-162 found it null in NCAAB. This is a **variance** lead, not a mean lead. Its only use is to veto or deprioritise fixed-distance tail-total boosters in the fastest games. It stays shadow-only until forward test F533-1 passes.
5. **No change to live rules.** Every finding feeds shadow outputs. Protected Picks stays on every Kalshi parlay, `*PROT` stays on every YES player prop, Dabble slips stay at exactly 16 legs, and the switch-player rule still applies when a ceiling rung is capped.

---

## 1. Scope, data and constraints

| Item | Value |
|---|---|
| Sports | NBA, NFL, NHL, NCAAB, NCAAF, MLB only |
| Runner | Parallel worker. `python3` needed approval, so everything ran as inline `jq`; no SQLite, DuckDB or parquet reads |
| Holdout | Nothing dated 2026-12-27 or later was read. The NFL table filters `d < "2026-12-27"`. NHL, NBA and NCAAF extracts end Dec 22–26 |
| Baselines | The NFL and NCAAF baseline is the closing total (nflverse `total_line`; ESPN DraftKings close for NCAAF). The NHL baseline is the production v3 SOG pmf (`data/predictions/nhl_*.json` via CLA-068). The NBA baseline is the ESPN close (CLA-085) |
| Splits | Chronological only: NFL train 2020–2023 / test 2024–2026; NHL train < Nov 8 / test ≥ Nov 8, and train < Dec 1 / test ≥ Dec 1; all as-of features use strictly earlier dates (NBA and NCAAF are updated per slate, so same-day games cannot leak) |

**Reused extracts (not rebuilt):** `CLA-086_scripts/nfl_team_plays.jsonl` and `nfl_feat.jsonl` (2020–2026 plays per team-game, close); `CLA-086_scripts/cfb_team_plays.jsonl` plus `CLA-062_scripts/gx.jsonl` (NCAAF); `CLA-068_scripts/games_sorted.jsonl` and `joined.jsonl` (600 NHL games, 12,861 production pmf rows); `CLA-073_scripts/nhl_espn_odds.jsonl`; `CLA-253_scripts/stage_b_nba.jsonl` (NBA team-game possessions and seconds); `CLA-085_scripts/nba_feat.jsonl` (NBA as-of pace and close residual).

**New extracts (this folder):** `nfl_pace533.jsonl` (1,843 games), `nhl_tg_raw.jsonl` and `nhl_pace533.jsonl` (600 games), `nhl_sog_legs533.jsonl` (12,861 legs), `nba_apl533.jsonl` (688 team-games), `res_nhl_sog_wf.json`, `res_nhl_sog_wf_dec.json`, `res_nfl_pace_variance_wf.json`.

---

## 2. The mechanism being transferred

NCAAB-04 says three things:

- **(M1) Tempo is a team trait.** A team's raw tempo differs from its schedule-adjusted tempo, and the adjusted value persists.
- **(M2) Defences suppress opponent tempo.** A defence can lengthen opponent possessions.
- **(M3) Suppression is strongest against fast teams.** This is the interaction that would create mispricing, because a book that adds offence and defence pace linearly would overstate the expected possessions when a fast offence meets a suppressive defence.

For leg selection, the betting claims would be:

- **(L1)** Protected YES player floors facing suppressive defences are less safe than priced.
- **(L2)** Fixed-distance tail totals are safer or less safe in slow or clash games.
- **(L3)** Same-game player legs share a pace factor, so the independence assumption fails in pace clashes.

---

## 3. What earlier briefs already settled (not re-derived)

| Brief | Sport | Finding |
|---|---|---|
| CLA-162 | NCAAB | M2 is real: slope 0.81 on opponent possession length (z 10). It is additive, with no M3 interaction (z −0.9). Nothing predicts the size of the miss against the close. Player floors: the opponent-suppression effect goes to zero once the market-implied team total is in the baseline. NFL plays pace is priced (residual r −0.006); NCAAF null on 158 games |
| CLA-252 | NCAAB | Prototype parity. Steal-rate under lead: YES Over −20 hits 85.1% flagged against 90.8% (z −2.3); forward test registered for Dec 28 onward (sealed, not opened here) |
| CLA-347 | NBA, NHL | Pace is null on real NBA Kalshi legs, even with hindsight. Pace adds no same-game or cross-game dependence. NHL NO Over 9.5 is flat by shot-event third (433 games). Two shadow leads: L1 pace-mismatch YES floors, z −2.3, one of 14 contrasts; L2 NBA close-spread under-tail |
| CLA-348 | NBA, NCAAB | Same-game player legs are independent against the mid (±0.02, about 182,000 pairs). Realised pace surprise explains 18% (NBA) and 14% (NCAAB) of the total's miss. Overtime is the possession tail |

So L3 is closed, L1 is closed in NBA and NCAAB, and M3 is closed in NCAAB. This brief adds the NFL, NHL and NCAAF decompositions, checks M3 in NBA, NFL and NHL, and runs Sora's mirror question: pace as a driver of **spread**, not **level**.

---

## 4. Cross-sport analog table

| Sport | Tempo analog (unit) | M1 persistence (split-half) | M2 suppression persistence | Additive slopes (own, opp) | M3 interaction z | Effect on legs | Data on disk | Verdict |
|---|---|---|---|---|---|---|---|---|
| **NCAAB** | Possession length, seconds (KenPom `AdjTempo` twin) | High (CLA-162) | Real, slope 0.81 | Additive | −0.9 | Floors null after implied team total. Tail null except the steal-rate under lead | `data/cbb/summaries` (2,757 games), KenPom paid feed | Closed except the CLA-252 forward test |
| **NBA** | Seconds per possession | **0.88** | **0.52** | **0.68, 0.41** (z 11.0, 4.4) | **0.30** | Floors null (CLA-347). Slow third SD 15.5 against 17.6–18.1 (weak variance sign) | ESPN summaries 2026-27, CLA-253 stage files | Priced or null; variance sign feeds F533-1 |
| **NFL** | Offensive plays per game | **0.33** | **0.23** (plays allowed) | **0.27, 0.13** (z 6.8, 3.2) | **0.31** | Mean null (r 0.000); **spread r +0.074**; tail Brier z −0.81 / −1.46 | nflverse 2020–2026, CLA-086 | **Shadow lead F533-1 (variance)** |
| **NHL** | Shot attempts per game (Corsi for/against) | **0.72** (CF), 0.77 (SOG for) | **0.71** (CA), 0.66 (SOG against) | Attempts **0.55, 0.49** (z 8.5, 6.6); SOG 0.55, 0.53 | **−0.56** (attempts), −1.77 (SOG) | Goal totals flat; SOG vs production null walk-forward | 600 games (pbp), production pmfs, ESPN totals only 29 games | Null; CF and CA correlate at −0.61 at team level, so NHL "pace" is mostly possession share, not tempo |
| **NCAAF** | Offensive plays per game | n/a (median 4 games per team) | n/a | r 0.12 (own), 0.22 (opp) on realised plays | not testable | Priced (r 0.52 with line); residual −0.046; spread +0.085 | 311 ESPN summaries, CLA-086 plays | Null on level; spread sign agrees, n too small |
| **MLB** | Plate appearances per team-game, driven by pitcher efficiency (pitches per PA) and opponent patience | Not measured (no readable PA or pitch counts on disk) | Not measured | — | — | Expected: opponent patience (P/PA) shortens starter outs and lowers starter K ceilings | `numberOfPitches` and `battersFaced` exist in the specialist features parquet (excluded from features as targets), which this runner cannot read | Spec only (section 6.5); off-season until late March 2027 |

Persistence values are team-season split-half correlations (odd against even games). NFL uses 224 team-seasons with 8 or more games. NHL uses 32 teams with at least 34 games. NBA uses 30 teams with at least 21 games.

---

## 5. Leg-family impact summary

| Leg family | Expected effect if NCAAB-04 transferred | What the data says | Action |
|---|---|---|---|
| Protected `*PROT` YES star floors | Lower hit rate facing suppressive defences | NBA null on real legs (CLA-347). NCAAB zero once the implied team total is in. NHL SOG floors at 80%+: suppression slope fails walk-forward. NFL not tested on legs (receiving and rushing models already carry opponent-allowed volume, CLA-081) | No veto. Keep the mid as the leg probability and keep the 96c+ `*PROT` YES rule |
| Right-tail breakouts (YES high rungs) | More likely in fast clash games | NHL 3+ SOG: suppression slope worse than intercept (z +2.28 at the Dec 1 split). NBA right tail priced (CLA-082) | Null |
| Independent extreme tail-total and spread boosters | Fixed-distance NO Over / YES Over safer in slow games | **Spread, not mean:** NFL pace widens the miss distribution (F533-1). NHL NO Over 9.5 flat. NBA slow games tighter in one look (95.5% against 88.8% YES Over −20, n 88 against 178, z ≈ 2.0, post hoc) | **Shadow:** in the fastest pace decile, use the next-wider booster rung or a different game. Never place it live without sign-off |
| Dabble 16-leg accuracy | Pace clash raises correlated misses | Same-game independence holds (CLA-348). Cross-game zero (CLA-347) | No change; keep exactly 16 legs |
| Combo multiplier efficiency | Avoid stacking legs that share a pace factor | No shared pace factor across different players | No change |
| Pre-bet and post-mortem audit | Tag misses caused by pace | Realised pace shock does not explain floor misses (CLA-347 hindsight bound) | Add the `pace_xs` field to post-mortems for booster legs only (schema in section 8) |

---

## 6. New tests in this brief

### 6.1 NFL: decomposition, mean and spread

**Table:** `nfl_pace533.jsonl` has 1,843 regular-season games, 2020 to Dec 25, 2026, with as-of offence plays per game `O` and plays allowed per game `D` (3 or more earlier games in the season). 1,507 games have both teams as-of and a closing total.

**Decomposition** (OLS on 3,014 team-games, realised plays run):

| Term | Coefficient | SE | z |
|---|---|---|---|
| Intercept | 62.64 | 0.15 | — |
| Own `O` − mean (62.69) | **0.267** | 0.040 | 6.76 |
| Opponent `D` − mean (62.68) | **0.133** | 0.042 | 3.16 |
| Interaction | 0.0032 | 0.0103 | **0.31** |
| Residual SD | 8.20 plays | | |

Offence pace carries about twice the information of defensive suppression, and both shrink heavily (split-half 0.33 and 0.23). The interaction is zero, so M3 does not transfer.

**Mean against the close:** corr(pace index, total − close) = **+0.0003**; corr(pace index, close) = 0.285. The pace level is priced.

**Tail cells (thirds fixed on 2020–2022, scored on 2023–Dec 26, 2026):** pace fell after 2022, so the thirds come out uneven (615 slow, 162 middle, 75 fast games).

| Third | n | Mean residual | SD residual | YES Over −10 | NO Over +10 | YES Over −14 | NO Over +14 |
|---|---|---|---|---|---|---|---|
| Slow | 615 | +1.04 | 12.70 | 81.6% | 78.2% | 89.9% | 85.5% |
| Middle | 162 | +2.42 | 12.77 | 80.9% | 74.1% | 89.5% | 80.9% |
| Fast | 75 | +0.95 | **14.31** | 77.3% | 73.3% | 89.3% | 82.7% |

**Spread (Sora's mirror):** corr(pace index, |total − close|) = **+0.074** (n 1,507; Fisher z ≈ 2.9). Corr(close, |miss|) = +0.034; the partial on pace given the close is about +0.067. By season: 2020 +0.17, 2021 +0.05, 2022 −0.04, 2023 +0.10, 2024 −0.01, 2025 +0.08, 2026 +0.13, so 5 of 7 are positive.

**Walk-forward spread model** (`res_nfl_pace_variance_wf.json`). The model fits E|miss| = a + b·(pace − mean) on 2020–2023 (879 games) and sets σ = E|miss|·√(π/2). It scores both YES Over (close − k) and NO Over (close + k) on 2024–Dec 26, 2026 (628 games) against a constant-σ model and a close-scaled σ model.

| k | Hit YES Over −k | Hit NO Over +k | Mean p (constant) | Brier constant | Brier pace σ | Brier close σ | z (pace − constant) |
|---|---|---|---|---|---|---|---|
| 10 | 82.2% | 76.8% | 77.6% | 0.16356 | **0.16323** | 0.16357 | −0.81 |
| 14 | 89.8% | 84.4% | 85.6% | 0.11257 | **0.11207** | 0.11258 | −1.46 |

The fit is b = 0.095 points of absolute miss per play of pace. σ runs from **11.5 points at pace p10 to 13.0 at p90**. For a ±14 alt-total booster that is P(hit) ≈ Φ(14/11.5) = 88.9% against Φ(14/13.0) = 85.8%: about 3 pp across the pace range. That is the size of edge that matters at an 85–90c leg. Scaling σ by the close does nothing (Brier unchanged). Test-window totals ran over (mean residual +1.2), which is why the YES side out-hit the NO side. Both models share that bias, so it does not affect the comparison.

**Verdict:** shadow lead **F533-1**. It is right in direction and economically meaningful, but not significant (z −1.46 against the ≥ 3.0 promotion bar). No Kalshi NFL total-ladder prices were joined in this brief, so whether the market already widens fast games is **not checked**.

### 6.2 NHL: attempts decomposition, goal tails, SOG floors

**Table:** `nhl_pace533.jsonl` has 600 games (Sep 29–Dec 22, 2026). Attempts are shots on goal (including goals) plus missed plus blocked, counted per shooting side. Features are as-of with 5 or more earlier games: 515 games and 1,030 team-games.

**Persistence:** CF split-half 0.72, CA 0.71, SOG for 0.77, SOG against 0.66. Team SD is 4.2 attempts for and 3.6 against. At team level CF and CA correlate at **−0.61**: teams that shoot a lot also concede little. NHL "pace" is therefore mostly possession share, unlike basketball tempo, where both teams' possessions rise together.

**Decomposition:**

| Outcome | Own slope (z) | Opponent-allowed slope (z) | Interaction (z) | Residual SD |
|---|---|---|---|---|
| Attempts | 0.554 (8.5) | 0.487 (6.6) | −0.008 (**−0.56**) | 10.4 |
| SOG | 0.554 (7.9) | 0.532 (6.7) | −0.052 (**−1.77**) | 5.9 |

The SOG interaction is negative: a high-volume offence facing a loose defence gets *less* than additive. That is the opposite of what M3 needs (suppression biting harder against fast teams would show up as a positive coefficient on this centring), and it is not significant.

**Goal totals by as-of event-pace third** (515 games; event pace = both teams' CF + CA):

| Third | n | Mean goals | SD | YES Over 3.5 | YES Over 4.5 | NO Over 8.5 | NO Over 9.5 |
|---|---|---|---|---|---|---|---|
| Low event | 171 | 6.18 | 2.25 | 88.3% | 80.1% | 83.0% | 93.6% |
| Middle | 172 | 6.52 | 2.37 | 89.0% | 81.4% | 81.4% | 91.3% |
| High event | 172 | 6.47 | 2.35 | 89.0% | 83.1% | 79.1% | 92.4% |

Corr(event pace, goals) = 0.06; corr(event pace, realised attempts) = 0.22. The tails are flat within sampling noise (SE about 2 pp per cell), which agrees with CLA-347. Only 29 games have ESPN closes on disk, so there is no test against the close.

**SOG legs against the production pmf** (`nhl_sog_legs533.jsonl`, 12,861 player-games; opponent SOG-allowed thirds fixed on dates before Nov 8, cuts 26.29 / 28.23; date-clustered SE):

| Window | Opponent third | 1+ at p ≥ 0.80: n, hit, model, gap (SE) | 2+ all: n, gap (SE) | 3+ all: gap (SE) |
|---|---|---|---|---|
| Test (≥ Nov 8) | Stingy | 899, 85.4%, 86.3%, −0.9 (1.1) | 2,986, +0.4 (0.7) | +0.3 (0.4) |
| Test | Middle | 1,053, 85.8%, 86.9%, −1.1 (1.1) | 3,247, +1.1 (0.9) | +0.8 (0.8) |
| Test | Loose | 1,192, 89.6%, 87.1%, **+2.5 (0.9)** | 3,359, **+3.1 (0.7)** | +1.6 (0.8) |
| Tune (< Nov 8) | Stingy | 267, 89.9%, 86.8%, +3.1 (1.5) | 1,088, +3.6 (1.9) | — |
| Tune | Middle | 305, 89.8%, 87.2%, +2.6 (1.2) | 1,079, +1.5 (1.2) | — |
| Tune | Loose | 347, 90.2%, 87.2%, +3.0 (1.6) | 1,102, +3.1 (1.7) | — |

The gradient shows only in the test window. The tune window shows a level shift (production under-predicts SOG everywhere) and no gradient.

**Walk-forward offset-logit:** model A is logit(p) + a; model B is logit(p) + a + b·z(opponent SOG allowed). Fitted on the training window, scored on the test window, with date-clustered paired z (negative means B is better).

| Split | Rung | n test | Brier production | Brier A | Brier B | z(B − A) | Dates B better |
|---|---|---|---|---|---|---|---|
| Nov 8 | 1+ at p ≥ 0.80 | 3,144 | 0.11022 | 0.11096 | 0.11098 | +1.18 | 17 / 36 |
| Nov 8 | 2+ at p ≥ 0.60 | 1,676 | 0.20170 | 0.20232 | 0.20310 | +2.51 | 14 / 36 |
| Nov 8 | 2+ all | 9,592 | 0.21468 | 0.21461 | 0.21466 | +1.88 | 14 / 36 |
| Nov 8 | 3+ all | 9,592 | 0.14907 | 0.14984 | 0.14987 | +1.03 | 14 / 36 |
| Dec 1 | 1+ at p ≥ 0.80 | 1,301 | 0.11322 | 0.11342 | 0.11350 | +0.45 | 7 / 16 |
| Dec 1 | 2+ at p ≥ 0.60 | 654 | 0.19592 | 0.19512 | 0.19497 | −0.78 | 9 / 16 |
| Dec 1 | 2+ all | 4,144 | 0.21601 | 0.21540 | 0.21534 | −1.52 | 10 / 16 |
| Dec 1 | 3+ all | 4,144 | 0.15189 | 0.15148 | 0.15149 | +2.28 | 6 / 16 |

With the early split, the slope is learned with the wrong sign and hurts. With the later split it helps 2+ slightly (z −1.52) and hurts 3+. On 90%-type floors the production pmf beats both recalibrations. **Null.** It matches CLA-512 (at most 0.0003 Brier over intercept-only) and CLA-513 (null on floors). There are no Kalshi NHL SOG quotes on disk, so nothing here touches a priced leg.

### 6.3 NBA: the M3 interaction and the spread mirror

**Table:** `nba_apl533.jsonl` has 688 team-games (Oct 20–Dec 25, 2026) with as-of own seconds per possession `O` and opponent's allowed seconds per possession `Dopp`. Both need 5 or more earlier games and are updated per slate (a same-slate leak in the first draft was caught and fixed before any result was used). 532 team-games qualify.

| Term | Coefficient | z |
|---|---|---|
| Own `O` (mean 14.42 s, SD 0.63) | 0.685 | 11.0 |
| Opponent `Dopp` (mean 14.42 s, SD 0.41) | 0.411 | 4.4 |
| Interaction | 0.049 | **0.30** |
| Residual SD | 0.90 s | |

Persistence: offence 0.88, defence 0.52 (30 teams). One post-hoc cell (fast offence below mean − 0.3 s against a suppressive defence above mean + 0.3 s, n 24) ran +0.45 s slower than additive. It is a single cell after the slope test failed, so it is not evidence. **M3 does not transfer to NBA.**

**Spread mirror** (CLA-085 `nba_feat.jsonl`, 266 games with 5+ games each): corr(as-of pace sum, |total − close|) = +0.04; corr(pace, total − close) = −0.09.

| Pace third | n | SD of miss | YES Over −20 | NO Over +20 |
|---|---|---|---|---|
| Slow | 88 | **15.5** | 95.5% | 86.4% |
| Middle | 89 | 18.1 | 88.8% | 86.5% |
| Fast | 89 | 17.6 | 88.8% | 88.8% |

The slow-game tightening is one-sided (the YES side only), and CLA-347 measured slow-game SD 17.0 against 16.8 overall on a different pace definition. Treat it as weak support for F533-1's direction, not as a separate lead. No Kalshi NBA total quotes exist on disk (CLA-347).

### 6.4 NCAAF

158 FBS games (Nov 7–Dec 26) have two or more prior games per team in the CLA-086 plays file. As-of plays predict realised plays weakly (own r 0.12, opponent allowed r 0.22). The pace index is priced (r 0.52 with the close); residual r −0.046; |miss| r +0.085 (same sign as the NFL, SE about 0.08). With a median of 4 games per team there is no split-half test. Bowl season adds layoff noise (CLA-062). **Null, with too little data**; it is pooled into F533-1 only as supporting direction.

### 6.5 MLB (spec only)

- **Analog.** Baseball has no clock. The tempo variable is **plate appearances**, driven by (a) the starter's efficiency (pitches per PA, which sets outs recorded before the hook) and (b) opponent patience (pitches seen per PA, which suppresses the starter's length the way an NCAAB defence suppresses possessions).
- **Expected leg effect.** Starter outs floors (for example YES 15+ outs) and K floors against high-P/PA lineups should run below a model that ignores lineup patience. Batter hit and total-base floors for leadoff to 3rd slots rise with expected team PA.
- **Data.** `numberOfPitches` and `battersFaced` are columns of the specialist features parquet (`k_outs_walkforward.py:16` drops them as targets). That is enough to build as-of pitcher P/PA and opponent-lineup P/PA. This runner cannot read the zstd parquet, and the CLA-525 note found lineup walk-drawing persists but K floors had the wrong sign.
- **Test plan.** In a Python-enabled run: build as-of P/PA (pitcher, 3 or more starts) and opponent P/PA (team, 10 or more games). Add both to the base-pitcher outs model. Walk-forward 2024 to 2025 with 2026 held out, scoring outs 15+/18+ and K 5+/6+ rung Brier against the specialist `model_cal` predictions. Register it before the 2027 season. There are no MLB games until late March 2027.

---

## 7. Why the level fails and the spread might not

- **Level.** Pace is cheap, public and slow-moving, so it is already in the close. Every as-of pace index correlates with the close at 0.28–0.52, and with the residual at about 0.
- **Spread.** Totals markets quote a median, not a dispersion. More plays or possessions mean more scoring events, so the variance of the total should rise roughly in proportion to event count. In the NFL each extra play per game adds about 0.1 point of mean absolute miss. A booster priced off a fixed distance from the close implicitly assumes one spread for every game. That is where the residual should live, and it is the direction the NFL walk-forward and the NBA and NCAAF cells all point.
- **How books will react (EE² axis 4).** Books widen alt-total ladders by eye in obvious shootout spots, so any edge will sit in moderate-total, high-pace games rather than in headline shootouts. If it exists it should decay as books move to simulation-based alt ladders. Re-check every season.

---

## 8. Shadow feature spec (implementable)

### 8.1 Exact features

For each game g with home h and away a, using only completed games dated before g's slate date in the same season:

| Feature | Definition | Minimum sample |
|---|---|---|
| `O_t` | Mean offensive tempo units per game for team t (NFL plays run; NBA and NCAAB seconds per possession; NHL attempts for) | NFL 3 games, NBA 5, NHL 5, NCAAF 2 |
| `D_t` | Mean tempo units allowed per game by team t (opponent plays, opponent seconds per possession, attempts against) | Same |
| `pace_x` | `O_h + D_h + O_a + D_a` (NFL, NHL); for NBA and NCAAB use the possession count from CLA-253 | Both teams qualify |
| `pace_z` | `(pace_x − μ_train) / σ_train`, with μ and σ fixed on the training seasons | — |
| `sd_pace` | `(a + b·(pace_x − μ_train)) · √(π/2)` with NFL a = 10.508, b = 0.0950, μ_train fixed in `res_nfl_pace_variance_wf.json`; refit each off-season | — |
| `sd_const` | `a · √(π/2)` = 13.17 points (NFL) | — |
| `p_tail_pace(k)` | `Φ(k / sd_pace)` for YES Over (close − k) and NO Over (close + k) | — |
| `flag_fast` | `pace_z ≥ 1.2816` (top decile of training pace) | — |

### 8.2 Prototype (Python, not executed here because this runner could not run Python)

```python
import math

NFL_FIT = {"a": 10.508, "b": 0.0950, "mu": 253.859, "sd": 5.502}  # 2020-2023 as-of games (n 879; p90 260.75); refit each off-season

def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def asof_tempo(history, team, before_date, min_n):
    rows = [r for r in history if r["team"] == team and r["date"] < before_date]
    if len(rows) < min_n:
        return None, None
    o = sum(r["own_units"] for r in rows) / len(rows)
    d = sum(r["opp_units"] for r in rows) / len(rows)
    return o, d

def shadow_row(game, history, fit=NFL_FIT, min_n=3, ks=(10, 14)):
    oh, dh = asof_tempo(history, game["home"], game["slate_date"], min_n)
    oa, da = asof_tempo(history, game["away"], game["slate_date"], min_n)
    if None in (oh, dh, oa, da) or game.get("close_total") is None:
        return None
    pace_x = oh + dh + oa + da
    sd_pace = max(1e-6, (fit["a"] + fit["b"] * (pace_x - fit["mu"]))) * math.sqrt(math.pi / 2)
    sd_const = fit["a"] * math.sqrt(math.pi / 2)
    out = {
        "schema": "cla533.pace_xs.v1", "sport": game["sport"], "event_id": game["event_id"],
        "slate_date": game["slate_date"], "close_total": game["close_total"],
        "pace_x": round(pace_x, 3), "sd_pace": round(sd_pace, 3), "sd_const": round(sd_const, 3),
        "flag_fast": False, "rungs": [],
    }
    pace_z = (pace_x - fit["mu"]) / fit["sd"]  # fit["sd"]: SD of pace_x over the training seasons
    out["pace_z"] = round(pace_z, 3)
    out["flag_fast"] = pace_z >= 1.2816  # top decile of training pace (not a multiple of sd_const:
                                         # pace fell after 2022, so recent sd_pace sits mostly below sd_const)
    for k in ks:
        out["rungs"].append({"k": k, "p_pace": round(phi(k / sd_pace), 4), "p_const": round(phi(k / sd_const), 4),
                             "advice": "prefer_wider_rung_or_other_game" if out["flag_fast"] else "none"})
    return out
```

### 8.3 Shadow output schema `cla533.pace_xs.v1` (one JSON line per game, written pre-game)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla533.pace_xs.v1` |
| `sport` | str | NFL / NBA / NCAAF / NHL (NCAAB stays on CLA-252) |
| `event_id`, `slate_date`, `asof_ts` | str | Identity; `asof_ts` must be earlier than tip or kickoff |
| `close_total` | num | Closing total used as the median |
| `pace_x`, `pace_z` | num | Section 8.1 |
| `sd_pace`, `sd_const` | num | Model spreads |
| `flag_fast` | bool | Top-decile pace |
| `rungs[]` | obj | `{k, side, p_pace, p_const, kalshi_mid, kalshi_ask, width_c}`; the price fields stay null until joined |
| `advice` | str | `none` or `prefer_wider_rung_or_other_game`; advisory only |
| `graded` | obj | Post-game: `{total, hit_by_rung}` for the post-mortem |

This is shadow only. Nothing reads it for live tickets.

---

## 9. Pre-registered forward tests and promotion

**F533-1 (pace-scaled tail spread).**

- **Population:** every NFL, NBA and NCAAF game from the first forward slate after Blaine's sign-off on running it, with alt-total rungs at the nearest Kalshi strike to close ± k: k = 10 and 14 for NFL, 20 for NBA, 20 for NCAAF.
- **Metric:** paired Brier of `p_pace` against `p_const` on both sides, clustered by slate date. Separately, the hit rate of `flag_fast` booster legs against the Kalshi mid.
- **Promotion requires all of:**
  - forward z ≤ −3.0 on paired Brier, pooled;
  - the sign holds in NFL alone;
  - `flag_fast` legs at the mid hit at least 3 pp below the mid, with at least 150 flagged legs;
  - the untouched holdout (2026 NFL weeks 17–18 and playoffs, sealed now) agrees in sign;
  - Blaine signs off.
- **Paper first:** single contracts only.
- **Kill:** z > 0 after 300 games, or the NFL sign reverses.

**F533-2 (NHL suppression on SOG floors).** This is closed as a lead. It is retained only as a monitor: re-run the Dec 1 split monthly with an expanding window. If the slope beats intercept-only at z ≤ −3.0 on 2+ rungs over three consecutive months, open a priced test against Kalshi NHL SOG quotes once any exist on disk.

**MLB-533 (opponent patience and starter length).** Register before Opening Day 2027 per section 6.5.

The CLA-252 NCAAB steal-rate under test stays as registered. It was not opened here because Dec 28 results are sealed.

---

## 10. Multiple-testing ledger (this brief)

| Family | Looks |
|---|---|
| NFL persistence (2), OLS interaction (1), mean residual (1), tail thirds (4), spread correlation (1), walk-forward spread (2) | 11 |
| NHL persistence (4), OLS (2), goal-tail thirds (4 rungs), SOG cells (5 rungs × 2 windows, counted once per rung), walk-forward (8) | 23 |
| NBA OLS (1), persistence (2), spread mirror (3) | 6 |
| NCAAF (5 correlations) | 5 |
| **Total** | **45 looks, 0 promotions** |

The best result, the NFL ±14 spread Brier at z −1.46, is well inside what 45 looks produce by chance. Its support is mechanistic and cross-sport directional, not statistical.

---

## 11. Maya's red-team notes

1. **Normal approximation in the NFL.** NFL totals land on key numbers, so a Normal spread is crude. Both arms share the approximation, so the paired comparison is fair, but the absolute probabilities are not trading prices.
2. **The thirds are uneven** because NFL pace fell after 2022. The continuous correlation and the walk-forward fit do not depend on the thirds.
3. **Fit window.** 2020 had no crowds and the largest correlation (+0.17). Dropping 2020 from training would lower b. Re-fit on 2021–2023 before any forward test.
4. **NHL.** CF and CA are strongly anti-correlated, so the "pace" index partly measures mismatch, not tempo. Pace-against goals is flat either way.
5. **No price join.** The NFL lead has not been checked against Kalshi alt-total asks. Kalshi ladders may already widen in fast games; if so the edge is zero.
6. **OLS SEs are not clustered** (NFL, NHL, NBA decompositions). Week or date clustering would widen them, which only strengthens the null-interaction conclusion.
7. **NBA leak caught.** The first NBA build updated team state row by row within a slate, so a team's opponent feature could include the current game. It was rebuilt with per-slate updates before any result was used.
8. **Holdout.** No row dated Dec 27, 2026 or later was read. NFL week 16 games dated Dec 27–28 are excluded by the date filter.

---

## 12. Files (`research/claude_architect/reports/CLA-533_scripts/`)

| File | Contents |
|---|---|
| `nfl_pace533.jsonl` | 1,843 NFL games with as-of `hO/hD/aO/aD`, close, realised plays and total |
| `nhl_tg_raw.jsonl` | 600 NHL games: attempts and SOG per side, empty-net seconds |
| `nhl_pace533.jsonl` | Same games with as-of CF, CA, SOG for and against, and the ESPN total where present (29) |
| `nhl_sog_legs533.jsonl` | 12,861 production SOG pmf rows with rung probabilities `p1/p2/p3`, outcome, opponent as-of allowance, game pace |
| `nba_apl533.jsonl` | 688 NBA team-games with per-slate as-of possession lengths |
| `res_nhl_sog_wf.json`, `res_nhl_sog_wf_dec.json` | NHL walk-forward tables (section 6.2) |
| `res_nfl_pace_variance_wf.json` | NFL spread walk-forward (section 6.1) |
| `README.md` | Programs (inline `jq`) and how to rebuild |

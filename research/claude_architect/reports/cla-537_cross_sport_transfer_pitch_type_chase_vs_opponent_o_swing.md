# CLA-537: Cross-sport transfer of pitch-type chase vs opponent O-swing %

**Worker:** Claude Architect (Worker 2) · **Written:** 2026-12-28, about 01:18 to 01:50 PT · **Status:** research and shadow spec only. Nothing is promoted. No bets, RFQs, production edits, daemon restarts, commits or pushes.
**Scope:** the six core sports only (MLB, NFL, NCAAF, NBA, NCAAB, NHL). No soccer, tennis or UFC.
**Holdout:** I opened no result dated Dec 27, 2026 or later. NFL 2026 is cut at week 15, NBA at Dec 26 PT and NCAAB at Dec 24. MLB uses 2023 to 2025. The 2026 MLB Kalshi strikeout legs are already used up as evidence (CLA-166/256/351/445), so I did not reopen them. 2027 is the MLB holdout.
**Evidence tags:** **[M]** measured in this session; **[P]** from a prior report (cited); **[J]** my judgment.
**Personas:** **Devon** (builder) proposes each analog and its test. **Maya** (red team) attacks it in section 9. **Sora** (explorer) adds contrarian notes in section 10.
**Files:** `research/claude_architect/reports/CLA-537_scripts/` (README with the programs, outputs, and a prototype that was never run).

---

## 1. Bottom line

Catalog row MLB-02 says a pitcher whose pitch mix induces chase swings, facing a lineup that chases (high O-swing %), strikes out more batters than the two main effects predict. That claim has now failed four times on real 2026 Kalshi strikeout legs [P].

To test whether the idea transfers, I stated it generically:

> **inducer trait (I) × susceptibility trait (S) → outcome beyond the multiplicative (log5) combination of I and S.**

I tested that interaction directly in four sports, using 16,241 as-of matchups (11,109 MLB starts, 1,408 NFL QB starts, 3,162 NCAAB and 562 NBA team-sides) and 5,578 graded Kalshi threes and points legs. I cited prior work for the other two sports.

**It does not transfer.** Wherever the interaction can be measured precisely, it is **sub-multiplicative**: stacked matchups produce *less* than the product of the two traits. That is the opposite of the chase hypothesis. It moves no 85c+ leg against the mid in any sport.

| Sport | Analog (I × S) | Sample | Interaction vs multiplicative | Effect on legs | Verdict |
|---|---|---|---|---|---|
| **MLB** | Pitcher K/chase stuff × lineup K/O-swing propensity (outcome-level twin of MLB-02) | [M] 11,109 starts, 2023–25 | **β = −0.166 per-PA vs log5, t −3.3.** Every season is negative (t −2.3, −3.9, −1.7). HH cell: **−1.95 pp K/PA (±0.34)** vs log5, about −0.45 K per start | K floors (synthetic 85% rung): walk-forward Brier Δ −0.1e-4 ± 0.8e-4 in both 2024 and 2025. **Null.** [P] Four nulls on 2026 Kalshi legs | **Reject as an edge.** Keep the HH stack as a *model-side* calibration lint only |
| **MLB (mirror)** | Pitcher wildness × lineup walk drawing (discipline) | [M] same | β −0.035, t −1.5; seasons −1.5, −0.7, −0.4 | — | Null |
| **NFL** | Defence sack rate × QB sack-proneness; defence INT × QB INT-proneness | [M] 1,408 QB starts, 2023–2026 wk 15 | Sacks β −0.036 (t −1.4; 3 of 4 seasons negative). INTs β −0.006 (t −0.7; sign flips by season) | Passing yards: interaction t −0.2. The defence sack main effect is −3.0 yd per SD (t −2.0). HH half-floor miss is 10.0% (4 of 40) vs 4.3% | **Null.** HH half-floor is a watch item only |
| **NCAAB** | Defence 3PA allowance × offence 3PA appetite ("shot-selection chase") | [M] 3,162 team-sides, 1,472 lined games, Nov 14–Dec 24 | β −0.045, t −0.9 (Nov −1.3, Dec −0.0) | Total vs DraftKings close: direction t −0.1, \|miss\| t 1.25, ±15-point tails t 0.7 / −0.0 | **Null.** NCAAB is excluded from live tickets anyway |
| **NBA** | Same as NCAAB | [M] 562 team-sides, Oct 28–Dec 26 | **β +0.29, t +2.3** (Nov +0.9, Dec +2.2, Oct −1.6 on n 42): the only chase-shaped sign | 2,780 real Kalshi threes legs: interaction t 0.34. 2,798 points legs: t 0.74. **Null on legs** | **Reject.** One t 2.3 among 14 primary tests is chance-level |
| **NHL** | Forecheck pressure × puck-carrier looseness; point-shot allowance × D-men shot appetite | [P] CLA-501, CLA-513 | Forecheck × looseness: walk-forward t −1.8 (shots), reverses on points [P]. Point-shot allowance is a *volume main effect* (z 4.6, walk-forward z 3.2) [P] | Null on 80%+ floors [P] | No new interaction test. CLA-513's D-men SOG volume lead is the only live NHL item, and it is not an interaction |
| **NCAAF** | QB sack-proneness × defence sack rate | [P] CLA-501/502: about 4 as-of games per team; team box has no sacks | — | Kalshi lists no NCAAF player props [P] | **Plan only** (CFBD season pull) |

### Side finding on NBA threes, not a chase effect

On real Kalshi threes legs, the team's own as-of 3PA rate tilts results against the mid: t 3.25. The opponent's allowance does not (t 0.38). But the tilt appears only in legs priced under 85c (t 4.4). It is null at 85c+ (t 0.1), and it falls to t 1.4 when each player-side is counted once (nested ladder rungs inflate it). So it is a mid-ladder volume artefact. It does not help 85%+ legs. [M]

### What this means for winning legs [J]

1. **Protected star floors:** no chase or matchup-stack veto or haircut in any sport. Keep Protected Picks on every Kalshi ticket and `*PROT` on every YES player prop. The rule that separates `*PROT` winners from losers is still price (96c+) [P], not the matchup.
2. **Right-tail breakouts:** nothing. Sub-multiplicative stacking means that hunting "perfect storm" matchups (ace vs whiff-prone lineup, elite pass rush vs a statue QB) *over-forecasts* the tail if the model multiplies the two rates. Be sceptical of model edges built that way.
3. **Independent extreme tail-total boosters:** no new booster. In NCAAB, games with high combined 3PA environments have slightly fatter tails vs the close (over by 15+ points: 16.6% vs 14.3% top vs bottom quintile; under by 15+: 18.3% vs 16.0%). That is not significant. It matches the direction of CLA-513's note [P]. Research-only, and NCAAB stays off live tickets.
4. **Dabble 16-leg accuracy:** no change. Dabble slips stay at exactly 16 legs. There is no matchup-stack filter for K, sack or threes legs.
5. **Combo multiplier efficiency:** no change. Do not swap legs on chase or stack tags. Every chase veto with next-by-ask replacement lowered block all-hit by 1.8 to 2.4 pp in MLB [P].
6. **Pre-bet and post-mortem auditing:** add one lint tag, `MLB_K_HH_STACK`. When our K model's YES probability sits well above the mid on an HH matchup, the gap is most likely the multiplicative-stacking bias (about −0.45 K per start), not an edge. The rest stays post-mortem context only (section 7).

---

## 2. The mechanism, abstracted so it can transfer

MLB-02 (`niche_micro_stats_catalog.md:98`): out-of-zone pitches are Statcast `zone` 11 to 14. Chase = swings ÷ out-of-zone pitches, measured by pitch type against the opposing lineup, and weighted by the expected pitch mix and the projected lineup.

Generic form:
- **I (inducer):** the actor's ability to create a bad decision: the pitcher's chase-induction by pitch type, the defence's sack or turnover forcing, a defence that cedes or forces a shot zone.
- **S (susceptibility):** the opponent's tendency to make that decision: lineup O-swing %, a QB who holds the ball or takes sacks, an offence that loves threes.
- **Claim:** the outcome rate is above the main-effect composition when both are high, i.e. `logit(p) = logit(lg) + z_I + z_S + β·z_I·z_S` with **β > 0**.

The multiplicative or log5 composition (`odds = odds_I · odds_S / odds_lg`) is the null. Books and Kalshi makers already price the main effects. Only β is new information.

**Why β could be negative** (Devon's prior, written before the tests) [J]:
1. **Errors-in-variables:** as-of rates are noisy. Multiplying two noisy, under-shrunk estimates inflates the extremes, so realised stacks fall short.
2. **Adaptation:** a lineup facing a chase-heavy pitcher tightens its zone, and an offence facing an elite pass rush calls quicker throws. Both pull the outcome back toward the mean.
3. **Ceilings on the opportunity:** a dominant matchup shortens the opponent's exposure. A K-prone lineup facing an ace still gets about 3 PA per batter; quick throws cut sack exposure.

---

## 3. Measured tests [M]

All SEs are clustered by date (MLB, NBA, NCAAB) or season-week (NFL). Features are as-of: strictly earlier dates in the current season, shrunk toward the league rate to date. The `z` values are log ratios (rates) or logit differences (shares) against the league rate.

### 3.1 MLB: K and BB interaction, 2023–2025

**Input:** `CLA-525_scripts/mlb_wd.jsonl`. These are starts joined to the starter's as-of K/PA (`k_s`, from CLA-517) and the opponent's as-of K drawn (`kd`, `kdr`, shrunk with 150 pseudo-PA, current season). Filters: the opponent has 300+ earlier PA, the starter has 3+ earlier starts, and `bf_exp` and `k_s` are present. That leaves **11,109 starts** (2023: 3,634; 2024: 3,693; 2025: 3,782).

**Features:**
- `zp = ln(k_s / lgK)`, SD 0.199.
- `zo = ln(kdr)`, SD 0.092.
- `x = zp·zo`. corr(zp, zo) = −0.010, so x is nearly orthogonal to the main effects.
- Outcome: realised K/PA minus the base rate (`p0 = k_s·kdr` for the ratio form, `p5` for log5), conditioned on actual PA.

| Term (outcome = K/PA − log5) | β | SE | t |
|---|---:|---:|---:|
| `zp` (pitcher main) | −0.0411 | 0.0046 | −9.0 |
| `zo` (lineup main) | −0.0353 | 0.0098 | −3.6 |
| **`x` (interaction)** | **−0.166** | 0.050 | **−3.3** |
| `x`, ratio base, 2023 / 2024 / 2025 | −0.233 / −0.305 / −0.141 | | −2.3 / −3.9 / −1.7 |

Both main effects carry about 82 to 84% of their nominal slope, so the as-of rates are under-shrunk. The interaction is negative in every season.

**Sign test.** Same-sign cells (HH + LL, n 1,909) vs opposite-sign cells (HL + LH, n 1,948), as K/PA residual vs log5: **−0.81 pp (±0.21) vs +0.46 pp (±0.24)**, a contrast of −1.27 pp (z about −4.0). The chase hypothesis predicts the reverse.

**3×3 cells.** Cuts: `zp` at ln 0.9 and ln 1.1; `zo` at ln 0.95 and ln 1.05.

| Pitcher \ lineup | Low K-prone | Mid | High K-prone |
|---|---|---|---|
| **Low K pitcher** | +0.35 pp (n 950); floor −0.3 | +1.01 (1,450); floor +1.8 | +1.15 (904); floor −0.2 |
| **Mid** | +0.18 (1,121); floor +1.1 | +0.24 (1,828); floor −0.3 | −0.99 (1,184); floor −0.7 |
| **High K pitcher** | −0.14 (1,044); floor +1.0 | −1.30 (1,669); floor −1.3 | **−1.95 (959); floor −0.9 ± 1.1** |

The first number in each cell is the K/PA residual vs log5 (SE 0.23 to 0.34 pp). "Floor" is the synthetic-floor hit minus the Poisson probability, recalibrated by the pooled shift, in pp (SE 0.7 to 1.1). The floor rung is the highest K count with Poisson P ≥ 0.85 at μ = `bf_exp`·`p0`. It averages 4.19 in HH and 1.61 in LL.

**Floors overall:** 89.4% hit vs 90.4% Poisson.

**Walk-forward on K floors.** Fit β on earlier seasons and apply `p2 = Pois(K ≥ r | bf_exp·(p0 + β·x)) + shift`. Compare with the recalibrated base `p1`.

| Test season | β (train) | n | Brier recal | Brier + interaction | Δ ×1e-4 (SE) | HH floor resid, recal → int |
|---|---:|---:|---:|---:|---:|---|
| 2024 | −0.233 | 3,693 | 0.093971 | 0.093962 | −0.10 (0.80) | −2.0 ± 1.7 → −1.1 (n 383) |
| 2025 | −0.279 | 3,782 | 0.092708 | 0.092699 | −0.09 (0.80) | +0.0 ± 2.0 → +1.0 (n 265) |

**Reading:**
- The per-PA interaction is real and stable, but it is *sub-multiplicative*.
- At the start level it is diluted. Most of the variance in K floors is the leash (batters faced), and an 85% rung sits far down the tail.
- So it is worth nothing on floors against a calibrated base.
- On real 2026 Kalshi legs the mid is calibrated in every cent from 90 to 97, and the box model loses to the mid [P CLA-351]. The interaction only matters for **our own model's** K means, not for the leg probability (the mid).

**BB mirror (wildness × discipline).** The pitcher's as-of BB/PA is rebuilt from the same rows (k = 100 PA). Results:
- Interaction β −0.035 (t −1.5); by season t −1.5, −0.7, −0.4.
- Mains −0.014 (t −4.7) and −0.031 (t −6.0).
- All nine cells are within ±0.8 pp.

**Null.** This agrees with CLA-525: walk drawing persists, but K floors move the wrong way [P].

### 3.2 NFL: sack and INT interaction, 2023 to 2026 week 15

**Input:** nflverse weekly QB rows, regular season (`nfl_qb.jsonl`, 2,522 rows).

**Sample:** starts with 15+ attempts, where the QB has 3+ earlier starts and the defence has 3+ earlier games, and the QB's as-of mean passing yards is at least 150. That leaves **1,408 starts** (2023: 376; 2024: 380; 2025: 367; 2026: 285).

**Features:**
- QB sack rate `sq` and defence sack rate `sd` (shrunk with 100 dropbacks).
- INT rates `iq` and `id` (shrunk with 150 attempts).
- `z = ln(rate / league)`: SD 0.245 (QB sack) and 0.195 (defence sack).

| Outcome | QB main β (t) | Defence main β (t) | Interaction β (t) | By season (t) |
|---|---|---|---|---|
| Sacks per dropback − `sq·sd/lg` | −0.013 (−2.6) | −0.050 (−7.3) | **−0.036 (−1.4)** | −1.1, −1.0, +0.1, −1.1 |
| INT per attempt − `iq·id/lg` | −0.016 (−5.3) | −0.012 (−5.2) | **−0.006 (−0.7)** | +2.4, −1.2, −1.6, +0.4 |
| Passing yards − as-of mean | — | −15.6 yd per unit zo (−2.0) | sack x: −8 (−0.2); INT x: +15 (+0.8) | — |

**Reading:**
- QB sack-proneness carries about 80% of its nominal slope. The defence sack rate carries only about 27%, consistent with CLA-501/502's "defence trait priced or non-persistent" finding [P].
- The interaction is negative and not significant, the same sub-multiplicative sign as MLB.
- The only leg-relevant signal is the defence's main effect on passing yards (−3 yd per SD). That is far below a floor rung's cushion.

**Cells** (zq/zd cut at ±0.15): passing yards vs as-of mean, and the "half-floor" miss rate (yards under half the as-of mean).

| QB sack-prone \ Defence sack rate | Low | Mid | High |
|---|---|---|---|
| Low | +3.6 yd; 0.9% (n 106) | +2.5; 4.5% (290) | −7.6; 3.2% (93) |
| Mid | −5.5; 5.9% (135) | −1.1; 4.1% (364) | −1.0; 6.1% (131) |
| High | +15.5; 1.2% (81) | −0.5; 6.0% (168) | **−0.2; 10.0% (40)** |

The HH half-floor miss rate is 10.0% ± 4.2 vs 4.3% ± 0.6 for the rest (z about 1.35, n 40). It is a **watch item**: a QB passing-yards floor with both a sack-prone QB and an elite pass rush. It is not a rule. Mean yards in HH are unchanged (−0.2), so the effect, if real, lives only in the tail.

### 3.3 NCAAB: 3PA-share chase analog vs closing totals

**Input:** `CLA-520_scripts/ncaab_tg.jsonl` (ESPN team box) joined to the DraftKings close in `CLA-044_scripts/analysis_2027.jsonl`.

**Sample:** **3,162 team-sides** (both teams with 4+ as-of games, Nov 14 to Dec 24) and **1,472 lined, non-OT games**.

**Features:**
- `zo` = logit of the offence's as-of 3PA/FGA minus the league logit, SD 0.168.
- `zd` = logit of the opponent's 3PA/FGA allowed minus the league logit, SD 0.147.
- k = 200 FGA.

**Results:**
- Mains on the 3PA-share residual: offence +0.018 (t +2.0; carries slightly *more* than its shrunk value). Defence −0.042 (t −3.8; carries about 82%).
- **Interaction −0.045 (t −0.9)**: November −1.3, December −0.0.
- Total vs close, using game-level `X = Σ zo·zd` and `M = Σ (zo + zd)`:
  - signed miss on X: t −0.1
  - \|miss\| on X: t 1.25
  - \|miss\| on M: t 0.6
  - P(over by 15+) on M: t 0.7
  - P(under by 15+) on M: t −0.0
  - by month: \|miss\| on M Nov t −0.9, Dec t +1.5
- Quintiles of M, top vs bottom: \|miss\| 12.5 vs 11.8 points; over by 15+ 16.6% vs 14.3%; under by 15+ 18.3% vs 16.0%. Base rates are 15.4% and 17.9%.

**Null.** The weak "high-3PA games have fatter tails" direction matches CLA-513 [P]. It is not significant here.

### 3.4 NBA: 3PA-share analog, and real Kalshi legs

**Input:** 344 ESPN 2026-27 summaries before Dec 27 PT. 281 games (562 sides) pass the gate of 4+ as-of games on both sides.

**Features:** SD `zo` 0.151, SD `zd` 0.098.

**Results:**
- Mains: offence +0.039 (t 2.5; under-shrunk), defence −0.075 (t −3.0; about 69% carries).
- **Interaction +0.29 (t +2.28)**: October −1.6 (n 42), November +0.9, December +2.2.
- Size: 1 SD of x is about 0.015, which is about 0.4 pp of 3PA share, or about 0.4 3PA per team-game. That is negligible for player legs.

**Legs.** The tags were joined to `CLA-501_scripts/nba_legs501.jsonl`: graded Kalshi NBA legs, Dec 3 to 25, 15 dates, mid = (bid + ask)/2. 11,685 legs matched; 2,780 are threes legs and 2,798 are points legs. The side-signed feature is `dir·x` (dir = +1 YES, −1 NO).

| Test (outcome = hit − mid) | β | t | n |
|---|---:|---:|---:|
| Threes, interaction `dir·x` | +0.22 | 0.34 | 2,780 |
| Points, interaction | +0.51 | 0.74 | 2,798 |
| Threes, main `dir·(zo+zd)` | +0.096 | 3.57 | 2,780 |
| … own offence only `dir·zo` | +0.106 | 3.25 | |
| … opponent allowance only `dir·zd` | +0.027 | 0.38 | |
| … first half (Dec 3–13) / second half (Dec 14–25) | +0.126 / +0.055 | 3.42 / 1.41 | 1,585 / 1,195 |
| … YES / NO | +0.124 / +0.082 | 2.59 / 2.15 | 860 / 1,920 |
| … mid < 85c / **mid ≥ 85c** | +0.163 / **+0.004** | 4.43 / **0.11** | 1,544 / 1,236 |
| … one leg per player-side-date (safest rung) | +0.045 | 1.37 | 1,634 |

**Reading:**
- The chase interaction is null on legs.
- The main-effect tilt comes from the team's own 3PA volume. It is concentrated in mid-ladder rungs and inflated by counting nested rungs. It is null at 85c+ and halves out of sample.
- It adds nothing for 85%+ leg selection.
- The 85c+ YES threes legs as a whole ran +3.4 ± 1.4 pp over the mid (n 254). That holds in both the top and bottom feature terciles (+5.1 and +4.5), so it is general, not feature-driven. It matches CLA-326's "rung-1 threes floors hit at the ask" [P]. I note it only; it is not this brief's topic.

### 3.5 NHL and NCAAF (cited, no new test)

**NHL [P]:**
- CLA-501: forecheck pressure × puck-carrier looseness (D-zone giveaways, O-zone takeaways), 600 games. The walk-forward gain on shots floors is t −1.8. The +10.4 pp points mirror cell reverses walk-forward (t +0.6). Real Kalshi points legs are null.
- CLA-513: opponent point-shot allowance × D-men shot appetite. It is real but works as a *volume* main effect (D-men SOG +0.14 per SD vs the production pmf, z 4.6, walk-forward z 3.2). It is null on 80%+ floors.
- The NHL "chase" analog would be shooters who fire low-danger attempts into a shot-blocking or perimeter-forcing scheme. That is the blocked-share family (CLA-507/520/521), where blocked share beats the production SOG model but legs are priced [P]. I did not re-run any of it.

**NCAAF [P]:** about 4 as-of games per team from 311 ESPN summaries, and the team box has no sacks (CLA-501). Kalshi lists no NCAAF player props (CLA-513). The test needs a CFBD season pull (section 4).

---

## 4. Per-sport analog, data, expected effect and test plan

| Sport | Analog | Data on disk | Missing | Expected effect on leg hit probability [J] | Test plan |
|---|---|---|---|---|---|
| **MLB** | (a) Pitch-type chase rate × lineup O-swing by pitch family (the original). (b) Outcome twin: K/PA × lineup K drawn (tested). (c) Mirror: zone rate × lineup Z-swing / walk drawing | `CLA-525_scripts/mlb_wd.jsonl` (2023–25 starts), `CLA-256_scripts/k_legs_2026.jsonl` (28,034 Kalshi K legs, spent), one Statcast day (`research/mlb_specialist/samples/sc.csv`) | Multi-season pitch-level Statcast with `zone`, `description`, `pitch_type`, `stand`, `p_throws` | (b) measured: −1.95 pp K/PA in HH, under 1 pp on floors. (a) should be smaller still, because chase is one input to K | **Spring 2027:** pull Statcast 2024–2026 (free; not from this runner, since network is withheld here). Rebuild (a) by pitch family with lineup weights, and test β on per-PA K and on floors vs a 2027 forward mid. Pre-register β > 0 as the hypothesis; the prior is β < 0 |
| **NFL** | Defence sack/INT forcing × QB sack/INT proneness | `nfl_qb.jsonl` (2023–26 wk 15), nflverse weekly | Pressure and time-to-throw (PFF snapshot leaks [P CLA-118]) | Passing-yard floors: defence main −3 yd/SD; HH tail watch (10% vs 4.3% half-floor miss, n 40) | Forward 2027 season (and 2026 weeks 16–18 after Blaine unseals them): log HH tags on every QB yards leg and compare the HH miss rate vs the mid. Needs 150+ HH legs |
| **NCAAF** | Same as NFL | 311 ESPN summaries, no team sacks | CFBD season data (sacks, havoc) | Unknown; no Kalshi player props | CFBD pull for 2024–2026; as-of rates by week; game-total tails only |
| **NBA** | Defence 3PA allowance × offence 3PA appetite; forced-TO × handler [P CLA-501] | `nba_tg537.jsonl`, `nba_legs501.jsonl` (11,685 graded legs) | Tracking (contest/openness) | Interaction null on legs; team-volume tilt only below 85c | None beyond the shadow log. Re-check β sign over Jan–Feb 2027 (forward). Retire if t < 2 |
| **NCAAB** | Same as NBA | `ncaab_3pa537.jsonl` + DK close | — | Null on totals; weak fat-tail direction | Shadow only, research-only (excluded from live tickets) |
| **NHL** | Forecheck × looseness [P]; perimeter-forcing × shot appetite [P] | CLA-501, 513, 520 extracts | — | Volume main effects only (D-men SOG) | No new test; CLA-513's lead stays the NHL item |

---

## 5. Exact feature definitions and thresholds

| Feature | Definition | Shrink k | Gate |
|---|---|---|---|
| `mlb.zp` | ln(as-of starter K/PA ÷ league K/PA to date) | CLA-517 `k_s` | Starter 3+ earlier starts |
| `mlb.zo` | ln(opponent as-of K/PA drawn ÷ league) | 150 PA | Opponent 300+ earlier PA |
| `mlb.x` | `zp · zo` | — | — |
| `mlb.cell` | HH if zp ≥ ln 1.1 and zo ≥ ln 1.05; LL if zp ≤ ln 0.9 and zo ≤ ln 0.95; HL/LH mixed | — | — |
| `MLB_K_HH_STACK` (lint) | `cell == HH` **and** (model K-floor p − Kalshi mid) ≥ 0.03 | — | Kalshi K leg with a pre-bet mid |
| `nfl.zq`, `nfl.zd` | ln(as-of QB sacks/dropback ÷ league), ln(defence sacks forced/dropback ÷ league) | 100 dropbacks | QB 3+ starts with 15+ attempts; defence 3+ games |
| `NFL_SACK_HH_WATCH` | zq ≥ 0.15 and zd ≥ 0.15 on a QB passing-yards leg | — | QB as-of mean ≥ 150 yd |
| `bb.zo`, `bb.zd` | logit(as-of team 3PA/FGA) − logit(league); logit(opponent 3PA/FGA allowed) − logit(league) | 200 FGA | 4+ games each |
| `bb.x` | `zo · zd` | — | — |

All features use strictly earlier dates in the current season. League rates are to date, with fallbacks: K 0.225, sack 0.068, INT 0.023, NBA 3PA 0.42, NCAAB 3PA 0.39.

---

## 6. Expected effect, stated for the pricing layer [J]

- **Leg probability = Kalshi mid** [P CLA-274/351]. No interaction moves it on 85c+ legs in any sport (MLB floors walk-forward, NBA threes ≥85c t 0.11).
- **Model layer:** if our K model composes the pitcher and lineup rates multiplicatively (as CLA-166's twin and the CLA-525 `mu2` both do), it over-forecasts HH stacks by about 2 pp per PA (about 0.45 K per start) and under-forecasts LH. Fix: shrink both inputs harder, or add β·x with β ≈ −0.17 against log5. **Expected leg-level gain: none against the mid**, since the mid already beats the box model. The gain is fewer false "model edge" flags in pre-bet audits.
- **Second-order book reaction:** books set K props from a projection that is effectively regularised, so they do not show the multiplicative over-forecast [J]. Kalshi K ladders track the books (mid calibrated per cent [P]). A naive maker who multiplies rates would be *rich* on HH YES rungs, the opposite of what a chase hunter expects. That makes it a NO-ceiling idea, but NO ceilings already run 2 pp under the ask [P CLA-351], so there is no net edge.

---

## 7. Prototype and shadow output

**Prototype:** `CLA-537_scripts/cla537_matchup_interaction.py`. It was **never executed**, because `python3` needs approval in this runner. It mirrors the jq stages:
- `mlb_rows(starts)` → `MLB_K_HH_STACK`
- `nfl_rows(qb_weeks)` → `NFL_SACK_HH_WATCH` (week-ordered as-of, emits before it updates)
- `bball_3pa_rows(games, sport)` for NBA and NCAAB
- an atomic JSONL writer

Before anyone relies on it, port the jq outputs into tests as goldens (`out_mlb2.json` cells, `out_nfl.json` cells, `out_nba.json` β).

**Shadow schema `cla537.matchup_interaction.v1`** (one row per actor-game):

```json
{"schema": "cla537.matchup_interaction.v1", "sport": "MLB", "slate_date": "2027-04-02",
 "game_id": "778899", "actor": "pitcher_id", "opponent": "team_id",
 "z_inducer": 0.21, "z_susceptible": 0.07, "x": 0.0147, "cell": "HH",
 "n_prior_actor": 3, "n_prior_opp": 420, "base_rate_mult": 0.271,
 "implied_adj": -0.0024, "action": "none", "tag": "MLB_K_HH_STACK",
 "notes": "HH stacks over-forecast K/PA by about 2 pp vs log5 (2023-25); floors null"}
```

The fields are filled from the formulas in section 5. `action` is always `"none"` in v1. Post-mortem use: join to graded legs by `game_id` and actor, and report the miss share by `cell` against the leg share. Prior evidence says chase-consistent misses equal their leg share [P CLA-445].

**Pseudocode for the pre-bet lint** (audit context only, never a veto):

```
for leg in candidate_legs:
    if leg.sport == "MLB" and leg.market == "strikeouts" and leg.side == "yes":
        row = shadow[(leg.game_id, leg.pitcher)]
        if row.cell == "HH" and leg.model_p - leg.mid >= 0.03:
            audit.append(("MLB_K_HH_STACK", leg.ticker,
                          "model edge likely multiplicative stacking; use mid"))
    if leg.sport == "NFL" and leg.market == "passing_yards" and leg.side == "yes":
        if shadow[(leg.game_id, leg.qb)].cell == "HH":
            audit.append(("NFL_SACK_HH_WATCH", leg.ticker, "watch only"))
# no leg is removed, re-priced or swapped on these tags
```

---

## 8. Promotion criteria (all must hold; none is met today)

1. A **forward** test on legs dated after the sealed holdout, with legs at 85c+, one leg per player-side per date (safest rung), and outcome = hit − mid. It needs **t ≥ 3.0** with SEs clustered by date.
2. The same sign in each half of the forward window, and in at least two seasons (MLB, NFL) or two months (NBA).
3. A **Brier improvement** against the recalibrated mid with a paired, date-clustered SE, and a 95% interval that excludes zero.
4. The ticket-level replay must not lower block all-hit. This replays tagged-leg removal with next-by-mid replacement, under the per-game and per-entity caps and the rule to switch players rather than move to a tighter rung.
5. Every version counted in the multiple-testing ledger (section 9), with one untouched holdout, and **Blaine has seen it and said yes**. Protected Picks stays on, and `*PROT` stays on every YES player prop, regardless.

**Retirement rule:** if the 2027 MLB pitch-level rebuild gives β ≤ 0, or forward t < 2, retire MLB-02 and its cross-sport family in `hypothesis_families.jsonl` (owner action; I did not edit that file).

---

## 9. Maya's red team and the multiple-testing ledger

**Ledger for this brief:** 14 primary tests.
- MLB: K interaction, BB interaction, K-floor walk-forward (2 folds counted as 1).
- NFL: sack interaction, INT interaction, passing-yard interaction (sack and INT), HH half-floor cell.
- NCAAB: share interaction, signed total, \|total\|, over tail, under tail.
- NBA: share interaction, threes-leg interaction, points-leg interaction.

Also 1 unplanned NBA main-effect test with 9 robustness splits. **Family-wise:** with 14 tests, the Bonferroni 5% bar is about |t| 2.9. Only the MLB interaction clears it (|t| 3.3), and it has the wrong sign for the hypothesis. The NBA t 2.28 does not clear it.

**Maya's attacks:**
1. *"The MLB negative β is just under-shrinkage of the main effects."* Partly. Both mains are negative, so the inputs are over-dispersed. But x is nearly orthogonal to them (corr(zp, zo) = −0.01), and the same-sign vs opposite-sign contrast (−1.27 pp) cannot come from main effects alone. Either way, the conclusion for legs is the same: no edge.
2. *"Conditioning on actual PA is look-ahead."* For the per-PA mechanism, yes, and that is deliberate: it isolates the rate. The floor tests use `bf_exp` (pre-game) and are null.
3. *"Synthetic Poisson floors are not Kalshi legs."* True. The real 2026 Kalshi K legs were tested four times with chase directly and are spent [P]. The 2027 forward test is the only clean test left.
4. *"The NBA leg main effect at t 3.6 should be a lead."* No. The opponent half is null (t 0.4). The effect is concentrated below 85c, halves out of sample, and falls to t 1.4 when each player-side is counted once. It has 15 dates. It is also the CLA-142/232/327/421 family, which was rejected four times [P].
5. *"NFL n 40 HH."* Agreed: 4 misses. It is a watch item with no rule.
6. *Leakage:* every feature uses strictly earlier dates. The NFL 2026 data is cut at week 15. NBA is before Dec 27 PT. NCAAB ends Dec 24. The NBA legs run Dec 3 to 25.
7. *Proxy-price trap:* NBA legs use the mid (bid + ask)/2, not `cp` or the ask. MLB uses no prices.
8. *Fee bug:* not applicable, since no EV is claimed.

---

## 10. Sora's exploration and contrarian notes

These are proposed lines for `research/alpha_scanner/EXPLORATION_LOG.md` and `research/dreamer/CONTRARIAN_BACKLOG.md`. This brief is limited to its report and scripts, so the owner should copy them in.

**Exploration log (CLA-537):**
- **Dead end:** "inducer × susceptibility" is sub-multiplicative wherever it is measurable (MLB t −3.3, NFL sacks t −1.4, NCAAB t −0.9). Matchup stacking over-forecasts.
- **Testable, sent to Maya:** a K-projection fix with harder shrinkage, or β ≈ −0.17 against log5. Expected gain is fewer false model-edge flags, not leg EV.
- **Watch:** NFL QB-yards HH half-floor miss rate of 10% (n 40). Pre-register the forward count.
- **Note:** NBA 85c+ YES threes legs run +3.4 pp over the mid regardless of matchup (n 254, Dec 3–25), consistent with CLA-326. Not new.

**Contrarian hypotheses (Sora, cross-domain):**
1. **Regularisation arbitrage (statistics):** any counterparty that composes two noisy rates multiplicatively is rich on extreme stacks. Look for Kalshi *RFQ* combo quotes on two-trait stacks (for example, ace K YES plus opposing-team under) priced off a product of rates. Research only. Workers may not send RFQs [P GB-145]. Analyse existing logged quotes only.
2. **Adaptation as a hazard process (game theory):** if lineups adapt within a game to a chase-heavy pitcher, the chase surplus should decay by times through the order. Test on the 2027 Statcast pull: chase rate by TTO × pitcher chase tier. If it decays, the "chase" signal belongs to first-five-innings markets, not full-game K.
3. **Inverse stack (mirror):** the LH cell (weak-K pitcher vs K-prone lineup) runs +1.15 pp K/PA *above* log5. Pre-register it as a 2027 forward check on low-rung K YES for bad pitchers facing whiff-heavy lineups. Low prior; mid-priced legs only.

---

## 11. EE² expansion (compressed)

- **Horizontal:** all six sports are covered above. Periods: MLB F5 is the natural home for any chase signal (hypothesis 2); NBA/NCAAB 1H shows no difference in mechanism. Formats: Kalshi `*PROT` ladders, Dabble 16s and rollover ladders get no change.
- **Vertical:** data (Statcast pull needed) → simulation (fix the multiplicative composition) → calibration (mid stays the anchor) → RFQ (regularisation arbitrage, analysis only) → audit (`MLB_K_HH_STACK` lint).
- **Mirror:** tested: BB discipline (null), LH cell (+1.15 pp, forward-only).
- **Second-order book reaction:** section 6.
- **Automation:** the shadow writer runs on each slate in 2027 with no Grok usage. A monthly forward β report is promoted only under section 8.

---

## 12. Reproducibility and safety

- All programs are in `CLA-537_scripts/README.md`. Inputs are existing extracts: `CLA-525_scripts/mlb_wd.jsonl`, `CLA-520_scripts/ncaab_tg.jsonl`, `CLA-044_scripts/analysis_2027.jsonl`, `CLA-501_scripts/nba_legs501.jsonl`, plus the nflverse weekly CSVs and ESPN NBA summaries.
- `out_mlb.json` has broken clustered SEs from a helper bug. `out_mlb2.json` supersedes it; the t-stats in `out_mlb.json` came from the correct OLS helper.
- I opened no SQLite database, no `-wal`/`-shm` file, no production code and no network source. I placed nothing and sent no RFQs. I committed nothing.

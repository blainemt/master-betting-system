# CLA-611 — Live and sharp-market integration: opponent free-throw drawing and CTG usage (catalog NBA-10)

Claude Architect, Worker 6. Written 2026-12-28, 04:57–05:35 PT. Research and spec only.

**Safety statement.** No SQLite database (`master.db`, `pm.db`, `snapshots.db`, any `-wal`/`-shm`) was opened. No production code was edited, no bet or RFQ was placed or created, no daemon was touched, nothing was committed or pushed, and no secret was read or printed. Inputs are JSON/JSONL files under `research/` and `data/raw/nba_v2/summary/`. No outcome for a game on or after 2026-12-27 was opened: the newest halftime wall-clock in the extracts is `2026-12-26T04:44Z` (the Dec 25 Pacific slate), and graded legs end on Dec 25. Every analysis ran as inline `jq`, because `python3` is refused in this runner. The Python gate under `CLA-611_scripts/` has **never been executed**.

---

## 0. Answer first

1. **The last Kalshi mid already prices opponent free-throw allowance, player FT dependence, and usage.** On 3,185 tight-quote (width ≤ 5c) graded NBA points legs (Dec 3–25, 109 games), every pre-game FT/usage bucket sits within 2.5 pp of the mid, with game-clustered SE of 1.3–2.7 pp. This matches CLA-147, CLA-237, CLA-438 and CLA-530. The family stays closed as a probability shifter.
2. **Sharp steam combined with FT features gives no promotable lead.** Of about 30 steam × FT cells, two reach |z| ≥ 2.3, which is about what chance produces at that many tests. Neither passes walk-forward (t 0.22 and 1.89). The best one, a Kalshi NO move of +2c or more on a player facing a stingy-FT opponent, applies to NO ceilings, which are banned on live Kalshi tickets anyway.
3. **Injury news: vacated points do not flow away from FT-dependent scorers.** In box scores (3,051 rotation player-games), when a team loses 15+ as-of points, its FT-dependent players gain **+2.45 ± 0.67 points** with flat FTA. FT-light players gain +1.39 ± 0.33 points and +0.54 ± 0.15 FTA. The leg-level cell that suggested the opposite (YES −7.4 ± 6.0) fails walk-forward (train −2.5 pp, test −15.5 pp on 24 legs), so it is noise. Rule: re-quote after news, never shift p on an FT story.
4. **Live: the first-half whistle does not carry into the second half.** A player's first-half FTA surprise predicts **+0.015 ± 0.024** second-half FTA per extra attempt. Opponent first-half team fouls (the bonus state) give −0.019 ± 0.014, and team first-half FTA gives −0.021 ± 0.047 (538 team-games). The only live signal is first-half *points* surprise, at **+0.106 ± 0.021** second-half points per point (z 5.0). Adding FT terms to a halftime re-price **worsens** out-of-sample Brier (Dec 15–25 test, 1,056 legs, 40 games; gain t −0.45, −0.88, −0.67).
5. **Tail totals: no FT-environment booster.** The combined pre-game FT environment of both teams moves the game total residual by +1.75 ± 4.54 points per log unit. One SD of the environment (0.26) is worth about 0.5 points, across 220 games.
6. **Post-mortem: FT shortfall is a symptom, not a cause.** Of 191 missed YES points legs, the FT-attempt shortfall alone would have covered the gap in only 18 (9.4%). Misses average 1.91 FTA against 3.26 expected, together with points of 6.9 against 14.7 expected and 69 misses that were 5+ minutes short. CLA-237's exact split found no FT-caused floor misses at all.
7. **Two weak, repeat-signed vetoes are worth shadow logging only:**
   - **V1:** high-usage (as-of usage twin ≥ 0.25) points YES at 90c+: 84.7% hit against a 91.7 mid (n 59, −6.9 ± 4.4). CLA-237 found 83.5% against 91.1 on overlapping December legs, so the two results are **not independent**.
   - **V2:** quotes older than 6 hours: YES −5.0 ± 4.6 pp (n 110), NO −2.3 ± 3.3.

   Neither result meets the promotion bar.

**Bottom line for live tickets:** none of this changes a leg's probability, and nothing is promoted. The value is operational: a timing and staleness gate, a "do not reprice on FT narrative" rule, and a shadow logger with fixed criteria (§7–§9).

---

## 1. Inputs and joins

| File (all under `research/claude_architect/reports/`) | Rows | Role |
|---|---:|---|
| `CLA-114_scripts/ft.jsonl` | 97,445 tracker quotes (all markets) | Kalshi NBA quote time series: ask, bid, time, tip, injury label |
| `CLA-147_scripts/legs147x.jsonl` | 13,215 + 376 | Graded legs with as-of FT features `f` (`dfl`, `dep`, `pf36`, `usg`, …) |
| `CLA-147_scripts/g147.jsonl` | 344 games | Box scores with FTA/FTM/PF |
| `CLA-147_scripts/feat147.jsonl` | 688 team-games + players | As-of team FT blocks and DraftKings close total (`ln`) |
| `CLA-113_scripts/games_nba.jsonl` | DK open/close total and spread | Sharp-book steam |
| `CLA-114_scripts/ev.jsonl` | ESPN injury status events with first-seen stamps | Injury news timing |
| `CLA-033_scripts/pq_2026_27.jsonl` | per player-quarter fouls | Own first-half fouls |
| `data/raw/nba_v2/summary/4019*.json` | 344 ESPN summaries | Play-by-play, used to build per-quarter FT and points |

**New extracts (`CLA-611_scripts/`):**

| File | Rows | Content |
|---|---:|---|
| `hq611.jsonl` | 344 games | Per player per quarter (Q1–Q4, OT): points, FTA, FTM. Per team per quarter: non-offensive, non-technical fouls and FTA. Halftime and end-of-Q3 wall-clock. **Validated against the box score:** points equal on 6,715 of 6,717 player-games, FTA on 6,715, FTM on 6,717; FTA totals 16,889 = 16,889 |
| `mv611.jsonl` | 6,568 | One row per Kalshi points contract-side: last pre-tip mid `ml`, ask `al`, width `wl`, minutes before tip `tl`, first quote inside T−6h (`me`, `te`) |
| `j611.jsonl` | 3,470 | `mv611` joined to `legs147x` panel legs (game + letters-only name + rung + side). `ask147 == al` on 3,470 of 3,470, so the graded ask is the last tracker quote |
| `j611b.jsonl` | 3,470 | Adds teammate Out news: `nout`, `outpts`/`outfta` (as-of means of absent teammates, from games strictly before the slate), `out_pre_q` (stamped before the last quote), `out_lag` (minutes from stamp to last quote) |
| `pg611.jsonl` | 5,221 | Player-game halftime table: as-of means (5+ prior games), h1/h2 points and FTA, own first-half PF, opponent first-half team fouls `of1`, own team FTA by half |
| `ht_wf611.json` | 1 | Halftime walk-forward output |

Leg counts: 2,269 NO and 1,201 YES legs; 3,347 carry features; 3,185 have features and width ≤ 5c (2,083 NO, 1,102 YES). Of the 3,470 joined legs, 1,306 have at least one confirmed teammate Out and 767 have `outpts ≥ 15`.

**Leakage controls.**
- All `f` features are as-of (CLA-147 strictly-earlier blocks).
- The leak arms `usgv` and season sums are **not** used.
- Absent-player means come from games strictly before the slate date.
- Out events are kept only if stamped before tip. Realised minutes = 0 is used only to drop Out stamps that did not hold (the same convention as CLA-602). A live implementation must use the status at evaluation time.
- Halftime features use first-half events only.
- Walk-forward: train Dec 3–14, test Dec 15–25.

---

## 2. Baseline: the last Kalshi mid is the leg probability

Tight legs (width ≤ 5c, with features):

| Side | n | Brier (mid) | Brier (ask) | 70–85c mid / hit | 85–90 | 90–95 | 95+ |
|---|---:|---:|---:|---|---|---|---|
| NO | 2,083 | 0.13512 | 0.13526 | 78.0 / 78.1 (859) | 87.5 / 87.2 (453) | 92.3 / 91.9 (419) | 95.9 / 96.4 (139) |
| YES | 1,102 | 0.16098 | 0.16118 | 77.6 / 75.7 (756) | 87.4 / 90.1 (203) | 91.7 / 88.5 (104) | 1 leg |

Overall, NO hits 82.5 against an 82.6 mid (−0.1 ± 0.8 pp). YES hits 78.8 against 80.3 (−1.5 ± 1.3). At 90c+, YES hits 88.6 against 91.7 (−3.2 ± 3.0, n 105). That 90c+ YES shortfall matches the house finding that *PROT YES needs 96c+ before it holds the ask (CLA-276/296). It is a price-level effect, not an FT effect.

---

## 3. Pre-game FT and usage features against the mid

Buckets:
- Opponent allowance `dfl` (log of opponent FTA/FGA allowed over league, as-of): stingy ≤ −0.08, soft ≥ +0.08.
- FT dependence `dep` (FTM share of points / 0.17): FT-dependent ≥ 1.3, FT-light ≤ 0.7.
- Usage twin `usg`: high ≥ 0.25, low ≤ 0.18.

Residual = hit − last mid on the leg's own side, in pp, ± game-clustered SE.

| Cell | NO n / resid | YES n / resid |
|---|---|---|
| stingy opp | 623 / +1.9 ± 1.5 | 319 / −2.4 ± 2.6 |
| soft opp | 446 / −1.2 ± 1.6 | 234 / +1.9 ± 2.9 |
| stingy, mid ≥ 85c | 304 / +1.9 ± 1.4 | 82 / +1.5 ± 3.1 |
| soft, mid ≥ 85c | 216 / +0.8 ± 1.4 | 65 / −0.8 ± 4.4 |
| FT-dependent | 413 / 0.0 ± 2.5 | 263 / +1.0 ± 2.7 |
| FT-light | 633 / +0.7 ± 1.6 | 269 / −3.0 ± 2.7 |
| high usage | 425 / +1.1 ± 2.6 | 347 / −3.3 ± 2.5 |
| low usage | 813 / +1.5 ± 1.3 | 302 / −2.8 ± 2.2 |
| soft opp × FT-dependent | 86 / −3.5 ± 4.8 | 55 / −3.6 ± 7.6 |
| stingy opp × FT-dependent | 120 / −1.9 ± 4.5 | 75 / +0.6 ± 5.2 |
| YES ≥ 85c, FT-dependent | — | 100 / +3.1 ± 2.9 |
| YES ≥ 90c, high usage | — | 59 / **−6.9 ± 4.4** |
| YES ≥ 90c, other | — | 46 / +1.7 ± 3.6 |

Nothing reaches |z| 2. The signs at the two extremes disagree: soft opponents help YES but hurt NO under "soft × FT-dependent", so no single FT story fits. **"Usage stabilises floors" is false again:** high-usage 90c+ YES floors run 7 pp under the mid. This repeats CLA-237 on overlapping legs, so treat it as one observation and not two.

---

## 4. Sharp-market steam

### 4.1 Kalshi steam (last mid minus first mid inside T−6h)

| Cell | NO n / resid | YES n / resid |
|---|---|---|
| down ≥ 2c | 129 / +0.5 ± 4.0 | 76 / +2.2 ± 3.8 |
| flat | 1,677 / +0.1 ± 0.9 | 864 / −1.2 ± 1.5 |
| up ≥ 2c | 191 / −1.3 ± 3.4 | 71 / −2.7 ± 4.4 |
| up ≥ 2c × stingy opp | 54 / **+10.8 ± 4.6** | 11 / +2.4 ± 11.4 |
| up ≥ 2c × mid band | 81 / −8.2 ± 5.2 | 46 / +0.1 ± 4.5 |
| down ≥ 2c × stingy | 32 / +7.1 ± 7.0 | 12 / −3.5 ± 10.8 |

Moves pass through one for one (CLA-113 found the same). The NO-up-on-stingy cell (z 2.3) is the strongest cell here. Its neighbour, the same move on mid-band opponents, has the opposite sign (−8.2). **Walk-forward (L3):** the train set holds only 18 flagged legs (+7.2 pp raw), shrunk to a +1.1 pp shift. The test residual is +12.6 pp on 36 legs, with Brier gain t **1.89**. That is below 3.0, the train sample is tiny, and the cell is a NO ceiling. **Shadow only.**

### 4.2 DraftKings total steam (close minus open, about 29 games with an open)

| Cell | NO n / resid | YES n / resid |
|---|---|---|
| total up ≥ 2 | 564 / +0.9 ± 1.5 | 292 / −0.3 ± 2.4 |
| total down ≥ 2 | 517 / +0.4 ± 1.8 | 295 / −3.5 ± 2.2 |
| total up ≥ 2 × FT-dependent | 106 / **−12.4 ± 5.1** | 65 / +3.5 ± 5.0 |
| total down ≥ 2 × FT-dependent | 111 / +3.9 ± 3.8 | 70 / −0.4 ± 6.1 |
| total up × soft opp | 139 / +0.5 ± 2.1 | 66 / −1.4 ± 5.2 |
| total down × stingy opp | 136 / +2.9 ± 3.1 | 75 / −3.4 ± 5.1 |

The story behind "total steams up, FT-dependent scorer's ceiling breaks" is coherent, and the mirror YES cell has the right sign. **Walk-forward (L1):**
- NO side: train −17.2 pp raw on 64 legs, shrunk to −6.7. Test −5.0 pp on 42 legs, Brier gain t **0.22**.
- YES mirror: train +10.4 shrunk to +2.8. Test **−5.6**, so the sign flips; t −0.95.

**Rejected.** It is a 29-game, few-cluster artefact.

---

## 5. Injury news

### 5.1 Leg level (confirmed teammate Out, stamped before tip)

| Cell | NO n / resid | YES n / resid |
|---|---|---|
| no teammate out | 1,303 / −0.2 ± 1.0 | 676 / −1.9 ± 1.7 |
| out points ≥ 15 | 454 / −0.9 ± 2.3 | 235 / −1.9 ± 2.9 |
| out ≥ 15 × FT-dependent | 110 / +5.0 ± 4.1 | 64 / −7.4 ± 6.0 |
| out ≥ 15 × FT-light | 344 / −2.8 ± 2.4 | 171 / +0.1 ± 2.9 |
| out FTA ≥ 4 × FT-dependent | 94 / +5.3 ± 4.0 | 57 / −3.4 ± 6.4 |
| out stamped after last quote | 53 / −4.0 ± 7.0 | 20 / +1.7 ± 5.8 |
| out lag < 60 min before last quote | 243 / −0.8 ± 2.9 | 133 / +3.0 ± 3.9 |
| out ≥ 15, mid ≥ 90c | 99 / 0.0 ± 2.5 | 27 / +4.4 ± 3.7 |

**Walk-forward (L2):**
- YES, out ≥ 15 × FT-dependent: train −2.5 (n 40), shift −0.7. Test −15.5 on 24 legs, gain t 1.52. The train and test effects are an order of magnitude apart, so the model is not stable.
- NO mirror: t 0.16.

### 5.2 Box mechanism (3,051 rotation player-games, as-of means from 5+ prior games)

Absence here means the player played 20+ minutes in the team's previous game and is not in today's box.

| Cell | n (games) | Δpts | ΔFTA | Δmin |
|---|---|---|---|---|
| no absence | 2,195 (223) | −0.14 ± 0.13 | −0.11 ± 0.06 | −0.23 |
| out pts ≥ 15 | 411 (68) | **+1.61 ± 0.31** | +0.43 ± 0.12 | +1.98 |
| … FT-dependent | 85 (51) | **+2.45 ± 0.67** | +0.02 ± 0.29 | +2.09 |
| … FT-light | 326 (68) | +1.39 ± 0.33 | +0.54 ± 0.15 | +1.95 |
| no absence, FT-dependent | 427 (188) | +0.03 ± 0.33 | −0.66 ± 0.16 | −0.44 |
| out FTA ≥ 4 × FT-dependent | 62 (43) | +2.85 ± 0.90 | −0.08 ± 0.35 | +1.70 |
| out FTA ≥ 4 × FT-light | 265 (60) | +1.34 ± 0.38 | +0.59 ± 0.18 | +1.61 |

**Reading.** FT dependence regresses to the mean: FT-dependent players lose 0.66 FTA against their own as-of mean even with no news. Against that drift, a 15-point vacancy adds about +0.7 FTA to FT-dependent players and about +0.6 to FT-light players, roughly the same. Points rise more for FT-dependent players. The leg-level −7.4 pp YES cell therefore contradicts the box mechanism. **No FT-specific injury rule.**

The generic rule stands, and the market already follows it: vacated points add about +1.6 points and +2 minutes to remaining rotation players, and Kalshi prices that (out ≥ 15 cells within 2 pp).

**Timing:** news stamped after the last quote (53 NO, 20 YES legs) shows no stale-quote edge at this n. CLA-114 found Kalshi lags ESPN by 10–20 minutes, so the gate below forces a re-quote rather than a shift.

---

## 6. Live in-game state

### 6.1 Persistence of the whistle within a game (3,207 player-games with as-of minutes ≥ 20)

Expected FTA per half = as-of FTA mean / 2. League first-half opponent team fouls average 9.0.

| Regression (game-clustered) | slope | SE | z |
|---|---:|---:|---:|
| h2 FTA surprise on h1 FTA surprise | +0.015 | 0.024 | 0.64 |
| h2 FTA surprise on opponent h1 team fouls | −0.019 | 0.014 | −1.39 |
| h2 FTA surprise on own h1 PF | −0.035 | 0.035 | −0.99 |
| h2 points surprise on h1 FTA surprise | +0.052 | 0.053 | 0.99 |
| **h2 points surprise on h1 points surprise** | **+0.106** | **0.021** | **5.00** |
| h2 points surprise on opponent h1 team fouls | −0.015 | 0.030 | −0.52 |
| h2 points surprise on own h1 PF | −0.096 | 0.079 | −1.20 |
| team h2 FTA on team h1 FTA (538 team-games) | −0.021 | 0.047 | −0.44 |

A hot first-half whistle, or an opponent already in the bonus, says nothing about second-half free throws. CLA-527 found the NBA split-half crew whistle near zero; this extends that result to within-game, player-level and team-level persistence. What carries over is role and points: about 0.1 points per first-half point above expectation.

### 6.2 Halftime re-price walk-forward

Over-k events from the 3,470 legs, deduplicated per player and rung. Legs already decided at the half (need ≤ 0) are dropped.

- `need = k − h1 points`, `μ2 = as-of points mean / 2`, `z = (need − 0.5 − μ2) / sqrt(μ2 + 1)`.
- Logistic arms:
  - A0 `[1, z]`
  - A1 adds h1 FTA surprise
  - A2 adds opponent h1 fouls − 9
  - A3 adds an own h1 PF ≥ 3 flag
- Train Dec 3–14: 1,277 rows. Test Dec 15–25: 1,056 rows, 40 games; the base over-rate is 29.0%.

| Arm | weights (added terms) | test Brier | gain vs A0 (sum, per-game t) |
|---|---|---:|---|
| A0 | z −1.072 | 0.11748 | — |
| A1 | h1 FTA +0.041 | 0.11763 | −0.157, t −0.45 |
| A2 | h1 FTA +0.046, opp fouls −0.016 | 0.11781 | −0.348, t −0.88 |
| A3 | … , PF ≥ 3 −0.468 | 0.11782 | −0.363, t −0.67 |

A0 calibration on the test set:

| Predicted band | n | predicted | hit |
|---|---:|---:|---:|
| < 10% | 459 | 3.4 | 3.7 |
| 10–20% | 117 | 14.4 | 12.8 |
| 20–50% | 180 | 33.4 | 31.1 |
| 50–80% | 168 | 66.1 | 64.3 |
| 80–90% | 84 | 85.4 | **75.0** |
| 90%+ | 48 | 93.6 | 97.9 |

The FT arms lose. The 80–90 band of the simple model is overconfident (−10 pp on 84). Any live points re-price needs a band-specific shrink, and must be checked against the live Kalshi quote, which these extracts do not hold for points.

The live 90%+ band (need small relative to μ2) hits 97.9% of 48. This agrees with CLA-602's halftime need-1 rebound floor finding (80%) only in direction. Points legs have a much finer scoring grain.

### 6.3 Live use

FT state at halftime is **not** a gate or a boost. The only live inputs worth wiring are:
1. first-half points surprise (+0.1 per point),
2. own fouls only as a minutes-risk flag for the YES leg (A3's −0.47 logit was not stable out of sample), and
3. the live score margin for blowout minutes. Margin was not tested here; CLA-117 found the garbage-time twin null.

---

## 7. Independent tail-total and spread boosters

Per game, the FT environment is `Σ over both teams of [log(team as-of FTA/FGA drawn / league) + log(opponent as-of FTA/FGA allowed / league)]`. Its SD is 0.26 across 220 games with 8+ prior games each and a DK close.

- Residual against the DK close: slope **+1.75 ± 4.54 points per log unit** (z 0.39), about 0.5 points per SD.
- By tercile of the environment:

| Tercile | n | mean residual | games 15+ over close | games 15+ under close |
|---|---:|---:|---:|---:|
| high | 74 | 0.0 | 16 | 12 |
| mid | 73 | +4.9 | 21 | 9 |
| low | 73 | −0.4 | 14 | 15 |

The tail counts do not order with the environment. **No NBA tail-total booster from FT environment, pre-game or live** (team h1 FTA does not predict h2, §6.1). Spread boosters have no mechanism either, because FT environment is symmetric between the two sides and CLA-530's product term is null. NCAAB remains excluded from live tickets. The CLA-344 NCAAB whistle lead was shown by CLA-530 to be a proxy, not a whistle effect.

---

## 8. Post-mortem attribution (FT shortfall vs other causes)

929 graded YES points legs with box data; 191 misses.

| Quantity | Misses | Hits |
|---|---:|---:|
| mean FTA / as-of FTA mean | 1.91 / 3.26 | 3.94 / 3.59 |
| mean points / as-of mean | 6.9 / 14.7 | — |
| misses where (expected FTA − actual) × 0.78 ≥ shortfall | **18 (9.4%)** | — |
| misses with any FTA shortfall | 154 | — |
| misses 5+ minutes under as-of minutes | 69 (36%) | — |

The mean miss is 3.6 points short. Low FTA travels with low minutes and low involvement. Only 9% of misses would have been rescued by an average free-throw night, and CLA-237's exact four-way identity found none. **Post-mortem tag rule:** label a miss `FT_SHORTFALL` only when FG points and minutes are at or above expectation and the FTM gap is at least the shortfall. Otherwise attribute it to minutes or shooting first.

---

## 9. Implementable spec

### 9.1 Feature definitions (all as-of, computed at evaluation time `t_eval`)

| Field | Definition | Source |
|---|---|---|
| `opp_ft_allow_log` | ln[(opponent FTA/FGA allowed, games before slate) / league FTA/FGA] | box scores / CTG `DEFENSE: FT Rate` |
| `ft_dep` | (player FTM / points, last 20) / 0.17 | box |
| `usg_twin` | (FGA + 0.44·FTA + TOV) share of team while on floor, as-of | box (CTG `Usage` only if `captured_at_utc < t_eval`) |
| `ctg_guard` | CTG block attached only if the manifest `captured_at_utc < t_eval`; else null (CLA-237 guard) | snapshot manifest |
| `kalshi_mv` | last mid − first mid within T−6h | tracker |
| `quote_age_min` | `t_eval` − last quote time | tracker |
| `width` | ask − bid | tracker |
| `dk_total_mv` | DK total now − DK open | Odds API 5M feed |
| `dk_age_min` | `t_eval` − last DK snapshot time | Odds API feed |
| `out_pts_vac` | Σ as-of points mean of teammates with status Out at `t_eval` (b10 ≥ 20 min) | ESPN / official injury report |
| `news_after_quote` | any Out/GTD change stamped after the last quote | injury feed |
| `h1_pts_surprise` | first-half points − as-of mean / 2 (live only) | live box |
| `h1_fta_surprise`, `opp_h1_fouls`, `own_h1_pf` | logged for audit; **zero weight** | live box |

### 9.2 Gate rules (shadow first; none change p)

```
G0 calibration anchor: p_leg = last_mid  (min(model, mid) house rule stays)
G1 staleness:   if quote_age_min > 360 or width > 0.05 -> REQUOTE (do not place on stale quote)
                if dk_age_min > 15 and dk feed expected -> mark DK_STALE, ignore dk_total_mv
G2 news:        if news_after_quote -> REQUOTE; wait >= 20 min after stamp (Kalshi lags ESPN 10-20 min);
                never shift p for FT narratives (vacated FTs are not redistributed by FT dependence)
G3 V1 veto (shadow only): YES points, last_mid >= 0.90, usg_twin >= 0.25 -> log V1_HIGH_USG_FLOOR
G4 L3 lead (shadow only): NO points, kalshi_mv >= +0.02, opp_ft_allow_log <= -0.08 -> log L3 (no live use: NO ceilings banned)
G5 live (shadow only): halftime p = sigmoid(-0.002 - 1.072*z) with z from need, mu2 = mean/2 + 0.106*h1_pts_surprise;
                tent shrink p' = p - 0.10*(1 - |p-0.85|/0.10) for |p-0.85| < 0.10 (monotone; 0.85 -> 0.75);
                FT state fields logged, weight 0; shrink is untested out of sample (fit on the same test month)
G6 boosters: no FT-environment total/spread booster; tail boosters keep existing goalie/xG/referee filters (NHL)
```

Standing rules applied everywhere: Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop, with the house 96c+ floor for `*PROT YES`; Dabble slips exactly 16 legs; if the safer rung is at its exposure cap, switch players instead of moving to a tighter rung; no NCAAB legs on live tickets; stakes in dollars.

### 9.3 Leg-impact map

| Use | Verdict |
|---|---|
| Protected star floors (`*PROT` YES points) | No FT boost. V1 is a shadow veto for high-usage 90c+ floors; it would only ever *remove* legs |
| Right-tail breakouts | No FT or steam breakout flag; DK total up × FT-dependent failed walk-forward |
| Independent extreme tail-total/spread boosters | None from FT environment (§7) |
| Dabble 16-leg | Rank by mid as usual; the FT features add no ordering power. Keep 16 legs and swap players rather than rungs |
| Combo multiplier efficiency | Re-quote rules G1/G2 avoid paying multiplier on stale or news-moved legs; no other effect |
| Pre-bet audit | Log every §9.1 field into the immutable snapshot; flag V1/L3 |
| Post-mortem | §8 attribution order: minutes → FG shooting → FT shortfall |

### 9.4 Shadow-output schema `cla611.nba10.live.v1` (one JSON row per candidate leg per evaluation)

```json
{
  "schema": "cla611.nba10.live.v1",
  "t_eval_utc": "2026-12-29T23:40:00Z", "phase": "pregame|halftime",
  "slate_date": "2026-12-29", "game_id": "4019xxxxx", "ticker": "KXNBAPTS-...", "side": "yes",
  "player_id": "...", "player_token": "date+team+token key", "team": "XXX", "opp": "YYY", "rung": 20,
  "last_mid": 0.91, "ask": 0.92, "bid": 0.90, "width": 0.02, "quote_age_min": 34,
  "first_mid_t6h": 0.90, "kalshi_mv": 0.01,
  "dk_total_open": 228.5, "dk_total_now": 229.5, "dk_total_mv": 1.0, "dk_age_min": 4,
  "opp_ft_allow_log": -0.03, "ft_dep": 1.12, "usg_twin": 0.27, "ctg_attached": false, "ctg_captured_utc": null,
  "out_pts_vac": 0.0, "news_after_quote": false, "last_news_stamp_utc": null,
  "h1_pts": null, "h1_pts_surprise": null, "h1_fta_surprise": null, "opp_h1_fouls": null, "own_h1_pf": null,
  "p_leg": 0.91, "p_live_model": null,
  "flags": ["V1_HIGH_USG_FLOOR"], "gate": "PASS|REQUOTE|SHADOW_VETO",
  "result": null, "graded_utc": null
}
```

Writes go only to `research/claude_architect/reports/CLA-611_scripts/shadow/` (proposed), and the logger is read-only toward Kalshi.

### 9.5 Promotion criteria (fixed now, before any forward data is opened)

A flag is promoted only if **all** of these hold:
1. **Forward sample:** at least 150 flagged legs across 30+ games, on slates opened after Blaine approves the forward test. The Dec 27+ holdout stays sealed for research until then.
2. **Real-fee forward t ≥ 3.0** on per-game summed Brier gain against the last mid, with shrink n/(n+100) fitted on pre-forward data only.
3. **Sign agreement** in both halves of the forward window and in the box mechanism (§5.2-style).
4. **Multiple-testing ledger:** this brief tested about 60 cells and 9 walk-forward/halftime arms. Count all of them; the Bonferroni-equivalent bar at that family size is |z| ≥ 3.2.
5. **Placebo:** the same flag on rebounds/assists legs must be null (CLA-147 trap).
6. **Blaine's explicit sign-off** before any live-code change.

Today's standing: V1 (z −1.6, not independent of CLA-237), L1 (t 0.22), L2 (t 1.52, unstable), L3 (t 1.89, train n 18, NO-only), and the halftime FT arms (t < 0). **None qualifies.**

---

## 10. Prototype (Python, never executed)

`CLA-611_scripts/cla611_ft_live_gate.py` implements §9.1–9.4 as pure functions: `gate_pregame(leg, now)`, `halftime_p(leg, h1)`, `postmortem_tag(leg, box)`. It has a `--selftest` with constructed fixtures. It was written against the jq programs in the README. Run `python3 cla611_ft_live_gate.py --selftest` before trusting it.

---

## 11. Limits

- One partial season (Dec 3–25 legs; halftime data through Dec 25) and standard-series legs only. The *PROT points legs are not in `j611` (see CLA-147: *PROT points hit 75.8% against an 86.6% ask on 91 legs).
- DraftKings opens exist for only about 29 games in `games_nba.jsonl`. The Odds API 5M steam path for NBA was not available as jq-readable JSON in this runner, so DK steam is open-to-close, not intraday.
- Halftime has no live Kalshi points quote. The live baseline is a model, so §6.2 compares models with each other, not with the market.
- Team fouls counted from play types exclude offensive, technical and double fouls. This is an approximation of bonus-counting fouls.
- The ESPN box lists only dressed players, so absences are rebuilt from the previous game (the CLA-603 convention).
- No other sport is in scope for this catalog row. The cross-sport foul family was closed by CLA-530.

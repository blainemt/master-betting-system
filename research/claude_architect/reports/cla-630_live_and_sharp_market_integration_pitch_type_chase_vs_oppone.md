# CLA-630 — Live and Sharp-Market Integration: Pitch-Type Chase vs Opponent O-Swing % (MLB-02)

**Worker:** Claude Architect, worker 8 · **Date:** 2026-12-28, 05:47–06:30 PT · **Catalog row:** MLB-02 (`research/discovery/niche_micro_stats_catalog.md:98`)
**Status:** research / spec / shadow prototype only. No bets, no RFQs, no production edits, no SQLite opened, no daemons touched, no commits.
**Personas:** Devon built the passes, Maya's red-team is §12, Sora's open questions are §11.3.

---

## 0. Bottom line

1. **Chase does not interact with steam.** On 4,253 starter-starts with a 2026 Kalshi strikeout price path, the CLA-166 chase twin (`ch_sum`) is uncorrelated with the 6 h → first-pitch move (r = −0.014), with the opponent term (r = −0.022), and with the 6 h price itself (r = −0.006). Across a 3 × 3 table of chase tercile × steam direction, no cell is consistent across sides or halves. This is the **sixth null** for MLB-02 (after CLA-166, 256, 351, 445, 537). Chase gets **no gate and no boost** in the live or sharp path. Log it in shadow only.
2. **Starter-level steam on Kalshi strikeout ladders passes through one-for-one.** At the mid-ladder rung, the realized outcome loads on the 6 h → final move with slope 1.15 (SE 0.20). The final mid absorbs it: the residual slope is 0.15 (SE 0.20, t 0.77). Total-line steam on MLB games (2024–25, 3,993 games) is also fully absorbed in the tail-total bust rates (every residual within 1 SE). **The final mid remains the leg probability.**
3. **One rung-specific lead (shadow only): early steam against a NO strikeout ceiling.** If a NO ceiling's own price fell 2.5c or more between 6 h and 60 min before first pitch, it hit **86.7% against a 91.6c mid** (241 one-per-start legs, −4.9 pts, SE 2.0, z −2.46). The deficit appears in both half-seasons (H1 −4.7, H2 −5.6) and inside each price band (−5.5 at 88–92c, −3.7 at 92–95c). It holds when the starter's mid-ladder K projection did not move (−4.7, SE 2.8). It **fails promotion**: 44 looks were taken (Holm needs z ≥ 3.25), the walk-forward Brier gain is −0.32 × 10⁻⁴ (SE 0.17 × 10⁻⁴), and in slate-block replay the veto changes 9 of 184 two-leg blocks and loses one all-hit slate net. NO player ceilings are also excluded from live Kalshi tickets by standing order. The lead is limited to Dabble under-leg tie-breaks and post-mortem tagging, in shadow.
4. **YES strikeout floors get nothing from steam.** Floors whose price rose 2.5c+ into the 90c band hit 88.9% against 91.7c (171 legs, −2.8, SE 2.6). A veto on that move removes six all-hit slates on 38 changed blocks. The negative floor slope (−0.50, t −1.75) is partly a mechanical bias from mid noise (§12, M2). **Do not gate floors on steam.** The *PROT YES ≥ 96c rule is unchanged, with about one qualifying K floor per slate (CLA-351).
5. **Staleness checks are null as signals but stay as integrity blocks.** Quote age (5–45 min before first pitch), candle count and pre-game price dips do not move the residual (all within 1.5 SE). Missing 6 h history on NO ceilings is −4.3 (SE 3.1, n 129) and is logged as a flag only.
6. **Live in-game chase and lineup or injury news are untestable on disk.** No 2026 MLB live tape exists, there is no multi-season pitch-level Statcast, and no lineup history exists beyond one day (2025-07-04). §5 gives the full timing and gating spec, but every live MLB leg stays **UNMODELED** under `research/live_game/LIVE_LEG_STATUS.md`.

**Impact on winning legs, in dollars:** no change to any Kalshi ticket. On a Dabble 16-leg slip that would include an MLB strikeout under leg, choosing an alternative over a leg with early steam against raises that leg's expected hit rate from 86.7% to roughly 91–92%. That multiplies slip all-hit probability by 0.916 / 0.867 ≈ 1.057, so a $10 slip whose expected return is $10 would gain about $0.57. This holds only if the lead survives 2027 forward testing, which it has not yet faced.

---

## 1. Scope, data and labels

### 1.1 Rules applied

- Core 6 sports only; this brief is MLB. No soccer, tennis or UFC anywhere.
- Kalshi parlays keep Protected Picks; every YES player prop must be `*PROT`. A YES K floor qualifies only at a 96c+ ask (CLA-276/296). NO player ceilings are not used on live Kalshi tickets. Every NO-ceiling result here is research, Dabble or audit only.
- Dabble slips are exactly 16 legs. If a safer rung is at its exposure cap, switch players rather than tightening the rung.
- The objective is true leg hit probability and calibration, not quote EV. The final mid is the leg probability (CLA-184/274/351).
- Holdout: nothing from games on or after 2026-12-27 is used. MLB 2026 ended 2026-10-29, and every row here is from 2023-03-30 to 2026-09-27. MLB 2027 is the untouched forward holdout.
- Only information available before first pitch is used as a predictor. Walk-forward folds are chronological by month.

### 1.2 Data used (all jq-readable files; no SQLite, no live feeds)

| Source | Rows | Content | Label |
|---|---|---|---|
| `CLA-166_scripts/kalshi_k_legs_2026_c.parquet` → `CLA-630_scripts/kp2.jsonl` | 28,034 rung quotes, 2,379 games, 273 pitchers, 184 slates | 2026 Kalshi strikeout ladders: final pre-game bid/ask, **ask 60 min pre-tip, bid/ask 6 h pre-tip**, lowest pre-game ask/bid, candle count, tip and last-quote timestamps, result, as-of chase twin | [V] decoded here |
| `CLA-121_scripts/feat.jsonl` + `CLA-352_scripts/g352.jsonl` + `CLA-444_scripts/g444.jsonl` → `g630.jsonl` | 3,993 games (2024–25) | SBR opening and closing total, final total, M0 tail probabilities (fitted on earlier seasons), combined-starter CSW | [V] joined here |
| CLA-166, 256, 351, 445, 537 reports and memory | n/a | earlier MLB-02 results | [C] cited, not recomputed |

New in this brief: the CLA-256 decode skipped parquet columns 13, 14 and 17–22, which hold the **pre-game Kalshi price path**. They are decoded here, so MLB-02 can be tested against market movement for the first time. The Odds API historical store has no MLB events beyond three probes (CLA-046 §1.1), so sportsbook strikeout-prop steam cannot be tested. **Kalshi's own 6 h → 60 min → final path stands in for sharp steam in this brief.** CLA-113 found steam passes one-for-one from books to Kalshi legs in other sports [C].

### 1.3 Labels

**[V]** computed in this session from the files above. **[D]** arithmetic on [V]. **[C]** cited from an earlier report. **[H]** proposal or specification. **[U]** untestable on disk.

### 1.4 Tooling note

`python3 script.py`, DuckDB and `jq -f` are refused in this runner. Every number comes from inline `jq` (programs in `CLA-630_scripts/README.md` and Appendix A). The Python file `cla630_mlb02_steam_gate.py` is a reference implementation and was **not executed**.

---

## 2. What was already established for MLB-02 [C]

| Brief | Result |
|---|---|
| CLA-166 walk-forward | The chase twin does not improve on the Kalshi mid for strikeout legs. The box model loses to the mid on floors (Brier 0.0741 vs 0.0725). |
| CLA-256 prototype | Monthly walk-forward tilt on `ch_sum`: slope negative in all 5 folds, Brier +0.45e-4 vs recalibrated mid (SE 0.59e-4). One-day within-game cell table: per-pitch Brier 0.2203 → 0.2153 (z −1.6, 461 pitches). |
| CLA-351 leg rules | Chase thirds null (high +0.4 vs mid, low +1.2, sign flips by half). Mid calibrated in every cent from 90 to 97c. Opposing starters' floors independent (residual corr +0.015). |
| CLA-445 post-mortem | No placed strikeout leg ever. Chase vetoes lower two-floor all-hit by 1.8–2.4 pts. The "both below centre" cell fails walk-forward. |
| CLA-537 cross-sport | Matchup interaction is priced. |

CLA-630 adds one question the earlier briefs could not answer: **does chase interact with how the market moves before first pitch, and does that movement itself gate legs?**

---

## 3. Exact feature definitions [H, implemented in jq and in the prototype]

All prices are in dollars. "Our side" is YES for a floor (K ≥ r) and NO for a ceiling (K < r, i.e. NO on "r or more").

| Feature | Definition |
|---|---|
| `p` | Final pre-game mid on our side: floor `(b+a)/2`, ceiling `1 − (b+a)/2` |
| `leg_ask` | Floor `a`; ceiling `1 − b` |
| `p_6h` | Mid on our side from `a6h`/`b6h` (null when the market had no 6 h history: 870 of 28,034 rungs) |
| `p_60m` | `a60 − (a − b)/2` on our side (60 min ask minus the final half-spread; no 60 min bid stored) |
| `s` (total steam) | `p − p_6h`; positive means the leg became more likely |
| `sE` (early steam) | `p_60m − p_6h`. This window covers the lineup-release period, typically 3–4 h before first pitch [U] |
| `sL` (late steam) | `p − p_60m` |
| `st` (starter K-projection steam) | For one starter-start, `m − m6` at the rung whose 6 h mid is closest to 0.50 (kept if 0.2 < m6 < 0.8) |
| `age` | Minutes from the last pre-game quote candle to first pitch. Observed distribution: 5 / 10 / 15 / 40 / 40 at the 10/25/50/75/90th percentiles, max 555 |
| `nc` | Number of pre-game price candles (liquidity proxy) |
| `dip` | Floor `a − min_pre_ask ≥ 1.5c`; ceiling `b − min_pre_bid ≥ 1.5c` |
| `ch`, `fp`, `fo` | CLA-166 as-of chase twin: total, pitcher chase-induction term, opponent O-swing term |
| `chase_tercile` | `ch` cut at 0.0000226 / 0.0972614 (starter terciles of Mar–Jun 2026; frozen) |
| `tight1` | One leg per starter-start: tightest qualifying rung (highest floor rung at ≥ 90c ask, lowest ceiling rung at ≥ 90c NO ask) |

Statistics: residual = hit − `p`. SEs are clustered by slate date. Slopes use the same date-clustered sandwich.

---

## 4. Results

### 4.1 Starter-level steam passes through one-for-one [V]

4,253 starter-starts with a mid-ladder rung (0.2 < m6 < 0.8). `st` quantiles at 5/25/50/75/95%: −5.0, −1.5, 0, +1.5, +5.0c. 1,040 starts (24%) moved 3c or more.

| Regression (date-clustered) | Slope | SE | t |
|---|---|---|---|
| `y − m6` on `st` (pass-through) | **1.152** | 0.197 | 5.84 |
| `y − m` on `st` (residual after the final mid) | 0.152 | 0.197 | 0.77 |
| same, H1 (Mar–Jun, 2,254) | 0.349 | 0.211 | 1.66 |
| same, H2 (Jul–Sep, 1,999) | −0.182 | 0.366 | −0.50 |

The 6 h price misses information that the final price contains, and the final price contains all of it. Following steam into the mid does not need a separate term.

### 4.2 Chase versus steam [V]

| Quantity | Value |
|---|---|
| corr(`ch`, `st`) | −0.014 |
| corr(`fp`, `st`) | −0.001 |
| corr(`fo`, `st`) | −0.022 |
| corr(`ch`, `m6`) | −0.006 |
| `st` on `ch` | −0.005 (SE 0.005) |
| `y − m` on `ch` | −0.085 (SE 0.061, t −1.41; same negative sign as CLA-256) |
| `y − m6` on `ch` | −0.090 (SE 0.061, t −1.49) |

Chase neither predicts the move nor is absorbed by it. The market does not trade on this feature, and the feature does not predict outcomes. With r ≈ 0 to the move, the "chase confirmed by steam" stack has nothing to combine.

Chase tercile × steam direction (±1.5c) on 90c+ legs, residual in points (SE):

| | Floors: dn | flat | up | NO ceilings: dn | flat | up |
|---|---|---|---|---|---|---|
| Low chase | +6.8 (3.1), n 32 | +1.1 (1.3) | +0.2 (2.9) | −1.0 (1.7) | −2.0 (1.0) | +1.5 (1.7) |
| Mid | +1.3 (3.7) | +2.6 (1.1) | −3.7 (3.5) | +0.7 (1.4) | −2.0 (0.9) | +0.1 (1.6) |
| High | −6.7 (4.3), n 62 | +0.3 (1.1) | +0.7 (2.0) | −1.3 (1.6) | −0.3 (0.8) | +0.5 (1.4) |

The low and high floor "dn" cells point in opposite directions on 32 and 62 legs. Seen through K counts, their signs contradict each other. No ceiling cell is beyond 2 SE except the flat cells, which carry the general −1 pt NO-ceiling markup (§4.3). **Null.**

### 4.3 Steam on the 90c+ tails [V]

All legs with a 6 h quote (date-clustered):

| Side | n | hit | mean p | resid vs final mid | resid vs 6 h mid | slope of resid on `s` | H1 slope | H2 slope |
|---|---|---|---|---|---|---|---|---|
| YES floors | 2,072 | 92.1% | 91.5 | +0.7 (0.6) | +1.4 (0.6) | −0.506 (0.289) | −0.479 (0.325) | −0.644 (0.580) |
| NO ceilings | 5,552 | 92.1% | 93.2 | −1.0 (0.4) | −0.9 (0.4) | **+0.249 (0.088)** | +0.139 (0.079) | +0.865 (0.315) |

Steam bins on NO ceilings (total window, all legs):

| `s` (cents) | n | hit | p | resid (SE) |
|---|---|---|---|---|
| ≤ −3 (moved against) | 225 | 88.0 | 91.5 | **−3.5 (2.0)** |
| −3 to −1 | 1,209 | 92.3 | 92.8 | −0.5 (0.8) |
| flat | 2,769 | 92.1 | 93.4 | −1.3 (0.6) |
| +1 to +3 | 957 | 92.9 | 93.4 | −0.5 (0.8) |
| ≥ +3 (moved toward) | 218 | 95.9 | 93.1 | +2.7 (1.4) |
| no 6 h quote | 174 | 87.9 | 92.8 | −4.9 (3.2) |

Window decomposition: on NO ceilings the early window carries the effect, slope 0.333 (SE 0.111, t 2.99). The late window reverses, −0.677 (SE 0.675). On floors the early slope is −0.513 (SE 0.278) and the late slope +0.332 (SE 0.752). **The NO-ceiling price under-adjusts to its own early move by about a third. Late moves, the last hour where lineup and scratch news land, are absorbed.**

### 4.4 Walk-forward (monthly, chronological) [V]

Train on all earlier months, fit `h − p = a + b·s`, apply to the test month. Brier totals over May–September:

| Side | Test legs | Brier: mid | recalibrated mid | steam-tilted | Δ tilt vs recal (×10⁻⁴) | SE |
|---|---|---|---|---|---|---|
| YES floors | 1,824 | 0.07397 | 0.07419 | 0.07411 | −0.79 | 2.19 |
| NO ceilings | 4,478 | 0.07217 | 0.07212 | 0.07209 | −0.32 | 0.17 |

The fitted NO-ceiling slope is positive in every fold (0.14 to 0.21), but the gain is tiny: z ≈ −1.9 at the calibration level. Per-month hit/p on ceilings: May 91.5/93.6, Jun 93.0/93.0, Jul 92.1/92.8, Aug 92.2/93.0, Sep 91.5/93.0. Floors: no gain.

### 4.5 Rule replay and slate blocks (tight1, one leg per start) [V]

| Rule | Set | n | hit | p | resid (SE) | z | H1 | H2 |
|---|---|---|---|---|---|---|---|---|
| R1 veto NO ceiling, `s ≤ −2.5c` | vetoed | 251 | 88.4 | 91.4 | −3.0 (1.8) | −1.67 | −2.5 | −4.6 |
| **R2 veto NO ceiling, `sE ≤ −2.5c`** | vetoed | **241** | **86.7** | **91.6** | **−4.9 (2.0)** | **−2.46** | −4.7 | −5.6 |
| R3 prefer NO ceiling, `s ≥ +2.5c` | preferred | 195 | 94.4 | 92.4 | +2.0 (1.6) | 1.28 | **−1.5** | +5.1 |
| R4 NO ceiling, no 6 h history | flagged | 129 | 87.6 | 91.9 | −4.3 (3.1) | −1.37 | −3.4 | −5.1 |
| NO ceiling, \|s\| < 2.5c | rest | 3,369 | 91.3 | 92.2 | −0.9 (0.5) | | | |
| R5 floor, `s ≥ +2.5c` | flagged | 171 | 88.9 | 91.7 | −2.8 (2.6) | −1.07 | −2.5 | −3.4 |
| R6 floor, `s ≤ −2.5c` | flagged | 17 | 82.4 | 89.4 | −7.0 (8.7) | −0.80 | | |
| R7 floor, no 6 h history | flagged | 55 | 92.7 | 90.6 | +2.1 (3.6) | | | |

R3's sign flips between halves, so it is not a rule. R2 is the only consistent lead.

Slate blocks: per date, sort tight1 legs by our-side ask (descending), then rung (ascending), then pid (stated tie-break; CLA-351 showed tie-breaks can move all-hit rates by ±2 pts). Take the top k, with and without the veto (next-by-ask replacement):

| Block | Slates | Base all-hit | With veto | Blocks changed | Base hit on changed | Veto hit on changed |
|---|---|---|---|---|---|---|
| NO ceilings k=2, veto `s ≤ −2.5c` | 184 | 165 | 164 (of 183) | 9 | 8 | 7 |
| NO ceilings k=4, same | 182 | 141 | 142 (of 181) | 14 | 10 | 11 |
| NO ceilings k=2, veto incl. no-6 h | 184 | 165 | 164 (of 183) | 24 | 20 | 19 |
| NO ceilings k=4, same | 182 | 141 | 140 (of 179) | 37 | 28 | 27 |
| Floors k=2, veto `s ≥ +2.5c` | 172 | 156 | 150 (of 168) | 38 | 35 | **29** |

[D] Top-by-ask blocks rarely contain steam-against legs, because the move has already pushed their price down the ranking. The veto acts on legs a price-ranked selector would seldom pick, so **block-level value is zero**. The floor steam veto removes six all-hit slates net; it is harmful.

### 4.6 Robustness of the R2 lead [V]

| Check | Steam-against resid (SE), n | Rest resid (SE), n |
|---|---|---|
| NO mid 88–92c | −5.5 (3.2), 123 | −1.0 (0.8), 1,582 |
| NO mid 92–95c | −3.7 (2.7), 113 | −0.3 (0.6), 1,723 |
| NO mid 95c+ | −15.4 (18.8), 5 | −0.4 (1.3), 269 |
| Own early move against, starter K projection flat (\|st\| < 3c) | −4.7 (2.8), 132 | |
| Own early move against, K projection up ≥ 3c | −4.2 (3.3), 92 | |
| Placebo: starter K projection up ≥ 3c (any own move) | −1.5 (1.3), 459 | |
| Placebo: K projection down ≥ 3c | +1.2 (1.1), 465 | |
| Placebo: K projection flat | −1.1 (0.5), 2,891 | |

Vetoed rungs cluster at r = 7–10 (213 of 241). [D] The effect is **rung-specific**: a tail rung's own price falls while the starter's centre does not move, and the tail is then still overpriced on the NO side. This fits a thin-book repricing lag on the tail rungs. It does not fit a K-projection story, and chase plays no part in it.

### 4.7 Staleness and liquidity [V]

| Bucket | Floors resid (SE), n | NO ceilings resid (SE), n |
|---|---|---|
| Last quote 5 min before first pitch | +1.2 (1.6), 234 | −1.0 (1.2), 599 |
| 10–15 min | +0.1 (1.0), 796 | −1.1 (0.6), 2,196 |
| 30–40 min | +1.0 (1.1), 781 | −1.1 (0.7), 2,168 |
| 45+ min | +1.2 (1.7), 261 | −0.2 (1.2), 589 |
| ≤ 3 candles | −1.5 (6.3), 28 | −0.4 (3.6), 79 |
| 4–8 candles | +2.6 (1.8), 118 | −1.4 (1.6), 318 |
| 9+ candles | +0.6 (0.6), 1,926 | −1.0 (0.4), 5,155 |
| Earlier ask/bid 1.5c+ better than final | +0.9 (1.0), 680 | −1.1 (0.5), 3,115 |

Null everywhere. Quote age on this archive never exceeds about 45 minutes for 99% of rungs, so the archive cannot test true staleness (> 2 h). CLA-607 found an NBA re-quote gate at > 2 h [C]. The gate below is therefore an integrity rule, not an edge.

### 4.8 Game tail totals with total-line steam (2024–25) [V]

3,993 games. Total moved up ≥ 0.5 run in 829 games, down in 1,235, and was flat in 1,929. Residual = bust indicator minus M0 probability, which is fitted on earlier seasons from the **closing** line.

| Move | NO Over close+6 bust resid (SE) | NO Over close+7 bust resid (SE) |
|---|---|---|
| Down | −0.7 (0.9) | +0.5 (0.8) |
| Flat | −0.3 (0.7) | −0.1 (0.6) |
| Up | +0.6 (1.1) | +0.7 (1.0) |

The same holds by season (2024 and 2025: every cell within 1 SE except 2025 up +1.5, SE 1.7). Combined-starter CSW tercile × move: null (largest +2.0, SE 2.0). CSW is used here because no 2023–25 per-start chase is jq-readable; it is a proxy. **MLB tail-total boosters keep the CLA-352 distance rule** (NO Over needs close + 7/8/9 for 92/94.5/96%). Steam adds nothing once the close is used.

### 4.9 Live in-game chase [U]

- No MLB rows exist in `research/live_game/capture/` (Dec 9 2026 onward, NBA/NHL/NFL/NCAAB). There are no 2026 in-game Kalshi strikeout quotes and no multi-season pitch-level Statcast on disk.
- The only within-game evidence is CLA-256's one-day test: 461 pitches, family × two-strike cell table, per-pitch Brier z −1.6, with pitcher and batter terms adding nothing.
- In other sports, live re-pricing from the pregame mid with a count model was calibrated (CLA-617 NHL). Live NO-ceiling deficits were "room left" (CLA-605 NBA threes). [C]
- **Policy:** every live MLB strikeout leg stays UNMODELED. The spec in §5.4 is for logging only.

### 4.10 Injury, lineup and scratch news [U]

- MLB "injury news" for this topic means (a) the opposing lineup release, which changes the opponent O-swing term, and (b) a starter scratch, which changes the market or voids it.
- On disk: one day of first-nine lineups (`CLA-256_scripts/targets_20250704.jsonl`). There is no lineup history and no Odds API MLB 5-minute archive.
- Indirect evidence: the late window (60 min → final) moves are absorbed (§4.3, slope −0.68, SE 0.68), and the opponent chase term is uncorrelated with the move (§4.2). Even if a confirmed lineup changed `fo`, the market would already carry the K effect. In other sports, Kalshi lagged ESPN by 10–20 min on injuries (CLA-114) [C]. That supports a hard block on unconfirmed starters, not an edge.

---

## 5. Timing, staleness and gate specification [H]

### 5.1 Pre-game timeline (all times relative to scheduled first pitch, PT)

| Step | Time | Inputs | Action |
|---|---|---|---|
| S0 snapshot | T − 6 h (or market open if later) | Kalshi K ladder bid/ask per rung; probable starter (MLB StatsAPI); Odds API `pitcher_strikeouts` + alternates (when an MLB 5-minute feed exists) | Store `p_6h` per rung; record the probable starter id. Compute chase twin `ch` from strictly-prior starts and log it only |
| S1 lineup | T − 4 h to T − 2 h (lineup posted) | Confirmed lineups | Recompute `fo` with the confirmed nine (logging only). Set `lineup_confirmed` |
| S2 early-steam read | T − 60 min | Kalshi ask per rung | `sE = p_60m − p_6h` on our side. NO ceilings with `sE ≤ −2.5c` get shadow flag `EARLY_STEAM_AGAINST` |
| S3 pre-bet | T − 60 to T − 15 min | Final Kalshi bid/ask | `p` = final mid = leg probability. Integrity checks (§5.2). Rank by mid |
| S4 lock | T − 5 min | — | Freeze the immutable pre-bet snapshot (standing audit rule) |

Preference for early placement (CLA-182…398: early placement safe) is compatible with this timeline. If a ticket is placed before S2, no steam flag exists for its legs. **That is correct**, because the flag is shadow-only and there is nothing to wait for.

### 5.2 Staleness and integrity checks (hard blocks, not edges)

| Check | Rule | Rationale |
|---|---|---|
| Starter identity | If the Kalshi market's pitcher ≠ current probable starter, or the starter changed after S0: **hard block** | A scratch makes the leg a different bet or a void (CLA-398: a void wastes the multiplier) |
| Kalshi quote age | Last bid/ask update > 15 min old at S3: re-query; if still stale, **block** | §4.7 is null up to 45 min, but no evidence exists beyond that; CLA-607 NBA > 2 h costs 2–3.5 pts |
| Odds API snapshot age | > 10 min (two missed 5-minute pulls): mark `ODDS_SNAPSHOT_STALE`, ignore book data | The book signal is information only; the mid rules |
| Quote width | Keep the house < 5c filter (CLA-125) | |
| No 6 h history | Flag `NO_6H_HISTORY` only | −4.3 (SE 3.1) on NO ceilings; not significant |

### 5.3 Gates and boosts by leg type

| Leg type | Gate | Boost |
|---|---|---|
| Protected YES K floor (`*PROT`, ask ≥ 96c) | None from chase or steam. Integrity checks only | None. Rank by mid; switch pitcher before tightening the rung |
| Right-tail K breakout (YES high rung) | None. Chase null; steam absorbed | None |
| NO K ceiling | Not on live Kalshi tickets (standing order). Dabble/research: shadow flag on `sE ≤ −2.5c` | None (R3 "prefer" flips sign) |
| MLB tail totals / spreads (boosters) | CLA-352 distance rule; total steam adds nothing | None |
| Dabble 16-leg MLB legs | Tie-break only: among equal-probability candidates, avoid `EARLY_STEAM_AGAINST` unders | None |

### 5.4 Live in-game spec (logging only; UNMODELED)

To log for a future test once an MLB live tape exists (proposed `live_state_mlb_v1`, 30 s cadence, MLB StatsAPI live feed):

- State: inning, half, outs, score, pitcher id, pitch count, batters faced, current K, times through the order, and bullpen activity if available.
- Live chase: `live_oz = out-of-zone pitches thrown` (zone 11–14), `live_chase = swings on them`. Shrunk estimate `(live_chase + 60·prior_rate)/(live_oz + 60)`. Report only once `live_oz ≥ 25`.
- Re-price: `P(K_final ≥ r | state)` from a Poisson on remaining expected batters faced × as-of K rate, then compare with the live mid. Count by game. Legs where the model is far above the ask are treated as model or feed errors (CLA-075 trap).
- Gate (proposed): no live MLB K legs until a registered rule beats the live ask on 30+ games and 150+ first-observation legs (LIVE_LEG_STATUS policy).

---

## 6. Impact by objective

| Objective | Effect of this brief |
|---|---|
| Protected star floors | No change. K floors at 96c+ arrive about once per slate (CLA-351); steam vetoes on floors are harmful (−6 all-hit slates on 38 changed). |
| Right-tail breakouts | No change; no chase or steam signal. |
| Independent extreme tail-total/spread boosters | No change; total steam fully absorbed at close (§4.8). Same-slate MLB games are independent (CLA-352). |
| Dabble 16-leg accuracy | Shadow tie-break against `EARLY_STEAM_AGAINST` unders (86.7% vs 91.6c). Not adopted until forward-validated. |
| Combo multiplier efficiency | No change. The product of mids prices MLB K blocks (CLA-351); a steam-tilted mid improves Brier by < 0.5 × 10⁻⁴. |
| Pre-bet audit | Add starter-identity and quote-age hard blocks, and log `s`, `sE`, `sL`, `NO_6H_HISTORY`, `ch` per leg. |
| Post-mortem | Tag every MLB K miss with `EARLY_STEAM_AGAINST` and `NO_6H_HISTORY` so 2027 forward counts accumulate. Chase tags are dead (CLA-445: chase-consistent misses equal their leg share). |

---

## 7. Shadow-output schema `cla630.mlb02.steam_gate.v1` [H]

One JSONL row per candidate strikeout leg per slate, written beside (never into) the pool files:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla630.mlb02.steam_gate.v1` |
| `date`, `gp`, `pid`, `rung` | str/int | slate date (PT), game_pk, pitcher id, rung (K ≥ r) |
| `side` | str | `YES_FLOOR` / `NO_CEIL` |
| `leg_ask`, `leg_mid` | float | our-side ask and mid (dollars) |
| `mid_6h`, `mid_60m` | float/null | our-side mids at S0 and S2 |
| `s_total`, `s_early`, `s_late` | float/null | steam on our side (dollars) |
| `no_6h_history` | bool | |
| `chase_ch`, `chase_tercile` | float/int | logged only |
| `kalshi_age_min`, `odds_age_min` | float/null | staleness |
| `lineup_confirmed`, `starter_matches_probable` | bool/null | news state |
| `flags` | list[str] | `STARTER_CHANGED`, `KALSHI_QUOTE_STALE`, `ODDS_SNAPSHOT_STALE`, `BELOW_PROT_96C`, `NO_CEILING_RESEARCH_ONLY`, `EARLY_STEAM_AGAINST`, `NO_6H_HISTORY` |
| `action` | str | `pass` / `shadow_veto` / `hard_block` (shadow_veto never removes a leg from a live pool) |
| `p_shadow` | float | probability used for ranking (= `leg_mid`; no tilt) |
| `y` | int/null | filled at settlement |

## 8. Pseudocode [H]

```
for each slate, for each starter-start with a Kalshi K ladder:
    at S0: store p_6h[rung]; probable = statsapi.probable_starter(gp, team)
    at S1: lineup_confirmed = statsapi.lineup_posted(gp); log fo_confirmed
    at S2: p_60m[rung] = ask_60m - half_spread_now
    at S3: for rung, side in qualifying legs (leg_ask >= 0.90):
        p = mid on side                                  # leg probability
        if pitcher(market) != probable or starter changed: hard_block
        if quote_age > 15 min after one re-query: hard_block
        if side == NO_CEIL: tag NO_CEILING_RESEARCH_ONLY
        if side == YES_FLOOR and leg_ask < 0.96: tag BELOW_PROT_96C
        sE = p_60m - p_6h
        if side == NO_CEIL and sE <= -0.025: tag EARLY_STEAM_AGAINST, action = shadow_veto
        write shadow row (p_shadow = p)
    ranking for any live ticket: unchanged (mid, house caps, switch-player rule)
    at settlement: fill y; append to forward ledger
```

The reference implementation is `CLA-630_scripts/cla630_mlb02_steam_gate.py` (not executed; §1.4).

---

## 9. Promotion criteria (pre-registered for MLB 2027) [H]

R2 (`EARLY_STEAM_AGAINST` on NO ceilings) may be proposed to Blaine only if **all** of these hold:

1. **Forward-only sample.** 2027 regular season, first-observation legs, one per starter-start, tight1 definition, `sE` computed exactly as in §3 with the thresholds frozen here (−2.5c, NO ask ≥ 90c).
2. **Size.** At least 360 flagged legs. At the observed −4.9 pts with SE scaling from 2.0 at n = 241, that is the n where t = 3 becomes reachable [D]. About 1.5 seasons at 2026 rates (241 per season), so not before mid-2028 unless Dabble or other venues add volume.
3. **Effect.** Date-clustered forward t ≤ −3.0 for (hit − mid), and the effect is negative in each calendar half.
4. **Use test.** In a Dabble-style replay (16-leg slips from the house selector), the tie-break raises all-hit counts net. In a Kalshi-style block replay it must not reduce all-hit slates (§4.5 shows it currently does nothing there).
5. **Brier.** Walk-forward Brier of the flagged-leg haircut beats the recalibrated mid with z ≤ −2.
6. **Ledger.** All 44 CLA-630 looks plus every 2027 variant are counted in the multiple-testing ledger. Changing the threshold resets the count.

Chase (any form) is **not** eligible for promotion from 2026 data. It may be retested only on multi-season pitch-level Statcast plus 2027 Kalshi ladders.

---

## 10. Multiple-testing ledger entry

| Pass | Looks | Best \|z\| |
|---|---|---|
| A steam/late/age/candle/dip bins, both sides | 10 families | 2.0 (ceiling up3 +2.7 / 1.4 = 1.9) |
| B pass-through and chase correlations | 6 | 1.49 |
| C tail slopes (2 sides × 2 sets × halves) + chase × steam tables | 8 | 2.92 (NO ceiling slope, tight1) |
| D walk-forward (2 sides) | 2 | 1.9 |
| E rules (7) + blocks (5) | 12 | 2.46 (R2); R3 H2 3.06 but H1 opposite sign |
| F tail totals | 4 | 1.0 |
| G robustness | 2 | n/a (conditional on R2) |
| **Total** | **44** | Holm 5% threshold ≈ z 3.25. **Nothing survives.** |

The NO-ceiling steam slope (t 2.92) and R2 (z 2.46) are the same phenomenon, counted once in the forward test.

---

## 11. Limitations and open questions

### 11.1 Limitations
- One season (2026) of Kalshi K ladders. 2026 has now been used by six MLB-02 briefs.
- `p_60m` uses the final half-spread because no 60 min bid is stored. This adds noise to `sE`, which biases its slope toward zero (it does not create the effect).
- No sportsbook K-prop steam: no MLB Odds API archive and no Pinnacle. CLA-113 (other sports) suggests books and Kalshi move together [C], but MLB is unverified.
- Quote age never exceeds about 45 min for 99% of rungs, so true staleness could not be tested.
- The 2023–25 tail-total test uses CSW as the pitcher proxy, not chase.

### 11.2 What would change the conclusion
- A 2027 MLB Odds API 5-minute feed with `pitcher_strikeouts` alternates would allow a book-vs-Kalshi lead/lag test on tail rungs. If books lead, R2 becomes a "Kalshi tail lags books" rule with a real-time trigger.
- Multi-season pitch-level Statcast (2024–26) would allow the in-game chase test (§5.4) and a proper per-start chase for 2023–25.

### 11.3 Sora (open exploration notes)
- The R2 pattern looks like a thin-book tail-rung lag: the tail reprices partially while the centre does not move. The same structure may exist on NHL SOG and NBA threes high rungs. That is cheap to test on existing extracts (CLA-615, CLA-605) as a cross-sport check of "own-rung early move against, centre flat".
- Hypothesis for the contrarian backlog: **rung-shape steam**. When the ladder's spread of probabilities (tail vs centre) changes shape without the centre moving, the tail is mispriced. This is an options-skew analogue for K ladders. It is falsifiable on 2027 data.

---

## 12. Maya red-team

| # | Attack | Verdict |
|---|---|---|
| M1 | Selection on the final price: legs enter the 90c band because their price moved. | Checked inside final-price bands (§4.6): the effect persists at 88–92c and 92–95c. It does not remove the effect. |
| M2 | Mid noise: if the final mid has noise e, `s` contains +e and the residual contains −e, which biases slopes **negative**. | This explains part of the negative floor slope (−0.51). It works **against** the positive NO-ceiling slope, so the ceiling result is conservative. The early-window `sE` avoids the shared final-mid term except through the half-spread. |
| M3 | Nested rungs double-count one starter. | tight1 (one per start) is used for rules and blocks. Date clustering covers same-slate dependence. |
| M4 | Look-ahead. | All predictors are pre-first-pitch quotes and strictly-prior chase; M0 tail coefficients were fitted on earlier seasons (CLA-352). Chase tercile cuts use Mar–Jun only. They are also applied to Mar–Jun rows, which is in-sample for the cut, but chase is null anyway. |
| M5 | Multiple testing. | 44 looks; the best z is 2.46 against a Holm bar of about 3.25. Reported as a shadow lead only. |
| M6 | Proxy-price trap (ask vs mid). | All residuals are vs the mid; asks would add about 1 pt of markup on NO ceilings (CLA-351) and make R2 look larger. |
| M7 | Practical value. | Block replay shows zero value for Kalshi-style selection, and live Kalshi tickets exclude NO player ceilings. Value exists only for Dabble tie-breaks, and that is unproven. |
| M8 | Fee bugs. | No fee math is used; hit-rate vs mid only. |

---

## Appendix A — Reproduction

Run from the repo root with absolute paths; each program is one line. Full programs as executed:

**A1 decode** — the CLA-256 decode (`CLA-256_scripts/README_parquet_decode.md`) with the final column block replaced by
`[col(26; "s"), col(12; "i"), col(25; "i"), col(24; "i"), col(35; "i"), col(15; "d"), col(16; "d"), col(17; "d"), col(18; "d"), col(19; "d"), col(20; "d"), col(22; "d"), col(21; "i"), col(21; "d"), col(13; "s"), col(14; "s"), col(30; "d"), col(27; "d"), col(28; "d")]`
and output fields `date, gp, pid, r, y, b, a, mina, minb, a60, a6h, b6h, nci, ncd, tip, qts, ch, fp, fo`. String decoding of 13/14 fails the checks; they were re-decoded as doubles in a second call, keeping only `[col(12;"i"), col(25;"i"), col(24;"i"), col(13;"d"), col(14;"d")]` → `k_ts_2026.jsonl`. `kp.jsonl` = A1 output with `del(.tip,.qts,.ncd)`, `nc = nci`, `m = (b+a)/2`, `m6 = (a6h+b6h)/2`. Merge program: `CLA-630_scripts/README.md`.

**A2 pass B (pass-through)**
```
jq -s -c '<ols>; def corr(a; c): (map(a)|add/length) as $ma | (map(c)|add/length) as $mc | ((map((a-$ma)*(c-$mc))|add) / ((map((a-$ma)|.*.)|add)*(map((c-$mc)|.*.)|add)|sqrt) * 1000 | round / 1000); map(select(.m6 != null)) | group_by([.date,.gp,.pid]) | map(min_by((.m6 - 0.5)|fabs) + {nr:length}) | map(select(.m6 > 0.2 and .m6 < 0.8) | . + {st:(.m - .m6)}) as $S | {n:($S|length), passthru_y_on_st:($S|ols(.st; (.y - .m6))), resid_y_m_on_st:($S|ols(.st; (.y - .m))), corr_ch_st:($S|corr(.ch; .st)), ...}' kp2.jsonl
```

**A3 pass E (R2 and blocks), core**
```
(map(select((1 - .b) >= 0.90)) | map(. + {p:(1 - .m), h:(1 - .y), s:(if .m6 then .m6 - .m else null end), sE:(if .m6 and .a60 then .m6 - (.a60 - (.a - .m)) else null end), na:(1 - .b)}) | group_by([.date,.gp,.pid]) | map(min_by(.r))) as $C | $C | map(select(.sE != null and .sE <= -0.025)) | cm(.h - .p)
blocks: group_by(.date) | map(sort_by([(0 - .na), .r, .pid]) ...) top-k all-hit with and without the veto
```

**A4 pass F join**
```
cat CLA-121_scripts/feat.jsonl CLA-352_scripts/g352.jsonl CLA-444_scripts/g444.jsonl | jq -c -n 'reduce inputs as $r ({}; ($r.pk|tostring) as $k | if ($r|has("tol")) then .[$k].f = {tol:$r.tol, mlc:$r.mlc} elif ($r|has("c2")) then .[$k].c = {c2:$r.c2} elif ($r|has("wc")) then .[$k].g = $r else . end) | to_entries[] | .value | select(.f != null and .g != null and .g.pc != null and .f.tol != null) | .g + {tol:.f.tol, dl:(.g.tl - .f.tol), c2:(.c.c2 // null)}' > CLA-630_scripts/g630.jsonl
```
(2023 rows drop out because M0 has no prior-season fit for 2023.)

Result files: `CLA-630_scripts/res_a … res_g`. The pass definitions are in that folder's README.

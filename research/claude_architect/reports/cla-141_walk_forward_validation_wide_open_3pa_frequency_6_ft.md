# CLA-141 — Walk-Forward Validation: Wide-open 3PA frequency (6+ ft)

Claude Architect, Worker 5 · written 2026-12-26 (PT) · research/spec/prototype only.
No database, daemon, production file, order, RFQ, commit or push was touched. Catalog item: NBA-04 in `research/discovery/niche_micro_stats_catalog.md:58`.

Evidence marks: **[V]** computed in this session from local files · **[R]** taken from repo notes or code · **[U]** unverified (from memory, not checked here).
Tooling: Python and DuckDB are refused in this runner, so every number comes from inline `jq` programs (logistic fits by Newton steps, date-clustered standard errors). The programs and extracts are in `research/claude_architect/reports/CLA-141_scripts/` (§13).

---

## 0. Verdict

**REJECT for any gate, probability or ranking use. Nothing here changes a pick today.**
**The metric as defined (closest defender 6+ ft) is UNTESTED: that tracking data is not on disk.**

What was tested is a play-by-play twin of it (set-jumper threes), walk-forward, on two seasons and on real Kalshi and Dabble legs.

1. **No tracking data exists locally.** `data/raw/nba_tracking/` holds one 242-byte archive notice. No file anywhere under the searched folders carries a closest-defender field [V] (§2).
2. **Against the Kalshi mid, the twin adds nothing.** 5,197 out-of-sample real legs (threes and points, 11 test dates, quotes 4c wide or tighter). Of 100 tested cells (2 markets × 5 leg regions × 10 twin features), **0 improved Brier at z ≤ −2 and 3 worsened at z ≥ +2**. z range −1.67 to +3.14 [V] (§6.1).
3. **One effect is real in box scores, and the market already prices it.** Defences that have allowed many set-jumper threes keep allowing them. Threes ceilings bust more against them: 7.3% vs 4.9% in 2025-26 (z = 5.3, 14,679 legs), 7.7% vs 4.4% in 2026-27 (z = 3.0, 2,108 legs) [V]. On real Kalshi threes NO legs at 90c+ the same flag shows no shortfall: hit minus mid is +0.9 ± 2.2 points higher in the flagged tercile, the wrong sign for a veto [V] (§6.1, §6.2, §6.3).
4. **That box effect is almost all plain "opponent 3PA allowed".** The set-jumper version beats the plain count by ΔBrier −0.00009 ± 0.00004 (2025-26) and −0.00005 ± 0.00004 (2026-27) [V]. The "wide-open" part contributes about 0.06% of the Brier score.
5. **Production is not missing it.** On 3,209 real threes legs the production raw model's residual shows no opponent gradient: +0.3 ± 1.2 points high-vs-low tercile [V] (§6.6).
6. **Protected YES floors: no effect in either season.** 90%+ threes floors, high-vs-low opponent tercile: +0.8 ± 2.3 points (2025-26, 791 legs); real Kalshi threes YES at 85c+: −1.4 ± 5.9 (263 legs) [V].
7. **Tail totals and alt spreads: no usable signal.** Game-level twin vs closing-total residual r = −0.10, vs absolute residual r = −0.11 (266 games; naive SE 0.06) [V] (§6.5).
8. **Dabble: too thin to conclude.** 120 graded threes "Less" legs; no tercile cell beyond 1.2 standard errors [V] (§6.4).

Verdict by pipeline:

| Pipeline in the brief | Result | Verdict |
|---|---|---|
| 90%+ Protected YES floors (`*PROT` threes and points) | No gain vs mid; no box effect at floors | **Reject** |
| NO ceilings (threes, points) | Box effect real, fully priced; threes NO at 80c+ is already refused by BP-59 | **Reject** as veto or tilt |
| Right-tail breakouts | Same ceilings data read from the other side: priced | **Reject** |
| Tail-total / alt-spread boosters | r ≈ −0.1, sign opposite to the hypothesis, not stable across rungs | **Reject** |
| Dabble 16-leg accuracy | 120 legs, nothing beyond noise | **Shadow only** (§8, §10) |
| Combo multiplier efficiency | No leg-probability change, so no multiplier change | No action |
| Pre-bet / post-mortem auditing | Production residual has no opponent gradient | No new audit field needed; optional shadow columns (§8) |
| True tracking field (6+ ft) | Not on disk | **Untested.** Collection spec in §11 |

Standing rules are unchanged: Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung means a different player, not a tighter rung. Nothing below proposes a stake; no dollars are at risk from this report.

---

## 1. Question

Catalog NBA-04 proposes: wide-open 3PA per 36 and wide-open 3PA / all 3PA for the player, plus opponent wide-open threes allowed, for three uses: Protected YES floors, a blow-up veto, and Dabble props.

The testable claims are:

- **C1 (floor):** a shooter who gets many wide-open looks has a more reliable threes or points floor than the price says.
- **C2 (ceiling):** a shooter facing a defence that concedes wide-open looks busts NO ceilings more often than the price says.
- **C3 (totals):** games between teams that create and concede many wide-open threes have fatter total or margin tails than the closing line implies.
- **C4 (Dabble):** the same features improve hit rate on Dabble threes legs.

Each claim needs the feature to beat the **price**, not a box-score average.

---

## 2. Data access

### 2.1 What is not on disk [V]

| Item | State |
|---|---|
| `data/raw/nba_tracking/` | One file, `ARCHIVED_TO_DRIVE.md`, 242 bytes |
| `leaguedashplayerptshot` pulls (`CloseDefDistRange`) | None. A search for `CloseDefDist`, `closest_def`, `wide_open`, `wide-open`, `ptshot`, `Openness` across `data/_guardian_paid_feeds`, `research/freebuff_runs`, `research/discovery`, `research/ideas` (csv, json, jsonl, md, py) hit only idea ledgers and the catalog |
| Basketball Index `offensive_grades_2026-12-26.csv` | 29 columns; no openness or shot-quality column |
| Cleaning the Glass | Team shot-location frequency only (corner / non-corner), one snapshot dated 2026-12-26 |

Earlier repo notes say the archived tracking folder held sample pulls of Passing, Rebounding and Possessions, and that daily historical pulls timed out [R] (CLA-067 §2.1). Closest-defender shot data was never collected.

The paid snapshots are single-date files. Joining them to earlier games leaks results (CLA-085). They are not used as features here.

### 2.2 What was used [V]

| Source | Content | Coverage |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN play-by-play: shot type label, coordinates, game clock, assists; box score | 344 final games, 2026-10-20 to 2026-12-25; 26,206 three-point attempts |
| `data/nba_factors/summary_slim/*.json` | ESPN play-by-play text, type label, clock (no coordinates, no box score) | 1,237 games of 2025-26; 84,087 three-point attempts |
| `CLA-067_scripts/pg.jsonl`, `feat.jsonl` | Box lines and a strictly-prior baseline (projected minutes, shrunk rates) | 2,927 eligible player-games, 35 dates |
| `CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi legs: last pre-tip bid and ask, production raw `mp` and calibrated `cp`, result | 3,420 threes + 3,470 points legs, 17 dates, Dec 3–25 |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 235 NBA threes/points legs, Oct 21–Dec 25 |
| `CLA-085_scripts/nba_feat.jsonl`, `nba_wf_legs.jsonl` | Closing totals and spreads; walk-forward tail legs | 344 games; 2,352 legs on 147 test games |

Reconciliation: play-by-play non-heave 3PA 25,872 vs box 25,876; makes 9,193 vs 9,193 [V].

---

## 3. Feature definitions

### 3.1 Shot classes (per three-point attempt)

| Class | Rule on the ESPN play |
|---|---|
| `set` | `type.text` is exactly `Jump Shot` or `Jump Shot Bank` |
| `pullup` | `type.text` matches `Pullup` or `Step Back` |
| dropped | `type.text` matches `Heave` or `No Shot` |
| `corner` | `coordinate.y ≤ 10` (2026-27 only) |
| `trans` | previous play, same period, ≤ 7 game-clock seconds earlier, is a defensive rebound by the shooting team or a turnover by the other team |
| `kick` | previous play, same period, ≤ 5 s earlier, is an offensive rebound by the shooting team |
| `strict` | `set` and (`corner` or `trans` or `kick`) |

`set` is the broad twin. `strict` is the narrow twin.

### 3.2 As-of features

All sums run over games with **game date < slate date** (US Eastern date for box rows; the leg's Pacific slate date for real legs, which is never later). League constants `L_*` are also as-of.

Player (prior minutes `MIN`, prior non-heave 3PA `T3`, set `S3`, strict `O3`, pull-up `PU3`):

```
wosh  = (S3 + 10 * L_set_share)    / (T3 + 10)          # set share of 3PA
wost  = (O3 + 10 * L_strict_share) / (T3 + 10)          # strict share
push  = (PU3 + 10 * L_pu_share)    / (T3 + 10)          # pull-up share (inverse role)
wo36  = 36 * (S3 + 100 * L_set_per_min)    / (MIN + 100)
o36   = 36 * (O3 + 100 * L_strict_per_min) / (MIN + 100)
t36   = 36 * (T3 + 100 * L_3pa_per_min)    / (MIN + 100)   # plain volume: control and placebo
```

Opponent defence (prior team-games `n`; set 3PA allowed `AS3`, all 3PA allowed `AT3`, strict allowed `AO3`):

```
das   = ((AS3 + 5 * L_set_allowed_pg) / (n + 5)) / L_set_allowed_pg - 1     # twin allowance
dat   = ((AT3 + 5 * L_3pa_allowed_pg) / (n + 5)) / L_3pa_allowed_pg - 1     # plain allowance (control)
dao   = same with strict
dash  = (AS3 + 100 * L_set_share) / (AT3 + 100) - L_set_share               # allowed set share
xwo   = wo36 * das                                                           # matchup interaction
```

Game level (for totals), with `fos`/`fot` the offence analogues of `das`/`dat`:

```
gwo = (fos_home + das_away + fos_away + das_home) / 2
g3  = (fot_home + dat_away + fot_away + dat_home) / 2
gsh = same with set shares
```

Distribution on the 2,927 eligible player-games [V]: `wosh` 0.682 ± 0.151, `wost` 0.277 ± 0.120, `wo36` 3.76 ± 1.42, `t36` 5.70 ± 2.15, `das` 0.00 ± 0.083, `dat` 0.00 ± 0.050, `dash` 0.00 ± 0.031. Correlations: `wosh` with CLA-067's `cs3` 0.96; `wo36` with `t36` 0.79; `wosh` with `t36` −0.36.

---

## 4. Is the twin a fair stand-in?

### 4.1 Make rates by class [V]

| Class, 2026-27 | 3PA | Share | 3P% | Assisted share of makes |
|---|---|---|---|---|
| Set jumper | 17,142 | 65.4% | 36.2% | 98.0% |
| Pull-up / step-back | 6,815 | 26.0% | 34.2% | 47.0% |
| Other moving (running, fade, turnaround) | 1,920 | 7.3% | 34.0% | 95.9% |
| Heave | 329 | 1.3% | 0.0% | n/a |

Inside set jumpers: after an offensive rebound 39.3% (1,069), transition 37.3% (451), corner with y 0–10 36.9% (4,669), 28 ft or deeper 34.7% (890), none of these 35.3% (9,204). The strict twin is 27.5% of 3PA at 37.6%.

2025-26: set 73.0% at 36.7%, pull-up/step-back 24.5% at 33.1%, other 2.5% at 36.3%.

Three limits follow:

- **The twin is a superset.** True wide-open threes are roughly 45–50% of attempts and go in about 5 points more often than the rest [U]. The set twin is 65–73% of attempts and separates makes by 2.0 points (36.2% vs 34.2%). It captures shot type (catch-and-shoot vs off the dribble), not defender distance.
- **ESPN's labels drift.** Set share fell from 73.0% to 65.4% between seasons because "Running Jump Shot" and similar labels went from 2.5% to 7.3% of attempts. A fixed threshold on `wosh` does not carry across seasons.
- **No truth to grade against.** Twin fidelity cannot be measured without the tracking field. Vendor pages put the 6+ ft share at the numbers above [U]; nothing here verifies that.

### 4.2 Persistence, first half vs second half of 2026-27 [V]

| Quantity | n | r |
|---|---|---|
| Player set share of 3PA | 110 players | 0.87 |
| Player strict share | 110 | 0.80 |
| Player set 3PA per 36 | 110 | 0.79 |
| Player all 3PA per 36 | 110 | 0.84 |
| Player 3P% | 110 | 0.14 |
| Player 3P% on set jumpers | 110 | 0.21 |
| Defence: set 3PA allowed per game | 30 teams | 0.55 |
| Defence: all 3PA allowed per game | 30 | 0.46 |
| Defence: set share allowed | 30 | 0.29 |
| Defence: 3P% allowed | 30 | −0.39 |

The player twin is a stable role trait. Shooting percentage is not. Defences persist in volume allowed, weakly in mix, not at all in percentage allowed. Team set 3PA allowed has an SD of 2.6 per game on a mean of 24.9.

### 4.3 First stage: does the as-of feature predict tonight's looks? [V]

- Player: predicted set 3PA (`wo36 × projected minutes / 36`) vs actual, r = 0.56; means 2.82 vs 2.82. As-of `wosh` vs tonight's set share (4+ attempts), r = 0.67.
- Defence: as-of `das` vs set 3PA allowed tonight, r = 0.30 (448 team-games); `dat` vs 3PA allowed, r = 0.18; `das` vs threes made against, r = 0.11.
- By `das` tercile, a player's actual / expected ratio: set 3PA 0.92, 1.03, 1.06; all 3PA 0.97, 1.04, 1.04; threes made vs baseline mean 1.00, 1.01, 1.06.

So the opponent twin moves attempts by about 14% and makes by about 6% from the low to the high tercile. The mechanism exists. §6 asks whether it is already in the price.

---

## 5. Walk-forward design

All fits use only rows dated before the test block. Features are z-scored with training-block means and SDs. Standard errors are clustered by date.

### 5.1 Test A — real Kalshi legs against the mid (primary)

- Legs: `player_threes` and `player_points`, player has ≥ 5 prior games, quote width (ask − bid) ≤ 4c. 6,435 legs on 17 slate dates [V]. Wider quotes are excluded: 155 legs asked at 85c+ with width ≥ 4.5c hit 78.7% against a 92.6% ask, the CLA-125 trap [V].
- Orientation: every leg is converted to the YES event. `x = logit(mid_yes)`.
- Baseline: `p0 = σ(a + b·x)`, refit each test date on all earlier dates.
- Arm per feature: `q = σ(logit(p0) + d·z_feature)`, `d` fit on the same earlier dates.
- Folds: the first 6 dates (Dec 3–8) train only. Each of the next 11 dates (Dec 10–25) is tested once. 2,583 threes and 2,614 points test legs.
- The mid needs no recalibration: final-fold `(a, b)` is (0.04, 1.05) for threes and (−0.04, 0.96) for points [V].

### 5.2 Test B — box-score rungs, 2026-27 (secondary)

- 2,927 eligible player-games (≥ 8 prior games, projected minutes ≥ 18, CLA-067 baseline). Rungs 1+ to 6+ threes with Poisson probability in [0.02, 0.98].
- `M0 = σ(a + b·logit(P_poisson))`; `M0v` adds a 3PA-per-36 term so plain volume is not credited to the twin. Feature arms are offsets on `M0v`.
- 6 folds of 4 dates after an 11-date burn-in; 24 test dates, 9,140 test legs.
- Regions by `M0v` probability: floor ≥ 0.90 / ≥ 0.85, ceiling ≤ 0.10 / ≤ 0.15 (a NO leg at 90%+ / 85%+), mid 0.35–0.65.

### 5.3 Test C — box-score rungs, 2025-26 (replication)

- 1,237 games. No box score in the slim files, so the baseline is per game: `mu = (prior makes + 3 × league mean) / (prior games + 3)`, volume control is prior 3PA per game. Eligible: ≥ 8 prior games played, ≥ 1 prior 3PA per game, opponent ≥ 5 prior games. 18,820 player-games, 430 players.
- 6 folds after a 40-date burn-in; 111 test dates, 58,564 test legs.
- Baseline calibration [V]: floors ≥ 0.90 hit 91.9% vs 92.3% predicted (791); ceilings ≤ 0.10 YES rate 6.09% vs 5.99% (14,679); mid 48.2% vs 49.1% (14,842).

### 5.4 Tests D and E

- **D (Dabble):** graded Dabble threes/points legs joined to features from games before the slip date. Bucket table only; the sample is too small to fit.
- **E (totals):** game-level twin vs closing-total and margin residuals on 266 games where both teams have ≥ 5 prior games, plus CLA-085's walk-forward tail legs by twin tercile.

---

## 6. Results

ΔBrier is (arm − baseline). Negative is better. "±" is one date-clustered standard error.

### 6.1 Test A: real Kalshi legs [V]

Baseline price quality on all 17 dates (eligible legs):

| Leg group | n | Hit | Mid | Ask | Production `cp` |
|---|---|---|---|---|---|
| Threes NO, mid ≥ 0.90 | 661 | 94.1% | 93.3% | 94.2% | 93.7% |
| Threes YES, mid ≥ 0.90 (115 of 116 are 1+) | 116 | 90.5% | 91.4% | — | — |
| Points NO, mid ≥ 0.90 | 567 | 93.0% | 93.2% | — | — |
| Points YES, mid ≥ 0.90 | 108 | 88.0% | 91.7% | — | — |

Out-of-sample ΔBrier × 10⁵ on the 11 test dates. Baseline Brier (threes): all 0.1325, YES ≥ 0.90 0.0920, NO ≥ 0.90 0.0551.

**Threes**

| Feature | All (2,583) | YES ≥ 0.90 (99) | YES ≥ 0.85 (263) | NO ≥ 0.90 (530) | NO ≥ 0.85 (912) |
|---|---|---|---|---|---|
| `wosh` set share | +81 ± 57 | +28 ± 51 | +48 ± 44 | −3 ± 19 | +28 ± 17 |
| `wost` strict share | +28 ± 29 | +14 ± 13 | +12 ± 12 | +1 ± 2 | +15 ± 14 |
| `wo36` set per 36 | +84 ± 70 | −9 ± 44 | +79 ± 25 | −2 ± 14 | −12 ± 27 |
| `o36` strict per 36 | +55 ± 50 | +4 ± 6 | +23 ± 13 | −4 ± 6 | +5 ± 5 |
| `das` opp. set allowed | +22 ± 13 | −54 ± 33 | −32 ± 31 | 0 ± 6 | +12 ± 7 |
| `dash` opp. set share | +20 ± 13 | −50 ± 37 | −11 ± 27 | +3 ± 5 | +12 ± 6 |
| `dat` opp. 3PA allowed (control) | +19 ± 9 | −36 ± 22 | −33 ± 29 | 0 ± 5 | +11 ± 7 |
| `xwo` interaction | +19 ± 14 | −43 ± 27 | −33 ± 22 | +1 ± 5 | +10 ± 6 |
| `t36` volume (placebo) | +20 ± 10 | −2 ± 7 | −4 ± 7 | −5 ± 4 | −10 ± 9 |

**Points**

| Feature | All (2,614) | YES ≥ 0.90 (94) | YES ≥ 0.85 (259) | NO ≥ 0.90 (459) | NO ≥ 0.85 (820) |
|---|---|---|---|---|---|
| `wosh` | +29 ± 56 | +129 ± 77 | +44 ± 83 | −12 ± 26 | +20 ± 19 |
| `wo36` | +116 ± 71 | +38 ± 26 | −38 ± 39 | +7 ± 30 | −37 ± 24 |
| `das` | +7 ± 10 | +4 ± 23 | −8 ± 14 | −9 ± 8 | −5 ± 6 |
| `dash` | +16 ± 26 | +9 ± 33 | −8 ± 23 | −10 ± 9 | −13 ± 14 |
| `xwo` | +15 ± 8 | +6 ± 7 | −3 ± 5 | −1 ± 2 | −2 ± 3 |

Count over all 100 twin cells: **0 at z ≤ −2, 3 at z ≥ +2** (`dat` on all threes, `wo36` on threes YES ≥ 0.85, `dash` on threes NO ≥ 0.85). The best cell is threes YES ≥ 0.90 × `das`, z = −1.6 on 99 legs.

The fitted weights shrink as training grows. On threes, `wosh` goes from −0.28 in the first fold to −0.02 in the last and `das` from +0.12 to +0.01 [V]. That is the signature of noise.

**Bucket table: hit rate minus mid by feature tercile (threes, test dates)**

Tercile cuts are ±0.43 training SDs. Cells show n, hit, mid, (hit − mid) ± SE.

| Region × feature | Low tercile | Middle | High tercile | High − low |
|---|---|---|---|---|
| NO ≥ 0.90 × `das` | 248: 93.5 vs 93.3 (+0.3 ± 1.3) | 121: 95.0 vs 93.2 (+1.9 ± 2.3) | 161: 94.4 vs 93.3 (+1.2 ± 2.2) | **+0.9 ± 2.2** |
| NO ≥ 0.90 × `dat` | 223: 92.8 vs 93.4 (−0.5 ± 1.8) | 150: 94.7 vs 93.2 (+1.5 ± 1.3) | 157: 95.5 vs 93.2 (+2.4 ± 2.0) | +2.9 ± 2.2 |
| NO ≥ 0.90 × `xwo` | 211: 92.9 vs 93.2 (−0.4 ± 2.0) | 178: 94.9 vs 93.3 (+1.6 ± 1.5) | 141: 95.0 vs 93.2 (+1.8 ± 2.5) | +2.2 ± 2.3 |
| NO ≥ 0.90 × `wo36` | 197: 93.9 vs 93.4 (+0.5 ± 1.1) | 180: 94.4 vs 93.1 (+1.3 ± 2.5) | 153: 94.1 vs 93.3 (+0.9 ± 3.0) | +0.3 ± 2.9 |
| NO ≥ 0.90 × `wosh` | 103: 95.1 vs 92.6 (+2.5 ± 2.0) | 174: 94.3 vs 93.2 (+1.1 ± 1.8) | 253: 93.7 vs 93.6 (+0.1 ± 2.8) | −2.5 ± 4.4 |
| YES ≥ 0.85 × `wo36` | 85: 88.2 vs 89.0 (−0.8 ± 3.1) | 72: 91.7 vs 88.6 (+3.1 ± 1.9) | 106: 93.4 vs 89.1 (+4.3 ± 2.1) | +5.0 ± 3.0 |
| YES ≥ 0.85 × `wosh` | 145: 90.3 vs 89.2 (+1.2 ± 3.1) | 85: 91.8 vs 88.5 (+3.2 ± 1.8) | 33: 93.9 vs 89.0 (+4.9 ± 4.1) | +3.7 ± 5.2 |
| YES ≥ 0.85 × `das` | 99: 90.9 vs 88.7 (+2.3 ± 3.6) | 74: 93.2 vs 89.1 (+4.2 ± 3.0) | 90: 90.0 vs 89.2 (+0.8 ± 3.0) | −1.4 ± 5.9 |
| YES ≥ 0.90 × `das` | 32: 81.3 vs 91.5 (−10.2 ± 8.0) | 32: 96.9 vs 91.6 (+5.3 ± 2.7) | 35: 91.4 vs 91.5 (0.0 ± 4.5) | n too small |

Reading:

- **C2 fails on real legs.** If the opponent twin were unpriced, flagged NO ceilings would under-hit the mid. They do not: the high tercile is +1.2 above mid and the high-minus-low contrast is positive for `das`, `dat`, `dash` and `xwo`.
- **C1 fails.** High `wo36` YES floors run +4.3 over mid at 85c+, but the Brier arm is worse (+79 ± 25) because the fitted sign in training was the opposite. The 90c+ cell (86.4% vs 91.9% on 44 legs) points the other way.
- The 1+ threes floors against stingy defences (81.3% vs 91.5%, 32 legs) are the only cell in the hypothesised direction with a large gap. It is 1.3 standard errors.

**Points bucket of note.** Points YES ≥ 0.85 by `das`: low tercile 94.1% vs 88.9% (101 legs), high tercile 86.5% vs 89.0% (89 legs); contrast −7.6 ± 3.2, z = −2.4 [V]. The direction is the opposite of the mechanism (a defence that concedes set threes should help scorers). It is one of 30 contrasts examined; at |z| ≥ 2 about 1.4 are expected by chance. Not acted on.

### 6.2 Test B: box-score rungs, 2026-27 [V]

Baseline: volume control alone improves Brier by −86 ± 61 × 10⁻⁵. `M0v` calibration: floors ≥ 0.90 hit 93.1% vs 93.5% predicted (275 legs); ceilings ≤ 0.10 YES rate 5.69% vs 5.78% (2,108); mid 49.0% vs 50.1% (2,126).

ΔBrier × 10⁵ over `M0v`:

| Feature | All (9,140) | Floor ≥ 0.90 (275) | Floor ≥ 0.85 (603) | Ceiling ≤ 0.10 (2,108) | Mid (2,126) |
|---|---|---|---|---|---|
| `wosh` | +8 ± 12 | −3 ± 18 | −9 ± 14 | +3 ± 3 | +37 ± 31 |
| `wost` | +19 ± 11 | +1 ± 14 | −3 ± 11 | +4 ± 3 | +78 ± 42 |
| `wo36` | −11 ± 14 | −1 ± 14 | −10 ± 15 | +4 ± 2 | −51 ± 28 |
| `o36` | −9 ± 19 | −5 ± 19 | −14 ± 20 | +6 ± 3 | −26 ± 42 |
| `das` | −13 ± 7 | −1 ± 10 | −3 ± 12 | −3 ± 4 | −19 ± 18 |
| `dash` | −14 ± 8 | −3 ± 9 | +12 ± 12 | −4 ± 3 | −23 ± 19 |
| `dat` (control) | −8 ± 6 | +2 ± 8 | −9 ± 8 | −1 ± 3 | −10 ± 15 |
| `xwo` | −8 ± 8 | +3 ± 9 | −15 ± 12 | −2 ± 4 | −1 ± 21 |

No cell improves Brier by two standard errors (two ceiling cells, `wo36` and `o36`, worsen by two). The tercile tables show more than the linear arm does.

**Ceilings (NO legs at 90%+): YES rate by opponent tercile**

| Feature | High tercile: n, bust rate vs predicted | Low tercile | High − low residual |
|---|---|---|---|
| `das` | 784: 7.65% vs 5.81% | 861: 4.41% vs 5.80% | **+3.23 ± 1.09** (z 3.0) |
| `dat` (control) | 644: 7.45% vs 5.74% | 800: 4.50% vs 5.81% | +3.02 ± 1.12 (z 2.7) |
| `dash` | 620: 7.10% vs 5.78% | 768: 4.43% vs 5.81% | +2.69 ± 1.17 |
| `xwo` | 650: 9.38% vs 5.93% | 771: 4.67% vs 6.01% | **+4.79 ± 1.23** (z 3.9) |
| `wo36` | 723: 7.75% vs 6.06% | 731: 4.10% vs 5.40% | +2.99 ± 1.39 |
| `wosh` | 864: 6.13% vs 5.70% | 528: 6.25% vs 6.26% | +0.44 ± 1.04 |
| `t36` (placebo) | 619: 6.62% vs 6.41% | 680: 4.56% vs 5.13% | +0.79 ± 1.65 |

- By `das` quintile the bust rate is 4.7%, 3.3%, 4.8%, 8.2%, 7.2% against 5.7–5.9% predicted. It is a step at the median, not a slope.
- By fold, the high tercile's residual exceeds the low tercile's in 6 of 6 folds.
- The plain control `dat` gives the same picture (quintiles 4.3%, 4.5%, 4.2%, 7.6%, 8.2%).

**Floors.** Floor ≥ 0.85 by `das`: high 88.8% vs 90.3% predicted (232), low 90.5% vs 90.2% (241). By `wosh`: high (spot-up specialists) 81.4% vs 89.1% (70 legs), low 91.2% vs 90.5% (351). The `wosh` gap repeats in 2025-26 (§6.3) and does not appear on real legs (§6.1: high-`wosh` YES legs ran +4.9 over mid).

**Points rungs.** A Poisson-shape points baseline tops out at 89.2%, so there is no 90% cell. At floors ≥ 0.80 (654 legs, hit 85.0% vs 83.9%), `wosh` improves Brier by −130 ± 57 × 10⁻⁵: high-`wosh` players hit 79.6% vs 83.4% predicted, low-`wosh` 90.5% vs 84.7%. This is role information (self-creators have steadier scoring than spot-up shooters) and it measures the weakness of a naive baseline. Against the real mid the same feature is +44 ± 83 on points YES ≥ 0.85.

### 6.3 Test C: 2025-26 replication [V]

| Region | n | `das` high vs low: bust or hit rate | High − low residual | ΔBrier × 10⁵ `das` | ΔBrier × 10⁵ `dat` |
|---|---|---|---|---|---|
| Ceiling ≤ 0.10 | 14,679 | 7.29% vs 4.87% (predicted 5.99% both) | **+2.42 ± 0.46** (z 5.3) | −9 ± 2 | −8 ± 2 |
| Ceiling ≤ 0.15 | 20,938 | 8.94% vs 6.66% | +2.27 ± 0.48 | −10 ± 3 | −8 ± 3 |
| Mid 0.35–0.65 | 14,842 | 51.5% vs 44.4% | +6.91 ± 1.09 (z 6.3) | −71 ± 20 | −51 ± 21 |
| Floor ≥ 0.85 | 2,042 | 89.6% vs 87.9% | +1.81 ± 1.63 | −4 ± 13 | +2 ± 14 |
| Floor ≥ 0.90 | 791 | 92.9% vs 92.3% | +0.75 ± 2.33 | +5 ± 15 | +4 ± 16 |
| All | 58,564 | — | +4.62 ± 0.62 | −36 ± 9 | −28 ± 10 |

- Ceiling bust rate by `das` quintile: 4.7%, 5.6%, 6.5%, 6.5%, 7.4%. Monotone here.
- Fold weights on `das` are stable: +0.074, +0.089, +0.094, +0.099, +0.100, +0.099. High tercile exceeds low in 6 of 6 folds.
- **Twin vs plain control, paired:** ΔBrier(`das`) − ΔBrier(`dat`) = −9 ± 4 × 10⁻⁵ on all legs (z −2.3), −1 ± 1 at ceilings, −20 ± 10 at mid. In 2026-27: −5 ± 4 on all legs, −2 ± 1 at ceilings. The set-jumper version is slightly better than the plain count in both seasons. The increment is 0.06% of the Brier score (0.154).
- Player twin: `wosh` worsens Brier (+12 ± 3). Floors ≥ 0.85 for high-`wosh` players hit 82.3% vs 87.0% predicted (169 legs); low-`wosh` 89.7% vs 89.5% (1,137); contrast −5.0 ± 2.9.

**What Tests B and C establish.** Against a baseline with no opponent term, opponent three-point volume allowed is a real, replicated effect of about ±1.2 points on a 94% ceiling and ±3.5 points on a coin-flip rung. It is nearly all plain volume allowed; the set-jumper refinement is a rounding error. It does nothing at 90%+ floors.

### 6.4 Test D: Dabble legs [V]

235 graded legs joined; 188 with ≥ 5 prior games; 127 with an opponent row. `pf` is the slip's final probability.

| Group | n | Hit | `pf` |
|---|---|---|---|
| Threes Less (lines 1.5–4.5) | 120 | 64.2% | 63.6% |
| Threes More (lines 0.5, 1.5) | 34 | 61.8% | 63.6% |
| Points Less | 23 | 52.2% | 57.3% |
| Points More | 11 | 54.5% | 51.0% |

Threes Less by tercile (cuts fixed from the 2026-27 feature distribution):

| Feature | Low | Middle | High |
|---|---|---|---|
| `wosh` (≤ 0.617, ≤ 0.747, above) | 34: 52.9% vs 63.0% | 39: 66.7% vs 64.2% | 47: 70.2% vs 63.5% |
| `wo36` (≤ 3.14, ≤ 4.37, above) | 25: 60.0% vs 62.9% | 54: 68.5% vs 64.7% | 41: 61.0% vs 62.6% |
| `das` (≤ −0.036, ≤ 0.034, above) | 22: 68.2% vs 62.7% | 21: 66.7% vs 63.9% | 32: 59.4% vs 63.4% |

The largest gap (pull-up-heavy shooters, Less at 52.9% vs 63.0%) is 1.2 binomial standard errors. The `das` row leans the way the box effect predicts (Less legs do worse against leaky defences, −4.0 vs +5.5) at 0.7 standard errors. Neither supports a rule. Dabble's threes legs sit at 50–65%, the region where the box effect is largest (§6.3, mid rungs), so this is the one place worth a forward shadow test (§10).

### 6.5 Test E: tail totals and alt spreads [V]

266 games with both teams at ≥ 5 prior games. Naive SE of r is 0.061.

| Pair | r |
|---|---|
| `gwo` vs total − close | −0.103 |
| `gwo` vs \|total − close\| | −0.106 |
| `g3` (plain volume) vs total − close | −0.066 |
| `gsh` (set share) vs \|total − close\| | −0.114 |
| `gwo` vs \|margin − spread\| | +0.028 |
| `gwo` vs closing total | +0.038 |

By `gwo` tercile (89 / 89 / 88 games): mean residual +1.5, +0.8, −0.3; residual SD 19.6, 15.4, 16.3; share with |residual| ≥ 20: 31.5%, 20.2%, 13.6%; share with |residual| ≥ 15: 47.2%, 31.5%, 40.9%.

CLA-085 walk-forward legs (147 test games; 49 / 45 / 53 per tercile), hit rate:

| Leg | Low `gwo` | Middle | High `gwo` | Model `pc` |
|---|---|---|---|---|
| NO Over, line + 20 | 85.7% | 88.9% | 90.6% | 88.0% |
| NO Over, line + 25 | 98.0% | 93.3% | 94.3% | 92.4% |
| NO Over, line + 30 | 98.0% | 97.8% | 96.2% | 95.3% |
| YES Over, line − 20 | 85.7% | 91.1% | 94.3% | 88.2% |
| YES Over, line − 25 | 93.9% | 95.6% | 94.3% | 91.5% |
| NO favourite −20 | 95.9% | 93.3% | 90.6% | 91.3% |
| NO underdog +15 | 87.8% | 97.8% | 90.6% | 91.8% |

- The hypothesis was that open-three-heavy games have fatter tails. The data lean the other way (r = −0.11), and the low-`gwo` tercile has more ±20 misses.
- That lean is not stable: it is non-monotone at ±15 and reverses at the +25 rung (98.0% vs 94.3%). It was found after looking at several cuts.
- **C3 is rejected.** No booster rule follows. The closing total already carries three-point volume (`gwo` vs close r = 0.04, so there is no residual direction either).

### 6.6 Audit check: is production missing an opponent term? [V]

All 17 dates, eligible legs, YES orientation. Residual = outcome − probability; contrast is high minus low `das` tercile.

| Probability | Threes (3,209 legs) | Points (3,226 legs) |
|---|---|---|
| Production raw model `mp` | +0.3 ± 1.2 points | −1.7 ± 1.5 |
| Production calibrated `cp` | −0.8 ± 1.2 | −1.9 ± 1.3 |
| Kalshi mid | −1.0 ± 1.2 | −1.9 ± 1.3 |

Brier: threes `mp` 0.1336, `cp` 0.1312, mid 0.1313; points 0.1492, 0.1450, 0.1450.

No probability in use leaves an opponent-allowance gradient. A post-mortem that tags a busted threes ceiling "opponent conceded open threes" would be describing something the price already held.

### 6.7 Existing gate rule that bounds any use [R][V]

`research/live_snipe/preplacement_gate.py:159-160` sets `NBA3PT_NO_VETO_PRICE = 0.80` (BP-59, Dec 23): any `KXNBA3PT` NO leg with side ask or mid at 80c or more is refused. File state: 4,060 lines, last commit `093b45bf6` (Dec 26, 5:50 PM PT), no uncommitted diff when read.

So a threes NO-ceiling veto has nothing left to veto at 80c+. On this panel those legs hit 94.1% against a 93.3% mid and a 94.2% ask (661 legs, 17 dates) [V]: at the ask they were roughly break-even. BP-59 was decided on ROI and this report does not reopen it.

---

## 7. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | No twin feature improves 85c+ or 90c+ floors against the mid. Box floors show no opponent effect in two seasons | None. Keep selecting floors on the fresh mid and width |
| Right-tail breakouts / NO ceilings | Opponent allowance shifts threes ceilings by about ±1.2 points; the mid and production both hold it | None. Do not add an opponent-threes tilt on top of a market anchor (it would double count) |
| Extreme tail-total / spread boosters | r ≈ −0.1, unstable across rungs | None |
| Dabble 16-leg accuracy | 120 legs, no significant cell; the mid-probability region is where an unpriced effect would be largest | Shadow columns only (§8). Slips stay at 16 legs |
| Combo multiplier efficiency | No leg probability changes | None |
| Pre-bet / post-mortem auditing | Production residual is flat in `das` | Do not add a miss-pattern tag for it |

If a ceiling rung is at its exposure cap, the standing rule applies unchanged: switch to a different player. Nothing here ranks replacement players.

---

## 8. Shadow output schema

File: `research/claude_architect/reports/CLA-141_scripts/shadow/wo3_twin_<slate_date>.jsonl`, one row per (slate date, player). Written by the prototype in §9. Never read by a gate, builder or placer.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla141.wo3_twin.v1` |
| `slate_date` | date | US Eastern slate date; only games before it are read |
| `generated_at_utc` | timestamp | Must precede the first tip of the slate |
| `sport` | string | `NBA` |
| `athlete_id`, `player`, `team`, `opp` | string | ESPN id and abbreviations |
| `source` | string | `espn_pbp_twin` (later `nba_stats_ptshot` if §11 is built) |
| `is_true_tracking` | bool | `false` for the twin |
| `source_max_game_date` | date | Latest game used; must be < `slate_date` |
| `prior_games`, `prior_min`, `prior_3pa` | number | Sample behind the player features |
| `wo_share`, `wo_strict_share`, `pullup_share` | number | §3.2 `wosh`, `wost`, `push` |
| `wo36`, `wo_strict36`, `tpa36` | number | §3.2 `wo36`, `o36`, `t36` |
| `opp_prior_games` | int | Opponent team-games behind the allowance |
| `opp_wo_allowed`, `opp_3pa_allowed`, `opp_wo_share_allowed` | number | §3.2 `das`, `dat`, `dash` |
| `xwo` | number | `wo36 × opp_wo_allowed` |
| `eligible` | bool | `prior_games ≥ 5` and `opp_prior_games ≥ 5` |
| `flag_open_volume_vs_leaky` | bool | `wo36 > 4.37` and `opp_wo_allowed > 0.034` (upper-tercile cuts from 2026-27) |
| `action` | string | Always `SHADOW_ONLY` |

Grading join (after settlement), one row per placed or tracked leg: `ticker` or Dabble leg id, `side`, `threshold`, `bid`, `ask`, `mid`, `width`, `cal_p`, `result`, plus the shadow row's fields. Legs with width over 4c are stored but excluded from scoring.

---

## 9. Prototype

`research/claude_architect/reports/CLA-141_scripts/cla141_wide_open_twin_shadow.py` implements §3 and §8. **It was never executed** (Python is refused in this runner). Run `--selftest` first; it checks the shrinkage arithmetic and that a same-date row cannot leak.

Core logic:

```
for each final game g with date < slate_date:
    for each 3PA play p (skip Heave / No Shot):
        set    = p.type in {"Jump Shot", "Jump Shot Bank"}
        corner = p.coordinate.y <= 10
        prev   = play before p, same period
        trans  = prev is DefReb by shooter's team or Turnover by other team, clock gap <= 7 s
        kick   = prev is OffReb by shooter's team, clock gap <= 5 s
        strict = set and (corner or trans or kick)
        add to player[p.shooter] and to allowed[opponent of p.team]

league = sums over all rows with date < slate_date
for each player with a game tonight:
    assert every input row has date < slate_date
    wo_share = (S3 + 10 * league.set_share) / (T3 + 10)
    wo36     = 36 * (S3 + 100 * league.set_per_min) / (MIN + 100)
    opp_wo_allowed = ((AS3 + 5 * league.set_allowed_pg) / (n + 5)) / league.set_allowed_pg - 1
    xwo      = wo36 * opp_wo_allowed
    write shadow row with action = "SHADOW_ONLY"
```

Scoring (run weekly on settled legs, mid as the baseline):

```
keep legs with width <= 0.04 and eligible == true
x  = logit(mid_yes);  p0 = sigmoid(a + b * x)        # a, b from earlier dates only
q  = sigmoid(logit(p0) + d * z(feature))              # d from earlier dates only
report n, dates, hit, mean mid, Brier(p0), Brier(q), delta with date-clustered SE,
       and hit - mid by tercile of the feature for YES >= 0.85 and for Dabble legs
```

The jq equivalents that produced every table are in `CLA-141_scripts/README.md`.

---

## 10. Promotion criteria

Pre-registered. One primary cell per use, so the false-pass rate stays at the single-test level. (Scanning 30 cells at z ≥ 2.5 would pass something 17% of the time by chance; at z ≥ 2, 50% [V].)

**P1 — Dabble threes legs (the only use kept alive).**
- Feature: `opp_wo_allowed`, high tercile (> 0.034) vs low tercile (≤ −0.036). Direction fixed in advance: More legs do better and Less legs do worse against the high tercile.
- Baseline: the slip probability `pf` (or the Dabble no-vig price where recorded).
- Pass: signed (hit − `pf`) contrast ≥ 5 points with z ≥ 2.5 on ≥ 400 graded legs over ≥ 30 slip dates, same sign in both halves by date, and the plain control `opp_3pa_allowed` does not do as well (paired ΔBrier z ≤ −2). At roughly 5 joined threes legs per slip date so far (25 slip dates in 66 days), 400 legs is about 80 slip dates, close to a full season at the current rate. The slow accrual is itself a reason not to wait on it.
- Fail and close: contrast under 2 points or wrong sign at 400 legs.

**P2 — Kalshi `*PROT` threes YES floors (1+ threes).**
- Feature: `opp_wo_allowed` low tercile (stingy perimeter defence) as a floor veto. Seen here at 81.3% vs 91.5% on 32 legs.
- Pass: flagged legs hit ≥ 5 points under the mid with z ≥ 2.5 on ≥ 250 flagged legs at width ≤ 4c, sign held in both halves. With the measured design effect of 1.5, a 5-point shortfall needs about 244 flagged legs; a 3-point shortfall needs about 680 [V]. At about 3 flagged legs per slate date, 250 legs is roughly 85 slate dates.
- If passed, the action is a veto that swaps to a different player. It never removes `*PROT` and never moves to a tighter rung.

**Not eligible for promotion on the twin:** threes NO ceilings (priced; refused at 80c+ by BP-59), points legs, tail totals, alt spreads.

**For the true tracking field (§11),** the bar is the same Test A: ΔBrier z ≤ −2.5 against the mid on ≥ 1,500 out-of-sample legs over ≥ 25 dates in the pre-registered cell, plus a paired win over the twin (`das`) and over plain `dat`.

---

## 11. If the true field is ever collected

Source per the catalog [R]: NBA Stats `leaguedashplayerptshot` with `CloseDefDistRange = "6+ Feet - Wide Open"`; fields `FG3A`, `FG3M`, `FG3A_FREQUENCY`. Team-level opponent version via the team endpoint with `Opponent` measure [U]. The catalog reports that every NBA Stats probe in its audit timed out, so availability is unconfirmed.

Collection rules that make a backtest possible:

1. One snapshot per day, pulled with `DateFrom` = season start and `DateTo` = the day before the slate. Store the pull timestamp. Never overwrite.
2. Store all four defender-distance bands (0–2, 2–4, 4–6, 6+ ft), so shares are computed from counts and not from the vendor's rounded frequency.
3. Player and team-opponent tables both, same `DateTo`.
4. Reject a snapshot whose `DateTo` is on or after the slate date.

A season-to-date pull made today cannot be joined to earlier games (single-snapshot leak, CLA-085). Backfilling with dated windows is the only valid history. Expected value, given §6: the twin's defence signal is already priced, and the remaining upside is the part of defender distance that shot type does not capture. Tests B and C put the size of the priced part at about ±1.2 points on a ceiling. I would not put engineering time into this ahead of items with a live effect against the price.

---

## 12. Limits

- **The defined metric was not tested.** Every result is for a shot-type twin whose fidelity to defender distance is unknown (§4.1).
- **Real-leg evidence is 17 slate dates in one month** (11 test dates). Standard errors on 90c+ cells are 1–3 points; a 2-point unpriced effect cannot be excluded there. The box-level tests bound the total effect, priced or not, at about ±1.2 points for ceilings.
- **Test B and C baselines are simple.** They condition on the player having played (DNPs excluded). Test C has no minutes. Their job is to detect whether an effect exists, not to price legs.
- **The Test A panel is tracker legs, not placed tickets.** `*PROT` series are not in it (CLA-125), so Protected floors are represented by their standard-series twins.
- **Tercile cuts** for the Dabble table and the prototype flag come from the 2026-27 feature distribution; ESPN's label drift (§4.1) means `wosh` cuts will need re-deriving each season.
- **2025-26 teams** are inferred from each player's shots; a traded player with no attempt in his first game for a new team is dropped for that game.
- **ESPN summary coverage** is 344 of about 457 games played in 2026-27 [R]; only 13 games fall between Nov 16 and Nov 30 [R], so as-of sums skip most of that stretch.
- One row in the 2025-26 folder is dated 2026-10-20; it sits in the last test fold and changes nothing.

---

## 13. Files

All under `research/claude_architect/reports/CLA-141_scripts/`.

| File | Rows | Content |
|---|---|---|
| `sh.jsonl` | 344 | Per game, every 2026-27 three-point attempt: shooter, team, made, type label, x, y, transition flag, kick-out flag, assisted, period, clock, distance |
| `sh_2526.jsonl` | 1,237 | Same for 2025-26 (no coordinates), plus players who appeared and teams |
| `pgx.jsonl` | 8,266 | 7,578 player-game rows (`k:"p"`) and 688 team-game rows (`k:"t"`) with shot-class counts for and allowed |
| `f141.jsonl` | 2,927 | As-of features on the CLA-067 eligible player-games, with baseline means and outcomes |
| `f2526.jsonl` | 18,873 | 2025-26 as-of features and outcomes |
| `legs141.jsonl` | 6,890 | Real Kalshi threes and points legs joined to as-of features |
| `wf_legs.jsonl` | 5,197 | Test A out-of-sample rows: baseline, 11 feature arms, z-scores, fold weights |
| `fold_tpm.json`, `fold_pts.json` | 6 folds each | Test B fits and test rows (threes, points) |
| `fold_2526.json` | 6 folds | Test C fits and test rows |
| `res_box_tpm.json`, `res_box_pts.json` | — | Test B aggregates (regions, features, terciles) for threes and points |
| `dab141.jsonl` | 235 | Dabble legs joined to features |
| `tot141.jsonl` | 341 | Game-level twin features with closing lines and residuals |
| `cla141_wide_open_twin_shadow.py` | — | Prototype, never executed |
| `README.md` | — | Field guide and the jq programs |

The points aggregate uses regions at 0.80 / 0.75 / 0.20 / 0.15 because the points baseline never reaches 0.90 (§6.2).

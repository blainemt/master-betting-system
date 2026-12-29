# CLA-506: Cross-sport transfer of the 8+ defender box rate

**Worker 8 · Claude Architect · December 28, 2026 (PT), 11:58 PM Dec 27 to about 12:25 AM**
**Catalog item:** NFL-09, "8+ defender box rate" (`research/discovery/niche_micro_stats_catalog.md:47`)
**Status:** research and spec only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No game result from December 27, 2026 onward was used (one disclosure in §2.2).
**Personas:** Devon (builder) for §3–§7, Maya (red team) for §8, Sora (explorer) for §9.
**Prior briefs on this item:** CLA-135 (walk-forward), CLA-225 (prototype and parquet decode), CLA-320 (leg rules), CLA-414 (post-mortem). This brief does not repeat them; it cites them and adds the one test none of them ran.

---

## 0. Answer first

1. **The idea is that the defence commits extra bodies to stop the offence's primary option.** The question is whether knowing that commitment ahead of time changes a leg's hit probability beyond what the line already says. Every core sport has an analog: run-stop commitment (NFL, NCAAF), paint packing and help on the star (NBA, NCAAB zone and pack-line), shot-blocking collapse in the slot (NHL), and fielding alignment or pitching around the star (MLB).
2. **The transfer has already been tested in four of the six sports, and it is null on every leg class we bet.**

   | Sport | Brief(s) | Result |
   |---|---|---|
   | NFL | CLA-225, CLA-320, CLA-414 | Box rate: 90%+ rushing floors null (403 test legs); 24 floor cells at 75–90%+ with \|z\| ≤ 1.4; recalibration by box cell makes walk-forward Brier worse |
   | NHL | CLA-150, CLA-240, CLA-335, CLA-429 | Block collapse: null at 90%+; tail totals null on 324 games; recommended for retirement |
   | NBA | CLA-142, CLA-143, CLA-150 | Paint and zone allowance: null on 90%+ threes, points and rebounds legs and on totals; 47 of 342 cells worse, 2 better |
   | NCAAB | CLA-143, CLA-162 | Zone and pack-line suppression: floor effect goes to zero once the implied team total is in the baseline; tail totals null |

3. **New test in this brief: NFL box rate on game totals, team totals and margins (§3).** This used the real as-of stacked-box rate (COS-061, decoded by CLA-225) on 521 regular-season games from 2023 to 2025, against closing lines from `data/raw/nfl_games.csv`. No earlier brief had tested totals with the real column.

   | Market | Slope vs close (cluster-robust) | Note |
   |---|---|---|
   | Team points vs implied team total, per SD of the opposing defence's rate | +0.15 points (SE 0.27, z 0.56, n 1,042) | Rules out effects above about 0.7 points per SD |
   | Game total residual vs the sum of both rates | +0.27 points (z 0.68, n 521) | Sign flips across seasons: +0.95, +0.44, −0.56 |
   | Home margin vs the rate difference | −0.06 points (z −0.14) | |

   Walk-forward (train on earlier seasons, test on the next one), the box tilt did not improve Brier on any of 20 tail-event cells (thresholds ±7, ±10 and ±14 points from the close). On the over tail it made Brier *worse* (+15.7 and +26.3 ×10⁻⁴ at +10 points; z 0.64 and 2.35 in the wrong direction). The box rate is nearly independent of the market: correlation −0.05 with the total line and 0.03 with the absolute spread. So it is not priced, and it also does not predict scoring.
4. **The one transferable pattern is "commitment shows in the middle of the distribution, never at the floor".** Against our own model baselines (not prices):
   - NFL rung-50 rushing legs facing light boxes hit 45.1% against 40.2% rated (z 3.6, CLA-320).
   - NHL shots NO legs rated 60–90% lean the right way by +4.0 ± 1.0 pp (CLA-150).

   Neither holds at 85%+, and neither has been confirmed at real prices. Real Dabble NHL legs ran the wrong sign (CLA-150), and there are only two Dabble rushing legs. Floors are volume and script legs: an NFL rushing floor correlates +0.15 to +0.20 with the player's own team winning (CLA-320).
5. **Not yet tested:**
   - **NCAAF:** no box count exists. ESPN play text carries a `Shotgun` tag on about 40,000 plays, which is a formation stand-in only. Kalshi lists no NCAAF player props in our ledger, only game, spread, total and team-total series.
   - **MLB:** Statcast `if_fielding_alignment` and `of_fielding_alignment` exist only in a one-day sample, and the season is off.

   Both are specced in §6, with expected effects of about 0 pp at our floors.
6. **Impact on winning legs today: none. No live change is recommended.**
   - Protected `*PROT` YES floors: no box or commitment rule.
   - Booster vetting: keep current NHL NO Over 9.5 vetting as is.
   - Dabble 16-leg slips: no rule.
   - Multiplier efficiency: no change, because no veto means no lost multiplier.

   The only deliverable is an inert shadow column, `cla506.commit.v1` (§6.2), for pre-bet and post-mortem audit. About 42 tests were run in this brief (§8.3); the largest |z| was 2.35, in the harmful direction.

---

## 1. Mechanism and per-sport analog

The NFL-09 catalog item is the share of a back's carries against 8 or more defenders in the box (NGS `percent_attempts_gte_eight_defenders`, FTN `n_defense_box`). The general mechanism has three parts:

- **(a) Commitment.** A defence moves extra resources onto the offence's primary option: an eighth man in the box, help defence on the star, a collapsed slot, a shift.
- **(b) Trade-off.** The commitment lowers that option's efficiency and frees the alternative: the pass, the kick-out three, the point shot, the opposite field.
- **(c) Leg relevance.** If (a) is known before the game and is not in the line, it moves the target player's distribution (floor, median, right tail) and the game's scoring distribution (tail totals).

The transfer test is the same in every sport. Is the commitment persistent and observable before the game? Does it add hit-rate information beyond volume, the spread and the total, and ultimately beyond the Kalshi mid?

| Sport | Analog of the 8+ box | Observable on disk, as-of? | Control that must be in the baseline | Leg classes touched | Verdict (this brief + prior) |
|---|---|---|---|---|---|
| **NFL** | Real 8+ box share faced (FTN/NGS) | **Partly.** Raw FTN/NGS/participation files sit in `/workspace/nfl_cos050_051/raw`, unreadable from this runner. The decoded COS-061 parquet gives 2023–2025 as-of rates (`CLA-225_scripts/tactical_box.jsonl`). **No 2026 box count anywhere in the repo** | Spread (CLA-135: the baseline under-uses it at floors, z 4.3), carries, own-team result | Rushing floors (`KXNFLRSHYDSPROT`), NO ceilings, 100+ breakouts, totals, team totals, spreads | Floors null (CLA-225/320); recalibration worsens Brier (CLA-414); totals, team totals and margins null (**§3**) |
| **NCAAF** | Same mechanism | **No box count.** ESPN text in `data/raw/cfb/summary/` tags `Shotgun` on about 40,245 plays; under-centre is almost never tagged (1) | Spread, total, tempo | Kalshi has only `KXNCAAFGAME`, `KXNCAAFSPREAD`, `KXNCAAFTOTAL`, `KXNCAAFTEAMTOTAL` in the placed ledger; no player props | Not tested. The NFL team-level null (§3) implies about 0. **Low priority** |
| **NBA** | Help and paint packing on the star; zone of attempts allowed | **Twin only.** ESPN shot coordinates (CLA-142/143); no double-team labels; optical tracking not public | Scoring volume, implied team total, mid | Star points floors (`*PROT`), threes, rebounds, assists (mirror), tail totals | Null on 90%+ legs and totals (CLA-142, CLA-143, CLA-150 NBA block analog) |
| **NCAAB** | 2-3 zone and pack-line (paint packing → three-point rate allowed) | **Twin only.** Rim-share extract `CLA-143_scripts/cbb_rim.jsonl`, suppression features in `CLA-162_scripts/ts_feat.jsonl` | Implied team total (`imp_rel`) | Research only; **NCAAB legs are excluded from live tickets** | Floor effect goes to zero with the implied total in the baseline; tail totals null (CLA-143, CLA-162) |
| **NHL** | Shot-blocking collapse in front of the net | **Yes.** Play-by-play blocks with the teammate-block trap (CLA-150) | Shots allowed (r −0.57 with block rate), production v3 pmf | `KXNHLPTS` floors and NO ceilings, NO Over 9.5 boosters, Dabble SOG | Null at 90%+; tail totals null on 324 games; does not forecast realised blocks on the placed panel (r −0.015, CLA-429) |
| **MLB** | Fielding alignment (infield shade, "strategic", four-outfielder) and pitching around the star | **One day only.** `research/mlb_specialist/samples/sc.csv` labels: Standard 7,045, Infield shade 1,216, Strategic 541 (infield and outfield columns pooled) | Batter quality, park, pitcher | Hits floors, total bases, HR tails, game total tails | Spec for spring 2027 (§6.3). The 2023 shift restriction caps the effect |

---

## 2. Data and look-ahead control

### 2.1 Sources

| File | Use | Rows |
|---|---|---|
| `research/claude_architect/reports/CLA-225_scripts/tactical_box.jsonl` | COS-061 as-of opponent stacked-box rate `d8` and mean box `dbox` per player-game, 2023–2025 | 8,134 player-games, 561 games |
| `data/raw/nfl_games.csv` | nflverse schedule: final scores, closing `spread_line` (home favoured +), `total_line` | 7,548 games (2023–2025 used) |
| `research/mlb_specialist/samples/sc.csv` | Alignment label counts only | 4,424 pitches |
| `data/raw/cfb/summary/401*.json` | Formation tag counts only | 628 summaries |
| Placed ledger `data/real_kalshi_combos.jsonl` | Series token counts only (which markets exist) | — |
| Prior extracts (CLA-142, 143, 150, 162, 225, 320, 414, 429) | Cited, not rebuilt | — |

### 2.2 Timing rules

- **As-of feature.** `d8` is COS-061's shift(1) rolling value, so it uses only earlier games. I centre it within each week over the defences that play that week (`d8z`). Every input is a pre-game value of the same slate, so the feature is known before kickoff. Week 1 is dropped, because COS-061 sets every defence to 0.20 there (CLA-225 trap).
- **Level break.** COS-061's rate falls from 0.178 (2023) to 0.122 (2024) and 0.112 (2025). Week-centring removes this, which is why the raw column is never used.
- **Chronological walk-forward.** Fold 1 trains on 2023 and tests on 2024. Fold 2 trains on 2023–2024 and tests on 2025. Slopes and residual SDs come from the training seasons only.
- **Holdout.** No NFL game from 2026 was used in §3, and no result from December 27, 2026 or later was opened. **Disclosure:** the NCAAF formation count in §1 read all 628 ESPN summaries by glob, which may include games played December 27 or later. Only an aggregate count of the text tag `Shotgun` was taken; no score or outcome was read or used.

### 2.3 Tooling note

`python3` needed approval in this runner, so every number came from inline `jq`: cluster-robust OLS, Normal tails through the Abramowitz–Stegun erf, and walk-forward Brier. Programs are in `CLA-506_scripts/README.md` and Appendix A. The Python in §6.4 is an **unexecuted** port.

---

## 3. New test: NFL box rate on totals, team totals and margins

### 3.1 Why this test

CLA-225 left tail totals and spreads as "not tested", and CLA-320 tested only the *dependence* between rushing legs and tail totals (+0.008 ± 0.021). Kalshi lists `KXNFLTOTAL` (240 tokens in the placed ledger), `KXNFLTEAMTOTAL` (219) and `KXNFLSPREAD` (857). Extreme tail-total and spread legs are the booster class the standing orders allow. If a stacked-box defence suppresses scoring in a way the close misses, the effect would appear here.

### 3.2 Design (pre-registered before the first run)

- **Unit, team points.** One row per team-side. y = points − implied team total, where implied home = (total + spread)/2 and implied away = (total − spread)/2. x = `d8z` of the defence that team faced.
- **Unit, game total.** y = home + away − total line; x = `hd8z + ad8z`.
- **Unit, margin.** y = (home − away) − spread; x = `hd8z − ad8z`. A home defence that stacks more than the away defence should help the home margin if stacking suppresses scoring.
- **Inference.** OLS slope with season-week cluster-robust SE (51 clusters).
- **Tails.** Events y ≥ +k and y ≤ −k for k = 7 and 10 (team) and k = 10 and 14 (game and margin). Terciles cut at ±0.43 SD (single defence) and ±0.61 SD (sum or difference).
- **Walk-forward Brier.** Normal residual model. Baseline: train-season mean and SD. Feature arm: train-season slope, with the SD of the residual after the slope. Brier difference with cluster t; negative means the feature helps.

### 3.3 Sample

521 regular-season games (week > 1, lines and scores present): 161 in 2023, 178 in 2024 and 182 in 2025, giving 1,042 team-sides. Mean total residual is +1.64 points (51.2% overs); the residual SD is 13.36. The feature is close to independent of the market:

| Correlation | Value |
|---|---|
| `hd8z + ad8z` vs total line | −0.049 |
| `hd8z + ad8z` vs \|spread\| | +0.025 |
| `hd8z` vs spread | −0.012 |
| `hd8z` vs `ad8z` | −0.027 |

### 3.4 Slopes (points per SD of week-centred stacked-box rate)

| Target | Pooled slope (SE, z) | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| Team points vs opposing defence | +0.149 (0.267, 0.56) | +0.40 (z 0.78) | +0.39 (z 0.86) | −0.30 (z −0.74) |
| Game total vs sum of both defences | +0.27 (0.399, 0.68) | +0.95 (z 1.27) | +0.44 (z 0.63) | −0.56 (z −0.96) |
| Home margin vs home minus away | −0.06 (0.412, −0.14) | +0.01 | −0.32 | +0.06 |

If stacking suppressed scoring, the team and total slopes would be negative. They are slightly positive and change sign in 2025. The 95% interval for the team slope (−0.37 to +0.67 points per SD) rules out any team-total effect larger than about 1.7 pp on a 7-point tail (0.67 × 0.026). At SD 13.4, the Normal density at the +7 tail is about 0.026 per point.

### 3.5 Tail rates by tercile (in-sample, all three seasons)

**Game total vs close, by `hd8z + ad8z` tercile**

| Tercile | n | Mean residual | ≥ +10 | ≤ −10 | ≥ +14 | ≤ −14 |
|---|---|---|---|---|---|---|
| Light boxes (low) | 184 | +1.02 | 26.6% | 21.2% | 19.6% | 12.5% |
| Middle | 179 | +1.89 | 26.3% | 16.2% | 14.5% | 11.7% |
| Heavy boxes (high) | 158 | +2.07 | 22.8% | 20.3% | 17.1% | 7.6% |
| All | 521 | +1.64 | 25.3% | 19.2% | 17.1% | 10.7% |

- For a **NO Over (close + 14)** booster, heavy-box games hit 82.9% and light-box games 80.4%. The difference is 2.5 pp with an SE of about 4 pp.
- The ≤ −14 cell (7.6% vs 12.5%) is about z 1.5 and is not monotone across terciles.

**Team points vs implied, by opposing-defence tercile**

| Tercile | n | ≥ +7 | ≤ −7 | ≥ +10 | ≤ −10 |
|---|---|---|---|---|---|
| Low | 414 | 25.6% | 22.5% | 17.1% | 12.8% |
| Middle | 325 | 23.1% | 19.4% | 15.4% | 11.4% |
| High | 303 | 24.1% | 21.1% | 16.2% | 11.9% |

**Margin vs spread, by `hd8z − ad8z` tercile:** ≥ +14 is 19.3%, 9.8% and 15.0%; ≤ −14 is 11.2%, 9.8% and 14.4%. This is U-shaped, the pattern noise produces.

### 3.6 Walk-forward Brier (feature arm minus baseline, ×10⁻⁴; negative helps)

| Target | Event | Fold 1 (test 2024) | Fold 2 (test 2025) |
|---|---|---|---|
| Game total | ≥ +10 | +15.67 (t 0.64) | **+26.32 (t 2.35, harmful)** |
| Game total | ≤ −10 | +4.56 (t 0.36) | +4.19 (t 0.35) |
| Game total | ≥ +14 | +15.87 (t 0.78) | +11.80 (t 1.44) |
| Game total | ≤ −14 | −1.08 (t −0.11) | −1.54 (t −0.26) |
| Team points | ≥ +7 | +0.47 (t 0.06) | +1.10 (t 0.20) |
| Team points | ≤ −7 | −8.16 (t −1.82) | +5.17 (t 1.28) |
| Team points | ≥ +10 | −1.05 (t −0.20) | −0.43 (t −0.15) |
| Team points | ≤ −10 | −2.58 (t −0.80) | +1.89 (t 0.79) |
| Margin | ≥ +14 | +0.04 (t 0.51) | −1.69 (t −0.95) |
| Margin | ≤ −14 | −0.01 (t −0.06) | +0.57 (t 0.36) |

No cell helps in both folds with |t| ≥ 1. The training slopes for the game total (+0.95, then +0.66) pointed toward overs, and the test seasons did not follow.

**Verdict:** the stacked-box rate carries no information about NFL scoring beyond the close. It is not a tail-total, team-total or spread booster input. This closes the last untested NFL-09 leg class.

---

## 4. Evidence by sport, with expected leg effects

Effects are stated against the leg's true hit probability at the rungs we bet. "≈ 0" means the best estimate is inside ±1 pp and no test has rejected zero at real prices.

### 4.1 NFL (the source)

- **Protected rushing floors (`KXNFLRSHYDSPROT`, 85–90%+).** About 0. CLA-225 found Brier +0.0015 on 403 week-centred test legs. CLA-320's 24 floor cells had \|z\| at most 1.4. CLA-414's box-cell recalibration worsened 2024 Brier at z +2.3 to +2.7.
- **Median rungs (rung 50).** +4.9 pp in the light-box cell against the CLA-081 model (z 3.6, all three seasons, CLA-320). This is not tested against the mid, and the rung is not a betting rung for Kalshi.
- **Breakouts (100+).** The light-box lead failed in 2023 (CLA-320). About 0.
- **NO ceilings.** The light-box veto lead failed in 2023 (CLA-320). Real misses come from rung selection: NO legs at 80–89c hit 63% against an 84c price (CLA-414). About 0 from box rate.
- **Totals, team totals and spreads.** About 0 (§3).
- **Data.** No 2026 box count exists. Every live tag stays `NO_BOX_SOURCE` until a 2026 FTN or NGS pull lands (CLA-225 schema `cla225.nfl09.v1`).

### 4.2 NCAAF

- **Mechanism.** Identical to the NFL, and college defences vary more, so commitment could vary more too. But the NFL team-level null in §3 is the closest evidence, and no NCAAF player market exists on Kalshi in our ledger.
- **Expected effect on totals and spreads:** about 0 (prior from §3; less than 1 pp at ±10-point tails).
- **Data.** The ESPN `Shotgun` tag gives a team's shotgun-rush share and a defence's faced shotgun-rush share. This is a formation stand-in, not a box count. CLA-135's NFL stand-in correlated 0.004 with the real stacked rate (CLA-225), so a stand-in null would be uninformative and a stand-in hit would need replication.

### 4.3 NBA

- **Mechanism.** Help defence and paint packing on a star lower his rim efficiency and raise his kick-outs: more assists for him, more threes for teammates.
- **Evidence.**
  - CLA-142: opponent attempt-frequency allowance persists (slope 0.61), but accuracy allowed does not. Null on 90%+ threes and points legs and on totals.
  - CLA-143: opponent paint allowance transfers weakly (r 0.21). Of 342 cells, 2 improve at z ≤ −2 and 47 worsen.
  - CLA-150: the NBA block-rate analog is null on real 90c+ points and rebounds legs.
- **Expected effect on protected star points floors:** about 0. On assists, the mirror side: untested directly, with a prior of about 0 given CLA-143's null on paint-assist twins.
- **Data gap.** Double-team and help labels exist only in optical tracking, which is not public.

### 4.4 NCAAB (research only; NCAAB legs are excluded from live tickets)

- **Mechanism.** A 2-3 zone or pack-line defence concedes threes to protect the paint.
- **Evidence.**
  - CLA-162: defensive suppression is real but purely additive; the player floor effect goes to exactly zero once the market-implied team total is in the baseline; tail totals null.
  - CLA-143: NCAAB rim share null on tail totals.
- **Expected effect:** about 0, with no live use regardless.

### 4.5 NHL

- **Mechanism.** A collapsing, shot-blocking defence lowers shots on goal for a given attempt volume.
- **Evidence.**
  - CLA-150: null at 90%+ (shots floors −0.0 ± 2.5, points NO −0.2 ± 0.8); tail totals and margins null on 324 games.
  - CLA-429: on placed panels the index correlates −0.015 with realised blocks; the low-block veto would remove 955 winners to cut 157 misses; retire.
  - Mid-band shots NO legs at 60–90% lean right (+4.0 ± 1.0), but there is no Kalshi shots market, and real Dabble NHL legs ran the wrong sign.
- **Expected effect on NHL NO Over 9.5 boosters:** about 0. No change to goalie, xG and referee vetting.

### 4.6 MLB

- **Mechanism.** (i) Alignment. Infield shade and strategic or four-outfielder looks against pull hitters lower BABIP on grounders; the 2023 restriction (two infielders on each side, on the dirt) caps this. (ii) Pitching around the star. Lower zone rate and intentional walks raise walks and cut hits and total bases.
- **Expected effect.** Hits 1+ floors (75–85% rungs) −1 to −2 pp for extreme pull hitters against heavy-alignment defences. This is a prior, not a measurement. My recollection of public pre-restriction shift studies is a BABIP effect on pulled grounders of tens of points, but web access is withheld in this runner, so that figure is unverified. The restriction removes most of it in any case. HR and total tails: about 0.
- **Data.** Statcast `if_fielding_alignment` and `of_fielding_alignment` per pitch (Baseball Savant, free). On disk there is only one day. The season is off until spring 2027, so this is spec only.

---

## 5. Impact on each leg class we bet

| Leg class | Does the commitment analog move true hit probability? | Action |
|---|---|---|
| **Protected `*PROT` YES star floors** (NFL rushing, NBA points, NHL points) | No. Floors are volume and script legs. NFL rushing floor vs own-team result correlation is +0.15 to +0.20 (CLA-320). Commitment features are null at 85%+ in all four tested sports | None. Keep the existing `*PROT` YES 96c+ class rule and the switch-player rule |
| **Right-tail breakouts** | Light-box breakout lead failed in 2023 (NFL); NHL right tail −2.3 ± 0.7 against the model only | None |
| **Independent extreme tail-total / spread boosters** | No (§3: NFL totals, team totals and margins; NHL 324 games; NBA and NCAAB totals) | None. NHL NO Over 9.5 vetting unchanged |
| **Dabble 16-leg accuracy** | The only place a mid-band signal could matter. Unconfirmed at real prices: NHL Dabble legs wrong sign; NFL Dabble rushing legs n = 2 | Shadow log only; no slip rule. Slips stay at exactly 16 legs |
| **Combo multiplier efficiency** | No veto, so no multiplier is given up | None |
| **Pre-bet / post-mortem audit** | A commitment column helps explain misses (CLA-414: rushing misses are rung selection, not box) | Add the inert `cla506.commit.v1` column (§6.2) |

---

## 6. Spec: feature definitions, thresholds, shadow schema, prototype

### 6.1 Feature definitions (all as-of, week- or slate-centred)

| Code | Sport | Definition | Source | Centring |
|---|---|---|---|---|
| `nfl_def_box8_z` | NFL | Defence's carry-weighted share of opponent rushes with `n_defense_box ≥ 8` over its previous 8 games, **excluding uncharted rows** (box count 0 or missing). Minimum 60 charted carries | FTN charting or NGS | z within the week's slate of defences |
| `nfl_game_box8_sum_z` | NFL | `home_def_box8_z + away_def_box8_z` | above | none further |
| `ncaaf_def_shotgun_faced_z` | NCAAF | Defence's share of opponent rushes **not** tagged `Shotgun` over its previous 6 games (heavy-formation stand-in) | ESPN play text `(Shotgun)` | z within the week |
| `nba_def_paint_pack_z` | NBA | Opponent rim attempts (≤ 4 ft) per opponent FGA allowed, last 15 games, minus league as-of mean (CLA-143 twin) | ESPN shot coordinates | z within the slate |
| `ncaab_def_zone_proxy_z` | NCAAB | Opponent 3PA/FGA allowed minus that opponent's own as-of 3PA/FGA, last 10 games | ESPN box | z within the slate (research only) |
| `nhl_def_block_collapse_z` | NHL | Opponent shot attempts blocked by this defence ÷ opponent attempts, previous 20 games, **excluding `teammate-blocked`** | NHL api-web play-by-play | z within the slate |
| `mlb_def_shade_vs_batter` | MLB | Share of the defence's pitches to same-handed pull hitters with `if_fielding_alignment ∈ {Infield shade, Strategic}`, last 30 days | Statcast | none; binary flag at ≥ 0.60 |

**Flags (shadow only):** `COMMIT_HEAVY` if z ≥ +0.61 (sum features) or ≥ +0.43 (single defence); `COMMIT_LIGHT` if z ≤ −0.61 or ≤ −0.43; `COMMIT_NONE` otherwise; `NO_SOURCE` when the source has no as-of value for the date. These are tercile cuts of a standard Normal (single) and of a Normal with SD √2 (sum), fixed before any test, not tuned.

### 6.2 Shadow-output schema `cla506.commit.v1` (one JSONL row per leg × feature)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla506.commit.v1"` |
| `slate_date` | str | PT date |
| `sport` | str | One of NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| `game_id` | str | Source game id (ESPN, nflverse or NHL) |
| `leg_ticker` | str or null | Kalshi ticker, or Dabble leg id |
| `leg_class` | str | `prot_floor`, `no_ceiling`, `breakout`, `tail_total`, `team_total`, `spread`, `dabble` |
| `side` | str | `yes` or `no` |
| `team`, `opp_def` | str | Offence and defence codes (Kalshi `JAC` → feed `JAX`; NHL `LA`, `NJ`, `SJ`, `TB` → `LAK`, `NJD`, `SJS`, `TBL`) |
| `feature` | str | Code from §6.1 |
| `value_raw` | float or null | As-of value |
| `value_z` | float or null | Centred value |
| `n_slate` | int | Number of defences in the centring set |
| `flag` | str | `COMMIT_HEAVY`, `COMMIT_LIGHT`, `COMMIT_NONE` or `NO_SOURCE` |
| `source_asof_utc` | str | Timestamp of the newest input game; must be earlier than `start_utc` |
| `start_utc` | str | Game start (check the pool `start_utc` +3 h trap, CLA-303) |
| `mid`, `ask`, `model_p` | float or null | At write time; quotes wider than 5c are tagged `wide` |
| `result`, `actual` | int or null, float or null | Filled after settlement only |
| `written_utc` | str | Write time, which must be before `start_utc` |

The writer must refuse any row whose `source_asof_utc ≥ start_utc`. It must never change a ticket, a leg list or a stake.

### 6.3 Test plan per sport

| Sport | Primary endpoint (one test each, pre-registered) | Data needed | Earliest run |
|---|---|---|---|
| NFL | Rebuild 2023–2026 from raw FTN with §6.1 definitions. Pooled over-orientation slope on rushing rungs 50–100+ against **the mid** (not the model), test seasons 2024–2026, season-week clusters: slope z ≤ −2.58 and walk-forward Brier change z ≤ −2.33 in 2 of 3 seasons | 2026 FTN/NGS pull; graded Kalshi rushing legs with asks (CLA-320 `rush_graded_legs.jsonl` holds 174) | When a 2026 box pull lands |
| NCAAF | Game total residual vs `ncaaf_def_shotgun_faced` sum, 2026 bowl season excluded (holdout); 2026 regular season walk-forward by week | ESPN summaries before Dec 27 | Any time, low priority |
| NBA | Star points floors rated 85%+ against the mid, by `nba_def_paint_pack_z` tercile with an implied team total control | CLA-143 `feat143_all.jsonl` + real legs | Not recommended: two nulls already |
| NCAAB | None (excluded from live tickets; CLA-162 null) | — | — |
| NHL | None (retired by CLA-429) | — | — |
| MLB | Batter hits 1+ legs rated 75–90% by `mlb_def_shade_vs_batter` for pull hitters (pull rate on grounders ≥ 0.60), walk-forward by month, April–June 2027 | Daily Statcast pull | Spring 2027 |

### 6.4 Prototype (Python, **unexecuted** port of the jq programs)

```python
"""cla506_commit.py: inert shadow writer for defensive-commitment features.
Research only. Reads pre-built as-of feature rows; writes JSONL; never touches tickets."""
import json, math, statistics
from collections import defaultdict

SINGLE_CUT = 0.43   # tercile of N(0,1)
SUM_CUT = 0.61      # tercile of N(0, sqrt 2)

def centre_by_slate(rows, key="value_raw", slate="slate_id"):
    """rows: dicts with slate_id, value_raw (as-of). Adds value_z and n_slate."""
    groups = defaultdict(list)
    for r in rows:
        if r.get(key) is not None:
            groups[r[slate]].append(r)
    for g in groups.values():
        vals = [r[key] for r in g]
        m = statistics.fmean(vals)
        sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
        for r in g:
            r["value_z"] = (r[key] - m) / sd if sd > 0 else None
            r["n_slate"] = len(g)
    return rows

def flag(z, cut):
    if z is None:
        return "NO_SOURCE"
    if z >= cut:
        return "COMMIT_HEAVY"
    if z <= -cut:
        return "COMMIT_LIGHT"
    return "COMMIT_NONE"

def shadow_rows(legs, def_feature, feature_name, is_sum=False):
    """legs: dicts with game_id, team, opp_def, start_utc, leg fields.
    def_feature: {(game_id, def_code): {"value_raw", "value_z", "n_slate", "source_asof_utc"}}"""
    out = []
    for leg in legs:
        if is_sum:
            a = def_feature.get((leg["game_id"], leg["home"]))
            b = def_feature.get((leg["game_id"], leg["away"]))
            z = (a["value_z"] + b["value_z"]) if a and b and a["value_z"] is not None and b["value_z"] is not None else None
            asof = max(a["source_asof_utc"], b["source_asof_utc"]) if a and b else None
            raw, n = None, min(a["n_slate"], b["n_slate"]) if a and b else 0
        else:
            f = def_feature.get((leg["game_id"], leg["opp_def"]))
            z = f["value_z"] if f else None
            asof = f["source_asof_utc"] if f else None
            raw, n = (f["value_raw"], f["n_slate"]) if f else (None, 0)
        if asof is not None and asof >= leg["start_utc"]:
            z, raw = None, None          # look-ahead guard
        out.append({
            "schema": "cla506.commit.v1", "slate_date": leg["slate_date"], "sport": leg["sport"],
            "game_id": leg["game_id"], "leg_ticker": leg.get("ticker"), "leg_class": leg["leg_class"],
            "side": leg.get("side", "yes"), "team": leg.get("team"), "opp_def": leg.get("opp_def"),
            "feature": feature_name, "value_raw": raw, "value_z": z, "n_slate": n,
            "flag": flag(z, SUM_CUT if is_sum else SINGLE_CUT),
            "source_asof_utc": asof, "start_utc": leg["start_utc"],
            "mid": leg.get("mid"), "ask": leg.get("ask"), "model_p": leg.get("model_p"),
            "result": None, "actual": None, "written_utc": leg["now_utc"],
        })
    return out

def normal_tail_brier(train, test, k):
    """Walk-forward check used in section 3.6 (Normal residual model).
    train/test: dicts with x (feature) and y (residual vs close). Returns Brier(feature) - Brier(base) for y >= k."""
    phi = lambda v: 0.5 * (1 + math.erf(v / math.sqrt(2)))
    mx = statistics.fmean(r["x"] for r in train); my = statistics.fmean(r["y"] for r in train)
    sxx = sum((r["x"] - mx) ** 2 for r in train)
    b = sum((r["x"] - mx) * (r["y"] - my) for r in train) / sxx
    sd0 = statistics.pstdev([r["y"] for r in train])
    sd1 = statistics.pstdev([r["y"] - my - b * (r["x"] - mx) for r in train])
    d = []
    for r in test:
        hit = 1 if r["y"] >= k else 0
        p0 = 1 - phi((k - my) / sd0)
        p1 = 1 - phi((k - (my + b * (r["x"] - mx))) / sd1)
        d.append((p1 - hit) ** 2 - (p0 - hit) ** 2)
    return statistics.fmean(d)
```

Golden values for a future self-test (from the jq runs): pooled NFL team-points slope +0.149; game-total slope +0.27; fold-2 game-total ≥ +10 Brier difference +26.32 ×10⁻⁴.

---

## 7. Promotion criteria

Nothing in this brief is a promotion candidate. For any commitment feature in any sport to move from shadow to a live leg rule, all of the following must hold, and Blaine must see it and say yes first:

1. **Against the Kalshi mid, not a model.** The mid is the leg probability (CLA-184, CLA-273/274). Model-baseline gains (the NFL rung 50, the NHL mid-band) do not count.
2. **Forward t ≥ 3.0** on legs written by the shadow writer before start, in the leg class where the rule acts (85c+ `*PROT` floors, 85c+ NO legs, tail-total boosters or Dabble legs), with game-clustered SE.
3. **Sample.** At least 400 forward legs in the flagged cell, and the same sign in two disjoint date blocks (the CLA-143 date-half trap).
4. **Ticket value.** A replay on placed tickets must show more tickets rescued than winners removed, net of the multiplier lost. The CLA-429 low-block veto failed this badly: it removed 955 winners to cut 157 misses.
5. **Ledger.** Every version tested is counted in the multiple-testing ledger. Backtest 05 stays first, and the December 27+ holdout stays sealed until the forward window.

---

## 8. Maya (red team)

### 8.1 Threats to §3

- **Selection.** `tactical_box.jsonl` holds only games with a matched rusher row: 557 of roughly 815 regular-season games in 2023–2025. If missing games are systematically low-rushing, the result describes run-relevant games only. That is the population where box rate should matter most, so the selection works against a null, not for one.
- **Feature quality.** COS-061 counts uncharted runs as light boxes and has a level break (CLA-225). Week-centring removes the level, but residual miscoding adds noise and pulls slopes toward zero. A raw-FTN rebuild (§6.3) is the fix. Even so, the confidence interval already excludes team effects larger than about 0.7 points per SD.
- **Power.** The game-total slope SE is 0.40 points per SD, so the minimum detectable effect at 80% power is about 1.1 points per SD, or about 2.5 pp on a 10-point tail. Smaller effects cannot be excluded. They would also be too small to change a 90c booster leg's hit rate by more than about 1 pp.
- **Normal tail model.** NFL scoring is lumpy (key numbers 3, 7, 10, 14). A Normal tail is a coarse probability model. The Brier comparison is relative (same model shape in both arms), so the shape error mostly cancels.
- **In-sample overs (+1.64 points, 51.2% overs).** This is the matched subset, so it is not a market bias claim. It does not affect slope tests.

### 8.2 Threats to the cross-sport conclusion

- **Stand-ins ≠ the stat.** In NBA, NCAAB and NCAAF the "commitment" features are play-by-play twins, not the defence's actual help or zone call. A null on a twin is weaker evidence than a null on the stat. CLA-135's NFL stand-in correlated 0.004 with the real box rate. The NHL analog is direct (blocks are recorded), and it is null.
- **The mid-band pattern is model-relative.** NFL rung 50 (z 3.6) and NHL mid-band (+4.0 ± 1.0) are both measured against our own research models, which may simply be miscalibrated there. Neither has been tested against prices. Treat "commitment shows at the median" as a hypothesis, not a finding.

### 8.3 Multiple-testing count for this brief

| Block | Tests |
|---|---|
| Pooled slopes (team, total, margin) | 3 |
| By-season slopes | 9 |
| Tercile tables (game total, team, margin; 4 events each) | 10 |
| Walk-forward Brier cells | 20 |
| **Total** | **42** |

With a Bonferroni bar at 42 tests, a result needs |z| ≥ 3.2. The largest |z| was 2.35, a *harmful* Brier cell. Nothing survives.

---

## 9. Sora (open exploration and contrarian hypotheses)

These are three non-consensus hypotheses for `research/dreamer/CONTRARIAN_BACKLOG.md`. This brief does not write there; it lists them for the queue owner.

1. **Commitment is a variance lever, not a mean lever (options vega analog).** A stacked box raises the share of stuffs and the share of explosive runs when it is beaten. The yards distribution widens while the mean barely moves. That would leave floors untouched, consistent with every null so far, and would show in the dispersion of yards per carry. Test: the SD of a back's per-carry yards against week-centred `d8z`, 2023–2025, in `tactical_box` games. If it is real, it belongs in the rushing distribution's shape parameter, not in a leg gate. *Devon builds, Maya audits for carry-count confounding.*
2. **The equilibrium null (game theory).** If defences mix box counts optimally, run and pass value equalise across box counts, so box rate *should* carry no scoring information. That is exactly §3. Any edge would sit only where coaches deviate from equilibrium. A known candidate is late-game sell-outs by trailing defences against leading teams that keep running. Test: fourth-quarter rushing legs for leaders by the opponent's late-game box share. Play-by-play box counts are needed, so this waits for the raw FTN rebuild.
3. **Commitment spillover onto the *other* team (lineup-network view).** A defence that stacks the box shortens its own offence's time of possession less than a bend-don't-break defence does. So the opposing defence's style could predict *our* team's total via plays per game, not via efficiency. Test: team plays per game vs the *opponent's* `d8z`. Expected null, given that pace is priced (CLA-162: NFL plays-per-game residual r −0.006), but cheap to run.

**Exploration note (dead end, logged here):** NCAAF ESPN text marks shotgun on about 40,245 plays and under-centre only once. So "non-shotgun" mixes under-centre and pistol and cannot separate heavy formations. Expect a weak twin.

---

## 10. Recommendations

1. **Live:** no change. Do not add any box, block, paint or alignment rule to `*PROT` YES floors, NO legs, booster vetting or Dabble slips.
2. **Close NFL-09 as a leg-selection input.** Five briefs (CLA-135, 225, 320, 414, 506) now cover floors, ceilings, breakouts, median rungs, ticket post-mortems and totals, team totals and spreads. Keep only the inert shadow column.
3. **Do not open new commitment-family briefs for NHL, NBA or NCAAB.** Each has two to four nulls. Add "defensive commitment" as a dead family in `hypothesis_families.jsonl` (for the queue owner; this brief does not edit it).
4. **Two cheap follow-ups worth one slot each:** Sora 1 (variance lever) on the existing `tactical_box` games, and the MLB alignment spec in spring 2027.

---

## Appendix A. Analysis programs

All four programs (`def_raw.jsonl`, `g506.jsonl`, `res_a.json`, `res_b.json`) are in `CLA-506_scripts/README.md` verbatim, one line each. The `res_a.json` tail columns had a denominator bug, and `res_b.json` supersedes them. The core walk-forward definitions, for reading convenience:

```
def erf: (if . < 0 then -1 else 1 end) as $sg | (if . < 0 then (0 - .) else . end) as $a | (1 / (1 + 0.3275911 * $a)) as $t | (1 - (((((1.061405429 * $t + (0 - 1.453152027)) * $t + 1.421413741) * $t + (0 - 0.284496736)) * $t + 0.254829592) * $t) * ((0 - $a * $a) | exp)) * $sg;
def Phi: (. / (2 | sqrt)) | erf | (1 + .) / 2;
def fit: (map(.x) | add / length) as $mx | (map(.y) | add / length) as $my | ((map((.x - $mx) * (.y - $my)) | add) / (map(pow(.x - $mx; 2)) | add)) as $b | {mx: $mx, my: $my, b: $b, sd0: (map(pow(.y - $my; 2)) | add / length | sqrt), sd1: (map(pow(.y - $my - $b * (.x - $mx); 2)) | add / length | sqrt)};
def wf($tr; $te; $k): ($tr | fit) as $f | ($te | map(. as $r | ($f.my + $f.b * ($r.x - $f.mx)) as $mu1 | {c, hit_hi: (if $r.y >= $k then 1 else 0 end), p0h: (1 - (($k - $f.my) / $f.sd0 | Phi)), p1h: (1 - (($k - $mu1) / $f.sd1 | Phi)), ...}) | map(. + {dh: (pow(.p1h - .hit_hi; 2) - pow(.p0h - .hit_hi; 2)), ...})) as $o | {dBrier_hi_e4: ($o | map(.dh) | add / length * 10000), z_hi: (cluster t over .c), ...};
folds: wf(2023; 2024; k) and wf(2023-2024; 2025; k) for game total k = 10, 14; team points k = 7, 10; margin k = 14.
```

Outputs: `CLA-506_scripts/res_a.json` and `CLA-506_scripts/res_b.json`, with golden values in the scripts README.

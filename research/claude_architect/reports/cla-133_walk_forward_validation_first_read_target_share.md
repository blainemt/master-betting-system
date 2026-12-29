# CLA-133 — Walk-forward validation: first-read target share (NFL-07)

Claude Architect, Worker 3. Written 2026-12-26 (PT). Research only: no production code, database, order, RFQ or daemon was touched.

**Verdict: REJECT for live use; the exact charted field is UNTESTED and stays in shadow.** The FTN `read_thrown` column that defines first-read target share is not in the repo, so the stat itself could not be backtested. The closest versions that can be built from files on disk add nothing beyond ordinary target share on 90%+ legs, protected floors, NO ceilings or tail-total boosters. Stake effect of this brief: **$0.00**. No ticket, rung or Protected setting changes.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report or repo note, **[P]** proposed and not tested, **[U]** my recollection, not verifiable here (web access is withheld in this runner).

---

## 1. Findings

1. **The stat cannot be computed from disk.** First-read target share needs FTN play charting (`read_thrown`) joined to play-by-play receiver ids. No FTN file is inside the repo [M: file search]. Earlier notes place the files at `/workspace/nfl_cos050_051/raw/ftn_charting_{2023..2026}.csv`, outside the directory this runner may read [C: `research/nfl_specialist/cos061_nfl_track_a_b_specs_2026-12-23.md` line 15]. Python, DuckDB and gzip readers were refused, so play-by-play was unreadable too.
2. **What I tested instead.** Target share over the last 8 games (`ts`, the control) and eight as-of "twins" built from nflverse weekly rows (2020–2026), each using only games before the one predicted: share of the team's WR+TE target pool (`fra`, the nearest free stand-in for a first-read share because it removes running-back checkdowns and screens from the pool), air-yards share (`ays`), how often the player led his team in targets (`lead`), and five role measures (minimum and spread of single-game share, 3-game trend, team running-back target share, targets per snap). Base: 9,366 WR/TE player-games per market, 2022–2026, with the CLA-081 walk-forward rung probabilities.
3. **The free first-read twin is target share under another name.** `fra` correlates 0.989 with `ts`. It predicts the next game's target share no better (r = 0.563 against 0.567) and adds +0.01 points of out-of-sample R² on top of `ts` (t = 1.2) [M].
4. **Target share itself helps a little at low reception rungs; the twins add nothing on top.** `ts` improves walk-forward Brier at 2+, 3+ and 4+ receptions (t = 2.1, 2.7, 2.2) by 3 to 4 × 10⁻⁴ on a base near 0.15–0.20. After `ts` is in the model, 96 further tests (8 twins × 12 rungs) give 2 with t ≥ 1.96 and 10 with t ≤ −1.96 [M]. That is noise, tilted negative.
5. **90%+ floors do not move.** Legs rated 0.90+ at 15+ yards hit 94.0% (1,626 legs) and at 2+ receptions 93.9% (1,665). In the top tenth for `fra` they hit 94.3% and 95.4%, against model probabilities of 94.9% and 95.5%: gaps of −0.6 and −0.1 points with standard errors of 0.9 and 0.8 [M]. No tercile of any twin shows a floor gap beyond two standard errors.
6. **Side accuracy does not move.** At every rung the share of correct More/Less calls changes by less than 0.4 points when any twin is added (for example 3+ receptions: 70.2% base, 70.2% with `ts`, 70.2% with `fra`) [M]. Nothing here changes a Dabble pick.
7. **One NO-ceiling pattern is worth a shadow flag, and it is about air yards, not first reads.** NO legs rated 0.90+ at 100+ receiving yards hit 92.8% against 95.0% expected when the receiver is in the top third for air-yards share (860 legs, gap −2.2 points, SE 0.9). The gap was negative in all four test seasons (−3.4, −2.6, −1.7, −0.9) and sits entirely in wide receivers (89.7% against 94.3%, 418 legs). A walk-forward haircut improved Brier without reaching significance (t = 0.59 at 100+, 1.83 at 75+) [M]. There are no market prices behind it. Shadow only.
8. **Tail-total and spread boosters: no gain.** Team target concentration (leading receiver's share of the WR+TE pool, both teams) improved none of 20 family × feature tests (best t = 0.56) and worsened one (t = −1.99) on 15,660 test legs from 2023–2026 [M].
9. **Any snapshot version would look far better than it is.** A season-to-date share that includes the game being predicted adds 3.3 points of R² (t = 7.8) and 23 to 53 × 10⁻⁴ of Brier at the core rungs, roughly ten times anything honest [M]. FTN data is play-level with week stamps, so an as-of build is possible; a season aggregate joined to that season's games must never be used.
10. **How good the real field must be.** I simulated a signal that reveals a set fraction of what target share fails to explain about the next game's share. To show up clearly at this sample size it must add about 1 to 2 points of R² (the best honest twin added 0.47; `fra` added 0.01). To lift the 2+ reception 90% floor set from 93.2% to 95.0% it must add about 7.4 points [M]. Those are the bars the FTN job in §9.5 is pre-registered against.
11. **Real legs.** The placed-ticket ledger holds 137 unique Kalshi NFL receiving legs (Dec 14–25): NO 80 of 86, standard YES 19 of 21, *PROT YES 22 of 30. Eight of the ten YES misses came from one game (New England at Kansas City, Dec 21). Receivers who led their team in targets in half or more of their last 8 games went 11 of 11 on YES legs; the rest went 27 of 35. One game drives that split, so it is an anecdote [M]. Dabble has 37 NFL receiving legs and only 6 are graded [M].

---

## 2. What could and could not be tested

| Source | Field | On disk | Usable walk-forward? |
|---|---|---|---|
| FTN charting (nflverse `ftn_charting_{season}.csv`) | `read_thrown` (`1`, `2`, `CHK`, `SD`, `DES`) | Not in repo; reported at `/workspace/nfl_cos050_051/raw` for 2023–2026 [C] | Not here. Yes where Python can read that folder |
| nflverse play-by-play | `receiver_player_id`, `air_yards`, `pass_attempt` | `.csv.gz`, 2023–2026 | Not here (gzip readers refused) |
| PFF `receiving_summary.csv` | `targets`, `routes`, `route_rate`, `yprr` | One snapshot, 2026-12-26 | No first-read column at all [M: header]; season-to-date, so it leaks |
| nflverse weekly player rows | targets, receptions, yards, air yards | 2020–2026 | Yes (source of every twin) |
| CLA-081 / CLA-118 extracts | walk-forward rung probabilities, outcomes | 2022–2026 | Yes (baseline) |
| CLA-105 tail legs | total and spread tail legs with expected rates | 2010–2026 | Yes |
| Placed-ticket ledger | real Kalshi NFL receiving legs | Dec 14–25, 2026 | Descriptive only (137 legs) |

What the repo notes say about the FTN files [C: cos061 spec lines 15, 37, 53]: 29 columns including `read_thrown`; join key `nflverse_game_id` + `nflverse_play_id` with no duplicate keys; match rate on scrimmage plays 97.83% (2023) and 100% (2024–2026); 2026 covered weeks 1–15 (224 games) when that note was written. I could not open them. The catalog lists the `read_thrown` values as `1`, `2`, `CHK`, `SD`, `DES` [C: catalog line 45]. My recollection is that `DES` marks a designed throw such as a screen, `CHK` a checkdown and `SD` a scramble drill [U]; the first job in §9.5 must tabulate the values before any feature is built.

**Scope.** NFL only. The stat does not exist for NBA, NHL, NCAAB or MLB, and NCAAF has no charted read data on disk. Soccer, tennis and UFC are out of scope and absent.

**Tools.** Every number below comes from single-line `jq` programs over JSONL extracts; the programs are in `CLA-133_scripts/README.md`.

---

## 3. Feature definitions (exact)

### 3.1 The real stat (for the FTN job; not computed here) [P]

For player `i`, team `T`, and a window `H` of that team's games strictly before kickoff:

- A **charted target** is a pass attempt with a non-null `receiver_player_id`, excluding spikes and FTN throwaways.
- `fr_tgt_i` = charted targets to `i` with `read_thrown == "1"`.
- `fr_share8_i = Σ_H fr_tgt_i / Σ_H fr_tgt_T` — the catalog definition (first-read targets over team first-read targets).
- `fr_rate8_i = Σ_H fr_tgt_i / Σ_H tgt_i` — how much of the player's own volume is first-read.
- `fr_per_route8_i = Σ_H fr_tgt_i / Σ_H routes_i` where routes exist (participation 2023–2025); otherwise per offensive snap, labelled as such.
- Kept separately, never folded in: `chk_share8`, `des_share8`, `sd_share8`, `read2_share8`.
- Guard: `charted_cov8` = share of the team's targets in `H` with a non-null `read_thrown`; all fields null below 0.95.

### 3.2 The twins tested here [M]

Window `H` = the player's last 8 regular-season games with a stat row, strictly before the game predicted, from the current or previous season; at least 4 games. Team sums use every QB/RB/WR/TE row for that team in the same games.

| Name | Formula | What it stands in for |
|---|---|---|
| `ts` | Σ targets / Σ team targets | Ordinary target share (the control) |
| `fra` | Σ targets / Σ team WR+TE targets | First-read share: running-back targets, where most checkdowns and screens go, are removed from the pool |
| `ays` | Σ air yards / Σ team WR+TE air yards | Downfield, designed-look share (screens and checkdowns carry almost no air yards) |
| `lead` | share of window games in which the player had the most targets on his team | "The offense runs through him" |
| `tsmin`, `tssd` | minimum and SD of single-game target share | Role stability |
| `tstr` | target share over the last 3 window games minus `ts` | Role change |
| `rbsh` | Σ team RB targets / Σ team targets | How much of the team's passing is checkdown volume |
| `tpsn` | targets per offensive snap, last 8, shrunk [C: CLA-118] | The "per route" form |

Two fields are never live features: `fz_ts`, the full-season target share including the game predicted (leak canary), and `act_tgt`, the game's actual targets (oracle ceiling).

Team level, for game-line tests: `fr1` = the leading WR/TE share of the team's WR+TE targets over its last 8 games; `fr2` = top two; `hhi` = Σ share² over all targets; `rbsh` as above. Game features are the mean (and for `fr1` also the maximum) across the two teams.

**What the twin cannot see.** `fra` cannot tell a first-read target from a second-read or scramble-drill target to the same receiver. It tests the cheap version of the idea. It does not test the charting.

---

## 4. Twin validity, persistence and the snapshot leak [M]

9,363 WR/TE player-games, 2022–2026.

**Correlation with the next game's target share**

| Feature | r with next-game target share | r with `ts` |
|---|---:|---:|
| `ts` | 0.567 | 1.000 |
| `fra` | 0.563 | 0.989 |
| `lead` | 0.501 | 0.869 |
| `ays` | 0.446 | 0.773 |
| `tsmin` | 0.450 | 0.811 |
| `tpsn` | 0.393 | 0.729 |
| `fz_ts` (leaky) | 0.680 | — |

The 8-game share explains about a third of the next game's share. The regression slope of next-game share on `ts` is 0.79 to 0.88 by fold: shares regress toward the mean by 12 to 21%.

**Walk-forward add-on to `ts`** (test seasons 2023–2026, 7,427 player-games; base out-of-sample R² = 31.3%):

| Added feature | Added R² (points) | t (season-week clusters) |
|---|---:|---:|
| `fra` | +0.01 | 1.20 |
| `ays` | −0.01 | −0.46 |
| `lead` | +0.01 | 0.17 |
| `tsmin` | −0.04 | −1.23 |
| `tssd` | −0.05 | −1.53 |
| `tstr` | +0.47 | 3.35 |
| `rbsh` | −0.05 | −1.05 |
| `tpsn` | −0.02 | −0.37 |
| `fz_ts` (leak canary) | +3.34 | 7.77 |

Only the 3-game trend adds anything honest to forecasting opportunity, and it adds under half a point. The canary adds seven times more. A first-read number taken as a season aggregate and joined to that season's games would show an effect of the canary's size with no real content. This matches the 4× inflation measured for coverage snapshots [C: CLA-118] and the persistence gap for quarterback accuracy [C: CLA-127].

---

## 5. Walk-forward design

- **Baseline.** CLA-081 model M2 rung probabilities `p2` (prior-window distribution plus usage, vacancy, opponent and game-line terms), walk-forward by season [C: CLA-081]. Legs: receiving yards at 15, 25, 40, 50, 75, 100 and receptions at 2, 3, 4, 5, 6, 8.
- **Folds.** Test seasons 2023, 2024, 2025, 2026. Training for each = all earlier seasons from 2022. Features are standardised within position (WR, TE) on the training seasons only.
- **Single add-on (§6.1).** Per fold and rung: recalibrate the baseline score on training data (two parameters), then fit one coefficient for the feature with that score as offset. Score the test season.
- **Nested add-on (§6.2).** Same, but `ts` enters first; each twin is then fitted on top of the `ts`-augmented score. This is the test of "first-read-like information beyond target share".
- **Metric.** Brier gain = Brier(before) − Brier(after), in units of 10⁻⁴; positive is better. Standard errors cluster on season-week (70 clusters). Side accuracy = share of rows where the probability is on the correct side of 0.5.
- **Cells (§6.3–6.5).** Legs the baseline rates 0.90+ (YES floors, NO ceilings) and breakout candidates, split by tercile and top tenth of each twin; cuts come from earlier seasons within position.
- **Leak control.** Every window is `t < t_game`. `fz_ts` and `act_tgt` run alongside as the canary and the ceiling.

Baseline calibration of the operating cells, test seasons 2023–2026:

| Cell | Legs | Hit | Model | Gap (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| YES 15+ yards rated 0.90+ | 1,626 | 94.0% | 94.2% | −0.2 (0.5) | 0.0567 |
| YES 2+ receptions rated 0.90+ | 1,665 | 93.9% | 94.0% | −0.1 (0.6) | 0.0564 |
| YES highest yards rung rated 0.90+ | 1,626 | 92.9% | 93.1% | −0.1 (0.6) | 0.0659 |
| YES highest receptions rung rated 0.90+ | 1,665 | 91.7% | 91.5% | +0.2 (0.7) | 0.0768 |
| NO 75+ yards rated 0.90+ | 2,793 | 94.0% | 94.3% | −0.2 (0.4) | 0.0558 |
| NO 100+ yards rated 0.90+ | 5,031 | 96.6% | 96.6% | −0.1 (0.3) | 0.0326 |
| NO 6+ receptions rated 0.90+ | 2,666 | 94.6% | 94.3% | +0.3 (0.4) | 0.0508 |
| NO 8+ receptions rated 0.90+ | 5,446 | 96.5% | 96.7% | −0.2 (0.3) | 0.0332 |
| NO tightest yards rung rated 0.90+ | 6,880 | 93.7% | 94.0% | −0.3 (0.3) | 0.0589 |
| NO tightest receptions rung rated 0.90+ | 6,994 | 93.7% | 93.9% | −0.2 (0.3) | 0.0583 |

The baseline is already calibrated in every 90%+ cell. A feature has to find mispriced subsets inside these cells to matter.

---

## 6. Results

### 6.1 Single add-on: each feature against the baseline alone [M]

7,427 player-games per rung. Entries are Brier gain × 10⁻⁴ with t in brackets.

| Rung | Hit | Baseline Brier | `ts` | `fra` | `ays` | `lead` | `fz_ts` (leak) | `act_tgt` (oracle) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 15+ yds | 78.0% | 0.1524 | 2.4 (1.7) | 2.6 (1.7) | 1.2 (1.0) | 3.0 (1.6) | 35.9 (5.6) | 259.7 (13.5) |
| 25+ yds | 64.5% | 0.1962 | 2.9 (1.9) | 3.3 (2.0) | 1.0 (0.8) | 4.7 (1.7) | 45.9 (6.3) | 440.4 (22.0) |
| 40+ yds | 46.4% | 0.2106 | 1.5 (1.6) | 2.1 (1.7) | 1.9 (2.3) | 4.3 (2.3) | 45.8 (7.1) | 540.0 (32.5) |
| 50+ yds | 36.3% | 0.1951 | 0.6 (0.7) | 1.0 (0.9) | 1.9 (2.2) | 2.1 (1.2) | 33.2 (5.4) | 457.6 (21.5) |
| 75+ yds | 18.1% | 0.1299 | −0.1 (−0.5) | −0.1 (−0.7) | 0.6 (1.0) | 0.3 (0.4) | 8.2 (1.9) | 201.3 (12.1) |
| 100+ yds | 8.2% | 0.0686 | 0.0 (0.0) | 0.1 (0.1) | 0.0 (0.0) | 0.1 (0.2) | 0.7 (0.3) | 63.2 (6.0) |
| 2+ rec | 79.0% | 0.1447 | 2.9 (2.1) | 3.5 (2.2) | 2.6 (1.4) | 3.0 (1.7) | 40.0 (5.3) | 333.8 (14.8) |
| 3+ rec | 62.3% | 0.1967 | 3.9 (2.7) | 4.7 (2.8) | 2.7 (1.5) | 6.3 (3.5) | 70.3 (8.8) | 740.3 (33.3) |
| 4+ rec | 45.7% | 0.2040 | 2.8 (2.2) | 2.8 (2.3) | 1.3 (1.2) | 3.6 (2.0) | 63.5 (8.1) | 954.5 (43.6) |
| 5+ rec | 31.7% | 0.1779 | 0.9 (1.7) | 1.2 (1.9) | 0.8 (1.9) | 2.0 (1.9) | 43.3 (6.6) | 773.2 (27.8) |
| 6+ rec | 20.9% | 0.1394 | 0.0 (−0.2) | 0.0 (0.1) | −0.7 (−1.0) | 0.5 (0.6) | 18.0 (3.2) | 487.3 (19.0) |
| 8+ rec | 7.7% | 0.0637 | −0.1 (−0.6) | −0.2 (−0.7) | −0.5 (−1.1) | 0.1 (0.4) | 3.3 (1.1) | 141.8 (9.8) |

Across the nine honest features (the four shown plus `wopr` = 1.5 × `ts` + 0.7 × `ays`, `tsmin`, `tssd`, `tstr`, `rbsh`): 108 tests, 68 positive at the point estimate, 16 with t ≥ 1.96, 4 with t ≤ −1.96. Fifteen of the 16 are share-level measures (`ts`, `fra`, `wopr`, `lead`, `ays`) at the low and middle rungs; the other is `tsmin` at 2+ receptions. So recent target share carries a small amount of information the baseline has not fully used: about 3 × 10⁻⁴ on a Brier of 0.15–0.20, which is 0.15 to 0.25%.

Scale matters. Knowing the game's actual targets would cut Brier by 260 to 950 × 10⁻⁴ at the rungs up to 5 receptions and 50 yards. The honest share features capture 1% of that or less. The leaky season share captures roughly 6 to 14%.

### 6.2 Nested: what the twins add once target share is in [M]

Entries are Brier gain × 10⁻⁴ beyond baseline + `ts`, with t in brackets; then side accuracy.

| Rung | `fra` | `lead` | `ays` | `tsmin` | `tpsn` | `fz_ts` (leak) | Side accuracy: base / +`ts` / +`fra` / +`lead` / oracle |
|---|---:|---:|---:|---:|---:|---:|---|
| 15+ yds | 0.1 (0.4) | 0.3 (0.5) | 0.0 (−0.1) | −0.2 (−0.7) | −0.5 (−2.2) | 23.1 (4.4) | 78.6 / 78.5 / 78.5 / 78.6 / 80.9 |
| 25+ yds | 0.1 (0.8) | 1.1 (0.8) | −0.2 (−0.6) | −1.4 (−1.9) | −1.0 (−2.2) | 32.6 (5.3) | 69.6 / 69.7 / 69.7 / 69.9 / 77.4 |
| 40+ yds | 0.2 (1.0) | 1.7 (1.7) | 0.1 (0.4) | −1.2 (−2.2) | −1.8 (−2.5) | 36.8 (6.4) | 66.8 / 66.8 / 66.8 / 66.9 / 77.4 |
| 50+ yds | 0.1 (0.3) | 0.9 (0.8) | 0.8 (2.4) | −1.2 (−1.3) | −1.4 (−2.0) | 27.4 (4.9) | 70.2 / 70.1 / 70.1 / 70.3 / 78.0 |
| 75+ yds | −0.1 (−1.1) | 0.2 (0.3) | 0.5 (1.1) | −1.1 (−1.1) | −0.1 (−1.2) | 7.8 (1.8) | 82.2 / 82.2 / 82.2 / 82.2 / 84.8 |
| 100+ yds | 0.1 (1.4) | −0.2 (−0.5) | −0.3 (−1.5) | 0.3 (0.4) | −0.2 (−0.9) | −0.6 (−0.3) | 91.8 / 91.8 / 91.8 / 91.8 / 91.8 |
| 2+ rec | 0.3 (1.5) | 0.2 (0.3) | 0.2 (0.2) | 0.0 (0.0) | −0.3 (−0.9) | 26.5 (4.2) | 79.9 / 79.7 / 79.7 / 79.7 / 83.1 |
| 3+ rec | 0.3 (1.6) | 1.7 (2.4) | 0.2 (0.3) | −1.4 (−1.9) | −0.4 (−1.2) | 53.3 (7.8) | 70.2 / 70.2 / 70.2 / 70.0 / 81.8 |
| 4+ rec | −0.1 (−0.9) | 0.7 (0.9) | −0.6 (−1.8) | −1.4 (−2.1) | −0.3 (−0.6) | 50.2 (7.4) | 67.9 / 67.9 / 67.9 / 68.0 / 84.4 |
| 5+ rec | 0.2 (1.4) | 1.1 (1.7) | −0.1 (−0.7) | −1.0 (−1.0) | −1.1 (−2.5) | 38.2 (6.3) | 72.7 / 73.0 / 73.2 / 73.2 / 85.4 |
| 6+ rec | 0.1 (0.4) | 0.5 (0.7) | −0.8 (−1.1) | −0.4 (−0.6) | −0.4 (−1.3) | 17.4 (3.1) | 80.3 / 80.4 / 80.3 / 80.3 / 87.1 |
| 8+ rec | −0.1 (−0.9) | 0.4 (1.0) | −0.4 (−1.4) | −0.9 (−1.3) | −0.1 (−0.6) | 4.2 (1.3) | 92.3 / 92.3 / 92.3 / 92.3 / 93.7 |

Count over the eight twins × 12 rungs (96 honest tests):

| Twin | Positive (of 12) | t ≥ 1.96 | t ≤ −1.96 | Mean gain × 10⁻⁴ |
|---|---:|---:|---:|---:|
| `fra` (first-read twin) | 9 | 0 | 0 | +0.10 |
| `lead` | 11 | 1 | 0 | +0.71 |
| `ays` | 5 | 1 | 0 | −0.04 |
| `rbsh` | 7 | 0 | 0 | +0.43 |
| `tsmin` | 1 | 0 | 2 | −0.84 |
| `tssd` | 2 | 0 | 2 | −0.35 |
| `tstr` | 0 | 0 | 1 | −0.86 |
| `tpsn` | 0 | 0 | 5 | −0.63 |
| **All** | **35** | **2** | **10** | |

Reading:

- **`fra` adds nothing beyond `ts`**: largest gain 0.3 × 10⁻⁴, no t above 1.6. That is the direct answer for the cheap form of first-read share.
- **`lead` is the only twin with a consistent sign** (11 of 12 positive; 3+ receptions t = 2.4, fold coefficients +0.045, +0.031, +0.046, +0.051). Its mean gain is 0.7 × 10⁻⁴, and side accuracy does not improve (at 3+ receptions it falls from 70.2% to 70.0%). Worth logging in shadow, too small to act on.
- **Stability measures and the per-snap form hurt.** `tpsn` worsened five rungs at t ≤ −1.96 once `ts` was in.
- **Side accuracy never moves by more than 0.4 points** for any honest feature. The oracle moves it by up to 16 points at the middle rungs.

### 6.3 Protected star floors: 90%+ YES legs by twin bucket [M]

Hit rate, model probability and gap (standard error) for legs the baseline rates 0.90+. Low-tercile cells hold 1 to 103 legs and are omitted.

| Cell | Twin | Middle third | Top third | Top tenth |
|---|---|---|---|---|
| 15+ yards | `fra` | 216: 92.1% vs 93.0%, −0.9 (1.8) | 1,409: 94.3% vs 94.3%, −0.1 (0.6) | 632: 94.3% vs 94.9%, −0.6 (0.9) |
| 15+ yards | `lead` | 212: 90.6% vs 93.4%, −2.8 (1.8) | 1,403: 94.4% vs 94.3%, +0.2 (0.6) | 716: 95.4% vs 94.7%, +0.6 (0.8) |
| 15+ yards | `ays` | 263: 91.6% vs 93.4%, −1.8 (1.6) | 1,320: 94.2% vs 94.3%, −0.1 (0.6) | 573: 94.2% vs 94.4%, −0.2 (1.0) |
| 2+ receptions | `fra` | 165: 89.7% vs 91.6%, −2.0 (2.6) | 1,500: 94.4% vs 94.2%, +0.2 (0.6) | 659: 95.4% vs 95.5%, −0.1 (0.8) |
| 2+ receptions | `lead` | 210: 89.5% vs 91.8%, −2.3 (2.2) | 1,447: 94.5% vs 94.3%, +0.2 (0.6) | 746: 96.1% vs 95.2%, +0.9 (0.7) |
| 2+ receptions | `ays` | 351: 91.5% vs 92.9%, −1.5 (1.3) | 1,211: 94.8% vs 94.4%, +0.4 (0.7) | 477: 94.5% vs 94.9%, −0.3 (1.0) |
| Highest yards rung rated 0.90+ | `fra` | 216: 91.7% vs 92.9%, −1.2 (1.8) | 1,409: 93.1% vs 93.1%, 0.0 (0.7) | 632: 92.7% vs 93.0%, −0.3 (1.0) |
| Highest receptions rung rated 0.90+ | `lead` | 210: 89.5% vs 91.2%, −1.7 (2.2) | 1,447: 91.9% vs 91.5%, +0.4 (0.8) | 746: 93.0% vs 91.6%, +1.4 (1.0) |

- 86 to 90% of 90%+ floor legs already sit in the top third for `fra` and `lead` (73 to 81% for `ays`). The baseline has done the selecting.
- Inside the top tenth, floors hit what the model says (gaps −0.6 to +1.4 points, none beyond 1.4 standard errors). A high first-read twin does not make a floor safer than its rating.
- Middle-third legs run 1 to 3 points under their rating in every row, never by two standard errors. Combined 15+ yards and 2+ receptions by `lead`: 422 legs, about −2.5 points. This is the nearest thing to a floor signal in the study, and it is not significant.

**Does the 90%+ set get better if the model uses the twins?** No. Legs rated 0.90+ under baseline + `ts`: 1,607 at 15+ yards hitting 94.0% and 1,838 at 2+ receptions hitting 93.2% (§7 table, first columns). Adding any twin improves Brier by at most 0.7 × 10⁻⁴ at these rungs (§6.2); §7 shows gains under about 5 × 10⁻⁴ leave the set unchanged.

### 6.4 NO ceilings [M]

| Cell | Twin | Bottom third | Middle third | Top third | Top tenth |
|---|---|---|---|---|---|
| NO 100+ yds | `ays` | 2,368: 98.0% vs 97.5%, +0.4 (0.3) | 1,803: 96.5% vs 96.2%, +0.3 (0.5) | 860: 92.8% vs 95.0%, **−2.2 (0.9)** | 123: 89.4% vs 94.5%, −5.0 (3.0) |
| NO 75+ yds | `ays` | 1,781: 95.2% vs 94.7%, +0.5 (0.5) | 803: 92.9% vs 93.6%, −0.7 (0.7) | 209: 88.0% vs 92.9%, **−4.8 (1.8)** | 24 legs |
| NO tightest yards rung | `ays` | 2,476: 94.2% vs 94.1%, +0.1 (0.5) | 2,298: 94.4% vs 94.1%, +0.2 (0.5) | 2,106: 92.3% vs 93.6%, **−1.3 (0.6)** | 592: 91.6% vs 93.3%, −1.7 (1.3) |
| NO 6+ rec | `ays` | 1,614: 95.5% vs 94.7%, +0.8 (0.5) | 842: 94.2% vs 93.7%, +0.4 (0.7) | 210: 89.0% vs 93.1%, −4.0 (2.6) | 26 legs |
| NO 8+ rec | `ays` | 2,348: 97.7% vs 97.7%, 0.0 (0.3) | 1,879: 96.6% vs 96.5%, +0.1 (0.5) | 1,219: 93.8% vs 94.8%, −1.0 (0.6) | 279: 94.3% vs 94.0%, +0.2 (1.4) |
| NO 100+ yds | `fra` | 2,310: 97.9% vs 97.9%, +0.1 (0.3) | 2,028: 95.9% vs 95.9%, 0.0 (0.5) | 693: 93.9% vs 94.7%, −0.7 (0.9) | 85: 91.8% vs 94.1%, −2.3 (2.9) |
| NO 8+ rec | `fra` | 2,321: 98.3% vs 98.4%, −0.1 (0.3) | 2,278: 96.0% vs 95.9%, 0.0 (0.5) | 847: 92.9% vs 93.8%, −0.9 (0.9) | 101: 94.1% vs 93.3%, +0.7 (2.1) |
| NO tightest yards rung | `fra` | 2,322: 93.8% vs 94.2%, −0.4 (0.5) | 2,526: 93.5% vs 94.2%, −0.7 (0.5) | 2,032: 93.8% vs 93.5%, +0.3 (0.5) | 464: 92.7% vs 93.1%, −0.4 (1.1) |
| NO 100+ yds | `lead` | 1,236: 97.7% vs 97.7%, 0.0 (0.4) | 2,589: 96.8% vs 96.7%, +0.1 (0.4) | 1,206: 94.8% vs 95.2%, −0.5 (0.7) | 160: 94.4% vs 94.7%, −0.4 (1.7) |

The first-read twin (`fra`) and `lead` leave NO ceilings calibrated. **Air-yards share does not**: yardage ceilings on receivers in the top third under-hit the model by 1.3 to 4.8 points.

Follow-up on that cell (top third of `ays` within position: WR ≥ 0.30, TE ≥ 0.16):

| Cell | 2023 | 2024 | 2025 | 2026 | WR only | TE only |
|---|---|---|---|---|---|---|
| NO 100+ yds | 208: −3.4 | 222: −2.6 | 248: −1.7 | 182: −0.9 | 418: 89.7% vs 94.3%, −4.6 | 442: 95.7% vs 95.6%, +0.1 |
| NO 75+ yds | 50: −1.8 | 49: −4.8 | 63: −6.8 | 47: −5.5 | 52: 78.8% vs 93.0%, −14.2 | 157: 91.1% vs 92.8%, −1.7 |
| NO tightest yards rung | 578: −2.0 | 533: −0.4 | 576: −0.5 | 419: −2.8 | 1,428: 91.5% vs 93.4%, −2.0 | 678: 94.0% vs 93.9%, 0.0 |

Walk-forward haircut (the flagged cell's earlier-season gap, shrunk with 100 pseudo-legs, applied to 2024–2026):

| Cell | Test legs | Haircut applied | Brier gain × 10⁻⁴ (SE) | t |
|---|---:|---|---:|---:|
| NO 100+ yds | 652 | −2.2 to −2.4 points | 3.0 (5.1) | 0.59 |
| NO 75+ yds | 159 | −0.6 to −2.9 points | 16.2 (8.9) | 1.83 |
| NO tightest yards rung | 1,528 | −0.9 to −1.7 points | 0.6 (1.8) | 0.31 |

Same sign in every season and a positive haircut gain in all three cells, but no cell reaches t = 2 and the 100+ gap has shrunk each year. This is a statement about the research model's right tail for deep-target wide receivers. No Kalshi ask is attached, and an ask may already hold it: earlier work found ceiling flags did not beat Kalshi asks in the NBA [C: CLA-082 note] and that the market out-predicts box models on floors [C: CLA-102]. It goes to shadow as `ays_ceiling_watch`. If it ever fires on a live candidate, the standing rule applies: take a different player's ceiling, do not move this player to a tighter rung.

### 6.5 Right-tail breakouts [M]

Candidates are legs with a YES probability of 0.15+ at 100 yards or 8 receptions, or 0.30+ at 75 yards or 6 receptions.

| Cell | All | `fra` middle third | `fra` top third | `fra` top tenth | `ays` top tenth |
|---|---|---|---|---|---|
| YES 100+ yds | 1,360: 22.6% vs 22.5% | 138: 29.0% vs 18.5%, +10.5 (3.9) | 1,221: 21.9% vs 22.9%, −1.0 (1.3) | 570: 26.7% vs 25.5%, +1.2 (1.9) | 509: 23.2% vs 23.3%, −0.2 (1.9) |
| YES 75+ yds | 1,393: 41.1% vs 40.3% | 148: 45.3% vs 35.1%, +10.2 (4.2) | 1,244: 40.7% vs 41.0%, −0.3 (1.3) | 582: 44.8% vs 43.9%, +1.0 (2.1) | 521: 41.3% vs 41.4%, −0.1 (1.9) |
| YES 8+ rec | 1,358: 23.6% vs 24.7% | 80: 21.3% vs 18.2%, +3.0 (4.9) | 1,278: 23.7% vs 25.1%, −1.4 (1.1) | 622: 29.6% vs 28.8%, +0.8 (1.9) | 437: 25.6% vs 26.2%, −0.6 (2.3) |
| YES 6+ rec | 1,800: 44.3% vs 44.5% | 205: 39.5% vs 34.8%, +4.7 (3.8) | 1,595: 45.0% vs 45.7%, −0.8 (1.3) | 674: 52.5% vs 52.3%, +0.2 (2.0) | 505: 48.5% vs 48.3%, +0.2 (2.3) |

A high first-read twin does not mark breakouts the model has missed: top-third and top-tenth candidates hit their rating. The middle-third yardage cells run 10 points hot on 138 and 148 legs; that is post hoc, small, and the opposite of the hypothesis (these are players without a leading share). Not a signal.

### 6.6 Tail-total and spread boosters [M]

23,805 regular-season tail legs from 1,587 games, 2021–2026, joined to both teams' as-of concentration. Test seasons 2023–2026. `TC` = total ceiling, `TF` = total floor, `SF` = favourite ceiling, `SD` = underdog floor [C: CLA-086, CLA-105]. Offset = the CLA-105 walk-forward expected rate.

| Family | Test legs | Hit | Expected | `fr1` mean | `fr1` max | `hhi` mean | `fr2` mean | `rbsh` mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SD | 4,176 | 96.5% | 95.9% | 0.1 (0.06) | −0.2 (−0.40) | 0.1 (0.09) | −0.2 (−0.10) | −0.7 (−1.88) |
| SF | 4,176 | 94.9% | 94.4% | −0.3 (−0.86) | −0.6 (−0.86) | 0.2 (0.37) | −0.3 (−0.67) | −0.3 (−0.93) |
| TC | 4,176 | 93.3% | 93.6% | 0.2 (0.24) | 0.2 (0.36) | 0.9 (0.55) | 0.6 (0.55) | 1.0 (0.56) |
| TF | 3,132 | 93.4% | 91.1% | −1.7 (−1.43) | −0.2 (−0.22) | −3.8 (−1.59) | −5.1 (−1.99) | 0.0 (−0.10) |

Entries are Brier gain × 10⁻⁴ (t). Twenty tests: 8 positive, none with t ≥ 1.96, one with t ≤ −1.96.

Legs with an expected rate of 0.90+, by tercile of mean `fr1` (cuts from earlier seasons):

| Family | Diffuse (bottom third) | Middle | Concentrated (top third) |
|---|---|---|---|
| SD | 1,292: 96.8% vs 96.6%, +0.2 (0.8) | 1,121: 97.1% vs 96.7%, +0.4 (0.7) | 1,357: 97.7% vs 96.5%, +1.2 (0.6) |
| SF | 1,074: 96.5% vs 96.1%, +0.4 (0.8) | 924: 96.8% vs 96.1%, +0.7 (0.7) | 1,134: 96.6% vs 96.1%, +0.6 (0.8) |
| TC | 1,074: 95.9% vs 95.2%, +0.7 (0.9) | 924: 93.5% vs 95.1%, −1.6 (1.1) | 1,134: 94.5% vs 95.1%, −0.6 (1.0) |
| TF | 716: 97.2% vs 93.5%, +3.7 (0.7) | 616: 95.0% vs 93.4%, +1.5 (1.0) | 756: 94.2% vs 93.4%, +0.8 (1.1) |

The total-floor row looks like an effect (diffuse offenses +3.7 points), and it is not one I would use. Total floors beat their expected rate in every tercile in 2023–2026, so most of that gap is the family's baseline running low. The tercile ordering by season is unstable (diffuse minus concentrated: +0.4, −0.8, +4.5, +2.8, +8.0 points for 2022–2026). The walk-forward coefficient had the opposite sign in three of four folds (+0.10, +0.15, +0.04, −0.04), which is why the add-on made Brier worse. A cell contrast with a t near 2 that fails a walk-forward fit is the pattern CLA-069 warned about [C]. **No booster filter.**

### 6.7 Real legs [M]

**Kalshi.** 137 unique NFL receiving legs in the placed-ticket ledger (weeks 14–16: 3, 63, 71 legs).

| Group | Legs | Hits | Hit rate | Mean ask (legs with an ask) |
|---|---:|---:|---:|---:|
| NO | 86 | 80 | 93.0% | 88.0c (86) |
| YES standard | 21 | 19 | 90.5% | 78.6c (18) |
| YES *PROT | 30 | 22 | 73.3% | 84.3c (19) |
| YES, all | 51 | 41 | 80.4% | |
| YES excluding New England at Kansas City (Dec 21) | 36 | 34 | 94.4% | |
| YES in that game | 15 | 7 | 46.7% | |

97 of the 137 joined to a twin row (the rest are running backs or receivers outside the eligible set); on all 97 the ledger result agrees with the box-score value against the threshold.

| YES legs by twin | Legs | Hits | | NO legs by twin | Legs | Hits |
|---|---:|---:|---|---|---:|---:|
| `lead` ≥ 0.5 | 11 | 11 | | `ays` < 0.30 | 45 | 43 |
| `lead` 0.25–0.5 | 28 | 22 | | `ays` ≥ 0.30 | 6 | 5 |
| `lead` < 0.25 | 7 | 5 | | `ts` ≥ 0.22 | 6 | 5 |
| `ts` ≥ 0.22 | 9 | 9 | | `ts` 0.15–0.22 | 18 | 17 |
| `ts` 0.15–0.22 | 27 | 19 | | `ts` < 0.15 | 27 | 26 |
| `ts` < 0.15 | 10 | 10 | | | | |

The ten YES misses: Josh Downs four legs (1 reception, 6 yards; `ts` 0.17, `lead` 0.25), Rashee Rice two (7 yards; `ts` 0.20, `lead` 0.375), one unmatched Kansas City receiver two, Brenton Strange one (0 yards on 10+), Keenan Allen one (13 yards on 20+). Eight are one game in which the Kansas City passing offense failed as a whole [C: CLA-127 finding 9; CLA-105 note]. The 11-of-11 for team-leading receivers and the 27-of-35 for the rest are therefore one event apart, and no test on 46 legs can separate them. The direction agrees with §6.3 (middle-share floors a little soft). It is recorded and not used.

**Dabble.** The unique-leg table holds 37 NFL receiving legs (30 receptions, 7 receiving yards); 6 are graded (2 wins, 4 losses) and 31 are ungraded for want of a box file [M: `CLA-088_scripts/legs_u.jsonl`]. No sample.

---

## 7. How good would the real field have to be? [M]

The twins cannot stand in for charting, so I asked the question from the other end: how much must *any* pre-game role feature improve the forecast of the next game's target share before leg accuracy moves?

Method. Let `e` be the part of a game's target share that `ts` does not explain. Build a synthetic pre-game signal `rho·e + sqrt(1 − rho²)·noise`, where the noise is `e` from an unrelated player-game (correlation with the true `e`: 0.012). The signal reveals a fraction rho² of what target share leaves unexplained. Run it through the same nested walk-forward test as §6.2. "Added R²" is the gain in explained variance of next-game target share over `ts` alone (32.2% in sample).

| rho | Added R² (points) | 15+ yds gain (t) | 2+ rec gain (t) | 3+ rec gain (t) | 4+ rec gain (t) | 15+ yds rated 0.90+: legs, hit | 2+ rec rated 0.90+: legs, hit | Side accuracy 4+ rec |
|---:|---:|---:|---:|---:|---:|---|---|---:|
| 0 (baseline + `ts`) | 0 | — | — | — | — | 1,607, 94.0% | 1,838, 93.2% | 67.9% |
| 0.10 | +0.85 | 2.5 (1.2) | 5.2 (2.4) | 9.9 (2.8) | 11.4 (4.1) | 1,632, 94.1% | 1,819, 93.8% | 68.4% |
| 0.15 | +1.77 | 5.7 (1.9) | 10.0 (3.2) | 19.2 (3.9) | 22.0 (5.3) | 1,661, 93.9% | 1,834, 94.2% | 68.4% |
| 0.22 | +3.63 | 12.4 (2.9) | 19.5 (4.4) | 37.4 (5.4) | 42.4 (7.0) | 1,707, 93.8% | 1,869, 94.4% | 69.0% |
| 0.32 | +7.40 | 26.6 (4.4) | 39.2 (6.3) | 74.1 (7.7) | 82.5 (9.4) | 1,799, 94.2% | 1,956, 95.0% | 69.8% |
| 0.45 | +14.26 | 54.0 (6.6) | 76.3 (8.7) | 141.1 (10.8) | 154.1 (12.6) | 1,882, 94.3% | 2,089, 95.5% | 71.2% |
| 0.71 | +34.58 | 142.8 (11.5) | 193.8 (13.7) | 344.0 (17.9) | 368.0 (20.0) | 2,072, 95.8% | 2,315, 97.1% | 75.0% |

Where the measured features sit on this scale:

| Feature | Added R² (points, out of sample) | Nearest row |
|---|---:|---|
| `fra` (first-read twin) | +0.01 | below the first row |
| `tstr` (3-game trend) | +0.47 | below the first row |
| `fz_ts` (leaky season share) | +3.34 | rho 0.22; its measured gains of 23–53 × 10⁻⁴ are of the same order as that row's 12–42, somewhat higher |

The canary landing near the row its R² predicts is a check that the scale is sound. It runs a little above the row because a season share also leaks the season's efficiency, not only volume.

What the table says:

- **Detectable**: +0.85 points of R² (rho 0.10) gives t of 2.4 to 4.1 at the reception rungs and 1.2 at 15+ yards. +1.8 points (rho 0.15) gives t above 3 at 2+ and 3+ receptions and 1.9 at 15+ yards. The honest twins sit below the first row.
- **Useful for floors**: about +7.4 points (rho 0.32) raises the 2+ reception 90% set from 93.2% to 95.0% with 6% more legs, and adds 12% more 15+ yard legs at the same hit rate. At 10 such legs on a ticket that is 0.932¹⁰ = 49.4% against 0.950¹⁰ = 59.9% for the all-hit probability (illustrative arithmetic; these are model-rated legs, not priced ones).
- **Useful for Dabble sides**: +7.4 points moves side accuracy at a near-median rung from 67.9% to 69.8%.
- A charted first-read share would have to explain more than a tenth of everything an 8-game target share misses (rho² = 0.10) to matter for floors. The best honest free feature explains under 1%. Public claims that first-read share is the "stickier" opportunity stat [U] are claims about season-level correlation, which is the leaky kind of evidence this section and §4 warn about. The FTN job has to show the as-of number.

Limits of the simulation: it assumes the feed's extra information is about target volume only and that its errors are independent noise. A real read field might also carry information about target quality, which is not modelled.

---

## 8. What this means for each pipeline

| Pipeline | Effect now | Reason |
|---|---|---|
| Protected star floors (*PROT YES) | None | 90%+ floors hit their rating in every twin bucket (§6.3); 86–90% of them are already top-third share players. *PROT stays mandatory on every YES player prop and Protected Picks stays on for every Kalshi parlay |
| 90%+ legs, calibration | None | Baseline cells are calibrated to within 0.3 points; nested Brier gains at most 0.7 × 10⁻⁴ at floor rungs (§6.2) |
| NO ceilings | Shadow flag `ays_ceiling_watch` only | Air-yards share, not first-read share. Wide receivers in the top third under-hit yardage ceilings by 2 to 5 points in four seasons; haircut not significant; no prices (§6.4). If it fires, switch to a different player, never to a tighter rung |
| Right-tail breakouts | None | High-twin candidates hit their rating (§6.5) |
| Tail-total and spread boosters | None | 0 of 20 tests improved; the one cell pattern fails walk-forward (§6.6) |
| Dabble 16-leg accuracy | None | Side accuracy unchanged at every rung (§6.2); slips stay at exactly 16 legs; 6 graded NFL receiving legs on file |
| Combo multiplier efficiency | None | No leg probability changes, so no multiplier or grouping changes. Stakes unchanged: $0.00 |
| Pre-bet audit | Log three fields in shadow (`ts8`, `lead8`, `ays8`) on NFL receiving legs | Cheap, as-of, and `lead8` had a consistent sign |
| Post-mortem audit | Tag misses with `lead8` bucket and whether the miss was a one-game passing collapse | The Dec 21 game shows why a per-leg share flag cannot explain a team-level failure (§6.7) |

NFL player props remain excluded from live tickets (`nfl_props.exclude_all = true`) [C: CLA-066 §1, citing CLA-012]. Nothing in this report argues for changing that.

---

## 9. Specification (shadow only)

### 9.1 Prototype Python [P; not executed here, Python is refused in this runner]

```python
"""CLA-133 shadow features: FTN first-read target share (NFL-07) and free twins.
Read-only. Inputs: nflverse play-by-play and FTN charting CSVs. No database access."""
import numpy as np
import pandas as pd

RAW = "/workspace/nfl_cos050_051/raw"          # location per cos061 spec; confirm before use
WINDOW, MIN_GAMES, COV_MIN = 8, 4, 0.95
K_SHRINK = 40                                   # pseudo team first-read targets
PBP_COLS = ["game_id", "play_id", "season", "week", "season_type", "posteam",
            "pass_attempt", "sack", "qb_spike", "two_point_attempt",
            "receiver_player_id", "air_yards"]
FTN_COLS = ["nflverse_game_id", "nflverse_play_id", "read_thrown", "is_throw_away"]

def load_targets(season: int) -> pd.DataFrame:
    pbp = pd.read_csv(f"{RAW}/play_by_play_{season}.csv.gz", usecols=PBP_COLS, low_memory=False)
    ftn = pd.read_csv(f"{RAW}/ftn_charting_{season}.csv", usecols=FTN_COLS, dtype={"read_thrown": "string"})
    df = pbp.merge(ftn, left_on=["game_id", "play_id"],
                   right_on=["nflverse_game_id", "nflverse_play_id"], how="left", validate="1:1")
    t = df[(df.season_type == "REG") & (df.pass_attempt == 1) & (df.sack == 0)
           & (df.qb_spike == 0) & (df.two_point_attempt == 0)
           & df.receiver_player_id.notna() & (df.is_throw_away != True)].copy()
    r = t.read_thrown.str.strip().str.upper()
    t["charted"] = r.notna() & (r != "") & (r != "0")
    for name, code in [("fr", "1"), ("r2", "2"), ("chk", "CHK"), ("des", "DES"), ("sd", "SD")]:
        t[name] = (r == code).astype(int)       # tabulate r.value_counts() first; codes are unverified
    t["tgt"] = 1
    return t

def player_game(t: pd.DataFrame) -> pd.DataFrame:
    keys = ["season", "week", "game_id", "posteam"]
    cols = ["tgt", "fr", "r2", "chk", "des", "sd", "charted"]
    pg = t.groupby(keys + ["receiver_player_id"], as_index=False)[cols].sum()
    tg = t.groupby(keys, as_index=False)[cols].sum().rename(columns={c: f"T_{c}" for c in cols})
    return pg.merge(tg, on=keys)

def as_of_features(pg: pd.DataFrame, prior_fr_share: float) -> pd.DataFrame:
    """One row per player-game with features from that player's previous WINDOW games only."""
    pg = pg.sort_values(["receiver_player_id", "season", "week"]).copy()
    g = pg.groupby("receiver_player_id")
    def roll(col):                               # shift(1) keeps the game being predicted out
        return g[col].transform(lambda s: s.shift(1).rolling(WINDOW, min_periods=MIN_GAMES).sum())
    S = {c: roll(c) for c in ["tgt", "fr", "chk", "des", "sd", "T_tgt", "T_fr", "T_charted"]}
    out = pg[["season", "week", "game_id", "posteam", "receiver_player_id"]].copy()
    out["ts8"] = S["tgt"] / S["T_tgt"]
    out["fr_share8"] = (S["fr"] + K_SHRINK * prior_fr_share) / (S["T_fr"] + K_SHRINK)
    out["fr_rate8"] = S["fr"] / S["tgt"]
    out["chk_share8"] = S["chk"] / S["T_tgt"]
    out["des_share8"] = S["des"] / S["T_tgt"]
    out["sd_share8"] = S["sd"] / S["T_tgt"]
    out["fr_minus_ts8"] = out["fr_share8"] - out["ts8"]
    out["charted_cov8"] = S["T_charted"] / S["T_tgt"]
    bad = out["charted_cov8"] < COV_MIN
    out.loc[bad, ["fr_share8", "fr_rate8", "chk_share8", "des_share8", "sd_share8", "fr_minus_ts8"]] = np.nan
    return out

# Notes for the port:
# - The window must also drop games older than the previous season (as in fr.jsonl).
# - Add zero-target games from snap counts (join on GSIS id) so a quiet game counts as a zero.
# - prior_fr_share = position mean of fr / T_fr over training seasons only.
# - Canary: compute fr_share_szn over the whole season including the game predicted; report it
#   next to fr_share8 in every table and never ship it.
# - FTN publication lag: use a game only if its charting was on disk before the prediction time.
```

The free twins (`ts`, `fra`, `ays`, `lead`) are specified by the `jq` build program in `CLA-133_scripts/README.md` (B1), which is the tested version.

### 9.2 Thresholds [M for twins, P for FTN]

Within-position cut points (33rd, 67th, 90th percentile), all rows 2022–2026, for use from the 2027 season; the 2026 test-season cuts differ by at most 0.003.

| Position | `ts` | `fra` | `ays` | `lead` |
|---|---|---|---|---|
| WR | 0.151 / 0.218 / 0.284 | 0.183 / 0.266 / 0.344 | 0.201 / 0.304 / 0.397 | 0.125 / 0.375 / 0.75 |
| TE | 0.132 / 0.180 / 0.228 | 0.163 / 0.218 / 0.279 | 0.103 / 0.156 / 0.229 | 0.125 / 0.25 / 0.5 |

- `alpha_role = 1` if `lead8 ≥ 0.5` and window games ≥ 6.
- `ays_ceiling_watch = 1` if position is WR, `ays8 ≥ 0.304` and the leg is a NO on receiving yards at 75+ or 100+.
- `mid_share_floor = 1` if the leg is a YES floor rated 0.90+ and `lead8` is in the middle third (WR 0.125–0.375, TE 0.125–0.25).
- FTN cuts are set by the job in §9.5 from training seasons only.

No flag changes a probability, a rung, a stake or eligibility.

### 9.3 Shadow output schema (one JSONL row per NFL receiving leg considered)

| Field | Type | Notes |
|---|---|---|
| `ts_utc`, `ticker`, `side`, `is_prot`, `player_id` (GSIS), `team`, `game_id`, `market`, `threshold` | | Leg identity; `is_prot` must be true for every YES player prop |
| `ask`, `mid`, `quote_width_c` | float | Price at the time of the row; rows 5c or wider are flagged, not scored [C: CLA-125] |
| `p_model`, `p_cal` | float | Production values, unchanged |
| `window_games`, `ts8`, `fra8`, `ays8`, `lead8`, `tstr`, `rbsh8` | float | Free twins, as-of |
| `fr_share8`, `fr_rate8`, `chk_share8`, `des_share8`, `sd_share8`, `fr_minus_ts8`, `charted_cov8` | float or null | FTN fields; null until the feed is wired or when coverage is under 0.95 |
| `ftn_latest_week`, `ftn_pulled_utc` | | Freshness of the charting used |
| `alpha_role`, `ays_ceiling_watch`, `mid_share_floor` | 0/1 | §9.2 |
| `feature_asof_week` | int | Last week included; must be earlier than the game's week |
| `result`, `actual`, `graded_utc` | | Filled by the grader |
| `shadow_version` | string | `cla133_v1` |

Suggested path: `research/nfl_micro/shadow/cla133_first_read_YYYYMMDD.jsonl` [P]. Append-only.

### 9.4 Promotion criteria [P]

For `fr_share8` (or any FTN read field), all of the following on a chronological walk-forward with test seasons 2024–2026:

1. **Opportunity test.** Added out-of-sample R² on next-game target share over `ts8` of at least 1.8 points, season-week-clustered t ≥ 2.5. (Measured reference points: `fra` +0.01, trend +0.47, leak canary +3.34.)
2. **Leg test.** Nested Brier gain beyond baseline + `ts8` of at least 5 × 10⁻⁴ with t ≥ 2 on at least two of: 15+ yards, 2+ receptions, 3+ receptions; positive in every test season.
3. **90%+ set.** Among legs rated 0.90+ with the feature in the model: hit rate not below the baseline set's and at least 5% more legs, or at least +1.0 point of hit rate at an equal count.
4. **Canary.** The season-to-date version reported beside the as-of version in every table. If the as-of gain is under a fifth of the canary's, the result is treated as leak-shaped and rejected.
5. **Calibration.** Gap between hit rate and probability within ±1.5 points in every 0.05-wide band from 0.85 up, each with 150+ legs.
6. **Forward shadow.** At least 300 graded real NFL receiving legs carrying the field at quotes under 5c wide; flagged-cell hit rate minus ask not negative.
7. **Standing rules intact.** Protected Picks on for every Kalshi parlay, *PROT on every YES player prop, Dabble slips at exactly 16 legs, switch player rather than tighten a capped ceiling rung.

For `ays_ceiling_watch` to become a veto: two more seasons or 400 flagged real NO legs with a hit rate at least 2 points under the ask, and a walk-forward haircut gain with t ≥ 2.

Failing criterion 1 ends the evaluation. The simulation in §7 shows nothing downstream can pass without it.

### 9.5 Jobs worth running where Python is available [P]

| Job | Inputs | Output | Stop rule |
|---|---|---|---|
| **J1** `nfl_first_read_asof_v1` | FTN 2023–2026 and play-by-play at `/workspace/nfl_cos050_051/raw` [C] | Value counts of `read_thrown` by season; the §9.1 player-game table; criterion 1 and 2 tables with the canary alongside | Join rate under 98%; charted coverage under 95% of targets in any season; unknown `read_thrown` codes over 1% |
| **J2** `nfl_first_read_vs_twin` | J1 table + `CLA-133_scripts/fr.jsonl` | Correlation of `fr_share8` with `ts`, `fra`, `lead`; the share of `fr_share8` variance not explained by `ts` | If under 5% of variance is independent of `ts`, stop: the field is target share |
| **J3** `nfl_air_yards_ceiling_prices` | Kalshi NFL receiving-yard NO quotes from the tracker + twins | Hit minus ask for `ays_ceiling_watch` legs at quotes under 5c wide | Fewer than 150 flagged legs |

J2 is the cheapest decisive test. `fra` came out 0.989 correlated with `ts`; if the charted share is above about 0.97, criterion 1 cannot be met.

---

## 10. Limitations

1. **The charted field was not tested.** Every result is for free twins that cannot separate first reads from later reads. The verdict on NFL-07 itself is "untested, bar set", not "disproved".
2. **No prices in the walk-forward.** Probabilities come from a research model (CLA-081 M2). Real-price evidence is 137 Kalshi legs across two weeks with one game holding 8 of 10 YES misses.
3. **Missing zero games.** The weekly file has no row for a dressed player with no stat, so windows skip quiet games and floor hit rates are upper bounds [C: CLA-118].
4. **Team pools are slightly short.** Targets to fullbacks and other positions are not in the extract; `fra` and `ts` denominators miss them.
5. **Multiple comparisons.** About 250 honest tests were run. The §6.4 air-yards ceiling pattern and the §6.3 middle-third softness were found by looking, not predicted.
6. **Four test seasons.** FTN history on disk is reported as 2023–2026, which leaves three test seasons for the real field.
7. **Simulation assumptions.** §7 treats the feed's value as better volume forecasting with independent errors.
8. **Baseline dependence.** A stronger baseline (one that already uses `ts8` directly) would leave even less for any share feature.
9. **`read_thrown` code meanings are from the catalog and my memory**, not from the file.

---

## 11. Files and reproduction

All under `research/claude_architect/reports/CLA-133_scripts/`:

| File | Content |
|---|---|
| `README.md` | Twin definitions, every program, field guide, runner notes |
| `fr.jsonl` | 18,732 player-game × market rows with as-of twins, outcomes, canary and oracle fields |
| `tc.jsonl` | 3,558 team-game concentration rows |
| `e1_recy.jsonl`, `e1_rec.jsonl` | Single add-on results (§6.1) |
| `e2_recy.jsonl`, `e2_rec.jsonl` | Nested results (§6.2) |
| `cells.jsonl` | Operating cells (§6.3–6.5) |
| `fid_recy.jsonl`, `fid_rec.jsonl` | Required-fidelity simulation (§7) |
| `real_legs.jsonl` | 137 placed Kalshi receiving legs joined to twins (§6.7) |

Inputs were read-only: `CLA-066_scripts/pg.jsonl`, `CLA-118_scripts/j2.jsonl`, `CLA-105_scripts/nfl_legs105.jsonl`, `CLA-088_scripts/legs_u.jsonl`, `research/loss_autopsy/legs_all.jsonl`. No SQLite database, `-wal` or `-shm` file was opened. No production file was edited, no order or RFQ was sent, nothing was committed or pushed.

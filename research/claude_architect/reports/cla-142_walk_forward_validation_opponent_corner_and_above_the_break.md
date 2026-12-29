# CLA-142: Walk-forward validation of opponent corner and above-the-break three allowance (catalog item NBA-05)

Claude Architect, Worker 3. Written 2026-12-26 (PT). Research only: no production code, database, order, RFQ, daemon or git state was touched.

## 1. Verdict

**Reject for promotion.** Opponent corner and above-the-break three-point allowance does not improve the hit rate or calibration of 90%+ legs in any of the four leg classes tested (protected YES floors, NO ceilings, Dabble-range legs, tail totals). Keep one cheap field in shadow logs, and never use the vendor file's accuracy or makes columns as a signal.

What the data show, in order of importance:

1. **Only half of the idea is a real signal.** How often a defence lets opponents *attempt* threes carries into its next game: about 61% of a defence's prior deviation shows up again (corner 66%, above the break 55%). How well opponents *shoot* those threes does not carry over at all (slopes of -0.26 and -0.06, both indistinguishable from zero), and three-pointers *made* against a defence per game has no carry-over either (0.05 ± 0.16).
2. **The usable half is too small to matter at 90%+.** A defence one standard deviation more permissive raises a team's three-point attempts by about 4%. For a regular shooter that is worth at most 0.7 to 1.0 points of probability on a 1+ threes floor and about 0.8 points on a NO ceiling, and the measured player-level pass-through is roughly a third of that.
3. **Walk-forward models gain nothing.** Across 18,037 out-of-sample threes rungs and 12,375 points rungs, adding the feature changes the Brier score by 0.00005 or less in every 90%+ region, with standard errors of the same size.
4. **Kalshi asks already contain it.** On 5,147 real tracked Kalshi threes and points legs (1,430 priced at 90c or higher), hit rate minus ask does not vary with the feature. A held-out test (fit on early dates, score on later ones) shows no Brier gain in any of eight cells.
5. **A naive backtest would have said the opposite.** Joining the single Dec 26 Cleaning the Glass snapshot to earlier games makes "threes made allowed" look strongly predictive (slope 0.82 ± 0.18 against 0.05 ± 0.16 as-of) and produces a fake Brier gain at t = -2.9. Any backtest using that file on games before Dec 26 is invalid.
6. **Zone weighting adds nothing over a flat opponent index**, which matches the earlier quick test in CLA-067. Corner specialists do take more corner threes against corner-permissive defences (pass-through 0.57 ± 0.12), but the volume involved is a few hundredths of a made three per game.

Two cells came out positive among roughly 180 comparisons. Both are listed in section 9 as shadow hypotheses with pre-registered pass marks; neither is strong enough to act on.

No stake, leg-selection, gate or sizing change is proposed. Dollars moved by this report: $0.

## 2. Terms

- **Corner three / above-the-break three:** a three-point attempt taken from the straight section of the line near the baseline, or from anywhere else behind the arc. Cleaning the Glass calls the second group "Non Corner".
- **Allowance:** what a defence gives up. "Frequency allowed" is the share of opponents' field-goal attempts that come from a zone; "accuracy allowed" is opponents' make rate from it.
- **As-of feature:** computed only from games that finished before the game being predicted.
- **Twin:** the same statistic the vendor sells, rebuilt from local play-by-play so it can be computed as-of any date.
- **Floor / ceiling:** a YES leg on a low rung (player reaches at least k) or a NO leg on a high rung (player stays under k). "90%+" means the model or the ask puts the leg at 0.90 or higher.
- **Zone index:** the opponent's frequency allowed from each zone divided by the league rate, weighted by where the player takes his threes (section 4).

## 3. Data and method

### 3.1 Sources (all read with inline `jq`; Python and DuckDB are refused in this worker session)

| Source | Use | Size |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN box scores and play-by-play with shot coordinates, 2026-27 | 344 final games, Oct 20 to Dec 25; 688 team-games |
| `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/league_defense_shooting_{frequency,accuracy}_12_26_2026.csv` | Vendor columns `Corner Three`, `Non Corner`, `All Three`; used only to validate the twin and to size the leak | 30 teams, one snapshot |
| `reports/CLA-053_scripts/nba_panel_box.jsonl` | Real tracked Kalshi NBA legs with ask, bid, production probability and result | 6,890 threes and points legs, Dec 3 to 25 |
| `reports/CLA-077_scripts/nba_games.jsonl` | DraftKings closing total and spread | 344 games |
| `reports/CLA-085_scripts/nba_wf_legs.jsonl` | Walk-forward tail-total legs (line-relative) | 147 test games |
| `reports/CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 196 NBA threes legs, 65 joinable |

Only 13 games between Nov 16 and Nov 30 are in the summary folder, so the twin holds 21 to 25 games per team where the vendor has the full schedule.

### 3.2 Zone classification

ESPN shot coordinates put the basket at (25, 0) in feet. A three-point attempt is a **corner three when y ≤ 9** (the straight section ends 8.75 ft past the basket line), a **heave when y > 33** or the coordinate is missing, and **above the break** otherwise. Heaves are dropped.

| Check | Twin | Reference |
|---|---|---|
| Three-point attempts, corner + above the break | 25,829 | 25,878 in box scores (99.8%) |
| Three-point makes including 20 heaves | 9,193 | 9,193 in box scores |
| Heaves removed | 377 attempts, 20 makes | 328 of the 377 are absent from player box-score attempts |
| Corner share of threes | 27.6% | 27.5% implied by the vendor league row (10.9 / 39.7) |
| Corner accuracy / above-the-break accuracy | 36.9% / 35.0% | 37.2% / 35.4% vendor league row |

CLA-067 used y ≤ 12, which put the corner share at 30.5%. The y ≤ 9 cut fixes that.

### 3.3 Twin against the vendor snapshot (30 teams, twin through Dec 25)

| Column | Correlation, twin vs vendor | Twin mean / SD across teams | Vendor mean / SD |
|---|---:|---|---|
| Corner frequency allowed | 0.979 | 0.119 / 0.016 | 0.109 / 0.015 |
| Non-corner frequency allowed | 0.922 | 0.310 / 0.017 | 0.287 / 0.014 |
| All-three frequency allowed | 0.954 | | |
| Corner accuracy allowed | 0.818 | 0.369 / 0.025 | 0.371 / 0.026 |
| Non-corner accuracy allowed | 0.900 | 0.350 / 0.019 | 0.354 / 0.019 |
| All-three accuracy allowed | 0.844 | | |

The vendor's frequencies are lower because its denominator counts fouled shots and it removes garbage time. The twin is a faithful stand-in for the frequency columns and an adequate one for accuracy.

### 3.4 Walk-forward design

- Every team feature for game g uses that team's games before g; a team needs 8 prior games. League rates use all team-games on earlier slate dates.
- Every player feature uses the player's last 20 games played before g; a player needs 8.
- Rung models: logistic, four expanding folds over five blocks of slate dates, fitted by Newton steps with ridge 0.5. Test rows span 28 slate dates.
- Standard errors are clustered on slate date throughout.
- The eligible player population for rung models is mean minutes 15+ and at least one three-point attempt per game: 2,906 player-games, of which 2,479 fall in test folds.

## 4. Feature definitions

For opponent B before game g, with `S(x)` the sum over B's prior games of what its opponents did:

```
c3f_B  = S(corner 3PA) / S(FGA)            ab3f_B = S(above-break 3PA) / S(FGA)
c3p_B  = S(corner 3PM) / S(corner 3PA)     ab3p_B = S(above-break 3PM) / S(above-break 3PA)
idx_corner = c3f_B / c3f_league            idx_atb   = ab3f_B / ab3f_league
idx_flat   = (c3f_B + ab3f_B) / (c3f_league + ab3f_league)
acc_corner = c3p_B / c3p_league            acc_atb   = ab3p_B / ab3p_league
```

For player i with last-20 window sums:

```
cs_i      = (corner 3PA_i + 2.76) / (3PA_i + 10)          shrunk corner share (league 27.6%)
idx_zone  = cs_i * idx_corner + (1 - cs_i) * idx_atb       attempts only
idx_makes = [cs_i*c3p_lg*idx_corner*acc_corner + (1-cs_i)*ab3p_lg*idx_atb*acc_atb]
            / [cs_i*c3p_lg + (1-cs_i)*ab3p_lg]             attempts x raw accuracy
```

Model arms add one term to the baseline: `log(idx_flat)`, `log(idx_zone)`, `log(idx_makes)`, a four-term version (corner frequency, above-break frequency, corner accuracy, above-break accuracy separately), a last-10-games `idx_zone`, and two **leak arms** that swap in the opponent's full-season sums (what a join to the Dec 26 snapshot does). For points rungs each term is multiplied by the share of the player's points that come from threes, divided by 0.3. Features are scaled to roughly unit standard deviation before fitting.

Standard deviations across player-games: `idx_zone` 0.070, `idx_flat` 0.067, `idx_corner` 0.144, `idx_atb` 0.063, accuracy index 0.062, `idx_zone - idx_flat` 0.020, player corner share 0.134.

## 5. Does the allowance persist?

Regression of tonight's value for an offence on (own prior deviation from league, opponent defence's prior deviation from league). A defence slope of 1 means full carry-over; 0 means none. 440 team-games, 35 date clusters.

| Tonight's outcome for the offence | Mean | Defence slope, as-of (SE) | r | Defence slope, full-season snapshot (SE) | r | Offence slope, as-of (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Corner three frequency | 0.120 | **0.659 (0.069)** | 0.235 | 0.985 (0.070) | 0.397 | 0.931 (0.112) |
| Above-break three frequency | 0.310 | **0.554 (0.119)** | 0.135 | 1.098 (0.117) | 0.314 | 0.888 (0.062) |
| All-three frequency | 0.429 | **0.610 (0.080)** | 0.194 | 1.015 (0.089) | 0.349 | 0.948 (0.058) |
| Corner three accuracy | 0.376 | -0.257 (0.165) | -0.061 | 0.763 (0.256) | 0.105 | 0.090 (0.188) |
| Above-break accuracy | 0.353 | -0.064 (0.150) | -0.018 | 0.752 (0.159) | 0.184 | 0.140 (0.200) |
| All-three accuracy | 0.360 | -0.252 (0.152) | -0.072 | 0.502 (0.218) | 0.108 | 0.154 (0.157) |
| Threes made (count) | 13.51 | **0.046 (0.158)** | 0.011 | 0.820 (0.179) | 0.212 | 0.764 (0.107) |
| Points | 112.9 | 0.515 (0.096) | 0.241 | 0.856 (0.112) | 0.365 | 0.300 (0.111) |

Readings:

- Attempt frequency allowed is a stable trait of a defence. Accuracy allowed is not, and neither is the count of makes allowed, because the accuracy noise swamps the attempt signal.
- The snapshot columns show every slope near 1, including accuracy. That is each game's own result leaking into its predictor. The makes-allowed slope goes from 0.05 to 0.82 and its correlation from 0.01 to 0.21 through the leak alone.
- One standard deviation of all-three frequency allowed is 0.0286 of field-goal attempts. Times 0.61 and divided by the league share 0.429, that is **+4.1% three-point attempts** for the opposing team.

### 5.1 Player-level pass-through (2,906 player-games)

Each row regresses a player's count tonight on his own prior mean and on (prior mean × index deviation). The second coefficient is the pass-through.

| Outcome | Term | Pass-through (SE) |
|---|---|---:|
| Corner three attempts | own mean × (corner index − 1) | **0.566 (0.122)** |
| Corner three attempts | own mean × (above-break index − 1), placebo | -0.491 (0.343) |
| Above-break attempts | own mean × (above-break index − 1) | 0.177 (0.190) |
| Above-break attempts | own mean × (corner index − 1), placebo | -0.059 (0.067) |
| Three-point attempts | own mean × (zone index − 1) | 0.194 (0.157), RMSE 2.3150 |
| Three-point attempts | own mean × (flat index − 1) | 0.183 (0.146), RMSE 2.3151 |
| Three-point attempts | zone minus flat, added to flat | 0.264 (0.487) |
| Threes made | own mean × (zone index − 1) | 0.172 (0.237) |
| Threes made | own mean × (accuracy index − 1) | **-0.656 (0.227)** |
| Points | 3 × mean threes × (zone index − 1) | -0.080 (0.322) |

- The corner effect is real for corner shooters but small in volume. For a player who takes two corner threes a game, a one-SD opponent (±14% on the corner index) moves him by about 0.16 attempts and 0.06 makes.
- Total three-point attempts respond less at player level (0.19) than at team level (0.61). The difference is within two to three standard errors, so the true player figure could be anywhere from zero to the team figure.
- Zone weighting and the flat index fit attempts equally well (RMSE identical to three decimals).
- Raw accuracy allowed enters with the wrong sign. A defence that has "allowed" hot shooting gives up fewer makes afterwards. Using the vendor accuracy table as a positive signal would be worse than ignoring it.

### 5.2 Mechanical upper bound on a leg

Poisson arithmetic with the full team-level +4.1% applied to one player (an upper bound, since the measured player pass-through is about a third of this):

| Leg | Player mean | Probability at league-average opponent | At +1 SD opponent | Change |
|---|---:|---:|---:|---:|
| YES 1+ threes | 2.8 | 0.9392 | 0.9458 | +0.7 points |
| YES 1+ threes | 2.2 | 0.8892 | 0.8988 | +1.0 points |
| NO 5+ threes (probability of going over) | 2.0 | 0.0527 | 0.0604 | -0.8 points on the NO |
| NO 4+ threes (probability of going over) | 1.5 | 0.0656 | 0.0736 | -0.8 points on the NO |
| Over 2.5 threes (Dabble-range) | 2.6 | 0.4816 | 0.5080 | +2.6 points |

At 90%+ the largest plausible effect is under one point per standard deviation, smaller than one Kalshi price tick plus the spread.

## 6. Walk-forward rung models (out of sample)

Baseline `p0` uses only the player's own last-20 mean and the rung distance. "Floor" = `p0` ≥ 0.90, "ceiling" = `p0` ≤ 0.10 (a NO leg at 90%+), "Dabble range" = favoured side between 0.58 and 0.90. ΔBrier is arm minus baseline; negative is better.

### 6.1 Threes

| Region | Legs (player-games) | Hit rate, favoured side | Mean predicted | Baseline Brier | ΔBrier flat (SE) | ΔBrier zone (SE) | ΔBrier makes (SE) | ΔBrier four-term (SE) | ΔBrier leak arm, zone (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Floors ≥ 0.90 | 149 (136) | 0.9329 | 0.9276 | 0.06228 | -0.00002 (0.00015) | -0.00005 (0.00014) | +0.00018 (0.00021) | +0.00019 (0.00037) | -0.00018 (0.00040) |
| Ceilings, NO ≥ 0.90 | 9,396 (2,471) | 0.9745 | 0.9730 | 0.02417 | +0.00001 (0.00001) | +0.00001 (0.00001) | +0.00002 (0.00001) | +0.00003 (0.00003) | -0.00002 (0.00002) |
| Dabble range | 7,284 (2,479) | n/a | n/a | 0.17603 | +0.00002 (0.00007) | -0.00003 (0.00007) | +0.00008 (0.00014) | +0.00002 (0.00025) | **-0.00049 (0.00017)** |
| All rungs | 18,037 (2,479) | n/a | n/a | 0.10067 | 0.00000 (0.00004) | -0.00002 (0.00004) | +0.00007 (0.00007) | +0.00009 (0.00012) | **-0.00026 (0.00011)** |

Log loss tells the same story (all rungs: zone -0.00007 ± 0.00011; leak arm -0.00083 ± 0.00029). The last-10-games variant matches the season-to-date one (all rungs -0.00002 ± 0.00004).

Fitted coefficient on the scaled feature, by fold (logit per one SD):

| Arm | Fold 1 | Fold 2 | Fold 3 | Fold 4 |
|---|---:|---:|---:|---:|
| Flat index | -0.047 | -0.004 | +0.027 | +0.047 |
| Zone index | -0.038 | +0.006 | +0.041 | +0.054 |
| Makes index (attempts × accuracy) | -0.110 | -0.072 | -0.032 | -0.028 |
| Four-term: above-break accuracy | -0.174 | -0.111 | -0.081 | -0.086 |
| Leak arm, zone | +0.061 | +0.111 | +0.139 | +0.149 |
| Leak arm, makes | +0.052 | +0.110 | +0.174 | +0.173 |

The honest zone coefficient changes sign across folds and ends near +0.05, about what section 5.2 predicts. The leak coefficients are positive from the first fold and three times larger.

Calibration of the 90%+ sets, baseline then baseline + zone (n, predicted, hit):

| Bin | Floors, baseline | Floors, + zone | Ceilings (NO), baseline | Ceilings (NO), + zone |
|---|---|---|---|---|
| 0.90–0.93 | 89, 0.915, 0.910 | 93, 0.914, 0.914 | 913, 0.916, 0.911 | 924, 0.916, 0.915 |
| 0.93–0.96 | 50, 0.941, 0.960 | 53, 0.941, 0.962 | 1,458, 0.947, 0.949 | 1,473, 0.947, 0.948 |
| 0.96+ | 10, 0.970, 1.000 | 10, 0.969, 1.000 | 7,025, 0.986, 0.988 | 7,005, 0.986, 0.988 |

Leg-set changes when the 0.90 cut is applied to the augmented model instead of the baseline:

| Arm | Floors: set → new set (hit) | Vetoed (hit) | Promoted (hit) | Ceilings: set → new set (NO hit) | Vetoed (NO hit) | Promoted (NO hit) |
|---|---|---|---|---|---|---|
| Zone | 149 (0.933) → 156 (0.936) | 3 (1.000) | 10 (1.000) | 9,396 (0.9745) → 9,402 (0.9746) | 28 (0.893) | 34 (0.941) |
| Flat | → 153 (0.928) | 4 (1.000) | 8 (0.875) | → 9,398 (0.9746) | 25 (0.920) | 27 (0.963) |
| Makes | → 158 (0.918) | 4 (1.000) | 13 (0.769) | → 9,414 (0.9746) | 43 (0.861) | 61 (0.918) |
| Four-term | → 175 (0.926) | 4 (1.000) | 30 (0.900) | → 9,449 (0.9736) | 90 (0.922) | 143 (0.888) |
| Leak arm, zone | → 156 (0.942) | 8 (0.875) | 15 (1.000) | → 9,416 (0.9739) | 84 (0.929) | 104 (0.885) |

The makes and four-term arms promote worse legs than they remove.

Outcome by opponent zone-index tercile inside the 90%+ sets (baseline prediction is flat across terciles by construction):

| Set | Low-allowance opponents | Middle | High-allowance opponents |
|---|---|---|---|
| Floors, P(reach rung): n, observed, `p0` | 49, 0.939, 0.927 | 50, 0.920, 0.927 | 50, 0.940, 0.929 |
| Ceilings, P(go over): n, observed, `p0` | 3,132, 0.0220, 0.0267 | 3,132, 0.0252, 0.0271 | 3,132, 0.0294, 0.0272 |

The ceiling blow-up rate rises from 2.20% to 2.94% with opponent allowance across about two standard deviations of the index. That is the direction section 5.2 predicts, at about half its upper-bound size. It is not solid enough to use:

- Unclustered z is 1.85, and several rungs of one player-game are counted together, so the true figure is lower.
- Opponents half an SD above average beat opponents half an SD below on only 13 of 26 dates (60 of 2,192 against 57 of 2,816 overall).
- In the 0.90–0.96 band the order is low 5.4% (n 689), middle 7.2% (1,118), high 6.9% (564), which is not monotone.
- By rung, 3+ runs the other way (5.2% low, 4.6% high); 4+ through 8+ run the expected way by 0.4 to 1.3 points.
- By date half the gap is 2.10% vs 2.96% (before Dec 8) and 1.94% vs 2.52% (after).

### 6.2 Points

| Region | Legs (player-games) | Hit rate, favoured side | Mean predicted | Baseline Brier | ΔBrier zone (SE) | ΔBrier makes (SE) | ΔBrier four-term (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Floors ≥ 0.90 | 1,522 (1,135) | 0.9632 | 0.9484 | 0.03514 | +0.00003 (0.00001) | +0.00012 (0.00008) | +0.00015 (0.00014) |
| Ceilings, NO ≥ 0.90 | 2,778 (2,308) | 0.9467 | 0.9385 | 0.05004 | 0.00000 (0.00001) | -0.00004 (0.00005) | +0.00004 (0.00009) |
| Dabble range | 6,893 (2,470) | n/a | n/a | 0.17432 | 0.00000 (0.00006) | +0.00037 (0.00029) | +0.00089 (0.00044) |
| All rungs | 12,375 (2,479) | n/a | n/a | 0.13651 | -0.00002 (0.00004) | +0.00021 (0.00015) | +0.00048 (0.00030) |

Points floors get very slightly worse with the feature. By tercile of the zone index, floors hit 0.961, 0.968, 0.961 and ceilings go over 5.7%, 5.3%, 5.0% (the opposite of the threes direction). Nothing here supports using three-point allowance on protected star points floors.

## 7. Real Kalshi legs

Legs from the CLA-053 tracked-leg panel joined on game and player. 5,377 of 6,890 threes and points legs joined. Of the 1,513 that did not, 1,317 are dated Dec 22, 23 or 25; I did not trace the cause game by game. Legs with a quote 5c or wider are dropped (the CLA-125 width trap), leaving 5,147 on 15 slate dates.

Every leg in the panel is on the plain `KXNBA3PT` or `KXNBAPTS` series; it holds no `*PROT` leg. A YES player prop is only ever placed on a `*PROT` series, so the YES rows below measure the feature against the plain-series ask, not against the price a protected leg would pay.

"Favourable" means a higher zone index for a YES leg and a lower one for a NO leg. The slope is from regressing hit minus ask on the side-signed log zone index (one SD is 0.067).

| Market, side, band | Legs | Hit | Ask | Hit − ask by tercile, unfavourable → favourable (SE) | Slope (SE) | t |
|---|---:|---:|---:|---|---:|---:|
| Threes YES, all | 803 | 0.8144 | 0.8092 | -0.008 (0.019), +0.018 (0.027), +0.006 (0.021) | -0.082 (0.167) | -0.49 |
| Threes YES, ask ≥ 0.90 | 127 | 0.9370 | 0.9137 | -0.033 (0.045), +0.014 (0.037), +0.088 (0.002) | +0.761 (0.312) | **2.43** |
| Threes NO, all | 1,780 | 0.8455 | 0.8455 | 0.000 (0.018), -0.006 (0.017), +0.006 (0.014) | +0.025 (0.169) | 0.15 |
| Threes NO, ask ≥ 0.90 | 633 | 0.9400 | 0.9356 | -0.006 (0.019), +0.023 (0.014), -0.003 (0.018) | -0.062 (0.118) | -0.53 |
| Points YES, all | 894 | 0.7953 | 0.8099 | -0.014 (0.018), -0.002 (0.025), -0.028 (0.027) | -0.040 (0.259) | -0.15 |
| Points YES, ask ≥ 0.90 | 130 | 0.8846 | 0.9167 | -0.033 (0.047), -0.008 (0.034), -0.054 (0.052) | +0.102 (0.573) | 0.18 |
| Points NO, all | 1,670 | 0.8323 | 0.8356 | -0.011 (0.015), -0.003 (0.012), +0.004 (0.016) | -0.022 (0.154) | -0.14 |
| Points NO, ask ≥ 0.90 | 540 | 0.9241 | 0.9332 | +0.010 (0.024), -0.014 (0.016), -0.024 (0.020) | -0.215 (0.257) | -0.84 |

Ten feature variants were run in each cell (flat, zone, makes, corner only, above-break only, each accuracy term, points-weighted zone, and both leak versions). Seven of eight cells show nothing above |t| = 1.9 for any variant. For threes NO legs at 90c+, the 95% interval on a one-SD move is -2.0 to +1.1 points of hit rate, so an effect of two points or more per SD is ruled out.

### 7.1 The one positive cell: threes YES at 90c+

All 127 legs are 1+ threes floors on 45 players in 71 games; 8 missed. None of the 8 misses fell in the favourable tercile (43 of 43 hit against an ask of 0.912). Checks:

| Check | Result |
|---|---|
| Chance that 8 misses all land outside a 43-leg tercile | 3.3%, before counting the 80 slopes examined in this section |
| Zone index of the 8 misses | five negative, three slightly positive (+0.002, +0.009, +0.028) |
| Ask band 0.93+ | 0.889 (n 9) vs 0.900 (n 10): no gap |
| Ask band 0.90–0.93 | low half 0.907 (n 54), high half 0.981 (n 54) |
| Ask band 0.85–0.90 | low half 0.922, high half 0.897: **reversed** |
| Ask band 0.80–0.85 | low half 0.846, high half 0.783: **reversed** |
| Ask band 0.70–0.80 | 0.715 vs 0.729: flat |
| Date halves at 90c+ | before Dec 11: 0.900 vs 0.952 (n 20, 21); from Dec 11: 0.907 vs 0.977 (n 43, 43) |
| Same set in the synthetic panel (section 6.1 floors) | 0.939, 0.920, 0.940 by tercile: flat |

The effect lives in one ask band, reverses in the two bands below it, rests on eight events and is absent from the larger synthetic floor set. I treat it as chance and list it as hypothesis H1 in section 9.

### 7.2 Held-out test

Fit `hit − ask = a + b × signed log zone index` on the early dates, apply to the later dates, and compare the Brier score with an intercept-only correction. Sides pooled.

| Market, band | Split date | Train / test legs | Fitted b | Ask Brier on test | ΔBrier zone (SE) | ΔBrier makes (SE) |
|---|---|---|---:|---:|---:|---:|
| Threes, all | Dec 10 | 616 / 1,967 | +0.102 | 0.13129 | +0.00009 (0.00013) | -0.00001 (0.00009) |
| Threes, all | Dec 13 | 1,305 / 1,278 | -0.051 | 0.12083 | +0.00003 (0.00008) | -0.00001 (0.00010) |
| Threes, ask ≥ 0.90 | Dec 10 | 172 / 588 | +0.025 | 0.06020 | -0.00001 (0.00002) | +0.00003 (0.00007) |
| Threes, ask ≥ 0.90 | Dec 13 | 369 / 391 | +0.031 | 0.04035 | 0.00000 (0.00005) | +0.00002 (0.00006) |
| Points, all | Dec 10 | 595 / 1,969 | -0.257 | 0.14066 | +0.00042 (0.00020) | +0.00003 (0.00013) |
| Points, all | Dec 13 | 1,248 / 1,316 | -0.030 | 0.14001 | 0.00000 (0.00003) | +0.00013 (0.00004) |
| Points, ask ≥ 0.90 | Dec 10 | 151 / 519 | -0.449 | 0.07531 | +0.00070 (0.00110) | -0.00021 (0.00017) |
| Points, ask ≥ 0.90 | Dec 13 | 319 / 351 | -0.266 | 0.07481 | +0.00017 (0.00090) | -0.00029 (0.00024) |

No cell improves on the ask.

### 7.3 Production gate context

`research/live_snipe/preplacement_gate.py` (lines 55–59, 159–160 and 336–350 as read at 11:16 PM PT on Dec 26) carries rule BP-59: a `KXNBA3PT` NO leg with ask or mid at 0.80 or higher is refused. NBA threes NO ceilings at 90%+ therefore cannot be placed today, so even a real ceiling effect would have no route into a ticket. Nothing in this report argues for changing BP-59.

## 8. Tail totals, Dabble and combo efficiency

### 8.1 Tail-total boosters (220 games with both teams at 8+ prior games)

Game feature: the two defences' deviations from league, summed. Outcome: final total minus DraftKings closing total.

| Summed defence feature | SD | Slope of (total − close) (SE) | Effect of +1 SD |
|---|---:|---:|---:|
| All-three frequency allowed | 0.0395 | +32.0 (25.4) | +1.3 points, t 1.26 |
| Corner frequency allowed | 0.0233 | -6.1 (35.4) | -0.1 |
| Above-break frequency allowed | 0.0266 | +75.2 (43.8) | +2.0, t 1.72 |
| All-three accuracy allowed | 0.0300 | -73.4 (40.6) | -2.2, t -1.81 |
| Threes made allowed per game | 1.55 | -0.71 (0.76) | -1.1 |
| Points allowed per game | 7.23 | -0.20 (0.16) | -1.5 |

- Combined made threes do respond to the frequency feature (+29.4 ± 6.3 per unit, about +1.2 makes per SD), so the feature moves three-point volume as expected.
- The closing total is already lower where both defences concede threes (-26.2 ± 9.6 per unit). Nothing is left in the residual: no slope reaches |t| = 2 among eight.

Tail frequency by quintile of the all-three frequency feature (44 games each, lowest to highest):

| Outcome vs close | Q1 | Q2 | Q3 | Q4 | Q5 |
|---|---:|---:|---:|---:|---:|
| 20+ away in either direction | 11 | 11 | 9 | 6 | 8 |
| 25+ away in either direction | 5 | 5 | 4 | 5 | 5 |
| 20+ over | 5 | 7 | 8 | 3 | 6 |
| 20+ under | 6 | 4 | 1 | 3 | 2 |

On CLA-085's walk-forward tail legs (147 test games; "high" = top tercile of the feature, 47 games):

| Leg | Hit, high (n 47) | Hit, others (n 100) | CLA-085 predicted | Slope of (hit − predicted) on the feature (SE) |
|---|---:|---:|---:|---:|
| NO Over close + 20 | 0.915 | 0.870 | 0.879 | +0.09 (0.51) |
| NO Over close + 25 | 0.936 | 0.960 | 0.924 | -0.07 (0.55) |
| NO Over close + 30 | 0.957 | 0.980 | 0.954 | -0.19 (0.35) |
| YES Over close − 20 | **1.000** | 0.860 | 0.877 | +1.56 (0.52), t 3.0 |
| YES Over close − 25 | 1.000 | 0.920 | 0.909 | +0.49 (0.33) |
| YES Over close − 30 | 1.000 | 0.950 | 0.956 | +0.20 (0.30) |

NO Over legs show nothing and change sign by rung. The YES Over result is the second positive cell: no game in the high group finished 20 or more under the close in the test window. Reasons not to act on it:

- 47 of 47 at a 0.877 base rate has a 0.2% chance, but this is the largest of about 30 total-related cells examined.
- More threes should widen the spread of totals, not narrow it, so there is no mechanism.
- At 25+ away from the close the quintile counts are flat (5, 5, 4, 5, 5).
- With the cut fixed on the games before Dec 4, those games show 2 of 36 high-group totals 20+ under against 6 of 72 others (5.6% against 8.3%), a small gap. Nearly all of the effect sits in the games from Dec 4 on (0 of 34 against 8 of 78).
- No Kalshi ask is on disk for these legs, so the comparison is with a model probability, not an executable price.

It is listed as hypothesis H2 in section 9.

### 8.2 Dabble 16-leg accuracy

- Graded Dabble NBA threes legs that join to the feature: 65 (of 196). Unfavourable half hit 0.563 (n 32), favourable half 0.667 (n 33). The gap of 10 points has a standard error of about 12.
- Points legs: 20 joined; too few to read.
- The synthetic Dabble-range set is the better evidence: 7,284 threes rungs, ΔBrier -0.00003 ± 0.00007.

No change to Dabble leg selection is supported. Slips stay at exactly 16 legs.

### 8.3 Combo multiplier efficiency and auditing

- A feature that does not move hit rate relative to the ask cannot improve the multiplier earned per unit of risk. No combo construction change follows.
- For pre-bet audits and post-mortems the attempt index is useful only as an annotation: it lets a later, larger sample settle H1 and the ceiling gradient in section 6.1. It should not change any audit verdict.

## 9. Shadow hypotheses and promotion criteria

Both hypotheses are logged only. Neither changes a leg, a stake or a gate decision.

| ID | Rule, fixed now | Evidence today | Pass mark on new data (games after 2026-12-26) |
|---|---|---|---|
| H1 | YES 1+ threes leg, ask 0.90–0.93, quote under 5c wide, `log(idx_zone)` ≥ +0.03; log both the plain and the `*PROT` quote | 43 of 43 in the top tercile on plain-series legs; fails the adjacent-band check | At least 150 flagged legs on 25+ slate dates with at most 6 misses, scored against the `*PROT` ask; unflagged legs in the same band no better than ask + 1 point; same direction in both date halves |
| H2 | YES Over (close − 20) in games where the two defences' all-three frequency deviations sum to ≥ +0.015 | 47 of 47 in walk-forward test games; no mechanism; absent in the first half | At least 60 flagged games with at most 2 finishing 20+ under the close; unflagged rate at least 8%; realised hit rate at least 2 points above the Kalshi ask on the flagged legs |

General promotion bar for any version of this feature on player legs:

1. At least 600 new settled real legs priced 0.90+ with quotes under 5c wide, on at least 25 slate dates, with the index logged before tip.
2. Walk-forward ΔBrier against the ask of -0.0005 or better, and ΔBrier + 2 SE below zero with date-clustered errors.
3. Top-minus-bottom tercile gap in hit minus ask of at least 2 points, clustered z at least 2.5.
4. Same sign in both date halves and in the 0.85–0.90, 0.90–0.93 and 0.93+ ask bands.
5. Computed from as-of sums only. A vendor snapshot may be used only for games dated after the snapshot.

Kill criteria: after 600 such legs, if the tercile gap is under 1 point or changes sign between halves, stop logging and close NBA-05.

Hard rules regardless of outcome:

- Do not use `Corner Three`, `Non Corner` or `All Three` from the vendor **accuracy** file, or any "threes made allowed" figure, as a leg input. They carry no forward information and entered with the wrong sign here.
- Do not join the Dec 26 vendor snapshot to any game on or before Dec 26.

## 10. Shadow output schema

One JSON line per candidate leg, appended to a shadow file such as `research/shadow/cla142_zone_allow.jsonl` (path is a suggestion; nothing was created).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla142_zone_allow_v1` |
| `asof_utc` | string | when the row was written; must precede tip |
| `slate_date`, `game_id`, `ticker` | string | leg identity |
| `leg_class` | string | `threes_yes_floor`, `threes_no_ceiling`, `points_yes_floor`, `points_no_ceiling`, `total_yes_over`, `total_no_over` |
| `player_id`, `team`, `opp` | string | null `player_id` for totals |
| `opp_games_prior` | int | must be 8 or more, else indices are null |
| `feature_max_game_date` | string | latest game used; must be before `slate_date` |
| `lg_c3_freq`, `lg_ab3_freq` | number | league rates as-of |
| `opp_c3_freq_allowed`, `opp_ab3_freq_allowed` | number | opponent rates as-of |
| `idx_corner`, `idx_atb`, `idx_flat` | number | ratios to league |
| `player_corner_share` | number | shrunk, last 20 games |
| `idx_zone`, `log_idx_zone` | number | section 4 |
| `game_xtf` | number | summed all-three frequency deviation of both defences (totals rows) |
| `flag_h1`, `flag_h2` | bool | section 9 rules |
| `ask`, `bid`, `cal_p` | number | quote and production probability at `asof_utc` |
| `prot` | bool | true when the ticker is a `*PROT` series; every YES player prop must be |
| `gate_decision_changed` | bool | always false while in shadow |
| `result` | int or null | filled at settlement |
| `source` | string | `espn_pbp_twin` |

## 11. Prototype

Not executed: Python is refused in this worker session. The logic mirrors the `jq` programs that produced every number above (saved in `CLA-142_scripts/README.md`).

```python
"""cla142_zone_allowance.py -- shadow-only prototype (never run). Reads ESPN summary JSON."""
import json, math, glob
from collections import defaultdict

CORNER_Y_MAX, HEAVE_Y_MIN, MIN_GAMES = 9, 33, 8

def zone(play):
    y = (play.get("coordinate") or {}).get("y")
    if y is None or y > HEAVE_Y_MIN or y < -8:
        return "heave"
    return "corner" if y <= CORNER_Y_MAX else "atb"

def team_game_rows(path_glob):
    rows = []
    for f in glob.glob(path_glob):
        g = json.load(open(f))
        comp = g["header"]["competitions"][0]
        fga = defaultdict(int)
        for grp in g["boxscore"]["players"]:
            st = grp["statistics"][0]
            i = st["names"].index("FG")
            for a in st["athletes"]:
                if a.get("stats"):
                    fga[grp["team"]["id"]] += int(a["stats"][i].split("-")[1])
        z = defaultdict(lambda: defaultdict(int))
        for p in g.get("plays", []):
            if p.get("shootingPlay") and p.get("pointsAttempted") == 3 \
                    and "Free Throw" not in p["type"]["text"]:
                z[p["team"]["id"]][zone(p)] += 1
        tids = [c["team"]["id"] for c in comp["competitors"]]
        for me, opp in (tids, tids[::-1]):
            rows.append({"game": g["header"]["id"], "date": comp["date"], "def": opp,
                         "fga": fga[me], "c3a": z[me]["corner"], "ab3a": z[me]["atb"]})
    return sorted(rows, key=lambda r: r["date"])       # offence `me` shot against defence `opp`

def asof_indices(rows, opp, before):
    prior = [r for r in rows if r["date"] < before]
    mine = [r for r in prior if r["def"] == opp]
    if len(mine) < MIN_GAMES:
        return None
    f = lambda rs, k: sum(r[k] for r in rs) / sum(r["fga"] for r in rs)
    return {"idx_corner": f(mine, "c3a") / f(prior, "c3a"),
            "idx_atb": f(mine, "ab3a") / f(prior, "ab3a"),
            "idx_flat": (f(mine, "c3a") + f(mine, "ab3a")) / (f(prior, "c3a") + f(prior, "ab3a")),
            "opp_games_prior": len(mine), "feature_max_game_date": mine[-1]["date"]}

def zone_index(ix, corner_3pa_last20, total_3pa_last20):
    cs = (corner_3pa_last20 + 2.76) / (total_3pa_last20 + 10)
    idx = cs * ix["idx_corner"] + (1 - cs) * ix["idx_atb"]
    return {"player_corner_share": cs, "idx_zone": idx, "log_idx_zone": math.log(idx)}

def flag_h1(leg, zi):
    return (leg["leg_class"] == "threes_yes_floor" and leg["rung"] == 1
            and 0.90 <= leg["ask"] < 0.93 and leg["ask"] - leg["bid"] < 0.05
            and zi["log_idx_zone"] >= 0.03)
```

## 12. Standing rules

- **Scope:** NBA only, one of the six core sports. No soccer, tennis, UFC or other sport was read. The feature has no counterpart tested here for NFL, NHL, NCAAB, NCAAF or MLB.
- **Protected Picks and \*PROT:** unchanged. Every Kalshi parlay keeps Protected Picks enabled and every YES player prop stays on a `*PROT` series. H1 concerns YES threes props, so any flagged leg must be the `*PROT` version; the shadow row records this.
- **Exposure caps:** no ceiling rung is proposed. If a safer ceiling rung is at its cap, the rule remains to switch to a different player, not to a tighter rung.
- **Dabble:** slips stay at exactly 16 legs; no selection change.
- **Priority:** all tests score hit rate and calibration, not quote EV.
- **Stakes:** no dollar amount changes. $0 at risk from this report.

## 13. Limitations

- One partial season: 344 of roughly 457 games played to date, 35 feature dates, 15 real-leg dates. The summary folder is thin for Nov 16–30 and for Dec 22–25.
- The twin is not garbage-time filtered and its frequency denominator differs from the vendor's. Correlations with the vendor are 0.92–0.98 for frequency, 0.82–0.90 for accuracy.
- Defence rates are not adjusted for the strength of the offences faced. The persistence regression controls for tonight's offence only.
- ESPN coordinates are whole feet, so shots within half a foot of the corner boundary can be misfiled. The league corner share matches the vendor within 0.1 point.
- The catalog's finer split (wing against top of the arc, from NBA `shotchartdetail`) is not on disk and was not tested.
- Real legs are tracked legs, not placed legs, all on plain (non-`*PROT`) series, and I took the panel's pre-tip quote as given without re-deriving quote times.
- About 180 leg-outcome comparisons were run. Three exceeded |t| = 2.4 on as-of features (H1, H2 and the wrong-signed accuracy term), which is close to what chance alone produces at that count.
- Everything was computed with inline `jq`. The Python prototype in section 11 has not been run.

## 14. Files

All under `research/claude_architect/reports/CLA-142_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `g142.jsonl` | 344 | Per game: team and player corner, above-break and heave attempts and makes, with box lines |
| `feat142.jsonl` | 688 + 3,965 | `rt: "tg"` team-game rows and `rt: "pl"` player-game rows with as-of sums (`D` season to date, `D10` last ten, `DS` full-season leak version), league sums and closing lines |
| `oof142.jsonl` | 8 + 30,412 | Fold weights (`wrow: 1`) and out-of-fold rung probabilities for threes and points under eight arms |
| `legs142.jsonl` | 6,890 | Real Kalshi threes and points legs with the features; `um: 1` marks unjoined legs |
| `README.md` | | Field guide and the `jq` programs |

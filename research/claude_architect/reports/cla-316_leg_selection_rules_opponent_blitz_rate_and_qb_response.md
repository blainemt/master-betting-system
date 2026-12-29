# CLA-316 — Leg-selection rules: opponent blitz rate and QB response (catalog item NFL-05)

Chief Quant & Pre-Live Auditor (Claude). Written December 27, 2026 (PT). Research, specification and prototype only. No production code, database, order, RFQ, daemon or git state was touched, and no result for a game on or after December 27, 2026 was opened. This is the third brief on the stat, after CLA-131 (walk-forward validation) and CLA-221 (shadow prototype).

## Executive summary

1. **Decision: blitz rate and quarterback blitz response earn no inclusion rule and no veto.** They stay logged fields with a probability shift of 0 and a stake change of $0. Everything below is a proposal for Blaine; nothing is live.
2. **This is the first brief on the stat that ran on real charting.** Python worked in this session, so I built as-of features from 63,558 charted dropbacks (2023–2025 pass-rusher counts, plus the repo's FTN blitz rates) instead of the box-score stand-in the two earlier briefs had to use. That stand-in correlates only 0.29 with the real rate, so the earlier nulls were weak evidence. The verdict is the same on real data.
3. **The defence half is a real, stable trait that does not move legs.** A defence's true blitz rate persists (split-half 0.62) and ranges from 14% to 51% by team-season. Yet 2,911 floors rated 90%+ hit 92.6% against blitz-heavy defences, 92.5% against the middle third and 92.8% against blitz-light ones (predicted 92.5%).
4. **The quarterback half is noise.** A quarterback's blitz split does not carry from one season to the next (correlation −0.23 over 49 pairs), and its spread across quarterbacks is no wider than sampling error. The catalog's headline flag, a blitz-heavy defence against a quarterback with a bad split, marks legs that hit 96.2%, against 92.4% for the rest. A veto on it would remove good legs.
5. **The checkdown idea fails again.** Short throws are 31.1% of attempts against the blitz and 30.3% otherwise. Running-back receiving floors hit 79.5% against blitz-heavy defences and 82.8% against blitz-light ones.
6. **One lead worth a forward test, not a rule.** Running-back rushing-yards floors rated 90%+ hit 84.7% (59 legs) against top-tenth blitz defences and 93.7% otherwise. The sign holds in all three seasons, on a second baseline model and down the whole rung ladder. Its t-statistic is −2.7 against a bar of about 3.5 for roughly 116 tests. It is offered as a free tie-break only (rule S1).
7. **Blitz changes neither dependence nor tails.** Legs behind one quarterback are tied together equally against blitz-heavy and blitz-light defences (pair correlation 0.115 against 0.091, z 0.4). Player NO ceilings, tail totals and alternate spreads are flat across blitz buckets.
8. **Rules proposed (§4):** probability floor first; no blitz veto; a starter-confirmation check; at most three YES passing legs behind one quarterback per ticket; one leg per player per ticket; one quarterback cluster on at most half of a ladder; switch players, never tighten a rung, when a cap binds. Protected Picks and `*PROT` on every YES player prop are unchanged. Dabble slips stay at exactly 16 legs.
9. **Executed prototype.** `CLA-316_scripts/` holds the feature builder, the leg tests, a rule engine with 18 passing unit tests, and 98 sample shadow rows (schema `cla316.nfl05.rules.v1`). Every row has `promoted=false`, `action=NONE`.
10. **What blocks any live use.** No 2026 charting is on disk, so every NFL leg today would carry `NO_CHARTING`. No historical Kalshi NFL prop prices exist for 2023–2025, so nothing here has been tested against the mid.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed, not tested.

Terms: a **dropback** is a play where the quarterback drops to pass (attempt, sack or scramble). A **blitz** here means five or more pass rushers; FTN's own definition (at least one blitzer) is used as a second measure. A **floor** is a YES leg at a low rung. A **cluster** is all player legs behind one offence in one game.

---

## 1. Data, panels and timing guards

### 1.1 Sources [M]

| Source | Use | Coverage |
|---|---|---|
| `research/nfl_specialist/ns9_cos028/raw/pbp_participation_2023..2025.parquet` | `number_of_pass_rushers`, `was_pressure`, `time_to_throw` per play | 2023–2025, regular season and playoffs |
| `…/raw/play_by_play_2023..2025.csv.gz` | Dropback flag, passer, yards, sacks, air yards | Same |
| `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet` | FTN `tb_nfl_opp_blitz_rate`, `tb_nfl_opp_pressure_rate`, built strictly prior (`build_nfl_tactical.py:40, 188–196`: blitz = `n_blitzers ≥ 1`, previous six games in the season, shifted one game, shrunk to 0.27) | 2023–2025; 908 team-games from week 4 on |
| `CLA-312_scripts/ql.jsonl` | Quarterback passing-yards floors rated 90%+ | 984 legs, 2023–2025 |
| `CLA-081_scripts/preds.jsonl` | Walk-forward rung probabilities for receiving yards, receptions and rushing yards | WR/TE and RB, 2023–2025 |
| `CLA-105_scripts/fl105.jsonl`, `nfl_legs105.jsonl` | Second baseline for RB floors; game tail legs | 2023–2025 |
| `CLA-131_scripts/bzf.jsonl` | The box-score twin, for comparison only | 2023–2025 |

Not available: FTN play-level rows (outside the allowed directory), any charting for 2026, and Kalshi NFL prop prices before December 2026.

### 1.2 Charting quality [M]

- 63,558 dropbacks; 63,130 (99.3%) have a usable rusher count, 423 are missing and 5 are impossible (one is 45 rushers). Impossible counts are dropped, never clipped.
- League rate of five-plus rushers: 25.4%, 26.8%, 26.9% by season. League pressure rate: 29.3%, 31.1%, 29.7%.
- 1,710 offence team-games; 1,582 have a rated defence, 1,530 have a quarterback response.

### 1.3 How good the measures are [M]

| Check | Result |
|---|---|
| Split-half persistence of a defence's five-plus rush rate (first 8 games against the rest, 96 team-seasons) | **0.62** |
| Same for pressure rate | 0.33 |
| Team-season spread of the rush rate | SD 6.6 points; 14.5% to 50.5% |
| As-of rush rate against FTN as-of blitz rate | r = 0.82 |
| As-of pressure rate against FTN pressure rate | r = 0.59 |
| CLA-131 box twin against the real rush rate / FTN rate | r = 0.29 / 0.31 |
| Box-twin tercile equals real tercile | 42.0% (chance is 33%) |
| Box-twin "high blitz" is really high | 47.9% |
| Quarterback blitz split, one season to the next (49 pairs, 150+ and 60+ dropbacks) | **r = −0.23** |
| Spread of that split across qualified quarterback-seasons | SD 1.07 yards per dropback; sampling error alone is about 1.0 |

The first and last pairs of rows carry the brief. The defence's tendency is a real trait and I can now measure it well. The quarterback's response is not a trait I can measure: its whole observed spread is what chance produces from about 130 blitzed dropbacks a season.

### 1.4 Leg panels [M]

| Panel | Definition | Legs (rated defence) | Predicted | Hit |
|---|---|---:|---:|---:|
| QB passing-yards floor | CLA-312 definition, probability 90%+ | 984 (907) | 92.0% | 92.6% |
| WR/TE receiving floor, 90% | One per player-game: tightest yards rung at 90%+, else tightest receptions rung | 1,659 (1,561) | 92.7% | 92.8% |
| WR/TE receiving floor, 85% | Same at 85%+ | 2,989 (2,789) | 88.7% | 89.3% |
| RB rushing floor, 90% / 85% | Tightest rushing-yards rung at the threshold | 499 (474) / 899 (848) | 92.8% / 90.0% | 92.4% / 90.5% |
| RB receiving floor, 85% | Second baseline (`fl105`), tightest rung at 85%+ | 414 | 88.4% | 81.4% |
| Player NO ceiling | Loosest rung whose YES probability is 10% or less | 8,645 (8,008) | 93.7% | 93.5% |
| Game tails | CLA-105 classes at 90%+: NO-Over (`TC`), YES-Over (`TF`), favourite margin (`SF`), underdog cushion (`SD`) | 2,346 / 1,564 / 2,346 / 2,822 | | |

The RB receiving panel is badly calibrated on its own (81.4% against 88.4%, z −3.5). That is a baseline fault unrelated to blitzing, and a reason to keep those legs off tickets.

### 1.5 Timing guards

- Every defence window, league prior, within-week rank and quarterback history uses games before the one scored.
- Quarterback response is computed for the **expected** starter, the primary passer of the team's previous game.
- Response terciles are cut on 2023 only. Walk-forward corrections are fitted on earlier seasons and scored on 2024 and 2025.
- Standard errors cluster on season-week. The league table in §2.1 is descriptive and feeds no rule.
- Baselines are model probabilities, not market prices.

---

## 2. Results

### 2.1 What a blitz does to a play (league, 2023–2025, descriptive) [M]

| Per dropback | Five-plus rushers | Four or fewer |
|---|---:|---:|
| Dropbacks | 16,625 | 46,505 |
| Passing yards | 6.40 | 6.19 |
| Standard deviation of yards | 9.81 | 9.01 |
| Sack rate | 7.9% | 6.1% |
| Pressure rate | 38.9% | 26.8% |
| Completion rate | 61.2% | 66.2% |
| Air yards per attempt | 7.93 | 7.71 |
| Short throws (2 air yards or fewer) | 31.1% | 30.3% |
| Plays of 20+ passing yards | 8.9% | 7.6% |
| Time to throw (seconds) | 2.51 | 2.71 |

A blitz trades completions for sacks and big plays, and average passing yards barely change. A defence that blitzes 10 points more than average therefore moves expected passing yards by `0.10 × (6.40 − 6.19) × 38 dropbacks ≈ 0.8` yards a game, upward. There is no first-order reason for a passing floor to care, and the short-throw share shows no checkdown shift.

### 2.2 Floors by the defence's real blitz rate [M]

Gap is hit minus predicted, in points, with its clustered standard error.

| Panel | Blitz-heavy third | Middle third | Blitz-light third | Slope per 1 SD (t) |
|---|---|---|---|---:|
| All floors, 90%+ | 1,029 legs, 92.6%, +0.08 ± 0.94 | 892, 92.5%, +0.05 ± 0.89 | 990, 92.8%, +0.28 ± 0.79 | −0.31 (−0.60) |
| QB passing yards | 326, 93.2%, +1.32 ± 1.38 | 278, 91.4%, −0.59 ± 1.75 | 303, 93.7%, +1.74 ± 1.23 | −0.64 (−0.69) |
| WR/TE receiving, 90%+ | 528, 92.8%, 0.00 ± 1.13 | 474, 93.7%, +1.01 ± 1.04 | 537, 91.4%, −1.34 ± 1.23 | +0.60 (+0.81) |
| WR/TE receiving, 85%+ | 975, 89.1%, +0.52 ± 0.94 | 816, 88.6%, −0.28 ± 1.01 | 965, 89.7%, +1.07 ± 0.95 | +0.10 (+0.16) |
| RB rushing, 90%+ | 175, 90.9%, −2.01 ± 2.20 | 140, 90.7%, −1.96 ± 2.50 | 150, 96.0%, +3.15 ± 1.48 | **−2.45 (−2.74)** |
| RB rushing, 85%+ | 300, 89.3%, −0.79 ± 1.72 | 267, 91.0%, +1.21 ± 1.91 | 270, 91.5%, +1.55 ± 1.65 | −1.34 (−1.60) |

- Passing-game floors are flat. The same holds on the FTN measure (all floors slope −0.28, t −0.43) and at the extremes: against top-tenth blitz defences all floors hit 93.1% (347 legs) and QB floors 93.2% (103 legs).
- The one family that moves is RB rushing yards. §2.6 follows it up.

### 2.3 Quarterback response [M]

| Bucket (expected starter's blitz split) | All floors 90%+ | QB floors |
|---|---|---|
| Bad (bottom third) | 945 legs, 93.5%, +1.05 ± 0.84 | 297, 93.6% |
| Middle | 798, 94.7%, +2.27 ± 0.87 | 258, 95.7% |
| Good (top third) | 1,169, 90.8%, −1.79 ± 1.04 | 379, 89.7% |

| Candidate veto | Flagged | Kept | Difference (z) |
|---|---|---|---:|
| QB floor: blitz-heavy defence and bad split | 104 legs, **96.2%** | 799, 92.4% | +3.81 ± 2.10 (+1.81) |
| All floors: same flag | 346, 94.8% | 2,456, 92.5% | +2.30 ± 1.43 (+1.61) |
| QB floor: blitz-heavy and sack-heavy defence | 122, 91.8% | 785, 93.0% | −1.03 ± 2.82 (−0.37) |

- The buckets are not monotone and the extremes point the wrong way: quarterbacks with a "good" split have the worst floors.
- The headline flag marks legs that hit more often than the rest. CLA-221 saw the same direction on the box twin (94.3% against 93.8%).
- The combined matchup term (defence rate above league × quarterback split × 38 dropbacks) spans −1.6 to +1.7 yards a game between its 5th and 95th percentiles. Its slope on floors is −0.84 points per SD (t −1.39), the wrong sign.

### 2.4 Pressure rate [M]

| Panel | High-pressure third | Rest | Difference (z) |
|---|---|---|---:|
| QB + WR/TE floors 90%+ (rule S2) | 825 legs, 91.0% against 92.4% predicted | 1,621, 93.5% against 92.5% | −2.41 ± 1.23 (−1.95) |
| WR/TE floors 90%+, FTN pressure | 275, 90.5% | 578, 94.1% | −3.49 ± 2.17 (−1.61) |
| WR/TE floors 85%+ | 946, 89.0% | 1,810, 89.3% | −0.25 ± 1.19 (−0.21) |

- The direction matches the leads in CLA-131 (reception floors) and CLA-221 (QB floors). These are the same seasons measured three ways, not three samples.
- It is unstable by season: flagged legs ran −2.9, **+2.0**, −3.3 points against prediction in 2023, 2024, 2025.
- Used as a walk-forward correction it makes Brier worse (§2.5), and it vanishes at the 85% threshold.
- Pressure rate is also a weak trait (persistence 0.33).

### 2.5 Walk-forward Brier (corrections fitted on earlier seasons; test 2024–2025) [M]

ΔBrier is bucket correction minus pooled correction; negative is better.

| Panel | Buckets | Legs | No correction | Pooled | Bucket | ΔBrier ± SE | t |
|---|---|---:|---:|---:|---:|---:|---:|
| All floors 90%+ | Blitz | 2,119 | 0.06761 | 0.06766 | 0.06775 | +0.000092 ± 0.000039 | +2.36 |
| | Pressure | 2,119 | 0.06761 | 0.06766 | 0.06830 | +0.000644 ± 0.000281 | +2.29 |
| | QB response | 2,084 | 0.06619 | 0.06623 | 0.06595 | −0.000279 ± 0.000281 | −0.99 |
| QB floors | Blitz | 648 | 0.05798 | 0.05849 | 0.05848 | −0.000014 ± 0.000186 | −0.08 |
| | Blitz × response | 648 | 0.05798 | 0.05855 | 0.05829 | −0.000261 ± 0.000153 | −1.71 |
| WR/TE floors 90%+ | Blitz | 1,090 | 0.07267 | 0.07287 | 0.07284 | −0.000031 ± 0.000115 | −0.27 |
| | Pressure | 1,090 | 0.07267 | 0.07287 | 0.07344 | +0.000570 ± 0.000294 | +1.94 |
| RB rushing floors 90%+ | Blitz | 169 | 0.06516 | 0.06515 | 0.06452 | −0.000631 ± 0.000176 | **−3.58** |
| All floors 85%+ | Blitz | 2,601 | 0.09533 | 0.09535 | 0.09539 | +0.000033 ± 0.000076 | +0.44 |
| | Pressure | 2,601 | 0.09533 | 0.09535 | 0.09593 | +0.000578 ± 0.000220 | +2.63 |
| Player NO ceilings | Blitz | 5,608 | 0.06240 | 0.06239 | 0.06242 | +0.000027 ± 0.000030 | +0.91 |

- On passing-game floors every blitz or pressure correction is flat or worse than leaving the probability alone.
- The QB "blitz × response" row improves Brier only by raising the flagged legs, the opposite of the veto the topic suggests.
- The RB rushing row is one test season (2025), 169 legs in 20 weeks.

### 2.6 The RB rushing lead (follow-up) [M]

| Check | Result |
|---|---|
| Slope on 90%+ floors | −0.366 per SD, t −2.74 (474 legs, 62 weeks) |
| Adding closing spread and total | t −2.75 |
| Adding the model's opponent rushing-allowed term too | t −2.00 (425 legs) |
| By season | 2024 t −1.14; 2025 t −2.36; 2023 too few legs to fit |
| Second baseline (`fl105`, 849 legs) | t −1.77; heavy-minus-light gap −3.2, −1.5, −2.0 points by season |
| Mid-ladder rungs, probability 50–85% | t −2.47; heavy third −2.5 points, light third +2.2 |
| Upper rungs, probability 15–50% | t −2.13; light third +2.7 points |
| Rushing yards ÷ model mean | 0.954 against top-tenth blitz defences, 1.066 against bottom-tenth; under half the mean 26.8% against 19.9% of games |
| FTN blitz definition, 90%+ floors | t +0.08 (274 legs); at 85%+ t −1.24 |

The flags as coded:

| Flag | Legs | Predicted | Hit | Gap ± SE | By season (hit) |
|---|---:|---:|---:|---:|---|
| S1: RB rushing floor 90%+, defence rank ≥ 0.90 or as-of rate ≥ 33% | 59 | 92.8% | **84.7%** | −8.1 ± 4.5 | 75.0%, 86.2%, 86.4% |
| All other RB rushing floors 90%+ | 415 | 92.8% | 93.7% | +0.9 ± 1.1 | |
| S1B: same floor, as-of rate ≤ 21% | 60 | 92.8% | 98.3% | +5.6 | 100%, 97.1%, 100% |
| S1 at the 85% threshold | 89 | 90.3% | 85.4% | −4.9 ± 3.7 | 90.5%, 82.9%, 84.8% |

My reading. The sign is consistent across seasons, baselines and rungs, which is more than any other cell in three briefs on this stat. But the largest slope is t −2.74, the two measures of "blitz" disagree at the 90% threshold, the flagged sample is 59 legs, and about 116 tests were run (§2.9). It is a lead. A plausible mechanism (untested): defences that send extra rushers also play heavier fronts on early downs; the control for opponent rushing allowed absorbs about a quarter of the effect.

### 2.7 Ceilings, tails and spreads [M]

| Leg class | Blitz-heavy | Middle | Blitz-light | Slope t |
|---|---|---|---|---:|
| Player NO ceilings (predicted 93.7%) | 2,734 legs, 93.5% | 2,500, 93.6% | 2,678, 93.1% | +0.55 |
| NO-Over tail total (95.1%), by the two defences' mean rank | 792, 96.5% | 747, 93.7% | 807, 93.7% | +0.94 |
| YES-Over tail (93.5%) | 528, 95.8% | 498, 96.2% | 538, 95.0% | +0.17 |
| Favourite margin ceiling (96.1%) | 792, 97.0% | 747, 97.0% | 807, 95.7% | +1.00 |
| Underdog cushion (96.6%) | 958, 97.3% | 896, 97.0% | 968, 97.9% | −0.96 |

- Blitzing raises the share of 20-yard plays on a single snap (8.9% against 7.6%), but breakout rates at the leg level are identical across buckets. A blitz-heavy opponent is no reason to buy or avoid a right-tail leg.
- One ceiling cell reads −2.1 points (WR/TE NO ceilings against blitz-light defences on the FTN measure, z −3.0). The same cell on the rusher-count measure is −0.7 (z −1.3). It does not replicate across measures.
- The spread of a quarterback's yards around his recent average is the same in every bucket (SD of the ratio 0.30, 0.33, 0.31).

### 2.8 Dependence inside one quarterback's cluster [M]

Cluster = the QB floor (90%+) and his WR/TE floors (85%+). The measure is the average product of standardised residuals over pairs; zero means legs miss together no more than chance.

| Opponent | Team-games | Pairs | Pair correlation ± SE | 3+ leg clusters: all hit | Product of probabilities | Two or more misses |
|---|---:|---:|---:|---:|---:|---:|
| All | 1,294 | 3,713 | +0.098 ± 0.021 | 72.8% (775) | 69.1% | 4.4% |
| Blitz-heavy | 427 | 1,267 | +0.115 ± 0.042 | 73.5% (260) | 68.7% | 4.7% |
| Middle | 361 | 961 | +0.077 ± 0.040 | 70.1% (201) | 69.9% | 4.4% |
| Blitz-light | 406 | 1,225 | +0.091 ± 0.044 | 75.2% (258) | 68.8% | 3.9% |

- Legs behind one quarterback are positively tied, as CLA-312 found.
- The tie is the same against blitz-heavy and blitz-light defences (difference +0.024, z 0.4). Blitz context gives no reason to tighten or loosen a cluster cap.
- Positive dependence raises a stack's all-hit rate above the product. The reason to cap is concentration across a ladder.

### 2.9 Test count [M]

The main pass logged 96 tests (`tests_ledger.json`): 8 at |t| ≥ 1.96 where chance gives about 5, and 1 at |t| ≥ 3. The follow-ups on the two leads add about 20 looks. For roughly 116 tests the 5% family bar is |z| ≈ 3.5. Only the single-season RB walk-forward row (−3.58, 169 legs) touches it, and its own slope test does not (−2.74). Nothing here meets the standing promotion bar of a forward t of 3.0.

---

## 3. What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors (`*PROT` YES) | QB and WR/TE floors are flat across real blitz buckets. No change. `*PROT` stays mandatory. |
| Right-tail breakouts | Flat. Blitz context is not a breakout signal. |
| Independent tail-total and spread boosters | Flat by the two defences' blitz mix. Choose boosters with the existing filters. |
| Dabble 16-leg accuracy | The builder takes no NFL legs (`build_dabble16_v2.py:65`, `DABBLE_SPORTS = ('nba', 'nhl')`). Rules are specified for when NFL returns. |
| Combo multiplier efficiency | No leg's probability changes, so no multiplier changes. The cluster caps are the only part that moves ticket construction. |
| Pre-bet audit and post-mortem | The useful output: a starter check, cluster counts in dollars, and blitz fields logged on every NFL leg for the forward test. |

---

## 4. The rules

All are proposals [P] until Blaine approves them. Rule IDs match `cla316_rules.py`.

### 4.1 Inclusion thresholds

| ID | Rule | Basis |
|---|---|---|
| I-1 | A leg enters only if its probability meets Blaine's requested floor (85% or 90%). The probability is the price-anchored one the builder already uses; earlier briefs differ on whether that should be the Kalshi mid or the lower of model and mid, and this brief does not reopen it. Blitz context never lifts a leg over the floor. | §2.2, §2.5 |
| I-2 | Blitz rate, pressure rate and quarterback response carry weight 0: `leg_adjust_pp = 0`. | §2.2–2.5 |
| I-3 | No checkdown credit: an RB receiving leg gets nothing for facing a blitz-heavy defence. Those legs also fail their own baseline (81.4% against 88.4%). | §1.4, §2.1 |
| I-4 | Blitz fields count as known only with 4+ prior defence games and 95%+ of dropbacks charted in the window (`OK_CHARTED`). Otherwise they are null, never zero. | §1.2 |
| I-5 | Tie-break only: between two candidates whose probabilities round to the same whole point, prefer the one without S1 or S2. A probability edge of a point or more always wins. | §2.4, §2.6 |

### 4.2 Vetoes

| ID | Rule | Basis |
|---|---|---|
| V-1 | A YES player prop that is not a `*PROT` market is rejected. Protected Picks stays on for every ticket. | Standing order |
| V-2 | Core six sports only; no NCAAB leg on a live ticket. | Standing order |
| V-3 | A leg quoted or bought after kickoff is outside these rules. Pre-game features do not describe it. | CLA-221 §6.4 [C] |
| V-4 | Starter check: if the listed quarterback differs from the one the leg's probability was built on, every passing and rushing leg behind that offence is held for re-pricing. | Yardstick: non-QB floors hit 90.2% after a starter change and 93.0% otherwise (−2.7 ± 2.0) [M]; CLA-312 [C] |
| V-5 | **No blitz veto.** `HI_BLITZ_BAD_RESPONSE` must not remove a leg: the legs it marks hit 96.2%. | §2.3 |

### 4.3 Shadow flags (logged; they change nothing)

| ID | Fires when | Use |
|---|---|---|
| S1 | RB rushing floor, defence rush rank ≥ 0.90 or as-of rate ≥ 33% | Tie-break against the leg (I-5); forward test §8 |
| S1B | RB rushing floor, defence as-of rate ≤ 21% | Tie-break for the leg |
| S2 | QB or WR/TE floor, defence pressure rank ≥ 0.667 | Tie-break against the leg; weak and unstable by season |

### 4.4 Exposure caps

| ID | Cap | Basis |
|---|---|---|
| C-1 | At most 3 YES passing legs (QB and receivers) behind one quarterback on a ticket. | CLA-312 [C]; §2.8 |
| C-2 | One leg per player per ticket. No floor plus ceiling on the same player. | CLA-312 [C] |
| C-3 | One offence's player legs on at most half the tickets of a ladder wave. On a five-ticket wave at $2.50 a ticket that is 2 tickets, $5.00 exposed to one quarterback's day. | Concentration: one game held 96 of 223 placed December prop legs [C: CLA-221 §6.4] |
| C-4 | Dabble: exactly 16 legs, at most 2 behind one quarterback. A removed leg is replaced from the backups (`N_BACKUPS = 6`, line 80) so the slip is never short. | Standing order; `build_dabble16_v2.py:79–80` |
| C-5 | Caps are the same against every blitz bucket. | §2.8 (z 0.4) |

The caps are risk controls. They rest on concentration, not on a t-statistic, and need Blaine's decision.

### 4.5 Independence requirements

| ID | Requirement | Basis |
|---|---|---|
| N-1 | Legs behind one offence in one game are one cluster and are never counted as independent (pair correlation +0.098 ± 0.021). | §2.8 |
| N-2 | Two offences in different games that both face blitz-heavy defences are independent. A shared "blitz theme" needs no cap. | Construction; cross-game correlation +0.003 [C: CLA-312] |
| N-3 | A NO-Over tail-total booster does not share a game with passing floors. Blitz mix is not a booster filter. | CLA-312 [C]; §2.7 |
| N-4 | In any evaluation of S1 or S2, flagged legs are counted by team-game cluster, not by leg. | CLA-221 trap [C] |

### 4.6 Replacement when a rule binds

1. Switch to a different player in a different cluster.
2. If none qualifies, a different player in the same cluster, provided C-1 still holds.
3. **Never a tighter rung on the same player.** If a safer ceiling rung is at its cap, the builder moves to another player; `pick_replacement` cannot return the blocked player.
4. If nothing qualifies, the ticket goes out one leg shorter, or is not placed. A Dabble slip is filled from backups to exactly 16.

### 4.7 Multiplier efficiency

- These rules change no price. A ladder's multipliers come from the same leg set as before.
- If S1 is real, using it as a tie-break is free accuracy: an eight-leg ticket of 93% legs hits 56.0%; with one leg truly at 84.7% it hits 51.0%. Swapping that leg for an equal-priced unflagged one recovers the 5 points at no cost in multiplier. If S1 is noise, the swap costs nothing.
- C-1 and C-3 reduce same-game legs. Earlier work found that same-game legs cost price, not accuracy [C: CLA-268, via project notes; not re-read today], so the caps should if anything improve the price a ticket fills at. I did not measure that here.

---

## 5. Worked examples

### Example 1: a top-tenth blitz defence (real game, 2025 week 12, Tampa Bay at Los Angeles Rams) [M]

Before kickoff the Rams faced a defence with an as-of five-plus rush rate of 32.4% (league 26.3%; rank 0.93) and a pressure rank of 0.85. The expected starter, Stafford, had a "good" split (+0.30).

| Leg (panel rung) | Probability | Rule output | Result |
|---|---:|---|---|
| QB passing yards 125+ | 94.1% | S2 logged | Hit (273) |
| RB rushing yards 25+ | 92.4% | S1 logged | Hit (46) |
| WR receiving yards 15+ | 93.9% | S2 logged | Hit (62) |
| WR receiving yards 25+ | 91.0% | S2 logged | Hit (97) |

No veto fires. The ticket holds 3 YES passing legs behind one quarterback, which is exactly at C-1; a fourth receiver would be refused and replaced from another game. All four legs hit. A blitz veto would have thrown away a clean cluster.

### Example 2: a blitz-light defence (2025 week 12, Philadelphia at Dallas) [M]

Dallas faced a defence at 22.1% (rank 0.07), pressure rank 0.74. Panel legs: QB 150+ (90.7%), RB 25+ rushing (93.5%), three WR/TE floors (91.7%, 91.1%, 90.7%). All five hit. Under C-1 the ticket may carry the QB floor and two receivers; the third receiver goes to a different ticket or is swapped for another game's leg. S2 is logged on the passing legs; no S1B, because 22.1% is above the 21% line.

### Example 3: a ladder wave in dollars (illustrative probabilities, not quotes)

Five tickets (50x, 100x, 250x, 500x, 1000x) at $2.50 each, $12.50 in total. The builder proposes the same quarterback's cluster on four of them.

- `evaluate_ladder` reports share 0.80, $10.00 exposed, `binds = true`.
- C-3 allows 2 of 5 tickets ($5.00). On the other two tickets the cluster's legs are replaced with players from other games (rule 4.6), not with tighter rungs on the same players.
- If one of the replacements is an RB rushing floor at 93% carrying S1 and another candidate at 93% does not, I-5 picks the unflagged one. If the flagged leg were at 95%, it would win.

### Example 4: Dabble 16-leg slip (illustrative; dormant today)

If NFL props return to the Dabble builder: 16 legs, of which at most 2 sit behind any one quarterback. Suppose the starter check (V-4) holds three legs an hour before kickoff. The builder drops them and promotes three backups, keeping 16. If fewer than three backups qualify, the slip is not finalised; it is never sent with 15 or 17 legs.

### Example 5: post-mortem of December 21 (New England at Kansas City) [C]

CLA-221 found that all 96 legs carrying the box-twin flag "blitz-heavy and bad response" came from this one game, that 42 were bought after kickoff, and that the 54 pre-game ones hit 85.2% against an ask near 86%. Under these rules: V-3 excludes the 42 in-game legs from any pre-game analysis; V-5 says the flag is not a reason; C-1 and C-3 are the rules that would have bound, because 53 legs sat behind one quarterback. The lesson of that day is concentration, not blitzing.

---

## 6. Implementation

### 6.1 Feature definitions (exact, as coded in `cla316_build_features.py`)

```
dropback        qb_dropback == 1, not a two-point try
rushers ok      1 <= number_of_pass_rushers <= 8      (0 or null = missing; above 8 = invalid, dropped)
blitz           rushers >= 5 on an ok dropback
t               season * 100 + week

mu(t)           league blitz rate over all ok dropbacks in weeks before t; 0.27 until 2,000 exist
window          the defence's last 8 games before t, at most one season back; needs 4 or more
def_rush5_rate  (blitzes + 150 * mu) / (ok dropbacks + 150)
def_pressure    (pressures + 150 * mu_p) / (ok dropbacks + 150)
def_rush5_rank  within the week, among rated defences playing: (count strictly lower) / (n - 1); needs n >= 8
coverage        ok dropbacks / all dropbacks in the window; OK_CHARTED needs >= 0.95

expected QB     primary passer (most dropbacks) of the team's previous game
qb history      his ok dropbacks in his last 24 games before t; needs 20+ blitzed and 20+ other
qb_resp         nb / (nb + 60) * (pass yards per blitzed dropback - pass yards per other dropback)
shift_ypg       (def_rush5_rate - mu) * qb_resp * 38
```

Thresholds: blitz thirds at rank 0.333 and 0.667; S1 at rank ≥ 0.90 or rate ≥ 0.33; S1B at rate ≤ 0.21; S2 at pressure rank ≥ 0.667. The 33% and 21% lines and the top-tenth cut were written into the stage-2 program for every panel before any result was seen, and were not tuned afterwards. The choice to attach them to RB rushing floors was made after seeing the stage-2 tables, so the S1 and S1B rows in §2.6 are in-sample for that choice. That is why S1 is pre-registered in §8.3 and not proposed as a veto.

### 6.2 Prototype (all executed in this session)

| File | Role |
|---|---|
| `cla316_build_features.py` | Stage 1: play-level load, as-of defence and quarterback features, FTN join, quality checks → `tg_features.csv`, `qa.json`, `league_mechanism.json` |
| `cla316_leg_tests.py` | Stage 2: leg panels, bucket tables, slopes, walk-forward, candidate rules, dependence, tails → `results.json`, `tests_ledger.json`, `legs_scored.csv` |
| `cla316_followups.py` | Stage 3: RB lead checks, RB receiving floors, examples, sample shadow rows → `followups.json` |
| `cla316_rules.py` | Rule engine: `blitz_context`, `evaluate_leg`, `evaluate_ticket`, `evaluate_ladder`, `pick_replacement`, `dabble_check`, `shadow_row` |
| `test_cla316_rules.py` | 18 unit tests, all passing |

Core of the rule engine:

```python
def evaluate_leg(leg, ctx, prob_floor=0.90):
    f = []
    if fam in PLAYER_FAMILIES and side == "yes" and "PROT" not in ticker:   f.append(V-1)
    if leg["p"] < prob_floor:                                               f.append(I-1)   # blitz never lifts it
    if leg.get("placed_after_kickoff"):                                     f.append(V-3)
    if listed_qb != priced_qb:                                              f.append(V-4)
    if ctx["status"] != "OK_CHARTED":      return f + [INFO]                # caps still apply
    if fam == "RB_RUSH_FLOOR" and ctx["hi_blitz_extreme"]:                  f.append(S1, level="SHADOW")
    if fam in PASS_FAMILIES and ctx["prs_rank"] >= 0.667:                   f.append(S2, level="SHADOW")
    return f                                                                # no blitz finding is a veto

def pick_replacement(blocked, candidates, used_players=(), full_clusters=()):
    ok = [c for c in candidates if c.player != blocked.player               # never the same player
          and c.player not in used_players and cluster(c) not in full_clusters]
    return best by (probability rounded to a point, fewer shadow flags, probability)
```

`PROMOTED = False` is a module constant. Every row written by `shadow_row` has `action = "NONE"`, `leg_adjust_pp = 0.0`, `max_stake_change_usd = 0.0`, and a unit test asserts it.

Unit tests cover: charting status and thin windows; bucket edges; blitz never vetoes; each shadow flag; `*PROT` required on YES player props only; the probability floor is not lifted by a favourable blitz bucket; starter and in-game checks; sport list; the cluster cap at 3 and 4 legs; player cap; NO-Over separation; ladder share and dollars; replacement switches players and never tightens; the tie-break does not displace a clearly better leg; Dabble at 15 and 16 legs and its cluster cap; shadow rows inert.

---

## 7. Shadow-output schema (`cla316.nfl05.rules.v1`)

One JSON object per leg considered.

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set` | string | `cla316.nfl05.rules.v1`, `nfl05_blitz_rules` |
| `generated_at_utc` | string | Build time; must be before kickoff for a pre-bet row |
| `sport`, `game`, `team`, `player`, `ticker`, `side` | string | Leg identity; `team` is the offence |
| `family` | string | `QB_PASS_FLOOR`, `RECV_FLOOR`, `RB_RUSH_FLOOR`, `PLAYER_NO_CEILING`, `GAME_TAIL_NO_OVER`, other |
| `p_leg` | float | Leg probability used for the floor check |
| `charting_status` | string | `OK_CHARTED`, `THIN_CHARTING`, `NO_CHARTING` |
| `def_rush5_rate`, `def_rush5_rank`, `def_pressure_rank` | float or null | §6.1 |
| `blitz_bucket`, `pressure_bucket` | string or null | `lo`, `mid`, `hi` |
| `shadow_flags` | list | S1, S1B, S2 |
| `proposed_vetoes` | list | V and I rule IDs that would bind |
| `cluster` | string | `game|team` |
| `promoted` | bool | Always `false` |
| `action` | string | Always `NONE` |
| `leg_adjust_pp`, `max_stake_change_usd` | float | Always 0 (points; dollars) |

Sample from `shadow_cla316_sample_2025w17_18.jsonl` (98 rows from the last two regular-season weeks of 2025; 98 `OK_CHARTED`, S2 on 21, S1 on 2, S1B on 1). The sample file carries one extra research field, `research_only_outcome`, which a live row must not have.

```json
{"schema_version": "cla316.nfl05.rules.v1", "feature_set": "nfl05_blitz_rules",
 "generated_at_utc": "2026-12-27T23:20:00Z", "sport": "NFL", "game": "2025_17_TB_MIA", "team": "MIA",
 "player": "00-0039040", "ticker": "RESEARCH-PROT-RY-25", "side": "yes", "family": "RB_RUSH_FLOOR",
 "p_leg": 0.9365, "charting_status": "OK_CHARTED", "def_rush5_rate": 0.3104, "def_rush5_rank": 0.9032,
 "def_pressure_rank": 0.9677, "blitz_bucket": "hi", "pressure_bucket": "hi",
 "shadow_flags": ["S1_RUSH_FLOOR_VS_HI_BLITZ"], "proposed_vetoes": [], "cluster": "2025_17_TB_MIA|MIA",
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
 "research_only_outcome": 1}
```

This is a real row from the file with floats shortened. The ticker is a research placeholder, since the panel legs are model rungs and not Kalshi markets. This flagged leg hit, a reminder that the flag marks an 85% leg, not a losing one.

---

## 8. Pre-bet audit, post-mortem and promotion

### 8.1 Pre-bet audit checklist (NFL legs)

1. `*PROT` on every YES player prop; Protected Picks on (V-1).
2. Leg probability at or above the requested floor, using the builder's price-anchored probability (I-1).
3. Quote time before kickoff (V-3).
4. Listed starter equals the priced starter (V-4).
5. Cluster count per ticket ≤ 3 passing legs; one leg per player (C-1, C-2).
6. Cluster share across the wave ≤ half, with dollars exposed printed per cluster (C-3).
7. No NO-Over total in a game that holds passing floors (N-3).
8. Blitz fields and shadow flags written to the receipt as context. A missing feed is not a finding.

### 8.2 Post-mortem fields

For every settled NFL leg: `cluster`, `blitz_bucket`, `pressure_bucket`, `shadow_flags`, `charting_status`, pre-game or in-game, and the mid at placement. Report misses by cluster first, then by flag. A flag that fires on one game is one observation.

### 8.3 Promotion criteria [P]

| Item | Bar | Today |
|---|---|---|
| S1 (RB rushing floor against a top-tenth blitz defence) | Pre-registered here as one test. At least 150 flagged pre-game legs in 40+ team-game clusters; hit rate at least 5 points below the mean Kalshi mid; cluster-robust t ≤ −3.0; negative in both halves; Brier(mid + rule) below Brier(mid); then paper-tested on single contracts | 59 legs against a model baseline, t −1.8 on the flag, −2.7 on the slope |
| S2 (pressure) | Same bar | Fails walk-forward; sign flipped in 2024 |
| Blitz or QB-response veto on passing floors | Not eligible. Reopen only if a new season shows the flagged bucket 3+ points below its mid at t ≤ −3.0 | Wrong direction |
| Caps C-1 to C-4, starter check V-4 | Blaine's decision as risk controls; dry-run receipts for one slate first | Proposed |
| Data | 2026 pass-rusher counts or FTN readable in the repo, 99%+ of dropbacks joined | None for 2026 |

Sample-size arithmetic for S1: confirming an 8-point gap at t 3.0 needs a standard error of 2.7 points, about 180 flagged legs before allowing for clustering. The panel produces about 20 a season, and Kalshi offers fewer RB rushing floors than the panel does. The sealed December 28 to February 25 holdout will hold perhaps 10 to 15. S1 cannot be promoted on forward data before the 2027 season; until then it is a tie-break at most.

Kill rules: S1 is dropped if its first 60 forward flagged legs hit at or above their mean mid. Any cap is relaxed only on Blaine's instruction.

---

## 9. Verified, not verified, limitations

**Verified in this run (Python, programs in `CLA-316_scripts/`)**

- Every table marked [M]; 18 of 18 unit tests pass.
- `build_dabble16_v2.py:65, 79, 80` (sports list, 16 legs, 6 backups) as of 3:16 PM PT.
- CLA-221's open ticket T1: its Python port had never been executed. I ran `python3 -B -m unittest test_nfl05_blitz_qb_response` in `CLA-221_scripts/` (read-only; the tests write only to a system temporary folder) and all 28 tests pass, including the 32-row parity test against the `jq` output.
- FTN builder timing at `build_nfl_tactical.py:188–196` (shift by one game, six-game window, prior 0.27).

**Carried from earlier reports, not re-derived:** the December ledger facts (CLA-221 §6.4), cross-game independence and the NO-Over separation (CLA-312), the mid-anchor rule and same-game pricing (earlier briefs via project notes).

**Not verified, and limits**

- **No market prices.** Baselines are model probabilities. Earlier briefs found the Kalshi mid beats the model on 90%+ legs [C, via project notes], so S1 must beat the mid before it means anything. A market that already prices run defence may already price this.
- **No 2026 data.** Charting on disk ends with the 2025 season. Today's NFL legs would all read `NO_CHARTING`.
- FTN play-level rows were not read; only the repo's as-of aggregates, which cover 908 of 1,710 team-games.
- "Blitz" as five-plus rushers is not the same as FTN's blitzer count, although the two as-of rates correlate 0.82. The S1 lead appears on the rusher count and only weakly on FTN.
- The RB rushing walk-forward row has one test season.
- The starter-change yardstick uses the actual starter, a stand-in for the listed one.
- RB players were identified as those with a rushing row in the CLA-081 panel; that panel has no RB receiving legs, so those came from the second baseline.
- Several rungs per game sit in the tail panels; week clustering handles it, but the leg counts overstate the number of games.
- The live Kalshi combo builder's leg loader was not traced. The rule engine is standalone.

---

## 10. Tickets

| # | Owner | Ticket | Done when |
|---|---|---|---|
| T1 | Data engineering | Add 2026 participation (pass-rusher counts) or FTN charting to the repo, weekly | `cla316_build_features.py` runs with 2026 in `SEASONS` and writes `OK_CHARTED` rows for the coming week |
| T2 | Post-mortem owner | Attach the §8.2 fields to settled NFL legs | Fields present on the next NFL slate's autopsy rows |
| T3 | Bet Placer (after Blaine's yes) | Dry-run `evaluate_ticket` and `evaluate_ladder` on one NFL wave; print clusters and dollars exposed | A receipt showing which caps would bind, with the ticket unchanged |
| T4 | Chief Quant | Score S1 once on the sealed holdout when Blaine opens it; log it as one test | A dated cluster-level table of flagged RB rushing floors against their mid |
| T5 | Chief Quant | Close NFL-05's quarterback-response half in the catalog | Catalog note: split does not persist (−0.23) |

No ticket changes a stake, a gate or a production file.

---

## 11. Files and reproduction

All in `research/claude_architect/reports/CLA-316_scripts/`. Run in order with `python3 -B <file>`; stage 1 takes about a minute.

- Programs: `cla316_build_features.py`, `cla316_leg_tests.py`, `cla316_followups.py`, `cla316_rules.py`, `test_cla316_rules.py`
- Outputs: `tg_features.csv` (1,710 offence team-games with as-of features), `legs_scored.csv`, `qa.json`, `league_mechanism.json`, `results.json`, `tests_ledger.json`, `followups.json`, `shadow_cla316_sample_2025w17_18.jsonl`

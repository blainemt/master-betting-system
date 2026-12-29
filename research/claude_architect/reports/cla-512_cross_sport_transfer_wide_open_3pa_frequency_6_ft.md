# CLA-512: Cross-sport transfer of wide-open 3PA frequency (6+ ft)

**Brief:** CLA-512, research only. Written by Claude Architect Worker 2 between 00:14 and about 00:40 PT on 2026-12-28.
**Catalog row:** NBA-04 in `research/discovery/niche_micro_stats_catalog.md:58`, "Wide-open 3PA frequency (6+ ft)". The catalog targets are the 90%+ Protected YES floor, the Blow-Up Veto and Dabble 16-leg prop edge.
**Runner:** every number comes from inline `jq`. `python3` needed approval, so no Python ran and no Python prototype ships with this brief.
**Inputs:** no SQLite database, `-wal`/`-shm` file, parquet file or the `:8787` app was opened. No result for a game dated 2026-12-27 or later was read.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only.
**Programs and extracts:** `research/claude_architect/reports/CLA-512_scripts/` (README plus appendix §A).

This brief is the fifth on NBA-04. It follows CLA-141 (validation), CLA-231 (prototype), CLA-326 (leg rules) and CLA-420 (post-mortem). It is the first to ask whether the idea works outside basketball.

---

## 1. Executive summary

1. **The idea splits into two parts, and they behave differently in every sport.** "Wide-open 3PA frequency" mixes:
   - **(a) the opportunity quality a defence concedes**, measured as open or uncontested attempts allowed;
   - **(b) the player's share of those opportunities.**

   The analogs are:
   - NCAAB: 3PA rate allowed.
   - NHL: the unblocked share of attempts against, i.e. one minus the defence's block rate (the "contest" rate).
   - NFL: catch rate allowed on targets.
   - NCAAF: completion rate allowed on targeted passes.
   - MLB: the pitcher's hittable-pitch rate (design only).
2. **Openness-as-volume persists; openness-as-accuracy is noise.** Persistence of the defence trait, measured as split-half r across teams:
   - NHL block rate: 0.55
   - NFL catch rate allowed: 0.28
   - NCAAF completion rate allowed: 0.22
   - NCAAB 3P% allowed: game-level r with the realised opponent 3P% is only 0.04 and 0.02
   - NCAAB 3PA rate allowed: game-level r 0.28 with the realised opponent 3PA rate

   This is the same pattern as NBA (CLA-141): opponent 3PA volume allowed is real, and the "open" part adds nothing.
3. **Against our own models, two analogs show a real gradient.**
   - **NHL:** the production v3 SOG pmf under-predicts players facing low-block defences. 2+ SOG calibration runs +3.6 ± 0.7 / +1.9 ± 0.6 / +0.3 ± 0.8 pp from low to high block tercile (12,615 player-games). The gradient survives a shots-allowed control and keeps its sign in all three shots-allowed terciles.
   - **NFL:** the CLA-081 walk-forward receptions model under-predicts against high catch-rate-allowed defences. 85%+ "2+ receptions" floors run −1.7 ± 0.9 pp against tight defences and +1.6 ± 0.9 pp against soft ones (3,677 rows, 2022–2026).
4. **Neither gradient survives where it matters: out of sample against the production model, or against price.**
   - **NHL walk-forward:** a logit offset fitted on Oct 21–Nov 19 and scored on Nov 20–Dec 21 changes test Brier by −0.00004 ± 0.00019 (2+), −0.00012 ± 0.00013 (3+) and −0.00028 ± 0.00032 (prop-eligible 2+), all against an intercept-only recalibration. On 90%+ 1+ SOG floors the fitted sign is wrong (+0.06 logit per pp).
   - **NFL against the ask:** on 350 real Kalshi receiving legs the over-side slope has the wrong sign (−1.16 ± 0.75). The Oct 4–Dec 25 YES 85c+ legs also have the wrong sign (n 50).
   - These results match CLA-150 (NHL block index, about 0.0002 Brier, null at 90%+) and CLA-408 (catch proxies null on real NFL legs).
5. **The NHL "team scores 2+ against low-block defences" lead belongs to shots allowed.** CLA-334 flagged it as unpriced, and it replicates: 88.2 ± 2.1% vs 79.2 ± 2.3% across terciles (862 team-games), stable in November and December. Inside shots-allowed terciles, the low-block minus high-block gap is −5.1, −0.1 and +3.5 pp. Block rate carries nothing once shots allowed is known. Any future team-total test should use opponent shots allowed, not block rate.
6. **Totals variance is the one transfer the NBA chain never tested.** Games with more three-point volume should land farther from the close.
   - NBA (266 games): null. r(|total residual|, as-of 3PA intensity) = −0.06.
   - NCAAB (1,232 games): a weak lean in the expected direction. The low-intensity tercile has total-residual SD 15.5 against 17.0 and 17.0. It lands 15+ points from the close 32.4% of the time against about 36.9% for the rest (z ≈ −1.6). The pattern is monotone in December but not in November.
   - NCAAB is excluded from live tickets, so this is a research-only variance flag for the booster model.
7. **Decision: no leg-probability change, no veto, no booster rule in any sport.** Four forward tests are pre-registered in §9, and the multiple-testing ledger is in §10.
   - The shadow schema `cla512.openlook.v1` (§7) records the six analogs per leg, at zero weight.
   - Nothing goes into live tickets, Dabble slips or live code without Blaine's yes and a forward t ≥ 3.0.

---

## 2. What the NBA chain already established (not re-run)

| Brief | Finding (their reading) |
|---|---|
| CLA-141 | No closest-defender data exists anywhere on disk, so NBA-04 *as defined* (tracking `CloseDefDistRange = 6+ Feet`) is untestable here. The set-jumper twin shifts threes ceilings by about ±1.2 pp and coin-flip rungs by ±3.5 pp in box scores. On real Kalshi legs the mid already holds it: 0 of 100 feature cells beat the mid at 2 SE, and there is no effect at 90%+ YES floors. |
| CLA-231 | Set-jumper rate per 36 correlates 0.80 with plain 3PA per 36 (CLA-326 re-measure). The box ladder is calibrated but loses to the mid on 812 tight-quote YES legs (Brier 0.1491 vs 0.1444). Forward test F1 (volume, not openness) is registered. |
| CLA-326 | Rung-1 threes YES floors sit at their ask (82.5% vs 82.4%, 817 legs). Protected rung-1: 89.0% vs 88.2% (109 legs). Different players' threes floors are independent (pair r −0.02). |
| CLA-420 | Threes legs alone killed 4 of 144 tickets. Openness vetoes rescue 0 tickets. |
| CLA-500 | Conversion regresses faster than volume in every sport. The market and the production NHL model already price it. |

That leaves the cross-sport question: does any other sport have a measurable analog of conceded openness that moves leg hit probability beyond what the price or our model already holds? It also leaves two NBA gaps to fill: the game-level variance channel, and the persistence of the defence half.

---

## 3. Data, leak control, holdout

| Sport | Analog tested | Source (jq-readable, no DB) | Rows | Window |
|---|---|---|---|---|
| NBA | Game 3PA-allowance intensity `g3` vs total residual | `CLA-141_scripts/tot141.jsonl` | 266 games (both teams 5+ prior) | 2026-27 to Dec 25 |
| NCAAB | 3PA rate allowed, 3P% allowed, combined 3PA intensity `x3` | `CLA-061_scripts/feat.jsonl` (DraftKings close, as-of four factors) | 1,232 games | Nov 1–Dec 23 |
| NHL | Defence block rate (1 − unblocked share conceded) | `CLA-068_scripts/games_sorted.jsonl`, `joined.jsonl` (production v3 SOG pmf + outcome) | 600 games; 12,615 player-games with a defence of 10+ prior games | Oct 21–Dec 21 |
| NFL | Catch rate allowed on targets to non-QBs | `CLA-066_scripts/pg.jsonl`; `CLA-081_scripts/preds.jsonl`; `CLA-408_scripts/rec_legs_feat2.jsonl` | 3,842 defence-games; 7,586 model rows; 350 real legs with an ask | 2020–2026; legs Oct 4–Dec 25 |
| NCAAF | Completion rate allowed on targeted passes | `CLA-500_scripts/cfb_pass_plays_pre27.jsonl` | 131 teams with 4+ games | 2026 season, pre-Dec 27 |
| MLB | Pitcher hittable-pitch rate (heart-zone share) | none usable (one day of Statcast in `research/mlb_specialist/samples/sc.csv`) | — | design only |

**Leak control.**
- NHL: every defence feature is read in (date, id) order *before* the game's own counts are added, and a team plays at most once per date.
- NFL: `cra` uses strictly earlier weeks of the same season.
- NCAAB and NBA: inputs inherit CLA-061 and CLA-141's as-of construction (strictly earlier dates). CLA-061 §3 shows that the NCAAB box sums reproduce KenPom raw rates.
- Terciles are cut on the feature only.
- The one fitted model (the NHL logit offset) is trained on Oct 21–Nov 19 and scored on Nov 20–Dec 21.
- The CLA-081 receptions model is itself walk-forward by season: each test season is fitted on earlier seasons.

**Holdout.** Every input ends on or before Dec 25. The NCAAF extract is CLA-500's pre-27 file. No receipt, tracker row or settlement for Dec 27+ games was read.

**Not verified.**
- Whether any book or Kalshi maker uses a block-rate or catch-rate-allowed term.
- Whether `tail_total_boosters.py` uses three-point volume. No production code was read for this brief.
- NHL block counts include teammate blocks: about 8.3% of `blocked-shot` events per CLA-150; the index correlates 0.982 with the clean one.

---

## 4. Per-sport results

### 4.1 NBA (source sport): game-level variance channel

**Analog.** The player half is already tested and priced (§2). The new channel is game-level. Two teams that both take and allow a lot of threes should produce a wider total distribution, because a three is a higher-variance possession. That matters for the independent extreme tail-total boosters.

**Test.** `g3` is CLA-141's as-of game 3PA-allowance twin. It is compared with the residual of the final total against the close (`tres`) on 266 games where both teams had 5+ prior games (program A1).

| `g3` tercile | n | mean `tres` | mean abs `tres` | SD `tres` | lands 15+ from close |
|---|---|---|---|---|---|
| low | 88 | +2.3 | 14.7 | 18.3 | 37 of 88 (42.0%) |
| mid | 89 | −1.3 | 12.7 | 16.2 | 29 of 89 (32.6%) |
| high | 89 | +1.0 | 14.0 | 16.8 | 40 of 89 (44.9%) |

r(|tres|, g3) = −0.064 (z ≈ −1.0). r(tres, g3) = −0.066.

**Reading.** There is no variance effect and no mean effect. The close is not missing three-point volume on NBA totals.

**Expected effect on leg hit probability.** None for tail boosters. The player-level effect (±1.2 pp on ceilings) is already priced. The only live NBA follow-up is CLA-231's volume forward test F1, which stays as registered.

### 4.2 NCAAB: 3PA rate allowed, 3P% allowed, and total variance

**Analog.** NCAAB has no tracking data. The defence's 3PA rate allowed (`d3`, 3PA/FGA allowed) is the volume half of openness. The defence's 3P% allowed (`dp3`) is the accuracy half, which is what "wide open" is supposed to deliver.

**Persistence and prediction** (program A2; game-level Pearson r, n 1,232):

| Pair | r |
|---|---|
| favourite realised 3PA rate vs own as-of 3PA rate | 0.46 |
| favourite realised 3PA rate vs **opponent's as-of 3PA rate allowed** | **0.28** |
| underdog realised 3PA rate vs own as-of | 0.42 |
| underdog realised 3PA rate vs **opponent's as-of allowed** | **0.29** |
| favourite realised 3P% vs **opponent's as-of 3P% allowed** | **0.04** |
| underdog realised 3P% vs opponent's as-of 3P% allowed | 0.02 |
| game total 3PA vs combined intensity `x3` | 0.48 |

The volume half transfers. The accuracy half, i.e. the openness itself, does not: 3P% allowed predicts nothing game to game. This matches the general basketball finding that three-point defence is mostly volume denial.

**Totals variance** (programs A2 and A3). `x3 = (fav 3PA rate + dog 3PA rate allowed + dog 3PA rate + fav 3PA rate allowed) / 2`, all as-of:

| `x3` tercile | n | mean `tres` | mean abs | SD | over by 12+ | under by 12+ | off by 15+ | off by 20+ |
|---|---|---|---|---|---|---|---|---|
| low | 410 | −0.45 | 12.2 | 15.5 | 21.0% | 23.7% | 32.4% | 19.3% |
| mid | 411 | −0.02 | 13.5 | 17.0 | 22.6% | 24.8% | 37.5% | 24.1% |
| high | 411 | +0.56 | 13.4 | 17.0 | 24.1% | 23.6% | 36.3% | 22.6% |

- r(|tres|, x3) = 0.051 (z ≈ 1.8). r(tres, x3) = 0.004, so the close prices the mean.
- Low tercile vs the rest, off by 15+: −4.5 pp, SE ≈ 2.9 (z ≈ −1.6).

By month:

| Month | n | r(abs tres, x3) | SD by tercile | off by 15+ by tercile |
|---|---|---|---|---|
| November | 309 | 0.03 (z 0.5) | 14.6 / 19.1 / 15.7 | 32.0 / 42.7 / 35.9% |
| December | 923 | 0.06 (z 1.8) | 15.7 / 16.5 / 17.1 | 32.2 / 37.0 / 35.4% |

**Reading.**
- The lean is in the expected direction: low three-point volume gives tighter totals, so a far-from-close NO tail is safer.
- It is weak: z under 2, and not monotone in November.
- It acts on the 12–20 point band, not on the extreme tail that boosters use.
- The CLA-344 whistle-tail lead (z 2.4) and the CLA-162 tempo work used the same data. This lean is a third candidate SD-multiplier input, not a stand-alone rule.
- Sibling CLA-511 (Dec 28, from its memory note, not re-tested) found a joint as-of 3P% *luck* over-tail lead on the same NCAAB games: 15+ over the close 19.9% vs 13.9%, z 2.3. Its direction is the wrong one for regression.
- Both NCAAB three-point tail leads are research-only. If either is ever tested forward, it must be tested jointly with this one (one model, one ledger entry each), because they share games and the `F.r3` and `F.p3` inputs.

**Expected effect on leg hit probability.**
- Two-sided, "lands within 15 of the close" would go from 63.1% to 67.6% in the low-`x3` tercile, if the effect is real.
- One-sided NO-tail legs (the booster form) move less: over-by-12+ is 21.0% vs about 23.4% for the rest, and under-by-12+ is flat. That is a 0–2.5 pp gain on a NO leg priced near 77–79%.
- At the 90%+ prices boosters use, the gain would be under 1 pp.

NCAAB legs are excluded from live tickets (standing order), so this is research only.

### 4.3 NHL: unblocked share conceded (the "contest" analog)

**Analog.** In hockey the closest thing to "wide open" is an attempt the defence does not get a body in front of. A defence's block rate is blocks made divided by opponent attempts (SOG + missed + blocked). Its complement is the unblocked share it concedes. The player-side analog, the shooter's own blocked share, was tested in CLA-149 and adds nothing (−5.5 ± 5.2 ×10⁻⁴ log loss).

**Persistence** (program A4):

| Quantity | Value |
|---|---|
| league block rate (includes teammate blocks) | 26.4% |
| team SD (32 teams, full-season halves averaged) | 1.7 pp |
| split-half r (odd vs even games) | **0.55** |
| game-level r(as-of shrunk rate, realised rate), defences with 10+ prior games | 0.16 (880 defence-games) |
| r(block rate, shots allowed per game), player panel | −0.55 |

This is the most persistent defence-openness trait in any of the six sports. Teams that block more allow fewer SOG, which production already uses (CLA-150: `models/v2/nhl/v3_features.py:53`).

**Against the production v3 SOG pmf** (programs A5 and A6; 12,615 player-games; date-clustered SE):

| Opp block tercile | block rate range | mean SOG residual (y − mu) | 2+ calibration (hit − p) | 3+ calibration | prop-eligible (mu ≥ 2) 2+ |
|---|---|---|---|---|---|
| low | 21.5–25.9% | +0.089 ± 0.023 | **+3.6 ± 0.7 pp** | +2.4 ± 0.8 | +3.5 ± 1.8 (n 900) |
| mid | 25.9–27.4% | +0.033 ± 0.021 | +1.9 ± 0.6 | +1.2 ± 0.7 | +0.8 ± 1.8 (n 854) |
| high | 27.4–30.2% | +0.014 ± 0.028 | **+0.3 ± 0.8** | +0.6 ± 0.7 | −0.7 ± 1.8 (n 764) |

- Residual slope: −2.11 ± 0.76 SOG per unit of block rate (−0.021 SOG per percentage point, z −2.8).
- With opponent shots allowed as a second regressor, the block-rate slope is −2.53 and shots allowed is −0.006 per SOG. Production already holds shots allowed; it does not hold block rate.

Double sort, 2+ calibration, low-block third minus high-block third inside each shots-allowed tercile:

| Shots-allowed tercile | low block | high block | gap |
|---|---|---|---|
| low | +2.9 ± 1.1 | +0.6 ± 1.1 | +2.4 |
| mid | +3.4 ± 1.0 | −0.4 ± 1.3 | +3.7 |
| high | +4.6 ± 1.2 | +3.2 ± 1.4 | +1.4 |

So in-sample, conceded openness is a real, sign-stable gradient in our own model's mid-band SOG rungs.

**90%+ 1+ SOG floors** (production p ≥ 0.90, n 1,020): low-block third +1.1 ± 1.2 pp, high-block third +1.9 ± 1.1 pp. That is null with the wrong sign, as CLA-150 also found (−0.0 ± 2.5 pp).

**Walk-forward** (programs A7 and A8). The offset is `logit p' = logit p + a + g · (block rate − 26.43%) × 100`. It is fitted by Newton on Oct 21–Nov 19 (5,722 rows) and scored on Nov 20–Dec 21 (6,893 rows, 25 dates):

| Cell | g (logit per pp) | test Brier raw | intercept-only | + block term | Δ (block − intercept), date-clustered |
|---|---|---|---|---|---|
| 2+ all | −0.045 | 0.21623 | 0.21589 | 0.21585 | −0.00004 ± 0.00019 |
| 3+ all | −0.042 | 0.15117 | 0.15127 | 0.15116 | −0.00012 ± 0.00013 |
| 2+ prop-eligible | −0.025 | 0.21334 | 0.21381 | 0.21354 | −0.00028 ± 0.00032 |
| 3+ prop-eligible | −0.009 | 0.24049 | 0.24166 | 0.24143 | −0.00024 |
| 1+ floors p ≥ 0.90 | **+0.060** | 0.07324 | 0.07375 | 0.07374 | −0.00001 |

**Reading.**
- The block term's coefficient keeps its sign out of sample, but the gain is 0.0000–0.0003 Brier, under 1 SE everywhere. That is the same size as CLA-150's estimate.
- On the rows that could be bet, prop-eligible players and 90%+ floors, even the intercept recalibration makes things worse than raw production.
- There is no Kalshi NHL shots market (CLA-149, CLA-334), so the only place this could ever act is a Dabble SOG line (1.5/2.5 More/Less). CLA-150 found the block index had the wrong sign on 438 real Dabble NHL legs.

**Sibling result on the player side (CLA-507, also written Dec 28).** I did not re-test this; it is taken from CLA-507's memory note. CLA-507 tested the *shooter's own* blocked share. High blocked-share forwards beat the production claims: +6.8 pp at 2+, with walk-forward ΔBrier z of about −2.3 to −2.5. CLA-507 reads that as attempt volume being under-counted, not as openness. That brief and this one are therefore consistent:
- The defence's openness concession does not carry out of sample.
- The shooter's attempt volume, including blocked attempts, does.

That lead belongs to the attempts-model promotion path (CLA-149/239/499/507), not to an "open look" feature.

**Team goals, the CLA-334 lead** (program A9; 862 team-games, both defences 10+ prior games):

| Opp block tercile | team scores 2+ | team scores 4+ | goals per game |
|---|---|---|---|
| low | 88.2 ± 2.1% | 41.1 ± 3.3% | 3.32 |
| mid | 81.2 ± 2.5% | 40.4 ± 3.2% | 3.12 |
| high | 79.2 ± 2.3% | 40.6 ± 2.9% | 3.17 |

By month, low vs high third: October 84.2 vs 92.1% (38 each), November 90.6 vs 77.9%, December 86.4 vs 76.4%.

Double sort, 2+ by halves of block rate inside each shots-allowed tercile:

| Shots-allowed tercile | low-block half | high-block half |
|---|---|---|
| low | 72.7 ± 4.9% | 77.8 ± 3.7% |
| mid | 83.2 ± 2.8% | 83.3 ± 3.0% |
| high | 91.7 ± 2.2% | 88.2 ± 2.4% |

**Reading.** Opponent shots allowed accounts for the whole 9-point lead. Block rate inside shots-allowed cells is −5.1, −0.1 and +3.5 pp, which is noise. The variable to carry into a future `KXNHLTEAMTOTAL` YES 2+ test is opponent shots allowed (a 72.7% → 91.7% spread across cells). Placed team-total legs exist only from Dec 26, which is inside the sealed holdout, so the price test must be forward (F512-3).

### 4.4 NFL: catch rate allowed (open-receiver analog)

**Analog.** Next Gen Stats separation is the true NFL version of "wide open", but it is not on disk: NGS/FTN sit outside the allowed directory (CLA-066, CLA-129). The box-score proxy is the defence's catch rate allowed on targets to non-QBs, `cra = (receptions allowed + 0.65·60) / (targets allowed + 60)`, using earlier weeks of the same season.

**Persistence** (program A10):
- Split-half r across 224 team-seasons (2020–2026, odd vs even games): **0.28**.
- Team SD: 2.9 pp.
- Game-level r(as-of `cra`, realised): 0.11 (2,946 defence-games with 4+ prior games). Realised game SD is 9.6 pp, so the defence trait is a small slice of the game-to-game noise.

**Against the CLA-081 walk-forward receptions model, M2** (program A11). M2 already includes receiving yards allowed. It has 7,586 test-season rows from 2022–2026, week-clustered:

| Opp `cra` tercile | range | rec residual | 2+ cal | 3+ cal | 4+ cal |
|---|---|---|---|---|---|
| low (tight) | 57.5–66.0% | −0.06 ± 0.05 | −1.1 ± 0.8 | −0.3 ± 0.9 | −1.5 ± 0.9 |
| mid | 66.0–68.5% | +0.09 ± 0.05 | +1.6 ± 0.7 | +2.5 ± 1.0 | +1.8 ± 0.9 |
| high (soft) | 68.5–77.2% | +0.06 ± 0.04 | +1.7 ± 0.7 | +1.3 ± 0.9 | +1.6 ± 0.9 |

- Slope: +1.13 ± 0.81 receptions per unit `cra` (z 1.4).
- Floors with model p ≥ 0.85 for 2+ receptions (n 3,677): tight third −1.7 ± 0.9 pp, soft third +1.6 ± 0.9 pp (gap 3.3, z ≈ 2.6).

The pattern is not monotone: mid ≈ high. It looks like a tight-defence step rather than a dose response.

**Against the ask on real Kalshi receiving legs** (program A12; 350 legs with an ask, Oct 4–Dec 25, 56 games, game-clustered):

| Opp `cra` tercile | over-side residual (o − oa) | YES legs (hit − ask) | NO legs (hit − ask) |
|---|---|---|---|
| low | +4.0 ± 3.0 pp (116) | +7.7 ± 6.9 (50) | −1.2 ± 3.5 (66) |
| mid | −11.2 ± 4.5 (117) | −15.8 ± 8.5 (50) | +7.7 ± 3.7 (67) |
| high | −3.3 ± 5.0 (117) | −7.4 ± 12.3 (36) | +1.5 ± 4.8 (81) |

- Over-side slope: −1.16 ± 0.75. That is the wrong sign: soft defences did *worse* for the over side against price.
- YES at 85c+ (n 50): tight half +3.3 ± 5.9, soft half −5.3 ± 9.9, also the wrong sign.
- Overall, the panel is at its ask (−0.3 ± 2.6 pp).

**Reading.** The model-relative tight-defence step does not show against the price, and the real-leg sample is too small to detect a 3-pp effect anyway: SE about 6 pp per half. CLA-408 found that 49% of missed YES receiving legs were volume collapses and 18% were catch shortfalls, so a catch-rate-allowed term addresses the minor cause. **Null.** The one-line hygiene note for the CLA-081 family: its floors under-shoot slightly against tight defences, so do not *raise* any floor against them.

### 4.5 NCAAF: completion rate allowed

**Analog.** This is the same as NFL. NCAAF play text never says "scramble" or gives separation (CLA-503), so the proxy is completions per targeted pass allowed.

**Persistence** (program A13, CLA-500's pre-27 play extract): split-half r **0.22** across 131 teams with 4+ games. Team SD 5.9 pp, mostly binomial noise at about 2–3 games per half.

**Leg relevance.** CLA-500 found no NCAAF player props among placed legs (13 NCAAF legs, none props). NCAAF totals are a booster family, but completion allowed is an accuracy trait and accuracy traits are noise in every sport here. **Not tested further. Design only.**

**Test plan if NCAAF props appear.** Use the as-of completion-allowed tercile on receiver receptions legs vs ask, game-clustered. It needs ≥ 300 legs over two seasons to see 3 pp at 1 SE.

### 4.6 MLB: hittable-pitch rate conceded (design only)

**Analog.** The pitcher's share of pitches in the heart of the zone (Statcast attack-zone "heart"), sometimes called "meatball rate". This is the pitcher conceding an uncontested look. The batter-side analog is the batter's swing rate on heart pitches.

**Data.** Only one day of pitch-level Statcast is on disk (`research/mlb_specialist/samples/sc.csv`, extracts in `CLA-070_scripts/`). The specialist's K/outs walk-forwards (`research/mlb_specialist/backtests/*.json`) carry no zone-location term. It is the off-season, the 2026 chase legs are spent (CLA-503) and 2027 is the holdout.

**Prior evidence.** CLA-070 found within-start CSW is nearly all sampling noise. CLA-502 found lineup K rate real but tied with the mid. Zone-location rates are accuracy-type traits, so on the cross-sport pattern here they will be noise game to game.

**Expected effect.** It would shift batter hits/TB 1+ floors by under 1 pp. The most likely place it shows is pitcher hits-allowed ceilings.

**Test plan (2027 spring, before any 2027 regular-season result is opened):**
- Build the as-of heart-zone rate per pitcher from the prior season plus 2027 starts, shrunk by 1,500 pitches toward the league rate.
- Check split-half persistence first. If it is under 0.4, stop.
- Then test hit 1+ floors vs ask by opposing-starter tercile, game-clustered.

---

## 5. Cross-sport synthesis

| Sport | Conceded-openness analog | Defence persistence | Effect vs our model (in-sample) | Out of sample / vs price | Verdict |
|---|---|---|---|---|---|
| NBA | open/set 3PA allowed; game 3PA intensity | 3PA allowed real (CLA-141) | ±1.2 pp ceilings (CLA-141); totals variance null here | priced: 0/100 cells beat mid (CLA-141) | **priced** |
| NCAAB | 3PA rate allowed; 3P% allowed | volume r 0.28; accuracy r 0.02–0.04 | totals SD 15.5 vs 17.0 (z ≈ 1.8) | not price-tested; NCAAB excluded live | **weak research lead** |
| NHL | 1 − block rate (unblocked share) | split-half 0.55; game r 0.16 | 2+ SOG +3.6 → +0.3 pp, survives SA control | WF Δ Brier ≤ 0.0003 (< 1 SE); 90%+ floors wrong sign; no Kalshi SOG market | **null where bettable** |
| NHL team goals | block rate | — | 88.2 vs 79.2% for 2+ goals | absorbed by shots allowed | **misattributed (use shots allowed)** |
| NFL | catch rate allowed | split-half 0.28; game r 0.11 | 85%+ 2+ rec floors −1.7 / +1.6 pp | real legs vs ask: wrong sign (n 350) | **null** |
| NCAAF | completion rate allowed | split-half 0.22 | not tested | no props | **design only** |
| MLB | heart-zone rate conceded | unknown | — | 2027 holdout | **design only** |

**General rule this brief adds**, usable for any "opportunity quality conceded" idea:
1. Split the idea into a volume part and an accuracy part.
2. Measure the defence's split-half persistence first. Accuracy-type traits (3P% allowed, catch rate allowed, completion rate allowed) have persisted at 0.04 to 0.28 in every sport tested.
3. Run a double sort against the defence's plain volume allowed (shots allowed, 3PA allowed, yards allowed) before crediting the "openness" part.

In this brief the openness part was either noise (NCAAB, NFL, NCAAF), absorbed by plain volume allowed (NHL team goals), or too small to beat an intercept recalibration out of sample (NHL SOG).

---

## 6. Impact on each leg class

| Leg class | Effect of the openness analogs | Action |
|---|---|---|
| **Protected star floors** (`*PROT` YES, 90%+) | NBA threes and points: priced (CLA-141, CLA-326). NHL 1+ SOG floors: wrong sign (+1.1 vs +1.9 pp), and there is no Kalshi market. NFL receiving: wrong sign against price. | None. `*PROT` stays mandatory on every YES player prop, and the existing `*PROT` ≥ 96c and the CLA-408 receiving ≥ 0.90 proposals are unchanged. |
| **Right-tail breakouts** | NHL 3+ SOG against low-block defences runs +2.4 pp over production in-sample, with no out-of-sample gain. NBA open-look ceilings are priced. | None. Shadow only. |
| **Independent extreme tail-total / spread boosters** | NBA 3PA intensity: no variance effect. NCAAB: low-intensity games are slightly tighter (z ≈ 1.6–1.8). NHL team totals: use shots allowed, not block rate. | Research flag only (F512-2, F512-3). NCAAB is excluded from live tickets. |
| **Dabble 16-leg accuracy** | The only bettable NHL SOG venue. A block-rate tilt would move a 1.5/2.5 line by about 1–3 pp, but CLA-150 found the wrong sign on 438 real Dabble NHL legs, and Dabble's no-vig price beats production on Less legs (CLA-334). | None. Slips stay exactly 16 legs. Forward test F512-1 is shadow. |
| **Combo multiplier efficiency** | No analog moves leg probability enough to change rung choice. If a safer ceiling rung is at its exposure cap, switch players rather than drop to a tighter rung (unchanged). | None. |
| **Pre-bet / post-mortem auditing** | The useful output is diagnostic: record the defence's openness analog and its plain-volume twin on every leg so post-mortems can tell "conceded volume" misses from noise. | Shadow schema §7, zero weight. |

---

## 7. Feature definitions and shadow-output schema

### 7.1 Exact features (all as-of: strictly earlier dates, same season unless noted)

| Field | Sport | Definition | Shrinkage |
|---|---|---|---|
| `opp_br` | NHL | (opponent-blocked attempts made by the defence) / (attempts faced: SOG + missed + blocked) | +200 attempts at league 0.245. Production should drop `details.reason == "teammate-blocked"` events (CLA-150) |
| `opp_sa` | NHL | SOG allowed per game | none (10+ games required) |
| `opp_cra` | NFL | receptions / targets allowed to non-QBs | +60 targets at 0.65; 4+ prior games |
| `opp_cmp_allowed` | NCAAF | completions / targeted passes allowed (play text `res` C or N, receiver named) | +60 at league rate; 4+ games |
| `opp_3par_allowed` | NCAAB | 3PA / FGA allowed | CLA-061 constants (5 games of prior) |
| `opp_3pp_allowed` | NCAAB | 3PM / 3PA allowed | CLA-061 constants (60 3PA) |
| `x3` | NCAAB | (fav 3PAr + dog 3PAr allowed + dog 3PAr + fav 3PAr allowed) / 2 | inherits |
| `g3` | NBA | CLA-141 P8 game 3PA-allowance twin | inherits |
| `opp_heart_rate` | MLB | heart-zone pitches / pitches, opposing starter | +1,500 pitches toward league; prior season counted |
| `*_terc` | all | tercile index (0 low, 1 mid, 2 high) on cut points fixed from the previous calendar month's feature distribution (no outcomes) | — |

### 7.2 Shadow schema `cla512.openlook.v1` (one JSON line per candidate leg)

```json
{
  "schema": "cla512.openlook.v1",
  "asof_utc": "2026-12-28T20:00:00Z",
  "slate_date": "2026-12-28",
  "sport": "NHL",
  "leg_key": "NHL|player_sog|8478402|2|yes",
  "ticker": null,
  "venue": "dabble",
  "side": "yes",
  "rung": 2,
  "price_mid": 0.56,
  "price_ask": null,
  "model_p": 0.54,
  "analog": "opp_block_rate",
  "analog_value": 0.243,
  "analog_terc": 0,
  "volume_twin": "opp_sog_allowed",
  "volume_twin_value": 31.2,
  "volume_twin_terc": 2,
  "defence_prior_games": 22,
  "shadow_logodds_shift": -0.0,
  "shadow_p": 0.54,
  "flags": ["OPENLOOK_LOW_CONTEST"],
  "promoted": false,
  "action": "NONE",
  "p_shift": 0,
  "stake_delta_usd": 0,
  "notes": "zero weight; F512-1 forward cell"
}
```

Field rules:
- `shadow_logodds_shift` is the frozen walk-forward coefficient times the centred analog. NHL: g = −0.045 per pp for 2+ and −0.042 for 3+. Other sports: 0.
- It is written for audit only. `p_shift` and `stake_delta_usd` are always 0, and `action` is always `"NONE"` until a §9 forward test passes and Blaine says yes.
- `flags` take values from `OPENLOOK_LOW_CONTEST` (analog tercile 0 in the "more open" direction), `OPENLOOK_HIGH_CONTEST`, `VOLUME_TWIN_DISAGREES` (analog and volume twin in opposite outer terciles) and `THIN_DEFENCE_SAMPLE` (prior games < 10).
- `leg_key` follows the CLA-231 convention (`<SPORT>|<market>|<id>|<rung>|<side>`).
- Leave `ticker` null for Dabble rows.

### 7.3 Stage pseudocode (port target; the jq programs in §A are the reference)

```
stage_openlook(slate_date, legs, history):
    H = history rows with game_date < slate_date          # strict as-of
    for each defence D in slate:
        opp_br[D]  = (sum blocks_by_D + 0.245*200) / (sum attempts_faced_by_D + 200)   # NHL
        opp_sa[D]  = mean SOG allowed by D
        opp_cra[D] = (rec_allowed + 0.65*60) / (tgt_allowed + 60)                      # NFL, same season
        ...
    cuts = tercile cut points of each feature over last calendar month's defence-games (no outcomes)
    for leg in legs:
        D = opponent defence of leg.player (map LA/NJ/SJ/TB/UTAH codes first; CLA-150)
        a = analog for leg.sport ; v = volume twin for leg.sport
        shift = coef[leg.sport, leg.rung] * (a - league_mean) * 100     # 0 except NHL 2+/3+
        emit cla512.openlook.v1 row with promoted=false, action="NONE", p_shift=0, stake_delta_usd=0
```

---

## 8. Red-team (Maya)

1. **Which baseline?** The NHL gradient is relative to the production pmf, which under-predicts everywhere: every tercile is positive. A block term mostly re-slices a general miss-calibration. The walk-forward compares against an intercept-only recalibration for this reason, and the block term's marginal gain is under 1 SE.
2. **Proxy collinearity.** Block rate correlates −0.55 with shots allowed. The team-goals lead disappears inside shots-allowed cells. The SOG gradient survives that control, but only in-sample.
3. **Teammate blocks.** About 8.3% of NHL `blocked-shot` events are teammate blocks (CLA-150). The index correlates 0.982 with the clean one, so it is unlikely to matter, but any port must drop them.
4. **Non-monotone cells.** NFL mid ≈ high and the November NCAAB terciles are humped. These are tercile contrasts on small effects, and I did not report any as a dose response.
5. **Price tests are underpowered.** NFL real legs have about 6 pp SE per half, so "wrong sign" means "no evidence", not "reverse effect".
6. **Multiple looks.** 18 primary looks (§10). At that count, one z ≈ 2.6 cell (NFL 85%+ floors, model-relative) is about what chance produces. Nothing here is near the t ≥ 3.0 bar on a forward sample.
7. **Sealed data.** No Dec 27+ result was opened. The forward tests below can only be read after Blaine lifts the seal for research on those dates.

---

## 9. Forward tests (pre-registered, shadow only, $0 at risk)

| ID | Cell | Comparator | Sample needed | Pass rule |
|---|---|---|---|---|
| F512-1 | NHL Dabble SOG legs (1.5/2.5, More and Less), `opp_br` tercile 0 vs 2 | Dabble no-vig price **and** a shots-allowed-only arm | ≥ 400 graded legs | over-side residual gap ≥ 3 pp with game-clustered t ≥ 3.0, beating the shots-allowed arm on Brier |
| F512-2 | NCAAB game totals, `x3` tercile 0 vs 1–2 | DraftKings close; SD ratio and off-by-15+ rate | ≥ 800 new games (Jan–Feb 2027) | SD ratio ≤ 0.93 with bootstrap t ≥ 3.0. Research-only: NCAAB stays off live tickets unless Blaine changes it |
| F512-3 | NHL `KXNHLTEAMTOTAL` YES 2+ legs by opponent **shots allowed** tercile (block rate as a secondary column) | ask and mid | ≥ 300 legs | hit − mid gap ≥ 4 pp at t ≥ 3.0 |
| CLA-231 F1 | NBA protected threes floors, high-volume shooters (unchanged) | ask | as registered | as registered |

**Promotion (all forward tests).**
- Forward t ≥ 3.0 on a sample that starts after registration.
- Every tested version counts in the multiple-testing ledger.
- One untouched holdout month is kept.
- The test must beat the plain-volume twin, not just the raw model.
- Paper-test on single contracts first.
- Blaine's explicit yes is required before any live parlay, Dabble slip or live model code changes.

---

## 10. Multiple-testing ledger entries (this brief)

| # | Look | Result |
|---|---|---|
| 1 | NBA `g3` vs abs total residual | r −0.06, null |
| 2 | NCAAB 3PA rate allowed → realised 3PA rate | r 0.28 / 0.29 (descriptive) |
| 3 | NCAAB 3P% allowed → realised 3P% | r 0.04 / 0.02, null |
| 4 | NCAAB `x3` vs abs total residual | r 0.051, z 1.8 |
| 5 | NCAAB `x3` tail15 low vs rest | −4.5 pp, z −1.6 |
| 6 | NCAAB by month | Nov null, Dec z 1.8 |
| 7 | NHL block-rate split-half | 0.55 (descriptive) |
| 8 | NHL SOG residual slope | z −2.8 (model-relative) |
| 9 | NHL 2+ calibration terciles | gap 3.3 pp (model-relative) |
| 10 | NHL double sort on shots allowed | gaps +2.4 / +3.7 / +1.4 |
| 11 | NHL 90%+ 1+ floors | wrong sign, null |
| 12 | NHL walk-forward, 5 cells | Δ Brier ≤ 0.0003, < 1 SE |
| 13 | NHL team scores 2+ terciles | 88.2 vs 79.2% |
| 14 | NHL team goals double sort | absorbed by shots allowed |
| 15 | NFL `cra` split-half / game r | 0.28 / 0.11 |
| 16 | NFL vs CLA-081 M2, terciles and 85%+ floors | gap 3.3 pp, z ≈ 2.6 (model-relative) |
| 17 | NFL real legs vs ask | wrong sign, null |
| 18 | NCAAF completion-allowed split-half | 0.22 |

Zero promotions. Sora log: the brief limited writes to this report and its scripts folder, so the exploration takeaway is recorded here and not appended to `EXPLORATION_LOG.md`. The takeaway: "opportunity-quality conceded" ideas need a persistence check and a plain-volume double sort before any leg test, and in this brief nothing survived both.

---

## 11. Files

- Report: `research/claude_architect/reports/cla-512_cross_sport_transfer_wide_open_3pa_frequency_6_ft.md`
- Folder: `research/claude_architect/reports/CLA-512_scripts/`
  - README
  - extracts: `ncaab_g.jsonl`, `nhl_tg.jsonl`, `nhl_j.jsonl`, `nfl_def.jsonl`, `nfl_rec_legs.jsonl`
  - result files: `res_ncaab_var.json`, `res_nhl_block.json`, `res_nhl_control.json`, `res_nhl_wf.json`, `res_nhl_wf_se.json`, `res_nhl_teamgoals.json`, `res_nfl_cra.json`, `res_nfl_legs.json`
- Reused sibling extracts (read only): CLA-061, CLA-066, CLA-068, CLA-081, CLA-141, CLA-408 and CLA-500 scripts folders.

---

## Appendix A: analysis programs (verbatim, one line each, run from the repo root)

A1, NBA variance:
```
jq -s -c 'map(select(.hn >= 5 and .an >= 5 and .g3 != null and .tres != null)) | sort_by(.g3) | length as $n | . as $A | [range(0;3) as $k | $A[($n*$k/3|floor):($n*($k+1)/3|floor)] | {k: $k, n: length, g3lo: (first.g3), g3hi: (last.g3), mres: (map(.tres)|add/length), mabs: (map(.tres|fabs)|add/length), sd: ((map(.tres*.tres)|add/length) - pow(map(.tres)|add/length;2) | sqrt), t15: (map(select((.tres|fabs) > 15))|length/ ($n/3)), ou: (map(.ou)|add/length)}] as $T | ($A | (map(.g3)|add/length) as $mx | (map(.tres|fabs)|add/length) as $my | {r_abs: ((map((.g3-$mx)*((.tres|fabs)-$my))|add) / (((map(pow(.g3-$mx;2))|add) * (map(pow((.tres|fabs)-$my;2))|add))|sqrt)), r_raw: ((map((.g3-$mx)*(.tres))|add) / (((map(pow(.g3-$mx;2))|add) * (map(pow(.tres;2))|add))|sqrt))}) as $R | {n: $n, terc: $T, R: $R}' research/claude_architect/reports/CLA-141_scripts/tot141.jsonl
```
(`t15` divides by n/3 rather than by the tercile size. The §4.1 table gives exact counts.)

A2, NCAAB persistence and variance. In this first pass the tail-rate fields compute `length/length` (= 1) and are wrong; they are superseded by A3. The r values and the SD/mean columns come from this pass:
```
jq -s -c 'def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | ((map((f-$mx)*(g-$my))|add) / (((map(pow(f-$mx;2))|add) * (map(pow(g-$my;2))|add))|sqrt)); map(select(.tres != null and .pf3 != null and .pd3 != null)) | . as $A | length as $n | {n: $n, r_rf3_fr3: corr(.rf3; .fr3), r_rf3_dd3: corr(.rf3; .dd3), r_rd3_fd3: corr(.rd3; .fd3), r_rd3_dr3: corr(.rd3; .dr3), r_pf3_ddp3: corr(.pf3; .ddp3), r_pd3_fdp3: corr(.pd3; .fdp3), r_tpa_x3: corr(.tpa; .x3), r_abs_x3: corr(.tres|fabs; .x3), r_raw_x3: corr(.tres; .x3), r_raw_xp3: corr(.tres; .xp3), r_abs_xp3: corr(.tres|fabs; .xp3), terc: (sort_by(.x3) | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | {k: $k, n: length, lo: first.x3, hi: last.x3, mres: (map(.tres)|add/length), mabs: (map(.tres|fabs)|add/length), sd: (((map(.tres*.tres)|add/length) - pow(map(.tres)|add/length;2))|sqrt), over12: (map(select(.tres > 12))|length/length), under12: (map(select(.tres < -12))|length/length), tail15: (map(select((.tres|fabs) > 15))|length/length)} | . as $c | $c]), sd_all: (((map(.tres*.tres)|add/length) - pow(map(.tres)|add/length;2))|sqrt)}' research/claude_architect/reports/CLA-512_scripts/ncaab_g.jsonl
```

A3, NCAAB tails overall and by month (written to `res_ncaab_var.json`):
```
jq -s -c 'def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | ((map((f-$mx)*(g-$my))|add) / (((map(pow(f-$mx;2))|add) * (map(pow(g-$my;2))|add))|sqrt)); map(select(.tres != null and .pf3 != null and .pd3 != null)) | (group_by(.day[5:7]) | map(. as $M | length as $n | {mon: $M[0].day[5:7], n: $n, r_abs_x3: corr(.tres|fabs; .x3), z: (corr(.tres|fabs; .x3) * ($n|sqrt)), terc: (sort_by(.x3) | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | . as $c | ($c|length) as $m | {k: $k, n: $m, mabs: (map(.tres|fabs)|add/$m*10|round/10), sd: ((((map(.tres*.tres)|add/$m) - pow(map(.tres)|add/$m;2))|sqrt)*10|round/10), over12: (($c|map(select(.tres > 12))|length)/$m*1000|round/1000), under12: (($c|map(select(.tres < -12))|length)/$m*1000|round/1000), tail15: (($c|map(select((.tres|fabs) > 15))|length)/$m*1000|round/1000)}])})) as $byM | (length as $n | sort_by(.x3) | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | . as $c | ($c|length) as $m | {k: $k, n: $m, over12: (($c|map(select(.tres > 12))|length)/$m*1000|round/1000), under12: (($c|map(select(.tres < -12))|length)/$m*1000|round/1000), tail15: (($c|map(select((.tres|fabs) > 15))|length)/$m*1000|round/1000), tail20: (($c|map(select((.tres|fabs) > 20))|length)/$m*1000|round/1000)}]) as $all | {byMonth: $byM, all: $all}' research/claude_architect/reports/CLA-512_scripts/ncaab_g.jsonl > research/claude_architect/reports/CLA-512_scripts/res_ncaab_var.json
```

A4, NHL persistence:
```
jq -s -c 'def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | ((map((f-$mx)*(g-$my))|add) / (((map(pow(f-$mx;2))|add) * (map(pow(g-$my;2))|add))|sqrt)); (map(select(.kind == "teams"))[0].T) as $T | (map(select(.kind == "g"))) as $G | ($T | to_entries | map(.value as $v | {tm: .key, odd: ([range(0; ($v|length); 2) | $v[.]] | add/length), even: ([range(1; ($v|length); 2) | $v[.]] | add/length), n: ($v|length)})) as $SH | ([$G[] | (.dh + {side: "h"}), (.da + {side: "a"}) | select(.n >= 10)]) as $GG | {teams: ($SH|length), split_half_r: ($SH | corr(.odd; .even)), team_br_sd: ($SH | map((.odd+.even)/2) | (add/length) as $m | (map(pow(. - $m;2))|add/length|sqrt)), lg_br: (([$G[] | .H.b, .A.b] | add) / ([$G[] | .H.att, .A.att] | add)), game_r_asof_real: ($GG | corr(.br; .rbr)), n_game_sides: ($GG|length), game_rbr_sd: ($GG | map(.rbr) | (add/length) as $m | (map(pow(. - $m;2))|add/length|sqrt))}' research/claude_architect/reports/CLA-512_scripts/nhl_tg.jsonl
```

A5, NHL residual and tercile calibration (`res_nhl_block.json`):
```
jq -s -c 'def cl(f): (group_by(.d)) as $D | ($D|length) as $G | (map(f)|add/length) as $m | {m: $m, se: ((($G/($G-1)) * ($D | map(map(f - $m)|add|pow(.;2)) | add) | sqrt) / length), n: length}; map(select(.on >= 10)) | (map(.obr)|add/length) as $lb | map(. + {x: (.obr - $lb), e: (.s - .mu), y2: (if .s >= 2 then 1 else 0 end), y3: (if .s >= 3 then 1 else 0 end)}) | . as $A | (map(.x*.x)|add) as $sxx | {n: length, lb: $lb, xsd: (map(.x*.x)|add/length|sqrt), slope: ((map(.x*.e)|add)/$sxx), slope_se: ((group_by(.d) | map(map(.x*.e)|add|pow(.;2)) | add | sqrt)/$sxx), prop: (map(select(.mu >= 2)) | (map(.x*.x)|add) as $s2 | {n: length, slope: ((map(.x*.e)|add)/$s2), se: ((group_by(.d) | map(map(.x*.e)|add|pow(.;2)) | add | sqrt)/$s2)}), terc: (sort_by(.obr) | length as $n | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | {k: $k, lo: first.obr, hi: last.obr, res: cl(.e), cal2: cl(.y2 - .p2), cal3: cl(.y3 - .p3), mu: (map(.mu)|add/length), propcal2: (map(select(.mu >= 2)) | cl(.y2 - .p2))}])}' research/claude_architect/reports/CLA-512_scripts/nhl_j.jsonl > research/claude_architect/reports/CLA-512_scripts/res_nhl_block.json
```

A6, NHL shots-allowed control, double sort, 90%+ floors (`res_nhl_control.json`):
```
jq -s -c 'def cl(f): (group_by(.d)) as $D | ($D|length) as $G | (map(f)|add/length) as $m | {m: ($m*10000|round/10000), se: (((($G/($G-1)) * ($D | map(map(f - $m)|add|pow(.;2)) | add) | sqrt) / length)*10000|round/10000), n: length}; map(select(.on >= 10 and .osa != null)) | (map(.obr)|add/length) as $lb | (map(.osa)|add/length) as $ls | map(. + {x: (.obr - $lb), z: (.osa - $ls), e: (.s - .mu), y2: (if .s >= 2 then 1 else 0 end), y1: (if .s >= 1 then 1 else 0 end)}) | . as $A | (map(.x*.x)|add) as $xx | (map(.z*.z)|add) as $zz | (map(.x*.z)|add) as $xz | (map(.x*.e)|add) as $xe | (map(.z*.e)|add) as $ze | ($xx*$zz - $xz*$xz) as $det | {r_br_sa: ($xz / (($xx*$zz)|sqrt)), bx: (($zz*$xe - $xz*$ze)/$det), bz: (($xx*$ze - $xz*$xe)/$det), double_sort: (sort_by(.osa) | length as $n | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | sort_by(.obr) | length as $m | . as $T | {sa_k: $k, lo_br: ($T[0:($m/3|floor)] | cl(.y2 - .p2)), hi_br: ($T[($m*2/3|floor):] | cl(.y2 - .p2)), lo_res: ($T[0:($m/3|floor)] | cl(.e)), hi_res: ($T[($m*2/3|floor):] | cl(.e))}]), floors90: (map(select(.p1 >= 0.9)) | sort_by(.obr) | length as $n | . as $S | {n: $n, lo: ($S[0:($n/3|floor)] | cl(.y1 - .p1)), hi: ($S[($n*2/3|floor):] | cl(.y1 - .p1))})}' research/claude_architect/reports/CLA-512_scripts/nhl_j.jsonl > research/claude_architect/reports/CLA-512_scripts/res_nhl_control.json
```

A7, NHL walk-forward logit offset (`res_nhl_wf.json`):
```
jq -s -c 'def lg(p): (if p < 0.0001 then 0.0001 elif p > 0.9999 then 0.9999 else p end) as $q | (($q/(1-$q))|log); def sg(z): 1/(1+((0-z)|exp)); def fit(rows; usex): reduce range(0;30) as $it ({a: 0, g: 0}; . as $th | (rows | map((sg(.l + $th.a + (if usex then $th.g*.x else 0 end))) as $p | {r: (.y - $p), w: ($p*(1-$p)), x: .x})) as $R | ($R|map(.r)|add) as $ga | ($R|map(.r*.x)|add) as $gg | ($R|map(.w)|add + 0.000001) as $haa | ($R|map(.w*.x)|add) as $hag | ($R|map(.w*.x*.x)|add + 0.000001) as $hgg | if usex then ($haa*$hgg - $hag*$hag) as $det | {a: ($th.a + ($hgg*$ga - $hag*$gg)/$det), g: ($th.g + ($haa*$gg - $hag*$ga)/$det)} else {a: ($th.a + $ga/$haa), g: 0} end); def br(rows; th): rows | map(pow(.y - sg(.l + th.a + th.g*.x);2)) | add/length; def ll(rows; th): rows | map(sg(.l + th.a + th.g*.x) as $p | if .y == 1 then ($p|log) else ((1-$p)|log) end) | (0 - (add/length)); map(select(.on >= 10)) | (map(select(.d < "2026-11-20")) | map(.obr)|add/length) as $lb | [ {nm: "r2_all", f: "p2", k: 2, sub: false}, {nm: "r3_all", f: "p3", k: 3, sub: false}, {nm: "r2_prop", f: "p2", k: 2, sub: true}, {nm: "r3_prop", f: "p3", k: 3, sub: true}, {nm: "r1_floor90", f: "p1", k: 1, sub: "f"} ] as $C | . as $A | [$C[] | . as $c | ($A | map(select(if $c.sub == true then .mu >= 2 elif $c.sub == "f" then .p1 >= 0.9 else true end)) | map({d, y: (if .s >= $c.k then 1 else 0 end), l: lg(.[$c.f]), x: ((.obr - $lb)*100)})) as $R | ($R | map(select(.d < "2026-11-20"))) as $tr | ($R | map(select(.d >= "2026-11-20"))) as $te | fit($tr; false) as $tA | fit($tr; true) as $tB | {cell: $c.nm, ntr: ($tr|length), nte: ($te|length), thA: $tA, thB: $tB, br0: br($te; {a:0,g:0}), brA: br($te; $tA), brB: br($te; $tB), ll0: ll($te; {a:0,g:0}), llA: ll($te; $tA), llB: ll($te; $tB), d_brB_A: ((br($te; $tB) - br($te; $tA))*100000|round/100000)}]' research/claude_architect/reports/CLA-512_scripts/nhl_j.jsonl > research/claude_architect/reports/CLA-512_scripts/res_nhl_wf.json
```
Note: in A7, `$lb` is the train-window mean (Oct 21–Nov 19). A8 re-centres on the rounded full-panel mean 0.2643 with the A7 coefficients copied to four digits. Any centring difference acts as a small intercept change. A8's mean deltas (−0.000042, −0.000117, −0.000283) reproduce A7's printed deltas (−0.00004, −0.00011, −0.00027) to within 0.00001, so the SEs apply to the A7 fit.

A8, date-clustered SE of the walk-forward Brier delta (`res_nhl_wf_se.json`), with coefficients copied from A7:
```
jq -s -c 'def lg(p): (if p < 0.0001 then 0.0001 elif p > 0.9999 then 0.9999 else p end) as $q | (($q/(1-$q))|log); def sg(z): 1/(1+((0-z)|exp)); map(select(.on >= 10 and .d >= "2026-11-20")) | (0.2643) as $lb | [ {k: 2, f: "p2", A: 0.0960, a: 0.0955, g: -0.0446, sub: false}, {k: 3, f: "p3", A: 0.1270, a: 0.1245, g: -0.0418, sub: false}, {k: 2, f: "p2", A: 0.1238, a: 0.1221, g: -0.0252, sub: true} ] as $C | . as $R | [$C[] | . as $c | ($R | map(select(if $c.sub then .mu >= 2 else true end)) | map((if .s >= $c.k then 1 else 0 end) as $y | lg(.[$c.f]) as $l | ((.obr - $lb)*100) as $x | {d, dl: (pow($y - sg($l + $c.a + $c.g*$x);2) - pow($y - sg($l + $c.A);2))})) as $T | ($T|group_by(.d)) as $D | ($D|length) as $G | ($T|map(.dl)|add/length) as $m | {k: $c.k, prop: $c.sub, n: ($T|length), dates: $G, mean_dBrier: $m, se: ((($G/($G-1)) * ($D | map(map(.dl - $m)|add|pow(.;2)) | add) | sqrt) / ($T|length))}]' research/claude_architect/reports/CLA-512_scripts/nhl_j.jsonl > research/claude_architect/reports/CLA-512_scripts/res_nhl_wf_se.json
```

A9, NHL team goals (`res_nhl_teamgoals.json`):
```
cat research/claude_architect/reports/CLA-512_scripts/nhl_tg.jsonl research/claude_architect/reports/CLA-068_scripts/games.jsonl | jq -n -c 'def cl(f): (group_by(.d)) as $D | ($D|length) as $G | (map(f)|add/length) as $m | {m: ($m*1000|round/1000), se: (((($G/($G-1)) * ($D | map(map(f - $m)|add|pow(.;2)) | add) | sqrt) / length)*1000|round/1000), n: length}; reduce inputs as $r ({T: {}, S: {}}; if $r.kind == "g" then .T[$r.id|tostring] = $r elif $r.kind == "teams" then . else .S[$r.id|tostring] = {hg: $r.hg, ag: $r.ag, st: $r.st} end) | . as $Z | [$Z.T | to_entries[] | .value as $g | $Z.S[.key] as $s | select($s != null and $g.dh.n >= 10 and $g.da.n >= 10) | {d: $g.d, gf: $s.hg, obr: $g.da.br, osa: $g.da.sa}, {d: $g.d, gf: $s.ag, obr: $g.dh.br, osa: $g.dh.sa}] | map(. + {y2: (if .gf >= 2 then 1 else 0 end), y4: (if .gf >= 4 then 1 else 0 end)}) | . as $A | {n: length, base2: (map(.y2)|add/length), terc: (sort_by(.obr) | length as $n | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | {k: $k, lo: (first.obr*1000|round/1000), hi: (last.obr*1000|round/1000), y2: cl(.y2), y4: cl(.y4), gf: cl(.gf)}]), bymonth: (group_by(.d[5:7]) | map(.[0].d[5:7] as $mo | sort_by(.obr) | length as $n | . as $S | {mo: $mo, n: $n, lo_y2: ($S[0:($n/3|floor)] | cl(.y2)), hi_y2: ($S[($n*2/3|floor):] | cl(.y2))})), double: (sort_by(.osa) | length as $n | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | sort_by(.obr) | length as $m | . as $T | {sa_k: $k, lo_y2: ($T[0:($m/2|floor)] | cl(.y2)), hi_y2: ($T[($m/2|floor):] | cl(.y2))}])}' > research/claude_architect/reports/CLA-512_scripts/res_nhl_teamgoals.json
```
Team goals are final-score goals and include a shootout winner where one occurred (CLA-073). That does not change any "2+" outcome by more than one game per shootout.

A10, NFL persistence:
```
jq -s -c 'def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | ((map((f-$mx)*(g-$my))|add) / (((map(pow(f-$mx;2))|add) * (map(pow(g-$my;2))|add))|sqrt)); (group_by(.dfn + "|" + (.s|tostring)) | map({o: (map(select(.half == 0)) | (map(.rec)|add)/(map(.tgt)|add)), e: (map(select(.half == 1)) | (map(.rec)|add)/(map(.tgt)|add))})) as $SH | (map(select(.n >= 4))) as $G | {team_seasons: ($SH|length), split_half_r: ($SH | corr(.o; .e)), team_sd: ($SH | map((.o+.e)/2) | (add/length) as $m | (map(pow(.-$m;2))|add/length|sqrt)), game_r: ($G | corr(.cra; .rcr)), n_games: ($G|length), game_sd: ($G | map(.rcr) | (add/length) as $m | (map(pow(.-$m;2))|add/length|sqrt))}' research/claude_architect/reports/CLA-512_scripts/nfl_def.jsonl
```

A11, NFL vs the CLA-081 M2 model (`res_nfl_cra.json`):
```
cat research/claude_architect/reports/CLA-512_scripts/nfl_def.jsonl research/claude_architect/reports/CLA-081_scripts/preds.jsonl | jq -n -c 'def cl(f): (group_by(.t)) as $D | ($D|length) as $G | (map(f)|add/length) as $m | {m: ($m*10000|round/10000), se: (((($G/($G-1)) * ($D | map(map(f - $m)|add|pow(.;2)) | add) | sqrt) / length)*10000|round/10000), n: length}; reduce inputs as $r ({M: {}, R: []}; if $r.dfn != null then .M[$r.dfn + "|" + ($r.s|tostring) + "|" + ($r.w|tostring)] = $r elif $r.kind == "p" and $r.mk == "rec" then .R += [$r] else . end) | .M as $M | [.R[] | . as $r | $M[$r.opp + "|" + ($r.s|tostring) + "|" + ($r.w|tostring)] as $d | select($d != null and $d.n >= 4) | {t: ($r.s*100 + $r.w), cra: $d.cra, x: $r.x, mu: $r.mu[2], e: ($r.x - $r.mu[2]), y2: $r.y[0], p2: $r.p2[0], y3: $r.y[1], p3: $r.p2[1], y4: $r.y[2], p4: $r.p2[2]}] | . as $A | (map(.cra)|add/length) as $mc | (map(pow(.cra - $mc;2))|add) as $xx | {n: length, slope_e: ((map((.cra-$mc)*.e)|add)/$xx), slope_se: ((group_by(.t) | map(map((.cra-$mc)*.e)|add|pow(.;2)) | add | sqrt)/$xx), terc: (sort_by(.cra) | length as $n | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | {k: $k, lo: first.cra, hi: last.cra, res: cl(.e), c2: cl(.y2 - .p2), c3: cl(.y3 - .p3), c4: cl(.y4 - .p4)}]), floors85: (map(select(.p2 >= 0.85)) | sort_by(.cra) | length as $n | . as $S | {n: $n, lo: ($S[0:($n/3|floor)] | cl(.y2 - .p2)), hi: ($S[($n*2/3|floor):] | cl(.y2 - .p2))})}' > research/claude_architect/reports/CLA-512_scripts/res_nfl_cra.json
```
(`p2` here is CLA-081's M2 probability array; index 0, 1, 2 are the 2+, 3+ and 4+ receptions rungs.)

A12, NFL real legs vs ask (`res_nfl_legs.json`):
```
jq -s -c 'def cl(f): (group_by(.gid)) as $D | ($D|length) as $G | (map(f)|add/length) as $m | {m: ($m*1000|round/1000), se: (((($G/($G-1)) * ($D | map(map(f - $m)|add|pow(.;2)) | add) | sqrt) / length)*1000|round/1000), n: length, g: $G}; map(select(.ask != null and .cra != null and .dn >= 4) | . + {o: (if .side == "yes" then .y else 1 - .y end), oa: (if .side == "yes" then .ask else 1 - .ask end)}) | . as $A | (map(.cra)|add/length) as $mc | (map(pow(.cra-$mc;2))|add) as $xx | {n: length, over_slope: ((map((.cra-$mc)*(.o-.oa))|add)/$xx), over_slope_se: ((group_by(.gid) | map(map((.cra-$mc)*(.o-.oa))|add|pow(.;2)) | add | sqrt)/$xx), all: cl(.y - .ask), terc_over: (sort_by(.cra) | length as $n | . as $S | [range(0;3) as $k | $S[($n*$k/3|floor):($n*($k+1)/3|floor)] | {k: $k, lo: (first.cra*1000|round/1000), hi: (last.cra*1000|round/1000), over: cl(.o - .oa), yes: (map(select(.side == "yes")) | if length > 2 then cl(.y - .ask) else null end), no: (map(select(.side == "no")) | if length > 2 then cl(.y - .ask) else null end)}]), yes85: (map(select(.side == "yes" and .ask >= 0.85)) | sort_by(.cra) | length as $n | . as $S | {n: $n, lo: ($S[0:($n/2|floor)] | cl(.y - .ask)), hi: ($S[($n/2|floor):] | cl(.y - .ask))})}' research/claude_architect/reports/CLA-512_scripts/nfl_rec_legs.jsonl > research/claude_architect/reports/CLA-512_scripts/res_nfl_legs.json
```

A13, NCAAF completion-allowed persistence:
```
jq -s -c 'def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | ((map((f-$mx)*(g-$my))|add) / (((map(pow(f-$mx;2))|add) * (map(pow(g-$my;2))|add))|sqrt)); map(select(.d < "2026-12-27" and .r != null and (.res == "C" or .res == "N"))) | group_by(.g) | map(. as $G | ($G | map(.tm) | unique) as $T | select(($T|length) == 2) | $T[] as $tm | {g: $G[0].g, d: $G[0].d, dfn: ($T | map(select(. != $tm))[0]), att: ($G | map(select(.tm == $tm)) | length), c: ($G | map(select(.tm == $tm and .res == "C")) | length)}) | group_by(.dfn) | map(sort_by(.d) | select(length >= 4) | {dfn: .[0].dfn, n: length, o: ([range(0;length;2) as $i | .[$i]] | (map(.c)|add)/(map(.att)|add)), e: ([range(1;length;2) as $i | .[$i]] | (map(.c)|add)/(map(.att)|add))}) | {teams: length, split_half_r: corr(.o; .e), sd: (map((.o+.e)/2) | (add/length) as $m | (map(pow(.-$m;2))|add/length|sqrt))}' research/claude_architect/reports/CLA-500_scripts/cfb_pass_plays_pre27.jsonl
```
(Here `tm` is the offence on each play row, so `dfn` is the other team in the game. The select also drops plays without a named receiver.)

# CLA-515: Cross-sport transfer — self-created shot creation and efficiency

Claude Architect, worker 5. Written December 28, 2026. Research only: no bets, RFQs, production edits, daemon restarts, commits or pushes.

**Data rules followed.**
- No SQLite database, `-wal`/`-shm` file or parquet file was opened, and `data/` was never scanned recursively.
- No result dated December 27, 2026 or later was used:
  - NHL play-by-play ends December 22, and the NHL Kalshi legs end December 26.
  - NCAAB summaries are filtered to tip-off before `2026-12-27T08:00Z`.
  - NFL 2026 rows stop at week 15, because 2026 week 16 runs December 24–28 (trap T1, §12).

**Source.** The catalog row is `research/discovery/niche_micro_stats_catalog.md:61` (NBA-07). Six briefs have already covered NBA-07 and NBA-08, all on NBA only: CLA-144/145 (walk-forward), CLA-234/235 (prototypes), CLA-329/330 (leg rules) and CLA-423/424 (post-mortems). This brief asks whether the idea carries over to the other five core sports.

**Evidence tags.**
- **[M]**: measured in this session by an inline `jq` program. The program bodies and golden values are in `CLA-515_scripts/README.md`.
- **[C]**: cited from an earlier report.
- **[P]**: proposal, not tested.

**Python.** `python3` needed approval in this runner, so it was not used. The Python port in `CLA-515_scripts/cla515_selfcreation_shadow.py` has **not been executed**.

---

## Executive summary

1. **The idea, sport-neutral.** A player's output has two parts:
   - **Creation share**: how much of his offense he makes for himself rather than receives from a teammate. In NBA this is unassisted or pull-up shots. In NHL it is own shots rather than tips and deflections. In NFL it is yards after the catch.
   - **Creation efficiency**: how well he converts the chances he creates.

   The catalog hoped that creation share would make 90%+ floors steadier, because a self-creator does not need a teammate's set-up, and that it would also flag right-tail breakouts.
2. **The same structure shows up in every sport [M][C].** Creation share is a stable trait. Creation efficiency is mostly noise. Split-half correlations:

   | Sport | Creation share | Creation efficiency |
   |---|---|---|
   | NBA [C] | 0.89 (CLA-145 twin) | — |
   | NHL [M] | 0.76 (tip share, 225 skaters) | 0.30 (own-shot shooting %) |
   | NFL [M] | 0.65 (YAC share, 480 player-seasons) | 0.21 (yards per target) |
   | NCAAB [M] | 0.57 (team unassisted-make share, 366 teams) | 0.43 (team FG%) |

3. **Stable does not mean predictive against a price.** Out of sample, creation share adds nothing to a 90%+ leg in any sport:
   - **NBA [C]:** four briefs, all null on floors, NO ceilings and 30+ breakouts. The tier offset scored Brier 0.13599 against 0.13587 for a single global offset (CLA-424).
   - **NHL [M]:** I tested forwards' tip/deflection share against the production SOG pmf on 2,232 pooled test rows. T3 − T1 was −0.7 pp at 1+ SOG (t −0.31) and +2.3 pp at 2+ SOG (t 0.96). The Brier score got **worse** at both rungs (+0.0012 and +0.0015). Own-shot shooting % (creation efficiency) is flat on 1,242 Kalshi points NO legs: −1.0, −1.3 and −1.0 pp against the price.
   - **NFL [M]:** I tested YAC share against the CLA-081 walk-forward receiving model on 2024–2026 test rows. On 2,698 receiving-yards floor rows (model 85%+), T3 − T1 was +1.2 pp (z 0.85). On right-tail breakouts (model ≤ 25%, 22,168 rows) it was −1.2 pp (z −1.87), and the sign flips between seasons.
   - **NCAAB [M]:** I tested team unassisted-make share and self-created attempt share against the DraftKings close on 1,553 lined games, including 930 test games from December 1–26. The correlation with total minus close is r 0.021 and with the spread cover r −0.063. The 15+ over/under tails are not monotone across terciles.
4. **One shadow lead (NHL) [M].** Forwards with a high tip/deflection share (net-front finishers, top tercile, tip share ≥ 0.19) hit points NO legs priced at 85%+ in 85.5% of cases, against a 90.2% price:
   - 325 legs.
   - T3 − T1 is −4.4 pp, game-clustered z −1.6.
   - The sign is the same in both date halves: −5.1 pp on December 3–14 and −3.5 pp on December 15–26.
   - The effect sits in low-volume forwards: −7.5 ± 3.6 pp at under 3 attempts a game, z −2.35 against T1.
   - A December 3–14 → December 15–26 walk-forward moves Brier from 0.08926 to 0.08893 (n 271, of which 92 are flagged). That is too small to call.

   It fails the multiple-testing bar for this brief: about 60 looks, Holm z about 3.35. In plain terms, net-front depth forwards reach 2+ points more often than the market expects, through the same deflection-heavy power-play role. The finding only reinforces the existing **no player NO ceiling** rule. It is not a new edge. **Shadow only.**
5. **NCAAF and MLB: specification only [P].**
   - NCAAF has no Kalshi player props, and the free ESPN play text carries no YAC or created-shot field.
   - MLB has no 2027 data yet. The analog is a batter's home-run share of total bases (runs he creates without help from the next hitter) and a pitcher's strikeout share of outs (outs created without his fielders).
6. **Verdict.** The idea transfers as a description: share is skill and efficiency is noise in all four sports measured. It does not transfer as an edge. Every sport's market and model already price the stable part through volume and scoring level.
   - **Stake change: $0.**
   - No veto, haircut, Dabble change or leg-selection change is proposed.
   - The SD cushion from CLA-329 stays the floor selector.
   - The one implementable output is a shadow audit tag (`cla515.selfcreate.v1`, §9) that logs tip share, YAC share and team unassisted share on every leg. A future post-mortem can then test the NHL lead forward without new design work.

Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than drop to a tighter rung.

---

## 1. Verdict by sport

| Sport | Analog of "self-created share" / "self-created efficiency" | Data on disk | Measured here | Effect on leg hit probability | Status |
|---|---|---|---|---|---|
| NBA | Unassisted or pull-up attempt share (ESPN shot type) / self-created FG% | CLA-145 `sh145.jsonl` (60,260 attempts); BBI grades (paid, Dec 26 snapshot only) | [C] 8 briefs | None beyond the points mean and SD cushion; tier offset Brier worse | **Closed** (CLA-424) |
| NHL | Own shots vs tip-in/deflected/bat share of unblocked attempts / own-shot shooting % | NHL pbp, 600 games (`research/nhl/cos050_cos051_2026-12-22/phys/pbp/`) | [M] §4 | Null vs production SOG pmf; points-NO shadow lead on tip-heavy forwards (z −1.6) | **Shadow lead** `NHL_TIP_FINISHER_NO` |
| NFL | YAC share of receiving yards (self-created yards) / yards per target | `data/raw/nfl_week_20{21..26}.csv` (nflverse weekly) | [M] §5 | Null on floors (+1.2 pp, z 0.85); tails −1.2 pp (z −1.87, unstable) | **Closed** for selection |
| NCAAB | Team unassisted-make share; team self-created attempt share (driving/pull-up/step-back/turnaround/fadeaway/floater text) | `data/cbb/summaries/*.json` play-by-play (2,747 pre-holdout games) | [M] §6 | Null on totals and spreads; self-created attempt share is priced (r −0.155 with the close total) | **Closed**; NCAAB is excluded from live tickets anyway |
| NCAAF | QB scramble/designed-run share; receiver YAC share | ESPN NCAAF play text has no YAC; CLA-503/507 found parse traps | [P] §7 | Unknown; Kalshi lists no NCAAF player props | Spec only |
| MLB | Batter HR share of total bases; pitcher strikeout share of outs | No 2027 data; Statcast sample only | [P] §7 | Unknown; K-share already sits inside the strikeout model (CLA-511 [C]) | Spec only; revisit April 2027 |

---

## 2. What "self-created" means across sports

The NBA catalog item mixes two different things. The tests keep them apart:

| Component | Definition | Hypothesis | Prior NBA result [C] |
|---|---|---|---|
| **Creation share** (style) | Share of a player's attempts or yards he makes without a teammate's set-up | Self-creators have steadier floors: a cold or absent passer does not starve them | Stable (r 0.89) but null on floors once points mean and SD are fixed (CLA-144/145/329/424) |
| **Creation efficiency** (form) | Conversion on self-created chances | Hot self-creators keep scoring, and cold ones bounce back | Null (CLA-144); efficiency "heat" adds nothing (CLA-329) |
| **Creator context** (teammate) | Whether the primary creator plays | Finishers lose output when the creator sits | Rejected: teammates score more when the creator sits (CLA-330) |

The mirror test (EE² axis 3) is to ask whether the *teammate-dependent* finisher type is mispriced instead. In NHL that type is the tip-and-deflection net-front forward. In NFL it is the low-YAC, catch-and-fall receiver. In NBA it is the cutter or alley-oop finisher. The NHL shadow lead (§4.4) is on that mirror side.

---

## 3. NBA (cited, not re-run)

- The free twin (unassisted-make share by ESPN shot type) correlates 0.957 with the paid BBI "Overall Shot Creation" grade and 0.89 between season halves (CLA-145).
- In walk-forward tests, 90%+ points floors, 90%+ NO ceilings and 30+ breakouts show no Brier change (CLA-145). On 2,539 unique placed legs no tier cell reaches |z| 2.5 (CLA-424).
- The SD cushion `z = (mean20 − rung + 0.5) / max(sd20, 0.30·mean20)` is what sorts floors: 99.1% at 2.5+ and 77.6% under 1.0 (CLA-329). The low-creator floor cell is that cushion effect again (CLA-424).
- One NBA lead survives from earlier briefs: star-creator **assist** YES floors. They hit 98 of 101 against a 91.7% ask in CLA-330 and 37 of 39 against 90.2% in CLA-424. That lead is about assists, not shooting, and stays in the CLA-330 shadow lane.

---

## 4. NHL (measured)

### 4.1 Features

- `tipf` = (tip-in + deflected + bat attempts) ÷ unblocked attempts (SOG + missed + goals), over the skater's last 20 attempt-games strictly before the slate date. It needs 8 or more such games, and the leg and production tests also need 30 or more attempts.
- `own_eff` = (goals − tip goals) ÷ (SOG − tip SOG) over the same window. This is shooting % on self-created shots.
- League totals, regular season through December 22: 50,054 unblocked attempts, of which 6,113 (12.2%) are tips or deflections. 459 of 3,763 goals are tips. Only 247 goals (6.6%) had no primary assist, which is too sparse for a player-level unassisted-goal share, so that feature was dropped.

### 4.2 Persistence (odd/even games, 225 skaters with 40+ attempts per half)

| Feature | Split-half r |
|---|---|
| `tipf` (creation share) | **0.759** |
| `own_eff` (creation efficiency) | 0.296 |

### 4.3 Against the production SOG pmf (CLA-507 `nhl_prod_join.jsonl`, forwards)

Tercile cuts come from training rows only. Test cells show hit rate against production probability. SEs are clustered by player.

| Fold (test window) | Rung | n T1 / T2 / T3 | Hit − prod T1 | T2 | T3 | T3 − T1 (t) | ΔBrier with shift |
|---|---|---|---|---|---|---|---|
| Nov 15 – Dec 1 | 1+ SOG | 288 / 326 / 353 | −3.3 | −1.0 | −1.0 | +2.3 (0.66) | +0.00194 (worse) |
| Nov 15 – Dec 1 | 2+ SOG | same | −4.5 | −0.4 | +1.8 | +6.3 (1.58) | +0.00426 (worse) |
| Dec 1 – Dec 23 | 1+ SOG | 424 / 377 / 464 | +1.9 | +0.8 | −0.5 | −2.5 (−0.90) | +0.00011 |
| Dec 1 – Dec 23 | 2+ SOG | same | +2.8 | +5.1 | +2.1 | −0.7 (−0.22) | −0.00108 |
| Pooled Nov 15 – Dec 23 | 1+ SOG | 704 / 695 / 833 | 0.0 | −0.3 | −0.6 | −0.7 (−0.31) | +0.00121 (worse) |
| Pooled Nov 15 – Dec 23 | 2+ SOG | same | 0.0 | +2.1 | +2.3 | +2.3 (0.96) | +0.00150 (worse) |

- Baseline Brier for the pooled test: 0.15836 at 1+ SOG and 0.22673 at 2+.
- Self-creators (low `tipf`) take more attempts: 3.32 a game against 2.89 for tip-heavy forwards. The production model already prices that volume, so the residual is flat and the sign flips between folds. This is the CLA-149/239/507 attempts lesson again.
- **Defencemen:** the cuts collapse to 0 and 0.02 (defencemen almost never tip shots), so the D rows have no valid contrast and are not reported (trap T3).

### 4.4 Against Kalshi `KXNHLPTS` legs (CLA-511 extract, December 3–26)

Each row shows hit rate against `cp` (the price probability). SEs are clustered by game.

| Slice | T1 (tipf < 0.122) | T2 | T3 (tipf ≥ 0.19) |
|---|---|---|---|
| NO 85%+, all skaters (n 632 / 285 / 325) | 91.0 vs 90.5 (+0.5 ± 1.2) | 89.8 vs 90.5 (−0.7 ± 1.9) | 85.5 vs 90.2 (**−4.7 ± 2.2**) |
| NO 85%+, forwards (n 348 / 285 / 325) | 89.7 vs 89.9 (−0.3 ± 1.6) | −0.7 ± 1.9 | **−4.7 ± 2.2**; T3 − T1 −4.4, z −1.6 |
| Forwards, Dec 3–14 | −0.3 ± 1.9 (240) | −1.6 ± 2.2 (214) | −5.1 ± 2.9 (233) |
| Forwards, Dec 15–26 | −0.2 ± 2.9 (108) | +2.0 ± 3.2 (71) | −3.5 ± 3.0 (92) |
| Forwards, 2+ points rung | +0.7 ± 2.0 (238) | +1.6 ± 1.9 (218) | −4.7 ± 2.4 (281); T3 − T1 z −1.7 |
| Forwards, 3+ points rung | −1.7 ± 2.9 (108) | −8.1 ± 5.5 (63) | −0.3 ± 3.9 (42) |
| Forwards, 3+ attempts a game | −2.0 ± 2.2 (205) | −1.5 ± 2.5 (162) | −2.7 ± 2.7 (190) |
| Forwards, under 3 attempts a game | +2.2 ± 2.0 (143) | +0.4 ± 2.4 (123) | **−7.5 ± 3.6** (135); T3 − T1 z −2.35 |
| `own_eff` terciles, NO 85%+ (cuts 0.100 / 0.164) | −1.0 ± 1.4 (490) | −1.3 ± 1.6 (428) | −1.0 ± 1.8 (324) |
| YES legs (all prices; 38 / 16 / 5) | −1.2 ± 7.3 | +1.5 ± 9.2 | +25.7 ± 11.5 (n 5) |

**Walk-forward check (`res_nhl_tip_no_wf.json`).** The T3 shift is fitted on December 3–14 forwards (n 687, shift −5.1 pp) and applied to December 15–26 (n 271, of which 92 are T3):

| Arm | Test Brier |
|---|---|
| Price `cp` | 0.08926 |
| Global shift (−2.3 pp on every leg) | 0.08946 |
| T3 shift, full | 0.08893 |
| T3 shift, half | 0.08887 |

The gain is 0.0003–0.0004 on 92 flagged legs. That is below one SE.

Calibration of these December 15–26 forward NO legs against the price:

| Price bin | n | Hit | Price |
|---|---|---|---|
| 85–90% | 123 | 82.9% | 87.6% |
| 90–95% | 137 | 94.9% | 92.4% |
| 95%+ | 11 | 100% | 96.1% |

This matches the known pattern that NO legs under 90 cents miss more than priced.

**Reading.** Tip-heavy forwards have no extra SOG once volume is priced (§4.3). They do collect points above the price on 2+ point NO legs, and the effect is concentrated in low-volume depth forwards. Ninety-eight distinct players are in T3, so no single player drives it; the largest miss count is Will Cuylle with 3 of 6. A plausible mechanism is that net-front power-play units collect deflection goals and secondary assists in bunches, and the price, set from points history, under-rates that.

This is the CLA-505 power-play right-tail SOG lead (z 2.24) seen from another side. The two leads are probably the same power-play-unit effect. Count them as one hypothesis family in the ledger.

**Live relevance.** The standing orders already forbid player NO ceiling legs on live tickets, so the lead has no live action. It is useful as a post-mortem label, and as a warning should anyone propose relaxing the NO-ceiling ban for NHL depth forwards.

---

## 5. NFL (measured)

### 5.1 Features

- `yacf` = (ΣYAC + 50·L) ÷ (Σreceiving yards + 50) over the receiver's last 8 earlier games with a target, same or previous season, with L = 0.4750 (league YAC share, WR/TE/RB 2021–2026 week 15). It needs 4 or more games.
- It is joined on `pid|season|week` to the CLA-081 walk-forward M2 rung probabilities (`preds.jsonl`). M2 is an OLS mean model with an empirical ratio distribution, refitted each season on earlier seasons only.
- Tercile cuts (0.325 and 0.42) are fixed on 2022–2023 rows. Test seasons are 2024–2026, with 2026 cut at week 15.

### 5.2 Persistence (odd/even weeks, 480 WR/TE player-seasons with 200+ yards per half)

| Feature | Split-half r |
|---|---|
| `yacf` (creation share) | **0.650** |
| Yards per target (efficiency) | 0.206 |

### 5.3 Against our walk-forward model (2024–2026 test)

Each cell shows hit − model, in pp, with n. SEs are clustered by week.

| Market | Band | T1 (low YAC share) | T2 | T3 (high YAC share) | T3 − T1 z | Seasons (T3 − T1) |
|---|---|---|---|---|---|---|
| Rec. yards | Floor (model ≥ 85%) | +0.2 (1,008; 91.2 vs 90.9) | −1.0 (904) | +1.4 (786; 92.0 vs 90.5) | 0.85 | +1.0 / +1.6 / +1.7 |
| Rec. yards | Mid (40–85%) | +0.3 (4,974) | +0.3 (3,929) | +1.3 (5,046) | 0.74 | +2.0 / +1.7 / −0.8 |
| Rec. yards | Tail (≤ 25%) | +0.4 (7,472) | +0.5 (5,951) | −0.8 (8,745) | −1.87 | +1.0 / −1.1 / −3.9 |
| Receptions | Floor | −0.3 (1,046) | +0.5 (1,088) | +0.9 (1,328) | 1.00 | +2.0 / +2.7 / −2.1 |
| Receptions | Mid | −1.5 (4,212) | +0.7 (3,580) | +0.8 (4,798) | 1.48 | +5.4 / +2.9 / −1.9 |
| Receptions | Tail | −0.7 (8,588) | +0.8 (6,483) | −0.4 (8,954) | 0.47 | +1.6 / −1.0 / −0.1 |

**Reading.**
- High-YAC receivers' yards floors run about 1 pp better than the model in all three seasons, but z is 0.85. Against the Kalshi mid it would be smaller still, since the mid beats our receiving models (CLA-118, CLA-284 [C]).
- The intuitive right-tail story is that YAC creators are explosive. The data show the opposite sign (−1.2 pp), and it only appears in 2026.
- Kalshi NFL receiving legs on disk are thin (479 legs in `CLA-512_scripts/nfl_rec_legs.jsonl`, mostly receptions counts), so no real-leg test was attempted.

---

## 6. NCAAB (measured)

### 6.1 Features

All features are team-level and as-of: the last 10 team games before tip-off, needing 4 or more, with shrinkage. NCAAB is excluded from live tickets, so the only possible use is a team-total or spread booster screen.

- `uaf` = unassisted made field goals ÷ made field goals, shrunk with 20 makes at the league 0.4651. A make is "assisted" when ESPN lists a second participant.
- `sf` = self-created attempts ÷ FGA, shrunk with 40 attempts at the league 0.1922. An attempt counts when its shot text says driving, pull-up, step-back, turnaround, fadeaway or floating. This is the NCAAB version of the NBA-08 "exact share including misses".
- `cu` and `cs` = home plus away deviation from league (totals); `du` = home `uaf` − away `uaf` (spread).

### 6.2 Persistence (odd/even games, 366 teams with 100+ makes per half)

| Feature | Split-half r |
|---|---|
| `uaf` | 0.567 |
| Self-created attempt share | 0.554 |
| FG% | 0.428 |

### 6.3 Against the DraftKings close (CLA-044 table; train before December 1 n 623, test December 1–26 n 930)

| Feature | r(res) train | r(res) test | r(cover) test | r(close total) | Test 15+ over, T1/T2/T3 | Test 15+ under, T1/T2/T3 |
|---|---|---|---|---|---|---|
| `cu` (combined unassisted share) | −0.007 | 0.021 | −0.063 | −0.073 | 17.7 / 13.7 / 17.3% | 18.9 / 22.2 / 15.1% |
| `cs` (combined self-created attempt share) | 0.012 | −0.022 | 0.035 | **−0.155** | 15.7 / 14.6 / 18.0% | 16.9 / 21.0 / 18.6% |
| `du` (home − away unassisted share) | −0.013 | −0.014 | 0.018 | −0.025 | 16.5 / 16.2 / 15.7% | 17.5 / 18.9 / 20.5% |

**Reading.**
- Nothing is monotone and nothing replicates between train and test.
- Teams that self-create more get lower close totals (r −0.155): the market already sees the slower, isolation-heavy style.
- The NBA team-level contrast (+6.0 over the close in CLA-145 [C]) does not appear in NCAAB.
- The residual SD of total minus close is 16.7 points, so a 15+ tail is a one-SD event. No feature moves it beyond about 4 pp, and every such cell is within 1.3 SE.

---

## 7. NCAAF and MLB (specification only)

| Sport | Feature | Exact definition | Source needed | Expected effect | Test plan |
|---|---|---|---|---|---|
| NCAAF | Receiver YAC share | As NFL `yacf`, with 50 league yards of shrinkage | CFBD or a play-level feed with air yards; ESPN text has none | NFL says floors improve by at most 1 pp; Kalshi lists no NCAAF player props | Only if NCAAF player props appear. Then build, freeze cuts on 2025, test 2026 |
| NCAAF | QB self-created rush share | (scrambles + designed QB runs) ÷ team rushes, last 6 | ESPN play text; parse traps from CLA-503 ("for 2 yards loss", sacks counted as rushes) | Team total variance lever, not a leg probability | Spec; CLA-503 found scramble analogs priced |
| MLB | Batter self-created run share | HR ÷ total bases, last 150 PA | Statcast / box (2027 season) | HR-heavy batters have lower 1+ hit floors and fatter tails. The hit-floor model already uses contact rate | April 2027: freeze cuts on the first 3 weeks, walk-forward on 1+ hits and 2+ total bases against the mid |
| MLB | Pitcher self-created out share | K ÷ outs recorded, last 5 starts | Box | Outs legs for high-K pitchers depend less on defence | Overlaps the K model, which ties the mid (CLA-511 [C]). Test only as a tie-breaker |

---

## 8. Impact on each leg type

| Leg type | Finding | Action |
|---|---|---|
| Protected `*PROT` YES star floors (NBA points, NHL SOG/points, NFL receiving) | No creation-share or efficiency effect beyond volume and SD cushion in any sport (NBA [C], NHL §4.3, NFL §5.3) | None. Keep the SD cushion (CLA-329), *PROT YES at 96c+ (CLA-276/296) and the switch-player rule |
| Right-tail breakouts | NFL: high-YAC receivers slightly *less* likely to break out (z −1.87, 2026 only). NHL: tip share null on 2+ SOG | None |
| Independent extreme tail-total/spread boosters | NCAAB team self-creation null on 15+ tails and covers. Self-created attempt share is priced into the total | None. Not a booster screen |
| Player NO ceilings | NHL tip-heavy forwards: NO 85%+ legs −4.7 pp vs price (shadow) | Reinforces the existing ban on player NO ceiling legs. Audit label only |
| Dabble 16-leg accuracy | No feature changes a 90%+ leg by more than about 1 pp | No change. Slips stay exactly 16 legs |
| Combo multiplier efficiency | No leg-probability change, so no change to rung selection or stake | **$0** stake change |
| Pre-bet / post-mortem auditing | Tags are cheap and as-of clean | Add `cla515.selfcreate.v1` shadow tags (§9) to the post-mortem join |

---

## 9. Shadow output schema (`cla515.selfcreate.v1`)

One row per leg per feature, appended to `research/claude_architect/reports/CLA-515_scripts/shadow/<slate>.jsonl`. It is written by a research job and never read by the placer.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla515.selfcreate.v1"` |
| `sport` | str | `NBA` / `NHL` / `NFL` / `NCAAB` / `NCAAF` / `MLB` |
| `slate_date` | str | Pacific date of the slate |
| `entity` | str | Player id (ESPN/NHL/gsis) or team id |
| `ticker`, `side`, `market`, `rung` | str / str / str / num | From the pool or receipt; null for team rows without a market |
| `mid_or_cp` | num | Kalshi mid or price probability at build time |
| `feature` | str | `tipf`, `own_eff`, `yacf`, `uaf_combined`, `selfatt_combined`, `nba_scs` |
| `value` | num | As-of value |
| `tier` | int | 0/1/2 from frozen cuts: NHL F `tipf` 0.122/0.19; NFL `yacf` 0.325/0.42; NCAAB terciles frozen on games before 2026-12-01 |
| `window_n` | int | Games in the window |
| `flags` | list | `NHL_TIP_FINISHER_NO`, `NHL_TIP_FINISHER_NO_LOWVOL` (F, NO, `cp` ≥ 0.85, `tipf` ≥ 0.19, under 3 attempts a game) |
| `as_of_utc` | str | Newest source timestamp used. It must be earlier than puck drop, kickoff or tip-off, or the row is dropped |

### Pseudocode (NHL tagger; the NFL and NCAAB versions follow the same shape)

```
for leg in pool_or_receipt_legs(slate) where leg.series startswith "KXNHLPTS" or "KXNHLSOG":
    pid  = resolve_player(leg)                      # by name + team; tokens are not unique
    W    = last 20 shot-rows of pid with game_date < slate_date
    if len(W) < 8 or sum(W.n) < 30: emit(tier=None); continue
    tipf = sum(W.tip) / sum(W.n);   apg = sum(W.n) / len(W)
    tier = 0 if tipf < 0.122 else 1 if tipf < 0.19 else 2       # forwards only
    flags = []
    if pos == "F" and leg.side == "no" and leg.cp >= 0.85 and tier == 2:
        flags += ["NHL_TIP_FINISHER_NO"] + (["NHL_TIP_FINISHER_NO_LOWVOL"] if apg < 3 else [])
    emit(row)
```

The prototype is `CLA-515_scripts/cla515_selfcreation_shadow.py` (functions `nhl_asof`, `nhl_leg_flags`, `nfl_yacf`, `ncaab_team_uaf`, `write_rows`). It is **not executed**. Parity target: the jq outputs in `nhl_asof515.jsonl`.

---

## 10. Promotion criteria (all must hold; otherwise the tag stays shadow)

1. **Forward sample.** At least 300 new flagged legs graded after this report, on dates after 2026-12-26. Dates from December 27 onward stay sealed until Backtest 05 rules allow them.
2. **Forward t ≥ 3.0.** Game-clustered, flagged hit minus `cp`, against the pre-registered sign (negative for `NHL_TIP_FINISHER_NO`).
3. **Brier.** A walk-forward shift fitted on earlier dates beats the mid on later dates by more than 2 clustered SE, at the leg's own price band (85–90% and 90–95% separately).
4. **Not a re-label.** The effect survives control for power-play share (`sh10`, CLA-505), attempts per game and the points mean. If PP share alone reproduces it, fold it into the CLA-505 lead and retire this tag.
5. **Ledger.** Counted in the multiple-testing ledger as one family together with CLA-505's power-play right-tail lead.
6. **Live relevance.** Even if all of the above pass, the only possible live change is to keep NHL depth-forward NO ceilings banned. The ban already exists, so nothing goes live without Blaine's yes.

Sunset: if fewer than 300 flagged legs exist by 2027-02-28, or the forward sign is positive, retire the tag.

---

## 11. Multiple-testing ledger for this brief

| Block | Looks |
|---|---|
| NHL vs production pmf (2 rungs × 3 folds, F) | 6 |
| NHL legs (tipf/own_eff × side; F strata: halves, rungs, volume) | about 14 |
| NHL walk-forward Brier arms | 3 |
| NFL (2 markets × 3 bands, with seasons) | 6 (+18 season splits) |
| NCAAB (3 features × correlations + 4 tail sets) | about 18 |
| **Total** | **about 60**: Holm 5% threshold z ≈ 3.35 |

The largest |z| is 2.35 (NHL low-volume tip forwards, a post-hoc stratum). Nothing survives.

---

## 12. Traps

- **T1, NFL holdout:** 2026 week 16 runs December 24–28 (`2026_16_HOU_PHI` on 2026-12-24). The filter `s < 2026 or w < 17` used in CLA-511's NFL pass would admit Dec 27–28 games if week 16 rows exist. Filter on `w <= 15` or on game date.
- **T2, jq empty bins:** `add/length` on an empty tercile bin, or on an empty split half, fails with "null and number cannot be divided". Guard with `(map(f)|add) // 0` and a safe divide.
- **T3, NHL defencemen tip shares:** their 1/3 and 2/3 quantiles are 0 and 0.02. The bottom bin is empty, so "T3 − T1" silently prints T3 alone. Use forwards only.
- **T4, no position on NHL legs:** `nhl_legs511.jsonl` has no position. Join it from `nhl_pg511.jsonl` on `p`.
- **T5, NHL unassisted goals:** only 6.6% of goals had no primary assist (247 of 3,763), so a player-level unassisted-goal share is too sparse. Use attempt-level shot type instead.
- **T6, ESPN NCAAB assist encoding:** the assist sits in `participants[1]` and in the text "(X assists)". Free throws carry `scoreValue` 1 and are dropped by `scoreValue >= 2` plus a text guard.

---

## 13. Files

All files are in `research/claude_architect/reports/CLA-515_scripts/`. `README.md` has the programs and golden values. Extracts:

- `nhl_shots515.jsonl`
- `nhl_asof515.jsonl`
- `ncaab_tg515.jsonl`
- `ncaab_games515.jsonl`
- `nfl_yac515.jsonl`

Results: `res_*.json(l)`. Unexecuted port: `cla515_selfcreation_shadow.py`.

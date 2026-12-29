# CLA-415: Failure-mode and post-mortem review — yards before contact (NFL-10)

Claude Architect, Worker 8. Written December 27, 2026, 9:37–10:10 PM PT. Research only: no bets, RFQs, production edits, daemon restarts, or commits. No SQLite database was opened.

All numbers come from inline `jq` passes run in this session. Python was refused in this runner, so the prototype in §10.4 has **not been executed**. Programs are saved in `research/claude_architect/reports/CLA-415_scripts/README.md`, and the outputs are in the same folder.

**Holdout seal.** Every ticket and leg used here has a ticker date token of 26DEC26 or earlier. The panel drops 2026 games dated December 27 or later before any outcome is read. Nothing from the December 27–28 Week 16 games or later was opened.

---

## 0. Verdict

1. **Yards before contact did not cause the losses on our real rushing tickets.** We have 84 graded Kalshi tickets with at least one rushing leg (October 4 to December 26). They carried 3,589 graded legs and had 582 misses. Rushing legs account for 82 of those misses (14%). Only 1 ticket lost to rushing misses alone. Removing every rushing leg that a yards-before-contact (YBC) proxy flags would have saved **0 of 84 tickets** under every flag definition tested (R1, R2, R10, R11).

2. **The rushing failures that cost tickets are already banned by standing rules:**
   - **Player NO ceilings.** Rushing NO legs hit 77.8% against a mean ask of 85.5c (72 unique legs, gap −9.3 ± 5.7 pp, game-clustered). On November 29 alone, 11 of 37 rushing NO legs missed.
   - **Standard-series YES legs instead of `*PROT`.** Standard YES legs hit 68.7% (83 legs); Protected YES legs hit 89.5% (19).
   - **Mid-ladder YES rungs (40+ yards) used as if they were floors.** These hit 69% (55 legs).

   Those three rules cover 31, 47 and 19 rushing misses respectively. The first two are disjoint and together cover 78 of the 82. Of the third rule's 19 misses, 18 fall inside the second; the remaining one is James Cook's Protected 60+ leg.

3. **The YBC proxy adds one veto, and it points the other way from the brief's framing.** A NO ceiling on a back who is rarely stuffed is the worst rushing cell. That means an as-of stuff rate under 15%, which is the stand-in for good yards before contact. These legs hit 74.1% against an 87.0c ask (27 legs, −12.9 ± 9.7 pp). NO ceilings on frequently stuffed backs (20% or more) hit 12 of 12.
   - It is the same mechanism as the floor-side signal: backs who get past the line break ceilings.
   - It is underpowered (z ≈ −1.3).
   - Standing orders already forbid these legs, so it matters only if that rule is ever relaxed.

4. **The floor-side YBC flag is real in the panel but too small to promote.** On 1,462 back-games where the model rated a rushing floor at 85%+ (2022–2026):
   - Low-efficiency underdogs hit 83.8% against 90.0% rated (111 legs). Efficient favourites (the NN cell) hit 93.1% (802).
   - In 2026, an as-of stuff rate of 20%+ hit 81.8% (33 legs), against 97.9% under 15% (96 legs).
   - A strictly chronological walk-forward does not move Brier reliably. Season-level cell shifts change it by −0.00002 pooled. A within-2026 weekly stuff-rate shift changes it by −0.0017 ± 0.0015 (z 1.1).
   - In the weeks we actually bet, flagged floors hit 89.3% against 88.8% rated (28 legs), so swapping them out would have gained little.

5. **Recommendation:**
   - Keep NFL-10 **shadow-only**, as a switch-player ranking input for rushing floors (§10).
   - Hard-enforce the three existing rules above in the pre-bet audit; they would have removed most rushing misses.
   - The forward test needs about 190 flagged floor legs to reach t = 3. That will not happen before the 2026 regular season ends.

---

## 1. Sources, seals and joins

| Input | Rows used | Notes |
|---|---|---|
| `data/real_kalshi_combos.jsonl` `leg_grades` rows, via `CLA-407_scripts/nfl_tickets_dedup.jsonl` | 84 tickets with a `KXNFLRSHYDS*` leg; 3,608 ticket-leg rows (3,589 graded) | Seal on ticker date token (`maxd < 261227`), not `slate_date` (CLA-396 trap) |
| `CLA-321_scripts/kx_rush_graded_legs.jsonl` | 174 unique rushing leg-sides, 151 matched to a back | Join key `ticker|side`; adds as-of `nx`, stuff rate `st`, spread `fav`, model rung p `pm`, yards `x`, team result |
| `CLA-321_scripts/rpg.jsonl` | 5,182 back-games 2022–2026 → 1,462 floor legs | CLA-081 M2 rung probabilities; `nx` = yards per non-explosive carry over the last 8 same-season games (30+ carries); `st` = as-of 2026 play-level stuff rate (CLA-136/226) |
| `CLA-407_scripts/fills_slim.jsonl`, `order_times.jsonl` | 115 fills, UUIDv7 order times | Placement time = order-id milliseconds (within 58 s of the fill time on 56 tickets, per CLA-407) |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | 272 2026 games → `kickoffs_2026.jsonl` | Kickoff UTC = ET + 5 h |
| `CLA-088_scripts/legs_u.jsonl` | 5 Dabble rushing legs | Graded Dabble table |

**What "yards before contact" means here.** True PFR yards before contact (`advstats_week_rush`) is still not in the repo (CLA-226). The PFF snapshot has no rushing-player file. Two stand-ins are used:

- **`nx`**: yards per non-explosive carry, which strips out 10+ yard runs. It is low when a back is hit near the line. The frozen cuts are 3.31 and 3.83 yards, the 2022–2025 terciles (CLA-321).
- **`st`**: the share of carries for zero or negative yards, as of the game (2026 only, from play-level tables). Correlation with `nx` is −0.565 (CLA-321).

Cells: `L` = low `nx`, `D` = underdog by 3.5+ points; `N` marks the absence of each. For example, NN = not low-efficiency and not a 3.5-point underdog.

**Timing of the 296 rushing ticket-legs.** 236 were placed pre-game, 29 in play, and 31 have unknown timing. By series, 258 are standard `KXNFLRSHYDS` and 38 are `KXNFLRSHYDSPROT`.

---

## 2. Ticket failure anatomy (84 tickets)

| Misses per ticket | 0 | 1 | 2 | 3 | 4 | 5–9 | 10+ |
|---|---|---|---|---|---|---|---|
| Tickets | 2 | 4 | 4 | 1 | 8 | 46 | 19 |

- **Size.** Median 36 legs per ticket; 3,589 graded legs and 582 misses in total.
- **Winners.** The 2 winning tickets were both November 22, 22-leg tickets. Their rushing legs were all NO ceilings (Henry 120, Tuten 140, Hampton 130, Pollard 150; Johnson 130, Coleman 120, Davis 60, Swift 130), and all hit.
- **Rushing misses.** 296 rushing ticket-legs produced 82 misses (27.7% miss rate, against 16.2% for all legs). 45 tickets had at least one rushing miss.
- **Rushing as the deciding factor.** Only 1 ticket had rushing misses as its only misses. 3 tickets had at most 2 misses including a rushing one.
- **Stakes.** Only 17 of the 84 tickets have a recorded stake, totalling $83.16. Many are `untracked_…` or have no tag. Dollar impacts below are therefore stated per ticket where known.

**Reading.** As in CLA-407, these tickets lost from breadth: 65 of 84 had five or more misses. No single-topic leg rule can rescue a 36-leg ticket with nine misses. The useful question is which leg classes are mispriced against their ask, because those are what a smaller, better ticket would drop.

---

## 3. Real-leg calibration by YBC-proxy cell (unique leg-sides)

These are 174 unique `ticker|side` pairs, de-duplicated across tickets. "Gap" is hit rate minus ask, on legs with an ask, with a game-clustered standard error. Brier is computed against the ask.

### 3.1 Overall and by side

| Group | Legs | Hit | With ask | Mean ask | Gap (pp) | SE | Brier (ask) |
|---|---|---|---|---|---|---|---|
| All rushing | 174 | 74.7% | 110 | 83.1 | −5.0 | 4.1 | 0.1633 |
| NO ceilings | 72 | 77.8% | 67 | 85.5 | **−9.3** | 5.7 | 0.1756 |
| YES | 102 | 72.5% | 43 | 79.5 | +1.9 | 6.2 | 0.1441 |
| YES `*PROT` | 19 | 89.5% | 9 | 85.1 | +14.9 | 2.3 | 0.0299 |
| YES standard | 83 | 68.7% | 34 | 78.1 | −1.6 | 7.6 | 0.1743 |

### 3.2 NO ceilings by YBC proxy (the two-sided finding)

| Stuff rate (as of the game) | Legs | Hit | Mean ask | Gap | SE |
|---|---|---|---|---|---|
| < 15% (good YBC) | 27 | 74.1% | 87.0 | **−12.9** | 9.7 |
| 15–20% | 23 | 73.9% | 85.6 | −15.6 | 10.5 |
| ≥ 20% (stuffed often) | 12 | 100% | 81.2 | +18.8 | (all hit) |

| `nx` bucket | Legs | Hit | Mean ask | Gap | SE |
|---|---|---|---|---|---|
| high (≥ 3.83) | 6 | 50.0% | 83.0 | −33.0 | 21.4 |
| mid | 26 | 88.5% | 88.8 | −1.3 | 8.5 |
| low (< 3.31) | 30 | 76.7% | 83.0 | −8.0 | 12.1 |

**Reading.** Ceilings on backs who reach the second level break more often than their price says. This is the same mechanism as the floor-side YBC effect, seen from the other side. The evidence is thin:

- The ≥ 20% bucket is 12 legs, and its "all hit" result gives no usable standard error.
- Two November 29 breakers, Jonathan Taylor (19.1%, 133 yards) and Omarion Hampton (18.8%, 100 yards), sat just under the 20% cut. The cut is therefore fragile.
- The `nx` buckets do not order monotonically.

Treat this as a descriptive veto, not a model.

### 3.3 YES legs by proxy, spread, timing and rung

| Group | Legs | Hit | With ask | Mean ask | Gap |
|---|---|---|---|---|---|
| eff high | 25 | 68.0% | 5 | 81.0 | −21.0 ± 19.1 |
| eff mid | 38 | 73.7% | 17 | 76.2 | +6.1 ± 8.1 |
| eff low | 21 | 71.4% | 11 | 80.0 | +10.9 ± 9.7 |
| stuff < 15% | 33 | 66.7% | 10 | 76.5 | +3.5 |
| stuff 15–20% | 35 | 77.1% | 16 | 81.2 | +0.1 |
| stuff ≥ 20% | 16 | 68.8% | 7 | 73.9 | +11.9 |
| pre-game | 55 | 61.8% | 25 | 77.9 | −1.9 ± 9.7 |
| in-play | 21 | 85.7% | 18 | 81.8 | +7.1 ± 6.5 |
| rung ≤ 15 | 20 | 75.0% | 14 | 77.1 | — |
| rung 20–30 | 27 | 77.8% | 17 | 83.4 | — |
| rung 40–50 | 29 | 72.4% | 6 | 82.0 | — |
| rung 60+ | 26 | 65.4% | 6 | 72.0 | — |

**Reading.**

- On real YES legs the YBC proxy does not separate outcomes. These legs are mostly mid-ladder rungs, not floors. The model probability averages 65% (CLA-321), and the YBC effect is a floor effect (§5).
- The "eff high" YES misses are McCaffrey 60/70, Kyren Williams 50/60, Walker 70 and Irving 50. These are median-area rungs, where efficiency does not matter.
- Only 13 rushing YES legs had an ask of 85c or more (12 hit, per CLA-321).
- Kalshi lists rungs at 10 and 15 yards, but those carried 77c asks and hit 75%. They were backups and quarterbacks, not star floors.

### 3.4 NO ceilings by date (concentration)

| Date | NO legs | Misses |
|---|---|---|
| Nov 15 | 4 | 0 |
| Nov 22 | 14 | 0 |
| Nov 25 | 1 | 1 |
| Nov 27 | 2 | 0 |
| **Nov 29** | **37** | **11** |
| Dec 21 | 10 | 2 |
| Dec 25 | 4 | 2 |

Eleven of 16 NO misses came on one Sunday. On that day several feature backs broke 100 yards: Bijan Robinson 151, Taylor 133, Stevenson 109, Hampton 100. Spreading NO ceilings across slates hides this kind of slate-wide co-movement.

---

## 4. Two-sided ticket counterfactuals

Each rule removes the matching graded legs from every ticket it touches:

- **Missed legs avoided** = `misses_rm`.
- **Passed winners created** = `hits_rm`, the legs that would have been passed over even though they hit.
- **Saved** = the ticket's misses were all removed.
- **Multiplier cost** = the product of 1/ask over the removed legs that had an ask (median across touched tickets).

| Rule | Tickets | Legs removed | Misses avoided | Passed winners | Removed-leg hit rate | Saved | One miss from saved | Median multiplier cost |
|---|---|---|---|---|---|---|---|---|
| R0 all rushing legs | 84 | 296 | 82 | 214 | 72.3% | 1 | 5 | 1.23× |
| R1 YES on low-`nx` back | 21 | 41 | 13 | 28 | 68.3% | 0 | 1 | 1.56× |
| R2 YES in LD cell | 17 | 18 | 2 | 16 | 88.9% | 0 | 1 | 1.20× |
| R3 YES on 3.5+ underdog | 24 | 39 | 9 | 30 | 76.9% | 0 | 2 | 1.20× |
| R4 YES on standard (non-PROT) series | 38 | 141 | 47 | 94 | 66.7% | 1 | 2 | 1.23× |
| R5 rushing NO ceilings | 37 | 117 | 31 | 86 | 73.5% | 0 | 5 | 1.42× |
| R6 in-play rushing | 14 | 29 | 5 | 24 | 82.8% | 0 | 1 | 1.18× |
| R7 YES rung ≥ 40 | 36 | 76 | 19 | 57 | 75.0% | 0 | 1 | 1.02× |
| R8 YES ask < 85c | 25 | 69 | 23 | 46 | 66.7% | 0 | 3 | 1.82× |
| R9 PROT YES ask < 96c | 9 | 12 | 0 | 12 | 100% | 0 | 0 | 1.18× |
| R10 YES, stuff ≥ 20% | 23 | 28 | 13 | 15 | 53.6% | 0 | 1 | 1.27× |
| R11 YES, low `nx` or 3.5+ dog | 27 | 65 | 21 | 44 | 67.7% | 0 | 2 | 1.28× |
| R12 NO on high-`nx` back | 13 | 13 | 6 | 7 | 53.8% | 0 | 1 | 1.20× |
| R15 NO, stuff < 15% | 31 | 43 | 12 | 31 | 72.1% | 0 | 5 | 1.20× |
| R16 NO, stuff < 20% | 37 | 101 | 31 | 70 | 69.3% | 0 | 5 | 1.42× |
| R13 *context:* all player NO legs, every sport | 45 | 1,392 | 164 | 1,228 | 88.2% | **18** | 7 | **42.9×** |
| R14 *context:* R13 plus R4 | 72 | 1,533 | 211 | 1,322 | 86.2% | 20 | 6 | 6.14× |

Counts are ticket-legs, so a leg on several tickets counts once per ticket.

**Reading.**

- **No YBC rule saves a ticket.** R10 (stuffed backs) has the lowest removed-leg hit rate of any rushing rule, at 53.6% on 28 ticket-legs. As unique legs, that is 11 of 16 hitting against a 73.9c ask (§3.3). The ticket-leg figure is driven by one leg copied onto 8 tickets: Jeremiyah Love 25+ at 79c on November 1. Love had a stuff rate of 23.9%, was a 7-point underdog and ran for 23 yards. **This is the one real rushing floor the YBC veto would have caught.** The 3.5-point-underdog rule (R3) also catches it. None of those 8 tickets would have been saved, because each had other misses. The other misses in R10 are mid-ladder rungs: Gibbs 90 and 100, Henry 50, Jeanty 50.
- **R4 and R5 together remove 78 of the 82 rushing misses.** The two sets are disjoint (YES and NO legs), and both are rules we already have. The other 4 misses are Protected YES ticket-legs on two markets: Jayden Daniels 10+ (on 3 tickets, in play on December 26) and James Cook 60+.
- **R13 is the dominant post-mortem fact on these tickets, and it is not specific to rushing.** Removing player NO legs would have left 18 tickets clean, but at a 42.9× median multiplier cost. These tickets were built out of NO ceilings, so removing them guts the ticket. The fix is to build from YES floors, not to subtract.
- Of R13's 18 saved tickets, 2 have recorded stakes ($2.30 and $2.33). Their payout cannot be computed because the multiplier is not on file.

### 4.1 Passed winners on the swap side (panel, same 2026 weeks we bet)

If a flagged back's floor had been switched for another back's floor in the same week, the alternatives would have hit as follows. These are 2026 floor legs in weeks 5, 7–9, 11–13, 15 and 16 before December 27:

| Candidate pool | Legs | Hit | Mean model p |
|---|---|---|---|
| NN cell and stuff < 20% (switch target) | 69 | 95.7% | 89.7 |
| Flagged (LD or stuff ≥ 20%) | 28 | 89.3% | 88.8 |
| Everything else | 37 | 94.6% | 89.7 |

In the weeks we bet, flagged floors were roughly at their rating (89.3% against 88.8%). The panel-wide gap sits in weeks 3, 4 and 12. Switching would have gained about 6 pp per switched leg, roughly a 1.07× ticket-probability ratio per switch, at no multiplier cost if the ask is similar. That is worthwhile as a tiebreaker, not as a veto.

### 4.2 Same-team script coupling on real tickets

Six unique pairs combined a back's YES rushing leg with the same team's moneyline or spread YES leg on one ticket:

- 3 both hit.
- 2 both missed.
- 1 had the rushing leg miss while the team leg hit.
- None had the team leg miss while the rushing leg hit.

In the panel, floors hit 95.0% when the back's team won (795 legs) and 85.2% when it lost (667). A rushing floor is a team-script leg (CLA-321: residual correlation with team win +0.14, and +0.27 for low-efficiency backs). Stacking it with that team's win doubles the same bet.

---

## 5. Panel walk-forward: does the YBC flag improve hit probability?

**Floor legs.** For each back-game, take the tightest CLA-081 M2 rung rated 0.85 or higher. This gives 1,462 legs: 322, 282, 306, 311 and 241 for 2022–2026, with 2026 cut at December 26. Most are the 25-yard rung (1,299 of 1,462).

### 5.1 Hit rate and calibration by season and cell

| Season | Legs | Hit | Mean p |
|---|---|---|---|
| 2022 | 322 | 88.5% | 90.5 |
| 2023 | 282 | 91.1% | 89.5 |
| 2024 | 306 | 89.5% | 90.3 |
| 2025 | 311 | 91.0% | 90.0 |
| 2026 | 241 | 92.9% | 89.8 |

| Cell | Legs, all seasons | Hit | Mean p | Gap | 2026 legs | 2026 hit | 2026 gap |
|---|---|---|---|---|---|---|---|
| LD | 111 | 83.8% | 90.0 | −6.2 | 22 | 81.8% | −7.8 |
| LN | 313 | 89.1% | 89.7 | −0.6 | 38 | 89.5% | −0.2 |
| ND | 236 | 86.4% | 90.1 | −3.6 | 48 | 91.7% | +1.7 |
| NN | 802 | 93.1% | 90.2 | +3.0 | 133 | 96.2% | +6.5 |

The LD gap by season is +3.1 (15 legs), +2.7 (28), −12.3 (24), −15.6 (22) and −7.8 (22). The sign flipped after 2023, which is why an expanding-window shift is unstable.

### 5.2 Brier change from cell shifts, chronological season folds

The train set is all seasons before the test season. The shift is the mean of (y − p) per cell, unshrunk, with p clamped to 0.01–0.995. Standard errors are clustered by week.

| Variant | 2023 | 2024 | 2025 | 2026 | Pooled ΔBrier |
|---|---|---|---|---|---|
| One global shift | +0.00102 | −0.00004 | +0.00011 | +0.00006 | +0.00028 |
| `nx` bucket | +0.00133 | −0.00044 | +0.00003 | +0.00103 | +0.00044 |
| Spread bucket | +0.00121 | −0.00110 | −0.00087 | −0.00021 | −0.00028 |
| LD/LN/ND/NN cell | +0.00040 | +0.00034 | 0.00000 | −0.00100 ± 0.00129 | −0.00002 |

Raw Brier by test season was 0.0823, 0.0938, 0.0823 and 0.0672.

This is weaker than CLA-321's −0.0011 ± 0.0004 at the 85% floor. CLA-321 shrank each shift by n + 50, clamped at 0.5, recut the terciles per fold and tested 2024–2026 only. The difference is a method choice, so both are recorded in the ledger (§11). Under the plainer version the efficiency flag does not improve calibration out of sample.

### 5.3 Stuff rate within 2026, weekly walk-forward

The test weeks are 6–16, cut at December 26. For each test week, the shift per stuff bucket is estimated from earlier 2026 weeks only, shrunk by n + 20, and p is clamped to 0.5–0.995.

| Bucket | Legs | Players | Hit | Model p | Adjusted p |
|---|---|---|---|---|---|
| clean (< 15%) | 76 | 21 | 97.4% | 89.6 | 95.7 |
| mid (15–20%) | 70 | 21 | 90.0% | 89.8 | 88.9 |
| veto (≥ 20%) | 18 | 9 | 83.3% | 88.6 | 84.0 |

- Brier moves from 0.0691 to 0.0674, a change of −0.00173. The standard error is ±0.00151 clustered by week and ±0.00147 clustered by player.
- The direction is right and the signal is real, but z ≈ 1.1 to 1.2 is far from the 3.0 promotion bar.
- Over all of 2026 (no walk-forward), stuff ≥ 20% hit 81.8% (33 legs) and stuff < 15% hit 97.9% (96).

### 5.4 Power

Detecting a 7-point gap at a 0.88 hit rate with t = 3 needs n ≈ 0.88 × 0.12 / (0.07/3)² ≈ **194 flagged floor legs**. The 2026 panel produces about 3 flagged floors per week (28 across 9 bet weeks). This cannot be promoted on 2026 regular-season data. It needs either the 2027 season or a true PFR yards-before-contact feed with more history.

---

## 6. Near-miss case files (tickets with two misses or fewer)

| Ticket (tail) | Date | Legs | Misses | Rushing angle | Would a YBC rule have helped? |
|---|---|---|---|---|---|
| `…G42UWZMCR` `D25W4_35`, $2.33 stake | Dec 25 | 35 | Emanuel Wilson rushing **NO 90+** at 87c (ran 113); D. Jones rebound NO 8+ at 85c | Wilson: mid `nx` 3.59, stuff 13.2% (clean), 3.5-point favourite | Yes, through the two-sided veto (NO on a clean-stuff back), but both misses are player NO ceilings that the standing order already bans |
| `…WVSQVM7KR` `D25W4_35_PROT` | Dec 25 | 35 | Same two legs | Same | Same |
| `…T4QS7IKLL` | Nov 22 | 21 | **Sole miss:** Kyle Monangai rushing YES 20+ at 86c, standard series (18 yards) | High `nx`, stuff 13%, favourite | No. A clean, efficient back in a committee. The fixes are `*PROT` (R4) and a volume gate, not YBC |
| `…MH527OO6A` | Nov 15 | 56 | Sole miss: a receiving NO 150 at 97c | Four rushing NO ceilings all hit | No (not rushing) |
| `…OZNSAADYJ` | Nov 29 | 21 | Sole miss: an NHL points NO | One rushing NO hit | No |
| `…YNQOL6IAY` | Nov 29 | 45 | Sole miss: an NBA rebounds YES at 61c | Six standard-series rushing YES legs all hit (Vidal 15, Hampton 60, Stevenson 25, McCaffrey 30, Tallgeier 40, Ekeler 10), including three low-`nx` backs | A YBC veto would have removed three winners (passed winners) |
| `…DM3AYEOGT` | Nov 29 | 47 | Two NHL points NO | Six rushing NO hit on the day 11 others missed | No |

**What the case files show.** The closest real losses with a rushing component are both player NO ceilings. The one rushing YES that decided a ticket was a standard-series leg on a committee back whom the YBC proxy rates as clean. Ticket `…YNQOL6IAY` is the passed-winner warning: a strict low-`nx` veto would have removed three hitting floors and gained nothing.

---

## 7. Dabble

The graded Dabble table (`CLA-088_scripts/legs_u.jsonl`) has 5 rushing-yards legs, all "less" (Unders):

- November 1, NFL: Blake Corum less 47.5 lost (73 yards); Saquon Barkley less 55.5 won (30).
- November 26: two college backs and one NFL quarterback, all ungraded (no box score).

There is no rushing "more" leg anywhere in the graded Dabble history, so no Dabble 16-leg accuracy finding is possible for NFL-10. The proposed Dabble use (§10.3) is a selection rule for rushing "more" floors only, consistent with the Kalshi side, and it stays in shadow.

---

## 8. Fixes that would have raised ticket hit rates, ranked by measured impact

| # | Fix | Status | Rushing misses removed on these 84 tickets | Passed winners | Evidence |
|---|---|---|---|---|---|
| F1 | No player NO ceilings on rushing (and, as context, any player prop) | Standing order; **enforce in the pre-bet audit** | 31 (R5) | 86 | −9.3 ± 5.7 pp against ask (72 legs); 11 misses on one slate |
| F2 | Rushing YES only on `KXNFLRSHYDSPROT` | Standing order; **enforce** | 47 (R4) | 94 | Standard YES 68.7% (83 legs) against PROT 89.5% (19) |
| F3 | Rushing YES only at floor rungs (rung ≤ the back's model 85% rung, which is almost always 25) | New lint; no promotion needed because it only removes legs | 19 (R7) | 57 | 40+ rungs hit 69% (55 legs); multiplier cost 1.02× |
| F4 | Two-sided YBC veto: if F1 is ever relaxed, never take a NO ceiling on a back with stuff < 15% or `nx` ≥ 3.83 | Shadow | 12–18 (R15/R12) | 31–38 | −12.9 ± 9.7 pp (27 legs); thin |
| F5 | YBC switch-player tiebreaker on floors: LD cell or stuff ≥ 20% → prefer an NN-clean back at a similar ask | Shadow | 0 saved; about 6 pp per switched leg in the panel | — | 95.7% against 89.3% in bet weeks; walk-forward Brier change −0.0017 ± 0.0015 |
| F6 | Script coupling: count a back's floor as a team-win leg; do not add his team's moneyline YES as an independent leg | Lint (exposure) | 2 co-misses out of 6 pairs | — | Panel 95.0% (win) against 85.2% (loss) |
| F7 | Slate cap on same-direction rushing legs: at most 3 rushing NO ceilings per Sunday across all tickets (moot while F1 holds) | Lint | — | — | Nov 29: 11 of 37 missed together |

The fixes that moved tickets (F1–F3) are rules we already have or pure removals. The YBC-specific items (F4, F5) are real but small and stay in shadow.

---

## 9. Exact feature definitions

All features are computed strictly from games before the leg's kickoff.

| Feature | Definition | Minimum data | Source |
|---|---|---|---|
| `nx8` | Over the back's last 8 same-season games, rushing yards minus 10 × (10–19-yard runs) minus 20 × (20+ yard runs), divided by max(carries − 10+ runs, 1). This caps each explosive run at 10 or 20 yards, then averages over non-explosive carries. | 30+ carries in the window, else `thin` | `wk_rb_2020_2026.jsonl` (weekly `rushing_10`, `rushing_20`) |
| `stuff_rate` | Season-to-date carries gaining ≤ 0 yards ÷ carries, from play text | 30+ season carries (`cc`) | `CLA-226_scripts/ref_pl_pbp26.jsonl` (`pl_stuff`) |
| `eff_bucket` | `low` if `nx8` < 3.31; `mid` if < 3.83; `high` otherwise; `thin` if missing | — | Cuts frozen from 2022–2025 terciles |
| `dog35` | Team spread ≤ −3.5 (the back's team is the underdog) | Closing line, or the latest pre-bet line | `fav` in panel/feed |
| `cell` | `L` if `eff_bucket` is low, else `N`; then `D` if `dog35`, else `N` | — | — |
| `ybc_tier` | `veto` if `stuff_rate` ≥ 0.20 or `cell` = LD; `clean` if `stuff_rate` < 0.15 and `cell` = NN; `mid` otherwise | — | — |
| `floor_rung` | The highest listed rung whose model probability is ≥ 0.85 | — | CLA-081 M2 or the production ladder |

Thresholds are fixed. Do not re-fit them on forward data, because that would count as a new version in the ledger.

---

## 10. Implementable output

### 10.1 Pre-bet audit lint (removals only, runs on any ticket JSON)

```
for leg in ticket.legs:
    if leg.series startswith "KXNFLRSHYDS":
        player_leg = True
        if leg.side == "no":
            BLOCK("R5_player_no_ceiling")                    # F1, standing order
        if leg.side == "yes" and not leg.series.endswith("PROT"):
            BLOCK("R4_rush_yes_not_prot")                    # F2, standing order
        if leg.side == "yes" and leg.threshold > floor_rung(leg.player):
            WARN("R7_rush_yes_above_floor_rung")             # F3
        if leg.side == "yes" and same_ticket_has(team_ml_yes(leg.team)):
            WARN("F6_script_double_count")
    if count_rush_no_ceilings_on_slate(all_open_tickets) > 3:
        WARN("F7_slate_rush_no_concentration")
```

`BLOCK` means the audit refuses the ticket; it does not drop the leg silently. It never changes the stake: `stake_change_usd = 0`.

### 10.2 Shadow ranking (YBC tiebreaker, F5)

```
for back in candidate_rushing_floors:           # PROT YES, rung = floor_rung
    tier = ybc_tier(back)
    if tier == "veto":
        action = "SWITCH_PLAYER"   # pick another back's floor at the same or a safer rung; never a tighter rung
    elif tier == "clean":
        action = "PREFER"
    else:
        action = "NEUTRAL"
    shadow_p = clamp(p_mid + SHIFT[tier], 0.5, 0.995)
    # SHIFT frozen at the mean shrunk shifts applied in the 5.3 walk-forward
    # (clean +0.06, mid -0.01, veto -0.05); logged as version v1 in the ledger
    emit shadow row (10.3)
```

The probability anchor is the market mid, consistent with the "mid is the leg probability" rule from the leg-rules sub-index. The shift is written to shadow only and never feeds `fast_parlay_placer.py`.

### 10.3 Shadow-output schema (`cla415.nfl10_postmortem.v1`, one JSONL row per candidate rushing leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla415.nfl10_postmortem.v1"` |
| `asof_utc` | str | Feature snapshot time; must be before kickoff |
| `slate_date` | str | Game date, ET |
| `event_code` | str | Kalshi team string, e.g. `LARSEA` |
| `ticker` | str | Market ticker |
| `side` | str | `yes` or `no` |
| `series_prot` | bool | Whether the series ends in `PROT` |
| `player` | str | Name |
| `threshold` | int | Rung in yards |
| `floor_rung` | int/null | §9 |
| `nx8`, `stuff_rate`, `carries_window`, `season_carries` | float/int | §9 |
| `eff_bucket`, `cell`, `ybc_tier` | str | §9 |
| `team_spread` | float | Positive = back's team favoured |
| `mid`, `ask` | float | Quote at `asof_utc` |
| `shadow_p` | float | §10.2 |
| `lint` | list[str] | R4/R5/R7/F6/F7 codes raised |
| `action` | str | `BLOCK`, `SWITCH_PLAYER`, `PREFER` or `NEUTRAL` |
| `mode` | str | Always `"shadow"` |
| `promoted` | bool | Always `false` |
| `stake_change_usd` | float | Always `0.0` |
| `outcome` | str/null | Filled by post-mortem only, after settlement and outside the holdout |

### 10.4 Prototype Python (unexecuted, because Python was refused in this runner)

Saved as `CLA-415_scripts/nfl10_postmortem_lint.py`. It implements §9 and §10.1–10.3 as pure functions with no I/O beyond reading JSONL paths passed on the command line, and it does no network or database access. Its expected outputs on real data are the jq results in this report: R4 = 141 ticket-legs, R5 = 117 and R7 = 76 on `rush_ticket_legs.jsonl`. The first executed run must reproduce those counts before anything else is trusted.

### 10.5 Promotion criteria (all required; nothing is promoted by this brief)

1. **Lints F1/F2.** No promotion is needed because these are existing standing orders. Wiring them into the audit is a production edit and needs Blaine's yes.
2. **Lint F3.** Shadow for two NFL slates, then show Blaine. Promote if every blocked leg's model probability was under 85%.
3. **F4/F5 YBC tiers.** All of the following:
   - (a) at least 190 forward flagged floor legs, from the 2027 season or a true PFR yards-before-contact backfill, scored only on games after the shadow log started;
   - (b) a forward t-stat of at least 3.0 on hit-minus-mid for veto against clean;
   - (c) walk-forward Brier improvement against the mid with a 95% interval excluding zero;
   - (d) the December 27, 2026+ holdout still untouched;
   - (e) every version counted in the ledger;
   - (f) a paper test on single contracts first;
   - (g) Blaine's explicit yes.

---

## 11. Multiple-testing ledger (this brief)

| # | Version | Data | Result |
|---|---|---|---|
| 1–13 | Ticket removal rules R0–R12 | 84 real tickets | 0 saved by any YBC rule |
| 14–17 | R13–R16 | 84 real tickets | R13 saves 18 at 42.9× (context, not YBC) |
| 18–27 | Real-leg cell tables: side × `nx`, side × stuff, side × spread, side × team result, side × timing, YES × PROT, rung bands | 174 unique legs | Only the NO × stuff < 15% cell is notable (z −1.3) |
| 28–31 | Season walk-forward shifts: global, `nx`, spread, cell | 1,462 floor legs | Pooled ΔBrier +0.00028 / +0.00044 / −0.00028 / −0.00002 |
| 32 | Within-2026 weekly stuff walk-forward | 164 legs | −0.00173 ± 0.00151 |
| 33 | Swap pool in bet weeks | 134 legs | NN-clean 95.7% against flagged 89.3% |
| 34 | Same-team coupling pairs | 6 pairs | Descriptive |

That is 34 versions. CLA-136, CLA-226 and CLA-321 add their own on the same NFL-10 item. With about 50 looks across the four briefs, a single nominal z of 2.4 is what chance alone would produce.

---

## 12. Limits

- **No true yards before contact.** Both stand-ins (`nx8`, stuff rate) are play-outcome proxies. A back with a good offensive line and a back who breaks tackles look the same.
- **Small, overlapping real panel.** 174 unique legs, many on the same game, and a large share from one slate (November 29). Game-clustered errors are wide.
- **Mixed timing.** 31 ticket-legs have no placement time. In-play legs are mixed in for October–November where the tag does not say LIVE.
- **Approximate join.** The CLA-321 name-prefix join leaves 23 unique legs unmatched (mostly quarterback rushing legs) and 2 ambiguous. One matched row (Monangai, November 22) shows a spread of +11.5 that may belong to another game. It is used as joined, not corrected.
- **Missing stakes and multipliers.** Most tickets have no stake (67 of 84) and many lack a multiplier, so dollar counterfactuals cannot be computed. Counts are reported instead.
- **Sealed results not read.** The Week 16 forward shadow from CLA-321 (`shadow_rush_rules_2026w16.jsonl`, 43 backs, December 27–28) was not opened for results. It stays the first forward check after the seal lifts.

# LLMR overnight improvement pass, 2026-12-30 0130 PT: leg-level autopsy and ranked fixes

Claude Architect, Worker 4 (The Coroner). Written December 30, 2026. Research only. I placed no bets, sent no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, read no credentials, and made no commit or push.

**Holdout.** Every number I computed uses games dated **December 26 or earlier**. The Dec 27 and Dec 28 slates are described only from reports that were already written: `research/calibration/2026-12-29.md`, `research/daily_grading_2026-12-29/*`, and `research/forward_tracker/report_2026-12-29.md`. I computed nothing new on them.

**Inputs read**
- `research/forward_tracker/report_2026-12-{26,29}.md`.
- `research/daily_grading_2026-12-28/*` and `research/daily_grading_2026-12-29/*`, including `postmortem.log`, `clv.log`, `dabble_retry.log` and `fit_cal_blend.log`.
- `research/calibration/2026-12-29.md`, the Dec 28 slate loss report.
- `data/iteration/dabble_2026-12-29/dabble_ledger.csv`: 1,849 graded Dabble ticket-legs. This is a CSV file, not a database.
- `research/dreamer/DREAM_JOURNAL.md`, the Dec 29 pass.
- `research/freebuff_runs/MASTER_FINDINGS.md`, the Dec 29 entries 0077 to 0162.
- CLA-837 to 842 and CLA-868/869.
- The previous pass, `llmr-overnight_improvement-20261228-0130.md`, cited below as "the Dec 28 pass".
- Reused pre-holdout extracts: `CLA-781_scripts/g781.jsonl` (32,100 tracker legs, Dec 3–26, with last pre-tip mid, width and outcome) and `CLA-794_scripts/nhl_tt6.jsonl` (7,728 NHL team-games, 2023–Dec 26, 2026).

**Tooling.** All new numbers come from inline `jq` run on those files. The exact programs are in Appendix A. "Game-clustered t" means the sum of per-game residuals divided by the root of the sum of their squares (CR0), or a t on per-game means where Appendix A says so.

---

## 0. Bottom line

1. **On the latest settled slate the legs were priced correctly, and the tickets lost on arithmetic.**
   - Dec 28 placed legs went **213 of 239 (89.1%) against an 89.1% mean ask**, a gap of 0.0 pp (written report).
   - The 31 tickets carried **12 to 107 legs each**. At 89–94% per leg, a 50-leg or longer ticket wins well under 1% of the time by construction.
   - **1 win and 30 losses, for −$148.13 on $150.09 staked, is what the posted multipliers predicted.** The 30 model tickets at 50X–1000X had about 0.2 expected wins between them.
   - Leg selection did not kill Dec 28. Ticket construction did: the leg count, plus the same misses copied across tickets (§1.1).
2. **Measured progress toward the 75% main-line target**
   - **Kalshi, forward tracker (Dec 2–28, 35,120 legs):** 83.3% hit against an 84.1% ask, so **−0.9 pp against price** (game-clustered CI −1.5 to −0.3). The hit rate is above 75% only because we buy 80c+ legs. Main lines specifically: moneyline 80.5% vs 80.7%, spread 85.3% vs 86.4%, total 83.7% vs 84.4%. **Edge against price is still zero to slightly negative.**
   - **Dabble pick'em legs**, the honest accuracy test because every leg pays the same: **64.5% in December** (496 distinct legs), against 52.9% break-even for a 16-leg hedge. **The gap to 75% is 10.5 pp.**
3. **The largest new leak I found is in Dabble, not Kalshi.** It is a one-direction NHL skater bias:
   - NHL **"less"** legs (shots on goal and points unders), Oct 21–Dec 26: **55.7% hit against 67.2% `model_p`**. That is **−11.5 pp** (221 legs, 103 games, game-clustered t **−2.88**, date-clustered t −1.92).
   - The mirror side, NHL **"more"**, ran **+6.9 pp** (t +1.55).
   - December alone repeats it: −7.9 pp under, +5.4 pp over.
   - **Shots on goal under 2.5 is the core: 52.1% against 67.2% (n 94).** On Dec 26 the nine Dabble slips held 37 NHL under ticket-legs, which went 16 of 37.
4. **Two fixes proposed in the written grading report are contradicted by pre-holdout data. Do not adopt them as written.**
   - **"One NBA prop per player per ticket" (fix A).** Same-player YES legs across different stat markets hit *together* more often than independence predicts: joint 74.7% vs 69.9% product of mids, **+4.8 pp, game-clustered t +2.84**, 772 player-games. Splitting players apart lowers ticket survival at a fixed leg count unless the RFQ maker already charges for the correlation.
   - **"Player-specific low-rebound/low-assist distribution" (fix B).** Low-line NBA YES floors (1+ 3PM, 2+ reb, 2+ ast) on tight quotes are **calibrated to the mid**: −1.3, −0.5 and −1.6 pp in the three mid bands, all |t| ≤ 1.0. Podziemski's 0 rebounds on Dec 28 is a tail outcome, not a model hole. This also **retires P4 (zero-mass veto) from the Dec 28 pass.**
5. **Ten proposals follow (§3), ranked by expected gain in ticket-leg hit rate minus price.** The top three:
   - Enforce the `*PROT` YES 96c+ tight-mid rule. It was still unenforced on Dec 27–28: CLA-705 counted 58% of ticket-legs as `*PROT` YES under 96c. Expected gain **+2 to +4 pp**.
   - Correct the Dabble NHL under bias. Expected gain **about +2 pp per Dabble leg on NHL nights.**
   - Apply the universal width gate.

   Nothing here is promotable. Each item needs a single-contract paper test, a multiple-testing entry, forward t ≥ 3.0 and Blaine's yes.

---

## 1. Failure modes on recent settled slates

### 1.1 Dec 28 slate (from the written grading report only)

The figures are 26 distinct missed legs, 127 ticket-leg misses, and 30 of 31 tickets lost. Every losing ticket had two or more misses, so no single veto would have saved any of them.

**How to read the "inverse side" column.** A leg that *barely* missed means its opposite side *barely* won. That is variance, not a signal. A leg that missed *by a lot* means the opposite side won easily. That is a model or script failure. I label each miss **near** (one scoring unit or ≤ 0.5 SD) or **structural** (≥ 1.5 SD, or a zero outcome on a role leg).

| Missed leg (side, ask, `model_p`) | Final | Margin | Ticket-legs killed | Kind | Inverse side |
|---|---|---|---:|---|---|
| Podziemski 2+ ast (YES, 0.94–0.95, 0.848) | 1 ast, 31 min | −1 | 13 | Near, by construction (low line) | NO won by 1 |
| Podziemski 2+ reb (YES, 0.94–0.97, 0.898) | 0 reb, 31 min | −2 | 13 | Structural zero outcome | NO won easily |
| Cam. Johnson 10+ PRA (YES, 0.91, 0.825) | 2 PRA, 0-9 FG | −8 | 10 | Structural | NO won by 8 |
| Malachi Fields 10+ rec yds (YES, 0.85–0.88, 0.929) | 9 yds, 1 rec | −1 | 10 | Near | NO won by 1 yard |
| Detroit over 5.5 team goals (NO, 0.93–0.99) | DET 6 | −0.5 | 10 | Near on score, but mispriced (§1.4) | YES won by the hook |
| Detroit wins by 1.5+ goals (NO, 0.93, live) | won by 4 | −2.5 | 8 | Structural, **in-play entries** | YES won easily |
| Detroit (NFL) over 17.5 (YES, 0.92) | 17 | −0.5 | 6 | Near | NO won by the hook |
| Jokić 4+ ast (YES, 0.99, 0.940) | 2 ast, 4 fouls | −2 | 6 | Structural (fouls) | NO won |
| Skattebo 30+ rush yds (YES, 0.78, 0.868) | 16 | −14 | 5 | Structural (script) | NO won by 14 |
| Cleveland over 116.5 (NO, 0.91) / Boston over 130.5 (NO, 0.94) | 120 / 134 | −3.5 / −3.5 | 5 / 5 | Moderate | YES won by 3.5 |
| Denver over 103.5 (YES, 0.91) | 101 | −2.5 | 5 | Near-moderate | NO won by 2.5 |
| MPJ 4+ reb (YES, 0.86–0.89, 0.840) | 0 reb, 25 min | −4 | 3 | Structural zero outcome | NO won easily |
| Winnipeg over 2.5 (YES, 0.68) / San Jose by 2.5+ (NO, 0.84) | WPG 0, SJ 5-0 | −3 / −2.5 | 2 / 2 | Structural (shutout script) | Opposite sides won easily |

**Pattern**

- **Concentration did the damage.** Podziemski ×2, Fields, Cameron Johnson and Detroit ×2 are 6 legs that account for **64 of 127 ticket-leg misses (50%)**.
- **Same game, same failure.** All three Cameron Johnson legs missed in MIN@DEN, and both Detroit NO legs missed in DET–BUF.
- **NHL team-scoring NO legs were overpaid.** I cover this in §1.4.
- **Compliance breaches recur** (written report):
  - All 30 losing tickets were placed over a Pre-Flight BLOCK.
  - 101 ticket-legs had `model_p` below 0.80.
  - 752 of 1,887 ticket-legs had no `model_p` at all.

### 1.2 Dec 26 Dabble slips: the legs that missed (computed)

Nine slips went 14, 11, 7, 11, 6, 10, 10, 8 and 10 of 16. That is **87 of 144 ticket-legs (60.4%)**, against a 52.9% per-leg break-even. By distinct leg, **NHL shots-on-goal unders went 8 of 18**.

| Leg (line, side) | Final | Margin | Slips killed | Kind | Inverse side |
|---|---|---|---:|---|---|
| Josh Doan SOG U2.5 | 5 | −2.5 | 4 | **Structural** | Over won by 2.5 |
| Steven Stamkos SOG U2.5 | 5 | −2.5 | 3 | **Structural** | Over won by 2.5 |
| Alex Tuch SOG U2.5 | 6 | −3.5 | 1 | **Structural** | Over won by 3.5 |
| Dougie Hamilton SOG U2.5 | 4 | −1.5 | 2 | Structural | Over won |
| Gustav Forsling SOG U1.5 | 3 | −1.5 | 1 | Structural | Over won |
| Cirelli U1.5 / Pospisil U1.5 / Suzuki U2.5 | 2 / 2 / 3 | −0.5 | 3 / 3 / 1 | Near | Over won by the hook |
| Kyle Connor U3.5 / Celebrini U3.5 | 4 / 4 | −0.5 | 2 / 1 | Near | Over won by the hook |
| Point / Hischier / Farabee points O0.5 | 0 | −1 | 2 / 1 / 2 | Zero outcome | Under won |
| Aaron Gordon reb U5.5 | 6 | −0.5 | **4** | Near | Over won by the hook |
| Risacher reb O3.5 / Ighodaro reb O4.5 | 2 / 1 | −1.5 / −3.5 | 3 / 2 | Structural (role) | Under won easily |
| Anthony Black reb U4.5 / Allen Graves reb U5.5 | 7 / 7 | −2.5 / −1.5 | 2 / 2 | Structural | Over won |

**Pattern.** The SOG-under misses split 5 near and 5 structural. The structural ones are all **high-volume shooters on a low line** (Doan, Stamkos, Tuch, Hamilton). The projection is under-reading shooters whose recent volume is above their season average. §1.3 shows the same thing at scale. Slip reuse made it worse: Doan U2.5 sat on 4 of 9 slips, and Gordon U5.5 on 4 of 9.

### 1.3 Dabble calibration by family (Oct 21–Dec 26, 1,000 distinct graded legs with `model_p`)

| Family | Legs | Hit | Mean `model_p` | Hit − p | Note |
|---|---:|---:|---:|---:|---|
| **NHL points less** | 78 | 56.4% | 69.4% | **−13.0** | U0.5 line: 51.2% vs 66.8% (n 43) |
| **NHL SOG less** | 143 | 55.2% | 66.0% | **−10.8** | U2.5: **52.1% vs 67.2% (n 94)** |
| NBA double-double less | 67 | 80.6% | 86.8% | −6.2 | 7 dates only |
| NBA threes less | 166 | 58.4% | 64.4% | −6.0 | U2.5+: 48% (28 of 58) vs 64%; U1.5: 63.8% vs 64.6% (fine) |
| NBA pts / ast / reb less | 34–73 | 58.8–61.6% | 61.3–64.0% | −1.8 to −2.5 | Within noise |
| NBA threes more | 44 | 63.6% | 64.6% | −1.0 | Fine |
| NHL assists less | 60 | 78.3% | 78.1% | +0.2 | Fine |
| **NHL SOG more** | 40 | 65.0% | 60.4% | **+4.6** | Mirror |
| **NHL points more** | 59 | 67.8% | 59.4% | **+8.4** | Mirror |

**Clustered tests**

| Segment | n | Games | Dates | Hit vs p | t (game) | t (date) |
|---|---:|---:|---:|---|---:|---:|
| NHL less (SOG + points) | 221 | 103 | 18 | 55.7 vs 67.2 | **−2.88** | −1.92 |
| … before Dec 15 | 193 | 86 | 15 | 55.4 vs 68.0 | −2.85 | −1.89 |
| … Dec 15–26 | 28 | 17 | 3 | 57.1 vs 61.5 | −0.49 | −0.36 |
| … December only | 137 | 59 | — | 56.9 vs 64.8 | −1.56 | — |
| NHL more (SOG + points) | 99 | 57 | 13 | 66.7 vs 59.8 | +1.55 | +1.33 |
| NHL SOG U2.5 | 94 | 57 | 15 | 52.1 vs 67.2 | −2.37 | −1.33 |

**Overall Dabble model calibration**
- **All months:** 63.5% against 67.0%. October ran −9.7 pp, November −7.5 pp, and **December +1.4 pp**, so the aggregate bias has mostly been corrected.
- **December by `model_p` band:** <.58: 58.6 vs 53.6; .58–.62: 61.7 vs 59.9; .62–.66: 68.3 vs 63.7; .66–.70: 65.2 vs 67.7; **.70+: 71.6 vs 76.4**. The slope of hit on p is about **0.57**, so the model still over-spreads. The top-ranked legs are overstated by about 5 pp, and the bottom ones understated.
- **The ranking still works:** higher p still means a higher hit rate. The NHL less/more split is a direction bias *on top of* that compression, which is why NHL unders keep getting picked.

**The margin structure is coarse.** Of 439 distinct Dabble misses, 264 (60%) missed by one scoring unit, and 61% of wins cleared by one unit. A half-point line on a count stat is close to a coin flip on that last unit. That is why the structural misses carry the signal.

### 1.4 NHL team "over 5.5 goals" NO legs are overpaid against the base rate (computed, 2023–Dec 26, 2026)

The 6+ goal rate per team-game, from `nhl_tt6.jsonl` (7,728 team-games, empty-net goals included):

| Team season-to-date goals per game (λ) | Team-games | 6+ rate | Fair NO price |
|---|---:|---:|---:|
| < 2.8 | 1,057 | 6.9% (SE 0.8) | 0.931 |
| 2.8–3.1 | 2,803 | 7.5% (0.5) | 0.925 |
| 3.1–3.4 | 2,779 | 10.5% (0.6) | 0.895 |
| 3.4–3.7 | 931 | **12.9% (1.1)** | **0.871** |
| 3.7+ | 158 | 11.4% (2.5) | 0.886 |
| λ ≥ 3.4, home | 565 | **13.6% (1.4)** | **0.864** |
| All | 7,728 | 9.2% (0.3) | 0.908 |

The rate is stable by season (8.6–9.6%). **No band supports a pregame NO above 0.93.** For a strong home team, fair NO is about 0.86–0.87.
- On Dec 28 the tickets paid **0.93–0.99** for "Detroit over 5.5 NO", and it sat on 10 tickets. Detroit scored 6.
- CLA-794 already set a 0.945 cap for *dogs*. These numbers say the cap must depend on λ, and that favourites at home need a cap near 0.87.
- In-play prices of 0.97+ need a verified score state (the CLA-704 in-play gate). Without one, they are the same mispricing at a higher price.

### 1.5 Kalshi legs on the tracker universe (computed, Dec 3–26, `g781.jsonl`)

**Low-line NBA YES floors are calibrated to the mid on tight quotes.** Tight means width ≤ 2c. "Low" means 1+ 3PM, 2+ reb or 2+ ast. Hit − mid is the game-clustered mean of per-game residuals.

| Line | Mid band | Tight? | Legs | Games | Hit | Mid | Hit − mid | t |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Low | 80–90 | yes | 904 | 117 | 85.3 | 85.3 | −1.3 | −1.01 |
| Low | 90–95 | yes | 465 | 116 | 92.0 | 92.1 | −0.5 | −0.33 |
| Low | 95+ | yes | 70 | 55 | 95.7 | 96.1 | −1.6 | −0.51 |
| Low | 80–90 | **no** | 182 | 74 | 80.8 | 85.3 | **−5.5** | −1.56 |
| Other | 80–90 | yes | 900 | 117 | 86.2 | 84.8 | +1.1 | +0.77 |
| Other | 90–95 | yes | 263 | 103 | 91.3 | 91.8 | +1.3 | +0.84 |

The only weak cell is the wide one, which is the width effect from the Dec 28 pass, not a low-line effect.

**Same-player stacking.** I took 772 player-games with YES legs on at least two different stat markets (2,103 legs, highest-mid rung per market, mid ≥ 0.80, tight).
- The share of player-games where every leg hit was **74.7%**, against **69.9%** for the product of mids: **+4.8 pp, game-clustered t +2.84** (117 games).
- Mean misses per player-game were 0.321 against 0.339 expected, so the marginals are fine.
- Misses cluster (6% of player-games had two or more), and hits cluster too. That is positive dependence.

This matches FBQ-0049, which confirmed positive dependence for same-player points and threes overs. It does not conflict with CLA-282's −3.8 pp, which priced stacks at the RFQ quote rather than at the product of mids.

---

## 2. False positives and claims I would not trust

1. **"One prop per player per ticket" as a hit-rate fix** (grading report, fix A). The +4.8 pp same-player joint lift (§1.5) says it lowers ticket survival at a fixed leg count. It only helps if the RFQ maker overcharges the correlation, so test it against the RFQ quote, not the mids.
2. **"Low-rebound/low-assist distribution" (fix B) and the Dec 28 pass's P4 zero-mass veto.** Both are null at the mid on tight quotes (§1.5). The Podziemski and MPJ zeros are the expected tail of 90c+ legs placed on 13 tickets. Concentration made them lethal.
3. **The dream journal's "kalshi/PROT n=733, hit 0.823 vs 0.881"**, repeated in the Dec 29 pass. It still comes from `legs_all.jsonl`, which counts cash-outs as wins and counts ticket-legs rather than distinct legs. The real distinct-leg figure is −4.9 to −8.1 pp, at t −2.1 to −2.3 (Dec 28 pass).
4. **Dec 28's 89.1% leg hit rate as evidence the selection "works".** It equals the price. It shows no leak, but also no skill.
5. **NHL "more" +6.9 pp as a Dabble edge.** It is the mirror of the under bias (t +1.55), and Dabble pays the same either way. Use it as confirmation of the bias direction, not as a standalone rule.
6. **The Dec 15–26 NHL under sub-window** (−4.4 pp, t −0.49). Only 28 legs on 3 dates, so it neither confirms nor refutes. The Dec 26 slips alone went 16 of 37 by ticket-leg, but that is one night.
7. **NBA threes U2.5+ at 48% (28 of 58).** The model overrates higher threes unders, but the cell is small and was found by slicing lines after the fact. It is a sub-arm of P2, not its own rule.
8. **Freebuff Dec 29 batch.** Every one of the roughly 40 entries from 0077 to 0162 returned NO EDGE, including the fresh near-miss line inversion replication (FBQ-0129, high confidence). No leg rule from that batch should be carried forward.
9. **The CLV log.** Mean CLV is −0.87c across 77,463 legs, and positive only 25.9% of the time. The "lean ≥ 0.10" subset is −0.23c. It shows we buy before the price moves against us. It is not a selection signal.

**Looks in this pass, for the multiple-testing ledger:** about 78. That is 11 Dabble family cells, 9 line cells, 3 months, 11 band cells, 9 December cells, 7 clustered cells, 12 tracker low-line cells, 1 same-player look, and 15 NHL 6+ cells. Nothing here is a confirmatory test.

---

## 3. Proposals, ranked by expected gain in ticket-leg hit rate minus price

**Shared protocol for every proposal**
- Pre-register the rule hash in `hypothesis_families.jsonl` and log every variant in the multiple-testing ledger.
- Paper-test on **single contracts** first, at the logged ask with the exact taker fee. For Dabble, paper-test single legs at the equal payout.
- Use game-clustered inference with Holm correction across these 10 proposals.
- The forward window is the first 10 slates after Blaine opens the Dec 27+ seal. Keep one untouched holdout week after that.
- Promotion needs **forward t ≥ 3.0** and Blaine's yes.

**KPI.** For Kalshi the KPI is ticket-leg hit minus price at a fixed multiplier, because buying pricier legs raises the raw hit rate for free. For Dabble the KPI is raw per-leg hit, because every leg pays the same.

| Rank | Proposal | Venue | Legs affected | Per-leg effect | Expected gain | Confidence |
|---:|---|---|---:|---:|---:|---|
| 1 | P1 `*PROT` YES 96c+ tight-mid gate (carried; still unenforced) | Kalshi | ≈58% of ticket-legs (Dec 27–28) | −4.9 to −8.1 pp | **+2.0 to +4.0 pp** | Moderate-high |
| 2 | P2 Dabble NHL under-bias correction | Dabble | ≈22–28% of Dabble legs | −8 to −12 pp | **+1.7 to +2.3 pp per leg** | Moderate |
| 3 | P3 Universal width gate, mid as leg probability (carried) | Kalshi | ≈10% | −5 to −8 pp | +0.5 to +1.0 | High |
| 4 | P4 NFL YES receiving-yards exclusion arm | Kalshi | ≈4% of distinct legs | −9.9 pp (30-day) | +0.4 | Moderate |
| 5 | P5 Dabble NHL SOG volume-shooter veto | Dabble | ≈8% | −15 pp (U2.5 cell) | +0.4 to +0.8 per leg (overlaps P2) | Low-moderate |
| 6 | P6 λ-dependent NHL team over-5.5 NO cap | Kalshi | ≈1–2% (14% of Dec 28 ticket-leg misses) | −4 to −10 pp vs base rate | +0.1 to +0.2 | Moderate-high on the base rate |
| 7 | P7 In-play gate for team ceilings and spreads | Kalshi | 2–4% | −5 pp | +0.1 to +0.2 | Moderate |
| 8 | P8 Dabble calibration slope (shrink to 0.57) for cross-family ranking | Dabble | all | ±5 pp at the tails | +0.3 to +0.6 per leg | Moderate |
| 9 | P9 Exact-leg exposure cap (Kalshi ≤ 3 tickets per wave, Dabble ≤ 3 of 9 slips) | Both | 23–50% of kills | 0 on hit rate | 0; cuts correlated wipeouts | High for variance |
| 10 | P10 Same-player "one prop" kill test | Kalshi | ≈15% | +4.8 pp joint lift lost | **Negative**; registered so the rule is not adopted untested | Moderate |

**How the gains are estimated.** Each gain is the share of affected legs times the per-leg shortfall, assuming each removed leg is replaced by an at-price leg (Kalshi) or by the average December Dabble leg at 64.5%. P2 example: 0.22 × (64.5 − 55.7) = +1.9 pp. For Kalshi, swapping to an at-price leg is what turns a hit-rate gain into a real ticket gain.

### P1. `*PROT` YES 96c+ tight-mid gate (Devon builds, Maya audits). Carried forward, still the top item.

- **Rule.** A `*PROT` YES leg qualifies only if its ask is ≥ 0.96 and the standard twin's quote is tight (width ≤ 2c). The leg probability is the twin's mid.
- **Evidence.**
  - Placed `*PROT` YES legs, Nov 1–Dec 26: 90–96c ran −4.9 pp (t −2.09) and under 90c ran −8.1 pp (t −2.30). The 96c+ band went 91 of 91 (Dec 28 pass).
  - CLA-842 and CLA-794 agree, at 33 of 33 and 40 of 40.
  - CLA-705: 58% of Dec 27–28 ticket-legs violated the rule.
- **Test.** Use the existing `CLA-781_scripts/p1_prot_wf_cut.json` as the pre-holdout fit. Forward arm: every placed `*PROT` YES leg on the first 10 post-seal slates, scored as a single contract at its logged ask plus fee, split at 96c with the tight-twin flag.
  - Data: `data/real_kalshi_combos.jsonl` `leg_grades`, plus `research/forward_tracker/log.jsonl` for the twin mid.
- **Pass.** The under-96c minus 96c+ hit-minus-ask difference is ≤ −3 pp with game-clustered t ≤ −3.0. **Fail:** |t| < 2 after 10 slates.

### P2. Dabble NHL under-bias correction (Devon builds, Maya audits)

- **Rule (pre-registered).**
  - For Dabble NHL skater legs, set p_adj = p − 0.10 on "less" and p + 0.05 on "more" for SOG and points.
  - Re-rank all candidates on p_adj, keep the 16-leg rule, and keep the 2:30 PM PT goalie wait.
  - Arm B, the stricter version, simply drops NHL "less" SOG/points legs and refills from the next-best candidates.
- **Evidence.** §1.3: −11.5 pp (game t −2.88), consistent before and after Dec 15, with the mirror side positive.
- **Test.**
  - Shadow-build all three slips (baseline, arm A, arm B) from the same candidate pool every NHL night. Grade every leg in all three, including legs not placed.
  - Data: `data/iteration/dabble_<date>/dabble_ledger.csv` and the Dabble candidate pool snapshot in `research/daily_grading_<date>/dabble_snapshot/`.
- **Pass.**
  - On forward NHL "less" legs, hit − p ≤ −5 pp with game-clustered t ≤ −3.0.
  - **And** arm A or B per-leg hit beats baseline with paired-by-slate t ≥ 3.0.
- **Fail.** Forward NHL "less" hit − p > −3 pp after 150 legs.
- **Heavy job (specified, not run).** Refit the NHL SOG and points projection on 2023–Dec 26 box scores with a negative-binomial dispersion term and a last-10 TOI/PP1 feature. Check whether the bias is a mean-projection error or a dispersion error, by comparing the PIT histogram under each model. Run on Agent37 with 4 GB memory (≈20 min). Input: NHL skater game logs from the ESPN summaries already on disk.

### P3. Universal width gate; the mid is the leg probability (carried)

- **Rule.** Veto any non-`*PROT` leg with width ≥ 5c, and any 95c+ ask with width ≥ 3c. Score every leg at the mid.
- **Evidence.**
  - 95c+ with width ≥ 5c ran **−8.2 pp** against the ask (t −5.44, 418 games). The mid is calibrated in every cell (Dec 28 pass, CLA-781).
  - The forward tracker's only REAL segment is 95c+ at −2.5 pp, unchanged from Dec 26 to Dec 29.
  - The wide low-line cell in §1.5 is −5.5 pp.
- **Test.** Single-contract forward grading on the tracker universe, split by the gate.
- **Pass.** Vetoed legs hit − ask ≤ −4 pp with t ≤ −3.0, **and** kept legs hit − ask is no worse than −1 pp.

### P4. NFL YES receiving-yards exclusion arm (the grading report's headline fix)

- **Evidence.**
  - 30-day placed record: 73.4% against an 83.3% ask (n 94). 7-day: 73.8% against 85.8% (written report).
  - `*PROT` rec-yds YES ran −24.6 pp (n 32, through Dec 26, Dec 28 pass).
  - The misses are scripted. Fields went 9 yards on 4 targets, and Gibbs had 10 receiving yards while carrying 25 times. The inverse NO sides won by 1 to 21 yards.
- **Test.** Two matched builds per NFL slate, identical except for the exclusion. Grade single contracts at the ask. Secondary arm: keep only receivers with target share ≥ 20% and team implied total ≥ 23.
- **Pass.** The excluded legs' hit − ask is ≤ −5 pp with t ≤ −3.0 over the remaining regular season and playoffs. NFL volume is thin, so expect the forward test to take 4 or more weeks. Do not shortcut it.

### P5. Dabble NHL SOG volume-shooter veto (a sub-arm of P2)

- **Rule.** No SOG "less" on a player whose last-10-game SOG average is ≥ line + 1.0, or who is on PP1.
- **Evidence.** Dec 26 structural misses (§1.2). The U2.5 cell ran 52.1% against 67.2%.
- **Test.** Same shadow harness as P2. Needs the last-10 SOG and PP1 flag at build time from ESPN game logs. It must be as-of: computed only from games before the slate.
- **Pass.** Vetoed legs hit ≤ 50% with t ≤ −3.0 against their `model_p`, and kept SOG unders within ±3 pp of `model_p`.

### P6. λ-dependent cap on NHL team "over 5.5 goals" NO legs

- **Rule.** Pregame NO is allowed only if its ask is ≤ 1 − r6(λ, home) − 0.01, using the §1.4 table. In practice the cap is about 0.92 for weak attacks and about 0.86 for strong home attacks. In-play prices are allowed only under P7.
- **Evidence.**
  - Base rates come from 7,728 team-games (§1.4). The rate is stable across seasons, and the SEs are 0.3–1.4 pp.
  - Dec 28 paid 0.93–0.99.
  - CLA-794 found total NO lines generally fine (92 of 95), so this is narrowly about the *team 5.5* rung for strong attacks.
- **Test.** Paper single contracts on every listed NHL team over-5.5 NO market post-seal. Record the ask at decision time and r6 from as-of λ.
- **Pass.** Legs above the cap run hit − ask ≤ −3 pp with t ≤ −3.0.
  - **Power warning:** at a 13% base rate, about 400 legs are needed for t = 3. Pool this with the historical Kalshi team-total archive if one exists. Do not lower the bar.

### P7. In-play gate for team ceilings and spreads (CLA-704 in-play gate, extended)

- **Rule.** No in-play leg without a verified start and score state. For team-total NO and spread NO in-play, the leg probability comes from a score/time model, not the ask.
- **Evidence.** All 8 "Detroit wins by 1.5+ NO" entries were in-play, and the in-play stamping trap ran −5 pp (Dec 28 pass and CLA-704). CLA-837 found that a score-path gap only refines the width block.
- **Test and pass.** Single-contract grading of every in-play leg, split by gate status. Pass if blocked legs run ≤ −3 pp with t ≤ −3.0.

### P8. Dabble calibration slope for cross-family ranking

- **Rule.** p_cal = 0.64 + 0.57 × (p − 0.64), fitted on December, plus the P2 NHL offsets. Rank on p_cal.
- **Evidence.** December's band slope is about 0.57 (§1.3). The top band (.70+) ran −4.8 pp.
- **Test.** Walk-forward the refit by date on Oct 21–Dec 26: fit on all dates before d, score d. Compare Brier and per-leg hit of the top 16 legs per slate against raw p. On disk, this is a cheap `jq` job.
- **Pass.** The walk-forward Brier improvement has paired-by-date t ≥ 3.0 **and** the forward top-16 hit improves. Otherwise retire it. CLA-780 closed the slope family for Kalshi mids. Dabble has no mid, so the question is open here.

### P9. Exact-leg exposure cap (variance, not hit rate)

- **Rule.**
  - Kalshi: each exact leg goes on at most 3 tickets per wave, and at most 2 legs from one game sit on any one ticket unless they are a priced same-player stack.
  - Dabble: each exact leg goes on at most 3 of the day's slips.
- **Evidence.**
  - Dec 28: 6 legs caused 50% of ticket-leg misses.
  - Dec 26 Dabble: Doan U2.5 sat on 4 of 9 slips and Gordon U5.5 on 4 of 9.
  - Dec 14–26: reused legs hit 85.9% against 85.4% for the rest, so reuse picks no better legs.
- **Test.** Replay pre-holdout waves with the cap and compare the variance of wave P&L and the count of all-dead waves.
- **Pass.** The variance of wave outcome drops with no loss of expected hits per wave.

### P10. Same-player "one prop per player" kill test

- **Purpose.** Stop fix A from being adopted on intuition.
- **Test.** Paired builds with and without the one-prop rule, at the same multiplier target, priced at the **actual RFQ quote**.
- **Pass for adopting fix A.** The one-prop arm's ticket survival beats baseline at t ≥ 3.0.
- **Expected result: fail.** The joint is +4.8 pp above independence (§1.5). The only way fix A wins is if makers overcharge same-player stacks by more than that. GC-006 E1's RFQ haircut of 10–15% suggests they might. So the cheaper version of this test is to measure the RFQ premium on same-player pairs directly.

---

## 4. Heavy jobs (specified, not run)

| Job | Lane | Inputs | Output | Cost |
|---|---|---|---|---|
| NHL skater SOG/points refit with NB dispersion and last-10 TOI/PP1, PIT check (P2/P5) | Agent37, 4 GB | ESPN NHL game logs 2023–Dec 26 on disk; `dabble_ledger.csv` | `research/agent37_fleet/outputs/nhl_sog_bias/` | about $1, 20 min |
| Dabble walk-forward slope refit (P8) | Box (`jq`) or Freebuff | `dabble_ledger.csv` | Brier table by date | free |
| Same-player RFQ premium measurement (P10) | Freebuff (read-only, on existing quotes) | `data/real_kalshi_combos.jsonl` fills plus `g781.jsonl` mids | premium vs joint-lift table | free |
| NHL team-total NO archive grading for P6 power | Freebuff | `research/forward_tracker/log.jsonl` (NHL team markets, if logged), `nhl_tt6.jsonl` | cap backtest | free |
| `*PROT` twin-mid join for P1 forward | Freebuff | `log.jsonl`, `leg_grades` | single-contract ledger | free |

No heavy job was started in this pass.

---

## 5. What changed since the Dec 28 pass

- **Retired:** P4 (zero-mass veto for low-line role legs). It is calibrated at the mid (§1.5).
- **Added:**
  - P2 and P5, the Dabble NHL under bias. This is the strongest new Dabble signal.
  - P6, the λ-dependent NHL team 5.5 NO cap.
  - P8, the Dabble slope.
  - P10, the kill test for fix A.
- **Unchanged and still unenforced:** P1 (`*PROT` 96c+) and P3 (width). The written Dec 29 report shows every Dec 28 ticket placed over a Pre-Flight BLOCK. Until those gates bind at placement, no research rule can show up in results.

---

## Appendix A. Exact programs (`jq`, read-only, outcomes dated ≤ Dec 26)

**A1. Dabble calibration by league, market and side** (unique legs; drops ticket ids dated Dec 27–29). The file is `data/iteration/dabble_2026-12-29/dabble_ledger.csv`.

```bash
jq -R -s -r 'split("\n")[1:] | map(select(length>0) | split(",")) | map(select(.[0] | test("^2026-12-2[789]") | not)) | map({k:(.[6]+"|"+.[11]+"|"+.[12]+"|"+.[13]+"|"+.[14]), d:.[11], lg:.[9], mk:.[12], side:.[14], res:.[17], p:(.[19]|tonumber? // null)}) | unique_by(.k) | map(select((.res=="win" or .res=="loss") and .p!=null)) | group_by(.lg+"|"+.mk+"|"+.side) | map(select(length>=25)) | map({c:(.[0].lg+"|"+.[0].mk+"|"+.[0].side), n:length, hit:((map(select(.res=="win"))|length)/length), p:(map(.p)|add/length)}) | .[] | [.c,.n,.hit,.p,(.hit-.p)] | @tsv' data/iteration/dabble_2026-12-29/dabble_ledger.csv
```

**A2. Clustered t for Dabble segments.** For each segment: residual r = y − p, summed by game (`.[10]`) or date (`.[11]`); t = Σr_g / √(Σr_g²). This is the same pipeline as A1, with `group_by(.g)|map(map(.r)|add)`.

**A3. Low-line NBA YES floors vs mid** (run in `research/claude_architect/reports/CLA-781_scripts/`).

```bash
jq -s -r 'def st: (length) as $n | (add/$n) as $m | (if $n>1 then ([.[]|(.-$m)*(.-$m)]|add/($n-1)) else 0 end) as $v | [$n, $m, (if $v>0 then $m/(($v/$n)|sqrt) else "na" end)]; map(select(.s=="nba" and .side=="yes" and .prop==true and .m!=null and .y!=null and .m>=0.80)) | map(. + {low:((.mk=="player_threes" and .thr==1) or (.mk=="player_rebounds" and .thr==2) or (.mk=="player_assists" and .thr==2)), mb:(if .m>=0.95 then "95+" elif .m>=0.90 then "90-95" else "80-90" end), tight:(.w<=2)}) | group_by([.low,.mb,.tight]) | map({k:"low=\(.[0].low) mid=\(.[0].mb) tight=\(.[0].tight)", n:length, hit:(map(.y)|add/length), mid:(map(.m)|add/length), g:(group_by(.g)|map(map(.y-.m)|add/length)|st)}) | .[] | [.k,.n,.hit,.mid,(.g|map(tostring)|join(" "))]|@tsv' g781.jsonl
```

**A4. Same-player multi-market joint vs product of mids** (same directory). The t is on per-game means.

```bash
jq -s -c 'map(select(.s=="nba" and .side=="yes" and .prop==true and .m!=null and .y!=null and .m>=0.80 and .w<=2)) | map(. + {pk:((.l|split("-"))[2])}) | group_by([.pk,.g,.mk]) | map(max_by(.m)) | group_by([.pk,.g]) | map(select(length>=2)) | map({g:.[0].g, joint:(map(.y)|reduce .[] as $v (1; .*$v)), prod:(map(.m)|reduce .[] as $v (1; .*$v))}) | {pg:length, joint:(map(.joint)|add/length), prod:(map(.prod)|add/length), per_game:(group_by(.g)|map(map(.joint-.prod)|add/length))}' g781.jsonl
```

**A5. NHL team 6+ goal base rates** (run in `research/claude_architect/reports/CLA-794_scripts/`).

```bash
jq -s -c 'def cell: {n:length, r6:(map(.y6)|add/length)}; {all:cell, by_lam:(group_by(if .lam<2.8 then "a" elif .lam<3.1 then "b" elif .lam<3.4 then "c" elif .lam<3.7 then "d" else "e" end)|map(cell)), strong_by_side:(map(select(.lam>=3.4))|group_by(.side)|map({side:.[0].side}+cell)), by_season:(group_by(.s)|map({s:.[0].s}+cell))}' nhl_tt6.jsonl
```

**Tool note.** I used only `jq`, `grep`, `cut`, `sort` and `uniq`. `python3` was not used. No SQLite file was opened.

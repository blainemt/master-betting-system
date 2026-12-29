# CLA-329 — Leg-Selection Rules: Self-created shot creation and efficiency (NBA-07)

**Worker:** Claude Architect (Worker 3) · **Date:** 2026-12-27 · **Mode:** research / spec / prototype only
**Catalog item:** NBA-07 in `research/discovery/niche_micro_stats_catalog.md` (line 61)
**Earlier briefs on this item:** CLA-144 (walk-forward study), CLA-145 (exact-share twin), CLA-234 and CLA-235 (prototypes)
**Scripts and outputs:** `research/claude_architect/reports/CLA-329_scripts/`

Evidence tags: **[M]** measured in this run, **[C]** carried from a named earlier brief, **[P]** proposal or arithmetic that was not tested.

---

## 1. What to do

**Self-created shot share does not pick a points leg, and self-created efficiency does not either. What sorts points floors is how far the rung sits below the player's scoring mean, measured in standard deviations. Use that distance as the gate, book every leg at its mid, and use the creation fields only for three narrow jobs listed below.**

Three earlier briefs found that creation share adds nothing to a calibrated ladder. This brief asked the remaining practical question: which explicit rules follow, and do today's tickets meet them? I built a model-free panel of 3,965 NBA player-games, tested each candidate rule on it, checked the survivors against 967 graded Kalshi legs and one forward day, and ran the resulting classifier on this morning's pool and today's 28 receipts. No result for December 27 was opened.

### 1.1 Rules the data supports

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | **Creation is not an inclusion test.** Do not add or drop a points floor because of the player's self-created share or efficiency band | none | Role-locked floors hit 94.8% (low band), 94.6% (mid), 95.6% (high); efficiency "hot" 95.5% vs "flat" 95.3% | [M] agrees with CLA-144, 145, 234 [C] |
| R2 | **SD cushion gate.** A points YES leg counts as a floor only at an SD cushion of 1.5 or more with a locked role; 2.0+ is strong, 2.5+ is anchor grade | `z = (mean20 − rung + 0.5) / max(sd20, 0.30 × mean20)` | Panel: 99.1% ± 0.5 at 2.5+, 97.3% ± 0.7 at 2.0–2.5, 96.0% ± 0.6 at 1.5–2.0, then a cliff to 87.2% ± 1.0 at 1.0–1.5, 76.1% at 0.5–1.0 and 56.2% under 0.5. Same order in both folds | [M] shadow |
| R3 | **Book at the mid, never at the class rate** | `p_book = (ask + bid) / 2` | On 967 real YES legs the mid scores Brier 0.1520, the class rate 0.1568. Real floor-grade legs quoted near 0.90 hit 90.0%, not 96% | [M] |
| R4 | **Switch player, never a tighter rung** | when the floor-grade rung is capped or absent | One rung tighter costs 7 to 17 points of hit rate (98.2 → 90.8, 97.2 → 85.3, 93.8 → 76.5) | [M] confirms the standing order |
| R5 | **Points floors multiply.** No correlation haircut for teammates or opponents | none | Teammates r = −0.037 ± 0.011, opponents +0.009 ± 0.010. Joint floor hits 87.73% vs 87.79% expected | [M] |
| R6 | **One points exposure per player per ticket; one player's points leg on at most 25% of a wave's dollars** | hard cap; 25% [P] | Today one leg carries 59.4% of the wave and five legs exceed 25% | [M] count, [P] threshold |
| R7 | **No points NO legs.** The star-creator cell is where they fail worst | veto | Star creators stayed under 35 points in 87.8% ± 1.6 of games; real NO legs at 35+ on them hit 79.7% against a mid of 85.1% | [M], and the standing order |
| R8 | **Dabble: a points leg needs two SDs of room** | More: line ≤ mean − 2 SD. Less: line ≥ mean + 2 SD (2.5 SD on high-creation players) | More 95.9% ± 0.6, Less 95.0% ± 0.4. At the lines Dabble usually posts (within 0.75 SD) a points leg hits 75% or less | [M] panel only |
| R9 | **Points-leg miss budget per ticket** | sum of (1 − mid) over points legs ≤ 0.25 / 0.35 / 0.50 / 0.65 on 100x / 250x / 500x / 1000x | Arithmetic, not an optimum. Today's tickets run 0.08 to 1.10 | [P] |

### 1.2 Findings that change current practice

1. **None of this morning's 56 Protected points legs is anchor grade or strong grade.** Three are floor grade at all (Randle 10+, Jaylen Brown 10+, Brunson 15+). Thirty-one sit in the 87% class at a mean ask of 0.895. Twenty-one are not floors at all (cushion under 1.0, where the panel rate is 76% down to 56%) at a mean ask of 0.855 [M]. The pool shows one rung per player with asks capped at 0.96, so the deeper rungs the gate wants were never in front of the builder.
2. **One points leg rides on 59% of today's stake.** Brunson 15+ is on 16 of 28 tickets ($48.05 of $80.88). Harden 10+ carries 44.0%, Randle 10+ 42.6%, Keyonte George 10+ 29.9%, Cedric Coward 10+ 28.7% [M].
3. **Three tickets carry more than 0.9 expected points misses** from their points legs alone (`D27_PROT_B_500X` 1.10, `D27_PROT_A_1000X` 1.03, `D27_PROT_B_1000X` 0.93). The chance that every points leg on those tickets hits is 31% to 37% at the mids [M].
4. **Four tickets hold points NO legs** (nine distinct legs on the Protected series, asks 0.90–0.94, tag `D27_NBA_NO90`). None is on a star creator. Four of the nine sit less than 1.5 SD above the player's mean, where the panel rate is under 90%. The runbook bans player NO ceilings; the receipts do not say whether Blaine asked for these, so I am flagging it, not judging it [M].
5. **Protection covers at most one floor miss in five.** Of 117 missed floors on the panel, 22 came with the player under 60% of his usual minutes. The other 95 were healthy players at normal minutes who shot too little or too poorly; 69 missed by one or two points [M].

### 1.3 What the data does not support

- Any use of the creation band on YES floors. The raw gap (high 95.1%, low 92.8%) is a role effect and disappears among role-locked players [M].
- Any use of self-created efficiency, hot or cold [M]. CLA-144 rejected it outright [C].
- The claim that the SD gate beats the price. On real legs it does not separate better than the mid, and one sub-result points the wrong way: legs in the lowest class asked at 0.90+ hit 27 of 28 [M]. The gate is a way to find and label legs, not an edge over the quote.
- A team, game or "two creators share one ball" cap. Two high-creation teammates correlate at −0.061 ± 0.034, which helps a ticket slightly and needs no rule [M].
- The ratio cushion (mean ÷ rung) used in sibling briefs. For points it is not rung-neutral: at a ratio of 2.0–2.5 a 5+ rung hits 88.2% and a 10+ rung 93.9% [M].

**Dollars moved by this work: $0.** Every output row carries `promoted: false`, `action: "NONE"`, `leg_adjust_pp: 0`, `max_stake_change_usd: 0`.

---

## 2. Scope, data and method

### 2.1 Scope and standing rules

- **Sports.** Self-created shot creation is a basketball play-by-play concept. The rules cover the NBA. NFL, NHL, NCAAF and MLB have no such field, so nothing here applies to them. NCAAB play-by-play on disk lacks the shot-type text [C: CLA-234], and NCAAB legs are barred from live tickets by standing order. Soccer, tennis, UFC and every other sport are out of scope.
- **Protected Picks** stays on for every Kalshi parlay, and every YES player prop must be on a `*PROT` series. The classifier marks any other YES prop `YES_PROP_WITHOUT_PROT` and vetoes it.
- **Dabble** slips are exactly 16 legs.
- **Capped rungs.** When a safer rung is at its cap, the rule is to switch player (R4).
- **Objective.** Leg hit probability and calibration, not quote EV. Stakes are in dollars.
- **Safety.** No SQLite database, `-wal` or `-shm` file was opened. No production file was edited, no daemon restarted, no bet or RFQ made, nothing committed or pushed. Today's pool and receipts were read for quotes and ticket structure only; no December 27 result was read.

### 2.2 Data

| Input | Path | Use | Size |
|---|---|---|---|
| Player-games with creation counts | `CLA-234_scripts/pg234.jsonl` | panel outcomes and windows | 7,578 player-games, 344 games, Oct 20–Dec 25 |
| Strictly-earlier creation features | `CLA-234_scripts/feat234.jsonl` | bands, star flag, efficiency level | same rows |
| Panel built here | `CLA-329_scripts/panel329.jsonl` | every rule test | 3,965 player-games with 8+ earlier games |
| Graded Kalshi points legs | `CLA-234_scripts/legs234.jsonl` | real-leg check | 3,753 legs, Dec 3–25; 967 tight-quote YES legs used |
| Forward day | `CLA-234_scripts/legs_audit_2026-12-26.jsonl` | Dec 26 Protected floors | 41 legs with history |
| Today's pool | `data/prewarm_pool/pool_20261227T1157.json` | pre-game lint | 56 Protected points legs |
| Today's receipts | `data/real_bets/2026-12-27_*.json` | ticket lint | 28 tickets, $80.88 |
| Today's shadow feed | `CLA-234_scripts/shadow_nba07_2026-12-27.jsonl` | bands, injury status, minutes projection | 424 players |

**Gaps.** The summary folder has no games for Nov 18–30 or Dec 22, 23 and 26. Windows are built from games on disk. For today's slate, 47 of the 56 pool legs belong to players whose team has played since their last game on disk (`STALE_HISTORY`).

### 2.3 Definitions

- **mean20, sd20, min20.** Mean and sample SD of points, and mean minutes, over the player's last 20 games on disk before the slate (at least 8).
- **SD cushion.** `z = (mean20 − rung + 0.5) / max(sd20, 0.30 × mean20)`. The half point is a continuity correction. The 0.30 floor stops a lucky quiet stretch from inflating the cushion.
- **Role-locked.** Mean minutes of 24 or more and a starter in at least 80% of the window; when a production minutes projection exists it must be at least 85% of the window mean.
- **Classes.** `ANCHOR` z ≥ 2.5; `STRONG` 2.0–2.5; `SOLID` 1.5–2.0 and role-locked; `THIN` 1.0–1.5, or 1.5–2.0 without a locked role; `NOT_FLOOR` under 1.0.
- **Creation bands** are CLA-144's fixed cuts on self-created share of attempts (low ≤ 0.2274, high > 0.3400) [C]. A **star creator** is a high-band player whose mean20 is 20 or more.
- **Efficiency heat.** Self-created effective field-goal rate over the last 10 games minus the player's shrunk season level; hot is +0.06 or more, cold −0.06 or less, among players with 20+ self-created attempts in those games.

### 2.4 Method

The panel is model-free: each rule is a fixed function of earlier games, applied to the next game. Nothing is fitted, so every row is out of sample for its features. Fold A is early November to Nov 17; fold B is Dec 1–25. Standard errors are clustered by slate date; pair correlations are clustered by game. Hit rates are reported with sample sizes; real-leg cells add mean ask, mean mid and Brier score.

Two honesty notes. First, the class cut points (1.0, 1.5, 2.0, 2.5) and the 0.30 SD floor were chosen after looking at both folds. The folds show the ordering is stable; they are not a holdout for the cuts. Second, this run examined about 50 contrasts (four classifier variants, three filters, nine heat cells, nine pair cells, nine NO cells, twelve Dabble distances, band splits). A single contrast needs |z| of about 3.3 to stand out from that many looks.

### 2.5 What ran

| Item | Status |
|---|---|
| Panel build and 14 analysis passes | Ran as inline jq. Outputs saved (`p*.json`, `r*.json`, `f*.json`). |
| Stage S0 (player state), S1 (leg rules), S2 (ticket lint) | Ran on today's pool and receipts. |
| Python | Refused in this runner. A port and a unittest file were written and desk-checked against the jq; neither was executed (section 6.4). |
| Web sources | Not used. |

---

## 3. Evidence

### 3.1 Creation band adds nothing to a floor [M]

One floor per player-game: the highest rung with mean20 at least twice the rung.

| Group | Low band | Mid band | High band |
|---|---|---|---|
| All players | 92.8% ± 1.3 (461) | 92.1% ± 1.1 (484) | 95.1% ± 0.6 (930) |
| Role-locked | 94.8% ± 1.2 (329) | 94.6% ± 1.4 (331) | 95.6% ± 0.7 (708) |
| Mean minutes 28+ | 95.6% ± 0.8 (568, low and mid) | | 95.7% ± 0.7 (692) |
| mean20 of 10–15 | 90.4% ± 1.2 (636, low and mid) | | 92.1% ± 1.4 (280) |
| mean20 of 15–20 | 96.8% ± 1.0 (218, low and mid) | | 97.7% ± 0.9 (264) |
| mean20 of 20+ | 96.7% ± 1.8 (91, low and mid) | | 95.3% ± 0.9 (386) |

The raw 2.3-point gap between high and low is a role effect: high-creation players are mostly starters. Hold role or scoring level fixed and the gap is under one point with no consistent sign. The same holds at a fixed SD cushion (section 3.3): at 1.5–2.0 the low band hits 97.6% ± 1.4, the high band 95.9% ± 0.8, star creators 96.0% ± 1.0.

### 3.2 Self-created efficiency heat adds nothing [M]

1,651 player-games with at least 20 self-created attempts in the previous 10 games.

| Tier | Games | Next-game points minus mean20 | Floor hit (mean ≥ 2 × rung) |
|---|---|---|---|
| Hot (≥ +0.06) | 149 | +0.38 ± 0.47 | 95.5% ± 1.8 (112) |
| Flat | 1,225 | +0.53 ± 0.18 | 95.3% ± 0.6 (1,105) |
| Cold (≤ −0.06) | 277 | +0.35 ± 0.34 | 92.2% ± 2.0 (217) |

Hot shooters do not give points back the next game, and cold shooters do not lose a floor by a margin the sample can see (−3.1 ± 2.1, z −1.5). Star creators in a hot stretch scored 2.8 ± 1.5 under their mean, but that is 16 games. Hot players beat their own 10-game mean only 42% of the time, which is ordinary regression of a short window and a reason to use the 20-game mean, not the last 10.

### 3.3 The SD cushion sorts floors, in both folds and at every rung [M]

Every 5-point rung with at least half an SD of room, 4,677 rung cells.

| SD cushion | Cells | Hit rate | Fold A | Fold B | 5+ | 10+ | 15+ | Role-locked | Not locked |
|---|---|---|---|---|---|---|---|---|---|
| under 1.0 (with half a raw SD of room) | 1,600 | 77.6% ± 1.2 | 76.0% | 78.5% | 78.0% | 79.6% | 75.1% | 78.2% | 76.9% |
| 1.0–1.5 | 1,376 | 87.2% ± 1.0 | 85.5% | 88.2% | 88.7% | 83.2% | 88.6% | 88.4% | 83.6% |
| 1.5–2.0 | 904 | 96.0% ± 0.6 | 95.7% | 96.3% | 96.4% | 95.9% | 93.1% (58) | 96.4% | 93.4% (122) |
| 2.0–2.5 | 476 | 97.3% ± 0.7 | 95.7% | 98.3% | 96.5% | 99.2% (119) | 10 of 10 | 97.3% | 97.4% (39) |
| 2.5 and over | 321 | 99.1% ± 0.5 | 98.6% | 99.4% | 99.0% | 10 of 10 | — | 99.1% | — |

The step from 1.0–1.5 to 1.5–2.0 is 8.8 points (z about 7.5) and appears in each fold. Rungs of one player-game are stacked in this table, so the standard errors are somewhat too small; the fold columns are the safer read.

The first row leaves out rungs with less than half a raw SD of room. A check pass that applies the classifier exactly as the stage does (`p9_final_class_rates.json`, every rung with a cushion of 0 or more) gives: ANCHOR 99.1% (321), STRONG 97.3% (476), SOLID 96.4% ± 0.6 (782; folds 96.3% and 96.5%), THIN 87.7% ± 0.9 (1,498), and NOT_FLOOR 65.5% ± 0.7 (4,127), which splits into 76.1% ± 1.0 at a cushion of 0.5–1.0 (1,920) and 56.2% ± 0.8 under 0.5 (2,207). The stage carries 0.776 as the NOT_FLOOR label; that describes the upper half of the class only.

Two variants were tried and dropped. The raw SD without the 0.30 floor gives a flatter table (95.3%, 95.5%, 98.1%, 99.1% for the top four bins) and a weak 15+ column (89.5% at 1.5–2.0). The ratio cushion is not rung-neutral, as noted in 1.3.

A filter that helped only in one place: a player who never scored below the rung in his window hit 93.3% and 93.6% in the two folds at a ratio cushion of 2.0–2.5, against 86.7% and 89.2% for players who had. It added nothing at deeper cushions. It is logged in the shadow row (`pmin20`) and is not part of the class.

### 3.4 One rung tighter costs 7 to 17 points [M]

| Floor rung chosen at | Hit rate | Next rung up (5 points tighter) | Cost |
|---|---|---|---|
| mean ≥ 3 × rung | 98.2% ± 0.4 (959) | 90.8% | −7.4 |
| mean ≥ 2.5 × rung | 97.2% ± 0.4 (1,349) | 85.3% | −11.9 |
| mean ≥ 2 × rung | 93.8% ± 0.5 (1,875) | 76.5% | −17.3 |

This is the evidence behind the standing order: when the safe rung is capped, another player's safe rung keeps the hit rate and the same player's next rung does not.

### 3.5 Real Kalshi legs: the mid already knows [M]

967 YES points legs on the standard series, Dec 3–25, 15 dates, bid present and width under 5c, classed from games before each date.

| Class | Legs | Hit rate | Mean ask | Mean mid | Hit − mid | z (date) |
|---|---|---|---|---|---|---|
| STRONG | 2 | 2 of 2 | 0.905 | 0.900 | — | — |
| SOLID | 40 | 90.0% | 0.902 | 0.895 | +0.5 | 0.1 |
| THIN | 278 | 85.6% | 0.854 | 0.847 | +1.0 | 0.5 |
| NOT_FLOOR | 647 | 77.3% | 0.784 | 0.776 | −0.3 | −0.3 |
| All | 967 | 80.2% | 0.809 | 0.801 | +0.1 | 0.1 |

Three things follow.

- **The mid is calibrated in every class.** Brier score is 0.1520 at the mid and 0.1568 at the class rate. The class rate must not be booked.
- **The panel rate does not transfer to quoted legs.** SOLID legs hit 96% on the panel and 90% here. The legs the tracker holds in that class are the ones the market marked down to about 0.90, and the market was right. A floor-grade leg quoted well under its class rate is a warning, not a bargain; the classifier notes it as `PRICE_BELOW_CLASS`.
- **At asks of 0.90 and over the classes do not separate.** SOLID 23 of 25 (mid 0.917); THIN 69 of 81, 85.2% against a mid of 0.907 (z −1.5); NOT_FLOOR 27 of 28. THIN and NOT_FLOOR together hit 88.1% against 0.907 (z −0.9). Nothing here is significant, and the NOT_FLOOR cell contradicts the gate.

There is no real ANCHOR leg in the ledger. The tracker's YES quotes top out at an ask of 0.97 and a ratio cushion of 3.0. The 99.1% and 97.3% rates describe rungs that were never quoted to us, which is why promotion (section 7) starts with collecting those quotes.

### 3.6 Forward day, December 26 [M]

41 Protected YES points legs with 8+ games of history, graded in the combo ledger.

| Class | Legs | Hits | Mean ask |
|---|---|---|---|
| SOLID | 4 | 4 | 0.945 |
| THIN | 12 | 10 | 0.880 |
| NOT_FLOOR | 25 | 21 | 0.872 |

All six misses had an SD cushion of 1.01 or less. THIN and NOT_FLOOR together hit 31 of 37 (83.8%) against a mean ask of 0.875. One date, direction as expected, nothing proven.

### 3.7 Independence [M]

Standardised points residuals, players averaging 20+ minutes, 228 games.

| Pair type | Pairs | Correlation |
|---|---|---|
| Teammates, all | 6,470 | −0.037 ± 0.011 |
| Teammates, both high-creation | 746 | −0.061 ± 0.034 |
| Star creator with a teammate | 1,798 | −0.057 ± 0.027 |
| Two star creators on one team | 61 | +0.02 ± 0.12 |
| Opponents, all | 7,258 | +0.009 ± 0.010 |
| Opposing star creators | 149 | +0.07 ± 0.09 |
| Opposing 18+ scorers | 388 | +0.10 ± 0.06 |

Floor outcomes agree. Teammate floor pairs both hit 87.73% of the time against 87.79% if independent (2,991 pairs; 10 double misses against 11.8 expected). Opponent pairs: 88.80% against 88.81% (3,561 pairs; 10 against 10.8). Points floors multiply. The teammate correlation is real but small and negative, so stacking teammates does not raise ticket risk.

Same-player stacks are different. A points floor, a points-rebounds-assists floor and a threes floor on one player fail together; stacked same-player legs ran 3.8 points under their product [C: CLA-282]. Hence one points-linked exposure per player per ticket.

### 3.8 Right tail and NO ceilings [M]

Share of games in which the player stayed under the rung (the NO side wins):

| Group | Games | Under 30 | Under 35 | Under 40 |
|---|---|---|---|---|
| Star creators | 386 | 75.9% ± 1.8 | 87.8% ± 1.6 | 95.3% ± 1.0 |
| Other 20+ scorers | 91 | 80.2% ± 4.3 | 91.2% ± 2.8 | 96.7% ± 1.8 |
| 15–20 scorers | 482 | 93.6% ± 1.0 | 98.8% ± 0.4 | 99.8% ± 0.2 |

For star creators a 35+ rung less than 10 points above the mean held in 81.0% ± 3.7 of games (142); 10–15 above, 91.6% ± 2.0 (239).

Real NO legs on star creators (tight quotes, all asks): 184 of 238 (77.3%) against a mid of 0.802; at rung 35+, 63 of 79 (79.7%) against 0.851 (z −1.0 by date). At asks of 0.90+ the 35+ cell was 11 of 19 [C: CLA-234]. The direction is consistent and not significant. It supports the standing ban on player NO ceilings and the watch note `STAR_CREATOR_35PLUS_NO`.

Breakouts in relative terms are the same in every band: a game at 1.5 times the mean happened 13.2% (high), 15.7% (mid), 14.3% (low). In absolute terms high-creation players reach mean + 10 more often (9.9% ± 0.8 against 5.6% ± 1.2) because their means and SDs are larger. Creation share is not a breakout signal beyond scoring level [C: CLA-144].

### 3.9 Why floors miss, and what protection covers [M]

117 missed floors (mean ≥ 2 × rung, one per player-game):

| Cause | Misses | Share |
|---|---|---|
| Minutes under 60% of usual | 22 | 19% |
| Normal minutes, shot attempts under 70% of usual | 58 | 50% |
| Normal minutes and attempts, poor shooting | 37 | 32% |

69 of the 117 fell one or two points short. No creation band stands out: short minutes account for 9 of 46 misses in the high band, 9 of 38 in the mid band and 4 of 33 in the low band. The Protected rule printed on today's receipts (an NFL leg; the NBA wording was not read) pays the pre-game fair price only when a player takes part in the first half and not after it. At best that reaches the 22 short-minutes misses. Protection is not a reason to accept a thinner cushion.

### 3.10 Dabble line distance [M]

Lines set z SDs from mean20 (raw SD), 2,465 player-games with a mean of 8+.

| Distance | More (line below the mean) | Less (line above the mean) | Less, low band | Less, high band |
|---|---|---|---|---|
| 0 | 48.3% ± 0.8 | 51.7% ± 0.8 | 55.1% | 48.6% |
| 0.75 SD | 75.3% ± 1.0 | 75.5% ± 0.7 | 79.0% | 73.2% |
| 1.0 SD | 82.8% ± 0.7 | 82.2% ± 0.7 | 84.3% | 80.6% |
| 1.5 SD | 91.5% ± 0.7 | 89.9% ± 0.6 | 91.8% ± 0.9 | 88.2% ± 1.0 |
| 2.0 SD | 95.9% ± 0.6 | 95.0% ± 0.4 | 95.5% ± 0.6 | 94.0% ± 0.6 |

More legs behave the same in every band from 1 SD out. Less legs on high-creation players run 1.5 to 3.7 points under low-creation players at the same distance (z 2.7 at 1.5 SD, 1.8 at 2 SD): their right tail is fatter. Dabble's NBA points lines sat within 0.75 SD of the mean on 22 of 25 legs [C: CLA-235]. Sixteen legs at 75.3% all hit 1.1% of the time; at 91.5%, 24%; at 95.9%, 51%. Only 20 graded Dabble points legs match the feed [C: CLA-144], so none of this is tested on Dabble's own lines.

---

## 4. The rules

Rule IDs are the codes the shadow feed and the lint print. Everything is shadow-only until section 7 is met and Blaine says yes.

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Inclusion**

| ID | Rule | Threshold |
|---|---|---|
| K-IN-1 | Series and side | YES on `KXNBAPTSPROT` only |
| K-IN-2 | History | 8+ earlier games; otherwise `NO_HISTORY` → review |
| K-IN-3 | SD cushion gate | `ANCHOR` z ≥ 2.5; `STRONG` 2.0–2.5; `SOLID` 1.5–2.0 with a locked role. These are floors. `THIN` and `NOT_FLOOR` are priced legs, not floors |
| K-IN-4 | Role lock | mean minutes ≥ 24, starter in ≥ 80% of the window, minutes projection ≥ 85% of the window mean when one exists |
| K-IN-5 | Quote | bid ≥ 0.30; width over 5c → review |
| K-IN-6 | Fresh history | no team game missing after the player's last game on disk; otherwise `STALE_HISTORY` → review |
| K-IN-7 | Timing | pre-game only, built after the injury report |
| K-IN-8 | Creation fields | not used for inclusion (R1) |

**Booked probability:** `p_book = mid`. Class rates (0.991, 0.973, 0.96, 0.872, 0.776) are gate labels only. The last one fits cushions of 0.5–1.0; under 0.5 the panel rate is 56%.

**Vetoes and review notes**

| ID | Code | Trigger | Action |
|---|---|---|---|
| K-V-1 | `NO_SIDE_PLAYER_PROP` | any points NO leg | veto (standing order; section 3.8) |
| K-V-2 | `YES_PROP_WITHOUT_PROT` | YES points leg off the Protected series | veto |
| K-V-3 | `PLAYER_OUT` | listed out or doubtful | veto |
| K-V-4 | `EMPTY_BOOK` | no bid, or bid under 0.30 | veto |
| K-R-1 | `INJURY_TAG` | any other injury listing | review |
| K-R-2 | `PRICE_BELOW_CLASS` | floor-grade leg asked more than 4c under its class rate | review: the market knows something (section 3.5) |
| K-R-3 | `MINUTES_PROJECTION_LOW` | projection under 85% of window minutes | review, and the role lock fails |
| K-R-4 | `WIDE_QUOTE`, `STALE_HISTORY`, `NOT_MATCHED` | as named | review |
| K-N-1 | `ASK_ABOVE_CLASS_RATE` | THIN or NOT_FLOOR leg asked more than 3c above its class rate | information: count it against the miss budget at its mid |
| K-N-2 | `STAR_CREATOR_35PLUS_NO` | NO at 35+ on a star creator | information on top of K-V-1 |

**Exposure caps**

| ID | Cap | Value | Basis |
|---|---|---|---|
| K-X-1 | Points-linked legs per player per ticket | 1 (points, PRA and threes count as one) | [C: CLA-282] |
| K-X-2 | One player's points leg across a wave | ≤ 25% of the wave's dollars, which is one ticket of a four-ticket ladder | [P]; standing order to vary players |
| K-X-3 | Capped or missing floor rung | take another player's floor-grade rung; never the same player's next rung up | section 3.4 |
| K-X-4 | Points-leg miss budget, sum of (1 − mid) | 0.25 (50x, 100x), 0.35 (250x), 0.50 (500x), 0.65 (1000x) | [P] arithmetic |
| K-X-5 | Priced points legs per ticket | 0 on 50x and 100x; 1 on 250x; 2 on 500x; 3 on 1000x | [P] |

**Independence**

- Points floors of teammates and of opponents multiply; no haircut and no team or game cap (section 3.7).
- A points floor does not raise a ticket's multiple in any useful way. An anchor at 0.98 multiplies the ticket by 1.02. Its job is to cost almost no hit probability; the multiple comes from the vetted independent tail boosters. A THIN leg at 0.895 multiplies by 1.117 and, at its mid of 0.877, costs 12.3 points of hit probability to do so.
- A points YES floor and a NO-over tail booster on the same game were not measured here. The same-game overlay was null in CLA-104 [C]. The lint lists same-game pairs and takes no action.

### 4.2 Dabble 16-leg slips

| ID | Rule | Threshold | Basis |
|---|---|---|---|
| D-1 | Slip size | exactly 16 legs; `dabble_sixteen_ok` false otherwise | standing order |
| D-2 | Points More | line ≤ mean20 − 2 × sd20 | 95.9% ± 0.6 [M] |
| D-3 | Points Less | line ≥ mean20 + 2 × sd20; 2.5 × on high-creation players | 95.0% ± 0.4; high band 94.0% [M] |
| D-4 | Lines within 1 SD of the mean | not eligible for a 16-leg slip, whatever the model says | 83% or less per leg [M] |
| D-5 | Less on a star creator at any line under mean + 15 | veto | under-40 rate 95.3%, under-35 87.8% [M] |
| D-6 | One leg per player; history and injury checks as K-IN-2, K-V-3, K-IN-6 | — | — |
| D-7 | Booked probability | Dabble's no-vig price where recorded; the market price was the calibrated number on Dabble legs | [C: CLA-088] |

If a slate cannot supply 16 legs that pass, the honest output is "no slip that meets the rule", with the best 16 listed and their product shown.

### 4.3 Pre-bet audit and post-mortem

**Pre-bet.** Run S0, S1 and S2 on the final pool after the injury report. Print per ticket: points legs by class, veto and review codes, expected points misses, the all-hit probability at mids, and each player's share of the wave. A ticket with any veto code, or over K-X-2 or K-X-4, is reported; the lint blocks nothing.

**Post-mortem.** For each missed points leg record: class and z at placement, cause (minutes under 60% of the window mean, attempts under 70%, or shooting), points short, whether protection applied, and the creation band. Append graded rows to the shadow ledger; section 7 reads from it.

---

## 5. Worked examples

### 5.1 This morning's pool, before any tip [M]

`pool_20261227T1157.json`, 56 pre-game Protected points legs, one rung per player, asks 0.80–0.96.

| Class | Legs | Mean ask | Mean mid | Star creators |
|---|---|---|---|---|
| ANCHOR | 0 | — | — | — |
| STRONG | 0 | — | — | — |
| SOLID | 3 | 0.943 | 0.922 | 3 |
| THIN | 31 | 0.895 | 0.877 | 8 |
| NOT_FLOOR | 21 | 0.855 | 0.838 | 2 |
| NO_HISTORY | 1 | 0.820 | 0.795 | — |

The 56 asks sum to 49.3 expected hits, the mids to 48.3 and the class rates to about 47.0. The last figure uses 0.776 for every NOT_FLOOR leg, which flatters the two legs with a cushion under 0.5 (Suggs 10+ at 0.88, z 0.44; Miller 15+ at 0.89, z 0.42). Thirty-four legs carry `ASK_ABOVE_CLASS_RATE`. As run, 49 legs are `REVIEW` because of stale history; with fresh history the verdicts would be 3 `FLOOR`, 45 `PRICED_LEG`, 8 `REVIEW`.

### 5.2 One leg, step by step [M]

Jalen Brunson 15+ points, Protected, ask 0.93, bid 0.90.

- mean20 26.55, sd20 6.34, mean minutes over 24, starter throughout. SD used: max(6.34, 0.30 × 26.55 = 7.97) = 7.97.
- z = (26.55 − 15 + 0.5) / 7.97 = 1.51 → `SOLID`, role-locked → verdict `FLOOR` (with `STALE_HISTORY` today).
- `p_book` = (0.93 + 0.90) / 2 = 0.915. Not 0.96.
- Creation band high, star creator. Neither changes anything.

The same player's other rungs: 20+ gives z = 0.89, `NOT_FLOOR` (the standard series quoted it 0.75 this morning, in line with the 78% class). 10+ would give z = 2.14, `STRONG`. An anchor needs a rung of 7 or less, so 5+. Whether Kalshi lists a Protected 10+ for Brunson could not be checked: the pool keeps one rung per player and the tracker snapshot starts at 15+.

### 5.3 Capped rung [M]

Brunson 15+ sits on 16 tickets, 59.4% of the wave, against a cap of 25%. Under K-X-3 the next ticket does not take Brunson 20+ (z 0.89; one rung tighter costs 12 to 17 points). It takes another player's floor-grade rung: Randle 10+ (z 1.76) or Jaylen Brown 10+ (z 1.71). Randle is himself at 42.6%, so today's honest answer for a fourth ticket is Brown, and after Brown "no floor-grade points leg left; use another market or leave the slot empty".

### 5.4 Today's receipts, linted before any result [M]

28 tickets, $80.88. Points legs: 113 ticket-leg rows, 27 distinct YES legs and 9 distinct NO legs. No ticket repeats a player among its points legs.

| Check | Result |
|---|---|
| YES legs by class | SOLID 3, THIN 15, NOT_FLOOR 9, ANCHOR 0, STRONG 0 |
| K-X-2 wave cap (25%) | exceeded by Brunson 15+ (59.4%, $48.05), Harden 10+ (44.0%, $35.58, THIN), Randle 10+ (42.6%, $34.47), Keyonte George 10+ (29.9%, $24.16, THIN), Cedric Coward 10+ (28.7%, $23.25, NOT_FLOOR, z 0.91) |
| K-X-4 miss budget | exceeded on 11 of 28 tickets |
| Largest expected points misses | `D27_PROT_B_500X` 1.10 (8 legs, all-hit 0.307); `D27_PROT_A_1000X` 1.03 (7 legs, 0.328); `D27_PROT_B_1000X` 0.93 (7 legs, 0.368) |
| Smallest | `D27_PROT_C90_50X` 0.08 (1 leg, 0.915) |
| K-V-1 NO side | 18 rows on the four `D27_NBA_NO90` tickets |

The nine NO legs, with the distance of the rung above mean20 in raw SDs: Dybantsa under 30 (2.57), Harper under 35 (2.00), Jokić under 35 (1.83), Markkanen under 30 (1.77), Miller under 35 (1.64), Dosunmu under 30 (1.49), Herro under 30 (1.46), Coward under 30 (1.22), George under 30 (1.13). The panel's Less rate is 95.0% at 2 SD, 89.9% at 1.5 and 82.2% at 1. The asks are 0.90–0.94.

### 5.5 A four-ticket ladder in dollars [P]

Four $2.50 tickets ($10.00). Suppose each needs four points legs.

| Points legs on each ticket | All four hit, at class rates | Expected points misses |
|---|---|---|
| 4 ANCHOR | 96.4% | 0.04 |
| 4 STRONG | 89.6% | 0.11 |
| 4 SOLID | 84.9% | 0.16 |
| 4 THIN | 57.8% | 0.51 |
| 4 NOT_FLOOR (cushion 0.5–1.0) | 36.3% | 0.90 |

With four THIN legs per ticket, $4.22 of the $10.00 is already lost to points legs in expectation before any booster is asked to hit; with four SOLID legs, $1.51. The cap K-X-2 means no one player's leg is on more than one of the four tickets ($2.50).

### 5.6 Dabble [M] for the distances, [P] for the slip

The Dabble distances use the raw sd20, as tested, and the line is the half point above the rounded-down threshold. Brunson (mean20 26.55, sd20 6.34) at a posted line of 26.5 is zero SDs from his mean: More hits about 48%. He qualifies under D-2 only at 13.5 or lower (26.55 − 2 × 6.34 = 13.9), and under D-3 at 39.5 or higher, or 42.5 as a high-creation player (2.5 SD). A role player with mean20 11.2 and sd20 4.9 qualifies for More only at 1.5. Dabble rarely posts such lines, which is the point: under these rules NBA points legs seldom belong on a 16-leg slip.

### 5.7 Post-mortem, December 26 [M]

Six Protected points floors missed: Alexander-Walker 15+ (z 1.01, ask 0.86), Jenkins 10+ (1.01, 0.85), Wells 5+ (0.75, 0.83), Sanders 5+ (0.62, 0.80), Wagler 10+ (0.52, 0.82), Suggs 10+ (0.44, 0.91). Every one was THIN or NOT_FLOOR. The four SOLID legs (Powell, Porter, Bane, Barrett 10+, asks 0.92–0.96) all hit.

---

## 6. Prototype

### 6.1 Stages

| Stage | File | Input | Output |
|---|---|---|---|
| S0 | `s0_state.jq` | player-games before the slate | `state329_<date>.jsonl`: mean20, sd20, min, minutes, starter share per player |
| S1 | `s1_leg_rules.jq` | pool or receipt legs + shadow feed + state | `shadow_legrules_<stamp>.jsonl`: one row per leg |
| S2 | `s2_ticket_lint.jq` | S1 rows with ticket tags | `d27_ticket_lint.json`: tickets, exposure, NO legs |

### 6.2 Pseudocode

```
for each player with games before the slate:
    w = last 20 games on disk
    mean20, sd20 = mean, sample SD of points; mm = mean minutes; st = starter share

for each pre-game points leg:
    join player by Kalshi game code + player token (digits stripped)
    if no history or fewer than 8 games: class = NO_HISTORY
    else:
        z = (mean20 - rung + 0.5) / max(sd20, 0.30 * mean20)
        role = mm >= 24 and st >= 0.8 and (projection is null or projection >= 0.85 * mm)
        class = ANCHOR if z >= 2.5 else STRONG if z >= 2
                else SOLID if z >= 1.5 and role else THIN if z >= 1 else NOT_FLOOR
    notes = veto, review and information codes of section 4.1
    verdict = VETO if any veto code
              else REVIEW if NO_HISTORY or any review code
              else FLOOR_ANCHOR | FLOOR | PRICED_LEG by class
    p_book = (ask + bid) / 2            # never the class rate
    emit row with promoted=false, action="NONE"

for each ticket:
    count classes; expected_misses = sum(1 - p_book); p_all = product(p_book)
for each distinct leg:
    usd = sum of stakes of tickets holding it; share = usd / wave stake
```

### 6.3 Shadow-output schemas

**Leg row — `cla329.nba07.legrules.v1`**

| Group | Keys |
|---|---|
| Identity | `schema_version, slate_date, ticket_tag, ticket_stake, ticker, series, side, player, game_key, k` |
| Quote | `ask, bid, mid, model_p` |
| History | `athlete_id, n_games, last_game, pm20, ps20, pmin20, mm20, stsh20, proj_min` |
| Gate | `z_cushion, ratio_cushion, role_locked, class, class_rate` |
| Creation (logged, not used) | `sca_band, star_creator` |
| Availability | `injury_status` |
| Result | `notes[], verdict, verdict_if_fresh, p_book` |
| Control | `promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0` |

`verdict` is one of `FLOOR_ANCHOR, FLOOR, PRICED_LEG, REVIEW, VETO`. `verdict_if_fresh` is the same with `STALE_HISTORY` ignored, so a reader can see what the missing games are hiding.

**Ticket lint — `cla329.nba07.ticketlint.v1`**

- `wave_stake_usd`
- `tickets[]`: `tag, stake, pts_legs, yes, no, floor_anchor, floor, thin, not_floor, no_hist, exp_miss_mid, p_all_mid, p_all_ask, dup_player`
- `exposure[]`: `leg, ask, bid, class, z, star, band, tickets, usd, share`
- `no_side[]`: `leg, ask, pm20, ps20, star, tickets, gap`
- `class_counts[]`

**Post-mortem row (to add when legs are graded)** — the leg row plus `y, actual_points, actual_minutes, actual_fga, miss_cause, points_short, protection_applied`.

| Reader | Reads | How |
|---|---|---|
| Parlay builder | leg rows | sort candidates by class, then mid; request deeper rungs for players whose only quoted rung is THIN |
| Dabble builder | state file | compute the 2-SD lines of D-2 and D-3 per player |
| Pre-bet audit | ticket lint | print codes, miss budget and wave shares |
| Post-mortem | graded leg rows | section 7 counters |

### 6.4 Packaging and review

A second pass saved the three stage programs, re-ran each from the saved text and compared the output with the stored files.

| Check | Result |
|---|---|
| S0, S1 (pool), S1 (receipts), S2 re-run from the saved bodies | byte-identical to the stored outputs |
| Passes p7 and p8 re-run from `passes.md` | byte-identical; the other pass bodies are copies and were not re-run |
| Fixtures (`tests/`) | 5 fixture files, 7 expected outputs; eight cushion values and classes checked by hand, including a leg exactly on the 1.5 cut |
| Python port and unittest | written and desk-checked against the jq; **never executed** (the runner refused Python) |

That pass found six defects in the stage programs as first run. Corrected copies are `s1_leg_rules_fixed.jq` and `s2_ticket_lint_fixed.jq`; use those.

| # | Defect | Effect on today's numbers |
|---|---|---|
| 1 | A NO-side leg was classed from the YES-side cushion and came out `NOT_FLOOR` with a spurious `ASK_ABOVE_CLASS_RATE`. Corrected class: `NO_SIDE`, no rate | 18 of 113 receipt rows change class; verdict stays `VETO`. Ticket rows, wave total, class counts and exposure dollars are identical. The pool has no NO legs |
| 2 | Player tokens carry no jersey number. Jalen Williams and Jaylin Williams share one key in today's feed and the later row wins silently. Corrected: resolve by name, else `AMBIGUOUS_TOKEN` | no pool or receipt leg uses that key today |
| 3 | A player with a points mean and SD of zero stops S1 | none in today's state file |
| 4 | S2 stops on rows without a ticket tag and on empty input | none; receipts are all tagged |
| 5 | A leg with no rung field and no ticker suffix stops S1 | none |
| 6 | `slate_date` was hard-coded. Corrected: read from the ticker | none |

Every figure in this report is the same under the original and the corrected programs. In the original receipt rows the nine NO legs show class `NOT_FLOOR`; read them as `NO_SIDE`.

---

## 7. Promotion criteria

Nothing here is promoted. The gate becomes a candidate for Blaine's review only when all of the following hold on legs graded after December 26, by the results-grading lane, with this brief's cut points frozen as written.

| # | Criterion | Requirement | Today |
|---|---|---|---|
| P1 | Deep rungs exist and are quoted | 100+ pre-game ANCHOR or STRONG Protected points legs logged with ask and bid | 0 |
| P2 | Deep rungs hit | those legs hit ≥ 97% and no more than 1 point under their mid | untested |
| P3 | The gate separates beyond price | THIN and NOT_FLOOR legs asked at 0.90+ hit under their mid with a game-clustered forward t of −3.0 or lower, on 400+ legs and 30+ dates | −2.6 points, z −0.9, 109 legs, in-sample |
| P4 | Floor-grade legs hold their price | SOLID and better hit within 1 point of the mid on 300+ legs | +0.5 on 40 legs |
| P5 | Paper test | P1–P4 first passed on single-contract paper orders | not started |
| P6 | Ledger | every variant in section 2.4 entered in the multiple-testing ledger (about 50 contrasts; four classifier variants) | to do on adoption |

If P3 fails at full sample, retire the classes and keep only the lint (exposure, miss budget, veto codes), which needs no statistical promotion because it enforces standing orders and reports arithmetic.

- **Class rate as a probability:** never, unless a blend beats the mid on Brier on 70% of forward dates. It loses today (0.1568 against 0.1520).
- **Star-creator NO note:** stays under CLA-234's criteria C1–C5 [C].
- **Dabble D-2 and D-3:** 200 graded Dabble points legs at 2+ SD, hit rate ≥ 94% with a lower 95% bound of 91%.
- **Creation band and efficiency heat:** closed. Four briefs agree; do not re-test without new data of a different kind.

---

## 8. Limits and what was not verified

- **Cut points were chosen on the full panel.** The folds show stability, not out-of-sample selection. The forward ledger is the test.
- **One partial season.** 344 games, with Nov 18–30 and Dec 22, 23, 26 missing from the summary folder. Windows skip those games.
- **Stale history today.** 47 of 56 pool legs are classed on windows that end before the player's latest game. Treat today's classes as "what the rule would say with the games on disk".
- **Real-leg sample is the standard series, not Protected.** Protected asks ran about 1.8c above the standard mid in an earlier brief [C: CLA-303]; the only Protected legs here are the 41 of December 26.
- **No real anchor-grade or strong-grade quote was observed.** Whether Kalshi lists Protected 5+ and 10+ rungs for high scorers, and at what price, was not checked.
- **Stacked rungs** in section 3.3 are not independent; the one-per-player-game tables (3.1, 3.4) are.
- **The 25% wave cap, the miss budgets and the priced-leg counts are proposals.** They are round numbers, not fitted optima.
- **The NBA Protected rule text was not read.** Section 3.9 quotes the wording on an NFL receipt.
- **Dabble rules rest on the box panel.** No Dabble line or payout was tested.
- **Placement is not asserted for the December 26 legs;** the combo ledger shows them quoted in combos.
- **Python was not executed** in the main session.

---

## 9. Files

All under `research/claude_architect/reports/CLA-329_scripts/`.

| File | Contents |
|---|---|
| `panel329.jsonl` | 3,965 player-games: outcome, window mean/SD/min, minutes, starter share, last-10 efficiency, creation bands |
| `p1_cushion_anchor.jsonl`, `p1b_cushion_controls.jsonl` | ratio-cushion floors by threshold, fold, band, role; one-rung-tighter cost |
| `p2_eff_heat.json` | efficiency heat tiers |
| `p3_pairs.json` | teammate and opponent dependence |
| `p4_tail_misses.json` | NO-side base rates, breakout rates, miss causes |
| `p5_cushion_lookup.json`, `p7_class_rates.json` | ratio-cushion lookup and the ratio class variant (not adopted) |
| `p6_dabble_lines.json` | More and Less by SD distance |
| `p8_z_lookup.json` | SD-cushion lookup, raw and floored SD (adopted) |
| `r1_real_yes_cushion.json`, `r2_real_no_star.json`, `r3_real_yes_zclass.json` | real-leg checks |
| `f1_fwd_dec26_yes_cushion.json`, `f2_fwd_dec26_zclass.json` | December 26 forward day |
| `state329_2026-12-27.jsonl` | stage S0 output, 499 players |
| `shadow_legrules_dec27_1157.jsonl` | stage S1 on the 11:57 AM pool, 56 rows |
| `d27_receipt_pts_legs.json`, `d27_receipt_legrules.jsonl`, `d27_ticket_lint.json` | today's receipts: extract, S1 rows, S2 lint |
| `p9_final_class_rates.json` | hit rates of the classifier exactly as stage S1 assigns it |
| `s0_state.jq`, `s1_leg_rules.jq`, `s2_ticket_lint.jq` | the stage programs as first run (verified by re-run) |
| `s1_leg_rules_fixed.jq`, `s2_ticket_lint_fixed.jq`, `*_fixed.jsonl`, `d27_ticket_lint_fixed.json` | corrected programs and their outputs on the same inputs (section 6.4) |
| `tests/` | fixtures, expected outputs, parity re-runs |
| `leg_rules_nba07.py`, `test_leg_rules_nba07.py` | Python port and unittest, never executed |
| `passes.md`, `README.md` | analysis program bodies, commands as run, defect notes |

**Programs of record.** The jq stages are the prototype. The Python port must pass `python3 -m unittest test_leg_rules_nba07` against the saved expected files before anyone relies on it.

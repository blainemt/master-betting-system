# CLA-434: Failure-mode and post-mortem review of penalty and power-play value (catalog NHL-07)

- **Author:** Claude Architect, worker 6
- **Written:** 2026-12-27, 22:09 to about 22:40 PT
- **Status:** research, spec and prototype only. No bet, RFQ, production edit, daemon action, commit or push.
- **Sport scope:** NHL only. NHL-07 is an NHL catalog row, and the other five core sports have no power-play construct.
- **Data window:** settled outcomes through 2026-12-26. The sealed Dec 27+ holdout was not opened.
- **Scripts and extracts:** `research/claude_architect/reports/CLA-434_scripts/` (see its `README.md`).
- **Prior NHL-07 work:** CLA-155 twin, CLA-245 prototype, CLA-340 leg rules. This is the fourth look and the first on placed tickets with ticker-level joins through Dec 26.

---

## 1. Verdict

**KILL every power-play- or penalty-based selection, veto or cap rule for live Kalshi tickets and Dabble slips.** Keep one artefact: a log-only post-mortem mechanism tag (`cla434.nhl07.pm.v1`). It says how an NHL leg lost, which helps audit, but it is not a pre-bet signal.

The evidence, in order of weight:

1. **Placed book.** The book was 147 NHL-bearing Kalshi tickets (Dec 3–26): $306.98 staked, 2 won, $38.57 returned. 284 NHL ticket-legs missed (124 unique legs).
   - Power-play (PP) goals decided **76 of 255 NO ticket-leg misses (29.8%)**. The NO leg would have won with the PP goals removed.
   - Among unique player NO misses the share is 31 of 94 (33.0%). That reproduces CLA-155's 35.5% on an independent ticket join.
2. **PP exposure does not predict a miss beyond the price.** Take placed unique pre-game NO player legs whose as-of chance of a PP point (`pp1`) is ≥ 0.20. They hit **87.1% against an 83.8c ask (+3.2 ± 3.1 pp, 201 legs, 45 games)**. That is the wrong sign for a veto.
   - The tracker universe agrees: at 85c+, the high-exposure group hit 90.2% against 90.2c (306 legs).
3. **Walk-forward fails.** A PP-bucket offset on the ask, fitted on prior dates only, scored **Brier 0.13212 against 0.13170 for the raw ask**. It was better on 2 of 12 test dates (1,767 test legs).
4. **Two-sided ticket counterfactuals show nothing.** Each vetoed leg is replaced by one that hits at its own ask.
   - The best PP rule (V1: veto NO player legs with `pp1` ≥ 0.20) moves expected ticket wins from 2.00 to 2.35. It removes 86 misses and 486 winners, for a net −4.6 misses.
   - A band-matched random veto does as well 37% of the time (200 draws). That is noise.
   - Every other PP rule (stricter cut, one-per-unit cap, expected-PP-goal game filter) is flat or negative.
5. **The ceiling is small even with hindsight.** A perfect oracle that knew which legs PP goals would kill rescues 3 tickets. That lifts expected return from $38.57 to $146.15 on $306.98 staked. But pre-game PP forecastability is about r 0.05 (CLA-155), so a real rule captures close to none of it.
6. **Same-unit dependence is not a ticket killer here.** On placed tickets, same-team pairs where both legs are PP-exposed co-missed **4 times against 4.9 expected** from asks (ratio 0.82).
   - Other same-game pairs co-missed at 1.7–1.8× independence: 80 against 46 expected.
   - Only 1 of 68 ticket × team-game cells lost more than one leg to PP goals.

What actually cost hit rate on these NHL tickets (section 6) has nothing to do with penalties or power plays:
- 38.7 legs per ticket on average (all sports);
- leg reuse (582 ticket-legs sat on legs carried by more than 30% of that slate's tickets);
- 180 ticket-legs with no recorded ask;
- in-game buys that hit 4.1 pp under their ask.

---

## 2. Scope, rules and what was read

**Standing orders observed.**
- Core-6 sports only. Here that means NHL, because NHL-07 is an NHL construct.
- Protected Picks is mandatory on every Kalshi parlay, and `*PROT` is mandatory on every YES player prop.
  - The Dec 27 prewarm pool lists NHL series `KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTEAMTOTAL` and `KXNHLTOTAL` only.
  - So no NHL `*PROT` player series exists and **no NHL YES player prop is placeable under the standing orders**.
  - The 30 NHL `STD_PROP_YES` ticket-legs placed on Dec 22 predate that reading and are reviewed only as history.
- Dabble slips stay at exactly 16 legs.
- Player NO ceiling legs are not proposed. Where this report measures them, it is because they are what was placed (89% of NHL player legs).
- Ceiling-rung rule: if a safer rung is at its cap, switch players, never tighten the rung. Nothing here changes it.
- Stakes are in dollars throughout.

**Inputs (read-only JSON/JSONL; no SQLite, no parquet, no network):**

| Source | What it gave |
|---|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 2,018 placed NHL ticket-legs on 147 tickets, plus every other-sport leg on those tickets |
| `loss_autopsy/legs_all.jsonl` | Placement timing (`placed_in_game`, `lead_h`) for Dec 1–22 |
| `CLA-245_scripts/stage_a_games.jsonl` + `stage_a_dec26.jsonl` | 611 games: per-skater goals, assists, PP goals, PP assists; team PP goals and penalties |
| `CLA-245_scripts/stage_b_asof.jsonl` | Strictly prior-date features: skater `p_ppp1`, `pppr`, `ppshare`; game `xppg`, `xpen` |
| `CLA-340_scripts/legs340.jsonl` | 2,427 graded tracker `KXNHLPTS` legs, placed and passed (universe) |
| `CLA-340_scripts/elig340.jsonl` | 14,215 eligible skater-games for the star-floor pair pass |
| `research/discovery/niche_micro_stats_catalog.md` row NHL-07 | Topic definition: Evolving-Hockey GAR penalty and power-play values (`PPO_GAR`, `Pens_GAR`, `Take_GAR`, `Draw_GAR`) as context |

**Leak control.**
- Every feature comes from `stage_b_asof` rows built from games strictly before the row's date.
- The slate-rank tercile of expected PP goals ranks games within one slate on pre-game values only.
- Outcomes come from box scores. The Dec 27+ results were never read.

---

## 3. Methods

### 3.1 Joins

- **Ticker parse.**
  - Player series: `KXNHL{PTS|GOAL|AST}-{YYMMMDD}{AWAY}{HOME}-{TEAM}{INITIAL}{LAST}{JERSEY}-{k}`.
  - Game series: `KXNHL{TOTAL|SPREAD|TEAMTOTAL|GAME}-{date}{AWAY}{HOME}-{TEAM?}{k?}`.
  - Kalshi team codes LA, SJ, TB and NJ map to LAK, SJS, TBL and NJD.
- **Player match.**
  - Remove the jersey digits and the team prefix, then look up first initial + surname (letters only, accents folded) within that date and team.
  - 1,725 of 1,734 player ticket-legs matched. The 9 misses are 3 unique tickers on two players with Nordic characters.
- **Grading check.** The recomputed result agrees with the recorded `y` on all 1,725 matched player legs.
  - Player NO wins iff the stat is under k; player YES wins iff the stat is k or more.
  - For TOTAL and SPREAD, YES wins iff the value is k or more. So `TOTAL-6` NO means "Under 5.5", and `SPREAD-PIT3` NO means "PIT does not win by 3+".
- **Timing.** The (tag, ticker, side) join to `legs_all.jsonl` gives `pre` on 1,776 legs; 242 are unknown, including all of Dec 26.

### 3.2 Definitions

| Name | Exact definition |
|---|---|
| `pp1` | As-of P(1+ power-play point) = `stage_b_asof.f.p_ppp1` = 1 − exp(−shrunk PP points rate) (calibrated in CLA-245: 9.83% predicted vs 10.21% realised on 14,215 skater-games) |
| `ppx` (PP-exposed) | `pp1 ≥ 0.20` (CLA-340 threshold) |
| `xppg_slate_tercile` | Game expected PP goals `f.xppg`, ranked within the slate: bottom `floor(n/3)` games `lo`, top `floor(n/3)` `hi`, rest `mid`; slates under 3 games all `mid` |
| `v0` | Leg value with PP goals removed. Player: stat − PP part of it (points → PP points, goals → PP goals, assists → PP assists). TOTAL: total − both teams' PP goals. SPREAD: (team goals − team PP goals) − (opp goals − opp PP goals). TEAMTOTAL: team goals − team PP goals |
| `pp_driven` | NO leg missed **and** `v0 < k`: the PP goals alone turned a win into a loss |
| `pp_starved_floor` | YES player floor missed and the player's team scored 0 PP goals |
| Unique leg | `ticker|side`; the mean ask over copies |
| Gap, SE | `gap = Σ(y − ask)/N`; game-clustered `se = sqrt(Σ_g (Σ_{i∈g}(y_i − ask_i) − gap·n_g)²)/N` |

### 3.3 Two-sided ticket counterfactual

For a rule that vetoes a set of ticket-legs:

```
for each ticket T:
    V   = legs of T vetoed by the rule
    vm  = misses in V
    if vm == total misses of T (all sports):
        P'(T) = Π_{l in V} ask_l          # replacement leg hits at the vetoed leg's ask (0.90 if no ask)
    else:
        P'(T) = 0                         # a kept leg still missed
expected wins     = Σ_T P'(T)
expected payout   = Σ_T P'(T) · contracts_T   (payout held fixed; stake × tag multiplier when contracts are null)
net misses        = misses removed − Σ_{l in V} (1 − ask_l)
```

The replacement-at-ask assumption follows the repo's settled finding that the mid/ask is the calibrated leg probability (CLA-184, CLA-274, CLA-303). Section 4.2 confirms it again on these legs: pre-game placed NO legs hit 85.9% against 85.8c.

The counterfactual is two-sided:
- Missed legs removed earn credit.
- Winners removed are charged through the replacements' own miss risk.
- Winning tickets touched by the rule lose probability.

**Placebo.** V1 was compared with 200 random vetoes that hit the same share of legs within each ask band (<80c, 80–90c, ≥90c, null).

### 3.4 Walk-forward

The universe pass used tracker NO legs (`legs340`, ask and `p_ppp1` present: 2,366 legs, 15 dates). For each test date from the 4th on:
- fit a per-bucket offset `mean(y − ask) × n/(n + 200)` on all earlier dates, with buckets `pp1` < 0.10, 0.10–0.20 and ≥ 0.20;
- predict `clip(ask + offset, 0.005, 0.995)`;
- score the predictions by Brier against the raw ask.

---

## 4. Findings

### 4.1 The placed NHL book

| Item | Value |
|---|---:|
| NHL-bearing tickets (Dec 3–26, 11 slates) | 147 |
| Staked | $306.98 |
| Won | 2 (Dec 15 `U15_EF3OT736F` paid $31.91; Dec 16 `D16_LIVE_HI2` paid $6.66) |
| Returned | $38.57 |
| Mean legs per ticket (all sports) | 38.7 |
| Tickets by total misses: 0 / 1 / 2 / 3 / 4 / 5 / 6+ | 2 / 6 / 13 / 9 / 21 / 12 / 84 |
| Tickets by NHL misses: 0 / 1 / 2 / 3 / 4+ | 33 / 33 / 39 / 22 / 20 |
| NHL ticket-legs / misses | 2,018 / 284 |
| Leg classes | 1,354 player NO ceilings (PTS 796, GOAL 638, AST 261), 30 YES points floors, 125 totals, 95 spreads, 35 moneylines, 29 team totals |
| Dec 26 alone | 22 tickets, $113.57 staked, 0 won |

31 of the 145 lost tickets had no NHL miss at all; another sport sank them. (33 tickets had no NHL miss, and 2 of those are the winners.) Only 6 tickets lost by a single miss of any kind.

### 4.2 How placed NHL legs lost, and whether PP exposure predicted it

**Miss mechanism (ticket-legs; unique legs in brackets):**

| Class | Misses | PP-driven | Share |
|---|---:|---:|---:|
| PTS NO | 129 (64) | 41 (24) | 31.8% (37.5%) |
| AST NO | 43 (14) | 20 (5) | 46.5% (35.7%) |
| GOAL NO | 53 (16) | 8 (2) | 15.1% (12.5%) |
| SPREAD NO | 23 (11) | 2 (1) | 8.7% |
| TOTAL NO | 6 (4) | 4 (2) | 66.7% |
| TEAMTOTAL NO | 1 (1) | 1 (1) | — |
| **All NO** | **255 (110)** | **76 (35)** | **29.8% (31.8%)** |
| YES points floors | 7 (5) | 5 PP-starved (team had 0 PP goals) | — |
| Moneyline YES | 16 (6) | n/a | — |

**Calibration of placed unique pre-game NO player legs by PP exposure** (`res_P1`; timing known or unknown, in-game excluded):

| `pp1` bucket | Legs | Games | Hit | Mean ask | Gap ± SE (pp) | Brier (ask) | Misses (PP-driven) |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 0.10 | 213 | 42 | 87.3 | 88.0 | −0.7 ± 2.2 | 0.1054 | 27 (3) |
| 0.10–0.20 | 189 | 45 | 84.7 | 85.9 | −1.2 ± 2.8 | 0.1172 | 29 (10) |
| ≥ 0.20 | 201 | 45 | 87.1 | 83.8 | **+3.2 ± 3.1** | 0.1102 | 26 (16) |
| All | 603 | 55 | 86.4 | 85.9 | +0.5 ± 2.0 | 0.1107 | 82 (29) |
| ≥ 0.20, ask ≥ 85c | 100 | 33 | 92.0 | 90.3 | +1.7 ± 3.4 | 0.0737 | 8 (6) |
| ≥ 0.20, ask ≥ 90c | 57 | 18 | 94.7 | 92.5 | +2.2 ± 2.8 | 0.0520 | 3 (2) |

PP exposure changes **how** a NO leg loses: PP-driven losses are 11% of losses in the low bucket and 62% in the high one. It does not change **whether** the leg loses more often than its price says; the high bucket hit above its ask. This matches CLA-245 ("PP exposure tells how, not whether") on a different and later set of legs.

By series:
- AST NO hit 85.9% against a 91.4c ask (−5.5 ± 4.4, 64 legs, 10 games).
- The AST shortfall is not PP-led. The high-exposure AST cell is −6.3 ± 6.8 on 32 legs, the mid cell −2.8, and the low cell (5 legs) −14.8.
- It is a ten-game cell and does not reach |z| 2.

### 4.3 Universe: placed vs passed tracker legs

The universe is 2,366 tracker NO points legs (`res_P2`):

| Cell | Legs | Games | Hit | Ask | Gap ± SE |
|---|---:|---:|---:|---:|---:|
| All NO | 2,366 | 110 | 82.8 | 83.2 | −0.3 ± 1.1 |
| Passed (not placed) | 1,996 | 110 | 82.6 | 83.1 | −0.5 ± 1.1 |
| Placed | 370 | 51 | 84.1 | 83.4 | +0.7 ± 2.7 |
| Ask ≥ 85c, `pp1` < 0.10 | 533 | 110 | 90.2 | 91.5 | −1.3 ± 1.4 |
| Ask ≥ 85c, 0.10–0.20 | 398 | 103 | 86.9 | 88.9 | −2.0 ± 1.7 |
| Ask ≥ 85c, ≥ 0.20 | 306 | 99 | 90.2 | 90.2 | 0.0 ± 2.1 |
| Ask ≥ 90c, ≥ 0.20 | 170 | 87 | 90.6 | 92.9 | −2.3 ± 2.8 |

**Passed winners.** A PP-based selector would not have found better passed legs. Passed high-exposure legs at 85c+ hit 89.7% against 90.5c. Passed low-exposure legs hit 90.5% against 91.7c.

**One tempting cell is not a PP effect.** Rung-2 NO legs (under 2 points) with `pp1` ≥ 0.20 hit +5.8 ± 2.2 over the ask (232 legs, 99 games). Three checks rule out power play (`res_P2b`):
- *Ask band.* The excess sits at 80–90c: +6.2 for the 80–85c band and +6.3 for 85–90c.
- *Low exposure shows it too.* Low-exposure rung-2 legs show the same excess at 80–85c (+5.8 ± 2.5).
- *Unstable over time.* The sign flips between halves: −1.2 ± 2.8 on Dec 3–12, then +9.1 ± 2.7 on Dec 16–26. Dec 26 alone was +7.2 ± 5.0.

So it is an ask-band or period effect, one of roughly 30 cells looked at here. It is also a player NO ceiling, which the standing orders keep off live tickets. Logged as a dead end.

### 4.4 Walk-forward: a PP offset on the ask

`res_P8`:

| Test set | Legs | Hit | Ask | Brier, ask | Brier, ask + PP offset |
|---|---:|---:|---:|---:|---:|
| All test dates (12) | 1,767 | — | — | **0.13170** | 0.13212 |
| `pp1` ≥ 0.20 | 588 | 81.6 | 81.4 | 0.14331 | 0.14371 |
| Ask ≥ 85c | 904 | 90.0 | 90.4 | 0.09005 | 0.09039 |
| Ask ≥ 90c | 532 | 91.9 | 92.8 | 0.07585 | 0.07594 |

The offset beat the ask on 2 of 12 test dates (Dec 8 and Dec 11). This repeats CLA-340, where 0 of 16 penalty and PP vetoes beat the mid.

### 4.5 Same-game dependence on placed tickets

These are pairs of matched NO player legs on the same ticket and the same game (`res_P4`). Pair counts repeat across tickets; games are the cluster.

| Pair type | Pairs | Games | Both missed | Expected from asks | Ratio | Both PP-driven |
|---|---:|---:|---:|---:|---:|---:|
| Same team, both PP-exposed | 224 | 23 | 4 | 4.9 | **0.82** | 1 |
| Same team, other | 2,206 | 39 | 40 | 22.6 | 1.77 | 0 |
| Opposite teams, both PP-exposed | 225 | 15 | 8 | 5.1 | 1.57 | 5 |
| Opposite teams, other | 2,310 | 39 | 40 | 23.6 | 1.70 | 6 |

Placed same-game NO pairs co-miss at about 1.7× independence. That is the game-script and blowout stacking CLA-430 found (NSH 6–0 CHI, Dec 3).

PP-exposed same-unit pairs are the one group that does **not** show it here. Only one ticket × team-game cell had two PP-driven misses, against 67 with one. "One power-play goal kills three legs on the same ticket" happened once in 147 tickets.

The CLA-340 universe correlation (0.17 on 1+ points, 0.21 on 2+ for same-unit pairs) is real. But the placed tickets rarely carried enough same-unit NO legs for it to bind.

### 4.6 Leg reuse and game concentration of PP-driven misses

`res_P6`, `res_P6b`:

- The 35 unique PP-driven misses became 76 ticket-legs; 17 of them sat on more than one ticket. Summed once per copy, the tickets carrying them held $123.81 of stake.
- The 82 unique even-strength misses became 191 ticket-legs; their tickets held $267.42, summed the same way.
- Reuse multiplies both kinds equally (2.2 and 2.3 copies per miss). It is not specific to PP.
- **One game produced the largest PP cluster: NYR at DET, Dec 11** (PP goals 2–1).
  - Three legs: Lucas Raymond AST NO 2+ (6 copies), Alexis Lafrenière AST NO 2+ (5) and Adam Fox GOAL NO 1+ (5).
  - Together they made 16 missed ticket-legs on 11 tickets. On one ticket (K10b) Raymond was the only miss.
- Next largest:
  - SEA at SJS, Dec 8: 8 ticket-legs on 6 tickets, from 4 legs that include Celebrini AST NO 3+ at 96c.
  - UTA at VAN, Dec 21: 6 ticket-legs on 6 tickets.
- 22 games had any PP-driven miss.

### 4.7 Protected star floors and YES floors

There is **no NHL `*PROT` series** in the Dec 27 pool, so the protected-star-floor lane does not exist for NHL. The history:

- **Dec 22 placed floors.** On Dec 22, 21 unique NHL YES 1+ point floors went onto tickets as standard (unprotected) props, mostly with no recorded ask. 16 hit.
  - Three of the five misses were one power-play unit: Forsberg, Josi and Stamkos (NSH, `pp1` 0.32–0.33), in a 2–3 loss to WPG where Nashville scored no PP goal.
  - The others were Boldy (MIN, 0 PP goals) and Eichel.
  - Five of the seven ticket-leg floor misses are tagged `pp_starved_floor`.
- **Universe check on stars** (as-of ≥ 0.85 points per game, same team-game, from `elig340`; `res_P7`).
  - Pairs where both carry PP exposure: 836 pairs, 274 games. Both blanked 13.8% of the time against 10.6% if independent.
  - Yet "at least one blanked" was 51.4% against 54.6% independent. Same-unit YES floors on one ticket *raise* that ticket's chance that both hit.
  - The cost is concentration across the wave: every ticket carrying the NSH trio died together. It is not a lower hit rate per ticket.
- **Rule implication (shadow only).** Do not veto same-unit YES floors for hit rate. Count them in the wave-exposure ledger, using CLA-340's `stage_x_exposure.jq`. If NHL `*PROT` props ever list, rank them by the mid first (CLA-102/CLA-394: `*PROT` YES needs a 96c+ mid).

### 4.8 Timing and audit gaps (non-PP, but they moved hit rate)

These are unique legs with an ask (`res_P10`):

| Cell | Legs | Games | Hit | Ask | Gap ± SE |
|---|---:|---:|---:|---:|---:|
| Player legs, pre-game | 583 | 46 | 85.9 | 85.8 | +0.2 ± 2.0 |
| Player legs, in-game | 52 | 6 | 82.7 | 86.8 | −4.1 ± 4.9 |
| Game legs, pre-game | 55 | 21 | 81.8 | 80.6 | +1.2 ± 5.8 |
| Game legs, in-game | 35 | 15 | 85.7 | 89.0 | −3.3 ± 3.6 |

- **No recorded ask:** 180 NHL ticket-legs (158 unique; 28 missed) across 17 tickets.
  - All 16 NHL legs of the larger winning ticket (Dec 15) are among them.
  - The pre-bet audit cannot price these legs and the post-mortem cannot score them. This repeats the CLA-297 "audit always BLOCK" and CLA-396 "placed past BLOCK" findings.
- **Reuse:** 582 ticket-legs (29%) sat on a leg carried by more than 30% of that slate's NHL-bearing tickets.

### 4.9 Tail-total and spread boosters by expected power play

Placed unique game legs by slate tercile of expected PP goals (`res_P5`):

| Class | Tercile | Legs | Hit | Ask | Misses (PP-driven) |
|---|---|---:|---:|---:|---:|
| TOTAL NO | lo | 10 | 70.0 | 84.9 | 3 (1) |
| TOTAL NO | mid | 16 | 100 | 87.5 | 0 |
| TOTAL NO | hi | 13 | 100 | 86.4 | 0 |
| SPREAD NO | lo | 7 | 100 | 85.2 | 0 |
| SPREAD NO | mid | 20 | 80.0 | 82.5 | 4 (0) |
| SPREAD NO | hi | 16 | 62.5 | 82.6 | 6 (1) |

- **Small cells.** The spread "hi" cell has 6 misses across 5 games, and only one of them was PP-driven. Most were in-game or had no ask.
- **The premise fails.** December games have the same realised PP goals in every tercile: 1.21, 1.09 and 1.21 per game for hi, lo and mid (164 games).
  - Total ≥ 7 goals ran 46.8 / 48.9 / 50.0%.
  - A margin of 3+ ran 48.9 / 44.7 / 34.3%.
- So the expected-PP number cannot sort tail-total or spread boosters. This matches CLA-340's 380-game walk-forward and CLA-155's r 0.05.
- The booster priority stays with the existing goalie, xG and referee filters.

### 4.10 Dabble 16-leg accuracy

No graded Dabble NHL legs after Dec 11 are on disk (`dabble_hedge_legs.csv` is absent, as CLA-340 noted), so nothing new can be measured. Carried forward:
- **CLA-155:** Dabble Less legs against opponents drawing under 2.92 PP-creating penalties per game hit 72.9% (85 legs) against 54.0% (139). That is about ten times the mechanical size; a shadow-only pattern.
- **CLA-245:** the same rule applied to Kalshi NO legs on Dec 26 went the wrong way, −16.5 ± 3.7.

Neither result changes slip construction. Slips stay at 16 legs.

---

## 5. Counterfactual table (two-sided)

Every rule acts only on NHL legs; other-sport legs keep their real results. Ticket-legs are counted per ticket. Expected wins and payout use the replacement-at-ask counterfactual of section 3.3. The actual figures are 2 wins and $38.57.

| Rule | Ticket-legs vetoed (unique) | Misses removed | Winners removed | Expected replacement misses | Net misses | Lost tickets fully cleared | Won tickets touched | Expected wins | Expected payout |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V1: NO player leg, `pp1` ≥ 0.20 | 572 (229) | 86 | 486 | 90.6 | −4.6 | 2 | 2 | 2.35 | $45.81 |
| V1b: NO player leg, `pp1` ≥ 0.30 | 230 (96) | 37 | 193 | 39.4 | −2.4 | 0 | 2 | 1.71 | $31.84 |
| C1: at most 1 PP-exposed NO leg per team-game per ticket | 179 (82) | 23 | 156 | 26.8 | −3.8 | 0 | 1 | 1.90 | $35.38 |
| C2: at most 2 NO player legs per team-game per ticket (non-PP control) | 578 (277) | 74 | 504 | 63.5 | +10.5 | 0 | 1 | 1.43 | $20.40 |
| V3: game NO (total, spread, team total) in a hi-xPPG game | 77 (38) | 14 | 63 | 10.7 | +3.3 | 0 | 0 | 2.00 | $38.57 |
| V3b: player NO in a hi-xPPG game | 677 (239) | 72 | 605 | 87.8 | −15.8 | 0 | 0 | 2.00 | $38.57 |
| W1: reuse cap, a leg on at most max(2, 30%) of the slate's tickets | 149 | 20 | 129 | 20.0 | 0.0 | 0 | — | 1.92 | $38.04 |
| W1b: the same cap on PP-exposed or PP-driven legs only | 53 | 12 | 41 | 9.8 | +2.2 | 0 | — | 2.00 | $38.57 |
| **Oracle**: veto exactly the PP-driven misses (hindsight) | 76 (35) | 76 | 0 | 12.8 | +63.2 | 3 | 0 | 4.41 | $146.15 |
| **Oracle**: veto every NHL miss (hindsight) | 284 (124) | 284 | 0 | 47.9 | +236.1 | 10 | 0 | 9.77 | $582.81 |

**V1 placebo** (200 band-matched random vetoes, `res_P3b`):

| Statistic | Mean ± SD | V1 | Share of draws ≥ V1 |
|---|---:|---:|---:|
| Expected wins | 2.29 ± 0.75 | 2.35 | 36.5% |
| Expected payout | $45.16 ± $21.75 | $45.81 | 39% |
| Net misses | −2.0 ± 12.8 | −4.6 | 57% |

V1's apparent +$7.24 comes from two tickets:
- Dec 3 QRa ($123.25 payout) has 11 PP-exposed legs. Its two misses were Fox and Hutson points NO 2+, both PP-driven, and its replacement probability is 0.095.
- Dec 11 K10b ($12.16) has a replacement probability of 0.766.

Two costs offset them. The Dec 15 winner (`U15`, $31.91) carried five PP-exposed legs, so V1 cuts its probability to 0.59. The Dec 16 winner carried one, cutting it to 0.90. A random veto of the same size does as well. **No PP rule raised ticket hit rate.**

The oracle rows bound the topic: perfect knowledge of which legs PP goals would decide is worth at most 2.4 extra expected wins in 147 tickets. Penalties and PP goals are close to unforecastable before the game:
- expected vs realised game penalties: r 0.15;
- expected vs realised PP goals: r 0.05;
- the matchup multiplier vs a skater's PP points: r 0.03 (all CLA-155).

So realistic capture of that ceiling is near zero.

---

## 6. What would have raised NHL ticket hit rates (and what would not)

**Would not, with evidence:**
- Any PP or penalty veto, cap or offset on NHL legs (sections 4.2–4.4, 5).
- Filtering tail-total or spread boosters by expected PP goals (4.9).
- Breaking up same-unit YES floor stacks for hit rate. Same-side positive correlation raises the chance that both hit (4.7).

**Would, from the same ledger (these do not depend on this topic, and existing briefs already own them):**
1. **Fewer legs per ticket.** The 145 losing tickets averaged 38.7 legs. 84 of them missed 6 or more legs, so no single-leg fix could rescue them. On the oracle that removes *every* NHL miss, only 10 of 147 tickets come back. The other sports' misses sink the rest. This is the CLA-311 / CLA-305 ladder-sizing problem, not an NHL problem.
2. **No in-game NHL buys.** In-game player legs hit −4.1 ± 4.9 and in-game game legs −3.3 ± 3.6 against their asks (4.8). Small samples, but consistent with CLA-410 (in-game buys were 14% of NFL excess misses).
3. **Record an ask for every leg before placement.** 180 NHL ticket-legs could not be audited (4.8). The pre-bet snapshot must BLOCK a ticket with any leg missing its ask, so the post-mortem can grade calibration.
4. **Wave-level reuse caps.** These buy diversification across the wave, not expected value; W1 is neutral on expected wins. The NYR–DET cluster (16 ticket-legs on 11 tickets) and the NSH floor trio are the same failure as CLA-410's Diggs leg and CLA-430's NSH–CHI stack.

---

## 7. Implementable output

### 7.1 Feature definitions (shadow annotation only)

All features are pre-game except the realised fields used for the mechanism tag.

```
pp1(player, game)      = stage_b_asof[kind=p, gid, p].f.p_ppp1            # strictly prior-date; null if no row
pp_exposed             = pp1 >= 0.20
xppg(game)             = stage_b_asof[kind=g, gid].f.xppg
xppg_slate_tercile     = rank of xppg among games with the same date; lo = bottom floor(n/3), hi = top floor(n/3); n<3 -> mid
# realised (post-game only)
team_ppg, game_ppg     = PP goals by the player's team / both teams (NHL pbp through Dec 22; ESPN+box for Dec 26)
v0                     = leg value with PP goals removed (section 3.2)
mech                   = hit | pp_driven | even_strength | pp_starved_floor | floor_miss_other | moneyline_miss | ungraded | unknown
copies_on_slate        = ticket-legs with the same ticker|side on that ticket date
reuse_share            = copies_on_slate / NHL-bearing tickets on that date
audit_flags            = NO_ASK, IN_GAME, TIMING_UNKNOWN, UNMATCHED, REUSE_GT30PCT (share > 0.30 and copies > 2)
```

### 7.2 Thresholds

| Threshold | Value | Use |
|---|---|---|
| PP exposure | `pp1 ≥ 0.20` | Annotation only; **no veto** |
| Reuse flag | share > 0.30 and copies ≥ 3 | REVIEW-level audit flag (log only) |
| Missing ask | any leg | Pre-bet audit BLOCK. This restates an existing audit rule; it is not a new model rule |
| In-game NHL leg | any | REVIEW (log only) |

### 7.3 Pseudocode (the post-mortem stage)

```
inputs: slate_rank rows {gid, terc}, ticket rows {ticket, d, n, miss, won, stake, ct}, leg rows (legs434t layout)
ND[d]            = number of tickets on date d
CP[d|uq]         = number of ticket-legs with that unique leg on date d
for leg l:
    mech  = classify(l)                         # section 7.1
    share = CP[l.td|l.uq] / ND[l.td]
    flags = [NO_ASK if l.a null, IN_GAME if pre false, TIMING_UNKNOWN if pre null,
             UNMATCHED if player unmatched, REUSE_GT30PCT if share > .30 and copies > 2]
    emit cla434.nhl07.pm.v1 row (log_only)
for ticket T:
    emit cla434.nhl07.pm_ticket.v1: nhl_legs, nhl_misses, pp_driven_misses, es_misses,
         pp_starved_floor_misses, only_pp_driven_misses (all misses PP-driven), max_reuse_share, no_ask_legs
```

The executed jq body is `CLA-434_scripts/stage_pm434.jq`. The Python port is `CLA-434_scripts/cla434_pm.py`; it is **unexecuted**, because python3 was refused in this runner. It includes `annotate()`, the replacement-at-ask `counterfactual()` and a `--selftest` against `tests/expected_pm.jsonl`.

### 7.4 Shadow-output schema

Per ticket-leg, `cla434.nhl07.pm.v1`:

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla434.nhl07.pm.v1` |
| `ticket`, `tag`, `slate_date` | str | Ticket id, wave tag, ticket date |
| `ticker`, `side`, `series`, `kind` | str | `series` ∈ PTS, GOAL, AST, TOTAL, SPREAD, TEAMTOTAL, GAME; `kind` ∈ player, game |
| `ask` | float or null | Placement ask |
| `y` | 0, 1 or null | Leg result |
| `pp1` | float or null | Rounded to 0.001 |
| `pp_exposed` | bool or null | |
| `team_ppg`, `game_ppg` | int or null | Realised |
| `xppg_slate_tercile` | lo, mid, hi or null | Pre-game |
| `mech` | enum | Section 7.1 |
| `copies_on_slate`, `slate_tickets`, `reuse_share` | int, int, float | |
| `audit_flags` | list of str | |
| `log_only` | bool | Always true |

Per ticket, `cla434.nhl07.pm_ticket.v1`:
- `ticket`, `tag`, `slate_date`, `won`;
- `legs_total` and `misses_total` (all sports);
- `nhl_legs`, `nhl_misses`, `pp_driven_misses`, `es_misses`, `pp_starved_floor_misses`;
- `only_pp_driven_misses`, `max_reuse_share`, `no_ask_legs`;
- `log_only` (always true).

Full-data output: `shadow_cla434_pm.jsonl`, 2,018 leg rows and 147 ticket rows.
- Leg mechanisms: 1,734 hit, 178 even-strength, 76 PP-driven, 16 moneyline misses, 5 PP-starved floors, 8 other floor misses, 1 unknown.
- Flags: 188 IN_GAME, 180 NO_ASK, 242 TIMING_UNKNOWN, 9 UNMATCHED, 582 REUSE_GT30PCT.
- Three tickets lost only to PP-driven misses: QRa, R2 and K10b.

### 7.5 Promotion criteria

These apply to any future NHL-07 rule. None is met today.

1. Pre-registered rule and threshold, counted in the multiple-testing ledger; this brief adds the looks in section 8.
2. Forward test on pre-game unique legs from dates after Dec 26, opened only once the holdout policy allows. Required: game-clustered t ≥ 3.0 for the hit-minus-ask gap in the claimed direction, on at least 300 legs and 40 games.
3. A walk-forward Brier gain over the raw ask on at least 8 of 12 test dates, and in total.
4. Two-sided ticket counterfactual: a gain in expected wins at or above the 95th percentile of the band-matched placebo, on at least 100 tickets.
5. Paper-tested on single contracts before any ticket use, then Blaine's explicit sign-off. Protected Picks and the `*PROT` YES rule stay in force throughout.

**Recommendation:** retire NHL-07 as a selection lane. This is its fourth null after CLA-155, CLA-245 and CLA-340. Keep the `mech` tag in post-mortems, because it explains about a third of NHL NO-leg losses at no cost. Return compute to the families that move hit rate: ticket size, in-game exclusion, ask capture and wave reuse.

---

## 8. Multiple-testing ledger entry

The brief looked at 31 cells and rules:
- 9 `pp1` × ask-band cells (P1);
- 9 series × `pp1` cells (P1);
- 6 universe cells (P2);
- 1 walk-forward offset (P8);
- 8 ticket rules (V1, V1b, C1, C2, V3, V3b, W1, W1b);
- 1 placebo;
- 6 game-leg tercile cells (P5).

It also ran 8 descriptive passes (P4, P6, P6b, P7, P10, oracles).

Results: 0 promotions and 0 cells at |z| ≥ 3. The largest cells, both explained away above:
- rung-2 high-PP NO in the universe, z 2.6, which is the ask band and period;
- placed high-PP NO, z 1.0.

---

## 9. Red-team audit (Maya)

| Check | Result |
|---|---|
| Fee or price bugs | Gaps use the placement ask (`a`), not mid or cal_p. The counterfactual's replacements are priced at the same ask, so the combo multiplier is held fixed. No fee enters a leg-level comparison |
| Look-ahead | `pp1` and `xppg` are strictly prior-date (CLA-245 parity with CLA-155 is exact). The slate tercile uses only same-slate pre-game values. Realised PP goals are used only for the mechanism tag and outcome attribution |
| Sample-size illusion | Every gap carries a game-clustered SE. Ticket conclusions are checked against a 200-draw placebo. The two winning tickets make expected-win changes noisy, so the leg-level net-miss column is reported beside them |
| Leg reuse inflating counts | Calibration tables use unique legs; ticket tables use ticket-legs and say so |
| Proxy-price trap | 180 null-ask legs are excluded from calibration and default to 0.90 in the counterfactual, which matters for V1.<br>• The Dec 15 winner's 5 PP-exposed legs all lack asks, so V1's 0.59 factor on that ticket rests on the default.<br>• At 0.95 per leg the factor becomes 0.774. V1 then rises by 0.18 expected wins and $5.87, to about 2.53 wins and $51.7.<br>• The placebo uses the same default, so V1's rank against it stays roughly where it is. It would still be one ticket's swing, not a rule |
| Join errors | Grading agrees on 1,725 of 1,725 matched player legs. The 9 unmatched legs (3 unique) are listed in the README |
| Multiple testing | Section 8 |
| Selection of the PP-driven definition | `v0 < k` counts a PP goal as decisive only when removing every PP goal flips the leg. A looser definition (any PP point) would raise the share but not the predictive tests, which never use the tag |

**Devon's open question.** Should NHL NO ceilings be dropped altogether? That is outside this topic. The pre-game NO ceilings in this book hit at their ask (85.9 vs 85.8), and the standing orders already steer live tickets away from player NO ceiling traps.

---

## 10. Limitations

- One season and 11 slates of placed tickets. Only 2 tickets won, so expected-win comparisons carry wide uncertainty; the leg-level columns are the stable part.
- Timing is unknown for Dec 26 and for 140 earlier legs.
- Evolving-Hockey GAR fields (`PPO_GAR`, `Pens_GAR`, `Take_GAR`, `Draw_GAR`) were not re-read. CLA-155 showed the box-score twin tracks them: net penalties vs `Pens_GAR` r 0.86, PP points vs `PPO_GAR` 0.68. The vendor snapshot is dated Dec 26, which is look-ahead for every earlier game.
- `pp1 ≥ 0.20` is CLA-340's cut. The ≥ 0.30 variant (V1b) was the only sensitivity run.
- The Python port is unexecuted.

---

## Appendix A: exact programs (all ran inline; one line each in the session)

Paths are abbreviated as `R/` = `research/claude_architect/reports/` and `OUT/` = `R/CLA-434_scripts/`.

**B1: realised table**

```
cat R/CLA-245_scripts/stage_a_games.jsonl R/CLA-245_scripts/stage_a_dec26.jsonl | jq -c 'def fold: gsub("[àáâäãåÀÁÂÄÅ]";"A") | gsub("[èéêëÉÈ]";"E") | gsub("[ìíîïÍ]";"I") | gsub("[òóôöõøÖØÓ]";"O") | gsub("[ùúûüÜÚ]";"U") | gsub("[çčćČ]";"C") | gsub("[ñň]";"N") | gsub("[šŠś]";"S") | gsub("[žŽź]";"Z") | gsub("[řŘ]";"R") | gsub("[ýÿ]";"Y") | gsub("[łŁ]";"L") | gsub("[ďĎ]";"D") | gsub("[ťŤ]";"T") | gsub("[ěĚ]";"E") | ascii_upcase; def toks: fold | split(" ") | map(select(length>0)); . as $G | ({kind:"G", gid:.id, d, h, a, hg, ag, tot:(.hg+.ag), ppg_h:.T.ppg_h, ppg_a:.T.ppg_a, pen_h:.T.pen_h, pen_a:.T.pen_a, pna_h:.T.pna_h, pna_a:.T.pna_a}), (.P[] | select(.pos != "G") | (.n|toks) as $t | {kind:"P", gid:$G.id, d:$G.d, T:(if .t=="h" then $G.h else $G.a end), O:(if .t=="h" then $G.a else $G.h end), hm:(.t=="h"), p, n, pos, g, a, ppg, ppas, pts:(.g+.a), ppp:(.ppg+.ppas), k1:(($t[0][0:1]) + ($t[1:]|join("")|gsub("[^A-Z]";""))), k2:(($t[0][0:1]) + ($t[-1:]|join("")|gsub("[^A-Z]";"")))})' > OUT/rg434.jsonl
```

**B2: leg join**

```
grep '"sport":"nhl"' R/CLA-269_scripts/audit_legs_replay.jsonl | cat OUT/rg434.jsonl R/CLA-245_scripts/stage_b_asof.jsonl - | jq -c -n 'def kc: if .=="LAK" then "LA" elif .=="SJS" then "SJ" elif .=="TBL" then "TB" elif .=="NJD" then "NJ" else . end; reduce inputs as $r ({G:{}, GT:{}, P:{}, F:{}, FG:{}, L:[]}; if $r.kind=="G" then .G[$r.gid|tostring]=$r | .GT[$r.d + "|" + ($r.a|kc) + ($r.h|kc)] = $r.gid elif $r.kind=="P" then .P[$r.d+"|"+($r.T|kc)+"|"+$r.k1] = $r | .P[$r.d+"|"+($r.T|kc)+"|"+$r.k2] //= $r elif $r.kind=="p" then .F[($r.gid|tostring)+"|"+($r.p|tostring)] = {pp1:$r.f.p_ppp1, pppr:$r.f.pppr, ppsh:$r.f.ppshare, n:$r.f.n} elif $r.kind=="g" then .FG[$r.gid|tostring] = $r.f elif ($r|has("tk")) then .L += [$r] else . end) | . as $S | .L[] | . as $l | (.tk|split("-")) as $x | ($x[0]|ltrimstr("KXNHL")) as $ser | $x[1] as $gt | ("2026-12-"+$gt[5:7]) as $gd | ($S.GT[$gd+"|"+$gt[7:]]) as $gid | ($S.G[$gid|tostring]) as $g | ($S.FG[$gid|tostring]) as $fg | {ticket:$l.ticket, tag:$l.tag, td:$l.d, tk:$l.tk, ser:$ser, gt:$gt, gd:$gd, sd:$l.sd, cls:$l.cls, a:$l.a, pe:$l.p_engine, y:$l.y, stake:$l.stake, ct:$l.contracts, pb96:$l.prot_below_96, ts:$l.ts, gid:$gid, H:$g.h, A:$g.a, tot:$g.tot, ppgg:(if $g then $g.ppg_h+$g.ppg_a else null end), peng:(if $g then $g.pna_h+$g.pna_a else null end), margin_h:(if $g then $g.hg-$g.ag else null end), ppg_h:$g.ppg_h, ppg_a:$g.ppg_a, hg:$g.hg, ag:$g.ag, xppg:$fg.xppg, xpen:$fg.xpen, pg1:$fg.p_ppg1, pg3:$fg.p_ppg3} + (if ($ser=="PTS" or $ser=="GOAL" or $ser=="AST") then ($x[2]|gsub("[0-9]";"")) as $pt | (if $g == null then null elif ($pt|startswith($g.a|kc)) then $g.a elif ($pt|startswith($g.h|kc)) then $g.h else null end) as $T | (if $T then $pt[($T|kc|length):] else null end) as $k | ($S.P[$gd+"|"+(($T // "")|kc)+"|"+($k // "")]) as $P | ($x[3]|tonumber) as $th | (if $P==null then null elif $ser=="PTS" then [$P.pts,$P.ppp] elif $ser=="GOAL" then [$P.g,$P.ppg] else [$P.a,$P.ppas] end) as $st | ($S.F[($gid|tostring)+"|"+(($P.p // 0)|tostring)]) as $f | {kind:"player", T:$T, pk:$k, p:$P.p, n:$P.n, pos:$P.pos, th:$th, act:$st[0], actpp:$st[1], ppp:$P.ppp, pts:$P.pts, tppg:(if $T==null or $g==null then null elif $T==$g.h then $g.ppg_h else $g.ppg_a end), pp1:$f.pp1, pppr:$f.pppr, ppsh:$f.ppsh, nprior:$f.n, matched:($P!=null)} else ($x[2]|gsub("[0-9]";"")) as $tm | ($x[2]|gsub("[^0-9]";"")) as $nn | {kind:"game", gtm:(if $tm=="" then null else $tm end), th:(if $nn=="" then null else ($nn|tonumber) end), matched:($g!=null)} end)' > OUT/legs434_raw.jsonl
```

**B5: tickets**

```
jq -s -c 'group_by(.ticket) | map({ticket:.[0].ticket, tag:.[0].tag, d:.[0].d, n:length, miss:(map(select(.y==0))|length), nul:(map(select(.y==null))|length), nhl:(map(select(.sport=="nhl"))|length), stake:.[0].stake, ct:.[0].contracts, sports:(map(.sport)|unique), won:((map(select(.y==0))|length)==0 and (map(select(.y==null))|length)==0)}) | map(select(.nhl > 0))[]' R/CLA-269_scripts/audit_legs_replay.jsonl > OUT/tk434.jsonl
```

**B3: annotate**

```
cat OUT/tk434.jsonl OUT/legs434_raw.jsonl | jq -c -n 'def fx: if .=="LA" then "LAK" elif .=="SJ" then "SJS" elif .=="TB" then "TBL" elif .=="NJ" then "NJD" else . end; reduce inputs as $r ({T:{}, L:[]}; if ($r|has("won")) then .T[$r.ticket]=$r else .L += [$r] end) | . as $S | .L[] | . as $l | ($S.T[.ticket]) as $t | (if .kind=="game" and .gtm != null then (.gtm|fx) else null end) as $gt | (if $gt == null then null elif $gt == .H then [.hg, .ag, .ppg_h, .ppg_a] else [.ag, .hg, .ppg_a, .ppg_h] end) as $tm | (if .kind=="player" and .act == null then null elif .ser=="SPREAD" then ($tm[0]-$tm[1]) elif .ser=="TEAMTOTAL" then $tm[0] elif .ser=="TOTAL" then .tot elif .ser=="GAME" then ($tm[0]-$tm[1]) elif .kind=="player" then .act else null end) as $v | (if .kind=="player" and .act == null then null elif .ser=="SPREAD" or .ser=="GAME" then (($tm[0]-$tm[2]) - ($tm[1]-$tm[3])) elif .ser=="TEAMTOTAL" then ($tm[0]-$tm[2]) elif .ser=="TOTAL" then (.tot - .ppgg) elif .kind=="player" then (.act - .actpp) else null end) as $v0 | . + {tw:$t.won, tn:$t.n, tmiss:$t.miss, gtf:$gt, v:$v, v0:$v0, ppdrv:(if .y==0 and .sd=="no" and $v0 != null and .ser != "GAME" then ($v0 < .th) elif .y==0 and .sd=="yes" and $v0 != null and .ser != "GAME" then false else null end), ppx:(if .pp1 == null then null else (.pp1 >= 0.20) end), uq:(.tk + "|" + .sd)}' > OUT/legs434.jsonl
```

**B4: timing**

```
grep '"sport": "nhl"' research/loss_autopsy/legs_all.jsonl | jq -c '{lk:(.tag+"|"+.ticker+"|"+.side), ig:(.placed_in_game // false), lh:.lead_h}' | cat - OUT/legs434.jsonl | jq -c -n 'reduce inputs as $r ({M:{}, L:[]}; if ($r|has("lk")) then .M[$r.lk] = $r else .L += [$r] end) | . as $S | .L[] | ($S.M[.tag+"|"+.tk+"|"+.sd]) as $m | . + {tj:($m != null), ig:$m.ig, lh:$m.lh, pre:(if $m == null then null else (($m.ig|not) and ($m.lh == null or $m.lh > 0)) end)}' > OUT/legs434t.jsonl
```

**B6: slate rank**

```
jq -c 'select(.kind=="g" and .d >= "2026-12-03") | {gid, d, xppg:.f.xppg, xpen:.f.xpen}' R/CLA-245_scripts/stage_b_asof.jsonl | jq -s -c 'group_by(.d) | map(sort_by(.xppg) | length as $n | to_entries | map(.value + {rk:(.key/($n-1 + (if $n==1 then 1 else 0 end))), terc:(if $n < 3 then "mid" elif .key < ($n/3|floor) then "lo" elif .key >= ($n - ($n/3|floor)) then "hi" else "mid" end)}))|flatten|.[]' > OUT/slate_rank_xppg.jsonl
```

**P1: unique NO player legs by `pp1`**

```
jq -s -c 'def cl(f): (map(f)) as $r | ($r|length) as $n | (($r|map(.y - .a)|add)/$n) as $g | ($r|group_by(.gid)|map((map(.y - .a)|add) - $g*length)|map(.*.)|add|sqrt/$n) as $se | {n:$n, games:($r|map(.gid)|unique|length), hit:(($r|map(.y)|add)/$n*1000|round/10), ask:(($r|map(.a)|add)/$n*1000|round/10), gap:($g*1000|round/10), se:($se*1000|round/10), brier_ask:(($r|map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000), ppdrv_of_miss:(($r|map(select(.y==0 and .ppdrv))|length)), miss:($r|map(select(.y==0))|length)}; def pb: if .pp1 < 0.10 then "a_lo_lt10" elif .pp1 < 0.20 then "b_mid_10_20" else "c_hi_ge20" end; map(select(.kind=="player" and .sd=="no" and .a != null and .pre != false and .matched and .y != null)) | group_by(.uq) | map(.[0] + {a:(map(.a)|add/length), copies:length}) as $U | {unique_all:($U|cl(.)), by_pp1:($U|group_by(pb)|map({b:(.[0]|pb)} + cl(.))), by_pp1_ask85:($U|map(select(.a>=0.85))|group_by(pb)|map({b:(.[0]|pb)} + cl(.))), by_pp1_ask90:($U|map(select(.a>=0.90))|group_by(pb)|map({b:(.[0]|pb)} + cl(.))), by_ser:($U|group_by(.ser)|map({s:.[0].ser} + cl(.))), by_ser_pp:($U|group_by([.ser, pb])|map({s:.[0].ser, b:(.[0]|pb)} + cl(.))), by_pos_pp:($U|group_by([.pos, pb])|map({pos:.[0].pos, b:(.[0]|pb), n:length, gapcl:(cl(.)|.gap), se:(cl(.)|.se)})), copies_ppdrv:($U|map(select(.y==0))|group_by(.ppdrv)|map({ppdrv:.[0].ppdrv, uniq:length, ticket_legs:(map(.copies)|add)}))}' OUT/legs434t.jsonl > OUT/res_P1_unique_no_legs_by_pp1.json
```

**P3: ticket counterfactuals** (`cat OUT/slate_rank_xppg.jsonl OUT/tk434.jsonl OUT/legs434t.jsonl | jq -c -n '…'`)

```
reduce inputs as $r ({R:{}, T:{}, L:[]}; if ($r|has("terc")) then .R[$r.gid|tostring] = $r.terc elif ($r|has("won")) then .T[$r.ticket] = ($r + {ctv:($r.ct // ((try ($r.tag|capture("(?<m>[0-9]+)X")|.m|tonumber) catch 0) * $r.stake))}) else .L += [$r + {xt:null}] end) | . as $S | ($S.L | map(. + {xt:$S.R[.gid|tostring]})) as $L | def rule($nm): if $nm == "V1_pp1_ge20" then (.kind=="player" and .sd=="no" and .ppx==true) elif $nm == "V1b_pp1_ge30" then (.kind=="player" and .sd=="no" and (.pp1 // 0) >= 0.30) elif $nm == "V3_hi_xppg_game_no" then (.kind=="game" and .sd=="no" and (.ser=="TOTAL" or .ser=="SPREAD" or .ser=="TEAMTOTAL") and .xt=="hi") elif $nm == "V3b_hi_xppg_player_no" then (.kind=="player" and .sd=="no" and .xt=="hi") elif $nm == "O_oracle_ppdrv" then (.ppdrv==true) elif $nm == "O_oracle_any_miss" then (.y==0) else false end; def capflag($k; $pp): group_by(.ticket) | map(group_by([.gid, .T]) | map(if (.[0].kind=="player") then (map(select(.sd=="no" and (if $pp then .ppx==true else true end))) | sort_by(0 - (.a // 0)) | .[$k:] | map(.uq + "|" + .ticket)) else [] end) | flatten) | flatten; ($L | capflag(1; true)) as $C1 | ($L | capflag(2; false)) as $C2 | def cf($nm): ($L | map(. + {v:(if $nm == "C1_one_ppx_no_per_team_game" then ((.uq + "|" + .ticket) as $u | $C1 | index($u) != null) elif $nm == "C2_two_no_per_team_game" then ((.uq + "|" + .ticket) as $u | $C2 | index($u) != null) else rule($nm) end)})) as $X | ($X | map(select(.v))) as $V | ($X | group_by(.ticket) | map(. as $t | ($S.T[$t[0].ticket]) as $tk | ($t | map(select(.v))) as $tv | ($tv | map(select(.y==0)) | length) as $vm | {won:$tk.won, ct:$tk.ctv, st:$tk.stake, resc:(($tk.won|not) and $vm == $tk.miss and $vm > 0), hasv:(($tv|length) > 0), p2:(if $vm == $tk.miss then ($tv | map(.a // 0.9) | reduce .[] as $q (1; . * $q)) else 0 end)})) as $TK | {rule:$nm, legs_vetoed:($V|length), uniq_vetoed:($V|map(.uq)|unique|length), miss_removed:($V|map(select(.y==0))|length), win_removed:($V|map(select(.y==1))|length), exp_repl_miss:($V|map(1 - (.a // 0.9))|add // 0|.*10|round/10), net_miss:((($V|map(select(.y==0))|length) - ($V|map(1 - (.a // 0.9))|add // 0))*10|round/10), tickets_touched:($TK|map(select(.hasv))|length), lost_all_miss_vetoed:($TK|map(select(.resc))|length), won_touched:($TK|map(select(.won and .hasv))|length), exp_wins:($TK|map(.p2)|add*100|round/100), act_wins:($TK|map(select(.won))|length), exp_payout:($TK|map(.p2 * .ct)|add*100|round/100), act_payout:($TK|map(select(.won)|.ct)|add*100|round/100)}; ["V1_pp1_ge20","V1b_pp1_ge30","C1_one_ppx_no_per_team_game","C2_two_no_per_team_game","V3_hi_xppg_game_no","V3b_hi_xppg_player_no","O_oracle_ppdrv","O_oracle_any_miss"][] | cf(.)
```

**P3b: V1 placebo** (`cat OUT/tk434.jsonl OUT/legs434t.jsonl | jq -c -n '…'`)

```
def band: if . == null then "na" elif . < 0.80 then "lt80" elif . < 0.90 then "80_90" else "ge90" end; reduce inputs as $r ({T:{}, L:[]}; if ($r|has("won")) then .T[$r.ticket] = ($r + {ctv:($r.ct // ((try ($r.tag|capture("(?<m>[0-9]+)X")|.m|tonumber) catch 0) * $r.stake))}) else .L += [$r] end) | . as $S | ($S.L | map(select(.kind=="player" and .sd=="no")) | group_by(.uq) | map({uq:.[0].uq, b:(.[0].a|band), ppx:.[0].ppx, h:(.[0].uq | explode | to_entries | map((.key+1) * .value) | add)})) as $P | ($P | group_by(.b) | map({key:.[0].b, value:((map(select(.ppx==true))|length)/length)}) | from_entries) as $rate | ($S.L | group_by(.ticket)) as $G | def ev($set): ($G | map(. as $t | ($S.T[$t[0].ticket]) as $tk | ($t | map(select($set[.uq] == true))) as $tv | ($tv | map(select(.y==0)) | length) as $vm | {p2:(if $vm == $tk.miss then ($tv | map(.a // 0.9) | reduce .[] as $q (1; . * $q)) else 0 end), ct:$tk.ctv, nm:$vm, nr:($tv|map(1 - (.a // 0.9))|add // 0), nv:($tv|length)})) | {ew:(map(.p2)|add), ep:(map(.p2 * .ct)|add), net:((map(.nm)|add) - (map(.nr)|add)), nv:(map(.nv)|add)}; (ev($P | map(select(.ppx==true)) | map({key:.uq, value:true}) | from_entries)) as $obs | [range(1;201) as $s | ev($P | map(select((((.h * ($s*7919 + 13)) % 10007) / 10007) < $rate[.b])) | map({key:.uq, value:true}) | from_entries)] as $D | {obs:$obs, rate:$rate, placebo:{…mean, sd, share ≥ obs for ew, ep, net…}}
```

**P8: walk-forward PP offset**

```
jq -s -c 'def pb: if .f.p_ppp1 < 0.10 then "a" elif .f.p_ppp1 < 0.20 then "b" else "c" end; map(select(.sd=="no" and .ask != null and .f.p_ppp1 != null)) | (map(.d)|unique) as $D | [ $D[3:][] as $d | (map(select(.d < $d))) as $tr | (map(select(.d == $d))) as $te | ($tr | group_by(pb) | map({key:(.[0]|pb), value:(((map(.w - .ask)|add)/length) * (length/(length+200)))}) | from_entries) as $off | $te[] | (.ask + ($off[pb] // 0)) as $p0 | ([([$p0, 0.995]|min), 0.005]|max) as $pp | {d, w, ask, q:$pp, gid, b:pb} ] | {test_legs:length, brier_ask:…, brier_wf:…, diff_by_date:…, hi_bucket:…, ask85:…, ask90:…}' R/CLA-340_scripts/legs340.jsonl
```

The `…` in P3b and P8 marks summary fields printed in the result files (means, SDs and Brier sums over the arrays shown). The full one-line bodies ran as recorded in the session and differ only in those summary objects. The post-mortem stage body is `CLA-434_scripts/stage_pm434.jq`.

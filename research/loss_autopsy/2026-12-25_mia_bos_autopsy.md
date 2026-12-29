# Loss Autopsy — Fri Dec 25, 2026: Heat @ Celtics (MIA@BOS) cluster (CoS-085A)

Generated: Fri Dec 25, 2026, ~2:20 PM PT by Results & Grading. Read-only on Kalshi.
Sources: `data/real_kalshi_combos.jsonl` rows 1785–1796 (read with Python), the 12 `data/real_bets/*dec25*` receipts, Kalshi public market endpoints via `research/live_snipe/kq.py` (GET only), Kalshi portfolio fills/positions/settlements (GET only), ESPN scoreboard `dates=20261225` and summary `event=401909098` (box score + 460 plays).

North star: every ticket should win, so each loss is a model or build-process defect to fix. Nothing below treats a loss as expected.

## 1. Verdict

- **12 automated Dec 25 tickets** were placed by `bet_placer` between 10:40:02 and 11:00:13 AM PT, **$17.9517 all-in**. Verified against the JSONL, the 12 receipts (legs identical to the JSONL on all 12) and Kalshi fills.
- **11 of the 12 are already dead** because at least one MIA@BOS leg missed: **$16.4519**. The one not killed by MIA@BOS is **D25A_50** ($1.4998), whose only two MIA@BOS legs both hit (Sam Hauser 1+ threes YES, 1; Bam Adebayo 12+ rebounds NO, 7).
- **None of the 12 combos has settled on Kalshi yet.** All 12 combo markets are `active` with empty `result`, and all 12 are still open positions. Most MIA@BOS leg markets are also still `active` with empty `result` and empty `expiration_value`. The misses below are graded from the final ESPN box score, and the Kalshi order books agree (each missed YES leg trades at a YES ask of $0.01–$0.06). Confidence that these 11 are lost: **high**.
- **Five distinct MIA@BOS legs missed, all protected YES:** Giannis Antetokounmpo 8+ rebounds (7), Klay Thompson 2+ threes (0), Klay Thompson 10+ PRA (6), Davion Mitchell 4+ assists (2), Paul George 10+ points (6). Every other MIA@BOS leg on the 12 tickets hit (22 distinct legs checked against the box score).
- The game was a **46-point Boston win, 131–85** (pregame DraftKings line on ESPN: BOS −6.5, total 226.5; actual total 216).

## 2. Ticket impact

| Ticket | Ticker (suffix) | Placed (PT) | All-in | Contracts | Filled mult | Target | Legs | MIA@BOS legs | Missed MIA@BOS legs | Status |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| D25_100 | NHEMDSHDI | 10:40:02 | $1.4976 | 4.87 | 3.2519x | 100x | 10 | 4 | Giannis 8+ reb | dead |
| D25_250 | DZJ4H3ULJ | 10:40:12 | $1.4989 | 6.86 | 4.5767x | 250x | 13 | 5 | Klay 10+ PRA, Giannis 8+ reb | dead |
| D25_500 | KYMZRXOTW | 10:40:23 | $1.4983 | 9.49 | 6.3338x | 500x | 15 | 5 | Giannis 8+ reb | dead |
| D25_1000 | GW2IWJQJC | 10:40:34 | $1.4990 | 12.60 | 8.4056x | 1000x | 17 | 4 | Giannis 8+ reb | dead |
| D25_50 | X4NDKKZB4 | 10:41:20 | $1.4991 | 3.85 | 2.5682x | 50x | 8 | 3 | Giannis 8+ reb | dead |
| D25A_50 | NOIZBRI42 | 10:55:39 | $1.4998 | 107.91 | 71.9496x | 50x | 19 | 2 | none | alive so far |
| D25A_100 | JIFA7GHSS | 10:55:48 | $1.4910 | 176.47 | 118.3568x | 100x | 34 | 11 | Klay 2+ 3PM, Giannis 8+ reb | dead |
| D25A_250 | ZWLFN64HD | 10:57:20 | $1.4856 | 277.77 | 186.975x | 250x | 47 | 15 | Klay 2+ 3PM, Davion 4+ ast, Giannis 8+ reb | dead |
| D25A_500 | RFVIQ4NPA | 10:59:52 | $1.4978 | 500.00 | 333.8229x | 500x | 36 | 8 | Klay 2+ 3PM | dead |
| D25B_100 | I4OLZJKMQ | 10:59:56 | $1.4895 | 153.06 | 102.7593x | 100x | 45 | 14 | Davion 4+ ast, Klay 10+ PRA, Giannis 8+ reb | dead |
| D25C_MAX | DUEBTRMRD | 10:59:59 | $1.4984 | 17.38 | 11.599x | 14x | 35 | 12 | Davion 4+ ast, Paul George 10+ pts, Giannis 8+ reb | dead |
| D25B_50 | I42VGDYIK | 11:00:13 | $1.4967 | 100.00 | 66.8137x | 50x | 30 | 10 | Klay 10+ PRA, Giannis 8+ reb | dead |

Filled multiples are far below the ladder targets on wave 1 (for example D25_1000 filled 8.41x against a 1000x target). That is recorded in the rows as `under_target`.

Two other Dec 25 fills are open but are **not** among the 12 automated tickets and carry **no MIA@BOS legs**: `NDZJIZTZN` (10:23 AM PT, 72.12 contracts at $0.3310) and `34LI2IMEF` (10:39 AM PT, 600 contracts at $0.0023). Neither is in the JSONL.

### Which tickets carried each missed leg

| Missed leg | Tickets | Count |
|---|---|---:|
| Giannis 8+ rebounds YES (PROT) | D25_100, D25_250, D25_500, D25_1000, D25_50, D25A_100, D25A_250, D25B_100, D25C_MAX, D25B_50 | 10 |
| Klay 2+ threes YES (PROT) | D25A_100, D25A_250, D25A_500 | 3 |
| Klay 10+ PRA YES (PROT) | D25_250, D25B_100, D25B_50 | 3 |
| Davion Mitchell 4+ assists YES (PROT) | D25A_250, D25B_100, D25C_MAX | 3 |
| Paul George 10+ points YES (PROT) | D25C_MAX | 1 |

Giannis is the **only** missed MIA@BOS leg on 4 tickets: D25_100, D25_500, D25_1000, D25_50 (**$5.9940**). Klay 2+ threes is the only missed leg on D25A_500 ($1.4978).

## 3. Placement-time prices on the missed legs

| Leg | Ticket(s) | model_p | cal_p (p_cal) | cal_p source | side_ask | model − ask | cal − ask | mean_proj | Actual |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| Giannis 8+ reb YES PROT | D25_100, D25_250, D25_500, D25_1000, D25_50 | 0.940084 | 0.905211 | alt_ladder.cal_prob | 0.90 | +0.040 | +0.005 | 13.36 (sd 4.72) | 7 |
| Giannis 8+ reb YES PROT | D25A_100, D25A_250, D25B_100, D25C_MAX, D25B_50 | 0.940084 | 0.9373 | slate_planner_family_shrink | 0.90 | +0.040 | +0.037 | 13.36 | 7 |
| Klay 10+ PRA YES PROT | D25_250 | 0.881463 | 0.88019 | alt_ladder.cal_prob | 0.88 | +0.001 | +0.000 | 19.61 (sd 9.57) | 6 |
| Klay 10+ PRA YES PROT | D25B_100, D25B_50 | 0.881463 | 0.868241 | conservative_family_shrink | 0.87 | +0.011 | −0.002 | 19.61 | 6 |
| Klay 2+ threes YES PROT | D25A_100, D25A_250, D25A_500 | 0.848681 | 0.8487 | slate_planner_family_shrink | 0.85 | −0.001 | −0.001 | 3.99 | 0 |
| Davion Mitchell 4+ ast YES PROT | D25A_250, D25B_100, D25C_MAX | 0.911484 | 0.9115 | slate_planner_family_shrink | 0.95 | **−0.039** | **−0.039** | 8.37 | 2 |
| Paul George 10+ pts YES PROT | D25C_MAX | 0.903986 | 0.904 | slate_planner_family_shrink | 0.94 | **−0.036** | **−0.036** | 19.24 | 6 |

All five are YES legs, so `ask` equals `side_ask` on each. All five have `is_prot = True`. Giannis was `is_lock = True` on the five wave-1 tickets.

**Did p_cal inflate model_p?** No. On every missed leg, cal_p was at or below model_p. The inflation ran the other way on Giannis: model_p 0.940 sat 4.0 points above the 0.90 ask, and the wave-2 calibration kept 0.937. Confidence: **high** (read directly from the placement rows).

**Did the model disagree with the market?** On Davion (model 0.911 vs ask 0.95) and Paul George (0.904 vs 0.94), the market was 3.6–3.9 points **more** confident than the model, and the market was wrong too. So a "model_p >= side_ask" gate would have blocked Davion and Paul George, but it would not have blocked Giannis, which the model priced above the ask. Confidence: **high** on the numbers.

Across all 309 ticket-legs on the 12 tickets, 85 had model_p < side_ask and 93 had cal_p < side_ask.

### Gate warnings and overrides

- Wave 1 receipts (D25_50/100/250/500/1000) record `preplacement_gate` notes:
  - "4 legs from game 26DEC25MIABOS (> 3; informational, no per-game cap)" on D25_100 and D25_1000; "5 legs from game 26DEC25MIABOS" on D25_250 and D25_500.
  - "model-qualified lock leg repeated across tickets (allowed, Dec 22 order): KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8|yes" on D25_250, D25_500, D25_1000 and D25_50.
  - "owner_requested: true; per-leg p_lt_ask_plus_fee_plus_margin relaxed for leg(s) ..." covering every leg on each wave-1 ticket.
  - `fill_fair_override = true` (floor 0.50, or 0.80 on D25_50). Override reason: "Blaine direct request t2849u/t2850u + standing best-effort-fill rule t423u".
- Wave 2 receipts (D25A/D25B/D25C) contain **no** `place_combo_notes`, and the JSONL rows carry no gate fields, so whether gate warnings fired on wave 2 **cannot be verified**. Their override reason is "Blaine direct request t2856u Dec 25 10:45 AM PT for true 50x-1000x 80%/85%/90% ladders", with `fill_fair_override = true` (floor 0.50 on D25A_50/D25A_100, 0.25 on the rest).

## 4. Game: quarter-by-quarter

| Quarter | MIA | BOS | MIA cum | BOS cum | Margin (BOS) |
|---|---:|---:|---:|---:|---:|
| Q1 | 24 | 33 | 24 | 33 | +9 |
| Q2 | 17 | 27 | 41 | 60 | +19 |
| Q3 | 18 | 33 | 59 | 93 | +34 |
| Q4 | 26 | 38 | 85 | 131 | +46 |

- Lead changes: 2. Largest Boston lead: 50 (ESPN team stat). Largest Miami lead: 2. Boston led 98% of the game.
- Boston reached +20 at Q3 11:34 (41–62) and +30 at Q3 7:53 (41–73). ESPN win probability for Boston: 0.876 at end of Q1, 0.976 at halftime, 0.999 at end of Q3.
- Blowout timing: the game was already a 19-point Boston lead at halftime and became a 30+ point blowout midway through Q3.

### Team context

| | FG | 3PT | FT | REB (OREB) | AST | TO | PTS |
|---|---|---|---|---|---|---|---|
| MIA | 28-82 (34%) | 13-44 (30%) | 16-22 | 34 (9) | 18 | 19 | 85 |
| BOS | 49-94 (52%) | 21-47 (45%) | 12-17 | 54 (14) | 29 | 12 (16 incl. team) | 131 |

- Possessions estimate (FGA + 0.44·FTA − OREB + TO): MIA ≈ 101.7, BOS ≈ 99.5. Pace was normal; the gap came from shooting and turnovers, not a slow game.
- Rebound chances went to Boston: Miami missed 54 field goals and 6 free throws, Boston missed 45 field goals and 5 free throws. Boston took 54 rebounds to Miami's 34.
- ESPN injury list: Boston Amari Williams OUT. None of the four players was on the injury list, and the play-by-play has no injury, ejection or technical for any of them.

## 5. The four players: box score

| Player | Team | Role | MIN | PTS | FG | 3PT | FT | OREB | DREB | REB | AST | TO | PF | +/- |
|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Giannis Antetokounmpo | MIA | starter | 28 | 21 | 7-15 | 2-3 | 5-6 | 1 | 6 | **7** | 1 | 1 | 2 | −35 |
| Klay Thompson | MIA | starter | 19 | 2 | 1-7 | **0-4** | 0-0 | 0 | 2 | 2 | 2 | 3 | 0 | −27 |
| Davion Mitchell | MIA | starter | 20 | 4 | 1-5 | 1-3 | 1-2 | 1 | 2 | 3 | **2** | 1 | 3 | −25 |
| Paul George | BOS | starter | 25 | **6** | 2-10 | 2-7 | 0-0 | 0 | 3 | 3 | 2 | 2 | 1 | +43 |

Klay PRA = 2 + 2 + 2 = **6**.

### Stints and minutes by quarter (from play-by-play substitutions)

| Player | Stints (game clock) | Q1 | Q2 | Q3 | Q4 | Pulled for good |
|---|---|---:|---:|---:|---:|---|
| Giannis | Q1 12:00–1:25; Q2 6:20–Q3 1:13 | 10.6 | 6.3 | 10.8 | **0** | Q3 1:13, MIA 56–BOS 93 (BOS +37), replaced by Nikola Jović |
| Klay | Q1 12:00–3:10; Q2 4:41–Q3 6:57 | 8.8 | 4.7 | 5.1 | **0** | Q3 6:57, MIA 42–BOS 73 (BOS +31), replaced by Andrew Wiggins |
| Davion | Q1 12:00–5:47; Q2 12:00–6:20; Q2 4:41–1:42; Q3 12:00–6:57 | 6.2 | 8.7 | 5.1 | **0** | Q3 6:57, MIA 42–BOS 73 (BOS +31), replaced by Myron Gardner |
| Paul George | Q1 12:00–6:05; Q2 12:00–6:20; Q2 3:08–Q3 3:25; Q4 12:00–9:58 | 5.9 | 8.8 | 8.6 | 2.0 | Q4 9:58, MIA 61–BOS 102 (BOS +41), replaced by Jordan Walsh; Boston then emptied the bench at Q4 6:37 |

Stint minutes sum to the box-score minutes for all four (28, 19, 20, 25).

### Fouls (play-by-play)

- Giannis: personal foul Q3 11:44 (1st), shooting foul Q3 9:58 (2nd). Never in foul trouble.
- Klay: 0 fouls.
- Davion: shooting foul Q1 9:11 (1st), loose-ball foul Q2 10:35 (2nd), shooting foul Q2 1:42 (3rd). He was subbed out right after the 3rd foul at Q2 1:42 (MIA 40–BOS 55) and came back at the Q3 tip. Three fouls is not foul trouble in the disqualification sense, but the immediate benching cut his first-half minutes.
- Paul George: personal foul Q2 1:35 (1st). No foul trouble.

## 6. Why each leg missed

**Giannis 8+ rebounds YES (7).** He scored 21 points but took only 7 rebounds in 27.7 minutes (about 0.25 per minute), against a model mean of 13.36. He had 3 rebounds in Q1, 0 in Q2 and 4 in Q3, and his last rebound came at Q3 2:15. He was pulled at Q3 1:13 with Boston up 37 and played no Q4. Two verified factors: a low rebound rate while on the floor, and about 13 minutes of game time lost after the blowout pull. Boston outrebounded Miami 54–34. How many rebounds he would have added in Q4 is unknown. Confidence that the blowout pull contributed: **moderate**. Confidence that his on-court rebound rate was far below projection: **high**.

**Klay 2+ threes YES (0) and Klay 10+ PRA YES (6).** Klay went 0-for-4 from three and 1-for-7 overall in 18.6 minutes, with 3 turnovers. He was pulled at Q3 6:57 (Boston +31) and played no Q4. The miss is mostly cold shooting plus Miami's team-wide 34% shooting, with reduced minutes on top. His PRA projection mean was 19.61 against 6 actual. Confidence: **high** on the box-score facts; **moderate** on the split between shooting and minutes.

**Davion Mitchell 4+ assists YES (2).** Both assists came in Q2 (7:09 and 2:02). He had none in Q1 or Q3, played 19.9 minutes, and was pulled at Q3 6:57. Miami made only 28 field goals and had 18 assists as a team, so there were few made baskets to assist. He was also benched right after his 3rd foul late in Q2. Confidence: **moderate**.

**Paul George 10+ points YES (6).** George played 25.3 minutes, including 2.0 in Q4, and went 2-for-10 (2-for-7 from three) with no free throws. Boston scored 131, so this was not a team-offense problem: Tatum scored 30, White 20 and Pritchard 19. He was pulled at Q4 9:58 with Boston up 41, after scoring his last points at Q3 6:51. This is mainly an individual shooting and usage miss, with a smaller minutes cut. Confidence: **high** that it was not caused by Boston's offense; **moderate** on the role explanation.

## 7. Shared game script vs independent misses

- **Shared and verified:** Boston led by 19 at half and by 30+ from Q3 7:53. Three Miami starters (Giannis, Klay, Davion) were pulled in Q3 and played **zero** Q4 minutes. George, on the winning side, played only 2.0 Q4 minutes. Miami shot 34% and committed 19 turnovers. Confidence: **high**.
- **Not shared:** Paul George played for the team that won by 46 and still scored 6 in 25 minutes. His miss is not explained by Miami's collapse. Confidence: **high**.
- **Minutes alone do not explain the misses.** Giannis played 28 minutes and George 25, both normal starter totals, and both still missed. Klay (19) and Davion (20) lost more time. Confidence: **high**.
- **Cross-ticket concentration turned one game into 11 dead tickets.** Giannis alone appears on 10 of 12 tickets and is the only missed leg on 4 of them. Confidence: **high**.

## 8. Concentration counterfactual (conditional)

A dropped leg would be replaced by another leg, and later games (PHI@LAL, OKC@MIN, DEN@GS) are not final. So these counts are "tickets with no remaining known MIA@BOS miss", not confirmed saves.

Applying a per-leg reuse cap in placement order, dropping a missed leg once it has already been used on k earlier tickets:

| Reuse cap | Tickets left with no known MIA@BOS miss | Stake |
|---|---|---:|
| k = 1 | D25_500, D25_1000, D25_50, D25A_500, D25B_100, D25B_50 | $8.9804 |
| k = 2 | D25_500, D25_1000, D25_50, D25A_500, D25B_50 | $7.4909 |
| k = 3 | D25_1000, D25_50 | $2.9981 |

A per-game cap inside one ticket would not have removed Giannis from the 4 tickets where he was the only miss, because the damage came from repeating him across tickets. The wave-1 gate already warned "legs from game MIABOS > 3" and "lock leg repeated across tickets", and both warnings were informational only.

## 9. Downside-tail findings for Model Researcher

1. **Blowout-minutes truncation for starters, both sides.** Three Miami starters played 0 Q4 minutes and George played 2.0. Test a minutes distribution with a blowout branch conditioned on pregame spread (here BOS −6.5) rather than a single mean. OOS test: compare floor-leg hit rates for starters in games decided by 20+ against the model's probability. Confidence the mechanism matters: **moderate**.
2. **Giannis rebound floor was priced off a mean of 13.36 (sd 4.72) at model_p 0.940, and he finished with 7.** Check whether the rebound model conditions on opponent rebound share and game script. Boston won the rebound battle 54–34. Confidence that the projection was far too high for this game: **high**; confidence in the specific cause: **low**.
3. **Low-attempt shooters' cold tail.** Klay went 0-for-4 from three against a mean of 3.99 threes and model_p 0.849. Test whether 3PM and PRA floor probabilities for players with low shot volume have enough zero-make mass. Confidence: **moderate**.
4. **Assist floors depend on teammate shooting.** Davion needed 4 assists; Miami made 28 shots and had 18 assists. Model_p 0.911 vs ask 0.95 and mean 8.37 vs 2 actual. Test an assist model tied to team shot-making. Confidence: **moderate**.
5. **Market-disagreement legs.** Davion and George were priced 3.6–3.9 points below the ask by the model, and both missed. Where the market is much higher than the model, the leg still missed here, so the lesson is not "trust the market". Flag legs where model_p is well below side_ask as low-confidence floors rather than treating the ask as confirmation. Confidence: **low** (n = 2 legs).
6. **Upper band.** Giannis at model_p 0.940 / cal_p 0.905–0.937 missed by one rebound. This fits the previously reported 0.90–0.95 band shortfall (Dec 25 calibration report: 88.7% actual vs 92.1% predicted over 30 days). Confidence: **moderate**.
7. Do **not** widen NCAAB totals tails and do **not** adopt the p_cal > ask gate (MR-40). Nothing here supports either.

## 10. Build-process findings for Grok Bot / Bet Placer

1. **Per-leg reuse across tickets.** Giannis 8+ rebounds YES was on 10 of 12 tickets. The gate warned about repeated lock legs and allowed it. A cross-ticket reuse cap is the single largest lever on this slate (see section 8). Confidence: **high** that reuse multiplied the loss.
2. **Per-game concentration inside tickets.** Wave-2 tickets carried 8–15 MIA@BOS legs each (D25A_250 had 15 of 47). Confidence: **high** on the counts.
3. **Relaxed per-leg edge check.** Wave-1 receipts show "per-leg p_lt_ask_plus_fee_plus_margin relaxed" for every leg, under owner_requested. Davion and George were placed with model_p 3.6–3.9 points under the ask. Confidence: **high** on the record; whether relaxing caused the loss is **moderate**, since Giannis was above the ask and still missed.
4. **Wave-2 gate logging gap.** Wave-2 receipts have no gate notes, so warnings cannot be audited. Confidence: **high**.
5. **Protected YES legs.** All five misses were *PROT YES. Confidence: **high** on the fact; the PROT label itself did not protect against the miss.

## 11. Chief of Staff summary vs verified data

- "11 of 12 automated Dec 25 tickets busted on MIA@BOS": **confirmed** as dead on missed MIA@BOS legs. Not yet settled on Kalshi.
- Giannis 8+ reb, got 7, on 10/12 tickets: **confirmed**.
- Klay 2+ 3PM and 10+ PRA, 0 threes, 6 PRA, 6 tickets: **confirmed**. These are two separate legs on 3 tickets each, with no overlap.
- Davion Mitchell 4+ ast, got 2, 3 tickets: **confirmed**.
- Paul George 10+ pts, got 6, D25C_MAX: **confirmed**.
- "~85–94% model YES legs": model_p ranged from **0.8487** (Klay 2+ threes) to **0.9401** (Giannis). The low end is just under 85%.
- "4 legs": **confirmed**, counting the two Klay legs separately it is five distinct missed legs on four players.

## 12. Not verified

- Kalshi settlement result and `expiration_value` for the missed legs and the 11 combos: still empty at ~2:14 PM PT.
- Whether wave-2 gate warnings fired: not recorded.
- Whether any of the four players was limited by an unreported injury: no evidence in ESPN injury list or play-by-play, but not independently checked elsewhere.
- Final outcome of D25A_50 and of the other legs on the dead tickets: later games not final.

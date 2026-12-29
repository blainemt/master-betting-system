# CLA-325 — Leg-selection rules: Potential assists and assist-to-pass %

Claude Architect, Worker 4. Written 2026-12-27 (PT). Research and specification only: no production code, database, order, RFQ, daemon or commit was touched, and no result for a game on or after December 27 was opened. Catalog item NBA-03 (`research/discovery/niche_micro_stats_catalog.md:57`). This is the third brief on the stat, after CLA-140 (walk-forward validation) and CLA-230 (shadow prototype).

**Decision.** Potential assists, assist-to-pass share and teammate conversion luck earn no probability shift and no veto on any assists leg. That confirms both earlier briefs, and it holds inside every cushion class tested here. What does separate assists floors is plainer: how far the rung sits below the player's 20-game assist mean. A "2+ assists" floor on a player averaging 5 or more hit 97.4% of 497 player-games; the same rung on a player averaging 4 to 5 hit 88.4% of 318; on a player averaging 2.5 to 4 it hit 78.0% of 708. Kalshi prices most of this already, so the cushion does not beat the mid as a probability. It is useful as a label, a tie-break and an audit check: floors priced 0.90+ whose cushion is bare or unknown hit 86.8% against a 93.1% ask (114 legs), while the rest hit 94.7% against 93.9% (171 legs). That contrast is −7.1 ± 3.4 points, fails a walk-forward Brier test, and is uneven across the two halves of the sample, so it is proposed as a shadow tag with a forward test, not as a rule. The remaining rules are counting rules: caps on one player's share of a day, one leg per player and side, no assists NO ceilings, and switch players instead of tightening a rung. All are proposals for Blaine. Nothing here is live.

**How the numbers were produced.** This runner refuses Python and DuckDB. Every number marked [M] was printed by a single-line `jq` program; the programs and extracts are in `CLA-325_scripts/` (§11). The Python in §6.2 and in the scripts folder is a specification and was not executed.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed, not tested.

---

## 1. Summary

1. **The stat itself stays null [C, M].** True potential assists and passes made are still not on disk. The play-by-play twins from CLA-140 (potential assists per 36, assists ÷ potential assists, conversion luck over 5, 10 and 20 games, assist-to-pass share) add nothing to an assists ladder, and the CLA-230 lost-target flag did not survive its checks. New here: inside each cushion class the twins are flat. One cell looked large (low assist-to-pass share, bare 2+ floors, 86.9% against 71.2%) and turned out to be a minutes proxy (31 against 22 average minutes). De-lucking the mean changes the class of 21 of 1,001 floors.
2. **Cushion class is the usable field [M].** Rung against 20-game mean, three classes: CORE (2+ at mean ≥ 5.0, 4+ at mean ≥ 7.5), THIN (2+ at 4.0–5.0, 4+ at 6.0–7.5, 6+ at 9.0+), BARE (anything tighter). On the player-game panel CORE 2+ hit 96.7% in Nov 4–Dec 2 and 98.0% in Dec 3–25; THIN 2+ hit 87.4% and 89.1%; CORE 4+ hit 93.0% and 100%. No 6+ cell reaches 90%.
3. **The market already prices it [M].** On real YES assists quotes at 0.90+, CORE legs hit 96.3% against a 95.5% ask (81 legs) and THIN legs 93.3% against 92.5% (90 legs). As a probability the cushion table loses to the mid (Brier 0.0722 against 0.0694 on 222 legs). The leg probability stays the tight Kalshi mid [C: CLA-261, CLA-274].
4. **Where price and cushion disagree, outcomes sided with the cushion, weakly [M].** BARE legs priced 0.90+ hit 84.3% against 92.3% (51 legs, −7.9 ± 4.5). Legs with no usable history hit 88.9% against 93.8% (63 legs, −4.9 ± 4.3). Together: −7.1 ± 3.4 against the other classes (z −2.1 by date, −2.2 by player). First half −22.4 ± 7.7 on 22 legs, second half −2.8 ± 3.2 on 92. A walk-forward haircut built from it made Brier worse (+0.0036 ± 0.0022).
5. **The 2+ rung is where placed floors failed [M].** Placed assists floors, Dec 21–26: 2+ rungs 62 of 80 (77.5%, mean ask 0.899); 4+ rungs 30 of 31 (96.8%, mean ask 0.907). On real quotes at 0.90+ the 2+ rung ran −3.1 ± 1.6 points under its ask and the 4+ rung +2.8 ± 2.0. The class table explains it: most placed 2+ floors were on players averaging under 5.
6. **Price was the stronger key on placed legs [M].** Placed floors priced 0.90+ hit 59 of 67 (88.1%); under 0.90, 41 of 52 (78.8%); at 0.96+, 23 of 23. Within 0.90+, CORE and THIN hit 28 of 30, BARE and unknown 31 of 37. On Dec 26 the only missed floor priced 0.90+ was a BARE leg.
7. **A tighter rung costs 10 to 17 points [M].** For a player averaging 6.0–7.5, the 2+ rung hit 97.0% and the 4+ rung 87.2%. At 7.5–9.0, 4+ hit 96.3% and 6+ 79.3%. This quantifies the standing order: switch players, do not tighten.
8. **Assists NO ceilings under-hit [M, C].** NO legs at 0.90+ hit 92.7% against 94.2% (590 legs, −1.5 ± 0.6), the third brief to find it. The standing order against player NO ceilings stands for assists.
9. **Floors are close to independent [M].** Two passers on one team: +0.046 ± 0.049 (813 pairs). Passer and opponent passer: +0.051 ± 0.052. Passer floor with a teammate's points floor: +0.108 ± 0.054. A player's assists floor with his own rebounds floor: +0.21 ± 0.10. Floors lose about 3 points in blowouts and in games 15+ under the total, neither significant, and a pre-game spread of 10+ shows −1.9 ± 3.1.
10. **Real tickets were concentrated [M].** Dec 26: 19 of 37 tickets held a missed assists leg; two players sat on 35% and 38% of the day's tickets and both missed. Dec 27 (outcomes unopened): one THIN 2+ floor sits on 17 of 28 tickets carrying $50.42 of $80.88; 30 of 194 YES assists slots are BARE; 8 slots are assists NO ceilings.
11. **Rules proposed (§4):** price-first inclusion with the cushion class logged on every assists leg; a shadow "price–cushion conflict" tag; no twin, minutes, model or spread veto; no assists NO ceilings; one leg per player, stat and side; day caps of 50% (CORE) and 25% (other classes) of tickets and dollars on one player; at most one weak-class assists leg per ticket; switch players when a cap binds. Protected Picks and `*PROT` on every YES player prop are unchanged. Dabble slips stay at exactly 16 legs.
12. **Promotion (§9).** Nothing clears the bar. The conflict tag needs about 260 flagged legs (roughly 40 slate dates) to reach t 3.0 if the gap is as large as measured. The caps are risk controls and need Blaine's decision, not a t-statistic.

---

## 2. Data, panels and timing guards

| Source | Use | Coverage |
|---|---|---|
| `CLA-140_scripts/feat140.jsonl` | Player-game panel: 20-game assist mean, minutes and twins built from earlier games only, with tonight's assists | 3,636 rows, 35 dates, Nov 4–Dec 25 |
| `CLA-140_scripts/legs140.jsonl` | Real Kalshi assists quotes joined to the panel (ask, bid, production probability, result) | 2,581 rows, 17 dates, Dec 3–25; 2,444 under 5c wide (866 YES, 1,578 NO); 1,928 joined |
| `CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi NBA legs in four markets, for same-game dependence | 13,215 rows, same 17 dates |
| `CLA-078_scripts/nba_2027_ou.jsonl` | Closing total and spread per game (ESPN pick-centre, not audited against a book) | 344 games |
| `CLA-140_scripts/prot140.jsonl` | Placed assists `*PROT` floors with grades | 85 graded, Dec 21–25 |
| `CLA-236_scripts/fwd26_legs.jsonl` | Placed Dec 26 legs graded from `leg_grades` | 52 assists legs (34 YES, 18 NO) |
| `CLA-230_scripts/state230_20261227.jsonl`, `shadow_nba03_20261227.jsonl` | As-of player state and the pre-game NBA-03 feed | 406 players; 424 rows |
| `data/real_bets/2026-12-26_*.json` | Ticket leg lists for the Dec 26 post-mortem | 37 ticket records, $184.75 (three are in-game tickets in another layout, $14.87) |
| `data/real_bets/2026-12-27_*.json` | Ticket leg lists, pre-bet fields only | 28 tickets, $80.88 |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 122 NBA assist-family legs |

True potential assists and passes made (NBA Stats `leaguedashptstats`, Passing) are not archived on this box [C: CLA-140 §2.1]. "Assist-to-pass" is therefore the twin `a2p` = assists ÷ (assists + FGA + 0.44 × FTA + turnovers) over the last 20 games, which tracks Cleaning the Glass `AST:Usg` at 0.954 [C: CLA-140 §4.2].

**Terms.**

- *m20*: mean assists over the player's last 20 games on disk before the game scored (8 minimum). *min20*: mean minutes over the same games. *n20*: games in the window.
- *Rung*: the Kalshi assists threshold. Only 2, 4, 6, 8, 10, 12 and 14 exist in the quote rows.
- *Cushion class*, for a YES floor. **CORE**: rung 2 with m20 ≥ 5.0, or rung 4 with m20 ≥ 7.5. **THIN**: rung 2 with 4.0 ≤ m20 < 5.0, rung 4 with 6.0 ≤ m20 < 7.5, or rung 6 with m20 ≥ 9.0. **BARE**: any other YES floor with history. **UNVERIFIED**: no as-of row or n20 < 8. **NO_CEILING**: any NO-side assists leg.
- *Weak class*: BARE or UNVERIFIED.
- *Gap*: hit rate − mean ask, in points. *Mid*: (ask + bid) ÷ 2. *Tight*: ask − bid under 5 cents.

**Timing guards.** m20, min20 and the twins use games before the one scored. The play-by-play archive has a hole (Nov 18–30 and several late-December dates) [C: CLA-230 §2.2], so "last 20" means the last 20 on disk; on Dec 27, 33 of the 42 players with a placed assists leg have at least one team game missing from their state [M]. Folds are chronological: a fit period of 16 dates (Nov 4–Dec 2) and a test period of 19 dates (Dec 3–25) on the panel, and two halves split at Dec 11 on real legs.

**How the class thresholds were chosen.** The band edges of §3.2 were fixed before any class test. The CORE cuts (5.0 and 7.5) were then read off the band table with both periods visible. They are the first band at which the fit-period frequency passes 94% for the 2+ rung and 93% for the 4+ rung, so the fit period alone gives the same cuts, but this was not a blind selection. The THIN lower edges (4.0, 6.0) are round numbers. The only sample scored after the classes were fixed is the Dec 26 placed-leg set (34 YES legs).

**Measures.** Standard errors on real legs are clustered by slate date and, where shown, by player. Panel errors are clustered by player. Dependence between two legs is the mean product of standardised residuals (y − p) ÷ √(p(1 − p)); zero means they miss together no more often than chance. A cell that hit 100% has a clustered error of zero by construction, so contrasts against such a cell are not read as tests.

**Scope.** NBA only. The stat has no tracked source for NCAAB, and NCAAB legs are excluded from live tickets by standing order. No other sport appears.

---

## 3. Results

### 3.1 The stat itself: twins inside cushion classes [C, M]

Earlier results, unchanged [C]: the potential-assist twin correlates 0.985 with plain assists per 36; conversion luck regresses but is worth under one point on a 93% leg; no arm improved Brier on floors or ceilings (CLA-140 §6); the lost-target flag showed −8.4 ± 3.0 on real legs and failed five of six checks (CLA-230 §9).

New [M]: hit rate of the class's own rung by tercile of each twin, player-game panel, all 35 dates.

| Class (rung) | n | Potential assists per 36: low / mid / high | Assist-to-pass: low / mid / high | 20-game luck: cold / mid / hot |
|---|---:|---|---|---|
| BARE (2+, m20 2.5–4) | 708 | 80.9 / 78.8 / 74.2 | **86.9 / 75.8 / 71.2** | 79.7 / 80.5 / 73.7 |
| THIN (2+, m20 4–5) | 318 | 85.8 / 92.5 / 86.8 | 89.6 / 88.7 / 86.8 | 91.5 / 90.6 / 83.0 |
| CORE (2+, m20 5+) | 497 | 97.6 / 98.2 / 96.4 | 98.8 / 97.6 / 95.8 | 97.6 / 97.6 / 97.0 |
| THIN (4+, m20 6–7.5) | 164 | 88.9 / 90.9 / 81.8 | 90.7 / 89.1 / 81.8 | 88.9 / 85.5 / 87.3 |
| CORE (4+, m20 7.5+) | 106 | 97.1 / 94.3 / 97.2 | 97.1 / 94.3 / 97.2 | 100 / 91.4 / 97.2 |

Tercile errors are 1 to 5 points (clustered by player).

- **Assist-to-pass in the BARE class is a minutes proxy.** The low third averages 31.1 minutes and the high third 22.5 at the same m20 (3.1 and 3.2). A player with few assists and a high assist share of his actions is a low-usage, low-minute player. Restricted to m20 3–4 and min20 ≥ 28 the thirds read 87.5 / 84.0 / 82.7 (errors 4 to 6). Nothing remains.
- **Hot luck in the THIN 2+ class.** The hot third hit 83.0% against 91.0% for the other two (about −8 points, z near −1.8). Same sign in the fit period (77.1 against 92.6) and the test period (84.7 against 91.4), and with min20 ≥ 28 (85.1 against 91.6). CLA-140 found the opposite ordering on real YES legs at 0.90+ (the cold third was worst), so this is logged under the existing `PA_HOT_CONV` label and changes nothing.
- **De-lucked mean.** Replacing m20 by m20 − luck20 moves 21 of 1,001 floors across the 5.0 line. The 17 demoted hit 15 (88.2%); the 4 promoted hit 4. The direction is right and the count is too small to matter: luck20 has a standard deviation of 0.12 assists.

### 3.2 The cushion table [M]

Frequency of reaching each rung by m20 band, player-game panel. "Fit" is Nov 4–Dec 2, "test" is Dec 3–25.

| m20 band | n | Players | Mean min20 | 2+ all | 2+ fit / test | 4+ all | 4+ fit / test | 6+ all | 6+ fit / test |
|---|---:|---:|---:|---:|---|---:|---|---:|---|
| 2.5–3.5 | 522 | 72 | 26.4 | 75.3 | 77.8 / 73.1 | 32.2 | 36.8 / 28.3 | 9.0 | 10.9 / 7.4 |
| 3.5–4.0 | 186 | 46 | 29.0 | 85.5 | 88.5 / 82.2 | 55.9 | 58.3 / 53.3 | 23.7 | 19.8 / 27.8 |
| 4.0–5.0 | 318 | 54 | 28.4 | 88.4 | 87.4 / 89.1 | 61.3 | 61.5 / 61.1 | 25.2 | 22.4 / 27.4 |
| 5.0–6.0 | 227 | 34 | 31.4 | **96.9** | 97.4 / 96.4 | 79.7 | 82.1 / 77.3 | 49.3 | 48.7 / 50.0 |
| 6.0–7.5 | 164 | 23 | 32.2 | **97.0** | 94.0 / 99.0 | 87.2 | 85.1 / 88.7 | 64.6 | 58.2 / 69.1 |
| 7.5–9.0 | 82 | 13 | 33.6 | **98.8** | 97.9 / 100 | **96.3** | 93.8 / 100 | 79.3 | 75.0 / 85.3 |
| 9.0+ | 24 | 3 | 35.7 | **100** | 100 / 100 | **95.8** | 88.9 / 100 | 87.5 | 88.9 / 86.7 |

The 2+ rung jumps from 88% to 97% at a mean of 5.0 and is flat above it. The 4+ rung reaches the mid-90s only at 7.5. The 6+ rung never reaches 90% on this sample (three players in the top band).

By class, with errors clustered by player:

| Class | Fit: hit (n, players) | Test: hit (n, players) | Pooled |
|---|---|---|---|
| CORE 2+ | 96.7 ± 1.1 (241, 47) | 98.0 ± 1.0 (256, 44) | 484 of 497, 97.4% |
| THIN 2+ | 87.4 ± 2.9 (143, 40) | 89.1 ± 2.4 (175, 39) | 281 of 318, 88.4% |
| BARE 2+ (m20 2.5–4) | 80.9 ± 2.4 (335, 76) | 75.3 ± 2.7 (373, 74) | 552 of 708, 78.0% |
| CORE 4+ | 93.0 ± 2.8 (57, 12) | 100 (49, 9) | 102 of 106, 96.2% |
| THIN 4+ | 85.1 ± 4.4 (67, 18) | 88.7 ± 3.1 (97, 20) | 143 of 164, 87.2% |
| BARE 4+ (m20 4.5–6) | — | 73.5 ± 3.9 (170, 37) | — |
| THIN 6+ (m20 9+) | 88.9 (9, 3) | 86.7 (15, 3) | 21 of 24, 87.5% |

Sensitivity to the cut (all players at or above it):

| Cut for 2+ | 3.5 | 4.0 | 4.5 | 5.0 | 5.5 | 6.0 |
|---|---:|---:|---:|---:|---:|---:|
| Fit hit (n) | 92.3 (480) | 93.2 (384) | 95.3 (297) | 96.7 (241) | 96.6 (178) | 96.0 (124) |
| Test hit (n) | 92.3 (521) | 94.4 (431) | 95.9 (316) | 98.0 (256) | 98.0 (201) | 99.3 (146) |

| Cut for 4+ | 6.0 | 6.5 | 7.0 | 7.5 | 8.0 | 8.5 |
|---|---:|---:|---:|---:|---:|---:|
| Fit hit (n) | 88.7 (124) | 92.0 (100) | 93.6 (78) | 93.0 (57) | 93.5 (31) | 90.0 (20) |
| Test hit (n) | 92.5 (146) | 94.3 (105) | 97.0 (67) | 100 (49) | 100 (35) | 100 (25) |

Minutes inside a class (test period): CORE 2+ with min20 ≥ 26 hit 98.3 ± 1.0 (236), under 26 hit 95.0 ± 3.8 (20). THIN 2+ hit 90.5 ± 2.4 (126) and 85.7 ± 5.5 (49).

**What a tighter rung costs.** Same players, next rung up: m20 5.0–6.0, 96.9% → 79.7%; m20 6.0–7.5, 97.0% → 87.2%; m20 7.5–9.0 (4+ → 6+), 96.3% → 79.3%. Ten to seventeen points of hit rate per step.

### 3.3 Real Kalshi quotes [M]

Tight YES and NO assists quotes, Dec 3–25. Calibration of the ask:

| Side | Ask band | Legs | Hit | Mean ask | Gap |
|---|---|---:|---:|---:|---:|
| YES | 0.50–0.85 | 416 | 77.6 | 75.7 | +2.0 ± 1.8 |
| YES | 0.85–0.90 | 165 | 88.5 | 87.3 | +1.2 ± 1.4 |
| YES | 0.90–0.95 | 173 | 89.0 | 91.9 | −2.9 ± 1.8 |
| YES | 0.95+ | 112 | 95.5 | 96.3 | −0.7 ± 1.8 |
| YES | 0.96+ | 62 | 96.8 | 97.3 | −0.5 ± 2.0 |
| NO | 0.85–0.90 | 319 | 85.6 | 87.0 | −1.5 ± 1.2 |
| NO | 0.90+ | 590 | 92.7 | 94.2 | −1.5 ± 0.6 |
| NO | 0.95+ | 280 | 95.0 | 96.7 | −1.7 ± 1.3 |

All YES legs at 0.90+: 285 legs, hit 91.6%, mean ask 93.6%, mean mid 92.8%. The counts are larger than CLA-140's (222 and 474) because legs without a feature row are kept here.

**By rung.**

| Ask band | 2+ rung | 4+ rung | 6+ rung |
|---|---|---|---|
| 0.90+ | 90.8 vs 93.9 (218 legs, −3.1 ± 1.6) | 95.5 vs 92.7 (66, +2.8 ± 2.0) | 1 leg |
| 0.85–0.90 | 86.7 vs 87.4 (98, −0.6 ± 2.3) | 92.1 vs 87.3 (63, +4.8 ± 3.2) | 4 legs |
| 0.50–0.85 | 77.8 vs 75.1 (234, +2.6 ± 2.1) | 75.4 vs 76.3 (134, −1.0 ± 4.3) | 85.1 vs 76.5 (47, +8.6 ± 5.3) |

The 2+ rung minus the 4+ rung at 0.90+: −4.5 ± 3.3 by date, ± 3.0 by player; −5.8 ± 6.8 through Dec 11, −3.9 ± 3.9 after; −3.5 ± 3.4 without Dec 21. At 0.85+: −5.0 ± 2.7. Same sign everywhere, z between −1 and −2.

**By class and price.**

| Ask band | CORE | THIN | BARE | UNVERIFIED |
|---|---|---|---|---|
| 0.95+ | 98.2 vs 96.6 (57) | 100 vs 95.4 (23) | 83.3 vs 96.7 (6) | 88.5 vs 96.3 (26) |
| 0.90–0.95 | 91.7 vs 93.0 (24) | 91.0 vs 91.5 (67) | 84.4 vs 91.7 (45) | 89.2 vs 92.1 (37) |
| 0.85–0.90 | 100 vs 87.2 (8) | 87.9 vs 87.4 (58) | 88.1 vs 87.1 (59) | 87.5 vs 87.3 (40) |
| **0.90+** | **96.3 vs 95.5 (81), +0.8 ± 1.7** | **93.3 vs 92.5 (90), +0.8 ± 2.1** | **84.3 vs 92.3 (51), −7.9 ± 4.5** | **88.9 vs 93.8 (63), −4.9 ± 4.3** |
| All asks | 96.7 vs 94.5 (91) | 89.5 vs 89.2 (172) | 79.7 vs 78.9 (413) | 83.7 vs 84.4 (190) |

Over all asks every class is priced correctly (BARE +0.8 ± 1.8). The shortfall is confined to weak-class legs that the market nevertheless prices at 0.90+. Under 0.90 the same classes are fine (+1.0 ± 3.0, +0.2 ± 5.2).

**Contrasts at 0.90+** (first group minus second, gap against the ask):

| Contrast | Legs | By date | By player | Through Dec 11 | After Dec 11 | Without Dec 21 |
|---|---|---:|---:|---:|---:|---:|
| Weak class vs CORE + THIN | 114 vs 171 | −7.1 ± 3.4 | ± 3.3 | −22.4 ± 7.7 | −2.8 ± 3.2 | −6.0 ± 3.3 |
| BARE vs CORE + THIN | 51 vs 171 | −8.7 ± 4.8 | ± 4.5 | — | — | — |
| Not CORE vs CORE (joined legs) | 141 vs 81 | −3.1 ± 2.6 | ± 3.6 | −3.9 ± 3.2 | −2.6 ± 4.0 | −1.3 ± 2.2 |
| m20 ÷ rung under 2.0 vs 2.0+ | 73 vs 149 | −6.6 ± 2.8 | ± 3.9 | −11.2 ± 5.9 | −4.2 ± 3.2 | −5.5 ± 3.0 |
| min20 under 26 vs 26+ | 30 vs 192 | −5.7 ± 7.7 | ± 5.2 | −8.5 ± 13.6 | −3.6 ± 8.8 | — |
| Raw model under 0.90 vs 0.90+ | 141 vs 144 | 0.0 ± 3.6 | ± 3.1 | — | — | — |
| No history vs joined | 63 vs 222 | −3.7 ± 4.5 | — | — | — | — |

The first-half weak-class figure rests on 22 legs that hit 72.7%. In the second half the 92 weak legs hit 90.2% against a 93.2% ask. The ratio version does not hold at 0.85+ (−1.1 ± 1.7; +1.4 ± 1.9 after Dec 11). The production model's raw probability does not pick out the misses, and at 0.85+ legs it rated under the floor did better against their ask (+3.1 ± 1.5).

**As a probability, the cushion loses to the mid.** YES legs with a feature row:

| Probability | Brier, all asks (604 legs) | Brier, ask 0.90+ (222 legs) |
|---|---:|---:|
| Ask | 0.1170 | 0.0693 |
| Mid | 0.1172 | 0.0694 |
| Production calibrated p | 0.1173 | 0.0692 |
| Cushion table (fit-period frequencies) | 0.1266 | 0.0722 |
| min(mid, table) | 0.1262 | 0.0719 |
| Mean of mid and table | 0.1201 | 0.0696 |

**Walk-forward class haircut.** For each date from Dec 7, each 0.90+ leg's mid was shifted by its group's (weak or not) mean hit − mid on all earlier dates, 20 earlier legs required. On 235 legs over 13 dates Brier went from 0.0696 to 0.0733: **+0.0036 ± 0.0022, worse.** The early gap (−22 points) over-corrected the later weak legs to 82.4% when they hit 90.2%. The learned shift had shrunk to −5.0 points by the last date.

### 3.4 Placed floors, Dec 21–26 [M]

119 graded YES assists legs (85 from Dec 21–25, 34 from Dec 26); 100 hit (84.0%).

| Split | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| 2+ rung | 80 | 62 (77.5%) | 0.899 |
| 4+ rung | 31 | 30 (96.8%) | 0.907 |
| 6+ and 8+ rungs | 8 | 8 | 0.82 |
| Ask 0.90+ | 67 | 59 (88.1%) | 0.943 |
| Ask under 0.90 | 52 | 41 (78.8%) | 0.836 |
| Ask 0.96+ | 23 | 23 | — |
| 2+ rung, ask 0.90+ | 46 | 39 (84.8%) | — |
| 4+ rung, ask 0.90+ | 21 | 20 (95.2%) | — |

| Class | Ask 0.90+: hit of legs (mean ask) | Ask under 0.90: hit of legs (mean ask) |
|---|---|---|
| CORE | 15 of 15 (0.960) | 0 of 2 (0.845) |
| THIN | 13 of 15 (0.929) | 4 of 5 (0.870) |
| BARE | 6 of 9 (0.936) | 23 of 28 (0.822) |
| UNVERIFIED | 25 of 28 (0.943) | 14 of 17 (0.848) |

CORE and THIN at 0.90+: 28 of 30 (93.3%). Weak class at 0.90+: 31 of 37 (83.8%). The two CORE misses are one player on one night, bought under 0.90 in both the protected and the standard series.

**Dec 26, the one sample scored after the classes were fixed.** 34 YES legs: 2+ rungs 19 of 25 (mean ask 0.909), 4+ rungs 7 of 7, higher rungs 2 of 2. At 0.90+: 19 of 20, and the miss was a BARE 2+ leg (m20 3.8, ask 0.92). CORE and THIN at 0.90+: 13 of 13. Weak class at 0.90+: 6 of 7. Under 0.90: 9 of 14. It agrees with the pattern and is far too small to confirm it.

18 assists NO legs were also placed on Dec 26; 17 hit. Only five were priced 0.85+.

### 3.5 Right tail [M]

NO ceilings on joined legs at 0.90+: 474 legs, 92.6% against 94.3% (−1.7 ± 0.6). By distance of the rung above m20: 2 to 4 assists above, 92.9% against 94.0% (336 legs, −1.2 ± 1.0); 4 to 6 above, 92.9% against 95.2% (127, −2.3 ± 2.1). The tail is fatter than the ask at every distance.

Base rates for a big night, player-game panel:

| m20 band | n | 8+ | 10+ | 12+ | 14+ | m20 + 4 or more |
|---|---:|---:|---:|---:|---:|---:|
| 2.5–4.0 | 708 | 3.7 | 0.6 | 0.1 | 0.0 | 4.2 |
| 4.0–5.0 | 318 | 9.4 | 2.5 | 1.3 | 0.3 | 4.7 |
| 5.0–6.0 | 227 | 20.3 | 7.5 | 2.6 | 1.3 | 7.5 |
| 6.0–7.5 | 164 | 32.9 | 17.7 | 5.5 | 0.0 | 12.2 |
| 7.5–9.0 | 82 | 51.2 | 31.7 | 14.6 | 8.5 | 9.8 |
| 9.0+ | 24 | 66.7 | 37.5 | 12.5 | 0.0 | — |

The twins do not find the breakouts. "m20 + 4 or more" for cold against hot 10-game luck: 4.7 / 4.4, 5.5 / 3.4, 8.3 / 6.6, 14.0 / 12.4 in the first four bands. For high against low assist-to-pass: 4.0 / 4.5, 5.0 / 4.4, 8.8 / 6.2, 9.8 / 14.6. No consistent sign worth a rule. The quote panel holds no cheap YES assists legs (the lowest ask is 0.39), so a YES breakout leg cannot be tested against a price here.

### 3.6 Dependence [M]

Real legs: one floor per player and market (the tightest rung with ask ≥ 0.85, tight quote), residuals against the mid, errors clustered by game.

| Pair in one game | Pairs | Games | Dependence | Both hit / product of mids |
|---|---:|---:|---:|---|
| Two passers, same team | 309 | 101 | +0.067 ± 0.068 | 82.8 / 80.8 |
| Two passers, opposing teams | 426 | 103 | −0.063 ± 0.045 | 81.7 / 81.7 |
| Passer floor + teammate's points floor | 613 | 105 | +0.108 ± 0.054 | 79.4 / 79.4 |
| Passer floor + teammate's threes floor | 561 | 108 | +0.009 ± 0.043 | 81.1 / 79.3 |
| Passer floor + teammate's rebounds floor | 1,194 | 109 | −0.027 ± 0.025 | 80.8 / 80.6 |
| Passer floor + opponent's points floor | 772 | 109 | +0.077 ± 0.043 | 81.2 / 79.2 |
| Same player: assists + rebounds | 285 | 107 | +0.21 ± 0.10 | 83.5 / 80.7 |
| Same player: assists + points | 231 | 103 | +0.089 ± 0.075 | 82.3 / 79.4 |
| Same player: assists + threes | 198 | 96 | −0.010 ± 0.040 | 83.8 / 80.2 |

Player-game panel, one floor per player with m20 ≥ 3.5 (rung 4 at m20 ≥ 7.5, else rung 2), residuals against the band frequency: teammates +0.046 ± 0.049 (813 pairs, 217 games; both hit 83.3% against a product of 84.1%); opponents +0.051 ± 0.052 (1,098 pairs).

Floor hit rate by game state, same 1,001 panel floors (226 games with a close), against the band frequency:

| State | Floors | Games | Hit | Expected | Gap |
|---|---:|---:|---:|---:|---:|
| Final total 20+ over the close | 134 | 29 | 93.3 | 91.6 | +1.7 ± 2.3 |
| Final total not 20+ over | 867 | 197 | 91.8 | 92.1 | −0.3 ± 1.0 |
| Final total 15+ under the close | 167 | 36 | 89.2 | 92.2 | −3.0 ± 2.3 |
| Final margin 20+ | 183 | 40 | 88.0 | 91.3 | −3.4 ± 2.8 |
| Final margin under 20 | 818 | 186 | 92.9 | 92.2 | +0.7 ± 0.9 |
| Pre-game spread 10+ | 161 | 38 | 90.1 | 92.0 | −1.9 ± 3.1 |
| Pre-game spread 10+, m20 ≥ 5 only | 80 | 37 | 95.0 | 96.7 | −1.7 ± 2.9 |
| Pre-game total under 222 | 358 | 80 | 90.8 | 92.0 | −1.2 ± 1.7 |

In a 20-point game the floor players averaged 89% of their usual minutes. Nothing here reaches |z| 1.5. A NO-Over tail-total leg wins in the "not 20+ over" row, where floors hit 91.8% against 93.3% when it loses: a small negative tie, not significant.

### 3.7 Exposure on real tickets [M]

**Dec 26 (graded).** 37 ticket records, $184.75. 33 held assists legs (211 leg slots). **19 tickets carrying $93.75 held at least one missed assists leg.** Three of the 37 are in-game tickets by name (`D26LIVE_PROT_*`, $14.87 together, all three among the 19); without them it is 16 of 34 tickets and $78.88 of $169.88.

| Missed leg | Class | Ask | m20 | Tickets | Share of day's tickets | Dollars | Share of day's dollars |
|---|---|---:|---:|---:|---:|---:|---:|
| Ingram 2+ | THIN (n20 = 8) | 0.88 | 4.1 | 13 | 35% | $63.96 | 35% |
| Boozer 2+ (protected + standard series) | CORE (n20 = 15) | 0.85 / 0.84 | 5.1 | 10 + 4 | 38% | $69.11 | 37% |
| D. Murray 2+ | BARE | 0.92 | 3.8 | 6 | 16% | $29.10 | 16% |
| Jenkins NO 8+ | NO_CEILING | 0.83 | 4.4 | 4 | 11% | $19.85 | 11% |
| Wagler 2+ (in-game tickets only), J. Green 2+ | BARE, UNVERIFIED | 0.82, 0.88 | 2.5, — | 2, 1 | — | $9.89, $4.76 | — |

On the 34 pre-game-layout tickets alone the two shared legs sat on 10 tickets (29%) and 11 tickets (32%).

In 18 of the 19 tickets a CORE or THIN leg was among the misses, and the nineteenth lost its only assists leg on the NO 8+ ceiling. No ticket was lost to a BARE or UNVERIFIED floor alone, so the class label would not have saved the day. Every missed YES leg except one was bought under 0.90. Three YES assists legs sat in the standard (not `*PROT`) series.

**Dec 27 (leg lists only; outcomes unopened).** 28 tickets, $80.88. 27 hold assists legs: 202 slots, 194 YES and 8 NO. Every assists leg is in the `*PROT` series. Tickets carry 38 to 129 legs; the largest holds 17 assists floors.

| Class | Slots | Players | Note |
|---|---:|---:|---|
| CORE | 72 | 13 | Mean ask 0.95 |
| THIN | 92 | 20 | Includes one 6+ rung (m20 9.4, ask 0.90) |
| BARE | 30 | 10 | 21 slots priced 0.90+ (four players) |
| NO_CEILING | 8 | 3 | NO 10+ twice (m20 6.1, ask 0.91), NO 12+ once (m20 6.3, ask 0.92) |

Most-shared legs: Lendeborg 2+ (THIN, m20 4.2, ask 0.92) on 17 tickets, 61% of the day, $50.42 (62%). Holiday 2+ (THIN, m20 4.4, min20 27, ask 0.91) on 14, $42.95 (53%). Hart 2+ (BARE, m20 3.9, ask 0.94) on 14, $40.96 (51%). Black 2+ (CORE, m20 5.3) on 14, $40.78 (50%). Edgecombe 2+ (THIN, m20 4.15) on 11, $32.36 (40%). 33 of the 42 players have stale state.

### 3.8 Dabble [M]

Graded NBA assist-family legs in the CLA-088 table:

| Stat | Side | Legs | Hit | Mean model p |
|---|---|---:|---:|---:|
| Assists | Less | 65 | 38 (58.5%) | 0.638 |
| Assists | More | 12 | 9 (75.0%) | 0.563 |
| Points + rebounds + assists | Less | 25 | 14 (56.0%) | 0.595 |
| Points + rebounds + assists | More | 8 | 5 | 0.493 |
| Rebounds + assists | More / Less | 7 / 1 | 3 / 1 | 0.547 |
| Points + assists | More | 4 | 2 | 0.527 |
| **Family** | **Less** | **91** | **53 (58.2%)** | **0.625** |
| **Family** | **More** | **31** | **19 (61.3%)** | **0.534** |

Assists Less with a line of 3.5 or lower: 18 of 29. Higher lines: 20 of 36. The Less side ran about 4 points under the engine's probability and the More side about 8 over, on samples where neither gap reaches z 1.5. This repeats the direction of the Kalshi NO-ceiling shortfall and of CLA-111. It supports a counter, not a ban.

### 3.9 Multiple-testing count [M]

About 290 test cells were read in this brief: 53 band and rung cells, 37 first-pass gate contrasts, 20 class-gate and weak-class contrasts, 24 class-by-price cells, 36 dependence and game-state cells, 14 right-tail cells, 33 twin-in-class cells, about 30 placed-leg splits, and about 40 class and grid cells on the panel. About 170 further numbers are descriptive frequencies. The Bonferroni bar for 290 two-sided tests at 5% is |z| ≥ 3.76.

| Result | z | Clears 3.76 |
|---|---:|---|
| Assists NO ceilings at 0.90+ under their ask | −2.5 (all), −2.8 (joined) | No, but the third report of it |
| Weak class vs CORE + THIN at 0.90+ | −2.1, −2.2 | No |
| Same, first half only | −2.9 | No |
| m20 ÷ rung under 2.0 at 0.90+ | −2.4 by date, −1.7 by player | No |
| 2+ rung vs 4+ rung at 0.90+ | −1.4 | No |
| Low assist-to-pass in the BARE class | +3.6 | No, and it is a minutes proxy |
| Hot luck in THIN 2+ | about −1.8 | No |
| Passer + teammate points; same player assists + rebounds | +2.0; +2.1 | No |
| Raw model under the floor at 0.85+ (wrong way) | +2.1 | No |

Two printed cells exceeded 3 only because the comparison group hit 100% and so carried no variance; they are not listed. These cells belong in the multiple-testing ledger beside those from CLA-140 and CLA-230.

---

## 4. The rules

Status column: **Standing** = already Blaine's order, restated so the rule set is complete. **Proposed** = new, shadow-only until Blaine says yes. **Rejected** = tested and not adopted. Rule IDs carry the prefix PA.

### 4.1 Inclusion thresholds

| ID | Rule | Status | Basis |
|---|---|---|---|
| S1 | Every Kalshi parlay has Protected Picks on. Every YES player prop is a `*PROT` market | Standing | Standing orders |
| S2 | A Dabble slip is exactly 16 legs | Standing | Standing orders |
| S3 | Six core sports only; no soccer, tennis, UFC; no NCAAB legs on live tickets | Standing | Standing orders |
| PA-I1 | **Price first.** An assists leg enters on its probability gate alone: Blaine's requested floor against the leg probability the builder already uses, with the tight Kalshi mid as the reference. Every NBA-03 field (potential assists per 36, assists ÷ potential assists, conversion luck, assist-to-pass, three-point mix, lost-target share) carries `p_shift = 0.0` | Proposed (confirms CLA-140, CLA-230) | §3.1, §3.3: table Brier 0.0722 vs mid 0.0694; class haircut +0.0036 ± 0.0022 |
| PA-I2 | **Cushion class on every assists leg.** CORE, THIN, BARE, UNVERIFIED or NO_CEILING as defined in §2, written to the shadow row with m20, min20, n20, staleness and `class_rate_ref`. A label, not a probability | Proposed | §3.2 |
| PA-I3 | **Protected star floor, assists family.** A `*PROT` YES floor of class CORE with min20 ≥ 26 and fresh state. Used for reports and caps; changes no probability | Proposed (definition) | Panel test 98.3% (236); real quotes at 0.95+ 56 of 57; placed at 0.90+ 15 of 15 |
| PA-I4 | **Price–cushion conflict, last resort.** A YES floor priced 0.90+ whose class is BARE or UNVERIFIED is tagged `PA_PRICE_CUSHION_CONFLICT` and is used only after every CORE and THIN candidate at the ticket's floor. Shadow now. If the forward test in §9 confirms it, such a leg needs an ask of 0.96+ or is skipped | Proposed, shadow | §3.3: −7.1 ± 3.4; fails walk-forward; uneven halves. Placed: 31 of 37 vs 28 of 30 |
| PA-I5 | **`*PROT` price floor unchanged.** Whatever floor the class evidence sets (earlier studies put it at 96c). Cushion class neither relaxes nor tightens it | Cited | [C: CLA-210, CLA-276, CLA-296]. Here: YES 0.90–0.95 hit 89.0% vs 91.9%; placed floors at 0.96+ hit 23 of 23 |
| PA-I6 | **6+ and above are not floors.** A 6+ rung is THIN at best (m20 ≥ 9; 21 of 24). It enters only on the price gate and counts as non-CORE for every cap. YES rungs of 8+ are breakout legs (PA-V6) | Proposed | §3.2 |
| PA-I7 | **Tracked tier.** If NBA Stats Passing is ever archived daily with fetch times, the class definition stays (m20 is a box statistic) and §3.1 is rerun on the tracked fields. Until then `tracking_tier = "twin_only"` | Proposed | [C: CLA-230 §12.4] |

### 4.2 Vetoes and tie-breaks

| ID | Rule | Status | Basis and size |
|---|---|---|---|
| PA-V1 | No veto, haircut or rung change from any NBA-03 twin, from the lost-target flag, or from target concentration | Rejected as rules | [C: CLA-140, CLA-230]; §3.1 |
| PA-T1 | **Tie-break order.** Between assists floors at the same probability and price: CORE, then THIN, then BARE or UNVERIFIED; within a class, min20 ≥ 26 before lower minutes, fresh state before stale | Proposed, free | §3.2. Costs nothing if the class is noise |
| PA-V2 | **No minutes veto.** min20 under 26 is the tag `PA_LOW_MINUTES` and a tie-break | Rejected as a veto | −5.7 ± 7.7 (30 legs); panel 95.0% vs 98.3% inside CORE |
| PA-V3 | **The model neither promotes nor demotes.** A raw model probability under the floor does not remove a leg the price gate accepts, and one above it does not rescue a leg the gate rejects | Rejected as a gate | 0.0 ± 3.6; +3.1 ± 1.5 the wrong way at 0.85+. Agrees with [C: CLA-306] |
| PA-V4 | **No assists NO ceilings.** The standing order against player NO ceiling traps applies to every assists rung. Tag `PA_NO_CEILING` | Standing, re-measured | −1.5 ± 0.6 on 590 legs; fatter tail at every distance |
| PA-V5 | **One leg per player, stat and side per ticket; never a YES floor and a NO ceiling on one player.** Tags `PA_V5_NESTED_RUNG`, `PA_V4_BAND` | Proposed | Keeps player counts honest; the band's joint probability is p_floor + p_ceiling − 1 |
| PA-V6 | **No assists breakout legs under the current construction.** If one is ever used as a booster it is a `*PROT` YES 10+ rung on a player with m20 ≥ 7.5 (base rate 32% to 38%), and it is never justified by a "due" reading of the twins | Proposed, preventive | §3.5 |
| PA-V7 | **No spread or total veto.** A pre-game spread of 10+ or a low total does not remove an assists floor. "Blowout" and "low-scoring" are post-mortem labels | Rejected as a veto | −1.9 ± 3.1; −1.2 ± 1.7 |
| PA-V8 | **Stale state is a status.** A class built from state with a missing team game carries `PA_STALE_STATE`; with n20 under 8 it is UNVERIFIED | Proposed | 33 of 42 players on Dec 27 |
| PA-V9 | **Pre-game only.** These rules describe legs placed before tip. In-game legs are flagged and kept out of every pre-game table | Carried from sibling briefs | [C: CLA-217] |

### 4.3 Exposure caps

| ID | Rule | Status | Basis |
|---|---|---|---|
| PA-E1 | **One player's share of a wave and of a day.** A CORE assists floor may sit on at most half the rungs of a 100x / 250x / 500x / 1000x wave (rounded down) and at most 50% of the day's tickets and dollars. Any other class: at most one rung in four and 25% of the day. Tag `PA_E1_PLAYER_DAY_CAP` | Proposed | Dec 26: two shared 2+ floors at 35% and 38% of tickets both missed. Dec 27: a THIN floor on 61% of tickets |
| PA-E2 | **Weak-class legs per ticket.** At most 1 assists floor of class BARE or UNVERIFIED per ticket. Tag `PA_E2_WEAK_CAP` | Proposed, shadow | §3.3, §3.4 |
| PA-E3 | **Passers per team per ticket.** At most 2 assists legs from one team | Proposed, risk preference | §3.6 shows no dependence, so this is insurance against one blowout or one late scratch, not a correlation fix |
| PA-E4 | **Same-player stack.** An assists floor plus the same player's rebounds or points floor counts as one player for PA-E1 and as two legs for price. At most 2 legs per player per ticket | Proposed | +0.21 ± 0.10 and +0.09 ± 0.075; placed same-player stacks ran 3.8 points under their asks [C: CLA-282] |
| PA-E5 | **Dabble.** One assist-family leg per player and at most 2 per team per slip. Across slips built for one day, one player on at most half of them. Count assists Less legs per slip in the audit. Exactly 16 legs | Proposed | §3.8. No class test exists for Dabble lines |

The caps do not raise any single ticket's hit probability. They cut the chance that one passer's bad night removes most of a ladder at once. The 50% and 25% figures are risk preferences and are Blaine's to set.

### 4.4 Independence requirements

| Pair on one ticket | Treat as | Use |
|---|---|---|
| Assists floors from different games | Independent [C: CLA-087] | No cross-game haircut |
| Two passers on one team | Independent (+0.046 ± 0.049; +0.067 ± 0.068) | Allowed up to PA-E3. Shared makes do not make them a hedge |
| Passers on opposing teams | Independent (+0.051 ± 0.052; −0.063 ± 0.045) | No restriction |
| Passer floor + teammate's points floor | Mildly positive (+0.108 ± 0.054); joint equals the product | Allowed; logged as `pair_passer_scorer` |
| Passer floor + teammate's threes or rebounds floor | Independent | No restriction |
| A player's assists floor + his own rebounds or points floor | Positively tied | One unit of risk (PA-E4) |
| A player's assists floor + his own assists ceiling | Mutually exclusive misses | Not allowed (PA-V5, PA-V4) |
| Assists floor + NO-Over tail total, same game | Slightly negative, not significant | Prefer the booster from a game with no assists floor on the ticket; same-game is allowed with the tag `PA_SAME_GAME_TAIL` |
| Assists floor + big-spread favourite leg, same game | Negative in realised blowouts (−3.4 ± 2.8, minutes 89% of usual) | Prefer different games; logged, not vetoed |

An "independent booster" for a ticket that holds assists floors therefore means a tail-total or spread leg from a game with no assists floor on that ticket.

### 4.5 Replacement policy when a rule binds

1. Replace the leg with a **different player**, same family, equal or better class, equal or higher mid, a different team if the team cap is what bound.
2. Never move to a tighter rung on the same player. If the safer rung is at its exposure cap, switch players. §3.2 prices the alternative at 10 to 17 points of hit rate.
3. Never replace a `*PROT` YES prop with an unprotected one.
4. A Dabble slip is refilled to exactly 16 legs before it is shown to Blaine.
5. If no replacement clears the probability floor, the ticket is built with one leg fewer (Kalshi) or the slip is not issued (Dabble). The floor is not lowered.

### 4.6 Combo multiplier efficiency

- **PA-M1 [M]. A BARE floor buys no multiplier.** At 0.90+ the mean asks are 0.955 (CORE), 0.925 (THIN) and 0.923 (BARE): per-leg multipliers of 1.047, 1.081 and 1.083. Hit rate ÷ ask is 1.008, 1.009 and 0.913. THIN and BARE cost the same and BARE hit 9 points less; CORE gives up 3% of a leg's multiplier for 3 points of hit rate and breaks even on value.
- **PA-M2 [M, weak]. The efficient assists floor is the 4+ rung on a 7.5+ passer.** All 4+ rungs priced 0.90+ cost about what a THIN 2+ leg costs (mean ask 0.927) and hit 95.5% (66 legs, +2.8 ± 2.0). The 19 of them on 7.5+ passers hit 19 of 19 at a mean ask of 0.945. The CORE 4+ class hit 96.2% on the panel, and placed 4+ rungs of every class hit 30 of 31.
- **Ticket arithmetic.** Seventeen assists floors at the CORE rate of 96.3% all hit 52.7% of the time; at the THIN rate of 93.3%, 30.8%. The measured Dec 27 mix on the largest ticket (10 CORE, 6 THIN, 1 BARE) gives 38.1% at the in-sample class rates of §3.3.
- **Cited, not re-measured.** Tickets under 25x fill at the product of asks [C: CLA-311]; marginal leg credit falls as A ÷ (A + f) on large tickets [C: CLA-266]. Adding the eighteenth assists floor to a 1000x ticket is paid for at well under its ask.

### 4.7 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors | A star assists floor is CORE: 2+ on a 5+ passer or 4+ on a 7.5+ passer. Keep `*PROT`, keep the price floor, cap his share of the day |
| Right-tail breakouts | No assists NO ceilings (PA-V4). No twin finds a breakout. YES breakouts are not part of the construction (PA-V6) |
| Independent tail-total / spread boosters | Take the booster from a game with no assists floor on the ticket. Same-game ties are small and not significant |
| Dabble 16-leg accuracy | PA-E5 counters. Assists Less ran 58.5% against a 0.638 engine probability on 65 legs |
| Combo multiplier efficiency | PA-M1 and PA-M2: drop BARE for THIN at no multiplier cost; the 4+ rung on a high-assist passer is the best-priced floor |
| Pre-bet and post-mortem audit | Class, conflict tag, stale state, NO ceilings, nested rungs, team count and player share of the day are all countable before placement (§8) |

---

## 5. Worked examples

### Example 1: pre-bet tagging of the Dec 27 tickets (real leg lists, outcomes unopened) [M]

Ticket `D27_NBA_YES90_1000X`: 129 legs, $3.37, 17 assists floors, all `*PROT`, all priced 0.91+.

| Check | Result |
|---|---|
| PA-I2 class mix | 10 CORE, 6 THIN, 1 BARE |
| PA-I4 conflict tag | 1 leg (BARE 2+ priced 0.90+) |
| PA-E2 weak-class cap (1) | At the cap, not over |
| PA-V4 NO ceilings | 0 |
| PA-V5 nested rungs / bands | 0 / 0 |
| PA-E3 passers per team (2) | Over the cap: `PA_E3_TEAM_CAP` fires |
| Product of the 17 asks | 0.518 |
| Product of in-sample class rates | 0.381 |

Across the day, the tags that fire (from `audit_2026-12-27.json`):

| Tag | Count | Where |
|---|---|---|
| `PA_E1_PLAYER_DAY_CAP` | 7 player-sides | Lendeborg 2+ (THIN, 61% of tickets, 62% of dollars, cap 25%); Holiday 2+ (THIN, 50%, 53%); Hart 2+ (BARE, 50%, 51%); Edgecombe 2+ (THIN, 39%, 40%); Rollins 2+ and Acuff 4+ (THIN, 29% each). Black 2+ (CORE) is at 50% of tickets and 50.4% of dollars, so the dollar share trips the 50% cap by a hair |
| `PA_PRICE_CUSHION_CONFLICT` | 21 slots | Hart 2+ at 0.94 (14 tickets), M. Brown 2+ at 0.92 (5), Dosunmu 2+ at 0.92 (1), Bane 2+ at 0.93 (1) |
| `PA_E2_WEAK_CAP` | 6 tickets | `PROT_A_1000X` (5 BARE floors), `PROT_B_500X` (5), `PROT_C90_1000X` (4), `PROT_B_1000X`, `PROT_C90_250X`, `PROT_C90_500X` (2 each) |
| `PA_E3_TEAM_CAP` | 4 tickets | `NBA_YES90_1000X`, `NBA_YES90_500X`, `PM_PROT_1000X`, `PM_PROT_500X` |
| `PA_NO_CEILING` | 8 slots | Three `NBA_NO90` tickets: NO 10+ on two passers averaging 6.1 (ask 0.91), NO 12+ on one averaging 6.3 (ask 0.92) |
| `PA_V5_NESTED_RUNG`, `PA_V4_BAND`, `PA_NOT_PROT` | 0 | Clean |
| `PA_MARKET_DISCOUNT` | 11 slots | CORE floors bought under 0.90 (a 2+ at 0.85 on 6 tickets, a 4+ at 0.89 on 5) |
| `PA_STALE_STATE` | 161 of 202 slots | 33 of 42 players |
| `PA_LOW_MINUTES`, `PA_WIDE_QUOTE` | 14, 45 slots | Tie-break and quote-quality notes |
| `PA_UNDER_PROT_FLOOR_96` | 145 of 194 YES slots | Informational: the cited class floor is 96c |

The NO 10+ legs show how the base-rate table reads in an audit. Players in the 6.0–7.5 band reached 10 assists in 17.7% of 164 player-games; these two sit at the bottom of the band, so perhaps 12% to 14%. A NO ask of 0.91 needs 9% or less.

What the rules would have changed, had they been live: Lendeborg, Holiday, Edgecombe and Hart each move down to 7 tickets, replaced by CORE floors on other players (13 CORE players are already on the day's lists); the 21 conflict slots are filled last; the 8 NO slots are not built. No probability and no stake changes.

### Example 2: post-mortem of Dec 26 (graded) [M]

- 19 of 37 tickets ($93.75 of $184.75) held a missed assists leg. Three of them were in-game tickets, which these pre-game rules do not cover (PA-V9).
- The two widest-held misses were 2+ floors bought at 0.88 and 0.85 on players with 8 and 15 games of history. Price said "not a 90% leg"; class said THIN and CORE. Price was right.
- The one miss priced 0.90+ was BARE (m20 3.8). The conflict tag would have marked it.
- Under PA-E1 each of the two shared legs would have been held to 25% (THIN) and 50% (CORE) of tickets: at most 9 and 18 tickets against the 13 and 14 actually held. The THIN cap binds; the CORE cap does not.
- Split of each miss by cause follows CLA-230's post-mortem row (volume, conversion, share). No Dec 26 summaries are on disk, so that split could not be run for this date.

The lesson for selection is PA-I1, not PA-I4: on Dec 26 the legs that failed were the ones the market had priced under 0.90.

### Example 3: a ladder where a cap binds (illustrative probabilities, not quotes)

A wave of four rungs at $2.50 each ($10.00). Passer A is CORE (2+ rung, m20 6.4, mid 0.97) and is already on the 100x and 250x tickets: two of four rungs and $5.00, the PA-E1 limit.

- The 500x ticket wants more multiplier. A's 4+ rung at a mid of 0.87 is the tempting swap. It is refused twice over: it is a tighter rung on the same player, and at m20 6.4 the 4+ rung is THIN (87% on the panel against 97% for his 2+ rung).
- The replacement is passer B, CORE (2+ rung, m20 5.6, mid 0.96), from a different team.
- If no CORE floor is free, a THIN floor (m20 4.6, mid 0.93) may be used on one rung ($2.50, its 25% limit).
- If only a BARE floor at 0.92 remains, it is the last resort, carries `PA_PRICE_CUSHION_CONFLICT`, and is the ticket's single weak-class leg. Otherwise the ticket is built one leg short.

### Example 4: Dabble 16-leg slip (illustrative)

A draft slip holds five assist-family legs: three assists Less, one assists More, one points + rebounds + assists Less. Two of the assists Less legs are on teammates and a third leg is on one of the same two players.

- PA-E5: the same-player pair is reduced to one leg; the team count is then 2, at the limit.
- The removed leg is replaced by a leg on a different player from another game, and the slip is shown at exactly 16 legs.
- The audit prints "assists Less legs: 3" beside the measured 58.5% (65 legs) so the count is visible; it is not a ban.

---

## 6. Implementation

### 6.1 Feature definitions (exact)

| Field | Definition |
|---|---|
| `m20` | Sum of assists ÷ games over the player's last 20 games before the slate date that are on disk; null if fewer than 8 |
| `min20`, `n20` | Mean minutes and game count over the same window |
| `state_stale_games` | Team games played since the player's last game on disk (0 = fresh) |
| `rung` | Integer threshold from the ticker suffix; valid values 2, 4, 6, 8, 10, 12, 14 |
| `mid`, `width`, `tight` | (ask + bid) ÷ 2; ask − bid rounded to four decimals; width < 0.05. Round before comparing: a raw floating-point 0.94 − 0.89 is 0.0499… and passes |
| `prot` | Series name contains `PROT` |
| `cushion_ratio` | m20 ÷ rung |
| `cushion_class` | §2. Order of checks: NO side → NO_CEILING; missing m20 or n20 < 8 → UNVERIFIED; then the rung table |
| `class_rate_ref` | Pooled panel frequency: CORE 2+ 0.974, CORE 4+ 0.962, THIN 2+ 0.884, THIN 4+ 0.872, THIN 6+ 0.875; null otherwise. Reference only |
| Twins | `pa36_tw`, `conv20_tw`, `luck10_tw`, `luck20_tw`, `a2p_tw`, `mix3_tw` copied from the `cla230.nba03.v1` row unchanged; `p_shift = 0.0` |

Constants: CORE cuts 5.0 and 7.5; THIN cuts 4.0, 6.0, 9.0; minimum history 8 games; low-minutes line 26; conflict price 0.90; day caps 0.50 and 0.25; weak-class cap 1; team cap 2; legs per player 2.

### 6.2 Prototype Python (specification; not executed in this runner)

```python
CORE = {2: 5.0, 4: 7.5}
THIN = {2: 4.0, 4: 6.0, 6: 9.0}
RATE = {("CORE", 2): 0.974, ("CORE", 4): 0.962,
        ("THIN", 2): 0.884, ("THIN", 4): 0.872, ("THIN", 6): 0.875}

def cushion_class(side, rung, m20, n20):
    if side == "no":
        return "NO_CEILING"
    if m20 is None or n20 is None or n20 < 8:
        return "UNVERIFIED"
    if rung in CORE and m20 >= CORE[rung]:
        return "CORE"
    if rung in THIN and m20 >= THIN[rung]:
        return "THIN"
    return "BARE"

def leg_tags(leg):
    c, t = leg["cushion_class"], []
    yes = leg["side"] == "yes"
    if not yes:
        t.append("PA_NO_CEILING")
    if yes and not leg["prot"]:
        t.append("PA_NOT_PROT")
    if yes and leg["ask"] >= 0.90 and c in ("BARE", "UNVERIFIED"):
        t.append("PA_PRICE_CUSHION_CONFLICT")
    if yes and c == "CORE" and leg["ask"] < 0.90:
        t.append("PA_MARKET_DISCOUNT")
    if (leg.get("state_stale_games") or 0) >= 1:
        t.append("PA_STALE_STATE")
    if leg.get("min20") is not None and leg["min20"] < 26:
        t.append("PA_LOW_MINUTES")
    if leg["ask"] - leg["bid"] >= 0.05:
        t.append("PA_WIDE_QUOTE")
    if yes and leg["ask"] < 0.96:
        t.append("PA_UNDER_PROT_FLOOR_96")
    return t

def ticket_tags(legs):
    t, yes = [], [l for l in legs if l["side"] == "yes"]
    if sum(l["cushion_class"] in ("BARE", "UNVERIFIED") for l in yes) > 1:
        t.append("PA_E2_WEAK_CAP")
    seen = {}
    for l in legs:
        seen.setdefault(l["player"], []).append(l["side"])
    if any(s.count("yes") > 1 or s.count("no") > 1 for s in seen.values()):
        t.append("PA_V5_NESTED_RUNG")
    if any("yes" in s and "no" in s for s in seen.values()):
        t.append("PA_V4_BAND")
    teams = {}
    for l in legs:
        teams[(l["game_key"], l["team"])] = teams.get((l["game_key"], l["team"]), 0) + 1
    if any(n > 2 for n in teams.values()):
        t.append("PA_E3_TEAM_CAP")
    return t

def day_caps(legs, tickets):
    n_t = len(tickets)
    total = sum(t["stake"] for t in tickets)
    stake = {t["tag"]: t["stake"] for t in tickets}
    out = []
    for key in sorted({(l["player"], l["side"]) for l in legs}):
        mine = [l for l in legs if (l["player"], l["side"]) == key]
        tags = sorted({l["ticket_tag"] for l in mine})
        t_share = len(tags) / n_t
        d_share = sum(stake[g] for g in tags) / total if total else 0.0
        core_only = all(l["cushion_class"] == "CORE" for l in mine)
        cap = 0.50 if core_only else 0.25
        out.append({"player": key[0], "side": key[1], "tickets": len(tags),
                    "ticket_share": t_share, "dollar_share": d_share, "cap": cap,
                    "tags": ["PA_E1_PLAYER_DAY_CAP"] if max(t_share, d_share) > cap else []})
    return out
```

Every function returns labels. None returns a probability, a stake or a changed leg list. The fuller port, its fixtures and its test file are in the scripts folder (§11); the jq stage outputs are the reference.

---

## 7. Shadow-output schema

Leg row, `cla325.nba03.rules.v1` (one per assists leg slot on a ticket):

```json
{
  "schema_version": "cla325.nba03.rules.v1",
  "mode": "shadow",
  "slate_date": "2026-12-27",
  "ticket_tag": "D27_NBA_YES90_1000X",
  "ticker": "KXNBAASTPROT-26DEC27…-2",
  "side": "yes",
  "rung": 2,
  "player": "…",
  "team": "NYK",
  "game_key": "…",
  "ask": 0.94, "bid": 0.91, "mid": 0.925, "width": 0.03, "tight": true,
  "prot": true,
  "m20": 3.89, "min20": 30.8, "n20": 19,
  "state_stale_games": 2,
  "cushion_ratio": 1.95,
  "cushion_class": "BARE",
  "class_rate_ref": null,
  "tracking_tier": "twin_only",
  "tags": ["PA_PRICE_CUSHION_CONFLICT", "PA_STALE_STATE", "PA_UNDER_PROT_FLOOR_96"],
  "p_shift": 0.0,
  "action": "NONE",
  "promoted": false,
  "leg_adjust_pp": 0,
  "max_stake_change_usd": 0
}
```

Audit object per slate (`audit_<date>.json`): `tickets[]` (tag, n_legs, stake, counts by class, ticket tags), `players[]` (player, side, tickets, ticket_share, dollars, dollar_share, worst class, cap, tags), and `summary` (count of every tag, slots by class, tickets over each cap). Post-mortem rows add `result`, `actual_assists`, and the CLA-230 split (`volume`, `conversion`, `share`, `tos_real`) joined by player and event.

Consumers: the pre-bet audit prints the audit object; the post-mortem joins by ticker and side; neither builder reads any field.

---

## 8. Pre-bet audit and post-mortem

**Pre-bet, per ticket.**

1. Protected Picks on; every YES assists leg in a `*PROT` series (`PA_NOT_PROT` count = 0).
2. Assists NO legs: count and list (`PA_NO_CEILING`). Standing order says zero.
3. Class mix: CORE / THIN / BARE / UNVERIFIED counts; weak-class legs ≤ 1.
4. Conflict legs: each `PA_PRICE_CUSHION_CONFLICT` leg with its m20, ask and the band frequency from §3.2.
5. Nested rungs, bands, legs per player, passers per team.
6. State: share of legs with `PA_STALE_STATE`; any UNVERIFIED leg is read as "class unknown", not as "safe".
7. Product of asks over the assists block beside the product of `class_rate_ref` where defined.

**Pre-bet, per day.** Each player's share of tickets and dollars against his cap; the three most-shared assists legs by name.

**Post-mortem, per missed assists floor.**

1. Price at placement (was it under 0.90, 0.90–0.96, or 0.96+).
2. Class and tags at placement.
3. Minutes against min20; final margin; total against the close.
4. CLA-230 split: volume (he lost minutes), conversion (teammates missed), share (he was on the floor and did not assist the makes).
5. Tickets and dollars that held the leg, and whether the day cap would have bound.

Tallies to keep by date: hit rate by class within 0.90+; weak-class minus other-class gap against the mid; NO-ceiling gap; share of dead tickets whose only miss was an assists leg.

---

## 9. Promotion criteria [P]

Standing requirements apply to everything: Blaine sees it and says yes; paper test on single contracts first; every tested version counted in the multiple-testing ledger; one untouched holdout; forward t-stat ≥ 3.0; no results from Dec 27 onward opened for research before the test is scored.

**PA-I4, the conflict tag.**

- *Sample.* YES assists floors with a tight quote and ask ≥ 0.90 on slate dates from Dec 27, tagged before tip, with fresh state (so the summaries archive has to be backfilled first).
- *Size.* If the true gap is the measured −7.1 points, t 3.0 needs about 260 weak-class legs and 390 others: roughly 40 slate dates at the Dec 3–25 rate of 6.7 weak legs a date. A true gap of half that size needs about 1,050 weak legs, which is more than the rest of the season.
- *Pass, all of:* weak minus other in hit − mid at −5.0 points or beyond; t at −3.0 or beyond clustered by date and by player; negative in both halves of the new dates; BARE and UNVERIFIED each negative on their own; a walk-forward haircut lowers Brier against the mid by 0.0010 or more with paired t ≥ 3.0.
- *Action if passed:* a weak-class floor needs an ask of 0.96+ or is skipped and replaced by a different player. Never a tighter rung, never without `*PROT`, never with Protected Picks off. Stake change $0 until a separate sizing review.
- *Stop rule.* After 40 new dates, if the contrast is inside −3 points or |t| is under 1.5, stop writing the tag and keep the class label for the audit only.

**Class table (PA-I2, PA-I3).** Recomputed monthly on new player-games. CORE keeps its name while its new-sample hit rate stays at 95% or higher on 250+ player-games; THIN while it stays between 85% and 95%. The cuts are not re-tuned on the fly: a change is a new version in the ledger.

**PA-M2, the 4+ rung on a 7.5+ passer.** Needs 300+ tight quotes at 0.90+ and a gap of +2 points or more at t ≥ 3.0 before it is described as underpriced. Today it is 66 legs at z 1.4.

**Caps (PA-E1 to PA-E5) and one-leg rules (PA-V5).** Risk controls. They need Blaine's decision on the percentages, not a t-statistic. A fair forward check is descriptive: share of days on which the most-shared assists leg missed, and dollars lost with and without the cap.

**Twins.** `PA_HOT_CONV`, `PA_COLD_CONV` and `PA_TGT_LOST` keep the criteria and stop rules set in CLA-140 and CLA-230. Nothing here changes them.

---

## 10. Verified, not verified, limitations

**Verified in this run [M].** Every table in §3; the Dec 26 class tags and ticket post-mortem; the Dec 27 class tags and exposure counts (leg lists and pre-game features only).

**Not verified.**

- No Python ran. §6.2 and the files in the scripts folder are specifications checked against jq output by reading, not by execution.
- True potential assists and passes made were not available; "assist-to-pass" is the box-score twin.
- Closing totals and spreads are ESPN pick-centre values, not audited against a book.
- The Dec 27 class tags rest on stale state for 33 of 42 players and on a name join between the ticket files and the shadow feed.
- The 96c `*PROT` floor is cited from earlier class studies and was not re-measured.

**Limitations.**

- One season, 35 panel dates, 17 quote dates, 5 placed-leg dates. Players recur heavily: the CORE 4+ class is 13 to 16 players.
- The class cuts were chosen with the whole panel in view (§2). The fit and test columns show stability, not a blind out-of-sample selection.
- The quote panel uses standard-series asks. Placed floors are `*PROT`, whose ask runs about 1.8c above the standard ask at the same mid [C: CLA-303], so the gaps in §3.3 are slightly generous to a protected buyer.
- Real-leg class rates used in §4.6 and Example 1 are in-sample.
- The panel conditions on the player having a box line. A player who sits is not a miss there; on a `*PROT` leg that case settles by the protection clause, on a standard leg it does not.
- Dabble lines are near the median, so the cushion classes do not apply to them; no Dabble class test exists.
- Dec 26 is one date. The post-mortem counts tickets that held a missed assists leg, not tickets that lost only because of one.

**Defects found by the packaging pass and their effect.**

- *Quote-width test.* The §3 passes tested the raw difference ask − bid < 0.05, which lets through 25 quotes that are exactly 5 cents wide. With the width rounded first: YES at 0.90+ is unchanged (285 legs, 261 hits); YES at 0.85+ loses 1 leg; NO at 0.90+ goes from 590 legs to 579 (10 of the 11 dropped legs hit). No conclusion moves. The audit stage rounds.
- *Check order.* The first tagger tested for missing features before the side, so a NO leg without features read UNVERIFIED. No Dec 27 row is affected; two Dec 26 NO legs are (both hit) and no table here uses them. §6.1 and the saved stage test the side first.
- *Dec 26 dollars.* A first pass counted the three in-game tickets at $0 because they store their cost in another field. §3.7 and Example 2 carry the corrected figures.
- *Placed-leg table counts tickers.* The "CORE under 0.90, 0 of 2" cell is one player-game in two series.
- *In-sample class rates* are applied in this report only to tickets with a 0.90 floor.

**Two audit observations, reported without judgement.** Three YES assists legs on Dec 26 tickets were in the standard series, not `*PROT`. Eight assists NO-ceiling slots sit on three Dec 27 tickets. Both are for Blaine to weigh against the standing orders and whatever he asked for on those waves.

---

## 11. Files and reproduction

Folder: `research/claude_architect/reports/CLA-325_scripts/`.

| File | Content |
|---|---|
| `d27_ast_legs.jsonl` | 202 assists leg slots from the 28 Dec 27 ticket files, pre-bet fields only |
| `d27_tagged.jsonl` | The same slots with class, m20, min20, n20 and staleness from the CLA-230 shadow feed |
| `d26_ast_legs.jsonl`, `d26_tagged.jsonl` | 52 placed Dec 26 assists legs with grades; the same with class from the as-of state |
| `README.md` | Sources, class definition, file list, defects found, limits of the port |
| `analysis_programs.md` | The jq programs behind the main tables of §3 |
| `stage_a_class_tag.jq`, `stage_a_class_tag_d26.jq`, `stage_a_class_tag_fixed.jq` | Class tagger as first run (Dec 27 and Dec 26 forms) and with the side checked first; the fixed form reproduces `d27_tagged.jsonl` byte for byte |
| `stage_b1_leg_rows.jq`, `stage_b_ticket_audit.jq` | Shadow leg rows and the ticket/day audit |
| `d27_tickets.jsonl` | Tag, stake and leg count for the 28 Dec 27 tickets |
| `shadow_rules_2026-12-27.jsonl`, `audit_2026-12-27.json` | 202 shadow rows and the audit object for Dec 27 in the §7 schema |
| `pa_cushion_rules.py`, `test_pa_cushion_rules.py` (25 tests), `tests/` | Python port and fixtures (10 feature rows, 17 legs, 4 tickets, expected outputs from the jq stages). **Not executed** |

Inputs reused from earlier briefs: `CLA-140_scripts/` (`feat140.jsonl`, `legs140.jsonl`, `prot140.jsonl`), `CLA-230_scripts/` (`state230_20261227.jsonl`, `shadow_nba03_20261227.jsonl`), `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-078_scripts/nba_2027_ou.jsonl`, `CLA-236_scripts/fwd26_legs.jsonl`, `CLA-088_scripts/legs_u.jsonl`.

`analysis_programs.md` holds six programs verbatim (band by rung, panel floor table, class by price, the weak-class contrast with the walk-forward haircut, the panel class table, and the corrected Dec 26 post-mortem). The bodies of the other passes (first gate contrasts, dependence, game state, right tail, twins inside classes, pooled placed legs, Dabble) were run inline and not kept; their inputs are the files listed above and their outputs are the tables in §3.

To rebuild: run stage A on a slate's assists legs and that morning's `cla230.nba03.v1` feed, then stage B on its output and the day's ticket list. Each program is a single line and is pasted inline, because this runner does not execute saved jq files.

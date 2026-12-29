# CLA-318 — Leg-selection rules: First-read target share

Claude Architect, Worker 4. Written 2026-12-27 (PT). Research and specification only: no production code, database, order, RFQ, daemon or commit was touched, and no result for a game on or after December 27 was opened. Catalog item NFL-07 (`research/discovery/niche_micro_stats_catalog.md:45`). This is the third brief on the stat, after CLA-133 (walk-forward validation) and CLA-223 (shadow prototype).

**Decision.** First-read target share earns no probability shift and no hard veto at the 80%, 85% or 90% floors. The charted stat (FTN `read_thrown`) is still not readable, so what was tested is its box-score stand-in: a receiver's target share and his place in his team's target tree. Share level, share stability, share trend and tree concentration do not separate good floors from bad ones. One flag is worth carrying in shadow: a wide receiver who is third or lower in his team's tree under-hits his rated floor by 2.5 to 3.2 points, with the same sign at all three floors, but it is short of the promotion bar and flat in 2026. The rules that follow are mostly about counting: how many receivers from one tree a ticket may hold, how much of a ladder one receiver or one tree may sit on, and what to do when a cap binds. All of them are proposals for Blaine. Nothing here is live.

**How the numbers were produced.** This runner refuses Python and DuckDB. Every number marked [M] was printed by a single-line `jq` program listed in `CLA-318_scripts/README.md`. The Python in §6.2 is a specification and was not executed.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed, not tested.

---

## 1. Summary

1. **Share fields are null as selectors [M].** On 5,211 / 4,532 / 2,466 receiver floors rated 80%+ / 85%+ / 90%+ (2022–2026), no share band, minimum-share, volatility, trend or concentration cell moves the hit rate away from the model by more than 2.5 points, and none reaches |z| 2. A "role lock" composite (8-game share 0.19+, never under 0.10 in a game, full window) runs +0.4, +0.3 and −0.1 points against the model. This agrees with CLA-133 and CLA-223.
2. **Place in the tree, known days ahead, is weak [M].** Ranked on the team's previous 8 games, the lead target runs +1.2, +0.7 and +0.2 points over the model at the three floors (z 1.5, 1.0, 0.3). A walk-forward fit of the three-level rank gains nothing (t 0.8, −0.1, −0.2).
3. **The third-option wide receiver is the one consistent cell [M].** A wide receiver ranked third or lower hits 81.4% against a rated 83.9%, 85.3% against 88.1%, and 89.3% against 92.4% (1,047 / 715 / 233 legs; z −2.3, −2.1, −1.6). The fitted coefficient is negative in 12 of 12 walk-forward folds, and legs it pushes under the floor hit 81.1%, 84.1% and 87.7%, under the floor each time. The Brier gain is not significant (t 0.9, 0.6, 0.3), and in 2026 the sign is positive at the 80% and 85% floors.
4. **A trap worth recording [M].** A rank built from who actually played that day looks three times stronger (lead target +2.4 points, z 3.7; lead tight end +6.9, z 4.9). It needs the inactive list, part of it is the research model under-rating tight ends, and it does not survive the strict version. It is not used for any rule.
5. **Returns and vacancies [M].** A receiver back from a missed game runs −5.5, −4.0 and −1.5 points (138 / 115 / 45 legs; z −1.6 at best). A teammate's return and a teammate's absence do nothing reliable. The first is kept as an audit status, not a veto.
6. **Shares are zero-sum, floors are not [M].** The lead and second targets' realised shares move against each other (correlation −0.13), yet their floors are independent (+0.004 ± 0.015 at 80%+, +0.018 ± 0.019 at 85%+). A floor and a teammate's breakout leg are independent too, and so are two breakouts on one team. A tree offers no diversification and carries no penalty.
7. **A player's own yards floor and receptions floor are almost one leg [M].** Correlation +0.61; both hit 87.4% at the 85% floor against a product of 80.3%. That is a fact about dependence, not a reason to stack: placed same-player stacks have under-hit their asks by 3.8 points [C: CLA-282].
8. **Real tickets were concentrated by receiver and by tree [M].** On Dec 21 three Kansas City receivers sat on 5 of 20 tickets each. On the 20 tickets placed for Dec 27 (outcomes unopened), one Jacksonville receiver sits on 15, another on 14, and that one tree is on 18 tickets carrying $49.01 of $53.91. Eighteen of the 92 receiving legs are third-or-lower wide receivers.
9. **Rules proposed (§4):** no share veto; a tie-break order by tree rank; a shadow "last resort" tag for third-option wide receivers; at most two receivers per tree per ticket; at most half of a ladder and half of a slate day on one receiver or one tree; one leg per player, stat and side; switch players, never tighten a rung, when a cap binds. Protected Picks and `*PROT` on every YES player prop are unchanged. Dabble slips stay at exactly 16 legs.
10. **Promotion (§9).** Nothing clears the bar. The third-option flag needs about 1,060 flagged legs on real quotes for a 3-point gap at t 3.0, which is more than a season. The caps are risk controls and need Blaine's decision, not a t-statistic.

---

## 2. Data, panels and timing guards

| Source | Use | Coverage |
|---|---|---|
| `CLA-133_scripts/fr.jsonl` | WR/TE player-games with the CLA-081 walk-forward rung probabilities (`p2`, each test season fitted on earlier seasons), outcomes and as-of share twins | 18,732 rows, 2022–2026 |
| `CLA-066_scripts/pg.jsonl` | nflverse weekly rows: targets by player and team game, used for tree rank, returns and vacancies | 2020–2026 |
| `CLA-133_scripts/tc.jsonl` | Team target concentration over the last 8 team games | 3,558 team-games |
| `CLA-312_scripts/ctx.json` | Listed starter's passing yards per team-game (descriptive split only) | 2022–2026 |
| `CLA-133_scripts/real_legs.jsonl`, `CLA-312_scripts/led_nfl.jsonl`, `CLA-217_scripts/shadow_rows_placed_nfl.jsonl` | Placed Kalshi NFL legs and tickets | Dec 6–25 |
| `CLA-223_scripts/shadow_nfl07_upcoming.jsonl`, `CLA-313_scripts/shadow_legs_2026-12-27.jsonl` | Pre-game twins and the leg lists of the 20 tickets placed for Dec 27. No outcome field exists in either file | Dec 27 |

Charted first reads are still not on disk: the FTN files sit outside the repository and earlier briefs found reads blocked [C: CLA-133 §2, CLA-223 §1]. I did not retry.

**Leg panel [M].** One row per WR/TE player-game with a share window (9,363 player-games). The floor leg at threshold T is the tightest receiving-yards rung (15, 25, 40, 50) with model probability ≥ T; if none, the tightest receptions rung (2, 3, 4, 5). This is the leg a builder looking for multiplier would take. Legs: 5,211 at 80%+, 4,532 at 85%+, 2,466 at 90%+. They hit 85.2%, 89.1% and 92.7% against mean probabilities of 84.7%, 88.7% and 92.7% (Brier 0.1249, 0.0965, 0.0678). CLA-312 counted slightly more legs (5,441 / 4,733 / 2,582) because it did not require a share window.

**Terms.**

- *Target tree*: the wide receivers and tight ends of one team in one game.
- *8-game share* (`ts`): the player's targets ÷ his team's targets over his last 8 games before the one scored, current or previous season, 4 games minimum [C: CLA-133 §3.2].
- *Tree rank, strict* (`rk8`): position when the team's WR/TE are ordered by targets over the team's previous 8 games. It needs nothing from game day. This is the rank every rule uses.
- *Tree rank, same-day* (`rk`): position by 8-game share among teammates who had a stat line in the game scored. It needs the inactive list (about 90 minutes before kickoff). Reported as an upper bound only.
- *Self-return*: the player has 3+ games this season, missed his team's previous game and plays today.
- *Fresh vacancy*: a teammate with 3+ games who played the previous game and is out today. *Standing vacancy*: out for both.
- *Breakout candidate*: YES 75+ yards rated 0.30+, YES 100+ yards rated 0.15+, or YES 6+ receptions rated 0.30+ [C: CLA-133 cells].

**Timing guards.** Twins, strict rank, concentration, and every fitted coefficient use games or seasons before the one scored. Folds are chronological by season. The receiver model's two not-strictly-prior inputs are who dressed and game-time wind [C: CLA-081 README]. Self-return, vacancy and same-day rank use who has a stat line today, which is knowable only at the inactive list; a rostered player with no target and no carry has no row, so those three flags are slightly conditioned on the game. The table split by the starter's realised yards (§3.3) is descriptive and feeds no rule.

**Measures.** Gap = hit rate − mean model probability, in points, with standard errors clustered on season-week. Dependence between two legs = the mean product of standardised residuals (y − p)/√(p(1 − p)); zero means they miss together no more often than chance.

**What the baseline is.** The comparison is against a research model, not against Kalshi prices. No pre-game ask history exists for these legs. Earlier briefs found the Kalshi mid to be the calibrated leg probability and better than model output at 90c+ [C: CLA-261, CLA-274]. A gap against the model therefore shows where the model is wrong; it does not show that a Kalshi price is wrong.

**Scope.** NFL only. The stat does not exist for NBA, NHL, NCAAB or MLB and has no charted source for NCAAF. No other sport appears.

---

## 3. Results

### 3.1 Share level, stability, trend and concentration [M]

Each cell: legs, hit rate / mean probability, gap in points (SE).

| Cell | 80%+ | 85%+ | 90%+ |
|---|---|---|---|
| All | 5,211 · 85.2 / 84.7 · +0.5 (0.5) | 4,532 · 89.1 / 88.7 · +0.4 (0.5) | 2,466 · 92.7 / 92.7 · 0.0 (0.5) |
| Share 0.13–0.19 | 1,452 · 83.0 / 83.7 · −0.7 (1.0) | 999 · 86.7 / 87.3 · −0.6 (1.1) | 111 · 89.2 / 91.7 · −2.5 (2.7) |
| Share 0.19–0.26 | 2,408 · 85.8 / 84.8 · +1.0 (0.8) | 2,243 · 89.4 / 88.8 · +0.6 (0.7) | 1,225 · 93.1 / 92.4 · +0.6 (0.8) |
| Share 0.26+ | 1,262 · 86.8 / 85.7 · +1.1 (1.0) | 1,255 · 90.4 / 89.8 · +0.6 (0.8) | 1,130 · 92.7 / 93.0 · −0.4 (0.8) |
| Role lock (share 0.19+, game minimum 0.10+, 8 games) | 2,562 · 85.6 / 85.2 · +0.4 (0.8) | 2,479 · 89.7 / 89.4 · +0.3 (0.6) | 1,849 · 92.6 / 92.7 · −0.1 (0.6) |
| Not role-locked | 2,649 · 84.9 / 84.2 · +0.7 (0.7) | 2,053 · 88.4 / 87.9 · +0.4 (0.8) | 617 · 92.9 / 92.5 · +0.4 (1.0) |
| Game minimum under 0.05 | 723 · 84.2 / 84.0 · +0.3 (1.4) | 509 · 88.0 / 87.8 · +0.2 (1.4) | 134 · 93.3 / 92.7 · +0.6 (2.3) |
| Share rising (last 3 games +0.04 or more) | 859 · 83.8 / 84.9 · −1.0 (1.2) | 755 · 87.7 / 89.0 · −1.3 (1.1) | 466 · 91.2 / 92.7 · −1.5 (1.3) |
| Share falling (−0.04 or more) | 692 · 85.0 / 84.5 · +0.4 (1.4) | 595 · 89.7 / 88.6 · +1.1 (1.2) | 302 · 92.7 / 92.6 · +0.1 (1.6) |
| Volatile (game-share SD 0.08+) | 1,885 · 85.4 / 84.9 · +0.5 (0.9) | 1,685 · 89.2 / 89.0 · +0.2 (0.8) | 1,018 · 92.2 / 92.7 · −0.5 (0.8) |
| Steady (SD under 0.05) | 668 · 84.9 / 84.4 · +0.5 (1.2) | 545 · 88.3 / 88.5 · −0.2 (1.4) | 255 · 93.7 / 92.6 · +1.1 (1.5) |
| Concentrated tree (target HHI 0.153+) | 2,074 · 85.0 / 84.8 · +0.2 (0.8) | 1,866 · 89.6 / 89.0 · +0.6 (0.7) | 1,216 · 92.8 / 92.7 · +0.1 (0.8) |
| Flat tree (HHI under 0.130) | 1,519 · 85.2 / 84.3 · +0.8 (0.9) | 1,228 · 89.0 / 88.4 · +0.6 (0.8) | 493 · 91.5 / 92.4 · −0.9 (1.2) |

- No cell reaches |z| 2. The largest is the rising-share cell (z −0.9, −1.2, −1.2): three negative signs, consistent with a hot three-game stretch reverting, and not established.
- Legs with share under 0.13 are too few to read (89, 35, 0).
- The model already carries share level. That is why a share gate adds nothing, and why a band lookup cannot pick 96%+ floors [C: CLA-223 §5.3].

### 3.2 Place in the target tree [M]

**Strict rank (the team's previous 8 games; usable days ahead).**

| Cell | 80%+ | 85%+ | 90%+ |
|---|---|---|---|
| Rank 1 | 2,190 · 86.4 / 85.2 · +1.2 (0.8) | 2,102 · 90.1 / 89.4 · +0.7 (0.6) | 1,551 · 93.0 / 92.8 · +0.2 (0.7) |
| Rank 2 | 1,556 · 85.5 / 84.5 · +1.0 (0.9) | 1,364 · 89.4 / 88.4 · +1.0 (0.9) | 620 · 93.1 / 92.4 · +0.7 (1.0) |
| Rank 3 or lower | 1,465 · 83.1 / 84.0 · −0.9 (0.9) | 1,066 · 86.8 / 87.9 · −1.1 (1.1) | 295 · 90.2 / 92.3 · −2.1 (1.7) |
| — wide receiver, rank 3 or lower | 1,047 · 81.4 / 83.9 · −2.5 (1.1), z −2.3 | 715 · 85.3 / 88.1 · −2.8 (1.3), z −2.1 | 233 · 89.3 / 92.4 · −3.2 (2.0), z −1.6 |
| — tight end, rank 3 or lower | 418 · 87.3 / 84.1 · +3.2 (1.6) | 351 · 89.7 / 87.4 · +2.3 (1.7) | 62 · 93.5 / 91.5 · +2.0 (3.3) |
| Lead target is a tight end | 317 · 88.3 / 85.2 · +3.1 (1.6) | 310 · 91.3 / 88.9 · +2.3 (1.5) | 197 · 95.4 / 92.5 · +3.0 (1.4) |
| Lead target is a wide receiver | 1,873 · 86.1 / 85.2 · +0.8 (0.9) | 1,792 · 89.8 / 89.5 · +0.4 (0.7) | 1,354 · 92.7 / 92.9 · −0.2 (0.7) |

Third-or-lower wide receivers by season (hit / mean probability, legs):

| Floor | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| 80%+ | 78.6 / 82.8 (252) | 80.5 / 84.3 (169) | 82.4 / 84.7 (222) | 80.7 / 84.0 (238) | 86.1 / 84.2 (166) |
| 85%+ | 86.8 / 88.6 (159) | 81.3 / 87.7 (134) | 85.0 / 87.9 (160) | 84.9 / 87.9 (146) | 88.8 / 88.2 (116) |
| 90%+ | 89.4 / 91.9 (66) | 85.3 / 92.2 (34) | 88.2 / 93.1 (51) | 96.1 / 92.8 (51) | 83.9 / 92.3 (31) |

Twelve of fifteen season cells are negative. The current season is positive at the 80% and 85% floors.

A second strictly as-of reading of "first read" points the same way and is no stronger: receivers who led their team in targets in at least half of their window games run +1.8, +1.0 and +0.4 points over the model (2,414 / 2,320 / 1,724 legs; z 2.6, 1.8, 0.6).

**Walk-forward fit (test seasons 2023–2026; each fold fitted on earlier seasons; one coefficient on the log-odds of the model probability).**

| Code | Floor | Test legs | Brier gain ×10⁻⁴ (SE) | t | Fold coefficients | Flagged legs: hit / raw p / adjusted p |
|---|---|---:|---:|---:|---|---|
| Rank 1 / 2 / 3+ as +1 / 0 / −1 | 80%+ | 4,121 | 0.7 (0.9) | 0.8 | +0.03, +0.09, +0.09, +0.08 | — |
| | 85%+ | 3,621 | −0.1 (0.9) | −0.1 | 0.00, +0.12, +0.12, +0.09 | — |
| | 90%+ | 1,953 | −0.2 (1.0) | −0.2 | +0.09, +0.21, +0.19, +0.07 | — |
| Third-or-lower wide receiver | 80%+ | 4,121 | 1.9 (2.1) | 0.9 | −0.23, −0.37, −0.36, −0.36 | 795 · 82.3 / 84.3 / 80.7 |
| | 85%+ | 3,621 | 1.3 (2.0) | 0.6 | −0.19, −0.47, −0.46, −0.42 | 556 · 84.9 / 87.9 / 84.7 |
| | 90%+ | 1,953 | 0.5 (1.8) | 0.3 | −0.45, −0.67, −0.69, −0.37 | 167 · 89.2 / 92.7 / 89.4 |
| Tight end | 80%+ | 4,121 | 0.0 (1.8) | 0.0 | +0.31, +0.42, +0.31, +0.34 | 993 · 87.3 / 84.7 / 88.1 |
| | 85%+ | 3,621 | −0.5 (1.0) | −0.5 | +0.28, +0.31, +0.17, +0.21 | 908 · 88.9 / 88.0 / 90.2 |
| | 90%+ | 1,953 | −1.6 (0.8) | −1.9 | −0.48, +0.10, +0.10, +0.22 | 354 · 94.1 / 92.0 / 92.3 |

- The third-option flag is the only code whose adjusted probabilities track the outcomes in every row: 80.7 against 82.3, 84.7 against 84.9, 89.4 against 89.2. Legs it moves under the floor hit 81.1% (450 legs), 84.1% (396) and 87.7% (114). The legs it keeps hit 86.6%, 89.8% and 93.0%, which is 0.6, 0.6 and 0.3 points above the unfiltered test sets.
- The gain in Brier score is under one standard error at every floor. The flag covers 20%, 16% and 9% of legs and moves each by about 3 points, which is too little to register on the whole set.
- The tight-end excess is a property of this research model at the 80% floor. It does not improve scores out of sample and says nothing about Kalshi prices. No rule follows from it.

**Same-day rank (needs the inactive list; upper bound only).**

| Cell | 80%+ | 85%+ | 90%+ |
|---|---|---|---|
| Rank 1 | 2,452 · 87.6 / 85.2 · +2.4 (0.6), z 3.7 | 2,343 · 90.8 / 89.4 · +1.4 (0.5), z 2.7 | 1,739 · 92.8 / 92.8 · −0.1 (0.6) |
| Rank 2 | 1,788 · 83.9 / 84.4 · −0.6 (0.9) | 1,535 · 88.1 / 88.3 · −0.2 (0.9) | 638 · 93.1 / 92.3 · +0.8 (0.9) |
| Rank 3 or lower | 971 · 81.6 / 83.7 · −2.1 (1.1) | 654 · 85.2 / 87.3 · −2.1 (1.3) | 89 · 88.8 / 91.9 · −3.2 (3.2) |
| Lead tight end | 319 · 92.2 / 85.3 · +6.9 (1.4), z 4.9 | 313 · 93.6 / 89.2 · +4.4 (1.3), z 3.4 | 225 · 94.7 / 92.4 · +2.2 (1.5) |
| Wide receiver, rank 3 or lower | 613 · 79.0 / 83.4 · −4.4 (1.5), z −3.0 | 353 · 83.6 / 87.4 · −3.8 (2.0) | 52 · 84.6 / 92.3 · −7.7 (4.6) |
| Top available today but not top over the last 8 team games | 548 · 88.0 / 84.9 · +3.1 (1.4), z 2.2 | 497 · 90.9 / 89.0 · +2.0 (1.3) | 296 · 91.6 / 92.5 · −1.0 (1.6) |

- The two ranks agree on the lead target in 74.4% of cases. The extra strength of the same-day version comes from the last row: receivers who move to the top of the tree because someone above them is out.
- Walk-forward, the same-day code gains 3.5 ×10⁻⁴ at the 80% floor (t 1.9), 1.0 at 85% (t 0.6) and nothing at 90% (t −0.4), with stable coefficients of 0.15 to 0.22 per rank step at the lower two floors. Share alone gains nothing (t 0.4, −0.5, −1.9), and the rank gain is unchanged after share is in (t 1.9, 0.7, 1.3). So the information is place in the tree, not share level.
- By season the same-day lead target is positive in 5 of 5 seasons at 80%+ and 85%+ and mixed at 90%+ (+0.3, +1.5, +0.7, −1.9, −1.4).
- This version is not used for rules. It cannot be known when early tickets are built, a small part of it is conditioned on the game itself, and its largest cell is the tight-end artefact above.

### 3.3 The starter's volume, by place in the tree [M, descriptive]

Floors at 85%+ by same-day rank and the listed starter's realised passing yards. Not knowable before kickoff.

| Place in tree | Under 150 yards | 150–249 | 250+ | Rated |
|---|---|---|---|---|
| Lead tight end | 77.6% (49) | 94.3% (141) | 99.1% (115) | 89% |
| Lead wide receiver | 78.8% (297) | 88.9% (911) | 96.4% (783) | 89% |
| Second target | 76.9% (212) | 86.7% (641) | 93.7% (651) | 88% |
| Tight end, third or lower | 78.4% (37) | 86.3% (139) | 90.3% (124) | 87% |
| Wide receiver, third or lower | 69.7% (33) | 78.9% (133) | 89.1% (184) | 87% |

- Being the first read does not insure a floor against a low-volume day: the lead wide receiver's floor falls to 78.8% when the starter throws for under 150 yards. A protected star floor is exposed to his quarterback's volume like every other receiver's [C: CLA-312 §3.2].
- The third-option wide receiver is short in every column, including an ordinary 150–249 yard day (78.9% against a rated 87%). His problem is not only bad days.

### 3.4 Returns and vacancies [M]

| Cell | 80%+ | 85%+ | 90%+ |
|---|---|---|---|
| Self-return | 138 · 79.0 / 84.5 · −5.5 (3.5) | 115 · 84.3 / 88.3 · −4.0 (3.6) | 45 · 91.1 / 92.6 · −1.5 (5.3) |
| Teammate returns, his share 0.15+ | 317 · 85.2 / 85.0 · +0.1 (2.2) | 272 · 87.1 / 88.5 · −1.4 (2.0) | 140 · 92.9 / 92.9 · 0.0 (2.0) |
| Teammate returns, his share 0.10+ | 686 · 84.5 / 84.8 · −0.3 (1.2) | 597 · 87.1 / 88.6 · −1.5 (1.2) | 315 · 89.5 / 92.8 · −3.3 (1.7) |
| Fresh vacancy, share 0.15+ | 482 · 85.5 / 84.7 · +0.7 (1.5) | 409 · 89.5 / 88.7 · +0.8 (1.5) | 229 · 92.6 / 92.6 · −0.1 (1.7) |
| Fresh vacancy, share 0.10+ | 988 · 86.1 / 84.8 · +1.3 (1.0) | 854 · 90.2 / 88.7 · +1.5 (1.0) | 459 · 94.1 / 92.6 · +1.5 (1.1) |
| Standing vacancy, share 0.15+ | 908 · 85.4 / 84.7 · +0.6 (1.0) | 808 · 89.1 / 88.6 · +0.5 (0.9) | 428 · 92.8 / 92.6 · +0.1 (1.0) |
| No return, no vacancy | 2,728 · 85.1 / 84.6 · +0.4 (0.7) | 2,408 · 89.5 / 88.8 · +0.7 (0.7) | 1,344 · 93.2 / 92.7 · +0.5 (0.7) |

- Self-return is negative at all three floors and in both halves of the sample at 80%+ (−5.9 on 83 legs in 2022–2024, −4.8 on 55 legs in 2025–2026). The largest z is −1.6. It covers 2.6% of legs.
- A returning teammate is not a reason to drop a floor. The 0.10+ cell at 90% (z −2.0) is not supported by the stricter 0.15+ cell (0.0) or by the lower floors.
- A fresh vacancy is slightly positive (z 1.3 to 1.6), in line with the "top available today" row in §3.2. The receiver model already uses who dressed.
- Frequency: a returning receiver with a 0.15+ share appears in 309 of 3,014 team-games (10%); a fresh vacancy of that size in 442 (15%).

### 3.5 Dependence inside a target tree [M]

| Pair, same team and game | 80%+ | 85%+ | 90%+ |
|---|---|---|---|
| Any two receiver floors | 3,682 pairs · +0.004 (0.015) | 2,691 · +0.018 (0.019) | 731 · +0.035 (0.045) |
| — double misses, observed / expected | 97 / 87.6 | 41 / 34.5 | 5 / 4.0 |
| Lead × second | 1,742 · −0.002 (0.022) | 1,463 · +0.024 (0.026) | 586 · +0.074 (0.055) |
| Lead × third or lower | 947 · +0.018 (0.034) | 626 · +0.031 (0.048) | 84 pairs, no double miss |
| Two non-lead receivers | 993 · −0.001 (0.038) | 602 · −0.011 (0.044) | 61 pairs, no double miss |
| Concentrated tree (HHI 0.153+) | 1,625 · +0.011 (0.022) | 1,261 · +0.030 (0.028) | 419 · +0.056 (0.066) |
| Flat tree (HHI under 0.130) | 1,002 · −0.042 (0.025) | 624 · +0.007 (0.045) | 121 · +0.036 (0.148) |
| Top two hold 55%+ of the WR/TE pool | 1,262 · +0.019 (0.024) | 996 · +0.051 (0.033) | 358 · +0.102 (0.078) |

| Pair | Pairs | Correlation (SE) | Joint, observed / expected |
|---|---:|---:|---|
| 80%+ floor × a teammate's 100+ yard breakout | 2,521 | +0.009 (0.018) | — |
| 80%+ floor × a teammate's 75+ yard breakout | 2,401 | −0.009 (0.021) | — |
| 90%+ floor × a teammate's 75+ yard breakout | 1,023 | +0.003 (0.028) | — |
| Two 75+ yard breakouts, same team | 351 | +0.002 (0.046) | both hit 53 / 56.7 |
| Two 100+ yard breakouts, same team | 406 | +0.036 (0.042) | both hit 19 / 19.5 |
| Realised share, lead × second (share minus 8-game share) | 2,578 team-games | −0.132 | — |

- Shares are zero-sum: when the lead target takes more of the targets than usual, the second takes less. The floors still do not move against each other, because the quarterback's volume lifts or sinks both. The two effects cancel to within ±0.03.
- Tree concentration does not change this. A "one-man offence" is no more and no less independent.
- Two breakouts on one team are not mutually exclusive and not linked. A breakout and a teammate's floor are independent.
- The measurements agree with CLA-312 §3.3 (+0.008 ± 0.015 for same-team floors) on a slightly different panel. Two sibling briefs written the same afternoon record teammate correlations of 0.01 and 0.03 and same-player correlations of 0.55 and 0.66 in their notes [C: CLA-313, CLA-314; notes only, reports not re-read], in line with this section and §3.6.

### 3.6 A player's own yards floor and receptions floor [M]

| Floor | Player-games | Correlation (SE) | Both hit | Product | Yards leg alone | Receptions leg alone |
|---|---:|---:|---:|---:|---:|---:|
| 80%+ | 4,122 | +0.616 (0.027) | 81.6% | 73.7% | 85.7% | 86.7% |
| 85%+ | 3,152 | +0.608 (0.037) | 87.4% | 80.3% | 90.3% | 90.5% |
| 90%+ | 1,714 | +0.691 (0.072) | 89.9% | 85.2% | 92.9% | 91.8% |

At the 85% floor a second leg on the same player costs 2.9 points of hit probability (90.3% to 87.4%); an independent leg of the same strength would cost 8.6 (to 81.7%). The pair is worth 1.107, 1.088 and 1.055 times its product at the three floors.

This is measured on model-rated legs. On placed tickets, legs inside a same-player stack hit 85.1% at an 88.9c ask, 3.8 points short, because the builder had stacked over-priced legs [C: CLA-282, in-sample]. The dependence is real; the price of each leg still decides whether the stack is any good.

### 3.7 Right-tail breakouts [M]

| Candidate | All | Same-day rank 1 | Rank 2 | Rank 3 or lower |
|---|---|---|---|---|
| YES 100+ yards, rated 0.15+ | 1,870 · 22.1 / 21.9 | 1,414 · 23.9 / 22.9 · +1.0 (1.1) | 414 · 17.6 / 19.1 · −1.5 (2.0) | 42 · 7.1 / 17.9 · −10.7 (4.0) |
| YES 75+ yards, rated 0.30+ | 1,780 · 41.3 / 40.1 | 1,369 · 43.0 / 41.3 · +1.7 (1.3) | 378 · 36.0 / 36.4 · −0.4 (2.4) | 33 · 33.3 / 34.7 |
| YES 6+ receptions, rated 0.30+ | 2,291 · 44.6 / 44.6 | 1,636 · 48.3 / 47.2 · +1.0 (1.1) | 570 · 36.0 / 38.4 · −2.4 (2.0) | 85 · 30.6 / 34.9 · −4.3 (5.6) |

- Three of four breakout candidates are the lead target, and only there are they calibrated. Lower in the tree they run short; the third-or-lower 100-yard cell is 3 hits in 42.
- High air-yards share (0.30+) and a rising share add nothing to a breakout (+0.8 ± 1.2 and +0.6 ± 2.1 at 100 yards), as CLA-133 §6.5 found.

### 3.8 Real placed legs and tickets, Dec 14–25 [M]

**Legs.** 97 of the 137 unique placed receiving legs match a panel row.

| Side | Same-day rank | Legs | Hit | Mean ask (legs with an ask) |
|---|---|---:|---:|---:|
| YES | 1 | 18 | 18 | 0.847 (11) |
| YES | 2 | 20 | 17 | 0.811 (14) |
| YES | 3 or lower | 8 | 3 | 0.794 (7) |
| NO | 1 / 2 / 3 or lower | 14 / 9 / 28 | 12 / 9 / 27 | 0.876 / 0.900 / 0.874 |

The direction matches §3.2 and proves nothing: six of the eight YES misses are two players in one game (Kansas City, Dec 21: Downs four legs, Rice two). The other two are Keenan Allen (rank 3, Dec 17) and Brenton Strange (tight end, rank 2, Dec 14).

**Tickets.**

| Slate | NFL tickets | With a receiving YES leg | Most receivers from one tree: 1 / 2 / 3 | Tickets with two legs on one receiver | Widest receivers (tickets) |
|---|---:|---:|---|---:|---|
| Dec 14 | 1 | 1 | 0 / 1 / 0 | 0 | three players, 1 each |
| Dec 17 | 9 | 1 | 0 / 1 / 0 | 0 | Kittle 1, Allen 1 |
| Dec 21 | 20 | 15 | 12 / 2 / 1 | 2 | Downs 5, Rice 5, Kelce 5, Walker 3 |
| Dec 25 | 16 | 12 | 5 / 5 / 2 | 5 | Mumpfield 8, Parkinson 7, Barner 6, Kupp 4, Smith-Njigba 4 |

- Dec 21: every ticket holding Downs, Rice or Walker took a miss from that player; none of the five holding Kelce did.
- Dec 25: one receiver sat on half of the day's NFL tickets. All 31 distinct receiving YES legs placed that day hit.
- A two-per-tree cap would have bound on 3 of 48 tickets (one ticket spans two slate dates, so the table's rows sum to 49).

### 3.9 Multiple-testing count [M]

This brief looked at 370 cells: 101 inclusion and veto cells (§3.1, §3.4 and the first rank cells), 142 same-day rank splits, 37 post-hoc season and period splits, 27 pair cells, 24 strict-rank cells, 18 breakout cells, 3 same-player pair cells, and 18 walk-forward gains. The 45 cells of §3.3 are descriptive and not counted. The Bonferroni bar for 370 two-sided tests at 5% is |z| ≥ 3.82.

| Result | z | Clears 3.82 |
|---|---:|---|
| Any share, stability, trend or concentration cell | at most 1.7 | No |
| Strict rank: third-or-lower wide receiver | −2.3, −2.1, −1.6 | No |
| Strict rank: lead tight end | 2.0, 1.5, 2.1 | No |
| Led the team in targets in half or more of the window games | 2.6, 1.8, 0.6 | No |
| Tight end, any rank | 2.7, 1.2, 1.2 | No |
| Same-day rank 1 at 80%+ | 3.7 | Just short |
| Same-day lead tight end at 80%+; same-day rank 1 on the 15-yard rung at 80%+ | 4.9, 4.3 | Yes, but same-day, and tied to the tight-end artefact |
| Self-return | −1.6, −1.1, −0.3 | No |
| Lead × second realised share; same-player yards × receptions | −6.4; 10 to 23 | Yes (both are arithmetic) |

These 370 cells belong in the multiple-testing ledger beside those from CLA-133 and CLA-223.

---

## 4. The rules

Status column: **Standing** = already Blaine's order, restated so the rule set is complete. **Proposed** = new, shadow-only until Blaine says yes. **Rejected** = tested and not adopted. Rule IDs carry the prefix FR so they do not collide with CLA-312's.

### 4.1 Inclusion thresholds

| ID | Rule | Status | Basis |
|---|---|---|---|
| S1 | Every Kalshi parlay has Protected Picks on. Every YES player prop is a `*PROT` market | Standing | Standing orders |
| S2 | A Dabble slip is exactly 16 legs | Standing | Standing orders |
| S3 | Six core sports only; no soccer, tennis, UFC; no NCAAB legs on live tickets | Standing | Standing orders |
| FR-I1 | A receiving leg enters on its probability gate alone: Blaine's requested floor against the leg probability the builder already uses. Every first-read and target-share field (`ts8`, band, minimum, SD, trend, lead frequency, tree HHI, and any charted first-read column) carries `p_shift = 0.0` at every floor | Proposed (confirms CLA-133 and CLA-223) | §3.1: no cell at \|z\| 2 |
| FR-I2 | No "role lock" gate. Share 0.19+, game minimum 0.10+ and a full window do not qualify a floor that the probability gate would reject, and their absence does not disqualify one it would accept | Rejected as a gate | §3.1: +0.4, +0.3, −0.1 |
| FR-I3 | `*PROT` YES floors keep whatever price floor the class evidence sets (earlier class studies put it at 96c). Tree rank does not relax or tighten it | Cited, not re-measured | [C: CLA-210, CLA-276, CLA-296] |
| FR-I4 | A "protected star floor" in the receiving family means a `*PROT` YES floor on a WR/TE with strict tree rank 1 or 2. This is a label for reports and caps. It changes no probability | Proposed (definition) | §3.2: ranks 1 and 2 are both at or slightly above the model |
| FR-I5 | Charted tier. If FTN `read_thrown` becomes readable, the rank input becomes first-read targets over the same 8 team games and every test in §3 is rerun. Until then `first_read_tier = "twin_only"`. The charted field would need to add 1 to 2 points of R² on next-game share to show in leg scores | Proposed | [C: CLA-133 §7] |

### 4.2 Vetoes and tie-breaks

| ID | Rule | Status | Basis and size |
|---|---|---|---|
| FR-V1 | No veto, haircut or rung change from share band, game minimum, volatility, trend, tree concentration, a returning teammate or a vacancy | Rejected as rules | §3.1, §3.4 |
| FR-T1 | **Tie-break order.** Between receiver floors at the same probability and price: strict rank 1 or 2 first, any tight end next, a wide receiver ranked third or lower last | Proposed, free | §3.2. Costs nothing if the rank is noise |
| FR-T2 | **Third-option wide receiver, last resort.** A YES floor on a wide receiver ranked third or lower is tagged `T2_WR3_LAST_RESORT`. Shadow now. If the forward test in §9 confirms it, the rule becomes: such a leg needs 3 points more than the ticket's floor to enter | Proposed, shadow | §3.2: −2.5, −2.8, −3.2 points; 12 of 12 fold coefficients negative; t under 1 on Brier; flat in 2026 |
| FR-T3 | **Self-return is a status, not a probability.** A receiver who missed his team's previous game is tagged `SELF_RETURN` and the leg's audit status is `UNVERIFIED` until his active status and role are confirmed | Proposed | §3.4: −5.5, −4.0, −1.5 (z −1.6 at best); 2.6% of legs |
| FR-V2 | **Band ban.** Never a YES floor and a NO ceiling on the same player and stat in one ticket or slip. The standing order against player NO ceiling traps still governs on its own | Carried from CLA-312 V2 | Joint = p_floor + p_ceiling − 1, below the product by (1 − p_floor)(1 − p_ceiling) |
| FR-V3 | **One leg per player, stat and side per ticket.** No nested rungs (tag `V5_NESTED_RUNG` in the shadow files) | Proposed | Keeps player and tree counts honest |
| FR-V4 | **Breakouts from the lead target only.** If a YES breakout leg (75+ or 100+ yards, 6+ receptions) is ever used as a multiplier booster, it comes from strict rank 1. None from rank 3 or lower | Proposed, preventive | §3.7: 3 of 42 at rank 3 or lower. Current standing construction uses tail totals as boosters, not player breakouts |
| FR-V5 | **Pre-game only.** These rules describe legs placed before kickoff. In-game legs are flagged and kept out of every pre-game table | Carried from CLA-312 V3 | [C: CLA-217] |

### 4.3 Exposure caps

| ID | Rule | Status | Basis |
|---|---|---|---|
| FR-E1 | **Tree size per ticket.** At most 2 receivers from one target tree on one ticket (tag `E1_TREE_CAP`). Together with CLA-312 E1 this means: a quarterback's own leg plus two receivers, or two receivers alone | Proposed | A third receiver from the same team adds no joint gain: stacks of three or more run 1.9 to 3.6 points under their product [C: CLA-312 §3.4]. Bound on 3 of 48 placed tickets and 2 of 20 on Dec 27 |
| FR-E2 | **One receiver's share of a ladder.** In one wave of 100x / 250x / 500x / 1000x tickets (or five rungs with 50x), one receiver may appear on at most half the rungs, rounded down, and on at most 50% of the wave's dollars. At $2.50 a rung over five rungs that is 2 tickets and $6.25 of $12.50 | Proposed | Observed: 5 of 5 rungs in two Dec 27 waves, 4 of 5 in the other two |
| FR-E3 | **One tree's share of a slate day.** Across all waves on one day, one target tree may sit on at most 50% of NFL-bearing tickets and 50% of their dollars | Proposed | Observed: 90% of tickets and 91% of dollars on Dec 27 |
| FR-E4 | **Third-option wide receivers per ticket.** At most 1 leg tagged `T2_WR3_LAST_RESORT` per ticket (tag `E4_WR3_CAP`) | Proposed, shadow | §3.2. Six Dec 27 tickets hold two or three |
| FR-E5 | **Same-player pair.** A yards floor plus a receptions floor on one player counts as one receiver for FR-E1 to FR-E3 and as two legs for price. At most one such pair per player per ticket | Proposed | §3.6 |
| FR-E6 | **Dabble.** At most 2 receivers per tree per slip and at most 1 third-option wide receiver. Across slips built for one day, one receiver on at most half of them. Exactly 16 legs | Proposed | Same reasoning. No graded Dabble NFL receiving leg exists to test it [C: CLA-217 §5.7] |

The caps do not raise any single ticket's hit probability. They cut the chance that one receiver's or one offence's bad day removes most of a ladder at once. The 50% figure is a risk preference and is Blaine's to set.

### 4.4 Independence requirements

| Pair on one ticket | Treat as | Use |
|---|---|---|
| Receiver floors from different games | Independent [C: CLA-312, +0.003 ± 0.003] | No cross-game haircut |
| Two receiver floors in one tree, any ranks | Independent (+0.004 ± 0.015; lead × second −0.002 ± 0.022) | Allowed up to FR-E1. Not a hedge: zero-sum shares do not make them offset |
| Receiver floor + teammate's breakout | Independent (+0.009 ± 0.018) | No restriction beyond FR-V4 |
| Two breakouts in one tree | Independent (+0.002 ± 0.046) | Not mutually exclusive; no bonus either |
| A player's yards floor + his receptions floor | Strongly tied (+0.61) | One unit of risk (FR-E5); price-check with FR-M1 |
| A player's floor + his own ceiling | Mutually exclusive misses | Not allowed (FR-V2) |
| Receiver floor + his quarterback's yardage floor | Positively tied [C: CLA-312, +0.102 ± 0.036] | One cluster; CLA-312 E1 |
| Receiver floor + NO-Over tail total, same game | Negatively tied [C: CLA-312, −0.048 ± 0.011] | Keep apart (CLA-312 V4) |

An "independent booster" for a ticket that holds receiver floors therefore means a tail-total or spread leg from a game with no passing floor on that ticket [C: CLA-312 §4.4]. Nothing in this brief changes that.

### 4.5 Replacement policy when a rule binds

1. Replace the leg with a **different player from a different tree**, same family, at an equal or higher leg probability, strict rank 1 or 2 preferred (FR-T1).
2. Never move to a tighter rung on the same player. If the safer rung is at its exposure cap, switch players.
3. Never replace a `*PROT` YES prop with an unprotected one.
4. A Dabble slip is refilled to exactly 16 legs before it is shown to Blaine.
5. If no replacement clears the probability floor, the ticket is built with one leg fewer (Kalshi) or the slip is not issued (Dabble). The floor is not lowered.

### 4.6 Combo multiplier efficiency

- **FR-M1 [P].** Log `quote_ratio` = quoted multiplier ÷ product-of-asks multiplier for every ticket holding a same-player pair. On model-rated legs the pair is worth 1.107, 1.088 and 1.055 times its product at the 80%, 85% and 90% floors, so it is price-efficient only when quoted at 0.90, 0.92 and 0.95 or better of the product multiplier. Log only: placed same-player stacks have under-hit their asks [C: CLA-282], and small tickets fill at the product of asks [C: CLA-311], so the open question is the price of each leg, not the dependence.
- **Rank costs a little multiplier.** On placed YES receiving legs the mean ask was 0.847 for rank 1, 0.811 for rank 2 and 0.794 for rank 3 or lower (32 legs with asks). Taking rank 1 in place of rank 3 gives up about 6% of that leg's multiplier (1/0.847 against 1/0.794).
- **What a swap is worth in hit rate.** At the 85% floor a six-leg ticket of rank-1 floors at the measured 90.1% hits 53.5%. With two of the six replaced by third-option wide receivers at the measured 85.3% it hits 48.0%. The swap rule is worth 5.5 points of ticket hit rate if the backtest gap is real, and nothing if it is noise.

### 4.7 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors | No share rule. A star is rank 1 or 2 in his tree; his floor is calibrated and is still exposed to his quarterback's volume. Keep `*PROT`, keep the price floor, cap the tree |
| Right-tail breakouts | Lead target only (FR-V4). No share or air-yards field lifts a breakout |
| Independent tail-total / spread boosters | Nothing new. Tree concentration is null on tail legs [C: CLA-133 §6.6]; CLA-312 V4 stands |
| Dabble 16-leg accuracy | FR-E6 and FR-T1. Sixteen legs at 90.1% hit 18.9%; with four third-option wide receivers at 85.3% the slip hits 15.2% |
| Combo multiplier efficiency | FR-M1 for same-player pairs; rank 1 costs about 6% of a leg's multiplier |
| Pre-bet and post-mortem audit | Tree rank, tree size, receiver share of the ladder, tree share of the day, third-option count, nested rungs and self-return are all countable before placement (§8) |

---

## 5. Worked examples

### Example 1: pre-bet tagging of the Dec 27 tickets (real leg lists, outcomes unopened) [M]

Twenty tickets in four waves of five rungs (50x to 1000x), $53.91 staked. They hold 92 receiving legs on 16 players in three games. Every one is a `*PROT` YES leg, with asks from 0.85 to 0.94 (mean 0.898), so all 92 sit under the 96c class floor [C]. These tickets are already placed and are not to be touched; this is a replay of what the audit would have printed. The rank comes from the CLA-223 pre-game feed.

| Receiver | Pos | Tree rank | 8-game share | Tickets (of 20) | Rungs held | Ask |
|---|---|---:|---:|---:|---|---|
| P. Washington (JAC) | WR | 2 | 0.277 | 15 | 25+, 30+ yards | 0.90–0.92 |
| J. Meyers (JAC) | WR | 1 | 0.284 | 14 | 15+ yards, 2+ rec | 0.90–0.91 |
| C. Lamb (DAL) | WR | 1 | 0.348 | 10 | 40+, 50+ yards, 4+ rec | 0.85–0.92 |
| J. Downs (KC) | WR | 3 | 0.163 | 6 | 2+ rec | 0.85 |
| G. Helm (TEN) | TE | 2 | 0.157 | 6 | 15+ yards, 2+ rec | 0.86–0.93 |
| R. Rice (KC) | WR | 2 | 0.179 | 5 | 2+ rec | 0.88–0.89 |
| T. Tucker (LV) | WR | 2 | 0.186 | 5 | 10+ yards | 0.87 |
| K. Allen (SF) | WR | 3 | 0.178 | 5 | 15+ yards, 2+ rec | 0.90–0.93 |
| E. Ayomanor (TEN) | WR | 3 | 0.154 | 5 | 20+ yards, 2+ rec | 0.88–0.93 |
| A. Jeanty (LV) | RB | — | — | 5 | 10+ yards, 2+ rec | 0.90–0.91 |
| T. Kelce (KC) | TE | 1 | 0.206 | 4 | 25+ yards | 0.88 |
| C. McCaffrey (SF) | RB | — | — | 4 | 15+ yards, 2+ rec | 0.88–0.94 |
| G. Kittle (SF) | TE | 2 | 0.223 | 2 | 20+, 25+ yards | 0.93–0.94 |
| G. Pickens (DAL) | WR | 2 | 0.274 | 1 | 3+ rec | 0.91 |
| B. Bowers (LV) | TE | 1 | 0.243 | 1 | 40+ yards | 0.88 |
| X. Restrepo (TEN) | WR | 4 | 0.129 | 1 | 3+ rec | 0.90 |

| Tree | Tickets | Share of tickets | Dollars | Share of $53.91 |
|---|---:|---:|---:|---:|
| Jacksonville | 18 | 90% | $49.01 | 91% |
| Las Vegas | 11 | 55% | $31.81 | 59% |
| Dallas | 10 | 50% | $29.43 | 55% |
| Tennessee | 9 | 45% | $23.88 | 44% |
| Kansas City | 8 | 40% | $19.57 | 36% |
| San Francisco | 6 | 30% | $17.46 | 32% |

What each rule prints:

- **FR-E3 (tree share of the day):** Jacksonville at 90% of tickets and 91% of dollars; Las Vegas at 55% and 59%; Dallas at 50% and 55%. Both Jacksonville receivers ride together on 11 tickets worth $31.78. If each of their floors is about 91% and they are independent, a ticket holding both loses to that tree 17.2% of the time, and a ticket holding one loses to it 9.0%.
- **FR-E2 (receiver share of a wave):** Washington is on 5 of 5 rungs in two waves and 4 of 5 in a third. Meyers is on 5 of 5 in two and 4 of 5 in a third. Lamb is on 5 of 5 in one. The proposed cap is 2 of 5.
- **FR-E1 (tree size):** two tickets hold three receivers from one tree (`D27_PROT_B_250X`, `D27_PROT_C90_1000X`).
- **FR-T2 / FR-E4 (third-option wide receivers):** 18 legs on 10 tickets carry the tag (Downs, Allen, Ayomanor, Restrepo). Six tickets hold two or three such players.
- **FR-V3 (nested rungs):** none on any single ticket. Across tickets, three players appear at two rungs of the same stat (Washington 25+ and 30+, Lamb 40+ and 50+, Kittle 20+ and 25+). The leg list cannot say whether a tighter rung was taken because the safer one was capped; the audit should log the reason.
- **FR-E5 (same-player pairs):** one ticket holds three.
- **Tags in total:** 30 legs on a lead target, 34 on a second target, 18 on a third-option wide receiver, 10 on running backs (no rank). Ticket status: 13 `PASS`, 7 `WARN` ($18.97 of stake). Action on every row: `NONE`.

Files: `CLA-318_scripts/shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl`, `shadow_slate_2026-12-27.jsonl`.

### Example 2: post-mortem of the Kansas City tree on Dec 21 (real) [M]

Before the game the tree read: Kelce (tight end) rank 1 at a 0.201 share, Rice rank 2 at 0.200, Downs rank 3 same-day and rank 4 on the strict rank at 0.174. Tickets held Downs on 5, Rice on 5, Kelce on 5.

- The starter threw for 109 yards [C: CLA-312]. Kelce's floors hit on all five tickets. Rice finished with 7 yards and missed 10+ and 20+. Downs finished with 1 catch for 6 yards and missed all four of his placed rungs (2+ receptions at 0.93, 15+ yards at 0.88, 3+ receptions at 0.75, 25+ yards at 0.74).
- FR-T2 would have tagged every Downs leg. The research model rated none of his rungs at 80% or better, while the market asked 0.88 to 0.93 for the two safest.
- FR-E1 would have bound on one ticket, which held Downs, Rice and Kelce together.
- None of this would have saved the day: every Dec 21 ticket had at least two misses [C: CLA-312 §3.6]. It is one game and one offence, and it is shown as an illustration of the tag, not as evidence for it.

### Example 3: a ladder where a cap binds (illustrative probabilities, not quotes)

A five-rung wave at $2.50 a rung ($12.50). Receiver A, the lead target of his tree, is on the 50x and 100x tickets with a 25+ yard `*PROT` floor. That is 2 of 5 rungs, so FR-E2 is at its cap. The 500x ticket needs one more leg and more multiplier.

| Option for the 500x ticket | Allowed | Why |
|---|---|---|
| A at 40+ yards | No | A tighter rung on a capped player. Standing order: switch players. It would also put three of five rungs behind one receiver's day |
| C, a third-option wide receiver from another tree, 15+ yards at 0.88 | Last resort | FR-T2 tag; measured class hit rate about 3 points under its rating |
| B, rank 1 or 2 in a different tree, 25+ yards at 0.90 | Yes | Different player, different tree, equal or higher probability (§4.5 step 1) |
| B's teammate as well, when B is already on the ticket with one other receiver from that tree | No | FR-E1: two per tree |

If no candidate like B clears the floor, the 500x ticket goes out one leg short (§4.5 step 5).

### Example 4: Dabble 16-leg slip (illustrative)

Dabble's builder is currently set to NBA and NHL only (`research/dabble_tracking/build_dabble16_v2.py:65`, with `N_LEGS = 16` at line 79; read, not edited), so this applies when NFL props return.

- Sixteen receiver floors from rank-1 and rank-2 targets at the measured 90.1% hit together 18.9% of the time.
- Replace four of them with third-option wide receivers at the measured 85.3% and the slip hits 15.2%, a fifth less often.
- FR-E6 keeps at most two receivers per tree, so a 16-leg NFL slip built from receivers alone needs at least eight trees, which a Sunday slate supplies. The slip is still exactly 16 legs after any swap.

---

## 6. Implementation

### 6.1 Feature definitions (exact)

| Field | Definition | Known when |
|---|---|---|
| `tree` | `game_id` + `|` + team | Schedule |
| `tree_rank_asof` | Sum each WR/TE's targets over the team's previous 8 regular-season games (current or previous season; at least 4 games, else null). Order descending; ties broken by player id. Rank = position; anyone outside the top 8 is 9 | After the team's previous game |
| `ts8` | Player targets ÷ team targets over the player's last 8 games, 4 minimum | Same |
| `ts_min8`, `ts_sd8` | Minimum and SD of the single-game share over that window | Same |
| `ts_trend` | Share over the last 3 window games − `ts8` | Same |
| `lead8` | Share of window games in which the player led his team in targets | Same |
| `tree_hhi`, `fr1`, `fr2` | Σ share² over all targets; lead and top-two share of the WR/TE pool, team's last 8 games | Same |
| `self_return` | 3+ games this season, absent from the team's previous game, expected active | Injury report; confirmed at the inactive list |
| `mate_return_share`, `fresh_vacancy_share` | Largest season share among returning teammates; among teammates out today who played last game | Same |
| `first_read_tier` | `twin_only` until a charted file is read, then `charted` | — |
| Tags | `TREE_LEAD` (rank 1), `TREE_SECOND` (rank 2), `TREE_THIRD_PLUS_WR`, `TREE_THIRD_PLUS_TE`, `NO_TWIN` (no rank: running back, rookie, short window), `SELF_RETURN`, `PROT_BELOW_96C`, `YES_PROP_NOT_PROT` | — |

Thresholds: tree cap 2; third-option cap 1; receiver and tree share caps 0.50; third-option extra margin 0.03 (shadow); `*PROT` price floor 0.96 (cited).

### 6.2 Prototype Python (specification; not executed in this runner)

```python
"""cla318_first_read_leg_rules.py -- shadow tagger and audit. Changes no leg, price or stake."""
from collections import defaultdict

TREE_CAP = 2            # FR-E1
WR3_CAP = 1             # FR-E4
SHARE_CAP = 0.50        # FR-E2, FR-E3
WR3_EXTRA_MARGIN = 0.03 # FR-T2, shadow only
PROT_FLOOR = 0.96       # cited class evidence
WINDOW, MIN_GAMES, MAX_RANK = 8, 4, 9


def tree_ranks(prior_team_games):
    """prior_team_games: this team's earlier games, oldest first, each
    {"season": int, "targets": {player_id: (position, targets)}}.
    Uses the last 8 from the current or previous season. Returns {player_id: rank}."""
    if not prior_team_games:
        return {}
    season = prior_team_games[-1]["season"]
    window = [g for g in prior_team_games if g["season"] >= season - 1][-WINDOW:]
    if len(window) < MIN_GAMES:
        return {}
    total = defaultdict(int)
    for g in window:
        for pid, (pos, tgt) in g["targets"].items():
            if pos in ("WR", "TE") and tgt > 0:
                total[pid] += tgt
    order = sorted(total, key=lambda pid: (-total[pid], pid))
    return {pid: min(i + 1, MAX_RANK) for i, pid in enumerate(order)}


def tag_leg(leg, rank, position, missed_prev_game):
    """leg: {"side", "is_prot", "ask", ...}. Returns (tags, rule_hits, audit_status)."""
    tags, hits, status = [], [], "PASS"
    if rank is None:
        tags.append("NO_TWIN")
    elif rank == 1:
        tags.append("TREE_LEAD")
    elif rank == 2:
        tags.append("TREE_SECOND")
    elif position == "WR":
        tags.append("TREE_THIRD_PLUS_WR")
        if leg["side"] == "yes":
            hits.append("T2_WR3_LAST_RESORT")
    else:
        tags.append("TREE_THIRD_PLUS_TE")
    if missed_prev_game:
        tags.append("SELF_RETURN")
        status = "UNVERIFIED"                      # FR-T3
    if leg["side"] == "yes" and not leg["is_prot"]:
        tags.append("YES_PROP_NOT_PROT")           # standing order S1
        status = "BLOCK"
    if leg["is_prot"] and leg.get("ask") is not None and leg["ask"] < PROT_FLOOR:
        tags.append("PROT_BELOW_96C")
    return tags, hits, status


def audit_ticket(legs):
    """legs: tagged receiving legs of one ticket, each with tree, unit (player),
    series, stat, side, rule_hits. Returns the violation list."""
    by_tree, by_player_series, wr3, sides = defaultdict(set), defaultdict(int), set(), defaultdict(set)
    for l in legs:
        by_tree[l["tree"]].add(l["unit"])
        by_player_series[(l["unit"], l["series"], l["side"])] += 1
        sides[(l["unit"], l["stat"])].add(l["side"])
        if "T2_WR3_LAST_RESORT" in l["rule_hits"]:
            wr3.add(l["unit"])
    out = []
    if any(len(players) > TREE_CAP for players in by_tree.values()):
        out.append("E1_TREE_CAP")
    if len(wr3) > WR3_CAP:
        out.append("E4_WR3_CAP")
    if any(n > 1 for n in by_player_series.values()):
        out.append("V5_NESTED_RUNG")               # FR-V3
    if any(len(s) > 1 for s in sides.values()):
        out.append("V2_BAND_PAIR")                 # FR-V2
    return out


def audit_slate(tickets):
    """tickets: [{"ticket", "wave", "stake_usd", "legs": [...]}]. Returns share rows
    by player per wave (FR-E2) and by tree per day (FR-E3), in tickets and dollars."""
    rows = []
    day_usd = sum(t["stake_usd"] for t in tickets)
    trees, waves = defaultdict(set), defaultdict(list)
    for t in tickets:
        waves[t["wave"]].append(t)
        for l in t["legs"]:
            trees[l["tree"]].add(t["ticket"])
    stake = {t["ticket"]: t["stake_usd"] for t in tickets}
    for tree, tk in trees.items():
        share_t = len(tk) / len(tickets)
        share_d = sum(stake[x] for x in tk) / day_usd
        rows.append({"kind": "tree", "key": tree, "tickets": len(tk), "share": share_t,
                     "usd_share": share_d, "cap": SHARE_CAP,
                     "over_cap": share_t > SHARE_CAP or share_d > SHARE_CAP})
    for wave, ts in waves.items():
        players = defaultdict(set)
        for t in ts:
            for l in t["legs"]:
                players[l["unit"]].add(t["ticket"])
        wave_usd = sum(t["stake_usd"] for t in ts)
        for unit, tk in players.items():
            rows.append({"kind": "player_wave", "key": f"{wave}|{unit}", "tickets": len(tk),
                         "share": len(tk) / len(ts),
                         "usd_share": sum(stake[x] for x in tk) / wave_usd, "cap": SHARE_CAP,
                         "over_cap": len(tk) > len(ts) // 2})
    return rows


def pick_replacement(candidates, ticket_legs, floor, capped_players, capped_trees):
    """§4.5. candidates: tagged legs not on the ticket. Returns one leg or None."""
    trees_on_ticket = defaultdict(set)
    for l in ticket_legs:
        trees_on_ticket[l["tree"]].add(l["unit"])
    held = {l["unit"] for l in ticket_legs}
    ok = [c for c in candidates
          if c["p_leg"] >= floor and c["is_prot"]
          and c["unit"] not in held                       # a new player, never a tighter rung
          and c["unit"] not in capped_players and c["tree"] not in capped_trees
          and len(trees_on_ticket[c["tree"]]) < TREE_CAP]
    order = {"TREE_LEAD": 0, "TREE_SECOND": 0, "TREE_THIRD_PLUS_TE": 1,
             "NO_TWIN": 2, "TREE_THIRD_PLUS_WR": 3}       # FR-T1
    ok.sort(key=lambda c: (order[c["tags"][0]], -c["p_leg"]))
    return ok[0] if ok else None                          # None: build one leg short
```

What ran in this brief is the jq tagger (`README.md` P14), which implements `tag_leg` without the self-return input, `audit_ticket` without the band check (every Dec 27 receiving leg is YES), and `audit_slate` by ticket count over the whole day. The Python adds the per-wave and dollar versions and the replacement step.

---

## 7. Shadow-output schema

Three JSONL files per slate date. Every row carries `action = "NONE"` and `stake_change_usd = 0`.

**`cla318.leg.v1`** (one row per receiving leg per ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date`, `ticket`, `ticker`, `side`, `series`, `is_prot`, `ask` | — | Identity and quote at build time |
| `unit`, `tree` | string | Kalshi player code; game key + team |
| `player_name`, `position` | string / null | From the twin feed; null when unmatched |
| `tree_rank_asof` | int / null | §6.1 |
| `ts8`, `lead8`, `ts_min8`, `ts_trend`, `window_games` | number / null | §6.1 |
| `rank_source` | string | Which feed supplied the rank |
| `first_read_tier` | string | `twin_only` or `charted` (not yet in the Dec 27 files) |
| `self_return` | bool / null | Not yet in the Dec 27 files |
| `tags`, `rule_hits` | string[] | §6.1 tags; rule IDs that fired |
| `p_shift` | number | Always 0 |
| `audit_status` | string | `PASS`, `UNVERIFIED`, `BLOCK` (Python version) |
| `promoted` | bool | Always false |

**`cla318.ticket.v1`** (one row per ticket)

| Field | Meaning |
|---|---|
| `ticket`, `slate_date` | Identity |
| `recv_legs`, `recv_players` | Receiving legs and distinct receivers |
| `trees[]` | `{tree, players, legs}` |
| `tree_max` | Most receivers from one tree |
| `wr3_players` | Receivers tagged `T2_WR3_LAST_RESORT` |
| `same_player_pairs`, `nested_rungs` | FR-E5 and FR-V3 counts |
| `violations[]` | `E1_TREE_CAP`, `E4_WR3_CAP`, `V5_NESTED_RUNG`, `V2_BAND_PAIR` |
| `audit_status` | `PASS` or `WARN` |

**`cla318.slate.v1`** (one row per receiver and per tree)

| Field | Meaning |
|---|---|
| `kind` | `player`, `tree`, or `player_wave` |
| `key` | Player code, tree, or wave + player |
| `tickets`, `share` | Tickets holding it; share of the day's (or wave's) tickets |
| `usd_share` | Share of dollars (Python version) |
| `cap`, `over_cap` | 0.50; true when above it |

---

## 8. Pre-bet audit and post-mortem

**Before placement (adds to the existing immutable snapshot; blocks nothing while in shadow):**

1. Every YES player prop is `*PROT` and Protected Picks is on. A failure here is the only `BLOCK`.
2. Tree rank and tag for every receiving leg; count of `NO_TWIN` legs.
3. Per ticket: receivers per tree against FR-E1, third-option count against FR-E4, nested rungs, band pairs, same-player pairs.
4. Per wave: each receiver's rungs and dollars against FR-E2.
5. Per day: each tree's tickets and dollars against FR-E3.
6. `SELF_RETURN` legs listed with their status.
7. Any receiver held at two rungs of the same stat across the wave, with the reason recorded (the safer rung capped, or a deliberate ladder).
8. `quote_ratio` for any ticket with a same-player pair (FR-M1).

**After grading (through the normal grading process, never by opening sealed results early):**

1. Hit rate minus mid for YES receiving floors by tag, clustered by game. This is the FR-T2 forward test.
2. For each lost ticket: was a tagged leg among the misses, and would the ticket have survived without it.
3. Share of the day's lost dollars that ran through the single widest tree.
4. Tickets where a cap would have bound, and the replacement the policy would have chosen.

---

## 9. Promotion criteria [P]

| Item | Bar | Realistic? |
|---|---|---|
| FR-I1, FR-I2, FR-V1 | None needed; they keep the stat at zero | Already the state |
| FR-T1 tie-break | None; it never overrides probability or price | Blaine's choice |
| FR-T2 third-option wide receiver | Pre-registered forward test from week 17 of 2026. Universe: pre-game `*PROT` YES receiving quotes on wide receivers with mid 0.80+, rank taken from a feed generated before kickoff. Statistic: hit rate minus mid, flagged minus unflagged, clustered by game. Pass: gap of −3 points or worse with cluster-robust t ≤ −3.0. Then 1-contract paper orders, then Blaine's yes | A 3-point gap at t 3.0 needs about 1,060 flagged legs before clustering. A week supplies perhaps 30. Not reachable this season. Stop rule: retire the tag after week 10 of 2027, or sooner if the gap is zero or positive after 300 flagged legs |
| FR-T3 self-return status | None; a status only | Blaine's choice |
| FR-E1 to FR-E6 caps | Risk preferences. No t-statistic applies | Blaine's decision on the 2-per-tree and 50% figures |
| FR-M1 same-player pair | 30+ logged quotes with `quote_ratio`, then 1-contract paper tests | Needs RFQ logs from interactive sessions; research workers may not send RFQs |
| Charted first-read tier | Adds 1 to 2 R² points on next-game share, then the full §3 battery, then t ≥ 3.0 forward | Blocked on file access |

All 370 cells of this brief go into the multiple-testing ledger. Results for games from December 27 onward stay sealed, and the December 28 to February 25 final holdout is not touched by any of the above until the registered test reads it.

---

## 10. Verified, not verified, limitations

**Verified in this run [M]:** every table in §3; the Dec 27 tags and counts in §5; the arithmetic in §4.6 and §5.

**Not verified:**

- The Python in §6.2 was not executed.
- No Kalshi price history exists for the backtest legs, so every gap is against a research model. The market may already price tree rank; the placed-leg asks (0.847, 0.811, 0.794 by rank) suggest it prices some of it.
- Charted first reads were not read. "First-read" here means target share and tree rank.
- The 96c `*PROT` price floor is cited from earlier briefs and was not re-measured.

**Limitations:**

- The same-day rank, self-return and vacancy flags depend on which players have a stat line in the game scored. That is the inactive list plus a small number of zero-target games.
- The strict rank counts players who have since left the team or are on injured reserve, which makes it conservative for the players below them.
- The research baseline under-rates tight-end floors by about 2.5 points at the 80% floor. Any cell dominated by tight ends inherits that.
- The third-option result is flat in 2026 at the 80% and 85% floors. It may have been arbitraged out of the model's inputs, or it may never have been more than noise.
- Placed-leg evidence is 46 YES legs, with six of eight misses in one game.
- The Dec 27 rank comes from the CLA-223 feed (each rostered player's own last 8 games), not from the team's last 8 games. The two should differ only for players with missed games. A roster status of active does not exclude game-day inactives [C: CLA-223 §9]. Ten running-back receiving legs have no rank.
- Caps are evaluated by ticket count in the jq run; the dollar figures in Example 1 were computed separately from the sibling brief's stake field.
- Standard errors cluster on season-week. Clustering on team-game as well would widen the pair intervals slightly.

---

## 11. Files and reproduction

Everything is under `research/claude_architect/reports/CLA-318_scripts/`. `README.md` lists every program as run.

| File | Content |
|---|---|
| `pp2.jsonl` | 9,363 WR/TE player-games with twins, both ranks, floor legs at three thresholds, breakout cells, return and vacancy flags. Reusable for any receiver-floor test |
| `tgflag.jsonl`, `r8.jsonl` | Team-game return and vacancy flags; strict rank lists |
| `a1_cells.jsonl` … `a10_wf_strict_fit.jsonl` | The result tables behind §3 |
| `d27_prebet_audit.json`, `d27_shadow_all.json` | Dec 27 join and shadow output |
| `shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl`, `shadow_slate_2026-12-27.jsonl` | Shadow rows in the §7 schemas (92, 20 and 22 rows) |

Nothing outside that folder and this report was written. No database was opened.

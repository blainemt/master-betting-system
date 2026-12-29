# CLA-327 — Leg-selection rules: opponent corner and above-the-break three allowance (catalog item NBA-05)

Chief Quant and Pre-Live Auditor (Claude). Written 2026-12-27, about 4:10 PM PT. Research, specification and shadow prototype only: no production code, database, order, RFQ, daemon or git state was touched. Dollars moved by this report: $0. Results for games on or after December 27 were not opened.

## 1. Executive summary

1. **The opponent three-point allowance index gets zero weight in leg selection.** It sets no inclusion threshold, no veto and no tie-break. On the 45 distinct YES threes legs priced 90c or higher that the first study never saw, keeping only legs against permissive defences hit 10 of 13 (77%, asks 92c) while the legs that rule discards hit 28 of 32 (88%). Vetoing legs against stingy defences would have discarded legs that went 6 of 6.
2. **A walk-forward "learn which class to veto" rule also loses.** On 167 tracked YES threes legs at 90c+, the legs it vetoed hit 93.8% and the legs it kept hit 91.4%. The same holds at 85c+, for NO ceilings and for points floors.
3. **What the topic does justify is hygiene.** Use attempt frequency only, computed from earlier games only. Never use accuracy allowed or makes allowed, and never join the vendor snapshot to a slate on or before its own date.
4. **Independence: no per-defence cap is needed.** Two different players' threes floors against the same defence miss together no more often than chance (correlation +0.008 ± 0.031 on 828 teammate pairs).
5. **Independence: one player is one unit.** The same player's threes floor and points floor missed together 29 times where independence predicts 7 (correlation 0.34). The audit should count player-nights, not legs.
6. **Exposure is the live issue, and it is a decision for Blaine.** Today's 28 placed tickets total $80.88. One player-night sits on tickets worth $68.63 (85% of the slate), and the most-copied threes leg is a tighter 2+ rung (Desmond Bane, 90–91c) on $55.25 (68%). Protected 2+ threes rungs have gone 10 of 14 so far. Section 4.5 proposes dollar caps as a variance policy.
7. **Two prototypes now run.** The earlier zone-allowance Python port, never executed before, passes its self-test and 28 of 28 tests. The new rule module passes 23 of 23 tests and tagged all 2,085 ticket-legs on today's tickets without changing any of them.
8. Nothing here is proposed for live use. Section 10 fixes what would change that.

## 2. Scope, data and method

### 2.1 Terms

- **Corner three / above-the-break three:** a three-point attempt from the straight section of the line near the baseline, or from anywhere else behind the arc.
- **Allowance:** the share of an opponent's field-goal attempts that a defence lets come from each zone. Always attempt frequency here, never accuracy.
- **Zone index:** the opponent's allowance in each zone relative to the league, weighted by where the player takes his threes. Its natural log is `log_idx_zone`. Classes: HI at +0.03 or more (permissive opponent), LO at −0.03 or less (stingy), MID between. The cut was frozen in CLA-142.
- **Floor / ceiling:** a YES leg on a low rung (player reaches at least k), or a NO leg on a high rung (player stays under k).
- **Protected leg:** a leg on a Kalshi `*PROT` series. Every YES player prop must be one.
- **Anchor:** the probability assigned to a leg for selection: the mid of bid and ask when the quote is under 5c wide, otherwise the ask minus 1c.
- **Player-night unit:** all legs on one player in one game.
- **Tracked leg:** a Kalshi leg whose pre-game quote was logged by the forward tracker and later graded. **Placed contract:** a settled leg from a ticket that was actually bought.
- **Brier score:** mean squared gap between a probability and the 0/1 result; lower is better.

### 2.2 Data

| Source | Use | Size |
|---|---|---|
| `CLA-232_scripts/legs232.jsonl` | Graded legs with the as-of zone index | 6,890 tracked plain threes and points legs (Dec 3–25) and 2,107 placed contracts, of which 105 `KXNBA3PTPROT` and 107 `KXNBAPTSPROT` YES |
| `CLA-232_scripts/stage_a_games.jsonl`, `stage_b_asof.jsonl` | Box lines and strictly-earlier-game features per player-game | 344 games; 3,921 player-games with features |
| `CLA-077_scripts/nba_games.jsonl` | DraftKings closing totals | 344 games |
| `research/loss_autopsy/legs_all.jsonl` | Placed ticket-legs, Dec 1–25 | 1,033 NBA threes ticket-legs on 144 tickets |
| `CLA-232_scripts/shadow_nba05_2026-12-27.jsonl` | Today's shadow feed, written 6:23 AM PT | 424 player rows |
| `data/real_bets/2026-12-27_*.json` | Today's placed tickets: leg lists, quotes at placement and stakes only | 28 tickets, 2,085 ticket-legs, 459 distinct legs |

Paths without a directory are under `research/claude_architect/reports/`. No database was opened.

### 2.3 What ran

Everything in this report was computed with Python 3 scripts saved in `research/claude_architect/reports/CLA-327_scripts/` (section 12). All ran in this session; their printed outputs are saved beside them.

- Features are as-of: each uses only games on slate dates strictly before the leg's slate. I reused the CLA-232 builder's output and did not rebuild it.
- Thresholds are fixed in advance (the ±0.03 cut from CLA-142). Nothing in this brief was tuned on the legs it is scored on.
- "Out-of-sample" means legs CLA-142 did not analyse when it chose its hypothesis: tracked legs from Dec 22, 23 and 25, plus placed protected contracts on player-game-rung events it had not seen. Each event is counted once.
- Standard errors are clustered on slate date for tracked legs and on player-game for placed contracts. Pair statistics use a bootstrap over games (400 draws).
- Holdout: results dated December 27 or later were filtered out in code (`HOLDOUT_FROM = "2026-12-27"`). Today's ticket files were read for pre-bet fields only.

## 3. Evidence

### 3.1 What the two earlier studies established (not re-derived here)

| Finding | Source |
|---|---|
| A defence's three-point attempt frequency allowed carries over (61% of its prior deviation); accuracy allowed and makes allowed do not | CLA-142 section 5 |
| One standard deviation of allowance is worth at most 0.7 to 1.0 points on a 1+ threes floor, and the measured player-level pass-through is about a third of that | CLA-142 sections 5.1, 5.2 |
| Joining the Dec 26 vendor snapshot to earlier games fakes a result (slope 0.82 against 0.05 as-of) | CLA-142 section 5 |
| The one positive cell (YES 1+ threes at 90–92c against permissive opponents, 34 of 34) fell to 4 of 6 on legs the study had not seen | CLA-232 section 7.3 |
| The play-by-play rebuild matches the vendor at r = 0.94 on today's slate, on 74% of scheduled games | CLA-232 sections 5.1, 6.3 |

### 3.2 Rule replay: does any class rule pick better threes floors?

YES threes legs priced 90c or higher, by zone class. "Hit − ask" is in probability points.

| Leg set | Class | Legs | Misses | Hit | Ask | Hit − ask (SE) | Brier vs ask |
|---|---|---:|---:|---:|---:|---:|---:|
| Tracked, analysed by CLA-142 (the sample the idea came from) | HI | 39 | 0 | 1.000 | 0.913 | +0.087 (0.002) | 0.0078 |
| | MID | 59 | 4 | 0.932 | 0.914 | +0.019 (0.027) | 0.0659 |
| | LO | 29 | 4 | 0.862 | 0.915 | −0.053 (0.067) | 0.1233 |
| Tracked, new dates | HI | 11 | 2 | 0.818 | 0.920 | −0.102 (0.101) | 0.1539 |
| | MID | 23 | 4 | 0.826 | 0.920 | −0.094 (0.059) | 0.1501 |
| | LO | 6 | 0 | 1.000 | 0.922 | +0.078 (0.008) | 0.0064 |
| Placed protected, new events | HI | 3 | 2 | 0.333 | 0.930 | | |
| | MID | 11 | 0 | 1.000 | 0.930 | | |
| | LO | 1 | 0 | 1.000 | 0.910 | | |
| Placed plain series, all | HI | 24 | 2 | 0.917 | 0.919 | −0.002 (0.059) | 0.0802 |
| | MID | 31 | 4 | 0.871 | 0.916 | −0.045 (0.061) | 0.1150 |
| | LO | 26 | 1 | 0.962 | 0.920 | +0.041 (0.039) | 0.0397 |

The ordering HI > MID > LO appears only in the sample the idea came from. It reverses in all three other sets.

The same legs as selection rules, on the out-of-sample pool (one row per distinct player-game-rung event):

| Pool | Rule | Kept: legs, hit, ask, Brier | Discarded: legs, hit, Brier |
|---|---|---|---|
| YES threes 90c+ (45 events, 4 dates) | Keep all | 45, 0.844, 0.924, 0.1336 | |
| | Inclusion: HI only | 13, 0.769, 0.924, 0.1940 | 32, 0.875, 0.1090 |
| | Veto LO | 39, 0.821, 0.925, 0.1532 | 6, 1.000, 0.0061 |
| YES threes 85c+ (91 events, 4 dates) | Keep all | 91, 0.879, 0.897, 0.1065 | |
| | Inclusion: HI only | 28, 0.857, 0.893, 0.1249 | 63, 0.889, 0.0984 |
| | Veto LO | 74, 0.865, 0.897, 0.1184 | 17, 0.941, 0.0551 |
| YES points 85c+ (99 events, 4 dates) | Keep all | 99, 0.818, 0.887, 0.1541 | |
| | Inclusion: HI only | 27, 0.778, 0.882, 0.1804 | 72, 0.833, 0.1442 |
| | Veto LO | 77, 0.805, 0.887, 0.1643 | 22, 0.864, 0.1183 |
| NO threes 90c+ (314 events, 13 dates) | Keep all | 314, 0.920, 0.940, 0.0734 | |
| | Veto HI (the "blow-up veto") | 217, 0.917, 0.942, 0.0766 | 97, 0.928, 0.0664 |
| | Veto LO | 221, 0.923, 0.939, 0.0706 | 93, 0.914, 0.0800 |

In every pool, the rule the mechanism suggests keeps a worse set than it discards. The samples are small (three or four dates for the YES pools), so this does not show the index is harmful. It shows the index cannot be used to choose legs.

Chronological blocks, tracked YES threes at 90c+ (hits of legs):

| Dates | HI | MID | LO |
|---|---|---|---|
| Dec 3–7 | 6 of 6 | 8 of 8 | 5 of 6 |
| Dec 8–12 | 12 of 12 | 13 of 15 | 11 of 13 |
| Dec 13–18 | 13 of 13 | 23 of 24 | 7 of 8 |
| Dec 21–25 | 17 of 19 | 30 of 35 | 8 of 8 |

Walk-forward learned veto. On each date the rule vetoes the class with the worst hit-minus-ask on all earlier dates, if that class has 15 or more earlier legs and is at least 2 points below its asks.

| Tracked leg set | All: legs, hit, ask, Brier | Kept: legs, hit, Brier | Vetoed: legs, hit, Brier |
|---|---|---|---|
| YES threes 90c+ | 167, 0.916, 0.915, 0.0776 | 151, 0.914, 0.0795 | 16, 0.938, 0.0596 |
| YES threes 85c+ | 361, 0.911, 0.891, 0.0816 | 335, 0.908, 0.0845 | 26, 0.962, 0.0444 |
| NO threes 90c+ | 773, 0.937, 0.936, 0.0592 | 661, 0.937, 0.0593 | 112, 0.938, 0.0589 |
| YES points 90c+ | 158, 0.873, 0.917, 0.1123 | 125, 0.872, 0.1135 | 33, 0.879, 0.1077 |

The vetoed legs hit as often as or more often than the kept legs in all four sets.

Calibration of the ask inside each class (tracked plain YES threes, quote under 5c wide; legs, hit, ask):

| Ask band | HI | MID | LO |
|---|---|---|---|
| 0.80–0.85 | 61, 0.803, 0.818 | 99, 0.808, 0.819 | 60, 0.867, 0.821 |
| 0.85–0.90 | 56, 0.875, 0.868 | 83, 0.916, 0.871 | 55, 0.927, 0.873 |
| 0.90–0.93 | 40, 0.950, 0.909 | 62, 0.919, 0.909 | 28, 0.857, 0.911 |
| 0.93–0.97 | 10, 1.000, 0.938 | 20, 0.850, 0.935 | 7, 1.000, 0.937 |

HI is the best class in one band and the worst in the two bands below it.

### 3.3 Price band and rung on protected threes floors

Placed `KXNBA3PTPROT` YES contracts (105, five dates from Nov 10 to Dec 25):

| Ask band | Contracts | Misses | Hit | Ask | Brier vs ask |
|---|---:|---:|---:|---:|---:|
| Under 0.80 | 7 | 3 | 0.571 | 0.749 | 0.2670 |
| 0.80–0.85 | 31 | 4 | 0.871 | 0.823 | 0.1149 |
| 0.85–0.90 | 28 | 3 | 0.893 | 0.870 | 0.0956 |
| 0.90–0.93 | 19 | 2 | 0.895 | 0.911 | 0.0932 |
| 0.93–0.96 | 18 | 1 | 0.944 | 0.939 | 0.0527 |
| 0.96+ | 2 | 0 | 1.000 | 0.970 | 0.0010 |
| All | 105 | 13 | 0.876 | 0.869 | 0.1031 |

| Rung | Contracts | Misses | Hit | Ask |
|---|---:|---:|---:|---:|
| 1+ | 89 | 9 | 0.899 | 0.874 |
| 2+ | 14 | 4 | 0.714 | 0.841 |
| 3+ | 2 | 0 | 1.000 | 0.835 |

- Protected threes floors are priced about right overall (87.6% against 86.9c). Protected points floors are not: 78 of 107 hit (72.9%) against 86.4c asks, the shortfall already reported in CLA-232 and CLA-295.
- The 2+ rung is thin. Ten of 14 against an 84c ask has a 17% chance if the legs are fairly priced, so this is a watch item, not a finding. Tracked plain 2+ legs at 85c or higher went 12 of 14.

Player-side splits on tracked plain YES threes at 85c+ (361 legs, hit 0.911, ask 0.891):

| Split | Legs | Hit | Ask | Hit − ask (SE) |
|---|---:|---:|---:|---:|
| Attempts per game under 5 / 5 to 7 / 7 or more | 35 / 214 / 112 | 0.886 / 0.925 / 0.893 | 0.878 / 0.884 / 0.910 | +0.008 (0.057) / +0.042 (0.021) / −0.017 (0.030) |
| Minutes under 28 / 28 to 33 / 33 or more | 100 / 160 / 101 | 0.930 / 0.931 / 0.861 | 0.885 / 0.896 / 0.890 | +0.045 (0.029) / +0.035 (0.031) / −0.029 (0.031) |
| Corner share 40%+ / 25–40% / under 25% | 21 / 104 / 236 | 0.952 / 0.923 / 0.903 | 0.881 / 0.890 / 0.893 | +0.071 (0.048) / +0.033 (0.023) / +0.010 (0.024) |
| Opponent window more than 3 days old / fresh | 87 / 274 | 0.931 / 0.905 | 0.890 / 0.892 | +0.042 (0.028) / +0.013 (0.018) |

No split is two standard errors from its neighbour. In particular, corner specialists are not more fragile, and their result does not depend on the opponent's class (5 of 5, 9 of 9 and 6 of 7 for HI, MID and LO; too few to read). No player-side threshold is supported.

### 3.4 Independence

Synthetic 1+ threes floors: every player-game with 20+ minutes in the window whose prior made-threes mean puts a Poisson floor at 0.85 or higher. That gives 983 legs in 220 games. They hit 87.8% where the Poisson figure averaged 90.9%, so **a Poisson probability from a window mean overstates a threes floor by about 3 points** and must not be used as a leg probability.

| Pair of floors | Pairs | Games or slates | Double misses: seen / expected if independent | Miss correlation (SE) | Both hit: seen / if independent |
|---|---:|---:|---|---:|---|
| Teammates, same game (same opposing defence) | 828 | 206 | 13 / 12.3 | +0.008 (0.031) | 0.772 / 0.771 |
| Opponents, same game | 1,098 | 204 | 16 / 15.1 | +0.008 (0.031) | 0.780 / 0.779 |
| Same slate, different games (control) | 2,460 | 33 | 36 / 38.3 | −0.008 (0.019) | 0.765 / 0.766 |

Team-games holding two or more floors:

| Opposing defence | Team-games | Leg hit | All floors hit: seen / if independent | Team-games with 2+ misses: seen / expected |
|---|---:|---:|---|---|
| All | 348 | 0.882 | 0.730 / 0.724 | 13 / 10.5 |
| HI (permissive) | 91 | 0.859 | 0.692 / 0.680 | 5 / 3.7 |
| MID | 147 | 0.889 | 0.762 / 0.742 | 7 / 3.8 |
| LO (stingy) | 110 | 0.892 | 0.718 / 0.738 | 1 / 3.1 |

- Threes floors on different players behave as independent events, in the same game and against the same defence. The 95% upper bound on the teammate correlation is about +0.07.
- A stingy defence does not produce clustered misses: one team-game with two or more misses against 3.1 expected.
- The same result on the real ledger (Dec 1–25, legs repeat across tickets): 94 same-defence YES threes pairs on placed tickets, 4 double misses against 2.6 expected.
- At thresholds of 0.78 and 0.90 the pair correlations are +0.001 and +0.032 for teammates, both inside one standard error.

Threes floors against the game total (legs with a closing total):

| Game finished | Legs | Games | Floor hit rate |
|---|---:|---:|---:|
| 20+ under the closing total | 78 | 16 | 0.833 |
| Within 20 of the close | 785 | 175 | 0.880 |
| 20+ over the close | 120 | 29 | 0.892 |
| Under the close / over the close | 469 / 514 | 105 / 115 | 0.851 / 0.903 |

Miss correlation between a threes floor and a NO Over (close + 20) booster in the same game: −0.016. With a YES Over (close − 20) booster: +0.040. Floors do a little worse in low-scoring games, as expected, and the link to an extreme-tail booster is too small to need a rule.

Same player, two legs. For each player-game I paired the 1+ threes floor with a points floor set at the largest multiple of five the player had reached in 90% or more of his prior window games (a synthetic rung, not a Kalshi rung).

| Measure | Value |
|---|---|
| Player-games with both floors | 702 |
| Threes floor missed / points floor missed | 12.1% / 8.5% |
| Both missed: seen / expected if independent | 29 / 7.3 |
| Miss correlation | +0.34 |
| Points floor missed, given the threes floor missed / hit | 34.1% / 5.0% |
| Both hit: seen / if independent | 0.835 / 0.804 |
| Teammate cross-pair (A's threes floor, B's points floor), 908 pairs | +0.015 |

A threes floor and a points floor on the same player are one bet on that player's night. The dependence is favourable to the chance that both hit, and it means a single bad night removes both legs.

### 3.5 Ledger of looks in this brief

About 170 cells were read: 45 class-by-band cells, 16 rule rows, 12 block cells, 4 learned-veto sets, 12 calibration cells, about 30 pair and team cells, 7 total-bucket cells, and about 45 price, rung and player-split cells. None was used to choose a selection threshold. Zero promotions. One new watch item is registered (H3, the 2+ rung, section 10). Every look should be added to the multiple-testing ledger as a single family, "NBA-05 leg-selection rules".

## 4. Rule set `cla327.v1` (shadow only)

Every rule is implemented in `CLA-327_scripts/leg_rules_cla327.py`. While unpromoted the module only tags; its validator rejects any row whose action is not `NONE` or whose stake change is not $0.00.

### 4.1 The topic feature: zone rules

| ID | Rule | Basis |
|---|---|---|
| Z0 | The zone index has weight 0. It never changes a leg's probability, rank, rung, ticket or stake | Sections 3.1–3.2 |
| Z1 | The index is shown only when the feed row has status `OK` or `OK_STALE`, its latest game is before the slate date, and it holds no accuracy-allowed or makes-allowed field. Otherwise the class is `NA` and the leg is unaffected | CLA-142 leak test |
| Z2 | No matchup upgrade: a leg below the requested probability floor is never admitted because the opponent is permissive | Inclusion rule kept 10 of 13 |
| Z3 | No matchup veto: a leg at or above the floor is never dropped because the opponent is stingy | Vetoed legs went 6 of 6 and 16 of 17 |
| Z4 | No zone tie-break. Equal-anchor legs keep the builder's existing order | No class gradient in any band |
| Z5 | The same applies to points floors, NO ceilings, tail totals and Dabble legs | Section 3.2; CLA-142 section 8 |

### 4.2 Inclusion thresholds for threes legs

| ID | Threshold | Status |
|---|---|---|
| T1 | A YES threes leg is taken only on `KXNBA3PTPROT` | Standing rule, restated |
| T2 | The leg's probability is its anchor: the protected mid when the quote is under 5c wide, else the ask minus 1c. Blaine's requested floor for the wave (85% or 90% today) is tested against the anchor | Mid is calibrated (CLA-103, CLA-274); Poisson from a window mean overstates by 3 points (section 3.4) |
| T3 | The 1+ rung is the default threes floor. A rung of 2+ or higher is allowed at the same anchor floor, is tagged `TIGHT_RUNG_YES_THREES`, and falls under exposure cap E2 | 10 of 14 on protected 2+ rungs; thin |
| T4 | No player-volume, minutes or corner-share threshold | Section 3.3: no split separates |
| T5 | Class cut ±0.03 on `log_idx_zone`, for labels only | Frozen in CLA-142 |

### 4.3 Vetoes

| ID | Veto | Source |
|---|---|---|
| V1 | Any feature row carrying an accuracy-allowed or makes-allowed field is rejected | CLA-142: no carry-over, wrong sign |
| V2 | A vendor snapshot is never used for a slate on or before its date | CLA-142: fake slope 0.82 |
| V3 | A YES player prop not on a `*PROT` series is blocked | Standing rule |
| V4 | A plain `KXNBA3PT` NO leg with ask or mid at 0.80 or more is blocked | Existing gate rule BP-59, `research/live_snipe/preplacement_gate.py:159-160`, predicate at `:337-350` |
| V5 | NCAAB legs and non-core sports are blocked on live tickets | Standing rule |
| V6 | A player NO ceiling leg is tagged `PLAYER_NO_CEILING_REVIEW` | Standing order "no player NO ceiling traps"; review only, because Blaine can request such a wave |
| V7 | Not a veto: opponent class (Z3), corner share, attempts, minutes | Section 3 |

BP-59 names the exact series `KXNBA3PT` and does not cover `KXNBA3PTPROT` (`preplacement_gate.py:337`). Protected threes NO legs therefore pass it; section 5.6 shows 19 on today's owner-requested wave.

### 4.4 Independence requirements

| ID | Requirement | Basis |
|---|---|---|
| I1 | All legs on one player in one game form one player-night unit. Anchors, exposure and expected misses are counted per unit. A same-player threes floor plus points floor is priced jointly: P(both hit) = p₁p₂ + 0.34·√(p₁(1−p₁)p₂(1−p₂)) | Correlation 0.34, 702 player-games |
| I2 | Threes floors on different players are treated as independent, including teammates and legs against the same defence. No per-defence cap. The audit prints an information line at four or more YES threes legs against one defence | +0.008 ± 0.031; ledger maximum was 4, once |
| I3 | A threes floor and a tail-total booster may share a game. The booster rules already in the placer stay: at most one total or team-total NO booster per game and one spread NO booster per team (`research/live_snipe/fast_parlay_placer.py:406-448`) | −0.016 and +0.040 |
| I4 | A ticket holds at most one threes rung per player | Standing rung rule; 0 violations today |
| I5 | Across tickets, dependence is total: a leg on N tickets fails on all N. This is handled by the exposure caps, not by a probability adjustment | Section 4.5 |

### 4.5 Exposure caps in dollars (variance policy; needs Blaine's decision)

These caps do not raise any leg's hit rate. They limit how much of a slate one event can end. The two percentages are round numbers that roughly halve today's concentrations; they are not estimates from data.

| ID | Cap | At today's $80.88 slate | Today's actual |
|---|---|---|---|
| E1 | One player-night unit sits on tickets worth at most 40% of the slate's dollars | $32.35 | 66 of 270 units above it; highest $68.63 (85%) |
| E2 | One YES threes rung above 1+ sits on tickets worth at most 20% | $16.18 | Bane 2+ at $55.25 (68%) |
| E3 | A NO ceiling leg follows the existing default of one ticket per slate (`preplacement_gate.py:3710`, `MAX_TICKETS_PER_NO_LEG_SLATE = 1`) | one ticket | up to 4 tickets, $13.37 (17%), on the owner-requested wave |
| E4 | No cap per opposing defence | none | at most 3 YES threes legs against one defence on a ticket |

Facts about the current code, as read at about 3:50 PM PT on Dec 27:

- The placer's shared-leg cap is 2 tickets with an exception for model edge of 0.05 (`fast_parlay_placer.py:81-82`), and it is applied inside one wave when rungs are prebuilt (`:640-662`). Rungs built by `build_ladder` are nested by design, safest leg first (`:474-494`). Nothing in either file caps a leg across waves.
- The gate's per-game cap is off by default and a count above 2 legs per game is a warning only (`preplacement_gate.py:90-92`, `:812-816`).
- A 40% unit cap is feasible in aggregate on today's pool: the 28 tickets hold 1,976 unit slots, and 270 units at 40% of 28 tickets is about 3,000 slots. I did not rebuild the tickets under the cap.

### 4.6 Capped rung: switch player (X1)

When a unit is at its cap, the next leg is the safest rung of a different player with the highest anchor. A capped player's tighter rungs are never offered. If no other player qualifies, the ticket is returned short. This is the standing rule, and `next_leg_switch_player` in the module implements it. CLA-305 measured the alternative (dropping to a tighter rung) at 83.3% on the tighter rungs against 95.4% for switch-player legs.

### 4.7 By product

| Product | Rules that apply |
|---|---|
| Kalshi 100x and 250x ladders | T1–T3, V1–V6, I1–I4, E1–E3, X1. Zone class is printed beside each threes leg and changes nothing |
| Kalshi 500x and 1000x ladders | The same. These rungs hold the most legs (73 to 129 today), so E1 and E2 bind here first |
| Protected star floors | Points floors on `KXNBAPTSPROT` get no help from this feature. Their 13-point shortfall against asks is a separate, known problem |
| Right-tail breakouts and NO ceilings | No zone veto in either direction (section 3.2). V4, V6 and E3 apply |
| Tail-total and spread boosters | The game-level index (`game_xtf`) stays a log field. I3 applies |
| Dabble 16-leg slips | Exactly 16 legs. Zone class is an annotation on threes and points legs. I1 applies to counting only |

### 4.8 Standing rules restated (not changed here)

Core six sports only. Protected Picks on every Kalshi parlay. `*PROT` on every YES player prop. Dabble slips of exactly 16 legs. A capped safer rung means a different player, never a tighter rung. Hit probability and calibration come before quote value. Stakes in dollars. No live use of anything here until Blaine has seen it and said yes.

## 5. Worked examples (pre-bet information only)

All quotes are those recorded on today's tickets at placement (12:21 PM to 2:45 PM PT). Every leg was in the pregame phase when placed. No result is used.

### 5.1 Three permissive-opponent legs through Z0–Z2

| Leg (protected, 1+ threes) | Opponent, flat index | `log_idx_zone` | Protected ask | Upper-bound effect | Dollars of tickets carrying it |
|---|---|---:|---:|---:|---:|
| Trey Murphy III, BKN at NYK | New York, 1.110 | +0.085 | 0.92 | +1.1 points | $18.85 |
| Fred VanVleet, OKC at HOU | Oklahoma City, 1.116 | +0.087 | 0.92 to 0.93 | +1.2 points | $11.65 |
| Darius Acuff Jr., UTA at SAC | Utah, 1.002 | +0.054 | 0.93 | +0.02 points | $30.07 |

- Z0: tagged HI, action `NONE`. Their anchors are not raised.
- Z2: had any of them been priced at 89c on a 90% wave, the permissive opponent would not have admitted it.
- These are the three players CLA-232 flagged this morning for hypothesis H1 on the plain quote. H1 is scored on the protected ask in the band 0.90 to under 0.93. On the placement quotes Murphy (0.92) is inside the band on all seven of his tickets, VanVleet on one of his four (0.92 once, 0.93 three times), and Acuff (0.93) on none. The H1 log needs one fixed quote time per leg; I suggest the first placement quote.

### 5.2 Stingy-opponent legs through Z3

| Leg (protected, 1+ threes) | Opponent | `log_idx_zone` | Ask | Upper-bound effect | Dollars |
|---|---|---:|---:|---:|---:|
| Daniss Jenkins, POR at DET | Portland | −0.082 | 0.90 | −0.7 points | $52.84 |
| Duncan Robinson, POR at DET | Portland | −0.067 | 0.94 | −0.5 points | $46.95 |
| Brandin Podziemski, MIN at GSW | Minnesota | −0.067 | 0.91 | −0.8 points | $36.06 |
| Luguentz Dort, ATL at SAS | San Antonio | −0.132 | 0.87 | −2.7 points | $7.32 |

- Z3: none is vetoed.
- Dort is the extreme case on the slate. His quote was 84–85c bid, 87c ask, an anchor of about 86c. Applying the full upper bound gives about 83c, under an 85% floor. The measured pass-through is a third of the bound (about −0.9 points, leaving about 85c), and out-of-sample LO legs at 85c+ went 16 of 17. The leg stays, at its market anchor.

### 5.3 The exposure caps on today's most-copied threes leg

Desmond Bane 2+ threes (protected, 90c to 91c ask across placement times, model 0.895) is on 19 of the 28 tickets, worth $55.25, which is 68% of the slate.

- E2 would cap a rung above 1+ at $16.18. The leg is $39.07 over.
- At a fair 91c the leg fails about 1 slate in 11, and when it does it ends 68% of the slate's dollars by itself.
- X1: once the cap binds, the builder offers the next player's 1+ rung. It never offers Bane 3+.
- Bane's player-night (this leg plus his other legs) is on $65.14, so E1 ($32.35) binds as well.

### 5.4 A same-player stack through I1

Ten of today's 28 tickets hold one or two players with both a threes leg and a points leg. For a threes floor at 0.92 and a points floor at 0.90 on one player:

- Treated as independent: 0.92 × 0.90 = 0.828.
- With correlation 0.34: 0.828 + 0.34 × √(0.92 × 0.08 × 0.90 × 0.10) = 0.856.
- The audit counts them as one unit. If the threes floor misses, the points floor misses about one time in three rather than one in twenty.

### 5.5 Ladder arithmetic: what the index could be worth at most

`D27_NBA_YES90_250X`: $3.40 all-in, filled at about 312× after fees, pays $1,060.60 if it wins, 97 legs. It holds 11 YES threes legs: 2 HI, 6 MID, 2 LO, 1 unclassified.

- The two HI and two LO legs cancel. The index moves this ticket's win probability by nothing measurable.
- A ticket deliberately built from HI legs gains, per five such legs at 0.92, a factor of 1.039 at the upper bound and 1.013 at the measured pass-through. On a 1000× ticket that is a change from about 1 in 1,000 to about 1 in 963 at best.
- The out-of-sample replay says even the sign is unreliable (10 of 13). Multiplier efficiency is unchanged by this feature.

### 5.6 The NO ceilings on today's owner-requested wave

The four `D27_NBA_NO90` tickets are labelled by the placer as owner-requested (`owner_requested_no_slip: true`, leg type `owner_requested_high_ceiling_no`). They hold 19 distinct protected threes NO legs: sixteen at 5+, two at 6+, one at 7+, asks 0.90 to 0.95.

- V4 does not fire: BP-59 covers only the plain series.
- V6 tags all 83 distinct player NO legs on the wave for review. That is a label, not a block.
- Zone class of the 19: 4 HI, 11 MID, 3 LO, 1 unclassified. Under Z5 nothing is dropped; a blow-up veto against the four HI legs would have discarded the better group historically (97 legs at 92.8% against 91.7% kept).
- E3: each NO leg is on up to four tickets (the four rungs of the wave), where the gate's default is one per slate. Whether Blaine's request was meant to override that default is not recorded in the files I read.
- History for scale: placed and newly tracked threes NO legs at 90c+ hit 92.0% against 94.0c asks on 314 events.

### 5.7 A Dabble slip

A 16-leg slip at 0.63 per leg wins all 16 about 1 time in 1,600. Three threes legs each against a one-standard-deviation favourable opponent multiply that by 1.13 at the upper bound and 1.04 at the measured pass-through. On 86 graded Dabble threes legs the favourable group hit 66.7% and the unfavourable 64.3%, a gap of 2.4 points with a standard error near 14 (CLA-232 section 7.7). No selection change; the slip stays at exactly 16 legs.

### 5.8 The tagger's output on all 28 tickets

| Measure | Value |
|---|---|
| Tickets / all-in dollars | 28 / $80.88 |
| Ticket-legs / distinct legs / player-night units | 2,085 / 459 / 270 |
| Standing blocks (V3, V4, V5) | 0 |
| Tickets with a review tag (V6) | 4, the owner-requested NO wave |
| YES threes ticket-legs by class | MID 172, HI 69, LO 56, unclassified 8 |
| Distinct YES threes legs by class | MID 24, HI 9, LO 6, unclassified 1 |
| Most YES threes legs against one defence on a ticket | 3 (on 9 tickets) |
| Tickets holding a 2+ threes rung | 19 (Bane on 19, LaMelo Ball on 2) |
| Tickets with a same-player threes + points stack | 10 |
| Tickets with two threes rungs on one player | 0 |
| Units above the 40% shadow cap | 66 of 270 |
| Expected misses per ticket at the anchor | 4.5 to 11.3, median 6.8 |
| Legs whose zone row did not join | 11 ticket-legs, one player (Isaiah Joe; ticker prefix mismatch) |

Two things in that table are outside this topic and worth Blaine's attention. First, every ticket's recorded pre-bet audit verdict is `BLOCK`, the always-block fault already described in CLA-297. Second, every ticket expects at least 4.5 misses at the market anchor; CLA-296 reported that none of 169 earlier tickets with four or more expected misses came back clean. I did not re-verify either earlier report.

## 6. Prototype

`CLA-327_scripts/leg_rules_cla327.py` (355 lines, standard library only). It was executed: 23 of 23 unit tests pass, and it processed today's 28 tickets.

```python
ZONE_CUT, ZONE_WEIGHT = 0.03, 0.0        # Z0: label only
PHI_SAME_PLAYER = 0.34                   # I1
CAP_UNIT_SHARE, CAP_TIGHT_RUNG_SHARE = 0.40, 0.20   # E1, E2 (shadow)

def mid_of(leg):                         # T2: the anchor
    a, b = leg.get("side_ask"), leg.get("side_bid")
    if a is None: return None
    return round((a + b) / 2, 4) if b is not None and 0 < a - b < 0.05 else round(a - 0.01, 4)

def feature_ok(row, slate_date):         # Z1, V1, V2
    if not row: return False, "NO_ROW"
    if row.get("status") not in ("OK", "OK_STALE"): return False, row.get("status")
    if any(p in k.lower() for k in row["features"] for p in ("acc", "pct", "makes_allowed")):
        return False, "BANNED_ACCURACY_FIELD"
    if row["feature_max_game_date"] >= slate_date: return False, "FEATURE_NOT_ASOF"
    return True, "OK"

def standing_checks(leg):                # V3-V6
    out = []
    if is_player_prop(s) and side == "yes" and not s.endswith("PROT"): out.append("YES_PROP_NOT_PROT_BLOCK")
    if s == "KXNBA3PT" and side == "no" and ask >= 0.80: out.append("BP59_PLAIN_3PT_NO_BLOCK")
    if is_player_prop(s) and side == "no": out.append("PLAYER_NO_CEILING_REVIEW")
    return out

def joint_hit(p1, p2, phi):              # I1
    return min(p1 * p2 + phi * math.sqrt(p1*(1-p1)*p2*(1-p2)), min(p1, p2))

def next_leg_switch_player(cands, capped_units, held_units):   # X1
    pool = [c for c in cands if c["rung_rank"] == 1
            and c["unit"] not in capped_units and c["unit"] not in held_units]
    return max(pool, key=lambda c: c["p_anchor"]) if pool else None
```

The excerpt is abridged; the file is the reference. `audit_ticket` returns one row per leg and one per ticket, `wave_exposure` returns the dollar rows, and `validate` refuses any row with an action, a probability adjustment or a stake change.

The zone feed itself comes from `CLA-232_scripts/zone3_allowance.py`. Run in this session for the first time: `--selftest` matched all three stages and `test_zone3_allowance` passed 28 of 28. I did not run it end to end on the real summaries, so its row-for-row match with the jq feed on a real slate is still open.

## 7. Shadow-output schema (`cla327.nba05.rules.v1`)

Suggested production path `research/shadow/nba05_rules/<slate>_{legs,tickets,exposure}.jsonl` (nothing was created there). Today's files are in `CLA-327_scripts/`.

**Leg row** (one per ticket-leg):

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `slate_date`, `ticket_tag`, `ticker`, `side`, `series` | string | Identity |
| `leg_class` | string | `threes_yes_floor`, `threes_no_ceiling`, `points_yes_floor`, `points_no_ceiling`, `total_yes`, `total_no`, `other` |
| `rung` | number | Rung from the ticker |
| `unit` | string | Game key and player: the player-night unit (I1) |
| `side_ask`, `side_bid`, `p_anchor` | number | Quote at placement and the anchor (T2) |
| `is_prot` | bool | On a `*PROT` series |
| `standing` | array | V3–V6 codes |
| `notes` | array | `TIGHT_RUNG_YES_THREES` (T3) |
| `zone_status` | string | `OK`, `NO_ROW`, `THIN_SAMPLE`, `NO_HISTORY`, `FEATURE_NOT_ASOF`, `BANNED_ACCURACY_FIELD` (Z1) |
| `zone_class`, `log_idx_zone`, `idx_flat`, `opponent` | | Class label and index |
| `zone_favourable` | bool or null | HI for a YES leg, LO for a NO leg; null for MID |
| `ub_dp_pp` | number or null | Upper-bound effect in points, 1+ threes floors only |
| `h1_player`, `data_flags` | | Carried from the feed |
| `zone_weight`, `zone_action`, `p_adjust_pp`, `promoted`, `gate_decision_changed`, `max_stake_change_usd` | 0.0, `"NONE"`, 0.0, false, false, 0.0 | Constant while in shadow |
| `result` | null | Filled at settlement by the post-mortem |

**Ticket row** (`row_type: "ticket"`): `tag`, `stake_usd`, `target_multiple`, `n_legs`, `n_units`, `expected_misses_at_anchor`, `threes_by_class`, `max_yes_threes_vs_one_defence`, `same_player_stacks`, `same_player_two_threes_rungs`, `tight_rung_yes_threes`, `threes_no_ceilings`, `standing_blocks`, `standing_reviews`, `info`, `zone_action` (`"NONE"`), `verdict_changed_by_zone` (false), `max_stake_change_usd` (0.0).

**Exposure rows**: `row_type: "unit_exposure"` with `unit`, `tickets`, `dollars`, `share_of_slate`, `cap_share`, `over_shadow_cap`; and `row_type: "threes_leg_exposure"` with `ticker`, `side`, `leg_class`, `rung`, `zone_class`, `opponent`, `side_ask`, `dollars`, `share_of_slate`, `tight_rung`, `over_shadow_cap`. Both carry `action: "NONE"`.

## 8. Pre-bet audit and post-mortem use

Pre-bet, per ticket, one block of lines:

1. Standing blocks and review tags (V3–V6).
2. Units, same-player stacks, and the joint probability for each stack (I1).
3. Threes legs by zone class with the upper-bound effect, labelled "information only" (Z0).
4. Tight rungs and their dollar share; units over the shadow caps (E1, E2), labelled "policy not adopted" until Blaine decides.
5. Feed-quality flags (stale or incomplete opponent window). These describe the feed, not the bet.

The audit must not pass or fail a ticket on the zone class.

Post-mortem:

- Fill `result` on leg rows; keep running hit-minus-anchor by zone class, by rung (1+ against 2+), and for same-player stacks.
- Count H1 flagged legs and misses on the protected ask, and H3 legs (section 10).
- Record for each lost ticket how many of its misses came from one unit, and what share of the slate's dollars each missed unit ended. That is the measurement the exposure caps need.
- Do not attribute a miss to the opponent's allowance while the feature is unpromoted.

## 9. Backtest summary

| Question | Sample | Hit rate | Calibration (hit − ask) | Brier vs ask | Answer |
|---|---|---|---|---|---|
| Keep only HI YES threes at 90c+? | 45 out-of-sample events, 4 dates | Kept 0.769 (13), discarded 0.875 (32) | −0.155 / −0.050 | 0.194 / 0.109 | No |
| Veto LO YES threes at 90c+? | same | Kept 0.821 (39), discarded 1.000 (6) | −0.104 / +0.077 | 0.153 / 0.006 | No |
| Learned class veto, YES threes 90c+? | 167 tracked legs, 16 dates | Kept 0.914 (151), vetoed 0.938 (16) | −0.001 / +0.020 | 0.0795 / 0.0596 | No |
| Blow-up veto on NO threes vs HI? | 314 events, 13 dates | Kept 0.917 (217), discarded 0.928 (97) | −0.025 / −0.009 | 0.0766 / 0.0664 | No |
| Are protected threes floors priced right? | 105 placed contracts | 0.876 | +0.007 (0.033) | 0.1031 | Yes, overall |
| Is the 2+ rung worse? | 14 placed protected | 0.714 against 0.841 ask | −0.126 (0.121) | 0.2076 | Unknown; watch (H3) |
| Do same-defence floors miss together? | 828 teammate pairs, 206 games | Both hit 0.772 against 0.771 | correlation +0.008 (0.031) | | No |
| Do same-player threes and points floors miss together? | 702 player-games | Both hit 0.835 against 0.804 | correlation +0.34 | | Yes |

## 10. Promotion criteria

Nothing is promoted. A forward t-statistic of 3.0 or more, Blaine's sign-off, single-contract paper testing first and one untouched holdout apply to every row below, as the standing orders require.

| Item | Rule fixed now | Pass mark on games dated Dec 27 or later | Stop rule |
|---|---|---|---|
| Z0–Z5 (zero weight) | Stays until H1 or the general bar in CLA-232 section 9 is met | H1: 150+ flagged legs on 25+ dates with at most 6 misses, scored on the protected ask (chance of passing by luck at fair prices: 1.6%). General: 600+ settled legs at 90c+, Brier change of −0.0005 or better and more than 2 standard errors below zero, class gap of 2+ points at clustered z ≥ 2.5, same sign in both halves and three ask bands | Close H1 at its 7th flagged miss. Close NBA-05 if the gap is under 1 point after 600 legs |
| I1 (player-night unit, correlation 0.34) | Counting and joint-probability rule in the audit | Confirm on real legs: 150+ placed same-player threes + points pairs with the correlation's 95% lower bound above 0.10 | Lower the constant to the measured value if it settles below 0.20 |
| I2 (no per-defence cap) | No cap; information line at 4+ | Stays unless 2,000+ real or synthetic teammate pairs show a correlation of 0.06 or more at 2 standard errors | Re-open then |
| H3 (new): 2+ and higher protected YES threes rungs under-hit their anchor | Log every such leg with its anchor | 60+ settled legs. If hit − anchor is −5 points or worse at z ≤ −2, propose barring rungs above 1+ under 93c. If within ±3 points, drop the tag | Decide at 60 legs either way |
| E1, E2 (dollar caps) | Shadow flags only | A policy choice for Blaine, not a statistical test. Supporting replay over 20+ slates: share of slate dollars ended by the single worst unit, and share of slates with at least one ticket at one miss or fewer, capped against uncapped. Any claim that caps improve return needs the forward t of 3.0 | Drop the caps if the capped allocation cannot fill tickets on 3 of 20 slates |
| X1 (switch player) | Already the standing rule | None needed | None |

Data preconditions before any count is trusted:

1. The summary folder is backfilled so no team has more than 2 scheduled games missing (CLA-232 found 122 of 466 missing).
2. `zone3_allowance.py` reproduces the jq feed row for row on one real slate.
3. The protected quote is logged for every flagged leg. Today's ticket records supplied it for the 40 placed threes legs; unplaced legs still have none.

## 11. What was verified, what was not, and limits

Verified in this session:

- Every number in sections 3, 5, 8 and 9 was printed by the saved scripts; outputs are in `CLA-327_scripts/out_*.txt`.
- `zone3_allowance.py --selftest` (three stages match, validator clean) and its 28 unit tests; `leg_rules_cla327.py` and its 23 unit tests.
- Code references: `preplacement_gate.py` had 4,219 lines and `fast_parlay_placer.py` 1,116 lines when read between 3:47 and 4:02 PM PT. Other agents edit these files during the day, so line numbers may drift.

Not verified, or assumed:

- I did not rebuild the as-of features; I relied on CLA-232's parity check (3,965 of 3,965 rows).
- I did not trace whether the fast placer's live path enforces the gate's per-slate NO-leg cap, or where the NCAAB exclusion sits in code.
- CLA-296, CLA-297 and CLA-305 are quoted from their reports and my notes, not re-run.
- I do not know whether Blaine's NO-wave request was meant to set aside the standing line on player NO ceilings or the one-ticket default. The files show only that the placer labelled the wave owner-requested.

Limits:

- One partial season, 344 of 466 games on disk. The out-of-sample YES pools cover three or four dates and 45 to 99 events. They are enough to reject a selection rule, not to measure a true effect.
- The independence results come from synthetic floors built on box scores, not from Kalshi legs, and the points floor in the same-player test is a synthetic rung. The ledger check on real tickets (94 pairs) agrees but repeats legs across tickets.
- Placed contracts are a selected sample with no bid on record, so wide quotes cannot be filtered out of them.
- The exposure caps are proposed from one slate's composition. I did not replay tickets under the caps.
- Today's shadow rows were written about 4:00 PM PT, after the early games had tipped. They are a deterministic function of the 6:23 AM feed and the placement records and contain nothing from the games, but they are not a time-sealed forecast.
- Three shell commands were refused by the session's permission rules (two inline Python blocks containing comment lines and one multi-part grep). Each was re-run as a saved script or through the search tool; nothing was skipped.
- The topic has no tested counterpart in NFL, NHL, NCAAB, NCAAF or MLB. NCAAB legs are excluded from live tickets in any case.

## 12. Files

All under `research/claude_architect/reports/CLA-327_scripts/`:

| File | Content |
|---|---|
| `analysis_cla327.py` | Parts A (rule replay, blocks, learned veto, calibration), B (independence), C (ledger composition) |
| `splits_and_today_cla327.py` | Parts D (band, rung and player splits) and E (today's ticket composition, pre-bet fields only) |
| `leg_rules_cla327.py`, `test_leg_rules_cla327.py` | Rule module `cla327.nba05.rules.v1` and its 23 tests |
| `summarise_shadow_cla327.py`, `peek_no_leg_fields.py`, `check_report_figures.py` | Shadow-output summary and worked-example arithmetic; label check on one NO leg; spot checks of quoted figures |
| `out_part_a.txt` … `out_part_e.txt`, `out_summary.txt` | Printed outputs behind every table |
| `shadow_legs_cla327_2026-12-27.jsonl` | 2,085 leg rows |
| `shadow_tickets_cla327_2026-12-27.jsonl` | 28 ticket rows |
| `shadow_exposure_cla327_2026-12-27.jsonl` | 329 exposure rows (270 units, 59 threes legs) |

Run order: `python3 -B analysis_cla327.py`, `python3 -B splits_and_today_cla327.py`, `python3 -B test_leg_rules_cla327.py`, then `leg_rules_cla327.py --shadow … --tickets … --slate … --out-legs … --out-tickets … --out-exposure …`, then `summarise_shadow_cla327.py`.

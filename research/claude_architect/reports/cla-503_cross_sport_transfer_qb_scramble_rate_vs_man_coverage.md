# CLA-503: Cross-sport transfer of "QB scramble rate vs man coverage"

Claude Architect, Worker 2. Written 2026-12-27 23:56 PT to 2026-12-28 about 00:45 PT. Research only. I opened no SQLite database, edited no production file, placed no order, sent no RFQ, restarted no daemon, ran no git command and printed no secret. No result for a game dated December 27, 2026 PT or later was used. The latest inputs are NBA Dec 25, NCAAB Dec 23, NHL Dec 21 and NCAAF Dec 26 (a 4:30 PM PT kickoff stamped `2026-12-27T00:30Z`). Catalog row NFL-06 is at `research/discovery/niche_micro_stats_catalog.md:44`. This is the fifth brief on the stat, after CLA-132 (validation, rejected), CLA-222 (shadow prototype), CLA-317 (leg-selection rules) and CLA-411 (post-mortem). It is the first brief to take the idea outside the NFL.

Evidence labels: **[M]** measured in this run (programs in §11), **[C]** cited from an earlier report, **[P]** proposed and not tested, **[H]** hypothesis.

Runner note: `python3` and `duckdb` are refused in this runner, so every number below comes from inline `jq` (OLS fits with game- or date-clustered sandwich errors, walk-forward splits). The Python in §7 is a specification and was never run.

---

## 1. Executive summary

1. **The idea does not transfer as a leg-probability edge in any of the six sports.** The NFL original is already dead: across 427 team-games with true 2026 labels, the scramble × man interaction is −0.012 per SD (z −0.35) [C, CLA-411]. I built the closest analog in NBA, NCAAB, NHL and NCAAF and tested it on data available before each game. Against the price each leg actually trades at (the Kalshi mid, the DraftKings close, or the production SOG model), every interaction is null. The largest is |z| = 1.42 against a market price, and none comes near the multiple-testing bar of z 3.3 for this brief's 59 looks.
2. **The process often transfers, but the price already includes it.** A player's improvisation rate interacting with how open the defence leaves the lanes does move raw counts [M]:
   - NBA: own drives × opponent drives allowed moves points by +0.29 per SD² against an as-of mean (z 2.44).
   - NCAAB: own free-throw rate × opponent free-throw rate allowed moves realised FT rate (z 3.02).
   - NHL: own rush-shot share × opponent rush shots allowed moves SOG by +0.036 per SD² against the production model (z 2.78 pooled, but z 1.19 in the later half).

   Against the Kalshi mid the NBA interaction is +0.014 (z 1.31) on all points legs and **−0.033 (z −1.42) on 85%+ legs, the opposite sign**. A walk-forward tilt changes Brier only in the fourth decimal in every sport (§4).
3. **Structural reason for the failure: the defensive half of the interaction does not persist** [M]. Correlation between a defence's as-of allowance and its next game's allowance:

   | Sport | Defence allowance measure | r with next game |
   |---|---|---:|
   | NFL | Scrambles allowed | 0.02 [C] |
   | NHL | Rush shots allowed | 0.008 [M] |
   | NBA | Drives allowed | 0.12 [M] |
   | NBA | Rim share allowed | 0.24 [M] |
   | NCAAB | FT rate allowed | persists (main effect z 12) [M], yet the interaction is null against the close |

   The player half persists in every sport: QB scramble rate 0.47 in the NFL [C], non-sack QB rushing 0.48 in NCAAF [M]. Player rates are already in every price.
4. **One new and useful NCAAF fact (an audit trap, not an edge)** [M]. College box scores count sacks as QB rushing. Across 628 QB-games, sacks removed 7,265 yards (11.6 a game) from the main passer's box rushing. Box QB rushing is 15,914 yards against 23,179 non-sack yards. 22.5% of QB-games lose 20+ yards to sacks, and a 40+ rung clears 35.8% of the time on non-sack yards against 27.4% on box yards. Any future NCAAF QB-rushing leg or model must state which definition settles the market. ESPN college play text never uses the word "scramble" (0 plays in 314 games), so college scrambles cannot be labelled.
5. **The NFL booster lead does not replicate in college.** CLA-317 found that NFL games with two top-third scramblers land within 14 of the closing total 80.7% of the time against a 73.9% base [C]. NCAAF games with two top-third mobile QBs land within 14 points 63.2% of the time against 67.1% for all games (19 of 161 games). This is the wrong sign, though underpowered. NCAAB: games in the top third of the summed interaction show over-15 tails at 18.2% against a 16.9% base (412 games), z about 0.7 [M].
6. **Recommendation:** adopt nothing. `p_shift = 0` in every sport. Keep one shadow field per sport (§8, schema `cla503.xsport_lane_interaction.v1`) only as a post-mortem tag, plus the NCAAF sack-definition lint (A3). MLB's analog (batter chase × pitcher zone) has already had four null briefs on the 2026 legs (CLA-256, 351, 445 and the validation brief). I did not retest it: that season is spent, and 2027 is the holdout. Standing rules are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, switch players rather than drop to a tighter rung when the safer rung is capped, no NCAAB legs on live tickets, stakes in dollars.

### Verdict by sport

| Sport | Analog (player skill × defensive allowance) | Data on disk | Process effect [M] | Against price [M] | Walk-forward Brier | Verdict |
|---|---|---|---|---|---|---|
| NFL | QB scramble rate × opponent man share (original) | 2023–25 man labels, 2026 true `qb_scramble` | Man +0.045 scrambles/SD (z 0.62) [C] | Ladder Brier 0.1297→0.1300 [C]; FBQ 138 tests 0 pass [C] | Worse [C] | **Dead** (5th brief) |
| NCAAF | Non-sack QB rushing × opponent | 314 ESPN summaries, Oct–Dec 26 | Persistence r 0.48 | No player props listed; totals only: 63.2% vs 67.1% within 14 (n 19) | n/a | **Untestable for props; booster lead fails** |
| NBA | Drives/rim attempts per 36 × opponent drives/rim share allowed | 344 games of play-by-play, 2,553 Kalshi points legs | +0.29 pts/SD² (z 2.44) | +0.014 (z 1.31); at 85%+ −0.033 (z −1.42) | 0.1386 → 0.1385–0.1390 | **Priced** |
| NCAAB | Team FT rate × opponent FT rate allowed; zone proxy (opp 3PA rate) | 1,232 lined games with as-of four factors | FTr interaction z 3.02 | Team points vs close +0.27 (z 1.22); zone proxy z 0.83 | n/a (tails flat) | **Priced; NCAAB excluded live anyway** |
| NHL | Rush-shot share × opponent rush shots allowed | 600 games of play-by-play, production v3 SOG pmf | +0.036 SOG/SD² vs prod (z 2.78; late half z 1.19) | Floor 2+ at 70%+: +0.0002 (z 0.01) | 0.1834 → 0.1832 / 0.1839 | **Noise (defence r 0.008)** |
| MLB | Batter chase × pitcher out-of-zone (closest analog) | 2026 strikeout legs; one pitch-level day | Four prior briefs null [C] | Mid calibrated per cent [C] | [C] null | **Do not retest until 2027** |

---

## 2. The mechanism, and the three conditions it needs to transfer

In man coverage, defenders turn their backs to the quarterback to follow receivers. That vacates rushing lanes, so a quarterback who already likes to scramble should run more, and his rushing floor (or right tail) should be more likely to hit. Generalised, the idea is: **a player's improvisation skill × the defence's tendency to leave the space that skill exploits → a shift in the player's count stat.**

To beat a price, the idea needs all three of these:

- **C1. The player rate persists** (otherwise there is nothing to condition on). It holds everywhere: NFL scramble rate r 0.47 [C], NCAAF non-sack QB rushing r 0.48 [M], NBA drive rates (as-of per-36 rates built by CLA-067) [C]. But the price already uses the player's own rate, so C1 alone adds nothing.
- **C2. The defensive tendency persists at game level.** This is the weak link. NFL defence scramble allowance r 0.02 [C]. NFL man share persists year to year (0.48 [C]), but the outcome it is meant to produce does not. NHL rush shots allowed r 0.008 [M]. NBA drives allowed r 0.12 and rim share allowed r 0.24 [M]. Only NCAAB FT rate allowed persists strongly (main effect z 12.1 on realised FT rate) [M].
- **C3. The interaction moves the outcome more than the price already does.** This fails in every sport where a price exists (§3, §4).

Where C2 fails (NFL, NHL), any interaction that shows up is noise or a proxy for something else, such as pace or which players face which defences (CLA-411 showed the NFL raw gap came from *which* quarterbacks face man-heavy defences). Where C2 holds (NBA rim share, NCAAB FT rate), the market prices it. The idea's opening is the gap between those two cases, and on current data that gap is empty.

---

## 3. Sport by sport

### 3.1 NFL: the original [C]

- **Data:** nflverse `qb_scramble` flags (2026 play-by-play in `data/_guardian_backfill/2026-12-26/nfl/`). Man/zone labels for 2023–2025 were decoded from participation parquet (`CLA-317_scripts/man_def_game.jsonl`, 1,710 game × offence rows). No 2026 labels exist: the 2026 participation file returned 404.
- **Measured before:**

  | Check | Result |
  |---|---|
  | Man-heavy opponent, scrambles (2026 true labels) | +0.045 per SD (z 0.62) |
  | Interaction with QB scramble rate | −0.012 (z −0.35) |
  | High scramblers vs expectation | 0.99 against man-heavy, 0.98 against zone-heavy |
  | QB rushing ladder Brier with the feature | 0.1297 → 0.1300 (worse) |
  | Earlier Freebuff study with true labels | +0.015 ± 0.027 against closing prices; 0 of 138 tests passed |

- **What actually matters for NFL QB legs** [C, CLA-411]: 90–100% of overs on a QB rushing rung came from scramble yards, so ceiling risk is scramble *variance*, and coverage does not predict it. QB passing legs fail through stacking (one QB's passing leg plus his own receivers' floors: 62.0% hit against an 84.8% ask, game-clustered z −2.15) and through price and timing, not through scrambles.
- **Expected effect on leg hit probability:** 0 pp. Test plan: none new. The 2027 regular season is the next independent sample. Rerun CLA-411's p13 forward check on true 2027 labels once a 2026 man-label source exists.

### 3.2 NCAAF: same mechanism, college data [M]

- **Analog:** identical (QB scramble × man coverage). College has no man/zone labels, and ESPN college play text never says "scramble" (0 of 314 games; `nscr` field, §11 P9). Sacks are labelled ("#17 B.Brown sacked for loss of 9 yards").
- **Data:** `data/raw/cfb/summary/*[0-9].json`, 314 summaries from Oct 2026 to Dec 26 with box scores and play text. `data/raw/cfb/games.jsonl` holds DraftKings closing totals (`odds[0].overUnder`).
- **Sack definition trap (new):**

  | Quantity (main passer, 628 QB-games) | Value |
  |---|---:|
  | Box rush carries / yards | 5,411 / 15,914 |
  | Sacks attributed (by `F.Surname sacked` text) / of all sack plays | 1,102 / 1,315 |
  | Sack yards removed | 7,265 (11.6 a game) |
  | Non-sack carries / yards | 4,309 / 23,179 |
  | QB-games losing 10+ / 20+ yards to sacks | 48.4% / 22.5% |
  | 40+ rung cleared: non-sack vs box | 35.8% vs 27.4% |

  NCAA statistics count sacks as rushing, and the NFL does not. A model trained on NFL rushing (CLA-132's ladder) and applied to college box rushing would overstate college QB rushing floors. A 40+ rung is cleared on box yards 8.4 points less often than on non-sack yards. Kalshi has listed no NCAAF player props in our ledger [C, CLA-411], so this is a lint for later, not a current loss.
- **Persistence:** a QB's as-of mean of non-sack rushing yards (2+ earlier games) correlates 0.477 with his next game (347 rows), the same as the NFL (0.47).
- **Booster transfer (CLA-317 lead, "two mobile QBs → total lands close"):** 161 games had both QBs with 2+ prior games. Two top-third mobile QBs (as-of non-sack mean ≥ 43 yards) landed within 14 of the close 63.2% of the time (19 games) against 67.1% for all games and 65.0% for two bottom-third QBs. Mean miss from the total: 12.0 against 11.4. The NFL sign (+6.8) does not appear. With 19 games the standard error is about 11 points, so this cannot reject the NFL lead, but it gives it no support.
- **Expected effect:** 0 pp on totals. Player props: unknown and not listed. **Test plan:** when Kalshi lists NCAAF QB rushing, (1) read the settlement source to learn whether sacks count; (2) build the floor model on the settling definition; (3) rerun the dispersion cell on the 2027 regular season, needing at least 150 two-mobile games before it is read.

### 3.3 NBA: drives and rim pressure × opponent lane allowance [M]

- **Analog:** "Man coverage vacates lanes" becomes "this defence allows drives / rim attempts". The player skill is drives per 36 minutes (`drive36`) or rim attempts per 36 (`rim36`), from CLA-067 strictly prior-game features. The defensive allowance is the opponent's mean drives allowed per game, or its rim-attempt share of opponent FGA, over its games on earlier dates (5 or more required).
- **Data:** `CLA-067_scripts/pg.jsonl` (344 games of 2026-27 play-by-play; drives `drv`, rim attempts `rim`, team FGA `pfga`) and `feat.jsonl` (2,927 player-game rows with as-of mean `mu.pts`). Real legs: `CLA-053_scripts/nba_panel_box.jsonl`, Kalshi player points legs Dec 3–25 with bid, ask and result. The join on `gid` + letters-only name gave 2,553 legs (897 YES, 88 games, 15 dates).
- **Process (points minus as-of mean, players with mu ≥ 8, date-clustered):**

  | Spec | n | Own | Opponent | **Interaction** |
  |---|---:|---:|---:|---:|
  | Rim, all | 2,558 | +0.16 (z 1.28) | +0.48 (z 4.65) | **+0.14 (z 1.00)** |
  | Rim, Nov | 983 | +0.23 | +0.65 (z 3.56) | +0.34 (z 1.63) |
  | Rim, Dec | 1,575 | +0.10 | +0.35 (z 3.14) | −0.01 (z −0.04) |
  | Drive, all | 2,558 | +0.46 (z 3.62) | +0.23 (z 2.18) | **+0.29 (z 2.44)** |
  | Drive, Nov | 983 | +0.82 | +0.40 | +0.20 (z 1.14) |
  | Drive, Dec | 1,575 | +0.21 | +0.08 | +0.38 (z 2.73) |

  The as-of mean ignores the opponent, so a defence main effect is expected, and the market prices that. The drive interaction is the true analog. It is positive in both halves, but at 0.29 points per SD² it is about a quarter of a point.
- **Against the Kalshi mid (over-side orientation: y = 1 if the stat went over the rung, p = mid of the over side; game-clustered):**

  | Subset | n | Interaction coef (pp of probability per SD²) | z |
  |---|---:|---:|---:|
  | All points legs, rim | 2,553 | +0.05 | 0.06 |
  | All points legs, drive | 2,553 | +1.42 | 1.31 |
  | YES legs only, drive | 897 | +0.38 | 0.24 |
  | Over side at 85%+, rim | 242 | −2.58 | −1.42 |
  | Over side at 85%+, drive | 242 | −3.34 | −1.42 |

- **Cells at 85%+ (all of them YES floors):** all 242 hit 90.9% against an 88.9% mid (+2.0 ± 1.8). Drive HH (both in the top third, z > 0.43) hit 92.5% against 88.8% (40 legs, 29 games, +3.7 ± 4.1), and drive LL hit 93.3% against 87.4% (15 legs). Rim HH hit 86.4% against 89.1% (44 legs, −2.8 ± 5.2). Opposite signs across two near-identical definitions are what noise looks like. NO ceilings priced at 85%+ (over side ≤ 15%): 9.3% overs against 9.4% priced (787); drive HH 9.4% against 10.2% (53). Right tail (over side < 40%): 16.6% against 16.9% (1,608); drive HH 18.2% against 19.0% (143); rim HH 14.1% against 17.5% (198).
- **Walk-forward (fit Dec 3–14, 1,400 legs; test Dec 15–25, 1,153 legs):** Brier mid 0.1386; drive tilt 0.1388 (intercept and slope) or 0.1385 (slope only); rim tilt 0.1390. At 85%+ (111 test legs; hit 91.9% against 89.3% mid): mid 0.0769, drive 0.0769, rim 0.0767. The differences are about 0.0002.
- **Expected effect on leg hit probability:** 0 pp for Protected star floors. This agrees with CLA-329 and CLA-330: self-creation tier is null, and the mid beats class rates [C]. **Test plan:** none for live use. If a 2026-27 tracking feed (`nba_api` drives) arrives, rerun the drive spec against the mid on the remaining 2026-27 slates as a sealed forward test, with one pre-registered cell (drive HH at 85%+), and read it only at 300+ legs.

### 3.4 NCAAB: drive pressure × lane allowance, and the zone proxy [M]

- **Analog:** college is the only core sport where zone defence is common. Player-level labels are not on disk, so I used team-level proxies from CLA-061's leak-free as-of four factors (`CLA-061_scripts/feat.jsonl`; `F` = favourite, `D` = underdog). Drive pressure is own FT rate (`ftr`). Man-like lane allowance is the opponent's FT rate allowed (`dftr`). The zone proxy is the opponent's 3PA rate allowed (`d3`), since zones concede threes. Both teams needed 5 or more prior games: 1,232 games, 2,464 team rows (game-clustered).
- **Process:** realised FT rate on own z, opponent z and the product: 0.037, 0.037, **0.008 (z 3.02)**. So the interaction is real at process level.
- **Against the DraftKings close (team points minus implied team total `(ou ± sp)/2`):**

  | Spec | n | Own | Opp | Interaction |
  |---|---:|---:|---:|---:|
  | FTr × opp FTr allowed | 2,464 | +0.20 (z 0.93) | +0.38 (z 1.81) | **+0.27 (z 1.22)** |
  | FTr × opp 3PA rate allowed (zone proxy) | 2,464 | +0.19 | −0.27 | +0.18 (z 0.83) |
  | FTr spec, before Dec 15 | 1,718 | | | +0.07 (z 0.29) |
  | FTr spec, Dec 15 on | 746 | | | +0.50 (z 1.24) |

- **Tail-total boosters (|total − close| ≥ 15):** base 16.9% over and 18.6% under (1,234 games, total residual SD 16.6). The top third of the summed game interaction: 18.2% over and 17.7% under (412). Any side HH: 16.9% and 16.9% (237). These are flat.
- **Expected effect:** 0 pp. NCAAB is excluded from live tickets and is research only. **Test plan:** none. CLA-162, 163, 164, 252 and 254 have already closed the NCAAB tempo, possession and suppression families [C].

### 3.5 NHL: rush shots × rush shots allowed [M]

- **Analog:** "man coverage vacates space" becomes "this team gives up odd-man rushes". The player skill is the share of his shots on goal that come off the rush. A rush shot here is a shot on goal or goal in regulation whose previous logged event is in the same period, at most 4 seconds earlier, and in the shooting team's neutral or defensive zone (zone codes are from the event owner's view, so an opponent's event counts in `N`/`O`). The defensive allowance is the opponent's rush SOG allowed per game over 8 or more earlier games. The baseline is the production v3 SOG pmf (`CLA-068_scripts/joined.jsonl`).
- **Data:** `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json`, 600 games to Dec 21. Rush shots are 1,583 of 32,425 SOG (4.9%). That is below public rush shares (roughly 10–15% of unblocked attempts) because NHL feeds log few neutral-zone events, so this definition captures only the clearest rushes. Panel: 9,746 player-games (player with 15+ prior SOG, opponent with 8+ prior games), 49 dates.
- **Persistence (C2):** a team's as-of rush SOG allowed against its next game's rush SOG allowed: **r 0.008** (944 team-games). The defensive half has no signal.
- **Fits (date-clustered):**

  | Outcome vs production | n | Interaction | z |
  |---|---:|---:|---:|
  | SOG − production mean, all | 9,746 | +0.036 | 2.78 |
  | Same, before Nov 20 / from Nov 20 | 3,939 / 5,807 | +0.045 / +0.024 | 2.63 / 1.19 |
  | 2+ SOG floor where production p ≥ 0.70 | 863 | +0.0002 | 0.01 |
  | 4+ SOG right tail (all) | 9,746 | +0.0051 | 2.43 |

- **Walk-forward (fit to Nov 19, test Nov 20–Dec 21):**

  | Market | Test rows | Hit | Production | Brier production | Brier slope-only | Brier full |
  |---|---:|---:|---:|---:|---:|---:|
  | 2+ floors at 70%+ | 434 | 75.8% | 76.5% | 0.1834 | 0.1832 | 0.1839 |
  | 4+ tail | 5,807 | 10.8% | 10.3% | 0.0896 | 0.0896 | — |

- **Reading:** a small pooled interaction that halves out of sample, rests on a defensive factor with no persistence, and does nothing for floors. It is not an edge. Its size is +0.036 SOG per SD², which is under 1 pp on a 2+ floor. **Expected effect:** 0 pp. **Test plan:** none for floors. As a right-tail curiosity, register "rush-share top third vs rush-allowed top third, 4+ SOG" as one sealed cell for the post-Dec 21 games once their play-by-play lands. Read it only at 2,000+ player-games, and only against the Kalshi mid, not the production pmf.

### 3.6 MLB: chase × zone, already spent [C]

- **Analog:** a hitter's chase rate (swings at pitches outside the zone) × a pitcher's out-of-zone rate is the closest "skill × scheme" matchup. Stolen bases × battery control is a second analog, but no SB markets are in our ledger, and the pitch-level data on disk covers one day (`research/mlb_specialist/samples/sc.csv`).
- **Prior evidence:** four briefs on 2026 strikeout legs (CLA-256 prototype, CLA-351 rules, CLA-445 post-mortem and the validation brief) are null. The chase tag's sign flips by half-season. The mid is calibrated in every cent from 90 to 97 (largest gap 2.4 points). Opposing starters' floors are independent (+0.015).
- **Decision:** not retested. The 2026 MLB legs are spent as evidence and 2027 is the holdout. **Test plan:** when 2027 multi-season pitch-level rows are on disk, run one pre-registered interaction (lineup as-of chase × starter as-of out-of-zone share) on strikeout floors at 90c+ against the mid, with promotion per §9.

---

## 4. Impact on winning each parlay leg

| Leg class | Effect of this idea | Evidence | Action |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | 0 pp. NBA 85%+ interaction is negative against the mid (z −1.42); NFL QB rushing floors at 90%+ are three players and calibrated [C] | §3.3, [C] CLA-132 | None. Rank by mid; keep the 96c+ `*PROT` YES rule [C] |
| Right-tail breakouts | NBA tail cells −0.8 (drive HH) and −3.4 (rim HH) against the mid; NHL 4+ tail flat in walk-forward Brier; NFL 40+ rungs over-rated by the ladder regardless of matchup [C] | §3.3, §3.5 | None |
| Independent extreme tail-total / spread boosters | NCAAB top-third interaction over-15 at 18.2% against 16.9%; NCAAF two-mobile within-14 at 63.2% against 67.1%; NFL H2 lead +6.8 within 14 [C], not replicated | §3.2, §3.4 | Keep the NFL H2 cell as one sealed forward test (2027); add nothing to the booster engine |
| NO ceilings | NBA ceilings at 85%+ priced (9.3% vs 9.4%); NFL man-heavy NO-ceiling veto failed forward [C, CLA-411] | §3.3 | None |
| Dabble 16-leg accuracy | No leg-level improvement, so slip accuracy cannot improve. Six QB rushing-TD Less legs went 5 of 6 [C] | [C] CLA-411 | None. Slips stay at exactly 16 |
| Combo multiplier efficiency | A zero-edge tag cannot raise expected payout per dollar. The documented costs are leg reuse and same-QB stacking [C] | [C] CLA-411 T1 | Keep CLA-411 T1 (one leg per QB passing cluster) as a paper test |
| Pre-bet / post-mortem audit | Tagging lets post-mortems show "lane-interaction legs" do not miss more often | §8 | Shadow tag only, plus the NCAAF sack lint (A3) |

---

## 5. Exact feature definitions (frozen for the shadow tag)

All features use only games on dates strictly before the leg's game date. "z" means standardised over the panel. Scaling uses the panel mean and SD, which is a slight in-sample scaling but carries no outcome information. A live version must use the mean and SD of the previous 28 days.

| Sport | Player skill `s` | Defensive allowance `a` | Minimum history | Tag `HH` |
|---|---|---|---|---|
| NFL | `sr8` = scrambles / dropbacks, last 8 starts (CLA-222 `feat_asof`) | Opponent man z, previous season (CLA-317 `mctx.prev`) | 4 starts; prior-season labels | z_s > 0.43 and z_a > 0.43 |
| NCAAF | Mean non-sack QB rushing yards = box rush yards + sack yards (play text `F.Surname sacked for loss of N yard`) | Opponent mean non-sack QB rushing yards allowed | 2 games | top third (≥ 43 yd) both QBs (game tag) |
| NBA | `drive36` (drives per 36, CLA-067) | Opponent mean drives allowed per game (sum of opposing players' `drv`) | 8 player games; 5 opponent games | z_s > 0.43 and z_a > 0.43 |
| NCAAB | Team `ftr` = FTA/FGA as-of | Opponent `dftr` = FTA/FGA allowed as-of | 5 games each | Either side HH (game tag) |
| NHL | Rush share = rush SOG / SOG (rush per §3.5, 4 s window) | Opponent rush SOG allowed per game | 15 player SOG; 8 opponent games | z_s > 0.43 and z_a > 0.43 |
| MLB | Lineup as-of chase rate | Starter as-of out-of-zone pitch share | 2027 only | top third both |

Interaction value `w = z_s × z_a`. Probability shift: **`p_shift = 0` in every sport** (frozen; the fitted slopes are in §3 for the record only).

---

## 6. Thresholds (all shadow, none live)

- `HH` cut 0.43 SD: the top-third boundary of a standard normal.
- Report cells only at n ≥ 300 legs and ≥ 30 game clusters. Every cell in this report is below that, except the full-sample fits.
- NCAAF sack lint A3: fire when a QB rushing leg's model source is NFL-trained or uses non-sack yards while the settling statistic counts sacks, or the reverse. Until a settlement source is verified, the default assumption is "NCAA box (sacks count)". **This settlement rule is unverified; no Kalshi NCAAF QB rushing rules were read in this run.**

---

## 7. Prototype (specification; not executed in this runner)

```python
# cla503_lane_tag.py  (spec; python3 is refused in this runner, never executed)
from dataclasses import dataclass
from statistics import mean, pstdev

SCHEMA = "cla503.xsport_lane_interaction.v1"
HH_CUT = 0.43
P_SHIFT = 0.0          # frozen: no sport passed, see report §3

@dataclass
class Hist:            # strictly-prior rows only
    player_rows: list  # dicts with stat-specific numerators/denominators
    opp_rows: list

def player_skill(sport, h):
    r = h.player_rows
    if sport == "NBA":   return sum(x["drv"] for x in r) * 36 / max(1, sum(x["min"] for x in r))
    if sport == "NHL":   return sum(x["rush"] for x in r) / max(1, sum(x["sog"] for x in r))
    if sport == "NCAAF": return mean(x["rush_yds"] + x["sack_yds"] for x in r)
    if sport == "NCAAB": return sum(x["fta"] for x in r) / max(1, sum(x["fga"] for x in r))
    if sport == "NFL":   return sum(x["scr"] for x in r[-8:]) / max(1, sum(x["db"] for x in r[-8:]))
    raise ValueError(sport)

def opp_allow(sport, h):
    r = h.opp_rows
    if sport == "NBA":   return mean(x["drv_allowed"] for x in r)
    if sport == "NHL":   return mean(x["rush_allowed"] for x in r)
    if sport == "NCAAF": return mean(x["qb_nonsack_allowed"] for x in r)
    if sport == "NCAAB": return sum(x["fta_allowed"] for x in r) / max(1, sum(x["fga_allowed"] for x in r))
    if sport == "NFL":   return r[-1]["man_z_prev_season"]
    raise ValueError(sport)

MIN_HIST = {"NBA": (8, 5), "NHL": (15, 8), "NCAAF": (2, 2), "NCAAB": (5, 5), "NFL": (4, 1)}

def tag_leg(leg, h, scale):
    """leg: dict(sport, ticker, side, mid, ask, game_date); scale: {sport: (ms, ss, ma, sa)}
    from the previous 28 days."""
    sp = leg["sport"]
    if sp in ("MLB",) or sp not in MIN_HIST:
        return None                                   # MLB sealed until 2027; others out of scope
    n_p = sum(x.get("sog", 1) for x in h.player_rows) if sp == "NHL" else len(h.player_rows)
    if n_p < MIN_HIST[sp][0] or len(h.opp_rows) < MIN_HIST[sp][1]:
        return {"schema": SCHEMA, "ticker": leg["ticker"], "status": "insufficient_history"}
    ms, ss, ma, sa = scale[sp]
    zs = (player_skill(sp, h) - ms) / ss
    za = (opp_allow(sp, h) - ma) / sa
    return {
        "schema": SCHEMA, "ticker": leg["ticker"], "sport": sp, "side": leg["side"],
        "z_skill": round(zs, 3), "z_allow": round(za, 3), "w": round(zs * za, 3),
        "hh": zs > HH_CUT and za > HH_CUT,
        "p_mid": leg["mid"], "p_shift": P_SHIFT, "p_shadow": leg["mid"] + P_SHIFT,
        "status": "tagged", "live_effect": "none",
    }

def lint_ncaaf_sack(leg, model_meta):
    """A3: definition mismatch between model yards and settling yards."""
    if leg["sport"] != "NCAAF" or "RUSH" not in leg["ticker"].upper():
        return None
    settle = model_meta.get("settle_def", "ncaa_box_sacks_count")   # unverified default
    model = model_meta.get("model_def", "unknown")
    return {"lint": "A3_ncaaf_sack_def", "fire": settle != model, "settle": settle, "model": model}
```

Integration point (proposal only, **not** to be wired without Blaine's sign-off): the post-mortem pipeline reads the shadow JSONL and adds `hh` and `w` as columns to the miss-attribution table. Nothing in the placer, the prewarm pool or the gates reads it.

---

## 8. Shadow-output schema `cla503.xsport_lane_interaction.v1`

One JSON line per candidate leg, written only to `research/claude_architect/reports/CLA-503_scripts/shadow/` (or a successor research path), never to a live pool.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla503.xsport_lane_interaction.v1` |
| `ts_pt` | ISO string | Time the tag was computed (must be before kickoff/tip/first pitch) |
| `slate_date` | `YYYY-MM-DD` | PT slate date |
| `ticker` | string | Kalshi ticker (or Dabble leg id) |
| `sport` | enum | NFL, NCAAF, NBA, NCAAB, NHL (MLB returns null until 2027) |
| `side` | enum | `yes`/`no` |
| `p_mid` | number | Tight mid at tag time (the leg probability) |
| `z_skill`, `z_allow`, `w` | number | §5 features |
| `hh` | bool | Both z > 0.43 |
| `p_shift` | number | Always 0.0 |
| `p_shadow` | number | `p_mid + p_shift` |
| `status` | enum | `tagged`, `insufficient_history`, `out_of_scope` |
| `lint_a3` | object or null | NCAAF sack-definition lint |
| `live_effect` | string | Always `"none"` |
| `outcome` | 0/1/null | Filled by the grader after settlement |

---

## 9. Promotion criteria (none met)

A tag can move from shadow to a live probability shift only if **all** of these hold, and then only after Blaine has seen it and said yes:

1. **Pre-registered single cell per sport.** NBA: drive HH at 85%+ YES. NHL: 4+ SOG HH. NFL: H2 total within 14. MLB: chase × out-of-zone at 90c+. It must be logged in the multiple-testing ledger before any forward data is opened.
2. **Forward sample** on games after the sealed date: ≥ 300 legs and ≥ 30 game clusters (NFL booster: ≥ 150 games).
3. **Forward t ≥ 3.0** for `hit − mid`, game-clustered, in the pre-registered direction.
4. **Brier and log loss** of `mid + shift` better than the mid on the forward sample, with the shift fitted only on earlier data.
5. **Paper-test on single contracts first** (no combo), with `*PROT` on YES props, and the result stable across two calendar halves.
6. **Defensive persistence** (condition C2) of r ≥ 0.20 on the same forward window. Without it, any interaction is treated as noise.
7. One untouched holdout remains after promotion (the next season's first month).

Current status against these: no cell passes rule 3 (best against a market: z 1.31 NBA all legs; at 85%+, z −1.42, the wrong sign). NHL fails rule 6 (r 0.008).

---

## 10. Multiple-testing ledger for this brief

| Block | Looks | Max \|z\| on the interaction | Against |
|---|---:|---:|---|
| NBA process fits (rim, drive × all/Nov/Dec) | 6 | 2.73 | as-of mean |
| NBA vs Kalshi mid fits | 6 | 1.42 | mid |
| NBA cells (floors, ceilings, tails) | 14 | ~1.3 (−3.4 ± 2.7 rim HH tail; +3.7 ± 4.1 drive HH floor is 0.9) | mid |
| NBA walk-forward Brier | 4 | — (Δ ≤ 0.0004) | mid |
| NBA defence persistence | 2 | diagnostic | — |
| NCAAB fits | 5 | 3.02 (process); 1.24 vs close | close |
| NCAAB tail cells | 7 | ~0.7 | close |
| NCAAF persistence + dispersion cells | 4 | ~0.4 | close |
| NHL fits | 6 | 2.78 (prod mean), 2.43 (tail) | production pmf |
| NHL persistence | 1 | diagnostic | — |
| NHL walk-forward Brier | 4 | — (Δ ≤ 0.0005) | production pmf |
| **Total** | **59** | | |

A Bonferroni two-sided 5% bar for 59 looks is z ≈ 3.3. Nothing measured against a price reaches 1.5. Add these 59 to the running ledger for the NFL-06 family. With CLA-132, 222, 317 and 411, plus the earlier Freebuff study's 138 tests, the family now has well over 300 recorded looks and no pass.

---

## 11. Reproduction

All programs ran inline in `jq` from the repo root. The outputs are in `research/claude_architect/reports/CLA-503_scripts/`:

| Step | Output | Input | What it does |
|---|---|---|---|
| P1 | `nba_def_games.jsonl` (688 rows) | `CLA-067_scripts/pg.jsonl` | Per defence-game: rim attempts, drives (sum of opposing players' `drv`) and FGA allowed |
| P2 | `nba_panel.jsonl` (2,927) | P1 + `CLA-067_scripts/feat.jsonl` | Opponent as-of allowance (games on earlier dates, 5 or more) joined to player rows |
| P3 | `res_nba_ols.jsonl` | P2 | OLS of `y − mu` on [1, z_s, z_a, z_s·z_a], date-clustered sandwich, mu ≥ 8 |
| P4 | `nba_legs_join.jsonl` (2,553) | P2 + `CLA-053_scripts/nba_panel_box.jsonl` | Kalshi points legs with bid and ask, over-side orientation |
| P5 | `res_nba_legs_ols.jsonl` | P4 | OLS of `yov − pov`, game-clustered |
| P6 | `res_nba_cells.jsonl` | P4 | Floor, ceiling and tail cells by HH/HL/LH/LL |
| P7 | `res_nba_wf_brier.json` | P4 | Fit Dec 3–14, test Dec 15–25 |
| P8 | `res_ncaab_ols.json`, `res_ncaab_tails.jsonl` | `CLA-061_scripts/feat.jsonl` | Team rows (fav and dog), implied team total `(ou ± sp)/2`, game-clustered |
| P9 | `cfb_qb_games.jsonl`, `cfb_qb_sacks.jsonl` | `data/raw/cfb/summary/4*[0-9].json` | Main passer = most pass attempts; sacks matched by `F.Surname sacked`; yards from `loss of N yard` |
| P10 | `cfb_ou.jsonl`, `res_ncaaf_mobility.json` | P9 + `data/raw/cfb/games.jsonl` | As-of non-sack QB rushing (2+ prior games), persistence, within-14 cells |
| P11 | `nhl_rush_games.jsonl` (600) | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | Rush SOG per §3.5 per player and team |
| P12 | `nhl_panel.jsonl` (9,746) | P11 + `CLA-068_scripts/joined.jsonl` | Player rush share (15+ SOG), opponent rush allowed (8+ games), production pmf mean, P(2+), P(3+), P(4+) |
| P13 | `res_nhl_ols.jsonl`, `res_nhl_wf_brier.json` | P12 | Fits and walk-forward split at Nov 20 |

`README.md` in the same folder has the exact program bodies.

**Traps met in this run:**

- ESPN college sack text abbreviates names (`#7 K.Jackson sacked`), so matching on the full display name finds zero sacks. Build `F.Surname`. 213 of 1,315 sacks fall on backups or unmatched names.
- The NHL rush share (4.9%) is a strict lower bound, because neutral-zone events are sparse in the feed. A 6 s window or a zone-entry feed would raise it. Do not compare it with public rush percentages.
- The NBA opponent main effect (z 4.65) is an artefact of an opponent-free as-of mean. It is not an edge, because the mid prices the opponent.
- `CLA-061_scripts/feat.jsonl` uses `sp` as a positive favourite spread, and `fm` is the favourite's margin. The implied favourite total is `(ou + sp)/2`.

---

## 12. Limitations

- One partial season in each of NBA, NCAAB, NHL and NCAAF. NBA legs cover 15 dates (88 games), so game clustering is thin and each cell's SE is 2–5 points.
- None of the proxies is a true scheme label. NBA drives allowed is not "switching", NCAAB 3PA allowed is not "zone", and NHL rush allowed is not "gap control". A real scheme label (Synergy-style play types, or tracking) could behave differently. I found no such feed on disk.
- The NCAAF sack-attribution step relies on name abbreviation; 213 sacks went unassigned, so sack yards per main passer are a slight undercount.
- The NFL and MLB sections rest on cited work, and I did not rerun it.

Standing rules restated: Protected Picks on every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; when a safer ceiling rung is at its exposure cap, switch to a different player rather than a tighter rung; no NCAAB legs on live tickets; stakes in dollars; nothing here goes live without Blaine's explicit yes.

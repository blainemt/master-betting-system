# CLA-967: Walk-forward validation, harvest coverage (pass 4)

Claude Architect worker 5, December 30, 2026, 7:35–8:00 AM PT. Research, spec and prototype only: no bet, RFQ, order, production edit, daemon action, database, commit or web request. Every graded row is dated December 26, 2026 or earlier (MLB: September 27, 2026). Rows for December 27–29 carry prices only and a null outcome.

Every number below comes from single-line inline `jq` programs (`python3 -c` needs approval in this runner). Programs, outputs and golden values are in `research/claude_architect/reports/CLA-967_scripts/README.md`. The Python prototype there has **not been executed**.

Roles: **Devon** built the two new coverage features and the walk-forward. **Maya** red-teamed the one cell that cleared the bar and broke it three ways, including a ticker-parsing artefact in Devon's first pass. **Sora** re-audited the harvest itself four days after CLA-201.

Tags: [M] measured in this run. [R] taken from an earlier report or its saved extract. [D] arithmetic on other numbers. [H] judgment.

---

## 0. Verdict

**Reject, for the eighth time and in three new forms. Harvest coverage does not improve the hit rate or calibration of any leg class. Zero promotions. Keep it as a research-planning audit only, and stop queueing it as a leg hypothesis.**

1. **What is new here.** Earlier briefs tested coverage by sport (CLA-201, 291, 389, 480) and by game market breadth (CLA-572, 665, 711, 761). Both collapse into "which sport" or "which game". This pass builds the two forms that vary *inside* a sport and a stat family, from the harvest as it stands today (8,162 threads, up from 5,102 on Dec 26):
   - **Player-mention coverage:** how many dated threads named the player before the slate.
   - **Stat-family coverage:** how many dated threads in the sport discussed the stat (rebounds, threes, totals, spreads, strikeouts, period markets) before the slate.
   It also adds two panels no harvest brief had used: 27,919 period-market legs and 12,543 MLB strikeout-ladder legs.

2. **Walk-forward: every coverage arm loses to the plain Kalshi mid** [M]. 17 test slates, 7,449 legs at mid 90c+, Brier of the mid 0.05385:

   | Arm (shift learned on strictly earlier slates) | Brier change at 90c+ | Date-clustered z |
   |---|---:|---:|
   | A. Player-mention tier × leg class | +0.000058 (worse) | 1.66 |
   | B. Sport × stat family × leg class | +0.000090 (worse) | 1.61 |
   | C. Stat-family coverage tier | +0.000003 (worse) | 0.21 |
   | C2. Family tier × leg class | +0.000087 (worse) | 1.63 |
   | D. Slope on log(1 + mentions) | +0.000041 (worse) | 0.94 |
   | E. Zero-mention cell × price band | +0.000012 (worse) | 1.03 |

   On all 15,298 test legs at 80c+ the six arms are worse by 0.00004 to 0.00015.

3. **By leg class at 90c+, coverage tiers sit on the mid** [M]:
   - **NO ceilings (NBA, 2,711 legs):** gap vs mid by mention tier +0.3, +0.5, +0.9, −1.0 pp; none beyond 1.1 SE. NHL points NO (536 legs): +1.0 never-mentioned vs +0.8 mentioned.
   - **Tail-total and spread boosters (NCAAB, 5,375 legs, family coverage 2–5 threads):** totals +0.1 and −0.3 pp, spread NO +0.2 pp, spread YES +2.2 pp (363 legs, z 2.0; the cell CLA-572 already logged as S572-2).
   - **Protected floors (placed `*PROT` YES):** 96c+ hit 48 of 48 in all four mention tiers. Under 96c they hit 173 of 201 (86.1% at a 92.4c ask) with no tier pattern (χ² 2.4 on 3 df). The live rule already covers this: take the 96c+ rung or switch player.
   - **Period markets and MLB strikeouts:** the most-discussed family on file (MLB strikeouts, 157 threads) and the least (NHL periods, 3 threads) both sit within about 2 SE of the mid.

4. **One cell cleared the bar, and it does not hold up.** YES floors at 90c+ on NBA players the harvest never mentioned hit 63 of 64 against a 92.4c mid (+6.0 pp). Maya's checks (§4.2):
   - The exact chance of one miss or fewer in 64 at the mid is 0.040, across 16 tier cells. The z of 3.6 overstates a one-miss cell.
   - The same players' floors at 80–90c hit 81.5% against 84.3c (−2.8 pp, 270 legs). Both bands together are −1.1 pp.
   - The first build of the cell read 73 of 74. Ten of those legs belonged to mentioned players whose Kalshi token ends in a position code (`LACBINGRAMSF`). That artefact is fixed and written up as a lint (§6.3).
   - A Dabble-style top-16 does better when never-mentioned players are *removed* from the pool (+3.4 hits in 272, t 1.87). That points the other way.
   - The frozen cell-specific arm gains on the 54 legs that motivated it and loses everywhere else (arm E above).
   It goes in the shadow log as a rider with a kill rule (§6.4), not as a lead.

5. **Dabble 16-leg accuracy and combo multiplier efficiency: nothing** [M].
   - Top-16 by mid hit 257.2 of 272 over 17 slates. Breaking ties toward covered players scores 256.5; toward uncovered players 257.0.
   - Makers do not pay differently for tickets holding well-covered or uncovered players: mean fill residual +0.34, +0.27, +0.33, +0.38 by tier (SE about 0.05; zero vs rest z 0.33).

6. **The harvest is larger but its three defects are still open** [M] (§5). It grew 60% in four days, entirely in breadth:
   - Threads with captured comments: 61 on Dec 26, 61 on Dec 30. Both pass summaries at the tail of `harvest.log` report `comments: 0`. The unread high-signal backlog in the six core sports grew from 200 to 338.
   - r/NFLstatheads still has no dated thread after May 23, 2026. r/HockeyAnalytics still stops at August 15, 2022.
   - NHL, NCAAB and NCAAF now hold 5.1% of core high-signal threads (was 2.1%) against 25.0% of placed 90%+ misses.

7. **Recommendation for Blaine** [H]: mark the "harvest coverage" family dead in `hypothesis_families.jsonl` and drop the catalog's status-table headings from the brief generator. Nothing here changes a live rule. Protected Picks stay on, `*PROT` stays mandatory on YES player props, Dabble stays at 16 legs, and a capped ceiling rung still means switching players.

---

## 1. What earlier briefs settled, and what this pass adds

"Harvest coverage" is the heading of a status table at `research/discovery/reddit_alpha/catalog.md:98`: one row per subreddit with thread count, threads scoring 12+, and threads with captured comments. It states no effect and no leg class (CLA-201 §1) [R].

| Brief | Form tested | Result [R] |
|---|---|---|
| CLA-201 | Sport coverage tier as an offset | Brier +0.00002 vs mid on 6,131 legs |
| CLA-291 | As-of sport flag | Placed +0.48 pp (SE 1.36) |
| CLA-389 | Coverage veto | Capacity fail |
| CLA-480 | Post-mortem rescue | 16 rescues vs 18.0 at random |
| CLA-572 | Game market breadth, NCAAB attention | Null walk-forward; two post hoc leads |
| CLA-665 | Breadth × steam, staleness, news, in-play | Null; the one lead was look-ahead |
| CLA-711, 761 | Prototype and cross-sport follow-through | No new signal |

Two things were left untested, and both are done here:

- **Within-sport variation.** A sport tier is a coarse copy of a sport offset. A game tier is a copy of "big game or small game". Neither says whether public analysis of *this player* or *this stat* tracks pricing quality.
- **Panels beyond the NBA, NCAAB and NHL tracker.** MLB carries 52% of the high-signal threads but had no priced legs in any harvest brief. Period markets have almost no threads and had none either.

EE² coverage of this pass: horizontal (NBA, NCAAB, NHL tracker; NBA and NHL periods; MLB strikeouts; NFL and NCAAF have no new graded tight-quote panel since CLA-201's tail tables), vertical (leg, ticket fill price, slip), mirror (never-mentioned and most-mentioned tiers both tested), second-order (maker fill residual, §4.8), automation (shadow schema and lint, §6).

---

## 2. Data, timing and method

| Panel | Source extract | Rows used | Span | Score |
|---|---|---:|---|---|
| Tracker legs `j967` | `CLA-781_scripts/g781.jsonl`, mid 0.80+, width ≤ 5c, quote at tip − 30 min | 19,888 (9,683 at 90c+) | Dec 3–26, 22 slates | mid |
| Period markets | `CLA-952_scripts/u_per.jsonl` | 12,545 at 90c+ | Nov 6–Dec 26 | mid |
| MLB strikeout rungs | `CLA-952_scripts/u_mlb.jsonl` | 6,045 at 90c+ | Mar 25–Sep 27 | mid |
| Placed NBA prop legs `plc967` | `CLA-758_scripts/legs758.jsonl`, pre-game, unique | 2,211 (1,133 at ask 90c+) | Dec 1–26 | ask |
| Fill residuals | `CLA-941_scripts/l941.jsonl`, NBA pts/reb/ast/3pt, pre-game | 1,788 | Dec 3–26 | price only |
| Minutes control | `CLA-624_scripts/j624.jsonl` (`mm10`) | joins 2,539 of 3,010 YES floors | Dec 3–25 | — |
| Forward shadow | `CLA-948_scripts/fwd_legs.jsonl` | 1,869 | Dec 27–29 | **no outcome** |
| Harvest | `research/discovery/reddit_alpha/posts.jsonl` | 8,162 threads | to Dec 30 07:34 | — |

**Timing rule.** A leg's coverage counts only threads with `created_date` strictly before the slate date. Walk-forward shifts for a slate use only strictly earlier slates; the first five slates are burn-in.

**Standard errors.** Bucket tables cluster by game, with a binomial floor so that near-100% cells do not print an SE near zero. Walk-forward z values cluster by slate date.

**Limits that matter.**
- 2,538 threads (31.1%) have no date. They are excluded from every as-of count. Including them moves 2 of 64 legs out of the cell in §4.2 and nothing else.
- Which threads exist in the file is as of Dec 30. This is a small look-ahead in favour of the feature, and the feature still fails.
- Placed legs overlap the tracker legs in games and players, so §4.5 is a second view, not an independent replication.
- MLB and period family counts in §4.3 are Dec 30 totals, not as-of counts.

---

## 3. Feature definitions (exact)

**Player key** from a Kalshi ticker `SERIES-<date><teams>-<TEAM><I><LASTNAME><NUM>-<rung>`:
1. Strip the team prefix (the 2–3 letter code that also appears in the game token).
2. If the remainder holds no digit and ends in `PG`, `SG`, `SF` or `PF`, strip those two letters (§6.3).
3. Remove digits, then a trailing `JR`, `SR`, `II`, `III` or `IV`. Lower-case.
   `UTAKGEORGE3` → `kgeorge`. `LACBINGRAMSF` → `bingram`.

**Thread mention.** In the original-case text (title, body, captured comments), every pair "Capitalised-word Capitalised-word" is reduced to first initial + second word, letters only. A thread mentions a player if that key is in the panel's key set (600 players). The regex uses a look-ahead so "Why Stephen Curry" still yields `scurry`.

**`mention_count_asof`** = dated threads before the slate that mention the player. Tiers: `ZERO` 0, `LO` 1–2, `MID` 3–7, `HI` 8+.

**`family_count_asof`** = dated threads before the slate that are mapped to the leg's sport (CLA-291 mapping) and match the family regex:

| Family | Pattern (lower-case text) |
|---|---|
| reb | `rebound` |
| ast | `assist\|playmaking` |
| thr | `three-point\|3-point\|three point\|threes\|\b3pt\|\b3pm\|3p%\|three pointer` |
| pts | `points per game\|\bppg\b\|scoring\|player points\|points prop\|usage rate\|true shooting` |
| tot | `over/under\|over under\|\bo/u\b\|totals\|game total\|total points\|total goals\|total runs\|\bpace\b\|tempo` |
| spr | `spread\|\bats\b\|point differential\|margin of victory\|handicap\|puck line\|run line` |
| ml | `moneyline\|money line\|win probability\|win prob\|\belo\b\|upset` |
| k | `strikeout\|whiff\|\bk%\|k/9\|swinging strike\|\bcsw\b` |
| per | `first quarter\|1st quarter\|first half\|1st half\|halftime\|\b1q\b\|\b1h\b\|second half\|2nd half\|first period\|1st period\|by quarter\|by period` |

Family tiers: `HI` 90+ threads, `MID` 20–89, `LO` under 20.

**How thin the player signal is** [M]: 371 of 8,162 threads (4.5%) name any panel player; 306 of those are dated. The harvest is about methods, not players. Most-mentioned keys: `ljames` 34, `scurry` 27, `jharden` 24, `kdurant` 23, `jtatum` 22. Of 261 NBA players with a tracker prop leg, 70 had no mention before at least one of their legs; of 340 NHL players, 284.

**Tier is partly a minutes proxy** [M]. Mean last-10 minutes of players with a YES floor at 90c+: `ZERO` 24.2, `LO` 29.1, `MID` 30.9, `HI` 32.8.

---

## 4. Results

### 4.1 Player-mention tiers, NBA props on the tracker [M]

9,227 NBA prop legs (1,431 `ZERO`, 2,867 `LO`, 3,514 `MID`, 1,415 `HI`). Gap = hit rate − mean mid, in points.

| Class | Band | Tier | Legs | Games | Hit % | Mid % | Gap | SE | z |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| NO ceiling | 90c+ | ZERO | 532 | 98 | 94.0 | 93.7 | +0.3 | 1.1 | 0.30 |
| NO ceiling | 90c+ | LO | 948 | 114 | 93.9 | 93.4 | +0.5 | 0.9 | 0.61 |
| NO ceiling | 90c+ | MID | 914 | 116 | 94.3 | 93.4 | +0.9 | 0.8 | 1.11 |
| NO ceiling | 90c+ | HI | 317 | 85 | 92.1 | 93.1 | −1.0 | 1.6 | −0.64 |
| YES floor | 90c+ | ZERO | 64 | 45 | 98.4 | 92.4 | +6.0 | 1.7 | 3.61 |
| YES floor | 90c+ | LO | 212 | 93 | 92.5 | 92.3 | +0.1 | 2.2 | 0.06 |
| YES floor | 90c+ | MID | 419 | 113 | 90.2 | 92.5 | −2.2 | 1.5 | −1.51 |
| YES floor | 90c+ | HI | 219 | 76 | 94.1 | 92.6 | +1.5 | 2.0 | 0.74 |
| NO ceiling | 80–90c | ZERO | 565 | 101 | 86.2 | 85.4 | +0.8 | 1.6 | 0.49 |
| NO ceiling | 80–90c | LO | 1,098 | 114 | 83.7 | 85.2 | −1.5 | 1.1 | −1.34 |
| NO ceiling | 80–90c | MID | 1,328 | 117 | 85.6 | 85.1 | +0.5 | 1.0 | 0.49 |
| NO ceiling | 80–90c | HI | 515 | 89 | 84.7 | 85.3 | −0.7 | 1.6 | −0.40 |
| YES floor | 80–90c | ZERO | 270 | 85 | 81.5 | 84.3 | −2.8 | 2.7 | −1.03 |
| YES floor | 80–90c | LO | 609 | 109 | 85.7 | 84.9 | +0.8 | 1.4 | 0.54 |
| YES floor | 80–90c | MID | 853 | 117 | 86.6 | 85.4 | +1.3 | 1.3 | 0.98 |
| YES floor | 80–90c | HI | 364 | 89 | 85.2 | 85.1 | 0.0 | 2.2 | 0.02 |

Contrasts (tier minus the rest of the same class and band):

| Class, band | ZERO − rest | z | HI − rest | z |
|---|---:|---:|---:|---:|
| NO ceiling 90c+ | −0.1 | −0.12 | −1.7 | −0.98 |
| NO ceiling 80–90c | +1.2 | 0.73 | −0.4 | −0.25 |
| YES floor 90c+ | +6.7 | 3.40 | +2.2 | 0.97 |
| YES floor 80–90c | −3.7 | −1.28 | −0.4 | −0.18 |

NHL points NO ceilings at 90c+: never mentioned 93.4% vs 92.3c (467 legs, +1.0, SE 1.4); mentioned 92.8% vs 91.9c (69 legs, +0.8, SE 3.2).

Fifteen of sixteen NBA cells are inside 1.6 SE. No tier is monotone in either class. The "most-covered players are priced best" and "uncovered players are mispriced" readings both fail for NO ceilings, which hold 67% of the legs (6,217 of 9,227).

### 4.2 The one cell above the bar: YES floors on never-mentioned players [M]

63 of 64 at a 92.4c mid. 25 players, 45 games. 56 of the 64 legs are the lowest rungs: 2+ rebounds (31), 2+ assists (13), 1+ three (10), points 5+ and 10+ (2).

| Check | Result | Reading |
|---|---|---|
| Exact tail | P(≤ 1 miss in 64 at 92.4%) = 0.040 one-sided; 0.028 at the rest's 91.8% rate | Against 16 tier cells the Bonferroni level is 0.003. The z of 3.6 treats a one-miss cell as normal |
| Player-set placebo | 235 sliding sets of 25 players (five name orderings): gap mean −0.3, SD 2.0, range −5.9 to +4.8. Observed set (83 legs, players never mentioned at their first leg): +5.0 | About 2.0 SD once the placebo SD is scaled to 83 legs |
| Other price band | Same tier at 80–90c: 81.5% vs 84.3c, −2.8 pp on 270 legs. Both bands: −1.1 pp on 334 legs | A real "uncovered floors are underpriced" effect would not reverse 5c lower |
| Minutes control | Under 24 min: ZERO +4.6 (32 legs) vs rest +1.5 (48). 24–30 min: +8.8 (12) vs +2.5 (184). 30+ min: +6.6 (15 legs, 4 players) vs −2.3 (482) | Low-minute floors at 90c+ beat the mid with or without mentions. The shortfall is on 30+ minute players at 90–96c, which the 96c+ Protected rule already handles |
| Split halves | ZERO − rest: Dec 3–14 +5.0 (z 1.28); Dec 15–26 +8.2 (z 5.15, a zero-miss half) | Same sign, both from few-miss cells |
| Placed YES floors, ask 90c+ | ZERO 63 of 67 (94.0% vs 92.3c); rest 414 of 466 (88.8% vs 92.6c); difference +5.6 pp, z 1.66. P(≤ 4 misses in 67 at 92.3%) = 0.41 | Same sign, overlapping games, and the ZERO cell alone is ordinary |
| Dabble-style pool | Removing never-mentioned players raises top-16 hits by 3.4 in 272 (t 1.87) | Opposite direction |
| Walk-forward arm E | Gains 0.00084 on the 54 test legs of this cell (z −2.15), costs 0.00005 on NBA NO ceilings and 0.00011 on all NBA props | Net loss |
| Tier heterogeneity | χ² across the four tiers 6.85 on 3 df, p ≈ 0.08 before clustering | Not significant |

**Parsing artefact found on the way.** Devon's first build printed 73 of 74 (z 4.31). Seven NBA players have Kalshi tokens with no jersey number and a position code instead: `DETIJOESF`, `DETKHUERTERSF`, `LACBINGRAMSF`, `LACGDICKSG`, `LACMSTRUSSF`, `MINBHYLANDPG`, `OKCKWILLIAMSSF`. Their keys could never match a thread, so 160 legs (1.7% of NBA prop legs) fell into `ZERO` wrongly. Every table in this report is from the corrected build.

**Reading** [H]: a post hoc cell with one miss, a reversal in the next band, a minutes confound and a contradiction from the slip-level view. It is logged as shadow rider S967-1 with a kill rule (§6.4). It is not a reason to prefer obscure players' floors.

### 4.3 Stat-family coverage [M]

Tracker legs at mid 90c+. `Threads` is the as-of dated count on Dec 26 (it rose over the window, for example NBA assists 104 → 122, NBA threes 59 → 77, NCAAB spread 0 → 2).

| Sport, family, class | Threads | Tier | Legs | Hit % | Mid % | Gap | SE | z |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| NBA assists NO | 122 | HI | 597 | 94.0 | 93.8 | +0.2 | 1.0 | 0.15 |
| NBA assists YES | 122 | HI | 274 | 92.7 | 93.4 | −0.7 | 1.6 | −0.43 |
| NBA points NO | 100 | HI | 655 | 92.7 | 93.1 | −0.4 | 1.1 | −0.42 |
| NBA points YES | 100 | HI | 135 | 88.9 | 91.7 | −2.8 | 2.7 | −1.02 |
| NBA rebounds NO | 95 | HI | 670 | 94.0 | 93.5 | +0.5 | 0.9 | 0.57 |
| NBA rebounds YES | 95 | HI | 363 | 93.7 | 92.4 | +1.3 | 1.3 | 0.98 |
| NBA threes NO | 77 | MID | 789 | 94.6 | 93.3 | +1.3 | 0.9 | 1.49 |
| NBA threes YES | 77 | MID | 142 | 90.8 | 91.7 | −0.8 | 2.6 | −0.32 |
| NCAAB moneyline | 3 | LO | 147 | 97.3 | 96.1 | +1.2 | 1.4 | 0.84 |
| NCAAB spread NO | 2 | LO | 2,719 | 95.4 | 95.2 | +0.2 | 0.5 | 0.44 |
| NCAAB spread YES | 2 | LO | 363 | 97.2 | 95.1 | +2.2 | 1.1 | 2.02 |
| NCAAB total NO | 5 | LO | 1,093 | 93.2 | 93.2 | +0.1 | 1.3 | 0.05 |
| NCAAB total YES | 5 | LO | 1,200 | 92.5 | 92.8 | −0.3 | 1.0 | −0.28 |
| NHL points NO | 8 | LO | 536 | 93.3 | 92.3 | +1.0 | 1.3 | 0.81 |

Two panels new to this topic (threads are Dec 30 totals; SE clustered by date):

| Panel, class | Threads | Tier | Legs | Dates | Hit % | Mid % | Gap | SE | z |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| MLB strikeouts, NO high rung | 157 | HI | 4,502 | 184 | 92.6 | 93.5 | −0.9 | 0.4 | −2.04 |
| MLB strikeouts, YES low rung | 157 | HI | 1,543 | 172 | 93.0 | 92.1 | +0.9 | 0.6 | 1.45 |
| NBA period totals and spreads | 20 | MID | 9,778 | 48 | 92.4 | 92.7 | −0.3 | 0.4 | −0.64 |
| NBA period winner | 20 | MID | 1,596 | 48 | 95.1 | 95.6 | −0.5 | 0.6 | −0.79 |
| NHL period totals | 3 | LO | 1,171 | 46 | 89.7 | 91.5 | −1.8 | 0.8 | −2.12 |

Pooled by tier across the 19 cells (inverse-variance) [D]:

| Family tier | Cells | Pooled gap | SE | z |
|---|---:|---:|---:|---:|
| HI (90+ threads) | 8 | −0.19 | 0.28 | −0.68 |
| MID (20–89) | 4 | −0.17 | 0.31 | −0.55 |
| LO (under 20) | 7 | +0.08 | 0.33 | 0.24 |

The largest single z is 2.12 against a 19-cell bar near 3.0. The three cells near 2 are known results under their own names: the MLB NO-ceiling shortfall (S961-1, S964-1), the fading NHL period shortfall (CLA-939), and NCAAB spread YES (S572-2). None lines up with coverage: the most-discussed family and the least-discussed one are both slightly short.

### 4.4 Walk-forward arms [M]

Shift per key = Σ(y − mid) / (n + 200) over strictly earlier slates; p = clip(mid + shift, 0.50, 0.995). Arm D is an OLS line of the residual on log(1 + mentions) per class (50-leg minimum). Entries are Brier change × 10⁵ with the date-clustered z; positive is worse than the mid.

| Test set | Legs | Brier, mid | A player tier | B family | C family tier | C2 tier × class | D slope | E zero cell |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All, 80c+ | 15,298 | 0.09035 | +8.5 (2.28) | +12.6 (2.04) | +4.3 (1.48) | +11.0 (2.02) | +14.6 (1.97) | +5.7 (1.72) |
| All, 90c+ | 7,449 | 0.05385 | +5.8 (1.66) | +9.0 (1.61) | +0.3 (0.21) | +8.7 (1.63) | +4.1 (0.94) | +1.2 (1.03) |
| NBA props, 80c+ | 7,766 | 0.10101 | +16.7 (2.28) | +15.3 (2.20) | +8.6 (1.86) | +12.2 (2.26) | +28.7 (1.97) | +11.2 (1.72) |
| NBA YES floors, 90c+ | 791 | 0.07309 | +24.2 (1.64) | +27.2 (1.84) | −0.4 (−0.10) | +11.7 (1.17) | +20.5 (0.70) | −2.5 (−0.39) |
| NBA NO ceilings, 90c+ | 2,280 | 0.05718 | +10.5 (1.38) | +1.9 (0.46) | +4.3 (1.26) | +6.4 (1.52) | +6.2 (0.87) | +4.6 (1.14) |
| NCAAB totals, 90c+ | 1,557 | 0.06558 | n/a | +33.2 (1.63) | +1.7 (0.26) | +33.2 (1.63) | n/a | n/a |
| NCAAB spreads, 90c+ | 2,352 | 0.03819 | n/a | +3.0 (0.30) | −0.6 (−0.22) | +3.0 (0.30) | n/a | n/a |
| NHL NO ceilings, 90c+ | 348 | 0.05213 | n/a | −66.8 (−1.68) | −21.4 (−1.99) | −66.8 (−1.68) | n/a | n/a |

The only gains beyond rounding are on NHL points NO (z −1.7 to −2.0), where any upward shift helps because that class ran 2.2 pp over its mid in December. Three other entries are negative by under 0.00003 with |z| below 0.4. That is a sport-class effect earlier briefs already carry (NHL tail and points NO leads), not a coverage effect: the same `LO` tier shift does nothing on NCAAB.

### 4.5 Protected floors and placed legs [M]

Placed pre-game NBA prop legs at ask 90c+, gap vs the ask:

| Class | Tier | Legs | Games | Misses | Hit % | Ask % | Gap | SE | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | ZERO | 26 | 15 | 2 | 92.3 | 92.9 | −0.6 | 5.5 | −0.11 |
| `*PROT` YES | LO | 65 | 21 | 9 | 86.2 | 93.7 | −7.6 | 4.3 | −1.75 |
| `*PROT` YES | MID | 111 | 21 | 14 | 87.4 | 93.1 | −5.7 | 3.8 | −1.51 |
| `*PROT` YES | HI | 47 | 16 | 3 | 93.6 | 93.5 | +0.1 | 6.2 | 0.01 |
| Standard YES | ZERO | 41 | 29 | 2 | 95.1 | 91.8 | +3.3 | 3.5 | 0.95 |
| Standard YES | LO | 71 | 41 | 8 | 88.7 | 91.9 | −3.2 | 4.0 | −0.79 |
| Standard YES | MID | 120 | 55 | 10 | 91.7 | 92.0 | −0.4 | 2.6 | −0.15 |
| Standard YES | HI | 52 | 28 | 8 | 84.6 | 91.8 | −7.2 | 5.4 | −1.33 |
| NO prop | ZERO | 142 | 59 | 5 | 96.5 | 92.3 | +4.2 | 1.6 | 2.64 |
| NO prop | LO | 209 | 61 | 21 | 90.0 | 92.5 | −2.5 | 2.2 | −1.13 |
| NO prop | MID | 194 | 66 | 7 | 96.4 | 92.2 | +4.2 | 1.6 | 2.56 |
| NO prop | HI | 55 | 30 | 7 | 87.3 | 91.8 | −4.5 | 4.5 | −0.99 |

`*PROT` YES split at 96c:

| Band | ZERO | LO | MID | HI | All |
|---|---|---|---|---|---|
| 96c+ | 4 of 4 | 16 of 16 | 18 of 18 | 10 of 10 | 48 of 48 |
| 90–96c | 20 of 22 | 40 of 49 | 79 of 93 | 34 of 37 | 173 of 201 (86.1% vs 92.4c) |

The under-96c shortfall is the known one (CLA-296, 792, 808, 945). Tier does not sort it: χ² 2.4 on 3 df. The NO-prop column alternates sign tier by tier (+4.2, −2.5, +4.2, −4.5), which is what noise looks like.

### 4.6 NO ceilings and tail-total boosters

- **NO ceilings** (§4.1, §4.5): null by player tier on the tracker (2,711 NBA legs and 536 NHL legs at 90c+) and sign-alternating on placed legs. No rule. The standing rule is unchanged: no player NO ceiling traps, and when a safer rung is capped, switch players.
- **Tail-total and spread boosters** (§4.3): NCAAB totals and spreads at 90c+ sit on the mid with 2–5 threads of family coverage. NBA period totals (9,778 legs, 20 threads) sit on the mid. NHL period totals are 1.8 pp short, a shortfall CLA-939 already found fading. Coverage does not separate a calibrated booster from a short one.
- NFL, NCAAF and MLB game-total tails have no new graded tight-quote rows since CLA-201's as-of tail tables (136,999 test predictions, Brier +0.00002 with a coverage tier) [R].

### 4.7 Dabble 16-leg accuracy [M]

Proxy: each slate, one best leg per NBA player (highest mid, tight quote, mid 80c+), then the 16 highest mids with ties shared. 17 slates had 16+ players.

| Selection | Hits | Baseline on the same slates | Paired t |
|---|---:|---:|---:|
| Top 16 by mid | 257.2 of 272 (94.6%) | — | — |
| Ties broken toward more-mentioned players | 256.5 | 257.2 | −2.02 |
| Ties broken toward less-mentioned players | 257.0 | 257.2 | −0.52 |
| Pool = mentioned players only | 260.6 | 257.2 | +1.87 |
| Pool = 3+ mentions (13 slates) | 200.1 of 208 | 197.2 | +1.64 |
| Pool = never mentioned (7 slates) | 108.3 of 112 | 108.0 | +0.21 |

Nothing reaches t 3.0, and the two "covered" rows disagree in sign (tie-break −0.7 hits, pool restriction +3.4). The Dabble rule stays: exactly 16 legs, ranked by the tight mid.

### 4.8 Combo multiplier efficiency [M]

`eF` is CLA-941's mean log-keep residual of the tickets holding a leg (paid multiple against the frozen size model). 1,788 placed NBA prop legs, pre-game:

| Tier | Legs | Games | Mean `eF` | SE | Mean ask |
|---|---:|---:|---:|---:|---:|
| ZERO | 292 | 65 | +0.339 | 0.051 | 0.893 |
| LO | 560 | 76 | +0.266 | 0.060 | 0.894 |
| MID | 681 | 80 | +0.334 | 0.044 | 0.893 |
| HI | 255 | 57 | +0.378 | 0.053 | 0.890 |

ZERO − rest +0.023 (z 0.33). HI − rest +0.068 (z 0.98). Makers price off the asks and the ticket structure (CLA-941), not off how widely a player is discussed. A coverage screen buys no multiplier.

---

## 5. Harvest audit, four days on [M]

| | Dec 26 18:19 [R] | Dec 30 07:34 | Change |
|---|---:|---:|---|
| Threads | 5,102 | 8,162 | +60% |
| High-signal (score 12+) | 414 | 768 | +86% |
| With captured comments | 61 | 61 | none |
| Undated | 1,572 (30.8%) | 2,538 (31.1%) | same share |

| Sport tag | Threads Dec 26 → Dec 30 | High-signal | With comments | Unread high-signal | Threads dated in Dec |
|---|---|---|---|---:|---:|
| MLB | 1,007 → 2,315 | 128 → 196 | 23 → 23 | 173 | 29 |
| NBA | 938 → 1,584 | 81 → 118 | 13 → 13 | 106 | 53 |
| NFL | 304 → 565 | 22 → 41 | 1 → 1 | 40 | 11 |
| NHL | 179 → 208 | 3 → 11 | 0 → 0 | 11 | 8 |
| NCAAB | 107 → 127 | 2 → 3 | 0 → 0 | 3 | 2 |
| NCAAF | 78 → 105 | 0 → 5 | 0 → 0 | 5 | 5 |

Status of the three defects CLA-201 named:

| Defect | Dec 26–27 [R] | Dec 30 | Status |
|---|---|---|---|
| r/NFLstatheads stale | Latest dated thread May 5, 2026 | May 23, 2026 (302 threads, 265 dated) | Open: 221 days stale in season |
| r/HockeyAnalytics stale | Aug 15, 2022 | Aug 15, 2022 (25 threads) | Open |
| High-signal core threads never read with comments | 200 (221 on Dec 27) | 338 | Worse: the harvester adds threads and no comments |

Coverage against exposure. Miss shares are CLA-291's Oct 28–Dec 27 window [R]; coverage shares are Dec 30 [M]:

| Sport | Share of core high-signal threads | Share of placed 90%+ misses | Ratio Dec 27 → Dec 30 |
|---|---:|---:|---|
| MLB | 52.4% | 0% (off-season) | n/a |
| NBA | 31.6% | 68.4% | 0.46 → 0.46 |
| NFL | 11.0% | 6.6% | 1.30 → 1.67 |
| NHL | 2.9% | 11.8% | 0.13 → 0.25 |
| NCAAB | 0.8% | 11.0% | 0.07 → 0.07 |
| NCAAF | 1.3% | 2.2% | 0 → 0.61 |

**Family-level reading list** (new; Dec 30 thread counts against graded 90c+ legs on file):

| Family | Threads (high-signal) | 90c+ legs on file | Note |
|---|---:|---:|---|
| NCAAB totals + spreads | 24 (12) | 5,375 | Largest gap between exposure and reading |
| NBA period markets | 20 (11) | 11,374 | Newly quoted class, almost no reading |
| NHL player points | 19 (8) | 536 | |
| NHL period markets | 3 (1) | 1,171 | The one class running short of its mid |
| NBA props, four families | 95–169 each | 3,625 | Well read |
| MLB strikeouts | 157 (41) | 6,045 | Well read, off-season |

This is the one use of the table that survives: it says where the next reading hours should go. It says nothing about any leg's probability.

---

## 6. Deliverables

### 6.1 Shadow schema `cla967.harvest_cov_leg.v1`

One row per candidate leg at the decision time. Written for Dec 27–29 in `CLA-967_scripts/shadow_fwd_dec27_29.jsonl` (1,869 rows, every `outcome` null).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla967.harvest_cov_leg.v1` |
| `leg` | string | `<ticker>:<side>` |
| `sport`, `slate`, `game`, `cls`, `side`, `family` | string | As in the tracker |
| `decision_ts_epoch` | int | Tip − 1,800 s |
| `ask`, `bid`, `mid` | float | Quote at the decision time |
| `width_c` | int | Ask − bid in cents |
| `player_key` | string or null | §3; null for game-level legs |
| `mention_count_asof` | int or null | Dated threads before the slate naming the player |
| `mention_tier` | string | `ZERO`, `LO`, `MID`, `HI` |
| `harvest_freeze` | date | Latest thread date allowed into the count |
| `cov_shift` | float | **Fixed at 0** |
| `p_shadow` | float | Equals `mid` |
| `outcome` | null | Filled only after Blaine opens Dec 27+ results |

The tier is for composition reporting in the pre-bet and post-mortem audits ("how many legs on this ticket are low-minute, never-discussed players"). It must not change a probability, a rank or a veto.

### 6.2 Pseudocode

```
def player_key(ticker, game_token):
    tok  = ticker.split("-")[2]
    rem  = game_token[7:]                       # e.g. "UTAPOR"
    pre  = longest c in {rem[:2], rem[:3], rem[-2:], rem[-3:]} with tok.startswith(c)
    name = tok[len(pre):]
    if not any(ch.isdigit() for ch in name) and name[-2:] in {"PG","SG","SF","PF"}:
        name = name[:-2]                        # position-code tokens, see 6.3
    name = strip_digits(name)
    name = strip_suffix(name, ["III","JR","SR","II","IV"])
    return name.lower()

def thread_keys(text):                          # original case
    for m in finditer(r"\b([A-Z])[A-Za-z.'-]* (?=([A-Z][A-Za-z'-]+))", text):
        yield m[1].lower() + letters_only(m[2].lower())

def mention_count_asof(key, slate_date, threads):
    return sum(1 for t in threads
               if t.created_date and t.created_date < slate_date and key in t.keys)

def tier(n): return "ZERO" if n == 0 else "LO" if n < 3 else "MID" if n < 8 else "HI"

def shadow_row(leg, threads):
    k = player_key(leg.ticker, leg.game) if leg.is_prop else None
    n = mention_count_asof(k, leg.slate, threads) if k else None
    return {..., "mention_count_asof": n, "mention_tier": tier(n) if k else None,
            "cov_shift": 0.0, "p_shadow": leg.mid, "outcome": None}
```

An unexecuted standard-library version with self-checks is in `CLA-967_scripts/cla967_harvest_cov_shadow.py`.

### 6.3 Lint for every name join built from Kalshi tokens

**Rule:** before matching a Kalshi player token to any name source, check for tokens with no digit. If one ends in `PG`, `SG`, `SF` or `PF`, strip the code. Report the count of digit-free tokens in the run log.

On the Dec 3–26 tracker universe this affects 7 NBA players and 160 legs. Without it those players silently fail every name join (box scores, injury feeds, mentions) and land in the "no data" bucket, which is where this brief's false 73-of-74 came from. Any earlier brief that joined Kalshi tokens to names by first initial + surname should re-check its unmatched bucket.

### 6.4 Sealed forward tests (registered now, outcomes unopened)

| ID | Rows | Frozen forecast | Read rule |
|---|---|---|---|
| RT-967-1 | The 1,869 shadow rows, Dec 27–29 | Arms A, D and E with shifts frozen on Dec 3–26 do **not** beat the mid: Brier change ≥ 0 or \|t\| < 2 | One read when results open |
| RT-967-2 | NBA NO ceilings at mid 90c+ by tier (69 ZERO, 168 LO, 192 MID, 81 HI) | Every tier within 2 SE of its mid | Same read |
| S967-1 (rider) | NBA YES floors at mid 90c+, `ZERO` tier, from Dec 27 on; 10 rows so far | If the Dec 3–26 rate (98.4%) were real, 60 legs would show ≤ 2 misses with probability 0.93; at the mid (92.4%) that probability is 0.16 | **Kill at the third miss inside the first 60 legs.** Promotion would need about 175 legs for t 3.0, roughly 50 slates at the current 3 a slate, so it earns no compute slot |

### 6.5 Promotion criteria (none met)

A coverage feature would need all of:
1. Forward Brier gain against the tight mid with date-clustered t ≥ 3.0 on at least 20 unseen slates and 400 legs.
2. For few-miss cells, an exact binomial tail under the Bonferroni level for the ledger (not a normal z).
3. The same sign in the adjacent price band and in at least two stat families.
4. Survival of a minutes control (the tier must add to `mm10`, not stand in for it).
5. The same sign on placed `*PROT` floors.
6. An entry for every tested version in the multiple-testing ledger and one untouched holdout.
7. Paper test on single contracts, then Blaine's explicit yes.

---

## 7. Multiple-testing ledger

| Family | Looks |
|---|---:|
| Player-tier cells and contrasts (tracker, incl. NHL and split halves) | 34 |
| Stat-family and cross-panel cells | 19 |
| Walk-forward arm × test-set scores | 45 |
| Dabble-16 selections | 5 |
| Placed-leg cells and Protected split | 23 |
| Fill-residual cells | 6 |
| Follow-ups on the one cell (anatomy, placebo, minutes, exact tails) | 20 |
| **Total** | **152** |

Bonferroni bar at 152 looks: |z| ≥ 3.6, or an exact tail under 0.00033. One cell prints z 3.61 from a normal approximation and 0.040 from the exact tail; it fails. The pre-fix first pass repeated the 34 player-tier looks on a wrong key table and is disclosed, not double counted. Promotions: **0**. Rows are in `CLA-967_scripts/multiple_testing_ledger.jsonl`.

---

## 8. Limits

- One month of NBA prop quotes, 117 games. A real tier effect under about 1.5 pp at 90c+ on NO ceilings, or under about 3 pp on YES floors, would not show.
- Mention matching by first initial + surname merges namesakes (`jjohnson`, `jwilliams`, `jgreen`). This inflates counts for common surnames and cannot create a `ZERO`.
- Capitalised-pair matching misses all-lower-case mentions and nicknames.
- The harvest holds 61 threads with comments. Player talk lives in comments, so the mention feature is measuring a thin slice.
- Placed-leg and tracker views share games and players.
- MLB and period family counts are not as-of. They only place those families in a tier, and the MLB count is far from any tier boundary.
- No sealed result was opened. RT-967-1 and RT-967-2 are forecasts.

---

## 9. What to do

1. **Close the family.** Add "harvest coverage" (sport, game-breadth, stat-family and player-mention forms) to the dead list in `hypothesis_families.jsonl` and stop the generator from turning status-table headings in `catalog.md` into briefs. That frees one Claude slot in every pass. Needs Blaine's or the queue owner's hand; this worker edits no production or queue file.
2. **Fix the harvester, not the legs.** Capture comments for the 338 unread high-signal core threads, starting with the NCAAB, NHL and NCAAF ones (19 threads). Refresh r/NFLstatheads and replace r/HockeyAnalytics with a live hockey source.
3. **Point the next reading block at period markets and NCAAB totals and spreads** (§5), where the legs are and the reading is not.
4. **Adopt the token lint (§6.3)** in any shadow or audit code that joins Kalshi tokens to names.
5. **Live rules: no change.** Rank by the tight mid, take the 96c+ Protected rung or switch player, keep Dabble at 16.

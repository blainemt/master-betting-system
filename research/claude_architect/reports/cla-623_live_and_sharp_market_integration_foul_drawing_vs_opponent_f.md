# CLA-623: Live and sharp-market integration of "foul drawing vs opponent foul rate" (catalog NCAAB-01)

**Author:** Claude Architect, worker 8. Personas: Devon (build), Maya (red team, §9), Sora (open angle, §10).
**Date:** 2026-12-28 PT.
**Status:** research and spec only. No bets, no RFQs, no production edits, no daemon actions, no commit, no push.

**Data rules:**
- No SQLite, `-wal`/`-shm`, network or credential source was opened.
- Every input is a sibling extract under `research/claude_architect/reports/`.
- Every row predates 2026-12-27 PT, so the Dec 27+ holdout stays sealed.

**Scripts and outputs:** `research/claude_architect/reports/CLA-623_scripts/` (README lists every pass).

**Tooling:** `python3` needed approval in this runner. Every number below came from inline `jq`: OLS by Gauss-Jordan elimination, game-clustered standard errors, and a normal CDF through `erf`. The Python files are prototypes and were never run.

Tags: **[M]** measured here; **[C]** carried from a cited brief; **[H]** hypothesis or spec.

---

## 0. Answer first

**Promotions: 0.** Nothing changes on live tickets: no new veto, no probability change, and $0 change to any stake. NCAAB stays off live Kalshi tickets by standing order.

What the steam, injury-news and live-state layers add to NCAAB-01:

1. **The sharp book absorbs only a quarter of the whistle signal on totals.** [M]
   - A one-SD higher expected whistle `w` moves the DraftKings total **down 0.16 points** from open to close (t −2.5, 1,730 games). Final minus open is −0.65 points per SD (t −1.6), so the close absorbs about **24%**.
   - The 0.49 points left in final minus close (t −1.2) is not significant.
   - The steam does not cancel the CLA-344 tail lead. Games in the top third of `w` hit **NO Over at close + 20 90.8%**, against 87.4% for the rest (z 2.15, 609 vs 1,121 games).
   - The lead holds when the total steamed up (+6.2 pp vs the rest of the UP bucket, 147 HI games) and when it steamed down (+4.1). It is weakest when the total did not move (+1.3).
   - It is positive in 4 of 5 date folds. The first fold (Nov 9–17, thin team state) is −4.9.
2. **On spreads the book moves the wrong way.** [M]
   - Per SD of the home team's foul-drawing edge, the spread moves **0.14 points against** the foul-edge team between open and close (t −2.9, 1,718 games). It moves against them in 4 of 5 folds.
   - The foul-edge team still beats the closing spread by **+0.77 points per SD** (t 2.7). The slope is positive in all 5 folds, and the pooled t is still under 3.0.
   - A post-hoc cell: when the DraftKings spread did not move (|move| < 1), the edge team covered **59.2%** of 338 games (z 3.15 vs the moved cells at 49.2%). It was above 54% in every fold.
   - This is an against-the-spread effect near 50%. **Real Kalshi spread legs at 85c+ do not show it.** The edge team's legs run −0.4 ± 1.1 pp against the last mid overall, and −1.4 ± 2.3 in DK-flat games.
3. **Kalshi's own quotes barely move at 85c+, and the mid prices the foul class.** [M]
   - Of 1,681 NO Over legs at 85c+, 94% moved under 3c from first to last quote.
   - HI-whistle NO Over legs ran **+2.1 ± 1.9 pp** against the last mid (625 legs, 222 games). LO legs ran −2.4 ± 2.8. The HI-minus-LO contrast is z 1.3.
   - No foul class × quote-move cell with n ≥ 50 reaches |z| 2.
4. **Injury news: losing the top foul drawer does not change the team's whistle.** [M] Post-game absence was used as a proxy for pre-game OUT news. Team-games missing a regular averaging 4+ free-throw attempts:
   - FTA residual −0.87 ± 0.75, the same as games with nobody missing (−0.92 ± 0.21).
   - Points against the implied team total −0.31 ± 0.91. DraftKings total steam −0.17 ± 0.24.
   - No team foul state needs an injury adjustment.
5. **Live halftime: the first-half whistle matters and the pre-game matchup does not.** [M]
   - The pre-game `w` predicts the first-half whistle (+0.76 fouls per SD, t 7.4). With the first half controlled, it still predicts the second-half whistle (+0.74 fouls per SD, t 6.1).
   - For second-half **points**, only the first-half whistle counts: +1.15 points per SD of first-half fouls (t 4.1) beyond the close and the first-half score. Pre-game `w` adds +0.23 (t 0.8) alone and 0.00 once the first half is known.
   - In a 4-fold walk-forward on a 90% halftime NO Over line, adding the first-half whistle improved Brier in **4 of 4 folds**. The mean gain is +0.00026 (fold t ≈ 4.6, 1,033 test games), about 1.8 pp of probability per SD of first-half fouls.
   - It was never compared with a live Kalshi mid: no NCAAB in-game Kalshi tape exists, NCAAB is excluded, and in-game placement is not approved.

**Family status:** NCAAB-01 stays closed for pre-bet probability shifts. Two shadow leads stay passive: **S623-1**, HI-`w` NO Over tail ordering, steam-robust; and **S623-2**, foul-edge ATS in DK-flat games. One live mechanism is specified but untestable: **S623-3**, the halftime first-half whistle.

---

## 1. Prior evidence used, not re-derived

| Brief | What it settled |
|---|---|
| CLA-159 / 249 | NCAAB-01 walk-forward: the matchup is additive and weak; foul-edge team beats the closing spread +0.56/SD (t 2.1) [C] |
| CLA-344 | Leg rules: every leg class sits at the mid; HI-`w` NO Over at close + 20 lead (walk-forward z 2.4, shadow); heavy-favourite FT% tie-break; no Kalshi NCAAB player props on disk; 0 graded Dabble NCAAB legs [C] |
| CLA-438 | Post-mortem: HI-`w` NO Over on placed legs −5.3 ± 6.8 (n 41), neither confirmed nor refuted [C] |
| CLA-530 | Cross-sport transfer: drawer and allower traits persist in 5 of 6 sports (NFL no); the matchup product does not transfer; 0 promotions [C] |
| CLA-527 / 612 | NCAAB whistle split-half reliability 0.40. Halftime whistle → second-half points +0.8/SD, mechanism only. Market absorbs about 21% of the crew effect. Pre-bet officials closed [C] |
| CLA-611 | NBA free-throw drawing × steam/news/live: mid calibrated, first-half whistle does not persist in the NBA; closed [C] |
| CLA-090 / 113 / 114 | Kalshi mid that fell 2c+ since selection is stale (−4 pp; NCAAB −6.3 pp). Steam passes through about one for one. Kalshi lags ESPN news by 10–20 min [C] |

---

## 2. Data, timing and leakage controls

| Source | Rows used | As-of rule |
|---|---|---|
| `CLA-344_scripts/g344.jsonl` | 1,730 lined games, Nov 9 – Dec 23 | Team foul state is built from games before each date. `w` needs ≥ 3 earlier games per team |
| `CLA-113_scripts/games_ncaab.jsonl` | 1,730 joined (1,718 with both spreads) | DK open and close. The ESPN close is about 5 min before tip [C] |
| `CLA-527_scripts/h_ncaab.jsonl` | 1,631 joined | First-half fouls and score are known at halftime. Second-half points include OT; OT games are kept, because a full-game total leg includes OT |
| `kal_ncaab_src` + `kl344` | 6,781 legs at 85c+, width ≤ 2.5c (integer mills), Dec 3–23 | First and last pregame Kalshi mid. The last mid is the placement price |
| `pl344.jsonl` | 2,225 team-games with a previous game ≤ 7 days earlier | Absence is post-game, a proxy for OUT news. A real feed would need the pre-tip injury timestamp |

- **Splits.** Folds are chronological by date. The halftime walk-forward fits on all earlier dates and tests on the next block of 15% of dates (4 folds from 40% of dates onward).
- **Tercile cuts.** The fixed November cuts (−0.0094, 0.0381) are CLA-344's and were not re-tuned.
- **Not used.** No result from Dec 27 or later was opened.

### Multiple-testing ledger for this brief

| Family | Versions tested |
|---|---|
| A: total and spread steam slopes | 9 (3 dependents × all/pre/post) + 2 spread |
| A2: tail cells | 2 lines × 9 cells + 2 mirror sets + 3 spread-steam cells |
| D: Kalshi cells | 32 total cells + 32 side cells |
| B: halftime arms | 3 |
| C: injury cells | 15 |
| **Total** | **about 110** |

Holm at 5% over the nine headline tests in §8 needs |z| ≥ 2.77 at the first step. Only the post-hoc ATS cell (3.15) and the halftime fold-t clear it. Neither is a placeable 85%+ leg with a market comparison.

---

## 3. Results

### 3.1 T1: does sharp steam absorb the matchup? (totals) [M]

Date-demeaned OLS, per SD of `w` (SD 0.0507):

| Outcome | All (1,730) | Nov 9 – Dec 4 (957) | Dec 5 – 23 (773) | No-OT (1,633) |
|---|---|---|---|---|
| Close − open (steam) | **−0.156 (t −2.51)** | −0.174 (−1.98) | −0.134 (−1.54) | −0.173 (−2.67) |
| Final − close | −0.49 (−1.22) | −0.25 (−0.46) | −0.78 (−1.32) | −0.29 (−0.75) |
| Final − open | −0.65 (−1.59) | −0.43 (−0.77) | −0.92 (−1.52) | −0.47 (−1.16) |

- Higher expected whistle means a **lower** total: more stoppages and more free throws, but fewer possessions in transition.
- The book moves in the right direction and absorbs about 24% of the move. That matches CLA-612's ~21% for officiating crews.

**Tail cells (box outcomes vs the close).** NO Over hits when the final is under close + k. Rows are DK total steam buckets (UP ≥ +2, DOWN ≤ −2):

| close + 20 | HI `w` | MID | LO | HI − rest |
|---|---|---|---|---|
| UP | 91.8% (147) | 86.2% (145) | 85.1% (168) | +6.2 |
| FLAT | 90.4% (272) | 89.7% (262) | 88.4% (215) | +1.3 |
| DOWN | 90.5% (190) | 89.9% (169) | 82.7% (162) | +4.1 |
| All | **90.8% (609)** | 88.9% (576) | 85.7% (545) | **+3.4 (z 2.15)** |

The same cells at close + 15:

| close + 15 | HI `w` | MID | LO |
|---|---|---|---|
| All | 85.7% | 82.6% | 78.0% |
| UP | 87.1% | 82.1% | 76.2% |
| DOWN | 83.7% | 82.8% | 76.5% |

- **Mirror.** YES Over at close − 20 runs 88.8% HI, 88.5% MID and 90.3% LO, a weak opposite. YES Over at close − 15 runs 80.6%, 81.8% and 83.3%.
- **By fold.** NO Over + 20, HI minus rest: −4.9 / +6.5 / +2.4 / +3.7 / +5.4 pp (n HI 65 / 150 / 151 / 102 / 141).
- **Reading.** A steam-up total in a HI-whistle game does not erase the thin right tail; the move raises the line and the tail stays thin. LO-whistle games where the total steamed **down** are the worst NO Over cell (82.7%, 162 games). Logged as a caution tag, not a veto.

### 3.2 T1b: spreads, where the steam goes the wrong way [M]

Home foul-drawing gap `xh − xa` (SD 0.0412), date-demeaned:

| Outcome | Slope per SD | t | n |
|---|---|---|---|
| Spread move toward home, open → close | **−0.138** | **−2.94** | 1,718 |
| Home margin + closing spread (cover residual) | **+0.766** | **2.68** | 1,718 |

By fold (Nov 9, Nov 18, Nov 27, Dec 6, Dec 15 starts):

| Fold | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Cover slope | +0.71 | +0.66 | +1.15 | +1.22 | +0.20 |
| Steam slope | −0.14 | −0.32 | +0.06 | −0.06 | −0.18 |

Cover by the edge team (|gap| ≥ 0.015; pushes dropped), by DK spread-steam bucket:

| Spread steam | Games | Edge team covers | Mean residual |
|---|---|---|---|
| Toward the edge team (≥ 1 pt) | 394 | 49.0% | +0.27 |
| Flat (< 1 pt) | 338 | **59.2%** | +1.85 |
| Against the edge team (≥ 1 pt) | 507 | 49.3% | +0.18 |
| All | 1,239 | 51.9% | — |

- **Flat cell by fold:** 59.5 / 54.4 / 64.4 / 57.7 / 59.7%. Edge underdogs in flat games covered 67.7% (124), edge favourites 54.2% (214). By spread size: under 5 points 59.1%, 5–12 60.0%, 12+ 58.3%.
- **Maya's caution.** "Flat" is 35% of games under a 5-point spread and 19% at 12+. A DK "open" equal to the close may just mean a late-posted, low-liquidity line, so the cell may be "thin market" rather than "foul edge". The cell was found inside this brief.
- **Real Kalshi spread legs.** Signed foul gap of the leg's team × DK spread flat, hit − last mid, game-clustered:

| Band | With gap, DK flat | With gap, DK moved | Against gap, DK flat | Against gap, DK moved |
|---|---|---|---|---|
| 85c+ | −1.4 ± 2.3 (277) | −0.2 ± 1.2 (875) | +3.2 ± 1.8 (230) | −1.2 ± 1.5 (553) |
| 60–85c | −3.2 ± 5.2 (156) | +0.6 ± 2.7 (440) | +0.4 ± 5.6 (87) | +1.0 ± 3.6 (231) |
| < 60c | +17.2 ± 9.9 (29) | −1.8 ± 5.7 (125) | +18.7 ± 13.9 (20) | +4.9 ± 8.2 (70) |

**The ATS lead does not reach the alt-spread rungs we would use: at 85c+ the sign is reversed.**

### 3.3 T1c: Kalshi quote steam × foul class (real legs, 85c+) [M]

Hit − last mid in pp, game-clustered SE. TOWARD/AWAY means a first→last move of ≥ 3c.

| Family / class | Flat | Toward | Away | All |
|---|---|---|---|---|
| NO Over, HI `w` | +2.3 ± 1.8 (586) | −15.3 ± 14.6 (15) | +8.4 ± 4.2 (24) | **+2.1 ± 1.9 (625)** |
| NO Over, MID | +0.3 ± 1.8 (513) | (23, all hit) | −2.4 ± 10.9 (19) | +0.7 ± 1.7 (555) |
| NO Over, LO | −2.0 ± 2.7 (480) | — | — | −2.4 ± 2.8 (501) |
| YES Over, HI | −1.9 ± 2.2 (582) | +3.2 ± 5.1 (27) | — | −1.6 ± 2.1 (620) |
| YES Over, LO | +0.7 ± 2.0 (415) | +5.7 ± 4.0 (25) | — | +0.5 ± 1.9 (450) |
| Spread, all | +0.2 ± 0.5 (3,148) | +0.4 ± 2.7 (135) | −1.3 ± 5.7 (33) | +0.2 ± 0.6 (3,316) |
| Moneyline, all | +1.8 ± 1.7 (141) | — | — | +1.2 ± 1.8 (153) |

- At 85c+, Kalshi NCAAB quotes rarely move 3c, so "Kalshi steam × foul class" is almost an empty cell.
- The CLA-090 stale-mid gate (fell ≥ 2c, then use the refreshed mid) is the only quote-move rule that matters. It is sport-wide, not foul-specific.

### 3.4 T2: injury news, top foul drawer out [M]

Classes:
- **DRAWER_OUT:** a regular (≥ 5 earlier games, ≥ 20 mpg) averaging ≥ 4.0 FTA played the team's previous game (≤ 7 days earlier) and is absent.
- **OTHER_OUT:** another regular is absent.
- **NONE:** nobody missing.

Game-clustered means:

| Class | Team-games | FTA − expected (fh × FGA) | Points − implied team total | Opponent fouls − league rate × poss | DK total steam | Total − close |
|---|---|---|---|---|---|---|
| DRAWER_OUT | 106 | −0.87 ± 0.75 | −0.31 ± 0.91 | +0.87 ± 0.44 | −0.17 ± 0.24 | −0.66 ± 1.46 |
| OTHER_OUT | 299 | −0.90 ± 0.55 | +0.01 ± 0.62 | −0.15 ± 0.26 | −0.11 ± 0.15 | −0.82 ± 1.06 |
| NONE | 1,820 | −0.92 ± 0.21 | −0.23 ± 0.27 | +0.14 ± 0.10 | −0.00 ± 0.08 | −0.08 ± 0.51 |

- The −0.9 FTA offset is common to every class: the shrunk FTA rate over-predicts by about one attempt. Against that base, DRAWER_OUT is flat.
- The +0.87 opponent-fouls cell is the wrong sign for the hypothesis. It is one of 15 cells and treated as noise.
- Team foul-drawing is a system trait (coaching, rim pressure), not one player's. CLA-611 found the same in the NBA: vacated points flow to teammates while FTA regresses.
- **Rule:** log `drawer_out`, never adjust `w` or the gap for it, and rely on CLA-114 timing (Kalshi lags ESPN by 10–20 min) to re-quote any NCAAB leg touched by news.

### 3.5 T3: live halftime state [M]

First-half fouls: mean 14.93, SD 4.20 (1,631 games).

| Regression | Coefficient | t |
|---|---|---|
| First-half fouls on pre-game `w` (per SD) | +0.762 | 7.39 |
| Second-half fouls on pre-game `w` | +0.956 | 7.82 |
| Second-half fouls on first-half fouls + `w` | 0.286 per first-half foul; `w` +0.738 | 10.0; 6.1 |
| Second-half points on close + first-half score (base) | 0.430 per close pt, 0.101 per H1 pt; σ 11.07 | 13.8; 3.8 |
| + first-half whistle (per SD) | **+1.149** | **4.08** |
| + pre-game `w` only | +0.225 | 0.81 |
| + both | first-half whistle +1.149; `w` 0.000 | 3.99; 0.00 |

- **For the second-half whistle,** the pre-game matchup keeps about 77% of its weight (0.74 of 0.96) after the first half is seen. That is a useful posterior for in-game foul trouble, though no NCAAB foul-trouble leg exists to use it on.
- **For second-half points,** the first-half whistle carries everything.

**Walk-forward:**
- **Setup:** an in-house 90% halftime NO Over line = base OLS fit on earlier dates + 1.2816σ. Brier is for the event "second-half points under the line".

| Fold (test dates) | Test games | Hit | Brier base | + first-half whistle | + `w` | + both |
|---|---|---|---|---|---|---|
| Nov 27 – Dec 3 | 286 | 87.1% | 0.11350 | 0.11338 | 0.11351 | 0.11339 |
| Dec 4 – 9 | 247 | 90.7% | 0.08449 | 0.08412 | 0.08450 | 0.08413 |
| Dec 10 – 16 | 220 | 87.3% | 0.11182 | 0.11151 | 0.11200 | 0.11158 |
| Dec 17 – 23 | 280 | 90.4% | 0.08714 | 0.08691 | 0.08713 | 0.08691 |

- **Gain (base − arm):** first-half whistle +0.00012 / +0.00037 / +0.00031 / +0.00023. Mean +0.00026, 4 of 4 folds, fold t ≈ 4.6. The `w`-only arm: mean −0.00005, null.
- **Size:** 1 SD of first-half fouls is about 1.15 points, or about **1.8 pp** on a 90% tail. A +2 SD whistle half (23+ fouls) moves a 90% full-game NO Over to about 86%.
- **A hard veto barely fires:** p < 0.85 triggered on 6 of 1,033 test games (4 hits).
- **The comparison is against our own line, not a market.** A live Kalshi or book total at halftime already sees the score. Whether it also prices the whistle is unknown. CLA-612 found the NBA live mid already prices it (null on 20 games).
- **The base line hit 88.9%** against a nominal 90% over the 4 folds, a 1.1 pp shortfall from fitting on earlier, lower-scoring dates.

---

## 4. Impact on each leg family

| Leg family | Pre-bet foul matchup | + sharp steam | + injury news | + live state | Action |
|---|---|---|---|---|---|
| **Protected star floors (`*PROT` YES)** | NCAAB has no Kalshi player props on disk [C]; NBA analogue closed (CLA-147/237/611) | n/a | Drawer-out does not move team FTA; teammates are not tested here | n/a | None. The `*PROT` YES 96c+ rule (CLA-276/296) stands; every Kalshi parlay keeps Protected Picks on |
| **Right-tail breakouts** | HI `w` thins the game right tail (YES Over at close − 20 88.8% vs 90.3% LO) | Steam does not change it | null | High first-half whistle → +1.15 points per SD in the second half | Do not chase right-tail totals in HI-`w` games. NCAAB only, so shadow |
| **Extreme tail-total boosters** | S623-1: HI-`w` NO Over at close + 20 is +3.4 pp in the box; Kalshi mid +2.1 ± 1.9 | Robust to steam (UP +6.2, DOWN +4.1, FLAT +1.3); LO + DOWN is the worst cell (82.7%) | null | S623-3: high first-half whistle −1.8 pp/SD on NO Over; untestable live | Rank only, at the mid. The NHL NO Over 9.5 booster is unaffected (no foul-drawing matchup; PP family closed, CLA-340/526) |
| **Spread / moneyline winning side** | Edge team +0.77/SD ATS (t 2.7) | Book moves against the edge (t −2.9); flat-spread cell 59.2% ATS | null | Not tested | No rule at 85c+: real Kalshi legs are −0.4 ± 1.1 for the edge. The heavy-favourite FT% tie-break (CLA-344 R6) is unchanged |
| **Dabble 16-leg** | 0 graded NCAAB Dabble legs [C] | n/a | n/a | n/a | If Blaine puts NCAAB legs on a Dabble slip himself, use S623-1 as a rank tie-break only. The slip is always exactly 16 legs |
| **Combo multiplier efficiency** | A HI-`w` NO Over +20 at a 90c mid pays the same 1.11× as a LO one but hits about 5 pp more often in the box | — | — | — | Ordering, not pricing. No change to multipliers, rungs or ladders. If the safer rung is at its exposure cap, switch games, never tighten the rung |
| **Pre-bet audit** | Log `w`, class, gap | Log open/now consensus, steam bucket, book age | Log `drawer_out` with news age | Log halftime whistle z if in-game | Shadow schema §6 |
| **Post-mortem** | Attribute NCAAB total misses to a whistle surprise when first-half fouls are ≥ +1.5 SD | Separate "book moved, we did not re-quote" (CLA-090) from foul causes | Mark drawer-out games | Half-split cause | CLA-438 cause codes plus `H1_WHISTLE_SURPRISE` |

Stakes: $0 change everywhere. NCAAB legs are not placed, so there is no dollar exposure to resize.

---

## 5. Integration spec: timing, staleness and order of checks

All times PT. The sport key must be one of `basketball_ncaab`, `basketball_nba`, `americanfootball_nfl`, `americanfootball_ncaaf`, `icehockey_nhl`, `baseball_mlb`; anything else gets `NON_CORE_SPORT` and no signal. This topic only acts on NCAAB. Every other sport gets `TOPIC_IS_NCAAB_ONLY` because the analogues are closed (NBA CLA-611, NHL CLA-526, NFL/NCAAF/MLB CLA-530).

### 5.1 Timeline

| When | Step | Staleness check | On failure |
|---|---|---|---|
| 6:00 AM (morning build) | Rebuild team foul state from all finals through yesterday; recompute the tercile cuts `c1`, `c2` from all earlier lined games (expanding) | `state.asof_date ≥ slate_date − 1` for both teams; skip zero-attempt box rows (CLA-344 trap) | `STALE_TEAM_STATE`: tags become `NA` |
| T−6h to T−1h | Odds API 5M poll per the CLA-090 schedule: totals and spreads, median across books | Last snapshot ≤ 15 min old; ≥ 3 books | `STALE_BOOK` / `THIN_QUORUM`: steam bucket `NA`, foul tags still logged |
| T−3h to tip | Injury feed (ESPN plus Odds API news timing per CLA-114) | News timestamp recorded; any OUT/DOUBTFUL regular within 30 min of placement forces a Kalshi re-quote | `REQUOTE_AFTER_NEWS` |
| Placement (T−60 to T−10 min) | Kalshi mid refresh | Quote ≤ 5 min old; ask − mid ≤ 25 mills (integer); mid fell ≥ 2c since selection → use the refreshed mid (CLA-090) | `REQUOTE_STALE_KALSHI` / `WIDE_QUOTE` / `FELL_2C_USE_REFRESHED_MID` |
| Halftime (in-game, blocked) | ESPN summary: first-half total fouls and score | State ≤ 120 s old; score matches the Kalshi event's live score | `STALE_LIVE_STATE`; no live shadow p |

### 5.2 Gates and boosts (order of evaluation)

1. **G0 Standing orders.**
   - NCAAB → `live_eligible = false`, `live_block = NCAAB_EXCLUDED_BY_STANDING_ORDER`.
   - Every Kalshi parlay keeps Protected Picks on. Every YES player prop must be `*PROT`.
2. **G1 Probability is the mid.** `p_book = refreshed Kalshi mid`. The foul class, steam bucket, injury flag and halftime state never change `p_book` (CLA-184/274/344; §3.3 here).
3. **G2 Staleness** (§5.1). Any failure blocks the foul tags for that leg. It never blocks the leg by itself; the CLA-090 gate does that.
4. **G3 Tail-total ordering (S623-1).** Among NO Over legs at equal price and equal rung distance, order HI, then MID, then LO. Tag `LO` with total steam `DOWN` as `LOG_CAUTION`. YES Over: neutral.
5. **G4 Side legs.** No foul rule at 85c+. Log `gap_leg`. For legs under 60c with gap ≥ +0.015 and a DK spread move under 1 point, tag `SHADOW_LEAD_S623_2`.
6. **G5 Injury.** Log `drawer_out`. Never adjust features. Re-quote after news (G2).
7. **G6 Live (S623-3, shadow).** At halftime only:
   - `z1 = (H1_fouls − 14.93) / 4.20`
   - `p_shadow_live = mid − sign × 1.15 × z1 × φ(1.2816) / 11.07`
   - `sign = +1` for NO Over and −1 for YES Over full-game totals, so a high whistle (z1 > 0) lowers a NO Over leg's p and raises a YES Over leg's.
   - Pre-game `w` does not enter.

### 5.3 Exact feature definitions

| Feature | Definition |
|---|---|
| `dfr` (team) | `(opp_fouls + 150·L.pfr) / (own_poss + 150)` over earlier games (CLA-344) |
| `pfr` (team) | `(fouls + 150·L.pfr) / (opp_poss + 150)` |
| `x_home`, `x_away` | `home.dfr + away.pfr − L.pfr`; `away.dfr + home.pfr − L.pfr` |
| `w` | `x_home + x_away − 2·L.pfr`; `w_z = w / 0.0507` |
| `w_class` | HI if `w ≥ c2`, LO if `w < c1`, else MID. Expanding terciles; the November values were −0.0094 / 0.0381 |
| `gap_home` | `x_home − x_away`; leg gap = signed for the leg's team and side; edge if \|gap\| ≥ 0.015 |
| `total_steam` | median-book total now − at first snapshot: UP ≥ +2, DOWN ≤ −2, else FLAT |
| `spread_move_home` | −(spread_home now − at first snapshot); flat if \|·\| < 1 |
| `kalshi_move` | last mid − first mid: TOWARD ≥ +0.03, AWAY ≤ −0.03 |
| `drawer_out` | an OUT/DOUBTFUL regular (≥ 5 games, ≥ 20 mpg) with ≥ 4.0 FTA per game |
| `h1_whistle_z` | `(first-half total fouls − 14.93) / 4.20` |

---

## 6. Shadow output schema `cla623.foul_live.leg.v1`

One JSONL row per leg evaluation. Prototype: `CLA-623_scripts/cla623_foul_live_gate.py`, `evaluate_leg()`; never executed.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ts_eval_utc`, `sport`, `game_id`, `ticker`, `side`, `family`, `threshold` | string/number | Identity. `family` ∈ `total_NO_over`, `total_YES_over`, `spread`, `moneyline` |
| `live_eligible`, `live_block` | bool, enum | Always false for NCAAB; `NCAAB_EXCLUDED_BY_STANDING_ORDER` / `TOPIC_IS_NCAAB_ONLY` / `NON_CORE_SPORT` |
| `feat.{w, w_z, w_class, x_home, x_away, gap_home, g_home, g_away, state_stale_sides}` | number/enum/list | Pre-bet matchup |
| `quote.{mid, ask, first_mid, age_s, half_width_mills}` | number | Kalshi state at evaluation |
| `book.{status, n_books_now, book_age_s, total_open, total_now, total_steam, spread_open, spread_now, spread_move_home}` | mixed | Odds API consensus |
| `injury.{home, away}.{drawer_out, regular_out, newest_news_age_s}` | bool/number | News flags |
| `live.{status, h1_whistle_z, h2_pts_shift, p_shift_shadow}` | mixed | Halftime only |
| `gates` | list | `STALE_TEAM_STATE`, `STALE_BOOK`, `THIN_QUORUM`, `REQUOTE_STALE_KALSHI`, `WIDE_QUOTE`, `FELL_2C_USE_REFRESHED_MID`, `REQUOTE_AFTER_NEWS` |
| `tags.{no_over_rank, no_over_lo_down, yes_over, gap_leg, gap_flat_ats}` | enum | Ordering and shadow leads |
| `p_book` | number | Always the refreshed mid |
| `p_shadow_live` | number/null | mid + halftime shift; never used for placement |
| `outcome.{hit, final_total, h2_points, settled_ts}` | filled at settlement | Post-mortem and forward scoring |

---

## 7. Promotion criteria (nothing qualifies now)

A foul-matchup rule can enter live tickets only if all of these hold:

1. **Blaine lifts the NCAAB exclusion.** In-game placement also needs his explicit approval for S623-3.
2. **Forward, against the real price.** Forward real-leg test against the **Kalshi last mid**, not the box or our own line, on legs we would actually place (85c+, width ≤ 2.5c): t ≥ 3.0, game-clustered, on dates after 2026-12-27 that were never opened for research.
3. **Calibration.** The rule must improve Brier against the mid in ≥ 4 of 5 forward date folds, and the flagged cell must not be worse than the mid in any month.
4. **Ledger.** Count every version in the multiple-testing ledger (this brief adds about 110) and keep one untouched holdout.
5. **Single contracts first.** Paper-test on single contracts before any parlay use.

**Per lead:**

| Lead | Current evidence | Needed |
|---|---|---|
| S623-1 HI-`w` NO Over ordering | Box +3.4 pp (z 2.15), 4 of 5 folds, steam-robust; Kalshi +2.1 ± 1.9 (z 1.1); placed legs −5.3 ± 6.8 (n 41, CLA-438) | About 48 forward dates for z 3 in the box (CLA-344); the real-leg contrast needs far more than one season |
| S623-2 Foul-edge ATS, DK flat | 59.2% on 338 (z 3.15, post hoc), 5 of 5 folds; Kalshi 85c+ reversed | Not a placeable 85%+ leg. Keep as information for Sora only, unless Blaine wants near-50c singles (he has not) |
| S623-3 Halftime whistle | Box +1.15 pts/SD (t 4.1); in-house walk-forward 4 of 4 folds; no market comparison | A readable NCAAB in-game Kalshi or book tape with halftime fouls, ≥ 300 games, beating the live mid at t ≥ 3 |

---

## 8. Headline tests (for the ledger)

| # | Test | Statistic | Passes Holm? |
|---|---|---|---|
| 1 | Total steam on `w` | t −2.51 | no (mechanism) |
| 2 | Final − close on `w` | t −1.22 | no |
| 3 | HI-`w` NO Over + 20 vs rest (box) | z 2.15 | no |
| 4 | Spread steam on gap | t −2.94 | yes, nominal (mechanism, not a leg) |
| 5 | Edge-team cover residual | t 2.68 | no |
| 6 | Edge ATS in DK-flat games | z 3.15 (post hoc) | nominal only |
| 7 | Kalshi NO Over HI vs mid | z 1.1 | no |
| 8 | Halftime first-half whistle Brier gain | fold t 4.6 (4 folds) | nominal; no market |
| 9 | Drawer-out FTA residual vs none | Δ +0.05 ± 0.78 | no |

---

## 9. Maya (red team)

1. **The tail cells are box outcomes against the DK close, not against Kalshi asks at the same rung.** CLA-344 showed Kalshi's mid already sits about 1–2 pp toward the right answer. The +3.4 pp box gap is an upper bound on what a ticket would gain.
2. **The steam buckets use the ESPN/DK open, which is not time-stamped.** "UP" and "DOWN" mix early-week moves with late news. A real 5M-feed test must use the consensus path, not one book's open and close (CLA-594 found early moves pass through and late ones do not, in the NFL).
3. **The flat-spread ATS cell has an obvious alternative explanation:** a late-posted line. It also reverses on real 85c+ Kalshi legs. Do not let it leak into alt-spread selection.
4. **The halftime walk-forward compares against our own baseline,** which already runs 1.1 pp short of its 90% target. A market line at halftime may price fouls through bonus status, players in foul trouble and the pace already observed. CLA-612's NBA live null shows the market can price this. The 4-of-4 fold result says the information exists, not that it is unpriced.
5. **Drawer-out absence is defined post-game.** Players who sat after a mid-game injury or a DNP-coach's decision are mixed with true pre-game OUTs. The null may be diluted. A true injury-timestamp test needs ESPN injury snapshots, and those have a look-ahead issue for NFL (CLA-594); NCAAB coverage is unchecked.
6. **The four teams biased by the empty Nov 27 boxes (CLA-344 trap) were not removed.** CLA-344 showed that removing them moves the NO Over lead from z 2.4 to 2.7. It would not cross 3.0 here either.
7. **Standard errors on box cells are per game but not date-clustered.** Slate-wide whistle environments (early-season tight calls) could inflate z. This applies most to fold 1, which ran the other way.

---

## 10. Sora (open angle, one paragraph)

The spread result runs against the usual story. Sharp money moved spreads **away** from foul-drawing teams in 4 of 5 folds, yet those teams then beat the close. One reading: books and bettors price free throws through FT% and pace, not through who forces the whistle. Then a foul-drawing team playing a foul-prone opponent looks "slow and ugly" to the market and gets faded. If that is right, the sharp signal to watch is the **disagreement**: a whistle-favoured side whose number moves the other way. That fits a near-50c single-contract paper test, not our 85%+ parlay legs. A one-line hypothesis for Maya: *"Edge-team ATS residual is larger when the spread moved against the edge than when it moved toward it."* §3.2 already says no (+0.18 vs +0.27), so the effect lives only in unmoved lines. Then it is more likely a liquidity artefact than a whistle insight, and the angle is a dead end unless a time-stamped 5M path shows the flat-line games are the late-posted ones.

---

## 11. Verdict and family status

- **Pre-bet NCAAB-01:** closed for probability shifts (6th brief on this row).
- **Steam:**
  - Totals: the book absorbs about 24% of the whistle effect in the right direction.
  - Spreads: the book moves against the foul-edge team, and that team still covers. This does not reach 85c+ Kalshi rungs.
- **Injury news:** null. Team whistle does not depend on the top drawer.
- **Live:** first-half whistle carries information for second-half points in NCAAB, and the pre-game matchup adds nothing once the half is known. Untestable against a live price.
- **Queue guidance:** queue no further NCAAB-01 briefs unless one of these appears:
  - (a) a readable NCAAB in-game Kalshi or book tape with halftime foul counts;
  - (b) Blaine lifting the NCAAB exclusion, in which case start the S623-1 forward shadow;
  - (c) a time-stamped Odds API 5M NCAAB spread path, to test whether the flat-line ATS cell is a late-posting artefact.
- **Live tickets:** unchanged. No NCAAB legs, Protected Picks always on, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, and switch players or games rather than tightening a capped rung. $0 stake change.

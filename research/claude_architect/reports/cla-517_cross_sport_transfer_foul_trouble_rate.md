# CLA-517: Cross-sport transfer of foul-trouble rate

**Worker:** Claude Architect, worker 7 · **Written:** 2026-12-28, 00:22 to about 00:55 PT · **Catalog item:** NBA-09 (`research/discovery/niche_micro_stats_catalog.md:63`), with NCAAB-01/02 (lines 86–87) as neighbours
**Status:** research and shadow specification only. Nothing is promoted. There were no bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result for a game on or after Dec 27, 2026 was opened.
**Scripts and extracts:** `research/claude_architect/reports/CLA-517_scripts/`. Its `README.md` holds every program as run. All computation is inline `jq`, because `python3` needs approval in this runner. The Python in §8 (`cla517_trouble_rate.py`) is a prototype that has **not been executed**.

Evidence tags:
- **[M]** measured in this session from files on disk.
- **[R]** read from an earlier report or memory note.
- **[U]** not verified.

---

## 0. Verdict

**The idea transfers as a mechanism but not as an edge.** Foul-trouble rate says a player has a persistent tendency to hit an in-game penalty state that forces the coach to cut his playing time. That truncates his counting stats and threatens floors.

Each core sport has an analog of that "trouble state". I tested four of them with new data in this session (NHL, MLB, NFL, NCAAF) and cite the two basketball versions from earlier briefs. Three facts recur in every sport.

1. **The trouble rate is a real, persistent trait.** The as-of rate predicts tonight's event everywhere:
   - NBA: Brier −0.0019 ± 0.0005 [R: CLA-146].
   - NCAAB: two first-half fouls, 30.3% vs 19.8%, z = 10.7 [R: CLA-331].
   - NHL: 2+ minors or a major/misconduct, 5.4% vs 2.4%, z = 5.0 [M].
   - MLB: short start of 18 or fewer batters, 26% vs 11%, z ≈ 10 in every season 2023–2026 [M].
   - NFL: early exit, meaning under half the usual snaps, 5.6% vs 3.2%, z = 2.2 [M].
2. **The realised event is costly per occurrence:**
   - NBA: −1.8 minutes [R].
   - NCAAB: −2.3 minutes [R].
   - NHL: −67 s of TOI (z = −4.9), with almost no SOG cost [M].
   - MLB: 85c+ Kalshi strikeout floors hit 79.5% on short starts vs 93.5% otherwise [M].
   - NFL: synthetic yardage floors hit 31% vs 82% on an early exit [M].
3. **The as-of flag does not move leg hit probability against the price or the production model.** The flagged-minus-unflagged residual is:
   - NBA YES floors: **+1.9 pp (wrong way)** [R].
   - NHL SOG floors vs the production pmf: **+2.4 ± 1.5 (wrong way)** [M].
   - MLB strikeout floors vs the Kalshi mid: **+1.0 ± 1.4 (wrong way)** [M].
   - NCAAB synthetic floor: −2.2 ± 1.2 [R].
   - NFL synthetic floor: −2.6 ± 1.7 [M]. Its era split is −4.5 then −0.3, and the flagged group are lower-usage players.

   Walk-forward Brier gets worse with a flag shift in NHL (both leg kinds) and MLB (both flags).

**Why it fails.** The expected effect is bounded by Δp(event) × (cost per event). That bound is **0.1 to 1.2 pp** in every sport (§4). At a residual SD of about 0.3 and an 80/20 flag split, a 1 pp effect needs about **10,000 flagged real legs** (50,000 in all) to reach t = 3. No sport supplies that in a season.

| Sport | Trouble analog | Data on disk | Effect on leg hit probability | Verdict |
|---|---|---|---|---|
| NBA | 2 fouls in Q1 / 3 by half → benching | ESPN PBP, 344 games; 13,215 real legs [R] | none; flagged YES floors hit **more** in 3 samples [R: CLA-146/236/425] | **Reject** (closed by 4 briefs); keep post-mortem tag |
| NCAAB | same, with a 5-foul limit (twice as common) | 61,123 player-games [R: CLA-331] | −2.2 ± 1.2 on a synthetic floor (no price); NCAAB is off live tickets | **Reject**; research only |
| NHL | penalty trouble (2+ minors / major / misconduct) | 600 games PBP + box, 12,861 production pmfs [M] | +2.4 ± 1.5 on SOG floors, −0.3 ± 0.9 on NO ceilings; walk-forward worse | **Reject**; no NHL Protected series exists anyway [R: CLA-341] |
| MLB | pitch-count trouble → short start (≤ 18 BF) | 17,839 starts 2023–26; 1,822 real 85c+ K floors [M] | +1.0 ± 1.4 (short-start rate), −2.3 ± 1.7 (P/PA) vs mid; walk-forward worse | **Reject as input**; P/PA → Maya shadow note only |
| NFL | early exit (injury / benching / blowout rest) | snaps + weekly 2023–Wk15 2026, 5,813 regulars [M] | −2.6 ± 1.7 synthetic, era-unstable; not tested vs a price | **Design only**; exit tag for post-mortems |
| NCAAF | targeting ejection | 314 ESPN summaries [M] | ~25 confirmed calls in 314 games, almost all on defenders → ≈0 on offensive props | **Dead end** |

**Decision.**
- Change no leg probability. Add no veto, tie-break or Dabble filter in any sport.
- Extend the existing CLA-509 exit-tail lint and post-mortem tag family with one sport-specific **TROUBLE_EXIT** cause (schema `cla517.trouble_rate.v1`, §9) instead of creating a new feed.
- Close the foul-trouble family across all six sports in `hypothesis_families.jsonl`.

Untouched: Protected Picks on every ticket, *PROT on every YES player prop, 16-leg Dabble slips, the switch-player rule and the NCAAB live exclusion.

---

## 1. Scope, data and leakage controls

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No other sport was touched.

| Source | Content | Used for | Rows |
|---|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json`, `phys/box/*.json` | NHL 2026-27 play-by-play penalties (committed/drawn player, type, duration, period) and skater boxes (TOI, SOG, PIM) | NHL panel | 600 games, 21,600 skater-games |
| `CLA-156_scripts/sk26.jsonl` | production v3 SOG and points pmfs per skater-game | NHL leg calibration | 12,861 |
| `CLA-255_scripts/pg_2023..2026.jsonl`, `asof.jsonl` | Statcast pitcher-games (pitches, PA, K); start rows with `bf_exp`, `k_s` | MLB panel | 82,990 pitcher-games; 17,839 starts |
| `CLA-351_scripts/starters351.jsonl` | real 2026 Kalshi strikeout ladders, one row per starter (tight/safe floor, NO ceilings, ask, mid, result) | MLB real-leg test | 4,423 (3,586 joined, 1,822 at mid 0.85+) |
| `data/raw/nfl_v2/snap_counts_2023..2026.csv`, `data/raw/nfl_week_2023..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | snap shares and yardage | NFL exit panel | 26,199 snap rows → 5,813 regular player-games |
| `data/raw/cfb/summary/*.json` | NCAAF play text | targeting count | 314 games |
| CLA-146, CLA-236, CLA-331 (incl. `ncaab/`), CLA-344, CLA-425, CLA-148/156/341, CLA-509 reports and memory notes | NBA/NCAAB foul-trouble results, whistle results, exit tails | cited [R] | — |

**Leakage.**
- Every feature uses strictly earlier dates. All rows on a date are featurised before any of them updates the state. In the MLB build, same-date history rows sort after target rows.
- Shrinkage constants were fixed in advance, not tuned: NHL k = 20 games toward the league rate, MLB 60 PA toward 3.88 P/PA and 4 pseudo-starts at a 15% short rate, NFL k = 8 games.
- Flag cuts are the 80th percentile of the feature over earlier dates only (§0 of the README).
- The production NHL pmfs were fetched pre-game [R: CLA-068/156].

**Holdout.** The NHL inputs end Dec 22. MLB seasons are complete. NFL 2026 is cut at **week 15**, because week 16's Sunday games are Dec 27 and fall in the sealed holdout. NCAAB and NBA numbers come from extracts that end Dec 23/25. Nothing from Dec 27 onward was read.

**Market tests.**
- MLB is scored against **real Kalshi mids**.
- NHL is scored against the **production model** (a pre-game forecast, not a price). NHL player props cannot go on a Kalshi ticket today anyway, because no NHL Protected series exists [R: CLA-341].
- NFL and NCAAB are scored against **synthetic floors**: half the as-of mean of the stat. That is a structural test only, and a structural gain is a prerequisite for an edge, not evidence of one.

---

## 2. The idea and the mechanism chain

NBA-09 is defined as "personal fouls × 36 / minutes, plus share of games with 2 fouls in Q1 or 3 by halftime and subsequent benching". Its value to a leg needs three links to hold:

- **L1, persistence:** the as-of rate predicts tonight's trouble event.
- **L2, cost:** the event truncates the counting stat enough to flip the leg.
- **L3, unpriced:** the price (or our model) has not already absorbed L1 through the player's minutes, usage and history.

The expected leg effect of a flag is bounded by

> Δhit ≤ Δp(event | flag) × [hit(event) − hit(no event)]

and it is smaller still if L3 fails. Each sport's analog is "the in-game state that makes the coach shorten the player's game":

| Sport | Trouble state | Who decides the truncation | Hard limit | Expected L2 |
|---|---|---|---|---|
| NBA | 2 fouls Q1 / 3 by half | coach (discretionary benching); foul-out at 6 | 6 fouls | moderate: −1.8 min [R] |
| NCAAB | 2 first-half fouls | coach; foul-out at 5 | 5 fouls | larger: −2.3 min, event twice as common [R] |
| NHL | penalties (box time); misconduct; fighting major | rules (fixed box time) | game misconduct | small: penalty kill absorbs a minor |
| MLB | high pitches per batter → pitch budget spent early | manager (pitch count, times through order) | none | large: batters faced is the K exposure |
| NFL | injury / benching / blowout rest | coach / medical | ejection (rare) | very large per event, rare |
| NCAAF | targeting ejection | officials | ejection + next first half | large, but defenders only |

---

## 3. Results by sport

### 3.1 NBA (source sport; four earlier briefs) [R]

- **CLA-146.** A foul-trouble game is 10.6% of played player-games, and the starter sits within 120 s in 78% of them. The as-of rate predicts the event (Brier −0.0019 ± 0.0005). It does not predict minutes shortfalls, floor misses or breakouts. On real 90c+ legs, flagged YES floors hit 93.0% vs 91.1% unflagged, and NO ceilings moved −0.7 ± 1.2. Adding foul features to the ask worsens Brier in all 8 leg classes.
- **CLA-236.** Flagged YES floors hit more in three samples: Dec 3–25 narrow 90c+ 93.7% vs 91.1%; placed *PROT 95.5% vs 85.7%; Dec 26 forward 95.2% vs 91.8%.
- **CLA-331 (leg rules).** Explicit neutrality. Foul events are independent within a game (teammates −0.008 ± 0.009). 74 of 81 minutes shortfalls had no foul event. A realised foul-trouble game for the *opposing* starting centre lifts a star by 1.9 ± 0.75 points, but the pre-game flag on that centre shows nothing.
- **CLA-425 (post-mortem).** An oracle that deletes all 75 foul-state misses flips **0 of 220** lost tickets. FOUL_BENCH accounts for 5 of 153 YES misses. Production `pm_counterfactual.py:46` mis-tags foul trouble (recall 3/31).
- **Protected rule text.** Fair-price settlement applies only when the player enters in the first half and never after it [R: CLA-331], so foul benching is not insured.

### 3.2 NCAAB (closest twin) [R: CLA-331 `ncaab/`]

| Quantity | Value |
|---|---|
| Regular-starter rows; slates | 6,092; 30 (Nov 23–Dec 23) |
| Two first-half fouls (e2) | 21.8%; three (e3) 1.8%; foul-out 4.0% |
| Realised minutes cost | e2 −2.29 ± 0.24; e3 −4.56 ± 0.73 |
| Synthetic floor (½ as-of points mean) by realised class | e2 −3.7 ± 1.3 pp; e3 −10.4 ± 3.8 pp |
| As-of flag (top quintile shrunk e2 rate) → tonight's e2 | 30.3% vs 19.8% (+10.5 ± 1.0) |
| Flag → minutes ≤ −6 | +1.6 ± 1.0 pp |
| Flag → synthetic floor | **−1.7 ± 1.1** (started tonight), **−2.2 ± 1.2** (as-of starter) |
| Context difference of flagged players | fouls/40 3.8 vs 2.7; minutes −1.0 ± 0.08; points −0.27 |

The floor effect is larger than the bound (§4: −0.4 pp). The likely reason is context: flagged players are lower-minute bigs. It falls inside about 2 SE. NCAAB legs are off live tickets, so this is research only.

### 3.3 NHL: penalty trouble (new) [M]

**Event.** A skater-game with 2+ minors, or any major, or any misconduct, game misconduct or match penalty. The population is regular skaters (10+ earlier games, last-10 TOI ≥ 15:00), regulation games only: 7,391 skater-games over 63 dates (Oct 19–Dec 22).

| Quantity | Value |
|---|---|
| Event rate | 2.9%; any minor 17.1%; major or misconduct 1.3% |
| Realised TOI cost vs last-10 mean | event −67 ± 14 s; a single minor −6 ± 5 s (n.s.); major −81 ± 16 s; misconduct −142 ± 51 s |
| Realised SOG cost | event −0.09 ± 0.10 |
| As-of flag (top quintile of shrunk rate, k = 20) → tonight's event | **5.4% vs 2.4% (+3.0 ± 0.6, z = 5.0)** |
| Flag → TOI | **+6.4 ± 4.7 s** (wrong way); TOI short by 3+ min −1.0 ± 1.0 pp |
| Flag → SOG vs mean | +0.04 ± 0.04 |
| Context | identical TOI (−0.5 ± 3.8 s); SOG mean −0.07 |

A minor costs almost nothing, because the box time replaces shifts that would have gone to the penalty kill. Only majors and misconducts remove real time, and they are 1.3% of games.

**Against the production model.** These are the tightest 85%+ SOG YES floor and the loosest 85%+ NO ceiling per skater-game, from `sk26` pmfs, for skaters with 10+ earlier games. No points YES rung reached 0.80.

| Leg | n | hit | model p | flagged − unflagged residual | Oct–Nov | Dec | realised event | WF Brier base → shift |
|---|---|---|---|---|---|---|---|---|
| SOG YES floor | 2,378 | 90.5% | 89.4% | **+2.4 ± 1.5** | +2.7 ± 1.9 | +1.5 ± 2.7 | −3.6 ± 4.3 (54 legs) | 0.08548 → 0.08554 |
| SOG NO ceiling | 11,319 | 89.5% | 90.6% | −0.3 ± 0.9 | −1.3 ± 1.2 | +1.5 ± 1.4 | −0.7 ± 1.5 | 0.09306 → 0.09312 |

Both kinds get worse walk-forward. The YES sign is the NBA one: flagged players' floors hit more. NO ceilings flip sign between halves.

**Mirror: penalties drawn.** Top quintile of drawn penalties per 60. Drawn penalties give the drawer's team power-play time, which is the inverse mechanism.
- All skaters: YES −1.1 ± 1.4, NO −0.8 ± 0.7.
- **PP1 skaters: YES floors −3.3 ± 1.8 and NO ceilings −3.6 ± 1.6.** Both directions miss more than the model. That is a dispersion signal, not a shift: PP1 drawers' SOG are more variable than the production pmf assumes. It is 2 of about 16 cells in this brief, so it is logged for Maya as a hypothesis (§10) and not as a lead.

**Tail totals.** A perfect whistle forecast is worth at most 0.4 pp on NO Over 9.5 [R: CLA-341]. Team penalty-trouble is a subset of that, so I did not re-test it.

### 3.4 MLB: pitch-count trouble → short start (new) [M]

**Analog.** A starter "in trouble" burns his pitch budget early. High pitches per batter (P/PA) and early pull rates play the role of foul rate and benching. The event is a **short start**: 18 or fewer batters faced (about fewer than 4.2 innings at league OBP).

Two as-of features:
- `ppa`: shrunk in-season pitches per PA, 60 PA toward 3.88.
- `shr`: shrunk short-start rate, 4 pseudo-starts at 15%.

History comes from every appearance of 50+ pitches. Rows require 3+ earlier starts.

| Season | n | short rate | corr(ppa, tonight P/PA) | corr(tonight P/PA, PA − bf_exp) | corr(ppa, PA − bf_exp) | corr(ppa, K − k_s·bf_exp) | top-quintile shr → short start |
|---|---|---|---|---|---|---|---|
| 2023 | 3,899 | 14.0% | 0.19 | −0.40 | +0.04 | 0.00 | 26.6% vs 10.9% (+15.7 ± 1.6) |
| 2024 | 3,885 | 12.4% | 0.21 | −0.37 | +0.05 | −0.03 | 25.6% vs 8.8% (+16.8 ± 1.5) |
| 2025 | 3,980 | 12.4% | 0.21 | −0.36 | +0.08 | 0.00 | 24.5% vs 9.4% (+15.1 ± 1.6) |
| 2026 | 3,942 | 15.1% | 0.18 | −0.29 | +0.07 | +0.01 | 26.3% vs 12.2% (+14.1 ± 1.7) |

Reading:
- **In-game P/PA drives truncation strongly:** about −3 batters per extra pitch per PA (L2 holds).
- **As-of P/PA persists only weakly** (r ≈ 0.2), and it is *positively* related to the batters-faced residual. High-P/PA starters are often strikeout pitchers who get a longer leash.
- **The short-start rate persists strongly** (L1 holds, z ≈ 10). But it does not shift batters faced beyond `bf_exp` (−0.19, −0.26, −0.07, +0.16), because `bf_exp` already carries the same history.

**Real Kalshi strikeout ladders (2026, one row per starter, mid 0.85+, expanding flag cuts).**

| Cell | n (flagged) | hit | mid | flagged − unflagged (y − mid) | H1 / H2 |
|---|---|---|---|---|---|
| Tight floor × short-start flag | 1,822 (413) | 92.0% | 91.4% | **+1.0 ± 1.4** | +1.1 ± 1.9 / +0.9 ± 2.0 |
| Safe floor × short-start flag | 1,822 (413) | 92.0% | 91.5% | +1.0 ± 1.4 | +1.1 / +0.9 |
| Tight floor × P/PA flag | 1,822 (356) | — | — | **−2.3 ± 1.7** | −1.9 ± 2.6 / −2.6 ± 2.3 |
| NO ceiling (research only) × short-start flag | 3,316 (792) | 93.4% | 94.0% | −0.7 ± 0.9 | — |
| NO ceiling × P/PA flag | 3,316 (607) | — | — | −0.1 ± 1.1 | — |

- Flagged short-start-prone starters do go short more often on these legs: 16.0% vs 9.2%. They are priced at the **same mid** (0.914 vs 0.914), and their floors still hit slightly more.
- The market (and the rung choice) already absorbs the short-start history.
- The continuous slope on P/PA is −0.3 pp per 0.1 P/PA.
- **Walk-forward additive shift (tight floors):**
  - short-start flag: Brier 0.073463 → 0.073487 (worse; better on 109 dates, worse on 26: small gains, a few large losses);
  - P/PA flag: 0.073463 → 0.073552 (worse on 86 of 115 dates).
- **Post-mortem share.** Short starts are 10.7% of 85c+ floors but **27% of misses** (40 of 146). That is the same exit-tail pattern as NHL pulled goalies: 7.5% of starts, 36–39% of saves-floor misses [R: CLA-509].

### 3.5 NFL: early exit (new) [M]

**Analog.** The NFL has no foul-out. The coach-forced truncation is an early exit: injury, benching or blowout rest. The event: tonight's offensive snap share is under half the player's earlier mean.

The population is regular QB/RB/WR/TE player-games: 4+ earlier games in the season, mean snap share 0.6+ (QB 0.9+), and a weekly-stats match. That gives 5,813 rows over 53 season-weeks, 2023 to week 15 of 2026.

| Quantity | Value |
|---|---|
| Exit rate | 3.6% (QB 3.4%, RB 4.4%, WR 4.5%, TE 3.5%) |
| As-of flag (top quintile shrunk exit rate, k = 8) → exit tonight | **5.6% vs 3.2% (+2.4 ± 1.1, z = 2.2)** |
| Context of flagged | snap share 0.76 vs 0.81; yardage mean 73 vs 95 (lower-usage players) |
| Synthetic floor (½ earlier mean, ≥ 10 yd), all | 5,546 legs, 80.5% hit |
| Floor by realised exit | **31.1% vs 82.3% (−51.2 ± 3.7)** |
| Exit share of floors / of misses | 3.5% / 12.3% |
| Floor by as-of flag | −2.6 ± 1.7; **2023–24 −4.5 ± 2.5; 2025–26 −0.3 ± 2.2** |
| Earlier mean 60+ yd subset (2,947, 85.0% hit) | flag −2.0 ± 2.0 |

L1 and L2 hold. The flag effect is near its bound (§4). It is confounded by usage tier and unstable across eras. Nothing was tested against Kalshi or Dabble NFL prices. Doing that needs a name join to `research/loss_autopsy/legs_all.jsonl` NFL legs [R: CLA-127], which this brief did not build.

### 3.6 NCAAF: targeting ejection (new, count only) [M]

Of 314 ESPN summaries, 35 games have play text mentioning targeting: 37 plays, 12 of them overturned or reversed, 4 with explicit ejection text. That is about 25 confirmed calls, or **0.08 per game**. Targeting is almost always called on a defender.

The direct effect on offensive props is about 0. The opposing-offence effect (a missing defender) is too rare to measure. There is no other foul-out analog in the NCAAF. Early exit (§3.5) would transfer, but the 311 summaries carry no snap counts [R: CLA-500].

---

## 4. Why the transfer fails: the bound

| Sport | Δp(event) from the as-of flag | hit(event) − hit(no event) on the leg class | Bound on Δhit | Observed flag residual | Flagged legs needed for t = 3 at the bound |
|---|---|---|---|---|---|
| NBA | ≈ +10 pp [U: assumed like NCAAB; CLA-146 reports the Brier gain, not the flagged lift] | points floors ≈ 0; rebound floors ≈ −3 [R] | **≈ −0.3 pp** | +1.9 (wrong way) [R] | > 100,000 |
| NCAAB | +10.5 | −3.7 (synthetic) | **−0.4** | −2.2 ± 1.2 | ≈ 63,000 |
| NHL | +3.0 | −3.6 ± 4.3 (SOG YES) | **−0.1** | +2.4 ± 1.5 | ≈ 1,000,000 |
| MLB | +6.8 (real legs) | −14.0 (K floors) | **−0.95** | +1.0 ± 1.4 | ≈ 11,000 |
| NFL | +2.4 | −51.2 (synthetic) | **−1.2** | −2.6 ± 1.7 (synthetic) | ≈ 7,000 |

The needed n is for a two-sample residual contrast at residual SD 0.3 with an 80/20 flag split: SE = 0.75/√N, so the flagged count is 0.2 × (2.25/δ)², where δ is the bound as a fraction. The largest bound (NFL, MLB) is about 1 pp, and the market already prices MLB's version: flagged and unflagged mids are equal, but flagged floors hit slightly more. **No sport can reach the promotion bar (forward t ≥ 3.0) in one season of real legs, even if the effect were real and unpriced.**

---

## 5. Impact on each objective

| Objective | Finding | Action |
|---|---|---|
| **Protected star floors (*PROT YES)** | Stars are rarely flagged, and flagged NBA *PROT legs hit more [R]. Protected settlement does not cover benching after a first-half entry, so foul trouble is uninsured, but the risk is about 0.3 pp. No NHL Protected series exists. MLB is in the offseason. | None. Keep *PROT 96c+ and the existing rules. |
| **Right-tail breakouts** | NBA right tail null [R]. The NHL drawn-penalty mirror shows extra SOG dispersion for PP1 drawers (both sides miss more), not a mean shift. | Hypothesis for Maya (§10, H2). |
| **Extreme tail-total / spread boosters** | NBA team whistle null [R: CLA-146]. NHL whistle bound 0.4 pp [R: CLA-341]. NCAAB high-whistle NO Over is a separate shadow lead (z 2.4) [R: CLA-344]. Foul *trouble* adds nothing to it. | None. |
| **Dabble 16-leg accuracy** | A ≤ 1 pp leg effect changes a 16-leg slip's win probability by under 1.2% relative per swapped leg. Ranking by mid dominates. No graded NCAAB Dabble legs exist [R]. | No filter. Slips stay exactly 16 legs. |
| **Combo multiplier efficiency** | Events are independent within a game (NBA teammates −0.008, opponents +0.013 [R]), so there is no correlation-pricing gain. | None. |
| **Pre-bet audit** | Exit truncation is the floor risk: MLB short starts are 27% of K-floor misses, NHL pulled goalies 36–39% of saves misses [R], NFL exits 12% of synthetic misses. Ladders without an exit component are 2.5–9 pp overconfident at 85%+ [R: CLA-509]. | Extend the CLA-509 exit-tail lint with a `trouble_rate` field (§9). Lint only, no veto. |
| **Post-mortem** | Production `foul_trouble` tag mis-labels (recall 3/31) [R: CLA-425]. | Add the TROUBLE_EXIT cause with a realised definition per sport (§7), alongside CLA-509's VOLUME / SHARE / CONVERSION_DRAW / EXIT. |

---

## 6. Feature definitions (exact)

Every feature uses only games on dates strictly before the leg's slate. `L` is the league event rate among regulars on earlier dates.

| Sport | Event `E` (realised, per player-game) | As-of rate | Regular population | Flag |
|---|---|---|---|---|
| NBA | first-quarter personal fouls ≥ 2, or first-half ≥ 3 [R: CLA-146 `ev`] | `(events + 10·L)/(games + 10)` | started, last-10 minutes ≥ 24 | ≥ 80th pct of earlier rows |
| NCAAB | first-half personal + technical fouls ≥ 2 (`fha`) | `(e2 + 10·L)/(n2 + 10)` | started, last-10 ≥ 24, n ≥ 8 | same |
| NHL | minors ≥ 2 OR majors ≥ 1 OR (MIS/GAM/MAT) ≥ 1, from PBP `typeCode` | `(E + 20·L)/(n + 20)` | n ≥ 10, last-10 TOI ≥ 900 s | same |
| MLB | batters faced ≤ 18 in a start | `(short + 0.15·4)/(starts + 4)`; also `ppa = (pitches + 3.88·60)/(PA + 60)` | ≥ 3 earlier in-season appearances of 50+ pitches | same |
| NFL | offensive snap share < 0.5 × mean of the last ≤ 8 earlier games | `(exits + 8·L)/(n + 8)` | n ≥ 4, mean share ≥ 0.6 (QB 0.9) | same |
| NCAAF | targeting call on the player (confirmed) | not modelled (≈ 0.08 calls per game) | — | none |

The cut is the 80th percentile over earlier dates' rows, using the date's own 80th percentile only until 300–500 earlier rows exist. Thresholds are fixed and must not be tuned on 2026 data.

---

## 7. Post-mortem tag (realised, research only)

For a missed YES floor (or a busted NO ceiling, research only), the tag uses the first rule that fires:

```
TROUBLE_EXIT     if realised event E fired AND the player's playing-time measure fell
                 below its as-of expectation by the sport's exit cut:
                   NBA/NCAAB minutes <= b10 - 6 ; NHL TOI <= t10 - 180 s ;
                   MLB batters faced <= 18 ; NFL snap share < 0.5 x mean
EXIT_OTHER       playing time below the exit cut and E did not fire
                   (injury, blowout rest, pulled goalie, early hook without trouble)
TROUBLE_NO_EXIT  E fired, playing time not short (the CLA-236 "foul event without minutes loss")
VOLUME / SHARE / CONVERSION_DRAW / OTHER   the CLA-509 split for everything else
```

Measured base rates on misses:
- NBA: 3 trouble / 9 trouble-no-exit / 20 short-no-fouls of 69 narrow YES misses [R: CLA-236].
- MLB: 40 of 146 85c+ K-floor misses were short starts [M]. The trouble vs other split needs inning-level pitch counts, which are not in `pg_*`.
- NFL: 12.3% of synthetic misses were exits [M].

---

## 8. Prototype (Python, not executed)

`CLA-517_scripts/cla517_trouble_rate.py` ports the as-of rate, the expanding flag cut, the shadow row and the tag. Its core logic:

```python
LEAGUE_K = {"NBA": 10, "NCAAB": 10, "NHL": 20, "MLB": 4, "NFL": 8}

def trouble_event(sport, r):
    if sport in ("NBA",):   return r["q1_pf"] >= 2 or r["h1_pf"] >= 3
    if sport == "NCAAB":    return r["h1_pf_all"] >= 2
    if sport == "NHL":      return r["minors"] >= 2 or r["majors"] >= 1 or r["misconducts"] >= 1
    if sport == "MLB":      return r["batters_faced"] <= 18
    if sport == "NFL":      return r["snap_share"] < 0.5 * r["prior_mean_share"]
    raise ValueError(sport)

def shrunk_rate(events, n, league_rate, k):
    return (events + k * league_rate) / (n + k)

def build_asof(rows, sport):
    """rows sorted by date; every row on a date is featurised before the state updates."""
    state, N, E, out = {}, 100, 6, []
    for date, group in groupby_date(rows):
        L = E / N
        for r in group:
            h = state.get(r["player"], {"n": 0, "e": 0})
            out.append({**r, "asof_n": h["n"], "asof_rate": shrunk_rate(h["e"], h["n"], L, LEAGUE_K[sport]), "league_rate": L})
        for r in group:
            ev = trouble_event(sport, r)
            h = state.setdefault(r["player"], {"n": 0, "e": 0}); h["n"] += 1; h["e"] += int(ev)
            if is_regular(sport, r): N += 1; E += int(ev)
    return out

def flag_cut(prior_rates, today_rates, min_prior=300, q=0.8):
    src = prior_rates if len(prior_rates) >= min_prior else today_rates
    s = sorted(src); return s[int((len(s) - 1) * q)]
```

The file adds `shadow_row()` (schema in §9), `postmortem_tag()` (§7) and a CLI that reads the extracts in `CLA-517_scripts/`. The jq programs in the README are the reference. Any execution should first reproduce `out_nhl_mech.json`, `out_mlb_legs.json` and `out_nfl.json` exactly.

---

## 9. Shadow-output schema `cla517.trouble_rate.v1`

One row per candidate leg per pool build. It is written beside the CLA-509 `cla509.oppconv.v1` lint and never read by any placer.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla517.trouble_rate.v1` |
| `built_at_utc`, `slate_date`, `sport` | str | build time; slate; one of the six core sports |
| `event_id`, `player_id`, `ticker`, `side`, `rung` | str/int | leg identity (side `yes` for floors; NO ceilings research-only) |
| `trouble_kind` | str | `NBA_FOUL`, `NCAAB_FOUL`, `NHL_PENALTY`, `MLB_SHORT_START`, `NFL_EXIT`, `NCAAF_NONE` |
| `asof_n`, `asof_rate`, `league_rate`, `cut_q80`, `flag` | int/float/bool | §6 |
| `feature_asof_date` | str | last date contributing history (must be < `slate_date`) |
| `bound_pp` | float | Δp(event) × cost from §4 for that sport (static table) |
| `ladder_has_exit_component` | bool | from CLA-509 lint |
| `lint` | str | `OK`, or `EXIT_TAIL_UNMODELLED` when `flag` and not `ladder_has_exit_component` (informational only) |
| `mid`, `ask` | float | pre-bet quote (when on the pool) |
| `postmortem_tag` | str/null | §7, filled after settlement |

---

## 10. Hypotheses for Maya (logged, not promoted)

- **H1 (MLB, P/PA vs short-start rate).** On real K floors, high as-of P/PA leans negative (−2.3 ± 1.7, same sign in both halves) while the short-start rate leans positive. The test is 2027 regular-season floors at mid 0.85+, pre-registered direction negative, t ≥ 3.0 needed. Expected power is low (§4), so this is a shadow note only.
- **H2 (NHL, PP1 penalty drawers are under-dispersed in the production SOG pmf).** Both YES floors (−3.3 ± 1.8) and NO ceilings (−3.6 ± 1.6) miss more than the model. The test is a variance-inflation fit of the pmf for PP1 drawers on Dec 23–Jan games once they are unsealed. NHL props are not on Kalshi tickets, so the value is Dabble-only.
- **H3 (dead end).** Opponent foul or penalty trouble as a teammate or opponent boost. In the NBA it is real when realised (+1.9 ± 0.75 points) but not pre-game [R]. NHL drawn-penalty volume is already in the whistle bound. Closed.

Multiple-testing ledger for this brief: 16 looks (NHL 7, MLB 8, NFL 1). Promotions: 0.

---

## 11. Promotion criteria (unchanged house bar)

A trouble-rate input may move a live leg probability only if all of these hold:
1. It reaches forward t ≥ 3.0 on real-leg residuals vs the mid, in the pre-registered direction (flagged YES floors miss more), on unsealed data after the frozen thresholds above.
2. It has the same sign in both halves of the forward window.
3. It gives a walk-forward Brier gain overall and on at least 60% of dates.
4. It has at least 400 flagged real legs.
5. It has been counted in the multiple-testing ledger, the untouched holdout was not touched, and Blaine has signed off.

Given §4, this family should be **closed**: no further foul-trouble briefs in any of the six sports. Exit truncation work should go to the exit-mixture ladders that CLA-509 recommends.

# CLA-500 — Cross-sport transfer: catchable target rate

**Brief:** CLA-500 (research only). **Written:** 2026-12-27/28, Pacific time. **Runner:** Claude Code with inline `jq` (`python3` refused; the Python prototype is unexecuted). **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only.

## Executive summary

1. The idea behind catchable target rate carries over to every core sport in the same form: **count = opportunities × conversion**. The analogs are targets × catch rate (NFL, NCAAF), 3PA × 3P% (NBA, NCAAB), shot attempts × on-net share and SOG × shooting % (NHL), and balls in play × hit rate (MLB).
2. **What transfers is a modelling rule, not an edge.** Conversion regresses much faster than volume. A rating built on raw per-game counts is biased by conversion luck. NCAAF receptions per game ran **+12% (cold catchers) to −16% (hot catchers)**, z ≈ 6. NBA made threes per game ran **+24% / −7%**, z ≈ 7. Volume × shrunk conversion was flat across terciles in both sports (0.94/0.95/0.94 and 1.03/0.99/1.06).
3. **The market and the production NHL model already handle it.** Against Kalshi mids on 2,602 NBA threes legs the 3P% tercile is non-monotone, and hot shooters' 80c+ YES floors *beat* the mid (+5.6 ± 2.0 pp, game-clustered). On 168 placed NHL NO-goal legs the ask beat both a raw-rate and a decomposed model on Brier in every tercile. Against the production NHL v3 SOG pmf, on-net share gives no monotone floor signal (90%+ floors: +3.6 / −2.6 / +0.7 pp vs rating).
4. NFL, the source sport, stays null after four briefs (CLA-129, CLA-219, CLA-314, CLA-408). Catch proxies add nothing to a target-volume model. Misses are volume collapses (49%), not catch shortfalls (18%).
5. **Decision: no leg-probability change and no veto in any sport.** Two shadow uses are worth wiring: (a) a **model-hygiene lint** that flags any in-house rating (Dabble picks, booster builder, pool `model_p`) that disagrees by more than 10% with volume × shrunk conversion, and (b) a **cross-sport VOLUME / CONVERSION / OTHER miss class** for post-mortems. Schema `cla500.conv.v1`; prototype in `CLA-500_scripts/`.
6. One lean is worth a forward look. NHL right-tail SOG YES legs (P 0.05–0.35) of high-conversion shooters ran below mid-tercile shooters in all three windows (−0.7 to −2.7 pp). It is not monotone against the low tercile. It stays a shadow flag only.
7. Nothing here goes into live tickets, Dabble slips or live code without Blaine's yes and a forward t ≥ 3.0. Dec 27+ results stayed sealed. One NCAAF game dated Dec 27 UTC entered a raw extract; it was dropped before any analysis (§1.3).

---

## 1. Scope, data and rules followed

### 1.1 What was run (all inline jq, all verified by re-reading outputs)

| # | Test | Input (no databases) | Rows |
|---|---|---|---|
| A | NHL SOG floors, right tail and ceilings vs the production v3 pmf, by as-of on-net share | `CLA-068_scripts/joined.jsonl` (production pmf + outcome + as-of features, 49 slates Oct 21–Dec 21) | 12,861 skater-games; 4,296 floor legs |
| B | NHL placed NO-goal legs vs ask, by finishing luck | `CLA-453_scripts/legs453.jsonl` (`KXNHLGOAL`) + `CLA-068_scripts/games.jsonl` | 185 unique priced legs, Dec 8–22 |
| C | NHL game totals vs two baselines, by team shooting % | `CLA-068_scripts/games.jsonl` | 324 games, Nov 8–Dec 22 |
| D | NCAAF receptions: reliability and baselines, by as-of catch rate | `data/raw/cfb/summary/*[0-9].json` play text (new extract) | 19,477 pass plays, 5,220 receiver-games, 313 games |
| E | NBA threes: baselines by as-of 3P% | `CLA-067_scripts/pg.jsonl` | 2,949 player-games |
| F | NBA Kalshi threes legs vs mid, by as-of 3P% | `CLA-053_scripts/nba_panel_box.jsonl` | 2,602 legs, Dec 3–25, 15 dates |
| — | NFL, MLB, NCAAB | Prior briefs and catalog only (§3.6–3.8) | — |

The exact programs are in `CLA-500_scripts/README.md` (P1–P18).

### 1.2 Leak control

- Every as-of quantity uses games on strictly earlier dates for the same player or team. The NCAAF as-of counts use the receiver's earlier games only (one game per team per date). The NHL production pmf rows carry `features_asof` before the game date (CLA-068 §3.4).
- Tercile cuts come from an earlier window (NHL on-net share: the tune window before Nov 8) or from feature-only order statistics that use no outcomes (NCAAF, NBA, NHL goals).
- None of these tests is a fitted walk-forward model. They are calibration-by-cell comparisons of pre-game baselines and prices against outcomes, with date- or game-clustered errors. No parameter was tuned on the scored rows. All shrinkage constants were set a priori: NCAAF k = 20 targets, NBA k = 200 3PA, NHL shooting k = 200 SOG, NHL on-net from CLA-068.

### 1.3 Holdout

Results for games from Dec 27, 2026 on are sealed. The NCAAF play-text extract (`cfb_pass_plays.jsonl`) first included one game dated 2026-12-27 UTC (56 plays). One summary pass printed aggregate completion counts that included it. Every analysis program filters `d < "2026-12-27"`, and the saved extract was overwritten with pre-Dec-27 rows only. All other inputs end on or before Dec 25 (NBA) or Dec 22 (NHL).

### 1.4 Not verified

- Whether the Kalshi NBA threes mid, the Kalshi NHL goal ask, or any book is built from raw per-game rates or from a decomposed model. Only the outcome pattern was tested.
- Which in-house models (the Dabble pick engine, `tail_total_boosters.py`, the pool `model_p`) use raw per-game rates. The lint in §5 is built to find out. No production code was read for this brief.
- NCAAF player props. The placed-leg panel has 13 NCAAF legs, none of them player props. Kalshi NCAAF prop availability was not checked; I did not call any trading API.
- FTN `is_catchable_ball`, the true NFL statistic. It sits outside the allowed directory and remains unread (CLA-129, CLA-219).

---

## 2. The mechanism and why it should transfer

A counting prop has two parts. **Volume** is targets, attempts or shots: it is set by role, minutes, script and coaching. **Conversion** is catches per target, makes per attempt, or SOG per attempt: it mixes a skill component with a large binomial-noise component. Volume persists from game to game; conversion persists much less.

- NCAAF (this brief): split-half r for catch rate was **0.31** at about 19 targets per half, against **0.43** for targets per game (143 receivers). The cross-player SD of catch rate (0.136) was barely above binomial noise (0.109).
- NFL (CLA-129): WR catch rate split-half r 0.35 at 46 targets, falling to 0.17 once depth of target is removed. About 234 targets are needed for the rate to be half signal.
- NHL (CLA-068 §5.1): shrinking blocked and missed rates harder than volume was the whole gain; lighter shrinkage hurt (+25 ×10⁻⁴ deviance).
- MLB (CLA-070 §4.1): within a start, CSW is "nearly all sampling noise".

The consequence: **a raw per-game count overrates players whose recent conversion ran hot and underrates cold ones.** Volume × shrunk conversion removes that bias. Whether this gives *us* an edge depends on the price source. If Kalshi or Dabble price from raw rates, a decomposed model wins. If they already shrink, it only protects our own ratings from the bias. The tests below measure both.

---

## 3. Results by sport

### 3.1 NHL shots on goal (attempts × on-net share)

On-net share `cv = 1 − blocked rate − missed rate` (CLA-068 NHL-01 shrinkage). Tercile cuts from the tune window: 0.452 / 0.511. The baseline is the **production v3 SOG pmf**.

**Floors (P(SOG ≥ k) ≥ 0.80, rungs 1–4; nearly all are 1+ SOG):**

| Window | Band | Tercile | n | Hit | Rated | Gap (pp, date-clustered) | Brier |
|---|---|---|---|---|---|---|---|
| Test | 90%+ | Low conversion | 133 | 96.2% | 92.7% | +3.6 ± 1.7 | 0.0379 |
| Test | 90%+ | Mid | 294 | 89.5% | 92.1% | −2.6 ± 2.0 | 0.0951 |
| Test | 90%+ | High | 355 | 94.1% | 93.4% | +0.7 ± 1.1 | 0.0547 |
| Test | 80–90% | Low | 397 | 83.1% | 84.4% | −1.3 ± 1.9 | 0.1387 |
| Test | 80–90% | Mid | 1,003 | 86.1% | 85.0% | +1.1 ± 1.0 | 0.1186 |
| Test | 80–90% | High | 1,133 | 85.0% | 84.7% | +0.3 ± 1.1 | 0.1271 |
| Tune | 90%+ | L / M / H | 46 / 105 / 106 | 93.5 / 95.2 / 95.3% | 92.5 / 92.4 / 93.5% | +1.0 / +2.9 / +1.8 | — |
| Tune | 80–90% | L / M / H | 125 / 292 / 307 | 86.4 / 88.7 / 88.9% | 84.2 / 85.0 / 84.6% | +2.2 / +3.7 / +4.3 | — |

Reading: there is no monotone pattern, and the low-conversion tercile is the *best* 90%+ cell in the test window. A "low on-net share = risky floor" veto is contradicted. This matches CLA-068 §5.3: the decomposition left 90%+ floors at 93.4–93.6% in every variant.

**Right tail and ceilings (test window, rungs 2–6):**

| Class | Low | Mid | High |
|---|---|---|---|
| Tail YES, P 0.05–0.35: n, hit vs rated, gap | 5,854: 18.1 vs 16.7, +1.5 ± 0.5 | 6,603: 18.1 vs 16.5, +1.7 ± 0.5 | 6,934: 16.4 vs 16.7, −0.3 ± 0.6 |
| NO ceilings, P ≥ 0.85: n, gap | 8,362: −0.1 ± 0.2 | 6,492: −0.4 ± 0.2 | 6,337: −0.2 ± 0.2 |

Tail YES, rungs 3–6, by window (gap vs rated, pp):

| Window | Low | Mid | High |
|---|---|---|---|
| Tune (to Nov 7) | +1.0 ± 1.6 (1,223) | +3.5 ± 1.3 (1,773) | +0.8 ± 1.3 (1,850) |
| Nov 8–30 | −0.1 ± 0.7 (2,246) | −0.0 ± 0.5 (3,177) | −0.7 ± 0.7 (3,382) |
| Dec 1–21 | +2.5 ± 1.1 (1,629) | +2.7 ± 0.7 (2,255) | +0.9 ± 0.9 (2,587) |

Reading: the high-conversion tercile sits 0.7 to 2.7 points below the mid tercile in all three windows. That is the expected sign: hot on-net shooters regress at the top rungs, as NFL catch heat did (CLA-129). It is not monotone against the low tercile, and rows repeat within a player-game across rungs. **Shadow lean only (H-NHL-1).** NO ceilings are calibrated in every tercile.

### 3.2 NHL goals (SOG × shooting %): placed NO-goal legs

The 189 unique priced `KXNHLGOAL` NO legs in the placed panel (Dec 8–22, 6 slates) were matched to as-of goals and SOG; 185 joined, and the outcome agrees with the box on all 185. Rung 1 ("no goal"): 168 legs, ask 0.886, hit 90.5%. Rung 2 ("under 2 goals"): 17 legs, ask 0.933, hit 17/17.

Finishing luck is defined as `fl = (goals − SOG × position league shooting %) / games`. Rung-1 legs by tercile, 56 each:

| | Cold finishers | Mid | Hot finishers |
|---|---|---|---|
| Finishing luck (goals/game) | −0.084 | −0.007 | +0.088 |
| Raw shooting % | 5.4% | 10.1% | 16.3% |
| SOG per game | 1.50 | 1.33 | 1.63 |
| Mean ask (NO) | 0.888 | 0.899 | 0.870 |
| Raw-rate model P(NO) = exp(−goals/game) | 0.915 | 0.878 | 0.773 |
| Decomposed P(NO) = exp(−SOG/game × shrunk sh%) | 0.854 | 0.872 | 0.826 |
| Hit | 94.6% | 85.7% | 91.1% |
| Hit − ask, date-clustered (6) / game-clustered | +5.8 ± 3.2 / ± 3.1 | −4.2 ± 3.5 / ± 4.7 | +4.1 ± 2.8 / ± 3.7 |
| Brier: ask / decomposed / raw | 0.0572 / 0.0661 / 0.0610 | 0.1257 / 0.1316 / 0.1346 | 0.0787 / 0.0789 / 0.0911 |

Reading:

- The ask is nowhere near a raw-rate price. For hot finishers the raw model says 0.773 and the ask is 0.870. The ask has shrunk finishing luck at least as hard as the decomposed model.
- The ask has the best Brier in every tercile ("mid/ask is the leg probability" holds here too).
- Hit-minus-ask is non-monotone. These are bot-selected legs (selection bias), on 6 slates.
- **No NO-goal rule from shooting %.**

### 3.3 NHL game totals (team shooting % luck): the booster angle

As-of combined shooting % of both teams' games; 324 games with at least 10 prior games per team; league shooting % 0.114. Ratios are realised goals over baseline, date-clustered SE.

| | Cold | Mid | Hot |
|---|---|---|---|
| Combined as-of shooting % | 10.8% | 11.4% | 12.2% |
| Goals-rate baseline (GF/GA per game) | **1.092 ± 0.038** | 0.927 ± 0.033 | **0.955 ± 0.035** |
| Shots × league shooting % | 1.031 ± 0.035 | 0.924 ± 0.033 | 1.022 ± 0.038 |
| Games with 8+ goals | 27.8% | 16.7% | 27.8% |
| Games with 3 or fewer goals | 10.2% | 19.4% | 8.3% |

Reading:

- A goals-for/against-per-game total is biased in the expected direction at the extremes: cold +9%, hot −4.5%, cold minus hot z ≈ 2.6. Shots × league shooting % removes it (1.031 vs 1.022).
- The mid tercile is low under both baselines, so the pattern is not cleanly monotone.
- **The tails do not move.** 8+ goal games are 27.8% in both the cold and hot terciles. For the NHL "NO Over 9.5" boosters this means team shooting % is not a booster filter. It is a reason to check that the booster's mean total is built from shots, not raw goals per game (lint R1).

Shootout goals are excluded from these sums. Kalshi's total rule for shootouts was not checked.

### 3.4 NCAAF receptions (targets × catch rate): the closest sibling of NFL-03

ESPN box scores for college games have no targets column (labels REC/YDS/AVG/TD/LONG). The drive play text does name the target ("pass incomplete short right to #27 C.Settles"), the same route CLA-219 used for NFL.

- Extract: 19,477 pass plays in 313 games (Oct 27–Dec 26). 18,560 have a named target; 487 of 498 interceptions have none.
- League catch rate on named targets is 0.624.
- 2,111 plays are marked defended and 1,825 hurried. The text never says "thrown away", so a true catchable flag cannot be built; "defended" is the only quality marker.

**Reliability (split-half, odd vs even games, 143 receivers with ≥ 12 targets per half):** catch rate r = 0.31; targets per game r = 0.43; catch-rate SD 0.136 vs binomial 0.109.

**Next-game outcome by as-of shrunk catch rate** (k = 20 toward 0.624). Rows with ≥ 2 prior games and ≥ 10 prior targets; cuts 0.597 / 0.656; about 320 rows per tercile.

| | Low catch | Mid | High catch |
|---|---|---|---|
| As-of shrunk catch rate | 0.549 | 0.628 | 0.700 |
| Next-game catch rate | 0.567 | 0.609 | 0.693 |
| Next-game targets / as-of targets per game | 0.911 | 0.983 | 0.951 |
| Receptions / **raw receptions per game** | **1.121 ± 0.035** | 0.946 ± 0.029 | **0.840 ± 0.027** |
| Receptions / (targets per game × **shrunk** catch) | 0.942 ± 0.033 | 0.954 ± 0.029 | 0.941 ± 0.030 |
| Receptions / (targets per game × league catch) | 0.827 ± 0.031 | 0.959 ± 0.030 | 1.055 ± 0.033 |
| Same, ≥ 3 prior games: raw / shrunk / league | 1.166 / 0.992 / 0.869 | 0.998 / 1.004 / 1.008 | 0.871 / 0.970 / 1.092 |

Reading:

- In college, catch rate is **partly real**: the league-rate column rises across terciles, and next-game catch rate tracks the shrunk value almost exactly. It is **partly luck**: raw receptions per game overstates hot catchers by about 16%. k = 20 targets is about right; the shrunk column is flat.
- The shrunk column sits about 5% under 1 at ≥ 2 games, from target-volume regression (0.91–0.98), not conversion.
- Translation to a leg: a hot catcher rated on 4.0 raw receptions per game has a true mean near 3.4. Under a Poisson approximation P(2+) falls from 0.908 to 0.849, about **−6 pp** at a floor. A cold catcher at the same raw rate is under-rated by a similar amount.
- Naive Poisson floors on raw receptions per game (rpg ≥ 4, 2+ receptions) hit 91.5 / 86.0 / 90.1% against 94.7 / 94.8 / 96.7% rated. The naive model is overconfident everywhere, and the tercile pattern is not monotone on 59–203 legs. No floor rule follows.
- No NCAAF receiving prices exist on disk, so whether a book or Dabble prices from raw rates is untested.

### 3.5 NBA threes (3PA × 3P%)

**Baselines (`CLA-067_scripts/pg.jsonl`, 2026-27 through Dec 25; ≥ 5 prior games and ≥ 30 prior 3PA; cuts on raw as-of 3P% 0.324 / 0.385; league 0.355):**

| | Cold shooters | Mid | Hot shooters |
|---|---|---|---|
| n | 975 | 976 | 998 |
| As-of raw 3P% → next-game 3P% | 27.7% → 35.4% | 35.3% → 35.2% | 42.8% → 38.0% |
| Next 3PA / as-of 3PA per game | 0.985 | 0.999 | 1.040 |
| 3PM / raw 3PM per game | **1.242 ± 0.037** | 0.995 ± 0.023 | **0.929 ± 0.020** |
| 3PM / (3PA per game × shrunk 3P%, k = 200) | 1.026 ± 0.031 | 0.990 ± 0.023 | 1.059 ± 0.022 |
| 3PM / (3PA per game × league 3P%) | 0.980 ± 0.029 | 0.989 ± 0.023 | 1.114 ± 0.024 |
| 1+ threes, raw ≥ 2 per game: n, hit, raw P, decomposed P | 86: 89.5%, 89.7, 92.1 | 455: 87.0%, 90.8, 90.8 | 598: 88.3%, 92.3, 89.6 |

Reading:

- Cold shooters regress almost fully to league; hot shooters keep about 40% of their excess and shoot more often next game. Raw makes per game overrate hot shooters by about 7% and underrate cold ones by 24% (z ≈ 7).
- Volume × shrunk 3P% is close to flat. A little hot-shooter skill is still left (1.059), so k = 200 shrinks slightly too hard.
- On the 1+ floor, the decomposed model is closer than the raw model for the hot tercile (89.6 vs 92.3 against 88.3% realised).

**Against Kalshi mids (2,602 threes legs, Dec 3–25, 15 slates; gap = hit − mid):**

| Side, band | Cold | Mid | Hot |
|---|---|---|---|
| YES, mid ≥ 0.80 | 51 legs, +6.4 ± 3.7 | 196, −1.3 ± 2.2 | 176, **+5.6 ± 2.0** |
| YES, mid < 0.80 | 125, +4.9 ± 3.4 | 128, −5.6 ± 4.1 | 159, +1.6 ± 4.0 |
| NO, mid ≥ 0.80 | 317, +0.9 ± 2.0 | 443, +3.7 ± 1.3 | 406, −1.4 ± 1.8 |
| NO, mid < 0.80 | 170, +0.8 ± 3.6 | 228, +1.8 ± 2.9 | 203, −6.0 ± 3.3 |

(± is game-clustered; date-clustered errors are similar or smaller.)

Reading:

- If the mid were built on raw rates, hot shooters' YES legs would *under*-hit and their NO legs *over*-hit. The data show the reverse: hot YES floors +5.6, hot NO ceilings −1.4 and −6.0.
- The cold tercile also beats the mid on YES, so the YES pattern is U-shaped. That points to cell noise or selection, not conversion.
- No cell passes a 12-cell Bonferroni (|z| ≥ 2.87) with game clustering.
- **The mid does not carry the raw-rate bias. No threes rule from 3P%.** If anything, do not fade hot shooters' floors (H-NBA-1, shadow).

**Assists and rebounds (the other NBA analogs: potential assists × teammate conversion, rebound chances × conversion).** True tracking data is not on disk. CLA-067 tested the box proxies (`ipa`, implied potential assists per assist; `astpool`) and rejected both in every region. No new test was possible here.

### 3.6 NFL: the source sport (prior evidence, not re-run)

| Brief | Result |
|---|---|
| CLA-129 | No catch proxy improved walk-forward Brier at any of 12 rungs (120 tests, none at t ≥ 2). "Projected targets × catch proxy" equals projected targets alone. Catch heat regresses (hot streak 8+ receptions 13.0% vs 17.6% rated). |
| CLA-219 | Play-text "uncatchable-like" rate does not persist (team r −0.02). Catch notes rank legs but fail as haircuts. |
| CLA-314 | Rules reduce to deepest rung + 8–10 targets per game + one leg per player. Gate plus box rating 0.96+ hit 96.4% (909 legs). |
| CLA-408 | 565 real receiving legs. Missed YES player-games: 49% volume collapse, 18% catch shortfall, 33% other. Pre-game catch rate 0.644 on misses vs 0.658 on hits. |

The cross-sport results match the NFL pattern: decomposing helps a raw-rate baseline but adds nothing against a volume model or the market.

### 3.7 MLB (design only; off-season)

Analogs:
- Hits = balls in play × (1 − out rate) plus home runs; BABIP is the conversion. "Catchable ball" literally becomes "fieldable ball".
- Strikeouts = pitches × CSW, or batters faced × K%.
- Total bases = BIP × damage per BIP.

**Data:** `research/mlb_specialist/backtests/*.json` (K and outs walk-forward 2024–2026), one day of Statcast in `research/mlb_specialist/samples/sc.csv` (slim copy in `CLA-070_scripts/sc_slim.jsonl`), and full schedules for 2023–2025 (CLA-063). There are no per-batter season box tables on disk that I found, and no 2026-27 games until spring.

**Prior:** CLA-070 found CSW is mostly noise within a start, and the K bundle containing it left 90%+ floors unchanged (94.56% → 94.37%). BABIP is the textbook fast-regressing conversion, so the raw-rate bias should be large for batter hits props and absent from good books.

**Expected effect:** batter 1+ hit floors (the usual 80–90c YES leg) rated off raw hits per game would overrate hot-BABIP batters by roughly the NCAAF magnitude. Pitcher K floors are already built from K% with shrinkage in the specialist model.

### 3.8 NCAAB (research only; excluded from live tickets)

Analogs are player threes (3PA × 3P%) and team totals (team and opponent 3P% luck). `data/cbb/summaries/*.json` carry full box scores and play-by-play, and `CLA-061_scripts/feat.jsonl` and `CLA-069_scripts/game_feats_2027.jsonl` already hold as-of shot-mix features with the DraftKings close. Not run here: NCAAB legs are excluded from live tickets, and the NBA result says the price source already shrinks.

---

## 4. Cross-sport transfer table

| Sport | Analog (volume × conversion) | Data on disk | Raw-rate bias measured | Against price / production | Expected effect on leg hit probability | Decision |
|---|---|---|---|---|---|---|
| NFL | Targets × catch rate (FTN `is_catchable_ball` ideal) | nflverse weekly, ESPN text; FTN unreadable | Catch heat regresses (CLA-129) | Null on floors; misses are volume (CLA-408) | None beyond the volume gate | Keep CLA-314 volume gate; no catch rule |
| NCAAF | Targets × catch rate from play text | 313 ESPN summaries (this brief) | **+12% / −16%**, z ≈ 6; shrunk flat | No prices on disk | −6 pp at a 2+ floor for a hot catcher **if** priced off raw rates | Lint only; test if NCAAF props appear |
| NBA | 3PA × 3P%; potential assists × teammate conversion; rebound chances × conversion | Box + play-by-play; no tracking | **+24% / −7%**, z ≈ 7; shrunk near flat | Mid does not carry the bias; hot YES floors beat mid (+5.6 ± 2.0) | None vs mid | Lint only; H-NBA-1 shadow |
| NHL | Attempts × on-net share (SOG); SOG × shooting % (goals); team SOG × sh% (totals) | 600 games play-by-play, production pmf | Decomposition beats raw (CLA-068, t 4.4); team totals +9% / −4.5% | Production SOG: no monotone floor signal; NO-goal ask beats both models | None on floors; possible −1 to −3 pp at high-conversion right tail | H-NHL-1 shadow; booster lint |
| MLB | BIP × hit rate (BABIP); pitches × CSW | Backtests + 1 day Statcast | Not measurable now | CSW bundle null on floors (CLA-070) | Batter hit floors off raw rates overrate hot BABIP | Design; test at 2027 opening |
| NCAAB | 3PA × 3P%; team 3P% luck in totals | Full summaries | Not run | Not run | Research only | Not for live tickets |

---

## 5. What to build (shadow only)

### 5.1 Feature definitions

All counts come from games strictly before the prediction timestamp, in the current season, and the same position group sets the league rate.

| Feature | Definition |
|---|---|
| `opps_pg` | as-of opportunities per game: targets (NFL/NCAAF), 3PA (NBA/NCAAB), shot attempts (NHL SOG), SOG (NHL goals), BIP (MLB) |
| `shrunk_conv` | `(conv + k·lg) / (opps + k)`; k: NCAAF 20 targets, NFL 47 (WR) / 195 (TE), NBA 200 3PA, NHL goals 200 SOG, NHL on-net 150 blocked / 300 missed (CLA-068), MLB 300 BIP (untested) |
| `decomposed_mean` | `opps_pg × volume_mult × shrunk_conv`; `volume_mult` is whatever minutes / pace / opponent factor the caller already applies to volume. Conversion is not opponent-adjusted |
| `raw_rate_mean` | `conv / games` |
| `conv_luck_z` | `(conv/opps − shrunk_conv) / sqrt(lg(1 − lg)/opps)` |
| `conv_tercile` | fixed cuts from an earlier window: NBA raw 3P% 0.324 / 0.385; NCAAF shrunk catch 0.597 / 0.656; NHL on-net share 0.452 / 0.511 |
| `inhouse_rate_bias` | `inhouse_mean / decomposed_mean − 1`, where `inhouse_mean` is the mean behind our own rating (Dabble pick engine, booster builder, pool `model_p`) |

### 5.2 Rules (shadow; none changes a probability or blocks a leg)

- **R1, model-hygiene lint.** Emit `lint_model_rate_bias = true` when `|inhouse_rate_bias| > 0.10`, with at least 5 games and 30 opportunities. Purpose: find in-house ratings that inherit raw-rate bias. In NBA threes and NCAAF receptions a raw rate is off by 7–24% at the terciles, which a 10% tolerance catches. Action on a flag: report to Blaine and the model owner; no ticket change.
- **R2, NHL right-tail lean (H-NHL-1).** On NHL SOG YES legs with P 0.05–0.35 and `conv_tercile = T3hot`, log `tail_conv_hot = true`. Forward-test the gap against mid-tercile legs. No ordering change until promotion.
- **R3, NBA hot-shooter floors (H-NBA-1).** On NBA threes YES legs with mid ≥ 0.80 and `T3hot`, log the flag. The hypothesis is that these legs do **not** under-hit the mid, which guards against a future "fade hot shooters" rule. Forward-test only.
- **R4, post-mortem miss class (all sports).** For each missed YES floor, classify it:
  - **VOLUME:** realised opportunities < 0.75 × expected.
  - **CONVERSION:** volume held, but conversion was more than 1 binomial SD under `shrunk_conv`.
  - **OTHER:** neither (yardage per catch, voids, scoring inside the count).
  
  Report the share of each class per sport per week. CLA-408's NFL split (49 / 18 / 33) is the reference.

Standing rules are unchanged:
- Protected Picks stays on every Kalshi parlay, and *PROT stays on every YES player prop.
- Dabble slips stay at exactly 16 legs.
- When a safer ceiling rung is at its exposure cap, switch players rather than drop to a tighter rung.
- These rules add no NO-ceiling trap and no NCAAB leg.

### 5.3 Pseudocode

```
for leg in candidate_pool:                       # pre-bet, GET-only data
    a = asof_counts(leg.player, leg.stat, before=leg.asof_ts)   # strictly prior games
    if a.games < 5 or a.opps < 30: continue
    k  = SHRINK_K[(leg.sport, leg.stat)]
    sc = (a.conv + k*a.lg) / (a.opps + k)
    dm = (a.opps / a.games) * leg.volume_mult * sc
    row = {schema: "cla500.conv.v1", ..., decomposed_mean: dm,
           raw_rate_mean: a.conv/a.games, conv_luck_z: z(a, sc),
           conv_tercile: tercile(raw_or_shrunk, CUTS[...]),
           inhouse_rate_bias: leg.inhouse_mean/dm - 1 if known,
           lint_model_rate_bias: abs(bias) > 0.10,
           action: "SHADOW_ONLY", result: null}
    append(shadow_file(leg.slate_date), row)     # immutable, written before tip
after settlement:
    fill result and miss_class(expected_opps, realised_opps, sc, realised_conv)
```

The standard-library implementation is `CLA-500_scripts/conv_decomp_shadow.py` with `test_conv_decomp_shadow.py` (8 tests). **Both are unexecuted.**

### 5.4 Shadow output schema `cla500.conv.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | string | `cla500.conv.v1` |
| `sport`, `stat` | string | e.g. `nba`, `threes`; `nhl`, `sog` |
| `ticker` | string/null | Kalshi ticker when the leg is Kalshi |
| `player`, `game_id`, `side`, `rung` | | |
| `asof_ts` | ISO time | Prediction timestamp; every count is strictly earlier |
| `games`, `opps_per_game`, `raw_conv`, `shrunk_conv`, `conv_luck_z`, `conv_tercile` | numbers/string | §5.1 |
| `decomposed_mean`, `raw_rate_mean`, `inhouse_mean`, `inhouse_rate_bias` | numbers/null | |
| `lint_model_rate_bias` | bool | R1 |
| `mid`, `ask` | numbers/null | Quote at write time |
| `action` | string | Always `SHADOW_ONLY` |
| `result`, `miss_class` | int/null, string/null | Filled only after settlement |

---

## 6. Impact on each pipeline

- **Protected star floors (*PROT YES).** No change. Against production NHL and against the NBA mid, conversion terciles do not predict floor misses. In NFL, the volume gate (CLA-314) and the *PROT ≥ 0.90 receiving floor proposal (CLA-408, pending Blaine) are the levers.
- **Right-tail breakouts.** The only lean is NHL high-conversion shooters at the top SOG rungs (−0.7 to −2.7 pp vs the mid tercile). NFL catch heat showed the same sign (CLA-129). The NBA threes data do not show it against the mid.
- **Independent extreme tail-total boosters.** Team shooting-% luck biases a goals-per-game NHL total by up to about 9% at the cold tercile but leaves the 8+ goal frequency unchanged (27.8% vs 27.8%). Booster filters stay goalie / xG / referee. R1 should check that `tail_total_boosters.py` builds its mean from shots, not raw goals per game (not verified).
- **Dabble 16-leg accuracy.** Dabble picks come from our own ratings, so R1 matters most here. If the pick engine rates More/Less from raw per-game rates, hot converters get "More" too often. The test is in §7; the 16-leg count is unchanged.
- **Combo multiplier efficiency.** No effect. Conversion luck is not a correlation driver. The one shared component is a common QB or team shooting % among same-game legs; CLA-314 measured teammate dependence at 0.03.
- **Pre-bet and post-mortem auditing.** R4 gives every sport the same VOLUME / CONVERSION / OTHER attribution, so the "catch shortfall" share can be compared across sports and weeks.

---

## 7. Test plans per sport (forward, chronological)

All plans:
- Write shadow rows before tip, grade after settlement, and cluster by game.
- Use the Dec 27+ window as the forward record. It stays untouched for research until it is opened as a forward test under the ledger.

1. **NBA (highest volume).**
   - R1 lint on every Dabble NBA threes / points / assists candidate: share flagged; hit of flagged More picks vs unflagged at matched Dabble lines.
   - H-NBA-1: hot-tercile 80c+ threes YES legs vs mid. Success means the gap ≥ 0 at game-clustered t ≥ 2 over ≥ 300 legs. Failure means a negative gap at t ≤ −2, which would *support* a fade rule; that also needs t ≥ 3.
2. **NHL.**
   - H-NHL-1: high- vs mid-tercile right-tail SOG YES, gap difference against the production pmf and against the Kalshi mid where SOG ladders are quoted. Target ≥ 3,000 tail legs; promotion needs t ≥ 3 on a pre-registered difference.
   - Booster lint: the decomposed total vs the booster mean on every NHL booster candidate.
   - Dabble NHL SOG: `CLA-068_scripts/dabble_legs_joined.jsonl` (198 graded legs) is a first retrospective check of R1 on Dabble picks.
3. **NFL.** Keep CLA-314 / CLA-408 as the live research line. Add the R4 miss class to the weekly post-mortem. Read FTN `is_catchable_ball` if Blaine moves the files inside the repo; that is the only untested piece of the source idea.
4. **NCAAF.** Bowl season and the playoff only. Run the R1 lint if any NCAAF receiving prop (Kalshi or Dabble) is quoted, and compare raw-rate vs decomposed vs quote on settled legs. With 3–6 games per team, k = 20 targets is the setting.
5. **MLB (2027 opening).** Build per-batter BIP / hit tables from Statcast as games arrive. Test raw hits-per-game vs BIP × shrunk BABIP (k about 300 BIP) on 1+ hit floors against the Kalshi mid. Re-score the specialist K bundle with strict CSW (CLA-070 A3).
6. **NCAAB (research only).** Team 3P% luck vs DraftKings close on tail totals with `CLA-069` features. It cannot reach live tickets under the current exclusion.

---

## 8. Promotion criteria

A rule from this brief can move past shadow only if all of these hold:

1. Blaine has seen it and said yes.
2. It is pre-registered: rule, cells and direction written before the forward window opens.
3. The forward record has game-clustered t ≥ 3.0 against the **Kalshi mid** (or the Dabble line for Dabble picks), not against an in-house baseline.
4. It is positive in each of the first two forward halves.
5. It adds Brier improvement over the mid on the affected legs, with no loss on the unaffected ones.
6. It is counted in the multiple-testing ledger (§9) and evaluated against one untouched holdout.
7. It is paper-tested on single contracts first.

R1 and R4 are diagnostics, so they need only Blaine's yes to run in shadow. They never alter a probability.

---

## 9. Multiple-testing ledger entries (this brief)

| # | Family | Cells | Best cell, z (clustered) | Status |
|---|---|---|---|---|
| L1 | NHL SOG floors × on-net tercile vs production | 12 | +3.6 ± 1.7 (low tercile, z 2.1; wrong sign for a veto) | Null |
| L2 | NHL tail YES / ceilings × tercile | 6 | High vs others, about −1.8 pp (z ≈ 2) | Shadow lean H-NHL-1 |
| L3 | NHL tail YES by window | 9 | Same lean, 3 of 3 windows vs mid tercile | Shadow lean |
| L4 | NHL NO-goal legs × finishing tercile vs ask | 3 + model Brier | Non-monotone | Null |
| L5 | NHL team shooting % × total baselines | 2 baselines × 3 + 2 tails | Raw-rate bias z ≈ 2.6; tails flat | Lint only |
| L6 | NCAAF baselines × catch tercile | 3 baselines × 3 × 2 cuts | Raw-rate bias z ≈ 6 | Modelling rule (not a market edge) |
| L7 | NCAAF naive floors × tercile | 2 × 3 | Non-monotone | Null |
| L8 | NBA threes baselines × 3P% tercile | 3 × 3 + floors | Raw-rate bias z ≈ 7 | Modelling rule |
| L9 | NBA threes legs × tercile vs mid | 12 | Hot YES 80+ +5.6 ± 2.0 (z 2.8, fails 12-cell Bonferroni) | Shadow H-NBA-1 |

Nine families and about 75 cells. No market-relative cell reaches t ≥ 3.

---

## 10. Verified facts vs hypotheses

**Verified (measured here):**
- The raw-rate bias in NCAAF receptions and NBA threes, and the flatness of the shrunk decomposition (§3.4, §3.5).
- Kalshi NBA threes mids and NHL NO-goal asks do not carry that bias in the outcome pattern (§3.2, §3.5).
- Production NHL SOG floors show no monotone on-net-share signal (§3.1).
- Team-shooting-% tails are flat (§3.3).
- All joins were checked against box outcomes: 0 mismatches for NBA threes (2,602) and NHL goals (185, after reading the rung suffix).

**From prior briefs (cited, not re-run):** the NFL results (CLA-129/219/314/408), the NHL decomposition gain (CLA-068), the MLB CSW noise (CLA-070), and the NBA tracking-proxy rejections (CLA-067).

**Hypotheses (not established):**
- H-NHL-1 (hot on-net shooters short at top rungs).
- H-NBA-1 (hot shooters' 80c+ floors at or above the mid).
- That some in-house rating inherits raw-rate bias. This is what R1 is for; no production code was read.
- That MLB batter hit floors show the same bias.
- That NCAAF prop prices, if any, carry it.

**Limits:**
- Only 6 slates of NHL goal legs, which are also bot-selected.
- NCAAF histories are 2–6 games, and the target-name parse could merge two same-initial teammates (not checked).
- The NHL right-tail legs repeat within a player-game.
- The NBA panel spans 15 slates.
- Shootout goals are excluded from the NHL totals.

---

## 11. Files (`research/claude_architect/reports/CLA-500_scripts/`)

- `README.md`: every program (P1–P18) and the holdout note.
- Extracts: `nhl_floor_legs.jsonl`, `nhl_asof_goals.jsonl`, `nhl_goal_no_legs.jsonl`, `cfb_pass_plays.jsonl` (pre-Dec-27 only; `cfb_pass_plays_pre27.jsonl` is an identical copy), `cfb_rg.jsonl`, `nba_threes_legs.jsonl`.
- Results: `res_nhl_tail_ceiling.jsonl`, `res_nhl_tail_by_window.jsonl`, `res_nhl_goal_no_by_finishing.json`, `res_nhl_goal_ask_vs_models.json`, `res_nhl_team_shpct_totals.json`, `res_cfb_terciles.json`, `res_cfb_vs_rpg.json`, `res_cfb_baselines.jsonl`, `res_nba_3p_baselines.json`, `res_nba_threes_vs_mid.json`.
- Prototype: `conv_decomp_shadow.py`, `test_conv_decomp_shadow.py` (unexecuted; run the tests first).

No database, live model, production file, daemon or trading API was touched. No bets, RFQs or git commands that change state.

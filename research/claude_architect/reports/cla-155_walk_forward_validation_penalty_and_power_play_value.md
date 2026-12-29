# CLA-155 — Walk-Forward Validation: Penalty and power-play value

**Worker:** Claude Architect (Worker 3) · **Written:** 2026-12-27 PT · **Catalog item:** NHL-07 in `research/discovery/niche_micro_stats_catalog.md` (Evolving-Hockey `PPO_GAR`, `SHD_GAR`, `Pens_GAR`, `TOI_All`; goalie `Take_GAR`, `Draw_GAR`)

**Status:** research and prototype only. No database was opened, no production file was edited, nothing was placed, committed or pushed. All numbers marked [M] were computed in this session with inline `jq` over JSON and CSV files; [R] marks a number taken from an earlier report. Python and DuckDB are refused in this runner, so the Python prototype in the scripts folder was **not executed**.

---

## 1. Verdict and findings

**Verdict: REJECT.** Penalty and power-play value, in the vendor's form or as an as-of twin built from play-by-play, does not improve the hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters. Nothing here should gate, veto, re-price or re-rank a leg. Three things are kept: a post-mortem label, and two shadow logs with pre-set promotion tests.

1. **The vendor file cannot be backtested, so a twin was built.** The feed is one snapshot taken Dec 26 that already contains every game in the test window. An as-of twin from 600 games of 2026-27 play-by-play matches it well: net penalties against `Pens_GAR` r = 0.86, penalties drawn against `Draw_GAR` 0.81, penalties taken against `Take_GAR` −0.67, power-play points against `PPO_GAR` 0.68 (631 skaters with 15 or more games). `SHD_GAR` has no value twin: it needs to know who was on the ice for each goal against, and shift charts are not on disk (ESPN summaries give short-handed ice time for about half the games, which is exposure, not value [R, CLA-152]). The points-based power-play rate tracks the ice-time share CLA-152 built at r = 0.82. [M]
2. **The forecastable part is small.** Expected against realised penalties in a game: r = 0.15. Expected against realised power-play goals: 0.05. The matchup multiplier (opponent penalties and penalty kill) against a skater's power-play points: 0.03. Only the skater's own power-play scoring rate persists (0.31), and that is the player's role, which the ask already carries: the ask on NO 2+ points legs moves 13 cents across thirds of that rate (90.5c, 84.2c, 77.6c) and the hit rate moves with it (90.9%, 84.3%, 79.3%). [M]
3. **Production ladder, walk-forward:** five leg classes by eight features, 40 cells, 14,648 to 24,403 test legs in the large classes. A tercile correction beat a plain global offset in 6 cells, none by more than one standard error; it was worse by more than two standard errors in 8. [M]
4. **Real Kalshi legs:** 2,006 graded NO points legs over 14 slate dates. No third of any feature differs from its ask by more than about one standard error in the all-legs set, every slope is within 1.3 standard errors of zero, and in 30 walk-forward cells the feature-adjusted price beat the raw ask once, by 0.06 standard errors. [M]
5. **Tail totals:** 324 games this season (15 cells) and 2,287 games over two earlier test seasons (12 cells). This season no cell beats the base rate by one standard error; in the earlier seasons the largest gain is 0.00006 of Brier. NO Over 9.5 hit 90.0%, 92.7%, 92.7% from low to high expected penalties. [M]
6. **After the fact it matters a great deal.** 128 of 361 lost NO legs (35.5%) would have won without the player's power-play points. NO Over 9.5 hit 98.0% in games with no power-play goal and 71.1% with three or more. This belongs in the post-mortem, not the pre-bet gate. [M]
7. **Two patterns to log, not act on.** Dabble Less legs against opponents that take few penalties hit 72.9% (85 legs) against 54.0% (139), z = 2.5 with date clustering, but the gap is about ten times what the same split does across all skater-games. YES 1+ point floors on heavy power-play producers beat the production model by 6.7 ± 1.6 points; only 54 real Kalshi YES legs exist to check it against an ask. [M]
8. **Using the snapshot would have overstated the penalty fields.** The snapshot's take and draw values correlate 0.18 and 0.21 with penalties in the same window; the as-of twin manages 0.08 and 0.12. [M]
9. **Goalie `Take_GAR` and `Draw_GAR` are too small to matter:** mean absolute value 0.10 and 0.11 goals over the season against 6.11 for goalie GAR as a whole. [M]

No stake changes. Every shadow row carries `stake_usd: 0`.

---

## 2. Scope, standing rules and method

- **Sports.** The topic is an NHL feed. The other five core sports have no analogue in it; whistle and foul analogues for NBA, NCAAB and NFL were tested in CLA-146, CLA-147 and CLA-148 and came back null [R]. NFL penalty counts are not readable on disk [R]. Nothing outside the six core sports appears here.
- **Standing rules kept.** Every Kalshi parlay keeps Protected Picks enabled and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. If a safer ceiling rung is at its exposure cap, the builder switches to a different player; no label in this report is a reason to drop to a tighter rung. True hit probability and calibration rank above quote value. Stakes are in dollars.
- **Timing.** Every feature for a game uses only games on strictly earlier dates. Cut points, offsets and rates for a test block come only from rows dated before that block.
- **Walk-forward blocks.** Nov 8 to 21, Nov 22 to Dec 5, Dec 6 to 14, Dec 15 to 22 for the ladder and totals. Real Kalshi legs: expanding by slate date from the fifth date.
- **Errors.** Standard errors are clustered by date. Brier differences are in units of 0.00001.
- **Eligibility.** Player, own team and opponent each need 10 earlier games.

### 2.1 Data used

| Source | Rows | Use |
|---|---:|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 games, Sep 29 to Dec 22 | Penalties (who took, who drew, type, length), strength state of every event, power-play seconds |
| `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/EH_gar_sk_stats_regular_2026-12-26.csv` | 759 skaters | Vendor values, end-state comparison only |
| `…/EH_gar_gl_stats_regular_2026-12-26.csv` | 77 goalies | Size check of goalie penalty values |
| `CLA-150_scripts/legs150.jsonl` (production v3 pmfs from `data/predictions/nhl_*.json`) | 113,535 ladder legs | Production probability and outcome per rung |
| `CLA-150_scripts/kl150.jsonl` (forward tracker) | 2,136 graded `KXNHLPTS` legs, Dec 3 to 21 | Last pre-game ask, bid, production `cp`, result |
| `CLA-089_scripts/dabble_nhl_states.jsonl` | 445 graded Dabble NHL legs | Dabble check |
| `CLA-120_scripts/st3.jsonl` | 3,935 games, 2023-24 to 2025-26 | Three-season tail-total check |
| `CLA-152_scripts/feat.jsonl` (ESPN power-play ice time, about half the games) | 9,019 skater-games joined | Check of the points-based power-play rate against real ice time |

Extract totals: 371,877 power-play seconds (identical to the CLA-068 extract), 763 power-play goals, 82 short-handed goals, 4,543 penalties of which 3,454 create a power play. 2,080 of 2,081 joined Kalshi NO legs settle the way the play-by-play says. [M]

---

## 3. The feed and its as-of twin

### 3.1 What the vendor fields are

Season-to-date goals above replacement: `PPO_GAR` (power-play offence), `SHD_GAR` (short-handed defence), `Take_GAR` and `Draw_GAR` (penalties taken and drawn, summed in `Pens_GAR`). They are value estimates in goals, not counts and not ice time. The catalog lists the item as context for the blow-up veto and the Dabble prop edge.

Three properties limit them before any test [M]:

- **Small.** Across 631 regular skaters the standard deviation is 0.95 goals for `PPO_GAR`, 0.71 for `Pens_GAR`, 0.63 for `SHD_GAR`, over about 36 games. That is 0.02 to 0.03 goals per game per player. A game total has a standard deviation of 2.39 goals [R].
- **Not monotone in exposure.** 37.6% of skaters have `PPO_GAR` of exactly 0 because they do not play the power play; a negative value is a regular who under-performed. Sorted by the field, skaters with no power-play time land in the middle.
- **A snapshot.** One file, captured Dec 26 at 9:25 AM PT. Any backtest that uses it reads the future.

### 3.2 Twin definitions

Built by `P1` and `P2` in `CLA-155_scripts/README.md`.

- **Power-play-creating penalty.** Weight 1 for a 2-minute or 5-minute penalty, 2 for a double minor, 0 for fighting, misconducts and any penalty matched by an opposing-team penalty at the same clock time.
- **Player, before the game date:** `pp_rate = (power-play points + 8 × position mean) / (games + 8)`; `pen_taken_rate` and `pen_drawn_rate = (count + 10 × position mean) / (games + 10)`; `pen_net = drawn − taken`.
- **Team, before the game date:** power-play and short-handed seconds per game and penalties taken and drawn per game (each shrunk with 10 games at the running league mean); power-play goals for and against per second (shrunk with 3,000 seconds).
- **Matchup:** `exp_seconds = (own power-play seconds + opponent short-handed seconds) / 2`; `M = exp_seconds / own seconds × opponent kill rate / league rate`; `pp_exp_points = pp_rate × M`.
- **Game:** `exp_penalties`, `exp_pp_seconds`, `exp_pp_goals` summed over both sides.

League state after Dec 22: 2.88 power-play-creating penalties, 310 power-play seconds and 0.636 power-play goals per team-game (7.39 goals per 60 minutes). Forwards 0.124 power-play points, 0.136 penalties taken and 0.166 drawn per game; defence 0.063, 0.185 and 0.103. [M]

### 3.3 Twin against vendor at the end state [M]

737 of 759 vendor skaters joined by name; 631 have 15 or more games. Twin state is Dec 22, vendor snapshot Dec 26.

| Vendor field | Twin count | r | Slope |
|---|---|---:|---|
| `Pens_GAR` | penalties drawn − taken | 0.86 | |
| `Draw_GAR` | penalties drawn | 0.81 | +0.128 goals per penalty |
| `Take_GAR` | penalties taken | −0.67 | −0.118 goals per penalty |
| `PPO_GAR` | power-play points | 0.68 (forwards 0.67, defence 0.70) | +0.131 goals per point |
| `PPO_GAR` | power-play goals / power-play events | 0.56 / 0.47 | |
| `SHD_GAR` | short-handed events (exposure only) | −0.11 (absolute value 0.37) | |

The penalty fields are close to a rescaled count. `PPO_GAR` is an on-ice value, so points explain under half its variance. `SHD_GAR` cannot be rebuilt without on-ice data; team penalty-kill goals against stand in for it at game level.

**Check against real ice time.** CLA-152, finished while this brief was running, found per-skater power-play ice time in the ESPN summaries for about half the games [R]. On 9,019 skater-games present in both tables, `pp_rate` correlates 0.82 with CLA-152's prior ten-game ice-time share and 0.65 with tonight's power-play seconds (the share itself: 0.74). The two predict tonight's power-play points equally (0.34 and 0.34). Every one of the 512 skater-games at `pp_rate` 0.35+ has an ice-time share of 0.45 or more (mean 0.77), so the heavy-producer label in §4.4 is a first-unit label. [M]

### 3.4 Does the as-of twin predict the next game? [M]

10,686 skater-games and 324 games, Nov 8 to Dec 22.

| As-of feature | Next-game outcome | r |
|---|---|---:|
| `pp_rate` | power-play points | 0.31 |
| `pp_rate` | points | 0.31 |
| `M` (matchup multiplier) | power-play points | 0.03 |
| `pen_taken_rate` | penalties taken | 0.08 |
| `pen_drawn_rate` | penalties drawn | 0.11 |
| `pen_taken_rate` | points / shots | 0.01 / 0.00 |
| `exp_penalties` (game) | penalties | 0.15 |
| `exp_pp_seconds` (game) | power-play seconds | 0.09 |
| `exp_pp_goals` (game) | power-play goals | 0.05 |
| `exp_penalties` / `exp_pp_goals` | game total | −0.02 / 0.02 |
| realised penalties / power-play goals | game total | 0.24 / 0.44 |

Expected penalties have a standard deviation of 0.32 across games; realised penalties have 2.26 (mean 5.4). Special teams decide games after the fact and are close to unforecastable before them, the same reading CLA-120 reached with expected goals [R].

Raw outcome rates by opponent penalty rate, the mechanical ceiling on any effect:

| Skaters | Opponent penalties per game (as-of) | Power-play points | Points | P(1+ point) | P(2+ points) |
|---|---|---:|---:|---:|---:|
| All (3,558 / 3,562 / 3,566) | 2.68 / 3.00 / 3.27 | 0.095 / 0.092 / 0.115 | 0.468 / 0.476 / 0.493 | 35.6 / 36.3 / 36.6% | 8.7 / 9.2 / 9.6% |
| `pp_rate` 0.20+ (705 / 706 / 711) | 2.68 / 3.00 / 3.26 | 0.274 / 0.251 / 0.321 | 0.867 / 0.837 / 0.859 | 60.0 / 56.8 / 55.7% | 19.4 / 20.8 / 21.4% |

The direction is right for power-play points and for 2+ point games, and the size is 1 to 2 points of probability between the extreme thirds (standard errors 0.7 for all skaters, about 1.8 for regulars). For 1+ point among regulars it runs the wrong way. Any leg-level effect larger than about 2 points is not coming from penalties.

One drift to know: penalties fell from 6.17 per game in October to 5.66 in November and 5.28 in December while totals stayed at 6.3 to 6.4. A cumulative league mean therefore runs about 0.5 penalties high by December (expected 5.85 against 5.28).

### 3.5 Snapshot against twin on the same games [M]

10,348 skater-games, Nov 8 to Dec 22, vendor value divided by vendor games.

| Outcome in the window | As-of twin | Vendor snapshot |
|---|---:|---:|
| Penalties taken | 0.08 | 0.18 |
| Penalties drawn | 0.12 | 0.21 |
| Power-play points | 0.31 | 0.27 |
| Points | 0.31 | 0.19 |

The snapshot roughly doubles the apparent persistence of the penalty fields because it contains the games it is asked to predict. For power-play scoring the snapshot is *worse* than the twin, the non-monotone shape of §3.1: P(1+ point) by snapshot third is 36.8%, 25.1%, 50.4%; by twin third 23.4%, 31.9%, 54.1%. The vendor field is a poor role label even with hindsight.

---

## 4. Walk-forward on the production ladder

### 4.1 Design

Production v3 points and shots pmfs give a probability for every rung of every skater-game with a forecast (11,243 eligible skater-games, Oct 22 to Dec 21, 101,187 rung rows). Each row is scored as a leg on its favoured side. Three arms: the production probability; production plus the global gap learned on earlier rows; production plus the gap of the leg's feature third learned on earlier rows. The feature earns its place only if the third arm beats the second.

Features: `a` power-play points rate, `M` matchup multiplier, `x = a × M`, `dx = a × (M − 1)`, `pt` penalties-taken rate, `pn` penalties drawn minus taken, `op` opponent penalties per game, `sh` short-handed events per game (penalty-kill role).

| Class | Definition | Ticket use | Test legs |
|---|---|---|---:|
| A | points 2+ or 3+, NO, production 0.90+ | NO ceiling, 90%+ leg | 14,648 |
| A2 | points 2+, NO, production under 0.90 | NO ceiling below 90% | 2,798 |
| B | points 1+, YES, production 0.55+ | protected star floor (`*PROT`) | 960 |
| C | shots rung, YES, production 0.90+ | protected floor, 90%+ leg | 775 |
| D | shots rung, NO, production 0.90+ | NO ceiling, 90%+ leg | 24,403 |

NHL has no 90% points floor: the highest production probability of a point is in the 0.70s, so class B is the nearest thing to a protected star floor.

### 4.2 Brier scores [M]

Brier × 100,000. "Δ" is tercile arm minus global arm with its date-clustered standard error; negative means the feature helped.

| Class | Production | + global | Δ `a` | Δ `M` | Δ `x` | Δ `dx` | Δ `pt` | Δ `pn` | Δ `op` | Δ `sh` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 2,908 | 2,913 | −1.7 ± 2.6 | +1.3 ± 1.9 | −1.0 ± 2.6 | +0.8 ± 1.1 | +1.2 ± 0.5 | +0.4 ± 0.4 | +1.2 ± 1.4 | +2.2 ± 0.9 |
| A2 | 15,348 | 15,428 | +15 ± 21 | −4 ± 10 | +38 ± 30 | −9 ± 30 | +12 ± 23 | +4 ± 14 | +16 ± 21 | +14 ± 23 |
| B | 22,563 | 22,805 | +88 ± 177 | +76 ± 42 | +6 ± 105 | +11 ± 46 | +262 ± 147 | +21 ± 10 | +411 ± 184 | +155 ± 79 |
| C | 6,648 | 6,677 | +53 ± 36 | −12 ± 13 | +126 ± 38 | −3 ± 15 | +27 ± 22 | +63 ± 24 | +80 ± 50 | +52 ± 17 |
| D | 2,969 | 2,969 | +0.2 ± 0.5 | +1.1 ± 0.6 | +0.3 ± 0.5 | +1.1 ± 0.7 | +0.9 ± 0.8 | 0.0 ± 0.8 | +0.5 ± 0.4 | +3.5 ± 1.4 |

Six of 40 cells are negative; the best is 0.9 standard errors (class C, `M`). Eight cells are worse by more than two standard errors. In no class does even the global offset beat the raw production number (class D ties).

### 4.3 Bucket tables [M]

Test legs pooled over the four blocks, thirds cut on earlier rows. Each cell: legs, hit rate against mean production probability, gap ± standard error.

**Class A, NO points ceilings at 0.90+**

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `a` power-play rate | 6,718: 98.2 vs 98.3, −0.1 ± 0.2 | 3,559: 97.1 vs 97.3, −0.2 ± 0.3 | 4,371: 94.9 vs 95.9, −0.9 ± 0.4 |
| `M` matchup | 4,897: 97.2 vs 97.4, −0.1 ± 0.4 | 5,448: 96.9 vs 97.3, −0.4 ± 0.3 | 4,303: 96.6 vs 97.3, −0.7 ± 0.4 |
| `op` opponent penalties | 6,628: 97.1 vs 97.4, −0.3 ± 0.3 | 5,174: 97.0 vs 97.3, −0.3 ± 0.3 | 2,846: 96.4 vs 97.3, −0.9 ± 0.5 |
| `pn` net penalties | 4,564: 97.3 vs 97.8, −0.5 ± 0.3 | 5,867: 97.0 vs 97.2, −0.2 ± 0.2 | 4,217: 96.4 vs 96.9, −0.5 ± 0.4 |

**Class B, YES 1+ point star floors**

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `a` | 257: 55.6 vs 59.5, −3.8 ± 4.3 | 327: 64.8 vs 60.9, +3.9 ± 2.8 | 376: 70.5 vs 62.8, **+7.7 ± 2.1** |
| `M` | 275: 66.9 vs 61.3, +5.6 ± 3.6 | 366: 61.2 vs 61.1, +0.1 ± 2.1 | 319: 66.5 vs 61.4, +5.1 ± 2.7 |
| `op` | 400: 67.0 vs 61.2, +5.8 ± 3.0 | 344: 63.7 vs 61.4, +2.3 ± 3.6 | 216: 61.6 vs 61.2, +0.4 ± 3.8 |

**Class C, YES shots floors at 0.90+**

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `a` | 222: 91.9 vs 92.3, −0.4 ± 1.6 | 269: 94.4 vs 92.7, +1.7 ± 1.5 | 284: 91.9 vs 93.2, −1.3 ± 1.9 |
| `M` | 226: 96.0 vs 92.7, +3.3 ± 1.2 | 290: 91.7 vs 92.8, −1.1 ± 1.5 | 259: 91.1 vs 92.8, −1.7 ± 1.7 |
| `op` | 344: 92.4 vs 92.7, −0.3 ± 1.7 | 264: 93.6 vs 92.8, +0.7 ± 1.5 | 167: 92.2 vs 92.8, −0.6 ± 2.2 |
| `pn` | 295: 93.9 vs 92.8, +1.1 ± 1.4 | 256: 93.4 vs 92.7, +0.6 ± 1.8 | 224: 90.6 vs 92.9, −2.2 ± 2.2 |

**Class D, NO shots ceilings at 0.90+**

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `a` | 11,535: 97.6 vs 97.8, −0.2 ± 0.2 | 5,693: 96.6 vs 97.3, −0.8 ± 0.3 | 7,175: 95.8 vs 96.0, −0.1 ± 0.3 |
| `op` | 10,977: 96.9 vs 97.2, −0.3 ± 0.3 | 8,657: 96.9 vs 97.2, −0.3 ± 0.2 | 4,769: 96.5 vs 97.1, −0.6 ± 0.3 |
| `pn` | 7,700: 97.5 vs 97.5, 0.0 ± 0.3 | 9,115: 96.8 vs 97.2, −0.4 ± 0.2 | 7,588: 96.2 vs 96.8, −0.5 ± 0.3 |

Reading: on 90%+ NO ceilings the largest cell gap is under one point and sits where the mechanical arithmetic of §3.4 says it should (high power-play rate, high opponent penalties), which is why no correction learned on earlier blocks pays for its own noise. The one class with a visible pattern is B.

### 4.4 The star-floor pattern is a production-model gap, not a tested edge [M]

The top third by power-play rate out-hit the production probability of a point in all four test blocks.

| Test block | Top third of class B | Top third, all 1+ point rows | Bottom third, all 1+ point rows |
|---|---|---|---|
| Nov 8 to 21 | 162: +5.7 ± 4.0 | 931: +3.3 ± 1.6 | 1,169: −0.8 ± 2.1 |
| Nov 22 to Dec 5 | 125: +9.8 ± 3.1 | 1,016: +2.1 ± 1.7 | 1,418: +2.6 ± 1.2 |
| Dec 6 to 14 | 65: +6.1 ± 4.4 | 537: +4.9 ± 2.0 | 713: +0.5 ± 1.7 |
| Dec 15 to 21 | 24: +14.5 ± 5.5 | 288: +8.6 ± 2.3 | 341: −1.1 ± 2.3 |

Over all 8,789 test rows for a point, production is under by 0.7 ± 0.9, 1.1 ± 1.0 and **3.7 ± 1.0** from low to high power-play rate. On rows with production 0.45+ (2,230): −0.3 ± 2.0, −0.3 ± 1.9, **+6.7 ± 1.6** (hit 65.5% against 58.9%). The mirror shows on NO 2+: −0.2, −0.5, −2.1 ± 0.9.

Two cautions keep this out of the verdict. The walk-forward offset built from it does not improve Brier (−2.2 ± 27 on all rows, −16 ± 79 on the 0.45+ rows; block signs −, +, −, −). And it is measured against our model, not against a price. It is a note for whoever owns the v3 points model (it under-rates heavy power-play producers on the first point) and the basis of shadow flag S2.

Two sibling briefs saw the same thing with different labels, also against production and not against a price [R]: CLA-152 has YES 1+ point at 78.4% against a production 65.8% for skaters with an ice-time share of 0.80 or more (116 rows, fading by half); CLA-153 has production 9.1 ± 2.5 points low on the first point for skaters promoted to the unit last game, and reads it as a rising-role lag. Against the Kalshi ask CLA-153 found +2.0 ± 2.5 on those players' NO legs, no edge. Three labels, one pattern, zero price tests with enough legs.

---

## 5. Real Kalshi points legs

### 5.1 Sample [M]

2,136 graded `KXNHLPTS` tracker legs with a last pre-game ask, Dec 3 to 21, 14 slate dates. 2,135 joined to the feature table; 2,082 are NO legs; 54 have a quote 5 cents or wider and are dropped (the wide-quote trap of CLA-125 [R]). Test set: 2,006 NO legs with the feature eligibility. Baseline: 83.0% against an 83.1c ask (−0.1 ± 1.2); against production `cp`, −1.1 ± 1.2.

### 5.2 Bucket tables against the ask [M]

Thirds of the leg set itself. Each cell: legs, hit rate against mean ask, gap ± standard error. "Slope" is the change in hit − ask per standard deviation of the feature.

**All NO legs (2,006)**

| Feature | Low third | Middle third | High third | Slope |
|---|---|---|---|---:|
| `a` power-play rate | 668: 83.4 vs 83.6, −0.2 ± 2.3 | 669: 84.5 vs 84.6, −0.1 ± 1.6 | 669: 81.2 vs 81.1, +0.1 ± 1.7 | +0.5 ± 0.9 |
| `M` matchup | 663: 81.9 vs 83.4, −1.5 ± 1.8 | 674: 85.5 vs 83.6, +1.8 ± 1.8 | 669: 81.6 vs 82.2, −0.6 ± 2.4 | −0.7 ± 1.1 |
| `x = a × M` | 668: 84.0 vs 83.7, +0.3 ± 2.1 | 669: 84.0 vs 84.6, −0.6 ± 1.5 | 669: 81.0 vs 80.9, +0.2 ± 1.6 | +0.4 ± 1.1 |
| `dx` | 668: 83.1 vs 83.1, −0.1 ± 1.3 | 669: 83.7 vs 83.7, 0.0 ± 2.0 | 669: 82.2 vs 82.3, −0.1 ± 2.1 | −0.1 ± 1.3 |
| `pn` net penalties | 666: 83.8 vs 83.6, +0.2 ± 1.5 | 669: 81.9 vs 83.1, −1.2 ± 1.2 | 671: 83.3 vs 82.6, +0.8 ± 1.7 | +0.5 ± 0.7 |
| `op` opponent penalties | 668: 85.8 vs 83.6, +2.1 ± 2.1 | 669: 82.1 vs 82.4, −0.4 ± 2.3 | 669: 81.2 vs 83.2, −2.0 ± 2.6 | −2.2 ± 1.8 |

**NO legs with ask 0.90+ (589): 91.7% against 92.5c, −0.8 ± 1.0**

| Feature | Low third | Middle third | High third | Slope |
|---|---|---|---|---:|
| `a` | 196: 91.8 vs 92.8, −1.0 ± 1.6 | 196: 92.3 vs 92.1, +0.2 ± 1.8 | 197: 90.9 vs 92.5, −1.6 ± 2.0 | −0.1 ± 1.0 |
| `M` | 191: 89.5 vs 92.5, −2.9 ± 1.4 | 201: 94.5 vs 92.6, +1.9 ± 1.6 | 197: 90.9 vs 92.3, −1.4 ± 1.4 | −0.1 ± 1.1 |
| `pn` | 196: 93.4 vs 92.8, +0.6 ± 1.4 | 196: 90.3 vs 92.4, −2.1 ± 1.6 | 197: 91.4 vs 92.2, −0.8 ± 1.6 | −0.4 ± 0.8 |
| `op` | 195: 92.3 vs 92.7, −0.4 ± 2.0 | 196: 93.4 vs 92.2, +1.1 ± 2.0 | 198: 89.4 vs 92.5, −3.1 ± 2.5 | −1.8 ± 1.8 |

**NO 2+ (1,521): 84.8% against 84.1c, +0.7 ± 1.2**

| Feature | Low third | Middle third | High third | Slope |
|---|---|---|---|---:|
| `a` | 506: 90.9 vs 90.5, +0.4 ± 1.3 | 508: 84.3 vs 84.2, 0.0 ± 1.9 | 507: 79.3 vs 77.6, +1.7 ± 2.2 | +1.0 ± 0.9 |
| `op` | 507: 86.6 vs 84.7, +1.9 ± 2.4 | 507: 84.4 vs 83.4, +1.0 ± 2.1 | 507: 83.4 vs 84.2, −0.8 ± 2.5 | −1.5 ± 1.7 |

**NO 3+ (242): 86.8% against 90.4c, −3.6 ± 1.3.** By `op`: −1.3 ± 3.5, −1.3 ± 3.7, −8.0 ± 4.2. By `a`: −5.0 ± 3.7, −4.3 ± 3.3, −1.5 ± 4.0. The NO 3+ shortfall is the one CLA-120 reported [R]; no feature here isolates it. CLA-152 adds that 97% of NO 3+ legs are first-unit players, that the gap came from Dec 3 to 10 only, and that placed legs showed +5.2 [R], so it should not be read as a power-play effect.

**NO 1+ (243): 67.9% against 69.2c, −1.3 ± 3.4.** By `op`: +5.4 ± 4.3, −7.2 ± 5.1, −2.3 ± 5.8.

**YES legs (54, all 1+ point): 72.2% against 80.4c, −8.2 ± 7.0.** Above the median power-play rate (0.39 per game): 27 legs, 81.5% against 77.3c. Below: 27 legs, 63.0% against 83.5c. The direction agrees with §4.4; 54 legs settle nothing.

### 5.3 Walk-forward against the ask [M]

Brier × 100,000 on legs from the fifth slate date on. "Δ vs ask" is the tercile-adjusted arm minus the raw ask.

| Leg set | Test legs | Ask | + global | Δ `a` | Δ `M` | Δ `x` | Δ `dx` | Δ `pn` | Δ `op` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All NO | 1,305 | 12,777 | 12,822 | +101 ± 67 | +150 ± 142 | +82 ± 69 | +92 ± 62 | +41 ± 43 | +132 ± 138 |
| NO 2+ | 1,000 | 11,855 | 11,875 | +59 ± 21 | +108 ± 103 | +49 ± 25 | +48 ± 38 | +35 ± 12 | +111 ± 101 |
| NO, ask 0.90+ | 370 | 6,787 | 6,833 | +69 ± 52 | +142 ± 81 | +62 ± 45 | +71 ± 55 | +41 ± 46 | +38 ± 120 |
| NO 3+ | 159 | 11,512 | 11,422 | +482 ± 233 | +5 ± 509 | +128 ± 144 | −28 ± 497 | +55 ± 135 | +15 ± 360 |
| NO 1+ | 146 | 20,472 | 20,914 | +588 to +1,417 on every feature | | | | | |

The feature-adjusted price beats the raw ask in 1 of 30 cells, by 0.06 standard errors. (On NO 3+ the plain global offset beats the ask, which is the known 3.6-point shortfall of that rung, not a feature effect.)

### 5.4 Stability and power [M]

- **Halves.** All NO legs, low and high third of `op`: Dec 3 to 12, +0.7 ± 2.2 (496 legs) and −1.2 ± 2.8 (567); Dec 13 to 21, +6.3 ± 4.6 (172) and −6.2 ± 9.3 (102). The second half lifted most NO cells whatever the feature (high third of `a` +6.2, low third +4.6), the same late-window swing CLA-120 saw [R].
- **Opponent penalties point the same way everywhere and never clear noise.** Low minus high third in hit − ask: 4.1 ± 3.3 on all NO legs, 2.7 ± 3.5 on NO 2+, 2.7 ± 3.2 on ask 0.90+ (the two thirds treated as independent, so these errors are a little small). The mechanical size from §3.4 is 1 to 2 points.
- **What this sample can and cannot say.** The 95% interval on the all-legs contrast runs from about −2 to +11 points: it excludes a large effect and cannot tell 2 points from zero. Shrinking the error to 0.7 needs about 22 times the legs, near 45,000, or roughly 300 slate dates at the current rate. A feature that cannot be confirmed inside a season at its plausible size is a reject for gating, and a candidate for passive logging only.

For scale in dollars: on a $25 six-leg ticket of 92c NO legs, one true point per leg is worth about $1.70 of expected value. The measured effect on 0.90+ NO legs is −0.1 ± 1.0 points per standard deviation of power-play rate, indistinguishable from $0.

---

## 6. Tail-total boosters

### 6.1 This season [M]

324 games, Nov 8 to Dec 22. Base rate from earlier games against a tercile rate from earlier games (shrunk with 50 games). Hit rates are for the test games by third of the feature (cut points from earlier games; later games crowd the low third because league penalties fell, §3.4).

| Leg | Base | `exp_penalties` low / mid / high | Δ Brier | `exp_pp_seconds` | Δ Brier | `exp_pp_goals` | Δ Brier |
|---|---:|---|---:|---|---:|---|---:|
| NO Over 9.5 | 91.0% | 90.0 / 92.7 / 92.7 (201 / 82 / 41) | +9 ± 43 | 91.2 / 89.5 / 93.2 | +9 ± 64 | 91.1 / 89.4 / 92.7 | +51 ± 49 |
| NO Over 8.5 | 82.7% | 81.6 / 86.6 / 80.5 | −60 ± 102 | 82.5 / 82.6 / 84.1 | −11 ± 165 | 83.1 / 81.7 / 83.3 | +153 ± 98 |
| NO Over 7.5 | 75.6% | 74.1 / 79.3 / 75.6 | +16 ± 126 | 73.2 / 80.2 / 77.3 | +140 ± 160 | 76.6 / 74.0 / 76.0 | +165 ± 115 |
| YES Over 3.5 | 87.3% | 88.1 / 87.8 / 82.9 | +52 ± 33 | 89.7 / 83.7 / 84.1 | +43 ± 40 | 85.5 / 87.5 / 89.6 | +87 ± 40 |
| YES Over 2.5 | 96.3% | 96.5 / 93.9 / 100 | −13 ± 14 | 96.9 / 93.0 / 100 | +29 ± 25 | 97.6 / 96.2 / 94.8 | +17 ± 18 |

Three of 15 cells improve, none by one standard error. Games with the most expected penalties hit NO Over 9.5 slightly *more* often.

### 6.2 Two earlier test seasons [M]

`CLA-120_scripts/st3.jsonl`, expected power-play chances (`ppo_x`) and expected power-play goals (`st_x`), thirds ranked inside the test season, rates learned on earlier seasons.

| Leg | Season (games) | By `ppo_x` low / mid / high | Brier base → tercile | By `st_x` | Brier base → tercile |
|---|---|---|---|---|---|
| NO Over 9.5 | 2024-25 (1,143) | 93.7 / 92.4 / 94.0 | 6,212 → 6,213 | 90.0 / 94.8 / 95.3 | 6,212 → 6,257 |
| NO Over 9.5 | 2025-26 (1,144) | 92.4 / 93.4 / 93.7 | 6,354 → 6,355 | 93.4 / 93.4 / 92.7 | 6,354 → 6,358 |
| NO Over 8.5 | 2024-25 | 85.3 / 83.2 / 84.3 | 13,322 → 13,320 | 78.7 / 86.4 / 87.7 | 13,322 → 13,379 |
| NO Over 8.5 | 2025-26 | 80.3 / 84.3 / 81.9 | 14,661 → 14,685 | 81.1 / 83.2 / 82.2 | 14,661 → 14,655 |
| YES Over 3.5 | 2024-25 | 87.1 / 84.0 / 84.8 | 12,567 → 12,578 | 89.5 / 83.2 / 83.2 | 12,567 → 12,621 |
| YES Over 3.5 | 2025-26 | 85.6 / 90.0 / 86.4 | 11,082 → 11,080 | 86.6 / 86.4 / 89.0 | 11,082 → 11,088 |

Three of 12 cells improve, by 0.00006 at most; nine are worse. In 2024-25 the games with the most expected power-play goals hit NO Over 8.5 nine points *more* often than those with the fewest, the reverse of the mechanism; it did not repeat in 2025-26.

### 6.3 Realised penalties, for the live desk and the post-mortem [M]

324 games, Nov 8 to Dec 22.

| Realised in the game | Games | Mean total | NO Over 9.5 | NO Over 8.5 | YES Over 3.5 |
|---|---:|---:|---:|---:|---:|
| 0 to 3 power-play-creating penalties | 72 | 5.50 | 94.4% | 90.3% | 80.6% |
| 4 to 5 | 114 | 6.22 | 93.9% | 81.6% | 83.3% |
| 6 to 7 | 82 | 6.48 | 92.7% | 84.1% | 93.9% |
| 8 or more | 56 | 7.23 | 78.6% | 73.2% | 94.6% |
| 0 power-play goals | 101 | 5.27 | 98.0% | 92.1% | 75.2% |
| 1 | 120 | 6.03 | 93.3% | 87.5% | 87.5% |
| 2 | 65 | 7.12 | 87.7% | 76.9% | 100% |
| 3 or more | 38 | 8.50 | 71.1% | 52.6% | 97.4% |

The information is in the game, not before it. A running penalty count is a candidate input for the live radar; it was not tested here because the live tape and in-game quotes need their own brief.

### 6.4 Booster code

`research/live_snipe/tail_total_boosters.py` (1,281 lines at the time of writing) reads no `PPO_GAR`, `SHD_GAR` or `Pens_GAR` field; its only penalty input is the referee-crew index, which CLA-148 found unsupported [R]. Nothing needs removing on account of this report, and nothing here should be added.

---

## 7. Dabble 16-leg slips

295 of 445 graded NHL Dabble legs carry a model probability and join with five or more earlier games (224 Less, 71 More). [M]

| Set | By `a` low / mid / high | By `M` | By `op` (opponent penalties) |
|---|---|---|---|
| Less, all (224; model about 70%) | 66.2 (74) / 58.9 (73) / 58.4 (77) | 64.9 / 60.0 / 58.7 | **78.4 (74) / 49.3 (75) / 56.0 (75)** |
| More, all (71; model about 59%) | 56.5 (23) / 75.0 (24) / 75.0 (24) | 65.2 / 62.5 / 79.2 | 59.1 (22) / 72.0 (25) / 75.0 (24) |
| Points Less (61) | 55.0 / 50.0 / 57.1 | 65.0 / 60.0 / 38.1 | 80.0 (20) / 40.0 (20) / 42.9 (21) |
| Shots Less (109) | 60.0 / 56.8 / 56.8 | 52.8 / 52.8 / 67.6 | 63.9 (36) / 47.2 (36) / 62.2 (37) |

The opponent-penalty cell was checked with a cut fixed on the first half of the dates (opponent under 2.92 power-play-creating penalties per game):

| Window | Opponent under 2.92 | Opponent 2.92+ | Difference (date-clustered) |
|---|---|---|---|
| Oct 28 to Nov 30 (cut learned here) | 37 legs, 67.6% | 76 legs, 53.9% | +13.6 ± 10.9 |
| Dec 1 to 17 (out of sample) | 48 legs, 77.1% | 63 legs, 54.0% | +23.1 ± 10.5 |
| All | 85 legs, 72.9% | 139 legs, 54.0% | +19.0 ± 7.5 |

By stat over all dates: assists Less 84.0% (25) against 65.4% (26); points Less 73.9% (23) against 42.1% (38); shots Less 63.9% (36) against 54.8% (73).

It repeats out of sample and points the way the mechanism does. It is also about ten times too big: the same split moves P(2+ points) by 0.9 points across all skater-games and 2.0 among power-play regulars (§3.4), and the larger Kalshi sample shows 2 to 4 points. The legs come from 53 games against 16 opponents, and the cell was one of about 16 looked at. This is logged as shadow flag S1 and changes nothing in how the 16 legs are chosen.

---

## 8. Post-mortem attribution

The one place the topic earns a production role is explaining losses. [M]

| Real Kalshi NO legs | Legs | Lost | Lost with a power-play point | Lost only because of power-play points | Hit rate when the player had a power-play point | Hit rate when he had none |
|---|---:|---:|---:|---:|---:|---:|
| All | 2,081 | 361 | 165 (45.7%) | **128 (35.5%)** | 57.1% (385 legs) | 88.4% |
| NO 2+ | 1,553 | 236 | 126 | 97 (41.1%) | 54.3% (276) | 91.4% |
| NO 3+ | 242 | 32 | 24 | 20 (62.5%) | 74.5% (94) | 94.6% |
| Ask 0.90+ | 622 | 59 | 24 | 20 (33.9%) | 71.8% (85) | 93.5% |
| NO 2+, ask 0.90+ | 447 | 34 | 8 | 6 (17.6%) | 71.4% (28) | 93.8% |

"Lost only because of power-play points" means points minus power-play points is under the rung. About a third of NO-leg losses are of this kind, and they cluster by game: one opposing penalty parade lifts every NO leg on that team at once. That is a reason to keep CLA-106's finding in view (61% of misses are duplicated across tickets [R]): same-team NO legs share this risk, and the label makes it visible in the autopsy.

Labels (definitions in §9): `PP_DRIVEN` for a lost NO points leg; `PP_PARADE` for a lost tail-total NO leg in a game with 8 or more power-play-creating penalties or 3 or more power-play goals.

---

## 9. Feature definitions and thresholds

All from play-by-play on strictly earlier dates. Names are the shadow-schema names.

| Name | Definition | Threshold |
|---|---|---|
| `pp_rate` | `(power-play points + 8 × L_pos) / (games + 8)`; `L_pos` = running league power-play points per skater-game for forwards or defence (0.11 / 0.07 until 300 skater-games) | S2 flag at 0.35+ (top third of class B: cuts 0.34 to 0.36) |
| `pp_matchup_mult` | `((own PP sec/game + opp SH sec/game) / 2) / own PP sec/game × opp PP goals against per sec / league PP goals per sec`; seconds shrunk with 10 games, rates with 3,000 seconds | logged only |
| `pp_exp_points` | `pp_rate × pp_matchup_mult` | logged only |
| `pen_taken_rate`, `pen_drawn_rate` | `(count + 10 × L_pos) / (games + 10)`, power-play-creating weight | logged only |
| `opp_pen_rate` | opponent power-play-creating penalties per game, `(count + 10 × league) / (games + 10)` | S1 flag under 2.92; label `low` under 2.88, `high` at 3.12+ (thirds of all skater-games) |
| `exp_penalties`, `exp_pp_seconds` | game sums over both sides | logged only |
| Power-play-creating weight | 2-minute or 5-minute penalty 1, double minor 2; 0 for fighting, misconduct, or a penalty matched by the other team at the same clock time | |
| `PP_DRIVEN` | lost NO points leg with `points − power-play points < rung` | post-mortem |
| `PP_PARADE` | lost tail-total NO leg in a game with 8+ power-play-creating penalties or 3+ power-play goals | post-mortem |

Eligibility for any flag: player, team and opponent each with 10 earlier games. In production use a trailing 30-day league mean, not the cumulative one, because the league rate fell 14% from October to December.

Vendor fields are not inputs. If the feed is kept, use it only as a weekly cross-check: correlation of `Pens_GAR` with `pen_drawn − pen_taken` should stay near 0.86; a drop below 0.75 means the twin or the name join broke.

---

## 10. Pseudocode

```
state = empty sums for players, teams, league, positions
for date in dates before slate_date, in order:
    for game on date: add counts to state            # after the date is complete

for game on slate:
    H, A = shrunk team rates from state
    emit game row: exp_penalties, exp_pp_seconds
    for skater with a leg:
        pp_rate   = (pp_points + 8 * L_pos) / (games + 8)
        mult      = ((own.pps + opp.pks) / 2) / own.pps * opp.pkc / league.ppc
        eligible  = player.games >= 10 and own.games >= 10 and opp.games >= 10
        s1 = eligible and leg.book == "dabble" and leg.side == "less" and opp.pen < 2.92
        s2 = eligible and leg.side == "yes" and leg.stat == "points" and leg.rung == 1 and pp_rate >= 0.35
        emit shadow row (acted_on = false, stake_usd = 0)   # never changes the ticket

after settlement:
    for lost NO points leg:  tag PP_DRIVEN if points - pp_points < rung else EVEN_STRENGTH
    for lost tail-total NO:  tag PP_PARADE if penalties >= 8 or pp_goals >= 3
```

Prototype: `CLA-155_scripts/cla155_pp_pen_shadow.py` (state builder, shadow rows, tag function, `--selftest` with golden values from the `jq` build). It was **not run**: the runner refused `python3`. The `jq` programs `P1` and `P2` in the README are the tested implementation.

---

## 11. Shadow-output schema

One JSON object per line, proposed path `research/claude_architect/reports/CLA-155_scripts/shadow/pp_pen_shadow_<YYYY-MM-DD>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla155.pp_pen_shadow.v1` |
| `kind` | string | `game`, `player` or `leg` |
| `asof` | string | slate date; the state holds games dated strictly earlier |
| `state_through` | string | last game date in the state |
| `gid`, `home`, `away` | int, string, string | NHL game id and team codes (`LAK`, `NJD`, `SJS`, `TBL`, `UTA` form) |
| `pid`, `name`, `team`, `pos` | int, string, string, `F` or `D` | skater |
| `prior_games`, `eligible` | int, bool | |
| `pp_rate`, `pp_matchup_mult`, `pp_exp_points` | number | §9 |
| `pp_toi_share10` | number or null | CLA-152 prior ten-game power-play ice-time share where an ESPN summary exists, logged beside `pp_rate` so the forward test of S2 can use either label without a second logging period |
| `pen_taken_rate`, `pen_drawn_rate`, `opp_pen_rate` | number | §9 |
| `opp_pen_label` | `low`, `mid`, `high` | cuts 2.88 and 3.12 |
| `exp_penalties`, `exp_pp_seconds` | number | game rows |
| `leg_id`, `book`, `stat`, `rung`, `side`, `ask`, `bid`, `quote_width`, `model_p`, `protected` | | leg rows; `protected` must be true on every YES player prop |
| `flag_s1_dabble_less_low_pen_opp`, `flag_s2_yes_floor_pp_producer` | bool | shadow flags |
| `acted_on` | bool | always false |
| `stake_usd` | number | always 0 |
| `result`, `points`, `pp_points`, `game_penalties`, `game_pp_goals`, `post_mortem_tag` | | filled after settlement |

---

## 12. Promotion and kill criteria

Every test uses legs dated after Dec 22, date-clustered errors, quotes under 5 cents wide, and a rule frozen before the window opens.

| Item | Promote when | Kill when |
|---|---|---|
| S1: Dabble Less against `opp_pen_rate` under 2.92, as a tie-break inside the 16 legs | 150+ flagged and 150+ unflagged Less legs; flagged minus unflagged hit rate at +8 points or more with z at 2.0 or more; same sign in both halves of the window; and on Kalshi NO points legs, low-third minus high-third hit − ask at +3 points or more over 4,000+ legs | difference under +4 points after 150 flagged legs |
| S2: `*PROT` YES 1+ point floor with `pp_rate` 0.35+, as a ranking tie-break among star floors | 300+ real YES legs with an ask; flagged hit − ask at +2.0 or more with z at 2.0 or more; unflagged at 0 or below; walk-forward Brier against the ask better with z at 2.0 or more | flagged hit − ask at 0 or below after 200 flagged legs |
| Any probability adjustment from these features | Brier gain against the ask of 0.0005 or more with z at 2.0 or more on 5,000+ legs over 40+ dates, same sign in three of four consecutive blocks | not met by 10,000 legs |
| Post-mortem tags | adopt once the loss-autopsy pipeline reproduces 128 of 361 on the Dec 3 to 21 panel | counts differ by more than 2 |
| Vendor `PPO_GAR`, `SHD_GAR`, `Pens_GAR`, goalie `Take_GAR`, `Draw_GAR` as inputs | not eligible: a snapshot cannot pass an as-of test | |

S2 needs YES asks that the tracker barely records (54 in 14 dates). Logging the YES side of every 1+ point market at the last pre-game quote would fill the sample in about six weeks.

---

## 13. What this means by ticket type

- **90%+ legs.** No change. On 589 real NO legs at 0.90+ no feature moves hit − ask outside noise; on 39,826 ladder legs at 0.90+ (classes A, C and D) no cell gains by one standard error.
- **Protected star floors (`*PROT` YES).** No change to selection. NHL has no 90% points floor. The power-play producer pattern (§4.4) is logged as S2.
- **NO ceilings.** No veto. Opponent penalty rate points the expected way at 1 to 4 points and cannot be confirmed. If a ceiling rung is at its exposure cap, switch player; do not use a power-play label to justify a tighter rung.
- **Right-tail breakouts.** 2+ and 3+ point games are more common for power-play producers, and the ask already prices it (13 cents across thirds). No flag raises the breakout rate beyond the price.
- **Independent tail-total and spread boosters.** No filter. 27 cells over three seasons, no gain.
- **Dabble 16-leg accuracy.** No change; S1 logs.
- **Combo multiplier efficiency.** Choosing NO 2+ legs on low power-play skaters buys a 90.5c leg in place of a 77.6c one with the same hit − ask, so the multiplier falls and nothing is gained. There is no free multiplier in this feature.
- **Pre-bet audit.** Log `opp_pen_label` and `pp_rate` on every NHL points leg; refuse nothing.
- **Post-mortem.** Add `PP_DRIVEN` and `PP_PARADE`. Expect about a third of NO points losses to carry the first.

---

## 14. Limits

- One season of play-by-play (600 games to Dec 22) and 14 slate dates of real Kalshi legs. The late-window swing in §5.4 moves every cell.
- Real Kalshi NHL legs on disk are points legs only; goals, assists and shots were tested on the production ladder, not against a price.
- No shift charts, so no on-ice penalty-kill value. `pp_rate` is points, not deployment; a skater newly promoted to the first unit is invisible until he scores. Power-play ice time does exist for about half the games (ESPN summaries, CLA-152) and unit-change labels were tested in CLA-153; both came back priced by the ask [R]. A true pregame first-unit feed (catalog item NHL-05) is still missing: CLA-153 found the DailyFaceoff archive on disk was captured after puck drop [R].
- The production v3 points model is the baseline in §4. Its own inputs were not inspected; if it already carries a power-play term, §4.4 says that term is too weak for the heaviest producers.
- Cumulative league means over-state December penalties by about 0.5 per game.
- The Dabble table is 224 Less legs from 53 games.
- Tercile tables for real legs in §5.2 are cut on the leg set itself; only §5.3 is walk-forward.
- The Python prototype is unexecuted.

---

## 15. Files

`research/claude_architect/reports/CLA-155_scripts/`

| File | Content |
|---|---|
| `README.md` | Field guide, definitions, the build programs `P1` to `P3`, shared functions, traps |
| `tg155.jsonl` | 600 games: per-player penalty and power-play counts, team totals |
| `pf155.jsonl`, `final155.json` | As-of features per game and skater-game; end state after Dec 22 |
| `legs155.jsonl` | 113,535 production-ladder legs with features |
| `kl155.jsonl` | 2,136 real Kalshi points legs with features and realised power-play points |
| `res_wf.jsonl`, `res_model_audit.json`, `res_kalshi.jsonl`, `res_totals.jsonl`, `res_dabble.json`, `res_mech.json` | Saved outputs behind §3 to §7 |
| `cla155_pp_pen_shadow.py` | Unexecuted prototype with `--selftest` |

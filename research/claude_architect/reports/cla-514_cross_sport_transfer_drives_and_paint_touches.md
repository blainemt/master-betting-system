# CLA-514: Does "drives and paint touches" transfer across the six core sports?

**Author:** Claude Architect, Worker 3
**Date:** December 28, 2026, 00:15–00:45 PT
**Status:** Research only. Nothing here is promoted. No bets were placed, no RFQs were sent, no production code was changed, and no database was opened.
**Catalog item:** NBA-06, "Drives and paint touches" (`research/discovery/niche_micro_stats_catalog.md:60`)
**Scripts and outputs:** `research/claude_architect/reports/CLA-514_scripts/` (the README holds every program and the golden values)

---

## 1. Verdict

The idea behind NBA-06 is that a player who repeatedly attacks the most valuable area of the court has a steadier floor and a fatter right tail. That idea does not transfer as a leg-probability edge to any of the six core sports. I tested five new analogs on data held strictly before each prediction, scored walk-forward against our production models and, where possible, against the Kalshi mid. None beats the baseline, and none reaches the promotion bar of forward t ≥ 3.0.

| Sport | Analog tested | Baseline | Main result | Verdict |
|---|---|---|---|---|
| NBA | Drives, paint touches, shooting fouls drawn (CLA-143/233/328/422) | Kalshi mid; box floor model | No selector beats the mid. A Dec 26 reversal retired the flags | **Dead (prior work)** |
| NHL | Inner-slot share of unblocked attempts (`slf10`), slot attempts per game (`sl10`) | Production v3 SOG/points pmf (recalibrated) and Kalshi mid | SOG floors: ΔBrier −0.00010, z −1.07. SOG tail: ΔBrier 0.00000. Points 1+: z −0.57. Points 2+: worse. Points NO legs vs mid: top tercile −0.4 pts, z −0.19 | **Null** |
| NHL (game) | Both teams' as-of slot attempts for and against | DraftKings total | r = 0.10 with the total residual (141 games); tail counts flat | **Null** |
| NFL | RB inside-run share (middle and guard runs as a share of directed carries) | CLA-081 M2 walk-forward rush-yard rungs | Floors null (t +0.64). Mid rungs on inside-heavy backs: 29.0% hit vs 40.5% expected, game-clustered z −2.45. The effect appears only in weeks 13–16 | **Shadow lead only** |
| NCAAB | Rim-share gap (favourite minus underdog) and rim-efficiency interaction | DraftKings close spread and total | Margin slope t 1.19 (both halves positive, both under 1). Rim efficiency vs total t −2.37 on one look | **Null after correction** |
| NCAAF | Both offences' as-of middle-run share | DraftKings total | t −0.22 (161 games) | **Null** |
| MLB | Zone-attack analogs (heart-of-zone pitch rate; pulled air-ball/barrel rate) | — | 2026 season is over; 2027 is the holdout | **Spec only** |

**What does transfer is a structural pattern, not an edge.** In every sport the "attack the high-value zone" stat trades volume for quality:

- **NHL:** slot shots convert at 20.4% against 11.6% overall. But slot-heavy skaters' SOG floors and tails run slightly *under* the model (fitted slope −0.079 log-odds per SD).
- **NFL:** inside runs gain 3.77 yards a carry against 4.00 outside. Inside-heavy backs under-hit middle rush rungs.
- **NBA:** drivers' floors are higher, but the mid already prices it (CLA-143). The leftover misses are minutes events, not drive events (CLA-422).

The production models and the market already absorb the volume part. What is left is either priced, or too unstable to survive a date split.

**Recommendation:** close NBA-06 cross-sport transfer as a dead family. Add one shadow flag (`NFL_RB_INSIDE_HEAVY`, §6.4) to the 2027 forward log at zero cost. Do not change live tickets, Dabble slips, or stakes. The flag cannot reach a live ticket without Blaine's approval and a forward t ≥ 3.0.

---

## 2. Scope, rules, and constraints

- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis, or UFC.
- **Ticket rules taken as given:**
  - Every Kalshi parlay keeps Protected Picks on.
  - Every YES player prop is a `*PROT` market.
  - Dabble slips are exactly 16 legs.
  - When a safer ceiling rung is at its cap, switch player rather than move to a tighter rung.
  - NCAAB legs stay off live tickets.
  - Stakes are in dollars; this brief proposes no stake change ($0 of new exposure).
- **Holdout:** nothing dated December 27, 2026 or later was opened.
  - The NHL play-by-play ends on Dec 22.
  - NHL odds are filtered to `d < 2026-12-27`.
  - The NCAAF window ends with games that kicked off by midnight PT on Dec 26/27 (`dt < 2026-12-27T08:00Z`).
  - The NFL ESPN files run through week 16.
- **Leakage control:** every feature uses games on earlier dates (NHL, NCAAF) or earlier weeks (NFL) only. Walk-forward fits are refit on every test date using earlier dates only.
- **Tooling:** the parallel runner refuses `python3`, `duckdb`, and `jq -f`. All work is inline single-line `jq`. The exact programs are in `CLA-514_scripts/README.md`.
- **Data access:** read-only JSON sources and earlier briefs' extracts. No SQLite file, no `-wal`/`-shm` file, no protected app.

---

## 3. What we already know in the NBA (the source sport)

Four earlier briefs exhausted the NBA version. I did not re-test it, because CLA-422 says not to without new tracking data, and none has arrived.

| Brief | What it did | Finding |
|---|---|---|
| CLA-143 | Play-by-play twins of drives (`type.text` contains "Driving"), paint attempts (17 ≤ x ≤ 33, y ≤ 14), shooting fouls drawn. 342 walk-forward cells on real Kalshi legs | 2 cells improve at z ≤ −2 and 47 worsen. Drivers' floors hit more, but the mid prices it. Tail totals null in NBA and NCAAB |
| CLA-233 | Shadow feed `cla233.nba06.v1`. Eight expanding logit-shift rules | None beats the mid on Brier. The S1 foul-drawer NO-ceiling flag fails the holdout (−1.1 ± 1.8 pts) |
| CLA-328 | Leg-selection rules | The Dec 26 slate reversed the earlier lean: placed `*PROT` role floors hit 82.0% on high-drive players (50 legs) vs 93.3% on others (75) |
| CLA-422 | Post-mortem of 431 graded tickets | No veto beats a class-wide recalibration. YES-floor misses are minutes events (25.8% of misses played under 0.8× projected minutes vs 10.5% of hits) |

The twin is valid: drives per 36 track the vendor rim-creation grade at r = 0.82, and persist game to game at 0.66–0.71. So the NBA null is not a measurement failure. The information is real, and it is already in the price.

---

## 4. Analog map: what "drives and paint touches" means in each sport

The NBA mechanism has three parts:

1. **Zone access.** The player gets the ball to the highest-value area.
2. **Conversion premium.** Attempts there convert at a higher rate and draw fouls.
3. **Floor stability.** Repeated access makes the counting stat less dependent on jump-shot variance.

| Sport | Closest analog | Data on disk (runner-readable) | Expected effect on leg hit probability | Test run here |
|---|---|---|---|---|
| NBA | Drives, paint touches, foul trips | ESPN play-by-play with coordinates (`data/raw/nba_v2/summary`, 344 games); CLA-143 twins | Higher points/FT floors on drivers; NO-ceiling risk on foul-drawers | Prior work (§3) |
| NHL | Inner-slot shot attempts (net-front / "home plate"); rush entries are covered by CLA-503 | NHL API play-by-play with shot coordinates (`research/nhl/cos050_cos051_2026-12-22/phys/pbp`, 600 games) | Higher goal and points rates. Ambiguous for SOG: slot looks are fewer but closer | §5 |
| NFL | RB inside runs (middle or guard), the "drive into the paint" of rushing. Red-zone touches are covered by CLA-134/505; QB designed runs and scrambles by CLA-503 | ESPN play text with direction (`data/raw/grading/espn_nfl_*.json` + 2026-12-15 backfill, 103 games, weeks 7–16) | Steadier carries (fewer losses) but fewer explosive runs: higher low rungs, lower middle and upper rungs | §6 |
| NCAAB | Rim attempts (LayUp, Dunk, Tip) share and rim efficiency | ESPN play-by-play (`data/cbb/summaries`, 2,757 games); CLA-143 `cbb_feat` | Team totals and spreads. NCAAB is off live tickets, so only Dabble and research use | §7 |
| NCAAF | Middle runs as a share of rushes | ESPN college play text ("rush middle/left/right"), 314 summaries | Clock and tempo: middle-heavy offences push totals down | §8 |
| MLB | Pitcher heart-of-zone rate (attacking the zone); batter pulled air-ball/barrel rate (MLB-03) | Statcast one-day sample only (`research/mlb_specialist/samples/sc.csv`); season over | Strikeout and hits-allowed floors; home-run tails | §9 (spec) |

---

## 5. NHL: inner-slot shot share

### 5.1 Feature definitions

**Source:** `nhl_slot_games.jsonl`, built from 600 games played Sep 29 – Dec 22, 2026.

- **Unblocked attempt:** typeCode 505 (goal), 506 (shot on goal) or 507 (missed shot). Blocked shots (508) are excluded, because their coordinates mark the block, not the shooter.
- **Inner-slot attempt:** an unblocked attempt with all three conditions true:
  - `zoneCode == "O"`;
  - 69 ≤ |xCoord| ≤ 90;
  - |yCoord| ≤ 10.

  That is the area from the goal line out about 20 ft, roughly the posts plus a margin either side.
- **Strictly-prior windows:** the last 10 earlier games, with at least 5 required.
  - `f10`: unblocked attempts per game.
  - `s10`: SOG per game.
  - `sl10`: slot attempts per game.
  - `slf10`: Σ slot attempts / Σ unblocked attempts.
  - `slfa`: the same share over the season to date.
  - `conv`: slot goals / slot SOG over the season to date.
- **Standardization:** within position (C, L, R, D), using means and SDs of the training rows only.

**Validity.** The extract has 50,360 unblocked attempts, 33,203 SOG (about 55 a game) and 3,849 goals.

| Measure | Slot | Overall |
|---|---:|---:|
| Share of unblocked attempts | 27.2% | — |
| Share of goals | 48.3% | — |
| Shooting % | 20.4% (1,860 of 9,096 SOG) | 11.6% |

The share is a persistent skill: `slf10` vs next-game slot share r = 0.459 (games with 2+ attempts). It is nearly independent of volume: r = 0.136 with `f10`.

By position (as-of means):

| Position | n | `slf10` | Slot att/game | Unblocked att/game | Goals/game |
|---|---:|---:|---:|---:|---:|
| C | 5,787 | 0.378 | 0.92 | 2.50 | 0.231 |
| L | 2,871 | 0.367 | 0.94 | 2.63 | 0.233 |
| R | 3,040 | 0.342 | 0.92 | 2.74 | 0.252 |
| D | 5,945 | 0.052 | 0.11 | 1.94 | 0.083 |

### 5.2 Panel and baselines

- `nhl_panel.jsonl` joins the features to the CLA-068 production v3 pmfs: 12,383 skater-games, Oct 21 – Dec 21.
- **SOG floor rung:** the largest k in 1..4 with production P(SOG ≥ k) ≥ 0.80. 4,016 rows have one; they hit 3,499 times against 3,461.8 expected.
- **SOG right-tail rung:** the smallest k in 3..8 with P(SOG ≥ k) ≤ 0.20. Every row has one: 1,536 hits against 1,401.4 expected, so production under-states tails.
- **Points 1+ and 2+:** from the production points pmf, forwards only.

**Walk-forward design.**
- Test dates run from Nov 15 to Dec 21 (30 dates). Each test date refits on all earlier dates.
- **Baseline** = production log-odds plus a fitted intercept (recalibration).
- **Feature model** = baseline plus one slope on the standardized feature.
- Brier differences carry date-clustered standard errors; a negative z means the feature helps.

### 5.3 Results against the production model

| Target | n (test) | Hit | Recal. baseline | Brier: baseline | + `slf10` | + `sl10` | + `slfa` | z (clustered) slf10 / sl10 / slfa |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| SOG floor (P ≥ 0.80) | 2,595 | 86.6% | 87.4% | 0.115259 | 0.115161 | 0.115292 | 0.115218 | −1.07 / +1.24 / −0.54 |
| SOG floor, 85%+ band | 1,802 | 88.3% | 89.2% | 0.102825 | 0.102639 | 0.102830 | 0.102764 | — |
| SOG right tail (P ≤ 0.20) | 7,836 | 12.4% | 12.4% | 0.107444 | 0.107445 | 0.107443 | 0.107444 | +0.03 / −0.06 / −0.01 |
| Points 1+ (forwards) | 5,181 | 39.8% | 39.3% | 0.217376 | 0.217410 | 0.217289 | 0.217402 | +1.69 / −0.57 / +0.69 |
| Points 2+ (forwards) | 5,181 | 10.8% | 11.2% | 0.088914 | 0.088963 | 0.088932 | 0.088954 | +1.36 / +0.22 / +1.90 |

**SOG floor terciles of `slf10`** (cuts at z = ±0.43, test rows):

| Tercile | n | Hit | Baseline | z |
|---|---:|---:|---:|---:|
| Low slot share | 990 | 87.5% | 87.7% | −0.22 |
| Middle | 815 | 86.1% | 87.3% | −1.03 |
| High slot share | 790 | 85.8% | 87.0% | −1.02 |
| 85%+ band, low | 717 | 90.0% | 89.4% | — |
| 85%+ band, high | 525 | 87.6% | 88.9% | — |

**SOG right tail, forwards, by `slf10` tercile:**

| Tercile | n | Hit | Baseline | z |
|---|---:|---:|---:|---:|
| Low | 1,918 | 12.8% | 13.2% | −0.52 |
| Middle | 1,659 | 14.7% | 13.5% | +1.51 |
| High | 1,604 | 11.5% | 12.7% | −1.50 |

**Points 1+ by `sl10` tercile (forwards):**

| Tercile | Hit | Baseline | z |
|---|---:|---:|---:|
| Low | 32.2% | 32.4% | −0.21 |
| Middle | 42.0% | 41.5% | +0.48 |
| High | 50.0% | 48.4% | +1.23 |

**Reading:**
- The production model already uses shot volume and points history, so the slot share adds nothing it can use.
- The fitted slope on `slf10` for SOG floors stayed negative: −0.079 log-odds per SD at the last fit. A slot-heavy skater's SOG count depends on getting to the net, which is game-state dependent; a point shooter's does not. This is the opposite of the NBA intuition that paint access stabilizes the floor.
- The only positive direction (slot volume → points) is z +1.23 in the top tercile and does not improve Brier enough to matter (−0.00009, z −0.57).
- **Sibling cross-check (CLA-513, same night, opponent side):** the *defence's* allowance of point shots (> 45 ft) lifted defencemen's SOG above the production pmf: z 4.63 overall, walk-forward z 3.19, with 1+ floors null. That is the mirror of this test, on the opponent side, and it is consistent with what I find here. The production SOG pmf is soft on *where* shots come from, but the softness shows up only in the middle and upper SOG rungs. It never shows up at the protected-floor rungs, and never on the offence's own slot share.

### 5.4 Results against the Kalshi mid

Tracked Kalshi NHL points legs come from CLA-152 `legs_trk.jsonl` (Dec 3–21). They are joined on date plus a first-initial-and-surname key, forwards only, with mids between 0.02 and 0.98. Errors are clustered by game. 1,397 of the joined rows are NO legs (the "player does not exceed X points" side). This is a calibration probe only: player NO ceilings are not used on live tickets.

| Cell | n | Games | Hit | Mid | z |
|---|---:|---:|---:|---:|---:|
| All NO legs | 1,397 | 96 | 83.2% | 81.9% | +0.90 |
| Low slot share (< 0.281) | 456 | 94 | 82.9% | 81.0% | +0.90 |
| Middle | 472 | 96 | 84.5% | 82.2% | +1.01 |
| High slot share (> 0.407) | 469 | 94 | 82.3% | 82.7% | −0.19 |
| High, mid ≥ 0.85 | 224 | 85 | 88.4% | 89.5% | −0.45 |
| Low, mid ≥ 0.85 | 200 | 86 | 90.0% | 89.2% | +0.39 |
| High, Dec 3–11 | 321 | 65 | 80.7% | 82.9% | −0.86 |
| High, Dec 12–21 | 148 | 29 | 85.8% | 82.1% | +1.14 |

High-slot forwards' NO-points legs run 0.4 points under the mid overall, and the sign flips between halves. The market prices goal-scoring role; slot share adds no information the mid lacks.

### 5.5 Game level: slot volume and tail totals

For each game I summed both teams' as-of slot attempts for and against (last 10 games, at least 5), and joined the result to DraftKings totals (`CLA-073_scripts/nhl_espn_odds.jsonl`). That gave 141 games, Nov 27 – Dec 21.

- Total residual (goals − total) vs slot volume: r = 0.105 (z ≈ 1.24).
- Slot volume vs the total itself: r = 0.08, so it is mostly unpriced, but also not predictive.

| Slot-volume tercile | n | Mean slot att | Mean residual | Goals ≥ total + 2.5 | Goals ≤ total − 2.5 |
|---|---:|---:|---:|---:|---:|
| Low | 47 | 41.5 | −0.10 | 11 | 9 |
| Middle | 47 | 44.6 | +0.12 | 10 | 9 |
| High | 47 | 48.3 | +0.31 | 10 | 8 |

The tail counts are flat across terciles. This agrees with CLA-120, where the xG twin, of which slot share is the main ingredient, failed on tail totals. It does not change the current booster screen (NHL NO Over 9.5 filtered by goalies, xG and referees).

---

## 6. NFL: RB inside-run share

### 6.1 Feature definitions

**Source:** ESPN play text, 103 games of 2026 (weeks 7–16; week 9 has only 3 games, week 7 one).

- **Directed carry:** a `Rush` play whose text contains a name immediately followed by one of seven phrases: `up the middle`, `left guard`, `right guard`, `left tackle`, `right tackle`, `left end`, `right end`.
  - The name is the token right before the direction phrase. This avoids the "X reported in as eligible" trap noted in CLA-134.
  - Kneel-downs and scrambles carry no direction and are excluded.
- **Inside carry:** a directed carry `up the middle` or at either guard.
- **`ins`:** Σ inside / Σ directed carries over earlier weeks, with at least 2 games and at least 15 carries.
- **Totals:** 4,917 directed carries, 56.1% inside. Inside carries average 3.77 yards and outside carries 4.00.
- **Persistence:** `ins` vs the same player's share in the target game r = 0.37 (122 player-games with 8+ directed carries).

### 6.2 Panel

The CLA-081 walk-forward rush-yard predictions for 2026 RBs give eight rungs per player-game: 25, 40, 50, 60, 75, 100 and 125 yards plus one personal rung. The M2 rung probabilities (`p2`) are the baseline: Brier 0.1442 against 0.1806 for the class-rate `pc`. Joined to `ins`, the panel has 216 player-games in 87 games.

| Inside-share tercile | n | Mean `ins` | Carries/game | Rush yards | 10+ yd carry rate |
|---|---:|---:|---:|---:|---:|
| Low (< 0.485) | 73 | 0.393 | 11.9 | 53.8 | 9.4% |
| Middle | 71 | 0.565 | 12.8 | 56.2 | 8.4% |
| High (> 0.647) | 72 | 0.719 | 12.9 | 49.6 | 6.9% |

### 6.3 Results

**Rung cells** (y − p2; naive z counts every rung as independent):

| Region | Tercile | n rungs | Hit | M2 | Naive z |
|---|---|---:|---:|---:|---:|
| Floor (p2 ≥ 0.6) | Low | 127 | 75.6% | 76.8% | −0.35 |
| | Middle | 142 | 83.1% | 76.9% | +1.81 |
| | High | 136 | 76.5% | 76.4% | +0.01 |
| Mid (0.25–0.6) | Low | 159 | 47.2% | 41.1% | +1.58 |
| | Middle | 161 | 39.8% | 42.2% | −0.65 |
| | **High** | 183 | **29.0%** | **40.5%** | **−3.25** |
| Tail (0.03–0.25) | Low | 242 | 14.5% | 12.3% | +1.02 |
| | Middle | 225 | 11.6% | 12.8% | −0.55 |
| | High | 216 | 9.3% | 12.4% | −1.43 |

**Game-clustered checks.** Rungs of the same player-game are not independent, so these are the numbers to read.

| Test | n | Games | Effect | z / t |
|---|---:|---:|---:|---:|
| Mid rungs, high tercile | 183 | 46 | −11.5 pts | **−2.45** |
| …weeks 7–12 | 54 | 14 | −1.7 pts | −0.21 |
| …weeks 13–16 | 129 | 32 | −15.7 pts | −2.69 |
| Mid + tail rungs, high tercile | 399 | 46 | −7.0 pts | −2.19 |
| Mid + tail rungs, low tercile | 401 | 49 | +3.7 pts | +0.99 |
| Continuous slope, mid + tail (per SD of `ins`, SD 0.147) | 1,186 | — | −3.3 pts | −1.66 |
| …weeks 7–12 | — | — | +0.1 pts | +0.03 |
| …weeks 13–16 | — | — | −5.5 pts | −2.11 |
| Continuous slope, floors | 405 | — | +2.3 pts | +0.64 |
| Mechanism check: 10+ yd rate instead of `ins`, mid + tail | 1,186 | — | +1.5 pts | +0.76 |
| Mechanism check: 10+ yd rate, floors | 405 | — | −3.4 pts | −0.87 |

**Reading:**
- Inside-heavy backs reach middle rush-yard rungs less often than the M2 model says. That fits the expected "steadier but less explosive" profile. However:
  1. Floors are unaffected (t +0.64). The protected-floor use case, where we place legs, sees nothing.
  2. The effect lives entirely in weeks 13–16. Weeks 7–12 are flat.
  3. The obvious mechanism, explosive-run rate, does not carry it (t +0.76, wrong sign). So the flag may stand in for something else, such as a goal-line/early-down role or late-season game script.
  4. At z −2.45 on a sample of 46 games it fails the 29-look correction (§11).
- It was not tested against Kalshi asks. The NFL rushing ladder quotes in `data/raw/weekend_football/` were not joined in this session.

### 6.4 Shadow flag specification: `NFL_RB_INSIDE_HEAVY` (shadow only)

```text
inputs  : ESPN play text for every earlier 2026/2027 game of the player (week < target week)
ins     = sum(inside directed carries) / sum(directed carries)
eligible: games_prior >= 2 and directed_carries_prior >= 15 and position == RB
flag    = ins > 0.647            # top tercile, fixed cut from this brief; do not refit
scope   = YES rush-yard rungs with model p in (0.25, 0.60)   # mid rungs only
action  = NONE (log only). Never applied to *PROT floors (p >= 0.60), which showed no effect.
```

---

## 7. NCAAB: rim share against spreads and totals

**Source:** CLA-143 `tt_cbb.jsonl` game rows, 1,730 lined games, Nov 10 – Dec 24. The features are as-of, from `cbb_rim.jsonl`:

- `rint`: the rim-share interaction of both teams.
- `reff`: the rim-FG% interaction.
- `rgap`: favourite minus underdog rim share.

Residuals come from the DraftKings close: `mres` is the favourite's margin minus the spread, and `tres` is the total minus the line. CLA-143 had already tested tail-total legs; the new looks here are the spread margin and continuous total slopes with HC0 errors.

| Look | Slope | t |
|---|---:|---:|
| Margin residual on `rgap` (per unit; SD 0.055 → +0.33 pts per SD) | +6.03 | 1.19 |
| …Nov 10–30 (792 games) | +6.82 | 0.88 |
| …Dec 1–24 (938 games) | +5.02 | 0.75 |
| Margin residual on `reff` | −1.12 | −0.25 |
| Total residual on `rint` | +3.57 | 0.93 |
| Total residual on `reff` | −14.81 | −2.37 |

| `rgap` tercile | n | Mean `rgap` | Favourite covers by 10+ | Favourite misses by 10+ | Mean margin residual |
|---|---:|---:|---:|---:|---:|
| Low | 576 | 0.020 | 17.9% | 20.7% | −0.48 |
| High | 577 | 0.140 | 19.9% | 20.5% | +0.19 |

The rim gap points the right way (better rim teams beat the spread by about a third of a point per SD), but it is far too small to move an extreme alt-spread booster. The `reff`-on-totals slope (t −2.37) is one of 29 looks and fails correction. CLA-143's walk-forward tail-leg harness found no gain from the same feature. NCAAB is off live tickets in any case, so this would only ever feed Dabble research.

---

## 8. NCAAF: middle-run share against totals

**Source:** 314 ESPN summaries, `data/raw/cfb/summary` (Oct 27 – Dec 26 PT). They contain 19,965 rush plays: 58.4% `rush middle` and 39.5% `rush left/right`.

- **Feature:** each offence's as-of middle share over earlier games, at least 2 games. The game feature `M` is the sum for both offences.
- **Outcome:** the total residual against the DraftKings close. 161 games qualify, Nov 14 – Dec 26.

| Look | Slope | t |
|---|---:|---:|
| Total residual on `M` (SD 0.165) | −1.42 per unit | −0.22 |
| Total residual on as-of rushes per game (SD 10.1) | +0.17 per rush | 1.76 |
| Total line on `M` (is it priced?) | +4.46 | 1.16 |

| `M` tercile | n | Mean residual | Under by 14+ | Over by 14+ |
|---|---:|---:|---:|---:|
| Low | 53 | +2.16 | 10 | 10 |
| Middle | 54 | +2.83 | 6 | 9 |
| High | 54 | +0.63 | 8 | 10 |

Null. Kalshi lists no NCAAF player props (CLA-505), so there is no player-level use either. ESPN's close is contaminated in two bowls (CLA-062). With t −0.22, correcting it cannot change the verdict.

---

## 9. MLB: specification only

**Analogs:**
- **Pitcher "attack the zone":** heart-of-zone rate, meaning the share of pitches in Baseball Savant's "heart" attack region. With the pitch-level `zone` field (1–9 strike-zone grid) the closest proxy is zone 5, the centre cell; with `plate_x`/`plate_z` it is the inner rectangle of the batter's zone. Expected effect: a higher strikeout floor via fewer walks, but more hard contact, so hits-allowed NO legs run riskier.
- **Batter "paint touch":** pulled air-ball and barrel share (catalog MLB-03). Expected effect: home-run and total-bases tails.

**Data:** only a one-day Statcast sample is on disk (`research/mlb_specialist/samples/sc.csv`, slim extract in `CLA-070_scripts/sc_slim.jsonl`). The 2026 season is over and the chase legs are spent (CLA-503), so 2027 is the holdout.

**Test plan for spring 2027:**
1. Pull Statcast daily, saving each day's snapshot before first pitch.
2. Build 30-day as-of heart-zone rate per starter and pulled-air share per batter.
3. Score walk-forward against the `research/mlb_specialist` K and outs ladder probabilities, then against Kalshi mids.
4. Use the same harness as §5.2 (offset logistic, date-clustered Brier difference).
5. Pre-register the cuts before opening any 2027 result.

**Prior from the other five sports:** expect "priced." The K model already uses whiff and called-strike rates, which overlap heart-zone rate.

---

## 10. Impact on each betting product

| Product | Effect of this brief | Action |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | No sport shows a floor gain from zone-attack stats. NHL slot-heavy SOG floors run 1.2 pts *under* the model (z −1.0, not significant). NFL floors are flat. NBA floor gains are priced | None. Keep the CLA-422 routing: floor misses are minutes events (foul trouble, injury latency, blowout/OT) |
| **Right-tail breakouts** | NHL SOG tails null. NFL inside-heavy backs under-hit middle and upper rush rungs (shadow lead). NBA tails priced | Log `NFL_RB_INSIDE_HEAVY`; no live use |
| **Independent extreme tail-total / spread boosters** | NHL slot volume null on totals (141 games). NCAAB rim gap +0.33 pts per SD on margin, null. NCAAF middle share null | None. Booster screens unchanged |
| **Dabble 16-leg accuracy** | No usable sorter. CLA-233 showed Dabble NBA rows unordered by drive tercile; nothing new for NHL or NFL | None. Slips stay at exactly 16 legs, built by existing rules |
| **Combo multiplier efficiency** | Zone-attack stats are not priced into multipliers in any detectable way. The cost the earlier briefs found is exposure (leg reuse, same-player stacks co-missing 2.1×), not leg selection | None. Keep the exposure caps |
| **Pre-bet audit / post-mortem** | Useful as a *descriptive* tag only. When a slot-heavy skater's SOG floor or an inside-heavy back's mid rung misses, tag the miss "zone-dependent role" so the post-mortem can count it | Optional audit tag; no veto |

---

## 11. Multiple-testing ledger

I counted 29 primary looks in this brief, each a Brier comparison, slope or primary cell. Tercile sub-cells and half splits are diagnostics and not counted. Bonferroni at α = 0.05 over 29 looks needs |z| ≥ 3.13.

| Family | Looks | Largest \|z\| (sign) |
|---|---:|---|
| NHL walk-forward vs production (4 targets × 3 features) | 12 | 1.90 (+, harmful: `slfa` on points 2+) |
| NHL vs Kalshi mid (high tercile, NO legs) | 1 | 0.19 |
| NHL game totals (slot volume, slot share) | 2 | ≈ 1.24 |
| NFL inside share (3 slopes, 3 tercile cells, 2 mechanism slopes) | 8 | 2.45 (−, mid rungs, high tercile) |
| NCAAB rim (4 slopes) | 4 | 2.37 (−, `reff` on totals) |
| NCAAF middle share (2 slopes) | 2 | 1.76 |
| **Total** | **29** | **2.45, below 3.13** |

Nothing survives. Add these 29 looks to the family's running count; CLA-143's 342 cells already sit in it.

---

## 12. Red team (Maya) and builder notes (Devon)

**Maya's challenges, and what holds up:**

1. **"Your NHL slot box is arbitrary."**
   - The definition is a standard inner-slot approximation, and it validates: 48% of goals and 20.4% shooting.
   - A wider high-danger box would raise the overlap with volume (`f10`), which is already in the production model.
   - I did not tune the box, so there is no tuning to inflate the result.
2. **"NHL coordinates flip by period."**
   - The test uses |x| with `zoneCode == "O"`, so a shot in the offensive zone is always measured against the attacked net.
   - Side orientation does not matter.
3. **"Recalibrated baseline flatters the feature."**
   - Both arms get the same intercept refit; the feature arm adds one slope.
   - The baseline Brier is slightly *worse* than raw production on SOG floors (0.11526 vs 0.11516), because production was under-predicting points and tails but not floors.
   - Feature arms that do not beat the raw production Brier either are null by any standard.
4. **"NFL rungs are correlated within a player-game."**
   - Yes. That is why the naive z −3.25 is not the reported number; the game-clustered z is −2.45.
   - The half split (null in weeks 7–12) is the stronger warning.
5. **"The NFL join may mismatch players."**
   - The key is team plus first initial plus surname. 216 of the 859 CLA-081 2026 rush-yard rows qualified. Most of the rest fall in weeks with no ESPN play text on disk (weeks 1–7), or fail the ≥ 2 prior games and ≥ 15 carries filter.
   - Mismatches would bias toward null, not toward the observed negative cell.
6. **"Sealed data?"**
   - Nothing on or after Dec 27 was read.
   - The NCAAF game with kickoff 2026-12-27T00:30Z is Dec 26, 4:30 PM PT, so it is pre-seal.

**Devon's build notes:**
- The NHL slot extractor is cheap (one jq pass, under a minute over 600 games) and reusable for any NHL shot-location brief. Prefer reusing it to writing a new one.
- `NFL_RB_INSIDE_HEAVY` needs only ESPN play text, which the grading pipeline already pulls.

---

## 13. Shadow output schema (`cla514.zone_attack.v1`)

One JSON line per (date, sport, player or game, market, rung). It is written only by a research job and never read by the placer, the pre-bet gate, or the Dabble builder.

```json
{
  "schema": "cla514.zone_attack.v1",
  "asof_utc": "2027-01-04T18:00:00Z",
  "slate_date": "2027-01-04",
  "sport": "NHL|NFL|NCAAB|NCAAF|MLB",
  "entity_type": "player|game",
  "entity_id": "nhl:8478402 | espn_nfl:4361579 | espn_game:401...",
  "team": "EDM",
  "market": "SOG|PTS|RUSH_YDS|TOTAL|SPREAD|K",
  "rung": 3,
  "side": "yes|no",
  "baseline_p": 0.812,
  "baseline_src": "prod_v3_pmf|cla081_m2|kalshi_mid|dk_close",
  "features": {
    "nhl_slf10": 0.41, "nhl_sl10": 1.3, "nhl_slfa": 0.39, "nhl_f10": 3.2,
    "nfl_ins": 0.71, "nfl_dir_carries_prior": 46, "nfl_games_prior": 4,
    "ncaab_rgap": 0.12, "ncaab_reff": -0.03,
    "ncaaf_mid_share_sum": 1.35
  },
  "feature_window": {"games": 10, "min_games": 5, "strictly_prior": true},
  "flags": ["NFL_RB_INSIDE_HEAVY"],
  "flag_version": "cla514.v1-fixed-cuts",
  "status": "OK|STALE|INSUFFICIENT_HISTORY|JOIN_MISS",
  "promoted": false,
  "action": "NONE"
}
```

**Grading fields** are appended after settlement by a separate job: `y`, `settled_utc`, `mid_at_place`, `ask_at_place`. Grading never runs on sealed dates for research until Blaine lifts the seal.

---

## 14. Prototype pseudocode

```python
# Research-only prototype; never imported by live code.
import json, math

def inner_slot(details):
    if details.get("zoneCode") != "O" or details.get("xCoord") is None or details.get("yCoord") is None:
        return False
    x, y = abs(details["xCoord"]), abs(details["yCoord"])
    return 69 <= x <= 90 and y <= 10

def nhl_player_game_counts(pbp):
    out = {}
    for pl in pbp["plays"]:
        if pl.get("typeCode") not in (505, 506, 507):      # goal, SOG, missed; blocked excluded
            continue
        d = pl["details"]
        pid = d.get("shootingPlayerId") or d.get("scoringPlayerId")
        r = out.setdefault(pid, dict(f=0, s=0, g=0, sl=0))
        r["f"] += 1
        r["s"] += pl["typeCode"] in (505, 506)
        r["g"] += pl["typeCode"] == 505
        r["sl"] += inner_slot(d)
    for spot in pbp["rosterSpots"]:                        # zero rows for dressed skaters
        if spot["positionCode"] != "G":
            out.setdefault(spot["playerId"], dict(f=0, s=0, g=0, sl=0))
    return out

def asof_slot_share(history, target_date, window=10, min_games=5):
    prior = [h for h in history if h["date"] < target_date][-window:]
    if len(prior) < min_games:
        return None
    F = sum(h["f"] for h in prior)
    return sum(h["sl"] for h in prior) / F if F else None

INSIDE = ("up the middle", "left guard", "right guard")
DIRS = INSIDE + ("left tackle", "right tackle", "left end", "right end")

def nfl_inside_share(prior_carries):
    directed = [c for c in prior_carries if c["dir"] in DIRS]
    if len({c["game"] for c in directed}) < 2 or len(directed) < 15:
        return None
    return sum(c["dir"] in INSIDE for c in directed) / len(directed)

def nfl_flag(ins, model_p):
    return ins is not None and ins > 0.647 and 0.25 < model_p < 0.60   # log only

def shadow_row(**kw):
    row = {"schema": "cla514.zone_attack.v1", "promoted": False, "action": "NONE"}
    row.update(kw)
    return json.dumps(row)
```

The jq programs that produced every number in this report are in `CLA-514_scripts/README.md` (N1–N6, F1–F3, C1). The Python above has **not been executed**, because the runner refuses Python. Treat it as a specification, and check it against the jq outputs before any use.

---

## 15. Promotion criteria (all must hold)

1. **Pre-registration.** Fixed cuts (NFL `ins` > 0.647; NHL tercile cuts frozen from this brief), fixed rung scope, and a fixed baseline (`cla081_m2` for NFL, the Kalshi mid where a quote exists), all logged before any 2027 forward result is opened.
2. **Forward sample.** At least 60 independent games for the NFL flag in the 2027 forward log (the 2026 regular season is nearly over), or a full NHL month of at least 1,500 floor legs.
3. **Forward t ≥ 3.0**, clustered by game, on hit − baseline. The sign must match this brief in both halves of the forward window.
4. **Against the price.** The effect must survive against the Kalshi mid, not only against our model. Leg probability is the mid (CLA-274).
5. **Brier.** The walk-forward Brier improvement must be negative with date-clustered z ≤ −2 on the forward window.
6. **Ledger.** Every tested version is counted in the multiple-testing ledger, and one untouched holdout is kept.
7. **Sign-off.** Blaine sees the result and says yes. Until then `promoted=false` and `action=NONE`.

If a flag is ever promoted, the only allowed use is a **removal** (skip a YES mid-rung leg on a flagged back). It can never add a NO ceiling leg (standing order), never move to a tighter rung (switch player instead), and never touch `*PROT` floors.

---

## 16. Limitations

- **One season per sport, short windows:** NHL Oct–Dec, NFL weeks 7–16, NCAAB Nov–Dec, NCAAF mostly November games and bowls.
- **NHL:** no shift or tracking data, so slot share is attempt-based (where the shot was taken), not touch-based (time in the slot). A true "slot touch" feed (NHL EDGE) might differ.
- **NFL:** ESPN direction text is the gap the runner was aimed at, not the actual gap. It is coarse (seven labels) and missing on scrambles. Coverage is thin before week 8.
- **Price coverage:** NHL points legs have Kalshi mids; the NHL SOG floors, NFL rush rungs and college games were scored against models or the DraftKings close only.
- **No Python:** all modelling is one-slope offset logistic or OLS in jq. A richer model could find interactions, but four earlier NBA briefs found none with richer features.

---

## 17. Reproduction

From `/workspace/master-betting`, run README programs N1 → N2 → N3 → N4 (×4 variants) → N5, then N6, then F1 → F2 → F3, then C1 and the §8 totals program. Expected outputs and golden values are in `CLA-514_scripts/README.md`. Runtime is under 5 minutes in total. No network, no database, and no sealed dates.

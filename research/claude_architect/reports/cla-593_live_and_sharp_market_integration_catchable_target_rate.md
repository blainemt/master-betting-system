# CLA-593 — Live and Sharp-Market Integration: Catchable Target Rate (NFL-03)

Claude Architect, Worker 3. Written 2026-12-28 between 04:25 and about 04:50 PT. Research, spec and prototype only. I placed no bets, sent no RFQs, edited no production code, opened no SQLite database and did not commit. Every number comes from read-only `jq` passes over JSON/JSONL files. Python was refused in this runner, so the prototype in `CLA-593_scripts/` has not been run.

Personas used in this brief: **Devon** builds the live gate, **Maya** red-teams it (§9), and **Sora** writes the open-exploration note (§11).

---

## 0. Bottom line (read this first)

1. **Catchable target rate has no live role.** Inside a game it does not carry from the first half to the second.
   - Team uncatchable share (clean incompletions plus hit-as-threw, over targets): first half vs second half r = **0.02** (SE 0.09, 121 team-games).
   - Receiver catch rate: r = **−0.11** (SE 0.12, 72 receiver-games with 4+ targets in each half).
   - Adding the first-half uncatchable terms to a halftime state model changes walk-forward Brier by **−0.0026 to +0.0023**, inside about two standard errors in all 8 cells, with no consistent sign.
   - Together with five earlier briefs (CLA-129, 219, 314, 408, 500), the statistic stays an **ordering tie-break only**. It never changes a probability, pregame or live.
2. **Live state matters a lot, and only through volume and the clock.** Take a pregame YES receiving floor rated about 0.89 that is still open at halftime:
   - receptions floors hit **75.4%** (57 legs, 28 games);
   - receiving-yards floors hit **77.4%** (31 legs, 21 games).
   - Half of all such floors are already cleared by halftime, and those are worth nothing to add live.
   - On real tickets, in-play YES receiving legs hit **64.1%** at a mean ask of **0.867** (39 legs with an ask, 16 player-games; gap −22.6 pts, clustered t −1.7). Pregame YES legs hit **79.9%** at 0.857, and pregame NO legs hit **90.1%** at 0.858.
3. **Proposed rule G-LIVE-REC-1 (shadow): no in-play YES receiving leg, Protected or not, on any ticket.**
   - In play, a NO ceiling is allowed only if the halftime state model (§5.6) rates it **0.95 or higher** *and* it passes the standard price gates. Walk-forward NO legs rated 0.95+ at halftime hit **96.5%** (318 legs, 36 games).
   - Cost: in the real December record it removes 39 in-play YES legs priced at a combined multiplier of about 1.15× each, and those legs hit at 74% of their price.
4. **Sharp-market and injury integration for this topic is a staleness-and-requote layer, not a probability shift.**
   - The NFL Odds API archive holds player props only at about **T−96 h (open)** and **T−1 to 6 min (close)**. Intra-day prop steam therefore cannot be measured from history. The live 5M feed is the only source, and the rules in §5.4 stay shadow until 4+ NFL Sundays of timed captures exist.
   - From the other sports (CLA-113): a sharp move of 2 pp or more against a leg cuts its hit rate by about the size of the move, and re-quoting fixes it. Shifting probabilities does not.
   - The one NFL game-line signal comes from joining CLA-591's sharp open→close lines to 2023 receiving legs (§4.7). An **implied team total drop of 1.5+ points** goes with YES breakouts hitting 4–7% vs 17% rated (50 legs) and YES floors 75–87% vs 91–93% (27 legs). NO ceilings are unaffected.
   - Proposed rule ST3: block YES floors and breakouts on that team until the QB identity is confirmed and the leg is re-quoted (shadow).
5. **Nothing here goes live** without Blaine's yes and a forward t ≥ 3.0. The Dec 27+ games were dropped before I looked at any outcome (§2.3).

---

## 1. Scope and question

**Catchable target rate (catalog NFL-03)** = catchable targets ÷ charted targets per receiver (and per QB), excluding throwaways and spikes, from FTN `is_catchable_ball` (`research/discovery/niche_micro_stats_catalog.md:41`).

The brief asks how this statistic combines with three things before placement:

- sharp-book steam from The Odds API 5M feed;
- injury news;
- live in-game state.

Specifically: timing, staleness checks, and gating or boosting of legs. Sport scope is the NFL; the statistic does not exist in the other five core sports. §10 lists the analogues there, and no soccer, tennis or UFC is involved.

**Status of the real statistic.** FTN charting files sit outside the readable repo (CLA-129, CLA-219). As in earlier briefs, the stand-in is the ESPN play-text classifier from CLA-219: CMP / PD (pass defensed) / CLEAN (clean incompletion) / HIT (hit as thrown) / INT / NOTGT. "Uncatchable-like" = CLEAN + HIT. Text targets equal box targets in 1,218 of 1,226 receiver-games (CLA-219), and in this brief text receptions equal box receptions in **556 of 561** joined receiver-games.

### 1.1 Prior evidence on NFL-03 (not re-derived)

| Brief | Finding that constrains this one |
|---|---|
| CLA-129 | No catch proxy improves walk-forward Brier at any of 12 rungs (120 tests, 0 at t ≥ 2). Catch heat regresses. Projected targets × catch proxy = projected targets alone. |
| CLA-219 | Text uncatchable rate does not persist game to game (team r −0.02). Notes rank NO legs but fail as haircuts. |
| CLA-314 | Rules reduce to rung + target volume + one leg per player. The volume gate (10+ targets per game over the last four) plus box rating 0.96+ hits 96.4% (909 legs). |
| CLA-408 | 49% of missed YES player-games are volume collapses and 18% catch shortfalls; pre-game catch rate does not see either. In-play YES receiving legs hit 59% vs 81% pregame (5 games). |
| CLA-500 | Cross-sport transfer: volume traits persist, accuracy traits are noise. |
| CLA-113 | Steam of 2 pp or more against a tail leg cuts its hit rate by about the size of the move (NBA, NCAAB, MLB). NFL could not be tested (35 games). |
| CLA-114 | Kalshi re-prices teammates 10–20 minutes after an ESPN injury stamp. Our archive sees the item a median 21 minutes after the stamp. Re-quote; do not shift. |
| CLA-124 / CLA-075 | In-game Kalshi asks are calibrated at 90–99¢. A confident state model that disagrees with the ask is usually a model or feed error. |

---

## 2. Data, splits and holdout

### 2.1 Sources (all read-only)

| Source | Use |
|---|---|
| `data/raw/grading/espn_nfl_*.json` (89 files, weeks 7–16 of 2026) | Play-by-play with period, clock, wall clock, running score and play text |
| `reports/CLA-129_scripts/j3.jsonl` (2026 rows) | Walk-forward pregame rung probabilities `p2`, baseline mean `mu`, realised box `x` for receptions and receiving yards |
| `reports/CLA-407_scripts/dec_nfl_legs_v2.jsonl` | 864 December NFL ticket-legs with ask, PRE/LIVE timing from order-id times, lead hours, QB-change flag |
| `data/odds_api_historical/event_odds/sport=nfl/*` (850 parquet files) | Footer metadata only, read with `strings`: snapshot request time vs kickoff, market names |

### 2.2 Walk-forward design

- Unit: receiver-game (WR/TE with a CLA-129 pregame row), N = 561 across 81 games.
- Split A: fit weeks 7–11, test weeks 12–16. Split B: fit weeks 7–12, test weeks 13–16.
- Every feature used at halftime is known at halftime: first-half receptions, yards and targets; first-half team uncatchable share; pregame `mu`.
- The pregame probabilities are the CLA-081/129 walk-forward ratings, built from strictly earlier games.
- Standard errors are clustered by game.

### 2.3 Holdout handling

- The first extract pulled all 89 files. **Eight games kicked off on Dec 27 PT or later** (ESPN ids 401873144, 146, 148, 149, 150, 151, 152, 153).
- I dropped them by kickoff wall clock (first play ≥ 2026-12-27T08:00Z) and deleted the unfiltered file before computing anything. I saw only their kickoff times.
- The real-leg table was filtered to slate dates before Dec 27 (`d < 261227`; its maximum is 261226).
- Dec 26 WAS@MIN (kickoff 5:11 PM PT Dec 26) is in-sample.

---

## 3. Feature definitions (exact)

All counts are per receiver-game unless marked team. "H1" = periods 1–2; "H2" = periods 3+ (overtime included).

| Name | Definition |
|---|---|
| `t1`, `t2` | Targets in H1 / H2: pass plays whose text names the receiver as the target (CMP, PD, CLEAN, HIT, INT with "intended for"). No Play and spikes are excluded, and so is the two-point tail of a play's text. |
| `c1`, `c2` | Receptions in H1 / H2 (class CMP). |
| `y1`, `y2` | Receiving yards in H1 / H2 = `statYardage` of CMP plays. Matches box yards exactly in 524 of 561 rows, and within 3 yards in 528. |
| `u1`, `u2` | Uncatchable-like targets (CLEAN + HIT). |
| `tu1/tt1` (team) | Team H1 uncatchable share = team CLEAN + HIT over team targets in H1. Centred at the league H1 mean 0.197 (0.19 in the model; league H2 0.187). Set to 0 if the team had fewer than 5 H1 targets. |
| `mu_rec/2`, `mu_yds/2` | Half the pregame baseline mean (CLA-081 model). |
| `qchg` (team) | Main passer in H2 ≠ main passer in H1 (most attempts). Only 3 of 162 team-games, so not testable here. |
| `need` | YES: rung − H1 stat (open if > 0). NO: the leg is lost at H1 if H1 stat ≥ rung; otherwise the room is rung − 1 − H1 stat. |
| Rung ladders | Receptions 2, 3, 4, 5, 6, 8, 10; yards 15, 25, 40, 50, 75, 100, 125 (CLA-129). |
| Pregame leg set | Per receiver and market: YES at the highest rung with `p2 ≥ 0.85`; NO at the lowest rung index ≥ 2 with `p2 ≤ 0.15` (NO probability = 1 − `p2`). |

**Halftime state models (OLS for the H2 mean; tail from the stated distribution):**

- `b0`: H2 = a + b·`mu/2` + c·(H1 stat).
- `b1`: `b0` + d·`t1` (live volume).
- `c`: `b1` + e·(team H1 uncatchable share − 0.19) + f·`u1` (live catchability).
- Receptions tail: Poisson(max(fitted, 0.05)). Residual variance/mean on the fit set = 1.23, so the Poisson is mildly under-dispersed; a negative binomial is the obvious refit (§9).
- Yards tail: empirical distribution of (y2 + 5)/(fitted + 5) on the fit set.

---

## 4. Results

### 4.1 Within-game persistence: catchability does not carry; volume does, modestly

| Pair (H1 → H2) | n | r | SE |
|---|---:|---:|---:|
| Team uncatchable share (10+ targets each half) | 121 team-games | **0.019** | 0.092 |
| Team targets | 162 | 0.032 | 0.079 |
| Receiver uncatchable share (4+ targets each half) | 72 | −0.156 | 0.117 |
| Receiver catch rate (4+ targets each half) | 72 | −0.114 | 0.118 |
| Receiver H1 uncatchable share → H2 catch rate (3+ each half) | 167 | −0.057 | 0.078 |
| Team H1 uncatchable share → receiver H2 catch rate | 334 | −0.039 | 0.055 |
| Receiver target **share** (team 8+ targets each half) | 502 | **0.285** | 0.041 |
| Receiver targets | 561 | 0.262 | 0.039 |
| Receiver receptions | 561 | 0.190 | 0.041 |
| Receiver yards | 561 | 0.110 | 0.042 |

The receiver-level correlations include between-player quality, so they overstate within-game information. The regression coefficients below remove that by conditioning on `mu`.

**Reading.** The same QB, defence, weather and game in both halves still give no carry-over in catchability. Volume (target share) is the only live receiving signal. This matches CLA-408 (misses are volume collapses) and CLA-500 (volume persists, accuracy does not).

### 4.2 Fitted halftime coefficients

| Split | Market | `b1`: const, mu/2, H1 stat, t1 | `c`: adds team-unc, u1 |
|---|---|---|---|
| A (fit wk 7–11) | receptions | 0.036, **0.784**, **−0.101**, **0.132** | +0.526, +0.016 |
| B (fit wk 7–12) | receptions | 0.018, 0.778, −0.060, 0.122 | +1.002, +0.105 |
| A | yards | 2.35, 0.776, −0.068, 0.947 | +14.6, +0.41 |
| B | yards | 0.95, 0.821, −0.036, 1.041 | +16.3, +1.73 |

- H2 output is mostly the pregame mean. The **H1 stat has a small negative coefficient once H1 targets are in the model**: H1 catches above the target count regress, which is the catch-luck mean reversion.
- Each H1 target adds about 0.12–0.13 H2 receptions and about 1 H2 yard.
- The team uncatchable coefficient is *positive*: a messy first half goes with more second-half volume, which is a trailing-script channel, not catch skill. It adds nothing on Brier (§4.3).

### 4.3 Walk-forward halftime re-grade of pregame 85%+ legs

Open = not yet settled at halftime. `pre` = pregame rating. Brier is computed on open legs. Δ = Brier(other) − Brier(`b1`), where a positive value means `b1` is better; [mean, game-clustered SE].

| Split | Market | Side | Legs (games) | Won at H1 | Lost at H1 | Open n (g) | Open hit | pre | b1 | Brier pre | Brier b1 | Brier c | Δ pre−b1 | Δ c−b1 |
|---|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| A | rec | YES | 115 (35) | 58 | 0 | 57 (28) | **0.754** | 0.889 | 0.776 | 0.207 | 0.171 | 0.168 | +0.036 ± 0.024 | −0.003 ± 0.001 |
| A | rec | NO | 253 (36) | 0 | 3 | 250 (36) | 0.916 | 0.905 | 0.937 | 0.077 | 0.058 | 0.058 | **+0.019 ± 0.006** | +0.000 ± 0.000 |
| A | yds | YES | 79 (33) | 48 | 0 | 31 (21) | **0.774** | 0.888 | 0.598 | 0.184 | 0.193 | 0.190 | −0.009 ± 0.048 | −0.004 ± 0.003 |
| A | yds | NO | 249 (36) | 0 | 5 | 244 (36) | 0.930 | 0.904 | 0.915 | 0.066 | 0.056 | 0.056 | +0.010 ± 0.006 | −0.000 ± 0.001 |
| B | rec | YES | 65 (20) | 34 | 0 | 31 (17) | 0.807 | 0.890 | 0.758 | 0.164 | 0.152 | 0.150 | +0.012 ± 0.037 | −0.002 ± 0.004 |
| B | rec | NO | 143 (20) | 0 | 2 | 141 (20) | 0.908 | 0.901 | 0.915 | 0.083 | 0.051 | 0.053 | **+0.032 ± 0.011** | +0.002 ± 0.001 |
| B | yds | YES | 45 (19) | 27 | 0 | 18 (12) | 0.722 | 0.887 | 0.602 | 0.222 | 0.200 | 0.196 | +0.022 ± 0.071 | −0.004 ± 0.002 |
| B | yds | NO | 139 (20) | 0 | 4 | 135 (20) | 0.919 | 0.903 | 0.910 | 0.075 | 0.067 | 0.066 | +0.009 ± 0.007 | −0.001 ± 0.001 |

**Findings**

- **About half of pregame YES floors are already won at halftime** (58 of 115, 48 of 79). Adding them live adds a ~1.0 leg at a price above 0.99 at best, which is a zero-lift safety leg (CLA-124).
- **The other half are 72–81% legs, not 89% legs.** Re-pricing an open YES floor at its pregame number overstates it by 8–15 points in all four cells.
- The state model is roughly calibrated on receptions. On yards it is too pessimistic (0.60 rated vs 0.72–0.77 hit): the residual-ratio tail is too wide for small `need`. It is not safe as a YES buyer either way.
- For NO ceilings the state model beats the stale rating on Brier in all four cells. The two receptions cells are the clearest (t ≈ 3.0 and 2.9); yards are t ≈ 1.6 and 1.3. This is just information arriving: the ask would re-price too, and no in-game NFL prop quotes are readable to test against.
- **The catchability terms (`c` vs `b1`) are null:** 8 cells range from −0.0040 to +0.0023, and none clears 2 SE in a consistent direction.

### 4.4 Halftime-model calibration (Split A test weeks 12–16, open legs, both markets)

| Side | b1 band | n (games) | Mean b1 | Hit | Pregame rating of the same legs |
|---|---|---|---:|---:|---:|
| NO | < 0.60 | 17 (14) | 0.396 | 0.353 | 0.881 |
| NO | 0.60–0.80 | 30 (18) | 0.720 | 0.767 | 0.891 |
| NO | 0.80–0.90 | 56 (30) | 0.862 | 0.875 | 0.894 |
| NO | 0.90–0.95 | 73 (27) | 0.932 | **0.973** | 0.896 |
| NO | ≥ 0.95 | 318 (36) | 0.984 | **0.965** | 0.910 |
| YES | < 0.60 | 25 (16) | 0.514 | 0.600 | 0.883 |
| YES | 0.60–0.80 | 27 (16) | 0.690 | 0.815 | 0.888 |
| YES | 0.80–0.90 | 25 (15) | 0.844 | 0.800 | 0.889 |
| YES | 0.90–0.95 | 9 (7) | 0.918 | 0.889 | 0.909 |
| YES | ≥ 0.95 | 2 (2) | 0.965 | 1.000 | 0.885 |

- The NO ≥ 0.95 band (318 legs) hits 96.5% against a model mean of 98.4%. The model is about 2 points over-confident at the top, so a live NO ceiling must also pass the ask.
- No open YES band reaches 0.90 with useful sample: 11 legs are at 0.90+, and the model's own 0.80–0.90 band hits 80%.

**Open YES floors by what is still needed (Split A test)**

| Market | Need at H1 | n (games) | Hit | b1 | Pregame |
|---|---|---|---:|---:|---:|
| Receptions | 1 more | 38 (22) | 0.842 | 0.858 | 0.887 |
| Receptions | 2 more | 17 (17) | **0.647** | 0.612 | 0.892 |
| Receptions | 3+ more | 2 (2) | 0.000 | 0.609 | 0.889 |
| Yards | ≤ 10 more | 10 (9) | 0.900 | 0.724 | 0.892 |
| Yards | 11–25 more | 20 (17) | 0.750 | 0.541 | 0.887 |
| Yards | 26+ more | 1 (1) | 0.000 | 0.478 | 0.873 |

**Open receptions YES floors by H1 targets (test weeks 12–16):** t1 ≤ 1: 13 of 20 (65.0%, 17 games); t1 = 2–3: 26 of 31 (83.9%); t1 ≥ 4: 4 of 6. Low first-half volume is the live warning sign, not the catch rate.

### 4.5 Real placed NFL receiving legs (Dec 14–26, before the holdout)

From `CLA-407_scripts/dec_nfl_legs_v2.jsonl`, class `pass_rec`. Voids are excluded. Placement timing comes from Kalshi order-id times.

| Timing | Side | Legs with ask | Player-games | Hit | Mean ask | Hit − ask | Clustered SE | t | Brier at ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| PRE | NO | 111 | 42 | 0.901 | 0.858 | +0.043 | 0.035 | 1.24 | 0.085 |
| PRE | YES | 164 | 34 | 0.799 | 0.857 | −0.059 | 0.097 | −0.60 | 0.173 |
| LIVE | NO | 32 | 13 | 0.781 | 0.856 | −0.075 | 0.126 | −0.60 | 0.178 |
| LIVE | YES | 39 | 16 | **0.641** | 0.867 | **−0.226** | 0.132 | −1.71 | 0.247 |

Counting all legs, including those with no ask: LIVE YES 27 of 46 (58.7%) and PRE YES 147 of 184 (79.9%). Another 105 legs have unknown timing and hit 66.7%.

**Placement horizon, pregame only** (all legs; asks where recorded):

| Side | Lead | Legs (pg) | Hit | Mean ask |
|---|---|---|---:|---:|
| YES | 24 h+ | 39 (13) | 0.744 | 0.871 |
| YES | 2–6 h | 48 (20) | 0.813 | 0.855 |
| YES | 0–2 h | 95 (23) | 0.811 | 0.851 |
| NO | 24 h+ | 28 (16) | 0.821 | 0.809 |
| NO | 0–2 h | 81 (28) | 0.938 | 0.879 |

- Early pregame YES legs (24 h+) ran 12.7 points under their ask, against about 4 points under for 0–6 h. That is 13 player-games, so it is descriptive.
- It agrees in direction with the staleness rule in §5.3: legs bought before the NFL inactive list should be re-checked when it lands.
- The QB-change flag fired on 2 legs (1 player-game), which is not testable.

### 4.6 NFL sharp-book archive: what exists and what cannot be measured

The archive (`data/odds_api_historical/event_odds/sport=nfl/`) has three kinds of snapshot:

- `kind=open`: 22 files, requested a median **96 h** before kickoff (range 11.9–96 h).
- `kind=close`: 27 files, requested **1–6 min** before kickoff (quartiles 1 / 3 / 4 min, 22 parsed).
- `kind=close_alts`: 801 files.

Footers list books from `betmgm` to `williamhill_us` and markets from `alternate_spreads` to `player_rush_yds_alternate`. That range includes the reception markets alphabetically, but the column contents were not readable without Python.

Consequences:

- There are no intermediate prop snapshots, so NFL **prop steam between T−96 h and T−5 min cannot be backtested** from the archive.
- The close is a clean pregame reference for post-mortem CLV. Unlike CLA-284's NBA close, which was read a median 51 minutes after the last Kalshi quote, the NFL close sits 1–6 minutes before kickoff.
- The intra-day timing of NFL steam and news must come from forward 5M-feed captures. §5.4 specifies them.

### 4.7 Game-line steam on receiving legs (2023 season, sharp open → close)

Sibling brief CLA-591 (written the same morning) found a jq-readable sharp NFL open/close source: `data/odds_api_historical/nfl_open_afl14/`, Tuesday opens and per-kickoff closes, 2020–24, Pinnacle included. Its `CLA-591_scripts/glx.jsonl` gives the implied team total (ITT) move from open to close per team-game.

I joined it to the CLA-314 walk-forward receiving legs on `g|tm`. The overlap is the 2023 season: **7,928 legs, 18 weeks**. SEs are clustered by week. `mv` = close ITT − open ITT for the receiver's team.

| Leg class | ITT move | n (weeks) | Rated | Hit | Hit − rated | SE |
|---|---|---|---:|---:|---:|---:|
| F90 YES floor, receptions | down ≥ 1.5 | 12 (9) | 0.912 | **0.750** | −0.162 | 0.098 |
| F90 YES floor, receptions | flat | 391 (18) | 0.915 | 0.918 | +0.004 | 0.012 |
| F90 YES floor, receptions | up ≥ 1.5 | 42 (15) | 0.913 | 0.881 | −0.032 | 0.034 |
| F90 YES floor, yards | down ≥ 1.5 | 15 (9) | 0.925 | 0.867 | −0.058 | 0.063 |
| F90 YES floor, yards | flat | 383 (18) | 0.928 | 0.953 | +0.026 | 0.010 |
| F90 YES floor, yards | up ≥ 1.5 | 35 (15) | 0.924 | 0.857 | −0.067 | 0.063 |
| B5 breakout YES, receptions (8+) | down ≥ 1.5 | 23 (11) | 0.173 | **0.043** | −0.130 | 0.049 |
| B5 breakout YES, yards (100+) | down ≥ 1.5 | 27 (12) | 0.169 | **0.074** | −0.095 | 0.052 |
| B5 breakout YES, receptions / yards | flat | 570 / 597 | 0.183 / 0.178 | 0.188 / 0.204 | +0.005 / +0.027 | 0.017 / 0.018 |
| C90 NO ceiling, receptions | down / flat / up | 103 / 1,594 / 126 | 0.944 / 0.939 / 0.941 | 0.952 / 0.934 / 0.960 | +0.008 / −0.005 / +0.019 | 0.020 / 0.005 / 0.023 |
| C90 NO ceiling, yards | down / flat / up | 102 / 1,594 / 126 | 0.944 / 0.943 / 0.942 | 0.961 / 0.931 / 0.921 | +0.017 / −0.012 / −0.021 | 0.018 / 0.006 / 0.024 |

By the post-game starter label `ok` (0 = the expected starter was not the main passer; this includes in-game injuries, so it is descriptive):

- F90 floors hit 88.2% at ok = 0 vs 92.2% rated (85 legs), and 93.1% vs 92.1% at ok = 1.
- B5 breakouts hit 9.9% at ok = 0 vs 16.9% rated (131 legs).

**Reading**

- A sharp ITT drop of 1.5+ points goes with YES receiving floors and breakouts hitting under their rating:
  - breakouts t ≈ −2.7 (receptions) and −1.8 (yards);
  - floors t ≈ −1.6 and −0.9.
- NO ceilings are unaffected, so the drop works as a YES-side gate, not a NO-side signal.
- Up-moves do not help YES legs either. That is consistent with "for-steam never boosts" (ST2).
- CLA-591 found that a drop of 2.5+ was a starter change 22 of 32 times, so much of this is the QB-identity channel (N2), not a separate effect.
- The ratings here are box-model ratings that ignore the line. Against a Kalshi mid that already moved, the effect would be smaller, and no NFL Kalshi receiving prices from 2023 exist to check.
- One season, 12–27 legs per down-move cell: shadow only.

---

## 5. Integration spec

### 5.1 Timeline for one NFL Sunday (PT; Sunday early window kickoff 10:00 AM)

| Clock | Event | Action for receiving legs |
|---|---|---|
| T−96 h to T−24 h | Odds API open; Wednesday–Friday practice reports | Pregame rating from the box model; catch-proxy flags computed once (tie-break only); volume gate (CLA-314). Do not place YES floors yet (§5.3 S2). |
| Friday afternoon | Final NFL injury report (Out / Doubtful / Questionable) | Re-run the volume gate on the depth chart. A WR1 or TE1 ruled Out: re-quote teammates; do not shift them (CLA-114). |
| T−3 h to T−90 min | 5M feed, 5-minute polls on receiving markets | Steam monitor (§5.4); staleness stamps. |
| **T−90 min** | **NFL inactive lists** (standard league timing; not verified from repo data) | Hard checkpoint: every receiving leg on a ticket placed before this must pass S1–S4 again, and NFL Dabble legs are finalized after it. QB inactive or a change from the expected starter means a re-rate (see §5.5). |
| T−90 min to T−5 min | Preferred placement window | Place pregame tickets. The real record shows 0–6 h placements no worse than 24 h+ (§4.5). |
| Kickoff onward | Live state from `research/live_game/capture` (45 s cadence) plus ESPN play-by-play | G-LIVE-REC-1: no in-play YES receiving legs. NO ceilings only at state model ≥ 0.95 *and* ask ≥ 0.95 *and* the state is fresh (§5.6). |
| T + final | Settlement | Post-mortem fields (§7): CLV vs the T−5 min book close, H1 state, cause tag. |

### 5.2 Gating vs boosting

| Input | Gates (can block) | Boosts (can raise rank) | Changes probability |
|---|---|---|---|
| Catchable target rate / catch proxies | No | Tie-break within an equal-rating class only (CLA-219/314 ordering, unflagged first, NO 0.90–0.95) | **Never** |
| Target volume, pregame (CLA-314 gate) | Yes: deepest-rung YES floor requires 8+ targets per game over the last 4 for *PROT; 10+ for the 0.95+ class | Yes | No (class gate) |
| Sharp-book prop steam | Yes (re-quote / drop) | No | No: re-quote at the new Kalshi mid |
| Game-line steam (ITT open → now) | Yes, shadow (ST3): a drop of 1.5+ blocks YES floors and breakouts until QB confirmed and re-quoted | No | No |
| Injury news (teammate Out, QB change) | Yes (re-quote; QB change is a block until re-rated) | No | Re-rate only via a fresh model run |
| Live in-game state | Yes (G-LIVE-REC-1) | No | The live NO probability comes from the state model, then min(model, mid) |

The final probability is always **min(model, Kalshi mid)** (CLA-184, CLA-274). Ranking is by the mid (CLA-204).

### 5.3 Staleness checks (every receiving leg, at build and again at placement)

- **S1 quote age.** The Kalshi quote must be under 60 s old at placement, and the bid-ask width under 5¢ (CLA-125 quote-width trap). Otherwise re-fetch, and drop the leg if still wide.
- **S2 news horizon.** A YES floor whose rating snapshot predates the most recent of {Friday final report, T−90 min inactives, any status change for the player or his QB} is **stale**: re-rate before use. NO ceilings follow the same rule, but only for a QB or own-player status change.
- **S3 book age.** The 5M-feed book snapshot used for the steam check (§5.4) must have `market_last_update` under 10 minutes old and come from at least 2 books. Otherwise `steam_state = UNKNOWN`, and the leg may still be placed on price alone. The archive shows that missing steam data is the norm, not an exception.
- **S4 model age.** The production model snapshot must be under 30 minutes old in the last 2 hours before kickoff. CLA-114 found tracker models a median 5.5 h old at 2–6 h before tip.
- **S5 live state freshness (in play only).** `live_state_v1.last_play_age_s` must be under 90 s, `score_mismatch_sb_vs_pbp` false, and the score consistent with the previous poll (CLA-124 stale-score trap). The player's H1 counts must come from ESPN play-by-play, re-derived from text with the §3 classifier.

### 5.4 Sharp-book steam rules (5M feed)

**Books and markets.** `player_receptions`, `player_reception_yds` and their `_alternate` keys. Use a sharp reference of `pinnacle` (eu) where offered plus the retail median of `draftkings, fanduel, betmgm, williamhill_us`. Cost is markets × regions per event call; 4 markets in 2 regions is about 8 credits per event poll.

**Poll budget.** On a 13-game Sunday:

- 5-minute polls from T−3 h to kickoff ≈ 36 polls × 13 × 8 ≈ 3,700 credits;
- 1-minute in-game polls for 3.5 h, NO ceilings only, ≈ 210 × 13 × 8 ≈ 21,800 credits;
- an 18-Sunday season is about 460,000 credits, well inside 5M.

**Features**

- `book_fair(t)` = devigged over-probability at the leg's rung. Use two-sided power devig where both sides are posted (CLA-188). For a one-sided alternate, use a 7% margin (CLA-284 warns it is over-confident on floors).
- `steam_pp` = `book_fair(t_place)` − `book_fair(t_ref)`, signed toward the leg (positive = for the leg). `t_ref` is the first capture at T−3 h, or the open if no capture exists.
- `kalshi_lag_pp` = `book_fair(t_place)` − Kalshi mid at `t_place`.

**Rules (shadow for NFL until promoted)**

- **ST1 against-steam block.** `steam_pp ≤ −2.0` pp against a YES floor or NO ceiling → re-quote. If the Kalshi mid has not moved by at least half the book move, drop the leg (the price is stale). In the other sports the stale leg lost about the size of the move (CLA-113).
- **ST2 no for-steam boost.** `steam_pp ≥ +2.0` pp never raises the probability or the rank. CLA-284 found the book close worse than the Kalshi mid on Brier. Its one live cell (NBA floors with the book 3+ above the ask) was look-ahead.
- **ST3 game-line steam (ITT alarm).** If the receiver's implied team total has dropped **1.5 points or more** since the Tuesday open (sharp consensus with Pinnacle where available):
  - set `gl_steam = DOWN`;
  - **block YES floors and B4/B5 breakouts on that team until the QB identity is confirmed** (N2) and the leg is re-quoted;
  - leave NO ceilings unaffected.
  - A drop of 2.5+ is treated as a presumed starter change (CLA-591: 22 of 32).
  - Evidence: §4.7, 2023 only (breakouts t −2.7 / −1.8, floors t −1.6 / −0.9). Shadow until 2024 is checked out of sample and a forward t ≥ 3.0.
  - CLA-113 found game-line moves do not predict NBA prop legs (+0.1 pp, SE 0.9), so this rule is NFL-specific, through the QB channel.

### 5.5 Injury and QB news rules

- **N1 own player.** Status change to Questionable or worse after the rating → drop. Protected covers only a player who plays in H1 and not after; it does not cover low targets.
- **N2 QB change.** Expected starter inactive, or named the backup after the rating → **block all receiving YES floors on that team until re-rated**. NO ceilings on that team are kept and re-quoted. CLA-129 found 90%+ floors 4–6 points lower when the expected starter was not the main passer, and CLA-408 found QB change in 28.9% of YES collapses.
- **N3 teammate Out (WR1, TE1 or 20%+ target share).** Re-quote remaining teammates at the new Kalshi mid and do not shift. CLA-114 found Kalshi moves 10–20 minutes after the stamp in the NBA, and the pre-news and post-news mids had equal Brier. Wait 20 minutes after the stamp, or until the mid has moved, before placing.
- **N4 late news latency.** If the news stamp is under 20 minutes old and the Kalshi mid has not moved, `news_state = PENDING`: hold the leg, do not buy into it.

### 5.6 Live in-game gate G-LIVE-REC-1

```
for leg in candidate_live_receiving_legs:
    state = live_state(leg.game)                 # S5 freshness checks
    if not state.fresh: BLOCK("stale_state")
    if leg.side == "yes": BLOCK("live_yes_receiving")   # §4.3, §4.5
    h1 = pbp_counts(leg.player, through=state.clock)    # c, y, t so far
    if h1.stat >= leg.rung: BLOCK("already_lost")
    p_state = halftime_model(leg, h1, state)     # b1 coefficients, §4.2
    if state.period <= 2: BLOCK("pre_halftime")  # model fitted at H1 only
    if p_state < 0.95: BLOCK("state_below_0.95")
    if leg.ask < 0.95: BLOCK("ask_below_0.95")
    if p_state - leg.mid > 0.05: FLAG("model_over_mid")  # CLA-075 trap
    p_use = min(p_state, leg.mid)
    ALLOW(p_use)
```

- The model is fitted at halftime only. For other clock states it needs a per-quarter refit (§8 step 3).
- Until then, any in-play receiving NO leg outside the halftime window is UNMODELED (`research/live_game/LIVE_LEG_STATUS.md`).

### 5.7 Impact by leg family

| Family | Effect of this brief |
|---|---|
| **Protected star floors (*PROT YES)** | No live use. Pregame: the volume gate plus *PROT at or above the 0.96 ask (CLA-296) and ≥ 0.90 receiving (CLA-408 proposal); the catch proxy only orders ties. In play, a Protected floor still open at H1 is a ~76% leg; Protected only pays if the player sits after playing H1. |
| **Right-tail breakouts (B4/B5 YES)** | The catch-heat "hot" note is null or contrarian (CLA-129). Live: no tail-YES adds (open YES legs are worse than their pregame price). |
| **Independent extreme tail-total/spread boosters** | Untouched. Catch proxies do not move NFL tail totals (CLA-129). Game-line steam is logged only (ST3). |
| **Dabble 16-leg** | Exactly 16 legs, finalized by Blaine after the T−90 min inactive list. Catch proxy is a tie-break; volume gate first. No live legs (Dabble slips are pregame). |
| **Combo multiplier efficiency** | Dropping in-play YES receiving legs drops legs that bought 1/0.867 ≈ 1.15× of multiplier each at a 0.641 hit, or 0.74 of their price. Pregame YES legs return 0.93 of price and pregame NO legs 1.05. Removal is net positive per leg under any stake. |
| **Pre-bet audit** | New fields: `stale_flags`, `steam_state`, `news_state`, `live_state_ok`, `g_live_rec_1` (§7). The audit blocks on any of `live_yes_receiving`, `qb_change_unrated` or `news_pending`. |
| **Post-mortem** | Tag every receiving miss with `{volume_collapse, catch_shortfall, qb_change, in_play_yes, stale_news, steam_against, other}`, plus CLV against the T−5 min book close. |

---

## 6. Prototype

`CLA-593_scripts/live_catch_gate.py` is a standard-library Python prototype and has **not been executed**. It contains:

- the play-text classifier (CLA-219 port with period and yards);
- H1 state extraction;
- the `b1` halftime model with the Split-B coefficients and the yards residual quantiles;
- the S1–S5 staleness checks, ST1–ST3 steam rules, N1–N4 news rules and G-LIVE-REC-1;
- a shadow-row writer;
- an optional pandas loader for the NFL event-odds parquet (open/close/close_alts → devigged book fair at each rung).

`test_live_catch_gate.py` holds fixtures whose expected values come from the jq run. **Run the tests first.**

Coefficients shipped (fit weeks 7–12 of 2026, Split B):

```
REC_B1  = [0.0182, 0.7775, -0.0604, 0.1222]   # const, mu_rec/2, c1, t1
YDS_B1  = [0.9537, 0.8213, -0.0357, 1.0414]   # const, mu_yds/2, y1, t1
YDS_RATIO_Q = {0.02:0.142, 0.05:0.174, 0.10:0.192, 0.20:0.254, 0.30:0.347, 0.40:0.540,
               0.50:0.745, 0.60:0.922, 0.70:1.253, 0.80:1.694, 0.90:2.296, 0.95:2.921, 0.98:3.409}
# yards tail: P(y2 >= need) = 1 - F((need+5)/(fit+5)), F interpolated from the quantiles above
```

---

## 7. Shadow-output schema `cla593.nfl03.live.v1` (one JSON line per candidate leg per decision time)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla593.nfl03.live.v1` |
| `ts_utc` | str | Decision time |
| `phase` | str | `PRE` / `LIVE` |
| `ticker`, `side`, `series` | str | Kalshi leg; `series` ends in `PROT` for Protected |
| `event_id`, `player`, `team`, `market`, `rung` | | Join keys; market ∈ {rec, recy} |
| `kickoff_utc`, `lead_min` | str, num | Minutes to kickoff (negative in play) |
| `p_model`, `mid`, `ask`, `width` | num | Pregame or live model, Kalshi quote |
| `p_use` | num | min(model, mid) |
| `vol4`, `vol_gate` | num, bool | CLA-314 volume gate |
| `catch_flags` | obj | `{cold, low_cr, hot}`: ordering only |
| `stale_flags` | list | Subset of S1–S5 that failed |
| `book_fair`, `book_ref`, `steam_pp`, `kalshi_lag_pp`, `book_n`, `book_age_s` | num | §5.4 |
| `steam_state` | str | `OK` / `AGAINST` / `FOR` / `UNKNOWN` |
| `itt_move`, `gl_steam` | num, str | Implied team total now − Tuesday open; `DOWN` if ≤ −1.5, else `OK` / `UNKNOWN` (ST3) |
| `news_state` | str | `OK` / `PENDING` / `QB_CHANGE` / `OWN_STATUS` / `TEAMMATE_OUT` |
| `live` | obj | `{period, clock, c_so_far, y_so_far, t_so_far, team_unc_share_h1, need, p_state, fresh}` |
| `decision` | str | `ALLOW` / `BLOCK` / `HOLD` / `REQUOTE` |
| `reasons` | list | Rule ids |
| `result` | null | Filled only after settlement by the grader; Dec 27+ rows stay sealed |

---

## 8. Promotion criteria and plan

1. **Shadow for 4 NFL Sundays** (from the first slate after Blaine's yes). Write rows at T−3 h, T−90 min, T−5 min and every halftime. No live effect. $0 at risk.
2. **G-LIVE-REC-1 promotion test:** blocked in-play YES receiving legs must hit below their ask with a forward clustered t ≤ −3.0 on 30+ games and 150+ first-observation legs (LIVE_LEG_STATUS rule). Alternatively Blaine may adopt the block as a variance rule with no test, since it only removes legs.
3. **Live NO allowance test:** paper single contracts at $1 per leg on legs passing §5.6. Promote only if hit − ask has forward t ≥ 3.0 over 150+ legs and 30+ games, *and* Brier(p_use) ≤ Brier(mid). Also refit the state model per quarter (Q1 end, H1, Q3 end, 5:00 Q4) before extending beyond halftime.
4. **Steam rules ST1/N4:** need 4+ Sundays of 5M captures with `book_last_update` stamps. ST1 promotes if legs with `steam_pp ≤ −2` hit at least 3 points under their pre-move mid with forward t ≥ 3.0, and re-quoted legs are calibrated.
5. **Catch proxy:** stays a tie-break. Re-open only with FTN `is_catchable_ball` read in-repo, a fresh hypothesis id and one untouched holdout season.
6. **Multiple-testing ledger:** this brief ran:
   - 10 persistence correlations;
   - 24 halftime cells (3 models × 2 markets × 2 sides × 2 splits);
   - 10 calibration bands, 6 need cells and 3 target bands;
   - 11 real-leg cells;
   - 24 ITT-move cells and 8 starter-label cells;
   - **96 in all.**

   Only two effects reach about 3 SE:
   - the NO-ceiling state-information effect (receptions, both splits), which is not an edge against a live ask but information the ask also gets;
   - the 2023 breakout-receptions ITT-down cell (t −2.7), which is short of 3 and expected by chance about once in 96 tests at that level.
7. **ST3 check:** before shadowing ST3, rebuild the §4.7 join for 2021–2022 and 2024 (CLA-591 covers 2020–24, but the walk-forward legs start in 2023), and register the 1.5-point cut before looking.

---

## 9. Maya red-team

- **No live NFL prop quotes.** The halftime result compares the state model to the *stale pregame rating*, not to the in-game Kalshi ask. The ask re-prices too (CLA-075: in-game asks are calibrated at 90–99¢). So "state beats pre" says only that stale prices are wrong. It is not an edge. The real-ticket gap (−22.6 pts, t −1.7, 16 player-games) is the only price-relative evidence, and it is below the t ≥ 3 bar.
- **Small, lumpy sample.** 81 games and 561 receiver-games; test weeks 14–16 hold only 44 receiver-games. Split B overlaps Split A's test set, so the two are not independent confirmations.
- **Text-stat errors.** 37 of 561 yardage totals differ from the box, from laterals, penalties after the catch and fumbles. The classifier's CLEAN class mixes throwaways near a receiver with true off-target throws.
- **Selection in the pregame leg set.** It takes one YES and one NO per receiver-market from model ratings, not the legs the placer would choose. The real-leg table covers that, but only 16–42 player-games per cell.
- **Poisson under-dispersion** (variance/mean 1.23) inflates the extremes of the receptions tail. The NO ≥ 0.95 band's 1.9-point over-confidence (98.4% vs 96.5%) is consistent with it. Refit with a negative binomial before any NO allowance.
- **Yards tail too wide** for small `need` (rated 0.54–0.72 vs hit 0.75–0.90). If anything that biases the live NO yards model toward safety, but it is a reason not to use it as a YES buyer.
- **QB change untested in play** (3 team-games). N2 rests on CLA-129/408 pregame evidence.
- **Timing labels** come from order-id timestamps (CLA-407; within 58 s on 56 tickets). 105 legs with UNK timing hit 66.7%, so some in-play legs may sit there.

---

## 10. EE² expansion (short)

- **Horizontal (other core sports; the analogue of "catchability" = accuracy of the passer or creator, and of "volume" = opportunities).**
  - NBA: potential assists vs assists. Accuracy traits do not persist (CLA-500).
  - NHL: shot-attempt share vs on-goal rate.
  - NCAAF: same receiving logic; ESPN play-by-play would support the same H1 extract.
  - MLB: called-strike rate vs pitch count.
  - Rule carried across: volume carries within a game, accuracy does not; in-play YES floors that are still open sell at pregame-anchored prices and hit far under them.
- **Vertical.** Data (ESPN play-by-play text, 45 s tape) → state model → min(model, mid) → pre-bet audit fields → post-mortem cause tags (§5.7).
- **Mirror.** A high H1 uncatchable share goes with *more* H2 volume (positive coefficient), which is a trailing-script channel. Its inverse, a leading team running out the clock, is the volume-collapse risk for floors. Both are game-script, not catch skill.
- **Second-order.** Kalshi's in-game prop quotes probably re-price from team score and clock faster than from player targets. If so, a low-H1-target receiver's open NO ceiling may be under-priced live. That is testable only once in-game prop quotes are captured (§8 step 3).
- **Self-compounding.** The shadow writer runs on the existing 45 s tape plus ESPN play-by-play, with no Grok calls. A weekly refit of `REC_B1` and `YDS_B1` from the latest graded weeks goes to the multiple-testing ledger.

---

## 11. Sora open-exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there by me)

- Hypothesis H-593-1: in-play Kalshi receiving NO ceilings for receivers with t1 ≤ 1 at halftime are priced off team state, not player volume. Needs in-game prop quote capture; send to Maya.
- Dead end: within-game catchability persistence (r 0.02). Closed.
- Note: the NFL Odds API close sits 1–6 minutes before kickoff, so it can serve as a clean CLV reference for NFL post-mortems (unlike the NBA close).

---

## 12. Reproduction

Folder: `research/claude_architect/reports/CLA-593_scripts/`. `README.md` lists every jq program in order.

| File | Rows | Content |
|---|---:|---|
| `plays_pre27.jsonl` | 5,077 | Classified pass plays with period, clock, wall clock, score and yards; 81 games before Dec 27 PT (the same play count as CLA-219's `tx_plays_v2.jsonl`) |
| `rg_half.jsonl` | 1,282 | Receiver-game H1/H2 counts, team H1 context and CLA-129 pregame rows (561 WR/TE joined) |
| `ht_legs.jsonl` | 1,088 | Walk-forward halftime legs (both splits) with `b0`/`b1`/`c` live probabilities |
| (aggregate) | — | Not saved as a file; printed by README program R5 and reproduced in §4.3 |
| `live_catch_gate.py`, `test_live_catch_gate.py` | — | Prototype and tests, unexecuted |

# CLA-156: Walk-forward validation of referee whistle rate (NHL referees, penalties per 60)

Worker 7, Claude Architect. Written 2026-12-27 (PT). Research only: no bets, no RFQs, no production edits, no database opened, nothing committed. Stakes proposed by this report: $0.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Every Kalshi parlay discussed keeps Protected Picks on and *PROT on every YES player prop; Dabble slips are exactly 16 legs; a ceiling rung at its exposure cap is replaced by a different player, never a tighter rung. Nothing below changes those rules.

---

## 1. Verdict

**Reject referee whistle rate as a probability adjustment, veto or booster filter for NHL legs. Keep the referee names and index in the log; build nothing new on it.**

The topic is catalog item NHL-08 ("prior penalties per 60 for assigned referees", proposed for Blow-Up Veto and Dabble prop edge). CLA-148 tested the crew index across sports yesterday and rejected it. This report tests the NHL item where CLA-148 did not reach: skater legs priced by the production model, a held-out replication, an upper bound from realised power-play time, and walk-forward calibration of tail totals.

The tendency is real and known hours before puck drop. It is also small. One standard deviation of crew moves each team's power-play time by about 18 seconds and the game's power-play goals by 0.07. Read through to a leg, that is 0.1 to 0.5 points of hit rate per standard deviation, against standard errors of 0.3 to 1.5 on everything available.

| Leg family | Evidence | Verdict |
|---|---|---|
| Protected floors (YES, 90%+) | The production model puts no NHL points floor at 90%. Shots-on-goal floors: 846 legs, slope +0.2 points of hit rate per crew standard deviation (standard error 1.0); walk-forward Brier on first-unit floors 0.06884 without the crew term, 0.06897 with it | **Reject** |
| NO ceilings (90%+) | 9,999 points ceilings and 9,999 shots ceilings in 281 games: slopes +0.2 (0.3) and +0.1 (0.2). Skaters with a power-play role: −0.2 (0.4) and −0.1 (0.3) | **Reject** |
| All 90%+ skater legs, calibration | 17,789 out-of-sample legs: Brier 0.05384 on the production claim, 0.05392 with a crew term per leg type (all eight types worse). One pooled signed term: 0.06018 both ways | **Reject** |
| Right-tail breakouts | First-unit 2+ point games looked crew-sensitive in one cut (+2.2 per standard deviation, 1.0). On all 481 rated games the slope is +0.4 (0.9), and the held-out early block reverses (−1.2, 2.0) | **Reject** |
| Tail totals (NO Over 8.5 / 9.5 / 10.5, YES Over 3.5 / 4.5) | 3,042 test games over three seasons: the fitted crew coefficient has the expected sign in all 15 fits and never changes Brier by more than 0.0005 | **Reject; the live booster veto should become a log** |
| Margin tails (NO win by 3+ / 4+ / 5+) | Same games: no stable sign, Brier flat | **Reject** |
| Real Kalshi NHL points legs | 1,074 NO legs in 54 games: slope of hit − ask −1.7 (1.5). The high-whistle cell is five games | **Not supported** |
| Dabble 16-leg | 347 graded NHL legs in 144 games: signed slope +2.4 (2.9) | **Reject** |
| Combo multiplier | Several points-ceiling busts in one game are no more common under high-whistle crews at a level this sample can show (5 of 37 games against 21 of 244) | **No stacking rule** |
| Pre-bet and post-mortem audit | Crew known before the start in 76 of 76 December games; costs nothing to print | **Keep as a logged field** |

Two actions for the Bet Placer owner, both outside this brief's authority:

1. `research/live_snipe/tail_total_boosters.py` (`check_nhl_referees`, line 899 of the 1,281-line file, unchanged since CLA-148 read it) vetoes NHL tail totals on a high-penalty crew and fails closed when crew data is missing. On a per-60 index built here, high-whistle crews hit NO Over 9.5 at 92.2% (569 of 617 games) against 92.9% (2,254 of 2,425) for the rest: 0.7 points, standard error 1.2. This agrees with CLA-148 §6.2. Recommend log-only and fail-open.
2. Do not add a referee term to NHL skater ceilings or to the Dabble NHL selector.

---

## 2. What is new here

CLA-148 covered: persistence of the crew index in four sports, NHL tail totals by crew bucket, the deployed NHL veto, and 1,042 real Kalshi NHL points legs against the production index. Its results for the other five sports stand and are summarised in section 14.

This report adds, for the NHL:

- The index in the catalog's units (power-play chances per 60 minutes) with the shrinkage chosen walk-forward from a grid.
- A check on actual penalty counts and power-play seconds from 2026-27 play-by-play, including December games scored with ratings frozen on Nov 28.
- The path from whistles to skater outcomes, by power-play role, and an upper bound: how far legs move when the game's power-play time is known exactly.
- 26,761 legs at 90%+ under the production v3 points and shots models, by crew bucket and role, with walk-forward Brier and reliability.
- A held-out replication for the one cell that looked interesting.
- Walk-forward Brier on tail totals and margin tails.
- Dabble NHL legs and a same-game clustering check.

All numbers come from single-line `jq` programs on files in the repo. Python and DuckDB are refused in this runner, so the Python in section 13 is an unexecuted prototype. Extracts and programs: `research/claude_architect/reports/CLA-156_scripts/`.

---

## 3. Data and coverage

| Source | Content | Games |
|---|---|---|
| `research/context/ref_history/nhl_games_refs_asof.csv` (via `CLA-148_scripts/nhl_g.jsonl`) | Referees, power-play chances, scores, 2023-24 to 2025-26 | 3,935 |
| Same file, 2026-27 rows | Referees for games 1 to 419 (to Nov 28) | 419 |
| `research/context/2026-12-DD.json` (via `CLA-148_scripts/ctx_off.jsonl`) | Pregame referee assignments, Dec 8–22 | 76 matched to a final |
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp` (via `CLA-120_scripts/gf26.jsonl`) | Penalties and power-play seconds per game, 2026-27 to Dec 22 | 600 |
| `CLA-068_scripts/joined.jsonl`, `feat.jsonl` | Production v3 shots and points pmfs with outcomes; skater power-play history | 361 games with a pmf, 600 with outcomes |
| `CLA-120_scripts/kl.jsonl` | Graded real Kalshi NHL points legs with last pregame ask | 2,066 joined legs, Dec 3–21 |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble NHL legs, Oct 28 – Dec 17 | 446 legs |

Referee coverage of 2026-27: 419 games with an as-of index (409 rated), 76 December games scored from the pregame snapshot with ratings frozen after Nov 28 (72 rated), 105 games with no crew on disk (Nov 28 – Dec 21). That gives **481 rated games**; the production pmfs cover 281 of them (39 dates, Oct 21 – Dec 18).

Gaps that limit the conclusions:

- **One season of skater data.** Player-level results exist only for 2026-27. The three earlier seasons support game-level tests only.
- **No Kalshi shots-on-goal market on disk** (CLA-149). Every shots result is relative to the production model, not to a price.
- **Real Kalshi NHL legs overlap rated crews on eight dates** (Dec 8–18), 54 games.
- **Referees only.** Linespersons are not rated.

**Pregame availability.** All 76 December snapshot games had referees fetched before the scheduled start: shortest lead 54 minutes, median 5.5 hours. The feature is knowable when legs are chosen.

---

## 4. Feature definition

For game *g* on date *d*, using only games dated strictly before *d*:

```
y_g       = power-play chances (both teams) * 60 / minutes
            minutes = 60; 63 if the game went past regulation  [assumption]
league_d  = (season-to-date sum of y + 30 * last season's mean) / (games + 30)
team_T    = sum over T's earlier games this season of (y - league) / (n_T + 8)
resid_g   = y_g - league_d - team_home - team_away          # known only after g
rating_i  = sum over referee i's earlier games of resid / (n_i + K)
            at each season change n_i and the sum are multiplied by the carry
ref_idx_g = rating_ref1 + rating_ref2
ref_z_g   = ref_idx_g / 0.2102        # index standard deviation in 2025-26
rated     = min(n_ref1, n_ref2) >= 10
flag_high_whistle = rated and ref_z >= 1      flag_low_whistle = rated and ref_z <= -1
```

Names are lower-cased with non-letters removed. Games on the same date never inform each other.

**Shrinkage, chosen walk-forward.** Eight settings were scored on rated games. "Skill" is 1 − MSE(resid − index) / MSE(resid); slope 1.0 means the shrinkage is right.

| K | Carry | Correlation 2023-24 / 2024-25 / 2025-26 | Slope | Skill |
|---|---|---|---|---|
| 25 | 0.6 | 0.094 / 0.093 / 0.100 | 0.52 / 0.59 / 0.65 | 0.0092 / 0.0061 / 0.0033 |
| 50 | 0.6 | 0.093 / 0.093 / 0.100 | 0.71 / 0.76 / 0.80 | 0.0137 / 0.0095 / 0.0066 |
| **100** | **0.6** | 0.091 / 0.093 / 0.099 | 1.07 / 1.08 / 1.07 | 0.0130 / 0.0104 / 0.0080 |
| 200 | 0.6 | 0.089 / 0.094 / 0.098 | 1.77 / 1.70 / 1.58 | 0.0095 / 0.0087 / 0.0073 |
| 100 | 1.0 | 0.091 / 0.091 / 0.104 | 1.07 / 0.88 / 0.94 | 0.0130 / 0.0100 / 0.0047 |

Games per season: 1,092, 1,271, 1,290. Choosing each season's setting from earlier seasons only gives K = 50 for 2024-25 (by a margin of 0.0007) and K = 100 with carry 0.6 for 2025-26 and 2026-27. The correlation is 0.09 to 0.10 under every setting, so nothing downstream depends on the choice. K = 100, carry 0.6 is used throughout; it is the setting CLA-148 fixed by judgment.

**The referee pool on Nov 28, 2026.** 46 referees, 41 with 30 or more effective games. Shrunk ratings have a standard deviation of 0.14 chances per 60 per referee (raw 0.29). Highest: Cody Beach +0.38, Jake Brenk +0.27, Michael Markovic +0.22. Lowest: Wes McCauley −0.30, Carter Sandlak −0.24, Thomas John Luxmore −0.23. The league runs about 6.0 chances per 60 this season, so the most extreme pair is worth roughly ±10%.

Cut points used below: terciles of the 2025-26 index (−0.042 and +0.128) and z at ±1. High-whistle games (z ≥ 1) were 617 of 3,042 rated games in 2024-25 to 2026-27 (20%).

---

## 5. Stage one: does the index predict whistles?

**Three seasons** (rated games, 2023-24 to 2025-26; change per one standard deviation of crew, ordinary standard errors):

| Outcome (both teams, per game) | Mean | Per z (SE) | Correlation | z ≥ 1 (746 games) | z ≤ −1 (240 games) |
|---|---|---|---|---|---|
| Power-play chances | 5.66 | +0.20 (0.04) | 0.082 | 5.98 | 5.51 |
| Power-play goals | 1.20 | +0.070 (0.020) | 0.059 | 1.29 | 1.15 |
| Total goals | 6.17 | +0.063 (0.041) | 0.025 | 6.28 | 6.18 |

Power-play goals per z by season: +0.079 (0.038), +0.038 (0.034), +0.093 (0.031). Total goals: +0.063 (0.078), +0.034 (0.074), +0.093 (0.064).

**2026-27, against play-by-play** (481 rated games):

| Outcome | Correlation with index | Per z |
|---|---|---|
| Residual power-play chances per 60 (409 rated games to Nov 28) | 0.197 | slope 2.4 against a target of 1.0 |
| Penalties of 2+ minutes, both teams (mean 7.7) | 0.107 | +0.44 |
| Power-play seconds, both teams (mean 627) | 0.169 | +44 s |
| Total goals (mean 6.35) | 0.007 | +0.02 |
| December games only, frozen ratings (72 games): penalties / power-play seconds | 0.281 / 0.227 | — |

On the skater rows, a team's own power-play time rises 0.30 minutes (18 seconds) per z, standard error 0.12.

The frozen ratings still work in December, so an index refreshed weekly is good enough. The index here correlates 0.92 with the production `pp_opp_z` in the snapshots and 0.93 with the history file's own index.

Reading: the index explains under 3% of the variance in power-play time (0.169²). A one-standard-deviation crew adds about a fifth of a power-play chance, 0.07 power-play goals and 0.06 total goals per game.

---

## 6. Stage two: what power-play time does to skater legs

**Roles** (proxies set before the game, not confirmed unit membership): *first unit* = 150+ power-play seconds per game last season (20+ games), or with no prior season 0.8+ power-play shot attempts per game so far; *second unit* = 45 to 150 seconds, or 0.25 to 0.8 attempts; *no role* otherwise. Rows with a production pmf: 2,775 first unit, 4,330 second unit, 5,756 no role.

**Outcome minus production mean, per realised minute of power-play time** (361 games, game-clustered):

| Role | Points per own power-play minute | Shots per own power-play minute | Points per opposing power-play minute | Shots per opposing power-play minute |
|---|---|---|---|---|
| First unit | +0.020 (0.009) | +0.057 (0.013) | +0.028 (0.009) | +0.021 (0.013) |
| Second unit | −0.002 (0.006) | +0.019 (0.008) | +0.008 (0.006) | −0.014 (0.009) |
| No role | +0.001 (0.004) | −0.011 (0.005) | −0.004 (0.003) | −0.021 (0.005) |

The first-unit gain from the opponent's power-play time has no mechanism I can defend; penalty-heavy games may simply be higher-event games. It is not used.

**The upper bound.** Suppose the game's power-play time were known exactly before the start. Tightest 90% legs under the production pmf (definitions in section 7), hit rate minus claimed probability per realised own-team power-play minute:

| Leg | Role | Legs | Per power-play minute (SE) | Hit with 7+ minutes | Hit with under 3 minutes | Claim |
|---|---|---|---|---|---|---|
| Points ceiling (NO) | First unit | 2,775 | −0.34 (0.17) | 94.4% (549) | 96.3% (707) | 95.0% |
| Points ceiling (NO) | Second unit | 4,330 | −0.03 (0.17) | 94.7% (860) | 94.2% (1,115) | 95.2% |
| Points ceiling (NO) | No role | 5,756 | +0.11 (0.10) | 97.0% (1,118) | 96.2% (1,495) | 96.9% |
| Shots ceiling (NO) | First unit | 2,775 | −0.51 (0.19) | 93.4% (549) | 96.0% (707) | 93.4% |
| Shots ceiling (NO) | Second unit | 4,330 | −0.30 (0.16) | 91.2% (860) | 93.2% (1,115) | 93.8% |
| Shots ceiling (NO) | No role | 5,756 | +0.13 (0.12) | 93.8% (1,118) | 93.2% (1,495) | 94.2% |
| Shots floor (YES) | First unit | 859 | +0.13 (0.35) | 94.2% (171) | 92.6% (215) | 93.0% |

With perfect foresight of power-play time, first-unit ceilings move about two to two and a half points between the extremes. The referee index moves power-play time by 0.30 minutes per z. Multiplying through:

| Leg | Implied effect of the crew, points of hit rate per z |
|---|---|
| First-unit points ceiling | −0.10 |
| First-unit shots ceiling | −0.15 |
| Second-unit shots ceiling | −0.09 |
| First-unit shots floor | +0.04 |

Realised power-play seconds understate chances in games with a power-play goal (the power play ends), which pulls the points rows toward zero. The three-season power-play goal slope does not have that problem and gives the same size (section 11).

---

## 7. 90%+ legs under the production model

**Legs.** For each skater-game with a production pmf: the tightest shots floor (highest rung k with P(shots ≥ k) ≥ 0.90), the tightest shots ceiling and the tightest points ceiling (lowest rung k with P(stat < k) ≥ 0.90). The production model never puts P(1+ points) at 0.90, so there is no points floor, and no skater without a power-play role has a 90% shots floor. Total: 26,761 legs; 20,844 in the 281 rated games.

### 7.1 Bucket tables

"Diff" is hit rate minus claimed probability, in points, with game-clustered standard errors. "Slope" is the change in diff per z. Terciles use the 2025-26 cuts.

| Leg | Role | Legs | Hit | Claim | Slope (SE) | Low third: diff | Middle: diff | High third: diff | z ≥ 1: legs, hit, diff | z ≤ −1: legs, hit, diff |
|---|---|---|---|---|---|---|---|---|---|---|
| Points ceiling | First unit | 2,174 | 93.8% | 94.9% | +0.1 (0.6) | −1.6 (1.0) | −0.3 (1.0) | −1.1 (1.1) | 289, 93.1%, −1.7 (1.8) | 299, 94.6%, −0.3 (1.6) |
| Points ceiling | Second unit | 3,384 | 93.6% | 95.1% | −0.4 (0.5) | −1.9 (0.8) | −1.0 (0.8) | −1.6 (0.9) | 436, 91.5%, −3.8 (1.4) | 441, 94.6%, −0.6 (1.2) |
| Points ceiling | No role | 4,441 | 96.4% | 96.9% | +0.6 (0.3) | −1.1 (0.6) | −1.0 (0.6) | +0.9 (0.5) | 592, 97.5%, +0.5 (0.7) | 611, 96.6%, −0.4 (0.8) |
| Shots ceiling | First unit | 2,174 | 93.7% | 93.4% | −0.4 (0.5) | +0.8 (0.8) | −1.0 (1.0) | +1.1 (0.9) | 289, 94.8%, +1.5 (1.3) | 299, 94.6%, +1.4 (1.2) |
| Shots ceiling | Second unit | 3,384 | 92.3% | 93.8% | +0.1 (0.4) | −0.7 (0.7) | −3.4 (0.8) | −0.1 (0.6) | 436, 93.6%, 0.0 (0.8) | 441, 92.5%, −1.4 (1.2) |
| Shots ceiling | No role | 4,441 | 93.5% | 94.2% | +0.3 (0.4) | −1.6 (0.7) | −0.4 (0.6) | 0.0 (0.6) | 592, 93.1%, −1.2 (0.9) | 611, 92.8%, −1.5 (1.0) |
| Shots floor | First unit | 705 | 92.9% | 93.0% | +1.3 (1.1) | −1.1 (1.6) | +1.1 (1.6) | −0.1 (2.0) | 91, 93.4%, 0.0 (2.8) | 109, 88.1%, −4.8 (3.4) |
| Shots floor | Second unit | 141 | 92.2% | 91.8% | −4.7 (2.1) | +4.5 (2.5) | +2.3 (3.3) | −8.6 (5.8) | 22, 81.8% | 14, 100% |
| **Points ceiling** | **Either unit** | 5,558 | 93.7% | 95.0% | −0.2 (0.4) | −1.8 (0.7) | −0.8 (0.7) | −1.4 (0.8) | 725, 92.1%, −2.9 (1.3) | 740, 94.6%, −0.5 (1.0) |
| **Shots ceiling** | **Either unit** | 5,558 | 92.8% | 93.6% | −0.1 (0.3) | −0.1 (0.5) | −2.5 (0.6) | +0.4 (0.5) | 725, 94.1%, +0.6 (0.7) | 740, 93.4%, −0.3 (0.8) |
| **Shots floor** | **Either unit** | 846 | 92.8% | 92.8% | +0.2 (1.0) | −0.3 (1.4) | +1.3 (1.3) | −1.5 (1.8) | 113, 91.2%, −1.9 (2.6) | 123, 89.4%, −3.3 (3.0) |

No slope reaches two standard errors except two small or mechanism-free cells: points ceilings for skaters with no power-play role (+0.6, the wrong population for a power-play effect) and second-unit shots floors (141 legs).

**The one cell that would matter for a blow-up veto** is points ceilings on power-play skaters under high-whistle crews: 92.1% on 725 legs, 2.9 points under the claim, against 1.1 under for the other 4,833. It does not survive three checks:

1. **The slope through the same legs is flat** (−0.2, 0.4) and the terciles are not ordered: the low third is the worst.
2. **Placebo.** Flagged minus unflagged is −1.9 points. Reassigning crews to other games by cyclic shift, 20 of 140 shifts gave a gap at least that large in absolute value.
3. **Blocks.** Flagged against the rest, hit rate (claim): Oct 21 – Nov 7, 91.9% (95.3%) on 271 legs against 93.0% (95.0%); Nov 8–28, 91.8% (94.9%) on 364 against 94.7% (94.9%); Dec 8–18, 94.4% (95.3%) on 90 against 93.6% (95.3%). The flagged set is 37 games.

Shots ceilings on the same skaters in the same games sit 0.6 points *above* the claim.

### 7.2 Walk-forward calibration

Model: `p = sigmoid(logit(claim) + c × z)`, `c` fitted by ridge-penalised Newton steps (penalty 2) on rated legs dated before the test window, then frozen. Test windows: Nov 1–14, Nov 15–28, Dec 8–18.

**One coefficient per leg type and role:**

| Leg, role | c by window | Test legs | Hit | Claim | Brier, production | Brier, with crew | SE of difference |
|---|---|---|---|---|---|---|---|
| Points ceiling, first unit | −0.25, 0.00, −0.01 | 1,852 | 94.4% | 94.8% | 0.05264 | 0.05279 | 0.00009 |
| Points ceiling, second unit | +0.07, −0.10, −0.15 | 2,879 | 93.7% | 95.1% | 0.05819 | 0.05822 | 0.00005 |
| Points ceiling, no role | +0.42, +0.23, +0.15 | 3,780 | 96.6% | 96.9% | 0.03276 | 0.03280 | 0.00008 |
| Shots ceiling, first unit | −0.39, −0.15, −0.11 | 1,852 | 94.2% | 93.4% | 0.05418 | 0.05456 | 0.00017 |
| Shots ceiling, second unit | +0.15, +0.01, −0.01 | 2,879 | 92.5% | 93.7% | 0.06848 | 0.06855 | 0.00004 |
| Shots ceiling, no role | +0.02, +0.07, +0.04 | 3,780 | 93.8% | 94.2% | 0.05776 | 0.05777 | 0.00002 |
| Shots floor, first unit | +0.02, −0.12, +0.07 | 637 | 92.5% | 93.1% | 0.06884 | 0.06897 | 0.00014 |
| Shots floor, second unit | −0.44, −0.26, −0.49 | 130 | 92.3% | 91.8% | 0.07048 | 0.07054 | 0.00134 |
| **All** | | **17,789 (239 games)** | 94.2% | 94.8% | **0.05384** | **0.05392** | 0.00003 |

All eight rows are worse with the crew term. Log loss 0.2154 against 0.2159.

**One pooled signed coefficient** (power-play skaters only; +z for YES floors, −z for NO ceilings), the most efficient form the hypothesis can take:

| Test window | c | Rated legs before the window (all roles) | Test legs | Brier, production | Brier, with crew |
|---|---|---|---|---|---|
| Nov 1–14 | +0.070 | 3,055 | 3,965 | 0.05579 | 0.05578 |
| Nov 15–28 | +0.038 | 9,848 | 3,870 | 0.05853 | 0.05852 |
| Dec 8–18 | +0.057 | 16,566 | 2,394 | 0.07010 | 0.07012 |
| **Pooled** | | | 10,229 | **0.06018** | **0.06018** |

The coefficient is positive in every window (the direction the mechanism predicts) and worth 0.2 to 0.4 points of hit rate per z at a 94% leg, the size section 6 implies. The adjustment moved a probability by 0.2 points on average and 1.9 at most. It changes nothing measurable.

**Reliability on the 17,789 test legs:**

| Claimed | Production: legs, mean, hit | Crew-adjusted: legs, mean, hit |
|---|---|---|
| 0.90–0.92 | 3,055, 91.0%, 90.4% | 3,159, 90.7%, 90.6% |
| 0.92–0.94 | 3,690, 93.1%, 91.9% | 3,567, 93.0%, 92.0% |
| 0.94–0.96 | 4,823, 95.1%, 95.1% | 4,787, 95.1%, 94.9% |
| 0.96+ | 6,221, 97.4%, 96.8% | 6,276, 97.4%, 96.8% |

The production model's own shortfall in the 0.92–0.94 bucket (1.2 points) is untouched by the crew term.

---

## 8. Right-tail breakouts

A NO ceiling that busts is a breakout, so section 7 already covers the right tail from the NO side. For the YES side, events with a production probability between 3% and 25% in rated games:

| Event | Role | Rows | Observed | Model | Slope per z (SE) | z ≥ 1: observed / model (rows) | z ≤ −1: observed / model (rows) |
|---|---|---|---|---|---|---|---|
| 2+ points | First unit | 1,701 | 18.8% | 15.6% | **+2.2 (1.0)** | 21.1% / 14.9% (227) | 13.6% / 16.7% (235) |
| 2+ points | Others | 4,852 | 8.3% | 7.4% | +0.2 (0.5) | 10.9% / 7.6% (614) | 7.7% / 7.2% (648) |
| 3+ points | First unit | 1,437 | 7.4% | 6.5% | −1.1 (0.8) | 7.2% / 6.6% (180) | 7.4% / 6.3% (216) |
| 3+ points | Others | 428 | 7.0% | 4.3% | −0.1 (1.6) | — | — |
| 5+ shots | First unit | 1,773 | 9.8% | 10.1% | +0.7 (0.7) | 7.5% / 9.8% (226) | 7.2% / 10.7% (249) |
| 5+ shots | Others | 1,710 | 6.7% | 6.3% | −0.1 (0.5) | 4.8% / 6.5% (227) | 5.6% / 6.2% (213) |
| 6+ shots | First unit | 1,198 | 6.8% | 7.6% | +1.4 (0.8) | 8.6% / 8.0% (151) | 5.1% / 7.4% (176) |
| 6+ shots | Others | 412 | 5.3% | 5.2% | −1.2 (1.0) | — | — |

First-unit 2+ point games stand out, and the 3+ row beside it points the other way. The production pmfs start on Oct 21, which leaves the first three weeks of the season untouched. Raw first-unit rates on **all 481 rated games**, roles fixed before each game:

| Block | Games | 2+ points: z ≥ 1 / middle / z ≤ −1 (rows) | Slope per z (SE) |
|---|---|---|---|
| Sep 29 – Oct 20 (held out) | 149 | 19.6% (230) / 22.0% (841) / 21.1% (90) | −1.2 (2.0) |
| Oct 21 – Nov 28 | 260 | 24.0% (287) / 22.5% (1,504) / 19.3% (243) | +0.8 (1.1) |
| Dec 8–22 (frozen ratings) | 72 | 23.9% (46) / 20.2% (405) / 19.1% (89) | +1.4 (1.9) |
| **All** | **481** | 22.2% (563) / 22.0% (2,750) / 19.7% (422) | **+0.4 (0.9)** |

On all games: 3+ points 6.2% / 6.1% / 5.9%, slope −0.1 (0.5); 5+ shots 9.8% / 10.4% / 8.8%, slope +0.5 (0.5); mean points +0.007 per z (0.022); mean shots +0.05 (0.03).

The held-out block does not replicate, and the full-sample slope (+0.4) is the size the mechanism predicts (section 11). **Reject** as a breakout tilt.

A side observation, not a crew effect: the production points model under-predicts first-unit 2+ point games by 3.2 points (18.8% against 15.6%) in this probability band, whatever the crew.

---

## 9. Real Kalshi NHL points legs

`CLA-120_scripts/kl.jsonl`, last pregame ask, quote width under 5c, rated crew: 1,101 legs in 54 games on eight dates (Dec 8–18). Diff is hit − ask.

| Set | Legs | Games | Hit | Ask | Slope per z (SE) | z ≥ 1: legs, diff | z ≤ −1: legs, diff |
|---|---|---|---|---|---|---|---|
| NO, all | 1,074 | 54 | 84.1% | 83.1% | −1.7 (1.5) | 104, −6.9 (3.4) | 180, +0.3 (3.5) |
| NO, ask 0.90+ | 301 | 53 | 92.7% | 92.4% | −1.1 (1.5) | 32, −7.6 (4.5) | 49, −0.9 (5.7) |
| NO, first unit | 429 | 54 | 80.2% | 81.3% | −4.0 (2.3) | 39, −12.4 (6.4) | 77, +4.9 (4.6) |
| NO, first unit, ask 0.90+ | 80 | 45 | 90.0% | 92.6% | −2.8 (4.5) | 9 | 12 |
| NO, not first unit | 645 | 54 | 86.7% | 84.3% | −0.2 (2.1) | 65, −3.6 (5.9) | 103, −3.2 (4.6) |
| YES | 27 | 19 | 77.8% | 75.1% | +5.8 (5.7) | 4 | 6 |

These are the legs CLA-148 §5.7 scored with the production index (first-unit NO slope −3.6, 2.1), so this is the same evidence under a second index, not a replication.

The z ≥ 1 column is **five games**: Dec 8 (two), Dec 9, Dec 17, Dec 18. Their totals were 11, 9, 9, 6 and 7 goals. Three of five finished at nine or more; at the three-season rate for high-whistle crews (18.5%) that happens 4.7% of the time. Every NO points leg in a nine-goal game is under water together, so 104 legs are closer to five observations than to 104. In the 90c band the slope is −1.1 (1.5).

By rung, all crews: NO 1+ 72.6% against 69.7% asked (117 legs); NO 2+ 85.7% against 83.8% (824); NO 3+ 84.2% against 90.1% (133). The NO 3+ shortfall is present with or without a high-whistle crew and belongs to a pricing review, not to this feature.

**Verdict: not supported.** The lean is in the mechanism's direction, at 1.1 to 1.7 standard errors, on eight dates.

---

## 10. Tail-total and margin boosters

### 10.1 Walk-forward Brier

Baseline: the rung's hit rate over rated games in all earlier seasons. Model: `sigmoid(logit(base) + c × z)`, `c` fitted on earlier seasons (penalty 2). Rated games only.

| Test season | Leg | Games | Base | Hit | c | Brier, base | Brier, with crew | SE of difference |
|---|---|---|---|---|---|---|---|---|
| 2024-25 | NO Over 8.5 | 1,271 | 82.4% | 83.6% | −0.042 | 0.13702 | 0.13704 | 0.00012 |
| 2024-25 | NO Over 9.5 | 1,271 | 92.9% | 92.6% | −0.023 | 0.06849 | 0.06849 | 0.00002 |
| 2024-25 | NO Over 10.5 | 1,271 | 95.1% | 95.9% | −0.009 | 0.03931 | 0.03931 | 0.00000 |
| 2024-25 | YES Over 3.5 | 1,271 | 86.8% | 85.4% | +0.061 | 0.12514 | 0.12526 | 0.00012 |
| 2024-25 | YES Over 4.5 | 1,271 | 78.7% | 75.5% | +0.079 | 0.18625 | 0.18672 | 0.00030 |
| 2025-26 | NO Over 8.5 | 1,290 | 83.1% | 82.2% | −0.038 | 0.14659 | 0.14652 | 0.00011 |
| 2025-26 | NO Over 9.5 | 1,290 | 92.7% | 92.9% | −0.034 | 0.06623 | 0.06622 | 0.00003 |
| 2025-26 | NO Over 10.5 | 1,290 | 95.5% | 95.0% | −0.026 | 0.04788 | 0.04786 | 0.00001 |
| 2025-26 | YES Over 3.5 | 1,290 | 86.0% | 87.2% | +0.018 | 0.11168 | 0.11163 | 0.00004 |
| 2025-26 | YES Over 4.5 | 1,290 | 76.9% | 80.7% | +0.020 | 0.15718 | 0.15709 | 0.00008 |
| 2026-27 | NO Over 8.5 | 481 | 82.8% | 81.7% | −0.040 | 0.14959 | 0.14959 | 0.00018 |
| 2026-27 | NO Over 9.5 | 481 | 92.8% | 93.1% | −0.043 | 0.06391 | 0.06400 | 0.00006 |
| 2026-27 | NO Over 10.5 | 481 | 95.3% | 94.8% | −0.059 | 0.04930 | 0.04934 | 0.00005 |
| 2026-27 | YES Over 3.5 | 481 | 86.5% | 88.8% | +0.045 | 0.10020 | 0.10000 | 0.00013 |
| 2026-27 | YES Over 4.5 | 481 | 78.3% | 80.9% | +0.021 | 0.15537 | 0.15529 | 0.00011 |

The coefficient has the expected sign in all 15 fits (whistle-heavy crew, more goals). At a 93% leg, c = −0.04 is a quarter of a point of hit rate per z. No Brier difference exceeds 0.0005 in either direction; eight of fifteen are worse or level.

### 10.2 High-whistle crews against the rest

Pooled 2024-25 to 2026-27, exact counts:

| Leg | z ≥ 1 (617 games) | Rest (2,425 games) | Difference (SE) | z ≤ −1 (239 games) |
|---|---|---|---|---|
| NO Over 8.5 | 81.5% (503) | 83.0% (2,013) | −1.5 (1.7) | 84.1% (201) |
| NO Over 9.5 | 92.2% (569) | 92.9% (2,254) | −0.7 (1.2) | 93.3% (223) |
| NO Over 10.5 | 95.5% (589) | 95.3% (2,311) | +0.2 (1.0) | 95.4% (228) |
| NO win by 4+ (either side) | 84.8% (523) | 82.7% (2,005) | +2.1 (1.7) | — |
| NO win by 5+ (either side) | 95.1% (587) | 94.2% (2,285) | +0.9 (1.1) | — |

A veto at z ≥ 1 would remove a fifth of the slate to gain 0.7 points on NO Over 9.5 and nothing at 10.5. Margin tails lean the other way (fewer blowouts under high-whistle crews), without significance, and their walk-forward coefficients change sign across seasons. The margin test uses absolute margin because the favourite is not in these files; it is a test of blowout frequency, not of a priced spread leg.

**Verdict: reject for totals and margins.** The deployed `check_nhl_referees` rule (power-play index above 0.15, penalty-minute index above 0.75, or either z at 1.0+; fail-closed) is the same idea with a second trigger. CLA-148 found its vetoed games hit NO Over 9.5 at 93.3% against 92.7% kept. Two index builds, same answer: log it, do not gate on it, and fail open.

---

## 11. Why the effect is small

Using the three-season first stage:

- One standard deviation of crew adds 0.070 power-play goals per game, 0.035 per team.
- A power-play goal carries about 2.7 points (goal plus assists) [assumption], roughly 80% of them to the five first-unit skaters [assumption]: 0.035 × 2.7 × 0.8 / 5 = **0.015 points per first-unit skater per z**, on a mean of 0.84. Measured: +0.007 (0.022) raw on 481 games, +0.017 (0.026) against the production mean on 281.
- For a count with mean 0.84, the chance of exactly one point is about 0.36 and of exactly two about 0.15 [Poisson approximation]. So the 2+ rate moves 0.015 × 0.36 = **0.5 points per z** and the 3+ rate **0.2 points per z**. Measured 2+ slope on all games: +0.4 (0.9).
- The realised-power-play-time route (section 6) gives 0.10 to 0.15 points per z for first-unit ceilings.
- Total goals move 0.063 per z; the fitted coefficients put NO Over 9.5 at 0.2 to 0.3 points per z.

The largest crew seen in December was z = 2.4, so the worst case is about one point on a first-unit NO 2+ leg and half a point on a 90%+ ceiling.

**Detectability.** The real-leg slope has a standard error of 1.5 per z on 54 games. Resolving a 0.5-point effect at three standard errors needs a standard error near 0.17, about 78 times the games: more than three seasons. An effect that cannot be confirmed inside a season cannot be managed as a live rule.

**Ticket arithmetic.** A six-leg Kalshi parlay of 93% legs hits 64.7%. If every leg were a first-unit ceiling in a z = +1 game, and each lost 0.3 points, the ticket would fall to 63.5%. Real tickets spread legs across games with independent crews, so the realised effect is a fraction of that. A 16-leg Dabble slip at the observed 70% NHL leg rate changes its expected hit count by under 0.1 legs even if every leg were aligned.

---

## 12. Dabble and same-game clustering

**Dabble NHL legs.** 446 graded legs (Oct 28 – Dec 17: 148 shots, 143 assists, 120 points, 35 goals; 353 Less, 93 More). Joined to a rated crew: 347 legs in 144 games, 70.0% hit.

| Set | Legs | Hit | Low / middle / high third | Signed slope per z (SE) |
|---|---|---|---|---|
| All | 347 | 70.0% | 68.4% (155) / 66.7% (108) / 77.4% (84) | +2.4 (2.9) |
| Less | 269 | 69.9% | 69.6% (115) / 68.2% (88) / 72.7% (66) | +0.5 (3.4) |
| More | 78 | 70.5% | 65.0% (40) / 60.0% (20) / 94.4% (18) | +8.2 (4.0) |
| Shots on goal | 120 | 60.0% | 61.5% / 52.5% / 67.9% | +1.8 (5.6) |
| Points | 97 | 61.9% | 57.1% / 64.0% / 69.6% | +3.6 (4.8) |

"Signed" counts More legs as +z and Less legs as −z. The More row reaches two standard errors on 78 legs in 42 games; 17 of 18 in the high third is the whole result. Less legs, three quarters of the sample, show nothing. **Reject** as a selector; a 16-leg slip gains nothing measurable.

**Same-game clustering.** For a blow-up veto the question is whether several ceilings in one game fail together more often under a high-whistle crew. Busts per game among power-play skaters' tightest ceilings (about 20 legs per game):

| Leg | Crew | Games | Busts per game | Games with 3+ busts | Games with 4+ busts | Variance ÷ binomial |
|---|---|---|---|---|---|---|
| Points ceiling | z ≥ 1 | 37 | 1.54 | 18.9% (7) | 13.5% (5) | 2.05 |
| Points ceiling | Rest | 244 | 1.20 | 15.6% (38) | 8.6% (21) | 1.53 |
| Points ceiling | z ≤ −1 | 38 | 1.05 | 10.5% (4) | 5.3% (2) | 1.23 |
| Shots ceiling | z ≥ 1 | 37 | 1.16 | 5.4% (2) | 0% (0) | 0.52 |
| Shots ceiling | Rest | 244 | 1.45 | 17.2% (42) | 4.5% (11) | 0.96 |

Points ceilings are ordered the way the mechanism suggests; the gap at 4+ busts is 4.9 points with a standard error near 5.9, and shots ceilings run the other way. No stacking cap is supported. The count of same-game NO points legs is worth logging beside the flag (section 13).

---

## 13. Shadow specification

Nothing here gates, resizes or reprices a bet. It extends the CLA-148 shadow row with NHL units and a leg-level role field so the forward test in section 15 can be scored.

### 13.1 Game row

Appended to `research/officiating/shadow/crew_shadow_YYYY-MM-DD.jsonl`, one line per NHL game per build:

| Field | Type | Meaning |
|---|---|---|
| `idx_version` | string | `cla156_nhl_v1` |
| `sport`, `event_id`, `matchup`, `start_utc` | string | Identity |
| `ref_names` | array | Two referees, normalised |
| `ref_fetched_at`, `ref_known_pregame` | string, bool | Fetch time; true when it precedes `start_utc` |
| `asof_through` | string | Last game date used in the ratings |
| `ref_n_min` | number | Smaller effective prior-game count of the two |
| `ref_idx_pp60` | number | Section 4 index, power-play chances per 60 |
| `ref_z` | number | `ref_idx_pp60 / 0.2102`; null when `ref_n_min < 10` |
| `flag_high_whistle`, `flag_low_whistle` | bool | `ref_z >= 1`, `ref_z <= -1`; false when unrated or missing |
| `exp_pp_sec_shift_per_team` | number | `18 * ref_z` |
| `prod_pp_opp_z`, `prod_pim_z` | number | Production context values, for comparison |
| `prod_veto_would_fire` | bool | What `check_nhl_referees` returns for this game |

### 13.2 Leg row

Appended to `crew_shadow_legs_YYYY-MM-DD.jsonl`:

| Field | Meaning |
|---|---|
| `ticker`, `event_id`, `cls`, `side`, `is_prot` | Leg identity; `is_prot` true on every YES player prop |
| `pp_role` | `pp1`, `pp2`, `none` (section 6 rule) |
| `quote_ts_utc`, `ask`, `bid`, `width` | Last pregame quote |
| `p_base` | Probability the gate used |
| `ref_z`, `signed_z` | Game value; `signed_z` = +z for YES, −z for NO, 0 for `pp_role == none` |
| `ref_aligned_against` | `signed_z <= -1` |
| `same_game_no_pts_legs` | Count of NO points legs on power-play skaters in the same game on the ticket |
| `p_shadow`, `c_shadow` | `sigmoid(logit(p_base) + c_shadow * signed_z)`; `c_shadow = 0` until promotion |
| `gate_effect` | Always `none` |
| `result`, `settled_ts_utc` | Filled by the grader |

### 13.3 Pseudocode

```
state = {league, team, ref, season, prev_mean}

for date d ascending:
    if season(d) != state.season:
        prev_mean = league mean of the season just ended
        reset league and team; for r in ref: r.n *= 0.6; r.sum *= 0.6

    staged = []
    for game g on d:                              # features for every game on d first
        lg  = (league.sum + 30*prev_mean) / (league.n + 30)
        th  = team[g.home].sum / (team[g.home].n + 8)
        ta  = team[g.away].sum / (team[g.away].n + 8)
        idx = sum(ref[i].sum / (ref[i].n + 100) for i in g.refs)
        z   = idx / 0.2102 if min(ref[i].n) >= 10 else None
        emit game row; for each candidate leg emit leg row      # gate_effect = none
        staged.append((g, lg, th, ta))

    for (g, lg, th, ta) in staged:                # updates only after d is final
        y = pp_chances(g) * 60 / (63 if g.past_regulation else 60)
        league.add(y); team[g.home].add(y - lg); team[g.away].add(y - lg)
        for i in g.refs: ref[i].add(y - lg - th - ta)
```

A Python version is saved as `CLA-156_scripts/cla156_nhl_ref_whistle_shadow.py` with a `--selftest`. It has not been executed; the `jq` rater in the README produced every number in this report.

### 13.4 Audit hooks

- **Pre-bet audit:** print `ref_names`, `ref_z`, `ref_n_min`, `ref_known_pregame` and `same_game_no_pts_legs` beside each NHL leg. No pass or fail.
- **Post-mortem:** on a busted NHL leg record `signed_z`. Report the share of busts with `ref_aligned_against` against the share of all placed legs with it, over at least 40 flagged games. Do not attribute one loss, or one night, to a crew: the December flagged set is five games, three of them nine-goal games.
- **Fail-open:** a missing or unrated crew sets both flags false and never blocks a leg.
- **Replacement rule:** if a later promotion ever vetoes a ceiling, the replacement is a different player in another game, never a tighter rung on the same player.

---

## 14. The other five sports

Nothing was re-run for these. CLA-148 (2026-12-26) holds the tests; its verdicts stand.

| Sport | CLA-148 finding | Verdict |
|---|---|---|
| NBA | Index persists (correlation 0.05 to 0.18); 2,374 out-of-sample real Kalshi 90c+ legs: Brier 0.06698 on the ask, 0.06715 with a crew term | Reject; one logged forward test |
| NCAAB | Persists (0.18 to 0.26); 2,964 legs per tail family, slopes within ±0.6 per index unit | Reject as a filter |
| NFL | Referee identity does not persist in total minus close (−0.02); no penalty counts readable | Reject |
| NCAAF | No officials in the summaries (0 of 314) | Not testable |
| MLB | No whistle analogue; plate-umpire tendency is catalog item MLB-06, a separate brief | Out of scope |

---

## 15. Promotion and retirement criteria

Forward window: legs dated 2026-12-27 or later with `ref_known_pregame` true, a rated crew, quote width under 5c.

**Primary test (one number, set now):** β = slope of (hit − ask) on `ref_z` for real Kalshi NHL points NO legs on first- and second-unit skaters, game-clustered.

A veto of power-play skaters' points ceilings in `flag_high_whistle` games may be proposed only if all hold:

1. At least 250 rated games with legs and at least 40 flagged games. High-whistle crews are 15% to 20% of games, so about eight a week on a full schedule: five to six weeks.
2. β at or below −2.0 points per z, at three clustered standard errors or more. That is four times the mechanism's size; anything smaller is not worth a rule.
3. Flagged legs at least 4 points below unflagged legs (relative to ask) in each chronological half.
4. Shift placebo over every cyclic shift: fewer than 1 in 100 reach the observed β.
5. Box-score replication on the same new games: first-unit 2+ point rate slope at least +1.5 per z at two standard errors.
6. Weekly-refit walk-forward Brier at least 0.0003 better than the ask at two clustered standard errors.

**Retire:** if after 250 rated games with legs the 95% interval for β lies inside ±1.5 points per z, stop computing the index and keep only the referee names in the context snapshot.

**Tail totals:** `check_nhl_referees` returns to a veto only if, on at least 300 new flagged games, NO Over 9.5 hits at least 2.5 points below unflagged games at 2.5 standard errors (the CLA-148 bar). Today: 0.7 points below on 617 games with this index, 0.6 points above on 534 with the production rule.

**Dabble:** no forward test proposed. A More-leg tilt would need 400 or more graded More legs before it could be read; the slips are mostly Less legs.

Stakes while in shadow: $0.

---

## 16. Limits

- Skater results rest on one season and 281 to 481 games. Every null is a failure to detect, bounded by the standard errors shown.
- Shots legs are scored against the production model, not a price. A crew effect the market already prices cannot be seen this way; the points legs in section 9 are the only price-relative test.
- Power-play roles are proxies from last season's ice time or this season's shot attempts. A skater promoted to the first unit this season is mislabelled until his attempts show it. CLA-152 (finished while this report was being written) built exact as-of power-play ice-time shares for about half of this season's games in `CLA-152_scripts/feat.jsonl`; I did not re-run the tables on that role label. The shadow `pp_role` field should use it where a share exists.
- December crews (76 games) use ratings frozen on Nov 28 because no referee results are on disk after that date. Their correlation with realised penalties (0.28) says the staleness cost little.
- 105 games from Nov 28 to Dec 21 have no crew on disk and are absent from every crew table.
- Overtime length is assumed (63 minutes); the per-60 and per-game indices differ by under 2% in about a fifth of games.
- Game-clustered standard errors treat games as independent. Rows for different leg types share games, so the tables are not independent tests.
- The placebo for section 7 used 140 cyclic shifts; its smallest resolvable p is about 0.007.
- The points-per-power-play-goal and first-unit share figures in section 11 are assumptions, not measured here.
- The three-season slopes in section 5 use ordinary standard errors on one row per game.

## 17. Files

`research/claude_architect/reports/CLA-156_scripts/`:

| File | Rows | Content |
|---|---|---|
| `ref_grid.jsonl` | 31,488 | As-of index under eight shrinkage settings, 2023-24 to 2025-26 |
| `nhl_ref.jsonl` | 4,355 | Chosen index per game to Nov 28, 2026; last row is the referee state |
| `g26.jsonl` | 600 | 2026-27 games: penalties, power-play seconds, total, index and source |
| `sk26.jsonl` | 12,861 | Skater-games with production pmfs, role, power-play seconds |
| `sk_all.jsonl` | 21,600 | All skater-games with role and outcomes |
| `legs26.jsonl` | 26,761 | Tightest 90% legs with claim, outcome, role, crew z |
| `cla156_nhl_ref_whistle_shadow.py` | — | Unexecuted prototype of section 13 |
| `README.md` | — | Field guide, definitions and the `jq` programs |

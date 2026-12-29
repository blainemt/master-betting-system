# CLA-413: Failure-mode and post-mortem review of red-zone snap share (NFL-08)

**Worker:** Claude Architect (Worker 7) · **Written:** 2026-12-27, 9:33–10:10 PM PT · **Status:** research and shadow only. Nothing is promoted. No bets, RFQs, production edits, daemon restarts or commits.

**Scope:** red-zone snap share is a football feature. The legs it can touch on our settled Kalshi tickets are NFL anytime-touchdown legs (`KXNFLTD`, `KXNFLTDPROT`) and QB passing-touchdown floors (`KXNFLPASSTDS`, `KXNFLPASSTDSPROT`). NCAAF tickets carry no player touchdown markets; their 22 team-total legs have no red-zone data on disk, so they are listed and not analysed. The other four core sports (NBA, NHL, NCAAB, MLB) have no red zone. No soccer, tennis or UFC.

**Holdout:** I started from the CLA-409 ticket extract, which drops every ticket holding any leg dated 26DEC27 or later before outcomes are used. The panel ends with games on 2026-12-26. I opened no results from Dec 27 or later.

**Evidence tags:** [M] measured in this session · [P] from a prior report (cited) · [J] my judgment.

---

## 1. Bottom line

1. **Red-zone snap share did not cause our ticket losses, and no red-zone rule would have flipped a settled ticket.** [M] 52 settled tickets carried touchdown-family legs. All 52 lost. Their combined win probability at the asks was only 0.147 tickets (32 fully priced tickets), so zero wins is what the prices implied. Removing every leg flagged by any red-zone rule flips **0** tickets that keep two or more legs. Removing *every* touchdown-family leg also flips 0 such tickets and brings only 2 tickets to one miss.
2. **Touchdown legs were the weakest leg class on these tickets.** [M] On the 52 tickets:
   - Touchdown-family legs (417 ticket-leg rows) produced 141 of the 375 misses (37.6%). Rows with an ask hit 70.9% against a 77.6% mean ask.
   - The non-touchdown legs on the same tickets hit 84.9% against 88.2%.
   - Removing touchdown legs gives up 1.96 winners per miss saved. Removing the other legs gives up 4.81.
3. **Nearly all touchdown-leg misses are leg types the current standing orders already ban.** [M] Of the 141 missed rows:
   - 85 were YES anytime-touchdown legs on the plain (non-`*PROT`) market. YES player props must now be `*PROT`.
   - 46 were NO anytime-touchdown legs. A NO on "1+ touchdowns" is a player NO ceiling at zero, and player NO ceiling traps are banned.
   - 10 were QB passing-touchdown YES floors (9 on `*PROT` at 85–90c or askless).

   Applying the current orders as a lint would have removed 131 of the 141. **The fix is enforcement plus an audit field. It is not a new model.**
4. **The one red-zone split that looks strong does not survive.** [M] Non-QB NO-touchdown legs asked 80c+ with a red-zone snap estimate `rz_snap_est` ≥ 0.5 hit 65.5% against an 85.0% ask (29 unique legs, 12 games, clustered z −5.1). Legs below 0.5 hit 95.2% against 85.5%. Four checks undo it:
   - **One slate.** 21 of the 29 legs are from the Nov 29 slate. Without it the cell is 8 legs in 3 games (z −1.5).
   - **Not continuous.** An offset-logistic slope on the continuous estimate is −1.37 (SE 1.73, z −0.79; 74 legs, 15 games).
   - **Walk-forward.** A cell shift gains only 0.0012 Brier (t 1.6).
   - **Not seen in the larger box-model population.** On 2026 weeks 9–16, NO 80%+ legs with the estimate at 0.5 or more hit 83.4% against 83.9% predicted (211 legs, 78 games; z −0.21).

   This is the fourth null on NFL-08, after CLA-134, CLA-224 and CLA-319 [P].
5. **The useful post-mortem findings are about prices, not red-zone role.** [M]
   - **QB passing-touchdown floors.** Nine unique YES 1+ legs went 3 for 9. The implied-team-total band rates from CLA-319 expected 6.9 hits (Poisson-binomial P(≤3) = 0.006). The Dec 21 Mahomes leg was asked 85–86c and the Dec 26 Cousins leg 89–90c, on six tickets in total. Both teams' implied totals sat in the 22–24 band, where a passing touchdown happens 79–82% of the time [P]. That is the `*PROT`-under-96c gap again (CLA-394/396).
   - **YES anytime-touchdown legs.** When the walk-forward box model sat more than 5 pp below the ask, legs hit 33.3% against a 57.3% ask (15 legs, 14 games, z −2.0). Otherwise they hit 65.4% against 57.9%. On YES legs the box model's Brier beats the ask (0.2239 vs 0.2413, 41 legs). This is the CLA-184 min(model, mid) rule again.
6. **Dabble:** nothing to fix. [M][P] No Dabble slip leg in the graded tables is a touchdown market, and NFL is not in the Dabble builder (`DABBLE_SPORTS = ('nba','nhl')`, CLA-409). Slips stay at exactly 16 legs.

**Recommendation [J]:** retire NFL-08 red-zone snap share as a leg veto, haircut or selector. Four shadow items are worth keeping:
- **L1:** a pre-bet compliance lint for the two banned touchdown-leg types.
- **L2:** a gate on QB passing-touchdown `*PROT` floors, using the implied-team-total band and the existing 96c line.
- **L3:** a min(model, ask) check on any `*PROT` YES touchdown leg.
- **T1:** a post-mortem tag for NO-touchdown legs on primary red-zone targets (`rz_snap_est` ≥ 0.6). It is log-only and is used only if Blaine ever re-allows that leg type.

Nothing goes live until Blaine has seen it and said yes.

---

## 2. Data and method

### 2.1 Sources (files only; no SQLite)

| Source | Use | Rows |
|---|---|---:|
| `CLA-409_scripts/nfl_tickets_raw.jsonl` (built from `data/real_kalshi_combos.jsonl` `leg_grades` rows, `graded_complete = true`, no leg ≥ 26DEC27) | Settled tickets with every leg: ticker, side, outcome, `side_ask` | 208 tickets, 6,831 ticket legs |
| `CLA-224_scripts/rzsnap_asof.jsonl` | As-of red-zone feature table, 2026 weeks 9–16, strictly prior games: `sn4`, `conc`, `conc5`, `rz_snap_est`, `ash` | 2,407 |
| `CLA-224_scripts/sn.jsonl` (2026 rows) | Weekly offensive snap share for `sn4` on legs before week 9 | 2026 subset |
| `CLA-134_scripts/tdpred.jsonl` (2026 rows) | Walk-forward anytime-touchdown baseline `p`, implied team total `itt` | 3,484 |
| `CLA-319_scripts/team_passtd_wf.jsonl` | Passing-touchdown band rate `p0` by implied team total | 2026 subset |
| `CLA-134_scripts/trz.jsonl` | Team-game offensive touchdowns, for the game-script split | 2026 subset |
| `CLA-224_scripts/td_quotes_joined.jsonl` | The only unselected `KXNFLTD` quote snapshot (Dec 26 games graded) | 34 NO-side markets 80–99c |
| `CLA-221_scripts/sched_2026.jsonl` | Game ids, weeks, gamedays | 2026 |
| `research/loss_autopsy/legs_all.jsonl` | Placement lead time for December touchdown legs | 61 rows |

### 2.2 Feature definitions (frozen; from CLA-224, schema `cla224.nfl08.v1`)

- `sn4`: mean offensive snap share over the player's last four 2026 games before the target week (nflverse `snap_counts`).
- `ash`: the player's share of team named opportunities (carries plus targets) over the team's last six covered games, from ESPN play text.
- `rzs`: shrunk red-zone opportunity share, `(prz + 15·ash) / (Trz + 15)`. `conc = rzs / ash`. `conc5` is the same with the inside-5 share and shrinkage 5.
- `rz_snap_est`: the red-zone snap-share twin, `sn4 · sqrt(conc)` clipped to [0, 1]. The exact participation-based red-zone snap share is still not computable here: the participation parquet and `.csv.gz` are unreadable and `python3` is refused [P].
- `bp`: the walk-forward P(1+ touchdowns) from CLA-134 (Brier 0.1630 against 0.1774 base) [P].
- For QBs, `rz_snap_est` is about 1.0 by construction and has no meaning. Every red-zone cell below excludes QBs.

### 2.3 Join and its check

Each touchdown-family ticket leg was parsed into date, team string, player code (team prefix, then first initial and surname) and rung. It was then joined to the schedule (Kalshi `JAC`/`LAR` mapped to nflverse `JAX`/`LA`) and to the player rows by team plus "starts with the initial and ends with the surname". All 421 rows found their game and team. Coverage of the other fields:

| Field | Rows found |
|---|---:|
| `sn4` | 397 |
| `bp` | 337 |
| red-zone fields | 199 (weeks 9–16 only) |

**Check [M]:** on the 330 rows that have a box touchdown count, the leg grade matches the count on 329. The unmatched `bp` rows are mostly backups with no stat row and D/ST markets, and nearly all of them are NO legs that hit.

### 2.4 Counterfactual design (two-sided, as in CLA-409)

For each rule, every flagged leg is removed from every settled ticket it sits on.
- **Saved misses:** flagged legs that missed.
- **Passed winners:** flagged legs that hit, whose multiplier we would have given up.
- **Flip:** a losing ticket all of whose misses were flagged, *and which still has at least two legs left*. CLA-409's flip count lacked the second condition. Here it matters: 11 tickets were made entirely of YES touchdown legs, so a naive count calls removing every leg a "flip".
- The hit rate of the removed set is compared with its mean ask. Leg-level cells use the ask as the probability to beat (CLA-184/274), with standard errors clustered by game.

### 2.5 Limits

- 309 unique legs (417 rows, excluding 4 voids) from 76 games on 18 dates, Sep 27 to Dec 26. Two slates dominate: Nov 15 (113 rows) and Nov 29 (79 rows).
- 110 unique legs have no recorded ask, so they can be counted but not calibrated.
- Timing is unknown before December. In December, 27 of 41 timed touchdown rows in `legs_all.jsonl` were placed after kickoff (`lead_h` < 0). Their asks are not pre-game prices [P: CLA-224 trap].
- Week 15 ESPN play text is missing, so the week-16 red-zone fields are a week stale [P].
- `python3` and `jq -f` are refused in this runner. Every number comes from inline jq. The Python port in section 6 has not been executed.

---

## 3. Where the misses came from

### 3.1 Ticket panel [M]

| | Count |
|---|---:|
| Settled tickets with NFL legs (≤ Dec 26) | 208 |
| Tickets holding ≥ 1 touchdown-family leg | 52 (all lost) |
| of which: all YES-touchdown legs / all touchdown legs, mixed sides | 11 / 3 |
| of which: NO-touchdown stacks (10+ NO-TD legs) | 7 (median 37 legs, median 7 misses) |
| of which: mixed with non-touchdown legs | 34 (median 30 legs, median 8 misses) |
| Touchdown-family ticket-leg rows / misses | 417 / 141 |
| All misses on the 52 tickets | 375 |
| Expected wins at ask, 32 fully priced tickets | 0.147 |
| Stake on the 22 tickets whose fill rows carry a stake | $103.15 (max payout $48,491.92) |

**Construction, not selection, decided these tickets [J].** A 37-leg stack of NO-touchdown legs at a mean ask of about 0.83 has a win probability near 0.83^37 ≈ 0.001 even if every price is right. The 11 pure YES-touchdown tickets (7 to 16 legs at about 50–60c) sit near 0.5^12 ≈ 0.0002. These tickets date from Oct 4 to Dec 21, before the current orders (December 27) required `*PROT` YES legs and banned player NO ceilings.

### 3.2 Unique-leg inventory by side and ask band [M]

| Family / side / rung / band | Legs | Games | Hit | Mean ask | Box model |
|---|---:|---:|---:|---:|---:|
| TD NO 1+, 50–80c | 43 | 19 | 65.1% | 74.7c | 76.5% |
| TD NO 1+, 80–90c | 76 | 20 | 78.9% | 84.4c | 82.7% |
| TD NO 1+, 90–96c | 21 | 4 | 85.7% | 92.3c | 87.3% |
| TD NO 1+, askless | 41 | 10 | 90.2% | — | 85.3% |
| TD NO 2+/3+ | 6 | ≤ 5 | 83.3% | 86.5c | — |
| D/ST NO 1+, 80–96c | 9 | ≤ 7 | 100% | 88.9c | — |
| TD YES 1+, < 50c | 6 | 6 | 33.3% | 45.7c | 44.2% |
| TD YES 1+, 50–80c | 35 | 25 | 57.1% | 59.8c | 53.4% |
| TD YES 1+, askless | 60 | 45 | 48.3% | — | 47.8% |
| TD YES 2+, askless | 2 | 2 | 0% | — | — |
| Passing TD YES 1+ (all) | 9 | 8 | 33.3% | 87.5c (2 priced) | 77% (band) |
| Passing TD YES 2+ `*PROT`, 90c | 1 | 1 | 100% | 90c | — |

The "Box model" column is the `bp` mean for YES legs and `1 − bp` for NO legs; passing-touchdown legs use the band rate.

**NO-touchdown legs under-hit their asks in every priced band (−5.5 to −9.6 pp).** Overall: 140 priced legs at 75.7% against 82.6%, clustered z −2.77 over 23 games. The box model is calibrated on the full population (CLA-319: 5,768 NO 1+ legs at 89.6% against 87.5% [P]; here, 510 box NO 80%+ legs at 85.5% against 84.9%). So the shortfall belongs to the legs we chose and when we chose them. The in-game entries in 2.5 are one likely reason. Unselected Dec 26 quotes on the NO side at 80–99c went 32 of 34 against a mean ask of 91.2c, so the market itself was not obviously miscalibrated on that slate.

### 3.3 Failure-mode classification of the 97 unique missed legs (141 rows) [M]

First match wins, in the order listed.

| Mode | Definition | Unique misses | Rows | Mean ask (priced) | Games | In December | Already covered by |
|---|---|---:|---:|---:|---:|---:|---|
| FM1b | YES-TD, plain market, askless | 33 | 43 | — | 28 | 5 | `*PROT` YES order |
| FM1a | YES-TD, plain market, priced | 19 | 42 | 56.2c | 16 | 7 | `*PROT` YES order |
| FM2a | NO-TD, non-QB, `rz_snap_est` ≥ 0.5 | 16 | 20 | 81.1c | 11 | 3 | no-NO-ceiling order |
| FM2c | NO-TD, other | 13 | 15 | 86.8c | 9 | 0 | no-NO-ceiling order |
| FM2b | NO-TD, ask < 80c | 10 | 11 | 75.1c | 10 | 1 | no-NO-ceiling order |
| FM3 | Passing-TD YES floor (`*PROT` or plain) | 6 | 10 | 87.5c | 6 | 5 | 96c `*PROT` gate (CLA-394) |

FM2a is the mode named after this topic. It holds 16 of the 97 unique misses (16.5%), and they are mostly from November.

**Game-script dependence [M] (outcome-conditional, descriptive only).** NO-touchdown legs hit 88.6% when the player's team scored 0–1 offensive touchdowns (44 legs). The rate falls to 81.8% at 2, 73.5% at 3, and 67.6% at 4+ (37 legs). Mean asks were flat at 82–84c across all four groups.

Before the game, the matching signal is implied team total. NO 80c+ legs on teams implied at 24+ hit 75.0% against an 86.3% ask (16 legs). Below 24 they hit 81.5% against 86.0% (81 legs).

CLA-319 found NO-touchdown legs correlate +0.10 with a same-game NO-Over tail and −0.23 with their own team throwing a touchdown [P]. A NO-touchdown leg is therefore a hidden "low-scoring game" leg. It is not independent of tail-total boosters in the same game.

---

## 4. Two-sided counterfactuals

### 4.1 Leg-removal rules on the 52 touchdown tickets [M]

"Emptied" counts tickets with no legs left. A flip requires at least two kept legs. The last column is winners passed per miss saved (lower is better). The two "U" rows are the random-removal baselines.

| Rule | Removes | Tickets touched | Emptied | Saved misses | Passed winners | Flips (≥2 kept) | To one miss | Removed hit / ask | Winners per miss |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| U-TD | all touchdown-family legs | 52 | 14 | 141 | 276 | 0 | 2 | 70.9 / 77.6 | 1.96 |
| U-other | all non-touchdown legs | 38 | 0 | 234 | 1,126 | 5 | 4 | 84.9 / 88.2 | 4.81 |
| **N0** | all NO-TD (player NO ceiling) | 23 | 1 | 46 | 170 | 1 | 1 | 76.0 / 83.0 | 3.70 |
| N1 | NO-TD, non-QB, `rz_snap_est` ≥ 0.5 | 18 | 0 | 20 | 45 | 0 | 0 | 69.2 / 81.6 | 2.25 |
| N2 | NO-TD, non-QB, `sn4` ≥ 0.6 | 19 | 0 | 19 | 54 | 0 | 0 | 73.2 / 81.0 | 2.84 |
| N3 | NO-TD, `conc` ≥ 1.25 | 9 | 0 | 5 | 16 | 0 | 0 | 76.2 / 80.3 | 3.20 |
| N4 | NO-TD, ask < 80c | 12 | 0 | 18 | 36 | 0 | 0 | 66.7 / 74.6 | 2.00 |
| N5 | NO-TD on tight ends | 11 | 0 | 16 | 36 | 0 | 0 | 62.9 / 83.5 | 2.25 |
| N6 | NO-TD with `bp` ≥ 0.15 | 20 | 0 | 28 | 84 | 0 | 0 | 75.0 / 80.4 | 3.00 |
| **Y0** | all YES-TD on the plain market | 23 | 11 | 85 | 86 | 0 | 0 | 55.2 / 57.2 | 1.01 |
| Y1 | YES-TD with `sn4` < 0.5 | 9 | 0 | 9 | 4 | 0 | 0 | 33.3 / 59.3 (3 priced) | 0.44 |
| Y2 | YES-TD askless | 19 | 6 | 59 | 56 | 0 | 0 | — | 0.95 |
| **Y4** | YES-TD with `bp` < 0.40 | 14 | 0 | 32 | 9 | 0 | 1 | 27.3 / 51.9 (11 priced) | **0.28** |
| P1 | all passing-TD YES | 10 | 0 | 10 | 5 | 0 | 1 | 25.0 / 88.8 | 0.50 |
| **P2** | passing-TD `*PROT` < 96c or askless | 9 | 0 | 9 | 3 | 0 | 1 | 25.0 / 88.8 | **0.33** |
| A1 | any touchdown leg without an ask | 20 | 7 | 67 | 96 | 0 | 1 | — | 1.43 |

Readings [M][J]:
- **Only one rule flips a ticket, and that one is N0.** The flip is a 36-leg Nov 15 ticket (29 NO-touchdown legs, all 6 misses NO-touchdown) that would have won on its 7 remaining legs. N0 also brings a 34-leg Nov 29 ticket to one miss; the miss left over is a Jeudy NO 82c receiving ceiling, itself a banned type. The red-zone rules flip nothing. The losing tickets had too many misses (median 7–8) for any single leg family to rescue them.
- The red-zone rules (N1–N3) give up 2.25 to 3.20 winners per miss saved. Removing touchdown legs at random gives up 1.96. **The red-zone rules remove legs no worse than touchdown legs as a whole.**
- The best ratios belong to price-and-model rules: Y4 (box model under 40% on a YES touchdown, 0.28), P2 (passing-touchdown `*PROT` under 96c, 0.33) and Y1 (low snap share on a YES touchdown, 0.44, 13 legs). Y1 is the only snap-share rule that helps, and it is a plain snap share rule, not a red-zone one.

### 4.2 Red-zone cells and their robustness (unique NO-TD 1+ legs, non-QB, ask ≥ 80c, with red-zone fields) [M]

| Cell | n | Games | Hit | Ask | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| `rz_snap_est` ≥ 0.5 | 29 | 12 | 65.5 | 85.0 | −19.5 | −5.10 |
| `rz_snap_est` < 0.5 | 21 | 9 | 95.2 | 85.5 | +9.7 | +2.09 |
| ≥ 0.6 | 15 | 10 | 53.3 | 85.5 | −32.1 | −3.63 |
| 0.4–0.6 | 24 | 11 | 87.5 | 84.6 | +2.9 | +0.46 |
| < 0.4 | 11 | 6 | 90.9 | 86.3 | +4.6 | +0.57 |
| ≥ 0.5, Nov 29 removed | 8 | 3 | 75.0 | 87.1 | −12.1 | −1.49 |
| ≥ 0.5, Dec 21 removed | 23 | 11 | 65.2 | 84.3 | −19.1 | −3.99 |
| ≥ 0.5, tight ends | 12 | 8 | 66.7 | 85.4 | −18.7 | −1.51 |
| ≥ 0.5, wide receivers | 15 | 9 | 66.7 | 84.9 | −18.3 | −2.23 |
| `conc` ≥ 1.25 (QBs included) | 12 | 8 | 75.0 | 85.2 | −10.3 | −0.80 |
| `sn4` ≥ 0.6 (QBs included) | 42 | 17 | 76.2 | 85.1 | −8.9 | −2.19 |
| `sn4` < 0.35 (QBs included) | 15 | 10 | 73.3 | 88.5 | −15.1 | −1.43 |

Four checks against reading this as a real effect:
1. **The effect is not monotone.** The 0.4–0.6 band hits above its ask, and the whole shortfall sits in the top band (≥ 0.6). Snap share alone is U-shaped: both its top and bottom bands miss.
2. **The continuous slope is not significant.** An offset-logistic fit of the outcome on log-odds(ask) + a + b·(`rz_snap_est` − 0.5), on 74 non-QB legs at all asks in 15 games, gives b = −1.37 with a game-clustered SE of 1.73 (z −0.79).
3. **It is mostly one slate.** Nov 29 holds 21 of the 29 legs, and its "low" group went 17 of 19.
4. **The larger population disagrees** (table 4.3).

### 4.3 Passed-winner side on the box-model population (2026 weeks 9–16, RB/WR/TE, box NO ≥ 80%) [M]

| Cell | n | Games | Hit | Predicted | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| All | 510 | 85 | 85.5 | 84.9 | +0.6 | +0.38 |
| `rz_snap_est` ≥ 0.5 | 211 | 78 | 83.4 | 83.9 | −0.5 | −0.21 |
| `rz_snap_est` < 0.5 | 299 | 80 | 87.0 | 85.5 | +1.4 | +0.74 |
| `sn4` ≥ 0.6 | 186 | 76 | 80.6 | 83.8 | −3.2 | −1.07 |
| ≥ 0.5, tight ends | 101 | 65 | 88.1 | 84.0 | +4.1 | +1.25 |
| ≥ 0.5, wide receivers | 106 | 61 | 78.3 | 83.7 | −5.4 | −1.37 |
| `conc` ≥ 1.25 | 142 | 71 | 87.3 | 84.6 | +2.7 | +1.01 |
| ≥ 0.5, weeks 9–12 / 13–16 | 76 / 135 | 32 / 46 | 81.6 / 84.4 | 83.8 / 84.0 | −2.2 / +0.4 | −0.66 / +0.12 |

The box model already prices red-zone role correctly to within about 2 pp. A veto on `rz_snap_est` ≥ 0.5 would remove about 176 box-population winners to avoid about 35 misses, almost exactly the rate the model expects. Tight ends, the position that drove the placed-leg shortfall, *over*-hit in the population. This is the same RB-against-WR/TE sign instability that CLA-134 and CLA-224 reported [P].

### 4.4 Walk-forward [M]

Design (as in CLA-409): unique NO-TD 1+ legs with an ask, ordered by date. On each test date with at least 20 earlier legs, shift = Σ(y − ask)/(n + 20) over earlier legs in the same cell, and p = clamp(ask + shift, 0.01, 0.99). Only information from before the test date is used. Gain is the paired Brier improvement over the ask (positive means better), game-clustered.

| Model | Cell | n test | Games | Dates | Brier(ask) | Gain | t |
|---|---|---:|---:|---:|---:|---:|---:|
| m1 | global intercept | 82 | 13 | 4 | 0.17805 | +0.00216 | 0.50 |
| m2 | `rz_snap_est` ≥ 0.5, non-QB | 82 | 13 | 4 | 0.17805 | +0.00121 | 1.60 |
| m3 | tight end | 82 | 13 | 4 | 0.17805 | +0.00388 | 1.52 |
| m4 | `sn4` ≥ 0.6, non-QB | 82 | 13 | 4 | 0.17805 | +0.00025 | 0.51 |
| m5 | ask < 80c | 82 | 13 | 4 | 0.17805 | −0.00032 | −0.10 |

Nothing comes near the forward t ≥ 3.0 bar. The test window is 4 dates and 13 games.

### 4.5 Model against price on touchdown legs (unique 1+ legs with both ask and `bp`) [M]

| Side | n | Games | Hit | Ask | Box | Brier ask | Brier box | Brier min(ask, box) | Brier mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | 116 | 22 | 74.1 | 81.7 | 81.0 | 0.19622 | 0.19741 | **0.19490** | 0.19630 |
| YES | 41 | 30 | 53.7 | 57.7 | 52.1 | 0.24130 | **0.22391** | 0.22674 | 0.22820 |

min(model, ask) is the best of the four on NO legs, and the box model alone is best on YES legs. Both point the same way as CLA-184/274: take the lower of model and mid as the leg probability. On YES legs, the box model sitting more than 5 pp under the ask marks the bad legs (33.3% against a 57.3% ask, z −2.01). There is no gain to having the model sit above the ask (65.4% against 57.9%, z +0.78).

### 4.6 QB passing-touchdown floors [M][P]

| Date | QB | Market | Ask | Tickets | Implied team total | Band rate | Result |
|---|---|---|---:|---:|---:|---:|---|
| Nov 29 | F. Mendoza | plain | — | 1 | 15.5 | 0.66 | hit |
| Nov 29 | M. Jones | plain | — | 1 | 19.5 | 0.73 | hit |
| Nov 29 | J. Daniels | plain | — | 1 | 23.75 | 0.82 | miss |
| Dec 20 | D. Prescott | `*PROT` | — | 1 | 23.5 | 0.82 | miss |
| Dec 20 | J. Goff | `*PROT` | — | 1 | 22.0 | 0.79 | miss |
| Dec 21 | P. Mahomes | `*PROT` | 85–86c | 2 | 23.5 | 0.82 | miss |
| Dec 25 | M. Stafford | `*PROT` | — | 1 | 17.5 | 0.67 | miss |
| Dec 25 | S. Darnold | `*PROT` | — | 1 | 21.0 | 0.79 | hit |
| Dec 26 | K. Cousins | `*PROT` | 89–90c | 4 | n/a (week 16) | ~0.80 assumed | miss |
| Dec 26 | J. Burrow (2+) | `*PROT` | 90c | 2 | n/a | — | hit |

The 1+ legs went 3 for 9 against 6.9 expected from the band (P(≤3) = 0.006). Every 1+ leg with a known implied total sat on a team implied at 24 or less, where the CLA-319 band rate is 0.82 or lower. The two priced legs were asked 85–90c, which is 4–8 pp above the band. The Cousins leg alone sat on four tickets on Dec 26. CLA-319 counted 26 copies of this leg type (YES 1+ at 87–90c) on the Dec 27 tickets, which is sealed holdout and not opened here [P].

---

## 5. Fixes ranked by evidence (all shadow; none promoted)

| # | Fix | Evidence here | Already owned by | Action |
|---|---|---|---|---|
| **L1** | Pre-bet compliance lint: BLOCK any YES player touchdown leg not on a `*PROT` market, and any NO player touchdown leg (a player NO ceiling) | 131 of 141 touchdown-leg miss rows were these two types. The two types gave up 1.01 and 3.70 winners per miss saved. 14 tickets (256 legs) were made only of touchdown-family legs, 11 of them only of YES legs; none won. | Standing orders (Dec 27) | Shadow lint in the pre-bet audit; log every block. The orders already ban these legs; the lint checks the orders are followed. |
| **L2** | Passing-touchdown `*PROT` floor gate: allow YES 1+ only if ask ≥ 0.96 **and** band rate(implied team total) ≥ ask − 0.02 | 3 of 9 against 6.9 expected (P 0.006). P2 gave up 0.33 winners per miss saved. | CLA-394/396 (96c `*PROT`), CLA-319 (band table) | Add the band check to the 96c gate. With the CLA-319 band rates topping out at 0.92–0.95 for implied totals of 29+, this gate will almost never pass, which is the intended outcome. |
| **L3** | min(model, ask) on any `*PROT` YES touchdown leg: BLOCK if `bp` < ask − 0.05 | 33.3% against a 57.3% ask (15 legs, z −2.0). Y4 gave up 0.28 winners per miss saved. | CLA-184/274 rule | Shadow. Anytime-touchdown YES legs are long shots (50–60c) and are not 85%+ anchors anyway. |
| T1 | Post-mortem tag `RZ_PRIMARY` (`rz_snap_est` ≥ 0.6, non-QB) on any NO-touchdown leg | Placed legs 53.3% against 85.5% (15 legs, 10 games). Null in the box population (−0.5 pp at 0.5). Not continuous (z −0.79). Walk-forward t 1.6. | this brief | Log only. Used only if Blaine ever re-allows NO-touchdown legs. |
| T2 | Audit field `same_game_td_no_count` and a same-game NO-Over check | NO-TD legs act as hidden "low-scoring game" legs (+0.10 with NO-Over [P]; 88.6% falling to 67.6% as team touchdowns rise) | CLA-319 dependence map | Audit field only. NO-TD legs are banned anyway. |
| R0 | Retire red-zone snap share (conc, inside-5 share, the `rz_snap_est` twin) as a veto, haircut or selector on any leg | This brief plus CLA-134/224/319 [P] | this brief | Do not build. Keep the fields in the post-mortem log so the null can be re-checked once participation data is readable. |

**Why L1 is the main fix [J].** The touchdown-leg misses on our tickets came from leg types that did not belong on the tickets: long-shot YES touchdown legs on plain markets, and stacks of 25–40 NO-touchdown "ceilings". Red-zone role does not separate hits from misses better than the box model and the price already do. The leg types the current orders allow (protected star floors at 96c+, vetted tail-total boosters) do not include anytime-touchdown legs at all.

---

## 6. Shadow implementation

### 6.1 Pseudocode (runs after settlement and as a pre-bet lint; never feeds a live decision)

```
HOLDOUT_START = "26DEC27"            # do not read outcomes on or after this ticker date

def classify(leg):                   # leg: ticker, side, ask, series
    ser = leg.ticker.split("-")[0]
    if ser.startswith("KXNFLPASSTDS"): return "ptd"
    if ser.startswith("KXNFLTD"):      return "dst" if "DST-" in leg.ticker else "td"
    return None

def prebet_lint(ticket, feats, bands):
    out = []
    for leg in ticket.legs:
        fam = classify(leg)
        if fam is None: continue
        f = feats.get(leg.key)       # as-of: sn4, rz_snap_est, conc, bp, itt, pos
        flags = []
        if fam == "td" and leg.side == "yes" and not leg.series.endswith("PROT"):
            flags.append("L1_YES_NOT_PROT")
        if fam in ("td", "dst") and leg.side == "no":
            flags.append("L1_PLAYER_NO_CEILING")
        if fam == "ptd" and leg.side == "yes" and leg.rung == 1:
            band = bands.rate(f.itt) if f and f.itt is not None else None
            if leg.ask is None or leg.ask < 0.96 or band is None or band < leg.ask - 0.02:
                flags.append("L2_PASSTD_GATE")
        if fam == "td" and leg.side == "yes" and f and f.bp is not None and leg.ask is not None \
           and f.bp < leg.ask - 0.05:
            flags.append("L3_MODEL_UNDER_ASK")
        if fam == "td" and leg.side == "no" and f and f.pos != "QB" \
           and f.rz_snap_est is not None and f.rz_snap_est >= 0.6:
            flags.append("T1_RZ_PRIMARY")          # tag only
        out.append(row(leg, f, flags, verdict="BLOCK" if any(x.startswith("L") for x in flags) else "PASS"))
    return out

def postmortem(settled_tickets):
    for t in settled_tickets:
        if t.max_leg_date >= HOLDOUT_START: continue
        rows = prebet_lint(t, feats_asof(t), bands_asof(t))
        for r in rows: r.outcome = leg_outcome(r); r.failure_mode = fm(r)
        emit(rows); emit(ticket_counterfactuals(t, RULES))   # saved, passed, flip (kept >= 2)
```

`fm(r)` applies the 3.3 order: FM3 passing touchdown → FM1b/FM1a YES plain-market touchdown → FM2a NO-TD with `rz_snap_est` ≥ 0.5 (non-QB) → FM2b NO-TD under 80c → FM2c.

The prototype is `CLA-413_scripts/postmortem_nfl08.py`: standard library only, with `parse_leg`, `join_features`, `prebet_lint`, `failure_mode`, `counterfactual`, `cell_stats`, `walk_forward_shift` and `--selftest`. **It has not been executed**, because the runner refused `python3`. The first job is `python3 postmortem_nfl08.py --selftest`, then a full run diffed against `CLA-413_scripts/c1_counterfactuals.jsonl` and `c2_no_cells.jsonl`.

### 6.2 Shadow-output schema `cla413.nfl08.postmortem.v1` (one row per touchdown-family ticket leg)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla413.nfl08.postmortem.v1"` |
| `built_at_utc` | str | Writer time. For post-mortem rows it must be after the leg settled; for pre-bet rows, before placement. |
| `mode` | str | `"prebet"` or `"postmortem"` |
| `ticket`, `ticket_n_legs`, `ticket_n_miss` | str, int, int | From the `leg_grades` row (`n_miss` is null for pre-bet rows) |
| `leg_ticker`, `series`, `side`, `rung`, `family` | str, str, str, int, str | `family` ∈ {`td`, `dst`, `ptd`} |
| `ask` | float or null | `side_ask` |
| `game_id`, `team`, `pos` | str | nflverse ids (`JAC`↔`JAX`, `LAR`↔`LA`) |
| `sn4`, `ash`, `conc`, `conc5`, `rz_snap_est` | float or null | CLA-224 as-of fields, strictly prior games |
| `rz_stale_weeks` | int | Target week minus last covered week minus 1 (week 15 is missing today) |
| `bp` | float or null | CLA-134 walk-forward P(1+ touchdowns) |
| `itt`, `passtd_band_rate` | float or null | Implied team total and CLA-319 band rate |
| `placed_lead_h` | float or null | Hours from placement to kickoff (negative = in-game) |
| `flags` | list[str] | Subset of `L1_YES_NOT_PROT`, `L1_PLAYER_NO_CEILING`, `L2_PASSTD_GATE`, `L3_MODEL_UNDER_ASK`, `T1_RZ_PRIMARY` |
| `verdict` | str | `BLOCK` if any `L*` flag, else `PASS` (shadow only) |
| `outcome`, `failure_mode` | str or null | `hit`/`miss`/`void`; FM label for misses |
| `promoted`, `decision_used` | bool | Always `false` |

The ticket companion row is `cla413.nfl08.postmortem_ticket.v1`. Per rule it holds `removed`, `saved_misses`, `passed_winners`, `emptied`, `flipped_kept2`, `to_one_miss_kept2`, `removed_hit_rate`, `removed_mean_ask`, and `ask_product_kept`, which is the ticket's win probability at ask after removal.

### 6.3 Promotion criteria (none met today)

A rule from this brief may go to Blaine for review only if **all** of the following hold:
1. **Forward t ≥ 3.0** on post-Dec 26 settled legs, from a paired Brier difference against the global-intercept model (m1), clustered by game.
2. At least 300 unique legs from at least 40 games and 6 slates in the forward window. No single slate may contribute more than 25% of the legs, and the sign must hold with any one slate removed.
3. **For T1 specifically:** the box-model population must show the effect as well (gap ≤ −3 pp, z ≤ −2 on ≥ 400 legs), so that the rule beats the model and not just one slate's prices.
4. On tickets, the removed legs hit at least 5 pp below their mean ask, **and** winners passed per miss saved is at least 1.0 below random removal of the same leg family.
5. The rule is counted in the multiple-testing ledger and survives Holm correction across this brief's looks. A paper test on single contracts (for example $1.00 each) comes first, and the untouched holdout stays sealed until Blaine opens it.

L1 and L2 enforce existing orders and existing gates. They need Blaine's sign-off as audit-lint wiring, not a statistical promotion.

### 6.4 Multiple-testing ledger entry

This brief made 88 looks:

| Pass | Looks |
|---|---:|
| C2 placed NO cells | 24 |
| C3 box-population cells | 11 |
| C6 robustness and YES cells | 18 |
| C1 ticket rules | 17 |
| C1b flip recount | 9 |
| C4 walk-forward models | 5 |
| Offset-logistic slope | 1 |
| Quote-snapshot check | 1 |
| Brier comparisons | 2 |

The failure-mode tabulation (C5) is descriptive and not counted. The largest single |z| is 5.10, for the `rz_snap_est` ≥ 0.5 placed cell. It fails the continuous, walk-forward, slate-removal and population checks (4.2–4.4), so it is not counted as a discovery. The passing-touchdown result (P = 0.006) restates the known `*PROT`-under-96c gap and is not a new discovery. Nothing is promoted.

---

## 7. Answers by priority area

| Priority | Answer |
|---|---|
| Protected star floors | Keep Protected Picks on every ticket and `*PROT` on every YES player prop. The only `*PROT` touchdown-family legs here were QB passing-touchdown floors at 85–90c, and they went 3 for 9 against 6.9 expected. Add the implied-total band check (L2) to the 96c gate. Red-zone share adds nothing for protected floors (CLA-319 found 867 floors at 85%+ null [P]). |
| Right-tail breakouts | Anytime-touchdown YES legs are the right-tail legs here. Snap share helps a little (Y1: YES legs with `sn4` < 0.5 hit 1 of 3 priced, and 4 of 13 rows overall). The box model under the ask is the better filter (L3). Red-zone concentration does not help. |
| Independent extreme tail-total/spread boosters | NO-touchdown legs are not independent of same-game NO-Over boosters (+0.10 [P]). Hit rates fall from 88.6% to 67.6% as team touchdowns rise. Never pair them; they are banned anyway. Red-zone share has no booster use. |
| Dabble 16-leg accuracy | No touchdown legs in any graded Dabble slip, and NFL is not in the builder. No change; slips stay at exactly 16 legs. |
| Combo multiplier efficiency | Touchdown legs gave up 1.96 winners per miss saved, against 4.81 for the other legs on the same tickets. They cost more multiplier per miss than anything else on those tickets. The 7 NO-TD stacks (median 37 legs) had a win probability at ask of about 0.003 each. If a safer rung on a player is at its exposure cap, switch to a different player rather than drop to a tighter rung. For touchdown legs, the safer course is to use none. |
| Pre-bet / post-mortem auditing | Wire L1–L3 and T1/T2 into the audit as shadow flags (schema 6.2). Count flips only when at least two legs remain. Record `placed_lead_h`, since 27 of 41 timed December touchdown rows were placed after kickoff. |

Stakes in any later paper test are in dollars (for example $1.00 single contracts), never units.

---

## 8. Reproduction

Every command is in `CLA-413_scripts/README.md`. Saved outputs are listed below. No database was opened; the inputs are files read with jq and grep.

| File | Contents |
|---|---|
| `td_rows.jsonl` | E1: 421 touchdown-family ticket legs |
| `td_enriched.jsonl` | E2: the joined panel |
| `tickets_td.jsonl` | 208 tickets with leg flags |
| `c1_counterfactuals.jsonl`, `c1b_flips_kept2.jsonl` | Ticket rules |
| `c2_no_cells.jsonl` | Placed NO cells |
| `c3_box_cells.jsonl` | Box-population cells |
| `c4_walkforward.jsonl` | Walk-forward models |
| `c5_failure_modes.json` | Failure modes and the game-script split |
| `c6_robust_cells.jsonl` | Robustness and YES cells |

Known gaps:
1. The exact participation-based red-zone snap share is still not computed (parquet and gzip are unreadable in this runner, and `python3` is refused). The twin tracks it only through `sn4` and play-text concentration.
2. Pre-December placement timing is unknown, and 110 unique legs have no ask.
3. Week-16 red-zone fields are a week stale because week-15 play text is missing.
4. `postmortem_nfl08.py` has not been executed.

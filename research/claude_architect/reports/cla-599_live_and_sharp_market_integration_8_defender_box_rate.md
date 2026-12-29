# CLA-599: Live and Sharp-Market Integration for the 8+ Defender Box Rate (NFL-09)

Claude Architect, Worker 7. Written 2026-12-28, 04:38 to about 05:15 PT.

This is research, spec and prototype work only. I placed no bets, sent or accepted no RFQs, edited no production code, opened no SQLite database, restarted nothing and committed nothing.

Every number tagged **[M]** was measured in this session with read-only single-line `jq` passes over JSON/JSONL files. Python needed approval in this runner and was not run, so the prototype `CLA-599_scripts/box_rate_live_gate.py` has **not been executed**. Other tags:
- **[P]**: a prior brief's measurement, cited and not re-derived.
- **[J]**: my judgement.

This is the sixth brief on catalog item NFL-09 (after CLA-135, 225, 320, 414 and 506). Its sister integration briefs are CLA-591, 592, 593 and 597, on the NFL passing micro-stats. Scripts, extracts and every program as run are in `research/claude_architect/reports/CLA-599_scripts/` (see `README.md`).

Personas: **Devon** builds the live gate (§5), **Maya** red-teams it (§8), and **Sora** writes the open-exploration note (§10).

---

## 0. Bottom line (read this first)

1. **The box rate gets no role in the live or sharp-market layer. It neither gates nor boosts any leg.**
   - There is still no 2026 box count anywhere in the repo, so every 2026 tag reads `NO_BOX_SOURCE` [P].
   - Where the real rate exists (2023, decoded COS-061 column), it is uncorrelated with sharp line moves [M]. Against the open-to-close move in team margin, r = **0.005** (SE 0.055, 335 team-games). Against the ITT move, r = 0.047. Against the total move, r = 0.065.
   - So the market neither prices the box rate (CLA-506 [P]) nor moves toward it, and it does not predict legs once the close is used (CLA-225/320/414 [P]).
   - It stays an inert `BOX8_*` tag in the shadow row, so a forward test can run if a 2026 source ever lands.
2. **There is no live box stand-in either.** Inside a game, run efficiency does not carry over [M]:
   - First-half YPC vs second-half YPC: r = **0.08** for teams (SE 0.09, 119 team-games) and **0.09** for rushers (SE 0.10, 112 rusher-games).
   - Shotgun share persists (r 0.56), but it is a coaching trait, not a box-count signal.
   - On the 2026 halftime walk-forward, adding first-half YPC (a box-resistance proxy) to the state model gives Brier **−0.0045 ± 0.0035** and **−0.0055 ± 0.0057** (t −1.3 and −1.0). Adding Shotgun share gives +0.0004 and +0.0023. Both are null.
3. **What matters live for rushing legs is volume and the clock [M].**
   - A pregame YES rushing floor rated 0.83 that is still open at halftime hits **73.5%** (117 legs, 62 games). 47% of floors are already cleared by halftime, and those add nothing.
   - Open floors with low first-half volume (carries under 0.75 × the expected half) hit 68.9% vs 84.0% rated. That cell is negative in both week splits (−18.3 and −11.5 pp).
   - NO ceilings still alive at halftime with high first-half volume (≥ 1.25 × expected) hit 86.6% vs 97.0% rated (186 legs, 37 games). That is −18.1 pp in weeks 7–11 and −2.2 pp in weeks 12–16: the same sign, but weak.
   - A three-term halftime state model (need, carries ratio, pregame logit) improves YES-leg Brier by **−0.032 (t −3.2)** and **−0.033 (t −2.7)** in two walk-forward splits. For NO ceilings it is null (t 0.1 and −0.3).
4. **Proposed rule G-LIVE-RUSH-1 (shadow): no in-play YES rushing leg on any ticket.** In play, a NO ceiling is allowed only if:
   - the halftime model rates it ≥ 0.95,
   - first-half volume is under 1.25 × expected, and
   - the standard price gates pass.

   Real December tickets are too thin to confirm or refute this [M]. In-play YES rushing legs hit 7 of 8 at a mean ask of 0.959; in-play NO legs hit 2 of 4 at 0.773; pregame NO legs hit 10 of 15 at 0.889, which is CLA-414's rung-selection problem [P].
5. **Sharp steam is a re-rate trigger, not a probability shift [M].** On 12,672 rushing legs from 2022–2023 priced at the close, the move direction adds nothing:
   - YES floors with the margin moving toward the team: −7.4 pp in 2022 and +6.9 pp in 2023. The sign flips.
   - The one striking 2023 cell (breakouts after a move against the team, 2.9% vs 10.4% rated, z −4.1) was an artefact of the box-covered subset. On all 2023 legs it is −1.6 pp, against −2.2 pp for flat moves.
   - Rule: rate every rushing leg on the line at placement, never on the open, and do not add a move term.
6. **Injury news enters through the inactive list, and the closing line absorbs QB news [M].**
   - When the team's starting QB differs from the expected starter, rushing legs stay calibrated given the close. Every cell is within 1 pp (YES floors −0.6 ± 2.4 pp, 295 legs; breakouts +0.8 ± 1.2).
   - A *fresh* RB vacancy (a 10%+ carry-share teammate who played last week is inactive today) lifts YES floors **+2.8 ± 1.4 pp** (565 legs, 2022–26) beyond a model that already includes vacancy terms. On 2024–26 alone it is +2.4 ± 1.9.
   - That is a shadow boost only, not a shift. In timing terms, a rushing rating is not final until the T−90 inactive list.
7. **Nothing here is promotable.** About 170 looks were made in this brief; at Bonferroni α 0.05 that needs |z| ≥ 3.6. The only result past t 3 is the halftime state model, which is mechanical (yards already gained). No live code, ticket or Dabble slip should change until Blaine has seen this and a forward t ≥ 3.0 is met. No result from a game on or after Dec 27, 2026 (PT) was looked at (§2.3).

---

## 1. Scope and question

**8+ defender box rate (catalog NFL-09)** is the share of carries against eight or more box defenders, excluding uncharted zero counts (`research/discovery/niche_micro_stats_catalog.md:47`). Sources are NGS `percent_attempts_gte_eight_defenders`, FTN `n_defense_box` and participation `defenders_in_box`.

The brief asks how the statistic combines, before placement, with three inputs:
- sharp-book steam from The Odds API 5M feed;
- injury news;
- live in-game state.

Specifically it asks about timing, staleness checks, and gating or boosting of legs, for six targets: protected star floors, right-tail breakouts, independent tail-total and spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet and post-mortem auditing.

**Sport scope.** The statistic exists only in the NFL. §9 lists the analogues in NBA, NHL, NCAAB, NCAAF and MLB; all are already closed or untestable. No soccer, tennis, UFC or other sport is involved.

### 1.1 Prior evidence on NFL-09 (not re-derived) [P]

| Brief | Finding that constrains this one |
|---|---|
| CLA-135 | Raw box counts sit outside the readable repo. The CLA-081 rushing baseline under-uses the spread at floor rungs (slope +0.242 per 6 points, z 4.3). Its stand-in correlates 0.004 with the real rate. |
| CLA-225 | The real column is decoded for 2023–2025 (od + jq). It has a level break, so it must be centred within the week. Null on 90%+ floors (403 legs). The pooled slope across all rungs is z −3.3, post hoc and median-rung only. |
| CLA-320 | 24 box-flag floor cells: largest \|z\| 1.4. Rushing dependence map: own-team result +0.15 at 85%+; opposing backs −0.09; tail totals about 0. |
| CLA-414 | Real rushing misses come from rung selection (NO 80–89c hit 63% vs 84c). Box-cell recalibration worsens walk-forward Brier. |
| CLA-506 | Box null on NFL totals, team totals and margins (521 games). The "defensive commitment" family is dead in all six sports. |
| CLA-113 | Steam of 2 pp or more against a tail leg cuts its hit rate by about the size of the move. Re-quote; do not shift (NBA, NCAAB, MLB). |
| CLA-114 | Kalshi re-prices 10–20 minutes after an ESPN injury stamp. Our archive sees the item a median 21 minutes after the stamp. |
| CLA-591/597 | NFL open/close Odds API JSON is available for 2020–2023. A stale open costs nothing on floors. An ITT drop of ≥ 2.5 flags a starter change (22 of 32). Pinnacle staleness is over 20 minutes in only 2 of 1,674 closes. |
| CLA-593 | Live receiving: halftime state matters, the catch stat does not; G-LIVE-REC-1. |

This brief adds:
- the first in-game rushing state table for 2026;
- the first test of the real box rate against sharp line moves;
- rushing-leg tests of QB change and RB vacancy.

---

## 2. Data, splits and holdout

### 2.1 Sources (read-only)

| Source | Rows used | Use |
|---|---:|---|
| `data/raw/grading/espn_nfl_*.json` | 81 games, 4,432 rush plays | 2026 weeks 7–16 play-by-play: rusher, yards, period, Shotgun tag, kneels, scrambles |
| `CLA-135_scripts/legs135.jsonl` | 31,486 legs | Walk-forward rushing ratings 2022–2026 (CLA-081 `p2`, trained only on earlier seasons) in classes F75/F87 (YES floors), C90/C97 (NO ceilings), M50 (median), B100 (100+ breakout) |
| `CLA-225_scripts/legs225c.jsonl` | 2,814 legs (2023) | Week-centred opponent stacked-box rate `d8z` |
| `CLA-591_scripts/ev_lines.jsonl` | 1,451 events | Consensus open (2–8 days out) and close (≤ 30 min) spread and total, 2020–2023 |
| `CLA-312_scripts/ctx.json` | 3,925 team-games | Listed starter = expected starter (`ok`) |
| `CLA-081_scripts/feat.jsonl` | RB rows | `vac` / `vacf` RB vacancy shares, known at T−90 |
| `CLA-407_scripts/dec_nfl_legs_v2.jsonl` | 85 rushing ticket-legs | Real December Kalshi rushing legs with PRE/LIVE timing |

### 2.2 Joins and checks [M]

- **2026 halftime table:** 1,745 rushing legs, 79 games and 292 rusher-games, joined on week, team and first initial + last name. Play-text yards equal box yards on 60% of rusher-games and are within 2 yards on 75%. Labels come from the box, so text noise only blurs the halftime state; it never touches the outcome. Every row's `y` agrees with `x ≥ k` (YES) or `x < k` (NO).
- **Steam tables:** 2,745 (2023, with box) and 12,672 (2022–23, all) legs. Closing team margin from the Odds API equals the nflverse `fav` within 0.5 points on 98% and 95% of rows. The Odds API home spread is negative for a home favourite.

### 2.3 Holdout handling

The ESPN grading folder contains 8 games on Dec 27 (PT). The first extract pass read them. It printed only aggregate counts (play count, game count, date range, top-five rusher carry counts) and no outcomes. I then filtered on the **Pacific** date and deleted the unfiltered file. Every result below comes from games on or before 2026-12-26 PT. The Odds API archive ends in February 2024.

### 2.4 Walk-forward design

- **Halftime model:** fit on weeks 7–11 and test on 12–16 (split A); fit on weeks 7–12 and test on 13–16 (split B). The pregame rating is CLA-081's walk-forward `p2`. Every halftime feature is known at halftime.
- **Steam and injury cells:** 2022 and 2023 are reported separately as a replication split. The vacancy cell has a 2024–26 split.
- **Standard errors:** clustered by game throughout.

---

## 3. Results

### 3.1 Does run efficiency persist inside a game? [M]

| Unit | Measure | n | r (H1 → H2) | SE |
|---|---|---:|---:|---:|
| Team-game (8+ rushes each half) | YPC | 119 | **0.078** | 0.093 |
| Team-game | Shotgun share of rushes | 119 | 0.555 | 0.093 |
| Team-game | Rush count | 119 | 0.161 | 0.093 |
| Team-game | H1 Shotgun share → H2 YPC | 119 | −0.143 | 0.093 |
| Rusher (5+ carries each half) | YPC | 112 | **0.090** | 0.096 |
| Rusher (3+ H1 carries) | Carries | 274 | **0.505** | 0.061 |
| Rusher | Yards | 274 | 0.343 | 0.061 |
| Rusher | H1 YPC → H2 carries | 274 | 0.034 | 0.061 |

Reading [J]: "the defence is stacking the box and stuffing him" does not carry from the first half into the second. Volume (carries) carries over; efficiency does not. This matches CLA-500's cross-sport rule that volume traits persist and accuracy traits are noise [P]. A live box proxy built on efficiency would be noise.

### 3.2 Halftime state of pregame legs, 2026 weeks 7–16 [M]

Columns: n legs, games, hit rate, mean pregame rating q, residual (hit − q, pp), clustered SE (pp).

| Group | State at half | n | g | hit | q | d (pp) | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| YES floors (F75+F87) | all, pregame | 221 | 76 | 0.860 | 0.853 | +0.7 | 3.1 |
| YES floors | already cleared | 104 | 56 | 1.000 | 0.875 | — | — |
| YES floors | **still open** | 117 | 62 | **0.735** | 0.834 | **−9.9** | 5.3 |
| YES floors open | carries < 0.75 × expected | 61 | 39 | 0.689 | 0.840 | −15.2 | 6.1 |
| YES floors open | 0.75–1.25 × | 47 | 30 | 0.745 | 0.829 | −8.4 | 11.0 |
| NO ceilings (C90+C97) | all, pregame | 940 | 78 | 0.950 | 0.968 | −1.8 | 1.2 |
| NO ceilings | alive | 939 | 78 | 0.951 | 0.968 | −1.7 | 1.2 |
| NO ceilings alive | **carries ≥ 1.25 × expected** | 186 | 37 | **0.866** | 0.970 | **−10.4** | 4.8 |
| NO ceilings alive | < 0.75 × | 519 | 66 | 0.975 | 0.971 | +0.4 | 1.4 |
| B100 breakouts | alive | 290 | 79 | 0.114 | 0.103 | +1.1 | 1.9 |
| B100 alive | carries ≥ 1.25 × | 54 | 40 | 0.278 | 0.098 | +18.0 | 6.4 |
| B100 alive | carries < 0.75 × | 131 | 68 | 0.015 | 0.080 | −6.5 | 1.3 |

Week-split replication of the two veto cells (`h3_volume_split.json`):

| Cell | Weeks 7–11 | Weeks 12–16 |
|---|---|---|
| NO alive, high volume | 79.2% vs 97.3% (96 legs, 17 games), −18.1 ± 8.1 | 94.4% vs 96.7% (90, 20), −2.2 ± 3.0 |
| YES open, low volume | 66.7% vs 84.9% (33, 22), −18.3 ± 9.4 | 71.4% vs 82.9% (28, 17), −11.5 ± 7.4 |

A first-half YPC split looks predictive (YES open at < 3 YPC: 67.2% vs 84.4%). That is because YPC is yards already gained divided by carries. Once yards needed and carries enter the model, YPC adds nothing (§3.3).

### 3.3 Halftime walk-forward: does a live box proxy add anything? [M]

The model is an offset logit on legs undecided at halftime: `logit(p) = logit(q_pre) + b0 + b1·need + b2·lc`, with:
- `need = (k − y1)/k`;
- `lc = ln((c1+1)/(vol4/2+1))`, where `vol4` is carries per game over the last four games.

M2 adds a shrunk first-half YPC, `(y1+12)/(c1+3) − 4`: the live box-resistance proxy. M3 adds the first-half Shotgun share. Brier differences are test-set means with game-clustered SE; negative means better.

| Side | Split | Train / test legs | Test games | Hit | q | Brier q | Brier M1 | M1 − q | M2 − M1 | M3 − M1 |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| YES (floors, M50, B100) | A | 372 / 299 | 36 | 0.331 | 0.356 | 0.1610 | 0.1294 | **−0.0316 ± 0.0099** | −0.0045 ± 0.0035 | +0.0004 ± 0.0014 |
| YES | B | 497 / 174 | 20 | 0.351 | 0.392 | 0.1755 | 0.1425 | **−0.0329 ± 0.0120** | −0.0055 ± 0.0057 | +0.0023 ± 0.0024 |
| NO ceilings | A | 561 / 378 | 36 | 0.974 | 0.965 | 0.0250 | 0.0254 | +0.0004 ± 0.0043 | +0.00013 ± 0.00005 | −0.00004 ± 0.00005 |
| NO ceilings | B | 745 / 194 | 20 | 0.974 | 0.964 | 0.0246 | 0.0228 | −0.0019 ± 0.0063 | −0.00051 ± 0.00019 | −0.00009 ± 0.00054 |

Fitted M1 on all weeks: YES (2.412, −4.106, 1.055); NO (−2.953, 3.174, −0.722). These are in `h4_m1_coefs.json` and are used by the prototype.

Reading [J]:
- The state model is worth having for YES legs. It is mechanical: it knows how many yards are still needed and whether the back is getting the ball.
- The box-resistance proxy (M2) and the formation proxy (M3) add nothing that survives both splits. For NO ceilings M2 flips sign between splits (+2.6 SE, then −2.7 SE). That is noise at the 1e-4 scale.
- For NO ceilings, M1 does not beat the pregame rating on average. The high-volume veto cell is the only useful in-play NO signal, and it is weak out of sample.

### 3.4 Sharp steam × box rate [M]

**Is the box rate flowing into the line?** 2023, 335 team-games with both the real `d8z` and open/close lines:

| Pair | r | SE |
|---|---:|---:|
| d8z vs margin move (close − open) | 0.005 | 0.055 |
| d8z vs ITT move | 0.047 | 0.055 |
| d8z vs total move | 0.065 | 0.055 |
| d8z vs opening margin | −0.091 | 0.055 |

140 of 335 team-games moved 1+ point of margin, and 64 moved 2+. The moves are real; they are just unrelated to how often the opposing defence stacks the box.

**Do move direction and box rate interact on rushing legs (2023, box-covered games)?** There were 27 box × move cells over YES floors, NO ceilings and M50. None of them is both large and well-sampled:
- light × with on YES floors: 25 of 25 hit, +15.1 pp;
- heavy × flat on YES floors: −10.9 ± 7.4.

These cells are consistent with chance across 27 looks.

**Does move direction add anything beyond the close? (all legs, 2022 and 2023)**

| Group | Move | 2022: n, d ± SE (pp) | 2023: n, d ± SE (pp) |
|---|---|---|---|
| YES floors | against (≤ −1) | 140, −6.4 ± 3.7 | 120, +2.3 ± 3.2 |
| YES floors | flat | 396, −0.7 ± 2.2 | 333, −0.5 ± 2.2 |
| YES floors | with (≥ +1) | 149, −7.4 ± 4.0 | 126, +6.9 ± 2.8 |
| NO ceilings | against | 663, −1.0 ± 1.2 | 806, +1.1 ± 0.8 |
| NO ceilings | with | 692, +1.4 ± 0.8 | 777, +0.7 ± 0.9 |
| B100 | against | 213, +1.4 ± 2.0 | 229, −1.6 ± 1.6 |
| B100 | flat | 634, +1.1 ± 1.1 | 612, −2.2 ± 0.9 |
| M50 | against | 213, −3.1 ± 3.1 | 229, −3.4 ± 2.7 |

Reading [J]:
- The ratings use the closing spread and total, and once they do, the direction of travel carries no further information. The "with" cell on floors flips from −7.4 to +6.9.
- The 2023 box-subset breakout cell (−7.4 ± 1.8 after a move against) does not survive widening to all 2023 legs. It is a subset artefact.
- This matches CLA-591/597: a stale open costs nothing at NFL move sizes [P]. The danger is an identity change the rating was not built on, not drift.

### 3.5 Injury news: QB change and RB vacancy [M]

**QB change** (listed starter ≠ as-of expected starter; weeks ≥ 3; 2022–26):

| Group | Own QB changed: n, hit vs q, d ± SE | Opponent QB changed: n, d ± SE |
|---|---|---|
| YES floors | 295, 0.847 vs 0.853, −0.6 ± 2.4 | 368, **+3.2 ± 1.9** |
| NO ceilings | 1,954, 0.962 vs 0.969, −0.7 ± 0.8 | 1,889, +0.2 ± 0.6 |
| B100 | 543, 0.092 vs 0.084, +0.8 ± 1.2 | 566, −0.7 ± 1.1 |
| M50 | 543, −0.8 ± 1.8 | 566, 0.0 ± 1.7 |

Reading [J]: unlike receiving breakouts (CLA-597's `BRK_QB_CHANGE`, z −2.9 out of sample [P]), rushing legs are calibrated after a QB change once the close is used. The opponent-QB-change floor cell (+3.2, z 1.7) is a lead at best. Backup-QB teams may run more or face more scoring, but that is not established.

**RB vacancy** (from the T−90 inactive list):

| Group | Fresh vacancy (vacf ≥ 0.10) | Old vacancy only | None |
|---|---|---|---|
| YES floors | 565, 0.881 vs 0.854, **+2.8 ± 1.4** | 392, +2.8 ± 1.7 | 2,311, −0.7 ± 0.9 |
| NO ceilings | 2,377, −0.4 ± 0.6 | 2,292, +1.4 ± 0.4 | 13,185, −0.2 ± 0.3 |
| B100 | 802, +1.6 ± 1.1 | 677, +1.3 ± 1.1 | 3,703, −0.6 ± 0.4 |
| YES floors, 2024–26 only | 320, +2.4 ± 1.9 | — | (no fresh) 1,659, +0.9 ± 1.0 |
| B100, 2024–26 only | 439, +2.4 ± 1.6 | — | 2,560, +0.2 ± 0.5 |

Reading [J]: the CLA-081 model already carries vacancy terms, yet it still slightly under-credits the back who inherits fresh carries. This is a T−90 fact, so the timing rule matters more than the size of the lift. **A rushing leg rated before the inactive list is not final.** As a boost it is shadow only: z 2.0 pooled and 1.3 out of sample, against a model rather than a price.

### 3.6 Real Kalshi rushing legs, December 2026 (through Dec 26) [M]

| Timing | Side | Legs (with ask) | Games | Hit (with ask) | Mean ask | Protected |
|---|---|---:|---:|---:|---:|---:|
| PRE | YES | 24 (17) | 5 | 17/17 | 0.818 | 24 |
| PRE | NO | 15 (15) | 5 | 10/15 = 66.7% | 0.889 | 0 |
| LIVE | YES | 11 (8) | 4 | 7/8 = 87.5% | 0.959 | 7 |
| LIVE | NO | 4 (4) | 4 | 2/4 | 0.773 | 0 |
| UNK | YES | 31 (0) | 10 | 27/31 overall | — | 7 |

Reading [J]: this is too small to test any live rule; four in-play games carry every LIVE leg. The pregame NO shortfall (−22 pp on 15 legs) is CLA-414's NO ceiling 80–89c rung-selection problem [P], not a live or box problem. In-play YES legs were bought at a mean 0.959: the market priced them as nearly cleared, which is consistent with §3.2.

### 3.7 2026 pregame calibration of the rushing ratings (context) [M]

| Rating bin | n | Games | Hit | Mean q |
|---|---:|---:|---:|---:|
| < 0.20 | 336 | 77 | 0.098 | 0.081 |
| 0.20–0.50 | 125 | 68 | 0.304 | 0.324 |
| 0.50–0.80 | 171 | 76 | 0.678 | 0.677 |
| 0.80–0.90 | 117 | 67 | 0.880 | 0.852 |
| 0.90–0.97 | 416 | 79 | **0.918** | 0.938 |
| ≥ 0.97 | 580 | 72 | **0.972** | 0.986 |

Brier vs a base-rate forecast: YES floors 0.1147 vs 0.1206; NO ceilings 0.0465 vs 0.0475; B100 0.0945 vs 0.1055; M50 0.1789 vs 0.2408.

The top two bins are 1.4–2.0 pp overconfident. That is why production prices legs at `min(model, mid)` (CLA-184 [P]). Nothing in the box or live layer fixes it.

---

## 4. What this means for each target

| Target | Box-rate role | Live/sharp role (rushing legs) | Evidence |
|---|---|---|---|
| **Protected star floors** (`*PROT` YES) | None | Rate after the T−90 inactive list. Re-rate on the current line. No in-play YES (G-LIVE-RUSH-1). Existing `*PROT` YES 96c+ ask rule unchanged. | §3.2 (open floors 73.5%), §3.5, CLA-296 [P] |
| **Right-tail breakouts** (100+) | None | Fresh RB vacancy +1.6 to +2.4 pp (shadow). QB change does not hurt rushing breakouts (unlike receiving). | §3.5 |
| **Tail-total / spread boosters** | None (CLA-506 null) | Never set a tail-total rung off the open; read the consensus at placement (CLA-597 [P]). Rushing floor + tail-total NO pairs are independent (+0.008 ± 0.021, CLA-320 [P]). | §3.4 |
| **Dabble 16-leg accuracy** | None | No NFL rushing leg whose team has a 10%+ share RB still pending at the T−90 list. If one leg must go, swap to a different player in another game; never a tighter rung on the same player. Slips stay exactly 16 legs. | §3.5 [J] |
| **Combo multiplier efficiency** | None | In-play YES rushing legs priced near 0.96 add about 1.04× each; they are not worth the slot. Opposing-team rushing floors correlate −0.09 (CLA-320 [P]), so avoid pairing them. | §3.6 |
| **Pre-bet audit** | Log `box8_tag` (inert) | Log line age, sharp age, inactive-list state, injury stamp age, halftime state | §6 |
| **Post-mortem** | Report the box tag only as a check that it stays null | Attribute misses to volume (carries ratio), state at placement, and rung selection (CLA-414) | §3.2, §3.6 |

---

## 5. Integration spec (Devon)

### 5.1 Timeline for NFL game days (all times relative to kickoff, PT clock)

| When | Pull | Source | Action |
|---|---|---|---|
| Tue–Sat, once daily | Featured odds (spreads, totals, h2h) | Odds API | Store as `open`; never rate legs on it |
| Wed–Fri | Injury report designations | ESPN / team reports | Set `team_rb_questionable` for any 10%+ carry-share RB listed Q/D/O |
| From T−3 h, every 15 min | Featured odds + Pinnacle `market_last_update` | Odds API 5M | Staleness gate G2; re-rate when margin moved ≥ 1 point since the last rating |
| Continuous | Injury rows with stamps | ESPN / archive | G1 fresh-stamp BLOCK for 20 minutes, then re-quote |
| T−90 min | Inactive lists | ESPN / team | Set `inactives_ts`, `rb_vacancy_share`, `rb_vacancy_fresh`; **re-rate every rushing leg** |
| T−90 to T−5 | Final rating and placement window for pregame rushing legs | — | `p_used = min(model, mid)` |
| In play | Live tape (`live_state_v1`) | Kalshi / ESPN | G4: no YES rushing; NO ceilings only per §5.3 |

**Credit budget [J].** The featured odds endpoint costs markets × regions per call, by the documented v4 rule as quoted in `research/FREE_ODDS_SOURCES.md:241`. That rule was not checked against live headers in this session. Three markets × two regions = 6 credits per NFL call, which covers every game. 12 calls in the last 3 hours, plus one per day earlier in the week, is under 150 credits per game day: negligible on the 5M plan. This gate needs no player-prop calls.

### 5.2 Staleness checks (G2)

| Check | Threshold | Verdict |
|---|---|---|
| Our featured-odds snapshot age | > 30 min | UNVERIFIED |
| Pinnacle `market_last_update`, last 3 h before kickoff | > 20 min | UNVERIFIED (CLA-591: only 2 of 1,674 closes exceed this, so a breach means a feed fault) |
| Model rated before the current snapshot, with margin moved ≥ 1 | — | HOLD, re-rate |
| Inactive list published, model rated before it (rushing legs) | — | HOLD, re-rate |
| Team RB pending (Q/D/O) and no inactive list yet | — | UNVERIFIED |
| Live tape age | > 60 s | UNVERIFIED (CLA-124 stale-score trap [P]) |

### 5.3 Gates

| Gate | Applies to | Condition | Verdict | Probability change |
|---|---|---|---|---|
| G0 box tag | NFL rushing legs | `d8z` light/mid/heavy or `NO_BOX_SOURCE` | none (tag only) | none |
| G1 news | rushing, passing, receiving, TD legs of the team | RB or QB injury stamp < 20 min old | BLOCK, then re-quote | none |
| G1 inactives | rushing legs | inside T−90 and rating predates the list | HOLD | none |
| G1 vacancy | rushing legs | fresh RB vacancy ≥ 0.10 share | FLAG `VAC_FRESH_SHADOW` | shadow +0.025 only |
| G2 staleness | all NFL legs | §5.2 | UNVERIFIED / HOLD | none |
| G3 steam | all NFL legs | margin move ≥ 1 point since open | informational; must be rated on the current line | none |
| G3 QB alarm | passing / receiving legs | ITT drop ≥ 2.5 and starter unconfirmed | HOLD (CLA-591) | none |
| **G4 live YES** | rushing YES | in play, not yet cleared | **BLOCK (G-LIVE-RUSH-1)** | — |
| G4 live NO | rushing NO ceilings | in play: halftime M1 < 0.95, or carries ≥ 1.25 × expected, or already lost | BLOCK | — |
| G5 structure | all | YES player prop not `*PROT`; `*PROT` YES ask < 0.96; YES ask < 0.85; NCAAB; out-of-scope sport; two legs on one player | BLOCK | — |
| Ticket lint | tickets | rushing YES floors on both teams of one game | FLAG (corr −0.09) | — |
| Dabble lint | slips | not exactly 16 legs | BLOCK | — |
| Rung rule | ceilings | safer rung at its exposure cap | switch player, never a tighter rung | — |

### 5.4 Pseudocode

```
for leg in candidate_legs:
    row = shadow_row(leg)
    row.box8_tag = box_tag(d8z_for(leg.opp_defence))            # inert
    structure_gates(leg)                                          # PROT, 96c, 85c, NCAAB, scope
    p_used = min(leg.model_p, leg.mid)
    if snapshot_age > 30 or (mtk <= 180 and sharp_age > 20): UNVERIFIED
    if leg.model_ts < snapshot_ts and |margin_move| >= 1:        HOLD "re-rate on current line"
    if leg.family == rush:
        if team_rb_questionable and not inactives_ts:             UNVERIFIED
        if inactives_ts and leg.model_ts < inactives_ts:          HOLD "re-rate after inactives"
        if vacancy_fresh >= 0.10:                                 FLAG VAC_FRESH_SHADOW (shadow +0.025)
    if fresh RB/QB stamp < 20 min for leg.team:                   BLOCK "re-quote after 20 min"
    if in_game:
        if tape_age > 60 s:                                       UNVERIFIED
        if leg.family == rush and leg.side == yes and y1 < k:     BLOCK G-LIVE-RUSH-1
        if leg.family == rush and leg.side == no:
            if y1 >= k: BLOCK
            p_half = sigmoid(logit(q_pre) + M1_NO · [1, (k-y1)/k, ln((c1+1)/(vol4/2+1))])
            if c1/(vol4/2+0.5) >= 1.25 or p_half < 0.95:          BLOCK
    write row (never edits the pool or ticket)
```

The full prototype is `CLA-599_scripts/box_rate_live_gate.py`. It is not executed; the seven unit tests to write first are listed at the bottom of that file.

---

## 6. Shadow-output schema (`cla599.box_live.v1`, one JSON row per leg per evaluation)

| Field | Type | Meaning |
|---|---|---|
| `run_ts_utc`, `leg_id`, `ticker`, `side`, `family`, `player_id`, `team`, `event_id`, `kickoff_utc`, `minutes_to_kick` | str/float | identity and timing |
| `is_prot`, `ask`, `mid`, `model_p`, `p_used`, `rung` | bool/float | price and rating; `p_used = min(model_p, mid)` |
| `box8_d8z`, `box8_tag` | float/str | inert box tag: `NO_BOX_SOURCE`, `BOX8_DEF_LIGHT` (≤ −0.45), `BOX8_DEF_MID`, `BOX8_DEF_HEAVY` (≥ 0.45) |
| `rb_vacancy_share`, `rb_vacancy_fresh`, `rated_after_inactives`, `team_rb_questionable` | float/bool | T−90 identity state |
| `injury_event`, `injury_age_min` | str/float | newest RB/QB stamp for the team |
| `margin_open`, `margin_now`, `margin_move`, `itt_move`, `total_move` | float | steam, from the team's perspective |
| `snapshot_age_min`, `sharp_age_min`, `n_books` | float/int | staleness |
| `in_game`, `period`, `tape_age_s`, `y1`, `c1`, `vol4`, `need`, `lc`, `p_half`, `cr` | mixed | live state and halftime model |
| `verdict`, `reasons`, `shadow_p_adj`, `would_change_ticket` | str/list/float/bool | outcome |

Post-game, a grader appends `y` (hit), `x` (yards), `c2` and `y2`. That lets each gate be scored against its leg's result and the ask.

---

## 7. Promotion criteria

Nothing is promoted by this brief. Each rule needs **all** of the following:

1. Blaine has seen it and said yes.
2. A pre-registered forward shadow on games after the sealed holdout (Dec 27, 2026+) reaches t ≥ 3.0.
3. The rule is counted in the multiple-testing ledger.
4. It passes a paper test on single contracts first.

| Rule | Status | Forward bar |
|---|---|---|
| G0 box tag | inert | Only if a 2026 box source appears: Brier improvement vs `min(model, mid)` at t ≥ 3 on 85%+ legs. Six briefs say do not expect it. |
| G-LIVE-RUSH-1 (no in-play YES rushing) | shadow → candidate | 40+ in-play YES rushing legs with asks over 8+ games. Hit rate below the mean ask by ≥ 5 pp at clustered t ≤ −3, or Blaine adopts it as variance policy. |
| G4 live NO (M1 ≥ 0.95, volume veto) | shadow | 100+ in-play NO legs; the vetoed group hits ≥ 5 pp below its asks (t ≤ −3) and the passed group is at or above its asks |
| G1 inactives re-rate | operational | Promote when the shadow shows rushing ratings at placement postdate the inactive list on ≥ 95% of legs; no hit-rate test needed |
| G1 fresh-stamp BLOCK | operational (CLA-114) | Already consistent with the standing re-quote practice |
| VAC_FRESH_SHADOW boost | shadow | Fresh-vacancy YES floors beat their **asks** (not the model) by ≥ 2 pp at t ≥ 3 over a forward season |
| G2 staleness | operational | UNVERIFIED rate < 5% of NFL legs on normal days |

**Paper-test design.** Single-contract shadow on every NFL rushing leg the pool offers, in both arms (pass and veto). Grade against settlement, compare with the ask at evaluation time, and cluster by game. Keep Week 18 of 2026 and the 2026 playoffs untouched as the final holdout. Count each tested version in the ledger.

---

## 8. Red team (Maya)

1. **The halftime "edge" is accounting, not alpha.** M1 beats the pregame rating because it knows how many yards are already in. The market also knows: in-play YES rushing legs were bought at a mean 0.959. The question that matters is whether M1 beats the **in-play ask**, and there are 12 in-play rushing legs with asks across 4 games. Fix: G4 is a veto, not a buy signal, and its promotion bar is against the ask.
2. **Text yards are noisy.** Halftime yards come from ESPN play text, which matches the box exactly on only 60% of rusher-games. Live, the Kalshi or official feed should be the state source. The model coefficients may shift a little on cleaner state.
3. **The 2023 box subset was small, and once it lied.** The one z −4.1 cell disappeared on the full season. That is exactly the "sample-size illusion" pattern. Any future box-rate finding must be re-run on all legs, not the box-covered subset.
4. **The QB-change flag is ex post.** `ok` uses the listed starter. In live use that comes from the inactive list (T−90), so the timing is fine, but the archive cannot show *when* it became known.
5. **Vacancy lift vs the model, not the price.** +2.8 pp against CLA-081 `p2` may already be in the Kalshi ask: the market reacts to inactives too (CLA-114 [P]). It must be tested against the ask before any shift.
6. **Multiple testing.** About 170 looks (8 persistence correlations, 36 halftime cells, 12 walk-forward contrasts, 4 steam correlations, 39 move × box cells, 24 move-by-season cells, 16 QB cells, 20 vacancy cells, 12 week-split cells). At Bonferroni α 0.05 the bar is |z| ≥ 3.6, and only the mechanical M1 result comes close.
7. **No real-price NFL box test exists.** There is no 2026 box count, the 2026 real rushing panel is 85 legs, and the Odds API archive ends in early 2024. Every box conclusion rests on model-rated legs from 2023–2025.
8. **Week-centred box rate is still a team-tendency proxy.** It is not the box faced on each carry, which is what NGS's player rate measures. A per-carry box effect could exist and stay invisible here. It would still have to show up in yards to matter for a leg, and CLA-225/320 found it does not at 85%+.

---

## 9. EE² expansion and cross-sport analogues

- **Horizontal (six core sports).** The defensive-commitment family is closed in NHL (blocks: CLA-150/240/335/429), NBA (paint and zone: CLA-142/143), NCAAB (CLA-143/162) and NFL totals (CLA-506) [P]. NCAAF has no box count; ESPN tags Shotgun on about 40,000 plays and under-centre only once, so a formation proxy is possible but this brief shows formation does not predict efficiency in the NFL. MLB defensive alignment exists only in a one-day Statcast sample. Periods: the halftime split here is the 1H/2H case; 1Q is untested and would have smaller samples. All formats share the same G4 rule: Kalshi `*PROT` ladders at 50×–1000× and Dabble 16s.
- **Vertical.** The data layer needs a cleaner live state source than ESPN text. Simulation: M1 is a two-feature state model; a carries-hazard simulator is the natural next step. The calibration, pricing, portfolio, cash-out and audit layers are unchanged: `min(model, mid)`, cash-out stays locked OFF, and the shadow row feeds the post-mortem.
- **Mirror.** The mirror of "stuffed back keeps getting stuffed" is "efficient back keeps breaking runs". Both are null (YPC r 0.08–0.09). The volume mirror is real: high first-half volume lifts breakouts (+18 pp alive cell) and sinks NO ceilings (−10.4 pp).
- **Second-order book reaction.** Kalshi in-play rushing asks near 0.96 suggest the in-play state is already priced. Books cannot adapt to a box signal the market already ignores, and nothing here relies on a lag except the 10–20 minute injury repricing (CLA-114), which the G1 BLOCK protects against rather than exploits.
- **Self-compounding automation.** The shadow row (§6) plus a post-game grader gives a zero-Grok loop. Each Sunday appends graded rows, and the promotion checks in §7 can be run by any Claude, Freebuff or DAEX worker without new data sources.

---

## 10. Open exploration (Sora)

These bullets are logged here only, because this brief allows writing the report alone; they are proposed for `research/alpha_scanner/EXPLORATION_LOG.md`.

- **Dead end:** run efficiency does not persist within an NFL game (r 0.08–0.09), so no "the defence has figured him out" signal exists for live rushing legs.
- **Hypothesis for Maya:** first-half carries share (volume) is the only live rushing signal. A carries-hazard simulator (per-drive carry probability by score margin and clock) should price in-play rushing NO ceilings better than the offset logit. Test it against in-play asks once 100+ legs exist.
- **Hypothesis for Maya:** an opponent QB change lifts rushing floors +3.2 pp (z 1.7). The mechanism to check is whether backup-QB opponents yield longer leads and so more clock-killing carries. Test against the ask on 2027 data.
- **Note:** the ESPN `(Shotgun)` tag persists half to half (r 0.56) and could identify teams whose second-half rushing volume depends on game script. That is a structure feature for same-game correlation, not a leg probability.
- **Dead end confirmed:** the box rate is uncorrelated with sharp line moves (r ≤ 0.07). It is neither priced nor moved toward, and it is not predictive.

---

## 11. Multiple-testing ledger entry

| Field | Value |
|---|---|
| Brief | CLA-599 (NFL-09 × live/sharp) |
| Versions tested | halftime M1/M2/M3 × 2 sides × 2 splits (12); 36 halftime cells; 12 volume-split cells; 4 box-steam correlations; 39 box × move cells; 24 move-by-season cells; 16 QB cells; 20 vacancy cells; 8 persistence correlations |
| Approximate looks | about 170 |
| Promoted | none |
| Shadow candidates | G-LIVE-RUSH-1; G4 live NO veto; VAC_FRESH_SHADOW |
| Holdout | Dec 27, 2026+ sealed; 2026 Week 18 and playoffs reserved for forward tests |

## 12. Files

- Report: `research/claude_architect/reports/cla-599_live_and_sharp_market_integration_8_defender_box_rate.md`
- Scripts and extracts: `research/claude_architect/reports/CLA-599_scripts/`, with `README.md` (programs as run, traps), `rush_plays_pre27.jsonl`, `ph.jsonl`, `ht_legs.jsonl`, `ht_rows.jsonl`, `h1_cells.json`, `h2_walkforward.json`, `h3_volume_split.json`, `h4_m1_coefs.json`, `steam_legs23.jsonl`, `s1_steam_box.json`, `steam_legs2223.jsonl`, `s2_move_by_season.json`, `i1_qb_change.json`, `i2_vacancy.json`, `box_rate_live_gate.py` (not executed).

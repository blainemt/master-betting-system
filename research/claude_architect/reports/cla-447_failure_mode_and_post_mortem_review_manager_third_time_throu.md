# CLA-447 — Failure-mode and post-mortem review: manager third-time-through quick-hook index (MLB-04)

Claude Architect, Worker 8. Written 2026-12-27, 22:30–23:10 PT. Research only. No bets, no RFQs, no production edits, no SQLite database opened, no daemon touched, no commit. Personas: **Devon** built the panels, **Maya** red-teamed each result (her notes are marked **Maya:**).

Scripts, extracts and result files: `research/claude_architect/reports/CLA-447_scripts/` (see its `README.md`). Every number below came from an inline `jq` pass over JSONL extracts on disk. `python3` is refused in this runner, so `cla447_hook_postmortem.py` is a port that has **not been run**.

---

## 0. Bottom line

1. **Our placed tickets have no exposure to this failure mode.** Across every placed-ticket ledger, MLB shows up once: Kalshi combo `S20262329A4453E6` on 2026-09-23, nine `KXMLBGAME` moneylines with 3 misses. The legs were backfilled from Kalshi public history with no model fields, so no miss can be traced to a starter's exit. `research/loss_autopsy/legs_all.jsonl` (Dec 1–25) has 0 MLB legs and `research/forward_tracker/results.jsonl` has 0. No placed ticket has ever carried an MLB pitcher prop. The MLB season is over, so this review is about getting ready for 2027, not about recovering losses.
2. **The graded-leg evidence is the 2026 Kalshi pitcher-strikeout ladder.** That is 4,423 starter-games, each joined to its actual batters faced and pitch count. On the safest 90c+ YES strikeout floor for each starter (2,037 legs, 92.05% hit against a 91.48% mid):
   - 47 of the 162 misses (29%) came from starts that ended before the third time through the order (batters faced ≤ 18).
   - Those short starts are only 11.6% of the legs, and they hit 80.1%.
   - **14 misses were very early exits** (≤ 9 batters, 9 to 49 pitches) by pitchers with normal prior workloads. These look like injuries, ejections or weather. They cannot be predicted before the game.
   - **33 misses were quick hooks** (10 to 18 batters, under 85 pitches).
3. **The pitcher's own leash is real and fully priced.** His shrunk prior batters faced separates short-start rates of 18.3% and 5.1% between the bottom and top thirds. Floor results against the mid are flat across those thirds (+0.21, +0.68, −0.00 pts). The Kalshi mid already knows who gets pulled early. **This rules out a pitcher-leash veto.**
4. **The team ("manager") quick-hook index is weak and mostly priced.**
   - It moves realized short-start rates only from 10.8% to 14.8% across its thirds.
   - Its season-half stability is low: r = 0.26 for quick-hook rate over 27 team labels (catalog gate G0 fails).
   - Quick-hook-team floors run exactly at the mid (+0.05 pts, n 508), so **there is no floor veto**.
   - A linear logit shift in a monthly walk-forward makes floor Brier *worse* (z −2.5) and leaves ceiling Brier flat (z +0.4).
5. **One coherent lead is left: the long-leash cell (team index in its bottom third), with matching signs on both sides.**
   - NO strikeout ceilings ran **−2.52 pts** against the mid (946 legs, z −2.81).
   - YES floors ran **+2.72** (512 legs, z 2.42).
   - The sign is the same in both season halves, but most of the size is in July–September.
   - With strict walk-forward cut points and a shrunk haircut it drops to z **1.48** (ceilings) and **2.33** (floors).
   - It fails the 12-cell multiple-testing bar (|z| ≥ 2.87) and the promotion bar (forward t ≥ 3).
   - **Status: shadow only.**
6. **The Kalshi construction rules leave almost nothing to act on.**
   - NO player ceilings are banned on live tickets ("no player NO ceiling traps").
   - YES player props must be `*PROT` at 96c+, and no MLB Protected strikeout series has been verified on disk.
   - At 96c+ (184 floors), the long-leash cell goes the *other* way (−1.41 pts, n 43).
   - So for Kalshi, the quick-hook family adds no fix before 2027. It is at most a tie-break and a log-only tag.
   - The only plausible use is Dabble pitcher-strikeout legs: avoid K unders on long-leash teams. That use needs 2027 forward confirmation first.
7. **September is a structural blind spot, worth a shadow tag.** Short starts doubled to 21.4% (other months 8.0–13.8%), and floors ran −2.39 pts against the mid (n 284, z −1.36). That is not significant from one season, but it is pre-bet observable (it is the calendar) and has a mechanism (expanded rosters, playoff management).

**Verdict:** no promotion. Two shadow tags (`MLB_HOOK_LONG_LEASH`, `MLB_SEPT_HOOK`) plus the existing leash rules, with forward gates on the 2027 season, which stays untouched as the holdout. 2026 is now spent as evidence for MLB-04 (this is the fourth brief on it: CLA-031, CLA-070, CLA-168, CLA-447).

---

## 1. Scope and data

| Source | What it gives | Rows used |
|---|---|---|
| `data/real_kalshi_combos.jsonl` (`row_type: leg_grades`) | Placed Kalshi tickets with graded legs | 1 MLB ticket, 9 legs |
| `research/loss_autopsy/legs_all.jsonl` | Placed ticket-legs, Dec 1–25 | 0 MLB legs |
| `research/forward_tracker/results.jsonl` | Tracked legs | 0 MLB legs |
| `research/claude_architect/reports/CLA-351_scripts/starters351.jsonl` | 2026 Kalshi strikeout ladder, one row per starter-game: safest and tightest 90c+ YES floor and NO ceiling, pre-game ask and mid, result | 4,423 starter-games, 273 starters, 184 dates (Mar 25 – Sep 27) |
| `research/claude_architect/reports/CLA-255_scripts/pg_2026.jsonl` | Statcast pitcher-game totals: pitches, PA (= batters faced), K, BB, xwOBA | 20,800 pitcher-games |

Scope: MLB only. The quick-hook index is a baseball concept, and the other core sports have no third-time-through analogue worth forcing. No soccer, tennis or UFC.

**Join check:** every starter row matched a pitcher-game (0 missing). Realized K ≥ rung reproduces the stored floor outcome on all 2,037 safe floors, and K < rung reproduces the ceiling outcome on all 3,944 safe ceilings.

**Holdout:** nothing from Dec 27, 2026 onward was opened. The 2027 MLB season is the untouched holdout.

### 1.1 Team labels (there is no manager table on disk)

The pitcher-game extract has no team field. I inferred team labels from bullpen co-appearance (`team_cluster_try3.json`):

- For each starter with at least 6 labelled starts, his "teammate relievers" are the pitchers who appeared in at least 40% of his starts (and at least 3).
- Labels are the connected components of the starter–reliever graph.

| Version | Threshold | Labels | Same-game conflicts (both starters given the same label) | Starts labelled |
|---|---|---|---|---|
| try1 | top-6 relievers, ≥ 3 co-appearances | 12 (one of 174 starters) | 1,137 / 2,044 | — |
| try2 | ≥ 30% of starts, n ≥ 8 | 28 (three oversized, 15–23) | 37 / 2,044 | 4,088 |
| **try3 (used)** | **≥ 40% of starts, n ≥ 6** | **38 (some teams split, max 8 starters)** | **3 / 2,044** | **3,402 (77%)** |

**Maya:**
- Splitting a team only adds shrinkage. Merging teams would blend two managers. That is why try3 was chosen.
- The labels use full-season co-appearance. That is an identity look-ahead (who is on which roster), but it carries no strikeout or exit outcome.
- Unlabelled starts get index 0, which is the league prior.
- "Manager" here means "team label". Mid-season trades and manager changes are not modelled.

---

## 2. Feature definitions (as-of, strictly before the slate date)

Computed in `f447.jsonl` by a date-ordered `reduce`. A day's rows read the state built from earlier days only; the state is updated after the day.

| Feature | Definition |
|---|---|
| `pa` | Batters faced by the starter (Statcast PA count) |
| `np` | Pitches thrown by the starter |
| Exit class | `OPENER` pa ≤ 9; `QUICK_HOOK` 10 ≤ pa ≤ 18 and np < 85; `PITCH_CAP` pa ≤ 18 and np ≥ 85; `TTO3_REACHED` pa ≥ 19 |
| `sh` (realized) | 1 if pa ≤ 18 (did not start the third time through) |
| `qhr` (realized) | 1 if the exit class is `QUICK_HOOK` |
| League priors `lq`, `lr`, `lp` | Running league quick-hook rate, short rate and mean pa over prior starts with pa ≥ 10, each blended with 100 pseudo-starts at 0.12 / 0.15 / 22 |
| `tq` (team quick-hook index) | (team quick hooks + 15·`lq`) / (team starts + 15) − `lq`, over the label's prior starts with pa ≥ 10 |
| `tr` | Same as `tq` with the short-start flag (pa ≤ 18) |
| `ppa` (pitcher leash) | (pitcher Σpa + 5·`lp`) / (pitcher starts + 5) − `lp` |
| `pr` | Pitcher shrunk short-start rate minus `lr` |
| `tn`, `pn` | Prior labelled starts for the team and for the pitcher |

Cells used below (thirds of the as-of distribution when `tn` ≥ 10): `tq` ≤ −0.020 is **L (long leash)** and `tq` ≥ +0.0084 is **H (quick hook)**. For `ppa`, the cuts are −0.228 and +0.544. The section 5 walk-forward recomputes the cut points from training months only.

The catalog definition (`research/discovery/niche_micro_stats_catalog.md:100`) also controls for score, baserunners and opener use. The game-state part **was not built**: the readable extract has no inning, score or base state. This index is the unconditional version.

---

## 3. Failure decomposition: why the strikeout legs missed

Source: `res_a_decomp.json`.

### 3.1 League workload by month (all 4,423 starts)

| Month | Starts | Short (pa ≤ 18) % | Quick-hook % | Mean pa |
|---|---|---|---|---|
| Mar | 144 | 12.5 | 10.4 | 20.9 |
| Apr | 723 | 9.3 | 7.2 | 22.6 |
| May | 762 | 9.8 | 7.7 | 22.7 |
| Jun | 712 | 9.6 | 7.9 | 22.8 |
| Jul | 665 | 13.8 | 11.1 | 22.3 |
| Aug | 771 | 12.6 | 9.3 | 22.4 |
| **Sep** | **646** | **21.4** | **17.3** | **21.3** |

Season mix: OPENER 1.4%, QUICK_HOOK 9.9%, PITCH_CAP 1.2%, TTO3_REACHED 87.5%.

### 3.2 Safest 90c+ YES strikeout floor per starter (2,037 legs)

| Exit class | Legs | Hits | Hit % | Mean mid | Excess vs mid | Share of all misses |
|---|---|---|---|---|---|---|
| OPENER (≤ 9 batters) | 24 | 10 | 41.67 | 91.12 | −49.5 | 14 / 162 = 8.6% |
| QUICK_HOOK | 190 | 157 | 82.63 | 91.37 | −8.7 | 33 / 162 = 20.4% |
| PITCH_CAP | 22 | 22 | 100 | 92.11 | +7.9 | 0 |
| TTO3_REACHED | 1,801 | 1,686 | 93.61 | 91.49 | +2.1 | 115 / 162 = 71.0% |
| **All** | **2,037** | **1,875** | **92.05** | **91.48** | **+0.57 (z 0.93)** | 162 |

### 3.3 Safest 90c+ NO strikeout ceiling per starter (3,944 legs)

| Exit class | Legs | NO hits | Hit % | Mean NO mid | Busts |
|---|---|---|---|---|---|
| OPENER | 56 | 56 | 100 | 94.23 | 0 |
| QUICK_HOOK | 386 | 380 | 98.45 | 93.91 | 6 |
| PITCH_CAP | 52 | 51 | 98.08 | 94.34 | 1 |
| TTO3_REACHED | 3,450 | 3,194 | 92.58 | 94.00 | 256 |
| **All** | **3,944** | **3,681** | **93.33** | **94.00** | **263 (−0.67, z −1.73)** |

How to read this:
- An early exit is the floor's failure mode and the ceiling's protection. 97% of ceiling busts (256 of 263) came on starts that reached the third time through.
- The right-tail strikeout breakout that busts a NO ceiling is a long-leash event.

### 3.4 The early exits are not forecastable

The 24 OPENER-class floor legs were spread across months: 3, 2, 3, 4, 5 and 7 (Apr–Sep). 23 had at least 3 prior starts, with a mean prior leash of −0.20 batters against the league, which is normal. Pitch counts were 9, 12, 19, 19, 19, 23, … 49.

These are injury, ejection or weather exits of normal starters. The market priced them at a 91c mid, and no pre-bet field on disk flags them.

**Fix: none beyond the rules already in place.** Hold one leg per starter, cap exposure per game and per starter, and do not stack nested rungs on the same starter.

---

## 4. Does the hook index foresee exits, and does the mid already price it?

### 4.1 Predictive validity for realized exits (`res_b_index_validity.json`)

| Index (third) | n | Realized short % | Realized quick-hook % | Mean pa |
|---|---|---|---|---|
| Team `tq` H (quick hook) | 1,007 | 14.8 | 12.3 | 21.92 |
| Team `tq` M | 1,009 | 13.1 | 10.1 | 22.22 |
| Team `tq` L (long leash) | 1,006 | 10.8 | 8.7 | 22.83 |
| Pitcher `ppa` L (short leash) | 1,073 | 18.2 | 14.9 | 21.62 |
| Pitcher `ppa` M | 1,073 | 10.9 | 7.8 | 22.56 |
| Pitcher `ppa` H (long leash) | 1,075 | 6.0 | 5.1 | 23.68 |

The pitcher's own leash is about three times as informative as the team label. The team spread of +4 pts also partly reflects which pitchers a team has.

**Gate G0 (stability of the team index, H1 = before Jul 1 vs H2), 27 labels with ≥ 20 starts in each half:**
- quick-hook rate r = **0.26**
- short-start rate r = **0.17**
- mean pa r = 0.51 (mean pa mostly reflects pitcher quality)

The CLA-168 design asked for G0 ≥ 0.4 before any further work. **G0 fails.**

### 4.2 Against the Kalshi mid (`res_c_vs_mid.json`)

Excess is hit rate minus mean mid, in percentage points. The z statistic is date-clustered: Σ(y − mid) / √Σ_dates(Σ(y − mid))².

**Floors (safest YES, 90c+)**

| Cell | n | Hit % | Mid | Ask | Excess | z |
|---|---|---|---|---|---|---|
| `tq` H (quick hook) | 508 | 91.54 | 91.49 | 92.66 | +0.05 | 0.04 |
| `tq` M | 493 | 91.28 | 91.42 | 92.57 | −0.14 | −0.11 |
| **`tq` L (long leash)** | **512** | **94.14** | **91.42** | **92.58** | **+2.72** | **2.42** |
| `ppa` L (short leash, 18.3% short) | 518 | 91.70 | 91.49 | 92.58 | +0.21 | 0.18 |
| `ppa` M (10.2% short) | 576 | 92.19 | 91.51 | 92.66 | +0.68 | 0.61 |
| `ppa` H (long leash, 5.1% short) | 593 | 91.57 | 91.57 | 92.70 | −0.00 | −0.00 |

**Ceilings (safest NO, 90c+)**

| Cell | n | Hit % | NO mid | NO ask | Excess | z |
|---|---|---|---|---|---|---|
| `tq` H (quick hook) | 921 | 95.22 | 93.99 | 94.97 | +1.23 | 1.88 |
| `tq` M | 924 | 93.61 | 94.00 | 94.95 | −0.39 | −0.50 |
| **`tq` L (long leash)** | **946** | **91.44** | **93.96** | **94.92** | **−2.52** | **−2.81** |
| `ppa` L | 988 | 92.61 | 93.89 | 94.80 | −1.27 | −1.50 |
| `ppa` M | 996 | 94.58 | 94.04 | 94.98 | +0.54 | 0.73 |
| `ppa` H | 1,009 | 92.96 | 93.89 | 94.81 | −0.93 | −1.18 |

**Mechanism check (ceilings, by `tq` third):** mean realized pa is 22.99 / 22.65 (L, halves) against 22.27 / 21.54 (H), and mean K is 5.10 / 5.47 (L) against 4.66 / 4.64 (H). Long-leash teams' starters face about one more batter and strike out about 0.5–0.8 more, at the same mid.

**Maya:**
1. The cell cut points above come from the full season. Section 5 fixes that.
2. This is 12 cells (2 indices × 2 leg sides × 3 thirds). The 5% Bonferroni bar is |z| ≥ 2.87, and the best cell is −2.81.
3. The floor L and ceiling L cells come from the same starts. They are one mechanism, not two confirmations.
4. The team label partly stands in for rotation quality. Long-leash teams are teams whose starters are good enough to stay in. The mid prices the individual pitcher's K rate, but maybe not how deep he goes.
5. The quick-hook floor cell (H), which is the one the catalog wanted as a "Blow-Up Veto", is exactly at the mid. **There is no floor veto.**

### 4.3 Season halves (`res_e_halves_g0_veto.json`, `tn` ≥ 10)

| Cell | Jan–Jun n | Excess | z | Jul–Sep n | Excess | z |
|---|---|---|---|---|---|---|
| Ceiling `tq` L | 489 | −0.82 | −0.77 | 457 | **−4.33** | **−2.97** |
| Ceiling `tq` H | 436 | +1.19 | 1.24 | 485 | +1.26 | 1.42 |
| Floor `tq` L | 247 | +1.38 | 0.75 | 265 | **+3.98** | **2.97** |
| Floor `tq` H | 213 | −0.04 | −0.02 | 295 | +0.11 | 0.06 |

The sign is stable but the size is not: most of the effect is in the second half, when the index has more starts behind it and when September hooks spike.

---

## 5. Walk-forward (chronological, information before each month only)

### 5.1 Linear logit shift (`res_d_walkforward.json`)

The model is logit p = logit(mid) + b·(`tq` / 0.02). b is fitted by Newton's method on all months before the test month.

The April fold is excluded from the totals: it had 11 training floors and 63 training ceilings, b exploded (−57.6 and +1.74), and it would dominate the sum. May–September totals:

| Side | Test legs | Brier (mid) | Brier change per leg | z (date-clustered) | Fitted b by month |
|---|---|---|---|---|---|
| Floors | 1,839 | 0.0590–0.0974 | −0.00021 (worse) | **−2.53** | 0.074, −0.083, −0.020, −0.059, −0.013 |
| Ceilings | 3,296 | 0.0540–0.0675 | +0.00002 | 0.38 | 0.038, 0.111, 0.039, 0.022, 0.064 |

Full-season b: floors −0.043 and ceilings +0.074 per 0.02 of `tq`. The signs match the mechanism but the size is tiny. **A linear index adds nothing over the mid.**

### 5.2 Cell haircut with as-of cut points (`res_f_cell_walkforward.json`)

For each test month:
- the cut point is the 33rd (L) or 67th (H) percentile of training-month `tq`;
- the haircut is h = Σ_train-cell(y − mid) / (n_train-cell + 200);
- p = mid + h inside the cell, and p = mid elsewhere.

| Cell | In-cell test legs | Monthly test excess (May…Sep, pts) | Brier gain per in-cell leg | z |
|---|---|---|---|---|
| Ceiling L (long leash) | 796 | −4.15, +1.24, −3.11, −5.23, −6.35 | +0.00033 | **1.48** |
| Ceiling H (quick hook) | 822 | +0.42, +2.44, −0.07, +1.81, +2.45 | +0.00010 | 1.44 |
| Floor L (long leash) | 451 | +1.61, +2.30, +4.11, +1.42, +7.20 | +0.00045 | **2.33** |

The out-of-sample direction holds in 4 of 5 months for ceiling L and 5 of 5 for floor L. Neither reaches t ≥ 3.

---

## 6. Two-sided counterfactuals (missed legs vs passed winners)

These replays use the in-sample cells (section 4 cut points), so they are an upper bound.

| Rule | Legs dropped | Misses or busts avoided | Winners passed | Kept hit % | Baseline hit % |
|---|---|---|---|---|---|
| R1: veto quick-hook-team floors (`tq` ≥ +0.0084) | 508 | 43 | 465 | 92.74 | 92.33 |
| R2: veto long-leash-team NO ceilings (`tq` ≤ −0.020) | 946 | 81 | 865 | 94.42 | 93.41 |
| R3: veto short-leash-pitcher floors (`ppa` ≤ −0.228; base = 1,687 legs with `pn` ≥ 5) | 518 | 43 | 475 | 91.87 | 91.82 |
| R4: veto every floor in September | 284 | 31 | 253 | 92.53 | 92.05 |

How to read this:
- R1 and R3 trade about 11 winners for every miss avoided, at prices the mid already got right. **Reject both.**
- R2 is the only rule with a real lift (+1.0 pt kept). It removes a third of the ceiling supply, and NO ceilings are already banned on live Kalshi tickets.
- R4 shows September cost about 2.4 pts on floors. As a veto, it throws away 253 winners to avoid 31 misses. A September haircut or ranking tag is the better tool than a veto.

**Parlay effect, if the R2 cell were real (in-sample, before fees):** a 4-leg NO-ceiling block at about 95c asks costs about $4.07 per $5 of payout, so a $5 stake buys about $6.15 of payout.

| 4-leg block drawn from | All 4 hit | Expected payout on a $5 stake |
|---|---|---|
| L (long leash) | 0.9144⁴ = 69.9% | $4.30 |
| H (quick hook) | 0.9522⁴ = 82.2% | $5.05 |

The mids in the two cells are the same, so this would be pure multiplier efficiency. It stays hypothetical until 2027 forward data confirms it.

### 6.1 Protected floors at 96c+ (the only YES floors a Kalshi ticket may use) (`res_g_f96_tight.json`)

- 184 one-per-starter floors at 96c+: 95.11% hit against a 94.50% mid.
- 9 misses, 4 of them on short starts.
- By `tq` third: H +0.80 (n 42), M +0.40 (n 40), **L −1.41 (n 43)**. The long-leash pattern does not carry into the Protected price band, and the samples are too small to read anyway.
- No MLB `*PROT` strikeout series has been verified on disk (CLA-351). **Under the standing order, MLB YES pitcher props are not eligible for live Kalshi tickets until a `*PROT` market exists.**

### 6.2 The one placed MLB ticket

Kalshi combo `S20262329A4453E6`, 2026-09-23, 9 moneylines:
- Hits: MIL, NYY, BOS, ATL, AZ and SEA.
- Misses: CHC (vs MIA), LAA (at ATH) and LAD (vs SD). The ticket lost.

The legs were backfilled from Kalshi public history (`legs_from: kalshi_public_historical`, model fields null). My team labels are anonymous, so the games cannot be matched to starter exits, and the extract has no inning-by-inning bullpen data. **Not attributable.** Worth noting: September moneyline favourites face the month's doubled hook rate, which shifts game outcomes onto bullpens. That is untested.

---

## 7. Fixes that would have raised hit rates (ranked)

| # | Fix | Evidence | Status |
|---|---|---|---|
| 1 | **Keep the existing Protected 96c+ rule and the one-leg-per-starter cap for MLB.** Early exits (8.6% of floor misses) cannot be forecast; cap the damage per starter and per game. | §3.4; CLA-351 (opposing starters independent, residual correlation +0.015) | Already in rules |
| 2 | **Do not veto on the pitcher's leash or on a quick-hook team.** The mid prices both: pitcher leash 18% vs 5% short-start rate with flat excess; quick-hook-team floors +0.05. | §4.2, §6 R1 and R3 | Rejected |
| 3 | **Shadow tag `MLB_HOOK_LONG_LEASH`:** as-of `tq` in the bottom third of training. If confirmed, prefer K overs and avoid K unders/NO ceilings on these starters (Dabble only; Kalshi NO ceilings are banned). | §4.2–5.2: in-sample −2.5 / +2.7, walk-forward z 1.48 / 2.33 | Shadow, log only |
| 4 | **Shadow tag `MLB_SEPT_HOOK`:** slate date in September. A floor haircut of `min(0, shrunk prior-September excess)` is a candidate once a second season exists. | §3.1, §6 R4: short rate 21.4%, floor excess −2.39 (z −1.36) | Shadow, log only |
| 5 | **Dabble 16-leg: an MLB strikeout leg must clear `mid ≥ 0.93` and its tag must not be `LONG_LEASH` on an under.** This is an accuracy guard, not EV. | CLA-351 Dabble top-mid; §4.2 | Proposed, needs 2027 forward |
| 6 | **Pre-bet audit field:** record `exit_class` and `pa` for every graded MLB pitcher leg, so the post-mortem can split hook-caused misses from Ks-per-batter misses. | §3 | Spec (schema below) |

No fix here changes any live rule before 2027 opening day.

---

## 8. Shadow-output schema `cla447.mlb_hook.leg.v1`

One row per candidate MLB pitcher strikeout leg, written pre-game and graded after.

```json
{
  "schema_version": "cla447.mlb_hook.leg.v1",
  "mode": "shadow",
  "generated_at_utc": "2027-04-02T17:00:00Z",
  "slate_date": "2027-04-02",
  "game_pk": 0,
  "pitcher_id": 0,
  "team_label": "string|null",
  "leg_kind": "K_FLOOR_YES|K_CEIL_NO",
  "rung": 4,
  "ask": 0.95,
  "mid": 0.94,
  "is_prot": false,
  "asof_team_starts": 37,
  "tq": -0.024,
  "tq_cut_lo": -0.021,
  "tq_cut_hi": 0.008,
  "tq_cell": "L|M|H|NA",
  "ppa": 0.31,
  "pitcher_starts": 9,
  "sept_flag": false,
  "tags": ["MLB_HOOK_LONG_LEASH"],
  "action": "none",
  "graded": {"y": null, "pa": null, "np": null, "k": null, "exit_class": null}
}
```

`action` is always `"none"` in shadow mode. Tags never change selection, price or stake.

## 9. Prototype pseudocode (as-of index and tags)

```
state = {team: {}, pitcher: {}, league: {n, qh, short, pa}}
for date in sorted(slate_dates):
    lq = (L.qh + 100*0.12) / (L.n + 100); lr = ...; lp = ...
    for leg in candidate_legs(date):
        T = state.team.get(label(leg.pitcher)); P = state.pitcher.get(leg.pitcher)
        tq  = (T.qh + 15*lq)/(T.n + 15) - lq        if label and T.n >= 10 else NA
        ppa = (P.pa + 5*lp)/(P.n + 5) - lp
        cuts = percentiles(tq of all starts before date, [0.333, 0.667])
        tags = []
        if tq != NA and tq <= cuts.lo: tags += ["MLB_HOOK_LONG_LEASH"]
        if month(date) == 9:            tags += ["MLB_SEPT_HOOK"]
        emit shadow row (action = "none")
    for start in final_boxes(date) with pa >= 10:
        update team/pitcher/league with qh = (pa <= 18 and np < 85), short = (pa <= 18), pa
```

A Python port is in `CLA-447_scripts/cla447_hook_postmortem.py` (**not run**: `python3` is refused in this runner). It reads the same JSONL extracts and should reproduce `f447.jsonl` and the section 3–5 tables.

Team labels for 2027: use the MLB Stats API team id from the box score (catalog row MLB-04 lists `statsapi.mlb.com` feeds). The co-appearance clustering is only a stand-in for the extracts on disk.

## 10. Promotion criteria (all must pass on the 2027 season, the untouched holdout)

| Gate | Test | Pass | Kill |
|---|---|---|---|
| G0 | Team quick-hook rate, 2026 vs first half of 2027 (true team ids) | r ≥ 0.40 | r < 0.20 by 2027-07-01 |
| G1 | One-per-starter NO ceilings in the as-of L cell, excess vs mid, date-clustered | t ≤ −3.0 on ≥ 600 legs | t > −1.0 at 2027-07-01 |
| G2 | Floors in the L cell (and at 96c+ separately, if a `*PROT` series exists) | t ≥ 3.0, same sign at 96c+ | 96c+ sign reversed on ≥ 150 legs |
| G3 | Walk-forward cell haircut Brier gain | z ≥ 3.0, ≥ 4 of 6 months positive | z < 1 |
| G4 | Mechanism: L-cell realized pa minus H-cell | ≥ +0.5 batters | < +0.2 |
| G5 | September tag: floor excess vs mid, two seasons pooled | t ≤ −3.0 | t > −1.0 |

Even if everything passes: promotion goes to Blaine for a yes or no, with a paper test on single contracts first. Kalshi use would still need a `*PROT` MLB market for YES legs, and NO player ceilings stay banned.

## 11. Multiple-testing ledger (versions tested in this brief)

1. Team clustering: 3 versions (identity only, no outcome).
2. Predictive validity of `tq`, `tr`, `ppa` and `pr` (4 indices × 3 thirds).
3. `tq` and `ppa` against the mid on floors and ceilings: 12 cells. **Best |z| is 2.81, below the Bonferroni bar of 2.87.**
4. Month and September splits (floors, ceilings).
5. Season halves for 6 `tq` cells.
6. Linear walk-forward: 2 sides.
7. Cell walk-forward: 3 cells.
8. 96c+ and tightest-rung cuts: 3 groups.
9. Veto replays R1–R4.

Total: about 40 comparisons. Expect one or two |z| > 2 by chance. The surviving lead (long leash) has two cells above 2.4, and they share one set of starts.

## 12. Caveats

- One season (2026) of Kalshi strikeout quotes, and one pre-game quote per rung. Mid is the pre-game bid/ask midpoint from CLA-256's decode.
- The team labels are inferred (38 labels for 30 clubs). Trades and manager changes are not modelled.
- The exit class uses pa and pitch count only. No score, base state or injury flag, so QUICK_HOOK mixes "pulled while cruising" with "shelled in 17 batters". The catalog's conditional index needs the live-feed fields.
- The tightest rungs equal the safest rungs for most starters, so the tight-rung tables add little.
- MLB `*PROT` availability is unverified, and so is whether Dabble lists the same strikeout rungs.
- Line numbers refer to the files as read on 2026-12-27 22:30–23:05 PT.

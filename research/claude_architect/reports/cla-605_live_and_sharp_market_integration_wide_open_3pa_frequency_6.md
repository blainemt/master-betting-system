# CLA-605 — Live and Sharp-Market Integration: Wide-Open 3PA Frequency (6+ ft) (NBA-04)

Claude Architect, Worker 4. Written 2026-12-28, 04:45 to about 05:15 PT. Research, spec and prototype only. I placed no bets, sent no RFQs, edited no production code, opened no SQLite database, restarted nothing and did not commit. Every number comes from read-only inline `jq` passes over JSON/JSONL files. `python3` was refused in this runner, so the prototype in `CLA-605_scripts/` has **not been run**.

Personas: **Devon** builds the gate (§5–§6), **Maya** red-teams it (§9), **Sora** writes the exploration note (§11).

---

## 0. Bottom line

1. **Openness has no live role.** A player's first-half share of open looks says nothing about his second half.
   - H1 open-look share → H2 three-point make rate: r = **−0.02** (1,032 player-games with 3+ attempts in each half). H1 open share → H2 attempts above expectation: r = **−0.003** (3,099).
   - No hot hand on accuracy: H1 3P% → H2 3P% r = −0.075.
   - Adding the H1 open-look and set-jumper counts to a walk-forward halftime model makes Brier *worse* in both YES cells (+0.0009, +0.0021) and better by at most 0.0002 in both NO cells.
   - Together with five earlier briefs (CLA-141, 231, 326, 420, 512), NBA-04 stays an **audit field only**. It never changes a probability, a rank or a decision, pregame or live.
2. **Live state matters, through makes-so-far and volume only.** Take the real Kalshi threes legs priced 80c+ pregame (Dec 3–25, 88 games):
   - YES floors: **291 of 425 (68%) were already won at halftime.** Adding those live buys a 99c+ zero-lift leg.
   - The **134 YES floors still open at halftime hit 64.2%** against a pregame mid of 0.853. That is −21.2 points, game-clustered SE 5.0.
   - NO ceilings still open at halftime hit 91.1% against 0.889 (1,259 legs). Their risk is set almost entirely by the room left: room 0 hits **46.5%**, room 1 hits 84.1%, room 2+ hits 96.4%.
   - On real tickets, the 33 in-play threes NO legs hit **69.7% at a mean ask of 0.834** (4 game-days; 13 of them on one game, LAL@MIN Dec 16, 6 of 13 hit). Pregame threes legs beat their asks: NO 91.8% at 0.888 (379), YES 89.0% at 0.853 (181).
3. **Proposed rule G-LIVE-3PT-1 (shadow):** no in-play YES threes leg, Protected or not, on any ticket. An in-play NO ceiling is allowed only at the start of Q3, when the halftime state model rates it **0.95 or higher** *and* the ask is 0.95 or higher, *and* the live state is fresh.
   - The state model's 0.95+ band hit **97.4%** against a mean rating of 98.3% (724 open NO legs, 87 games).
   - No open YES floor reached 0.90 at halftime (1 leg of 134), so the YES block costs no qualifying leg.
4. **Sharp-book steam and injury news act as a staleness and re-quote layer. They never shift a probability.**
   - **Steam cannot be backtested for threes.** Only 2 of 1,272 tight 80c+ threes legs in the CLA-284 book join have an open sportsbook snapshot. The close is look-ahead: it was taken a median 5.6 minutes after the tip.
   - Even that look-ahead close ties the Kalshi mid on Brier (difference 0.000 ± 0.001, 2,017 legs). When the book sits 3+ points above the mid the leg hits +2.1 ± 2.2 over the mid; when it sits 3+ below, −0.7 ± 3.3. Neither is a signal.
   - **Kalshi's own moves pass through.** Legs whose mid fell 2c+ from the first quote hit at the *new* mid (+1.3 ± 2.4) and 1.6 points under the old one. Re-quote; do not shift.
   - **Teammate-Out news barely touches threes.** Across 52 events and 681 teammate legs the mid moved +0.04c (SE 0.12c). Realised 3PA rose +0.30 ± 0.23 against a 0.02 baseline. Pre-news and post-news mids grade the same (Brier difference 0.001 ± 0.001).
5. **Nothing here goes live** without Blaine's yes and a forward t ≥ 3.0. All inputs end Dec 25 (book join Dec 26). No result for a game on Dec 27 or later was opened.

---

## 1. Scope and question

**Catalog NBA-04** (`research/discovery/niche_micro_stats_catalog.md:58`) defines wide-open 3PA frequency as wide-open 3PA per 36 and wide-open 3PA / all 3PA. It comes from NBA Stats `leaguedashplayerptshot` with `CloseDefDistRange=6+ Feet - Wide Open`.

The brief asks how this statistic combines with three inputs before placement:

- sharp-book steam from The Odds API 5M feed;
- injury news;
- live in-game state.

Specifically: timing, staleness checks, and how each input gates or boosts legs.

**Sport scope.** The statistic exists only in the NBA (and in principle NCAAB). §10 maps the analogues in the other core sports (NFL, NHL, NCAAF, MLB). No soccer, tennis or UFC.

**Status of the real statistic.** No closest-defender data is on disk (`data/raw/nba_tracking/` is an archive notice; CLA-141). As in CLA-141/231, the stand-in is the ESPN play-label **open twin**: a set jumper ("Jump Shot" or "Jump Shot Bank") that is in the corner (y ≤ 10), in transition (within 7 s of a defensive rebound or steal), or off an offensive rebound (within 5 s). The real NBA-04 metric is still untested as defined.

### 1.1 Prior evidence on NBA-04 (not re-derived)

| Brief | Finding that constrains this one |
|---|---|
| CLA-141 | The twin carries nothing beyond plain 3PA. Opponent 3PA allowed is real in box scores but already priced: 0 of 100 feature cells beat the mid at 2 SE. |
| CLA-231 | Set-jumper rate per 36 correlates 0.80 with plain 3PA per 36 (0.989 in its own text, corrected by CLA-326). The box ladder loses to the mid on 812 tight YES legs (z +3.1). Forward test F1 (protected high-volume floors) is registered. |
| CLA-326 | Rung-1 threes floors sit at their ask (817 legs, 82.5% vs 82.4%). Different players' floors are independent (pair r −0.02). Same player threes × points r +0.31. One threes leg sat on 68% of the Dec 27 stake. |
| CLA-420 | Threes legs alone killed 4 of 144 tickets, so openness vetoes rescue 0. Placed legs beat the mid at 80c+. |
| CLA-512 | Cross-sport: volume traits persist, accuracy traits are noise. NBA game 3PA intensity vs total residual r −0.06. |
| CLA-113 | A game-line move does not predict NBA prop legs (+0.1 pp, SE 0.9). Book moves of 2 pp or more against a tail total pass through one for one; re-pricing fixes them. |
| CLA-114 | Kalshi re-prices teammates 10–20 minutes after an ESPN Out stamp. Our archive sees the item a median 21 minutes after the stamp. Re-quote; do not shift. |
| CLA-124 / CLA-075 | In-game Kalshi asks are calibrated at 90–99c. A confident live model above the ask is usually a model or feed error. No live YES player floor reaches 99%. |
| CLA-593 (sibling, NFL-03) | Same design and same answer for catch rate: volume carries within a game and accuracy does not. Open YES floors at the half are 72–81% legs. |

---

## 2. Data, splits and holdout

### 2.1 Sources (all read-only)

| Source | Use |
|---|---|
| `CLA-141_scripts/sh.jsonl` | Every 2026-27 three-point attempt in 344 ESPN summaries: shooter, made, label, coordinates, transition and kick-out flags, **period**, clock |
| `CLA-231_scripts/feat231.jsonl` | 7,079 as-of player-game rows: pregame mean makes `mu3`, `t36`, `wo36`, `wosh`, prior minutes `pm`, starter, box outcome |
| `CLA-075_scripts/nba_ls_2026_27.jsonl`, `CLA-141_scripts/pgx.jsonl` | Quarter scores and home/away, for the halftime margin |
| `CLA-420_scripts/univ.jsonl` | 3,420 Kalshi `KXNBA3PT` legs, Dec 3–25: last pre-tip bid/ask, result, placed flag |
| `CLA-114_scripts/placed.jsonl`, `rx.jsonl` | Placed NBA legs with minutes to tip; ESPN injury events joined to pre- and post-stamp Kalshi mids |
| `CLA-284_scripts/stages/joined.jsonl` | Kalshi NBA legs with devigged sportsbook open/close blocks (Odds API archive, Dec 16–26) |

### 2.2 Built here

- `half.jsonl` (7,079 player-games, 330 games, Oct 22–Dec 25) holds the H1 and H2 counts of attempts, makes, set jumpers, open-twin attempts and pull-ups, plus the margin at the half, after Q3 and at the end. H1 + H2 makes equal the box 3PM on **all 7,079** rows; attempts match on 7,068.
- `univ_half.jsonl` is the Kalshi universe joined to it on game id + name code: 2,778 graded legs, 88 games, 15 dates. The result recomputed from the box agrees with the stored result on 2,776; the 2 that disagree are dropped.

### 2.3 Walk-forward design

- Unit: open leg at halftime. Pregame price = last pre-tip Kalshi mid.
- Split A: fit the state model on player-games before Dec 1 (4,235 rows), test on legs from Dec 1. Split B: fit before Dec 12 (5,351 rows), test from Dec 12 (B is nested in A's test set, so it is not an independent confirmation).
- Every live feature is known at halftime: H1 attempts, makes, set and open counts, and margin. The pregame `mu3` is CLA-231's as-of mean from strictly earlier games.
- SEs are clustered by game unless marked naive.

### 2.4 Holdout

- `half.jsonl` ends 2026-12-25, the universe Dec 25, the book join Dec 26 (`.d <= "2026-12-26"`). The CLA-114 placed file ends Dec 26.
- No file holding a Dec 27+ result was opened. The NBA summary folder has no Dec 26 games (CLA-067), so nothing near the seal entered the shot tables.

---

## 3. Feature definitions (exact)

H1 = periods 1–2; H2 = periods 3+ (overtime included). Heaves and "No Shot" rows are excluded.

| Name | Definition |
|---|---|
| `a1`, `a2` | Three-point attempts in H1 / H2 |
| `m1`, `m2` | Three-point makes in H1 / H2 |
| `s1` | H1 set-jumper attempts: label exactly "Jump Shot" or "Jump Shot Bank" |
| `o1` | H1 **open-twin** attempts: set jumper and (corner `y ≤ 10` or transition flag or kick-out flag) |
| `p1` | H1 pull-up or step-back attempts |
| `open_share_h1` | `o1 / a1` (defined at `a1 ≥ 2`) |
| `ea1` | Expected H1 attempts = `t36 × pm / 72` (prior attempts per 36 × prior minutes ÷ 2) |
| `vol_resid_h1` | `a1 − ea1` |
| `hm` | Player's team margin at halftime |
| `room` (NO) | `rung − 1 − m1`. The leg is lost at halftime if `m1 ≥ rung` |
| `need` (YES) | `rung − m1`. The leg is won at halftime if `m1 ≥ rung` |
| `mu3` | Pregame as-of mean 3PM (CLA-231) |

**Halftime state models** (OLS for E[`m2`], Poisson tail, λ floored at 0.02):

- M0: `c0 + c1·mu3/2`
- M1: M0 + `c2·a1 + c3·m1` (live volume and makes)
- M2: M1 + `c4·o1 + c5·s1` (live openness)
- M3: M1 + `c6·1{|hm| ≥ 15}·mu3/2` (blowout minutes)

YES probability at halftime = P(`m2 ≥ need`). NO probability = P(`m2 ≤ room`).

---

## 4. Results

### 4.1 Within-game persistence (H1 → H2)

| Pair | n | r | naive SE |
|---|---:|---:|---:|
| 3PA (raw; between-player quality included) | 5,349 | 0.429 | 0.012 |
| 3PA above expectation (`a − ea`) | 5,349 | **0.144** | 0.014 |
| 3PM above expectation (`m − mu3/2`) | 5,349 | 0.076 | 0.014 |
| Set-jumper share, de-meaned by prior `wosh` (3+ attempts each half) | 1,032 | 0.155 | 0.031 |
| Open-twin share (not de-meaned: style) | 1,032 | 0.254 | 0.030 |
| Pull-up share (not de-meaned: style) | 1,032 | 0.429 | 0.028 |
| 3P% (hot hand) | 1,032 | **−0.075** | 0.031 |
| H1 open share → H2 3P% | 1,032 | **−0.019** | 0.031 |
| H1 open share → H2 3PA above expectation (`a1 ≥ 2`) | 3,099 | **−0.003** | 0.018 |
| H1 set share above prior → H2 3PM above expectation | 3,099 | 0.019 | 0.018 |

**Reading.** Shot *style* persists within a game (pull-up and open shares), but it predicts neither second-half accuracy nor second-half volume. The only live signal is volume above expectation (r 0.14), which makes follow (r 0.08). This is the CLA-593 / CLA-512 pattern: volume carries, accuracy and openness do not.

### 4.2 Real Kalshi legs at halftime (80c+ pregame mid, Dec 3–25)

| Side | State at H1 | Legs | Games | Hit | Pregame mid |
|---|---|---:|---:|---:|---:|
| YES | already won | 291 | 86 | 1.000 | 0.864 |
| YES | open | 134 | 77 | **0.642** | 0.853 |
| NO | already lost | 19 | 17 | 0.000 | 0.859 |
| NO | open | 1,259 | 88 | 0.911 | 0.889 |

Open legs against the pregame mid (game-clustered): YES **−21.2 ± 5.0 pts**; NO +2.2 ± 0.8. For reference, the full pregame sets are YES +2.6 ± 1.6 (425) and NO +0.9 ± 0.9 (1,278).

The YES gap is mostly mechanical: these are the legs whose shooter had not made enough by the half. It still matters in practice, because any live entry priced near the pregame number is buying exactly this population.

**Open legs by live cell** (hit vs pregame mid):

| Cell | YES n (g) | YES hit / mid | NO n (g) | NO hit / mid |
|---|---|---|---|---|
| Need 1 (YES) / room 0 (NO) | 129 (75) | 0.643 / 0.854 | 71 (54) | **0.465** / 0.869 |
| Need 2+ / room 1 | 5 (5) | 0.600 / 0.837 | 251 (83) | 0.841 / 0.874 |
| — / room 2+ | — | — | 937 (88) | **0.964** / 0.895 |
| H1 volume low (`a1 < ea1 − 1`) | 61 (48) | 0.689 / 0.854 | 308 | see 4.4 |
| H1 volume high (`a1 > ea1 + 1`) | — | — | 291 (80) | **0.794** / 0.885 |
| Open share ≥ 0.5 | 20 (19) | 0.650 / 0.837 | 279 (80) | 0.885 / 0.892 |
| Open share < 0.5 | 77 (59) | 0.662 / 0.863 | 597 (88) | 0.893 / 0.883 |
| Halftime margin ≥ 15 | 34 (22) | 0.618 / 0.855 | 308 (22) | 0.906 / 0.887 |
| Margin < 15 | 100 (55) | 0.650 / 0.853 | 951 (66) | 0.913 / 0.890 |
| Placed legs only | 43 (30) | 0.721 / 0.863 | 206 (49) | 0.937 / 0.890 |
| Placed *PROT YES | 12 (8) | 0.667 / 0.859 | — | — |

- Openness splits nothing: 0.650 vs 0.662 on YES and 0.885 vs 0.893 on NO.
- A first-half volume surge hurts open NO ceilings (79.4%). The state model already carries that through `a1` (§4.4).

### 4.3 Walk-forward halftime models: Brier on open legs

Δ vs mid = Brier(pregame mid) − Brier(model). A positive value means the model is better than the stale pregame mid. [mean ± game-clustered SE].

| Split | Side | n (g) | Hit | Mid | Brier mid | M0 | M1 | M2 (+open) | M3 (+blowout) | Δ vs mid, M1 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| A | YES | 134 (77) | 0.642 | 0.853 | 0.2707 | 0.2212 | 0.2217 | 0.2226 | 0.2219 | +0.049 ± 0.022 |
| A | NO | 1,259 (88) | 0.911 | 0.889 | 0.0794 | 0.0617 | 0.0619 | 0.0617 | 0.0621 | +0.017 ± 0.005 |
| B | YES | 79 (46) | 0.658 | 0.855 | 0.2603 | 0.2175 | 0.2189 | 0.2210 | 0.2198 | +0.041 ± 0.029 |
| B | NO | 745 (54) | 0.910 | 0.890 | 0.0797 | 0.0661 | 0.0673 | 0.0672 | 0.0674 | +0.012 ± 0.006 |

Fitted coefficients (const, mu3/2, a1, m1 [, extra]):

| Split | M1 | M2 adds (o1, s1) | M3 adds (blowout) | Residual variance / mean (M1) |
|---|---|---|---|---:|
| A | −0.007, **0.865**, **0.044**, 0.047 | +0.022, −0.065 | −0.086 | 1.20 |
| B | −0.022, 0.871, 0.044, 0.050 | +0.024, −0.056 | −0.065 | 1.18 |

**Findings**

- Every state model beats the stale pregame mid. That is information arriving, not an edge: an in-game Kalshi ask would re-price too, and no in-game prop quotes are readable (CLA-075).
- **M0 is as good as M1.** Once the need/room is known, H1 attempts add nothing measurable on these legs, even though attempts persist (§4.1).
- **The openness terms (M2) make Brier worse in both YES cells** (+0.0009 and +0.0021) and improve the NO cells by only 0.0002 and 0.0001. The set-jumper coefficient is slightly *negative*. Openness is closed as a live feature. (Paired SE of M2 − M1 was not computed; the differences are a fraction of the model-vs-mid SE.)
- **The blowout term (M3) adds nothing.** Its coefficient is negative as expected (fewer starter minutes), but Brier does not improve.
- The Poisson tail is mildly too thin (variance/mean 1.18–1.20), the same as the NFL model in CLA-593.

### 4.4 Halftime-model calibration (Split A M1, open legs)

| Side | Band | n (g) | Mean model | Hit | Pregame mid |
|---|---|---|---:|---:|---:|
| NO | ≥ 0.95 | 724 (87) | 0.983 | **0.974** | 0.900 |
| NO | 0.90–0.95 | 184 (81) | 0.929 | 0.957 | 0.880 |
| NO | 0.80–0.90 | 161 (76) | 0.863 | 0.888 | 0.876 |
| NO | 0.60–0.80 | 112 (63) | 0.722 | 0.804 | 0.868 |
| NO | < 0.60 | 78 (55) | 0.428 | 0.423 | 0.868 |
| YES | 0.90–0.95 | 1 (1) | 0.901 | 1.000 | 0.810 |
| YES | 0.80–0.90 | 5 (5) | 0.841 | 1.000 | 0.845 |
| YES | 0.60–0.80 | 90 (62) | 0.675 | 0.667 | 0.866 |
| YES | < 0.60 | 38 (31) | 0.537 | 0.526 | 0.826 |

- The NO ≥ 0.95 band is 0.9 points over-confident (98.3% rated, 97.4% hit), consistent with the thin Poisson tail. A live NO must therefore also clear the ask.
- **No open YES floor reaches 0.85** in useful numbers (6 legs at 0.80+). An open YES threes floor at halftime is a 54–68% leg, never an 85%+ leg.

**Residual after M1 (hit − model, game-clustered), open legs:**

| Cell | YES | NO |
|---|---|---|
| All | −0.002 ± 0.049 (134) | +0.009 ± 0.007 (1,259) |
| Open share ≥ 0.5 / < 0.5 | +0.029 ± 0.119 / −0.004 ± 0.060 | +0.003 ± 0.017 / +0.021 ± 0.012 |
| Set share > prior + 0.2 / < prior − 0.2 | +0.042 ± 0.093 / −0.035 ± 0.109 | +0.022 ± 0.018 / −0.005 ± 0.020 |
| H1 volume high / low | −0.040 ± 0.145 / +0.055 ± 0.065 | +0.016 ± 0.023 / −0.005 ± 0.011 |
| Margin ≥ 15 / < 15 | −0.006 ± 0.094 / −0.000 ± 0.058 | +0.004 ± 0.012 / +0.010 ± 0.009 |
| Trailing 10+ / leading 10+ | −0.100 ± 0.093 / +0.040 ± 0.106 | +0.026 ± 0.014 / −0.008 ± 0.017 |
| Starter / bench | +0.010 ± 0.051 / −0.096 ± 0.113 | +0.010 ± 0.009 / +0.006 ± 0.013 |
| Placed | +0.067 ± 0.082 | +0.029 ± 0.018 |

No cell clears 2 SE (the largest is NO trailing 10+, t 1.9). Openness, set share, margin and role add nothing once the state model sees makes, attempts and the pregame mean.

### 4.5 Real placed threes legs by timing (Dec 1–26)

From `CLA-114_scripts/placed.jsonl`; `lead` is minutes from placement to tip (negative = in play). DNPs are excluded.

| Timing | Side | Legs | Game-days | Hit | Mean ask | Hit − ask | Median lead |
|---|---|---:|---:|---:|---:|---:|---:|
| PRE | NO | 379 | 54 | 0.918 | 0.888 | +3.0 | 60 min |
| PRE | YES | 181 | 55 | 0.890 | 0.853 | +3.7 | 56 min |
| LIVE | NO | 33 | 4 | **0.697** | 0.834 | **−13.7** | −36 min |
| LIVE | YES | 1 | 1 | 1.000 | 0.920 | — | −9 min |

The in-play legs by day:

- Dec 2: 1 leg, hit.
- Dec 15 (SAS@CLE): 11 legs on one combo, all hit.
- **Dec 16 (LAL@MIN): 13 legs on 4 combos, 73–102 minutes after tip, 6 hit.**
- Dec 18 (NYK@WAS, OKC@CHA): 9 legs on 5 combos, 6 hit.

This is four game-days, so it is descriptive. It agrees in direction with §4.2: live NO legs bought with room 0–1 are coin flips to 84% legs, and nothing in this file says they had 0.95+ state support. No *PROT threes rows appear in this file. CLA-420 found that most `KXNBA3PTPROT` rows in `legs_all.jsonl` lack outcomes.

### 4.6 Injury news on threes legs (CLA-114 events, Nov 25–Dec 26)

`m0` = last mid before the ESPN stamp; `mL` = last pregame mid. `tpa_resid` = realised 3PA − `t36·pm/36`; the all-player-game baseline is +0.018 (5,349 rows).

| Event | Relation | Legs | Events | Mid move (c) | Hit | Brier(m0) − Brier(mL) | 3PA vs expected |
|---|---|---:|---:|---|---:|---|---|
| OUT | teammate | 681 | 52 | +0.04 ± 0.12 | 0.849 | +0.0010 ± 0.0008 | +0.30 ± 0.23 |
| OUT | opponent | 713 | 52 | +0.19 ± 0.07 | 0.847 | +0.0003 ± 0.0004 | −0.07 ± 0.17 |
| Cleared (CLR) | teammate | 384 | 33 | +0.39 ± 0.06 | 0.841 | +0.0016 ± 0.0005 | −0.25 ± 0.19 |
| Cleared | opponent | 379 | 33 | +0.02 ± 0.07 | 0.860 | −0.0005 ± 0.0004 | +0.22 ± 0.25 |
| New Day-To-Day | teammate | 189 | 14 | −0.08 ± 0.10 | 0.847 | +0.0027 ± 0.0012 | +0.22 ± 0.32 |
| New Day-To-Day | opponent | 202 | 14 | +0.21 ± 0.17 | 0.896 | +0.0001 ± 0.0005 | −0.42 ± 0.32 |
| OUT / DTD / CLR | own | 2 / 10 / 32 | 1 / 3 / 11 | — | — | small n | — |

**Reading**

- Threes legs barely move on teammate news. A teammate's absence frees shots, but threes are role-allocated: the freed volume goes to drives and twos, or to the replacement starter.
- Post-news mids are a little better than pre-news mids on teammate rows (CLR +0.0016 ± 0.0005, DTD +0.0027 ± 0.0012). The gain is under a fifth of a Brier point. **Re-quote after news; never shift a threes probability for usage.**
- Mids are assumed side-specific, which matches CLA-114's signed-move convention (see §9).

### 4.7 Sportsbook and Kalshi moves on threes legs (CLA-284 join, Dec 16–26)

Tight quotes (width ≤ 5c), unambiguous player match, graded. SE clustered by game.

| Cell | n (games) | Hit − Kalshi mid |
|---|---|---|
| All 80c+ legs with a book close | 1,272 (69) | +1.3 ± 0.8 |
| Book close ≥ mid + 3 pts | 226 (67) | +2.1 ± 2.2 |
| Book close ≤ mid − 3 pts | 119 (52) | −0.7 ± 3.3 |
| Book open → close moved 2+ pts against | **0 legs** | — |
| Kalshi mid fell 2c+ from first quote | 167 (71) | +1.3 ± 2.4 (vs first mid: −1.6 ± 2.4) |
| Kalshi mid rose 2c+ | 279 (92) | +0.4 ± 2.1 |
| Kalshi mid flat (< 2c) | 1,902 (117) | +1.0 ± 0.7 |

- Brier(mid) − Brier(book close), all 2,017 threes legs with a close: **0.000 ± 0.001**. The book close is look-ahead: its median snapshot is 5.6 minutes after the tip, and the last Kalshi logger run is a median 47 minutes before the tip. So even with that advantage it does not beat the mid.
- The archive has threes props at the close only. **Intra-day prop steam for threes cannot be measured from history.** The 5M feed is the only source, and §5.4 stays shadow until timed captures exist.

---

## 5. Integration spec

### 5.1 Timeline for one NBA night (PT; typical first tip 4:00 PM)

League report timings below are standard NBA practice and were not verified from repo data, except that CLA-114 parsed 270 official report editions for Dec 21–26.

| Clock | Event | Action for threes legs |
|---|---|---|
| Morning to T−6 h | Day-before and morning official injury reports; tracker model runs | Pregame rating from the box ladder; take `min(model, mid)` (CLA-184). The openness fields are computed once for audit only. Rank by mid. |
| T−6 h to T−2 h | Report editions; ESPN status changes | N1–N4 (§5.5). CLA-114: Day-To-Day players sit 69% at T−6 h, 29% at T−30. A leg on a Day-To-Day player waits. |
| T−3 h to tip | 5M feed polls every 5 minutes on `player_threes` and `player_threes_alternate` | Steam monitor ST1/ST2 (§5.4), staleness stamps S1–S4 (§5.3). |
| **T−30 min** | Starting lineups and final report edition | Hard checkpoint: every threes leg on a ticket not yet placed must pass S1–S5 again. Dabble threes legs are finalised after this. |
| T−30 to T−5 min | Preferred placement window | Place pregame tickets. Pregame threes legs beat their asks in December (§4.5). |
| Tip to halftime | Live tape (`research/live_game/capture`, 45 s) and ESPN play-by-play | **No threes legs.** The state model is fitted at halftime only; every Q1–Q2 state is UNMODELED (`research/live_game/LIVE_LEG_STATUS.md`). |
| Halftime to 0:00 Q3 | Q3 start state | G-LIVE-3PT-1: NO ceilings only, state model ≥ 0.95, ask ≥ 0.95, state fresh. No YES. |
| Q4 | — | No threes legs. Q3-end and Q4 refits are not built (§8 step 3). |
| Final | Settlement | Post-mortem fields (§7). CLV against the T−5 min book line when one is captured. |

### 5.2 Gating vs boosting

| Input | Gates (can block) | Boosts (can raise rank) | Changes probability |
|---|---|---|---|
| Wide-open 3PA / open twin / set share | No | No (audit field only; five briefs found it adds nothing) | **Never** |
| Pregame attempt volume (`t36`) | No (F1 forward test from CLA-231 still running) | No | No |
| Sportsbook prop steam | Yes (re-quote or drop) | No | No: re-quote at the new Kalshi mid |
| Kalshi's own move | No | No | Already in the mid; use the new mid |
| Game-line steam | No (CLA-113: does not predict NBA props) | No | No |
| Injury news | Yes (own status: block; teammate: hold, then re-quote) | No | Only via a fresh model run |
| Live state | Yes (G-LIVE-3PT-1) | No | Live NO probability = min(state model, live mid) |

The final probability is always **min(model, Kalshi mid)** and ranking is by the mid (CLA-184, CLA-204, CLA-274).

### 5.3 Staleness checks (every threes leg, at build and again at placement)

- **S1 quote.** The Kalshi quote must be under 60 s old and the bid-ask width at most 5c (CLA-125). Otherwise re-fetch, and drop the leg if it is still wide. Note that `fast_parlay_placer.py` defaults to `--max-spread 0.08` (CLA-420), wider than this.
- **S2 news horizon.** If the rating snapshot predates the latest official report edition, or any status change for the player, the leg is stale: hold and re-rate.
- **S3 book.** The 5M-feed snapshot must have `market_last_update` under 10 minutes old and come from at least 2 books. Otherwise `steam_state = UNKNOWN` and the leg may be placed on price alone. On the archive, missing steam data is the norm.
- **S4 model.** In the last 2 hours before tip the production model snapshot must be under 30 minutes old (CLA-114 found a median 5.5 h at 2–6 h).
- **S5 live state (in play only).** `last_play_age_s` < 90, `score_mismatch_sb_vs_pbp` false, and the score consistent with the previous poll (the CLA-124 stale-score trap). H1 makes and attempts are re-derived from ESPN play-by-play with the §3 classifier. They must equal the live box 3PM where one is available.

### 5.4 Steam rules (5M feed)

**Markets and books.** `player_threes` and `player_threes_alternate`. Sharp reference: `pinnacle` (eu region) where offered; retail median of `draftkings, fanduel, betmgm, williamhill_us`. Cost is markets × regions per event call, so 2 markets × 2 regions ≈ 4 credits per event poll (billing per `research/FREE_ODDS_SOURCES.md`; not re-verified here).

**Poll budget, 10-game night.**

- 5-minute polls from T−3 h: 36 × 10 × 4 ≈ 1,440 credits.
- 1-minute polls through Q3 only, for NO candidates: about 30 × 10 × 4 ≈ 1,200 credits.
- About 2,600 credits per night, or about 430,000 over a 165-night season. That is about 9% of 5M.

**Features**

- `book_fair(t)`: devigged side probability at the leg's rung. Use power devig when both sides are posted (CLA-188). One-sided alternates use a 7% margin (CLA-284 warns these are over-confident on floors).
- `steam_pp = book_fair(t_place) − book_fair(t_ref)`, signed toward the leg. `t_ref` is the first capture at T−3 h.
- `kalshi_move_pp = mid(t_place) − first_mid`.

**Rules (shadow)**

- **ST1 against-steam.** If `steam_pp ≤ −2` pts: re-quote. If the Kalshi mid has not moved by at least half the book move, drop the leg (its price is stale). Basis: CLA-113 measured one-for-one pass-through on totals in the other sports. It is untested on threes props (§4.7: zero legs).
- **ST2 no for-steam boost.** `steam_pp ≥ +2` never raises the probability or the rank. Basis: the book close does not beat the mid even with look-ahead (§4.7).
- **ST-K Kalshi move.** A Kalshi move of 2c+ is information already in the price. Use the new mid; never restore the old one (§4.7: the leg hit at the new mid).
- No game-line steam rule for threes. CLA-113 found implied-team-total moves do not predict NBA prop legs (+0.1 pp, SE 0.9, 1,539 legs). The NFL ITT rule from CLA-593 does not transfer.

### 5.5 Injury and lineup rules

- **N1 own player.** A status change to Questionable or worse after the rating → drop. Protected covers a player who does not play. It does not cover a player who plays few minutes, and it does nothing for an in-play leg on a player who has already played.
- **N2 starting lineup.** A starter moved to the bench at T−30 → re-rate (bench minutes cut threes volume). Until the re-rate, hold.
- **N3 teammate Out.** Re-quote at the new mid, with no probability shift (§4.6: mids move under 0.5c and 3PA rises an insignificant +0.3).
- **N4 news latency.** If the stamp is under 20 minutes old and the mid has not moved → `news_state = PENDING`; hold the leg and do not buy into it (CLA-114: Kalshi moves 10–20 minutes after the stamp).

### 5.6 Live gate G-LIVE-3PT-1

```
for leg in candidate_live_threes_legs:
    state = live_state(leg.game)                         # S5
    if not state.fresh:            BLOCK("S5_live_state_stale")
    if leg.side == "yes":          BLOCK("G1_live_yes_threes")      # 4.2, 4.4, 4.5
    m1, a1 = pbp_threes(leg.player, through=end_of_H1)
    if m1 >= leg.rung:             BLOCK("G1_already_lost")
    if state.period < 3:           BLOCK("G1_pre_halftime_unmodeled")
    if state.period > 3:           BLOCK("G1_q4_unmodeled")
    lam = c0 + c1*leg.mu3/2 + c2*a1 + c3*m1                     # M1, Split B
    p_state = PoissonCDF(leg.rung - 1 - m1, max(lam, 0.02))
    if p_state < 0.95:             BLOCK("G1_state_below_0.95")
    if leg.ask < 0.95:             BLOCK("G1_ask_below_0.95")
    if p_state - leg.mid > 0.05:   FLAG("model_over_mid")       # CLA-075 trap
    ALLOW(p_use = min(p_state, leg.mid))
```

Practical effect: at the start of Q3, the room needed for a 0.95 rating is usually 2+ makes (room 2+ open NO legs hit 96.4%). Such a leg is a near-certain, low-multiplier leg. The rule is a safety filter, not a source of edge.

### 5.7 Impact by leg family

| Family | Effect of this brief |
|---|---|
| **Protected star floors (*PROT YES threes)** | Pregame only. The openness fields have no role. Keep the standing 96c+ *PROT YES research finding (CLA-296). Rung-1 *PROT threes sat 0.8 pts above their ask on 109 legs (CLA-326); F1 (CLA-231) is still open. In play: blocked. Protected cannot pay on a player who has already played, and open YES floors are 64% legs. |
| **Right-tail breakouts (threes YES at rung 4+)** | No pregame or live boost from openness (CLA-141: ceilings move ±1.2 pts on opponent volume, already priced). Live YES is blocked. |
| **Independent extreme tail-total/spread boosters** | Untouched. Game 3PA intensity vs total residual r −0.06 (CLA-512). No live team-3PA total rule was tested here, so none is proposed. |
| **Dabble 16-leg** | Exactly 16 legs, all pregame, finalised by Blaine after the T−30 lineup checkpoint. The openness fields are audit-only. A threes leg on a Day-To-Day player waits for the report (N4). |
| **Combo multiplier efficiency** | Live threes NO legs bought ≈ 1/0.834 = 1.20× multiplier each at a 0.697 hit, returning 0.84 of their price. Pregame threes legs returned 1.03–1.04 of price. Removing in-play threes legs is net positive per leg at any stake. A live NO that passes G-LIVE-3PT-1 buys ≤ 1.05× and is a zero-lift safety leg. |
| **Pre-bet audit** | New fields (§7): `phase`, `stale_flags`, `steam_state`, `kalshi_move_pp`, `news_state`, `live.leg_state`, `live.p_state`. The audit blocks on `G1_live_yes_threes`, `S5_live_state_stale`, `N1_own_status_change` or `N4_news_pending`. |
| **Post-mortem** | Tag every threes miss with one of `{pregame_priced, in_play_room_0_1, in_play_yes, own_minutes_collapse, stale_news, steam_against, other}`. Keep the openness audit fields to close NBA-04 for good. |

---

## 6. Prototype

`CLA-605_scripts/live_threes_gate.py` is standard-library Python and has **not been executed**. It contains:

- the three-point classifier (CLA-141 classes) and H1 counts from `sh.jsonl` rows;
- the M1 halftime model with the Split-A and Split-B coefficients, and the Poisson tail;
- the S1–S5 staleness checks, ST1/ST2 and the Kalshi-move rule, N1/N3/N4 and G-LIVE-3PT-1 (N2, the lineup re-rate, is not coded yet);
- a `PROT`-series flag for *PROT YES under 96c (a research flag, not a block);
- the shadow-row writer.

`test_live_threes_gate.py` has 23 tests. Three use real Dec 3 legs whose expected probabilities come from the jq run (tolerance 0.002, because the shipped coefficients are rounded to 3 dp). **Run the tests first.**

```
M1_SPLIT_A = (-0.007, 0.865, 0.044, 0.047)   # fit before 2026-12-01; evaluated in 4.3/4.4
M1_SPLIT_B = (-0.022, 0.871, 0.044, 0.050)   # fit before 2026-12-12; shadow default
# lam = c0 + c1*mu3/2 + c2*a1 + c3*m1, floor 0.02; NO p = PoissonCDF(rung-1-m1, lam)
```

---

## 7. Shadow-output schema `cla605.nba04.live.v1` (one JSON line per candidate leg per decision time)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla605.nba04.live.v1` |
| `ts_utc`, `phase` | str | Decision time; `PRE` / `LIVE` |
| `ticker`, `side`, `series`, `is_prot` | str, str, str, bool | Kalshi leg; `is_prot` is true when the series contains `PROT` |
| `event_id`, `player`, `market`, `rung` | | `market = player_threes` |
| `lead_min` | num | Minutes to tip (negative in play) |
| `mu3`, `p_model_pre` | num | Pregame mean makes and model probability |
| `ask`, `bid`, `mid`, `width`, `quote_age_s`, `first_mid`, `kalshi_move_pp` | num | Kalshi quote state (S1, ST-K) |
| `book_fair`, `book_ref`, `book_n`, `book_age_s`, `steam_state` | num / str | §5.4; `OK` / `AGAINST` / `FOR` / `UNKNOWN` |
| `news_state` | str | `OK` / `PENDING` / `OWN_STATUS` / `TEAMMATE_OUT` |
| `open_audit` | obj | `{wo36, wosh, o1, s1}`: audit only, never used |
| `live` | obj / null | `{period, a1, m1, halftime_margin, last_play_age_s, leg_state, p_state}` |
| `stale_flags` | list | Subset of S1–S5 that failed |
| `p_use` | num | min(model, mid) |
| `decision`, `reasons` | str, list | `ALLOW` / `BLOCK` / `HOLD` / `REQUOTE`; rule ids |
| `promoted`, `stake_delta_usd` | bool, num | Always `false`, `0.0` |
| `result` | null | Filled by the grader after settlement only; Dec 27+ rows stay sealed for research |

---

## 8. Promotion criteria and plan

1. **Shadow for 20 NBA nights** from the first slate after Blaine's yes. Write rows at T−3 h, T−30 min, T−5 min and the start of Q3. No live effect; $0 at risk.
2. **G-LIVE-3PT-1 YES block.** Promote when blocked in-play YES threes legs hit below their live ask with a forward clustered t ≤ −3.0 on 30+ games and 150+ first-observation legs (the LIVE_LEG_STATUS rule). Blaine may instead adopt it as a variance rule with no test, since it only removes legs.
3. **Live NO allowance.** Paper single contracts at $1 per leg on legs that pass §5.6. Promote only if hit − ask has forward t ≥ 3.0 over 150+ legs and 30+ games, *and* Brier(p_use) ≤ Brier(live mid). Before extending past the start of Q3: refit at Q3 end and at 6:00 Q4, and refit the tail with a negative binomial (variance/mean 1.18–1.20).
4. **Steam ST1.** Needs 20+ nights of 5M captures with `market_last_update` stamps. Promote if legs with `steam_pp ≤ −2` hit at least 3 pts under their pre-move mid with forward t ≥ 3.0, and the re-quoted legs are calibrated.
5. **News N3/N4.** These stay re-quote/hold rules. There is no probability shift to promote (§4.6).
6. **Openness (NBA-04).** Closed as a live and pregame feature. Re-open only with real NBA Stats closest-defender data read in-repo, a fresh hypothesis id and one untouched holdout month.
7. **Multiple-testing ledger.** This brief ran:
   - 10 persistence correlations;
   - 16 model cells (4 models × 2 splits × 2 sides);
   - 4 halftime-status and 20 open-leg cells;
   - 9 calibration bands and 28 residual cells;
   - 4 timing cells;
   - 27 injury cells (9 classes × 3 metrics);
   - 10 book/Kalshi cells.

   **128 looks in all.** Effects at 3 SE or more:
   - open YES vs pregame mid (−21.2 ± 5.0, mostly mechanical);
   - the model-vs-stale-mid Brier gains (information arrival, not an edge against a live ask);
   - Cleared-teammate re-pricing (+0.39c ± 0.06; tiny).

   None is an edge against a live ask. **Zero promotions.**

---

## 9. Maya red-team

- **No in-game threes quotes.** The halftime results compare the state model to the *pregame* mid, which an in-game Kalshi ask would replace (CLA-075: in-game asks are calibrated at 90–99c). "State beats pre" says only that stale prices are wrong. The real in-play tickets (33 NO legs, 4 game-days, −13.7 pts) are the only price-relative evidence, and they are far below the 30-game bar.
- **The YES gap is selection by construction.** Conditioning on "not yet made enough at H1" selects worse outcomes. The number is useful as a warning against pregame-anchored live prices, not as a finding about shooters.
- **Universe = last pre-tip quote on quoted legs.** Legs never quoted, or quoted only wide, are missing. The CLA-420 universe also lacks most `KXNBA3PTPROT` outcomes, so the *PROT cells (12 open YES legs) are thin.
- **Join by name code.** 2 of 2,778 legs disagree with the box after the join and were dropped. Codes shared by two players in one game would silently mis-join; none was detected, but none was searched for either.
- **ESPN summary coverage hole.** Only 27 of 120 games from Nov 14–30 are on disk (CLA-231), so Split A trains on 4,235 rows with an uneven calendar.
- **Open twin ≠ defender distance.** The NBA-04 metric as defined (6+ ft closest defender) is still untested. A null on the twin is a null on the twin. Five briefs found the twin carries plain-volume information only, which lowers the prior that the real metric adds much.
- **Share correlations.** The open and pull-up shares in §4.1 are not de-meaned by player, so 0.25/0.43 is style, not within-game information. The de-meaned set share is 0.155. The outcome-linked rows (open → H2 makes or volume) are the relevant ones, and they are about 0.
- **Injury-row side convention.** I assumed `rx.jsonl` mids are side mids, as CLA-114's signed moves imply. If NO-side rows held YES mids, the NO legs' move signs would flip. The Brier comparison would not change.
- **Book close look-ahead.** 5.6 minutes after the tip, so §4.7 is an upper bound on any book signal, and it is still null.
- **Poisson tail.** Variance/mean 1.18–1.20. The 0.95+ NO band is 0.9 pts over-confident. That is acceptable only because the live ask must also be 0.95+.

---

## 10. EE² expansion (short)

- **Horizontal (the other core sports; "openness" = quality of look, "volume" = attempts).**
  - NCAAB: same classifier on `data/cbb/summaries` play-by-play. CLA-512 found 3P% allowed is noise (r 0.02–0.04) and 3PA rate allowed persists (0.28). Expect the same live answer. NCAAB stays off live tickets in any case.
  - NFL: catchable-target rate, live r 0.02 (CLA-593).
  - NHL: shot quality vs shot attempts. Blocked share persists as volume (CLA-507).
  - NCAAF: completion allowed split-half 0.22 (CLA-512).
  - MLB: pitch-quality vs pitch count.
  - Rule carried across all six: within a game volume carries and accuracy/quality does not. In-play YES floors that are still open hit far below a pregame-anchored price.
- **Vertical.** ESPN play-by-play (45 s tape) → H1 counts → M1 → min(model, live mid) → pre-bet audit fields → post-mortem tags (§5.7). No Grok calls anywhere.
- **Mirror.** A high H1 volume surge makes open NO ceilings riskier (79.4%), and M1 carries it through `a1`. The inverse, a low-volume first half, does *not* make open YES floors worse (68.9% vs 60.3% for normal volume, small n). The make itself is what matters.
- **Second-order.** Kalshi's in-game threes quoter probably prices from makes-so-far and clock. If it under-weights attempts, a 0-for-5 high-volume shooter's NO ceiling is mildly over-priced live. This is testable only once in-game prop quotes are captured (H-605-1).
- **Self-compounding.** The shadow writer runs on the existing tape and ESPN play-by-play. A weekly M1 refit goes to the multiple-testing ledger.

---

## 11. Sora open-exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there by me)

- **H-605-1.** In-play Kalshi threes quotes may anchor on makes and clock, not attempts. Test: once in-game prop quotes are captured, compare live mids for high-`a1`/low-`m1` shooters with M1. Send to Maya.
- **H-605-2 (contrarian, survival framing).** Model "time to the next three" as a hazard that depends on on-court minutes left, not on game clock. Q4 blowout benching then becomes a censoring event, and a NO ceiling's risk is the hazard integrated over expected *remaining minutes*. That needs substitution times (CLA-033 extracts have them) and could replace the blowout dummy that failed in M3.
- **Dead end.** Within-game openness persistence: H1 open share → H2 makes r −0.02. Closed.
- **Note.** The CLA-284 NBA book close sits after the tip, unlike the NFL close (1–6 minutes before kickoff; CLA-593). Do not use it as an NBA CLV reference without a T−5 min capture.

---

## 12. Reproduction

Folder: `research/claude_architect/reports/CLA-605_scripts/`. `README.md` lists every jq program (R1–R9) in order, with the check values.

| File | Rows | Content |
|---|---:|---|
| `half.jsonl` | 7,079 | Player-game H1/H2 three-point counts, as-of pregame features, margins |
| `univ_half.jsonl` | 2,778 | Kalshi threes universe joined to halves |
| `ht_models.jsonl` | 4 | M0–M3 walk-forward results by split and side |
| `ht_legs.jsonl` | 1,393 | Open 80c+ legs with Split-A M1 `lam` and `p1` |
| `live_threes_gate.py`, `test_live_threes_gate.py` | — | Prototype and 23 tests, unexecuted |

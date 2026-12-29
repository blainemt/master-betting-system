# CLA-507: Cross-sport transfer of yards before contact

**Worker 5 · Claude Architect · December 28, 2026 (PT), 12:01 AM to about 12:45 AM**
**Catalog item:** NFL-10, "Yards before contact" (`research/discovery/niche_micro_stats_catalog.md:48`)
**Prior briefs on this item (NFL only):** CLA-136 (walk-forward), CLA-226 (prototype), CLA-321 (leg-selection rules), CLA-415 (post-mortem). This is the first cross-sport brief.
**Status:** research and spec only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result from a game on or after December 27, 2026 (PT) is used in any number below (see §2.3 for one caught slip and its correction).
**Personas:** Devon (builder) for §3–§10, Maya (red team) for §12, Sora (explorer) for §13.
**Tooling:** the parallel runner refuses `python3`, so every number comes from inline `jq` over JSON and CSV extracts. The Python in §10.3 has **never been executed**.

---

## 0. Answer first

1. **What the idea really is.** Yards before contact splits a runner's output into two parts. One part is what the environment gives him before a defender arrives (blocking, scheme, box count). The other is what he adds after contact. The low end of the first part is the stuff rate: carries stopped at or behind the line. The transferable question is the same in every sport. *How much of a player's output gets stopped by a defender before it can count, and is that stopping a stable trait or noise?* The answer decides the sign of the effect on floor legs.
2. **The sign flips between sports, and stability explains why.** Split-half reliability of the "stopped before it counts" share:

   | Sport | Analog | Split-half r | Volume r (same players) | Effect on floor legs |
   |---|---|---|---|---|
   | NFL | Stuff rate (carries ≤ 0 yards), 2026 | **0.42** (42 backs) | — | High stuff → floors **miss more** (CLA-136/226/321; shadow only) |
   | NHL | Blocked share of a skater's attempts | **0.22 F / 0.20 D** (238 F, 107 D) | attempts/game 0.84 / 0.86 | High blocked share → SOG floors **hit more** than production expects (t ≈ 3.0) |
   | NBA | Blocked share of a player's FGA | 0.42 (100 players), but r = 0.55 with rim share | points/game 0.87 | **Null** out of sample |
   | NCAAB | Blocked share of FGA | 0.35 (490 players) | — | **Null** out of sample |
   | NCAAF | Stuff rate from ESPN play text | 0.08 (62 backs, thin) | carries/game 0.40 | Same sign as NFL, z = 1.5, underpowered |
   | MLB | Pre-contact vs post-contact outcomes (K/BB vs BABIP) | season off; spec only | — | Spec for spring 2027 |

   In the NFL the stopping is partly the back's own line and scheme, which persist through a season, so a high stuff rate is a real penalty. In the NHL the stopper is a different opponent every night and blocked share barely persists. A skater whose recent attempts were blocked a lot therefore has a shot volume that his SOG history understates. His SOG floors come in *above* the model.
3. **The one real result: NHL forwards, against the production SOG pmf** (`nhl-p0-cv-selected`, `v3_glm`). 8,113 pregame player-games were joined with the generation time before puck drop. The test window is Nov 15–Dec 22, and the tercile cut points come from earlier dates:
   - 1+ SOG: the low-blocked tercile hit 72.9% against a 75.5% claim; the high tercile hit 76.7% against 73.2%. The T3 − T1 residual gap is **+6.1 pp, player-clustered t = 3.05** (2,708 legs).
   - 2+ SOG: 44.7% vs 45.2% (low) and 48.9% vs 42.6% (high). Gap **+6.8 pp, t = 3.03**.
   - An expanding-window linear tilt fitted only on earlier dates improves Brier in all four forward cells (two folds × two rungs). Pooled: 1+ SOG −0.00041 ± 0.00018 (z = −2.26); 2+ SOG −0.00063 ± 0.00025 (z = −2.51).
   - On production's **85%+ 1+ SOG forward pool** (704 legs), the low tercile hit 86.3% against 89.1% (205 legs) and the high tercile 91.2% against 89.1% (194). That is +4.9 pp, z = 1.57.
   - The effect survives a control for unblocked attempts per SOG (r = −0.01 between the two; the gap appears inside every tercile).
4. **This is a replication, not a new edge.** CLA-499 found that blocked share adds nothing once its attempts model (attempt rate × shrunk SOG per attempt) is the baseline. Production's SOG pmf does not fully count blocked attempts. The fix is the attempts model already proposed in CLA-149/CLA-239, not a new "yards-before-contact" feature. About 56 tests were run in this brief (§14), so the Bonferroni bar is |z| ≈ 3.35, and no single cell clears it. **Verdict: shadow lead `NHL_BLOCKED_VOLUME_TILT`, not a rule.**
5. **NBA and NCAAB: null.** Blocked-against share mostly marks rim-attackers (r = 0.55 with rim share in the NBA). In the NBA, the points low-tail rate (points < 0.6 × as-of mean) in Dec 1–25 was 20.4% / 18.9% / 20.2% by tercile (1,554 rows, z = −0.08). The train window had shown 24.0% / 20.9% / 14.4%, so the in-sample pattern did not survive. NCAAB (Dec 1–23, 5,870 rows) was 27.9% / 26.0% / 27.3%, z = −0.40. NCAAB is excluded from live tickets anyway.
6. **NCAAF: same sign as the NFL, too thin to use.** I parsed 19,525 carries from 314 ESPN summaries. A high as-of stuff rate went with more rushing low-tail games (54.5% vs 42.2%, 66 vs 90 back-games, z = 1.53), but split-half r is only 0.08 and there was no usable walk-forward train window. No action.
7. **Impact on winning legs today: none on Kalshi tickets.** No Kalshi NHL shots series is priced (CLA-499); Kalshi NHL player legs are points. The NHL tilt matters only for **Dabble 16-leg slips** (SOG More/Less lines) and for any future Kalshi shots series. For NFL rushing floors the standing guidance holds: stuff rate is a switch-player tiebreaker (CLA-321/415). If a back's safer rung is at its exposure cap, switch to another back rather than drop to a tighter rung. Stakes are unchanged. This brief recommends $0 of new exposure.

---

## 1. Mechanism and per-sport analog

NFL-10 asks for yards before contact (YBC) per carry, separated from yards after contact (YAC). The general mechanism has three parts:

- **(a) Output is produced in two stages.** First the environment opens space or volume (blocking, scheme, teammates, pace). Then the player converts it.
- **(b) A defender can stop the output in stage one, before it counts.** Examples: a run stuffed at the line, a shot blocked before the net, a layup blocked at the rim, a ball fielded by a good defence.
- **(c) What matters for a leg is whether the stage-one stopping persists.** If it persists (the same line, the same scheme every week), a high stop rate lowers future floors. If it does not (a different opponent each night), a high recent stop rate means the player's raw output understates his stable volume, and floors should be *raised*.

The test in every sport is the same. Measure how stable the stop share is. Then check whether it predicts floor outcomes beyond the baseline model, on dates after the model was fitted.

| Sport | Analog of "stopped before contact counts" | On disk? | Baseline tested against | Leg classes touched | Verdict |
|---|---|---|---|---|---|
| **NFL** | Stuff rate (carry ≤ 0 yards); line yards; true PFR YBC/att | Stuff and line yards from PBP (CLA-136 tables). **True YBC is not on disk** (PFR `advstats_week_rush` absent; CLA-226) | CLA-081 rushing rung model; real Kalshi asks | *PROT YES rushing floors, rushing NO ceilings (banned), right-tail 100+ | Four prior briefs: floors penalised 3–6 pp on high-stuff backs (z −1.4 to −2.4), null in bet weeks (CLA-415). **Shadow tiebreaker only** |
| **NCAAF** | Same as NFL, from ESPN play text | **Yes, text.** 314 games, Oct 27–Dec 26 PT | As-of rushing mean | Rushing floors (thin Kalshi coverage), bowl tail totals | §7: same sign as NFL, underpowered. **No action** |
| **NHL** | Blocked share of a skater's shot attempts (stopped before reaching the net) | **Yes.** `blk` per skater-game from 600 games of play-by-play (CLA-499 extract) | Production v3 SOG pmf (pregame), CLA-499 SOG-only model | SOG floors 1+/2+, Dabble SOG More/Less; (points legs untested) | §4: **lead, t ≈ 3.0 on forwards; replicates the attempts lesson** |
| **NBA** | Share of a player's FGA blocked ("stuffed at the rim") | **Yes.** ESPN text "X blocks Y's …", shooter = `participants[0]` | As-of points mean (CLA-067) | Points floors (*PROT YES), Dabble points | §5: **null** |
| **NCAAB** | Same as NBA (`Block Shot` play; shooter = previous play) | **Yes.** 2,757 ESPN summaries | As-of field-goal points mean | Same; **NCAAB is excluded from live tickets** | §6: **null** |
| **MLB** | Pre-contact outcomes (K, BB) vs post-contact outcomes (BABIP, hits allowed); defence (OAA) as the "blocking" | **No.** Off-season; one-day Statcast sample only | — | Pitcher K floors, hits-allowed ceilings (NO ceilings banned on players), game-total tails | §8: **spec for spring 2027** |

---

## 2. Data, look-ahead control and holdout

### 2.1 Sources used

| File | What | Rows used |
|---|---|---|
| `research/claude_architect/reports/CLA-499_scripts/nhl_skater_games.jsonl` | Per skater-game SOG, blocked attempts (`blk`), misses by reason, from 600 NHL games (Sep 29–Dec 22 PT) | 21,600 |
| `research/claude_architect/reports/CLA-499_scripts/nhl_pred.jsonl` | As-of features (`f_blk` = blocked share of prior attempts, ≥ 5 prior games), CLA-499 SOG-only baseline `pb[1..4]`, outcomes `y[1..4]` | 17,646 |
| `research/claude_architect/reports/CLA-499_scripts/nhl_asof.jsonl` | Cumulative as-of counts (`h`) per skater-game | 21,600 |
| `data/predictions/nhl_2026-*.json` | Production SOG pmf per skater with `generated` time; one model version (`nhl-p0-cv-selected`, family `v3_glm`) in all 59 files with players (Oct 21–Dec 28) | 8,113 pregame joins |
| `data/raw/nba_v2/summary/*.json` | ESPN NBA play text for blocked shots | 344 games (Oct 20–Dec 25) |
| `research/claude_architect/reports/CLA-067_scripts/pg.jsonl`, `feat.jsonl` | NBA player box (FGA, rim attempts) and as-of points means `mu.pts` | 344 games; 2,927 feature rows |
| `data/cbb/summaries/*.json` | ESPN NCAAB play-by-play | 54,351 shooter-games before Dec 27 PT |
| `data/raw/cfb/summary/4*[0-9].json` | ESPN NCAAF drives and play text | 314 games, 19,965 rush plays |
| `research/claude_architect/reports/CLA-136_scripts/pl_pbp26.csv` | NFL 2026 RB/FB player-games with per-game stuffs and carries | 1,064 rows |

### 2.2 Look-ahead control

- **NHL production join.** For each `(event_id, athlete_id)` I keep the latest production row whose `generated` time is before the game's start time (`d` in the skater table). Rows with no pregame generation are dropped. `f_blk` comes from games before the prediction date only (CLA-499's builder).
- **Tercile cut points and tilts are fitted on earlier dates only.** The fold design is in each section. The pooled "Nov 15–Dec 22" NHL table uses cut points and bucket shifts from Oct 21–Nov 14 only.
- **NBA, NCAAB, NCAAF as-of features** are cumulative sums over the player's earlier games (sorted by start time), updated only after each row is emitted.
- **Clustering.** NHL t-stats are player-clustered: residuals are summed per player within a tercile and the variance is Σ(cluster sum)² / n². NBA, NCAAB and NCAAF z-scores are binomial and unclustered, which is generous to them, and they are null anyway.

### 2.3 Holdout (games from Dec 27, 2026 PT onward)

- NHL outcomes end on Dec 22. NBA rows end on Dec 25. NCAAF rows end with a Dec 26 4:30 PM PT kickoff. None touches the holdout.
- **One slip, caught and fixed.** My first NCAAB extract read every summary on disk, which included 94 shooter-games from Dec 27. The first NCAAB walk-forward had 11 Dec 27 rows in its test set. I re-ran it with `d < 2026-12-27T08:00Z` (midnight PT). The tercile rates moved by at most 0.4 pp and the verdict did not change (z −0.41 → −0.40). I also replaced the saved extract with `ncaab_shooter_games_pre_dec27.jsonl`, which holds no Dec 27+ rows. Only those aggregate test rates were seen; no individual Dec 27 result was inspected.

---

## 3. NFL: what the four earlier briefs established, plus one new number

| Brief | Finding (their numbers) |
|---|---|
| CLA-136 | Play-level stuff rate and line yards built from 2026 PBP. Backs with a high stuff rate missed model-rated floors more often (player-clustered z −2.4 to −3.4 against its own baseline). |
| CLA-226 | Against the CLA-081 baseline, 2026 floors rated about 91% hit 84.9% for stuff rate ≥ 20% (33 legs) and 98.1% for stuff rate < 15% (107 legs). z −1.4 to −2.4. Within-2026 Brier change −0.00038 ± 0.00025. Weekly stand-in over 2023–2026 (978 legs): bottom third by yards per non-explosive carry hit 85.7% against 90.7% rated. |
| CLA-321 | A rushing floor is a game-script leg. It hits 95.0% when the team wins and 85.2% when it loses. Stuff rate × spread cell; the shrunk shift helped slightly, the fixed cell did not. |
| CLA-415 | On 84 real tickets with a rushing leg, no YBC-proxy veto saves a ticket. The standing rules (no NO ceilings, *PROT YES, floor rungs) cover 78 of 82 rushing misses. NO ceilings on clean-stuff backs hit 74.1% against 87.0c (27 legs). |

**New here: stuff-rate stability.** On the CLA-136 table, I split each back's 2026 games into alternating halves. For the 42 backs with 40+ carries in each half, stuff rate has split-half **r = 0.42** (mean 16.7%, SD 4.3 pp). That is roughly twice the NHL blocked-share reliability (0.20–0.22) at similar sample sizes per half. It explains why NFL stuff rate carries a (weak) same-direction penalty while the NHL analog carries a reverse, regression-to-volume signal.

**Data gap unchanged.** True YBC per carry (PFR `advstats_week_rush`, NGS `rush_yards_over_expected`) is still not on disk (CLA-226). Do not search again; fetching it needs a scraper or download outside this runner.

---

## 4. NHL: blocked share of attempts (the main test)

### 4.1 Feature

`f_blk` = (blocked attempts) / (SOG + missed + blocked attempts), summed over the skater's games before the prediction date, with at least 5 prior games. This is the value CLA-499 built. League means are 21.8% for forwards and 36.2% for defencemen, with an SD across skaters of 6.0 pp in both groups.

### 4.2 Stability (alternating-game split halves, 40+ attempts per half)

| Group | Skaters | Blocked share r | SOG per unblocked attempt r | SOG/game r | Attempts/game r |
|---|---|---|---|---|---|
| Forwards | 238 | **0.220** | 0.176 | 0.717 | 0.835 |
| Defence | 107 | **0.201** | 0.148 | 0.802 | 0.860 |

Blocked share is about 80% noise at this sample. Attempt volume is the most stable quantity. A model fitted on SOG history therefore under-counts the stable volume of anyone whose attempts were blocked a lot.

### 4.3 Against CLA-499's SOG-only baseline (`pb`)

Tercile cut points come from the train window. Unclustered t. Folds: test Nov 1–30 (train before Nov 1), test Dec 1–22 (train before Dec 1).

| Fold | Group | Leg | T1 / T2 / T3 hit vs claim (%) | T3 − T1 gap | t |
|---|---|---|---|---|---|
| Nov | F | 1+ | 73.8/78.9 · 76.4/79.5 · 76.5/77.1 | +4.5 pp | 2.82 |
| Nov | F | 2+ | 44.5/48.5 · 47.7/49.9 · 48.0/46.0 | +6.0 | 3.10 |
| Nov | D | 1+ | 64.4/70.8 · 72.8/70.6 · 66.1/63.5 | +9.0 | 3.51 |
| Nov | D | 2+ | 31.8/36.9 · 38.5/37.4 · 34.6/28.4 | +11.4 | 4.49 |
| Dec | F | 1+ | 76.1/78.8 · 74.8/78.7 · 75.8/75.3 | +3.3 | 1.81 |
| Dec | F | 2+ | 47.4/48.8 · 47.0/48.6 · 45.8/43.9 | +3.2 | 1.49 |
| Dec | D | 1+ | 71.3/70.5 · 70.1/71.6 · 68.0/65.5 | +1.7 | 0.62 |
| Dec | D | 2+ | 36.9/36.7 · 38.8/38.7 · 36.0/30.9 | +4.9 | 1.78 |

The CLA-499 direction-adjusted baseline `pa` gives the same table to within 0.2 pp (`nhl_blk_walkforward_pa.jsonl`). The sign is positive in all 8 cells. That matches CLA-499's own `f_blk` row (2+ SOG, t = 2.24).

### 4.4 Against production's pregame SOG pmf (the baseline that matters)

Cut points and bucket shifts come from Oct 21–Nov 14 (forwards: 2,666 train rows; defence: 1,335). The test window is Nov 15–Dec 22. Player-clustered t.

| Group | Leg | T1 (n) hit / claim | T2 (n) hit / claim | T3 (n) hit / claim | T3 − T1 | t (clustered) | Bucket-shift ΔBrier |
|---|---|---|---|---|---|---|---|
| F | 1+ | (871) 72.9 / 75.5 | (1,064) 75.0 / 76.7 | (773) 76.7 / 73.2 | **+6.1 pp** | **3.05** | +0.00018 |
| F | 2+ | (871) 44.7 / 45.2 | (1,064) 46.9 / 47.2 | (773) 48.9 / 42.6 | **+6.8 pp** | **3.03** | −0.00081 |
| D | 1+ | (476) 67.4 / 67.2 | (549) 74.1 / 69.1 | (358) 70.4 / 63.7 | +6.4 pp | 1.99 | −0.00191 |
| D | 2+ | (476) 35.5 / 33.8 | (549) 41.0 / 37.1 | (358) 34.1 / 30.2 | +2.2 pp | 0.74 | −0.00059 |

Production Brier on these rows: 0.17191 (F 1+), 0.21997 (F 2+), 0.19666 (D 1+), 0.21015 (D 2+).

**Split into two forward test folds** (cut points refitted on each fold's own train window):

| Fold (train before) | F 1+ gap, t | F 2+ gap, t | D 1+ gap, t | D 2+ gap, t |
|---|---|---|---|---|
| Nov 15–30 (Nov 15) | +7.7, 2.63 | +6.9, 2.06 | +11.9, 2.76 | +7.5, 1.73 |
| Dec 1–22 (Dec 1) | +4.5, 1.58 | +6.8, 2.13 | +2.2, 0.49 | −1.6, −0.37 |

Forwards keep the sign and most of the size in both folds. Defence fades in December, so the defence lead is not established.

**The bucket-shift version is not reliable for forwards at 1+ SOG.** In the Oct 21–Nov 14 train window, the low tercile showed no shortfall (+0.1 pp). The shortfall appeared only in the test window, so the learned bucket shift made F 1+ Brier slightly worse (+0.00018). A smooth linear tilt does better (§4.5).

### 4.5 Expanding-window linear tilt (walk-forward)

Model: `p' = clip(p_prod + b · (f_blk − mean_train), 0.005, 0.995)`. `b` is the OLS slope of `y − p_prod` on centred `f_blk`, fitted on all rows before the fold. "Half" applies `b/2`. The standard error is player-clustered on the per-row Brier difference.

| Fold | Group | Leg | n test | slope b | ΔBrier (full) | ΔBrier (half) | clustered SE |
|---|---|---|---|---|---|---|---|
| Nov 15–30 | F | 1+ | 1,245 | 0.110 | −0.00039 | −0.00021 | 0.00017 |
| Nov 15–30 | F | 2+ | 1,245 | 0.146 | −0.00046 | −0.00025 | 0.00025 |
| Dec 1–22 | F | 1+ | 1,463 | 0.205 | −0.00042 | −0.00025 | 0.00030 |
| Dec 1–22 | F | 2+ | 1,463 | 0.225 | −0.00077 | −0.00044 | 0.00041 |
| Nov 15–30 | D | 1+ | 625 | 0.244 | −0.00138 | −0.00080 | 0.00079 |
| Nov 15–30 | D | 2+ | 625 | 0.276 | −0.00023 | −0.00026 | 0.00072 |
| Dec 1–22 | D | 1+ | 758 | 0.331 | +0.00012 | −0.00005 | 0.00080 |
| Dec 1–22 | D | 2+ | 758 | 0.263 | +0.00048 | +0.00017 | 0.00056 |

Pooled over the two forward folds (n-weighted, independent dates): **1+ SOG −0.00041 ± 0.00018 (z = −2.26); 2+ SOG −0.00063 ± 0.00025 (z = −2.51).** For scale, a 1-SD move in blocked share (6 pp) shifts the 1+ SOG claim by about 0.7–1.2 pp and the 2+ claim by about 0.9–1.4 pp.

### 4.6 Is it just "more attempts per SOG"?

This is a diagnostic, with cut points taken from the test window itself. It covers forwards, Nov 15–Dec 22, 2,707 rows. `fps` is unblocked attempts per SOG; `aps` is all attempts per SOG.

- corr(`f_blk`, `fps`) = **−0.013**. Blocked share is a separate axis from missing the net.
- Residual vs production by `aps` tercile: 1+ SOG −3.3 / −0.2 / +2.0 pp; 2+ SOG −1.3 / +0.3 / +5.5 pp.
- `f_blk` gap within each `fps` tercile (residual pp, T1/T2/T3 of `f_blk`):

| `fps` tercile | 1+ SOG | 2+ SOG |
|---|---|---|
| Low | −8.6 / −1.3 / +1.9 | −3.6 / −2.4 / +3.8 |
| Mid | −2.9 / −4.8 / +2.6 | −1.7 / −3.9 / +2.6 |
| High | +2.3 / −1.0 / +6.1 | +2.7 / +2.4 / **+13.3** (281 legs) |

Both "never reached the net" channels (blocked and missed) add up. Production under-predicts skaters with lots of non-SOG attempt volume, which is exactly the CLA-149 / CLA-239 attempts lesson. CLA-499 reported that blocked share adds nothing over its attempts model `pc` (§0 item 5 there). The two findings are consistent: the information is attempt volume, and production does not carry all of it.

### 4.7 Production's 85%+ 1+ SOG pool (the floor-leg region)

Nov 15–Dec 22. Cut points from CLA-499 rows before Nov 15.

| Group | Legs | Hit / claim | T1 | T2 | T3 |
|---|---|---|---|---|---|
| F | 704 | 88.9% / 89.5% | 86.3% / 89.1% (205) | 89.2% / 90.1% (305) | 91.2% / 89.1% (194) |
| D | 129 | 90.7% / 89.2% | 86.1% / 87.4% (36) | 93.7% / 90.3% (79) | 85.7% / 87.6% (14) |

Forward T3 − T1 = +4.9 pp, binomial SE 3.1 pp, z = 1.57. The direction matches §4.4, but the 85%+ pool alone cannot carry a rule.

### 4.8 Reading

- The YBC idea transfers to the NHL **inverted**. Being stopped before the target is noise in hockey, so a high recent stop share means stable volume is under-counted.
- Effect size on forwards against production: about +3.5 pp on the high tercile and −2.6 pp on the low tercile at 1+ SOG. The best walk-forward Brier gain is z ≈ −2.3 to −2.5, below the 3.0 promotion bar and below the Bonferroni bar for this brief.
- Defence: positive in November, gone in December. Not established.
- Leg value: SOG legs are not on Kalshi tickets today. They matter for Dabble SOG More/Less and for any future shots series. The NHL legs actually on Kalshi tickets are points; blocked share was not tested on points and is not expected to matter there (points come through goals and assists, not SOG volume).

---

## 5. NBA: blocked share of field-goal attempts

### 5.1 Extraction

In ESPN text, a block reads "X blocks Y's 7-foot driving layup". `participants[0]` is the shooter and `participants[1]` the blocker (checked on "LeBron James blocks Paul Reed's…", where LeBron's id 1966 is second). Counts come from 344 games, Oct 20–Dec 25. As-of blocked share = cumulative blocked / cumulative FGA over earlier games, requiring 60+ prior FGA and an as-of points mean of at least 8. The extract is `nba_blocked_against.jsonl`; snapshots are `nba_asof_blk.jsonl` (7,606 player-game snapshots).

### 5.2 Stability

For 100 players with 100+ FGA in each alternating half: blocked share r = **0.42** (mean 5.5%), free-throw rate r = 0.74, points/game r = 0.87. But blocked share correlates **0.55 with rim share**, so most of its stability is "who attacks the rim", which the points mean already reflects.

### 5.3 Walk-forward (train before Dec 1, test Dec 1–25)

Event `L`: points < 0.6 × as-of mean, a floor-miss proxy (base rate about 20%, so roughly an 80% floor).

| Window | T1 n, L, mean ratio | T2 | T3 |
|---|---|---|---|
| Train (882) | 292, 24.0%, +1.3% | 292, 20.9%, −0.6% | 298, **14.4%**, +8.3% |
| Test (1,554) | 494, 20.4%, +1.9% | 540, 18.9%, +1.2% | 520, 20.2%, +2.7% |

Test T3 − T1 = −0.2 pp, z = −0.08. The train-window pattern (high blocked share = fewer low games) did not hold forward. Within rim-share terciles the test cells are flat or non-monotone. **Null.** Do not add a blocked-share field to NBA floors.

---

## 6. NCAAB: blocked share of field-goal attempts

### 6.1 Extraction

In ESPN NCAAB the block is its own play (`type.text == "Block Shot"`, "Drayton Jones Block."), and the shot it stopped is the previous play. The shooter is the previous play's `participants[0]`. FGA are shot plays (`Shot|Layup|Dunk|Jumper|Tip`, excluding `Free` and `Block`). Field-goal points come from `scoreValue` on scoring shot plays; free throws are excluded. Result: 54,351 shooter-games from Nov 1–Dec 23 (before the Dec 27 holdout), with 5.7% of FGA blocked.

### 6.2 Stability and walk-forward

- Split-half blocked share r = **0.35** (490 players, 60+ FGA per half).
- Field-goal points per game have split-half r of only 0.36 on the same split, much lower than the NBA's 0.87. That points to role churn or noise in the field-goal-only proxy; treat NCAAB results as low-resolution.
- Walk-forward (train before Dec 1: 3,279 rows; test Dec 1–23: 5,870 rows; as-of mean ≥ 8 FG points, ≥ 40 prior FGA, ≥ 4 prior games). `L` = FG points < 0.6 × as-of mean:

| Window | T1 | T2 | T3 |
|---|---|---|---|
| Train | 1,091, 28.0% | 1,077, 29.2% | 1,111, 27.8% |
| Test | 1,761, 27.9% | 2,225, 26.0% | 1,884, 27.3% |

Test T3 − T1 = −0.6 pp, z = −0.40. **Null**, and NCAAB legs stay off live tickets regardless.

---

## 7. NCAAF: stuff rate from ESPN play text

### 7.1 Extraction and a parsing trap

Rush plays carry no participant ids, so the rusher comes from the text ("#23 J.Cobb rush left for 2 yards gain …"). **Trap:** ESPN NCAAF writes losses as "for 2 yards **loss**", not "for a loss of 2 yards". My first regex read those as +2 yards and gave a stuff rate of 8.2%. The corrected parse signs any yardage followed by "loss". It reads 19,525 of 19,965 rush plays (97.8%; the rest are fumbles and penalty text). The stuff rate (carry ≤ 0 yards) is **16.7%**, matching the NFL's 16.7% on the CLA-136 table. Output: `cfb_rusher_games.jsonl`, 3,071 rusher-games.

### 7.2 Stability and as-of test

- Only 314 games across Oct 27–Dec 26, about two per team, so per-back samples are tiny.
- Split-half r for stuff rate: **0.08** (62 backs, 25+ carries per half, 8+ carry games). Yards per carry 0.15, carries per game 0.40.
- As-of test: 191 back-games with 3+ prior games, 30+ prior carries, 10+ carries/game and 40+ yards/game as of the game. Only 10 rows fall before Nov 22, so there is no usable train window. Cut points (14.5%, 17.5%) come from those 10 rows and are effectively arbitrary. Pooled `L` (yards < 0.6 × as-of mean): T1 42.2% (90), T2 37.1% (35), T3 **54.5%** (66). T3 − T1 = +12.3 pp, z = 1.53.
- The mean outcome ratio is −18% to −23% in every tercile. The as-of mean is inflated (selection on backs with big early games plus a late-season drop). So `L` here measures that bias as much as the feature.

**Reading:** same sign as the NFL, underpowered, with no forward window. NCAAF Kalshi rushing coverage is thin and the season is in bowls (opt-outs dominate; CLA-029). **No action.** Revisit only with a full 2027 season of ESPN text.

---

## 8. MLB: spec only (off-season)

The closest MLB analog is the DIPS split. Pitcher outcomes divide into those decided before contact (strikeouts, walks: stable, the pitcher's own) and those decided after contact (BABIP, hits allowed: noisy, defence- and park-dependent). The "blocking" is team defence (outs above average) and the park.

| Item | Spec |
|---|---|
| Features | `pre_contact_share` = (K + BB + HBP) / batters faced; `babip_gap` = as-of BABIP allowed − xBA-on-contact (Statcast `estimated_ba_using_speedangle`); team defence OAA (as-of) |
| Expected effect | Pitcher K floors (*PROT YES): driven by CSW%/whiff (MLB-01), already the right feature; YBC adds nothing. Hits allowed: as-of BABIP above xBA should regress, so the next start's hits-allowed claim should come down. That is a NO-ceiling-type leg, banned on player props, so the only legal use is as a game-total tail booster input or a Dabble "Less" leg. |
| Data | Only a one-day Statcast sample (`research/mlb_specialist/samples/sc.csv`) is on disk. Needs a 2026 season pitch-level pull (Baseball Savant CSV, free) before spring 2027. |
| Test plan | Walk-forward by month over 2024–2026 starts. Report the BABIP-minus-xBA regression coefficient on next-start hits allowed, against the closing hits-allowed line, Brier and calibration by tercile. Promotion bar as in §11. |

---

## 9. Impact on each leg class

| Leg class | NFL | NHL | NBA | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| **Protected star floors (*PROT YES)** | Stuff rate as a switch-player tiebreaker on rushing floors (CLA-321/415). No haircut. | No Kalshi SOG series. If one appears, the forward 1+ SOG claim tilts by about +3.5 pp (high blocked share) to −2.6 pp (low). Shadow only. | Null | Null; excluded from live | Null | Spec |
| **Right-tail breakouts** | Explosive-run rate does nothing (CLA-226) | 2+ SOG on high-blocked forwards beat production by +6.3 pp (773 legs). Dabble "More" lines only. | Null | — | — | — |
| **Independent tail-total / spread boosters** | None (rushing is a script leg, CLA-321) | Untested at team level; CLA-499's team miss share flipped sign train/test, so expect noise. No change to NHL NO Over 9.5 vetting. | — | — | — | Hits-allowed regression could feed game-total tails (2027) |
| **Dabble 16-leg accuracy** | No rushing "more" legs in the graded Dabble table (CLA-321) | Usable as a tiebreaker: for SOG More lines prefer high-blocked forwards, avoid low-blocked ones | Null | — | — | — |
| **Combo multiplier efficiency** | None | None (SOG not on Kalshi tickets) | None | — | — | — |
| **Pre-bet / post-mortem audit** | Keep CLA-415 lints R4/R5/R7 | Log `nhl_blk_share` and tercile on any SOG leg; post-mortem tags SOG misses on T1 forwards | — | — | — | — |

**Dabble arithmetic (illustration, not a measured gain).** Suppose two of the 16 legs are SOG More lines at about 60%, and each is switched from a low-blocked to a high-blocked forward with the same line. If the tercile gap holds (about +3 pp each), slip hit probability scales by (0.63/0.60)² ≈ 1.10, about 10% relative. The tercile gap has z ≈ 3 on 2,708 legs but has not been forward-tested on Dabble lines, so treat this as an upper bound.

---

## 10. Shadow specification

### 10.1 Feature definitions (exact)

| Field | Definition | Threshold / bucket |
|---|---|---|
| `nhl_blk_share` | Σ blocked attempts ÷ Σ(SOG + missed + blocked attempts) over the skater's regular-season games with start time before the prediction timestamp; requires ≥ 5 prior games and ≥ 40 prior attempts | Forwards: T1 < 0.181, T3 ≥ 0.254 (mean of the two train cut points, Oct–Nov). Defence: T1 < 0.333, T3 ≥ 0.41 |
| `nhl_blk_tilt_pp` | `100 · b · (nhl_blk_share − m)`, where `b` and `m` come from an expanding OLS of (y − p_prod) on centred share over all prior pregame rows of the same group and rung; ship at `b/2` | Logged only; cap at ±4 pp |
| `nhl_aps` | (SOG + missed + blocked) ÷ SOG, as-of | Diagnostic |
| `nfl_stuff_rate` | Carries ≤ 0 yards ÷ carries, season to date before kickoff (CLA-136/226 builder) | ≥ 20% flag, < 15% clean (CLA-226) |
| `nba_blk_share`, `ncaab_blk_share` | Blocked FGA ÷ FGA, as-of | Logged for monitoring only (null) |
| `cfb_stuff_rate` | As NFL, from ESPN text with the "N yards loss" sign fix | Logged only |

### 10.2 Pseudocode (NHL, the only lead)

```
for each slate date D (PT), before first puck drop:
    for each skater s on the production SOG board with pmf generated before start:
        H = s's games with start < prediction timestamp
        if len(H) < 5 or attempts(H) < 40: emit row with tilt = null; continue
        share = sum(blk) / sum(sog + miss + blk)
        g = 'D' if position == 'D' else 'F'
        for k in (1, 2):
            p = 1 - sum(pmf[0:k])
            (b, m) = expanding_ols(group=g, rung=k, rows with outcome date < D)
            tilt = clip(0.5 * b * (share - m), -0.04, 0.04)
            emit {p_prod: p, p_shadow: clip(p + tilt, 0.005, 0.995), tercile(share, g), ...}
after settlement: append y, compute rolling ΔBrier (player-clustered) per group/rung
```

### 10.3 Prototype Python (never executed; `python3` is refused in this runner)

```python
"""cla507 contact-stop shadow (NHL blocked-volume tilt). Research only; never executed."""
from __future__ import annotations
from dataclasses import dataclass
import math

CUTS = {"F": (0.181, 0.254), "D": (0.333, 0.41)}
TILT_CAP = 0.04
SCHEMA = "cla507.contact_stop.v1"


@dataclass
class History:
    games: int
    sog: int
    missed: int
    blocked: int

    @property
    def attempts(self) -> int:
        return self.sog + self.missed + self.blocked


def blk_share(h: History) -> float | None:
    if h.games < 5 or h.attempts < 40:
        return None
    return h.blocked / h.attempts


def tercile(share: float, grp: str) -> int:
    lo, hi = CUTS[grp]
    return 0 if share < lo else (1 if share < hi else 2)


def expanding_ols(rows: list[tuple[float, float]]) -> tuple[float, float]:
    """rows: (share, y - p_prod) from strictly earlier dates. Returns (slope, mean_share)."""
    n = len(rows)
    if n < 500:
        return 0.0, 0.0
    m = sum(x for x, _ in rows) / n
    sxx = sum((x - m) ** 2 for x, _ in rows)
    sxy = sum((x - m) * e for x, e in rows)
    return (sxy / sxx if sxx > 0 else 0.0), m


def shadow_row(event_id, athlete_id, grp, pmf, h: History, fits, generated, start):
    share = blk_share(h)
    out = {"schema": SCHEMA, "event_id": event_id, "athlete_id": athlete_id, "grp": grp,
           "generated": generated, "start": start, "nhl_blk_share": share,
           "tercile": None if share is None else tercile(share, grp)}
    for k in (1, 2):
        p = 1.0 - sum(pmf[:k])
        b, m = fits.get((grp, k), (0.0, 0.0))
        tilt = 0.0 if share is None else max(-TILT_CAP, min(TILT_CAP, 0.5 * b * (share - m)))
        out[f"p{k}_prod"] = p
        out[f"p{k}_shadow"] = min(0.995, max(0.005, p + tilt))
        out[f"tilt{k}_pp"] = round(100 * tilt, 2)
    return out


def brier(p: float, y: int) -> float:
    return (p - y) ** 2


def clustered_delta_brier(rows):
    """rows: dicts with athlete_id, p1_prod, p1_shadow, y1. Returns (mean delta, clustered se)."""
    by = {}
    for r in rows:
        d = brier(r["p1_shadow"], r["y1"]) - brier(r["p1_prod"], r["y1"])
        by[r["athlete_id"]] = by.get(r["athlete_id"], 0.0) + d
    n = len(rows)
    mean = sum(by.values()) / n
    se = math.sqrt(sum(v * v for v in by.values())) / n
    return mean, se
```

Acceptance values to check when Python is allowed: on `nhl_prod_join.jsonl` with the `b` (full) slopes of §4.5, the F 1+ Nov 15–30 fold must return ΔBrier −0.00039 and clustered SE 0.00017. With `b/2` it must return −0.00021.

### 10.4 Shadow output schema (`cla507.contact_stop.v1`, one JSON line per skater-game)

| Field | Type | Notes |
|---|---|---|
| `schema` | string | `cla507.contact_stop.v1` |
| `slate_date` | string | PT date |
| `event_id`, `athlete_id` | string | NHL api ids (match `data/predictions`) |
| `grp` | `F` / `D` | |
| `generated`, `start` | ISO time | `generated < start` is required |
| `nhl_blk_share`, `nhl_aps` | float or null | As-of |
| `tercile` | 0/1/2 or null | Fixed cuts of §10.1 |
| `p1_prod`, `p2_prod` | float | Production pmf |
| `p1_shadow`, `p2_shadow` | float | Tilted, `b/2`, capped |
| `tilt1_pp`, `tilt2_pp` | float | |
| `fit_n`, `fit_b1`, `fit_b2` | int, float | Expanding fit used |
| `dabble_line`, `dabble_side` | string or null | If the skater has a Dabble SOG line |
| `y1`, `y2` | int or null | Filled after settlement |

Output path (when wired): `research/claude_architect/reports/CLA-507_scripts/shadow/nhl_contact_stop_<slate>.jsonl`. It is never read by a placer, and no live code changes.

---

## 11. Promotion criteria (all required; Blaine's yes still needed)

1. **Forward data only.** At least 30 new game days and at least 2,500 forward forward-skater legs per rung, all on dates after the shadow starts. Dec 27+ results stay sealed until Blaine opens them for research.
2. **Forward t ≥ 3.0** on the player-clustered ΔBrier of `p_shadow` vs `p_prod` for forwards, on 1+ and 2+ SOG separately, both with the same sign.
3. **No reversal:** no 10-day block with a ΔBrier worse than +0.0005.
4. **Beats the attempts model, or yields to it.** Run the same test against CLA-499's attempts model `pc`. If the tilt adds nothing over `pc` (the expected result), the promotion candidate is the CLA-149/239 attempts model, not this tilt. Then retire `NHL_BLOCKED_VOLUME_TILT` as subsumed.
5. **Calibration:** on the 85%+ band, |hit − claim| ≤ 1.5 pp in each tercile after the tilt.
6. **Ledger:** every variant (cut points, `b` vs `b/2`, caps, rungs) is logged; the Bonferroni-adjusted bar for the family is met.
7. **Leg-level use:** applies only to Dabble SOG lines and any future Kalshi shots series with *PROT YES. No NO ceilings. Stakes are unchanged until Blaine sets them, in dollars.

NFL, NBA, NCAAB, NCAAF: no promotion path from this brief. The NFL stuff-rate tiebreaker keeps CLA-415's criterion (about 190 flagged floors forward).

---

## 12. Red team (Maya)

- **Is the NHL lead just the attempts lesson again?** Yes, mostly, and the report says so (§4.6, §11 item 4). The real question is why production's SOG pmf still under-counts non-SOG attempt volume, given CLA-149/239. That belongs to the attempts-model path, not to a YBC feature.
- **Tercile multiplicity.** 56 tests (§14). The two best cells (t = 3.05 and 3.03) are on correlated rungs (1+ and 2+ SOG on the same rows), so they are effectively one finding, and it sits below the Bonferroni bar of about 3.35. The walk-forward Brier results (z −2.26 and −2.51) are the honest headline.
- **Bucket shift failed where the smooth tilt worked (F 1+).** In the train window the low tercile showed no shortfall; it appeared only in the test window. That instability is why §10 ships `b/2` with a ±4 pp cap and requires the 10-day no-reversal check.
- **Defence reversal in December.** The defence tilt worsened Brier in the December fold (+0.00012, +0.00048). Defence stays out of any use.
- **Production model drift.** One version string (`nhl-p0-cv-selected`) covers all 59 files, but `features_asof` and `training_cutoff` fields could hide refits. A refit that adds attempts would erase the effect, and that would be the right outcome.
- **Join coverage.** 8,113 of 17,646 CLA-499 rows had a pregame production pmf, and the rest are dropped. If production skips low-TOI skaters, the joined set over-represents regulars. The 85%+ pool is regulars anyway.
- **NBA train-window mirage.** The train window showed 24.0% vs 14.4% low games (T1 vs T3); the test showed 20.4% vs 20.2%. This is the size of in-sample effect that tercile hunting produces. It is a warning for the NHL train/test gap too.
- **NCAAF parse.** The first parse had a sign bug ("yards loss"). The fixed parse matches the NFL stuff rate (16.7%), but the 2.2% unparsed plays skew toward fumbles, which are negative-yardage plays, so the stuff rate is slightly understated.
- **NCAAB proxy.** Field-goal points (no free throws) and a 0.36 split-half r on that proxy mean the NCAAB null could be a measurement failure. It costs nothing: NCAAB is off live tickets.
- **Holdout slip.** 11 Dec 27 NCAAB rows briefly entered a test set (§2.3). Aggregate rates only; corrected and disclosed.

---

## 13. Exploration notes (Sora): three contrarian hypotheses

These are not written to `CONTRARIAN_BACKLOG.md`, because this brief permits writing only the report and its scripts. A Dreamer pass can copy them.

1. **Opponent shot-blocking as a team trait (NHL, hazard view).** Individual blocked share is noise (r 0.2), but team blocks per opponent attempt may be a system trait (collapsing defences). If it is stable (split-half r > 0.5), it is a matchup suppressor for SOG legs that production may also miss. It might also feed NO Over 9.5 vetting (more blocks, fewer SOG, fewer goals). Test: team split-half r, then the residual of total goals against the DraftKings total by the sum of both teams' block rates, train/test by month. CLA-499's team miss share flipped sign, so the prior is low.
2. **Contact-stop survival curve (NFL).** Treat each carry as a hazard process, P(first contact at depth ≤ d), and estimate how box count and game script shift the curve. A trailing team faces lighter boxes and gets more YBC, but fewer carries. The 85% rushing floor is a product of carries and yards per carry. If the hazard curve moves opposite to carries under script, the floor's script dependence (CLA-321: 95.0% vs 85.2% by result) partly cancels for a specific back archetype (receiving backs). That is a testable floor-selection rule for losing-script games.
3. **Invisible stops: rim deterrence (NBA).** Blocks are the visible stops; deterred drives (a pass-out instead of a shot) are invisible and may matter more. Opponent rim-attempt share allowed, against a player's own rim share, could predict assist upside for drivers (the mirror: a stopped drive becomes a kick-out assist). Test: as-of opponent rim-FGA allowed × player drive rate, on assist floors against the as-of mean. CLA-067's `drv` and `rim` fields are already on disk.

---

## 14. Multiple-testing ledger (this brief)

| Family | Tests |
|---|---|
| NHL tercile vs CLA-499 `pb` (2 folds × 2 groups × 2 rungs) | 8 |
| NHL tercile vs CLA-499 `pa` | 8 |
| NHL tercile vs production (pooled + 2 folds × 2 groups × 2 rungs) | 12 |
| NHL expanding slope, full and half (2 folds × 2 groups × 2 rungs) | 8 (+8 half variants) |
| NHL attempt-volume controls (`aps`, `fps`, `f_blk` within `fps`, 2 rungs) | 4 |
| NHL 85%+ pool (F, D) | 2 |
| NBA (train/test terciles, within-rim) | 2 |
| NCAAB (walk-forward; the re-run counted once) | 1 |
| NCAAF (pooled tercile) | 1 |
| Stability (NFL, NHL F/D, NBA, NCAAB, NCAAF) | 6 |
| **Total** | **56** (counting the half-slope variants as one family) |

Bonferroni at α = 0.05 two-sided over 56 tests gives |z| ≈ 3.35.

---

## 15. Reproduction

All files are in `research/claude_architect/reports/CLA-507_scripts/`:

| File | Content |
|---|---|
| `nhl_prod_rows.jsonl` | Production 1+/2+ SOG claims per `(g, p, generated)` from `data/predictions/nhl_2026-*.json` |
| `nhl_prod_join.jsonl` | 8,113 pregame joins: `pd, g, p, grp, mt, f_blk, y[1..4], pb, q=[p1,p2], gen, st` |
| `nhl_blk_walkforward.jsonl`, `nhl_blk_walkforward_pa.jsonl` | §4.3 |
| `nhl_blk_vs_prod.jsonl` | §4.4 |
| `nhl_blk_slope_walkforward.jsonl` | §4.5 |
| `nhl_blk_attempt_control.jsonl` | §4.6 |
| `nhl_blk_85plus.json` | §4.7 |
| `nba_blocked_against.jsonl`, `nba_asof_blk.jsonl`, `nba_blk_walkforward.json` | §5 |
| `ncaab_shooter_games_pre_dec27.jsonl`, `ncaab_blk_walkforward.json` | §6 (no Dec 27+ rows) |
| `cfb_rusher_games.jsonl`, `cfb_stuff_walkforward.json` | §7 |
| `README.md` | The jq programs as run |

---

## 16. Limitations

- NHL: one season slice (Oct 21–Dec 22), with about two months of production pmfs. The forward evidence is two half-month folds.
- No Kalshi or Dabble SOG prices were joined. All NHL numbers are calibration against production's model, not against market asks. CLA-103 and CLA-274 found the market mid is the better leg probability elsewhere; a Dabble line join is the next step.
- NBA and NCAAB use simple low-tail proxies against as-of means, not the production prop pmfs.
- True NFL YBC is still unavailable on disk.
- MLB is spec only.

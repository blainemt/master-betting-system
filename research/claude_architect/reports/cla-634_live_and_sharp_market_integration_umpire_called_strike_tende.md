# CLA-634 — Live and sharp-market integration: umpire called-strike tendency (catalog MLB-06)

Claude Architect Worker 7, 2026-12-28 (session 05:54–about 06:15 AM PT). Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database or `-wal`/`-shm` file was opened. No secrets were read or printed. Every number below came from inline `jq` over JSON/JSONL/CSV files already on disk. `python3` needed approval in this runner, so the Python in section 8 has **never been executed**. All MLB data ends 2026-09-27, so the Dec 27+ holdout is untouched by construction.

Personas: **Devon** built the joins and tests. **Maya** red-teamed them (section 11).

---

## 0. Verdict (read this if nothing else)

1. **This is the eighth null for MLB-06.** The earlier seven were CLA-095, 170, 199, 216, 260, 355 and 449. The new finding is that combining the umpire tag with Kalshi steam, timing or live state also adds nothing:
   - **Steam.** Between 6 h before first pitch and the last pre-game quote, the Kalshi strikeout-ladder mid moves **+0.052 pp per umpire SD** (SE 0.034, t 1.53; 21,729 legs, 184 dates). The model says a fully priced umpire should be worth about 0.3 pp per SD on mid-band rungs. All of the measured move happens 6 h→60 m (t 1.72). None happens 60 m→first pitch (t −0.04).
   - **Leftover after the move.** The umpire adds nothing to the pre-game mid: **+0.13 pp per SD** (SE 0.50). The two halves of the season have opposite signs (−0.89 and +0.95).
   - **Interaction.** The umpire does not change how informative steam is: the steam × z term is +0.008 (SE 0.22).
   - **Timing.** Late-market learning is not larger in extreme-umpire games. The Brier gain from the 6 h quote to the pre-game quote is 0.00066 in extreme-umpire games and 0.00083 in neutral ones.
   - **Live.** With the 9-game shrinkage, half a game of in-game umpire evidence gets about **0.5%** weight for a veteran umpire and **5%** for a new one. The largest possible remaining-game effect is about 0.02–0.04 strikeouts per starter.
2. **Walk-forward.** Month-ahead fits of "mid + steam", "mid + umpire" and "mid + both" all score **worse than the mid** on pooled Brier (−0.00005, −0.00007, −0.00012 on 19,291 legs, May–Sep). Each one wins only 3 of 5 folds. In every fold the fitted umpire weight has the wrong sign or is near zero.
3. **85c+ legs, the ones that matter for protected floors and NO ceilings.** Umpire tier × steam direction gives 18 cells. None reaches |t| 1.8, and the pattern across them is not monotone.
   - YES floors (ask 85c or more, n 2,491): hit 88.88% vs mid 89.32%.
   - NO ceilings (NO ask 85c or more, n 6,050): hit 90.78% vs mid 91.23%.
4. **Spec decision.** The umpire stays a **log-only audit tag** with zero weight. It may never gate, veto, boost, choose a rung, choose a Dabble side or change a stake. What decides MLB strikeout legs is the existing steam, lineup and scratch handling, and the **mid stays the leg probability**. Section 6 gives the exact timing, staleness checks and the shadow schema for 2027, so the tag is recorded correctly if anyone re-tests it.
5. **Lead carried forward, not promoted.** In games with no umpire backfill (U0/U1), 85c+ YES floors hit **93.0% vs a 89.15% mid** (n 257). This repeats CLA-355's L355-U0. The matching NO ceilings go the other way (88.9% vs 91.3%, n 622). There is no mechanism, and the condition cannot be known before the bet. Log only.
6. **Promotion bar (section 9).** One pre-registered 2027 forward test with t ≥ 3.0 on 85c+ legs. Under the mechanism size, z 2.5 needs about 36 seasons, so this will almost certainly retire on 2027-11-15.

---

## 1. Data and provenance

| Source (paths under `research/`) | Rows | Use |
|---|---:|---|
| `claude_architect/reports/CLA-629_scripts/k_path_2026.jsonl` (sibling decode of `CLA-166_scripts/kalshi_k_legs_2026_c.parquet`, row-checked against CLA-256) | 28,034 KXMLBKS YES rungs, 2,379 games, 184 dates (2026-03-25 → 09-27) | Kalshi bid/ask at 6 h, 60 m and the last pre-game quote; YES outcome `y` |
| `claude_architect/reports/CLA-355_scripts/st355.jsonl` | one row per start | per-game plate umpire `hp`, `z` = `csae_z` (called strikes above expected, shrunk, **frozen at the 2025-12-31 seed**, so leak-free for 2026), tier P/N/H at ±0.4307, U0 = no backfill assignment, U1 = unqualified |
| `freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv` (F3 rows) | 16,868 real 2026 Kalshi strikeout sides | umpire-blind baseline model (col 10), same model with a prior-only SELL umpire term (col 12), Kalshi mid (col 16) |
| `claude_architect/reports/CLA-095_scripts/takes_scored_logo_20250704.jsonl` | 2,267 takes, 15 games (2025-07-04) | within-game split-half test |
| `claude_architect/reports/CLA-096_scripts/out_mlb_ump.json` | 6,878 games 2024–26 | game-total and close evidence already executed (cited, not re-run) |

Join: `game_pk` → umpire row. Coverage: 25,444 legs have a rated umpire; U0 1,610; U1 949; X (no game row) 31. The **tight panel** is width ≤ 5c at both the 6 h and the pre-game quote, with tier P/N/H: **21,729 legs**. The last pre-game quote sits a median of 15 minutes (mean 25) before first pitch.

Sign convention: z > 0 means a pitcher-friendly umpire (more called strikes than expected), which should raise YES "K ≥ r" probabilities. In the 85c+ cells I relabel tiers as **favours / against the leg**: for a NO ceiling, a hitter-friendly umpire favours the leg.

What the data cannot show:
- There are **no MLB sportsbook player-prop or Odds API 5M rows anywhere on disk.** FBQ-854 audited this: 0 MLB rows in every local book table.
- The "sharp-book" leg is therefore tested on **Kalshi's own ladder path**, plus CLA-096's sportsbook game-total close for 2024–25.
- No file records **when** plate assignments were posted.
- No in-game Kalshi MLB quotes exist. `mlb_specialist/data/kalshi/candles2/*` are empty folders.

---

## 2. Mechanism size: what a sharp market *should* do

These sizes come from the earlier briefs and were not re-derived:
- One SD of umpire is worth 0.04 (pitch-level) to 0.08 (outcome variance split) strikeouts per starter (CLA-170).
- That is about 0.15–0.5 pp on a 2+ floor (CLA-095/170).
- The CLA-260 replay implies **+0.285 pp per SD** on mid-band (30–70c) rungs.
- The FBQ-822 umpire shift has SD **0.0119 log-odds** across the 16,868 sides (mean |shift| 0.0092), about 0.0106 log-odds per SD of z.

So a market that fully prices the umpire would differ from an umpire-blind market by about 0.3 pp on mid-band rungs. That is under 0.1 pp on 90c+ floors, because the probability density is thin there. The sharp-market question is whether that sub-cent shift (a) is already in the 6 h price, (b) arrives as steam later, or (c) is never priced. Each case would change how the tag should be timed.

---

## 3. Results

### 3.1 Steam toward the umpire, 6 h → pre (`out_a_steam_on_z.jsonl`)

The table shows the slope on z, with date-clustered SE and 184 date clusters (174 for floors).

| Sample | n | Steam (pp/SD) | t | Steam (log-odds/SD) | t | y − pre mid (pp/SD) | SE | y − 6 h mid (pp/SD) | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 21,729 | +0.052 | 1.53 | +0.0026 | 1.20 | +0.13 | 0.50 | +0.18 | 0.50 |
| mid ≥ 0.80 (floors) | 3,204 | +0.006 | 0.18 | −0.0003 | −0.08 | +0.59 | 0.61 | +0.60 | 0.61 |
| mid 0.25–0.75 | 9,542 | +0.083 | 1.64 | +0.0037 | 1.65 | +0.21 | 0.69 | +0.30 | 0.69 |
| mid ≤ 0.20 (NO-ceiling side) | 7,095 | +0.031 | 1.24 | +0.0027 | 0.86 | −0.35 | 0.57 | −0.32 | 0.57 |
| Mar–Jun | 9,660 | +0.045 | 1.02 | | | **−0.89** | 0.69 | −0.85 | 0.68 |
| Jul–Sep | 12,069 | +0.057 | 1.17 | | | **+0.95** | 0.72 | +1.01 | 0.72 |

Context for the size of these moves:
- The mean absolute 6 h→pre move is 1.64 pp (SD 2.14 pp), and 55% of legs move by 1c or more.
- The move attributable to the umpire is about 1/30 of typical steam.
- In log-odds, the measured steam is about 25% of the model-implied full shift (0.0026 against 0.0106 per SD), but its CI covers zero.

By z band (`zb` pass):

| z band | n | mean z | Steam (pp) | y − pre mid (pp) |
|---|---:|---:|---:|---:|
| z ≥ 1 | 2,847 | 1.57 | 0.23 | 0.83 |
| −1 < z < 1 | 15,061 | 0.05 | 0.07 | 0.18 |
| z ≤ −1 | 3,821 | −1.40 | 0.02 | −0.42 |

The direction is consistent with the mechanism, but the 1.25 pp top–bottom residual gap has a cluster SE of about 1.2 pp.

### 3.2 Is the umpire already in the price? Level test (`out_c_level_absorption.json`)

Regression: log-odds(mid) − log-odds(umpire-blind baseline) on the FBQ-822 umpire shift. A loading of 1 means the market prices the umpire exactly as the model does; 0 means it ignores the umpire.

| Sample | n | Loading | SE | t |
|---|---:|---:|---:|---:|
| all | 16,868 | 0.54 | 0.94 | 0.57 |
| YES sides | 8,330 | 0.46 | 0.95 | 0.48 |
| NO sides | 8,538 | 0.71 | 0.95 | 0.74 |
| Mar–Jun | 8,631 | −0.37 | 1.26 | −0.30 |
| Jul–Sep | 8,237 | 1.48 | 1.40 | 1.06 |

The shift is too small relative to other mid-vs-model gaps, so this test **cannot tell "fully priced" from "ignored"**. The 95% CI is about −1.3 to 2.4. That is the honest result, and it is why section 6 does not depend on knowing it.

### 3.3 Which window carries it: 6 h→60 m vs 60 m→pre (`out_i_window_split_calib.json`)

| Window | Mean abs ask move (pp) | Slope on z (pp/SD) | SE | t |
|---|---:|---:|---:|---:|
| 6 h → 60 m | 1.26 | +0.052 | 0.030 | 1.72 |
| 60 m → pre | 0.48 | −0.000 | 0.010 | −0.04 |

What moves in the last hour does not depend on the umpire. FBQ-854 showed that the 6 h→60 m drift is mostly **lineup-release news** (R² 0.093, of which only 0.039 is from pre-lineup features). Plate assignments are known well before the 60 m quote; the rotation is largely predictable after game 1 of a series, though posting times are unverified. So the 60 m quote is the last point where umpire information could plausibly still be arriving, and it does not arrive then either.

### 3.4 Timing: does the late market learn more in extreme-umpire games? (`out_g_timing_brier.json`)

The Brier gain from the 6 h mid to the pre mid (positive means the pre mid is better):

| Group | n | Gain | SE |
|---|---:|---:|---:|
| extreme (P or H) | 14,424 | 0.000661 | 0.000236 |
| neutral (N) | 7,305 | 0.000825 | 0.000342 |
| unassigned/unrated | 2,264 | 0.000866 | 0.000646 |

Extreme minus neutral is −0.00016. If umpire information arrived inside the window, extreme games would gain more. They gain slightly less. The 6 h→pre gain is real (FBQ-854 found it too), but it is about lineups, not umpires.

### 3.5 Steam continuation and the umpire (`out_f_continuation.json`)

Regression: y − pre mid on steam (pre mid − 6 h mid).

| Spec | n | Slope | SE | t |
|---|---:|---:|---:|---:|
| all | 21,729 | 0.28 | 0.19 | 1.47 |
| steam agrees with umpire sign | 8,744 | 0.52 | 0.28 | 1.85 |
| steam disagrees | 8,306 | 0.02 | 0.30 | 0.06 |
| steam × z interaction | 21,729 | 0.008 | 0.22 | 0.04 |
| extreme tiers only | 14,424 | 0.21 | 0.25 | 0.84 |

The agree-minus-disagree difference is 0.51 (SE about 0.41, t 1.2). The interaction is zero. Steam may under-react slightly (a 1c move is followed by about 0.3c more), but the umpire does not change that.

### 3.6 The 85c+ legs: protected floors and NO ceilings (`out_e_85c_cells.jsonl`)

Hit minus pre mid in pp, date-clustered SE. Tiers are relabelled as favours / against the leg.

| Class | Cell | n | Hit | Mid | Hit − mid | SE |
|---|---|---:|---:|---:|---:|---:|
| YES floor, ask ≥ 85c | all | 2,491 | 88.88 | 89.32 | −0.44 | 0.73 |
| | umpire favours | 846 | 88.53 | 89.45 | −0.92 | 1.16 |
| | neutral | 829 | 89.51 | 89.20 | +0.31 | 1.20 |
| | umpire against | 816 | 88.60 | 89.30 | −0.70 | 1.23 |
| | steam toward leg | 674 | 88.43 | 89.32 | −0.90 | 1.29 |
| | flat (< 1c) | 1,315 | 89.58 | 89.66 | −0.07 | 0.88 |
| | steam away | 502 | 87.65 | 88.42 | −0.77 | 1.51 |
| NO ceiling, NO ask ≥ 85c | all | 6,050 | 90.78 | 91.23 | −0.45 | 0.46 |
| | umpire favours | 1,992 | 91.32 | 91.29 | +0.02 | 0.84 |
| | neutral | 2,048 | 90.82 | 91.21 | −0.39 | 0.71 |
| | umpire against | 2,010 | 90.20 | 91.19 | −0.99 | 0.78 |
| | steam toward leg | 1,157 | 92.22 | 91.19 | +1.03 | 0.86 |
| | flat | 3,634 | 90.53 | 91.54 | −1.01 | 0.53 |
| | steam away | 1,259 | 90.15 | 90.36 | −0.21 | 0.87 |

Tier × steam (9 cells per class): YES floors range from −2.74 (favours, steam away, n 180, SE 2.55) to +0.69. NO ceilings range from −2.26 (against, steam away, n 454, SE 1.58) to +2.35 (favours, steam away, n 386, SE 1.35). Within NO ceilings the "favours" row reads +2.35 / −1.41 / +2.07 across away / flat / toward. That pattern is not monotone, so it is noise.

Calibration of the pre mid at 85c+ (2c buckets):
- **YES floors.** Buckets with n ≥ 150: 84c 81.6% (n 402); 86c 85.1% (389); 88c 89.4% (460); 90c 92.1% (532); 92c 91.8% (464); 94c 94.7% (171).
- **NO ceilings.** 84c 84.9% (595); 86c 86.1% (776); 88c 89.7% (759); 90c 89.0% (937); 92c 93.0% (1,054); 94c 94.2% (1,297); 96c 96.0% (544); 98c 91.3% (46, thin).

The mid is calibrated to within about 1.5 pp in every populated bucket. The YES 84c bucket runs 3.3 pp below its mid, which is consistent with the *PROT 96c standing finding: sub-96c floors are where misses concentrate. NO ceilings at 85c+ run 0.45 pp below the mid overall, in line with CLA-449's 0.7–1.0 pp at 90c+.

### 3.7 Month-ahead walk-forward (`out_h_walkforward.json`)

Train on all earlier months, score month m. ΔBrier = Brier(mid) − Brier(adjusted), so positive means the adjustment helps.

| Month | n | Fitted steam θ | Fitted umpire (pp/SD) | ΔBrier steam | ΔBrier umpire | ΔBrier both |
|---|---:|---:|---:|---:|---:|---:|
| May | 3,323 | 0.43 | −0.62 | +0.000124 | +0.000075 | +0.000205 |
| Jun | 3,899 | 0.50 | −0.86 | +0.000131 | +0.000084 | +0.000217 |
| Jul | 3,845 | 0.54 | −0.91 | −0.000540 | −0.000422 | −0.000985 |
| Aug | 4,765 | 0.12 | −0.02 | −0.000018 | +0.000003 | −0.000015 |
| Sep | 3,459 | 0.06 | −0.19 | +0.000080 | −0.000064 | +0.000017 |
| **Pooled** | **19,291** | | | **−0.000050** | **−0.000065** | **−0.000118** |

- The **fitted umpire weight is negative in every fold**, the opposite of the mechanism, because the Mar–Jun residual slope was −0.89.
- May and June "wins" come from fitting the wrong sign on a wrong-signed sample. Neither the steam nor the umpire adjustment is stable enough to beat the mid.
- The pre-game mid beats the 6 h mid by 0.0003–0.0020 Brier in four of five folds. **Use the latest quote.**

### 3.8 Live in-game update (`out_d_split_half_oneday.json` plus arithmetic)

On the one day of takes (15 games), the average half-game has 60.5 takes (innings 1–4) and 79.9 takes (innings 5–9). Of those, 17.5 and 22.5 are within 3 inches of the zone edge.

The observed between-game variance of called strikes above expected is below the binomial expectation: 0.74 vs 2.32 early, 0.54 vs 3.01 late. So the true umpire variance cannot be estimated from one day. The split-half correlation is 0.20 (SE about 0.27 with 15 games).

Using the constants already established (game noise variance 7.73 called strikes² per game from CLA-260, shrinkage k ≈ 9 games from CLA-095):

- The true umpire variance per game is τ² ≈ 7.73/9 = 0.86, so τ ≈ 0.93 called strikes per game.
- Half a game measures the umpire's per-game effect with noise variance 4 × 3.87 = 15.5.
- **Veteran umpire (100 prior plate games):** prior variance 1/(1/0.86 + 100/7.73) = 0.071, so in-game weight = 0.071 / (0.071 + 15.5) = **0.46%**.
- **New umpire (no prior):** weight = 0.86 / (0.86 + 15.5) = **5.3%**.
- **Worst case:** a +2 SD half-game (3.9 extra called strikes) for a new umpire updates the estimate by 0.053 × 7.9 = 0.41 called strikes per game. Over the remaining half game that is 0.21 called strikes, times 0.21 strikeouts per called strike, so about 0.04 strikeouts, split between two pitching staffs. That is **under 0.5c on any rung**.

A live strikeout ladder already moves several cents per plate appearance on the pitcher's actual strikeouts and pitch count. There is no live use for the umpire.

### 3.9 Game totals and the sportsbook close (cited from CLA-096, not re-run)

These are 2024–25 results from `out_mlb_ump.json` (3,778 games with an SBR close):
- **Residual after the close.** Total minus close regressed on the outcome-level umpire strikeout index gives −0.39 runs per unit (SE 0.16, z −2.48), with placebo z −2.22. Both seasons point the same way (z −1.75, −1.73). The result fails a 52-test correction, and the 2026 strikeout slope is 0.00.
- **NO Over close+6.5** by umpire third (low/mid/high): 88.9 / 89.7 / 90.6%. High minus low is +1.76 pp (z 1.36).

No open-to-close test exists, because the per-game umpire for 2023–25 is only in the zstd `fbq529_work/games_*.parquet` (section 10, item 2). BP-88's booster module has no MLB branch (checked by CLA-170), so nothing live depends on this.

### 3.10 Unassigned-umpire lead (L355-U0 replicate; `out_b_assign_status.jsonl`, `out_g`)

| Group | Legs | Hit − mid (pp) | SE | Mean abs steam (pp) |
|---|---:|---:|---:|---:|
| U0 (no backfill assignment), all legs | 1,610 | +1.69 | 1.65 | 1.73 |
| U1 (unqualified umpire), all legs | 949 | +1.95 | 2.40 | 1.41 |
| rated | 25,444 | +0.14 | 0.46 | 1.64 |

At 85c+ for U0 and U1 together:
- **YES floors:** 93.0% vs 89.15% mid (n 257, +3.85 pp).
- **NO ceilings:** 88.9% vs 91.3% (n 622, −2.4 pp).

The two classes point opposite ways and there is no mechanism. The market moves just as much in these games, so it is not stale pricing. Whether the backfill will be missing cannot be known before the bet. **Log only.**

---

## 4. Multiple-testing ledger entry (CLA-634)

About 72 tests in this brief: out_a 24, out_c 5, out_d 1, out_e 32, out_f 5, out_g 3, out_h 15 fold scores, plus z-band and window passes. The largest |t| is 1.85 (continuation, agree subset), and nothing survives a Holm or Bonferroni correction. Add one row to the MLB-06 family: `CLA-634, family MLB-06, tests ~72, max |t| 1.85, verdict NULL, promoted 0`. The family total is now eight briefs, all null.

---

## 5. Leg-class impact (what this means for each bet type)

| Leg class | Umpire role | Steam/news role (existing rules, restated) | Change from CLA-634 |
|---|---|---|---|
| Protected star floors (*PROT YES strikeout floors) | none; log tag | use the latest quote (pre beats 6 h by 0.0003–0.0020 Brier); require *PROT 96c+ as standing | none |
| Right-tail breakouts (YES high-K rungs) | none; log tag | latest mid; no steam-chasing (continuation fits unstable, θ 0.06–0.54) | none |
| NO strikeout ceilings | none | mid is calibrated to within about 1 pp; standing ceiling rules apply (switch player rather than a tighter rung when the safer rung is capped) | none |
| Independent extreme tail-total boosters (MLB NO Over close+k) | none (CLA-096 +1.8 pp high vs low, z 1.36, fails correction) | MLB has no booster branch; any future one starts from the sportsbook close | none |
| Dabble 16-leg | never pick sides by umpire (umpire side 49.99% vs higher-mid side 58.12%, CLA-260) | slips stay exactly 16 legs | none |
| Combo multiplier efficiency | no umpire veto (vetoes cost −25 tickets on the test half, CLA-449) | n/a | none |
| Pre-bet audit | print one INFO line per MLB leg (section 6.4) | quote-age and lineup checks are the real gates | adds the INFO line spec |
| Post-mortem | the tag lets misses be attributed; expected share of misses caused by the umpire is under 1% (0.04–0.08 K/SD) | | adds schema fields |

---

## 6. Integration spec (2027 season)

### 6.1 Timeline (Pacific Time; MLB first pitch T)

| When | Event | Source | Action |
|---|---|---|---|
| T−24 h … T−6 h | Kalshi KXMLBKS ladders list | Kalshi GET | none; quotes too early (6 h Brier worse than pre in 4 of 5 months) |
| morning of game (unverified) | plate umpire posted; predictable by rotation for games 2+ of a series | MLB Stats API `game/{pk}/boxscore` → `officials` (`officialType == "Home Plate"`) | write an `assign` row with `first_seen_utc`. **Never** backfill `first_seen_utc` from a final box. |
| T−6 h … T−60 m | lineups post; most of the steam | Stats API lineups; Odds API 5M (`pitcher_strikeouts` market, if subscribed) | existing lineup and scratch logic |
| T−60 m … T−5 m | placement window | Kalshi quotes | re-quote; build the ticket from the latest mid |
| T | first pitch | | the umpire tag is frozen; no live re-scoring |
| in-game | plate umpire injured or replaced | Stats API officials change | set `ump_status = CHANGED`; no action |

### 6.2 Feature definitions (all as-of the leg's `build_utc`)

- `ump_hp_id`, `ump_name`: plate umpire from the first Stats API read where `first_seen_utc < build_utc`. If there is no such read, `ump_status = UNASSIGNED` and both fields are null.
- `ump_z`: `csae_z` from the frozen seed state. For 2027 the seed is the state through 2026-12-31, rebuilt with the CLA-260 stage B rater on 2026 games. Otherwise use the public CALL/SELL seed in `CLA-260_scripts/seed_public_2027.jsonl`. Shrinkage is 9 games. `ump_z` is null if prior plate games < 20 (`ump_status = UNRATED`).
- `ump_tier`: P if z ≥ 0.4307, H if z ≤ −0.4307, else N. These are the CLA-355 cuts; do not refit them.
- `ump_favours_leg`: YES over-rung and z > 0, or NO over-rung and z < 0 → `favours`; the opposite signs → `against`; N tier → `neutral`.
- `mid_6h`, `mid_60m`, `mid_pre`: the average of Kalshi bid and ask at the snapshot nearest T−6 h, T−60 m and build time. Null if width > 5c.
- `steam_6h_pp = 100 × (mid_pre − mid_6h)` and `steam_60m_pp = 100 × (mid_pre − mid_60m)`; `steam_dir` is up / down / flat at ±1c.
- `book_k_line`, `book_over_p_novig`, `book_steam_pp` (Odds API 5M, `pitcher_strikeouts`): no-vig consensus at build time and its change since the first snapshot after the lineup posted. **Shadow-only.** There is no MLB book history on disk to validate it against.
- `lineup_posted`: both lineups present in a Stats API read before `build_utc`.
- `starter_confirmed`: the probable pitcher matches the lineup card.

### 6.3 Staleness checks (hard fails mark the umpire tag unusable; they never block the leg)

| Check | Threshold | On fail |
|---|---|---|
| `assign.first_seen_utc` present and < `build_utc` | required | `ump_status = UNASSIGNED`, `ump_usable_prebet = false` |
| `assign_src == "final_backfill"` | never usable pre-bet | `ump_usable_prebet = false`, flag `BACKFILL_ONLY` |
| seed `state_through` < `slate_date` | required | flag `SEED_POSTDATES_GAME`, unusable |
| clock row present | required (CLA-260 trap: null sorts before strings) | unusable |
| Kalshi quote age at build | ≤ 15 min | existing re-quote gate (leg-level, not umpire) |
| Odds API snapshot age | ≤ 10 min (two 5-minute cycles) | `book_*` fields null |
| `lineup_posted` | required for any MLB strikeout leg build after T−90 m | existing logic; umpire unaffected |

### 6.4 Gate or boost behaviour

```
ump_weight = 0                  # frozen; no promotion path exists without section 9
p_leg      = mid_pre            # the mid is the leg probability (standing rule)
action     = NONE               # never VETO / BOOST / RUNG_CHANGE / SIDE_PICK / STAKE_DELTA
audit line = "MLB06 INFO | <ump_name> z=<z> tier=<tier> <favours|against|neutral> | steam6h=<pp> 60m=<pp> | status=<status> | weight 0"
```

### 6.5 Shadow output schema `cla634.mlb_ump_live.leg.v1` (one JSONL row per candidate MLB strikeout leg per build)

```json
{
  "schema_version": "cla634.mlb_ump_live.leg.v1",
  "build_utc": "2027-04-02T22:41:07Z",
  "slate_date": "2027-04-02", "game_pk": 0, "ticker": "KXMLBKS-…", "side": "yes", "rung": 6,
  "pitcher_id": 0, "prot_required": true,
  "ump_hp_id": 0, "ump_name": "…", "ump_status": "RATED|UNRATED|UNASSIGNED|CHANGED",
  "assign_src": "statsapi_live|final_backfill", "assign_first_seen_utc": "…", "seed_through": "2026-12-31",
  "ump_z": 0.0, "ump_tier": "P|N|H", "ump_favours_leg": "favours|against|neutral",
  "ump_usable_prebet": true, "ump_flags": [],
  "mid_6h": 0.0, "mid_60m": 0.0, "mid_pre": 0.0, "width_pre": 0.0, "quote_age_s": 0,
  "steam_6h_pp": 0.0, "steam_60m_pp": 0.0, "steam_dir": "up|down|flat",
  "book_k_line": null, "book_over_p_novig": null, "book_steam_pp": null, "book_snapshot_age_s": null,
  "lineup_posted": true, "starter_confirmed": true,
  "ump_weight": 0, "p_leg": 0.0, "action": "NONE", "audit_status": "INFO",
  "outcome": null, "graded_utc": null
}
```

Post-mortem joins on `ticker|side|build_utc`. `outcome` is filled in by the grader, never by the builder.

---

## 7. Reproduction (inline jq, absolute paths; `S = research/claude_architect/reports/CLA-634_scripts`)

1. **Join:** `cat CLA-355_scripts/st355.jsonl CLA-629_scripts/k_path_2026.jsonl | jq -n -c 'reduce inputs …'` → `S/l634.jsonl` (28,034 rows). The full program is in `S/README.md`.
2. Passes a–i each read `S/l634.jsonl`, except c (FBQ-822 CSV, `jq -R -s`) and d (CLA-095 takes). Outputs are `S/out_[a-i]_*.json(l)`. Every program is stored verbatim in `S/README.md`.

---

## 8. Prototype Python (never executed; port of the section 6 logic)

```python
"""cla634_mlb_ump_live.py: shadow-only MLB-06 tagger with live/steam context. Weight is frozen at 0."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Optional

TIER_CUT = 0.4307
MIN_PRIOR_GAMES = 20
MAX_QUOTE_AGE_S = 15 * 60
MAX_BOOK_AGE_S = 10 * 60
FLAT_C = 0.01

@dataclass
class Assign:
    game_pk: int; hp_id: Optional[int]; hp_name: Optional[str]
    src: str; first_seen_utc: Optional[datetime]

@dataclass
class UmpState:
    hp_id: int; z: Optional[float]; prior_games: int; through: str  # "YYYY-MM-DD"

@dataclass
class Quote:
    bid: Optional[float]; ask: Optional[float]; ts: Optional[datetime]
    def mid(self, max_w: float = 0.05) -> Optional[float]:
        if self.bid is None or self.ask is None or self.ask - self.bid > max_w + 1e-9:
            return None
        return (self.bid + self.ask) / 2

def tier(z: Optional[float]) -> Optional[str]:
    if z is None: return None
    return "P" if z >= TIER_CUT else "H" if z <= -TIER_CUT else "N"

def favours(side: str, z: Optional[float]) -> str:
    t = tier(z)
    if t in (None, "N"): return "neutral"
    pitcher = t == "P"
    return "favours" if (pitcher == (side == "yes")) else "against"

def ump_block(a: Optional[Assign], st: Optional[UmpState], slate_date: str, build_utc: Optional[datetime]):
    flags = []
    if build_utc is None:
        flags.append("G:NO_CLOCK")
    if a is None or a.hp_id is None:
        return {"ump_status": "UNASSIGNED", "ump_usable_prebet": False, "ump_flags": flags + ["NO_ASSIGN"],
                "ump_hp_id": None, "ump_name": None, "ump_z": None}
    if a.src == "final_backfill":
        flags.append("BACKFILL_ONLY")
    if a.first_seen_utc is None or build_utc is None or not (a.first_seen_utc < build_utc):
        flags.append("ASSIGN_NOT_SEEN_PREBUILD")
    status = "RATED"
    z = None
    if st is None or st.prior_games < MIN_PRIOR_GAMES or st.z is None:
        status = "UNRATED"
    else:
        z = st.z
        if not (st.through < slate_date):
            flags.append("SEED_POSTDATES_GAME")
    usable = status == "RATED" and not flags
    return {"ump_status": status, "ump_usable_prebet": usable, "ump_flags": flags,
            "ump_hp_id": a.hp_id, "ump_name": a.hp_name, "ump_z": z}

def steam(q_pre: Quote, q_ref: Quote) -> Optional[float]:
    m1, m0 = q_pre.mid(), q_ref.mid()
    return None if m1 is None or m0 is None else round(100 * (m1 - m0), 4)

def build_row(leg: dict, a, st, q6h: Quote, q60: Quote, qpre: Quote, build_utc: datetime, book: Optional[dict] = None) -> dict:
    u = ump_block(a, st, leg["slate_date"], build_utc)
    mid_pre = qpre.mid()
    age = None if qpre.ts is None else int((build_utc - qpre.ts).total_seconds())
    s6 = steam(qpre, q6h)
    row = {
        "schema_version": "cla634.mlb_ump_live.leg.v1",
        "build_utc": build_utc.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **{k: leg.get(k) for k in ("slate_date", "game_pk", "ticker", "side", "rung", "pitcher_id")},
        "prot_required": leg.get("side") == "yes",
        "assign_src": None if a is None else a.src,
        "assign_first_seen_utc": None if a is None or a.first_seen_utc is None else a.first_seen_utc.isoformat(),
        "seed_through": None if st is None else st.through,
        **u,
        "ump_tier": tier(u["ump_z"]), "ump_favours_leg": favours(leg["side"], u["ump_z"]),
        "mid_6h": q6h.mid(), "mid_60m": q60.mid(), "mid_pre": mid_pre,
        "width_pre": None if qpre.bid is None or qpre.ask is None else round(qpre.ask - qpre.bid, 4),
        "quote_age_s": age, "steam_6h_pp": s6, "steam_60m_pp": steam(qpre, q60),
        "steam_dir": None if s6 is None else ("up" if s6 >= 100 * FLAT_C else "down" if s6 <= -100 * FLAT_C else "flat"),
        "book_k_line": None, "book_over_p_novig": None, "book_steam_pp": None, "book_snapshot_age_s": None,
        "lineup_posted": bool(leg.get("lineup_posted")), "starter_confirmed": bool(leg.get("starter_confirmed")),
        "ump_weight": 0, "p_leg": mid_pre, "action": "NONE", "audit_status": "INFO",
        "outcome": None, "graded_utc": None,
    }
    if book and book.get("age_s") is not None and book["age_s"] <= MAX_BOOK_AGE_S:
        row.update(book_k_line=book.get("line"), book_over_p_novig=book.get("p_novig"),
                   book_steam_pp=book.get("steam_pp"), book_snapshot_age_s=book["age_s"])
    if age is None or age > MAX_QUOTE_AGE_S:
        row["ump_flags"] = row["ump_flags"] + ["QUOTE_STALE"]  # leg-level re-quote gate handled elsewhere
    return row

def audit_line(r: dict) -> str:
    return (f"MLB06 INFO | {r['ump_name']} z={r['ump_z']} tier={r['ump_tier']} {r['ump_favours_leg']} | "
            f"steam6h={r['steam_6h_pp']} 60m={r['steam_60m_pp']} | status={r['ump_status']} | weight 0")
```

Test cases the port must pass, matching the section 6.3 rules:
- A backfill assignment is never usable.
- `first_seen_utc` equal to or later than `build_utc` makes the tag unusable.
- A missing clock makes the tag unusable. This deliberately reverses the CLA-260 jq trap.
- A NO leg with z = −1 is `favours`.
- A width of 6c gives a null mid.
- `ump_weight` is always 0 and `action` is always NONE.

---

## 9. Promotion and retirement (pre-registered)

- **Single primary test (2027 forward, shadow rows only).** On MLB strikeout legs at ask ≥ 85c (YES floors and NO ceilings pooled) with `ump_usable_prebet = true`, regress hit − mid_pre on `signed_z` (z signed toward the leg) with date-clustered errors.
- **To promote**, every one of these must hold:
  - the forward slope has t ≥ 3.0 over the full season;
  - both halves have the same sign;
  - the month-ahead fitted weight beats the mid on Brier in at least 4 of 6 months, and pooled ΔBrier ≥ +0.0003 with date-clustered t ≥ 3;
  - a ticket-level replay with the CLA-449 simulator (top-k by mid, one leg per game, refill after a veto) loses no tickets on either half.
  - Then Blaine has to see it and approve it. Promotion would still only allow a **tie-break between otherwise equal legs**, never a veto or a stake change.
- **Secondary (descriptive, not promotable):** the steam-on-z slope in the 6 h→60 m window, the U0 floor lead, and the book-vs-Kalshi strikeout gap once Odds API MLB props are logged.
- **Retire** MLB-06 work on 2027-11-15 if forward t < 1, or straight away if the 2027 shadow coverage of `ump_usable_prebet` is under 50% (meaning assignment posting times cannot be captured). The expected slope is +0.3 pp/SD, so z 2.5 needs about 36 seasons. **Expect retirement.**
- Keep one untouched holdout: the 2027 postseason is never fitted.

---

## 10. What is owed and not done here

1. **Odds API MLB `pitcher_strikeouts` logging (5M feed)** from opening day 2027. This is the only route to a true sharp-book strikeout test. It costs credits, and per `FREE_ODDS_SOURCES.md` billing notes the budget needs Blaine's OK before it is enabled.
2. **Open-to-close game-total test** with per-game umpires for 2023–25. That means decoding `fbq529_work/games_2023..2025.parquet` (`hp_ump_id`, zstd) with the CLA-255 od+jq decoder and joining `CLA-046_scripts/sbr_clean.jsonl` (open and current total). Low value, since MLB has no booster branch.
3. **Record assignment posting times** (first Stats API read showing an officials block) in 2027. Without them, every replay assumes knowledge that may not have existed when the bet was built.

---

## 11. Maya red-team

- **Is the z leak-free?** Yes. `csae_z` is frozen at the 2025-12-31 seed (CLA-355), and every 2026 leg comes after it. One caveat: the assignment itself comes from a final backfill, so the replay assumes the plate umpire was known by the 6 h quote. If assignments were posted after 6 h for some games, the 6 h→60 m steam slope would be biased *upward*. Even under that bias it is only t 1.7.
- **Sample-size illusion.** The NO-ceiling "favours × steam away +2.35" is 1 of 18 cells and is surrounded by −1.41 and +2.07. Not a pattern.
- **Proxy-price trap.** Mids, not asks, are scored. At 85c+ the ask is about 1c above the mid. Hit-minus-ask would be about 1 pp worse everywhere and would not change any contrast.
- **Fee.** No EV claim is made, so the fee is not relevant to the verdict.
- **Width filter.** Requiring ≤ 5c at both 6 h and pre drops 15% of early quotes. FBQ-854 showed the dropped rows carry larger drift. Running the steam slope on those rows would be a sensitivity check, but those quotes cannot be traded at that width anyway.
- **Multiplicity.** About 72 tests in this brief and eight null briefs in the family. Nothing survives correction.
- **Walk-forward sign flip.** The negative fitted umpire weight is itself evidence of noise: the mechanism is positive, and the Mar–Jun residual slope (−0.89) is what sets the sign.
- **Season effect.** 2026 was the first season with the challenge system (CLA-170), where the 2026 strikeout slope was 0.00. Challenges let teams overturn exactly the borderline calls the index measures, so a 2027 effect may be structurally smaller than in 2024–25.

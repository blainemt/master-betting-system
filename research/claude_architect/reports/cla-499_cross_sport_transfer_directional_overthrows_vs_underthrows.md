# CLA-499: Cross-sport transfer of directional overthrows vs underthrows

**Worker 5 · Claude Architect · December 27, 2026 (PT), 11:44 PM to about 12:15 AM**
**Catalog item:** NFL-02, "Directional overthrows vs underthrows" (`research/discovery/niche_micro_stats_catalog.md:40`)
**Status:** research and spec only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened.
**Personas:** Devon (builder) for §3–§6, Maya (red team) for §7, Sora (explorer) for §8.

---

## 0. Answer first

1. **The idea is: a miss has a direction, and the direction says something the miss count does not.** In the NFL the label is not on disk (CLA-128, CLA-218, CLA-313 and CLA-407 all tested stand-ins and found nothing). Across the six core sports, only **NHL** records a true direction for every miss. NHL play-by-play gives each missed shot a `reason` (`wide-left`, `wide-right`, `high-and-wide-*`, `above-crossbar`, `hit-*-post`, `hit-crossbar`, `short`). This brief ran the first real test of miss direction on 600 games of 2026-27 (Sep 29 to Dec 22 PT), 21,600 skater-games and 17,100 misses.
2. **Miss direction is mostly not a player trait.** Split-half reliability across 161 skaters with 15 or more misses in each half: high-miss share r = 0.19, wide share 0.14, short share 0.12, post/crossbar rate 0.22. Compare attempts per game at 0.80 and shots on goal (SOG) per game at 0.69.
3. **What does transfer is the CLA-149 lesson: count the attempt, not the outcome.** A missed or blocked attempt is mostly noise around a stable shooting volume. A model built on attempts (attempt rate × heavily shrunk SOG-per-attempt) beats a model built only on SOG on the same rows. Brier change on 2+ SOG was −0.00122 (day-clustered t = −3.29, 30 test days, 7,982 legs); on 3+ SOG it was −0.00056 (t = −2.59). This **replicates CLA-149 / CLA-239**; it is not a new edge, and production already sits closer to the attempts model (production Brier on 2+ SOG 0.2162 vs 0.2184 for the SOG-only baseline on the same 2,499 rows).
4. **Direction beyond volume: one weak, consistent lead, nothing promotable.** On 1+ SOG floors, skaters whose recent misses are mostly *wide* do slightly worse than predicted, and those who miss *high* slightly better:
   - vs the attempts control, test residuals by high-share tercile are −2.6 / −1.5 / −1.1 pp (t = 2.36);
   - vs production's pre-game SOG pmf they are −1.7 / +2.1 / +2.9 pp (t = 2.90);
   - on production's 85%+ 1+ SOG pool (474 legs) the low-high-share tercile hit 88.0% against a 89.5% claim, and the high-high-share tercile hit 91.5% against 89.6%. That contrast is about one standard error.
   About 74 tests were run in this brief (§7.3), so the Bonferroni bar is |t| ≈ 3.4. **This is a shadow lead (`NHL_MISSDIR_FLOOR_TILT`), not a rule.**
5. **Underthrow analogs (NHL `short`, blocked attempts as "never reached the target") add nothing beyond volume.** `short` against the attempts control had t from −0.08 to 1.04. Posts and crossbars do not predict future goals (residual tercile spread 0.25 pp, t = 0.77): near-misses are luck.
6. **Tail-total boosters:** game totals split by both teams' high-miss share look large in the test period (+0.95 goals top vs bottom tercile, t = 2.45). The sign was reversed in the train period (−0.53, t = −1.35), so this is noise. **No change to NHL NO Over 9.5 booster vetting.**
7. **Other sports:**
   - **NCAAF:** ESPN text tags 99% of incompletions with depth and side (313 games, 7,403 of 7,476), but never with over or under. That is the same stand-in that failed in the NFL.
   - **NBA and NCAAB:** ESPN text has no miss direction (344 NBA games, 36,605 misses, zero direction words).
   - **MLB:** pitch location (`plate_x`, `plate_z`) and bat-tracking `miss_distance` are the right analog. Only a one-day Statcast sample is on disk and the season is off, so it is spec only, for spring 2027.
8. **Impact on winning legs:** none on today's Kalshi tickets. There is no priced Kalshi NHL shots market in the tracker or placed ledger; NHL Kalshi player legs are `KXNHLPTS`, per CLA-149/239. NHL SOG legs matter only for **Dabble 16-leg slips** (55–70% lines) and for any future Kalshi shots series. Recommended action: run the shadow feed in §5 forward, and change nothing live.

---

## 1. What "directional miss" means, and the per-sport analog

The catalog's NFL-02 item asks for overthrow and underthrow counts by air-yard bucket. The general mechanism has three parts:

- **(a) Execution error has a direction.** Overthrow vs underthrow, high vs wide, arm-side vs glove-side.
- **(b) The direction may be persistent.** It would then be a player trait tied to mechanics or role.
- **(c) If (b) holds, the direction changes leg outcomes** in ways the miss count does not. An underthrow is more catchable or interceptable; a high miss on a shot loses the rebound; a high pitch miss turns into a home run.

The test in every sport is the same: is the direction persistent, and does it add hit-rate information beyond the player's volume and accuracy?

| Sport | Analog of over/under | Labeled on disk? | Volume/accuracy control | Leg classes touched | Verdict (this brief + prior) |
|---|---|---|---|---|---|
| **NFL** | QB overthrow vs underthrow (PFF charting) | **No.** PFF `passing_summary.csv` has accuracy, not direction; ESPN text has short/deep × left/middle/right only (CLA-128) | Completion %, CPOE, aDOT | Pass yds/completions floors (*PROT YES), receiver floors, NO ceilings, INT | Depth stand-ins null on 84k legs (CLA-128), on 90%+ pools (CLA-313), and on 87 real tickets (CLA-407). **Needs scraper; no live use** |
| **NCAAF** | Same as NFL | **Partial.** ESPN play text: 313 games (Oct 27–Dec 26), 7,476 incompletions, 7,403 tagged `short|deep` + `left|middle|right`, 1,926 deep; zero "overthrown/underthrown/uncatchable" | Completion %, opponent pass defence | QB/receiver floors (thin Kalshi coverage), tail totals | Stand-in only. NFL analog failed, so expected effect is ≈ 0. **Low priority** |
| **NHL** | Missed-shot `reason`: high (`above-crossbar`, `high-and-wide-*`) vs wide (`wide-*`) vs short (`short`) vs iron (`hit-*-post`, `hit-crossbar`); blocked attempts as "never reached" | **Yes, every miss.** 600 games of play-by-play at `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | Attempts (Corsi), on-net share (Fenwick accuracy), production v3 SOG pmf | SOG floors 1+/2+/3+, SOG ceilings, goals, tail totals; Dabble SOG More/Less | **Tested here (§3–§4).** Direction weakly persistent; one lead on 1+ SOG floors (t = 2.4–2.9), not promotable |
| **NBA** | Shot miss short/long/left/right (rebound length) | **No.** 344 ESPN summaries, 36,605 missed shots, zero direction words (text is "misses 24-foot three point jumper"). Optical tracking not public | FGA, shot distance, rebound chances (NBA-01) | Rebound floors/ceilings (long rebounds to guards), assists | Not testable. Rebound-chance data (NBA-01/02) already covers the outcome directly |
| **NCAAB** | Same as NBA | **No** | Same | Same; **NCAAB is excluded from live tickets** | Not testable; no live use regardless |
| **MLB** | Pitcher command miss (arm-side/glove-side, up/down vs target); batter swing miss above/below (`miss_distance`, intercept) | **Not now.** Statcast pitch level has `plate_x`, `plate_z`, `zone`, bat-tracking `miss_distance`, but on disk only as a one-day sample (`research/mlb_specialist/samples/sc.csv`, 4,424 rows). Aggregates in `fbq529/530` have no location (CLA-063). Catcher target is not public | Zone %, CSW % (MLB-01), chase (MLB-02) | Pitcher K floors, hits/HR allowed NO ceilings, game total tails | **Spec for 2027 season (§6.4).** Largest expected effect of the non-NHL analogs: high-middle misses → HR/run tails |

---

## 2. Data and look-ahead control

### 2.1 Sources used

| File | What | Rows |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | NHL api-web play-by-play, 600 regular-season games, start times 2026-09-29 to 2026-12-23 UTC | 17,163 missed-shot events |
| `research/claude_architect/reports/CLA-239_scripts/replay_compact.jsonl` | Production v3 SOG pmf per skater-game with generation time `gen` (CLA-239) | 12,383 joined; 7,907 with `gen < start` |
| `data/raw/cfb/summary/4*.json` | ESPN NCAAF summaries (play text) | 313 games before Dec 27 |
| `data/raw/nba_v2/summary/*.json` | ESPN NBA summaries (play text) | 344 games |
| Prior extracts | CLA-128 (NFL), CLA-149/239 (NHL conversion), CLA-063 (MLB Statcast) | cited, not rebuilt |

Missed-shot reasons across the 600 games:

| Reason | Count | Group |
|---|---|---|
| wide-left | 6,195 | wide |
| wide-right | 6,015 | wide |
| above-crossbar | 1,347 | high ("overthrow") |
| high-and-wide-right | 851 | high |
| high-and-wide-left | 740 | high |
| short | 568 | short ("underthrow") |
| hit-left-post | 456 | iron |
| hit-right-post | 424 | iron |
| failed-bank-attempt | 318 | other |
| hit-crossbar | 249 | iron |
| **Total** | **17,163** | |

Skater rows (goalies and shootouts excluded) hold 17,100 of these, plus 32,943 SOG (54.9 per game, matching the NHL norm) and 17,946 blocked attempts. My play-by-play SOG agrees with the official box SOG in the CLA-239 replay on 2,498 of 2,499 test rows checked.

### 2.2 Timing rules

- **As-of state:** rows are grouped by Pacific game date. Each skater-game's features use only the skater's games on earlier dates. League shrink targets use league totals through the previous date, so no same-day game outcome leaks into another game.
- **Warm-up:** at least 5 prior games (17,646 rows qualify).
- **Chronological split:** train is games before Nov 22 PT (9,664 rows; used only for tercile cut-points and shift fitting). Test is Nov 22 to Dec 22 PT (7,982 rows, 30 game days).
- **Production comparison:** only pmf files generated before puck drop (`gen < start`), per the CLA-239 trap note.
- **Holdout:** no NHL, NBA or NFL result from Dec 27 or later was opened. **Disclosure:** my first NCAAF availability count globbed all summaries and included play text from Dec 27 games. It was an aggregate count of incompletion tags; no outcome was used. I recounted with `date < 2026-12-27`, and only the clean count is reported.

### 2.3 Tooling note

`python3` was refused in this runner. Every number here came from inline `jq` (Poisson tails, shrinkage, terciles, day-clustered t). Programs are in §9, and outputs are under `research/claude_architect/reports/CLA-499_scripts/`. The Python in §5.3 is an **unexecuted** port.

---

## 3. NHL test 1: is miss direction a trait?

Each skater's games were split alternately (odd/even by date). Shares were computed in each half for 161 skaters with at least 15 misses per half (mean 22.9). The table gives the Pearson r between halves:

| Feature | r (split-half) | Reading |
|---|---|---|
| Attempts per game (SOG + missed + blocked) | **0.80** | Stable trait |
| SOG per game | 0.69 | Stable, but noisier than attempts |
| Blocked share of attempts | 0.67 | Role/position (defencemen get blocked far more often) |
| On-net share (SOG / unblocked attempts) | 0.25 | Weak |
| Post + crossbar rate per unblocked attempt | 0.22 | Weak |
| **High-miss share of misses** | **0.19** | **Weak** |
| Wide-miss share of misses | 0.14 | Weak |
| Short-miss share of misses | 0.12 | Weak |

With about 23 misses per half, a share near 0.17 has a sampling SD of roughly 0.08, so most of the spread between players is binomial noise. A true direction trait could exist, but one season of data can only find a small one. That caps any leg effect at about 1–2 pp, which matches §4.

---

## 4. NHL test 2: does direction move leg hit rates beyond volume?

### 4.1 Models (all as-of, all Poisson on SOG count)

| Code | λ definition | Note |
|---|---|---|
| `pb` (SOG-only) | `(sog_h + 5·L_sog) / (n_h + 5)` | Shrunk SOG per game |
| `pa` (Fenwick) | `((fen_h + 5·L_fen)/(n_h+5)) · ((sog_h + 40·L_acc)/(fen_h+40))` | Unblocked attempts × shrunk on-net |
| `pc` (Corsi) | `((att_h + 5·L_att)/(n_h+5)) · ((sog_h + 100·L_sa)/(att_h+100))` | All attempts × heavily shrunk SOG/attempt. Shrink weights set once, not tuned (CLA-149 found the heaviest shrink always won) |
| `prod` | Production v3 SOG pmf (CLA-239 replay, pre-game files only) | Strongest control |

`L_*` are day-lagged league means for the skater's group (F or D). Here `fen` = SOG + misses, `att` = fen + blocked attempts, and `h` means the skater's history.

### 4.2 Model quality on the test set (7,982 legs, Nov 22 – Dec 22)

| Leg | Hit rate | Mean `pb` | Brier `pb` | Brier `pa` | Brier `pc` | `pc − pb` (day-clustered) |
|---|---|---|---|---|---|---|
| SOG 1+ | 73.45% | 75.02% | 0.1797 | 0.1796 | 0.1793 | −0.00049 (t −1.60) |
| SOG 2+ | 43.32% | 43.47% | 0.2164 | 0.2158 | 0.2152 | **−0.00122 (t −3.29)** |
| SOG 3+ | 21.67% | 20.96% | 0.1511 | 0.1507 | 0.1504 | −0.00056 (t −2.59) |
| SOG 4+ | 9.78% | 8.88% | 0.0811 | 0.0810 | — | −0.00015 (t −1.26) |

The attempt-volume gain is real and replicates CLA-149. On the 2,499 rows that have a pre-game production pmf, production beats the SOG-only baseline (Brier on 1+/2+/3+: 0.1805 / 0.2162 / 0.1527 vs 0.1822 / 0.2184 / 0.1529).

**Calibration at the top (attempts model, 1+ SOG):**

| Bucket | n | Mean claim | Hit | Gap |
|---|---|---|---|---|
| `pc` ≥ 0.85 | 1,896 | 89.92% | 89.82% | −0.10 pp |
| `pc` ≥ 0.90 | 831 | 93.11% | 91.34% | −1.77 pp (≈ 1.8 SE) |

Poisson is slightly overconfident at the very top, a known overdispersion effect and not a direction effect. Any NHL 1+ SOG floor claimed above 93% should be haircut toward 91%; this repeats a known lesson.

### 4.3 Direction features (as-of, shrunk)

- `f_hi` = `(hi_h + 10·L_hi)/(miss_h + 10) − L_hi`: high-miss share of misses, relative to the league (league ≈ 0.172).
- `f_sh` = `short_h / fen_h`: short-miss rate. Zero for 54% of rows, so the test is zero vs positive.
- `f_po` = `(iron_h + 20·L_po)/(fen_h + 20) − L_po`: posts and crossbars per unblocked attempt.
- `f_hir` = `hi_h / fen_h`: raw high misses per unblocked attempt (direction mixed with accuracy).
- Accuracy and volume controls: `f_acc` (shrunk on-net share minus league), `f_blk` (blocked share).

Tercile cut-points come from the train period. The test residual is `y − p_model`. The t-stat is for the T3 − T1 residual difference, paired by game day (30 days).

**Against the SOG-only baseline (`pb`).** Accuracy and blocking matter; this is the volume story.

| Feature | Leg | Test residual T1 / T2 / T3 (pp) | n | t (T3−T1) |
|---|---|---|---|---|
| `f_acc` (on-net share) | 2+ | +3.6 / −1.2 / −3.0 | 2,825 / 2,395 / 2,762 | **−4.44** |
| `f_acc` | 3+ | +4.1 / −0.8 / −1.4 | same | −2.65 |
| `f_blk` (blocked share) | 2+ | −2.0 / −0.3 / +2.0 | 2,653 / 2,917 / 2,412 | 2.24 |
| `f_hir` | 2+ | −2.3 / +0.1 / +1.1 | 1,947 / 3,604 / 2,431 | 3.27 |
| `f_hi` (direction only) | 1+ | −2.5 / −1.4 / −0.8 | 2,559 / 2,682 / 2,741 | 2.51 |
| `f_hi` | 2+ | −0.3 / −0.9 / +0.7 | same | 2.45 (non-monotone) |
| `f_sh` (short) | 1+ / 2+ / 3+ | — | 4,336 / 3,646 | 1.07 / −0.00 / 0.88 |
| `f_po` (iron) | 1+ / 2+ / 3+ | — | 2,430 / 2,556 / 2,996 | 0.98 / 1.71 / 1.58 |

Players who miss or get blocked a lot beat a SOG-only model next game, because their misses regress while their volume persists. Once the model counts attempts, the accuracy and blocking effects mostly vanish.

**Against the attempts control (`pc`).** This is the direction test proper.

| Feature | Leg | Residual T1 / T2 / T3 (pp) | t |
|---|---|---|---|
| `f_hi` | 1+ | −2.56 / −1.52 / −1.08 | 2.36 |
| `f_hi` | 2+ | −0.14 / −0.76 / +0.55 | 2.23 (non-monotone) |
| `f_hi` | 3+ | +1.27 / +0.51 / +0.85 | 0.38 |
| `f_sh` | 1+ / 2+ / 3+ | — | 1.04 / −0.08 / 0.77 |
| `f_po` | 1+ / 2+ / 3+ | — | 0.58 / 1.10 / 1.23 |
| `f_po` → goal 1+ (vs shrunk goal rate) | goal | −0.27 / −0.18 / −0.02 (hit 14.7 / 14.8 / 16.9%) | 0.77 |
| `f_hi` inside `pc` ≥ 0.85, 1+ SOG | 1+ | −1.48 / +0.87 / +0.17 (n 591 / 679 / 626) | 1.41 |

**Against production (`prod`, 2,499 test rows with a pre-game pmf).**

| Feature | Leg | Residual T1 / T2 / T3 (pp) | n | t |
|---|---|---|---|---|
| `f_hi` | 1+ | **−1.71 / +2.12 / +2.90** | 798 / 851 / 850 | **2.90** |
| `f_hi` | 2+ | +0.65 / +2.89 / +3.66 | same | 2.29 |
| `f_hi` | 3+ | +2.26 / +2.40 / +1.42 | same | 0.36 |
| `f_hir` | 1+ / 2+ / 3+ | — | 602 / 1,123 / 774 | 2.36 / 2.47 / −0.66 |
| `f_po` | 1+ / 2+ / 3+ | — | — | −1.07 / 0.28 / 0.33 |
| `f_sh` | 1+ / 2+ / 3+ | — | — | 0.11 / 0.14 / 1.60 |

Production's 85%+ 1+ SOG pool (474 legs; 89.87% hit vs 89.41% claim):

| `f_hi` tercile | n | Hit | Claim | Gap |
|---|---|---|---|---|
| T1 (wide-missers) | 142 | 88.03% | 89.45% | −1.42 pp |
| T2 | 156 | 89.74% | 89.19% | +0.55 pp |
| T3 (high-missers) | 176 | 91.48% | 89.57% | +1.91 pp |

T3 − T1 is +3.3 pp, with SE ≈ 3.4 pp, so t ≈ 1.0.

### 4.4 Reading

- **The direction lead is consistent in sign across three controls and the train period.** On 1+ SOG the train shift vs `pb` was −2.4 / −2.1 / −1.4 pp, the same ordering. All three controls score the same outcomes, though, so the consistency is not three independent confirmations.
- **It is small:** about 2–4 pp between extreme terciles on 1+ SOG floors, and about 1 SE on the 85%+ pool that matters.
- **Plausible mechanism, to be checked:** wide misses come from sharp angles and the perimeter, which are low-percentage locations that recur; high misses come from slot shots aimed at the corners. If so, the real feature is *shot location*, and direction is only a proxy for it. Test this by adding as-of mean shot distance and angle (`xCoord`, `yCoord` are on every shot event) as a control; see §6.1.
- **The underthrow analog is dead.** `short` misses are rare (3.3% of misses), unstable (r = 0.12) and null against every control.
- **Iron is luck.** Post and crossbar hits do not predict future SOG or goals.

### 4.5 Team level: tail-total boosters

For the 463 games where both teams had at least 8 prior games, I took the combined as-of high-miss share of the two teams:

| Period | T1 / T2 / T3 mean total goals | n | 10+ goal games | t (T3−T1) |
|---|---|---|---|---|
| Train (to Nov 21) | 6.65 / 6.56 / 6.12 | 79 / 78 / 78 | 6 / 6 / 8 | −1.35 |
| Test (Nov 22 – Dec 22) | 5.74 / 5.96 / 6.69 | 58 / 85 / 85 | 0 / 7 / 12 | +2.45 |

The sign reverses between periods, and the correlation with as-of goals-for rate is −0.05. **Noise. Do not use it to vet NHL NO Over 9.5 boosters.** Side note: the naive Poisson total baseline (constant prior of 3.05 goals per team) under-predicted 7+ in the test period (45.2% hit vs 35.1% predicted). Team-total models must use a rolling league scoring prior; existing booster vetting already uses market lines, so nothing changes there.

---

## 5. Concrete output: shadow feed spec

### 5.1 Feature definitions (exact)

For a skater *i* and slate date *D* (PT), over skater games on dates < *D*, excluding shootouts:

| Name | Definition |
|---|---|
| `n_prior` | Games played |
| `sog_h`, `miss_h`, `blk_h` | SOG (incl. goals); missed shots (all reasons); own attempts blocked |
| `hi_h` | Misses with reason ∈ {`above-crossbar`, `high-and-wide-left`, `high-and-wide-right`} |
| `wide_h` | Misses with reason ∈ {`wide-left`, `wide-right`} |
| `short_h` | Misses with reason `short` |
| `iron_h` | Misses with reason ∈ {`hit-left-post`, `hit-right-post`, `hit-crossbar`} |
| `L_*` | League totals for the skater's group (F, D) through *D* − 1 |
| `lambda_att` | `((sog_h+miss_h+blk_h) + 5·L_att/L_n)/(n_prior+5) × (sog_h + 100·L_sog/L_att)/((sog_h+miss_h+blk_h)+100)` |
| `hi_share_shr` | `(hi_h + 10·L_hi/L_miss)/(miss_h + 10)` |
| `hi_share_rel` | `hi_share_shr − L_hi/L_miss` |
| `missdir_tier` | `WIDE` if `hi_share_rel ≤ −0.032`; `HIGH` if `hi_share_rel > +0.019`; else `MID` (train cut-points, frozen) |

### 5.2 Shadow flag and schema

**Flag `NHL_MISSDIR_FLOOR_TILT`:** applies to NHL SOG 1+ and 2+ YES floors and Dabble SOG "More" legs at or below 2.5. `WIDE` → shadow adjustment −1.5 pp; `HIGH` → +1.5 pp. **The adjustment is logged only; it is never applied.**

Schema `cla499.nhl_missdir.v1`, one JSON line per skater-leg. Field names follow the CLA-218 shadow layout:

```json
{
  "schema_version": "cla499.nhl_missdir.v1",
  "generated_at_utc": "2026-12-28T20:15:00Z",
  "sport": "NHL",
  "slate_date_pt": "2026-12-28",
  "game_id": "2026020612",
  "start_utc": "2026-12-29T00:00:00Z",
  "player_id": 8478402,
  "team": "EDM",
  "applies_to": {"market": "SOG", "rung": 2, "side": "yes", "venue": "dabble|kalshi"},
  "asof_through_pt": "2026-12-27",
  "features": {
    "n_prior": 36, "att_h": 214, "sog_h": 118, "miss_h": 52, "blk_h": 44,
    "hi_h": 11, "wide_h": 36, "short_h": 2, "iron_h": 3,
    "lambda_att": 3.18, "hi_share_shr": 0.208, "hi_share_rel": 0.036
  },
  "missdir_tier": "HIGH",
  "p_model_prod": 0.903,
  "p_ask": null,
  "leg_adjust_pp": 1.5,
  "action": "SHADOW_ONLY",
  "promoted": false,
  "max_stake_change_usd": 0.0,
  "flags": ["NHL_MISSDIR_FLOOR_TILT"],
  "notes": "CLA-499 lead; t 2.4-2.9 in-sample walk-forward; not promoted"
}
```

The player and numbers above are illustrative, not computed.

### 5.3 Prototype (Python port of the jq stages; **unexecuted**, because python3 was refused in this runner)

```python
"""cla499_nhl_missdir_shadow.py: research-only shadow writer. Never imported by live code."""
import json, math, glob, collections, datetime as dt

HIGH = {"above-crossbar", "high-and-wide-left", "high-and-wide-right"}
WIDE = {"wide-left", "wide-right"}
IRON = {"hit-left-post", "hit-right-post", "hit-crossbar"}
CUT_LO, CUT_HI = -0.032, 0.019            # frozen train cut-points (CLA-499 §4.3)
SHOT_KEYS = {"shot-on-goal", "goal", "missed-shot", "blocked-shot"}

def pt_date(start_utc: str) -> str:
    t = dt.datetime.fromisoformat(start_utc.replace("Z", "+00:00")) - dt.timedelta(hours=8)
    return t.date().isoformat()

def skater_rows(pbp: dict):
    plays = [p for p in pbp["plays"]
             if p["periodDescriptor"]["periodType"] != "SO" and p["typeDescKey"] in SHOT_KEYS]
    for r in pbp["rosterSpots"]:
        if r["positionCode"] == "G":
            continue
        pid = r["playerId"]
        ev = [p for p in plays
              if (p["details"].get("shootingPlayerId") or p["details"].get("scoringPlayerId")) == pid]
        reasons = [p["details"].get("reason", "") for p in ev if p["typeDescKey"] == "missed-shot"]
        yield {
            "g": pbp["id"], "pd": pt_date(pbp["startTimeUTC"]), "p": pid,
            "grp": "D" if r["positionCode"] == "D" else "F",
            "sog": sum(p["typeDescKey"] in ("shot-on-goal", "goal") for p in ev),
            "blk": sum(p["typeDescKey"] == "blocked-shot" for p in ev),
            "miss": len(reasons),
            "hi": sum(x in HIGH for x in reasons), "wide": sum(x in WIDE for x in reasons),
            "short": sum(x == "short" for x in reasons), "iron": sum(x in IRON for x in reasons),
        }

def asof_states(rows):
    """Yield (row, player_history, league_group_totals) using only earlier PT dates."""
    zero = lambda: collections.Counter()
    P, L = collections.defaultdict(zero), {"F": zero(), "D": zero()}
    by_day = collections.defaultdict(list)
    for r in rows:
        by_day[r["pd"]].append(r)
    for day in sorted(by_day):
        snap = [(r, dict(P[r["p"]]), dict(L[r["grp"]])) for r in by_day[day]]
        yield from snap
        for r in by_day[day]:                      # update after the whole day is emitted
            h = P[r["p"]]; h["n"] += 1
            for k in ("sog", "blk", "miss", "hi", "wide", "short", "iron"):
                h[k] += r[k]; L[r["grp"]][k] += r[k]
            L[r["grp"]]["n"] += 1

def features(h, L):
    n = h.get("n", 0)
    if n < 5 or L.get("n", 0) == 0:
        return None
    att_h = h.get("sog", 0) + h.get("miss", 0) + h.get("blk", 0)
    L_att = L["sog"] + L["miss"] + L["blk"]
    lam = ((att_h + 5 * L_att / L["n"]) / (n + 5)) * ((h.get("sog", 0) + 100 * L["sog"] / L_att) / (att_h + 100))
    L_hi = L["hi"] / max(L["miss"], 1)
    hs = (h.get("hi", 0) + 10 * L_hi) / (h.get("miss", 0) + 10)
    rel = hs - L_hi
    tier = "WIDE" if rel <= CUT_LO else ("HIGH" if rel > CUT_HI else "MID")
    return {"n_prior": n, "lambda_att": round(lam, 4), "hi_share_shr": round(hs, 4),
            "hi_share_rel": round(rel, 4), "tier": tier}

def poisson_tail(lam: float, k: int) -> float:
    return 1.0 - sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k))

def shadow_adjust_pp(tier: str) -> float:
    return {"WIDE": -1.5, "HIGH": 1.5}.get(tier, 0.0)   # logged, never applied
```

Unit-test targets (from the jq goldens in §9): 21,600 skater rows from the 600 files; miss totals hi 2,934, short 567, wide 12,161, iron 1,120, other 318; 17,646 rows with `n_prior ≥ 5`; train cuts of `f_hi` = [−0.0319, 0.0192].

### 5.4 Promotion criteria (all required; Blaine signs off before any live use)

1. **Forward-only data:** games after the shadow feed starts (holdout sealed from Dec 27), scored only after each slate settles.
2. **Leg class:** production-claimed NHL SOG 1+/2+ floors at ≥ 85%, and Dabble SOG More legs.
3. **Effect:** `HIGH` − `WIDE` hit-rate contrast, measured against production's claim, ≥ +2.5 pp with **forward t ≥ 3.0** clustered by game day. At the CLA-499 effect size that needs roughly 2,500 flagged 85%+ legs per extreme tier, so expect **months, not weeks**.
4. **Value beyond controls:** the gain survives adding as-of shot distance/angle and attempts per 60 to the control (§6.1). If distance absorbs it, promote distance, not direction.
5. **Calibration:** the adjusted claim's Brier on the forward set beats production with paired t ≥ 3.0 and does not worsen the ≥ 90% bucket's calibration gap.
6. **Ledger:** every variant (cut-points, shrink weights, rungs) is logged in the multiple-testing ledger; this brief logs 74.
7. **Placement:** first as a **ranking tie-break** between otherwise equal 1+ SOG candidates on a Dabble slip (never a stake change), then paper-test on single contracts if a Kalshi shots series appears.

---

## 6. Test plans for the other sports and follow-ups

### 6.1 NHL follow-up (highest value, about 1 hour of jq)
- Add as-of shot distance and angle per skater (`xCoord`, `yCoord`, normalised by `homeTeamDefendingSide`; see `research/nhl/cos061_nhl_tactical_specs_2026-12-23.md:46`). Re-run §4.3 with `f_hi` against `pc` + distance. **Prediction: distance absorbs most of the `f_hi` signal.**
- Goalie mirror (EE² axis 3): the share of opponents' misses that go high, faced by a goalie (rebound control/positioning), against saves floors. This has no Kalshi market, so it is low priority.
- Arena scorer bias (NHL-03): wide vs high labels may differ by arena scorer, the way SOG counts do. Check reason shares by venue before trusting any player-level direction feature.

### 6.2 NFL (unchanged from CLA-128/313/407)
- True labels need a scraper: PFF player passing pages (existing subscription) or film charting. Until then, **no further stand-in tests**; four briefs have found nothing.
- When labels exist, test overthrow share (deep incompletions/INT risk → receiver yards NO ceilings) vs underthrow share (short-catchable → receptions floors) against CPOE + aDOT, on 2022–2026 via the CLA-128 tercile harness (P3).

### 6.3 NCAAF
- Stand-in (ESPN `short|deep` × side on incompletions) exists for 313 games. The NFL analog was null, Kalshi NCAAF player coverage is thin, and the season is in bowls (opt-out noise, CLA-029). **Do not schedule.**

### 6.4 MLB (spring 2027)
- Pull Statcast pitch-level per D-01 (CLA-063). Define per pitcher: `miss_up_middle` = share of non-competitive or mistake pitches in zones 1–3 middle-up (heart-high), and `arm_side_miss` = mean `plate_x` signed by `p_throws` on fastballs outside the zone; for batters, use `miss_distance` sign on whiffs.
- **Hypothesis with the most expected impact:** pitchers whose misses run up and over the plate allow fat-tail run innings, which matters for game-total Over tails and for NO Over boosters. Pitchers who miss down and arm-side give walks but few HR, so their K floors are safer. Test against CSW % (MLB-01) and zone % as controls, walk-forward by month, on K floor and HR-allowed legs.
- Expected effect size: 1–3 pp on tail totals, unknown on K floors.

### 6.5 NBA and NCAAB
- No direction data exists publicly. The outcome that direction would drive (rebound length) is already measured directly by rebound-chance data (NBA-01/02). **Not worth a scraper.** NCAAB stays excluded from live tickets.

---

## 7. Red-team audit (Maya)

### 7.1 What could make the NHL lead fake
- **Shared outcomes:** the three controls (`pc`, `pa`, `prod`) are scored on overlapping legs, so the consistent sign is one result seen three ways.
- **Selection inside the 85%+ pool:** high-miss shooters may be the high-volume first-unit power-play shooters. If production under-weights PP time, `f_hi` would be proxying PP usage. **Check:** stratify by as-of PP-SOG share (`ppsog` is in the extract) before forward use.
- **Overdispersion:** the Poisson controls (`pb`, `pc`) overstate 1+ SOG (75.0% claimed vs 73.5% hit). Any feature correlated with game-to-game variance can look predictive on 1+ against a Poisson control. Production, which is not plain Poisson, still shows the pattern, which argues against this explanation but does not rule it out.
- **Scorer labeling:** miss reasons are typed by arena scorers. If some arenas label high more often and their home skaters also shoot more, `f_hi` carries an arena effect.
- **Small production join:** 2,499 test rows, and only 474 at 85%+.

### 7.2 What this brief does **not** show
- No price-relative result: there is no Kalshi NHL shots market in the ledger or tracker, so nothing here is EV against an ask.
- No Dabble SOG grading: Dabble SOG legs (55–70% lines; 148 in CLA-239) were not re-joined here.
- One season only (the play-by-play cache for 2023–2025 is gzipped, and decompression was refused in this runner).

### 7.3 Multiple-testing ledger entries (74 tests this brief)

| Family | Tests |
|---|---|
| Tercile vs `pb` (6 features × 4 rungs) | 24 |
| Brier `pa` vs `pb` (4 rungs) | 4 |
| Tercile vs `pa` (5 features × 3 rungs) | 15 |
| Brier `pc` vs `pb` (4 rungs) | 4 |
| Tercile vs `pc` (3 features × 3 rungs) + posts → goals + 85% pool | 11 |
| Team totals (high share, on-net share, train/test t) | 3 |
| Tercile vs production (4 features × 3 rungs) + 85% pool | 13 |
| **Total** | **74** |

The Bonferroni bar at α = 0.05 two-sided for 74 tests is |t| ≈ 3.4. Only the volume results clear it (`f_acc` vs `pb` at −4.44), and those are CLA-149 replications. The split-half correlations (§3) are descriptive and not counted.

### 7.4 Rule compliance
- Core six sports only.
- *PROT stays mandatory on YES player props. Nothing here proposes an unprotected leg, a NO player ceiling, or a tighter rung.
- Dabble slips stay at exactly 16 legs. The flag is only a tie-break inside a 16-leg build.
- No change to stakes: `max_stake_change_usd` = $0.00.

---

## 8. Open exploration (Sora): three non-consensus hypotheses from this data

1. **Shot location may be what direction is standing in for.** If wide misses mark perimeter shooters, a skater's *share of attempts from the slot* should predict 1+ SOG floors beyond attempts, and better than direction does. This is a testable, cheap §6.1 extension. → Queue for Devon; Maya checks the arena-scorer bias first.
2. **Miss reason as a game-state sensor (live).** Late in games, trailing teams shoot from distance (more wide misses), while leading teams shoot less. A live in-game ratio of wide misses to SOG could flag "volume without danger". That might suit live NO Over total legs (Over priced on shot counts that aren't dangerous). This is a live-tape idea; CLA-124 notes the tape's stale-score trap.
3. **MLB command-miss direction as a tail-total booster filter (2027).** The "overthrow" of pitching is the mistake pitch up and over the plate. Pitchers whose misses run up-middle should fatten the run-total right tail. This could become an independent filter for NO Over game-total boosters: a NO Over leg is safer when both starters miss down and arm-side. Needs the Statcast pull.

These three are appended in spirit to `research/dreamer/CONTRARIAN_BACKLOG.md`. **This brief did not edit that file**; per the brief, only this report and the scripts folder were written.

---

## 9. Reproducibility (inline jq, as run)

Every output is in `research/claude_architect/reports/CLA-499_scripts/`:

| File | Contents |
|---|---|
| `nhl_skater_games.jsonl` | 21,600 skater-games: `g, d, tm, home, p, pos, nm, sog, gl, blk, hi, sh, wd, po, ot, ppsog` |
| `nhl_asof.jsonl` | Same rows plus `pd` (PT date), `grp`, as-of player history `h` and day-lagged league totals `L` |
| `nhl_pred.jsonl` | 17,646 rows with `n_prior ≥ 5`: `lb, la, pb[1..4], pa[1..4], y[1..4], pg, yg`, features `f_acc, f_hi, f_sh, f_po, f_blk, f_hir` |
| `nhl_tercile_results.jsonl` | §4.3 table vs `pb` (24 rows) |
| `nhl_corsi_control_results.json` | §4.2/§4.3 vs `pc`, posts → goals, 85%/90% pools |
| `nhl_vs_production_results.json` | §4.3 vs production pmf (CLA-239 replay join) |

**Stage A (extract), one line:**

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $g | ($g.plays | map(select(.periodDescriptor.periodType != "SO" and (.typeDescKey=="shot-on-goal" or .typeDescKey=="goal" or .typeDescKey=="missed-shot" or .typeDescKey=="blocked-shot")) | {k:.typeDescKey, s:(.details.shootingPlayerId // .details.scoringPlayerId), r:(.details.reason // ""), sc:.situationCode, x:.details.xCoord, y:.details.yCoord})) as $P | $g.rosterSpots[] | select(.positionCode != "G") | . as $r | [$P[] | select(.s == $r.playerId)] as $e | {g:$g.id, d:$g.startTimeUTC, tm:$r.teamId, home:($r.teamId==$g.homeTeam.id), p:$r.playerId, pos:$r.positionCode, nm:($r.firstName.default+" "+$r.lastName.default), sog:([$e[]|select(.k=="shot-on-goal" or .k=="goal")]|length), gl:([$e[]|select(.k=="goal")]|length), blk:([$e[]|select(.k=="blocked-shot")]|length), hi:([$e[]|select(.k=="missed-shot" and (.r|test("high|above")))]|length), sh:([$e[]|select(.k=="missed-shot" and .r=="short")]|length), wd:([$e[]|select(.k=="missed-shot" and (.r|test("^wide")))]|length), po:([$e[]|select(.k=="missed-shot" and (.r|test("^hit-")))]|length), ot:([$e[]|select(.k=="missed-shot" and (.r=="failed-bank-attempt" or .r==""))]|length), ppsog:([$e[]|select((.k=="shot-on-goal" or .k=="goal") and .sc != "1551")]|length)}' > nhl_skater_games.jsonl
```

**Stage B (as-of, day-lagged):**

```
jq -n -c '[inputs] | map(. + {pd: (((.d|fromdateiso8601) - 28800) | strftime("%Y-%m-%d")), grp:(if .pos=="D" then "D" else "F" end)}) | group_by(.pd) | reduce .[] as $day ({P:{}, L:{F:{n:0,sog:0,fen:0,att:0,gl:0,hi:0,po:0,miss:0}, D:{n:0,sog:0,fen:0,att:0,gl:0,hi:0,po:0,miss:0}}, out:[]}; . as $s | .out += ($day | map(. + {h:($s.P[(.p|tostring)] // {n:0,sog:0,hi:0,sh:0,wd:0,po:0,ot:0,blk:0,gl:0,pp:0}), L:$s.L[.grp]})) | reduce $day[] as $r (.; .P[($r.p|tostring)] |= ((. // {n:0,sog:0,hi:0,sh:0,wd:0,po:0,ot:0,blk:0,gl:0,pp:0}) | .n += 1 | .sog += $r.sog | .hi += $r.hi | .sh += $r.sh | .wd += $r.wd | .po += $r.po | .ot += $r.ot | .blk += $r.blk | .gl += $r.gl | .pp += $r.ppsog) | ($r.hi+$r.sh+$r.wd+$r.po+$r.ot) as $m | .L[$r.grp] |= (.n += 1 | .sog += $r.sog | .miss += $m | .fen += ($r.sog+$m) | .att += ($r.sog+$m+$r.blk) | .gl += $r.gl | .hi += $r.hi | .po += $r.po))) | .out[] | del(.nm)' nhl_skater_games.jsonl > nhl_asof.jsonl
```

**Stage C (predictions):** the Poisson tail is `def ptail(l; k): 1 - ([range(0;k)] | map(pow(l; .) * ((0 - l)|exp) / (reduce range(1; .+1) as $i (1; . * $i))) | add // 0);`, applied to the λ definitions in §4.1. Note that jq needs `(x|exp)` rather than `exp(x)`.

**Stage D (tercile and day-clustered t):** cut-points `[s[n/3], s[2n/3]]` over train values; tercile `v ≤ c0 → 0, v ≤ c1 → 1, else 2`. For each test day with both extreme terciles present, take the mean residual of T3 minus that of T1, then t = mean / (sd/√days).

**Golden values for tests:** 21,600 / 600 / 833 (rows / games / skaters); SOG 32,943; hi 2,934; short 567; wide 12,161; iron 1,120; other 318; blocked 17,946; 17,646 rows with n ≥ 5; test 7,982 rows over 30 days; `pc − pb` Brier on 2+ = −0.00122.

---

## 10. Bottom line for Blaine

- **Live tickets:** no change. No NHL shots market sits on Kalshi tickets, and no direction rule clears the bar in any sport.
- **What carried over:** NHL is the one sport that labels miss direction. Direction is mostly random from game to game. What does carry over is volume: shot *attempts* predict SOG legs better than past SOG, which is already known (CLA-149) and already reflected in production.
- **One lead to watch, shadow only:** skaters who mostly miss wide hit 1+ SOG floors about 1.5 pp below claim, and those who mostly miss high about 1.9 pp above. Today it is a possible Dabble tie-break, nothing more. It needs a forward t ≥ 3.0 and must survive a shot-distance control before Blaine sees a promotion request.
- **Next research:** the NHL shot-distance control (§6.1), then MLB command-miss direction when Statcast data returns in spring 2027 (§6.4). Stop running NFL stand-in tests until real overthrow/underthrow labels exist.

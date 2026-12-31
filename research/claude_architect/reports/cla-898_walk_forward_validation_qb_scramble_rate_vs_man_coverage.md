# CLA-898 — Walk-forward validation, pass 4: QB scramble rate vs man coverage

Chief Quant & Pre-Live Auditor (Claude). Written December 30, 2026, about 3:45 AM PT. Research only: no database, production file, order, RFQ, daemon, git state or secret was touched, and no result for a game dated December 27, 2026 or later was read (the builders drop those games before reading any score). Catalog item NFL-06 (`research/discovery/niche_micro_stats_catalog.md:44`). Seventh brief on this stat, after CLA-132, CLA-222, CLA-317, CLA-411, CLA-503 and CLA-596.

## Executive summary

1. **Verdict: reject, for the fourth time. Keep `p_shift = 0`.** Scramble rate, the defence scramble index and their interaction made the quarterback rushing ladder slightly worse under every protocol tried: season folds (+0.00037 Brier, t 1.28), a new weekly rolling-origin refit (+0.00025, t 0.98), and on top of a new walk-forward recalibration layer (+0.00022, t 0.79). 19,200 rung outcomes, 2,400 starts, 2022–2026.
2. **This is the first pass run in Python from source files.** The rebuilt panel reproduces CLA-132 (2026 ladder probabilities correlate 0.9999; defence persistence 0.011 against 0.023; quarterback persistence 0.47 both).
3. **True 2026 scramble flags add nothing over the label-free count.** The two agree at r 0.91 per game. Features built from true flags worsened the in-season Brier (+0.0041, z 2.0). With true flags, what a defence allows still does not persist (r 0.04; split-half across 32 defences 0.05).
4. **Man coverage has a small main effect and no interaction.** Against 2025-label man-heavy defences, 2026 quarterbacks scrambled 9% above expectation, gained 8.3 yards a scramble against 7.2 versus zone-heavy, and ran 1.5 yards per SD above their own average (z 1.8). The interaction with the quarterback's scramble rate is z 0.4 to 1.1. A walk-forward man offset made Brier worse (+0.0008, z 0.5).
5. **90%+ legs are not improved.** Floors the add-on dropped hit 94.1% (51) and the ones it added hit 93.8% (64). NO ceilings added hit 93.5% against 91.8% for those dropped (232 each, z about 0.7).
6. **Protected star floors: no supply.** The ladder rated one quarterback rushing floor at 90%+ in all of 2026 and none at 95%+ since 2022. This stat cannot produce a `*PROT` YES floor at the 96c standard.
7. **Leads kept in shadow, none promotable:** NO ceilings against man-heavy defences run 3 to 4 points below those against zone-heavy defences in two separate panels (pooled z about −1.5); total floors 21 under the close hit 98.9% when both starters are top-third scramblers against 95.4% otherwise (z 2.2, fails the multiple-testing bar); top-tenth scramblers leave games early 4.5% of the time against 1.1% (z 3.8).
8. **Spread-tail boosters by scramble group are null** (6 spread leg types × 3 groups, largest |z| 1.5).
9. **Money:** $0 added to or removed from any ticket. Nothing here is live.

Evidence labels: **[M]** measured in this run (program and output file named), **[C]** cited from an earlier report, **[P]** proposed, not tested, **[H]** hypothesis.

---

## 1. What this pass adds

| Earlier pass | What it could not do | What pass 4 did |
|---|---|---|
| CLA-132 (walk-forward, reject) | Ran in `jq` only; prototype Python never executed; season folds only | Rebuilt the whole panel in Python from CSV; added weekly rolling-origin refits and a walk-forward recalibration layer |
| CLA-317 (leg rules) | Found the ladder over-rates NO ceilings under the 50 rung and the right tail, but did not test a fix | Tested whether recalibration removes those faults and whether the add-on helps once they are fixed |
| CLA-411 (post-mortem) | Tested 2026 true scramble counts against man labels at team-game level | Tested scramble yards, 10+ yard scrambles, rung outcomes, 90%+ legs and a walk-forward offset against man labels at starter level |
| CLA-132 / CLA-317 | Logged two tail-total leads without a walk-forward bonus test on a shared harness, and no spread legs | Re-tested both leads on one harness, added 2021 as a fold neither had used, added six spread-tail legs |
| All | "Expected starter" or "finished the game" panels | Official starters (`home_qb_id` / `away_qb_id`), early exits included |

**Files that were gone.** The play-level man/zone parquet (`research/nfl_specialist/ns9_cos028/raw/pbp_participation_{2023,2024,2025}.parquet`) and the large extracts in `CLA-132_scripts/`, `CLA-222_scripts/` and `CLA-317_scripts/` (`wf2.jsonl`, `qf2.jsonl`, `mctx.json`, `sctx.json`, `qr_legs.jsonl`) are no longer on disk. Those folders were last modified at 3:14 to 3:18 AM PT today. `data/raw/ARCHIVED_TO_DRIVE.md` describes earlier cold-data offloads to Drive, which may be where these went; I did not confirm that. I did not restore anything: the brief limits this run to files on disk. Consequences:

- The 2023–2025 play-level man labels could not be re-read. The only man label used here is the 2025-season man z per defence, recovered from the `mz` field of `CLA-596_scripts/qb_live_join.jsonl` (all 32 defences; Denver, Philadelphia, Chicago, Detroit and Cleveland highest; Minnesota, Green Bay, Carolina, Las Vegas and New Orleans lowest, which matches CLA-317's ranking).
- Earlier man-label results are cited from the surviving cell file `CLA-317_scripts/res_man_cells.jsonl`.

---

## 2. Data, panel and timing guards [M]

Programs: `CLA-898_scripts/p01_build_wf.py`, `p02_true_man_boosters.py`, `p03_cells_shadow.py`. Outputs: `panel.jsonl`, `res_p01.json`, `res_p02.json`, `res_p03.json`, `shadow_cla898_2026_replay.jsonl`. All three programs run in seconds; no heavy compute was needed or submitted.

| Source (read-only, CSV / JSONL) | Use |
|---|---|
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Player box lines |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | Kickoff dates, official starters, closing spread and total, scores |
| `data/raw/nfl_v2/v3/pbp_teams.csv` | Team dropbacks for the label-free scramble count |
| `data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz` | True `qb_scramble`, scramble yards, kneels, dropbacks (2026 only; earlier seasons are not on disk at play level) |
| `CLA-596_scripts/qb_live_join.jsonl`, `rung2026.jsonl` | 2025-label man z per defence; CLA-132's 2026 ladder rows for the reproduction check |
| `CLA-132_scripts/kx16_qb_scored.jsonl` | Week 16 Kalshi quarterback rushing quotes, captured before kickoff |
| `CLA-317_scripts/res_man_cells.jsonl` | Earlier man-label leg cells |

**Panel.** 1,921 games from 2020 through December 25, 2026 (228 in 2026). 4,938 quarterback-game rows. One panel row per official starter with at least 4 prior qualifying games: **3,263 starts** (2020: 349, 2021: 514, 2022: 502, 2023: 501, 2024: 488, 2025: 511, 2026: 398). 520 starts were dropped for short history and 59 because the starter id had no box line. 169 rows are partial games (under 10 attempts or under 75% of team dropbacks); they stay in, because a builder cannot know before kickoff that the starter will finish.

**Feature definitions (all strictly before kickoff; `p01_build_wf.py:77-110`).**

| Name | Definition |
|---|---|
| Window | The quarterback's last 8 games with attempts + sacks ≥ 10, from this or the previous season, order key `season × 100 + week` strictly below the game scored; at least 4 required |
| `scr` (label-free count) | Team dropbacks − team attempts − team sacks, floored at 0, split by share of attempts + sacks |
| `sr8` | (Σ `scr` + 5) ÷ (Σ (attempts + sacks + `scr`) + 100) over the window |
| `ry8`, `rymd`, `car8` | Mean and median rushing yards, mean carries over the window |
| Defence scramble index `oadj8` | (scrambles allowed + 10) ÷ (expected + 10) over the defence's last 8 games; expected = opposing dropbacks × that starter's own as-of `sr8` |
| `zs`, `zo` | `(sr8 − 0.0507) / 0.0214`, `(oadj8 − 1) / 0.1765` (CLA-132 constants; missing index → 0) |
| Scramble bucket | Thirds of `sr8` with cut points from all starts in earlier seasons. 2026: low under 0.0386, high from 0.0566, top tenth from 0.0796 |
| `man_prev_z` | Defence's 2025 man share of labelled plays, standardised across 32 defences [C: CLA-317]. Man-heavy at z ≥ +0.43, zone-heavy at z ≤ −0.43, fixed in advance |
| Ladder vector, rung `k` | `[1, lr, lr², lm, c8, lk, lr·lk]` with `lr = ln((k+3)/(max(ry8,0)+3))`, `lm` the same on `rymd`, `c8 = ln(1+car8) − 1.45`, `lk = ln(k/25)`; rungs 10, 15, 20, 25, 30, 40, 50, 60; outcome = rushing yards ≥ k |

**Reproduction check against CLA-132.** 3,160 of the 3,280 surviving 2026 ladder rows match a row here. Probabilities correlate 0.9999 (mean absolute difference 0.008), `ry8` is identical, and no outcome differs. `sr8` has mean 0.0504 and SD 0.0213 (CLA-132: 0.0507, 0.0214). One difference: my defence index is not the same build as CLA-132's (mean absolute gap 0.35 in `zo`), though its SD (0.177) and persistence match.

**Timing guards.** Features use only earlier games. Every fit trains on rows strictly before the scored season or week. Bucket cuts, base rates and bonuses come from earlier seasons. Standard errors cluster on season-week. Games dated 2026-12-27 or later are filtered at load (`p01_build_wf.py:18,24`); the two December 26 games have no score in the file and drop out too.

---

## 3. Walk-forward ladders [M]

Three protocols, each with three models (base; + `zs`; + `zs`, `zo`, `zs·zo`):

- **Season folds** (CLA-132's protocol): train on seasons before S, score S, for 2022–2026.
- **Weekly rolling origin** (new): refit before every week from 2021 Week 1 on all earlier rows.
- **Recalibrated** (new): a logistic recalibration of the weekly base by rung group (10–20, 25–40, 50–60), fitted each week on earlier out-of-sample weekly predictions only, with and without the add-on terms (`p01_build_wf.py:224-241`).

### 3.1 Scores, 2022–2026, 19,200 rung outcomes

| Model | Brier | Log loss | Calibration error |
|---|---:|---:|---:|
| Season, base | 0.12892 | 0.39831 | 0.0078 |
| Season, + scramble rate | 0.12904 | 0.39864 | 0.0083 |
| Season, + scramble, defence index, interaction | 0.12929 | 0.39938 | 0.0100 |
| Weekly, base | 0.12898 | 0.39850 | 0.0082 |
| Weekly, + scramble rate | 0.12909 | 0.39881 | 0.0081 |
| Weekly, + all three | 0.12923 | 0.39923 | 0.0091 |
| Recalibrated, base | 0.12897 | 0.39835 | 0.0087 |
| Recalibrated, + scramble rate | 0.12904 | 0.39855 | 0.0088 |
| Recalibrated, + all three | 0.12919 | 0.39893 | 0.0096 |

| Comparison (positive = add-on worse) | Brier change | SE | t |
|---|---:|---:|---:|
| Season: + scramble rate vs base | +0.000119 | 0.000092 | 1.30 |
| Season: + all three vs base | +0.000371 | 0.000289 | 1.28 |
| Weekly base vs season base | +0.000060 | 0.000071 | 0.84 |
| Weekly: + scramble rate vs base | +0.000109 | 0.000075 | 1.47 |
| Weekly: + all three vs base | +0.000252 | 0.000258 | 0.98 |
| Recalibrated base vs weekly base | −0.000008 | 0.000156 | −0.05 |
| Recalibrated: + scramble rate vs base | +0.000067 | 0.000056 | 1.19 |
| Recalibrated: + all three vs base | +0.000223 | 0.000284 | 0.79 |

The add-on never wins. By season (season folds) it is better in 2023 and 2026 and worse in 2022, 2024 and 2025. Refitting weekly instead of yearly does not help either. In the 2026 fold the fitted coefficients are close to zero: scramble rate 0.002, defence index 0.045, interaction 0.028.

### 3.2 Calibration by rung

| Rung | Hit | Season base | Recalibrated base |
|---:|---:|---:|---:|
| 10+ | 52.96% | 54.22% | 54.98% |
| 15+ | 42.96% | 42.09% | 43.09% |
| 20+ | 35.42% | 33.17% | 34.24% |
| 25+ | 28.42% | 26.49% | 27.79% |
| 30+ | 22.08% | 21.40% | 22.61% |
| 40+ | 14.08% | 14.36% | 15.39% |
| 50+ | 8.50% | 9.92% | 8.90% |
| 60+ | 4.83% | 7.01% | 6.26% |

2,400 starts per rung. The base under-rates the 20 and 25 rungs by about 2 points and over-rates 50 and 60 by 1.4 and 2.2. Recalibration closes the 20, 25 and 50 gaps, leaves 60 over-rated by 1.4, and over-shoots at 10 and 40. It does not change the Brier score.

### 3.3 Persistence [M]

| Quantity | n | Correlation with the next game |
|---|---:|---:|
| Quarterback `sr8` → next-game scramble rate | 3,094 | 0.466 |
| Defence scramble index → next-game allowed ÷ expected (label-free) | 3,092 | 0.011 |
| 2026, true flags: defence as-of allowed ÷ expected → next game | 328 | 0.039 |
| 2026, true flags: scramble yards allowed per dropback → next game | 328 | 0.003 |
| 2026, true flags: odd-game vs even-game allowance, 32 defences | 32 | 0.049 |

The defence half of the matchup carries no forward information, now confirmed with true play flags. This is the condition CLA-503 said to check first, and it fails again.

---

## 4. 90%+ legs: floors, NO ceilings, right tail [M]

One leg per start. Floor = highest rung rated at or above the threshold. NO ceiling = lowest rung whose NO probability is at or above it. `z` is (hit − mean probability) over a week-clustered SE.

### 4.1 Floors (protected star floors)

| Rating | Model | Legs | Hit | Mean probability | Brier |
|---|---|---:|---:|---:|---:|
| 85%+ | Season base | 283 | 87.6% | 87.1% | 0.1084 |
| 85%+ | Recalibrated base | 278 | 87.4% | 87.1% | 0.1102 |
| 90%+ | Season base | 144 | 90.3% | 91.3% | 0.0874 |
| 90%+ | Recalibrated base | 116 | 90.5% | 91.2% | 0.0864 |
| 90%+ | Recalibrated + add-on | 129 | 90.7% | 91.3% | 0.0850 |
| 95%+ | Season base | 0 | — | — | — |
| 95%+ | Recalibrated base | 2 | 2 of 2 | 95.5% | — |

Floors are calibrated but scarce, and the supply is shrinking:

| Season | Starts | Floors rated 85%+ | 90%+ | 95%+ |
|---|---:|---:|---:|---:|
| 2022 | 502 | 84 | 37 | 2 |
| 2023 | 501 | 64 | 32 | 0 |
| 2024 | 488 | 60 | 28 | 0 |
| 2025 | 511 | 47 | 18 | 0 |
| 2026 (to Dec 25) | 398 | 23 | 1 | 0 |

(Recalibrated base.) Of the 144 season-base floors at 90%+, 142 belong to top-third scramblers and 111 sit on the 10+ rung. By defence index the 90%+ floors hit 95.8% against leaky defences (48), 83.9% against middle ones (56) and 92.5% against stingy ones (40): no ordering. The cell the idea points at, high scrambler against a leaky defence, hit 95.7% (47 legs, z 1.5); the opposite cell hit 92.3% (39). In the 11 partial games the floor hit 63.6%.

**Does the add-on choose better floors?** No.

| Set (recalibrated, 90%+) | Legs | Hit | Mean probability |
|---|---:|---:|---:|
| Kept by both | 65 | 87.7% | 91.1% |
| Dropped by the add-on | 51 | 94.1% | 91.2% |
| Added by the add-on | 64 | 93.8% | 91.2% |

### 4.2 NO ceilings

| Rating | Model | Legs | Hit | Mean probability | z | Brier |
|---|---|---:|---:|---:|---:|---:|
| 85%+ | Season base | 2,054 | 87.4% | 88.5% | −1.64 | 0.1105 |
| 90%+ | Season base | 1,894 | 90.6% | 92.4% | −2.98 | 0.0854 |
| 90%+ | Recalibrated base | 1,969 | 91.6% | 92.5% | −1.63 | 0.0771 |
| 90%+ | Recalibrated + add-on | 1,969 | 91.8% | 92.5% | −1.31 | 0.0754 |
| 95%+ | Season base | 1,584 | 95.8% | 96.2% | −0.97 | 0.0405 |
| 95%+ | Recalibrated base | 1,652 | 96.2% | 96.4% | −0.45 | 0.0366 |

| 90%+ ceilings by cut | Season base: legs, hit / rated | Recalibrated: legs, hit / rated |
|---|---|---|
| Rung under 50 | 1,419, 89.6 / 92.5 (z −4.05) | 1,344, 90.8 / 92.4 (z −2.15) |
| Rung 50 or 60 | 475, 93.7 / 92.2 (z 1.42) | 625, 93.1 / 92.9 (z 0.26) |
| Low scramblers | 690, 90.1 / 92.7 (z −2.13) | 690, 91.7 / 92.5 |
| Middle | 712, 90.0 / 92.3 (z −2.31) | 720, 91.2 / 92.6 |
| High scramblers | 492, 92.1 / 92.1 | 559, 91.8 / 92.5 |
| Leaky defence index | 646, 89.9 / 92.4 (z −1.97) | 671, 91.1 / 92.6 |
| Middle index | 614, 91.7 / 92.5 | 643, 92.7 / 92.3 |
| Stingy index | 634, 90.2 / 92.4 (z −2.02) | 655, 91.0 / 92.6 |
| Partial games | 94, 98.9 / 92.4 | 97, 99.0 / 92.6 |

Readings:

- CLA-317's finding replicates: the base ladder over-rates NO ceilings under the 50 rung (z −4.05 here, −3.44 there). Recalibration halves the shortfall. Rungs 25, 30 and 40 stay short after it (89.6%, 88.1%, 90.7% against about 92% rated).
- The defence scramble index does not order ceilings: leaky and stingy are both short, the middle is fine.
- The shortfall did not show in 2026: recalibrated 90%+ ceilings hit 94.7% (342) against 92.6% rated, and under-50 ceilings hit 95.1% (226) against 94.0% at 50+ (116).
- An early exit helps a NO ceiling (99% in partial games), the mirror of the floor result.

**Does the add-on choose better ceilings?** Added legs hit 93.5% and dropped legs 91.8% (232 each). The difference is 1.7 points on a SE near 2.4.

### 4.3 Right-tail breakouts (YES at 40, 50, 60 with probability ≥ 5%)

| Cell | Season base: rows, hit / rated (z) | Recalibrated base | Recalibrated + add-on |
|---|---|---|---|
| All | 3,228, 18.6 / 21.3 (−2.94) | 3,178, 18.8 / 21.1 (−2.60) | 3,185, 18.7 / 21.4 (−2.91) |
| Top-tenth scramblers | 1,030, 26.0 / 33.2 (−3.95) | 1,025, 26.1 / 31.9 (−3.20) | 1,025, 26.1 / 32.7 (−3.59) |
| High scrambler × leaky defence | 858, 21.8 / 23.7 (−0.97) | 818, 22.4 / 23.7 (−0.64) | 852, 21.7 / 26.0 (−2.20) |
| High scrambler × stingy defence | 789, 18.9 / 24.3 (−2.99) | 768, 19.3 / 24.3 (−2.66) | 747, 19.8 / 22.5 (−1.39) |

The right tail stays over-rated after recalibration, most for the heaviest scramblers (−5.8 points). The leaky-versus-stingy gap points the way the idea predicts (about 3.7 points, z about 1.3), but the add-on over-corrects: it moves the over-rating from the stingy cell to the leaky cell rather than removing it. CLA-317's rule stands: no right-tail quarterback rushing leg on a model rating.

---

## 5. The exact feature on 2026: true scramble flags and man labels [M]

### 5.1 True flags against the label-free count

398 starts in 2026. 725 true scrambles against 692 from the label-free count (0.955); per-game correlation 0.907; as-of true rate against `sr8` 0.937. Scramble yards are 87.7% of starters' rushing yards (13.2 a game; designed runs net of kneels 2.6), which agrees with CLA-411.

Features built from true flags (prior 2026 games only, 236 starts, 1,888 rung rows) scored against the recalibrated ladder:

| Feature | Score-test z |
|---|---:|
| True scramble rate | −0.83 |
| True rate minus label-free rate | −0.48 |
| Designed-run yards per game | −0.19 |
| Scramble share of rushing yards | −1.24 (−1.73 at rungs 30+) |
| True rate × man z | 0.42 |

In-season walk-forward offsets made Brier worse: +0.0041 ± 0.0020 for the true-minus-label-free term and +0.0013 ± 0.0027 for share plus designed yards. The label-free count is good enough; buying or building true flags for earlier seasons would not change the answer.

### 5.2 Mechanism: does man coverage move scrambling?

Non-partial 2026 starts, defences split by their 2025 man z.

| Opponent | Starts | Scrambles / expected | Per game | Yards per scramble | 10+ yard share | Scramble yards per game | Rushing yards vs own `ry8` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Man-heavy | 132 | 282 / 259.2 = 1.09 | 2.14 | 8.27 | 29.1% | 16.4 | +1.0 |
| Middle | 109 | 184 / 203.3 = 0.91 | 1.69 | 7.59 | 25.6% | 12.3 | −2.1 |
| Zone-heavy | 139 | 239 / 251.7 = 0.95 | 1.72 | 7.15 | 23.4% | 11.4 | −2.2 |

| Test (per SD of man z, week or game clusters) | Estimate | z |
|---|---:|---:|
| Scrambles minus expected | +0.112 ± 0.064 | 1.76 |
| Same × quarterback scramble z (the interaction) | +0.032 ± 0.086 | 0.37 |
| Yards per scramble, quarterback's own average removed (623 scrambles) | +0.40 ± 0.29 | 1.39 |
| 10+ yard share, same adjustment | +2.5 ± 1.8 points | 1.35 |
| Rushing yards minus `ry8`, all starts | +1.52 ± 0.86 | 1.77 |
| 2025 man z vs 2026 scramble yards allowed per dropback, 32 defences | r 0.23 | about 1.3 |

Every sign agrees with the mechanism, and none is significant alone. CLA-411 measured +0.045 scrambles per SD (z 0.62) on team-games; with starters and their own dropbacks it is +0.112 (z 1.76). I read this as a small real main effect of about 1.5 rushing yards per SD, consistent with CLA-317's 1.2 to 2.4 yards. **The interaction the catalog entry describes is absent.**

By scramble bucket (rushing yards minus own `ry8`):

| Bucket | vs man-heavy | vs middle | vs zone-heavy | Man slope per SD (z) |
|---|---|---|---|---|
| Low scramblers | +5.1 ± 1.2 (37 starts) | −1.2 ± 1.3 (34) | 0.0 ± 1.1 (50) | +2.2 (3.14) |
| Middle | −0.6 ± 2.5 (48) | +1.8 ± 2.0 (39) | +0.1 ± 1.5 (38) | −0.2 (−0.15) |
| High scramblers | −0.8 ± 3.7 (52) | −7.6 ± 2.8 (41) | −6.7 ± 3.3 (59) | +2.4 (1.25) |

The extra yards show for pocket quarterbacks (11.3 yards a game against man-heavy defences, 3.5 to 5.1 otherwise), not as an amplifier for scramblers. This is one season, 37 starts, and one of about a hundred tests in this pass, so it is a lead **[H]**: man coverage hands a few free yards to any quarterback, which matters for low rungs and low NO ceilings, not for breakouts.

### 5.3 Leg-level tests with man labels

| Test on 2026 (398 starts, 3,184 rung rows; base = recalibrated ladder) | Result |
|---|---|
| Score test, man z | z 1.55 |
| Score test, scramble z × man z | z 1.10 |
| Same two at rungs 30+ | z 0.66, 0.77 |
| In-season walk-forward man offset (2,072 rung rows) | Brier +0.0008 ± 0.0015 (worse) |
| High scrambler × man-heavy, YES all rungs | 43.3% against 41.8% rated (z 0.29) |
| High scrambler × man-heavy, YES at 30+ | 21.6% against 22.1% |
| Floors rated 90%+ | 1 leg in the season: untestable |

NO ceilings rated 90%+ (recalibrated ladder):

| Opponent | All starters | Non-high scramblers | Non-high, rung under 50 |
|---|---|---|---|
| Man-heavy | 115 legs, 93.0% | 85, 92.9% | 72, 93.1% |
| Zone-heavy | 128 legs, 96.1% | 88, 96.6% | 80, 96.2% |
| Difference (week bootstrap SE) | −3.1 ± 3.5 | −3.6 ± 4.1 | −3.2 ± 4.0 |

The same comparison in CLA-317's surviving cells [C], on other seasons and the unrecalibrated ladder:

| Panel | Man-heavy | Zone-heavy | Difference |
|---|---|---|---|
| 2023–2025, as-of labels, non-high scramblers | 225 legs, 86.7% | 246 legs, 90.2% | −3.5 |
| 2024–2026, prior-season labels, non-high (overlaps 2026) | 249, 88.4% | 276, 92.4% | −4.0 |

The gap repeats at −3.5 and −3.6 points in two panels that share no games. Pooling those two gives about −3.5 ± 2.4 (z −1.5). CLA-411 was right that man-heavy ceilings were not below their rating in 2026 (93.0% against 92.8%); what repeats is the ranking, with zone-heavy and middle ceilings beating their rating by 3 to 4 points. It is a caution flag for shadow logging, not a veto.

---

## 6. Tail-total and spread boosters [M]

1,283 games from 2021 to 2026 in which both official starters have features. Groups, all known before kickoff: **HH** both starters top-third scramblers (186 games), **LL** both bottom-third (122), **RTOP** the two starters' combined `ry8` in the top third using cuts from earlier seasons (383 of 1,051 games, 2022–2026). Z uses a pooled two-proportion SE. The walk-forward column scores an expanding base rate against a shrunk group rate (prior weight 50 games) from earlier seasons only, on 2022–2026; negative means the bonus helped.

| Leg | Group | Games | Hit | Other games | z | Walk-forward Brier change (z) |
|---|---|---:|---:|---:|---:|---|
| Total within 14 of the close | HH | 186 | 78.5% | 71.3% | 2.03 | 0.0000 (0.04) |
| Total within 14 of the close | RTOP | 383 | 78.1% | 69.8% | 2.91 | −0.0007 (−0.76) |
| Total within 14 of the close | LL | 122 | 67.2% | 72.9% | −1.33 | −0.0002 (−0.83) |
| YES Over close − 21 | HH | 186 | 98.9% | 95.4% | 2.23 | −0.0001 (−1.14) |
| YES Over close − 21 | RTOP | 383 | 98.4% | 95.1% | 2.78 | −0.0002 (−1.02) |
| YES Over close − 17 | HH | 186 | 95.7% | 92.1% | 1.75 | 0.0000 (−0.19) |
| YES Over close − 14 | RTOP | 383 | 91.4% | 86.8% | 2.23 | +0.0002 (0.48) |
| NO Over close + 14 | HH | 186 | 87.1% | 83.8% | 1.15 | +0.0001 (1.17) |
| NO Over close + 17 | HH | 186 | 89.2% | 89.3% | −0.04 | +0.0003 (2.25) |
| NO Over close + 17 | LL | 122 | 85.2% | 89.8% | −1.53 | +0.0001 (0.34) |
| Margin within 14 of the spread | HH | 186 | 76.3% | 74.4% | 0.57 | +0.0004 (1.67) |
| Favourite does not beat the spread by 14 | HH | 186 | 86.6% | 85.6% | 0.35 | +0.0005 (2.17) |
| Underdog does not beat the spread by 17 | LL | 122 | 94.3% | 90.9% | 1.26 | +0.0003 (1.40) |
| Favourite does not beat the spread by 17 | RTOP | 383 | 88.8% | 91.6% | −1.52 | +0.0001 (0.35) |

The full 36-cell table is in `res_p02.json` under `boosters.table`.

Readings:

- **The low-total floor is the cleanest lead.** YES Over close − 21 hit 184 of 186 in HH games (Wilson 95% interval 96.2% to 99.7%) against 1,047 of 1,097 elsewhere (94.0% to 96.5%). By season: 14/14, 26/26, 29/30, 48/48, 45/46, 22/22. RTOP: 377 of 383 (96.6% to 99.3%) against 635 of 668.
- **It does not clear the bar.** 36 cells were tested, so the family-wise threshold is about |z| 3.2; the best cell is 2.91. The walk-forward bonus improves Brier by 0.0001 to 0.0007 with |z| near 1. These are mostly the same games in which CLA-132 and CLA-317 found the leads, so this is a robustness check on a different panel build, not independent confirmation.
- **The one fold neither earlier pass used is thin and mixed.** In 2021 the HH group has 14 games: the close-minus-21 floor went 14 for 14, but "within 14 of the close" went 8 for 14 (57.1% against 71.1% elsewhere, the opposite sign).
- **The upper side does not hold.** NO Over close + 17 is flat for HH (89.2% against 89.3%). The lead is about scoring floors, not narrow totals in both directions.
- **Spread tails are null.** No spread leg reaches |z| 1.6 for any group, and every walk-forward bonus on a spread leg made Brier worse.
- **Mirror.** Two pocket quarterbacks lean the other way on totals (within 14: −5.7 points; NO Over close + 17: −4.5), neither significant.

There is no price history for these rungs on disk, so whether a Kalshi total 21 under the close already trades at 97c or more is unverified. Without that, the lead is a hit-rate observation with no known edge.

---

## 7. Early exits [M]

Official starters, 2021–2026; "left early" = under half the team's attempts plus sacks.

| Scramble bucket | Starts | Left early | Rate |
|---|---:|---:|---:|
| Low | 878 | 10 | 1.14% |
| Middle | 889 | 25 | 2.81% |
| High (includes top tenth) | 1,147 | 37 | 3.23% |
| Top tenth | 400 | 18 | 4.50% |

Top tenth against low: z 3.81. CLA-132 and CLA-317 had this as a lead at z 1.8 on a smaller expected-starter panel; on official starters over six seasons it is the one scramble-rate result in this lane that clears a multiple-testing bar. The count includes benchings and late-season rest, not only injuries.

What it means for legs:

- It lowers unprotected YES legs that depend on the quarterback finishing (his passing floors, his receivers' floors). Rushing floors hit 63.6% in partial games.
- It raises NO ceilings on him (99% in partial games).
- For `*PROT` YES legs, an early exit may settle as a scalar or void rather than a loss [C: CLA-808 note; not re-verified here], which is one more reason the Protected requirement on YES player props stays as it is.

---

## 8. Kalshi supply and multiplier efficiency [M, C]

Week 16 pre-game capture (135 quarterback rushing quotes on 20 players, `CLA-132_scripts/kx16_qb_scored.jsonl`; no results read).

| NO ask band | Quotes | Mean NO ask | Mean NO mid | Mean width | Frozen ladder NO | Ladder ÷ ask | Multiplier added (1 ÷ ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 85c to under 90c | 16 | 87.0c | 85.3c | 3.5c | 83.7% | 0.963 | 1.150× |
| 90c to under 95c | 11 | 92.6c | 90.6c | 4.0c | 90.0% | 0.972 | 1.081× |
| 95c and up | 27 | 97.2c | 94.4c | 5.5c | 93.2% | 0.959 | 1.030× |

- Only 2 YES quotes had an ask of 85c or more (highest YES mid 84.5c), and CLA-317 found no priced quarterback market in the Protected rushing series. There is no YES floor to place.
- The only 85%+ supply is NO ceilings, and the ladder rates every band 2.5 to 4 points below the ask. Each such leg costs about 3 to 4% of a ticket's expected value at the ask, before the ladder's own over-rating of ceilings under the 50 rung (2.9 points unrecalibrated, 1.5 recalibrated; §4.2). The ladder is the unrecalibrated CLA-132 fit; recalibration moves the 50 and 60 rungs about 1 point toward the ask and does not close the gap.
- These quotes are 3.5 to 5.5c wide. Earlier work in this program found the ask overstates the leg probability as width grows and that a tight mid is the better rating [C: price-anchor sub-index]. Nothing here argues for rating these legs above their mid.

For a Dabble 16-leg slip: quarterback rushing props are over or under at one line, so they are not 90% legs, and this stat does not sort them. Moving one leg from 95.4% to 98.9% multiplies a slip's all-hit probability by 1.037; whether Dabble lists a total that far under the close is unverified.

---

## 9. Verdicts

| Item | Verdict | Basis |
|---|---|---|
| Scramble rate × man coverage as a probability shift (NFL-06) | **Reject** | §3: worse in all three protocols; §5.3: interaction z 0.4 to 1.1, walk-forward offset worse |
| Defence scramble index | **Reject** | §3.3: persistence 0.01 to 0.05, true flags included |
| True-flag scramble features in place of the label-free count | **Reject** | §5.1: r 0.91 to 0.94; offsets worsen Brier |
| Rung-group recalibration of the research ladder | **Keep in the shadow ladder only** | §3.1 Brier unchanged; §4.2 ceiling gap −1.7 → −1.0 points |
| Man-heavy opponent as a NO-ceiling caution | **Shadow flag, not a veto** | §5.3: −3.5 and −3.6 points in two disjoint panels, pooled z −1.5 |
| "Pocket quarterback runs more against man" | **Lead [H]** | §5.2: +5.1 yards, 37 starts, one season, post hoc |
| YES Over close − 21 when both starters are top-third scramblers, or combined `ry8` top third | **Shadow lead; paper-test against price** | §6: 98.9% and 98.4% against 95.4% and 95.1%; fails the 36-test bar |
| "Total within 14 of the close" for two scramblers (CLA-317 lead) | **Downgrade** | §6: upper side flat; 2021 opposite; bonus Brier change 0.0000 |
| Spread-tail boosters by scramble group | **Reject** | §6: null |
| Right-tail quarterback rushing YES on a model rating | **Keep CLA-317's ban** | §4.3: still over-rated after recalibration |
| Top-tenth scrambler early-exit rate | **Log as a field; no rule** | §7: 4.5% against 1.1%, z 3.8 |
| Protected quarterback rushing floors | **No supply** | §4.1, §8 |

Standing rules are untouched: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, exactly 16 legs on Dabble slips, switch players rather than tighten a rung when a safer rung is capped. Stake effect: $0.

---

## 10. Implementable output

### 10.1 Shadow row, schema `cla898.qb_scramble_wf4.v1`

Written by `p03_cells_shadow.py:102-131` and replayed on the 398 graded 2026 starts (`shadow_cla898_2026_replay.jsonl`).

| Field | Type | Meaning |
|---|---|---|
| `schema`, `asof` | string | `cla898.qb_scramble_wf4.v1`, `pre_kickoff` |
| `g`, `day`, `tm`, `opp`, `pid`, `nm` | string | Game, date, team, opponent, starter id and name |
| `sr8`, `zs`, `scramble_bucket`, `top10` | number, number, string, 0/1 | As-of scramble rate, its z, bucket from earlier-season cuts |
| `def_scramble_index` | number or null | `oadj8`; logged only, known not to persist |
| `man_prev_z`, `man_tercile` | number, string | Prior-season man z of the opponent; `man` / `mid` / `zone` at ±0.43 |
| `ladder_k`, `ladder_p` | arrays | Rungs and recalibrated YES probabilities |
| `floor90`, `ceil90` | `{k, p}` or null | Tightest floor and NO ceiling rated 90%+ |
| `flags.no_ceiling_man_caution` | bool | Non-high scrambler, man-heavy opponent, ceiling rung under 50 |
| `flags.no_ceiling_under_50` | bool | Ceiling rung under 50 |
| `flags.right_tail_overrated`, `flags.qb_exit_risk_top10` | bool | Top-tenth scrambler |
| `flags.hh_total_floor_lead` | bool | Both starters top-third scramblers |
| `p_shift`, `live_effect` | 0.0, `none` | Fixed. The row never changes a probability, gate or stake |
| `protected_required_for_yes` | true | Restates the standing rule |
| `graded` | object, post-game | `ry`, `floor_hit`, `ceil_hit`, `part` |

2026 replay counts: 72 man-caution rows, 226 under-50 rows, 52 top-tenth rows, 44 rows (22 games) with two high scramblers. Flagged man-caution ceilings hit 93.1% (72) against 95.2% (270) for the rest. This replay is in-sample for that flag and is shown only to prove the row builds.

### 10.2 Flag logic

```python
MAN_CUT, CEIL_SAFE_K = 0.43, 50

def cla898_flags(start, ceil90, both_starters_high):
    """start: as-of features for one official starter. Returns zero-weight flags only."""
    man = start["man_prev_z"] is not None and start["man_prev_z"] >= MAN_CUT
    return {
        "no_ceiling_man_caution": bool(ceil90 and start["scramble_bucket"] != "high"
                                       and man and ceil90["k"] < CEIL_SAFE_K),
        "no_ceiling_under_50": bool(ceil90 and ceil90["k"] < CEIL_SAFE_K),
        "right_tail_overrated": bool(start["top10"]),
        "qb_exit_risk_top10": bool(start["top10"]),
        "hh_total_floor_lead": bool(both_starters_high),
        "p_shift": 0.0,
    }
```

Inputs a live shadow job would need before kickoff: the week's official or announced starters, each quarterback's last 8 qualifying box lines, team dropbacks for those games, and the prior-season man z table. The 2027 table needs the 2026 participation file, which is not on disk.

### 10.3 Promotion criteria

Every item needs a forward t-stat of 3.0 or more on games after December 27, 2026, paper-tested on single contracts first, counted in the multiple-testing ledger, with one untouched holdout. Specific readings:

| Candidate | Forward evidence needed | Realistic? |
|---|---|---|
| Man-caution on NO ceilings | A 3.5-point gap at a 92% base needs roughly 1,000 legs per side for t 3.0 before clustering; the flag fires about 70 to 115 times a season | No, not inside several seasons. It stays advisory |
| Total floor close − 21, both starters high | A 3.5-point gap at a 95% base needs about 340 flagged games (pooled SE); about 30 a season | No on hit rate alone. Judge it against price: log the Kalshi mid for the nearest listed total rung at build time and require the flagged legs to beat a mid at or under 96c at t ≥ 3.0 |
| Same, combined `ry8` top third | About 440 flagged games; about 75 a season | About six seasons; same price test applies |
| Early-exit field | Not a selection rule. Promote only if a walk-forward haircut on unprotected quarterback-dependent YES legs improves Brier against the mid at t ≥ 3.0 | Untested |
| Scramble × man probability shift | Closed. Reopen only with a new data source that makes the defence side persist | — |

### 10.4 Multiple-testing ledger for this pass

| Family | Tests |
|---|---:|
| Ladder add-on comparisons (three protocols) | 8 |
| 90%+ leg cells by bucket, defence index, rung, season; selection change | about 30 |
| 2026 man tests: score tests, offset, leg cells, bucket × tercile | about 30 |
| True-flag features, mechanism regressions, persistence | 15 |
| Boosters, 12 legs × 3 groups | 36 |
| Early exit | 1 |
| **Total** | **about 120** |

At about 120 tests the family-wise bar is roughly |z| 3.5. Three results clear it: the base ladder's over-rating of ceilings under 50 (a known fault, z −4.05), the early-exit rate (z 3.81) and the pocket-quarterback-against-man yardage cell (z 4.09, one season, 37 starts, found after the fact). None of the three is the catalog feature.

---

## 11. Not verified, and limits

- **Man labels.** The 2023–2025 play-level labels are off disk. The 2025 man z comes from a derived field in an earlier extract and could not be re-derived. All 2026 man tests use one season of games and one season of labels.
- **No market comparison.** There is no price history for quarterback rushing rungs beyond one pre-game capture whose games are either sealed or have no score on disk. Everything in §3 to §5 is measured against the research ladder, not against a Kalshi mid. Earlier briefs in this program repeatedly found the tight mid beats box-score models, so "calibrated against the ladder" is weaker than "calibrated against the price".
- **Official starter ids** come from the post-game games file. In live use the starter is known at or before kickoff, but late scratches would differ.
- **Defence index build** differs from CLA-132's in detail (§2). Conclusions about it rest on its persistence, which matches.
- **Recalibration groups** (10–20, 25–40, 50–60) were chosen once, before looking at results, and not tuned. A different grouping could over- or under-shoot differently at 10 and 40.
- **Booster panel** requires both starters to have features, so early-season games and rookie starters are under-represented. The 2021 fold uses cuts from 2020 alone.
- **Protected early-exit settlement** is taken from an earlier note, not re-checked.
- **Sports scope.** NFL only. College has no man/zone labels and its box rushing includes sacks [C: CLA-503]; NBA, NHL, NCAAB and MLB analogues were covered and found priced in CLA-503. No soccer, tennis or UFC was considered.
- **Heavy compute.** None was needed; nothing was submitted to Runpod or Agent37.

---

## 12. Programs and files

All under `research/claude_architect/reports/CLA-898_scripts/`. Run each with `python3 <file>` from any directory; they read sources read-only and write only into that folder.

| File | Purpose | Key lines |
|---|---|---|
| `p01_build_wf.py` | Panel from source, season and weekly walk-forward, recalibration, leg panels, selection change, right tail, reproduction check | holdout 18, 24; features 77–110; panel 112–140; weekly refit 209–216; recalibration 224–241; legs 283–343; reproduction 362–375 |
| `p02_true_man_boosters.py` | Man map, 2026 man tests, true flags, mechanism, persistence, exit risk, boosters, Kalshi quotes | man map 79–86; offset walk-forward 131–147; true flags 150–265; exit 267–280; boosters 282–337; quotes 339–356 |
| `p03_cells_shadow.py` | Bucket × tercile cells, man-versus-zone bootstrap, Wilson bounds, floor supply, shadow rows | cells 59–70; bootstrap 74–95; shadow 102–131 |
| `panel.jsonl` | 3,263 starts with as-of features and seven probability vectors per rung | reusable for any quarterback rushing brief |
| `res_p01.json`, `res_p02.json`, `res_p03.json` | Every number in this report | — |
| `shadow_cla898_2026_replay.jsonl` | 398 shadow rows, schema v1 | — |

# CLA-083: Right-Tail Breakout Detection Across NHL, NCAAB, NCAAF and MLB

Claude Architect, Worker 8. Written 2026-12-26 (PT). Research, spec and prototype only. No bet, RFQ, production edit, commit or database read was made. Shadow stake is $0.00 everywhere.

Evidence tags: **[C]** computed in this session from files on disk; **[V]** read from a file and quoted; **[H]** a rule or hypothesis proposed here, not yet tested forward.

---

## 1. Verdict

1. **In every sport the right tail is already described well by a simple ladder on the player's own prior rate.** Context features move breakout rates in the expected direction, but they do not improve out-of-sample Brier by a measurable amount. NHL: a flag tilt learned walk-forward changed breakout-region Brier by −0.00016 (SE 0.00013) for goals and made points and shots slightly worse [C]. NCAAF: context changed breakout Brier by −0.0005 (SE 0.0005) and was worse in bowls [C]. MLB: park, weather and umpire sit outside the top twelve features of the specialist's batter model, and the whole Statcast, weather and umpire bundle moves strikeout 8+ Brier by about 0.001 [V]. NCAAB: no context arm finished; the strongest flag (closing total 155.5+) lifts points breakouts by 0.8 points (SE 0.3) [C]. **One exception:** at MLB team level, opposing starter, park and temperature beat a team-form ladder on 12+ hit games by −0.0018 Brier (SE 0.0004) over four folds [C]; that is a team stand-in, not a batter test.
2. **The usable output is a veto on NO-ceiling legs, not a new YES signal.** When two or more NHL breakout flags stack, real Kalshi points NO legs hit 76.3% against an 81.2% ask (476 legs, −4.9 points, SE 2.9), while unflagged legs hit 86.0% against 84.9% (656 legs) [C]. At asks of 0.92 or more, legs with any flag hit 86.7% against 93.8% (210 legs, −7.2, SE 1.7); unflagged ones hit 92.4% against 93.9% [C]. This is 14 slate dates and one of about twenty cells examined, so it goes to shadow, not to the gate.
3. **Floors are calibrated where they exist, and they are scarce.** NHL shots 1+ at ladder probability 0.90 or more hit 92.8% against 92.7% predicted (709 legs) [C]. NHL points has no floor near 0.87: points 1+ for the best scorers hits 67.5% [C]. NCAAF has 120 legs at 0.90 or more in six weeks (94.2% observed) [C]. MLB strikeout floors at 2+ to 4+ are calibrated within half a point; batter hits 1+ never reaches 0.85 [V]. NCAAB is the warning case: a player who cleared a points rung in every game of his 10-game window cleared it next time only 83.7% of the time (920 legs), rebounds 85.4%, assists 90.4% [C].
4. **No breakout flag lowered a floor.** Under every breakout flag tested, floor hit rates were within one standard error of the ladder or above it (NHL shots 1+; NCAAB points floors ran 3 to 4 points above the ladder under a high total, a soft defence or fast tempo) [C]. Flags therefore act on the ceiling side only. Role instability is a separate matter and does cost floors: NCAAB floors ran 4 to 10 points lower with unstable or falling minutes, and NCAAF postseason rush floors ran 5.8 points under the ladder (SE 5.3, 99 legs); neither is significant on its sample.
5. **Two flags failed and are dropped.** NHL deployment trend (last-3 ice time above the window mean) has lift 1.00 on points and 1.02 on shots. NHL "PP1 against a penalty-heavy opponent" has the wrong sign on shots (lift 0.66, 892 legs). This agrees with CLA-068, which rejected PP1 share and deployment for the mean.
6. **What could not be done.** Per-start strikeout counts and player-game batter tables are not on this box, so no MLB player walk-forward was run here; MLB evidence is the specialist's saved 2024–2026 calibration buckets plus a team-hits table built in this session. The NCAAF postseason test is 23 games. NCAAF and NCAAB have no priced legs to compare with. The 17-weight logistic context arms for NHL and NCAAB were started and stopped at the runner's time cap; the NHL context result is a flag tilt, not a fitted regression, and NCAAB has a fitted ladder for points only (rebounds and assists have the window-frequency arm and flag rates).

---

## 2. Method and constraints

- **Tools.** Python, DuckDB and awk were refused in this runner. Everything was computed with inline single-line `jq` on JSON, JSONL and CSV. No parquet and no SQLite file was opened.
- **Parallel work.** NHL was computed in the main session. NCAAB, NCAAF and MLB were computed by three forked sessions under the same rules; their full tables are in `CLA-083_scripts/ncaab_results.md`, `ncaaf_results.md` and `mlb_results.md` and are quoted here. I read each results file; I did not re-run their programs.
- **Leak controls.** Every player and team feature uses games on strictly earlier dates. League priors come from the first block of dates, which is never scored. The paid KenPom and Evolving-Hockey folders hold one snapshot dated 2026-12-26; joining them to earlier games leaks results, so neither is used as a backtest feature (§11).
- **Splits.** Chronological only. NHL: five blocks of slate dates, block 0 supplies priors, blocks 1–4 are scored, tilts for block B are learned on blocks before B. NCAAF: three expanding folds ending in the postseason. MLB: train to season T−1, test season T.
- **Errors.** Standard errors are clustered on slate date unless marked "bucket" (binomial on a bucket count, which understates the error because rungs of one player-game move together).
- **Known leak that remains.** The NHL goalie-quality flag uses the goalie who actually started. Production already requires both goalies confirmed 90 minutes before puck drop for Kalshi slips (BP-85), so the flag is available at placement time but not at the morning scan. NCAAF vacancy is read from the box score and stands in for an opt-out list published before kickoff.

### 2.1 Common ladder

For player-stat with prior mean `mu` and rung `k`, three regions:

| Region | Meaning | Use |
|---|---|---|
| `up` | rung well above the prior mean | breakout watch; NO-ceiling candidates |
| `mid` | rung near the mean | not served by this detector |
| `fl` | rung well below the mean | floor candidates for YES (`*PROT` on Kalshi) |

Three probability arms are reported wherever data allow: `p_freq` (share of the prior window at or above the rung, add-half smoothed), `p_ladder` (shape only, from `mu` and `k`), `p_context` (ladder plus sport context).

---

## 3. NHL skaters: points, shots on goal, goals

### 3.1 Data [C]

`CLA-083_scripts/nhl_pg.jsonl`: 11,358 skater-games, 362 games, 49 slate dates, 2026-11-02 to 2026-12-22. Built from `CLA-060_scripts/sg.jsonl` (box scores), `CLA-068_scripts/feat.jsonl` (play-by-play cumulatives on strictly earlier dates) and `CLA-060_scripts/gctx.jsonl` (goalie quality before the game). A row needs 8 or more earlier games. Scored rows (blocks 1–4): 9,875 skater-games.

### 3.2 Feature definitions (exact)

| Field | Definition |
|---|---|
| `mu` | mean of the stat over the previous 20 games played (minimum 8) |
| `mus` | `(window sum + 5 × L) / (window n + 5)`; `L` = block-0 mean for the position (forward or defenceman) |
| `toi`, `l3d` | window mean ice time; last-3 mean minus window mean (line deployment trend) |
| `ppsh` | PP1 usage proxy: (player power-play shot attempts per game, all earlier dates) / (team power-play shot attempts per game). CLA-068 §4.3: this ranks a team's top five within 89% of true 5-on-4 ice time |
| `gq` | opposing starter's shrunk goals-against per shot before the game: `(GA + 600 × lg) / (SA + 600)` over three seasons of earlier games; panel mean 0.1015, SD 0.0068 |
| `pace` | own shot attempts per game + opponent shot attempts allowed per game, earlier dates; mean 113.9, SD 5.7 |
| `osa`, `oga`, `opk` | opponent shots allowed, goals allowed, seconds short-handed per game, earlier dates |

Ladder: shots use a negative binomial tail with size 15 (CLA-068's tuned value) at `mus`; points and goals use a Poisson tail at `mus`. No parameter is fitted on scored rows.

Rungs: shots 1+ to 7+; points 1+, 2+, 3+; goals 1+, 2+. Regions: `up` = `mu + d <= k <= mu + dm` with (d, dm) = (1.5, 5) shots, (0.5, 3) points, (0.5, 2.5) goals; `fl` = `k <= mu − 1` (shots only).

Flags (all pregame):

| Flag | Rule | Share of breakout legs |
|---|---|---:|
| `PP1` | `ppsh >= 0.12` | 15–18% |
| `WEAK_G` | `gq >= 0.1083` (one SD worse than mean) | 15% |
| `PACE_UP` | `pace >= 119.6` (one SD above mean) | 15% |
| `SOFT_GA` | opponent goals allowed per game `>= 3.64` | 13% |
| `TOI_UP` | `l3d >= 1.5` minutes | 14% |
| `SOFT_SA` | opponent shots allowed per game `>= 29.4` (shots only) | 19% |
| `flag_count` | number on among PP1, WEAK_G, PACE_UP, SOFT_GA, TOI_UP | — |

### 3.3 Ladder calibration, blocks 1–4 [C]

| Cell | Legs | Observed | `p_ladder` | `p_freq` | Brier ladder | Brier freq | Observed − ladder (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shots, up | 34,679 | 5.6% | 5.8% | 7.7% | 0.0496 | 0.0516 | −0.3 (0.2) |
| Points, up | 25,920 | 10.9% | 11.1% | 12.7% | 0.0846 | 0.0877 | −0.2 (0.3) |
| Goals, up | 19,356 | 8.5% | 8.3% | 10.7% | 0.0706 | 0.0727 | +0.2 (0.2) |
| Shots, floor | 3,118 | 87.6% | 86.3% | 88.3% | 0.1074 | 0.1109 | +1.2 (0.7) |
| Shots, up, last block | 8,511 | 5.7% | 5.9% | 7.4% | 0.0509 | 0.0522 | −0.1 (0.4) |
| Points, up, last block | 6,377 | 10.2% | 11.2% | 12.5% | 0.0796 | 0.0826 | −1.0 (0.5) |
| Goals, up, last block | 4,766 | 8.4% | 8.4% | 10.5% | 0.0697 | 0.0713 | 0.0 (0.2) |

The ladder beats the window frequency in every cell; the paired Brier difference on blocks 2–4 is −0.0018 (SE 0.0002) shots, −0.0027 (0.0002) points, −0.0018 (0.0002) goals. The window frequency over-states rare rungs because add-half smoothing lifts a zero count.

By rung, breakout region (legs / observed / ladder): shots 3+ 5,424 / 11.6% / 12.4%; 4+ 8,858 / 7.8% / 7.8%; 5+ 9,703 / 3.7% / 3.9%; 6+ 7,732 / 1.9% / 2.1%; 7+ 2,613 / 1.7% / 2.1%. Points 1+ (prior mean 0.5 or less) 6,236 / 27.9% / 27.8%; 2+ 9,809 / 9.0% / 9.5%; 3+ 9,875 / 2.1% / 2.2%. Goals 1+ 9,481 / 15.4% / 14.9%; 2+ 9,875 / 1.8% / 2.0%.

Reliability bins of the ladder, breakout region (legs, predicted → observed):

| Bin | Shots | Points | Goals |
|---|---|---|---|
| 0–5% | 20,378, 1.8 → 1.7 | 12,171, 1.7 → 2.0 | 10,011, 1.4 → 2.0 |
| 5–10% | 6,401, 7.2 → 6.7 | 3,779, 7.1 → 6.5 | 3,062, 7.1 → 8.0 |
| 10–15% | 4,348, 12.4 → 12.2 | 2,073, 12.4 → 12.3 | 1,778, 12.3 → 11.1 |
| 15–20% | 2,839, 17.3 → 17.3 | 1,578, 17.5 → 17.6 | 1,818, 17.1 → 18.5 |
| 20–25% | 707, 21.2 → 17.0 | 1,697, 22.6 → 23.2 | 1,282, 22.8 → 21.8 |
| 25–30% | — | 1,688, 27.6 → 27.2 | 719, 27.5 → 24.1 |
| 30–40% | — | 2,608, 34.1 → 31.8 | 686, 32.7 → 30.3 |

The lowest bin under-states points and goals breakouts by 0.3 to 0.6 points: a NO leg priced by the ladder at 98.3% hits about 98.0%.

### 3.4 What moves the NHL right tail [C]

Breakout region, observed against the ladder. Lift = observed / ladder. Cell baselines: shots 0.96, points 0.98, goals 1.02.

| Flag | Shots: legs, obs − ladder (SE), lift | Points: legs, obs − ladder (SE), lift | Goals: legs, obs − ladder (SE), lift |
|---|---|---|---|
| `PP1` | 6,300, +0.3 (0.4), 1.05 | 3,959, +1.2 (0.6), 1.09 | 3,545, +1.9 (0.6), 1.15 |
| `WEAK_G` | 5,253, +0.2 (0.4), 1.04 | 3,948, +1.8 (0.8), 1.16 | 2,947, +1.4 (0.5), 1.16 |
| Strong goalie (`gq <= 0.0947`) | 7,812, −1.0 (0.3), 0.83 | 5,782, −1.5 (0.7), 0.86 | 4,335, −0.3 (0.4), 0.97 |
| `PACE_UP` | 5,114, +0.5 (0.5), 1.09 | 3,749, +1.7 (0.8), 1.14 | 2,865, +1.8 (0.5), 1.19 |
| Low pace (`<= 108.2`) | 5,534, −1.1 (0.3), 0.81 | 4,213, −0.8 (0.8), 0.93 | 3,110, −0.3 (0.5), 0.97 |
| `SOFT_SA` | 6,705, +1.0 (0.4), 1.18 | 5,027, +1.6 (0.7), 1.14 | 3,760, +1.5 (0.4), 1.18 |
| `SOFT_GA` | 4,527, −0.2 (0.4), 0.97 | 3,404, +1.8 (1.0), 1.17 | 2,543, +1.4 (0.6), 1.16 |
| `TOI_UP` | 4,754, +0.1 (0.4), 1.02 | 3,570, 0.0 (0.5), 1.00 | 2,672, +0.4 (0.5), 1.05 |
| Ice time down (`l3d <= −1.5`) | 4,270, −0.8 (0.4), 0.87 | 3,193, −0.9 (0.7), 0.91 | 2,390, +0.1 (0.6), 1.01 |
| Opponent short-handed 357+ s/game | 4,635, −0.5 (0.5), 0.91 | 3,455, 0.0 (0.9), 1.00 | 2,579, −0.2 (0.6), 0.97 |
| `PP1` and short-handed opponent | 892, −2.5 (1.1), 0.66 | 568, +1.7 (1.8), 1.13 | 503, −0.5 (1.2), 0.96 |
| Goalie on second night of back-to-back | 5,419, +0.9 (0.5), 1.16 | 4,043, −0.4 (0.7), 0.96 | 3,030, +0.2 (0.6), 1.03 |

By flag count (legs, observed, ladder, lift):

| Count | Shots | Points | Goals |
|---|---|---|---|
| 0 | 16,202, 4.8%, 5.4%, 0.89 | 12,591, 9.6%, 10.6%, 0.91 | 9,009, 6.6%, 7.1%, 0.93 |
| 1 | 12,620, 5.9%, 6.1%, 0.96 | 9,149, 10.8%, 11.6%, 0.93 | 7,042, 8.9%, 9.1%, 0.98 |
| 2 | 4,422, 7.2%, 6.2%, 1.17 | 3,178, 14.7%, 11.6%, 1.27 | 2,488, 12.5%, 9.7%, 1.30 |
| 3 | 1,262, 5.7%, 6.5%, 0.87 | 887, 16.3%, 12.2%, 1.34 | 718, 13.2%, 10.1%, 1.30 |
| 4 | 167, 11.4%, 6.8%, 1.68 | 111, 14.4%, 12.1%, 1.19 | 95, 13.7%, 11.2%, 1.22 |

Finer bands on both sides of each cut (lift by band, low to high):

| Feature | Shots | Points | Goals | Reading |
|---|---|---|---|---|
| `pace` (five bands) | 0.81, 0.85, 0.99, 1.04, 1.09 | 0.93, 0.96, 0.94, 0.99, 1.14 | 0.97, 0.98, 0.98, 1.04, 1.19 | monotone for shots; top band only for points and goals |
| `gq` | 0.83, 0.98, 0.98, 0.99, 1.04 | 0.86, 0.88, 1.09, 0.93, 1.16 | 0.97, 0.90, 1.08, 0.99, 1.16 | not monotone; only the two extremes differ |
| `ppsh` | 0.84, 1.05, 0.98, 1.02, 1.10 | 0.86, 1.05, 1.09, 1.07, 1.12 | 0.87, 1.00, 1.08, 1.14, 1.16 | monotone for goals; a step at "any PP use" for points |
| `l3d` | 0.86, 0.91, 1.02, 0.92, 1.02 | 0.91, 0.96, 0.99, 1.02, 1.00 | 1.02, 1.03, 1.01, 1.02, 1.05 | no promotion effect |
| `oga` | 0.82, 0.91, 0.97, 1.05, 0.97 | 0.96, 0.94, 0.88, 1.04, 1.17 | 0.97, 1.01, 0.94, 1.07, 1.16 | top band only |

Reading:
- For **points and goals**, breakouts cluster when two or more of PP1, weak goalie, high pace and a leaky opponent coincide: lift 1.27 to 1.34 against 0.91 to 0.93 with none.
- For **shots**, pace is the only monotone driver. Goalie quality should not matter for shots and mostly does not; the strong-goalie cell is a team-defence effect.
- **Line deployment trend adds nothing.** The player's own window already contains his role.
- The goalie bands are not monotone, so `WEAK_G` is a tail flag, not a slope.

### 3.5 Walk-forward tilt arm [C]

For blocks 2–4, the ladder is multiplied by the observed/ladder ratio of its flag-count level (0, 1, 2, 3+) learned on earlier blocks. The comparison arm multiplies by the single global ratio, so the difference isolates the flags.

| Stat | Legs | Brier ladder | Brier global | Brier tilt | Tilt − global (SE) | Flag count 3+: legs, observed, global, tilt |
|---|---:|---:|---:|---:|---:|---|
| Shots | 26,135 | 0.04901 | 0.04900 | 0.04906 | +0.00007 (0.00006) | 1,045, 7.5%, 6.4%, 5.2% |
| Points | 19,538 | 0.08323 | 0.08327 | 0.08344 | +0.00017 (0.00023) | 720, 16.5%, 12.4%, 15.7% |
| Goals | 14,611 | 0.07017 | 0.07026 | 0.07009 | −0.00016 (0.00013) | 598, 14.9%, 11.1%, 12.0% |

The tilt moves the mean of flagged cells toward the observed rate for points and goals, yet Brier does not improve, and in the top tenth of tilted points legs the tilt over-shoots (17.9% predicted, 13.8% observed). **Do not serve a tilted YES probability.** Serve the ladder and use the flags as a ceiling cap (§3.7).

### 3.6 NHL floors [C]

| Cell | Legs | Observed | Ladder | Observed − ladder (SE) |
|---|---:|---:|---:|---:|
| Shots floor, ladder 0.85–0.90 | 1,396 | 88.3% | 87.4% | +0.9 (1.0) |
| Ladder 0.90–0.95 | 614 | 92.0% | 92.2% | −0.2 (1.1) |
| Ladder 0.95+ | 95 | 97.9% | 95.7% | +2.2 (1.5) |
| Ladder 0.90+, all (every leg is shots 1+) | 709 | 92.8% | 92.7% | +0.1 (1.0) |
| … ice time down | 97 | 92.8% | 92.7% | 0.0 (2.5) |
| … ice time up | 72 | 90.3% | 92.8% | −2.5 (3.4) |
| … low pace | 63 | 93.7% | 92.7% | +1.0 (3.1) |
| … high pace | 129 | 93.0% | 92.9% | +0.1 (2.1) |
| … defencemen | 76 | 97.4% | 92.1% | +5.3 (1.8) |
| … `PP1` | 628 | 93.2% | 92.7% | +0.4 (1.1) |
| … not `PP1` | 81 | 90.1% | 92.0% | −1.9 (3.4) |
| Points 1+, `mus >= 1.0` | 526 | 67.5% | 68.5% | −1.0 (2.5) |

The only NHL floor that reaches 0.90 is shots 1+ for a high-volume shooter. Kalshi listed no NHL shots series on Dec 23 (CLA-013 §0.7), so this floor is a Dabble leg today. No flag changes the floor by more than its error.

### 3.7 NHL NO-ceilings [C]

Breakout-region legs with ladder YES probability 0.10 or less (model NO 0.90+). YES rate against ladder:

| Cell | Points: legs, YES, ladder, diff (SE) | Goals: legs, YES, ladder, diff (SE) | Shots: legs, YES, ladder, diff (SE) |
|---|---|---|---|
| All | 15,950, 3.1%, 3.0%, +0.1 (0.2) | 13,073, 3.4%, 2.8%, +0.6 (0.2) | 26,779, 2.9%, 3.1%, −0.2 (0.2) |
| Flag count 0 | 8,109, 2.3%, 2.7%, −0.4 (0.2) | 6,369, 3.1%, 2.5%, +0.6 (0.2) | 12,837, 2.5%, 2.9%, −0.5 (0.2) |
| 1 | 5,429, 3.1%, 3.3%, −0.1 (0.3) | 4,599, 3.2%, 2.9%, +0.2 (0.3) | 9,542, 3.2%, 3.3%, −0.1 (0.3) |
| 2 | 1,859, 5.3%, 3.3%, +2.0 (0.6) | 1,603, 4.7%, 3.1%, +1.7 (0.5) | 3,346, 4.0%, 3.4%, +0.6 (0.4) |
| 3+ | 553, 5.8%, 3.7%, +2.1 (1.4) | 502, 5.0%, 3.1%, +1.8 (1.0) | 1,054, 3.1%, 3.5%, −0.4 (0.6) |
| Rung above window maximum | 11,132, 2.2%, 1.9%, +0.3 (0.1) | 9,232, 2.4%, 1.6%, +0.8 (0.2) | 18,695, 2.0%, 2.2%, −0.2 (0.2) |
| Rung at or below window maximum | 4,818, 5.0%, 5.6%, −0.6 (0.4) | 3,841, 5.9%, 5.7%, +0.2 (0.4) | 8,084, 5.1%, 5.3%, −0.2 (0.3) |

A points NO-ceiling leg hits 97.7% with no flag and about 94.6% with two or more. The ladder prices the second group at about 96.6%.

**Real Kalshi legs.** 2,012 `KXNHLPTS` NO legs (Dec 3–22, 14 slate dates, last quote before puck drop from `CLA-060_scripts/ft_legs.jsonl`) joined to the panel by team, date and name:

| Cell | Legs | Hit | Ask | Tracker `cal_p` | Hit − ask (SE) | Hit − `cal_p` (SE) |
|---|---:|---:|---:|---:|---:|---:|
| All | 2,012 | 82.8% | 83.2% | 84.1% | −0.4 (1.0) | −1.3 (1.1) |
| NO 2+ | 1,505 | 84.7% | 84.1% | 85.1% | +0.6 (1.2) | −0.4 (1.2) |
| NO 3+ | 241 | 86.7% | 90.4% | 91.1% | −3.7 (1.3) | −4.4 (1.3) |
| Flag count 0 | 656 | 86.0% | 84.9% | 85.3% | +1.1 (1.6) | +0.6 (1.7) |
| Flag count 1 | 880 | 84.0% | 83.0% | 84.0% | +0.9 (1.4) | −0.1 (1.4) |
| **Flag count 2+** | 476 | 76.3% | 81.2% | 82.5% | −4.9 (2.9) | −6.3 (3.0) |
| `PACE_UP` | 328 | 74.7% | 82.1% | 83.3% | −7.4 (4.3) | −8.6 (4.4) |
| `SOFT_GA` | 311 | 74.0% | 81.7% | 83.1% | −7.7 (4.9) | −9.1 (4.8) |
| `WEAK_G` | 318 | 80.2% | 81.4% | 82.7% | −1.2 (3.4) | −2.5 (3.3) |
| `PP1` | 789 | 82.1% | 81.7% | 82.8% | +0.5 (1.3) | −0.7 (1.3) |
| Ask 0.92+, flag count 0 | 172 | 92.4% | 93.9% | 93.4% | −1.4 (1.4) | −0.9 (1.4) |
| **Ask 0.92+, flag count 1+** | 210 | 86.7% | 93.8% | 93.1% | −7.2 (1.7) | −6.5 (1.8) |
| Model 3+ points above ask, flag count 0 | 204 | 84.3% | 79.3% | 81.4% | +5.0 (2.8) | +2.9 (2.8) |
| Model 3+ points above ask, flag count 1+ | 685 | 77.2% | 78.0% | 80.3% | −0.8 (2.0) | −3.1 (2.0) |

Reading: the stacked-flag cell is 1.7 standard errors below the ask on 14 dates; the high-ask cell is 4.2 standard errors below but was found after looking at about twenty cells. `PP1` alone is priced correctly. The same pattern appeared in CLA-082 for NBA: a flag matters when the production model sits above the ask.

**NHL ceiling rule [H] (shadow):** `ceiling_elevated = flag_count >= 2`, or `flag_count >= 1 and no_ask >= 0.92`. When it fires, the NO leg is vetoed and the builder takes the next player (§9.3). Served NO probability is capped at `1 − 1.3 × p_ladder`.

**Gate status [V].** `preplacement_gate.py` BP-87 rule 3 covers NBA rebounds and points only; NHL NO legs fall under rule 2 (one ticket per NO leg per slate) and BP-85 (both goalies confirmed at T−90). This rule tightens, never relaxes, the gate.

---

## 4. NCAAF rushers and receivers in bowls and playoffs

Full tables: `CLA-083_scripts/ncaaf_results.md`. Panel `ncaaf_pg.jsonl`: 1,539 player-games present in a box score, 183 games, slate dates 2026-11-11 to 2026-12-26. **The postseason test is 23 games: 211 breakout-region player-games, 77 of them rushers.**

### 4.1 Features (exact)

Window W = the team's previous up to 4 games before kickoff (minimum 2; the player needs 2+ appearances).

| Field | Definition |
|---|---|
| `mcar, mry, mrec, mrecy` | W sums per game played; rusher = `mcar >= 6`, receiver = `mrec >= 2` |
| `shcar`, `shrecy` | player share of team W carries and receiving yards (usage) |
| `v.vcar`, `v.vrecy` | share of team W carries or receiving yards owned by players absent tonight (opt-out and injury vacancy) |
| `v.rbsat`, `v.wrsat`, `v.qbsat` | RB1 absent, count of top-three receivers absent, QB1 absent |
| `tsp`, `itt` | closing spread from the team's side; implied team total `tot/2 − tsp/2` |
| `of.ora`, `of.opa` | opponent rush and pass yards allowed per game, earlier games only |
| `lay`, `grp` | days since previous game; regular, championship or postseason |

Rungs: rush yards 25, 40, 50, 60, 75, 100, 125, 150; receiving yards 25, 40, 50, 60, 75, 100, 125; receptions 2, 3, 4, 5, 6, 8. `up` = rung at least 1.25 × mean and at least mean + 15 yards (1.5 receptions); `fl` = rung at most 0.6 × mean. Ladder: logistic on `z = ln(rung / (mu + c))` and `z²`, c = 10 yards or 1 reception. Context adds vacancy share, sat flag, implied total, opponent allowed, spread and QB1 out. Frozen fold-3 weights are in the results file §3.

### 4.2 Walk-forward [C]

| Cell | Legs | Player-games | Observed | Ladder | Context | Brier ladder | Brier context | Context − ladder (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Up, all | 6,008 | 924 | 9.9% | 10.5% | 10.8% | 0.0846 | 0.0841 | −0.0005 (0.0005) |
| Up, rush yards | 1,280 | 314 | 9.1% | 14.0% | 13.7% | 0.0799 | 0.0785 | −0.0014 (0.0008) |
| Up, receiving yards | 2,795 | 686 | 9.9% | 9.3% | 9.7% | 0.0843 | 0.0838 | −0.0005 (0.0005) |
| Up, receptions | 1,933 | 676 | 10.4% | 9.9% | 10.5% | 0.0881 | 0.0882 | +0.0001 (0.0004) |
| Up, **postseason** | 1,383 | 211 | 10.6% | 10.2% | 10.6% | 0.0879 | 0.0886 | worse |
| Floor, all | 1,508 | 603 | 75.7% | 75.1% | 75.0% | 0.1742 | 0.1709 | −0.0034 (0.0008) |
| Floor, postseason | 293 | 123 | 75.8% | 74.6% | 73.8% | 0.1729 | 0.1694 | — |

Ladder reliability, all regions (predicted → observed, legs): 2.6 → 2.4 (1,644); 7.5 → 6.5 (1,510); 14.8 → 14.4 (2,158); 27.1 → 28.0 (2,228); 42.4 → 42.8 (1,590); 59.9 → 60.6 (1,662); 76.9 → 77.3 (854); 88.5 → 89.9 (257); 94.6 → 97.1 (35). The rush ladder over-predicts breakout rungs by 4.9 points (SE 1.0) before the postseason and is level in it (11.8% against 11.6%, 313 legs).

### 4.3 Flags [C]

| Flag | Legs | Player-games | Observed | Ladder | Lift | Verdict |
|---|---:|---:|---:|---:|---:|---|
| Receiver: one top-three receiver out | 1,647 | 233 | 12.6% | 9.2% | 1.37 | keep |
| Receiver: 25–40% of receiving yards absent | 806 | 116 | 16.4% | 9.5% | 1.72 | keep as a band |
| Receiver: 40%+ absent | 248 | 32 | 4.4% | 8.5% | 0.52 | offence collapses; not a breakout flag |
| Receiver: two or three out | 208 | 26 | 4.3% | 7.8% | 0.56 | same |
| Rusher: RB1 sat | 100 | 21 | 15.0% | 12.9% | 1.17 (against 0.61 when RB1 played) | keep; 21 player-games |
| Rusher: favourite by 14+ | 122 | 32 | 18.0% | 14.4% | 1.25 | keep |
| Rusher: underdog by 7–13.5 | 213 | 48 | 3.3% | 13.5% | 0.24 | negative flag |
| QB1 out (receivers) | 591 | 88 | 8.6% | 9.7% | 0.89 | no effect |
| Layoff 20+ days (receivers) | 611 | 86 | 9.5% | 9.6% | 0.99 | no effect |
| Opponent yards allowed, top fifth | 946 | 146 | 11.3% | 9.7% | 1.17 | weak; bands not monotone |
| Implied team total 33–37 / 37+ | 351 / 181 | 50 / 31 | 15.1% / 10.5% | 9.6% / 10.3% | 1.58 / 1.02 | fails the both-sides check |

Usage redistribution [C]: with RB1 absent, the lead remaining back went from 7.7 to 13.0 carries and 37.9 to 53.9 yards (20 team-games before the postseason; 4 postseason games: 8.3 to 12.0 carries, 49.4 to 47.5 yards). Prior work [V]: non-playoff bowl teams lose 2.25 of 11 tracked starters against 1.07 in the regular season; the playoff first round shows no excess (CLA-062 §3.2).

### 4.4 Floors and ceilings [C]

- Floors, ladder 0.85+: 292 legs, 90.8% observed against 89.3%; postseason 49 legs, 93.9%; ladder 0.90+: 120 legs, 94.2% against 92.3%. Only 35 legs reach 0.93. Supply is receptions 2+ for high-volume receivers and little else. QB1 out did not hurt floors (34 legs, 91.2%).
- NO-ceilings, ladder YES 0.10 or less: 3,154 legs, NO hit 95.7%. With vacancy share 0.25+: 94.0% (713 legs) against 96.1% without. Rush-yard NO legs: 99.0% (390 legs); with RB1 sat 36 of 36.
- **No leg was priced.** The Kalshi series list has no NCAAF player-prop series (only team rushing and receiving series), and no prop-line history is on disk [V].

**NCAAF rules [H]:** `ceiling_elevated` for a receiver when exactly one top-three receiver is out or the absent receiving-yard share is in [0.25, 0.40); for a rusher when RB1 is out and the player is the lead remaining back, or the team is favoured by 14+. Vacancy must come from a timestamped opt-out or depth-chart source, which does not exist yet (§10, job F2).

---

## 5. NCAAB players

### 5.1 Features (exact, as specified to the fork)

Panel `CLA-083_scripts/ncaab_pg.jsonl` (built 19:22 PT): player-games with 5+ prior games and prior mean minutes of 18+, from `CLA-069_scripts/game_feats_2027.jsonl` and `pbp_game_2027.jsonl`.

| Field | Definition |
|---|---|
| `mu`, window | previous up to 10 games: points, rebounds, assists, minutes |
| `min_cv`, `min_trend` | minutes SD / mean over the window; last-3 minutes minus window mean (minutes stability) |
| `start_share` | share of window games started |
| `tempo_exp` | own and opponent season-to-date possessions per game, earlier games only (KenPom-style tempo, as-of) |
| `opp_def` | opponent points allowed per possession, earlier games only (defensive profile) |
| `tsp`, `tot`, `itt` | DraftKings close from the team's side, where a line exists |

Rungs: points 10, 15, 20, 25, 30, 35; rebounds 4, 6, 8, 10, 12, 14; assists 2, 4, 6, 8, 10. `up` = `mu + d <= k <= mu + dm` with (d, dm) = (5, 18) points and (2.5, 8) rebounds and assists; `fl` = `k <= mu − d`. Flags: `TEMPO_UP` (expected possessions top fifth), `SOFT_DEF` (opponent efficiency worst fifth), `MIN_UNSTABLE` (minutes CV top fifth), `MIN_TREND` (last-3 at least 4 above mean), `HIGH_TOTAL`.

### 5.2 Results

Full tables: `CLA-083_scripts/ncaab_results.md`. Panel: 17,291 player-games, 2,491 players, 1,774 games, 41 dates, 2026-11-12 to 2026-12-23; 15,835 have a DraftKings close and as-of team features and are used below.

**What finished.** The window-frequency arm, flag rates, finer bands, floors and NO-ceilings for all three stats; the shape ladder walk-forward for points (four expanding folds). **Not computed:** the context arm for any stat, and the ladder for rebounds and assists (both stopped at the runner's time cap).

Points, walk-forward [C]:

| Cell | Test legs | Player-games | Hit rate | Brier frequency | Brier ladder | Ladder − frequency (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Breakout, 4 folds | 37,920 | 14,500 | 6.03% | 0.0581 | 0.0539 | −0.0042 (0.0002) |
| Breakout, last fold | 9,937 | 3,821 | 6.03% | 0.0576 | 0.0540 | −0.0036 (0.0002) |
| Floor, 4 folds | 2,365 | 2,056 | 80.6% | 0.1601 | 0.1545 | −0.0056 (0.0019) |

Ladder reliability, points breakout (legs, predicted → observed): 10,535, 1.3 → 1.0; 8,316, 2.9 → 2.9; 4,528, 4.9 → 4.6; 3,229, 7.0 → 7.5; 4,758, 9.9 → 10.2; 5,616, 15.5 → 14.9; 938, 21.7 → 18.4. The window frequency over-states breakouts by a third to a half (its 20–35% bin: 24.6% predicted, 13.6% observed) and is worse than a constant in every breakout cell. The floor ladder's weights changed sign between folds; it is unfit for use.

Flags, points breakout region, observed against the ladder [C]:

| Flag | Legs on | Observed | Ladder | Observed − ladder (SE) | Lift | On/off rate ratio: points, rebounds, assists |
|---|---:|---:|---:|---:|---:|---|
| `HIGH_TOTAL` (155.5+) | 8,514 | 7.05% | 6.28% | +0.76 (0.28) | 1.12 | 1.22, 1.06, 1.33 |
| `SOFT_DEF` (1.096+ points per possession allowed) | 7,194 | 6.92% | 6.26% | +0.66 (0.33) | 1.11 | 1.23, 1.18, 1.44 |
| `TEMPO_UP` (72.25+ possessions) | 7,097 | 6.72% | 6.33% | +0.40 (0.38) | 1.06 | 1.14, 1.08, 1.07 |
| `MIN_UNSTABLE` (CV 0.303+) | 7,696 | 5.80% | 6.16% | −0.36 (0.31) | 0.94 | 0.98, 1.09, 0.85 |
| `MIN_TREND` (last-3 at least 4 above mean) | 4,733 | 5.94% | 6.23% | −0.29 (0.46) | 0.95 | 0.97, 1.16, 1.20 |

Finer bands [C]: opponent defence is a gradient (points breakout rate 5.1%, 5.9%, 6.1%, 6.6%, 7.2% across five rising bands, flat above 1.13), so it belongs in the model as a continuous term. Tempo is not monotone around its cut for points (70–71.25 runs above 72.25–73.5), so the quintile flag is a threshold artefact. The total effect sits at 160+ (7.65% against 5.5–6.4% below); a 155.5 cut mixes a flat band with the live one. Minutes CV is flat. A rising minutes trend helps rebounds from +4 and assists from +6, not points.

Floors and minutes stability [C]. Legs where the player cleared the rung in every game of the window:

| Cell | Points: legs, observed | Rebounds | Assists |
|---|---|---|---|
| All | 920, 83.7% | 985, 85.4% | 770, 90.4% |
| Minutes CV under 0.186 | 604, 83.6% | 522, 87.2% | 479, 89.6% |
| Minutes CV 0.261+ | 69, 79.7% | 104, 81.7% | 62, 87.1% |
| Last-3 minutes more than 4 below mean | 27, 74.1% | 22, 81.8% | 32, 81.3% |
| Spread 15+ either way | 200, 83.0% | 208, 83.7% | 211, 90.5% |

Unstable minutes cost 4 to 5 points on points and rebounds floors, and a falling minutes trend about 10 (64 of 81 pooled, 79.0%); every gap is inside two standard errors. A blowout spread does not move floors.

NO-ceilings, points, ladder NO 0.92+ [C]: 26,608 legs, NO hit 97.03% against 96.90% predicted. With `HIGH_TOTAL` 96.47% against 97.20% without; `SOFT_DEF` 96.83% against 97.08%; `TEMPO_UP` 96.73% against 97.10%. No flag moves a NO leg by a full point. No NCAAB leg was priced; no prop-line history is on disk.

**NCAAB rules [H]:** serve the points ladder in the breakout region. Do not serve any NCAAB floor at 0.90: the only cell that reached it is assists with a perfect window, stable minutes (CV under 0.26) and no falling trend, and it stays in shadow. No ceiling veto; log total 160+ and opponent defence as continuous context.

What prior reports already measured [V]: season-to-date box sums reproduce the KenPom snapshot's raw rates at r of 0.9993 or more, so as-of tempo needs no vendor file (CLA-061). CLA-069 found a tercile-cell contrast at z = 5 fell to z = 1.5 under a continuous spread control, which is the check any NCAAB flag here must pass. The pre-bet audit bans NCAAB on Kalshi tickets (`zero_ncaab_on_kalshi`), so NCAAB output can only feed Dabble slips.

---

## 6. MLB batters and pitchers (pre-build for Opening Day 2027)

Full tables: `CLA-083_scripts/mlb_results.md`.

### 6.1 What exists [V]

The specialist walk-forward (`research/mlb_specialist/backtests/`) trains on 2019 to T−1 and tests 2024, 2025 and 2026 separately (about 4,940 starts and 44,500 starting-batter games per season). Park (`park_kbf_rel`, Savant indices on a 3-year window ending the previous season), weather (`temp_eff`, `wind_out`, `wind_cross`, `roof`), umpire (`ump_kbf_rel`, `ump_called_rel`), opposing lineup (confirmed nine) and opposing starter are already features. Exact formulas are in the results file §1. The box/feature parquet tables are on Drive, not on this box, so no player-game table could be rebuilt.

### 6.2 Pitcher strikeouts [V]

Brier at rung 8+ by season (2024 / 2025 / 2026): pitcher baseline 0.1167 / 0.1136 / 0.1058; 35-feature set with park, temperature and umpire 0.1129 / 0.1110 / 0.1024; plus Statcast, wind and umpire called-strike terms 0.1125 / 0.1101 / 0.1012; plus confirmed lineup 0.1114 / 0.1092 / 0.1009. At 9+ and 10+ each step is 0.0008 or less.

| Zone (three seasons pooled, lineup set) | Rung | n | Predicted | Observed | Gap (bucket SE) |
|---|---|---:|---:|---:|---:|
| Breakout band 5–10% YES | 9+ | 3,145 | 7.2% | 8.3% | +1.1 (0.5) |
| Breakout band 0–5% YES | 10+ | 11,782 | 1.7% | 2.0% | +0.3 (0.1) |
| NO-ceiling (YES under 10%) | 8+ | 7,405 | 94.8% NO | 94.7% | −0.1 (0.3) |
| NO-ceiling | 9+ | 10,966 | 96.3% NO | 95.8% | −0.5 (0.2) |
| NO-ceiling | 10+ | 13,606 | 97.6% NO | 97.2% | −0.4 (0.1) |
| Floor 90–95% YES | 3+ | 3,077 | 92.5% | 91.5% | −1.0 (0.5) |
| Floor 90–95% YES | 2+ | 4,746 | 92.8% | 92.7% | −0.1 (0.4) |
| Floor 95%+ YES | 2+ | 6,481 | 97.2% | 96.8% | −0.3 (0.2) |

Strikeout breakouts arrive 0.3 to 1.1 points more often than the model says in its lowest bands in 2024–2025 (2026 has the opposite sign). Against Kalshi in 2026 the strikeout model did not beat the mid (+0.0019 Brier, SE 0.0012, n 2,462).

### 6.3 Batter hits and total bases [V]

| Leg (confirmed-lineup set, pooled) | Band | n | Predicted | Observed | Gap (bucket SE) |
|---|---|---:|---:|---:|---:|
| Hits 2+ | 30–40% | 12,827 | 32.9% | 31.1% | −1.8 (0.4) |
| Hits 3+ | 10–20% | 3,630 | 11.7% | 9.5% | −2.1 (0.5) |
| Total bases 3+ | 30–40% | 9,376 | 33.0% | 30.3% | −2.7 (0.5) |
| Total bases 4+ | 30–40% | 1,205 | 32.4% | 27.4% | −5.0 (1.3) |
| Total bases 5+ | 20–30% | 324 | 21.8% | 17.9% | −3.9 (2.1) |
| Hits 3+ NO (YES under 10%) | — | 129,829 | 95.5% NO | 95.5% | 0.0 (0.1) |
| Total bases 4+ NO | — | 25,117 | 92.2% NO | 92.0% | −0.2 (0.2) |
| Total bases 5+ NO | — | 108,970 | 94.0% NO | 94.1% | +0.1 (0.1) |

**The batter model is over-confident in its top band at every right-tail rung, and the gap grows with the rung.** A batter breakout flag must shrink that band before use. Hits 1+ never reaches 0.85 (best band 72.6% predicted, 70.3% observed, n 14,923), so there is no batter YES floor. Feature gain shares for 2026: expected plate appearances, market implied total and opposing starter lead; no park, weather or umpire feature is in the top twelve.

### 6.4 Park, weather and opposing starter at team level [C]

`mlb_tg.jsonl`: 9,118 team-games of 2024–2025, features from earlier dates only (team form over 30 games; hits allowed in the opposing starter's previous 10 starts; prior-season park hit factor; box-score temperature and wind, which a live build must replace with forecast-vintage weather).

| Cell | n | 12+ hits (SE) | 14+ hits (SE) | 5+ hits floor (SE) |
|---|---:|---:|---:|---:|
| All | 9,118 | 15.8% (0.4) | 7.2% (0.3) | 87.5% (0.4) |
| Opposing starter, stingiest band | 1,287 | 12.7% (1.0) | 5.3% (0.6) | 83.5% (1.1) |
| Opposing starter, most hittable band | 565 | 24.3% (1.8) | 12.6% (1.4) | 91.3% (1.2) |
| Park factor under 0.95 | 1,947 | 11.3% (0.7) | 5.1% (0.5) | 85.2% (0.9) |
| Park factor 1.10+ | 912 | 21.8% (1.4) | 10.0% (1.0) | 90.8% (1.0) |
| Temperature under 55°F | 292 | 10.6% (2.0) | 3.1% (1.2) | 85.6% (2.2) |
| Temperature 92°F+ | 212 | 23.1% (2.8) | 15.6% (2.4) | 93.4% (1.3) |
| Wind out 10–14 mph | 752 | 18.2% (1.4) | 8.5% (1.0) | 88.8% (1.2) |
| Wind out 15+ mph | 255 | 14.9% (2.2) | 5.5% (1.5) | 89.0% (1.8) |

Starter, park and temperature each double the team right tail from worst to best band, with monotone paths for starter and temperature; the middle park bands are flat; wind is not monotone. Context moves the tail about twice as much, in relative terms, as it moves the floor. These cells are single-factor rates with no control, they overlap, and the closing total already carries most of the weather effect (CLA-032 §3.2 [V]). 

Walk-forward on the team right tail (rungs 11+ to 14+ hits; four expanding folds from 2024-07-01; 27,563 out-of-fold rung rows, 3,450 games, 261 dates) [C]:

| Arm | Brier | Log loss |
|---|---:|---:|
| Training base rate | 0.1245 | 0.4156 |
| Ladder on team form | 0.1216 | 0.4041 |
| Ladder + starter, park, temperature, wind, roof, home | 0.1199 | 0.3979 |

Context minus ladder: Brier −0.0018 (SE 0.0004), log loss −0.0062 (SE 0.0013); by rung −0.0034 at 11+, −0.0020 at 12+, −0.0012 at 13+, −0.0005 (SE 0.0003) at 14+. The gain shrinks as the rung rises. Starter, park, temperature, wind and home weights kept their sign in all four folds. The ladder alone under-states weak-starter games by 6.0 points (SE 1.1), hitter parks by 5.1 (1.4), 85°F+ by 3.0 (1.1), and a weak starter in a park with factor 1.05+ by 10.1 (2.0); with the context terms every residual is inside two standard errors. The floor region of this walk-forward was not computed.

### 6.5 Umpire [V]

The specialist's umpire features use the plate umpire who worked the game. No file records when the assignment became public, and the readable schedules carry no officials. Whether the umpire is known before first pitch is not established on this box. CLA-070 found the bundle containing the umpire terms changed 90%+ leg accuracy by nothing measurable.

**MLB rules [H]:** serve the specialist's probabilities with a shrink on the batter top band (multiply YES by 0.92 for hits 2+ and total bases 3+, 0.85 for total bases 4+ and 5+, when the raw value is in its top band from the table above; refit in April). `ceiling_elevated` for a strikeout NO leg when the specialist YES is in the 5–10% band at 9+ or above. Flags `HOT` (forecast 92°F+), `HITTER_PARK` (factor 1.10+), `SOFT_SP` (starter band top) are logged for batters and tested forward; none is applied.

---

## 7. How flags interact with floor legs and NO-ceiling legs

| Sport | Flag effect on a NO-ceiling leg for the same player | Flag effect on a floor (YES) leg | Rule (shadow) |
|---|---|---|---|
| NHL points, goals | Two or more flags: YES rate 5.3–5.8% against 2.3% unflagged at the same ladder level; real legs −4.9 points against ask | None detected (shots 1+ floors within error under every flag) | Veto NO when `flag_count >= 2`, or `>= 1` at ask 0.92+. Floors: no adjustment |
| NHL shots | Pace only; ceiling cost under 1 point | None | Log, no veto |
| NCAAF receivers | Vacancy 25%+: NO hit 94.0% against 96.1% | QB1 out and underdog status did not lower floors (small n) | Veto NO inside the vacancy band; floors need the player to have played the last game |
| NCAAF rushers | RB1 out raises breakouts for the lead remaining back; rush NO legs otherwise hit 99.0% | Postseason rush floors 65.7% against 71.5% (99 legs, SE 5.3) | Veto NO for the lead remaining back; no rush floors in bowls until 300 legs |
| MLB strikeouts | Lowest bands under-state breakouts by 0.3–1.1 points | Calibrated within 0.5 points except 3+ at 90–95% (−1.0) | Cap NO at the observed bucket rate |
| MLB batters | NO legs at hits 3+, total bases 4+ and 5+ calibrated within 0.2 | No floor exists | Shrink the top YES band; no YES floors |
| NCAAB | Points NO at ladder 0.92+: no flag costs a full point (97.2% against 96.5% under a high total) | Unstable or falling minutes: floors 4 to 10 points lower, inside two SE; perfect-window floors hit only 84–90% | No veto. No floor served at 0.90 |

General rules [H]:
1. A flag never raises a served YES probability. The ladder is served; flags cap or veto the NO side.
2. A floor leg is eligible on the ladder alone, plus role-stability checks (played the previous game; window of 8+ games for NHL, 2+ for NCAAF).
3. A breakout flag on player A does not veto floors on A's teammates. No teammate effect was tested except NCAAF redistribution, which raises the next back's volume.
4. Ceiling at its exposure cap: take the next player in the alternates block. Never drop to a tighter rung on the same player.

---

## 8. Alt-line rungs to evaluate, by venue

| Sport | Stat | Breakout rungs (watch and NO-ceiling) | Floor rungs | Venue today |
|---|---|---|---|---|
| NHL | Points | 2+, 3+ (1+ for depth skaters) | none reach 0.87 | Kalshi `KXNHLPTS` (NO legs; YES only as `*PROT`) |
| NHL | Shots on goal | 4+, 5+, 6+, 7+ | 1+ (2+ at mean 4 or more) | Dabble only; no Kalshi series seen |
| NHL | Goals | 1+ for non-scorers, 2+ | none | Dabble; Kalshi series not seen in the tracker |
| NCAAB | Points, rebounds, assists | 20+ to 35+; 10+ to 14+; 8+, 10+ | 10+ points for 18+ scorers; 4+ rebounds; 2+ assists | Dabble only (Kalshi audit bans NCAAB) |
| NCAAF | Rush yards, receiving yards, receptions | 75+ to 150+; 75+ to 125+; 6+, 8+ | receptions 2+ | Dabble only; no Kalshi player series |
| MLB | Strikeouts | 8+, 9+, 10+ | 2+, 3+, 4+ | Kalshi from Opening Day 2027 |
| MLB | Hits, total bases | hits 2+, 3+; total bases 3+, 4+, 5+ | none | Kalshi and Dabble from Opening Day 2027 |

---

## 9. Unified shadow output

### 9.1 File and schema

`research/claude_architect/shadow/rt_breakout_<sport>_<slate_date>.jsonl`, one row per player, stat and rung. It is a superset of the CLA-081 (NFL) and CLA-082 (NBA) rows, so all six sports can share one reader.

```json
{
  "schema": "rt_breakout.v1", "shadow_only": true,
  "sport": "NHL", "slate_date": "2026-12-27", "generated_utc": "2026-12-27T23:05:00Z",
  "event_id": "2026020601", "start_utc": "2026-12-28T00:00:00Z", "state": "PRE_CONFIRM",
  "player_id": "8477934", "player": "…", "team": "EDM", "opp": "CGY", "role": "F",
  "stat": "pts", "rung": 2, "region": "up",
  "mu_prior": 0.85, "mu_shrunk": 0.79, "window_n": 20, "window_max": 3,
  "p_freq": 0.214, "p_ladder": 0.188, "p_context": null, "p_served": 0.188,
  "flags": ["PP1", "PACE_UP"], "flag_count": 2, "late_flags": ["WEAK_G"],
  "context": {"ppsh": 0.19, "gq": 0.1102, "pace": 121.3, "oga": 3.7, "l3d": 0.4},
  "feature_asof": {"stats_through": "2026-12-26", "goalie_status_utc": "…", "line_utc": null,
                   "vacancy_source": null, "weather_vintage_utc": null, "umpire_known_utc": null},
  "ceiling_elevated": true,
  "no_veto": {"fired": true, "rule": "nhl.flag_count>=2", "p_no_capped": 0.756},
  "floor_ok": false, "clean_floor": false,
  "venue_legs": [
    {"venue": "Kalshi", "ticker": "KXNHLPTS-…-2", "is_prot": false, "side": "no",
     "bid": 0.80, "ask": 0.82, "eligible": false, "reason": "ceiling_elevated"},
    {"venue": "Dabble", "line": 1.5, "side": "less", "no_vig": 0.80, "eligible": false, "reason": "ceiling_elevated"}],
  "gate_status": "bp87_rule2_ok|bp85_pending|ncaab_banned_on_kalshi|no_series",
  "exposure": {"tickets_using_leg": 0, "cap": 1, "alternate_rank": null},
  "prod": {"model_p": null, "cal_p": null},
  "stake_usd": 0.00, "outcome": null, "actual": null, "model_version": "ladder-2026-12-26"
}
```

Sport-specific values:

| Key | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|
| `role` | F, D | G, F, C | RB, WR, TE | SP, batter slot |
| `stat` | `sog`, `pts`, `gls` | `pts`, `reb`, `ast` | `rush_yds`, `rec_yds`, `rec` | `k`, `hits`, `tb` |
| `context` keys | `ppsh, gq, pace, osa, oga, l3d, toi` | `tempo_exp, opp_def, min_cv, min_trend, start_share, itt` | `vcar, vrecy, rbsat, wrsat, qbsat, tsp, itt, lay, grp` | `park_idx, temp_f, wind_out, sp_band, opp_k, ump_idx, lineup_confirmed` |
| `state` | `PRE_CONFIRM`, `GOALIES_CONFIRMED` | `PRE_LINEUP`, `LINEUP` | `PRE_OPTOUT_LIST`, `POST_INACTIVES` | `PROBABLES`, `LINEUP_CONFIRMED` |
| `flags` | `PP1, WEAK_G, PACE_UP, SOFT_GA, SOFT_SA, TOI_UP` | `TEMPO_UP, SOFT_DEF, MIN_UNSTABLE, MIN_TREND, HIGH_TOTAL` | `WR_VACANCY_BAND, RB1_OUT_LEAD, BIG_FAV, BIG_DOG_NEG` | `HOT, HITTER_PARK, SOFT_SP, K_LOW_BAND` |

`p_served` is `p_ladder` (MLB: the specialist probability after the §6 shrink). `p_context` stays null until a context arm passes §12.

### 9.2 Ranking blocks (one markdown block per sport and slate)

```
A. BREAKOUT WATCH   keep region=up and flag_count >= 2 (sport rule); sort by flag_count desc, then p_ladder desc
   player | stat rung+ | mu | p_ladder | flags | NO ask | YES ask
B. PROT FLOORS      keep floor_ok; highest qualifying rung per player-stat; sort by p_served desc
   player | stat rung+ | mu | p_served | YES ask | venue
C. CEILING VETO     every NO-ceiling candidate with ceiling_elevated
   player | stat rung+ | window_max | NO ask | p_no ladder | p_no_capped | rule | gate_status
D. CEILING ALTERNATES   unflagged NO candidates, ONE ROW PER PLAYER, sort by min(p_no ladder, NO ask) desc
   player | stat rung+ | NO ask | min(ladder, ask) | tickets_using_leg
```

### 9.3 Standing rules carried into any ticket built from these files

- Six core sports only. This report covers NHL, NCAAB, NCAAF and MLB.
- Every Kalshi parlay keeps Protected Picks enabled. Every YES player prop uses its `*PROT` ticker; block B is the only YES source and `venue_legs[].is_prot` must be true for a Kalshi YES.
- Dabble slips are exactly 16 legs. These files rank legs; they do not build slips.
- A ceiling rung at its exposure cap (BP-87: one ticket per NO leg per slate): the builder takes the next **player** in block D. It never moves to a tighter rung on the same player, which is why block D holds one rung per player.
- Rank by true hit probability (`p_served`, or `min(ladder, ask)` for NO legs), not by quote EV.
- Stakes in dollars. Shadow stake is $0.00. This report requests no live stake.

---

## 10. Prototype (Python, not executed in this session)

Python was refused in the runner, so this was not run. The NHL constants are the ones used in the `jq` passes.

```python
import math

NHL = {"d": {"sog": (1.5, 5), "pts": (0.5, 3), "gls": (0.5, 2.5)}, "nb_size": 15, "shrink_n": 5,
       "cut": {"ppsh": 0.12, "gq": 0.1083, "pace": 119.6, "oga": 3.64, "l3d": 1.5}}

def pois_tail(mu, k):
    p = s = 0.0; term = math.exp(-mu)
    for x in range(k):
        s += term; term *= mu / (x + 1)
    return 1.0 - s

def nb_tail(mu, k, r=15):
    term = (r / (r + mu)) ** r; s = 0.0
    for x in range(k):
        s += term; term *= (x + r) / (x + 1) * mu / (r + mu)
    return 1.0 - s

def nhl_row(stat, k, window, league_mean, ctx, no_ask=None):
    mu = sum(window) / len(window)
    mus = (sum(window) + NHL["shrink_n"] * league_mean) / (len(window) + NHL["shrink_n"])
    d, dm = NHL["d"][stat]
    region = "up" if mu + d <= k <= mu + dm else ("fl" if stat == "sog" and k <= mu - 1 else "mid")
    p = nb_tail(mus, k) if stat == "sog" else pois_tail(mus, k)
    c = NHL["cut"]
    flags = [n for n, on in [("PP1", ctx["ppsh"] >= c["ppsh"]), ("WEAK_G", ctx["gq"] >= c["gq"]),
                             ("PACE_UP", ctx["pace"] >= c["pace"]), ("SOFT_GA", ctx["oga"] >= c["oga"]),
                             ("TOI_UP", ctx["l3d"] >= c["l3d"])] if on]
    elevated = region == "up" and stat in ("pts", "gls") and (
        len(flags) >= 2 or (len(flags) >= 1 and no_ask is not None and no_ask >= 0.92))
    return {"region": region, "mu_prior": mu, "mu_shrunk": mus, "p_ladder": p, "p_served": p,
            "flags": flags, "flag_count": len(flags), "ceiling_elevated": elevated,
            "no_veto": {"fired": elevated, "p_no_capped": 1 - min(1.0, 1.3 * p) if elevated else None},
            "floor_ok": region == "fl" and p >= 0.90 and len(window) >= 8}

def pick_ceiling(candidates, used_legs, cap=1):
    """candidates: block D rows, one per player, sorted by min(ladder NO, ask) desc."""
    for row in candidates:
        if row["ceiling_elevated"]:
            continue
        if used_legs.get(row["leg_id"], 0) >= cap:
            continue          # cap reached: move to the next PLAYER, never a tighter rung
        return row
    return None
```

NCAAF uses the same shape with the frozen logistic weights in `ncaaf_results.md` §3 and the band rules of §4.4. MLB wraps the specialist's output with the §6 shrink.

---

## 11. Paid feeds and data pulls

- **Evolving-Hockey and KenPom** folders hold one snapshot (2026-12-26). They are forward-only: store each daily snapshot with its capture time and use it for games after that time. The as-of twins used here (shrunk goalie goals-against per shot; season-to-date possessions and efficiency) stand in for goals saved above expected and adjusted tempo until 30 snapshots exist.
- **F1 (NHL):** daily capture of projected PP1 units and confirmed goalies with timestamps; needed to move `WEAK_G` from a late flag to a morning flag.
- **F2 (NCAAF):** a timestamped opt-out, portal and depth-chart list per bowl team. Without it the vacancy flags are post-kickoff knowledge.
- **F3 (MLB):** restore `box_pit`, `box_bat`, `games`, `parks`, `weather` from Drive so a player-game walk-forward with paired errors can run; record the time the plate umpire assignment is published; store forecast-vintage weather.
- **F4 (NCAAB):** fit the rebounds and assists ladders and the context arm in Python (the inline fits did not finish), with opponent defence and total as continuous terms; add player prop line history, none of which is on disk.

---

## 12. Promotion criteria (fixed before the forward run)

| Item | Sample required | Pass rule |
|---|---|---|
| NHL ceiling veto | 30+ slate dates and 300+ vetoed real Kalshi NO legs | vetoed legs hit − ask at or below −3.0 points with the date-clustered upper 90% bound below 0; unvetoed legs at or above ask − 1.0 |
| NHL shots 1+ floor | 300+ legs at `p_served >= 0.90` | observed 0.90+ and within 2 points of predicted; Brier at or below the window-frequency arm |
| NCAAF vacancy band | next bowl season plus 2027 regular season: 150+ flagged player-games from a pregame source | flagged breakout rate at least 1.3 × ladder with the lower 90% bound above 1.0; priced legs exist |
| MLB batter shrink | April–May 2027, 2,000+ top-band legs | shrunk band within 1 point of observed; Brier at or below the raw specialist |
| MLB strikeout ceiling cap | 1,000+ NO legs at 9+ and 10+ | capped probability within 0.5 points of observed |
| Any context arm (`p_context`) | 4+ chronological folds | paired Brier difference below 0 by 2 clustered SE, and the same sign in the last fold |
| NCAAB | results file reviewed | same rules as NHL, on Dabble legs |

Kill rule: any promoted veto whose vetoed legs hit at or above ask over 300 legs is removed. Any change to BP-85 or BP-87 is the owner's decision; nothing here asks for one.

---

## 13. Risks and open items

- NHL evidence is 49 slate dates of one season; the real-leg test is 14 dates and Kalshi points NO legs only.
- The stacked-flag veto was chosen after looking at about twenty cells. The forward test in §12 is the only valid confirmation.
- The goalie flag uses the actual starter; `isn1` in the source marks 46% of team-games as "not the No.1", which looks too high and was not audited. The backup flag is not used.
- A "new to the power play" flag was coded but matched zero rows because missing prior-season values defaulted to the threshold; it is untested.
- NCAAF vacancy is post-kickoff knowledge, the reason for absence is unknown, and two summary files written at 19:12 PT were not added.
- MLB rungs of one start are correlated, so bucket errors are too small. No paired per-start differences exist in the readable files.
- NCAAB has no fitted context arm and no ladder for rebounds or assists; its as-of defence figures are not opponent-adjusted, so a weak defence partly reflects schedule. Its flag cuts are whole-panel 80th percentiles (no outcome used).
- The fork results for NCAAB, NCAAF and MLB were read and quoted, not re-run. The MLB out-of-fold file ends in a cut-off line (read the first 27,567 lines), and `ncaab_oof0.jsonl` also has a truncated last line (8 of 598 last-fold floor rows are missing).
- Empty files `nhl_oof_sog.jsonl`, `nhl_oof_pts.jsonl`, `nhl_oof_gls.jsonl` are the stopped logistic fits; ignore them.

---

## 14. Reproduction

All files are in `research/claude_architect/reports/CLA-083_scripts/`.

| File | Content |
|---|---|
| `nhl_pg.jsonl` | 11,358 skater-games with strictly prior features |
| `nhl_legs.jsonl` | one row per skater-game, stat and rung for blocks 1–4: region, `mu`, `mus`, `y`, `p0` (ladder), `pe` (frequency), flags `f`, `nf` |
| `nhl_README.md` | the two build programs and the pass list |
| `ncaaf_pg.jsonl`, `ncaaf_oof.jsonl`, `ncaaf_results.md` | NCAAF panel, out-of-fold legs with weights, full tables |
| `mlb_games_hits.jsonl`, `mlb_tg.jsonl`, `mlb_results.md` | MLB team-hits tables and full results |
| `ncaab_pg.jsonl`, `ncaab_oof0.jsonl`, `ncaab_results.md`, `ncaab_README.md` | NCAAB panel, points ladder out-of-fold rows, full tables, programs |

Date-clustered standard error of a mean of `f`: with per-date deviations `d_c = sum_c(f) − n_c × mean` over `C` dates, `se = sqrt(C/(C−1) × sum(d_c²)) / n`.

# CLA-131 — Walk-forward validation: opponent blitz rate and quarterback response

Claude Architect, Worker 7. Written December 26, 2026, about 11:00 PM PT. Research only: no production code, database, daemon, bet, RFQ, commit or push was touched. Stake change recommended by this report: **$0**.

Evidence labels: **[M]** measured in this session from files on disk; **[C]** cited from an earlier study in the repo (path given); **[P]** proposal, not yet tested; **[V]** verified fact about the environment.

---

## 0. Verdict

**Reject for promotion.** Opponent blitz rate and quarterback response to it do not improve realized hit rate or calibration of 90%+ legs, protected floors, NO ceilings, right-tail breakouts or tail-total boosters in any walk-forward test run here.

- 414 walk-forward Brier tests across five leg panels: **1 improved at 2 standard errors, 50 got worse at 2 standard errors**. About 10 improvements would be expected from noise alone [M].
- Pooled 90%+ floors (4,562 legs, 116 weeks): 93.3% against high-blitz defences, 93.6% against low-blitz defences. Brier change −0.00001 ± 0.00003 [M].
- Four earlier studies that used the real FTN blitz charting against market closes were also null [C].

Two things survive as **shadow-only** leads, neither of them a blitz effect:

1. A *pressure* twin (opponent quarterback-hit rate, not blitz rate): reception floors rated 90%+ hit 95.4% against bottom-third pressure defences and 91.9% against top-third (difference 3.5 points, about 2.9 standard errors before any multiple-testing correction, same sign in 4 of 5 seasons). Walk-forward Brier gain −0.00013 ± 0.00015, not significant.
2. Alternate-spread legs: underdog floors and favourite ceilings rated 90%+ each show one bucket about 2 points above its baseline. Neither is monotone across buckets and neither improves Brier at 2 standard errors.

**Caveat that governs everything below:** the real blitz charting (FTN `n_blitzers`, PFR `times_blitzed`, participation `number_of_pass_rushers`) could not be opened in this runner. The backtest uses a box-score twin whose validity I measured (section 3.3) and found moderate at best. So the verdict is "the twin is null, and the real feature was already null four times on mid-band legs"; the real feature on 90%+ legs remains formally untested. Section 7.5 specifies that job and the result that would close the topic.

---

## 1. Summary of findings

1. **Data.** FTN and PFR files are outside the repo; participation and play-by-play are parquet or gzip, which this runner cannot read [V]. I built a twin from nflverse weekly player stats, 2020–2026: 31,175 defensive player-game rows, 3,841 defence team-games [M].
2. **Twin quality.** The blitz twin is the opponent's quarterback hits by defensive backs per dropback. Against the PFF snapshot it correlates 0.57 with defensive-back share of pass-rush snaps, 0.30 with all non-lineman rush share, and 0.14 with rushers per pass play. First-half to second-half persistence inside a season is 0.32. It is a weak-to-moderate proxy for secondary blitzing and a poor proxy for linebacker blitzing [M].
3. **90%+ floors.** No blitz bucket differs from another by more than 1.2 points on the pooled panel. Quarterback passing-yard floors rated 90%+ hit 95.2% (high blitz), 96.0% (middle), 94.8% (low) [M].
4. **Quarterback response.** A quarterback's prior yards-per-dropback gap against blitz-heavy defences does not predict his next floor. High-blitz opponent with poor prior response: 94.9% on 90%+ floors (413 legs) against 94.5% for the rest. Brier change +0.00002 ± 0.00006 [M].
5. **Checkdown hypothesis.** Running-back reception floors do not rise against blitz-heavy defences. Mid-band RB reception floors hit 60.0% (high blitz), 64.4% (middle), 61.7% (low) [M].
6. **NO ceilings.** Model-rated 90%+ NO legs hit 95.8–96.7% in every blitz and pressure bucket for receptions, receiving yards and rushing yards (53,379 legs) [M].
7. **Right-tail breakouts.** 100+ receiving yards: 8.0%, 8.5%, 8.2% across blitz buckets. 100+ rushing yards: 9.1%, 9.3%, 9.5%. 300+ passing yards is flat. None of 160 ceiling and breakout tests improved Brier [M].
8. **Tail totals.** Total ceilings and floors rated 90%+ are flat across game-level blitz and pressure buckets (Brier changes within ±0.0001) [M].
9. **Yardstick.** A plain quarterback-change flag moves the same 90%+ floors by 6.6 points (87.8% against 94.4%) and mid-band passing floors by 17.5 points. The blitz twin moves them by under 1 point [M].
10. **Real legs.** 223 unique settled NFL legs sit in the December ticket ledger. The one quarterback protected-floor bust (three legs, one game) came against a defence in the top fifth of the blitz twin. One game is an anecdote: high-blitz quarterback floors hit 95.2% historically [M].

---

## 2. Scope, data and what could not be read

Scope is NFL only. Blitz charting exists for no other core sport on disk: NCAAF has no charting source, and the topic does not apply to NBA, NHL, NCAAB or MLB. No soccer, tennis or UFC data was used.

| Source | Path | State | Use |
|---|---|---|---|
| FTN charting (`n_blitzers`, `n_pass_rushers`, `read_thrown`) | `/workspace/nfl_cos050_051/raw/` | Outside the allowed directory [V] | Not read. Prior results cited (section 5.10) |
| PFR advanced (`times_blitzed`, `times_hurried`) | not in repo [C: CLA-066 report] | Absent | Not read |
| Participation 2023–2025 (`number_of_pass_rushers`, `was_pressure`) | `research/nfl_specialist/ns9_cos028/raw/*.parquet` | Parquet, unreadable here [V] | Not read |
| Play-by-play | `…/play_by_play_20xx.csv.gz` | Gzip, unreadable here [V] | Not read |
| nflverse weekly player stats 2020–2026 | `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Readable | Box twins: `def_qb_hits`, `def_sacks`, position group, attempts, sacks suffered |
| PFF pass-rush snapshot, 2026-12-26 | `reports/CLA-118_scripts/pff_rush.jsonl`, `pff_team.jsonl` | Readable | Same-date validity check of the twin only. Never used as a feature |
| Floor panel | `reports/CLA-105_scripts/fl105.jsonl` | 144,297 rows, 2021–2026 | Floors with a walk-forward band baseline `p0` |
| Ceiling panel | `reports/CLA-105_scripts/ceil105.jsonl` | 40,876 player-game-markets | NO ceilings and breakouts at multiples of the prior median |
| Model rung panel | `reports/CLA-081_scripts/preds.jsonl` | 24,746 RB/WR/TE player-game-markets, 2022–2026 | Walk-forward model probability `p2` at seven rungs |
| Game tail legs | `reports/CLA-105_scripts/nfl_legs105.jsonl`, `g105.jsonl` | 68,865 legs, 2010–2026 | Total and alternate-spread tail legs with baseline `p0`; closing total |
| Ticket ledger | `research/loss_autopsy/legs_all.jsonl` | 223 unique settled NFL legs, Dec 14–25 | Post-mortem audit |

Tools: Python, DuckDB and gzip readers are refused in this runner [V]. Every number marked [M] comes from single-line `jq` programs saved in `reports/CLA-131_scripts/README.md`. The prototype Python in that folder was written but **not executed**.

There are no historical Kalshi asks for NFL player props on disk [C: FBQ-521 reports zero NFL prop legs in the quote log]. So this report measures hit rate and calibration against model and band baselines, not against price.

---

## 3. Feature definitions

### 3.1 The real features (not runnable here) [P]

```
valid(play)         = 0 ≤ n_blitzers ≤ n_pass_rushers ≤ 11          # 52 and 63 in the 2026 file become missing
def_blitz_rate      = Σ 1[dropback ∧ valid ∧ n_blitzers ≥ 1] / Σ 1[dropback ∧ valid]
def_rush5_rate      = Σ 1[dropback ∧ valid ∧ n_pass_rushers ≥ 5] / Σ 1[dropback ∧ valid]
qb_ypd_vs_blitz     = shrink × (yards per dropback | blitz − yards per dropback | no blitz)
qb_sack_vs_blitz    = shrink × (sack rate | blitz − sack rate | no blitz)
qb_chk_shift        = shrink × (P(read_thrown ∈ {CHK, SD} or screen | blitz) − same | no blitz)
shrink              = blitzed dropbacks / (blitzed dropbacks + 60)
```

Windows: defence last 8 and last 16 games strictly before kickoff, minimum 4, shrunk with 150 pseudo-dropbacks at the prior-season league rate. Quarterback: last 24 games. A game with more than 2% invalid rusher counts contributes nothing to the window. Invalid counts become missing, never clipped.

### 3.2 The twins that were tested [M]

All are strictly prior to the game being predicted. `dropbacks = pass attempts + sacks` (the weekly file has no scramble count).

| Field | Definition |
|---|---|
| `bz` | (QB hits by the opponent's defensive backs over its last 8 games + 150·λ_DB) / (dropbacks faced + 150). λ_DB is the 2020–2021 league rate, about 0.0118 |
| `bz16` | Same over the last 16 games (previous season allowed, minimum 4 games) |
| `pr` | Same with all QB hits (λ about 0.150). A pressure twin, not a blitz twin |
| `bzr`, `bz16r`, `prr` | Rank of the value among all defences playing that week, 0 to 1. Buckets: low < 1/3, middle, high ≥ 2/3. Fixed cut points, so no threshold is fitted |
| `r_ypd` | Quarterback response: yards per dropback in his prior games against defences with `bz16r` ≥ 2/3, minus the same in his other prior games, times n_hi/(n_hi + 4). Last 24 games with 15+ attempts inside two seasons; needs 2 high-blitz games and 3 others. Applied to the expected starter (the previous team game's primary passer, who started 86.3% of the time) |
| `r_sk` | Same with sacks per dropback |
| `ix` | Interaction: `bz16r` ≥ 2/3 crossed with `r_ypd` ≤ −0.342 ("bad"), ≥ +0.127 ("good") or between. Cut points are the terciles of seasons up to 2022 (1,094 rows) |
| `gbz`, `gpr` | Game level: mean of the two defences' `bz16r` or `prr`. Cuts 0.408 and 0.592, the terciles of a mean of two independent ranks |

Coverage: 3,713 of 3,841 team-games have `bz`; 3,677 have a rank; 2,969 have a quarterback response. 1,551 of 144,297 floor rows have no feature (early 2020 windows) [M].

League rates by season [M]:

| Season | Dropbacks per team-game | DB QB hits per dropback | All QB hits per dropback | Team-games with zero DB hits |
|---|---:|---:|---:|---:|
| 2020 | 37.5 | 1.22% | 15.0% | 66.1% |
| 2021 | 36.8 | 1.14% | 15.1% | 68.4% |
| 2022 | 35.8 | 1.09% | 15.7% | 68.3% |
| 2023 | 36.3 | 1.16% | 16.1% | 66.8% |
| 2024 | 35.0 | 1.05% | 15.7% | 69.7% |
| 2025 | 34.6 | 1.22% | 16.2% | 66.3% |
| 2026 | 35.0 | 1.42% | 16.8% | 64.5% |

Defensive sacks summed from the defence side equal 99.2–100.2% of sacks summed from the offence side in every season, so the two halves of the weekly file agree [M].

### 3.3 How good is the twin? [M]

Same-date check against the PFF snapshot of December 26, 2026 (32 teams, 14.25 games each). PFF pass-rush snaps by position: interior 33,884, edge 31,865, linebacker 4,821, safety 1,829, cornerback 788. Defensive backs are 3.6% of rush snaps on average (team range 1.3% to 6.1%); all non-linemen 10.2% (6.4% to 20.4%); rushers per pass play average 4.20 (3.59 to 4.79).

| Twin (2026 season total) | PFF quantity | Correlation |
|---|---|---:|
| DB QB hits per dropback | DB share of pass-rush snaps | 0.57 |
| DB QB hits per dropback | Non-lineman share of pass-rush snaps | 0.30 |
| DB QB hits per dropback | Rushers per pass play | 0.14 |
| All QB hits per dropback | PFF pressures per pass play | 0.75 |
| All QB hits per dropback | Rushers per pass play | 0.43 |

Persistence: across 224 team-seasons, the first eight games' DB-hit rate correlates 0.32 with the next eight; the all-hit rate, 0.31.

Reading: with 0.4 defensive-back hits per team-game the twin is sparse, and an 8-game window holds about three events. It captures secondary blitzing moderately and overall blitz frequency poorly. A null result on the twin therefore lowers, but does not eliminate, the chance that the real feature matters. Section 5.10 is what makes the rejection firm.

---

## 4. Walk-forward design

- **Chronology.** Every feature uses games before the prediction game. Every baseline uses earlier seasons only (`p0` in the CLA-105 panels; `p2` in the CLA-081 panel is fitted on earlier seasons). Bucket cut points are fixed ranks, so each season is out of sample for the bucket tables.
- **Brier test.** For test season S in 2023–2026, the bucket haircut is Σ(y − p) over that bucket in earlier seasons, divided by (n + 50). The comparison is a pooled haircut built the same way without buckets, so a feature earns no credit for fixing a bias every bucket shares. ΔBrier = Brier(bucket haircut) − Brier(pooled haircut). Negative is better.
- **Ceiling panel.** Baseline is the expanding rate of the same market, position and rung in earlier seasons. Bucket probability is (hits + 50·p0)/(n + 50).
- **Errors.** Standard errors are clustered by NFL week (76 test weeks). Several rungs of one player-game are strongly correlated; clustering covers that.
- **Multiplicity.** 414 Brier tests were run and roughly 130 bucket tables read. A lone bucket contrast needs about 3.5 standard errors to survive a Bonferroni correction at that count.
- **Leg classes.** "90%+ YES" means baseline or model probability ≥ 0.90. "90%+ NO" means model YES probability ≤ 0.10. No real ask is involved.

---

## 5. Results

### 5.1 All 414 walk-forward tests [M]

| Panel | Baseline | Tests | Better at 2 SE | Worse at 2 SE | Median ΔBrier |
|---|---|---:|---:|---:|---:|
| Floors (bucket features) | band rate `p0` | 70 | 0 | 8 | +0.00010 |
| Floors (top-decile, double-high, sack response) | band rate `p0` | 32 | 0 | 2 | +0.00004 |
| Ceilings and breakouts | expanding rung rate | 160 | 0 | 24 | +0.00005 |
| Game tail legs | class rate `p0` | 62 | 0 | 4 | +0.00004 |
| RB/WR/TE rungs | CLA-081 model `p2` | 90 | 1 | 12 | +0.00002 |
| **Total** | | **414** | **1** | **50** | |

The one improvement is rushing yards 40+ with `bz16` (−0.00039 ± 0.00017, t = −2.3). Under the null about 10 of 414 would reach that mark. The median test makes Brier slightly worse, which is what fitting noise looks like.

### 5.2 Floors rated 90%+ against the band baseline [M]

Pooled over quarterback passing yards, rushing yards and receptions: 4,562 legs in 116 weeks, mean `p0` 93.7%, hit 93.7%, Brier 0.0587.

| Feature | Bucket | Legs | Hit | Gap to `p0` (± SE) | ΔBrier (± SE) |
|---|---|---:|---:|---:|---:|
| Blitz twin, 16 games | low | 1,584 | 93.6% | −0.1 ± 0.7 | −0.00001 ± 0.00003 |
| | middle | 1,400 | 94.4% | +0.7 ± 0.7 | |
| | high | 1,578 | 93.3% | −0.4 ± 0.6 | |
| Blitz twin, 8 games | low | 1,570 | 93.5% | −0.2 ± 0.8 | +0.00004 ± 0.00004 |
| | middle | 1,412 | 94.5% | +0.8 ± 0.6 | |
| | high | 1,580 | 93.3% | −0.4 ± 0.7 | |
| Pressure twin | low | 1,500 | 94.7% | +1.1 ± 0.6 | +0.00001 ± 0.00008 |
| | middle | 1,502 | 93.7% | 0.0 ± 0.7 | |
| | high | 1,560 | 92.8% | −0.9 ± 0.7 | |
| QB response | bad | 1,167 | 94.1% | +0.3 ± 0.7 | +0.00004 ± 0.00003 |
| | middle | 1,671 | 94.4% | +0.7 ± 0.7 | |
| | good | 1,277 | 94.1% | +0.5 ± 0.7 | |
| Blitz × response | high blitz, bad | 413 | 94.9% | +1.1 ± 1.0 | +0.00002 ± 0.00006 |
| | high blitz, middle | 566 | 93.3% | −0.4 ± 1.2 | |
| | high blitz, good | 449 | 93.1% | −0.5 ± 1.3 | |
| | all other | 2,687 | 94.5% | +0.8 ± 0.5 | |

By market:

| Market (90%+ floors) | Legs | High blitz | Middle | Low blitz | ΔBrier, `bz16` | High pressure | Low pressure | ΔBrier, `pr` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| QB passing yards | 1,123 | 95.2% | 96.0% | 94.8% | +0.00017 ± 0.00013 | 95.3% | 95.7% | +0.00027 ± 0.00018 |
| WR receptions | 1,114 | 94.5% | 97.3% | 96.6% | −0.00023 ± 0.00013 | 95.4% | 98.4% | −0.00021 ± 0.00025 |
| RB rushing yards | 2,047 | 91.1% | 92.2% | 91.6% | −0.00004 ± 0.00007 | 90.2% | 92.6% | +0.00025 ± 0.00031 |
| TE receptions | 226 | 95.7% | 93.1% | 91.7% | +0.00043 ± 0.00062 | 91.1% | 92.9% | +0.00001 ± 0.00032 |

The protected star floor that matters most here, quarterback passing yards, shows nothing: 0.4 points between high and low blitz, and the bucket haircut makes Brier worse.

The pressure twin leans the same way in all four markets (high-pressure floors hit less, by 0.4 to 3.0 points). On the pooled panel, high-pressure legs sat below low-pressure legs in 5 of 6 seasons. The size is 1.9 points and the Brier test is flat.

### 5.3 Mid-band floors against the band baseline [M]

| Market (`p0` < 0.90) | Legs | Feature | High | Middle | Low | ΔBrier (± SE) |
|---|---:|---|---:|---:|---:|---:|
| QB passing yards (`p0` 73.0%) | 12,928 | Blitz, 16 games | 72.2% | 72.7% | 71.7% | +0.00038 ± 0.00013 |
| | | Pressure | 70.3% | 72.4% | 73.9% | −0.00007 ± 0.00024 |
| | | QB response (bad / mid / good) | 72.4% | 71.8% | 74.6% | +0.00038 ± 0.00051 |
| | | High blitz × response (bad / mid / good) | 72.9% | 73.4% | 72.1% | +0.00058 ± 0.00021 |
| RB receptions (`p0` 65.7%) | 5,219 | Blitz, 16 games | 60.0% | 64.4% | 61.7% | +0.00052 ± 0.00063 |
| | | Pressure | 60.9% | 63.7% | 61.4% | +0.00016 ± 0.00032 |
| WR receptions (`p0` 69.2%) | 20,457 | Blitz, 16 games | 69.8% | 71.0% | 69.7% | +0.00002 ± 0.00003 |
| | | Pressure | 70.2% | 69.1% | 71.1% | −0.00004 ± 0.00011 |

- **Passing yards.** High-pressure defences cost mid-band passing floors 3.6 points against low-pressure defences (70.3% against 73.9%), negative in 5 of 6 seasons for the high bucket. This repeats the weak pressure lead in CLA-066. It does not improve Brier, and the band baseline knows nothing about the closing line, so some of it is defence quality the market already prices.
- **Checkdowns.** If blitzes pushed throws to running backs, RB reception floors would hit more often against blitz-heavy defences. They hit less (60.0%), and the pattern is not monotone. A blitz also keeps the back in to block, which may cancel the checkdown effect. Either way there is no floor here.
- **Quarterback response.** "Good responders" hit passing floors 2.2 points more often than "bad" ones overall, but inside the high-blitz games, where the feature is supposed to work, the order reverses (72.9% bad, 72.1% good). The interaction is noise.

### 5.4 Model-rated legs, CLA-081 baseline [M]

The baseline here already contains usage, opponent yards allowed, closing spread and total. This is the stronger test.

**90%+ YES floors**

| Market | Feature | High | Middle | Low | ΔBrier (± SE) |
|---|---|---:|---:|---:|---:|
| Receptions (3,215 legs, mean p 93.2%) | Blitz, 16 games | 92.1% (1,061) | 94.2% (1,032) | 93.6% (1,122) | +0.00004 ± 0.00010 |
| | Pressure | 91.9% (1,050) | 92.5% (1,060) | 95.4% (1,105) | −0.00013 ± 0.00015 |
| Receiving yards (2,658, mean p 93.7%) | Blitz, 16 games | 92.0% (873) | 94.0% (846) | 94.8% (939) | +0.00012 ± 0.00028 |
| | Pressure | 93.3% (835) | 93.1% (881) | 94.4% (942) | +0.00009 ± 0.00010 |
| Rushing yards (832, mean p 93.2%) | Blitz, 16 games | 88.9% (270) | 94.0% (265) | 94.3% (297) | −0.00039 ± 0.00048 |
| | Pressure | 92.5% (265) | 92.3% (271) | 92.6% (296) | +0.00015 ± 0.00024 |

Two cells stand out and neither passes:

- *Receptions, pressure twin.* Low pressure +2.2 ± 0.7 over the model, high pressure −1.3 ± 1.0. The low bucket was above the model in all five seasons (+1.5, +1.1, +3.5, +3.5, +0.7); the high bucket below it in four. The difference is 3.5 points at 2.9 standard errors, short of the 3.5 needed at this test count, and the Brier gain is not significant. CLA-118 tested coverage, sack-rate and pressure-index twins on receiving rungs and found no walk-forward Brier gain in 144 tests (best t 1.75) [C], so this is one positive against a larger negative record.
- *Rushing yards, blitz twin.* High-blitz rushing floors hit 88.9% on 270 legs, below the model in four of five seasons. The same direction shows at the 40+ rung (the one Brier test that passed) and across 23,019 mid-band rushing legs (−1.9 ± 0.9 high, +1.6 ± 0.8 low). The band-baseline panel does not confirm it (91.1% against 91.6%). A defence whose safeties hit quarterbacks probably also plays them near the line, which would be a run-defence effect, not a blitz-response effect.

**90%+ NO ceilings** (model YES probability ≤ 0.10; the table shows the NO hit rate)

| Market | Legs | High blitz | Middle | Low blitz | High pressure | Low pressure | Worst ΔBrier |
|---|---:|---:|---:|---:|---:|---:|---:|
| Receptions | 21,398 | 96.3% | 96.5% | 96.6% | 96.0% | 96.7% | +0.00003 ± 0.00001 |
| Receiving yards | 19,929 | 96.2% | 96.3% | 96.3% | 96.0% | 96.3% | +0.00002 ± 0.00002 |
| Rushing yards | 12,052 | 96.3% | 95.9% | 96.0% | 96.3% | 95.8% | +0.00003 ± 0.00002 |

NO ceilings do not move. The largest gap is 0.7 points.

**Right-tail rungs** (YES hit rate against model probability)

| Rung | High blitz | Middle | Low blitz | Model p | ΔBrier, `bz16` |
|---|---:|---:|---:|---:|---:|
| 100+ receiving yards (9,689 legs) | 8.0% | 8.5% | 8.2% | 8.0–8.3% | +0.00008 ± 0.00004 |
| 8+ receptions | 7.1% | 8.0% | 8.3% | 7.9–8.2% | +0.00002 ± 0.00003 |
| 100+ rushing yards (5,129 legs) | 9.1% | 9.3% | 9.5% | 9.1–9.4% | +0.00005 ± 0.00004 |

Receivers whose quarterback had a poor prior response and faced a high-blitz defence reached 100+ yards 10.3% of the time against a model 8.7% (759 legs, +1.6 ± 1.2). Not significant.

### 5.5 NO ceilings and breakouts at multiples of the prior median [M]

Test seasons 2023–2026. "Under 2×" is the NO-ceiling hit rate at twice the player's prior-8 median; its complement is the breakout rate.

| Market | Legs | Under 2×: high blitz | Middle | Low blitz | Expected | ΔBrier, `bz16` |
|---|---:|---:|---:|---:|---:|---:|
| QB passing yards | 2,019 | 99.0% | 99.2% | 99.1% | 99.2% | +0.00001 ± 0.00001 |
| RB receptions | 1,968 | 86.8% | 84.9% | 86.9% | 87.5% | +0.00053 ± 0.00024 |
| WR receptions | 5,285 | 88.6% | 89.3% | 89.4% | 89.1% | +0.00005 ± 0.00003 |
| WR receiving yards | 6,514 | 82.4% | 82.9% | 83.2% | 83.4% | +0.00010 ± 0.00009 |
| TE receptions | 2,393 | 87.5% | 87.6% | 89.8% | 88.4% | +0.00023 ± 0.00008 |
| RB rushing yards | 3,087 | 90.5% | 88.4% | 88.3% | 88.8% | +0.00003 ± 0.00007 |

- Quarterbacks stay under twice their median 99.0–99.2% of the time whatever the opponent's blitz twin. Under 300 passing yards: 84.9%, 81.8%, 84.6%.
- The poor-response quarterback against a high-blitz defence broke 2× his median 2.5% of the time against 0.8% otherwise (159 legs, −1.7 ± 1.2). That is four events; not usable.
- 160 tests on this panel: none better, 24 worse.

### 5.6 Tail-total and alternate-spread boosters [M]

Game legs from 2021–2026 (buckets) with the Brier test on 2023–2026. `gbz` and `gpr` are the mean rank of the two defences.

| Family (`p0` ≥ 0.90) | Legs | Feature | High | Middle | Low | `p0` | ΔBrier (± SE) |
|---|---:|---|---:|---:|---:|---:|---:|
| Total ceilings | 4,065 | Blitz | 95.0% | 95.3% | 93.8% | 95.1% | +0.00001 ± 0.00004 |
| | | Pressure | 94.1% | 96.2% | 93.8% | | −0.00003 ± 0.00010 |
| Total floors | 2,710 | Blitz | 94.4% | 95.5% | 94.9% | 93.5% | +0.00004 ± 0.00004 |
| | | Pressure | 95.2% | 95.4% | 94.3% | | +0.00006 ± 0.00014 |
| Underdog floors | 4,885 | Blitz | 97.3% | 97.5% | 96.9% | 96.6% | +0.00008 ± 0.00004 |
| | | Pressure | 98.5% | 96.3% | 96.8% | | −0.00007 ± 0.00005 |
| Favourite ceilings | 4,065 | Blitz | 96.8% | 95.6% | 98.4% | 96.1% | −0.00011 ± 0.00008 |
| | | Pressure | 96.7% | 97.5% | 96.6% | | +0.00007 ± 0.00007 |

Totals, where a blitz effect was most plausible, show nothing in either direction.

Two alternate-spread cells are high:

- Underdog floors with two high-pressure defences: 98.5% on 1,640 legs, +2.0 ± 0.4 over `p0`, positive in five of six seasons.
- Favourite ceilings with two low-blitz defences: 98.4% on 1,335 legs, +2.3 ± 0.5, positive in all six seasons.

Controlling for the closing total does not remove either:

| Closing total | Underdog floors, high pressure (gap) | Low pressure | Favourite ceilings, low blitz (gap) | High blitz |
|---|---:|---:|---:|---:|
| Under 42 | +1.8 ± 0.8 (502) | +1.2 ± 0.9 | +1.9 ± 1.0 (501) | +0.1 ± 1.4 |
| 42 to 46 | +0.8 ± 0.9 (743) | −0.7 ± 1.2 | +2.0 ± 0.8 (624) | +0.8 ± 1.1 |
| Over 46 | +2.2 ± 0.7 (725) | −0.3 ± 1.1 | +2.7 ± 0.7 (486) | −0.2 ± 1.2 |

Why I still do not promote them: neither is monotone (the middle bucket is the lowest in several rows), no mechanism was specified in advance, the companion feature points the other way on the same legs (blitz on underdog floors: ΔBrier +0.00008 ± 0.00004), and neither Brier test reaches 2 standard errors (t = −1.5 and −1.3). They go to the shadow log as observations.

### 5.7 Extreme buckets and a yardstick [M]

| 90%+ floors, pooled | Legs | Hit | Gap to `p0` | ΔBrier (± SE) |
|---|---:|---:|---:|---:|
| Blitz twin top tenth | 571 | 94.6% | +0.9 ± 1.1 | +0.00004 ± 0.00005 |
| Blitz twin bottom tenth | 561 | 92.9% | −0.8 ± 1.4 | |
| Pressure twin top tenth | 564 | 91.0% | −2.7 ± 1.5 | 0.00000 ± 0.00013 |
| Pressure twin bottom tenth | 547 | 94.7% | +1.0 ± 1.0 | |
| Blitz and pressure both top third | 712 | 92.0% | −1.7 ± 1.0 | −0.00004 ± 0.00006 |
| High blitz, QB sacked more against blitz-heavy teams | 511 | 92.2% | −1.7 ± 1.3 | −0.00003 ± 0.00006 |
| **Yardstick: QB was not the previous game's passer** | 458 | 87.8% | −5.7 ± 1.9 | −0.00029 ± 0.00022 |
| Yardstick: same QB | 4,104 | 94.4% | +0.7 ± 0.4 | |

On mid-band passing floors the quarterback-change flag is worth 17.5 points (56.3% against 73.8%) and ΔBrier −0.00283 ± 0.00081. That flag uses who actually started, which is known at kickoff but not from prior games, so it is a yardstick and not a feature proposal (CLA-105 covers it). It shows what a real effect looks like on this panel: 6 to 17 points, not 0.3.

### 5.8 Real December legs: post-mortem audit [M]

Unique settled NFL legs in `research/loss_autopsy/legs_all.jsonl`:

| Family | YES legs (hit / n) | NO legs (hit / n) |
|---|---:|---:|
| QB passing (yards, completions, TDs, interceptions) | 13 / 18 | 8 / 9 |
| Receiving (receptions, yards) | 41 / 51 | 80 / 86 |
| Rushing yards | 7 / 9 | 12 / 16 |
| Other (touchdowns and similar) | 2 / 2 | 28 / 32 |

126 of the 223 legs matched a feature row (the rest use a team code my parser did not map, or a game missing from the weekly file).

- All five quarterback YES misses come from two games. Three are one quarterback in the December 21 New England at Kansas City game (150+ and 200+ protected passing yards and a protected touchdown leg; he finished with 109 yards). New England ranked 0.81 on the blitz twin and 0.58 on pressure going in.
- Matched receiving YES legs: 7 of 15 in the high-blitz bucket (one game), 9 of 9 middle (two games), 2 of 4 low (two games).

A pre-bet audit carrying this field would have tagged that game "high blitz". It would not have been right to veto on it: across 394 historical quarterback floors rated 90%+ in that bucket, 95.2% hit. The audit value of the field is descriptive, and this sample (one or two games per bucket) cannot test anything.

### 5.9 What this means for each product line

| Use | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES) | QB passing floors flat across blitz buckets. Pressure twin leans 2–3.5 points on reception floors, not significant after correction | No change. Log the pressure rank beside each NFL YES prop |
| Right-tail breakouts | Flat at 100+ receiving, 100+ rushing, 300+ passing, and at 2× median | No tilt |
| NO ceilings | 95.8–96.7% in every bucket | No veto, no exposure change |
| Tail-total boosters | Totals flat | No change to the booster builder |
| Alternate spreads | Two non-monotone cells about 2 points high | Shadow observation only |
| Dabble 16-leg slips | An NFL leg's blitz bucket carries no information; slips stay at exactly 16 legs | No change |
| Combo multiplier efficiency | Untestable: no NFL prop asks on disk | Log the ask with every shadow row from now on |
| Pre-bet and post-mortem audit | The field is cheap and explains nothing yet | Carry as a descriptive column, never as a pass/fail check |

For scale, if the reception-floor pressure lead were fully real, swapping two such legs in a 16-leg slip from top-third to bottom-third pressure opponents would raise the slip's all-hit probability by a factor of about (0.954 / 0.919)² = 1.08. At half the measured effect it is 1.04. That is the most this topic could plausibly be worth, and it belongs to pressure, not blitz.

### 5.10 Earlier tests of the real FTN blitz feature [C]

| Study | Feature | Sample | Result |
|---|---|---|---|
| CoS-061 Track B (`research/matchup_features/cos061_tactical/results.json`) | `opp_blitz_rate` (FTN `n_blitzers` ≥ 1), target share against blitz, with other tactical fields | 28,409 NFL rows, 388 games, 2024 and 2025 folds | Linear model ΔBrier +0.001255 [0.000441, 0.002044] against the recalibrated close (worse); boosted model +0.000227 [−0.000208, 0.000669]; 0 of 2 folds pass. The 85–95% band had zero rows |
| FBQ-374 (`research/freebuff_runs/fbq374_early_open_clv_tactical_hazards.md`) | Blitz × depth-of-target score against the early opening line | 1,584 legs more than six hours before kickoff | ΔBrier +0.00363 [0.00131, 0.00609] (worse) |
| FBQ-521 (`…/fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.md`) | QB rushing yards against high-blitz and man-coverage defences | 3,020 rows, 558 games, 2023–2025 | No edge; 138 formal tests, none at a 5% false-discovery rate; only 10 rows priced 65–80c |
| FBQ-827 (`research/freebuff_runs/MASTER_FINDINGS.md`) | Right-tail WR/TE/QB breakouts from man and blitz matchups | 44,763 rows | No edge; 24 tests, none significant |
| `research/nfl_factors/RESULTS.md` lines 229–230, 404–405 | P-BLITZ on receptions and receiving yards | 3,007 and 3,196 rows | Coefficients +0.0161 and +0.0262 as printed; marked underpowered, no qualifying bets |

Every earlier test was on mid-band legs against a market close, and all were null. None reached 90%+ legs. This report covers 90%+ legs with a twin and is also null.

---

## 6. Limits of this evidence

1. **Twin, not charting.** Section 3.3. The twin sees defensive-back pressure events, about 0.4 per team-game. Linebacker blitzes, simulated pressures and blitzes that do not reach the quarterback are invisible to it.
2. **Quarterback response is the weakest piece.** It needs play-level splits (blitzed against not blitzed). The twin compares whole games against blitz-heavy and other defences, shrunk by n/(n + 4). A null here says little about the real split.
3. **No prices.** No historical Kalshi NFL prop asks exist on disk, so nothing here says whether the market already prices pressure. The floor baselines are a band rate and a box-score model.
4. **Hit rates are upper bounds.** The weekly file omits dressed players with no stat row (CLA-118), which lifts floor hit rates slightly in every bucket.
5. **Dropbacks exclude scrambles**, which overstates hit rates per dropback against mobile quarterbacks by a small amount.
6. **Expected starter** is the previous game's passer, right 86.3% of the time. A live build should use the announced starter.
7. **Overlapping samples.** The band panel and the model panel share games, so agreement between them is not independent confirmation.
8. **2026 through week 16** only; no postseason for the current season.

---

## 7. Implementable output

### 7.1 Thresholds [P unless marked]

| Name | Value | Source |
|---|---|---|
| Defence windows | 8 and 16 games, minimum 4, previous season allowed | [M] as tested |
| Shrinkage | 150 pseudo-dropbacks at the league rate | [M] as tested |
| Buckets | within-week rank < 1/3 low, ≥ 2/3 high; top tenth ≥ 0.9 | [M] as tested |
| Game buckets | mean of two ranks: < 0.408 low, ≥ 0.592 high | [M] as tested |
| QB response window | 24 games with 15+ attempts, 2 high-blitz and 3 other games minimum | [M] as tested |
| QB response cuts (twin) | bad ≤ −0.342, good ≥ +0.127 yards per dropback | [M] terciles of seasons up to 2022 |
| Sack response cuts (twin) | bad ≥ +0.0043, good ≤ −0.0056 sacks per dropback | [M] terciles of seasons up to 2022 |
| FTN validity | 0 ≤ blitzers ≤ rushers ≤ 11; game dropped above 2% invalid | [P], from CLA-066 |
| FTN response shrink | blitzed dropbacks / (blitzed dropbacks + 60) | [P] |

### 7.2 Pseudocode for the tested twin

```
for each defence d and game g (kickoff t_g):
    H8  = last 8 games of d with t < t_g (same or previous season); skip if fewer than 4
    H16 = last 16 such games
    bz    = (Σ_H8  DB_qb_hits + 150·λ_DB)  / (Σ_H8  (opp_att + opp_sacks) + 150)
    bz16  = (Σ_H16 DB_qb_hits + 150·λ_DB)  / (Σ_H16 (opp_att + opp_sacks) + 150)
    pr    = (Σ_H8  all_qb_hits + 150·λ_hit) / (Σ_H8  (opp_att + opp_sacks) + 150)
for each week: rank bz, bz16, pr across the defences playing that week -> bzr, bz16r, prr in [0, 1]
for each offence in game g:
    qb   = announced starter (backtest: previous team game's primary passer)
    past = qb's last 24 games before t_g with 15+ attempts, inside two seasons, each tagged with the
           opponent's bz16r as it stood before that game
    hi, other = past split at bz16r ≥ 2/3
    if |hi| ≥ 2 and |other| ≥ 3:
        r_ypd = |hi|/(|hi|+4) × (yards/dropback in hi − yards/dropback in other)
        r_sk  = |hi|/(|hi|+4) × (sacks/dropback in hi − sacks/dropback in other)
emit one shadow row per (game, offence team); attach to every NFL leg of that team
```

The executed `jq` versions are in `reports/CLA-131_scripts/README.md`. The FTN version is `reports/CLA-131_scripts/cla131_blitz_qb_response_proto.py` (not executed; pandas; takes paths as arguments; writes one CSV; opens no database).

### 7.3 Shadow-output schema

One row per leg per snapshot, appended to a JSONL or parquet file under `research/` (not a production table, not SQLite).

| Field | Type | Notes |
|---|---|---|
| `snapshot_ts` | timestamp, UTC | When the row was computed; must precede kickoff |
| `game_id`, `season`, `week` | string, int, int | nflverse id |
| `leg_ticker`, `side`, `market`, `rung` | string, string, string, float | Kalshi leg, or Dabble leg id |
| `is_prot` | bool | Must be true for every YES player prop |
| `player_id`, `team`, `opp` | string | GSIS id; join on id, not on name |
| `ask`, `mid`, `quote_width` | float | From the same snapshot; null if no quote. Width under 5c for any price analysis |
| `p_model`, `p_cal` | float | Production probability at the snapshot, unchanged by this feature |
| `def_dbhit_rate_8`, `def_dbhit_rate_16`, `def_qbhit_rate_8` | float | Twins; null below 4 prior games |
| `def_blitz_rank`, `def_pressure_rank` | float, 0–1 | Within-week ranks |
| `blitz_bucket`, `pressure_bucket` | `lo` / `mid` / `hi` / null | Fixed cuts |
| `ftn_def_blitz_rate_16`, `ftn_def_rush5_rate_16` | float | Null until the FTN job runs |
| `ftn_blitz_invalid_share` | float | Share of invalid rusher counts in the window |
| `qb_expected_id`, `qb_source` | string | `announced` or `previous_game` |
| `qb_ypd_resp`, `qb_sack_resp`, `qb_chk_shift` | float | Twin for the first two; FTN only for the third |
| `qb_resp_games_hi`, `qb_resp_games_other` | int | Sample behind the response |
| `flag_hi_blitz_bad_resp`, `flag_hi_pressure` | 0 / 1 | Descriptive only |
| `game_blitz_mean_rank`, `game_pressure_mean_rank` | float | For total and spread legs |
| `shadow_only` | 1 | Constant. No gate, sizer or builder may read these columns |
| `stake_delta_usd` | 0.00 | Constant. This feature moves no dollars |
| `result`, `actual`, `settled_ts` | filled after grading | For the forward test |
| `feature_version` | `cla131_v0` | |

### 7.4 Promotion criteria

The feature stays shadow-only until **all** of these hold. They apply to the FTN version; the twin alone cannot be promoted.

1. **Data.** FTN joins to at least 98% of dropbacks each season; invalid rusher counts at most 2% of dropbacks; the features for a game are unchanged when that game's plays are deleted (leak canary).
2. **Historical walk-forward, 90%+ legs.** Week-clustered 95% interval of ΔBrier entirely below zero; negative in at least 3 of 4 test seasons; high-against-low bucket gap of at least 3 points with at least 500 legs per bucket and the same sign in every test season.
3. **Controls.** Criterion 2 holds with closing spread, closing total and a quarterback-change flag in the baseline, and on legs whose quarterback was announced.
4. **Forward shadow.** At least 300 flagged real legs over at least 8 NFL slates with the ask logged. Flagged-minus-unflagged hit rate within the same 5c ask band at most −3 points, date-clustered 90% interval excluding zero.
5. **Use, if ever promoted.** Veto or tie-break only. It never raises a probability. A vetoed leg is replaced by a different player, never by a tighter rung on the same player. Protected Picks stay enabled on every Kalshi parlay, *PROT stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and no stake rises: a pilot swaps legs at equal dollar stake.

At roughly 100 high-bucket NFL prop legs a month, criterion 4 cannot complete before next season. The decision for the rest of this season is therefore the rejection in section 0.

### 7.5 The one job worth queuing, and when to stop

`nfl_blitz_tail_ftn_v1` on Freebuff (Python and FTN available there):

- Inputs: FTN charting 2022–2026, play-by-play 2022–2026, the CLA-105 floor and ceiling panels, the CLA-081 rung panel.
- Run `cla131_blitz_qb_response_proto.py`, then the same five panel joins and the same Brier test as section 4.
- Report the twin-to-FTN correlation by season, so this report's twin can be graded.
- **Close the topic** if 90%+ floors show a high-against-low gap under 2 points with at least 500 legs per bucket, or if fewer than 3 of 4 seasons agree in sign. Given section 5.10, that is the expected outcome, so the job is low priority.

Do not spend a scraper or a paid feed on this topic.

---

## 8. Reproduction

Everything is in `research/claude_architect/reports/CLA-131_scripts/`:

| File | Content |
|---|---|
| `README.md` | The `jq` programs, in order |
| `def_pg.jsonl` | 31,175 defensive player-game rows (sacks, QB hits, tackles for loss, passes defended, interceptions, position group) |
| `dtg.jsonl` | 3,841 defence team-games with dropbacks faced |
| `bzf.jsonl` | 3,841 as-of feature rows keyed by game and offence team |
| `fl_cells.jsonl`, `fl_cells_x.jsonl` | Floor panel sums by cell and week (bucket features; extreme flags) |
| `ce_cells.jsonl` | Ceiling and breakout sums by cell and week |
| `gm_cells.jsonl` | Game tail-leg sums by cell and week |
| `md_cells.jsonl` | Model-rung sums by cell and week |
| `wf_fl.jsonl`, `wf_flx.jsonl`, `wf_ce.jsonl`, `wf_gm.jsonl`, `wf_md.jsonl` | One row per walk-forward test: ΔBrier, standard error, t |
| `cla131_blitz_qb_response_proto.py` | FTN prototype, not executed |

Session facts [V]: started 10:28 PM PT, analysis finished about 10:50 PM PT. Reference panels from CLA-066, CLA-081, CLA-105 and CLA-118 were read, not modified.

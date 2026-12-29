# CLA-130 — Walk-forward validation: time-to-throw vs opponent pressure (catalog item NFL-04)

**Author:** Claude Architect, Worker 4 · **Date:** 2026-12-26 · **Status:** research and specification only. Nothing here changes a live rule, stake or ticket.

Evidence tags: **[M]** measured in this run, **[V]** read directly from a file on disk, **[C]** cited from an earlier report, **[P]** proposal.

---

## 1. Verdict

**Reject the time-to-throw × opponent-pressure interaction as a leg-probability input.** Across quarterback legs, receiver legs and tail-total or alt-spread boosters, 212 walk-forward add-on tests produced zero Brier improvements at t ≤ −2 and 15 significant deteriorations [M].

**One component survives, in a leg family the catalog did not name:** the opposing quarterback's own hold and sack profile improves defender "under 0.5 sacks" legs, which are 28% of the NFL legs in our Dabble 16-leg slips. It improves walk-forward Brier in all five test seasons (t = −3.9 on all legs, −2.8 on 90%+ legs) [M]. The pressure side of the interaction adds nothing there either. This goes to **shadow with a defined promotion gate**, not live, because the baseline here is a box-score model and not the production Dabble probability.

| Leg family | Test legs | Result | Verdict |
|---|---:|---|---|
| QB YES floors (pass yards, completions, 1+ TD; *PROT family) | 20,259 over 2,251 QB starts | 0 of 72 add-on tests improve; 90–95% bucket stays 0.9 points over-predicted with or without the feature | **Reject** |
| QB NO ceilings (275–350 yards, 25–30 completions, 3+ TD) | 18,008 | 0 of 64 add-on tests improve. A slow-hold flag shows +2.9 points in the 90%+ zone (z = 3.5) but its walk-forward recalibration is t = −1.27 and 2026 is null | **Shadow only** |
| WR/TE floors and breakouts | 61,000 | 0 of 60 improve; "slow QB vs heavy pressure" floors run −4.1 points (z = −1.9) | **Reject** (audit tag only) |
| Tail totals and alt spreads (boosters) | 13,980 over 932 games | 0 of 16 improve; 5 significantly worse | **Reject** |
| Defender under 0.5 sacks (Dabble 16-leg) | 27,939 | Opposing-QB sack rate: ΔBrier −0.00033, t = −3.9, 5 of 5 seasons. Flagged 90%+ legs hit 94.7% vs 96.4% unflagged | **Shadow, with promotion gate** |

Sign convention used throughout: ΔBrier = Brier(with feature) − Brier(baseline). Negative is better. t = ΔBrier ÷ week-clustered standard error.

What this means for tickets today: no change to any leg probability, gate or stake. The rules file lists NFL props as excluded (`nfl_props.exclude_all = true`, `research/leg_provenance/rules.json:84-85` [V]), yet the ledger shows 27 unique NFL passing legs placed on Dec 14–25 (§7), so that line is not what stops a leg in practice. Nothing here is a reason to place more of them. Dabble slips stay exactly 16 legs. The only action is to start logging four tags (§8) at $0 of added risk.

---

## 2. Scope and what was on disk

The topic applies to football only. NBA, NHL, NCAAB and MLB have no analogue and were not tested. NCAAF could not be tested: the PFF folder holds no college file [C: CLA-092 line 64] and the ESPN college box scores carry no hold-time or pressure charting [C: CLA-092 line 590].

| Source | Readable here? | Use |
|---|---|---|
| PFF `passing_summary.csv` (`avg_time_to_throw`), `pass_rush_summary.csv`, `offense_blocking.csv` | Yes, but one snapshot only (2026-12-26, captured 09:25 PT) [V] | Validation of the free twins and a leak canary. Never a walk-forward input: a season-to-date snapshot joined to that season's games leaks results [C: CLA-118] |
| NGS weekly passing (`avg_time_to_throw`), play-level participation (`time_to_throw`, `was_pressure`) | No. Gzip and parquet files cannot be opened in this runner, and the NGS file sits outside the repo [C: CLA-066] | Named as the follow-up job (§9) |
| nflverse weekly player files 2020–2026 (2026 through week 15) | Yes | Everything below |
| Closing spread and total, listed starting QB | Yes (`CLA-086_scripts/nfl_feat.jsonl`) | Baseline context |
| Historical Kalshi quotes for NFL passing props | None on disk [C: FBQ-777 found no local QB passing prop history] | Baselines are box models, not asks |

Python and DuckDB were refused in this runner, so every number comes from single-line `jq` programs over JSONL extracts. The programs, field guide and extracts are in `research/claude_architect/reports/CLA-130_scripts/` (`README.md`).

Because true weekly time-to-throw is unreadable, the test uses a **free twin**: a hold-time index built only from strictly earlier games. §3 shows it tracks PFF time to throw at r = 0.76.

---

## 3. Feature definitions

All features use only games before the one being predicted (`season*100 + week` strictly less), from the current and previous season, last 8 games. League rates for shrinkage and all z-score constants come from 2020–2021, before the first test season [M].

```
Quarterback (listed starter; last 8 games with 15+ attempts; needs 6+)
  qsk  = (sacks + 9.12) / (att + sacks + 150)                    z = (qsk  - 0.05895) / 0.01335
  qscr = (QB carries + 14.4) / (att + sacks + carries + 150)     z = (qscr - 0.09325) / 0.03903
  adot = (air yards + 1173) / (att + 150)                        z = (adot - 7.885)   / 0.6032
  hold = (0.5*z(qscr) + 0.3*z(qsk) + 0.2*z(adot) - 0.0000780) / 0.72381      "hold twin"

Opponent defence (last 8 games; needs 4+)
  dpr  = ((QB hits made + 22.5) / (dropbacks faced + 150) - 0.15009) / 0.01943
  dskz = ((sacks made   + 9.12) / (dropbacks faced + 150) - 0.06024) / 0.01111

Own offence (last 8 games; needs 4+)
  olp  = ((QB hits allowed + 22.5) / (dropbacks + 150) - 0.14815) / 0.02416
  osk  = ((sacks allowed   + 9.12) / (dropbacks + 150) - 0.0589)  / 0.01243

Interaction forms
  hxd = hold * dpr                      pure interaction
  txp = hold * dpr + olp                the form specified in CLA-066 section 6.4
  mis = (hold + dpr + olp) / 1.732      additive mismatch
  full = hold, then dpr, then hxd, fitted in sequence
```

Dropbacks are attempts plus sacks. The 150-dropback prior is the 2020–2021 league rate (sack 0.0608, QB hit 0.1501, QB carry share 0.096, air yards per attempt 7.82).

Fixed flags, set before looking at test results:

| Flag | Rule |
|---|---|
| `SLOW_VS_HEAT` | hold ≥ 0.5 and dpr ≥ 0.5 |
| `QB_SLOW_HOLD` | hold ≥ 1.0 |
| `OPP_QB_SACK_RISK` (defender legs) | opposing QB z(qsk) ≥ 1.0 or hold ≥ 1.0 |
| `OPP_QB_QUICK_CLEAN` (defender legs) | opposing QB z(qsk) ≤ −0.5 and hold ≤ −0.5 |

### 3.1 Do the free twins measure the paid quantities? [M]

Same-date check against the PFF snapshot, 2026 season totals. This is descriptive only.

| Paid quantity | Free twin | n | r |
|---|---|---:|---:|
| PFF average time to throw (mean 2.90 s, range 2.54–3.38) | QB carry share | 37 QBs with 150+ dropbacks | 0.73 |
| | QB sack rate | 37 | 0.55 |
| | Air yards per attempt | 37 | 0.20 |
| | **Composite `hold` (0.5 / 0.3 / 0.2 weights)** | 37 | **0.76** |
| | As-of 8-game carry share at the QB's latest start | 33 | 0.67 |
| PFF scramble rate | QB carry share | 37 | 0.88 |
| PFF team pass-rush pressure rate | **QB-hit rate made (`dpr`)** | 32 teams | **0.70** |
| | Sack rate made | 32 | 0.52 |
| PFF line pressures allowed per pass-block snap | QB hits allowed (`olp`) | 32 | 0.26 |

Reading: the hold twin and the defensive pressure twin are usable stand-ins. The offensive-line twin is weak (0.26), because QB hits allowed mix the line with the quarterback's own holding. PFF's own numbers point the same way: time to throw correlates 0.53 with pressure faced and 0.49 with sack rate.

The composite weights were set from the two correlations CLA-066 reported on the 2026 snapshot (0.73 and 0.43). That is a small leak into the 2026 fold only; the per-component results in §5.3 and §6.3 do not depend on the weights.

---

## 4. Walk-forward design

- **Splits:** expanding by season. Test seasons 2022, 2023, 2024, 2025, 2026 (through week 15); each is scored by models fitted only on earlier seasons, starting from 2020. 104 test weeks.
- **Baseline first, feature second.** Each baseline is a chain of two-parameter logistic fits, each using the previous stage as an offset. A feature is then added alone on top of the baseline offset. A feature only gets credit for what the baseline does not already know.
- **Metrics:** hit rate, mean predicted probability, Brier score, ΔBrier with a week-clustered t, the count of test seasons improved, and bucket tables for legs the baseline rates 90% or higher.

| Pass | Legs | Baseline | Test seasons |
|---|---|---|---|
| W1 QB legs | 2,251 QB starts × 19 rungs | (A) QB's prior-8 mean vs the rung; (B) implied team total from the closing spread and total; (C) opponent's prior-8 pass yards allowed per attempt | 2022–2026 |
| W2 WR/TE legs | 6,100 player-games × 10 rungs | CLA-081 walk-forward rung probabilities (already out of sample) | 2023–2026 |
| W3 Tail totals, alt spreads | 932 games × 15 classes | CLA-086 pooled as-of class rates | 2022–2026 |
| W4/W5 Defender under 0.5 sacks | 27,939 defender-games | (A) prior sacks per game; (B) prior QB hits per game; (C) expected game margin; W5 fits these per position group | 2022–2026 |

"YES floor" means the leg wins when the stat is at or above the rung. "NO ceiling" means the leg wins when the stat stays below the rung. Eligibility for W1: the listed starter has 6+ prior qualifying games, and both units have 4+ prior games: 2,998 of 3,842 team-games, 2,251 in the test seasons [M].

The closing line is used as game context. It is known before kickoff but later than a typical ticket; that favours the baseline, not the feature.

---

## 5. Results: quarterback legs

### 5.1 Add-on tests by rung [M]

2,251 test QB starts per rung, 104 weeks. Columns after Brier are t-values of ΔBrier; positive means the feature made the forecast worse.

| Leg | Hit | Baseline p | Brier | hold | dpr | olp | hold×dpr | txp | mis | full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Pass yards YES 150+ | 86.3% | 85.7% | 0.1142 | +0.30 | +0.72 | +1.32 | +0.76 | +1.47 | −0.13 | +1.34 |
| YES 175+ | 77.5% | 77.1% | 0.1648 | +0.23 | −0.08 | +0.13 | +0.72 | −0.24 | +1.52 | +0.34 |
| YES 200+ | 67.1% | 66.7% | 0.2103 | +0.72 | +1.10 | +0.38 | +0.93 | +0.68 | +0.42 | +1.18 |
| YES 225+ | 53.9% | 53.2% | 0.2371 | +0.99 | +0.79 | +0.97 | +0.67 | +1.34 | +0.66 | +1.18 |
| Pass yards NO 275+ | 72.0% | 72.5% | 0.1937 | −0.24 | +1.44 | +1.10 | +1.68 | +1.58 | +0.98 | +1.14 |
| NO 300+ | 81.9% | 80.7% | 0.1442 | −0.96 | +1.03 | +2.12 | +0.58 | +1.91 | +0.47 | +0.69 |
| NO 325+ | 89.3% | 88.2% | 0.0936 | −1.02 | +0.98 | +0.54 | −0.49 | −0.70 | −0.22 | +0.36 |
| NO 350+ | 94.4% | 93.6% | 0.0529 | +1.47 | −0.10 | +0.55 | +0.44 | +0.83 | +0.12 | +1.18 |
| Completions YES 12+ | 94.2% | 93.1% | 0.0537 | +0.45 | +0.33 | +3.59 | +0.48 | +1.80 | +2.24 | +0.66 |
| YES 15+ | 85.7% | 85.2% | 0.1182 | −0.79 | +0.71 | +1.64 | +1.39 | +1.69 | +0.27 | +1.20 |
| YES 18+ | 71.4% | 71.6% | 0.1948 | −0.58 | +0.89 | +0.61 | +0.34 | +0.52 | +0.25 | +0.23 |
| YES 20+ | 58.9% | 60.3% | 0.2312 | −0.13 | +0.23 | +0.59 | +1.78 | +1.68 | −0.59 | +0.41 |
| Completions NO 25+ | 73.5% | 72.3% | 0.1848 | −0.91 | +0.59 | +1.06 | +1.55 | +1.79 | −0.11 | −0.01 |
| NO 28+ | 86.5% | 85.7% | 0.1113 | +0.54 | +1.27 | +1.00 | −0.16 | +0.81 | +0.57 | +1.23 |
| NO 30+ | 92.1% | 91.4% | 0.0703 | +0.72 | +0.62 | 0.00 | −0.35 | −0.13 | −0.57 | +0.69 |
| Pass TD YES 1+ | 79.2% | 79.2% | 0.1600 | −0.81 | +1.01 | +1.85 | +0.94 | +1.72 | −1.70 | +0.02 |
| Pass TD NO 3+ | 81.7% | 82.9% | 0.1431 | +0.27 | −0.25 | −0.34 | +1.02 | +1.39 | +0.48 | +0.27 |
| Sacks taken 3+ (mechanism check) | 39.1% | 39.9% | 0.2314 | +0.84 | −1.23 | +0.59 | +2.15 | +0.80 | −1.12 | +0.06 |
| Sacks taken 4+ (mechanism check) | 20.4% | 20.4% | 0.1577 | −0.44 | −0.70 | −0.20 | +2.13 | +1.29 | −1.02 | +0.53 |

Tally over the 17 leg rungs and eight feature variants (the seven above plus defensive sack rate): **136 tests, 27 with a negative sign, 0 at t ≤ −2, 7 at t ≥ +2, range −1.70 to +3.59** [M]. Under pure noise about half would be negative; here one in five is, so adding these terms mostly adds fitting noise.

The mechanism check is also weak. Opponent pressure moves the right way on sacks taken (slope +0.10 to +0.12 per SD, 4 of 5 seasons better) but only at t = −1.2 (3+ sacks) and −0.7 (4+), and the hold×pressure product makes the sack forecast worse (t = +2.1 on both rungs). If the interaction cannot predict sacks beyond the quarterback's own sack rate, it has little chance of predicting yards.

### 5.2 Legs rated 90% or higher [M]

**YES floors, baseline p ≥ 0.90:** 4,382 legs over 1,803 QB starts. Hit 93.3% vs 94.1% predicted. Brier 0.0616 baseline, 0.0617 with `mis`, 0.0618 with the full chain.

| Baseline bucket | n | Hit | Baseline p | With `mis`: n | Hit | p |
|---|---:|---:|---:|---:|---:|---:|
| 0.80–0.85 | 2,410 | 81.4% | 82.6% | 2,387 | 80.9% | 82.6% |
| 0.85–0.90 | 2,618 | 86.1% | 87.5% | 2,601 | 86.4% | 87.5% |
| 0.90–0.95 | 2,781 | 91.6% | 92.5% | 2,808 | 91.5% | 92.5% |
| 0.95+ | 1,601 | 96.4% | 96.7% | 1,611 | 96.3% | 96.7% |

The feature leaves the 0.9-point over-prediction in the 90–95% bucket untouched.

Hit rate by matchup cell, floors rated 90%+ (cells cut at ±0.43; each entry is n, hit, baseline p):

| Hold twin ↓ / defensive pressure → | Low | Middle | High |
|---|---|---|---|
| Quick (low hold) | 491, 94.7%, 94.5% | 542, 93.5%, 94.7% | 711, 94.0%, 94.5% |
| Middle | 495, 94.1%, 93.9% | 483, 93.8%, 94.0% | 705, 92.8%, 93.9% |
| Slow (high hold) | 278, **90.3%**, 93.5% | 248, 93.6%, 93.4% | 429, **91.8%**, 93.4% |

The slow row is soft, but it is soft against low pressure as much as against high pressure. That is a quarterback-style effect, not an interaction.

| Floor flag | Flagged n | Hit | p | Rest hit | Rest p | Residual gap | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| `SLOW_VS_HEAT` | 386 | 91.5% | 93.4% | 93.5% | 94.1% | −1.4 | −0.7 |
| Quick vs heavy pressure | 603 | 93.5% | 94.5% | 93.3% | 94.0% | −0.3 | −0.2 |
| Slow vs light pressure | 218 | 89.9% | 93.3% | 93.5% | 94.1% | −2.8 | −1.1 |
| `mis` ≥ 1 | 848 | 92.5% | 93.7% | 93.6% | 94.2% | −0.6 | −0.4 |
| `dpr` ≥ 1 | 1,014 | 93.5% | 94.0% | 93.3% | 94.1% | +0.3 | +0.3 |
| `txp` ≥ 1.5 | 567 | 92.2% | 93.9% | 93.5% | 94.1% | −1.0 | −0.6 |

"Residual gap" is (hit − p) for flagged legs minus the same for the rest, in points, with a week-clustered z. No floor flag is distinguishable from zero.

**NO ceilings, baseline p ≥ 0.90:** 6,505 legs over 1,966 QB starts. Hit 93.7% vs 94.0% predicted. Brier 0.0587 baseline, 0.0587 with `mis`, 0.0586 with the full chain.

| Baseline bucket | n | Hit | Baseline p |
|---|---:|---:|---:|
| 0.80–0.85 | 2,529 | 81.9% | 82.6% |
| 0.85–0.90 | 3,343 | 87.5% | 87.6% |
| 0.90–0.95 | 4,201 | 92.2% | 92.5% |
| 0.95+ | 2,304 | 96.3% | 96.5% |

| Hold twin ↓ / defensive pressure → | Low | Middle | High |
|---|---|---|---|
| Quick | 322, 95.0%, 93.4% | 352, 93.2%, 93.4% | 543, 91.9%, 93.6% |
| Middle | 593, 91.9%, 93.8% | 682, 93.1%, 93.8% | 1,054, 92.3%, 93.8% |
| Slow | 776, 92.8%, 94.2% | 832, **95.7%**, 94.3% | 1,351, **95.6%**, 94.3% |

| Ceiling flag | Flagged n | Hit | p | Rest hit | Rest p | Residual gap | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`QB_SLOW_HOLD` (hold ≥ 1)** | 1,859 | **96.1%** | 94.4% | 92.7% | 93.8% | **+2.9** | **+3.5** |
| `SLOW_VS_HEAT` | 1,218 | 95.6% | 94.3% | 93.2% | 93.9% | +1.9 | +1.8 |
| `mis` ≥ 1 | 2,563 | 94.9% | 94.3% | 92.9% | 93.7% | +1.3 | +1.5 |
| Quick vs heavy pressure | 441 | 91.6% | 93.6% | 93.8% | 94.0% | −1.9 | −0.8 |
| `dpr` ≥ 1 | 1,703 | 94.0% | 94.0% | 93.5% | 93.9% | +0.4 | +0.4 |

One of sixteen flag tests clears z = 3. §5.3 examines it.

### 5.3 Candidate A — slow-hold quarterbacks and NO ceilings [M]

| Check | Result |
|---|---|
| By season (residual gap, z) | 2022 +2.2 (1.5); 2023 +3.0 (1.3); 2024 +4.6 (2.8); 2025 +3.9 (2.1); **2026 −0.7 (−0.4)** |
| By rung | 350+ yards +3.0 (3.8); 30+ completions +3.0 (3.2); 28+ completions +3.4 (1.9); 325+ yards +2.1 (1.4); 300+ yards +3.5 (1.2); 3+ TD +0.1 (0.1) |
| Dose | hold ≥ 0.5: +1.7 (2.0); ≥ 1.0: +2.9 (3.5); ≥ 1.5: +3.2 (3.7); ≤ −1.0: −1.8 (−0.7) |
| Which component | Carry share z ≥ 1: **+3.0 (3.5)**; sack rate z ≥ 1: −0.7 (−0.9); air-yard depth z ≥ 1: +0.6 (0.6) |
| Volume confound | Low-volume QBs (≤ 30 prior attempts per game) alone: −0.1 (−0.1). Flag within ≤ 30 attempts: +3.6 (2.8); within > 30: +2.7 (2.2) |
| Baseline p ≥ 0.95 only | 791 flagged: 97.7% vs 96.6% predicted; rest 95.5% vs 96.5%; +2.1 (2.3) |
| Continuous hold add-on inside the zone | ΔBrier +0.000026 (no gain) |
| **Walk-forward recalibration of the flag** (shift refit on earlier out-of-sample seasons; test 2023–2026; 5,225 legs, 82 weeks) | ΔBrier −0.000168, **t = −1.27**. Flagged 1,542: hit 96.2%, baseline 94.4%, recalibrated 96.2%. Rest 3,683: hit 92.6%, baseline 93.8%, recalibrated 92.8%. Seasons: 2023 better, 2024 better, 2025 better, 2026 worse |

Reading: quarterbacks who run a lot clear very high passing rungs less often than a mean-based model expects. It is a property of the quarterback (thinner right tail), carried by carry share, not by sack rate and not by the opposing rush. It is real enough to log, but it is not the catalog's mechanism, it fails the walk-forward Brier bar, and it was absent in the most recent season. **Shadow only.**

### 5.4 Candidate B — `SLOW_VS_HEAT` as a floor veto [M]

Pooled over QB floors and receiver floors (§6) rated 90%+:

| Group | n | Hit | Baseline p | Residual gap | z |
|---|---:|---:|---:|---:|---:|
| Slow QB and heavy pressure | 798 | 90.5% | 93.2% | **−2.7** | −1.8 |
| Slow QB, pressure not heavy | 1,057 | 93.7% | 93.2% | +0.9 | +0.8 |
| Heavy pressure, QB not slow | 2,455 | 93.5% | 93.9% | −0.2 | −0.2 |
| All other legs (vs first row) | 7,464 | 93.8% | 93.8% | | |

By season: receiver floors −4.5, −1.2, −5.1, −7.9 (2023–2026, four of four negative, none significant alone); QB floors −5.4, +2.7, −4.1, +4.3, −2.6 (2022–2026, mixed). Walk-forward recalibration on 7,300 legs: ΔBrier −0.000015, t = −0.12.

Only the combination under-hits, which is what an interaction would look like, and CLA-066 saw the same direction with a sack-rate proxy (pass-yard floors 82.9% vs 88.2%) [C]. But z = −1.8 after picking it from several flags is not evidence, and the walk-forward gain is nil. **Reject as a veto; keep as a post-mortem tag.**

---

## 6. Results: other leg families

### 6.1 WR/TE floors and breakouts [M]

Features attach to 15,434 of 18,732 CLA-118 rows (82%); 6,100 test rows per rung, 2023–2026. t-values of ΔBrier:

| Leg | Hit | Baseline p | Brier | hold | dpr | olp | hold×dpr | txp | mis |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rec yards 15+ | 78.3% | 77.4% | 0.1493 | +1.48 | +0.94 | +0.17 | +0.90 | +0.99 | +0.06 |
| 25+ | 65.2% | 64.1% | 0.1918 | +2.08 | +1.21 | +1.46 | +1.88 | +1.24 | +1.47 |
| 40+ | 47.6% | 46.9% | 0.2094 | +0.69 | +1.62 | +0.67 | +1.61 | +0.89 | +1.02 |
| 75+ | 19.2% | 18.5% | 0.1351 | −0.50 | +1.12 | +0.03 | +0.57 | +0.09 | −0.10 |
| 100+ | 8.8% | 8.6% | 0.0735 | +0.78 | +1.52 | +0.94 | +1.63 | +1.15 | +0.89 |
| Receptions 2+ | 79.4% | 78.7% | 0.1423 | +0.98 | +1.04 | +0.68 | +1.00 | +1.65 | +0.61 |
| 3+ | 63.1% | 61.7% | 0.1938 | −0.16 | −0.48 | −0.65 | −0.07 | −0.15 | −0.40 |
| 4+ | 46.9% | 46.1% | 0.2029 | +0.24 | +0.35 | +0.40 | +0.41 | +0.77 | +0.38 |
| 6+ | 21.8% | 21.2% | 0.1423 | +0.60 | +0.84 | +0.95 | +0.73 | +0.76 | +0.64 |
| 8+ | 8.3% | 8.4% | 0.0676 | +0.17 | +1.57 | +1.36 | +2.45 | +2.17 | +1.66 |

60 tests: 8 negative, 0 at t ≤ −2, 3 at t ≥ +2. This repeats CLA-118's null for pressure twins (144 tests, best t 1.75) [C] with the hold term added.

Floors rated 90%+ (15+ / 25+ yards, 2+ / 3+ receptions): 3,880 legs, hit 93.7% vs 93.5%. Calibration is unchanged by `mis` (0.90–0.95: Brier 0.0686 both ways; 0.95+: 0.0429 both ways). The slow-and-heavy cell hits 89.7% vs 93.0% predicted (458 legs); `SLOW_VS_HEAT` is −4.1 points (z = −1.9), which feeds §5.4.

Right-tail candidates (75+ / 100+ yards, 6+ / 8+ receptions with baseline p ≥ 0.25): 4,751 legs, hit 38.2% vs 37.4%. `SLOW_VS_HEAT` −0.4 (z = −0.2); `mis` ≥ 1: −2.1 (−1.0); `mis` ≤ −1: −0.7 (−0.2). **No breakout signal.**

### 6.2 Tail totals and alt spreads (boosters) [M]

Game features need both listed starters to have history: 18,525 of 28,815 legs since 2020; 932 test games (199, 188, 182, 207, 156 by season).

| Class | Legs | Hit | Baseline p | Brier | Combined pressure | Combined hold | Combined txp | Combined hold×dpr |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NO over-tail (total ≤ line + 17/21/24/28) | 3,728 | 93.2% | 93.5% | 0.0630 | +1.89 | +1.91 | +1.25 | +0.28 |
| Total floor (total > line − 14/17/21) | 2,796 | 92.1% | 91.1% | 0.0721 | +0.51 | +2.87 | −0.25 | +1.21 |
| NO favourite blowout (margin ≤ spread + 17/21/24/28) | 3,728 | 95.0% | 94.5% | 0.0468 | +1.21 | +0.13 | +1.59 | +0.39 |
| NO underdog blowout (by 14/17/21/24) | 3,728 | 96.7% | 95.7% | 0.0317 | +2.80 | +2.98 | +3.79 | +2.51 |

16 tests: 1 negative, 0 improvements, 5 significant deteriorations. Hit rate by tercile of combined `txp` (low, middle, high): NO over-tail 92.1 / 93.8 / 93.6%; total floor 89.3 / 93.8 / 93.1%; NO favourite blowout 95.2 / 94.5 / 95.3%; NO underdog blowout 97.1 / 97.0 / 95.8%. The pattern is not monotone and the largest gap (total floors in low-mismatch games) runs against the mechanism. **Reject for boosters.** This matches CLA-086: filters add little beyond the closing line [C].

### 6.3 Defender under 0.5 sacks — the Dabble 16-leg family [M]

Why this was tested: of 107 NFL legs in Dabble 16-leg slips on file (Oct 29–Dec 17), 30 are defender "under 0.5 sacks" legs, the largest single family, with mean model probability 0.892 [V: `CLA-088_scripts/legs_u.jsonl`]. A sack needs time, so the opposing quarterback's hold and sack profile is the natural driver.

Legs: every DL, LB or DB game with 6+ prior games and 2+ prior tackles per game; the leg hits when the defender has fewer than 0.5 sacks. 27,939 test legs (DB 12,355; LB 8,629; DL 6,955), 104 weeks. Position-specific baseline: hit 87.3% vs 87.4% predicted; by position DB 96.9 / 97.0%, LB 82.8 / 83.6%, DL 75.6 / 75.0%.

| Opposing-offence feature | All legs ΔBrier | t | Seasons better | 90%+ legs ΔBrier | t | Seasons better | Slope per SD |
|---|---:|---:|---:|---:|---:|---:|---:|
| **QB sack rate z(qsk)** | −0.000327 | **−3.89** | 5/5 | −0.000099 | **−2.84** | 5/5 | −0.155 |
| **Hold twin** | −0.000173 | −3.24 | 5/5 | −0.000077 | −2.47 | 5/5 | −0.134 |
| Team sack rate allowed | −0.000270 | −3.08 | 5/5 | −0.000069 | −1.95 | 4/5 | −0.149 |
| Team QB hits allowed | −0.000302 | −3.10 | 4/5 | −0.000010 | −0.34 | 3/5 | −0.157 |
| QB carry share | −0.000075 | −1.87 | 5/5 | −0.000046 | −2.14 | 4/5 | −0.083 |
| Own defence pressure rate | −0.000040 | −0.45 | 3/5 | +0.000024 | +1.11 | 1/5 | +0.080 |
| QB sack rate, then hold | −0.000320 | −3.70 | 5/5 | −0.000097 | −2.33 | 5/5 | |

With a single pooled baseline the picture is the same (QB sack rate t = −4.47, hold −3.35) and the hold×pressure product is worse than nothing (t = +2.83). So the survivor is the **quarterback** half of the topic. Hold adds nothing once the QB's sack rate is in.

Legs rated 90%+ by the baseline: 15,740 (DB 12,126; LB 3,599; DL 15). Hit 95.8% vs 96.1%.

| Opposing QB sack-rate z | n | Hit | Baseline p | With QB terms |
|---|---:|---:|---:|---:|
| ≤ −1 | 1,388 | 97.3% | 96.2% | 97.1% |
| −1 to −0.33 | 3,018 | 97.0% | 96.1% | 96.7% |
| −0.33 to 0.33 | 3,893 | 95.8% | 96.2% | 96.4% |
| 0.33 to 1 | 3,125 | 95.5% | 96.1% | 95.9% |
| 1 to 2 | 2,872 | 95.1% | 96.0% | 95.1% |
| ≥ 2 | 1,444 | 93.8% | 95.9% | 93.7% |

The baseline is flat at 96%; the realised rate falls 3.5 points across the range, and the adjusted probability tracks it. By hold twin the same table reads 96.8, 96.6, 96.5, 94.7, 94.8, 93.6%.

| Flag (90%+ legs) | Flagged n | Hit | p | Rest hit | Rest p | Residual gap | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`OPP_QB_SACK_RISK`** | 5,492 | **94.7%** | 96.0% | 96.4% | 96.1% | **−1.5** | **−3.9** |
| — DBs only | 4,224 | 96.5% | 97.2% | 97.4% | 97.3% | −0.8 | −2.3 |
| — LBs only | 1,265 | **88.8%** | 92.1% | 92.8% | 92.1% | **−4.0** | −3.7 |
| **`OPP_QB_QUICK_CLEAN`** | 1,956 | **97.4%** | 96.2% | 95.6% | 96.1% | **+1.8** | **+4.2** |
| Slow QB and heavy own pressure | 2,178 | 94.1% | 96.0% | 96.1% | 96.1% | −1.9 | −3.1 |

`OPP_QB_SACK_RISK` by season: −2.0 (z −2.7), −1.1 (−1.3), −0.2 (−0.2), −2.1 (−2.0), −2.3 (−2.8). Five of five negative.

Calibration of the adjusted probability (QB sack rate, then hold), all legs: 0.85–0.90: 3,752 legs, hit 87.2% vs 87.6%; 0.90–0.95: 4,608, 92.1% vs 92.4%; 0.95–0.975: 4,110, 96.7% vs 96.7%; 0.975+: 6,906, 97.9% vs 98.1%.

Size of the effect on a slip. If every one of 16 legs hit at the flagged rate the slip survives 42.1% of the time; at the unflagged rate 55.2%. A real slip carries about five sack legs, of which about 35% are flagged, so swapping the flagged ones for unflagged ones lifts slip survival by roughly 3% in relative terms (ratio 1.030). Small, but it costs nothing. As a pure probability threshold the gain is also small: baseline ≥ 0.95 selects 11,370 legs at 97.3%; adjusted ≥ 0.95 selects 11,016 at 97.5%. The value is in avoiding linebacker legs against sack-prone quarterbacks, where the gap is 4 points.

Limits of this result:

1. The baseline is a three-term box model. The production Dabble probability may already use the opposing quarterback's sack rate; that is the first thing to check (§9, gate P1).
2. The weekly file lists only defenders with a stat in the game. A leg on a defender who played and recorded nothing is a hit that is missing here, so hit rates are slightly low for everyone, flagged or not.
3. A half sack is counted as a miss.

---

## 7. Real legs on file

**Placed Kalshi QB legs** [V: `research/loss_autopsy/legs_all.jsonl`]: 27 unique passing tickers from four games (Dec 14, 21, 25), 21 hits and 6 misses. Only the Dec 14 and Dec 21 games are in the weekly file.

| Leg | Result | Hold twin | Opp. pressure z | Tag fired? |
|---|---|---:|---:|---|
| Mahomes *PROT 150+ and 200+ yards, 1+ TD (Dec 21, 109 yards) | 3 misses | −1.17 (quick) | +0.61 | No |
| Lawrence 150+ yards, 15+ completions (Dec 14, 175 yards, 17) | 2 hits | −0.27 | −0.76 | No |
| DeVito NO 200+ yards (Dec 21, 255 yards) | miss | no history (4 games) | | No feature |

The one protected-floor bust we can score was a quick-release quarterback. The feature would not have warned.

**Dabble sack-under legs** [M]: the 30 legs are stored as `ungraded_nobox`. Graded here from the weekly file by name and the team's first game on or after the slip date: **29 of 30 hit (96.7%)** against a mean model probability of 0.892 (a result this good or better has probability 0.15 at 0.892, so the model is not shown to be wrong). The one miss (Elijah Williams, one sack against Green Bay) faced a quarterback with sack-rate z = −0.83; the tag would not have fired. Seven legs faced a quarterback at z ≥ 1 and all seven hit. Thirty legs cannot confirm or deny a 1.5-point effect.

Other Dabble passing-game legs: 6 graded with features, 2 hits. No test possible.

**PFF leak canary** [M]: on 2026 legs only, the snapshot's real time to throw (slow = 2.95 s or more) gives +0.7 points on 90%+ ceilings (z = 0.3) and −0.9 on floors (z = −0.3); the as-of twin gives +0.6 (0.2) and −3.2 (−0.8). Even with the leak in its favour, the paid number shows nothing in its own season, so buying or scraping more time-to-throw history is unlikely to change the QB-leg verdict.

---

## 8. Impact by priority, and what to build

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT) | No add-on helps; 90–95% bucket unchanged | None. *PROT stays mandatory on every YES player prop; this feature gives no reason to prefer or avoid a floor |
| Right-tail breakouts | Null at 75+ / 100+ yards and 6+ / 8+ receptions | None |
| NO ceilings | Slow-hold flag +2.9 points in-zone, walk-forward t = −1.27, 2026 null | Log `QB_SLOW_HOLD_CEIL` in shadow. If a ceiling rung is ever at its exposure cap, the rule stands: switch to a different player, never a tighter rung |
| Independent tail-total and spread boosters | Worse in 15 of 16 tests | None |
| Dabble 16-leg accuracy | Sack-under legs: QB sack rate t = −3.9, 5/5 seasons | Shadow tags now; promote through gate P1 |
| Combo multiplier efficiency | Nothing here moves a Kalshi leg probability, so no multiplier or quote comparison changes | None |
| Pre-bet and post-mortem auditing | Four tags with known base rates | Add the block below to both |

### 8.1 Shadow computation [P]

```
for each NFL game on the slate, for each offence O facing defence D:
    q  = last 8 games (this + previous season, before this week) of O's listed starter with 15+ attempts
    o  = last 8 games of O;  d = last 8 games of offences that faced D
    if len(q) < 6: tags = [NO_QB_HISTORY]; continue
    qsk_z, qscr_z, adot_z, hold_z, def_qbhit_z, ol_qbhit_allowed_z  as in section 3
    tags:
      OPP_QB_SACK_RISK    if qsk_z >= 1.0 or hold_z >= 1.0          -> attaches to D's defender sack-under legs
      OPP_QB_QUICK_CLEAN  if qsk_z <= -0.5 and hold_z <= -0.5       -> attaches to D's defender sack-under legs
      QB_SLOW_HOLD_CEIL   if hold_z >= 1.0                          -> attaches to O's QB NO ceilings
      SLOW_VS_HEAT        if hold_z >= 0.5 and def_qbhit_z >= 0.5   -> attaches to O's QB and receiver YES floors
    p_shadow (sack-under legs only) = sigmoid(logit(p_base) - 0.155 * qsk_z)
```

The slope −0.155 per SD is the mean walk-forward estimate on the position-specific baseline (§6.3). It must be refitted against the production probability before use. A Python port of the feature step is saved as `CLA-130_scripts/cla130_ttt_pressure_shadow.py`; **it has not been executed** (Python is refused in this runner), so its first job is to reproduce `tf.jsonl` for past weeks.

### 8.2 Shadow-output schema [P]

One JSONL row per leg per slate, written before lock. Suggested path: `research/claude_architect/shadow/cla130_ttt_pressure_<slate_date>.jsonl` (not created by this brief).

| Field | Type | Note |
|---|---|---|
| `ts_utc`, `slate_date` | string | Write time must precede kickoff |
| `venue` | `kalshi` or `dabble` | |
| `leg_id` | string | Kalshi ticker or Dabble leg key |
| `game_id`, `offence`, `defence` | string | nflverse codes |
| `market`, `side`, `rung` | string, string, number | e.g. `sacks`, `less`, 0.5 |
| `player`, `position_group` | string | DL / LB / DB for defender legs |
| `starter_qb_id`, `n_q_games` | string, int | Listed starter of the relevant offence |
| `feature_asof_week` | int | Last week included in the windows |
| `qsk_z`, `qscr_z`, `adot_z`, `hold_z` | float | |
| `def_qbhit_z`, `def_sack_z`, `ol_qbhit_allowed_z`, `ol_sack_allowed_z` | float | |
| `hxd`, `txp`, `mis` | float | Logged for completeness; rejected as inputs |
| `tags` | string[] | From §8.1 |
| `p_base`, `p_shadow` | float | `p_shadow` only for sack-under legs |
| `ask`, `quote_width_c` | float | Kalshi only; legs on quotes 5c or wider are excluded from any price comparison [C: CLA-125] |
| `protected` | bool | Must be true for every Kalshi YES player prop |
| `decision_used` | false | Constant while in shadow |
| `result`, `actual` | string, number | Filled by the post-mortem |

Stake impact while in shadow: $0. No stake rule changes on promotion either; a veto changes which player fills a slot, and a vetoed Dabble leg is replaced by a different player so the slip stays at exactly 16 legs.

### 8.3 Audit hooks [P]

- **Pre-bet audit:** print the tags beside each NFL leg. `OPP_QB_SACK_RISK` on a Dabble sack-under leg prints as a warning, not a block, until gate P1 passes.
- **Post-mortem:** for each missed NFL leg record which tags were present, and compare with the base rates measured here: `OPP_QB_SACK_RISK` on 34.9% of 90%+ sack-under legs; `SLOW_VS_HEAT` on 8.8% of 90%+ QB floors and 10.6% of 90%+ receiver floors; `QB_SLOW_HOLD_CEIL` on 28.6% of 90%+ QB ceilings. A tag only matters if it shows up on misses clearly more often than its base rate.

---

## 9. Promotion criteria

| Item | Gate | Pass condition | If it fails |
|---|---|---|---|
| `OPP_QB_SACK_RISK` veto and `OPP_QB_QUICK_CLEAN` preference on Dabble sack-under legs | **P1 replay** (binding) | Replay the production sack-under probability on 3,000+ past defender-games rated 0.85 or higher. Flagged legs under-hit matched unflagged legs by 1.0 point or more, week-clustered z ≤ −2.5, negative in at least 4 of 5 seasons, and adding z(qsk) lowers Brier at t ≤ −2 | Production already prices it; keep the tag for audit only |
| | P2 forward | Tags logged before lock on every real sack-under leg; after 150 graded legs the flagged hit rate is not above the unflagged rate. At about 30 legs per ten days this will not complete before the 2027 season | Hold in shadow |
| | P3 guard | Vetoed leg replaced by a different player; slip stays 16 legs; no tighter rung | — |
| `QB_SLOW_HOLD_CEIL` | P4 | Walk-forward recalibration reaches t ≤ −2 once 2027 is added, with 2027 itself not negative; and on 200+ real Kalshi NO-ceiling quotes under 5c wide the flagged legs hit at least 1 point above ask. Also needs an owner decision on NFL props: the rules file lists them as excluded although some were placed in December | Drop after the 2027 season |
| `SLOW_VS_HEAT` floor veto | P5 | Pooled residual gap z ≤ −2.5 on 1,500+ flagged legs (798 now) and walk-forward t ≤ −2 | Drop after the 2027 season |
| True time to throw | P6 | A Python or Freebuff job reads NGS weekly `avg_time_to_throw` and play-level `time_to_throw` / `was_pressure`, builds as-of versions, and reruns W1–W5 with them in place of the twin | The QB-leg and booster rejections stand unless a rung reaches t ≤ −2.5 in 4 of 5 seasons |

Expectation for P6: the twin already tracks PFF time to throw at 0.76, the pressure twin tracks PFF pressure rate at 0.70, and the paid number is null in its own season (§7). A reversal on QB legs or boosters would be surprising. The sack-under result could sharpen with true pressure-to-sack data.

---

## 10. Limitations

- **Twin, not the stat.** Weekly time to throw could not be read. The twin is half carry share, so "slow hold" here leans toward running quarterbacks; §5.3 shows that is what drives the one QB-leg effect.
- **Box baselines, not prices.** No historical Kalshi NFL passing or sack quotes exist on disk. Earlier work found the ask out-predicts box models on real legs [C: CLA-102], so even the sack-under result needs the P1 replay and, where a price exists, a price check.
- **Selection in the weekly file.** It lists only players with a stat row. QB legs condition on the listed starter (95.9% of team-games had the listed starter as primary passer); starters who left early are included, which is correct for floors. In 69 of 3,842 team-games the listed starter has no passing row at all; those are dropped, not scored as misses.
- **Neighbouring briefs agree.** CLA-127 (quarterback accuracy twins) and CLA-128 (depth-of-miss proxies), run the same night on the same weekly files, also report nulls on QB, receiver and tail legs [C: the summaries of those runs; their reports were not re-audited here]. That makes three NFL passing micro-stats that fail the same walk-forward bar on these leg families.
- **Multiplicity.** About 230 add-on tests and 40 flag contrasts were run. The rejections do not depend on this; the two shadow candidates in §5 do, and are treated accordingly. The sack-under result is replicated across five seasons, two baselines and four related features.
- **2026 is partial** (through week 15) and is the season where the QB ceiling effect vanishes.
- **Closing line as context** is later information than a ticket usually has; it strengthens the baseline, so the feature tests are conservative.
- **NCAAF untested**, other sports not applicable.
- **Prototype Python not run.** The `jq` programs in the README are the tested specification.

---

## 11. Reproduction

Folder: `research/claude_architect/reports/CLA-130_scripts/`.

| File | Content |
|---|---|
| `README.md` | Field guide, feature formulas, build programs, the walk-forward design table and the evaluation functions |
| `tg.jsonl`, `qb.jsonl`, `def.jsonl`, `pff_qb.jsonl` | Extracts from the weekly files and the PFF snapshot |
| `tf.jsonl` | 3,842 team-games with strictly prior quarterback, defence and offence windows |
| `legs_qb.jsonl`, `legs_rc.jsonl`, `legs_tt.jsonl` | Walk-forward leg files for §5, §6.1, §6.2 (baseline, each add-on probability, fitted slopes) |
| `legs_df.jsonl`, `legs_df2.jsonl` | Defender sack-under legs, pooled and position-specific baselines (§6.3) |
| `cla130_ttt_pressure_shadow.py` | Unexecuted Python port of the feature and tag step |

No production file, database or daemon was touched; nothing was committed or pushed.

# CLA-935: Walk-forward validation, pass 4 — velocity and spin decline (MLB-05)

- **Author:** Claude (Chief Quant & Pre-Live Auditor), 2026-12-30, 05:57 to about 06:20 AM PT. Research, specification and prototype only.
- **Scope:** MLB only. Velocity and spin are pitcher metrics; cross-sport analogues were covered in CLA-540 and CLA-590. No soccer, tennis, UFC or other sport appears here.
- **Builds on:** CLA-169 (validation), CLA-259 (prototype), CLA-307 (frozen 0.16 tilt, gates), CLA-354 (leg rules), CLA-448 (post-mortem), CLA-633 (live and sharp). Their results are cited, not re-derived.
- **Labels:** **[M]** computed in this run; **[F]** read from an earlier brief's stored result file; **[H]** design choice or reading; **[U]** not verified.
- **Safety:** no database, `-wal`/`-shm` file, API, order, RFQ, daemon or git-state command was touched. The only files written are this report and `CLA-935_scripts/`. MLB has no game on or after 2026-12-27, so the sealed holdout is untouched.

## Executive summary

1. **Verdict: REJECT for promotion** on 90%+ legs, protected floors, NO ceilings and tail-total boosters. The feed stays in shadow. No ticket, stake or live model changes; dollars at risk from this work: $0.
2. **The leg-level walk-forward this pass was meant to run could not be run.** Every velocity input was archived off the box by the two Dec 30 offload runs (03:23 and 04:51 PT): the per-start velocity parquet, the Kalshi quote parquet, and all CLA-259 leg and start extracts. No row on disk now carries a velocity reading. Section 2 has the restore list.
3. **What ran instead:** Python over the stored monthly, half-season, season and class cells of the five earlier briefs (two scripts), the three never-executed Python ports' test suites, and a new walk-forward harness that passes its self-test on synthetic ladders.
4. **The only quote-based test above the bar is outside the zone we bet.** Read month by month, the frozen 0.16 tilt on all 2026 strikeout quotes reaches a cumulative z of −3.2 in August and −3.6 at season end (24,161 legs). Its monthly slope is stable (0.17 to 0.43, heterogeneity Q 3.6 on 5 df). At 85c+ the same tilt scores z −2.2, and on 90c+ floors z −0.4.
5. **A month-by-month veto rule does not hold up.** Adopting the decliner veto on 85c+ floors only when earlier months supported it lifts hit rate from 89.15% to 89.47% (always-veto 89.77%). The adopt decision was right in 2 of 5 months. At ticket level, deciding on April–June and scoring on July–September costs 2 tickets where a random veto gains 3.
6. **The class sort is real on outcomes and unproven on prices.** Against an as-of baseline, floors on decliners trail floors on gainers by 2.6 points in 2023–2025 (z −3.3) and 6.2 points in 2026 (z −4.6). On real 2026 quotes at 85c+ the same contrast is −4.7 points (z −2.3) on 531 and 553 legs.
7. **Multiple testing.** The family's result files hold at least 761 test statistics, which puts a blanket Bonferroni bar at |z| 3.99. The best quote-based figure (3.46) does not clear it; the outcome class contrast (4.57) does.
8. **Protected floors cannot be validated on quotes.** 2026 had 396 YES floors at 95c+. Confirming the largest observed gap needs about 3,100 legs, and confirming the tilt-implied gap needs about 65,000.
9. **Next step:** restore the inputs before Opening Day 2027, run `cla935_wf.py` on them, and score three pre-registered gates (section 9) on fresh quotes. Earliest realistic resolution for the floor question is the second half of 2028.

Standing rules are untouched: Protected Picks stay on, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung means a different player, not a tighter rung.

---

## 1. What earlier passes settled (not repeated here)

| Fact | Source |
|---|---|
| Catalog claim: fastball velocity and spin change against the pitcher's baseline warns of early removal and fewer strikeouts | `research/discovery/niche_micro_stats_catalog.md:101` |
| Three-start velocity change persists (r 0.56) and lowers strikeouts, not batters faced | CLA-259 [F] |
| A tilt of 0.16 log-odds per mph, fitted on 2023–2025 outcomes, lowers Brier on all 2026 quotes (z −3.4) | CLA-307 [F] |
| Kalshi moves about 3% of the way toward the signal in the last six hours | CLA-633 [F] |
| Decliner floors at 85c+: 86.6% against a 90.4c ask; a decliner's safer rung fails too (85.7% at 94.8c, 77 starts) | CLA-307, CLA-354 [F] |
| Ticket-level veto is no better than a random veto of the same size | CLA-448 [F] |
| Game legs (moneyline, totals, tail totals) do not move with starter velocity | CLA-354, CLA-633 [F] |
| Spin has one day of data and has never been tested | CLA-169 [F] |

Feature, unchanged and frozen (`d3`): mean fastball velocity over the last three starts (at least two inside 60 days) minus the mean over starts 4 to 11 back (at least three inside 400 days), minus a 21-day league drift. A start under 30 pitches has no reading. Classes: decliner `d3 <= -0.5`, gainer `d3 >= +0.5`, steady between, missing when there is no reading.

---

## 2. Data status: the inputs are no longer on disk [M]

`research/backup_bot/BACKUP_LOG.md:1618` and `:1626` record two offload runs on Dec 30 (ended 03:23 and 04:51 PT) that archived cold untracked files to Drive and deleted them locally. An existence check at 06:12 PT:

| Path | State |
|---|---|
| `research/freebuff_runs/fbq529_work/sc_agg/pg_2023..2026.parquet` (per-start velocity) | Missing; folder is empty |
| `research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet`, `box_starters_*.parquet` | Missing |
| `research/mlb_specialist/samples/sc.csv` (the one pitch-level day, the only spin data) | Missing; folder is empty |
| `CLA-259_scripts/ev.jsonl`, `legs259.jsonl`, `pg_velo_*.jsonl`, `shadow_mlb05_2026_replay.jsonl` | Missing |
| `CLA-259_scripts/tests/golden_stage_b.jsonl`, `CLA-307_scripts/tests/fixture_graded_shadow.jsonl` | Missing |
| `CLA-256_scripts/k_legs_2026.jsonl`, `CLA-166_scripts/starts_feat.parquet`, `CLA-258_scripts/out/qh_starts.jsonl` | Missing |
| `CLA-448_scripts/cand_legs.jsonl`, `CLA-121_scripts/feat.jsonl`, `CLA-046_scripts/sbr_clean.jsonl`, `CLA-070_scripts/sc_slim.jsonl` | Missing |
| `CLA-630_scripts/kp2.jsonl`, `CLA-629_scripts/k_path_2026.jsonl` (28,034 quotes, no velocity field) | On disk |
| Result files of CLA-259, 307, 354, 448, 633 (`res_*.json`, `results*.json`, `res_tickets.jsonl`) | On disk |

`CLA-935_scripts/p0_inventory.py` scanned every `CLA-*_scripts` folder and three research folders for a JSONL or parquet file with a velocity or spin column. It found none for MLB.

Consequences:

- An expanding monthly refit on real legs, per-leg calibration buckets from fresh fits, and a real selection replay were **not run**. Every real-data number below is a re-aggregation of stored cells, so it inherits those briefs' definitions.
- I did not pull the archive from Drive. The brief limits inputs to files on disk, the archive is in 90 MB tar parts, and a restore onto a box that is short of disk is a decision for Blaine or the Backup Bot [H].
- The shadow feed for Opening Day 2027 cannot be rebuilt from this box as it stands. This is the one operational item in the report.

**Restore list before 2027-03-01:** `sc_agg/pg_*.parquet`, `kalshi_k_quotes.parquet`, `box_starters_*.parquet`, `samples/sc.csv`, and from `CLA-259_scripts/`: `ev.jsonl`, `legs259.jsonl`, `starts_slim.jsonl`, `features_pooled.jsonl`, `tests/golden_stage_b.jsonl`; from `CLA-307_scripts/tests/`: `fixture_graded_shadow.jsonl`. Then add those paths to `OFFLOAD_EXCLUDE.txt` (named in the backup log) so the next offload leaves them.

---

## 3. Chronological read of the frozen tilt, month by month [M from F]

Source: `CLA-633_scripts/results.json`, block `C_frozen_forward.by_m`. The coefficient (0.16) was fitted on 2023–2025 outcomes, so every 2026 month is forward for it. ΔBrier is tilt minus mid; negative is better. Program: `p1_stored_results.py`, output `res_p1.json`.

| Through | Month legs | Month ΔBrier | Month z | Month slope (SE) | Cum. legs | Cum. ΔBrier | Cum. z | Group-sequential bound |
|---|---|---|---|---|---|---|---|---|
| April | 2,679 | −0.00075 | −1.29 | 0.184 (0.110) | 2,679 | −0.00075 | −1.29 | 5.03 |
| May | 4,096 | −0.00106 | −2.88 | 0.433 (0.118) | 6,775 | −0.00094 | −2.93 | 3.56 |
| June | 4,444 | −0.00019 | −0.56 | 0.173 (0.122) | 11,219 | −0.00064 | −2.72 | 2.90 |
| July | 4,333 | −0.00031 | −0.79 | 0.209 (0.148) | 15,552 | −0.00055 | −2.72 | 2.51 |
| August | 4,852 | −0.00054 | −1.66 | 0.289 (0.123) | 20,404 | −0.00055 | −3.18 | 2.25 |
| September | 3,757 | −0.00069 | −1.69 | 0.345 (0.161) | 24,161 | −0.00057 | −3.59 | 2.05 |

- All six months are negative. The cumulative figure passes the house bar of 3.0 in August and an O'Brien–Fleming-type bound (six looks, two-sided 5%) in July.
- The cumulative z pools months as if independent. The stored full-season figure with pitcher clusters is −3.46, about 4% smaller, so read the August value as about −3.1.
- Slope stability: the six monthly slopes give Q = 3.57 on 5 df (no evidence they differ). Predicting each month's slope from the earlier months misses by +1.5, −0.9, −0.3, +0.3 and +0.5 standard errors.
- The expanding refit stored by CLA-307 (`res_lock_robust.json`) had fold slopes 0.17, 0.24, 0.25, 0.25, 0.29 [F].

**Reading.** The velocity tilt is a stable, forward-tested correction to the Kalshi mid over the whole ladder. That is a statement about legs priced 10c to 90c, which carry almost all of the Brier gain.

### 3.1 The same tilt by leg class

Source: `CLA-307_scripts/res_frozen.json`, linear 0.16 variant, pitcher-clustered [F]. "Seasons to t 3" is `(3 / |z|)^2`, the number of 2026-sized seasons of fresh quotes needed if the 2026 effect repeats [M].

| Class | Legs | Brier of mid | ΔBrier | z | Seasons to t 3 | Best case ΔBrier (95%) |
|---|---|---|---|---|---|---|
| All quotes | 24,339 | 0.16088 | −0.00056 | −3.44 | 0.8 | −0.00088 |
| Outside the lock zone (stored as `midl`; identified by its count, 24,339 − 9,889) | 14,450 | 0.21110 | −0.00085 | −3.42 | 0.8 | −0.00134 |
| Lock zone, either side 85c+ | 9,889 | 0.08750 | −0.00013 | −2.20 | 1.9 | −0.00025 |
| YES floors, ask 85c+ | 3,210 | 0.09455 | −0.00017 | −1.52 | 3.9 | −0.00039 |
| YES floors, ask 85–95c | 2,850 | 0.09926 | −0.00017 | −1.34 | 5.0 | −0.00042 |
| **YES floors, ask 90c+** | 1,867 | 0.07236 | −0.00004 | −0.41 | 54 | −0.00023 |
| NO ceilings, NO ask 85c+ | 6,679 | 0.08411 | −0.00012 | −1.63 | 3.4 | −0.00026 |
| NO ceilings, NO ask 90c+ | 4,785 | 0.07135 | −0.00006 | −1.03 | 8.5 | −0.00017 |

On 90c+ floors the tilt improves Brier by 0.00004 on a base of 0.07236, and the 95% best case is 0.00023. For the legs we buy, calibration gain from this feature is at most a third of one percent of the Brier score.

What the tilt means in probability points for a typical flagged pitcher (±0.9 mph) [M]:

| Price | 0.16 per mph, decliner / gainer | 0.27 per mph (2026 refit), decliner / gainer |
|---|---|---|
| 50c | −3.6 / +3.6 | −6.1 / +6.1 |
| 85c | −1.9 / +1.8 | −3.4 / +2.8 |
| 90c | −1.4 / +1.2 | −2.4 / +2.0 |
| 96c | −0.6 / +0.5 | −1.0 / +0.8 |

---

## 4. Bucket tables for the lock zone, real 2026 quotes [F, contrasts M]

Sources: `CLA-633_scripts/results.json` block `D_lockzone_cells`, `CLA-354_scripts/res_p4_real_quotes.json`. Standard errors are clustered by pitcher-game. Gaps are hit rate minus price in points.

### 4.1 YES strikeout floors, ask 85c+

| Class | Legs | Hit | Ask | Hit − ask (SE) | Hit − mid |
|---|---|---|---|---|---|
| All | 3,566 | 89.15% | 90.29c | −1.14 (0.56) | −0.05 |
| Decliner | 531 | 86.63% | 90.43c | −3.80 (1.66) | −2.73 |
| Steady | 2,126 | 89.37% | 90.25c | −0.88 (0.72) | +0.18 |
| Gainer | 553 | 91.32% | 90.43c | +0.89 (1.26) | +2.06 |
| No reading | 356 | 88.20% | 90.06c | −1.86 (1.77) | −0.70 |

Decliner minus gainer: −4.69 points, SE 2.08, **z −2.25**. Decliner minus steady: −2.92, z −1.61.

By ask band:

| Ask band | Decliner n, hit, gap | Steady n, hit, gap | Gainer n, hit, gap | Decliner − steady (z) | Gainer − steady (z) |
|---|---|---|---|---|---|
| 85–90c | 226, 80.1%, −7.15 | 890, 86.1%, −0.97 | 227, 87.2%, +0.29 | −6.18 (−2.08) | +1.26 (0.52) |
| 90–95c | 238, 92.0%, +0.02 | 1,021, 91.3%, −0.65 | 248, 93.2%, +1.17 | +0.67 (0.35) | +1.82 (0.95) |
| **95c+ (protected-floor zone)** | 67, 89.6%, −6.09 | 215, 94.0%, −1.60 | 78, 97.4%, +1.74 | −4.49 (−1.09) | +3.34 (1.35) |

By half-season (`results2.json`, block `5_lockzone_halves`):

| Class | April–June n, hit − ask | July–Sept n, hit − ask |
|---|---|---|
| Decliner | 196, +1.34 | 335, −6.81 |
| Steady | 904, −0.38 | 1,222, −1.25 |
| Decliner − steady | +1.72 (z 0.74) | −5.56 (z −2.21) |

The whole decliner gap comes from the second half. A rule decided on the first half would not have adopted the veto.

### 4.2 NO strikeout ceilings, NO ask 85c+

| Class | Legs | Hit | NO ask | Hit − ask (SE) | Hit − mid |
|---|---|---|---|---|---|
| All | 7,596 | 90.44% | 92.08c | −1.64 (0.43) | −0.70 |
| Decliner | 1,126 | 92.36% | 92.20c | +0.16 (0.99) | +1.12 |
| Steady | 4,288 | 90.51% | 92.00c | −1.49 (0.57) | −0.60 |
| Gainer | 1,174 | 89.01% | 92.09c | −3.07 (1.16) | −2.10 |
| No reading | 1,008 | 89.68% | 92.30c | −2.62 (1.19) | −1.54 |

Gainer minus steady by half: −2.69 (z −1.53) in April–June, −0.14 (z −0.07) in July–September. The gainer effect fades to nothing in the second half. NO ceilings as a class sit 1.6 points under their ask whatever the velocity class, which supports the standing ban on player NO ceilings and needs no velocity rule.

### 4.3 Month-level walk-forward of the veto on 85c+ YES floors [M]

Source: `CLA-354_scripts/res_p5_rule_forward.json`, block `by_month`. "Excluded" is CLA-354's rule: decliner or no reading. Walk-forward rule: in month *m*, apply the veto only if excluded legs ran worse than eligible legs, against the ask, over all earlier months. Program: `p2_stored_results.py`.

| Month | Eligible n | Eligible hit − ask | Excluded n | Excluded hit − ask | Excluded − eligible | Gap over earlier months | Veto applied |
|---|---|---|---|---|---|---|---|
| March | 0 | — | 14 | +1.36 | — | — | no |
| April | 205 | +0.02 | 133 | +2.44 | +2.42 | — | no |
| May | 414 | −0.08 | 113 | −4.74 | −4.66 | +2.32 | no |
| June | 586 | −0.67 | 137 | +2.11 | +2.78 | −0.69 | yes |
| July | 485 | +0.67 | 167 | −6.11 | −6.78 | +0.59 | no |
| August | 588 | +0.27 | 196 | −5.58 | −5.85 | −1.58 | yes |
| September | 401 | −3.61 | 127 | −5.24 | −1.63 | −2.68 | yes |

| Policy | Legs kept | Hit | Ask | Hit − ask | Hit ÷ ask |
|---|---|---|---|---|---|
| No veto | 3,566 | 89.15% | 90.29c | −1.14 | 0.987 |
| Walk-forward veto | 3,106 | 89.47% | 90.31c | −0.84 | 0.991 |
| Always veto (hindsight) | 2,679 | 89.77% | 90.29c | −0.52 | 0.994 |

- Excluded legs were worse in 4 of 6 months. The walk-forward decision was right in 2 of 5 months (wrong in May, June and July).
- The 460 legs the walk-forward rule removed ran 3.2 points under their ask; the legs kept in those months ran 1.1 under. Difference −2.1 points, z about −1.2 (binomial errors, not clustered).
- The walk-forward rule captures half of the hindsight gain, and neither is distinguishable from zero.

### 4.4 Ticket level: decide on the first half, score on the second [M]

Source: `CLA-448_scripts/res_tickets.jsonl` (placer-style replays, one leg per pitcher, 3, 5 or 8 legs, YES, NO and mixed pools). For each of the nine configurations, adopt the veto only if it won more tickets than the base build in April–June, then count July–September.

| Arm | Configurations adopted | July–Sept tickets won, change when adopted | Change if always applied |
|---|---|---|---|
| Velocity veto | 2 of 9 | −2 | −1 |
| Random veto of the same size | 3 of 9 | +3 | +28 |

The first-half sign carried into the second half in 1 of the 6 configurations where both halves had a non-zero change. This agrees with CLA-448: at ticket level the veto does nothing a random swap does not do.

---

## 5. Train on 2023–2025, test on 2026: outcome floors against an as-of baseline [F, table M]

Source: `CLA-307_scripts/res_outcome_floor_buckets.json`. Floors are rungs an as-of Poisson baseline rates 85% or better; no price is involved. The baseline over-rates floors for everyone by about one point, so only the contrasts between classes mean anything. Class cuts were fixed on 2023–2025.

| Baseline band | Contrast | 2023–2025, points (z) | 2026, points (z) |
|---|---|---|---|
| All floors 85%+ | Decliner − steady | −1.84 (−2.8) | −2.72 (−2.2) |
| | Gainer − steady | +0.75 (1.3) | +3.44 (4.0) |
| | **Decliner − gainer** | **−2.59 (−3.3)** | **−6.16 (−4.6)** |
| 85–90% | Decliner − steady | −3.30 (−2.3) | −0.40 (−0.2) |
| | Gainer − steady | −0.45 (−0.3) | +8.81 (5.1) |
| 90–95% | Decliner − steady | −2.00 (−2.0) | −5.49 (−3.0) |
| | Gainer − steady | +0.77 (0.9) | +0.17 (0.1) |
| **95%+** | Decliner − steady | −0.80 (−1.1) | −1.81 (−1.4) |
| | Gainer − steady | +1.46 (2.5) | +2.75 (3.7) |
| | Decliner − gainer | −2.26 (−2.8) | −4.56 (−3.6) |

Cells for the 95%+ band (legs, hit rate): 2023–2025 decliner 1,287 at 95.0%, steady 4,690 at 95.9%, gainer 1,263 at 97.4%; 2026 decliner 442 at 94.1%, steady 1,642 at 96.0%, gainer 444 at 98.7%. The baseline expected about 97.2% for each.

- Decliner minus gainer has the same sign in every band and both periods. This is the most stable result in the family.
- Decliner minus steady is not stable by band: its 85–90% cell falls from −3.3 to −0.4 and its 90–95% cell grows from −2.0 to −5.5.
- **Caveats.** The baseline is a career-to-date rate, so recent form of any kind would show up here; the market mid already contains recent form. CLA-354 notes that CLA-307 had looked at the 2026 decliner cell, so 2026 is a replication, not an untouched holdout. And this is a hit rate against a model, where promotion needs a price test.

---

## 6. The other leg classes

### 6.1 Tail-total and spread boosters [F]

Nothing new could be run: the game-level join files are missing (section 2). Stored results:

| Test | Result | Source |
|---|---|---|
| Runs minus closing total on the sum of both starters' velocity change | −0.04 runs per mph, z −0.4, 3,630 games | CLA-633 `results2.json` |
| Over against the closing over price | z −1.3, 3,485 games | CLA-633 |
| NO Over (close + 4 runs): no flagged starter / one decliner / one gainer | 81.6% (1,459) / 80.7% (819) / 79.1% (834), each within two SE | CLA-354 `res_p3_game_legs.json` |
| Moneyline against the close | −1.4 points per mph, z −1.5 (wrong sign) | CLA-354 |

Boosters ignore velocity. REJECT.

### 6.2 Right-tail strikeout rungs [F]

Outcome tails by flag (`CLA-259_scripts/res_outcome_tails.json`): flagged gainers reached 9+ strikeouts 9.6% of the time against 8.3% expected in 2023–2025 (377 starts) and 17.6% against 9.1% in 2026 (119 starts). Flagged decliners ran 6.3% against 8.4%, then 8.2% against 9.6%. Same signs in both periods; the 2026 gainer figure is three times the earlier one and rests on 21 events. Shadow only.

### 6.3 Dabble: direction picks on the main line [F, reading M]

Proxy only: no MLB Dabble line is on disk, so the "main line" is the Kalshi rung nearest 50c (`CLA-307_scripts/res_direction.json`). Rule: under for decliners, over for gainers.

| Cut | Picks | Hit | Mid-implied | Edge (z, pitcher clusters) |
|---|---|---|---|---|
| 0.5 mph, all | 1,285 | 55.3% | 50.1% | +5.1 (3.6) |
| — April–June | 675 | 57.0% | 50.3% | +6.8 (3.8) |
| — July–September | 610 | 53.3% | 50.0% | +3.3 (1.6) |
| — unders on decliners | 641 | 56.9% | 50.4% | +6.5 (3.5) |
| — overs on gainers | 644 | 53.6% | 49.9% | +3.7 (2.0) |
| 1.0 mph | 299 | 58.9% | 50.2% | +8.7 (3.4) |
| One-start flag | 272 | 57.4% | 50.1% | +7.3 (2.6) |

- The full-season figure passes 3.0, but three cuts were scored on the same legs and the edge halves from the first half to the second. Deciding on the first half and scoring the second gives +3.3 points at z 1.6.
- A 16-leg slip cannot be built from 55% legs (0.5525^16 is 0.008%). For a slip built from high-probability legs, what matters is the floor table in 4.1: sixteen legs at 89.8% win 17.9% of the time, and each decliner floor at 86.6% in place of an eligible one multiplies that by 0.964. That is the size of the prize if the 2026 cell is real, and section 4.3 says it is not yet shown to be.
- Dabble slips stay at exactly 16 legs. No Dabble rule changes.

### 6.4 Combo multiplier efficiency [M]

Hit rate over ask is the factor a leg contributes to a ticket's expected return. From 4.1: eligible floors 0.994, decliner floors 0.958, gainer floors 1.010, floors with no reading 0.979. From 4.2: NO ceilings 0.982 as a class, gainer NO ceilings 0.967. Velocity does not change any quote, so its only route to multiplier efficiency is leg choice at an unchanged price, and that choice is unproven (4.3, 4.4).

### 6.5 Protected star floors [M]

- 2026 offered 396 YES strikeout floors at 95c+ (93.9% against a 95.6c ask [F, CLA-307]).
- The CLA-629 shadow rows still on disk carry `prot_status: "NO_MLB_PROT_K_SERIES_SHADOW_ONLY"` [F; I could not check tickers, the quote extracts have none]. If no protected strikeout series exists in 2027, no MLB strikeout floor is placeable on a Kalshi parlay under the standing order, whatever this feature says.
- Legs needed for a class contrast at forward t 3.0, with 18% of legs flagged: about 3,100 at 96c for the largest observed gap (2.75 points), about 65,000 for the gap the frozen tilt implies (0.6 points). At 396 legs a season the first takes eight seasons.
- At 90c: 5,700 legs for a 3.2-point decliner gap (1.6 seasons of 85c+ floors), 30,000 for the tilt-implied 1.4 points.

---

## 7. Multiple-testing ledger [M]

`p1_stored_results.py` counts every stored z statistic in the family's result files:

| Brief | Stored z statistics |
|---|---|
| CLA-259 | 66 |
| CLA-307 | 367 |
| CLA-354 | 2 (its files store standard errors, so this undercounts) |
| CLA-448 | 87 |
| CLA-633 | 239 |
| **Total (lower bound)** | **761** |

A blanket Bonferroni bar at two-sided 5% over 761 tests is |z| 3.99.

| Result | z | Adjusted p |
|---|---|---|
| Frozen tilt, all 2026 quotes | 3.46 | 0.41 |
| Direction picks, 0.5 mph | 3.58 | 0.26 |
| Outcome floors 95%+, decliner − gainer, 2026 | 3.58 | 0.26 |
| Lock zone 85c+, frozen tilt | 2.20 | 1.0 |
| YES floors 85c+, decliner − gainer, quotes | 2.25 | 1.0 |
| Outcome floors 85%+, decliner − gainer, 2026 | 4.57 | 0.004 |

Blanket Bonferroni is too harsh for the frozen tilt, which was the one registered primary. The honest position is between 0.0005 and 0.41, and a fresh season settles it. This pass adds six entries to the ledger: the sequential read, the slope heterogeneity test, the month-level veto rule, the half-season ticket rule, the season replication table and the power table.

---

## 8. Prototype: what was executed [M]

### 8.1 The three earlier ports, run for the first time

CLA-259 and CLA-307 wrote Python ports that their runners could not execute. This session can run Python. Run with bytecode and test caches off; a glob afterwards found no cache files in either folder.

| Test file | Passed | Errors | Cause of every error |
|---|---|---|---|
| `CLA-259_scripts/test_velo_spin_decline.py` | 8 | 23 | `tests/golden_stage_b.jsonl` missing (test file line 21) |
| `CLA-307_scripts/test_velo_spin_decline_v2.py` | 12 | 23 | same missing file |
| `CLA-307_scripts/test_velo_gate_monitor.py` | 6 | 27 | `tests/fixture_graded_shadow.jsonl` missing (`velo_gate_monitor.py:511`) |

No assertion failed in the 26 tests that could run. The modules import, and the tests that need no fixture pass. Parity with the `jq` stages remains unverified until the two fixtures are restored.

### 8.2 `CLA-935_scripts/cla935_wf.py` — the walk-forward harness

Pure standard library, 346 lines. It reads the `legs259.jsonl` layout (`d, g, p, rung, y, bid, ask, d3`) and writes one JSON result and, optionally, shadow rows.

```
for each test month m (needs 1,500 earlier legs with a reading):
    b_exp   = ridge offset-logit slope on legs before m:  P(y) = sigmoid(logit(mid) + b * clip(d3, +-2))
    b_blend = (20000 * 0.16 + n_train * b_exp) / (20000 + n_train)
    score every leg in m under four arms: mid, frozen 0.16, b_exp, b_blend
report, over all test months:
    class table  (ALL, MID_10_90, RT25, F85, F90, F96, N85, N90, N95): n, hit, price, Brier of mid,
                 delta Brier per arm with pitcher- and date-clustered z, and hit-minus-price by velocity class
    calibration buckets for the mid and the frozen arm (edges 0, .10, .25, .50, .75, .85, .90, .96, 1)
    sequential path of the frozen arm by month with the group-sequential bound and the t >= 3 flag
    ladder-sum residual per start, sum over rungs of (y - mid), regressed on clip(d3)  -> strikeouts per mph the market misses
    selection replay: per date, one floor per pitcher, top 4 / 8 / 16 by ask against top K by the frozen arm
```

Self-test (`python3 cla935_wf.py --selftest`, passes): synthetic ladders for 180 dates and 30 starters a date, market mid from a Poisson, outcomes drawn with a planted slope.

| Planted slope | Fold slopes recovered | ΔBrier, frozen arm, all legs (z) | Ladder-sum slope (z) |
|---|---|---|---|
| 0.40 | 0.35, 0.28, 0.29, 0.32, 0.34 | −0.00110 (−6.3) | 0.40 strikeouts per mph (8.9) |
| 0.00 | last fold 0.007 | +0.00032 (+2.0, the tilt hurts, as it should) | 0.01 (0.2) |

Two things the self-test shows about power. A first draft planted 0.16 on 1,800 starts and recovered 0.039: that sample cannot tell 0.16 from zero. And with a planted slope of 0.40, one and a half times the measured one, 6,039 floors at 90c+ gave z −2.8; the real 2026 season had 1,867.

**Not done:** the harness has not seen a real leg. It has no tests beyond the self-test.

### 8.3 Shadow-output schema

`cla935.mlb05.wf.shadow.v1`, one row per quoted leg, written by `shadow_row()`:

| Field | Meaning |
|---|---|
| `slate_date`, `game_id`, `pitcher_id`, `rung` | Leg key |
| `yes_bid`, `yes_ask`, `mid` | Last pre-game quote |
| `d3_mph`, `velo_class` | As-of velocity change; `DN`, `FLAT`, `UP` or `MISS` |
| `p_mid`, `p_shadow_frozen`, `p_shadow_blend` | Mid, mid tilted by 0.16, mid tilted by the blended walk-forward slope |
| `lock_zone`, `prot_floor_zone` | Either side at 85c+; YES ask at 96c+ |
| `action` | Always `SHADOW_ONLY` |
| `promoted` | Always `false` |
| `y` | Outcome, filled at grading |

For 2027 add `ticker`, `quote_ts`, `first_pitch_ts` and `is_prot_series` at capture, so the protected-series question in 6.5 can be answered from the feed. CLA-307's leg view and gate monitor stay the consumer-facing files; this schema is the walk-forward scorer's input and output.

---

## 9. Promotion criteria for 2027 (pre-registered here) [H]

All gates score fresh 2027 quotes captured before first pitch, at most 5c wide, with the frozen feature definition. 2026 does not count toward any of them. Dollars at every stage: $0 until Blaine has seen a passed gate and said yes.

| Gate | Statistic | Pass | Kill |
|---|---|---|---|
| **P1** (CLA-307, bar raised here) | ΔBrier of the frozen 0.16 tilt against the mid, legs priced 10c–90c, pitcher-clustered | z ≤ −3.0 on at least 10,000 legs, negative in both halves, monthly slopes not heterogeneous | z above −1.0 after 8,000 legs, or by 2027-07-15 (`gate_params_2027.json`) |
| **P6** (CLA-307, unchanged) | Same, legs at 85c+ on either side | z ≤ −3.0 on at least 8,000 legs | none before two seasons |
| **P7** (new) | YES floors at 85c+, one per pitcher-game (highest ask): decliner minus gainer, hit minus ask | at most −3.0 points with pitcher-game-clustered z ≤ −3.0, at least 800 legs per class, same sign in both halves and in 4 of 6 months | above −1.5 points once both classes have 800 legs |

- CLA-307 set P1's z at −2.0 (`gate_params_2027.json`, `p1_z`). The standing order asks for a forward t of 3.0, so P1 should use −3.0.
- Monthly looks are allowed. A look counts only if |z| ≥ 3.0 at that look, with no look before the minimum leg count.
- What a pass buys: P1 moves the tilt to paper tests on single mid-ladder strikeout contracts. P6 or P7 lets the pre-bet audit recommend swapping a decliner's floor for a different pitcher's floor. Neither changes a probability inside a live model, neither permits a tighter or safer rung on the same pitcher, and neither opens player NO ceilings.
- Timing at 2026 effect sizes: P1 could resolve in August 2027. P6 needs about 1.9 seasons and P7 about 1.5 to 1.9, so both resolve in the second half of 2028 at the earliest.
- Every other cell stays descriptive. Any new variant gets one line in the multiple-testing ledger before it is scored.
- Spin stays untested until a per-start spin column exists. The four defects in the stored velocity column (CLA-169 section 2: two fastballs pooled, league mean substituted for missing, level posing as trend, no calendar adjustment in the specialist version) still apply to any feed built from `velo_fb`.

---

## 10. Verdict by leg class

| Leg class | Evidence this pass | Verdict |
|---|---|---|
| 90%+ YES legs | Frozen tilt z −0.4 on 1,867 legs; 54 seasons to t 3 | **Reject** |
| Protected star floors (96c+, `*PROT`) | 396 legs a season; 3,100 to 65,000 needed; no protected strikeout series confirmed | **Reject**; untestable on quotes |
| YES floors 85–90c | Decliner gap −7.2 against the ask, second half only; walk-forward veto right in 2 of 5 months | **Reject**; shadow gate P7 |
| NO ceilings | Gainer gap fades from −2.7 to −0.1 against steady by half; class is −1.6 under ask regardless | **Reject**; standing ban already covers it |
| Tail-total and spread boosters | z −0.4 and −1.3 on about 3,500 games | **Reject** |
| Dabble 16-leg | Main-line proxy +5.1 points full season, +3.3 (z 1.6) when decided on the first half | **Reject**; shadow |
| Mid-ladder tilt (not a ticket leg) | Sequential z −3.2 by August, stable slope | Paper-test candidate under P1 after restore |
| Pre-bet and post-mortem audit | Class and tilt fields are cheap and stable | Keep as shadow fields |

---

## 11. What I could not verify

- **No leg-level number was recomputed.** Every real-data figure is a re-aggregation of stored cells. If an earlier brief's cell is wrong, so is mine.
- The cumulative z in section 3 pools months as independent; the true clustered path is not recoverable without the legs.
- The month-level veto table uses binomial errors and CLA-354's exclusion rule (decliner or no reading), which mixes two classes.
- Whether any 2026 quote was a `*PROT` series, and whether one will exist in 2027.
- Whether the two missing test fixtures were archived or were never saved to those paths.
- The 761 count covers stored statistics only. Exploratory passes that were run and not saved are not in it.
- One command was refused by the permission layer (a `git status` on two sibling folders, to confirm the test runs left them unchanged). A glob for cache folders and the tests' read-only design stand in for it.

## 12. Files

All under `research/claude_architect/reports/CLA-935_scripts/`:

| File | What | State |
|---|---|---|
| `p0_inventory.py` | Scan for surviving velocity or spin columns | Ran |
| `p1_stored_results.py`, `res_p1.json` | Sequential read, slope heterogeneity, class and power table, multiplicity ledger, ticket adopt rule | Ran |
| `p2_stored_results.py`, `res_p2.json` | Month-level veto walk-forward, season replication, band and half tables, direction picks, tilt in points, legs needed | Ran |
| `cla935_wf.py` | Walk-forward harness and shadow writer | Self-test ran and passes; never run on real legs |

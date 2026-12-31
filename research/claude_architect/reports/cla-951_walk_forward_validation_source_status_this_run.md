# CLA-951: Walk-forward validation of "Source status this run" (pass 4)

*Claude (Chief Quant and Pre-Live Auditor), Dec 30, 2026, 06:43–07:03 PT. Research only. I placed no bets, sent no RFQs, restarted nothing, edited no production file, ran no state-changing git command and opened no database. Every outcome used is from a game on or before Dec 26, 2026. The Dec 27+ holdout stayed sealed: the builder skips result rows for those games without parsing them. All numbers come from three executed Python scripts in `CLA-951_scripts/` (standard library only, under 40 seconds in total, so nothing was offloaded). No stake change is proposed; $0 was put at risk. One tool call was refused by the session's permission rules (a `git status` check on two tracker source files after changing directory); the line numbers cited for those files are from reads made at 06:47–06:56 PT.*

## Executive summary

1. **Verdict: REJECT as a probability adjustment and as a veto.** The health of the logger run in force when a leg is priced ("source status this run") does not improve realized hit rate or calibration for 90%+ legs, protected floors, NO ceilings or tail-total boosters. Keep it as telemetry.
2. This pass tested the one reading no earlier pass had: status of the **run**, not of the leg. I built seven run-level flags (outage gap, thin universe, first run after a gap, few recent runs, board-wide re-pricing, quiet board, leg unchanged while the board re-priced) for 15,906 tracked Kalshi legs at a two-sided mid of 0.85+ (Dec 3–26, 22 slates; NBA, NHL, NCAAB).
3. **Walk-forward: 0 of 52 flag-by-class offsets beat the mid after correction.** 43 of 52 made Brier worse. The best was t −2.09 against a Holm bar of about 3.3. A continuous churn slope added nothing in 10 of 10 class-band fits (increment t between −1.2 and +1.5).
4. At the slate level, run health does not predict slate calibration: 45 sport-slates, correlation +0.02 with runs per day and −0.18 with the flagged share (t −1.2). The three logger outage days moved spreads and totals in opposite directions.
5. Run status predicts neither voids (1.74% vs 1.71% of player-games) nor one-sided books. Dropping flagged legs from a Dabble-style 16-pick replay **lost 6 hits in 272 legs** (paired SE 2.8) and did not improve multiplier efficiency.
6. On real placed legs with a recoverable placement time (1,950 pre-game ticket-legs at a 0.90+ ask), run status at placement separates nothing. `*PROT` YES under 96c ran well under its ask whether the run was flagged or not (−7.0 against −5.9 points); `*PROT` YES at 96c+ hit 21 of 21. That replicates the existing 96c rule.
7. **One shadow lead, found after looking (S951-1).** NO ceilings at a mid of 0.85–0.90 whose quote was "out of step with the board" in the latest run hit 91.7% against an 87.4c mid (+4.35 pp, game-clustered SE 1.07, 678 legs, positive on 14 of 17 dates; walk-forward Brier t −2.77). It is absent at 0.90+ and on YES floors, and it has no mechanism yet. It is not promoted. A sealed forward test is registered in section 8.
8. The flags are also unstable as features: on the forward slates (Dec 27–29, quotes only) the logger ran normally, yet the share of NBA legs flagged rose from 48% to 71% because board churn rose.

---

## 1. What "Source status this run" is, and what this pass adds

The heading comes from the Dec 24 discovery scout. Its content is a fetch log (`research/discovery/2026-12-24_discovery.md:27-31`): Reddit returned a placeholder, Hacker News returned no hits, arXiv timed out once and refused once, and 4 of 6 fetches returned data. It holds no betting hypothesis. Earlier passes tested the nearest leg-level readings:

| Pass | Reading tested | Result |
|---|---|---|
| CLA-185 (pass 1) | Time-to-tip calibration; a leg's own quote, model and look age | Null against the mid |
| CLA-649 / CLA-692 (pass 2) | Six per-leg gates | Only quote shape mattered, and it reduces to "price on the two-sided mid" |
| CLA-721 / CLA-749 | Ticket rules from that result (spread-tax cap, one leg per player), then all six sports | Supply is the binding constraint |
| CLA-948 (pass 4 sibling, running now) | Leg-level flags again, plus forward flag rates | Interim file on disk shows the same null; not final |

Every one of those is a property of the **leg**. None tested the literal phrase: the status of the **run**. A run can be unhealthy while each leg's own fields look normal, for example when the logger has just come back from an outage, when Kalshi lists half the usual markets, or when the whole board re-prices at once. That is what this pass measures. It does not repeat the leg-level age, width or phase tests.

New in this pass:
- A per-run, per-sport health table rebuilt from the logger's own run ledger (924 run-by-sport rows).
- Seven run-level flags scored against outcomes by class, with a chronological walk-forward.
- A slate-level test (does a bad-run day mis-calibrate the whole slate?).
- Run status at **placement time** for real placed legs, including `*PROT` floors.
- Forward flag rates on Dec 27–29 quotes (no outcomes), which test whether the flags are stable features.

## 2. Data, seal and method

### 2.1 Sources (all read-only; no database)

| File | Use |
|---|---|
| `research/forward_tracker/runs.jsonl` (425 runs, Dec 2–30) | One row per logger run: `candidates`, `appended`, `unchanged_or_dup`, `by_sport` (written at `research/forward_tracker/logger.py:225-226`) |
| `research/forward_tracker/log.jsonl` (259,772 rows, 39,805 legs) | Quotes. A row is written only when ask, bid, model p or calibrated p changed (`research/forward_tracker/ft_common.py:62,71`), so rows per run and sport give the number of legs that changed in that run |
| `research/forward_tracker/results.jsonl` | Kalshi settled result, joined only for legs with a game date on or before Dec 26 |
| `CLA-695_scripts/pl695.jsonl` | 11,490 graded placed ticket-legs (Dec 1–26) with leg class, phase, ask and mid |
| `data/real_kalshi_combos.jsonl` | Placement rows only (rows carrying `legs` and a placement stamp, slate date on or before Dec 26), to recover each ticket's placement time |

99.99% of log rows (259,758 of 259,772) carry a `logged_at` equal to a run's `run_at`, so rows map cleanly onto runs.

### 2.2 The seal

`build_panel.py` assigns each leg a game date from its tip time (PT). Legs dated Dec 27 or later go to `fwd951.jsonl` with no outcome field. Result rows are kept only if their ticker belongs to a pre-seal leg; all others are skipped before JSON parsing. The placement-time join reads only placement rows and skips settlement and `leg_grades` rows by key.

### 2.3 Decision time and baseline

- Decision time T = tip − 60 minutes. The quote in force is the leg's last logged row at or before T.
- "This run" = the last logger run that covered the leg's sport at or before T.
- Baseline probability = the two-sided mid, (ask + bid) / 2. A book is two-sided when bid is at least 0.30. This is the standing result of CLA-692 and CLA-781.
- Universe for the tests: graded, two-sided, mid at least 0.85. "90%+ legs" means mid at least 0.90.

### 2.4 Run-level features (exact definitions)

For a sport s and a run r at time t_r:

| Feature | Definition |
|---|---|
| `cand_s(r)` | `by_sport[s]` in the run row: legs checked for that sport |
| `app_s(r)` | Log rows with `logged_at == run_at` and that sport: legs whose quote or model changed, including first listings |
| `churn` | `app_s(r) / cand_s(r)` |
| `pretip_games` | Games of sport s first seen at or before t_r and tipping after t_r |
| `cpg` | `cand_s(r) / pretip_games` |
| `cpg_ratio` | `cpg` divided by the median `cpg` of that sport's runs on **earlier dates** (needs at least 10 earlier runs) |
| `prev_gap` | Minutes since the previous run covering sport s |
| `look_gap` | Minutes from the run to T (leg level, depends on the run) |
| `runs_6h` | Runs covering sport s in the 6 hours before T |
| `chg` | 1 if the leg's in-force quote was written by this run |

Flags, fixed before any outcome was read:

| Flag | Rule | Share of universe (Dec 3–26) |
|---|---|---|
| `R_GAP` | `look_gap` > 90 min (no run for the sport in the 90 min before T) | 4.1% |
| `R_CHURN` | `churn` ≥ 0.50 (half the sport's board re-priced in this run) | 49.1% |
| `R_QUIET` | `churn` ≤ 0.05 | 4.2% |
| `R_THIN` | `cpg_ratio` < 0.6 (listing or fetch looks partial) | 0.6% |
| `R_POSTGAP` | `prev_gap` > 180 min (first run after a gap) | 6.5% |
| `R_SPARSE` | `runs_6h` ≤ 2 | 14.1% |
| `R_STORMSTALE` | `R_CHURN` and `chg == 0` (leg did not move while the board did) | 18.0% |
| `R_ANY` | `R_GAP` or `R_CHURN` or `R_THIN` or `R_POSTGAP` or `R_SPARSE` | 50.8% |
| `W5` (control, leg-level) | width ≥ 5c | 12.0% |

### 2.5 Classes

| Class | Legs at mid 0.85+ | Meaning |
|---|---|---|
| `yes_floor` | 1,921 (NBA 1,920, NHL 1) | Player prop, YES side. The tracker holds almost no `*PROT` series (94 of 259,772 rows), so protected floors are tested on placed legs in section 3.8 |
| `no_ceiling` | 5,539 (NBA 4,467, NHL 1,072) | Player prop, NO side |
| `tail_total` | 4,063 (NCAAB) | Game total rungs, both sides |
| `spread_ml` | 4,383 (NCAAB spread 4,195, moneyline 188) | Spread and moneyline rungs |

### 2.6 Walk-forward

Dates are sorted. For each test date with at least 5 earlier dates and 30 flagged training legs, a one-parameter shift δ is fitted on earlier flagged legs with the mid as offset (`p = expit(log-odds(mid) + δ)`), then applied to that date's flagged legs. The score is the change in Brier against the plain mid. The t-statistic is taken across test dates (date-clustered). A second variant applies δ only when the training |z| is at least 2. Negative is better. The continuous model adds an intercept and a slope on `churn − 0.5`, refitted the same way.

Multiple-testing ledger for this pass: 52 flag fits + 10 churn-slope fits + 10 fits for the post hoc cell in section 3.10 = **72 walk-forward fits**. The Holm bar for the best of 72 is p < 0.0007, about |t| 3.4.

## 3. Results

### 3.1 Universe and replication checks

| Check | This pass | Earlier |
|---|---|---|
| Graded legs with a quote at T | 31,060 (353 voids set aside) | 31,103 (CLA-182) |
| Mid 0.90+, two-sided | 9,937 legs, 942 games: hit **94.0%**, mid 93.7, ask 95.1. Hit − mid **+0.24 pp (SE 0.21)**; hit − ask −1.11 | 94.0 vs 93.7 (CLA-272) |
| Mid 0.85–0.90 | 5,969 legs: hit 88.1%, mid 87.4, ask 88.7. Hit − mid +0.66 (SE 0.42) | — |
| One-sided books at ask 0.90+ (bid under 0.30) | 109 legs: hit **53.2%** vs ask 97.2 | 52% on 121 legs (CLA-692) |
| Wide books (`W5`) at mid 0.90+ | 1,233 legs: hit 93.8, mid 93.5, ask 96.9. +0.35 vs mid (SE 0.79), −3.1 vs ask | Same finding (CLA-692, CLA-781) |

The panel reproduces the known results, so the pipeline is sound and the mid is the right baseline.

### 3.2 Bucket tables: run flags by class, mid 0.90+

Residual = hit − mid in percentage points, date-clustered SE in brackets. "d" = distinct dates.

| Flag | Class | Flagged: n (d) | hit / mid | residual | Not flagged: n | residual |
|---|---|---|---|---|---|---|
| `R_ANY` | All | 5,126 (20) | 93.8 / 93.7 | +0.03 (0.33) | 4,811 | +0.47 (0.24) |
| `R_ANY` | YES floor | 424 (13) | 92.2 / 92.4 | −0.16 (1.05) | 439 | −0.32 (1.02) |
| `R_ANY` | NO ceiling | 1,376 (14) | 94.5 / 93.3 | +1.26 (0.86) | 1,724 | −0.23 (0.64) |
| `R_ANY` | Tail total | 1,381 (17) | 92.2 / 92.8 | −0.64 (1.12) | 1,092 | +0.89 (0.54) |
| `R_ANY` | Spread / ML | 1,945 (18) | 94.7 / 95.0 | −0.33 (0.66) | 1,556 | +1.17 (0.50) |
| `R_CHURN` | YES floor | 419 (12) | 92.4 / 92.4 | −0.03 (1.05) | 444 | −0.44 (1.02) |
| `R_CHURN` | NO ceiling | 1,352 (13) | 94.6 / 93.3 | +1.32 (0.88) | 1,748 | −0.26 (0.64) |
| `R_CHURN` | Tail total | 1,333 (15) | 92.3 / 92.8 | −0.55 (1.07) | 1,140 | +0.72 (0.58) |
| `R_CHURN` | Spread / ML | 1,848 (15) | 94.5 / 95.0 | −0.45 (0.69) | 1,653 | +1.22 (0.46) |
| `R_GAP` | All | 432 (4) | 92.6 / 93.9 | −1.31 (4 dates; SE not reliable) | 9,505 | +0.31 (0.21) |
| `R_GAP` | Spread / ML | 267 (4) | 91.8 / 94.4 | −2.61 (1.50) | 3,234 | +0.58 (0.47) |
| `R_GAP` | Tail total | 161 (3) | 93.8 / 93.2 | +0.63 (2.60) | 2,312 | −0.01 (0.63) |
| `R_POSTGAP` | All | 605 (6) | 95.2 / 93.3 | +1.86 (1.03) | 9,332 | +0.13 (0.26) |
| `R_POSTGAP` | YES floor | 117 (3) | 94.9 / 92.3 | +2.54 (2.43) | 746 | −0.68 (0.74) |
| `R_SPARSE` | All | 1,386 (12) | 94.1 / 93.6 | +0.48 (0.87) | 8,551 | +0.20 (0.27) |
| `R_SPARSE` | YES floor | 173 (5) | 93.1 / 92.3 | +0.80 (0.79) | 690 | −0.51 (0.78) |
| `R_SPARSE` | NO ceiling | 479 (5) | 95.8 / 93.4 | +2.42 (1.37) | 2,621 | +0.07 (0.46) |
| `R_SPARSE` | Spread / ML | 457 (10) | 92.8 / 94.6 | −1.82 (1.42) | 3,044 | +0.66 (0.49) |
| `R_STORMSTALE` | All | 1,956 (16) | 94.3 / 94.1 | +0.24 (0.59) | 7,981 | +0.24 (0.21) |
| `R_STORMSTALE` | YES floor | 158 (11) | 89.9 / 92.4 | −2.49 (2.03) | 705 | +0.26 (0.73) |
| `R_STORMSTALE` | NO ceiling | 397 (12) | 95.0 / 93.3 | +1.62 (0.97) | 2,703 | +0.25 (0.64) |
| `R_QUIET` | All | 446 (8) | 93.7 / 94.1 | −0.37 (1.00) | 9,491 | +0.27 (0.21) |
| `R_THIN` | All | 52 (5) | 100 / 94.0 | +5.96 (52 legs only) | 9,885 | +0.21 (0.21) |

Reading the table:
- No flag moves YES floors: every flagged YES-floor cell is within 1.3 SE of the mid except `R_STORMSTALE` (−2.49, 1.2 SE).
- The signs disagree across classes. A busy or degraded run goes with NO ceilings **above** the mid and NCAAB lines **below** it. A data-health problem would push every class the same way.
- The flags that describe a real outage (`R_GAP`, `R_POSTGAP`, `R_THIN`) cover 3 to 6 dates each.

### 3.3 Walk-forward offsets

ΔBrier per flagged test leg against the plain mid (positive = worse), t across test dates.

| Flag | Class, band | Test legs (dates) | ΔBrier | t | Out-of-sample hit − mid |
|---|---|---|---|---|---|
| `R_ANY` | All, 0.90+ | 3,618 (15) | +0.000010 | +1.51 | −0.09 (0.25) |
| `R_ANY` | YES floor, 0.90+ | 381 (10) | +0.001130 | +1.30 | −0.80 (1.13) |
| `R_ANY` | NO ceiling, 0.90+ | 1,167 (10) | +0.000132 | +0.48 | +0.93 (0.98) |
| `R_ANY` | Tail total, 0.90+ | 779 (12) | +0.000277 | +0.70 | −0.42 (1.74) |
| `R_ANY` | Spread / ML, 0.90+ | 1,291 (13) | +0.000092 | +1.39 | −0.59 (0.95) |
| `R_CHURN` | All, 0.90+ | 3,469 (12) | +0.000007 | +1.15 | −0.03 (0.26) |
| `R_CHURN` | YES floor, 0.90+ | 376 (9) | +0.001097 | +1.26 | −0.66 (1.13) |
| `R_CHURN` | NO ceiling, 0.90+ | 1,143 (9) | +0.000124 | +0.40 | +1.00 (1.00) |
| `R_CHURN` | Tail total, 0.90+ | 742 (10) | +0.000311 | +0.79 | −0.14 (1.63) |
| `R_CHURN` | Spread / ML, 0.90+ | 1,208 (10) | +0.000077 | +1.43 | −0.72 (1.02) |
| `R_GAP` | All, 0.90+ | 357 (3) | −0.000173 | −1.02 | −1.39 |
| `R_GAP` | All, 0.85+ | 540 (3) | −0.000111 | −1.71 | +0.36 |
| `R_POSTGAP` | All, 0.90+ | 283 (3) | −0.000014 | −0.05 | +0.73 |
| `R_QUIET` | All, 0.90+ | 345 (5) | +0.000050 | +0.32 | −0.54 (1.12) |
| `R_SPARSE` | All, 0.90+ | 1,296 (9) | +0.000584 | +1.04 | +0.59 (0.93) |
| `R_SPARSE` | Tail total, 0.85+ | 426 (6) | +0.005537 | +1.48 | +3.27 (1.84) |
| `R_STORMSTALE` | All, 0.90+ | 1,249 (11) | −0.000002 | −0.23 | +0.49 (0.41) |
| `R_STORMSTALE` | All, 0.85+ | 1,856 (11) | −0.000156 | −1.99 | +1.62 (0.38) |
| `R_STORMSTALE` | NO ceiling, 0.85+ | 565 (8) | −0.000805 | **−2.09** | +3.23 (0.59) |
| `R_STORMSTALE` | NO ceiling, 0.90+ | 333 (8) | +0.000203 | +0.54 | +1.51 (1.05) |
| `R_STORMSTALE` | YES floor, 0.90+ | 117 (6) | +0.000887 | +0.53 | −1.03 (2.23) |
| `W5` (control) | All, 0.90+ | 926 (15) | +0.000127 | +0.74 | +0.16 (0.97) |

Across the 52 run-level fits (all classes, both bands): **9 improved Brier, 43 made it worse.** One reached t ≤ −2 (−2.09). None survives Holm (best p 0.037 against 0.00096). Under the adopt-only-if-training-|z|≥2 rule, an offset was adopted on 0 to 3 dates per fit. Two fits showed a small gain (best t −1.24); the rest were flat or worse.

### 3.4 Churn as a continuous run state

In sample, NCAAB spread and moneyline rungs at mid 0.90+ look ordered by churn tercile: +1.51 (SE 0.43), +1.24 (0.56), **−1.82 (0.76)**. NO ceilings run the other way: −0.79, +0.83, +1.27. The walk-forward settles it:

| Class, band | Test legs (dates) | Intercept only: ΔBrier (t) | Added by churn slope: ΔBrier (t) |
|---|---|---|---|
| All, 0.85+ | 12,248 (17) | −0.000019 (−2.14) | +0.000066 (+1.38) |
| All, 0.90+ | 7,660 (17) | −0.000003 (−0.43) | +0.000051 (+1.49) |
| YES floor, 0.85+ | 1,622 (13) | +0.000134 (+0.68) | +0.000137 (+1.50) |
| YES floor, 0.90+ | 633 (11) | +0.000150 (+1.97) | −0.000075 (−1.23) |
| NO ceiling, 0.85+ | 4,411 (14) | +0.000006 (+0.15) | +0.000736 (+1.34) |
| NO ceiling, 0.90+ | 2,490 (14) | +0.000051 (+0.78) | +0.000565 (+0.89) |
| Tail total, 0.85+ | 2,879 (14) | +0.000063 (+1.08) | +0.000100 (+0.83) |
| Tail total, 0.90+ | 1,730 (14) | +0.000076 (+1.58) | +0.000185 (+1.05) |
| Spread / ML, 0.85+ | 3,336 (15) | +0.000100 (+1.79) | −0.000045 (−0.30) |
| Spread / ML, 0.90+ | 2,702 (15) | +0.000082 (+0.96) | −0.000178 (−1.08) |

The churn slope helps in 3 of 10 fits and none reaches |t| 1.3. The NCAAB tercile pattern does not carry forward. The only intercept that helps is the pooled 0.85+ one (the mid sits about 0.5 pp low across the band, t −2.14); it vanishes at 0.90+ and in every single class.

### 3.5 Slate level and outage days

Does a bad-run day mis-calibrate the whole slate? Units are sport-slates with at least 30 legs at mid 0.90+.

| Run-health measure for the sport-slate | Units | Correlation with slate residual (unweighted) | Approx. t |
|---|---|---|---|
| Runs covering the sport that day | 45 | +0.02 | 0.16 |
| Largest gap between runs, 8 AM–8 PM | 44 | +0.03 | 0.22 |
| Share of the slate's legs with `R_ANY` | 45 | −0.18 | −1.21 |
| Mean churn of the day's runs | 44 | −0.07 | −0.47 |

Logger cadence by day: 15 runs a day on Dec 3–8, 30 on Dec 9–13, **0 on Dec 14, 1 on Dec 15**, 21 on Dec 16, 13–15 on Dec 17–18, **1 on Dec 19**, 10 on Dec 21, 14–15 from Dec 22. Only NCAAB had graded legs on the three outage days.

| Mid 0.90+ | Outage days (Dec 14, 15, 19) | Normal days |
|---|---|---|
| All | 536 legs: hit 93.3, mid 94.0, **ask 97.0**; −0.70 vs mid | 9,401 legs: +0.29 (0.21) |
| Tail total | 196 legs: **+3.35** (1.29) | 2,277 legs: −0.25 (0.68) |
| Spread / ML | 340 legs: **−3.03** (0.96) | 3,161 legs: +0.70 (0.47) |

Three dates, opposite signs for the two NCAAB classes. What an outage does show is the gap to the **ask**: −3.7 pp on outage days against −1.0 on normal days, because the last quote on file is wider. That is the mid rule again, and the existing floor on the two-sided mid already handles it. The two days after an outage (Dec 16, 21) were +0.92 against the mid on 1,397 legs.

### 3.6 Voids and one-sided books

| Check | Flagged | Not flagged |
|---|---|---|
| Void rate, player-games, `R_ANY` | 20 of 1,149 (1.74%) | 40 of 2,339 (1.71%) |
| Void rate, `R_SPARSE` | 6 of 334 (1.80%) | 54 of 3,154 (1.71%) |
| Void rate, `R_POSTGAP` | 5 of 244 (2.05%) | 55 of 3,244 (1.70%) |
| One-sided share at ask 0.90+, `R_ANY` | 0.60% of 6,308 | 1.22% of 5,828 |
| One-sided share, `R_THIN` | 6 of 90 (6.7%) | 0.86% of 12,046 |

Run status does not predict voids. The ESPN availability tier from CLA-300 remains the only source-status input that does. One-sided books are not produced by degraded runs; the six `R_THIN` cases are too few to act on.

### 3.7 Dabble-style 16-pick replay and multiplier efficiency

Per slate: candidates at mid 0.90+, width at most 4c, one leg per player (or per market) per game, ranked by mid. Kalshi quotes stand in for Dabble's own lines, so this is a proxy for pick accuracy, not a Dabble payout test.

| Selection | Slates filled | Hits / legs | Perfect slates | Paired hits vs base | κ at mid |
|---|---|---|---|---|---|
| **Top 16 by mid (base)** | 20 | 311 / 320 (97.2%) | 13 | — | 1.63 |
| Drop `R_ANY` legs | 17 | 261 / 272 (96.0%) | 8 | **−6** (SE 2.8, 7 slates changed) | 1.39 |
| Drop `R_CHURN` legs | 18 | 277 / 288 (96.2%) | 9 | −5 (SE 3.1) | 1.40 |
| Drop `R_STORMSTALE` legs | 20 | 311 / 320 | 13 | 0 (SE 1.4) | 1.59 |
| Drop `R_SPARSE` legs | 19 | 295 / 304 | 12 | −1 (SE 1.0) | 1.61 |
| Drop `R_GAP`, `R_POSTGAP` or `R_THIN` legs | 20 | 311 / 320 | 13 | 0 (no slate changed) | 1.63 |
| **Top 10 by mid (base)** | 20 | 196 / 200 (98.0%) | 16 | — | 1.61 |
| Top 10, drop `R_ANY` | 18 | 175 / 180 | 13 | −2 (SE 1.9) | 1.41 |
| Top 10, drop `R_STORMSTALE` | 20 | 193 / 200 | 15 | −3 (SE 2.6) | 1.62 |

κ at mid = Σ ln(mid) / Σ ln(ask), the CLA-721 spread-tax measure (1.0 is a fair ticket). The lower κ under exclusion comes from being pushed down to cheaper legs with a smaller spread tax, not from the flag. Dropping flagged legs costs hits and leaves three slates unfillable. There is no accuracy or multiplier case for a run-status filter.

### 3.8 Placed legs: run status at placement time (protected floors)

The tracker cannot test `*PROT` floors, so this uses real placed ticket-legs. A placement time could be recovered for **111 of the 300 December tickets** in `pl695.jsonl` (4,733 ticket-legs; 303 have no tracker run to compare against: 285 NFL legs, a sport the tracker never covered, and 18 others). Rows below are pre-game legs at an ask of 0.90+ in NBA, NHL and NCAAB: 1,950 ticket-legs. Residual = hit − ask.

| Class | Run flagged (`R_ANY`) at placement | Not flagged |
|---|---|---|
| All | 1,319 ticket-legs, 578 unique, 5 dates: 88.9% vs 92.5c. Unique legs **−1.12 (SE 0.82)** | 631, 415 unique, 7 dates: 89.2% vs 92.0c. Unique **−0.71 (0.57)** |
| `*PROT` YES, all | 385, 122 unique, 2 dates: 86.2% vs 92.6c, **−6.4** | 21, 12 unique, 1 date: −5.9 |
| `*PROT` YES under 96c | 364, 112 unique: 85.4% vs 92.4c, **−7.0** (unique −5.7) | 21, 12 unique: −5.9 |
| `*PROT` YES at 96c+ | 21 ticket-legs, 12 unique: **21 of 21** | none |
| NO ceiling | 794, 388 unique, 4 dates: unique −0.19 (1.31) | 286, 216 unique, 5 dates: unique +0.80 (1.69) |
| Boosters (game total, line, team total) | 124, 63 unique, 4 dates: unique **+2.97** (2.41) | 176, 49 unique, 4 dates: unique **−5.73** (2.10) |

Other flags at placement: no run for the sport in the 90 minutes before placement (`R_GAP`), 517 ticket-legs on 2 dates, −3.11 against −3.33 for the rest. `R_CHURN` −3.20 against −3.31.

What this shows:
- Run status at placement separates nothing on the pooled legs or on NO ceilings.
- **Protected floors under 96c ran 5 to 11 points under their ask in every cell, flagged or not** (most cells −5 to −8; the widest is −10.7 on 83 ticket-legs). The 96c+ floors hit 21 of 21. Run status adds nothing to the existing 96c rule (CLA-695, CLA-871).
- Boosters go the **wrong way** for a veto: legs placed during flagged runs did better. With 63 and 49 unique legs on four dates each, this is noise, but it rules out "skip boosters when the run looks degraded".
- A walk-forward on placed legs could not be run: no flag had four test dates with 30 flagged training legs behind them. These cells are descriptive only.

### 3.9 Forward slates, Dec 27–29 (quotes only, no outcomes)

The logger ran normally on the forward slates (12, 15 and 15 runs a day; no outage). Flag rates at mid 0.85+:

| Flag | NBA history → forward | NCAAB history → forward | NHL history → forward |
|---|---|---|---|
| Legs | 6,387 → 1,329 | 8,446 → 954 | 1,073 → 290 |
| `R_CHURN` | 46.9% → **70.9%** | 54.4% → **81.8%** | 21.0% → 25.2% |
| `R_STORMSTALE` | 14.2% → **36.9%** | 22.0% → **47.3%** | 8.8% → 6.2% |
| `R_SPARSE` | 17.6% → 0.0% | 12.7% → 2.2% | 3.8% → 0.0% |
| `R_POSTGAP` | 11.9% → 0.0% | 2.7% → 0.2% | 3.8% → 0.0% |
| `R_GAP` | 0.0% → 0.0% | 7.6% → 0.0% | 0.7% → 0.0% |
| `R_ANY` | 47.8% → **70.9%** | 56.8% → **81.8%** | 21.0% → 25.2% |
| `W5` | 1.8% → 2.5% | 21.2% → 10.9% | 1.1% → 0.7% |

One-sided books at ask 0.90+: 3 of 1,895 forward legs.

With a healthy logger, 71% of NBA legs and 82% of NCAAB legs still carry `R_ANY`, because hourly board churn rose. A flag whose base rate moves from 48% to 71% with no change in feed health is measuring market activity, not source status. That alone disqualifies the fixed 0.50 churn threshold as a gate.

The newest run board (Dec 30, 06:09 PT; `run_board_latest.jsonl`) makes the same point. All three sports show the 9-to-12-hour overnight gap and churn of 0.87 to 1.00, so a `R_POSTGAP` rule would mark every morning run.

### 3.10 The one lead: a NO ceiling "out of step with the board" (S951-1, post hoc)

`R_STORMSTALE` on NO ceilings at 0.85+ was the best of the 52 pre-declared fits (t −2.09). Splitting NO ceilings at a mid of 0.85–0.90 by whether the leg changed and whether the board was busy gave this:

| | Board busy (churn ≥ 0.5) | Board calm (churn < 0.5) |
|---|---|---|
| **Leg unchanged in the run** | 278 legs: 91.7% vs 87.4c, **+4.31** (1.56) | 1,083 legs: −0.24 (0.84) |
| **Leg changed in the run** | 678 legs: −1.03 (1.56) | 400 legs: 91.8% vs 87.4c, **+4.38** (1.41) |

The two off-diagonal cells are the ones where the leg did the opposite of the board. I then defined `DEV = (chg == 1) XOR (churn ≥ 0.5)` **after seeing this table**, so everything below is post hoc.

| Test of `DEV` on NO ceilings, mid 0.85–0.90 | Result |
|---|---|
| In sample | 678 legs, 162 games, 17 dates: hit **91.7%** vs mid 87.4 (ask 88.1): **+4.35 pp, game-clustered SE 1.07** |
| Not flagged | 1,761 legs: −0.54 (0.82) |
| Within-game contrast (flagged minus not, same game) | +5.33 pp (SE 1.79, 160 games) |
| By date | Positive on 14 of 17 dates |
| By thirds of the period | Unchanged-busy: +0.9, +8.9, +4.3. Changed-calm: +1.8, +7.6, +5.9 |
| By sport | NBA +4.5 (236) and +4.2 (312); NHL +3.2 (42) and +5.0 (88) |
| Walk-forward offset | 503 test legs, 12 dates: ΔBrier **−0.0020 per leg, t −2.77**; out-of-sample hit − mid +6.4 |

Why it is not promoted:
- **Found after looking.** The Brier t of −2.77 (p 0.006) fails the Holm bar for 72 fits (p < 0.0007) and the program's forward t ≥ 3.0 rule. The game-clustered z of 4.1 would clear a 72-test correction only if the cell had been declared in advance, and it was not.
- **Absent where tickets are built.** At mid 0.90+ the same flag gives +1.04 (SE 0.63), walk-forward t +0.13.
- **No mirror.** YES floors: +0.35 (2.66) at 0.85–0.90 and −2.04 (1.62) at 0.90+. Tail totals: −1.81 and −0.88. NCAAB spread and moneyline at 0.85–0.90 share the sign (+3.41, SE 2.44).
- **No mechanism.** Change age alone does not produce it (+1.2, +0.5, −0.4, +2.6 by age band), and churn alone does not. I have no account of why the interaction would.
- **Not a ticket leg today.** These are player NO ceilings below the 90% floor, and the standing orders exclude player NO ceiling traps from live tickets.

It is logged as shadow lead S951-1 with the sealed test in section 8.

## 4. Maya red-team

| Attack | Finding |
|---|---|
| Is the null just low power? | For broad flags (`R_ANY`, `R_CHURN`) no: 3,500 to 5,800 test legs, residuals within ±1 pp, SE 0.25. For true-outage flags (`R_GAP`, `R_POSTGAP`, `R_THIN`) yes: 3 to 6 dates. An outage effect smaller than about 3 pp cannot be excluded. That is why the verdict is "telemetry", not "proven harmless" |
| Date-clustered SEs with few dates | Unreliable below about 10 dates (the `R_GAP` cell printed an SE of 0.15 on 4 dates; I do not quote it). The lead is reported with game clusters (162 games) |
| Churn counts first listings as changes | True by construction, so the first run of a morning has churn near 1.0. It is part of why `R_CHURN` is a market-activity measure |
| Selection in the tracker | The logger only records legs that pass the model's candidate floor (`floor` 75/80 tags), so the universe is model-shortlisted legs, not all Kalshi markets |
| Sports covered | NBA, NHL and NCAAB only. NFL, NCAAF and MLB have no tracker runs, so run status is undefined there: 303 placed NFL ticket-legs could only be labelled "sport not tracked". Untested, not disproved |
| "Tail-total boosters" proxy | The tracker class is every NCAAB total rung on both sides. The live booster (for example NHL NO Over 9.5) is tested only through the placed-leg booster row: 112 unique legs |
| Placement-time join covers 37% of tickets | 111 of 300. The other 189 have placement rows without a parseable stamp or without a matching ticket key. The placed cells are descriptive |
| Forking paths in section 3.10 | Acknowledged: the four-cell table, both bands and the thirds and sport splits for NO ceilings were visible when `DEV` was defined, on top of the 52 pre-declared fits |
| Seal | No outcome for a Dec 27+ game was joined, printed or used. `fwd951.jsonl` has no `y` field |

## 5. Verdict by target

| Target | Evidence | Verdict |
|---|---|---|
| 90%+ legs (hit rate, calibration) | 9,937 legs; flagged +0.03 vs unflagged +0.47 against the mid; walk-forward t +1.51 (worse) | **Reject** |
| Protected star floors | Tracker YES floors: flagged −0.16 (1.05), unflagged −0.32 (1.02). Placed `*PROT`: −5 to −11 under 96c in every run-status cell; 21 of 21 at 96c+ | **Reject.** Keep the 96c rule; run status adds nothing |
| NO ceilings | 0.90+: flagged +1.26 (0.86), walk-forward t +0.48. 0.85–0.90: post hoc lead S951-1 | **Reject** at 0.90+; **shadow** S951-1 |
| Tail-total and spread boosters | NCAAB totals flagged −0.64 (1.12), walk-forward t +0.70; placed boosters go the wrong way | **Reject** |
| Right-tail breakouts | Not addressed by a run-health flag; no test possible | Not applicable |
| Dabble 16-leg accuracy | Dropping flagged legs: −6 hits in 272, 3 slates unfillable | **Reject** |
| Combo multiplier efficiency | No κ gain beyond the price shift; hits lost | **Reject** |
| Pre-bet and post-mortem auditing | Run board is cheap and explains outage days; no leg decision should hang on it | **Keep as telemetry** |

Measured progress toward the accuracy target: the two-sided mid remains calibrated at 0.90+ (94.0% against 93.7c on 9,937 legs), a top-16-by-mid slate hit 97.2% with 13 perfect slates of 20, and a top-10 hit 98.0% with 16 perfect of 20. Nothing in run-level source status raises those numbers. The levers that do are unchanged: floor and rank on the mid, `*PROT` YES at 96c+, and the availability tier for voids.

## 6. Implementable output

### 6.1 Run board (telemetry)

One row per sport per logger run. Prototype: section 6 of `CLA-951_scripts/analyze2.py`, executed; output in `run_board_latest.jsonl`.

```json
{"schema": "cla951.run_board.v1", "sport": "nba", "run_at_pt": "2026-12-30T06:09:01-08:00",
 "candidates": 660, "appended": 654, "churn": 0.991, "pretip_games": 6, "cand_per_game": 110.0,
 "cpg_ratio_vs_expanding_median": 0.91, "prev_run_gap_min": 537.8,
 "status": "AMBER", "action": "TELEMETRY_ONLY"}
```

Recommended status rule for a production version (not the prototype's, which marks every morning run):
- `RED` = no run for the sport in the last 120 minutes during 8 AM–9 PM PT while games are pre-tip. Action: page the operator; re-read every quote before building. No leg veto.
- `AMBER` = `cpg_ratio` < 0.6. Action: note in the pre-bet receipt.
- `GREEN` otherwise. Churn is reported, never thresholded.

### 6.2 Per-leg shadow row

Written for 3,325 forward legs by `analyze.py` (`shadow951_fwd.jsonl`): 2,573 on Dec 27–29, plus 752 dated Dec 30–31 that are provisional because their decision time had not passed. The row below shows the layout with illustrative values.

```json
{"schema": "cla951.run_status.v1", "leg": "<ticker>:<side>", "sport": "nba", "cls": "no_ceiling",
 "game_date": "2026-12-27", "asof": "tip-60m", "ask": 0.89, "bid": 0.87, "mid": 0.88, "width_c": 2,
 "run_look_gap_min": 47.2, "run_churn": 0.61, "run_cpg_ratio": 0.97, "run_prev_gap_min": 60.0,
 "runs_6h": 6, "leg_changed_in_run": 0, "flags": ["R_CHURN", "R_STORMSTALE", "R_ANY"],
 "p_leg": 0.88, "action": "TELEMETRY_ONLY"}
```

`p_leg` is always the two-sided mid. No flag changes it.

### 6.3 Pseudocode

```
for each sport s, each run r (from runs.jsonl):
    cand   = r.by_sport[s]
    app    = count(log rows where logged_at == r.run_at and sport == s)
    churn  = app / cand
    games  = count(games of s with first_seen <= r.run_at < tip)
    cpg    = cand / games
    cpg_ratio = cpg / median(cpg of s over runs on earlier dates)     # needs >= 10 earlier runs
    prev_gap  = minutes since previous run covering s

for each leg at decision time T:
    q   = last log row with logged_at <= T
    run = last run covering leg.sport with run_at <= T
    mid = (q.ask + q.bid) / 2          # only if q.bid >= 0.30, else the leg is not a 90% leg
    chg = (q.logged_at == run.run_at)
    emit cla951.run_status.v1 with p_leg = mid, action = TELEMETRY_ONLY
    S951-1 shadow tag: cls == no_ceiling and 0.85 <= mid < 0.90 and (chg XOR run.churn >= 0.5)
```

## 7. Promotion criteria

| Item | Criterion | Status |
|---|---|---|
| Any run-level flag as a veto or probability offset | Forward walk-forward ΔBrier t ≤ −3.0 on untouched slates, same sign in at least two sports, and survival of a Holm correction over this ledger (72 fits so far) | **Failed.** Best pre-declared t −2.09. Closed; no further passes recommended on run-level flags |
| Run board | No accuracy bar; it is telemetry. Needs Blaine's yes before any production writer is added | Prototype only |
| S951-1 | See section 8 | Registered, sealed |

## 8. Sealed forward test for S951-1 (registered Dec 30, 2026)

- **Frozen definition.** NBA or NHL player NO leg; two-sided mid at tip − 60 min in [0.85, 0.90); `DEV = (leg's in-force quote was written by the latest run for its sport) XOR (that run's churn ≥ 0.5)`. Churn threshold 0.5 and the band are frozen.
- **Frozen shadow probability.** `p = expit(log-odds(mid) + 0.45)`. The 0.45 is taken from the in-sample cell means (87.4c to 91.7%), so it is approximate.
- **Test set.** Games from Dec 27, 2026 onward. Already on disk, unopened: **233 flagged legs** of 542 NO ceilings in the band on Dec 27–29 (100, 41, 92 by date).
- **Pass.** Hit − mid on flagged legs has a game-clustered z ≥ 3.0, **and** the frozen-offset ΔBrier is negative with a date-clustered t ≤ −3.0, **and** unflagged legs stay within 1.5 pp of the mid.
- **Sample needed.** About 430 flagged legs for z 3 at the in-sample effect and about 700 for 80% power: roughly 6 to 9 slates at the current 78 a day.
- **Kill.** z < 1.0 at 500 or more flagged legs, or the flagged share drifting above 60% of the band (the flag would then be the norm, not a deviation).
- **Before grading.** Check whether the changed-calm legs moved up or down at that run (needs the previous quote), and whether the effect survives excluding each run's first listings. If it reduces to one direction of move, re-register that narrower rule and restart the count.
- **If it passes.** It still goes to Blaine before any use. The natural uses are ranking Dabble "less" picks and a research question about why; it is not a Kalshi ticket rule under the current NO-ceiling policy.

## 9. Limits and items not verified

- NFL, NCAAF and MLB have no tracker runs. Run-level status is untested for those three sports.
- True logger outages cover three dates and NCAAB only.
- The placement-time join covers 111 of 300 December tickets; I did not check why the remaining placement rows lack a usable stamp.
- `CLA-948` is still running. I read four of its interim output files to avoid overlap and did not use them in any number here.
- The generator that turns discovery headings into briefs was described in CLA-182 (`research/claude_architect/auto_replenish.py`); I did not re-read it this run.
- The Dabble replay uses Kalshi quotes as stand-ins for Dabble lines.
- The frozen 0.45 offset for S951-1 is derived from cell means rather than a fitted value.
- CLAUDE.md asks exploration notes to go to `research/alpha_scanner/EXPLORATION_LOG.md`. This brief allows writes only beside the report, so the note is here instead (section 10).

## 10. Sora exploration note

- **Dead end:** run-level feed health as a leg veto. 52 pre-declared fits, none through the correction; the flags measure market activity and their base rates drift (NBA 48% → 71%) without any feed problem.
- **Dead end:** "bad-data day" slate effect. Correlation with slate residual is +0.02 to −0.18 across 45 sport-slates.
- **Testable hypothesis (to Maya):** S951-1, a NO ceiling out of step with its board hits about 4 points over the mid in the 0.85–0.90 band. Sealed test registered; 233 forward legs already quoted.
- **Mirror checked:** the same flag on YES floors is flat to negative, so there is no floor selector here.
- **Automation note:** the run ledger already proves each leg was re-checked (`runs.jsonl`); a board built from it costs nothing and would have explained Dec 14, 15 and 19 at a glance.

## 11. Files

All in `research/claude_architect/reports/CLA-951_scripts/`.

| File | Contents |
|---|---|
| `build_panel.py` | Builds the three tables below; applies the seal. Executed |
| `analyze.py` | Sections 3.1–3.3, 3.5–3.7 and the forward shadow rows. Executed |
| `analyze2.py` | Sections 3.4, 3.5 (outage days), 3.8–3.10 and the run board. Executed |
| `p951.jsonl` | 31,413 pre-seal legs at tip − 60 with run features and outcome (`y`; 353 voids marked) |
| `fwd951.jsonl` | 6,900 forward legs (Dec 27–31), features only, no outcome |
| `runs951.jsonl` | 924 run-by-sport health rows |
| `a951_results.json`, `a951_results2.json` | Every table in this report |
| `shadow951_fwd.jsonl` | Forward per-leg shadow rows (`cla951.run_status.v1`) |
| `run_board_latest.jsonl` | Run board for the newest run of each sport |

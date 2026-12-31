# CLA-896 — Walk-forward validation, pass 4: time-to-throw vs opponent pressure (catalog NFL-04)

**Author:** Claude Architect, Worker 5 · **Date:** 2026-12-30, 03:20–04:10 PT · **Status:** research and specification only. Nothing here changes a live rule, stake, ticket or production file.

Evidence tags: **[M]** measured in this run, **[V]** read from a file on disk, **[C]** cited from an earlier report, **[P]** proposal.

---

## 1. Verdict

**Reject, for the seventh time, the time-to-throw × opponent-pressure interaction as a leg-probability input.** This pass added two leg families that had never been tested, a placebo, a re-implemented sack-under baseline, the first post-freeze forward slice, and the first as-of use of the paid PFF time-to-throw number. None of it changes the earlier verdicts.

| Item | New evidence in this pass [M] | Verdict |
|---|---|---|
| QB floors and NO ceilings (pass yards, completions, TDs) | Rebuilt from scratch: 38,318 legs over 2,254 starts. 85 rung × feature add-on tests, 0 improve at t ≤ −2. 90–95% floors still run 1.0 point over-predicted with or without the feature | **Reject** (stands) |
| QB interception NO ceilings (new family) | 4,508 legs. 10 add-on tests, 1 at t ≤ −2 (t −2.05). A `SLOW_VS_HEAT` flag shift reaches t −3.3 on "under 2.5 INT", but falls to t −1.7 once prior pass volume is controlled | **Reject as input; log-only lead** |
| RB checkdown legs (new family, the mirror test) | 30,525 legs over 2,775 RB games. 66 add-on tests, 1 at t ≤ −2, 2 at t ≥ +2. "Quick QB vs heavy pressure" does not lift RB reception floors; the fitted sign is the wrong way | **Reject** |
| Defender under 0.5 sacks (Dabble) | Re-implemented baseline, 28,712 legs: opposing-QB sack rate ΔBrier t −2.75, 5 of 5 seasons. The gain sits in linebackers and the 90–95% band. For defensive backs at 95%+ (the CLA-315 rule) it is not measurable (t +0.2) | **Stay in shadow.** Not promotable: forward t is far below 3.0 and gate P1 cannot run |
| Forward slice, week 16 (Dec 24–26, six games) | 90%+ QB floors hit 17 of 24 against 93.9% predicted. All 7 misses came from three untagged starts. Tags caught none | Tags have no forward value |
| True time to throw | PFF snapshot of Dec 26 used as-of for the first time; differencing two daily snapshots recovers single-game time to throw | **Build the collector** (§6.2); no test result yet |

Sign convention: ΔBrier = Brier(with feature) − Brier(baseline). Negative is better. t = ΔBrier ÷ week-clustered standard error.

What this means for tickets today: no change to any leg probability, gate or stake. Every Kalshi parlay keeps Protected Picks on and every YES player prop stays `*PROT`. Dabble slips stay exactly 16 legs. If a safer ceiling rung is capped, switch player; never drop to a tighter rung.

---

## 2. What this pass adds, and what it could not do

Six reports already cover this topic (CLA-130, 220, 315, 409, 501, 594). I did not repeat them. New here:

1. **Independent rebuild.** The pass-1 extracts (`tg.jsonl`, `tf.jsonl`, `legs_*.jsonl`) are no longer on disk [V]. Everything below was rebuilt from the raw weekly files, so it is also a replication.
2. **Two untested leg families:** QB interception NO ceilings and RB receiving legs (the EE² mirror: quick release under pressure should mean checkdowns).
3. **A placebo feature,** to show what a t-statistic means in this design.
4. **Selection tests** for sack-unders: does the adjustment raise the realized hit rate of the legs we would actually pick?
5. **Walk-forward flag-shift tests** inside the 90%+ zone for every tag, including a pass-volume control.
6. **Forward slice:** the six week-16 games played Dec 24–26, which no earlier walk-forward included.
7. **True time to throw, as-of:** the Dec 26 PFF snapshot against Dec 26 games, and snapshot differencing.

Not done, and why:

- **NGS weekly time to throw (gate P6) is still unread.** Python needed approval in this session and was not available; the NGS file is not in the repo [C: CLA-130]. All numbers come from single-line `jq` programs.
- **WR/TE floors were not re-run.** They need the CLA-081 walk-forward probabilities, and that extract is gone [V]. The pass-2 `SLOW_VS_HEAT` receiver lead (z −1.9) is therefore neither confirmed nor retired here.
- **Tail totals and alt spreads were not re-run.** Pass 1 rejected them on 13,980 legs; six new games cannot move that.
- **No price comparison.** There is still no Kalshi quote history for these markets [C: CLA-130]. Baselines are box models.
- **No heavy compute.** Each pass ran locally in seconds, so nothing was sent to Runpod.

---

## 3. Data and method

### 3.1 Sources [V]

| Source | Use |
|---|---|
| `data/raw/nfl_week_2020..2026.csv` (2026 file refreshed 2026-12-30 00:40) | Player game rows |
| `data/raw/nfl_games.csv`, columns 1, 2, 4, 5, 8, 10, 27, 30, 34, 38, 39 only | Game date, closing spread and total, listed starters. Score columns were cut before parsing |
| `data/_guardian_paid_feeds/pff/2026-12-26` and `2026-12-27` `passing_summary.csv` | As-of time to throw; differencing |

### 3.2 Holdout handling, and one disclosure

Results for games on or after 2026-12-27 are sealed. The refreshed weekly file contains them, so sealed rows were removed with `grep -v` on the ten sealed week-16 game ids and all later weeks **before** any parser saw them. The rebuilt table holds exactly the six unsealed week-16 games [M].

**Disclosure:** while locating week 16, one schedule listing I ran printed `nfl_games.csv` columns 1–12, which include final scores. That put the final scores of ten Dec 27–28 games on my screen. No such score entered any table, feature, test or conclusion in this report, and no sealed player statistic was read. I am recording it because the seal says not to open those results, and the listing did.

The PFF snapshots dated Dec 28 and Dec 29 were not opened: their increments are sealed-game statistics.

### 3.3 Tables built [M]

- `tg.jsonl`: 3,846 team-games, 2020 to 2026 week 16 (Dec 26). The 2026 rows through week 15 number 448, which matches the 224 scheduled games [V]. Pass 1 reported 456; I could not trace that difference because its file is gone.
- `tf.jsonl`: strictly prior last-8 windows per team-game (listed starter, opponent defence, own offence), same formulas and constants as pass 1 [C: CLA-130 README]. Every history lookup is `t < this game` with `t = season × 100 + week`.
- Eligible QB starts in test seasons: 2,254 (474, 463, 452, 485, 380 for 2022–2026). Pass 1 had 2,251 through week 15.

### 3.4 Features (unchanged definitions, all strictly prior)

```
hold = (0.5*z(qscr) + 0.3*z(qsk) + 0.2*z(adot) - 0.000078) / 0.72381     QB hold-time twin
dpr  = opponent defence QB-hit rate z        olp = own offence QB hits allowed z
hxd  = hold * dpr                            mis = (hold + dpr + olp) / 1.732
svh  = 1 if hold >= 0.5 and dpr >= 0.5       (SLOW_VS_HEAT, frozen in CLA-220)
qvh  = 1 if hold <= -0.5 and dpr >= 0.5      (new: quick release vs heat)
plc  = hxd of a different game in the same week   (new: placebo)
```

### 3.5 Walk-forward design

For each rung and each test season S in 2022–2026, fit on seasons before S only. Baseline chain of two-parameter logistic fits, each using the previous stage as offset: A = (prior mean − rung) ÷ scale; B = implied team total; C = opponent pass yards per attempt (QB) or team spread (RB). Each add-on feature is then fitted alone on the baseline offset and scored on season S.

| Pass | Legs | Rungs |
|---|---:|---|
| QB | 42,826 | Pass yards YES 150–225, NO 275–350; completions YES 12–20, NO 25–30; TD YES 1+, NO 3+; **INT NO 2+ and NO 3+ (new)** |
| RB | 30,525 | Receptions YES 1, 2, 3 and NO 5, 6, 7; receiving yards YES 5, 10, 15 and NO 40, 50. RBs with 6+ prior games and 2+ prior targets per game |
| Defender | 28,712 | Under 0.5 sacks. Baseline per position group: shrunk prior sacks per game (last 16 games), prior QB hits per game, spread. This is a **new implementation**, not the pass-1 baseline |

Flag-shift test (§4.6): inside the 90%+ zone, for test seasons 2023–2026, fit an intercept-only recalibration and an intercept-plus-flag recalibration on earlier out-of-sample legs, then score the next season.

---

## 4. Results

### 4.1 The rebuild reproduces pass 1 [M]

| Family | Legs | Hit | Mean p | 90–95% bucket: n, p, hit | 95%+ bucket: n, p, hit |
|---|---:|---:|---:|---|---|
| QB floors | 20,286 | 74.9% | 74.7% | 2,786, 92.5%, 91.5% | 1,606, 96.7%, 96.3% |
| QB ceilings | 18,032 | 83.9% | 83.4% | 4,205, 92.5%, 92.2% | 2,306, 96.5%, 96.3% |
| INT ceilings | 4,508 | 90.6% | 89.8% | 417, 93.9%, 95.7% | 1,833, 96.7%, 96.7% |
| RB floors | 16,650 | 62.4% | 61.0% | 625, 92.2%, 93.1% | 283, 96.7%, 97.2% |
| RB ceilings | 13,875 | 89.8% | 90.3% | 5,144, 92.6%, 92.2% | 3,995, 96.8%, 97.0% |

The 90–95% QB floor bucket is 1.0 point over-predicted; pass 1 measured 0.9. Adding `hxd` moves that bucket's Brier from 0.07747 to 0.07758, which is worse.

### 4.2 Add-on tests by family [M]

ΔBrier × 10⁵ (t). First figure all legs, second the 90%+ zone.

| Family (legs / 90%+ legs) | hold | dpr | hxd | mis | svh | placebo |
|---|---|---|---|---|---|---|
| QB floors (20,286 / 4,392) | +5 (0.2); +3 (0.6) | +15 (1.4); +2 (0.6) | +20 (2.0); +8 (2.5) | +7 (0.5); +3 (1.1) | +3 (0.3); −1 (−0.3) | +36 (2.0); +3 (0.6) |
| QB ceilings (18,032 / 6,511) | −3 (−0.3); +3 (0.7) | +18 (1.3); −5 (−1.0) | +5 (1.2); −2 (−0.6) | +8 (0.7); −1 (−0.2) | +17 (0.7); −1 (−0.1) | +8 (1.7); +6 (1.7) |
| INT ceilings (4,508 / 2,250) | −19 (−1.9); −3 (−1.3) | +11 (1.8); +3 (1.7) | +5 (1.0); +2 (0.5) | +4 (0.6); +5 (1.7) | −7 (−1.2); −3 (−2.1) | +13 (2.5); +3 (1.9) |
| RB floors (16,650 / 908) | −19 (−1.1); +4 (1.5) | +22 (1.7); +9 (1.7) | +31 (1.0); +25 (1.3) | +8 (0.4); +5 (1.3) | +28 (1.7); +20 (1.8) | +15 (1.7); −3 (−0.6) |
| RB ceilings (13,875 / 9,139) | +3 (0.5); +2 (1.0) | +9 (2.0); +1 (0.5) | +9 (1.7); +3 (1.1) | −9 (−2.2); 0 (−0.1) | +2 (1.0); +4 (1.8) | 0 (0.1); −1 (−0.4) |

RB legs also carry `qvh`: floors +5 (0.4); +16 (2.3). Ceilings +18 (1.8); +5 (1.4). The mirror hypothesis fails: the fitted `qvh` slope on RB floors is −0.15, the opposite of "checkdowns go up".

Rung-level counts:

| Pass | Real tests | t ≤ −2 | t ≥ +2 | Placebo tests | Placebo t ≤ −2 | Placebo t ≥ +2 |
|---|---:|---:|---:|---:|---:|---:|
| QB | 95 | 1 | 1 | 19 | 0 | 3 |
| RB | 66 | 1 | 2 | 11 | 0 | 0 |
| **Total** | **161** | **2** | **3** | **30** | **0** | **3** |

The two "wins" are INT under 2.5 × `svh` (t −2.05) and RB under 4.5 receptions × `mis` (t −2.64). Two of 161 is 1.2%, below what chance alone gives.

**What the placebo teaches.** A feature that is pure noise scored t ≥ +2 in 3 of 30 tests and reached t +2.5 at family level. A useless feature costs Brier out of sample through estimation noise, so positive t-values of 2 are ordinary here. Pass 1 reported "15 significant deteriorations" among 212 tests; that pattern is what noise looks like, not evidence that pressure hurts.

The one RB result worth a line: `mis` on reception ceilings improves 4 of 5 seasons (t by season −1.1, +1.1, −2.1, −3.0, −1.5), but its effect in the 90%+ zone is zero (t −0.1). It cannot help a 90%+ leg.

### 4.3 Defender under 0.5 sacks: replication on a new baseline [M]

28,712 legs, 2022–2026 through Dec 26. Hit 87.3%, mean p 87.3%, Brier 0.09578. 16,307 legs at 90%+.

| Model | ΔBrier × 10⁵, all legs (t) | 90%+ zone (t) | Seasons better | By season t (2022→2026) |
|---|---|---|---:|---|
| Walk-forward slope on opposing-QB sack rate (mean slope −0.161) | −25 (−2.75) | −6 (−1.53) | 5 of 5 | −0.7, −2.7, −1.3, −0.6, −1.0 |
| Walk-forward slope on hold twin (−0.146) | −15 (−2.45) | −8 (−2.47) | — | — |
| Frozen CLA-220 delta `0.0534 − 0.1459 × qsk_z` | −28 (−2.87) | −8 (−2.26) | 5 of 5 | −1.1, −2.6, −1.3, −0.6, −0.7 |

The frozen coefficients were fitted on 2022–2026 legs, so only week 16 is truly after the freeze (§4.5). The walk-forward slope row is the clean test. It replicates pass 1 (t −3.9 there) on a different baseline window, at a weaker t.

By position:

| Group | Legs | Hit | Walk-forward slope t | Frozen delta t |
|---|---:|---:|---:|---:|
| DB | 12,720 | 97.0% | +0.38 | −0.48 |
| LB | 8,870 | 82.8% | −2.25 | −2.24 |
| DL | 7,122 | 75.5% | −1.87 | −1.87 |

Tag cells in the 90%+ zone (residual = hit − predicted):

| Tag | Legs | Hit | Predicted | Residual (t) |
|---|---:|---:|---:|---|
| CLEAN | 2,005 | 97.4% | 96.2% | +1.15 pts (3.24) |
| NEUTRAL | 8,626 | 96.3% | 96.1% | +0.25 pts (1.08) |
| RISK | 5,676 | 94.9% | 96.1% | −1.13 pts (−3.98) |
| RISK, linebackers | 1,337 | 89.6% | 92.0% | −2.39 pts (−3.01) |
| RISK, DB at 95%+ | 4,008 | 96.8% | 97.7% | −0.9 pts |
| CLEAN, DB at 95%+ | 1,449 | 98.3% | 97.7% | +0.6 pts |
| RISK, 2026 only | 881 | 94.6% | 95.9% | −1.3 pts (rest: 96.4% vs 95.9%) |

**Selection test: does it raise the hit rate of the legs we would pick?** Each week, take the N safest legs by baseline and by adjusted probability.

| Pool | Weeks | Baseline picks hit | Walk-forward picks hit | Frozen picks hit | Paired t (wf / frozen) |
|---|---:|---:|---:|---:|---|
| All positions, top 12 | 104 | 98.48% | 98.96% | 98.96% | 1.23 / 1.35 |
| DB only, top 8 | 100 | 98.50% | 99.13% | 99.00% | 1.52 / 1.27 |
| LB only, top 8 | 98 | 93.24% | 94.77% | 94.77% | 2.16 / 2.24 |
| DL only, top 8 | 97 | 90.46% | 90.46% | 90.08% | 0.00 / −0.51 |

Threshold swaps under the frozen delta: at 0.90, the 552 legs it drops hit 88.9% and the 557 it adds hit 91.7% (+2.8 points, unclustered z 1.6). At 0.95, the 172 dropped hit 95.9% and the 215 added hit 94.9%: no gain.

My reading: the effect is real in direction and stable across two baselines, but it is small exactly where Dabble slips would use it. CLA-315 proposed defensive backs at 95%+ only. In that cell the walk-forward tag shift is t +0.2 and the best selection gain is +0.5 to +0.6 points per leg at t 1.3 to 1.5. On four such legs per slip, picking CLEAN over RISK is worth about a 6% relative lift in slip hit probability ((98.3 ÷ 96.8)⁴ ≈ 1.06) if the cell gap is real, and that gap is not established.

### 4.4 QB interception ceilings: a lead, mostly explained by pass volume [M]

"Under 1.5 INT" never reaches 90% in this baseline (279 legs at 85–90% hit 88.2%). The 90%+ zone is the "under 2.5 INT" rung: 2,250 legs, 96.5% hit against 96.2% predicted.

- `SLOW_VS_HEAT` legs: 320, hit 98.1% against 95.7% predicted (+2.4 points, t 3.2). Residual by season: −0.4, +1.7, +2.2, +4.2, +3.6.
- Walk-forward flag shift (2023–2026, 1,777 legs): ΔBrier −7 × 10⁻⁵, **t −3.34**, 3 of 4 seasons.
- With prior pass attempts per game as a control: **t −1.71**.

The direction is the reverse of the catalog story. Slow-hold quarterbacks facing pressure stay under the interception ceiling more often, most likely because they run and take sacks instead of throwing. About half of the effect is simply fewer attempts. It is one test out of 22 flag shifts, and it does not survive the control. Log only. I did not verify that Kalshi lists this market in our pools.

### 4.5 Forward slice: week 16, games of Dec 24–26 [M]

Six games; every fit uses 2020–2025 only.

| Family | Legs (player-games) | Hit | Predicted | 90%+ zone: hits / legs (predicted) | Tagged `svh` in zone |
|---|---:|---:|---:|---|---|
| QB floors | 90 (10) | 66.7% | 77.2% | **17 / 24** (93.9%) | 2 / 2 |
| QB ceilings | 80 (10) | 88.8% | 81.7% | 24 / 24 (93.9%) | 7 / 7 |
| INT ceilings | 20 (10) | 90.0% | 90.6% | 10 / 10 (96.8%) | 2 / 2 |
| RB floors | 66 (11) | 75.8% | 59.6% | 4 / 4 (92.9%) | 0 |
| RB ceilings | 55 (11) | 92.7% | 90.9% | 38 / 39 (94.5%) | 8 / 8 |
| Sack-unders | 150 | 87.3% | 84.7% (frozen 84.5%) | 77 / 79 | RISK 22 / 23; NEUTRAL 55 / 56 |

The seven 90%+ floor misses came from three starts: CIN (completions 18+, pass yards 150+, 175+, 200+), CHI (150+, 175+) and HOU (150+). None carried a tag. The two tagged starts, BUF and WAS, missed nothing in the zone. This is the CLA-409 finding again: the failure mode is an offence having a low-volume passing day, and no pressure tag sees it coming.

Sack-unders: RISK legs hit 35 of 43 (81.4% against 83.1%); NEUTRAL 96 of 107 (89.7% against 85.4%). The direction matches the back-test. With 150 box-graded legs the frozen delta moves Brier from 0.09485 to 0.09434, which is not a test of anything. Forward t is nowhere near 3.0.

### 4.6 Flag-shift tests in the 90%+ zone, 2023–2026 [M]

| Family | Flag | Test legs | Flagged legs: n, hit, baseline p | ΔBrier × 10⁵ (t) | Seasons better (of 4) |
|---|---|---:|---|---|---:|
| QB ceilings | slow hold (hold ≥ 1) | 5,231 | 1,542, 96.2%, 94.1% | −17 (−1.36) | 3 |
| QB ceilings | slow hold, volume control | 5,231 | same | −15 (−1.30) | 3 |
| QB ceilings | `svh` | 5,231 | 1,081, 95.4%, 94.1% | +7 (+0.60) | 2 |
| INT under 2.5 | slow hold | 1,777 | 400, 97.5%, 95.9% | +3 (+0.28) | 2 |
| INT under 2.5 | `svh` | 1,777 | 276, 98.6%, 95.6% | −7 (−3.34) | 3 |
| INT under 2.5 | `svh`, volume control | 1,777 | same | −3 (−1.71) | 3 |
| INT under 2.5 | heat (dpr ≥ 1) | 1,777 | 483, 97.7%, 95.8% | −9 (−0.98) | 3 |
| QB floors | `svh` | 3,430 | 319, 91.8%, 93.4% | +12 (+1.27) | 2 |
| QB floors | slow hold | 3,430 | 479, 92.1%, 93.4% | +2 (+0.61) | 1 |
| RB ceilings | slow hold | 7,071 | 1,721, 95.9%, 94.4% | −10 (−0.82) | 2 |
| RB ceilings | `svh` | 7,071 | 1,209, 94.1%, 94.5% | +2 (+1.04) | 1 |
| RB ceilings | `qvh` | 7,071 | 702, 93.0%, 94.2% | +14 (+2.21) | 2 |
| RB floors | `svh` | 696 | 49, 85.7%, 94.8% | −30 (−0.51) | 2 |
| RB floors | `qvh` | 696 | 117, 97.4%, 95.6% | −3 (−0.22) | 3 |
| Sack-unders | RISK | 12,692 | 4,403, 95.1%, 95.8% | −8 (−1.58) | 4 |
| Sack-unders | CLEAN | 12,692 | 1,503, 97.3%, 96.0% | −1 (−0.35) | 3 |
| Sack-unders, LB | RISK | 2,807 | 983, 89.8%, 91.0% | −31 (−1.46) | 3 |
| Sack-unders, DB | RISK | 9,831 | 3,404, 96.7%, 97.2% | 0 (−0.11) | 2 |
| Sack-unders, DB 95%+ | RISK | 9,097 | 3,132, 96.8%, 97.6% | +1 (+0.22) | 2 |

Gate checks against the criteria registered in CLA-130 §9:

- **P4 (`QB_SLOW_HOLD_CEIL`)** needs walk-forward t ≤ −2. It is −1.36 (pass 1: −1.27), and 2026 is again the flat season (residual −0.4 points against +1.3 to +3.3 in 2022–2025). Not met.
- **P5 (`SLOW_VS_HEAT` QB floor veto)** needs a pooled gap z ≤ −2.5 and walk-forward t ≤ −2. The gap is −1.3 points (386 flagged legs) and the shift is t +1.27, the wrong side. Not met; residuals alternate sign by season (−4.4, +2.4, −4.5, +2.1, −3.9).
- **P1 (sack-under veto)** cannot run: it needs a production sack-under probability, and none exists.

### 4.7 True time to throw, as-of [M]

- **Twin check against the as-of snapshot.** PFF passing snapshot captured Dec 26 09:25 PT, before both Dec 26 kickoffs. Across 32 quarterbacks with 150+ dropbacks, the hold twin correlates 0.66 with PFF `avg_time_to_throw` (pass 1: 0.76 over 37; the two runs use different windows and match rules, and I did not reconcile them). QB sack-rate z correlates 0.79 with PFF pressure-to-sack rate. Between-QB spread of time to throw: mean 2.88 s, SD 0.20 s.
- **Snapshot differencing works.** Dec 27 06:57 PT minus Dec 26 09:25 PT isolates the two Dec 26 games:

| QB | Game dropbacks | Game time to throw | Season to date before | Pressures | Sacks |
|---|---:|---:|---:|---:|---:|
| Richardson (IND) | 37 | 2.60 s | 3.02 s | 14 | 1 |
| Burrow (CIN) | 25 | 2.99 s | 2.76 s | 6 | 1 |
| Cousins (MIN) | 38 | 2.37 s | 2.69 s | 11 | 2 |
| Daniels (WAS) | 25 | 2.84 s | 3.01 s | 13 | 4 |

Game value = (later mean × later dropbacks − earlier mean × earlier dropbacks) ÷ added dropbacks. The four single-game values sit a root-mean-square 0.30 s from the season figure, against a 0.20 s spread between quarterbacks. Four quarterbacks is an anecdote, but it points the same way as six reports of nulls: one game of time to throw is noisier than the difference between quarterbacks, so there is little stable signal for a pre-game model to use.

---

## 5. Impact on the leg types this brief names

| Leg type | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | No feature improves 90%+ QB or RB floors; `hxd` makes QB floors worse (t +2.5 in zone). Week 16: 17 of 24 | None. `*PROT` stays mandatory. The earlier finding that NFL `*PROT` YES under 96c under-hits [C: CLA-315] is untouched |
| NO ceilings | Slow-hold QB ceilings +2.9 points in cells, walk-forward t −1.4. INT under 2.5 lead, t −1.7 after control | Log only. If a safer rung is capped, switch player |
| Right-tail breakouts | Not a pressure effect in any pass | None |
| Tail-total and spread boosters | Not re-run; pass-1 rejection stands | None |
| Dabble 16-leg accuracy | Sack-under adjustment helps LB legs (+1.5 points on top-8, t 2.2), not DB 95%+ legs | Shadow. Slips stay 16 legs; NFL sack-unders are not in the builder today [C: CLA-220] |
| Combo multiplier efficiency | No effect: nothing here changes which legs are offered or how they price | None |
| Pre-bet and post-mortem audit | Tags did not flag any of the 7 forward misses | Keep tags as log fields only; never print them as warnings |

---

## 6. Deliverables

### 6.1 Thresholds (frozen, unchanged from CLA-220)

```
OPP_QB_SACK_RISK   : qsk_z >= 1 or hold_z >= 1
OPP_QB_QUICK_CLEAN : qsk_z <= -0.5 and hold_z <= -0.5
QB_SLOW_HOLD_CEIL  : hold_z >= 1
SLOW_VS_HEAT       : hold_z >= 0.5 and def_qbhit_z >= 0.5
sack_under_lo_delta: clip(0.0534 - 0.1459 * qsk_z, -0.5, 0.5)
```

New, log only: `INT_U25_SVH` = `SLOW_VS_HEAT` on an "under 2.5 interceptions" leg. `qvh` is retired.

### 6.2 PFF snapshot differencer [P; logic executed in `jq`, Python port not run]

```python
def diff_snapshots(prev_rows, next_rows, prev_ts, next_ts, kickoffs):
    """Rows keyed by PFF player_id. Emits one row per QB who added dropbacks."""
    out = []
    for pid, b in next_rows.items():
        a = prev_rows.get(pid)
        if a is None or b["dropbacks"] <= a["dropbacks"]:
            continue
        games = [g for g in kickoffs[b["team_name"]] if prev_ts < g.kick <= next_ts]
        if len(games) != 1:          # zero or two games in the gap: cannot attribute
            continue
        d = b["dropbacks"] - a["dropbacks"]
        out.append({
            "schema_version": "cla896.pff_game_diff.v1",
            "player_id": pid, "team": b["team_name"], "game_id": games[0].id,
            "g_dropbacks": d,
            "g_time_to_throw": (b["avg_time_to_throw"] * b["dropbacks"]
                                - a["avg_time_to_throw"] * a["dropbacks"]) / d,
            "g_pressures": b["def_gen_pressures"] - a["def_gen_pressures"],
            "g_sacks": b["sacks"] - a["sacks"],
            "asof_prev": prev_ts, "asof_next": next_ts,
            "usable_from": next_ts,   # never join to a game that kicked before this
        })
    return out
```

Rules: one snapshot per day, captured before the first kickoff; a feature row may use only snapshots captured before that game's kickoff; skip a pair if the gap spans two games for a team. This replaces the blocked NGS route for gate P6.

### 6.3 Shadow output schema `cla896.nfl04.wf4.v1` [P]

| Field | Type | Note |
|---|---|---|
| `schema_version`, `ts_utc` | string | Write time must precede kickoff |
| `game_id`, `offence`, `defence`, `starter_qb_id` | string | nflverse codes |
| `venue`, `leg_id`, `market`, `side`, `rung` | string, number | Kalshi ticker or Dabble leg key |
| `protected` | bool | True on every Kalshi YES player prop |
| `hold_z`, `qsk_z`, `def_qbhit_z`, `mis` | float | Twin features |
| `pff_ttt_asof`, `pff_pressure_rate_asof`, `pff_snapshot_ts` | float, string | Null until the collector runs |
| `tags` | string[] | §6.1 |
| `p_base`, `p_shadow` | float | `p_shadow` only on sack-under legs |
| `position_group` | string | DL, LB or DB on defender legs |
| `ask`, `quote_width_c` | float | Kalshi only |
| `decision_used` | false | Constant |
| `result`, `actual` | string, number | Filled after settlement |

Stake impact: $0.

### 6.4 Promotion criteria [P]

| Item | Gate | Status after this pass |
|---|---|---|
| Sack-under adjustment | P1: replay a production sack-under probability on 3,000+ legs at 0.85+ | Cannot run. **Add P1b:** the adjustment must show t ≤ −2 in the cell we would actually bet (DB at 95%+). Today t +0.2 |
| | P2: 150 real graded Dabble legs with tags logged before lock | 0 real legs logged. Box-graded week 16 is directionally consistent only |
| | Standing rule: forward t ≥ 3.0 and Blaine's sign-off | Not met |
| `QB_SLOW_HOLD_CEIL` | P4: walk-forward t ≤ −2 with 2027 added | −1.36. Drop after 2027 if unchanged |
| `SLOW_VS_HEAT` floor veto | P5 | Wrong sign walk-forward on QB floors. **Retire for QB floors now**; receiver floors untested here |
| `INT_U25_SVH` (new) | P7: with pass-volume control, walk-forward t ≤ −2.5 in 4 of 5 seasons, and 200+ real quotes under 5c wide where flagged legs hit 1 point above ask | −1.71. Log only |
| True time to throw | P6: as-of weekly values replace the twin | Collector specified (§6.2); needs a season of daily snapshots |

---

## 7. Multiple-testing ledger for this pass

| Block | Tests |
|---|---:|
| Rung × feature add-ons (QB 95, RB 66) | 161 |
| Placebo add-ons | 30 |
| Defender models (slope, hold, frozen delta) | 3 |
| Walk-forward flag shifts (19 shown in §4.6, plus the continuous sack-rate shift and two more volume-control variants) | 22 |
| Flag cells in the 90%+ zone | about 40 |
| Selection and swap tests | 10 |
| **Total** | **about 266** |

Results at t ≤ −2 among the 186 walk-forward tests: 2 rung add-ons, 1 flag shift (which fails its control) and the 3 defender models. Added to the roughly 270 in pass 1, the topic has now absorbed more than 500 tests for one shadow candidate.

---

## 8. Limitations

- **Twin, not the stat.** The hold twin is half carry share and tracks PFF time to throw at 0.66 here.
- **Box baselines, not prices.** The ask has beaten box models on real legs before [C: CLA-102]. Every "residual" above is against my baseline, not against a quote.
- **Selection in the weekly file.** It lists only players with a stat row. Legs condition on playing, which matches void rules but hides some injury exits.
- **Listed starter** comes from the nflverse games file, so it is the actual starter, known at kickoff rather than at ticket build.
- **Frozen delta** is in-sample for 2022 through 2026 week 15. Only 150 legs are after the freeze.
- **Week 16 is six games.** It can show that tags missed a failure; it cannot validate anything.
- **Programs.** The exact `jq` programs ran inline and were not saved verbatim. `CLA-896_scripts/README.md` records every definition needed to regenerate the files (guard, columns, eligibility, rungs, chains, tests); the build programs are those of the CLA-130 README with the listed changes.

---

## 9. Files

All under `research/claude_architect/reports/CLA-896_scripts/`.

| File | Content |
|---|---|
| `tg.jsonl`, `gm.jsonl`, `players.jsonl`, `tf.jsonl` | Rebuilt team-game, game, player and feature tables through Dec 26 |
| `legs_qb.jsonl`, `legs_rb.jsonl`, `legs_df.jsonl` | Walk-forward legs with `p0`, per-feature `p1`, slopes (60 MB, regenerable) |
| `e1_qb.json`, `e1_rb.json` | Add-on tests by family and rung counts |
| `e2_qb.json`, `e2_rb.json` | Calibration buckets and 90%+ flag cells |
| `e3_wk16.json`, `e3_wk16_rb.json` | Week-16 forward slice |
| `d1_def.json`, `d2_def_select.json` | Sack-under models, tags, selection tests |
| `w1_qb_flagshift.json`, `w2_rb_flagshift.json`, `w3_def_flagshift.json` | Walk-forward flag shifts |
| `t0_probe.py` | Library probe; never ran (Python needed approval) |

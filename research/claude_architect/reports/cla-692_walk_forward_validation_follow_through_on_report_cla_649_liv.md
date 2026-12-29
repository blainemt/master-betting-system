# CLA-692: Walk-forward validation of CLA-649 "Source status this run" (pass 2)

*Claude Architect, Worker 6. Dec 28, 2026, 07:20–07:45 PT. Research and prototype only: no bets, RFQs, daemon restarts, production edits, git operations or SQLite reads. Every outcome used is from a game on or before Dec 26, 2026. The Dec 27+ holdout was not opened. All numbers come from inline `jq` over earlier briefs' saved extracts, because `python3` was refused in this runner. Programs and outputs are in `CLA-692_scripts/`.*

## Executive summary

CLA-649 specified a six-gate per-leg source-status record (`cla649.source_status.v1`). It measured the pool clock, phase-key and sharp-provenance defects, but its outcome evidence was one slate (65 graded Dec 26 legs). No pass-1 follow-through exists on disk. This pass runs the first chronological walk-forward of the gates that can be tested on history. It uses 12,576 tracked Kalshi legs at an ask of 0.90–0.99 (Dec 3–26, 22 slates) and 1,921 unique placed legs at an ask of 0.90+ (Dec 1–25).

| Gate (CLA-649 §4.3) | Walk-forward result (expanding window, tests Dec 10–26) | Verdict |
|---|---|---|
| **G3 quote shape** (width > 5¢ or bid < 30¢) | Adopted on 13 of 15 test dates. Flagged legs ran **−8.7 pp vs ask beyond passed legs, forward t −3.6** (337 dropped). Holds after Holm correction across 43 looks. Fixed rule: −7.9 pp, t −4.8. Biggest on NO ceilings (t −3.7) and YES floors (−12 pp, t −2.3). | **PROMOTE-CANDIDATE**, in a sharper form (next row) |
| G3, recast as "floor and rank on the two-sided mid" | Equal-count replay: **hit 0.934 → 0.939 (+0.6 pp, date-paired SE 0.3, better on 15 of 22 dates)**. 10-leg ln(hit/ask) −0.199 → −0.120, about **+8% more expected ticket wins** at the same leg prices. ECE 0.014 by ask → 0.004 by mid. Dabble-style 16-pick: **296 vs 288 of 304 legs; 12 vs 7 perfect slates of 19**. | Recommended form of G3 |
| G5 drift block (refreshed − pool ask ≤ −4¢) | Never adopted (0 of 15 dates). Fixed-rule forward difference **+0.3 pp, t +0.29**: drifted legs hit at their refreshed price. | **REJECT as a BLOCK.** Re-apply the floor at the refreshed mid instead. |
| Model-file age > 6 h | Never adopted. −1.3 pp, t −1.56. | REJECT; telemetry only (agrees with CLA-182/209/272) |
| Last pre-tip quote > 3 h before tip | Adopted on 4 dates, and the adopted dates went the wrong way (+3.2 pp, t +1.23). | REJECT; telemetry |
| Single quote seen (n = 1) | Adopted on 8 dates. −1.9 pp, t −1.36. | REJECT; telemetry |
| **G1 phase** (in-game legs on pregame tickets) | Placed legs: live −4.6 pp vs ask, pregame −1.0 pp. Difference −3.4 pp, **t −1.62**. The training t never reached −2, so the gate was never adopted. PROT YES live legs: 0.805 vs 0.921 ask (n 41, 6 games). | Accuracy bar **not met**. CLA-649's compliance route (D1–D4, Blaine's sign-off, no t-stat) is unchanged. |
| **G6 `*PROT` YES under 96¢** | Placed pregame PROT YES: under 96¢ 0.859 vs ask 0.922 (n 184, 29 games). At 96¢+: **46 of 46** hit. Difference −9.0 pp, t ≈ −2.7. PROT legs exist only from Dec 15, so there is no walk-forward. | Keep as FLAG (switch players). Not re-promoted. |
| G2 availability, G4 sharp veto | Not testable. There is no historical ESPN-tier join in these extracts, and sharp prices for props are absent (CLA-649 §2.2). | Unchanged (CLA-300/370; shadow) |

**What this means for winning legs.** The only source-status signal that earns a probability-level change is quote shape. That turns out to be the known "mid is the leg probability" rule (CLA-184/274/461/637), now confirmed by walk-forward inside CLA-649's own gate frame.
- Two-sided wide books are calibrated to the mid (+1.4 pp, SE 1.2).
- One-sided books (bid < 30¢) priced at a 0.97 ask hit **52%** (121 legs). They are calibrated to their 0.53 mid, so they are not 90%+ legs at all.
- An ask floor lets both kinds through.

The other freshness gates (drift, model age, quote age, quote count) carry no forward signal once the leg is priced at its refreshed two-sided mid.

**Recommendation for Blaine** (none of this is live; it needs your yes):
1. Replace CLA-649's G3 BLOCK and G5 BLOCK with one rule: *leg probability = two-sided mid at T_refresh; apply the floor to that mid; block one-sided books.*
2. Keep G1 (phase) and the D1–D4 phase fixes on the compliance route.
3. Keep G6 as a FLAG.
4. Log drift, model age, quote lead and quote count as telemetry only.

---

## 1. What pass 2 adds

| CLA-649 left open | This pass |
|---|---|
| Gate accuracy evidence was one slate (65 legs) | 22 slates of tracked legs and 13 dates of placed legs, with chronological expanding-window adoption |
| Gate thresholds were taken from earlier briefs without an out-of-sample check | Each gate is adopted on a test date only if earlier dates show a t ≤ −2 shortfall, then scored on that date |
| No equal-count comparison | Per-date equal-count replay (§4) and a 16-pick Dabble-style replay (§5) |
| G5 drift was specified as a BLOCK with no test | Tested; rejected (§3) |
| No calibration table | 2¢ reliability bins and ECE by policy (§6) |

Not repeated here: the pool census, clock-fallback, phase-key and sharp-provenance findings (CLA-649 §2). They do not depend on outcomes.

## 2. Data and method

**Inputs (all graded on or before Dec 26):**
- `CLA-645_scripts/e645.jsonl`: 32,356 tracked Kalshi legs, Dec 3–26. Each row has the first and last pre-tip quote (ask, bid, time), the tip time, the model snapshot time, the quote count and the result. Products are NBA/NHL player props (YES and NO sides), NCAAB totals, spreads and moneylines. These are standard series, not `*PROT`.
- `CLA-641_scripts/tl_lead.jsonl`: 9,761 placed ticket-legs, Dec 1–25, with fill-to-tip lead in minutes, class and result. These were reduced to 1,921 unique legs (ticker × side × phase) at an ask of 0.90 or more.
- `CLA-685_scripts/pl685.jsonl`: placed standard-series legs with the tracker mid at fill (used only for the G3 proxy, §3.3).

**Decision time.** Tracked legs: the last pre-tip quote (`t1`), the closest analogue of the placer's T_refresh. Placed legs: the fill time.

**Classes.** FLOOR_YES = YES player props (the standard-series analogue of protected star floors). NO_CEIL = NO player props. TAIL_TOTAL_YES and TAIL_TOTAL_NO = NCAAB game totals (booster analogue). SPREAD. ML. In the placed panel, PROT_YES is split out.

**Gate features at decision time:**

| Feature | Definition |
|---|---|
| `g3` | `(ask1 − bid1) > 0.0501` or `bid1 < 0.30` |
| `g5` | `round(100·(ask1 − ask0)) ≤ −4` (ask drift since first observation, the pool-to-refresh analogue) |
| `f_age` | `(t1 − model_snapshot_time)/60 > 360` |
| `f_lead` | `(tip − t1)/60 > 180` (the last observed quote is more than 3 h before tip) |
| `f_nq` | quote count ≤ 1 |
| `live` (placed) | fill-to-tip lead < 0 |
| `p96` (placed) | PROT YES and ask < 0.96 |

**Walk-forward.** Test dates run from Dec 10 for tracked legs and Dec 8 for placed legs. For each gate × class × test date:
- Training = all earlier dates, with at least 30 flagged and 30 passed legs (10 each for the placed panel).
- Adopt the gate if the flagged-minus-passed residual (hit − ask) has t ≤ −2, with SE clustered by game.
- Score the test date: under adoption, flagged legs are dropped.

The summary reports two things:
- **Fixed:** the flagged-minus-passed difference on all test-date legs.
- **WF adopted:** the same difference on dates where the gate was adopted.

Both use game-clustered SE.

**Multiple testing.** 43 looks are recorded for the ledger: 35 gate × class walk-forward cells, 2 placed-phase contrasts, 2 equal-count contrasts, 3 Dabble contrasts and 1 placed G3 proxy. At Holm α = 0.05 the first step needs |t| > 3.25.

## 3. Gate-by-gate results

### 3.1 Fixed-rule cells, all dates (`q1_gate_cells.jsonl`, ask 0.90–0.99)

| Gate | Class | Flagged n (games) | hit | ask | hit − ask (SE) | Passed n | hit − ask | Flagged H2 (Dec 15–26) hit − ask |
|---|---|---|---|---|---|---|---|---|
| G3 | ALL | 1,152 (366) | 0.874 | 0.963 | **−0.089 (0.017)** | 11,424 | −0.008 | −0.075 (n 605) |
| G3 | FLOOR_YES | 75 (35) | 0.707 | 0.956 | **−0.249 (0.056)** | 1,201 | −0.011 | −0.158 |
| G3 | NO_CEIL | 169 (67) | 0.716 | 0.956 | **−0.240 (0.063)** | 3,963 | −0.005 | −0.167 |
| G3 | SPREAD | 446 (187) | 0.930 | 0.975 | −0.045 (0.017) | 3,258 | −0.008 | −0.075 |
| G3 | TAIL_TOTAL_NO | 243 (153) | 0.926 | 0.952 | −0.026 (0.022) | 1,424 | −0.013 | −0.024 |
| G3 | TAIL_TOTAL_YES | 219 (118) | 0.881 | 0.958 | −0.077 (0.033) | 1,418 | −0.015 | −0.020 |
| G5 | ALL | 2,642 (761) | 0.911 | 0.923 | −0.012 (0.006) | 9,934 | −0.017 | −0.001 |
| f_age | ALL | 2,931 (433) | 0.921 | 0.945 | −0.024 (0.007) | 9,645 | −0.013 | −0.022 |
| f_lead | ALL | 2,483 (715) | 0.927 | 0.954 | −0.027 (0.008) | 10,093 | −0.013 | −0.027 |
| f_nq | ALL | 1,234 (375) | 0.900 | 0.949 | −0.049 (0.016) | 11,342 | −0.012 | −0.021 |

Per-class rows for G5, f_age, f_lead and f_nq are in the file. None has a flagged-minus-passed gap with |t| ≥ 2.6.

### 3.2 Walk-forward (`q2_wf_summary.jsonl`)

| Gate | Class | Test n | Dates adopted | Fixed: Δ (t) | WF adopted: dropped n, Δ (t) | Kept-set hit (all → kept) | Brier of ask (all → kept) |
|---|---|---|---|---|---|---|---|
| **G3** | **ALL** | 8,812 | 13 / 15 | −0.079 (**−4.80**) | 337, −0.087 (**−3.60**) | 0.929 → 0.931 | 0.0658 → 0.0635 |
| G3 | FLOOR_YES | 1,084 | 9 / 12 | −0.245 (−4.23) | 45, −0.124 (−2.30) | 0.901 → 0.905 | 0.0903 → 0.0870 |
| G3 | NO_CEIL | 3,199 | 11 / 12 | −0.206 (−4.62) | 111, −0.182 (**−3.68**) | 0.927 → 0.932 | 0.0685 → 0.0634 |
| G3 | SPREAD | 2,460 | 0 / 12 | −0.048 (−2.07) | — | — | — |
| G3 | TAIL_TOTAL_YES | 1,005 | 10 / 12 | −0.039 (−1.25) | 181, −0.021 (−0.84) | 0.930 → 0.930 | 0.0644 → 0.0649 |
| G3 | TAIL_TOTAL_NO | 954 | 0 / 12 | −0.005 (−0.14) | — | — | — |
| G5 | ALL | 8,812 | 0 / 15 | **+0.003 (+0.29)** | — | — | — |
| f_age | ALL | 8,812 | 0 / 15 | −0.013 (−1.56) | — | — | — |
| f_lead | ALL | 8,812 | 4 / 15 | −0.011 (−1.28) | 68, +0.032 (+1.23) | 0.929 → 0.929 | 0.0658 → 0.0660 |
| f_nq | ALL | 8,812 | 8 / 15 | −0.030 (−2.30) | 521, −0.019 (−1.36) | 0.929 → 0.929 | 0.0658 → 0.0654 |
| f_nq | NO_CEIL | 3,199 | 8 / 12 | −0.046 (−2.56) | 412, −0.027 (−1.69) | 0.927 → 0.928 | 0.0685 → 0.0677 |

Only G3 clears the bar: walk-forward t ≤ −3, surviving Holm at m = 43, with a lower Brier on the kept set. The G3 signal is concentrated in player props (NO ceilings and YES floors). Tail totals show no reliable signal: NCAAB total books are wide often enough that wide does not mean wrong there.

### 3.3 Why G3 works, and the sharper rule

G3 legs at an ask of 0.90+, split by book shape:

| Book | n | hit | mean ask | mean mid | hit − ask | hit − mid (SE) |
|---|---|---|---|---|---|---|
| two-sided, width > 5¢ (mean 12¢) | 1,031 | 0.916 | 0.962 | 0.901 | −0.046 | **+0.014 (0.012)** |
| one-sided (bid < 30¢) | 121 | **0.521** | 0.970 | 0.526 | −0.449 | −0.005 (0.062) |

By width bucket (ask 0.90–0.99; `hit − mid` with game-clustered SE):

| Width | H1 n, hit − ask, hit − mid | H2 n, hit − ask, hit − mid |
|---|---|---|
| 1¢ | 1,735, −0.007, −0.002 | 1,866, −0.005, 0.000 |
| 2¢ | 1,838, −0.012, −0.002 | 2,087, +0.003, +0.013 |
| 3–4¢ | 2,205, −0.013, +0.004 | 1,134, −0.020, −0.004 |
| 5¢ | 404, −0.009, +0.016 | 155, −0.023, +0.002 |
| 6–8¢ | 269, −0.027, +0.006 | 336, −0.057, −0.023 (SE 0.020) |
| 9¢+ | 187, −0.049, +0.070 | 239, −0.051, +0.032 |
| one-sided | 91, −0.442, −0.005 | 30, −0.470, −0.006 |

The shortfall against the ask grows with width, while the mid stays calibrated in every bucket within about 2 SE. G3's "accuracy" effect is therefore the ask overstating the probability on wide books.

The implementable rule is **price at the two-sided mid and apply the 90% floor to the mid.** A BLOCK at > 5¢ throws away wide-book legs whose mid is still 0.90+. One-sided books stay blocked, because there the "mid" is half of a quote that does not exist.

**Placed-leg check** (`pl685`; pregame, ask 0.90–0.99, tracker quote ≤ 60 min old, unique legs). The ask premium over the tracker mid at fill is a proxy for width.

| Ask − mid at fill | n (games) | hit | ask | hit − ask (SE) |
|---|---|---|---|---|
| ≤ 0.5¢ | 230 (106) | 0.917 | 0.919 | −0.001 (0.018) |
| 1¢ | 260 (129) | 0.912 | 0.924 | −0.012 (0.018) |
| 2¢ | 79 (52) | 0.911 | 0.924 | −0.013 (0.031) |
| > 2.5¢ (≈ width > 5¢) | 24 (17) | **0.750** | 0.927 | −0.177 (0.103) |

This points the same way on placed legs, but n = 24 is descriptive only.

### 3.4 G1 phase on placed legs (`q3_placed_cells.jsonl`, `q4_placed_phase_wf.json`; unique legs, ask 0.90+)

| Class | Pregame n, hit, ask, hit − ask (SE) | Live n, hit, ask, hit − ask (SE) |
|---|---|---|
| ALL | 1,672, 0.917, 0.927, −0.010 (0.008) | 249, 0.884, 0.930, **−0.046 (0.019)** |
| PROT_YES | 230, 0.887, 0.932, −0.045 (0.026) | 41, **0.805**, 0.921, −0.117 (0.051) |
| NO_CEIL | 987, 0.930, 0.929, +0.001 (0.010) | 113, 0.876, 0.932, −0.056 (0.029) |
| YES_PROP (non-PROT) | 221, 0.905, 0.918, −0.013 | 33, 0.909, 0.928, −0.019 |
| SPREAD | 112, 0.955, 0.924, +0.031 | 19, 0.947, 0.936, +0.011 |
| TOTAL_NO | 55, 0.891, 0.917, −0.026 | 23, 0.957, 0.931, +0.025 |
| TOTAL_YES | 59, 0.814, 0.922, −0.109 | 12, 0.833, 0.919, −0.086 |

Walk-forward: the training t moved from about 0 (Dec 8–18) to −1.07, −1.21, −1.39 and −1.67 (Dec 21–25). It never reached −2, so G1 was never adopted as an accuracy gate. The fixed forward difference is −3.4 pp, t −1.62 (249 live legs, 50 games). Most live legs are from Dec 21–23 (168 of 249), so the sample is clustered.

Verdict: the accuracy case for G1 is directional (−3 to −12 pp), not t ≥ 3. G1 still belongs in production as a **compliance** gate: pregame tickets are the standing order, and CLA-649 D1–D4 showed the placer cannot currently enforce it. That route needs Blaine's sign-off, not a t-stat.

### 3.5 G6 `*PROT` YES under 96¢ (placed, pregame)

| Ask | n (games) | hit | ask | hit − ask (SE) |
|---|---|---|---|---|
| < 0.96 | 184 (29) | 0.859 | 0.922 | −0.063 (0.033) |
| ≥ 0.96 | 46 (22) | **1.000** | 0.973 | +0.027 (0.002) |

The difference is −9.0 pp (t ≈ −2.7). This matches CLA-276/296/635, and there is no walk-forward because PROT tickets start Dec 15. Keep G6 as a FLAG with the switch-player rule. `*PROT` stays mandatory on every YES prop regardless.

## 4. Equal-count policy replay (tracked legs, per date)

For each date, K = the number of legs whose two-sided mid is 0.90+. Each policy takes K legs from the 0.90–0.99 ask pool.

| Policy | Rule | Legs | hit | mean ask | mean mid | Brier (mid) | 10 × ln(hit/ask) |
|---|---|---|---|---|---|---|---|
| U (as built today) | top K by ask | 10,423 | 0.934 | 0.952 | 0.932 | 0.0596 | −0.199 |
| B (CLA-649 G3 block) | drop G3, top K by ask | 10,189* | 0.938 | 0.947 | 0.936 | 0.0574 | −0.098 |
| **C (mid floor)** | two-sided, mid ≥ 0.90 | 10,423 | **0.939** | 0.950 | 0.938 | **0.0568** | −0.120 |

\*B runs short of K on some dates because too few unflagged legs remain.

Date-paired (22 dates): **C − U = +0.6 pp (SE 0.3), better on 15 dates, worse on 6.** B − U = +0.8 pp (SE 0.3), but B buys fewer legs. H2 only: C − U = +0.5 pp.

By class, U → C hit: FLOOR_YES 0.908 → 0.925, NO_CEIL 0.924 → 0.935, TAIL_TOTAL_YES 0.919 → 0.925, SPREAD 0.954 → 0.954, TAIL_TOTAL_NO 0.934 → 0.931, ML 0.972 → 0.973.

**Combo multiplier efficiency.** At about the same leg cost (mean ask 0.950 vs 0.952), a 10-leg ticket built under C wins about e^(0.079) − 1 ≈ **8% more often** than one built under U. This is a selection effect: the price per leg is unchanged, and fewer legs are mispriced by a wide ask.

## 5. Dabble-style 16-pick replay (`q6_dabble16.json`)

There were 19 slates with 16 eligible games. One leg per game was taken, top 16. Tracked Kalshi legs stand in for the Dabble universe, so this is a proxy: Dabble lines differ.

| Policy | Hits / 304 | Perfect 16/16 slates | Slates with ≤ 14 hits | Mean mid of picks |
|---|---|---|---|---|
| U: rank by ask 0.80–0.97 | 288 | 7 | 3 | 0.947 |
| B: same, G3 dropped | 289 | 7 | 3 | 0.957 |
| **C: rank by two-sided mid 0.80–0.97** | **296** | **12** | 1 | 0.969 |

Per slate, C − U was better on 8 slates and worse on 3 (sign test one-sided p ≈ 0.11). The direction is consistent, but this is not significant on its own. Ranking by the ask under a 0.97 cap systematically buys wide books whose real probability is about 2 pp lower. Ranking by the mid fixes that. Slips stay at exactly 16 legs; the replay replaces, it does not drop.

## 6. Calibration (`q7_calibration_bins.json`, 2¢ bins, 0.90–0.99)

| Bin | U by ask: n, p, hit | U by mid: n, p, hit | B (G3 dropped) by ask: p, hit |
|---|---|---|---|
| 0.90 | 2,615, 0.905, 0.904 | 2,799, 0.908, 0.914 | 0.905, 0.905 |
| 0.92 | 2,780, 0.925, 0.910 | 2,659, 0.928, 0.925 | 0.925, 0.911 |
| 0.94 | 2,421, 0.944, 0.929 | 2,237, 0.947, 0.945 | 0.944, 0.933 |
| 0.96 | 2,099, 0.965, 0.947 | 2,255, 0.967, 0.971 | 0.965, 0.959 |
| 0.98 | 1,209, 0.980, **0.952** | 473, 0.982, 0.983 | 0.980, 0.970 |
| **ECE** | **0.014** | **0.004** | 0.008 |

H2-only ECE by mid is 0.007. The ask runs 1.5–2.8 pp high in every bin from 0.92 up, and the G3 block only halves that. The mid is calibrated throughout, which matches CLA-103's "mid calibrated, ask about 1 pp high".

## 7. Revised specification: `cla692.source_status.v2`

The record changes from v1 (CLA-649 §4.2) as follows. Everything else (G1, G2, G6, the switch-player rule, Dabble's 16-leg replacement) is unchanged.

| v1 gate | v2 | Reason |
|---|---|---|
| G3 BLOCK width > 5¢ or bid < 30¢ | `leg_p = mid` if two-sided (bid ≥ 0.30). Floor and ranking apply to `leg_p`. BLOCK only if one-sided. | §3.3, §4, §6 |
| G5 BLOCK drift ≤ −4¢ | No block. Recompute `leg_p` at T_refresh and re-apply the floor. Log `drift_c`. | §3.2 (t +0.29) |
| model age, quote lead, quote count | Telemetry fields only | §3.2 |
| G1 phase | Unchanged; compliance BLOCK at `min_to_start ≤ 2` | §3.4 |
| G6 `*PROT` < 96¢ | Unchanged FLAG | §3.5 |

Shadow row (executed over all 32,356 tracked legs → `shadow_v2_dec03_26.jsonl`):

```json
{"schema":"cla692.source_status.v2","leg":"KX…:yes","sport":"nba","cls":"FLOOR_YES","game":"…","date":"2026-12-20",
 "ask":0.96,"bid":0.88,"width_c":8,"one_sided":false,"wide":true,"mid":0.92,
 "leg_p":0.92,"floor":0.90,"floor_basis":"mid","drift_c":-2,"drift_note":null,
 "tel":{"model_age_min":410,"last_quote_lead_min":35,"n_quotes":6},
 "action":"PASS|DROP_MID_BELOW_FLOOR|BELOW_FLOOR|BLOCK_ONESIDED","y":1}
```

Shadow actions on the 12,576 legs at an ask of 0.90–0.99:

| Action | n | hit | mean ask | mean mid |
|---|---|---|---|---|
| PASS | 10,423 | 0.939 | 0.950 | 0.938 |
| DROP_MID_BELOW_FLOOR (ask ≥ 0.90, mid < 0.90) | 2,032 | 0.899 | 0.911 | 0.883 |
| BLOCK_ONESIDED | 121 | 0.521 | 0.970 | 0.526 |

Pseudocode for T_refresh in the placer. This is a proposal; production code was not touched.

```
for leg in candidate_legs:
    q = refresh_quote(leg)                       # existing refresh_leg
    if q.bid < 0.30:                 action = BLOCK_ONESIDED;  continue
    leg.p = (q.ask + q.bid) / 2                  # leg probability = two-sided mid
    if leg.p < floor:                action = DROP_MID_BELOW_FLOOR; continue
    if min_to_start(leg, now) <= 2:  action = BLOCK (G1 compliance)
    if yes_prop and not PROT:        action = BLOCK (standing order)
    elif yes_prop and q.ask < 0.96:  action = FLAG (switch player; never a tighter rung)
    log telemetry: drift_c = 100*(q.ask - pool_ask), model_age, quote_lead, n_quotes
rank remaining legs by leg.p (not ask, not model, not derived sharp)
```

A Python port of the same row function is in `CLA-692_scripts/cla692_source_status_v2.py`. It was **not executed**, because `python3` was refused in this session. The jq form above is the version that ran.

## 8. Promotion criteria and verdicts

| Item | Verdict | What is still needed before live use |
|---|---|---|
| v2 quote rule (mid floor + one-sided block) | **PROMOTE-CANDIDATE.** Walk-forward t −3.6 (Holm-surviving); equal-count +0.6 pp (15 of 22 dates); ECE 0.014 → 0.004 | Blaine's yes, then one paper slate on single contracts, then forward t ≥ 3.0 on (hit − ask) of DROP + BLOCK vs PASS once the Dec 27+ holdout is unsealed. The holdout stays untouched until then. |
| G5 drift BLOCK | **REJECT** (t +0.29; never adopted) | none; remove from v1 |
| Model-age / quote-lead / quote-count gates | **REJECT as gates**; keep as telemetry | none |
| G1 phase | Accuracy: not met (t −1.62). Compliance: unchanged from CLA-649 | Blaine's sign-off on D1–D4 plus the dry-run replay in CLA-649 §8 |
| G6 `*PROT` < 96¢ FLAG | Keep (−9.0 pp, t ≈ −2.7; 46 of 46 at 96¢+) | forward slate with ≥ 100 PROT legs under 96¢ |
| G2, G4 | Not tested here | unchanged from CLA-649 §8 |

Multiple-testing ledger entry: 43 looks (35 walk-forward cells, 2 placed-phase, 2 equal-count, 3 Dabble, 1 placed G3 proxy), plus 7 descriptive width buckets per half. Variants not tried: other width cut-offs as gates (the bucket table shows a smooth gradient with a calibrated mid, so no cut-off is needed) and drift thresholds other than −4¢.

## 9. Limitations

- Tracked legs are standard series. Protected floors are represented by standard YES props, and `*PROT` evidence comes only from the placed panel (Dec 15–25, 230 pregame legs).
- The tail-total class is NCAAB only, which is off live tickets. No NHL, NFL or MLB tail-total legs are in the tracked extract. The booster conclusion ("wide does not mean wrong on totals") is therefore NCAAB evidence.
- The decision time is the tracker's last pre-tip quote, not the placer's actual T_refresh. `f_lead` partly measures tracker coverage rather than placer behaviour.
- In the placed panel, live legs cluster on Dec 21–23. Game clustering is used, but 50 games is small.
- The Dabble replay uses Kalshi legs as a stand-in for Dabble lines.
- Walk-forward on history is chronologically out of sample but not a live forward test. Promotion still needs the forward paper slate.

## 10. Files (`research/claude_architect/reports/CLA-692_scripts/`)

| File | Rows | What |
|---|---|---|
| `a692.jsonl` | 32,356 | Tracked legs with class and gate flags (`g3`, `g5`, `age`, `lead1`, `nq`, `h`) |
| `q1_gate_cells.jsonl` | 42 | Fixed-rule cells (§3.1) |
| `wf_rows.jsonl` | 44,060 | Walk-forward test rows: gate, class, date, adopt flag, training t |
| `q2_wf_summary.jsonl` | 35 | Walk-forward summary (§3.2) |
| `pl692.jsonl` | 3,289 | Unique placed legs at an ask of 0.85–0.99 (ticker × side × phase) with class, live and p96. The ask ≥ 0.90 subset is 1,921 |
| `q3_placed_cells.jsonl`, `q4_placed_phase_wf.json` | — | §3.4–3.5 |
| `q6_dabble16.json`, `q7_calibration_bins.json` | — | §5–6 |
| `shadow_v2_dec03_26.jsonl` | 32,356 | v2 shadow output |
| `cla692_source_status_v2.py` | — | Python port (not executed) |
| `README.md` | — | The jq programs, verbatim |

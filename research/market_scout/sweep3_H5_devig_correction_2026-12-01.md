# Sweep 3 H5 correction — devig method (proportional / power / Shin)

**Written:** Tuesday, December 1, 2026, 6:28 AM PT (America/Los_Angeles)
**Author:** Kalshi Market Scout
**Prereg addendum (frozen first):** `research/market_scout/prereg_2026-12-01_sweep3_H5_devig_addendum.md`, commit `21d8e8f79`, 6:24 AM PT, before this re-run. The addendum is **post-hoc** relative to the original H5 prereg (`prereg_2026-12-01_sweep3_pinnprops_spread.md`). Nothing here promotes a taker rule or a ranking feature on this already-scored sample.
**Trigger:** Blindspots Bot, `research/blindspots/2026-12-01_sweep3-h5-devig-artifact.md`. Their numbers were re-derived independently, not copied.
**Data:** scratch copies only (`/workspace/scratch/market_scout_2026-12-01/codex_h5h6/`, `codex_h1h2/ms_extract.db`, settlement JSONs). No live DBs, no bets, no orders, no RFQs, no protected processes. Extracted 11,184 settled sides / 5,592 markets — the same H5 join as the original report. Script: `research/market_scout/sweep3_H5_devig_correction.py`. Results: `sweep3_H5_devig_correction_results.json`.

H6 is not reopened.

## Verdict

1. **Blindspots' claim holds (high confidence).** The original "gap ≥ 0 is confirmed high negative (−9.44% [−17.2, −1.0])" is a **proportional-devig** result, driven by longshot props. Independently reproduced to the reported precision: 1,029 trades / 290 events, 579 of them L2 at **−17.21%** [−28.2, −5.7]. Under **power**, the same rule is **−2.75%** [−7.6, +2.0], 721 trades / 281 events, **low** (CI includes 0). Under **Shin**, **−3.07%** [−11.5, +4.9], 534 / 256, **low**. The "high-confidence negative" label must not be read as a statement that Pinnacle value is a loser.
2. **No taker edge after fees under any method (high confidence that none is confirmed).** Every value rule is either negative, or a thin tail whose CI includes 0 or is unstable. Nothing meets the original medium/high positive-edge bar.
3. **Pinnacle gap as a leg-ranking feature is not supported on this sample.** The primary statistic is Δ = ROI(gap ≥ 0) − ROI(control gap ≤ −2¢), paired event bootstrap, 2,000 reps, seed 20261201. Power: **+2.29 pp** [−3.4, +8.1]. Shin: **+1.44 pp** [−7.6, +10.0]. Proportional: **−6.12 pp** [−14.8, +2.7]. All three CIs include 0, so the addendum confirmation rule is not met. No forward-test prereg is written.
4. **Do not drop Pinnacle as a model input because of H5.** Under power, Pinnacle fair p is close to the over-side hit rate (hit − fair **−0.28 pp**, CI includes 0). Proportional looks slightly high on average (hit − fair **−1.11 pp**, CI still includes 0) because it hands longshots too much of the prop vig. That is a devig issue, not evidence that Pinnacle is uninformative.

## H5 rules × method

ROI is after the prereg fee, $1 contract at the snapshot ask. Labels are the original high / medium / low rule applied **to that method**, not carried over from proportional. Control = gap ≤ −2¢. Gap ≤ 0 is descriptive only.

| rule | method | n trades | n events | cost | PnL | ROI | 95% CI | halves | label |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| gap ≥ 0 | proportional | 1,029 | 290 | $335.47 | −$31.66 | **−9.44%** | [−17.2, −1.0] | −8.9 / −10.0 | **high (neg)** |
| gap ≥ 0 | **power** | 721 | 281 | $445.80 | −$12.28 | **−2.75%** | [−7.6, +2.0] | −2.6 / −2.9 | **low** |
| gap ≥ 0 | **Shin** | 534 | 256 | $249.51 | −$7.67 | **−3.07%** | [−11.5, +4.9] | −1.7 / −4.6 | **low** |
| gap ≥ 2¢ | proportional | 122 | 83 | $32.53 | −$3.13 | −9.62% | [−36.0, +16.7] | −9.1 / −10.2 | low |
| gap ≥ 2¢ | power | 39 | 36 | $21.74 | +$1.26 | +5.79% | [−18.1, +28.2] | −0.8 / +12.6 | low |
| gap ≥ 2¢ | Shin | 36 | 32 | $13.56 | −$1.56 | −11.48% | [−48.1, +27.1] | −25.0 / +1.5 | low |
| gap ≥ 4¢ | proportional | 14 | 10 | $3.64 | +$0.36 | +9.75% | unstable | −12.3 / +46.6 | low |
| gap ≥ 4¢ | power | 4 | 4 | $1.85 | +$0.15 | +8.23% | unstable | +10.6 / +6.0 | low |
| gap ≥ 4¢ | Shin | 4 | 4 | $1.85 | +$0.15 | +8.23% | unstable | +10.6 / +6.0 | low |
| gap ≤ −2¢ (control) | proportional | 6,844 | 368 | $4,010.33 | −$132.92 | **−3.31%** | [−4.9, −1.6] | −3.2 / −3.4 | **high (neg)** |
| gap ≤ −2¢ (control) | power | 6,777 | 368 | $3,350.20 | −$168.88 | **−5.04%** | [−6.7, −3.4] | −5.4 / −4.6 | **high (neg)** |
| gap ≤ −2¢ (control) | Shin | 6,804 | 368 | $3,613.22 | −$163.12 | **−4.51%** | [−6.1, −2.8] | −5.2 / −3.8 | **high (neg)** |
| gap ≤ 0 (descriptive) | proportional | 10,155 | 368 | $5,524.97 | −$236.78 | −4.29% | [−4.8, −3.8] | −4.5 / −4.0 | high (neg) |
| gap ≤ 0 (descriptive) | power | 10,463 | 368 | $5,414.64 | −$256.16 | −4.73% | [−5.1, −4.3] | −4.9 / −4.6 | high (neg) |
| gap ≤ 0 (descriptive) | Shin | 10,650 | 368 | $5,610.93 | −$260.77 | −4.65% | [−5.0, −4.3] | −4.9 / −4.4 | high (neg) |

Power rows for gap ≥ 0, the control, and gap ≥ 2¢ match Blindspots' published figures exactly (n, events, ROI, CI). Shin was not in their table.

## Primary statistic: value-minus-control Δ

Δ = ROI(value) − ROI(same-method control gap ≤ −2¢). Paired event bootstrap on the union of events.

| value rule | method | Δ | 95% CI | halves | n value / n control | confirmed? |
| --- | --- | ---: | --- | --- | --- | --- |
| **gap ≥ 0 (primary)** | proportional | **−6.12 pp** | [−14.8, +2.7] | −4.7 / −7.7 | 1,029 / 6,844 | **no** (CI includes 0; point estimate favors the control) |
| **gap ≥ 0 (primary)** | power | **+2.29 pp** | [−3.4, +8.1] | +2.6 / +1.9 | 721 / 6,777 | **no** (positive, halves agree, CI includes 0) |
| **gap ≥ 0 (primary)** | Shin | **+1.44 pp** | [−7.6, +10.0] | +4.0 / −1.6 | 534 / 6,804 | **no** (CI includes 0; halves disagree) |
| gap ≥ 2¢ | proportional | −6.31 pp | [−33.6, +19.7] | +1.5 / −20.1 | 122 / 6,844 | no |
| gap ≥ 2¢ | power | +10.83 pp | [−13.5, +34.8] | +1.9 / +22.9 | 39 / 6,777 | no (thin) |
| gap ≥ 2¢ | Shin | −6.97 pp | [−44.0, +32.8] | −20.0 / +12.0 | 36 / 6,804 | no (thin) |
| gap ≥ 4¢ | all three | +13 pp range | ~[−97, +145] | unstable | 4–14 trades | no |

Under power, the value side does beat the control on the point estimate, as Blindspots said (~2.3 pp). That ordering is not distinguishable from noise on this sample. It is not a confirmed ranking feature, and it is not a taker edge (the value side itself is still −2.75% after fees).

## Overround (1.070 vs the prereg 1.02–1.06 band)

This is ordinary player-prop juice, not a unit error. Prices are American, tightly clustered, and the two-way sums sit just under 1.07.

| set | n | median | p25–p75 | share in 1.02–1.06 | share ≥ 1.07 |
| --- | ---: | ---: | --- | ---: | ---: |
| All two-way Pinnacle prop pairs | 173,520 | 1.0697 | 1.0689–1.0702 | 14.9% | 33.3% |
| Matched H5 markets | 5,592 | 1.0698 | 1.0693–1.0711 | 9.7% | 39.4% |

One-sided receipt-line groups: 125 / 173,645 (0.07%), same as the original report. The original prereg's 1.02–1.06 check was a game-line band; it does not describe these props. Juice was devigged, not ignored. The method *how* the 7% is removed is what changes the H5 value set.

## Longshot / favorite mix (this is what flips the label)

Proportional assigns the longshot too much of that ~7% vig, so a cheap-looking "gap ≥ 0" set fills up with L1/L2 sides. Power (and to a lesser degree Shin) does not.

| gap ≥ 0 set | n | L1 | L2 | mid | F1–F4 | L1+L2 share | L2 ROI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| proportional | 1,029 | 159 | **579** | 285 | 6 | **71.7%** | **−17.21%** [−28.2, −5.7] (high neg) |
| power | 721 | 7 | **60** | 305 | 349 | **9.3%** | −29.11% [−58.2, +2.4] (low, n=60) |
| Shin | 534 | 31 | 144 | 280 | 79 | 32.8% | −20.97% [−43.6, +1.7] (low) |

Exclusive gap ≥ 0 sides (qualify under one method, not the other):

- 741 sides are proportional-only vs power: 152 L1 + 519 L2 + 70 mid, ROI **−9.85%** [−21.0, +1.9] (low). These are the manufactured longshot "gaps."
- 433 sides are power-only vs proportional: 0 longshots, 90 mid + 209 F1 + 134 F2, ROI **−0.21%** [−5.6, +4.7] (low). Almost flat after fees.
- 617 proportional-only vs Shin: mostly L1/L2, ROI **−10.79%** [−23.4, +2.1] (low). 122 Shin-only sides are mid/favorite, ROI **+7.17%** [−4.1, +18.1] (low; CI includes 0).

That exclusive-set split is the mechanism. It is not a new tradable rule.

## Pinnacle calibration (over side, one row per matched market)

n = 5,592 markets / 368 events for every method (0 devig failures).

| method | Brier | mean fair | hit | hit − fair | 95% CI |
| --- | ---: | ---: | ---: | ---: | --- |
| proportional | 0.2251 | 0.4276 | 0.4165 | **−1.11 pp** | [−2.81, +0.57] |
| power | 0.2248 | 0.4193 | 0.4165 | **−0.28 pp** | [−1.98, +1.38] |
| Shin | 0.2249 | 0.4224 | 0.4165 | **−0.59 pp** | [−2.30, +1.08] |

All three CIs include 0. Power is the best calibrated. No method supports throwing Pinnacle out as a model input. If a model uses a Pinnacle prop fair p, **prefer power (or Shin) over proportional** so longshot vig is not credited as edge.

## What is retracted, and what stands

Retracted from `sweep3_codex_H5H6_2026-12-01.md` (commit `0b76bb48a`), as a statement about Pinnacle value:

- The headline "H5 sensitivity, gap ≥ 0¢ — confirmed (high) as a negative."
- The implication that the value side losing *more* than the expensive-side control means Pinnacle is not useful (that comparison was proportional-only, and even there the paired Δ CI includes 0).

What still stands:

- No confirmed **taker** edge at gap ≥ 2¢, ≥ 4¢, or ≥ 0, under any of the three methods.
- The expensive-side control loses after fees under every method (high negative). Buying Kalshi props at the pregame ask is still a loser; that is the H1 result, not a Pinnacle finding.
- H6 (wide books cost a taker more; thin-prop mid residual is hypothetical only) is unchanged.
- Mean gap vs *proportional* fair remains about −2.4¢; that description is method-specific and should not be treated as a method-free "Pinnacle edge."

## Recommended next action

- **Bet Placer / Strategy Lab:** do not buy Kalshi props just because they are at or under a devigged Pinnacle fair after fees. Do not promote a Pinnacle-gap taker rule. Do not promote Pinnacle gap as a leg-ranking feature on the strength of this sample (Δ CI includes 0).
- **Model Researcher:** keep devigged Pinnacle as a candidate model input. If it is used on props, use **power or Shin**, not proportional. H5 is not a reason to drop it.
- No new forward-test prereg is filed, because the addendum confirmation rule was not met. A later, separately frozen test on post-addendum settlements could still ask whether a power-devig gap helps *rank* already-qualified legs; that would be a new prereg, not a promotion of these numbers.

## Reproduction

```
# already extracted, mode=ro scratch DBs only:
# /workspace/scratch/market_scout_2026-12-01/h5_devig_correction/h5_matched_sides.jsonl
nice -n 19 python3 /workspace/master-betting/research/market_scout/sweep3_H5_devig_correction.py
```

Fee recomputation on the extract: 0 mismatches. Devig failures: 0 for all three methods.

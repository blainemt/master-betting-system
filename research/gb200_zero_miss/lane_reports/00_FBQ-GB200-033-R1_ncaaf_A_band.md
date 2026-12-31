# GB200-033-R1 refill 1 — A_band_situations: NCAAF (80–95% price band)

**Lane:** A_band_situations (NCAAF only) · **Refill pass:** 1 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Baseline:** prior report `GB200-033.md` scanned 336 Kalshi variants and 17 real-ticket variants. This refill tests **804 NEW variants** (grid cells + named rules; **1,140 variants considered** including the 336 prior) and red-teams the prior top AVOID/KEEP cells.
- **Data / holdout:** Kalshi NCAAF 85–95c pregame universe `kalshi_legs_85_95.csv.gz` — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**. **0 holdout rows (≥ 2026-12-28)** in either extract (Kalshi NCAAF ends 2026-11-28; real distinct cfb ends 2026-12-26, 0 holdout). **No NCAAF finding can be CONFIRMED; discovery passers are reported as INCONCLUSIVE (no holdout rows), everything else NOT CONFIRMED.**
- **Overall:** hit **87.41%** vs ask **90.06%** (**−2.65pp** vs ask) but vs mid **87.44%** (**−0.03pp vs mid**). The `hit − ask` gap is almost entirely the bid-ask spread (taker cost), not market miscalibration.
- **Red-team correction of prior report:** the prior top AVOID cells largely measure crossing cost, not probability error:
  - `width > 5c`: **−7.01pp vs ask**, but **+1.43pp vs mid** (hit 83.76% vs mid 82.33%) → pure spread cost; not a probability miss.
  - `Total`: **−3.85pp vs ask**, **−0.43pp vs mid**; `Spread`: **−1.91pp vs ask**, **+0.29pp vs mid**; `ML`: **−1.05pp vs ask**, **−0.51pp vs mid** (n.s.).
  - Real residual probability misses (negative vs both ask and mid): `Total + side=yes` **−1.79pp vs mid**; `side=yes` **−1.36pp vs mid**; `ask 0.89–0.91` **−2.00pp vs mid**; `side=yes + width>5c` **−3.43pp vs mid**; `Total + side=yes + width>5c` **−4.41pp vs mid**; `Total line ≤ 45` **−1.86pp vs mid**.
- **New variants — 804 tested: 228 pass BH q≤0.10 (233 with prior combined), 52 pass Bonferroni, 405 fold-stable, 50 pass discovery (BH+Bonferroni+3/3 folds) — all 50 are AVOID; 0 KEEP pass discovery.**
  - **Strongest new AVOID (discovery pass, 3/3 folds, INCONCLUSIVE — no holdout):** `rel_width > 15%` n=1,574 hit 82.08% vs ask 90.96% (−8.87pp; edge vs mid +2.14pp — mostly spread); `legs in game 5–10` n=3,472 hit 83.90% vs ask 90.37% (−6.47pp; **−0.96pp vs mid**); `legs in game 5–10 + Total` n=1,677 hit 82.11% vs 90.38% (−8.26pp; **−2.12pp vs mid**); `width 11–25c` n=1,626 −7.27pp; `Total at 60m quote` n=2,790 hit 84.91% vs 90.00% (−5.09pp; **−1.19pp vs mid**); `width>15% + side=yes` n=494 hit 75.51% vs 91.24% (−15.73pp; **−4.04pp vs mid**); `bid 0.50–0.70 + Total + side=yes` n=193 hit 68.39% vs 90.24% (−21.85pp; **−9.44pp vs mid**).
  - **Strongest new KEEP candidates (pass BH q≤0.10 + folds, fail Bonferroni → NOT CONFIRMED):** `game spread 8–14 + side=no` n=230 hit **96.52% vs ask 90.57% (+5.96pp; +7.41pp vs mid)**, 3/3 folds (F1 +3.28, F2 +8.13, F3 +9.19), p=0.0023, q=0.0156, Bonferroni p=1.0, LODO min edge +5.43pp across 17 dates/61 games; `Spread + 60m + width≤1c + ask 0.93–0.95` n=337 hit **97.33% vs 93.89% (+3.44pp)**, 3/3 folds, q=0.020, Bonf fail; `Spread + 60m + width≤1c` n=1,702 hit **92.01% vs 89.59% (+2.42pp)**, 3/3 folds, q=0.076, Bonf fail; `narrow≤1c + 60m + non-Total` n=2,002 hit **92.06% vs 89.66% (+2.40pp)**, 3/3 folds, q=0.053, Bonf fail.
  - **Prior KEEP red-team:** `ML | side=yes | 60m` n=160 hit **93.13% vs 90.11% (+3.02pp; +3.55pp vs mid)**, 3/3 folds, LODO positive 23/23 dates (min +2.56pp), but p=0.133 → **NOT CONFIRMED**. `Total | ask 0.93–0.95 | 16–45m` n=320 +1.70pp, 2/3 folds, p=0.191 → **NOT CONFIRMED**.
  - **Quote timing (new dimension):** at **30m**, ML n=90 hit **77.78% vs 89.44% (−11.67pp; −11.14pp vs mid)**, 3/3 folds, p=0.065 (below n=100 grid floor; red-team diagnostic); Spread 30m n=1,852 hit 85.91% vs 89.92% (−4.01pp; −2.88pp vs mid), 3/3 folds, p=0.018, q=0.071, Bonf fail → NOT CONFIRMED but consistent AVOID direction; Total 30m −1.57pp (2/3 folds, n.s.). At **60m**, Total is the clear AVOID (−5.09pp; discovery pass) while Spread/ML are near or above ask.
  - **Real distinct cfb (52 legs, 27 games, 4 dates, n too small):** hit 84.62% vs price 89.67% (−5.06pp); spread side=no n=19 hit 73.7% vs 86.9% (opposite to the Kalshi `spread 8–14 + side=no` pocket, but no `abs_spread` feature to match the rule and only 4 dates); model_p non-null n=38 hit 86.84% vs price 88.50% (−1.66pp). No confirmation.

## Candidate filters

Gap = hit − mean real ask (probability points; not ROI). Cluster = date+game. Fold stability = number of 3 chronological folds (F1 2026-08-27..10-17; F2 2026-10-20..11-07; F3 2026-11-10..11-28) with n≥15 having the same sign as discovery. Holdout n=0 for NCAAF in both extracts, so no CONFIRMED verdict exists.

| Sport | Rule (keep / avoid) | Discovery n | Discovery hit | Discovery price (ask) | Gap | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|---|---|---|
| NCAAF | **AVOID** relative width >15% (`rel_width_bin=>15%`) | 1,574 | 82.08% | 90.96% | −8.87pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** 5–10 quoted legs in game | 3,472 | 83.90% | 90.37% | −6.47pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** 5–10 quoted legs in game + Total | 1,677 | 82.11% | 90.38% | −8.26pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** width 11–25c | 1,626 | 83.52% | 90.80% | −7.27pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** Total + 60m quote | 2,790 | 84.91% | 90.00% | −5.09pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** rel width >15% + side=yes | 494 | 75.51% | 91.24% | −15.73pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** bid 0.50–0.70 + Total + side=yes | 193 | 68.39% | 90.24% | −21.85pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout; discovery pass) |
| NCAAF | **AVOID** side=yes + width>5c (prior, red-team: −3.43pp vs mid) | 752 | 78.32% | 91.02% | −12.70pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout) |
| NCAAF | **AVOID** Total + side=yes + width>5c (prior, red-team: −4.41pp vs mid) | 612 | 77.61% | 91.25% | −13.64pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (no holdout) |
| NCAAF | **AVOID** Spread + 30m quote | 1,852 | 85.91% | 89.92% | −4.01pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (p=0.018, q=0.071; fails Bonferroni) |
| NCAAF | **AVOID** ML + 30m quote (diagnostic, n<100) | 90 | 77.78% | 89.44% | −11.67pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (p=0.065, below n=100 floor) |
| NCAAF | **KEEP** game spread 8–14 + side=no | 230 | 96.52% | 90.57% | +5.96pp | 3/3 (F1 +3.28, F2 +8.13, F3 +9.19) | 0 / — / — | **NOT CONFIRMED** (q=0.016; fails Bonferroni; no holdout) |
| NCAAF | **KEEP** Spread + 60m + width≤1c + ask 0.93–0.95 | 337 | 97.33% | 93.89% | +3.44pp | 3/3 (F1 +3.91, F2 +4.33, F3 +1.58) | 0 / — / — | **NOT CONFIRMED** (q=0.020; fails Bonferroni; no holdout) |
| NCAAF | **KEEP** Spread + 60m + width≤1c | 1,702 | 92.01% | 89.59% | +2.42pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (q=0.076; fails Bonferroni; no holdout) |
| NCAAF | **KEEP** narrow≤1c + 60m + non-Total | 2,002 | 92.06% | 89.66% | +2.40pp | 3/3 | 0 / — / — | **NOT CONFIRMED** (q=0.053; fails Bonferroni; no holdout) |
| NCAAF | **KEEP** ML + side=yes + 60m (prior candidate recheck) | 160 | 93.13% | 90.11% | +3.02pp | 3/3 (F1 +0.64, F2 +7.33, F3 +4.95) | 0 / — / — | **NOT CONFIRMED** (p=0.133; fails BH/Bonferroni) |
| NCAAF | **KEEP** Total + ask 0.93–0.95 + 16–45m (prior candidate recheck) | 320 | 95.63% | 93.93% | +1.70pp | 2/3 | 0 / — / — | **NOT CONFIRMED** (p=0.191) |
| NCAAF | **KEEP** ML + 60m | 326 | 91.72% | 90.08% | +1.64pp | 2/3 | 0 / — / — | **NOT CONFIRMED** (p=0.416) |

## Practical read-out for the 80–95% band

- **Avoid (execution + calibration):** wide/relative-wide quotes (>5c or >15% of ask), 11–25c width, low-bid (0.50–0.70) side=yes quotes, Totals at the 60m quote, Totals in 5–10-leg games, side=yes on wide quotes, and any quote with ask 0.89–0.91 or Total line ≤45 (negative vs both ask and mid). These are the cells that reliably **miss more than their price** (or cost more than they are worth at ask).
- **Cautious keep candidates (not yet confirmed):** narrow (≤1–2c) Spread legs quoted at 60m, especially ask 0.93–0.95 (+3.4pp, 3/3 folds, BH-pass), and the `game spread 8–14 + side=no` pocket (+5.96pp, 3/3 folds, LODO +5.43pp, BH-pass but Bonferroni-fail). ML side=yes at 60m remains the best prior KEEP (+3.02pp, 3/3 folds, LODO positive 23/23 dates, p=0.133). None passes Bonferroni; none has holdout data.
- **Verdict rule:** no NCAAF filter is CONFIRMED. Holdout rows (≥ 2026-12-28) do not exist in the NCAAF extracts; collection is required before promoting any KEEP filter.

## Variant count and artifacts

- **Prior variants:** 336 Kalshi cells + 17 real cells (`GB200-033.md`).
- **New variants evaluated this refill:** **804** Kalshi cells/named rules (grid: singles/pairs/triples/quads over new features `time_exact`, `width_fine`, `rel_width_bin`, `bid_bin`, `month_phase`, `dow_bin`, `pos`, `game_spread_bin`, `game_total_bin`, `slate_bin`, `legs_game_bin`, plus named rules). **Total considered: 1,140.**
- **Multiple testing:** BH q=0.10 within new family (228 pass), BH combined with prior 336 (233 pass), Bonferroni α=0.05/m_new=804 (52 pass), 3-fold same-sign requirement, cluster-robust by date+game. Full ledger: `research/freebuff_runs/00_FBQ-GB200-033-R1_work/ledger_new_NCAAF.csv`; red-team table: `redteam_NCAAF_R1.csv`; summary: `summary_NCAAF_R1.json`; script: `gb200_033_r1_refill.py`. One summary line appended to `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.
- **Limitations:** single NCAAF season (2026), Kalshi 85–95c asks only (no 80–85c rows in this extract), real-ticket cfb n=52 across 4 dates, no holdout rows, and mid/bid are derived from the same extract for diagnostic use only. No raw prediction dumps were created; no databases were opened or modified.

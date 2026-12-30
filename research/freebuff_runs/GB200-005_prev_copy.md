# GB200-005 — NBA late-lead live states and live-price comparison (+ v2: 80–95% band accuracy)

**Lane:** live NBA game states (score margin, period, clock) · **Date:** 2026-12-29/30 · **v1** = 97%+ near-lock states (original run) · **v2** = 80–95% band per-leg accuracy extension (Blaine priority, Dec 29 8:37 PM PT) · **Research only — no bets, no orders, no live changes.**

## Summary

**v2 — 80–95% band extension (Blaine priority: right side of every 80%+ leg):**

- **New band_state family (715 variants, H0: leader-win ≤ 0.80, BH q=0.10):** 169 rules land in the 80–95% discovery band; 530/715 pass BH at p0=0.80 (0 Bonferroni); **73 parameterizations passed the pre-registered freeze criteria → 53 unique masks**, frozen before holdout scoring.
- **Holdout (same 12 finalized NBA games / 2 ET dates 2026-12-28..29 as v1, scored once for these band rules):** **41 CONFIRMED, 0 NOT CONFIRMED, 12 INCONCLUSIVE.** CONFIRMED rules held at holdout snapshot hit 0.855–0.950 (median 0.909) and game-level hit 0.818–0.917 (median 0.909) across 10–12 games each, with all 3 discovery folds ≥ 0.802 snapshot hit. The 12 INCONCLUSIVE are all Q2 rules (holdout game n = 7–9, below the n≥10 bar).
- **Live price in the band (real Kalshi leader ML asks only):** discovery 568 matched quotes / 72 games / **9 ET dates**, hit **0.923** vs mean ask **0.869** (+5.36pp; conservative cluster p=0.120, date-cluster binds); holdout 35 band quotes / 4 games / 1 date, hit 35/35 vs ask 0.857. **0/715 price variants passed BH in v1 (best q=0.1507) and the 3-row calibration family passes 0/3 (best q=0.114). No price EDGE/ROI is certified** — price coverage is 9 discovery dates (below the 15-date F3 gate) and 1 holdout date.
- **Wrong-side risk found (descriptive, NOT CONFIRMED):** band-priced quotes on leaders by **1–4 points** realized **0.771 vs ask 0.851** (83 quotes, 24 games, −8.0pp; cluster p_neg=0.285) — small early/mid leads priced 80–95% are the zone where the side is most often wrong, but the test does not clear BH. Margin **≥5** band quotes: 0.948 vs 0.872 (+7.6pp, p=0.055, BH q=0.127 over 18 cell variants — not passed).
- **Cell family (18 variants: 16 clock×margin cells + 2 margin aggregates, BH q=0.10):** 3 cells pass on the positive edge: `>420s × lead 12+`, `181-420s × lead 12+`, `<=180s × lead 8-11` (q=0.096); **0 cells pass on negative edge** (no confirmed avoid-cell).
- **v2 variant count: 736** (715 band_state + 3 band_calib + 18 band_cells); price columns reused from v1's already-tested `price_80_95` family (not re-tested). **Lane cumulative: 2,151 (v1) + 736 (v2) = 2,887 variants.**

**v1 — 97%+ near-lock states (original run):**

- **Question:** can NBA live in-game states (leader, margin, period, time remaining) identify 97%+ winner outcomes, and do available Kalshi live ML prices already reflect or underprice those states?
- **Discovery universe:** 16,202 non-final, non-tied NBA snapshots across 120 games and 16 ET dates (2026-12-10..2026-12-27), from `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`. One event without a final (`401910133`) was dropped; duplicate consistent finals for `401910104` were handled.
- **Holdout:** 1,878 non-final snapshots across 12 finalized NBA games on 2 ET dates (2026-12-28: 4 games; 2026-12-29: 8 games), from `research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl`. One event without a final (`401910219`) was dropped. Holdout outcomes were not used for rule selection or tuning; frozen rules were scored once.
- **Discovery live-price panel:** 10,844 raw NBA ML rows, 5,422 event/timestamp/selection pivots, 1,868 matched leader quotes across 80 games and 9 ET dates (`2026-12-16,17,18,21,22,23,25,26,27`), max derived spread 0.03, outcome mismatch 0. Price coverage is absent for `2026-12-10..15` and is only 9 dates (below the 15-date F3 gate).
- **Holdout live-price panel:** 456 raw NBA ML rows, 98 matched leader quotes across 4 games on 1 ET date (`2026-12-28`), max derived spread 0.01, outcome mismatch 0. No holdout live-price file was available for `2026-12-29`.
- **Variant count:** 2,151 logged discovery variants = 715 state-hit rules + 715 price-all edge rules + 715 price `[0.80,0.95]` edge rules + 6 price-band references. BH q=0.10 passed 227 state variants; Bonferroni passed 0 state variants and 0 price variants. No price variant passed BH q=0.10 (minimum price-family q=0.1507) or Bonferroni.
- **Frozen state candidates:** 132 state variants met the pre-set discovery criteria; 117 also passed multiple testing. After collapsing identical masks, **40 unique state rules** (NBA) were frozen and scored on holdout.
- **Holdout state verdicts (40 unique frozen masks):** **4 CONFIRMED**, **19 NOT CONFIRMED**, **17 INCONCLUSIVE**. The confirmed rules are the tight late-clock/large-lead states: `Q4 clock<=120s or <=180s` with `lead>=8` or `>=10` (all 10/10 holdout games at 100% snapshot and game-level hit; all 3 discovery folds 100% game hit).
- **Key counterexample:** on 2026-12-29, LAC (away) led IND by 7 with 2:23 left (also by 11 with 4:04 left and by 15 with 9:58 left) and lost by 2. This single game tripped many broad/early candidate rules (`Q4 clock<=180s & lead>=5`, `Q4 clock<=300s & lead>=8/10`, `Q4 clock<=420s & lead>=12`, earlier-clock `lead>=15` rules), producing NOT CONFIRMED verdicts.
- **Price signals:** 55 price-band variants (34 unique masks) met the discovery price-signal screen but **0 passed BH/Bonferroni**. They were frozen only as descriptive signals and scored once on holdout; all 34 were **PRICE INCONCLUSIVE** (holdout price matched only 2-3 games per rule, all 1.000 hit in the tiny sample). No live-price edge or ROI is certified.
- **No EDGE/ROI claims:** analysis uses real Kalshi live ML asks (leader selection, quote matched to latest state within 120s), not synthetic fair rows; no maker-fill simulation was used, so no maker-priced ROI/EDGE claims are made. Results are before fees/slippage unless noted, and edge p-values are cluster/consistency tests, not a tradeable profitability claim.

## v2 — 80–95% band per-leg accuracy (Blaine priority): method and freeze

- **Question:** for live states whose leader-side accuracy is in the 80–95% band (the legs the 4:30 AM ladder cares about), which state rules hold ≥80% out-of-time, and are the live Kalshi asks in `[0.80,0.95]` on the right side?
- **Universe:** identical to v1 — discovery 16,202 NBA snapshots / 120 games / 16 ET dates (2026-12-10..27) and 1,868 matched leader live ML quotes / 9 ET dates; holdout 1,878 snapshots / 12 games / 2 ET dates (2026-12-28..29) and 98 matched quotes / 4 games / 1 date (dec28). ET slate-date joins throughout; game-cluster and date-cluster p-values; conservative p = max(binomial, game, date).
- **Family `band_state` (715 variants):** same state grid as v1, tested at **p0 = 0.80** (H0: leader-win rate ≤ 0.80); BH q=0.10 within family, Bonferroni family alpha 0.10 also computed. Result: 530/715 BH pass, 0 Bonferroni; 169 rules have discovery hit inside [0.80,0.95]; 419 rules are >0.95 (near-lock territory, covered by v1's ≥0.97 analysis); 74 are <0.80; 53 are empty.
- **Freeze criteria (pre-registered in `band_005_discovery.py` before any v2 holdout scoring):** `disc_n>=100`, `disc_games>=20`, `disc_dates>=5`, `0.80 <= disc_hit <= 0.95`, snapshot Wilson lo ≥ 0.80, game hit ≥ 0.80, game Wilson lo ≥ 0.75, ≥2 folds with ≥5 games and fold hit ≥ 0.80, min fold hit ≥ 0.75, ≥2 folds with game hit ≥ 0.80, min fold game hit ≥ 0.75, and BH/Bonferroni pass. → **73 parameterizations → 53 unique masks** frozen.
- **Holdout verdict rule (pre-registered):** **CONFIRMED** iff `hold_game_n>=10` and `hold_hit>=0.80` and `hold_game_hit>=0.80`; **NOT CONFIRMED** iff (`hold_game_n>=10` and either hit <0.80) or (`hold_game_n>=5` and either hit <0.75); else **INCONCLUSIVE**.
- **Family `band_calib` (3 variants):** leader-quote ask sub-bands `[0.80,0.85)`, `[0.85,0.90)`, `[0.90,0.95]`; cluster p for edge > 0; BH q=0.10 within the 3.
- **Family `band_cells` (18 variants):** 16 non-overlapping clock×margin cells on band quotes + 2 margin aggregates; cluster p in both directions (edge>0 and edge<0); BH q=0.10 within the 18, each direction.
- **Price columns are reused** from v1's already-tested `price_80_95` family (same masks; 0/715 passed BH there, best q=0.1507) — not re-tested, not double-counted as new tests.
- **Holdout-use disclosure:** the band rules and criteria above were frozen before the v2 holdout run, but this report's v1 section had already scored the same 12-game holdout window and its headline outcome (IND–LAC, 2026-12-29) was known when the freeze criteria were written. The criteria are generic band thresholds, not tuned around that game. Treat all v2 holdout verdicts as a **small-sample (12-game) out-of-time check with partial prior exposure**, not a pristine blind test.

## v2 — Frozen band candidate results (53 unique masks)

`g` = game-level first-entry hit; fold columns = discovery snapshot hit F1/F2/F3; `Disc price80` = matched leader live ML quotes in `[0.80,0.95]` under the same mask (v1 family, descriptive — 0/715 passed BH); `Hold price80` = dec28 quotes only (4 games, 1 date). Holdout scored once.

| Sport | Rule | Disc n/g/hit (g) | Disc price80 n, hit/ask/edge | Fold hit F1/F2/F3 | Hold n/g/hit (g) | Hold price80 n, hit/ask | Verdict |
|---|---|---:|---|---:|---:|---|---|
| NBA | `Q4 clock<=720s & lead>=5` | 2937/108/0.947 (g 0.861) | 64, 1.000/0.894/0.106 | 0.879/0.976/0.982 | 372/12/0.874 (g 0.917) | 5, 1.000/0.910 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=720s & lead>=5` | 2953/109/0.946 (g 0.862) | 64, 1.000/0.894/0.106 | 0.880/0.976/0.981 | 372/12/0.874 (g 0.917) | 5, 1.000/0.910 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=720s & lead>=5` | 3143/108/0.944 (g 0.861) | 72, 1.000/0.891/0.109 | 0.873/0.977/0.980 | 394/12/0.881 (g 0.917) | 5, 1.000/0.910 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=900s & lead>=5` | 3855/110/0.944 (g 0.882) | 102, 0.990/0.888/0.102 | 0.866/0.982/0.980 | 500/12/0.884 (g 0.917) | 7, 1.000/0.913 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=60s & lead>=1` | 571/97/0.942 (g 0.959) | 10, 0.800/0.906/-0.106 | 0.896/0.994/0.940 | 54/12/0.944 (g 0.917) | 2, 1.000/0.925 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=1080s & lead>=5` | 4505/110/0.942 (g 0.882) | 135, 0.993/0.884/0.109 | 0.867/0.978/0.977 | 591/12/0.885 (g 0.917) | 7, 1.000/0.913 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=120s & lead>=1` | 882/103/0.940 (g 0.922) | 12, 0.833/0.910/-0.077 | 0.903/0.983/0.940 | 87/12/0.920 (g 0.917) | 2, 1.000/0.925 | **CONFIRMED** |
| NBA | `Q4 clock<=60s & lead>=1` | 545/97/0.939 (g 0.959) | 10, 0.800/0.906/-0.106 | 0.887/0.994/0.937 | 54/12/0.944 (g 0.917) | 2, 1.000/0.925 | **CONFIRMED** |
| NBA | `Q4 clock<=120s & lead>=1` | 850/103/0.938 (g 0.922) | 12, 0.833/0.910/-0.077 | 0.897/0.983/0.937 | 87/12/0.920 (g 0.917) | 2, 1.000/0.925 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=1440s & lead>=8` | 5483/106/0.936 (g 0.877) | 212, 0.967/0.883/0.083 | 0.871/0.972/0.965 | 813/12/0.902 (g 0.833) | 14, 1.000/0.870 | **CONFIRMED** |
| NBA | `Q4 clock<=300s & lead>=3` | 1506/108/0.936 (g 0.889) | 25, 0.840/0.898/-0.058 | 0.918/0.915/0.962 | 169/12/0.935 (g 0.917) | 1, 1.000/0.950 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=300s & lead>=3` | 1541/108/0.936 (g 0.889) | 25, 0.840/0.898/-0.058 | 0.921/0.915/0.958 | 169/12/0.935 (g 0.917) | 1, 1.000/0.950 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=1200s & lead>=5` | 4987/111/0.932 (g 0.847) | 159, 0.987/0.880/0.107 | 0.865/0.966/0.963 | 660/12/0.882 (g 0.833) | 7, 1.000/0.913 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=180s & lead>=1` | 1167/106/0.931 (g 0.906) | 17, 0.824/0.907/-0.084 | 0.910/0.971/0.923 | 125/12/0.936 (g 0.917) | 2, 1.000/0.925 | **CONFIRMED** |
| NBA | `Q4 clock<=180s & lead>=1` | 1132/106/0.930 (g 0.906) | 17, 0.824/0.907/-0.084 | 0.907/0.971/0.921 | 125/12/0.936 (g 0.917) | 2, 1.000/0.925 | **CONFIRMED** |
| NBA | `Q4 clock<=420s & lead>=3` | 2098/111/0.923 (g 0.856) | 45, 0.911/0.890/0.021 | 0.880/0.921/0.956 | 243/12/0.909 (g 0.917) | 3, 1.000/0.913 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=420s & lead>=3` | 2133/111/0.923 (g 0.856) | 45, 0.911/0.890/0.021 | 0.883/0.921/0.954 | 243/12/0.909 (g 0.917) | 3, 1.000/0.913 | **CONFIRMED** |
| NBA | `Q4 clock<=600s & lead>=3` | 2941/112/0.915 (g 0.857) | 65, 0.938/0.891/0.048 | 0.860/0.912/0.959 | 358/12/0.877 (g 0.917) | 4, 1.000/0.910 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=600s & lead>=3` | 2976/112/0.915 (g 0.857) | 65, 0.938/0.891/0.048 | 0.862/0.912/0.957 | 358/12/0.877 (g 0.917) | 4, 1.000/0.910 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=1080s & lead>=3` | 5161/114/0.906 (g 0.868) | 156, 0.968/0.881/0.087 | 0.841/0.912/0.951 | 630/12/0.886 (g 0.833) | 7, 1.000/0.913 | **CONFIRMED** |
| NBA | `Q3 clock<=300s & lead>=3` | 1520/106/0.895 (g 0.868) | 67, 0.985/0.871/0.114 | 0.802/0.913/0.950 | 196/12/0.929 (g 0.833) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q4 clock<=420s & lead>=1` | 2419/112/0.889 (g 0.839) | 49, 0.918/0.890/0.028 | 0.850/0.897/0.914 | 267/12/0.888 (g 0.833) | 4, 1.000/0.910 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=420s & lead>=1` | 2465/112/0.888 (g 0.839) | 49, 0.918/0.890/0.028 | 0.851/0.897/0.910 | 267/12/0.888 (g 0.833) | 4, 1.000/0.910 | **CONFIRMED** |
| NBA | `Q4 clock<=600s & lead>=1` | 3364/113/0.879 (g 0.841) | 69, 0.942/0.891/0.051 | 0.836/0.877/0.912 | 386/12/0.855 (g 0.917) | 5, 1.000/0.908 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=600s & lead>=1` | 3410/113/0.878 (g 0.841) | 69, 0.942/0.891/0.051 | 0.837/0.877/0.910 | 386/12/0.855 (g 0.917) | 5, 1.000/0.908 | **CONFIRMED** |
| NBA | `regulation sec_remaining<=1080s & lead>=1` | 5885/115/0.872 (g 0.835) | 161, 0.969/0.881/0.088 | 0.813/0.884/0.909 | 683/12/0.862 (g 0.917) | 9, 1.000/0.904 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=30s & lead>=1` | 387/92/0.948 (g 0.946) | 6, 1.000/0.922/0.078 | 0.873/0.991/0.974 | 40/11/0.950 (g 0.909) | 1, 1.000/0.900 | **CONFIRMED** |
| NBA | `Q4 clock<=30s & lead>=1` | 366/92/0.945 (g 0.946) | 6, 1.000/0.922/0.078 | 0.861/0.991/0.972 | 40/11/0.950 (g 0.909) | 1, 1.000/0.900 | **CONFIRMED** |
| NBA | `Q3 clock<=30s & lead>=5` | 345/77/0.939 (g 0.922) | 13, 1.000/0.882/0.118 | 0.858/1.000/0.965 | 47/11/0.915 (g 0.909) | 1, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=60s & lead>=5` | 461/83/0.937 (g 0.916) | 17, 1.000/0.881/0.119 | 0.840/1.000/0.974 | 67/11/0.910 (g 0.909) | 1, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=180s & lead>=5` | 918/90/0.935 (g 0.911) | 38, 0.974/0.879/0.095 | 0.823/1.000/0.974 | 128/11/0.914 (g 0.909) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=720s & lead>=8` | 2211/97/0.934 (g 0.876) | 110, 0.964/0.877/0.086 | 0.865/0.964/0.970 | 372/11/0.892 (g 0.818) | 5, 1.000/0.858 | **CONFIRMED** |
| NBA | `Q3 clock<=300s & lead>=5` | 1324/100/0.933 (g 0.890) | 61, 0.984/0.876/0.107 | 0.828/0.989/0.973 | 191/11/0.937 (g 0.909) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=120s & lead>=5` | 654/88/0.933 (g 0.920) | 25, 1.000/0.877/0.123 | 0.839/1.000/0.967 | 92/11/0.924 (g 0.909) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=60s & lead>=3` | 520/93/0.919 (g 0.892) | 20, 1.000/0.871/0.129 | 0.804/0.972/0.968 | 67/11/0.910 (g 0.909) | 1, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=420s & lead>=5` | 1838/103/0.918 (g 0.864) | 88, 0.977/0.871/0.107 | 0.841/0.967/0.945 | 257/11/0.911 (g 0.909) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=30s & lead>=3` | 401/91/0.918 (g 0.890) | 16, 1.000/0.869/0.131 | 0.817/0.964/0.959 | 47/11/0.915 (g 0.909) | 1, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=600s & lead>=5` | 2424/107/0.906 (g 0.841) | 118, 0.975/0.871/0.103 | 0.840/0.948/0.928 | 349/11/0.880 (g 0.818) | 3, 1.000/0.880 | **CONFIRMED** |
| NBA | `Q3 clock<=300s & lead>=8` | 1102/82/0.949 (g 0.939) | 51, 0.980/0.883/0.097 | 0.866/1.000/0.981 | 176/10/0.932 (g 0.900) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=420s & lead>=8` | 1489/86/0.942 (g 0.919) | 71, 0.972/0.877/0.095 | 0.867/0.975/0.984 | 242/10/0.905 (g 0.900) | 2, 1.000/0.920 | **CONFIRMED** |
| NBA | `Q3 clock<=600s & lead>=8` | 1934/93/0.936 (g 0.903) | 99, 0.970/0.877/0.093 | 0.864/0.965/0.978 | 326/10/0.896 (g 0.900) | 3, 1.000/0.880 | **CONFIRMED** |
| NBA | `Q2 clock<=300s & lead>=12` | 1128/49/0.926 (g 0.898) | 76, 0.974/0.884/0.090 | 0.821/0.974/0.981 | 229/9/0.904 (g 0.778) | 9, 1.000/0.862 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=180s & lead>=10` | 1181/59/0.881 (g 0.864) | 74, 0.959/0.883/0.076 | 0.812/0.932/0.904 | 207/9/0.865 (g 0.778) | 9, 1.000/0.862 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=30s & lead>=5` | 1429/79/0.878 (g 0.873) | 72, 0.958/0.877/0.082 | 0.773/0.952/0.902 | 168/9/0.798 (g 0.778) | 7, 1.000/0.867 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=60s & lead>=5` | 1529/82/0.874 (g 0.854) | 80, 0.963/0.877/0.085 | 0.774/0.948/0.893 | 186/9/0.806 (g 0.778) | 8, 1.000/0.861 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=30s & lead>=12` | 708/38/0.941 (g 0.921) | 44, 1.000/0.892/0.108 | 0.827/1.000/0.996 | 152/8/0.882 (g 0.875) | 7, 1.000/0.867 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=60s & lead>=12` | 754/39/0.940 (g 0.923) | 48, 1.000/0.892/0.108 | 0.831/1.000/0.990 | 168/8/0.887 (g 0.875) | 8, 1.000/0.861 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=120s & lead>=12` | 832/40/0.938 (g 0.925) | 54, 1.000/0.889/0.111 | 0.823/1.000/0.990 | 181/8/0.890 (g 0.875) | 8, 1.000/0.861 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=180s & lead>=12` | 922/44/0.935 (g 0.909) | 61, 1.000/0.889/0.111 | 0.823/0.993/0.991 | 196/8/0.893 (g 0.875) | 9, 1.000/0.862 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=60s & lead>=15` | 533/31/0.923 (g 0.935) | 37, 1.000/0.904/0.096 | 0.773/1.000/1.000 | 130/7/0.854 (g 0.857) | 4, 1.000/0.818 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=120s & lead>=15` | 591/32/0.919 (g 0.938) | 39, 1.000/0.901/0.099 | 0.767/1.000/1.000 | 139/7/0.856 (g 0.857) | 4, 1.000/0.818 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=30s & lead>=15` | 503/28/0.918 (g 0.929) | 34, 1.000/0.905/0.095 | 0.763/1.000/1.000 | 118/7/0.847 (g 0.857) | 3, 1.000/0.817 | **INCONCLUSIVE** |
| NBA | `Q2 clock<=180s & lead>=15` | 650/33/0.917 (g 0.939) | 42, 1.000/0.901/0.099 | 0.771/1.000/1.000 | 149/7/0.866 (g 0.857) | 5, 1.000/0.828 | **INCONCLUSIVE** |

Verdict counts: **CONFIRMED = 41, NOT CONFIRMED = 0, INCONCLUSIVE = 12.** All 12 INCONCLUSIVE are Q2 rules whose holdout game n is 7–9 (below the n≥10 confirmation bar) — they did not fail, they were under-covered. The 41 CONFIRMED rules span discovery snapshot hit 0.872–0.949 and holdout snapshot hit 0.855–0.950; minimum fold snapshot hit across all three discovery folds for any CONFIRMED rule is 0.802. The 53 masks are unique by exact mask but nested/overlapping (e.g. `Q4 clock<=600s` ⊂ `regulation sec<=600s`-type scopes, Q4 vs Q4-or-OT pairs differ only in OT games); they are **not** 53 independent discoveries.

Cross-reference with v1: v1's 4 near-lock CONFIRMED rules (`Q4 <=120/180s & lead>=8/10`) have discovery hit >0.97 and are therefore outside the band family (excluded by the ≤0.95 ceiling); v1's broad `Q4 <=180s & lead>=5` (discovery hit 0.990) likewise. Rules with discovery hit in (0.95, 0.97) are in neither family's frozen set — a documented gap, not an oversight (Blaine's band is explicitly 80–95%).

## v2 — Live-price calibration in the 80–95% band (descriptive; no EDGE claim)

Discovery (real Kalshi leader ML asks, 9 ET dates — below the 15-date F3 coverage gate, so nothing here is a certified price edge):

| Sport | Band | Disc n | Games | Dates | Hit | Mean ask | Edge | Cluster p | BH q (m=3) | Pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | ask [0.80,0.85) | 202 | 54 | 9 | 0.876 | 0.820 | +5.7pp | 0.177 | 0.177 | no |
| NBA | ask [0.85,0.90) | 190 | 57 | 9 | 0.921 | 0.869 | +5.2pp | 0.157 | 0.177 | no |
| NBA | ask [0.90,0.95] | 176 | 57 | 9 | 0.977 | 0.925 | +5.2pp | 0.038 | 0.114 | no |
| NBA | all [0.80,0.95] (v1 ref) | 568 | 72 | 9 | 0.923 | 0.869 | +5.4pp | 0.120 | — | reference only |

Holdout (dec28 price file only; no dec29 price file exists): ask [0.80,0.85) 15 quotes / 4 games, hit 1.000 vs 0.817; [0.85,0.90) 10 / 4 games, 1.000 vs 0.862; [0.90,0.95] 10 / 3 games, 1.000 vs 0.913; all band 35 quotes hit 35/35 vs 0.857. Overall holdout leader quotes: 98, hit 0.908 vs ask 0.790. **Tiny, single-date, all-positive samples — cannot confirm or refute any price rule; reported for completeness only.**

## v2 — State×price cells on band quotes (18 variants, BH q=0.10)

Non-overlapping clock×margin cells over the 568 discovery band quotes, plus two margin aggregates. `p+` tests edge>0, `p−` tests edge<0 (market overprice); BH applied within the 18-row family per direction.

| Cell (clock × margin) | n | Games | Hit | Mean ask | Edge | Wilson lo | p+ | BH q+ | Pass+ | p− | BH q− | Pass− |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| `Q1-Q2 × 12+` | 156 | 34 | 0.929 | 0.879 | +5.0pp | 0.878 | 0.154 | 0.278 | no | 0.869 | 1.000 | no |
| `Q1-Q2 × 8-11` | 93 | 26 | 0.925 | 0.859 | +6.6pp | 0.853 | 0.194 | 0.291 | no | 0.872 | 1.000 | no |
| `Q1-Q2 × 1-4` | 49 | 15 | 0.755 | 0.842 | -8.7pp | 0.619 | 0.728 | 0.764 | no | 0.313 | 1.000 | no |
| `Q1-Q2 × 5-7` | 41 | 19 | 0.927 | 0.842 | +8.5pp | 0.806 | 0.139 | 0.278 | no | 0.898 | 1.000 | no |
| `181-420s × 8-11` | 36 | 25 | 0.972 | 0.872 | +10.0pp | 0.858 | 0.029 | 0.106 | no | 0.998 | 1.000 | no |
| `>420s × 8-11` | 34 | 23 | 0.941 | 0.871 | +7.0pp | 0.809 | 0.179 | 0.291 | no | 0.888 | 1.000 | no |
| `>420s × 12+` | 34 | 23 | 1.000 | 0.904 | +9.6pp | 0.898 | 0.011 | 0.096 | yes | 1.000 | 1.000 | no |
| `181-420s × 5-7` | 21 | 15 | 1.000 | 0.847 | +15.3pp | 0.845 | 0.024 | 0.106 | no | 1.000 | 1.000 | no |
| `181-420s × 12+` | 19 | 11 | 1.000 | 0.898 | +10.2pp | 0.832 | 0.016 | 0.096 | yes | 0.998 | 1.000 | no |
| `<=180s × 1-4` | 17 | 13 | 0.824 | 0.878 | -5.5pp | 0.590 | 0.764 | 0.764 | no | 0.288 | 1.000 | no |
| `<=180s × 8-11` | 17 | 13 | 1.000 | 0.871 | +12.9pp | 0.816 | 0.012 | 0.096 | yes | 0.999 | 1.000 | no |
| `<=180s × 12+` | 16 | 14 | 0.938 | 0.905 | +3.2pp | 0.717 | 0.319 | 0.442 | no | 0.700 | 1.000 | no |
| `<=180s × 5-7` | 10 | 8 | 1.000 | 0.871 | +12.9pp | 0.722 | 0.038 | 0.113 | no | 0.993 | 1.000 | no |
| `181-420s × 1-4` | 10 | 7 | 0.800 | 0.846 | -4.6pp | 0.490 | 0.648 | 0.764 | no | 0.366 | 1.000 | no |
| `>420s × 5-7` | 8 | 6 | 1.000 | 0.843 | +15.7pp | 0.676 | 0.057 | 0.127 | no | 0.987 | 1.000 | no |
| `>420s × 1-4` | 7 | 4 | 0.714 | 0.853 | -13.9pp | 0.359 | 0.699 | 0.764 | no | 0.310 | 1.000 | no |
| `MARGIN_1_4_all_clocks` | 83 | 24 | 0.771 | 0.851 | -8.0pp | 0.670 | 0.762 | 0.764 | no | 0.285 | 1.000 | no |
| `MARGIN_5PLUS_all_clocks` | 485 | 68 | 0.948 | 0.872 | +7.6pp | 0.925 | 0.055 | 0.127 | no | 0.991 | 1.000 | no |

- **Positive-edge cells passing BH:** `>420s × lead 12+` (1.000 vs 0.904, q=0.096), `181-420s × lead 12+` (1.000 vs 0.898, q=0.096), `<=180s × lead 8-11` (1.000 vs 0.871, q=0.096). These are late-clock, 8+ point leads — consistent with v1's near-lock states — but the price panel is only 9 dates, so this remains a **descriptive signal, not a certified edge**.
- **No cell passes BH on the negative edge.** The wrong-side zone (leader by 1–4 points, any clock: hit 0.771 vs ask 0.851, 83 quotes / 24 games, −8.0pp, p− = 0.285) is directionally clear but statistically **INCONCLUSIVE / NOT CONFIRMED** — do not treat it as a validated avoid-rule; treat it as a caution flag for the ladder.
- Cross-check: 54 state rules with discovery state-hit <0.80 still had ≥20 matched band quotes, and those quotes' mean edge was +3.9pp — quote-time selection (the market quotes 80–95 mostly at stronger moments inside those weak states) means state-hit and quote-hit are not interchangeable; use quote-matched numbers when judging a price, state numbers when judging a state.

## v2 guardrails

- Real Kalshi live ML asks only; no synthetic `translated_main_fair` rows; no maker-fill simulation because **no maker-priced ROI/EDGE claim is made** (CoS-064.1/.3 satisfied by construction).
- ET slate-date joins everywhere; no raw UTC `[:10]` slicing (CoS-064.2). Price panel disclosed at 9 discovery dates / 1 holdout date — **below the 15-date F3 coverage gate**, so no price result in this report is certified.
- Game/date clustered p-values; verdicts use game-level n; snapshot autocorrelation disclosed.
- All source files read-only; no DB writes, no recorder/process/live-model changes, no secrets/env access, no git commit/push; all intermediates under `research/freebuff_runs/gb200_005_work/`.

## Data and method

- **Sport:** `league == "nba"` only. No other sports were pooled.
- **ET slate dates:** `start_utc` was converted to `America/New_York`; all date/fold/slate joins use ET dates (not raw UTC `[:10]`).
- **Discovery folds (by ET game date):**
  - F1: 2026-12-10..2026-12-15 — 39 games, 4,852 snapshots.
  - F2: 2026-12-16..2026-12-21 — 38 games, 4,663 snapshots.
  - F3: 2026-12-22..2026-12-27 — 43 games, 6,687 snapshots.
- **State construction:** for every non-final snapshot with `status == "in"` and non-zero margin, define `leader` as the side with positive margin (home) or negative margin (away), `margin = abs(margin_home)`, and outcome `leader_won` against the final margin. For regulation periods, `psec = sec_remaining - 720*(4-period)`; overtime uses `psec = sec_remaining`. State rows include final results only after parsing; no pre-game or final rows are included in snapshots.
- **Discovery grid (715 state rules):** scopes `P1..P4` quarter clock (`psec`) with T in `{30,60,120,180,300,420,600,720}`; `P5` OT `psec` with T in `{30,60,120,180,300}`; `Q4_OT` (`period>=4`, `psec`); `REG_LAST` (`period<=4`, `sec`); `LATE_Q3Q4` (`period 3-4`, `sec`); margins M in `{1,3,5,8,10,12,15,18,20,25,30}`. All 715 unique masks were logged.
- **Price construction:** for each discovery/holdout ML quote timestamp, pivot YES/NO and join the quote's selection (`home`/`away`) to the latest state on the same event at or before the quote timestamp within 120 seconds. Keep only quotes where the quoted selection is the current state leader (`sel_leader`), so `ask_yes` is the leader's live ML ask. Outcome mismatch between quote `y_yes` and state `leader_won` was 0 in both discovery and holdout.
- **Price families:** for each state rule, `price_all` uses any matched leader ask; `price_80_95` restricts to ask in `[0.80, 0.95]` (this was the target 80–95% band). 715 variants per family were logged.
- **Statistics:** exact one-sided binomial p for hit > 0.97; game-cluster and date-cluster one-sided p for hit > 0.97; conservative state p = max(binomial, game-cluster, date-cluster). For price edge, game-cluster and date-cluster p for mean(win - ask) > 0, conservative p = max(cluster p-values). Wilson 95% lower bounds are reported for snapshot and game-level hit rates.
- **Multiplicity:** Benjamini–Hochberg q=0.10 within each family, plus Bonferroni family alpha 0.10/m and Bonferroni across all 2,151 variants. BH q=0.10 family-level is the multiplicity gate for state candidates; both BH and Bonferroni are shown.
- **Discovery candidate criteria (fixed before holdout):**
  - State: `disc_n>=100`, `disc_games>=20`, `disc_dates>=5`, snapshot hit `>=0.97`, `disc_game_n>=20`, game-level hit `>=0.97`, snapshot Wilson lower bound `>=0.93`, game Wilson lower bound `>=0.90`, at least 2 folds with `>=5` games and fold hit `>=0.97`, minimum fold hit `>=0.93`, at least 2 folds with game-level hit `>=0.97`, minimum fold game-level hit `>=0.93`, and multiple-testing pass (BH q<=0.10 family OR Bonferroni family).
  - Price `[0.80,0.95]`: matched quotes `>=30`, games `>=15`, dates `>=5`, hit `>=0.97`, mean ask `<=0.95`, edge `>=0.02`, and F2/F3 quote folds each with `n>=5`, hit `>=0.97`, edge >0. (F1 has no live-price coverage.)
- **Holdout verdict rule (fixed before holdout):**
  - State **CONFIRMED** iff holdout game-level `n>=10` and holdout snapshot hit `>=0.97` and holdout game-level hit `>=0.97`; **NOT CONFIRMED** iff holdout games `>=10` with lower hit, or holdout games `>=5` with snapshot/game hit `<0.90`; otherwise **INCONCLUSIVE**.
  - Price **PRICE CONFIRMED** requires holdout price-band games `>=10` and hit `>=0.97` with edge `>=0`; price sample is only 1 date/4 games, so no price rule can be confirmed here. All frozen price signals are reported with a price verdict separately.

## Price-band baseline (discovery only, descriptive)

Leader-selection live ML quotes; `edge = hit - mean_ask`, before fees; matched state window 120s; no multiplicity claim.

| Sport | Rule | Discovery n | Discovery games | Discovery dates | Hit | Mean ask | Edge |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | all leader live quotes | 1,868 | 80 | 9 | 0.797 | 0.754 | +0.043 |
| NBA | ask 0.80–0.95 | 568 | 72 | 9 | 0.923 | 0.869 | +0.054 |
| NBA | ask 0.85–0.95 | 366 | 70 | 9 | 0.948 | 0.896 | +0.052 |
| NBA | ask 0.95–0.99 | 173 | 55 | 9 | 0.994 | 0.974 | +0.020 |
| NBA | ask >=0.99 | 278 | 59 | 9 | 1.000 | 0.998 | +0.002 |
| NBA | ask <0.80 | 924 | 74 | 9 | 0.639 | 0.587 | +0.051 |

These are raw live-ask comparisons and are not a certified pricing edge. Price coverage is only 9 ET dates in discovery and 1 ET date/4 games in holdout, and the price family has 0 BH/Bonferroni passes.

## Frozen state candidate results — 40 unique masks

All 40 unique masks passed the state discovery criteria and multiplicity gate; the 117 parameterizations (different scopes producing the same mask) are preserved in `holdout_state_results.csv` and `frozen_manifest.json`. `g` = game-level first-snapshot hit; fold columns are discovery game-level hit F1/F2/F3; `price80` = matched leader live ML quotes with ask in `[0.80,0.95]`; holdout price is 2026-12-28 only.

| Sport | Rule | Discovery n/games/hit (g) | Discovery price80 n/games, hit/ask/edge | Fold game hit F1/F2/F3 | Holdout n/games/hit (g) | Holdout price80 n/games, hit/edge | Verdict |
|---|---|---:|---|---:|---:|---|---|
| NBA | `Q4 clock<=180s & lead>=8` | 574/74/1.000 (g 1.000) | 1/1, 1.000/0.940/0.060 | 1.000/1.000/1.000 | 79/10/1.000 (g 1.000) | 0/0 | **CONFIRMED** |
| NBA | `Q4 clock<=120s & lead>=8` | 381/71/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 48/10/1.000 (g 1.000) | 0/0 | **CONFIRMED** |
| NBA | `Q4 clock<=180s & lead>=10` | 466/64/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 76/10/1.000 (g 1.000) | 0/0 | **CONFIRMED** |
| NBA | `Q4 clock<=120s & lead>=10` | 300/59/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 47/10/1.000 (g 1.000) | 0/0 | **CONFIRMED** |
| NBA | `(Q4 or OT) period-clock<=180s & lead>=5` | 808/96/0.990 (g 0.979) | 5/4, 1.000/0.920/0.080 | 0.966/1.000/0.974 | 94/12/0.968 (g 0.917) | 1/1, 1.000/0.050 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=180s & lead>=5` | 793/94/0.990 (g 0.979) | 5/4, 1.000/0.920/0.080 | 0.963/1.000/0.974 | 94/12/0.968 (g 0.917) | 1/1, 1.000/0.050 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=300s & lead>=8` | 990/79/1.000 (g 1.000) | 6/5, 1.000/0.917/0.083 | 1.000/1.000/1.000 | 127/11/0.984 (g 0.909) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=300s & lead>=10` | 829/75/1.000 (g 1.000) | 1/1, 1.000/0.860/0.140 | 1.000/1.000/1.000 | 114/11/0.991 (g 0.909) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=600s & lead>=12` | 1468/75/0.997 (g 0.987) | 7/6, 1.000/0.914/0.086 | 0.957/1.000/1.000 | 194/10/0.830 (g 0.900) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=420s & lead>=12` | 991/68/1.000 (g 1.000) | 1/1, 1.000/0.920/0.080 | 1.000/1.000/1.000 | 133/10/0.917 (g 0.900) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=1200s & lead>=15` | 2142/68/0.993 (g 0.985) | 25/14, 1.000/0.911/0.089 | 0.955/1.000/1.000 | 336/11/0.902 (g 0.909) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=1080s & lead>=15` | 1971/68/0.992 (g 0.985) | 17/12, 1.000/0.917/0.083 | 0.955/1.000/1.000 | 280/11/0.896 (g 0.909) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=900s & lead>=15` | 1711/67/0.996 (g 0.985) | 10/9, 1.000/0.922/0.078 | 0.955/1.000/1.000 | 230/11/0.883 (g 0.909) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=720s & lead>=15` | 1417/65/1.000 (g 1.000) | 6/5, 1.000/0.932/0.068 | 1.000/1.000/1.000 | 169/9/0.899 (g 0.889) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=720s & lead>=15` | 1310/64/1.000 (g 1.000) | 4/4, 1.000/0.930/0.070 | 1.000/1.000/1.000 | 159/9/0.893 (g 0.889) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=600s & lead>=15` | 1128/61/1.000 (g 1.000) | 2/2, 1.000/0.930/0.070 | 1.000/1.000/1.000 | 133/9/0.910 (g 0.889) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=420s & lead>=15` | 751/55/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 87/9/0.954 (g 0.889) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=720s & lead>=18` | 1095/51/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 117/6/0.991 (g 0.833) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=720s & lead>=18` | 1020/51/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 113/6/0.991 (g 0.833) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=900s & lead>=18` | 1307/51/1.000 (g 1.000) | 2/2, 1.000/0.945/0.055 | 1.000/1.000/1.000 | 150/8/0.967 (g 0.875) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=1200s & lead>=20` | 1307/39/1.000 (g 1.000) | 3/2, 1.000/0.907/0.093 | 1.000/1.000/1.000 | 167/8/0.982 (g 0.875) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=1080s & lead>=20` | 1233/39/1.000 (g 1.000) | 1/1, 1.000/0.940/0.060 | 1.000/1.000/1.000 | 141/6/0.979 (g 0.833) | 0/0 | **NOT CONFIRMED** |
| NBA | `regulation sec_remaining<=900s & lead>=20` | 1114/38/1.000 (g 1.000) | 1/1, 1.000/0.940/0.060 | 1.000/1.000/1.000 | 110/6/0.982 (g 0.833) | 0/0 | **NOT CONFIRMED** |
| NBA | `Q4 clock<=300s & lead>=12` | 680/65/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 91/9/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=60s & lead>=8` | 194/64/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 23/9/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=180s & lead>=12` | 378/57/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 67/9/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=60s & lead>=10` | 158/56/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 23/9/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=120s & lead>=12` | 232/53/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 41/9/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=300s & lead>=15` | 496/51/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 57/8/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=600s & lead>=18` | 893/49/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 100/5/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=60s & lead>=12` | 119/45/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 22/9/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=180s & lead>=15` | 275/43/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 37/8/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=420s & lead>=18` | 602/41/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 63/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=120s & lead>=15` | 160/39/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 22/8/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=720s & lead>=20` | 928/38/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 91/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=720s & lead>=20` | 866/38/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 87/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=300s & lead>=18` | 401/38/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 37/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=600s & lead>=20` | 759/36/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 77/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=180s & lead>=18` | 222/35/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 22/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |
| NBA | `Q4 clock<=420s & lead>=20` | 527/35/1.000 (g 1.000) | 0/0 | 1.000/1.000/1.000 | 55/4/1.000 (g 1.000) | 0/0 | **INCONCLUSIVE** |

Verdict counts: **CONFIRMED=4, NOT CONFIRMED=19, INCONCLUSIVE=17**.

### Holdout failure detail

- On 2026-12-29, IND (home) beat LAC (away) by 2 after LAC led by 7 with 2:23 left (also 7 with 1:07 left, 11 at 4:04 left, and 15 at 9:58 left). In the frozen holdout state table this is the game that made `Q4 clock<=180s & lead>=5`, `Q4 clock<=300s & lead>=8/10`, and broad earlier-clock rules fail. Tight confirmed rules (`clock<=180s` with `lead>=8/10`, or `clock<=120s` with `lead>=8/10`) do not include that game because LAC's lead was only 7 during the final 3 minutes; those four rules went 10/10 on holdout games.
- Two of the 12 holdout games never reached the tight confirmed states in the final 3 minutes (their late lead stayed below the threshold); this is why the confirmed rules have holdout `n=10` games rather than 12. This is a threshold coverage issue, not a loss for those rules.

## Frozen price-signal results (top 15 by discovery games; 34 unique masks total)

These are discovery price-signal selections that **failed multiplicity**: 0/715 `price_80_95` variants passed BH q=0.10 (best q=0.1507) or Bonferroni. They are shown only to document the discovery signal and the thin holdout check; none is a certified price candidate. `price80` = holdout matches in `[0.80,0.95]`.

| Sport | Rule | Discovery n/games/hit/ask/edge | Fold quote hit F2/F3 | Holdout price80 n/games, hit/ask/edge | Verdict |
|---|---|---|---|---:|---|
| NBA | `regulation sec_remaining<=1200s & lead>=5` | 159/50/0.987/0.880/0.107 | 0.983/0.990 | 7/3, 1.000/0.913/0.087 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=1200s & lead>=8` | 122/49/0.984/0.889/0.095 | 0.980/0.986 | 5/3, 1.000/0.910/0.090 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=1080s & lead>=5` | 135/46/0.993/0.884/0.109 | 1.000/0.988 | 7/3, 1.000/0.913/0.087 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=1080s & lead>=8` | 105/44/0.990/0.892/0.099 | 1.000/0.984 | 5/3, 1.000/0.910/0.090 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=1200s & lead>=10` | 86/41/0.988/0.895/0.093 | 1.000/0.981 | 3/3, 1.000/0.913/0.087 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=900s & lead>=5` | 102/40/0.990/0.888/0.102 | 1.000/0.985 | 7/3, 1.000/0.913/0.087 | **PRICE INCONCLUSIVE** |
| NBA | `Q3 clock<=420s & lead>=5` | 88/40/0.977/0.871/0.107 | 0.974/0.980 | 2/2, 1.000/0.920/0.080 | **PRICE INCONCLUSIVE** |
| NBA | `Q3 clock<=600s & lead>=10` | 79/39/0.975/0.885/0.089 | 0.971/0.977 | 3/3, 1.000/0.880/0.120 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=1440s & lead>=12` | 105/38/0.990/0.899/0.091 | 1.000/0.985 | 8/3, 1.000/0.863/0.137 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=900s & lead>=8` | 78/37/0.987/0.897/0.090 | 1.000/0.979 | 5/3, 1.000/0.910/0.090 | **PRICE INCONCLUSIVE** |
| NBA | `regulation sec_remaining<=1080s & lead>=10` | 72/37/0.986/0.899/0.087 | 1.000/0.978 | 3/3, 1.000/0.913/0.087 | **PRICE INCONCLUSIVE** |
| NBA | `Q3 clock<=300s & lead>=1` | 68/36/0.985/0.871/0.115 | 1.000/0.975 | 2/2, 1.000/0.920/0.080 | **PRICE INCONCLUSIVE** |
| NBA | `Q3 clock<=300s & lead>=3` | 67/36/0.985/0.871/0.114 | 1.000/0.974 | 2/2, 1.000/0.920/0.080 | **PRICE INCONCLUSIVE** |
| NBA | `Q3 clock<=420s & lead>=8` | 71/35/0.972/0.877/0.095 | 0.971/0.973 | 2/2, 1.000/0.920/0.080 | **PRICE INCONCLUSIVE** |
| NBA | `reg period 3-4, sec_remaining<=1440s & lead>=12` | 69/35/0.986/0.903/0.083 | 1.000/0.980 | 2/2, 1.000/0.860/0.140 | **PRICE INCONCLUSIVE** |

Holdout price summary: 98 matched leader quotes, 4 games, 1 ET date, 456 raw rows, spread max 0.01, outcome mismatch 0; all 34 unique price signals therefore have holdout price80 games <=3 and are PRICE INCONCLUSIVE regardless of their 1.000 tiny-sample hit. Discovery price coverage is 9 ET dates and is missing the F1 dates with late losses; no price rule can satisfy the 15-date F3 coverage gate or the 10-game holdout confirmation rule.

## Discovery findings and guardrails

- **Time selection matters:** in discovery, all `Q4` losing states with `lead>=8` occurred in F1 (2026-12-10..15), which has no live ML price coverage; the F2/F3 price-covered dates had no such losses. Therefore the 100% hit rates on the price-covered subset are partly time-selected and should not be interpreted as a validated price edge. The frozen state rules were required to pass fold-stability and multiplicity checks, and holdout was the first out-of-time check.
- **Autocorrelation:** snapshots repeat within the same game; per-snapshot Wilson CIs understate uncertainty. Game-level first-entry stats, fold game-level stats, game-cluster p-values, and date-cluster p-values are included; verdicts use game-level `n` and game-level hit.
- **Small holdout:** only 12 finalized holdout games (2 ET dates) entered the state evaluation; the tight confirmed rules see 10 games each. Treat CONFIRMED as a small-sample pass for the specified tight thresholds, not a guarantee for future games.
- **Price:** all price results use real live ML asks; no synthetic-fair rows, no maker fill simulation, no ROI/EDGE claim, and no fees/slippage. Even the descriptive positive discovery edges (e.g., overall `[0.80,0.95]` +5.4pp, state-filtered top signals +8 to +11pp) failed multiplicity and cannot be certified on 1 holdout price date/4 games.
- **Data hygiene:** all source files were treated read-only; no SQLite/DB writes, no recorder/process/live-model changes, no secrets/env inspection, no git commit/push. All intermediates are under `research/freebuff_runs/gb200_005_work/`; the final report is `research/gb200_zero_miss/lane_reports/GB200-005.md`.

## Multiple-testing ledger and variant count

**v1 families:**

- **Discovery state grid:** 715 variants. BH q=0.10 pass: 227; Bonferroni family pass: 0; Bonferroni all-variant pass: 0. Minimum conservative state p ≈ 0.00127 (e.g., `Q4 clock<=300s & lead>=8`); BH q for that rule ≈ 0.0401.
- **Discovery price-all grid:** 715 variants. BH q=0.10 pass: 0; Bonferroni family pass: 0.
- **Discovery price `[0.80,0.95]` grid:** 715 variants. BH q=0.10 pass: 0; Bonferroni family pass: 0. Best price-family BH q ≈ 0.1507.
- **Reference price bands:** 6 descriptive reference rows (not candidate selection; discovery only).
- **v1 total logged discovery variants:** **2,151** = 715 + 715 + 715 + 6.
- **Frozen state candidates:** 132 variants passed discovery criteria; 117 passed BH/Bonferroni; collapsed to **40 unique masks** for holdout reporting. All 117 parameterizations and 40 canonical masks are in `frozen_manifest.json` / `holdout_state_results.csv`.
- **Frozen price signals:** 55 variants passed the discovery signal criteria; collapsed to 34 unique masks; 0 passed multiplicity. All 34 were scored on holdout price and are PRICE INCONCLUSIVE.
- **Frozen holdout rules scored once:** 40 unique state masks + 34 unique price masks = 74 rules (plus descriptive reference bands not used for selection).

**v2 families:**

- **`band_state` grid (H0 p0=0.80):** 715 variants. BH q=0.10 pass: **530**; Bonferroni family pass: 0. In-band (0.80–0.95) discovery hits: 169. Freeze criteria passed by 73 parameterizations → **53 unique masks** frozen and scored once on holdout (`ledger_band_discovery.csv`, `band_candidates_frozen.json`, `holdout_band_results.csv`).
- **`band_calib` grid (3 ask sub-bands):** 3 variants. BH q=0.10 pass: **0** (best q ≈ 0.114).
- **`band_cells` grid (16 clock×margin cells + 2 margin aggregates):** 18 variants, tested in both directions. BH q=0.10 pass: **3 positive-edge**, **0 negative-edge** (`ledger_band_cells.csv`).
- **v2 total logged discovery variants:** **736** = 715 + 3 + 18. Price columns reused from v1's `price_80_95` family (already counted in the 715, not re-tested).
- **Lane cumulative variant count: 2,151 + 736 = 2,887.** Frozen holdout-scored rules across the lane: 40 (v1 state) + 34 (v1 price) + 53 (v2 band) = **127 unique rules scored on holdout** (holdout price shared across v1/v2; band rules scored once in v2).

## Files

- v1 discovery script and outputs: `research/freebuff_runs/gb200_005_work/build_005_discovery.py`, `states_discovery.parquet`, `quotes_discovery.parquet`, `ledger_discovery.csv`, `candidates_frozen.json`, `discovery_run.log`.
- v1 frozen manifest: `research/freebuff_runs/gb200_005_work/frozen_manifest.json` (created from discovery before holdout scoring).
- v1 holdout scorer and outputs: `research/freebuff_runs/gb200_005_work/score_005_holdout.py`, `holdout_state_results.csv`, `holdout_price_results.csv`, `holdout_summary.json`, `holdout_run.log`, `report_state_table.csv`.
- v2 band discovery: `research/freebuff_runs/gb200_005_work/band_005_discovery.py`, `ledger_band_discovery.csv`, `calib_band_discovery.csv`, `band_quote_buckets.csv`, `band_cells_discovery.csv`, `ledger_band_cells.csv`, `band_candidates_frozen.json`, `band_discovery_run.log`.
- v2 band holdout: `research/freebuff_runs/gb200_005_work/band_005_holdout.py`, `holdout_band_results.csv`, `holdout_band_calib.csv`, `holdout_band_summary.json`, `band_holdout_run.log`, `report_band_table.md`.
- v1 report snapshot preserved at `research/freebuff_runs/gb200_005_work/GB200-005.md` (byte-identical copy of the pre-v2 report).
- Final report: `research/gb200_zero_miss/lane_reports/GB200-005.md` (this file).

## Verdict and practical takeaway

**For the 4:30 AM ladder (Blaine priority — right side of every 80%+ leg):**

- **In-game side selection, confirmed ≥80% states (v2, 41 CONFIRMED masks):** every frozen Q3/Q4/regulation band rule held ≥0.855 snapshot / ≥0.818 game-level hit on holdout (10–12 games each). Best-supported examples: `regulation sec_remaining<=1080s & lead>=5` — holdout 0.885 snapshot / 0.917 game over 12 games (discovery 0.942/0.882); `Q4 clock<=600s & lead>=3` — 0.877 / 0.917 (discovery 0.915/0.857); `Q4 clock<=300s & lead>=3` — 0.935 / 0.917 (discovery 0.936/0.889). Tighter/later versions of the same idea are the v1 near-lock rules (100% in discovery+holdout): **Q4 ≤120–180s with lead ≥8–10**. Use those first; they are the strongest "right side" statement this lane has.
- **Q2 states are not yet confirmed:** all 12 INCONCLUSIVE band rules are Q2 (holdout game n 7–9). Discovery says Q2 leads ≥5 with ≤5 minutes left are ~87–94%, but the holdout sample is too thin — treat Q2 80–95% prices as unconfirmed, not as locks.
- **Do not trust an 80–95% price on a 1–4 point lead:** that cell realized 0.771 vs 0.851 ask (−8.0pp, 24 games) — directionally the wrong-side zone, though not BH-confirmed (p−=0.285). This is a caution flag, not a validated avoid-rule.
- **No price edge is certified:** 0/715 v1 price variants, 0/3 v2 calibration variants pass BH; price panel is 9 discovery dates (<15-date gate) and 1 holdout date. All price numbers above are real-ask descriptives before fees — **not EDGE/ROI**.
- **Bottom line:** for live NBA states, the ladder can rely on confirmed ≥80% leader-side rules in late Q3/Q4 large-lead states (and 97%+ near-locks in the final 2–3 minutes with an 8+ lead); Q2 and 1–4 point leads at 80–95% prices remain unconfirmed and should be treated with caution. Re-verify on fresh holdout dates before scaling — 12 holdout games is a small sample, and the band holdout had partial prior exposure (disclosed above).

**v1 takeaway (unchanged):** confirmed NBA late-lead near-locks are `Q4 clock <=120s or <=180s` with `lead >=8` or `>=10` (10/10 holdout games, 3/3 folds 100%); do not extend earlier or to smaller leads (`Q4 <=300s & lead>=8/10`, `<=420s/600s & lead>=12`, earlier-clock `lead>=15` all NOT CONFIRMED — IND-LAC 2026-12-29); live-price edge is not certified.

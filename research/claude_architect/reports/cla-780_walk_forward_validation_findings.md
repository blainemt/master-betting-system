# CLA-780 — Walk-Forward Validation: Findings (pass 3)

**Worker:** Claude Architect, Worker 5 · **Date:** 2026-12-28 · **Status:** research only. No bets, no RFQs, no production edits, no database opened.
**Reference input:** `research/discovery/2026-12-24_discovery.md`, heading "Findings" (items 1–3).
**Extracts and prototype:** `research/claude_architect/reports/CLA-780_scripts/` (see its `README.md`). The prototype `cla780_noise_gate_shadow.py` was **not executed**, because the runner refuses `python3 script.py`. Every number below comes from inline `jq` run on saved extracts.
**Holdout:** all graded data are dated on or before Dec 26, 2026. Dec 27+ results were not read.

---

## 1. Bottom line

1. **Le's claim that "about half of raw slope variation is noise" holds on our 90c+ legs, and the true share is larger.**
   - Per-cell intercept gaps on the mid are **all noise.** Across 14 sport × family × side cells (8,548 legs at mid 0.90+), the spread between cells is 1.27 pp. Binomial noise alone predicts 1.47 pp, a noise share of 1.33. Odd-date and even-date gaps correlate at **r = −0.34**.
   - Per-cell **slopes** are about 70% noise (split-half r 0.38). Two cells have stable slopes below 1: NCAAB total NO (b 0.77 / 0.79 in the two halves) and NBA rebounds NO (0.85 / 0.81).
2. **No per-cell calibrator beats the raw mid forward, including the slopes that are real.**
   - On 6,465 test legs at mid 0.90+ over 16 dates, the raw cell offset is worse than the mid by z 2.05. The empirical-Bayes (James–Stein) shrunk offset is worse by z 1.64.
   - The per-cell Platt fit is worse by z 1.95, and the EB-shrunk Platt fit by z 2.25. On NCAAB total NO, the cell with the steadiest slope, EB Platt is worse than the mid by z 3.26: a slope fitted on 0.70–0.995 extrapolates badly into the 90c+ tail.
3. **Kaggle-style probability clipping helps only the production model `cal_p`. It never helps the mid or the ask.**
   - A trailing-chosen cap (0.95 on 15 of 16 dates) improves model Brier from 0.07156 to 0.07125 (z −4.46). This re-confirms the old "use 0.94–0.95" parlay fix.
   - Even clipped, the model stays far behind the mid (0.06800; z 4.18). On the mid and the ask, the walk-forward cap is null (z 0.95 and 0.38).
4. **Placed legs by class (3,090 unique legs at 90c+):** clipping and EB offsets are null for NO ceilings, tail boosters, YES props and moneylines.
   - The one apparent gain is EB on `*PROT` YES (z −2.19, 6 test dates). It is just the known sub-96c problem.
   - The standing 96c rule already beats it: sub-96c Protected floors hit 85.5% (n 289), and 96c+ hit 91 of 91. EB *worsens* the 96c+ legs (Brier 0.0008 → 0.0022).
   - **On the compliant residual** (Protected 96c+, non-NCAAB tails, moneylines; 295 legs, 21 dates), the legs hit 95.3% against a 94.0c ask. No calibrator helps.
5. **Dabble 16-leg legs.** Clipping the no-vig p (the trailing choice was a 0.70 cap every date) is worse forward: Brier 0.22892 → 0.23027 (z 1.11 worse).
   - In the 70c+ band, the raw p expected 65.1 hits, clipping expected 58.1, and 63 hit.
   - The big NHL "less" overstatement (−13.6 pp, n 96) was an early-November effect and did not persist.
6. **The grouped-CV lesson transfers as a standard-error rule, not as a calibrator.** Same-game legs inflate the variance of the 90c+ gap by a design effect of 1.86 for NCAAB, 1.35 for NHL and 1.09 for NBA. Every promotion t-stat must be game- or date-clustered.

**Verdict: REJECT** every per-cell, per-class, clipping and slope calibrator for the mid, the ask, `*PROT` floors, NO ceilings, tail boosters and Dabble legs. **leg_p = mid on a tight quote** stays the rule. The model-clip result is **CONFIRMED** as a guard for any path that still uses `cal_p`, but it is not a promotion, because the mid dominates. **0 promotions.**

---

## 2. What this pass adds

The Dec 24 Findings were tested before:

| Earlier brief | Tested | Result |
|---|---|---|
| CLA-185 / CLA-187 | Horizon-specific Platt (pooled); leg-count step markup | Null; leg count is a proxy for posted multiple |
| CLA-277 | Re-scoring the three `2026-12-24_experiments.json` experiments plus a Dec 26 as-of panel | Horizon z 0.4; leg-count z 1.2 / 1.0; NCAAB shrink 7/14 folds |
| CLA-375 / CLA-466 | The same mechanisms as leg rules and as post-mortem causes | No December ticket lost to horizon; leg count = Dabble's 16-leg problem |
| CLA-558 | Horizon and markup **by sport**; sportsbook open vs close | Closed; NCAAB open-line slope 1.26 removed by the close |

None of them tested the parts of the Findings this pass covers:

- **(a)** Le's *noise-fraction* claim itself, for intercepts and for slopes.
- **(b)** Empirical-Bayes partial pooling, the natural fix if variation were partly real.
- **(c)** The Kaggle item's **probability clipping** and **grouped validation**.

This pass also runs (b) and (c) on **placed legs by class** and on **Dabble legs**. Moshrefi's last-10-minutes step stays untestable: only 26 tight quotes fall in that window (CLA-187/558). The leg-count markup panel (`CLA-558_scripts/t5_markup_by_sport.jsonl`) already runs to Dec 26, so it was not redone.

---

## 3. Data and leakage controls

| Panel | Source | Legs | Dates | Sports |
|---|---|---:|---:|---|
| Tracked | `CLA-186_scripts/base.jsonl` | 26,977 (8,548 at mid 0.90+) | 21 (Dec 3–26) | NBA, NCAAB, NHL |
| Placed | `CLA-175_scripts/tl.jsonl`, unique by market + side | 3,090 test legs at ask 0.90+ | 36 test dates (Sep 23–Dec 26) | NBA, NHL, NFL, NCAAF, NCAAB, MLB (`cwbb` dropped) |
| Dabble | `CLA-055_scripts/legs_graded.jsonl` | 455 test legs | 16 test dates (Oct 21–Dec 11) | NBA, NFL, NHL |

**Leakage controls:**

- Every fitted quantity uses only dates strictly before the scoring date. The window is expanding; tracked and placed tests start on the 6th date and Dabble on the 4th.
- Inputs are the last pregame quote in the extract.
- Brier differences carry date-clustered standard errors.
- Unique-leg de-duplication removes the copy inflation found in CLA-715/746.
- NFL, NCAAF and MLB have no tracked Kalshi panel. They appear only through placed legs, where n is small.

---

## 4. Results

### 4.1 Bucket tables (calibration of 90c+ legs, all dates)

**Tracked panel by input.** Gap = hit − price, in pp. SE = binomial.

| Band | Mid: n | Mid: hit | Mid: gap ± SE | Ask: n | Ask: hit | Ask: gap ± SE | Model `cal_p`: n | Model: hit | Model: gap ± SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.90–0.93 | 3,997 | 0.917 | +0.3 ± 0.4 | 3,384 | 0.903 | −0.7 ± 0.5 | 4,387 | 0.900 | −1.6 ± 0.4 |
| 0.93–0.95 | 1,527 | 0.929 | −1.0 ± 0.6 | 2,322 | 0.930 | −0.5 ± 0.5 | 1,140 | 0.936 | −0.3 ± 0.7 |
| 0.95–0.96 | 830 | 0.959 | +0.6 ± 0.7 | 904 | 0.926 | −2.4 ± 0.7 | 368 | 0.946 | −1.0 ± 1.1 |
| 0.96–0.97 | 946 | 0.969 | +0.7 ± 0.6 | 833 | 0.942 | −1.8 ± 0.7 | 335 | 0.970 | +0.5 ± 1.0 |
| 0.97–0.98 | 881 | 0.972 | −0.1 ± 0.6 | 853 | 0.974 | +0.4 ± 0.6 | 1,848 | 0.947 | **−2.6 ± 0.4** |
| 0.98+ | 367 | 0.984 | +0.2 ± 0.7 | 1,689 | 0.971 | −1.3 ± 0.3 | 618 | 0.939 | **−4.9 ± 0.5** |

The mid is calibrated in every band. The ask runs about 1 pp rich (half the spread). The model overstates its top two bands by 2.6–4.9 pp, and that is the only place clipping can help.

**Placed unique legs by class** (ask band; all dates Sep 23–Dec 26):

| Class | Band | n | Games | Ask | Hit | Gap ± SE (pp) |
|---|---|---:|---:|---:|---:|---:|
| `*PROT` YES floor | 0.90–0.93 | 160 | 37 | 0.911 | 0.863 | −4.8 ± 2.3 |
| | 0.93–0.96 | 129 | 40 | 0.938 | 0.845 | **−9.3 ± 2.1** |
| | 0.96–0.98 | 44 | 25 | 0.964 | 1.000 | +3.6 ± 2.8 |
| | 0.98+ | 47 | 22 | 0.984 | 1.000 | +1.6 ± 1.8 |
| Player NO ceiling | 0.90–0.93 | 751 | 202 | 0.910 | 0.923 | +1.3 ± 1.0 |
| | 0.93–0.96 | 639 | 177 | 0.938 | 0.937 | −0.0 ± 1.0 |
| | 0.96–0.98 | 188 | 73 | 0.965 | 0.936 | −2.9 ± 1.3 |
| | 0.98+ | 77 | 23 | 0.985 | 1.000 | +1.5 ± 1.4 |
| Tail booster (total/spread) | 0.90–0.93 | 235 | 166 | 0.911 | 0.898 | −1.3 ± 1.9 |
| | 0.93–0.96 | 203 | 146 | 0.937 | 0.931 | −0.6 ± 1.7 |
| | 0.96+ | 22 | 21 | 0.965 | 1.000 | +3.5 ± 3.9 |
| Unprotected YES prop | 0.90–0.93 | 331 | 140 | 0.910 | 0.912 | +0.3 ± 1.6 |
| | 0.93–0.96 | 254 | 136 | 0.939 | 0.941 | +0.2 ± 1.5 |
| | 0.96–0.98 | 59 | 36 | 0.964 | 0.932 | −3.2 ± 2.4 |
| | 0.98+ | 22 | 16 | 0.984 | 0.909 | −7.5 ± 2.7 |
| Moneyline | 0.90+ | 29 | 29 | ~0.93 | 0.966 | (n small) |

### 4.2 Le noise-share test (T1 intercepts, T5 slopes)

| Quantity | Input | Cells | Legs | Cross-cell SD | Noise SD | Noise share | Split-half r |
|---|---|---:|---:|---:|---:|---:|---:|
| Intercept gap at 0.90+ | mid | 14 | 8,548 | 1.27 pp | 1.47 pp | **1.33** | **−0.34** |
| Intercept gap, cell × band (0.90–0.95, 0.95+) | mid | 21 | 8,304 | 1.46 pp | 1.54 pp | 1.12 | −0.18 |
| Intercept gap at 0.90+ | ask | 14 | 9,985 | 1.17 pp | 1.27 pp | 1.18 | −0.08 |
| Intercept gap at 0.90+ | model `cal_p` | 14 | 8,696 | 1.56 pp | 1.45 pp | 0.86 | +0.32 |
| Platt slope on 0.70–0.995 | mid | 13 | 23,695 | 0.172 | 0.144 | 0.70 | +0.38 |

**Reading the table:**

- A noise share of 1 or more means the between-cell spread is no larger than sampling noise.
- **On the mid and the ask, there is no cell-level signal to fit.** The model has a little (about 14% real variance), which matches CLA-682's finding that model errors are about sorting, not level.
- Slopes have a real component (about 30%). The stable cells are:
  - NCAAB total NO: b 0.78 ± 0.11, halves 0.77 / 0.79.
  - NBA rebounds NO: b 0.83 ± 0.11, halves 0.85 / 0.81.
  - NCAAB spread YES: b 1.46 ± 0.22, halves 1.80 / 1.23.
- The pooled mean slope is **1.004**, matching Le's "near 1 at short horizons" for sports.
- Binomial noise ignores same-game clustering (§4.6), so the true noise shares are higher still.

### 4.3 Walk-forward EB offsets (T2), tracked panel, 16 test dates (Dec 8–26)

Brier differences are ×10⁻⁴, date-clustered, and negative means better.

| Input (own 0.90+ set) | n | Hit | Brier raw | Brier cell offset | Brier EB | EB − raw (z) | Cell − raw (z) | Raw − mid (z) | Mean EB weight |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mid | 6,465 | 0.939 | 0.05638 | 0.05657 | 0.05639 | +0.12 ± 0.08 (1.64) | +1.90 ± 0.92 (**2.05 worse**) | — | 0.077 |
| Ask | 7,538 | 0.933 | 0.06168 | 0.06173 | 0.06168 | 0 (tau² = 0 on every date) | +0.56 ± 0.80 (0.70) | +0.95 ± 0.62 (1.53) | 0.000 |
| Model `cal_p` | 6,629 | 0.922 | 0.07156 | 0.07123 | 0.07141 | −1.58 ± 0.95 (−1.67) | −3.30 ± 1.77 (−1.86) | **+35.7 ± 8.3 (4.28)** | 0.150 |

EB behaves as Le's warning predicts. On the mid, it shrinks the cell offsets almost to zero (weight 0.077) and still loses slightly. On the ask, it shrinks them to exactly zero. The pooled ask offset (the half-spread) helps the ask by −0.57 (z −1.35), but the result simply recovers the mid.

### 4.4 Walk-forward clipping (T3)

| Input | Test legs | Caps chosen (dates) | Brier raw | Brier clipped | Clip − raw (z) | Clip − mid (z) |
|---|---:|---|---:|---:|---:|---:|
| Mid | 6,465 | 0.99 ×11, 0.97 ×4, 0.96 ×1 | 0.05638 | 0.05639 | +0.11 ± 0.12 (0.95) | same |
| Ask | 7,538 | 0.97 ×13, 0.96 ×3 | 0.06168 | 0.06170 | +0.21 ± 0.56 (0.38) | +1.16 ± 0.83 (1.39) |
| Model `cal_p` | 6,629 | **0.95 ×15**, 0.94 ×1 | 0.07156 | 0.07125 | **−3.16 ± 0.71 (−4.46)** | +32.5 ± 7.8 (4.18) |

**Fixed-cap Brier on the same test legs:**

| Input | Cap 0.94 | 0.95 | 0.96 | 0.97 | 0.98 | 0.99 | none |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mid | 0.05672 | 0.05654 | 0.05642 | 0.05639 | 0.05638 | 0.05638 | 0.05638 |
| Ask | 0.06189 | 0.06178 | 0.06171 | 0.06166 | 0.06167 | 0.06168 | 0.06168 |
| Model | 0.07125 | 0.07124 | 0.07130 | 0.07142 | 0.07151 | 0.07156 | 0.07156 |

A cap never raises a leg into the 0.90 floor and never lowers one below it, so clipping changes **no selection at the 0.90 floor**. It only changes the joint probability used in parlay math. For a 10-leg ticket built from 0.98 model legs, the 0.95 cap moves the implied joint chance from 0.817 to 0.599. That is the right direction, because those legs hit 0.939.

### 4.5 Placed legs by class (T4), ask 0.90+, unique legs

| Class | n | Dates | Games | Ask | Hit | Brier ask | Clip − ask (z) | Cell − ask (z) | EB − ask (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | 380 | 6 | 46 | 0.935 | 0.889 | 0.0984 | +0.1 (1.09) | −11.1 ± 6.5 (−1.69) | **−9.1 ± 4.2 (−2.19)** |
| Player NO ceiling | 1,637 | 23 | 224 | 0.930 | 0.933 | 0.0620 | +0.5 (0.77) | +4.8 (1.27) | +1.7 (1.38) |
| Tail booster | 453 | 23 | 258 | 0.925 | 0.916 | 0.0767 | +0.1 (1.11) | +4.6 (0.67) | −0.5 (−0.29) |
| Unprotected YES prop | 592 | 27 | 158 | 0.928 | 0.924 | 0.0699 | −1.6 (−1.00) | +1.2 (0.86) | +1.1 (1.10) |
| Moneyline | 28 | 10 | 28 | 0.926 | 0.964 | 0.0369 | +0.3 (0.94) | +42 (0.94) | +8.7 (0.94) |
| All | 3,090 | 36 | 506 | 0.930 | 0.924 | 0.0699 | −0.0 (−0.01) | +2.4 (1.21) | −0.0 (−0.00) |

**The Protected EB gain is the 96c rule in disguise:**

| `*PROT` YES subset | n | Games | Ask | EB mean | Hit | Brier ask | Brier EB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ask 0.90–0.96 (vetoed by standing order) | 289 | 43 | 0.923 | 0.909 | 0.855 | 0.1291 | 0.1275 |
| Ask 0.96+ (allowed) | 91 | 34 | 0.974 | 0.955 | **1.000** | 0.0008 | 0.0022 |

**Selection effect** (EB p < 0.90 → drop):

- EB drops 93 Protected legs that hit 84.9% and keeps 287 that hit 90.2%.
- The 96c rule keeps 91 that hit 100%.
- For NO ceilings and tails, EB drops legs that hit as well as or better than the kept ones (95.0% vs 93.3%; 91.7% vs 91.6%), so the selection is noise.

**Compliant residual after the standing vetoes** (`*PROT` YES ≥ 0.96, non-NCAAB TAIL and ML):

| Set | n | Games | Dates | Ask | Hit | Brier ask | Brier clip | Brier EB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES 96c+ | 91 | 34 | 5 | 0.974 | 1.000 | 0.0008 | 0.0008 | 0.0022 |
| Tail booster (non-NCAAB) | 199 | 110 | 19 | 0.924 | 0.930 | 0.0652 | 0.0652 | 0.0653 |
| Moneyline (non-NCAAB) | 5 | 5 | 3 | 0.928 | 1.000 | 0.0058 | 0.0058 | 0.0058 |
| **All compliant** | 295 | 131 | 21 | 0.940 | **0.953** | 0.0443 | 0.0444 | 0.0448 |

### 4.6 Grouped validation: design effects (Kaggle season-grouped CV, transferred)

Gap y − mid at mid 0.90+:

| Sport | n | Games | Legs/game | Gap | SE naive | SE by game | SE by date | Design effect (game) | Effective n |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 3,249 | 112 | 29.0 | −0.06 pp | 0.44 | 0.46 | 0.39 | 1.09 | 2,994 |
| NCAAB | 4,821 | 656 | 7.3 | +0.06 | 0.33 | 0.45 | 0.43 | **1.86** | 2,591 |
| NHL | 478 | 104 | 4.6 | +1.04 | 1.15 | 1.33 | 1.47 | 1.35 | 354 |
| All | 8,548 | 872 | 9.8 | +0.07 | 0.26 | 0.32 | 0.22 | 1.50 | 5,693 |

NCAAB legs within a game move together: the side, total and spread are mechanically linked. Leg-level random-split validation would overstate NCAAB precision by a factor of about 1.9 in variance. The Kaggle lesson is to **validate by date and cluster by game**. That is already the board's practice, and this table gives the multipliers.

### 4.7 Slope walk-forward (T6), mid 0.90+ test legs

| Set | n | Dates | Games | Hit | Mid | Brier mid | Brier Platt | Brier EB Platt | Platt − mid (z) | EB − mid (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All cells | 6,465 | 16 | 619 | 0.939 | 0.938 | 0.05638 | 0.05656 | 0.05646 | +1.83 ± 0.94 (1.95) | +0.83 ± 0.37 (**2.25 worse**) |
| NCAAB total NO | 646 | 12 | 320 | 0.921 | 0.930 | 0.07225 | 0.07254 | 0.07236 | +2.91 ± 1.43 (2.04) | +1.09 ± 0.34 (**3.26 worse**) |
| NBA rebounds NO | 509 | 13 | 94 | 0.939 | 0.936 | 0.05766 | 0.05776 | 0.05778 | +1.04 ± 2.98 (0.35) | +1.18 ± 1.90 (0.62) |

A real slope over the 0.70–0.995 range does not imply a usable correction in the 90c+ tail. Both stable-slope cells are NO legs that the standing orders already exclude: NCAAB is off live tickets, and player NO ceilings are banned.

### 4.8 Dabble 16-leg accuracy

| Test | Legs | Dates | Result |
|---|---:|---:|---|
| Walk-forward clip on no-vig p (caps 0.70–1.0) | 455 | 16 | Cap 0.70 chosen on all 16 dates; Brier 0.22892 → 0.23027 (+13.5 ± 12.2 ×10⁻⁴, z 1.11 worse) |
| 70c+ band forward | 83 | 16 | Expected hits raw 65.1, clipped 58.1, actual 63 |
| 70c+ in-sample, by period | 71 early / 58 late | 6 / 7 | Early (before Nov 25) −18.6 pp; late −3.3 pp. The overstatement decays |

Clipping does not reorder legs, so it cannot change which 16 are chosen. Its only possible use, a more honest expected-clean figure, also fails forward. Slips stay exactly 16 legs, and the NHL slate still waits for goalie and injury reports (~2:30 PM PT).

---

## 5. Impact on winning each leg

| Area | Effect of the Dec 24 Findings on hit rate and calibration | Action |
|---|---|---|
| 90c+ legs (general) | Mid calibrated in every band (gap −1.0 to +0.7 pp). Cell offsets, EB, slopes and clips do not help forward | Keep `leg_p = mid` on tight quotes |
| `*PROT` star floors | Only the 96c threshold matters: 91/91 at 96c+ vs 85.5% below. EB lowers 96c+ legs for no gain | Keep Protected Picks on every ticket, `*PROT` on every YES prop, buy only at 96c+ |
| Right-tail / NO ceilings | NO ceilings calibrated at the ask up to 96c; the 96–98c band is −2.9 ± 1.3 pp. NBA rebounds NO has a stable slope of 0.83 but no forward gain | Ceiling traps stay banned. If a safer rung is capped, switch players; never step to a tighter rung |
| Tail-total / spread boosters | Calibrated (non-NCAAB 93.0% vs 92.4c ask). NCAAB total NO slope 0.78 is real but loses forward | No booster calibrator. Keep the existing NHL Over 9.5-type filters |
| Dabble 16 | Clipping and shrinkage fail forward; the early overstatement decayed | No change |
| Combo multiplier efficiency | Clipping matters only where `cal_p` enters joint math (top model bands overstate 2.6–4.9 pp). Leg-count markup is already closed (CLA-558) | Any `cal_p` path: clip at 0.95. The mid path needs nothing |
| Pre-bet / post-mortem audit | NCAAB design effect 1.86; NHL 1.35 | Every audit z must be game-clustered; random leg-level CV is not acceptable evidence |

---

## 6. Verdict table

| # | Hypothesis (from Findings) | Version(s) tested | Forward result | Verdict |
|---|---|---|---|---|
| H1 | Le: much of the cell-level variation is noise | Intercept noise share (mid, ask, model); slope noise share | Intercepts ≥ 100% noise on mid/ask, 86% on model; slopes 70% noise | **CONFIRMED** (descriptive) |
| H2 | Partial pooling of cell offsets recovers the real part | EB offset × 3 inputs; raw cell offset × 3; pooled offset × 3 | Mid: EB z +1.64, cell z +2.05 (worse); ask: EB = 0; model: helps but z +4.28 behind the mid | **REJECT** |
| H3 | Kaggle clipping improves high-p calibration | Trailing cap × 3 inputs (7 fixed caps descriptive) | Model −3.16 ×10⁻⁴ (z −4.46); mid/ask null | **REJECT** for mid/ask; model guard confirmed |
| H4 | Class-level calibrators for placed legs | Clip, cell, EB × 5 classes | Only `*PROT` EB z −2.19, dominated by the 96c rule; compliant residual null | **REJECT** |
| H5 | Per-cell slopes (Le) are worth fitting | Platt and EB-Platt × (all, two stable cells) | Worse than mid: z 1.95 / 2.25; NCAAB total NO z 3.26 | **REJECT** |
| H6 | Dabble legs benefit from clipping | Trailing cap | z 1.11 worse | **REJECT** |
| H7 | Grouped validation (Kaggle) | Design effects by sport | NCAAB 1.86, NHL 1.35, NBA 1.09 | **ADOPT as audit standard** (no model change) |
| — | Moshrefi last-minutes step; leg-count markup | Not retested | 26 tight quotes in window; markup closed by CLA-558 through Dec 26 | Remains closed |

---

## 7. Implementable output

### 7.1 Feature definitions

- `mid` = (ask + bid)/2 on the last pregame quote; `width` = ask − bid. A tight quote is width ≤ 2c (as in CLA-682).
- `cell` = `sport|family|side`. For placed legs, `cell` = `class|sport`, with class ∈ {PROT_YES, NO_CEIL, TAIL, YES_PROP, ML}.
- `gap_k` = mean(y − x) over training legs in cell k with x ∈ [0.90, 1); `v_k` = mean(x(1 − x)) / n_k.
- `noise_share` = mean_k(v_k) / Var_k(gap_k). `tau2` = max(Var_k(gap_k) − mean_k(v_k), 0).
- `split_half_r` = Pearson correlation across cells of gap on odd vs even dates (date index in the sorted list).
- `eb_offset_k` = gap_k · tau2 / (tau2 + v_k).
- `model_cap` = argmin over {0.94, 0.95, 0.96, 0.97, 0.98, 0.99, 1.0} of trailing Brier of min(cal_p, cap) on cal_p ≥ 0.90.
- `deff_game` = (game-clustered SE / naive SE)² of mean(y − x).

### 7.2 Thresholds (frozen)

- **Noise gate:** a cell family may carry any calibrator only if noise_share < 0.50 **and** split_half_r ≥ 0.50 on at least 10 training dates with ≥ 300 legs per half. Today: noise_share 1.33 and r −0.34, so the gate says **NOISE**.
- **Model guard:** where `cal_p` feeds joint-probability math, use min(cal_p, 0.95). Recompute the cap weekly on trailing dates. Today it is 0.95.
- **Protected:** `*PROT` YES at ask ≥ 0.96 only (unchanged). No EB or clip on Protected legs.

### 7.3 Pseudocode

```
for scoring_date D:
    train = legs with d < D and graded
    g = noise_share(train, x = mid, lo = 0.90)
    gate = PASS if g.noise_share < 0.50 and g.split_half_r >= 0.50 and dates(train) >= 10 else NOISE
    offsets, tau2 = eb_offsets(train, x = mid)        # shadow only
    cap = pick_cap(train, x = cal_p)                  # shadow; guard for model paths
    for leg on D:
        leg_p = mid                                   # production answer, always
        shadow.eb_mid = clamp(mid + offsets[cell], 0.005, 0.995)
        shadow.model_clip = min(cal_p, cap)
        verdict = KEEP_MID                            # until §7.5 passes
```

The prototype is implemented in `CLA-780_scripts/cla780_noise_gate_shadow.py` (stdlib only, with `--selftest`; never executed).

### 7.4 Shadow-output schema (`cla780.noise_gate.v1`, one JSON object per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla780.noise_gate.v1` |
| `d` | str | Slate date (PT) |
| `cell` | str | `sport|family|side` |
| `mid`, `ask` | float | Quote at build time |
| `leg_p` | float | Production leg probability (= mid) |
| `eb_mid_shadow` | float | mid + EB offset (shadow) |
| `eb_tau2` | float | Training tau² across cells |
| `model_clip_shadow` | float or null | min(cal_p, model_cap) |
| `model_cap` | float | Trailing-chosen cap |
| `noise_share`, `split_half_r` | float | Gate inputs on training data |
| `gate` | str | `PASS` / `NOISE` |
| `verdict` | str | `KEEP_MID` (only value until promotion) |

Example: `{"schema":"cla780.noise_gate.v1","d":"2026-12-29","cell":"nba|player_points|no","mid":0.945,"ask":0.95,"leg_p":0.945,"eb_mid_shadow":0.9452,"eb_tau2":0.0,"model_clip_shadow":0.95,"model_cap":0.95,"noise_share":1.33,"split_half_r":-0.34,"gate":"NOISE","verdict":"KEEP_MID"}`

### 7.5 Promotion criteria (all required; Blaine sign-off before anything goes live)

1. The noise gate passes on training data (§7.2).
2. Forward paired Brier vs the raw mid on the calibrator's cell has a **game-clustered t ≥ 3.0** over at least 10 new dates and 300 unique legs, and the date-clustered t is also ≥ 3.0.
3. It improves hit rate at the selection floor: legs kept at adjusted p ≥ 0.90 out-hit the legs the adjustment drops by at least 3 pp, with a game-clustered z ≥ 2.
4. It is not dominated by an existing standing rule on the same legs (for example the 96c Protected rule, the NCAAB exclusion or the NO-ceiling ban).
5. It is counted in the multiple-testing ledger (§8). One untouched holdout (Dec 27+) is opened only once, for the final check.
6. It is paper-tested on single contracts before any parlay use.

---

## 8. Multiple-testing ledger entry

```json
{"id":"CLA-780","date":"2026-12-28","family":"findings_2026-12-24_noise_share_eb_clip_slope",
 "versions_walk_forward":34,
 "versions_detail":{"eb_cell_pool_offsets":9,"clip_trailing":3,"dabble_clip":1,"placed_class_clip_cell_eb":15,"slope_platt_eb":6},
 "descriptive_only":{"fixed_caps":21,"noise_share_cells":5,"design_effects":4},
 "best_forward_vs_mid":{"what":"placed *PROT YES EB vs ask","z":-2.19,"dominated_by":"96c rule"},
 "model_guard":{"what":"min(cal_p,0.95)","z_vs_raw_model":-4.46,"z_vs_mid":4.18},
 "promotions":0,"status":"closed: per-cell/class calibrators, clipping and slopes on mid/ask"}
```

---

## 9. Red-team notes (Maya)

- **Noise share above 1** is possible with 14 cells: the sample variance of the gaps is itself noisy. The split-half r agrees (negative), and so does the walk-forward. Three independent views say the same thing.
- **Binomial noise understates the true noise.** Same-game clustering (§4.6) makes the noise share for NCAAB higher still. This only strengthens the reject.
- **The `*PROT` EB gain rests on 6 test dates and 46 games.** The 96c rule rests on the same dates: CLA-276/296 report 91/91. Neither has new forward dates here, because Dec 27+ is sealed.
- **Dabble has no slip timestamps or ask data.** The test uses the no-vig p only and ends Dec 11.
- **NFL, NCAAF and MLB** appear only as placed legs (small n). No tracked Kalshi panel exists for them, so none of the tracked-panel conclusions are measured in those sports.
- **Tail boosters** in the placed panel mix totals and spreads. The tracked panel has no `*PROT` designation, so Protected conclusions come from placed legs only.
- **Look-ahead check:** every cap, offset, tau² and Platt fit uses only dates before the test date. The bucket tables (§4.1) pool all dates and are descriptive only.

---

## 10. Files

| File | Purpose |
|---|---|
| `CLA-780_scripts/README.md` | Inputs, program skeletons, golden values |
| `CLA-780_scripts/t1_split_half.jsonl` | Intercept noise-share and per-cell halves |
| `CLA-780_scripts/t2_eb_wf.jsonl` | EB / cell / pooled offset walk-forward rows |
| `CLA-780_scripts/t3_clip_wf.jsonl` | Clip walk-forward summaries |
| `CLA-780_scripts/t4_placed_wf.jsonl` | Placed-class clip / cell / EB rows |
| `CLA-780_scripts/t5_slope_split.json` | Slope noise share |
| `CLA-780_scripts/t6_slope_wf.jsonl` | Slope walk-forward rows |
| `CLA-780_scripts/cla780_noise_gate_shadow.py` | Shadow prototype (not executed) |

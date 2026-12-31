# 00_FBQ-GB200-001-R3 — NBA 80–95% band situations: refill pass 3

**Lane:** A_band_situations (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Scope:** NBA only (`sport == "nba"`), price band `0.80 <= price < 0.95` in real distinct Kalshi ticket legs. No other sport pooled.
- **Data:** `real_distinct_legs.parquet` — discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 dates**; holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**. Supporting quote universe `kalshi_legs_85_95.csv.gz` NBA: **13,615 quotes, 393 games, 55 dates** (2026-10-21..2026-12-26, no holdout rows).
- **Variant count:** **2,706 new real-leg variants** (34 one-way new-dimension cells + 1,250 new-dimension cross cells + 1,382 pass-2-new-dimension × non-key-dimension cells + 31 pre-specified triples + 9 pre-specified composites) after skipping **548 duplicate masks** against pass-1/pass-2 formal ledgers (2,498 prior mask fingerprints loaded) and **4 small-n** variants. Plus **325 new Kalshi quote-universe variants**. **Total new formal tests = 3,031.** In addition, **46 real-leg red-team diagnostics**, **1 Kalshi red-team row**, and **36 composite drop-one/single-flag diagnostics** were logged separately (not in the formal BH family).
- **Multiplicity:** **11 of 2,706** new real-leg variants pass BH q=0.10 (**8 also pass Bonferroni**, alpha = 1.848e-05); **8** pass full discovery qualification (BH + fold-stable + n≥40 + ≥10 games + ≥4 dates + |edge|≥1.5pp + usable). **0 of 325 Kalshi new variants passed BH q=0.10.** No one-way new dimension survived BH.
- **Holdout (frozen before scoring):** **71** new rules frozen (SHA-256 `d645a7092a2ea8dd9e313e6b9b0b052c32e2353140d9960ccc4ce1d7d33bc2dd`), scored once on Dec 28–29. Conservative verdicts: **CONFIRMED = 0, NOT CONFIRMED = 66, INCONCLUSIVE = 5.** (Mechanical sign rule gave CONFIRMED = 1; the single such rule, the 7-flag composite, is downgraded to NOT CONFIRMED because the holdout result is non-significant, n=46 legs / 8 games / 2 dates; details below.) Candidate-pass rules only: INCONCLUSIVE 5, NOT CONFIRMED 3.
- **Baseline (80–95% band):** discovery hit **88.19%** vs price **88.52%** (edge **−0.33pp**, cluster p=0.570); holdout hit **92.08%** vs **90.27%** (edge **+1.82pp**, p=0.587, 10 games). The band remains approximately fairly priced.

### Strongest new discovery findings — and holdout outcome

- **7-flag exclusion composite** (`keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr)`): discovery **1,245 legs, 92.77% hit vs 89.90% price (+2.87pp, p=0.0003, 3/3 folds, BH pass q=0.10, LOGO worst +2.73pp, LODO worst +2.59pp)**. Holdout: **46 legs, 8 games, 2 dates, 93.48% vs 90.02% (+3.46pp, p=0.50)** — same sign, so it is the only frozen rule that passed discovery BH + all folds and replicated in direction on holdout, but holdout is small/non-significant and composition shifted sharply: 45 of the 46 holdout kept legs were `total`/`team_total` (+1 moneyline) because 138 of 240 holdout legs are `prot`; discovery kept legs were 936 prop_reb/3pt plus 212 totals and other props. **Conservative verdict: NOT CONFIRMED (watch-list risk filter, not a proven edge).**
- **Lead time 1–2h sub-cells** (new finer lead-time × role/home/spread cells): discovery signals are strong and BH-passing — `lead 1–1.5h AND home` n=187, 96.26% vs 89.25% (**+7.01pp**, 3/3 folds); `lead 1–2h AND spread 0–3` n=157, 96.82% vs 89.19% (**+7.62pp**, 2/2); `lead 1–2h AND home` n=336, 94.35% vs 89.06% (**+5.28pp**, 3/3); `lead 1–1.5h AND l5min 30–34` n=110, 97.27% vs 89.73% (**+7.55pp**, 3/3); `lead 1–2h AND start_rate sometimes AND price>=85` n=87, 97.70% vs 89.32% (**+8.38pp**, 2/2). **Holdout n is 1–9 legs / 2–4 games** (one rule has 0 rows); all are **INCONCLUSIVE**, and R2 already saw the broader `lead 1–2h` cell reverse on holdout (−7.48pp). Red-team shows the edge is concentrated in the earlier `1–1.5h` bin (+4.58pp, n=378, p=0.0012) vs `1.5–2h` (+1.42pp, n=287, p=0.53), while `2–3h` is −2.70pp (p=0.087). Treat as unconfirmed and fragile.
- **Missing-model artifact re-confirmed as invalid:** `mp missing AND totals AND price>=90` gives 85/85 hits in discovery (p<0.0001, BH pass) but holdout n=34 is 88.24% vs 91.29% (**−3.06pp**) → **NOT CONFIRMED**. The broader missing-model rows are +2.26pp discovery but 57% of them sit on one date; do not promote.
- **Capture-context case:** `f_slate_legs=1–30 AND band 92–95` (100% hit, n=49) and `f_ngame=1–5 AND spread 9–13` (100%, n=34) use capture-time slate/game leg counts, not strictly pregame-known in live use; both have 0 holdout rows → **NOT CONFIRMED**.
- **New one-way dimensions are null:** `f_mktgrp=totals` +2.98pp (p=0.21), `f_price_round5=round5` −1.56pp (p=0.24), `f_gap_rel`, `f_gap_abs`, `f_restfine`, `f_placedelay`, `f_dnp2` all near zero/non-significant; no one-way new dimension passed BH.
- **Red-team of earlier GB200-001 candidates (discovery only):**
  - `prot` is identical to the PROT product series (469 legs true/true), and is concentrated Dec 21–27 (787/795). Matched within market and price≥85: `prot` prop_3pt/reb −1.20pp (n=354) vs unprot +1.63pp (n=1,349); `prot` prop_pts −6.72pp (n=132) vs unprot −1.07pp (n=548). Still date-confounded and holdout reversed in R2 → **risk caution only**.
  - Prior BH keep cells persist in discovery (`price 92–95 & mp 80–85` +5.98pp, p=0.0001; `price 89–92 & gap 2–5c` +8.44pp, p=0.0006) but keep2 top-date share 35% and both were INCONCLUSIVE on R2 holdout; no new holdout claim here.
  - Composite drop-one flags (discovery only): removing `prot` lowers edge to +2.14pp, `sr_sometimes` +2.41pp, `live` +2.09pp, `prop_pts/ast` +2.09pp, `spread` +2.77pp, `mp<80` +2.69pp; removing `band80-85` raises edge to +3.02pp (but price drops to 88.50%). The 8-flag composite (adding `mp90–95`) reproduces R2's +3.53pp (n=887). The 7-flag edge is not driven by one flag, but is a family of avoid exclusions rather than a single causal signal.

### Kalshi 85–95 quote universe (discovery only, no holdout rows)

- **325 new variants** (new ask-round5/bid-band features × existing quote dimensions + 36 pre-specified 3-way cells): **0 pass BH q=0.10**; 84 fold-stable (not significant after correction).
- Red-team of the prior R2 BH cell `depth>=50 & quote>=12h`: still 30/30 hits vs ask 94.90% (+5.10pp), edge vs mid +5.72pp, LOGO/LODO +5.07pp, but only 7 dates, **90% of rows are ask=0.95**, 73% are `Total`, top date share 43%, and there are no holdout rows. **INCONCLUSIVE / NOT CONFIRMED** — not a ladder rule and not transferable to real ticket legs.
- Overall quote universe edge is −1.17pp vs ask (p=0.004) but only −0.14pp vs mid (p=0.72): most of the apparent "overpricing" is bid–ask spread cost, not probability error (consistent with R2).

## Candidate filters (frozen before the single holdout scoring pass)

Discovery edges are `hit − price` (1pp = 1c). Fold stability = 3 chronological discovery folds (F1 2026-10-21..11-13, F2 11-14..12-03, F3 12-08..12-27), valid fold n≥10, all valid folds same sign, min |edge| ≥0.5pp. Holdout = `is_holdout==1` (Dec 28–29), scored once after freezing. Verdict: discovery n<20 → INCONCLUSIVE; fails BH/fold-stability/deployable → NOT CONFIRMED; qualified but holdout n<10 or <3 games → INCONCLUSIVE; qualified and same sign and holdout p<0.10 → CONFIRMED; otherwise NOT CONFIRMED. `[capture-context]` and `[missing-model artifact]` rows are frozen but cannot be CONFIRMED.

| Sport | Rule | Discovery n / hit / price | Discovery edge (p) | Fold stability | Holdout n / games / hit / price | Holdout edge | Verdict |
|---|---|---|---:|---|---:|---:|---|
| NBA | f_leadmid=1-1.5h AND f_home_away=home | 187 / 96.26% / 89.25% | +7.01pp (p=<0.0001) | 3/3 (stable) | 3 / 3 / 66.67% / 89.67% | -23.00pp | **INCONCLUSIVE** |
| NBA | f_slate_legs=1-30 AND f_band=92-95 [capture-context] | 49 / 100.00% / 93.37% | +6.63pp (p=<0.0001) | 2/2 (stable) | 0 / 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | f_leadfine=1-2h AND f_spread=0-3 | 157 / 96.82% / 89.19% | +7.62pp (p=<0.0001) | 2/2 (stable) | 1 / 1 / 0.00% / 91.00% | -91.00pp | **INCONCLUSIVE** |
| NBA | f_ngame=1-5 AND f_spread=9-13 [capture-context] | 34 / 100.00% / 87.74% | +12.26pp (p=<0.0001) | 2/2 (stable) | 0 / 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | lead 1-2h pregame AND start_rate sometimes AND price>=85 | 87 / 97.70% / 89.32% | +8.38pp (p=<0.0001) | 2/2 (stable) | 4 / 2 / 100.00% / 89.75% | +10.25pp | **INCONCLUSIVE** |
| NBA | mp missing AND totals AND price>=90 (artifact check) [missing-model artifact] | 85 / 100.00% / 91.67% | +8.33pp (p=<0.0001) | 2/2 (stable) | 34 / 9 / 88.24% / 91.29% | -3.06pp | **NOT CONFIRMED** |
| NBA | gap 2-5c AND price 89-92 AND prop_3pt/reb | 31 / 100.00% / 89.74% | +10.26pp (p=<0.0001) | 1/1 (not stable) | 1 / 1 / 100.00% / 90.00% | +10.00pp | **NOT CONFIRMED** |
| NBA | mp 80-85 AND price 92-95 AND prop_pts/ast | 33 / 100.00% / 93.24% | +6.76pp (p=<0.0001) | 1/1 (not stable) | 5 / 2 / 100.00% / 92.60% | +7.40pp | **NOT CONFIRMED** |
| NBA | f_leadfine=1-2h AND f_home_away=home | 336 / 94.35% / 89.06% | +5.28pp (p=0.0002) | 3/3 (stable) | 9 / 4 / 66.67% / 89.00% | -22.33pp | **INCONCLUSIVE** |
| NBA | f_leadmid=1-1.5h AND f_l5min=30-34 | 110 / 97.27% / 89.73% | +7.55pp (p=0.0003) | 3/3 (stable) | 2 / 2 / 100.00% / 89.50% | +10.50pp | **INCONCLUSIVE** |
| NBA | keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr) | 1245 / 92.77% / 89.90% | +2.87pp (p=0.0003) | 3/3 (stable) | 46 / 8 / 93.48% / 90.02% | +3.46pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80) | 1430 / 92.31% / 89.90% | +2.41pp (p=0.0016) | 3/3 (stable) | 46 / 8 / 93.48% / 90.02% | +3.46pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85) | 1571 / 92.11% / 89.88% | +2.23pp (p=0.0021) | 3/3 (stable) | 46 / 8 / 93.48% / 90.02% | +3.46pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts/ast OR spread OR live) | 1924 / 90.44% / 88.47% | +1.96pp (p=0.0074) | 3/3 (not stable) | 46 / 8 / 93.48% / 90.02% | +3.46pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts/ast OR live) | 2114 / 90.02% / 88.28% | +1.74pp (p=0.0213) | 3/3 (not stable) | 86 / 10 / 90.70% / 89.73% | +0.97pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts/ast OR spread) | 2080 / 89.95% / 88.52% | +1.44pp (p=0.0472) | 3/3 (not stable) | 57 / 10 / 91.23% / 89.93% | +1.30pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts/ast OR mp<80) | 2080 / 89.95% / 88.41% | +1.54pp (p=0.0704) | 3/3 (stable) | 102 / 10 / 90.20% / 89.79% | +0.40pp | **NOT CONFIRMED** |
| NBA | keep NOT (prot OR prop_pts OR prop_ast) | 2283 / 89.58% / 88.33% | +1.25pp (p=0.1088) | 3/3 (not stable) | 102 / 10 / 90.20% / 89.79% | +0.40pp | **NOT CONFIRMED** |
| NBA | keep NOT (prop_pts/ast OR spread) | 2593 / 89.47% / 88.65% | +0.82pp (p=0.1906) | 3/3 (not stable) | 151 / 10 / 92.72% / 90.38% | +2.33pp | **NOT CONFIRMED** |
| NBA | f_gap_abs=0-1c AND f_market=team_total | 46 / 97.83% / 86.76% | +11.07pp (p=0.0051) | 2/2 (stable) | 14 / 5 / 100.00% / 88.36% | +11.64pp | **NOT CONFIRMED** |
| NBA | f_series=KXNBATOTAL AND f_spread=3-6 | 50 / 96.00% / 86.88% | +9.12pp (p=0.0112) | 2/2 (stable) | 3 / 2 / 100.00% / 92.00% | +8.00pp | **NOT CONFIRMED** |
| NBA | f_leadmid=3-4h AND f_band=80-83 | 54 / 90.74% / 82.09% | +8.65pp (p=0.0529) | 3/3 (stable) | 0 / 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | f_mpdef=model_only AND f_start_rate=never | 52 / 98.08% / 89.48% | +8.60pp (p=0.0034) | 2/2 (stable) | 10 / 6 / 100.00% / 89.50% | +10.50pp | **NOT CONFIRMED** |
| NBA | f_ngame_mkt=2 AND f_lead_h=1-3h [capture-context] | 62 / 96.77% / 88.34% | +8.44pp (p=0.0014) | 2/2 (stable) | 0 / 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | f_gap_rel=-5..-2% AND f_market=prop_3pt | 92 / 97.83% / 89.64% | +8.18pp (p=0.0027) | 2/2 (stable) | 8 / 6 / 100.00% / 91.25% | +8.75pp | **NOT CONFIRMED** |
| NBA | f_gap_rel=2..5% AND f_lead_h=0-1h | 51 / 96.08% / 87.98% | +8.10pp (p=0.0367) | 2/2 (stable) | 1 / 1 / 100.00% / 91.00% | +9.00pp | **NOT CONFIRMED** |
| NBA | f_series=KXNBATOTAL AND f_lead_h=3-8h | 55 / 94.55% / 86.56% | +7.98pp (p=0.0826) | 3/3 (stable) | 1 / 1 / 100.00% / 90.00% | +10.00pp | **NOT CONFIRMED** |
| NBA | f_gap_abs=6c+ AND f_band=83-86 | 70 / 70.00% / 85.19% | -15.19pp (p=0.0238) | 3/3 (stable) | 2 / 1 / 50.00% / 86.00% | -36.00pp | **NOT CONFIRMED** |
| NBA | f_leadmid=2-3h AND f_band=83-86 | 87 / 71.26% / 85.11% | -13.85pp (p=0.0041) | 3/3 (stable) | 0 / 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | f_restfine=4d+ AND f_model=80-85 | 55 / 72.73% / 85.82% | -13.09pp (p=0.0367) | 2/2 (stable) | 0 / 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | f_gap_rel=<-5% AND f_band=83-86 | 73 / 72.60% / 85.21% | -12.60pp (p=0.0226) | 3/3 (stable) | 2 / 1 / 50.00% / 86.00% | -36.00pp | **NOT CONFIRMED** |
| NBA | f_projgap=<-2 AND f_b2b=no_b2b | 73 / 76.71% / 88.71% | -12.00pp (p=0.0893) | 2/2 (stable) | 14 / 4 / 100.00% / 90.93% | +9.07pp | **NOT CONFIRMED** |
| NBA | f_injury=listed AND f_gap=-2..0c | 112 / 96.43% / 90.32% | +6.11pp (p=0.0015) | 2/2 (stable) | 42 / 10 / 95.24% / 90.67% | +4.57pp | **NOT CONFIRMED** |

**Discovery-qualified (candidate_pass) rules (8):**
- `f_leadmid=1-1.5h AND f_home_away=home` — discovery n=187, +7.01pp, p=<0.0001, folds 3/3; holdout 3 / 3 (66.67% vs 89.67%, -23.00pp, p=0.5687); **INCONCLUSIVE**
- `f_slate_legs=1-30 AND f_band=92-95` — discovery n=49, +6.63pp, p=<0.0001, folds 2/2; holdout 0 / 0; **NOT CONFIRMED**
- `f_leadfine=1-2h AND f_spread=0-3` — discovery n=157, +7.62pp, p=<0.0001, folds 2/2; holdout 1 / 1 (0.00% vs 91.00%, -91.00pp, p=nan); **INCONCLUSIVE**
- `lead 1-2h pregame AND start_rate sometimes AND price>=85` — discovery n=87, +8.38pp, p=<0.0001, folds 2/2; holdout 4 / 2 (100.00% vs 89.75%, +10.25pp, p=0.0849); **INCONCLUSIVE**
- `mp missing AND totals AND price>=90 (artifact check)` — discovery n=85, +8.33pp, p=<0.0001, folds 2/2; holdout 34 / 9 (88.24% vs 91.29%, -3.06pp, p=0.7905); **NOT CONFIRMED**
- `f_leadfine=1-2h AND f_home_away=home` — discovery n=336, +5.28pp, p=0.0002, folds 3/3; holdout 9 / 4 (66.67% vs 89.00%, -22.33pp, p=0.2264); **INCONCLUSIVE**
- `f_leadmid=1-1.5h AND f_l5min=30-34` — discovery n=110, +7.55pp, p=0.0003, folds 3/3; holdout 2 / 2 (100.00% vs 89.50%, +10.50pp, p=0.1488); **INCONCLUSIVE**
- `keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr)` — discovery n=1245, +2.87pp, p=0.0003, folds 3/3; holdout 46 / 8 (93.48% vs 90.02%, +3.46pp, p=0.4975); **NOT CONFIRMED**

Full 71-row frozen holdout table: `research/freebuff_runs/00_FBQ-GB200-001-R3_work/holdout_ledger_r3.csv`.

## Red-team diagnostics (discovery only)

| Diagnostic | n | Hit | Price | Edge | p (conservative) | Fold stable | LOGO worst | LODO worst | Top-date share |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| lead 1-2h pregame | 665 | 92.03% | 88.81% | +3.22pp | 0.0154 | yes | +2.90pp | +2.86pp | 19.40% |
| lead 1-1.5h pregame | 378 | 93.65% | 89.07% | +4.58pp | 0.0012 | no | +4.29pp | +4.23pp | 19.80% |
| lead 1.5-2h pregame | 287 | 89.90% | 88.47% | +1.42pp | 0.5347 | yes | +0.87pp | +0.87pp | 22.00% |
| lead 2-3h pregame | 567 | 86.24% | 88.95% | -2.70pp | 0.0865 | no | -1.80pp | -2.13pp | 18.90% |
| lead 3-4h pregame | 495 | 89.49% | 88.72% | +0.78pp | 0.5796 | no | +0.22pp | +0.33pp | 17.20% |
| lead 1-2h Dec only | 477 | 92.24% | 89.40% | +2.84pp | 0.0665 | no | +2.37pp | +2.25pp | 27.00% |
| lead 1-2h Nov only | 188 | 91.49% | 87.32% | +4.17pp | 0.1102 | yes | +3.51pp | +3.51pp | 23.90% |
| start_rate sometimes | 514 | 84.24% | 88.78% | -4.54pp | 0.0185 | yes | -3.93pp | -3.79pp | 13.60% |
| protected | 795 | 85.16% | 88.84% | -3.69pp | 0.0124 | no | -3.09pp | -3.29pp | 29.70% |
| prot Dec21-27 | 787 | 85.26% | 88.89% | -3.63pp | 0.0237 | no | -3.02pp | -3.22pp | 30.00% |
| unprot Dec21-27 | 965 | 88.29% | 88.05% | +0.24pp | 0.8735 | no | -0.23pp | -0.48pp | 38.90% |
| unprot prop_3pt/reb price>=85 | 1349 | 91.55% | 89.92% | +1.63pp | 0.0461 | yes | +1.51pp | +1.41pp | 13.60% |
| prot prop_3pt/reb price>=85 | 354 | 89.27% | 90.47% | -1.20pp | 0.3499 | no | -0.80pp | -0.32pp | 33.90% |
| unprot prop_pts price>=85 | 548 | 88.87% | 89.94% | -1.07pp | 0.3888 | no | -0.65pp | -0.36pp | 15.30% |
| prot prop_pts price>=85 | 132 | 82.58% | 89.30% | -6.72pp | 0.0716 | no | -5.39pp | -4.27pp | 33.30% |
| prior keep1 price 92-95 & mp 80-85 | 93 | 98.92% | 92.95% | +5.98pp | 0.0001 | yes | +5.91pp | +5.59pp | 19.40% |
| prior keep2 price 89-92 & gap 2-5c | 57 | 98.25% | 89.81% | +8.44pp | 0.0006 | yes | +8.30pp | +7.62pp | 35.10% |
| mp missing & totals | 97 | 100.00% | 90.77% | +9.23pp | 0.0 | yes | +9.02pp | +8.88pp | 56.70% |
| mp missing & not totals | 521 | 89.25% | 88.29% | +0.97pp | 0.4883 | no | +0.71pp | +0.34pp | 18.00% |
| band 80-85 | 786 | 80.15% | 82.26% | -2.11pp | 0.2389 | no | -1.66pp | -0.85pp | 13.50% |
| band 80-85 excl pts/ast | 534 | 81.46% | 82.25% | -0.79pp | 0.6786 | no | -0.30pp | +0.41pp | 14.20% |
| prior all-8 avoid composite kept | 887 | 92.78% | 89.25% | +3.53pp | 0.0002 | yes | +3.36pp | +3.18pp | 19.10% |

### Composite drop-one-flag diagnostics (discovery only)

| Composite | n | Hit | Price | Edge | p (conservative) | LOGO worst | LODO worst |
|---|---:|---:|---:|---:|---:|---:|---:|
| composite_7flag_kept | 1245 | 92.77% | 89.90% | +2.87pp | 0.0003 | +2.73pp | +2.59pp |
| drop_flag_prot | 1581 | 92.16% | 90.02% | +2.14pp | 0.0022 | +2.02pp | +1.89pp |
| drop_flag_sr_sometimes | 1430 | 92.31% | 89.90% | +2.41pp | 0.0016 | +2.30pp | +2.15pp |
| drop_flag_live | 1363 | 92.00% | 89.91% | +2.09pp | 0.0083 | +1.94pp | +1.79pp |
| drop_flag_mp_lt80 | 1375 | 92.58% | 89.89% | +2.69pp | 0.0003 | +2.56pp | +2.43pp |
| drop_flag_prop_pts_ast | 1868 | 92.02% | 89.93% | +2.09pp | 0.0019 | +1.94pp | +1.83pp |
| drop_flag_band80_85 | 1521 | 91.52% | 88.50% | +3.02pp | 0.0003 | +2.88pp | +2.76pp |
| drop_flag_spread | 1355 | 92.62% | 89.85% | +2.77pp | 0.0005 | +2.62pp | +2.48pp |
| composite_plus_mp90_95 | 887 | 92.78% | 89.25% | +3.53pp | 0.0002 | +3.36pp | +3.18pp |
| composite_8flag_kept | 887 | 92.78% | 89.25% | +3.53pp | 0.0002 | +3.36pp | +3.18pp |

## Data traps and caveats

1. **Holdout is tiny and already looked at:** 240 legs, 10 games, 2 dates; this is the third GB200-001 pass on the same Dec 28–29 holdout and other lanes also scored it (shared look). Treat holdout as contaminated/provisional. Holdout is high-scoring (+1.82pp baseline), so any rule with holdout n<10 or <3 games is INCONCLUSIVE.
2. **Holdout composition differs from discovery:** 138/240 holdout legs are `prot` (vs 795/4,208 discovery); after the 7-flag composite, 45/46 kept holdout legs are totals/moneyline while discovery kept props + totals. The composite's +3.46pp holdout replication is therefore mostly a totals result, not a prop result. Do not read it as confirmation of the prop-side discovery edge.
3. **Capture-context features** (`slate_legs`, `ngame_mkt`, `ngame`, `ntix`, `nprior`, `pglevels`, `pprior`) are extract-time ordering/count fields, not strictly pregame-known in live deployment; all variants using them are flagged non-deployable and cannot be CONFIRMED.
4. **Model coverage artifacts:** `model_p` is missing 0% on some dates and ~100% on others (Dec 17/18/21/22 have 0% coverage; Dec 23/25 100%). Missing-model totals cells are 100%-hit artifacts concentrated on late dates; excluded from promotion.
5. **Multiple testing:** 2,706 real + 325 Kalshi formal variants; BH q=0.10 and Bonferroni applied within each family. 548 candidate masks duplicated pass-1/pass-2 formal tests and were skipped (logged in discovery ledger skip list); 46 red-team + 36 composite diagnostics are descriptive, not in the BH family. Every variant is in the local multiple-testing ledgers.
6. **Lead-time fragility:** `lead 1–2h` was the R2 top discovery signal and reversed on the R2 holdout (−7.48pp); R3 finer cells (`1–1.5h`) are discovery-strong but holdout n is ≤9. Do not deploy on the strength of discovery alone.
7. **No synthetic-zero-vig claims:** all edges use real Kalshi ticket prices or real Kalshi 85–95 asks; `fs_parlay_legs.parquet` was not used (its band rows are overwhelmingly zero-vig `translated_main_fair` and banned per CoS-064); no maker-priced ROI/EDGE claim is made; no `.db` files opened; no live services/processes touched; no bets/orders.
8. **Sport pooling:** none — all analyses NBA only.

## Bottom line for the 4:30 AM ladder

No NBA 80–95% per-leg situation filter is statistically confirmed. The band is roughly fairly priced (discovery −0.33pp; holdout +1.82pp). The strongest discovery-robust construct is the 7-flag exclusion composite (`keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr)`): discovery +2.87pp over 1,245 legs across 36 dates, 3/3 folds, BH q<0.10, LOGO/LODO +2.7pp; holdout +3.46pp over only 46 legs/8 games/2 dates (p=0.50) and 45/46 kept holdout legs were totals because most holdout props were protected. Use it as a **soft risk filter/watch-list**, not a proven edge. The lead-time 1–2h cells are discovery-strong but holdout-thin and previously reversed; do not deploy alone. Existing avoid flags (`prot`, unstable role, live, mp<80, prop_pts/ast, 80–85 band) remain risk cautions only; Kalshi quote-universe BH cells are fragile (7 dates, ask=0.95-heavy) and do not transfer to real ticket legs.

## Evidence / files

Work directory: `research/freebuff_runs/00_FBQ-GB200-001-R3_work/`

| File | Content |
|---|---|
| `r3_defs.py`, `base_defs.py` | NBA-only loaders, R2 features + new R3 features, cluster game/date stats, folds, BH |
| `scan_r3.py`, `discovery_ledger_real.csv`, `discovery_summary.json`, `discovery_stdout.txt` | Discovery scan: 2,706 new real-leg variants + 325 Kalshi variants; BH/Bonferroni, folds |
| `multiple_testing_ledger_001r3_real.jsonl`, `multiple_testing_ledger_001r3_kalshi.jsonl`, `multiple_testing_ledger_001r3_diagnostics.jsonl` | Full per-variant multiple-testing ledgers |
| `redteam_diagnostics.csv`, `redteam_composites_r3.csv`, `kalshi_redteam_r3.csv` | Red-team discovery diagnostics and composite drop-one checks |
| `freeze_r3.py`, `frozen_rules.json`, `frozen_rules.sha256`, `frozen_robustness.csv`, `freeze_stdout.txt` | Frozen 71-rule set + LOGO/LODO robustness (SHA-256 `d645a7092a2ea8dd9e313e6b9b0b052c32e2353140d9960ccc4ce1d7d33bc2dd`) |
| `holdout_r3.py`, `holdout_eval_r3.json`, `holdout_ledger_r3.csv`, `holdout_stdout.txt` | Single holdout scoring pass (Dec 28–29), verdicts |

Inputs read (read-only): `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`. Earlier reports/ledgers read for dedup: `lane_reports/GB200-001.md`, `lane_reports/00_FBQ-GB200-001-R2_nba_A_band_s.md`, `lane_reports/00_FBQ-GB200-007-R2_refill3.md`, R1/R2 real ledgers. No prediction dumps created; only compact ledgers/JSON/markdown/scripts remain. No files overwritten.

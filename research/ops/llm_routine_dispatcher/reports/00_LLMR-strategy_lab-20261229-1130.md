# Strategy Lab Cycle — 2026-12-29 1130 PT

**Cycle:** SLQ-090 (paused-routine offload)  
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; parlay construction only  
**Data cutoff:** evaluation data ends 2026-12-26. The single 2026-12-27 row in the source panel is excluded.  
**Mode:** research and analysis only. No bets, no RFQs, no live-model edits, no recorder or process changes, no SQLite opened, no credentials read, no git commit or push.  
**Rules in play:** Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.  
**Outputs:**
- `research/freebuff_runs/slq090_strategy_lab_parlay_construction_wf.py`
- `research/freebuff_runs/slq090_strategy_lab_parlay_construction_wf.json`
- `research/freebuff_runs/00_LLMR_strategy_lab_20261229_1130_variant_ledger.csv`

---

## 1. Bottom line

**No strategy in this cycle earns a nomination. All four are KILL for OOS evidence.**

- I tested 23 pre-declared construction arms across 4 strategies on the Dec-2026 F3 real-ask panel: 21 ET dates, 58,784 eligible leg-sides, 30,220 tickers. Coverage gate = PASS (15+ dates, 23k+ legs).
- **Primary OOS test (13 ET dates, Dec 11-26, 3,250 tickets per arm on all sports):** 0 cells have a positive ROI CI lower bound above 0. 21 of 46 test cells are BH q <= 0.05, and **all 21 are negative**.
- **Leg count:** ROI falls monotonically with more legs. k=2 is -6.3%, k=5 is -31.5%, k=8 is -83.3%, k=12 is -100%. Calibration stays near 0 in every k arm (hit - product of asks within +/-0.3pp), so the loss comes from fee and variance drag, not from market mispricing. **KILL.**
- **Correlation limits:** All arms are negative. Capping 2 legs per game at k=3 makes calibration worse (-1.49pp, CI [-2.80, -0.11]). Same-game pair and same-sport concentration add no positive value. Previous-cycle positive point estimates on the non-NCAAB universe do not replicate as positive. **KILL.**
- **Tier mix / anchor-booster:** Every k=5 mix loses money. All-anchor k=5 loses least (-7.22%, CI [-10.04, -4.37], q=0.0025) but is still significantly negative and is 2.60pp overpriced on calibration (hit < product of asks). **KILL.**
- **Model-gap guardrail:** Drop-max-gap and drop-min-gap are both negative. The F3 rank diagnostic does not replicate the placed-ticket winner's curse: rank-1 top-gap legs show hit - ask **+4.09pp** (CI [-4.45, +13.58]), not the -5.89pp from FBQ-AC1228-7. Top-3 gap tickets show +3.26% point ROI but CI [-32.95, +57.74], p=0.903, q=0.948. **KILL.**
- **Near-miss / inverse-line:** Already killed by prior studies (FBQ-FS-20261228-1901-0033, 0809-0009, 1733-0019). I did not re-test it and counted no new variants for it. I report the inverse side for every new arm: inverse-side leg ROI is negative in every non-inverse arm (-1.05% to -24.09%), and inverse ticket mirrors (`inv_lc_k3`, `inv_lc_k5`) are negative (-13.36% and -32.16% on all sports).

**Mechanism read:** The F3 real-ask market is calibrated at the ticket-product level. The hit rate tracks the product of asks to within a few tenths of a percentage point at every leg count. Kalshi's exact taker fee plus the product's high variance sink every construction. No construction trick in this cycle creates positive OOS ROI.

---

## 2. Review of recent Strategy Lab and research findings

| Source | What it already showed | Effect on this cycle |
|---|---|---|
| **SLQ-089** (2026-12-28 1130 PT, `slq089_strategy_lab_parlay_construction_wf.json`) | 55 cells on the same F3 panel (train Dec 3-10, test Dec 11-26). Tier mix (S1) all negative OOS: `pure_mid_k3` -9.95%, `anchor2_booster3` -21.87%, `anchor1_booster2_k3` -10.70%, `anchor2_booster4_k6` -26.04%, `inverse_anchor2_booster3` -9.50%. Correlation (S2) all negative OOS: `corr_cross_game_k3` -20.32%, `corr_cap2_k3` -16.90%, `corr_cap3_k3` -13.60%, `corr_samegame_pair_k3` -11.04%, `corr_sameplayer_pair_k3` -8.03%. Near-miss (S3): `nm_all_prop` -15.25%, `nm_high_q` +0.88% with CI [-50.95%, +62.75%]. Non-NCAAB positive points on test (`pure_mid_k3` +1.13% CI [-19.86, +25.42], `corr_cap2_k3` +4.16%, `corr_samegame_pair_k3` +5.87%) all have CIs spanning zero. | I extended leg count to a full k sweep, re-tested correlation limits at k=3 and k=5 with more arms, extended tier mix to k=5, and added the model-gap guardrail. I did not re-run the killed near-miss q test. |
| **SLQ-086 / DISC-003** (RFQ haircut by leg count) | SLQ-086: 2-8 leg RFQ curve is TOO SHORT (0 quote-matched fills at <=10 min; 3 at <=30 min). DISC-003: no pre-2026 multi-leg quote panel; 2026-only fallback test has 10 distinct fill days (<14) and fails all spline-beats-baseline gates. | I still report a RFQ cost multiplier sensitivity (1.0854x and 1.20x) on every arm, but I make no RFQ-quote claim. |
| **FBQ-AC1228-7** (marginal max-gap leg) | Placed tickets Nov 10-Dec 27: top-gap leg hit 74.09% vs ask 79.98% (-5.89pp), rest -0.17pp; ticket-cluster CI [-10.41, -1.27]pp; game CI [-14.29, +1.61]pp; date CI [-11.76, +0.02]pp. Not fee-adjusted ROI. Nominated as a construction guardrail only. | I tested the drop-max-gap, drop-min-gap, top-3, bottom-3 and rank-profile rules on F3 real-ask ticket legs. |
| **FBQ-FS-20261228-1901-0033 / 0809-0009 / 1733-0019** (near-miss line inversion) | 0033: pregame-observable inversion rules primary OOS n=19,578 hit 51.56%, post-fee ROI -8.46% (CI [-9.67, -7.17]); extended union n=34,949 ROI -8.11%; all strategy BH q >= 0.25. 1733-0019: near-miss game-line V81-V92 all negative. | Near-miss line inversion is carried as **KILL**. I report inverse-side leg ROI and inverse ticket mirrors for the new arms. |
| **FBQ-009 / FBQ-016 / FBQ-017** (optimizer, cross-sport split, ticket architecture) | FBQ-009: no optimizer cell beats independence; `HYBRID_2G` result is a nested-ladder artifact and not executable. FBQ-016: split 3-sport mega-tickets into single-sport tickets and cap exposure at 1x (execution/risk fix; RFQ 3-sport median fill/fair 0.514 vs 1-sport 0.860). FBQ-017: all ticket-architecture ROI negative after fees. | Supports testing sport concentration and correlation caps on real asks. |
| **Edge Research 0615** (2026-12-29) | 0 theories passed OOS; ER3-02 max-gap guardrail nominated; ER3-01 same-player multi-stat stacks are product-of-asks candidates only, with no real combo quote. | This cycle stays research-only and makes no edge claim. |

---

## 3. Data, coverage, and guardrails

**Source panel:** `research/freebuff_runs/fbq880_work/f3_panel.parquet` (real Kalshi pregame asks joined from `quote_time_log` and settled against `results.jsonl`; ET `slate_date`).

| Check | Result |
|---|---|
| ET dates (through 2026-12-26) | 21 dates, 2026-12-03..2026-12-26 |
| Leg-side rows after filters | 58,784 |
| Tickers | 30,220 |
| Sports (leg rows) | NBA 28,980; NCAAB 25,014; NHL 4,790 |
| Coverage gate | PASS (21 ET dates >= 15; 58,784 legs >= 23k) |
| Price source | real Kalshi ask; `translated_main_fair_used = 0` |
| Filters | `spread <= 0.05`; `ask in [0.05, 0.99]`; `pregame = True`; `ask_valid = True`; `hit in {0, 1}` |
| Excluded dates | 2026-12-27 (post-cutoff); 2026-11-28/29 (barred; not in panel) |
| Split | train: 2026-12-03..2026-12-10 (8 dates); test: 2026-12-11..2026-12-26 (13 dates; 11 non-NCAAB dates) |
| Model coverage | NBA props and NHL points ~100%; NCAAB game lines ~73-86% |
| Guardrails | no SQLite opened; no raw prediction dumps written; no maker claim, so `maker_fill_simulator.py` was not needed; no existing report overwritten |

**Evaluation method (matches SLQ-089):**
- For each ticket: `A = product(leg asks)`. Exact Kalshi taker fee `ceil(0.07 * A * (1-A) * 100) / 100` on the ticket price. `ROI = (win - (A + fee)) / (A + fee)`.
- Cost sensitivity: `cost = A * 1.0854 + fee` and `cost = A * 1.20 + fee` (RFQ haircut proxies).
- Calibration: `hit_rate - mean(A)` (ask calibration, pp) and, where all legs have `model_p`, `hit_rate - mean(product(model_p))` (model calibration, pp).
- Date-clustered bootstrap: 1,000 draws over ET slate dates; two-sided t-test on per-date mean ROI; BH and Holm applied across the 46 OOS test cells.
- Ticket sampling: 250 tickets per date per arm, fixed seed `20261229`; no duplicate ticker, no duplicate ladder (`game|entity|series`), cap per game as stated.
- Primary universe: all sports. Secondary universe: NBA + NHL only (`live_no_ncaab`).

---

## 4. Strategy A — Leg-count frontier (untested on F3 real asks)

**Rule:** mid-ask band [0.35, 0.65), max 1 leg per game, distinct ladders, k legs. Inverse mirror: flip every leg to the opposite side of the same line.

| Arm | Universe | n tickets | dates | hit rate | cal gap (hit-A) | ROI | 95% CI | t (date) | BH q | verdict |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| `lc_k2` | all sports | 3,250 | 13 | 23.66% | +0.05pp | -6.26% | [-14.55%, +1.92%] | -1.43 | 0.229 | KILL |
| `lc_k2` | live no NCAAB | 2,750 | 11 | 22.84% | +0.32pp | -3.90% | [-19.16%, +13.22%] | -0.45 | 0.759 | KILL |
| `lc_k3` | all sports | 3,250 | 13 | 11.72% | +0.27pp | -7.38% | [-18.02%, +4.76%] | -1.14 | 0.334 | KILL |
| `lc_k3` | live no NCAAB | 2,750 | 11 | 11.45% | +0.87pp | **+2.92%** | [-11.43%, +18.52%] | +0.36 | 0.799 | KILL (CI spans 0) |
| `lc_k4` | all sports | 3,250 | 13 | 5.57% | -0.03pp | -18.55% | [-34.75%, -2.28%] | -2.09 | 0.089 | KILL |
| `lc_k5` | all sports | 3,250 | 13 | 2.55% | -0.11pp | -31.45% | [-50.24%, -9.61%] | -3.01 | 0.025 | KILL |
| `lc_k6` | all sports | 3,000 | 12 | 1.17% | -0.17pp | -54.65% | [-67.96%, -41.04%] | -7.65 | <0.001 | KILL |
| `lc_k8` | all sports | 3,000 | 12 | 0.23% | -0.07pp | -83.25% | [-93.42%, -69.81%] | -12.55 | <0.001 | KILL |
| `lc_k12` | all sports | 2,750 | 11 | 0.00% | -0.02pp | -100.0% | [-100.0%, -100.0%] | n/a | 1.000 | KILL |
| `inv_lc_k3` | all sports | 3,250 | 13 | 14.40% | -0.50pp | -13.36% | [-19.21%, -7.46%] | -4.26 | 0.003 | KILL |
| `inv_lc_k5` | all sports | 3,250 | 13 | 3.69% | -0.59pp | -32.16% | [-43.57%, -18.80%] | -4.99 | 0.002 | KILL |

**Paired test:** `lc_k12 - lc_k3` ROI = -93.86pp, CI [-107.69, -80.42].  
**Calibration:** Hit tracks product of asks within +/-0.9pp in every arm. Model calibration (hit - product model_p): +2.11pp for `lc_k2` on all sports, +2.45pp for `lc_k3` on live no NCAAB, where model coverage is high; other arms have low model coverage.  
**Inverse leg side:** Mean inverse-side leg ROI is negative in all arms (-1.03% to -7.59%).  
**RFQ haircut sensitivity:** At 1.0854x cost, all-sports k=2 ROI is -13.14%, k=3 -14.05%, k=5 -35.35%; at 1.20x, k=2 -20.93%, k=5 -39.93%.  
**Verdict: KILL.** Shorter tickets lose less, but no k has positive ROI with a positive CI lower bound. The best point (k=3, non-NCAAB, +2.92%) has CI [-11.43%, +18.52%] and 11 dates.

---

## 5. Strategy B — Correlation-limit extension (inconclusive from SLQ-089)

**Rule:** mid-ask band [0.35, 0.65). Compare cap 2 legs per game at k=3 and k=5, a forced same-game pair at k=5, and sport concentration (all 5 legs from one sport vs at least 2 sports with max 3 per sport).

| Arm | Universe | n tickets | dates | hit rate | cal gap | ROI | 95% CI | t | BH q | verdict |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| `cap2_k3` | all sports | 3,250 | 13 | 10.31% | -1.22pp | -18.06% | [-25.14%, -9.77%] | -4.56 | 0.003 | KILL |
| `cap2_k3` | live no NCAAB | 2,750 | 11 | 11.16% | +0.47pp | -3.77% | [-20.02%, +13.57%] | -0.42 | 0.768 | KILL |
| `cap2_k5` | all sports | 3,250 | 13 | 2.86% | +0.21pp | -25.40% | [-44.74%, -5.99%] | -2.46 | 0.059 | KILL |
| `cap2_k5` | live no NCAAB | 2,750 | 11 | 2.98% | +0.65pp | -14.73% | [-49.71%, +26.44%] | -0.74 | 0.563 | KILL |
| `samegame_pair_k5` | all sports | 3,250 | 13 | 2.31% | -0.32pp | -37.41% | [-53.94%, -21.83%] | -4.65 | 0.003 | KILL |
| `samegame_pair_k5` | live no NCAAB | 2,250 | 9 | 2.40% | +0.16pp | -34.07% | [-54.86%, -10.75%] | -2.97 | 0.039 | KILL |
| `same_sport_k5` | all sports | 3,250 | 13 | 1.85% | -0.83pp | -52.13% | [-63.46%, -41.02%] | -8.85 | <0.001 | KILL |
| `cross_sport_k5` | all sports | 2,500 | 10 | 2.44% | -0.21pp | -40.39% | [-56.71%, -25.00%] | -4.71 | 0.003 | KILL |

**Paired contrasts (all sports, test):**
- `cap2_k3 - lc_k3`: ROI -10.68pp, CI [-22.87, +0.23]; calibration -1.49pp, CI [-2.80, -0.11] (worse).
- `cap2_k5 - lc_k5`: ROI +6.05pp, CI [-9.71, +23.10].
- `samegame_pair_k5 - lc_k5`: ROI -5.96pp, CI [-23.47, +12.78].
- `same_sport_k5 - cross_sport_k5`: ROI -11.96pp, CI [-28.10, +5.02].
- `cross_sport_k5 - lc_k5`: ROI -6.19pp, CI [-30.33, +17.40].

**Inverse leg side:** negative in all arms (-0.34% to -7.81%).  
**Verdict: KILL.** No cap or concentration rule creates positive OOS ROI. The SLQ-089 non-NCAAB positive points do not survive replication; `lc_k3` is the only positive point in this block (+2.92%, CI spans 0).

---

## 6. Strategy C — Tier mix / anchor-booster at k=5 (inconclusive extension)

**Rule:** anchor ask [0.85, 0.98), mid ask [0.35, 0.65), max 1 leg per game, distinct ladders. Compare pure mid k=5 (`lc_k5`, from Strategy A) with all-anchor and anchor+mid mixes.

| Arm | Universe | n tickets | dates | hit rate | cal gap | ROI | 95% CI | t | BH q | verdict |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| `lc_k5` (pure mid) | all sports | 3,250 | 13 | 2.55% | -0.11pp | -31.45% | [-50.24%, -9.61%] | -3.01 | 0.025 | KILL |
| `anchor_only_k5` | all sports | 3,250 | 13 | 59.60% | -2.60pp | -7.22% | [-10.04%, -4.37%] | -4.56 | 0.003 | KILL |
| `anchor_only_k5` | live no NCAAB | 2,500 | 10 | 56.48% | -4.17pp | -10.14% | [-17.58%, -2.55%] | -2.56 | 0.059 | KILL |
| `a1m4_k5` | all sports | 3,250 | 13 | 5.29% | +0.20pp | -16.05% | [-29.09%, -4.10%] | -2.39 | 0.060 | KILL |
| `a2m3_k5` | all sports | 3,250 | 13 | 8.77% | -0.69pp | -21.92% | [-30.07%, -12.76%] | -4.67 | 0.003 | KILL |
| `a3m2_k5` | all sports | 3,250 | 13 | 17.26% | -0.50pp | -7.82% | [-17.96%, +2.14%] | -1.43 | 0.229 | KILL |

**Paired contrasts vs `lc_k5` (all sports, test):**
- `anchor_only_k5 - lc_k5`: ROI +24.23pp, CI [+3.15, +43.90]; calibration -2.49pp, CI [-4.62, -0.49] (worse).
- `a3m2_k5 - lc_k5`: ROI +23.63pp, CI [+1.73, +42.43].
- `a1m4_k5 - lc_k5`: ROI +15.40pp, CI [-1.20, +33.08].
- `a2m3_k5 - lc_k5`: ROI +9.53pp, CI [-6.33, +25.43].

**Calibration note:** `anchor_only_k5` is 2.60pp overpriced on average (hit 59.60% vs product of asks 62.20%), and model calibration is +8.92pp (model understates anchor hit rate). The market ask is still above the realized hit rate, and the exact fee pushes ROI negative.  
**Inverse leg side:** negative in all arms (-8.5% to -24.1%; `anchor_only_k5` inverse -24.09%).  
**Verdict: KILL.** The positive ROI differences vs pure-mid k=5 come from a much larger ticket price (less fee and variance drag), not from positive expected value. Every mix remains negative, and anchor calibration is worse.

---

## 7. Strategy D — Model-gap construction guardrail (new ticket-level test of FBQ-AC1228-7)

**Rule:** model-eligible mid-band legs (ask [0.35, 0.65), `model_p` present), max 1 leg per game. Sample 6-leg base sets. Gap = `model_p - ask`. Derive 5-arm sets from the same base sets: all 6, drop the max-gap leg, drop the min-gap leg, keep the top-3 gap legs, keep the bottom-3 gap legs. The rank diagnostic uses every base leg ranked 1..6 by gap.

| Arm | Universe | n tickets | dates | hit rate | cal gap | ROI | 95% CI | t | BH q | verdict |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| `gap_all_k6` | all sports | 3,000 | 12 | 1.17% | -0.17pp | -54.63% | [-71.20%, -38.19%] | -6.25 | 0.001 | KILL |
| `gap_dropmax_k5` | all sports | 3,000 | 12 | 2.20% | -0.35pp | -42.90% | [-59.30%, -26.30%] | -4.83 | 0.003 | KILL |
| `gap_dropmin_k5` | all sports | 3,000 | 12 | 3.07% | +0.22pp | -22.62% | [-51.49%, +12.23%] | -1.35 | 0.255 | KILL |
| `gap_top3_k3` | all sports | 3,000 | 12 | 16.30% | +2.05pp | +3.26% | [-32.95%, +57.74%] | +0.12 | 0.948 | KILL (CI spans 0) |
| `gap_bottom3_k3` | all sports | 3,000 | 12 | 7.57% | -1.77pp | -28.80% | [-51.75%, -6.12%] | -2.43 | 0.060 | KILL |
| `gap_top3_k3` | live no NCAAB | 2,000 | 8 | 13.00% | -1.15pp | -13.70% | [-28.12%, -0.56%] | -1.75 | 0.173 | KILL |
| `gap_bottom3_k3` | live no NCAAB | 2,000 | 8 | 7.75% | +0.46pp | -3.10% | [-45.45%, +42.78%] | -0.12 | 0.948 | KILL |

**Paired contrasts (all sports, test):**
- `gap_dropmax_k5 - gap_all_k6`: ROI +11.72pp, CI [-1.60, +27.91] (k differs 5 vs 6, so not a pure rule contrast).
- `gap_dropmin_k5 - gap_all_k6`: ROI +32.00pp, CI [+4.96, +65.51] (k differs 5 vs 6).
- `gap_dropmax_k5 - gap_dropmin_k5`: ROI -20.28pp, CI [-58.03, +10.95]; calibration -0.58pp, CI [-2.22, +0.65].
- `gap_top3_k3 - gap_bottom3_k3`: ROI +32.07pp, CI [-25.88, +109.61]; calibration +3.82pp, CI [-4.48, +13.54].

**Rank diagnostic (all sports, test, 3,000 base legs per rank):**

| Gap rank | hit | ask | model_p | gap | hit - ask | 95% CI | hit - model |
|---:|---:|---:|---:|---:|---:|---|---:|
| 1 (top gap) | 56.87% | 52.77% | 75.75% | +0.2297 | **+4.09pp** | [-4.45, +13.58] | -18.88pp |
| 2 | 55.20% | 53.90% | 66.30% | +0.1244 | +1.31pp | [-3.90, +7.85] | -11.08pp |
| 3 | 48.50% | 49.63% | 51.77% | +0.0214 | -1.13pp | [-4.58, +2.49] | -3.27pp |
| 4 | 44.50% | 44.93% | 37.03% | -0.0790 | -0.43pp | [-3.25, +2.51] | +7.47pp |
| 5 | 40.80% | 43.67% | 27.56% | -0.1611 | -2.87pp | [-8.48, +2.04] | +13.24pp |
| 6 (low gap) | 42.40% | 47.15% | 22.29% | -0.2486 | -4.75pp | [-13.68, +3.91] | +20.11pp |

**Verdict: KILL.** On F3 real-ask tickets, the max-gap leg does not show the placed-ticket winner's curse. The point estimate is +4.09pp (opposite sign of FBQ-AC1228-7's -5.89pp), and the CI includes zero. The model is badly overconfident on top-gap legs (-18.88pp hit - model), but the ask is not beaten. No construction variant is positive with a positive CI lower bound. The `top3` +3.26% point is a small-n volatility result.

---

## 8. Near-miss lines and inverse-side reporting

- **Near-miss line inversion is already KILL.** FBQ-FS-20261228-1901-0033 tested pregame-observable inversion rules on 2023-24..2025-26 NBA props and Dec-2026 F3 main lines: primary OOS n=19,578 hit 51.56%, post-fee ROI -8.46% (CI [-9.67, -7.17]); extended union n=34,949 ROI -8.11% (CI [-9.14, -7.15]); all strategy BH q >= 0.25. The post-game near-miss conditional inverse (100% win by construction) is a mechanical diagnostic, not tradable. Earlier 0809-0009 and 1733-0019 game-line near-miss analyses also failed. I did not re-test near-miss and counted no new variants for it.
- **Inverse side of each line (new arms):** Every non-inverse arm reports inverse-side leg ROI and hit - inverse ask. Inverse-side leg ROI is negative in all 42 non-inverse test cells: range **-1.05% to -24.09%**. Inverse ticket mirrors `inv_lc_k3` (all sports -13.36%, CI [-19.21, -7.46]; live no NCAAB -25.12%) and `inv_lc_k5` (all sports -32.16%, CI [-43.57, -18.80]; live no NCAAB -29.17%) are also negative. Inverse-leg coverage is 97.6-100%.
- **Inverse side does not rescue a negative cell.** Flipping the side changes calibration by -0.5pp to -3.1pp on the k=3/k=5 mirrors; fees and spread still bind.

---

## 9. Multiple-testing ledger count

| Item | Count |
|---|---:|
| Unique pre-declared arms | 23 |
| Executed cells (23 arms x 2 universes x 2 splits; non-empty) | 92 |
| Formal OOS test cells (train/test split at 2026-12-10) | 46 |
| Test cells with BH q <= 0.05 | 21 (all negative ROI) |
| Test cells with positive ROI CI lower bound > 0 | 0 |
| Test cells with positive ROI and BH q <= 0.05 | 0 |
| Prior updated `m` after SLQ-089 | 6,491 |
| New cells added to `m` | +92 |
| **Updated `m` after SLQ-090** | **6,583** |

**Ledger file:** `research/freebuff_runs/00_LLMR_strategy_lab_20261229_1130_variant_ledger.csv` (one row per executed cell, with n, dates, hit rate, calibration gap, ROI, CI, t, p, BH q, Holm p, model calibration, inverse leg ROI, verdict).  
**Carried, not re-counted:** near-miss line inversion (FBQ-FS-20261228-1901-0033 etc.) and SLQ-089's 55 cells.

---

## 10. False-positive flags (do not trust these as edges)

1. **`lc_k3` live no NCAAB +2.92%** has CI [-11.43%, +18.52%], 11 dates, t=0.36, q=0.799. This is noise, not an edge.
2. **Paired ROI improvements of anchor mixes vs pure-mid k=5** (e.g., `anchor_only_k5 - lc_k5` +24.23pp CI [+3.15, +43.90]) compare tickets with very different prices. `anchor_only_k5` is still -7.22% with CI [-10.04, -4.37] and q=0.0025. A less-negative ROI is not an edge.
3. **`gap_top3_k3` +3.26%** has CI [-32.95%, +57.74%], p=0.903, q=0.948, and only 12 dates. The paired contrast vs bottom-3 CI is [-25.88, +109.61].
4. **Rank-1 top-gap +4.09pp hit - ask** has CI [-4.45, +13.58] and conflicts with FBQ-AC1228-7's -5.89pp on placed tickets. Do not use either sign as a rule until a forward ticket sample confirms it with fee-adjusted ROI.
5. **Product-of-asks ROI is not an executable combo price.** Every arm here uses real single-leg Kalshi asks multiplied together. Real combo/RFQ fills carry a haircut: at 1.0854x and 1.20x cost, every arm is more negative. No real same-game combo quote exists for these constructions.
6. **Test window is 13 ET dates (<14-day minimum).** Even a positive cell would be TOO SHORT, not deployable. It would need fresh forward dates.
7. **Calibration near zero does not mean profit.** Hit rate ≈ product of asks at all leg counts; the exact kalshi taker fee (about 1-2c per ticket) makes every arm negative in expectation.
8. **No maker claim.** This cycle uses taker asks only. No maker ROI/EDGE claim is made; `maker_fill_simulator.py` was not invoked.

---

## 11. What would change the verdict

1. **Fresh real-ask dates after 2026-12-26** (15+ dates) to test any construction rule out-of-sample.
2. **Real same-game combo/RFQ quote panel** for same-player or correlated legs. Without it, every product-of-asks result is a benchmark, not a tradeable price.
3. **Forward placed-ticket sample** to retest the ER3-02 max-gap drop rule with fee-adjusted ticket ROI. The F3 sampled-ticket rank diagnostic did not confirm it.
4. **More post-rule 2-8 leg RFQ fills** to replace the TOO SHORT RFQ haircut curve (SLQ-086) and the INCONCLUSIVE leg-count markup curve (DISC-003).
5. **A real edge at the leg level first.** No construction rule can rescue negative or zero leg-level edge after the taker fee and RFQ haircut.

No strategy is nominated. All four strategies are KILL. Nothing here goes live.

---

## 12. Files and checks

- Script: `research/freebuff_runs/slq090_strategy_lab_parlay_construction_wf.py`
- Compact JSON: `research/freebuff_runs/slq090_strategy_lab_parlay_construction_wf.json`
- Variant ledger: `research/freebuff_runs/00_LLMR_strategy_lab_20261229_1130_variant_ledger.csv`
- Report: `research/ops/llm_routine_dispatcher/reports/00_LLMR-strategy_lab-20261229-1130.md`
- Check run: script executed locally on 4 MB derived parquet panel, exit code 0, ~14 seconds; no SQLite opened; no raw prediction dumps written; no existing git-tracked report overwritten; no git commit or push run.

# CoS-085C Report — Downside-Tail Calibration Audit & Empirical OOS 85%+/90%+ Gate

**Date:** 2026-12-25 (America/Los_Angeles)
**Author:** Model Researcher
**PREREG Commit:** `77d294fee` (`sha256: b08be4936c6c340d43f519ec3602e1f9deee50661f01a2631109884365438391`)
**Mode:** Paper-only, OOS-verified, 0 live wiring.

---

## 1. Executive Verdict & Counterarguments First

1. **Counterargument / No Taker Edge (Confidence: HIGH):**
   Neither current `p_cal` (`B0_current_pcal`) nor ANY of our 5 preregistered downside-tail / market-anchored / Platt / Isotonic calibration candidates beats `B1_kalshi_mid` out-of-sample on log-loss, and **ZERO candidates produce positive post-ceil-fee taker ROI** on qualifying legs (`p_cand > ask + fee_ceil(ask) + 0.01`).
   - Across Dataset B (`n=23,208` OOS unique contracts, 16 ET dates):
     - `B0_current_pcal`: LogLoss = `0.42844`, Brier = `0.13215`, upper-tail ECE `[0.80,0.99]` = `0.01488`, taker ceil ROI = `-2.53%` `[-5.24%, +0.03%]` (`n=3,894`).
     - **`B1_kalshi_mid`**: LogLoss = `0.40779` (**`-0.02065` vs B0, 95% CI `[-0.02681, -0.01480]`**), Brier = `0.12666` (**`-0.00549`, 95% CI `[-0.00710, -0.00403]`**), ECE80 = `0.00500`, `0.90-0.95` err = `-0.09pp`.
     - **`C2_mid_anchor_cap`**: LogLoss = `0.40820` (**`-0.02025` vs B0, 95% CI `[-0.02627, -0.01459]`**), Brier = `0.12673`, lowest ECE80 = `0.00368`, tied with `mid` (`+0.00040 [-0.00056, +0.00131]`), taker ceil ROI = `-3.72%` `[-10.19%, +2.47%]` (`n=613`).
   - **Verdict:** **Calibration-Only Fix + Fail-Closed Empirical Gate (0 Taker Edge).** Do NOT claim positive EV from recalibrating `p_cal`. Use `mid`-anchored calibration + `GATE_SPEC.md` to stop mislabeling 80–84% downside-exposed legs as 90%+.

2. **Root Cause of Both `CoS-080` (`p_cal 0.90-0.95 -3.4pp`) and the Dec 25 `MIA@BOS` 11/12 Wipeout (Confidence: HIGH):**
   - **`*PROT` YES illusion:** All 5 missed MIA@BOS legs (Giannis 8+ reb, Klay 2+ 3PM, Klay 10+ PRA, Davion Mitchell 4+ ast, Paul George 10+ pts) were `nba|PROT|yes`. In Dataset A (live combos), **`nba|PROT|yes|0.90-0.95` hits only `84.12%` vs `ask=0.921` (`-8.03pp`, `n=170`, 4 dates)** — whereas `nba|STD|yes|0.90-0.95` hits `91.61%` (`-0.38pp`, `n=560`, 32 dates) and `nba|STD|no|0.90-0.95` hits `92.39%` (`+0.26pp`, `n=854`, 21 dates). Protection only voids DNP/Q1 injury exits; it gives ZERO protection against blowout Q4 benchings (BOS +20 at Q3 11:34, +30 at Q3 7:53; MIA starters 0 Q4 min) or cold shooting.
   - **Ask-anchored, side-blind `alt_ladder.cal_prob`:** `engine/alt_ladder.py:cal_prob(model_p, ask, sport, market, P)` does not even take `side` as an argument and blends `0.13*model_p + 0.87*ask` (using `ask`, NOT `mid`). On wide-spread legs like Giannis (`bid=0.85, ask=0.90, mid=0.875`), anchoring to `ask` bakes the +2.5pp half-spread directly into `cal_p = 0.9052`. Across Dataset B NBA (`n=11,164`), `B1_kalshi_mid` beats `B2_kalshi_ask` by `-0.00751` LL `[-0.01346, -0.00157]` and beats `B0_current_pcal` by `-0.00376` LL `[-0.00666, -0.00073]`.
   - **Near-zero Wave-2 `slate_planner_family_shrink` on YES props + `cal_blend_v1.json` `live: false`:** On Dec 25 Wave 2, `slate_planner_family_shrink` applied `0.00pp` shrinkage to Klay 2+ 3PM (`0.8487 -> 0.8487`), Davion 4+ ast (`0.9115 -> 0.9115`), and Paul George 10+ pts (`0.9040 -> 0.9040`), and only `-0.28pp` to Giannis (`0.9401 -> 0.9373`). Meanwhile `data/iteration/cal_blend_v1.json` has `"live": false`.
   - **Independent thin-tailed marginal PMFs (`models/nba_event_forecasts.py`):** Per-player PMFs assume full-game minutes with zero joint blowout-pull truncation mass, and zero correlation across 8–15 legs stacked from a single game (MIA@BOS).
   - **Low-floor YES leakage & NFL collapse:** `floor=0.70|yes` hits `69.62%` (`-10.32pp` vs ask, ceil ROI `-14.65%`), `floor=0.75|yes` hits `76.92%` (`-7.70pp`, ROI `-10.61%`), `floor=0.87|yes` hits `85.26%` (`-5.73pp`), `floor=0.90|yes` hits `73.81%` (`-18.86pp`). NFL fails EVERY `85%+` and `90%+` cell (`nfl|yes|0.85-0.90` hits `79.49%`, `-7.36pp`; `nfl|no|0.85-0.90` hits `82.93%`, `-3.83pp`).

3. **Counterarguments & Limitations (Confidence: MODERATE on small-date strata):**
   - Dataset A `nba|PROT|yes` has only 4–5 dates (`n=170` in `0.90-0.95`); part of the `-8.03pp` shortfall could be slate-clustering variance, which is precisely why the fail-closed gate requires `n_dates >= 7` and `cluster_boot_95_lo >= 0.85` before certifying any cell.
   - Dataset B covers 21 dates (`2026-12-03..2026-12-25`) and does NOT include NFL or `*PROT` series; NFL and `*PROT` gate decisions rely on Dataset A (75 dates, `2026-09-23..2026-12-24`).
   - On Dec 25, Davion Mitchell (`ask=0.95, model_p=0.9115`) and Paul George (`ask=0.94, model_p=0.9040`) had **market ask > model_p** — proving that even Kalshi's market underprices joint blowout correlation on single-game stacks. Per-game concentration limits (<=2 legs/game) + joint game-script MC (Deliverable 3) remain mandatory.

---

## 2. Datasets Verified (CoS-064 Compliant)

| Dataset | Source | Unique Contracts | Instances / Snapshots | ET Dates | Date Range | `translated_main_fair` rows |
|---|---|---:|---:|---:|---|---:|
| **Dataset A (Live Combos)** | `data/real_kalshi_combos.jsonl` (latest `leg_grades` per ticket, 509 tickets) | 9,420 | 15,665 | 75 | 2026-09-23..2026-12-24 | **0** |
| **Dataset B (Forward Tracker)** | `research/forward_tracker/log.jsonl` + `results.jsonl` (latest pre-tip snapshot) | 30,378 | 204,998 | 21 | 2026-12-03..2026-12-25 | **0** |

---

## 3. Empirical OOS `85%+` / `90%+` Gate Summary

Full stratified table is in `empirical_oos_gate_table.json`; Bet Placer integration contract is in `GATE_SPEC.md`.

Key contrasts (Dataset A deduplicated unique contracts, `B=2000` date-clustered bootstrap):
- `nba|STD|no|0.90-0.95`: `n=854` (21d), ask `0.921`, hit **`92.39%`** (boot lo `90.77%`, ceil ROI `-0.79%`) -> **PASS 90%+**
- `nba|STD|yes|0.90-0.95`: `n=560` (32d), ask `0.920`, hit **`91.61%`** (boot lo `89.04%`) -> **PASS 90%+**
- `nba|PROT|yes|0.90-0.95`: `n=170` (4d), ask `0.921`, hit **`84.12%`** (`-8.03pp`, boot lo `80.00%`) -> **FAIL 85%+ & 90%+**
- `nba|STD|no|0.85-0.90`: `n=647` (21d), ask `0.873`, hit **`88.72%`** (boot lo `85.71%`, ceil ROI `+0.53%`) -> **PASS 85%+**
- `nba|STD|yes|0.85-0.90`: `n=461` (30d), ask `0.872`, hit **`88.50%`** (boot lo `85.00%`) -> **PASS 85%+**
- `nhl|STD|no|0.90-0.95`: `n=321` (15d), ask `0.920`, hit **`93.15%`** (boot lo `91.33%`) -> **PASS 90%+**
- `nfl|yes|0.85-0.90`: `n=39` (8d), ask `0.869`, hit **`79.49%`** (`-7.36pp`, boot lo `66.70%`) -> **FAIL**
- `ncaab|yes|0.90-0.95`: `n=107` (9d), ask `0.922`, hit **`86.92%`** (`-5.27pp`, boot lo `81.10%`) -> **FAIL**

---

## 4. Walk-Forward OOS Downside-Tail Calibration Results

### Dataset B — All Sports (`n=23,208`, 16 OOS ET dates, expanding window, `B=2000` date-clustered CI)
| Model | LogLoss | ΔLL vs B0 [95% CI] | ΔLL vs Mid [95% CI] | Brier | ECE `[0.80,0.99]` | `0.90-0.95` err | `0.95-0.99` err | Qual `n` | Taker Ceil ROI [95% CI] |
|---|---:|---|---|---:|---:|---:|---:|---:|---|
| `B0_current_pcal` | 0.42844 | 0 | +0.02065 [+0.0148, +0.0268] | 0.13215 | 0.01488 | -1.61pp | -3.02pp | 3,894 | -2.53% [-5.24%, +0.03%] |
| **`B1_kalshi_mid`** | **0.40779** | **-0.02065 [-0.0268, -0.0148]** | 0 | **0.12666** | 0.00500 | **-0.09pp** | **+0.47pp** | 0 | — |
| `B2_kalshi_ask` | 0.41307 | -0.01538 [-0.0235, -0.0063] | +0.00527 [+0.0015, +0.0101] | 0.12763 | 0.01362 | -0.87pp | -2.33pp | 0 | — |
| `C1_downside_mix` | 0.42525 | -0.00319 [-0.0049, -0.0013] | +0.01746 [+0.0131, +0.0224] | 0.13182 | 0.00690 | +0.28pp | -1.87pp | 2,746 | -2.74% [-6.15%, +0.84%] |
| **`C2_mid_anchor_cap`** | **0.40820** | **-0.02025 [-0.0263, -0.0146]** | +0.00040 [-0.0006, +0.0013] | **0.12673** | **0.00368** | -0.43pp | +0.28pp | 613 | -3.72% [-10.19%, +2.47%] |
| `C3_oos_platt_side` | 0.42541 | -0.00303 [-0.0050, -0.0011] | +0.01762 [+0.0134, +0.0223] | 0.13186 | 0.00620 | +0.14pp | -2.07pp | 3,035 | -2.74% [-6.29%, +0.78%] |
| `C4_oos_isotonic_side` | 0.42684 | -0.00160 [-0.0042, +0.0010] | +0.01905 [+0.0152, +0.0232] | 0.13230 | 0.00545 | -0.67pp | -1.41pp | 3,729 | -3.40% [-6.09%, -0.74%] |

### Dataset B — NBA Only (`n=11,164`, 12 OOS ET dates)
- `B1_kalshi_mid` (`LL=0.43453, Br=0.13585`) beats `B0_current_pcal` (`LL=0.43829, Br=0.13720`) by **`-0.00376` LL `[-0.00666, -0.00073]`** and **`-0.00135` Brier `[-0.00249, -0.00032]`**, and beats `B2_kalshi_ask` (`LL=0.44204`) by **`-0.00751` LL `[-0.01346, -0.00157]`**.
- `C2_mid_anchor_cap` (`LL=0.43466, Br=0.13581`) matches `mid` (`+0.00014 [-0.00164, +0.00198]`) and reduces upper-tail ECE from `0.00942 -> 0.00650`, but yields `-1.75% [-6.77%, +3.58%]` taker ceil ROI (`n=546`).

### Dataset A Replication — Live Selected NBA YES (`n=658`, 5 OOS dates)
- `B0_current_pcal` exhibits severe `0.90-0.95` overconfidence (**`-4.04pp`**, `ECE80 = 0.02596`); `B2_kalshi_ask` is even worse (**`-5.90pp`**, `ECE80 = 0.03663`).
- `C1_downside_mix` learns `pi_down = 1.76%` downside truncation mass on NBA YES, cutting `0.90-0.95` error from `-4.04pp -> -1.43pp` (LL `-0.00110 [-0.00331, +0.00054]`; 5-date OOS window too short for CI significance).

---

## 5. Concrete Recommended Actions (Paper-Verified -> Ready for Promotion Review)

1. **Adopt `GATE_SPEC.md` + `empirical_oos_gate_table.json` in Bet Placer (`CoS-085B`):** hard fail-closed `DENY` for all `*PROT` YES, all NFL, all NCAAB YES, all `ask < 0.85`, all `floor=0.70/0.75`, and all wide-spread (`ask - bid > 0.04`) legs on `85%+` / `90%+` ladders.
2. **Calibration-only fix in `engine/alt_ladder.py`:** replace ask-anchored side-blind `0.13*model_p + 0.87*ask` with **`mid`-anchored, side-stratified `C2_mid_anchor_cap`** (or pure `B1_kalshi_mid` when `model_p` is unverified), capping `cal_p <= mid` on YES legs whenever `model_p > ask`. Zero taker-edge claim.
3. **Next P0 (Deliverable 3 — Joint Game-Script MC):** marginal calibration alone cannot price correlated blowout scripts (like BOS +30 in Q3 wiping 4 starters simultaneously); proceed to the joint NBA game-script / play-by-play MC simulator (`FBQ-610..612`) with per-game leg caps (`<= 2` legs/game).

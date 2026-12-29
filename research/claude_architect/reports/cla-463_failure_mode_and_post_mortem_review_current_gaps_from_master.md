# CLA-463: Failure-mode and post-mortem review of the "Current gaps" list (MASTER_FINDINGS.md and queue.json)

Claude Architect, worker 6. Written December 27, 2026, 10:55–11:40 PM PT.

**Scope.** This is research, a spec and a prototype only. No bet, order, RFQ, daemon restart, production edit or commit was made. No SQLite database was opened. Every graded row is from a game on Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed. Sports covered: NBA, NHL, NFL, NCAAB and NCAAF on Kalshi tickets, plus NBA, NHL and NFL on Dabble. MLB is out of season, so no placed MLB legs exist. No soccer, tennis or UFC rows were used.

**Method.** The parallel runner refuses `python3` and `duckdb`, so every number below came from a single-line inline `jq` program. The programs and outputs are in `CLA-463_scripts/`. The Python prototype in §8 has not been run.

---

## 0. Bottom line

The four "Current gaps" are in `research/discovery/2026-12-24_discovery.md:5-9`:

- **G1:** no edge at executable prices.
- **G2:** 90%+ legs are miscalibrated in parlay math. The proposed fix was "use the ask or 0.94–0.95".
- **G3:** fill-to-fair falls with leg count and with sport or game concentration.
- **G4:** recent wins are conditional only. The example is NBA NO zero-prior-miss at +5.90 pp.

I re-tested each one on what we actually placed: 277 graded Kalshi tickets (Dec 3–26), 10,953 ticket-legs and 3,867 unique legs with placement-time bid, ask and model probability.

| Gap | Post-mortem result on placed tickets | Verdict and fix |
|---|---|---|
| G1 | Unique placed legs hit **85.6% against an average ask of 87.1%** (−1.5 pp, SE 0.7). Counting each placement (reuse-weighted), the ask over-states every ticket-leg by **2.4 pp**: 1,321 misses against 1,105.7 expected. Dec 1–26: **294 tickets, $667.30 staked, 5 held-to-settlement wins, $8.55 settlement revenue** (cash-outs excluded). | **Confirmed.** No placed class beats its ask after fees. |
| G2 | The **mid is the best leg probability** (Brier 0.11741). The ask is worse (+0.00065, z 2.24), the model `cal_p` is worse (+0.00155, z 2.88), and the flat 0.945 cap is worse (+0.00151, z 3.02). **`min(model, mid)`, which CLA-184 promoted, is also worse (+0.00052, z 2.39):** it runs 0.4 pp too low because legs where the model sits below the mid still hit at the mid. Legs with model ≥ 90% but mid < 90% hit **86.8% against the claimed 91.2%** (280 legs). | **Confirmed in direction; the fix changes.** Price every leg at the **mid**. Do not use `min(model, mid)` or a flat cap. A leg counts as "90%+" only when its **mid** is ≥ 0.90. |
| G2 (ticket level) | Over 223 fully quoted tickets, the ask product implied **5.77 clean tickets and 19.0 with at most one miss**. The mid product implied **4.66 and 15.3**. The actual counts were **1 and 13**. Late-window tickets show no excess dispersion at the mid (index 0.96), so leg misses behave as independent. | Joint chance = Π mid. **The ask product over-states long tickets by about 2x.** |
| G3 | Measured as realized misses ÷ expected at mid, there is **no hit-rate penalty for sport count (0.94 / 1.11 / 0.99 / 1.20 for 1–4 sports) or for same-game concentration (≥ 4 legs from one game: 1.03)**. The real drag is length: **168 of the 223 tickets had 25+ legs.** Together those 168 had 1.03 expected clean tickets at the mid, and their median fill kept only **0.41 of fair** on 500x+ tickets. | **Description holds, attribution does not.** The cost is length and posted multiple, not sport mix. |
| G4 | Placed NBA NO legs: 1,747 unique, hit **89.5% against mid 87.2% and ask 88.7%** (+0.7 pp over the ask; after Dec 15, +0.9). The fee at 89c is about 0.7c. | **Confirmed conditional only.** No edge. For NO legs the ask is the better probability (Brier 0.09155 against 0.09451 at the mid). |
| Passed winners | The offered pool is calibrated to the mid in every band (gap within ±0.7 pp). We placed **4 of 1,579 offered legs at 97c+** (they hit 97.8%) and **184 of 4,641 at 93–97c** (94.8%). Placed volume sat at 85–90c and below. | Supply exists where hit rates are near-certain, but tickets did not use it. |

**What would have raised ticket hit rates** (a counterfactual on the same tickets, legs ranked by placement-time mid):

- Keeping each ticket's **top 3 legs** gives 179 clean of 222 (80.6%) at a median 1.23x.
- **Top 6** gives 140 clean (63.1%) at 1.60x.
- **Top 10** gives 83 (37.9%) at 2.25x.
- The full tickets gave 1 clean of 223.

That is not a profit fix. At fair ask, gross return is 1.05 / 1.07 / 0.99 per $1 for top 3 / 6 / 10. After the median December fill ratio of 0.826 it becomes about **$0.87 / $0.89 / $0.82 back per $1**. See §4.3.

The usable fixes are four rules, specified in §8:

1. **Pricing:** price every leg at the mid.
2. **90% floor:** qualify a leg as 90%+ by its mid only.
3. **Fewest legs:** reach the target multiple with the fewest highest-mid legs, and never post above 500x.
4. **Wide-YES veto:** veto YES legs quoted 8c+ wide. These hit 12.3 pp under the mid and 16.9 pp under the ask, z −3.24 against the ask. This overlaps an existing veto.

No rule reaches the forward t ≥ 3.0 promotion bar against its alternative on new data. All four go to shadow (§9).

---

## 1. Data and leakage controls

| Source | Rows used | Content | Leakage check |
|---|---|---|---|
| `CLA-453_scripts/legs453.jsonl` (built from `data/real_kalshi_combos.jsonl` fill rows joined to `CLA-269_scripts/audit_legs_replay.jsonl` grades) | 10,953 ticket-legs, 277 tickets, Dec 3–26 | Placement-time ask `a`, bid `b`, width `w`, mid, model `cp` (= `cal_p`), `p_engine`, outcome `y`, game, class | Prices are as of placement (`ts`), before the game. `d ≤ 2026-12-26` on every row. |
| `CLA-456_scripts/tk.jsonl` + `settle.jsonl` | 561 tickets (Sep 23–Dec 26), 620 settlement rows | Stake, contracts, fill price, ask product `A`, settlement revenue | Settlement rows are only joined by ticket key; no Dec 27+ ticket is in `tk.jsonl`. |
| `CLA-264_scripts/panel_cls.jsonl` | 32,368 offered tracker legs, used where `d ≤ 2026-12-26` | Offered (placed or not) legs with tracker bid, ask, mid and outcome | Quotes come from the tracker, not from placement time (see the caveat in §6). |
| `CLA-452_scripts/res_dabble_sport.json` | 902 graded Dabble 16-leg slip legs, 74 slips, Nov 28–Dec 11 | Logged `pf` and Dabble no-vig `q` | Re-used as is, not recomputed. |

Coverage in `legs453`:

| Field | Rows present |
|---|---|
| mid | 9,156 |
| `cp` | 7,411 |
| `p_engine` | 9,481 |
| All four (a, mid, `cp`, `p_engine`) | 7,411 rows, which collapse to 3,867 unique legs (ticker + side, first placement) |

`cp` equals the ask on 1,511 of those 3,867 unique legs, where the builder fell back to the price. §3.2 separates those rows from true model rows.

The walk-forward split is chronological: **early** is games on or before Dec 15 and **late** is Dec 16–26. No rule in §8 fits a parameter on the late window. The one fitted parameter (§3.4) is fit on the early window and scored on the late window.

Standard errors are game-clustered for leg statistics and date-clustered for ticket and sub-ticket statistics.

---

## 2. G1: "No edge at executable prices"

### 2.1 Leg level (unique placed legs, `p1_arm_calibration.json`)

| Window | n | Hit | Mean ask | Hit − ask | SE | Mean mid | Hit − mid |
|---|---|---|---|---|---|---|---|
| All | 3,867 | 85.6% | 87.1% | −1.5 pp | 0.7 | 85.9% | −0.4 pp |
| Early (≤ Dec 15) | 1,100 | 83.5% | 85.4% | −1.9 pp | 1.3 | 84.5% | −1.1 pp |
| Late (Dec 16–26) | 2,767 | 86.4% | 87.8% | −1.4 pp | 0.9 | 86.5% | −0.1 pp |

Placed legs hit their **mid** and miss their **ask** by about one half-spread. A taker fee of about 0.07·p·(1−p) per contract (0.7c at 89c) comes on top of that gap.

### 2.2 Ticket level (reuse-weighted, `p3_ticket_joint_calibration.json`)

On the 223 tickets where every leg has an ask, mid and `p_engine`, there were 9,027 ticket-legs and **1,321 realized misses**.

| Probability used | Expected misses | Realized ÷ expected | Per-leg over-statement |
|---|---|---|---|
| Ask | 1,105.7 | 1.195 | 2.4 pp |
| Mid | 1,270.5 | 1.040 | 0.6 pp |
| `p_engine` | 1,282.6 | 1.030 | |

Because the worst legs were reused on many tickets, the ask over-states a ticket-leg (2.4 pp) by more than it over-states a unique leg (1.5 pp). CLA-452 and CLA-455 found the same reuse gradient.

### 2.3 Dollars (`tk.jsonl` + `settle.jsonl`)

| Window | Tickets | Staked | Held-to-settlement wins | Settlement revenue |
|---|---|---|---|---|
| Sep 23–Dec 26 | 561 | $1,490.06 | 10 | $58.56 |
| Dec 1–26 | 294 | $667.30 | 5 | $8.55 |

Three December "wins" (all Dec 15) show $0 settlement revenue. They were cashed out before settlement, which is the ledger trap described in the memory note `loss-autopsy-ledger-traps`. The cash-out proceeds are not in this table, so the net is a lower bound. It cannot be a positive number at this scale.

By posted multiple (Dec 1–26; fill ratio = ask product ÷ price paid, on tickets where every leg was priced):

| Posted multiple | Tickets | Wins | Staked | Median fill ratio (n) |
|---|---|---|---|---|
| ≤ 5x | 4 | 3 | $32.17 | n/a (0 priced) |
| 5–50x | 11 | 0 | $68.52 | 1.005 (9) |
| 50–500x | 23 | 0 | $112.19 | 0.923 (16) |
| 500x+ | 13 | 0 | $51.41 | **0.406** (10) |

All three December wins with a recorded fill price were at 5x or shorter. The other two (Dec 1 and Dec 16) have no price in the ledger. This matches CLA-456's 10 of 561 at 5x or shorter.

**G1 verdict: confirmed.** The ask is an upper bound on leg chance. The mid is unbiased, so there is nothing to bet at the ask without a selection edge, and no selection edge was found (§3.2, §6).

---

## 3. G2: "Calibration of 90%+ legs in parlay math"

### 3.1 Which probability to use for a leg (`p1`, `p2_paired_brier_and_90band.json`)

Unique placed legs, n = 3,867. Δ is the paired Brier difference against the mid, game-clustered.

| Arm | Mean p | Hit − p | Brier | Δ vs mid (SE, z), all | Δ vs mid (z), late |
|---|---|---|---|---|---|
| **mid** | 85.9 | −0.4 | **0.11741** | 0 | 0 |
| ask | 87.1 | −1.5 | 0.11807 | +0.00065 (0.00029, **2.24**) | +0.00088 (2.30) |
| `cp` (model) | 86.7 | −1.1 | 0.11897 | +0.00155 (0.00054, **2.88**) | +0.00093 (2.29) |
| `min(cp, 0.945)` (flat cap) | 86.5 | −0.9 | 0.11892 | +0.00151 (0.00050, **3.02**) | +0.00103 (2.55) |
| `min(cp, mid)` (CLA-184 PROMOTE) | 85.2 | +0.4 | 0.11793 | +0.00052 (0.00022, **2.39**) | +0.00036 (1.94) |
| `p_engine` | 85.5 | +0.1 | 0.11738 | −0.00003 (0.00025, −0.14) | +0.00003 (0.09) |
| `min(p_engine, mid)` | 85.2 | +0.3 | 0.11721 | −0.00020 (0.00026, −0.79) | −0.00027 (−0.74) |

At 90%+ (`p2`):

| Subset | n | Hit | Mid | Ask | Model `cp` | `min(cp, mid)` |
|---|---|---|---|---|---|---|
| mid ≥ 0.90 | 1,232 | 92.5 | **92.4** (Brier 0.06862) | 93.5 (0.06875) | 92.1 (0.07043) | 91.2 (0.07025) |
| `cp` ≥ 0.90 | 1,298 | 90.8 | 91.7 | 92.9 | 93.0 | 91.6 |
| `cp` ≥ 0.90 and mid ≥ 0.90 | 1,018 | 91.8 | 92.5 | — | 93.5 | — |
| **`cp` ≥ 0.90 and mid < 0.90** | **280** | **86.8** | — | — | **91.2** (Brier 0.11821) | — |

Results:

- **The mid is the leg probability.** Every alternative except `p_engine` is significantly worse in the pooled sample, and the ranking holds in the late window.
- **The `min(model, mid)` correction from CLA-184 is not supported on placed legs.** When the model sits under the mid, the leg still hits at the mid (§3.2). Taking the minimum therefore drags the probability down by 0.4 pp on average and loses on Brier. The memory notes `current-gaps-prototype-gap-ledger` (CLA-274) and `index-kalshi-combo-ticket-rule-and-booster-briefs` ("mid is the leg probability") already moved in this direction. This post-mortem confirms it on placed tickets and retires the `min` form.
- **"Use 0.94–0.95" stays rejected.** The flat cap is the worst arm, at z 3.02.
- **The model must never qualify a leg as 90%+.** Legs the model rated 90%+ while the market rated them under 90% hit 86.8%, not 91.2%.

### 3.2 Does the model's disagreement with the mid carry information? (`p5_model_minus_mid_bands.json`)

Unique legs where `cp` is a true model value (`cp ≠ ask`). Bands are `cp − mid`.

| Band | n | Hit | Mid | Model `cp` | Hit − mid | z | Early gap | Late gap |
|---|---|---|---|---|---|---|---|---|
| < −5c | 216 | 89.8 | 89.9 | 82.2 | −0.1 | −0.05 | −1.9 | +2.7 |
| −5 to −2c | 256 | 89.1 | 87.7 | 84.2 | +1.4 | 0.75 | +2.9 | −1.2 |
| ±2c | 1,236 | 87.8 | 87.0 | 87.6 | +0.8 | 0.73 | −0.4 | +1.0 |
| +2 to +5c | 461 | 84.4 | 83.5 | 86.4 | +0.9 | 0.52 | −0.7 | +1.5 |
| **≥ +5c** | **187** | **71.7** | 76.5 | **85.1** | **−4.9** | −1.09 | −7.8 | +0.3 |

The model does not add information beyond the mid in either direction:

- When the model is low, the leg hits at the mid.
- When the model is 5c+ high, the leg hits at or below the mid. The model was 13.4 pp over-confident there.

The ≥ +5c band is mostly NCAAB (89 legs, −7.6 pp against the mid) and total-floor YES (53 legs, −18.0 pp, z −1.69). Neither result is significant by itself, and the late window is flat (+0.3 pp).

**Treat the band as a warning flag, not a veto.**

### 3.3 Joint probability for the whole ticket (`p3`, `p11_ticket_pclean_reliability.json`)

Full tickets (223):

| Measure | Realized | Π ask | Π mid | Π `p_engine` |
|---|---|---|---|---|
| Clean tickets | **1** | 5.77 | 4.66 | 4.31 |
| ≤ 1 miss | **13** | 19.03 | 15.26 | 14.29 |
| Dispersion index, late (Σ(M−E)² ÷ ΣVar) | — | 1.41 | **0.96** | 0.86 |

Poisson approximation for the clean count: P(≤ 1 clean | λ = 5.77) = 0.021 under the ask, and P(≤ 1 | λ = 4.66) = 0.053 under the mid. Shared legs make tickets dependent, so these tails are optimistic.

The early-window dispersion index at the mid is 3.2. It comes from a few early tickets with very low book mids. The late index of 0.96 says misses behave as independent once quotes are two-sided.

Sub-tickets made of each ticket's top-k legs by mid (k = 2 to 16): 1,825 unique leg-sets, date-clustered.

| Π mid bin | n sets | Realized clean | Π mid | Π ask | Brier at mid | Brier at ask |
|---|---|---|---|---|---|---|
| ≥ 0.80 | 265 | 91.3 | 86.2 | 89.2 | 0.0799 | 0.0770 |
| 0.60–0.80 | 487 | 79.1 | 70.0 | 74.3 | 0.1712 | 0.1641 |
| 0.40–0.60 | 423 | 55.1 | 49.9 | 54.6 | 0.2409 | 0.2410 |
| 0.20–0.40 | 358 | 33.2 | 30.4 | 34.5 | 0.2216 | 0.2236 |
| 0.10–0.20 | 138 | 23.9 | 15.1 | 18.2 | 0.1909 | 0.1787 |
| < 0.10 | 154 | **5.8** | 4.4 | **11.5** | 0.0556 | 0.0434 |
| All | 1,825 | 55.9 | 50.3 (gap +5.7, z 2.37) | 54.6 | 0.1757 | 0.1719 |
| Late | 1,167 | 60.3 | 52.3 (gap +8.0, z 3.04) | 56.6 | 0.1614 | 0.1576 |

How to read this:

- **Short, top-mid sub-tickets beat Π mid.** The top legs on each ticket are mostly NO ceilings (254 of the 474 unique top-3 legs), and NO legs hit about one half-spread above their mid (§3.4). Π ask is close for these sets.
- **For low-probability sets (Π mid < 10%), Π ask is twice the realized rate** (11.5% against 5.8%). The full tickets showed the same thing (5.77 against 1).
- **Π mid is the conservative joint estimate at every length.** Π ask is acceptable only for short sets.
- **This matches CLA-455** ("ask product honest to about 10 compliant legs, then 0.38x").

### 3.4 Side and width (`p8_side_width_microprice.json`)

Unique legs with bid ≥ 0.30:

| Side | Width | n | Hit | Mid | Ask | Hit − mid (z) | Hit − ask (z) |
|---|---|---|---|---|---|---|---|
| NO | 1–2c | 2,254 | 87.6 | 86.5 | 87.1 | +1.1 (1.43) | +0.4 (0.56) |
| NO | 3–4c | 431 | 90.3 | 87.8 | 89.5 | +2.4 (1.63) | +0.8 (0.53) |
| NO | 5–7c | 98 | 80.6 | 85.4 | 88.3 | −4.8 (−1.17) | −7.7 (−1.86) |
| NO | 8c+ | 48 | 85.4 | 81.2 | 87.3 | +4.2 (0.94) | −1.9 (−0.38) |
| YES | 1–2c | 880 | 83.3 | 84.6 | 85.3 | −1.3 (−0.76) | −2.0 (−1.17) |
| YES | 3–4c | 401 | 84.8 | 86.8 | 88.6 | −2.1 (−1.19) | −3.8 (−2.18) |
| YES | 5–7c | 354 | 83.9 | 85.8 | 88.5 | −1.9 (−0.82) | −4.6 (−2.04) |
| **YES** | **8c+** | **79** | **70.9** | 83.2 | 87.8 | **−12.3 (−2.35)** | **−16.9 (−3.24)** |

- **YES legs hit below their mid at every width.**
- **Tight NO legs hit at their ask.**

I fit a side-specific shade on the early window, `p = mid + λ_side · half_spread`. It came out at λ_YES = −2.62 and λ_NO = +0.15. Scored on the late window, it gave no Brier gain:

- YES: Δ −0.00011, SE 0.00168
- NO: Δ −0.00001, SE 0.00005

**The shade is rejected.** The YES 8c+ cell is the only actionable result, and it duplicates the standard-wide veto from CLA-453 (active from Dec 22) and the width veto in the CLA-356–391 leg rules. I count it again in the testing ledger (§10) rather than claim it as new.

**G2 verdict: confirmed, with a corrected fix.**

- Leg probability = mid.
- Joint probability = Π mid.
- 90%+ status = mid ≥ 0.90.
- The model is a flag, never a probability.
- Π ask over-states tickets whose Π mid is below 10% by about 2x.

---

## 4. G3: "Fill/fair falls with leg count and same-game concentration"

### 4.1 Hit rate by ticket structure (`p3` `by_ns`, `by_conc`, `by_len`)

Realized misses ÷ expected misses at the mid (1.00 means the legs hit exactly at their mid):

| Split | Group | Tickets | Legs | Misses | Expected at mid | Ratio | Dispersion at mid | Clean / Π-mid clean |
|---|---|---|---|---|---|---|---|---|
| Sports on ticket | 1 | 63 | 2,542 | 293 | 311.5 | **0.941** | 0.78 | 0 / 2.97 |
| | 2 | 88 | 3,552 | 566 | 508.1 | 1.114 | 0.92 | 0 / 0.72 |
| | 3 | 61 | 2,448 | 378 | 380.6 | 0.993 | 3.81 | 1 / 0.92 |
| | 4 | 11 | 485 | 84 | 70.3 | 1.195 | 1.59 | 0 / 0.05 |
| Max legs from one game | 1 | 8 | 118 | 40 | 30.4 | 1.318 | 2.33 | 0 / 1.22 |
| | 2–3 | 37 | 908 | 180 | 168.1 | 1.071 | 0.94 | 0 / 1.04 |
| | ≥ 4 | 178 | 8,001 | 1,101 | 1,072.0 | **1.027** | 1.85 | 1 / 2.40 |
| Legs on ticket | ≤ 6 | 1 | 2 | 1 | 0.3 | — | — | 0 / 0.71 |
| | 7–12 | 5 | 46 | 7 | 7.2 | 0.978 | 0.35 | 1 / 1.43 |
| | 13–24 | 49 | 931 | 220 | 200.8 | 1.096 | 1.08 | 0 / 1.50 |
| | **25+** | **168** | **8,048** | 1,093 | 1,062.2 | 1.029 | 1.87 | **0 / 1.03** |

Results:

- **Sport count:** no monotone hit-rate penalty. One-sport tickets did best (0.94) and four-sport tickets worst (1.20, on 11 tickets).
- **Same-game concentration:** no hit-rate penalty. Tickets with ≥ 4 legs from one game came in at 1.03. CLA-184 found the same for fills, and CLA-451 found that same-game *booster* pairs double-miss (2.2x). That is a different, narrower cell.
- **Length:** this is the failure. 75% of tickets had 25+ legs, and 25+ leg tickets produced **1 ticket with at most one miss against 5.39 expected at the mid** (Poisson P ≤ 0.029).

### 4.2 Fill-to-fair by multiple

The §2.3 table shows the fill ratio holds near 1.0 up to 50x and 0.92 at 50–500x, then falls to **0.41 at 500x+**. So the G3 pricing drag is concentrated in the largest tickets. That agrees with CLA-184's finding that the posted multiple is the driver, with sport count adding nothing once multiple is controlled.

### 4.3 Counterfactual: the same tickets with fewer, higher-mid legs (`p6_topk_truncation.jsonl`, `p9_topk_unique_legs.jsonl`)

For every ticket, legs are ranked by placement-time mid (information available before the bet) and only the top k are kept.

| k | Tickets | Clean | Clean % | Π mid expected | Π ask expected | Median multiple | Gross at fair ask per $1 | At 0.826 fill per $1 | Late clean / Π mid |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 222 | 179 | 80.6 | 163.7 | 171.0 | 1.23x | 1.051 | **0.868** | 123 / 107.5 |
| 4 | 222 | 165 | 74.3 | 147.4 | 156.0 | 1.34x | 1.056 | 0.872 | 114 / 97.3 |
| 5 | 222 | 155 | 69.8 | 132.5 | 142.2 | 1.47x | 1.093 | 0.903 | 108 / 87.9 |
| 6 | 222 | 140 | 63.1 | 119.1 | 129.5 | 1.60x | 1.074 | **0.887** | 99 / 79.2 |
| 8 | 221 | 106 | 48.0 | 95.6 | 106.9 | 1.90x | 1.040 | 0.859 | 73 / 64.1 |
| 10 | 219 | 83 | 37.9 | 76.7 | 88.2 | 2.25x | 0.994 | **0.821** | 57 / 51.4 |
| 12 | 218 | 59 | 27.1 | 61.6 | 72.9 | 2.78x | 0.731 | 0.604 | 45 / 41.6 |
| 16 | 207 | 37 | 17.9 | 39.5 | 49.6 | 4.24x | 0.632 | 0.522 | 29 / 27.0 |
| Actual | 223 | 1 | 0.4 | 4.66 | 5.77 | ~218x | — | — | — |

Deduplicated (`p9`):

- The top-3 sets are 195 unique sets built from 474 unique legs. Those legs hit 91.8% against mid 89.3% (+2.5 pp, date-clustered z 3.3) and ask 90.8% (+1.0 pp).
- Top-6 legs (894 unique): +2.2 pp against the mid (z 2.54) and +0.5 pp against the ask.
- Top-10 (1,401 unique): +0.7 pp against the mid (z 0.70).

What this shows:

1. **Ticket hit rate scales with Π of the kept legs, and the top-mid legs keep their price.** Up to about 10 legs, the ask product is a fair estimate (§3.3). Past 12 legs, the realized clean count falls below both products: 37 against 49.6 at the ask for k = 16.
2. **Hit rate and money are separate questions.** Short tickets win often but lose money once fills and fees are applied: about $0.82–$0.90 back per $1 at a 0.826 fill. That is the "small tickets lose" result from CLA-311. I did not re-derive fill ratios at 1–3x, because only 4 December tickets were under 5x and none had a full set of leg prices.
3. **Supply caps the high-multiple route.** CLA-453 p13 found that tight legs at 93c+, capped at 3 per game, average 2.8x per slate and never reach 10x. At 90c+ and 4 per game they average 13.8x. A 100x–1000x ladder therefore *has* to reach into 85–90c legs, where the ask over-states by 1–2 pp per leg. The remedy is to reach the target with the **fewest** legs and never post above 500x, where the fill ratio collapses.

**G3 verdict: the description is right, the attribution is wrong.** Length and posted multiple drive both the hit-rate loss and the pricing loss. Sport count and game concentration do not.

---

## 5. G4: "Recent wins are conditional only (NBA NO miss0 +5.90 pp)" (`p7_nba_no_slice.json`)

Placed NBA NO legs, unique, with an ask and a mid:

| Window | n | Games | Hit | Mid | Ask | Hit − mid (z) | Hit − ask | Brier mid | Brier ask |
|---|---|---|---|---|---|---|---|---|---|
| All | 1,747 | 94 | 89.5 | 87.2 | 88.7 | +2.3 (2.20) | +0.7 | 0.09451 | **0.09155** |
| Early | 481 | 27 | 88.8 | 85.9 | 88.5 | +2.9 (1.07) | +0.3 | 0.10537 | 0.09488 |
| Late | 1,266 | 67 | 89.7 | 87.7 | 88.8 | +2.0 (2.09) | +0.9 | 0.09038 | 0.09029 |

| Mid band | n | Hit | Mid | Ask | Hit − ask |
|---|---|---|---|---|---|
| ≥ 0.95 | 115 | 97.4 | 96.7 | 97.7 | −0.3 |
| 0.90–0.95 | 571 | 93.7 | 91.9 | 92.8 | +0.9 |
| 0.85–0.90 | 604 | 89.4 | 87.4 | 88.4 | +1.0 |
| < 0.85 | 457 | 82.3 | 78.6 | 81.8 | +0.4 |

By series (n ≥ 50):

| Series | n | Hit − mid (pp) | z |
|---|---|---|---|
| 3PT | 362 | +2.0 | 1.02 |
| AST | 276 | −0.4 | — |
| PTS | 444 | +1.8 | — |
| REB | 382 | +3.2 | 2.06 |
| STL | 56 | +6.4 | 2.00 |
| Game TOTAL | 59 | +7.8 | 2.04 |
| SPREAD | 82 | 0.0 | — |

The 1H and 1Q NO legs (12 in total) went 7 of 12, but the sample is too small to read.

Daily gaps against the mid swing from −4.3 to +35.7 pp: Dec 8 had only 33 legs, and Dec 25 was +11.3 pp on 82 legs. The pooled excess over the ask, +0.7 pp, is about the size of the taker fee.

**G4 verdict: confirmed.** The NBA NO "win" is the NO side's usual half-spread effect (§3.4), not a selection edge. Do not tilt stakes toward it. For pricing NBA NO legs, the ask is at least as good as the mid.

---

## 6. Passed winners: what we left on the table (`p10_passed_vs_placed.json`)

Offered tracker legs (`panel_cls`, Dec 3–26), with the tracker mid, split by whether the same ticker and side was placed on any ticket:

| Mid band | Offered, not placed: n | Hit | Mid | Gap | Placed: n | Placed share |
|---|---|---|---|---|---|---|
| ≥ 0.97 | 1,575 | **97.8** | 97.5 | +0.3 | 4 | **0.25%** |
| 0.93–0.97 | 4,457 | **94.8** | 94.8 | 0.0 | 184 | 4.0% |
| 0.90–0.93 | 3,562 | 91.3 | 91.3 | 0.0 | 662 | 15.7% |
| 0.85–0.90 | 5,145 | 88.1 | 87.4 | +0.7 | 986 | 16.1% |
| < 0.85 | 14,880 | 74.2 | 73.5 | +0.7 | 910 | 5.8% |

Among tight non-NCAAB legs at mid ≥ 0.93, NBA NO had 1,433 offered, hitting 94.6%, and 114 placed. NBA YES had 332 offered (94.6%) and 26 placed. NHL NO had 177 offered (93.8%) and 5 placed.

- **The offered pool is calibrated to the mid in every band**, with no gap above 0.7 pp. So there is nothing to gain by "picking better" inside a band. The gain comes from **which band** a ticket draws from.
- Placed legs at 93–97c by tracker mid hit 89.7% (−4.0 pp, z −1.76). But by *placement-time* mid, the 326 unique placed legs in that band hit well: PROT YES 98.8% (82 legs), NO ceilings 92.9% against a mid of 94.4% (198), standard YES 92.6% (27).
- The two mids disagree because the tracker snapshot and the placement quote are taken at different times. **Treat the −4.0 pp as a join-timing artifact, not a selection failure.** The shadow writer in §8 logs placement-time quotes for every candidate, placed or passed, so this is measured on matching timestamps next time.

---

## 7. Dabble 16-leg accuracy (re-used from CLA-452 and CLA-393)

- 902 graded Dabble slip legs over 74 slips hit **66.9% against a logged `pf` of 67.1%**. The legs are calibrated.
- At about 0.67 per leg, a 16-leg slip is clean with probability 0.669¹⁶ = **0.16%**.
- At 0.93 per leg the same slip is 0.93¹⁶ = 31.3%. At 0.95 it is 44.0%, and at 0.965 it is 56.6%.
- CLA-393 found that Dabble legs with a Kalshi mid ≥ 0.965 hit about 95%.

So the G2 rule carries over: a Dabble leg's probability is its matched Kalshi mid (or Dabble no-vig `q` where no Kalshi market exists), and the 16 legs should come from the mid ≥ 0.93 band. Slips stay at exactly 16 legs, Blaine places them himself, and on NHL slates the goalie wait still applies. This post-mortem has no Dabble rows after Dec 11, so the rule is shadow-only.

---

## 8. Specification: features, thresholds and pseudocode

### 8.1 Feature definitions (all as of the placement or candidate timestamp)

| Feature | Definition |
|---|---|
| `bid`, `ask` | Side-specific best bid and best ask at the quote timestamp. For a NO leg, use the NO bid and NO ask, not the YES quote. |
| `width_c` | `round(100·(ask − bid))` |
| `two_sided` | `bid ≥ 0.30` and `ask ≤ 0.99` and `width_c ≤ 7` |
| `mid` | `(ask + bid)/2` if `two_sided`, else null |
| `p_leg` | `mid` if `two_sided`. Otherwise `min(ask, p_engine)` and flag `UNPRICED_MID`. |
| `q90` | `mid ≥ 0.90` and `width_c ≤ 4` (price-qualified 90% leg) |
| `model_gap` | `cp − mid` (warning flag only) |
| `flag_model_over` | `model_gap ≥ 0.05` |
| `veto_wide_yes` | `side == "yes"` and `width_c ≥ 8` |
| `P_mid` | Π `p_leg` over ticket legs |
| `P_ask` | Π `ask` over ticket legs |
| `posted_mult` | `1 / fill price`. Before the fill, use `1 / P_ask`. |
| `excess_legs` | Number of legs on the ticket minus `k_min`, where `k_min` is the fewest legs taken in descending `p_leg` order (subject to the existing per-player, per-game and reuse caps) whose Π(1/ask) reaches the target multiple. |

### 8.2 Rules and thresholds

| Id | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| GAP-R1 | Leg and joint probability = mid. Drop `min(model, mid)` and any flat cap. | — | §3.1: z 2.24 (ask), 2.39 (`min`), 2.88 (model), 3.02 (cap) | Shadow, counted |
| GAP-R2 | A leg is "90%+" (and counts against Blaine's probability floor) only if `q90` holds. The model never qualifies a leg. | mid ≥ 0.90, width ≤ 4c | §3.1: model 90+ / mid < 90 legs hit 86.8% against a claimed 91.2% (280 legs) | Shadow |
| GAP-R3 | Build each rung with the fewest legs: add legs in descending `p_leg` order until Π(1/ask) ≥ target. Log `excess_legs`. Do not post above 500x. | `excess_legs = 0`; `posted_mult ≤ 500` | §4.1–4.3: fill ratio 0.41 at 500x+; 25+ leg tickets 1 of 168 with ≤ 1 miss against 5.4 expected | Shadow |
| GAP-R4 | Veto YES legs quoted 8c+ wide. | `width_c ≥ 8` | §3.4: −16.9 pp against the ask, z −3.24, 79 legs. This duplicates the existing standard-wide veto. | Already covered; re-counted |
| GAP-F1 | Flag `model_gap ≥ +5c` | — | §3.2: −4.9 pp against the mid, z −1.09 | Flag only |
| GAP-F2 | Report `P_mid` and `P_ask` side by side on every pre-bet audit. Warn when `P_ask / P_mid > 1.5` or `P_mid < 0.10`. | — | §3.3: Π ask about 2x realized below 10% | Audit field |

The existing standing rules stay unchanged:

- Every Kalshi parlay uses Protected Picks.
- YES player props must be `*PROT`; `*PROT` YES needs 96c+.
- No NCAAB legs on live tickets.
- If a safer ceiling rung is capped, switch to a different player rather than a tighter rung.
- Dabble slips are exactly 16 legs.

GAP-R3 ranks and drops legs. It never substitutes a tighter rung on the same player.

The 500x cap in GAP-R3 conflicts with the current 50–1000x ladder (`CLAUDE_TWIN_RUNBOOK.md`). It is a proposal for Blaine to review, not a change. Until he decides, the shadow writer logs 1000x rungs as `skipped` with a reason, and the live ladder is untouched.

### 8.3 Pseudocode

```
for each candidate ticket T (pool legs L, target multiple X):
    for leg in L:
        leg.mid  = (leg.ask + leg.bid)/2 if two_sided(leg) else None
        leg.p    = leg.mid if leg.mid is not None else min(leg.ask, leg.p_engine)
        leg.q90  = leg.mid is not None and leg.mid >= 0.90 and leg.width_c <= 4
        leg.veto = (leg.side == "yes" and leg.width_c >= 8) or existing_vetoes(leg)
    K = [l for l in sorted(L, key=-p) if not l.veto]   # respects entity/game/reuse caps
    chosen, mult = [], 1.0
    for l in K:
        if mult >= X: break
        chosen.append(l); mult *= 1/l.ask
    P_mid = prod(l.p for l in chosen); P_ask = prod(l.ask for l in chosen)
    emit shadow row (schema 8.4); do not alter the live builder
```

### 8.4 Shadow-output schema

One JSON line per candidate ticket. Written to `research/claude_architect/reports/CLA-463_scripts/shadow/gap_shadow_<slate>.jsonl`; production paths are not touched.

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `built_at` | str | Slate date and build timestamp (PT ISO-8601) |
| `rung_target` | float | Target multiple (for example 100) |
| `legs` | list | Each leg: `{ticker, side, bid, ask, width_c, mid, p_leg, p_engine, cp, q90, veto_wide_yes, flag_model_over, class, game, entity}` |
| `n_legs`, `k_min`, `excess_legs` | int | §8.1 |
| `P_mid`, `P_ask`, `ratio_ask_mid` | float | §8.1 |
| `posted_mult_est`, `over_500x` | float, bool | `1/P_ask`, and whether it exceeds 500 |
| `n_q90`, `n_not_q90_model90` | int | Legs passing GAP-R2, and legs the model rates 90%+ that fail it |
| `would_place_live` | bool | Always false (research only) |
| Grading fields, filled after settlement by the post-mortem job (`graded_at`, `y_legs`, `n_missed`, `clean`, `fill_price`, `revenue`) | — | Post-mortem only |

Each slate also gets one summary line: candidate count, Σ`P_mid`, Σ`P_ask`, realized clean, realized ≤ 1 miss, mean `excess_legs`, and running Brier for `p_leg` against the ask and `cp`.

### 8.5 Prototype

The file is `CLA-463_scripts/cla463_gap_shadow.py`. It uses only the standard library, reads a pool JSON file given as an argument, and writes only the shadow path. It was not run because Python is refused in this runner. Before using it, run it once in an interactive session on `data/prewarm_pool/placer_compat_pool.json` and check the output.

---

## 9. Promotion criteria

These follow the standing orders: Blaine signs off, paper-test first, every variant goes in the ledger, one holdout stays untouched, and the forward t-stat must be ≥ 3.0.

1. **Holdout.** Dec 27, 2026 onward stays sealed until Blaine opens it. The forward test starts on the first slate after he does, or on fresh slates he names.
2. **GAP-R1 (mid as leg probability).** Promote if, over ≥ 1,500 new unique legs on ≥ 10 slates, the paired Brier difference against each alternative has t ≥ 3.0, game-clustered. The alternatives are the ask, `cp`, `min(cp, mid)` and the 0.945 cap. Here t ≥ 3.0 is already met in-sample against the cap and is 2.2–2.9 against the others.
3. **GAP-R2 (90% floor by mid).** Promote if legs that fail `q90` but have model ≥ 0.90 hit at least 3 pp under the model, with t ≥ 3.0, over ≥ 300 new legs.
4. **GAP-R3 (fewest legs, 500x cap).** This is a construction rule, so it is judged on tickets. Over ≥ 60 shadow tickets, the clean or ≤ 1-miss count must exceed the as-built ticket set at the same target multiple, and realized ÷ Σ`P_mid` must be ≥ 0.8. The 500x cap is promoted only if ≥ 10 new 500x+ fills still show a fill ratio below 0.6.
5. **GAP-F1 and GAP-F2** stay flags until a rule built on them meets condition 2's bar.
6. **Paper single-contract first.** Any rule that passes is paper-tested on single contracts for one week before Blaine sees it for live use.

---

## 10. Multiple-testing ledger (every version tested in this brief)

| # | Test | n | Statistic | Outcome |
|---|---|---|---|---|
| 1–6 | Paired Brier vs mid: ask, `min(cp, mid)`, `min(pe, mid)`, `pe`, `cp`, cap 0.945 (all) | 3,867 | z 2.24, 2.39, −0.79, −0.14, 2.88, 3.02 | Mid kept |
| 7–12 | The same six, late window only | 2,767 | z 2.30, 1.94, −0.74, 0.09, 2.29, 2.55 | Consistent |
| 13–17 | `cp − mid` bands (5) | 187–1,236 | Largest \|z\| 1.09 | Null |
| 18–25 | Side × width cells (8) | 48–2,254 | YES 8c+ z −3.24 against the ask | Duplicates an existing veto |
| 26–27 | Side micro-price λ (YES, NO), walk-forward | 1,295 / 1,855 | ΔBrier −0.00011 ± 0.00168; −0.00001 ± 0.00005 | Rejected |
| 28–34 | Drop rules G2a, G2b, G2c, G2d, G4, NCAAB, PROT < 96c (`p4_rule_counterfactuals.jsonl`) | 223 tickets | Rescued: 6 vs 2.0 expected; 60 vs 59.9; 3 vs 2.0; 1 vs 1.3; 17 vs 14.4; 4 vs 3.8; 23 vs 7.0 | Only PROT < 96c (an existing rule) beats chance |
| 35–42 | Top-k truncation k ∈ {3, 4, 5, 6, 8, 10, 12, 16} | ~220 tickets each | See §4.3 | Hit-rate fix, no profit fix |
| 43–45 | Top-k unique-leg calibration, k ∈ {3, 6, 10} | 474 / 894 / 1,401 | z 3.30 / 2.54 / 0.70 against the mid | This is the NO-side half-spread effect |
| 46–52 | P-clean reliability bins (6) plus late | 1,825 sets | Late gap +8.0 pp, z 3.04 | Π mid is conservative |
| 53–56 | NBA NO slice: all, early, late, bands | 1,747 | +0.7 pp over the ask | Null after fees |
| 57–61 | Passed vs placed by band (5) | 29,000+ | Largest \|z\| 1.91 | Timing artifact |

With 61 tests, a Bonferroni threshold at α = 0.05 is about z = 3.3. Nothing new clears it:

- The two z ≥ 3 *improvements* (the top-3 unique legs and the late P-clean gap) both measure the known NO-side half-spread, not a selection rule.
- The two z ≥ 3 *rejections* (the cap at z 3.02 and wide YES at z −3.24) confirm existing positions.

The queue owner should record this family in `hypothesis_families.jsonl` as "current-gaps post-mortem": 61 versions, 0 promotions. This brief does not write that file.

---

## 11. Red-team notes (Maya)

- **Selection bias in placed legs.** Every leg-level number is conditional on the builder having chosen the leg. The mid stays calibrated on the offered universe as well (§6), which supports GAP-R1 beyond placed legs.
- **Ticket dependence.** Tickets share legs, so ticket-level Poisson tails (§3.3, §4.1) over-state the evidence. The sub-ticket analysis uses date-clustered SEs, and the conclusions agree with CLA-455 and CLA-456, which used different methods.
- **Fill ratio sample.** The fill ratios rest on only 35 December tickets with every leg priced. The 500x+ ratio of 0.41 rests on 10. That is why GAP-R3's cap needs fresh fills before promotion.
- **`cp` fallback.** 39% of `cp` values equal the ask. §3.2 restricts to true model rows, and the conclusion that the model adds nothing is unchanged.
- **Mid quality.** A mid computed from an empty book is meaningless. GAP-R1 defines the mid only for two-sided quotes (bid ≥ 0.30, width ≤ 7c), and §3.4 used bid ≥ 0.30. The early-window dispersion of 3.2 points at low-bid mids; the late window (0.96) is clean.
- **Cash-outs.** The $8.55 December settlement revenue excludes cash-out proceeds. The dollar table is a floor, not a P&L.
- **No MLB.** The season is off, so there are no MLB legs. The rules are sport-agnostic and must be re-checked on MLB rows once they exist.

---

## 12. Files

All under `research/claude_architect/reports/CLA-463_scripts/`:

| File | Content |
|---|---|
| `README.md` | Exact one-line `jq` programs for every pass |
| `p1_arm_calibration.json` | Leg calibration by probability arm, all, early and late |
| `p2_paired_brier_and_90band.json` | Paired Brier differences and 90%+ bands |
| `p3_ticket_joint_calibration.json` | Ticket-level expected and realized misses, clean, dispersion; by sports, concentration and length |
| `p4_rule_counterfactuals.jsonl` | Two-sided drop rules: missed legs removed, passed winners lost, rescued against expected |
| `p5_model_minus_mid_bands.json` | `cp − mid` bands, model rows only, by class and sport |
| `p6_topk_truncation.jsonl` | Top-k-by-mid ticket replay |
| `p7_nba_no_slice.json` | NBA NO slice |
| `p8_side_width_microprice.json` | Side × width cells and the walk-forward λ |
| `p9_topk_unique_legs.jsonl` | Deduplicated top-k legs with date-clustered z |
| `p10_passed_vs_placed.json` | Offered against placed legs by mid band |
| `p11_ticket_pclean_reliability.json` | P-clean reliability bins |
| `cla463_gap_shadow.py` | Shadow-writer prototype (not run) |

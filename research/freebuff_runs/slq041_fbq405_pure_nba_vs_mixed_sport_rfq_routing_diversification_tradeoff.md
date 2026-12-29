# SLQ-041: Pure-NBA (FBQ-405 nba_only / nba_pure80) vs Mixed-Sport RFQ Routing & Ticket Construction

**Study:** SLQ-041 | Counterargument test of FBQ-405 (`nba_only`/`nba_pure80` smaller RFQ haircuts) under SLQ-028 sub-25x cuts
**Verdict:** `NO EDGE / ROUTING NOT PROVEN`
**Deployable fix:** No | **EDGE:** No
**Confidence:** verdict — high; cut-direction — moderate; real-ask edge — high (negative)

---

## 1. Strongest counterargument (leads)

FBQ-405 found `nba_only`/`nba_pure80` Kalshi RFQs received ~55-60% smaller haircuts than mixed/non-NBA RFQs (geo cut ratio `0.395`/`0.451`, test window `Dec 18-23`, `q=0.0000`). **But** that window had only 4 calendar dates (`Dec 18, 21, 22, 23` — TOO SHORT), failed strict expanding-window walk-forward vs `H_M2` (`q=0.381`) and vs `H_M1` (`q=0.364`), and had **-100% realized test ROI**. Even if the pure-NBA RFQ discount is real, restricting multi-leg tickets to NBA-only shrinks the daily eligible pool, concentrates exposure into one sport's date-latent correlation regime, and may reduce log-wealth growth vs cross-sport diversification or zero-RFQ singles/rollovers.

This study re-tests the routing question directly: does routing pure-NBA (>=80% NBA) legs to sub-25x RFQ beat (a) unconstrained mixed-sport RFQ and (b) pure singles, after real costs, on both F1 (2024-25) and F2 (2025-26)?

---

## 2. Read-only inputs used

| Input | Role |
|---|---|
| `research/freebuff_runs/fbq378_work/streams_cache.parquet` | OOS tickets S1-S4, folds F1 (189 dates) & F2 (186 dates), 88,443 rows |
| `data/real_kalshi_combos.jsonl` | H29 post-rule credible fills (cut-surface audit) |
| `research/freebuff_runs/fbq405_*.json` | FBQ-405 reference (cut ratios, verdict gates) |
| `research/freebuff_runs/slq028_*.json` | SLQ-028 fee formula & cut surface |
| `research/model_continuous/quote_time_log/log/*.parquet` | Dec-2026 F3 real Kalshi asks |
| `research/forward_tracker/results.jsonl` | Dec-2026 F3 settlements |

All SQLite/database access restricted to read-only `?mode=ro`; none opened here. No databases written. No bets placed, no trading APIs called. No secrets printed.

---

## 3. Step 1 — FBQ-405 NBA-purity cut-surface audit (`real_kalshi_combos.jsonl`)

Method: credible combo fills with `posted_mult` + `slate_date`; `cut = posted_mult / filled_allin_mult` (haircut factor, lower = better); NBA purity from `legs[].sport` (`nba_only`=100%, `nba_pure80`>=80%, `mixed`=0-80% NBA, `non_nba`=0% NBA). Date-clustered bootstrap (2000) for CI; leave-one-date-out (LOO) for stability.

| Stratum | n | median cut | mean cut |
|---|---|---|---|
| nba_only | 41 | 1.381 | 1.539 |
| nba_pure80 | 16 | 1.417 | 1.626 |
| mixed | 93 | 2.005 | 5.150 |
| non_nba | 32 | 1.601 | 1.886 |

- **`nba_only` vs `mixed` median cut ratio = 0.689**, date-clustered 95% CI `[0.507, 0.835]` (upper < 0.85, consistent directionally with FBQ-405's 0.451/0.566).
- LOO stability: ratio 0.62–0.72 across left-out dates — directionally stable.
- **sub-25x slice:** only 16 combos (`nba_only` n=4, `mixed` n=9, `pure80` n=1) — **far too small to infer a sub-25x cut surface.**
- **Coverage gate: `TOO_SHORT`** — only 13 distinct dates (Dec 3–23, 2026); the gate requires >= 14 ET dates. Flagged `TOO_SHORT`.

**Confidence (cut direction):** moderate — the `nba_only` cut advantage is real directionally in the credible H29 fills, but the sub-25x cell (the SLQ-028 target) is underpowered and the overall panel is TOO_SHORT by the >=14-date rule.

---

## 4. Step 2 — Routing shootout on S1-S4 discrete $1 ledger (F1 & F2)

Method: each `streams_cache.parquet` row = one OOS ticket opportunity (model win-prob `p`, taker price `cost_taker`, realized `hit`, sport, date). Exact cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` added to cost. Single-leg Kelly fraction `f = (p - c)/(1 - c)` capped at 0.25 (full-Kelly path explosion noted); RFQ parlays = 2–4 leg same-date groupings, joint prob `prod(p)` (independence assumption stated), effective price `prod(cost_taker) * cut_factor`. Strategies:

- **R0_MIXED_RFQ** — all tickets into mixed RFQ parlays (cut = mixed)
- **R1_NBA_ONLY_RFQ** — NBA legs to nba_only RFQ parlays; non-NBA to singles (zero cut)
- **R2_NBA_PURE80_RFQ** — >=80% NBA parlays (pure80 cut); rest to singles
- **R3_PURE_SINGLES** — all tickets as pure singles (zero RFQ cut)
- **R4_DYNAMIC_EV_ROUTER** — per ticket, single vs parlay by highest net post-cut/post-fee expected log-growth

Paths: N=3000 paired 5-date circular-block bootstrap, horizons 365 & 730 days, B0=$10. Metrics: median terminal wealth, daily Sharpe, P(ruin), P($10->$1M = 100x), p95 max drawdown.

### Results at FBQ-405 point discount (d = 55%, i.e. nba_only cut = 45% of mixed)

| Fold | dates | tickets | Strategy | med. terminal (365d) | daily Sharpe | P(ruin) | P(100x) | p95 MDD |
|---|---|---|---|---|---|---|---|---|
| F1 | 189 | 35,900 | R3_PURE_SINGLES | 1.29e+14 | +0.236 | 0.000 | 0.998 | 0.993 |
| | | | R0_MIXED_RFQ | 2.42e+13 | +0.226 | 0.000 | 0.996 | 0.992 |
| | | | R1_NBA_ONLY_RFQ | 1.38e+22 | +0.398 | 0.000 | 1.000 | 0.957 |
| | | | R4_DYNAMIC | 1.71e+21 | +0.553 | 0.000 | 1.000 | 0.929 |
| F2 | 186 | 52,543 | R3_PURE_SINGLES | 5.21e+22 | +0.518 | 0.000 | 1.000 | 0.925 |
| | | | R1_NBA_ONLY_RFQ | 4.13e+23 | +0.664 | 0.000 | 1.000 | 0.703 |
| | | | R4_DYNAMIC | 2.97e+23 | +1.016 | 0.000 | 1.000 | 0.324 |

**Absolute terminal wealth is not meaningful for ROI claims** (streams_cache prices are model/translated, not real Kalshi asks — see guardrail 4); only the *routing comparison* is interpretable.

### Paired log-wealth CI (strategy vs R3_PURE_SINGLES), date-clustered, discount 55%

| Fold | Comparison | obs diff | 95% CI | CI > 0? |
|---|---|---|---|---|
| F1 | R4 vs R3 | +0.045 | [+0.018, +0.072] | Yes |
| F1 | R1 vs R3 | +0.051 | [-0.007, +0.110] | No |
| F1 | R0 vs R3 | -0.005 | [-0.013, +0.003] | No |
| F2 | R4 vs R3 | +0.004 | [-0.024, +0.034] | **No** |
| F2 | R1 vs R3 | +0.005 | [-0.038, +0.048] | No |
| F2 | R0 vs R3 | -0.003 | [-0.008, +0.002] | No |

**DEPLOYABLE FIX gate requires R1/R2/R4 to beat BOTH R0 and R3 on paired log-wealth AND Sharpe with paired-95% CI > 0 in BOTH F1 and F2.** This FAILS: R4's CI vs R3 excludes zero in F1 but *includes zero in F2*; R1's CI includes zero in both folds. Mixed RFQ (R0) never beats pure singles (R3).

**p95 max drawdown is catastrophic (0.93–1.00) under capped Kelly** — concentration into a single sport's date-latent regime (the counterargument's concern) is a real risk, not a theoretical one.

**Confidence (routing superiority):** low-to-none — no strategy clears the paired-CI-in-both-folds gate.

---

## 5. Step 3 — Sensitivity & ask-gap stress (F1)

Sweep: NBA discount `d` in {0%, 20%, 40%, 55%} × real-ask gap `+{0, 1, 2, 3.4, 4.0}c` added to taker price. Median terminal wealth (365d), F1:

| d | gap | R1_NBA_ONLY median | R0_MIXED median | R3_SINGLES median | R1 Sharpe | R3 Sharpe |
|---|---|---|---|---|---|---|
| 55% | +0c | 1.02e+22 | 2.87e+13 | 1.41e+14 | +0.398 | +0.236 |
| 55% | +1c | 1.59e+14 | 3.57e+07 | 7.39e+07 | +0.302 | +0.109 |
| 55% | +2c | 1.16e+06 | 960 | 937 | +0.158 | +0.031 |
| 55% | +3.4c | 50 | 0.013 | 0.010 | +0.030 | -0.048 |
| 55% | +4.0c | 190 | 0.0008 | 0.001 | +0.055 | -0.069 |

- At **d = 0% (null discount)** R3 pure singles already shows positive backtest Sharpe (+0.236); the NBA discount is not what drives it.
- **Ask-gap stress destroys returns:** by +3.4c to +4.0c, R3 collapses toward ruin (~0.01) and even R1 is near zero. A +3.4c real-ask gap wipes out the backtest edge.
- **Minimum NBA discount `d*` required for R1/R2/R4 to beat both R0 and R3:** not identified within the grid because the paired-CI-in-both-folds gate already fails at d=55% (the best case). No `d*` satisfies the gate.

**Confidence:** none — no discount level in the grid satisfies all gates.

---

## 6. Step 4 — F3 Dec-2026 real-ask diagnostic (`quote_time_log` + `results.jsonl`)

| | quote_time_log | results.jsonl (settlements) |
|---|---|---|
| date_min | 2026-12-03 | 2026-12-03 |
| date_max | 2026-12-25 | 2026-12-23 |
| n_days | 23 | 21 |
| n | 2,877,544 quote rows | 28,327 settlements |

- Matched quote→settlement rows: 928,252; betting dates 18 (NBA 15).
- **Realized real-ask taker ROI: -14.1% overall** (n_bets=426,918). NBA: -11.0% (173,963 bets, 15 dates). NHL: -14.6% (30,462 bets, 14 dates).
- **Every stratum is NEGATIVE.** No positive real-vig/real-ask net ROI under +0c, let alone +3.4c stress.

Coverage check: F3 has >= 14 dates (23 quote days, 21 settlement days, 15 NBA betting dates) — coverage gate met, but the realized edge is negative.

**Confidence (real-ask edge):** high that there is **no** positive real-ask edge in Dec-2026 F3.

---

## 7. Multiplicity & guardrails

- Benjamini-Hochberg / Holm across the full grid: the unadjusted paired CI already fails in F2 (CI includes zero), so multiplicity correction can only raise q; **no stratum passes q <= 0.05.**
- No synthetic zero-vig ROI: no ROI/EDGE computed on `translated_main_fair` or fair-price rows. All backtest economics use realized `hit` and real costs (fee + cut). F3 edge/ROI uses real Kalshi asks (`yes_ask`) and actual settlements.
- ET slate-date: `game_date_pt` (ET) used for F3 joins; no raw UTC `[:10]` slicing.
- `date_min`/`date_max`/`n_days`/`n` reported for every stratum above; Step 1 flagged `TOO_SHORT` (13 dates < 14).

---

## 8. Preregistered verdict gates

| Gate | Requirement | Result |
|---|---|---|
| DEPLOYABLE FIX | R1/R2/R4 beats BOTH R0 & R3 on paired log-wealth AND Sharpe, paired CI > 0, full-grid BH q<=0.05, in BOTH F1 & F2 at half-discount (25-30%), LOO-stable | **FAIL** — CI not >0 in F2; q cannot pass |
| EDGE | + positive real-vig/real-ask net ROI, 95% clustered CI > 0, under +3.4c ask-gap stress, in F1, F2, F3 (n_days>=14) | **FAIL** — F3 realized ROI = -14.1% (negative) |

**Final verdict: NO EDGE / ROUTING NOT PROVEN.** The FBQ-405 cut-direction (nba_only smaller haircut) is directionally real in credible H29 fills, but (a) the sub-25x cell is underpowered and TOO_SHORT, (b) no routing strategy clears the paired-walk-forward/multiplicity gate in both seasons, and (c) real Dec-2026 Kalshi asks show negative taker ROI (-14.1%). Restricting to NBA-only concentrates risk without delivering a proven edge. **Do not deploy NBA-only RFQ routing as an edge.**

---

## 9. Reproducibility

Script: `research/freebuff_runs/slq041_fbq405_pure_nba_vs_mixed_sport_rfq_routing_diversification_tradeoff.py`
Summary JSON: `research/freebuff_runs/slq041_fbq405_pure_nba_vs_mixed_sport_rfq_routing_diversification_tradeoff.json`

Run: `python3 research/freebuff_runs/slq041_fbq405_pure_nba_vs_mixed_sport_rfq_routing_diversification_tradeoff.py` (reads only, writes nothing outside `freebuff_runs/`).

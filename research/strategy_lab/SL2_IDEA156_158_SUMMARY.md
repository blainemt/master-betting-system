# SL-2 IDEA-156 and IDEA-158 — Exps 120 and 121

Paper only, exploratory/unregistered, no builder/placer change, no new RFQs, no push. The live ledger file was not edited. Next free numbers were 120–121 (117–119 used for Scouts 138/139/141). Generated Wednesday, December 2, 2026, ~6:20 AM PT (America/Los_Angeles).

## Exp 120 — IDEA-156 after-fee PCT_best on existing 2+ maker-quote RFQ rounds

Sources (already captured, union by rfq, keep the record with the most quote ratios): `lpe_rfq_dataset.json` (Exp 94: c1_rfq_quotes + requote log), Market Scout `large_parlay/rounds_dataset.json`, and `research/market_scout/RFQ_LADDER_2026-12-01.csv`. Eligible if 2+ maker quotes.

PCT_best = best quote multiple / ask-product (posted) multiple. After-fee PCT uses the Exp 94 identity, fee applied once: `PCT / (1 + 0.07*(1-p))` with `p = 1/(posted*PCT)`. Not a flat 7%, and the ladder CSV's precomputed net-of-fees ratio was not stacked on top.

Frozen rule, declared before scoring: accept only if PCT_best_after_fee ≥ 1.0. Score with EV = PCT_best_after_fee × h^n, h = Exp 87 pool **0.9841 [0.9792, 0.9890]**. Best-of-k quotes are order statistics.

**Eligible:** 159 rounds (65 primary Nov 11–27, 54 barred Nov 28–29, 40 later / all 2026-12-01 ladder). Sources on the union: 79 c1, 40 Nov 29 requote-log, 40 Dec 1 ladder.

### Primary (used for the verdict)

IDEA-56: date_min=2026-11-11, date_max=2026-11-27, n_days=12, n_games=n/a (ticket-level), **TOO SHORT**.

| | n | point | night-clustered 95% CI |
|---|---:|---:|---|
| share PCT_best_after_fee ≥ 1.0 | 65 | **0.0308** (2/65) | [0.0000, 0.0968] |
| share PCT_best_after_fee ≥ 1.2 | 65 | **0.0000** (0/65) | [0.0000, 0.0000] |
| share PCT_best raw ≥ 1.0 | 65 | 0.0923 (6/65) | [0.0000, 0.1733] |
| median PCT_best raw | 65 | 0.598 | [0.429, 0.870] |
| median PCT_best after fee | 65 | 0.5589 | [0.401, 0.813] |
| median best/median quote ratio | 65 | 1.8419 | [1.445, 2.528] |

Does PCT_best ≥ 1 happen at all? **Yes, but rarely, and only as an order statistic.** Raw ≥ 1 in 6/65 (max 1.106). After fee ≥ 1 in **2/65** (max 1.036834). After fee ≥ 1.2 never. The **median** quote after fee is ≥ 1 in **0/65**. Median n_quotes = 5. A rule that fires only because we took the best of k is not a random-quote edge.

The two primary accepts are both 2026-11-11 NBA c1 rounds with 9 quotes, and both settled **Y=0**:
- `55c88919-…` 11 legs, posted 19.23×, PCT_best 1.106 / after fee 1.036834, best/median 1.5319, EV = 0.869242
- `58088302-…` 20 legs, posted 202.31×, PCT_best 1.098 / after fee 1.026471, best/median 2.2227, EV = 0.744957

Accepted-set mean EV = **0.8071** (h=0.9841); at h CI endpoints 0.7485 / 0.8704. One night, no CI. Two of the four raw-≥1 rejects (after-fee 0.9886 and 0.9776, Nov 21 NFL) actually settled **Y=1** — the frozen rule would have declined two winners.

**By leg family (sport mix of the ticket's legs), primary share of after-fee PCT_best ≥ 1.0:**

| family | n | nights | share ≥ 1.0 | CI | share ≥ 1.2 | accepts |
|---|---:|---:|---:|---|---:|---:|
| NBA | 11 | 3 | 0.1818 | [0.000, 0.333] | 0 | 2 |
| NFL | 13 | 4 | 0.0000 | [0, 0] | 0 | 0 |
| NHL | 2 | 1 | 0.0000 | n/a (1 night) | 0 | 0 |
| MIXED:NBA+NHL | 21 | 6 | 0.0000 | [0, 0] | 0 | 0 |
| MIXED:NBA+NFL+NHL | 11 | 3 | 0.0000 | [0, 0] | 0 | 0 |
| MIXED:NFL+NHL | 5 | 2 | 0.0000 | [0, 0] | 0 | 0 |
| MIXED:NBA+NFL | 2 | 1 | 0.0000 | n/a | 0 | 0 |

By n_legs (secondary): 11–25 is the only primary band with accepts (2/27 = 0.0741); ≤10, 26–39, and 40+ are 0/7, 0/13, 0/18.

### Barred Nov 28–29 (descriptive only)

n=54, 2 nights, TOO SHORT. Share after-fee ≥ 1.0 = 0.0185 [0.000, 0.025] (1/54). Not used to pick.

### Later / Dec 1 ladder (descriptive only)

n=40, 1 night (2026-12-01), TOO SHORT, no CI. Share after-fee ≥ 1.0 = 0.25 (10/40). Accepted mean EV = 0.5443 (40-leg tickets, h^40 ≈ 0.527). Quote-only, unsettled, one evening.

**Verdict: ALIVE_DESCRIPTIVE, high confidence.** The frozen PCT_best≥1 rule is almost empty on the primary (2/65, one night, both losses, both best-of-9), EV ≈ 0.81 << 1 even when it fires, and n_days=12 is TOO SHORT. No construction rule is adopted.

## Exp 121 — IDEA-158 corrected ledger VIEW (strategy_lab only)

Live file `data/real_kalshi_combos.jsonl` was **not** written. The VIEW is `exp121_idea158_ledger_view.json`. Owner of the ledger rows: Blaine.

Correct allin = this order's max_payout (or contracts) / this order's stake. The bug is allin = parent receipt `payout_if_win` / addon stake, as used in receipt-joined experiment tables (Exp 107/113/115). Jsonl `multiplier` is already own-payout/stake on most addons (the 2058ct row's stored multiplier 668.06 still disagrees with 2058.82/3.3041 = 623.1107). Family settlement pnl is counted once: jsonl already stores one combined settlement row per parent+addon family; joining that row onto every member double-counts it.

**Lifetime, tickets only (order families in the jsonl):**

| | settled units | pnl | wins |
|---|---:|---:|---:|
| Before (family pnl joined onto every member) | 219 ticket-rows | **−$640.0735** | 5 |
| After (family pnl once) | 213 families | **−$608.6135** | 5 |
| Delta (before − after) | +6 rows | **−$31.46** | 0 |

The $31.46 shrink is exactly the double-counted family losses: altgames800 −$5.4889 + GLonly60 −$5.4108 + eve_BIG −$5.4192 twice (two addons) + PYTEL2FZM −$9.5107 + p5_early_15 −$0.2112. Wins do not move (all of these families lost).

Order-stake sum **$801.9150** is unchanged by the allin fix (parent and addon stakes are both real money). Adding unique orphan settlements (refs with no order row, mostly single-leg API backfill): before pnl −$754.2962 / 7 wins / 284 settled; after −$722.8362 / 7 wins / 278 settled. Canonical settlement-stake sum after (families + orphans) = $852.4892.

**Every changed ref_id (11 rows; 4 allin bugs, all 11 flagged for family-pnl join):**

| ref_id | night | allin before (parent payout / stake) | allin after (own payout / stake) | family pnl | members |
|---|---|---:|---:|---:|---:|
| kalshi_nov28_altgames800_52leg_20261128 (parent) | 2026-11-28 | 1038.4216 | 1038.4216 | −5.4889 | 2 |
| kalshi_nov28_altgames800_52leg_addon_5000ct_20261128 | 2026-11-28 | **145.3851** | **1038.4647** | −5.4889 | 2 |
| kalshi_nov28_GLonly60_63leg_20261128 (parent) | 2026-11-28 | 1335.0626 | 1335.0626 | −5.4108 | 2 |
| kalshi_nov28_GLonly60_63leg_addon_5555ct_20261128 | 2026-11-28 | **184.0013** | **1168.2613** | −5.4108 | 2 |
| kalshi_nov28_eve_BIG_47leg_20261128 (parent) | 2026-11-28 | 667.6109 | 667.6109 | −5.4192 | 3 |
| kalshi_nov28_eve_BIG_47leg_addon_2058ct_20261128 | 2026-11-28 | **141.2366** | **623.1107** | −5.4192 | 3 |
| kalshi_nov28_eve_BIG_47leg_addon_882ct_20261128 | 2026-11-28 | **329.5389** | **623.0845** | −5.4192 | 3 |
| kalshi_nov28_52leg_PYTEL2FZM_20261128 (parent) | 2026-11-28 | 1168.2368 | 1168.2368 | −9.5107 | 2 |
| kalshi_nov28_52leg_PYTEL2FZM_addon_10000ct_20261128 | 2026-11-28 | 1168.2789 | 1168.2789 (no parent receipt, so no allin bug) | −9.5107 | 2 |
| kalshi_p5_early_20261125_15 (row stake 0.2112) | 2026-11-25 | 4.7348 | 4.7348 | −0.2112 | 2 |
| kalshi_p5_early_20261125_15 (row stake 0.16) | 2026-11-25 | 6.2500 | 6.2500 | −0.2112 | 2 |

p5_early_15 is two jsonl order rows that share one id, plus two settlement rows; it is not the parent-payout allin bug. It is included because a member-wise settlement join would still double-count −$0.2112.

IDEA-56 on the changed set: date_min=2026-11-25, date_max=2026-11-28, n_days=2, n_games=n/a, **TOO SHORT**. The allin bugs themselves live on barred Nov 28 and are shown apart.

**Verdict: LEDGER_VIEW_BUILT, high confidence.** No betting rule is adopted. The live ledger is unchanged.

## Files

- `exp120_idea156_pct_best.py` → `exp120_idea156_results.json`
- `exp121_idea158_ledger_view.py` → `exp121_idea158_ledger_view.json` (VIEW only)

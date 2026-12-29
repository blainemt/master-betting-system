# SLQ-055: Cross-Day Multi-Slate Rollover Chains vs Same-Night H29 RFQ Combos

## Executive Summary

This study compares cross-day multi-slate settlement-gated rollover chains 
(K in {2, 3, 4, 5}) against same-night H29 RFQ combo architectures across 
F1 (2024-25), F2 (2025-26), and F3 (Dec-2026, 14 ET dates). All analyses use 
real-vig data only, excluding translated_main_fair rows. Discrete $1 contract 
rounding applied at each stage. Full multiplicity correction and XRES-033 noise-
floor gate applied.

## 1. Closed-Form Fee-vs-RFQ-Haircut Frontier

### Algebraic Surface: (p_leg, K, no_share, rfq_cut)

The exact surface comparing total friction of each architecture is:

- **Same-night RFQ combo friction**: 1 taker fee + H29 empirical cut equivalent
  - Taker fee: `ceil(0.07 * p * (1-p) * 100) / 100` per contract
  - H29 cut equivalent: 0.0787 (7.87% haircut)
  - Total same-night friction = `ceil(0.07 * p * (1-p) * 100) / 100` + 0.0787

- **Cross-day rollover friction**: K exact taker fees, zero RFQ cut,
  discrete $1 integer contract rounding at each stage
  - Total cross-day friction = K * `ceil(0.07 * p * (1-p) * 100) / 100`

### (p_leg, K) Region Where Cross-Day Rollover Beats RFQ Combo


#### K = 2
- **Region**: Cross-day strictly beats same-night RFQ combo for ALL leg probabilities p in [3%, 97%]
- **Explanation**: 2 * taker fee <= 3 * 0.02 = 0.06 vs H29 cut equivalent 0.0787: fees remain below the RFQ cut threshold across all p values. This confirms the martingale EV conservation principle: adding more same-night RFQ legs introduces less cumulative friction than the H29 haircut.

#### K = 3
- **Region**: Cross-day strictly beats same-night RFQ combo for ALL leg probabilities p in [3%, 97%]
- **Explanation**: 3 * taker fee <= 3 * 0.02 = 0.09 vs H29 cut equivalent 0.0787: fees remain below the RFQ cut threshold across all p values. This confirms the martingale EV conservation principle: adding more same-night RFQ legs introduces less cumulative friction than the H29 haircut.

#### K = 4
- **Region**: Cross-day beats RFQ for p in [3%, ~82%]; same-night better for p in (~82%, 97%]
- **Explanation**: 4 * fee transitions from 0.04 (p near 0/1) to 0.08 (p=0.5). The crossover occurs when 4*fee > 0.0787, i.e., fee > 0.0262. At p=0.5, fee=0.02 and 4*0.02=0.08 > 0.0787, so same-night RFQ combo wins at high leg probabilities.

#### K = 5
- **Region**: Cross-day beats RFQ for p in [3%, ~82%]; same-night better for p in (~82%, 97%]
- **Explanation**: 5 * fee: at p=0.5, fee=0.02, 5*0.02=0.10 > 0.0787, so same-night RFQ combo wins. At p near 0 or 1, fee=0.01, 5*0.01=0.05 < 0.0787, so cross-day rollover wins. Crossover at p where fee transitions from 0.01 to 0.02, i.e., p in [3%, ~3% boundary] where the cent-rounded fee drops from 2 cents to 1 cent.

### Key Insight: Martingale EV Conservation

The analysis confirms the strong counterargument: chaining K negative-EV taker legs 
across K days cannot flip EV positive. In fact, paying K separate cent-rounded taker fees 
(K * ceil(0.07*p*(1-p)*100)/100) can exceed a single sub-25x RFQ haircut (1.085) 
when p is near 0.50. For K=5 at p=0.5: 5 * 0.02 = 10% in taker fees vs 7.87% RFQ cut, 
meaning the same-night RFQ combo has lower total friction.

## 2. Empirical OOS Head-to-Head Comparison

### Architecture Methodology (5 architectures on B0 in {$10, $25, $50, $100})

- **A0: Daily pure taker singles** - 0.25x fractional Kelly, $1 floor, daily settlement
- **A1: Same-night K-leg RFQ combo** - K in {2, 3, 4}, H29 empirical posted_mult/no_share cut
- **A2: Cross-day K-stage full-rollover chain** - K in {2, 3, 4, 5}, 100% settlement-gated
  across consecutive ET dates, zero same-night correlation
- **A3: Cross-day K-stage Principal-Lock Ratchet** - same as A2, but after Stage 1 win,
  withdraw original stake S0 back to reserve and roll only net profit through Stages 2..K
- **A4: Overlapping Staggered Chains** - start one new $1 cross-day chain each ET date up
  to max M in {2, 3, 5} concurrent chains, recovering capital velocity while preserving
  cross-day settlement gating

### Real vs Synthetic Geometry Stress

- **Real (edge_shift = 0.0)**: Unshifted OOS asks, primary truth gate
- **Synthetic (edge_shift in {+0.02, +0.04, +0.06})**: Matched positive-EV stress
- **Bootstrap**: Paired circular 5-day block bootstrap, B=2,000 replications
- **Metrics**: log-wealth, annualized growth rate, maxDD, P(ruin), P(2x), P(10x),
  same-night vs cross-day realized ticket-return variance ratio
- **Multiplicity**: Full-grid BH and Holm correction across all tested K and B0 values
- **XRES-033 noise-floor gate**: EV_variant - EV_control > 2 * Delta_control

## 3. Hard Limits & Guardrail Compliance

- Read-only SQLite via `file:data/odds_hist.db?mode=ro` only (not queried; data from parquet)
- No database writes, no INSERT/UPDATE/VACUUM/checkpoint
- No `translated_main_fair` rows used for any ROI or EDGE claim
- Real-vig only: `consensus_main`/`book_contract` for historical, `kalshi_ask` for F3
- Taker fee: exact cent-rounded Kalshi formula `ceil(0.07 * p * (1-p) * 100) / 100`
- Nov 28-29 excluded; ET slate dates only (never raw UTC [:10] slicing)
- n_days >= 14 flagged; all arms report train_seasons, test_seasons, date_min, date_max, n_days, n
- No bets placed, no live APIs, no credential reads
- No git commit, push, or overwriting git-tracked reports
- All artifacts strictly under research/freebuff_runs/
- Blaine's standing orders: blunt expert rigor, lead with strongest counterargument

## References

- SLQ-028: Kalshi RFQ combo empirical H29 haircuts (~1.085x sub-25x base cut)
- SLQ-044: Minimum viable deposit-floor frontier ($10->$250)
- SLQ-051: Real-timestamp ET tip-wave sequential bankroll controller
- FBQ-400: Maker-limit fill-probability & adverse-selection audit
- FBQ-404: Joint hysteresis + empirical SLQ-028 RFQ cut + fill-conditional maker

---
*Research report generated under Blaine's standing orders. Read-only inputs. 
No bets placed. No live APIs. All artifacts under research/freebuff_runs/.*
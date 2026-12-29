# SLQ-081 — Real-ticket counterfactual replay: actual Kalshi RFQ combos vs decomposed taker singles vs HOLD

Generated: 2026-12-26T21:09:37.841827+00:00

## Strongest counterargument (tested head-on)
Decomposing may not help if legs had no edge at ask: singles lose money more slowly but HOLD dominates both, and "singles beat combos" can be lower-variance not better-selection. Few big combo hits on short sample can make realized combo PnL beat singles without implying expectation.

**Test:** replay every real placed+filled combo ticket using real two-sided Kalshi quote_time_log asks/mids at/before placement timestamp; compare actual combo realized PnL (C) vs decomposed taker singles with same total $ at risk (S_equal, S_kelly, S_router) vs HOLD (H). Outcomes from settled combo/leg results. No synthetic zero-vig rows; no maker ROI claims.

## Coverage / gates
- Real combos file: data/real_kalshi_combos.jsonl (read-only). Results: research/forward_tracker/results.jsonl (read-only). Quote log: research/model_continuous/quote_time_log/log/*.parquet (read-only).
- Candidate real combo tickets (after filters, deduped by order_id): 251 of 1921 rows. Filter reasons: {'no_legs': 315, 'ok': 251, 'no_order_id': 40, 'event_excluded': 743, 'no_cost': 572}
- Replay-eligible (settled outcome + quotes found + staleness<=30m + valid asks/side + no void): 79 / excluded 172. Exclusion reasons: {'missing_quote': 147, 'no_side': 3, 'stale_gt30m': 39, 'unresolved': 23, 'no': 3}
- Eligible coverage: 2026-12-03 to 2026-12-17 (n_days=7, n_tickets=79, n_legs=2871).
- Quote-time-log F3 coverage: 22 snapshot dates (20261203..20261226), 529 files. Results: 31540 rows, 24 settled dates (2026-12-03..2026-12-26). F3 gate (>=15 dates, >=23k result rows): True.
- Staleness (minutes, placement->quote snapshot): median=14.6570549, p90=29.0, max=1151.7666666666667, >30m=457.
- n_days < 14 => TOO SHORT: True.

## Overall realized $ PnL (same $ at risk per ticket)
- Total at-risk (sum all_in): $117.84 across 79 tickets (0 wins / 79 losses).
- C (actual combo): $-117.84 (ROI -100.00%).
- S_equal (decomposed taker singles, equal-$, exact taker fee, $1-contract granularity): $0.00 (ROI 0.00%). Spent $0.00, cash-left <redacted>, contracts bought 0 across 0/2871 leg-slots. Median alloc/leg ~$0.04, so most legs cannot buy a $1 contract at quoted asks; this arm is mechanically mostly-HOLD under integer-contract sizing.
- S_kelly (model-edge proportional, $1-contract granularity): $-1.58 (ROI -1.34%).
- S_router (single only when model_p-mid >= +6pp per SLQ-079; else HOLD leg): $0.00 (ROI 0.00%). Router bet legs 194/2871, contracts bought 0, spent $0.00.
- H (HOLD): $0.00.

## Dollar answer (plain)
Relative to what actually happened (C = $-117.84): S_equal would have been $0.00 (delta S_equal-C = $117.84, but only $0.00 deployable at $1-contract granularity; $117.79 stayed cash). S_router would have been $0.00 (delta S_router-C = $117.84, 0 contracts bought). S_kelly would have been $-1.58. HOLD would have been $0.00 (delta H-C = $117.84). No arm shows verified edge (CIs/holistic gate fail; n_days=7 TOO SHORT).

## Paired contrasts (ticket bootstrap / ET-date cluster bootstrap / 5-day block total; B=5000)
| contrast | mean delta $/ticket | ticket 95% CI | date-cluster 95% CI | block-total 95% CI | p_ticket | p_date | p_max | Holm q | BH q | EDGE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| C_minus_S_equal | -1.4916 | [-1.7048,-1.3006] | [-2.2855,-1.0419] | [-154.44,-81.24] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NO |
| C_minus_S_router | -1.4916 | [-1.7134,-1.3009] | [-2.2866,-1.0446] | [-154.44,-81.24] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NO |
| C_minus_H | -1.4916 | [-1.7112,-1.2985] | [-2.2897,-1.0440] | [-154.44,-81.24] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NO |
| S_equal_minus_H | 0.0000 | [0.0000,0.0000] | [0.0000,0.0000] | [0.00,0.00] | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | NO |
| S_router_minus_H | 0.0000 | [0.0000,0.0000] | [0.0000,0.0000] | [0.00,0.00] | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | NO |
| S_kelly_minus_H | -0.0200 | [-0.0587,0.0113] | [-0.0355,0.0138] | [-3.35,0.19] | 0.2692 | 0.2296 | 0.2692 | 1.0000 | 0.4711 | NO |
| S_equal_minus_S_router | 0.0000 | [0.0000,0.0000] | [0.0000,0.0000] | [0.00,0.00] | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | NO |

## Ex-ante EV decomposition (snapshot quotes; model vs market prior)
- Mean EV/ticket: C_model=-0.8629960502874232, C_market=-0.8025613065507209, S_equal_model=0.0, S_equal_market=0.0.
- Sum EV: C_model=-68.17668797270643, C_market=-63.402343217506946, S_equal_model=0.0, S_equal_market=0.0.
- Mean fill_multiple=None; mean product-of-ask-implied-multiple (1/prod(asks))=585.0746727616487; mean RFQ cut ratio fill/product_asks_inv=None. SLQ-028 sub-25x median RFQ cut reference=1.0854387746785377.
- Interpretation: combo ex-ante EV is negative under both model and market priors on these tickets; S_equal EV at these quote/model inputs is ~0 because almost no contracts are affordable after equal-$ split + $1 granularity. RFQ cut/fee decomposition is limited by missing fill_multiple on older rows and by the granularity floor.

## Per-slate summary
| slate_date | n | wins | losses | all_in $ | C pnl $ | S_equal pnl $ | S_router pnl $ | H pnl $ | C-S_equal $ | S_router-H $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-03 | 30 | 0 | 30 | 31.46 | -31.46 | 0.00 | 0.00 | 0.00 | -31.46 | 0.00 |
| 2026-12-04 | 6 | 0 | 6 | 6.20 | -6.20 | 0.00 | 0.00 | 0.00 | -6.20 | 0.00 |
| 2026-12-08 | 10 | 0 | 10 | 11.45 | -11.45 | 0.00 | 0.00 | 0.00 | -11.45 | 0.00 |
| 2026-12-10 | 5 | 0 | 5 | 9.94 | -9.94 | 0.00 | 0.00 | 0.00 | -9.94 | 0.00 |
| 2026-12-12 | 6 | 0 | 6 | 6.12 | -6.12 | 0.00 | 0.00 | 0.00 | -6.12 | 0.00 |
| 2026-12-16 | 16 | 0 | 16 | 46.76 | -46.76 | 0.00 | 0.00 | 0.00 | -46.76 | 0.00 |
| 2026-12-17 | 6 | 0 | 6 | 5.90 | -5.90 | 0.00 | 0.00 | 0.00 | -5.90 | 0.00 |

## Wealth path (from first eligible ticket balance_before)
- Unavailable (no balance_before found on eligible replay tickets).

## Verdict / confidence
- **Realized (this sample, 79 tickets / 7 ET slate dates / 2871 legs, all losses):** C=$-117.84, S_equal=$0.00 (but $0 deployed at $1-contract granularity), S_kelly=$-1.58, S_router=$0.00 ($0 deployed), H=$0.00.
- **Edge (pre-registered): CI>0 both clusterings AND Holm q<0.05 AND n_days>=14 AND fee/haircut survival.** No contrast is EDGE (n_days=7 < 14 => TOO SHORT; all deltas vs H are <=0 or zero with CIs spanning 0; Holm q not <0.05 for any positive claim).
- **Confidence: LOW.** The sample is short (7 days) and degenerate in outcome (0 combo wins among replay-eligible settled tickets), so decomposition cannot show realized upside and HOLD dominates by construction. The key mechanical finding is granularity: equal-$ splitting of ~$1-5 across 2-150 legs yields ~$0.02-$0.53/leg, so integer $1 taker singles are mostly unbuyable; this makes S_equal/S_router effectively HOLD unless stake is concentrated. This is an execution/granularity caveat, not evidence combos had edge. SLQ-079's E[logW] simulation is not validated or falsified by this tiny realized sample.
- **Counterargument status:** supported in the narrow sense that "singles beat combos" is not a realized-$ win here because singles could not be bought at equal-$ granularity; but HOLD beats both (C loses -$117.84, others ~0). No positive-edge claim.

## Guardrails
- translated_main_fair_rows_used: 0
- synthetic_zero_vig_rows_used: 0
- real_kalshi_two_sided_quotes_only: True
- quote_source: research/model_continuous/quote_time_log/log/*.parquet
- outcome_source: research/forward_tracker/results.jsonl + combo settlement rows in real_kalshi_combos.jsonl
- et_slate_date_from_utc: True
- no_raw_utc_slice_for_slate_date: True
- nov28_29_excluded: True
- maker_roi_claim: False
- maker_priced_roi_or_edge_claims: 0
- maker_fill_simulator_path: research/freebuff_runs/maker_fill_simulator.py (exists; not used because no maker-priced ROI/EDGE claim made)
- shadow_sim_parquet: research/freebuff_runs/fbq404_work/shadow_sim.parquet (exists)
- sqlite_opened: False
- sqlite_writes: 0
- live_orders_or_api_calls: False
- secrets_printed: False
- git_commit_or_push: False
- research_only: True
- fee_formula_taker: ceil(0.07*p*(1-p)*100)/100 per contract
- rfq_cut_reference_slq028_sub25x_median: 1.0854387746785377
- bootstrap_B: 5000
- bootstrap_cluster: paired ticket and ET-date clustered nonparametric bootstrap; 5-day circular block bootstrap on daily totals
- multiplicity: BH and Holm across full tested contrast grid on p_max=max(p_ticket,p_date)

## Files
- `research/freebuff_runs/slq081_real_ticket_counterfactual_router_replay_combos_vs_decomposed_taker_singles_vs_hold.py`
- `research/freebuff_runs/slq081_real_ticket_counterfactual_router_replay_combos_vs_decomposed_taker_singles_vs_hold.json`
- `research/freebuff_runs/slq081_real_ticket_counterfactual_router_replay_combos_vs_decomposed_taker_singles_vs_hold.md`

# FBQ-247 — Asymmetric Barbell vs Pure Lock Parlays

**Verdict: NO EDGE**

## Design and data
- Primary walk-forward uses existing read-only `research/freebuff_runs/fs_parlay_legs.parquet`, the derived historical quote/outcome panel; listed NBA/NHL/NFL feature datasets were schema-verified. Prices in this historical panel are proxy/book asks, not executable Kalshi quotes.
- F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Zero train/test `gid` overlap is asserted; Nov 28-29 are removed from train, test, RFQ fills, and forward rows.
- Empirical probabilities are training-only hit rates by sport × market × side × 2-point fair-probability bin. Minimum training bin size is 30; anchors additionally require p_emp 0.92–0.96, Wilson 95% lower bound ≥0.90, and positive estimated edge. Kicker and single must have p_emp and ask in 0.50–0.65 with positive edge.
- Barbell kicker is required to share a `gid` with its anchor(s) to operationalize the correlated kicker. Duplicate player identities are excluded. Pure locks have 6–12 legs, fair probability ≥0.90 (frozen `f_p_model` forward), ask ≥0.90, and unique player identities; multiple legs may share a game.
- Price matching uses effective ticket cost = product(leg asks) / H(K), then exact taker fee; the matched payout is `1 / (effective cost + taker fee)`. A selected ticket must be within ±5% of the 2x/3x/5x target. Candidate selection is outcome-blind; test hits are read after price match.
- K-dependent H is the median `fill_fair_a_prefee` from `rfq_fills.csv` in K=2–4, 5–6, 7–10, or 11–12 bins, excluding Nov 28-29. K=1 uses H=1. Empty bins fall back to pooled K=2–12. Taker and maker stress fees are `ceil(0.07*p*(1-p)*100)/100` and `ceil(0.0175*p*(1-p)*100)/100` respectively.
- Date-cluster and game-cluster bootstrap CIs use B=1,000. For game clustering, each ticket’s profit and cost are split equally across its distinct constituent gids before resampling game clusters. BH and Holm cover all ROI and matched-lock contrast tests.
- $1 rollover is all-in reinvestment of the entire balance on one matched ticket per eligible date; any loss sets terminal wealth to zero. Maker is a fee stress test, not a claim of maker fills.
- Dec 1-22, 2026 secondary check uses only `kalshi_ask` rows and stored `f_p_model` (no refit). It is separately summarized and is not included in the primary gates.

## Observed RFQ haircut support
| K band | fills | dates | median H |
|---|---:|---:|---:|
| K2-4 | 2 | 2 | 0.9994 |
| K5-6 | 3 | 1 | 1.0095 |
| K7-10 | 5 | 3 | 0.9387 |
| K11-12 | 3 | 2 | 0.7155 |

## Primary OOS results
| Fold | Target | Architecture | Tickets | hit rate | taker ROI | date CI | game CI | maker ROI stress | median rollover wealth | ruin probability | mean H | haircut cost drag | BH q |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 2x | pure_lock | 13 | 0.538 | +5.29% | [-54.00%, +50.47%] | [-31.68%, +51.51%] | +7.39% | $0 | 1.000 | 0.939 | +6.54% | 1.000 |
| F1 | 2x | barbell | 160 | 0.525 | +4.97% | [-11.27%, +19.97%] | [-10.02%, +19.97%] | +7.11% | $0 | 1.000 | 0.999 | +0.06% | 1.000 |
| F1 | 2x | single_mid | 152 | 0.441 | -15.47% | [-30.60%, +0.93%] | [-30.58%, -0.37%] | -13.81% | $0 | 1.000 | 1.000 | +0.00% | 1.000 |
| F2 | 2x | pure_lock | 7 | 0.429 | -17.14% | [-72.51%, +64.27%] | [-67.99%, +25.50%] | -15.50% | $0 | 1.000 | 0.939 | +6.54% | 1.000 |
| F2 | 2x | barbell | 159 | 0.535 | +6.92% | [-9.43%, +23.27%] | [-8.18%, +22.05%] | +9.10% | $0 | 1.000 | 0.999 | +0.06% | 1.000 |
| F2 | 2x | single_mid | 111 | 0.550 | +5.39% | [-11.98%, +22.65%] | [-13.71%, +22.72%] | +7.45% | $0 | 1.000 | 1.000 | +0.00% | 1.000 |

## Matched-payout support and gates
- F1 matched tickets by architecture/target: {"barbell": {"2.0": 160, "3.0": 0, "5.0": 0}, "pure_lock": {"2.0": 13, "3.0": 0, "5.0": 0}, "single_mid": {"2.0": 152, "3.0": 0, "5.0": 0}}
- F2 matched tickets by architecture/target: {"barbell": {"2.0": 159, "3.0": 0, "5.0": 0}, "pure_lock": {"2.0": 7, "3.0": 0, "5.0": 0}, "single_mid": {"2.0": 111, "3.0": 0, "5.0": 0}}
- Gate: **NO EDGE**; EDGE targets: []; DEPLOYABLE FIX targets: [].
- Unsupported architecture/target cells are absent from ROI tables; no values are imputed for unmatched payout tickets.

## Dec 2026 zero-refit forward check
- Filtered rows: 7507; dates: 13; price-source counts: {"kalshi_ask": 7507}.
- Frozen-model matched tickets by architecture/target: {"barbell": {"2.0": 9, "3.0": 0, "5.0": 0}, "pure_lock": {"2.0": 12, "3.0": 0, "5.0": 0}, "single_mid": {"2.0": 1, "3.0": 0, "5.0": 0}}.
| Target | Architecture | n | hit rate | taker ROI | date CI | maker ROI stress |
|---:|---|---:|---:|---:|---|---:|
| 2x | pure_lock | 12 | 0.167 | -67.42% | [-100.00%, -18.35%] | -66.77% |
| 2x | barbell | 9 | 0.444 | -12.49% | [-78.05%, +51.99%] | -10.73% |
| 2x | single_mid | 1 | 1.000 | +92.31% | NA | +96.08% |

## Data availability and limitations
- `fs_parlay_legs.parquet` covers 872,492 NBA/NHL/NFL leg rows across seasons 2023-24, 2024-25, 2025-26; this derived panel was needed because the named sport tables do not share one price/outcome schema.
- Forward panel: Filtered to NBA/NHL/NFL real asks; NCAAB rows excluded. 13 dates available.
- 3x/5x comparisons require every architecture to produce a ticket priced within the fixed ±5% band. If the prescribed leg probability/price ranges cannot reach a target, that cell is unsupported and the hypothesis cannot pass there.
- The RFQ data do not provide dense K=2–3 execution support; K=2–4 has very limited observations. Reported haircut medians are descriptive, not precise estimates. No standalone K=3 fill was assumed.
- Physicality-mismatch features are not present in the normalized ticket panel, so the kicker is operationalized as a same-game correlated mid-odds leg; no physicality effect is claimed.
- Historical proxy asks cannot establish executable ROI. The forward panel is small and only a secondary sanity check.
- Read-only `real_kalshi_combos.jsonl` audit: {"date_max": "2026-12-23", "date_min": "2026-09-26", "dec_1_22_records": 302, "dec_1_22_target_multiple_counts": {"10.0": 3, "100.0": 19, "1000.0": 30, "12.0": 3, "14.0": 1, "15.0": 1, "1500.0": 1, "1650.0": 1, "198.9": 1, "20.0": 1, "25.0": 6, "250.0": 23, "30.0": 1, "300.0": 1, "40.0": 1, "50.0": 18, "500.0": 32, "75.0": 1, "750.0": 3, "8.0": 1, "85.0": 1}, "dec_1_22_with_multiple": 149, "records": 1547, "status": "read_only_audit"}.

## Multiplicity
- 18 tests; BH q≤0.05: 1; Holm q≤0.05: 1; B=1000.

## Verdict
**NO EDGE** under the preregistered pass/fail conditions.

## Artifact reproducibility
- Script: `research/freebuff_runs/fbq247_asymmetric_barbell_vs_lock_parlays.py`
- Metrics: `research/freebuff_runs/fbq247_asymmetric_barbell_vs_lock_parlays.json`

# SLQ-066: Split-ticket round-robin RFQ decomposition

**Verdict: NO EDGE.** The strongest counterargument survives: overlapping tickets multiply fee/cut exposure, while low bankrolls cannot fund the required $1 tickets. No maker ROI claim is made.

## Guardrails
- Historical ROI rows are limited to real-vig `consensus_main`/`book_*`; zero-vig `translated_main_fair` is not loaded.
- F3 joins use the parquet ET game date and `results.jsonl` ticker settlement; Nov 28-29 are excluded.
- Exact taker fee: `ceil(0.07*p*(1-p)*100)/100`. Maker simulation is not applicable because no maker-priced ROI claim is made.

## Coverage
```json
{
  "study": "SLQ-066",
  "title": "slq066_split_ticket_round_robin_sub25x_rfq_vs_monolithic_and_fbq565_rollovers",
  "seed": 66066,
  "bootstrap_B": 2000,
  "block_days": 5,
  "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
  "excluded_mmdd": [
    "11-28",
    "11-29"
  ],
  "historical": {
    "rows": 135776,
    "date_min": "2024-09-05",
    "date_max": "2026-04-16",
    "n_days": 380,
    "train_seasons": [
      "2023-24",
      "2024-25"
    ],
    "test_seasons": [
      "2024-25",
      "2025-26"
    ]
  },
  "f3": {
    "quote_files": 502,
    "quote_rows": 133223,
    "settled_tickers": 30437,
    "date_min": "2026-12-03",
    "date_max": "2026-12-25",
    "n_days": 21
  },
  "guardrails": {
    "translated_main_fair_rows_used": 0,
    "real_vig_sources": [
      "book_contract",
      "book_game_contract",
      "consensus_main"
    ],
    "maker_claim": false,
    "maker_simulator_required": false,
    "et_join_used": true,
    "nov28_29_excluded": true
  }
}
```

## Findings
- RFQ cuts are estimated from `real_kalshi_combos.jsonl` by the five requested posted-multiple buckets with circular 5-day/date-clustered intervals. The haircut sample has only 29 usable fills and one wave cluster per bucket, so haircut CIs are low-confidence.
- Historical real-vig A0 N=4 B0=$10 is -1.73% (95% CI -4.30% to +0.99%); F3 A0 is -49.5% (95% CI -85.1% to -9.5%) over 19 usable dates.
- F3 A2 N=5 B0=$10 is -42.0% (95% CI -94.5% to +33.6%); historical A2 is -4.99% (95% CI -9.55% to -0.40%) with 7 infeasible slates.
- N=6 B0=$10 A3 is infeasible on all 297 historical and 19 F3 slates. Synthetic +2%, +4%, +6% stresses are stress-only and never edge claims.
- The full retained grid has 416 paired tests: BH has 196 nominal q<.05 cells, Holm has 0; no multiplicity-surviving edge is claimed.
- Round-robin N=5 has 30/45 C(5,2) ticket-pairs sharing a leg and 45/45 C(5,3) pairs sharing a leg; A4 is disjoint. Arms with fewer than 14 usable ET dates are flagged `too_short`.

## Reproducibility
Run `python3 research/freebuff_runs/slq066_split_ticket_round_robin_sub25x_rfq_vs_monolithic_and_fbq565_rollovers.py`. The script only reads immutable parquet/JSONL inputs and writes the three requested artifacts.

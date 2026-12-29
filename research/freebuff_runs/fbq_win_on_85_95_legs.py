#!/usr/bin/env python3
"""FBQ-WIN85 pipeline documentation (research only).

Pipeline (lightweight local; Monte Carlo ticket sim on Agent37 Tier 2):
  1. fbqwin85_work/build_panel.py      -> compact F3 real-Kalshi pregame panel (ET slate_date, results.jsonl)
  2. fbqwin85_work/stage1_cells.py     -> cell discovery (real-Kalshi F3 + historical real-vig fs_parlay_legs)
  3. fbqwin85_work/stage2_pools.py     -> ticket simulation pools
  4. fbqwin85_work/ticket_sim_agent37.py via agent37_runner run-batch --input ticket_pools.csv --memory 4
       (B=1000 tickets per pool/leg-count, empirical RFQ haircut table, exact taker fees)
  5. fbqwin85_work/finalize.py         -> BH multiplicity, append-only ledger, compact JSON, report

Outputs:
  research/freebuff_runs/outputs/win_on_85_95_legs.md
  research/freebuff_runs/fbq_win_on_85_95_legs.json
  research/freebuff_runs/experiment_log.jsonl (study FBQ-WIN85 rows)
"""
if __name__ == '__main__':
    print(__doc__)

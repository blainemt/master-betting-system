# [Failover] GB-200 A_band_situations NHL: 80-95% band leg accuracy

Original Claude job id: CLA-GB200-09

GB200-009 — GB-200 zero-miss research: A_band_situations — NHL

Within the 80-95% price band, find situations (market type, side, price sub-band, role/minutes, rest, back-to-back, spread size, time before start, live vs pregame, protected flag, model-minus-price gap) where legs reliably HIT more than their price and situations that MISS more than their price. Turn each into a concrete keep/avoid leg filter.

PRIORITY (Blaine, Dec 29 8:37 PM PT): by 4:00 AM PT Dec 30 the system must be as bulletproof as possible for the 4:30 AM ladder; he wants the right side of every 80%+ leg. Focus on per-leg accuracy in the 80-95% band.

DATA (derived research extracts, read-only): research/gb200_zero_miss/inputs/
- real_distinct_legs.parquet: distinct real Kalshi ticket legs Oct 21 - Dec 29 2026 with price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout.
- fs_parlay_legs.parquet: multi-season historical legs (NBA 3 seasons, NFL 3, NHL 3, NCAAB 2) with pregame features.
- kalshi_legs_85_95.csv.gz: Kalshi 85-95c pregame universe Nov 2025 - Dec 26 2026, all sports incl. NCAAF.
- live_states_preholdout.jsonl: live game-state snapshots Dec 9-27.
- Prior GB-200 results: research/gb200_zero_miss/outputs/ (leg_filter_scan_*.csv, leg_filter_stability_discovery.csv, leg_filter_eval.json) and sweep ledgers as they land.

RULES: Analyze only NHL; never pool sports. HOLDOUT: rows placed/dated on or after 2026-12-28 are the untouched holdout. Do NOT use them to choose or tune anything; score a frozen rule on them once at the end and report it separately. Keep a multiple-testing ledger of every variant you test and apply BH (q=0.10) or Bonferroni. Cluster by game/date. A finding that does not replicate across time folds or on the holdout is NOT confirmed; say so. Research only: no bets, no orders, never edit master.db, pm.db, snapshots.db, game_model.py, picks.py or anything on :8787, no git push, never print secrets.

OUTPUT: write research/gb200_zero_miss/lane_reports/<id>.md with: summary, table of candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict CONFIRMED / NOT CONFIRMED / INCONCLUSIVE), and the variant count.


Reference inputs (read-only):
- research/gb200_zero_miss/inputs/real_distinct_legs.parquet

Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write the report as outputs/llmr_cla-gb200-09.md in your working directory.

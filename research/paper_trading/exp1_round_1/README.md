# exp1_round_1 paper observer

This is a local observation logger for fresh, identical-line Kalshi/sportsbook discrepancies. It sends no network requests and cannot submit orders, bets or RFQs. It reads `snapshots.db` and `master.db` with SQLite read-only connections and writes only an append-only JSONL ledger in this directory. It never modifies frozen lists or real-bet files.

The research found **no certified profitable strategy**. The five-cent screen admitted zero historical signals. This logger is the next measurement tool, chosen because its exact-line price comparison is directly testable. It is not a claim that this strategy beat the alternatives. Its own-model certification allowlist is intentionally empty, so every observation has `admission=false`, `actual_fill=false` and zero real allocation. Market reference probabilities stay separate from our model probabilities.

Run one local scan against the recorder's existing captures:

```bash
python3 research/paper_trading/exp1_round_1/logger.py
```

Or reproduce the included historical smoke test:

```bash
python3 research/paper_trading/exp1_round_1/logger.py \
  --as-of 2026-11-05T06:45:59+00:00 \
  --ledger research/paper_trading/exp1_round_1/captured_scan.jsonl
```

The historical scan contains 1,166 screened contract sides, zero five-cent gaps, one coverage record and explicit execution-provenance records. Repeating a scan or grading call against the same captured inputs appends zero records. The initial smoke test's `recorded_at` field used the replay cutoff; an appended provenance record documents that. Current code records actual wall time separately from `decision_at` and marks historical replays. The dedicated ladder table covers props, spreads and totals; it does not contain moneylines. The study separately audits native moneylines extracted from existing raw captures. The logger records that coverage limitation instead of inventing moneyline depth.

The comparison requires at least two of Pinnacle, FanDuel and Bovada, complete opposite sides from the same book/timestamp, identical non-push thresholds and backward time joins within five minutes. A native quote must be at most 60 seconds old, and the game must not have started. NO depth is derived from YES bid size only when prices are exact complements. A missing depth, stale quote, conflicting book pair, integer-push mismatch, unknown event/team or uncertified NBA total over is retained as a rejection reason. The current five-cent screen is fixed; smaller gaps remain exploratory research.

Append known outcomes later:

```bash
python3 research/paper_trading/exp1_round_1/logger.py --grade
```

Grading appends an `outcome_observation` only when a captured positive final player stat or completed game score is known by the grading time. Missing, zero-stat/DNP and scalar participation cases remain unresolved. Any return is explicitly a hypothetical one-contract fill at the recorded ask, including a 7% quadratic fee sensitivity. It never changes an observation into a fill. The study also examines maker and doubled combo-fee sensitivities; actual historical ticket returns use recorded outlays.

Files are locked while appending and deduplicated by stable event IDs. Existing records are never rewritten. No background process or schedule was installed. Re-run the command when fresh recorder data is available. Promotion would require our separately certified selected-line probabilities, synchronized quotes, actual execution evidence and positive game/date-clustered net returns on new data.

Tests:

```bash
python3 -m unittest discover -s research/paper_trading/exp1_round_1 -p test_logger.py -v
```

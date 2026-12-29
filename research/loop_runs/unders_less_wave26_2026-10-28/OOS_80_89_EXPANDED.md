# Expanded Model 80–89% OOS

**PAPER/EXPERIMENTAL; no promotion.**

Actual UTC game dates: 2026-10-21, 2026-10-22, 2026-10-23

Same earliest-contract rules for overs and unders from unders_tracking. Fixed ridge=2 toward alpha=1; fit earlier dates only. Stored model_prob only; calibration_shrink=0.85 is market-side and is never stacked onto Model.

| Split (UTC) | Side | Train n | Alpha | Holdout n | Abs gap before → after | Brier before → after | Both improve |
|---|---|---:|---:|---:|---|---|---|
| expanding: 2026-10-21 → 2026-10-22 | under | 35 | 0.215297 | 56 | 0.137235 → 0.124592 | 0.230137 → 0.226825 | True |
| expanding: 2026-10-21 → 2026-10-22 | over | 11 | 0.988170 | 29 | 0.109097 → 0.105155 | 0.211446 → 0.210598 | True |
| expanding: 2026-10-21,2026-10-22 → 2026-10-23 | under | 91 | 0.410488 | 7 | 0.269741 → 0.068618 | 0.312434 → 0.247254 | True |
| expanding: 2026-10-21,2026-10-22 → 2026-10-23 | over | 40 | 0.831861 | 1 | 0.848011 → 0.789497 | 0.719122 → 0.623305 | True |
| adjacent: 2026-10-22 → 2026-10-23 | under | 56 | 0.688300 | 7 | 0.269741 → 0.163398 | 0.312434 → 0.267817 | True |
| adjacent: 2026-10-22 → 2026-10-23 | over | 29 | 0.797693 | 1 | 0.848011 → 0.777606 | 0.719122 → 0.604671 | True |

Pooled expanding windows (each held-out contract once; adjacent checks excluded):

```json
{
  "under": {
    "baseline": {
      "n": 63,
      "hit": 0.6825396825396826,
      "model": 0.8344978980299442,
      "abs_gap": 0.15195821549026167,
      "brier": 0.23928144734171933
    },
    "shrink": {
      "n": 63,
      "hit": 0.6825396825396826,
      "model": 0.5794156744213109,
      "abs_gap": 0.10312400811837164,
      "brier": 0.22909508772479084
    },
    "improves": true
  },
  "over": {
    "baseline": {
      "n": 30,
      "hit": 0.7,
      "model": 0.8337276458394469,
      "abs_gap": 0.13372764583944696,
      "brier": 0.22836900711861452
    },
    "shrink": {
      "n": 30,
      "hit": 0.7,
      "model": 0.8279662607438263,
      "abs_gap": 0.12796626074382633,
      "brier": 0.2243545886626326
    },
    "improves": true
  }
}
```

Need more graded dates after 2026-10-23; sparse holdouts and game clustering prevent promotion.

Contracts share games, players and alternate strikes. Contract n is not independent game n. The adjacent and expanding Oct 23 tests overlap and are sensitivity checks, not additional independent evidence. Full-holdout and per-date scores are in JSON; bucket improvements can worsen aggregate calibration. No future-date or market-level replication is available.

Reproduce: `PYTHONPATH=. python3 scripts/unders_oos_shrink.py` (read-only SQLite, no network).

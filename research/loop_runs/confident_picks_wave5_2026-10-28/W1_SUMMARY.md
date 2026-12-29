# W1 — cached placeable pool, 2026-10-28

Implemented `engine/placeable.py`: evaluate every latest upcoming pregame Kalshi PROP YES strike, use top_lists' existing model and tail calibration, retain quote-time role/blowout evidence, and delegate final admission to unchanged `engine.parlay_rules.admit`. Filter before ranking (model/ask ratio, then model probability); no top-N truncation hides affordable strikes. Returned rows consistently carry p_model/hit_prob, ask/venue_price, pregame_starter/in_lineup. Top-list Kalshi display rows now preserve admission evidence and these aliases too.

Independent offline command:

```sh
python3 -m scripts.rebuild_freezes --date 2026-10-28 --placeable-only
```

No network refresh, Odds API spend, orders, DraftKings access, or server changes. Cached prices are historical evidence, not live execution verification. This initial generator covers PROP YES/over ladders; it does not manufacture NO/under contracts or game-model probabilities. Missing models and confirmed lineup evidence fail closed.

## Verified before / after

At 18:35–18:36 UTC (11:35–11:36 PT): existing freezes across all versions contained 2,074 rows and **zero** Model ≥89% + positive Kalshi ask ≤90¢ intersections. Recorder had **16,430** PROP capture rows with positive ask ≤90¢ on the UTC date 2026-10-28 (captures, not unique upcoming contracts).

The independent cached rebuild considered 2,564 latest pregame strikes for upcoming games on the PT date. Of these, 18 were excluded as Out and 252 had no cached model; 2,294 received calibrated model scores.

| Gate/count | After |
|---|---:|
| Model ≥89% | 26 |
| Positive ask ≤90¢ | 2,140 |
| Both | **0** |
| Admitted | **0** |
| Model threshold failures | 2,268 |
| Ask threshold failures | 154 |
| Gap >15pt failures | 264 |
| Missing confirmed starter/lineup failures | 2,294 |
| Bench/back-to-back failures | 224 |
| Current/projected blowout failures | 376 |

Failure counters overlap. Zero intersection alone prevents admission; adding lineup flags cannot fix that intersection. No thresholds were relaxed. Persisted honest empty board `list:placeable`, snapshot **118**, version **1**. Empty-board failure evidence participates in snapshot identity.

Validation: `python3 -m pytest tests/test_placeable.py tests/test_top_lists.py tests/test_daily_top50.py -q` — **29 passed**. Synthetic fixtures prove 92%/88¢ starter admission, 92%/96¢ rejection, 95%/70¢ disagreement rejection, missing-lineup/b2b/blowout rejection, filtering before ranking, and unchanged 89%/90¢/15pt boundaries.

Concurrent unrelated workspace changes were retained. Local staging/commit was attempted but the environment mounts `.git` read-only: `fatal: Unable to create .../.git/index.lock: Read-only file system`. Approval policy is never, so a commit cannot be created in this session. No push. The concurrent daily_top50.py lineup changes belong to another worker; W1 only adds placeable to the empty-board allowlist and empty-evidence hashing tuple.

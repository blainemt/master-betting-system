# Wave12 W5 — scarcity counterfactuals and Blaine decision

Completed research-only analysis and a single [Blaine decision card](BLAINE_DECISION.md). Recommendation: keep 89% model / 90¢ ask / 15pp disagreement; current archived full admissions are zero. Genuine timely confirmed NHL lines can conditionally unlock admission without changing policy; calibration remains NOT-READY.

Added `research/cal89/counterfactuals.py` and generated `research/cal89/W12_COUNTERFACTUALS.md`: exhaustive 3 floors × 3 ask caps × 2 gap caps over all 4,486 archived rows. The report records the source SHA256, contract counts, deltas, NBA YES/all-prop splits, NHL splits, unique players/games and calibration composition. It reads the retained archive only and writes the research Markdown; no production constants, databases or model artifacts are modified.

Baseline numeric supply is 28 NHL / 0 NBA. Single changes unlock +7 at 87%, +18 at 93¢, +3 at gap 20pp; all still have zero full admissions. Missing NHL participation waiver is explicitly an upper bound, preserving explicit OUT and all other current leg gates. It is not evidence that projected rows exist. No ticket count, payout feasibility or executable-price assertion is inferred from numeric supply.

The archive supports NBA-prop INFEASIBLE at unchanged rules at 19:00 UTC. The later Wave11 board reports one NBA under candidate among 31 numeric candidates; that partial board cannot establish an exhaustive current universe. The decision card preserves both facts and does not overstate a permanent NBA impossibility.

Validation: `python3 -m pytest -q tests/test_cal89_counterfactuals.py tests/test_cal89_scarcity.py` — **14 passed**. Coverage checks all 18 archive scenarios, key numeric deltas, invalid probabilities/prices, retention of nonnumeric gates, explicit OUT, NBA/live waiver exclusion and unchanged production gap policy. Regenerated the Markdown from the retained source.

No production threshold edits, network calls, orders or push. Files outside exclusive scope were left untouched.

Commit attempted with the requested message `Wave12 W5: Blaine decision card + scarcity counterfactuals`. Both staging and committing failed because `.git` is read-only: `Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`. No commit was created. The five scoped files remain available in the working tree; no push attempted. This environment prohibits permission escalation.

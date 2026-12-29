# Wave 15 harvest — Lane 45

Harvested Dec 28, 2026, about 2:29 PM PT. Local copies only. No git push.

Lane 45 was rebuilt from the saved cloud chat transcript write/edit events. The three written files match the cloud byte sizes exactly: audit_lane42_lane43.py 63,133; test_audit_lane42_lane43.py 21,902; REPORT.md 13,568. audit_results.json was regenerated locally with `audit_lane42_lane43.py --write-results` after placing the prerequisite lane folders and the daex247 directory names that were present on the cloud computer beside it. The regenerated JSON is 43,176 bytes, matching the cloud listing. Those prerequisite copies and empty daex247 directory placeholders were removed after regeneration.

| Lane | Chat | Provider | Tests | Commit | Harvest |
|---|---|---|---|---|---|
| 45 Audit Lane 42 guards and Lane 43 fill/fair leg cap | dc89a570 | opencode / deepseek-v4.1-flash | 20/20 | none (shared worktree) | lane45/ |

## Findings (synthetic only)
- Verdict ALL_REPRODUCED, 15/15 claims, 0 disputed. 20/20 tests pass locally when the Wave 11–14 source folders are available beside lane45 and the daex247 directory names are present.
- Lane 42: 6/6 reproduced. NaN stake bypassed the Lane 33 exposure cap in 21/21 feasible cells. Lowercase side="yes" and a missing side were accepted without *PROT. The research-only wrapper rejected the malformed stakes, caps, ledgers, and side/*PROT bypasses, and preserved valid parity on 21/21 baseline and 21/21 normal-cap routes.
- Lane 43: 9/9 reproduced. Fill/fair below .60: 11/21 penalised, 0/21 independent, 13/21 net-of-fee. All 21 Lane 33 routes exceed 16 legs (min 19, max 35) and are vetoed by the CLA-304 dabble_leg_cap. Joint floors are in the CLA-305 booster table, not in evaluate_gb145.
- No real out-of-sample edge claimed. Nothing proposed to go live.

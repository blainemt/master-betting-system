# Wave 18 harvest — Lanes 48, 50, 51

Harvested Dec 28, 2026, about 10:43 PM PT. Local copies only. No git push.

Wave 17 files for Lanes 47 and 49 were already in outputs/wave17/ but had not been recorded in LANES.md. They were rechecked locally: Lane 47 25/25 tests pass, Lane 49 24/24 tests pass.

Lanes 48, 50, and 51 finished on the small computers' OpenCode chats. Deliverables were copied back from the chat replies that printed each file between BEGIN_FILE/END_FILE markers.

| Lane | Chat | Provider | Tests | Commit | Harvest |
|---|---|---|---|---|---|
| 48 Synthetic combo-multiplier and exposure-cap audit | b50a3214 | opencode / deepseek-v4.1-flash | 22/22 | none (shared worktree) | lane48/ |
| 50 Synthetic placement-path tests | 253debb5 | opencode / deepseek-v4.1-flash | 24/24 | none (shared worktree) | lane50/ |
| 51 Synthetic feature-timing audit | c34e52d6 | opencode / deepseek-v4.1-flash | 23/23 | none (shared worktree) | lane51/ |

## Byte checks
- Lane 48 combo_multiplier_audit.py 29028, test 17226, multiplier_cases.csv 12535 match the cloud SHA-256 values.
- Lane 48 REPORT.md local copy is 8436 bytes, SHA-256 017d88443ed9a7f15c98f4b7acbbed7fadd66a2a2280736d358686c693f9e26a. The chat claimed 8440 bytes and SHA-256 d8a94253344a7e7b3fb476ecdf9ff9a38189572577a37736416a3a9cb021047e. The 4-byte difference was not reconciled.
- Lane 50 and Lane 51 files match the cloud byte sizes and SHA-256 values printed in the chat.

## Findings (synthetic only)
- Lane 47: verdict REPRODUCED against the Lane 46 guard checklist. 25/25 tests.
- Lane 49: train-only synthetic right-tail check nominates NBA, NFL, NCAAB, NCAAF, and MLB for a forward paper test, and kills NHL. Historical checks can only kill or nominate. No real edge claimed.
- Lane 48: correlation adjustment reorders synthetic multiplier rankings in all six sports. The single combo-contract taker fee does not change rankings. The per-leg summed-fee diagnostic changes the NBA ranking only. Exposure-cap replacement uses a different player at the same ladder tier and changes the selected synthetic ticket in all six sports; tighter rungs are never used. 22/22 tests.
- Lane 50: paper-only placement path. 18 PAPER_PASS and 36 PAPER_REJECT across 54 synthetic cases, 3 passes and 6 rejects in each core sport. All live_placement values are false. 24/24 tests.
- Lane 51: feature usable only when its timestamp is strictly before the quote. Per-sport usable/leaked/missing: NBA 9/9/6, NFL 6/6/4, NHL 6/6/4, NCAAB 9/9/6, NCAAF 6/6/4, MLB 9/9/6. 23/23 tests.

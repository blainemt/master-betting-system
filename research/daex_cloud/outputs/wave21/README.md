# Wave 21 harvest — Lanes 58, 59, 60

Launched Dec 29, 2026 about 10:17 AM PT on the three idle Small OpenCode chats, and harvested about 10:25 AM PT. Local copies only. No git push. Shared worktree, so no cloud commit was requested.

| Lane | Chat | Computer | Provider | Tests | Verdict |
|---|---|---|---|---|---|
| 58 Audit of Lane 55 calibration | b50a3214 | lane1-placement-audit (tisa1c3qka) | opencode | 21/21 | REPRODUCED, no disputed sport |
| 59 Audit of Lane 56 fee drag | 253debb5 | lane2-combo-multiplier (00rgvozd9z) | opencode | 25/25 | REPRODUCED, no disputed sport |
| 60 Audit of Lane 57 placement guards | c34e52d6 | lane3-nba-ceiling-risk (6z9sbpegsu) | opencode | 25/25 | REPRODUCED; no live placement path |

## Findings (synthetic only)
- Lane 58 reproduced Lane 55: NBA, NFL, NCAAB, NCAAF, and MLB NOMINATE_FOR_FORWARD_PAPER_TEST; NHL KILL. Fee adjustment again flips only NHL from a gross nomination to a fee-adjusted KILL.
- Lane 59 reproduced Lane 56: correlation adjustment and summed per-leg fees reorder rankings in all six sports; a single combo-contract fee reorders none.
- Lane 60 reproduced Lane 57 guard rules on an independent 60-case grid (30 PAPER_PASS / 30 PAPER_REJECT). No live placement path.

## Harvest note
Lane 58 audit_lane55.py, test_audit_lane55.py, and REPORT.md match the printed byte sizes and SHA-256 values. The harvested variant_ledger.csv is 14,490 bytes, matching the printed size, but its SHA-256 is 21dbc9fabbefef5e89f8b6adb2c8760641b50844bad08d7e4c97a0ee08fd6c71, not the printed 9d599481476eaf7e8af481c16a71842fd5ec0478b0606377fac801235c7fbf1a. Lane 59 files match printed hashes. Lane 60 files match the SHA-256 printed immediately before each BEGIN_FILE.

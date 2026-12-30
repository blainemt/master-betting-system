# Wave 22 harvest — Lanes 61, 62, 63

Harvested Dec 29, 2026 about 8:30 PM PT from the three Small OpenCode chats. These lanes had been launched earlier on Dec 29 (briefs written about 4:22 PM PT) and were blocked for about 4 hours on safe local approvals. Local copies only. No git push. Shared worktree, so no cloud commit was requested.

| Lane | Chat | Computer | Provider | Tests | Verdict |
|---|---|---|---|---|---|
| 61 Right-tail breakout stability | b50a3214 | lane1-placement-audit (tisa1c3qka) | opencode | 22/22 | PARTIAL. NCAAF changed from the earlier calibration nomination to KILL because its second train half was negative. |
| 62 Combo-multiplier leg cap | 253debb5 | lane2-combo-multiplier (00rgvozd9z) | opencode | 28/28 | REPRODUCED. Correlation and summed per-leg fees reorder rankings; a single combo fee does not. Enforcing exactly 16 legs changes the selected ticket in all six sports. |
| 63 Placement-path timing guards | c34e52d6 | lane3-nba-ceiling-risk (6z9sbpegsu) | opencode | 26/26 | Paper-only. 66 synthetic cases: PAPER_PASS=24, PAPER_REJECT=42. No live placement path. |

## Harvest note
Lane 61 and Lane 63 files match the byte sizes and SHA-256 values printed in the chat transcripts.
Lane 62 code, tests, and REPORT.md match the printed hashes. The transcript cut off before the end of ticket_cases.csv, so that CSV was regenerated locally from the harvested script. The regenerated file is 59,335 bytes, SHA-256 40a00cf2e0fefa795093666690d98c30d4d30bbd4fffdbba7f8a52f996985ad1. The chat printed 59,367 bytes and SHA-256 0b6962f9af7aa5d69ee8ece64970a41651610058c278fd484fda7afa15564481. The regenerated CSV has 153 data rows plus a header, matching the report's row count, and the 28 local tests passed.

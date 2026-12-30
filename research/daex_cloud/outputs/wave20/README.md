# Wave 20 harvest — Lanes 55, 56, 57

Harvested Dec 29, 2026. Lane 56 and Lane 57 files were already present at 8:30 AM PT. Lane 55 was missing and was harvested at about 10:20 AM PT from OpenCode chat b50a3214. Local copies only. No git push.

| Lane | Chat | Provider | Tests | Commit | Verdict |
|---|---|---|---|---|---|
| 55 Calibration and right-tail recheck of Lane 49 | b50a3214 | opencode / deepseek-v4.1-flash | 21/21 | none (shared worktree; files printed in chat) | REPRODUCED, no disputed sport |
| 56 Combo fee drag and correlation | 253debb5 | opencode / deepseek-v4.1-flash | 25/25 | none | synthetic ranking findings recorded |
| 57 Placement-path guard regression | c34e52d6 | opencode / deepseek-v4.1-flash | 26/26 | none | paper-only; 24 PAPER_PASS / 24 PAPER_REJECT |

## Findings (synthetic only)
- Lane 55 matched all six Lane 49 sport-level train verdicts: NBA, NFL, NCAAB, NCAAF, and MLB nominated for a forward paper test; NHL KILL. Fee adjustment changes only the NHL verdict relative to gross profit. Extracted Lane 55 files match the byte sizes and SHA-256 values printed in the chat.
- Lane 56: correlation adjustment and summed per-leg fees reorder within-sport rankings in all six sports; a single combo-contract fee changes magnitudes but not order.
- Lane 57: no live placement path. Core-six guards held, including exact *PROT, fill/fair >= 0.60, Dabble slips of exactly 16 legs, and same-tier replacement when a safer ceiling rung is capped.

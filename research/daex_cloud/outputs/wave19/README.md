# Wave 19 harvest — Lanes 52, 53, 54

Harvested Dec 28, 2026, about 11:00 PM PT. Local copies only. No git push.

These are independent synthetic audits of Lanes 48, 50, and 51. Deliverables were copied from chat replies that printed each file between BEGIN_FILE/END_FILE markers. Extracted files match the cloud byte sizes and SHA-256 values printed in those replies.

| Lane | Chat | Provider | Tests | Commit | Verdict |
|---|---|---|---|---|---|
| 52 Audit of Lane 48 combo-multiplier findings | b50a3214 | opencode / deepseek-v4.1-flash | 22/22 | none | REPRODUCED, no disputed claims |
| 53 Audit of Lane 50 placement-path tests | 253debb5 | opencode / deepseek-v4.1-flash | 24/24 | none | REPRODUCED, 18 PAPER_PASS / 36 PAPER_REJECT |
| 54 Audit of Lane 51 feature-timing rules | c34e52d6 | opencode / deepseek-v4.1-flash | 25/25 | none | REPRODUCED timing rules |

## Findings (synthetic only)
- Lane 52 reproduced all four Lane 48 claims: correlation adjustment reorders rankings in all six sports; single combo-contract taker fees change no rankings; per-leg summed fees change only the NBA ranking; exposure-cap replacement changes the selected ticket in all six sports and stays on the same ladder tier.
- Lane 53 reproduced Lane 50's paper-only counts: 3 passes and 6 rejects in each core sport, 18/36 overall, and no live placement.
- Lane 54 reproduced the timing rules: usable only when the feature timestamp is strictly before the quote; equal or later is leakage; missing timestamps are rejected. Its independent grid counts differ from Lane 51 because the generated cases differ. It also recounted Lane 51's CSV and matched the earlier counts.

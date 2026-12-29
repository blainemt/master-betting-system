Free-feed verification — 2026-10-21

Exactly one live content request per changed provider, using the recorder's descriptive User-Agent, with no retries, proxies or browser impersonation. Responses were saved temporarily and reused for parser checks. No requests were made to DraftKings or NBA CDN.

| Feed | Before | Live result / parser verification |
| --- | --- | --- |
| FanDuel | HTTP 400, missing public frontend configuration parameter | CUSTOM nba page with `_ak`: HTTP 200, 3,396,359 bytes; 2,013 NBA prop rows and 132 game rows |
| Pinnacle | KeyError on participants without id | Matchups: HTTP 200, 976,279 bytes; live matchups joined against saved NBA market sample produce 2 prop rows without exceptions; full-game missing-ID behavior also covered by unit test. No second live markets request was made. |
| Underdog | Previously exceeded smaller recorder response cap | HTTP 200, 22,485,540 bytes; existing 64 MiB cap accepts payload; 1,591 NBA prop rows |
| NBA starters | NBA CDN HTTP 403 | RotoWire public page HTTP 200, 508,807 bytes; 10 projected starter snapshots for ATL at ORL, with raw receipt and explicit projected status |
| DraftKings | HTTP 403 | Remains blocked; no verification request or evasion. Existing app backoff retained; recorder now persists six-hour host backoff for 403/429 and imports recent recorded blocks. |

FanDuel uses its public frontend configuration key, with FD_PUBLIC_KEY as an override. Receipt URLs redact the key. Existing cached URLs remain compatible. The source and prior successful request parameters are documented in research/FREE_ODDS_SOURCES.md.

RotoWire: https://www.rotowire.com/basketball/nba-lineups.php
The page explicitly distinguishes expected and confirmed lineups. The adapter checks page date, team pair and tip time, skips already-started games, requires five distinct names and excludes the injury/bench section. Projected snapshots are excluded from confirmed lineup-change analysis. The old NBA CDN request path is removed from scheduled captures.

The recorder retains robots checks, two-second host spacing and per-capture request budgets. HTTP 403/429 stops subsequent requests to that origin, including when returned by robots.txt. Backoff survives recorder restarts. Unit tests cover request configuration/redaction, Pinnacle ID omissions, the 64 MiB boundary, persistent blocks and both lineup states.

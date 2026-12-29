# Wave22 W2 — Alternate confirmation source audit

Decision: **do not wire DFO or NHL.com into confirmed-IN skater admission**. No safe earlier confirmed skaters established. Audit completed; live validation blocked by sandbox DNS/network restrictions. No production code or database changes.

Read `CLARIFICATION_MODEL_PCT.md`: Model % remains our model_p >= .89; YES ask > 0 and <= .90; model_p minus ask <= .15. Confirmed starters required, NBA unchanged. No Kalshi orders, no Odds API requests (quota untouched), no push.

Evidence: `W2_AUDIT.json` records read-only SQLite schema, all source groups, and tonight's eight team groups. `data/lineups.db` contains 2,603 DFO rows. Its 13 columns include capture/update times, source attribution, player/position/group/category, injury status and game-time-decision; there is no event/opponent/start-time binding or explicit skater confirmation field. Multiple rows describe the same player across units; tonight's groups contain 21–27 distinct players, so treating every row as confirmed would admit more than an active skater lineup.

Tonight's PHI and NJD source labels are `Last Game (2026-10-27)` with NHL.com gamecenter URLs for yesterday's opponents. A fresh capture or updatedAt does not make these tonight's evidence. SEA updatedAt is October 26; EDM is October 27. CGY, COL, TOR and WSH carry reporter attribution/links, whose actual statements were not verified. Neither reporter identity nor lack of injury/GTD establishes a confirmed active lineup.

Source-path review:

- `models/nhl_r2/capture.py:parse_dfo` reads public `__NEXT_DATA__` combinations. The saved BOS fixture yields 38 rows and explicitly cites a previous game. The upstream combination keys also contain no explicit confirmed status. Capture is once daily, normally after 14:00 PT, and lacks recorder-style raw receipt hashes/event matching; it cannot establish earlier confirmation from these rows.
- `recorder/sources.py:dailyfaceoff` handles goalie confirmations only; goalie news strength cannot authorize skaters.
- `nhl_lines` retains official roster skaters as unknown. `nhl_official_scratches` requires exact game/team identities and explicit scratches, producing confirmed OUT only. Missing scratches cannot establish IN.
- `nhl_published_lines` uses explicit team/section-scoped RotoWire skater labels, independent of goalie labels. Existing source isolation and conservative confirmation rules remain intact.
- The recorder HTTP client currently treats robots 4xx, including 403, as absent-file allow; the DFO capture client propagates robots errors. This audit did not invoke the recorder's permissive fallback or alter shared transport behavior. A future alternate connector should fail closed on unavailable/denied robots and reject unchecked redirects.

Robots/access: direct robots-only checks for www.dailyfaceoff.com, www.nhl.com and api-web.nhle.com all failed DNS (`Errno -3`). Zero source payload requests followed. Existing `recorder/news_robots.json` records DFO robots 403 and NHL API robots 200; these are historical observations, not fresh permission. No X links were fetched. Live article/lineup semantics and timing remain unverified.

Validation: `python3 -m pytest -q tests/test_nhl_r2.py tests/test_recorder_nhl_lines.py tests/test_nhl_confirmed_lineup.py tests/test_recorder_confirmed_lineup.py` → **86 passed, 1 skipped** (opt-in live dry call). Coverage includes goalie-only labels, stale/late/ambiguous identities, scoped confirmation, roster unknown, and durable recorder inserts. No new connector exists to test.

To unblock safely: obtain robots-permitted raw pregame receipts with explicit named skater participation, exact game/team identity, independently recorded pregame receipt time and scoped confirmation semantics. Save provenance and negative fixtures for projected/morning-skate/last-game/goalie-only evidence, stale dates, conflicting statuses and ambiguous event identity before enabling a source. Never infer IN from roster presence or absence from scratches.

Port 8787: local HTTP probe returned connection failure; socket creation itself raises `PermissionError: Operation not permitted` in this sandbox, and no app process is visible in its process namespace. No service was killed/restarted. Host service health cannot be verified or restored from this restricted environment.

Local commit attempted with requested message `Wave22 W2: alt confirm source audit`, but staging failed: `.git/index.lock: Read-only file system`. No commit was created. The environment marks `.git` read-only and disallows approval escalation; the two audit artifacts remain ready to stage/commit in a writable Git environment.

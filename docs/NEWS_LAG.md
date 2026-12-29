# News lag — paper:news_lag

Frozen protocol: [PREREG_NEWS_LAG.md](../research/edge_lab/PREREG_NEWS_LAG.md), written before inspection on 2026-10-21. This is paper research; no demonstrated edge or real-money recommendation.

## Storage and detector

`recorder.storage.connect` owns additive migrations for immutable `news_event` and `news_lag` tables and a host-spacing table. Snapshot DB follows MB_SNAPSHOT_DB, otherwise MB_DATA_DIR/snapshots.db. Analysis connections to live snapshots.db and master.db use mode=ro. Only recorder execution writes snapshots; pick writes use existing edge_log.log_legs. No .git writes or existing-table rebuilds.

`recorder.news.transitions` replays consecutive observations per source/sport/event/team/player (per team for goalies). It normalizes Available to active. First observation is baseline; first_seen_at is the recorder capture time, not the source publication time. Each injury transition gets an event only with an unambiguous team and upcoming-event join; unresolved transitions remain observable but cannot trigger. Projected-to-confirmed and explicit confirmed-starter scratches are detected. A complete confirmed five replacing a previous confirmed five also identifies removed starters; partial rosters never imply scratches. Goalie confirmed/changed transitions require a prior observation. Raw source snapshots remain unchanged. Replay and immutable hashes make emission idempotent.

The main recorder calls detection after captures. An independent `python3 -m recorder.news --loop` worker supports already-running recorders without killing or restarting them; it has its own OS lock, and uses the same migration path. It imports app helpers without starting the web server/schedulers. Run with MB_DATA_DIR=/workspace/master-betting/data. Keep exactly one worker; when deploying the integrated recorder, stop the worker through the owning process manager to avoid redundant polling. Source attempts and backoff remain auditable in snapshot_run.

## Quotes, lag and paper picks

Read historical line_snapshot and app quotes (pregame only), requiring exact sport/event/player/market identity. A coherent no-vig pair requires same book, strike and capture timestamp; proportional no-vig is used. Multiple strikes in a capture fail closed. DFS prices have no fabricated American interpretation. For the news player and observed same-team lineup peers, retain last strictly pre-news quote, first changed line/price, elapsed seconds, signed line/probability movement, and latest quote. Unmoved books are censored as of the last observation; missing post-news quotes are unavailable, not evidence of staleness. Report censoring at commence only where a post-news quote exists. News measurements are append-only, so changing observation times create new records. Daily report recomputes one current observation per contract rather than averaging repeated censoring rows.

The fixed 0.5-line/3pp thresholds apply to listed markets, including NBA points, rebounds, assists, threes/PRA, NFL receptions and yardage, and NHL SOG. Selection requires Pinnacle or at least two other independently moving reference books, excludes target, and checks their latest movement direction (a reverted reference fails). The target must never have changed since before the news, have a captured coherent pair, an actual sportsbook price, and a quote within 180 seconds. Entries require >=3 minutes before commence. Missing model or direction skips entry. One pick per player/market/book/game; flags retain news identity, timestamps, reference movement and staleness. No retrospective pick backfill.

Player return/absence directions are explicit. Teammate lag is measured, but teammate selection is fail closed: direction supports validated before/after vacated.runtime_delta feature contexts only. **Current checked-in vacated artifacts have no kept, unblocked runtime market**, so there is no supported teammate direction and no teammate bets. Future feature/model enablement requires a separately reviewed integration and frozen protocol, not generic teammate overs. Lineup/goalie events lacking a validated player-prop direction remain observation only.

Registration in models.pick_tracking adds the existing hit/actual-price ROI and clustered-review machinery. News picks use target-book closing CLV as primary and retain separate Pinnacle/other-book closing line/probability diagnostics in pick_settlement. Missing same-strike close pairs leave probability CLV missing. Review pauses at 200 settled bets; GO requires favorable CLV CI lower >50% and game-clustered ROI CI lower >0, with >=10 game clusters. N>=100 evaluable CLV and upper CI <50% stops early. No automatic promotion. Historical selections at unavailable prices are never reconstructed.

## Polling and robots audit

One-time HTTPS robots fetches on 2026-10-21 around 16:48 UTC, plain public requests. Full bodies/statuses are versioned in recorder/news_robots.json. DraftKings was not fetched. No headers spoofed, proxies configured, or alternate hosts attempted.

| Host | robots HTTP | acceleration policy |
| --- | --- | --- |
| www.bovada.lv | 200 | path checked against stored rules at runtime |
| guest.api.arcadia.pinnacle.com | 404 | 404: no robots restrictions (RFC 9309) |
| sbapi.nj.sportsbook.fanduel.com | 404 | 404: no robots restrictions (RFC 9309) |
| api.underdogfantasy.com | 403 | no acceleration: robots unavailable/blocked |
| api.dabble.com | 403 | no acceleration: robots unavailable/blocked |
| www.rotowire.com | 200 | path checked against stored rules at runtime |
| site.api.espn.com | 403 | no acceleration: robots unavailable/blocked |
| api-web.nhle.com | 200 | path checked against stored rules at runtime |
| www.dailyfaceoff.com | 403 | no acceleration: robots unavailable/blocked |
| ak-static.cms.nba.com | 200 | path checked against stored rules at runtime |
| www.nfl.com | 200 | path checked against stored rules at runtime |

Only enabled free direct feeds Bovada/Pinnacle/FanDuel/Underdog/Dabble are considered. Acceleration requires a permissive checked robots path and an event between T-90m and T-3m. 403/unknown robots never authorize acceleration, including ESPN, Underdog, Dabble and DailyFaceoff. Runtime HTTP also checks robots. RotoWire baseline refresh is every 30 minutes before this window, every 5 minutes within it, fixing the previous fixed-T-6h-only scheduling gap. Current live page parsed 70 projected starters in an in-memory verification; the preexisting parser itself matched the page. NBA official injury PDF/NFL official injuries refresh at most every 15 minutes in-window. Direct feeds refresh at most every 5 minutes per league, with >=60 seconds between accelerated requests on a shared host (including Pinnacle's two endpoints); existing HTTP backoff 403=6h / 429=1h takes precedence. The host reservation survives worker restarts. Robots crawl-delay can lengthen spacing.

These APIs are undocumented; no higher provider-published quota was established. Five-minute jobs and one-minute host spacing are conservative ceilings, not a claimed service guarantee. Existing non-accelerated capture behavior is otherwise preserved. The separate app feed scheduler retains its existing cadence; independent app requests are not coordinated by the recorder host table. Requests can block a worker cycle, so timestamps are actual observations and latency is a capture-cadence bound. No Odds API requests: recorder transport rejects odds-api hosts, and no feed API path in this module invokes it. DraftKings is explicitly rejected in recorder transport and direct source adapter even if configuration enables it.

## Reports and verification

models.iterate.run_iteration calls daily_report inside try/except. It writes only data/iteration/news_lag.md and news_lag.json, never latest.*, pick_scorecard.*, or CHANGELOG.md. Reports contain today's events by sport/kind, book/market median observed time-to-move, censoring, movement magnitudes, and paper picks with existing settlement status. UTC capture date defines today. League/team aliases, sources missing active statuses, omitted starters, and lack of published lineups can reduce coverage; missing rows never prove active status or a scratch.

Mocked tests cover baseline/diff/first-seen, source isolation, idempotence, lineups/goalies, lag, reference/target/time rejection, robots and forbidden-host guards, and polling window. The complete unittest suite is required before handoff. Read-only initial replay on 2026-10-21 found zero qualifying transitions/lag observations; initial 0 lineup rows reflected no RotoWire capture attempt yet, ahead of the first T-6h slot. A running process does not hot-reload code; use the independent worker now and integrated code on the next normal deployment.

## Live activation finding

The additive migration worker was launched during this task, but the shared live DB held its write lock beyond the 30-second SQLite busy timeout. It retries every five seconds after each timeout; no live writer was interrupted. Persistence and source polling cannot be claimed active until migration succeeds. A separate `python3 -m recorder.news --read-only --loop` monitor replays snapshots and app quotes and updates only the two news_lag report files while that lock persists; it never opens either live DB writable. The current parser fix is scheduling, not altered HTML extraction. Full suite: 285 tests passed.

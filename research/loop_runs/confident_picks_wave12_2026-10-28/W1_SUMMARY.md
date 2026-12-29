# Wave12 W1 — additional NHL confirmation sources

Implemented a conservative NHL gamecenter scratch adapter in `recorder/nhl_scratches.py` and `Sources.nhl_official_scratches`. The existing `nhl_published_lines` entrypoint now attempts it independently of RotoWire, so both recorder capture and near-tip capture use it without script changes. No admission logic changed.

## Source evaluation and live limitation

| Candidate | Potential evidence | Result |
| --- | --- | --- |
| NHL public API: `https://api-web.nhle.com/v1/gamecenter/{id}/landing` | Explicit `summary.gameInfo.{homeTeam,awayTeam}.scratches` IDs, joined to same-game play-by-play named skaters | Conditional OUT adapter implemented; schema exercised with synthetic fixtures only. Live availability and robots permission unverified. |
| NHL play-by-play `rosterSpots` | Player identity, team, position | Roster-only remains unknown. Never confirms IN; absence never confirms OUT. |
| NHL/team sites: `https://www.nhl.com` | Dated, game-specific explicit scratch/confirmed lineup reports | Deferred: robots and actual article structure could not be inspected. No prose inference adapter added. |
| `https://www.dailyfaceoff.com` | Possible explicit team lineup/scratch reports | Deferred for the same reason; no goalie confirmation promoted to skaters. |

Live robots requests to all three origins failed with `URLError: [Errno -3] Temporary failure in name resolution`. See `W1_receipts/live_probe.json` for exact URLs, UTC timestamp and failures. No content request followed a failed robots probe. No live confirmations were obtained. This is a network block, not evidence that robots allow or prohibit these sources. Runtime API fetches use the existing robots-aware, bounded Client; no bypass, browser fallback, alternate proxy or Cloudflare evasion was attempted.

## Fail-closed contract

Only explicit scratch IDs may emit `starter=0,status=confirmed`. Schedule joins require unique event, matching both team abbreviations and start within 60 seconds. Both gamecenter responses must match the scheduled game ID and both team IDs, be FUT/PRE, and be received before event start. A scratch must uniquely join a named same-team roster skater; goalies, ambiguous IDs, missing identity, missing schema, wrong teams/games and late/live evidence produce no confirmation. The adapter emits no IN evidence. All fetched payloads use existing immutable raw receipts. Source failures do not prevent the other source from being attempted.

A live payload may omit the scratch field or differ from the synthetic contract; that yields no evidence and requires subsequent observed-schema validation. No live performance or extra admitted ticket is claimed.

## Validation

`python3 -m pytest -q tests/test_nhl_official_scratches.py tests/test_recorder_nhl_lines.py tests/test_nhl_confirmed_lineup.py tests/test_nhl_neartip_capture.py tests/test_nhl_confirm_to_tickets.py`

67 passed, 1 skipped (existing opt-in live test); receipt: `W1_receipts/pytest.txt`. Tests cover explicit OUT, no roster promotion, identity/state/time guards, unique event joins, source failure independence, raw receipts and OUT/unknown participation remaining inadmissible. The existing RotoWire-only persistence fixture now rejects non-RotoWire URLs explicitly.

No orders, production data writes, pushes or changes outside the W1 adapter/tests/report scope were performed by this task. Other pre-existing and concurrent working-tree changes were excluded from the commit.

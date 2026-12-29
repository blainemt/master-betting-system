# W1 — NHL skater lineup capture

Implemented within recorder sources/run, a parser helper, and tests. No commit,
push, orders, or production database writes performed by this worker.

- `Sources.nhl_lines(events)` obtains NHL schedule and gamecenter play-by-play
  rosterSpots through the existing robots-aware Client, preserving raw receipts.
  NHL roster presence yields **unknown**, never confirmed participation.
- `Sources.nhl_published_lines(events)` obtains the public RotoWire hockey lineup
  page through that same transport. Expected/projected labels yield projected.
  Confirmation requires an explicit visible **Confirmed Lines / Confirmed Lineup**
  label (or reverse word order). A confirmed goalie label or bare confirmed CSS
  class does not establish skater confirmation. Goalies are excluded.
- Explicit Scratched / Healthy Scratch labels produce starter=0, confirmed.
  Out/questionable/injury-only labels do not establish scratches. Conflicting
  active/scratch evidence removes the player from the parsed receipt.
- Match both team abbreviations and start date/time within 30 minutes against
  recorder events (including its existing read-only master.db identities). Reject
  multiple matches, missing dates, other teams/days, and captures at/after start.
  NHL game ids are never used as master/ESPN event ids.
- Both methods run at existing NHL capture slots. Removed the scheduled
  DailyFaceoff call because it is Cloudflare-blocked; no evasion attempted.
- No training use: fetched material is used only as reference snapshot evidence.
  Existing Client checks robots before source requests. NHL robots/Content-Signal
  could not be re-read live because DNS resolution is unavailable here; the task's
  stated reference permission is the intended use.

Validation: 48 passed, 1 skipped across test_recorder_nhl_lines,
test_recorder_confirmed_lineup, test_nhl_confirmed_lineup, and test_recorder.
Tests use fixture HTML/JSON and cover explicit confirmations, goalie-only
confirmation rejection, projected/unknown states, scratches, ambiguous/wrong-day
matches, late fetches, unknown NHL rosters, and raw receipt retention.

Opt-in live dry call:
`W1_NHL_LIVE=1 python3 -m pytest -q -s tests/test_recorder_nhl_lines.py::test_live_dry_call`
uses a read-only master.db and an in-memory snapshot database. It ran successfully
as a diagnostic, but both hosts failed with `Temporary failure in name resolution`.
Live rows: **0 total, 0 confirmed**. This is network-unavailable, not an observed
projected-only response. Current RotoWire markup and available labels therefore
remain unverified live; unsupported markup fails closed. If only projected lines
or unknown NHL rosters arrive, placeable continues to fail closed until explicit
skater confirmations arrive near puck drop. No claim is made that the source
currently publishes the required skater confirmation label.

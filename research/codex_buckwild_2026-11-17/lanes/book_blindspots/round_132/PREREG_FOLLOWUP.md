# Round 132 v2 — independent play-by-play entry audit

The v1 box endpoint returned 40 HTTP 403s; no outcome comparison was
possible. Separately commit this follow-up before inspecting any substitution
events or matched outcome counts. The v1 fixed sample and failed receipts
remain untouched. A metadata check exposed the first few lines and header of
the local 2024 NBA play-by-play CSV; those lines were a period start, jump
ball, field goal and block, not a substitution or matched outcome.

Use the same 20 fixed game IDs per 2024–25 and 2025–26 from sample.json,
never replace them. Stream the existing independently sourced
`research/quirky_edges/raw/pbp/cdnnba_2024.csv` and
`cdnnba_2025.csv` in chunks; filter selected game IDs during streaming,
retain only gameId, period, actionNumber, actionType, subType, personId,
teamTricode and clock. Record file hashes, selection and coverage. Accept a
game only when periods 1–4 each appear, action numbers are unique within
period, and at least one substitution-in record has a numeric nonzero
personId. This simple gate does not prove source completeness or that a
substitution record represents an officially recognized entry.

Fixed target: unique game/player IDs with an explicit substitution-in event
(case-insensitive actionType 'substitution', subType 'in'), irrespective of
later playing time. Join to round_50's corresponding same-season game_logs on
game and numeric player ID; source present means finite minutes >0. Report
per season and pooled counts of substitution-in players without a positive
source-minute row, source rows at exactly 0 and absent IDs separately,
including team discrepancies, and 95% game-cluster percentile bootstrap
interval for pooled mismatch fraction (10,000 draws, seed 132710). Report
coverage, players and games, not just the affected rows. A substitution-in
could occur with zero elapsed time, but the play-by-play does not prove that
it did; do not claim subminute or true settlement errors. The data were
historically exposed and this is not a forecast OOS test.

Each season needs 10 qualifying games and the pooled sample 100 distinct
game/player substitution-in pairs. Missing coverage is UNTESTABLE. This is
one descriptive proportion, no direction-comparison p-value or multiple
testing claim. Five other candidates remain unavailable; no BH/BY values are
fabricated, cumulative scored hypothesis-test count stays at least 433,539.
No market price, ROI, executable opportunity, new model forecast or
independent evidence of profitability follows. Do not touch sealed 2026–27,
real bets, services or other lanes.

# Round 1489 — NCAAB prospective capture, paper only

## Head-coach review
R1488 preserved 41 Dec 6 forecasts, but a forecast file is not a market-beating result. R1487–R1488 used one-off captures that need independent custody and quote matching; the study still lacks enough dates and settled games for its first look. Earlier repeated window changes in R1462–R1479 violated the family-wide cap. The drill is to build a genuinely forward sample under the existing plan and score it only after its gates, without inventing evidence or another historical NBA replay.

## Eligibility and existing evidence
The manager's [one authorized NBA R1464 market look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was registered and scored already; the NBA game-winner family is closed. For 310 games, candidate / Elo / de-vigged DK-field log loss was 0.62336 / 0.64255 / 0.59929; both paired comparisons had Holm-adjusted p = 0.1418, and their simultaneous game-cluster intervals included zero. The purported DK-close timing was not verified as pre-tip, and it is not a Kalshi ask. No rerun or promotion.

No due and gate-met planned look was identified. The NHL initial look is scheduled no earlier than Dec 5 07:45 PT, and NHL v2 no earlier than Dec 6 noon PT. The fwd_dec3 looks remain unavailable before Dec 4 noon PT. The [existing NCAAB plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) requires at least 14 distinct PT game dates, 200 eligible settled games, release of every applicable seal, verified overlap exclusions, and registration before accessing outcomes. Its cohort begins Dec 4; the date and seal gates are not met. No sealed outcomes or interim cohort performance were opened.

## Prospective forecasts under the existing plan
[capture_dec07.py](capture_dec07.py) ran the frozen, hash-verified predictor for the Dec 7 PT schedule without reading prices or later game outcomes. It created [forecast_dec07.jsonl](forecast_dec07.jsonl) exclusively. The original manager forecast file and the Dec 5 and Dec 6 snapshots were checked for changes during capture and left untouched. Those snapshots were excluded by model/game ID; other earlier independent captures must also be checked before determining the first forecast per game.

At 2026-12-04 06:05:12 PT, the capture contained **20 unique scheduled game/model forecasts**, all before their listed starts; the earliest scheduled start was Dec 7 08:00 PT. Output SHA-256: `e29da1fcbf50c87c8dbc6c30677746eba563e64e392baba3d52be1b3fb405f94`. A structural check verified unique IDs, pre-tip timestamps, the intended date and paper-only flag, complementary win probabilities, and absence of obvious outcome fields. These are not 20 settled or eligible priced games. The schedule can change and the ratings deliberately use old inputs. This snapshot does not authenticate event mappings, independently timed Kalshi quotes, liquidity, settlement, or actual fills. The capture is one-time, not an ongoing daily service.

The prior study remains the sole plan; this capture opens no new preregistration or feature variant. Before the future look, an operator must verify first forecasts, current schedule and identity, contract terms, eligible independent pre-tip asks, exclusions, settlement, all seals and family limits, then register before reading outcomes.

## Ideas for fresh prospective cohorts
Untested and unregistered: (1) verified lineup-news timing versus Kalshi repricing; (2) neutral-site identity errors; (3) displayed depth versus independently observed fill cost; (4) same-game spread/total dependence versus combo quotes; (5) roster-change sensitivity of aged ratings. These require new eligible data, family-cap review and valid prospective preregistration; none establishes an edge.

## Scoreboard and next action
Newly scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / paper hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted p, fee-adjusted ROI and fill-adjusted joint EV are unavailable. No bet, order, RFQ, production-process change, protected-list edit, historical replay or promotion. The new snapshot is 38,587 bytes; no bulky derived files from this round were available to compress, and no files were deleted.

At or after noon PT, assess fwd_dec3 against its own gates and seals. Continue the NCAAB plan only under its original conditions. This is explicitly permitted pre-noon forward preparation, not an economic score; no new preregistration or report-only commit is made under the close-as-many-as-you-open and no-score/no-commit rules.

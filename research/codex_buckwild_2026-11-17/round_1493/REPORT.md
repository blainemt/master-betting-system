# Round 1493 — NCAAB prospective capture, paper only

## Head-coach review
R1492 improved the college selection helper but still produced no priced outcomes or market comparison. R1487–R1490 captured forecasts, not evidence of profit. R1462–R1479 repeatedly changed NBA game-winner windows in violation of the family cap. The drill is to build the existing forward college sample with honest custody and judge it once, after its gates and seals permit it.

## Eligibility
The manager's [single authorized R1464 NBA market look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was already registered and scored. For 310 games, candidate / Elo / de-vigged DK-field log loss was 0.62336 / 0.64255 / 0.59929; Holm-adjusted p = 0.1418 for both comparisons, and simultaneous game-cluster intervals included zero. The DK-field timestamps do not establish pre-tip closing prices. The NBA game-winner family is closed; no rerun or additional window was opened.

No due, gate-met manager look was identified. The NHL initial assessments are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT. The fwd_dec3 looks remain sealed until Dec 4 noon PT. The existing [NCAAB one-look plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), sample `CBB-CM-2026-12-04-PRESAFE`, begins Dec 4 and requires at least 14 distinct Pacific game dates, 200 eligible settled games, release of all applicable seals, verified exclusions, and registration before the score. Those gates are not yet met. No sealed or interim outcomes were accessed.

## Forward capture under the existing plan
[capture_dec09.py](capture_dec09.py) ran the frozen, hash-verified NCAAB predictor on the Dec 9 PT schedule using the fixed pre-Nov-26 historical inputs, without reading prices or subsequent outcomes. At 2026-12-04 06:15:47 PT it exclusively created [forecast_dec09.jsonl](forecast_dec09.jsonl), with **54 unique scheduled-game forecasts**, all timestamped before their listed starts; the earliest listed start is Dec 9 08:00 PT. SHA-256: `de927dae91d9f81d2febf2df83e3948cb6b45e08ac9a4d98d4d1f7e34dc50a76`. The original manager snapshot and R1487–R1490 files were checked for duplicate model/game IDs and changes during capture. Other independent prior captures still require review before determining each first forecast.

A structural check verified uniqueness, date, pre-tip timestamps, paper-only flags, complementary home/away probabilities and absence of obvious outcome fields. These are not settled or priced observations. The schedule may change; inputs are stale by design. This capture does not authenticate event and contract mapping, independent pre-tip Kalshi asks, settlement terms, liquidity or fills, nor does it schedule future captures. Before any future score, independently verify first forecasts, actual game times, quotes and mappings, eligibility and overlaps, all seals and family limits, and register the look. The existing preregistration remains the sole plan; no new look or study was registered.

## Ideas for genuinely new, independently eligible studies
Untested and unregistered: (1) timestamped lineup news versus ask repricing; (2) neutral-site identity errors; (3) actual fill cost versus displayed depth; (4) same-game spread/total dependence versus quoted combos; (5) stale ratings' sensitivity to roster turnover. Each needs an open family, a prospective plan, timestamped prices, eligible outcomes and a family-cap check. None establishes an edge.

## Scoreboard and next action
Newly scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / paper hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and actual-fill joint EV are unavailable. No bet, order, RFQ, replay, promotion, protected process change or protected-file edit. Available disk was about 9.5 GiB; the snapshot is 104,121 bytes and this round made no bulky derived files suitable for compression. No files were deleted.

At or after noon PT, assess fwd_dec3 against its own gates and seals. This is expressly permitted pre-noon preparation, not an economic score. Under close-as-many-as-you-open and the no-score/no-commit rule, no additional preregistration or report-only commit was made.

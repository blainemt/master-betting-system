# NBA and NHL game-line calibration, November 28, 2026

**Decision: NEEDS_FORWARD_DATA for every cell. Keep NBA and NHL game lines ask-only.** No calibrator was fitted or promoted: the bounded forecast archive we found has no completed-season discovery rows, and its matched current-season rows occur on only one date. We therefore cannot carry out the preregistered chronological discovery and validation or make a statistically supported claim about any game-line cell. The production files and their existing rollback were left unchanged.

The protocol was committed first as `b1dccc33b` ([PREREG.md](PREREG.md)). Its 26-cell family consists of two sports times one moneyline cell and four distance buckets for each of spread, game total and team total. It reserves 2026–27 for final validation and requires a completed-season discovery sample. [Source audit code](audit_sources.py), the [32 KB bounded source slice](source_slice.json.gz), and [counts](source_audit.json) preserve what was actually examined. This is a source audit, not a full census of all game-line records or a reconstruction of every contract's probability.

## Cell decisions

The pairs below are **contracts / games actually scored under the full preregistered discovery-to-validation procedure**, not assertions that the exchange had no contracts. “Main, near, far, high-alt NO” names the four mutually exclusive distance buckets defined in the preregistration. Counts, effects and confidence intervals for a test that could not be run are unavailable.

| Sport | Market | Cells | Scored discovery; validation | Verdict |
|---|---|---|---:|---|
| NBA | Moneyline | ML | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA |
| NBA | Spread and alt spread | Main, near, far, high-alt NO | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA for each |
| NBA | Game total and alt total | Main, near, far, high-alt NO | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA for each |
| NBA | Team total | Main, near, far, high-alt NO | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA for each |
| NHL | Moneyline | ML | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA |
| NHL | Spread and alt spread | Main, near, far, high-alt NO | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA for each |
| NHL | Game total and alt total | Main, near, far, high-alt NO | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA for each |
| NHL | Team total | Main, near, far, high-alt NO | 0 / 0; 0 / 0 | NEEDS_FORWARD_DATA for each |

The 0 / 0 figures mean **no observations were scored**, not that all archive rows have been adjudicated ineligible. Brier or log-loss differences versus ask or mid, calibration slopes, paper ROI including fees and +1¢, bootstrap intervals and directional comparisons are unavailable for every cell. No selected candidate, validation p-value or BY q-value exists. The planned correction family remains **26**, with 0 tests performed; treating missing tests as evidence of zero effect would be wrong. A cell-specific calibrator also could not safely replace an entire sport-wide production `leg_prob` entry without separately establishing that broader rule.

## What the sources actually contain

`data/game_lines.db` contains DraftKings/nflverse game-line prices and finals, not archived Kalshi asks or saved model probabilities. For NBA and NHL its event dates span October 21–November 29, 2026. The large snapshots database does contain native Kalshi ladder prices: the audit used its event index and opened it with SQLite `mode=ro`. The existing [rebuild report](../gamelines_rebuild_2026_11_04/REPORT.md) distinguishes originally issued forecasts from retrospective reconstructions and warns that the historical model input history is not proof of what was available at the original issuance time.

Within the earlier rebuild's saved forecast archive, 846 pregame-labeled model row occurrences, across 27 NBA/NHL games, had tickers: 826 NBA and 20 NHL. Their underlying archive game dates are October 21 and November 4, 2026. Matching by event and ticker to a snapshot after the recorded forecast timestamp and at least 30 minutes before the recorded start yielded 292 occurrences, representing **140 distinct NBA contracts across 14 games**, all dated November 4. Of these, 29 distinct spread contracts cover 5 games and 111 game-total contracts cover 13 games; the sport-wide 14 games are a union. No NHL, moneyline or team-total contract matched in this bounded archive. Repeated candidate sources account for many occurrences. These are potential matches only: price-free forecast construction, whether saved issuance timestamps establish true forecast custody, exact settlement and side semantics, quote validity, and main-line identity still require independent checks. They are not certified scored rows, and the audit does not establish the count of all recorded Kalshi contracts or all possible forecast matches elsewhere.

The earlier [calibration replication](../calib_replication_2026-11-28/REPORT.md) reported that selected real NBA game-line legs had raw-model Brier 0.0093 worse than ask (n=263, date-cluster 95% CI +0.0012 to +0.0261); NHL was +0.0021 (n=99). These are previously exposed selected legs, not this protocol's matched, stratified validation. The latest NBA lane [round 63](../codex_buckwild_2026-11-17/lanes/nba_gamelines/round_63/REPORT.md) already tested a simultaneous back-to-back interaction on synthetic historical total tails and found no valid native-price economic test. [Round 52](../codex_buckwild_2026-11-17/lanes/nba_gamelines/round_52/REPORT.md) documented the missing prequote custody and native settlement chain. Neither test was rerun or represented as new confirmation.

## Overconfidence checks: descriptive selected ticket data

The following reproduces the earlier strategy-lab selection and its broad ticker-family definition (`GAME`, `SPREAD` or `TOTAL`), deduplicating by date, ticker and side. It includes team totals. The source mixes saved probabilities and ask/price fields, and may include calibrated or market-influenced values; its `live` flags and timing are not independently verified. It cannot establish the requested price-free, fixed-horizon calibration or an edge.

- **NBA game-line model ≥0.95:** 25 selected contracts, 16 distinct event tickers, 4 dates; 21/25 won (84.0%), mean saved probability 96.86%, mean saved ask/price 89.80%. Eight rows were flagged live. This suggests possible overconfidence in this selected set, but is not a pregame-only population estimate.
- **NFL game-line model 0.80–0.90 inclusive:** 5 selected contracts, 3 distinct event tickers, 2 dates; 4/5 won (80.0%), mean saved probability 83.16%, mean saved ask/price 80.80%. None was flagged live; timing is not independently verified. This is too small and selected to establish calibration.

These subsets are not the NBA ≥0.95 and NFL 0.80–0.90 **all-market** counts in the prior replication report; here the filter is game-line families only. Neither protected holdout was opened.

## Next step

Find or prospectively freeze independently timestamped, price-free NBA and NHL team-score distributions before collecting prices. Preserve schedule changes, model and input versions, original main-line references, every listed Kalshi rung and both side quotes, contract rules and verified settlement. Accumulate enough games and dates for the frozen split; do not manufacture historical forecasts or treat the one-date archive as discovery. Expand the inventory beyond this bounded slice before claiming full market coverage. Revisit all 26 cells with the locked candidate-selection and BY procedure; if prospective collection lacks a completed-season discovery set, publish a new protocol for a genuinely later holdout before scoring it. Displayed prices alone do not prove fills.

The requested college side task ran for November 29 with thread pools capped at two workers: it froze **50 unpromoted CBB shadow forecasts**; CFB was omitted because the cached board had no verified future CFB events. Its output SHA-256 was `1d25ef953b885d9d0053c219100362dc34e495f9733faadf90634c81cbc2cf7b`. Four new research leads were appended to the shared idea backlog. The backlog already contained staged and unstaged changes from other work, so this task leaves the appended section in the working tree without committing that shared file.

Paper only: no bets, orders or RFQs were placed. No certification, engine setting or live probability was changed.

VERDICT_SUMMARY: 0 of 26 cells passed promotion, 26 need forward data, and 140 distinct NBA contracts across 14 games had preliminary timestamp matches in the bounded archive.

# Round 551 preregistration correction (post-extraction, pre-report)

**Written:** 2026-12-27 02:50 PT, after the pre-registered ESPN extraction and the off-box scoring run completed, before REPORT.md.

## Correction 1 — settled counts after pre-registered exclusions

The pre-registered cohort construction in `PREREG.md` produced **211 canonical YES candidates**; the pre-registered DNP/absent/non-binary exclusion rule removed **10** NBA prop legs:

- 6 legs for Rui Hachimura (`DENRHACHIMURA28`, absent from the `espn_nba_401909101` DEN@GSW box score) — including the candidate `KXNBAREB-26DEC25DENGSW-DENRHACHIMURA28-2` (p 0.971925), which is also the 1 `chalk_capture` `scalar` record;
- 4 legs for Jonathan Kuminga (`MINJKUMINGA0`, DNP/empty stats in `espn_nba_401909100` OKC@MIN).

Settled binary cohort is therefore **201 legs / 8 games / 1 PT date** (NBA 148 across 5 games: assists 27, points 42, rebounds 36, threes 43; NFL 53 across 3 games: moneyline 6, spread 32, total 15). The pre-registered `0.80 <= model_p <= 0.99` FBQ-188 band is **1** leg (not 1–2). The pre-registered registered-look definitions and metrics are unchanged.

## Correction 2 — look-ledger rows when the pre-registered game-cluster CI is undefined

`look_ledger.register_look` requires `effect` and `ci` to be both present or both missing, and the pre-registered game-cluster bootstrap CI requires at least 5 game clusters:

- Look 1 (`fbq188_pooled_p080_099_dBrier_vs_model`, n=1, 1 game): CI and raw p are undefined;
- Look 3 (`fbq029_nfl_all_dBrier_vs_model`, n=53, 3 games): CI and raw p are undefined (3 clusters).

These two looks are registered with **null effect/CI and the actual n** (1 and 53). Their point effects are reported in `result.json` and `REPORT.md` (look 1 ΔBrier −0.066031; look 3 ΔBrier −0.002351) and are **not** treated as evidence. Look 2 (`fbq029_nba_all_dBrier_vs_model`, n=148, 5 games) has a valid pre-registered game-cluster CI and raw p, registered normally.

No other rule, exclusion, metric, or look was changed.

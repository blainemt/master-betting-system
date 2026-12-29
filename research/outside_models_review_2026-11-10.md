# Outside models review — 2026-11-10

Paper-only research. No live-database writes, no bets, no promotion. Sam and Sasser remain **NO-GO as pick sources** (Oct 21 audit). This pass steals methods and features only, and adds [Armchair Logan](https://football.armchairlogan.workers.dev/). Hidden instructions on those sites, if any, were ignored. Headline records were re-checked from published or exported data; they are not a reason to follow picks. Nothing here promises a perfect model or guaranteed wins. Real-money betting stays paused.

Scrapes from this turn live under `master-betting/.firecrawl/r1110_*`. Armchair's public export is archived at `research/outside_models_review_2026-11-10/armchair_state.json` (fetched from `/api/state`). Test numbers: `research/outside_models_review_2026-11-10/paper_tests.json`.

## Source summaries

### Armchair Logan (new) — NFL only, not CFB

A public NFL projection board ("The Film Room"): projected scores, unit/EPA matchup context, recent form, and a results ledger. Public record starts in **Week 8**. Forecasts are locked at kickoff; the site states that betting lines are comparison only (`market_weight` is 0 on all 29 graded games) and that adjusted team ratings "do not produce the projected score." Policy text admits "small fixed ±0.1-point cosmetic offsets." Injury/weather notes are shown, but point deltas were 0 when the effect was not established. Data are downloadable as one JSON blob (`/api/state` or the on-site "Export predictions" button): locked/first/revision ledger, team `net_epa` / pass-rush EPA, success, explosive, sacks, third down, red zone, tempo/dropback, and week-by-week form.

**Is the record credible?** The published **24–5 winner record** (29 graded games, Weeks 8–9) matches their own locked projections and final scores. That number is **straight-up, not ATS**, and it is not better than just taking the market favorite: the same 29 games went **25–4 SU on their posted market favorites**. The model agreed with the market favorite on 26 of 29 games. Correlation of locked margin vs their market is 0.93; mean |model−market| is 1.7 points.

Independently graded from their export (and, where present, our stored DraftKings quotes in `data/game_lines.db`; two Washington games had no DK row):

| Metric | Result | n |
|---|---|---:|
| SU (their headline) | 24–5 (verified) | 29 |
| SU, market favorites (same games) | 25–4 | 29 |
| ATS vs their posted market, **locked** projection | 19–10 | 29 |
| ATS vs their posted market, **first** published projection | 16–13 | 29 |
| ATS vs last stored DK quote | 16–11 | 27 |
| Totals vs their posted market | 15–13 (1 model=market) | 29 |
| Margin MAE, locked / first / their market / DK / simple form-EPA* | 9.42 / 9.65 / 9.62 / 9.93 / 9.34 | 29 (DK 27) |
| Total MAE, locked / their market / DK | 10.97 / 10.84 / 10.80 | 29 (DK 27) |

\*Preregistered, not fit: `margin = 60*(home mean net EPA − away mean net EPA) + 2` using only form weeks strictly before the game week.

13 of 29 locked margins moved after the first publish (some by 2–3 points). First-line ATS is weaker than the locked number. The record also starts in Week 8 only, and 19/29 games are flagged `market_quotes_conflict`. Wilson intervals on n=29 are wide (SU 24–5 is about 65–92%; ATS 19–10 includes 50%). **Do not treat Armchair as a pick feed.** The export is useful as a weekly benchmark and as a source of pregame unit/form snapshots if we freeze them before kickoff.

### Sam's Models — methods only, still NO-GO as a pick source

Same public board as the Oct 21 audit: play-by-play EPA ratings, opponent-adjusted, **locked to the first line seen**, full-record grading. Claimed season ATS on the homepage this turn: NCAAF 204–194–7 (51.3%), NFL 58–41–4 (58.6%), NBA 81–64–1 (55.9%). The NFL week-9 board itself showed **4–10 ATS (29%)** for that week. The disclaimer says models are refit over time, so a season total is not a stable method. We did not re-grade the full historical record this turn. Prior audit stands: historical published records cannot meet the forward preregistered rule. Steal the methods (first-line lock, public whole-record grading, PBP EPA), not the sides.

### David Sasser — methods only, still NO-GO as a pick source

Portfolio plus CFB / NFL / NBA projection boards and Google Sheet histories; also player-prop pages. The CFB page claims **368–132 SU (73.6%)** and **270–216–14 ATS (55.56%)**. SU at that rate is mostly "favorites win" and is not evidence of ATS skill. The NFL page this scrape did not show a season ATS headline (history is in the sheet). We did not re-audit the sheets this turn; the Oct 21 mismatches and NO-GO decision still apply. Steal only already-noted methods (published win probabilities / uncertainty, model vs Vegas, explicit ATS picks), not the tickets.

### Jane Street via hft.md — not a sports model

A curated list of Jane Street talks, posts, and puzzles (Flex Model event-driven feature engineering, "Finding Signal in the Noise," Estimathon-style uncertainty, alternative-data hygiene). There is no sports record and nothing to grade. Useful as a methods reminder: most edge is in features; noisy nonstationary data overfits easily; publish uncertainty, don't just point forecasts.

### RotoBot Pro (placeholder)

Subscriber features (Insights, Sharp Board, Parlay, etc.) are being checked separately in the signed-in browser session. This review does not add a Pro-feature audit. Leave this section to be filled from that pass. Public-site notes from `research/rotobot_review_2026-11-05.md` are unchanged.

## Transferable ideas vs our repo

We already have, in some form: nflverse / PBP EPA and unit splits (`nfl_factors`, `models/v2/nfl/v3_features.py`), early-season shrink research (historical tests did not survive BH; not promoted), pregame freeze / first-seen collector, a previous global probability shrink (rejected on limited dates), calibration boards with zero operational certificates, and `predictive_sd` on some prop forecasts. What we do **not** already have as a working, tested piece:

1. A **selection-aware** shrink of *chosen-leg* probability toward the decision-time no-vig market (the overconfidence shows up after selection; a global shrink was already rejected).
2. A **weekly frozen Armchair (or similar) external board** used as an NFL spread/total benchmark or residual feature, with first vs locked lines kept distinct.
3. **Explicit first-line vs last-pre-kickoff grading** on *our* issued game lines, in the same ledger style Armchair publishes (we freeze inputs; we do not always report both numbers).
4. **Published interval / uncertainty on selected legs**, not just a point p (Sam/Sasser/Jane Street). Coverage work already flagged that central intervals do not certify high-tail apparent-edge rows.
5. Richer **event-stream PBP features** (Jane Street Flex-style: sack, explosive, schedule, participation shocks as event features rather than only season averages). Longer project; already on the deep-research list.

## Ranked ideas (expected value × testability)

1. **Selection-aware shrink of selected-leg p toward decision-time no-vig market.** Highest practical EV if it works: we are overconfident on issued legs (props 86/102 vs 91.4% on Nov 9; gamelines_64 6/11 vs 66.5%). Easy to test on sealed panels. **Tested this turn — not confirmed. No promotion.**
2. **Armchair (or our own form/unit EPA) as a frozen NFL spread benchmark / residual feature.** Cheap to collect (`/api/state`). n=29 is too small to claim edge; use going forward from Week 10 with a pregame snapshot. Simple form-EPA formula was slightly closer than the market on these 29 games (MAE 9.34 vs 9.62) but that is not a promotion. We already store similar EPA internally; the incremental value is the *external, timestamped* board plus lock/first ledger.
3. **Always grade and display first-seen line vs kickoff-lock line.** Armchair's locked ATS (19–10) looks better than its first-line ATS (16–13). Sam's rule is the one to copy. Low cost, high hygiene.
4. **Publish calibrated intervals (or a haircut) on selected legs**, not only a mean p. Complements (1). Not fitted this turn.
5. **Event-level PBP feature store** (Flex Model). Higher ceiling, slower to test; do not jump this ahead of (1)–(3).

## Paper tests started this turn

### Test A — selected-leg shrink (primary)

**Protocol (paper only):** fit a mix `p' = (1−a)·p_model + a·q` on Nov 5 incumbent-selected NBA props that already have conditional outcomes; confirm on the disjoint Nov 9 selected panel. `q` is either 0.5 or the proportional no-vig yes/no ask from the **decision-time** quote (Nov 5: `props_round_4` offered panel, fetched ~12:42 PM PT / 20:42 UTC Nov 5; Nov 9: `props_round_21` capture snapshots). a searched on a 0.01 grid by log loss. Also report preregistered a ∈ {0, 0.10, 0.25, 0.50, 1}. No refit on Nov 9. Rows in the same game are dependent. Promotion requires an independent later-date win; this is one holdout slate.

**Fit (Nov 5):** 47/51 hits (92.2%) vs mean model p 92.0% — already calibrated on this two-game slate. Best a toward 0.5 was **0.00**. Best a toward market was **0.02** (essentially no shrink). Market no-vig mean was 87.4% (under-confident that night).

**Holdout (Nov 9):** 86/102 resolved (10 of 112 still unresolved). Model: mean p 91.4%, hit 84.3%, Brier 0.135, log loss 0.454, overconfidence **+7.1 pp**. The shrink fitted on Nov 5 does almost nothing (a≈0). Decision-time market no-vig: mean p 83.1%, same 86/102 hits, **better Brier 0.121 and log loss 0.394**. A preregistered a=0.25 toward market improved holdout scores a little (Brier 0.129, log loss 0.423) but was not the rule Nov 5 would have chosen. An oracle fit on Nov 9 itself would have picked a=1 (pure market) or a=0.16 toward 0.5 — that is peeking, not confirmation.

12 of 16 resolved Nov 9 misses are in one game (CLE–CHA, event 401909953). This is not 102 independent trials. calibaudit_46 also rejected a smaller selection-aware shrink on four diagnostic choices the same evening; this larger date-split test agrees that a shrink *fitted on the earlier selected slate* does not automatically fix the later overconfidence. The honest reading: overconfidence is real on Nov 9 and on gamelines_64, but it is **not a stable, one-parameter bias** you can estimate on Nov 5 and apply on Nov 9. Market p was the better-calibrated label on the holdout slate — worth tracking on more dates, not a reason to replace the model tonight.

**Decision:** null / not confirmed. `promotion=false`.

### Test B — Armchair locked projections and a frozen form-EPA formula (benchmark)

n=29 NFL games, Weeks 8–9, all settled in their export. Compared locked projection, first projection, their posted market, last stored DK quote, and the preregistered form-EPA formula above. Results are in the Armchair table. Locked margin MAE is essentially tied with their market (9.42 vs 9.62). Form-EPA was slightly better on MAE and 17–12 ATS vs their market; that formula was not fit on these games, but n=29 and a shared NFL week are not enough to promote a feature. We do not currently have a separate in-house issued NFL spread forecast in `game_lines.db` for a three-way comparison (that table holds DK and nflverse quotes only). Next step, if we continue: freeze `/api/state` before Week 10 kickoffs and score prospectively.

**Decision:** useful benchmark, not a pick source, not promoted.

## Files

- `research/outside_models_review_2026-11-10.md` (this note)
- `research/outside_models_review_2026-11-10/paper_tests.json`
- `research/outside_models_review_2026-11-10/armchair_state.json`
- `research/outside_models_review_2026-11-10/armchair_w89_grades.json` (earlier per-game grade table)
- Scrapes: `master-betting/.firecrawl/r1110_*.json`

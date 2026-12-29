# NCAAB specialist report — 2026-12-01

About 2:59 AM PT (America/Los_Angeles). Paper only. No bets. Loops and live DBs were not touched.

## What I did

Read standing orders and the existing CBB notes (`data/cbb/README.md`, `research/cbb_alt_coeffs_2026-11-30/RESULTS.md` + PREREG, `research/cbb_track_2026-11-30/REPORT.md`, Strategy Lab Exp 48/50/53/54 in `research/strategy_lab/EXPERIMENT_LOG.md`). Audited freshness read-only. Wrote preregs and a capture design. Did **not** re-run the Nov 30 vs-ask factor study (that would be a duplicate retrospective, still T0 n_ask=0). Did not start a capture daemon.

## Fresh vs stale

- **Collect loop pid 2974746: healthy, sleeping.** Last logged pass 2026-11-30 22:10:30 PT. Official `data/cbb` files last written 22:10–22:25 PT. Next pass should run about **2026-12-01 03:41:40 PT**. Data is one 4-hour interval old, which is the configured cadence, not a dead loop. Confidence: **high**.
- **2026–27 board through last collect:** 1,645 finals through Nov 30 (Nov 28–30 slates complete). Dec 1: 66 games, 0 finals — correct at this hour. One dirty row: Creighton vs Oral Roberts listed `state=post` with no scores and a 5:00 PM PT Dec 1 tip. Four Nov 14–15 leftovers are also post/non-final with no scores. Confidence: **high**.
- **DK closes:** `closing_lines.parquet` last fetch 2026-11-30 22:04 PT. 2027 chosen closes are 1,302 DraftKings rows (343 finals missing a close, including 5 of 15 Nov 30 games, mostly vs non-D1). These are retrospective ESPN-provider closes, not Kalshi asks. Confidence: **high**.
- **CBB line-capture pid 2974765: healthy and fresh** (last write 02:54 PT, 5-minute loop). DB is DraftKings ML/spread/total only. 21,292 line rows, 170 events with lines, dates Nov 28–Dec 1. Dec 1 has a real snapshot series (52 of 66 events with lines). Caveats: 113.8-minute gap after the 22:10 PT launch until 00:04 PT; 11 of 35 cycles had ESPN scoreboard timeouts; `is_close` is never set; Nov 28–30 are a thin backfill, not a pre-tip path; no Kalshi. Confidence: **high**.

## Kalshi asks

**Not being captured in a way that can make official T0 n_ask>0.** Confidence: **high**.

- Main research file `kalshi_pregame_prices.parquet` is stale (mtime Nov 28 14:41 PT). 6,190 NCAAB games have last-horizon yes_ask, series GAME/SPREAD/TOTAL only, starts through 2026-11-28T19:00Z. Alt ladders are in that file. No 1H, no team totals. After Nov 28: missing.
- `data/cbb/kalshi/` is stale (newest Nov 28 13:36 PT), 454 snapshots, GAME/TOTAL/SPREAD/1H, only a few Nov dates.
- Shadow capture exists but is not running (dry-run Nov 30 21:27 PT; later log line wrote 0 rows). Live recorder SERIES is nba/nhl/nfl only.
- Official model T0 n_ask is still 0. Exposed replay after the Nov 30 rebuild still loses to the ask: Brier gaps winner +0.02239, spread +0.02206, total +0.00647.

## Preregs and design (new work)

| File | What |
|---|---|
| `AUDIT_2026-12-01.md` | Full freshness and capture audit |
| `KALSHI_ASK_CAPTURE_DESIGN.md` | Paper-only pre-tip ask capture for official p + GAME/SPREAD/TOTAL alts + 1H + team totals. Does not modify live recorders. |
| `PREREG_COACHING_PACE_TOTAL_ALTS.md` | Frozen test: coaching_pace adj totals vs real Kalshi yes-ask on offered alt totals. n_ask>0 only. Seed 20261201. Pass if Brier and logloss vs ask have 95% CI upper bound < 0 after 14 Pacific dates and 200 games. |
| `PREREG_FACTORS_VS_KALSHI_ASK.md` | rest/fatigue (two-sided; opposite-sign confirmation on **new** games only), form_l3, matchup_three, blowout-rest, foul-tendency |
| `NEXT_SEGMENTS.md` | Ranked slices: (1) alt totals, (2) rest/travel, (3) early-season/short priors, (4) 1H, (5) non-conference, with team totals last |
| `CODEX_MANAGER_REQUEST.md` | Compute / implementation request to relay |

Intentionally not duplicated: Strategy Lab Exp 53 entry points (already lost 2.5–4.8 pts to the ask after fees). Not re-run: cbb_alt_coeffs retrospective vs-ask tables.

## Result of the coaching_pace test this round

**Not run.** Data does not support a real n_ask>0 test yet (capture is down; official T0 n_ask=0). A retrospective rerun would not be new evidence. The already-on-disk result stands: coaching_pace improves official baseline RMSE vs actuals in 2025/2026/2027, and still does **not** beat 2027 Kalshi last-asks or DK closes. Confidence in that on-disk conclusion: **high**. Confidence a future T0 test will flip it: **low**.

## What to do next

1. Codex Manager implements and dry-runs the paper-only capture, then schedules hourly `--once`. Request file is ready to relay.
2. Leave the two CBB loops alone; the collect pass due ~03:41 PT should refresh Dec 1 boards.
3. After 14 Pacific dates with pre-tip asks, run the frozen coaching_pace look, then the other factors, in the rank above.
4. Still paper only. No NCAAB bets from this model.

## Confidence summary

| Claim | Confidence |
|---|---|
| Loops up; data/cbb one interval stale; DK capture fresh but Kalshi-free | high |
| Official T0 n_ask=0; no continuous pre-tip official ask capture | high |
| Historical last-asks exist through Nov 28 for GAME/SPREAD/TOTAL, including alts | high |
| 1H and team totals have only one-off / stale snapshots | high |
| coaching_pace vs-actuals slope is real and still not an ask-beating edge on the exposed replay | high |
| Next sealed look will beat the ask | low |

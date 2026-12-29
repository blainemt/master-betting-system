# NCAAB alt-line rest/fatigue — build report (Dec 11 2026, ~12:30 AM PT)

Paper only. No bets, no messages, no forward scoring.

- Data: ESPN games (data/cbb/games.parquet) + fixed-provider closing spreads/totals (data/cbb/closing_lines.parquet), read-only, seasons 2023-24 to 2026-27,
  games tipping before Dec 11 00:00 PT. About 18,050 games, 476 dates.
- Rest features from the schedule only: days since last game (clipped 1-4), back-to-back flag, games in last 7 days.
- EXPLORATORY, in-sample (vs closing line, CI clustered by date):
  - Margin vs spread per day of rest edge: +0.04 pts (95% CI -0.18 to +0.25).
  - Total vs closing total per team on 1-day rest: +0.01 pts (95% CI -0.55 to +0.57).
  - Secondary, not frozen: back-to-back edge on margin -0.72 pts (CI -1.98 to +0.38); games-in-7-days on total +0.05 (CI -0.16 to +0.28).
- Plain read: closing lines already price NCAAB rest; no historical edge shows up.
- Frozen anyway as `ncaab_alt_rest_fatigue_v1` (frozen_candidate.json) so the forward test is honest, not cherry-picked.
- Forward test: Kalshi CBB spread/total alt legs tipping on/after Dec 12 PT, last pre-tip ask from the forward tracker; one look once there are >= 150 signal legs,
  >= 30 games and >= 3 dates. Expected verdict: INCONCLUSIVE (the shifts are tiny).
- Files: fit.py, fit_output.json, fit_rows.csv.gz, frozen_candidate.json, PREREG_FORWARD.md, REPORT.md.

## Forward Look 1 — `ncaab_alt_rest_fatigue_fwd_dec12` (Dec 23, 2026 ~12:25 AM PT)

Paper only. Executed once under `PREREG_FORWARD.md` after verifying `frozen_candidate.json` sha256 (`5d0b38f0ed4fec53ff8da57440e9f2ae752967e5b90029145920223d09084060`). Registration + manifest (`adbe4cd3587c5e21567156046be10e9c1fab96208ad8378dee873dbe578dce34`) committed before scoring in `728c01711`.

- **Verdict**: **INCONCLUSIVE** (PASS required primary CI upper < 0, p < 0.05, AND `LL(p_cand) - LL(ask)` CI upper < 0).
- **Sample**: 1,698 signal legs (spread 1,639 / 172 games; total 59 / 6 games), 174 distinct games, 9 PT tip dates (`2026-12-12..2026-12-22`). Zero-shift eligible legs excluded from signal test: 6,248. Malformed tracker lines skipped: `log.jsonl`=3, `results.jsonl`=1. Ineligible: `missing_rest_feature`=64, `unsettled_or_nonbinary`=247, `ambiguous_spread_team`=0.
- **Pooled signal (game-cluster bootstrap, B=4000, seed 20261212)**:
  - Primary `LL(p_cand) - LL(p_iso)`: **-0.000340** (95% CI `[-0.000605, -0.000081]`, p = **0.012**).
  - Secondary `LL(p_cand) - LL(ask)`: **+0.07655** (95% CI `[+0.03841, +0.11854]`, p = 0.000).
  - Secondary `Brier(p_cand) - Brier(ask)`: **+0.01915** (95% CI `[+0.00877, +0.02969]`, p = 0.000).
  - Hit rate **83.86%** vs mean ask **86.09%** (-2.23 pp); mean `p_iso` **88.76%** vs mean `p_cand` **88.76%**.
  - After-fee ROI on legs favored by shift (n=752, 168 games, $675.29 staked): **-1.97%** (-$13.29).
- **By market**:
  - Spread (n=1,639, 172 games): `LL(p_cand) - LL(p_iso)` = -0.000354 `[-0.000635, -0.000078]`, p=0.012; `LL vs ask` +0.07589; hit 83.95% vs ask 86.25%; favored ROI -1.88% (n=718).
  - Total (n=59, 6 games): `LL(p_cand) - LL(p_iso)` = +0.000049 `[-0.000188, +0.000375]`, p=0.681; `LL vs ask` +0.09499; hit 81.36% vs ask 81.73%; favored ROI -3.99% (n=34).
- **Plain read**: The rest shift nudges raw NCAAB alt-line probabilities marginally in the right direction vs `p_iso`, but the raw model remains badly overconfident vs Kalshi asks (~4.9 pp high on mean p, +0.077 worse log loss than ask) and loses after fees. Retain research-only status; no promotion; CoS-037 NCAAB ban unchanged.

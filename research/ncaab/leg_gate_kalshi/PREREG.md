# PREREG — NCAAB Leg Gate vs Real Pre-Tip Kalshi Asks & Fees

- **Date:** 2026-12-23 PT (preregistered **before** inspecting outcomes, asks, or ROI)
- **Follows:** `scout-2026-12-02-161` (`c7bab0c95`, `research/codex_manager/ncaab_leg_gate/REPORT.md`), which passed calibration gate on retrospective DraftKings closes (+4.58 pp full 2026-27, +4.61 pp clean post-Dec-2, 81.8–83.2% volume) and explicitly named timestamped pre-tip Kalshi quotes + exact fee as the next test.
- **Paper only:** Zero bets, zero Kalshi API calls, zero live DB/process/config/model changes. Read-only on `data/cbb/`, `data/raw/gap_capture/cbb_game_lines.sqlite3`, and `research/ncaab/capture/`.

## Seals & Exclusions
- **Excluded / NOT read:**
  - `KXNCAAMBTEAMTOTAL` (still at 13 settled PT dates; do not peek prior to tonight's post-9 PM PT refresh)
  - `research/codex_manager/builds/2026-12-04_ncaab_wf/forecasts_frozen.jsonl`
  - `research/codex_manager/builds/2026-12-08_ncaab_forward/daily_forward_forecasts.jsonl`
  - `KXNCAAMBTOTAL`, `KXNCAAMB1H*` (outside spread/winner leg-gate scope)
- **Sample-overlap disclosure:** Dec 1–22 outcomes overlap `scout-2026-12-02-161` (DK close). This study does **not** claim fresh outcome independence; the **new** evidence tested here is **real timestamped pre-tip Kalshi asks**, **exact Kalshi taker fees**, **real-time Kalshi ladder-implied anchor**, **frozen pre-tip forecasts** (strict `forecast_created_at <= observed_at < start_utc`), and **`KXNCAAMBSPREAD` alts**. Any apparent edge requires prospective confirmation on **K3** (Dec 23+ forward holdout, >= 14 PT dates, >= 300 games).

## Frozen Parameters (0 tuning)
From `scout-2026-12-02-161` (fit strictly on 2024–2026 regular games, n=14,417):
- `sd_close = 11.130222`
- `sd_blend = 11.141520` (fixed weight `w_model = 0.15`, `w_mkt = 0.85`)
- Threshold: `0.80` (fixed)
- Kalshi taker fee (primary): `fee(a) = 0.07 * a * (1 - a)`
- Kalshi taker fee (retail 1-contract rounding sensitivity): `fee_ceil(a) = ceil(100 * 0.07 * a * (1 - a)) / 100`
- Cost per contract: `c = a + fee(a)`; realized PnL: `y - c`; ROI = `sum(y - c) / sum(c)`.

## Inputs & Strict No-Lookahead Matching
1. **Quotes:** `research/ncaab/capture/settled_last_pretip.parquet` filtered to `series in {'KXNCAAMBGAME', 'KXNCAAMBSPREAD'}`, `observed_at < start_utc`, two-sided `0 < yb < ya < 1`.
2. **Model forecasts:** `research/ncaab/capture/forecasts/forecast_*.parquet`. Each game matched to the **latest** frozen forecast with `forecast_created_at <= observed_at`. Primary cohort: `min_games >= 5` (matching `scout-2026-12-02-161`). Sensitivity: all `min_games`.
3. **Market anchors (evaluated separately):**
   - **Primary (observable pre-tip, zero DK leakage):** `mu_kalshi` = MLE home-minus-away mean margin from pre-tip `KXNCAAMBSPREAD` two-sided strikes (`>= 3` strikes with `0.03 < mid < 0.97`, fixed slope `1 / 11.130222`). For `KXNCAAMBSPREAD` strike tests, use leave-one-strike-out `mu_kalshi_loo` (`>= 3` other strikes).
   - **Parity check (retrospective):** `mu_dk_close = -home_spread` from `data/cbb/closing_lines.parquet`.
   - **Early-entry diagnostic:** `mu_dk_open` from `data/raw/gap_capture/cbb_game_lines.sqlite3` (`market='spread'`, `book_or_source='DraftKings'`, `is_open=1`). Report exact count with `fetched_at < start_utc` vs retrospective.

## Fixed Rules (4 rules, exact match to scout-2026-12-02-161)
- **Rule A:** `p_model >= 0.80`
- **Rule B:** `p_mkt_norm >= 0.80`
- **Rule C:** `p_model >= 0.80 AND p_mkt_norm >= 0.80`
- **Rule D:** `p_blend >= 0.80` where `p_blend = Phi((0.15 * mu_model + 0.85 * mu_mkt) / 11.141520)`
- Companion diagnostics: `A_only` (dropped by C) and `B_only` (missed by A).

## Markets & Unit of Observation
1. **Primary — `KXNCAAMBGAME`:** One leg per game, selecting the favored side (taking YES at `ya` if `p_rule >= 0.80` on YES, or NO at `na` if `p_rule >= 0.80` on NO; note `KXNCAAMBGAME` has 2 tickers per game, home-YES and away-YES, so pick the **highest-probability side** once per game to avoid double-counting opposite/mirrored tickers!). Also evaluate mirrored ask price directly (`min(ya_fav, 1 - yb_dog)`? NO — strictly the ticker's own `ya` for YES on the favored team, and report if the mirrored NO on the opponent ticker is cheaper as a **separate** execution sensitivity!).
2. **Secondary — `KXNCAAMBSPREAD`:** Each offered strike, taking the side favored by the rule (`p >= 0.80`, YES at `ya` or NO at `na`). Date-cluster bootstrap accounts for within-date and within-game correlation.

## Pre-committed Verdicts
- **`PASS_CAL` (calibration gate):** Rule C hit − Rule A hit >= `+2.0 pp`, date-cluster 95% CI `lo > 0`, and C volume >= `20%` of A on `KXNCAAMBGAME` (`min_games >= 5`, `mu_kalshi` anchor).
- **`PASS_EDGE` (executable edge gate):** Post-fee taker ROI% > 0 with date-cluster 95% CI `lo > 0` (`B=4,000`, seed `20261223`, `fee = 0.07*a*(1-a)`, `n >= 100`, `>= 14` PT dates) on Rule B, C, or D. Otherwise **`NO_EDGE`**.

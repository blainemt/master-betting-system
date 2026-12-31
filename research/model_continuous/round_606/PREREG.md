# Round 606 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-29 PT NCAAB forward-tracker-log-only game-line slice

**Written:** 2026-12-30 ~06:25 PT (2026-12-30 ~14:25 UTC), after the outcome-free preflight (`preflight_606.py` / `preflight_606.json`) and cohort freeze (`chalk_settled_freeze_meta_606.json`, `frozen_cohort_tickers_606.txt`) and before any model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec29_trackeronly_ncaab_gamelines_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–605; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh slice.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py`, and the explicit lead from rounds 603/604: "wait for settled Dec 30+ real-Kalshi QTL/tracker slices and score only genuinely new tickers; do not call exposed diagnostics out of sample."

## Cohort freeze (before PREREG; outcome-free preflight only)

- `research/forward_tracker/results.jsonl` (mtime 2026-12-30 02:26:56 PT) now holds **2,749** distinct `26DEC29` settled tickers (`finalized` 2,706, `void/scalar` 43). Rounds 603 and 604 had already scored the QTL-derived 2026-12-29 candidates: 1,803 NCAAB tickers (`round_603/legs_dec29_qtl_ncaab_yes.csv`) and 2,412 NBA/NHL tickers (`round_604/legs_dec29_qtl_nba_nhl_yes.csv`).
- **2,749 − 2,549 (in r603/r604 candidate files) = 200** `26DEC29` tickers settled in `forward_tracker/results.jsonl` that were **never in any prior round candidate or scored file** (all NCAAB game lines; 0 overlap with the prior 17,107-ticker legs/events union from the 21 `legs*.csv` / `events*.csv` files).
- `research/strategy_lab/chalk_capture/data/settled.jsonl` was being appended live by another process (`capture.py settle`, started 06:10 PT). To keep 0 overlap with the chalk-capture settlement set, the cohort was frozen at **06:22:31 PT** (`sha256 dfe66b7dcd2a080c571745b727d6fe85ce28c8519f7b593447d1b716e2d07050`, 11,846,043 bytes): **78** of the 200 tickers were already in chalk settled and are excluded (`chalk_settled_overlap_excluded_606.txt`).
- **Frozen cohort:** **122** tickers (`frozen_cohort_tickers_606.txt`), all with a final `forward_tracker/results.jsonl` `yes/no` result, all `model_version = cbb_track_travel_v1_2026-11-30@b7605f8c`; latest `forward_tracker/log.jsonl` row per ticker: **side yes 80 / no 42**; **market total 78 / spread 41 / moneyline 3**; `ask` 0.38–0.99; `model_p` 0.701–0.9993; thresholds 1.5–194.5; **16 games**, all 16 in `data/cbb/scoreboard_20261229.json` (**77 events, 77 completed**; file mtime 01:41 PT Dec 30); **1 PT date**. Every chosen log row was logged before tip (min 24.667 min before tip), and `model_generated` before tip. Preflight team resolution (outcome-free, team names/aliases only): 44 non-total legs = 39 `team_name` + 5 `alias`, 0 unmatched; 78 totals.
- Excluded from this cohort and **not** scored: 78 chalk-settled-overlap tickers (settled in chalk_capture before/at freeze); the 46 newly settled tickers that round 603 had listed as `no_completed_scoreboard_event` (they are in the closed r603 candidate file, so they are left for a separate fresh sample, not this one); any ticker absent from `forward_tracker/results.jsonl`; any `scalar`/`void` result.
- Look-ledger capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec29_trackeronly_ncaab_gamelines_yes_2026') = 0`; planned 3 = 0 existing + 3 ≤ 3.

## Hypothesis and strongest counterargument

The served NCAAB model `cbb_track_travel_v1_2026-11-30` was worse than the Kalshi ask on the Dec 28–29 NCAAB real-ask slices (rounds 589/591/596/603), and the frozen GH-010 rule beat the served model on Dec 29 in round 603 (Holm p 0.000857) but still lost to the ask. This round asks whether the frozen zero-refit `engine/shadow_fixes.py` rules (GH-010 NCAAB, FBQ-029 NCAAB, FBQ-188/202 pooled 80–99%) transfer to the **fresh, never-scored settled 2026-12-29 PT NCAAB forward-tracker-log-only game-line slice** (tracker tickers absent from the quote-time-log candidate files that r603/r604 scored).

**Lead counterargument (pre-registered):** every outcome is from 2026-12-29 PT and **settled before PREREG**; the completion-status/outcome existence metadata was known before PREREG but no model-vs-outcome arithmetic ran. This is an **exposed diagnostic**, not a held-out OOS or prospective score. It has only **16 game clusters** and 122 legs, one PT date, and the slice is a **selection subset**: tickers tracked in `forward_tracker/log.jsonl` that were absent from quote-time-log snapshots, minus 78 chalk-settled tickers — selection can bias realized hit rates. Mixed sides (80 yes / 42 no) and alt-line-heavy totals/spreads; the served comparator model is known weak (worse than ask on Dec 28–29); a positive GH-010 result would mostly mean calibration toward the market, not an edge; and the frozen rules have already been scored many times on Dec 18–29 NCAAB without beating the ask.

## Cohort rule (frozen)

- **Universe:** the 122 tickers in `frozen_cohort_tickers_606.txt` (all `forward_tracker/results.jsonl` 26DEC29 finalized `yes/no` tickers, not in r603/r604 candidate files, not in `chalk_capture/data/settled.jsonl` at the 06:22:31 PT freeze hash). For each ticker take the latest `forward_tracker/log.jsonl` row by `logged_at` (`side`, `market`, `ask`, `bid`, `model_p`, `team`, `game_id`, `threshold`, `logged_at`, `tip`, `model_source`/`model_version`). Require `ask` in (0,1), `model_p` in (0,1), `logged_at < tip`, `model_generated < tip`, non-null `game_id`.
- **Settlement:** from `data/cbb/scoreboard_20261229.json` completed events, using `game_id` directly:
  - `moneyline`: team `y_yes = 1` iff team score > opponent score (tie → push).
  - `spread`: `y_yes = 1` iff team margin > `threshold` (equal → push).
  - `total`: `y_yes = 1` iff total score > `threshold` (equal → push).
  - side outcome `y = y_yes` if `side == yes`, else `y = 1 − y_yes`.
  - team resolution: match the log `team` display string against scoreboard team name fields (normalized exact/prefix, round-603 rule), then suffix team code exact scoreboard abbreviation, then the frozen round-555 NCAAB alias table.
- **Mapper validations before scoring (must be 0 mismatches; any mismatch stops scoring):**
  1. Cross-check all 122 cohort `y` against the independent `forward_tracker/results.jsonl` contract result (`yes`/`no`; side `yes` wins iff result `yes`, side `no` wins iff result `no`).
  2. Re-settle previously settled prior NCAAB legs from rounds 555 (Dec 18/19/21/22/23), 589, 591, 596 and 603 (matched rows) against the matching `scoreboard_*.json` files. Validation does not change any registered look.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/576/589/591/596/603)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only (no refit, no parameter change):
- **GH-010** NCAAB shadow: `gh010_ncaab_zero_refit_shadow(model_p, market=mk, ask=ask)`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport="ncaab", mode="joint")`.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport="ncaab", ask=ask)`.
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
- **FBQ-190 / GH-008 / FBQ-197** blocked (0 NBA rows; do not refit on this slice). Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261308**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). A cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec29_trackeronly_ncaab_gamelines_yes_2026`

1. `gh010_ncaab_all_dBrier_vs_model` — all settled legs, ΔBrier (GH-010 NCAAB shadow − live `model_p`).
2. `fbq029_ncaab_all_dBrier_vs_model` — all settled legs, ΔBrier (FBQ-029 NCAAB shadow − live `model_p`).
3. `fbq188_pooled_p080_099_dBrier_vs_model` — legs with `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live `model_p`).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample id in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged except single-source cohort): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05. (No two-source same-sign requirement because this cohort has one source; all 122 rows are `tracker_log_only`.) Otherwise **null**.
- **Promotion:** none. Paper only; no production change, no bets, no orders, no RFQs.
- **Descriptive (not registered):** model-vs-ask Brier/LL/ROI on this slice, by market/side and by band, hit vs mean ask, FBQ-191 kept vs vetoed, FBQ-048 pseudo-tickets.

## Hard-rule compliance

- Paper only; no bets, orders, RFQs, or spending. No live DBs read. `data/cbb/scoreboard_20261229.json`, `forward_tracker/log.jsonl`, `forward_tracker/results.jsonl`, `chalk_capture/data/settled.jsonl` and prior round CSVs were read read-only. 0 overlap with prior scored legs/events files; 0 held-out OOS (all outcomes settled before PREREG); exposed real-Kalshi comparisons only. Round 450 CBB capture stayed sealed. Production untouched. Compute: light local extraction (one file at a time, nice/ionice); scoring and verification off-box via CoS-108/CoS-111 (Runpod first, then Agent37).

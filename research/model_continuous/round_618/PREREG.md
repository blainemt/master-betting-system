# Round 618 preregistration — fresh never-scored multi-season NCAAF `alternate_spreads` closing-ladder walk-forward

**Written:** 2026-12-30 ~19:35 PT, **after** the outcome-free preflight (`preflight_618.py` / `preflight_618.json`, off-box on Agent37) and **before** any outcome join, score or model fit for this cohort.
**Sample id:** `oa_hist_ncaaf_alt_spreads_microstructure_wf_2024_2027` (3 looks, closed)

## Queue assignment (checked before choosing work)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–617; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `status=blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated.
- **Fresh settled real-Kalshi per-leg check (2026-12-30 ~19:05 PT):** the 8 Dec 29 NBA+NHL games that round 604 excluded for missing grading files now have completed grading files, but rounds 607 (game 401910219) and 610 (games 401910214/15/16 + 401893024–27) already scored 1,026 of those 1,055 tickers; only **20** unscored legs in 7 games remain (`preflight_618` earlier diagnostic), too thin for the 3 registered shadow looks (the 0.80–0.99 band has n=0). No 2026-12-30 game is settled yet: `data/cbb/scoreboard_20261230.json` has 51 events / **0 completed**, newest ESPN grading files are Dec 29 games (mtimes Dec 30 08:33 PT), and `forward_tracker/results.jsonl` has 0 `26DEC30` rows. So no fresh scoreable settled real-Kalshi per-leg slice exists this round.
- **All `odds_api_historical/game_snapshots` game-line panels for NBA/NFL/NHL/NCAAB/NCAAF and all batch14 2026-27 sharp-tape families are already scored and closed** (rounds 578–617). Remaining never-scored fresh multi-season `odds_api_historical/event_odds` panel on disk: **NCAAF `kind=close_alts` `alternate_spreads`** (2,816 files, 2,756 events, PT dates 2024-08-24..2026-12-12). This round uses that panel under HARD RULE 2026-12-26 PT option (1)/(2) (fresh multi-season walk-forward) and the round 612–617 series of never-scored closing-consensus panels.

## Data (read-only; no writes outside this round folder, the look ledger and the queue/backlog appends)

1. `data/odds_api_historical/event_odds/sport=ncaaf/kind=close_alts/*.parquet` (2,816 files, sha256 of file names `461f7491e4ef2b180d186676e9ff372787eb9884784150a7c97a40321a5131fa`): 989,656 `alternate_spreads` rows kept (60 files have no alt-spreads rows, 0 bad files, 0 out of window, 0 multi-event files); 9 books; 2,756 events. Extract: `alt_spreads_618_extract.parquet` (10.4 MB), outcome-free.
2. `research/model_continuous/round_614/ncaaf_schedule_outcomes.parquet` (multi-season schedule/outcome table, already validated 314/314 against `data/raw/cfb/games.jsonl` in round 614): 11,485 rows → 21 `is_holdout` rows excluded → 53 missing-score rows dropped → 11,437 games (2024 3,787 / 2025 3,823 / 2026 3,827; dates 2024-08-23..2026-12-26).

## Cohort construction (pre-registered; outcome-free preflight counts)

From the `alternate_spreads` close-ladder rows (outcome is home_team or away_team; pregame `snapshot_ts < commence_time` by construction of the close_alts tape):
1. For each `(event_id, bookmaker)`: effective home line `L = point` if side is home else `-point`; require paired home/away rows at `L`; `imp` = American-odds implied probability; `p_book = imp_home / (imp_home + imp_away)`.
2. Per `(event_id, rung = L)`: consensus `p_raw` = median `p_book` across books; `n_books` = distinct books; `disp` = std (`ddof=1`) of `p_book` across books when `n_books >= 2` else missing; `overround_mean` = mean overround.
3. Ladder features (outcome-free): `main_rung` = rung whose `p_raw` is closest to 0.5 (tie-break smaller |rung|, then smaller rung); `rung_distance = |rung - main_rung|`; `is_whole_rung = 1(rung is an integer)`; `key_rung = 1(|rung| in {3, 7, 10, 14, 21})` (football key numbers); `ladder_len` = rungs in event.

**Preflight totals:** 492,368 book-pair rows → **222,965 consensus rungs / 2,756 events**; PT dates 2024-08-24..2026-12-12; seasons 2024 62,513 rows/919 events, 2025 79,553/935, 2026 80,899/902. `p_raw` mean 0.49822 sd 0.28057 median 0.49697; `rung` mean −6.85 sd 20.62 range −82.0..58.5; `n_books` 1: 92,687, 2: 52,130, 3: 41,577, 4: 19,303, 5: 11,249, 6: 4,903, 7: 1,113, 8: 3; `disp` non-missing 130,278 rows / 2,721 events (mean 0.01147); whole-rung share 0.380441; key-rung share 0.065136 (rows: 3.0 3,470, 7.0 3,298, 10.0 3,081, 14.0 2,713, 21.0 1,961); `rung_distance` mean 11.896; `ladder_len` mean 85.78.
**Outcome-free match coverage:** 2,751 / 2,756 events matched to schedule identity (0 ambiguous, 0 unmapped team names, 5 unmatched excluded: UAB-FSU 2024-08-29, USC-LSU 2024-09-01, ASU-Kansas and WVU-Virginia 2026-09-19, Navy-Army 2026-12-12).

**Outcome join (frozen, identical logic to round 614/617):** match each event to the schedule game by mapped team names (round 614 alias/normalization mapper) and `min(|pt_date diff|, |utc_date diff|) <= 1`; drop ambiguous; one game per event. `y = 1(home covers rung)` iff `hs + rung > as_`; exact pushes (`|hs + rung - as_| < 1e-9`) dropped. Holdout schedule rows excluded.

**Score-table validation before scoring (must be 0 mismatches):** `cfb_games_validation.parquet` (333 rows from `data/raw/cfb/games.jsonl` 2026 games, event-id join) against the outcome table; also record join conservation counts.

## Registered looks (3; all exposed bookmaker-close-proxy; zero refit)

1. `look1_rung_distance` — factor `rung_distance = |rung - main_rung|`, all settled rungs.
2. `look2_cross_book_dispersion` — factor `disp` (cross-book std of devigged p), rows with `disp` non-missing (`n_books >= 2`).
3. `look3_key_number_rung` — factor `key_rung` (football key-number rung, |rung| ∈ {3, 7, 10, 14, 21}), all settled rungs.

**Model (zero refit):** per chronological fold, logistic MLE
`y ~ 1 + logit(p_raw) + z_rung` (baseline; `z_rung` train-standardized) vs challenger `+ z(factor)` (factor train-standardized).
**Folds (seasons):** fold 1: train season 2024 → test season 2025; fold 2: train seasons 2024+2025 → test season 2026. Season = calendar year if `pt_date` month ≥ 8 else year − 1.
**Metrics:** Brier, log loss, ΔBrier and ΔLL (challenger − baseline; positive = challenger worse), 2,000-draw game-cluster (`gid`) bootstrap 95% CI and two-sided raw p (seed base **20261831**, look i uses seed base + i), Holm across the 3 looks at α = 0.05 (undefined raw p treated as 1.0). Shape criterion: ΔBrier < 0 AND CI upper < 0 AND Holm p < 0.05 AND both folds negative. Leakage guard: pooled `|corr(factor, y)| < 0.25` and per look; correlation with `logit(p_raw)` reported descriptively. Descriptive terciles / factor-value hit rates.

Capacity check before scoring: `look_ledger.look_count('oa_hist_ncaaf_alt_spreads_microstructure_wf_2024_2027') = 0`; planned 3 ≤ 3.

## Hypothesis and strongest counterargument

The closing college alternate-spread ladder should already price rung distance, cross-book dispersion and football key numbers: the comparator is the closing bookmaker consensus, not a Kalshi ask or executable price, and all outcomes settled before PREREG. The closing-consensus family is 17 consecutive nulls (r552, r556–559, r588, r590, r613–617); the NFL key-number rung question was null on the 2026-27 sharp tape (r587) and on multi-season 2024–2025 (r588) — this round asks it on a fresh never-scored college panel. Expected result: null; a null is a calibration fact, not proof about Kalshi prices.

## Decision rule

- **Shape criterion** above → report as a paper-only candidate finding; **no promotion, no production change, no model edit regardless of sign**.
- `exposed_n = settled rungs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring and verification on Agent37 (CoS-108/CoS-111); local box used only for light extraction/merge/verification reads.

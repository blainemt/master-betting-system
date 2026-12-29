# Round 555 preregistration — fresh never-scored settled quote-log residual cohort (Dec 18, 19, 21, 22, 23, 2026 PT NCAAB + NFL game lines), zero-refit `engine/shadow_fixes.py` looks

**Written:** 2026-12-27 ~06:35 PT, **before** running any settlement arithmetic or outcome aggregation for this cohort.

## Queue assignment

Checked before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–554).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P5** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No newly settled Dec 27+ forward-tracker slice exists on disk at ~06:15 PT Dec 27:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends `26DEC25` (no `26DEC26`/`26DEC27`); `chalk_capture/data/settled.jsonl` now does contain Dec 26 tickers (fetched ~06:13 PT Dec 27), but the Dec 26 PT quote-log slice is already fully scored (round 549 forward-tracker 1,281 tickers; round 550 residual 887 tickers; round 551 documents the remaining 742 have null `model_p`), so there is no fresh Dec 26 quote-log cohort; Dec 27 PT games are unplayed (413 unscored NFL game-line tickers quoted, 0 settled).
- **OPEN Scout leads still not scoreable:** #225 lacks an authenticated prequote bookmaker main-spread source; #397 (NBA after OT) needs ≥120 post-Dec-23 prev-OT team-games; #398 needs ≥60 post-Dec-24 NFL or ≥100 NHL games; #399 needs ≥400 post-Dec-25 NBA games; #400 NCAAB KenPom experience holdout starts Dec 27 (0 settled); rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk. The new `alt_dist-v1` NFL serve was already scored on Dec 26 residual legs by round 550 (descriptive).
- **Fresh never-scored settled residual slice found (queue order step 5 / HARD RULE 2026-12-26 PT option (3) & round-554 "what to do next" item 6):** scanning `research/model_continuous/quote_time_log/log/snap_*.parquet` (544 files) for `game_date_pt` in {2026-12-18, 2026-12-19, 2026-12-21, 2026-12-22, 2026-12-23}, valid pre-tip YES quotes with served `model_p`, and excluding every ticker in `forward_tracker/log.jsonl` (33,955 tickers), `forward_tracker/results.jsonl` (31,540), `chalk_capture/data/settled.jsonl` (58,822) and all prior round leg/event files (11 files, union 74,732 tickers) leaves **1,354 unscored canonical-YES candidate tickers**:
  - **NCAAB game lines: 1,131 candidates / 199 games / 5 PT dates** (2026-12-18: 250; 2026-12-19: 75; 2026-12-21: 278; 2026-12-22: 488; 2026-12-23: 40; moneyline 233, spread 333, total 565; model source `ncaab_shadow:cbb_track_travel_v1_2026-11-30` 1,131).
  - **NFL game lines: 124 candidates / 3 games / 2 PT dates** (2026-12-19 CHI@BUF and SEA@PHI; 2026-12-21 NE@KC; moneyline 6, spread 68, total 50; model sources `game_model:v2-games-frozen:nfl:spreads:elo` 68, `game_model:v2-games-frozen:nfl:totals:elo` 50, `game_model:v2-games-frozen:nfl:h2h:glm` 6).
  - **NHL player points: 99 candidates / 7 games / 2 PT dates (2026-12-18, 2026-12-21)** — **excluded from scoring** because no player box score exists on disk for game ids `401892958–60, 401892979–82` (`data/raw/grading/espn_nhl_<id>.json` absent; `data/raw/nhl_box` / `nhl_pbp` archived; `data/raw/nhl_v2/espn/2026-12-18.json` and `2026-12-21.json` are scoreboards without player stats). Reported only, not scored.
- **Zero overlap** with the scored union by construction (`overlap_with_scored_union = 0`).
- Ask range 0.01–0.99; `model_p` range 0.01–0.99; model-p bands (candidates): `<=0.50` 765, `0.50<p<=0.80` 579, `0.80<p<=0.90` 5, `p>0.90` 5.
- **Settlement sources (metadata-only check):** all 199 NCAAB game ids are present and `completed == true` in `data/cbb/scoreboard_20261218.json`, `20261219`, `20261221`, `20261222`, `20261223`; all 3 NFL games are present in `data/raw/nfl_games.csv` season 2026 (`2026_15_CHI_BUF`, `2026_15_SEA_PHI` on 2026-12-19; `2026_15_NE_KC` on 2026-12-21). Settlement rule (binary comparison of final score margin/total vs `line`, team code matched to scoreboard/nfl_games abbreviation with an explicit Kalshi→ESPN alias table) will be **validated against already-settled tickers** from round 544 (153 NCAAB legs; 16 NFL legs), round 540 (32 NFL legs Dec 24), round 551 (53 NFL legs Dec 25) and round 553 (16 NFL legs Dec 24) before any cohort score is trusted; any mismatch is disclosed and blocks trusting the affected leg type.
- `research/model_continuous/round_555/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Disclosure: outcomes visible before this preregistration

Metadata-only checks listed tickers, dates, sports, markets, `game_id`, `line`, `ask`, `model_p`, `model_source`, team-code mapping coverage and settlement-file presence/completed flags. **No cohort hit rate, Brier, log loss, ROI or settlement aggregation was computed before this file was written.** During the availability check the author did view `data/raw/nfl_games.csv` rows for 2026-12-19/21 (scores visible) and a sample of unrelated grading box files. All games in this cohort were already settled before this round, so every number below is an **exposed real-Kalshi diagnostic** (`prospective_n = 0`, `held-out OOS = 0`), not out-of-sample evidence and not a tradable-edge test.

## Cohort definition (fixed)

- One canonical row per contract: `side == "yes"`, `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `ask` and `model_p` strictly in (0,1); last pre-tip snapshot per `(ticker, side)` from `quote_time_log` snapshots on disk.
- Only `sport == "ncaab"` (markets moneyline, spread, total) and `sport == "nfl"` (markets moneyline, spread, total) on `game_date_pt` in {2026-12-18, 2026-12-19, 2026-12-21, 2026-12-22, 2026-12-23}, after excluding every ticker in the prior scored sets listed above. NHL rows (99) are excluded as unscoreable.
- Excluded after settlement attempt: any leg whose scoreboard/score record is missing/not completed, whose team code cannot be matched, or whose `line` is missing for spread/total; reported with reasons.
- **NCAAB settlement:** `y = 1` iff (a) moneyline: the ticker's team code beats the opponent by final score; (b) spread: `score(team) - score(opp) > line` (strict, using the quote row `line`); (c) total: `score(team) + score(opp) > line` (strict). Team codes mapped from ticker suffix (spread suffix strips trailing digits) to ESPN scoreboard abbreviation using an explicit alias table for the 64 code mismatches observed in the metadata check (e.g. `CBAP->CHCC`, `ARPB->UAPB`, `CHAR->CLT`, `LND`-style aliases); unmatched stays excluded. Ties in basketball cannot occur.
- **NFL settlement:** `y = 1` iff (a) moneyline: ticker team scores more than opponent; (b) spread: `score(team) - score(opp) > line` (strict); (c) total: `score(team) + score(opp) > line` (strict). Final scores from `data/raw/nfl_games.csv` season 2026, matched by gameday + away/home team codes from the ticker event.
- `market` names canonicalized to `moneyline` / `spread` / `total`.

## Fixed contrasts and metrics (zero refit; identical frozen wrappers to rounds 532/539/549/550/551/553/554)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only:
- **GH-010** NCAAB zero-refit calibration transfer (`gh010_ncaab_zero_refit_shadow`, frozen prior-fit params per market, ask supplied) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`, NCAAB slope 0.72 / intercept 0.00) vs live `model_p`, NCAAB.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% pooled (NCAAB + NFL) vs live `model_p`.
- Descriptive only: **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and NCAAB); **NFL game-line** old flat `v2-games-frozen` serve vs ask table; overall/by-sport/by-market/by-date model-vs-ask Brier, log loss, hit, mean ask, mean model, ROI at Kalshi ceil fee; model-p band breakdown; GH-010 band breakdown (`p>=0.80`, `p>=0.90`).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, ROI at Kalshi ceil fee (`kalshi_taker_fee_ceil`), 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx two-sided p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec18_qtl_ncaab_nfl_residual_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec18_qtl_ncaab_nfl_residual_yes_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `gh010_ncaab_all_dBrier_vs_model` — all settled NCAAB legs, ΔBrier (GH-010 zero-refit shadow − live model); expected n ≈ 1,131.
2. `fbq029_ncaab_all_dBrier_vs_model` — all settled NCAAB legs, ΔBrier (FBQ-029 NCAAB shadow − live model); expected n ≈ 1,131.
3. `fbq188_pooled_p080_099_dBrier_vs_model` — pooled settled NCAAB + NFL legs with `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 prior-fit shadow − live model); expected n = 10.

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample ID in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule / frozen-shadow replication check on a new exposed residual slice; report stability vs prior rounds side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.

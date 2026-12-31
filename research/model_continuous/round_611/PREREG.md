# Round 611 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-27 PT late-graded leftover real-Kalshi slice (NHL 401893008-011 + NFL 401873154 JAX@DAL)

**Written:** 2026-12-30 ~11:15 PT, after the outcome-free preflight (`preflight_611.py` → `preflight_611.json`) and before any model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–610; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh slice.
- **Priority queue (a)/(3) & explicit round 577 lead:** the 147 Dec 27 QTL tickers that round 577 excluded only because their box score / final score was missing at extraction (`no_final_boxscore:no_grading_file` 101 NHL + `missing_score` 46 NFL JAX@DAL) were never scored by any round. The 4 NHL ESPN grading files now exist and report `STATUS_FINAL / completed=true` (mtime 2026-12-28T15:48Z) and `nfl_games.csv` now has a non-null final score row for `2026_16_JAX_DAL` (mtime 2026-12-30T08:40Z). This is the same late-graded leftover pattern as rounds 607 and 610.
- **No newer settled real-Kalshi slice exists on disk:** Dec 28 (NBA+NHL r592, NCAAB r589/591/596) and Dec 29 (r603/604/607/610) are scored; the remaining Dec 29 `unmatched_player` tickers (35) and the 21 Dec 29 NCAAB AKRMASS (401911067) tickers have no completed scoreboard event in `data/cbb/scoreboard_20261229.json` and stay excluded under the frozen rules. The 2026-12-30 PT slate had not started at round start (10:56 PT); quote-time-log snapshots `snap_20261230T*` hold only pregame pre-tip Dec 30/31 rows.

## Cohort freeze (before PREREG; metadata only)

- Source: `research/model_continuous/round_577/legs_dec27_qtl_residual.csv` (sha256 `f5378aca2437b5f1aff28e827a9e1da658368a0412204862bd1282acb829b155`), rows with `exclude_reason` in `{no_final_boxscore:no_grading_file, missing_score}`.
- **147 candidate tickers / 147 unique tickers**, all `side=yes`, one row per contract:
  - **NHL 101** player points across **4 games** (401893008 26, 401893009 24, 401893010 25, 401893011 26); all `nhl-p0-cv-selected|v3_glm`.
  - **NFL 46** game lines on **1 game** (401873154 JAX@DAL): spread 25 (`game_model:v2-games-frozen:nfl:spreads:elo`), total 19 (`game_model:prior-scoring-total+alt_dist-v1 (spread R0 residual-empirical, total Normal)`), moneyline 2 (`game_model:v2-games-frozen:nfl:h2h:glm`).
  - ask 0.05–0.97; `model_p` 0.0107–0.9351; `0.80 <= model_p <= 0.99`: **3**; `model_p >= 0.90`: 2.
  - `forward_tracker/log.jsonl` `26DEC27` membership: **0 of 147** (all residual QTL tickers).
- **Overlap:** 0 of the 147 tickers appear in the prior scored union (15,087 tickers from 24 prior round legs/event files excluding round 577). They were `y` NaN exclusions in round 577 and were never scored by any prior round (rounds 576/577 and earlier did not score them).
- Look-ledger capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026')` = **0**; planned 3 ≤ 3.

## Hypothesis and strongest counterargument

The frozen zero-refit `engine/shadow_fixes.py` rules (FBQ-188/202 pooled 80–99%, FBQ-029 NHL, FBQ-029 NFL) have been null or harm across the Dec 2026 real-ask family. This round asks whether those frozen rules transfer to the **fresh, never-scored 2026-12-27 PT late-graded leftover real-Kalshi slice** (the 4 NHL games whose grading arrived after r577 and the 1 NFL game whose score row arrived later).

**Lead counterargument (pre-registered):** every outcome is from 2026-12-27 PT and **settled before PREREG**; grading-file existence/status and score-row presence were known before PREREG, and the final score of the NFL game was visible during metadata checks, but no model-vs-outcome arithmetic ran. This is an **exposed diagnostic**, not a held-out OOS or prospective score. It has **5 game clusters** (4 NHL + 1 NFL), one PT date, YES-side only, and is a **residual selection subset** (tickers excluded from r577 only because their grading data was late), dominated by deep alt-line rungs (NFL totals/spreads, NHL points alt lines); the FBQ-188 80–99% band has only **3 legs** (<5). Per-sport looks have <5 clusters (NHL 4, NFL 1), so their registered CIs/raw p are undefined under the frozen k≥5 rule. The served comparator model is known weak (worse than the ask on Dec 27–29 slices). No promotion regardless of sign.

## Cohort rule (frozen)

- **Universe:** the 147 tickers above. Use the recorded r577 row fields (`ticker, side, sport, market, player, team, game_id, date, line, ask, bid, model_p, cal_p, model_source`).
- **Settlement (frozen round 577 mappers, unchanged):**
  - **NHL player points:** `round_577/extract_577.py` `load_espn_grading_box(gid, "nhl")` / `match_player` / `stat_value` on `data/raw/grading/espn_nhl_<gid>.json` (completed boxscore; normalized-name match; exclude `no_final_boxscore:*`, `player_absent_from_boxscore_nonbinary_DNP_scalar`, `ambiguous_or_dnp_flag_or_empty_stats`, `stat_not_found`, `missing_line`). Positive `y=1` iff PTS > line for canonical YES.
  - **NFL game lines:** `round_577/extract_577.py` `settle_nfl` on `data/raw/nfl_games.csv` season 2026 (`2026_16_JAX_DAL`). Total YES iff (away+home score) > line; spread YES iff suffixed team's score margin > line; moneyline YES iff suffixed team score > opponent score.
- **Contract cross-check:** `forward_tracker/results.jsonl` has 0 of the 147; `chalk_capture/data/settled.jsonl` has 54 of the 147 (10 NFL + 44 NHL). Any disagreement between mapper `y` and a binary yes/no chalk result is logged as a conflict and stops scoring for review.
- **Mapper validation:** re-run the frozen mappers before scoring on already-settled prior cohorts and confirm 0 mismatches:
  - NHL: round 577 settled NHL legs (70 across 3 games) and round 610 settled NHL legs (208 across 4 games).
  - NFL: round 577 settled NFL legs (367 across 8 games) and round 593 settled NFL legs (13 on 1 game).
- **Shadow rules (frozen, zero refit):** `engine/shadow_fixes.py`
  - **FBQ-029** static per-sport shadow calibration: `fbq029_shadow_calibrate(model_p, sport=sport, mode="joint")` with the row's sport (`nhl` / `nfl`).
  - **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport=sport, ask=ask)` with the row's sport (`nhl` / `nfl`).
  - **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
  - **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date/1 game; descriptive only).
  - **FBQ-190** NBA same-player pairs — 0 NBA rows; **GH-010** NCAAB — 0 NCAAB rows; **GH-008 / FBQ-197** blocked (historical fit input absent; do not refit on this slice).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261309**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). A cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026`

1. `fbq188_pooled_p080_099_dBrier_vs_model` — pooled settled legs with `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live `model_p`); preflight n=3.
2. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live `model_p`); expected n≈101 (4 games).
3. `fbq029_nfl_all_dBrier_vs_model` — all settled NFL game-line legs, ΔBrier (FBQ-029 NFL shadow − live `model_p`); expected n≈46 (1 game).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample id in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05. Otherwise **null**.
- **Promotion:** none. Paper only; no production change, no bets, no orders, no RFQs.
- **Descriptive (not registered):** model-vs-ask Brier/LL/ROI on this slice, by sport/market and by band, hit vs mean ask, FBQ-191 kept vs vetoed, FBQ-048 pseudo-tickets, FBQ-190 pairs (0 NBA rows expected).

## Hard-rule compliance

- Paper only; no bets, orders, RFQs, or spending. No live DBs read. `data/raw/grading/espn_nhl_{gid}.json`, `data/raw/nfl_games.csv`, `forward_tracker/results.jsonl`, `chalk_capture/data/settled.jsonl`, prior round CSVs and `engine/shadow_fixes.py` are read read-only. 0 overlap with prior scored legs/events files; 0 held-out OOS (all outcomes settled before PREREG); exposed real-Kalshi comparisons only. Round 450 CBB capture stayed sealed. Production untouched. Compute: light local extraction (147 rows, 4 grading files, nice/ionice); scoring and verification off-box via CoS-108/CoS-111 (Runpod first, then Agent37).

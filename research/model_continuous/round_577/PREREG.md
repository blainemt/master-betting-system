# Round 577 preregistration — zero-refit real-ask shadow validation on the residual settled Dec 27, 2026 PT quote-time-log slice (tickers never scored by round 576)

**Written:** 2026-12-28 ~06:25 PT (round 577 start), after metadata-only preflight and before scoring any Dec 27 outcome metric for this cohort.
**New sample id:** `shadow_fixes_post_dec27_qtl_residual_yes_2026` (3 looks, closed)
**Work item:** Queue-order step 5 / HARD RULE 2026-12-26 PT option (3) / priority queue (a) — prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py` rules, on the fresh never-scored settled **residual Dec 27, 2026 PT quote-time-log slice** (the Dec 27 QTL YES tickers not scored by round 576's forward-tracker slice).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same status as rounds 552–576; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists under `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (5,020 sides / 2,304 hits / 16 games, 0 newly scored sides); this round does not reopen it. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **No new PT date has settled since Dec 27:** `research/forward_tracker/results.jsonl` (mtime 2026-12-28 02:08 PT) ends at ticker date code `26DEC27` — **0 `26DEC28` lines**; those 1,578 `26DEC27` forward-tracker tickers were already scored by round 576. `research/strategy_lab/chalk_capture/data/settled.jsonl` holds 483 `26DEC27` lines (not scored by any model_continuous round); the Dec 28 PT slate had not started at round start (~06:03 PT).
- **Fresh never-scored settled real-Kalshi slice on disk:** `research/model_continuous/quote_time_log/log/snap_*.parquet` snapshots with `game_date_pt == 2026-12-27` hold **3,854 unique `26DEC27` tickers** (141,206 rows across 44 snapshots with Dec 27 rows, full-snapshot scan of all 572 files on disk; a first filename-filtered preflight missed the early Dec 26 UTC snapshots and found only 125,534 rows / 1,084 candidates — corrected here before any outcome join, still metadata only). After the round 576 exclusion (1,578 tickers), **1,308 YES-side tickers with a valid served `model_p`** remain and were never scored by any prior round (rounds 534/539/540/544/545/549/550/551/553/554/555 covered Dec 18–26; round 576 covered the forward-tracker tickers only; `LOOK_LEDGER.jsonl` has no `shadow_fixes_post_dec27_qtl_residual_yes_2026` rows). This is the exact complement-slice pattern of round 550 (Dec 26 QTL residual) and rounds 553–555.
- `research/model_continuous/round_577/` had no earlier PREREG / REPORT / script work (only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`); nothing was left to finish.

## Hypothesis and strongest counterargument

The frozen MR-60 / round-532 / round-539 / round-549 / round-551 / round-576 shadow evaluation found no stable real-ask edge: FBQ-188/202 and FBQ-029 do not beat the live served `model_p` out of sample, FBQ-029 NBA harm replicated on Dec 25 (r532), Dec 26 (r549) and Dec 27 forward-tracker (r576, raw p 0.034, Holm p 0.102), and ROI at ask+fee is negative. This round asks whether the same **zero-refit** shadow rules replicate on the remaining Dec 27 quote-log contracts the forward tracker did not log — including the first NFL game-line rows (the `alt_dist-v1` NFL total serve) on a settled real-ask slice.

**Strongest counterargument (pre-registered):** this slice is **one PT date, heavily selected, and YES-side only in the residual set**. It is the complement of what the forward tracker logged, so it over-represents alt-line rungs and markets the tracker skipped (plus the Dec 27 NFL game-line ladders). The 0.80–0.99 FBQ-188 band has only **69 YES legs** across ≤28 games (preflight, all-sports; slightly fewer settled); game-cluster bootstrap p-values on so few clusters are weak. Four of the 7 NHL games have **no final box score on disk** (grading `espn_nhl_401893008`–`011` absent), so those ~100 NHL props are excluded; one NFL game (`JACDAL`) has no final score in `data/raw/nfl_games.csv` and is excluded. All numbers are **exposed real-Kalshi diagnostics**: there is no held-out OOS and no prospective leg. **No promotion regardless of sign.**

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (572 files on disk; rows filtered to `game_date_pt == 2026-12-27`) — **141,206 rows / 44 snapshots / 3,854 tickers** (preflight).
2. `research/model_continuous/round_576/legs_dec27.csv` — the 1,583 legs / 1,578 tickers scored by round 576; excluded ticker-by-ticker, **0 overlap**.
3. Settlement: `data/raw/grading/espn_nba_<gid>.json` (7 of 12 NBA games), `data/raw/nba_box/<gid>.json` (the other 5 NBA games; full ESPN box score), `data/raw/grading/espn_nhl_<gid>.json` (3 of 7 NHL games), `data/raw/nfl_games.csv` season 2026 (8 of 9 Dec 27 NFL games with final scores). All used NBA/NHL grading files are `completed=True` (preflight).
4. `research/runpod_gpu/batch14_build/data/fs_nba_base.parquet` (seasons 2023-24..2025-26; sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) for the frozen historical GH-008 gate fit (run off-box on Agent37; **zero refit on Dec 2026**).
5. `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`).

## Cohort construction (pre-registered)

From the quote-log snapshots with `game_date_pt == 2026-12-27`:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker present in round 576's `legs_dec27.csv` (1,578 tickers) and any ticker in the union of prior-round `legs*.csv` files.
4. Keep **one canonical side per contract: `side == "yes"`** (same as round 550).
5. Settle each remaining YES ticker from the completed final box scores/game finals; a leg with no box score, no unique participant stat, or no final score is excluded (reason recorded).

**Preflight (metadata only, before outcome join):**
- `dec27` rows 141,206 → joinable `(ticker, side)` 5,771 (2,886 tickers) → after round 576 exclusion 2,615 ticker-sides → **1,308 YES-side candidates**:
  - NBA player props **724** across **12 games** — assists 161, points 175, rebounds 189, threes 199 (`nba-p0-cv-selected|v3_glm` 360, `v3_glm_empirical` 364);
  - NFL game lines **413** across **9 games** — `total` 171 (`game_model:prior-scoring-total+alt_dist-v1 (spread R0 residual-empirical, total Normal)`), `spread` 224 (`game_model:v2-games-frozen:nfl:spreads:elo`), `moneyline` 18 (`game_model:v2-games-frozen:nfl:h2h:glm`);
  - NHL `player_points` **171** across **7 games** (`nhl-p0-cv-selected|v3_glm`).
- `ask` 0.02–0.99; `model_p` 0.01–0.99; median `minutes_to_tip` 22.99 (max 1934.54; early quotes exist from the Dec 26 morning PT snapshots). `0.80 <= model_p <= 0.99`: **69**; `model_p >= 0.90`: 51; `>= 0.95`: 33.
- Expected settled legs after step 5: ≤ 1,308 (missing-box NHL 4 games, JAX@DAL NFL, and DNP/unmatched players will be excluded and disclosed).

## Settlement rules (pre-registered, same as rounds 549/550/554/555)

- **NBA/NHL player props:** match player by team + normalized name in the box score; exclude if absent (DNP/scalar), ambiguous, or stats empty; YES settles 1 iff `stat > line` (`line` = snapshot line; stat = PTS / REB / AST / leading number of `3PT` for NBA, G + A for NHL player points).
- **NFL total:** YES iff (team score + opponent score) `> line`.
- **NFL spread:** YES iff the suffixed team's score margin `> line` (same rule as round 555).
- **NFL moneyline:** YES iff the suffixed team's final score `> opponent score`.
- Team codes: Kalshi `WAS`→`WSH`, `LAR`→`LA`, `JAX`→`JAC`; Kalshi ticker event `26DEC27<AWAY><HOME>` matched to `nfl_games.csv` gameday `2026-12-27` + away+home.
- **Validation:** the NBA prop settlement rule is replicated against round 576's already-settled Dec 27 NBA props (`legs_dec27.csv`, `threshold` = line + 0.5) and the NFL rule against round 555's validated Dec 21–23 NFL rows; any mismatch disclosed in REPORT.md.

## Fixed contrasts and metrics (zero refit; identical to rounds 532 / 539 / 549 / 550 / 576)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (pooled and by sport) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA and NHL (and NFL descriptive).
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and by sport).
- **FBQ-048** date-latent copula pseudo-tickets (K=5/10; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive only; likely sparse here).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive only).
- **NFL game-line served-model calibration** (new descriptive table only, **not** a registered look): model-vs-ask Brier, log-loss, hit, mean ask, ROI by market (`moneyline`, `spread`, `total`) on the settled Dec 27 NFL YES legs — the first exposed real-ask look at the `alt_dist-v1` NFL total serve.
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx two-sided p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec27_qtl_residual_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec27_qtl_residual_yes_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model); preflight n=69.
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model); expected n≈724 minus exclusions.
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live model); expected n≈70 (3 games with final box).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec27_qtl_residual_yes_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539/549/550/551/576 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- **Off-box compute (CoS-108):** extraction is a light read-only merge written to `research/model_continuous/round_577/legs_dec27_qtl_residual.csv`; the shadow scoring and the independent verification run on Agent37 via `research/model_researcher/cos108_offload.sh`. No heavy job runs locally.
- **Verification:** an independent `verify_round577.py` (run on Agent37) re-derives cohort counts, settlement arithmetic, registered look effects/CIs/Holm values, descriptive means/ROI and ledger rows from the saved `legs_dec27_qtl_residual.csv` + `result.json`; all checks must PASS.

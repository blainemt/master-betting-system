# Round 550 preregistration — zero-refit real-ask shadow validation on the residual settled Dec 26, 2026 PT quote-log slice (tickers never scored by round 549)

**Written:** 2026-12-27 01:25 PT (2026-12-27 09:25 UTC), after metadata-only preflight and before scoring any Dec 26 outcome metric for this cohort.

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–549).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`. Round 549 scored the Dec 26 PT **forward-tracker** slice (1,265 legs / 1,281 tickers). The Dec 26 PT **quote-time-log** tickers not in that forward-tracker set were **never scored by any prior round**: round 545's quote-log game-line window ended Dec 25 (explicitly excluded Dec 26–27 as unsettled), round 544's quote-log residual window was Dec 18–23, and rounds 532/534/539/549 used the forward-tracker or Dec 25 quote-log tickers. No new PT date has settled since Dec 26 (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`, 0 `26DEC26` rows; `chalk_capture/data/settled.jsonl` has 0 `26DEC26` rows; Dec 27 PT games are still in progress at 01:25 PT). So the only fresh settled real-Kalshi slice on disk is the **residual Dec 26 quote-log slice**.
- **OPEN Scout leads:** #225 (CBB underdog cushion × prequote main-spread size) still lacks an authenticated prequote bookmaker main-spread source; #397 (NBA teams after OT) and #398 (NFL/NHL discrete-boundary exact masses) have no full-season game-line ladder panel on disk; #399 needs live halftime prices; #400 NCAAB KenPom experience holdout starts Dec 27; rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk. Chosen work is the fresh residual Dec 26 quote-log slice.
- `research/model_continuous/round_550/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Hypothesis and strongest counterargument

The frozen MR-60 / round-532 / round-539 / round-549 shadow evaluation found no stable real-ask edge: FBQ-188/202 prior-fit transfer, GH-010 NCAAB and GH-008 gates did not beat the live served `model_p` out of sample, ROI at ask+fee was negative, and FBQ-029 NBA harm replicated on Dec 25 (round 532) and Dec 26 forward-tracker (round 549) but not on the Dec 25 residual quote-log slice (round 539). This round asks whether the same **zero-refit** shadow rules replicate on the remaining Dec 26 quote-log contracts that the forward tracker did not log.

**Lead counterargument (pre-registered):** this slice is **one PT date, heavily selected, and YES-side only in the residual set**. It is the complement of what the forward tracker logged, so it over-represents alt-line rungs and markets the tracker skipped (plus the NFL Dec 26 game-line ladders). The 0.80–0.99 FBQ-188 band has only **~26 legs across ~10 game clusters**; game-cluster bootstrap p-values on so few clusters are artifacts, and nothing here can be a general or tradable-edge claim. There is no held-out OOS and no prospective leg. All numbers are exposed real-Kalshi diagnostics.

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (544 files) — quote snapshots scanned in preflight; rows with `game_date_pt == 2026-12-26` = 100,230 rows across 49 snapshots covering 2,923 unique `26DEC26` tickers.
2. `research/model_continuous/round_549/legs_dec26.csv` — the 1,281 tickers scored by round 549 (Dec 26 forward-tracker slice). Excluded ticker-by-ticker; **0 ticker overlap** by construction.
3. `data/raw/grading/espn_{nba,nhl,nfl}_<gid>.json` — final Dec 26, 2026 PT box scores/scores. All 8 NBA games (`401910187`–`401910194`), 11 NHL games (`401892994`–`401893004`) and 2 NFL games (`401873145` CIN 41 IND 23, `401873147` WSH 17 MIN 10) are `completed=True`.

## Cohort construction (pre-registered)

From the quote-log snapshots with `game_date_pt == 2026-12-26`:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker present in round 549's `legs_dec26.csv` (1,281 tickers).
4. Keep **one canonical side per contract: `side == "yes"`** (pre-registered from the start; round 539's both-sides run was void).
5. Settle each remaining YES ticker from the Dec 26 final ESPN data; a leg with no boxscore or no unique participant stat is excluded (reason recorded).

**Preflight (metadata only, before any outcome join):**
- Remaining after step 3: 1,643 tickers / 65,446 rows. Of those, **901 tickers have a valid `model_p`** (the rest are alt-line rungs/other rows with `model_source` missing and `model_p` null, not scoreable against the served model).
- Eligible YES cohort (step 4): **901 tickers**:
  - NBA props 540 across 8 games — assists 136, points 110, rebounds 124, threes 170; served models `nba-p0-cv-selected|v3_glm` and `nba-p0-cv-selected|v3_glm_empirical`;
  - NHL `player_points` 265 across 11 games — served model `nhl-p0-cv-selected|v3_glm`;
  - NFL game lines 96 across 2 games — moneyline 4 (`v2-games-frozen:nfl:h2h:glm`), spread 54 (`elo-glm-ml+alt_dist-v1`), total 38 (`prior-scoring-total+alt_dist-v1`).
- `model_p` range 0.0100–0.9897; `ask` range 0.02–0.99. `0.80 <= model_p <= 0.99`: **26** tickers (NBA 20, NFL 6). `model_p >= 0.90`: 18; `>= 0.95`: 16. Median `minutes_to_tip` 19.63 min (max 501.4). All rows pregame, no `ask_valid=False` rows in this cohort.
- Expected settled legs after step 5: ≤ 901 (preflight does not inspect outcomes; any unmatched/non-participant player legs will be excluded and disclosed).

## Settlement rules (pre-registered, validated against already-settled Dec 26 forward-tracker legs)

- **NBA/NHL player props:** match player by team + normalized name against the ESPN final box score (same matcher as `round_549/extract_549.py`); exclude missing/ambiguous/DNP players. Stat value: NBA points = `PTS`, rebounds = `REB`, assists = `AST`, threes = leading number of `3PT`; NHL points = `G + A`. Settlement uses the quote-log `line` (which equals the forward-tracker `threshold − 0.5`): **YES iff `stat_value > line`**. **Validation:** applied to the 1,265 already-settled Dec 26 forward-tracker legs that also appear in the quote log, this rule reproduces round 549's `settled_yes` **1,265 / 1,265** (0 mismatches).
- **NFL moneyline:** YES iff the ticker's team wins (final ESPN score).
- **NFL spread:** YES iff (team score − opponent score) `> line` (Kalshi convention "team wins by over <line> points", e.g. line 7.5 = wins by 8+).
- **NFL total:** YES iff (team score + opponent score) `> line` ("over <line> points").
- Team-code map: Kalshi `WAS` -> ESPN `WSH`; other codes match ESPN (`CIN`, `IND`, `MIN`).

## Fixed contrasts and metrics (zero refit; identical to round 532 / 539 / 549)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA and NHL.
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and by sport).
- **FBQ-048** date-latent copula pseudo-tickets (K=5/10; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive only).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive only).
- **NFL game-line served-model calibration** (new descriptive table only, **not** a registered look): model-vs-ask Brier, log-loss, hit, mean ask, ROI by market (`moneyline`, `spread`, `total`) on the 96 NFL YES legs / 2 games.
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx two-sided p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec26_qtl_residual_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec26_qtl_residual_yes_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model).
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live model).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec26_qtl_residual_yes_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539/549 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV, `fs_nba_base.parquet` and `engine/shadow_fixes.py` go to Agent37; only light extraction/merge/verification runs locally.

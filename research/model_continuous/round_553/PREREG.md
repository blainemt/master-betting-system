# Round 553 preregistration — fresh never-scored settled quote-log residual cohort (Dec 23, 2026 PT NBA props + Dec 24, 2026 PT NFL game lines), zero-refit `engine/shadow_fixes.py` looks plus the round-552 frozen NBA over-bias logit shift on real Kalshi served `model_p`

**Written:** 2026-12-27 04:45 PT (2026-12-27 12:45 UTC), after metadata-only preflight (`preflight.json`) and **before** opening any ESPN box score, final score or outcome value for this cohort.

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–552).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No newly settled Dec 27+ PT slice exists:** at 04:20 PT Dec 27, `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends `26DEC25`; `chalk_capture/data/settled.jsonl` ends `26DEC25`; the Dec 26 PT quote-log slice is fully scored (round 549 scored 1,281 forward-tracker tickers; round 550 scored 887 residual tickers; round 551 documents the other 742 have null `model_p`); Dec 27 PT games are unplayed (only 9 NFL games quoted).
- **Fresh never-scored settled residual slice found (queue order step 5 / HARD RULE 2026-12-26 PT option (3) & round-552 lead):** scanning `quote_time_log/log/snap_*.parquet` (544 files) for `game_date_pt` 2026-12-23 and 2026-12-24 with valid pre-tip quotes and served `model_p`, then excluding every ticker in `forward_tracker/log.jsonl` (32,675), `forward_tracker/results.jsonl` (31,540), `round_534/events_testA.csv` + `legs_testB.csv`, `round_539/legs.csv`, `round_540/legs_dec24.csv`, `round_544/legs_residual.csv`, `round_545/legs_onepoint.csv`, `round_549/legs_dec26.csv`, `round_550/legs_dec26_qtl_residual.csv`, `round_551/legs_dec25_qtl_espn_residual.csv` (union 36,040 tickers) leaves **538 canonical-YES candidate tickers** on those two dates:
  - **2026-12-23 PT NBA player props: 482 tickers / 15 games** (assists 91, points 128, rebounds 113, threes 150) — served `nba-p0-cv-selected|v3_glm` (241) and `nba-p0-cv-selected|v3_glm_empirical` (241);
  - **2026-12-24 PT NFL game lines: 16 tickers / 1 game** (`26DEC24HOUPHI`, game `401873140`: moneyline 2, spread 11, total 3) — old flat `game_model:v2-games-frozen:nfl:{spreads:elo, totals:elo, h2h:glm}` serve;
  - **2026-12-23 PT NCAAB: 40 tickers / 7 games excluded before registration** (no NCAAB finals exist in `data/raw/grading/`; not settleable).
- **Zero overlap with every prior scored round leg file and forward-tracker records** by construction (union exclusion above). **13 of the 498 eligible tickers appear in `chalk_capture/data/settled.jsonl` only as non-binary `scalar` records** (e.g. `NOPZWILLIAMSON1-2`, `WASADAVIS23-6`); none was scored by any prior round and all are settled here from the completed ESPN finals with the binary stat/score rule (disclosed).
- All **16 games** (15 NBA + 1 NFL) have `completed=True` finals in `data/raw/grading/espn_*.json` (metadata-only check; no scores/stats opened).
- **OPEN Scout leads:** #225 still lacks an authenticated prequote bookmaker main-spread source; #397 (NBA after OT) needs ≥120 post-Dec-23 prev-OT team-games (only Dec 24/26 games settled; not met); #398 needs ≥60 post-Dec-24 NFL games or ≥100 NHL games (only ~6 NFL / 11 NHL settled; not met); #399 needs ≥400 post-Dec-25 NBA games; #400 NCAAB KenPom experience holdout starts Dec 27 (0 settled); rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk. The round-540 `alt_dist-v1` NFL serve needs a settled post-Dec-26 quote slice (not yet available); the 16 Dec 24 NFL legs here carry the old `v2-games-frozen` serve.
- `research/model_continuous/round_553/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Disclosure: outcomes visible before this preregistration

Metadata-only preflight checked file existence, `completed=True` flags, team abbreviations of the grading JSON headers, ticker counts, quote prices, `model_p`, band counts and overlap. **No stat value, score, final result or outcome arithmetic was opened or computed** before this PREREG was written. All 16 games were already settled before this round, so every number below is an **exposed real-Kalshi diagnostic** (`prospective_n = 0`, `held-out OOS = 0`), not out-of-sample evidence and not a tradable edge. Quotes are snapshot asks with fee proxies, not fills.

## Hypothesis and strongest counterargument

The frozen MR-60 / round-532/539/549/550/551 shadow evaluation found no stable real-ask edge: FBQ-188/202 prior-fit transfer, GH-010 NCAAB and GH-008 gates did not beat the live served `model_p` OOS, ROI at ask+fee was negative on every slice, and FBQ-029 NBA harm replicated on Dec 25 and Dec 26 forward-tracker slices but was null on residual quote-log slices. Separately, round 552 found on closing bookmaker no-vig NBA main-line props a small stable over-bias that a training-only scalar logit shift (δ ≈ −0.075) partly corrected out of season (ΔBrier −0.000234 on bookmaker close; NFL/NHL null). This round asks two pre-registered questions on a **fresh, never-scored** settled quote-log residual slice:
1. Do the zero-refit shadow rules (FBQ-188 pooled 80–99% band; FBQ-029 NBA calibration) reproduce on Dec 23–24 residual tickers?
2. Does the **frozen round-552 NBA over-bias shift** (`p_shift = sigmoid(logit(model_p) − 0.075)`) improve or hurt the **served NBA `model_p`** against real outcomes on this slice?

**Lead counterargument (pre-registered, decisive for interpretation):** this is a **non-random residual subset on two already-settled PT dates** (Dec 23 NBA 15 games + Dec 24 NFL 1 game), selected as quote-time-log tickers absent from every prior round's scored set and mostly absent from `chalk_capture` (13 scalar records only). It is dominated by **early/alt-line rungs** (482 NBA legs: 128 points / 150 threes / 113 rebounds / 91 assists; ask 0.01–0.97; `model_p` 0.01–0.97; median `minutes_to_tip` 19.76 but max 439.39, so 11 tickers are quoted only >4h before tip), the FBQ-188 0.80–0.99 band has only **5 legs** (2 at p≥0.95), the 16 NFL legs are **old flat `v2-games-frozen` serve on 1 game**, and the effective cluster count for CIs is 16 games total (15 NBA + 1 NFL), with many alt rungs nested within players/games. The δ shift was fitted to **bookmaker closing no-vig probabilities**, not the served `model_p`, so applying it to served `model_p` is an untested extrapolation; a positive or negative result here only describes this slice, not a tradable edge over any executable price.

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (544 files) — rows with `game_date_pt` in {2026-12-23, 2026-12-24}; valid pre-tip rows filtered as below.
2. `research/forward_tracker/log.jsonl` and `research/forward_tracker/results.jsonl` — ticker exclusions.
3. `research/model_continuous/round_534/events_testA.csv`, `round_534/legs_testB.csv`, `round_539/legs.csv`, `round_540/legs_dec24.csv`, `round_544/legs_residual.csv`, `round_545/legs_onepoint.csv`, `round_549/legs_dec26.csv`, `round_550/legs_dec26_qtl_residual.csv`, `round_551/legs_dec25_qtl_espn_residual.csv` — ticker exclusions / overlap checks / settlement validation.
4. `research/strategy_lab/chalk_capture/data/settled.jsonl` — exposure check and the settlement-rule validation (round 544 Dec 23 NBA tickers, round 540 Dec 24 NFL tickers); not used as the settlement source for this cohort.
5. `data/raw/grading/espn_nba_401910172.json`–`espn_nba_401910186.json` and `espn_nfl_401873140.json` — all `completed=True` finals in `data/raw/grading/`.
6. `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26 only) — frozen historical GH-008 gate fit (off-box on Agent37; no Dec 2026 refit).
7. `engine/shadow_fixes.py` — frozen shadow rules and fee functions (zero refit).

## Cohort construction (pre-registered)

From the quote-log snapshots with `game_date_pt` in {2026-12-23, 2026-12-24}:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker in the union of the forward-tracker log/results sets and the 9 prior-round leg files listed above (36,040 tickers).
4. Keep **one canonical side per contract: `side == "yes"`**.
5. Eligible sport/date pairs: **2026-12-23 PT NBA** and **2026-12-24 PT NFL**. Exclude the 40 Dec 23 NCAAB YES tickers (no grading finals; not settleable).
6. Settle each remaining YES ticker from the completed ESPN finals using the round-551 rule; a leg with no box score/score, or an absent/DNP/ambiguous player, is excluded (reason recorded).

**Metadata-only preflight (no outcome direction opened):**
- Eligible YES cohort: **498 tickers / 16 games / 2 PT dates**:
  - **NBA (Dec 23): 482** across 15 games (`401910172`–`401910186`) — assists 91, points 128, rebounds 113, threes 150; `ask` 0.01–0.97; `model_p` 0.0100–0.969994; `minutes_to_tip` min 17.26, median 19.76, max 439.39; 11 legs >240 min to tip.
  - **NFL (Dec 24): 16** across 1 game (`401873140`, `26DEC24HOUPHI`) — moneyline 2, spread 11, total 3; `ask` 0.18–0.73; `model_p` 0.418641–0.581359; `minutes_to_tip` 9.39 for all; old `v2-games-frozen` serve.
- `0.80 <= model_p <= 0.99`: **5** (all NBA; 2 at `p >= 0.95`, 1 in `0.90 <= p < 0.95`).
- Expected settled legs after step 6: ≤ **498** (any unmatched/DNP player legs excluded and disclosed).

## Settlement rules (pre-registered, validated against already-settled prior-round tickers)

- **NBA player props:** match player by team + normalized name against the ESPN final box score (same matcher as `round_549/550/551`); exclude missing/ambiguous/DNP players and empty stats. Stat value: NBA points = `PTS`, rebounds = `REB`, assists = `AST`, threes = leading number of `3PT`. Settlement uses the quote-log `line`: **YES iff `stat_value > line`**.
- **NFL moneyline:** YES iff the ticker's team wins (final ESPN score).
- **NFL spread:** YES iff (team score − opponent score) `> line`.
- **NFL total:** YES iff (team score + opponent score) `> line`.
- Team-code map: Kalshi `WAS` -> ESPN `WSH`; other codes match ESPN.
- **Validation:** apply this rule to (a) round 544's 634 already-settled Dec 23 NBA tickers and (b) round 540's 32 already-settled Dec 24 NFL tickers (`y` from `chalk_capture`). Expected **634/634** and **32/32** matches; any mismatch is disclosed and blocks trusting the affected leg type.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551 plus the round-552 shift)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA (registered) and NFL (descriptive).
- **Round-552 frozen NBA over-bias shift** (registered): `p_shift = sigmoid(logit(model_p) + δ)` with **δ = −0.0750** fixed from round 552 (folds −0.0797 / −0.0708; mid-point) applied to served NBA `model_p`; compare Brier/log-loss and Brier vs ask.
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and by sport).
- **FBQ-048** date-latent copula pseudo-tickets (K=5/10; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive only).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive only).
- **NFL game-line served-model calibration** (descriptive table only, not a registered look): model-vs-ask Brier, log-loss, hit, mean ask, ROI by market on the 16 NFL YES legs / 1 game.
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow/shift − live `model_p`; positive = shadow/shift worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx two-sided p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model); expected n ≤ 5 (NBA only).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model); expected n ≈ 475–482.
3. `round552_nba_delta075_dBrier_vs_model` — all settled NBA legs, ΔBrier of frozen shift (`p_shift` with δ = −0.0750) minus live model; negative = shift better; expected n ≈ 475–482.

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample ID in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule / frozen-shift replication check on a new exposed residual slice; report stability vs rounds 532/539/549/550/551 and round 552 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV, `fs_nba_base.parquet` and `engine/shadow_fixes.py` go to Agent37; only light extraction/merge/verification runs locally.

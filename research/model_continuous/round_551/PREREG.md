# Round 551 preregistration — zero-refit real-ask shadow validation on the residual settled Dec 25, 2026 PT quote-log slice (tickers never scored by rounds 532/534/539, settled from ESPN finals)

**Written:** 2026-12-27 02:25 PT (2026-12-27 10:25 UTC), after metadata-only preflight and before scoring any Dec 25 outcome metric for this cohort.

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–550).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`. No new PT date has settled since Dec 26 (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`, 0 `26DEC26` rows; `chalk_capture/data/settled.jsonl` ends `26DEC25`; Dec 27 PT games are still unplayed at 02:25 PT; the `quote_time_log` Dec 26 slice is already fully scored — round 549 scored the 1,281 forward-tracker tickers, round 550 scored the 901 residual quote-log tickers with valid `model_p`, and the remaining 742 unscored Dec 26 tickers all have null `model_p` / missing `model_source` and cannot be scored against a served model).
- **Fresh unsettled-by-prior-rounds slice found:** on `game_date_pt == 2026-12-25`, `quote_time_log` has **1,216** valid pre-tip tickers. Round 532 scored the 741 forward-tracker tickers, round 534 scored 65 Dec 25 event tickers + 13 Test-B tickers, and round 539 scored the residual tickers that had a `chalk_capture` settlement (269 canonical YES tickers, 8 games). However, **211 canonical YES tickers / 8 games / 1 PT date remain that have valid pre-tip quote rows and served `model_p` but no `chalk_capture` settled record** (only 1 of the 211 appears in `chalk_capture`, as a non-binary `scalar` settlement). All 8 of their games have completed final ESPN grading files in `data/raw/grading/` (5 NBA: `espn_nba_401909097`–`401909101`; 3 NFL: `espn_nfl_401873141`–`401873143`), so the slice is settleable from the finals with the same rule round 550 validated against round 549 (1,265/1,265).
- **Overlap check (verified before PREREG):** the 211 tickers have **0** overlap with the 741 `26DEC25` forward-tracker tickers (results/log), **0** with `round_534/events_testA.csv` or `round_534/legs_testB.csv`, **0** with `round_539/legs.csv`, **0** with `round_544/legs_residual.csv` (Dec 18–23 only), and **0** with `round_545/legs_onepoint.csv` (NBA team-side game lines only; this slice has no NBA game lines). Date-code construction excludes MR-60 / round 510/512/521 Dec 3–23 and chalk rounds 494–509 Dec 2–17.
- **OPEN Scout leads:** #225 still lacks an authenticated prequote bookmaker main-spread source; #397 (NBA after OT), #398 (NFL/NHL discrete-boundary masses) and #399 (NBA halftime 3PT) have no scoreable settled real-Kalshi per-leg panel; #400 NCAAB KenPom experience holdout starts Dec 27 (not settled yet); rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk. The round-540 `alt_dist-v1` NFL serve lead needs settled Dec 26+ quotes with the new serve; this Dec 25 slice carries only the old `v2-games-frozen` NFL game-line serve, so it does not test that lead.
- `research/model_continuous/round_551/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Hypothesis and strongest counterargument

The frozen MR-60 / round-532 / 539 / 549 / 550 shadow evaluation found no stable real-ask edge: FBQ-188/202 prior-fit transfer, GH-010 NCAAB and GH-008 gates did not beat the live served `model_p` OOS, ROI at ask+fee was negative on every slice, and FBQ-029 NBA harm replicated on Dec 25 forward-tracker (round 532) and Dec 26 forward-tracker (round 549) but was null on the Dec 25 and Dec 26 residual quote-log slices. This round asks whether the same **zero-refit** shadow rules replicate on a **fresh, never-scored** Dec 25 quote-log slice settled from ESPN finals, and extends the FBQ-029 static shadow calibration to NFL game-line rows for the first time.

**Lead counterargument (pre-registered, decisive for interpretation):** this slice is **one PT date, 8 games, YES-side only, and is the complement of the `chalk_capture` ticker set** — it over-represents wide alt-line rungs and NFL game-line ladders that `chalk_capture` did not settle. It has only **211 legs / 8 game clusters** (5 NBA + 3 NFL), the `0.80 <= model_p <= 0.99` FBQ-188 band has **at most 2 legs** (both NBA rebounds, one of which is the 1 `chalk_capture` scalar leg and will be excluded if DNP/absent), and the game-cluster bootstrap on 8 clusters is unstable. The NFL game-line rows carry the old near-line-invariant `v2-games-frozen` NFL spread/total serve (rounds 540/544), so any NFL shadow or model-minus-ask result is a fact about that flat serve, not the new `alt_dist-v1` serve. Every outcome already settled on 2026-12-25 PT before this PREREG was written, so all numbers are **exposed real-Kalshi diagnostics** (`prospective_n = 0`, `held-out OOS = 0`), not out-of-sample evidence and not a tradable edge. Quotes are snapshot asks with fee proxies, not fills.

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (544 files) — rows with `game_date_pt == 2026-12-25`; valid pre-tip rows filtered as below.
2. `research/forward_tracker/results.jsonl` — 741 `26DEC25` tickers excluded ticker-by-ticker. (The 741 `26DEC25` tickers in `forward_tracker/log.jsonl` are the same set.)
3. `research/model_continuous/round_534/events_testA.csv`, `round_534/legs_testB.csv`, `round_539/legs.csv`, `round_544/legs_residual.csv`, `round_545/legs_onepoint.csv` — ticker exclusions / overlap checks.
4. `research/strategy_lab/chalk_capture/data/settled.jsonl` — used only for the settlement-rule validation on round 539's 269 Dec 25 tickers and for the exposure check; not used as the settlement source for this slice.
5. `data/raw/grading/espn_nba_401909097.json`–`espn_nba_401909101.json` and `data/raw/grading/espn_nfl_401873141.json`–`espn_nfl_401873143.json` — all `completed=True` finals (verified metadata-only: NY 91 SA 93; BOS 131 MIA 85; LAL 104 PHI 126; MIN 107 OKC 114; GS 108 DEN 116; CHI 21 GB 19; DEN 20 BUF 24; SEA 20 LAR 13).

## Cohort construction (pre-registered)

From the quote-log snapshots with `game_date_pt == 2026-12-25`:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker present in the `26DEC25` forward-tracker set (741), in `round_534/events_testA.csv` or `legs_testB.csv`, in `round_539/legs.csv`, in `round_544/legs_residual.csv` or in `round_545/legs_onepoint.csv`.
4. Keep **one canonical side per contract: `side == "yes"`** (one row per contract, pre-registered from the start).
5. Settle each remaining YES ticker from the completed Dec 25 ESPN finals; a leg with no boxscore/score, an absent/DNP/ambiguous player, or a non-binary settlement is excluded (reason recorded).

**Metadata-only preflight (no outcome direction opened):**
- Eligible YES cohort: **211 tickers**:
  - NBA props **158** across 5 games (`401909097`–`401909101`) — points 44, threes 45, rebounds 39, assists 30; served models `nba-p0-cv-selected|v3_glm` (75) and `nba-p0-cv-selected|v3_glm_empirical` (83);
  - NFL game lines **53** across 3 games (`401873141`–`401873143`) — spread 32 (`game_model:v2-games-frozen:nfl:spreads:elo`), total 15 (`game_model:v2-games-frozen:nfl:totals:elo`), moneyline 6 (`game_model:v2-games-frozen:nfl:h2h:glm`).
- `ask` range 0.02–0.98; `model_p` range 0.0100–0.9719. `0.80 <= model_p <= 0.99`: **2** (both NBA rebounds: `DENRHACHIMURA28-2` p 0.971925, `GSWCBASSEY28-4` p 0.961969); `p >= 0.95`: 2; `0.90 <= p < 0.95`: 0. Median `minutes_to_tip` 25.02 (min 3.69, max 410.38). All rows pregame.
- Expected settled legs after step 5: ≤ 211 (any unmatched/non-participant player legs excluded and disclosed).

## Settlement rules (pre-registered, validated against round 539's Dec 25 settled tickers)

- **NBA player props:** match player by team + normalized name against the ESPN final box score (same matcher as `round_549/extract_549.py` and `round_550/extract_550.py`); exclude missing/ambiguous/DNP players and empty stats. Stat value: NBA points = `PTS`, rebounds = `REB`, assists = `AST`, threes = leading number of `3PT`. Settlement uses the quote-log `line`: **YES iff `stat_value > line`**. **Validation:** apply this rule to round 539's 269 already-settled Dec 25 tickers (`round_539/legs.csv`, `y` from `chalk_capture`): the pre-registered expectation is **269/269** matches; any mismatch is disclosed and blocks trusting that leg type.
- **NFL moneyline:** YES iff the ticker's team wins (final ESPN score).
- **NFL spread:** YES iff (team score − opponent score) `> line` ("team wins by over `<line>` points").
- **NFL total:** YES iff (team score + opponent score) `> line` ("over `<line>` points").
- Team-code map: Kalshi `WAS` -> ESPN `WSH`; other codes match ESPN. Non-binary/scalar legs (e.g., the 1 `chalk_capture` `scalar` ticker) are excluded if the player is absent/DNP.

## Fixed contrasts and metrics (zero refit; identical to round 532 / 539 / 549 / 550)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA and NFL (NFL registered for the first time as a look on this slice).
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and by sport).
- **FBQ-048** date-latent copula pseudo-tickets (K=5/10; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive only).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive only).
- **NFL game-line served-model calibration** (new descriptive table only, **not a registered look**): model-vs-ask Brier, log-loss, hit, mean ask, ROI by market (`moneyline`, `spread`, `total`) on the 53 NFL YES legs / 3 games.
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx two-sided p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec25_qtl_espn_residual_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec25_qtl_espn_residual_yes_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model); expected n ≤ 2.
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model); expected n ≈ 157–158.
3. `fbq029_nfl_all_dBrier_vs_model` — all settled NFL game-line legs, ΔBrier (FBQ-029 NFL shadow − live model); expected n = 53.

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec25_qtl_espn_residual_yes_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539/549/550 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV, `fs_nba_base.parquet` and `engine/shadow_fixes.py` go to Agent37; only light extraction/merge/verification runs locally.

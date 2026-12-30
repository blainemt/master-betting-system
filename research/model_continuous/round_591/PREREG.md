# Round 591 pre-registration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-28 PT NCAAB quote-time-log FORWARD-TRACKER slice (third real-ask look for GH-010 NCAAB, plus FBQ-029 NCAAB and FBQ-188 pooled 80–99%)

**Written:** 2026-12-28 ~23:35 PT (round 591 start), after the **outcome-free** metadata preflight (`preflight_591.py` / `preflight_591.json`: snapshot counts, eligible tickers, scored-ticker overlap, market/band descriptives — **no scoreboard read, no outcome join, no outcome-conditioned statistic, no fit**) and before extracting any final score or reading any outcome.
**Sample id:** `shadow_fixes_post_dec28_qtl_ncaab_tracker_yes_2026` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-18 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the fresh, never-scored settled **2026-12-28 PT NCAAB forward-tracker complement slice**, and the follow-up round 589 explicitly left open ("Wait for the Dec 28 forward-tracker settlement ... score the frozen zero-refit rules under a fresh sample id on the non-overlapping tracker legs"). Round 591 does **not** rescore `shadow_fixes_post_dec28_qtl_ncaab_residual_yes_2026` (3 looks used; its 182 legs are excluded by the scored-ticker union) or any other closed sample.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–590; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and is not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. No other OPEN Scout hypothesis is scoreable on already-settled real-Kalshi per-leg data this round.
- **Status of the Dec 28 tracker settlement at PREREG time (~23:35 PT Dec 28):** `research/forward_tracker/results.jsonl` (mtime 02:08 PT Dec 28) still ends at `26DEC27` with **0 `26DEC28` lines**; `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 06:35 PT Dec 28) ends at `26DEC27`. The **final scores** of the Dec 28 NCAAB games are on disk in `data/cbb/scoreboard_20261228.json` (mtime 2026-12-28 23:00 PT), so settlement is derived with the same completed-ESPN-final rule validated in rounds 555/589 (not from a tracker results record yet). All Dec 28 games finished **before** this PREREG was written → all scoring is **exposed**, not held-out OOS and not prospective.
- `research/model_continuous/round_591/` held only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`; nothing was left to finish.

## Fresh cohort rule (frozen here, applied exactly)

- **Source:** `research/model_continuous/quote_time_log/log/snap_*.parquet` (600 snapshot files scanned in preflight), rows with `game_date_pt == "2026-12-28"` and `sport == "NCAAB"`.
- **Row filters:** `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side in {"yes","no"}`; then last row by `snapshot_ts_utc` per `(ticker, side)`.
- **One canonical side per contract:** keep `side == "yes"` only.
- **Tracker slice definition (outcome-free):** keep canonical-YES tickers that appear as `ticker` in `research/forward_tracker/log.jsonl` rows containing `26DEC28` (5,493 log rows / 1,109 distinct tickers), and that are **not** in any prior settled/scored ticker set: `research/forward_tracker/results.jsonl`, `research/strategy_lab/chalk_capture/data/settled.jsonl`, and all prior-round `research/model_continuous/round_*/legs*.csv` / `events*.csv` (15 files; union **80,876** tickers — excludes round 589's 182 scored legs and its 32 unsettled candidates). **0** ticker overlap with the scored union.
- **Preflight counts (outcome-free):** 50,552 Dec-28 NCAAB rows → 12,523 eligible pregame pre-tip rows (both sides) → 551 eligible tickers → 523 eligible canonical-YES tickers → 309 in `forward_tracker/log.jsonl` and not in the scored union → **309 unscored tracker YES candidates / 19 games**. (The 214 non-tracker Dec 28 candidates were all scored or listed by round 589; `residual_unscored_yes_not_tracker` = 0.)
- **Candidate descriptives (outcome-free):** model source `ncaab_shadow:cbb_track_travel_v1_2026-11-30` (all 309); markets: moneyline 5, spread 142, total 162; ask 0.02–0.99; `model_p` 0.01–0.99; bands: `p<=0.50` 95, `0.50<p<=0.80` 57, `0.80<p<=0.90` 66, `p>0.90` 91, `0.80<=p<=0.99` 157; spread lines 1.5–60.5 (142 non-null), total lines 111.5–183.5 (162 non-null); game start times 2026-12-28T17:00Z through 2026-12-29T03:00Z; snapshot `minutes_to_tip` 17.24–165.88.

## Settlement rule (frozen here; applied after outcome join)

- **Source:** `data/cbb/scoreboard_20261228.json` (mtime 2026-12-28 23:00 PT). Only events with `status.type.completed == true` and two numeric competitor scores are settled; all other games/tickers are excluded with reason `no_completed_scoreboard_event` (or `team_code_unmatched` / `missing_line` / `opponent_unmatched` / `push` / `tie` where applicable). No imputation.
- **Team join:** Kalshi ticker team code → ESPN `team.abbreviation` via the round-555 `NCAAB_ALIAS` table, plus any additional code resolved **by exact unique full/short team name match** between the Kalshi `team` / ticker title and the scoreboard competitor `team.displayName` / `shortDisplayName` (metadata only, no score use). Any unmatched code stays excluded and is reported.
- **Per-market binary outcome (YES side):**
  - `total`: `stat_value = sum(scores)`; `y = 1(sum > line)` (half-point lines; integer equal → excluded `push`).
  - `moneyline`: `stat_value = team score`; `y = 1(team score > opponent score)` (exact tie → excluded `tie`).
  - `spread`: `stat_value = team score − opponent score`; `y = 1(margin > line)` (integer exact → excluded `push`).
- **Settlement-rule validation (already-settled tickers NOT in this cohort):** apply the same NCAAB rule to round 555's 1,131, round 544's 153 and round 589's 182 already-settled NCAAB legs and report match counts against their stored `y`. Mismatches are disclosed, never silently dropped.

## Frozen shadow rules (zero refit; exact functions from `engine/shadow_fixes.py`)

- **Look 1 `gh010_ncaab_all_dBrier_vs_model`:** `p_shadow = gh010_ncaab_zero_refit_shadow(model_p, market=market, ask=ask)` for every settled leg (frozen prior-fit params: moneyline 0.72/−0.04, spread 0.74/−0.05, total 0.70/−0.06, default 0.72/−0.05; 0.75·calibrated model logit + 0.25·ask logit). ΔBrier = mean[(y − p_shadow)² − (y − model_p)²] (**positive = shadow WORSE than live model**).
- **Look 2 `fbq029_ncaab_all_dBrier_vs_model`:** `p_shadow = fbq029_shadow_calibrate(model_p, sport="ncaab", mode="joint")` (static Platt slope 0.72, intercept 0.00) on all settled legs; ΔBrier vs `model_p` as above.
- **Look 3 `fbq188_pooled_p080_099_dBrier_vs_model`:** on settled legs with `0.80 <= model_p <= 0.99`: `p_shadow = fbq188_fbq202_priorfit_transfer_shadow(model_p, sport="ncaab", ask=ask)` (frozen ncaab params 0.72/−0.05/w 0.79; 0.80·prior-fit logit + 0.20·ask logit, then 0.79 blend); ΔBrier vs `model_p`.

## Inference and decision rule (frozen here)

- **Clusters:** `game_id` (ESPN event id). 2,000-draw game-cluster bootstrap, fixed seed **20261301** for all three looks. CI = 2.5th/97.5th percentile of the cluster-resampled mean paired ΔBrier. Raw p = two-sided normal approximation from the bootstrap SD (same `cluster_boot_p` arithmetic as rounds 555/589). If `n < 5` or `< 5` game clusters, CI and raw p are **undefined** (recorded as null).
- **Multiplicity:** Holm step-down across the 3 looks at α = 0.05.
- **"Confirmed shadow-fix winner" (paper-only calibration criterion):** ΔBrier < 0, 95% CI upper bound < 0, and Holm p < 0.05. Anything else is null / not confirmed. **Nothing is promoted** (exposed slice; production untouched; no bets/orders/RFQs).
- **Descriptive (not registered looks):** pooled and NCAAB model-vs-ask Brier/LL, hit vs mean ask, ROI at ask + Kalshi ceil fee and continuous fee, by-market and by-model-p-band breakdowns, FBQ-191 adverse-selection veto breakdown, look-1 market/band splits, and the against-ask comparison of the shadow itself (shadow Brier/LL vs ask Brier/LL). A pooled three-slice comparison with round 555 (n=1,131) and round 589 (n=182) is **descriptive only** and not a registered look.
- **Compute:** extraction is a light read-only local join (`extract_591.py`); scoring and independent verification run **off-box on Agent37** per CoS-108 (no heavy fit/bootstrap locally). No production change.

## Not allowed

No bets, orders, RFQs, spending, production promotion, live DB writes, recorder/daemon touches, or Firecrawl. No gate loosening. Do not rescore this cohort after this round. Do not label exposed numbers as held-out OOS.

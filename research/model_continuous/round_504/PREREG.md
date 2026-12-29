# Round 504 preregistration — Scout #365 NHL player-points NO legs vs opposing backup goalie, Dec 3–16, 2026 PT settled forward-tracker increment (exposed)

Written 2026-12-18, after metadata-only preflight and before opening outcome directions for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable this round; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks for this date: the December 18 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (written by round 503) and is not repeated. The frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks and its source scan is not repeated. The November 29 holdout adds **0 qualifying held-out OOS comparisons**. The round 450 CBB M_all capture was not reopened or re-scored.
- Rounds 500–503 are complete; round 504 had no partial work.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #365** (`scout-2026-12-16-365`, in `research/scout/FINDINGS.md` #365; script `research/web_scout/scout365_nhl_backup_goalie_props.py`). It is not yet scored in `IDEA_QUEUE.md`.

## Hypothesis and strongest counterargument

Scout #365 claims NHL player-points overs over-adjust against an opposing backup goalie (season-to-date start share < 0.35): in its 2023–2026 bookmaker-close sample, overs hit 0.428 vs no-vig 0.478 against backups (y−mkt −0.050, game-clustered SE 0.019, n=1,215), vs −0.019 against starters (n=2,890), same sign in all three seasons. Its explicit Kalshi test/kill: "Adopt only if Kalshi NO legs vs backups beat mid by >=1.5 pp (se <=1.0, >=60 games). Kill if the props gap is > -0.01 at n>=1,000." This round asks whether, on settled real-Kalshi NHL player-points NO legs near tip, legs facing a backup goalie beat the Kalshi mid (positive hit−mid), and whether they beat the mid by more than legs facing a starter.

The strongest counterargument is that this is an exposed diagnostic on already-settled outcomes, not held-out OOS. The legs tip Dec 3–16, 2026, before this preregistration; Scout #365 was logged Dec 16; and the forward-tracker family has been examined by many prior rounds on other dates and cuts (rounds 494/496/498/500/502/503). About 800 of these Dec 3–10 ticker-sides overlap Scout #351's exploratory near-certain-leg sample (different question). The backup label is a proxy (`opp_backup` from the cached `team_goalie_flags.pkl`, derived from season-to-date starter share, not a confirmed starting-goalie feed; its agreement with `opp_start_share < 0.35` on December rows is imperfect). Only 47 games (318 NO sides) face a backup, below Scout's 60-game adoption bar, so even a positive interval could not adopt the rule. Recorded asks and mids are not fills; no fee-adjusted return is claimed.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/forward_tracker/log.jsonl`, `research/forward_tracker/results.jsonl` (append-only).
- `research/nhl/goalie_features_cache/team_goalie_flags.pkl` for the opponent-goalie proxy (`opp_backup`, `opp_start_share`, joined by PT tip date and player team, allowing next calendar date; all 970 candidate legs matched).
- Exclusion lists of scored ticker-sides in `research/model_continuous/round_494/scout233_result.json`, `round_496/scout243_tip_buckets_result.json`, `round_498/cbb_shadow_mid_cal_result.json`, `round_500/scout243_tip_time_dec16_result.json`, `round_502/scout349_log_pool_dec17_result.json`, `round_503/scout357_early_vs_late_result.json`.

Selection:
1. Settled tickers: `results.jsonl` rows with `status` in `{finalized, settled}` and `result` in `{yes, no}`; void/unparseable rows excluded.
2. Log candidates: `sport = nhl`, `market = player_points`, non-null `ask`, `bid`, `tip`, `logged_at`; side in `{yes, no}`; `0 < ask < 1`, `ask > bid > 0`; parseable timezone-aware timestamps; `lead = (tip − logged_at)` in hours with `0 < lead <= 3`; book width `ask − bid <= 0.06`; keep the row with the smallest positive lead per `(ticker, side)` (exact ties: earliest log appearance).
3. Tip US/Pacific date in 2026-12-03 through 2026-12-16; exclude every `(ticker, side)` scored in rounds 494, 496, 498, 500, 502 and 503.
4. Join the player team's opponent-goalie flag for the game date (PT date, else PT date + 1 day) on team. Drop unmatched legs and legs without a parseable `away@home` matchup.
5. One row per `(ticker, side)`; cluster by `gameId` from the goalie flags (else `event`).

**Metadata-only preflight (no outcome direction opened):** 970 eligible settled near-tip NHL player-points ticker-sides across 11 PT dates (Dec 3–13 and Dec 16) joined to goalie flags. NO side, ask ≥ 0.70: **318 sides in 47 games** vs opposing backup; **485 sides in 63 games** vs opposing starter. NO side, ask < 0.70: 76 vs backup, 64 vs starter. YES side ask ≥ 0.70: 8 vs backup, 19 vs starter. Overlap with scored ticker-sides in rounds 494/496/498/500/502/503 = 0.

## Fixed contrasts and metrics

Outcome `y = 1` if the settled result equals the quoted side (for side `no`, y=1 means the player did not reach the threshold / NO won), else `0`. `mid = (ask + bid)/2`. Look at NO-side legs with `ask >= 0.70` (the high-probability NO/under legs in Scout #365's Kalshi test).

- **Primary look (registered):** mean `(y − mid)` over NO legs with `ask >= 0.70` facing an opposing backup. Positive means NO legs vs backups beat the Kalshi mid (supports Scout #365's direction). Also compare with Scout's adoption bar (>= +0.015 with game-clustered SE <= 0.010 and >= 60 games) and report whether it is met.
- **Secondary look (registered):** difference in mean `(y − mid)` between NO legs (`ask >= 0.70`) facing backups and those facing starters. Positive means backups are worse for NO legs than starters (supports the opponent-goalie signal).

Uncertainty: 2,000-draw percentile bootstrap resampling whole `gameId` clusters (seed `504365`), legs-weighted within each arm; 95% interval and legs/games counts.

Descriptive only (not additional registered looks): band/ask breakdowns, hits, mean ask/mid, hit−ask−fee (fee = recorded `fee` if present, else `0.07 * ask * (1 − ask)`), Brier for `cal_p`, mid and ask, log loss (clipped to `[0.001, 0.999]`), by side and goalie class, by date half, and the same on `opp_start_share < 0.35` instead of `opp_backup`. No refit, no threshold search, no model edit.

## Look registration and decision rules

- New sample ID: `scout365_nhl_points_backup_dec3_16_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcome directions; if capacity is insufficient, do not score. Register both looks with `look_ledger.register_look` after computing them; Holm adjustment is over these two looks only.
- Report as **exposed_n = eligible legs in the two arms**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. If the primary arm clears Scout's numeric bar (+1.5 pp, SE ≤ 1.0 pp, ≥ 60 games), say so but note it is exposed and below the game bar; otherwise record the non-replication.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not run the forward tracker grader or write outside this round folder, queue status lines, the look ledger, and backlog append.

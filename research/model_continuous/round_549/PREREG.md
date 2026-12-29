# Round 549 preregistration — zero-refit real-ask shadow validation of engine/shadow_fixes.py on the newly settled Dec 26, 2026 PT forward-tracker slice

**Written:** 2026-12-26 23:50 PT (2026-12-27 07:50 UTC), after metadata-only preflight and before scoring any Dec 26 outcome metric.

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–548).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture.
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`. `research/forward_tracker/results.jsonl` still ends at Dec 25 PT (mtime 2026-12-26 02:05 PT; 0 `26DEC26` tickers), so the forward tracker has not fetched Dec 26 results yet. However **all 19 Dec 26 PT games in the forward-tracker log are now STATUS_FINAL in `data/raw/grading/`** (8 NBA: 401910187–401910194; 11 NHL: 401892994–401893004), and the settlement rule validated against already-settled official results (see below). Round 539's "what to do next" named exactly this next slice: the **first newly settled Dec 26+ PT forward-tracker slice** (not both-side quote-log residual tickers).
- **OPEN Scout leads** #397 (NBA after OT), #398 (NFL/NHL discrete-boundary masses), #399 (NBA halftime 3PT luck) have no pre-registered scoreable setup defined here; #400 NCAAB KenPom holdout starts Dec 27; round 546–548 copula-vs-joint-quote leads require a prospective post-Dec-26 quote panel not on disk. Chosen work is the fresh Dec 26 forward-tracker slice.
- `research/model_continuous/round_549/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Hypothesis and strongest counterargument

The frozen MR-60 / round-532 / round-539 shadow evaluation found no stable real-ask edge: FBQ-188/202 prior-fit transfer, GH-010 NCAAB and GH-008 gates do not beat the live served `model_p` out of sample, ROI at ask+fee is negative, and FBQ-029 harm replicated in NBA. This round asks whether the same **zero-refit** shadow rules replicate on the next fresh settled slice (Dec 26 PT), now spanning **NBA props and NHL player points** instead of one sport.

**Strongest counterargument (lead):** these legs settled on 2026-12-26 PT **before** this preregistration was written (2026-12-26 23:50 PT), so this is an **exposed** real-Kalshi diagnostic, not held-out OOS and not prospective. It is **one PT date**, 19 games (8 game clusters NBA, 11 NHL), tracker-selected legs only (not the full board), asks are recorded forward-tracker quotes, not fills, and 16 non-participant legs are excluded as non-binary DNP/scalar settlements. Game-cluster bootstrap with 8 clusters (NBA) is unstable; date-cluster CIs are null (1 date). A positive result would still be stability of a shadow calibration/filter, never a demonstrated real-ask edge.

## Frozen cohort and selection (identical to round 532 / 539 except date and settlement source)

Sources (read-only, on disk; no live DB/API, no writes outside this round folder and the look ledger):
- `research/forward_tracker/log.jsonl` (read line-by-line; only rows containing `26DEC26` are parsed).
- `data/raw/grading/espn_nba_4019101*.json` and `data/raw/grading/espn_nhl_4018929*.json` (final box scores for the 19 Dec 26 PT games) for settlement only.
- `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26 only) for the frozen historical GH-008 gate fit (run off-box on Agent37; no Dec 2026 refit).
- `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`).

Selection:
1. Log rows with `src` not starting with `import`; ticker present; `side` in `{yes, no}`; non-null `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`; skip `logged_at > tip`; keep the **last pre-tip row by `logged_at` per `(ticker, side)`**.
2. Date filter: PT tip date `tip[:10] == 2026-12-26`.
3. Settlement from ESPN final box score (join on `game_id`, Kalshi team → ESPN team mapping `TBL→TB, NJD→NJ, LAK→LA, SJS→SJ`, normalized player display name with middle-initial/parenthetical-number alias fallback; exact match, no ambiguous matches):
   - NBA `player_points` = PTS; `player_rebounds` = REB; `player_assists` = AST; `player_threes` = 3PT made (first field of `made-att`).
   - NHL `player_points` = G + A.
   - Market `yes` iff stat ≥ threshold; `y = 1` iff settled YES result == chosen side.
4. **Settlement-rule validation on already-settled official results** (`research/forward_tracker/results.jsonl`, prior dates, not this slice): NBA Dec 25 `26DEC25` tickers **719/719** match; NHL `KXNHLPTS` tickers across 77 graded games **1,653/1,654** match (one disclosed mismatch: `KXNHLPTS-26DEC10EDMBUF-EDMCMCDAVID97-3`, box score 2G+1A=3 vs official `no`, consistent with a late official scoring correction). `results.jsonl` also contains 387 `scalar` result rows, confirming DNP/scalar settlements are not binary.
5. **Exclusions:** 16 legs where the player is absent from the final box score (7 distinct players: 10 NBA legs Anthony Davis WSH, plus NHL Jordan Kyrou WSH, Adam Fantilli CBJ, Evgeni Malkin PIT, Jiri Kulich BUF, Viktor Arvidsson DET, Corey Perry LAK) are **excluded** as non-binary DNP/scalar settlements; not treated as NO. Zero matched legs had `didNotPlay` flag or empty stats.

**Metadata-only preflight (no outcome computed):** 6,154 valid pre-tip log rows → **1,281** dedup `(ticker, side)` legs, **1,281** unique tickers, all tip PT date **2026-12-26**, **19** games (8 NBA, 11 NHL; all STATUS_FINAL), 16 non-participant legs excluded → **1,265 settled binary legs**: NBA 972 (player_rebounds 276, player_points 261, player_threes 251, player_assists 184), NHL player_points 293; sides NO 913 / YES 352; ask range 0.49–0.99; `model_p` range 0.4402–0.9499 (`model_p >= 0.80`: 764 pooled = NBA 570 + NHL 194; `>= 0.90`: 315; `>= 0.95`: 0). Previously scored real-ask panels were tip dates Dec 2–17 (chalk_capture), Dec 19/21/22 (round 510), Dec 23 (round 521), Dec 24 (round 540, NFL), Dec 25 (rounds 532/534/539) and Dec 3–25 qtl slices (rounds 544/545); **no earlier round scored any 2026-12-26 PT leg** (round 545 explicitly excluded Dec 26–27 as unsettled). Overlap = 0 by date construction.

## Fixed contrasts and metrics (zero refit; identical to round 532 / 539)

Evaluate the frozen MR-60 shadow fixes on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA and NHL.
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated (ceil and continuous fee modes); pooled ast+reb.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; registered as n=0 descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and by sport).
- **FBQ-048** date-latent copula pseudo-tickets (expected 0 for K=5/10 on 1 date with 19 games? K=5 needs >=5 games on a date; 19 games exist, so K=5 may form 40 pseudo-tickets; K=10 may also form 40; report descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec26_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec26_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model).
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live model).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec26_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539 side by side.
- `exposed_n = 1265`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV and `fs_nba_base.parquet` go to Agent37; only light extraction/merge/verification runs locally.

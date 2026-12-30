# Round 591 report — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-28 PT NCAAB quote-time-log FORWARD-TRACKER slice (third real-ask look at GH-010 NCAAB; all 3 looks null, 0 promotions)

**Date:** 2026-12-28 PT (round start ~23:13 PT; outcome-free preflight 23:23 PT; PREREG 23:24 PT; extraction 23:25 PT; fit on Agent37 23:26 PT; verify on Agent37 23:31 PT)
**Sample id:** `shadow_fixes_post_dec28_qtl_ncaab_tracker_yes_2026` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-18 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the fresh, never-scored settled **2026-12-28 PT NCAAB forward-tracker complement slice** (the 309 canonical-YES tickers logged in `forward_tracker/log.jsonl` for `26DEC28`), and the next step round 589 explicitly left open ("Wait for the Dec 28 forward-tracker settlement ... score the frozen zero-refit rules under a fresh sample id on the non-overlapping tracker legs"). Round 591 does **not** rescore `shadow_fixes_post_dec28_qtl_ncaab_residual_yes_2026` (3 looks used; its 182 legs are excluded by the scored-ticker union; ticker overlap 0).
**Status:** PARTIAL — **309 exposed real-Kalshi legs / 309 tickers / 19 games / 1 PT date** scored; **0 held-out OOS, 0 prospective legs, 0 promotions**.

## Strongest counterargument to this result (lead)

Read everything below as a **small, exposed, single-date diagnostic on a tracker-selected slice**, not as an out-of-sample test or an edge.

1. **Exposed, not OOS.** Every Dec 28 NCAAB game settled **before** [PREREG.md](PREREG.md) was written at ~23:24 PT. All 3 registered looks are exposed real-Kalshi comparisons; there is no held-out OOS and no prospective leg.
2. **Same date and mostly same games as round 589.** The 309 tickers are disjoint (0 overlap) but 16 of the 19 games are the same games round 589 scored on the residual slice; 3 games are new (`401909749`, `401921814`, `401924726`). This is the tracker-complement of one date, not a fresh week.
3. **Settlement is derived from ESPN final scores, not the official tracker settlement.** `research/forward_tracker/results.jsonl` still ends at `26DEC27` with **0 `26DEC28` lines** at report time (mtime 02:08 PT Dec 28). I settled from `data/cbb/scoreboard_20261228.json` completed events (mtime 23:00 PT) with the round-555/589 rule, re-validated **1,466/1,466** against already-settled NCAAB legs (r555 1,131 + r544 153 + r589 182, 0 mismatches). If the official tracker settlement disagrees on any leg, this slice would need a noted correction.
4. **The served comparator is weak and the shadow only ties the ask, not beats it.** The served NCAAB shadow (`ncaab_shadow:cbb_track_travel_v1_2026-11-30`) is **worse than the Kalshi ask** on this slice (Brier 0.142162 vs 0.130210; LL 0.450050 vs 0.421903; mean 0.644567 vs ask 0.611683; hit 0.611650). GH-010 improves on that weak model (ΔBrier −0.007568) but its own Brier 0.134594 is still **worse than the ask by +0.004384** (LL 0.426517 vs 0.421903, +0.004614). The look's CI crosses 0 and Holm p = 1.0. This is calibration toward the market, not an edge over any executable price.
5. **Tracker-selected slice.** The forward tracker chose these legs (heavy in alt spread/total rungs; `model_p` > 0.90 in 91 of 309 legs). Selection is not random: the hit rate (0.611650) is far above the residual slice's (0.467033), and the tracker's own leg log may prefer high-model-p rungs. A third null on a third single-date SELECTED slice does not generalize.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–590; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No other OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data this round.
- **Fresh never-scored settled real-Kalshi slice was scoreable:** the Dec 28 NCAAB tracker tickers. At ~23:13–23:23 PT on 2026-12-28: `forward_tracker/results.jsonl` (mtime 02:08 PT Dec 28) ends at `26DEC27` (0 `26DEC28` lines); `chalk_capture/data/settled.jsonl` ends `26DEC27`; `data/cbb/scoreboard_20261228.json` (mtime 23:00 PT) now has 35/36 events completed, including **all 19 tracker games**; the 214 non-tracker Dec 28 candidates were already scored/listed by round 589 (`residual_unscored_yes_not_tracker` = 0). NBA/NHL Dec 28 have no completed score source on disk and no served `model_p` joins in the latest QTL snapshots (manifest `n_with_model_p: 0`); NFL Dec 28 is not final.
- `research/model_continuous/round_591/` held only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md); all counts and arithmetic independently re-checked off-box by `verify_591.py` (**131/131 checks PASS**, `verification.json`).

- **Outcome-free preflight (`preflight_591.py`):** 600 quote-time-log snapshots scanned → 50,552 Dec-28 NCAAB rows → 12,523 eligible pregame pre-tip rows (both sides) → 551 eligible tickers → 523 eligible canonical-YES tickers → **309** in `forward_tracker/log.jsonl` (`26DEC28`; 5,493 log rows / 1,109 distinct tickers) and **not** in the scored-ticker union (15 prior-round leg/event files + `forward_tracker/results.jsonl` + `chalk_capture` settled; 80,876 tickers) → **309 unscored tracker YES candidates / 19 games** (market: moneyline 5, spread 142, total 162; model source `cbb_track_travel_v1_2026-11-30`; ask 0.02–0.99; `model_p` 0.01–0.99; bands `p<=0.50` 95, `0.50<p<=0.80` 57, `0.80<p<=0.90` 66, `p>0.90` 91, `0.80<=p<=0.99` 157; spread lines 1.5–60.5, total lines 111.5–183.5).
- **Cohort rule (frozen in PREREG):** pregame/ask_valid/`minutes_to_tip>0`/`0<ask<1`/`0<model_p<1`/`side in {yes,no}`; last row by `snapshot_ts_utc` per `(ticker, side)`; canonical YES side only; tracker slice as above. 0 overlap with the scored union.
- **Settlement (`extract_591.py`):** from `data/cbb/scoreboard_20261228.json`, completed events only; team join by the round-555 `NCAAB_ALIAS` table plus 7 metadata-only title-name resolutions; **0 excluded** → **309 settled binary YES legs / 309 tickers / 19 games / 1 date (2026-12-28 PT)**; `y` ones **189**, mean **0.611650**. Settlement rule validated **1,466/1,466** against prior-settled NCAAB legs (r555 1,131 + r544 153 + r589 182), **0 mismatches**.

### Registered looks (zero refit; 2,000-draw game-cluster bootstrap seed 20261301; Holm across 3)

| Look | n | ΔBrier vs live model | 95% CI | raw p | Holm p | Verdict |
|---|---|---|---|---|---|---|
| 1 `gh010_ncaab_all_dBrier_vs_model` | 309 | **−0.007568** | [−0.025273, +0.007644] | 0.365765 | 1.000 | null |
| 2 `fbq029_ncaab_all_dBrier_vs_model` | 309 | **−0.002278** | [−0.014490, +0.007823] | 0.686072 | 1.000 | null |
| 3 `fbq188_pooled_p080_099_dBrier_vs_model` | 157 | **−0.006191** | [−0.023787, +0.008228] | 0.470408 | 1.000 | null |

0 of 3 looks meet the pre-registered confirmed-winner criterion (ΔBrier < 0, 95% CI upper < 0, Holm p < 0.05). **0 promotions.**

### Descriptive (not registered looks)

- **Overall pooled:** n=309 / 19 games, hit **0.611650**, mean ask **0.611683**, mean model **0.644567**; Brier model **0.142162** vs ask **0.130210** (Δ **+0.011952**); LL model **0.450050** vs ask **0.421903** (Δ +0.028148); ROI at ask + Kalshi ceil fee **−0.023559** [−0.181266, +0.129145]; continuous **−0.015417**.
- **Look 1 shadow vs ask:** GH-010 shadow Brier **0.134594** vs ask **0.130210** (+0.004384); shadow LL **0.426517** vs ask **0.421903** (+0.004614); ΔLL vs model **−0.023534** [−0.100012, +0.032805].
- **Look 1 by market:** moneyline n=5 ΔBrier +0.002794; spread n=142 ΔBrier −0.013663 (raw p 0.1031); total n=162 ΔBrier −0.002545 (raw p 0.8102).
- **Look 1 by band:** `p<=0.50` n=95 ΔBrier −0.008736; `p>=0.80` n=157 ΔBrier −0.006430 (shadow Brier 0.129486 vs model 0.135916 vs ask 0.130210); `p>=0.90` n=91 ΔBrier −0.004489 (raw p 0.6504).
- **By model-p band:** `p<=0.50` n=95 hit 0.168421 ask 0.194000 model 0.143719; `0.50<p<=0.80` n=57 hit 0.736842 ask 0.674737 model 0.750106; `0.80<p<=0.90` n=66 hit 0.742424 ask 0.777727 model 0.851732; `p>0.90` n=91 hit 0.901099 ask 0.887802 model 0.951072.
- **By market:** moneyline n=5 hit 1.000000 ask 0.934000 model 0.865750; spread n=142 hit 0.478873 ask 0.555563 model 0.516210; total n=162 hit 0.716049 ask 0.650926 model 0.750250.
- **FBQ-191 adverse-selection veto descriptive:** kept 166 hit 0.548193 (ask 0.575723, ROI ceil −6.95%) vs vetoed 143 hit 0.685315 (ask 0.653427, ROI ceil +2.34%) — the NCAAB direction is opposite to the "veto overconfident positive-gap legs" claim, consistent with rounds 555/589.
- **Three-slice NCAAB real-ask descriptive (not a registered look):** GH-010 NCAAB ΔBrier −0.006078 (n=1,131, r555), −0.007886 (n=182, r589), −0.007568 (n=309, r591) — n-weighted descriptive mean **−0.006565** on 1,622 exposed legs across 3 dates (Dec 18–23, Dec 28, Dec 28); shadow still worse than ask on the latest two slices.
- **Not evaluated / blockers:** GH-008, FBQ-048, FBQ-190, FBQ-197, FBQ-092/106/107/128/159/196 — 0 NBA/NFL rows in this cohort (NCAAB game lines only).

## Counts vs real Kalshi prices

- **309 exposed real-Kalshi legs** (canonical YES sides, real `ask` from `quote_time_log` snapshots, served `model_p`, settled binary `y`).
- **0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions, 0 bets/orders/RFQs.** Production untouched.
- **Verification:** 131/131 checks PASS (`agent37_verify2`, includes independent re-implementation of all 3 shadow formulas, bootstrap CIs, raw p, Holm, descriptive metrics, ledger rows, settlement validation).
- **Cost:** $0.00064659 Agent37 (fit $0.00021553 + failed verify $0.00021553 + passed verify $0.00021553).

## What to do next

1. **Do not rescore** `shadow_fixes_post_dec28_qtl_ncaab_tracker_yes_2026` (3 of 3 looks used). Do not apply GH-010 to served NCAAB `model_p` for real tickets: it only closes part of the gap to the Kalshi ask and still scores worse than the ask.
2. **When the official Dec 28 tracker settlement lands** (`forward_tracker/results.jsonl` is still at `26DEC27`), check it against the ESPN-derived `y` used here (rule already 1,466/1,466). Score the settled tracker slice only under a fresh sample id if the official `settled` timestamps or results add new legs; do not duplicate these 309 tickers.
3. **For GH-010 NCAAB, pool fresh NCAAB dates under one new prereg** rather than reading single dates again (three single-date slices now show the same sign against a weak served model, none significant; the shadow ties/lags the ask each time). If a pooled panel still shows shadow ≥ ask, close the line as a calibration-only fact.
4. Next fresh real-ask opportunities: Dec 29 QTL/tracker slices after games settle (NCAAB quotes with `model_p` exist; NBA/NHL currently have no `model_p` join in QTL snapshots), or fresh `odds_api_historical` multi-season `game_snapshots/` / NCAAB `alternate_totals` (needs a multi-season college score source) under their own prereg.
5. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and is never picked.

**Confidence:** high in the counts, exclusion overlap, settlement validation, rule arithmetic and 131/131 verification; moderate in the slice-specific null (exposed single residual-complement date, same games as round 589 on 16/19 games, tracker-selected legs, served model worse than ask, shadow only near-ties the ask); low in any general claim or tradable-edge claim (0 held-out OOS, not an executable price).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the fresh never-scored 2026-12-28 PT NCAAB quote-time-log forward-tracker slice (600 snapshots → 50,552 Dec 28 NCAAB rows → 12,523 eligible pregame pre-tip rows → 523 canonical-YES tickers → 309 in `forward_tracker/log.jsonl` and 0 in the 80,876-ticker scored union → 309 settled binary YES legs / 19 games / 1 date: moneyline 5, spread 142, total 162; `y` ones 189, mean 0.611650; model source `ncaab_shadow:cbb_track_travel_v1_2026-11-30`; settled from `data/cbb/scoreboard_20261228.json` completed events, rule validated 1,466/1,466 [r555 1,131 + r544 153 + r589 182]; 0 ticker overlap with round 589), 0 promotions — `gh010_ncaab_all_dBrier_vs_model` n=309 ΔBrier −0.007568 [−0.025273, +0.007644] (raw p 0.365765, Holm p 1.000, null; shadow Brier 0.134594 vs model 0.142162 vs ask 0.130210; ΔLL −0.023534 [−0.100012, +0.032805]), `fbq029_ncaab_all_dBrier_vs_model` n=309 ΔBrier −0.002278 [−0.014490, +0.007823] (raw p 0.686072, Holm p 1.000, null), `fbq188_pooled_p080_099_dBrier_vs_model` n=157 / 19 games ΔBrier −0.006191 [−0.023787, +0.008228] (raw p 0.470408, Holm p 1.000, null), pooled hit 0.611650 vs mean ask 0.611683 (mean model 0.644567, Brier model 0.142162 vs ask 0.130210, ROI ceil −0.023559 [−0.181266, +0.129145], continuous −0.015417), descriptive GH-010 by market moneyline +0.002794 / spread −0.013663 / total −0.002545, FBQ-191 descriptive kept 166 hit 0.548193 vs vetoed 143 hit 0.685315, 131/131 verification checks PASS, 309 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed single tracker-complement PT date settled before PREREG, 16/19 games shared with round 589, settlement from completed ESPN finals rather than the official tracker results (still `26DEC27`), tracker-selected alt-rung legs, and the shadow only narrows the gap to the Kalshi ask while still scoring worse than the ask and the served model is worse than the ask — a narrow calibration fact on a small fresh real-ask slice, not proof about executable edges; confidence: moderate)

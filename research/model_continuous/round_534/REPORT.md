# Round 534 report — post-Dec-18 real-Kalshi microstructure quote-shock follow/fade test + MR-80 low-minutes opposite-side NO check

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (2) — cross-sport hidden-lock / microstructure shocks on the settled **post-Dec-18 real-Kalshi** slice (`game_date_pt` 2026-12-19..2026-12-25; `quote_time_log` snapshots + `forward_tracker/results.jsonl`, read-only).
**Status:** PARTIAL — **1,103 exposed real-Kalshi ticker-side comparisons** (566 unique tickers: 537 quote-shock events + 38 MR-80 low-minutes NBA YES legs, 9 overlapping tickers); **0 newly scored prospective real-Kalshi comparisons, 0 held-out OOS, 0 promotions**.

## Strongest counterargument to this result (lead)

This is an **exposed diagnostic, not held-out OOS**. Every settled outcome used here was already settled before this round's rule was written, and the date slice (Dec 19/21/22/23/25) is the same already-exposed post-Dec-18 settlement universe that MR-60 and rounds 510/521/532 scored under *different* shadow-fix rules. The sample is small (537 first-event tickers / 102 games / 5 PT dates for Test A; only 38 legs / 17 games / 4 dates for Test B), so most confidence intervals are wide. Snapshot cadence is ~30 minutes, so true sub-hour sweeps are structurally invisible; entry at the first snapshot showing the move assumes the recorded ask is still available and is not a measured fill. The follow arm's loss is mostly the half-spread plus fee, not a deep finding. And the MR-80 NO-side check has an ROI CI spanning roughly ±70 pp: it cannot rule the opposite-side ask-trap edge in or out. The honest takeaway is narrow: **on this 5-date exposed real-Kalshi slice, neither fading nor following a ≥3¢ consecutive-snapshot quote shock shows a positive edge after taker fee, and the opposite side of the MR-80 low-minutes YES trap did not show a measurable edge either.**

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled yet and rescoring Dec 19–25 for the shadow-fix rules is forbidden by the 2026-12-22 HARD RULE.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_534/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## What was tried (pre-registered in [PREREG.md](PREREG.md) before any outcome metric)

Both tests use recorded real Kalshi quotes from `research/model_continuous/quote_time_log/log/snap_*.parquet` joined to `research/forward_tracker/results.jsonl` finalized yes/no settlements; taker fee is exact `ceil(0.07 * ask * (1 - ask) * 100) / 100` per $1-face contract from `engine/shadow_fixes.kalshi_taker_fee_ceil` (read-only, unchanged). ROI = sum(y − ask − fee) / sum(ask + fee). No model probability is used. All inputs read-only; no production file touched.

**Test A — consecutive-snapshot quote-shock follow/fade** (`sweep_follow_fade_post_dec18_2026`; planned 3 looks, ledger had 0 existing):
- Universe: settled quote tickers on `game_date_pt` 2026-12-19..2026-12-25 (8,152 settled quote tickers; Dec 19, 21, 22, 23, 25 PT have eligible events).
- Yes-side quotes: `pregame`, `ask_valid`, `0 < yes_bid < yes_ask < 1`, spread `<= 0.05`, `5 <= minutes_to_tip <= 1440`, consecutive snapshots `5 <= gap_min <= 180`; `mid_yes = (yes_bid+yes_ask)/2`.
- Event: the **first** consecutive-snapshot move per ticker with `|Δmid_yes| >= 0.03` (3¢ shock). Entry at that event snapshot's ask: FOLLOW buys the moved side (`up -> YES at yes_ask`; `down -> NO at no_ask = 1−yes_bid`); FADE buys the opposite side. Entry ask restricted to `[0.02, 0.98]`.
- 3 pre-registered looks (Holm across 3): `sweep_fade_all` (all events, FADE side), `sweep_follow_all` (all events, FOLLOW side), `sweep_fade_band35_70` (FADE entries with ask in `[0.35, 0.70]`).
- Result: **537 first events**, **102 games**, **5 dates** (NBA 401 events / 33 games / 4 dates; NCAAB 135 / 68 / 4; 1 other event).

**Test B — MR-80 low-minutes YES ask-trap opposite side** (`mr80_lowminutes_no_side_dec19_25_2026`; planned 1 look, ledger had 0 existing):
- Near-tip snapshot per ticker (same pre-declared rule as quote_time_log README: `minutes_to_tip` in `[5, 240]` closest to 30, ties later; valid ask, spread `<= 0.05`).
- Filter: NBA, `proj_minutes <= 18`, `yes_ask >= 0.75`; buy **NO at `no_ask = 1 − yes_bid`**.
- Result: **38 legs**, **17 games**, **4 dates** (Dec 21/22/23/25).

## Results (exposed, real Kalshi quotes vs settlement; 1,103 unique ticker-sides)

All numbers are round-534 metrics verified by `verify_round534.py` (**47/47 checks PASS**, `verification.json`). Positive ROI = profit; CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (seed 20261234; date-cluster CIs also computed, 5 dates may be unstable). Positive Δ is not used here; edges require ROI CI strictly above 0.

### Test A — pre-registered looks (3, Holm)

| Look | n | games | dates | hit | mean ask | hit − ask | ROI ceil [95% game CI] | date CI | raw p | Holm p |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| `sweep_fade_all` | 537 | 102 | 5 | 49.91% | 48.19% | +1.72 pp | **−0.03% [−9.61%, +9.79%]** | [−6.30%, +8.28%] | 0.996 | 1.000 |
| `sweep_follow_all` | 537 | 102 | 5 | 50.09% | 53.87% | −3.78 pp | **−9.88% [−18.58%, −1.38%]** | [−15.93%, −3.94%] | 0.0234 | 0.0701 |
| `sweep_fade_band35_70` | 168 | 67 | 5 | 58.93% | 56.93% | +1.99 pp | **−0.01% [−14.88%, +13.05%]** | [−9.55%, +17.38%] | 0.999 | 1.000 |

- **Fade** (all events) is exactly null: mean PnL per $1-face contract −0.013¢, ROI −0.03%, CI symmetric around zero.
- **Follow** loses −9.88% after fee (mean PnL −5.49¢ per contract); raw p 0.023 but Holm p 0.070, so it does not clear the pre-registered Holm gate at 0.05. The loss is mostly paying the wider moved-side ask (mean ask 53.87% vs hit 50.09%). It is a harmful-direction signal, not an edge.
- **Fade in the 35–70¢ band** is also null (ROI −0.01%, CI ±14 pp on n=168).
- No look shows a positive edge; nothing was promoted.

**Descriptive only (not registered; not used for verdict):**
- Threshold sensitivity (first event per ticker): 4¢ (n=282 / 57 games): fade ROI −1.27% [−12.56%, +9.65%], follow −8.84% [−18.15%, +1.41%], fade band n=102 +1.86% [−15.55%, +17.61%]. 5¢ (n=168 / 35 games): fade −6.22% [−18.72%, +4.30%], follow −4.52% [−13.59%, +7.68%], fade band n=63 −1.78% [−17.96%, +13.46%]. 8¢ (n=75 / 15 games): fade −24.75% [−51.01%, −5.36%] (p 0.037), follow +11.98% [−5.41%, +40.76%] (p 0.316), fade band n=34 −27.71% [−55.85%, −8.34%], follow band n=29 +26.30% [−4.66%, +70.45%]. This 8¢+ tick is small, post-hoc among a threshold grid, and its CI is very wide — a lead only, not an edge.
- Direction: up-sweeps (n=325 / 67 games): fade ROI +1.64% [−10.61%, +15.47%], follow −13.01% [−28.42%, +1.09%]. Down-sweeps (n=212 / 69 games): fade −3.61% [−19.30%, +13.33%], follow −6.28% [−16.78%, +3.55%].
- Sport: NBA (n=401 / 33 games / 4 dates) fade ROI +0.35% [−9.73%, +11.37%], follow −10.25% [−19.66%, −1.50%]; NCAAB (n=135 / 68 games / 4 dates) fade −1.34% [−20.93%, +18.50%], follow −8.57% [−26.63%, +9.21%]. Neither sport shows a fade edge.
- Per-date (fade hit vs mean ask): Dec 19 n=14 64.29% vs 44.93%; Dec 21 n=121 48.76% vs 43.17%; Dec 22 n=154 48.70% vs 51.75%; Dec 23 n=183 50.27% vs 47.72%; Dec 25 n=65 50.77% vs 51.12%. No consistent across-date fade edge.

### Test B — MR-80 low-minutes opposite-side NO (1 pre-registered look)

| Arm | n | games | dates | hit | mean ask | hit − ask | ROI ceil [95% game CI] | raw p |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| **Buy NO** (registered) | 38 | 17 | 4 | 21.05% (8/38) | 19.61% | +1.45 pp | **−1.11% [−70.94%, +76.50%]** | 0.976 |
| Buy YES (descriptive verification) | 38 | 17 | 4 | 78.95% (30/38) | 82.95% | −4.00 pp | −6.54% [−26.17%, +11.36%] | 0.492 |

- The NO side was priced approximately correctly on this slice (mean `no_ask` 19.61% vs realized NO 21.05%), and after fee it loses slightly (ROI −1.11%). The game-cluster CI is enormous (±70 pp) because n=38; it neither confirms nor refutes an opposite-side hidden-lock edge.
- Descriptive YES-side verification reproduces MR-80's direction (hit 78.95% vs ask 82.95%, hit−ask −4.00 pp) but is smaller than MR-80's published −8.58 pp on its broader Dec 10–25 panel (n=74), and n=38 here has a CI spanning zero (p 0.492).
- Descriptive 18–24 minute band (n=143 / 31 games / 4 dates): buy NO ROI −12.85% [−40.71%, +15.66%], buy YES ROI −3.16% [−9.65%, +3.10%] — no edge shown.
- Per-date NO hits: Dec 21 n=11 36.36% vs ask 18.64%; Dec 22 n=3 33.33% vs 20.67%; Dec 23 n=11 9.09% vs 19.36%; Dec 25 n=13 15.38% vs 20.38%. Mixed and tiny; do not fit or adopt a rule from this.

## Counts and verification

- **Exposed real-Kalshi comparisons: 1,103 unique ticker-sides** (566 unique tickers: 537 Test A event tickers × 2 sides + 38 Test B NO sides, 9 tickers overlap between tests; 1,114 with overlap counted twice). Per-look n: 537 / 537 / 168 / 38.
- **Newly scored prospective real-Kalshi comparisons: 0. Exposed real-Kalshi legs (registered looks): 1,103 sides / 566 tickers. Qualifying November 29 held-out OOS: 0. New clock snapshots in 0 games: 0. Timed live-ask comparisons: 0. Unpriced prospective clock scores: 0. Promotions: 0.**
- `verify_round534.py`: **47/47 checks PASS** — raw results reload (31,141 finalized yes/no), event counts (537 tickers / 102 games / 5 dates), every event ≥3¢ and inside the 5–1,440 minute window, quote/fee/ROI/CI/p recomputation from event CSV (exact match), Holm recomputation, Test B filters/near-tip rule/counts/ROI/CI/p, exposed-count arithmetic, 4 ledger rows match, and event/Test B quotes match raw snapshot rows.
- 4 looks registered in `research/model_continuous/LOOK_LEDGER.jsonl` under two new sample ids (`sweep_follow_fade_post_dec18_2026` 3 looks; `mr80_lowminutes_no_side_dec19_25_2026` 1 look). The 3-look family is now closed; do not re-run this rule on these outcomes.
- **Nothing was promoted; production, `engine/shadow_fixes.py`, `engine/alt_ladder.py`, `scripts/`, blends, floors and models are unchanged.** No new idea was applied to production.

## What to do next

1. **Do not rescore this Dec 19–25 quote-shock family** (3 looks used; exposed outcomes). Treat it as closed. If a sweep rule is revisited, pre-register it on fresh post-Dec-26 settled dates with one event per game (or game-clustered design) and require pre-tip frozen quotes before outcomes.
2. **8¢+ momentum descriptive lead only:** the point estimate was +11.98% ROI (n=75 / 15 games, game-cluster CI [−5.41%, +40.76%], Holm-uncorrected p=0.316) while 8¢+ fade was −24.75% [−51.01%, −5.36%]. Do not promote or trade it from this slice; it needs a fresh pre-registered prospective sample with ≥5 dates and enough events to separate momentum from spread/fee noise.
3. **MR-80 NO-side needs more legs:** 38 legs is too small (CI ±70 pp). A later test should wait for a larger post-Dec-26 prospective slice (≥100 low-minutes high-ask NBA legs) and pre-register the rule before those tips; do not add a `proj_minutes <= 18` NO rule from this round.
4. **Prospective post-Dec-23 real-ask shadow validation remains blocked** until `results.jsonl` has newly settled Dec 26+ dates; round 532 already scored Dec 25 PT. Check again next round for a multi-date post-Dec-25 settled increment.
5. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

Files: [PREREG.md](PREREG.md), [score_round534.py](score_round534.py), [result.json](result.json), [events_testA.csv](events_testA.csv), [legs_testB.csv](legs_testB.csv), [verify_round534.py](verify_round534.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `sweep_follow_fade_post_dec18_2026` (3 looks, round 534) and `mr80_lowminutes_no_side_dec19_25_2026` (1 look, round 534).

VERDICT_SUMMARY: PARTIAL with 1,103 exposed real-Kalshi ticker-sides scored on the settled post-Dec-18 (Dec 19/21/22/23/25, 2026 PT) quote_time_log slice and 0 promotions — 537 first ≥3¢ consecutive-snapshot quote-shock events (102 games, 5 dates) show fade-all ROI −0.03% [95% game CI −9.61%, +9.79%] (Holm p 1.000) and fade-35–70-band n=168 ROI −0.01% [−14.88%, +13.05%] (Holm p 1.000), follow-all ROI −9.88% [−18.58%, −1.38%] (raw p 0.0234, Holm p 0.0701), plus 38 MR-80 NBA proj_minutes≤18 yes_ask≥0.75 opposite-side NO legs (17 games, 4 dates) hit 21.05% vs mean no_ask 19.61% and ROI −1.11% [−70.94%, +76.50%] (p 0.976; descriptive YES side hit 78.95% vs ask 82.95%), 47/47 verification checks PASS, 0 newly scored prospective real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high (in the counts, arithmetic and null result for this exposed slice; low in any general claim beyond these 5 dates and 537 events)

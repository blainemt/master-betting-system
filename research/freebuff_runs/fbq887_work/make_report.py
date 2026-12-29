#!/usr/bin/env python3
"""Render FBQ-887 markdown report from the compact JSON metrics."""
import json
import pandas as pd

FR = "/workspace/master-betting/research/freebuff_runs"
J = json.load(open(f"{FR}/fbq887_env_nhl_goalie_confirmation_ask_drift.json"))
D = J["data_verification"]


def fmt_ci(x):
    if isinstance(x, (list, tuple)) and len(x) == 2:
        return f"[{x[0]:.2f}, {x[1]:.2f}]"
    return ""


# test cell table
cells = pd.DataFrame(J["roi_test_cells"])
rows = []
for _, r in cells.iterrows():
    plc = ""
    if pd.notna(r.get("delta_net_c", None)):
        plc = f"{r['delta_net_c']:+.2f}¢ (p={r['delta_p']:.3f})"
    rows.append(
        f"| {r['universe']} | {r['class']} | {int(r['n'])} | {int(r['dates'])} | {r['hit_pct']:.2f} | "
        f"{r['mean_ask_c']:.2f} | {r['edge_c']:+.2f} | {r['net_c']:+.2f} | {r['roi_pct']:+.2f} | "
        f"{r['p']:.3f} | {r['bh_q']:.3f} | {r['holm_p']:.3f} | {fmt_ci(r['ci_game_roi_pct'])} | "
        f"{fmt_ci(r['ci_date_roi_pct'])} | {plc} |")
roi_table = "\n".join(rows)

close = pd.DataFrame(J["close_comparator_cells"])
crows = []
for _, r in close.iterrows():
    crows.append(f"| {r['universe']} | {r['class']} | {int(r['n'])} | {int(r['dates'])} | {r['hit_pct']:.2f} | "
                 f"{r['mean_ask_c']:.2f} | {r['edge_c']:+.2f} | {r['net_c']:+.2f} | {r['roi_pct']:+.2f} | {r['p']:.3f} |")
close_table = "\n".join(crows)

dr = pd.DataFrame(J["drift_main_by_class"])
drows = []
for _, r in dr[(dr["split"] == "test") & (dr["metric"] == "d_mc_ymid")].iterrows():
    drows.append(f"| {r['class_label']} | {int(r['n'])} | {int(r['dates'])} | {r['mean_c']:+.2f} | {r['t']:.2f} | "
                 f"{r['p']:.3f} | {fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} |")
drift_table = "\n".join(drows)

dall = pd.DataFrame(J["drift_main_by_class"])
dallrows = []
for _, r in dall[(dall["split"] == "all") & (dall["metric"] == "d_mc_ymid")].iterrows():
    dallrows.append(f"| {r['class_label']} | {int(r['n'])} | {int(r['dates'])} | {r['mean_c']:+.2f} | {r['t']:.2f} | {r['p']:.3f} |")
drift_all_table = "\n".join(dallrows)

tail = pd.DataFrame(J["drift_tail_by_class"])
trows = []
for _, r in tail[(tail["split"] == "test") & (tail["metric"] == "d_mc_no") & (tail["class_label"].isin(["all", "b0", "b1p", "notn1_ge1", "b2b_1"]))].iterrows():
    trows.append(f"| {r['class_label']} | {int(r['n'])} | {int(r['dates'])} | {r['mean_c']:+.2f} | {r['t']:.2f} | {r['p']:.4f} | "
                 f"{fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} |")
tail_table = "\n".join(trows)

mod = pd.DataFrame(J["model_main_rows"])
mrows = []
for _, r in mod.iterrows():
    mrows.append(f"| {r['model']} | {int(r['n'])} | {r['brier']:.5f} | {r['logloss']:.5f} |")
model_table = "\n".join(mrows)
modall = pd.DataFrame(J["model_all_rungs"])
marows = []
for _, r in modall.iterrows():
    marows.append(f"| {r['model']} | {int(r['n'])} | {r['brier']:.5f} | {r['logloss']:.5f} |")
model_all_table = "\n".join(marows)

sw = pd.DataFrame(J["historical_wf_sweep"])
srows = []
for _, r in sw.iterrows():
    note = r.get("note", "") or ""
    def f3(v):
        return "" if pd.isna(v) else f"{v:.3f}"
    srows.append(f"| {r['feature']} | {int(r['n'])} | {r['brier']:.5f} | {r['logloss']:.5f} | {r['brier_delta_vs_base']:+.5f} | "
                 f"{f3(r['p'])} | {f3(r['bh_q'])} | {f3(r['holm_p'])} | {note} |")
sweep_table = "\n".join(srows)

hm = {r["model"]: r for r in J["historical_market_comparison"]}
hm_txt = ", ".join([f"{k}: Brier {v['brier']:.5f} / logloss {v['logloss']:.5f} (n={v['n']})" for k, v in hm.items()])

dec = J["dec_book_open_close"]
sharp = J["sharp_early_close"]
f3 = D["f3"]
hist_desc = J["historical_desc_by_season"]

md = f"""**VERDICT: NO EDGE** (research only; no deployable rule nominated).

# FBQ-887: NHL Kalshi totals ask drift around starting-goalie confirmation

**Run date:** 2026-12-28. **Scope:** research only. No orders, RFQs, API calls, live edits, protected DB writes, or commits/pushes. All new files are in `research/freebuff_runs/`.

## 0. Bottom line

1. **Kill the hypothesis that pre-confirmation asks on NHL totals are biased when a backup starts.** The strongest counterargument wins: the market already carries the goalie information before the 10:00 ET cutoff, and the pre-confirmation-to-close move is tiny and **not different for backup vs No.1 starter games**.
   - Main-rung **test split** pre-confirmation→close mid drift: **all +0.11¢** (t=0.55, p=0.58; game-cluster 95% CI [-0.28, +0.48]¢, date-cluster [-0.06, +0.30]¢); clean **+0.07¢** (n=62) vs ≥1 backup **+0.48¢** (n=20). Difference **+0.12¢** (t=0.22, p=0.82).
   - Full sample (20 dates, 147 main-rung events): **+0.06¢** overall; clean **+0.03¢** vs ≥1 backup **+0.04¢**; difference **+0.11¢** (p=0.77).
   - Tail NO legs in test: NO ask tightened **−0.48¢** from pre-confirmation to close (t=−3.43, p=0.0006), but **identically in clean and backup games** (−0.48¢ vs −0.48¢; difference 0.00¢, p=0.998). This is a broad time effect, not goalie-news drift.
2. **Fee-adjusted ROI of pre-confirmation entry at real asks is not positive after the gate.** Across 28 test cells in 4 universes × 7 classes, **0 cells pass**. The only positive cells either have tiny n (dual-backup n=3, degenerate zero-variance p) or CIs that cross zero and fail dates/BH/Holm (best non-degenerate: TAIL_NO notn1_ge1 / btg1p **+4.32% ROI**, n=113, 12 dates, p=0.22, BH q=0.985, Holm 1.0, game ROI CI [-2.71, +9.79]%, date CI [-2.26, +9.95]%; TAIL_NO ≥1 backup **+4.64%**, n=44, p=0.285).
   - The test split has only **13 ET dates (12 with a pre-confirmation main quote)**, below the required 15 ET dates, so EDGE is impossible there on sample-size grounds alone.
   - Price-matched placebo: every conditioned cell has a same-price complement comparison in the JSON. The largest placebo deltas (e.g., TAIL_NO notn1 −5.52¢ placebo net vs cell +4.32% ROI, delta +9.18¢, p=0.006) still fail the cell's own cluster CI, BH/Holm, and the 15-date floor.
3. **No model beats the market baselines on Brier / log-loss.** On test main rungs (n=67 with both market baselines): **B1_market_close** Brier **0.24043** / logloss 0.67395; **Kalshi close mid** 0.24116 / 0.67547; **morning Kalshi mid** 0.24501 / 0.68318; best pre-specified model variant (`p_model_mkt`, morning mid only) 0.24865 / 0.69063; full goalie+box model `p_model_full` 0.26570 / 0.72643. Every model variant is **worse** than both B1_market_close and Kalshi close mid. On all test rungs (n=746): model 0.13355 vs morning mid 0.12876 and close mid 0.12841.
4. **Historical seasons agree.** Goalie-config WF test folds (2025-26 train 2024-25; 2026-27 train 2024-25+2025-26; n=1,915; no Nov 28-29 2026 rows) give base model Brier **0.24906** vs closing sportsbook consensus 6.5 **0.24468** (n=1,867). None of 10 new candidate variables improves OOS Brier; the combined new-feature model is **worse** by +0.00142 (p=0.011 worse; BH q=0.154, Holm 0.154). Backup total-goal effect is inconsistent by season (2024-25 +0.13 goals, 2025-26 −0.03, 2026-27 partial +0.23).
5. **Data limits:** the historical odds analog requested via `data/odds_hist.db` is **INCONCLUSIVE** for totals because that DB contains only NHL `player_points` (23,032 rows) and `player_shots_on_goal` (41,796 rows), **0 totals rows**. F3 totals is **INCONCLUSIVE** because `results.jsonl` has 0 `KXNHLTOTAL` joins (only `KXNHLPTS`), although the global 15+ date / 23k+ leg audit passes (72,108 tickers, 25 settled dates, 34,194 joined results). Primary outcomes therefore come from `nhl_games` / box scores (0 total mismatches vs Dec box).
6. **Confidence:** moderate. Direction is consistent across metrics and splits, but the test panel is small (13 ET dates, 12 with morning quotes; 24 test events with ≥1 backup; 3 dual-backup). The Kalshi recorder has an overnight gap (no quotes ~05:40Z–16:00Z), so the "10:00 ET" pre-confirmation quote is the last quote before 10:00 ET, at **00:00–01:00 ET** (median 1,105.6 minutes to tip; 125 observations at 00 ET, 12 at 01 ET, 10 at 23 ET). It is still pre-confirmation; DailyFaceoff confirmations update mostly 10–13 ET (56/76 updates).
7. **Why it missed and next branches:** (a) goalie-role information is already in the opening/ overnight price and the residual pre-confirmation movement is noise or a broad time effect; (b) true confirmation-status labels (`sc_sides`: 51 CONFIRMED / 19 LIKELY / 6 UNCONFIRMED on 5 dates) and backup-start counts are too thin in 21 days. Next branch 1: forward paper test on a ≥15 ET-date, ≥50-bet pre-registered panel with a pre-10:00 ET predictor of the backup starter (schedule/rest/prior-start share) and fixed timestamp sampling. Next branch 2: extend the event study to team totals/spreads or a state-conditional shot-quality (xG/PBP) total model that also prices the probability the starter is confirmed, evaluated against B1_market_close with real asks and maker-sim only if a maker claim is made.

## 1. Data verification and guardrails

| Input | Verified content |
|---|---|
| `research/runpod_gpu/batch19_build/data/nhl_games.parquet` | 4,547 games, 2023-10-10..2026-12-26. `date` is the ET slate date (100% match to `America/New_York` on the 493 rows with `start_utc`). 2026-12-27 games added from Dec raw box (7 games). |
| `nhl_box_player_games.parquet` | 17,712 rows, 492 games, 2026-10-16..2026-12-26. Positions are only D/C/R/L: **0 goalie rows**, so starting-goalie ID comes from CLA-060 `goalie_games.jsonl` (`gs==1`, 6,448 starter rows, 2024-10-04..2026-12-22) plus `box_dec.pkl` (171 games, Dec 3–27, goalie pid/SA/GA) and matches CLA-110 `gm.jsonl` starter IDs 306/306 where overlap. |
| `kalshi_pregame_snapshots.parquet` + `quote_time_log` Dec 27 | 1,359 `KXNHLTOTAL` rungs, 151 events, 21 ET dates (2026-12-03..2026-12-27). Train 2026-12-03..2026-12-10 (8 dates, 62 events); test 2026-12-11..2026-12-27 (13 dates, 89 events); disjoint dates/games. Test events: 65 clean / 21 one backup / 3 dual backup; morning-quote test main rungs: 62 / 20 / 3 (85 events over 12 dates; Dec 21 has no morning snapshot). Quote timing audit in JSON. |
| Master rebuilt chronologically | 3,242 games with starter features (seasons 2024:1,312; 2025:1,312; 2026:618). Goalie starts exist only from 2024-25 onward; 2023-24 has no `goalie_games` rows. Starts are classified starter vs backup by season share (`share_max <0.5` and ≥5 team games prior). |
| `data/odds_hist.db` (URI `mode=ro`, `PRAGMA query_only=ON`) | 2,633 NHL events, 2023-10-10..2026-10-21; markets only `player_points` (23,032), `player_shots_on_goal` (41,796); **0 NHL total rows** → historical totals open/close via odds_hist is **INCONCLUSIVE**. |
| Historical market substitute | `sharp_event_odds.parquet` (NHL totals 223,887 rows; close ≤0.5h covers 3,316 events 2024–2026; early ≥12h covers only 74 Dec-2026 events) and `book_game_snapshots_dec.parquet` (NHL totals 82,940 rows, 171 events, 26 books; open ≥12h 166 events). Consensus p_over is book-level de-vigged Over/(Over+Under) then averaged; closing 6.5 matched 3,131/3,227 games. |
| F3 (`quote_time_log` + `results.jsonl`, Dec 2026) | Settled ≤2026-12-27: all-sport 72,108 tickers, 25 dates, 34,194 joined results (global 15+ date / 23k+ leg audit passes); NHL 9,158 tickers / 23 dates / 2,610 joined results (all `KXNHLPTS`); **KXNHLTOTAL 1,359 tickers / 21 dates / 0 joined results → F3 totals INCONCLUSIVE** (outcomes from `nhl_games`, 0 total mismatches vs Dec box). |
| Confirmation timing (CLA-060 `sc_sides`, `dfo_pages`) | 76 sides on 5 dates: 51 CONFIRMED, 19 LIKELY, 6 UNCONFIRMED; update hour ET: 10 (16), 11 (18), 12 (13), 13 (9), 14 (4), 15 (1), 16 (2), 17 (6), 07 (1). Pre-10:00 ET snapshot precedes most announcements. |

**Guardrails applied:** real Kalshi bids/asks only; no `translated_main_fair`, no `fs_parlay_legs`, no synthetic zero-vig rows. Exact taker fee `ceil(0.07*p*(1-p)*100)/100` per contract (same as `frozen_evaluator.kalshi_fee`), spread ≤0.05 at entry, valid ask 0.01–0.99; DNP is not applicable to game totals. All UTC timestamps converted to `America/New_York` ET `et_date` before joins (Kalshi game start/ticker date, box `start`, PBP/CLAUDE dates); no raw UTC `[:10]` slicing for ET joins. No Nov 28-29 2026 rows used in fitting or evaluation; historical WF is season-by-season expanding (train seasons strictly < test season); Dec Kalshi uses train 12-03..12-10 and expanding test 12-11..12-27. 95% CIs are 600-draw cluster-bootstrap percentile intervals by game and by ET date with fixed seed 887; reported SE is the larger of game/date cluster SE; BH and Holm computed across all 28 test ROI cells (and separately across the feature sweep). **No maker-priced ROI/EDGE claim is made**, so `maker_fill_simulator.py` was not needed. SQLite was opened read-only only on `odds_hist.db`; no recorders/live processes/API calls.

## 2. Pre-confirmation → close ask drift by starter/backup class

**Main rung, test split (2026-12-11..12-27), YES mid in cents (`d_mc_ymid` = close mid − pre-confirmation mid):**

| Class | n | ET dates | Mean drift¢ | t | p | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---|---|
{drift_table}

Difference ≥1 backup minus clean on main mid: **+0.12¢** test (t=0.22, p=0.82); **+0.11¢** all-sample (t=0.30, p=0.77). All-sample main mid levels: mean pre-confirmation mid 0.500, close mid 0.500 (test all 0.50→0.50).

**Tail NO legs (pre-confirmation NO ask 0.80–0.96), test split, NO ask change `d_mc_no`:**

| Class | n | ET dates | Mean drift¢ | t | p | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---|---|
{tail_table}

The tail NO tightening is identical in clean and backup games (difference 0.00¢, p=0.998; all-sample −0.11¢, p=0.54). The first post-10:00 ET snapshot (11:00 ET) and close show the same pattern: test main `d_ma_ymid` clean −0.02¢ vs backup +0.24¢, `d_ac_ymid` clean +0.09¢ vs backup +0.05¢; no class-conditional confirmation jump.

## 3. Fee-adjusted pre-confirmation entry ROI (test split, real asks)

`net¢ = 100·(win − ask − fee)`; `ROI% = mean net / mean cost`; `edge¢ = 100·(hit − ask)`. All classes: `all`, `b0` (both starters clear No.1 by share), `b1p` (≥1 backup), `b2` (dual backup), `notn1_ge1` (≥1 non-prior-No.1), `btg1p` (share by team-games), `b2b_1` (ex-ante schedule proxy). Placebo Δ is cell minus same-price complement pool (|Δask|≤0.02, widened to 0.05 if needed), with cluster delta p.

| Universe | Class | n | Dates | Hit% | Ask¢ | Edge¢ | Net¢ | ROI% | p | BH q | Holm | Game ROI CI | Date ROI CI | Placebo Δnet¢ (Δp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
{roi_table}

- **No test cell passes the gate**: `pass_cells = 0`. The only BH/Holm-small cells are the dual-backup n=3 cells (MAIN_OVER 3/3, MAIN_UNDER 0/3), which are degenerate zero-variance tiny cells and fail n≥50 and dates≥15.
- Largest non-degenerate positive cells: TAIL_NO notn1_ge1 / btg1p (+4.32% ROI, n=113, 12 dates, p=0.222, CI lower bounds −2.71% / −2.26%), TAIL_NO b1p (+4.64%, n=44, p=0.285, CI crosses zero). None meets n≥50 AND ≥15 dates AND positive clustered CI AND BH/Holm.
- **Close-entry comparator** (test): MAIN_OVER all −3.78% (n=89, 13 dates), MAIN_OVER b0 −6.04%, MAIN_UNDER all −8.76%, TAIL_NO all +2.04% (n=157, 12 dates, p=0.61), TAIL_NO b0 +0.82%. Pre-confirmation entry is not better than close entry; both are within noise of zero.

**Close comparator detail:**

| Universe | Class | n | Dates | Hit% | Ask¢ | Edge¢ | Net¢ | ROI% | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
{close_table}

## 4. Model vs market baselines (test split, expanding walk-forward)

| Model (main rungs, n=67) | n | Brier | Log loss |
|---|---:|---:|---:|
{model_table}

| Model (all rungs, n=746) | n | Brier | Log loss |
|---|---:|---:|---:|
{model_all_table}

None of `p_model_full`, `p_model_mkt`, `p_model_mkt_backup`, `p_model_mkt_goalie` beats `B1_market_close` or `kalshi_close_mid` on Brier or log-loss. Brier delta `p_model_full − B1_market_close` = +0.02528 (t=1.92, p=0.055; game CI [−0.00081, +0.05346], date [0.00112, 0.04906]); vs close mid +0.02454 (t=1.98, p=0.047). The market-only morning model is closest but still loses (+0.00823 vs B1, p=0.46).

## 5. Historical seasons WF and new candidate features

Fold design: goalie starter data starts 2024-25, so train 2024-25 → test 2025-26 and train 2024-25+2025-26 → test 2026-27 (games through 2026-12-27; Nov 28-29 2026 excluded from fitting/evaluation). Eval n=1,915 over-6.5 outcomes; 2023-24 has no goalie starts so serves only as baseline context.

**New candidate variables invented and WF-tested (from PBP/box/goalie tables):** `min_goalie_rest` (minimum starter rest days), `max_workload3` (max starter mean SA last 3 starts), `goalie_b2b_count`, `max_q_delta_n1` (starter save-rate decline vs prior No.1), `pbp_att_share10` (PBP 10-game shot-attempt share), `pbp_p3_goal_share10` (PBP 10-game 3rd-period goal share), `pbp_close_goal_share10` (PBP 10-game tied/1-goal goal share), `pbp_hit_rate10` (PBP 10-game hits/game), `box_sog_share5` and `box_top6_toi5` (box player 5-game SOG share / top-6 forward TOI share; available only from 2026-10, so not identifiable in 2025/2026 WF folds). Reused candidates: `n_backup_tg`, `n_notn1`, `a_q`, `h_q`, `shots5_sum`.

| Feature (added to base WF model) | n | Brier | Log loss | ΔBrier vs base | p | BH q | Holm | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---|
{sweep_table}

Base WF model Brier 0.24906 / logloss 0.69179; combined new-feature model worsens to 0.25048 / 0.69486 (+0.00142, p=0.011 **worse**; BH 0.154, Holm 0.154). Market comparison (n=1,867): {hm_txt}. Backup total effect by season: 2024-25 mean total 5.974 clean vs 6.100 backup, over6.5 39.95% vs 40.33%; 2025-26 6.172 vs 6.145, 43.80% vs 42.73%; 2026-27 partial 6.249 vs 6.475, 45.58% vs 52.54% — inconsistent sign.

## 6. Market open/close and F3 audit

- `odds_hist.db` has **0 NHL totals rows** → requested historical open/close analog is **INCONCLUSIVE**; no historical total lines were taken from it.
- Dec 2026 `book_game_snapshots_dec` consensus main line open (≥12h) → close (≤0.5h): **166 matched events**. Mean line change: clean −0.043 goals, ≥1 backup −0.071, dual backup +0.286; consensus P(over) change: clean +0.0026, ≥1 backup +0.0129, dual backup −0.0253. Tiny and not monotonic by backup status.
- `sharp_event_odds` early vs close (only 74 Dec-2026 events with ≥12h snapshot): line change clean −0.056, ≥1 backup 0.000; P(over) +0.0041 vs +0.0120. Small sample; consistent with no reliable class-conditional drift.
- F3 global: 72,108 all-sport tickers over 25 settled dates and 34,194 results joins passes the 15-date / 23k-leg global audit. NHL totals: 1,359 tickers, 21 dates, **0 results.jsonl joins** → **F3 totals INCONCLUSIVE**; primary Kalshi outcomes use `nhl_games` scores (0 mismatches vs Dec box).

## 7. Caveats

1. Test split has 13 ET dates (12 with pre-confirmation main quotes), below the 15-date EDGE requirement; backup-labelled events are few (21 one-backup + 3 dual-backup test events; 20 + 3 morning-main).
2. Kalshi recorder gap 05:40Z–16:00Z means the pre-10:00 ET quote is an overnight quote (~00:00–01:00 ET), not exactly 10:00 ET; first post-10am quote is 11:00 ET. Dec 21 has no morning quote; Dec 14/19/20 have no post-10am snapshot.
3. `nhl_box_player_games.parquet` has no goalie rows; goalie starts come from CLA-060 `goalie_games.jsonl` + Dec raw box, cross-checked 306/306 vs CLA-110. 2023-24 lacks goalie rows.
4. Real-vig B1 coverage at rung level is 185/1,359 (132/151 main) because sportsbook points are mostly half-points 3.5–8.5 while Kalshi lists 1.5–10.5; main-rung model comparison uses the 67 test main events with all baselines, all-rung comparison uses Kalshi morning/close mid.
5. No maker claim; if a future branch wants maker ROI it must run `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded).
6. Dates 2026-12-28/29 in quote_time_log are unsettled and excluded; no holdout beyond 2026-12-27 was opened.

## 8. Files written (all under `research/freebuff_runs/`)

- `fbq887_env_nhl_goalie_confirmation_ask_drift.md` (this report; target was not git-tracked)
- `fbq887_env_nhl_goalie_confirmation_ask_drift.json` (compact metrics, all cell ledgers)
- `fbq887_env_nhl_goalie_confirmation_ask_drift.py` (self-contained analysis script)
- `fbq887_work/` (intermediate pickles/log; no raw prediction dumps; no `*_preds.csv` because verdict is NO EDGE)
"""

out = f"{FR}/fbq887_env_nhl_goalie_confirmation_ask_drift.md"
open(out, "w").write(md)
print("wrote", out, len(md))

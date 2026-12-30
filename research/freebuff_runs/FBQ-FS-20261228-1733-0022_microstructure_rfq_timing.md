# FBQ-FS-20261228-1733-0022 — microstructure_rfq_timing walk-forward (ALL)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline). EDGE=False.**
**Generated:** 2026-12-28  |  **Seed:** 20261228  |  **Bootstrap B:** 1500 (maker sim 1000)  |  **Primary new variants:** F1–F6 (6 variants; fbq886 previously tested A–E, also no edge)

Scope: hypothesis family `microstructure_rfq_timing` (prior work fbq886 tested variants A–E with no certified edge; 77 untested audit rows at family intake). Focus sport: ALL. New variants F1–F6 proposed and tested walk-forward; near-miss lines and their inverse side checked explicitly (F5). Research only: no bets/orders/trading APIs, no live model edits (game_model.py, picks.py untouched), no SQLite opened (read-only `data/odds_hist.db` allowed but not used), no credential reads, no git commit/push. All new files under `research/freebuff_runs/`. Fitting uses only data dated <= 2026-12-26. Every tested variant is counted in the multiple-testing ledger below.

## 1. Bottom line

- **No microstructure RFQ-timing variant is a demonstrable edge.** Six new walk-forward variants (F1–F6) were tested across 61 formal cells (78 ledger rows including diagnostics). **0 certified edges.** One nominal cell passes BH+Holm (F1 NHL bid 80–95c maker ROI +13.35%, q_BH = 0.033, Holm p = 0.033) but rests on n_fill = 9 (< 30 fill minimum), has no placebo confirmation, and is contradicted by adjacent cells → small-sample noise, not an edge.
- **Maker fill-conditional adverse selection is priced in (F1, CoS-064):** across sports, limits and ask bands, maker roi_fill_ceil is negative or insignificant once adequately powered (n_fill >= 30); edge_cents_fill <= 0 everywhere except tiny cells. E[y | fill] − E[y] is small (±6pp max) and unstable. No maker-priced ROI/EDGE claim is made.
- **Pretip crossing is unobservable at snapshot granularity (F2):** the snapshot-stream future min ask never crosses the resting bid (0 events); the shadow cache's pretip-min-ask proxy crosses in 12.6% of rows, exactly matching the fill labels by construction. No timing edge can be estimated from the stream.
- **No time-to-tip timing signal (F3):** fill rate varies erratically by mtt bucket (NBA ALL: 11.8% <30m vs 21.7% 30–60m, thin late buckets) with no monotonic pattern and no hit-among-fills decay near tip.
- **Real Kalshi asks are well calibrated (F4):** pooled walk-forward OOS (NBA props, 3 expanding folds, test dates 2026-12-06..12-16): realized hit 82.08% vs mean ask 83.57% (gap −1.48pp, p_gap = 0.003 vs 0 but no band significant); bet-all post-fee ROI −3.26% (CI [−4.44%, −2.04%]) — vig eats the edge, as expected; no band shows positive calibrated edge.
- **Near-miss lines and inverse side show nothing (F5):** near-miss YES hit 81.52% vs main YES 81.55% (diff −0.03pp, p = 0.98); near-miss NO hit 82.50% vs main NO 82.20% (diff +0.30pp, p = 0.81). All near-miss/inverse real-ask ROIs are negative (−1.2% to −4.0%, CIs span or lie below zero). The inverse (NO) side does not rescue the family.
- **No repeat-quote adverse selection (F6):** fill rate first vs repeat quote: NBA 12.50% vs 12.22% (p = 0.93), NCAAB 11.56% vs 12.69% (p = 0.40), NHL 15.15% vs 17.47% (p = 0.62).

## 2. Hypothesis and new variants

fbq886 previously tested variants A–E (time-window fill rates, spread gate, inventory L, Dec-2026 ask-band hit walk-forward, near-miss/inverse) with no certified edge. F1–F6 are new:

| Variant | Definition | Data |
|---|---|---|
| **F1** maker_fill_adverse_selection | Fill-conditional maker adverse selection per CoS-064: passive limit at bid / bid+1c (capped at ask−1c), fill = future min ask <= L, E[y|fill] vs E[y], roi_fill_ceil at maker rate 0.0175 (exact Kalshi ceil fee), clustered bootstrap by game and date, by sport x limit x ask band (35–65 / 65–80 / 80–95 / ALL 35–95). | shadow_sim.parquet |
| **F2** pretip_crossing | Crossing-signature consistency: sim-convention crossing events vs fill events; snapshot-stream recomputed future-min-ask crossing (0 events → stream too coarse); stream near-cross (min ask within 2c above bid, not crossing) fill/hit contrast by side. | shadow_sim.parquet |
| **F3** mtt_ask_grid | Fill rate and hit among fills by minutes_to_tip bucket (<30 / 30–60 / 60–180 / >180 min) x ask band; trend and level contrasts. | shadow_sim.parquet |
| **F4** real_ask_walkforward | Dec-2026 real-Kalshi-ask calibration and bet-all ROI by ask band on NBA player props; 3 expanding walk-forward OOS folds (test 12–06..12–08, 12–09..12–12, 12–13..12–16), all test dates <= 2026-12-26. | fbq030_rows_dec2026.parquet |
| **F5** near_miss_inverse | Near-miss = ladder rung adjacent to the modal line per (date, market); inverse side = opposite side at the same line. Hit rates and real-ask ROI for main vs near-miss, yes vs no/inverse, plus paired near-minus-main hit contrasts. | fbq030_rows_dec2026.parquet |
| **F6** repeat_quote_sequence | Within (gid, side), quote sequence position by entry_ts: fill rate and hit among fills, first vs repeat quote, by sport. | shadow_sim.parquet |

Every variant, dataset, group, subset, metric and baseline is counted in `FBQ-FS-20261228-1733-0022_multiple_testing_ledger.csv` (78 rows; 61 formal) and in `FBQ-FS-20261228-1733-0022_variant_summary.csv`.

## 3. Data provenance, guardrails and coverage

- **shadow_sim.parquet** (`fbq404_work/`): 9,989 shadow quote rows, 10 ET slate dates 2026-12-08..2026-12-21; sports NBA 5,536 / NCAAB 3,889 / NHL 564; sides yes 4,990 / no 4,999; empirical fill rate fill_at_L = 12.6%, fill_at_L_plus_1c = 66.9%; overall hit 50.6%, hit among fills 52.7%.
- **fbq030_rows_dec2026.parquet**: 7,146 real-Kalshi NBA prop rows (markets points/rebounds/assists/threes), 13 ET dates 2026-12-01..2026-12-16; ask 0.39–0.99, taker fee $0.01–0.02 per contract, realized hit 82.0%.
- **Cutoff:** all fitting and evaluation use dates <= 2026-12-26; both panels pre-filtered to the cutoff. F3 walk-forward test windows (12-06..12-16) are strictly inside the cutoff; no Dec 27+ data touched.
- **ET dates:** slate dates are native America/New_York date strings in both panels; no raw UTC `[:10]` slicing on any box-score JSON (none used).
- **No SQLite:** only derived parquet files read; `data/master.db`, `data/pm.db`, `data/snapshots.db` and any -wal/-shm never opened; `data/odds_hist.db` (the sole approved read-only DB) not needed for this family and not opened.
- **Frozen evaluator:** canonical Kalshi fee schedule (taker 0.07, maker 0.0175 exact ceil, `ceil(rate*C*P*(1-P)*100)/100`); four variant-level rows appended to `experiment_log.jsonl` (study_id `FBQ-FS-20261228-1733-0022`, family `microstructure_rfq_timing`, status discard).

### Leakage / validity checks

- Max panel date 2026-12-21 <= cutoff 2026-12-26; no train/test contamination because all inference is within-panel descriptive/cell statistics with fixed bootstrap seeds; F4 walk-forward folds verified chronological by construction (expanding train, strictly later test windows, no shared dates across folds).
- No same-game/current outcome enters any feature; line roles (main vs near-miss) set from pregame modal lines only, never outcomes.
- F1 maker sim uses strictly pretip info: limit from bid/ask at entry, fill from future min ask <= L, outcome from settlement.
- No `translated_main_fair` / zero-vig synthetic rows loaded anywhere; no taker/maker ROI or EDGE claimed from synthetic prices.
- No model code edited; no live processes touched; no bets placed.

## 4. Out-of-sample results

### 4a. F1 — maker fill-conditional adverse selection (CoS-064), maker rate 0.0175

Headline bid-limit cells (ALL 35–95c band), roi_fill_ceil with game-clustered bootstrap CI:

| sport | n | n_fill | fill_rate | y_fill | y_all | adverse_vs_all (pp) | roi_fill_ceil | CI (gid) | p (gid) | q_BH | formal |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| NBA | 2,898 | 433 | 14.9% | 72.5% | 78.7% | −6.2 | −2.93% | [−8.43%, +1.85%] | 0.871 | 1.000 | yes |
| NCAAB | 2,384 | 380 | 15.9% | 61.6% | 64.0% | −2.4 | +5.11% | [−5.19%, +14.68%] | 0.172 | 1.000 | yes |
| NHL | 306 | 42 | 13.7% | 66.7% | 76.5% | −9.8 | −6.57% | [−29.6%, +14.2%] | 0.738 | 1.000 | yes |

All 24 formal F1 cells (both limits, all four bands) are in the ledger. Cells with positive point ROI: NCAAB bid ALL (+5.11%, n_fill 380), NCAAB bid 65–80 (+12.17%, n_fill 65, CI spans zero, p = 0.053), NCAAB bid1c 65–80 (+8.17%, n_fill 109, p = 0.068), NHL bid 65–80 (+5.79%, n_fill 25), NHL bid 80–95 (+13.35%, CI [+10.43%, +16.53%], p = 0.001, q_BH = 0.033, Holm = 0.033, **n_fill = 9**), NHL bid1c 80–95 (+10.34%, n_fill 33, CI [−0.35%, +15.35%], p_gid = 0.03 unadjusted, not corrected-significant). edge_cents_fill (y_fill − L − maker fee) is <= 0 in every adequately-powered cell (n_fill >= 30). The only two cells passing BH+Holm nominally rest on tiny fill counts (9 and 33 fills) with CIs that span or nearly span zero once the date cluster is used (NHL bid1c 80–95 date CI [−0.42%, +15.08%], p_date = 0.069).

### 4b. F2 — pretip crossing signature

- Sim convention: crossing events (min_side_ask_pretip <= L) = 1,260 = fill_at_L events exactly (12.6%) — the fill label and the crossing rule coincide by construction in the shadow cache; no independent timing signal.
- Snapshot-stream recomputation: future min ask <= bid occurs **0 times** — the ask snapshot stream never crosses the resting bid, so the strict CoS-064 crossing rule (min ask <= L at bid / bid+1c) is untestable in this panel; reported as a limitation, not an edge. Stream near-cross events (within 2c above bid, not crossing): 0 for both sides → no fill/hit contrast computable.

### 4c. F3 — mtt x ask-band fill/hit grid

18 formal cells (19 tested). No monotonic timing pattern: NBA ALL fill rate at L is 11.8% (<30m, n=5,294), 21.7% (30–60m, n=230), then thin late buckets (60–180m: NCAAB n=57; >180m: NCAAB n=44 fill 40.9%, NHL n small). Hit among fills vs overall hit is unstable (e.g., NHL <30m 80–95c: hit_fill 100.0% on 9 fills vs y_all 89.6%). No timing edge; late buckets underpowered (shadow panel has 10 dates, quotes concentrated early).

### 4d. F4 — Dec-2026 real-ask walk-forward calibration (NBA props, bet all at ask)

Pooled OOS across 3 expanding folds (test dates 12-06..12-16), 5,827 legs:

| band | n | n_dates | realized hit | mean ask | gap (hit − ask) | p_gap | roi_post_fee | ROI CI (row boot) | p_roi | formal |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| ALL 35–95 | 5,827 | 13 | 82.08% | 83.57% | −1.48pp | 0.003 | −3.26% | [−4.44%, −2.04%] | 1.000 | yes |
| 35–65 | 145 | 10 | 62.76% | 60.12% | +2.64pp | 0.511 | +1.29% | [−11.56%, +14.91%] | 0.436 | yes |
| 65–80 | 1,931 | 13 | 73.28% | 74.54% | −1.26pp | 0.212 | −3.73% | [−6.43%, −1.14%] | 0.998 | yes |
| 80–95 | 3,349 | 13 | 86.92% | 88.18% | −1.26pp | 0.031 | −2.73% | [−4.06%, −1.50%] | 1.000 | yes |

Per-fold cells (12) show the same pattern: realized hit within ~1.1–2.7pp of mean ask in every fold/band; no band shows a positive calibrated gap with significance; bet-all ROI is negative in every cell (vig). This is a calibration check, not an edge: realized hit is at or slightly below the market-implied ask, so no selection rule based on price alone can be profitable after the exact Kalshi taker fee.

### 4e. F5 — near-miss lines and inverse side (real Kalshi asks)

| group | side | n | n_dates | hit | mean ask | roi_post_fee | ROI CI | formal |
|---|---|---:|---:|---:|---:|---:|---|---:|
| main | yes | 1,637 | 13 | 81.55% | 82.33% | −2.68% | [−4.94%, −0.44%] | yes |
| main | no | 3,179 | 12 | 82.20% | 84.28% | −4.04% | [−5.61%, −2.55%] | yes |
| near-miss | yes | 936 | 13 | 81.52% | 80.99% | −1.24% | [−4.25%, +1.65%] | yes |
| near-miss | no (inverse) | 1,394 | 12 | 82.50% | 83.78% | −3.17% | [−5.44%, −0.92%] | yes |

Paired near-minus-main hit differences: YES −0.03pp (p = 0.98), NO +0.30pp (p = 0.81). Inverse side hit rates are essentially identical to main-side hit rates at the same lines; all inverse-side ROIs are negative. Near-miss rung selection is ex-post (line chosen after seeing the market ladder) and is marked diagnostic; no near-miss or inverse cell survives real prices, fees, or multiplicity.

### 4f. F6 — repeat-quote sequence position

| sport | position | n | fill_rate | formal |
|---|---|---:|---:|---:|
| NBA | first | 128 | 12.50% | yes |
| NBA | repeat | 5,408 | 12.22% | yes |
| NCAAB | first | 675 | 11.56% | yes |
| NCAAB | repeat | 3,214 | 12.69% | yes |
| NHL | first | 66 | 15.15% | yes |
| NHL | repeat | 498 | 17.47% | yes |

Contrast (repeat − first): NBA −0.28pp (p = 0.93), NCAAB +1.14pp (p = 0.40), NHL +2.32pp (p = 0.62). Hit among fills similar across positions (NBA 75.0% vs 53.1% — first-quote cell tiny, n_fill=16; not interpretable). No repeat-quote adverse selection; re-quoters are not systematically picked off.

## 5. Multiple-testing ledger and gates

- **Ledger rows:** 78 total (formal 61; diagnostic 17: F2 consistency/limitation, F2 near-cross n<20 cells, F3 small cells, F4 fold-level cells, F5 ex-post cells). By variant: F1 25/24 formal, F2 3/0, F3 19/18, F4 16/4, F5 6/6, F6 9/9.
- **Formal cells with BH q <= 0.05:** 1 (F1 NHL bid 80–95c, q_BH = 0.033). **With Holm p <= 0.05:** 1 (same cell, Holm = 0.033).
- **Certified edges:** 0. Gate for a maker-priced claim (per CoS-064): roi_fill_ceil > 0, both game- and date-clustered 95% CI lower bounds > 0, BH q <= 0.05, Holm p <= 0.05, **and** adequately powered (n_fill >= 30) plus placebo confirmation. The nominal NHL 80–95c bid cell fails n_fill = 9 (< 30), has no placebo, and its date-cluster CI nearly spans zero; adjacent cells (NHL bid 35–65c ROI −100% on 8 fills, bid1c 80–95c CI spanning zero) contradict it. Treated as small-sample noise.
- **Frozen evaluator:** 4 variant-level rows appended to `experiment_log.jsonl` (F1 maker fills OOS test n=228 roi −5.54%; F4 bet-all OOS n=5,827 roi −3.26%; F5 near-miss yes n=758 roi −1.29%; F5 near-miss no/inverse n=1,167 roi −3.02%), all status=discard, none promoted.
- **Blind recompute:** REPRO_OK — deterministic point statistics reproduced exactly in a second independent pass (max abs diff 0.0; bootstrap CIs use fixed seeds).
- **Verdict: EDGE=False, DEPLOYABLE_FIX=False.** No live model change, no bet.

## 6. Why the family missed / next hypothesis

- RFQ-timing microstructure in this shadow panel shows no exploitable pattern: fills occur at snapshot-granularity odds where the resting price already embeds the adverse selection (maker fills at 80–95c asks hit ~90% only in tiny samples; elsewhere y_fill ≈ y_all or lower), realized real-ask hit tracks the ask within ~1.5pp, near-miss/inverse sides are indistinguishable from mains, and repeat quotes are not picked off.
- fbq886 (variants A–E) and this study (F1–F6) together cover 11 tested variants with no certified edge; family best forward t-stat remains None.
- **Next:** do not pour more compute into this family on this panel. Revisit only if a larger, finer-grained real-Kalshi quote panel (sub-snapshot crossing observations, more NFL/MLB coverage, longer history) becomes available; then re-test F1/F2 crossing and F3 timing with adequate fill counts. Suggest reallocating to families with live OOS candidates per the permanent contrarian loop.

## 7. Files and disk hygiene

All artifacts under `research/freebuff_runs/`; the study report, metrics JSON and ledger CSV were verified untracked (git ls-files --error-unmatch) before writing; no commit/push. Temporary raw prediction CSVs deleted after logging; compact intermediates kept (< 2 MB total).

| Artifact | Purpose |
|---|---|
| `FBQ-FS-20261228-1733-0022_microstructure_rfq_timing.md` | This report |
| `FBQ-FS-20261228-1733-0022_microstructure_rfq_timing.json` | Compact final metrics JSON |
| `FBQ-FS-20261228-1733-0022_multiple_testing_ledger.csv` | All 78 tested cells, BH/Holm adjusted |
| `FBQ-FS-20261228-1733-0022_variant_summary.csv` | Per-variant summary (6 variants) |
| `fbq_fs_20261228_1733_0022_work/build_panel.py` | Read-only panel builder |
| `fbq_fs_20261228_1733_0022_work/test_variants.py` | Variants F1–F6 + ledger |
| `fbq_fs_20261228_1733_0022_work/finalize.py` | Frozen-evaluator logging + blind recompute + metrics JSON |
| `fbq_fs_20261228_1733_0022_work/log_variants.py`, `append_variants.py` | Canonical ledger logging |
| `fbq_fs_20261228_1733_0022_work/final/study_metrics.json` | Study headline metrics + blind recompute record |
| `fbq_fs_20261228_1733_0022_work/variants/*_cells.parquet` | Per-variant cell detail (small) |
| `fbq_fs_20261228_1733_0022_work/panel/*` | Read-only derived panel parquets + summary |

## 8. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. Six new walk-forward variants (F1–F6) tested for family microstructure_rfq_timing (ALL), 61 formal cells, all counted in the multiple-testing ledger.
3. F1 maker fill-conditional adverse selection (CoS-064): no adequately-powered maker edge; the one nominally significant cell (NHL bid 80–95c, +13.35%, q=0.033) has n_fill=9 and is noise.
4. F4 real-ask walk-forward calibration: realized hit tracks ask within 1.5pp; bet-all post-fee ROI −3.3%.
5. F5 near-miss + inverse side: no difference vs mains (YES diff −0.03pp p=0.98; NO diff +0.30pp p=0.81); all inverse ROIs negative.
6. Hygiene: frozen-evaluator variant rows logged, blind recompute REPRO_OK, all data <= 2026-12-26, ET dates only, no SQLite/live/credential/git-mutation actions.

# FBQ-FS-20261228-2322-0043 — game_lines_spread_total v8 refill (sport ALL, near-miss + inverse side)

**Status:** RESEARCH ONLY — no bets/orders, no DB access, no live code edits
(`game_model.py`, `picks.py` untouched), no git commit/push.
**Study:** FBQ-FS-20261228-2322-0043 · **Family:** `game_lines_spread_total` · **Focus:** ALL sports.
**Data cap:** ET slate_date **<= 2026-12-26** (panel max 2026-12-26).
**NO-OVERWRITE guard:** this report, its ledgers, and work dir did not exist and
were not git-tracked before this run (`git ls-files --error-unmatch` checked).

**Verdict: NO EDGE.** 0 of 33 new variants clear the promotion bar
(`roi > 0 AND cluster_t_date >= 3.0 AND global BH q < 0.05`).
No new variant is positive and significant. Three of the 33 are positive and
all are statistically indistinguishable from zero (best: V212 +4.72%, n=212,
6 dates, t=0.47, q_global=0.730; V203 +0.19%, t=0.04; V218 +17.97% on a
single date, insufficient sample). Two new variants are **global-BH-significant
and significantly negative**: V186 (near spread in high-main-total games, YES:
−11.41%, t=−3.21, q_global=0.046) and V198 (near spread rung above the game
main spread line, YES: −11.84%, t=−3.34, q_global=0.042). Nothing is promoted.
Cumulative study-series test count is now **218 variants (V01–V218)**.

---

## 1. Prior state and new angles (pre-declared before any ROI)

Family record as found (`hypothesis_families.jsonl`, left unmodified):
versions_tested 34, dead_end 28, untested 6, claimed_positive_needs_redteam 1,
verdict "NO EDGE / inconclusive". Prior refills v1–v7 tested V01–V185
(on the same read-only entry panel); all 185 were NO EDGE. This refill adds
**33 new variants V186–V218**. Only row **counts** were inspected before ROI
(`fbq_fs_20261228_2322_0043_work/mask_counts_v8.json`).

New angles not covered by V01–V185:

1. **Cross-market main-line conditioning (new):** near spread rungs split by
   high/low game main total (per-sport train-window median, fit on ET dates
   < 2026-12-13); near total rungs split by large/small game main spread.
   Both YES and inverse NO side. (v6 conditioned TOTAL rungs on high/low total,
   not SPREAD rungs on total or TOTAL rungs on spread.)
2. **Ladder distance from the game's main line (new):** near spread
   `|line − main_spread|` <= vs > per-sport training median, YES and inverse NO.
3. **Above/below the GAME main spread line (new):** near spread rungs with
   `line > main_spread` vs `line < main_spread`; v6 tested above/below the
   team's own depth==0 anchor, which differs from the game main spread line.
4. **Entry-time extremes and width×price interaction (new):**
   near & `minutes_to_tip <= 35` (very late), near & `minutes_to_tip >= 65`
   (early), and near & width <= 1c & `yes_mid in [0.40, 0.60]`, NO + YES.
5. **Near-specific static model YES edge on spread:** `near & spread &
   model_p_hist − yes_ask >= 0.02` (prior static model edges were total-only
   or pooled depth>=1).
6. **Walk-forward (expanding, prior-ROI gate) versions** of the new masks and
   the remaining per-sport near spread/total inverse (NO) combinations.
7. **Rolling-window walk-forward engine (new):** trailing 5 prior ET dates
   prior-ROI gate on near (spread+total) NO and near spread NO.

New threshold fits (feature-only, outcomes not used):
sport main-total train medians `{NBA 223.5, NCAAB 147.5, NFL 43.5, NHL 6.5}`;
sport main-spread train medians `{NBA 4.5, NCAAB 7.5, NFL 6.5, NHL 1.5}`;
near line-distance train medians `spread {NBA 1.0, NCAAB 3.0, NFL 1.5, NHL 1.0}`,
`total {NBA 3.0, NCAAB 4.0, NFL 2.0, NHL 1.5}`.

## 2. Data and panel (inherited read-only derived panel; no DB opened)

| item | value |
|---|---|
| source | `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet` |
| rows / games / ET dates | **31,015 · 958 · 20 (2026-12-03 → 2026-12-26)** |
| graded outcome rows | **30,408 / 31,015 (98.0%)** — y_source cbb 18,362 · box 11,068 · results 1,585 |
| price fields | **real Kalshi `yes_bid/yes_ask/no_bid/no_ask` only**; no `translated_main_fair`, no synthetic ask |
| entry rule | one snapshot per game, `minutes_to_tip ∈ (10,120]` closest to 60, side=yes, real ask, spread <= 5c |
| ET slate dates | derived from `game_start_utc → America/New_York` in the panel build (no UTC `[:10]` slicing) |
| coverage gate | 20 ET dates >= 15 ✓ · 30,408 graded >= 23,000 ✓ (full multi-date panel; prior build documented 966,608 in-window `quote_time_log` rows / 1,094 games and `results.jsonl` 14,701 game-line rows) |
| sigma fit | `sigma_hist` fit strictly before 2026-12-01 (disjoint from Dec test window) |
| live model | `live_model_ok` rows = 15,861 (`model_generated_utc <= snapshot_ts_utc` guard) |

## 3. Leakage and validation checks

| check | result |
|---|---|
| max ET slate date in panel | **2026-12-26** = holdout lock; nothing after 12-26 opened |
| min ET slate date | 2026-12-03 |
| synthetic ask | **none** (`translated_main_fair` absent from panel; width identity max abs diff = 0.0) |
| outcome coverage | 30,408 graded (98.0%); ungraded rows excluded from ROI |
| fitted thresholds | train medians fit on ET dates < 2026-12-13 only; **feature-only**, no outcomes |
| walk-forward | expanding prior dates only; min 6 prior dates / >=200 prior rows / >=30 prior selected legs / prior mean ROI > 0; rolling engine uses trailing 5 prior ET dates |
| late window | ET 2026-12-13 → 2026-12-26; `n_late` / `roi_late` reported per variant |
| DB access | read-only derived parquet only; no `master.db` / `pm.db` / `snapshots.db` opened |
| grading cross-checks (inherited panel metadata) | NCAAB settlement vs canonical results 11,482 / 11,482 = 100%; NBA/NHL/NFL totals vs `panel_games` 282 / 282 = 100%; unparsed `game_key`s = 0 |

**Metric conventions:** taker at the real Kalshi ask (YES = `yes_ask`, inverse
NO = `no_ask`); exact Kalshi ceil fee `fee(p)=ceil(0.07·p·(1−p)·100)/100`;
leg ROI = `(hit − ask − fee)/ask`; cluster-robust t by ET slate date
(primary) and by game; 1500× date-cluster bootstrap 95% CI.

## 4. Calibration (full graded panel, rows with `model_p_hist`; n=28,707)

| predictor | Brier | log-loss |
|---|---:|---:|
| Kalshi mid `(bid+ask)/2` | **0.15240** | **0.46666** |
| Kalshi ask | 0.15252 | 0.46731 |
| leak-free ladder model `model_p_hist` | 0.15267 | 0.46744 |
| base rate (no skill) | 0.23991 | — |

- Model does **not** beat the market: ΔBrier(model − ask) = **+0.00015**
  (worse), ΔBrier(model − mid) = **+0.00027** (worse); log-loss likewise worse.
- Decile ECE of model = **0.0062**; mean model 0.3982 vs mean y 0.3996
  (bias −0.0013): well calibrated, but no edge over the price.
- Mean ask **0.4092** vs mean y **0.3996**: the ask sits **+0.96c above**
  the realised hit rate (the vig). Fee averages 1.3–2.0c/contract.

Calibration by market × bucket × side (near-miss and inverse side highlighted;
`overpricing = ask − hit`):

| market | bucket | side | n | ask | hit | overpricing | fee | roi | t(date) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| spread | main | yes | 907 | 0.4882 | 0.4818 | +0.64c | 2.00c | −4.80% | −1.64 |
| spread | main | no | 907 | 0.5228 | 0.5182 | +0.46c | 2.00c | −4.45% | −1.57 |
| spread | **near** | **yes** | 3,496 | 0.4222 | 0.4125 | **+0.97c** | 1.96c | **−9.15%** | −3.01 |
| spread | **near** | **no** | 3,496 | 0.5899 | 0.5875 | **+0.24c** | 1.96c | **−4.88%** | −2.14 |
| total | main | yes | 896 | 0.5048 | 0.5067 | −0.19c | 2.00c | −3.86% | −0.93 |
| total | main | no | 896 | 0.5063 | 0.4933 | +1.30c | 2.00c | −6.83% | −1.68 |
| total | **near** | **yes** | 3,575 | 0.5001 | 0.4945 | **+0.56c** | 1.98c | **−5.68%** | −1.71 |
| total | **near** | **no** | 3,575 | 0.5130 | 0.5055 | **+0.76c** | 1.98c | **−5.94%** | −1.77 |

Pooled near-miss: YES n=7,071 ask 0.4616 / hit 0.4540 / overpricing +0.76c /
roi −7.39% (t=−3.20); inverse NO n=7,071 ask 0.5510 / hit 0.5460 /
overpricing +0.50c / roi −5.42% (t=−3.04).
Every cell is priced at or above its realised frequency by ~0.2–1.3c, and the
fee is 1.3–2.0c. **Near-miss YES asks overprice more than near-miss NO asks,
but NO is still negative and sub-fee — no inverse-side edge.**

## 5. New variant results (V186–V218; taker at real ask, exact ceil fee)

### 5.1 Static (V186–V206)

`q_batt` = BH within this 33-variant battery; `q_glob` = BH across ALL 218
variants (V01–V218). ROI is net of the exact ceil fee.

| id | rule | side | n | dates | ask | hit | overpricing | fee | roi | t(date) | q_batt | q_glob | verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| V186 | near & spread & high main-total game | YES | 1911 | 19 | 0.4164 | 0.4045 | +1.19c | 1.95c | −11.41% | −3.21 | 0.061 | **0.046** | NO EDGE (sig. neg.) |
| V187 | same (inverse) | NO | 1911 | 19 | 0.5956 | 0.5955 | +0.01c | 1.94c | −4.77% | −1.92 | 0.203 | 0.214 | NO EDGE |
| V188 | near & spread & low main-total game | YES | 1579 | 20 | 0.4287 | 0.4212 | +0.75c | 1.98c | −6.56% | −1.24 | 0.381 | 0.365 | NO EDGE |
| V189 | same (inverse) | NO | 1579 | 20 | 0.5835 | 0.5788 | +0.47c | 1.98c | −5.04% | −1.25 | 0.381 | 0.365 | NO EDGE |
| V190 | near & total & large main-spread game | YES | 2193 | 20 | 0.4971 | 0.4907 | +0.65c | 1.97c | −6.12% | −2.14 | 0.179 | 0.165 | NO EDGE |
| V191 | same (inverse) | NO | 2193 | 20 | 0.5156 | 0.5093 | +0.62c | 1.96c | −5.97% | −2.09 | 0.179 | 0.169 | NO EDGE |
| V192 | near & total & small main-spread game | YES | 1372 | 19 | 0.5048 | 0.4993 | +0.55c | 2.00c | −5.22% | −0.84 | 0.479 | 0.533 | NO EDGE |
| V193 | same (inverse) | NO | 1372 | 19 | 0.5088 | 0.5007 | +0.81c | 2.00c | −5.54% | −0.91 | 0.468 | 0.498 | NO EDGE |
| V194 | near & spread & line_dist <= train median | YES | 1961 | 20 | 0.4133 | 0.4039 | +0.95c | 1.93c | −8.11% | −2.45 | 0.150 | 0.104 | NO EDGE |
| V195 | same (inverse) | NO | 1961 | 20 | 0.5982 | 0.5961 | +0.21c | 1.92c | −3.72% | −1.68 | 0.230 | 0.233 | NO EDGE |
| V196 | near & spread & line_dist > train median | YES | 1525 | 20 | 0.4324 | 0.4210 | +1.14c | 2.00c | −10.85% | −2.58 | 0.150 | 0.097 | NO EDGE |
| V197 | same (inverse) | NO | 1525 | 20 | 0.5803 | 0.5790 | +0.12c | 2.00c | −6.15% | −1.90 | 0.203 | 0.214 | NO EDGE |
| V198 | near & spread & line > game main spread | YES | 2026 | 20 | 0.3366 | 0.3184 | +1.82c | 1.95c | −11.84% | −3.34 | 0.061 | **0.042** | NO EDGE (sig. neg.) |
| V199 | same (inverse) | NO | 2026 | 20 | 0.6755 | 0.6816 | −0.61c | 1.94c | −2.00% | −1.19 | 0.381 | 0.385 | NO EDGE |
| V200 | near & spread & line < game main spread | YES | 1239 | 20 | 0.5807 | 0.5835 | −0.28c | 1.99c | −3.55% | −1.15 | 0.381 | 0.402 | NO EDGE |
| V201 | same (inverse) | NO | 1239 | 20 | 0.4314 | 0.4165 | +1.50c | 2.00c | −9.44% | −2.12 | 0.179 | 0.168 | NO EDGE |
| V202 | near & minutes_to_tip <= 35 | NO | 1201 | 16 | 0.5474 | 0.5212 | +2.62c | 1.99c | −8.35% | −1.40 | 0.348 | 0.322 | NO EDGE |
| V203 | near & minutes_to_tip >= 65 | NO | 578 | 18 | 0.5414 | 0.5709 | −2.95c | 1.99c | **+0.19%** | 0.04 | 0.966 | 0.966 | POSITIVE, not sig. |
| V204 | near & width<=1c & mid in [0.40,0.60] | NO | 2487 | 20 | 0.5091 | 0.5042 | +0.49c | 2.00c | −4.95% | −1.80 | 0.203 | 0.216 | NO EDGE |
| V205 | same (inverse) | YES | 2487 | 20 | 0.5009 | 0.4958 | +0.51c | 2.00c | −5.10% | −1.79 | 0.203 | 0.216 | NO EDGE |
| V206 | near & spread & model_p_hist−yes_ask>=0.02 | YES | 140 | 19 | 0.5539 | 0.5429 | +1.10c | 1.97c | −7.82% | −0.82 | 0.479 | 0.540 | NO EDGE |

Late-window (ET >= 2026-12-13) check for the positives: V203 n_late=176,
roi_late +0.53% (not significant); V195 late +0.33%; V199 late −0.92%.
The static inverse-side results are uniformly closer to zero than the YES
side (as in prior refills), but still negative after the fee.

### 5.2 Walk-forward out-of-sample (V207–V218)

Expanding prior-ROI gate (min 6 prior dates, >=200 prior rows, >=30 prior
selected legs, prior mean ROI > 0); V217–V218 use trailing 5 prior ET dates.

| id | rule | side | n | dates | ask | hit | overpricing | fee | roi | t(date) | q_glob | verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| V207 | WF: near & spread & high main-total | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS (gate never opened) |
| V208 | WF: near & spread & low main-total | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V209 | WF: near & total & large main-spread | NO | 240 | 3 | 0.5261 | 0.4917 | +3.44c | 1.95c | −9.44% | −1.14 | 0.498 | INSUFFICIENT SAMPLE |
| V210 | WF: near & minutes_to_tip<=35 | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V211 | WF: near & width<=1c & mid 40–60 | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V212 | WF: NBA & near & spread | NO | 212 | 6 | 0.5201 | 0.5613 | −4.12c | 2.00c | **+4.72%** | 0.47 | 0.730 | POSITIVE, not sig. |
| V213 | WF: NHL & near & spread | NO | 159 | 8 | 0.8001 | 0.7799 | +2.02c | 1.61c | −4.34% | −1.19 | 0.410 | NO EDGE |
| V214 | WF: NCAAB & near & total | NO | 244 | 3 | 0.5149 | 0.4795 | +3.54c | 2.00c | −10.82% | −0.67 | 0.654 | INSUFFICIENT SAMPLE |
| V215 | WF: NHL & near & total | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V216 | WF: NBA & near & total (inverse of V185 YES) | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V217 | WF rolling-5: near & spread+total | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V218 | WF rolling-5: near & spread | NO | 96 | 1 | 0.5367 | 0.6354 | −9.88c | 2.00c | +17.97% | — | — | INSUFFICIENT SAMPLE (1 date) |

**Out-of-sample conclusion:** no walk-forward variant reaches the promotion bar;
the only positive multi-date OOS cell (V212, NBA near spread NO) has n=212 over
6 dates, t=0.47, q_global=0.730 and is indistinguishable from noise. Seven
walk-forward masks never opened because the prior-window ROI gate refused a
rule that was not profitable in-window (a result, not a harness failure).
V218's positive figure is one date only and is not evidence.

## 6. Multiple-testing ledger

- New variants added: **33 (V186–V218)**; one row per tested variant.
- Full series ledger (`FBQ-FS-20261228-2322-0043_variant_ledger_v8_full.csv`):
  **218 unique variants** V01–V218, with p-values for **169** of them
  (prior 144 + new 25; 49 variants had no bets/insufficient sample and no p).
- Global Benjamini–Hochberg across all 218: **18 variants q_global < 0.05 —
  all 18 are negative or the fee-floor control** (none positive). The two new
  global-significant results are V186 (−11.41%) and V198 (−11.84%).
- BH within this 33-variant battery: no new variant is q_batt < 0.05.
- **Candidates meeting the promotion bar: 0.** No variant anywhere in the
  V01–V218 series is positive with cluster_t_date >= 3.0 and q_global < 0.05.

## 7. Untested audit rows (6) — status

| audit row | angle | status in this refill |
|---|---|---|
| 01-NFL-04 | NFL spreads/totals NO-side favorite cushions | prior report `nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.md`: NO EDGE; v7 V168–V171 partial NO EDGE; v8 adds none (no new NFL signal) |
| FBQ-423 | nightly full-board hit/miss causal attribution + continuous-learning DundDB ML pipeline | infrastructure/ML pipeline, not a single game-line price variant; not tested here |
| FBQ-785 | CFB bowl roster shocks vs bowl spreads/totals | data gap: panel sports are NBA/NFL/NHL/NCAAB (no CFB); not testable on this panel |
| FBQ-847 | Pinnacle/Circa game-line moves → stale Kalshi asks | separate report `fbq847_env_pinnacle_circa_to_kalshi_lead_lag_game_lines.md`: INCONCLUSIVE (EDGE=False); needs book/quote-log join not in entry panel; not re-run here |
| LANE:ROUND-27815 | NFL game total and QB passing joint | needs QB passing data absent from panel; data gap |
| LANE:ROUND-439 | newly graded NBA game totals | v7 V172–V175 static NO EDGE; v8 V216 WF NBA near total NO: NO BETS; still NO EDGE |

## 8. Files and disk hygiene

New files only (nothing overwritten; prior reports/ledgers untouched):

- `research/freebuff_runs/FBQ-FS-20261228-2322-0043_game_lines_spread_total_v8_walkforward.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261228-2322-0043_variant_ledger_v8.csv` (33 new variants)
- `research/freebuff_runs/FBQ-FS-20261228-2322-0043_variant_ledger_v8_full.csv` (all 218 variants)
- `research/freebuff_runs/fbq_fs_20261228_2322_0043_work/run_v8_variants.py` (battery)
- `research/freebuff_runs/fbq_fs_20261228_2322_0043_work/counts_final_v8.py` (pre-declared count-only pass)
- `research/freebuff_runs/fbq_fs_20261228_2322_0043_work/mask_counts_v8.json`
- `research/freebuff_runs/fbq_fs_20261228_2322_0043_work/variant_results_v8.json`
- `research/freebuff_runs/fbq_fs_20261228_2322_0043_work/diag_v8.json`

No raw prediction dumps were produced or left behind; no shared input parquet
was modified or deleted.

## 9. Limitations

- The entire V01–V218 series uses the same 20-ET-date Dec-2026 panel
  (31,015 rows, 958 games), so variants are correlated and the effective
  number of independent tests is smaller than 218; global BH is conservative
  but multi-look selection across refills remains.
- The panel's real-ask quotes come from one entry snapshot per game (closest to
  60 minutes to tip within (10,120]); no maker-fill assumption or maker ROI is
  claimed (taker at ask only; no synthetic asks).
- Several audit angles (CFB bowl shocks, Pinnacle/Circa lead-lag, NFL QB
  passing joint) need data outside this panel and remain data gaps.
- Absence of an edge is established for the tested near-miss/inverse and
  cross-market rules on this window, not for every possible future game-line
  strategy.

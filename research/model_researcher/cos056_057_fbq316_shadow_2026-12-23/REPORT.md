# Real-Kalshi-Ask (F3 Dec 2026) Shadow Validation: CoS-056 (FBQ-259), CoS-057 (FBQ-296/311), and FBQ-316

**Date:** 2026-12-23  
**Scope:** Paper-only, zero-refit shadow validation against real Dec 3–22, 2026 Kalshi asks (`research/forward_tracker/log.jsonl` + `results.jsonl`, `n=28,262` dedup graded legs; NBA `11,736` [89g/15d] + NHL `2,136` [99g/14d] = `13,872` player-prop legs; NCAAB `14,390`; NFL `0`).  
**Bootstrap & Hygiene:** Deterministic `SEED=20261223`, `B=2000` game- and date-clustered 95% percentile CIs; `data/odds_hist.db` opened strictly read-only (`?mode=ro`); zero live DBs or daemons touched; zero live wiring.

---

## Executive Verdicts

| Item | Commit | Verdict | Confidence | Key Reason |
|---|---|---|---|---|
| **CoS-056 / FBQ-259** (NBA pool 0.90 VETO30) | `93be502b8` | **UNVALIDATED ON REAL ASKS / DO NOT WIRE** | **High** | `0` Dec-2026 NBA cross-book dispersion rows on disk (`odds_hist.db` ends Apr 12, 2026); F1/F2 used 81.02% zero-spread (`ask == fair`) proxies, failed Holm (`0/448`, `min Holm q = 0.448`), and stayed negative absolute ROI (`-1.66% / -1.51%`). Real Dec 3–22 NBA `ask>=0.90` baseline ROI is `-2.60%` (`[-3.99%, -1.50%]`). |
| **CoS-057 / FBQ-296 + FBQ-311** (NFL `<1h` Conformal Abstain) | `974efcd59` | **BLOCKED / DO NOT PROMOTE** | **High** | Independently verified Blindspots' audit (`QA-2026-12-23-0750`): `0` Dec-2026 NFL `prop_lines` in `odds_hist.db` (ends Jan 4, 2026); `0` NFL rows in `fs_parlay_forward_legs.parquet` & `forward_tracker/log.jsonl`; `65/65` `ask == fair` on Nov 29 `fs_nfl_forward_legs.csv`; `quote_time_log` has `5,592` `<60m` `KXNFL*` rows but **100% game lines (`KXNFLSPREAD`/`TOTAL`/`GAME`), 0 player props**. |
| **FBQ-316** (Monotonic LightGBM Residual-over-Market-Logit + Temp/Platt/Venn-Abers) | `da3badf9b` | **COLLAPSES ON REAL ASKS / DO NOT PROMOTE** | **High** | F1/F2 NBA `+3.3%–4.2%` ROI relied on `81.02%` `ask == fair` proxies and failed Holm (`min_holm_p = 1.0`). Found **critical bug** in `fbq316`'s own F3 code (line 570: `X_fwd` never passed into `run_group_fold`, so `Xte = Xmat[idx_te]` fed 2023–24 rows into Dec-2026 outcomes). On clean zero-refit Dec 3–22 real Kalshi asks (`n=13,872`), `m1`/`m2` significantly **worsen** Brier & log-loss vs Kalshi midpoint, `temp`/`platt` select `0` legs, and `venn_abers` ROI spans zero or is deeply negative. |

---

## 1. CoS-056 / FBQ-259 — NBA Cross-Book Dispersion Risk-Veto (`NBA pool 0.90 VETO30`)

### Counterarguments First
1. **Negative absolute EV even under zero-spread proxies:** F1/F2 NBA pool 0.90 VETO30 keeps absolute taker ROI deeply negative (`-1.661%` in F1, `-1.510%` in F2). A `+0.058%–0.160%` defensive improvement does not turn a losing chalk pool into a winning one.
2. **Multiplicity failure:** Across `448` tests, BH flags `137`, but **Holm flags `0/448`** (`min Holm q = 0.4476`).
3. **Zero-spread historical price proxy:** `81.02%` of historical NBA rows in `fs_parlay_legs.parquet` (`n=779,307`) have `ask == fair` (mean `ask - fair = 0.65¢`).
4. **Total Dec-2026 data gap:** `data/odds_hist.db` (read-only) NBA `prop_lines` (`480,392` rows) covers `2023-10-24` through `2026-04-12T22:00:45Z` (**0 Dec 2026 rows**; **0 joinable legs** for Dec 3–22, 2026). `research/odds_samples/` holds only one-off Dec 16 API sample payloads, not a Dec 3–22 panel.

### Verified F1/F2 Claims (`fbq259_dispersion_risk_veto_and_stake_haircut.json`)

| Fold | Policy | `n_active` | Taker ROI | Sharpe | Tail-Bust (`>=90%`) | Brier |
|---|---|---:|---:|---:|---:|---:|
| F1 | BASELINE | 118,502 | -1.719% | -20.14 | 3.830% | 0.03626 |
| F1 | VETO20 | 101,978 | -1.670% | -17.14 | 3.836% | 0.03630 |
| F1 | VETO30 | 91,888 | -1.661% (`dROI +0.058%`) | -16.65 (`dSharpe +3.67`) | 3.709% | 0.03507 |
| F2 | BASELINE | 109,528 | -1.670% | -18.22 | 3.893% | 0.03691 |
| F2 | VETO20 | 68,950 | -1.595% | -13.57 | 3.275% | 0.03121 |
| F2 | VETO30 | 50,658 | -1.510% (`dROI +0.160%`) | -13.01 (`dSharpe +5.27`) | 2.683% | 0.02557 |

### Real-Kalshi-Ask Dec 3–22, 2026 NBA `ask >= 0.90` Baseline Context
- `n = 3,522` graded legs (`89` games, `15` dates, `2026-12-03..2026-12-22`), hit rate `91.99%`, mean ask `93.45¢`, mean bid-ask spread `3.15¢`, midpoint Brier `0.06914`.
- **Kalshi ceil-fee taker ROI:** `-2.60%` — date 95% CI `[-3.99%, -1.50%]`, game 95% CI `[-3.85%, -1.41%]`.
- **Blunt wiring recommendation:** **DO NOT WIRE.** Even if VETO30's best-case `+0.16%` dROI transferred 1:1 to real Kalshi asks, expected ROI would remain `~-2.44%`, while cutting 22%–54% of volume and requiring a new live multi-book NBA prop scraper (since Odds API access ended Dec 8, 2026). Do not spend engineering or scraping budget defending a `-2.60%` chalk pool.

---

## 2. CoS-057 / FBQ-296 + FBQ-311 — NFL `<1h` Conformal Abstain

### Independent Verification of Blindspots' Audit (`QA-2026-12-23-0750`)

| Data Source | Checked Scope | Verified Result |
|---|---|---|
| `data/odds_hist.db` (`?mode=ro`) | `prop_lines` (`americanfootball_nfl`) | `144,692` rows, `2023-09-08` to `2026-01-04T21:15:37Z`; **`0` Dec 2026 rows** |
| `research/freebuff_runs/fs_parlay_forward_legs.parquet` | All sports (`59,814` rows) | `NCAAB: 51,051`, `NBA: 7,280`, `NHL: 1,483`, **`NFL: 0`** |
| `research/freebuff_runs/fs_nfl_forward_legs.csv` | All `65` rows | Date = `2026-11-29` (excluded date); **`65/65` exact `ask == fair`** (`max |ask - fair_side| = 0.0`) |
| `research/forward_tracker/log.jsonl` | `198,583` valid rows (`0` corrupt) | `NCAAB: 14,390`, `NBA: 11,736`, `NHL: 2,136` dedup graded; **`NFL: 0`** |
| `research/model_continuous/quote_time_log/log/*.parquet` | All `438` parquet files scanned | `279` files / `104,486` `KXNFL*` rows (`24` files / `5,592` rows at `<60m` pre-kickoff, min `2.25m`), **100% game lines (`KXNFLSPREAD: 57,488`, `KXNFLTOTAL: 42,522`, `KXNFLGAME: 4,476`), `0` NFL player prop asks** |

### Audit of FBQ-311 vs FBQ-296
- `FBQ-311` reproduces `FBQ-296` bit-for-bit on the exact same historical proxy dataset (`F1 n=811 ROI=+10.79%`, date CI `[+2.25%, +19.39%]`; `F2 n=838 ROI=+15.30%`, date CI `[+6.85%, +23.77%]`; `190` tests).
- **Three non-promotability caveats exposed in `FBQ-311`:**
  1. Historical asks are consensus no-vig + `~3.33¢` markup proxies, not executable Kalshi order-book asks.
  2. `p_low` is fit via FBQ-253's all-sport CatBoost+isotonic model using leg-level `ask`/`fair` features, so `<1h` selection may condition on closing-line information.
  3. `<1h` is the final window, making CLV mechanically `~0` and unable to separate stale vs fresh quotes.

### Exact Live NFL `<1h` Snapshot Coverage Checklist for Dec 24–28, 2026 (Week 17)
To unblock forward validation of CoS-057 (currently **BLOCKED / DO NOT PROMOTE**):
1. **Series scope:** Capture executable Kalshi **NFL player prop** order books (`KXNFLRECYDS`, `KXNFLRUSHYDS`, `KXNFLREC`, plus `KXNFLPASSYDS`/`KXNFLTD` if modeled) — game lines (`KXNFLSPREAD`/`TOTAL`/`GAME`) do not validate `FBQ-296`.
2. **Executable quote fields:** Log `yes_bid`, `yes_ask`, `no_bid`, `no_ask`, `yes_ask_size`, `no_ask_size` per ticker (never `ask == fair`).
3. **Multi-window cadence:** Capture per game at `>4h` (open), `1–4h` (pre-inactives), and **`<1h` post-90m inactive drop (T-55m, T-30m, T-15m, T-5m pre-kickoff)** with exact UTC `snapshot_ts` and official `kickoff_ts`.
4. **Frozen pre-kickoff model outputs:** Log `model_p` and conformal `p_low` with generation timestamp strictly before kickoff (zero closing-line features) and grade against Kalshi settled `yes`/`no` outcomes (tracking `scalar`/DNP voids separately).
5. **Minimum validation bar:** Cover all 16 games across Dec 24–28 (Thu–Mon), accumulating `>= 200` traded `<1h` prop legs in the `[0.45, 0.80]` real ask band, with game- and date-clustered 95% CI `> 0` on post-fee taker ROI before any promotion.

---

## 3. FBQ-316 — Monotonic LightGBM Residual-over-Market-Logit + Calibrators (`m1`/`m2`)

### Forensic Audit of `da3badf9b`
1. **F1/F2 Proxy Artifact + Holm Failure:** `FBQ-316` claimed `EDGE + DEPLOYABLE FIX` (`24` EDGE cells, `36` DEPLOYABLE FIX cells, `4,084` tests, `1,881` BH `q<=0.05`, **`0` Holm `p<=0.05` [`min_holm_p = 1.0`]**). However, `81.02%` of historical NBA rows in `fs_parlay_legs.parquet` have `ask == fair` (zero spread), inflating taker ROI to `+3.3%–4.2%`.
2. **Critical Bug in `FBQ-316`'s Own F3 Code:** In `fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.py` line 570, `X_fwd` was loaded in `main()` but **never passed into `run_group_fold()`**; `Xte = Xmat[idx_te]` silently indexed rows `0..7670` of **2023–24 historical `X_common`** as features for Dec-2026 outcomes. In addition, `fs_parlay_forward_legs.parquet` has `ask == fair` on `100%` of non-NaN rows.

### Clean Zero-Refit Real-Kalshi-Ask F3 Results (Primary: `fair = mid = (ask+bid)/2`, Dec 3–22, 2026)

Trained strictly on 2023-24..2025-26 `fs_parlay_legs.parquet` (70/15/15 chronological fit/val/cal split, zero refit on Dec 2026), evaluated on `forward_tracker/log.jsonl` + `results.jsonl` (`B=2000`, `seed=20261223`).

| Group (`n`, games, dates) | Model | Cal | `dBrier` (date 95% CI) | `dLL` (date 95% CI) | `n_sel` (g/d) | Hit / Ask | Taker ROI (date 95% CI) | Taker ROI (game 95% CI) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **NBA** (11,736, 89g, 15d) | `m1` | temp | +0.000587 `[+0.00013, +0.00090]` | +0.003182 `[+0.00141, +0.00467]` | 0 | — | — | — |
| **NBA** | `m1` | platt | +0.000591 `[+0.00012, +0.00092]` | +0.003173 `[+0.00138, +0.00466]` | 0 | — | — | — |
| **NBA** | `m1` | venn_abers | +0.000644 `[+0.00022, +0.00094]` | +0.003180 `[+0.00153, +0.00465]` | 5 (5g/5d) | 0.800 / 0.434 | +76.21% `[-19.68%, +143.90%]` | `[-19.68%, +143.90%]` |
| **NBA** | `m2` | temp | +0.000698 `[+0.00021, +0.00103]` | +0.003729 `[+0.00182, +0.00531]` | 0 | — | — | — |
| **NBA** | `m2` | platt | +0.000704 `[+0.00020, +0.00105]` | +0.003725 `[+0.00181, +0.00532]` | 0 | — | — | — |
| **NBA** | `m2` | venn_abers | +0.000723 `[+0.00027, +0.00104]` | +0.003518 `[+0.00169, +0.00504]` | 11 (10g/7d) | 0.182 / 0.559 | -68.60% `[-100.0%, -5.84%]` | `[-100.0%, -22.24%]` |
| **NHL** (2,136, 99g, 14d) | `m1` | temp | +0.000105 `[+0.00000, +0.00022]` | +0.000270 `[-0.00006, +0.00062]` | 0 | — | — | — |
| **NHL** | `m2` | temp | +0.000071 `[-0.00010, +0.00027]` | +0.000108 `[-0.00025, +0.00061]` | 0 | — | — | — |
| **NHL** | `m2` | venn_abers | +0.033707 `[+0.02804, +0.03879]` | +0.091198 `[+0.07481, +0.10570]` | 218 (85g/14d) | 0.693 / 0.692 | -2.67% `[-10.90%, +6.79%]` | `[-11.25%, +5.46%]` |
| **POOLED** (13,872, 188g, 16d) | `m1` | temp | +0.000221 `[-0.00006, +0.00043]` | +0.001348 `[+0.00030, +0.00225]` | 0 | — | — | — |
| **POOLED** | `m1` | platt | +0.000223 `[-0.00005, +0.00043]` | +0.001365 `[+0.00031, +0.00228]` | 0 | — | — | — |
| **POOLED** | `m1` | venn_abers | +0.000172 `[-0.00022, +0.00049]` | +0.001487 `[+0.00022, +0.00262]` | 141 (89g/14d) | 0.660 / 0.646 | -0.95% `[-11.80%, +11.70%]` | `[-11.76%, +9.84%]` |
| **POOLED** | `m2` | temp | +0.000142 `[-0.00013, +0.00033]` | +0.001033 `[+0.00006, +0.00184]` | 0 | — | — | — |
| **POOLED** | `m2` | platt | +0.000144 `[-0.00012, +0.00033]` | +0.001048 `[+0.00009, +0.00186]` | 0 | — | — | — |
| **POOLED** | `m2` | venn_abers | +0.000149 `[-0.00015, +0.00041]` | +0.001294 `[+0.00034, +0.00229]` | 89 (64g/16d) | 0.618 / 0.596 | +0.29% `[-11.22%, +12.36%]` | `[-16.34%, +17.43%]` |

### Sensitivity Checks (Both Also Fail)
1. **`forward_tracker` with `fair = ask` (`n=13,872`):** `m1`/`m2` + `temp`/`platt` still select **`0` legs**; POOLED `m1 venn_abers` ROI = `-0.38%` (`[-9.03%, +9.51%]`), `m2 venn_abers` ROI = `+0.58%` (`[-6.87%, +8.01%]`); NBA `m2 venn_abers` ROI = `-15.95%` (game CI `[-28.97%, -3.72%]`).
2. **Bug-fixed `fs_parlay_forward_legs.parquet` (`n=7,671`, properly passing `X_fwd`):** POOLED `m2 temp` ROI = `-1.07%` (dCI `[-6.21%, +4.08%]`), `m2 platt` ROI = `-1.09%` (dCI `[-6.52%, +4.12%]`), `m2 venn_abers` ROI = `-1.35%` (dCI `[-5.27%, +4.63%]`), `m1 platt` ROI = `+0.39%` (dCI `[-2.44%, +3.43%]`). **Zero cells pass.**

### Blunt Conclusion for FBQ-316
**`FBQ-316` collapses completely on real Kalshi asks.** Like prior book-proxy EDGE winners, its F1/F2 gains were an artifact of `ask == fair` historical NBA rows. On real Kalshi quotes, both `m1` and `m2` degrade calibration (statistically worse Brier & log-loss on NBA) and produce zero positive-EV taker edge under every calibrator tested. **DO NOT PROMOTE.**

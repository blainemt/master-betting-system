# DISC-016: Time-to-expiry calibration drift on Kalshi prop legs — does the final-minutes departure appear outside moneyline?

**Verdict: NO EDGE**

The final-minutes departure does **not** appear on prop legs in the hypothesized direction. On executable Dec-2026 Kalshi asks (props only, strict chronological walk-forward, 15 pooled held-out ET dates), the 10–60 min bin — whose snapshots actually sit at a median of 21 min to tip, i.e. inside the hypothesised last-10–30-min window — shows a **negative** NO-side departure (hit − ask = −0.86pp, 95% CI [−1.52, −0.14]pp): NO legs are, if anything, slightly *overpriced*, not cheaper. Post-fee ROI for the pre-registered NO high-ask slice is −1.65% at 10–60 min (CI [−2.28%, −0.79%], BH q = 0.0025) and −1.09% at >60 min (CI [−1.65%, −0.40%]), and the TTE-binned Platt map adds nothing over a single global Platt (Brier delta −0.000001, CI includes 0, BH q = 0.109). The multi-season consensus panel shows the same pattern in both held-out seasons: a global negative departure of about −1.2 to −2.2pp in *every* TTE bin, with late-vs-early gaps of +0.06pp (2025-26) and +0.21pp (2026-27), both CIs spanning 0. No leg, slice, or calibrated selection survives taker fees or a 1c RFQ haircut. One sub-segment is structurally untestable on executable prices: the <10 min bin contains **zero** valid settled Kalshi prop quotes (see §2.3). No live changes were made.

Sources: `research/discovery/2026-12-30_discovery.md`; https://arxiv.org/abs/2607.14430 (Kalshi moneyline final-10-min calibration departure) and https://arxiv.org/abs/2602.19520 (calibration varies with time-to-resolution; Kalshi trades). Study date: 2026-12-30. Research only; no databases were opened (derived parquet/CSV panels only, all read-only); no orders, APIs, or git commit/push.

## 1. Pre-registered test, gate, and v3 bug-fix amendment

Pre-registration frozen before fitting: `research/freebuff_runs/disc016_work/PREREG.md` (2026-12-30 11:28 PT, prior to any fit).

- **Hypothesis:** Kalshi prop-leg (NBA/NHL points, rebounds, assists, threes, SOG) price calibration departs from realised frequency only in the last ~10–30 min before expiry/tip, in the direction that makes ask-side NO legs systematically cheaper (NO hit rate > NO ask). A TTE-binned calibration offset fitted on earlier data improves out-of-sample Brier and fee-adjusted ROI on held-out data.
- **TTE bins (minutes to tip):** `>60`, `10-60`, `<10`; one selected snapshot per (ticker, side, bin) nearest targets 360 / 30 / 5 min. Price bands: Panel A (consensus p) A <0.45, B 0.45–0.55, C 0.55–0.70, D ≥0.70; Panel B (executable ask) A <0.70, B 0.70–0.85, C 0.85–0.95, D ≥0.95. Primary slice: side = NO, bands C/D.
- **Models:** `raw` ask/consensus p; `global_platt`; `tte_platt` (per-TTE-bin Platt `logit(p_cal)=a_b+b_b·logit(p)`) — treatment; `tte_beta` (sensitivity); `fbq033_style_map` — baseline reconstruction of the FBQ-033 real-ask map (sport × stat × side × price-band ask-anchored Platt cells, ridge-shrunk to the global fit; the original FBQ-033 artifact is offloaded/not in tree, and its published real-Kalshi holdout is worse than raw ask: Brier +0.000474, per `MASTER_FINDINGS.md` FBQ-033 entry).
- **Panel A (multi-season, calibration only — no ROI claims):** real-vig multi-book consensus export (`fbq137_book_time_to_tip_calibration_consensus_export.csv`, `n_books ≥ 2`, over side). Walk-forward: train 2023-24+2024-25 → test 2025-26; train 2024-25+2025-26 → test 2026-27; secondary train 2023-24 → test 2024-25. Nov 28–29 2026 excluded everywhere.
- **Panel B (executable Kalshi asks — ROI claims only here):** Dec-2026 real Kalshi yes/no asks joined to finalized outcomes; ET `slate_date` from UTC `game_start_utc` converted to `America/New_York` (no raw UTC slicing); filters bid > 0, 0 < ask < 1, spread ≤ 0.05, minutes-to-tip > 0.
- **Inference:** date-clustered percentile bootstrap, B = 1000, seed 20261230, 95% CIs and two-sided p; BH + Holm across the pre-registered family per panel (Panel A: 10 tests over the two main folds; Panel B: 5 tests). ROI is flat $1/leg at the real ask, exact taker fee `ceil(0.07·p·(1−p)·100)/100`, plus a 1c RFQ haircut variant. No maker claim is made (maker fill simulator not triggered).
- **Pass gate (all required):** (a) positive post-fee 95% CI lower bound for the late-TTE NO slice in ≥2 held-out seasons (or ≥2 strict date walk-forward folds if only one real-ask season exists); (b) BH q ≤ 0.05; (c) OOS Brier better than both raw ask and the FBQ-033 map; (d) survives the 1c haircut; (e) `n_days ≥ 14` held-out per evaluation.

**Amendment (transparent, post-audit):** an initial v2 run was made the same day and audited before reporting. It contained three defects and is superseded in full by v3: (i) the FBQ-033 prediction lookup was broken, silently collapsing the baseline map to the global Platt (v2 FBQ-033 Brier was identical to global to machine precision); (ii) the date-cluster bootstrap deduplicated resampled dates via a boolean mask instead of counting cluster multiplicity; (iii) Panel B trained on all markets (not props only) and used overlapping folds with <14 held-out dates, and the consensus panel was not deduplicated to one snapshot per prop-line × bin. V3 fixes all four: correct map lookup, index-based cluster resampling with multiplicity, prop-only pooled expanding date-block walk-forward (initial train 5 ET dates, then five 3-date blocks; **15 pooled held-out dates**, each block scored only by models fitted on strictly earlier dates), and DISC-011-style consensus dedup. Gates, bins, fees, and seeds are unchanged from the pre-registration.

## 2. Data and coverage

### 2.1 Panel B — Dec-2026 executable Kalshi asks (props)

Source: `research/freebuff_runs/fbq950_work/bundle/quotes_compact.parquet` (derived from `quote_time_log/log/snap_*.parquet`) joined to `research/forward_tracker/results.jsonl`. All-market selected panel: 125,324 rows, 32,288 tickers, 22 ET dates (2026-12-03–12-27) — clears the CoS-064 F3 gate (≥15 dates, ≥23k legs). **Prop-only primary panel: 74,984 rows (37,240 at >60 min; 37,744 at 10–60 min), 18,997 tickers, 20 ET dates.** The 10–60 min prop snapshots sit at minutes-to-tip quartiles [15.0, 18.5, 21.4, 25.1, 56.0] — i.e. the bin is concentrated inside the hypothesised final-10–30-min window (36,308 of 37,744 rows have 10 ≤ mtt < 30). Pooled OOS (walk-forward blocks): 62,236 rows, 15,772 tickers, **15 held-out dates**.

### 2.2 Panel A — multi-season real-vig consensus (calibration only)

Source: `fbq137_book_time_to_tip_calibration_consensus_export.csv` (derived read-only export from `data/odds_hist.db`; no DB opened here), deduplicated to one snapshot per prop-line × bin nearest targets 360/30/5 min: **110,497 rows, 588 dates** (NBA 69,512; NFL 26,606; NHL 14,379; markets points/rebounds/threes/assists/receptions/SOG/rush/receiving yards). Held-out seasons: 2025-26 (36,439 rows, 190 dates), 2026-27 NHL-only (4,141 rows, 14 dates; no 10–60 min snapshots exist that season — mtt coverage is bimodal >60/<10), secondary 2024-25 (33,701 rows, 192 dates). Consensus p is de-vigged, not executable; this panel tests calibration gaps only.

### 2.3 The <10 min executable segment does not exist in the available record

The quote_time_log snapshot cadence is ~30 min (643 files, `snap_*T:` timestamps on :00/:10/:30/:40 grids), so sub-10-min pre-tip snapshots are rare by construction (DISC-011 found only 295 rows <15 min across *all* markets). Direct scan of all 3,157,000 `quotes_compact` rows: 98 prop rows have 0 < minutes-to-tip < 10 — all 98 are NHL `prop_points` on **unsettled** tickers. After the settled/valid/spread filters, the selected executable prop panel contains **0 rows in <10 min** (the 165 selected <10 min rows overall are moneyline/spread/total only; moneyline <10 min itself is n = 4 rows). A <10-min Kalshi *prop* test on executable quotes therefore cannot be run from this record; the bin is tested only via the consensus proxy in Panel A.

## 3. Panel A results — multi-season consensus calibration (no ROI claims)

OOS departures (hit − p, over side; negative = over wins less than price ⇒ under side relatively cheaper):

| Fold (test season) | n (dates) | dep >60m | dep 10–60m | dep <10m | gap <10−>60 [95% CI] | gap 10–60−>60 [95% CI] |
|---|---:|---:|---:|---:|---:|---:|
| 2025-26 (main) | 36,439 (190) | −2.20pp | −1.18pp | −2.14pp | +0.06pp [−1.81, +1.99], p=0.963 | +1.01pp [−1.09, +3.32], p=0.363 |
| 2026-27 (main, NHL) | 4,141 (14) | −1.65pp | — (n=0) | −1.44pp | +0.21pp [−4.26, +3.66], p=0.922 | — |
| 2024-25 (secondary) | 33,701 (192) | −1.92pp | −1.43pp | −1.40pp | +0.52pp [−2.32, +3.58], p=0.688 | +0.49pp [−2.85, +3.79], p=0.752 |

- **No TTE-specific departure in either main held-out season.** The departure is global (every bin, every season, −1.2 to −2.2pp), not concentrated in the final minutes. Slope gaps agree: 2025-26 slope gap <10−>60 = −0.007 [−0.275, +0.260], p=0.969; 2026-27 +0.071 [−0.558, +0.566], p=0.812. Test-fold slopes sit at 0.97–1.09 in all bins (mild underconfidence, no late step).
- **Brier:** TTE-Platt beats raw (2025-26 Δ = −0.000345, CI [−0.000526, −0.000189]; 2026-27 Δ = −0.000210, CI includes 0) but is indistinguishable from the single global Platt (2025-26 Δ = +0.000003, p=0.920; 2026-27 Δ = +0.000015, p=0.643) — the gain is a global intercept/slope correction, not TTE conditioning. Vs the FBQ-033-style map: 2025-26 Δ = −0.000180 (CI includes 0, p=0.207); 2026-27 Δ = −0.000413 (p=0.022, but BH q = 0.110 in-family — not significant after correction).
- **BH-confirmatory family (10 tests, two main folds):** the only q ≤ 0.05 result is dep <10m in 2025-26 (est −2.14pp, q = 0.010) — a *level* departure shared by the >60m bin (−2.20pp), i.e. evidence of a global over-price bias in the consensus panel, not of a late-TTE effect; all gap and Brier-vs-global tests have q ≥ 0.110.
- <10m price bands (2025-26): band A (<0.45) dep −3.88pp [−5.44, −2.32]; B (0.45–0.55) −1.72pp; C (0.55–0.70) −1.36pp [−2.82, +0.17]. No high-band late effect; D (≥0.70) has <200 rows and is not reported.

## 4. Panel B results — executable Kalshi prop asks, pooled walk-forward OOS

62,236 prop rows / 15,772 tickers / 15 held-out ET dates. Training-fold TTE slopes are essentially identical across bins (>60m b ≈ 0.998–1.030; 10–60m b ≈ 0.991–1.019; <10m has no training rows, so the global fit is used there by construction).

### 4.1 Brier / log-loss (OOS point estimates; deltas date-clustered)

| Model | Brier | Log-loss | ΔBrier vs TTE-Platt [95% CI] (TTE − model) |
|---|---:|---:|---|
| raw ask | 0.133975 | 0.429628 | −0.000068 [−0.000106, −0.000029], p=0.002 |
| global Platt | 0.133907 | 0.429374 | −0.000001 [−0.000002, +0.000000], p=0.109, BH q=0.109 |
| FBQ-033-style map | 0.134068 | 0.429841 | −0.000161 [−0.000226, −0.000096], p=0.001, BH q=0.0025 |
| **TTE Platt (treatment)** | **0.133906** | **0.429369** | — |
| TTE beta (sensitivity) | 0.133897 | 0.429307 | — |

The TTE map ties the global map (the entire raw-ask gain is global) and beats the FBQ-033 reconstruction only because that map is *worse than raw ask* on executable prices (Brier 0.134068 vs 0.133975) — consistent with FBQ-033's own Dec-2026 real-ask holdout failure. Beating a broken baseline is not a TTE effect.

### 4.2 Departures and post-fee ROI by bin × side (flat $1 at real ask)

| Slice | n | Dates | Mean ask | Hit rate | Departure [95% CI] | ROI post-fee [95% CI] | ROI +1c haircut |
|---|---:|---:|---:|---:|---:|---:|---:|
| >60m, NO | 15,458 | 15 | 0.630 | 0.627 | −0.35pp [−1.00, +0.26] | **−1.81%** [−2.46, −1.19] | −2.81% |
| >60m, YES | 15,454 | 15 | 0.386 | 0.373 | −1.32pp [−1.95, −0.64] | −2.80% [−3.43, −2.13] | −3.80% |
| 10–60m, NO | 15,658 | 15 | 0.633 | 0.624 | **−0.86pp [−1.52, −0.14]** | **−2.31%** [−2.97, −1.58] | −3.31% |
| 10–60m, YES | 15,666 | 15 | 0.386 | 0.375 | −1.09pp [−1.84, −0.37] | −2.56% [−3.30, −1.84] | −3.56% |
| <10m, either | 0 | 0 | — | — | untestable (§2.3) | — | — |

The hypothesized direction (NO cheaper late ⇒ NO departure > 0) is contradicted: the 10–60m NO departure is negative with CI excluding 0 (p = 0.021 unadjusted; it is not in the 5-test confirmatory ROI family), and it is *more* negative than the >60m NO departure. The small global negative departure on both sides is the ask/vig level, already known.

### 4.3 Pre-registered primary slice: NO side, ask bands C/D (ask ≥ 0.85)

| Bin | n (dates) | Departure [95% CI] | ROI post-fee [95% CI] | p | BH q (family of 5) | ROI +1c |
|---|---:|---:|---:|---:|---:|---:|
| >60m | 5,472 (15) | −0.09pp [−0.65, +0.60] | **−1.09%** [−1.65, −0.40] | 0.004 | 0.005 | −2.09% |
| 10–60m | 5,741 (15) | −0.65pp [−1.28, +0.21] | **−1.65%** [−2.28, −0.79] | 0.001 | 0.0025 | −2.65% |
| <10m | 0 | — | — | — | — | — |

Both testable slices are significantly **negative** after BH correction — the mirror image of the required positive lower bound. Calibrated selection (`p_TTE > ask + fee`) selects **0 legs** (no leg clears the fee hurdle under the TTE map); FBQ-033-map selection picks 2,070 legs at −2.24% post-fee ROI (CI [−3.62%, −0.81%]).

### 4.4 Moneyline contrast (descriptive only, not traded)

Full-panel moneyline rows: >60m n=846 tickers-sides, 10–60m n=738, <10m n=4. The arXiv final-10-min effect, if present in this record at all, lives in a 4-row cell; no moneyline TTE claim is made (and moneyline was excluded from the primary prop test by design).

## 5. Gate checklist

| Gate | Requirement | Outcome |
|---|---|---|
| (a) ≥2 held-out seasons, post-fee CI lower bound > 0 | Positive ROI CI in ≥2 seasons/folds | **FAIL** — Panel B is one season; both testable NO slices have CIs entirely below 0. Panel A (2 held-out seasons) has no executable prices and shows gap ≈ 0 in both. |
| (b) BH q ≤ 0.05 | Multiplicity-corrected significance in hypothesized direction | **FAIL** — significant BH results are in the *negative* direction (ROI slices q = 0.005 / 0.0025; Panel A only a global level departure). |
| (c) Brier < raw and < FBQ-033 map | TTE map beats both baselines OOS | Nominal vs raw/FBQ-033 in Panel B, **but ties the global Platt** (−0.000001) — no TTE-specific gain; Panel A vs FBQ-033 not significant after BH. Treated as fail for a TTE-conditioning claim. |
| (d) Survives 1c RFQ haircut | Positive after fee + 1c | **FAIL** — more negative (−2.09% / −2.65% on primary slices). |
| (e) n_days ≥ 14 | Held-out coverage | PASS — Panel B pooled 15 ET dates (62,236 rows); Panel A 190 + 14 dates. |

## 6. CoS-064 / CoS-108 compliance

- No synthetic asks: ROI uses only real Kalshi asks from `quotes_compact.parquet`; zero `translated_main_fair` rows. Panel A uses real-vig consensus for calibration gaps only, with no ROI/EDGE claim.
- ET slate dates throughout (UTC → `America/New_York`); full F3 coverage: 22 ET dates / 32,288 tickers all-market; prop panel 20 dates / 18,997 tickers / 74,984 rows; pooled OOS 15 dates. Not a single-date file.
- No maker pricing anywhere, so the FBQ-400 fill-conditional adverse-selection simulator is not invoked (no maker ROI/EDGE claim made).
- Compute plane: panel prep was lightweight local streaming (<512 MB); all fits/bootstraps ran in one Agent37 sandbox (4 vCPU / 8 GB, 337 s job time, ≈ $0.082 estimated). Local work: summarisation only.
- Read-only: no SQLite DB was opened (`mode=ro` unnecessary — panels are derived parquet/CSV read in place); writes only under `research/freebuff_runs/disc016_work/` plus this report; intermediates ≈ 20 MB total.

## 7. Why it missed

- **Population mismatch with the source.** arXiv:2607.14430's sharp final-10-min departure is a Kalshi *moneyline* (and largely trade-flow) phenomenon. Prop legs in Dec-2026 sit at median 21 min in the 10–60m bin with slopes 0.99–1.02 in every training fold — no step. The departure that *does* exist is a flat, all-TTE, both-sides level of about −0.4 to −1.3pp (executable) / −1.2 to −2.2pp (consensus), i.e. ordinary vig/level bias that a global Platt already absorbs.
- **Direction is wrong.** Late NO legs are not cheaper; 10–60m NO departure (−0.86pp) is more negative than >60m (−0.35pp), and high-ask NO C/D slices are −0.09pp / −0.65pp. Any sub-1pp level effect is anyway swamped by the ~1.0–1.8pp taker fee at these prices.
- **The <10m executable cell is empty by instruments, not by economics.** A 30-min snapshot grid cannot see a 10-min effect; claiming either way on executable Kalshi props from this record would be fabrication. The consensus proxy (<10m n ≈ 23k/season) shows gap ≈ 0 with ±2pp CIs, which bounds — but does not precisely measure — any sportsbook-side late effect, and says nothing about Kalshi executable asks.
- **Baseline note.** The corrected FBQ-033-style map is worse than raw ask on executable props (as in its own published real-ask holdout). "TTE beats FBQ-033" therefore carries no information; the binding comparator is the global Platt, and TTE ties it everywhere.

## 8. Next hypothesis

Rebuild the executable test from **trade/quote streams with sub-10-min resolution** (e.g. Kalshi trade prints or ≤1-min quote snapshots in the T−15m window) for prop *and* moneyline legs, pre-registering the arXiv contrast (moneyline <10m departure vs prop <10m departure) with the same fee/BH gates; until such a feed exists in this repo, the <10m Kalshi-prop segment should be treated as unmeasured, not as edge. Separately, the flat global level departure (−0.4 to −2.2pp, both panels) is already captured by the existing global calibration and is not a TTE opportunity.

## 9. Artifacts

- Report: `research/freebuff_runs/disc016_kalshi_tte_calibration_prop_legs.md`
- Pre-registration: `research/freebuff_runs/disc016_work/PREREG.md`
- Results JSON (v3, authoritative): `research/freebuff_runs/disc016_work/disc016_results_v3.json`
- Prep: `research/freebuff_runs/disc016_work/prep_disc016.py` (F3 panel), `research/freebuff_runs/disc016_work/prep_disc016_v3.py` (consensus dedup)
- Analysis: `research/freebuff_runs/disc016_work/disc016_analysis_v3.py`; Agent37 log `research/freebuff_runs/disc016_work/agent37_run_v3b.log`, outputs `research/freebuff_runs/disc016_work/agent37_out_v3b/`
- Superseded v2 (do not use): `research/freebuff_runs/disc016_work/disc016_analysis.py`, `agent37_out/`, `agent37_out_v2/` — FBQ-033 lookup bug + bootstrap-mask bug (§1).
- Source inputs (read-only): `research/freebuff_runs/fbq950_work/bundle/quotes_compact.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`

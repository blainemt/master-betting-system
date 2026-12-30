# FBQ-FS-20261229-1749-0130 — Cross-book lead-lag (ALL): do sharp-book moves lead Kalshi game lines?

**Verdict: EDGE = False (all variants).** Sharp (Pinnacle) moves do **not** lead Kalshi prices in
pre-tip snapshots in Dec 2026. Contemporaneous moves co-move, and if anything Kalshi changes lead
the *next* sharp change (sampling-cadence confound, see Limitations). The pre-registered
train-selected "follow the stale sharp move at the real Kalshi ask" rule loses money out of sample:
**pin / main / follow / TEST roi_post_fee = −12.99%** (n=276, 15 ET dates, 177 games; date-cluster
95% CI [−26.5%, −5.6%], game-cluster CI [−23.9%, −2.6%]). Near-miss lines and the inverse side also
fail the gate (near-follow −3.66%, CI crosses 0; near-inverse −2.78%, CI crosses 0; main-inverse
−0.08%, CI crosses 0). No maker claim is made.

Research only. No bets, no trading APIs, no live-model edits, no protected SQLite DBs opened.
Compute offloaded to Agent37 Tier 2 (8 GB sandbox, job 52 s, batch `d0c29262b990487ca2bb1db4befa73fe`).

## 1. Question and pre-registered design

- **H1 (lead-lag):** Δsharp predicts next ΔKalshi mid (same sign) more than ΔKalshi predicts next Δsharp.
- **H2 (stale-price rule):** after a sharp fair-prob move of ≥X pp that Kalshi has not yet fully priced
  (stale gap ≥G pp), following the sharp direction at the **real Kalshi ask** earns positive taker ROI net of the exact Kalshi fee.
- **H3 (near-miss / inverse):** same rule on near-miss lines (Kalshi line within 2.01 pts of the sharp
  median line for NBA/NCAAB/NFL, 1.51 for NHL), and the inverse side of every rule cell.

Panel definition (inherited from lane 0082, audited below): *main* = moneyline home ticker, or the
spread/total rung closest to the median sharp book point; *near* = further rungs within the distance
threshold; *mirror/other/unmatched* excluded from rule cells. Sources: `pin` (Pinnacle), `sharp_cons`
(Pinnacle+Circle/BetOnline/lowvig/Matchbook/Betfair median, ≥2 books), `soft_cons` (retail median, ≥3 books,
calibration only). Rule sources: pin, sharp_cons.

Alignment is strictly causal backward `merge_asof`: each Kalshi tick (pre-tip only) is matched to the
last book snapshot ≤ Kalshi snapshot (≤90 min tolerance). An *entry* is the first Kalshi tick after a
new sharp snapshot (gap-to-book ≤45 min, prev-book gap ≤90 min, previous Kalshi tick before the book
snapshot). `stale_gap_pp = sign(ΔS)·(expected_mid − Kalshi_mid)` where expected_mid applies the sharp
logit move to Kalshi's pre-move mid. Takers pay the real ask (`yes_ask` if following YES, else `no_ask`)
with the exact fee `ceil(0.07·C·p·(1−p)·100)/100` on a flat $1 stake; CIs are cluster bootstraps by ET
date (B=400 grid, B=2000 selected) and by game; `p_used = max(p_date, p_game)`.

Split (ET slate dates): **train ≤2026-12-07, test ≥2026-12-08**, max date 2026-12-26. Thresholds
X∈{1.0,1.5,2.0,3.0}, G∈{0.5,1.0,2.0} are selected **on train only** (pin/main/follow, n≥20, ≥3 dates).

## 2. Data (derived, read-only; reused 0082 staging)

Staged by `fbq_fs_20261229_1353_0082_cross_book_lead_lag_stage_inputs.py` (duckdb, ET `slate_date_et`,
≤2026-12-26) and reused read-only here — no re-staging of shared data:

| Input | Rows | Coverage |
|---|---|---|
| Kalshi game ticks (quote_time_log, pregame, side=yes) | 966,608 | 37,022 tickers, 3,268 events, 541 snaps, slate 2026-12-03…26 |
| Kalshi game meta | 37,022 | NBA 132 / NCAAB 779 / NFL 39 / NHL 144 games |
| Book ticks (12 books, h2h/spreads/totals, pre-tip) | 681,544 | 799 events, slate 2026-12-01…26 |
| Historical scores | 37,350 | NBA/NCAAB/NFL/NHL through 2026-12-26 |
| results.jsonl game-line settlements | 15,099 | plus scores-derived outcomes |

**F3 gate (CoS-064 ¶2): PASS.** Full Dec-2026 coverage audit in staging: quote_time_log 616 snap files,
3,119,484 pregame rows, 69,540 unique tickers, **22 ET dates**; results.jsonl 32,206 binary rows,
**24 dates** (≥15 dates / ≥23k legs). No single-date file is used alone.

Matches: Kalshi→book events **617 games** (NBA 132/132, NFL 39/39, NHL 144/144 exact date+team codes
within 120 min; NCAAB 302/779 fuzzy names — book coverage is only 383 NCAAB events). Kalshi→scores 1,087
games; score-derived vs results.jsonl outcomes agree **100%** on 14,590 overlapping tickers. Settled
tickers 36,830/37,022. Panels (tickers): main 1,846, near 1,750, mirror 617, other 17,729, unmatched 15,080.
Matched Kalshi tick rows 552,221; valid-quote (both sides, spread ≤5¢) 447,843 (81.1%).

Books are de-vigged two-way per snapshot; h2h fair = normalized q_home; spreads/totals implied means use
normal inversion with **train-only sigmas** (≤2026-12-07 ET; see §7): NBA spread σ=15.92/total σ=20.03,
NCAAB 18.06/19.14, NFL 14.21/13.74 (total σ from score totals), NHL 2.60/2.33.

## 3. Lead-lag correlations and VAR (main panel, pin)

Per-ticker Δ correlations (means over tickers, game-cluster t):

| Metric | ALL mean corr | p | NCAAB | NBA |
|---|---|---|---|---|
| corr(ΔK_t, ΔS_{t−1}) — sharp leads | **−0.012** | 0.25 | −0.020 | −0.013 |
| corr(ΔK_t, ΔS_t) — contemporaneous | +0.113 | 2.8e-19 | +0.187 | +0.092 |
| corr(ΔK_t, ΔS_{t+1}) — Kalshi leads | **+0.140** | 1.5e-17 | +0.255 | +0.091 |

sharp_cons agrees: sharp-leads −0.015 (p=0.08), contemporaneous +0.108, Kalshi-leads +0.099.

VAR on aligned 30-min changes (full; test-period OLS is the same signs):
ΔK_t ~ ΔS_t **+0.130** (t=5.9), ΔS_{t−1} **−0.061** (t=−4.1, p=5e-5) — a lagged sharp move predicts a
small *opposite* Kalshi move (already-priced / reversal), not continuation. Test period: contemp +0.139,
lag −0.058 (p=4e-4). ΔS_t ~ ΔK_{t−1} **+0.185** (t=7.4; test +0.209) — Kalshi changes positively predict
the next book change. Contemporaneous coefficients (+0.13…+0.16) dominate. **H1 is rejected**: there is
no positive sharp→Kalshi lead at this sampling cadence; the Kalshi-leads coefficient likely reflects
denser Kalshi ticks vs sparser book snapshots (see Limitations), so it is not tradable either.

## 4. Event study: sharp moves ≥2 pp (pin entries, main)

n=421 entries, 20 dates, mean |ΔS|=3.25 pp. By the first Kalshi tick after the new book snapshot,
mean signed Kalshi move is already **+2.94 pp** vs expected +3.25 pp; mean stale gap only **+0.30 pp**;
40.6% of entries are already priced (gap ≤0) and only 17.1% are still ≥2 pp behind. Next-Kalshi-tick
signed move averages **+0.06 pp** (≥+0.5 pp same-direction in 18.8%). Near panel (n=420): stale gap
+0.52 pp, next move +0.05 pp — same conclusion. Kalshi does not systematically lag a sharp move by
45 minutes; it has usually caught up within the alignment window, and the residual is fee-sized noise.

## 5. Calibration at fixed T−30 entry (sharp fair vs Kalshi mid)

| Source/panel (test) | n | Brier skill vs Kalshi mid | p (cluster) | ECE sharp / mid |
|---|---|---|---|---|
| pin main | 1,181 | +0.21% | 0.40 | 0.016 / 0.011 |
| sharp_cons main | 1,210 | +0.14% | 0.55 | 0.018 / 0.010 |
| soft_cons main | 1,221 | +0.07% | 0.78 | 0.024 / 0.011 |
| pin near | 1,176 | **−0.10%** | 0.80 | 0.014 / 0.017 |
| sharp_cons near | 1,180 | −0.15% | 0.72 | 0.007 / 0.017 |

Sharp fair probabilities are statistically indistinguishable from Kalshi mid on main lines (tiny
positive skill, never significant) and slightly *worse* on near lines. Calibration bins are well
behaved (e.g. pin main full: pred 0.47→obs 0.46, 0.53→0.55, 0.75→0.77).

Logistic OOS (train ≤Dec 7 → test ≥Dec 8, main panel, pin): MID-recalibrated Brier skill **−0.50%**,
MID+PIN −0.08%, MID+PIN+MOVE −0.68%, MID+sharp_cons −0.27% — adding sharp level or its recent move
**hurts** OOS vs the Kalshi mid itself (all p≥0.28). This independently rejects H2's premise at T−30.

## 6. Rule grid and the confirmatory OOS test

Train selection (pin/main/follow, train n≥20): **X=1.5, G=0.5, train roi_post = +15.4% but n=21**
(5 dates, 15 games; date CI [−28.9%, +40%]). Note the train window in this Dec-only staging is only
Dec 3–7 (5 slate dates; test has 15), so *every* train rule cell is tiny (strict cells n=5–13).
The loosest thresholds (X=1.0, G=0.5) are the most populated and all fail OOS:

| Selected rule TEST | n / dates / games | hit vs ask | roi_pre | **roi_post_fee** | CI date | CI game |
|---|---|---|---|---|---|---|
| **pin main follow (PRIMARY)** | 276 / 15 / 177 | 46.7% / 50.4¢ | −9.50% | **−12.99%** | [−26.5%, −5.6%] | [−23.9%, −2.6%] |
| pin main inverse | 276 / 15 / 177 | 53.3% / 50.7¢ | +3.89% | −0.08% | [−7.8%, +14.2%] | [−10.6%, +10.8%] |
| pin near follow | 279 / 15 / 137 | 51.3% / 51.8¢ | +0.08% | −3.66% | [−11.2%, +4.9%] | [−17.0%, +9.8%] |
| pin near inverse | 279 / 15 / 137 | 48.7% / 49.5¢ | +1.13% | −2.77% | [−11.0%, +9.0%] | [−16.6%, +11.7%] |
| sharp_cons main follow | 337 / 15 / 213 | 51.6% / 51.6¢ | −0.49% | −4.24% | [−13.9%, +0.4%] | [−13.7%, +0.2%] |
| sharp_cons main inverse | 337 / 15 / 213 | 48.4% / 49.8¢ | −4.69% | −8.38% | [−16.3%, +1.5%] | [−18.2%, +1.5%] |

Primary Holm p = 1.0. By sport (pin main follow, test): NBA −20.6% (n=54), NCAAB −10.7% (n=182),
NHL −15.2% (n=34), NFL −0.9% (n=6) — uniformly negative, no hidden sport pocket. Inverse is not
tradable either: fees/spread consume the mirror image (main-inverse ≈ 0% pre-fee +3.9% → post-fee −0.1%).

**Exploratory (not confirmatory):** strict grid cells (X≥2–3 and/or G=2) show positive *test* ROI —
e.g. pin main follow X=3,G=2: +16.5% (n=34, CI-date [−13%, +47%]); pin near follow X=1.5,G=2: +17.1%
(n=86, CI-date barely >0 but CI-game <0). None is Holm-significant (0/288 rule-grid cells), their
train cells had n=5–13, and picking them now would be test-set selection. They are recorded in the
ledger as hypotheses for a *future* fresh OOS window (Jan 2027+), not as an edge today.

## 7. Multiple testing, leakage, guardrails

**Ledger:** 498 variants counted (`..._multiple_testing_ledger.csv`): calibration 18, model 4,
lead-lag corr 48, VAR 72, event-study 30 (descriptive, no p), rule grid 288, selected-rule 24,
selected breakdowns 14. Of 468 with p-values, 61 are Holm-significant — **all** in lead-lag/VAR
(contemporaneous and Kalshi-leads terms); **0** calibration, model, or rule cells survive Holm.

**Leakage checks (all computed, not asserted):**

| Check | Result |
|---|---|
| Kalshi snap < tip | 100% of 552,221 matched rows; book snap < commence 100% of 681,544 |
| Max ET slate date | 2026-12-26 (cutoff respected; ET dates everywhere, no UTC `[:10]` slicing on joins) |
| Sigma | train-only (≤2026-12-07); 0082 used full-period scores — fixed here |
| Panel definition | median sharp point over full pregame (known only at tip) — used only as stratification; earliest-vs-median points agree within 0.51 pt in 78.6% of event/markets |
| Alignment | backward merge_asof only; entries require prior Kalshi tick strictly before the book snapshot |
| Outcome agreement | scores vs results.jsonl 100% (n=14,590) |
| Threshold selection | train dates only (≤Dec 7); test evaluated once at the selected X,G |

**Guardrails (CoS-064/108):** (1) No synthetic-ask ROI: taker ROI uses only real `yes_ask/no_ask`
(spread ≤5¢) with exact ceil fees; `translated_main_fair` is never touched; zero rule cells claim EDGE.
(2) ET slate-date joins + full F3 coverage (§2) — not a single-date slice. (3) Maker: **no maker-priced
ROI/EDGE is claimed**, so the FBQ-400 fill-conditional adverse-selection simulator is correctly not
triggered; any future maker version must run it against `fbq404_work/shadow_sim.parquet`. Compute was
offloaded to Agent37 (control plane only staged/copied ≤11 MB outputs and ran a <512 MB match debug).

**Bugs found in the unfinished 0082 script and fixed for 0130** (each reproduced on Agent37):
date-object vs string keys made *all* Kalshi↔book matches 0 → ET strings normalized (matches now
132/132 NBA etc.); tick/meta `line` merge suffixes (`line_x/line_y`) erased the processed line →
coalesced; pandas-3 `merge_asof` dtype strictness (float vs int ns) → int64 casts; groupby-object
assignment `gt["next_k_mid"]` → direct column copy; missing SECTION_9 tail → outputs/Holm/verdict
written here. The 0082 staging inputs themselves were sound and are reused unchanged.

## 8. Limitations

1. **Train/test imbalance:** Dec-only staging gives 5 train slate dates (Dec 3–7) vs 15 test dates, so
   train-selected thresholds rest on n=21 — the confirmatory failure is decisive, but threshold
   *search* is underpowered. A Jan-2027 replication with a longer train window is the right follow-up
   for the strict-cell hypotheses in §6.
2. **Sampling cadence:** book snapshots are sparser than Kalshi quote ticks; lag-1 coefficients partly
   measure *when each venue is sampled*, not pure information flow. The contemporaneous co-movement
   and the event-study stale-gap (≈0.3 pp) are cadence-robust evidence against a tradable lag.
3. **Panel look-ahead (stratification only):** main/near uses the full-window median book point;
   entry-time signals (ΔS, stale gap, asks) are all causal, but panel membership is not known at entry.
4. NCAAB book coverage is partial (302/779 Kalshi games matched); NFL test rule cells are tiny (n=6).
5. Sigma is a single normal per sport/market (train-only); spread/total fair probs near the tails are
   approximations — calibration (§5) shows they are adequate at T−30 for main lines.

## 9. Files and reproduction

- Script: `research/freebuff_runs/fbq_fs_20261229_1749_0130_cross_book_lead_lag.py`
- This report: `FBQ-FS-20261229-1749-0130_cross_book_lead_lag.md`; machine summary `..._cross_book_lead_lag.json`
- Ledger: `..._cross_book_lead_lag_multiple_testing_ledger.csv` (498 variants, Holm/BH columns)
- Variant summary: `..._cross_book_lead_lag_variant_summary.csv` (selected-rule cells)
- Raw Agent37 outputs (calibration/VAR/event/grid/OOS preds): `fbq_fs_20261229_1749_0130_work/agent37_out5/000/output/`

Reproduce (off-box): `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1749_0130_cross_book_lead_lag.py --parallel 1 --memory 8 --timeout 3600 --pip numpy --pip pandas --pip scipy --pip pyarrow --input research/freebuff_runs/fbq_fs_20261229_1353_0082_cross_book_lead_lag_work/inputs --output-dir <new_dir>`

**Bottom line:** in Dec 2026 pre-tip data, Kalshi game lines already reflect sharp-book moves by the
first post-move tick; following residual sharp moves at real asks loses −13% OOS after fees, the inverse
breaks even at best, and near-miss lines offer no exception. Do not deploy a sharp-lead-lag taker rule.

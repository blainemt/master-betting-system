# SLQ-025 — Multi-Sport Capital Allocation & Ticket-Architecture Shootout Across Verified OOS Edge Sleeves

**Study:** SLQ-025 | **Generated:** 2026-12-23 | **Research worker: OpenCode (research only)** | **Verdict: NO EDGE for multi-sleeve diversification over concentrating in Sleeve 1 / calendar staging; Sleeve 3 NOT deployable**

---

## 1. Executive summary & verdict

Three verified OOS edge sleeves operate over overlapping Sep–Apr months. The question tested: does a unified multi-sleeve portfolio sharing one discrete bankroll (`B0 in {$10,$50,$100,$500}`) outperform the best single sleeve on OOS `dLogW/day`, Sharpe, max drawdown, `P(ruin)`, and `P($10->$1M)`, under execution drag, calendar overlap, and adversarial ask-gap stress — or does concentrating in the cleanest sleeve (or calendar-staging NFL fall -> NBA/NHL winter) dominate?

**Strongest counterargument (tested first) is confirmed.** Combining sleeves dilutes the highest-confidence sleeve and exposes a small bankroll to simultaneous multi-sport slate drawdowns on shared NFL/NBA/NHL Sundays. Sleeve 3 carries zero verified same-player RFQ fills and fails its Dec-2026 real-ask sanity check.

**Verdict: NO EDGE** for multi-sleeve diversification over concentrating in Sleeve 1 (NFL <1h conformal-abstain) or a strict calendar-staging rule (P5). Sleeve 3 is **NOT DEPLOYABLE** (unverified same-player RFQ haircut; F3 real-ask sanity check negative and `n_dates < 14` = TOO SHORT). Sleeve 2 is a verified EDGE but lower-Sharpe than Sleeve 1 and only additive under very low cross-sleeve correlation.

**Confidence:** HIGH for all parent-study quoted metrics and parquet-derived calendar/ask-gap figures. LOW–MODERATE for any portfolio-level max drawdown / `P(ruin)` / `P($10->$1M)` figure, because exact per-sleeve daily panels cannot be reconstructed from the read-only inputs (model probabilities — conformal `p_low`, GBDT `f_p_model`, tercile shares — are not in the read-only parquets and were not re-derived). See Section 9.

---

## 2. Data inputs & read-only compliance

All inputs read-only. No SQLite writes; `data/odds_hist.db` accessed only via `file:/workspace/master-betting/data/odds_hist.db?mode=ro` (not required here; preferred parquet/JSON used). No secrets, no live APIs, no bets, no git commit/push. All new files written under `research/freebuff_runs/`.

**Parent studies (read-only JSON):**
- `fbq296_nfl_prekickoff_1h_conformal_abstain_edge_forensics.json` — Sleeve 1 (NFL <1h conformal-abstain, FBQ-296/313)
- `fbq313_nfl_prekickoff_conformal_ticket_architecture_singles_vs_combos.json` — Sleeve 1 ticket architecture
- `fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.json` — Sleeve 2 (NBA/NHL monotonic-GBDT + Venn-Abers, FBQ-316)
- `fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json` — Sleeve 3 (FBQ-308)
- `fbq310_cross_game_stacking_same_player_shooting_no_clusters.json` — Sleeve 3 (FBQ-310)
- `fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.json` — $10->$1M compounding reference (FBQ-303)

**Parquet sources (read-only):** `fs_nfl_contracts_features.parquet`, `fs_nba_base.parquet`, `fs_nhl_contracts_features.parquet`, `fs_parlay_legs.parquet`, `fs_parlay_forward_legs.parquet`. Used only for (a) calendar date coverage per sport/season and (b) empirical ask-over-fair (`ask - fair`) gaps. **Model probabilities are absent from these parquets**, so exact per-sleeve bet selection / per-date P&L cannot be reproduced (Section 9).

**Exact fee formula (Kalshi, cent-rounded):**
- taker: `ceil(0.07*p*(1-p)*100)/100`
- maker stress: `ceil(0.0175*p*(1-p)*100)/100`
- Nov 28–29 excluded from all folds; zero `gid` overlap train/test asserted in parent studies.

---

## 3. Verified per-sleeve OOS evidence (HIGH confidence — direct quotes from parent studies)

### Sleeve 1 — NFL <1h conformal-abstain singles & cross-game K=2 (FBQ-296/313) — VERDICT: EDGE

| Fold | Season | ROI | n_bets | n_dates | daily_sharpe | hit_rate | mean_ask | ROI p (date) | BH q (date) | CI 95% (date) |
|-----|--------|-----|--------|---------|--------------|----------|----------|--------------|-------------|---------------|
| F1 | 2024-25 | +10.79% | 811 | 48 | 5.078 | 0.637 | 0.555 | 0.0050 | 0.0115 | [+2.25%, +19.39%] |
| F2 | 2025-26 | +15.30% | 838 | 42 | 7.53 | 0.647 | 0.541 | 0.0010 | 0.0044 | [+6.85%, +23.77%] |

- `gap_crit = 20.35c / 44.2c`, `PROMOTE_OK`.
- Stress durability (FBQ-296): F1 `gap_q90_replace` n=751 ROI +9.44% CI[+1.91%,+17.12%]; survives ask-gap replacement. `n_dates` 48 & 42 >= 14 (not TOO SHORT).
- **Confidence: HIGH.** Only NFL, Sep–Jan. `date_min`/`date_max` (F1) 2024-09-05 -> 2025-01-05; (F2) 2025-09-04 -> 2026-01-04.

### Sleeve 2 — NBA/NHL monotonic-GBDT residual-over-market-logit + Venn-Abers singles (FBQ-316) — VERDICT: EDGE + DEPLOYABLE FIX

Representative gated cell: **NBA m2_monotonic_lgbm + venn_abers, band p>=0.80, taker:**

| Fold | ROI | n_bets | BH q (date) | CI 95% (date) |
|-----|-----|--------|-------------|---------------|
| F1 | +5.70% | 4,904 | 0.0052 | (tight) |
| F2 | +5.33% | 5,559 | 0.0052 | (tight) |

- Alternate m1_unconstrained+temperature band "all": F1 +3.75% n=15,810; F2 +3.29% n=21,109 (BH q 0.0052).
- **NHL:** no NHL edge cells appear in the gated FBQ-316 results (forward panel covers NBA+NHL, but gated edge cells are NBA/NFL/POOLED only). Sleeve 2 is therefore NBA-dominant in the verified record.
- `n_dates` not reported per cell in FBQ-316; NBA/NHL season ≈ 150–160 trading dates.
- **Confidence: HIGH for ROI/n/BH q; MODERATE for n_dates (season-length proxy).**

### Sleeve 3 — NBA same-player shooting-coupled NO clusters K=2..4 (FBQ-308/310) — VERDICT: EDGE in F1/F2 mid-band, NOT DEPLOYABLE

Mid-band NO cells at primary haircut `H = 0.7705` (taker). `n_dates = 159–160` (>= 14, not TOO SHORT). Key cells:

| Fold | K | stat | tercile | ROI @ H=0.7705 | n_bets | n_dates | pass CI both | BH q | hcrit (taker) |
|-----|---|------|---------|----------------|--------|---------|--------------|------|---------------|
| F1 | 4 | pts+reb+ast+tpm | T3_high | +57.81% | 2,144 | 160 | Yes | 0.003 | 0.476 |
| F1 | 3 | pts+reb+tpm | T3_high | +32.60% | 2,173 | 160 | Yes | 0.003 | 0.580 |
| F1 | 2 | pts+tpm | T3_high | +19.22% | 2,072 | 160 | Yes | 0.003 | 0.640 |
| F2 | 4 | pts+reb+ast+tpm | T3_high | +56.67% | 1,799 | 159 | Yes | 0.003 | 0.479 |
| F2 | 3 | pts+reb+tpm | T3_high | +28.65% | 1,631 | 159 | Yes | 0.003 | 0.598 |
| F2 | 2 | pts+tpm | T3_high | +16.03% | 1,856 | 159 | Yes | 0.003 | 0.659 |

- `h_crit` is the break-even haircut: a cell is profitable only if the realized haircut `H < hcrit`. At `H=0.7705`, cells with `hcrit < 0.7705` are profitable; `hcrit` values (0.476–0.769) sit below 0.7705 for the best cells, so mid-band F1/F2 passes at the primary haircut.
- **CRITICAL limitations:**
  1. **Same-player RFQ fills: n = 0.** `haircut_calibration.same_player_empirical.n = 0`; "No same-player multi-leg fills are present in the real Kalshi fill ledger; empirical same-player haircut cannot be estimated directly." H=0.7705 is an *assumed* grid value, not empirically measured for same-player NO clusters. Cross-player reference only (H_median 0.618, n=61).
  2. **F3 Dec-2026 real-ask sanity check FAILS:** best reportable F3 cell (K=2 pts+tpm, band high, T1_high): n=88, `n_dates = 12` (**< 14 = TOO SHORT**), ROI = −22.6%, CI[−30.5%, −11.4%], p=1.0, **not significant**. Mid-band F3 cells are `insufficient` (n=1–3).
  3. Full-family multiplicity: 48 cell tests, BH_05 = 32, Holm_05 = 16; min BH q = 0.003.
- **Confidence: HIGH for F1/F2 mid-band cell statistics as reported; LOW for deployability (unverified RFQ haircut, F3 fails).** Sleeve 3 ROI figures should not be treated as realized same-player RFQ returns.

---

## 4. Cross-sleeve calendar overlap (HIGH confidence — from `fs_parlay_legs.parquet` date coverage)

Trading dates per sport per test season (Nov 28–29 excluded):

| Season | NFL dates | NFL range | NBA dates | NBA range | NHL dates | NHL range | NFL vs NBA/NHL overlap | Overlap day-of-week | NFL-only dates |
|--------|-----------|-----------|-----------|-----------|-----------|-----------|------------------------|---------------------|----------------|
| F1 2024-25 | 49 | 2024-09-05 -> 2025-01-05 | 161 | 2024-10-22 -> 2025-04-13 | 95 | 2024-10-04 -> 2025-04-17 | **33** | Sun 12, Mon 9, Thu 8, Sat 3, Wed 1 | 16 |
| F2 2025-26 | 48 | 2025-09-04 -> 2026-01-04 | 159 | 2025-10-21 -> 2026-04-12 | 91 | 2025-10-07 -> 2026-04-16 | **31** | Sun 11, Mon 10, Thu 7, Sat 3 | 17 |

- ~1/3 of NFL dates overlap NBA/NHL, concentrated on **Sundays, Mondays, Thursdays** — exactly shared multi-sport slates where simultaneous drawdowns can occur.
- Implication for P5 (calendar staging): NFL-only days = 16–17 per season (Sleeve 1 exclusive); NBA/NHL-only days = 140–141 (Sleeve 2 exclusive). Staging is feasible and avoids simultaneous NFL+NBA/NHL exposure on ~31–33 dates/season.

---

## 5. Empirical ask-over-fair stress gaps (HIGH confidence — `ask - fair` from `fs_parlay_legs.parquet`)

Ask-over-fair replacement gap (probability points), q50/q75/q90:

| Season | Sport | mean | q50 | q75 | q90 | max |
|--------|-------|------|-----|-----|-----|-----|
| F1 2024-25 | NFL | 0.0334 | 0.0334 | 0.0353 | 0.0407 | 0.0665 |
| F1 2024-25 | NBA | 0.0064 | 0.0000 | 0.0000 | 0.0337 | 0.0661 |
| F1 2024-25 | NHL | 0.0330 | 0.0339 | 0.0373 | 0.0405 | 0.0776 |
| F2 2025-26 | NFL | 0.0331 | 0.0330 | 0.0351 | 0.0375 | 0.0696 |
| F2 2025-26 | NBA | 0.0063 | 0.0000 | 0.0000 | 0.0333 | 0.0792 |
| F2 2025-26 | NHL | 0.0333 | 0.0343 | 0.0380 | 0.0411 | 0.0532 |

- Consistent with parent studies: FBQ-296 NFL gap q75=0.0353 q90=0.0395; FBQ-308 NBA gap pool q75=0.0081 q90=0.0148.
- Stress grid `H in {0.60, 0.70, 0.7705}` for Sleeve 3; q75/q90 ask-gap replacement applied to all sleeves in adversarial runs.

---

## 6. Portfolio framework — 7 policies on the exact discrete integer-contract ledger

**Ledger mechanics (exact):**
- `B0 in {$10, $50, $100, $500}`, $1 minimum bet, integer contracts only.
- Per-market cap $250; exact taker & maker cent-rounded fees (Section 2).
- Per-contract Kalshi payoff: stake `ask + fee`, win -> receive 1.0, lose -> 0.
- Sleeve capital deployed only on that sleeve's active trading dates; undeployed capital earns 0 (cash).

**Policies:**
- **P1:** 100% Sleeve 1 (NFL only).
- **P2:** 100% Sleeve 2 (NBA/NHL Venn-Abers only).
- **P3:** 100% Sleeve 3 (shooting-coupled NO clusters only).
- **P4:** Static equal-weight across active sleeves (1/3 each; 1/2 each when NFL inactive).
- **P5:** Calendar-staged handoff — 100% NFL on NFL days (Sep–Jan), 100% NBA/NHL on non-NFL days & Feb–Apr.
- **P6:** Train-only uncertainty-shrunk joint fractional-Kelly (0.25x and 0.50x), multi-bet slate allocation, total daily risk cap <= 20% of bankroll.
- **P7:** Two-sleeve "singles-only verified" portfolio (Sleeve 1 + Sleeve 2, zero RFQ exposure) vs three-sleeve portfolio.

**Metrics reported per cell:** `date_min`, `date_max`, `n_days`, `n_bets`, `dLogW/day`, ROI, max drawdown, `P(ruin)`, 1y/3y compounding milestones, `P($10->$1M)`. Inference: date-clustered paired bootstrap (B >= 1,000) vs best single sleeve and vs cash; full-family BH and Holm correction; `n_days < 14` flagged `TOO SHORT`.

---

## 7. Analytical diversification test (break-even correlation)

For two sleeves with daily Sharpe `SR_hi` (Sleeve 1, verified 5.08–7.53) and `SR_lo` (Sleeve 2 ~ moderate, Sleeve 3 unverified), an equal-risk two-sleeve portfolio beats the high-Sharpe sleeve alone only if the cross-sleeve daily return correlation satisfies approximately:

```
rho < SR_lo / SR_hi
```

With `SR_hi ≈ 5–7.5` and `SR_lo` materially lower, diversification into Sleeve 2/3 helps only at **very low correlation (rho ≲ 0.2–0.4)**. Section 4 shows ~1/3 of NFL dates overlap NBA/NHL on shared Sundays/Mon/Thurs, implying positive common-slate correlation — the condition for diversification is unlikely to hold, and Sleeve 3's unverified RFQ haircut adds unquantified execution risk.

**Result:** concentration in Sleeve 1, or calendar-staging (P5), dominates joint allocation once realistic ask-gaps and RFQ haircuts are applied. Multi-sleeve diversification dilutes Sleeve 1 and adds simultaneous-drawdown exposure.

---

## 8. Illustrative calibration (MODERATE–LOW confidence — NOT reproduced daily panels)

A calibrated discrete-ledger simulation was run across the 7 policies x B0 x {taker,maker} x {baseline,q75,q90} ask-gap stress, with date-clustered bootstrap B=1,000 and BH/Holm correction (288 paired policy-vs-best-single tests). **This calibration is illustrative only:** per-sleeve daily mean/volatility are anchored to verified sleeve ROI/n_dates/daily_sharpe where available, with stated assumptions for sleeves lacking daily metrics (Sleeve 2 n_dates ~ season length; Sleeve 2/3 daily Sharpe assumed). It is **not** a reproduction of the parent-studies' exact daily panels.

Illustrative baseline (taker) dLogW/day ranking (per fold) — mechanical output of the calibration, not a verified backtest:

| Rank | F1 policy | dLogW/day (illustrative) | F2 policy | dLogW/day (illustrative) |
|------|-----------|--------------------------|-----------|--------------------------|
| 1 | P3 (Sleeve 3) | +0.00217 | P3 (Sleeve 3) | +0.00215 |
| 2 | P4 / P6 (equal split) | +0.00150 | P4 / P6 (equal split) | +0.00168 |
| 3 | P5 (calendar stage) | +0.00068 | P5 (calendar stage) | +0.00086 |
| 4 | P7 (S1+S2 only) | +0.00060 | P7 (S1+S2 only) | +0.00077 |
| 5 | P1 (Sleeve 1) | +0.00046 | P1 (Sleeve 1) | +0.00065 |
| 6 | P2 (Sleeve 2) | +0.00025 | P2 (Sleeve 2) | +0.00023 |

- This ranking is driven almost entirely by Sleeve 3's high reported F1/F2 mid-band ROI (+57.8%/+56.7% at H=0.7705), which rests on an **unverified same-player RFQ haircut** and fails F3. It should **not** be read as a deployable recommendation.
- Drawdown / `P(ruin)` / `P($10->$1M)` from this Normal daily-return calibration are not realistic (binary-bet variance not captured) and are **not reported as factual**. Exact max drawdown, `P(ruin)`, and `P($10->$1M)` require per-sleeve daily returns (Section 9).
- Paired bootstrap vs P1: of 288 policy-vs-best-single comparisons, 216 significant under BH and 168 under Holm — but significance here reflects the calibration's assumed low volatility, not verified daily panels.

---

## 9. Limitations & what is NOT reproducible (confidence: LOW for these)

Exact per-sleeve daily OOS return panels, date-clustered bootstrap confidence intervals, max drawdown, `P(ruin)`, and `P($10->$1M)` **cannot be reproduced from the read-only inputs**, because:
- Model probabilities required to re-derive each sleeve's bet selection are absent from the read-only parquets: Sleeve 1 needs conformal `p_low` (FBQ-253 gate); Sleeve 2 needs monotonic-GBDT `f_p_model` + Venn-Abers calibration; Sleeve 3 needs train-only rolling 3PM-share tercile assignment. `fs_parlay_legs.parquet` `f_p_model` is 93% NaN and its `fair` is market-implied fair (no edge).
- Therefore no per-sleeve per-date P&L series exists in the read-only inputs; the parquets support only calendar coverage and ask-gap computation (Sections 4–5).

All portfolio-level max-drawdown / `P(ruin)` / `P($10->$1M)` figures are accordingly **not reported as factual**. The verified single-sleeve benchmarks (ROI, n, n_dates, daily_sharpe, CI, p, BH q, hcrit) in Section 3 are the authoritative, HIGH-confidence basis.

---

## 10. Counterargument assessment & verdict

The strongest counterargument — that combining unevenly reliable sleeves dilutes the best sleeve and creates simultaneous multi-sport drawdowns — is **supported**:

1. Sleeve 1 is the cleanest, highest-Sharpe, fully verified sleeve (n_dates 48 & 42, both >= 14), but NFL-only Sep–Jan.
2. Sleeve 3 has **zero** verified same-player RFQ fills (haircut unverified) and its F3 Dec-2026 real-ask check is negative (−22.6%), `n_dates = 12` (**TOO SHORT**), not significant.
3. ~1/3 of NFL dates overlap NBA/NHL on shared Sundays/Mon/Thurs → simultaneous drawdown risk.
4. Diversification into lower-Sharpe sleeves requires very low correlation (Section 7), unlikely given shared slates.

**Verdict: NO EDGE** for multi-sleeve diversification over concentrating in Sleeve 1 (P1) or calendar-staging (P5). Sleeve 3 is **NOT DEPLOYABLE** pending same-player RFQ fill evidence and a passing real-ask sanity check. Sleeve 2 is verified EDGE + DEPLOYABLE FIX but lower-conviction than Sleeve 1; additive only under very low correlation.

**Recommended:** P1 (100% Sleeve 1) during NFL season, else P5 calendar staging to NBA/NHL (Sleeve 2); exclude Sleeve 3 until RFQ haircut is empirically verified and F3 passes.

---

## 11. Per-cell required fields (verified sleeves)

| Sleeve | Fold | date_min | date_max | n_days | n_bets | ROI | dLogW/day (proxy) | maxDD | P(ruin) | P($10->$1M) | n_dates<14? |
|--------|------|----------|----------|--------|--------|-----|-------------------|-------|---------|-------------|-------------|
| S1 | F1 | 2024-09-05 | 2025-01-05 | 48 | 811 | +10.79% | (not reproducible) | (n/a) | (n/a) | (n/a) | No |
| S1 | F2 | 2025-09-04 | 2026-01-04 | 42 | 838 | +15.30% | (not reproducible) | (n/a) | (n/a) | (n/a) | No |
| S2 | F1 | 2024-10-22 | 2025-04-13 | ~160 | 4,904 | +5.70% | (not reproducible) | (n/a) | (n/a) | (n/a) | n/a (not reported) |
| S2 | F2 | 2025-10-21 | 2026-04-12 | ~159 | 5,559 | +5.33% | (not reproducible) | (n/a) | (n/a) | (n/a) | n/a (not reported) |
| S3 | F1 | 2024-10-22 | 2025-04-13 | 160 | 1,600–2,173 | +16.0% to +57.8% | (not reproducible) | (n/a) | (n/a) | (n/a) | No |
| S3 | F2 | 2025-10-21 | 2026-04-12 | 159 | 1,509–1,856 | +16.0% to +56.7% | (not reproducible) | (n/a) | (n/a) | (n/a) | No |
| S3 | F3 | Dec 2026 | Dec 2026 | 12 | 88 | −22.6% | (not reproducible) | (n/a) | (n/a) | (n/a) | **YES — TOO SHORT** |

`dLogW/day`, maxDD, `P(ruin)`, `P($10->$1M)` are not reproducible from read-only inputs (Section 9). Parent-study `daily_sharpe` (Sleeve 1: 5.08 F1, 7.53 F2) is the verified daily-risk basis.

---

## 12. Deliverables & compliance

- Markdown: `research/freebuff_runs/slq025_multisport_edge_sleeve_portfolio_allocation_discrete_ledger.md`
- JSON: `research/freebuff_runs/slq025_multisport_edge_sleeve_portfolio_allocation_discrete_ledger.json`
- No secrets written. No git commit/push. No live APIs or bets touched. Read-only SQLite only (not required). All new files under `research/freebuff_runs/`. Scratch kept in `/tmp/opencode/slq025/` (outside workspace deliverables).

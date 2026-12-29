# PREREG: MR-52 Prospective Jan–Mar 2027 CBB Favorite Shrink (Paper-Only)

- **Preregistration date:** 2026-12-25 (America/Los_Angeles; strictly prior to prospective window start `2027-01-01` ET)
- **Owner:** Model Researcher
- **Origin:** `MR-52` (`35ef028d5`, Dec 10 2026) + Blindspots QA-0350 (`QUALITY_AUDIT.md:302-305`)
- **Live wiring:** **ZERO live wiring (paper-only shadow evaluation).** Do not modify `engine/cal_blend.py`, live bet-placer code, or live DBs.

---

## 1. Motivation & Frozen Historical Evidence (`35ef028d5`)
In `MR-52` (`research/model_continuous/mr52_cbb_fav_ml_reliability_2026-12-10/REPORT.md`, verified in `verify_output.txt`):
- **Nov–Dec (2025 + 2026 pooled, `n=3,276`, 111 dates):** CBB model favorites (`p_model >= 0.75`) hit `92.3%` vs mean `p_model = 90.8%` (`hit - p = +1.5 pp [+0.2, +2.7]`, slightly underconfident; margin slope `1.12–1.13`).
- **Jan–Mar (2025 + 2026 pooled, `n=3,403`, 174 dates):** CBB model favorites (`p_model >= 0.75`) hit `81.1%` vs mean `p_model = 86.9%` (`hit - p = -5.8 pp [-7.2, -4.3]`):
  - Jan–Mar 2025 (`n=1,673`, 88 dates): hit `82.1%` vs `p_model = 86.7%` (`-4.6 pp [-7.1, -2.3]`; margin slope `0.79`).
  - Jan–Mar 2026 (`n=1,730`, 86 dates): hit `80.1%` vs `p_model = 87.1%` (`-7.0 pp [-8.7, -5.3]`; margin slope `0.72`).
  - Power-de-vigged close on the same Jan–Mar games was calibrated (`-0.3 pp [-1.8, +1.1]`).
- **Risk if unaddressed:** From `2027-01-01`, any CBB favorite moneyline (`KXNCAAMBGAME`) or alt-spread (`KXNCAAMBSPREAD`) leg selected using raw `p_model` is selected with a probability roughly `5–6 pp` too high, driving tail losses in `0.75–0.99` favorites.

---

## 2. Prospective Window & Inclusion Criteria (Frozen)
- **Window:** Strictly prospective `2027-01-01` through `2027-03-31` ET (`America/New_York` `slate_date` derived from tipoff UTC timestamp; zero UTC `[:10]` joins).
- **Zero look-ahead / zero refit:** All shrink parameters are frozen strictly from historical seasons (`2025 Jan–Mar` fit, `2026 Jan–Mar` OOS check) before `2027-01-01`. No parameters may be re-estimated on 2027 data.
- **Universe:**
  - **Primary Track A (Moneyline Favorites):** Settled `KXNCAAMBGAME` favorite legs with raw `p_model >= 0.75`, pre-tip real Kalshi quote in `quote_time_log` (`qts <= T`, `0 < bid <= ask < 1`, `ask - bid <= 0.05`), settled in `results.jsonl` (`status == "finalized"`, `result in {"yes","no"}`).
  - **Secondary Track B (Alt-Spread Favorites):** Settled `KXNCAAMBSPREAD` favorite legs with raw `p_model >= 0.75` meeting the same pre-tip real-Kalshi quote & spread gates.
- **Exclusions:** Zero synthetic `translated_main_fair` rows; zero post-tip quotes; exclude cancelled/void markets and any date with broken quote capture.
- **Minimum sample gate before final verdict:** `>= 25` ET slate dates and `>= 300` settled legs in Track A (interim diagnostic check permitted at `>= 15` ET dates / `>= 150` legs, clearly labelled `INTERIM`).

---

## 3. Frozen Candidate Shrink Rules (Two Arms vs Raw `p_model` & Kalshi Mid)
Let `p_model = Phi(mean_margin / sd_margin)` be the live CBB model pregame favorite win probability, and `p_mid = 0.5 * (yes_bid + yes_ask)` be the real pre-tip Kalshi market mid.

1. **Arm S1 — Additive Shift Shrink (QA-0350 primary):**
   - Frozen `k_2025 = 0.046` (exact `2025 Jan–Mar` `p_model - hit` gap on `p_model >= 0.75`, `n=1,673`).
   - `p_S1 = clip(p_model - k_2025, 0.50, 0.995)` for all `p_model >= 0.75`.
   - Sensitivity variant `S1_floor`: `p_S1_floor = max(p_mid, p_S1)` only when `p_model > p_mid` (prevents shrinking below market when market agrees with strong favorite).
2. **Arm S2 — Slope-0.75 Margin Transform (QA-0350 secondary):**
   - Frozen slope `beta_jm = 0.75` (midpoint of 2025 `0.79` and 2026 `0.72` Jan–Mar margin slopes, fit strictly pre-2027).
   - `p_S2 = Phi((beta_jm * mean_margin) / sd_margin)` for all `p_model >= 0.75`.

**Benchmarks:**
- `B0_raw`: raw `p_model` (status quo).
- `B1_mid`: real pre-tip Kalshi market mid `p_mid` (ceiling market benchmark).

---

## 4. Metrics, Fee Model & Statistical Inference (Frozen)
- **Primary calibration metrics (Track A & Track B):**
  - `dLogLoss = LL(B0_raw) - LL(Arm)` (positive = Arm improves over raw model).
  - `dBrier = Brier(B0_raw) - Brier(Arm)` (positive = Arm improves over raw model).
  - Calibration bias `hmp = mean(y - p_arm)` in percentage points (target: within `[-1.0 pp, +1.0 pp]`).
  - Market comparison: `dLogLoss_vs_mid = LL(B1_mid) - LL(Arm)` and `dBrier_vs_mid = Brier(B1_mid) - Brier(Arm)` (explicitly reported so we never confuse beating `B0_raw` with beating Kalshi).
- **Real-ask taker ROI (diagnostic / selection impact):**
  - Exact Kalshi taker ceil fee: `fee_ceil(ask) = ceil(7 * ask * (1 - ask)) / 100` (continuous `0.07 * ask * (1 - ask)` reported alongside).
  - Compare flat `$1`-staked taker ROI on legs passing `p_arm - ask - fee_ceil(ask) >= 0.02` vs legs passing `p_raw - ask - fee_ceil(ask) >= 0.02` (specifically measuring avoided negative-EV selections / loss reduction).
- **Uncertainty & Multiplicity:**
  - `B = 2000` bootstrap resamples (fixed seed `20270101`), computing **both** game-clustered (`game_id`) and ET-date-clustered (`slate_date`) 95% percentile CIs and two-sided p-values.
  - Benjamini–Hochberg (`q_bh`) and Holm–Bonferroni (`p_holm`) across all formal primary tests (3 arms `{S1, S1_floor, S2}` x 2 tracks `{A, B}` x 2 metrics `{dLogLoss, dBrier}` = 12 primary tests).

---

## 5. Pass / Kill Thresholds (Frozen)
- **CALIBRATION_PASS (eligible for shadow-to-live calibration promotion review):**
  1. On Track A (`KXNCAAMBGAME`, `p_model >= 0.75`, `n >= 300`, `>= 25` ET dates), candidate arm achieves `dLogLoss >= +0.0020` with **both** game-clustered and ET-date-clustered 95% CI lower bounds `> 0` and `q_bh <= 0.05` (Holm reported alongside).
  2. Prospective calibration bias `|mean(y - p_arm)| <= 1.5 pp` (strictly closer to 0 than `B0_raw` by at least `2.0 pp`).
  3. Does not degrade `p_model < 0.75` (phase-switched shrink applies strictly to `p_model >= 0.75`).
- **EDGE_PASS (separate, strictly higher bar):**
  - Positive real-ask ceil-fee taker ROI on `p_arm - ask - fee_ceil >= 0.02` with both game- and date-clustered 95% CI lower bounds `> 0` and `q_bh <= 0.05`. (Note: CBB is currently excluded from Kalshi parlays, so this study is primarily a **calibration & overconfidence-protection** gate.)
- **KILL:**
  - If prospective Jan–Mar 2027 raw `p_model >= 0.75` has `hit - p_model > -1.5 pp` (2025/2026 Jan–Mar overconfidence does not recur), OR if no shrink arm achieves `dLogLoss >= +0.0020` with both cluster CIs `> 0`, **KILL** and keep raw `p_model` untouched.

---

## 6. Counterarguments & Guardrails
1. **Regime non-stationarity:** The 2025/2026 Jan–Mar overconfidence (`-4.6 pp` and `-7.0 pp`) could reflect conference-play rating compression in those two seasons rather than a permanent structural bias. If 2027 model ratings already adapted, a fixed `k=0.046` shrink will underprice genuine favorites.
2. **Beating `B0_raw` is NOT beating Kalshi:** Even if `S1` or `S2` passes `CALIBRATION_PASS` against raw `p_model`, Kalshi `B1_mid` may still dominate both; this prereg forbids promoting any positive-EV betting rule without passing `EDGE_PASS`.
3. **Read-only execution:** All SQLite DBs (if any are read) strictly `?mode=ro`; prefer flat `quote_time_log` parquets + `results.jsonl`.

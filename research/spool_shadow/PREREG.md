# Preregistration: Spool-Style LLM Swarm Shadow Forecaster (SPOOL-SHADOW-001)

- **Preregistered:** 2026-12-30 ~5:55 PM PT (before any forecast is generated or any outcome is observed)
- **Author:** Ideas subagent (shadow research only — zero stake, promote nothing live)
- **Prompt origin:** Blaine Tanner (Dec 30, 2026, 5:45 PM PT) asked to test whether Spool helps address the ~24% modeled-market coverage bottleneck. Treated as a research prompt, not a rule.
- **Prior-work check:** Targeted search of `research/freebuff_runs/MASTER_FINDINGS.md`, `research/freebuff_runs/queue/`, `research/ideas/`, and `research/alpha_scanner/` confirmed **no prior LLM-forecaster or agent-swarm probability test** has been run (only an alpha-scanner digest note on the *PolySwarm* arXiv paper and a DeepSeek transcript harvester). This test does not repeat prior work.
- **Spool vetting & implementation:** `matt-quant-heads-io/spool` (MIT license, cloned to `/workspace/spool-eval`) is real and safe (no telemetry, no `unsafe`, no phone-home), but `cargo build --locked` fails on this box's `rustc 1.85.1` (requires Rust 1.88+ for `icu_*@2.4.0` and `let`-chains in `src/protocol.rs:101,208`), and its forecast harness is Polymarket-specific without per-call dollar accounting. We therefore run a zero-dependency Python async fallback (`research/spool_shadow/swarm_runner.py`) implementing Spool's exact two-round specialist-then-peer-consensus protocol using `deepseek-chat` (`$DEEPSEEK_API_KEY`).

## 1. Hypotheses & Arms (BH Family: m = 6)

| ID | Arm | Market Scope | Primary Question |
|---|---|---|---|
| H1 | Arm A (Unmodeled) | Kalshi NBA periods (`KXNBA1Q*`, `KXNBA1H*`) & unmodeled props (`KXNBAPRA`, `KXNHLPTS`, `KXNHLGOAL`, non-modeled NBA props) | Does walk-forward calibrated `swarm_p` beat Kalshi pre-tip mid on Brier score & log loss? |
| H2 | Arm A (Unmodeled) | Arm A legs in the 85–95% ask band (`0.85 <= side_ask <= 0.95`, `cal_p >= 0.85`) | Is `hit - ask > 0` and fee-adjusted ROI at real ask > 0? |
| H3 | Arm A (Period subset) | Unmodeled NBA period markets (`KXNBA1Q*`, `KXNBA1H*`) | Does `swarm_p` beat Kalshi mid on Brier score? |
| H4 | Arm A (Prop subset) | Unmodeled player props (`KXNBAPRA`, `KXNHLPTS`, `KXNHLGOAL`, etc.) | Does `swarm_p` beat Kalshi mid on Brier score? |
| H5 | Arm B (Modeled stack) | Modeled Kalshi spreads & totals (`KXNBASPREAD`, `KXNBATOTAL`, `KXNHLSPREAD`, `KXNHLTOTAL`) with served `model_p` from `data/model_gate_cache/gamelines_*.json` | Does walk-forward logistic stacking `logit(y) ~ a + b1*logit(model_p) + b2*logit(swarm_p)` beat `model_p` alone on Brier & log loss? |
| H6 | Arm B (Modeled 85–95%) | Arm B legs in the 85–95% ask band | Does the stacked probability improve fee-adjusted ROI vs `model_p` alone? |

**Benjamini-Hochberg (BH) family:** All 6 hypotheses above (`m = 6`, target FDR `q = 0.10`). Every run and subgroup check is logged in `research/spool_shadow/multiple_testing_ledger.jsonl` and mirrored in `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.

## 2. Inputs & Leakage Controls

- **Strict pre-tip gate:** Every forecast records `forecast_utc` and ESPN `tip_utc`. Only forecasts with `forecast_utc <= tip_utc - 10 minutes` are eligible for grading.
- **Allowed inputs:** Public pre-tip Kalshi market metadata (ticker, title, subtitle, strike, rules, `yes_bid`, `yes_ask`, `no_bid`, `no_ask`, `mid`, `spread`, `open_interest`, `volume`) and public pre-tip game context (sport, matchup, tip time).
- **Market-price input flag:** Kalshi's own pre-tip bid/ask/mid IS provided to the swarm as an explicit input (flagged `uses_market_price: true`), because the operational question is whether a cheap LLM swarm can detect mispricings relative to the live Kalshi quote. In Arm B, the swarm is kept **blind** to our served `model_p` so the swarm signal is independent prior to walk-forward logistic stacking.
- **Forbidden inputs / guardrails:**
  - Zero holdout data touched (strictly live forward shadow slates from Dec 30, 2026 onward).
  - Zero `translated_main_fair` synthetic rows.
  - Zero naive `pA * pB` parlay math (all grading is leg-level binary outcomes).
  - Zero live bets, zero RFQs, zero order/quote endpoints, zero touches to `master.db`, `pm.db`, `snapshots.db`, or live production models.

## 3. Swarm Protocol (Spool Two-Round Consensus)

- **5 specialist agents per market:** `base_rate_analyst`, `matchup_pace_analyst`, `market_microstructure_analyst`, `contrarian_skeptic`, `calibration_synthesizer`.
- **Round 1:** Independent probability estimate `prob_yes in [0.01, 0.99]` + <=18-word rationale.
- **Round 2:** Each agent sees anonymized Round 1 probabilities, median, IQR, and short rationales, then outputs revised `prob_yes`.
- **Primary forecast:** `swarm_p_yes = median(Round 2 prob_yes)` (also logging mean, trimmed mean, and `swarm_std_r2`).
- **Model & cost cap:** `deepseek-chat` via `$DEEPSEEK_API_KEY`. Hard spend cap **$20.00**, soft auto-stop **$15.00** enforced in `swarm_runner.py` via `research/spool_shadow/cost_log.jsonl`.

## 4. Grading, Calibration, Power Limits & Decision Rules

- **Slates:** 3+ ET slates minimum (Slate 1: Dec 30 late pre-tip games; Slate 2: Dec 31; Slate 3+: Jan 1+ via local cron).
- **Power limits (stated upfront):** With 3 slates and ~40–100 markets/slate (~150–300 total legs, ~40–100 legs in the 85–95% band), statistical power to detect a +2% to +3% edge in the 85–95% band is **low** (~20–35% power; standard error of hit rate at p=0.90, n=100 is ~3.0%, and date-clustered SE is wider). Therefore, 3 slates can cleanly rule out large negative calibration errors or prove basic feasibility, but CANNOT certify a small positive edge.
- **Walk-forward calibration:** Fit Platt scaling (logistic) and Isotonic regression strictly on prior settled ET slates (`slate_date < d`) and evaluate out-of-sample on slate `d`.
- **Metrics:**
  - Brier score and Log Loss vs Kalshi pre-tip mid and vs `B1_market_close` (last pre-tip market price where captured).
  - 85–95% band: hit rate, mean ask, `hit - ask`, fee-adjusted ROI at real ask with Kalshi fee `ceil(7 * p * (1 - p) * 100) / 100`.
  - Date-clustered 95% confidence intervals (cluster bootstrap over ET `slate_date` once >=3 dates are settled).
- **Kill criteria (stop shadow early):**
  - Cumulative spend reaches $15.00, OR
  - After >=3 settled ET slates (n >= 100 Arm A legs), calibrated `swarm_p` has worse Brier score than Kalshi mid by > +0.005 OR 85–95% band fee-adjusted ROI < -3% with upper 95% CI < +1%.
- **Promote criteria:**
  - **Nothing is promoted live under any outcome.**
  - At most, recommend an extended 10+ slate shadow if BH-adjusted `q <= 0.10` on H1/H2 (Arm A) or H5 (Arm B), calibrated Brier beats Kalshi mid (or `model_p` in Arm B), and 85–95% fee-adjusted ROI > 0%.


## Amendment A1 (2026-12-30 ~6:05 PM PT, before any outcome was graded)
BH target tightened from q = 0.10 to q <= 0.05 to match the project standard for EDGE claims. Any recommendation for a longer shadow now requires BH q <= 0.05 and beating the Kalshi mid (and B1_market_close where available) with a date-clustered 95% CI excluding 0. No settled outcomes existed at the time of this change (n = 0 graded).

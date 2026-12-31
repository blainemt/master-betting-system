# Market-Cracking Program (`research/crack/`)

**Mandate (Blaine Tanner, Dec 31 2026, 12:14 AM PT):** The single goal of all testing, experimenting, and sandbox agent evolution is **cracking Kalshi and sportsbooks** — finding exactly where their prices are systematically wrong and turning those mispricings into a repeatable, out-of-sample, fee-beating edge.

## Non-Negotiable Scoring Laws

Every hypothesis, model, and sandbox agent in this program is governed by these hard laws (learned from prior manager review failures such as `REVIEW_2026-12-30_energy_psych.md` and `REVIEW_2026-12-30_shadow_models.md`):

1. **Score ONLY against the market price.**
   - **Kalshi:** Entry cost is `ask + ceil(0.07 * ask * (1 - ask) * 100) / 100` per $1 contract. Edge is `actual_hit - (ask + fee)`.
   - **Sportsbooks:** Evaluate both **no-vig fair probability** (for log-loss / Brier skill vs consensus) and **real vigged executable odds** (for fee-adjusted ROI).
   - **NEVER** score against a player's own trailing median, season average, or naive 50% base rate.
2. **Price-band hit rate is NOT edge.** A 90% hit rate inside the 0.88–0.92 ask band is just the band's implied probability. Only `hit_rate - (ask + fee) > 0` with a game-clustered 95% CI above zero counts.
3. **Pregame information ONLY.** Every feature, snapshot, and quote must satisfy `timestamp < game_start_utc` (strictly as-of). Zero lookahead, zero closing-line leakage into entry features.
4. **Holdout is SACRED.** All development, evolution, and batch testing must filter `game_date < 2026-12-28`. The holdout window (`2026-12-28` through `2027-02-25`) stays untouched until final one-shot confirmation.
5. **Multiple-testing discipline.** Every test runs through `research/crack/harness.py`, logs to `research/crack/multiple_testing_ledger.jsonl`, emits a `research_test` event via `research.telemetry.emit`, and applies Benjamini-Hochberg FDR (`q <= 0.05`) across the full batch.
6. **Real sports causes required.** Market patterns alone are not an explanation. Every surviving signal must be paired with the real on-court/on-field/on-ice mechanism (minutes, injuries, matchups, pace, blowouts, officials, weather, lineup lag, book shading) so it generalizes.
7. **Independent manager review.** Nothing moves to `CRACKED` or live shadow promotion without passing `research/review/ANALYSIS_REVIEW_CHECKLIST.md`.

## How Agents Add and Test Hypotheses

1. **Preregister** the hypothesis in `research/crack/HYPOTHESES.md` with a unique ID (`CRK-NNN`), sport, market, intuition/sports cause, exact pregame test, primary metric, and kill criterion **before** running it.
2. **Evaluate** using `research/crack/harness.py`:
   ```python
   from research.crack.harness import evaluate_signal, run_batch, update_scoreboard
   ```
   Pass pregame rows with `game_id`, `game_date` (`< 2026-12-28`), `y` (0/1), `market_p` (Kalshi ask or sportsbook implied prob), optional `model_p` (signal probability), and `price_kind` (`"kalshi"` or `"sportsbook"`).
3. **Batch & FDR:** Always run related hypotheses through `run_batch(specs, batch_name=...)` so BH-FDR `q`-values are computed across the entire batch and every look is recorded in `research/crack/multiple_testing_ledger.jsonl` and `research/telemetry/events/`.
4. **Update scoreboard:** `update_scoreboard(results)` refreshes `research/crack/SCOREBOARD.md` and `research/crack/scoreboard.json`.
5. **Manager review:** Run an independent audit against `research/review/ANALYSIS_REVIEW_CHECKLIST.md` and write `research/review/REVIEW_YYYY-MM-DD_crack_<batch>.md`.

## Directory Layout

- `README.md` — this program charter and agent workflow
- `HYPOTHESES.md` — ranked, preregistered catalog of 48+ market-cracking hypotheses
- `harness.py` — canonical market-price evaluator (Kalshi fees, sportsbook vig/no-vig, game-clustered bootstrap CIs, BH-FDR, ledger, telemetry)
- `SCOREBOARD.md` & `scoreboard.json` — live scoreboard of all tested hypotheses and review verdicts
- `multiple_testing_ledger.jsonl` — append-only ledger of every look
- `run_batch1.py` & `batch1_results.json` — first empirical batch (top testable hypotheses on pre-holdout data)

## Sandbox League Integration

The Pro Bettor Sandbox League (`research/sandbox_league/CRACK_MANDATE.md`) runs competing creative pods on Agent37 prepaid compute with fitness strictly defined by `harness.py` market-price edge after fees. Survivors from the sandbox are promoted into `HYPOTHESES.md` and must clear `harness.py` + BH-FDR + manager review before counting.

# Forward Preregistration — M4b NHL Rested Team vs B2B Opponent (Paper-Only)

**Preregistered:** 2026-12-23 PT (strictly forward window starts **2026-12-24 00:00 PT**)  
**Status:** PAPER-ONLY FORWARD TEST (0 live wiring)  
**Owner:** Model Researcher / Strategy Lab  
**Scoring Script:** `score.py`

## Hypothesis
In NHL game lines (`moneyline` and `spread`) priced in `kalshi_ask ∈ [0.30, 0.70]` (primary) and `[0.35, 0.65]` (secondary), backing a **rested team (`team_rest >= 1` day)** against an **opponent on a back-to-back (`opp_rest == 0` days, strictly pre-tip schedule)** outperforms Kalshi's taker ask after exact ceil-cent fees (`ceil(7*ask*(1-ask))/100`), driven by fatigue and backup-goalie starts.

## Strict Entry Rules (Frozen)
1. **Sport:** `NHL` only.
2. **Markets:** `moneyline` and `spread` (`side ∈ {yes, no}`).
3. **Ask Band:** `ask ∈ [0.30, 0.70]` (also report `[0.35, 0.65]` separately).
4. **Schedule Signal (strictly pre-tip):** `opp_rest == 0` AND `team_rest >= 1`, computed solely from `game_events.game_date < current_game_date`.
5. **Snapshot Rule:** Latest strictly pre-tip snapshot (`snapshot_ts_utc < game_start_utc`, `ask_valid == True`) per `(ticker, side)` from `research/model_continuous/quote_time_log/log/snap_*.parquet`.
6. **Window:** `game_date_pt >= '2026-12-24'`.

## Promotion & Kill Gates (Frozen)
- **Minimum Sample:** `n_games >= 100` distinct NHL games (and `n_dates >= 30`). No promotion before `n_games >= 100`.
- **PASS (Promote to Strategy Lab paper sizing):**
  - Post-fee `roi_on_cost >= +0.03` (+3.0%) on `[0.30, 0.70]`
  - Game-clustered 95% CI lower bound for `roi_on_cost > 0.0` (`B=2000`, `seed=20261223`)
  - Date-clustered 95% CI lower bound for `roi_on_cost > 0.0`
- **EARLY KILL (Stop test early):**
  - After `n_games >= 50`, if `roi_on_cost <= -0.03` OR game-clustered 95% CI upper bound `< +0.02`.

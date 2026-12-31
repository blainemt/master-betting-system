# Pro Bettor Paper-Trading Sandbox League (retry build)

Paper-only historical research league. Six captains, 1,000 vectorized numpy agents per captain,
5 generations, fixed chronological splits per sport, frozen finalist test evaluation.
Seed: 20261230. Data cutoff: `2026-12-26` (no date after it was read into any model).

## Rerun command

```bash
cd /workspace/master-betting
python3 research/sandbox_league/league_runner.py --compute agent37 --seed 20261230 --max-cost 1.0
```

Offloads the evolution to Agent37 through `research/agent37_fleet/agent37_runner.py`
(3 sport shards, 4 GB RAM each, worst-case batch cost well under the $1.00 job cap).
Other documented modes:

```bash
nice -n 19 python3 research/sandbox_league/league_runner.py --compute local --smoke --seed 20261230
python3 research/sandbox_league/league_runner.py --from-results --seed 20261230
```

No cron job or scheduler is installed. To schedule later, run the command above from your own
scheduler (documented only).

## Data and fixed split
- Primary files: `research/bettor_society/data_r2/` spread and total datasets for NBA, NCAAB, NFL
  (`NBA_SPREAD_R2.parquet`, `NBA_TOTAL_R2.parquet`, `NCAAB_SPREAD_R2.parquet`, `NCAAB_TOTAL_R2.parquet`,
  `NFL_SPREAD_R2.parquet`, `NFL_TOTAL_R2.parquet`). Each row has real pregame sportsbook American odds
  (`home_spread_odds`/`away_spread_odds`, `over_odds`/`under_odds`) with vig included.
- `research/bettor_society/data/*.parquet` (round 1) have no pregame odds columns (only `market_p`
  fair probabilities), so they cannot meet the real-vig ROI rule and are not used for ROI claims.
- `real_oddsapi_alts.parquet` is alt-line only with no joined feature matrix; inspected but not used
  for ROI claims in this build.
- Every input row with `game_date > 2026-12-26` is dropped and the maximum retained date is asserted.
- Fixed chronological split separately within each sport from the union of spread and total distinct
  dates: earliest 60% train, next 20% validation/selection, latest 20% final test. Sports are separate
  models; outputs report per sport and market.

## Strategy agents
- 6 pods x 1,000 agents = 6,000 agents per generation, 5 generations (30,000 pod-agent evaluations per
  sport-market; 165,000 total variant evaluations across
  33 evolutions).
- Genes: sparse linear feature weights, sigmoid scale, bias, edge threshold. 50% uniform crossover,
  15% weight mutation plus scalar mutation, bottom 50% culled each generation.
- Training fitness: shrunk ROI `total_return / (n + 50)` with a minimum-bets factor. Validation selects
  finalists; only frozen finalists are scored once on test.
- Pricing: real sportsbook American odds with vig. Fees are the vig embedded in the quoted odds.
  No zero-vig rows, no translated_main_fair. Sportsbook-based paper results, not Kalshi fills.
- Paper bankroll: <redacted> start per finalist, flat $10 per paper bet (Marcus splits $5/$5 across the
  two real single-leg odds). Betting stops if bankroll cannot cover the next stake.
- Gate: EDGE only if test ROI > 0, game-clustered 95% CI lower bound > 0, BH q <= 0.05, and n >= 100
  test bets. n < 100 -> INCONCLUSIVE; ROI <= 0 with n >= 100 -> NO EDGE; otherwise INCONCLUSIVE.

## Captain limitations / proxies
- **Marcus**: genuinely observed joint spread+total outcomes on the same game_id; no invented parlay
  quote; P&L is the sum of two real single-leg sportsbook bets.
- **Elena**: no verified 1Q/1H scoring lines or outcomes exist in the export -> early-script proxy.
- **Victor**: NBA/NCAAB have rotation/usage/rotation-shock features; NFL uses QB starts/rating and
  blowout-risk proxies (no minutes data).
- **Kai**: OddsAPI sharp/soft/steam fields cover only recent dates and are dropped when training
  coverage is insufficient; NFL closing-spread columns have a sign bug and are excluded. Line-gap and
  dispersion proxies are used where sharp features are unavailable.
- **Nadia**: no xG and no travel-mileage fields exist -> pace/defense/expected-total/rest/weather proxies.
- **Theo**: no travel-mileage or public-bet percentage fields exist -> rest/referee/market-vs-form gap proxies.

## Outputs
- `LEADERBOARD.md` and `leaderboard.jsonl`
- `arenas/BOOK_VS_SHARP_FINDINGS.md` (synthetic pricing clearly labeled)
- `arenas/GENETIC_LINEAGE.md`
- `arenas/COURTROOM_VERDICTS.md`
- `arenas/REPLAY_DOJO_REPORT.md`
- `arenas/BUG_BOUNTY_LOG.md`
- `multiple_testing_ledger.jsonl`
- `results/sport_*.json` (compact eval JSONs) and `results/merged_finalists.json`

## Notes
- No database access, no live code edits, no bets, no external messages, no maker-ROI claim.
- `TOOL_SCOUT.md` and `tool_scout_wiring_queue.json` are untouched.
- Work logs and Agent37 manifests live in
  `research/freebuff_runs/00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE_RETRY_work/`.

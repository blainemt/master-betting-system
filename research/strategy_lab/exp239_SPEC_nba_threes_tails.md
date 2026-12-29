# Exp 239 SPEC (number claimed 9:31 AM PT Dec 9 2026 via claim_exp.py; full spec written before scoring): Scout #247 NBA threes tails on an earlier independent sample (Oct 21-Dec 2 NBA ladder snapshots)
Paper only, read-only. Script exp239_nba_threes_tails.py (`extract`, `prewarm`, `score`). Outputs exp239_nba_threes_tails_results.json/.md, exp239_data/. Reads data/snapshots.db table kalshi_ladder_snapshot with mode=ro only (never written, no recursive search over data/), the same table/query shape as Exp 230. Settlement comes from the exp229 cache exp229_data/event_results.jsonl plus exp230_data/event_results_extra.jsonl, plus the shared append-only public-results cache pools/results_public_cache.jsonl. Missing results: `prewarm` uses public unauthenticated GETs into that cache with a high cap (the settle helper caps at 400 GETs per call; anything past that is NOT void).
## Scout #247 definitions (research/web_scout/scout247_nba_prop_tails.py)
Sport nba; player-prop legs only (series KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT); near tip = last snapshot with 0 < lead <= 6h (lead = tip - fetched_at); side = the leg's side; mid = (side ask + side bid)/2 with 0 < bid < ask < 1; universe .80 <= mid < .99.
  threes YES low rung (1+): series KXNBA3PT, side yes, rung number (last dash-field of the ticker) == 1.  Alternative (sensitivity): rung <= 2.
  threes NO high rung: series KXNBA3PT, side no.  The scout uses "no side on threes" with no rung condition; we add no rung filter. Sensitivity: NO on the highest rung for that player (largest rung number among that player's threes markets), uncounted descriptive.
Controls: points, rebounds, assists, each YES and NO, same window and mid band, all rungs (mirrors the scout's table).
## Metrics (unique legs = ticker + side)
hit minus mid (pp); e at the ask after fees = y - a - .07a(1-a) (cents, the fee used throughout the lab). Game-clustered and date-clustered bootstrap 95% CIs, 2000 draws, seed 20261209. Date = PT date of tip. Every row prints date_min/date_max/n_days/n; n_days < 14 = TOO SHORT.
## Verdict (locked)
KILL if either threes side has hit minus mid point estimate <= 0 (game-clustered point). Otherwise SUPPORTED-AS-CANDIDATE.
Shrunk-estimate check (pre-stated): for each threes side, "lower CI exceeds +1pp" iff hit-minus-mid game-CI lower > +1pp (both game- and date-clustered lower bounds reported).
Controls are descriptive: a control that looks as good as threes weakens "tails are special"; report it.
## m
Start 4,008. Registered cells: 2 threes sides + 6 controls = 8 (hit-mid and e are reported for each cell; each cell counted once). Sensitivity rows: threes YES rung<=2 and threes NO highest rung (2). Total 10.

# PREREG — MR-91: IDEA-411 ladder-slope guard across served families + IDEA-410 optimism-ratio legs

Written 2026-12-26 ~8:45 PM PT, before any outcome join for this study. Offline, read-only. No production change, no bets.

## Prior-work check (done before writing)
- IDEA-411: no prior result found (git grep for IDEA-411 / V-411a outside research/ideas and freebuff queue: none).
- IDEA-410: Strategy Lab claimed it as Exp 337 at 8:22 PM PT and wrote `research/strategy_lab/exp337_idea410_REPORT.md` (untracked) at 8:30 PM PT. I read that report's headings and verdict before this prereg, so this MR run is an **independent recomputation / replication check**, not a blind first look. Definitions below were fixed without copying SL's thresholds.
- Disclosure: while locating data I printed leg outcomes for the two high-ratio tickets D26_80_500X and D26_80_1000X (misses listed). Those outcomes are exposed; all other Dec 26 leg outcomes were not inspected.

## Data (read-only)
- `research/model_continuous/quote_time_log/log/snap_*.parquet` (served model_p beside real Kalshi ask/bid, both sides).
- `data/real_kalshi_combos.jsonl` placement rows (legs with model_p, p_cal, side_ask, quote_ts) and `row_type == "leg_grades"` rows (latest graded_at per tag) for outcomes; `data/real_bets/2026-12-2*.json` receipts as a cross-check for V-411a.
- Settlements for quote-log legs: union of `research/strategy_lab/chalk_capture/data/settled.jsonl`, `research/forward_tracker/results.jsonl`, and leg_grades outcomes. Binary yes/no only; scalar/void excluded and counted. Conflicting results counted and excluded.
- Real Kalshi asks only. No translated_main_fair rows; no ROI claim from proxy prices.

## IDEA-411 — slope audit (outcome-free)
Families: NBA props KXNBA3PT/KXNBAAST/KXNBAPTS/KXNBAREB; NHL props KXNHLPTS; CBB alts KXNCAAMBSPREAD/KXNCAAMBTOTAL; NFL alts KXNFLSPREAD/KXNFLTOTAL split by model_source (v2-games-frozen vs alt_dist-v1); NBA alts KXNBASPREAD/KXNBATOTAL; NHL alts KXNHLSPREAD/KXNHLTOTAL.
Rows: side == yes, model_p not null, ask_valid, 0 < ask < 1, line not null.
Ladder key per snapshot: props = (snapshot, series, event_ticker, player); spreads = (snapshot, series, event_ticker, team code = leading letters of the ticker suffix); totals = (snapshot, series, event_ticker).
Eligible ladder: >= 3 distinct lines.
- Slope: OLS of model_p on line and of ask on line within the ladder. Family summary: median slopes, ratio = median(model slope) / median(ask slope), and median of per-ladder ratios where |ask slope| > 0.002.
- Flag rule (from IDEA-411): ratio < 0.5 or > 2. Also report share of ladders with model slope >= 0 (wrong direction).
- Monotonicity break: in a ladder sorted by ascending line, an adjacent pair where model_p rises by > 0.005 (YES "greater" strikes must be non-increasing). Report share of adjacent pairs and share of ladders with >= 1 break; same for ask as reference.
- Flat-ladder share: ladders with line span >= 3 units (props/spreads) or >= 10 (totals) whose model_p span < 0.05.

## IDEA-411 — outcome arm
Selected legs = distinct (ticker, side) on placed Dec 25–26 combo placement rows in the ledger. Canonical quote = leg's recorded side_ask and model_p at placement.
- Per family: n settled, hit rate, mean ask, mean model_p, mean(hit − ask), mean(hit − model_p).
- Flagged vs unflagged families: difference in mean(hit − ask).
- Bootstrap B = 2000, clusters = game (game_key), percentile 95% CI, seed 20261226. Also date-clustered where >= 2 dates.
- Dec 26 legs: settled and unsettled reported separately; unsettled never imputed.

## V-411a
List every Dec 26 slip (ledger placement rows, combo_fill rows, receipts) holding a KXNFLSPREAD/KXNFLTOTAL leg on a 26DEC26 game. Classify the leg as priced by the flat model if its pricing time (leg quote_ts, else ticket placement ts) < 2026-12-26T18:38:00Z, and confirm with the quote_time_log model_source at the last snapshot before that time. Score those slips separately (leg outcomes, ticket outcome). If none qualify, report n = 0 and list the NFL-alt slips with their times.

## IDEA-410 — optimism ratio
- Verify posted_mult = 1/Π side_ask and fair_mult_model = 1/Π p_cal on tickets carrying both.
- Tickets: placed Dec 25–26 rows with legs carrying model_p and side_ask. Ratio recorded = posted_mult / fair_mult_model where present; raw ratio = Π model_p / Π side_ask.
- Leg contribution = log(p_cal / side_ask) (p_cal is what fair_mult_model uses); sensitivity with log(model_p / side_ask).
- Top-contributing legs: top 3 legs per ticket by contribution. Compare with the other legs of the same tickets. Unit = distinct (ticker, side); a leg that is top-3 in any ticket counts as top.
- Metrics on settled legs: hit − ask, hit − model_p, hit − p_cal; top minus other for hit − ask. Game-clustered bootstrap B = 2000.
- Dec 26 settled vs unsettled separated.

## V-410b — family shrinkage
- Fit on quote_time_log legs with game_date_pt <= 2026-12-25 only (earlier than Dec 26 tickets). Canonical snapshot per (ticker, side): minutes_to_tip in [5, 240], closest to 30.
- Family = series × side. Model: p = ask + w·(model_p − ask), w chosen on a grid 0..1 step 0.01 minimizing Brier. Families with < 200 settled training legs fall back to the pooled side weight.
- Apply to Dec 26 ticket legs: recompute ratio_shrunk = Π side_ask / Π p_shrunk (raw model_p shrunk) and also shrink p_cal the same way as sensitivity.
- "Collapses" = every ticket ratio_shrunk <= 1.5 and the two headline tickets (D26_80_500X, D26_80_1000X) <= 1.5. Also report the share of the log-ratio removed.
- Also score shrunk vs raw vs ask Brier on settled Dec 26 legs.

## Decision
Diagnostic only. No promotion, no production change.

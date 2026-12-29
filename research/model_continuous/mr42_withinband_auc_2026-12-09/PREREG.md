# MR-42 PREREG — within-band ranking power of model_p (IDEA-291), market_fallback legs, book-gap AUC
Written Wed Dec 9 2026 ~1:20 AM PT, committed BEFORE any AUC, hit rate, or return was computed. Paper only. Seed 20261203, 2000 game-clustered bootstrap draws (numpy `default_rng(20261203)`), Holm across the primary family.

## What was looked at before this prereg (counts only, no outcomes)
- `leg_grades` (latest row per ticker, 350 tickets): 9,009 ticket-legs, 5,590 unique (ticker, side), 3,193 unique legs have model_p and a side_ask. model_p legs exist only for game dates Oct 21–Dec 4 and Dec 8; none for Dec 5–7.
- `market_fallback` model_source legs exist ONLY for game date Dec 8 (77 unique legs). There are no pre-Dec-6 fallback legs, so a "choose the rule before Dec 6, evaluate Dec 6–8" split is impossible for Test B. Pre-Dec-6 NHL NO props with no recorded model p number only ~15 (KXNHLGOAL no).
- `research/forward_tracker/log.jsonl` (Dec 3–8 pregame snapshots of candidate legs, not picks) has model_p, cal_p, ask, bid for 9,294 unique (ticker, side) last-pre-tip legs; ~8,004 are settled in results.jsonl / market_scout/sweep17_settlements.jsonl. Sports: NCAAB totals/spreads/moneyline, NBA reb/pts/3pt/ast, NHL points. Orientation check (no outcomes): corr(model_p, ask) is +0.68 on yes rows and +0.63 on no rows, so model_p is the probability for the listed side.

## Data and definitions
- Unique leg = (market_ticker, side). Outcome y = 1 hit, 0 miss. void/unfinalized dropped. Tracker settlement: results[ticker]==side.
- Source P (placed/picked): leg_grades legs. model_p, p_cal, side_ask averaged over tickets carrying the leg (sensitivity: first ticket in file order).
- Source T (tracker, unselected candidates): last snapshot with logged_at < tip per (ticker, side). model_p, cal_p→p_cal, ask.
- Pooled set = union; on overlap the Source P values are used. Eligible for Test A: model_p non-null, 0<ask<1, y defined.
- Game cluster = sport + the date+teams token (2nd dash segment of the ticker). Sport from series prefix.
- Stratum = sport | series | side | ask band, band = floor(round(ask*100)/5), capped at 19 (ask 1.00 goes to .95–1.00). "Market type" strata use the full series (finer than total/spread/prop), which is the conservative choice. For reporting, series are also grouped into total / team_total / spread / moneyline / prop.
- Stratified AUC: within each stratum, all (hit, miss) pairs, concordant = 1 if score_hit > score_miss, 0.5 on tie; AUC = sum concordant / sum pairs over strata (pair-weighted). Scores oriented so higher = more likely hit: model_p, p_cal, ask (the ask of the leg's side).
- CI: resample game clusters with replacement, 2000 draws, percentile 95% CI. Holm p-values are one-sided, p = (1 + #draws on the null side)/(2001).

## Test A (primary, IDEA-291)
Primary family (Holm, α=.05), all on the pooled eligible set:
- A1: model_p stratified AUC > .50.
- A2: AUC(model_p) − AUC(ask) > 0 on the same legs (paired bootstrap), i.e. model adds beyond the band-edge/ask effect.
- A3: p_cal stratified AUC > .50 on the subset that has p_cal (compared with model_p AUC on the same subset, descriptive).
PASS (builder keeps ranking by model_p − ask): n unique eligible legs ≥ 1,000 AND A1 95% CI lower bound > .52 AND A1 Holm-significant.
KILL (recommend the builder stop ranking legs by model_p − ask): A1 95% CI includes .50. If CI excludes .50 but lower ≤ .52: "weak/inconclusive, do not weight model_p more than price".
Credit to the model only if A2 is also positive (CI excludes 0); otherwise the signal is attributed to ask/band structure.
Descriptive (no Holm): per sport and per market group AUC for model_p, ask, p_cal with CIs; Source P only, Source T only; Dec 3–8 game dates only; ask ≥ .80 only (builder-relevant region); first-ticket values instead of means; excluding legs whose model_source contains "blend", "mid", "market" or "fallback". model_source breakdown of the Source P testable set and of the model_p-missing picked legs.
Top-vs-bottom: within each stratum with ≥4 legs, split by median of (model_p − ask) (stable sort by diff then ticker; middle leg dropped when n odd). Report mean fee-adjusted return y − ask − 0.07·ask·(1−ask) for the top half, the bottom half, and top − bottom with a game-clustered CI (2000 draws).

## Test B (market_fallback legs)
Groups (unique legs, Source P): FB = model_source == "market_fallback" with model_p null; NHL-NO-prop = series in {KXNHLGOAL, KXNHLAST, KXNHLPTS}, side no (all fallback legs); MODEL = model_p non-null.
- B1 (descriptive): per sport/series group of FB legs: n, games, hit rate, mean ask, hit − ask, mean fee-adjusted return per $1 stake with game-clustered 95% CI. Includes NHL-NO-prop FB legs (the 27/31 claim; I will check that count).
- B2 comparator: MODEL legs matched on sport × side × .05 ask band (FB-weighted average of within-stratum hit − ask) from Source P and from Source T; difference FB − MODEL with CI. Strata with no MODEL legs are listed as unmatched, not imputed.
- B3 rules (cannot be selected out of sample, see above): R1 exclude FB NHL-NO-props; R2 haircut ask by X ∈ {0.02, 0.04, 0.06} (leg is dropped if ask − X falls below the .80 floor). Selection on pre-Dec-6 data is IMPOSSIBLE, so the verdict is capped: R1 is "supported in-sample only" if FB NHL-NO-prop mean fee-adjusted return < 0 with CI upper < 0, otherwise "not supported". Dec 8 is also the date that triggered the question, so any Dec 8 result is not out of sample. The only valid test is forward: Dec 9+ FB NHL NO props, minimum 100 legs, same statistic. Report the break-even haircut = mean(ask − y) for the group.
Small n expected; state it.

## Test C (exploratory, secondary, no Holm)
Population: tracker NCAAB spread/total last-pre-tip legs, Dec 3–8, settled. Book-implied p (pb) = devigged DraftKings close mapped through Scout's sweep18 normal model (σ_total 16.81, σ_margin 11.16, `research/market_scout/sweep18_H21_score.py`), recomputed by a copy of that pipeline that also writes per-leg rows (the original only saves aggregates; read-only Kalshi public GET for market metadata). Test: stratified AUC (same strata) of pb, of (pb − ask), of model_p, of ask; difference vs ask; and the same on the subset that were picked (in Source P). If the per-leg rows cannot be reproduced to match Scout's 4,450 scored legs within ±2%, report not joinable.

## Confidence handling
Every verdict gets high/moderate/low. All results are in-sample over Oct 21–Dec 8 and Dec 3–8; nothing here is out of sample, and nothing is promoted by this study.

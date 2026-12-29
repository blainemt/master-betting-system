# AFL-3 spec sweep: priced tail-total NO boosters, piecewise calibration, availability-featured right tail

Internal batch key AFL-4. Spec: `jobs/afl3_priced_tail_and_piecewise_cal_spec.md`. `outputs/afl3_kalshi_ask_shrinkage/` was not touched.

## Run

| Batch | ID | Shards | Runtime | Est. cost | Deleted |
|---|---|---|---:|---:|---:|
| main | `de8cd00a94574a4eaa6ded215c82d333` | 42, parallel 42, 4 GB | 1216 s (21:50-22:10 PT) | $0.051403 | 42/42 |
| retry 1 | `f25c84c9207e48e3844cd87d0dd42ff1` | 5, 8, 17 | 627 s | $0.003448 | 3/3 |
| retry 2 | `cd2a5e1cc41f481d9bd4f780dddb759d` | 8 | 296 s | $0.000647 | 1/1 |
| retry 3 | `85c2555781674ec4b213c701cbc50681` | 8 | 430 s (done 22:35 PT) | $0.000970 | 1/1 |

- Final status: **42/42 ok** (verified on assembled `000`-`041/result.json`).
- Main-wave issues:
  - Shard 17 crashed on a NaN `refs` split. Fixed and rerun.
  - Shards 5 and 8 returned `insufficient` because the historical segment was tiny: NHL YES ask>=0.80 has 15 rows, NCAAB NO ask>=0.80 has 8 rows.
  - Proxies were widened and documented: NHL floor YES uses ask/model >= 0.70; NCAAB NO ceiling uses >= 0.65; NCAAB minimum history is 50 rows.
- Estimated cost total: **$0.0565**. Balance was <redacted> before launch and $55.758686 at 22:40 PT. The balance drop also includes other agents' concurrent batches.
- `cleanup_errors: []` on all four batches. No sandbox from this sweep remains. The 17 active sandboxes belong to other fleet workers and were not touched.
- Guardrails:
  - Core 6 sports only.
  - Safe exported research files only; no protected DB, sqlite, or checkpoint opened.
  - Final holdout Dec 28, 2026 - Feb 25, 2027 excluded.
  - Train/forward gid overlap is 0 on every shard that reports it, and 0 for NBA/NFL/NHL in shard 013.
  - No live-model edits, git push, or bets.
- Multiple testing: 508 candidates, 415 with a forward p-value. Bonferroni alpha = 0.0001205, plus BH q <= 0.05.
- Gate: 2026-27 forward, game- and date-clustered t >= 3, >= 30 forward games, >= 5 dates, no degenerate 100%-hit cells, no |effect| < 1e-6 artifacts, zero gid overlap.

## Promotion verdict

**0 non-shadow candidates promoted.**

12 pooled Track A candidates (shard 012) pass the mechanical bar, but only **versus raw model_p**. The same calibrators are worse than **raw ask**: piecewise on model_p vs raw ask is -0.00618, t_game -8.63. The pool also mixes in shadow NCAAB. They fail the caveat audit.

Positive cells rejected as degenerate 100%-hit or too small:
- NHL NO 9.5 implied cap 0.90: n=19, 100% hit
- NBA NO 270.5 with spread < 7: n=57, 100% hit
- NBA YES dtd30: n=21, 7 games
- NFL 65.5 wind >= 10: n=12

## Track A: piecewise calibration (000-013)

- **NBA *PROT/floor YES, ask 0.90-0.95 pocket (forward):** n=666, hit 0.883 vs ask 0.923, hit-ask **-4.0 pts**, t_game -2.68, t_date -2.79.
  - Same direction as AFL-2 (-4.8 pts), weaker after deduping reused legs_all ticket legs and removing the fs_forward/legs_all date overlap.
  - Shard 011, same pocket: n=587, -4.4 pts, t_game -3.07.
  - NBA all-legs bands pocket: n=1,964, -2.1 pts, t_date -3.23.
- NBA floor YES model_p >= 0.95: n=84, hit 0.988 vs model 0.966, +2.2 pts, t 1.77. Directionally underconfident, not significant.
- Piecewise (fixed knots 0.80/0.85/0.90/0.95), band-specific logistic, and monotone I-spline (3/4/5 knots) did **not** beat their own raw base on NBA segments. Best NBA own-base gain was about +0.0002 Brier, not significant.
- Ask haircuts in the NBA floor YES 0.90-0.95 pocket: h=0.01 gives +0.00070 Brier (t 2.35/2.44). Larger h values are weaker. None reach t 3.
- Ask cap dropping NBA floor YES 0.90-0.95: dropped legs trail ask by 4.0 pts (t 2.68/2.79, BH q 0.041, Bonferroni fail).
- NCAAB shadow bands: ask 0.90-0.95 pocket n=7,230, -1.8 pts, t -4.60/-4.05. Uniform alpha=0 shrink (use the ask) beats the model by +0.0099 Brier (t 10.3/7.4). Shadow only.
- NHL, NFL, NCAAF, MLB: no significant calibration gain. MLB uses the 2025 latest holdout and NCAAF is unpriced, so neither is promotable.

## Track B: priced tail-total NO (014-027)

All prices are sportsbook implied probabilities (FD/DK/MGM/BR/CZR/Bovada/Fanatics, no Pinnacle), **not Kalshi asks**. Effects are hit minus book-implied.

Join coverage, with no unmapped team names:
- NHL: 3,223/3,403 events joined
- NBA: 2,915/3,109
- NFL: 798/800

NBA final totals come from summed `box_pg` player points, a safe export that matched CLA-085 totals exactly on 342 overlapping games. That settles NBA 2024-25 and 2025-26.

| Rule | Forward n | Hit | Implied | Hit-implied | t_game / t_date | Hist hit-implied |
|---|---:|---:|---:|---:|---|---|
| NHL NO 9.5 | 600 | 0.923 | 0.941 | -1.8 pts | -1.65 / -1.89 | -2.1 pts (t -4.18) |
| NHL NO 10.5 | 600 | 0.942 | 0.969 | -2.7 pts | -2.84 / -3.32 | -2.0 pts (t -3.33) |
| NHL NO 8.5 control | 600 | 0.817 | 0.844 | -2.7 pts | -1.73 / -2.07 | -3.0 pts |
| NBA NO close+25 | 453 | 0.927 | 0.941 | -1.4 pts | -1.12 / -1.15 | -2.4 pts |
| NBA NO 250.5 | 442 | 0.910 | 0.912 | -0.2 pts | -0.16 / -0.21 | -3.8 pts |
| NFL TC14 | 228 | 0.825 | 0.889 | -6.4 pts | -2.54 / -3.01 | -3.9 pts |
| NFL TC28 & close<=45 | 126 | 0.992 | 0.994 | -0.2 pts | -0.29 / -0.30 | -2.9 pts |

- With real closing prices attached, tail-total NO legs are **overpriced by the books**. No booster shows a positive forward edge with adequate n.
- Goalie, prior-pull, crew/ref, rest, pace, and weather filters did not change that.
- Same-game pull_secs/en_ga/eng_x were excluded as leakage; prior 10-game pull rates were used instead.
- NCAAB (shadow): 2,402 priced events, unsettled because no staged outcome export carries team names.
- MLB: unpriced (`no_safe_alt_price`). NO over close+6 hit 0.897 over n=6,352.
- Same-night dispersion is near 1 within sport: NHL 9.5 1.05, NBA close+25 0.99, NFL TC21 1.05. NFL TC17 is 1.22. The pooled multi-sport set is 2.01, driven by cross-sport same-night mixing.

## Track C: right-tail breakouts and NO-ceiling vetoes (028-041)

NBA feature match rates:
- historical fs_legs: 99.999%. box_pg names are blank before 2026-27, so names were filled from a pid-to-name map.
- forward fs_forward: 99.3%
- legs_all NBA: 45.6%, partial and not imputed

Results:
- NBA YES breakout, co_star_out_prev=1: forward +1.1 pts (n=1,050, t 0.99). History +1.0 pt (t 4.45), which does not carry forward.
- NBA NO-ceiling veto, co_star_out_prev=1: forward ask-hit +1.8 pts (n=3,267, t_game 2.53, t_date 1.74). History +1.8 pts (t 13.1). Below the bar.
- Best other NBA veto: usage_trend, +2.5 pts, t about 1.67.
- NHL forward feature match is only 8.8% (fs_forward) and 0% (legs_all), so NHL forward Track C is mostly unscorable. Historical NHL YES breakout features are negative, about -5 to -7 pts.
- NFL has no forward legs with features. Historical NFL NO-ceiling vetoes are positive (target_share +13.0 pts, t 5.49) but have no forward test. PFF shadow rows are a Dec 26 slate only and descriptive.
- NCAAB shadow: YES alt_dist high -2.2 pts (t -3.4). NO veto alt_dist high +1.7 pts (t 2.96).

### co_star_out_prev drift audit (041)

Season means: 0.313 (2023-24), 0.603 (2024-25), 0.792 (2025-26), 0.841 (2026-27).

The first two months of each season show the same rise: 0.171, 0.544, 0.800, 0.841. So the drift is **not** within-season accumulation.

- star_absent_prev_n mean rises in parallel: 0.54, 1.19, 1.66, 1.66.
- co_star_out_prev equals (star_absent_prev_n > 0) on 86.6% of rows.
- Correlation with the banned same-game star_absent_actual rises from 0.65 to 0.80.

The flag behaves like "any prior star absence". Its prevalence shift across seasons looks like a definition or source change, or a real change in absence rates. Do not pool it across seasons without a definition check.

Leakage checks: star_absent_actual dropped on load. CLA-093 feed_players and ctg_team Dec 26 snapshots were not staged.

## Files

- `000/`-`041/result.json`
- `candidates.json`, `summary.json`, `summary.md`
- `team_map.json`, `join_coverage.json`
- raw batch downloads: `batch_main/`, `batch_retry/`, `batch_retry2/`, `batch_retry3/`
- worker `jobs/afl4_priced_worker.py`, aggregator `jobs/afl4_priced_aggregate.py`, inputs `jobs/afl4_priced_inputs/`

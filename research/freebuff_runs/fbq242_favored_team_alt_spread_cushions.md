# FBQ-242: Favored-team positive alt-spread cushions (NHL, NBA, NFL, NCAAB)

**Verdict: NO EDGE.** EDGE and DEPLOYABLE FIX are both not evaluable on the required folds: no historical alt-spread prices exist in any local source. Real-ask evidence covers only NHL fav +1.5 (Oct 23 - Dec 22 2026) and does not replicate in F1/F2.

Artifacts: `fbq242_favored_team_alt_spread_cushions.py` (reproduces everything), `fbq242_favored_team_alt_spread_cushions.json` (all metrics), `fbq242_work/cells.csv` (498 historical cells), `fbq242_work/games_unified.csv` (5.5 MB unified game table).

## 1. Data reality check (premise corrections)

- **`data/odds_hist.db` does not contain game lines.** Opened only with `mode=ro` for schema and row counts. Tables: `events` (7,275), `prop_lines` (689,912), `ledger`, `runs`. `prop_lines` covers player props only (NBA pts/reb/ast/3pm, NHL pts/SOG, NFL rec/rush yds). No spreads, moneylines, alt spreads, final scores, or NCAAB. The brief's description does not match the file.
- **No historical alt-spread asks exist locally.** Books quote only main puck lines/spreads. Fav +k is the complement of dog -k, which is never quoted historically. So hit rate vs actual quoted ask, and `hit - p_mkt` for F1/F2, cannot be computed. Only break-even asks are reported. `research/strategy_lab/exp307_*` reached the same conclusion; I did not reuse its numbers.
- **Game-level sources used instead** (all on-disk derived files, verified schemas):
  - NHL: `research/nhl_factors/games_analysis.pkl`. Vig-free closing home ML (`close_p_ml`), margin (home-away, OT/SO included), total. Covers 2023-24 to 2025-26 plus 148 games of 2026-27 (through Oct 20).
  - NFL: `data/raw/nfl_games.csv`. Closing American ML, `spread_line` (positive = home favored, 99.4% agreement with ML favorite), total, rest.
  - NCAAB: `research/freebuff_runs/fs_ncaab_features.parquet` (final scores, ending-year seasons) joined to `data/cbb/closing_lines.parquet` (priority provider ML). 89% of 2024+ finals join to a closing-line row; rows with both ML sides in the plausible range are kept.
  - NBA: `research/freebuff_runs/fbq189_games_clean.csv` (closing home spread, margin, total). **No NBA moneyline exists locally**, so tiers use a spread-implied proxy `P(home win) = Phi(-hs/sd)`, with sd walk-forward from train seasons only. NBA 2026-27 results are absent, so NBA F3 is empty.
- **Real Kalshi asks:** `research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv` gives `fav_plus15_no_ask` for 435 NHL games (Oct 23 - Dec 22 2026). It is the only cushion-ask source joined in this run. NCAAB/NBA/NFL cushion-ask joins (ticker-to-team mapping) were not completed and are a coverage gap. The NHL settled-market JSON is pagination metadata, not pregame ask history, so NHL +2.5 asks are also absent.
- Not used: `data/real_kalshi_combos.jsonl` and `research/freebuff_runs/rfq_fills.csv` are combo and RFQ fill records, with no per-leg alt-spread quote fields in the inspected records.

## 2. Method

- **Folds:** F1 train 2023-24, test 2024-25. F2 train 2023-24..2024-25, test 2025-26. F3 test 2026-27 YTD (NHL 148 games, NFL 198, NCAAB 1,444; NBA none). Nov 28-29 excluded (461 rows across sports). Zero gid overlap asserted per sport and fold. Only the NBA sd proxy is fit on training seasons, so the folds are otherwise hit-rate evaluations.
- **Tiers:** on the favorite's vig-free win probability: [0.55,0.60), [0.60,0.65), [0.65,0.70), [0.70,0.80), [0.80,1.0].
- **Cushions:** NHL +1.5/+2.5; NFL +1.5/+2.5/+3.5/+6.5; NBA +1.5/+2.5/+4.5/+6.5/+8.5; NCAAB +1.5/+3.5/+5.5/+7.5. Cushion covers if fav margin > -k. All lines are x.5, so no pushes.
- **Stats:** Wilson 95%; game-clustered and date-clustered bootstrap 95% CIs (B=1000, seed 242); break-even ask under the exact taker fee `ceil(0.07*p*(1-p)*100)/100` and the maker stress fee `ceil(0.0175*p*(1-p)*100)/100`.
- **Baselines:** moneyline-only (fav ML and dog ML) and underdog +k, for every tier and fold.

## 3. Historical hit rates (F1 and F2 pooled, no price)

| Sport | Fav ML | Fav +1.5 | Fav +k (larger) | Dog ML | Dog +1.5 |
|---|---|---|---|---|---|
| NHL | 0.610 | 0.795 | +2.5: 0.873 | 0.390 | 0.615 |
| NFL | 0.707 | 0.733 | +2.5: 0.756; +3.5: 0.823; +6.5: 0.882 | 0.291 | 0.314 |
| NBA | 0.722 | 0.738 | +2.5: 0.762; +4.5: 0.803; +6.5: 0.837; +8.5: 0.866 | 0.278 | 0.299 |
| NCAAB | 0.741 | 0.764 | +3.5: 0.815; +5.5: 0.862; +7.5: 0.897 | 0.259 | 0.283 |

Favored cushions beat underdog cushions and the ML-only baselines in every sport. That is a mechanical consequence of covering a superset of the ML outcome, not evidence of edge.

**Lock-level candidates (hit >= 0.95 in both F1 and F2, n >= 30):**

| Sport | Tier | Cushion | F1 hit (n) | F2 hit (n) | F3 hit (n) | Break-even ask F1 / F2 |
|---|---|---|---|---|---|---|
| NCAAB | [0.80,1.0] | +5.5 | 0.959 (1377) | 0.960 (1370) | 0.951 (451) | 0.94 / 0.94 |
| NCAAB | [0.80,1.0] | +7.5 | 0.969 (1377) | 0.969 (1370) | 0.960 (451) | 0.95 / 0.95 |
| NBA (proxy tier) | [0.80,1.0] | +8.5 | 0.968 (217) | 0.952 (252) | n/a | 0.95 / 0.94 |

These are hit-level only. No ask exists to verify that the cushion can be bought below its break-even price, so they do not meet the "verified >=95% lock cell" condition.

## 4. Real Kalshi asks: NHL fav +1.5 (no historical replication)

| Cell | n | Hit | Mean ask | Hit - ask (raw) [date 95% CI] | ROI taker [date 95% CI] | ROI maker stress |
|---|---|---|---|---|---|---|
| All, Oct 23 - Dec 22 2026 | 435 | 0.807 | 0.782 | +0.025 [-0.020, +0.061] | +0.9% [-4.8%, +5.3%] | +1.9% |
| Dec 1-22 zero-refit check | 165 | 0.849 | 0.788 | +0.061 [+0.017, +0.106] | +5.3% [-0.1%, +10.9%] (p=0.084) | +6.4% |

- The Dec subset is contained in the full sample, so it is not an independent replication.
- Tier cells by favorite ML (6 cells, BH across them): all BH q >= 0.648, except a degenerate n=3 cell in [0.80+], which is excluded for n < 30.
- ROI CI lower bound is below zero in both windows, so no real-ask ROI edge is established.

## 5. Bust-mode diagnostics (descriptive, pooled F1-F3)

Bust = favorite fails to cover (loses by k or more).

- **NHL (+1.5 busts, n=623 of 2,732):** fav-home share 0.615 vs base 0.641; backup-goalie share 0.328 vs base 0.317; fav B2B share 0.119 vs base 0.112; total-tercile counts flat (212/211/200). No conditioning signal.
- **NFL:** bust rest 7.5 days vs base 7.6; fav-home share 0.566 vs base 0.590. No rest signal.
- **NBA:** fav-home share 0.566 vs base 0.592. Fav-away covers lower in every cushion.
- **NCAAB:** fav-home share 0.647 vs base 0.703. Away favorites bust more often (+1.5 hit: home 0.753, away 0.681).
- **Not testable locally:** NHL empty-net goals (no per-game flag), NBA B2B and star rest (no per-game rest for NBA), NFL turnovers (not in `nfl_games.csv`).

## 6. Gate evaluation

- **EDGE: FAIL (not evaluable).** Requires positive post-fee ROI in F1 and F2 on real asks. Neither fold has asks. NHL Dec ROI is positive but its CI includes zero and it is not replicated.
- **DEPLOYABLE FIX: FAIL.** Calibration (`hit - ask`, CI > 0) is not computable for F1/F2. The Dec NHL raw calibration CI is > 0 (+0.061 [+0.017, +0.106]) but is a single short window. Lock-level candidates lack verified asks.
- **Verdict: NO EDGE.**

## 7. Multiplicity and limitations

- Historical cells (498) are descriptive; no price means no ROI test, so BH/Holm were applied only to the 6 NHL real-ask tier cells.
- NBA tiers are a spread-implied proxy, not a market probability.
- NHL 2026-27 has only 148 historical games and NBA has no 2026-27 results, so F3 is thin.
- Historical fav +k hit rates are not ask-referenced. A future FBQ should capture historical or live cushion asks (`KXNCAAMBSPREAD`, `KXNBASPREAD`, `KXNFLSPREAD`, `KXNHLSPREAD` strikes) before revisiting any ROI test.
- Git: the HARD RULES say no commit or push, which conflicts with the spec's "local git commit --only" line. The stricter rule was followed: nothing committed.

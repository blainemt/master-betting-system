**These dates have all been used in earlier research: the results below can only KILL an idea or NOMINATE it for a forward paper test on new games. Nothing here is a promotion.**

# FBQ-865: Resting limit at the mid on 85–95c Kalshi legs — fill rate and adverse selection

**VERDICT: KILL.** A resting limit at the mid on 85–95c legs does not have a positive, fee-adjusted out-of-sample edge. Fills are not strongly adversely selected, but the mid entry itself is worth roughly zero before fill risk, and the fill rate is low. No cell or train-selected rule passes the pre-declared bar.

Written December 27, 2026 (Pacific). Research only: no bets, no orders, no network, no protected databases, no live code or model edits. All new files are inside `research/freebuff_runs/`.

## 1. Executive summary

1. **The mid is not cheap.** On all 50,022 legs, outcomes match the raw mid: `hit - mid = +0.08pp` (date-cluster `t = 0.36`), which matches the Dec 27 finding. The ask overpays by **1.69c** on average (`85–89c`: 1.48c; `90–95c`: 1.83c). By split, `hit - mid` is `+0.93pp` train (`t 1.17`), `-0.07pp` test (`t -0.23`), `+0.21pp` holdout (`t 0.53`). No split has a significant positive mid gap. Mid-entry ROI with the maker fee stress is `+0.85%` train, `-0.28%` test, `+0.04%` holdout.
2. **Mid limits fill only about 1 in 10 times on the T-60 path.** On the holdout T-60 snapshot path (14,295 legs with T-60 ask in 85–95c and at least one later pre-tip snapshot), the ask later quotes at or below the T-60 mid for **10.45%** of legs (1,494 fills; SE 0.45pp; date cluster). By sport: NBA 10.34%, NCAAB 11.75%, NHL 5.76%, NFL 12.56%. By band: 85–89c 10.02%, 90–95c 10.76%. The snapshot path is on a ~30-minute grid, so true continuous fills are higher; the mandated `shadow_sim` cache (finer quote path, entry median T-21) gives an 85–95c mid-limit fill rate of **25.93%** (95% game-bootstrap CI 23.6–28.5%; date CI 22.3–30.2%), with join-bid 9.49% and bid+1c 24.41%.
3. **Fills are mildly worse, not catastrophically worse.** T-60 mid fills hit **88.76%** vs **89.41%** for unfilled legs (`-0.66pp`, SE 0.99pp, `t -0.66`; 85–89c `-1.47pp`, `t -0.84`; 90–95c `-0.27pp`, `t -0.23`). In `shadow_sim`, mid fills hit 88.73% vs 89.72% (`-0.99pp`, SE 1.58pp, `t -0.62`; bootstrap CI -4.31pp to +2.41pp by game). The counterargument is directionally true in the 2c-spread midpoint cell (18.37% fill rate, `-2.94pp` hit gap, `t -1.96`), but the overall adverse-selection estimate is small and not significant.
4. **No positive out-of-sample ROI after fees.** T-60 mid fills returned **-0.67%** per fill with the `0.0175*P*(1-P)` maker fee stress (SE 1.08pp, `t -0.62`; `-0.48%` at zero fee), and **-$0.0006 per $1 posted** per posted order. Taker entry at the ask on the same legs returned `-1.63%` (`t -3.59`). `shadow_sim` mid fills returned `+0.25%` with the continuous fee stress (`t 0.16`; `+0.45%` at zero fee), or `-0.67%` under the FBQ-400 ceil-fee sensitivity; the bootstrap ROI CI includes zero and negative values. No cell is positive and significant in both test and holdout.
5. **Train cannot pick a usable rule.** The mechanical train pick (sport x band, n >= 100, highest `hit - mid`) is NCAAF 90–95c (`+3.71pp` train, `t 2.78`; mid ROI `+4.01%`). In test it collapses to `+0.18pp` (`t 0.32`, ROI `+0.03%`), and NCAAF has no holdout rows or Dec snapshot path. Restricted to sports with Dec path data, the train pick is NFL 85–89c (`+2.24pp` train, `t 0.52`): test `+0.96pp` (`t 1.08`), holdout calibration `-0.27pp` (`t -0.09`), and 22 holdout T-60 fills (ROI `+10.3%`, `t 1.91`, n=22). That fails the pre-declared bar (needs same sign and |t| >= 2.0 in both test and holdout, plus positive OOS ROI) and is noise.
6. **Ledger:** 209 variants (70 calibration, 103 T-60 path, 36 shadow-sim cells), all listed in section 12 and in `fbq865_work/fbq865_ledger.csv`. Zero nominated.

## 2. Inputs and integrity checks

| Item | Result |
|---|---|
| Leg export | `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` |
| SHA-256 | `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0` |
| Rows | 50,022 |
| Split counts (date) | train (<= 2026-09-30) 2,929 / 149 dates; test (2026-10-01..2026-11-30) 30,301 / 61 dates; holdout (2026-12-01..2026-12-26) 16,792 / 24 dates |
| Sport counts | NCAAB 17,478; NBA 13,615; NCAAF 10,816; NFL 5,910; NHL 2,203 |
| Holdout sport coverage | NBA 8,958; NCAAB 5,830; NHL 1,501; NFL 503; NCAAF 0 |
| Ask bands | 85–89c 20,425; 90–95c 29,597 (holdout: 6,891 / 9,901) |
| Snapshot path | `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet`: 3,028,906 rows, 523 snapshots, ET dates 2026-12-03..2026-12-26 only |
| Holdout join | 16,414 of 16,792 holdout legs join snapshot ticker+side; 15,226 have a T-60 snapshot in (45,75] nearest 60 and >= 1 later pre-tip snapshot; 14,295 have T-60 ask in 85–95c (85–89: 5,928; 90–95: 8,367) |
| Snapshot path timing | T-60 entry snapshot median `minutes_to_tip = 51.95` (range 46.06–72.78); 14,775 legs have 1 later snapshot, 451 have 2 |
| Shadow-sim cache | `research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet`: 9,989 rows / 10 ET dates (2026-12-08..2026-12-21); 85–95c subset 1,917 (NBA 1,294; NCAAB 500; NHL 123) |
| Outcome check | 3,937 holdout legs compared with `research/forward_tracker/results.jsonl`: 0 mismatches |
| Cutoff guard | 0 JSONL rows with date >= 2026-12-27; snapshot ET max date 2026-12-26 |
| Other checks | 9 of 15,226 T-60 legs have ET date != JSONL date (used JSONL `date` for clusters/split); 16 ticker-sides have >1 `game_start_utc` in the snapshot subset |
| Tool paths | `research/freebuff_runs/maker_fill_simulator.py` and `fbq404_work/shadow_sim.parquet` do not exist on this box; used the available copies `xres042_work/inputs/maker_fill_simulator.py` and `xres042_work/inputs/shadow_sim.parquet` |

**Critical data limit:** the snapshot path file only covers Dec 3–26, 2026 (holdout). There is no quote path for train or test, so fill rates and fill-conditional hit rates can only be measured on holdout. Train can only choose a mid-vs-ask calibration cell; it cannot choose or validate a fill rule. All path results below are holdout-only and are not a forward paper test.

## 3. Definitions and method

- **Mid / mid limit.** Calibration mid = `(bid + ask) / 2`. The executable Kalshi limit at the mid is `L_mid = min(max(floor(mid*100)/100, bid), ask - 0.01)`. Because Kalshi asks are in cents, `ask_later <= mid` is equivalent to `ask_later <= floor(mid)`, so the crossing rule uses `L_mid`. On a 1c spread the mid is not a tradable tick and `L_mid = bid`; on a 2c spread `L_mid = bid + 1c`.
- **T-60 mid / entry.** On the snapshot path, pick the single snapshot with `minutes_to_tip` in (45, 75] nearest 60 (FBQ-400 `TARGET_BINS`). `L_mid` is computed from that snapshot's bid/ask. Entry is at that snapshot; future asks are snapshots strictly later (smaller `minutes_to_tip`) and before tip.
- **Fill rule (strict quote crossing).** `fill = 1` if `min(side_ask on later snapshots) <= L + 1e-9`. Variants: `L_mid` (primary), `L_bid` (join bid), `L_1c = min(bid + 1c, ask - 1c)`. This is quote crossing, not trade-through; the 30-minute snapshot grid undercounts continuous fills.
- **Ask bands.** Defined on the quote ask for the 50,022-leg calibration (`85–89c`: `0.85 <= ask < 0.90`; `90–95c`: `0.90 <= ask <= 0.95`). For the T-60 path test, the primary population is defined on **T-60 ask** in the band; a sensitivity uses the export quote ask band (`jsonl_band`, all 15,226 legs).
- **Fees (brief formula).** Taker `0.07 * P * (1-P)`; maker fee stress `0.0175 * P * (1-P)`, where `P` is the fill/entry price. Profit per $1 contract = `hit - P - fee`. The FBQ-400 simulator also reports its default ceil-fee sensitivity (`ceil(rate*P*(1-P)*100)/100` per contract) separately.
- **Standard errors.** Influence-function cluster SE with `G/(G-1)` correction, clustered by game and by date; the larger of the two is reported with the t-stat. For fill vs unfilled differences both groups share the cluster.
- **Splits.** train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26. Rules are chosen on train only.
- **Shadow-sim (mandatory FBQ-400 check).** `maker_fill_simulator.standardize_shadow_cache()` on `shadow_sim.parquet`; `future_min_ask = min_side_ask_pretip` (strictly after each entry to tip); 85–95c ask subset; filled at `L_bid`, `L_1c` (`fill_at_L_plus_1c`), and `L_mid` (constructed). Pooled rows also use `maker_fill_simulator.cell_stats(..., B=500)` for the mandated clustered bootstrap CIs.

## 4. Does the outcome match the mid? Split calibration

Table 4.1 — All 50,022 legs, by split (all sports, both ask bands). `hit - mid` and `hit - ask` are gaps per $1 contract in percentage points; ROIs are per $1 contract after the stated fee and are unconditional (assume mid fills).

| Split | n | hit | hit - mid (pp) | SE | t | cluster | hit - ask (pp) | t | mid ROI maker % | t | ask ROI taker % | t |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| train | 2,929 | 0.8873 | +0.93 | 0.79 | 1.17 | date | -1.34 | -1.55 | +0.85 | 0.94 | -2.16 | -2.25 |
| test | 30,301 | 0.8842 | -0.07 | 0.30 | -0.23 | date | -1.99 | -5.97 | -0.28 | -0.83 | -2.84 | -7.76 |
| holdout | 16,792 | 0.8934 | +0.21 | 0.39 | 0.53 | date | -0.96 | -2.52 | +0.04 | 0.10 | -1.72 | -4.13 |

Table 4.2 — Calibration by split and ask band (all sports).

| Split | Band | n | hit | hit - mid (pp) | t | hit - ask (pp) | t | mid ROI maker % | t | ask ROI taker % | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 85-89 | 1,296 | 0.8426 | -0.36 | -0.26 | -2.71 | -1.92 | -0.69 | -0.43 | -3.99 | -2.48 |
| train | 90-95 | 1,633 | 0.9228 | +1.95 | 2.58 | -0.26 | -0.33 | +2.00 | 2.39 | -0.80 | -0.93 |
| test | 85-89 | 12,238 | 0.8517 | -0.31 | -0.74 | -1.91 | -4.39 | -0.61 | -1.25 | -3.07 | -6.19 |
| test | 90-95 | 18,063 | 0.9062 | +0.09 | 0.30 | -2.04 | -6.46 | -0.06 | -0.18 | -2.70 | -7.96 |
| holdout | 85-89 | 6,891 | 0.8666 | +0.71 | 1.41 | -0.40 | -0.81 | +0.58 | 0.99 | -1.35 | -2.43 |
| holdout | 90-95 | 9,901 | 0.9120 | -0.14 | -0.40 | -1.35 | -3.83 | -0.31 | -0.78 | -1.96 | -5.21 |

Table 4.3 — Calibration by split and sport (all bands pooled).

| Split | Sport | n | hit | hit - mid (pp) | t | hit - ask (pp) | t | mid ROI maker % | t | ask ROI taker % | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train | NCAAB | 2,004 | 0.8797 | +0.47 | 0.45 | -1.86 | -1.75 | +0.33 | 0.28 | -2.76 | -2.34 |
| train | NCAAF | 523 | 0.8987 | +2.62 | 1.55 | -0.49 | -0.20 | +2.79 | 1.45 | -1.20 | -0.46 |
| train | NFL | 402 | 0.9104 | +0.99 | 0.43 | +0.12 | 0.05 | +0.93 | 0.36 | -0.49 | -0.20 |
| test | NBA | 4,657 | 0.8873 | -0.94 | -1.13 | -1.93 | -2.31 | -1.23 | -1.32 | -2.76 | -3.01 |
| test | NCAAB | 9,644 | 0.8837 | +0.07 | 0.13 | -2.27 | -3.47 | -0.12 | -0.21 | -3.14 | -4.35 |
| test | NCAAF | 10,293 | 0.8728 | -0.17 | -0.31 | -2.76 | -5.07 | -0.41 | -0.66 | -3.73 | -6.20 |
| test | NFL | 5,005 | 0.9031 | +0.47 | 0.62 | -0.29 | -0.39 | +0.34 | 0.41 | -0.96 | -1.18 |
| test | NHL | 702 | 0.9017 | +1.51 | 1.31 | +0.83 | 0.72 | +1.51 | 1.16 | +0.19 | 0.15 |
| holdout | NBA | 8,958 | 0.8942 | +0.27 | 0.44 | -0.78 | -1.25 | +0.12 | 0.17 | -1.53 | -2.23 |
| holdout | NCAAB | 5,830 | 0.8925 | +0.13 | 0.22 | -1.34 | -2.37 | -0.05 | -0.07 | -2.12 | -3.42 |
| holdout | NFL | 503 | 0.9066 | +0.80 | 0.38 | +0.27 | 0.13 | +0.71 | 0.31 | -0.37 | -0.16 |
| holdout | NHL | 1,501 | 0.8881 | -0.08 | -0.08 | -0.95 | -0.91 | -0.28 | -0.24 | -1.75 | -1.53 |

The `qmb == 60` subset (15,124 legs with the export quote exactly at T-60) gives the same picture: train `hit - mid +0.85pp` (`t 0.85`), test `-0.07pp` (`t -0.23`), holdout `+0.21pp` (`t 0.53`). Full sport x band cells are in the ledger appendix.

## 5. How often does a T-60 mid limit fill? (holdout snapshot path)

Primary population: holdout legs with a T-60 snapshot, at least one later pre-tip snapshot, and T-60 ask in 85–95c (n = 14,295). Fill rule: later minimum side ask <= `L_mid`.

Table 5.1 — T-60 mid fill rate, hit rates, and adverse selection by sport and ask band (all fills use `L_mid`).

| Sport | Band | n | games | dates | fills | fill % | SE pp | t | cluster | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| ALL | ALL | 14,295 | 882 | 19 | 1,494 | 10.45 | 0.45 | 23.15 | date | 88.76 | 89.41 | -0.66 | 0.99 | -0.66 | game | -0.67 | -0.62 | -0.48 |
| ALL | 85-89 | 5,928 | 867 | 19 | 594 | 10.02 | 0.46 | 21.65 | date | 85.35 | 86.82 | -1.47 | 1.75 | -0.84 | date | -1.52 | -0.84 | -1.29 |
| ALL | 90-95 | 8,367 | 880 | 19 | 900 | 10.76 | 0.57 | 19.00 | date | 91.00 | 91.27 | -0.27 | 1.17 | -0.23 | game | -0.13 | -0.11 | +0.02 |
| NBA | ALL | 7,685 | 109 | 17 | 795 | 10.34 | 0.66 | 15.74 | date | 89.18 | 89.51 | -0.32 | 1.32 | -0.25 | game | -0.15 | -0.11 | +0.03 |
| NBA | 85-89 | 3,421 | 109 | 17 | 328 | 9.59 | 0.64 | 14.93 | game | 86.28 | 87.07 | -0.79 | 2.10 | -0.37 | game | -0.54 | -0.24 | -0.30 |
| NBA | 90-95 | 4,264 | 109 | 17 | 467 | 10.95 | 0.90 | 12.18 | date | 91.22 | 91.49 | -0.27 | 1.66 | -0.16 | game | +0.10 | 0.05 | +0.26 |
| NCAAB | ALL | 4,826 | 623 | 17 | 567 | 11.75 | 0.51 | 22.97 | game | 87.83 | 89.46 | -1.63 | 1.75 | -0.93 | game | -1.77 | -0.93 | -1.59 |
| NCAAB | 85-89 | 1,689 | 608 | 17 | 208 | 12.31 | 0.80 | 15.32 | game | 82.69 | 86.63 | -3.94 | 3.20 | -1.23 | date | -4.50 | -1.37 | -4.27 |
| NCAAB | 90-95 | 3,137 | 621 | 17 | 359 | 11.44 | 0.66 | 17.25 | date | 90.81 | 90.96 | -0.16 | 1.82 | -0.09 | game | -0.27 | -0.14 | -0.11 |
| NHL | ALL | 1,354 | 116 | 16 | 78 | 5.76 | 0.74 | 7.80 | game | 87.18 | 88.79 | -1.61 | 4.34 | -0.37 | date | -2.08 | -0.41 | -1.89 |
| NHL | 85-89 | 647 | 116 | 16 | 36 | 5.56 | 1.08 | 5.17 | date | 86.11 | 86.58 | -0.47 | 5.85 | -0.08 | date | -0.46 | -0.07 | -0.23 |
| NHL | 90-95 | 707 | 116 | 16 | 42 | 5.94 | 0.98 | 6.06 | date | 88.10 | 90.83 | -2.73 | 5.95 | -0.46 | date | -3.39 | -0.51 | -3.24 |
| NFL | ALL | 430 | 34 | 9 | 54 | 12.56 | 1.84 | 6.83 | game | 94.44 | 89.36 | +5.08 | 4.24 | 1.20 | date | +5.40 | 1.01 | +5.59 |
| NFL | 85-89 | 171 | 34 | 9 | 22 | 12.87 | 2.57 | 5.01 | game | 95.45 | 84.56 | +10.89 | 5.98 | 1.82 | game | +10.26 | 1.91 | +10.53 |
| NFL | 90-95 | 259 | 34 | 9 | 32 | 12.36 | 2.43 | 5.08 | date | 93.75 | 92.51 | +1.24 | 6.69 | 0.19 | game | +2.24 | 0.33 | +2.39 |

Overall (85–95c T-60 ask): **10.45%** fill rate (1,494 / 14,295; SE 0.45pp). The export-quote-band sensitivity (all 15,226 holdout legs, including 931 whose T-60 ask had moved outside 85–95c) gives **10.78%** fill (1,641 / 15,226; SE 0.49pp), hit fill 88.97% vs 89.39% unfilled (`-0.42pp`, `t -0.45`), ROI/fill `-0.96%` (`t -0.93`).

Table 5.2 — Limit-style and spread sensitivity (all sports). `L_mid` is the primary; `L_bid` and `L_1c` show the neighboring passive limits. Spread buckets are on the T-60 snapshot spread.

| Variant | n | fills | fill % | SE pp | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| T60_MID|t60_band|ALL|ALL | 14,295 | 1,494 | 10.45 | 0.45 | 88.76 | 89.41 | -0.66 | 0.99 | -0.66 | game | -0.67 | -0.62 | -0.48 |
| T60_BID|t60_band|ALL|ALL | 14,295 | 545 | 3.81 | 0.31 | 90.28 | 89.31 | +0.97 | 1.48 | 0.65 | date | +1.46 | 0.93 | +1.65 |
| T60_BID1C|t60_band|ALL|ALL | 14,295 | 1,399 | 9.79 | 0.45 | 88.78 | 89.41 | -0.63 | 1.03 | -0.61 | game | -0.61 | -0.55 | -0.42 |
| T60_MID|jsonl_band|ALL|ALL | 15,226 | 1,641 | 10.78 | 0.49 | 88.97 | 89.39 | -0.42 | 0.95 | -0.45 | game | -0.96 | -0.93 | -0.78 |
| T60_BID|jsonl_band|ALL|ALL | 15,226 | 581 | 3.82 | 0.31 | 90.36 | 89.31 | +1.05 | 1.41 | 0.75 | date | +1.16 | 0.79 | +1.35 |
| T60_BID1C|jsonl_band|ALL|ALL | 15,226 | 1,511 | 9.92 | 0.47 | 88.82 | 89.41 | -0.59 | 1.00 | -0.59 | game | -1.02 | -0.95 | -0.85 |
| T60_MID|t60_band|spread_1c|ALL | 6,758 | 428 | 6.33 | 0.45 | 91.36 | 88.89 | +2.46 | 1.66 | 1.48 | date | +2.56 | 1.42 | +2.76 |
| T60_MID|t60_band|spread_2c|ALL | 4,334 | 796 | 18.37 | 0.89 | 87.31 | 90.25 | -2.94 | 1.50 | -1.96 | game | -2.50 | -1.58 | -2.32 |
| T60_MID|t60_band|spread_3-5c|ALL | 3,037 | 257 | 8.46 | 0.65 | 88.72 | 89.35 | -0.64 | 2.22 | -0.29 | game | -0.55 | -0.22 | -0.36 |
| T60_MID|t60_band|spread_gt5c|ALL | 166 | 13 | 7.83 | 2.36 | 92.31 | 92.81 | -0.50 | 7.65 | -0.07 | date | +3.61 | 0.43 | +3.81 |

Key readings:
- The 1c-spread cell (47% of legs) has `L_mid = bid`; it fills 6.33% and shows **positive** fill hit selection (`+2.46pp`, `t 1.48`, not significant; ROI `+2.56%`, `t 1.42`).
- The 2c-spread cell has `L_mid = bid + 1c`; it fills 18.37% and shows the clearest adverse selection (`-2.94pp`, SE 1.50pp, `t -1.96`; ROI `-2.50%`, `t -1.58`). This supports the counterargument that midpoint fills happen more often on legs that get worse.
- Join-bid fills are only 3.81% of legs and are slightly positively selected (`+0.97pp`, `t 0.65`; ROI `+1.46%`, `t 0.93`), but not significant. Bid+1c fills 9.79% and is slightly negative (`-0.63pp`, `t -0.61`).

## 6. Mandated FBQ-400 shadow_sim adverse-selection simulation

Ran `maker_fill_simulator.py` against `shadow_sim.parquet` (available path; `fbq404_work/shadow_sim.parquet` is absent). The 85–95c subset has 1,917 legs across 296 games and 10 ET dates (2026-12-08..2026-12-21). Entries are the cache's own (median `minutes_to_tip = 21.4`, i.e. late pregame, not T-60), and future min ask is strictly after entry to tip. `L_mid` is constructed from bid/ask exactly as in section 3.

Table 6.1 — Pooled 85–95c and band breakdown (all sports). Continuous fee stress `0.0175*P*(1-P)` for the ROI columns; FBQ-400 ceil-fee ROI and bootstrap CIs are listed below.

| Variant | Band | n | fills | fill % | SE pp | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| SHADOW_BID|ALL|ALL | ALL | 1,917 | 182 | 9.49 | 1.08 | 89.01 | 89.51 | -0.50 | 2.63 | -0.19 | game | +1.12 | 0.41 | +1.33 |
| SHADOW_BID|ALL|85-89 | 85-89 | 876 | 102 | 11.64 | 1.72 | 85.29 | 87.34 | -2.04 | 3.93 | -0.52 | game | -0.91 | -0.20 | -0.66 |
| SHADOW_BID|ALL|90-95 | 90-95 | 1,041 | 80 | 7.68 | 0.87 | 93.75 | 91.26 | +2.49 | 2.76 | 0.90 | game | +3.57 | 1.26 | +3.75 |
| SHADOW_BID1C|ALL|ALL | ALL | 1,917 | 468 | 24.41 | 2.00 | 88.89 | 89.65 | -0.76 | 1.64 | -0.46 | game | +0.39 | 0.25 | +0.60 |
| SHADOW_BID1C|ALL|85-89 | 85-89 | 876 | 238 | 27.17 | 2.39 | 87.82 | 86.83 | +0.98 | 2.30 | 0.43 | game | +1.86 | 0.76 | +2.11 |
| SHADOW_BID1C|ALL|90-95 | 90-95 | 1,041 | 230 | 22.09 | 1.97 | 90.00 | 91.86 | -1.86 | 2.31 | -0.81 | game | -1.04 | -0.45 | -0.88 |
| SHADOW_MID|ALL|ALL | ALL | 1,917 | 497 | 25.93 | 1.90 | 88.73 | 89.72 | -0.99 | 1.58 | -0.62 | game | +0.25 | 0.16 | +0.45 |
| SHADOW_MID|ALL|85-89 | 85-89 | 876 | 255 | 29.11 | 2.66 | 87.84 | 86.80 | +1.05 | 2.32 | 0.45 | game | +1.88 | 0.75 | +2.12 |
| SHADOW_MID|ALL|90-95 | 90-95 | 1,041 | 242 | 23.25 | 1.67 | 89.67 | 91.99 | -2.32 | 2.33 | -0.99 | game | -1.37 | -0.61 | -1.22 |

Table 6.2 — By sport (both bands).

| Variant | Sport | n | fills | fill % | SE pp | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| SHADOW_BID|NBA|ALL | NBA | 1,294 | 135 | 10.43 | 1.66 | 87.41 | 89.73 | -2.33 | 3.30 | -0.70 | game | -0.66 | -0.19 | -0.45 |
| SHADOW_BID|NCAAB|ALL | NCAAB | 500 | 40 | 8.00 | 1.19 | 92.50 | 89.35 | +3.15 | 6.63 | 0.48 | date | +5.16 | 0.88 | +5.38 |
| SHADOW_BID|NHL|ALL | NHL | 123 | 7 | 5.69 | 1.80 | 100.00 | 87.93 | +12.07 | 3.67 | 3.29 | date | +12.14 | 24.23 | +12.36 |
| SHADOW_BID1C|NBA|ALL | NBA | 1,294 | 342 | 26.43 | 2.83 | 88.30 | 89.92 | -1.61 | 1.90 | -0.85 | game | -0.31 | -0.17 | -0.11 |
| SHADOW_BID1C|NCAAB|ALL | NCAAB | 500 | 101 | 20.20 | 2.58 | 89.11 | 89.72 | -0.62 | 4.11 | -0.15 | date | +0.89 | 0.24 | +1.10 |
| SHADOW_BID1C|NHL|ALL | NHL | 123 | 25 | 20.33 | 5.52 | 96.00 | 86.73 | +9.27 | 9.31 | 1.00 | date | +8.04 | 1.51 | +8.25 |
| SHADOW_MID|NBA|ALL | NBA | 1,294 | 363 | 28.05 | 2.51 | 87.88 | 90.12 | -2.24 | 1.81 | -1.24 | game | -0.78 | -0.42 | -0.58 |
| SHADOW_MID|NCAAB|ALL | NCAAB | 500 | 107 | 21.40 | 2.82 | 89.72 | 89.57 | +0.15 | 4.15 | 0.04 | date | +1.58 | 0.45 | +1.79 |
| SHADOW_MID|NHL|ALL | NHL | 123 | 27 | 21.95 | 6.86 | 96.30 | 86.46 | +9.84 | 9.15 | 1.07 | date | +8.84 | 1.70 | +9.06 |

Table 6.3 — Mandated pooled FBQ-400 `cell_stats` output (clustered bootstrap, B=500; `ask_crosses_bid_pretip` = `fill_at_L` at the bid).

| Variant | fill rate | game CI | date CI | E[hit \| fill] | E[hit \| unfill] | adverse vs unfill | game CI | date CI | ROI/fill ceil | game CI | ROI/fill fee0 |
|---|---:|---|---|---:|---:|---:|---|---|---:|---|---:|
| SHADOW_BID|ALL|ALL | 9.49% | [8.0%, 11.3%] | [7.8%, 12.0%] | 0.8901 | 0.8951 | -0.50pp | [-5.92, +4.33] | [-3.46, +3.35] | +0.19% | [-5.41%, +5.48%] | +1.33% |
| SHADOW_BID1C|ALL|ALL | 24.41% | [22.1%, 26.9%] | [20.6%, 28.5%] | 0.8889 | 0.8965 | -0.76pp | [-3.95, +2.70] | [-3.08, +0.96] | -0.53% | [-3.72%, +2.94%] | +0.60% |
| SHADOW_MID|ALL|ALL | 25.93% | [23.6%, 28.5%] | [22.3%, 30.2%] | 0.8873 | 0.8972 | -0.99pp | [-4.31, +2.41] | [-3.07, +0.80] | -0.67% | [-3.85%, +2.72%] | +0.45% |

The mandated strict-crossing bid fill (`ask_crosses_bid_pretip`) is 9.49% with E[hit | fill] = 89.01% vs 89.51% unfilled (`-0.50pp`, `t -0.19`); bid+1c fill is 24.41% with `-0.76pp` (`t -0.46`) and ROI/fill `+0.39%` (`t 0.25`). The mid-limit estimate is 25.93% fill with `-0.99pp` adverse selection (`t -0.62`) and `+0.25%` ROI/fill (`t 0.16`, fee stress; `+0.45%` fee 0). Per-sport mid ROI is negative for NBA (`-0.78%`, `t -0.42`) and positive but noisy for NCAAB (`+1.58%`, `t 0.45`) and NHL (`+8.84%`, `t 1.70`, 27 fills). Nothing is significant after clustering.

## 7. Train-selected rule (chosen on train only)

Decision rule fixed before reading outcomes: among train sport x band cells with n >= 100, choose the cell with the highest train `hit - mid`; evaluate it on test and holdout (calibration) and on holdout T-60 path fills if that sport exists in the Dec snapshot path.

Table 7.1 — Train-selected rules.

| Pick | Rule | Train n | Train hit - mid (pp) | Train t | Train mid ROI % | Test n | Test hit - mid (pp) | Test t | Test mid ROI % | Holdout n | Holdout hit - mid (pp) | Holdout t | Holdout mid ROI % | Holdout T-60 path |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Mechanical (all sports) | NCAAF 90–95c | 334 | +3.71 | 2.78 | +4.01 | 5,621 | +0.18 | 0.32 | +0.03 | 0 | — | — | — | no NCAAF rows or snapshot path |
| Path-covered sports only | NFL 85–89c | 138 | +2.24 | 0.52 | +2.36 | 1,892 | +0.96 | 1.08 | +0.87 | 204 | -0.27 | -0.09 | -0.55 | 171 legs, 22 fills, fill 12.9%, hit fill 95.5% vs 84.6%, ROI/fill +10.3% (`t 1.91`), adverse `+10.9pp` (`t 1.82`) |

Neither pick qualifies. The mechanical NCAAF pick fails in test (ROI `+0.03%`, `t 0.04`) and has no holdout path. The path-covered NFL pick has only 22 holdout fills and does not replicate in holdout calibration (`-0.27pp`, `t -0.09`); its path ROI `t 1.91` is below the |t| >= 2 bar and comes from 209 tested variants. No rule is nominated.

## 8. Counterargument first: are fills mostly on legs that get worse?

Yes, by construction each fill is a price drop from the T-60 mid. The data show a **mild** adverse-selection effect, not a large one:
- T-60 mid fills: hit rate 88.76% vs 89.41% unfilled (`-0.66pp`, SE 0.99pp, `t -0.66`); 85–89c `-1.47pp` (`t -0.84`); 90–95c `-0.27pp` (`t -0.23`).
- Spread split: 2c-spread mid fills (the true midpoint, `L = bid + 1c`) show the worst selection: `-2.94pp` (`t -1.96`) and `-2.50%` ROI/fill. 1c-spread floor-mid fills (= join bid) show slightly positive selection (`+2.46pp`, `t 1.48`), so averaging them hides the 2c-spread weakness.
- `shadow_sim`: mid fills `-0.99pp` (`t -0.62`; game-bootstrap CI `-4.31` to `+2.41pp`); bid fills `-0.50pp` (`t -0.19`); bid+1c `-0.76pp` (`t -0.46`). All CIs include zero.
- Even if fills were not adverse at all (zero selection), the T-60 mid entry would earn only `hit - L_mid - maker fee ≈ -0.48%` before adverse selection, because outcomes already match the mid. The problem is the missing edge, not a large fill-selection penalty.

## 9. Verdict

**KILL.**

- Resting at the T-60 mid on 85–95c legs fills ~10.45% on the T-60 snapshot path (25.93% in the finer late-pregame `shadow_sim` cache at a different entry time).
- Fills are only mildly adversely selected (T-60 `-0.66pp`, `t -0.66`; shadow `-0.99pp`, `t -0.62`; 2c-spread cell `-2.94pp`, `t -1.96`).
- Mid-entry ROI is ~zero before fill risk (holdout `+0.04%`, `t 0.10`; test `-0.28%`, `t -0.83`) and negative after fill risk in the T-60 path (`-0.67%` per fill, `t -0.62`; `-0.48%` at zero fee). `shadow_sim` mid ROI is `+0.25%` continuous-fee (`t 0.16`) and `-0.67%` under the FBQ-400 ceil fee, with CIs spanning zero.
- No train-selected rule survives test and holdout; no cell has a positive, significant OOS result in both test and holdout. These dates were used before, so only a forward paper test on new games could promote anything; nothing here earns one.

## 10. Limitations

1. **No train/test quote path.** `kalshi_pregame_snapshots.parquet` (and all copies / `quote_time_log`) only cover Dec 3–26, 2026. Fill rates, fill-conditional hit rates, and the mid-limit ROI are holdout-only; train can only select from calibration (`hit - mid`). This is not a full walk-forward fill test.
2. **Coarse quote grid.** Quote logs are ~30 minutes apart. The T-60 entry snapshot is a median `T-52` (window 45–75 nearest 60) and only 1–2 later snapshots exist. This undercounts continuous-path fills. The `shadow_sim` cache has a finer quote path but entries near T-21, not T-60.
3. **Quote crossing vs trade-through.** Fill means a quote at or below the limit, not trades that printed through the limit. This is optimistic versus trade-through and still does not produce a positive edge.
4. **Band / timing mismatch.** The 50,022-leg export uses the last pregame quote for Dec (median ~T-21 for holdout), while the T-60 path test uses T-60 ask. 931 of 15,226 holdout legs had T-60 ask outside 85–95c; the export-band sensitivity gives the same answer (10.78% fill, ROI `-0.96%`).
5. **No NCAAF path.** NCAAF has 10,816 test legs but 0 holdout legs and no snapshot path; the mechanical train pick (NCAAF 90–95c) cannot be path-tested and dies in test.
6. **Fees.** The brief formula `0.0175*P*(1-P)` is continuous. The FBQ-400 simulator ceil-fee sensitivity (1-contract ceil) is harsher and produces even lower ROI; both are reported. Series-specific maker fee zero vs 0.0175 could help zero-fee prop series by at most ~0.2pp on these prices, not enough to change the verdict.
7. **Minor data notes.** 16 ticker-sides have >1 `game_start_utc` in the snapshot subset; 9 legs had ET date != JSONL date; 3,937 holdout outcomes matched `results.jsonl` with 0 mismatches. Fixed windows (45,75] and band edges follow FBQ-400 and the export brief.

## 11. Reproduction

- Script: `research/freebuff_runs/fbq865_work/analyze_fbq865.py`
- Outputs: `research/freebuff_runs/fbq865_work/fbq865_results.json`, `research/freebuff_runs/fbq865_work/fbq865_ledger.csv`
- Run log: `research/freebuff_runs/fbq865_work/analyze_run.log`
- Run: `cd /workspace/master-betting && python3 research/freebuff_runs/fbq865_work/analyze_fbq865.py`
- Report generated by `research/freebuff_runs/fbq865_work/make_report.py`.

## 12. Full variant ledger (209 variants)

All variants are listed below. ROI columns use the brief fee formulas unless labelled ceil. `—` means not applicable / empty cell.

### L1. Calibration variants (70)

| Variant | Split | Sport | Band | n | hit | hit-mid pp | SE pp | t | cl | hit-ask pp | t | ROI mid maker % | t | ROI ask taker % | t |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| CAL|train|ALL|ALL|quote_mid | train | ALL | ALL | 2,929 | 0.8873 | +0.93 | 0.79 | 1.17 | date | -1.34 | -1.55 | +0.85 | 0.94 | -2.16 | -2.25 |
| CAL|train|ALL|85-89|quote_mid | train | ALL | 85-89 | 1,296 | 0.8426 | -0.36 | 1.37 | -0.26 | date | -2.71 | -1.92 | -0.69 | -0.43 | -3.99 | -2.48 |
| CAL|train|ALL|90-95|quote_mid | train | ALL | 90-95 | 1,633 | 0.9228 | +1.95 | 0.76 | 2.58 | game | -0.26 | -0.33 | +2.00 | 2.39 | -0.80 | -0.93 |
| CAL|train|NCAAB|ALL|quote_mid | train | NCAAB | ALL | 2,004 | 0.8797 | +0.47 | 1.05 | 0.45 | date | -1.86 | -1.75 | +0.33 | 0.28 | -2.76 | -2.34 |
| CAL|train|NCAAB|85-89|quote_mid | train | NCAAB | 85-89 | 969 | 0.8338 | -0.94 | 1.63 | -0.57 | date | -3.54 | -2.18 | -1.37 | -0.71 | -4.94 | -2.67 |
| CAL|train|NCAAB|90-95|quote_mid | train | NCAAB | 90-95 | 1,035 | 0.9227 | +1.79 | 1.04 | 1.73 | date | -0.29 | -0.27 | +1.82 | 1.59 | -0.83 | -0.71 |
| CAL|train|NCAAF|ALL|quote_mid | train | NCAAF | ALL | 523 | 0.8987 | +2.62 | 1.69 | 1.55 | date | -0.49 | -0.20 | +2.79 | 1.45 | -1.20 | -0.46 |
| CAL|train|NCAAF|85-89|quote_mid | train | NCAAF | 85-89 | 189 | 0.8571 | +0.69 | 3.93 | 0.18 | date | -1.40 | -0.35 | +0.55 | 0.12 | -2.49 | -0.54 |
| CAL|train|NCAAF|90-95|quote_mid | train | NCAAF | 90-95 | 334 | 0.9222 | +3.71 | 1.33 | 2.78 | game | +0.03 | 0.01 | +4.01 | 2.66 | -0.51 | -0.23 |
| CAL|train|NFL|ALL|quote_mid | train | NFL | ALL | 402 | 0.9104 | +0.99 | 2.30 | 0.43 | game | +0.12 | 0.05 | +0.93 | 0.36 | -0.49 | -0.20 |
| CAL|train|NFL|85-89|quote_mid | train | NFL | 85-89 | 138 | 0.8841 | +2.24 | 4.34 | 0.52 | game | +1.38 | 0.32 | +2.36 | 0.47 | +0.67 | 0.14 |
| CAL|train|NFL|90-95|quote_mid | train | NFL | 90-95 | 264 | 0.9242 | +0.34 | 1.62 | 0.21 | game | -0.53 | -0.34 | +0.23 | 0.13 | -1.06 | -0.63 |
| CAL|test|ALL|ALL|quote_mid | test | ALL | ALL | 30,301 | 0.8842 | -0.07 | 0.30 | -0.23 | date | -1.99 | -5.97 | -0.28 | -0.83 | -2.84 | -7.76 |
| CAL|test|ALL|85-89|quote_mid | test | ALL | 85-89 | 12,238 | 0.8517 | -0.31 | 0.42 | -0.74 | date | -1.91 | -4.39 | -0.61 | -1.25 | -3.07 | -6.19 |
| CAL|test|ALL|90-95|quote_mid | test | ALL | 90-95 | 18,063 | 0.9062 | +0.09 | 0.31 | 0.30 | game | -2.04 | -6.46 | -0.06 | -0.18 | -2.70 | -7.96 |
| CAL|test|NBA|ALL|quote_mid | test | NBA | ALL | 4,657 | 0.8873 | -0.94 | 0.84 | -1.13 | game | -1.93 | -2.31 | -1.23 | -1.32 | -2.76 | -3.01 |
| CAL|test|NBA|85-89|quote_mid | test | NBA | 85-89 | 1,684 | 0.8533 | -0.78 | 1.04 | -0.75 | game | -1.72 | -1.65 | -1.15 | -0.95 | -2.85 | -2.40 |
| CAL|test|NBA|90-95|quote_mid | test | NBA | 90-95 | 2,973 | 0.9065 | -1.03 | 0.81 | -1.27 | game | -2.05 | -2.53 | -1.27 | -1.43 | -2.71 | -3.11 |
| CAL|test|NCAAB|ALL|quote_mid | test | NCAAB | ALL | 9,644 | 0.8837 | +0.07 | 0.52 | 0.13 | date | -2.27 | -3.47 | -0.12 | -0.21 | -3.14 | -4.35 |
| CAL|test|NCAAB|85-89|quote_mid | test | NCAAB | 85-89 | 3,607 | 0.8464 | -0.67 | 0.71 | -0.95 | date | -2.45 | -2.86 | -1.04 | -1.25 | -3.68 | -3.78 |
| CAL|test|NCAAB|90-95|quote_mid | test | NCAAB | 90-95 | 6,037 | 0.9059 | +0.51 | 0.51 | 0.99 | date | -2.17 | -3.50 | +0.39 | 0.70 | -2.83 | -4.26 |
| CAL|test|NCAAF|ALL|quote_mid | test | NCAAF | ALL | 10,293 | 0.8728 | -0.17 | 0.54 | -0.31 | game | -2.76 | -5.07 | -0.41 | -0.66 | -3.73 | -6.20 |
| CAL|test|NCAAF|85-89|quote_mid | test | NCAAF | 85-89 | 4,672 | 0.8433 | -0.59 | 0.67 | -0.89 | date | -2.75 | -4.13 | -0.96 | -1.23 | -4.03 | -5.31 |
| CAL|test|NCAAF|90-95|quote_mid | test | NCAAF | 90-95 | 5,621 | 0.8973 | +0.18 | 0.58 | 0.32 | game | -2.77 | -4.77 | +0.03 | 0.04 | -3.50 | -5.60 |
| CAL|test|NFL|ALL|quote_mid | test | NFL | ALL | 5,005 | 0.9031 | +0.47 | 0.75 | 0.62 | game | -0.29 | -0.39 | +0.34 | 0.41 | -0.96 | -1.18 |
| CAL|test|NFL|85-89|quote_mid | test | NFL | 85-89 | 1,892 | 0.8737 | +0.96 | 0.89 | 1.08 | game | +0.27 | 0.31 | +0.87 | 0.85 | -0.58 | -0.58 |
| CAL|test|NFL|90-95|quote_mid | test | NFL | 90-95 | 3,113 | 0.9210 | +0.16 | 0.77 | 0.21 | game | -0.63 | -0.82 | +0.04 | 0.05 | -1.18 | -1.43 |
| CAL|test|NHL|ALL|quote_mid | test | NHL | ALL | 702 | 0.9017 | +1.51 | 1.16 | 1.31 | game | +0.83 | 0.72 | +1.51 | 1.16 | +0.19 | 0.15 |
| CAL|test|NHL|85-89|quote_mid | test | NHL | 85-89 | 383 | 0.8877 | +2.42 | 1.80 | 1.35 | date | +1.79 | 1.00 | +2.56 | 1.23 | +1.14 | 0.56 |
| CAL|test|NHL|90-95|quote_mid | test | NHL | 90-95 | 319 | 0.9185 | +0.42 | 1.55 | 0.27 | game | -0.31 | -0.20 | +0.31 | 0.18 | -0.88 | -0.53 |
| CAL|holdout|ALL|ALL|quote_mid | holdout | ALL | ALL | 16,792 | 0.8934 | +0.21 | 0.39 | 0.53 | date | -0.96 | -2.52 | +0.04 | 0.10 | -1.72 | -4.13 |
| CAL|holdout|ALL|85-89|quote_mid | holdout | ALL | 85-89 | 6,891 | 0.8666 | +0.71 | 0.50 | 1.41 | date | -0.40 | -0.81 | +0.58 | 0.99 | -1.35 | -2.43 |
| CAL|holdout|ALL|90-95|quote_mid | holdout | ALL | 90-95 | 9,901 | 0.9120 | -0.14 | 0.36 | -0.40 | date | -1.35 | -3.83 | -0.31 | -0.78 | -1.96 | -5.21 |
| CAL|holdout|NBA|ALL|quote_mid | holdout | NBA | ALL | 8,958 | 0.8942 | +0.27 | 0.63 | 0.44 | date | -0.78 | -1.25 | +0.12 | 0.17 | -1.53 | -2.23 |
| CAL|holdout|NBA|85-89|quote_mid | holdout | NBA | 85-89 | 3,817 | 0.8680 | +0.77 | 0.74 | 1.03 | date | -0.27 | -0.37 | +0.65 | 0.75 | -1.20 | -1.44 |
| CAL|holdout|NBA|90-95|quote_mid | holdout | NBA | 90-95 | 5,141 | 0.9136 | -0.09 | 0.63 | -0.15 | date | -1.15 | -1.84 | -0.25 | -0.36 | -1.76 | -2.61 |
| CAL|holdout|NCAAB|ALL|quote_mid | holdout | NCAAB | ALL | 5,830 | 0.8925 | +0.13 | 0.56 | 0.22 | game | -1.34 | -2.37 | -0.05 | -0.07 | -2.12 | -3.42 |
| CAL|holdout|NCAAB|85-89|quote_mid | holdout | NCAAB | 85-89 | 2,168 | 0.8649 | +0.77 | 0.78 | 0.98 | game | -0.61 | -0.78 | +0.65 | 0.71 | -1.59 | -1.79 |
| CAL|holdout|NCAAB|90-95|quote_mid | holdout | NCAAB | 90-95 | 3,662 | 0.9088 | -0.25 | 0.58 | -0.44 | game | -1.77 | -3.03 | -0.43 | -0.68 | -2.41 | -3.84 |
| CAL|holdout|NFL|ALL|quote_mid | holdout | NFL | ALL | 503 | 0.9066 | +0.80 | 2.07 | 0.38 | game | +0.27 | 0.13 | +0.71 | 0.31 | -0.37 | -0.16 |
| CAL|holdout|NFL|85-89|quote_mid | holdout | NFL | 85-89 | 204 | 0.8627 | -0.27 | 2.98 | -0.09 | game | -0.80 | -0.27 | -0.55 | -0.16 | -1.80 | -0.53 |
| CAL|holdout|NFL|90-95|quote_mid | holdout | NFL | 90-95 | 299 | 0.9365 | +1.53 | 1.94 | 0.79 | game | +1.00 | 0.51 | +1.52 | 0.72 | +0.56 | 0.27 |
| CAL|holdout|NHL|ALL|quote_mid | holdout | NHL | ALL | 1,501 | 0.8881 | -0.08 | 1.04 | -0.08 | game | -0.95 | -0.91 | -0.28 | -0.24 | -1.75 | -1.53 |
| CAL|holdout|NHL|85-89|quote_mid | holdout | NHL | 85-89 | 702 | 0.8661 | +0.48 | 1.70 | 0.28 | date | -0.32 | -0.19 | +0.32 | 0.16 | -1.27 | -0.66 |
| CAL|holdout|NHL|90-95|quote_mid | holdout | NHL | 90-95 | 799 | 0.9074 | -0.58 | 1.24 | -0.47 | game | -1.49 | -1.21 | -0.78 | -0.58 | -2.15 | -1.62 |
| CAL_T60|train|ALL|ALL|qmb60_mid | train | ALL | ALL | 1,907 | 0.8904 | +0.85 | 1.00 | 0.85 | date | -0.97 | -0.94 | +0.76 | 0.67 | -1.75 | -1.55 |
| CAL_T60|train|ALL|85-89|qmb60_mid | train | ALL | 85-89 | 864 | 0.8449 | -0.64 | 1.62 | -0.40 | date | -2.49 | -1.51 | -1.01 | -0.53 | -3.74 | -1.98 |
| CAL_T60|train|ALL|90-95|qmb60_mid | train | ALL | 90-95 | 1,043 | 0.9281 | +2.09 | 1.05 | 1.99 | date | +0.29 | 0.28 | +2.14 | 1.85 | -0.20 | -0.18 |
| CAL_T60|train|NCAAB|ALL|qmb60_mid | train | NCAAB | ALL | 1,541 | 0.8825 | +0.11 | 1.13 | 0.10 | date | -1.66 | -1.43 | -0.07 | -0.05 | -2.53 | -1.97 |
| CAL_T60|train|NCAAB|85-89|qmb60_mid | train | NCAAB | 85-89 | 734 | 0.8392 | -1.24 | 1.82 | -0.68 | date | -3.02 | -1.63 | -1.71 | -0.80 | -4.35 | -2.06 |
| CAL_T60|train|NCAAB|90-95|qmb60_mid | train | NCAAB | 90-95 | 807 | 0.9219 | +1.35 | 1.20 | 1.12 | date | -0.42 | -0.35 | +1.33 | 1.01 | -0.96 | -0.74 |
| CAL_T60|train|NCAAF|ALL|qmb60_mid | train | NCAAF | ALL | 365 | 0.9233 | +3.95 | 1.52 | 2.60 | date | +1.94 | 1.22 | +4.26 | 2.49 | +1.47 | 0.84 |
| CAL_T60|train|NCAAF|85-89|qmb60_mid | train | NCAAF | 85-89 | 130 | 0.8769 | +2.73 | 2.69 | 1.02 | game | +0.52 | 0.19 | +2.96 | 0.94 | -0.30 | -0.10 |
| CAL_T60|train|NCAAF|90-95|qmb60_mid | train | NCAAF | 90-95 | 235 | 0.9489 | +4.61 | 1.80 | 2.56 | date | +2.72 | 1.63 | +4.94 | 2.47 | +2.40 | 1.33 |
| CAL_T60|train|NFL|ALL|qmb60_mid | train | NFL | ALL | 1 | — | — | — | — | none | — | — | — | — | — | — |
| CAL_T60|train|NFL|90-95|qmb60_mid | train | NFL | 90-95 | 1 | — | — | — | — | none | — | — | — | — | — | — |
| CAL_T60|test|ALL|ALL|qmb60_mid | test | ALL | ALL | 13,217 | 0.8809 | +0.37 | 0.42 | 0.90 | date | -2.18 | -4.73 | +0.22 | 0.45 | -3.06 | -6.06 |
| CAL_T60|test|ALL|85-89|qmb60_mid | test | ALL | 85-89 | 5,592 | 0.8487 | -0.02 | 0.62 | -0.03 | date | -2.21 | -3.64 | -0.28 | -0.39 | -3.41 | -4.94 |
| CAL_T60|test|ALL|90-95|qmb60_mid | test | ALL | 90-95 | 7,625 | 0.9045 | +0.66 | 0.41 | 1.62 | game | -2.15 | -4.97 | +0.56 | 1.23 | -2.82 | -6.07 |
| CAL_T60|test|NCAAB|ALL|qmb60_mid | test | NCAAB | ALL | 6,782 | 0.8869 | +0.17 | 0.52 | 0.33 | game | -1.81 | -3.51 | -0.01 | -0.01 | -2.64 | -4.66 |
| CAL_T60|test|NCAAB|85-89|qmb60_mid | test | NCAAB | 85-89 | 2,645 | 0.8537 | -0.05 | 0.71 | -0.07 | game | -1.71 | -2.39 | -0.31 | -0.38 | -2.84 | -3.49 |
| CAL_T60|test|NCAAB|90-95|qmb60_mid | test | NCAAB | 90-95 | 4,137 | 0.9081 | +0.31 | 0.55 | 0.56 | game | -1.86 | -3.36 | +0.18 | 0.29 | -2.51 | -4.21 |
| CAL_T60|test|NCAAF|ALL|qmb60_mid | test | NCAAF | ALL | 6,433 | 0.8746 | +0.59 | 0.70 | 0.84 | date | -2.57 | -3.69 | +0.45 | 0.56 | -3.52 | -4.60 |
| CAL_T60|test|NCAAF|85-89|qmb60_mid | test | NCAAF | 85-89 | 2,947 | 0.8442 | +0.02 | 0.88 | 0.02 | date | -2.67 | -3.23 | -0.25 | -0.24 | -3.93 | -4.18 |
| CAL_T60|test|NCAAF|90-95|qmb60_mid | test | NCAAF | 90-95 | 3,486 | 0.9002 | +1.07 | 0.65 | 1.65 | date | -2.49 | -3.83 | +1.01 | 1.39 | -3.19 | -4.57 |
| CAL_T60|test|NFL|ALL|qmb60_mid | test | NFL | ALL | 2 | 1.0000 | +8.00 | 2.50 | 3.20 | game | +7.50 | 3.00 | +8.54 | 2.94 | +7.55 | 2.78 |
| CAL_T60|test|NFL|90-95|qmb60_mid | test | NFL | 90-95 | 2 | 1.0000 | +8.00 | 2.50 | 3.20 | game | +7.50 | 3.00 | +8.54 | 2.94 | +7.55 | 2.78 |
| CAL_SELECTED|test|NCAAF|90-95 | test | NCAAF | 90-95 | 5,621 | 0.8973 | +0.18 | 0.58 | 0.32 | game | -2.77 | -4.77 | +0.03 | 0.04 | -3.50 | -5.60 |
| CAL_SELECTED_PATHSPORT|test|NFL|85-89 | test | NFL | 85-89 | 1,892 | 0.8737 | +0.96 | 0.89 | 1.08 | game | +0.27 | 0.31 | +0.87 | 0.85 | -0.58 | -0.58 |
| CAL_SELECTED_PATHSPORT|holdout|NFL|85-89 | holdout | NFL | 85-89 | 204 | 0.8627 | -0.27 | 2.98 | -0.09 | game | -0.80 | -0.27 | -0.55 | -0.16 | -1.80 | -0.53 |

### L2. T-60 path fill variants (103)

| Variant | Sport | Band | n | fills | fill % | SE pp | t | cl | hit fill % | hit unfill % | adverse pp | SE pp | t | cl | ROI fill maker % | t | ROI fill fee0 % |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| T60_MID|t60_band|ALL|ALL | ALL | ALL | 14,295 | 1,494 | 10.45 | 0.45 | 23.15 | date | 88.76 | 89.41 | -0.66 | 0.99 | -0.66 | game | -0.67 | -0.62 | -0.48 |
| T60_MID|t60_band|ALL|85-89 | ALL | 85-89 | 5,928 | 594 | 10.02 | 0.46 | 21.65 | date | 85.35 | 86.82 | -1.47 | 1.75 | -0.84 | date | -1.52 | -0.84 | -1.29 |
| T60_MID|t60_band|ALL|90-95 | ALL | 90-95 | 8,367 | 900 | 10.76 | 0.57 | 19.00 | date | 91.00 | 91.27 | -0.27 | 1.17 | -0.23 | game | -0.13 | -0.11 | +0.02 |
| T60_MID|t60_band|NBA|ALL | NBA | ALL | 7,685 | 795 | 10.34 | 0.66 | 15.74 | date | 89.18 | 89.51 | -0.32 | 1.32 | -0.25 | game | -0.15 | -0.11 | +0.03 |
| T60_MID|t60_band|NBA|85-89 | NBA | 85-89 | 3,421 | 328 | 9.59 | 0.64 | 14.93 | game | 86.28 | 87.07 | -0.79 | 2.10 | -0.37 | game | -0.54 | -0.24 | -0.30 |
| T60_MID|t60_band|NBA|90-95 | NBA | 90-95 | 4,264 | 467 | 10.95 | 0.90 | 12.18 | date | 91.22 | 91.49 | -0.27 | 1.66 | -0.16 | game | +0.10 | 0.05 | +0.26 |
| T60_MID|t60_band|NCAAB|ALL | NCAAB | ALL | 4,826 | 567 | 11.75 | 0.51 | 22.97 | game | 87.83 | 89.46 | -1.63 | 1.75 | -0.93 | game | -1.77 | -0.93 | -1.59 |
| T60_MID|t60_band|NCAAB|85-89 | NCAAB | 85-89 | 1,689 | 208 | 12.31 | 0.80 | 15.32 | game | 82.69 | 86.63 | -3.94 | 3.20 | -1.23 | date | -4.50 | -1.37 | -4.27 |
| T60_MID|t60_band|NCAAB|90-95 | NCAAB | 90-95 | 3,137 | 359 | 11.44 | 0.66 | 17.25 | date | 90.81 | 90.96 | -0.16 | 1.82 | -0.09 | game | -0.27 | -0.14 | -0.11 |
| T60_MID|t60_band|NHL|ALL | NHL | ALL | 1,354 | 78 | 5.76 | 0.74 | 7.80 | game | 87.18 | 88.79 | -1.61 | 4.34 | -0.37 | date | -2.08 | -0.41 | -1.89 |
| T60_MID|t60_band|NHL|85-89 | NHL | 85-89 | 647 | 36 | 5.56 | 1.08 | 5.17 | date | 86.11 | 86.58 | -0.47 | 5.85 | -0.08 | date | -0.46 | -0.07 | -0.23 |
| T60_MID|t60_band|NHL|90-95 | NHL | 90-95 | 707 | 42 | 5.94 | 0.98 | 6.06 | date | 88.10 | 90.83 | -2.73 | 5.95 | -0.46 | date | -3.39 | -0.51 | -3.24 |
| T60_MID|t60_band|NFL|ALL | NFL | ALL | 430 | 54 | 12.56 | 1.84 | 6.83 | game | 94.44 | 89.36 | +5.08 | 4.24 | 1.20 | date | +5.40 | 1.01 | +5.59 |
| T60_MID|t60_band|NFL|85-89 | NFL | 85-89 | 171 | 22 | 12.87 | 2.57 | 5.01 | game | 95.45 | 84.56 | +10.89 | 5.98 | 1.82 | game | +10.26 | 1.91 | +10.53 |
| T60_MID|t60_band|NFL|90-95 | NFL | 90-95 | 259 | 32 | 12.36 | 2.43 | 5.08 | date | 93.75 | 92.51 | +1.24 | 6.69 | 0.19 | game | +2.24 | 0.33 | +2.39 |
| T60_BID|t60_band|ALL|ALL | ALL | ALL | 14,295 | 545 | 3.81 | 0.31 | 12.30 | date | 90.28 | 89.31 | +0.97 | 1.48 | 0.65 | date | +1.46 | 0.93 | +1.65 |
| T60_BID|t60_band|ALL|85-89 | ALL | 85-89 | 5,928 | 246 | 4.15 | 0.30 | 13.98 | game | 88.21 | 86.61 | +1.60 | 2.69 | 0.60 | date | +1.82 | 0.65 | +2.06 |
| T60_BID|t60_band|ALL|90-95 | ALL | 90-95 | 8,367 | 299 | 3.57 | 0.40 | 8.84 | date | 91.97 | 91.21 | +0.76 | 1.77 | 0.43 | game | +1.17 | 0.60 | +1.33 |
| T60_BID|t60_band|NBA|ALL | NBA | ALL | 7,685 | 305 | 3.97 | 0.33 | 12.15 | game | 90.49 | 89.43 | +1.06 | 1.83 | 0.58 | game | +1.79 | 0.89 | +1.99 |
| T60_BID|t60_band|NBA|85-89 | NBA | 85-89 | 3,421 | 147 | 4.30 | 0.42 | 10.29 | game | 87.07 | 86.99 | +0.09 | 3.48 | 0.02 | date | +0.42 | 0.11 | +0.65 |
| T60_BID|t60_band|NBA|90-95 | NBA | 90-95 | 4,264 | 158 | 3.71 | 0.42 | 8.91 | date | 93.67 | 91.38 | +2.29 | 2.28 | 1.00 | game | +3.01 | 1.20 | +3.17 |
| T60_BID|t60_band|NCAAB|ALL | NCAAB | ALL | 4,826 | 162 | 3.36 | 0.48 | 6.93 | date | 90.12 | 89.24 | +0.89 | 3.05 | 0.29 | date | +1.29 | 0.41 | +1.49 |
| T60_BID|t60_band|NCAAB|85-89 | NCAAB | 85-89 | 1,689 | 66 | 3.91 | 0.52 | 7.47 | date | 87.88 | 86.08 | +1.80 | 5.09 | 0.35 | date | +1.57 | 0.30 | +1.81 |
| T60_BID|t60_band|NCAAB|90-95 | NCAAB | 90-95 | 3,137 | 96 | 3.06 | 0.54 | 5.69 | date | 91.67 | 90.92 | +0.74 | 2.91 | 0.26 | game | +1.11 | 0.35 | +1.28 |
| T60_BID|t60_band|NHL|ALL | NHL | ALL | 1,354 | 39 | 2.88 | 0.55 | 5.27 | game | 87.18 | 88.75 | -1.57 | 6.20 | -0.25 | date | -1.70 | -0.24 | -1.51 |
| T60_BID|t60_band|NHL|85-89 | NHL | 85-89 | 647 | 19 | 2.94 | 1.00 | 2.92 | date | 94.74 | 86.31 | +8.43 | 5.97 | 1.41 | date | +9.63 | 1.51 | +9.89 |
| T60_BID|t60_band|NHL|90-95 | NHL | 90-95 | 707 | 20 | 2.83 | 0.63 | 4.48 | game | 80.00 | 90.98 | -10.98 | 9.46 | -1.16 | date | -11.94 | -1.13 | -11.80 |
| T60_BID|t60_band|NFL|ALL | NFL | ALL | 430 | 39 | 9.07 | 1.61 | 5.65 | game | 92.31 | 89.77 | +2.54 | 5.58 | 0.45 | date | +2.67 | 0.39 | +2.86 |
| T60_BID|t60_band|NFL|85-89 | NFL | 85-89 | 171 | 14 | 8.19 | 2.15 | 3.80 | game | 92.86 | 85.35 | +7.51 | 8.21 | 0.91 | game | +7.27 | 0.86 | +7.53 |
| T60_BID|t60_band|NFL|90-95 | NFL | 90-95 | 259 | 25 | 9.65 | 1.70 | 5.69 | game | 92.00 | 92.74 | -0.74 | 8.10 | -0.09 | game | +0.25 | 0.03 | +0.39 |
| T60_BID1C|t60_band|ALL|ALL | ALL | ALL | 14,295 | 1,399 | 9.79 | 0.45 | 21.60 | date | 88.78 | 89.41 | -0.63 | 1.03 | -0.61 | game | -0.61 | -0.55 | -0.42 |
| T60_BID1C|t60_band|ALL|85-89 | ALL | 85-89 | 5,928 | 572 | 9.65 | 0.45 | 21.32 | game | 85.84 | 86.76 | -0.92 | 1.75 | -0.53 | date | -0.97 | -0.54 | -0.73 |
| T60_BID1C|t60_band|ALL|90-95 | ALL | 90-95 | 8,367 | 827 | 9.88 | 0.60 | 16.56 | date | 90.81 | 91.29 | -0.48 | 1.22 | -0.39 | game | -0.37 | -0.28 | -0.22 |
| T60_BID1C|t60_band|NBA|ALL | NBA | ALL | 7,685 | 758 | 9.86 | 0.61 | 16.20 | date | 89.18 | 89.50 | -0.32 | 1.38 | -0.23 | game | -0.14 | -0.09 | +0.05 |
| T60_BID1C|t60_band|NBA|85-89 | NBA | 85-89 | 3,421 | 317 | 9.27 | 0.63 | 14.65 | game | 86.44 | 87.05 | -0.61 | 2.16 | -0.28 | game | -0.38 | -0.16 | -0.14 |
| T60_BID1C|t60_band|NBA|90-95 | NBA | 90-95 | 4,264 | 441 | 10.34 | 0.83 | 12.45 | date | 91.16 | 91.50 | -0.34 | 1.73 | -0.20 | date | +0.02 | 0.01 | +0.18 |
| T60_BID1C|t60_band|NCAAB|ALL | NCAAB | ALL | 4,826 | 509 | 10.55 | 0.55 | 19.29 | date | 87.82 | 89.44 | -1.62 | 1.83 | -0.88 | game | -1.72 | -0.87 | -1.54 |
| T60_BID1C|t60_band|NCAAB|85-89 | NCAAB | 85-89 | 1,689 | 197 | 11.66 | 0.80 | 14.67 | game | 83.76 | 86.46 | -2.70 | 3.01 | -0.90 | game | -3.26 | -0.99 | -3.03 |
| T60_BID1C|t60_band|NCAAB|90-95 | NCAAB | 90-95 | 3,137 | 312 | 9.95 | 0.73 | 13.69 | date | 90.38 | 91.01 | -0.62 | 1.93 | -0.32 | game | -0.79 | -0.39 | -0.64 |
| T60_BID1C|t60_band|NHL|ALL | NHL | ALL | 1,354 | 78 | 5.76 | 0.74 | 7.80 | game | 87.18 | 88.79 | -1.61 | 4.34 | -0.37 | date | -2.08 | -0.41 | -1.89 |
| T60_BID1C|t60_band|NHL|85-89 | NHL | 85-89 | 647 | 36 | 5.56 | 1.08 | 5.17 | date | 86.11 | 86.58 | -0.47 | 5.85 | -0.08 | date | -0.46 | -0.07 | -0.23 |
| T60_BID1C|t60_band|NHL|90-95 | NHL | 90-95 | 707 | 42 | 5.94 | 0.98 | 6.06 | date | 88.10 | 90.83 | -2.73 | 5.95 | -0.46 | date | -3.39 | -0.51 | -3.24 |
| T60_BID1C|t60_band|NFL|ALL | NFL | ALL | 430 | 54 | 12.56 | 1.84 | 6.83 | game | 94.44 | 89.36 | +5.08 | 4.24 | 1.20 | date | +5.40 | 1.01 | +5.59 |
| T60_BID1C|t60_band|NFL|85-89 | NFL | 85-89 | 171 | 22 | 12.87 | 2.57 | 5.01 | game | 95.45 | 84.56 | +10.89 | 5.98 | 1.82 | game | +10.26 | 1.91 | +10.53 |
| T60_BID1C|t60_band|NFL|90-95 | NFL | 90-95 | 259 | 32 | 12.36 | 2.43 | 5.08 | date | 93.75 | 92.51 | +1.24 | 6.69 | 0.19 | game | +2.24 | 0.33 | +2.39 |
| T60_MID|jsonl_band|ALL|ALL | ALL | ALL | 15,226 | 1,641 | 10.78 | 0.49 | 22.00 | date | 88.97 | 89.39 | -0.42 | 0.95 | -0.45 | game | -0.96 | -0.93 | -0.78 |
| T60_MID|jsonl_band|ALL|85-89 | ALL | 85-89 | 6,272 | 862 | 13.74 | 0.56 | 24.35 | date | 87.35 | 86.64 | +0.72 | 1.55 | 0.46 | date | -0.12 | -0.08 | +0.11 |
| T60_MID|jsonl_band|ALL|90-95 | ALL | 90-95 | 8,954 | 779 | 8.70 | 0.53 | 16.55 | date | 90.76 | 91.22 | -0.46 | 1.25 | -0.37 | game | -1.84 | -1.37 | -1.71 |
| T60_MID|jsonl_band|NBA|ALL | NBA | ALL | 8,264 | 864 | 10.45 | 0.70 | 15.02 | date | 89.00 | 89.50 | -0.50 | 1.29 | -0.38 | game | -0.83 | -0.60 | -0.65 |
| T60_MID|jsonl_band|NBA|85-89 | NBA | 85-89 | 3,549 | 476 | 13.41 | 0.78 | 17.13 | date | 88.03 | 86.79 | +1.24 | 1.65 | 0.75 | game | +0.58 | 0.34 | +0.81 |
| T60_MID|jsonl_band|NBA|90-95 | NBA | 90-95 | 4,715 | 388 | 8.23 | 0.67 | 12.21 | date | 90.21 | 91.43 | -1.22 | 1.83 | -0.67 | game | -2.47 | -1.15 | -2.34 |
| T60_MID|jsonl_band|NCAAB|ALL | NCAAB | ALL | 5,116 | 638 | 12.47 | 0.52 | 24.16 | game | 88.56 | 89.37 | -0.81 | 1.63 | -0.50 | game | -1.61 | -0.92 | -1.43 |
| T60_MID|jsonl_band|NCAAB|85-89 | NCAAB | 85-89 | 1,892 | 313 | 16.54 | 0.87 | 19.05 | game | 86.58 | 86.51 | +0.07 | 2.73 | 0.03 | date | -0.99 | -0.39 | -0.77 |
| T60_MID|jsonl_band|NCAAB|90-95 | NCAAB | 90-95 | 3,224 | 325 | 10.08 | 0.65 | 15.41 | date | 90.46 | 90.93 | -0.47 | 1.92 | -0.24 | game | -2.16 | -1.04 | -2.03 |
| T60_MID|jsonl_band|NHL|ALL | NHL | ALL | 1,407 | 80 | 5.69 | 0.72 | 7.94 | game | 87.50 | 88.85 | -1.35 | 4.29 | -0.31 | date | -1.89 | -0.38 | -1.70 |
| T60_MID|jsonl_band|NHL|85-89 | NHL | 85-89 | 652 | 46 | 7.06 | 1.22 | 5.78 | game | 80.43 | 86.63 | -6.20 | 7.00 | -0.89 | date | -7.69 | -0.98 | -7.48 |
| T60_MID|jsonl_band|NHL|90-95 | NHL | 90-95 | 755 | 34 | 4.50 | 0.91 | 4.92 | date | 97.06 | 90.71 | +6.35 | 3.03 | 2.09 | game | +5.55 | 1.74 | +5.70 |
| T60_MID|jsonl_band|NFL|ALL | NFL | ALL | 439 | 59 | 13.44 | 1.99 | 6.75 | game | 94.92 | 89.47 | +5.44 | 3.95 | 1.38 | date | +5.38 | 1.11 | +5.56 |
| T60_MID|jsonl_band|NFL|85-89 | NFL | 85-89 | 179 | 27 | 15.08 | 3.04 | 4.96 | game | 96.30 | 84.87 | +11.43 | 5.18 | 2.21 | game | +10.62 | 2.46 | +10.87 |
| T60_MID|jsonl_band|NFL|90-95 | NFL | 90-95 | 260 | 32 | 12.31 | 2.20 | 5.59 | date | 93.75 | 92.54 | +1.21 | 6.64 | 0.18 | game | +1.22 | 0.19 | +1.35 |
| T60_BID|jsonl_band|ALL|ALL | ALL | ALL | 15,226 | 581 | 3.82 | 0.31 | 12.19 | date | 90.36 | 89.31 | +1.05 | 1.41 | 0.75 | date | +1.16 | 0.79 | +1.35 |
| T60_BID|jsonl_band|ALL|85-89 | ALL | 85-89 | 6,272 | 342 | 5.45 | 0.36 | 15.28 | game | 89.18 | 86.59 | +2.59 | 2.30 | 1.12 | date | +2.13 | 0.90 | +2.36 |
| T60_BID|jsonl_band|ALL|90-95 | ALL | 90-95 | 8,954 | 239 | 2.67 | 0.33 | 8.20 | date | 92.05 | 91.15 | +0.90 | 1.90 | 0.47 | game | -0.15 | -0.07 | -0.01 |
| T60_BID|jsonl_band|NBA|ALL | NBA | ALL | 8,264 | 323 | 3.91 | 0.33 | 11.76 | date | 90.09 | 89.42 | +0.67 | 1.75 | 0.38 | game | +0.99 | 0.52 | +1.18 |
| T60_BID|jsonl_band|NBA|85-89 | NBA | 85-89 | 3,549 | 201 | 5.66 | 0.52 | 10.93 | game | 89.55 | 86.80 | +2.75 | 2.81 | 0.98 | date | +2.53 | 0.84 | +2.76 |
| T60_BID|jsonl_band|NBA|90-95 | NBA | 90-95 | 4,715 | 122 | 2.59 | 0.33 | 7.81 | date | 90.98 | 91.33 | -0.35 | 2.91 | -0.12 | date | -1.42 | -0.41 | -1.28 |
| T60_BID|jsonl_band|NCAAB|ALL | NCAAB | ALL | 5,116 | 176 | 3.44 | 0.45 | 7.60 | date | 90.91 | 89.21 | +1.70 | 2.93 | 0.58 | date | +1.66 | 0.56 | +1.85 |
| T60_BID|jsonl_band|NCAAB|85-89 | NCAAB | 85-89 | 1,892 | 100 | 5.29 | 0.66 | 7.97 | date | 89.00 | 86.38 | +2.62 | 4.14 | 0.63 | date | +1.81 | 0.43 | +2.04 |
| T60_BID|jsonl_band|NCAAB|90-95 | NCAAB | 90-95 | 3,224 | 76 | 2.36 | 0.43 | 5.54 | date | 93.42 | 90.82 | +2.60 | 2.88 | 0.90 | game | +1.47 | 0.48 | +1.62 |
| T60_BID|jsonl_band|NHL|ALL | NHL | ALL | 1,407 | 40 | 2.84 | 0.54 | 5.28 | date | 87.50 | 88.81 | -1.31 | 6.14 | -0.21 | date | -1.49 | -0.21 | -1.30 |
| T60_BID|jsonl_band|NHL|85-89 | NHL | 85-89 | 652 | 24 | 3.68 | 0.99 | 3.71 | date | 83.33 | 86.31 | -2.97 | 9.79 | -0.30 | date | -4.21 | -0.39 | -3.98 |
| T60_BID|jsonl_band|NHL|90-95 | NHL | 90-95 | 755 | 16 | 2.12 | 0.56 | 3.77 | date | 93.75 | 90.93 | +2.82 | 6.05 | 0.47 | date | +2.38 | 0.35 | +2.53 |
| T60_BID|jsonl_band|NFL|ALL | NFL | ALL | 439 | 42 | 9.57 | 1.81 | 5.28 | game | 92.86 | 89.92 | +2.93 | 5.38 | 0.55 | date | +2.86 | 0.44 | +3.04 |
| T60_BID|jsonl_band|NFL|85-89 | NFL | 85-89 | 179 | 17 | 9.50 | 2.43 | 3.91 | game | 94.12 | 85.80 | +8.32 | 6.74 | 1.23 | game | +8.15 | 1.22 | +8.40 |
| T60_BID|jsonl_band|NFL|90-95 | NFL | 90-95 | 260 | 25 | 9.62 | 1.77 | 5.44 | game | 92.00 | 92.77 | -0.77 | 8.12 | -0.09 | game | -0.52 | -0.06 | -0.39 |
| T60_BID1C|jsonl_band|ALL|ALL | ALL | ALL | 15,226 | 1,511 | 9.92 | 0.47 | 20.96 | date | 88.82 | 89.41 | -0.59 | 1.00 | -0.59 | game | -1.02 | -0.95 | -0.85 |
| T60_BID1C|jsonl_band|ALL|85-89 | ALL | 85-89 | 6,272 | 811 | 12.93 | 0.52 | 24.89 | date | 87.42 | 86.63 | +0.79 | 1.59 | 0.50 | date | +0.01 | 0.01 | +0.23 |
| T60_BID1C|jsonl_band|ALL|90-95 | ALL | 90-95 | 8,954 | 700 | 7.82 | 0.52 | 14.98 | date | 90.43 | 91.24 | -0.81 | 1.34 | -0.61 | game | -2.16 | -1.41 | -2.03 |
| T60_BID1C|jsonl_band|NBA|ALL | NBA | ALL | 8,264 | 816 | 9.87 | 0.62 | 15.89 | date | 88.85 | 89.51 | -0.67 | 1.37 | -0.49 | game | -0.95 | -0.64 | -0.77 |
| T60_BID1C|jsonl_band|NBA|85-89 | NBA | 85-89 | 3,549 | 455 | 12.82 | 0.73 | 17.55 | game | 88.13 | 86.78 | +1.35 | 1.70 | 0.79 | game | +0.73 | 0.41 | +0.96 |
| T60_BID1C|jsonl_band|NBA|90-95 | NBA | 90-95 | 4,715 | 361 | 7.66 | 0.61 | 12.55 | date | 89.75 | 91.46 | -1.71 | 1.99 | -0.86 | game | -2.95 | -1.26 | -2.82 |
| T60_BID1C|jsonl_band|NCAAB|ALL | NCAAB | ALL | 5,116 | 557 | 10.89 | 0.58 | 18.67 | date | 88.33 | 89.38 | -1.05 | 1.74 | -0.61 | game | -1.68 | -0.90 | -1.51 |
| T60_BID1C|jsonl_band|NCAAB|85-89 | NCAAB | 85-89 | 1,892 | 283 | 14.96 | 0.84 | 17.76 | game | 86.57 | 86.51 | +0.06 | 2.56 | 0.02 | date | -0.91 | -0.34 | -0.69 |
| T60_BID1C|jsonl_band|NCAAB|90-95 | NCAAB | 90-95 | 3,224 | 274 | 8.50 | 0.69 | 12.32 | date | 90.15 | 90.95 | -0.80 | 2.26 | -0.36 | date | -2.44 | -1.00 | -2.31 |
| T60_BID1C|jsonl_band|NHL|ALL | NHL | ALL | 1,407 | 79 | 5.61 | 0.72 | 7.82 | game | 87.34 | 88.86 | -1.51 | 4.38 | -0.35 | date | -1.98 | -0.39 | -1.79 |
| T60_BID1C|jsonl_band|NHL|85-89 | NHL | 85-89 | 652 | 46 | 7.06 | 1.22 | 5.78 | game | 80.43 | 86.63 | -6.20 | 7.00 | -0.89 | date | -7.69 | -0.98 | -7.48 |
| T60_BID1C|jsonl_band|NHL|90-95 | NHL | 90-95 | 755 | 33 | 4.37 | 0.93 | 4.71 | date | 96.97 | 90.72 | +6.25 | 3.12 | 2.01 | game | +5.56 | 1.69 | +5.72 |
| T60_BID1C|jsonl_band|NFL|ALL | NFL | ALL | 439 | 59 | 13.44 | 1.99 | 6.75 | game | 94.92 | 89.47 | +5.44 | 3.95 | 1.38 | date | +5.38 | 1.11 | +5.56 |
| T60_BID1C|jsonl_band|NFL|85-89 | NFL | 85-89 | 179 | 27 | 15.08 | 3.04 | 4.96 | game | 96.30 | 84.87 | +11.43 | 5.18 | 2.21 | game | +10.62 | 2.46 | +10.87 |
| T60_BID1C|jsonl_band|NFL|90-95 | NFL | 90-95 | 260 | 32 | 12.31 | 2.20 | 5.59 | date | 93.75 | 92.54 | +1.21 | 6.64 | 0.18 | game | +1.22 | 0.19 | +1.35 |
| T60_MID|t60_band|spread_1c|ALL | ALL | ALL | 6,758 | 428 | 6.33 | 0.45 | 14.14 | date | 91.36 | 88.89 | +2.46 | 1.66 | 1.48 | date | +2.56 | 1.42 | +2.76 |
| T60_MID|t60_band|spread_1c|85-89 | ALL | 85-89 | 3,151 | 208 | 6.60 | 0.49 | 13.53 | game | 88.46 | 86.20 | +2.26 | 2.95 | 0.77 | date | +1.99 | 0.63 | +2.23 |
| T60_MID|t60_band|spread_1c|90-95 | ALL | 90-95 | 3,607 | 220 | 6.10 | 0.68 | 8.95 | date | 94.09 | 91.23 | +2.86 | 1.77 | 1.62 | game | +3.07 | 1.64 | +3.23 |
| T60_MID|t60_band|spread_2c|ALL | ALL | ALL | 4,334 | 796 | 18.37 | 0.89 | 20.58 | date | 87.31 | 90.25 | -2.94 | 1.50 | -1.96 | game | -2.50 | -1.58 | -2.32 |
| T60_MID|t60_band|spread_2c|85-89 | ALL | 85-89 | 1,759 | 315 | 17.91 | 1.01 | 17.65 | date | 84.44 | 88.50 | -4.06 | 2.39 | -1.70 | game | -2.61 | -1.03 | -2.38 |
| T60_MID|t60_band|spread_2c|90-95 | ALL | 90-95 | 2,575 | 481 | 18.68 | 0.94 | 19.95 | date | 89.19 | 91.45 | -2.26 | 1.72 | -1.31 | date | -2.43 | -1.27 | -2.28 |
| T60_MID|t60_band|spread_3-5c|ALL | ALL | ALL | 3,037 | 257 | 8.46 | 0.65 | 13.05 | game | 88.72 | 89.35 | -0.64 | 2.22 | -0.29 | game | -0.55 | -0.22 | -0.36 |
| T60_MID|t60_band|spread_3-5c|85-89 | ALL | 85-89 | 963 | 69 | 7.17 | 0.84 | 8.55 | game | 79.71 | 86.13 | -6.42 | 4.99 | -1.29 | game | -7.68 | -1.33 | -7.45 |
| T60_MID|t60_band|spread_3-5c|90-95 | ALL | 90-95 | 2,074 | 188 | 9.06 | 0.78 | 11.56 | game | 92.02 | 90.88 | +1.14 | 2.17 | 0.53 | game | +1.96 | 0.84 | +2.13 |
| T60_MID|t60_band|spread_gt5c|ALL | ALL | ALL | 166 | 13 | 7.83 | 2.36 | 3.31 | date | 92.31 | 92.81 | -0.50 | 7.65 | -0.07 | date | +3.61 | 0.43 | +3.81 |
| T60_MID|t60_band|spread_gt5c|85-89 | ALL | 85-89 | 55 | 2 | 3.64 | 2.55 | 1.43 | game | 100.00 | 86.79 | +13.21 | 4.55 | 2.90 | game | +16.66 | 24.79 | +16.96 |
| T60_MID|t60_band|spread_gt5c|90-95 | ALL | 90-95 | 111 | 11 | 9.91 | 3.39 | 2.92 | date | 90.91 | 96.00 | -5.09 | 8.42 | -0.60 | date | +1.34 | 0.14 | +1.52 |
| SELECTED_PATHSPORT_T60_MID|holdout|NFL|85-89 | ALL | ALL | 171 | 22 | 12.87 | 2.57 | 5.01 | game | 95.45 | 84.56 | +10.89 | 5.98 | 1.82 | game | +10.26 | 1.91 | +10.53 |

### L3. Shadow-sim variants (36)

| Variant | Sport | Band | n | fills | fill % | SE pp | t | cl | hit fill % | hit unfill % | adverse pp | SE pp | t | cl | ROI fill maker % | t | ROI fill fee0 % |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| SHADOW_BID|ALL|ALL | ALL | ALL | 1,917 | 182 | 9.49 | 1.08 | 8.81 | date | 89.01 | 89.51 | -0.50 | 2.63 | -0.19 | game | +1.12 | 0.41 | +1.33 |
| SHADOW_BID|ALL|85-89 | ALL | 85-89 | 876 | 102 | 11.64 | 1.72 | 6.77 | date | 85.29 | 87.34 | -2.04 | 3.93 | -0.52 | game | -0.91 | -0.20 | -0.66 |
| SHADOW_BID|ALL|90-95 | ALL | 90-95 | 1,041 | 80 | 7.68 | 0.87 | 8.85 | game | 93.75 | 91.26 | +2.49 | 2.76 | 0.90 | game | +3.57 | 1.26 | +3.75 |
| SHADOW_BID|NBA|ALL | NBA | ALL | 1,294 | 135 | 10.43 | 1.66 | 6.29 | date | 87.41 | 89.73 | -2.33 | 3.30 | -0.70 | game | -0.66 | -0.19 | -0.45 |
| SHADOW_BID|NBA|85-89 | NBA | 85-89 | 601 | 74 | 12.31 | 2.52 | 4.88 | date | 83.78 | 87.48 | -3.69 | 4.87 | -0.76 | game | -2.62 | -0.46 | -2.38 |
| SHADOW_BID|NBA|90-95 | NBA | 90-95 | 693 | 61 | 8.80 | 1.15 | 7.68 | game | 91.80 | 91.61 | +0.19 | 3.60 | 0.05 | game | +1.61 | 0.43 | +1.78 |
| SHADOW_BID|NCAAB|ALL | NCAAB | ALL | 500 | 40 | 8.00 | 1.19 | 6.71 | game | 92.50 | 89.35 | +3.15 | 6.63 | 0.48 | date | +5.16 | 0.88 | +5.38 |
| SHADOW_BID|NCAAB|85-89 | NCAAB | 85-89 | 212 | 25 | 11.79 | 2.11 | 5.58 | game | 88.00 | 88.77 | -0.77 | 10.17 | -0.08 | date | +2.40 | 0.26 | +2.66 |
| SHADOW_BID|NCAAB|90-95 | NCAAB | 90-95 | 288 | 15 | 5.21 | 1.35 | 3.87 | game | 100.00 | 89.74 | +10.26 | 1.98 | 5.19 | game | +9.48 | 13.10 | +9.65 |
| SHADOW_BID|NHL|ALL | NHL | ALL | 123 | 7 | 5.69 | 1.80 | 3.16 | game | 100.00 | 87.93 | +12.07 | 3.67 | 3.29 | date | +12.14 | 24.23 | +12.36 |
| SHADOW_BID|NHL|85-89 | NHL | 85-89 | 63 | 3 | 4.76 | 2.31 | 2.07 | game | 100.00 | 81.67 | +18.33 | 4.95 | 3.70 | game | +13.40 | — | +13.64 |
| SHADOW_BID|NHL|90-95 | NHL | 90-95 | 60 | 4 | 6.67 | 4.39 | 1.52 | date | 100.00 | 94.64 | +5.36 | 3.43 | 1.56 | game | +11.22 | 36.79 | +11.42 |
| SHADOW_BID1C|ALL|ALL | ALL | ALL | 1,917 | 468 | 24.41 | 2.00 | 12.22 | date | 88.89 | 89.65 | -0.76 | 1.64 | -0.46 | game | +0.39 | 0.25 | +0.60 |
| SHADOW_BID1C|ALL|85-89 | ALL | 85-89 | 876 | 238 | 27.17 | 2.39 | 11.37 | date | 87.82 | 86.83 | +0.98 | 2.30 | 0.43 | game | +1.86 | 0.76 | +2.11 |
| SHADOW_BID1C|ALL|90-95 | ALL | 90-95 | 1,041 | 230 | 22.09 | 1.97 | 11.23 | date | 90.00 | 91.86 | -1.86 | 2.31 | -0.81 | game | -1.04 | -0.45 | -0.88 |
| SHADOW_BID1C|NBA|ALL | NBA | ALL | 1,294 | 342 | 26.43 | 2.83 | 9.33 | date | 88.30 | 89.92 | -1.61 | 1.90 | -0.85 | game | -0.31 | -0.17 | -0.11 |
| SHADOW_BID1C|NBA|85-89 | NBA | 85-89 | 601 | 169 | 28.12 | 3.18 | 8.84 | date | 86.98 | 87.04 | -0.05 | 2.69 | -0.02 | game | +0.88 | 0.29 | +1.13 |
| SHADOW_BID1C|NBA|90-95 | NBA | 90-95 | 693 | 173 | 24.96 | 2.98 | 8.37 | date | 89.60 | 92.31 | -2.71 | 2.96 | -0.92 | date | -1.42 | -0.50 | -1.26 |
| SHADOW_BID1C|NCAAB|ALL | NCAAB | ALL | 500 | 101 | 20.20 | 2.58 | 7.82 | date | 89.11 | 89.72 | -0.62 | 4.11 | -0.15 | date | +0.89 | 0.24 | +1.10 |
| SHADOW_BID1C|NCAAB|85-89 | NCAAB | 85-89 | 212 | 58 | 27.36 | 4.19 | 6.52 | date | 87.93 | 88.96 | -1.03 | 6.96 | -0.15 | date | +2.14 | 0.42 | +2.39 |
| SHADOW_BID1C|NCAAB|90-95 | NCAAB | 90-95 | 288 | 43 | 14.93 | 2.26 | 6.60 | date | 90.70 | 90.20 | +0.49 | 4.70 | 0.10 | game | -0.69 | -0.14 | -0.54 |
| SHADOW_BID1C|NHL|ALL | NHL | ALL | 123 | 25 | 20.33 | 5.52 | 3.68 | date | 96.00 | 86.73 | +9.27 | 9.31 | 1.00 | date | +8.04 | 1.51 | +8.25 |
| SHADOW_BID1C|NHL|85-89 | NHL | 85-89 | 63 | 11 | 17.46 | 6.13 | 2.85 | game | 100.00 | 78.85 | +21.15 | 5.62 | 3.76 | game | +15.28 | 15.05 | +15.55 |
| SHADOW_BID1C|NHL|90-95 | NHL | 90-95 | 60 | 14 | 23.33 | 11.64 | 2.00 | date | 92.86 | 95.65 | -2.80 | 11.12 | -0.25 | date | +2.59 | 0.28 | +2.77 |
| SHADOW_MID|ALL|ALL | ALL | ALL | 1,917 | 497 | 25.93 | 1.90 | 13.63 | date | 88.73 | 89.72 | -0.99 | 1.58 | -0.62 | game | +0.25 | 0.16 | +0.45 |
| SHADOW_MID|ALL|85-89 | ALL | 85-89 | 876 | 255 | 29.11 | 2.66 | 10.96 | date | 87.84 | 86.80 | +1.05 | 2.32 | 0.45 | game | +1.88 | 0.75 | +2.12 |
| SHADOW_MID|ALL|90-95 | ALL | 90-95 | 1,041 | 242 | 23.25 | 1.67 | 13.92 | date | 89.67 | 91.99 | -2.32 | 2.33 | -0.99 | game | -1.37 | -0.61 | -1.22 |
| SHADOW_MID|NBA|ALL | NBA | ALL | 1,294 | 363 | 28.05 | 2.51 | 11.17 | date | 87.88 | 90.12 | -2.24 | 1.81 | -1.24 | game | -0.78 | -0.42 | -0.58 |
| SHADOW_MID|NBA|85-89 | NBA | 85-89 | 601 | 180 | 29.95 | 3.28 | 9.14 | date | 86.67 | 87.17 | -0.51 | 2.83 | -0.18 | date | +0.48 | 0.14 | +0.72 |
| SHADOW_MID|NBA|90-95 | NBA | 90-95 | 693 | 183 | 26.41 | 2.41 | 10.98 | date | 89.07 | 92.55 | -3.48 | 3.10 | -1.12 | date | -1.95 | -0.67 | -1.80 |
| SHADOW_MID|NCAAB|ALL | NCAAB | ALL | 500 | 107 | 21.40 | 2.82 | 7.59 | date | 89.72 | 89.57 | +0.15 | 4.15 | 0.04 | date | +1.58 | 0.45 | +1.79 |
| SHADOW_MID|NCAAB|85-89 | NCAAB | 85-89 | 212 | 62 | 29.25 | 4.62 | 6.33 | date | 88.71 | 88.67 | +0.04 | 7.00 | 0.01 | date | +2.99 | 0.60 | +3.25 |
| SHADOW_MID|NCAAB|90-95 | NCAAB | 90-95 | 288 | 45 | 15.62 | 2.46 | 6.36 | date | 91.11 | 90.12 | +0.99 | 4.58 | 0.22 | game | -0.25 | -0.05 | -0.10 |
| SHADOW_MID|NHL|ALL | NHL | ALL | 123 | 27 | 21.95 | 6.86 | 3.20 | date | 96.30 | 86.46 | +9.84 | 9.15 | 1.07 | date | +8.84 | 1.70 | +9.06 |
| SHADOW_MID|NHL|85-89 | NHL | 85-89 | 63 | 13 | 20.63 | 8.03 | 2.57 | date | 100.00 | 78.00 | +22.00 | 5.90 | 3.73 | game | +15.89 | 14.82 | +16.18 |
| SHADOW_MID|NHL|90-95 | NHL | 90-95 | 60 | 14 | 23.33 | 11.64 | 2.00 | date | 92.86 | 95.65 | -2.80 | 11.12 | -0.25 | date | +2.59 | 0.28 | +2.77 |


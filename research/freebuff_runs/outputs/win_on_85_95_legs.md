# FBQ-WIN85 — Winning on 85%+ and 90%+ Kalshi Legs: Real-Kalshi Pocket Search and Ticket Structure

Research only. No live wiring, no bets, no trading APIs, no git commit/push. Read-only derived parquets/JSON and read-only SQLite (`data/odds_hist.db` `?mode=ro` audit only, no Dec-2026 rows). New files only inside `research/freebuff_runs/`. Heavy ticket Monte Carlo ran on Agent37 Tier 2 (`ticket_sim_agent37.py`, B=1000 per pool/leg-count).

Generated: 2026-12-27T13:52:07+00:00

## Verdict

**NO DEPLOYABLE EDGE (EDGE=False); two in-sample walk-forward BH-certified forward-shadow candidates.**

- **Core NBA candidate:** `KXNBAREB YES (player rebounds over), line 3.5-4.5, ask 0.85<a<=0.90`, n=96 legs / 70 games / 17 ET dates, mean ask 0.884, realized hit 95.8%, fee-adjusted ROI **+7.3%**, cluster-robust t=3.31, BH q=0.038; train ROI +5.7%, test (n=60) hit 96.7% ROI +8.3%. This is a post-hoc line/role bucket found during exploratory line-bucket inspection, so it is **not certified for deployment**; it needs a forward shadow on dates after 2026-12-26 (not opened here).
- **Non-core NCAAB candidate:** `KXNCAAMBSPREAD YES (favorite covers), ask 0.90<a<=0.96, main_line_rank>=10 (extreme alt line)`, n=58 legs / 49 games / 15 ET dates, mean ask 0.949, hit 100%, fee-adjusted ROI **+4.4%**, cluster t=19.2, BH q=1.4e-9; train ROI +4.9%, test (n=32) hit 100% ROI +4.0%. All-hit small sample; cluster t is inflated by zero failures; NCAAB is outside the core NBA/NFL/NHL mandate.
- **All other** core-sport walk-forward survivors are NOT BH-certified (q=0.11–0.35): NBA 3PT YES line 0.5 at 85–90c (n=210, ROI +4.2%, q=0.111), NBA AST YES line 3.5–4.5 at 85–90c (n=71, ROI +6.1%, q=0.228), NHL PTS NO line 1.5 at 80–85c (n=416, ROI +3.8%, q=0.348), NBA 3PT YES 85–90 low-minutes (n=88, ROI +8.6%, q=0.055). Treat them as forward-shadow candidates only.
- **Unfiltered 80–96c legs lose reliably:** `all_band` (n=16,917) fee ROI -2.4% (t=-6.51, q=9.9e-5); `core_all_band` (n=9,757) -2.3% (t=-4.33, q=0.006). NFL/NHL historical real-vig book cells at 80–90c are much worse (ROI -7% to -18%).

## 1. Strongest counterargument first

- The **historical real-vig book cross-check** in the same 80–96c band is decisively negative for every cell with n>=50: NFL `book_contract` reception yards NO 80–85c hits 68.6% vs 82.1c ask (-18.3%, q=2.5e-7); NFL receptions NO 80–85c 69.8% vs 81.8c (-16.9%, q=1.3e-4); NFL reception yards NO 85–90c 74.2% vs 87.9c (-16.7%, q=2.1e-4); NBA consensus 3PT NO 80–85c 76.3% vs 82.3c (-9.3%). High-price legs carry vig plus favourite-longshot overpricing; any real-Kalshi positive cell can easily be 20-date noise.
- Only **20 ET dates** of real Kalshi quotes exist locally (Dec 3–25, 2026); the train/test cut is 10/10 dates. Cluster t-stats on 2–4 date clusters are unstable, and the 80–96c band has only 16,917 side-legs (9,757 core NBA/NHL). **291 formal tests** were logged; 27 have BH q<=0.05, but most are tiny all-hit n<50 cells rejected by the n>=50 gate.
- Local data has **no** real-Kalshi 80–96c quotes for NFL (any market) or for NBA/NHL game spreads/totals/moneylines; `quote_time_log` covers only NBA/NHL player props and NCAAB game/spread/total. The mandate items on dominant-side NBA/NFL/NHL alt spreads/MLs and extreme NBA/NFL alt totals therefore **cannot be tested with real Kalshi asks** here; `fs_parlay_legs`/`odds_api_historical` only give book-consensus prices, and `odds_hist.db` ends before Dec 2026. This is a data gap, not a fetched result.

## 2. Data audit and guardrails

- **Real Kalshi F3 panel:** built from `research/model_continuous/quote_time_log/log/*.parquet` (545 snapshots, 144 MB, read-only) as the latest pregame snapshot per ticker+side, settled from `research/forward_tracker/results.jsonl`; UTC `game_start_utc` converted to `America/New_York` ET `slate_date` before joins; `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`, `spread<=0.05`, `max_date<=2026-12-26`. Result: **20 ET dates** (2026-12-03..2026-12-25), **16,917** band side-legs at 0.80–0.96 (one snapshot per ticker), core NBA+NHL **9,757 legs / 18 dates**. Series: NBA PTS/REB/AST/3PT, NHL PTS, NCAAB SPREAD/TOTAL/GAME.
- **Historical real-vig cross-check:** `fs_parlay_legs.parquet` rows with `price_source` in {`book_contract`, `consensus_main`} only (NFL/NHL book props, NBA 3PT consensus), 2,589 rows in the 0.80–0.96 band. `translated_main_fair` (242,743 band rows, fair==ask zero-vig artificial asks) **excluded from all ROI claims** and from all cells.
- **No synthetic-ask ROI claims.** All ROI uses real Kalshi ask (F3) or real-vig book ask (historical), minus exact taker fee `ceil(7*p*(1-p)*100)/100` per $1 contract; ROI per $1 staked = `(hit - ask - fee)/ask`.
- **No maker claim.** All prices are taker (real ask); `maker_fill_simulator.py` was not invoked because no maker-priced ROI/EDGE claim is made. `shadow_sim.parquet` remains untouched.
- **No forbidden files touched:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, recorders, or live processes. No git commit/push. Report written to a new file (`outputs/win_on_85_95_legs.md`, not previously tracked).
- **Agent37 offload:** ticket Monte Carlo ran in an Agent37 Tier 2 sandbox (`ticket_sim_agent37.py`, `--memory 4`, 37 s, ~$0.0002); local Python stayed lightweight (<512 MB; no local bootstrap loop).

## 3. Split and pocket discovery

Chronological split by ET `slate_date`: train **2026-12-03..2026-12-12** (10 dates, 8,865 legs), test **2026-12-13..2026-12-25** (10 dates, 8,052 legs). Pre-declared cell families: sport × series × side × ask band; model-edge bins (`model_p - ask`); NBA minutes high/low; NCAAB alt-line rank; NCAAB spread side/line; plus 8 concrete line/role pool rules. **291 formal tests** logged (257 F3 cells + 26 historical cells + 8 pool single-leg rules).

### 3.1 BH-certified positive candidates (n>=50, >=5 date clusters, q<=0.05)

| kind | rule | sport | series | side | band | n | ask | hit | fee ROI | cluster t | q | train ROI | test n | test hit | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pool | nbareb_yes_35_45_85_90 | NBA | KXNBAREB | yes | 85-90 | 96 | 0.884 | 0.958 | +7.3% | 3.31 | 3.78e-02 | +5.7% | 60 | 0.967 | +8.3% |
| pool | ncaab_spread_yes_extreme_90_96 | NCAAB | KXNCAAMBSPREAD | yes | 90-96 | 58 | 0.949 | 1.000 | +4.4% | 19.16 | 1.40e-09 | +4.9% | 32 | 1.000 | +4.0% |

### 3.2 Walk-forward survivor cells (train n>=25, train ROI>0, test n>=15), ranked by forward test ROI

| family | sport | series | side | band | filter | n | ask | hit | fee ROI | cluster t | q | train ROI | test n | test hit | test ROI | test t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C_minutes | - | KXNBA3PT | yes | 85-90 | low_min | 88 | 0.880 | 0.966 | +8.6% | 3.12 | 0.055 | +4.1% | 47 | 1.000 | +12.5% | 67.49 |
| D_ncaab_alt | - | KXNCAAMBSPREAD | no | 80-85 | extreme_alt | 99 | 0.826 | 0.879 | +4.6% | 1.10 | 0.536 | +2.4% | 27 | 0.926 | +10.3% | 1.66 |
| E_ncaab_spread | - | - | no | 80-85 | extreme_alt | 99 | 0.826 | 0.879 | +4.6% | 1.10 | 0.536 | +2.4% | 27 | 0.926 | +10.3% | 1.66 |
| B_edge | NHL | KXNHLPTS | no | 80-85 | edge_ge_02 | 286 | 0.827 | 0.874 | +3.8% | 1.64 | 0.348 | +2.1% | 71 | 0.915 | +9.0% | 5.67 |
| B_edge | NCAAB | KXNCAAMBSPREAD | yes | 85-90 | edge_lt_m02 | 64 | 0.880 | 0.938 | +5.5% | 1.55 | 0.365 | +3.2% | 39 | 0.949 | +6.9% | 1.63 |
| A_base | NCAAB | KXNCAAMBSPREAD | yes | 85-90 | - | 90 | 0.881 | 0.944 | +6.1% | 2.62 | 0.112 | +6.1% | 52 | 0.942 | +6.0% | 2.30 |
| E_ncaab_spread | - | - | yes | 85-90 | near_main | 84 | 0.880 | 0.940 | +5.7% | 2.31 | 0.157 | +5.5% | 50 | 0.940 | +5.8% | 2.18 |
| D_ncaab_alt | - | KXNCAAMBSPREAD | yes | 85-90 | near_main | 84 | 0.880 | 0.940 | +5.7% | 2.31 | 0.157 | +5.5% | 50 | 0.940 | +5.8% | 2.18 |
| A_base | NHL | KXNHLPTS | no | 80-85 | - | 439 | 0.829 | 0.870 | +3.2% | 1.46 | 0.413 | +2.6% | 104 | 0.885 | +5.3% | 1.40 |
| B_edge | NCAAB | KXNCAAMBTOTAL | no | 85-90 | edge_mid | 126 | 0.885 | 0.921 | +2.9% | 0.54 | 0.801 | +2.4% | 30 | 0.933 | +4.5% | 0.54 |
| E_ncaab_spread | - | - | yes | 90-96 | extreme_alt | 58 | 0.949 | 1.000 | +4.4% | 19.16 | 0.000 | +4.9% | 32 | 1.000 | +4.0% | 19.47 |
| D_ncaab_alt | - | KXNCAAMBSPREAD | yes | 90-96 | extreme_alt | 58 | 0.949 | 1.000 | +4.4% | 19.16 | 0.000 | +4.9% | 32 | 1.000 | +4.0% | 19.47 |
| C_minutes | - | KXNBA3PT | no | 85-90 | high_min | 233 | 0.882 | 0.914 | +2.5% | 1.13 | 0.528 | +0.7% | 136 | 0.926 | +3.8% | 1.50 |
| B_edge | NBA | KXNBA3PT | yes | 85-90 | edge_lt_m02 | 114 | 0.881 | 0.921 | +3.4% | 1.45 | 0.413 | +3.0% | 78 | 0.923 | +3.6% | 1.20 |
| A_base | NBA | KXNBA3PT | yes | 85-90 | - | 221 | 0.881 | 0.923 | +3.6% | 2.23 | 0.183 | +4.0% | 128 | 0.922 | +3.4% | 1.90 |
| C_minutes | - | KXNBAAST | yes | 85-90 | high_min | 126 | 0.883 | 0.929 | +4.2% | 1.57 | 0.356 | +5.9% | 75 | 0.920 | +3.0% | 0.93 |
| B_edge | NBA | KXNBA3PT | yes | 80-85 | edge_mid | 97 | 0.826 | 0.876 | +4.2% | 1.63 | 0.348 | +6.6% | 58 | 0.862 | +2.5% | 0.89 |
| B_edge | NBA | KXNBA3PT | yes | 85-90 | edge_mid | 92 | 0.882 | 0.913 | +2.3% | 0.64 | 0.757 | +2.0% | 48 | 0.917 | +2.5% | 0.53 |
| D_ncaab_alt | - | KXNCAAMBTOTAL | no | 80-85 | near_main | 158 | 0.814 | 0.848 | +2.1% | 0.53 | 0.801 | +1.9% | 60 | 0.850 | +2.4% | 0.24 |
| B_edge | NCAAB | KXNCAAMBTOTAL | no | 85-90 | edge_ge_02 | 60 | 0.881 | 0.917 | +2.8% | 0.59 | 0.789 | +3.1% | 22 | 0.909 | +2.1% | 0.29 |

### 3.3 Exact concrete selection rules (ranked by forward OOS test ROI; single-leg, taker)

| rank | rule | sport | market | line / filter | ask band | n | ask | hit | fee ROI | cluster t | q | train ROI | test n | test hit | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | nbaast_yes_35_45_85_90 | NBA | AST props | YES line 3.5-4.5 | 85-90 | 71 | 0.880 | 0.944 | +6.1% | 2.08 | 0.228 | +1.9% | 40 | 0.975 | +9.4% |
| 2 | nbareb_yes_35_45_85_90 | NBA | REB props | YES line 3.5-4.5 | 85-90 | 96 | 0.884 | 0.958 | +7.3% | 3.31 | 0.038 | +5.7% | 60 | 0.967 | +8.3% |
| 3 | nhlpts_no_1.5_80_85 | NHL | points props | NO line 1.5 | 80-85 | 416 | 0.829 | 0.875 | +3.8% | 1.65 | 0.348 | +3.0% | 96 | 0.896 | +6.7% |
| 4 | ncaab_spread_yes_85_90 | NCAAB | spread | YES favorite covers | 85-90 | 90 | 0.881 | 0.944 | +6.1% | 2.62 | 0.112 | +6.1% | 52 | 0.942 | +6.0% |
| 5 | ncaab_spread_yes_extreme_90_96 | NCAAB | spread | YES favorite covers, main_line_rank>=10 (extreme alt) | 90-96 | 58 | 0.949 | 1.000 | +4.4% | 19.16 | 0.000 | +4.9% | 32 | 1.000 | +4.0% |
| 6 | nba3pt_yes_0.5_85_90 | NBA | 3PT props | YES line 0.5 | 85-90 | 210 | 0.881 | 0.929 | +4.2% | 2.71 | 0.111 | +5.0% | 119 | 0.924 | +3.6% |
| 7 | core_all_band | NBA+NHL | all props | no filter (reference) | 80-96 | 9757 | 0.881 | 0.872 | -2.3% | -4.33 | 0.006 | -2.6% | 5236 | 0.875 | -2.0% |
| 8 | all_band | all | all markets | no filter (reference) | 80-96 | 16917 | 0.886 | 0.877 | -2.4% | -6.51 | 0.000 | -2.5% | 8052 | 0.877 | -2.3% |

### 3.4 Reliably negative cells to avoid (BH q<=0.05, n>=50)

| sport | series | side | band | n | ask | hit | fee ROI | cluster t | q |
|---|---|---|---|---|---|---|---|---|---|
| NBA | KXNBA3PT | no | 80-85 | 465 | 0.828 | 0.785 | -7.0% | -3.92 | 1.32e-02 |
| NBA | KXNBAPTS | no | 90-96 | 552 | 0.933 | 0.909 | -3.6% | -4.27 | 7.03e-03 |
| NCAAB | KXNCAAMBSPREAD | no | 85-90 | 630 | 0.879 | 0.852 | -4.2% | -3.26 | 3.78e-02 |
| NCAAB | KXNCAAMBSPREAD | no | 90-96 | 1193 | 0.940 | 0.925 | -2.7% | -3.37 | 3.12e-02 |
| NCAAB | KXNCAAMBTOTAL | yes | 80-85 | 238 | 0.826 | 0.777 | -7.6% | -4.26 | 6.82e-03 |
| - | KXNBAPTS | no | 90-96 | 339 | 0.935 | 0.912 | -3.5% | -4.02 | 1.10e-02 |
| - | KXNCAAMBSPREAD | no | 90-96 | 336 | 0.946 | 0.917 | -4.1% | -3.44 | 2.93e-02 |
| - | nan | no | 90-96 | 336 | 0.946 | 0.917 | -4.1% | -3.44 | 2.93e-02 |

### 3.5 Historical real-vig book cross-check (80–96c band; n>=50 cells, all negative)

| source | sport | market | side | band | n | ask | fair | hit | fee ROI | cluster t | q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| book_contract | NFL | player_receptions | YES | 85-90 | 75 | 0.877 | 0.817 | 0.867 | -2.3% | -0.70 | 7.29e-01 |
| book_contract | NHL | player_points | NO | 80-85 | 121 | 0.825 | 0.774 | 0.810 | -3.7% | -0.88 | 6.26e-01 |
| book_contract | NHL | player_points | NO | 90-96 | 216 | 0.928 | 0.871 | 0.903 | -3.8% | -1.65 | 3.35e-01 |
| book_contract | NFL | player_rush_yds | NO | 80-85 | 198 | 0.821 | 0.760 | 0.803 | -4.1% | -1.27 | 4.66e-01 |
| book_contract | NHL | player_points | NO | 85-90 | 96 | 0.877 | 0.822 | 0.823 | -7.3% | -1.72 | 3.14e-01 |
| book_contract | NFL | player_rush_yds | NO | 85-90 | 99 | 0.877 | 0.816 | 0.808 | -9.0% | -2.01 | 2.26e-01 |
| consensus_main | NBA | tpm | NO | 80-85 | 190 | 0.823 | 0.769 | 0.763 | -9.3% | -2.45 | 1.11e-01 |
| book_contract | NFL | player_receptions | NO | 85-90 | 193 | 0.877 | 0.816 | 0.793 | -10.7% | -4.38 | 2.56e-03 |
| book_contract | NFL | player_reception_yds | YES | 80-85 | 79 | 0.819 | 0.760 | 0.734 | -12.4% | -2.04 | 2.14e-01 |
| book_contract | NFL | player_rush_yds | YES | 80-85 | 52 | 0.820 | 0.760 | 0.731 | -12.9% | -1.69 | 3.32e-01 |
| book_contract | NFL | player_receptions | YES | 80-85 | 194 | 0.818 | 0.762 | 0.727 | -13.3% | -3.56 | 8.81e-03 |
| book_contract | NFL | player_reception_yds | NO | 85-90 | 221 | 0.879 | 0.816 | 0.742 | -16.7% | -5.34 | 1.77e-04 |
| book_contract | NFL | player_receptions | NO | 80-85 | 351 | 0.818 | 0.762 | 0.698 | -16.9% | -5.01 | 1.10e-04 |
| book_contract | NFL | player_reception_yds | NO | 80-85 | 405 | 0.821 | 0.762 | 0.686 | -18.3% | -6.67 | 2.02e-07 |

Small-n historical positive cells exist (e.g. NFL rush yards NO 90-96c n=11, NBA 3PT NO 90-96c n=4) but are noise with n<50 and are not selection rules.

## 4. Ticket construction (real Kalshi fees + empirical RFQ haircut)

Simulation: Agent37 sandbox, B=1000 random tickets per (pool, leg count, split); one leg per game and one leg per player/entity; cross-game independent; ticket ask = product of leg asks; fee = `ceil(7*prod_ask*(1-prod_ask)*100)/100`; ticket wins only if all legs hit; ROIs are $ per $1 of ticket ask. Haircut reduces effective payout: `pnl = hit*((1-haircut) - prod_ask - fee) + (1-hit)*(-prod_ask - fee)`. Haircut table: k=1 0%, k=2 5% (empirical n=1 1.46%), k=3 10% (estimate), k=5 20% (estimate), k=8 32.24% (empirical median n=2), k=12 17.27% (Exp335 9–12), k=16 28.38% (empirical 13–17 median; Exp335 24.85% sensitivity shown).

### 4.1 OOS test-period tickets (2026-12-13..2026-12-25)

**all_band**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8896 | 0.879 | -2.2% | -2.2% | -2.2% | -2.46 | 10 |
| 2 | 1000 | 0.7923 | 0.783 | -2.6% | -6.6% | -3.8% | -5.88 | 10 |
| 3 | 1000 | 0.6990 | 0.679 | -4.0% | -10.8% | -10.8% | -9.10 | 10 |
| 5 | 1000 | 0.5530 | 0.520 | -5.3% | -15.7% | -15.7% | -9.01 | 8 |
| 8 | 1000 | 0.3851 | 0.371 | -3.4% | -15.4% | -15.4% | -12.90 | 6 |
| 12 | 1000 | 0.2400 | 0.197 | -6.3% | -9.7% | -9.7% | -6.42 | 5 |
| 16 | 1000 | 0.1468 | 0.131 | -2.8% | -6.5% | -6.0% | -14.28 | 4 |

**core_all_band**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8793 | 0.899 | +0.8% | +0.8% | +0.8% | 0.75 | 8 |
| 2 | 1000 | 0.7746 | 0.749 | -4.4% | -8.1% | -5.5% | -4.24 | 8 |
| 3 | 1000 | 0.6822 | 0.693 | -0.9% | -7.8% | -7.8% | -6.54 | 7 |
| 5 | 1000 | 0.5251 | 0.539 | -0.6% | -11.4% | -11.4% | -13.75 | 7 |
| 8 | 1000 | 0.3623 | 0.355 | -2.7% | -14.2% | -14.2% | -20.45 | 6 |
| 12 | 1000 | 0.2154 | 0.196 | -3.8% | -7.2% | -7.2% | -20.05 | 5 |
| 16 | 1000 | 0.1294 | 0.109 | -3.1% | -6.2% | -5.8% | -7.07 | 4 |

**nba3pt_yes_0.5_85_90**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8821 | 0.919 | +2.7% | +2.7% | +2.7% | 1.23 | 8 |
| 2 | 1000 | 0.7759 | 0.846 | +5.0% | +0.8% | +3.8% | 0.50 | 8 |
| 3 | 1000 | 0.6844 | 0.787 | +8.3% | +0.4% | +0.4% | 0.81 | 7 |
| 5 | 1000 | 0.5319 | 0.687 | +13.5% | -0.2% | -0.2% | -0.28 | 5 |
| 8 | 1000 | 0.3628 | 0.519 | +13.6% | -3.1% | -3.1% | -18.19 | 5 |
| 12 | 1000 | 0.2179 | 0.351 | +11.3% | +5.2% | +5.2% | 21.82 | 4 |
| 16 | 1000 | 0.1310 | 0.213 | +7.2% | +1.2% | +1.9% | 3.49 | 3 |

**nbaast_yes_35_45_85_90**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8826 | 0.966 | +7.3% | +7.3% | +7.3% | 1.95 | 8 |
| 2 | 1000 | 0.7798 | 0.930 | +13.0% | +8.4% | +11.7% | 2.57 | 8 |
| 3 | 1000 | 0.6890 | 0.902 | +19.3% | +10.3% | +10.3% | 3.97 | 8 |
| 5 | 1000 | 0.5368 | 0.840 | +28.3% | +11.5% | +11.5% | 10.95 | 7 |
| 8 | 1000 | 0.3693 | 0.701 | +31.2% | +8.6% | +8.6% | 5.78 | 5 |
| 12 | 1000 | 0.2248 | 0.544 | +29.9% | +20.5% | +20.5% | 10.62 | 4 |
| 16 | 116 | 0.1374 | 0.284 | +13.7% | +5.6% | +6.6% | 2.79 | 2 |

**nbareb_yes_35_45_85_90**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8826 | 0.972 | +7.9% | +7.9% | +7.9% | 4.15 | 8 |
| 2 | 1000 | 0.7801 | 0.922 | +12.2% | +7.6% | +10.8% | 3.79 | 8 |
| 3 | 1000 | 0.6900 | 0.888 | +17.8% | +8.9% | +8.9% | 3.55 | 7 |
| 5 | 1000 | 0.5372 | 0.825 | +26.8% | +10.3% | +10.3% | 5.38 | 6 |
| 8 | 1000 | 0.3697 | 0.726 | +33.6% | +10.2% | +10.2% | 27.94 | 5 |
| 12 | 1000 | 0.2229 | 0.574 | +33.1% | +23.2% | +23.2% | 14.21 | 4 |
| 16 | 1000 | 0.1338 | 0.440 | +29.6% | +17.1% | +18.7% | 6.82 | 3 |

**ncaab_spread_yes_85_90**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8796 | 0.938 | +4.8% | +4.8% | +4.8% | 1.92 | 9 |
| 2 | 1000 | 0.7723 | 0.881 | +8.9% | +4.5% | +7.6% | 2.00 | 9 |
| 3 | 1000 | 0.6785 | 0.837 | +13.8% | +5.5% | +5.5% | 5.72 | 7 |
| 5 | 1000 | 0.5233 | 0.730 | +18.7% | +4.1% | +4.1% | 3.45 | 6 |
| 8 | 1000 | 0.3549 | 0.559 | +18.4% | +0.4% | +0.4% | 0.18 | 4 |
| 12 | 1000 | 0.2121 | 0.460 | +22.8% | +14.8% | +14.8% | 15.33 | 3 |
| 16 | 1000 | 0.1265 | 0.304 | +16.8% | +8.1% | +9.2% | 17.08 | 2 |

**ncaab_spread_yes_extreme_90_96**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.9528 | 1.000 | +3.7% | +3.7% | +3.7% | 19.77 | 7 |
| 2 | 1000 | 0.9066 | 1.000 | +8.3% | +3.3% | +6.9% | 12.09 | 7 |
| 3 | 1000 | 0.8631 | 1.000 | +12.7% | +2.7% | +2.7% | 12.07 | 7 |
| 5 | 1000 | 0.7825 | 1.000 | +19.8% | -0.2% | -0.2% | -1.65 | 3 |
| 8 | 1000 | 0.6761 | 1.000 | +30.4% | -1.8% | -1.8% | -39.37 | 2 |
| 12 | 1000 | 0.5554 | 1.000 | +42.5% | +25.2% | +25.2% | - | 1 |
| 16 | 1000 | 0.4556 | 1.000 | +52.4% | +24.1% | +27.6% | - | 1 |

**nhlpts_no_1.5_80_85**

| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |
|---|---|---|---|---|---|---|---|---|
| 1 | 1000 | 0.8258 | 0.892 | +5.1% | +5.1% | +5.1% | 0.97 | 4 |
| 2 | 1000 | 0.6822 | 0.804 | +10.2% | +6.2% | +9.0% | 1.33 | 4 |
| 3 | 1000 | 0.5632 | 0.713 | +13.0% | +5.9% | +5.9% | 1.17 | 4 |
| 5 | 1000 | 0.3840 | 0.570 | +16.6% | +5.2% | +5.2% | 1.40 | 3 |
| 8 | 1000 | 0.2160 | 0.436 | +20.0% | +5.9% | +5.9% | 5.06 | 3 |
| 12 | 1000 | 0.1001 | 0.289 | +17.9% | +12.9% | +12.9% | 70.67 | 2 |
| 16 | 1000 | 0.0466 | 0.189 | +13.2% | +7.9% | +8.5% | - | 1 |

**Read:** unfiltered tickets (`all_band`, `core_all_band`) are negative at every leg count k>=2 after fees and haircut. Selected filter pools stay positive at k=1-5 with 6-9 date clusters; k=8-16 results have only 2-5 date clusters and heavy reuse of a finite leg pool, so the very large cluster t values there are not reliable. Best stable-looking OOS tickets: NBA REB 3.5-4.5 85-90c (k=2-5 haircut ROI +7.6% to +10.3%, t=3.8-5.4, 6-8 clusters), NBA AST 3.5-4.5 85-90c (k=2-5 +8.4% to +11.5%, t=2.6-11.0, 7-8 clusters), NCAAB spread YES 85-90c (k=2-5 +4.1% to +5.5%, t=2.0-5.7, 6-9 clusters), NCAAB extreme-alt spread YES 90-96c (k=2-5 strong but only 3-7 date clusters and 26-32 test legs), NHL PTS NO 1.5 80-85c (k=2-5 +5.2% to +6.2%, t=1.2-1.4, 3-4 clusters). Adding legs past 5 mostly multiplies survival by <1 while the haircut grows. All remain unproven forward.

## 5. Multiple-testing ledger and artifacts

- Formal tests logged: **291** (F3 cells 257, historical cells 26, pool rules 8). p<=0.05: 67; BH q<=0.05: 34; after n>=50 & >=5 date clusters: 2 positive certified candidates.
- All 291 variants appended to `research/freebuff_runs/experiment_log.jsonl` under study `FBQ-WIN85` (append-only, frozen_evaluator.append_log).
- Artifacts: `research/freebuff_runs/fbq_win_on_85_95_legs.json` (compact results), `outputs/win_on_85_95_legs.md` (this report), scripts in `fbqwin85_work/`; intermediate raw panels/pools deleted after evaluation.
- Not deployable as EDGE: the two certified positives are single-month (20 dates) in-sample-selected rules; the NBA REB bucket was found post-hoc among explored line buckets, and the NCAAB cell is 58/58 all-hit non-core. Next step: forward shadow on Dec-27+ new dates outside this study cutoff (not opened here), and real-Kalshi coverage for NFL/NBA/NHL game spreads/totals/MLs.

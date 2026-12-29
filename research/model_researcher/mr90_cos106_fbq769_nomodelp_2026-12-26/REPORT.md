# MR-90 / CoS-106 — FBQ-769 disposition and the 110 NO_MODEL_P legs

Model Researcher, Dec 26 2026, evening PT. Research only: no wiring, no gate changes, no bets, no messages sent.

## Prior resolution check
- `research/chief_of_staff/OPEN_ITEMS.md` still lists CoS-106 OPEN at the 6:47 PM PT entry; later entries (8:10, 8:22 PM PT) do not close it.
- `research/coaching/COACHING_LOG.md` 4:20 PM and 8:15 PM PT audits both still ask Model Researcher to ship or reject FBQ-769.
- No commit since FBQ-769 landed (Dec 26 4:35 PM PT) mentions FBQ-769, CoS-106, or a NO_MODEL_P ticket audit. Model Researcher commits today: overnight `ecef83f60`, MR-89 `e5f189934` / `3c2e7651e`.
- FBQ-769 is referenced by 0 files under `engine/`, `models/`, `scripts/`.
- Conclusion: neither item had been resolved before this pass. Confidence: high.

## Part 1 — FBQ-769 NFL/CFB key-number "DEPLOYABLE FIX": REJECT

Prereg: `PREREG.md`, sha256 `17c1eae895508dde0f6f7eb75583913fe1d813787c3a4e0beefe3606a4612072`, commit `5076e0628` (8:35 PM PT), committed before scoring. Script: `score_fbq769_check.py`. Results: `fbq769_check_results.json`. Bootstrap B=2000, clustered by game and by date, seed 20261226.

### Counterarguments to rejecting
- As coded, KEY_GAUSS beats its Gaussian baseline in both NFL folds and on the F3 quotes: F1 dBrier -0.00498, F2 -0.00620, F3 -0.00567, all CIs below 0. I reproduced all three exactly.
- After correcting the sign bug below, sign-corrected KEY_GAUSS still has a slightly lower Brier than the corrected Gaussian in F1 (-0.00023), F2 (-0.00028) and F3 vs corrected B1 (-0.00039), and its F3 taker ROI is +3.67% (292 trades). The direction is consistently favorable.

### Why it is still rejected
1. **Sign bug in the NFL anchor.** `load_nfl_games` sets `home_margin_anchor = -spread_line`, but nflverse `spread_line` is positive when the home team is favored (2023-25 REG, n=816: corr with home moneyline -0.948, corr with home margin +0.477). Residual SD is 12.64 for margin - spread_line vs 17.88 for margin + spread_line. The as-coded fit absorbs this as a bias of +3.76 to +4.34 with sigma ~17.6-17.9, versus bias +0.66 to +1.03 and sigma ~12.6-13.0 when corrected. The baseline KEY_GAUSS beat is a broken model.
2. **The gain disappears once the anchor is fixed.** Sign-corrected KEY_GAUSS vs corrected B1: F1 dBrier -0.00023, gid CI [-0.00092, +0.00044]; F2 -0.00028, gid CI [-0.00100, +0.00055]. Neither fold is significant, so the preregistered F1+F2 condition fails.
3. **As coded it loses badly to real Kalshi prices.** On 869 settled KXNFLSPREAD quotes (34 games, 9 dates, Dec 3-25 2026): Kalshi mid Brier 0.15454; as-coded KEY_GAUSS 0.22912, dBrier +0.07458, gid CI [+0.02191, +0.12780]. As-coded F3 ROI -2.06% (804 trades).
4. **Corrected, it only ties the market.** Sign-corrected KEY_GAUSS F3 Brier 0.15429 vs mid 0.15454, dBrier -0.00025, gid CI [-0.00633, +0.00490], date CI [-0.00586, +0.00824]. Corrected ROI +3.67%, gid CI [-29.20%, +38.69%]. Not an out-of-sample winner against real Kalshi prices.
5. **CFB does not support it.** CFB spread sign is correct as coded (ESPN spread negative when home favored; corr -0.603; SD 15.72 for margin + spread vs 28.12 for margin - spread). CFB KEY_GAUSS vs B1 dBrier -0.00021, CI [-0.00054, +0.00011], not significant; no CFB quotes exist.
6. FBQ-769's own DEPLOYABLE FIX label came from a gate that only required beating B1 on synthetic alt-line grids in F1/F2 and ignored the F3 comparison with the Kalshi mid.

Decision: REJECT. Nothing wired. Confidence: high that the as-coded result is an artifact of the sign bug and loses to Kalshi; moderate that a corrected key-number tilt has no usable edge (point estimates lean favorable but every CI spans 0, and F3 has only 34 games).

Reproduction check: as-coded F1 Brier B1 0.22757 / KEY 0.22259; F2 0.23463 / 0.22843; F3 B1 0.23478, KEY 0.22912, mid 0.15454; F3 ROI B1 -2.53%, KEY -2.06%. All match the FBQ-769 report.

## Part 2 — 110 NO_MODEL_P legs: NOT confirmed clean. 5 of the 110 were on 6 filled tickets.

### Source list
- The exact "110 NO_MODEL_P" is **Dec 25**, not Dec 26: `research/leg_provenance/2026-12-25_kalshi_w2.json`, generated 2026-12-25 12:10 PM PT, commit `01e1c6c37`. 284 candidates, 174 allowed, 110 excluded, all primary code UNMODELED / rule NO_MODEL_P, all from `research/slate_planner/2026-12-25_cell_pools.csv` (version `597b4f570`, 11:57 AM PT). 110 unique leg keys, all NBA Dec 25 props (3PT 31, PTS 30, REB 29, AST 20; 75 NO / 35 YES).
- Coaching's 4:20 PM PT note calls it "the Dec 26 pool". Dec 26 provenance has no 110: kalshi_w1/w2 have 365 NO_MODEL_P of 1003, kalshi_w3 has 73 of 73. The coaching date looks mislabeled. Confidence: high.

### Cross-check
Script `audit_nomodelp_tickets.py`, output `audit_nomodelp_tickets.json`. Checked `data/real_kalshi_combos.jsonl` (2109 lines at read time; fill, settlement and leg_grades rows) and 71 receipt files in `data/real_bets/` that contain Dec 25/26 legs. 150 ticket groups touch Dec 25/26 legs; 147 classified placed; all 147 have leg detail. Match key: ticker + side.

Exact matches on placed (filled, executed) tickets:

| leg_key | description | filled tickets (PT, Dec 25) |
|---|---|---|
| KXNBA3PT-26DEC25DENGSW-GSWBPODZIEMSKI2-2\|yes | Brandin Podziemski threes yes 1.5 | D25W3_100 3:04 PM, D25W3_500 3:06 PM, D25W3L_250 3:16 PM, D25W3L_500 3:16 PM |
| KXNBA3PT-26DEC25OKCMIN-OKCKWILLIAMSSF-1\|yes | Kenrich Williams threes yes 0.5 | D25W3_100, D25W3_500, D25W3L_250, D25W3L_500 |
| KXNBAAST-26DEC25OKCMIN-OKCAMARA15-2\|yes | Aday Mara assists yes 1.5 | D25W3_250 3:04 PM, D25W3_500, D25W3L_250 |
| KXNBAREB-26DEC25OKCMIN-MINRGOBERT27-14\|no | Rudy Gobert rebounds no 13.5 | D25W3_250, D25W3L_500, D25W3_1000 3:16 PM |
| KXNBAPTS-26DEC25PHILAL-LALZWILLIAMS11-5\|yes | Ziaire Williams points yes 4.5 | D25W3L_500 |

- 5 distinct legs, 6 distinct filled tickets, all placed 3:04-3:17 PM PT Dec 25, after the 12:10 PM provenance snapshot. Each ticket has an executed order (order_id in the row or nested order object, status executed) and matching receipts in `data/real_bets/D25W3*.json` with placed=true. All 6 tickets settled NO.
- At fill time the ticket rows carried a model_p for 4 of the 5 legs (Podziemski 0.7626, K. Williams 0.7914, Mara 0.736, Gobert 0.7781). Ziaire Williams points yes was model_p 0.88 = ask 0.88, model_source `live_market_price`, i.e. still market-priced. So "NO_MODEL_P" describes the 12:10 PM pool row, not necessarily the leg at fill. All 5 were below the 0.80 model floor at fill.
- No placed ticket used the opposite side of any of the 110 tickers.
- The `used_by_filled_ticket` column in cell_pools says NO for all 110 at the 11:57 AM version, but that predates the 3 PM fills, and the 1:58 PM rebuild dropped 37 of the 110. It is not evidence of non-use.
- Dabble: the 4 Dec 25 Dabble slips (0804, 1056, main_1131, alt_1131) are marked not placed; matching by player/stat/line found 0 of the 110 on them (legs + backups).
- Candidate/proposed pools were not counted as tickets.

### Could not check
- Kalshi tickets placed outside both the ledger and `data/real_bets/` receipts would be invisible here. No such gap was found, but it cannot be excluded from local files alone. Confidence the 5 matches are real: high. Confidence that no other of the 110 was ticketed: moderate.
- Dec 26 NO_MODEL_P legs (365 and 73) were not audited leg by leg; they are not the 110.

## Commits
- `5076e0628` PREREG.
- Results commit: see git log for this directory.

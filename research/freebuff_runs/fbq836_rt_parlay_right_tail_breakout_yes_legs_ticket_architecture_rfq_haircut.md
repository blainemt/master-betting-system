# FBQ-836 — Right-tail ceiling YES T12: ticket architecture (RFQ haircut)

**Verdict: NO EDGE (INCONCLUSIVE on Kalshi-mid OOS gate; NFL prop quotes absent).**

## Counterargument (first)
Longshot YES legs carry vig/favourite-longshot bias; Exp 335 haircuts 17.27% (9-12), 24.85% (13-17), 66.51% (29+); portfolio construction cannot rescue negative single-leg EV. If T1-T10 find no edge, combos will not create one.

## What was tested
- Source legs: FBQ-825 NFL RB rush-yards right-tail YES preds (real-vig book_contract, F1/F2 primary n=4689; F3 shadow n=126). Other sports: no T1-T10 RT YES pred panels present locally -> INCONCLUSIVE for those folds, not substituted.
- Price-matched placebo: main-line YES (alt_dir=main) same sport/market/price band, spread<=0.06, real-vig.
- Candidate RT legs: `alt_dir==high` & FAM_HIGH/MOD/EXT/LONGSHOT, real-vig spread<=0.06.
- Booster legs: `alt_dir==low` YES ask>=0.65 (top available band; asks max ~0.71 so >=0.75 cell is empty and reported as such).
- Feature discovery (2 new pregame vars, walk-forward F1/F2, BH-corrected): (1) rung distance yards `line-modal_line` buckets 0-10/10-20/20+; (2) vig spread `ask-market_p` + ask-band buckets. Brier diff vs B1 with gid-clustered CI in JSON `feature_discovery_cells`.
- Tail calibration: hit-rate vs mean ask (hit-minus-ask) and Brier/log-loss vs B1_market_close per cell; empirical exceedance = hit rate at each rung family (single_leg_cells).
- Combos: 2-4 legs, cross-game + cross-player only, within same slate_date/fold. No same-game pairs. No naive pA*pB baseline.
- Haircut: Exp335 buckets used where specified (9-12=17.27%,13-17=24.85%,29+=66.51%); 2-4 leg buckets use conservative estimates (5%/10%) labeled as estimates (Exp335 did not specify 2-4).
- Fees: exact `ceil(7*p*(1-p))/100` per $1 on entry price.

## Single-leg cells (F1/F2, real-vig)
| cell | n | hit | mean_ask | hit-ask | fee-adj ROI/$1 | ROI CI95 (gid) | Brier mkt | Brier model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rt_high_alt_yes_F1F2 | 359 | 0.393 | 0.427 | -0.034 | -0.0537 | [-0.1109,+0.0111] | 0.2291 | 0.2417 |
| booster_yes_ask65_F1F2 | 19 | 0.789 | 0.674 | +0.115 | +0.0953 | [-0.1131,+0.2562] | 0.1918 | 0.1889 |
| main_yes_F1F2 | 1388 | 0.477 | 0.534 | -0.057 | -0.0772 | [-0.1004,-0.0522] | 0.2498 | 0.2551 |
| rt_FAM_HIGH_ALT_F1F2 | 215 | 0.442 | 0.466 | -0.024 | -0.0443 | [-0.1349,+0.0374] | 0.2440 | 0.2614 |
| rt_FAM_MOD_ALT_F1F2 | 189 | 0.339 | 0.370 | -0.032 | -0.0515 | [-0.1125,+0.0217] | 0.2122 | 0.2172 |
| rt_FAM_EXT_ALT_F1F2 | 29 | 0.517 | 0.409 | +0.108 | +0.0883 | [-0.1282,+0.2946] | 0.2687 | 0.2910 |

## Combo results (F1/F2, cross-game, haircut-adjusted)
| combo | n | hit | avg prod_ask | ROI no haircut | ROI haircut | haircut | ROI haircut CI95 (slate) |
|---|---:|---:|---:|---:|---:|---:|---:|
| rt_only_2leg | 1410 | 0.1787 | 0.1609 | +0.0043 | -0.0047 | 0.05 (estimate_5pct_n1_empirical_1.46pct) | [-0.10000326131962066,0.09859604108071496] |
| rt_only_3leg | 2047 | 0.1001 | 0.0666 | +0.0235 | +0.0135 | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [-0.060467522712386014,0.09223801937729027] |
| rt_only_4leg | 1543 | 0.0538 | 0.0271 | +0.0166 | +0.0113 | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [-0.032569150854305326,0.06907633088445654] |
| mixed_1rt_1booster80_2leg | 213 | 0.2723 | 0.2507 | +0.0021 | -0.0115 | 0.05 (estimate_5pct_n1_empirical_1.46pct) | [-0.1508832844667457,0.12111900070845033] |
| mixed_1rt_2booster80_3leg | 67 | 0.2537 | 0.1630 | +0.0770 | +0.0516 | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [-0.17609777346947045,0.26062945108136554] |
| mixed_1rt_3booster80_4leg | 0 | nan | nan | +nan | +nan | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [NA,NA] |
| booster80_only_2leg | 5 | 0.4000 | 0.4627 | -0.0827 | -0.1027 | 0.05 (estimate_5pct_n1_empirical_1.46pct) | [-0.4831921812249681,0.2900729627084898] |
| booster80_only_3leg | 0 | nan | nan | +nan | +nan | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [NA,NA] |
| booster80_only_4leg | 0 | nan | nan | +nan | +nan | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [NA,NA] |
| main_yes_only_2leg | 3000 | 0.2307 | 0.2861 | -0.0754 | -0.0869 | 0.05 (estimate_5pct_n1_empirical_1.46pct) | [-0.1306605820683929,-0.046421972560556725] |
| main_yes_only_3leg | 3000 | 0.1070 | 0.1527 | -0.0557 | -0.0664 | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [-0.09317463449481628,-0.03825413153755605] |
| main_yes_only_4leg | 3000 | 0.0500 | 0.0814 | -0.0414 | -0.0464 | 0.1 (estimate_10pct_no_empirical_3-4_bucket) | [-0.061395837042618404,-0.028747585942552438] |

## F3 shadow
- F3 rows=126, RT candidates=69, booster65=26, ET dates=2. Gate: INCONCLUSIVE / forward-shadow pending (<15 ET dates)

## Guardrails / caveats
- No translated_main_fair rows used for ROI. All evaluated rows are real-vig (`abs(fair-ask)>1e-9`) with spread<=0.06.
- No same-game pairs; no naive pA*pB same-game baseline; no nth-root smearing.
- Maker ROI NOT claimed (shadow_quotes.db is 0 bytes; maker_fill_simulator not applicable).
- RFQ haircut for 2-4 leg buckets is an ESTIMATE (5%/10%) because Exp335 reported 9-12/13-17/29+ only; empirical receipts had n=1 for 2-leg and n=0 for 3-4 leg. This estimate is generous to the candidate; even with 0% haircut the RT single-leg EV is negative.
- NFL player-prop Kalshi quotes absent in Dec-2026 quote_time_log; cannot run Kalshi-mid OOS gate for this market family.
- Panel is NFL RB rush yards only (from FBQ-825). FBQ-826/827 had NO EDGE / no preds; no other right-tail YES pred panels found.

## Verdict
- Single-leg right-tail YES (FAM_HIGH_ALT/MOD/EXT/LONGSHOT, alt_dir=high) on NFL rush yards is negative after real-vig ask+fee: see single_cells.
- No RT combo architecture produced haircut-adjusted ROI with clustered 95% CI lower bound > 0.
- Kalshi prop quotes for NFL player props are absent in Dec-2026 quote_time_log (NFL appears only as KXNFLSPREAD/TOTAL/GAME); F3 Kalshi-mid OOS gate is INCONCLUSIVE (<15 ET dates).
- Maker-ROI not claimed (shadow_quotes.db is 0 bytes; maker_fill_simulator requires real shadow sim).

**Verdict: NO EDGE.**

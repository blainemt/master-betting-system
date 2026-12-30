# FBQ-FS-20261228-1733-0019 — v6 refill: game_lines_spread_total (sport ALL, near-miss + inverse side)

**Status:** RESEARCH ONLY — no bets/orders, no DB writes, no live model/code edits
(`game_model.py`, `picks.py` untouched), no git commit/push. Data capped at ET
slate_date **<= 2026-12-26** (panel max 2026-12-26).
**Study:** FBQ-FS-20261228-1733-0019. **Family:** `game_lines_spread_total`, focus **ALL**.
**NO-OVERWRITE guard:** this report + ledger + `v6/` work dir did not exist and were
not git-tracked before this run (`git ls-files --error-unmatch` checked).

**Family record as found** (`hypothesis_families.jsonl` row 11, left unmodified):
versions_tested 34, dead_end 28, untested 6, claimed_positive_needs_redteam 1,
verdict "NO EDGE / inconclusive". The committed/prior reports and ledgers of
refills v1–v5 (variants V01–V119, all NO EDGE) were left untouched. This refill adds
**28 new variants V120–V147** (cumulative study-series test count **147**).

**Verdict: NO EDGE.** 0 of 28 variants clear the promotion bar
(`roi > 0 AND cluster_t_date >= 3.0 AND BH q < 0.05`). **No variant is even
positive** (0/28 ROI > 0). 2 of 28 are BH-significant globally (q < 0.05) and both
are **significantly negative**: V120 (near spread rungs above anchor, YES: -12.20%,
t = -3.34, q_global = 0.030) and V128 (near spread ML-favorite, YES: -9.78%,
t = -3.28, q_global = 0.031). Nothing is promoted.

---

## 1. Pre-declared new angles (fixed before any ROI in this battery was computed;
only row counts and conditioning distributions were inspected)

1. **Directional ladder asymmetry on near rungs.** Split near rows by `line` relative
   to the row's **depth==0 anchor** (same `game_key x market_type x team`): `above`
   (`line > anchor`) vs `below` (`line < anchor`). Both YES and NO (inverse) sides,
   spread and total. Prior refills pooled both ladder directions.
2. **Spread near rungs by moneyline favorite vs underdog.** Favorite = team with the
   higher pre-tip moneyline `yes_ask` at the same snapshot; ties (4 games with equal
   top ask) are marked unknown and excluded from both masks. Both YES and NO.
3. **Total near rungs by game main-total magnitude.** Main total = depth==0 total line
   per game; high = `main_total >= within-sport training median` (medians fit only on
   ET slate dates **< 2026-12-13**: NBA 223.5, NCAAB 147.5, NFL 43.5, NHL 6.5), low =
   below median. Both sides.
4. **Near-TOTAL model-vs-ask edge.** YES: `model_p_hist - yes_ask >= 0.03`; NO inverse:
   `(1 - model_p_hist) - no_ask >= 0.03`. (Prior refills tested model-vs-ask edge on
   spread near or pooled ladder, not total near.)
5. **Near-TOTAL ladder shape.** `sigma_ratio >= 1.00` -> NO; `sigma_ratio <= 0.95` ->
   YES (natural round bounds around the total-ladder median `sigma_ratio` ≈ 0.975).
6. **Walk-forward versions** (expanding window, no refit) of the directional,
   favorite/underdog, total model-edge, and high-total-rung NO masks: min 6 prior ET
   dates, >=200 prior panel rows, >=30 prior selected legs, and prior-window mean ROI
   > 0 required to trade the next date.

Prices are **real Kalshi `yes_bid/yes_ask/no_bid/no_ask`** only; no synthetic ask /
`translated_main_fair` exists in the panel (asserted). All ROI is **taker at the real
ask** after the exact Kalshi ceil fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100`. No
maker-priced claim is made, so the maker fill/adverse-selection simulator is not
triggered.

---

## 2. Panel, grading, coverage, leakage checks (unchanged read-only panel)

| check | result |
|---|---|
| panel | `fbq_fs_20261228_1733_0019_work/entry_panel.parquet` |
| rows / games / ET dates | **31,015 · 958 · 20 (2026-12-03 → 2026-12-26)** |
| graded outcomes | 30,408 / 31,015 (98.0%) |
| ET slate date | `America/New_York` date of `game_start_utc` (never UTC `[:10]`) |
| real-ask invariant | yes/no bid/ask ∈ (0,1), non-null when graded |
| width identity | `spread == yes_ask - yes_bid`; max abs diff **0.0** |
| synthetic ask | `translated_main_fair` absent (asserted); not used |
| holdout cap | `max(sd) = 2026-12-26` (asserted `<= 2026-12-26`) |
| conditioning leakage | anchor and ML favorite from same pre-tip snapshot, no future data; total-magnitude median fit on `sd < 2026-12-13` only; no ROI used to choose thresholds |
| model leakage | `sigma_hist` fit pre-2026-12-01 (panel build); `model_p_hist` leak-free; live `model_p_log` not used in new variants |
| WF leakage | expanding prior-date window only; gate evaluated strictly on `sd < current date`; no refit |
| merge sanity | row count asserted unchanged (31,015) after adding conditioning columns |

Grading sources (unchanged from 0019 build): NCAAB from `data/cbb/games.parquet`
(cross-checked 100% vs `results.jsonl`), NBA/NHL/NFL box/`nfl_games.csv` (UTC→ET,
cross-checked 100% vs `panel_games.parquet`).

---

## 3. Results — V120–V147 (28 variants; taker real ask, exact fee, t clustered by ET date)

BH `q_batt` = within this 28-variant battery; `q_glob` = BH across all **147**
study-series variants V01–V147 (prior 119 p-values recombined from v1–v5 ledgers).
`roi_late` = ET slate dates >= 2026-12-13.

| id | kind | side | rule | n | dates | roi | t(date) | q_batt | q_glob | roi_late (t) | verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| V120 | static | YES | near & spread & line above anchor | 2002 | 20 | -12.20% | -3.34 | 0.0431 | 0.0295 | -8.46% (-1.23) | NO EDGE (sig. neg) |
| V121 | static | NO | near & spread & line above anchor (inverse) | 2002 | 20 | -1.85% | -1.08 | 0.4426 | 0.4270 | -1.13% (-0.36) | NO EDGE |
| V122 | static | YES | near & spread & line below anchor | 1038 | 20 | -3.84% | -1.19 | 0.4238 | 0.3756 | -9.45% (-1.56) | NO EDGE |
| V123 | static | NO | near & spread & line below anchor (inverse) | 1038 | 20 | -9.34% | -1.82 | 0.2679 | 0.2046 | +0.58% (0.06) | NO EDGE |
| V124 | static | YES | near & total & line above anchor | 1802 | 20 | -7.62% | -1.83 | 0.2679 | 0.2043 | -5.49% (-1.09) | NO EDGE |
| V125 | static | NO | near & total & line above anchor (inverse) | 1802 | 20 | -4.20% | -1.35 | 0.3563 | 0.3081 | -6.92% (-1.80) | NO EDGE |
| V126 | static | YES | near & total & line below anchor | 1770 | 20 | -3.90% | -1.36 | 0.3563 | 0.3053 | -1.45% (-0.45) | NO EDGE |
| V127 | static | NO | near & total & line below anchor (inverse) | 1770 | 20 | -7.56% | -1.91 | 0.2679 | 0.1945 | -11.38% (-2.51) | NO EDGE |
| V128 | static | YES | near & spread & ML favorite | 2525 | 20 | -9.78% | -3.28 | 0.0431 | 0.0310 | -11.89% (-2.46) | NO EDGE (sig. neg) |
| V129 | static | NO | near & spread & ML favorite (inverse) | 2525 | 20 | -4.38% | -1.69 | 0.2940 | 0.2158 | -0.82% (-0.17) | NO EDGE |
| V130 | static | YES | near & spread & ML underdog | 725 | 19 | -7.57% | -0.78 | 0.5460 | 0.5572 | +12.14% (0.80) | NO EDGE |
| V131 | static | NO | near & spread & ML underdog (inverse) | 725 | 19 | -6.52% | -1.95 | 0.2679 | 0.1856 | -8.83% (-2.05) | NO EDGE |
| V132 | static | YES | near & total & high main-total game | 1982 | 19 | -6.62% | -1.49 | 0.3354 | 0.2806 | -9.70% (-1.30) | NO EDGE |
| V133 | static | NO | near & total & high main-total (inverse) | 1982 | 19 | -6.59% | -1.53 | 0.3354 | 0.2715 | -7.17% (-0.98) | NO EDGE |
| V134 | static | YES | near & total & low main-total game | 1593 | 20 | -4.51% | -0.81 | 0.5460 | 0.5416 | +5.71% (1.96) | NO EDGE |
| V135 | static | NO | near & total & low main-total (inverse) | 1593 | 20 | -5.14% | -1.01 | 0.4455 | 0.4440 | -12.35% (-4.32) | NO EDGE |
| V136 | static | YES | near & total & model_p_hist-yes_ask>=0.03 | 168 | 17 | -3.64% | -0.31 | 0.7968 | 0.7936 | -29.01% (-2.54) | NO EDGE |
| V137 | static | NO | near & total & (1-model_p_hist)-no_ask>=0.03 | 99 | 15 | -2.89% | -0.23 | 0.8214 | 0.8365 | -42.46% (-4.11) | NO EDGE |
| V138 | static | NO | near & total & sigma_ratio>=1.00 | 960 | 19 | -3.90% | -0.73 | 0.5498 | 0.5792 | -15.77% (-2.76) | NO EDGE |
| V139 | static | YES | near & total & sigma_ratio<=0.95 | 766 | 20 | -5.37% | -1.06 | 0.4426 | 0.4294 | -1.60% (-0.24) | NO EDGE |
| V140 | WF | NO | WF: near & spread & line above anchor | 0 | 0 | n/a | n/a | n/a | n/a | n/a | NO BETS (gate never opened) |
| V141 | WF | NO | WF: near & spread & line below anchor | 0 | 0 | n/a | n/a | n/a | n/a | n/a | NO BETS (gate never opened) |
| V142 | WF | NO | WF: near & total & line above anchor | 196 | 3 | -8.44% | -0.70 | 0.6112 | 0.6208 | n/a | INSUFFICIENT SAMPLE (3 dates) |
| V143 | WF | NO | WF: near & total & line below anchor | 0 | 0 | n/a | n/a | n/a | n/a | n/a | NO BETS (gate never opened) |
| V144 | WF | NO | WF: near & spread & ML favorite (inverse) | 0 | 0 | n/a | n/a | n/a | n/a | n/a | NO BETS (gate never opened) |
| V145 | WF | NO | WF: near & spread & ML underdog (inverse) | 0 | 0 | n/a | n/a | n/a | n/a | n/a | NO BETS (gate never opened) |
| V146 | WF | YES | WF: near & total & model YES edge>=0.03 | 112 | 11 | -23.13% | -2.76 | 0.1475 | 0.0798 | -29.01% (-2.54) | NO EDGE |
| V147 | WF | NO | WF: near & total & high main-total (inverse) | 0 | 0 | n/a | n/a | n/a | n/a | n/a | NO BETS (gate never opened) |

**Battery summary:** 28 variants · positive ROI 0 · BH-significant 2 (both negative) ·
candidates 0 · WF NO BETS 6 · WF insufficient 1 (V142) · WF negative 1 (V146).
The NO-gate WF variants never opened because the prior-window mean ROI for those NO
masks was never positive — the expected signature of no edge.

---

## 4. Calibration diagnostics for the new conditioning cells

Taker at real ask; `overpricing = ask - hit` (positive = buyer overpays);
`fee` exact ceil fee; `roi = (hit - ask - fee)/ask`; `t` clustered by ET date.

| cell | side | n | dates | ask | hit | overpricing | fee | roi | t(date) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| near_spread\|above anchor | YES | 2002 | 20 | 0.3353 | 0.3162 | +1.91c | 1.95c | -12.20% | -3.34 |
| near_spread\|above anchor | NO | 2002 | 20 | 0.6768 | 0.6838 | -0.70c | 1.94c | -1.85% | -1.08 |
| near_spread\|below anchor | YES | 1038 | 20 | 0.6323 | 0.6310 | +0.13c | 1.99c | -3.84% | -1.19 |
| near_spread\|below anchor | NO | 1038 | 20 | 0.3799 | 0.3690 | +1.09c | 2.00c | -9.34% | -1.82 |
| near_total\|above anchor | YES | 1802 | 20 | 0.3875 | 0.3796 | +0.80c | 1.99c | -7.62% | -1.83 |
| near_total\|above anchor | NO | 1802 | 20 | 0.6258 | 0.6204 | +0.54c | 1.97c | -4.20% | -1.35 |
| near_total\|below anchor | YES | 1770 | 20 | 0.6147 | 0.6107 | +0.40c | 1.98c | -3.90% | -1.36 |
| near_total\|below anchor | NO | 1770 | 20 | 0.3981 | 0.3893 | +0.88c | 1.98c | -7.56% | -1.91 |
| near_spread\|fav | YES | 2525 | 20 | 0.4538 | 0.4380 | +1.58c | 2.00c | -9.78% | -3.28 |
| near_spread\|fav | NO | 2525 | 20 | 0.5582 | 0.5620 | -0.38c | 2.00c | -4.38% | -1.69 |
| near_spread\|dog | YES | 725 | 19 | 0.2825 | 0.2924 | -0.99c | 1.82c | -7.57% | -0.78 |
| near_spread\|dog | NO | 725 | 19 | 0.7291 | 0.7076 | +2.15c | 1.79c | -6.52% | -1.95 |
| near_total\|high | YES | 1982 | 19 | 0.5069 | 0.5015 | +0.54c | 1.98c | -6.62% | -1.49 |
| near_total\|high | NO | 1982 | 19 | 0.5059 | 0.4985 | +0.74c | 1.98c | -6.59% | -1.53 |
| near_total\|low | YES | 1593 | 20 | 0.4917 | 0.4859 | +0.58c | 1.98c | -4.51% | -0.81 |
| near_total\|low | NO | 1593 | 20 | 0.5219 | 0.5141 | +0.77c | 1.98c | -5.14% | -1.01 |
| near_total\|sigma>=1.00 | NO | 960 | 19 | 0.5091 | 0.5146 | -0.55c | 1.96c | -3.90% | -0.73 |
| near_total\|sigma<=0.95 | YES | 766 | 20 | 0.5017 | 0.4935 | +0.83c | 2.00c | -5.37% | -1.06 |
| near_total\|modelYES>=0.03 | YES | 168 | 17 | 0.4752 | 0.4762 | -0.10c | 2.00c | -3.64% | -0.31 |
| near_total\|modelNO>=0.03 | NO | 99 | 15 | 0.5177 | 0.5051 | +1.26c | 1.75c | -2.89% | -0.23 |

(Zoomed `near_spread|above` YES is the worst cell: 1.91c overpricing + ~2c fee on a
33.5c contract. The NO inverse side carries much less measured overpricing but is
still negative after fee, consistent with the vig being roughly symmetric across both
sides rather than mispriced on one side. `modelNO>=0.03` is n=99 over 15 dates with
its non-traded opposite side at +4.71% t=0.27 — noise, not a signal.)

---

## 5. Near-miss / inverse-side interpretation

- **Direction does not rescue the near rungs.** Buying YES on near spread rungs above
  the anchor is strongly negative (-12.20%, BH-significant negative); the NO inverse
  is -1.85% (not significant). Below-anchor YES/NO are -3.84% / -9.34%. Total above/
  below YES/NO are all negative (-3.90% to -7.62%). No direction/side cell is positive.
- **Favorite vs underdog near spread does not help.** Favorite YES -9.78%
  (BH-significant negative); inverse favorite NO -4.38%. Underdog YES -7.57% (n=725,
  19 dates, t=-0.78) and inverse NO -6.52%. All negative after real-ask fee.
- **Game total magnitude and total ladder shape do not help.** High-total YES/NO
  -6.62%/-6.59%, low-total -4.51%/-5.14%; sigma>=1.00 NO -3.90%, sigma<=0.95 YES
  -5.37%. None significant, all negative.
- **Model-vs-ask edge on total near rungs is neutral-to-negative.** YES edge>=0.03
  -3.64% (n=168); NO edge -2.89% (n=99); both tiny samples and negative after fee,
  and their late-window ROI is much worse (-29.0% / -42.5%) — no generalization.
- **Walk-forward confirms no edge.** Six of eight WF masks never satisfied the prior
  ROI>0 gate; the two that traded (V142 total above-anchor NO, V146 total model-edge
  YES) lost -8.44% and -23.13% out-of-sample.
- Combined with V01–V119 (all NO EDGE; near-inverse NO ~-5%, inverse-side controls
  -4% to -8%), the near-miss/inverse hypothesis fails consistently across direction,
  favorite status, total magnitude, model edge, ladder shape, and walk-forward.

---

## 6. Multiple-testing ledger and compliance

- New variants counted in ledger: **28 (V120–V147)**; cumulative study series
  **147 variants** (V01–V147). BH q reported within-battery (`q_value_bh`) and
  across all 147 global (`q_global_bh`); Holm p (`p_value_holm`) in the CSV.
- **CoS-064:** no synthetic-ask ROI/EDGE claim. All prices are real Kalshi
  yes/no bid/ask from the quote-log panel; `translated_main_fair` is absent and
  never used. No maker-priced ROI/EDGE claim was made, so no maker
  fill/adverse-selection simulation is invoked (all results are taker-at-ask with
  exact ceil fee).
- **ET slate-date joins:** panel `sd` is the `America/New_York` date of
  `game_start_utc`; no raw UTC `[:10]` slicing. Coverage: 20 ET dates, 31,015 rows,
  958 games, 30,408 graded (not a single-date combos file).
- **No DB access at all** in this refill (existing derived parquet only); no DB
  writes; no recorders/loops/watchdogs/live models touched; no bets/orders/trading
  APIs; no git commit/push; no secrets read; no recursive grep over `data/` or
  `*.db`.
- **Compute plane:** local Python on a 31k-row parquet (<1 s, <512 MB); no heavy
  compute, no Agent37 offload needed. Outputs < 100 KB total.
- **No-overwrite:** all new files written only under `research/freebuff_runs/` and
  its `fbq_fs_20261228_1733_0019_work/v6/` work dir; prior reports/ledgers untouched.

## 7. Files written

- `research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v6_direction_fav_magnitude.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v6_direction_fav_magnitude.csv` (V120–V147 ledger)
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/run_v6_variants.py` (reproducible script)
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v6/variant_results_v6.json`
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v6/diag_v6.json`
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v6_run.out` (stdout log)

# FBQ-FS-20261228-1733-0019 — v5 refill: game_lines_spread_total (sport ALL, near-miss + inverse side)

**Status:** RESEARCH ONLY — no bets/orders, no DB writes, no live model/code edits,
no git push. Data cap: ET slate_date <= 2026-12-26.
**Study:** FBQ-FS-20261228-1733-0019, family `game_lines_spread_total`, focus ALL.
**This refill:** 18 new variants **V102–V119**, continuing the distinct sequential
IDs V01–V101 of refills v1–v4 (all NO EDGE). Prior reports/ledgers untouched
(NO-OVERWRITE guard checked via `git ls-files --error-unmatch` — targets untracked
and nonexistent before this run; script also refuses to overwrite its outputs).

## New angles tested (not covered by V01–V101)

All thresholds are natural/pre-declared values fixed before any ROI in this battery
was computed (only row *counts* were inspected to confirm viability):

1. **Bid–ask width conditioning on near rungs** (width = `yes_ask − yes_bid`, which
   equals both the panel `spread` column and the overround in this panel —
   max abs diff 0.0 verified): tight ≤1¢ vs wide ≥2¢, NO side, pooled and by market.
2. **Entry-time conditioning on near rungs:** `minutes_to_tip <= 45` (close to tip)
   vs `>= 55` (farther out), NO side.
3. **Mid-priced near rungs** (`yes_mid ∈ [0.45, 0.55]`), both sides.
4. **Model-vs-MID edge** (`model_p_hist − yes_mid ≥ 0.03 → YES`; `≤ −0.03 → NO`) on
   spread+total depth≥1 — v1/v3 tested model-vs-*ask* edge; vs-mid selection is new.
   Static diagnostic plus WF-gated OOS versions.
5. **Composite shape decision rule as ONE variant:** `sigma_ratio ≥ 1.25 → NO`,
   `sigma_ratio ≤ 0.75 → YES` (spread+total, depth≥1); static + WF.
6. **WF interactions:** shape×tight-width, tight-width×near-tip entry.

## 1. Results (V102–V119; taker at real Kalshi ask, exact ceil fee, t clustered by ET date)

Promotion bar (primary, conservative): `roi > 0 AND cluster_t_date ≥ 3.0 AND BH q < 0.05`
with q adjusted across **all 119** distinct study-series variants (V01–V119;
`q_global_bh`). Within-battery BH `q` is also in the ledger.

| id | rule | side | n | dates | roi | t(date) | q_global | verdict |
|---|---|---|---|---|---|---|---|---|
| V102 | near & tight ≤1¢ | NO | 5434 | 20 | -6.21% | -3.35 | 0.025 | NO EDGE (sig. negative) |
| V103 | near & wide ≥2¢ (contrast) | NO | 1637 | 19 | -2.80% | -0.98 | 0.456 | NO EDGE |
| V104 | near & spread & tight ≤1¢ | NO | 2834 | 20 | -5.60% | -2.32 | 0.094 | NO EDGE |
| V105 | near & total & tight ≤1¢ | NO | 2600 | 20 | -6.87% | -1.96 | 0.164 | NO EDGE |
| V106 | near & mtt≤45 | NO | 1252 | 16 | -6.13% | -1.04 | 0.439 | NO EDGE |
| V107 | near & mtt≥55 | NO | 1674 | 20 | -2.54% | -0.61 | 0.622 | NO EDGE |
| V108 | near & midband | NO | 894 | 20 | -7.31% | -1.76 | 0.190 | NO EDGE |
| V109 | near & midband | YES | 894 | 20 | -2.57% | -0.64 | 0.614 | NO EDGE |
| V110 | model−mid ≥0.03 (static) | YES | 675 | 20 | -8.46% | -0.91 | 0.482 | NO EDGE |
| V111 | mid−model ≥0.03 (static) | NO | 997 | 20 | -6.42% | -1.44 | 0.272 | NO EDGE |
| V112 | composite shape decision (static) | NO+YES | 4216 | 19 | -1.96% | -0.30 | 0.792 | NO EDGE |
| V113 | WF near & tight ≤1¢ | NO | 0 | 0 | n/a | n/a | n/a | NO BETS (gate never opened) |
| V114 | WF near & mtt≤45 | NO | 0 | 0 | n/a | n/a | n/a | NO BETS (gate never opened) |
| V115 | WF model-vs-mid ≥0.03 | YES | 183 | 5 | -17.78% | -0.96 | 0.489 | INSUFFICIENT SAMPLE |
| V116 | WF model-vs-mid NO ≥0.03 | NO | 0 | 0 | n/a | n/a | n/a | NO BETS (gate never opened) |
| V117 | WF composite shape decision | NO+YES | 115 | 1 | -74.61% | n/a | n/a | INSUFFICIENT SAMPLE (1 date) |
| V118 | WF near spread & σ≥1.25 & tight | NO | 277 | 8 | -11.45% | -1.53 | 0.272 | NO EDGE |
| V119 | WF near & tight & mtt≤45 | NO | 0 | 0 | n/a | n/a | n/a | NO BETS (gate never opened) |

**Battery summary: 18 variants, 0 with positive ROI, 0 candidates.** 1 BH-significant
(V102, negative) on both global and within-battery adjustment. This is the cleanest
negative battery of the series: not one variant even has the right sign.

## 2. Calibration diagnostics for the new conditioners (near rungs, sport ALL)

Diag: `fbq_fs_20261228_1733_0019_work/v5/diag_v5.json`. `overpricing = ask − hit`.

| cell | side | n | ask | hit | overpricing | fee | roi | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| near \| tight≤1¢ | yes | 5434 | .4580 | .4553 | +0.27¢ | 1.97¢ | -6.52% | -2.65 |
| near \| tight≤1¢ | no | 5434 | .5520 | .5447 | +0.73¢ | 1.96¢ | -6.21% | -3.35 |
| near \| wide≥2¢ | yes | 1637 | .4735 | .4496 | +2.38¢ | 1.98¢ | -10.30% | -3.51 |
| near \| wide≥2¢ | no | 1637 | .5478 | .5504 | -0.26¢ | 1.98¢ | -2.80% | -0.98 |
| near \| mtt≤45 | yes | 1252 | .4651 | .4681 | -0.29¢ | 2.00¢ | -4.63% | -0.64 |
| near \| mtt≤45 | no | 1252 | .5473 | .5319 | +1.54¢ | 1.99¢ | -6.13% | -1.04 |
| near \| mtt≥55 | yes | 1674 | .4589 | .4367 | +2.22¢ | 1.97¢ | -11.22% | -2.54 |
| near \| mtt≥55 | no | 1674 | .5539 | .5633 | -0.94¢ | 1.96¢ | -2.54% | -0.61 |
| near \| midband | yes | 894 | .5063 | .5123 | -0.60¢ | 2.00¢ | -2.57% | -0.64 |
| near \| midband | no | 894 | .5057 | .4877 | +1.80¢ | 2.00¢ | -7.31% | -1.76 |

Readings (all still sub-fee, none tradeable):

- **Tight-width hypothesis is inverted.** Tight (≤1¢) near NO is overpriced +0.73¢ and
  significantly negative, while *wide* near NO is mildly underpriced (−0.26¢). Narrow
  width does not mean cheap NO; if anything the wide cell carries the small inverse
  discount — but at 1.98¢ fee it still loses −2.80%.
- **Entry-time hypothesis is inverted too.** Close-to-tip (mtt≤45) near NO is the
  *most* overpriced NO cell (+1.54¢); far-entry (mtt≥55) NO is underpriced −0.94¢.
  Fresher snapshots are not where the inverse discount lives.
- **Midband flips the inverse asymmetry.** In the 0.45–0.55 mid band YES is the
  underpriced side (−0.60¢) and NO is overpriced (+1.80¢) — opposite sign to every
  other near cell. The NO discount is not a law; it is price-level dependent, and
  nowhere does it exceed the ~2¢ fee.

**Model-vs-mid edge buckets** (ladder depth≥1, n=26,089; `hit − mid` should rise with
model edge if the model disagrees informatively):

| edge bucket | n | mean edge | hit−mid |
|---|---:|---:|---:|
| ≤−0.05 | 173 | −0.066 | −0.023 |
| −0.05..−0.03 | 824 | −0.037 | +0.005 |
| −0.03..0 | 14,008 | −0.010 | −0.006 |
| 0..0.03 | 10,409 | +0.009 | +0.004 |
| 0.03..0.05 | 538 | +0.038 | −0.006 |
| ≥0.05 | 137 | +0.063 | −0.001 |

No slope: the largest model-vs-mid disagreements carry ~zero realized edge. The
leak-free ladder model is calibrated (v1: ECE 0.005) but its disagreements with the
mid are noise, confirming V110/V111/V115/V116 negatives are structural, not bad luck.

## 3. Walk-forward note

WF engine is unchanged from v1/v4: expanding window, ≥6 prior ET dates, ≥200 prior
panel rows, gate = ≥30 prior selected legs with prior-window mean ROI > 0, evaluated
date-by-date OOS. Four gates never opened (V113/V114/V116/V119 — prior ROI for those
masks was never positive). V115 opened on 5 dates and lost −17.78% OOS. V117 (composite)
opened on exactly 1 date (115 legs, 4 games) and lost −74.61% — the σ≤0.75 YES trigger
legs at low asks dominate the pooled composite catastrophically when the gate finally
opens; INSUFFICIENT SAMPLE, but not a rescue. V118 (shape×tight) opened on 8 dates,
−11.45%. No WF variant rescues any mask.

Note on `q_global_bh`: the v2 ledger is cumulative (59 rows duplicating V01–V53 with
identical p-values, max diff ~3e-42). The global adjustment here dedupes by variant_id
(101 unique priors + 18 new = 119 tests). An earlier v5 run that did not dedupe was
discarded and re-run before any reporting.

## 4. Leakage / validation checks

- Panel: `fbq_fs_20261228_1733_0019_work/entry_panel.parquet` (31,015 rows, 958 games,
  20 ET dates 2026-12-03..2026-12-26); max ET slate_date ≤ 2026-12-26 (holdout lock).
- **Synthetic ask: none** — all prices are real Kalshi yes/no bid/ask; the panel has no
  `translated_main_fair` column (asserted in-script). No taker/maker ROI or EDGE=True
  claim is made from zero-vig rows; all ROIs are taker-at-real-ask with exact ceil fee.
- ET slate dates come from the panel's ET `sd` (no UTC `[:10]` slicing in this battery).
- `sigma_hist` fit pre-2026-12-01 only (from v1 `sigma_fit.json`); WF gates use
  prior-date data only; `model_p_hist` is the leak-free ladder model by construction.
- Coverage (CoS-064 F3): 20 ET dates ≥ 15 ✓ · 30,408 graded legs ≥ 23,000 ✓ — full
  Dec-2026 panel, not a single-date file. No maker-priced claim → no maker fill sim
  required (and none run; `shadow_quotes.db` offloaded, not sought).
- No DB access (no `master.db`/`pm.db`/`snapshots.db`/`odds_hist.db` opened, no -wal/-shm);
  no recursive grep over `data/`; no protected processes touched; no bets; no git push.
- Compute: local, 31k-row panel, <512 MB class job (prior refills ran the same way);
  no Agent37 offload needed for this size. Outputs < 1 MB total.

## 5. Multiple-testing ledger

- This battery: `research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv` (18 rows, V102–V119, incl. `q_global_bh`).
- Detail: `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v5/variant_results_v5.json`;
  diagnostics: `.../v5/diag_v5.json`; script: `.../run_v5_variants.py`.
- Accounting: distinct study-series IDs V01–V53 (v1) + V54–V59 (v2) + V60–V80 (v3) +
  V81–V101 (v4) + V102–V119 (this v5) = **119 distinct variants**, 0 candidates.
  (Earlier reports in this series summed cumulative ledger files, double-counting
  V01–V53 via the v2 ledger; the 34 pre-study audit rows are a separate family-record
  count whose overlap with V01+ is unknown. Nothing about the verdict changes either way.)

## 6. Verdict

**NO EDGE / INCONCLUSIVE (negative).** The three genuinely new conditioners — tight
bid–ask width, entry-time proximity, and model-vs-mid disagreement — all fail, two of
them with the *opposite* sign to the motivating hypothesis, and every walk-forward gate
either never opens or loses out-of-sample. The composite shape decision rule, the best
static cell of the battery (−1.96%, t=−0.30), is indistinguishable from the fee drag.
Combined with V01–V101, the near-miss/inverse-side family for game lines is exhausted
on this window: recommend keeping `game_lines_spread_total` at NO EDGE and not
pre-registering further slices of the same 2026-12-03..26 panel. Any future test
should use a fresh window and a pre-registered rule, per the v1 report's §10 caveat
(which V54/V117 have now also failed to replicate under walk-forward).

## 7. Files

| file | purpose |
|---|---|
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv` | v5 ledger (18 rows) |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/run_v5_variants.py` | v5 battery script (reuses v1 helpers) |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v5/variant_results_v5.json` | per-variant detail |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v5/diag_v5.json` | calibration diagnostics |
| this report | — |

Not touched: `hypothesis_families.jsonl`, prior 0019 reports/ledgers, any `*.db`,
`game_model.py`, `picks.py`, recorders, port 8787, any `fb_*` tmux session.

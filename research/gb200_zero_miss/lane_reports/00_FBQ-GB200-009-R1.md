# 00_FBQ-GB200-009-R1 — GB-200 zero-miss refill pass 1: NHL 80–95% band situations

**Lane:** 00_FBQ-GB200-009-R1 (GB200-009 refill 1, A_band_situations, **NHL only**) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live-service edits.**

## Summary

- **Scope:** refill pass 1 on the prior GB200-009 NHL 80–95% lane. Read the prior lane report (`GB200-009.md`) and sweep ledgers, then ran (a) pre-specified **red-team checks** on the earlier discovery candidates and (b) **new discovery variants** using features and interactions not tested in the original 1,445-variant real-leg scan. Holdout (`is_holdout == 1`, 2026-12-28..12-29: 42 legs, 17 games, 2 dates) was read once, after 8 refill rules were frozen on discovery.
- **Variant count:** **1,007 new discovery variants** (1-way/2-way/3-way on new and prior dimensions; BH q=0.10 → **43 pass**, Bonferroni 0.05/m → **14 pass**, candidate_pass → **26**), plus **8 frozen rules** scored once on holdout, plus **23 pre-specified red-team checks** (8 real-leg candidate checks, 5 role-split checks, 5 Kalshi checks, 5 fs_parlay real-vig checks; 1 extra Kalshi tick check). No new avoid cell passes BH. Full ledger: `refill_scan_ledger.csv`; red-team detail: `redteam_checks.json`, `extra_checks.json`.
- **No NHL 80–95% filter is CONFIRMED on holdout in this refill.** Of 8 refill frozen rules: **INCONCLUSIVE = 8, NOT CONFIRMED = 0, CONFIRMED = 0.** The holdout has no player-prop legs and only 4/42 model rows, so most refill rules (which are prop/model cells) have holdout n=0.
- **Strongest new discovery signals (all player-prop-heavy, all holdout-INCONCLUSIVE on n=0–7):**
  1. **Exact 91c price tick:** n=73, hit 98.6% vs 91.0% (**+7.63c**, cluster p=0.0000, games=43, 15 dates, leave-one-date-out +7.28c..+9.00c, 2/2 folds stable, Bonferroni). Only 1 miss (a 2026-12-11 `prop_ast` leg); 46/46 `prop_pts` NO at 91c. Directionally supported in the independent Kalshi 85–95c quote universe (ask 91c: n=207, hit 92.75%, **+1.75c**, p=0.32 vs 90c/92c **-1.11c**), but the Kalshi edge is small and not significant. On holdout: **7 legs, 6 hits (85.7% vs 91.0%, -5.29c, 6 games)** — small n and not supportive.
  2. **`n_tickets=1` AND price 83–86c:** n=104, hit 95.2% vs 84.1% (**+11.08c**, p=0.0000, 65 games, 19 dates, LOO +9.89c..+12.0c, 3/3 folds, Bonferroni). `n_tickets=1` alone is only +2.27c (p=0.115); outside 83–86c it is +0.12c. **Caveat:** `n_tickets` is a ticket-reuse/construction field, not a pure pregame market situation; it cannot be used as a pre-trade filter unless approximated.
  3. **Start hour 20–21 ET AND away team:** n=105, hit 96.2% vs 88.1% (**+8.09c**, p=0.0000, 3/3 folds, 17 dates, 28 games, LOO +7.55c..+8.84c). Holds for props (82, +8.65c, p=0.0001) and non-props (23, +6.09c, p=0.20). Holdout: **6 legs, 6 hits (100.0% vs 89.8%, +10.17c, 5 games)** — supportive direction but n=6 → INCONCLUSIVE.
  4. **Weekend AND 86–89c:** n=63, hit 96.8% vs 87.2% (**+9.63c**, p=0.004, 2/2 folds) but only **5 dates** and 44% on 2026-11-28 → date-concentrated.
  5. **`n_tickets` 2–3 AND model 90–95:** n=87, hit 98.9% vs 90.6% (**+8.28c**, p=0.0000, 3/3 folds) but **47% of rows are `cal_p == price` fallback** and only 8 dates (37% on 2026-12-21) → likely artifact.
- **Red-team findings on prior candidates:**
  - **`prop_pts AND model 90–95`** (prior n=207, +5.53c): **16.4% `cal_p == price` fallback**; excluding fallback rows +6.79c (n=173, p=0.0000); excluding 2026-11-28 +4.99c (n=147, p=0.0081). It survives those checks within discovery, but has no holdout support (holdout n=0) and is contradicted by the Kalshi Points-NO universe (-0.90c, n=1058, p=0.47) and fs_parlay real-vig points NO (-3.18c, n=405, p=0.12).
  - **`prop_pts AND band 83–86`** (prior n=127, +7.99c): edge is **entirely in `n_tickets=1`** (77, +13.29c, p=0.0000) vs `n_tickets>1` (50, **-0.16c**, p=0.97). Not independent of the new ticket-structure signal.
  - **b2b / opp_b2b** (prior +4.71c / +4.99c): **59% / 58% of rows are on 2026-11-28**. Excluding that date: own b2b +3.83c (n=82, p=0.28), opp b2b +3.42c (n=85, p=0.33) — **not robust**. `band86_89 & opp_b2b` is 56.5% on 2026-11-28; excluding it n=20, +8.15c, p=0.114 → fragile.
  - **`gap >= 5c`** (prior n=48, +13.35c): zero fallback rows, but rows exist only 2026-11-21..12-02 (2 folds, fails fold stability) → date-window artifact, not confirmed.
  - **`rest>=3d AND gap 0–2c`** (prior n=121, +3.71c): **62.8% fallback rows**; non-fallback n=45 +9.18c (p=0.0007) but all-row p=0.13 → driven by fallback contamination.
  - **Role/minutes split** (Dec 2–12 vs Dec 13–27, 621 legs, overlaps discovery): `l10_rate 0.7–0.9` positive in both halves (+4.21c n=85; +6.04c n=69, p=0.048); `l10_mean>=1` +10.1c H1 (n=49, p=0.001) but +1.75c H2 (n=20, p=0.79) → **not stable**; `l10_ppp 2–4` flips sign (+1.31c → -2.71c); `l5_min<15` positive both (+3.07c / +5.93c, weak); `l5_min>=20` negative both (-1.52c / -0.33c). Still no independent holdout rows.
  - **Kalshi 93–95c ask:** -3.34c (n=268, p=0.058; LOO game -3.53c..-2.65c) — watch-list caution only, not BH. **Kalshi Spread ask 91–93** (prior 35/35 all hit, n<40) remains a small-cell artifact risk.
- **Bottom line for the 4:30 AM NHL ladder:** no 80–95% NHL filter is statistically confirmed. The new refill candidates (91c tick, `n_tickets=1` at 83–86c, late-window 20–21 ET away legs) are strong discovery-only hypotheses and must be forward-tested; do not treat them as proven edges. The 91c tick is the only one with independent-universe directional support, but its holdout was 6/7 (not supportive) and its Kalshi edge is small. Prior cautions (92–95c sub-band, spread/alt_spread, live/after-start, prop_ast, 80–83c) remain unconfirmed watch-list items.

## Candidate table (refill frozen rules: sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | KEEP: exact price 91c tick | 73 / 98.6% / 91.0% (+7.63c, p=0.0000) | F1 8 +9.00c, F2 30 +9.00c, F3 35 +6.14c; 2/2 stable | 7 / 85.7% / 91.0% (-5.29c, 6 games) | INCONCLUSIVE |
| NHL | KEEP: price=91c AND market=prop_pts AND side=no | 46 / 100.0% / 91.0% (+9.00c, p=0.0000) | F1 4, F2 28, F3 14; 2/2 stable | 0 / — / — (0 games) | INCONCLUSIVE |
| NHL | KEEP: n_tickets=1 AND price 0.83–0.86 | 104 / 95.2% / 84.1% (+11.08c, p=0.0000) | F1 11 +6.55c, F2 73 +11.75c, F3 20 +11.10c; 3/3 stable | 0 / — / — (0 games) | INCONCLUSIVE |
| NHL | KEEP: start hour ET 20–21 AND away team | 105 / 96.2% / 88.1% (+8.09c, p=0.0000) | F1 11 +9.36c, F2 57 +7.93c, F3 37 +7.95c; 3/3 stable | 6 / 100.0% / 89.8% (+10.17c, 5 games) | INCONCLUSIVE |
| NHL | KEEP: weekend AND price 0.86–0.89 | 63 / 96.8% / 87.2% (+9.63c, p=0.0040) | F1 27 +5.56c, F2 28 +12.71c, F3 8 +12.63c; 2/2 stable; 5 dates (44% on 11-28) | 0 / — / — (0 games) | INCONCLUSIVE |
| NHL | KEEP: n_tickets 2–3 AND model 90–95 | 87 / 98.9% / 90.6% (+8.28c, p=0.0000) | F1 15 +11.80c, F2 21 +10.95c, F3 51 +6.14c; 3/3 stable; 47% cal_p==price, 8 dates | 0 / — / — (0 games) | INCONCLUSIVE |
| NHL | KEEP: market=prop_pts AND price 0.83–0.86 (prior candidate, re-scored) | 127 / 92.1% / 84.1% (+7.99c, p=0.0007) | F1 15 +2.73c, F2 106 +9.23c, F3 6 -0.67c; 2/2 stable | 0 / — / — (0 games) | INCONCLUSIVE |
| NHL | AVOID: start hour ET 20–21 AND home team (uncorrected, not BH) | 113 / 80.5% / 87.2% (-6.65c, p=0.0772) | F1 5 (n<10, +12.40c), F2 62 -6.82c, F3 46 -8.48c; 2/2 valid folds same sign, stable | 4 / 100.0% / 90.3% (+9.75c, 4 games) | INCONCLUSIVE |

`price` = mean leg price (ask/price used by the prior lane); edge = mean(hit − price). Fold stability uses the prior definition: ≥2 valid folds (n≥10), all valid folds same sign as discovery, min |fold edge| ≥ 0.5c. Verdict rule (same as prior lane): holdout n≥10 and games≥3 required to score; CONFIRMED requires fold-stable discovery, discovery cluster p<0.05 and holdout same sign; otherwise NOT CONFIRMED; if holdout n<10 or games<3 → INCONCLUSIVE.

## Red-team of prior GB200-009 candidates (discovery-only checks, holdout not used for selection)

| Prior candidate | Original discovery | Check | Result |
|---|---|---|---|
| `prop_pts & model 90–95` | n=207, 95.7% vs 90.1%, +5.53c | `cal_p==price` fallback share / excluding fallback / excluding 2026-11-28 | 16.4% / n=173 +6.79c (p=0.0000) / n=147 +4.99c (p=0.0081) — survives, but Kalshi Points-NO contradicts (-0.90c) and holdout n=0 |
| `prop_pts & gap 5c+` | n=48, 97.9% vs 84.6%, +13.35c | date window | only 2026-11-21..12-02, 1 valid fold → fold-unstable |
| `prop_pts & band 83–86` | n=127, 92.1% vs 84.1%, +7.99c | split by `n_tickets` | `n_tickets=1`: n=77, 97.4%, +13.29c (p=0.0000); `n_tickets>1`: n=50, 84.0%, -0.16c (p=0.97) |
| `band86_89 & opp_b2b` | n=46, 97.8% vs 87.1%, +10.72c | excluding 2026-11-28 | n=20, 95.0% vs 86.9%, +8.15c (p=0.114); 56.5% of rows on 11-28 |
| own b2b / opp b2b | n=200 +4.71c / n=204 +4.99c | excluding 2026-11-28 | +3.83c (n=82, p=0.28) / +3.42c (n=85, p=0.33) — not robust |
| `rest>=3d & gap 0–2c` | n=121, 93.4% vs 89.7%, +3.71c | fallback share / excluding fallback | 62.8% fallback / n=45, 97.8%, +9.18c (p=0.0007) — fallback-contaminated |
| Role probe: `l10_mean>=1` | Dec 1–27 n=69, +7.68c | Dec 2–12 vs Dec 13–27 | H1 n=49 +10.10c (p=0.001) vs H2 n=20 +1.75c (p=0.79) — not stable |
| Role probe: `l10_rate 0.7–0.9` | Dec 1–27 n=154, +5.03c | Dec 2–12 vs Dec 13–27 | H1 n=85 +4.21c / H2 n=69 +6.04c — both positive (overlaps discovery) |
| Kalshi 85–95c Points NO | prior supporting scan | direct check | n=1058, hit 89.04% vs ask 89.94%, **-0.90c** (p=0.47); does not support a player-points NO edge |
| Kalshi 85–95c Spread 91–93 | prior 35/35 all hit | n<40 check | small-cell all-hit; keep as hypothesis only |
| Kalshi 93–95c ask | prior -3.34c | leave-one-game-out | -3.53c..-2.65c; watch-list caution, not BH |
| fs_parlay real-vig `player_points` NO | 2023-24 majority | side/season split | n=405, -3.18c (p=0.12); 2024-25+ n=14, -7.15c — contradicts keep signal |

## New discovery variants (1,007 variants, BH/Bonferroni applied)

- Families: `new_1way` (new dims: exact price tick, `n_tickets`, start hour ET, weekend, legs-per-game, schedule spot, side×band), `new_2way` (new × prior and new × new), `new_3way` (13 targeted prior triples + 6 new triples).
- Multiple testing: 1,007 variants with valid cluster p; BH q=0.10 → **43 pass**; Bonferroni 0.05/1007 → **14 pass**; candidate_pass (BH + fold-stable + usable + |edge|≥1.5c + n≥40 + games≥10) → **26**. All 26 candidates are keep cells; **no avoid cell passes BH or Bonferroni**.
- Main underlying signals behind the 26 candidates collapse to 5 distinct ideas: (1) exact 91c price tick (73 legs, +7.63c, 2/2 folds, Bonferroni); (2) `n_tickets=1 & band 83–86` (104, +11.08c, 3/3 folds, Bonferroni); (3) start ET 20–21 & away (105, +8.09c, 3/3 folds, Bonferroni); (4) weekend & band 86–89 (63, +9.63c, 5 dates only); (5) `n_tickets` 2–3 & model 90–95 (87, +8.28c, 47% fallback).
- Strongest uncorrected avoid hints (none BH): start ET 20–21 & gap 2–5c (n=42, -11.90c, p=0.040, fold-unstable), weekend & 80–83c (n=42, -19.19c, p=0.061, 2 dates), `n_tickets` 2–3 & band 83–86 (n=48, -9.25c, p=0.095, 3/3 same sign) — note the last is the mirror of the `n_tickets=1` keep cell.

## Holdout scoring (single pass, frozen before reading outcomes)

- Holdout: 42 legs, 17 games, 2 dates (2026-12-28/29); market mix: team_total 17, alt_spread 15, total 9, spread 1; **no player props**; model coverage 4/42. Baseline hit 90.5% vs price 90.3% (edge +0.17c, p=0.97).
- Refill frozen rules: **INCONCLUSIVE = 8, NOT CONFIRMED = 0, CONFIRMED = 0.** `price=91c` holdout n=7 (6 hits, 85.7% vs 91.0%, -5.29c); `start20_21_away` holdout n=6 (6 hits, 100.0% vs 89.8%, +10.17c); all other rules holdout n=0.
- Prior lane's 29 frozen rules were not re-selected here; their status in `GB200-009.md` remains (21 INCONCLUSIVE, 8 NOT CONFIRMED, 0 CONFIRMED).

## Data traps and caveats

1. **`cal_p == price` fallback:** 274/1,013 discovery rows (all 2026-12-11..12-22) have `cal_p` exactly equal to `price`, so `mp = cal_p.fillna(model_p)` equals the price and `gap = 0`. Any rule using model band / `gap >= 0` can be tautological on those rows; `n_tickets 2–3 & model 90–95` is 47% fallback and `rest>=3d & gap 0–2c` is 63% fallback. Gate model rules on a valid non-fallback model value.
2. **`n_tickets` is ticket-construction metadata** (how many tickets contain the leg), not a pregame market situation. `n_tickets=1 & band83–86` and `n_tickets 2–3` signals may not translate to a real-time keep/avoid filter without a proxy.
3. **Exact 91c tick** is a single price-grid cell; despite 15 dates and 43 games in discovery, a one-tick spike can reflect batch/placement microstructure. Kalshi 85–95c universe shows only a small +1.75c (p=0.32) at 91c; holdout 6/7 was not supportive. Treat as hypothesis.
4. **Date concentration:** b2b/opp_b2b (2026-11-28), weekend (5 dates), `n_tickets 2–3 & model` (2026-12-21) are concentrated; leave-one-date-out alone is not sufficient when the fold split aligns with the dominant date.
5. **Holdout coverage gap:** the 2-day holdout contains only game-level markets and 4 model rows, so prop-dependent rules are structurally INCONCLUSIVE, not proven.
6. **No sport pooling:** every analysis is NHL only. Supporting Kalshi / fs_parlay universes are reported separately and never pooled with real ticket legs.
7. **No synthetic-ask / maker ROI claims:** no ROI/EDGE=True claim is made; all numbers are mean(hit − price) on real-vig or real ticket legs. `fs_parlay_legs` was gated to `fair < ask` (real-vig) before use.
8. **Protected flag / period / spread size** remain untestable in NHL real legs (`prot` all False, `period` all full, `abs_spread` almost constant 1.5).

## Evidence / files

Work directory: `research/freebuff_runs/gb200_009_refill1_nhl_band_situations_work/`

| File | Content |
|---|---|
| `scan_refill.py`, `refill_scan_ledger.csv`, `refill_scan_meta.json`, `refill_scan.out` | New discovery scan: 1,007 variants, cluster p, date p, folds, BH/Bonferroni |
| `scan_refill.py` (red-team section), `redteam_checks.json` | Pre-specified red-team checks on prior candidates, role split, Kalshi and fs_parlay checks |
| `extra_checks.py`, `extra_checks.json`, `extra_checks.out` | 91c / new-candidate detail, price-cent and Kalshi ask-cent tables, fs_parlay side-fixed check |
| `freeze_holdout_refill.py`, `frozen_refill_rules.json`, `holdout_refill_eval.json`, `holdout_refill.out` | 8 refill rules frozen on discovery; single holdout scoring pass |

Inputs read (read-only): `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, `inputs/real_legs_preholdout.jsonl` (NHL rows only). Prior lane report `lane_reports/GB200-009.md` and runpod T1–T7 NHL sweep ledgers were read for coverage; no `.db` files opened, no live services or running processes touched, no bets/orders, no commits, no existing report overwritten. Existing report `GB200-009.md` is unchanged.

## Recommended next steps

1. Forward-test the 91c tick and 20–21 ET away rule on new slates (they are the two refill rules with holdout rows and broad date coverage). Require multi-week replication before use.
2. Re-express `n_tickets=1` as a pre-trade proxy (or treat it as a ticket-construction signal only); confirm whether the 83–86c edge exists for single-use legs in forward data.
3. Gate all model-band/gap rules on non-fallback model values (`cal_p != price`); re-scan model cells after excluding the 274 fallback rows.
4. Keep b2b/opp_b2b, weekend, `n_tickets 2–3 & model`, and 93–95c/spread cautions on the watch list only; none is confirmed.
5. Extend the holdout to slates that include player props and fresh model coverage before judging prop-dependent rules.

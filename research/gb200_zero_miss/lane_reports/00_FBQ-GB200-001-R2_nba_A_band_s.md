# GB200-001-R2 — NBA 80–95% band situations: refill pass 2

**Lane:** A_band_situations (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Scope:** NBA only (`sport == "nba"`), price band `0.80 <= price < 0.95` in real distinct Kalshi ticket legs. No other sport pooled.
- **Data:** `real_distinct_legs.parquet` — discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 dates**; holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**. Supporting quote universe `kalshi_legs_85_95.csv.gz` NBA: **13,615 quotes, 393 games, 55 dates** (2026-10-21..2026-12-26, no holdout rows).
- **Variant count:** **2,325 new filter variants** = **1,444 real-leg** (104 one-way new dimensions + 1,329 two-way new-dimension × key-dimension cells + 11 three-way pre-specified cells) + **881 Kalshi quote-universe** (46 one-way + 835 two-way) — plus **79 red-team diagnostics** (64 real-leg + 15 Kalshi). **Total logged tests = 2,404.** BH q=0.10 and Bonferroni applied within each new-variant family.
- **No new candidate filter is CONFIRMED.** Of 36 frozen new real-leg rules scored once on the holdout: **NOT CONFIRMED = 36, CONFIRMED = 0, INCONCLUSIVE = 0**. Of the 14 prior GB200-001 frozen rules re-scored: **NOT CONFIRMED = 12, INCONCLUSIVE = 2, CONFIRMED = 0** (unchanged from pass 1).
- **Multiplicity result (real legs):** **0 of 1,444** new real-leg variants pass BH q=0.10 with a usable feature and fold stability. The only 4 BH-pass rows (2 also Bonferroni) are the same missing-model artifacts seen in pass 1 — `total`/`team_total` with no model, 98–100% hit, concentrated on a few December dates; all are excluded as unusable. **0** pass discovery qualification (BH + fold-stable + n≥40 + ≥10 games + |edge| ≥1.5pp + usable).
- **Multiplicity result (Kalshi quotes):** **1 of 881** passes BH q=0.10 — `game depth 50+ AND quote 12h+` (n=30, hit 100% vs ask 94.9%, +5.1pp) — not fold-stable (1 valid fold) and no holdout. **0** pass qualification.
- **Strongest new discovery signals did not survive correction or reversed on holdout:**
  - `placed 1–2h before tip` (new finer lead-time bin): discovery n=665, hit 92.03% vs price 88.81% (**+3.22pp**, date+game cluster p=0.015, 3/3 folds); **holdout n=23, hit 82.61% vs price 90.09% (−7.48pp, 5 games) — reversed, NOT CONFIRMED**. The stronger sub-cell `1–2h AND price 0.89–0.92` (discovery +5.40pp, p=0.003, 3/3 folds) also reversed on holdout (n=10, hit 80.00% vs 90.50%, −10.50pp).
  - `start_rate 30–60% of last 10` (new finer role bin): discovery n=183, hit 80.87% vs 88.62% (**−7.74pp**, p=0.048, 3/3 folds); **holdout n=10, 10/10 hit (+9.80pp) — reversed, NOT CONFIRMED**. The 3-way `price 0.80–0.85 AND start_rate 0–50%` was −14.87pp (n=83, 3/3 folds, p=0.014) but had **0 holdout rows**.
  - `placed 21–23 ET` (late-night entry): discovery n=482, hit 83.20% vs 86.67% (**−3.47pp**, 2/2 folds, p=0.089); the sub-cell `21–23 ET AND price 0.80–0.83` was −12.90pp (n=91, 2/2 folds, p=0.035). **0 holdout rows** (no late-night placements in the 2 holdout dates), so untestable on holdout.
  - `price 0.87 AND side=no`: discovery n=126, +6.65pp (2/2 folds, p=0.0052); holdout n=5, 80.0% vs 87.0% (−7.0pp) — reversed.
- **Red-team of prior GB200-001 candidates:**
  - **Composite "drop all 8 prior avoid flags"** remains the strongest discovery signal: kept 887 legs, hit 92.78% vs price 89.25% (**+3.53pp**, p=0.0002, 3/3 folds), and robust to leave-one-game-out (worst **+3.36pp**) and leave-one-date-out (worst **+3.18pp**; top date share 19%). Holdout (frozen, n=42, 8 games): hit 95.24% vs 89.81% (**+5.43pp**, cluster p=0.149) — direction replicated but **NOT CONFIRMED** (small holdout). Drop-one-rule diagnostic: removing `prot` collapses the discovery edge to **+0.12pp**; removing `prop_pts/ast` collapses it to **−0.12pp**; removing `spread` leaves +2.75pp; removing `live` +1.51pp; removing `model<80` +1.72pp; removing `band 80–85` +0.88pp. The composite discovery edge is therefore concentrated in two avoid flags (`prot`, `prop_pts/ast`) plus `spread`, not spread across all eight.
  - **`prot` is not purely a late-December date effect:** within Dec 21–27 only, prot legs are **−3.63pp** (n=787, p=0.024) vs unprot **+0.24pp** (n=965) on the same dates. However the flag only exists meaningfully from Dec 21, so fold stability is untestable, and holdout reversed to **+2.86pp** (n=138) — **NOT CONFIRMED**.
  - **Prior BH-passing keep cells hold up on discovery robustness checks but remain tiny on holdout:** `price 0.92–0.95 AND mp 0.80–0.85` (n=93, +5.98pp) has LOGO worst +5.91pp, LODO worst +5.59pp; holdout n=9 (100%) → **INCONCLUSIVE**. Its edge is not purely a `cal_p`/`model_p` fill artifact (model-only: n=67, +4.01pp, p=0.048; cal-only: n=36, +7.33pp but 50% of legs on one date); widening the price band to 0.91–0.95 cuts edge to +1.95pp (p=0.39). `price 0.89–0.92 AND gap 2–5pp` (n=57, +8.44pp) has LOGO worst +8.30pp, LODO worst +7.62pp but top date share 35%; the same gap condition across the whole band is only +0.78pp (p=0.77), so it is price-band-specific; holdout n=2 (100%) → **INCONCLUSIVE**.
  - **Live legs are not uniformly bad by market:** live `prop_3pt` is −12.02pp (n=57, p=0.076), live `prop_reb` −3.89pp, live `prop_ast` −3.21pp, but live `prop_pts` is **+1.23pp** (n=105), and pregame `prop_pts` is −2.84pp. Avoid-live remains only a weak caution.
  - **Model disagreement (`mp < 0.80`) is worse than model 80–85 on the same covered rows:** −3.20pp vs −0.58pp; but fold F1 is only −0.31pp and holdout n=7 reversed → **NOT CONFIRMED**. Missing-model rows are +2.26pp discovery but −1.49pp holdout (n=71) — an artifact, not a signal.
  - **The 80–85% sub-band weakness is mostly props:** props −2.68pp (n=576, 3/3 folds, p=0.15); game lines (total/spread/ML) −0.54pp (n=210). Excluding `prop_pts/ast`, 80–85 is only −0.79pp (p=0.68). So "avoid the whole 80–85 band" is not supported; the caution is concentrated in low-price props (especially pts/ast).
  - **New dimension `n_tickets` (ticket popularity) has no signal:** n=1 −0.39pp, n=2 −0.15pp, n=3 −1.42pp, n=4–5 +0.04pp, n=6+ +1.51pp (1 valid fold, p=0.72; holdout n=60 +6.35pp but discovery not qualified → NOT CONFIRMED). Small-slate/hour/role-delta/season-minimum bins likewise showed no BH-surviving cell.
  - **Kalshi 85–95 quote universe red-team — most "overpricing" is bid–ask spread cost, not probability error:** overall edge vs ask **−1.17pp** (p=0.020) but edge vs mid only **−0.14pp** (p=0.72). `Spread` is **−2.60pp vs ask but −1.80pp vs mid** (p=0.070); ask 0.93–0.95 is −1.78pp vs ask, −0.74pp vs mid; ask 0.95 is −2.07pp vs ask, −1.06pp vs mid; width ≤1c is −1.60pp vs ask, −1.10pp vs mid (p=0.054); width ≥3c is −1.80pp vs ask but **+0.12pp vs mid** (p=0.87). So wide-quote "overpricing" is spread, not a mispriced probability. The one positive cell that survives vs mid is `3PM side=yes` (+2.86pp vs ask, **+3.98pp vs mid**, p=0.006; n=415, only Dec dates, not BH-corrected) — a hypothesis only, no holdout rows.

## Candidate filters (discovery-selected; frozen before the single holdout scoring pass)

Discovery edges are `hit − price` (1pp = 1c). Fold stability = 3 chronological discovery folds (F1 2026-10-21..11-13, F2 11-14..12-03, F3 12-08..12-27), valid fold n≥10, all valid folds same sign, min |edge| ≥0.5pp. Holdout = `is_holdout==1` (2026-12-28/29), scored once after freezing (`frozen_rules.json` SHA-256 `96064e2f…bbb689`). Verdict rule: discovery n<20 → INCONCLUSIVE; fails BH or fold stability → NOT CONFIRMED; qualified but holdout n<10 or <3 games → INCONCLUSIVE; qualified and holdout same sign with n≥10, ≥3 games → CONFIRMED; opposite sign → NOT CONFIRMED.

| Sport | Rule | Discovery n / hit / price | Discovery edge | Fold stability | Holdout n / hit / price | Holdout edge | Verdict |
|---|---|---:|---:|---|---:|---:|---|
| NBA | placed 1–2h before tip (`f_leadfine=1-2h`) | 665 / 92.03% / 88.81% | +3.22pp | 3/3 stable | 23 / 82.61% / 90.09% | −7.48pp | **NOT CONFIRMED** |
| NBA | placed 1–2h AND price 0.89–0.92 | 201 / 95.52% / 90.12% | +5.40pp | 3/3 stable | 10 / 80.00% / 90.50% | −10.50pp | **NOT CONFIRMED** |
| NBA | start_rate 30–60% of last 10 | 183 / 80.87% / 88.62% | −7.74pp | 3/3 stable | 10 / 100.00% / 90.20% | +9.80pp | **NOT CONFIRMED** |
| NBA | price 0.80–0.85 AND start_rate 0–50% | 83 / 67.47% / 82.34% | −14.87pp | 3/3 stable | 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | placed 21–23 ET (late-night entry) | 482 / 83.20% / 86.67% | −3.47pp | 2/2 stable | 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | placed 21–23 ET AND price 0.80–0.83 | 91 / 68.13% / 81.03% | −12.90pp | 2/2 stable | 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | placed 21–23 ET AND prop_reb | 83 / 78.31% / 86.78% | −8.47pp | 2/2 stable | 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | price exactly 0.87 AND side NO | 126 / 93.65% / 87.00% | +6.65pp | 2/2 stable | 5 / 80.00% / 87.00% | −7.00pp | **NOT CONFIRMED** |
| NBA | spread 5–8 AND price 0.80–0.83 | 60 / 88.33% / 80.95% | +7.38pp | 3/3 stable | 2 / 50.00% / 86.00% | −36.00pp | **NOT CONFIRMED** |
| NBA | price exactly 0.80 AND side NO | 52 / 71.15% / 80.00% | −8.85pp | 2/2 stable | 1 / 100.00% / 80.00% | +20.00pp | **NOT CONFIRMED** |
| NBA | n_tickets ≥6 | 188 / 91.49% / 89.98% | +1.51pp | 1/1 (not stable) | 60 / 98.33% / 91.98% | +6.35pp | **NOT CONFIRMED** |
| NBA | player has 1 band leg in game | 1,504 / 89.56% / 88.49% | +1.07pp | 3/3 stable | 91 / 94.51% / 90.73% | +3.78pp | **NOT CONFIRMED** |
| NBA | role delta l5 − season minutes 0–2 AND price 80–83 | 75 / 86.67% / 81.08% | +5.59pp | 2/2 stable | 0 / n/a / n/a | n/a | **NOT CONFIRMED** |
| NBA | mp missing (model coverage gap) | 618 / 90.94% / 88.68% | +2.26pp | 2/2 stable | 71 / 88.73% / 90.22% | −1.49pp | **NOT CONFIRMED** |
| NBA | prior: price 0.92–0.95 AND mp 0.80–0.85 | 93 / 98.92% / 92.95% | +5.98pp | 3/3 stable; BH pass | 9 / 100.00% / 92.78% | +7.22pp | **INCONCLUSIVE** |
| NBA | prior: price 0.89–0.92 AND (mp−price) 2–5pp | 57 / 98.25% / 89.81% | +8.44pp | 2/2 stable; BH pass | 2 / 100.00% / 90.50% | +9.50pp | **INCONCLUSIVE** |
| NBA | prior: composite (drop all avoid-flagged legs; kept subset) | 887 / 92.78% / 89.25% | +3.53pp | 3/3 stable; discovery p=0.0002 | 42 / 95.24% / 89.81% | +5.43pp | **NOT CONFIRMED** |

Notes: all 36 frozen new real-leg rules are NOT CONFIRMED (verdict counts 36 NOT CONFIRMED / 0 CONFIRMED / 0 INCONCLUSIVE). The 14 prior frozen rules re-score as 12 NOT CONFIRMED / 2 INCONCLUSIVE / 0 CONFIRMED. Holdout baseline: 240 legs / 10 games, hit 92.08% vs price 90.27% (**+1.82pp**, cluster p=0.587) — the holdout score is high and tiny, so holdout n<10 rules are inconclusive rather than confirmatory.

## Supporting: Kalshi 85–95 quote universe (discovery only, no holdout rows)

New quote-universe dimensions tested: finer quote timing, finer bid–ask width, relative width, exact ask levels, game quote depth, slate size, stat×side family (881 variants). BH q=0.10 passes **1** variant: `game depth ≥50 AND quote ≥12h` (n=30, hit 100% vs ask 94.9%, +5.1pp; edge vs mid +5.72pp) — 1 valid fold, n=30, **not fold-stable, no holdout, rejected**. Top non-BH fold-stable cells are all unqualified (e.g. `4–12h quote` n=513, −5.47pp vs ask, 3/3 folds, p=0.043; `2–4h AND side=yes` n=116, −10.79pp, 2/2 folds). Because the universe has no rows on/after 2026-12-28 and most quote features do not map to real ticket legs, these remain discovery-only warnings and are **INCONCLUSIVE / NOT CONFIRMED**, not ladder rules.

## Data traps and caveats

1. **Holdout is tiny and high-scoring:** 240 legs, 10 games, 2 dates; any rule with holdout n<10 is INCONCLUSIVE. Holdout outcomes are the same 2026-12-28/29 rows as pass 1.
2. **New "extract-context" dimensions (`n_tickets`, game leg counts, slate size, placement order) are capture-time context, not strictly pregame-known in live deployment** — use them as diagnostics, not deployable filters. No new variant using them survived qualification.
3. **Coverage-driven artifacts:** `injury_status` exists only Dec 25–29; `proj_min_logged` only 5 dates; missing `model_p` on totals is concentrated late December. All such cells are flagged/time-confounded and excluded from promotion.
4. **Date-clustering:** all inference uses the larger of game-cluster and date-cluster p-values; composite and keep-cell robustness shown with leave-one-game-out and leave-one-date-out.
5. **Holdout-like past patterns keep reversing:** `prot`, `start_rate sometimes`, `live/after-start`, `prop_pts/ast`, `model<80`, and the new `1–2h`/`start_rate 30–60%` cells all reversed on the Dec 28–29 holdout. Treat the discovery avoid list as risk cautions only.
6. **No synthetic-zero-vig claims:** all edges use real Kalshi ticket prices or real Kalshi 85–95 asks; no `translated_main_fair` (fair==ask) rows used; no maker-priced ROI/EDGE claim (maker fill simulator not applicable). FS historical rows were not needed for new claims.
7. **Sport pooling:** none — all analyses are NBA only. No `.db` files opened; derived extracts read-only.

## Bottom line for the 4:30 AM ladder

No NBA 80–95% situation filter is confirmed after refill pass 2. The band remains close to fairly priced (discovery −0.33pp; holdout +1.82pp). The only robust multi-check discovery construct is still the prior composite avoid list (kept +3.53pp, LOGO +3.36pp, LODO +3.18pp; holdout +5.43pp n=42, p=0.149), with its discovery edge driven mainly by `prot` and `prop_pts/ast` (plus `spread`). Use the avoid flags as soft risk cautions, not as proven edges, and do not deploy the new `1–2h` / late-night / starter-rate filters — they either reversed on holdout, had zero holdout rows, or failed multiplicity.

## Evidence / files

Work directory: `research/freebuff_runs/00_FBQ-GB200-001-R2_work/`

| File | Content |
|---|---|
| `refill_defs.py` | NBA-only loaders, new feature bins, cluster game/date stats, fold and BH helpers |
| `scan_refill.py`, `real_refill_ledger.csv`, `real_redteam_diagnostics.csv`, `kalshi_refill_ledger.csv`, `discovery_summary.json`, `discovery_stdout.txt` | Discovery scan (1,444 new real-leg + 881 new Kalshi variants; 79 red-team diagnostics), BH/Bonferroni, folds, LOGO/LODO |
| `frozen_rules.json`, `frozen_rules.sha256` | Frozen discovery-selected rule set (36 new real-leg rules, Kalshi diagnostics, SHA-256) |
| `holdout_refill.py`, `holdout_refill_eval.json`, `holdout_stdout.txt` | Single holdout scoring pass (new rules + prior 14 rules + composite) |

Inputs read (read-only): `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`. No `.db` files opened, no live services or running processes touched, no bets/orders, no commits. No prediction dumps created; only compact ledgers, JSON, markdown, and scripts remain.

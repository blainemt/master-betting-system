#!/usr/bin/env python3
"""Build GB200-017-R2 NCAAB A_band_situations lane report from frozen ledgers."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-017-R2_ncaab_A_band_work'
OUT = ROOT / 'research/gb200_zero_miss/lane_reports/GB200-017-R2.md'
if OUT.exists():
    raise SystemExit('REFUSING TO OVERWRITE existing report: %s' % OUT)

flt = pd.read_csv(WORK / 'final_ledger_filters.csv')
allf = pd.read_csv(WORK / 'final_ledger.csv')
rt = pd.read_csv(WORK / 'redteam_analysis.csv')
summ = json.loads((WORK / 'discovery_summary.json').read_text())
hsum = json.loads((WORK / 'holdout_summary.json').read_text())
fz = json.loads((WORK / 'frozen_rules.json').read_text())


def pct(x):
    if pd.isna(x):
        return 'n/a'
    return '%.2f%%' % (100.0 * x)


def pp(x):
    if pd.isna(x):
        return 'n/a'
    return '%+.2fpp' % (100.0 * x)


def fmt_edge(x):
    if pd.isna(x):
        return 'n/a'
    return '%+.2fpp' % (100.0 * x)


# qualified table rows
q = flt[flt['disc_qualified'].fillna(False)].copy()
q = q.sort_values(['verdict', 'p_cons', 'universe'])
lines = ['| Sport | ID | Univ | Rule | Disc n | Disc hit | Disc price | Disc edge | Folds | Hold n | Hold hit | Hold price | Hold edge | Hold src | Verdict |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for _, r in q.iterrows():
    fs = 'n/a'
    if pd.notna(r.get('folds_same')):
        fs = '%d/%d' % (int(r['folds_same']), int(r['folds_valid']))
    lines.append('| NCAAB | %s | %s | %s | %d | %s | %.3f | %s | %s | %s | %s | %s | %s | %s | **%s** |' % (
        r['id'], r['universe'], r['rule'], int(r['disc_n']), pct(r['disc_hit']),
        r['disc_price'], fmt_edge(r['disc_edge']), fs,
        ('%d' % int(r['hold_n'])) if pd.notna(r['hold_n']) else 'n/a',
        pct(r['hold_hit']) if pd.notna(r['hold_hit']) else 'n/a',
        ('%.3f' % r['hold_price']) if pd.notna(r['hold_price']) else 'n/a',
        fmt_edge(r['hold_edge']) if pd.notna(r['hold_edge']) else 'n/a',
        r['hold_source'], r['verdict']))
qual_table = '\n'.join(lines)

# red-team table
rlines = ['| RT ID | Rule | Disc n | Hit | Ask | Edge vs ask | Edge vs mid | Edge vs bid | LOO neg frac | LOO range | Excl Dec-26 edge | U3 hold n / edge |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|']
for _, r in rt.iterrows():
    loo = 'n/a'
    if pd.notna(r.get('loo_min')):
        loo = '%s to %s' % (fmt_edge(r['loo_min']), fmt_edge(r['loo_max']))
    u3 = 'n/a'
    if pd.notna(r.get('u3_hold_n')):
        u3 = '%d / %s' % (int(r['u3_hold_n']), fmt_edge(r['u3_hold_edge']))
    rlines.append('| %s | %s | %d | %s | %.3f | %s | %s | %s | %s | %s | %s | %s |' % (
        r['id'], r['rule'], int(r['n']), pct(r['hit']), r['ask'],
        fmt_edge(r['edge_ask']), fmt_edge(r['edge_mid']), fmt_edge(r['edge_bid']),
        ('%.2f' % r['loo_frac_neg']) if pd.notna(r.get('loo_frac_neg')) else 'n/a',
        loo,
        fmt_edge(r['excl_dec26_edge']) if pd.notna(r.get('excl_dec26_edge')) else 'n/a',
        u3))
rt_table = '\n'.join(rlines)

vc = hsum['verdict_counts']
n_filter = int(flt['row_type'].eq('filter').sum())
n_rt = int((allf['row_type'] == 'redteam').sum())
n_c = int((allf['row_type'] == 'contrast').sum())
total_tests = n_filter + n_rt + n_c

report = f"""# GB200-017-R2 — GB-200 zero-miss refill pass 2: A_band_situations (NCAAB, 80–95% band)

**Lane:** A_band_situations (NCAAB only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Scope:** NCAAB only. Four NCAAB universes, never pooled. This pass tests **NEW variants** and **red-teams R1**; it does not repeat R1 tests.
- **U1 (real Kalshi 85–95c pregame asks, `kalshi_legs_85_95.csv.gz` NCAAB):** 17,478 legs, 179 dates, 3,012 games (2025-11-03..2026-12-23). Hit 88.61% vs ask 90.53% (**−1.91pp**). No own holdout rows; market/side/price/line rules are scored on the **U3 holdout proxy** (Dec 28–29).
- **U2 (real distinct CBB ticket legs, `real_distinct_legs.parquet`, price 0.80–0.95):** discovery 507 legs / 14 dates / 206 games, hit 86.59% vs price 89.21% (**−2.63pp**); holdout 214 legs / 1 date (2026-12-29) / 49 games, hit 89.72% vs price 90.50% (**−0.78pp**).
- **U3 (NEW: NCAAB model-priced legs, `research/gb200_zero_miss/ncaab/oos_priced_legs.parquet` + `holdout_priced_legs.parquet`, real Kalshi shadow quotes, 0.80–0.95):** discovery 5,532 legs / 16 dates (Dec 1–16) / 517 games, hit 87.31% vs ask 88.67% (**−1.36pp**); holdout 885 legs / 2 dates (Dec 28–29) / 79 games, hit 88.25% vs ask 88.56% (**−0.31pp**). Model `p_raw`/`p_cal` recomputed from the frozen NCAAB fit (`ncaab_calib_oos.json`); formula reproduces stored holdout p exactly (max diff 0.0). `min_games` for holdout mapped from shared `fc_finals.parquet` (matches discovery 100%).
- **FS (supporting only, `fs_parlay_legs.parquet` NCAAB ML YES 80–95, `book_game_contract` real-vig fair, ask):** 2,801 legs, 2 seasons (2024-25, 2025-26), hit 86.11% vs ask 87.69% (fair 83.73%). **Not real Kalshi asks; no ROI/EDGE claim.**
- **Variant count:** **{total_tests} formal tests** = **{n_filter} filter variants** (58 U1 + 53 U3 + 18 U2 + 17 FS) + **{n_rt} red-team diagnostics** + **{n_c} contrasts**. BH q=0.10 passes **35 filters** (46 tests globally incl. red-team); **Bonferroni 0.05/{total_tests} (alpha 0.000316) passes 0** (bootstrap floor p=0.0005). **Discovery qualification** (n≥20 + BH q≤0.10 + fold stability) selects **30 filters: 29 negative-edge AVOID, 1 positive-edge KEEP (U3R2-10).**
- **Verdicts ({n_filter} filters):** **{vc.get('CONFIRMED', 0)} CONFIRMED (all AVOID / negative-edge)**, **{vc.get('INCONCLUSIVE', 0)} INCONCLUSIVE**, **{vc.get('NOT CONFIRMED', 0)} NOT CONFIRMED**, **0 positive-edge CONFIRMED**.
- **The only discovery-qualified positive-edge candidate FAILED holdout.** `U3R2-10 Spread side YES & ask 0.90–0.95`: discovery n=116, hit 98.28% vs ask 92.53% (**+5.75pp**, p=0.001, BH q=0.0086, folds 3/3) → holdout n=62, hit 88.71% vs ask 92.50% (**−3.79pp**) = **NOT CONFIRMED**. Treat the `spread side YES` positive lead as a discovery artifact until new data replicates it.
- **New confirmed AVOID slices (all sign-replicated on holdout):** **ask exactly 0.90** (large, holdout −7.19pp), **ask exactly 0.94**, **Spread line ≥15 & 0.90–0.95 & side NO**, **Spread line ≥22 & 0.90–0.95**, **Total line ≥150 & 0.90–0.95** (with and without side NO), and **Team min_games ≤5** (HOLD-OUT ATTENUATED, see below).
- **`U3R2-26 Team min_games ≤5` (D1 vs non-D1 / low-prior-games games) is CONFIRMED by sign but severely attenuated:** discovery n=87, hit 60.92% vs 87.28% (**−26.36pp**, 3/3 folds) → holdout n=124, hit 86.29% vs 87.06% (**−0.77pp**). The holdout slice is mostly `min_games` 0–1 (D1 vs small schools). Still a valid AVOID warning, but do not expect the discovery −26pp magnitude.
- **Red-team of R1 CONFIRMED AVOID rules (U1R-08/10/12):** the negative edge **vs ask** is robust (leave-one-date-out negative 100%, negative excluding Dec 2026, negative in 2026-27, negative on U3 holdout −1.46pp to −3.68pp). **But it is mostly a bid–ask spread effect:** vs **mid** the edge is only **−0.95pp / −0.25pp / −0.50pp**, and vs **bid** it is **+0.93pp / +1.91pp / +1.44pp**. For `U1R-10`, narrow quotes ≤2c are not BH-significant (−1.36pp, p=0.158); wide quotes ≥6c carry the edge (−5.85pp vs ask, +1.49pp vs mid). This is an **accuracy vs ask** statement only — **not** a maker ROI/EDGE claim (no maker fill simulation run; do not treat hit>bid as profit).
- **New U1 negative dimensions** (all discovery-qualified, holdout unavailable because U3 holdout lacks bid/width/timing/month fields, so INCONCLUSIVE): bid ≤0.80 (−7.29pp), wide quote ≥6c & Spread (−6.35pp), bid 0.80–0.84 (−2.07pp), quote width 3–5c (−2.10pp), weekday/weekend, November, 15–60m quote windows, games quoting both Spread and Total. These are consistent with generic ask overpricing, strongest on wide/low-bid quotes.
- **U3 model-gap signals did not confirm:** cal gap ≤−0.03 was −2.46pp in discovery but **+3.77pp** on holdout; raw gap >+0.03 was −2.15pp and −3.96pp (not BH/fold qualified); model cal/raw gap ≥0 did not produce a positive KEEP.
- **U2 new variants:** `lead present & Total` was −10.36pp discovery (n=177, p=0.005, 3/3 folds) but **+5.20pp** on holdout (n=35) = NOT CONFIRMED. Alt spread ≥0.90 +3.97pp discovery failed BH (q=0.129) and reversed on holdout (−1.31pp).
- **FS supporting features:** no FS variant qualified. Best was `away continuity <=0.2` −3.26pp (p=0.015, folds 2/2), NOT CONFIRMED (no FS holdout; supporting only, fair-derived).
- **Data gaps (untestable, not negative findings):** in U2 NCAAB `rest_days`, `b2b`, `opp_b2b`, `abs_spread`, `base_l5_min`, `base_l10_min`, `base_start_rate_l10`, `act_*`, `home_away`, `blowout20`, `game_margin` are 100% NULL; `prot` is all False; period is 716 full vs 5 half. U1 has no player/minutes/rest/b2b/spread-size (game lines only). FS NCAAB `f_rest`, `f_b2b`, `f_abs_spread`, `f_total` are NULL. U3 has `min_games` and model margin/total magnitudes but no rest/b2b/minutes/protected/live. **Role/minutes, rest, back-to-back, protected flag remain untestable in the NCAAB extracts.** Model-minus-price gap is testable only in U3 (ML/spread/total). Live is testable only in U2 discovery (no live rows in holdout).

## Candidate filters (30 discovery-qualified, frozen before holdout, scored once)

Holdout sources: U1 rules → **U3 holdout proxy** (2026-12-28..29, 885 band legs) where the field maps; `none` = field absent → INCONCLUSIVE. U2 → U2 holdout; U3 → U3 holdout. Fold stability = same-sign folds / valid folds (U1 needs ≥3 valid and same≥valid−1; U2/U3 ≥2 valid and all same; FS 2/2).

{qual_table}

**Verdict rule:** CONFIRMED = discovery-qualified (n≥20, BH q≤0.10, fold-stable) AND holdout n≥20 AND holdout edge same sign as discovery. NOT CONFIRMED = qualified but holdout sign reverses or holdout n<20 when field exists. INCONCLUSIVE = discovery n<20 or failed qualification or no holdout field.

## Red-team of R1 confirmed AVOID rules and quote-width structure

{rt_table}

Key reading of the red-team:
- **Ask-edge is not mid-edge.** R1's "AVOID spread ≥15 / spread NO & ask 0.90–0.95" is robust versus the **ask**, but the average leg is priced near its **mid**. The negative ask-edge largely equals half the bid–ask spread plus a wide-quote penalty.
- **Quote width matters.** For `Spread ≥15 & 0.90–0.95`, narrow quotes ≤2c: −1.36pp vs ask (p=0.158, not BH-significant); wide quotes ≥6c: −5.85pp vs ask and +1.49pp vs mid. The wide-quote slice is overpriced even against mid (accuracy view).
- **Season replication:** all three R1 rules are negative in 2026-27 (BH-significant); 2025-26 subsets are negative for U1R-10/U1R-12 (small n, not BH) and slightly positive for U1R-08 (n=48).
- **Removing ask 0.95** leaves `U1R-10` at −2.10pp (n=1379), so it is not only the 0.95 price point.

## New positive/negative leads and their status

- `U3R2-10 Spread side YES & ask 0.90–0.95` — discovery +5.75pp (n=116, 98.28% hit) → holdout −3.79pp (n=62). **NOT CONFIRMED.**
- `U3R2-06 Spread & side YES` (all prices 0.80–0.95) — discovery +2.81pp (n=273, p=0.249) → holdout +0.87pp (n=130). Same sign but **not significant, not qualified**.
- `U3R2-16 Game ML & ask 0.90–0.95` — discovery +2.78pp (n=78, not significant) → holdout +6.44pp (n=18, below n=20 gate). **NOT CONFIRMED.**
- `U2R2-07 Alt spread & price ≥0.90` — discovery +3.97pp (n=113, p=0.037, fails BH q=0.129) → holdout −1.31pp (n=68). **NOT CONFIRMED.**
- `U1R2-31 Calendar month March` — discovery +6.63pp (n=164, p=0.004) but only 1 valid fold (fails fold stability) and no holdout field. **NOT CONFIRMED.**
- `U2R2-18 Lead present & Total` — −10.36pp discovery (n=177) → +5.20pp holdout (n=35). **NOT CONFIRMED.**
- `U3R2-19 Model cal_p − ask ≤ −0.03` — −2.46pp discovery (n=2382) → +3.77pp holdout (n=385). **NOT CONFIRMED.**

## Method and files

- Discovery scan: `research/freebuff_runs/00_FBQ-GB200-017-R2_ncaab_A_band_work/r2_discovery.py`; frozen rules hash `{hsum['frozen_sha256']}` (frozen before holdout scoring).
- Holdout scoring: `r2_holdout.py`; full ledgers: `discovery_ledger_filters.csv`, `discovery_ledger_contrasts.csv`, `final_ledger_filters.csv`, `final_ledger_contrasts.csv`, `redteam_analysis.csv`, `discovery_summary.json`, `holdout_summary.json`.
- Bootstrap: 2,000 cluster-bootstrap draws by game and by date; conservative p = max of cluster p-values. BH q=0.10 applied across all non-contrast tests (filters+red-team) and separately across filters only; Bonferroni alpha = 0.05/{total_tests}.
- Holdout discipline: all discovery rows dated < 2026-12-28; holdout rows dated ≥ 2026-12-28. No tuning after holdout scoring.
- No database files were opened or modified. No bets or trading APIs. No git commit/push. No maker ROI/EDGE claims; maker fill simulator not run because no maker-priced ROI/EDGE claim is made.

**Total variant count: {total_tests} formal tests = {n_filter} filters + {n_rt} red-team diagnostics + {n_c} contrasts. CONFIRMED {vc.get('CONFIRMED', 0)} (all AVOID) · INCONCLUSIVE {vc.get('INCONCLUSIVE', 0)} · NOT CONFIRMED {vc.get('NOT CONFIRMED', 0)} · positive-edge CONFIRMED 0.**
"""

OUT.write_text(report)
print('wrote', OUT, 'bytes', len(report))
print('qualified', len(q), 'verdicts', vc, 'total tests', total_tests)

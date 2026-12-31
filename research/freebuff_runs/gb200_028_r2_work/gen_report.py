#!/usr/bin/env python3
"""Generate GB200-028-R2 markdown report from compact ledger outputs."""
import json, math
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_028_r2_work/out'
REP = ROOT / 'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-028-R2_nfl_D_correlation.md'

L = pd.read_csv(OUT / 'gb200_028_r2_ledger.csv')
HE = json.load(open(OUT / 'gb200_028_r2_holdout_ext.json'))
S = json.load(open(OUT / 'gb200_028_r2_summary.json'))

def pct(x):
    if pd.isna(x):
        return '—'
    return f'{x:.4f}'

def edge_pp(x):
    if pd.isna(x):
        return '—'
    return f'{x*100:+.2f}'

def nfmt(x):
    if pd.isna(x):
        return '—'
    return f'{int(x)}'

def row_md(r):
    univ = r['universe']
    rule = str(r['rule'])
    fam = r['family']
    if fam in ('did_pair', 'pricing_regression', 'pricing_descriptive'):
        if fam == 'pricing_descriptive':
            disc = f"n={nfmt(r['n'])}; median={r['edge']:.8f}"
        elif fam == 'pricing_regression':
            disc = f"n={nfmt(r['n'])}; coef={r['edge']:.3f}"
        else:
            disc = f"n={nfmt(r['n'])}; diff={edge_pp(r['edge'])}pp"
        hit = '—'; price = '—'; fold = str(r['fold_pass']) if str(r['fold_pass']) != 'nan' else '—'
    elif 'brier_gain' in rule:
        disc = f"n={nfmt(r['n'])}; brier_gain={r['edge']:+.5f}"
        hit = '—'; price = '—'; fold = str(r['fold_pass'])
    else:
        disc = nfmt(r['n']); hit = pct(r['hit']); price = pct(r['price'])
        fold = str(r['fold_pass'])
    hold_n = nfmt(r['holdout_n']) if 'holdout_n' in r and pd.notna(r['holdout_n']) else '—'
    hold_hit = pct(r['holdout_hit']) if 'holdout_hit' in r and pd.notna(r['holdout_hit']) else '—'
    hold_price = pct(r['holdout_price']) if 'holdout_price' in r and pd.notna(r['holdout_price']) else '—'
    verdict = str(r['verdict'])
    reason = str(r['verdict_reason']) if pd.notna(r['verdict_reason']) else ''
    if reason and verdict not in ('CONFIRMED',):
        verdict_s = f'{verdict} ({reason})'
    elif verdict == 'CONFIRMED':
        verdict_s = f'CONFIRMED ({reason})'
    else:
        verdict_s = verdict
    if univ == 'real_preholdout':
        hold_n = hold_hit = hold_price = 'n/a (no row >=2026-12-28)'
    if univ in ('hist_altmain', 'hist_main_triples', 'kalshi85'):
        hold_n = hold_hit = hold_price = 'n/a (no holdout rows)'
    return f"| NFL | {univ} | `{rule}` | {disc} | {hit} | {price} | {fold} | {hold_n} | {hold_hit} | {hold_price} | {verdict_s} |"

# candidate tables by universe
groups = [
    ('A. FS historical ALT lines (fair-product baseline; no ROI claim)', ['hist_altmain'], 'hist_altmain'),
    ('B. FS historical main-line 3-leg triples', ['hist_main_triples'], 'hist_main_triples'),
    ('C. Kalshi 85-95 (pregame, no holdout rows)', ['kalshi85'], 'kalshi85'),
    ('D. real_legs_preholdout NFL tickets (Dec 6-27, no holdout rows)', ['real_preholdout'], 'real_preholdout'),
    ('E. real_distinct band 80-95 new colleague rules (holdout = Dec 28, 28 band legs, 1 game)', ['real_distinct'], 'real_distinct'),
    ('F. Combo receipts (posted multiple vs fill; 0 new NFL rows on Dec 29)', ['real_combo_receipts'], 'real_combo_receipts'),
]

counts = L.groupby('universe').size().to_dict()
tested_counts = L[L['tested'] == True].groupby('universe').size().to_dict()
bh_pass_n = int(L['bh_pass'].sum())
m = int(S['n_tested_new'])
verdicts = S['verdicts']

parts = []
parts.append(f"""# GB200-028-R2 — NFL D_correlation (Refill Pass 2)

**Report ID:** `00_FBQ-GB200-028-R2_nfl_D_correlation`
**Lane:** GB200-028 (NFL D_correlation) · **Refill pass 2** · **Sport:** NFL only — never pooled with other sports
**Date:** 2026-12-30 PT
**Status:** Research only. No bets, no orders, no DB writes, no live-system edits, no git commit/push.
**Prior work read:** `lane_reports/GB200-028.md` (pass 1, 250 variants), `lane_reports/00_FBQ-GB200-004-R2_nba_D_correlation.md`, `00_FBQ-GB200-012-R2_nhl_D_correl.md`, `00_FBQ-GB200-020-R2_ncaab_D_corr.md`, `00_FBQ-GB200-036_ncaaf_D_correla.md`, `GB200-025-R1.md` + `gb200_025_final_ledger.csv` (139 rules), `GB200-026-R1.md` + `refill1_*_ledger.csv`, `GB200-027.md`, `GB200-029_refill1.md`, `outputs/leg_filter_scan_nfl.csv`, `outputs/leg_filter_stability_discovery.csv`, `outputs/leg_filter_eval.json`, and the wave sweep summaries.
**Work dir:** `research/freebuff_runs/gb200_028_r2_work/` (script `gb200_028_r2.py`, compact outputs `out/gb200_028_r2_ledger.csv`, `out/gb200_028_r2_ledger.jsonl`, `out/gb200_028_r2_summary.json`, `out/gb200_028_r2_holdout_ext.json`, `run.log`).
**No identical test repeated:** every tested rule in this pass is a new variant (series-split ladder red-team, alt-line ladders/DiD, 3-leg triples, preholdout ticket universe, new colleague splits, new pricing regressions). The one pass-1 Kalshi rule re-run is kept as an untested replication anchor (`k85:spss_pass1_statfamily_anchor`, n=6,868, joint 0.8605, price 0.8253, edge +3.52pp) and is excluded from the new BH family.

## Summary

- **Variant count.** **75 new tested variants** (plus 1 descriptive check and 9 non-tested anchors/small cells = 85 ledger rows; `m=75` in the BH family). **BH q=0.10 passes 34/75**; **Bonferroni 0.10/75 passes 23**, **0.05/75 passes 22**. Verdicts: **1 CONFIRMED (sign only, 1-game holdout)**, **44 NOT CONFIRMED**, **39 INCONCLUSIVE**, **1 DESCRIPTIVE**. Cumulative GB200-028 lane variants: **250 (pass 1) + 75 = 325**.
- **Same-game different-player correlation is independence, now confirmed on alt lines and 3-leg triples.**
  - FS alt lines (`alt_dist>0`, 49,284 legs): same-game diff-player same-side **1,027,572 pairs / 560 games**, joint **24.91%** vs fair product **25.06%** (**−0.14pp**, phi **−0.0035**, p=0.0999, folds 3/3, BH fail); opp-side **+0.14pp**. Main-vs-alt difference-in-difference **−0.09pp** (p=0.24) → no change from main lines. Kalshi 85-95 same-game diff-player same-side triples: **3,416,378 triples / 108 games**, joint **73.84%** vs product **75.13%** (**−1.29pp**, p=0.535) → independent. FS main-line 3-player rec-yards triples: **+0.03pp (NO) / +0.11pp (YES) / −0.02pp (mixed)**, all ns.
  - FS alt same-game rush-yards×rush-yards same-side is the only BH-passing cell: **−0.72pp** (n=71,984, phi −0.027, p=0.0268, 3/3) — tiny and **INCONCLUSIVE** (BH-pass, folds 3/3, but no holdout coverage and fails Bonferroni).
- **Same-player correlation is strong, and is monotone ladder nesting (deterministic), not extra dependence.**
  - FS alt same-player same-market same-side (strict nested lines): **39,440 pairs / 560 games**, joint **46.28%** vs fair product **25.00%** (**+21.28pp**, phi **0.851**, p<1e-6, 3/3, BH+Bonf). **But** both-hit equals the harder leg's hit on **100% of pairs** (nested identity gap **0.00000**), and joint vs the harder leg's fair probability is **−0.63pp** (price 0.4690, p=3e-6). The +21.3pp is deterministic monotone nesting, not a mispricing of dependence. Same pattern for every sub-market: rec yds +21.36pp (n=26,058), rush yds +21.50pp (n=12,826), receptions +12.12pp (n=556); adjacent rungs +21.93pp (n=25,482). All **INCONCLUSIVE** (no holdout rows in FS extract).
  - Same-player different-market same-side alt pairs: **+5.46pp** (n=36,786, phi 0.222, 3/3, BH+Bonf); opp-side **−5.46pp**. Main-line value (pass 1) was **+9.74pp** (n=20,002); **DID alt-minus-main = −4.28pp** (p<1e-10, 3/3) → same-player cross-market correlation is about **half as large on alt lines as on main lines**.
  - FS main-line same-player 3-market same-side triples: joint **19.52%** vs fair product **12.50%** (**+7.03pp**, n=3,478, p<1e-6, 3/3, BH+Bonf) → same-player dependence persists at 3 legs (**INCONCLUSIVE**, no holdout).
- **Kalshi 85-95 red-team of pass 1 (key correction).** Pass 1's `same_player_same_stat_same_side` +3.52pp (n=6,868) mixed two structures under `stat_family`: strict same-series nested ladders and cross-series pairs (e.g. REC×RECYDS).
  - **Strict same-series nested ladders** (n=**3,366**, 69 games): joint **88.03%** vs ask product **~82.54%** (**+5.49pp**, phi 0.725, p<1e-6). The joint equals the harder leg's hit exactly (identity gap 0.00000), and the harder leg's ask is **88.33%** → joint vs harder-leg ask **−0.30pp** (p=0.773). The harder-leg ask beats the product in Brier by **+0.00324** (p=0.0088, 3/3). Sub-splits: 85-90c +7.58pp (n=198), 90-95c +3.90pp (n=744), side NO +5.47pp (n=3,334), Receiving +5.19pp (n=2,324), Rushing +6.40pp (n=865), Passing +4.98pp (n=177, ns), side YES +8.31pp (n=32, ns).
  - **Cross-series same-stat-family pairs** (REC×RECYDS etc.; n=**3,502**): joint **84.15%** vs product **82.52%** (**+1.63pp**, phi 0.353, p=0.219, 2/3) → **NOT CONFIRMED**. The pass-1 signal is driven by the nested subset, where product pricing is the wrong benchmark.
  - **90-95% per-leg accuracy:** the extreme easier leg of a nested ladder (n=1,822) hit **93.25%** vs ask **93.81%** (**−0.56pp**, p=0.41); the extreme harder leg (n=1,822) hit **87.27%** vs ask **87.67%** (**−0.40pp**, p=0.68). Same-player diff-stat partner, same-game diff-player partner, same-team partner, same/opp-side partner all −0.2 to −0.5pp and BH fail. No per-leg edge comes from correlation-partner presence in the 85-95 band.
  - Kalshi triples: strict nested same-series **n=935**, joint **86.95%** vs product **75.09%** (**+11.86pp**, p~1e-9, 3/3); mixed-series same stat-family n=4,339 +6.55pp; same-player any same-side n=10,801 +3.98pp (p=0.045); same-team diff-player same-side n=694,601 **−1.37pp** (p=0.51, ns); same-team mixed-side +2.21pp (p=0.26). All **INCONCLUSIVE** — Kalshi extract ends 2026-12-26 (0 holdout rows).
- **New real-ticket universe (`real_legs_preholdout.jsonl`, Dec 6-27, not used in pass 1):** 859 NFL legs / 86 tickets / 28 games. Band 80-95 baseline is **n=630, hit 80.32% vs ask 89.12% (−8.80pp)** — much more overpriced than the real_distinct band (−4.42pp). Same-game diff-player same-side pairs (n=3,340): joint **79.07%** vs product **79.21%** (**−0.14pp**, phi 0.046, p=0.98) → independence. Same-player same-side pairs n=134 +0.67pp ns. Band leg rules with a same-game partner: **−8.90pp** (n=617, p=0.057, 3/3, BH fail) — same direction as pass 1's AVOID flag but not separable from the general band overpricing here. All 14 rules **NOT CONFIRMED / INCONCLUSIVE**; no holdout rows (max date 2026-12-27).
- **real_distinct band 80-95 (holdout scored once for 6 discovery-qualified rules):**
  - **1 CONFIRMED (sign only, 1 game):** `r2:band_colleague_opponent` — discovery **n=440 / 53 games**, hit **82.05%** vs price **87.51%**, edge **−5.46pp**, p=0.0098, BH pass, folds 3/3; holdout **n=21**, hit **90.48%** vs price **91.38%**, edge **−0.90pp** (1 game, 2026-12-28 DET-NYG). Magnitude attenuates 6x and the rule fails pass-level Bonferroni (p=0.0098 > 0.00133). Treat as a weak AVOID sign, not a usable edge.
  - **INCONCLUSIVE (qualified, holdout n<20, same negative sign):** teammate colleague (disc n=403, −5.02pp; holdout n=17, −3.71pp); `colleague_side_yes` (disc n=182, **−11.24pp**, p=0.0074; holdout n=18, −2.39pp).
  - **NOT CONFIRMED (discovery-qualified but holdout sign flip):** `colleague_pregame_only` (disc −5.12pp n=476 → holdout n=14 **+2.00pp**); `colleague_ge3` (disc −5.57pp n=340 → holdout n=17 **+1.59pp**); `colleague_props_only` (disc −5.38pp n=483 → holdout n=16 **+2.50pp**). All three replicate pass 1's finding that the same-game colleague AVOID relative effect is not stable on the holdout.
  - BH fail: `colleague_not_prot` (−2.00pp), `colleague_diff_player_same_side_price90` (−1.01pp), `no_colleague_pregame_not_prot` (−0.94pp), `colleague_side_no` (−1.75pp), `colleague_same_stat` (−3.61pp). `colleague_same_player_same_side` n=73, 4 games → INCONCLUSIVE (small discovery).
- **Combo pricing (receipts, 112 NFL-involving tickets; unchanged extract for NFL on Dec 29):**
  - Posted multiple is the **exact independent product** of leg side asks: **n=103** receipts with complete asks, median `posted_mult × prod(side_ask)` = **1.00000000**, max abs deviation **9.1e-5** (rounding). No correlation adjustment in posted pricing. **DESCRIPTIVE**.
  - New discovery OLS checks (n=82, 7 dates): `log_n_legs` dominates (`−0.679`, p=0.001) with `has_same_game` `−0.543` (p=0.023) and `all_nfl` ns; `sg_share`/`sp_share` regressions are not significant (p=0.475/0.473) once `log_n_legs` is in; `has_same_player` `−0.302` (p=0.170). All **INCONCLUSIVE** (no unused holdout for new regressions).
  - **Holdout extension check:** `data/real_kalshi_combos.jsonl` now has 37 receipts with `slate_date=2026-12-29`, but **all 37 are NBA-only (0 NFL legs)** → **0 NFL receipts on 2026-12-29**; so the frozen pass-1 receipt rules were **not** re-scored and holdout remains the pass-1 Dec-28 set (30 receipts, 1 date). No new holdout confirmation for the pricing rules.
- **80-95% per-leg priority read-out (Blaine):** measured progress this pass is structural, not a new positive KEEP edge. No new confirmed positive NFL 80-95c leg rule was found. Correlation awareness does **not** improve per-leg accuracy: nested easier/harder legs are both about fairly priced vs ask (−0.56pp / −0.40pp); same-game colleague presence remains a weak AVOID flag at best (sign-only on one holdout game, magnitude not replicated; flips sign on the pre-game-only, >=3-colleague and props-only subsets, while the teammate subset keeps sign with holdout n<20). The band baseline remains overpriced (real_distinct disc −4.42pp, holdout −1.18pp; preholdout band −8.80pp).

## Data and method

- **Sport:** NFL only. No sport pooling. No database opened; only derived extracts in `research/gb200_zero_miss/inputs/` plus `data/real_kalshi_combos.jsonl`.
- **FS historical (`fs_parlay_legs.parquet`, NFL):** 82,076 rows = 32,792 main (`alt_dist==0`, used in pass 1) + **49,284 alt** (`alt_dist>0`, new here); seasons 2023-24 / 2024-25 / 2025-26; markets rec yds / receptions / rush yds; YES/NO rows. Real-vig `fair` used only as the independence baseline; **no ROI/EDGE claim** and no `translated_main_fair` zero-vig rows exist in this extract.
- **Kalshi 85-95 pregame NFL (`kalshi_legs_85_95.csv.gz`):** 5,910 legs, 111 games, 41 dates (2026-09-27 → 2026-12-26), real asks/bids; **0 holdout rows**. New `_series` split separates strict nested ladders (same series, e.g. KXNFLREC) from cross-series same-stat-family pairs (KXNFLREC × KXNFLRECYDS).
- **`real_legs_preholdout.jsonl` (new universe):** 859 NFL legs / 86 tickets / 28 games / 8 slate dates (2026-12-06 → 2026-12-27), real leg asks (735 non-null), result hit/miss; **no row on/after 2026-12-28**. Game/player parsed from ticker tokens; team parsed from ticker team prefix for teammate/opponent labels.
- **`real_distinct_legs.parquet` (NFL):** 985 rows; band 80-95c discovery **582 legs / 68 games** (hit 0.8299, price 0.8741, −4.42pp), holdout **28 legs / 1 game / 1 date (2026-12-28)** (hit 0.8929, price 0.9046, −1.18pp). `subject_team` and `player` are 100% / 39% null; team and colleague features were derived from ticker tokens for this pass.
- **Combo receipts (`data/real_kalshi_combos.jsonl`):** 2,822 JSONL rows; 112 NFL-involving tickets with `posted_mult` and leg list: 82 discovery (7 dates), 30 holdout (2026-12-28); 37 new 2026-12-29 tickets are NBA-only. New descriptive product check n=103 with complete leg asks.
- **Pair metric:** joint both-hit rate vs mean product of leg probabilities (FS: real-vig `fair`; Kalshi: real ask; real tickets: real leg ask), delta in percentage points, binary phi, cluster-robust p. **Triple metric:** joint all-3-hit rate vs product. **Leg metric:** hit minus real price/ask (not ROI). **Nested check:** joint vs the harder leg's own probability/ask, and exact nested identity gap `mean(both − harder_leg_hit)`.
- **Inference:** cluster-robust SE/p by game (`gid`/Kalshi game/preholdout event/real `game_key`; receipt OLS by ordinary t; receipt descriptive by ticket); 3 chronological folds (FS seasons; Kalshi dates; real `placed_date`; preholdout `slate_date`). BH q=0.10 and Bonferroni (0.10/75, 0.05/75) applied across the **75 new tested variants**.
- **Holdout handling:** no holdout row used to choose or tune any rule. Real_distinct holdout scored once only for the 6 discovery-qualified new leg rules; preholdout/Kalshi/FS have no holdout rows; pass-1 receipt holdout unchanged.
- **Guards:** no synthetic-ask (`translated_main_fair`) rows used; no maker-priced or ROI/EDGE claims; no `maker_fill_simulator` needed (no maker fill claim); no single-date `real_kalshi_combos` claim; no UTC `[:10]` slicing on box-score/UTC timestamps (dates are supplied `placed_date` / `date` / `slate_date`; Kalshi tickers parsed for date only inside combo receipts); no database opened or modified. `real_legs_preholdout.jsonl` has its own supplied `slate_date`/`date`.

## Candidate filters table

Columns: discovery n / hit / price (pair rows: joint both-hit / mean product price; leg rows: hit / mean leg ask; OLS/DID rows: n / effect), fold stability (same-sign folds with n≥fold minimum / folds tested), holdout n / hit / price scored once (blank/holdout n/a where extract has no rows on/after 2026-12-28), verdict.

Edge rows (`did_pair`, `pricing_regression`) show n and effect in the "Discovery n" column.

""")

for title, univs, _ in groups:
    parts.append(f'### {title}\n\n')
    parts.append('| Sport | Universe | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |\n')
    parts.append('|---|---|---|---|---|---|---|---|---|---|---|\n')
    d = L[L['universe'].isin(univs)].copy()
    d['_fam_order'] = d['family'].map({'pair': 0, 'triple': 1, 'per_leg': 2, 'did_pair': 3,
                                       'pricing_regression': 4, 'pricing_descriptive': 5}).fillna(9)
    d = d.sort_values(['_fam_order', 'rule'])
    for _, r in d.iterrows():
        parts.append(row_md(r) + '\n')
    parts.append('\n')

parts.append(f"""## Multiple-testing ledger

- File: `research/freebuff_runs/gb200_028_r2_work/out/gb200_028_r2_ledger.csv` / `.jsonl` — **85 rows, 75 new tested variants** (1 descriptive, 9 non-tested anchors/small cells). Every variant tested (positive and negative) is recorded.
- New-variant counts by universe: {json.dumps(counts, sort_keys=True)} (tested: {json.dumps(tested_counts, sort_keys=True)}).
- BH q=0.10 across the 75 new tested p-values: **34 pass**; Bonferroni 0.10/75=0.001333: **23 pass**; 0.05/75=0.000667: **22 pass**. Verdicts: **1 CONFIRMED / 44 NOT CONFIRMED / 39 INCONCLUSIVE / 1 DESCRIPTIVE**.
- Relevant earlier tests (pass 1, 250 variants) were not re-counted as new; the single pass-1 Kalshi rule re-run is marked `tested=False` anchor and excluded from BH.

## Interpretation and limits

1. **Correlation vs independence:** NFL same-game different-player legs are independent at pair and triple level on main lines, on alt lines (1.03M pairs), and in real preholdout tickets. Same-player legs are strongly positively dependent; for same-market ladders that dependence is **deterministic monotonic nesting** (both-hit = harder leg hit, identity gap 0). For same-player different markets the dependence is real and negative on opposite sides, positive on the same side, but smaller on alt lines than main lines (DID −4.28pp).
2. **Does combo pricing treat correlated legs as independent?** Posted combo multiples do: `posted_mult × prod(side_ask) = 1` (median 1.00000000, n=103). For same-game different-player legs that is correct (independence measured). For nested same-player ladders the product understates the joint by 3.5–21pp — but that is a structural monotone-event artifact, and the **binding leg's own ask** is the better and fair predictor (Kalshi harder-leg edge −0.30pp; FS harder leg −0.63pp). Market makers do not need a correlation adjustment to price the binding leg; the fill discounts in receipts still track **leg count** (discovery `log_n_legs` −0.68 to −0.77, p≤0.001) rather than same-game correlation.
3. **80–95% per-leg accuracy:** no new confirmed positive NFL leg rule. Nested easier/harder legs are both about fair vs ask; colleague presence does not add a per-leg edge and its relative AVOID effect flips sign on several holdout subsets. Only `r2:band_colleague_opponent` is CONFIRMED in sign on the 1-game holdout (n=21, −0.90pp, 6x attenuation, fails pass-level Bonferroni) — do not treat as a certified edge. Band overpricing persists in every real-ticket extract (real_distinct −4.42pp disc; preholdout −8.80pp).
4. **Holdout caution:** real_distinct holdout is 28 band legs / 1 game (DET-NYG, 2026-12-28). Kalshi ends 2026-12-26, FS has no Dec-28+ rows, preholdout ends 2026-12-27. The new 2026-12-29 receipts are NBA-only, so the receipt holdout extension is empty.
5. **Limits:** FS `fair` is ~0.50 for both legs of alt lines and is used only as an independence baseline; FS/Kalshi extracts are `book_contract`/single-leg quote extracts, not combo quotes; cluster counts for preholdout pairs are small (ask-complete pairs in 5–8 games); real_distinct features were derived from tickers because `subject_team`/`player` are largely null; BH/Bonferroni over 75 new variants matches the pass-1 ledger convention and does not re-adjust the cumulative 325-variant lane family.
6. **Guardrails:** NFL only; read-only derived extracts; no DB opens; no synthetic-ask ROI/EDGE claims; no maker-fill claims; no new holdout tuning; no over-writing of prior reports. Disk hygiene: only script, run log, compact ledgers/JSONs remain in the refill work dir; no raw prediction dumps created.
""")

REP.write_text(''.join(parts))
print('wrote', REP, len(''.join(parts)), 'chars')

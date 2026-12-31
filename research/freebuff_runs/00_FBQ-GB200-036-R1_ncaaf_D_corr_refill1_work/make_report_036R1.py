#!/usr/bin/env python3
"""Generate the GB200-036-R1 NCAAF correlation refill lane report from local outputs."""
import json
import pandas as pd
import numpy as np

OUT = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work'
REPORT = '/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-036-R1.md'

ledger = pd.read_csv(f'{OUT}/ledger_new_NCAAF_036R1.csv')
summary = json.load(open(f'{OUT}/summary_036R1.json'))
real_sum = pd.read_csv(f'{OUT}/real_ticket_summary_036R1.csv')
real_mix = pd.read_csv(f'{OUT}/real_ticket_by_mix_036R1.csv')
real_dist_mix = pd.read_csv(f'{OUT}/real_distinct_by_mix_036R1.csv')

def pct(v, digits=2):
    if pd.isna(v):
        return '-'
    return f'{v*100:.{digits}f}%'

def pp(v, digits=2):
    if pd.isna(v):
        return '-'
    return f'{v*100:+.{digits}f}pp'

def qfmt(v):
    if pd.isna(v):
        return '-'
    if v < 0.001:
        return f'{v:.2e}'
    return f'{v:.3f}'

def verdict(r):
    if not bool(r['is_new_variant']):
        if r['variant'].startswith('prior::ML+ML'):
            return 'NOT CONFIRMED (duplicate legs; tautological)'
        if r['variant'].startswith('prior::Spread+Total') or r['variant'].startswith('prior::ML+Total'):
            return 'NOT CONFIRMED (null reproduced; no holdout)'
        return 'INCONCLUSIVE (reproduced; no holdout)'
    if not bool(r['evaluable']):
        return 'NOT CONFIRMED (n too small)'
    if bool(r['discovery_pass_mid']):
        return 'INCONCLUSIVE (discovery-supported; no holdout)'
    if bool(r['discovery_pass_delta']):
        return 'NOT CONFIRMED (correlation only; mid-gap fails)'
    if bool(r.get('bh_pass_delta', False)) or bool(r.get('bh_pass_mid', False)):
        return 'NOT CONFIRMED (partial signal; criteria fail)'
    return 'NOT CONFIRMED (discovery null)'

def rule_row(r):
    return (f"| NCAAF | `{r['variant']}` | {int(r['n_pairs'])} | {pct(r['joint'])} | "
            f"{pct(r['indep'])} | {pp(r['delta'])} | {pct(r['mid_prod'])} | "
            f"{pp(r['delta_mid'])} | {r['fold_stability']} | {verdict(r)} |")

def app_row(r):
    qd = r['q_bh_delta'] if pd.notna(r['q_bh_delta']) else r.get('q_bh_delta_combined', np.nan)
    qm = r['q_bh_mid'] if pd.notna(r['q_bh_mid']) else r.get('q_bh_mid_combined', np.nan)
    return (f"| NCAAF | `{r['variant']}` | {int(r['n_pairs'])} | {int(r['n_games'])} | "
            f"{pct(r['joint'])} | {pct(r['indep'])} | {pp(r['delta'])} | {pct(r['mid_prod'])} | "
            f"{pp(r['delta_mid'])} | {r['fold_stability']} | {qfmt(qd)} | {qfmt(qm)} | {verdict(r)} |")

# Main table: prior rechecks + key new families
main_keys = [
    'prior::Spread+Total', 'prior::ML+Total', 'prior::ML+Spread(same-team)',
    'prior::ML+Spread(cross-team)', 'prior::Spread+Spread(same-team nested)',
    'prior::Total+Total(nested)', 'prior::Spread+Spread(cross-team)',
    'prior::ML+ML(equivalent)',
    'SS_same_team_same_side', 'SS_same_team_same_side_gap1_3',
    'SS_same_team_same_side_gap4_7', 'SS_same_team_same_side_gap8plus',
    'SS_same_team_opp_side', 'SS_cross_team_same_side', 'SS_cross_team_opp_side',
    'TT_same_side', 'TT_same_yes', 'TT_same_no', 'TT_opp_side',
    'TT_same_yes_gap1_3', 'TT_same_no_gap1_3', 'TT_same_no_gap4_7',
    'TT_same_yes_gap4_7', 'TT_same_no_gap8plus',
    'MS_same_team_ml1_sp1', 'MS_same_team_ml1_sp0', 'MS_same_team_ml0_sp0',
    'MS_cross_team_ml1_sp0', 'MS_cross_team_ml0_sp1', 'MS_cross_team_ml0_sp0',
    'MT_ml0_tot0', 'MT_ml0_tot1', 'MT_ml1_tot0', 'MT_ml1_tot1',
    'ST_sp0_tot0', 'ST_sp0_tot1', 'ST_sp1_tot0', 'ST_sp1_tot1',
    'ST_spnum_le6', 'ST_both60', 'ST_both30', 'ST_sp1_tot1_both60',
    'ST_both_narrow_le1c',
]
main_rows = []
for k in main_keys:
    sub = ledger[ledger['variant'] == k]
    if len(sub):
        main_rows.append(rule_row(sub.iloc[0]))
main_md = '\n'.join(main_rows)

# Full appendix
app_rows = [app_row(r) for _, r in ledger.iterrows()]
app_md = '\n'.join(app_rows)

# Real ticket tables
def real_table(df):
    out = ['| Scope | Mix | n groups | n games | Joint hit | Fill price | Gap vs fill |',
           '|---|---|---:|---:|---:|---:|---:|']
    for _, r in df.iterrows():
        fill = pct(r['mean_fill_prod']) if pd.notna(r['mean_fill_prod']) else '-'
        gap = pp(r['gap_vs_fill']) if pd.notna(r['gap_vs_fill']) else '-'
        mix = r['mix'] if 'mix' in r and pd.notna(r['mix']) else '-'
        out.append(f"| {r['scope']} | {mix} | {int(r['n_groups'])} | "
                   f"{int(r['n_games'])} | {pct(r['joint_hit'])} | {fill} | {gap} |")
    return '\n'.join(out)

real_md = real_table(real_sum)
mix_md = real_table(real_mix)
dist_md = '\n'.join([
    '| Dataset | n groups | n games | Joint hit | Mean ask product | Gap vs ask | Holdout |',
    '|---|---:|---:|---:|---:|---:|---|',
    f"| `real_distinct_legs` cfb (placed 2026-11-03..11-28) | {summary['real_distinct_summary']['n_groups']} | "
    f"{summary['real_distinct_summary']['n_games']} | {pct(summary['real_distinct_summary']['joint_hit'])} | "
    f"{pct(summary['real_distinct_summary']['mean_ask_prod'])} | {pp(summary['real_distinct_summary']['gap_vs_ask'])} | "
    f"{summary['real_distinct_summary']['holdout_groups']} groups (0 rows) |",
])
dist_mix_md = '\n'.join([
    '| Mix | n | Joint hit | Ask product | Gap |',
    '|---|---:|---:|---:|---:|',
    *[f"| {r['mix']} | {int(r['n'])} | {pct(r['joint_hit'])} | {pct(r['ask_prod'])} | {pp(r['gap'])} |"
      for _, r in real_dist_mix.iterrows()],
])

new_eval = ledger[ledger['is_new_variant'] & ledger['evaluable']]
v = summary['variants']
hold = summary['holdout_audit']
uni = summary['universe']

report = f"""# GB200-036-R1 — NCAAF same-game correlation (D_correlation) refill pass 1

Research only · generated from derived extracts · no bets/orders · no DB writes · no live model changes.

## Summary

- **Primary universe:** {uni['ncaaf_primary_legs']:,} NCAAF legs, {uni['n_pair_total']:,} same-game pairs, {uni['n_games']:,} games, {uni['n_dates']} ET dates ({uni['date_min']} to {uni['date_max']}). Base hit {pct(uni['base_hit'])}, mean ask {pct(uni['base_ask'])}, mean mid {pct(uni['base_mid'])}.
- **Variant count:** {v['total_ledger_rows']} total ledger rows = **{v['new_tested']} new variants** ({v['new_evaluable']} evaluable; 2 small cells retained) + 8 prior-category red-team rechecks. Multiplicity for new evaluable rows: BH q=0.10 and Bonferroni 0.05/m (m={v['new_evaluable']}).
- **Discovery pass (BH + Bonferroni + fold sign):** {v['new_discovery_pass_delta']}/{v['new_evaluable']} new variants for joint-vs-independence, {v['new_discovery_pass_mid']}/{v['new_evaluable']} for joint-vs-mid pricing. BH alone: {v['new_bh_pass_delta']} delta / {v['new_bh_pass_mid']} mid; Bonferroni: {v['new_bonf_pass_delta']} delta / {v['new_bonf_pass_mid']} mid.
- **Main finding:** correlation is concentrated in logically linked ladders. `Spread+Spread` same-team same-side hits {pct(0.874013)} vs {pct(0.801660)} independence ({pp(0.072353)}, all 3 folds, BH q_delta {qfmt(ledger.loc[ledger.variant=='SS_same_team_same_side','q_bh_delta'].iloc[0])}, q_mid {qfmt(ledger.loc[ledger.variant=='SS_same_team_same_side','q_bh_mid'].iloc[0])}). `Total+Total` same-side hits {pct(0.850184)} vs {pct(0.773677)} ({pp(0.076507)}). `Total+Total` opposite-side is negative ({pp(-0.021413)}), so the pooled prior `Total+Total` number was a mixture.
- **Red-team result:** `Spread+Total` remains null across 29 new conditioning variants (largest |Δ| {pp(0.011764)}; no BH/Bonferroni pass after conditioning); the prior `Spread+Total` null is reproduced and no conditioning rescues it. `ML+Total` is null. `ML+Spread` has real same-event correlation (+6pp) but does not clear mid-gap multiplicity. `ML+ML` is a duplicate-leg tautology.
- **Holdout:** Kalshi NCAAF has **{hold['kalshi_ncaaf_holdout_rows']} holdout rows** (max date 2026-11-28); `real_distinct_legs` cfb has **{hold['real_distinct_cfb_holdout_rows']} holdout rows**. Supplemental export has one settled holdout game (`HOUORE`, 2026-12-29): 5 same-game 2-leg groups, 5/5 hit, +19.22pp vs fill product — but _one game_, and discovery was -5.47pp. No rule is `CONFIRMED`.
- **Same-player:** unmeasurable in NCAAF. Zero player-prop rows in Kalshi, `real_distinct_legs`, `fs_parlay_legs`, and the supplemental export. Empty cell, not a null.

## Data audit and red-team corrections

- Raw NCAAF Kalshi extract: {hold['kalshi_ncaaf_rows']:,} rows. Found **{hold['kalshi_ncaaf_dual_side_tickers']} tickers quoted on both sides**, {hold['kalshi_ncaaf_dual_side_tickers']*2} rows, mostly 0.08/0.92 wide totals; prior `drop_duplicates('kalshi_ticker')` arbitrarily kept one side. Primary analysis drops both sides ⇒ {hold['kalshi_ncaaf_primary_legs']:,} legs (prior dedupe would be 10,807; 9-row difference, immaterial to effects but cleaner).
- Parsing audit: raw `team` is frequently NaN; team/line parsed from ticker suffix. Spread suffixes are letters+digits; Total suffixes are digits only. Prior Spread+Total total number handling was incomplete; fixed here.
- Pricing audit: hit is compared to **mid product** for pricing-gap inference and to **ask product** descriptively; no ROI/EDGE claim is made. Mid is the default calibrated price in the table below.
- Inference: per-pair delta = mean(y1·y2) − mean(y1)·mean(y2); analytic cluster-robust variance by game and by date; `p_cons = max(p_game, p_date)`. Folds: F1 ≤2026-10-17, F2 2026-10-20..2026-11-07, F3 ≥2026-11-10. Fold stability = same-sign evaluable folds (n≥30)/evaluable folds.
- Key side-conditioning is not optional in NCAAF: pooling same-side and opposite-side ladders hides sign reversal in `Total+Total` and `Spread+Spread`.

## Candidate table (main families; full ledger below)

`sport | rule | discovery n | joint hit | indep | Δ vs indep | mid product | Δ vs mid | folds | verdict`

| sport | rule | n pairs | joint hit | indep | Δ | mid price | Δ vs mid | folds | verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
{main_md}

Notes:
- For `Spread+Spread` same-team same-side, joint hit 87.40% exceeds both mid product 79.36% (+8.04pp) and ask product 81.52% (+5.88pp); gap1-3 cell: joint 88.29% vs mid 80.05% (+8.25pp) and ask 81.23% (+7.06pp). This is a pricing-gap observation, not an ROI claim; no holdout exists.
- `Total+Total` same-side: joint 85.02% vs mid 76.03% (+8.98pp), ask 81.52% (+3.50pp); `same-no` is the stronger subcell (joint 86.35%, mid 75.90%, +10.45pp; ask 81.18%, +5.17pp).
- Several variants clear delta inference but **fail mid-gap BH/Bonferroni** (`TT_same_yes_gap4_7`, `MS_*`, `SS_cross_team_opp_side`). They show event dependence, not a pricing gap at mid; do not promote them as candidates.

## Real ticket and holdout audit

### `real_distinct_legs cfb` (22 same-game 2+ groups, no holdout)

{dist_md}

{dist_mix_md}

All groups are placed 2026-11-03..2026-11-28. No player props. No holdout rows (`is_holdout=0`).

### Supplemental `real_ticket_legs_export.csv` — 598 NCAAF legs, 64 tickets, 34 same-game 2-leg groups

ET `slate_date` conversion from UTC. Holdout = slate ≥ 2026-12-28. One settled holdout game (`HOUORE`, 2026-12-29); 8 holdout same-game groups total = 5 settled pairs (10 legs) + 3 unfinalized PSU-UK pairs (6 legs). Also 13 settled holdout legs total, so 3 settled holdout legs are single-leg cross-game tickets; not pair-scored. 11 holdout legs remain unfinalized.

{real_md}

Discovery mix detail:

{mix_md}

Frozen real-ticket rule: all same-game 2-leg groups, compare realized joint hit to product of per-leg fill prices. Discovery 26 groups: 76.92% vs 82.39% (−5.47pp, 25 with fill); holdout 5 groups: 100% vs 80.78% (+19.22pp, 5/5 fill), effective n=1 game. Verdict: **NOT CONFIRMED / INCONCLUSIVE**; holdout is one game and moves opposite to discovery.

## Historical external sanity check (descriptive, not a Kalshi candidate)

`closing_lines_espn` + `schedule` 2023/2024: favorite-cover vs over phi at spread offsets 0/7/14/21.
- 2023: phi {', '.join(f"{x['phi_mean']:.3f} mean; range {x['phi_min']:.3f}-{x['phi_max']:.3f}" for x in summary['historical_external_summary'] if x['season']==2023)}; 2024: phi {', '.join(f"{x['phi_mean']:.3f} mean; range {x['phi_min']:.3f}-{x['phi_max']:.3f}" for x in summary['historical_external_summary'] if x['season']==2024)}.
- Small positive cross-market dependence exists historically (phi ~0.04-0.10), consistent with the correlated spread/total story; it does not establish a Kalshi mispricing and is not in the candidate multiplicity family.

## Limitations and rule decisions

1. No Kalshi NCAAF holdout rows; same-player is structurally absent. `CONFIRMED` is impossible for Kalshi candidates in this pass.
2. Real holdout is a single game (`HOUORE`); effective n is one, so the +19.2pp is not evidence of a rule.
3. Ask/mid gaps are large at high prices; a correlation can be real yet fully priced or overpriced at ask. No maker-fill/shadow simulation or ROI claim was made.
4. Dual-side removal changes only 9 legs vs prior dedupe; primary findings are unchanged.
5. 60 evaluable new variants were tested; two tiny cells (`SS_cross_team_opp_side_gap4plus` n=81; `ST_both_narrow_le1c` n=73) are retained in the ledger but not evaluable. Two structural-zero ML+Spread cells were omitted (no observations).

## Artifacts

- Script: `{OUT}/gb200_036_r1_refill1.py`
- Summary JSON: `{OUT}/summary_036R1.json`
- Full ledger: `{OUT}/ledger_new_NCAAF_036R1.csv`
- Base categories: `{OUT}/base_categories_036R1.csv`
- Real ticket audit: `{OUT}/real_ticket_groups_036R1.csv`, `real_ticket_summary_036R1.csv`, `real_ticket_by_mix_036R1.csv`, `real_distinct_groups_036R1.csv`, `real_distinct_by_mix_036R1.csv`
- Historical sanity: `{OUT}/historical_external_036R1.csv`
- Dual-side audit: `{OUT}/dual_side_tickers_036R1.csv`

## Appendix — full variant ledger ({len(ledger)} rows)

`qΔ`/`qmid` are BH q-values within the 60 new evaluable variants; prior-category rechecks show combined-family BH q.

| sport | variant | n pairs | games | joint | indep | Δ | mid | Δmid | folds | qΔ | qmid | verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
{app_md}
"""

with open(REPORT, 'w') as fh:
    fh.write(report)
print(REPORT)

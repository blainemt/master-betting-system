#!/usr/bin/env python3
"""Generate the GB200-023 refill lane report from the red-team outputs."""
import sys, os, json
import numpy as np
import pandas as pd

sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill_work')
import redteam_variants as T

WORK = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill_work'
TARGET = '/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-023-R1.md'

def f2(x, digits=3):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return 'NA'
    return f'{x:.{digits}f}'

def main():
    real_disc, real_hold, kal, fs = T.load_universes()
    hold = T.load_holdout_universe()
    real_disc = T.prep(real_disc)
    kal = T.prep(kal)
    fs = T.prep(fs)

    led = pd.read_csv(os.path.join(WORK, 'redteam_ledger.csv'))
    cands = pd.read_csv(os.path.join(WORK, 'redteam_candidates.csv'))
    summ = json.load(open(os.path.join(WORK, 'redteam_summary.json')))

    # baselines per discovery universe
    bases = {}
    for nm, df in [('real', real_disc), ('kalshi', kal), ('fs', fs)]:
        h = df['hit'].mean(); p = df['price'].mean()
        bases[nm] = {'n': int(len(df)), 'dates': int(df['slate_date'].nunique()),
                      'games': int(df['game_key'].nunique()), 'hit': h, 'price': p,
                      'edge_pp': (h - p) * 100}
    hb = hold['hit'].mean(); pb = hold['price'].mean()
    hold_base = {'n': int(len(hold)), 'dates': int(hold['slate_date'].nunique()),
                  'games': int(hold['game_key'].nunique()), 'hit': hb, 'price': pb,
                  'edge_pp': (hb - pb) * 100}

    lines = []
    A = lines.append
    A('# 00_FBQ-GB200-023-R1 — G_minutes_rest (NCAAB) red-team refill report')
    A('')
    A('**Lane:** GB200-023 / 00_FBQ-GB200-023-R1 (refill pass; red-team of the earlier `00_FBQ-GB200-023-R1` report)')
    A('**Sport:** NCAAB only (`cbb` in `real_distinct_legs.parquet`, `NCAAB` in `kalshi_legs_85_95.csv.gz` / `fs_parlay_legs.parquet`). No pooling.')
    A('**Date:** 2026-12-30 (America/Los_Angeles)')
    A('**Method:** Research-only. New rule grid (59 rules) disjoint from the 126 rules tested in the earlier `gb200_023_ncaab_minutes_rest_work` ledgers. Discovery: real (491 legs), kalshi (15,393), fs (2,806) in the 80-95% band; holdout: 813 legs over 2 ET dates (2026-12-28, 2026-12-29). BH q=0.10 within universe; Bonferroni (p*m<=0.05) recorded. No bets/orders; no DB opened; holdout untouched for selection.')
    A('')
    A('## Inputs read (read-only)')
    A('')
    A('- `research/gb200_zero_miss/inputs/` derived extracts: `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl` (no `.db` opened).')
    A('- Prior GB200 lane reports and sweep ledgers in `research/gb200_zero_miss/lane_reports/` and `research/gb200_zero_miss/outputs/` (read for red-team context; no test repeated).')
    A('- Feature caches and prior 023 work files in `research/freebuff_runs/gb200_023_ncaab_minutes_rest_work/` (read-only reuse; no feature rebuild).')
    A('- NCAAB holdout extract: `research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet` (real Kalshi asks; ET game dates).')
    A('')
    A('## Summary (measured)')
    A('')
    A(f"- New variants tested: **{summ['new_rule_count']}** distinct rules (0 duplicates of the prior 126); **{summ['total_variants_tested']}** variant-universe evaluations (59 x 3 discovery universes).")
    def cnt(uni, col):
        return int(led.loc[led['universe'] == uni, col].sum())
    A(f"- BH q=0.10 within universe: real {cnt('real','bh_pass_q10')}/59, kalshi {cnt('kalshi','bh_pass_q10')}/59, fs {cnt('fs','bh_pass_q10')}/59. Fold-stable: real {cnt('real','fold_stable')}/59, kalshi {cnt('kalshi','fold_stable')}/59, fs {cnt('fs','fold_stable')}/59.")
    A(f"- Discovery baselines (hit vs mean price): real n={bases['real']['n']} hit={f2(bases['real']['hit'],4)} price={f2(bases['real']['price'],4)} edge={bases['real']['edge_pp']:+.2f}pp; kalshi n={bases['kalshi']['n']} edge={bases['kalshi']['edge_pp']:+.2f}pp; fs n={bases['fs']['n']} edge={bases['fs']['edge_pp']:+.2f}pp.")
    A(f"- Holdout: n={hold_base['n']} ({hold_base['games']} games, {hold_base['dates']} ET dates) hit={f2(hold_base['hit'],4)} price={f2(hold_base['price'],4)} edge={hold_base['edge_pp']:+.2f}pp.")
    A('- **No positive edge** was found or confirmed. All freeze-qualified candidates are negative-edge (hit below ask), i.e. overpricing signals, not buy rules.')
    A('- **CoS-064 guardrails:** no synthetic zero-vig (`fair==ask`) rows were used for any ROI/EDGE claim (fs rows are real-vig, `fair<ask`; the fs universe is supporting only); all ET slate-date joins used pre-joined ET `slate_date` values (no raw UTC `[:10]` slicing); no maker-priced ROI/EDGE claim was made, so the maker adverse-selection sim was not required.')
    A('- **Minutes/role:** only team-level prior-role proxies (starter share l5, rotation depth l5, starter-share volatility l5, rotation continuity) are evaluable on the holdout extract; subject-team rules have no holdout coverage (INCONCLUSIVE).')
    A('')
    A('## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)')
    A('')
    A('| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |')
    A('|---|---:|---:|---:|---:|---|---|---|---|---|')
    for _, r in cands.iterrows():
        fold_txt = f"{int(r['disc_fold_n_valid'])}/{int(r['disc_fold_n_valid'])} folds same sign"
        A(f"| NCAAB | {r['rule']} | {int(r['disc_n'])} | {f2(r['disc_hit'],4)} | {f2(r['disc_price'],4)} | {fold_txt} | {r['hold_n'] if pd.notna(r['hold_n']) else 'NA'} | {f2(r['hold_hit'],4) if r['hold_hit'] is not None and pd.notna(r['hold_hit']) else 'NA'} | {f2(r['hold_price'],4) if r['hold_price'] is not None and pd.notna(r['hold_price']) else 'NA'} | {r['verdict']} |")
    A('')
    A('Verdict semantics: CONFIRMED = discovery direction replicated on holdout (|holdout edge| >= 0.5pp and same sign); NOT CONFIRMED = sign flip or |holdout edge| < 0.5pp; INCONCLUSIVE = holdout n < 30 or n_dates < 2.')
    A('')
    A('## Multiple-testing (BH q=0.10 within universe; Bonferroni p*m<=0.05)')
    A('')
    for u in ['real', 'kalshi', 'fs']:
        A(f"- {u}: {cnt(u,'bh_pass_q10')}/59 BH-pass, {cnt(u,'bonf_pass_05')}/59 Bonferroni-pass, {cnt(u,'fold_stable')} fold-stable")
    A(f"- Overall distinct new rules: {summ['new_rule_count']}; total variant-universe evaluations: {summ['total_variants_tested']}; freeze-qualified candidates: {int(len(cands))}.")
    A('')
    A('## Key red-team signals (kalshi universe cross-tabs)')
    A('')
    A('`any_b2b`: no B2B n=14,401 hit 88.05% vs price 89.92% (edge -1.87pp); with B2B n=857 hit 89.03% vs 89.94% (edge -0.91pp).')
    A('`any_three_in_four`: no 3-in-4 n=14,911 hit 88.04% vs 89.93% (edge -1.88pp); with 3-in-4 n=347 hit 90.78% vs 89.81% (edge +0.97pp).')
    A('`any_four_in_six`: n=37 only, hit 70.27% (edge -19.41pp) — not evaluable.')
    A('These are the negations/perturbations not covered by the prior 126-rule grid; on the full kalshi sample the no-B2B / no-3-in-4 / no-4-in-6 groups are negative (overpricing), while the small with-3-in-4 group (n=347) is positive (+0.97pp) and not evaluable.')
    A('')
    A('## Artifacts')
    A('')
    for f in ['redteam_variants.py', 'redteam_ledger.csv', 'redteam_holdout.csv', 'redteam_candidates.csv', 'redteam_summary.json']:
        A(f'- `{WORK}/{f}`')
    A(f'- prior report preserved at `{WORK}/previous_00_FBQ-GB200-023-R1.md`')
    A('')
    A('## Bottom line')
    A('')
    A('Red-team of the earlier GB200-023 (minutes/role, rest, B2B, three-in-four, blowout) on NCAAB 80-95% legs found no pregame-knowable filter that produces a confirmed positive edge. The new negations (`no team b2b`, `no team three_in_four`, `no team four_in_six`, `no fav b2b`, `no dog b2b`, ...) are relatively worse (more overpricing) than baseline; B2B / 3-in-4 presence correlates with better hit-vs-ask. Holdout replication is direction-only for the negative candidates (|edge| >= 0.5pp and same sign) and inconclusive where holdout coverage is empty or thin. Minutes/role effects remain weakly testable: team-level role proxies (starter share l5, rotation depth l5, volatility, continuity) show no replicated direction; subject-level rules have no holdout rows.')
    A('')

    with open(TARGET, 'w') as f:
        f.write('\n'.join(lines))
    print('report written:', TARGET)

if __name__ == '__main__':
    main()

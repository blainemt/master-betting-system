#!/usr/bin/env python3
"""GB200-010-R3 (NHL B_nearlocks refill pass 3): freeze discovery rules, score holdout once.

Selection uses discovery (is_holdout==0) scan output only. Holdout rows
(is_holdout==1, ET slate dates 2026-12-28/29) are scored once, separately,
after the rule set is written to frozen_manifest_r3.json.
"""
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

from r3_scan import load_nhl, add_context
import r3_atoms

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R3_nhl_B_nearlo_work'
WORK.mkdir(parents=True, exist_ok=True)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key, col='hit', price_col='price'):
    if len(sub) < 2:
        return 1.0, 0
    r = (sub[col].to_numpy(float) - sub[price_col].to_numpy(float))
    n = len(r)
    mu = r.mean()
    groups = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(groups).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def stats_for(sub, price_col='price', hit_col='hit', game_col='game_key', date_col='slate_date_et'):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None,
                    wilson_lo=None, wilson_hi=None, p_edge_game=None,
                    p_edge_date=None, p_edge_binom=None, p_edge_cons=None,
                    n_games=0, n_dates=0)
    k = int(sub[hit_col].sum())
    hit = k / n
    price = float(sub[price_col].mean())
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, game_col, hit_col, price_col)
    pd_, nd = cluster_p_one_sided(sub, date_col, hit_col, price_col)
    p0 = min(max(price, 1e-9), 1 - 1e-9)
    pb = float(stats.binom.sf(k - 1, n, p0)) if k > 0 else 1.0
    p_cons = max(pg, pd_, pb)
    return dict(n=int(n), hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(edge, 6), wilson_lo=None if wlo is None else round(wlo, 6),
                wilson_hi=None if whi is None else round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(p_cons, 6),
                n_games=int(ng), n_dates=int(nd))


def main():
    nhl = load_nhl()
    full = add_context(nhl.copy())
    st = pd.to_datetime(full['start'], utc=True).dt.tz_convert('America/New_York')
    full['slate_date_et'] = st.dt.strftime('%Y-%m-%d')

    disc = add_context(nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True))
    hold = add_context(nhl[nhl['is_holdout'] == 1].copy().reset_index(drop=True))
    date_counts = disc.groupby('slate_date_et').size().sort_index()
    cum = date_counts.cumsum() / date_counts.sum()
    fold_of_date = {d: (1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)) for d, c in cum.items()}
    disc['fold'] = disc['slate_date_et'].map(fold_of_date)

    tok_d = r3_atoms.build_tokens(disc)
    tok_h = r3_atoms.build_tokens(hold)

    # ---------- select frozen rules from discovery scan output ----------
    summary = json.load(open(WORK / 'r3_scan_summary.json'))
    ledger = pd.read_csv(WORK / 'r3_variants_ledger.csv')
    cands = pd.DataFrame(summary['candidates'])
    strict = pd.DataFrame(summary['strict_candidates'])

    # near-lock candidates: strict first, then top by p_edge_cons until 25
    cand_rules = strict['rule'].tolist()
    for r in cands.sort_values(['p_edge_cons', 'n'], ascending=[True, False])['rule'].tolist():
        if r not in cand_rules:
            cand_rules.append(r)
        if len(cand_rules) >= 25:
            break

    prio_pool = ledger[
        (ledger['n'] >= 40) & (ledger['edge'] > 0) &
        (ledger['folds_tested'] >= 2) &
        (ledger['folds_same_sign'] == ledger['folds_tested']) &
        (ledger['p_edge_cons'] <= 0.05) &
        (ledger['price'] >= 0.80) & (ledger['price'] < 0.95) &
        (~ledger['rule'].isin(cand_rules))
    ].sort_values('p_edge_cons')
    priority_rules = prio_pool['rule'].head(10).tolist()

    ref_pool = ledger[
        (ledger['n'] >= 10) & (~ledger['rule'].isin(cand_rules)) &
        (~ledger['rule'].isin(priority_rules))
    ].sort_values('p_edge_cons')
    ref_rules = ref_pool['rule'].head(10).tolist()
    for extra in [
        'price_band[0.90,0.92)', 'price_band[0.91,0.92)', 'price_cent=91', 'price_cent=92',
        'price_cent=93', 'price_cent=94', 'price>=0.95', 'price>=0.97',
        'price_band[0.95,0.97)', 'start_hour_et==19 & model_p>=0.90',
    ]:
        if extra in set(ledger['rule']) and extra not in ref_rules and extra not in cand_rules and extra not in priority_rules:
            ref_rules.append(extra)

    all_rules = []
    for group, rules in [('near_lock_candidate', cand_rules),
                         ('priority_80_95', priority_rules),
                         ('new_reference', ref_rules)]:
        for r in rules:
            if r not in [x[1] for x in all_rules]:
                all_rules.append((group, r))

    manifest = dict(
        frozen_at_pt='2026-12-30',
        selection_basis='discovery only (is_holdout==0), pre-holdout; GB200-010-R3 refill pass 3',
        discovery_universe='NHL real_distinct_legs is_holdout==0, ET slate dates 2026-10-28..2026-12-27',
        holdout_universe='NHL real_distinct_legs is_holdout==1, ET slate dates 2026-12-28/29 (scored once)',
        candidate_rule='n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2; strict also wilson_lo>=0.93',
        priority_rule='n>=40 & edge>0 & folds_tested>=2 & folds_same_sign==folds_tested & p_edge_cons<=0.05 & mean price in [0.80,0.95); top 10 by p_edge_cons excluding near-lock candidates',
        verdict_rule_near_lock='CONFIRMED requires holdout n>=10, hit>=0.97, edge>=-0.01; NOT CONFIRMED if holdout n>=10 and (hit<0.97 or edge<-0.01) or n=5-9 with (hit<0.90 or edge<-0.02); else INCONCLUSIVE (n=0 -> INCONCLUSIVE no coverage)',
        verdict_rule_priority='CONFIRMED requires holdout n>=10, holdout edge>=+0.01 and holdout hit>=price; NOT CONFIRMED if holdout n>=10 and edge<=0; else INCONCLUSIVE',
        near_lock_candidates=cand_rules,
        priority_80_95_rules=priority_rules,
        new_reference_rules=ref_rules,
        frozen_rule_count=len(all_rules),
        variant_count_refill=summary['variant_count_total'],
    )
    with open(WORK / 'frozen_manifest_r3.json', 'w') as f:
        json.dump(manifest, f, indent=1)

    def fold_stats(sub):
        return {str(f): stats_for(sub[sub['fold'] == f]) for f in (1, 2, 3)}

    def verdict_for(group, h):
        n = h['n']
        if n == 0:
            return 'INCONCLUSIVE', 'holdout n=0 (no coverage)'
        if group == 'near_lock_candidate':
            if n >= 10:
                if h['hit'] >= 0.97 and h['edge'] >= -0.01:
                    return 'CONFIRMED', 'holdout n>=10, hit>=0.97, edge>=-0.01'
                return 'NOT CONFIRMED', 'holdout n>=10 but hit<0.97 or edge<-0.01'
            if 5 <= n <= 9 and (h['hit'] < 0.90 or h['edge'] < -0.02):
                return 'NOT CONFIRMED', 'holdout n=5-9 with hit<0.90 or edge<-0.02'
            return 'INCONCLUSIVE', f'holdout n={n} too small'
        else:
            if n >= 10:
                if h['edge'] >= 0.01 and h['hit'] >= h['price']:
                    return 'CONFIRMED', 'holdout n>=10, edge>=+0.01'
                return 'NOT CONFIRMED', 'holdout n>=10 but edge<=0 or hit<price'
            return 'INCONCLUSIVE', f'holdout n={n} too small'

    results = []
    for group, rule in all_rules:
        dm = r3_atoms.eval_rule(tok_d, rule)
        dsub = disc[dm].copy()
        dstat = stats_for(dsub)
        folds = fold_stats(dsub)
        eval_folds = [f for f in ('1', '2', '3') if folds[f]['n'] >= 5]
        fold_hits = [folds[f]['hit'] for f in eval_folds]
        dstat['folds_tested'] = len(eval_folds)
        dstat['folds_same_sign'] = sum(1 for f in eval_folds if (folds[f]['edge'] or 0) > 0)
        dstat['min_fold_hit'] = round(min(fold_hits), 4) if fold_hits else None
        dstat['folds'] = folds
        hm = r3_atoms.eval_rule(tok_h, rule)
        hsub = hold[hm].copy()
        hstat = stats_for(hsub)
        verdict, reason = verdict_for(group, hstat)
        results.append(dict(group=group, rule=rule, discovery=dstat, holdout=hstat,
                            verdict=verdict, verdict_reason=reason))

    m_all = len(results)
    p = np.array([r['holdout']['p_edge_cons'] if r['holdout']['n'] > 0 and r['holdout']['p_edge_cons'] is not None else 1.0 for r in results])
    order = np.argsort(p)
    q = np.empty(m_all)
    prev = 1.0
    for rank_pos in range(m_all - 1, -1, -1):
        i = order[rank_pos]
        rank = rank_pos + 1
        val = min(prev, p[i] * m_all / rank)
        q[i] = min(1.0, val)
        prev = val
    for i, r in enumerate(results):
        r['holdout']['q_bh_edge_holdout'] = round(float(q[i]), 6)
        r['holdout']['bonf_sig_edge_holdout'] = bool(p[i] <= 0.10 / m_all)

    # ---------- per-slate near-lock counts (ET slate date, full NHL) ----------
    full['games'] = full['game_key']
    rows = []
    for d, grp in full.groupby('slate_date_et'):
        split = 'holdout' if grp['is_holdout'].iloc[0] == 1 else 'discovery'
        rows.append(dict(
            slate_date_et=d, split=split,
            games=int(grp['games'].nunique()), n_legs=int(len(grp)),
            price95=int((grp['price'] >= 0.95).sum()),
            price97=int((grp['price'] >= 0.97).sum()),
            price98=int((grp['price'] >= 0.98).sum()),
            live95=int(((grp['price'] >= 0.95) & (grp['live'] == True)).sum()),  # noqa: E712
            pregame95=int(((grp['price'] >= 0.95) & (grp['live'] != True)).sum()),  # noqa: E712
            pregame_away95=int(((grp['price'] >= 0.95) & (grp['live'] != True) & (grp['home_away'] == 'away')).sum()),  # noqa: E712
            band90_92=int(((grp['price'] >= 0.90) & (grp['price'] < 0.92)).sum()),
            games10_band90_92=int(((grp['games_on_date'] >= 10) & (grp['price'] >= 0.90) & (grp['price'] < 0.92)).sum()),
            hour19_model90=int(((grp['start_hour_et'] == 19) & (grp['model_p'] >= 0.90)).sum()),
        ))
    per_slate = pd.DataFrame(rows).sort_values('slate_date_et')

    def split_summary(split):
        s = per_slate[per_slate['split'] == split]
        if len(s) == 0:
            return {}
        return dict(
            slates=int(len(s)), mean_legs=round(float(s['n_legs'].mean()), 3),
            price95_mean_per_slate=round(float(s['price95'].mean()), 3),
            price95_total=int(s['price95'].sum()),
            price95_slates_with_any=int((s['price95'] > 0).sum()),
            price97_mean_per_slate=round(float(s['price97'].mean()), 3),
            price97_total=int(s['price97'].sum()),
            price97_slates_with_any=int((s['price97'] > 0).sum()),
            price98_total=int(s['price98'].sum()),
            live95_total=int(s['live95'].sum()),
            pregame95_total=int(s['pregame95'].sum()),
            pregame_away95_total=int(s['pregame_away95'].sum()),
            band90_92_total=int(s['band90_92'].sum()),
            games10_band90_92_total=int(s['games10_band90_92'].sum()),
            hour19_model90_total=int(s['hour19_model90'].sum()),
        )

    per_slate_summary = dict(discovery=split_summary('discovery'), holdout=split_summary('holdout'))

    eval_out = dict(
        frozen_rule_count=len(all_rules),
        near_lock_candidate_count=len(cand_rules),
        priority_rule_count=len(priority_rules),
        reference_rule_count=len(ref_rules),
        variant_count_refill=summary['variant_count_total'],
        holdout_n=int(len(hold)),
        holdout_et_dates=sorted(hold['slate_date_et'].unique().tolist()),
        holdout_et_counts=hold['slate_date_et'].value_counts().sort_index().to_dict(),
        discovery_n=int(len(disc)),
        results=results,
        per_slate_summary=per_slate_summary,
        per_slate_counts=per_slate.to_dict('records'),
    )
    with open(WORK / 'eval_frozen_holdout_r3.json', 'w') as f:
        json.dump(eval_out, f, indent=1, default=str)

    print('frozen rules:', len(all_rules), 'candidates', len(cand_rules),
          'priority', len(priority_rules), 'ref', len(ref_rules))
    print('holdout n', len(hold), 'ET dates', eval_out['holdout_et_counts'])
    print('\nCANDIDATES:')
    for r in cand_rules:
        x = next(z for z in results if z['rule'] == r)
        print(f"  {r}: D n={x['discovery']['n']} hit={x['discovery']['hit']} price={x['discovery']['price']} edge={x['discovery']['edge']} folds={x['discovery']['folds_same_sign']}/{x['discovery']['folds_tested']} | H n={x['holdout']['n']} hit={x['holdout']['hit']} price={x['holdout']['price']} edge={x['holdout']['edge']} -> {x['verdict']}")
    print('\nPRIORITY:')
    for r in priority_rules:
        x = next(z for z in results if z['rule'] == r)
        print(f"  {r}: D n={x['discovery']['n']} hit={x['discovery']['hit']} price={x['discovery']['price']} edge={x['discovery']['edge']} | H n={x['holdout']['n']} hit={x['holdout']['hit']} price={x['holdout']['price']} edge={x['holdout']['edge']} -> {x['verdict']}")
    print('\nREFERENCE:')
    for r in ref_rules:
        x = next(z for z in results if z['rule'] == r)
        print(f"  {r}: D n={x['discovery']['n']} hit={x['discovery']['hit']} price={x['discovery']['price']} edge={x['discovery']['edge']} | H n={x['holdout']['n']} hit={x['holdout']['hit']} price={x['holdout']['price']} edge={x['holdout']['edge']} -> {x['verdict']}")
    print('\nverdict counts:', pd.Series([r['verdict'] for r in results]).value_counts().to_dict())
    print('holdout BH q<=0.10 passes:', int((q <= 0.10).sum()), 'bonf:', int((p <= 0.10 / m_all).sum()))
    print('per_slate_summary:', per_slate_summary)


if __name__ == '__main__':
    main()

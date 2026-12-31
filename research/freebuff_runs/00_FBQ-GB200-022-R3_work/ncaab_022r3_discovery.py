"""GB200-022-R3 discovery scan (NCAAB only, pre-holdout rows). Research only."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ncaab_022r3_defs as D  # noqa: E402

OUT = D.OUT
B = 2000
SEED = 20261230
BONF_ALPHA = 0.05


def boot_p(x, codes, rng):
    """Cluster bootstrap two-sided p for mean(x)=0 (resample clusters with replacement)."""
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan
    c = np.asarray(codes)
    _, inv = np.unique(c, return_inverse=True)
    C = inv.max() + 1
    if C < 2:
        return np.nan
    s = np.bincount(inv, weights=x, minlength=C)
    n = np.bincount(inv, minlength=C).astype(float)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B)
    den = W @ n
    num = W @ s
    with np.errstate(divide='ignore', invalid='ignore'):
        means = num / den
    means = means[np.isfinite(means)]
    if len(means) == 0:
        return np.nan
    p_le = ((means <= 0).sum() + 1) / (len(means) + 2)
    p_ge = ((means >= 0).sum() + 1) / (len(means) + 2)
    return float(min(1.0, 2.0 * min(p_le, p_ge)))


def eval_mask(df, mask, codes_game, codes_date, price_col='ask'):
    hit = df['hit'].values.astype(float)
    price = df[price_col].values.astype(float)
    x_full = hit - price
    m = np.asarray(mask, dtype=bool)
    n = int(m.sum())
    if n == 0:
        return dict(n=0, hit=np.nan, price=np.nan, edge=np.nan,
                    p_game=np.nan, p_date=np.nan, p_cons=np.nan)
    hit_m = hit[m].mean()
    price_m = price[m].mean()
    rng = np.random.default_rng(SEED)
    pg = boot_p(x_full[m], codes_game[m], rng)
    rng = np.random.default_rng(SEED + 1)
    pd_ = boot_p(x_full[m], codes_date[m], rng)
    return dict(n=n, hit=hit_m, price=price_m, edge=hit_m - price_m,
                p_game=pg, p_date=pd_, p_cons=np.nanmax([pg, pd_]))


def make_folds(dates, k):
    """Row-balanced chronological date folds; returns dict date->fold index."""
    s = pd.Series(dates)
    vc = s.value_counts().sort_index()
    total = vc.sum()
    boundaries = [total * i / k for i in range(1, k)]
    prev = 0.0
    fold = {}
    for dt, cnt in vc.items():
        fold[dt] = int(min(k - 1, np.searchsorted(boundaries, prev, side='right')))
        prev += cnt
    return fold


def bh_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    qv = ranked * m / (np.arange(1, m + 1))
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    out = np.empty(m)
    out[order] = qv
    q[ok] = out
    return q


def matched_contrast(df, arm_a, arm_b, group_cols, price_col='ask'):
    """Within-game matched contrast: per-game mean edge(a) - mean edge(b), paired games."""
    x = df['hit'].values.astype(float) - df[price_col].values.astype(float)
    key = df[group_cols].apply(lambda row: '|'.join(map(str, row)), axis=1).values
    a = np.asarray(arm_a, bool)
    b = np.asarray(arm_b, bool)
    tmp = pd.DataFrame({'key': key, 'x': x, 'a': a, 'b': b})
    ga = tmp[tmp['a']].groupby('key')['x'].agg(['mean', 'size'])
    gb = tmp[tmp['b']].groupby('key')['x'].agg(['mean', 'size'])
    common = ga.index.intersection(gb.index)
    if len(common) < 3:
        return dict(games=len(common), diff=np.nan, p_game=np.nan, p_date=np.nan,
                    p_cons=np.nan, a_mean=np.nan, b_mean=np.nan)
    diff = ga.loc[common, 'mean'] - gb.loc[common, 'mean']
    a_mean = (ga.loc[common, 'mean'] * ga.loc[common, 'size']).sum() / ga.loc[common, 'size'].sum()
    b_mean = (gb.loc[common, 'mean'] * gb.loc[common, 'size']).sum() / gb.loc[common, 'size'].sum()
    gkey_series = df[group_cols].apply(lambda row: '|'.join(map(str, row)), axis=1)
    g_dates = df.groupby(gkey_series)['cluster_date'].first()
    dmap = g_dates.reindex(common)
    rng = np.random.default_rng(SEED)
    pg = boot_p(diff.values, np.asarray(common), rng)
    dd = pd.DataFrame({'date': dmap.values, 'diff': diff.values})
    dmean = dd.groupby('date')['diff'].mean()
    rng = np.random.default_rng(SEED + 1)
    pd_ = boot_p(dmean.values, dmean.index.values, rng) if len(dmean) >= 3 else np.nan
    return dict(games=len(common), diff=float(diff.mean()), p_game=pg, p_date=pd_,
                p_cons=float(np.nanmax([pg, pd_])), a_mean=float(a_mean), b_mean=float(b_mean))


def stratified_diff(df, arm_a, arm_b, strata, price_col='ask'):
    """Stratified weighted edge(a)-edge(b) (weights n_a*n_b/(n_a+n_b)); cluster bootstrap
    by game and date on per-cluster influence contributions."""
    x = df['hit'].values.astype(float) - df[price_col].values.astype(float)
    a = np.asarray(arm_a, bool)
    b = np.asarray(arm_b, bool)
    tmp = pd.DataFrame({'s': np.asarray(strata, dtype=str), 'x': x, 'a': a, 'b': b,
                        'game': df['cluster_game'].astype(str).values,
                        'date': df['cluster_date'].astype(str).values})
    d_game = pd.Series(dtype=float)
    Wsum = 0.0
    rows = []
    na_tot = 0
    nb_tot = 0
    for s, g in tmp.groupby('s'):
        ga = g[g['a']]
        gb = g[g['b']]
        na, nb = len(ga), len(gb)
        if na == 0 or nb == 0:
            continue
        ma, mb = ga['x'].mean(), gb['x'].mean()
        w = na * nb / (na + nb)
        Wsum += w
        rows.append((s, na, nb, ma, mb, ma - mb, w))
        na_tot += na
        nb_tot += nb
        ca = ga.assign(contrib=ga['x'] * (w / na)).groupby('game')['contrib'].sum()
        cb = gb.assign(contrib=gb['x'] * (-w / nb)).groupby('game')['contrib'].sum()
        d_game = d_game.add(ca, fill_value=0.0).add(cb, fill_value=0.0)
    if Wsum == 0 or len(rows) == 0:
        return dict(n_a=0, n_b=0, games=0, strata_used=0, diff=np.nan,
                    p_game=np.nan, p_date=np.nan, p_cons=np.nan,
                    a_mean=np.nan, b_mean=np.nan)
    diff = float(sum(r[6] * (r[3] - r[4]) for r in rows) / Wsum)
    a_mean = float(sum(r[6] * r[3] for r in rows) / Wsum)
    b_mean = float(sum(r[6] * r[4] for r in rows) / Wsum)
    dg = (d_game / Wsum).values
    gids = d_game.index.astype(str).values
    rng = np.random.default_rng(SEED)
    pg = boot_p(dg, gids, rng)
    gdmap = tmp.groupby('game')['date'].first()
    dd = pd.Series(dg, index=gids).groupby(gdmap.reindex(gids).values).sum()
    rng = np.random.default_rng(SEED + 1)
    pd_ = boot_p(dd.values, dd.index.astype(str).values, rng) if len(dd) >= 3 else np.nan
    return dict(n_a=int(na_tot), n_b=int(nb_tot), games=int(len(gids)),
                strata_used=int(len(rows)), diff=diff, p_game=pg, p_date=pd_,
                p_cons=float(np.nanmax([pg, pd_])), a_mean=a_mean, b_mean=b_mean)


def main():
    # ---------------- load discovery universes ----------------
    u1 = D.load_u1()
    assert u1['date_s'].max() < '2026-12-28'
    u2 = D.load_u2(holdout=False)
    assert u2['date_s'].max() < '2026-12-28'
    u3 = D.load_u3(holdout=False)
    assert u3['date_s'].max() < '2026-12-28'
    fs = D.load_fs()
    assert fs['date_s'].max() < '2026-12-28'

    u1_m = D.u1_masks(u1)
    u2_m = D.u2_masks(u2)
    u3_m = D.u3_masks(u3)
    fs_m = D.fs_masks(fs)

    univ = {
        'U1': dict(df=u1, masks=u1_m, nfolds=4, need_all=False),
        'U2': dict(df=u2, masks=u2_m, nfolds=3, need_all=True),
        'U3': dict(df=u3, masks=u3_m, nfolds=3, need_all=True),
        'FS': dict(df=fs, masks=fs_m, nfolds=2, need_all=True),
    }
    for name, U in univ.items():
        df = U['df']
        U['cg'] = df['cluster_game'].astype(str).values
        U['cd'] = df['cluster_date'].astype(str).values
        if name == 'FS':
            U['fold_map'] = {s: i for i, s in enumerate(sorted(df['season'].unique()))}
            U['fold_dates'] = df['season'].values
        else:
            fm = make_folds(df['date_s'].values, U['nfolds'])
            U['fold_map'] = fm
            U['fold_dates'] = df['date_s'].values

    variants = D.build_variants()
    rows = []
    for v in variants:
        U = univ[v['universe']]
        df = U['df']
        mask = U['masks'][v['mask_key']]
        st = eval_mask(df, mask, U['cg'], U['cd'], 'ask')
        x_all = df['hit'].values.astype(float) - df['ask'].values.astype(float)
        edge_all = x_all[mask].mean() if mask.sum() else np.nan
        fm = U['fold_map']
        same, valid = 0, 0
        fdetail = []
        for f in sorted(set(fm.values())):
            dates_in = [d for d, ff in fm.items() if ff == f]
            fmask = mask & np.isin(U['fold_dates'], dates_in)
            nf = int(fmask.sum())
            if nf == 0:
                fdetail.append(f'F{f}:n=0')
                continue
            ef = x_all[fmask].mean()
            fdetail.append(f'F{f}:n={nf},e={ef*100:+.2f}pp')
            if nf >= 10:
                valid += 1
                if np.sign(ef) == np.sign(edge_all):
                    same += 1
        if U['need_all']:
            stable = (valid >= 2) and (same == valid)
        else:
            stable = (valid >= 3) and (same >= max(3, valid - 1))
        row = dict(v)
        row.update(st)
        row['fold_same'] = same
        row['fold_valid'] = valid
        row['fold_stable'] = bool(stable)
        row['fold_detail'] = '; '.join(fdetail)
        if v['universe'] == 'FS':
            row['price_fair'] = float(fs.loc[mask, 'fair'].mean()) if mask.sum() else np.nan
            row['edge_fair'] = float(fs.loc[mask, 'hit'].mean() - fs.loc[mask, 'fair'].mean()) if mask.sum() else np.nan
        rows.append(row)

    led = pd.DataFrame(rows)
    led['bh_q'] = bh_q(led['p_cons'].values)
    m_filters = len(led)
    led['bh_pass'] = led['bh_q'] <= 0.10
    led['bonf_alpha05'] = BONF_ALPHA / m_filters
    led['bonf_pass'] = led['p_cons'] <= (BONF_ALPHA / m_filters)
    led['disc_qualified'] = (led['n'] >= 20) & led['bh_pass'] & led['fold_stable']

    # ---------------- contrasts (NEW) ----------------
    crows = []

    def add_c(cid, universe, desc, st, novelty):
        d = dict(contrast_id=cid, universe=universe, contrast=desc, novelty=novelty)
        d.update(st)
        crows.append(d)

    # width x ask-band strata for U1
    u1_diag = D.u1_diag_masks(u1)
    wcat = np.where(u1['wc'].values <= 2, 'w<=2',
                    np.where(u1['wc'].values <= 5, 'w3-5', 'w>=6'))
    acat = np.where(u1['ask'].values < 0.90 - 1e-9, 'a85-90', 'a90-95')
    strata = np.char.add(np.char.add(wcat, '|'), acat)

    st = stratified_diff(u1, u1_diag['C02_spread_no_mlmax_ge90'], u1_diag['C01_spread_mlmax_ge90'], strata)
    add_c('C1', 'U1', 'U1 C02 (spread & no ML>=0.90) minus C01 (spread & ML>=0.90) edge vs ASK, width x ask-band stratified',
          st, 'NEW red-team matched design: width x ask-band stratified contrast of R2 C02 vs C01 (not tested in R2).')

    st = stratified_diff(u1, u1_diag['C05_spread_line_ge25'], u1_diag['C05comp_spread_line_15_24'], strata)
    add_c('C2', 'U1', 'U1 spread line >=25 minus spread line 15-24 edge vs ASK, width x ask-band stratified',
          st, 'NEW red-team matched design: width x ask-band stratified contrast of R2 C05 vs spread 15-24 (not tested in R2).')

    st = stratified_diff(u1, u1_diag['early_q_ge720'], u1_diag['late_q_le30'], strata)
    add_c('C3', 'U1', 'U1 quote >=720m (very early) minus quote <=30m (late) edge vs ASK, width x ask-band stratified',
          st, 'NEW matched design: very-early vs late line contrast with width/ask-band stratification.')

    # U3 matched within-game: spread side NO favorite minus underdog
    st = matched_contrast(u3, u3['kind'].eq('SPREAD') & u3['side_u'].eq('NO') & u3['is_fav'],
                          u3['kind'].eq('SPREAD') & u3['side_u'].eq('NO') & u3['is_underdog'], ['gid'])
    add_c('C4', 'U3', 'U3 matched within-game spread side NO favorite minus underdog edge vs ASK (discovery)',
          st, 'NEW: matched within-game favorite/underdog spread side-NO contrast on U3 discovery.')

    cled = pd.DataFrame(crows)

    # ---------------- red-team diagnostics on R2 CONFIRMED C02/C05 ----------------
    u1_hit = u1['hit'].values.astype(float)
    ask_v = u1['ask'].values.astype(float)
    mid_v = u1['mid'].values.astype(float)
    bid_v = u1['bid'].values.astype(float)
    cg_v = u1['cluster_game'].astype(str).values
    cd_v = u1['cluster_date'].astype(str).values
    season_v = np.where(u1['date_s'].values < '2026-08-01', '2025-26', '2026-27')

    arm_specs = [
        ('RT_C02', 'R2 C02: Spread & game has no ML quote >= 0.90', u1_diag['C02_spread_no_mlmax_ge90']),
        ('RT_C01', 'Context: Spread & game has ML quote >= 0.90', u1_diag['C01_spread_mlmax_ge90']),
        ('RT_C05', 'R2 C05: Spread line >= 25', u1_diag['C05_spread_line_ge25']),
        ('RT_C05comp', 'Context: Spread line 15-24', u1_diag['C05comp_spread_line_15_24']),
    ]
    rt = []
    for rid, rule, mask in arm_specs:
        mask = np.asarray(mask, bool)
        n = int(mask.sum())
        hit_m = u1_hit[mask].mean()
        ask_m = ask_v[mask].mean()
        mid_m = mid_v[mask].mean()
        bid_m = bid_v[mask].mean()
        rng = np.random.default_rng(SEED)
        pg_mid = boot_p((u1_hit - mid_v)[mask], cg_v[mask], rng)
        rng = np.random.default_rng(SEED + 1)
        pd_mid = boot_p((u1_hit - mid_v)[mask], cd_v[mask], rng)
        rng = np.random.default_rng(SEED + 2)
        pg_ask = boot_p((u1_hit - ask_v)[mask], cg_v[mask], rng)
        rng = np.random.default_rng(SEED + 3)
        pd_ask = boot_p((u1_hit - ask_v)[mask], cd_v[mask], rng)
        # leave-one-date-out negative share (dates with >=5 masked legs)
        dts = u1.loc[mask, 'date_s'].values
        e_ask = (u1_hit - ask_v)[mask]
        neg_dates = 0
        tot_dates = 0
        for dt in np.unique(dts):
            dm = dts == dt
            if dm.sum() >= 5:
                tot_dates += 1
                if e_ask[dm].mean() < 0:
                    neg_dates += 1
        # exclude Dec 2026
        excl = (u1['date_s'].values >= '2026-12-01') & (u1['date_s'].values <= '2026-12-31')
        edge_excl = ((u1_hit - ask_v)[mask & ~excl]).mean() if (mask & ~excl).sum() else np.nan
        e2526 = ((u1_hit - ask_v)[mask & (season_v == '2025-26')]).mean()
        e2627 = ((u1_hit - ask_v)[mask & (season_v == '2026-27')]).mean()
        rt.append(dict(diag_id=rid, diag_type='arm', rule=rule, n=n, hit=hit_m,
                       ask=ask_m, mid=mid_m, bid=bid_m,
                       edge_ask=hit_m - ask_m, edge_mid=hit_m - mid_m, edge_bid=hit_m - bid_m,
                       p_game_ask=pg_ask, p_date_ask=pd_ask,
                       p_cons_mid=float(np.nanmax([pg_mid, pd_mid])),
                       p_game_mid=pg_mid, p_date_mid=pd_mid,
                       loo_dates_neg=f'{neg_dates}/{tot_dates}',
                       excl_dec26_edge_ask=edge_excl,
                       season_2025_26_edge_ask=e2526, season_2026_27_edge_ask=e2627))

    # stratified matched differences as diagnostics too
    for did, rule, ma, mb in [
        ('RT_diff_C02_C01', 'Stratified C02 minus C01 (width x ask-band)', u1_diag['C02_spread_no_mlmax_ge90'], u1_diag['C01_spread_mlmax_ge90']),
        ('RT_diff_C05_1524', 'Stratified spread>=25 minus spread 15-24 (width x ask-band)', u1_diag['C05_spread_line_25'] if 'C05_spread_line_25' in u1_diag else u1_diag['C05_spread_line_ge25'], u1_diag['C05comp_spread_line_15_24']),
    ]:
        for metric, pcol in [('ask', 'ask'), ('mid', 'mid')]:
            st = stratified_diff(u1, ma, mb, strata, price_col=pcol)
            rt.append(dict(diag_id=f'{did}_{metric}', diag_type='strat_diff',
                           rule=f'{rule} edge vs {metric.upper()}',
                           n_a=st['n_a'], n_b=st['n_b'], games=st['games'],
                           strata_used=st['strata_used'], diff=st['diff'],
                           a_mean=st['a_mean'], b_mean=st['b_mean'],
                           p_game=st['p_game'], p_date=st['p_date'], p_cons=st['p_cons']))
    diag = pd.DataFrame(rt)

    # global BH (informational) across filters + contrasts + diagnostics p_cons where available
    p_all = list(led['p_cons'].values) + list(cled['p_cons'].values)
    diag_p = diag['p_cons'].fillna(diag.get('p_cons_mid', pd.Series(dtype=float)))
    p_all = p_all + list(diag_p.fillna(1.0).values)
    p_all = np.array([p if np.isfinite(p) else 1.0 for p in p_all], float)
    qg = bh_q(p_all)
    led['global_bh_q'] = qg[:m_filters]
    cled['global_bh_q'] = qg[m_filters:m_filters + len(cled)]
    diag['global_bh_q'] = qg[m_filters + len(cled):]

    # ---------------- write outputs ----------------
    led.to_csv(OUT / 'discovery_filters_ledger.csv', index=False)
    cled.to_csv(OUT / 'discovery_contrasts_ledger.csv', index=False)
    diag.to_csv(OUT / 'redteam_diagnostics.csv', index=False)

    frozen = {
        'pass': 'GB200-022-R3',
        'seed': SEED,
        'B': B,
        'n_filters': int(len(led)),
        'n_contrasts': int(len(cled)),
        'filters': [{k: (v if not isinstance(v, (np.bool_, np.integer, np.floating)) else v.item())
                     for k, v in r.items() if k not in ('fold_detail', 'hold_note2')}
                    for r in led[['variant_id', 'family', 'universe', 'rule', 'mask_key', 'metric',
                                  'hold_key', 'hold_note', 'novelty']].to_dict('records')],
        'contrasts': cled[['contrast_id', 'universe', 'contrast', 'novelty']].to_dict('records'),
    }
    txt = json.dumps(frozen, sort_keys=True, indent=1, default=str)
    (OUT / 'frozen_rules.json').write_text(txt)
    sha = hashlib.sha256(txt.encode()).hexdigest()
    (OUT / 'frozen_rules.sha256').write_text(sha + '\n')
    led[['variant_id', 'family', 'universe', 'rule', 'mask_key', 'metric', 'hold_key']].to_csv(
        OUT / 'frozen_variants.csv', index=False)

    summary = {
        'n_filters': int(len(led)),
        'n_contrasts': int(len(cled)),
        'n_diag': int(len(diag)),
        'bh_pass_filters': int(led['bh_pass'].sum()),
        'bonf_pass_filters': int(led['bonf_pass'].sum()),
        'qualified_filters': int(led['disc_qualified'].sum()),
        'universe_sizes': {'U1': int(len(u1)), 'U2': int(len(u2)), 'U3': int(len(u3)), 'FS': int(len(fs))},
        'frozen_sha256': sha,
    }
    (OUT / 'discovery_summary.json').write_text(json.dumps(summary, indent=1, default=str))

    print('=== DISCOVERY SUMMARY ===')
    print(json.dumps(summary, indent=1, default=str))
    print('\n=== FILTERS (all) ===')
    cols = ['variant_id', 'universe', 'rule', 'n', 'hit', 'price', 'edge', 'p_cons', 'bh_q',
            'fold_same', 'fold_valid', 'fold_stable', 'disc_qualified']
    tmp = led[cols].copy()
    for c in ['hit', 'price', 'edge']:
        tmp[c] = (tmp[c] * 100).round(2)
    tmp['p_cons'] = tmp['p_cons'].round(4)
    tmp['bh_q'] = tmp['bh_q'].round(4)
    print(tmp.to_string(index=False))
    print('\n=== QUALIFIED FILTERS ===')
    q = led[led['disc_qualified']]
    print(q[['variant_id', 'universe', 'rule', 'n', 'hit', 'price', 'edge', 'hold_key']].to_string(index=False))
    print('\n=== CONTRASTS ===')
    print(cled[['contrast_id', 'universe', 'contrast', 'n_a', 'n_b', 'games', 'diff', 'p_game', 'p_date', 'p_cons']].to_string(index=False))
    print('\n=== RED-TEAM DIAGNOSTICS ===')
    print(diag.to_string(index=False))


if __name__ == '__main__':
    main()

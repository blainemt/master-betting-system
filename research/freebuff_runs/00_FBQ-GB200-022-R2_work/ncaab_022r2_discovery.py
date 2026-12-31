"""GB200-022-R2 discovery scan (NCAAB only, pre-holdout rows). Research only."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ncaab_022r2_defs as D  # noqa: E402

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
    # remap codes to 0..C-1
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
    cum = vc.cumsum()
    total = vc.sum()
    boundaries = [total * i / k for i in range(1, k)]
    prev = 0.0
    fold = {}
    for dt, cnt in vc.items():
        fold[dt] = int(min(k - 1, np.searchsorted(boundaries, prev, side='right')))
        prev += cnt
    return fold


def fold_stability(df, mask, dates, fold_map, min_edge=0.0):
    """Same-sign fold count. Valid fold requires n>= min_n; sign vs overall edge sign."""
    m = np.asarray(mask, dtype=bool)
    x = (df['hit'].values - df[df.attrs.get('price_col', 'ask')].values.astype(float))
    edge_all = x[m].mean() if m.sum() else np.nan
    rows = []
    valid = 0
    same = 0
    for f in sorted(set(fold_map.values())):
        fmask = m & np.isin(dates, [d for d, ff in fold_map.items() if ff == f])
        n = int(fmask.sum())
        if n == 0:
            rows.append((f, 0, np.nan))
            continue
        e = x[fmask].mean()
        rows.append((f, n, e))
        if n >= 10:
            valid += 1
            if np.sign(e) == np.sign(edge_all):
                same += 1
    return same, valid, rows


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
    # date per game: first 2 chars? game key contains no date; map game->date from df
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
        'U1': dict(df=u1, masks=u1_m, nfolds=4, min_n=10, need_all=False),
        'U2': dict(df=u2, masks=u2_m, nfolds=3, min_n=10, need_all=True),
        'U3': dict(df=u3, masks=u3_m, nfolds=3, min_n=10, need_all=True),
        'FS': dict(df=fs, masks=fs_m, nfolds=2, min_n=10, need_all=True),
    }
    for name, U in univ.items():
        df = U['df']
        U['df'].attrs['price_col'] = 'ask'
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
        # folds using specified fold dates
        fm = U['fold_map']
        df_f = df.copy()
        df_f.attrs['price_col'] = 'ask'
        # evaluate folds manually with fold map over fold_dates
        x_all = df['hit'].values.astype(float) - df['ask'].values.astype(float)
        edge_all = x_all[mask].mean() if mask.sum() else np.nan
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
            stable = (valid >= 2) and (same == valid) if valid >= 2 else False
        else:
            stable = (valid >= 3) and (same >= max(3, valid - 1)) if valid >= 3 else False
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
    # BH across the 45 new filters (p_cons)
    led['bh_q'] = bh_q(led['p_cons'].values)
    m_filters = len(led)
    led['bh_pass'] = led['bh_q'] <= 0.10
    led['bonf_alpha05'] = BONF_ALPHA / m_filters
    led['bonf_pass'] = led['p_cons'] <= (BONF_ALPHA / m_filters)
    led['disc_qualified'] = (led['n'] >= 20) & led['bh_pass'] & led['fold_stable']
    # FS is supporting only -> never certified edge; qualification still shown

    # ---------------- contrasts (NEW) ----------------
    crows = []

    def add_c(cid, universe, desc, st, novelty):
        d = dict(contrast_id=cid, universe=universe, contrast=desc, novelty=novelty)
        d.update(st)
        crows.append(d)

    # U1 matched within-game x family: Total and ML side NO - YES
    for cid, fam, desc in [
        ('K1', 'Total', 'U1 matched within-game Total side NO minus YES edge vs ASK'),
        ('K2', 'ML', 'U1 matched within-game ML side NO minus YES edge vs ASK'),
    ]:
        arm_a = u1['fam'].eq(fam) & u1['side_l'].eq('no')
        arm_b = u1['fam'].eq(fam) & u1['side_l'].eq('yes')
        st = matched_contrast(u1, arm_a, arm_b, ['gd', 'fam'])
        add_c(cid, 'U1', desc, st,
              'NEW: R1 only contrasted Spread side NO-YES; this extends the matched within-game side asymmetry to Total and ML.')
    # K3 U1 matched within-game Spread x line side NO - YES
    arm_a = u1['fam'].eq('Spread') & u1['side_l'].eq('no')
    arm_b = u1['fam'].eq('Spread') & u1['side_l'].eq('yes')
    st = matched_contrast(u1, arm_a, arm_b, ['gd', 'fam', 'line'])
    add_c('K3', 'U1', 'U1 matched within-game Spread x line side NO minus YES edge vs ASK', st,
          'NEW matched design: spreads matched at the exact line (R1 matched within game only).')

    # U3 matched within-game x kind side NO - YES (discovery)
    arm_a = u3['side_u'].eq('NO')
    arm_b = u3['side_u'].eq('YES')
    st = matched_contrast(u3, arm_a, arm_b, ['gid', 'kind'])
    add_c('K4', 'U3', 'U3 matched within-game x kind side NO minus YES edge vs ASK (discovery)', st,
          'NEW: multi-date U3 test of the R1 open side-NO asymmetry lead.')
    # U3 matched within-game SPREAD minus TOTAL
    arm_a = u3['kind'].eq('SPREAD')
    arm_b = u3['kind'].eq('TOTAL')
    st = matched_contrast(u3, arm_a, arm_b, ['gid'])
    add_c('K6', 'U3', 'U3 matched within-game SPREAD minus TOTAL edge vs ASK (discovery)', st,
          'NEW: matched within-game market contrast on U3 multi-date discovery.')

    cled = pd.DataFrame(crows)

    # ---------------- red-team diagnostics on R1 CONFIRMED E rules ----------------
    rt = []
    u1_hit = u1['hit'].values.astype(float)
    for rid, fn in D.R1_E_RULES.items():
        mask = np.asarray(fn(u1), bool)
        n = int(mask.sum())
        hit_m = u1_hit[mask].mean()
        ask_m = u1.loc[mask, 'ask'].mean()
        mid_m = u1.loc[mask, 'mid'].mean()
        bid_m = u1.loc[mask, 'bid'].mean()
        rng = np.random.default_rng(SEED)
        pg_mid = boot_p((u1_hit - u1['mid'].values.astype(float))[mask], u1['cluster_game'].astype(str).values[mask], rng)
        rng = np.random.default_rng(SEED + 1)
        pd_mid = boot_p((u1_hit - u1['mid'].values.astype(float))[mask], u1['cluster_date'].astype(str).values[mask], rng)
        rng = np.random.default_rng(SEED + 2)
        pg_ask = boot_p((u1_hit - u1['ask'].values.astype(float))[mask], u1['cluster_game'].astype(str).values[mask], rng)
        rt.append(dict(diag_id=f'RT_{rid}', rule=f'R1 {rid} rule', n=n,
                       hit=hit_m, ask=ask_m, mid=mid_m, bid=bid_m,
                       edge_ask=hit_m - ask_m, edge_mid=hit_m - mid_m, edge_bid=hit_m - bid_m,
                       p_cons_mid=float(np.nanmax([pg_mid, pd_mid])), p_game_ask=pg_ask))
    rtdf = pd.DataFrame(rt)

    # width-matched grid contrasts: grid ask (85/90/95) minus off-grid within width stratum
    wmasks = {
        'tight_le2': u1['w'].values <= 0.0201,
        'mid_3_5': (u1['w'].values >= 0.0299) & (u1['w'].values <= 0.0501),
        'wide_ge6': u1['w'].values >= 0.0599,
    }
    gmask = u1['grid_ask'].values
    wrows = []
    for sname, wm in wmasks.items():
        ga = gmask & wm
        gb = (~gmask) & wm
        x = u1_hit - u1['ask'].values.astype(float)
        key = u1['cluster_game'].astype(str).values
        tmp = pd.DataFrame({'key': key, 'x': x, 'a': ga, 'b': gb})
        A = tmp[tmp['a']].groupby('key')['x'].mean()
        B_ = tmp[tmp['b']].groupby('key')['x'].mean()
        common = A.index.intersection(B_.index)
        diff = A.loc[common] - B_.loc[common]
        rng = np.random.default_rng(SEED)
        pg = boot_p(diff.values, np.asarray(common), rng) if len(common) >= 3 else np.nan
        dmap = u1.groupby('cluster_game')['cluster_date'].first().reindex(common)
        dd = pd.DataFrame({'date': dmap.values, 'diff': diff.values}).groupby('date')['diff'].mean()
        rng = np.random.default_rng(SEED + 1)
        pd_ = boot_p(dd.values, dd.index.values, rng) if len(dd) >= 2 else np.nan
        wrows.append(dict(diag_id=f'RT_griddiff_{sname}', rule=f'Grid minus off-grid ask within width {sname}',
                          n=len(common), grid_n=int(ga.sum()), off_n=int(gb.sum()),
                          grid_edge=x[ga].mean() if ga.sum() else np.nan,
                          off_edge=x[gb].mean() if gb.sum() else np.nan,
                          diff=float(diff.mean()) if len(common) else np.nan,
                          p_game=pg, p_date=pd_, p_cons=float(np.nanmax([pg, pd_]))))
    wdf = pd.DataFrame(wrows)
    diag = pd.concat([rtdf, wdf], ignore_index=True, sort=False)

    # global BH across filters + contrasts + diagnostics (informational)
    all_p = list(led['p_cons'].values) + list(cled['p_cons'].values) + list(
        diag['p_cons_mid'].fillna(diag['p_cons']).values)
    all_p = np.array([p if np.isfinite(p) else 1.0 for p in all_p], float)
    q_global = bh_q(all_p)
    led['global_bh_q'] = q_global[:m_filters]
    cled['global_bh_q'] = q_global[m_filters:m_filters + len(cled)]
    diag['global_bh_q'] = q_global[m_filters + len(cled):]

    # ---------------- write outputs ----------------
    led.to_csv(OUT / 'discovery_filters_ledger.csv', index=False)
    cled.to_csv(OUT / 'discovery_contrasts_ledger.csv', index=False)
    diag.to_csv(OUT / 'redteam_diagnostics.csv', index=False)

    # freeze file: all variant definitions + contrast definitions
    frozen = {
        'pass': 'GB200-022-R2',
        'seed': SEED,
        'B': B,
        'n_filters': int(len(led)),
        'n_contrasts': int(len(cled)),
        'filters': [{k: (v if not isinstance(v, (np.bool_, np.integer, np.floating)) else v.item())
                     for k, v in r.items() if k not in ('fold_detail',)}
                    for r in led[['variant_id', 'family', 'universe', 'rule', 'mask_key', 'metric',
                                  'hold_key', 'hold_note', 'novelty']].to_dict('records')],
        'contrasts': cled[['contrast_id', 'universe', 'contrast', 'novelty']].to_dict('records'),
    }
    txt = json.dumps(frozen, sort_keys=True, indent=1)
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
    (OUT / 'discovery_summary.json').write_text(json.dumps(summary, indent=1))

    print('=== DISCOVERY SUMMARY ===')
    print(json.dumps(summary, indent=1))
    print('\n=== FILTERS (all 45) ===')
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
    print(cled[['contrast_id', 'universe', 'contrast', 'games', 'diff', 'p_game', 'p_date', 'p_cons']].to_string(index=False))
    print('\n=== RED-TEAM DIAGNOSTICS ===')
    print(diag.to_string(index=False))


if __name__ == '__main__':
    main()

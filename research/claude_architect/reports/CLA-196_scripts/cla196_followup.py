#!/usr/bin/env python3
"""CLA-196 follow-up checks: per-date fold table, paired Brier tests, tie-robust top-16, thin-history (evidence gate) breakdown.
Run after cla196_wf.py: python3 -I cla196_followup.py
"""
import numpy as np, pandas as pd
R = '/workspace/master-betting/research/claude_architect/reports'
S = R + '/CLA-196_scripts'
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_columns', 40)
pd.set_option('display.float_format', lambda v: '%.4f' % v)


def cs(e, d):
    e = np.asarray(e, float); n = len(e)
    if n == 0:
        return 0, np.nan, np.nan
    mu = e.mean()
    g = pd.Series(e - mu).groupby(np.asarray(d)).sum().values
    D = len(g)
    se = np.sqrt(D / (D - 1) * (g ** 2).sum()) / n if D > 1 else np.nan
    return n, mu, se


wf = pd.read_json(S + '/wf_trk_iso.jsonl', lines=True, dtype={'g': str})
wf['d'] = wf.d.astype(str).str[:10]
T = wf[wf.w <= 0.0501].copy()

print('### H1. Per test date, legs with model c >= 0.90 (tight quotes)')
rows = []
for d, g in T[T.c >= 0.90].groupby('d'):
    rows.append(dict(date=d, ncal=int(g.ncal.iloc[0]), n=len(g), hit=g.y.mean(), c=g.c.mean(), iso=g.ip.mean(), iso_cat=g.ic.mean(), mid=g.m.mean(),
                     brier_c=((g.y - g.c) ** 2).mean(), brier_iso_cat=((g.y - g.ic) ** 2).mean(), brier_mid=((g.y - g.m) ** 2).mean()))
print(pd.DataFrame(rows).to_string(index=False))

print('\n### H2. Per test date, legs priced mid >= 0.90 (tight quotes)')
rows = []
for d, g in T[T.m >= 0.90].groupby('d'):
    rows.append(dict(date=d, n=len(g), hit=g.y.mean(), mid=g.m.mean(), ask=g.a.mean(), c=g.c.mean(), iso_cat=g.ic.mean(),
                     brier_mid=((g.y - g.m) ** 2).mean(), brier_c=((g.y - g.c) ** 2).mean(), brier_iso_cat=((g.y - g.ic) ** 2).mean()))
print(pd.DataFrame(rows).to_string(index=False))

print('\n### H3. Paired Brier differences (date-clustered SE); negative = first score better')
rows = []
for lab, df in [('all tight test legs', T), ('model c>=0.90', T[T.c >= 0.90]), ('mid>=0.90', T[T.m >= 0.90]), ('ask>=0.90', T[T.a >= 0.90])]:
    for a_, b_ in [('ip', 'c'), ('ic', 'c'), ('ic', 'm'), ('c', 'm'), ('im', 'm'), ('mn', 'm')]:
        n, mu, se = cs((df.y - df[a_]) ** 2 - (df.y - df[b_]) ** 2, df.d)
        days_better = int((df.assign(e=(df.y - df[a_]) ** 2 - (df.y - df[b_]) ** 2).groupby('d').e.mean() < 0).sum())
        rows.append(dict(set=lab, first=a_, second=b_, n=n, dBrier=mu, se=se, z=mu / se if se else np.nan, days_first_better=days_better, days=df.d.nunique()))
print(pd.DataFrame(rows).to_string(index=False))

print('\n### H4. Log loss (clipped to [0.005, 0.995])')
rows = []
for lab, df in [('all tight test legs', T), ('model c>=0.90', T[T.c >= 0.90]), ('mid>=0.90', T[T.m >= 0.90])]:
    r = dict(set=lab, n=len(df))
    for sc in ['c', 'ip', 'ic', 'm']:
        q = df[sc].clip(0.005, 0.995)
        r['ll_' + sc] = float(-(df.y * np.log(q) + (1 - df.y) * np.log(1 - q)).mean())
    rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))

print('\n### H5. Top-16 one-leg-per-game per slate, 300 random tie-breaks')
rng = np.random.default_rng(196)
rows = []
for sc in ['c', 'ic', 'm', 'mn', 'a']:
    hs = []; pf = []; cj = []
    for rep in range(300):
        tot = hits = perf = 0; lj = []
        for d, g in T.groupby('d'):
            gg = g.iloc[rng.permutation(len(g))].sort_values(sc, ascending=False, kind='stable').drop_duplicates('g').head(16)
            if len(gg) < 16:
                continue
            tot += 16; hits += gg.y.sum(); perf += int(gg.y.sum() == 16); lj.append(np.exp(np.log(gg[sc]).sum()))
        hs.append(hits / tot); pf.append(perf); cj.append(np.mean(lj))
    rows.append(dict(rank_by=sc, slates=tot // 16, mean_hit=np.mean(hs), sd_hit=np.std(hs), mean_perfect=np.mean(pf), min_perfect=int(np.min(pf)), max_perfect=int(np.max(pf)), mean_claimed_joint=np.mean(cj)))
print(pd.DataFrame(rows).to_string(index=False))
# realized joint benchmark: all-hit frequency vs claimed joint under mid for mid-ranked sets is in the columns above

print('\n### H6. Evidence gate (thin category history) on placed legs')
p = pd.read_json(R + '/CLA-103_scripts/panel_plc.jsonl', lines=True, dtype={'g': str})
p = p[(p.a >= 0.5) & (p.a < 1)].copy(); p['d'] = p.d.astype(str).str[:10]
p['cls'] = np.where(p.prot, 'PROT_YES', np.where(p.fam.str.contains('SPREAD|TOTAL|GAME|WIN'), 'LINE_' + p.sd, np.where(p.sd == 'yes', 'YES_PROP', 'NO_PROP')))
p['cat1'] = p.sp + '|' + p.cls; p['cat2'] = p.sp + '|' + p.fam + '|' + p.sd + '|' + p.prot.astype(str)
ds = sorted(p.d.unique())
for catcol in ['cat1', 'cat2']:
    parts = []
    for i in range(10, len(ds)):
        tr = p[p.d < ds[i]]; te = p[p.d == ds[i]].copy()
        cnt = tr.groupby(catcol).size()
        te['pn'] = te[catcol].map(cnt).fillna(0).astype(int); parts.append(te)
    o = pd.concat(parts)
    o['age'] = pd.cut(o.pn, [-1, 0, 9, 29, 99, 299, 100000], labels=['0', '1-9', '10-29', '30-99', '100-299', '300+'])
    rows = []
    for sub, d0 in [('all prices', o), ('ask>=0.90', o[o.a >= 0.90])]:
        for k, g in d0.groupby('age', observed=True):
            n, mu, se = cs(g.y - g.a, g.d)
            rows.append(dict(cat=catcol, sub=sub, prior_legs=k, n=n, dates=g.d.nunique(), hit=g.y.mean(), ask=g.a.mean(), gap_pp=100 * mu, se_pp=100 * se))
    print(pd.DataFrame(rows).to_string(index=False))
    rows = []
    for N in [15, 30, 50]:
        for sub, d0 in [('all', o), ('excl PROT_YES', o[o.cls != 'PROT_YES']), ('ask>=0.90 excl PROT_YES', o[(o.cls != 'PROT_YES') & (o.a >= 0.90)])]:
            th = d0[d0.pn < N]; ot = d0[d0.pn >= N]
            n, mu, se = cs(th.y - th.a, th.d); n2, mu2, se2 = cs(ot.y - ot.a, ot.d)
            rows.append(dict(cat=catcol, N=N, sub=sub, thin_n=n, thin_dates=th.d.nunique(), thin_gap_pp=100 * mu, thin_se=100 * se, rest_n=n2, rest_gap_pp=100 * mu2, rest_se=100 * se2))
    print(pd.DataFrame(rows).to_string(index=False))
    th = o[o.pn < 30]
    print('thin (N=30) composition by class:'); print(th.groupby('cls').apply(lambda g: pd.Series(dict(n=len(g), hit=g.y.mean(), ask=g.a.mean(), gap_pp=100 * (g.y - g.a).mean())), include_groups=False).to_string())
    print('thin (N=30) composition by sport:'); print(th.groupby('sp').apply(lambda g: pd.Series(dict(n=len(g), hit=g.y.mean(), ask=g.a.mean(), gap_pp=100 * (g.y - g.a).mean())), include_groups=False).to_string())
    th2 = th.assign(mon=th.d.str[:7])
    print('thin (N=30) by month:'); print(th2.groupby('mon').apply(lambda g: pd.Series(dict(n=len(g), hit=g.y.mean(), ask=g.a.mean(), gap_pp=100 * (g.y - g.a).mean())), include_groups=False).to_string())
    # stratified contrast within sport x class x month
    o['mon'] = o.d.str[:7]; o['thin'] = o.pn < 30; o['e'] = o.y - o.a
    st = o.groupby(['sp', 'cls', 'mon', 'thin']).e.agg(['size', 'mean']).unstack('thin').dropna()
    if len(st):
        wts = st[('size', True)]; diff = st[('mean', True)] - st[('mean', False)]
        print('stratified thin-minus-rest gap within sport x class x month: strata=%d thin_legs=%d diff_pp=%.3f' % (len(st), int(wts.sum()), 100 * float((diff * wts).sum() / wts.sum())))
        print(st.to_string())
    print()
print('DONE')

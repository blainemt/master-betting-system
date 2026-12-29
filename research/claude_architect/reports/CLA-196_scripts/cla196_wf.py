#!/usr/bin/env python3
"""CLA-196 walk-forward tests of the "niche open models / repos" recipes.
Reads only JSONL extracts written by earlier CLA briefs. No database, no network, no production code.
Run: python3 -I cla196_wf.py  (from any directory)
"""
import json, numpy as np, pandas as pd
R ='/workspace/master-betting/research/claude_architect/reports'
S = R + '/CLA-196_scripts'
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_columns', 40)
pd.set_option('display.float_format', lambda v: '%.4f' % v)


def cs(e, d):
    """n, mean, date-clustered SE of e."""
    e = np.asarray(e, float); n = len(e)
    if n == 0:
        return 0, np.nan, np.nan
    mu = e.mean()
    g = pd.Series(e - mu).groupby(np.asarray(d)).sum().values
    D = len(g)
    se = np.sqrt(D / (D - 1) * (g ** 2).sum()) / n if D > 1 else np.nan
    return n, mu, se


class Iso:
    """Pool-adjacent-violators isotonic fit (numpy only). Prediction interpolates linearly between
    block end points and clips outside the training range, like scikit-learn's IsotonicRegression."""

    def __init__(self, x, y):
        d = pd.DataFrame({'x': np.asarray(x, float), 'y': np.asarray(y, float)}).groupby('x').agg(w=('y', 'size'), s=('y', 'sum')).reset_index()
        xs = d.x.values; w = d.w.values.astype(float); s = d.s.values
        vals = []; wts = []; lo = []; hi = []
        for i in range(len(xs)):
            vals.append(s[i] / w[i]); wts.append(w[i]); lo.append(xs[i]); hi.append(xs[i])
            while len(vals) > 1 and vals[-2] > vals[-1]:
                wt = wts[-2] + wts[-1]
                v = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / wt
                l = lo[-2]; h = hi[-1]
                vals[-2:] = [v]; wts[-2:] = [wt]; lo[-2:] = [l]; hi[-2:] = [h]
        kx = []; ky = []
        for v, l, h in zip(vals, lo, hi):
            kx.append(l); ky.append(v)
            if h > l:
                kx.append(h); ky.append(v)
        self.kx = np.array(kx); self.ky = np.array(ky)

    def predict(self, x):
        return np.interp(np.asarray(x, float), self.kx, self.ky)


def iso_fit(x, y):
    return Iso(x, y)


def row(df, pcol, label, dcol='d', ref=None):
    y = df.y.values.astype(float); p = df[pcol].values.astype(float)
    n, mu, se = cs(y - p, df[dcol])
    r = dict(set=label, score=pcol, n=n, dates=df[dcol].nunique(), hit=y.mean() if n else np.nan, claimed=p.mean() if n else np.nan,
             gap_pp=100 * mu, se_pp=100 * se, brier=((y - p) ** 2).mean() if n else np.nan)
    if ref is not None and n:
        q = df[ref].values.astype(float)
        _, dm, ds = cs((y - p) ** 2 - (y - q) ** 2, df[dcol])
        r['dBrier_vs_' + ref] = dm; r['dB_se'] = ds
    return r


def show(title, rows):
    print('\n### ' + title)
    print(pd.DataFrame(rows).to_string(index=False))


# ---------------------------------------------------------------- A. isotonic + EV selection (edge-nba / edge-models)
b = pd.read_json(R + '/CLA-186_scripts/base.jsonl', lines=True, dtype={'g': str})
b = b[b.c.notna() & b.m.notna() & b.a.notna()].copy()
b['w'] = 2 * (b.a - b.m)
print('fam counts'); print(b.groupby(['sp', 'fam', 'sd']).size().to_string())
isprop = b.fam.str.contains('player')
b['cls'] = np.where(isprop, np.where(b.sd == 'yes', 'PROP_YES', 'PROP_NO'), 'LINE_' + b.sd)
b['cat'] = b.sp + '|' + b.cls
dates = sorted(b.d.unique()); print('dates', len(dates), dates[0], dates[-1])
parts = []
for i in range(7, len(dates)):
    td = dates[i]; tr = b[b.d < td]; te = b[b.d == td].copy()
    te['ip'] = iso_fit(tr.c, tr.y).predict(te.c.values)
    te['im'] = iso_fit(tr.m, tr.y).predict(te.m.values)
    te['ic'] = te.ip
    te['ncal'] = len(tr)
    for cat, g in te.groupby('cat'):
        trc = tr[tr.cat == cat]
        if len(trc) >= 300:
            te.loc[g.index, 'ic'] = iso_fit(trc.c, trc.y).predict(g.c.values)
    parts.append(te)
wf = pd.concat(parts); wf['mn'] = np.minimum(wf.ic, wf.m)
wf.to_json(S + '/wf_trk_iso.jsonl', orient='records', lines=True)
T = wf[wf.w <= 0.0501]
print('walk-forward test legs', len(wf), 'tight (width<=5c)', len(T), 'dates', wf.d.nunique(), wf.d.min(), wf.d.max())
rows = []
for lab, df in [('ALL test legs (tight)', T), ('model c>=0.90', T[T.c >= 0.90]), ('iso(c)>=0.90', T[T.ip >= 0.90]), ('iso_cat(c)>=0.90', T[T.ic >= 0.90]),
                ('priced mid>=0.90', T[T.m >= 0.90]), ('priced mid>=0.95', T[T.m >= 0.95])]:
    for sc in ['c', 'ip', 'ic', 'm', 'im', 'mn']:
        rows.append(row(df, sc, lab, ref='m'))
show('A1. Tracked Kalshi legs, walk-forward (test dates idx 7+): score comparison', rows)
rows = []
for sp in ['nba', 'ncaab', 'nhl']:
    for lab, df in [(sp + ' model c>=0.90', T[(T.sp == sp) & (T.c >= 0.90)]), (sp + ' iso_cat>=0.90', T[(T.sp == sp) & (T.ic >= 0.90)]), (sp + ' mid>=0.90', T[(T.sp == sp) & (T.m >= 0.90)])]:
        for sc in ['c', 'ic', 'm']:
            rows.append(row(df, sc, lab, ref='m'))
show('A2. By sport', rows)
rows = []
for cls in ['PROP_YES', 'PROP_NO', 'LINE_yes', 'LINE_no']:
    for lab, df in [(cls + ' model c>=0.90', T[(T.cls == cls) & (T.c >= 0.90)]), (cls + ' iso_cat>=0.90', T[(T.cls == cls) & (T.ic >= 0.90)]), (cls + ' mid>=0.90', T[(T.cls == cls) & (T.m >= 0.90)])]:
        for sc in ['c', 'ic', 'm']:
            rows.append(row(df, sc, lab, ref='m'))
show('A3. By leg class (PROP_YES = floor-type YES props, PROP_NO = NO ceilings)', rows)
rows = []
for lab, df in [('Dec10-25 iso_cat>=0.90', T[(T.h == 0) & (T.ic >= 0.90)]), ('Dec26 holdout iso_cat>=0.90', T[(T.h == 1) & (T.ic >= 0.90)]),
                ('Dec10-25 mid>=0.90', T[(T.h == 0) & (T.m >= 0.90)]), ('Dec26 holdout mid>=0.90', T[(T.h == 1) & (T.m >= 0.90)])]:
    for sc in ['c', 'ic', 'm']:
        rows.append(row(df, sc, lab, dcol='g', ref='m'))
show('A4. Dec 26 holdout vs earlier (SE clustered by game here)', rows)
rows = []
for sc in ['c', 'ic', 'm']:
    for lo, hi in [(0.90, 0.93), (0.93, 0.95), (0.95, 0.97), (0.97, 1.01)]:
        df = T[(T[sc] >= lo) & (T[sc] < hi)]
        rows.append(row(df, sc, '%s in [%.2f,%.2f)' % (sc, lo, hi)))
show('A5. Reliability buckets at 90%+ (each score bucketed on itself)', rows)
rows = []
for amin in [0.80, 0.90]:
    for sc in ['c', 'ip', 'ic']:
        for tau in [0.0, 0.02, 0.03, 0.05]:
            df = T[(T.a >= amin) & (T[sc] - T.a >= tau)]
            n, mu, se = cs(df.y - df.a, df.d); n2, mu2, se2 = cs(df.y - df.m, df.d)
            rows.append(dict(ask_min=amin, score=sc, tau=tau, n=n, dates=df.d.nunique(), hit=df.y.mean(), ask=df.a.mean(), mid=df.m.mean(), claimed=df[sc].mean(),
                             hit_minus_ask_pp=100 * mu, se_pp=100 * se, hit_minus_mid_pp=100 * mu2, pnl_per_1usd=(df.y / df.a - 1).mean() if n else np.nan))
        df = T[(T.a >= amin) & (T.ic - T.a < 0)]
        n, mu, se = cs(df.y - df.a, df.d); n2, mu2, se2 = cs(df.y - df.m, df.d)
        rows.append(dict(ask_min=amin, score='ic (negative EV rest)', tau=np.nan, n=n, dates=df.d.nunique(), hit=df.y.mean(), ask=df.a.mean(), mid=df.m.mean(), claimed=df.ic.mean(),
                         hit_minus_ask_pp=100 * mu, se_pp=100 * se, hit_minus_mid_pp=100 * mu2, pnl_per_1usd=(df.y / df.a - 1).mean()))
show('A6. EV selection: legs with score - ask >= tau (tight quotes)', rows)
rows = []
for sp in ['nba', 'ncaab', 'nhl']:
    for cls in ['PROP_YES', 'PROP_NO', 'LINE_yes', 'LINE_no']:
        df = T[(T.sp == sp) & (T.cls == cls) & (T.a >= 0.80) & (T.ic - T.a >= 0.02)]
        if len(df) < 20:
            continue
        n, mu, se = cs(df.y - df.a, df.d)
        rows.append(dict(sport=sp, cls=cls, n=n, dates=df.d.nunique(), hit=df.y.mean(), ask=df.a.mean(), claimed=df.ic.mean(), hit_minus_ask_pp=100 * mu, se_pp=100 * se))
show('A7. EV selection iso_cat - ask >= 0.02, ask >= 0.80, by sport and class', rows)
df = T[(T.a >= 0.80) & (T.ic - T.a >= 0.02)].copy()
df['stake'] = np.minimum(50.0, 1000 * 0.5 * (df.ic - df.a) / (1 - df.a))
df['pnl_k'] = df.stake * (df.y / df.a - 1); df['pnl_f'] = 10.0 * (df.y / df.a - 1)
print('\n### A8. Half-Kelly vs flat $10 on EV-selected legs (no fees): n=%d staked_kelly=$%.0f pnl_kelly=$%.2f roi_kelly=%.4f | staked_flat=$%.0f pnl_flat=$%.2f roi_flat=%.4f' % (
    len(df), df.stake.sum(), df.pnl_k.sum(), df.pnl_k.sum() / df.stake.sum(), 10.0 * len(df), df.pnl_f.sum(), df.pnl_f.sum() / (10.0 * len(df))))
dd = df.groupby('d').agg(stake=('stake', 'sum'), pnl=('pnl_k', 'sum'))
print('daily half-Kelly pnl: days=%d losing_days=%d worst_day=$%.2f best_day=$%.2f' % (len(dd), (dd.pnl < 0).sum(), dd.pnl.min(), dd.pnl.max()))
rows = []
for sc in ['c', 'ic', 'm', 'mn']:
    tot = 0; hits = 0; perf = 0; nsl = 0; lj = []
    for d, g in T.groupby('d'):
        gg = g.sort_values(sc, ascending=False).drop_duplicates('g').head(16)
        if len(gg) < 16:
            continue
        nsl += 1; tot += 16; hits += gg.y.sum(); perf += int(gg.y.sum() == 16); lj.append(np.log(gg[sc]).sum())
    rows.append(dict(rank_by=sc, slates=nsl, legs=tot, hit=hits / max(tot, 1), perfect=perf, mean_claimed_joint=float(np.exp(lj).mean()) if lj else np.nan))
show('A9. Top-16 one-leg-per-game per slate (tracked Kalshi legs; proxy for a 16-leg accuracy slip)', rows)

# ---------------------------------------------------------------- B. CLV tracking (SharpLab)
f = pd.read_json(R + '/CLA-090_scripts/legs_fl.jsonl', lines=True, dtype={'gid': str})
f['d'] = f.tip.str[:10]; f['y'] = f.hit; f['clv'] = f.lm - f.fa; f['mv'] = f.lm - f.fm; f['e0'] = f.c0 - f.fa
print('\nlegs_fl rows', len(f), 'dates', f.d.nunique(), f.d.min(), f.d.max())


def bk(v):
    return '1 CLV<=-2c' if v <= -0.02 else ('3 CLV>=+2c' if v >= 0.02 else '2 flat')


rows = []
for lab, df in [('all legs', f), ('first mid >=0.90', f[f.fm >= 0.90]), ('first mid 0.80-0.90', f[(f.fm >= 0.80) & (f.fm < 0.90)])]:
    for k, g in df.groupby(df.clv.map(bk)):
        n, mu, se = cs(g.y - g.fa, g.d); _, mu2, se2 = cs(g.y - g.lm, g.d)
        rows.append(dict(set=lab, bucket=k, n=n, hit=g.y.mean(), first_ask=g.fa.mean(), last_mid=g.lm.mean(), hit_minus_first_ask_pp=100 * mu, se1=100 * se, hit_minus_last_mid_pp=100 * mu2, se2=100 * se2))
show('B1. CLV buckets (closing mid minus first ask): result against the entry price and against the close', rows)
rows = []
g0 = f[f.c0.notna() & (f.fm >= 0.80)]


def eb(v):
    return '1 e0<-5' if v < -0.05 else ('2 -5..0' if v < 0 else ('3 0..+5' if v < 0.05 else '4 e0>=+5'))


for sp in ['ALL', 'nba', 'ncaab', 'nhl']:
    dfx = g0 if sp == 'ALL' else g0[g0.s == sp]
    for k, g in dfx.groupby(dfx.e0.map(eb)):
        n, mu, se = cs(g.clv, g.d); _, mu2, se2 = cs(g.y - g.fa, g.d); _, mu3, se3 = cs(g.mv, g.d)
        rows.append(dict(sport=sp, edge_bucket=k, n=n, mean_edge=g.e0.mean(), mean_move_pp=100 * mu3, se_move=100 * se3, clv_pp=100 * mu, hit_minus_first_ask_pp=100 * mu2, se=100 * se2))
show('B2. Does model edge at first quote (cal_p - first ask) predict the later move / CLV? (first mid >= 0.80)', rows)
print('corr(e0, move) first mid>=0.80: %.4f ; corr(e0, y - fm): %.4f' % (np.corrcoef(g0.e0, g0.mv)[0, 1], np.corrcoef(g0.e0, g0.y - g0.fm)[0, 1]))
f['cat'] = f.s + '|' + f.m + '|' + f.sd
fd = sorted(f.d.unique()); parts = []
for i in range(7, len(fd)):
    tr = f[f.d < fd[i]]; te = f[f.d == fd[i]].copy()
    st = tr.groupby('cat').agg(cn=('clv', 'size'), mclv=('mv', 'mean'))
    te = te.join(st, on='cat'); parts.append(te)
fw = pd.concat(parts); fw['cn'] = fw.cn.fillna(0); fw['mclv'] = fw.mclv.fillna(0)
rows = []
for lab, df in [('cat prior mean move >= +0.5c (n>=100)', fw[(fw.cn >= 100) & (fw.mclv >= 0.005)]), ('cat prior mean move <= -0.5c (n>=100)', fw[(fw.cn >= 100) & (fw.mclv <= -0.005)]), ('other', fw[~((fw.cn >= 100) & (fw.mclv.abs() >= 0.005))])]:
    for sub, d2 in [('all', df), ('first mid>=0.90', df[df.fm >= 0.90])]:
        n, mu, se = cs(d2.y - d2.fa, d2.d); _, mu2, se2 = cs(d2.y - d2.lm, d2.d); _, mu3, se3 = cs(d2.mv, d2.d)
        rows.append(dict(set=lab, sub=sub, n=n, hit=d2.y.mean(), fwd_move_pp=100 * mu3, se_mv=100 * se3, hit_minus_first_ask_pp=100 * mu, se1=100 * se, hit_minus_last_mid_pp=100 * mu2, se2=100 * se2))
show('B3. Walk-forward: does a category with positive past CLV keep it, and do its legs out-hit the entry ask?', rows)

# ---------------------------------------------------------------- C. forward-only evidence gate + category auto-block (ryanfrigo)
p = pd.read_json(R + '/CLA-103_scripts/panel_plc.jsonl', lines=True, dtype={'g': str})
p = p[(p.a >= 0.5) & (p.a < 1)].copy()
p['cls'] = np.where(p.prot, 'PROT_YES', np.where(p.fam.str.contains('SPREAD|TOTAL|GAME|WIN'), 'LINE_' + p.sd, np.where(p.sd == 'yes', 'YES_PROP', 'NO_PROP')))
print('\nplaced legs', len(p)); print(p.groupby('cls').agg(n=('y', 'size'), hit=('y', 'mean'), ask=('a', 'mean')).to_string())


def gate_wf(df, catcol, price, start, nmin):
    ds = sorted(df.d.unique()); parts = []
    for i in range(start, len(ds)):
        tr = df[df.d < ds[i]]; te = df[df.d == ds[i]].copy()
        st = {}
        for cat, g in tr.groupby(catcol):
            n, mu, se = cs(g.y - g[price], g.d); st[cat] = (n, mu, mu / se if se and se > 0 else 0.0)
        te['pn'] = te[catcol].map(lambda c: st.get(c, (0, 0, 0))[0]); te['pmu'] = te[catcol].map(lambda c: st.get(c, (0, 0, 0))[1]); te['pz'] = te[catcol].map(lambda c: st.get(c, (0, 0, 0))[2])
        parts.append(te)
    o = pd.concat(parts)
    o['blk1'] = (o.pn >= nmin) & (o.pmu < 0)
    o['blk2'] = (o.pn >= nmin) & (o.pz <= -1)
    o['allow'] = (o.pn >= nmin) & (o.pmu >= 0)
    o['thin'] = o.pn < nmin
    return o


def gate_tab(o, price, title, pmin=0.90):
    rows = []
    for sub, d0 in [('all prices', o), ('price>=%.2f' % pmin, o[o[price] >= pmin])]:
        for lab, m in [('RF1 blocked (n>=N, past gap<0)', d0.blk1), ('RF1 not blocked', ~d0.blk1), ('RF2 blocked (z<=-1)', d0.blk2), ('RF2 not blocked', ~d0.blk2),
                       ('evidence-gate allow (n>=N, gap>=0)', d0.allow), ('thin history (n<N)', d0.thin)]:
            g = d0[m]; n, mu, se = cs(g.y - g[price], g.d)
            rows.append(dict(sub=sub, rule=lab, n=n, dates=g.d.nunique(), hit=g.y.mean() if n else np.nan, price=g[price].mean() if n else np.nan, gap_pp=100 * mu, se_pp=100 * se))
    show(title, rows)


p['cat1'] = p.sp + '|' + p.cls; p['cat2'] = p.sp + '|' + p.fam + '|' + p.sd + '|' + p.prot.astype(str)
o1 = gate_wf(p, 'cat1', 'a', 10, 30); gate_tab(o1, 'a', 'C1. Placed legs: category = sport x class, N=30, price = ask at placement')
o2 = gate_wf(p, 'cat2', 'a', 10, 30); gate_tab(o2, 'a', 'C2. Placed legs: category = sport x family x side x PROT, N=30')
rows = []
for cls in ['PROT_YES', 'YES_PROP', 'NO_PROP', 'LINE_yes', 'LINE_no']:
    for lab, m in [('blocked', o2.blk1), ('not blocked', ~o2.blk1)]:
        g = o2[m & (o2.cls == cls) & (o2.a >= 0.90)]; n, mu, se = cs(g.y - g.a, g.d)
        rows.append(dict(cls=cls, rule='RF1 ' + lab, n=n, dates=g.d.nunique(), hit=g.y.mean() if n else np.nan, ask=g.a.mean() if n else np.nan, gap_pp=100 * mu, se_pp=100 * se))
show('C3. Placed legs asked 90c+, RF1 (fine categories) by class', rows)
bt = b[b.w <= 0.0501].copy(); bt['cat2'] = bt.sp + '|' + bt.fam + '|' + bt.sd
o3 = gate_wf(bt, 'cat2', 'm', 7, 100); gate_tab(o3, 'm', 'C4. Tracked legs (tight quotes): category = sport x family x side, N=100, price = last pregame mid')
o3h = o3[o3.h == 1]; rows = []
for lab, m in [('RF1 blocked', o3h.blk1), ('RF1 not blocked', ~o3h.blk1)]:
    g = o3h[m & (o3h.m >= 0.90)]; n, mu, se = cs(g.y - g.m, g.g)
    rows.append(dict(rule=lab, n=n, games=g.g.nunique(), hit=g.y.mean() if n else np.nan, mid=g.m.mean() if n else np.nan, gap_pp=100 * mu, se_pp=100 * se))
show('C5. Dec 26 holdout, tracked legs mid>=0.90 (SE clustered by game)', rows)
ds = sorted(bt.d.unique()); half = ds[len(ds) // 2]
h1 = bt[bt.d < half].assign(e=lambda x: x.y - x.m).groupby('cat2').agg(n1=('e', 'size'), g1=('e', 'mean'))
h2 = bt[bt.d >= half].assign(e=lambda x: x.y - x.m).groupby('cat2').agg(n2=('e', 'size'), g2=('e', 'mean'))
gg = h1.join(h2, how='inner'); gg = gg[(gg.n1 >= 100) & (gg.n2 >= 100)]
print('\n### C6. Persistence of category gap (hit - mid), first half vs second half of dates (split at %s): cats=%d corr=%.3f sign_agree=%.3f' % (half, len(gg), np.corrcoef(gg.g1, gg.g2)[0, 1], (np.sign(gg.g1) == np.sign(gg.g2)).mean()))
print(gg.sort_values('g1').to_string())

# ---------------------------------------------------------------- G. placed legs: isotonic on ask per class (protected floors, NO ceilings)
ds = sorted(p.d.unique()); parts = []
for i in range(10, len(ds)):
    tr = p[p.d < ds[i]]; te = p[p.d == ds[i]].copy()
    te['ia'] = iso_fit(tr.a, tr.y).predict(te.a.values); te['iac'] = te.ia
    for cls, g in te.groupby('cls'):
        trc = tr[tr.cls == cls]
        if len(trc) >= 200:
            te.loc[g.index, 'iac'] = iso_fit(trc.a, trc.y).predict(g.a.values)
    parts.append(te)
pw = pd.concat(parts); pw.to_json(S + '/wf_plc_iso.jsonl', orient='records', lines=True)
rows = []
for cls in ['ALL', 'PROT_YES', 'YES_PROP', 'NO_PROP', 'LINE_yes', 'LINE_no']:
    for lo, hi, nm in [(0.90, 1.0, '90c+'), (0.90, 0.96, '90-95c'), (0.96, 1.0, '96c+')]:
        df = pw[(pw.a >= lo) & (pw.a < hi)] if cls == 'ALL' else pw[(pw.cls == cls) & (pw.a >= lo) & (pw.a < hi)]
        if len(df) < 15:
            continue
        for sc in ['a', 'ia', 'iac']:
            rows.append(row(df, sc, cls + ' ' + nm, ref='a'))
show('G1. Placed legs: walk-forward isotonic on the ask (pooled ia, per-class iac) vs the raw ask', rows)

# ---------------------------------------------------------------- E. tail-total / spread boosters: isotonic per source
t = pd.read_json(R + '/CLA-183_scripts/tails.jsonl', lines=True, dtype={'cl': str})
mp = {}
for fn in ['/CLA-044_scripts/analysis_2027.jsonl', '/CLA-073_scripts/nba27.jsonl']:
    with open(R + fn) as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
            except Exception:
                continue
            k = str(r.get('id'))
            if r.get('day'):
                mp[k] = str(r['day'])[:10]
            elif r.get('d'):
                mp[k] = str(r['d'])[:10]
isid = t.cl.str.match(r'^40\d+')
t.loc[isid, 'cl'] = t.loc[isid, 'cl'].map(mp)
print('\ntails rows', len(t), 'game-id rows', int(isid.sum()), 'without a date', int(t.cl.isna().sum())); t = t[t.cl.notna()].copy()
parts = []
for src, g in t.groupby('src'):
    C = sorted(g.cl.unique()); nc = len(C)
    for fidx in range(1, 5):
        lo = C[nc * fidx // 5]; hi = '~' if fidx == 4 else C[nc * (fidx + 1) // 5]
        tr = g[g.cl < lo]; te = g[(g.cl >= lo) & (g.cl < hi) & (g.q >= 0.90)].copy()
        if len(tr) < 200 or len(te) == 0:
            continue
        te['iq'] = iso_fit(tr.q, tr.y).predict(te.q.values); te['f'] = fidx; te['ncal'] = len(tr); parts.append(te)
tw = pd.concat(parts); tw['d'] = tw.cl; tw.to_json(S + '/wf_tails_iso.jsonl', orient='records', lines=True)
rows = []
for src, g in tw.groupby('src'):
    r1 = row(g, 'q', src); r2 = row(g, 'iq', src, ref='q')
    rows.append(dict(src=src, n=r1['n'], clusters=r1['dates'], hit=r1['hit'], q=r1['claimed'], gap_q_pp=r1['gap_pp'], se_q=r1['se_pp'], iso=r2['claimed'], gap_iso_pp=r2['gap_pp'],
                     brier_q=r1['brier'], brier_iso=r2['brier'], dBrier=r2['dBrier_vs_q'], dB_se=r2['dB_se'], z=(r2['dBrier_vs_q'] / r2['dB_se']) if r2['dB_se'] else np.nan))
show('E1. Tail boosters q>=0.90, walk-forward isotonic per source (dBrier<0 means isotonic better)', rows)
tw['grp'] = tw.src.str.split('_').str[0]; rows = []
for grp, g in tw.groupby('grp'):
    for lo, hi in [(0.90, 0.93), (0.93, 0.95), (0.95, 0.97), (0.97, 1.01)]:
        d1 = g[(g.q >= lo) & (g.q < hi)]
        if len(d1):
            rows.append(row(d1, 'q', '%s q[%.2f,%.2f)' % (grp, lo, hi)))
        d2 = g[(g.iq >= lo) & (g.iq < hi)]
        if len(d2):
            rows.append(row(d2, 'iq', '%s iso[%.2f,%.2f)' % (grp, lo, hi)))
show('E2. Tail booster reliability buckets by sport group: raw q vs isotonic', rows)

# ---------------------------------------------------------------- F. Dabble 16-leg
dl = pd.read_json(R + '/CLA-111_scripts/wf_legs.jsonl', lines=True)
dl = dl[dl.p.notna()].copy(); dl['d'] = dl.date.astype(str).str[:10]
ds = sorted(dl.d.unique()); parts = []
for i in range(5, len(ds)):
    tr = dl[dl.d < ds[i]]; te = dl[dl.d == ds[i]].copy()
    te['ipool'] = iso_fit(tr.p, tr.y).predict(te.p.values); te['ilg'] = te.ipool
    for lg, g in te.groupby('lg'):
        trl = tr[tr.lg == lg]
        if len(trl) >= 150:
            te.loc[g.index, 'ilg'] = iso_fit(trl.p, trl.y).predict(g.p.values)
    parts.append(te)
dw = pd.concat(parts); dw[['k', 'd', 'lg', 'stat', 'side', 'y', 'p', 'pe', 'tier', 'ipool', 'ilg']].to_json(S + '/wf_dabble_iso.jsonl', orient='records', lines=True)
print('\nDabble test legs', len(dw), 'dates', dw.d.nunique(), dw.d.min(), dw.d.max())
rows = []
for lab, df in [('all Dabble test legs', dw), ('engine p>=0.80', dw[dw.p >= 0.80]), ('engine p>=0.90', dw[dw.p >= 0.90]), ('iso_lg>=0.80', dw[dw.ilg >= 0.80])]:
    for sc in ['p', 'ipool', 'ilg']:
        rows.append(row(df, sc, lab, ref='p'))
show('F1. Dabble graded legs: engine p vs walk-forward isotonic (pooled, per league)', rows)
rows = []
for sc in ['p', 'ilg']:
    tot = hits = perf = nsl = 0; dist = []
    for d, g in dw.groupby('d'):
        if len(g) < 16:
            continue
        gg = g.sort_values([sc, 'p'], ascending=False).head(16)
        nsl += 1; tot += 16; hits += gg.y.sum(); perf += int(gg.y.sum() == 16); dist.append(int(gg.y.sum()))
    rows.append(dict(rank_by=sc, slates=nsl, legs=tot, hit=hits / max(tot, 1), perfect=perf, hits_per_slate=str(dist)))
show('F2. Dabble top-16 per date (dates with 16+ graded legs)', rows)
print('\nDONE')

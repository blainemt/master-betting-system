"""Exp 160: scout-2026-12-02-163 tier base-rate band vs 2026-27 NBA 10+ pts legs. Prereg exp160_PREREG_scout163_tier_band.md."""
import json, glob, os, re, unicodedata, numpy as np, pandas as pd
R = '/workspace/master-betting'
pf = pd.read_pickle(f'{R}/data/nba_factors/player_features.pkl')
pf = pf[(pf['min'] > 0) & (pf.dnp == 0)].copy(); pf['pid'] = pf.pid.astype(int)
def norm(s): return re.sub(r'[^A-Z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().upper())
ath = {}
for f in glob.glob(f'{R}/data/nba_factors/athletes/*.json'):
    d = json.load(open(f)); n = d.get('displayName', '')
    parts = n.split()
    if len(parts) < 2: continue
    ath[int(d['id'])] = (norm(parts[0])[:1], norm(''.join(parts[1:])), norm(parts[-1]))
TIERS = [(-1, 10, '<10'), (10, 14, '10-14'), (14, 18, '14-18'), (18, 22, '18-22'), (22, 26, '22-26'), (26, 99, '26+')]
def tier(x):
    for lo, hi, l in TIERS:
        if lo <= x < hi: return l
ppg = pf.groupby(['season', 'pid']).agg(ppg=('pts', 'mean'), n=('pts', 'size'), team=('team', 'last')).reset_index()
ppg = ppg[ppg.n >= 10]; ppg['tier'] = ppg.ppg.map(tier)
# band fit: prior season tier -> next-season game hits (2023->2024, 2024->2025)
rows = []
for s in (2023, 2024):
    pr = ppg[ppg.season == s][['pid', 'tier']]
    g = pf[pf.season == s + 1].merge(pr, on='pid'); g['hit'] = (g.pts >= 10).astype(int); rows.append(g)
B = pd.concat(rows); band = B.groupby('tier').hit.agg(['mean', 'size'])
print('BAND (fit 2023->24, 2024->25):'); print(band.round(4).to_string())
band = band['mean'].to_dict()
# holdout legs
K = pd.read_parquet(f'{R}/research/mass_search/data/k_legs.parquet')
k = K[K.ticker.str.startswith('KXNBAPTS') & (K.threshold == 10)].copy()
n_all = len(k); k = k[k.y.isin([0, 1])].copy(); n_scalar = n_all - len(k)
p25 = ppg[ppg.season == 2025].set_index('pid')
idx = {}
for pid, (fi, ln, last) in ath.items():
    if pid in p25.index:
        for key in {(fi, ln), (fi, last)}: idx.setdefault(key, []).append(pid)
def match(t):
    m = re.match(r'KXNBAPTS-\d\d[A-Z]{3}\d\d([A-Z]+)-([A-Z]+?)(\d+)-10$', t)
    if not m: return None
    teams, code = m.group(1), m.group(2)
    for tl in (3, 2):
        for tm in {teams[:tl], teams[-tl:]}:
            if code.startswith(tm):
                rest = code[len(tm):]; c = idx.get((rest[:1], rest[1:]), [])
                if len(c) == 1: return c[0]
                if len(c) > 1:
                    c2 = [p for p in c if p25.loc[p, 'team'] == tm]
                    if len(c2) == 1: return c2[0]
    return None
k['pid'] = k.ticker.map(match)
n_match = k.pid.notna().sum(); print(f'legs 10+ total {n_all}, scalar dropped {n_scalar}, binary {len(k)}, matched {n_match}')
k = k[k.pid.notna()].copy(); k['tier'] = k.pid.map(lambda p: p25.loc[p, 'tier']); k['band'] = k.tier.map(band)
k['fee'] = 0.07 * k.ask * (1 - k.ask); k['r'] = k.y - k.ask - k.fee
k['side_band'] = np.where(k.side == 'yes', k.band, 1 - k.band); k['err'] = k.y - k.model_p
prim = k[(k.day >= '2026-11-06') & (k.day <= '2026-11-27')]; bar = k[k.day.isin(['2026-11-28', '2026-11-29'])]
rng = np.random.default_rng(160)
def boot(df, col, B=4000):
    if len(df) == 0: return dict(n=0)
    g = df.groupby('game')[col].agg(['sum', 'size']); s, c = g['sum'].values, g['size'].values
    i = rng.integers(0, len(g), (B, len(g))); est = s[i].sum(1) / c[i].sum(1)
    return dict(n=int(len(df)), games=int(len(g)), days=int(df.day.nunique()), mean=round(float(s.sum() / c.sum()), 4),
                ci=[round(float(np.percentile(est, 2.5)), 4), round(float(np.percentile(est, 97.5)), 4)], p_le0=round(float((est <= 0).mean()), 4))
def bootdiff(a, b, col, B=4000):
    ga = a.groupby('game')[col].agg(['sum', 'size']); gb = b.groupby('game')[col].agg(['sum', 'size'])
    games = sorted(set(ga.index) | set(gb.index)); ga = ga.reindex(games, fill_value=0); gb = gb.reindex(games, fill_value=0)
    i = rng.integers(0, len(games), (B, len(games)))
    ea = ga['sum'].values[i].sum(1) / np.maximum(ga['size'].values[i].sum(1), 1); eb = gb['sum'].values[i].sum(1) / np.maximum(gb['size'].values[i].sum(1), 1)
    d = ea - eb; pt = a[col].mean() - b[col].mean()
    return dict(na=len(a), nb=len(b), diff=round(float(pt), 4), ci=[round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)], p_le0=round(float((d <= 0).mean()), 4))
out = {}
def slices(name, fn):
    out[name] = {}
    for sl, df in (('primary', prim), ('early', prim[prim.day <= '2026-11-16']), ('late', prim[prim.day >= '2026-11-17']), ('barred', bar)):
        out[name][sl] = fn(df)
    print(name, json.dumps(out[name]))
Y = lambda d: d[d.side == 'yes']
slices('H1_over_band_err', lambda d: boot(Y(d)[Y(d).model_p > Y(d).band + .03], 'err'))
slices('H1_in_band_err', lambda d: boot(Y(d)[(Y(d).model_p - Y(d).band).abs() <= .03], 'err'))
slices('H1_over_minus_in', lambda d: bootdiff(Y(d)[Y(d).model_p > Y(d).band + .03], Y(d)[(Y(d).model_p - Y(d).band).abs() <= .03], 'err'))
slices('H2_yes_cheap_r', lambda d: boot(Y(d)[Y(d).ask + Y(d).fee < Y(d).band - .03], 'r'))
N = lambda d: d[d.side == 'no']
slices('H2_no_cheap_r', lambda d: boot(N(d)[N(d).ask + N(d).fee < N(d).side_band - .03], 'r'))
slices('H3_m80_tier18plus_minus_lt18', lambda d: bootdiff(Y(d)[(Y(d).model_p >= .8) & Y(d).tier.isin(['18-22', '22-26', '26+'])], Y(d)[(Y(d).model_p >= .8) & ~Y(d).tier.isin(['18-22', '22-26', '26+'])], 'r'))
slices('H3_m80_tier18plus_r', lambda d: boot(Y(d)[(Y(d).model_p >= .8) & Y(d).tier.isin(['18-22', '22-26', '26+'])], 'r'))
slices('H3_m80_lt18_r', lambda d: boot(Y(d)[(Y(d).model_p >= .8) & ~Y(d).tier.isin(['18-22', '22-26', '26+'])], 'r'))
# descriptive: by tier, YES legs primary
desc = Y(prim).groupby('tier').agg(n=('y', 'size'), hit=('y', 'mean'), ask=('ask', 'mean'), model=('model_p', 'mean'), band=('band', 'mean'), r=('r', 'mean')).round(4)
print(desc.to_string()); out['desc_yes_primary_by_tier'] = desc.reset_index().to_dict('records')
out['counts'] = dict(n_all=int(n_all), scalar_dropped=int(n_scalar), matched=int(n_match), band=band)
json.dump(out, open(f'{R}/research/strategy_lab/exp160_scout163_results.json', 'w'), indent=1, default=str)

"""Holdout check (Dec 28-29) of the NCAAB game-line model on real Kalshi pregame quotes
from research/ncaab/c1_shadow/shadow_log.jsonl (last pregame quote per ticker), settled from final scores.
Calibration params are frozen from discovery (ncaab_calib_oos.json fit)."""
import pandas as pd, numpy as np, re, json
from scipy.stats import norm

fit = json.load(open('research/gb200_zero_miss/ncaab/ncaab_calib_oos.json'))['fit']
M = pd.read_parquet('research/gb200_zero_miss/ncaab/fc_finals.parquet')
M['gid'] = M.game_id.astype(str)
G = M.drop_duplicates('gid').set_index('gid')
s = pd.DataFrame([json.loads(l) for l in open('research/ncaab/c1_shadow/shadow_log.jsonl')])
s = s[s.pt_date.isin(['2026-12-28', '2026-12-29'])].copy()
s['obs'] = pd.to_datetime(s.quote_observed_at, utc=True)
s = s.sort_values('obs').groupby('ticker').tail(1)
s['gid'] = s.game_id.astype(str)
print('tickers', len(s), 'with final+forecast', s.gid.isin(G.index).sum())
s = s[s.gid.isin(G.index)]

def parse(t, strike):
    p = t.split('-')
    ser, ev, ss = p[0], p[1][7:], p[2]
    if ser.endswith('TOTAL'):
        return 'TOTAL', None, float(strike)
    m = re.match(r'^([A-Z]+)(\d+)?$', ss)
    tm = m.group(1)
    hs, aw = ev.endswith(tm), ev.startswith(tm)
    team = 'home' if hs and not aw else 'away' if aw and not hs else None
    if ser.endswith('SPREAD'):
        return 'SPREAD', team, float(strike)
    return 'GAME', team, 0.0

rows = []
amb = 0
for _, x in s.iterrows():
    kind, team, line = parse(x.ticker, x.strike)
    if kind != 'TOTAL' and team is None:
        amb += 1
        continue
    g = G.loc[x.gid]
    if kind == 'TOTAL':
        yes = g.tot > line
    elif kind == 'SPREAD':
        yes = ((g.am if team == 'home' else -g.am) > line)
    else:
        yes = (g.am > 0) if team == 'home' else (g.am < 0)
    na = 1 - x.yb if pd.notna(x.yb) else np.nan
    base = dict(ticker=x.ticker, gid=x.gid, gd=g.gd, kind=kind, team=team, line=line,
                mm=g.mean_margin, sm=g.sd_margin, mt=g.mean_total, st=g.sd_total)
    rows.append(dict(base, side='YES', ask=x.ya, y=int(yes)))
    rows.append(dict(base, side='NO', ask=na, y=int(not yes)))
D = pd.DataFrame(rows)
D = D[D.ask.notna() & (D.ask > 0) & (D.ask < 1)].copy()
print('ambiguous', amb, 'side-legs', len(D), 'games', D.gid.nunique())

def model(d, cal):
    bm, km, bt, kt = (fit['bias_margin'], fit['sd_mult_margin'], fit['bias_total'], fit['sd_mult_total']) if cal else (0, 1, 0, 1)
    sgn = np.where(d.team.values == 'home', 1.0, -1.0)
    z_m = (d.line.values - sgn * (d.mm.values + bm)) / (d.sm.values * km)
    z_t = (d.line.values - (d.mt.values + bt)) / (d.st.values * kt)
    py = 1 - norm.cdf(np.where(d.kind.values == 'TOTAL', z_t, z_m))
    return np.where(d.side.values == 'YES', py, 1 - py)

def rel(d, p):
    out = {}
    for lo, hi in [(0.5, 0.7), (0.7, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.95), (0.95, 1.01)]:
        m = (p >= lo) & (p < hi)
        if m.sum():
            out['%.2f-%.2f' % (lo, hi)] = dict(n=int(m.sum()), games=int(d.gid.values[m].size and len(set(d.gid.values[m]))), mean_p=round(float(p[m].mean()), 4), hit=round(float(d.y.values[m].mean()), 4), mean_ask=round(float(d.ask.values[m].mean()), 4))
    return out

res = {'fit_used': fit}
for lab, dd in [('hold_all', D), ('hold_1228', D[D.gd == '2026-12-28']), ('hold_1229', D[D.gd == '2026-12-29'])]:
    if not len(dd):
        continue
    praw, pcal = model(dd, False), model(dd, True)
    r = dict(n=len(dd), games=int(dd.gid.nunique()),
             brier_raw=round(float(np.mean((praw - dd.y) ** 2)), 5), brier_cal=round(float(np.mean((pcal - dd.y) ** 2)), 5),
             brier_ask=round(float(np.mean((dd.ask - dd.y) ** 2)), 5),
             rel_raw=rel(dd, praw), rel_cal=rel(dd, pcal), rel_ask=rel(dd, dd.ask.values))
    for fl in (0.85, 0.90):
        for nm, p in [('raw', praw), ('cal', pcal)]:
            m = (p >= fl) & (p >= dd.ask.values - 1e-9) & (dd.ask.values >= fl)
            r['gate_%s_%.2f' % (nm, fl)] = dict(n=int(m.sum()), games=len(set(dd.gid.values[m])), hit=round(float(dd.y.values[m].mean()), 4) if m.sum() else None,
                                               misses=int((1 - dd.y.values[m]).sum()), mean_p=round(float(p[m].mean()), 4) if m.sum() else None, mean_ask=round(float(dd.ask.values[m].mean()), 4) if m.sum() else None)
            m2 = (p >= fl) & (dd.ask.values >= fl)
            r['model_%s_ge_%.2f_and_ask_ge' % (nm, fl)] = dict(n=int(m2.sum()), hit=round(float(dd.y.values[m2].mean()), 4) if m2.sum() else None)
        m = dd.ask.values >= fl
        r['ask_ge_%.2f' % fl] = dict(n=int(m.sum()), hit=round(float(dd.y.values[m].mean()), 4) if m.sum() else None)
    byk = {}
    for k, k2 in dd.groupby('kind'):
        p = model(k2, True)
        m = (p >= 0.85) & (p >= k2.ask.values - 1e-9) & (k2.ask.values >= 0.85)
        byk[k] = dict(n=int(m.sum()), hit=round(float(k2.y.values[m].mean()), 4) if m.sum() else None, ask_ge_85=int((k2.ask.values >= 0.85).sum()))
    r['by_kind_gate_cal_0.85'] = byk
    res[lab] = r
json.dump(res, open('research/gb200_zero_miss/ncaab/ncaab_holdout.json', 'w'), indent=1)
D.assign(p_cal=model(D, True), p_raw=model(D, False)).to_parquet('research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet')
print(json.dumps(res, indent=1))

"""NCAAB game-line model calibration + holdout check (GB-200).
Model: research/ncaab/capture frozen forecasts (mean/sd margin & total), last pregame snapshot.
Discovery: game_date <= 2026-12-27. Holdout: 2026-12-28..29 (scored once, not used for fitting).
"""
import pandas as pd, numpy as np, re, json
from scipy.stats import norm, t as tdist
from scipy.optimize import minimize

M = pd.read_parquet('research/gb200_zero_miss/ncaab/fc_finals.parquet')
M['gid'] = M.game_id.astype(str)
M = M.drop_duplicates('gid')
o = pd.read_parquet('research/ncaab/calibration/oos_legs.parquet').drop_duplicates(['ticker', 'side']).copy()
o['gid'] = o.game_id.astype(str)
o = o[o.gid.isin(set(M.gid))].copy()
G = M.set_index('gid')

def parse(t):
    p = t.split('-')
    ser, ev, s = p[0], p[1][7:], p[2]
    if ser.endswith('TOTAL'):
        return 'TOTAL', None, int(s) - 0.5
    m = re.match(r'^([A-Z]+)(\d+)?$', s)
    tm = m.group(1)
    hs, aw = ev.endswith(tm), ev.startswith(tm)
    side_team = 'home' if hs and not aw else 'away' if aw and not hs else None
    if ser.endswith('SPREAD'):
        return 'SPREAD', side_team, int(m.group(2)) - 0.5
    return 'GAME', side_team, 0.0

rows = []
for _, x in o.iterrows():
    kind, team, line = parse(x.ticker)
    g = G.loc[x.gid]
    if kind != 'TOTAL' and team is None:
        continue
    # truth from final scores
    if kind == 'TOTAL':
        yes = g.tot > line
    elif kind == 'SPREAD':
        sm = g.am if team == 'home' else -g.am
        yes = sm > line
    else:
        yes = (g.am > 0) if team == 'home' else (g.am < 0)
    y = int(yes) if x.side == 'YES' else int(not yes)
    rows.append(dict(ticker=x.ticker, side=x.side, gid=x.gid, gd=g.gd, kind=kind, team=team, line=line,
                     ask=x.a, y=y, y_rec=int(x.y), mm=g.mean_margin, sm=g.sd_margin, mt=g.mean_total, st=g.sd_total,
                     p_home=g.p_home_win, min_games=g.min_games))
D = pd.DataFrame(rows)
print('legs', len(D), 'score/record disagree', (D.y != D.y_rec).sum())
D = D[D.y == D.y_rec].copy()

def raw_yes(d, bm=0.0, km=1.0, bt=0.0, kt=1.0, df=None):
    cdf = (lambda z: tdist.cdf(z, df)) if df else norm.cdf
    kind = d.kind.values
    home = (d.team.values == 'home')
    sgn = np.where(home, 1.0, -1.0)
    mu_m = sgn * (d.mm.values + bm)
    line = d.line.values
    z_m = (line - mu_m) / (d.sm.values * km)
    z_t = (line - (d.mt.values + bt)) / (d.st.values * kt)
    z = np.where(kind == 'TOTAL', z_t, z_m)
    return 1 - cdf(z)

def side_p(d, py):
    return np.where(d.side.values == 'YES', py, 1 - py)

disc = D[D.gd <= '2026-12-27'].copy()
hold = D[D.gd >= '2026-12-28'].copy()
print('disc legs', len(disc), 'games', disc.gid.nunique(), 'hold legs', len(hold), 'games', hold.gid.nunique())

def nll(params, d, df=None):
    bm, lkm, bt, lkt = params
    p = side_p(d, raw_yes(d, bm, np.exp(lkm), bt, np.exp(lkt), df))
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -np.mean(d.y * np.log(p) + (1 - d.y) * np.log(1 - p))

res = {}
best = minimize(nll, [0, 0, 0, 0], args=(disc,), method='Nelder-Mead', options={'maxiter': 2000, 'xatol': 1e-4, 'fatol': 1e-7})
bm, lkm, bt, lkt = best.x
print('fit normal: bias_margin %.3f sd_mult_margin %.3f bias_total %.3f sd_mult_total %.3f nll %.5f raw nll %.5f' % (bm, np.exp(lkm), bt, np.exp(lkt), best.fun, nll([0, 0, 0, 0], disc)))

def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))

def reliability(d, p, label):
    out = {}
    p = np.asarray(p)
    for lo, hi in [(0.5, 0.7), (0.7, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.95), (0.95, 1.01)]:
        m = (p >= lo) & (p < hi)
        if m.sum() == 0:
            continue
        out['%.2f-%.2f' % (lo, hi)] = dict(n=int(m.sum()), games=int(d.gid.values[m].__len__() and len(set(d.gid.values[m]))), mean_p=round(float(p[m].mean()), 4), hit=round(float(d.y.values[m].mean()), 4),
                                          mean_ask=round(float(d.ask.values[m].mean()), 4))
    return out

for name, d in [('disc', disc), ('hold', hold)]:
    praw = side_p(d, raw_yes(d))
    pcal = side_p(d, raw_yes(d, bm, np.exp(lkm), bt, np.exp(lkt)))
    res[name] = dict(n=len(d), games=int(d.gid.nunique()),
                     brier_raw=round(brier(d.y, praw), 5), brier_cal=round(brier(d.y, pcal), 5), brier_ask=round(brier(d.y, d.ask), 5),
                     rel_raw=reliability(d, praw, 'raw'), rel_cal=reliability(d, pcal, 'cal'), rel_ask=reliability(d, d.ask.values, 'ask'))
    # gate-like pass: model_p >= 0.85 and model_p >= ask
    for fl in (0.85, 0.90):
        for lab, p in [('raw', praw), ('cal', pcal)]:
            m = (p >= fl) & (p >= d.ask.values - 1e-9) & (d.ask.values >= fl)
            res[name]['gate_%s_%.2f' % (lab, fl)] = dict(n=int(m.sum()), hit=round(float(d.y.values[m].mean()), 4) if m.sum() else None,
                                                        mean_p=round(float(p[m].mean()), 4) if m.sum() else None,
                                                        mean_ask=round(float(d.ask.values[m].mean()), 4) if m.sum() else None)
        m = d.ask.values >= fl
        res[name]['ask_ge_%.2f' % fl] = dict(n=int(m.sum()), hit=round(float(d.y.values[m].mean()), 4) if m.sum() else None)
    # by kind for cal model_p>=0.85
    byk = {}
    for k, dd in d.groupby('kind'):
        p = side_p(dd, raw_yes(dd, bm, np.exp(lkm), bt, np.exp(lkt)))
        m = (p >= 0.85) & (p >= dd.ask.values - 1e-9) & (dd.ask.values >= 0.85)
        byk[k] = dict(n=int(m.sum()), hit=round(float(dd.y.values[m].mean()), 4) if m.sum() else None,
                      legs_ask_ge_85=int((dd.ask.values >= 0.85).sum()),
                      hit_ask_ge_85=round(float(dd.y.values[dd.ask.values >= 0.85].mean()), 4) if (dd.ask.values >= 0.85).sum() else None)
    res[name]['by_kind_gate_cal_0.85'] = byk

res['fit'] = dict(bias_margin=round(float(bm), 4), sd_mult_margin=round(float(np.exp(lkm)), 4), bias_total=round(float(bt), 4), sd_mult_total=round(float(np.exp(lkt)), 4))
json.dump(res, open('research/gb200_zero_miss/ncaab/ncaab_calib_oos.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
D.to_parquet('research/gb200_zero_miss/ncaab/oos_priced_legs.parquet')

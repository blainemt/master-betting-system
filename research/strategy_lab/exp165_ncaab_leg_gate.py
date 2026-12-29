"""Exp 165: scout-2026-12-02-161 NCAAB ML leg gate. Prereg exp165_PREREG_ncaab_leg_gate.md. Read-only on data/cbb."""
import pandas as pd, numpy as np, json, os
from scipy.stats import norm
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../data/cbb/')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp165_ncaab_leg_gate_results.json')
def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return (round(c-h, 4), round(c+h, 4))
def legs(df, pm_home, SD, mm):
    """two legs per game: home and away. returns frame with p for each rule and hit."""
    cm = df.cm.to_numpy(); y = (df.margin > 0).to_numpy()
    pb = norm.cdf(cm/SD); pd_ = norm.cdf((0.15*mm+0.85*cm)/SD)
    rows = []
    for side in ('home', 'away'):
        s = 1 if side == 'home' else -1
        f = pd.DataFrame(dict(day=df.day.to_numpy(), game=df.game_id.to_numpy(), side=side,
            pA=pm_home if s == 1 else 1-pm_home, pB=pb if s == 1 else 1-pb, pD=pd_ if s == 1 else 1-pd_,
            hit=(y if s == 1 else ~y).astype(float)))
        rows.append(f)
    L = pd.concat(rows, ignore_index=True)
    L['A'] = L.pA >= .8; L['B'] = L.pB >= .8; L['C'] = L.A & L.B; L['D'] = L.pD >= .8
    L = L[(df.margin != 0).tolist()*2]  # no ties expected in CBB
    return L
def summ(L, ndays):
    out = {}
    for r, pc in (('A', 'pA'), ('B', 'pB'), ('C', 'pA'), ('D', 'pD')):
        x = L[L[r]]; n = len(x); k = int(x.hit.sum())
        cal = {}
        for lo, hi in ((.8, .85), (.85, .9), (.9, .95), (.95, 1.01)):
            z = x[(x[pc] >= lo) & (x[pc] < hi)]
            cal[f'{lo}-{hi}'] = dict(n=len(z), pred=round(z[pc].mean(), 4) if len(z) else None, obs=round(z.hit.mean(), 4) if len(z) else None)
        out[r] = dict(n=n, legs_per_day=round(n/ndays, 2), hit=round(k/n, 4) if n else None, wilson=wilson(k, n),
                      mean_p_rule=round(x[pc].mean(), 4) if n else None, mean_pB=round(x.pB.mean(), 4) if n else None,
                      exp_miss_per20=round(20*(1-k/n), 3) if n else None, calib=cal)
    return out
def boot_diff(L, nb=2000, seed=165):
    rng = np.random.default_rng(seed); days = L.day.unique(); g = {d: L[L.day == d] for d in days}
    pre = {d: (g[d][g[d].C].hit.sum(), g[d].C.sum(), g[d][g[d].A].hit.sum(), g[d].A.sum()) for d in days}
    arr = np.array([pre[d] for d in days], float); res = []
    for _ in range(nb):
        s = arr[rng.integers(0, len(days), len(days))].sum(0)
        if s[1] > 0 and s[3] > 0: res.append(s[0]/s[1]-s[2]/s[3])
    return [round(float(np.percentile(res, 2.5)), 4), round(float(np.percentile(res, 97.5)), 4)]
R = {}
d = pd.read_parquet(B+'oos_predictions.parquet')
d = d[d.final & d.margin.notna() & d.home_spread.notna() & (d.min_games >= 5)].copy(); d['cm'] = -d.home_spread
d['day'] = (pd.to_datetime(d.start_utc).dt.tz_convert('America/Los_Angeles')).dt.date.astype(str)
SD = float((d.margin-d.cm).std()); R['SD_fit_2025_2026'] = round(SD, 4); R['n_fit_games'] = len(d)
# secondary chronological: per season, SD from the other season; model margin = mean_margin
for s in (2025, 2026):
    g = d[d.season == s]; o = d[d.season != s]; sdo = float((o.margin-o.cm).std())
    L = legs(g, g.p_home_win.to_numpy(), sdo, g.mean_margin.to_numpy()); S = summ(L, g.day.nunique())
    R[f'season_{s}'] = dict(n_games=len(g), n_days=g.day.nunique(), SD_other=round(sdo, 4), rules=S,
        C_minus_A_pp=round(100*(S['C']['hit']-S['A']['hit']), 2), C_vol_ratio=round(S['C']['n']/S['A']['n'], 3), boot_CminusA=boot_diff(L))
# holdout 2027
cal = json.load(open(B+'production_calibration.json'))['targets']['margin']
f = pd.read_parquet(B+'features.parquet'); c = pd.read_parquet(B+'closing_lines.parquet')[['game_id', 'home_spread']]
x = f[(f.season == 2027) & f.final & f.margin.notna()].merge(c, on='game_id'); x = x[x.home_spread.notna() & (x.min_games >= 5)].copy()
x['mm'] = cal['intercept']+cal['slope']*x.raw_margin; x['cm'] = -x.home_spread
x['day'] = (pd.to_datetime(x.start_utc).dt.tz_convert('America/Los_Angeles')).dt.date.astype(str)
sdm = np.where(x.min_games < 5, cal['residual_groups']['early']['sd'], cal['residual_groups']['regular']['sd'])
pm = norm.cdf((x.mm/sdm).to_numpy())
L = legs(x, pm, SD, x.mm.to_numpy()); S = summ(L, x.day.nunique())
R['holdout_2027'] = dict(n_games=len(x), n_days=x.day.nunique(), date_min=x.day.min(), date_max=x.day.max(), rules=S,
    C_minus_A_pp=round(100*(S['C']['hit']-S['A']['hit']), 2), C_vol_ratio=round(S['C']['n']/S['A']['n'], 3), boot_CminusA=boot_diff(L),
    B_minus_A_pp=round(100*(S['B']['hit']-S['A']['hit']), 2))
h = R['holdout_2027']; R['verdict_kill_rule'] = 'PASS' if (h['C_minus_A_pp'] >= 2.0 and h['C_vol_ratio'] >= 0.2) else 'KILL'
# extra (uncounted): legs A-only (model>=.8 but market<.8) hit rate in holdout and fit
for k, LL in (('holdout', L), ('fit_all', legs(d, d.p_home_win.to_numpy(), SD, d.mean_margin.to_numpy()))):
    z = LL[LL.A & ~LL.B]; R[f'A_not_B_{k}'] = dict(n=len(z), hit=round(z.hit.mean(), 4) if len(z) else None, wilson=wilson(int(z.hit.sum()), len(z)), mean_pA=round(z.pA.mean(), 4) if len(z) else None, mean_pB=round(z.pB.mean(), 4) if len(z) else None)
json.dump(R, open(OUT, 'w'), indent=1, default=str); print(json.dumps(R, indent=1, default=str))

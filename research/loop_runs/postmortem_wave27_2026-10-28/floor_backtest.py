"""Soft-floor shape backtest of the NBA v1 prop model on all stored box scores (features strictly prior). 
Tests P(X>=k) calibration for Kalshi-style floors and fits dispersion r by full-distribution likelihood on pre-2026-01-01, scores on later."""
import sys, json, math
sys.path.insert(0, '/workspace/master-betting')
from models import nba
from models.harness import nb_sf
coef = json.load(open(nba.COEF))
recs = list(nba.walk(nba.load()))
FLOORS = {'rebounds': [2, 4, 6], 'assists': [2, 4, 6], 'threes': [1, 2, 3], 'points': [10, 15, 20]}
def nb_pmf_cdf(k, mu, r):  # P(X<=k-1) via sf
    return 1 - nb_sf(k - 0.5, mu, r)
fit = [x for x in recs if x[0]['date'] < '2026-01-01']; test = [x for x in recs if x[0]['date'] >= '2026-01-01']
print('records', len(fit), len(test))
def score(rows, k, stat, r_, minmin=0):
    ps, ys = [], []
    for row, f in rows:
        if f['emin'] < minmin: continue
        mu = max(f[stat], .05); ps.append(nb_sf(k - 0.5, mu, r_)); ys.append(int(row[stat] >= k))
    return ps, ys
def cal(ps, ys):
    B = [(0, .7), (.7, .8), (.8, .9), (.9, .95), (.95, 1.01)]; out = []
    for lo, hi in B:
        idx = [i for i, p in enumerate(ps) if lo <= p < hi]
        if len(idx) >= 30: out.append((f'{lo:.2f}-{hi:.2f}', len(idx), round(sum(ps[i] for i in idx) / len(idx), 3), round(sum(ys[i] for i in idx) / len(idx), 3)))
    return out
def ll(ps, ys): return -sum(math.log(max(1e-9, p if y else 1 - p)) for p, y in zip(ps, ys)) / len(ys)
res = {}
for stat, ks in FLOORS.items():
    rc = coef['r'][stat]
    # full-distribution NB log-lik on fit set over a grid
    def nll(r_):
        s = 0
        for row, f in fit[::4]:
            mu = max(f[stat], .05); x = int(row[stat]); p = r_ / (r_ + mu)
            s -= math.lgamma(x + r_) - math.lgamma(r_) - math.lgamma(x + 1) + r_ * math.log(p) + x * math.log(1 - p)
        return s
    grid = [1, 2, 3, 4, 6, 8, 12, 20, 40, 100, 1000]
    rbest = min(grid, key=nll)
    res[stat] = dict(r_current=rc, r_fulllik=rbest, floors={})
    for k in ks:
        p0, y = score(test, k, stat, rc, minmin=20); p1, _ = score(test, k, stat, rbest, minmin=20)
        res[stat]['floors'][k] = dict(n=len(y), hit=sum(y) / len(y), mean_cur=sum(p0) / len(p0), mean_new=sum(p1) / len(p1), ll_cur=ll(p0, y), ll_new=ll(p1, y), cal_cur=cal(p0, y), cal_new=cal(p1, y))
    print(stat, 'r current', rc, 'r full-lik', rbest)
    for k, v in res[stat]['floors'].items(): print('  >=%d n%d hit %.3f model_cur %.3f model_new %.3f LL %.4f->%.4f' % (k, v['n'], v['hit'], v['mean_cur'], v['mean_new'], v['ll_cur'], v['ll_new']), '\n     cur', v['cal_cur'], '\n     new', v['cal_new'])
json.dump(res, open('floor_backtest.json', 'w'), indent=1)

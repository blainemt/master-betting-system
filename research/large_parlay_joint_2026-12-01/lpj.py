#!/usr/bin/env python3
"""Large-parlay joint-probability model: fit on TRAIN, one TEST look. PAPER / READ-ONLY. See PREREG.md. No network."""
import os, sys, json, math, re, hashlib, datetime as dt, zoneinfo, collections
import numpy as np, pandas as pd
from scipy.special import ndtr, ndtri

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '../..'))
SCR = '/workspace/scratch/large_parlay_joint'
K_LEGS = SCR + '/k_legs_frozen.parquet'
S2 = SCR + '/sweep2_legs_frozen.json'
COMBOS = ROOT + '/data/real_kalshi_combos.jsonl'
PT = zoneinfo.ZoneInfo('America/Los_Angeles')
SEED = 20261201
TRAIN_END = '2026-11-21'          # train: day < this
TEST = ('2026-11-21', '2026-11-27')
BARRED = ('2026-11-28', '2026-11-29')
BAND = (0.55, 0.90)
FEE = 0.07
NODES = 24
FX, FW = np.polynomial.hermite_e.hermegauss(NODES)
FW = FW / FW.sum()
GRID = np.round(np.arange(0.0, 0.6001, 0.005), 4)

def split_of(day):
    if day < TRAIN_END: return 'train'
    if TEST[0] <= day <= TEST[1]: return 'test'
    if BARRED[0] <= day <= BARRED[1]: return 'barred'
    return 'other'

def clipp(p): return np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
def logit(p): p = clipp(p); return np.log(p / (1 - p))

# ---------------- pair log-likelihood for the one-factor model ----------------
def pair_ll(ci, cj, si, sj, yi, yj, rhos, chunk=40000):
    out = np.zeros(len(rhos))
    pi = ndtr(-ci); pj = ndtr(-cj)
    for lo in range(0, len(ci), chunk):
        sl = slice(lo, lo + chunk)
        for k, r in enumerate(rhos):
            a, b = math.sqrt(r), math.sqrt(1 - r)
            ti = ndtr((si[sl, None] * a * FX[None, :] - ci[sl, None]) / b)
            tj = ndtr((sj[sl, None] * a * FX[None, :] - cj[sl, None]) / b)
            p11 = (ti * tj) @ FW
            p10 = pi[sl] - p11; p01 = pj[sl] - p11; p00 = 1 - pi[sl] - pj[sl] + p11
            p11 = np.clip(p11, 1e-12, 1); p10 = np.clip(p10, 1e-12, 1); p01 = np.clip(p01, 1e-12, 1); p00 = np.clip(p00, 1e-12, 1)
            a11 = yi[sl] * yj[sl]; a10 = yi[sl] * (1 - yj[sl]); a01 = (1 - yi[sl]) * yj[sl]; a00 = (1 - yi[sl]) * (1 - yj[sl])
            out[k] += (a11 * np.log(p11) + a10 * np.log(p10) + a01 * np.log(p01) + a00 * np.log(p00)).sum()
    return out

def fit_rho(ci, cj, si, sj, yi, yj):
    ll = pair_ll(ci, cj, si, sj, yi, yj, GRID)
    k = int(np.argmax(ll))
    return float(GRID[k]), float(ll[k] - ll[0]), int(len(ci))

# ---------------- joint all-hit probability ----------------
def joint(p, s, gidx, rg_leg, rx):
    """P(all legs hit) under the two-level factor model. p, s, gidx, rg_leg are arrays per leg."""
    p = clipp(p); c = ndtri(1 - p); s = np.asarray(s, float)
    gidx = np.asarray(gidx); rg_leg = np.asarray(rg_leg, float)
    ax = math.sqrt(rx)
    tot = np.ones(NODES)
    for g in np.unique(gidx):
        m = gidx == g
        rg = max(float(rg_leg[m][0]), rx)
        ag = math.sqrt(rg - rx); b = math.sqrt(1 - rg)
        cc = c[m]; ss = s[m]
        arg = (ss[None, None, :] * (ax * FX[:, None, None] + ag * FX[None, :, None]) - cc[None, None, :]) / b
        pr = ndtr(arg).prod(axis=2) @ FW
        tot = tot * pr
    return float(tot @ FW)

# ---------------- bootstrap ----------------
def cluster_boot(vals, groups, B=2000, seed=SEED, stat='mean'):
    """vals: 1-D; groups: labels. Returns (point, lo, hi) of sum(vals)/len(vals) pooled over resampled clusters."""
    vals = np.asarray(vals, float); groups = np.asarray(groups)
    ug, inv = np.unique(groups, return_inverse=True)
    sums = np.bincount(inv, weights=vals, minlength=len(ug)); cnts = np.bincount(inv, minlength=len(ug)).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ug), size=(B, len(ug)))
    est = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(vals.sum() / len(vals)), float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))

def ratio_boot(num, den, groups, B=2000, seed=SEED):
    num = np.asarray(num, float); den = np.asarray(den, float); groups = np.asarray(groups)
    ug, inv = np.unique(groups, return_inverse=True)
    sn = np.bincount(inv, weights=num, minlength=len(ug)); sd = np.bincount(inv, weights=den, minlength=len(ug))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ug), size=(B, len(ug)))
    d = sd[idx].sum(1)
    est = np.where(d > 0, sn[idx].sum(1) / np.where(d > 0, d, 1), np.nan)
    return float(num.sum() / den.sum()) if den.sum() else float('nan'), float(np.nanpercentile(est, 2.5)), float(np.nanpercentile(est, 97.5))

def ll1(y, q):
    q = np.clip(q, 1e-12, 1 - 1e-12); return -(y * np.log(q) + (1 - y) * np.log(1 - q))

# ---------------- logistic recalibration ----------------
def fit_logit(x, y, iters=50):
    X = np.c_[np.ones(len(x)), x]; w = np.array([0.0, 1.0])
    for _ in range(iters):
        z = X @ w; p = 1 / (1 + np.exp(-z)); g = X.T @ (y - p)
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(2)
        w = w + np.linalg.solve(H, g)
    return [float(w[0]), float(w[1])]
def apply_logit(w, ask): return 1 / (1 + np.exp(-(w[0] + w[1] * logit(ask))))

def saturated_mask(d):
    """True where the model opinion is a saturation artifact (raw p >= 0.999 or <= 0.001)."""
    if 'model_p_raw' in d.columns:
        raw = d.model_p_raw.astype(float)
        return ~((raw > 0.001) & (raw < 0.999))
    mp = d.model_p.astype(float)
    return ~((mp > 0.001) & (mp < 0.999)) | (mp == 0.99) | (mp == 0.01)

# ======================= U1 =======================
def load_u1():
    d = pd.read_parquet(K_LEGS)
    d = d[d.direction.isin(['More', 'Less'])].copy()
    d = d.drop_duplicates('ticker', keep='first')
    d['split'] = d.day.map(split_of)
    d['s'] = np.where(d.direction == 'More', 1.0, -1.0)
    # Saturation mask (2026-12-02 fix, Blindspots pass 30): after commit 524a0cac8 served model_p is clamped to [0.01,0.99], so a
    # value test on model_p no longer detects a saturated leg. Use the un-clamped model_p_raw when the table has it; otherwise
    # (pre-clamp frozen tables) the original value test plus exact 0.99/0.01 (clamp signature). Identical on the Dec 1 frozen file.
    d['sat'] = saturated_mask(d)
    d['p2'] = np.where(~d.sat, d.model_p, d.ask)
    d = d.reset_index(drop=True)
    return d

def u1_pairs(tr, rng, cap=150000):
    """Return same-game and cross-game pair index arrays (i,j) among TRAIN band legs, distinct players."""
    tr = tr.reset_index(drop=True)
    sg_i, sg_j, xg_i, xg_j = [], [], [], []
    for day, dd in tr.groupby('day'):
        for g, gg in dd.groupby('game'):
            ix = gg.index.values; pl = gg.player.values
            if len(ix) < 2: continue
            m = min(len(ix), 400)
            sel = rng.choice(len(ix), size=m, replace=False) if len(ix) > m else np.arange(len(ix))
            a = ix[sel]; pa = pl[sel]
            I, J = np.triu_indices(len(a), 1)
            keep = pa[I] != pa[J]
            sg_i.append(a[I[keep]]); sg_j.append(a[J[keep]])
        ix = dd.index.values; gm = dd.game.values
        if len(ix) > 1:
            n = 4000
            I = rng.integers(0, len(ix), n); J = rng.integers(0, len(ix), n)
            keep = gm[I] != gm[J]
            xg_i.append(ix[I[keep]]); xg_j.append(ix[J[keep]])
    cat = lambda L: np.concatenate(L) if L else np.array([], int)
    sg_i, sg_j, xg_i, xg_j = cat(sg_i), cat(sg_j), cat(xg_i), cat(xg_j)
    if len(sg_i) > cap:
        k = rng.choice(len(sg_i), cap, replace=False); sg_i, sg_j = sg_i[k], sg_j[k]
    if len(xg_i) > cap:
        k = rng.choice(len(xg_i), cap, replace=False); xg_i, xg_j = xg_i[k], xg_j[k]
    return tr, sg_i, sg_j, xg_i, xg_j

def fit_u1(d):
    rng = np.random.default_rng(SEED)
    band = d[(d.ask >= BAND[0]) & (d.ask <= BAND[1])]
    tr = band[band.split == 'train']
    params = {'n_train_band_legs': int(len(tr)), 'recal': {}, 'rho': {}}
    for lg, g in tr.groupby('league'):
        params['recal'][lg] = fit_logit(logit(g.ask.values), g.y.values.astype(float))
    for lg in ['nba', 'nhl', 'nfl']:
        params['recal'].setdefault(lg, [0.0, 1.0])
    tr2, si, sj, xi, xj = u1_pairs(tr, rng)
    base = {'B0': tr2.ask.values, 'B1': np.array([apply_logit(params['recal'][l], a) for l, a in zip(tr2.league.values, tr2.ask.values)]),
            'B2': tr2.p2.values}
    for arm, pv in base.items():
        c = ndtri(1 - clipp(pv)); s = tr2.s.values; y = tr2.y.values.astype(float); lgs = tr2.league.values
        r = {}
        # cross-game pooled
        r['rx'] = fit_rho(c[xi], c[xj], s[xi], s[xj], y[xi], y[xj])
        for lg in ['nba', 'nhl', 'nfl']:
            m = (lgs[si] == lg) & (lgs[sj] == lg)
            if m.sum() < 500: r['rg_' + lg] = (None, None, int(m.sum())); continue
            r['rg_' + lg] = fit_rho(c[si[m]], c[sj[m]], s[si[m]], s[sj[m]], y[si[m]], y[sj[m]])
        # blowout split (nba only)
        bo = tr2.blowout_high.values
        for flag in [True, False]:
            m = (lgs[si] == 'nba') & (lgs[sj] == 'nba') & (bo[si] == flag) & (bo[sj] == flag)
            if m.sum() < 500: r['rg_nba_blow_%s' % flag] = (None, None, int(m.sum())); continue
            r['rg_nba_blow_%s' % flag] = fit_rho(c[si[m]], c[sj[m]], s[si[m]], s[sj[m]], y[si[m]], y[sj[m]])
        params['rho'][arm] = r
    params['pairs'] = {'same_game': int(len(si)), 'cross_game': int(len(xi))}
    return params

# ======================= U2 =======================
SERIES_TOT = re.compile(r'(TOTAL|TEAMTOTAL|1HTOTAL)$')
def sport_of(series):
    m = re.match(r'KX(NBA|NFL|NHL|NCAAF|NCAAMB|NCAAWB)', series)
    return m.group(1) if m else 'OTH'
def is_gameish(series): return bool(re.search(r'(GAME|SPREAD|1H)$', series))
def sign_for(series, side):
    if side == 'no' and not is_gameish(series): return -1.0
    return 1.0
def entity(leg):
    parts = leg.split('-')
    return re.sub(r'\d+$', '', parts[2]) if len(parts) > 2 else ''

def load_u2():
    L = json.load(open(S2))
    agg = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for l in open(COMBOS):
        r = json.loads(l)
        if 'cost' in r and 'market_ticker' in r and 'contracts' in r:
            a = agg[r['market_ticker']]; a[0] += r['contracts']; a[1] += r['cost']; a[2] += r['fees']
    tickets = []; drop = collections.Counter()
    for r in L:
        if not r.get('legs'): drop['no_legs'] += 1; continue
        day = dt.datetime.fromtimestamp(r['ts'], PT).date().isoformat()
        legs = []; ok = True
        for l in r['legs']:
            if l['ask'] is None: ok = False; drop['no_ask'] += 1; break
            if l['result'] not in ('yes', 'no'): ok = False; drop['scalar_or_unsettled'] += 1; break
            series = l['leg'].split('-')[0]
            ev = l['event'] or l['leg'].rsplit('-', 1)[0]
            legs.append(dict(leg=l['leg'], side=l['side'], ask=float(l['ask']), y=int(l['result'] == l['side']), series=series,
                             game=(sport_of(series), ev.split('-')[1] if '-' in ev else ev), event=ev, ent=entity(l['leg']),
                             s=sign_for(series, l['side'])))
        if not ok: continue
        if r['combo'] not in agg: drop['no_order_row'] += 1; continue
        c, cost, fees = agg[r['combo']]
        win = int(r['combo_result'] == 'yes')
        if win != int(all(x['y'] for x in legs)): drop['combo_vs_legs_mismatch'] += 1
        tickets.append(dict(combo=r['combo'], day=day, split=split_of(day), legs=legs, k=len(legs), fill=cost / c, fee_rate=fees / cost if cost else FEE,
                            win=win, all_y=int(all(x['y'] for x in legs)), games=len({x['game'] for x in legs}), mult=c / cost if cost else float('nan')))
    return tickets, dict(drop)

def u2_unique_legs(tickets):
    seen = {}
    for t in sorted(tickets, key=lambda t: t['day']):
        for x in t['legs']:
            k = (x['leg'], x['side'])
            if k not in seen: seen[k] = dict(x, day=t['day'], split=t['split'])
    return list(seen.values())

def u2_pair_ok(a, b):
    if a['game'] == b['game']:
        if a['series'] == b['series'] and a['event'] == b['event'] and (is_gameish(a['series']) or SERIES_TOT.search(a['series'])): return False
        if a['series'] == b['series'] and a['event'] == b['event'] and a['ent'] == b['ent']: return False
        if a['event'] == b['event'] and a['ent'] == b['ent'] and a['ent'] and a['series'] != b['series'] and is_gameish(a['series']) and is_gameish(b['series']): return False
    return True

def fit_u2(tickets):
    uniq = [x for x in u2_unique_legs(tickets) if x['split'] == 'train']
    params = {'n_train_unique_legs': len(uniq)}
    w = fit_logit(logit([x['ask'] for x in uniq]), np.array([x['y'] for x in uniq], float))
    params['recal'] = w
    rng = np.random.default_rng(SEED)
    sgA, sgB, xgA, xgB = [], [], [], []
    bygame = collections.defaultdict(list); byday = collections.defaultdict(list)
    for x in uniq: bygame[x['game']].append(x); byday[x['day']].append(x)
    for g, xs in bygame.items():
        for i in range(len(xs)):
            for j in range(i + 1, len(xs)):
                if u2_pair_ok(xs[i], xs[j]): sgA.append(xs[i]); sgB.append(xs[j])
    for d, xs in byday.items():
        n = len(xs)
        if n < 2: continue
        for _ in range(min(20000, n * n)):
            i, j = rng.integers(0, n, 2)
            if xs[i]['game'] != xs[j]['game']: xgA.append(xs[i]); xgB.append(xs[j])
    def arr(A, B, recal):
        f = (lambda x: float(apply_logit(w, x['ask']))) if recal else (lambda x: x['ask'])
        ci = ndtri(1 - clipp([f(x) for x in A])); cj = ndtri(1 - clipp([f(x) for x in B]))
        return ci, cj, np.array([x['s'] for x in A]), np.array([x['s'] for x in B]), np.array([x['y'] for x in A], float), np.array([x['y'] for x in B], float)
    params['rho'] = {}
    for arm, rc in [('B0', False), ('B1', True)]:
        r = {}
        r['rg'] = fit_rho(*arr(sgA, sgB, rc)) if len(sgA) > 200 else (None, None, len(sgA))
        r['rx'] = fit_rho(*arr(xgA, xgB, rc)) if len(xgA) > 200 else (None, None, len(xgA))
        params['rho'][arm] = r
    params['pairs'] = {'same_game': len(sgA), 'cross_game': len(xgA)}
    # fill markup buckets on TRAIN tickets
    def bucket(k): return '<=5' if k <= 5 else ('6-10' if k <= 10 else ('11-20' if k <= 20 else '21+'))
    br = collections.defaultdict(list); fr = []
    for t in tickets:
        if t['split'] != 'train': continue
        pa = float(np.prod([x['ask'] for x in t['legs']])); br[bucket(t['k'])].append(t['fill'] / pa); fr.append(t['fee_rate'])
    M = {}; last = 1.0
    for b in ['<=5', '6-10', '11-20', '21+']:
        if len(br[b]) >= 10: last = float(np.median(br[b]))
        M[b] = dict(M=last, n=len(br[b]), borrowed=len(br[b]) < 10)
    params['M'] = M; params['train_fee_over_cost_median'] = float(np.median(fr))
    params['n_train_tickets'] = sum(1 for t in tickets if t['split'] == 'train')
    return params

def bucket(k): return '<=5' if k <= 5 else ('6-10' if k <= 10 else ('11-20' if k <= 20 else '21+'))


# ======================= TEST STAGE =======================
TYPES = [('SG', 2), ('SG', 3), ('SG', 4), ('XG', 2), ('XG', 5), ('XG', 10), ('CL', 8), ('CL', 16)]
PER = 300

def gen_combos(d, day, rng):
    pool = d[(d.day == day) & (d.ask >= BAND[0]) & (d.ask <= BAND[1]) & (d.player.fillna('') != '')]
    if len(pool) == 0: return []
    games = {g: gg for g, gg in pool.groupby('game')}
    gplayers = {g: gg.player.unique() for g, gg in games.items()}
    out = []
    def pick(g, k):
        pl = rng.choice(gplayers[g], size=k, replace=False)
        gg = games[g]; ids = []
        for p in pl:
            c = gg.index[gg.player.values == p]; ids.append(int(rng.choice(c)))
        return ids
    for typ, k in TYPES:
        for _ in range(PER):
            if typ == 'SG':
                el = [g for g in games if len(gplayers[g]) >= k]
                if not el: break
                g = el[rng.integers(len(el))]; ids = pick(g, k)
            elif typ == 'XG':
                if len(games) < k: break
                gs = rng.choice(list(games.keys()), size=k, replace=False); ids = [pick(g, 1)[0] for g in gs]
            else:
                ng = k // 4; el = [g for g in games if len(gplayers[g]) >= 4]
                if len(el) < ng: break
                gs = rng.choice(el, size=ng, replace=False); ids = []
                for g in gs: ids += pick(g, 4)
            out.append((typ, k, ids))
    return out

def rg_for(prm, lg, blow, mode):
    r = prm
    if mode == 'D2' and lg == 'nba' and blow in (True, False):
        v = r.get('rg_nba_blow_%s' % blow, [None])[0]
        if v is not None: return v
    v = r.get('rg_' + lg, [None])[0]
    return 0.0 if v is None else v

def u1_q(d, ids, prm1):
    sub = d.loc[ids]
    gcode = pd.factorize(sub.game.values)[0]
    res = {'prodask': float(np.prod(sub.ask.values))}
    for arm in ['B0', 'B1', 'B2']:
        if arm == 'B0': p = sub.ask.values
        elif arm == 'B1': p = np.array([apply_logit(prm1['recal'][l], a) for l, a in zip(sub.league.values, sub.ask.values)])
        else: p = sub.p2.values
        res[arm + 'D0'] = float(np.prod(clipp(p)))
        rx = prm1['rho'][arm]['rx'][0] or 0.0
        for mode in ['D1', 'D2']:
            rgl = np.array([rg_for(prm1['rho'][arm], l, b, mode) for l, b in zip(sub.league.values, sub.blowout_high.values)])
            res[arm + mode] = joint(p, sub.s.values, gcode, rgl, rx)
    return res, sub

def summarize_arm(rows, arm, base='B0D0', B=2000):
    q = np.array([r[arm] for r in rows]); qb = np.array([r[base] for r in rows]); y = np.array([r['y'] for r in rows], float); day = np.array([r['day'] for r in rows])
    out = {'n': len(rows), 'hits': int(y.sum()), 'sum_q': float(q.sum())}
    out['calib_ratio'] = ratio_boot(y, q, day, B=B)
    out['brier_diff_vs_base'] = cluster_boot((y - q) ** 2 - (y - qb) ** 2, day, B=B)
    out['ll_diff_vs_base'] = cluster_boot(ll1(y, q) - ll1(y, qb), day, B=B)
    out['n_days'] = int(len(set(day)))
    return out

def run_u1(d, prm1, M, split_range):
    rng = np.random.default_rng(SEED)
    days = sorted(x for x in d.day.unique() if split_range[0] <= x <= split_range[1])
    rows = []
    for day in days:
        rng_d = np.random.default_rng([SEED, int(day.replace('-', ''))])
        for typ, k, ids in gen_combos(d, day, rng_d):
            q, sub = u1_q(d, ids, prm1)
            q.update(dict(day=day, typ='%s-%d' % (typ, k), k=k, y=int(sub.y.values.all()), ngames=int(sub.game.nunique())))
            rows.append(q)
    return rows

def flag_stats(rows, arm, M, B=2000):
    res = {}
    for label, mk in [('modelled_fill_plus_fee', lambda r: (r['prodask'] * M[bucket(r['k'])]['M'] * (1 + FEE))),
                      ('M1_plus_fee', lambda r: r['prodask'] * (1 + FEE)), ('fair_fill', lambda r: r['prodask'])]:
        for scope, sel in [('large_k>=5', lambda r: r['k'] >= 5), ('all', lambda r: True)]:
            fl = [r for r in rows if sel(r) and r[arm] > mk(r)]
            e = {'n_flagged': len(fl), 'n_scope': sum(1 for r in rows if sel(r))}
            if fl:
                y = np.array([r['y'] for r in fl], float); cost = np.array([mk(r) for r in fl]); day = np.array([r['day'] for r in fl])
                e.update(sum_q=float(sum(r[arm] for r in fl)), hits=int(y.sum()), n_days=int(len(set(day))),
                         exp_roi_model=float(np.mean([r[arm] / mk(r) - 1 for r in fl])),
                         roi=cluster_boot(y / cost - 1, day, B=B),
                         exp_hits_askprod=float(sum(r['B0D0'] for r in fl)))
            res['%s|%s' % (label, scope)] = e
    return res

def leg_level_u1(d, split, prm1, B=2000):
    g = d[(d.split == split) & (d.ask >= BAND[0]) & (d.ask <= BAND[1])]
    y = g.y.values.astype(float); gid = g.game.values
    p0 = g.ask.values; p1 = np.array([apply_logit(prm1['recal'][l], a) for l, a in zip(g.league.values, g.ask.values)]); p2 = g.p2.values
    br = lambda p: (y - p) ** 2
    out = {'n': len(g), 'n_games': int(g.game.nunique()), 'n_days': int(g.day.nunique()), 'n_saturated_model_p': int(g.sat.sum()),
           'hit': float(y.mean()), 'ask': float(p0.mean()), 'hit_minus_ask': cluster_boot(y - p0, gid, B=B)}
    out['brier_B1_minus_B0'] = cluster_boot(br(p1) - br(p0), gid, B=B)
    out['brier_B2_minus_B0'] = cluster_boot(br(p2) - br(p0), gid, B=B)
    out['ll_B2_minus_B0'] = cluster_boot(ll1(y, clipp(p2)) - ll1(y, clipp(p0)), gid, B=B)
    return out

def flb_u1(d, split, B=2000):
    g = d[d.split == split]; res = {}
    for lo, hi in [(0, .2), (.2, .5), (.5, .8), (.8, .9001)]:
        m = g[(g.ask >= lo) & (g.ask < hi)]
        if len(m): res['%.2f-%.2f' % (lo, hi)] = dict(n=len(m), n_games=int(m.game.nunique()), ask=float(m.ask.mean()), hit=float(m.y.mean()), hit_minus_ask=cluster_boot(m.y.values - m.ask.values, m.game.values, B=B))
    return res

def injury_u1(d, split, B=2000):
    g = d[(d.split == split) & (d.ask >= BAND[0]) & (d.ask <= BAND[1])]; res = {}
    for st, m in g.groupby('injury'):
        if len(m) >= 30: res[st] = dict(n=len(m), n_games=int(m.game.nunique()), hit_minus_ask=cluster_boot(m.y.values - m.ask.values, m.game.values, B=B))
    return res

def u2_ticket_q(t, prm2, arm):
    legs = t['legs']
    p = np.array([x['ask'] for x in legs])
    if arm == 'B1': p = apply_logit(prm2['recal'], p)
    gk = {g: i for i, g in enumerate(sorted({x['game'] for x in legs}, key=str))}
    gidx = [gk[x['game']] for x in legs]; s = [x['s'] for x in legs]
    r = prm2['rho'][arm]; rg = r['rg'][0] or 0.0; rx = r['rx'][0] or 0.0
    return joint(p, s, gidx, [rg] * len(legs), rx), joint(p, s, gidx, [0.0] * len(legs), 0.0)

def run_u2(tickets, prm2, B=2000):
    out = {}
    for split in ['train', 'test', 'barred']:
        ts = [t for t in tickets if t['split'] == split]
        e = {'n_tickets': len(ts), 'n_days': len({t['day'] for t in ts}), 'wins': int(sum(t['win'] for t in ts)),
             'same_game_tickets': sum(1 for t in ts if t['games'] < t['k']), 'cross_game_only_tickets': sum(1 for t in ts if t['games'] == t['k']),
             'k>=5': sum(1 for t in ts if t['k'] >= 5), 'k>=40': sum(1 for t in ts if t['k'] >= 40), 'mult>=750': sum(1 for t in ts if t['mult'] >= 750),
             'mult>=100': sum(1 for t in ts if t['mult'] >= 100)}
        if ts:
            q = {'ASKPROD': [], 'D1B0': [], 'D1B1': [], 'FILL': []}
            for t in ts:
                q['ASKPROD'].append(float(np.prod([x['ask'] for x in t['legs']]))); q['FILL'].append(t['fill'])
                q['D1B0'].append(u2_ticket_q(t, prm2, 'B0')[0]); q['D1B1'].append(u2_ticket_q(t, prm2, 'B1')[0])
            y = np.array([t['win'] for t in ts], float); day = np.array([t['day'] for t in ts])
            for a, v in q.items():
                v = np.array(v); e['exp_wins_' + a] = float(v.sum())
                if a != 'ASKPROD': e['brier_diff_vs_askprod_' + a] = cluster_boot((y - v) ** 2 - (y - np.array(q['ASKPROD'])) ** 2, day, B=B)
                if a != 'ASKPROD': e['ll_diff_vs_askprod_' + a] = cluster_boot(ll1(y, v) - ll1(y, np.array(q['ASKPROD'])), day, B=B)
            fl = [i for i, t in enumerate(ts) if q['D1B0'][i] > t['fill'] * (1 + FEE)]
            e['flagged_D1B0_gt_fill_plus_fee'] = dict(n=len(fl), wins=int(sum(ts[i]['win'] for i in fl)), sum_q=float(sum(q['D1B0'][i] for i in fl)))
            # legsets
            LS = []
            for t in ts:
                byg = collections.defaultdict(list)
                for x in t['legs']: byg[x['game']].append(x)
                for g, xs in byg.items():
                    if len(xs) >= 2:
                        p = np.array([x['ask'] for x in xs]); s = [x['s'] for x in xs]
                        q1 = joint(p, s, [0] * len(xs), [prm2['rho']['B0']['rg'][0] or 0.0] * len(xs), 0.0)
                        LS.append((int(all(x['y'] for x in xs)), float(np.prod(p)), q1, g))
            if LS:
                ly = np.array([a[0] for a in LS], float); l0 = np.array([a[1] for a in LS]); l1 = np.array([a[2] for a in LS]); lg = np.array([str(a[3]) for a in LS])
                e['legsets'] = dict(n=len(LS), n_games=len(set(lg)), hits=int(ly.sum()), exp_D0=float(l0.sum()), exp_D1=float(l1.sum()),
                                    brier_D1_minus_D0=cluster_boot((ly - l1) ** 2 - (ly - l0) ** 2, lg, B=B), hit_ratio_D0=ratio_boot(ly, l0, lg, B=B))
        out[split] = e
    return out

def flb_u2(tickets, B=2000):
    uniq = u2_unique_legs(tickets); res = {}
    for split in ['train', 'test', 'barred']:
        g = [x for x in uniq if x['split'] == split]; r = {}
        for lo, hi in [(.5, .8), (.8, .9), (.9, .95), (.95, 1.0)]:
            m = [x for x in g if lo <= x['ask'] < hi]
            if m:
                r['%.2f-%.2f' % (lo, hi)] = dict(n=len(m), n_games=len({x['game'] for x in m}), ask=float(np.mean([x['ask'] for x in m])), hit=float(np.mean([x['y'] for x in m])),
                                                 hit_minus_ask=cluster_boot(np.array([x['y'] - x['ask'] for x in m]), np.array([str(x['game']) for x in m]), B=B))
        res[split] = r
    return res

def power_table():
    res = {}
    for M in [1.5, 10, 100, 750, 1000]:
        n = ((1.96 + 0.84) ** 2) * M / (0.10 ** 2)
        res['%sx' % M] = dict(tickets_for_80pct_power_at_10pct_roi=int(round(n)), expected_hits=round(n / M, 1))
    return res


def inventory():
    """All 264 sweep2 combos (priced or not): payout multiple and win by split. Descriptive counts only."""
    L = json.load(open(S2)); agg = collections.defaultdict(lambda: [0.0, 0.0])
    for l in open(COMBOS):
        r = json.loads(l)
        if 'cost' in r and 'market_ticker' in r and 'contracts' in r:
            a = agg[r['market_ticker']]; a[0] += r['contracts']; a[1] += r['cost']
    res = {}
    for r in L:
        day = dt.datetime.fromtimestamp(r['ts'], PT).date().isoformat(); sp = split_of(day)
        e = res.setdefault(sp, collections.Counter())
        e['combos'] += 1
        if r['combo_result'] not in ('yes', 'no'): e['unsettled_or_scalar'] += 1; continue
        c, cost = agg.get(r['combo'], [0, 0])
        if not cost: e['no_order_row'] += 1; continue
        m = c / cost; win = r['combo_result'] == 'yes'; k = len(r['legs'])
        e['settled'] += 1; e['wins'] += int(win)
        for lab, ok in [('k>=5', k >= 5), ('k>=40', k >= 40), ('mult>=100', m >= 100), ('mult>=750', m >= 750), ('mult>=1000', m >= 1000)]:
            if ok: e[lab] += 1; e[lab + '_wins'] += int(win)
        e['all_legs_priced'] += int(all(l['ask'] is not None for l in r['legs']))
    return {k: dict(v) for k, v in res.items()}

def main_test():
    stamp = HERE + '/TEST_LOOKED.stamp'
    if os.path.exists(stamp): sys.exit('TEST already looked at; refusing second look')
    open(stamp, 'w').write(dt.datetime.now(PT).isoformat())
    P = json.load(open(HERE + '/params.json'))
    d = load_u1(); tk, drop = load_u2()
    M = P['u2']['M']
    res = {'inventory': inventory(), 'params_sha': P['sha'], 'u2_drop': drop, 'power': power_table(), 'M': M}
    arms = ['B0D0', 'B0D1', 'B0D2', 'B1D0', 'B1D1', 'B1D2', 'B2D0', 'B2D1', 'B2D2']
    for name, rng_ in [('test', TEST), ('barred_exposed_descriptive', (BARRED[0], BARRED[1]))]:
        rows = run_u1(d, P['u1'], M, rng_)
        pd.DataFrame(rows).to_csv(HERE + '/u1_combos_%s.csv' % name.split('_')[0], index=False)
        sec = {'n_combos': len(rows), 'n_days': len({r['day'] for r in rows})}
        sec['counts_by_type'] = dict(collections.Counter(r['typ'] for r in rows))
        sec['joint'] = {}
        for scope, sel in [('all', lambda r: True), ('large_k>=5', lambda r: r['k'] >= 5), ('small_k<5', lambda r: r['k'] < 5)] + [('type_' + t, (lambda t: lambda r: r['typ'] == t)(t)) for t in sorted({r['typ'] for r in rows})]:
            sub = [r for r in rows if sel(r)]
            if sub: sec['joint'][scope] = {a: summarize_arm(sub, a) for a in arms}
        sec['flags'] = {a: flag_stats(rows, a, M) for a in arms if a != 'B0D0'}
        sec['leg_level'] = leg_level_u1(d, 'test' if name == 'test' else 'barred', P['u1'])
        res[name] = sec
    res['flb_u1'] = {s: flb_u1(d, s) for s in ['train', 'test']}
    res['injury_u1'] = {s: injury_u1(d, s) for s in ['train', 'test']}
    res['u2'] = run_u2(tk, P['u2'])
    res['flb_u2'] = flb_u2(tk)
    json.dump(res, open(HERE + '/results.json', 'w'), indent=1, default=str)
    print('done')

if __name__ == '__main__':
    stage = sys.argv[1]
    if stage == 'fit':
        d = load_u1(); p1 = fit_u1(d)
        tk, drop = load_u2(); p2 = fit_u2(tk)
        out = {'u1': p1, 'u2': p2, 'u2_drop': drop,
               'sha': {'k_legs': hashlib.sha256(open(K_LEGS, 'rb').read()).hexdigest()[:16], 'sweep2': hashlib.sha256(open(S2, 'rb').read()).hexdigest()[:16],
                       'combos': hashlib.sha256(open(COMBOS, 'rb').read()).hexdigest()[:16]}}
        json.dump(out, open(HERE + '/params.json', 'w'), indent=1)
        print(json.dumps(out, indent=1))
    if stage == 'test':
        main_test()

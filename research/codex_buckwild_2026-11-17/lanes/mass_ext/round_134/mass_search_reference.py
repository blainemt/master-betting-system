#!/usr/bin/env python3
"""Mass edge search: vectorized grid over all 1..4-way conjunction cells, game-clustered tests, BH across the pass,
sealed validation/holdout stage, cluster bootstrap, slippage, null permutation sims. Paper research only; never bets.
Usage: python3 search.py [--workers 2] [--null-runs 2] [--force]"""
import argparse, itertools, json, math, os, sys, time, hashlib
from pathlib import Path
from datetime import datetime, timedelta, timezone
from multiprocessing import Pool
import numpy as np, pandas as pd
from scipy import stats

PREREG_VERSION = 1
HERE = Path(__file__).resolve().parent; DATA = HERE / 'data'; PT = timezone(timedelta(hours=-8))
MAX_ORDER = 4; Q = 0.10; NBOOT = 2000
GATES = {'K': dict(dn=100, dg=20, vn=30, vg=8), 'G': dict(dn=150, dg=100, vn=50, vg=30)}
rng = np.random.default_rng(20261124)

def fee(p):  # Kalshi taker fee, 1-contract rounding (conservative)
    return np.ceil(np.round(0.07 * p * (1 - p) * 100, 6)) / 100

def cut(x, edges, labels):
    c = pd.cut(x, edges, labels=labels, right=False)
    return c.astype(object).where(c.notna(), 'na')

# ---------------------------------------------------------------- dimensions
def k_dims(df):
    d = {}
    d['league'] = df.league; d['family'] = df.family; d['mtype'] = df.mtype.fillna('na'); d['side'] = df.side
    d['price'] = cut(df.ask, [0, .15, .25, .35, .45, .55, .65, .75, .85, .90, .95, 1.01],
                     ['<15', '15-25', '25-35', '35-45', '45-55', '55-65', '65-75', '75-85', '85-90', '90-95', '95+'])
    gap = df.model_p - df.ask
    d['gap'] = cut(gap, [-9, -.15, -.08, -.03, 0, .03, .08, .15, 9], ['<-15', '-15..-8', '-8..-3', '-3..0', '0..3', '3..8', '8..15', '>15'])
    d['model_p'] = cut(df.model_p, [0, .25, .5, .75, .85, .95, 1.01], ['<25', '25-50', '50-75', '75-85', '85-95', '95+'])
    d['rung'] = cut(df.rung_rank, [0, 1, 2, 3, 5, 999], ['soft0', 'r1', 'r2', 'r3-4', 'r5+'])
    inj = df.injury.fillna('none').str.lower()
    d['injury'] = np.where(inj.isin(['questionable', 'day-to-day', 'probable', 'game-time decision']), 'flagged',
                  np.where(inj.isin(['not listed', 'active', 'available', 'not designated']), 'clean', 'unknown'))
    d['rest'] = cut(df.rest, [0, 1, 2, 99], ['b2b', '1day', '2+'])
    adv = df.rest - df.opp_rest
    d['rest_adv'] = cut(adv, [-99, -0.5, 0.5, 99], ['less', 'equal', 'more'])
    d['home'] = np.where(df.is_home == 1, 'home', np.where(df.is_home == 0, 'away', 'na'))
    d['tts'] = cut(df.tts_h, [0, 4, 6, 9, 999], ['<4h', '4-6h', '6-9h', '9h+'])
    d['qage'] = cut(df.quote_age_min.astype(float), [0, 1, 10, 60, 1e9], ['<1m', '1-10m', '10-60m', '60m+'])
    d['proj_min'] = cut(df.proj_min.astype(float), [0, 15, 25, 32, 99], ['<15', '15-25', '25-32', '32+'])
    d['blowout'] = df.blowout_high.map({True: 'yes', False: 'no'}).fillna('na')
    return pd.DataFrame(d, index=df.index).astype(str)

def g_dims(df):
    d = {}
    d['market'] = df.market; d['bet_side'] = df.bet_side
    d['fav'] = np.where(df.imp > 0.5, 'fav', 'dog')
    d['price'] = cut(df.imp, [0, .2, .35, .45, .5, .53, .56, .65, .8, 1.01], ['<20', '20-35', '35-45', '45-50', '50-53', '53-56', '56-65', '65-80', '80+'])
    ln = df.line.abs()
    sp = cut(ln, [0, 2.75, 3.25, 6.75, 7.25, 9.75, 99], ['0-2.5', '3', '3.5-6.5', '7', '7.5-9.5', '10+'])
    tot = cut(df.line, [0, 40, 45, 50, 999], ['<40', '40-44.5', '45-49.5', '50+'])
    d['line'] = np.where(df.market == 'spread', 'sp' + sp.astype(str), np.where(df.market == 'total', 'tot' + tot.astype(str), 'na'))
    d['rest_diff'] = cut(df.rest_diff, [-99, -2.5, -0.5, 0.5, 2.5, 99], ['<=-3', '-2..-1', '0', '1..2', '>=3'])
    own = np.where(df.bet_side == 'away', df.away_rest, df.home_rest)
    d['off_bye'] = np.where(own >= 10, 'bye', np.where(np.isnan(own), 'na', 'no'))
    d['div'] = df.div_game.fillna('na').astype(str)
    d['roof'] = df.roof.fillna('na'); d['surface'] = np.where(df.surface.fillna('').str.contains('grass'), 'grass', np.where(df.surface.fillna('') == '', 'na', 'turf'))
    d['week'] = cut(df.week, [0, 5, 10, 15, 99], ['w1-4', 'w5-9', 'w10-14', 'w15+'])
    d['gtype'] = np.where(df.game_type == 'REG', 'REG', 'POST')
    return pd.DataFrame(d, index=df.index).astype(str)

# ---------------------------------------------------------------- data + splits
def load():
    k = pd.read_parquet(DATA / 'k_legs.parquet'); g = pd.read_parquet(DATA / 'g_lines.parquet')
    k['profit'] = np.where(k.y == 1, 1 - k.ask, -k.ask) - fee(k.ask); k['cost'] = k.ask + fee(k.ask)
    g['profit'] = np.where(g.y == 1, g.dec - 1, -1.0); g['cost'] = 1.0
    days = sorted(k.day.unique()); D = len(days); h = max(3, round(.25 * D)); v = max(3, round(.25 * D))
    split_k = {dd: ('hold' if i >= D - h else 'val' if i >= D - h - v else 'disc') for i, dd in enumerate(days)}
    k['split'] = k.day.map(split_k)
    g['split'] = np.where(g.season <= 2016, 'disc', np.where(g.season <= 2020, 'val', 'hold'))
    return k, g, dict(K={s: [d for d in days if split_k[d] == s] for s in ('disc', 'val', 'hold')},
                      G={'disc': '2006-2016', 'val': '2017-2020', 'hold': '2021+'})

class Fam:
    def __init__(self, name, df, dims):
        self.name = name; self.df = df.reset_index(drop=True); X = dims(self.df).reset_index(drop=True)
        self.dimnames = list(X.columns); self.levels = {c: sorted(X[c].unique()) for c in X.columns}
        self.codes = np.stack([pd.Categorical(X[c], categories=self.levels[c]).codes for c in X.columns], 1).astype(np.int64)
        self.card = np.array([len(self.levels[c]) for c in X.columns], np.int64)
        self.game = pd.factorize(self.df.game)[0].astype(np.int64)
        self.split = self.df.split.values; self.profit = self.df.profit.values.astype(float); self.cost = self.df.cost.values.astype(float)
        self.y = self.df.y.values
    def subsets(self):
        n = len(self.dimnames); return [s for r in range(1, MAX_ORDER + 1) for s in itertools.combinations(range(n), r)]
    def keyof(self, rows, sub):
        key = np.zeros(len(rows), np.int64); mult = 1
        for d in sub: key += self.codes[rows, d] * mult; mult *= self.card[d]
        return key
    def decode(self, sub, key):
        out = []
        for d in sub: out.append(f"{self.dimnames[d]}={self.levels[self.dimnames[d]][key % self.card[d]]}"); key //= self.card[d]
        return ' & '.join(out)

def cell_stats(key, profit, cost, game, ngames_total):
    uk, inv = np.unique(key, return_inverse=True); nc = len(uk)
    n = np.bincount(inv, minlength=nc).astype(float); sp = np.bincount(inv, profit, nc); sc = np.bincount(inv, cost, nc)
    k2 = inv * ngames_total + game; u2, i2, c2 = np.unique(k2, return_inverse=True, return_counts=True)
    S = np.bincount(i2, profit, len(u2)); cell = u2 // ngames_total
    G = np.bincount(cell, minlength=nc).astype(float)
    SS = np.bincount(cell, S * S, nc); SN = np.bincount(cell, S * c2, nc); NN = np.bincount(cell, c2.astype(float) ** 2, nc)
    mu = sp / n; var = np.maximum(SS - 2 * mu * SN + mu * mu * NN, 0) * np.where(G > 1, G / np.maximum(G - 1, 1), np.nan)
    se = np.sqrt(var) / n
    with np.errstate(divide='ignore', invalid='ignore'):
        t = mu / se; p = np.where((G > 1) & (se > 0), stats.t.sf(t, np.maximum(G - 1, 1)), 1.0)
    return uk, n, G, sp, sc, p

# globals for workers
_F = None; _Y = None
def _init(fam, yperm): 
    global _F, _Y; _F = fam; _Y = yperm

def _disc_subset(sub):
    F = _F; rows = np.where(F.split == 'disc')[0]; gate = GATES[F.name]
    profit = F.profit[rows] if _Y is None else _Y[rows]
    key = F.keyof(rows, sub); ng = int(F.game.max()) + 1
    uk, n, G, sp, sc, p = cell_stats(key, profit, F.cost[rows], F.game[rows], ng)
    ok = (n >= gate['dn']) & (G >= gate['dg'])
    return sub, len(uk), uk[ok], n[ok], G[ok], (sp / sc)[ok], p[ok]

def discovery(fam, workers, yperm=None):
    subs = fam.subsets(); res = []
    with Pool(workers, initializer=_init, initargs=(fam, yperm)) as pool:
        for r in pool.imap_unordered(_disc_subset, subs, chunksize=8): res.append(r)
    enumerated = sum(r[1] for r in res)
    tab = [pd.DataFrame(dict(sub=[r[0]] * len(r[2]), key=r[2], n=r[3], games=r[4], roi=r[5], p=r[6])) for r in res if len(r[2])]
    tab = pd.concat(tab, ignore_index=True) if tab else pd.DataFrame(columns=['sub', 'key', 'n', 'games', 'roi', 'p'])
    tab['family'] = fam.name
    return tab, enumerated

def bh(p, q=Q):
    p = np.asarray(p); m = len(p)
    if m == 0: return np.zeros(0, bool), np.zeros(0)
    o = np.argsort(p); ranked = p[o] * m / np.arange(1, m + 1); qv = np.minimum.accumulate(ranked[::-1])[::-1]
    qq = np.empty(m); qq[o] = np.minimum(qv, 1); return qq <= q, qq

def permuted_profit(fam):
    df = fam.df; blk = df.day.astype(str) + (df.ask * 20).astype(int).astype(str) if fam.name == 'K' else \
        df.season.astype(str) + df.market + (df.imp * 20).astype(int).astype(str)
    y = df.y.values.copy()
    for idx in pd.Series(np.arange(len(df))).groupby(blk.values).indices.values():
        y[idx] = rng.permutation(y[idx])
    if fam.name == 'K': return np.where(y == 1, 1 - df.ask, -df.ask) - fee(df.ask.values)
    return np.where(y == 1, df.dec - 1, -1.0)

# ---------------------------------------------------------------- stage 2 (sealed rows read only here)
def split_eval(fam, sub, key, split, slip=0.0):
    rows = np.where(np.isin(fam.split, split))[0]
    m = rows[fam.keyof(rows, sub) == key]
    if fam.name == 'K' and slip:
        a = np.minimum(fam.df.ask.values[m] + slip, .99); pr = np.where(fam.y[m] == 1, 1 - a, -a) - fee(a); co = a + fee(a)
    else: pr, co = fam.profit[m], fam.cost[m]
    return m, pr, co

def summarize(fam, m, pr, co):
    if len(m) == 0: return dict(n=0, games=0, roi=np.nan, hit=np.nan, avg_price=np.nan)
    price = fam.df.ask.values[m] if fam.name == 'K' else fam.df.imp.values[m]
    return dict(n=int(len(m)), games=int(len(np.unique(fam.game[m]))), roi=float(pr.sum() / co.sum()), hit=float(fam.y[m].mean()),
                avg_price=float(price.mean()))

def boot_ci(fam, m, pr, co, nb=NBOOT):
    if len(m) == 0: return np.nan, np.nan
    g = pd.factorize(fam.game[m])[0]; G = g.max() + 1; S = np.bincount(g, pr, G); C = np.bincount(g, co, G)
    W = rng.multinomial(G, np.full(G, 1 / G), size=nb); r = (W @ S) / (W @ C)
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))

def stage2(fam, row):
    sub, key = tuple(row['sub']), int(row['key']); gate = GATES[fam.name]; out = {}
    for s in ('val', 'hold'):
        m, pr, co = split_eval(fam, sub, key, [s]); r = summarize(fam, m, pr, co); out.update({f'{s}_{k}': v for k, v in r.items()})
    m, pr, co = split_eval(fam, sub, key, ['val', 'hold']); out.update({f'oos_{k}': v for k, v in summarize(fam, m, pr, co).items()})
    out['boot_lo'], out['boot_hi'] = boot_ci(fam, m, pr, co)
    if fam.name == 'K':
        m1, pr1, co1 = split_eval(fam, sub, key, ['val', 'hold'], slip=.01); out['oos_roi_slip1'] = float(pr1.sum() / co1.sum()) if len(m1) else np.nan
    else: out['oos_roi_slip1'] = out['oos_roi']
    v_ok = out['val_n'] >= gate['vn'] and out['val_games'] >= gate['vg'] and out['val_roi'] > 0
    h_ok = out['hold_n'] >= gate['vn'] and out['hold_games'] >= gate['vg'] and out['hold_roi'] > 0
    same_dir = (out['val_roi'] or -1) > 0 and (out['hold_roi'] or -1) > 0
    out['status'] = 'SURVIVOR' if (v_ok and h_ok and out['boot_lo'] > 0 and out['oos_roi_slip1'] > 0) else ('LEAD' if same_dir and out['val_n'] > 0 and out['hold_n'] > 0 else 'FAILED_OOS')
    return out

# ---------------------------------------------------------------- simulations for survivors/leads
def fill_fee_sim(fam, sub, key):
    if fam.name != 'K': return {}
    res = {}
    for slip in (0, .01, .02):
        m, pr, co = split_eval(fam, sub, key, ['val', 'hold'], slip=slip); res[f'roi_slip{int(slip*100)}c'] = float(pr.sum() / co.sum()) if len(m) else None
    m, _, _ = split_eval(fam, sub, key, ['val', 'hold']); a = fam.df.ask.values[m]; y = fam.y[m]
    f10 = np.ceil(np.round(0.07 * a * (1 - a) * 1000, 6)) / 1000  # per-contract fee when rounding on a 10-contract order
    res['roi_fee_10lot'] = float((np.where(y == 1, 1 - a, -a) - f10).sum() / (a + f10).sum()) if len(m) else None
    return res

def parlay_sim(fam, sub, key, n_draw=4000):
    if fam.name != 'K': return {}
    m, _, _ = split_eval(fam, sub, key, ['val', 'hold']); return parlay_sim_rows(fam, m, n_draw)

def parlay_sim_rows(fam, m, n_draw=4000):
    df = fam.df.iloc[m]
    out = {}
    for legs in (2, 3, 4):
        for mode in ('cross', 'same'):
            ev = []; hits = []; days = []
            for day, dd in df.groupby('day'):
                groups = [x for _, x in dd.groupby('game')]
                for _ in range(max(1, n_draw // max(1, df.day.nunique()))):
                    if mode == 'cross':
                        if len(groups) < legs: break
                        pick = rng.choice(len(groups), legs, replace=False)
                        rows = [groups[i].iloc[rng.integers(len(groups[i]))] for i in pick]
                    else:
                        big = [x for x in groups if x.player.nunique() >= legs]
                        if not big: break
                        gg = big[rng.integers(len(big))]; pl = rng.choice(gg.player.unique(), legs, replace=False)
                        rows = [gg[gg.player == p].iloc[rng.integers((gg.player == p).sum())] for p in pl]
                    price = float(np.prod([r.ask for r in rows])); hc = rng.uniform(.91, .96); eff = price / hc
                    win = all(r.y == 1 for r in rows); f = 0.07 * eff * (1 - eff)  # unrounded: combos are bought in many-contract lots
                    ev.append((1 - eff - f) if win else (-eff - f)); ev[-1] /= (eff + f); hits.append(win); days.append(day)
            if ev:
                ev = np.array(ev); dl = np.array(days); ud = np.unique(dl)
                bs = [ev[np.isin(dl, rng.choice(ud, len(ud)))].mean() for _ in range(500)]
                out[f'{legs}leg_{mode}'] = dict(draws=len(ev), hit=float(np.mean(hits)), roi=float(ev.mean()),
                                                ci=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))])
    return out

# ---------------------------------------------------------------- main pass
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--workers', type=int, default=2); ap.add_argument('--null-runs', type=int, default=2)
    a = ap.parse_args(); t0 = time.time(); now = datetime.now(PT)
    k, g, splits = load(); fams = [Fam('K', k, k_dims), Fam('G', g, g_dims)]
    fp = (DATA / 'inputs_fingerprint.txt').read_text().strip()
    tabs, enum = [], {}
    for f in fams:
        t, e = discovery(f, a.workers); tabs.append(t); enum[f.name] = e
    T = pd.concat(tabs, ignore_index=True); passed, qv = bh(T.p.values); T['q'] = qv; T['bh'] = passed
    m = len(T); cm = np.sum(1 / np.arange(1, m + 1)); by_pass = int(bh(np.minimum(T.p.values * cm, 1))[0].sum()) if m else 0
    # null simulations (identical pipeline, outcomes block-permuted)
    null = []
    for i in range(a.null_runs):
        ps = []
        for f in fams:
            tt, _ = discovery(f, a.workers, yperm=permuted_profit(f)); ps.append(tt.p.values)
        null.append(int(bh(np.concatenate(ps))[0].sum()))
    fam_by = {f.name: f for f in fams}
    sel = T[T.bh].copy()
    top = T.sort_values('p').head(50); sel = pd.concat([sel, top[~top.index.isin(sel.index)]])
    recs = []
    for idx, r in sel.iterrows():
        f = fam_by[r.family]; s2 = stage2(f, r)
        if not r.bh: s2['status'] = 'TOP50_NOT_BH'
        recs.append(dict(family=r.family, cell=f.decode(tuple(r['sub']), int(r.key)), order=len(r['sub']), disc_n=int(r.n), disc_games=int(r.games),
                         disc_roi=float(r.roi), disc_p=float(r.p), bh_q=float(r.q), sub=json.dumps(list(map(int, r['sub']))), key=int(r.key), **s2))
    R = pd.DataFrame(recs)
    pass_id = now.strftime('%Y%m%dT%H%M'); R.insert(0, 'pass_id', pass_id); R.insert(1, 'prereg_version', PREREG_VERSION); R.insert(2, 'fingerprint', fp)
    sims = {}
    for i, r in R[R.status.isin(['SURVIVOR', 'LEAD'])].sort_values('bh_q').head(15).iterrows():
        f = fam_by[r.family]; sub, key = tuple(json.loads(r['sub'])), int(r.key)
        sims[r.cell] = dict(fill_fee=fill_fee_sim(f, sub, key), parlays=parlay_sim(f, sub, key))
    # descriptive baseline sims (not hypothesis tests): what the current high-confidence pools do as parlays, all OOS days
    kf = fam_by['K']; d = kf.df; oos = np.isin(kf.split, ['val', 'hold'])
    pools = {'model>=.75 & ask>=.75 (v6-style pool)': np.where(oos & (d.model_p >= .75) & (d.ask >= .75))[0],
             'softest rung per player-market & model>=.80': np.where(oos & (d.rung_rank == 0) & (d.model_p >= .80))[0],
             'model>=.90 (raw)': np.where(oos & (d.model_p >= .90))[0]}
    baseline = {}
    for nm, rows in pools.items():
        a_ = d.ask.values[rows]; y_ = kf.y[rows]; pr_ = kf.profit[rows]; co_ = kf.cost[rows]
        baseline[nm] = dict(legs=int(len(rows)), hit=float(y_.mean()), avg_ask=float(a_.mean()), avg_model=float(d.model_p.values[rows].mean()),
                            single_roi=float(pr_.sum() / co_.sum()), single_boot=boot_ci(kf, rows, pr_, co_), parlays=parlay_sim_rows(kf, rows, 3000))
    summary = dict(baseline_sims=baseline, pass_id=pass_id, ts_pt=now.isoformat(timespec='seconds'), prereg_version=PREREG_VERSION, fingerprint=fp,
        k_rows=len(k), k_games=int(k.game.nunique()), g_rows=len(g), g_games=int(g.game.nunique()), splits=splits,
        k_split_rows=k.split.value_counts().to_dict(), g_split_rows=g.split.value_counts().to_dict(),
        enumerated_cells=enum, tested=dict(T.family.value_counts()), m_total=m, bh_pass=int(T.bh.sum()), by_pass=by_pass,
        null_bh=null, survivors=int((R.status == 'SURVIVOR').sum()), leads=int((R.status == 'LEAD').sum()),
        failed_oos=int((R.status == 'FAILED_OOS').sum()), runtime_s=round(time.time() - t0, 1), sims=sims)
    return T, R, summary

if __name__ == '__main__':
    T, R, S = main()
    out = HERE / 'passes' / S['pass_id']; out.mkdir(parents=True, exist_ok=True)
    T.assign(sub=T['sub'].map(lambda s: json.dumps(list(map(int, s))))).to_parquet(out / 'all_tests.parquet', index=False)
    R.to_csv(out / 'stage2.csv', index=False); (out / 'summary.json').write_text(json.dumps(S, indent=1, default=str) + '\n')
    print(json.dumps({k: v for k, v in S.items() if k != 'sims'}, indent=1, default=str))

"""Exp 194 shared library (spec exp194_SPEC_exploratory.md). READ-ONLY on chalk_capture/data. No API calls."""
import os, gzip, json, math, collections
from datetime import datetime
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CC = os.path.join(HERE, 'chalk_capture', 'data'); SEED = 20261204; B = 2000
TRAIN = '2026-12-03'; BACK = '2026-12-02'; TEST_MIN = '2026-12-04'

def gdate(event):
    s = event.split('-')[1][:7]; return datetime.strptime(s, '%y%b%d').strftime('%Y-%m-%d')

def load_legs(cc=CC):
    S = {}
    for l in open(os.path.join(cc, 'settled.jsonl')):
        if l.strip(): r = json.loads(l); S[r['ticker']] = r
    best = {}
    for f in sorted(os.listdir(cc)):
        if not (f.startswith('snap_') and f.endswith('.jsonl.gz')): continue
        with gzip.open(os.path.join(cc, f), 'rt') as fh:
            for l in fh:
                if not l.strip(): continue
                r = json.loads(l)
                if r['ticker'] not in S: continue
                k = (r['ticker'], r['side'])
                if k not in best or abs(r['hours_to_occ'] - 5.0) < abs(best[k]['hours_to_occ'] - 5.0): best[k] = r
    rows = []
    for (t, side), r in best.items():
        if r['ask'] < 0.90: continue
        s = S[t]; v = 1.0 if s['result'] == 'yes' else 0.0 if s['result'] == 'no' else float(s.get('settlement_value_dollars') or 0)
        y = v if side == 'yes' else 1 - v
        gm = r['event'].split('-')[1]
        rows.append(dict(sport=r['sport'], mtype=r['mtype'], ticker=t, event=r['event'], series=t.split('-')[0], side=side, ask=r['ask'], bid=r['bid'], spread=round(r['ask'] - r['bid'], 4),
                         strike=r.get('strike'), title=r.get('title'), gdate=gdate(r['event']), game=r['sport'] + ':' + gm, y=y, binary=s['result'] in ('yes', 'no'), hto=r['hours_to_occ']))
    df = pd.DataFrame(rows)
    df['wide'] = df.spread > 0.05; df['tight'] = df.spread <= 0.02
    return df

def settled_complete_dates(cc=CC):
    """game dates for which EVERY captured ticker is in settled.jsonl (any snapshot, any ask)."""
    S = set(json.loads(l)['ticker'] for l in open(os.path.join(cc, 'settled.jsonl')) if l.strip()); tot = collections.Counter(); un = collections.Counter(); seen = set()
    for f in sorted(os.listdir(cc)):
        if not (f.startswith('snap_') and f.endswith('.jsonl.gz')): continue
        with gzip.open(os.path.join(cc, f), 'rt') as fh:
            for l in fh:
                if not l.strip(): continue
                r = json.loads(l)
                if r['ticker'] in seen: continue
                seen.add(r['ticker']); d = gdate(r['event']); tot[d] += 1
                if r['ticker'] not in S: un[d] += 1
    return {d: dict(tickers=tot[d], unsettled=un[d]) for d in sorted(tot)}

def p_cap(df, c): return np.clip(df.bid.values + c * (df.ask.values - df.bid.values), 0, 1)

def fit_c(df):
    d = (df.ask - df.bid).sum()
    return float(np.clip((df.y - df.bid).sum() / d, 0, 1)) if d > 0 else float('nan')

def _games(df, cols):
    g = df.groupby('game')[cols].sum(); return g.values

def boot_ratio(df, num, den=None, seed=SEED, B=B):
    """mean(num)/n clustered by game: num is a per-leg Series (e.g. y-p). Returns (point, lo, hi)."""
    if len(df) == 0: return (None, None, None)
    t = pd.DataFrame(dict(game=df.game.values, num=np.asarray(num, float), one=1.0)); g = t.groupby('game')[['num', 'one']].sum().values
    pt = g[:, 0].sum() / g[:, 1].sum()
    if len(g) < 2: return (float(pt), None, None)
    rng = np.random.default_rng(seed); ix = rng.integers(0, len(g), size=(B, len(g))); r = g[ix, 0].sum(1) / g[ix, 1].sum(1)
    return (float(pt), float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5)))

def idea56(df):
    if len(df) == 0: return dict(n_legs=0)
    ds = sorted(df.gdate.unique()); return dict(n_legs=int(len(df)), n_games=int(df.game.nunique()), n_days=len(ds), date_min=ds[0], date_max=ds[-1], flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')

def gap(df, p, label=None):
    pt, lo, hi = boot_ratio(df, df.y.values - np.asarray(p))
    o = idea56(df); o.update(mean_p=round(float(np.mean(p)), 4) if len(df) else None, hit=round(float(df.y.mean()), 4) if len(df) else None)
    if pt is not None:
        o.update(gap_pp=round(pt * 100, 2), CI95=[round(lo * 100, 2) if lo is not None else None, round(hi * 100, 2) if hi is not None else None])
        if lo is not None and (hi - lo) * 100 > 12: o['flag'] = (o['flag'] + '; TOO THIN (CI>12pp)')
    return o

def boot_c(df):
    g = df.assign(a=df.y - df.bid, b=df.ask - df.bid).groupby('game')[['a', 'b']].sum().values
    rng = np.random.default_rng(SEED); ix = rng.integers(0, len(g), size=(B, len(g))); r = np.clip(g[ix, 0].sum(1) / g[ix, 1].sum(1), 0, 1)
    return [round(float(np.percentile(r, 2.5)), 4), round(float(np.percentile(r, 97.5)), 4)]

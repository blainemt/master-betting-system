#!/usr/bin/env python3
"""Exp 156: IDEA-213 stale neighbour rung, IDEA-214 mirror of the 2c rise skip (chalk legs whose ask FELL >= 2c). PAPER / OFFLINE, read-only.
Data = exp43_cache (hourly candles S-5h..S-2h, snapshot at S-2h, settlements), same table as Exp 147 angle 3. NBA/NHL player props only (no total ladders in this cache).
Entry price = ask at S-2h (the late snapshot). Rise = ask(S-2h) - ask(last candle <= S-4h) on the leg's own side (NO ask = 1 - yes bid).
Per-leg r = (y - a - 0.07 a (1-a)) x 100 cents per $1 of leg cost. Windows: primary Nov 6-27 (EARLY/LATE = split at the median primary day), barred Nov 28-29 and Nov 30 show-only.
IDEA-213 definitions: MAIN = chalk leg (late ask .85-.99) whose ask rose >= +0.02. NEIGHBOUR = same side, same player/series/game, adjacent strike (+-1 rung among the snapped strikes) that moved < 0.01 in abs value (STALE).
  A = unique stale neighbours of ROSE mains.  B = unique +-1 same-side neighbours of ALL chalk mains (no movement filter; the 'all neighbours' baseline).  C = unique stale neighbours of FLAT mains (|move| < 0.01).
  D = neighbours of ROSE mains that moved >= 0.01 (not stale, control).  Test: A-B >= +2c with game-clustered CI lower > 0 in BOTH halves.
IDEA-214: FELL = chalk legs (late .85-.99) with move <= -0.02; FLAT = |move| < 0.02. Test: FELL-FLAT >= +1.5c with CI lower > 0 in BOTH halves.
Bootstrap: resample games (event) with replacement, B = 2000, seed 156."""
import json, glob, os, collections, datetime as dt, math, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); C43 = os.path.join(H, 'exp43_cache'); B = 2000; rng = np.random.default_rng(156)
snaps = json.load(open(os.path.join(C43, 'snapshots.json')))['snaps']
series_ = collections.defaultdict(list)
for f in glob.glob(os.path.join(C43, 'cb_*.json')):
    for tk, cs in json.load(open(f)).items(): series_[tk].extend(cs)
res = {}
for f in glob.glob(os.path.join(C43, 'mk_*.json')):
    for m in json.load(open(f)): res[m['ticker']] = m
MON = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']
def ev_date(et):
    s = et.split('-')[1][:7]; return dt.date(2000 + int(s[:2]), MON.index(s[2:5]) + 1, int(s[5:7]))
rows = {}   # (ticker, side) -> row
for tk, sn in snaps.items():
    m = res.get(tk)
    if not m or m.get('status') != 'finalized': continue
    T = sn['T']; cs = {c['ts']: c for c in series_.get(tk, [])}
    early = [c for ts, c in cs.items() if ts <= T - 2 * 3600]
    if not early: continue
    e = max(early, key=lambda c: c['ts']); l = sn['c']
    try: eb, ea, lb, la = (float(e['bid']), float(e['ask']), float(l['bid']), float(l['ask']))
    except Exception: continue
    if not (0 < eb <= ea < 1 and 0 < lb <= la < 1): continue
    if m['result'] in ('yes', 'no'): y = 1.0 if m['result'] == 'yes' else 0.0
    elif m.get('settlement_value_dollars') is not None: y = float(m['settlement_value_dollars'])
    else: continue
    p = tk.split('-')
    if len(p) < 4: continue
    try: strike = float(p[3])
    except Exception: continue
    d = ev_date(m['event_ticker']); gm = p[1]
    for side, a_e, a_l, yy in (('yes', ea, la, y), ('no', 1 - eb, 1 - lb, 1 - y)):
        rows[(tk, side)] = dict(tk=tk, day=str(d), gm=gm, side=side, ser=p[0], lad=(p[0], p[1], p[2]), strike=strike, ae=a_e, al=a_l, mv=a_l - a_e, y=yy, r=100 * (yy - a_l - 0.07 * a_l * (1 - a_l)), spread_l=la - lb)
# ladders: sorted strikes per (ladder, side)
lad = collections.defaultdict(list)
for k, r in rows.items(): lad[(r['lad'], r['side'])].append(r)
for k in lad: lad[k].sort(key=lambda r: r['strike'])
nbr = {}
for k, L in lad.items():
    for i, r in enumerate(L):
        nbr[(r['tk'], r['side'])] = [L[j] for j in (i - 1, i + 1) if 0 <= j < len(L)]
ALL = list(rows.values())
PRIM = lambda r: r['day'] <= '2026-11-27'
days_p = sorted({r['day'] for r in ALL if PRIM(r)}); half = days_p[len(days_p) // 2]
def i56(rs):
    ds = sorted({r['day'] for r in rs}); return dict(date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), n_games=len({r['gm'] for r in rs}), n_legs=len(rs), TOO_SHORT=len(ds) < 14)
def cl_stats(rs, key='r'):
    g = collections.defaultdict(lambda: [0.0, 0]); 
    for r in rs: g[r['gm']][0] += r[key]; g[r['gm']][1] += 1
    return g
def boot_diff(X, Yb):
    """game-clustered bootstrap of mean(X) - mean(Y); X, Y lists of rows"""
    gx = cl_stats(X); gy = cl_stats(Yb); games = sorted(set(gx) | set(gy)); G = len(games)
    sx = np.array([gx[g][0] if g in gx else 0.0 for g in games]); nx = np.array([gx[g][1] if g in gx else 0 for g in games], float)
    sy = np.array([gy[g][0] if g in gy else 0.0 for g in games]); ny = np.array([gy[g][1] if g in gy else 0 for g in games], float)
    idx = rng.integers(0, G, (B, G)); a = sx[idx].sum(1) / np.maximum(nx[idx].sum(1), 1); b = sy[idx].sum(1) / np.maximum(ny[idx].sum(1), 1)
    pt = sx.sum() / max(nx.sum(), 1) - sy.sum() / max(ny.sum(), 1)
    return round(float(pt), 3), [round(float(np.percentile(a - b, 2.5)), 3), round(float(np.percentile(a - b, 97.5)), 3)]
def boot_mean(X):
    g = cl_stats(X); games = sorted(g); G = len(games); s = np.array([g[k][0] for k in games]); n = np.array([g[k][1] for k in games], float)
    idx = rng.integers(0, G, (B, G)); m = s[idx].sum(1) / np.maximum(n[idx].sum(1), 1)
    return round(float(s.sum() / n.sum()), 3), [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]
def uniq(rs):
    seen = {}; 
    for r in rs: seen[(r['tk'], r['side'])] = r
    return list(seen.values())
def row_mean(name, rs):
    if len(rs) < 2: return dict(name=name, n=len(rs))
    mu, ci = boot_mean(rs); return dict(name=name, **i56(rs), r_cents=mu, ci=ci, mean_ask=round(float(np.mean([r['al'] for r in rs])), 4), hit=round(float(np.mean([r['y'] for r in rs])), 4))
OUT = collections.OrderedDict(exp=156, source='exp43_cache (same table as Exp 147 angle 3)', B=B, seed=156, half_split_day=half, primary_window='2026-11-06..2026-11-27',
                              universe=i56([r for r in ALL if PRIM(r)]), n_rows_both_sides=len(ALL))
chalk = lambda r: 0.85 <= r['al'] <= 0.99
# ---------------- validation vs Exp 147 angle 3 (ROSE n 1,419 r -5.054; FELL n 1,736 r -2.534; FLAT n 19,561 r -1.683)
P = [r for r in ALL if PRIM(r) and chalk(r)]
ROSE = [r for r in P if r['mv'] >= 0.02]; FELL = [r for r in P if r['mv'] <= -0.02]; FLAT = [r for r in P if abs(r['mv']) < 0.02]
OUT['validation_vs_exp147'] = dict(rose=row_mean('rose', ROSE), fell=row_mean('fell', FELL), flat=row_mean('flat', FLAT), exp147_expected=dict(rose_n=1419, rose_r=-5.054, fell_n=1736, fell_r=-2.534, flat_n=19561, flat_r=-1.683))
# ---------------- IDEA-214
def period_split(rs):
    return {'EARLY': [r for r in rs if r['day'] < half], 'LATE': [r for r in rs if r['day'] >= half]}
I214 = dict(definition='chalk legs (late ask .85-.99), FELL = move <= -0.02, FLAT = |move| < 0.02; diff = r(FELL) - r(FLAT) in cents per $1 leg')
pt, ci = boot_diff(FELL, FLAT); I214['PRIMARY'] = dict(diff_cents=pt, ci=ci, fell=i56(FELL), flat=i56(FLAT))
for per in ('EARLY', 'LATE'):
    f_, l_ = period_split(FELL)[per], period_split(FLAT)[per]; pt, ci = boot_diff(f_, l_); I214[per] = dict(diff_cents=pt, ci=ci, fell=i56(f_), flat=i56(l_))
for nm, days in (('BARRED_show_only', ('2026-11-28', '2026-11-29')), ('NOV30_show_only', ('2026-11-30',))):
    Pb = [r for r in ALL if r['day'] in days and chalk(r)]; f_ = [r for r in Pb if r['mv'] <= -0.02]; l_ = [r for r in Pb if abs(r['mv']) < 0.02]
    I214[nm] = dict(fell_n=len(f_), flat_n=len(l_), diff_cents=round(float(np.mean([r['r'] for r in f_]) - np.mean([r['r'] for r in l_])), 3) if f_ and l_ else None)
I214['fell_vs_rose'] = dict(zip(('diff_cents', 'ci'), boot_diff(FELL, ROSE)))
I214['fell_absolute'] = row_mean('fell', FELL)
I214['PASS'] = bool(I214['PRIMARY']['diff_cents'] >= 1.5 and I214['EARLY']['ci'][0] > 0 and I214['LATE']['ci'][0] > 0)
OUT['IDEA_214'] = I214
# ---------------- IDEA-213
def build(mains):
    out = []
    for m in mains:
        for n in nbr.get((m['tk'], m['side']), []): out.append((m, n))
    return out
chalk_all = [r for r in ALL if chalk(r)]
def groups(window):
    W = [r for r in chalk_all if window(r)]
    mains_rose = [r for r in W if r['mv'] >= 0.02]; mains_flat = [r for r in W if abs(r['mv']) < 0.01]
    Apairs = [(m, n) for m, n in build(mains_rose) if window(n) and abs(n['mv']) < 0.01]
    Dpairs = [(m, n) for m, n in build(mains_rose) if window(n) and abs(n['mv']) >= 0.01]
    Bpairs = [(m, n) for m, n in build(W) if window(n)]
    Cpairs = [(m, n) for m, n in build(mains_flat) if window(n) and abs(n['mv']) < 0.01]
    return dict(A=uniq([n for _, n in Apairs]), B=uniq([n for _, n in Bpairs]), C=uniq([n for _, n in Cpairs]), D=uniq([n for _, n in Dpairs]),
                n_mains_rose=len(mains_rose), n_rose_with_a_neighbour=len({(m['tk'], m['side']) for m, _ in build(mains_rose)}), n_mains_all=len(W))
I213 = dict(definition='see docstring; A = stale +-1 neighbours of ROSE chalk mains; B = all +-1 same-side neighbours of all chalk mains; C = stale neighbours of FLAT mains; D = moving neighbours of ROSE mains')
for nm, win in (('PRIMARY', PRIM), ('EARLY', lambda r: r['day'] <= '2026-11-27' and r['day'] < half), ('LATE', lambda r: r['day'] <= '2026-11-27' and r['day'] >= half),
                ('BARRED_show_only', lambda r: r['day'] in ('2026-11-28', '2026-11-29')), ('NOV30_show_only', lambda r: r['day'] == '2026-11-30')):
    g = groups(win); blk = dict(n_mains_chalk=g['n_mains_all'], n_mains_rose=g['n_mains_rose'], n_rose_mains_with_neighbour=g['n_rose_with_a_neighbour'])
    for k in 'ABCD': blk[k] = row_mean(k, g[k])
    if nm in ('PRIMARY', 'EARLY', 'LATE') and g['A'] and g['B']:
        blk['A_minus_B'] = dict(zip(('diff_cents', 'ci'), boot_diff(g['A'], g['B'])))
        if g['C']: blk['A_minus_C'] = dict(zip(('diff_cents', 'ci'), boot_diff(g['A'], g['C'])))
        if g['D']: blk['A_minus_D'] = dict(zip(('diff_cents', 'ci'), boot_diff(g['A'], g['D'])))
    elif g['A'] and g['B']: blk['A_minus_B'] = dict(diff_cents=round(float(np.mean([r['r'] for r in g['A']]) - np.mean([r['r'] for r in g['B']])), 3), note='show-only, no CI')
    I213[nm] = blk
# split by side and by NBA/NHL for transparency (primary only)
split = {}
for key, f in (('side=yes', lambda r: r['side'] == 'yes'), ('side=no', lambda r: r['side'] == 'no'), ('NBA', lambda r: r['ser'].startswith('KXNBA')), ('NHL', lambda r: r['ser'].startswith('KXNHL'))):
    g = groups(lambda r: PRIM(r) and f(r))
    if g['A'] and g['B']:
        pt, ci = boot_diff(g['A'], g['B']); split[key] = dict(n_A=len(g['A']), n_B=len(g['B']), A_r=row_mean('A', g['A'])['r_cents'], A_minus_B=pt, ci=ci, n_days=i56(g['A'])['n_days'], n_games=i56(g['A'])['n_games'])
I213['primary_splits'] = split
pr = I213['PRIMARY']
I213['PASS'] = bool('A_minus_B' in pr and pr['A_minus_B']['diff_cents'] >= 2.0 and I213['EARLY'].get('A_minus_B', {}).get('ci', [-9])[0] > 0 and I213['LATE'].get('A_minus_B', {}).get('ci', [-9])[0] > 0)
OUT['IDEA_213'] = I213
OUT['m_new_cells'] = dict(IDEA_213='A-B primary + early + late (3) + A-C (3) + A-D (3) + 4 primary splits = 13', IDEA_214='fell-flat primary + early + late (3) + fell-vs-rose (1) = 4')
json.dump(OUT, open(os.path.join(H, 'exp156_idea213_214_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT['validation_vs_exp147'], indent=0)[:900]); print(json.dumps(OUT['IDEA_214'], indent=0)[:1800]); print(json.dumps(OUT['IDEA_213'], indent=0)[:6000])

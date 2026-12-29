#!/usr/bin/env python3
"""Exp 156 V-213a: IDEA-213 stale neighbour rung on NBA 1H TOTAL ladders (strikes of KXNBA1HTOTAL per game). PAPER / OFFLINE; public GET candlesticks only (batch endpoint, cached in exp156_cache/).
Same definitions as exp156_idea213_214.py (see its docstring); ladder = (series, game); strike = ticker segment 2.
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
MON = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']
def ev_date(et):
    s = et.split('-')[1][:7]; return dt.date(2000 + int(s[:2]), MON.index(s[2:5]) + 1, int(s[5:7]))
PER = os.path.join(H, 'leg_selection_grid_data', 'periods'); CACHE = os.path.join(H, 'exp156_cache'); os.makedirs(CACHE, exist_ok=True)
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
import urllib.request, urllib.error, time
snaps = json.load(open(os.path.join(PER, 'snapshots.json')))['snaps']
res = {m['ticker']: m for m in json.load(open(os.path.join(PER, 'mk_KXNBA1HTOTAL.json')))}
tks = sorted(t for t in snaps if t.startswith('KXNBA1HTOTAL-') and res.get(t, {}).get('status') == 'finalized')
print('1H total snapped finalized markets', len(tks), file=sys.stderr)
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            if i >= 3: raise
            time.sleep(2 * (i + 1))
        except Exception:
            if i >= 3: raise
            time.sleep(2 * (i + 1))
    raise RuntimeError('persisted ' + u)
early_c = {}
byT = collections.defaultdict(list)
for t in tks: byT[snaps[t]['T']].append(t)
for T, L in byT.items():
    fp = os.path.join(CACHE, f'cb1h_{T}.json'); a = T - 3 * 3600
    if os.path.exists(fp): got = json.load(open(fp))
    else:
        got = {}
        for i in range(0, len(L), 100):
            d = get(f'{BASE}/markets/candlesticks?market_tickers={",".join(L[i:i + 100])}&start_ts={a}&end_ts={T}&period_interval=60'); time.sleep(0.4)
            for m in d.get('markets', []): got[m['market_ticker']] = m.get('candlesticks') or []
        json.dump(got, open(fp, 'w'))
    early_c.update(got)
def px(c, k):
    v = c.get(k) if isinstance(c, dict) else None
    if isinstance(v, dict): v = v.get('close_dollars') or v.get('close')
    return None if v in (None, '') else float(v)
rows = {}
for tk in tks:
    sn = snaps[tk]; m = res[tk]; T = sn['T']; cs = early_c.get(tk) or []
    cand = []
    for c in cs:
        ts = c.get('end_period_ts') or c.get('ts')
        if ts is not None and ts <= T - 2 * 3600: cand.append((ts, c))
    if not cand: continue
    e = max(cand, key=lambda x: x[0])[1]
    eb, ea = px(e, 'yes_bid'), px(e, 'yes_ask'); l = sn['c']
    try: lb, la = float(l['bid']), float(l['ask'])
    except Exception: continue
    if eb is None or ea is None: continue
    if not (0 < eb <= ea < 1 and 0 < lb <= la < 1): continue
    if m['result'] in ('yes', 'no'): y = 1.0 if m['result'] == 'yes' else 0.0
    elif m.get('settlement_value_dollars') is not None: y = float(m['settlement_value_dollars'])
    else: continue
    p = tk.split('-')
    try: strike = float(p[2])
    except Exception: continue
    d = ev_date(m['event_ticker']); gm = p[1]
    for side, a_e, a_l, yy in (('yes', ea, la, y), ('no', 1 - eb, 1 - lb, 1 - y)):
        rows[(tk, side)] = dict(tk=tk, day=str(d), gm=gm, side=side, ser=p[0], lad=(p[0], p[1]), strike=strike, ae=a_e, al=a_l, mv=a_l - a_e, y=yy, r=100 * (yy - a_l - 0.07 * a_l * (1 - a_l)), spread_l=la - lb)
print('rows', len(rows), file=sys.stderr)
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
OUT = collections.OrderedDict(exp=156, variant='V-213a', source='leg_selection_grid_data/periods snapshots (S-2h) + batch candlesticks for the S-4h anchor', B=B, seed=156, half_split_day=half, primary_window='2026-11-06..2026-11-27', universe=i56([r for r in ALL if PRIM(r)]), n_rows_both_sides=len(ALL))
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
pr = I213['PRIMARY']
I213['PASS'] = bool('A_minus_B' in pr and pr['A_minus_B']['diff_cents'] >= 2.0 and I213['EARLY'].get('A_minus_B', {}).get('ci', [-9])[0] > 0 and I213['LATE'].get('A_minus_B', {}).get('ci', [-9])[0] > 0)
OUT['V_213a'] = I213; OUT.pop('IDEA_213', None)
json.dump(OUT, open(os.path.join(H, 'exp156_v213a_results.json'), 'w'), indent=1, default=str)
print('done')

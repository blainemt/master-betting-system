"""Exp 176 / IDEA-223 FROZEN forward look (exploratory spec exp176_FORWARD_SPEC_small_rungs.md). One official run: Thu Dec 17 2026 7:00 PM PT, window PT nights 2026-12-04..2026-12-17.
Reads data/real_kalshi_combos.jsonl read-only. No network, no orders. Env overrides F176_START / F176_END are for plumbing tests only and mark the output DRY RUN."""
import os, json, re, math, itertools, collections, datetime, importlib.util
import numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; SEED, B = 223, 4000
START = os.environ.get('F176_START', '2026-12-04'); END = os.environ.get('F176_END', '2026-12-17'); OFFICIAL = (START, END) == ('2026-12-04', '2026-12-17')
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
def parse(t):
    p = t.split('-'); ser, game = p[0], p[1]; kind = 'spread' if 'SPREAD' in ser else 'total' if 'TOTAL' in ser else 'ml' if ser.endswith('GAME') else 'prop'
    if kind == 'spread': m = re.match(r'^(.*?)(\d+)$', p[2]); return dict(ser=ser, game=game, kind=kind, subj=m.group(1), line=float(m.group(2)))
    if kind == 'total': return dict(ser=ser, game=game, kind=kind, subj=None, line=float(p[2]))
    if kind == 'ml': return dict(ser=ser, game=game, kind=kind, subj=p[2], line=None)
    return dict(ser=ser, game=game, kind=kind, subj=p[2], line=float(p[3]) if len(p) > 3 and p[3].replace('.', '').isdigit() else None)
def sport(t): return 'NHL' if t.startswith('KXNHL') else 'CBB' if t.startswith('KXNCAAMB') else 'NBA' if t.startswith('KXNBA') else 'OTHER'
def gkey(t, side):
    i = parse(t); return (i['ser'], i['game'], i['subj'], side) if i['kind'] in ('spread', 'total', 'prop') and i['line'] is not None else None
def gdate(g): return datetime.datetime.strptime(g[:7], '%y%b%d').strftime('%Y-%m-%d')
def q(x, p): return float(np.percentile(x, p))
def pat_least1(ps): return 1 - float(np.prod([1 - p for p in ps]))
tk = lambda r: r.get('ticker') or r.get('market_ticker')
ALL = {}
for l in open(f'{R}/data/real_kalshi_combos.jsonl'):
    r = json.loads(l)
    if r.get('legs'): ALL[tk(r)] = r   # latest row per ticket wins (correction rows relabel only)
def night_of(r): return str(r.get('ts_pt') or r.get('placed_at') or '')[:10]
FILLS = []
for k, r in ALL.items():
    nt = night_of(r)
    if not (START <= nt <= END) or not r.get('filled_allin_mult') or not r.get('posted_mult'): continue
    ls = [l for l in r['legs'] if l.get('ticker')]
    if len(ls) < 3: continue
    ts = [l['ticker'] for l in ls]; n = len(ts)
    FILLS.append(dict(key=k, tag=r.get('tag'), night=nt, ts=r.get('ts_pt'), n=n, legs=[(l['ticker'], l['side']) for l in ls], games=sorted({parse(t)['game'] for t in ts}), m=float(r['filled_allin_mult']), P=float(r['posted_mult']),
        s=float(r['stake_allin']), tgt=r.get('target_multiple'), label=r.get('label'), nhl=sum(sport(t) == 'NHL' for t in ts) / n, cbb=sum(sport(t) == 'CBB' for t in ts) / n,
        p_cap=float(np.prod([min(l.get('cal_use') if l.get('cal_use') is not None else 1, v2.ask_of(l)) for l in ls])), p_ask=float(np.prod([v2.ask_of(l) for l in ls])),
        high=('high-payout' in str(r.get('label'))) or float(r['posted_mult']) >= 30))
    FILLS[-1]['R'] = FILLS[-1]['m'] / FILLS[-1]['P']
H = [x for x in FILLS if x['high']]
asks = collections.defaultdict(list); cals = collections.defaultdict(list)
for x in H:
    for l in ALL[x['key']]['legs']:
        if not l.get('ticker'): continue
        a = v2.ask_of(l)
        if a is not None: asks[l['ticker']].append(a)
        if l.get('cal_use') is not None: cals[l['ticker']].append(l['cal_use'])
ASK = {t: float(np.mean(v)) for t, v in asks.items()}; CAL = {t: min(float(np.mean(cals[t])), ASK[t]) for t in ASK if t in cals}
nights = sorted({x['night'] for x in FILLS})
out = dict(DRY_RUN=not OFFICIAL, window=[START, END], seed=SEED, B=B, script='exp176_forward_look.py')
games_all = sorted({g for x in FILLS for g in x['games']}); gd = sorted({gdate(g) for g in games_all if re.match(r'^\d\d[A-Z]{3}\d\d', g)})
out['idea56'] = dict(date_min=gd[0] if gd else None, date_max=gd[-1] if gd else None, n_days_games=len(gd), n_nights_with_fills=len(nights), n_games=len(games_all), n_fills=len(FILLS), n_high_fills=len(H), too_short=len(nights) < 14)
# ---------- regression V-205a refit (window only)
def design(S, ln=False):
    X = []
    for x in S:
        row = [1, x['n'], x['nhl'], x['cbb']]
        if ln: row.append(math.log(x['P']))
        X.append(row)
    return np.array(X, float)
def ols(X, y): b, *_ = np.linalg.lstsq(X, y, rcond=None); return b
reg = {}
if len(FILLS) >= 8:
    y = np.array([x['R'] for x in FILLS]); rng = np.random.default_rng(SEED); idx = rng.integers(0, len(FILLS), (B, len(FILLS)))
    for nm, ln, names in (('M1', False, ['const', 'n_legs', 'share_NHL', 'share_CBB']), ('M2', True, ['const', 'n_legs', 'share_NHL', 'share_CBB', 'ln_posted'])):
        X = design(FILLS, ln); b = ols(X, y); bs = np.array([ols(X[i], y[i]) for i in idx]); resid = y - X @ b
        reg[nm] = dict(coef={n: dict(b=round(float(v), 4), ci=[round(q(bs[:, j], 2.5), 4), round(q(bs[:, j], 97.5), 4)]) for j, (n, v) in enumerate(zip(names, b))}, R2=round(float(1 - resid.var() / y.var()), 3), _b=b.tolist(), _rq=[q(resid, 25), q(resid, 75)])
    reg['n'] = len(FILLS); reg['R_median_all'] = round(float(np.median(y)), 3)
out['v205a_refit'] = {k: ({kk: vv for kk, vv in v.items() if not kk.startswith('_')} if isinstance(v, dict) else v) for k, v in reg.items()}
# ---------- condition A: median R by band, night-clustered bootstrap
def band(S): return [x for x in S if 50 <= x['m'] <= 130]
def med_ci(S, seed):
    if len(S) < 3: return dict(n=len(S))
    by = collections.defaultdict(list)
    for x in S: by[x['night']].append(x['R'])
    ns = sorted(by); rng = np.random.default_rng(seed); meds = []
    for _ in range(B):
        pick = rng.integers(0, len(ns), len(ns)); v = [r for i in pick for r in by[ns[i]]]; meds.append(float(np.median(v)))
    return dict(n=len(S), n_nights=len(ns), median_R=round(float(np.median([x['R'] for x in S])), 3), ci95=[round(q(meds, 2.5), 3), round(q(meds, 97.5), 3)], lo90=round(q(meds, 10), 3))
condA = dict(primary_filled_50_130=med_ci(band(H), SEED), secondary_posted_50_130=med_ci([x for x in H if 50 <= x['P'] <= 130], SEED + 1), secondary_all_fills_filled_50_130=med_ci(band(FILLS), SEED + 2))
a = condA['primary_filled_50_130']
condA['pass_median_ge_075'] = bool(a.get('median_R') is not None and a['median_R'] >= .75)
condA['thin'] = bool(a.get('n', 0) < 30 or a.get('n_nights', 0) < 10)
out['condition_A'] = condA
# ---------- shapes (clamped at max fill observed in window, R_mid)
FMAX = max([x['m'] for x in FILLS], default=1)
b2 = np.array(reg['M2']['_b']) if reg else None; rq = reg['M2']['_rq'] if reg else None
def rhat(Pp, n, sh, which=1):
    v = b2[0] + b2[1] * n + b2[2] * sh['NHL'] + b2[3] * sh['CBB'] + b2[4] * math.log(Pp)
    return float(np.clip(v + (0 if which == 1 else rq[0] if which == 0 else rq[1]), .05, 1.0))
def pool_of(night):
    S = [x for x in H if x['night'] == night]; legs = {}
    for x in S:
        for t, sd in x['legs']:
            if t in ASK and t in CAL: legs[(t, sd)] = dict(t=t, side=sd, ask=ASK[t], cal=CAL[t], game=parse(t)['game'], grp=gkey(t, sd), sp=sport(t))
    return S, legs
def build_ticket(games, pool, Pp):
    cand = sorted([l for l in pool.values() if l['game'] in games], key=lambda l: (math.log(l['cal']) / math.log(l['ask']) if l['ask'] < .9999 else 9, l['ask']))
    used_g = collections.Counter(); grps = set(); chosen = []; cap = 0.0
    for l in cand:
        if cap >= math.log(Pp): break
        if used_g[l['game']] >= 2 or (l['grp'] is not None and l['grp'][:1] + l['grp'][2:] in grps): continue
        chosen.append(l); used_g[l['game']] += 1; cap += -math.log(l['ask'])
        if l['grp'] is not None: grps.add(l['grp'][:1] + l['grp'][2:])
    return chosen, cap >= math.log(Pp) - 1e-9
def shares_of(ch):
    n = len(ch); return {k: sum(l['sp'] == k for l in ch) / n for k in ('NHL', 'CBB', 'NBA')}
def solve_ticket(games, pool, M, which):
    best = None
    for Pp in np.unique(np.round(np.geomspace(max(M, 2), 6000, 60), 1)):
        ch, ok = build_ticket(games, pool, Pp)
        if not ch: continue
        pa = float(np.prod([l['ask'] for l in ch])); post = 1 / pa; r = rhat(post, len(ch), shares_of(ch), which); fill = min(post * r, FMAX); r = fill / post
        cand = dict(ch=ch, ok=ok, post=post, r=r, fill=fill, Pp=float(Pp))
        if ok and fill >= M: return cand | dict(reachable=True)
        if best is None or (ok and fill > best['fill']): best = cand
    return (best | dict(reachable=False)) if best else None
def build_shape(night, targets, which):
    S, pool = pool_of(night); gs = sorted({l['game'] for l in pool.values()}); k = len(targets)
    cap = {g: sum(-math.log(l['ask']) for l in pool.values() if l['game'] == g) for g in gs}; need = [math.log(M / .6 + 1) for M in targets]
    asg = [[] for _ in range(k)]; load = [0.0] * k
    for g in sorted(gs, key=lambda g: -cap[g]):
        j = int(np.argmin([load[i] / need[i] for i in range(k)])); asg[j].append(g); load[j] += cap[g]
    tks = [solve_ticket(set(asg[i]), pool, targets[i], which) for i in range(k)]
    return None if any(t is None for t in tks) else [t | dict(M=targets[i]) for i, t in enumerate(tks)]
def shape_stats(tks, stake):
    s = stake / len(tks); o = {}
    for nm in ('cal', 'ask'):
        ps = [float(np.prod([l[nm] for l in t['ch']])) for t in tks]; ms = [t['r'] / float(np.prod([l['ask'] for l in t['ch']])) for t in tks]
        ep = sum(p * m * s for p, m in zip(ps, ms)); o[nm] = dict(P_ge1=round(pat_least1(ps), 5), expected_burn=round(stake - ep, 2), EV_per_dollar=round(ep / stake, 4))
    o['n_unreachable'] = sum(not t['reachable'] for t in tks); o['tickets'] = [dict(M=t['M'], n_legs=len(t['ch']), fill=round(t['fill'], 1), r_hat=round(t['r'], 3)) for t in tks]
    return o
SHAPES = {'S_three': (50, 80, 130), 'S_big': (750, 1000), 'S_mid': (30, 130), 'S_one': (1000,)}
night_rows = {}
for nt in nights:
    S, pool = pool_of(nt); ng = len({l['game'] for l in pool.values()})
    row = dict(n_high_fills=len(S), pool_legs=len(pool), pool_games=ng, stake=round(sum(x['s'] for x in S), 2))
    valid = len(S) >= 3 and len(pool) >= 100 and ng >= 10 and reg != {}
    if not valid: row['valid'] = False; row['reason'] = 'TOO FEW FILLS/POOL (needs >=3 high fills, >=100 pool legs, >=10 pool games)'; night_rows[nt] = row; continue
    stake = sum(x['s'] for x in S); sh = {}
    for nm, tg in SHAPES.items():
        t = build_shape(nt, tg, 1); sh[nm] = shape_stats(t, stake) if t else None
    if sh['S_three'] is None or sh['S_big'] is None: row['valid'] = False; row['reason'] = 'shape not buildable'; night_rows[nt] = row; continue
    row['valid'] = True; row['shapes'] = sh
    row['EV_ratio_three_over_big'] = {m: round(sh['S_three'][m]['EV_per_dollar'] / sh['S_big'][m]['EV_per_dollar'], 3) for m in ('cal', 'ask')}
    row['night_pass_ge_1.25_both'] = all(v >= 1.25 for v in row['EV_ratio_three_over_big'].values())
    row['EV_ratio_mid_over_big_descriptive'] = {m: round(sh['S_mid'][m]['EV_per_dollar'] / sh['S_big'][m]['EV_per_dollar'], 3) for m in ('cal', 'ask')}
    night_rows[nt] = row
vn = [n for n, r in night_rows.items() if r.get('valid')]
condB = dict(n_valid_nights=len(vn), n_pass_nights=sum(night_rows[n]['night_pass_ge_1.25_both'] for n in vn), valid_nights=vn, invalid_nights={n: r.get('reason') for n, r in night_rows.items() if not r.get('valid')}, FMAX=FMAX)
condB['pass_ge_10_of_14'] = bool(len(vn) >= 14 and sum(night_rows[n]['night_pass_ge_1.25_both'] for n in vn[:14]) >= 10)
out['condition_B'] = condB; out['nights'] = night_rows
nd = len(nights)
if len(vn) < 14: verdict = 'TOO SHORT: fewer than 14 valid PT nights; no pass/fail call (deferred look rule in the spec applies)'
elif condA['thin']: verdict = 'TOO THIN on condition A (n < 30 fills in the 50-130x band or < 10 nights): no pass/fail call'
else: verdict = 'PASS' if (condA['pass_median_ge_075'] and condB['pass_ge_10_of_14']) else 'FAIL (condition A %s, condition B %s)' % ('met' if condA['pass_median_ge_075'] else 'not met', 'met' if condB['pass_ge_10_of_14'] else 'not met')
out['verdict'] = ('DRY RUN (plumbing only, not official): ' if not OFFICIAL else '') + verdict
fn = f'{SD}/exp176_forward_look_results.json' if OFFICIAL else f'{SD}/exp176_forward_look_DRYRUN_{START}_{END}.json'
json.dump(out, open(fn, 'w'), indent=1, default=str)
print(json.dumps(dict(verdict=out['verdict'], idea56=out['idea56'], condA=condA, condB=condB), indent=1, default=str)); print('wrote', fn)

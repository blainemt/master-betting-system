#!/usr/bin/env python3
"""Strategy Lab Exp 8 (IDEA-29): price-band hit-minus-ask, PAPER ONLY. No shrink applied, builder untouched.
U1 = real ticket legs (research/strategy_lab/real_legs_graded.json), unique date+ticker+side with hit and ask (model-picked legs).
U2 = paper-trial leg_grades (all listed legs graded each day, NBA/NHL/NFL, ask 0.05-0.90), unique date+ticker+side, voids dropped.
Bands half-open: [.50,.70) [.70,.85) [.85,1]. CIs: game-clustered and night-clustered bootstrap of mean(hit-ask)."""
import json, gzip, glob, os, random, collections, statistics
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
BANDS = [('.50-.70', .50, .70), ('.70-.85', .70, .85), ('.85+', .85, 1.0001)]
def band(a):
    for n, lo, hi in BANDS:
        if lo <= a < hi: return n
def game(t): return t.split('-')[1] if '-' in t else t

def u1():
    R = {}
    for r in json.load(open(os.path.join(SL, 'real_legs_graded.json'))):
        if r.get('hit') is None or r.get('ask') is None: continue
        k = (r['date'], r['ticker'], r['side'])
        if k in R: continue
        R[k] = dict(date=r['date'], ticker=r['ticker'], side=r['side'], ask=float(r['ask']), hit=int(r['hit']), sport=r.get('sport'), game=game(r['ticker']))
    return list(R.values())

def u2():
    R = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*/leg_grades*.json.gz'))):
        d = os.path.basename(os.path.dirname(f))
        for l in json.load(gzip.open(f)):
            if l.get('grade') not in ('win', 'loss') or l.get('ask') is None: continue
            k = (d, l['ticker'], l['side'])
            R.setdefault(k, dict(date=d, ticker=l['ticker'], side=l['side'], ask=float(l['ask']), hit=int(l['grade'] == 'win'), sport=l.get('league'), game=game(l['ticker'])))
    return list(R.values())

def boot(rows, key, B=2000, seed=11):
    G = collections.defaultdict(list)
    for r in rows: G[r[key]].append(r['hit'] - r['ask'])
    ks = list(G); rng = random.Random(seed); out = []
    if len(ks) < 2: return None
    for _ in range(B):
        s = n = 0
        for k in (rng.choice(ks) for _ in ks): s += sum(G[k]); n += len(G[k])
        out.append(s / n)
    out.sort(); return [round(out[int(.025 * B)], 4), round(out[int(.975 * B)], 4)]

def cell(rows):
    if not rows: return dict(n=0)
    n = len(rows); h = sum(r['hit'] for r in rows) / n; a = sum(r['ask'] for r in rows) / n
    return dict(n=n, hit=round(h, 4), ask=round(a, 4), diff=round(h - a, 4), binom_se=round((h * (1 - h) / n) ** .5, 4),
                n_games=len({(r['date'], r['game']) for r in rows}), n_nights=len({r['date'] for r in rows}),
                ci_game=boot([dict(r, gk=(r['date'], r['game'])) for r in rows], 'gk'), ci_night=boot(rows, 'date'))

def table(rows, by_sport=True):
    out = {}
    sports = ['ALL'] + (sorted({r['sport'] for r in rows}) if by_sport else [])
    for sp in sports:
        for side in ('yes', 'no'):
            for bn, _, _ in BANDS:
                sub = [r for r in rows if (sp == 'ALL' or r['sport'] == sp) and r['side'] == side and band(r['ask']) == bn]
                if sub: out[f'{sp}|{side}|{bn}'] = cell(sub)
    return out

U1, U2 = u1(), u2()
res = dict(paper_only=True, idea='IDEA-29', exp='Exp 8', n_U1=len(U1), n_U2=len(U2),
           U1_dates=[min(r['date'] for r in U1), max(r['date'] for r in U1)], U2_dates=[min(r['date'] for r in U2), max(r['date'] for r in U2)])
res['U1_by_sport_side_band'] = table(U1)
res['U2_by_sport_side_band'] = table(U2)
# chrono splits on U1 (and U2) pooled ALL sports
for name, cut in (('cutA_le_11-20', '2026-11-20'), ('cutB_le_11-24', '2026-11-24')):
    for uname, U in (('U1', U1), ('U2', U2)):
        a = [r for r in U if r['date'] <= cut]; b = [r for r in U if r['date'] > cut]
        res[f'chrono_{uname}_{name}'] = dict(early=table(a, False), late=table(b, False))
# U2 context: wider ask range for YES/NO pooled
ctx = {}
for side in ('yes', 'no'):
    for lo, hi in ((.05, .3), (.3, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .85), (.85, .91)):
        sub = [r for r in U2 if r['side'] == side and lo <= r['ask'] < hi]
        c = cell(sub); c.pop('ci_night', None); ctx[f'{side}|{lo}-{hi}'] = c
res['U2_fine_bins_all_sports'] = ctx
# drop-<70c contrast: (hit-ask | .50<=ask<.70) minus (hit-ask | ask>=.70), game-clustered bootstrap
def contrast(rows, B=2000, seed=3):
    G = collections.defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        if r['ask'] < .5: continue
        g = G[(r['date'], r['game'])]; i = 0 if r['ask'] < .7 else 2
        g[i] += r['hit'] - r['ask']; g[i + 1] += 1
    ks = list(G); rng = random.Random(seed)
    def stat(sample):
        a = sum(G[k][0] for k in sample); na = sum(G[k][1] for k in sample); b = sum(G[k][2] for k in sample); nb = sum(G[k][3] for k in sample)
        return (a / na - b / nb) if na and nb else None
    pt = stat(ks); bs = sorted(x for x in (stat([rng.choice(ks) for _ in ks]) for _ in range(B)) if x is not None)
    return dict(n_low=sum(G[k][1] for k in ks), n_high=sum(G[k][3] for k in ks), diff_low_minus_high=round(pt, 4), ci_game=[round(bs[int(.025 * len(bs))], 4), round(bs[int(.975 * len(bs))], 4)])
res['drop_rule_contrast'] = {}
for uname, U in (('U1', U1), ('U2', U2)):
    for side in ('yes', 'no', 'both'):
        sub = [r for r in U if side == 'both' or r['side'] == side]
        res['drop_rule_contrast'][f'{uname}|{side}'] = contrast(sub)
    for sp in sorted({r['sport'] for r in U}):
        sub = [r for r in U if r['sport'] == sp]
        if sum(1 for r in sub if .5 <= r['ask'] < .7) >= 20: res['drop_rule_contrast'][f'{uname}|{sp}|both'] = contrast(sub)
print(json.dumps(res['drop_rule_contrast'], indent=0))
json.dump(res, open(os.path.join(SL, 'exp8_idea29_results.json'), 'w'), indent=1)
def show(d, keys=None):
    for k, v in d.items():
        if keys and not any(x in k for x in keys): continue
        print(f"{k:22s} n={v['n']:5d} hit={v.get('hit')} ask={v.get('ask')} diff={v.get('diff'):+.4f} gameCI={v.get('ci_game')} nightCI={v.get('ci_night')} games={v.get('n_games')} nights={v.get('n_nights')}")
print('n_U1', len(U1), 'n_U2', len(U2), res['U1_dates'], res['U2_dates'])
print('--- U1'); show(res['U1_by_sport_side_band'])
print('--- U2'); show(res['U2_by_sport_side_band'])
for k in [k for k in res if k.startswith('chrono')]:
    print('---', k); print(' early'); show(res[k]['early']); print(' late'); show(res[k]['late'])
print('--- U2 fine'); show(ctx)

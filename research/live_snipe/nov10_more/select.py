#!/usr/bin/env python3
"""Pick 100x and 150x tickets that maximize naive joint hit chance at or above target payout."""
import json, math, sys, itertools
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint

sys.dont_write_bytecode = True
sys.path.insert(0, '/workspace/master-betting')
from models.sport_priors.team_scores import score_samples

art = json.load(open('/workspace/master-betting/research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'))
F = json.load(open('game_forecasts.json'))
R = [r for r in json.load(open('scored.json')) if r['eligible']]

EXISTING_50X = {
    'KXNHLPTS-26NOV10MINMTL-MINJERIKSSONEK14-1',
    'KXNHLPTS-26NOV10FLACBJ-FLASJONES3-1',
    'KXNBASPREAD-26NOV10MILNYK-NYK14',
    'KXNHLPTS-26NOV10DETSTL-DETADEBRINCAT93-1',
    'KXNBATEAMTOTAL-26NOV10BOSPHI-BOS103',
    'KXNBATEAMTOTAL-26NOV10LACPHX-LAC110',
    'KXNHLPTS-26NOV10NSHLA-LAALAFERRIERE14-1',
    'KXNBATEAMTOTAL-26NOV10ORLSAC-SAC108',
}

FEE_K = 0.07  # Kalshi taker fee ≈ 0.07 * C * P * (1-P)

def allin_mult(yes_price):
    if yes_price <= 0:
        return 0.0
    return 1.0 / (yes_price * (1.0 + FEE_K * (1.0 - yes_price)))

def posted_needed(target_allin):
    # invert allin_mult; for small P, P ≈ 1/(target * 1.07)
    lo, hi = 1e-6, 0.5
    for _ in range(60):
        mid = (lo + hi) / 2
        if allin_mult(mid) >= target_allin:
            lo = mid
        else:
            hi = mid
    return lo  # max yes-price (prod ask) that still yields target all-in

# Game-line indicators for same-game correlation
S = {}
def ind(r):
    mk = r['sport'] + ':' + r['event_id']
    if mk not in F:
        return None
    if mk not in S:
        S[mk] = score_samples([F[mk]['home_mean'], F[mk]['away_mean']], art[r['sport']])
    s = S[mk]
    h, a = r['game'].split(' @ ')[1], r['game'].split(' @ ')[0]
    L = r['line'] or 0
    m = r['market']
    if m == 'TOTAL':
        return s.sum(1) > L
    if m == 'TEAM_TOTAL':
        return s[:, 0 if r['team'] == h else 1] > L
    if m == 'ML':
        d = s[:, 0] - s[:, 1]
        if r['team'] == a:
            d = -d
        return d > 0
    if m == 'SPREAD':
        d = s[:, 0] - s[:, 1]
        if r['team'] == a:
            d = -d
        return d > L
    return None

V = [ind(r) for r in R]
n = len(R)
bad = []
pairinfo = {}

def same_market_family(a, b):
    return a['market'] == b['market']

def banned_pair(i, j):
    a, b = R[i], R[j]
    if a['event_id'] != b['event_id']:
        return False
    # never two rungs/sides of the same GAME market in one game (two totals, two spreads, ...)
    if a['kind'] == 'GAME' and b['kind'] == 'GAME' and same_market_family(a, b):
        return True
    # never two props for the same player
    if a['kind'] == 'PROP' and b['kind'] == 'PROP':
        if (a.get('player') or '') == (b.get('player') or ''):
            return True
        return False
    # prop + that player's team total, ML, or spread (depends on same team script)
    if a['kind'] != b['kind']:
        prop, game = (a, b) if a['kind'] == 'PROP' else (b, a)
        if game['market'] in ('TEAM_TOTAL', 'ML', 'SPREAD') and game.get('team') == prop.get('team'):
            return True
        return False
    # two GAME legs: allow only if different markets, not contradictory, |phi|<=0.20
    if a['kind'] == 'GAME' and b['kind'] == 'GAME':
        vi, vj = V[i], V[j]
        if vi is None or vj is None:
            return True
        # contradictory or nearly so
        both = float(np.mean(vi & vj))
        if both < 0.05:
            return True
        c = np.corrcoef(vi.astype(float), vj.astype(float))[0, 1]
        if not np.isfinite(c):
            return True
        pairinfo[(min(i, j), max(i, j))] = float(c)
        if abs(c) > 0.20:
            return True
        return False
    return False

for i, j in itertools.combinations(range(n), 2):
    if R[i]['event_id'] != R[j]['event_id']:
        continue
    if banned_pair(i, j):
        bad.append((i, j))
    elif R[i]['kind'] == 'GAME' and R[j]['kind'] == 'GAME':
        pairinfo.setdefault((i, j), pairinfo.get((min(i, j), max(i, j))))

games = sorted({r['event_id'] for r in R})
logp = np.array([math.log(max(r['p'], 1e-9)) for r in R])
logprice = np.array([math.log(max(r['price'], 1e-9)) for r in R])

def solve(max_prod_ask, maxper=2, exclude_exact=None, min_joint=0.0):
    """Maximize joint p (equiv. maximize sum log p) s.t. prod(price)<=max_prod_ask, <=maxper/game, pair bans."""
    c = -logp
    A = []
    lo = []
    hi = []
    # payout floor: sum log price <= log(max_prod_ask)
    A.append(logprice.tolist())
    lo.append(-np.inf)
    hi.append(math.log(max_prod_ask))
    for g in games:
        A.append([1 if r['event_id'] == g else 0 for r in R])
        lo.append(0)
        hi.append(maxper)
    for i, j in bad:
        row = [0] * n
        row[i] = row[j] = 1
        A.append(row)
        lo.append(0)
        hi.append(1)
    # optional joint floor: sum log p >= log(min_joint)
    if min_joint > 0:
        A.append((-logp).tolist())
        lo.append(-np.inf)
        hi.append(-math.log(min_joint))
    cons = LinearConstraint(np.array(A, dtype=float), np.array(lo, dtype=float), np.array(hi, dtype=float))
    res = milp(c, constraints=cons, integrality=np.ones(n), bounds=Bounds(0, 1),
               options={'time_limit': 60})
    if res.x is None or not np.isfinite(res.fun):
        return None
    sel = [i for i in range(n) if res.x[i] > 0.5]
    if not sel:
        return None
    tickers = {R[i]['ticker'] for i in sel}
    if exclude_exact and tickers == exclude_exact:
        return None
    return sel

def pack(sel):
    pa = math.prod(R[i]['price'] for i in sel)
    pm = math.prod(R[i]['p'] for i in sel)
    am = allin_mult(pa)
    ev = pm * am  # model EV per $1 stake if fill is at posted and independence holds
    legs = []
    for i in sorted(sel, key=lambda i: R[i]['tip_pt']):
        pr = [round(pairinfo.get((min(i, j), max(i, j)), 0), 3)
              for j in sel if j != i and R[j]['event_id'] == R[i]['event_id']]
        L = dict(R[i])
        L.pop('rej', None)
        L.pop('forecast', None)
        L['player'] = L.get('player') or L['team']
        L['same_game_corr'] = pr
        legs.append(L)
    return dict(
        prod_ask=pa,
        posted_mult=1 / pa,
        allin_mult_at_posted=am,
        model_joint_naive=pm,
        implied_by_allin=1 / am if am else None,
        ev_model_allin=ev,
        n_legs=len(sel),
        legs=legs,
        tickers=[R[i]['ticker'] for i in sel],
    )

def best_available_multiple():
    """Max all-in multiple feasible under the same pairing rules (ignore hit-chance)."""
    # minimize prod price = maximize payout
    c = logprice
    A, lo, hi = [], [], []
    for g in games:
        A.append([1 if r['event_id'] == g else 0 for r in R])
        lo.append(0); hi.append(2)
    for i, j in bad:
        row = [0] * n; row[i] = row[j] = 1
        A.append(row); lo.append(0); hi.append(1)
    # at least 2 legs (Kalshi size_min)
    A.append([1] * n); lo.append(2); hi.append(n)
    cons = LinearConstraint(np.array(A, dtype=float), np.array(lo, dtype=float), np.array(hi, dtype=float))
    res = milp(c, constraints=cons, integrality=np.ones(n), bounds=Bounds(0, 1),
               options={'time_limit': 60})
    if res.x is None:
        return None
    sel = [i for i in range(n) if res.x[i] > 0.5]
    return pack(sel) if sel else None

def describe(tag, d):
    print(f"== {tag} posted {d['posted_mult']:.1f}x all-in-at-posted {d['allin_mult_at_posted']:.1f}x "
          f"legs {d['n_legs']} model-joint {d['model_joint_naive']:.4f} "
          f"implied {d['implied_by_allin']:.4f} EV {d['ev_model_allin']:.3f}")
    beats = d['model_joint_naive'] > (d['implied_by_allin'] or 1)
    print('   model joint', 'BEATS' if beats else 'DOES NOT BEAT', '1/all-in multiple')
    for L in d['legs']:
        print('  ', L['tip_pt'][11:16], L['game'], '|', L['leg'], L['price'], round(L['p'], 3),
              'edge', round(L['p'] - L['price'], 3), 'corr', L.get('same_game_corr'))

out = {}
best_any = best_available_multiple()
if best_any:
    print('BEST AVAILABLE all-in-at-posted', round(best_any['allin_mult_at_posted'], 1),
          'posted', round(best_any['posted_mult'], 1), 'legs', best_any['n_legs'],
          'joint', round(best_any['model_joint_naive'], 4))
    out['best_available'] = {k: best_any[k] for k in best_any if k != 'legs'}
    out['best_available']['n_legs'] = best_any['n_legs']
    out['best_available']['tickers'] = best_any['tickers']

for tag, target in (('B100', 100.0), ('C150', 150.0)):
    max_p = posted_needed(target)
    print(f'\n--- target {tag} {target}x all-in; need prod_ask <= {max_p:.6f} (posted >= {1/max_p:.1f}x) ---')
    sel = solve(max_p, exclude_exact=EXISTING_50X)
    if sel is None:
        print(tag, 'INFEASIBLE at target')
        out[tag] = dict(status='INFEASIBLE', target_allin=target, max_prod_ask=max_p,
                        posted_needed=1 / max_p,
                        best_available_allin=(best_any or {}).get('allin_mult_at_posted'))
        continue
    d = pack(sel)
    # If we accidentally matched the 50x set (solve returned none in that case already)
    describe(tag, d)
    d['status'] = 'OK'
    d['target_allin'] = target
    d['joint_beats_implied'] = d['model_joint_naive'] > d['implied_by_allin']
    out[tag] = d

json.dump(out, open('selection.json', 'w'), indent=1)
# also write chosen files in the format place_ab expects
for tag in ('B100', 'C150'):
    d = out.get(tag)
    if d and d.get('status') == 'OK':
        json.dump(dict(prod_ask=d['prod_ask'], model_joint_naive=d['model_joint_naive'], legs=d['legs']),
                  open(f'chosen_{tag}.json', 'w'), indent=1)
        print('wrote', f'chosen_{tag}.json')

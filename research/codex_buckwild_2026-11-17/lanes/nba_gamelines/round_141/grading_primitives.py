"""Offline, synthetic-only grading primitives for R139.

No file, database, network or CLI input. Existing protocol seals real outcomes;
these functions do not grant permission to access or grade them. Calibration is
forecast minus hit as specified by R139. All predictions are frozen inputs.
"""
import math
import random
from collections import defaultdict

SLOTS = ('-0.08_YES', '-0.08_NO', '+0.08_YES', '+0.08_NO')


def fee(price):
    if not 0 < price < 1:
        raise ValueError('price must be strictly between zero and one')
    return 0.07 * price * (1 - price)


def loss(p, y):
    if not 0 < p < 1 or y not in (0, 1):
        raise ValueError('invalid probability or binary outcome')
    return -(y * math.log(p) + (1-y) * math.log1p(-p))


def validate(rows, settlements):
    """Require one settlement per distinct ticker; block incomplete cohorts.

    Values are synthetic 'yes', 'no', 'void', or 'unknown'. A void does not
    become a loss; unknown blocks *all* metrics rather than selecting finals.
    """
    tickers = [r['ticker'] for r in rows]
    if len(tickers) != len(set(tickers)):
        raise ValueError('duplicate ticker')
    if set(tickers) != set(settlements):
        raise ValueError('settlement manifest mismatch')
    if any(v not in ('yes', 'no', 'void', 'unknown') for v in settlements.values()):
        raise ValueError('invalid settlement')
    if 'unknown' in settlements.values():
        raise ValueError('cohort incomplete')
    for r in rows:
        if not r['game'] or not 0 < r['mid'] < 1:
            raise ValueError('invalid game or midpoint')
        if set(r['scenarios']) != set(SLOTS):
            raise ValueError('scenario family mismatch')
        for k, s in r['scenarios'].items():
            p, ask = s['p'], s['ask']
            if not (0 < p < 1 and 0 < ask < 1):
                raise ValueError('invalid forecast or ask')
            if k.endswith('_YES') and ask < r['mid']:
                raise ValueError('YES ask below midpoint')
    return sum(v == 'void' for v in settlements.values())


def adjusted(pvals):
    """Four planned cells, untestable cells assigned p=1; BH and BY."""
    if set(pvals) != set(SLOTS):
        raise ValueError('need all four planned slots')
    ordered = sorted((1.0 if v is None else float(v), k) for k, v in pvals.items())
    if any(not 0 <= p <= 1 for p, _ in ordered):
        raise ValueError('invalid p-value')
    m = len(ordered)
    harm = sum(1/i for i in range(1, m+1))
    output = {}
    bh = by = 1.0
    for i in range(m, 0, -1):
        p, k = ordered[i-1]
        bh = min(bh, p*m/i)
        by = min(by, p*m*harm/i)
        output[k] = {'bh': bh, 'by': by}
    return output


def score(rows, settlements, slot, draws=10000, seed=139):
    """Score a complete supplied cohort; one game is never inferential data.

    The caller must independently authenticate identity, full-game contract rules,
    binary settlement, quotes, size, time and permission. These checks cannot do so.
    Game-average proper scores match R139; ROI pools selected contract costs.
    """
    voids = validate(rows, settlements)
    if slot not in SLOTS or draws < 1:
        raise ValueError('invalid slot or draw count')
    groups = defaultdict(list)
    for r in rows:
        settlement = settlements[r['ticker']]
        if settlement == 'void':
            continue
        yes = int(settlement == 'yes')
        y = yes if slot.endswith('_YES') else 1-yes
        s = r['scenarios'][slot]
        p, ask = s['p'], s['ask']
        m = r['mid'] if slot.endswith('_YES') else 1-r['mid']
        chosen = p > ask + fee(ask)
        z = ask + 0.01
        groups[r['game']].append(dict(y=y, p=p, mid=m, ask=ask,
            gain=loss(m,y)-loss(p,y), ask_gain=loss(ask,y)-loss(p,y),
            brier_gain=(m-y)**2-(p-y)**2,
            ask_brier_gain=(ask-y)**2-(p-y)**2,
            chosen=chosen, profit=y-ask-fee(ask), cost=ask+fee(ask),
            stress_profit=(y-z-fee(z)) if z < 1 else None,
            stress_cost=(z+fee(z)) if z < 1 else None))
    games = list(groups.values())
    result = {'voids': voids, 'settled_rungs': sum(map(len,games)), 'games':len(games),
              'slot':slot, 'gain_ci95':None, 'p_two_sided':None,
              'roi_ci95':None, 'stress_roi_ci95':None}
    if not games:
        return result
    def game_mean(g, key):
        return sum(v[key] for v in g)/len(g)
    def overall(gs, key):
        return sum(game_mean(g,key) for g in gs)/len(gs)
    def roi(gs, stress=False):
        chosen = [v for g in gs for v in g if v['chosen'] and (not stress or v['stress_cost'] is not None)]
        if not chosen: return None
        pk, ck = ('stress_profit','stress_cost') if stress else ('profit','cost')
        return sum(v[pk] for v in chosen)/sum(v[ck] for v in chosen)
    for key in ('gain','ask_gain','brier_gain','ask_brier_gain','p','y'):
        result[key] = overall(games,key)
    result['calibration_forecast_minus_hit'] = result['p']-result['y']
    result['selected'] = sum(v['chosen'] for g in games for v in g)
    result['stress_invalid'] = sum(v['chosen'] and v['stress_cost'] is None for g in games for v in g)
    result['roi'], result['stress_roi'] = roi(games), roi(games,True)
    if len(games)<2:
        return result
    rng = random.Random(seed)
    gains, rois, stresses = [], [], []
    for _ in range(draws):
        sample = [games[rng.randrange(len(games))] for _ in games]
        gains.append(overall(sample,'gain'))
        rois.append(roi(sample)); stresses.append(roi(sample,True))
    def interval(xs):
        # Undefined replicates signal insufficient selected-game support.
        if any(x is None for x in xs): return None
        xs.sort()
        return [xs[int(.025*(len(xs)-1))], xs[int(.975*(len(xs)-1))]]
    result['gain_ci95'], result['roi_ci95'], result['stress_roi_ci95'] = interval(gains), interval(rois), interval(stresses)
    observed = abs(result['gain'])
    extreme=0
    for _ in range(draws):
        t=sum(game_mean(g,'gain')*(1 if rng.getrandbits(1) else -1) for g in games)/len(games)
        extreme += abs(t) >= observed-1e-15
    result['p_two_sided']=(extreme+1)/(draws+1)
    return result

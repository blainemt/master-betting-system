"""Pure rules for the Dec 10 GB "fun" ladder placer (Bugs BUG-032/033/034). No network, no orders, no file writes.

Used by the patched build.py / place.py (research/bugs/gb_ladder_*.patch). Importing this module changes nothing.

  fee_ok(leg)                  raw model p - side ask must be STRICTLY > 0.07*ask*(1-ask) (same screen as dec10_hp guards)
  build_rung(C, tgt, used)     fewest-legs rung from fee-passing legs ONLY; if they cannot reach tgt*1.08 the rung is
                               SKIPPED (status 'skipped_pool_exhausted'), never padded with negative-edge legs
  order_budget_problems(...)   one order per ticket and at most MAX_ALLIN ($1.10) all-in summed over orders
  realized_model_floor(legs)   MODEL_FLOOR env if set, else min(model p) with source 'realized_min'
  receipt_problems(rec) / assert_receipt_complete(rec)
"""
import os, sys, math, collections

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'dec10_hp'),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

MAX_ALLIN = 1.10          # standing order: $1 tickets; 1.05 RFQ target + rounding/fee slack
MAX_ORDERS = 1
OVERSHOOT = 1.08          # old build.py: stop when posted multiple >= target * 1.08


def _fee(ask):
    return 0.07 * float(ask) * (1 - float(ask))


def leg_p(leg):
    """Model p of a ladder leg ('pre' in fw_pool rows, 'model_p' in jsonl/receipt rows)."""
    for k in ('p_cal', 'pre', 'model_p', 'cal_p', 'p_adj'):
        v = leg.get(k)
        if v is not None:
            return float(v)
    return None


def leg_ask(leg):
    v = leg.get('ask', leg.get('side_ask'))
    return None if v is None else float(v)


def edge(leg):
    p, a = leg_p(leg), leg_ask(leg)
    return None if p is None or a is None else p - a


def fee_ok(leg):
    """True only if raw p - ask > taker fee per contract (the dec10_hp screen). Missing p or ask -> False."""
    e = edge(leg)
    return e is not None and e > _fee(leg_ask(leg)) + 1e-12


def build_rung(C, tgt, used, caps=range(6, 14), overshoot=OVERSHOOT, per_player=True, pad_negative=False):
    """Fewest-legs rung (highest ask first among positive-edge legs; same ordering key as the old build.py minus the
    negative-edge fallback). Returns dict(status, legs, posted, cap, n_fee_fail). status is 'ok',
    'skipped_pool_exhausted', or (only with pad_negative=True, an explicit owner override) 'padded_negative_edge'.
    `used` is a set of leg tickers already on earlier rungs (mutated only by the caller)."""
    pl = lambda c: c['t'].rsplit('-', 2)[1]

    def attempt(pool, key):
        sel, prod, cap = [], 1.0, None
        for cap in caps:
            sel, prod = [], 1.0
            pg, pls = collections.Counter(), set()
            for c in sorted(pool, key=key):
                if c['t'] in used or pg[c['game']] >= cap or (per_player and pl(c) in pls):
                    continue
                sel.append(c); pg[c['game']] += 1; pls.add(pl(c)); prod /= leg_ask(c)
                if prod >= tgt * overshoot:
                    break
            if prod >= tgt * overshoot:
                break
        return sel, prod, cap

    good = [c for c in C if fee_ok(c)]
    sel, prod, cap = attempt(good, lambda c: (-leg_ask(c), -(leg_p(c) - leg_ask(c))))
    if prod >= tgt * overshoot:
        return dict(status='ok', legs=sel, posted=prod, cap=cap, target=tgt, n_fee_fail=0)
    if pad_negative:   # legacy ordering: fee-passing legs first, then the least-negative edges. Loudly labelled.
        sel, prod, cap = attempt(C, lambda c: (not fee_ok(c), -leg_ask(c), -(leg_p(c) - leg_ask(c))))
        if prod >= tgt * overshoot:
            return dict(status='padded_negative_edge', legs=sel, posted=prod, cap=cap, target=tgt,
                        n_fee_fail=sum(not fee_ok(c) for c in sel))
    return dict(status='skipped_pool_exhausted', legs=[], posted=prod, cap=cap, target=tgt, n_fee_fail=0,
                reason='only %d fee-passing legs reach %.1fx of %.1fx needed' % (len(sel), prod, tgt * overshoot))


def order_budget_problems(fills, max_allin=MAX_ALLIN, max_orders=MAX_ORDERS):
    """fills: Kalshi fill dicts for ONE ticket (count_fp, yes_price_dollars, fee_cost, order_id).
    Returns a list of problems; empty means within one order and the all-in budget."""
    orders = collections.OrderedDict()
    for z in fills or []:
        o = orders.setdefault(z['order_id'], dict(cost=0.0, fee=0.0, n=0.0))
        o['cost'] += float(z['count_fp']) * float(z['yes_price_dollars'])
        o['fee'] += float(z.get('fee_cost') or 0)
        o['n'] += float(z['count_fp'])
    allin = sum(o['cost'] + o['fee'] for o in orders.values())
    out = []
    if len(orders) > max_orders:
        out.append('%d orders on one ticket (max %d)' % (len(orders), max_orders))
    if allin > max_allin + 1e-9:
        out.append('all-in $%.4f across orders exceeds $%.2f' % (allin, max_allin))
    return out


def order_summary(fills):
    """Every order and its fills, for the receipt."""
    orders = collections.OrderedDict()
    for z in fills or []:
        o = orders.setdefault(z['order_id'], dict(order_id=z['order_id'], contracts=0.0, cost=0.0, fee=0.0, first_fill_ts=None, fills=[]))
        o['contracts'] += float(z['count_fp'])
        o['cost'] += float(z['count_fp']) * float(z['yes_price_dollars'])
        o['fee'] += float(z.get('fee_cost') or 0)
        ts = z.get('created_time') or z.get('ts')
        if ts and (o['first_fill_ts'] is None or ts < o['first_fill_ts']):
            o['first_fill_ts'] = ts
        o['fills'].append(z)
    L = []
    for o in orders.values():
        o['allin'] = round(o['cost'] + o['fee'], 6)
        L.append(o)
    return dict(n_orders=len(L), order_ids=[o['order_id'] for o in L], total_contracts=round(sum(o['contracts'] for o in L), 2),
                total_allin=round(sum(o['allin'] for o in L), 6), orders=L)


def realized_model_floor(legs, env=None):
    """(floor, source). MODEL_FLOOR env wins ('env'); else the lowest model p on the ticket ('realized_min');
    (None, 'none') only if no leg has a model p."""
    env = os.environ if env is None else env
    v = env.get('MODEL_FLOOR')
    try:
        if v not in (None, ''):
            return float(v), 'env'
    except ValueError:
        pass
    ps = [leg_p(l) for l in legs or [] if leg_p(l) is not None]
    return (min(ps), 'realized_min') if ps else (None, 'none')


def finalize_floor(rec, env=None):
    """Fill rec['model_floor'] / rec['model_floor_source'] if missing. Never overwrites an existing non-None floor."""
    if rec.get('model_floor') is None:
        f, s = realized_model_floor(rec.get('legs'), env)
        rec['model_floor'], rec['model_floor_source'] = f, s
    else:
        rec.setdefault('model_floor_source', 'env')
    return rec


def receipt_problems(rec):
    out = []
    legs = rec.get('legs') or []
    has_model = any(leg_p(l) is not None for l in legs)
    if has_model and rec.get('model_floor') is None:
        out.append('model_floor is None')
    if not rec.get('order_ids') and not rec.get('order_id'):
        out.append('no order id')
    if rec.get('n_orders') not in (None, len(rec.get('order_ids') or [])) and rec.get('order_ids'):
        out.append('n_orders != len(order_ids)')
    for k in ('side_ask', 'target_multiple', 'slate_date'):
        if rec.get(k) is None and k != 'side_ask':
            out.append('%s missing' % k)
    return out


def assert_receipt_complete(rec):
    p = receipt_problems(rec)
    assert not p, 'receipt incomplete: ' + '; '.join(p)
    return rec


def jsonl_legs(legs, slate_iso='2026-12-10'):
    """ladder leg rows -> the leg schema of data/real_kalshi_combos.jsonl (side_ask, model_p, model_source, ...)."""
    out = []
    for l in legs:
        out.append(dict(ticker=l['t'], leg=l.get('sub'), game=l.get('game'), market=l.get('ser'), side=l['side'],
                        side_ask=l.get('ask'), side_bid=l.get('bid'), model_p=l.get('pre'), p_cal=l.get('p_cal'),
                        model_source=l.get('src'), sport=l.get('lg'), tip=l.get('start_iso')))
    return out

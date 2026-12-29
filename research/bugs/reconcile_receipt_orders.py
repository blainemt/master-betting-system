#!/usr/bin/env python3
"""Reconcile a placer receipt against Kalshi's fills for its combo ticker (read-only GET /portfolio/fills).

Receipts written by single-shot placers list only the order the placer accepted. Any other order on the same combo
(placed from the Kalshi app, another script, a retry) is missing from the receipt and from the risk numbers.
This writes a NEW sidecar next to the receipt, <receipt stem>_orders.json (never overwrites the receipt, never overwrites an
existing sidecar unless --force), listing every order and fill and flagging orders the receipt does not list.

usage: reconcile_receipt_orders.py data/real_bets/dec10_GB250_receipt.json [...] [--force] [--stdout]
Exit 0 if every receipt lists all its orders and one order / <= $1.10 all-in; exit 2 otherwise (sidecars still written).
"""
import sys, os, json, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'research', 'live_snipe'))
sys.path.insert(0, os.path.join(ROOT, 'research', 'live_snipe', 'dec10_gb_fun'))
import ladder_rules as LR

P = '/trade-api/v2'


def fetch_fills(mve, req=None):
    if req is None:
        import kq
        req = kq.req
    out, cur = [], None
    for _ in range(10):
        s, f = req('GET', P + '/portfolio/fills?ticker=%s&limit=100' % mve + ('&cursor=%s' % cur if cur else ''))
        if s != 200:
            raise RuntimeError('fills GET %s: %s' % (s, str(f)[:200]))
        out += [z for z in f.get('fills') or [] if z.get('market_ticker') == mve]
        cur = f.get('cursor')
        if not cur:
            break
    return out


def reconcile(receipt, fills):
    summ = LR.order_summary(fills)
    listed = set()
    if receipt.get('order_id'):
        listed.add(receipt['order_id'])
    for z in receipt.get('fills') or []:
        listed.add(z.get('order_id'))
    unlisted = [o['order_id'] for o in summ['orders'] if o['order_id'] not in listed]
    problems = LR.order_budget_problems(fills)
    if unlisted:
        problems.append('%d order(s) not listed on the receipt' % len(unlisted))
    return dict(tag=receipt.get('tag'), mve=receipt.get('mve'), receipt_order_id=receipt.get('order_id'),
                receipt_allin=receipt.get('allin', receipt.get('stake_allin')), receipt_contracts=receipt.get('contracts'),
                unlisted_order_ids=unlisted, problems=problems, **summ)


def main(argv):
    force = '--force' in argv
    to_stdout = '--stdout' in argv
    paths = [a for a in argv if not a.startswith('--')]
    bad = 0
    for p in paths:
        rec = json.load(open(p))
        out = os.path.splitext(p)[0] + '_orders.json'
        r = reconcile(rec, fetch_fills(rec['mve']))
        r['source'] = 'GET /portfolio/fills?ticker=<mve> (read-only)'
        r['generated_ts'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
        bad += bool(r['problems'])
        print(rec.get('tag'), 'orders', r['n_orders'], 'all-in $%.4f' % r['total_allin'], 'unlisted', len(r['unlisted_order_ids']), r['problems'])
        if to_stdout:
            continue
        if os.path.exists(out) and not force:
            print('  sidecar exists, not overwritten:', out); continue
        json.dump(r, open(out, 'w'), indent=1, default=str)
        print('  wrote', out)
    return 2 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

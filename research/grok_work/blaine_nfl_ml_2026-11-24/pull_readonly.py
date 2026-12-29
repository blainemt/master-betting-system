"""Read-only Kalshi portfolio pull. GET only. Never place/cancel. Never print credentials."""
import json, sys, time
from pathlib import Path

OUT = Path('/workspace/master-betting/research/grok_work/blaine_nfl_ml_2026-11-24/raw')
OUT.mkdir(parents=True, exist_ok=True)

# Load kenv's req() without printing secrets. Env vars are already present.
sys.path.insert(0, '/workspace/master-betting/research/bankroll_scaling/runs/2026-11-22')
from kenv import req

GET_ONLY = {'GET'}

def get(path, retries=5):
    last = None
    for i in range(retries):
        status, body = req('GET', path)
        last = (status, body)
        if status == 200:
            return body
        if status in (429, 500, 502, 503, 504):
            time.sleep(min(8, 1.5 * (i + 1)))
            continue
        raise RuntimeError(f'GET {path} -> {status} keys={list(body)[:8] if isinstance(body, dict) else type(body)}')
    raise RuntimeError(f'GET {path} failed after retries: {last[0]}')

def paginate(path, list_key, limit=200, extra=''):
    items, cursor, pages = [], '', 0
    while True:
        q = f'{path}?limit={limit}{extra}'
        if cursor:
            q += f'&cursor={cursor}'
        body = get(q)
        chunk = body.get(list_key) or []
        items.extend(chunk)
        cursor = body.get('cursor') or ''
        pages += 1
        print(f'  {path} page {pages}: +{len(chunk)} total={len(items)} cursor={bool(cursor)}', flush=True)
        if not cursor or not chunk:
            break
        if pages > 200:
            raise RuntimeError(f'too many pages for {path}')
        time.sleep(0.08)
    return items, pages

def main():
    bal = get('/trade-api/v2/portfolio/balance')
    # Do not dump full raw if it contains account identifiers we shouldn't need;
    # keep numeric balances only in a slim file, plus full for analysis.
    (OUT / 'balance.json').write_text(json.dumps(bal, indent=1))
    print('balance keys', sorted(bal.keys()) if isinstance(bal, dict) else type(bal), flush=True)

    fills, fp = paginate('/trade-api/v2/portfolio/fills', 'fills')
    (OUT / 'fills.json').write_text(json.dumps(fills, indent=1))
    print('fills', len(fills), flush=True)

    settlements, sp = paginate('/trade-api/v2/portfolio/settlements', 'settlements')
    (OUT / 'settlements.json').write_text(json.dumps(settlements, indent=1))
    print('settlements', len(settlements), flush=True)

    # Orders: try with and without status if needed
    orders = []
    for extra in ('', '&status=resting', '&status=canceled', '&status=executed'):
        # first unfiltered
        pass
    try:
        orders, op = paginate('/trade-api/v2/portfolio/orders', 'orders')
    except RuntimeError as e:
        print('orders default failed:', e, flush=True)
        orders, op = [], 0
        for status in ('resting', 'pending', 'canceled', 'executed'):
            try:
                chunk, _ = paginate('/trade-api/v2/portfolio/orders', 'orders', extra=f'&status={status}')
                orders.extend(chunk)
                print('orders status', status, len(chunk), flush=True)
            except RuntimeError as e2:
                print('orders status', status, 'failed', e2, flush=True)
    (OUT / 'orders.json').write_text(json.dumps(orders, indent=1))
    print('orders', len(orders), flush=True)

    # Positions — may need count_filter
    positions = {}
    for extra, name in (('', 'all'), ('&count_filter=position', 'position')):
        try:
            items, _ = paginate('/trade-api/v2/portfolio/positions', 'market_positions', extra=extra)
            positions[name] = items
            print('positions', name, len(items), flush=True)
        except RuntimeError as e:
            print('positions', name, 'failed', e, flush=True)
            # maybe the list key is different; try dumping one call
            try:
                body = get(f'/trade-api/v2/portfolio/positions?limit=200{extra}')
                (OUT / f'positions_raw_{name}.json').write_text(json.dumps(body, indent=1))
                print('positions raw keys', list(body)[:20], flush=True)
            except Exception as e2:
                print('positions raw failed', type(e2).__name__, flush=True)
    (OUT / 'positions.json').write_text(json.dumps(positions, indent=1))

    meta = dict(
        n_fills=len(fills),
        n_settlements=len(settlements),
        n_orders=len(orders),
        n_positions={k: len(v) for k, v in positions.items()},
        fill_time_min=min((f.get('created_time') or '') for f in fills) if fills else None,
        fill_time_max=max((f.get('created_time') or '') for f in fills) if fills else None,
    )
    (OUT / 'pull_meta.json').write_text(json.dumps(meta, indent=1))
    print('DONE', json.dumps(meta), flush=True)

if __name__ == '__main__':
    main()

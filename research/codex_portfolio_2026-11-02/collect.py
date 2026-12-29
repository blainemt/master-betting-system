#!/usr/bin/env python3
"""Read protected receipts; GET market settlements through the existing auth helper.

Never import/execute place_live.py: it contains real order actions. Only the
credential initialization and req definition before `import sys` in /tmp/kq.py
are loaded, as place_live.py does. The wrapper below permits market GETs only.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import quote, urlencode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def first(d, keys):
    return next((d[k] for k in keys if d.get(k) is not None), None)


def fraction(x):
    if x is None:
        return None
    x = float(x)
    return x / 100 if x > 1 else x


def normalize(row, path, top, i):
    ticker = first(row, ['ticker', 'kalshi_ticker', 'market_ticker'])
    if not ticker:
        raise ValueError(f'Missing ticker: {path}:{i}')
    side = row.get('side', 'yes').lower()
    if side not in ('yes', 'no'):
        raise ValueError(f'Unknown side {side}')
    pkey = next((k for k in ['calibrated', 'cal', 'honest', 'q', 'model', 'model_live',
                              'blend', 'shrunk', 'hit_prob', 'p', 'est', 'live_est',
                              'est_yes'] if row.get(k) is not None), None)
    p = fraction(row[pkey]) if pkey else None
    if pkey == 'est_yes' and side == 'no':
        p = 1 - p
    pricekey = next((k for k in ['ask_now', 'entry_ask', 'ask_at_build', 'ask',
                                'yes_ask', 'price'] if row.get(k) is not None), None)
    # Historical NO rows store the selected-side ask in ask/yes_ask; do not flip.
    price = fraction(row[pricekey]) if pricekey else None
    event_code = ticker.split('-')[1]
    match = re.match(r'\d{2}[A-Z]{3}\d{2}(.*)', event_code)
    game = match.group(1) if match else event_code
    league = next((s.lower() for s in ('NBA', 'NHL', 'NFL', 'CFB', 'MLB')
                   if ticker.startswith('KX' + s)), 'other')
    source_date = re.search(r'\d{4}-\d{2}-\d{2}', path.name).group()
    live = bool(first(row, ['live', 'in_game', 'placed_in_game']) or
                top.get('in_game') or top.get('in_game_legs') or
                'live' in path.stem or re.search(r'bet[4-8]|combo[23]_', path.stem))
    team = row.get('team')
    game_line = any(token in ticker.split('-')[0] for token in ('GAME', 'SPREAD', 'TOTAL'))
    if not team and not game_line and len(ticker.split('-')) > 2:
        participant_code = ticker.split('-')[2]
        splits = [part for i in range(1, len(game)) for part in (game[:i], game[i:])
                  if 2 <= len(part) <= 3 and participant_code.startswith(part)]
        team = max(splits, key=len) if splits else None
    # Timestamp sentinel 2099 in live files is never treated as a real start time.
    return dict(ticker=ticker, side=side, key=ticker + ':' + side,
                source=str(path.relative_to(ROOT)), index=i, source_date=source_date,
                mode='live' if live else 'pregame', game=game, league=league,
                event=row.get('event', row.get('event_ticker', ticker.rsplit('-', 1)[0])),
                player=first(row, ['player', 'who']), team=team,
                description=first(row, ['leg', 'desc', 'strike']),
                series=ticker.split('-')[0], model_p=p, model_field=pkey,
                ask=price, ask_field=pricekey, start_utc=row.get('start_utc'))


def records():
    """Existing local ledger supplies fill metadata only, never outcome labels."""
    out = []
    p = ROOT / 'data/real_kalshi_combos.jsonl'
    if p.exists():
        for line in p.read_text().splitlines():
            if line.strip():
                out.append(json.loads(line))
    return out


def identify_market(d):
    v = first(d, ['market_ticker', 'market', 'ticker'])
    return v if isinstance(v, str) and v.startswith('KXMVE') else None


def load_tickets():
    ledger = records()
    by_id = {str(first(r, ['id', 'tag'])): r for r in ledger}
    by_file = {str(r.get('legs_file')): r for r in ledger if r.get('legs_file')}
    tickets = []
    log_path = ROOT / 'data/live_snipe/combos_2026-11-02_k3.jsonl'
    quote_log = [json.loads(s) for s in log_path.read_text().splitlines() if s.strip()]
    for path in sorted((ROOT / 'data/real_bets').glob('kalshi*_legs.json')):
        data = json.loads(path.read_text())
        top = data if isinstance(data, dict) else {}
        legs = data['legs'] if isinstance(data, dict) else data
        receipt_path = path.with_name(path.name.replace('_legs.json', '_receipt.json'))
        receipt = json.loads(receipt_path.read_text()) if receipt_path.exists() else {}
        receipt = receipt.get('receipt', receipt)
        market = identify_market(receipt) or identify_market(top)
        # Old files have an id; historical ledger has the same id and actual fill.
        old = by_file.get(str(path.relative_to(ROOT)),
                          by_id.get(str(first(top, ['id', 'tag'])), {}))
        if not market:
            # Match exact source filename / leg ticker-side set, not a fuzzy name.
            target = {(first(l, ['ticker', 'kalshi_ticker', 'market_ticker']), l.get('side', 'yes')) for l in legs}
            matches = []
            for r in ledger:
                rr = r.get('legs', [])
                if rr and {(first(l, ['ticker', 'kalshi_ticker', 'market_ticker']), l.get('side', 'yes')) for l in rr} == target:
                    matches.append(r)
            if len(matches) == 1:
                old = matches[0]
            market = identify_market(old)
        fill = {**old, **top, **receipt}
        if market and market.count('-') == 1:
            matches = {r['market']: r for r in quote_log
                       if isinstance(r.get('market'), str) and r['market'].startswith(market + '-')}
            if len(matches) == 1:
                market, log = next(iter(matches.items()))
                if fill.get('yes_price') is None:
                    fill['yes_price'] = log.get('yes')
        cost = first(fill, ['cost', 'cost_dollars'])
        fee = first(fill, ['fees', 'fee', 'fee_cost'])
        stake = first(fill, ['stake', 'total_cost'])
        count = first(fill, ['contracts', 'max_payout'])
        price = first(fill, ['yes_price', 'yes_price_dollars', 'price'])
        if stake is None and cost is not None:
            stake = float(cost) + float(fee or 0)
        if price is None and cost is not None and count:
            price = float(cost) / float(count)
        norm = [normalize(l, path, top, i) for i, l in enumerate(legs)]
        tickets.append(dict(id=path.stem.removesuffix('_legs'), source=str(path.relative_to(ROOT)),
                            source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            date=norm[0]['source_date'], mode=norm[0]['mode'], market=market,
                            placed_at=first(fill, ['placed_at', 'fill_ts_utc', 'executed_ts']),
                            stake=float(stake) if stake is not None else None,
                            fees=float(fee) if fee is not None else None,
                            cost=float(cost) if cost is not None else None,
                            contracts=float(count) if count is not None else None,
                            yes_price=float(price) if price is not None else None,
                            prod_ask=fill.get('prod_ask'), legs=norm))
    return tickets


def get_client():
    namespace = {}
    helper = Path('/tmp/kq.py')
    code = helper.read_text().split('import sys')[0]
    exec(compile(code, str(helper), 'exec'), namespace)
    original = namespace['req']

    def get(path):
        if not (path.startswith('/trade-api/v2/markets') or
                path.startswith('/trade-api/v2/historical/markets')):
            raise ValueError('Only market reads permitted')
        for i in range(5):
            try:
                status, body = original('GET', path)
                if status != 429 and status < 500:
                    return status, body
            except Exception:
                if i == 4:
                    raise
            time.sleep(1 + i)
        raise RuntimeError('Market GET retries exhausted')
    return get


def collect(refresh=False):
    tickets = load_tickets()
    path = HERE / 'market_results.json'
    cache = json.loads(path.read_text()) if path.exists() else dict(markets={}, requests=[])
    needed = sorted({l['ticker'] for t in tickets for l in t['legs']} |
                    {t['market'] for t in tickets if t['market']})
    needed = [t for t in needed if refresh or t not in cache['markets']]
    get = get_client() if needed else None
    for i in range(0, len(needed), 50):
        chunk = needed[i:i+50]
        path = '/trade-api/v2/markets?' + urlencode(dict(tickers=','.join(chunk), limit=100))
        now = datetime.now(timezone.utc).isoformat()
        status, body = get(path)
        cache['requests'].append(dict(at=now, path=path, status=status,
                                      returned=len(body.get('markets', []))))
        if status != 200:
            raise RuntimeError(f'Market batch failed: {status}')
        for m in body.get('markets', []):
            cache['markets'][m['ticker']] = dict(fetched_at=now, endpoint='markets', market=m)
        save(HERE / 'market_results.json', cache)
        print(f'markets {min(i+50, len(needed))}/{len(needed)}', flush=True)
    missing = sorted(set(needed) - set(cache['markets']))
    for ticker in missing:
        for endpoint in ['markets', 'historical/markets']:
            path = f'/trade-api/v2/{endpoint}/{quote(ticker)}'
            now = datetime.now(timezone.utc).isoformat()
            status, body = get(path)
            cache['requests'].append(dict(at=now, path=path, status=status))
            if status == 200 and body.get('market'):
                cache['markets'][ticker] = dict(fetched_at=now, endpoint=endpoint, market=body['market'])
                break
        save(HERE / 'market_results.json', cache)
    for t in tickets:
        for l in t['legs']:
            market = cache['markets'].get(l['ticker'], {}).get('market', {})
            result = market.get('result')
            value = market.get('settlement_value_dollars')
            binary = result in ('yes', 'no') and (value is None or float(value) in (0., 1.))
            l.update(api_result=result, api_status=market.get('status'),
                     settlement_ts=market.get('settlement_ts'),
                     yes_settlement_value=float(value) if value is not None else None,
                     y=int(result == l['side']) if binary else None)
            if binary and value is not None and int(result == 'yes') != int(float(value)):
                raise ValueError(f'Conflicting settlement fields: {l["ticker"]}')
            # Kalshi participant ids permit duplicate player/nested rung guards.
            custom = market.get('custom_strike', {})
            l['participant'] = next((str(v) for k, v in custom.items() if k.endswith('_player')), None)
        m = cache['markets'].get(t['market'], {}).get('market', {})
        t['combo_result'] = m.get('result')
        t['combo_value'] = fraction(m.get('settlement_value_dollars'))
        selected = {(x['market_ticker'], x['side']) for x in m.get('mve_selected_legs', [])}
        original = {(l['ticker'], l['side']) for l in t['legs']}
        t['combo_legs_match'] = selected == original if selected else None
        t['combo_leg_count'] = len(selected)
    save(HERE / 'tickets.json', tickets)
    all_legs = [l for t in tickets for l in t['legs']]
    print(json.dumps(dict(tickets=len(tickets), occurrences=len(all_legs), unique=len({l['key'] for l in all_legs}),
                          results=dict(Counter(str(l['y']) for l in all_legs)),
                          api_results=dict(Counter(str(l['api_result']) for l in all_legs)),
                          fills=sum(t['yes_price'] is not None for t in tickets)), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true')
    collect(parser.parse_args().refresh)

"""Read-only: fetch market metadata + MVE legs for every ticker in the portfolio pull."""
import json, sys, time
from pathlib import Path

RAW = Path('/workspace/master-betting/research/grok_work/blaine_nfl_ml_2026-11-24/raw')
sys.path.insert(0, '/workspace/master-betting/research/bankroll_scaling/runs/2026-11-22')
from kenv import req

KEEP = [
    'ticker','event_ticker','title','yes_sub_title','no_sub_title','status','result',
    'market_type','mve_collection_ticker','mve_selected_legs','close_time','open_time',
    'expiration_time','settlement_ts','yes_ask_dollars','yes_bid_dollars','last_price_dollars',
    'rules_primary','rules_secondary','custom_strike','floor_strike','cap_strike',
    'created_time','volume_fp','event_title'
]

def get(path, retries=5):
    for i in range(retries):
        status, body = req('GET', path)
        if status == 200:
            return body
        if status in (429, 500, 502, 503, 504):
            time.sleep(min(8, 1.5*(i+1)))
            continue
        return {'_http': status, '_error_keys': list(body)[:8] if isinstance(body, dict) else str(type(body))}
    return {'_http': 'retries_exhausted', 'path': path}

def slim(market):
    if not isinstance(market, dict):
        return market
    out = {k: market.get(k) for k in KEEP if k in market or k in ('ticker','mve_selected_legs','title','result','status')}
    # always keep legs
    out['mve_selected_legs'] = market.get('mve_selected_legs')
    return out

def main():
    fills = json.loads((RAW/'fills.json').read_text())
    setts = json.loads((RAW/'settlements.json').read_text())
    orders = json.loads((RAW/'orders.json').read_text())
    tickers = []
    seen = set()
    for src in (fills, setts, orders):
        for row in src:
            t = row.get('ticker') or row.get('market_ticker')
            if t and t not in seen:
                seen.add(t); tickers.append(t)
    print('tickers', len(tickers), flush=True)
    out_path = RAW/'markets.json'
    markets = {}
    if out_path.exists():
        markets = json.loads(out_path.read_text())
    for i, t in enumerate(tickers):
        if t in markets and isinstance(markets[t], dict) and markets[t].get('ticker') == t and '_http' not in markets[t]:
            continue
        body = get('/trade-api/v2/markets/' + t)
        if 'market' in body:
            markets[t] = slim(body['market'])
        else:
            markets[t] = body
        if i % 20 == 0 or i == len(tickers)-1:
            out_path.write_text(json.dumps(markets, indent=1))
            print(f'  {i+1}/{len(tickers)} saved, legs={(markets[t] or {}).get("mve_selected_legs") and len(markets[t]["mve_selected_legs"] or [])}', flush=True)
        time.sleep(0.06)
    out_path.write_text(json.dumps(markets, indent=1))

    # collect unique leg tickers
    leg_ts = []
    seenl = set()
    for m in markets.values():
        for leg in (m.get('mve_selected_legs') or []) if isinstance(m, dict) else []:
            lt = leg.get('market_ticker')
            if lt and lt not in seenl:
                seenl.add(lt); leg_ts.append((lt, leg))
    print('unique legs', len(leg_ts), flush=True)
    legs = {}
    legs_path = RAW/'leg_markets.json'
    if legs_path.exists():
        legs = json.loads(legs_path.read_text())
    for i, (lt, meta) in enumerate(leg_ts):
        if lt in legs and isinstance(legs[lt], dict) and legs[lt].get('ticker') == lt and '_http' not in legs[lt]:
            continue
        body = get('/trade-api/v2/markets/' + lt)
        if 'market' in body:
            legs[lt] = slim(body['market'])
        else:
            legs[lt] = {**meta, **(body if isinstance(body, dict) else {'_raw': body})}
        if i % 25 == 0 or i == len(leg_ts)-1:
            legs_path.write_text(json.dumps(legs, indent=1))
            print(f'  legs {i+1}/{len(leg_ts)}', flush=True)
        time.sleep(0.05)
    legs_path.write_text(json.dumps(legs, indent=1))
    print('DONE markets', len(markets), 'legs', len(legs), flush=True)

if __name__ == '__main__':
    main()

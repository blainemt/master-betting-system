"""CLA-040 read-only: summarize placed combo ticket JSON files (derived receipts). Opens no database.
Usage: python3 q01_ticket_dump.py <mode> <file> [<file> ...]
  mode = head : top-level scalar keys + leg summary table
  mode = legs : one line per leg
"""
import json
import math
import sys
import collections

ROOT = '/workspace/master-betting'
mode = sys.argv[1]
SECRET_HINT = ('key', 'secret', 'token', 'signature', 'auth', 'password')


def series_of(t):
    return (t or '').split('-')[0]


for f in sys.argv[2:]:
    p = f if f.startswith('/') else f'{ROOT}/{f}'
    d = json.load(open(p))
    print('=' * 100)
    print(f)
    if mode == 'head':
        for k, v in d.items():
            if any(s in k.lower() for s in SECRET_HINT):
                continue
            if isinstance(v, (list, dict)):
                print(f'  {k}: <{type(v).__name__} len={len(v)}>', (list(v.keys())[:25] if isinstance(v, dict) else ''))
            else:
                s = str(v)
                print(f'  {k}: {s[:300]}')
    legs = d.get('legs') or []
    if not legs:
        continue
    asks = [float(l.get('side_ask') or l.get('ask') or 0) for l in legs]
    bids = [float(l.get('yes_bid') or 0) for l in legs]
    prod_ask = math.prod(a for a in asks if a > 0)
    prod_mid = math.prod((a + b) / 2 for a, b in zip(asks, bids) if a > 0 and b > 0)
    print(f'  n_legs={len(legs)} prod_ask={prod_ask:.6g} (1/prod={1/prod_ask:.1f}x) prod_mid={prod_mid:.6g} '
          f'mean_ask={sum(asks)/len(asks):.4f} min_ask={min(asks):.2f} max_ask={max(asks):.2f}')
    by_series = collections.Counter(series_of(l.get('ticker')) for l in legs)
    by_game = collections.Counter((l.get('sport'), l.get('game')) for l in legs)
    by_player = collections.Counter(l.get('player') for l in legs)
    by_side = collections.Counter(l.get('side') for l in legs)
    print('  sides:', dict(by_side))
    print('  series:', dict(by_series))
    print('  games:', {f'{k[0]}:{k[1]}': v for k, v in by_game.most_common()})
    multi = {k: v for k, v in by_player.items() if v > 1}
    print(f'  players={len(by_player)} players_with_multi_legs={len(multi)} max_legs_per_player={max(by_player.values())}')
    hist = collections.Counter(round(a, 2) for a in asks)
    print('  ask hist:', dict(sorted(hist.items())))
    if mode == 'legs':
        for l in legs:
            extra = {k: v for k, v in l.items() if k not in (
                'ticker', 'market_ticker', 'event_ticker', 'side', 'title', 'player', 'sport', 'game', 'game_time_pt',
                'ask', 'side_ask', 'yes_ask', 'yes_bid', 'model_p', 'model_p_basis', 'protected_picks')}
            print(f"   {l.get('ticker'):58s} {l.get('side'):3s} ask={l.get('side_ask')} bid={l.get('yes_bid')} "
                  f"mp={l.get('model_p')} {l.get('sport')}:{l.get('game')} {l.get('game_time_pt')} | {l.get('title')} | {extra if extra else ''}")

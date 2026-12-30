import sys, json, collections, time
sys.path.insert(0, '/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0, '/workspace/master-betting')
import fullmodel as F
import props
from model import *
D2 = '/workspace/master-betting/research/live_snipe/dec29_night2/'
t0 = time.time()
pool = json.load(open(D2 + 'pool_markets.json'))
b, ss, mapping, states = build_snapshot()
inj = getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
props.INJURY_DATA = {'NBA': inj}; props.CTX = None
legs = []; drops = collections.Counter(); rejected_live = []
for s, ms in pool.items():
    sp = sport(s)
    if not sp: continue
    if 'PROT' in s and not (s.startswith('KXNBA') and s[5:] in F.PKEYS): continue
    for m in ms:
        game = sp + ':' + m['event_ticker'].split('-')[1]
        v = mapping.get(game)
        if not v: continue
        g = states.get(sp + ':' + v['id'])
        if not g: continue
        for side in ['yes', 'no']:
            try: ask = float(m[side + '_ask_dollars'])
            except: continue
            if ask < .5 or ask >= .995: continue
            player = str(m.get('title') or '').split(':')[0].strip() if 'PROT' in s else None
            l = dict(ticker=m['ticker'], market_ticker=m['ticker'], event_ticker=m['event_ticker'], side=side,
                     series=s, sport=sp, game=game, game_key=game, espn_id=v['id'], player=player,
                     title=m.get('title') if side == 'yes' else 'NO: ' + str(m.get('title')),
                     start_utc=v['start'], floor_strike=m.get('floor_strike'))
            ok, why, info = F.assess(l, m, states, mapping)
            l['live_assess_ok'] = ok; l['live_assess_why'] = why
            l.update(info or {})
            if l.get('near_locked_fallback') and l.get('model_p') is None and l.get('live_p') is not None:
                l['model_p'] = l['live_p']; l['model_generated'] = l.get('quoted_state_at')
                l['model_source'] = 'near-locked live game state'
            if player:
                l['segment'] = 'full'; l['kind'] = 'PROP'
            else:
                per, kind = classify(s); l['segment'] = per; l['kind'] = kind
            l['line'] = m.get('floor_strike')
            try:
                l['side_ask'] = ask; l['side_bid'] = float(m[side + '_bid_dollars'])
            except: pass
            l['phase'] = 'live' if g['state'] == 'in' else ('pregame' if g['state'] == 'pre' else g['state'])
            l['game_state'] = score_text(g)
            legs.append(l)
json.dump(legs, open(D2 + 'pool_all.json', 'w'), indent=1, default=str)
print('elapsed', round(time.time() - t0, 1), 'legs', len(legs))
print(collections.Counter((l['sport'], l['phase'], bool(l.get('player'))) for l in legs))
print(collections.Counter(l['live_assess_why'][:40] for l in legs if not l['live_assess_ok']).most_common(30))
for l in sorted(legs, key=lambda x: (x['game'], -(x.get('model_p') or 0))):
    if l['live_assess_ok'] or (l.get('model_p') or 0) >= 0.88:
        print(l['game'], l['side'], l['side_ask'], 'model', l.get('model_p'), 'ok' if l['live_assess_ok'] else l['live_assess_why'][:30], l['title'], '|', l['game_state'])

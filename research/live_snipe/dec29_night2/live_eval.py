import sys, json, collections
sys.path.insert(0, '/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0, '/workspace/master-betting')
import fullmodel as F
import props
import model as M
from model import *
D2 = '/workspace/master-betting/research/live_snipe/dec29_night2/'
pool = json.load(open(D2 + 'pool_markets.json'))
mk_by = {m['ticker']: m for ms in pool.values() for m in ms}
b, ss, mapping, states = build_snapshot()
inj = getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
props.INJURY_DATA = {'NBA': inj}; props.CTX = None
out = []
for s, ms in pool.items():
    sp = sport(s)
    if not sp: continue
    if 'PROT' in s and not (s.startswith('KXNBA') and s[5:] in F.PKEYS): continue
    for m in ms:
        game = sp + ':' + m['event_ticker'].split('-')[1]
        v = mapping.get(game)
        if not v: continue
        g = states.get(sp + ':' + v['id'])
        if not g or g['state'] != 'in': continue
        for side in ['yes', 'no']:
            try: ask = float(m[side + '_ask_dollars']); bid = float(m[side + '_bid_dollars'])
            except: continue
            if ask <= 0.02 or ask >= 0.995: continue
            player = str(m.get('title') or '').split(':')[0].strip() if 'PROT' in s else None
            l = dict(ticker=m['ticker'], market_ticker=m['ticker'], event_ticker=m['event_ticker'], side=side,
                     series=s, sport=sp, game=game, game_key=game, espn_id=v['id'], player=player,
                     title=m.get('title') if side == 'yes' else 'NO: ' + str(m.get('title')),
                     start_utc=v['start'], floor_strike=m.get('floor_strike'), side_ask=ask, side_bid=bid,
                     phase='live', game_state=score_text(g))
            from datetime import datetime, timezone
            l['quoted_state_at'] = datetime.now(timezone.utc).isoformat()
            if player:
                l['segment'] = 'full'; l['kind'] = 'PROP'
                if side == 'no':
                    l['live_why'] = 'player NO ceiling (standing rule)'; out.append(l); continue
                if 'designated as protected' not in (m.get('rules_secondary') or ''):
                    l['live_why'] = 'unprotected'; out.append(l); continue
                ok, why, pi = props.player_check(l, m, g, M.CURRENT_SUMMARIES.get(sp + ':' + v['id']))
                if not ok:
                    l['live_why'] = 'prop check: ' + why; out.append(l); continue
                p, why, meta = F.prop_probability(l, m, g, pi)
                l.update(pi); l.update(meta)
                if p is None:
                    l['live_why'] = why; out.append(l); continue
                l['live_model_p'] = round(p, 6); l['live_why'] = ''
            else:
                per, kind = classify(s); l['segment'] = per; l['kind'] = kind
                if per != 'full':
                    l['live_why'] = 'period market'; out.append(l); continue
                p, meta = F.game_probability(l, m, g)
                ev = evaluate(s, m, g)
                if ev is not None:
                    py, d = ev; l['live_p'] = round(py if side == 'yes' else 1 - py, 4)
                if p is None:
                    ok, lp, d = F.locked(l, m, g)
                    if ok:
                        l['live_model_p'] = round(lp, 6); l['model_source'] = 'near-locked live game state'; l['live_why'] = ''
                    else:
                        l['live_why'] = 'no live model'
                    out.append(l); continue
                l.update(meta); l['live_model_p'] = round(p, 6)
                if ev is None:
                    l['live_why'] = 'no live state confirmation'
                elif l['live_p'] < 0.80:
                    l['live_why'] = 'live state %.3f' % l['live_p']
                else:
                    l['live_why'] = ''
            out.append(l)
json.dump(out, open(D2 + 'live_eval.json', 'w'), indent=1, default=str)
print(len(out))

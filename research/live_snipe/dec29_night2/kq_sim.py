import sys, json
sys.path.insert(0,'/workspace/master-betting')
from research.live_snipe.mandatory_model_gate import gate_legs
from research.live_snipe import kq
D='research/live_snipe/dec29_night2/'
L=json.load(open(D+'live_eval.json'))
MK={m['ticker']:m for ms in json.load(open(D+'pool_markets.json')).values() for m in ms}
sim=[]
for k in L:
    if k['side_ask']>=0.995 or k['side_ask']<0.3: continue
    m={'market': MK.get(k['ticker'], {})}
    mk=(m or {}).get('market') or {}
    leg={'ticker':k['ticker'],'side':k['side'],'event_ticker':k['event_ticker'],'title':mk.get('title')}
    for a,b in (('yes_ask_dollars','yes_ask'),('no_ask_dollars','no_ask')):
        if mk.get(a) is not None: leg[b]=float(mk[a])
    if mk.get('floor_strike') is not None: leg['floor_strike']=mk['floor_strike']
    leg['_live']=k
    sim.append(leg)
g=gate_legs(sim, floor=0.80, ticket='D29_NIGHT_2', path='gb201_kq_sim', log=False, allow_trade_refresh=True)
print('kq-style kept',len(g['kept']),'of',len(sim))
keptk={(x['ticker'],x['side']):x for x in g['kept']}
out=[]
for leg in sim:
    key=(leg['ticker'],leg['side'])
    if key in keptk:
        k=leg['_live']
        gm=(keptk[key].get('model_gate') or {}).get('model_p')
        out.append(dict(k, kq_model_p=gm, fresh_ask=leg.get(k['side']+'_ask')))
        print(k['ticker'],k['side'],leg.get(k['side']+'_ask'),k['side_bid'],'kq_model',gm,'| live',k.get('live_model_p'),k.get('live_p'),'|',k.get('live_why'),'|',k['title'][:50],'|',k['game_state'])
json.dump(out,open(D+'kq_pass.json','w'),indent=1,default=str)
json.dump(g['rejected'],open(D+'kq_rej.json','w'),indent=1,default=str)

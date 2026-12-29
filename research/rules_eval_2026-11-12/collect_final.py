import json,glob,time,urllib.request
R='/workspace/master-betting/'
legs=[]
for l in json.load(open(R+'research/grok_work/nov10_ticket_forensics_2026-11-11/selected_legs.json')):
    if l['date']=='2026-11-10':
        legs.append(dict(date='11-10',ticket=l['file'],ticker=l['ticker'],side=l['side'],p=l['p'],psrc=l['psrc'],ask=l['price'],leg=l['leg']))
for f in sorted(glob.glob(R+'data/real_bets/kalshi_nov11_*receipt_2026-11-11.json')):
    d=json.load(open(f))
    for l in d['legs']:
        side=l.get('side') or ('no' if l['leg'].startswith('NOT') else 'yes')
        legs.append(dict(date='11-11',ticket=d['tag'],ticker=l['ticker'],side=side,p=l.get('model_p'),psrc='model',ask=l.get('market_ask'),leg=l['leg'],game=l.get('game')))
d=json.load(open(R+'research/grok_work/kalshi_oneoff_2026-11-12/placed.json'))
for t in ['T100','T250','T500']:
    for l in d[t]['legs']:
        legs.append(dict(date='11-12',ticket=t,ticker=l['ticker'],side=l['side'],p=l['model_p'],psrc='model',ask=l['market_ask'],leg=l['leg'],game=l['game']))
cache={}
def get(tk):
    if tk in cache: return cache[tk]
    for i in range(3):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets/'+tk,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))['market']
            cache[tk]={k:r.get(k) for k in ['status','result','expiration_value','last_price','yes_bid','yes_ask']}; break
        except Exception as e: cache[tk]={'err':str(e)}; time.sleep(1)
    time.sleep(0.15); return cache[tk]
for l in legs:
    m=get(l['ticker']); l['mkt']=m
    res=m.get('result')
    l['hit']= None if res not in ('yes','no') else int(res==l['side'])
combos={}
for f in sorted(glob.glob(R+'data/real_bets/kalshi_nov11_*receipt_2026-11-11.json')):
    x=json.load(open(f)); combos[x['tag']+'_nov11']=x['market']
for t in ['T100','T250','T500']: combos[t+'_nov12']=d[t]['market']
cm={k:get(v) for k,v in combos.items()}
json.dump(dict(legs=legs,combos=cm),open('legs_graded_final.json','w'),indent=1)
print(len(legs)); print(json.dumps(cm,indent=0))

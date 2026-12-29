"""Collect every pregame Kalshi combo leg Blaine actually placed (data/real_bets/kalshi_*legs.json, Oct 21-Nov 9) and grade each
from Kalshi's public market endpoint (read-only). Live/in-game legs are dropped. Output: history_legs.json. Paper analysis only."""
import json,glob,re,time,urllib.request,os
R='/workspace/master-betting/'
def num(x):
    try:
        x=float(x);return x/100 if x>1.0 else x
    except Exception:return None
legs=[];skipped={'live':0,'noticker':0,'noprob':0}
for f in sorted(glob.glob(R+'data/real_bets/kalshi_*legs.json')):
    d=json.load(open(f));L=d if isinstance(d,list) else d.get('legs',[])
    m=re.search(r'(2026-\d\d-\d\d)',f);date=m.group(1)[5:] if m else ('11-03' if 'nov3' in f else '11-04' if 'nov4' in f else '?')
    for l in L if isinstance(L,list) else []:
        if not isinstance(l,dict):continue
        if l.get('live') or l.get('in_game') or l.get('placed_in_game') or l.get('clock') or l.get('live_state') or l.get('cur_at_placement') is not None:
            skipped['live']+=1;continue
        tk=l.get('ticker') or l.get('kalshi_ticker')
        if not tk:skipped['noticker']+=1;continue
        leg=l.get('leg') or l.get('desc') or ''
        side=(l.get('side') or ('no' if str(leg).startswith('NOT') else 'yes')).lower()
        side='no' if side in ('no','not') else 'yes'
        p=None
        for k in ('model_p','model','hit_prob','p','est'):
            if isinstance(l.get(k),(int,float)):p=num(l[k]);break
        ask=None
        for k in ('market_ask','ask','ask_now','price','ask_drafted','entry_ask'):
            if isinstance(l.get(k),(int,float)):ask=num(l[k]);break
        if ask is None and side=='yes' and isinstance(l.get('yes_ask'),(int,float)):ask=num(l['yes_ask'])
        if p is None and ask is None:skipped['noprob']+=1;continue
        legs.append(dict(date=date,ticket=os.path.basename(f),ticker=tk,side=side,p=p,ask=ask,leg=str(leg)[:120],game=l.get('game')))
cache={}
def get(tk):
    if tk in cache:return cache[tk]
    for i in range(3):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets/'+tk,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))['market']
            cache[tk]={k:r.get(k) for k in ['status','result','event_ticker']};break
        except Exception as e:cache[tk]={'err':str(e)[:80]};time.sleep(1)
    return cache[tk]
import concurrent.futures as cf
with cf.ThreadPoolExecutor(4) as ex:list(ex.map(get,sorted({l['ticker'] for l in legs})))
for l in legs:
    m=cache[l['ticker']];l['result']=m.get('result');l['event_ticker']=m.get('event_ticker')
    l['hit']=None if m.get('result') not in ('yes','no') else int(m['result']==l['side'])
json.dump(dict(legs=legs,skipped=skipped),open('history_legs.json','w'),indent=0)
print(len(legs),skipped,sum(l['hit'] is not None for l in legs))

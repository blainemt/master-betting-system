if __name__ == '__main__':
    raise SystemExit('Retired uncalibrated live model. Use python3 -m research.live_snipe.rebuild_live --help (review-only PBP model).')
import json,urllib.request,math,re,unicodedata
from concurrent.futures import ThreadPoolExecutor
B='https://api.elections.kalshi.com/trade-api/v2'
def g(u):
    import time
    for i in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=15))
        except Exception:
            if i==3: raise
            time.sleep(1)
MK={}
for _s in ['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT']:
    MK[_s]=[m for m in g(f'https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker={_s}&status=open&limit=1000')['markets'] if '-26NOV02' in m['event_ticker']]
def norm(s): return re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
sb=g('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261102')
live=[e for e in sb['events'] if e['status']['type']['state']=='in']
STAT={'KXNBAPTS':'PTS','KXNBAREB':'REB','KXNBAAST':'AST','KXNBA3PT':'3PT'}
out=[]
def pois_ge(lam,k):
    if k<=0: return 1.0
    s=sum(math.exp(-lam)*lam**i/math.factorial(i) for i in range(int(k)))
    return 1-s
for e in live:
    sm=g(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={e['id']}")
    st=e['status']; per=st['period']; clk=st['displayClock']; mm,ss=(clk.split(':')+['0'])[:2] if ':' in clk else (0,float(clk))
    left_q=float(mm)+float(ss)/60; R=max(0,(4-per)*12+left_q) if per<=4 else left_q; el=48-R if per<=4 else 48
    comp=e['competitions'][0]['competitors']; margin=abs(int(comp[0]['score'])-int(comp[1]['score']))
    blow=1.0 if not(per>=4 and margin>=15) and not(per>=3 and margin>=22) else 0.35
    P={}
    for t in sm['boxscore'].get('players',[]):
        ab=t['team']['abbreviation']
        for sg in t['statistics']:
            keys=sg['keys']
            for a in sg['athletes']:
                if not a.get('stats'): continue
                d=dict(zip(keys,a['stats']))
                try: mn=float(d.get('minutes') or 0)
                except: mn=0
                tp=d.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0').split('-')[0]
                P[norm(a['athlete']['displayName'])]=dict(name=a['athlete']['displayName'],team=ab,min=mn,PTS=int(d.get('points') or 0),REB=int(d.get('rebounds') or 0),AST=int(d.get('assists') or 0),**{'3PT':int(tp or 0)},active=a.get('active',True))
    abbr=e['shortName']
    for s,k in STAT.items():
        j=MK[s]
        if True:
            for m in j:
                if m.get('status')!='active': continue
                sub=m.get('yes_sub_title') or m.get('title','')
                mt=re.match(r'(.+?):\s*(\d+)\+',sub)
                if not mt: continue
                nm,th=mt.group(1),int(mt.group(2)); p=P.get(norm(nm))
                if not p: continue
                cur=p[k]; need=th-cur
                if need<=0: continue
                rate=cur/max(p['min'],4); share=min(1.0,p['min']/max(el,1)) if el>3 else 0.7
                rem=R*share*blow*0.9
                prior={'PTS':0.45,'REB':0.18,'AST':0.12,'3PT':0.06}[k]
                w=min(1,p['min']/24); rate=w*rate+(1-w)*prior*1.0
                lam=rate*rem
                pr=pois_ge(lam/2,math.ceil(need/2)) if k=='PTS' else pois_ge(lam,need)
                ask=float(m.get('yes_ask_dollars') or 0)
                if ask<=0 or ask>0.97: continue
                out.append(dict(ticker=m['ticker'],event=m['event_ticker'],player=p['name'],team=p['team'],game=abbr,leg=f"{th}+ {k}",cur=cur,need=need,min=p['min'],rem=round(rem,1),p=round(pr,3),price=ask,ask_now=ask,start_utc='2099-01-01T00:00:00+00:00',live=True))
    break_ = None
seen={};
for c in out: seen[c['ticker']]=c
out=list(seen.values()); out.sort(key=lambda c:-c['p'])
json.dump(out,open('live_cands.json','w'),indent=1)
print(len(out)); 
for c in out[:60]: print(c['game'],c['player'],c['leg'],'cur',c['cur'],'need',c['need'],'rem',c['rem'],'p',c['p'],'ask',c['price'])

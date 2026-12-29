import json,collections,sys,urllib.request as U
sys.path.insert(0,'.'); from spec_helpers import key
S=json.load(open('safe47/sel.json')); ch=S['chosen']; ex=S['extra']
gc=collections.Counter(c['game'] for c in ch)
# injury map
inj={}
for sp,path in (('nfl','football/nfl'),('nhl','hockey/nhl'),('nba','basketball/nba')):
    d=json.load(U.urlopen(U.Request(f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
    for t in d.get('injuries') or []:
        for i in t.get('injuries') or []:
            n=(i.get('athlete') or {}).get('displayName')
            if n: inj[(sp,key(n))]=(i.get('status'),(i.get('shortComment') or '')[:90])
def bad(c):
    if c['game']=='MIA @ CLE': return True
    if c['game']=='IND @ CHI' and c['kind']=='GAME' and ('points scored' in c['leg']): return True
    if c['kind']!='PROP': return False
    st=inj.get((c['sport'],key(c['player'])))
    return st is not None and (st[0] or '').lower() not in ('','active','probable')
print('flagged in chosen:',[(c['leg'],inj[(c['sport'],key(c['player']))]) for c in ch if bad(c)])
ch=[c for c in ch if not bad(c)]
gc=collections.Counter(c['game'] for c in ch)
need=47-len(ch); used={c['ticker'] for c in ch}
pool=[c for c in ex if not bad(c)]
while need>0:
    pool=[c for c in pool if c['ticker'] not in used and gc[c['game']]<3]
    c=min(pool,key=lambda c:(gc[c['game']],-c['p']))
    ch.append(c); used.add(c['ticker']); gc[c['game']]+=1; need-=1
ch.sort(key=lambda c:(c['start_utc'],c['game']))
for c in ch: c.setdefault('price',c['ask_now'])
json.dump(ch,open('safe47/legs.json','w'),indent=1,default=str)
import math
print(len(ch),'games',len(gc),'minp',min(c['p'] for c in ch),'posted',1/math.prod(c['ask_now'] for c in ch),'model joint',math.prod(c['p'] for c in ch))
print(gc)

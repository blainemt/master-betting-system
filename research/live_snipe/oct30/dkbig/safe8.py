# Oct 30 ~3:47 PM PT DRAFT ONLY: safest 8-leg DK YES-only slip, $25 w/ 20% boost (Blaine [pt460u]). Places nothing.
import sys,json,math
_s=open('yesonly.py').read(); exec(_s[:_s.rfind('R={}')])
from datetime import datetime,timedelta,timezone
cut=datetime.now(timezone.utc)+timedelta(minutes=20)
P=[]
for r in rows:
    if datetime.fromisoformat(r['start_utc'])<cut+timedelta(minutes=10) or r['game']=='CHA@WSH': continue
    m=Q.get(r['ticker'])
    if not m or m.get('status')!='active' or r['player'] in EXCL or r['stat']=='points': continue
    ya=float(m.get('yes_ask_dollars') or 0); p=r['model']
    if p<.85 or not (.5<ya<.995) or p<ya-.04: continue
    P.append(dict(game=r['game'],start_pt=r['start_pt'],player=r['player'],team_tk=r['ticker'].split('-')[2][:3],leg=r['strike'],stat=r['stat'],p=p,price=ya,book=r['book_nb'],ticker=r['ticker']))
# alt spreads/totals at Kalshi mid
for s in ['KXNBASPREAD','KXNBATOTAL']:
    st,j=req('GET',f'/trade-api/v2/markets?series_ticker={s}&status=open&limit=1000')
    for m in j.get('markets',[]):
        if '26OCT30' not in m['ticker']: continue
        g=gm.get(m['ticker'].split('-')[1][7:])
        if not g or g=='CHA@WSH': continue
        ya=float(m['yes_ask_dollars'] or 0); yb=float(m['yes_bid_dollars'] or 0); na=float(m['no_ask_dollars'] or 0); mid=(ya+yb)/2
        st_=next((x['start_pt'] for x in P if x['game']==g),None)
        for side,pr,pp,lab in [('yes',ya,mid,m.get('yes_sub_title')),('no',na,1-mid,'NOT: '+str(m.get('yes_sub_title')))]:
            if .85<=pp<=.95 and pr-pp<.03: P.append(dict(game=g,start_pt=st_,player=g+' '+s,team_tk='',leg=lab,stat=s,p=pp,price=pr,book=pp,ticker=m['ticker']+':'+side))
P.sort(key=lambda x:-x['p'])
seen=set(); pick=[]; per={}
for x in P:
    if x['stat'] in('threes','rebounds','assists') and x['player'] in seen: continue
    if x['stat'].startswith('KX'): continue
    if per.get(x['game'],0)>=2: continue
    seen.add(x['player']); per[x['game']]=per.get(x['game'],0)+1; pick.append(x)
    if len(pick)==10: break

print('---PICK')
for x in pick: print(round(x['p'],3),x['price'],x['start_pt'],x['game'],x['player'],x['team_tk'],x['leg'])
pm=math.prod(x['p'] for x in pick[:8]); pa=math.prod(x['price'] for x in pick[:8])
print('model',pm,'mult',1/pa)
json.dump(dict(pool=P,pick=pick),open('safe8.json','w'),indent=1)

"""Dec 8 half-game pool: NCAAB 1H total/spread/winner + NBA SA@MEM 1Q/1H markets, live asks, tip times (ESPN for CBB by Kalshi game code via cbbpool + KXNCAAMBGAME expected expiration fallback)."""
import sys,json,re;sys.path.insert(0,'/tmp');import kq
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles')
tip={}
for c in json.load(open('cbbpool.json')):
    tip[c['ev'].split('26DEC08')[1]]=c['tip']
# fallback: full-game market close/expiration
s,m=kq.req('GET',P+'/markets?series_ticker=KXNCAAMBGAME&status=open&limit=1000')
for x in m.get('markets',[]):
    if '26DEC08' in x['ticker']:
        g=x['event_ticker'].split('26DEC08')[1]
        if g not in tip and x.get('expected_expiration_time'):
            tip[g]=(datetime.fromisoformat(x['expected_expiration_time'].replace('Z','+00:00'))-timedelta(hours=2,minutes=30)).isoformat()+'~est'
L=[]
for ser in ('KXNCAAMB1HTOTAL','KXNCAAMB1HSPREAD','KXNCAAMB1H','KXNBA1QTOTAL','KXNBA1QSPREAD','KXNBA1HTOTAL','KXNBA1HSPREAD','KXNBA1Q','KXNBA1H'):
    s,m=kq.req('GET',f'{P}/markets?series_ticker={ser}&status=open&limit=1000')
    for x in m.get('markets',[]):
        if '26DEC08' not in x['ticker']: continue
        g=x['event_ticker'].split('26DEC08')[1]
        if ser.startswith('KXNBA') and g!='SASMEM': continue
        L.append(dict(t=x['ticker'],ev=x['event_ticker'],ser=ser,game=g,tip=tip.get(g,'2026-12-09T02:30:00+00:00' if g=='SASMEM' else None),ya=float(x['yes_ask_dollars']),yb=float(x['yes_bid_dollars']),na=float(x['no_ask_dollars']),nb=float(x['no_bid_dollars']),sub=x.get('yes_sub_title'),title=x.get('title')))
json.dump(L,open('half_pool.json','w'))
import collections
late=[l for l in L if l['tip'] and l['tip'][:19]>='2026-12-09T02:00']
print(len(L),'late(>=6PM PT)',len(late),'games',len({l['game'] for l in late}),'no tip',len({l['game'] for l in L if not l['tip']}))
print(sorted({(datetime.fromisoformat(l['tip'][:25].replace('~est','')).astimezone(PT).strftime('%H:%M'),l['game']) for l in late}))

"""6:15 Blaine 'even live do like 3': live in-game legs (game winner / total under / spread) on games in progress, ask 0.85-0.97, label live_ingame. Merges with fw_pool.json -> fw_pool_live.json"""
import sys,json,re,urllib.request,collections
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
SP={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}
SER={'nba':['KXNBAGAME','KXNBATOTAL','KXNBASPREAD','KXNBATEAMTOTAL'],'nhl':['KXNHLGAME','KXNHLTOTAL','KXNHLSPREAD'],'cbb':['KXNCAAMBGAME','KXNCAAMBTOTAL','KXNCAAMBSPREAD']}
live={}
for lg,sp in SP.items():
    for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261208'+('&groups=50&limit=400' if lg=='cbb' else ''))['events']:
        if e['status']['type']['state']!='in': continue
        c=e['competitions'][0]['competitors']; ab={x['homeAway']:x['team']['abbreviation'] for x in c}
        live[(lg,ab['away']+ab['home'])]=dict(sn=e['shortName'],per=e['status'].get('period'),clk=e['status'].get('displayClock'),score={x['team']['abbreviation']:int(x.get('score') or 0) for x in c})
base=json.load(open('fw_pool.json')); legs=list(base['legs']); add=[]
for lg,sers in SER.items():
    for ser in sers:
        cur=None; ms=[]
        while True:
            s,m=kq.req('GET',f'{P}/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
            ms+=m.get('markets',[]); cur=m.get('cursor')
            if not cur or not m.get('markets'): break
        for x in ms:
            ev=x['event_ticker']
            if '26DEC08' not in ev: continue
            code=ev.split('26DEC08')[1]
            k=(lg,code)
            if k not in live: continue
            L=live[k]; g='LIVE_'+code
            for sd in ('yes','no'):
                a=float(x[f'{sd}_ask_dollars'] or 0); b=float(x[f'{sd}_bid_dollars'] or 0)
                if not (0.85<=a<=0.97) or b<=0 or a-b>0.03: continue
                tot=ser.endswith('TOTAL') and 'TEAM' not in ser; ttot='TEAMTOTAL' in ser
                if ttot and sd=='yes': continue
                if tot and sd=='yes': continue   # never default to overs; live: unders only
                sub=x.get('yes_sub_title') or ''
                lad=[ser,g,re.sub(r'\d+$','',x['ticker'].split('-')[-1])] if ttot else ([ser,g] if (tot or ser.endswith('SPREAD')) else [ser,g,'ml'])
                add.append(dict(t=x['ticker'],ev=ev,ser=ser,side=sd,ask=a,bid=b,game=g,lg=lg,lad=lad,src='live_ingame',pre=None,sub=f"{sub} [{L['sn']} {L['score']} P{L['per']} {L['clk']}]",team='',prop=False,total=tot,under=tot and sd=='no',player=None,espn=[SP[lg],L['sn']]))
# one ladder per game across ml/spread/total: keep game-winner and total separately (one total per game), max 2 legs per live game
json.dump(dict(base,legs=legs+add,live_n=len(add)),open('fw_pool_live.json','w'),indent=0)
print('live legs',len(add),collections.Counter(l['game'] for l in add).most_common(40))

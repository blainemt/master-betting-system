"""6:31/6:34 tightened live pool: ML with real lead cushion, total unders with pace cushion; no live spreads/team totals. Strict ask>=0.85.
Game-core cap (6:34): games used in >=2 wave tickets (FW1-3,FX1+) excluded unless leg ask>=0.95 and model p>=0.95. Writes fw_pool_live2.json"""
import sys,json,re,glob,urllib.request,collections
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
SP={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}
SER={'nba':['KXNBAGAME','KXNBATOTAL'],'nhl':['KXNHLGAME','KXNHLTOTAL'],'cbb':['KXNCAAMBGAME','KXNCAAMBTOTAL']}
PER={'nba':(4,12),'nhl':(3,20),'cbb':(2,20)}
def mins_left(lg,per,clk):
    n,m=PER[lg]
    try: mm,ss=(clk or '0:00').split(':'); c=int(mm)+int(float(ss))/60
    except Exception: c=0
    return max(0,(n-per)*m+c) if per<=n else c
live={}
for lg,sp in SP.items():
    for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261208'+('&groups=50&limit=400' if lg=='cbb' else ''))['events']:
        if e['status']['type']['state']!='in': continue
        c=e['competitions'][0]['competitors']; ab={x['homeAway']:x['team']['abbreviation'] for x in c}
        sc={x['team']['abbreviation']:int(x.get('score') or 0) for x in c}; per=e['status'].get('period') or 1
        live[(lg,ab['away']+ab['home'])]=dict(sn=e['shortName'],per=per,clk=e['status'].get('displayClock'),score=sc,ml=mins_left(lg,per,e['status'].get('displayClock')))
# game-core counts across wave tickets
gc=collections.Counter()
for f in glob.glob('placed_FW*.json')+glob.glob('placed_FX*.json'):
    gc.update({l['game'] for l in json.load(open(f))['legs']})
base=json.load(open('fw_pool.json')); legs=[]; drops=collections.Counter()
for l in base['legs']:
    if l['ask']<0.85: drops['ask<0.85']+=1; continue
    if gc[l['game']]>=2 and not (l['ask']>=0.95 and l['pre'] is not None and l['pre']>=0.95): drops['core cap']+=1; continue
    legs.append(l)
add=[]
for lg,sers in SER.items():
    n,m=PER[lg]; tot_min=n*m
    for ser in sers:
        cur=None; ms=[]
        while True:
            s,mk=kq.req('GET',f'{P}/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
            ms+=mk.get('markets',[]); cur=mk.get('cursor')
            if not cur or not mk.get('markets'): break
        for x in ms:
            ev=x['event_ticker']
            if '26DEC08' not in ev: continue
            code=ev.split('26DEC08')[1]; L=live.get((lg,code))
            if not L: continue
            g='LIVE_'+code
            if gc[g]+gc[code]>=2: drops['core cap live']+=1; continue
            tot=ser.endswith('TOTAL'); last=x['ticker'].split('-')[-1]
            for sd in ('yes','no'):
                a=float(x[f'{sd}_ask_dollars'] or 0); b=float(x[f'{sd}_bid_dollars'] or 0)
                if not (0.85<=a<=0.97) or b<=0 or a-b>0.03: continue
                left=L['ml']; el=tot_min-left; cur_tot=sum(L['score'].values())
                if tot:
                    if sd=='yes': continue
                    try: line=float(re.sub(r'[^0-9.]','',last))+ (0.5 if lg!='nhl' else 0.5)
                    except Exception: continue
                    line=float(x.get('floor_strike') or line)
                    if el<=0: continue
                    exp_left=cur_tot/el*left; need=line-cur_tot
                    ok=(need>=1.4*exp_left+8) if lg!='nhl' else (need>=3 and L['per']>=3) or (need>=4 and L['per']>=2)
                    if not ok: drops['under cushion']+=1; continue
                    why=f"under {line}: total {cur_tot}, pace leaves {exp_left:.1f} expected vs {need:.1f} needed"
                else:
                    teams=list(L['score']); 
                    if last not in teams: drops['ml map']+=1; continue
                    fav=last if sd=='yes' else [t for t in teams if t!=last][0]; opp=[t for t in teams if t!=fav][0]
                    lead=L['score'][fav]-L['score'][opp]
                    if lg=='nhl': ok=(lead>=2 and L['per']>=3) or (lead>=3 and L['per']>=2)
                    else: ok=left<=tot_min/2 and lead>=0.45*left+6
                    if not ok: drops['ml cushion']+=1; continue
                    why=f"{fav} leads by {lead} with {left:.1f} min left"
                sub=x.get('yes_sub_title') or ''
                add.append(dict(t=x['ticker'],ev=ev,ser=ser,side=sd,ask=a,bid=b,game=g,lg=lg,lad=[ser,g] if tot else [ser,g,'ml'],src='live_ingame',pre=None,
                  sub=f"{sub} [{L['sn']} {L['score']} P{L['per']} {L['clk']}; {why}]",team='',prop=False,total=tot,under=tot and sd=='no',player=None,espn=[SP[lg],L['sn']]))
json.dump(dict(base,legs=legs+add,live_n=len(add)),open('fw_pool_live2.json','w'),indent=0)
print('pregame legs',len(legs),collections.Counter(l['game'] for l in legs),'live',len(add),collections.Counter(l['game'] for l in add),dict(drops))

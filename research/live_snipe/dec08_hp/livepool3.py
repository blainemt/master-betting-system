"""6:53 Grok Bot: tonight-only live pool. ML / spread / total-under / team-total-under with score+clock cushion; strict 0.85-0.97; no opposite side vs any of today's tickets. Writes fw_pool_live3.json"""
import sys,json,re,urllib.request,collections
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
SP={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}
SER={'nba':['KXNBAGAME','KXNBATOTAL','KXNBASPREAD','KXNBATEAMTOTAL'],'nhl':['KXNHLGAME','KXNHLTOTAL','KXNHLSPREAD'],'cbb':['KXNCAAMBGAME','KXNCAAMBTOTAL','KXNCAAMBSPREAD']}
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
        sc={x['homeAway']:int(x.get('score') or 0) for x in c}; per=e['status'].get('period') or 1
        live.setdefault(lg,[]).append(dict(a=ab['away'],h=ab['home'],sn=e['shortName'],per=per,clk=e['status'].get('displayClock'),sa=sc['away'],sh=sc['home'],ml=mins_left(lg,per,e['status'].get('displayClock'))))
def match(lg,code):
    for L in live.get(lg,[]):
        if code==L['a']+L['h'] or (code.endswith(L['h']) and code[:-len(L['h'])].startswith(L['a'][:2])): return L,{code[:-len(L['h'])]:'a',L['h']:'h'}
        if code.startswith(L['a']) and code[len(L['a']):][:2]==L['h'][:2]: return L,{L['a']:'a',code[len(L['a']):]:'h'}
    return None,None
used=collections.defaultdict(set)
for line in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    try: p=json.loads(line)
    except Exception: continue
    if '2026-12-08' not in json.dumps(p)[:4000]: continue
    for l in p.get('legs') or []:
        if isinstance(l,dict) and l.get('ticker'): used[l['ticker']].add(l.get('side'))
add=[]; drops=collections.Counter()
for lg,sers in SER.items():
    n,m=PER[lg]; T=n*m
    for ser in sers:
        cur=None; ms=[]
        while True:
            s,mk=kq.req('GET',f'{P}/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
            ms+=mk.get('markets',[]); cur=mk.get('cursor')
            if not cur or not mk.get('markets'): break
        for x in ms:
            ev=x['event_ticker']
            if '26DEC08' not in ev: continue
            code=ev.split('26DEC08')[1]; L,tm=match(lg,code)
            if not L: continue
            g='LIVE_'+code; last=x['ticker'].split('-')[-1]; left=L['ml']; el=T-left
            sc={'a':L['sa'],'h':L['sh']}; tot=sc['a']+sc['h']
            fs=x.get('floor_strike')
            for sd in ('yes','no'):
                a=float(x[f'{sd}_ask_dollars'] or 0); b=float(x[f'{sd}_bid_dollars'] or 0)
                if not (0.85<=a<=0.97) or b<=0 or a-b>0.03: drops['price']+=1; continue
                if any(o!=sd for o in used.get(x['ticker'],())): drops['opposite side used']+=1; continue
                cush=(lambda need: need>=0.45*left+6) if lg!='nhl' else (lambda need: (need>=1.5 and L['per']>=3) or (need>=2.5 and L['per']>=2))
                why=None
                if ser.endswith('TEAMTOTAL'):
                    if sd=='yes' or fs is None: continue
                    side=tm.get(re.sub(r'\d+$','',last))
                    if not side or el<=0: drops['map']+=1; continue
                    need=fs-sc[side]; exp=sc[side]/el*left
                    if not need>=1.4*exp+5: drops['tt cushion']+=1; continue
                    why=f'team total under {fs}: has {sc[side]}, pace adds {exp:.1f}, needs {need:.1f}'
                elif ser.endswith('TOTAL'):
                    if sd=='yes' or fs is None or el<=0: continue
                    need=fs-tot; exp=tot/el*left
                    ok=(need>=1.4*exp+8) if lg!='nhl' else ((need>=3 and L['per']>=3) or (need>=4 and L['per']>=2))
                    if not ok: drops['under cushion']+=1; continue
                    why=f'under {fs}: total {tot}, pace adds {exp:.1f}, needs {need:.1f}'
                elif ser.endswith('SPREAD'):
                    if fs is None: continue
                    side=tm.get(re.sub(r'\d+$','',last))
                    if not side: drops['map']+=1; continue
                    marg=sc[side]-sc['h' if side=='a' else 'a']
                    if left>T/2 and lg!='nhl': drops['spread early']+=1; continue
                    need=(marg-fs) if sd=='yes' else (fs-marg)
                    if not cush(need): drops['spread cushion']+=1; continue
                    why=f'margin {marg} vs {fs}, {left:.1f} min left'
                else:
                    side=tm.get(last)
                    if not side: drops['map']+=1; continue
                    marg=sc[side]-sc['h' if side=='a' else 'a']; lead=marg if sd=='yes' else -marg
                    ok=((lead>=2 and L['per']>=3) or (lead>=3 and L['per']>=2)) if lg=='nhl' else (left<=T/2 and lead>=0.45*left+6)
                    if not ok: drops['ml cushion']+=1; continue
                    why=f'lead {lead} with {left:.1f} min left'
                sub=x.get('yes_sub_title') or ''
                add.append(dict(t=x['ticker'],ev=ev,ser=ser,side=sd,ask=a,bid=b,game=g,lg=lg,lad=[ser,g,re.sub(r'\d+$','',last)] if ser.endswith('TEAMTOTAL') else ([ser,g] if ser.endswith(('TOTAL','SPREAD')) else [ser,g,'ml']),
                  src='live_ingame',pre=None,sub=f"{sub} [{L['sn']} {L['a']}{L['sa']}-{L['h']}{L['sh']} P{L['per']} {L['clk']}; {why}]",team='',prop=False,total=ser.endswith('TOTAL') and 'TEAM' not in ser,under=sd=='no' and ser.endswith('TOTAL'),player=None,espn=[SP[lg],L['sn']]))
json.dump(dict(ts=None,legs=add,live_n=len(add)),open('fw_pool_live3.json','w'),indent=0)
print('live',len(add),collections.Counter(l['game'] for l in add).most_common(),dict(drops))

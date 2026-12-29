"""Dec 8 6:03 wave pool (Grok Bot 5:10/5:11). Model legs: GATE3 (ask>=0.78, veto pre<ask-0.03 or pre>=ask+0.05).
No-model legs: market_fallback at ask>=0.85. Totals: under-first (5:11 Bucknell rule). Writes fw_pool.json."""
import sys,os,json,re,urllib.request,collections
sys.path.insert(0,'/tmp'); import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'
GAMES={'SASMEM':'nba','SEASJ':'nhl','USCUSD':'cbb','LBSUSJSU':'cbb','MERASU':'cbb','SUUWASH':'cbb'}
SER={'nba':['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBASTL','KXNBABLK'],
     'nhl':['KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLGOAL','KXNHLAST','KXNHLPTS'],
     'cbb':['KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL']}
FLOOR_M=0.78; FLOOR_F=0.85; ASKMAX=float(os.environ.get('FW_ASKMAX','0.97')); MAXSPRD=0.05
EXPL=[x.strip().lower() for x in os.environ.get('EXPLAYERS','').split(',') if x.strip()]
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
# fresh injuries (any listed status = excluded): NBA + NHL
INJ=set(); INJ_TS=datetime.now(PT).isoformat(timespec='seconds')
for sp in ('basketball/nba','hockey/nhl'):
    try:
        for t in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/injuries').get('injuries',[]):
            for i in t.get('injuries',[]):
                n=i['athlete']['displayName']; parts=n.replace('.','').replace("'",'').split()
                INJ.add((parts[0][0]+''.join(parts[1:])).upper().replace('-','').replace('JR','').replace('III','').replace('II',''))
    except Exception as e: print('injury fetch fail',sp,e)
def inj_hit(seg):
    s=re.sub(r'\d+$','',seg)[3:] if len(seg)>3 else seg   # strip team prefix (SAS/MEM/SEA/SJ)
    s2=re.sub(r'\d+$','',seg)[2:]
    return any(k and (s.startswith(k) or s2.startswith(k)) for k in INJ)
# model pools
MOD={}
for f in (('cbbpool.json',) if os.environ.get('STALE_NBANHL','1')=='1' else ('pool.json','cbbpool.json')):  # 6:01 Data Guardian: NBA/NHL preds stale (Dec 7) -> model p MISSING
    D=json.load(open(f)); L=D if isinstance(D,list) else next(v for v in D.values() if isinstance(v,list))
    for x in L:
        sd=x.get('bet_side') or x.get('side'); pre=x.get('p_cal') if f=='cbbpool.json' else x.get('p_adj')
        MOD[(x['t'],sd)]=dict(pre=pre,player=x.get('player'),tip=x.get('tip'))
# derive cbb NO model p from YES p_cal when missing
for (t,sd),v in list(MOD.items()):
    if sd=='no' and v['pre'] is None and (t,'yes') in MOD and MOD[(t,'yes')]['pre'] is not None:
        v['pre']=1-MOD[(t,'yes')]['pre']; v['derived']=True
out=[]; drops=collections.Counter()
for g,lg in GAMES.items():
    for ser in SER[lg]:
        s,m=kq.req('GET',f'{P}/markets?event_ticker={ser}-26DEC08{g}&status=open&limit=500')
        for x in m.get('markets',[]):
            t=x['ticker']; segs=t.split('-'); last=segs[-1]
            for sd in ('yes','no'):
                a=float(x[f'{sd}_ask_dollars'] or 0); b=float(x[f'{sd}_bid_dollars'] or 0)
                if a<=0 or b<=0 or a-b>MAXSPRD or a>ASKMAX: drops['price/spread']+=1; continue
                team=re.match(r'[A-Z]+',segs[2] if len(segs)>2 else '') ; tm=team.group(0) if team else ''
                prop=len(segs)==4
                # ladder key
                lad=(ser,g,segs[2]) if prop else ((ser,g) if re.fullmatch(r'\d+',last) or ser.endswith('GAME') else (ser,g,re.sub(r'\d+$','',last)))
                if ser.endswith('SPREAD'): lad=(ser,g)   # both teams' spreads one ladder (Kalshi conflicts)
                sub=x.get('yes_sub_title') or ''
                txt=(sub+' '+t).lower()
                if any(n in txt for n in EXPL): drops['player exclude']+=1; continue
                if prop and inj_hit(segs[2]): drops['injury list (Q/O/D/DTD)']+=1; continue
                memish=(segs[2].startswith('MEM') if len(segs)>2 else False)
                if g=='SASMEM':
                    if sd=='yes' and memish: drops['MEM YES']+=1; continue
                    if prop and memish: drops['MEM prop (Coward Q-dependent)']+=1; continue
                    if ser=='KXNBASPREAD' and sd=='no' and segs[2].startswith('SAS'): drops['SA spread NO (MEM-favoring)']+=1; continue
                    if 'WEMBANYAMA' in t and sd=='no': drops['Wemby NO (Kornet out)']+=1; continue
                    if 'VASSELL' in t and ser=='KXNBAREB' and sd=='no': drops['Vassell reb NO (Kornet out)']+=1; continue
                if lg=='nhl' and ser=='KXNHLPTS' and sd=='no': drops['NHL points-NO (no TOI)']+=1; continue
                istotal=ser.endswith('TOTAL')
                if istotal and sd=='yes' and a<0.90: drops['over below 0.90 (no main-line overs)']+=1; continue
                mv=MOD.get((t,sd)); pre=mv['pre'] if mv else None
                if pre is not None:
                    if a<FLOOR_M: drops['model leg ask<0.78']+=1; continue
                    if pre<a-0.03: drops['model veto pre<ask-0.03']+=1; continue
                    if pre>=a+0.05: drops['model gap pre>=ask+0.05']+=1; continue
                    src='model_derived(1-p_yes)' if mv.get('derived') else 'model'
                else:
                    if mv is not None or (t,'yes' if sd=='no' else 'no') in MOD and MOD[(t,'yes' if sd=='no' else 'no')]['pre'] is not None and lg!='cbb':
                        pass
                    if a<FLOOR_F: drops['market_fallback ask<0.85']+=1; continue
                    src='market_fallback'
                out.append(dict(t=t,ev=x['event_ticker'],ser=ser,side=sd,ask=a,bid=b,game=g,lg=lg,lad=list(lad),src=src,pre=pre,sub=sub,team=tm,prop=prop,total=istotal,
                                under=(istotal and sd=='no'),player=segs[2] if prop else None))
# totals: under-first, one total per game (game total ladder); team totals: under-first per team
final=[]; byg=collections.defaultdict(list)
for l in out:
    if l['total']: byg[tuple(l['lad'])].append(l)
    else: final.append(l)
for k,v in byg.items():
    unders=[l for l in v if l['under']]; overs=[l for l in v if not l['under']]
    final+= unders if unders else overs
json.dump(dict(ts=datetime.now(PT).isoformat(timespec='seconds'),injuries_fetched=INJ_TS,n=len(final),drops=dict(drops),legs=final),open('fw_pool.json','w'),indent=0)
c=collections.Counter((l['game'],l['src']) for l in final)
print('fw_pool',len(final),dict(c)); print('drops',dict(drops)); print('ladders',len({tuple(l['lad']) for l in final}))

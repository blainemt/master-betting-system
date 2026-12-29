"""Read-only: replicate fwpool leg filters + NHL model-p matching for Dec 9 NHL games using PUBLIC Kalshi market data (no creds, no orders).
Outputs legs_match_2026-12-09.json. Writes only into this folder."""
import json,re,urllib.request,collections,sys,time
BASE='https://api.elections.kalshi.com/trade-api/v2'
def J(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=25))
KT='26DEC09'; GAMES=['DETNJ','TORDAL','SJLA']
SER=['KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLGOAL','KXNHLAST','KXNHLPTS']
MAXSPR=0.05; ASKMAX=0.97
pred=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-09.json'))['players']
RR={k.lower():v for k,v in pred.items()}
ESPN=set()
for e in J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261209')['events']:
    for x in e['competitions'][0]['competitors']: ESPN.add(x['team']['abbreviation'].upper())
def teams(g,extra=None):
    out=set()
    for i in range(2,len(g)-1):
        if g[:i] in ESPN and g[i:] in ESPN: out|={g[:i],g[i:]}
    return out
ALIAS={'NJ':'NJD','SJ':'SJS','LA':'LAK','TB':'TBL'}
rows=[]
for g in GAMES:
    for ser in SER:
        try: m=J(f'{BASE}/markets?event_ticker={ser}-{KT}{g}&status=open&limit=500')
        except Exception as ex: print('fail',ser,g,ex); continue
        for x in m.get('markets',[]):
            t=x['ticker']; segs=t.split('-'); sub=x.get('yes_sub_title') or ''
            for sd in ('yes','no'):
                a=float(x.get(f'{sd}_ask_dollars') or 0); b=float(x.get(f'{sd}_bid_dollars') or 0)
                if a<=0 or b<=0 or a-b>MAXSPR or a>ASKMAX: continue
                rows.append(dict(t=t,ser=ser,g=g,sd=sd,ask=a,sub=sub,prop=len(segs)==4))
print('legs passing price/spread/ask<=0.97:',len(rows)); print(collections.Counter((r['ser'],r['sd']) for r in rows))
def rr_match(r,alias_fix):
    mm=re.match(r'(.+?):\s*(\d+)\+',r['sub'] or '')
    if r['ser']!='KXNHLPTS' or not mm: return 'not_pts_prop'
    v=RR.get(mm.group(1).strip().lower())
    if not v: return 'player_not_in_file'
    tm=teams(r['g'])
    if alias_fix: tm=tm|{ALIAS.get(x,x) for x in tm}
    if v['team'] not in tm: return 'team_mismatch(%s not in %s)'%(v['team'],sorted(tm))
    return 'MATCH'
res={}
for fix in (False,True):
    c=collections.Counter(); per=collections.Counter()
    for r in rows:
        k=rr_match(r,fix); c[k.split('(')[0]]+=1
        if k=='MATCH': per[(r['g'],r['sd'])]+=1
    res['alias_fix' if fix else 'as_is']=dict(reasons=dict(c),matches_by_game_side={f'{a}/{b}':n for (a,b),n in per.items()})
print(json.dumps(res,indent=1))
print('espn abbrs',sorted(ESPN))
json.dump(dict(ts=time.strftime('%F %T'),n_legs_price_ok=len(rows),by_series_side={f'{a}/{b}':n for (a,b),n in collections.Counter((r['ser'],r['sd']) for r in rows).items()},results=res,espn_abbrs=sorted(ESPN),pred_teams=sorted({v['team'] for v in pred.values()})),open('legs_match_2026-12-09.json','w'),indent=1)

# ---- emulate fwpool tail: which legs would be kept vs dropped as market_fallback
FLOOR_M=0.78; FLOOR_F=0.85
def emulate(alias_fix):
    kept=collections.Counter(); nomodel=collections.Counter(); dropped=collections.Counter(); detail=[]
    for r in rows:
        ser,sd,a,g=r['ser'],r['sd'],r['ask'],r['g']
        if ser=='KXNHLPTS' and sd=='no': dropped['pts_no']+=1; continue
        if ser.endswith('TOTAL') and sd=='yes' and a<0.90: dropped['over<0.90']+=1; continue
        p=None
        if rr_match(r,alias_fix)=='MATCH':
            mm=re.match(r'(.+?):\s*(\d+)\+',r['sub']); v=RR[mm.group(1).strip().lower()]
            pmf=v['markets']['player_points']['pmf']; k=int(mm.group(2)); py=sum(pmf[k:]); p=py if sd=='yes' else 1-py
        if p is not None:
            if a<FLOOR_M: dropped['model ask<0.78']+=1; continue
            if p<a-0.03: dropped['veto']+=1; continue
            if p>=a+0.05: dropped['gap']+=1; continue
            kept[g]+=1; detail.append((r['t'],sd,a,round(p,3)))
        else:
            if a<FLOOR_F: dropped['fallback ask<0.85']+=1; continue
            nomodel[(g,ser)]+=1
    return kept,nomodel,dropped,detail
for fix in (False,True):
    k,n,d,det=emulate(fix)
    print('\nalias_fix',fix,'KEPT with model p:',sum(k.values()),dict(k)); print(' NO model p (market_fallback -> dropped):',sum(n.values()),{f'{a}/{b}':c for (a,b),c in n.items()}); print(' other drops',dict(d))
    res['emul_'+('alias_fix' if fix else 'as_is')]=dict(kept=dict(k),kept_n=sum(k.values()),no_model_dropped=sum(n.values()),no_model_by=({f'{a}/{b}':c for (a,b),c in n.items()}),other=dict(d),kept_legs=det)
json.dump(dict(res,n_legs_price_ok=len(rows)),open('legs_match_2026-12-09.json','w'),indent=1)
print(collections.Counter(r['g'] for r in rows if r['ser']=='KXNHLPTS'))

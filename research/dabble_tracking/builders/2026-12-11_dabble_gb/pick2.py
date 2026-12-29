"""Dec 11 two Dabble 16 slips from elig_1211.json + granular screens (research/off_on_game/FINDINGS.md)."""
import json,collections,math,re,unicodedata,pandas as pd,numpy as np
import assist_model as am
E_=json.load(open('elig_1211.json')); EL=E_['elig']
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
D=pd.read_pickle('/workspace/master-betting/research/off_on_game/cache/logs.pkl'); D['nk']=D.name.map(norm)
NBA=D[(D.lg=='nba')&(~D.dnp)].sort_values('date')
STAT={'points':['pts'],'rebounds':['reb'],'assists':['ast'],'three-made':['tpm'],'points_rebounds':['pts','reb'],'assists_points':['pts','ast'],'assists_rebounds':['reb','ast'],'assists_points_rebounds':['pts','reb','ast']}
# NHL per-player game points from box scores
rows=am.load(); pg=collections.defaultdict(list)
for r in rows: pg[r['pid']].append(r)
# NHL favourites from ESPN scoreboard odds
fav={}
for e in json.load(open('sb_nhl.json'))['events']:
    c=e['competitions'][0]; o=(c.get('odds') or [{}])[0]
    try:
        h=next(x for x in c['competitors'] if x['homeAway']=='home'); a=next(x for x in c['competitors'] if x['homeAway']=='away')
        hm=o.get('homeTeamOdds',{}).get('moneyLine'); am_=o.get('awayTeamOdds',{}).get('moneyLine')
        if hm is not None and am_ is not None: fav[e['id']]=h['team']['abbreviation'] if hm<am_ else a['team']['abbreviation']
    except Exception: pass
print('nhl favs',fav)
drop=collections.Counter(); keep=[]
for x in EL:
    l=x['league']; st=x['raw_type']; side=x['side']; line=float(x['line']); p=x['p_est']; x['screen']=[]
    if x.get('pts05_less'): drop['nhl points Less 0.5 (app offering unverified)']+=1; continue
    if l=='nhl':
        nid=(x.get('part') or {}).get('nhl_id'); g=sorted(pg.get(nid,[]),key=lambda r:r['date'])
        pos=(x.get('role') or {})
        isD=any(v['id']==nid and v['pos']=='defense' for t in [json.load(open('last_game.json'))] for tt in t.values() for v in tt['played'].values())
        if st=='points':
            n=len(g); rate=sum(r['pts']>=1 for r in g)/n if n else None; rate2=sum(r['pts']>=2 for r in g)/n if n else None
            if side=='over' and line==0.5:
                if isD: drop['nhl D on points More 0.5']+=1; continue
                if n and sum(r['pts'] for r in g[-5:])==0: drop['nhl cold last5 on More 0.5']+=1; continue
                if rate is not None:
                    sh=(rate+0.5)/2; x['screen'].append(f'season 1+pt rate {rate:.0%} (n={n}) shrunk {sh:.0%} vs price {x["novig"]:.0%}')
                    if sh<x['novig']-0.05: drop['nhl shrunk rate < price-5']+=1; continue
            if side=='under' and line==1.5:
                if fav.get(x['espn_event'])==x['team'] or fav.get(x['espn_event'])==({'SJS':'SJ','LAK':'LA'}.get(x['team'],x['team'])): drop['nhl Less 1.5 on favoured team']+=1; continue
                if rate2 is not None:
                    sh=((1-rate2)+0.5)/2; x['screen'].append(f'season <2pt rate {1-rate2:.0%} (n={n}) shrunk {sh:.0%} vs price {x["novig"]:.0%}')
                    if sh<x['novig']-0.05: drop['nhl shrunk rate < price-5']+=1; continue
        if st=='shots' and side=='over' and isD: drop['nhl D shots More']+=1; continue
    if l=='nba':
        if st=='three-made' and side=='under': drop['nba 3PT Less (NO at k<=5 excluded)']+=1; continue
        p_=NBA[NBA.nk==norm(x['player'])]
        if not len(p_): drop['nba no log']+=1; continue
        v=sum(p_[c] for c in STAT[st]).values; k=math.floor(line)+1
        l20=(v[-20:]>=k).mean(); l3=v[-3:].mean(); bench5=(1-p_.starter.tail(5).mean())*5; lowmin=(p_['min'].tail(10)<20).sum(); m=p_['min'].tail(10).mean()
        x['screen'].append(f'last20 rate {k}+ {l20:.0%}; last3 avg {l3:.1f}; bench {bench5:.0f}/5; <20min {lowmin}/10; min L10 {m:.1f}')
        if side=='over':
            if bench5>=3 or lowmin>=3: drop['nba role/minutes']+=1; continue
            if l20<x['novig']-0.10: drop['nba own rate < price-10']+=1; continue
            if l3<line: drop['nba last3 below line']+=1; continue
        else:
            if (1-l20)<x['novig']-0.10: drop['nba NO: own reach rate beats implied by 10+']+=1; continue
            if l3>=line-0.5: drop['nba NO: last3 within 0.5 of line']+=1; continue
    keep.append(x)
print('kept',len(keep),dict(drop))
keep.sort(key=lambda x:-x['p_est'])
def tsk(x): return (x['league'],x['team'],x['stat'])
slips=[];used=set()
for s in range(2):
    pick=[];taken=set();pl=set()
    for x in keep:
        if len(pick)==16: break
        if x['player'] in pl or tsk(x) in taken or (s==1 and x['player'] in used): continue
        pick.append(x);taken.add(tsk(x));pl.add(x['player'])
    if len(pick)<16:   # relax: allow repeats from slip 1 only to fill
        for x in keep:
            if len(pick)==16: break
            if x['player'] in pl or tsk(x) in taken: continue
            pick.append(x);taken.add(tsk(x));pl.add(x['player']); x.setdefault('note','shared with slip A')
    used|=pl; slips.append(pick); print('slip',s,len(pick),'joint %.6f'%math.prod(x['p_est'] for x in pick))
json.dump(dict(slips=slips,dropped=dict(drop),kept=len(keep)),open('pick2_1211.json','w'),indent=1,default=str)

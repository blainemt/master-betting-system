"""Dec 7 A/B selection (adapted from 2026-12-03 select_v4.py): app_not_offered exclusions (dtd entries only for their own date);
NHL points Less 0.5 ranked behind comparable (-5 pts); 1 leg/player across both slips; 1 per team per stat within a slip; no per-game cap;
8-pt model-above-market and 5-pt below drop; ESPN active, off injury report, played team last game; games not started."""
import json,math,sys,collections,urllib.request
sys.path.insert(0,'.')
sys.path.insert(0,'/workspace/master-betting/research/dabble_tracking/board')
import slip_estimator as se2
import assist_model as am,time
sys.path.insert(0,'/workspace/master-betting')
CB=json.load(open('/workspace/master-betting/data/iteration/cal_blend_v1.json'))
import math as _m
def lg(p): p=min(1-1e-6,max(1e-6,p)); return _m.log(p/(1-p))
def cal(p,m,side,lg_):
    a,b,c=CB['blend'][f"{'under' if side=='under' else 'over'}|{lg_}"]; return 1/(1+_m.exp(-(a+b*lg(p)+c*lg(m))))
POOL=json.load(open('/workspace/master-betting/research/dabble_tracking/dabble_offered_pool_2026-12-08.json'))['entries']
OFF={(e['player'],e['stat'],float(e['line']),e['side']):e for e in POOL}
BAN_P={'Taylor Hendricks','Kris Murray','Ryan Shea','Isaiah Stewart','Cedric Coward','Jerami Grant','Scotty Pippen Jr.'}
BAN_U={'Cam Spencer','Dyson Daniels','Onyeka Okongwu','Jalen Johnson'}
NOW=time.time()
UA={'User-Agent':'Mozilla/5.0'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
D='../../'; DAY='2026-12-08'
NO=json.load(open(D+'app_not_offered.json'))['entries']
HARD={'confirmed_not_offered','default_exclude_type','confirmed_label_mismatch'}
def not_offered(x):
    side='less' if x['side']=='under' else 'more'
    for e in NO:
        st=e.get('status')
        if st=='dtd_exclude':
            if e.get('date')==DAY and e.get('player')==x['player']: return st
            continue
        if st=='exclude_team':
            if e.get('date')==DAY and e.get('team')==x['team']: return st
            continue
        if st not in HARD: continue
        if e.get('league') not in (None,x['league']): continue
        if e.get('market') not in (None,x['raw_type']): continue
        if e.get('side') not in (None,'',side): continue
        if e.get('line') not in (None,'') and float(e['line'])!=float(x['line']): continue
        if e['player'] is None or e['player']==x['player']: return st
    return None
def pts05(x): return x['league']=='nhl' and x['raw_type']=='points' and x['side']=='under' and float(x['line'])==0.5
def tsk(x): return (x['league'],x['team'],x['stat'])
CORE={'nba':{'points','rebounds','assists','assists_points_rebounds','three-made'},'nhl':{'shots','points'}}
import os
OKM={'nba':{'points','rebounds','assists','threes','points_rebounds_assists','points_rebounds','rebounds_assists','points_assists'},'nhl':{'points','assists','shots_on_goal'}}
c=json.load(open('cands.json'))
json.dump(c,open('/tmp/cands_all_seen_cd.json','w'),indent=0); out=collections.Counter(); pool=[]
for x in c:
    if x['player'] in BAN_P or (x['player'] in BAN_U and x['side']=='under'): out['specialist_ban']+=1; continue
    if x['start_ts']<NOW+600: out['started']+=1; continue
    r=not_offered(x)
    if r: out['app_not_offered:'+r]+=1; continue
    x['lopsided']=x['opp_decimal']>=4.0 or x['novig']>=0.78
    if x['model_p'] is None:
        if x['lopsided']: out['no_model_lopsided']+=1; continue
        x['model_src']='none (no-vig only)'; x['p_est']=x['novig']; x['basis']='no-vig'; x['flag10']=False
    else:
        x['model_src']='cal_blend_v1 (model+Dabble no-vig; params not live-flagged)'
        x['p_est']=round(cal(x['model_p'],x['novig'],x['side'],x['league']),4); x['basis']='blend'
        x['flag10']=abs(x['model_p']-x['novig'])>0.10
    x['goals_less']=x['league']=='nhl' and x['raw_type']=='goals' and x['side']=='under'
    x['likely_missing']=pts05(x) or x['goals_less']
    if x['stat'] not in OKM.get(x['league'],set()): out['niche_market']+=1; continue
    if x['team']=='MEM': out['mem_team_avoided']+=1; continue
    _mm,_kk,_cc=se2.leg_multiplier(x['dabble_decimal'])
    x['mult_est'],x['mult_kind']=_mm,_kk
    if x['mult_kind']=='shield': out['shield']+=1; continue
    if x['mult_kind']=='boost': out['boost_skipped']+=1; continue
    _sd='less' if x['side']=='under' else 'more'
    _st=set([x['stat']]); _q=x['stat'].split('_')
    if len(_q)==3: _st.add('_'.join(reversed(_q)))
    if len(_q)==2: _st.add('_'.join(reversed(_q)))
    x['off']=next((OFF[(x['player'],st,float(x['line']),_sd)] for st in _st if (x['player'],st,float(x['line']),_sd) in OFF),None)
    x['rank_p']=x['p_est']+(0.01 if x['off'] and x['off']['offered']=='yes' else 0)-(0.15 if x['goals_less'] else 0.10 if x['likely_missing'] else 0)
    pool.append(x)
    json.dump(pool,open('/tmp/pool_cd.json','w'),indent=0)
rows=am.load()
teamdates=collections.defaultdict(set); played=collections.defaultdict(set)
for r in rows: teamdates[r['team']].add(r['date']); played[r['pid']].add(r['date'])
TM={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','UTAH':'UTA'}
pn={'nhl':{am.norm(p['display']):p for p in json.load(open(f'/workspace/master-betting/data/predictions/nhl_{DAY}.json'))['players'].values()}}
sb=json.load(open('sb_nba.json')); tid={c_['team']['abbreviation']:c_['team']['id'] for e in sb['events'] for c_ in e['competitions'][0]['competitors']}
cache={}
def nba_played(x):
    k=x['team']
    if k not in cache:
        r=get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid[k]}/roster"); a=r.get('athletes',[])
        if a and 'items' in a[0]: a=[i for g in a for i in g['items']]
        s=get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid[k]}/schedule")
        cache[k]=({am.norm(i['displayName']):i['id'] for i in a},max(e['date'] for e in s['events'] if e['competitions'][0]['status']['type']['completed']))
    ids,last=cache[k]; aid=ids.get(am.norm(x['player']))
    try:
        g=get(f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{aid}/gamelog")
        lp=max(v.get('gameDate') for v in g.get('events',{}).values())
    except Exception as ex: return False,dict(err=str(ex))
    return lp[:10]==last[:10],dict(athlete_id=aid,last_game_played=lp,team_last_game_utc=last)
def part(x):
    if x['league']=='nba': return nba_played(x)
    p=pn['nhl'].get(am.norm(x['player']))
    if not p: return False,dict(err='no id')
    i=int(p['athlete_id']); tn=TM.get(x['team'],x['team']); last=max(teamdates[tn]) if teamdates[tn] else None
    return bool(last and last in played[i]),dict(nhl_id=i,team_last_game=last)
pool.sort(key=lambda x:(-x['rank_p'],x['lopsided'],-x['p_est']))
elig=[]; seen=set()
for x in pool:
    if x['player'] in seen: continue
    ok,info=part(x)
    if not ok: out['not_played_team_last']+=1; continue
    x['part']=info; elig.append(x); seen.add(x['player'])   # best leg per player only
def fill(src,n):
    pick=[];taken=set()
    for x in src:
        if len(pick)==n: break
        if tsk(x) in taken: continue
        pick.append(x); taken.add(tsk(x))
    return pick
A=fill(elig,16); used={x['player'] for x in A}
B=fill([x for x in elig if x['player'] not in used],16); used|={x['player'] for x in B}
def backups(pick,k=4):
    res=[];tg=set()
    for x in elig:
        if len(res)==k: break
        if x['player'] in used or x['player'] in {r['player'] for r in res}: continue
        reps=[p['player'] for p in pick if tsk(x) not in {tsk(q) for q in pick if q is not p}]
        reps=[r for r in reps if r not in tg]
        if not reps: continue
        same=[p['player'] for p in pick if tsk(p)==tsk(x)]
        t=same[0] if same and same[0] not in tg else min(reps,key=lambda n:next(p['rank_p'] for p in pick if p['player']==n))
        xx=dict(x); xx['replaces']=[t]; res.append(xx); tg.add(t)
    return res
bA=backups(A); used|={x['player'] for x in bA}; bB=backups(B)
out=dict(out)
for nm,P,bk in (('A',A,bA),('B',B,bB)):
    print('==',nm,len(P),'joint',round(math.prod(x['p_est'] for x in P),5),'pts05',sum(x['likely_missing'] for x in P),'ge80',sum((x['model_p'] or 0)>=0.8 for x in P))
    for x in sorted(P,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['p_est']:.3f} m={x['model_p']} {x['basis']} nv={x['novig']} {x['start_pt']} {x['league']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} miss={x['likely_missing']}")
    for a in bk: print('ALT',a['p_est'],a['model_p'],a['player'],a['team'],a['raw_type'],a['line'],a['side'],a['start_pt'],'->',a['replaces'])
print(out,'elig',len(elig))
json.dump(dict(A=A,B=B,altsA=bA,altsB=bB,excluded=out,eligible=len(elig),elig=elig),open('pick_1530_CDx.json','w'),indent=1)

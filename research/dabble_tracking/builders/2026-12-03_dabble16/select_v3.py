"""Dec 3 v3: drop confirmed not-offered (incl. Lauzon points Less 0.5); deprioritize remaining NHL points Less 0.5 as unverified-and-likely-missing;
prefer NBA pts/reb/ast/PRA/3PM, NHL SOG, NHL points Less 1.5 or More when p_est is comparable (within 5 pts); no per-game/team cap; 1/player."""
import json,math,sys,collections,urllib.request,copy
sys.path.insert(0,'.')
import assist_model as am
UA={'User-Agent':'Mozilla/5.0'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
D='../../'
NO=json.load(open(D+'app_not_offered.json'))['entries']
HARD={'confirmed_not_offered','default_exclude_type'}
def not_offered(x):
    side='less' if x['side']=='under' else 'more'
    for e in NO:
        if e['league']!=x['league'] or e['market']!=x['raw_type'] or e['side']!=side or float(e['line'])!=float(x['line']): continue
        if e.get('status') not in HARD: continue
        if e['player'] is None or e['player']==x['player']: return e['status']
    return None
def is_pts_less_05(x):
    return x['league']=='nhl' and x['raw_type']=='points' and x['side']=='under' and float(x['line'])==0.5
CORE={'nba':{'points','rebounds','assists','assists_points_rebounds','three-made'},'nhl':{'shots','points'}}
c=json.load(open('cands.json')); out=collections.Counter(); pool=[]
for x in c:
    if x['raw_type'] not in CORE.get(x['league'],()): out['no_model_or_not_core']+=1; continue
    r=not_offered(x)
    if r: out['app_not_offered']+=1; continue
    if x['model_p'] is None: out['no_model']+=1; continue
    if x['gap']>=0.08: out['model_8plus_above_market']+=1; continue
    if x['gap']<=-0.05: out['model_5plus_below_market']+=1; continue
    x['model_src']='production model pmf (data/predictions/*_2026-12-03), raw, uncalibrated'
    x['p_est']=round((x['model_p']+x['novig'])/2,4)
    x['lopsided']=x['opp_decimal']>=4.0 or x['novig']>=0.78
    x['likely_missing']=is_pts_less_05(x)
    # Prefer offered-looking markets when p_est is comparable (5-pt band).
    x['rank_p']=x['p_est']-(0.05 if x['likely_missing'] else 0)
    pool.append(x)
rows=am.load()
teamdates=collections.defaultdict(set); played=collections.defaultdict(set)
for r in rows: teamdates[r['team']].add(r['date']); played[r['pid']].add(r['date'])
TM={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','UTAH':'UTA'}
pn={'nba':{am.norm(p['display']):p for p in json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-03.json'))['players'].values()},
    'nhl':{am.norm(p['display']):p for p in json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-03.json'))['players'].values()}}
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
# model>=80 first, then offered-looking over likely-missing when comparable, non-lopsided first, then p_est
pool.sort(key=lambda x:(-(x['model_p']>=0.80),-x['rank_p'],x['lopsided'],-x['p_est']))
pick=[];alts=[];pl=set()
for x in pool:
    if len(pick)>=16 and len(alts)>=10: break
    if x['player'] in pl: continue
    ok,info=part(x)
    if not ok: out['not_played_team_last']+=1; continue
    pl.add(x['player']); x['part']=info
    (pick if len(pick)<16 else alts).append(x)
out=dict(out)
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])):
    print(f"{x['p_est']:.3f} m={x['model_p']} nv={x['novig']} {x['start_pt']} {x['league']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} {x['dabble_decimal']}/{x['opp_decimal']} lop={x['lopsided']} miss={x['likely_missing']} {x['injury']}")
print('joint',round(math.prod(x['p_est'] for x in pick),5),len(pick),out,'games',len({x['espn_event'] for x in pick}),'pts_less_05',sum(x['likely_missing'] for x in pick),'ge80',sum(x['model_p']>=0.80 for x in pick))
for a in alts: print('ALT',a['p_est'],a['model_p'],a['player'],a['team'],a['short'],a['raw_type'],a['line'],a['side'],a['start_pt'],a['likely_missing'],a['lopsided'])
json.dump(dict(pick=pick,alts=alts,excluded=out,pool_size=len(pool)),open('pick_v3.json','w'),indent=1)

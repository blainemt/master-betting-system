"""Dec 3 v6: CAR back; Slavin/Nikishin as assists (not points); McBain pts Less 0.5 not offered;
Trenin + Tre Johnson DTD; prefer Eichel/Hughes pts Less 1.5 if model supports; pts Less 0.5 only to fill;
1 per player; 1 per team per stat; 16 + 4 named backups."""
import json,math,sys,collections,urllib.request
sys.path.insert(0,'.')
import assist_model as am
UA={'User-Agent':'Mozilla/5.0'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
D='../../'
NO=json.load(open(D+'app_not_offered.json'))['entries']
HARD={'confirmed_not_offered','default_exclude_type','confirmed_label_mismatch','dtd_exclude'}
ASSIST_OK={('Jaccob Slavin','CAR'),('Alexander Nikishin','CAR')}  # Blaine: these are assists markets in the app
# Blaine suggested these offered-looking sides; prefer if they pass model filters (still unverified)
PREFER={('Jack Hughes','NJ','points','under',1.5),('Jack Eichel','VGK','points','under',1.5)}
def not_offered(x):
    side='less' if x['side']=='under' else 'more'
    # type-level assists Less 0.5 exclude, except the two CAR players Blaine says are assists in the app
    if x['league']=='nhl' and x['raw_type']=='assists' and (x['player'],x['team']) in ASSIST_OK:
        # still drop if a player-level confirmed_not_offered exists (none expected)
        for e in NO:
            if e.get('status')=='confirmed_not_offered' and e.get('player')==x['player'] and e.get('market')=='assists' and e.get('side') in (None,side) and (e.get('line') in (None,'') or float(e['line'])==float(x['line'])):
                return e['status']
        return None
    for e in NO:
        if e.get('status')=='dtd_exclude' and e.get('player')==x['player']:
            return 'dtd_exclude'
        if e.get('status') not in HARD: continue
        if e.get('league') not in (None,x['league']): continue
        if e.get('market') not in (None,x['raw_type']): continue
        if e.get('side') not in (None,side) and e.get('side')!='': continue
        if e.get('line') not in (None,'') and float(e['line'])!=float(x['line']): continue
        if e['player'] is None or e['player']==x['player']: return e['status']
    return None
def is_pts_less_05(x):
    return x['league']=='nhl' and x['raw_type']=='points' and x['side']=='under' and float(x['line'])==0.5
def tsk(x):
    return (x['league'],x['team'],x['stat'])
CORE={'nba':{'points','rebounds','assists','assists_points_rebounds','three-made'},'nhl':{'shots','points','assists'}}
c=json.load(open('cands.json')); out=collections.Counter(); pool=[]
# attach NHL assist model
am_rows=am.load(); by,pri=am.fit(am_rows)
pos={r['pid']:r['pos'] for r in am_rows}
teamdates=collections.defaultdict(set); played=collections.defaultdict(set)
for r in am_rows: teamdates[r['team']].add(r['date']); played[r['pid']].add(r['date'])
TM={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','UTAH':'UTA'}
pred=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-03.json'))['players']
pid={am.norm(p['display']):int(p['athlete_id']) for p in pred.values()}
for x in c:
    if x['raw_type'] not in CORE.get(x['league'],()): out['no_model_or_not_core']+=1; continue
    # Slavin/Nikishin: do not take feed points (app labels them assists)
    if (x['player'],x['team']) in ASSIST_OK and x['raw_type']=='points':
        out['label_use_assists_not_points']+=1; continue
    r=not_offered(x)
    if r: out['app_not_offered:'+r]+=1; continue
    if x['league']=='nhl' and x['raw_type']=='assists' and x['side']=='under' and float(x['line'])==0.5:
        n=am.norm(x['player']); i=pid.get(n)
        if i and i in pos:
            p,lam,z,ng=am.p0(by,pri,i,pos[i])
            x['model_p']=round(p,4); x['gap']=round(p-x['novig'],4)
            x['model_src']=f'NHL box-score assist model (lambda={round(lam,3)}, n={ng} GP), walk-forward calibrated'
    if x['model_p'] is None: out['no_model']+=1; continue
    if x['gap']>=0.08: out['model_8plus_above_market']+=1; continue
    if x['gap']<=-0.05: out['model_5plus_below_market']+=1; continue
    if 'model_src' not in x:
        x['model_src']='production model pmf (data/predictions/*_2026-12-03), raw, uncalibrated'
    x['p_est']=round((x['model_p']+x['novig'])/2,4)
    x['lopsided']=x['opp_decimal']>=4.0 or x['novig']>=0.78
    x['likely_missing']=is_pts_less_05(x)
    x['preferred_side']= (x['player'],x['team'],x['raw_type'],x['side'],float(x['line'])) in PREFER
    # rank: model>=80, then preferred suggested sides, then offered-looking over pts Less 0.5 (5-pt band), then p_est
    x['rank_p']=x['p_est']-(0.05 if x['likely_missing'] else 0)+(0.03 if x['preferred_side'] else 0)
    pool.append(x)
pn={'nba':{am.norm(p['display']):p for p in json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-03.json'))['players'].values()},
    'nhl':{am.norm(p['display']):p for p in pred.values()}}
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
pool.sort(key=lambda x:(-(x['model_p']>=0.80),-x['preferred_side'],-x['rank_p'],x['lopsided'],-x['p_est']))
eligible=[]
for x in pool:
    if x['player'] in {e['player'] for e in eligible}: continue
    ok,info=part(x)
    if not ok: out['not_played_team_last']+=1; continue
    x['part']=info; eligible.append(x)
    if len(eligible)>=90: break
pick=[]; taken=set(); pl=set()
# first seat preferred sides that passed filters
for x in eligible:
    if not x['preferred_side']: continue
    if len(pick)==16: break
    k=tsk(x)
    if x['player'] in pl or k in taken: continue
    pick.append(x); pl.add(x['player']); taken.add(k)
for x in eligible:
    if len(pick)==16: break
    k=tsk(x)
    if x['player'] in pl or k in taken: continue
    pick.append(x); pl.add(x['player']); taken.add(k)
def can_replace(backup, drop):
    if backup['player']==drop['player']: return True
    if backup['player'] in {p['player'] for p in pick if p is not drop}: return False
    rest={tsk(p) for p in pick if p is not drop}
    return tsk(backup) not in rest
alts=[]; used_targets=set()
cands=[]
for x in eligible:
    if x in pick or x['player'] in pl: continue
    reps=[p['player'] for p in pick if can_replace(x,p)]
    if not reps: continue
    cands.append((x,reps))
cands.sort(key=lambda t: (0 if len(t[1])==1 else 1, -t[0]['rank_p'], t[0]['lopsided'], -t[0]['p_est']))
for x,reps in cands:
    if len(alts)==4: break
    target=reps[0]
    if target in used_targets:
        other=[r for r in reps if r not in used_targets]
        if not other: continue
        target=other[0]
    xx=dict(x); xx['replaces']=[target]; xx['conflicts_with']=[]
    alts.append(xx); used_targets.add(target)
out=dict(out)
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])):
    print(f"{x['p_est']:.3f} m={x['model_p']} nv={x['novig']} {x['start_pt']} {x['league']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} miss={x['likely_missing']} pref={x['preferred_side']}")
print('joint',round(math.prod(x['p_est'] for x in pick),5),len(pick),out,'games',len({x['espn_event'] for x in pick}),'pts_less_05',sum(x['likely_missing'] for x in pick),'ge80',sum(x['model_p']>=0.80 for x in pick),'pref',[x['player'] for x in pick if x['preferred_side']],'CAR',[x['player'] for x in pick if x['team']=='CAR'])
assert len(pick)==16 and len({tsk(x) for x in pick})==16 and len({x['player'] for x in pick})==16
assert not any(x['player'] in ('Jack McBain','Yakov Trenin','Tre Johnson','Jeremy Lauzon') for x in pick)
for a in alts:
    print('ALT',a['p_est'],a['model_p'],a['player'],a['team'],a['short'],a['raw_type'],a['line'],a['side'],a['start_pt'],'miss',a['likely_missing'],'replaces',a['replaces'])
json.dump(dict(pick=pick,alts=alts,excluded=out,pool_size=len(pool),eligible=len(eligible)),open('pick_v6.json','w'),indent=1)

"""Dec 10 Dabble 16 selection (merges 2026-12-09 select_1209.py NHL logic with 2026-12-08 select_1530.py NBA participation check).
Slate: NBA + NHL + NFL (TNF). Allowed main markets only: NBA points/rebounds/assists/2-3 stat combos/threes; NHL shots, points,
assists (More only; Less 0.5 type excluded); NFL rec/rush/pass yards, receptions, anytime TD (More). Rank on cal_blend_v1
(model + Dabble no-vig); NHL assists model = assist_model.py. NHL points Less 0.5 ranked -10 pts (unverified, likely missing).
>10-pt model/market gap: NHL -> TOI check (Dec 8 rule); NBA/NFL -> skipped (no role data wired). 1 leg/player; 1 leg per team per stat.
Active on ESPN, not on injury report (handled in build.py), played team's last game, not started."""
import json,math,sys,collections,time,urllib.request
sys.path.insert(0,'.'); import assist_model as am
CB=json.load(open('/workspace/master-betting/data/iteration/cal_blend_v1.json'))
def lg(p): p=min(1-1e-6,max(1e-6,p)); return math.log(p/(1-p))
def cal(p,m,side,l):
    a,b,c=CB['blend'][f"{side}|{l}"]; return 1/(1+math.exp(-(a+b*lg(p)+c*lg(m))))
NOW=time.time(); DAY='2026-12-17'
UA={'User-Agent':'Mozilla/5.0'}
import os,hashlib,time as _t
os.makedirs('espn_cache',exist_ok=True)
def get(u):
    fp='espn_cache/'+hashlib.md5(u.encode()).hexdigest()+'.json'
    if os.path.exists(fp): return json.load(open(fp))
    for i in range(5):
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30)); json.dump(d,open(fp,'w')); return d
        except Exception as ex:
            print('retry',i,u,ex); _t.sleep(2+2*i)
    raise RuntimeError('fetch failed '+u)
NO=json.load(open('../../app_not_offered.json'))['entries']
HARD={'confirmed_not_offered','default_exclude_type','confirmed_label_mismatch'}
CONF={(e['player'],e['market'],e['side'],float(e['line'])) for e in NO if e.get('status')=='confirmed_offered' and e.get('line') not in (None,'')}
def not_offered(x):
    side='less' if x['side']=='under' else 'more'
    for e in NO:
        st=e.get('status')
        if st in('dtd_exclude','exclude_team'):
            if e.get('date')==DAY and (e.get('player')==x['player'] or e.get('team')==x['team']): return st
            continue
        if st not in HARD: continue
        if e.get('league') not in (None,x['league']): continue
        if e.get('market') not in (None,x['raw_type'],x['stat']): continue
        if e.get('side') not in (None,'',side): continue
        if e.get('line') not in (None,'') and float(e['line'])!=float(x['line']): continue
        if e['player'] is None or e['player']==x['player']: return st
    return None
ALLOWED={'nba':{'points','rebounds','assists','assists_points_rebounds','assists_points','assists_rebounds','points_rebounds','three-made'},
 'nhl':{'shots','points','assists'},'nfl':{'receiving-yards','rushing-yards','passing-yards','receptions','anytime-touchdown'}}
TM={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','UTAH':'UTA'}
LAST=json.load(open('last_game.json'))
PN={am.norm(p['display']):p for p in json.load(open(f'/workspace/master-betting/data/predictions/nhl_{DAY}.json'))['players'].values()}
rows=am.load(); by,pri=am.fit(rows)
pid_toi=collections.defaultdict(list)
for r in rows: pid_toi[r['pid']].append(r)
def role(pid):
    g=sorted(pid_toi.get(pid,[]),key=lambda r:r['date'])
    if not g: return None
    l5=g[-5:]; return dict(games=len(g),last5_toi=round(sum(r['toi'] for r in l5)/len(l5),1),season_toi=round(sum(r['toi'] for r in g)/len(g),1),last5_pts=sum(r['pts'] for r in l5),last5_a=sum(r['a'] for r in l5),thru=g[-1]['date'])
SP={'nba':'basketball/nba','nfl':'football/nfl'}
tid={}
for l in SP:
    for e in json.load(open(f'sb_{l}.json'))['events']:
        for c_ in e['competitions'][0]['competitors']: tid[(l,c_['team']['abbreviation'])]=c_['team']['id']
cache={}
def espn_played(x):
    l=x['league']; k=(l,x['team'])
    if k not in cache:
        r=get(f"https://site.api.espn.com/apis/site/v2/sports/{SP[l]}/teams/{tid[k]}/roster"); a=r.get('athletes',[])
        if a and 'items' in a[0]: a=[i for g in a for i in g['items']]
        s=get(f"https://site.api.espn.com/apis/site/v2/sports/{SP[l]}/teams/{tid[k]}/schedule")
        cache[k]=({am.norm(i['displayName']):i['id'] for i in a},max(e['date'] for e in s['events'] if e['competitions'][0]['status']['type']['completed']))
    ids,last=cache[k]; aid=ids.get(am.norm(x['player']))
    try:
        g=get(f"https://site.web.api.espn.com/apis/common/v3/sports/{SP[l]}/athletes/{aid}/gamelog")
        lp=max(v.get('gameDate') for v in g.get('events',{}).values())
    except Exception as ex: return False,dict(err=str(ex))
    return lp[:10]==last[:10],dict(athlete_id=aid,last_game_played=lp,team_last_game_utc=last)
def nhl_played(x):
    lt=LAST.get(TM.get(x['team'],x['team'])); pp=PN.get(am.norm(x['player']))
    if not lt or not pp: return False,dict(err='no last game / id')
    pl=next((v for v in lt['played'].values() if v['id']==int(pp['athlete_id'])),None)
    if not pl or pl.get('toi') in (None,'00:00'): return False,dict(err='not in team last game')
    return True,dict(nhl_id=pl['id'],team_last_game=lt['date'],team_last_game_id=lt['game_id'],toi_last=pl['toi'],pos=pl['pos'])
c=json.load(open('cands.json')); out=collections.Counter(); pool=[]
for x in c:
    l=x['league']
    if x['raw_type'] not in ALLOWED.get(l,()): out['market_not_allowed:'+l+':'+x['raw_type']]+=1; continue
    if x['start_ts']<NOW+600: out['started']+=1; continue
    if x['raw_type']=='anytime-touchdown' and x['side']=='under': out['atd_less']+=1; continue
    if l=='nhl' and x['raw_type']=='assists' and x['side']=='under': out['nhl_assists_less_default_excluded']+=1; continue
    if x['league']=='nhl' and x['raw_type']=='points' and x['player'] in ('Jaccob Slavin','Alexander Nikishin'): out['label_mismatch_slavin_nikishin_feed_points']+=1; continue
    r=not_offered(x)
    if r: out['app_not_offered:'+r]+=1; continue
    x['lopsided']=x['opp_decimal']>=4.0 or x['novig']>=0.78
    pool.append(x)
# participation + models, in a rough pre-rank order so network checks stay bounded
pool.sort(key=lambda x:-x['novig'] if x['model_p'] is None else -(x['model_p']+x['novig'])/2)
checked={}; elig_all=[]
for x in pool:
    l=x['league']; key=(l,x['player'])
    if key not in checked: checked[key]=nhl_played(x) if l=='nhl' else espn_played(x)
    ok,info=checked[key]
    if not ok: out['not_in_team_last_game']+=1; continue
    x['part']={k:v for k,v in info.items() if k!='pos'}
    side='under' if x['side']=='under' else 'over'
    if l=='nhl':
        x['role']=role(info['nhl_id'])
        if x['raw_type']=='assists':
            p0,lam,z,n=am.p0(by,pri,info['nhl_id'],'D' if info['pos']=='defense' else 'F'); x['model_p']=round(1-p0,4); x['model_src']=f'assist_model.py (n={n} games, lam={lam:.2f})'
            x['gap']=round(x['model_p']-x['novig'],4)
        else: x['model_src']=f'data/predictions/nhl_{DAY}.json pmf'
    else: x['model_src']=f'data/predictions/{l}_{DAY}.json'
    if x['model_p'] is None:
        if x['lopsided']: out['no_model_lopsided']+=1; continue
        x['p_est']=x['novig']; x['basis']='no-vig'; x['flag10']=False; x['model_src']='none (Dabble no-vig only)'
    else:
        x['p_est']=round(cal(x['model_p'],x['novig'],side,l),4); x['basis']='cal_blend_v1'
        x['flag10']=abs(x['model_p']-x['novig'])>0.10
    x['pts05_less']=l=='nhl' and x['raw_type']=='points' and x['side']=='under' and float(x['line'])==0.5
    x['confirmed']=(x['player'],x['raw_type'],'less' if side=='under' else 'more',float(x['line'])) in CONF
    x['rank_p']=x['p_est']-(0.10 if x['pts05_less'] and not x['confirmed'] else 0)
    if x['flag10']:
        ro=x.get('role') or {}
        lean_more=(x['model_p']>x['novig'])==(side=='over'); d=(ro.get('last5_toi',0)-ro.get('season_toi',0))
        x['gap_check']=f"model {x['model_p']:.0%} vs market {x['novig']:.0%}"+(f"; TOI last5 {ro.get('last5_toi')} vs season {ro.get('season_toi')}" if ro else '; no role data')
        x['gap_explained']=bool(ro) and ((d>=1.5 and lean_more) or (d<=-1.5 and not lean_more))
        if not x['gap_explained']: out['gap10_unexplained']+=1; x['skipped_gap']=True
        elif x['model_p']<x['novig']: out['gap10_model_against_side']+=1; x['skipped_gap']=True
    if not x.get('skipped_gap'): elig_all.append(x)
json.dump([dict(player=x['player'],team=x['team'],m=x['raw_type'],line=x['line'],side=x['side'],model=x['model_p'],nv=x['novig'],p=x['p_est'],gap=x.get('gap_check')) for x in pool if x.get('flag10')],open('gap_flags_new.json','w'),indent=1)
elig_all.sort(key=lambda x:(-x['rank_p'],-x['p_est']))
def tsk(x): return (x['league'],x['team'],x['stat'])
pick=[];taken=set();used=set()
for x in elig_all:
    if len(pick)==16: break
    if x['player'] in used or tsk(x) in taken: continue
    pick.append(x); taken.add(tsk(x)); used.add(x['player'])
alts=[];au=set()
def add(x,reps):
    xx=dict(x); xx['replaces']=reps; alts.append(xx); au.add(x['player'])
for p in pick:
    if p['pts05_less'] or p['flag10']:
        r=next((x for x in elig_all if x['player'] not in used|au and tsk(x)==tsk(p)),None)
        if r: add(r,[p['player']])
seen_ts=collections.Counter(tsk(a) for a in alts)
for x in elig_all:
    if len(alts)>=6: break
    if x['player'] in used or x['player'] in au or seen_ts[tsk(x)]: continue
    same=[p['player'] for p in pick if tsk(p)==tsk(x)]
    reps=same if same else [min(pick,key=lambda p:p['rank_p'])['player']]
    add(x,reps); seen_ts[tsk(x)]+=1
out=dict(out)
print('picked',len(pick),'ge80 model',sum((x['model_p'] or 0)>=0.8 for x in pick),'p_est>=.8',sum(x['p_est']>=0.8 for x in pick),'joint',math.prod(x['p_est'] for x in pick))
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['p_est']:.3f} m={x['model_p']} nv={x['novig']} {x['basis']} {x['start_pt']} {x['league']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} dec={x['dabble_decimal']}/{x['opp_decimal']} pts05={x['pts05_less']} flag10={x['flag10']} inj={x['injury']}")
for a in alts: print('ALT',a['p_est'],a['model_p'],a['novig'],a['league'],a['player'],a['team'],a['raw_type'],a['line'],a['side'],a['start_pt'],'->',a['replaces'])
print(out,'elig',len(elig_all))
json.dump(dict(slip=pick,alts=alts,excluded=out,eligible=len(elig_all)),open('pick_old_rank.json','w'),indent=1,default=str)

json.dump(elig_all,open('elig_all.json','w'),default=str)
print('ELIG',len(elig_all))

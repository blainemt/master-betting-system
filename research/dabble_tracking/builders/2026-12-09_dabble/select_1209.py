"""Dec 9 Dabble 16 selection (adapted from 2026-12-08 select_1530.py). Slate = 3 NHL games (no NBA, no NFL/CFB today).
Allowed: NHL shots on goal, points, assists (assists More only; Less 0.5 type excluded). Goals/saves/blocked shots: no app
evidence for NHL sides -> excluded. Rank on cal_blend_v1 (model + Dabble no-vig); NHL assists model = assist_model.py
(shrunk Poisson/zero-rate) incl. boxes through Dec 8. NHL points Less 0.5 ranked -10 pts (unverified, likely missing).
>10-pt model/market gap: flag + TOI/role check; skipped unless the TOI data explains it. 1 leg/player; 1 leg per team per stat."""
import json,math,sys,collections,time
sys.path.insert(0,'.'); import assist_model as am
CB=json.load(open('/workspace/master-betting/data/iteration/cal_blend_v1.json'))
def lg(p): p=min(1-1e-6,max(1e-6,p)); return math.log(p/(1-p))
def cal(p,m,side,l):
    a,b,c=CB['blend'][f"{side}|{l}"]; return 1/(1+math.exp(-(a+b*lg(p)+c*lg(m))))
NOW=time.time(); DAY='2026-12-09'
NO=json.load(open('../../app_not_offered.json'))['entries']
HARD={'confirmed_not_offered','default_exclude_type','confirmed_label_mismatch'}
CONF={(e['player'],e['market'],e['side'],float(e['line'])) for e in NO if e.get('status')=='confirmed_offered'}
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
ALLOWED={'shots','points','assists'}
TM={'SJ':'SJS','LA':'LAK','NJ':'NJD'}
LAST=json.load(open('last_game.json'))
PN={am.norm(p['display']):p for p in json.load(open(f'/workspace/master-betting/data/predictions/nhl_{DAY}.json'))['players'].values()}
rows=am.load(); by,pri=am.fit(rows)
pid_toi=collections.defaultdict(list)
for r in rows: pid_toi[r['pid']].append(r)
def role(pid):
    g=sorted(pid_toi.get(pid,[]),key=lambda r:r['date'])
    if not g: return None
    l5=g[-5:]; return dict(games=len(g),last5_toi=round(sum(r['toi'] for r in l5)/len(l5),1),season_toi=round(sum(r['toi'] for r in g)/len(g),1),last5_pts=sum(r['pts'] for r in l5),last5_a=sum(r['a'] for r in l5),thru=g[-1]['date'])
c=json.load(open('cands.json')); out=collections.Counter(); pool=[]
for x in c:
    if x['raw_type'] not in ALLOWED: out['market_not_allowed_or_no_app_evidence:'+x['raw_type']]+=1; continue
    if x['start_ts']<NOW+600: out['started']+=1; continue
    r=not_offered(x)
    if r: out['app_not_offered:'+r]+=1; continue
    lt=LAST[TM.get(x['team'],x['team'])]; pp=PN.get(am.norm(x['player']))
    pl=next((dict(v,name=k) for k,v in lt['played'].items() if pp and v['id']==int(pp['athlete_id'])),None)
    if not pl or pl.get('toi') in (None,'00:00'): out['not_in_team_last_game']+=1; continue
    x['part']=dict(nhl_id=pl['id'],team_last_game=lt['date'],team_last_game_id=lt['game_id'],toi_last=pl['toi'])
    x['role']=role(pl['id'])
    if x['raw_type']=='assists':
        if x['side']!='over': out['assists_less']+=1; continue
        pos='D' if pl['pos']=='defense' else 'F'
        p0,lam,z,n=am.p0(by,pri,pl['id'],pos); x['model_p']=round(1-p0,4); x['model_src']=f'assist_model.py (n={n} games, lam={lam:.2f})'
        x['gap']=round(x['model_p']-x['novig'],4)
    else: x['model_src']='data/predictions/nhl_2026-12-09.json pmf (nhl-p0-cv-selected)'
    side='under' if x['side']=='under' else 'over'
    if x['model_p'] is None:
        x['p_est']=x['novig']; x['basis']='no-vig'; x['flag10']=False
    else:
        x['p_est']=round(cal(x['model_p'],x['novig'],side,'nhl'),4); x['basis']='cal_blend_v1'
        x['flag10']=abs(x['model_p']-x['novig'])>0.10
    x['pts05_less']=x['raw_type']=='points' and x['side']=='under' and float(x['line'])==0.5
    x['confirmed']=(x['player'],x['raw_type'],'less' if x['side']=='under' else 'more',float(x['line'])) in CONF
    x['rank_p']=x['p_est']-(0.10 if x['pts05_less'] and not x['confirmed'] else 0)
    if x['flag10']:
        ro=x['role'] or {}
        # explained only if recent TOI moved >=1.5 min in the direction of the model's lean (more ice -> more output)
        lean_more=(x['model_p']>x['novig'])==(side=='over'); d=(ro.get('last5_toi',0)-ro.get('season_toi',0))
        x['gap_check']=f"model {x['model_p']:.0%} vs market {x['novig']:.0%}; TOI last5 {ro.get('last5_toi')} vs season {ro.get('season_toi')}"
        x['gap_explained']=bool(ro) and ((d>=1.5 and lean_more) or (d<=-1.5 and not lean_more))
        if not x['gap_explained']: out['gap10_unexplained']+=1; x['skipped_gap']=True
        elif x['model_p']<x['novig']: out['gap10_model_against_side']+=1; x['skipped_gap']=True
    pool.append(x)
json.dump([dict(player=x['player'],team=x['team'],m=x['raw_type'],line=x['line'],side=x['side'],model=x['model_p'],nv=x['novig'],p=x['p_est'],gap=x.get('gap_check')) for x in pool if x.get('flag10')],open('gap_flags.json','w'),indent=1)
elig_all=[x for x in pool if not x.get('skipped_gap')]
elig_all.sort(key=lambda x:(-x['rank_p'],-x['p_est']))
best={}; 
for x in elig_all: best.setdefault(x['player'],[]).append(x)
def tsk(x): return (x['team'],x['stat'])
# greedy fill: 16 legs, 1 per player, 1 per team-stat
pick=[];taken=set();used=set()
for x in elig_all:
    if len(pick)==16: break
    if x['player'] in used or tsk(x) in taken: continue
    pick.append(x); taken.add(tsk(x)); used.add(x['player'])
# backups: (1) a same team-stat replacement for every unverified-likely-missing / flagged leg, (2) best remaining legs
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
print('picked',len(pick),'ge80',sum((x['model_p'] or 0)>=0.8 for x in pick),'p_est>=.8',sum(x['p_est']>=0.8 for x in pick),'joint',math.prod(x['p_est'] for x in pick))
for x in sorted(pick,key=lambda x:(x['start_ts'],x['short'])): print(f"{x['p_est']:.3f} m={x['model_p']} nv={x['novig']} {x['start_pt']} {x['short']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} dec={x['dabble_decimal']} pts05={x['pts05_less']} flag10={x['flag10']}")
for a in alts: print('ALT',a['p_est'],a['model_p'],a['novig'],a['player'],a['team'],a['raw_type'],a['line'],a['side'],a['start_pt'],'->',a['replaces'])
print(out,'elig',len(elig_all),'players',len(best))
json.dump(dict(slip=pick,alts=alts,excluded=out,eligible=len(elig_all)),open('pick_1209.json','w'),indent=1,default=str)

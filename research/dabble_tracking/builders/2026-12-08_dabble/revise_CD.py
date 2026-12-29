import json,math,sys,copy
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'../../board'); import slip_estimator as se
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
d=json.load(open('pick_1530_CDx.json')); E_=d['elig']
LBL={'threes':'3-pointers made','points':'points','shots_on_goal':'shots on goal','assists':'assists','rebounds':'rebounds','points_rebounds_assists':'points+rebounds+assists','points_rebounds':'points+rebounds','rebounds_assists':'rebounds+assists','points_assists':'points+assists'}
def find(p,stat=None):
    r=[x for x in E_ if x['player']==p and (stat is None or x['stat']==stat)]
    assert len(r)==1,(p,len(r)); return r[0]
def leg(x):
    o=x.get('off'); ver=o is not None and o.get('offered')=='yes'; fl=[]
    if x['basis']=='no-vig': fl.append('no model: no-vig only')
    if x.get('flag10'): fl.append(f"model {x['model_p']*100:.0f}% vs market {x['novig']*100:.0f}% differ by >10 pts")
    return dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],stat_label=LBL.get(x['stat'],x['stat']),line=x['line'],side='less' if x['side']=='under' else 'more',game=x['game'],short=x['short'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],blend_p=x['p_est'],basis=x['basis'],model_p=x['model_p'],market_novig_p=x['novig'],market_source='Dabble no-vig (no Kalshi player-prop price located)',multiplier=x['mult_est'],tag=x['mult_kind'],offer_status='verified in app screenshot' if ver else 'feed-inferred',flags=fl,decimal=x['dabble_decimal'])
PLAN={'C':dict(out=['Aaron Wiggins','Zuby Ejiofor','Jayson Tatum'],inn=['Cutter Gauthier','Roman Josi','Pavel Zacha']),
      'D':dict(out=['Nickeil Alexander-Walker','Corey Kispert','Payton Pritchard'],inn=['Brandon Montour','Matthew Tkachuk','Jake Neighbours'])}
res={}
for nm in 'CD':
    s=json.load(open(D/'slips'/f'2026-12-08_dabble{nm}_1530.json'))
    old=copy.deepcopy(s)
    keep=[l for l in s['legs'] if l['player'] not in PLAN[nm]['out']]
    removed=[l for l in s['legs'] if l['player'] in PLAN[nm]['out']]
    assert len(removed)==3
    new=[leg(find(p)) for p in PLAN[nm]['inn']]
    for l in new:
        if l['player']=='Cutter Gauthier': l['flags'].append('added 3:4x revision (NHL standard)')
    s['legs']=keep+new
    if nm=='C':
        for l in s['legs']:
            if l['player']=='Claude Giroux': l['flags'].append('CAUTION: vs Dostal; no comparable standard NHL replacement available (Gauthier is weaker, 49.6% vs 51.6%)')
    s['legs']=sorted(s['legs'],key=lambda l:(l['league']!='nhl',l['start_ts'],l['short'],-l['blend_p']))
    res[nm]=(s,removed,new)
# checks
allp={nm:{l['player'] for l in res[nm][0]['legs']} for nm in 'CD'}
assert not (allp['C']&allp['D']), allp['C']&allp['D']
for nm in 'CD':
    L=res[nm][0]['legs']; assert len(L)==16 and len({l['player'] for l in L})==16
    assert len({(l['league'],l['team'],l['stat']) for l in L})==16,'team-stat dup '+nm
    assert all(l['tag']=='standard' for l in L)
    assert not any(l['player']=='Ryan Shea' for l in L)
    for g in {l['game'] for l in L if l['league']=='nba'}:
        n=sum(1 for l in L if l['game']==g and l['side']=='less'); print(nm,g,'NBA less legs:',n); assert n<=2
    pts=[l for l in L if l['league']=='nhl' and l['stat']=='points']
    for a in pts:
        for b in pts:
            if a is not b and a['team']==b['team'] and a['side']!=b['side']: print('TEAMMATE PTS LESS/MORE',a['player'],b['player'])
log=[]
for nm in 'CD':
    s,removed,new=res[nm]
    est=se.estimate_slip([l['multiplier'] for l in s['legs']]); j=math.prod(l['blend_p'] for l in s['legs'])
    s['estimate']=est; s['joint_p_blend_independent']=round(j,6); s['revised_at']=now.isoformat()
    s['revision']=dict(note=f"revised {now:%-I:%M} PM after preflight",removed=[dict(player=l['player'],team=l['team'],stat=l['stat_label'],line=l['line'],side=l['side']) for l in removed],added=[dict(player=l['player'],team=l['team'],stat=l['stat_label'],line=l['line'],side=l['side']) for l in new],
      rules='correlation_rules.json DP2: max 2 NBA less legs per game per slip; DP3: no teammate points less+more; lean NHL. Pre-flight removals (ATL usage/role shift). NHL points U0.5 legs (Ekholm/Dobson/Theodore/Ekblad) are 0.5x shields in the feed, so not used.')
    alts=[a for a in s['alternates'] if a['player'] not in {l['player'] for l in s['legs']}]
    if nm=='C':
        alts=[a for a in alts if a['player'] not in ('Derrick White','Kingston Flemings','Keldon Johnson')]
        for p,st,rep in (('Evan Bouchard','assists','Sidney Crosby'),('Travis Konecny','points','Matt Boldy')):
            l=leg(find(p,st)); l['replaces']=rep; alts.append(l)
    else:
        alts=[a for a in alts if a['player'] in ('Martin Necas',)]
        for p,st,rep in (('Carter Verhaeghe','points','Sam Reinhart'),('Jake Neighbours',None,None)):
            pass
        for p,st,rep in (('Josi-skip',None,None),): pass
        for p,st,rep in (('Evan Bouchard','assists','Evgeni Malkin'),):
            l=leg(find(p,st)); l['replaces']=rep; alts.append(l)
    # avoid backups shared across slips: Bouchard listed in both -> drop from D, give Konecny
    if nm=='D':
        alts=[a for a in alts if a['player']!='Evan Bouchard']
        l=leg(find('Travis Konecny','points')); l['replaces']='Morgan Frost'; alts.append(l)
    s['alternates']=alts[:4]
    (D/'slips'/f'2026-12-08_dabble{nm}_1530.json').write_text(json.dumps(s,indent=1)+'\n')
    def fmt(l):
        p=f"{l['blend_p']*100:.1f}% {'blend' if l['basis']=='blend' else 'no-vig'}"
        return f"- {l['player']} ({l['team']}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · {p} · {l['tag']} {l['multiplier']}x (decimal {l['decimal']}) · {l['offer_status']}"+((' · FLAGS: '+' | '.join(l['flags'])) if l['flags'] else '')
    M=[f"> **Revised {now:%-I:%M} PM after preflight**",'',f'# Dabble slip {nm} — Dec 8, bigger-payout standard-line version (revised)',f"Not placed; extra slip alongside A/B. 16 legs, all standard 1.0x. Est 16/16 payout ~{est['estimate']:,.0f}x. Joint (independent) {j:.4%}.",
       'Swaps: '+'; '.join(f"{r['player']} ({r['stat_label']} {r['side']} {r['line']:g}) → {n['player']} ({n['stat_label']} {n['side']} {n['line']:g})" for r,n in zip(removed,new)),
       'Rules: max 2 NBA Less legs per game; no teammate points Less+More; lean NHL.','']
    g=None
    for l in s['legs']:
        if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
        M.append(fmt(l))
    M+=['','Backups:']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {a['replaces']}" for a in s['alternates']]
    (D/'slips'/f'2026-12-08_dabble{nm}_1530.md').write_text('\n'.join(M)+'\n')
    print('\n'.join(M)); print('payout',est['estimate'],'joint',j)
# picks_log
lines=open(D/'picks_log.jsonl').read().splitlines()
out=[]; marked=0
for ln in lines:
    try: e=json.loads(ln)
    except: out.append(ln); continue
    for nm in 'CD':
        if e.get('slip_id')==f'2026-12-08_dabble{nm}_1530' and e.get('player') in PLAN[nm]['out'] and not e.get('replaced'):
            e['replaced']=True; e['replaced_at']=now.isoformat(); e['replaced_reason']='preflight 3:4x PM revision: ATL usage/role shift (Dort/McCollum out) and NBA-less correlation cap'; e['superseded']=True
            marked+=1
    out.append(json.dumps(e))
for nm in 'CD':
    s,removed,new=res[nm]
    for i,l in enumerate(new,1):
        out.append(json.dumps(dict(frozen_at=now.isoformat(),slip_id=f'2026-12-08_dabble{nm}_1530',leg=None,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=l['multiplier'],multiplier_tag=l['tag'],line_source='api.dabble.com public feed ('+l['offer_status']+')',model_p=l['model_p'],market_novig_p=l['market_novig_p'],p_est=l['blend_p'],p_basis=l['basis'],added_in_revision=f"revised {now:%-I:%M} PM after preflight")))
open(D/'picks_log.jsonl','w').write('\n'.join(out)+'\n')
print('marked',marked)

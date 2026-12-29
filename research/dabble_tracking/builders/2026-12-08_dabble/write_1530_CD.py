import json,math,sys,collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'../../board'); import slip_estimator as se
import assist_model as am
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
d=json.load(open('pick_1530_CDx.json'))
rows=am.load(); byp=collections.defaultdict(list)
for r in rows: byp[r['pid']].append(r)
LBL={'threes':'3-pointers made','points':'points','shots_on_goal':'shots on goal','assists':'assists','rebounds':'rebounds','points_rebounds_assists':'points+rebounds+assists','points_rebounds':'points+rebounds','rebounds_assists':'rebounds+assists','points_assists':'points+assists'}
def role(x):
    if x['league']!='nhl': return 'NBA: no recent-log check pulled (time); NBA Specialist note used for availability'
    pid=(x['part'] or {}).get('nhl_id'); g=sorted(byp.get(pid,[]),key=lambda r:r['date'])
    if not g: return 'no recent game log found'
    l5=g[-5:]; t5=sum(r['toi'] for r in l5)/len(l5); ts=sum(r['toi'] for r in g)/len(g); p5=sum(r['pts'] for r in l5)
    return f"role check (box data thru {g[-1]['date']}): last-5 TOI {t5:.1f} min vs season {ts:.1f}; last-5 points {p5}; "+('role stable' if abs(t5-ts)<=1.5 else 'ROLE SHIFT, TOI changed')
def leg(x):
    o=x.get('off'); fl=[]
    if x['basis']=='no-vig': fl.append('no model: no-vig only')
    if x.get('flag10'): fl.append(f"model {x['model_p']*100:.0f}% vs market {x['novig']*100:.0f}% differ by >10 pts; {role(x)}")
    ver = o is not None and o.get('offered')=='yes'
    return dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],stat_label=LBL.get(x['stat'],x['stat']),line=x['line'],side='less' if x['side']=='under' else 'more',game=x['game'],short=x['short'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],blend_p=x['p_est'],basis=x['basis'],model_p=x['model_p'],market_novig_p=x['novig'],market_source='Dabble no-vig (no Kalshi player-prop price located)',multiplier=x['mult_est'],tag=x['mult_kind'],offer_status='verified in app screenshot' if ver else 'feed-inferred',flags=fl,decimal=x['dabble_decimal'])
def fmt(l):
    p=f"{l['blend_p']*100:.1f}% {'blend' if l['basis']=='blend' else 'no-vig'}"
    return f"- {l['player']} ({l['team']}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · {p} · {l['tag']} {l['multiplier']}x (decimal {l['decimal']}) · {l['offer_status']}"+((' · FLAGS: '+' | '.join(l['flags'])) if l['flags'] else '')
sids={nm:f"2026-12-08_dabble{nm}_1530" for nm in 'CD'}
log=[]
for src,nm in (('A','C'),('B','D')):
    legs=sorted([leg(x) for x in d[src]],key=lambda l:(l['league']!='nhl',l['start_ts'],l['short'],-l['blend_p']))
    alts=[]
    for a in d['alts'+src]:
        l=leg(a); l['replaces']=a['replaces'][0]; alts.append(l)
    est=se.estimate_slip([l['multiplier'] for l in legs]); j=math.prod(l['blend_p'] for l in legs)
    sid=sids[nm]
    slip=dict(slip_id=sid,date='2026-12-08',title=f"Dec 8 Dabble slip {nm} (bigger-payout, standard-line only; {'best' if nm=='C' else 'next-best'} blend legs in standard pool)",size=16,mode='hedge',cohort='delivered',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),extra_slip_alongside=['2026-12-08_dabbleA_1530','2026-12-08_dabbleB_1530'],paired_slip=sids['D' if nm=='C' else 'C'],
      probability_label='cal_blend_v1 blend (params live=false); unvalidated vs app',joint_p_blend_independent=round(j,6),estimate=est,legs=legs,alternates=alts,excluded_counts=d['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),
      pool_note='Standard-only pool (estimator 1.0x tag): best blend is ~53%; boost sides (1.1x+) top out ~47% blend so were skipped. Standard-line legs are near coin flips.')
    (D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
    M=[f'# Dabble slip {nm} — Dec 8, bigger-payout standard-line version',f"Built {now:%-I:%M %p} PT; not placed; extra slip alongside A/B (A/B not superseded). 16 legs, all standard 1.0x. Est 16/16 payout ~{est['estimate']:,.0f}x. Joint (independent) {j:.4%}.",'Ranked on cal_blend_v1 blend of model + Dabble no-vig; no-model legs labeled no-vig.','']
    g=None
    for l in legs:
        if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
        M.append(fmt(l))
    M+=['','Backups:']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {a['replaces']}" for a in alts]
    (D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
    for i,l in enumerate(legs,1): log.append(json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=l['multiplier'],multiplier_tag=l['tag'],line_source='api.dabble.com public feed ('+l['offer_status']+')',model_p=l['model_p'],market_novig_p=l['market_novig_p'],p_est=l['blend_p'],p_basis=l['basis'])))
    print('\n'.join(M)); print({k:est[k] for k in('estimate','high','shields','boosts','product')})
open(D/'picks_log.jsonl','a').write('\n'.join(log)+'\n')

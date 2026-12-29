import json,math,sys,collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'../../board'); import slip_estimator as se
import assist_model as am
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
d=json.load(open('pick_1530.json'))
rows=am.load(); byp=collections.defaultdict(list)
for r in rows: byp[r['pid']].append(r)
LBL={'three-made':'3-pointers made','steals':'steals','blocks':'blocks','points':'points','shots':'shots on goal','assists':'assists','rebounds':'rebounds'}
def mult(x):
    o=x.get('off')
    if o: return o['est_multiplier'],o['kind'],('verified in app screenshot' if o['offered']=='yes' else 'feed-inferred')
    m,k,c=se.leg_multiplier(x['dabble_decimal']); return m,k,'feed-inferred'
def role(x):
    if x['league']!='nhl': return 'NBA: see NBA Specialist note (no recent-log pull in time)'
    pid=(x['part'] or {}).get('nhl_id'); g=sorted(byp.get(pid,[]),key=lambda r:r['date'])
    if not g: return 'no recent game log found'
    l5=g[-5:]; t5=sum(r['toi'] for r in l5)/len(l5); ts=sum(r['toi'] for r in g)/len(g); p5=sum(r['pts'] for r in l5)
    return f"role check (box data thru {g[-1]['date']}): last-5 TOI {t5:.1f} min vs season {ts:.1f}; last-5 points {p5}; "+('role stable' if abs(t5-ts)<=1.5 else 'ROLE SHIFT, TOI changed')
def leg(x):
    m,k,c=mult(x); fl=[]
    if x['basis']=='no-vig': fl.append('no model: no-vig only')
    if x.get('flag10'): fl.append(f"model {x['model_p']*100:.0f}% vs market {x['novig']*100:.0f}% differ by >10 pts; {role(x)}")
    if x['team']=='MEM': fl.append('MEM: check Coward/Grant/Pippen status at ~3:45 PM PT')
    return dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],stat_label=LBL.get(x['raw_type'],x['raw_type']),line=x['line'],side='less' if x['side']=='under' else 'more',game=x['game'],short=x['short'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],blend_p=x['p_est'],basis=x['basis'],model_p=x['model_p'],market_novig_p=x['novig'],market_source='Dabble no-vig (no Kalshi player-prop price located)',multiplier=m,tag=k,offer_status=c,flags=fl,decimal=x['dabble_decimal'],event_id=x['espn_event'])
def fmt(l): 
    p=f"{l['blend_p']*100:.1f}% {'blend' if l['basis']=='blend' else 'no-vig'}"
    return f"- {l['player']} ({l['team']}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · {p} · {l['tag']} {l['multiplier']}x · {l['offer_status']}"+((' · FLAGS: '+' | '.join(l['flags'])) if l['flags'] else '')
sids={}
for nm in 'AB': sids[nm]=f"2026-12-08_dabble{nm}_1530"
log=[]
for nm in 'AB':
    legs=sorted([leg(x) for x in d[nm]],key=lambda l:(l['league']!='nhl',l['start_ts'],l['short'],-l['blend_p']))
    alts=[]
    for a in d['alts'+nm]:
        l=leg(a); l['replaces']=a['replaces'][0]; alts.append(l)
    est=se.estimate_slip([l['multiplier'] for l in legs])
    j=math.prod(l['blend_p'] for l in legs)
    sid=sids[nm]
    slip=dict(slip_id=sid,date='2026-12-08',title=f"Dec 8 Dabble slip {nm} 3:30 PM ({'best' if nm=='A' else 'next-best'} blend legs)",size=16,mode='hedge',cohort='delivered',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),supersedes=f'2026-12-08_dabble{nm}_1350',paired_slip=sids['B' if nm=='A' else 'A'],
      probability_label='cal_blend_v1 blend (params live=false; applied by formula as instructed); unvalidated vs app',joint_p_blend_independent=round(j,6),estimate=est,legs=legs,alternates=alts,excluded_counts=d['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),
      limitations=['No Kalshi player-prop prices found: market input = Dabble no-vig.','cal_blend_v1 live=false (gate failed on 3 Nov nights); formula applied per instruction.','Multipliers are feed-inferred (log-linear fit) unless verified in screenshot; shield payouts are a bracket.','NHL has no leg verified in app.'])
    (D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
    M=[f'# Dabble slip {nm} — Dec 8, 3:30 PM PT build',f"Built {now:%-I:%M %p} PT; not placed. 16 legs. Est payout ~{est['estimate']:,.0f}x (all-hit; bracket up to {est['high']:,.0f}x if shields floor at 0.7x). Multiplier product {est['product']:.3f}, base {est['base_all_hit']:,.0f}x. Joint (independent) {j:.4%}.",'Ranked on cal_blend_v1 blend of model + Dabble no-vig (Kalshi prop prices not available); no-model legs shown as no-vig.','']
    g=None
    for l in legs:
        if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
        M.append(fmt(l))
    M+=['','Backups:']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {a['replaces']}" for a in alts]
    M+=['','Excluded: Ryan Shea; NBA Specialist bans (Spencer/Daniels/Okongwu/J. Johnson unders, I. Stewart, Coward/Grant/Pippen, MEM-dependent Hendricks & K. Murray); app_not_offered; started games.']
    (D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
    for i,l in enumerate(legs,1): log.append(json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=l['multiplier'],multiplier_tag=l['tag'],line_source='api.dabble.com public feed ('+l['offer_status']+')',model_p=l['model_p'],market_novig_p=l['market_novig_p'],p_est=l['blend_p'],p_basis=l['basis'])))
    print('\n'.join(M)); print(est)
# supersede 1350
for nm in 'AB':
    p=D/'slips'/f'2026-12-08_dabble{nm}_1350.json'; s=json.load(open(p))
    s.update(superseded=True,superseded_by=sids[nm],superseded_at=now.isoformat(),superseded_reason='Blaine 3:30 PM PT rebuild: rank on cal_blend_v1 blend, NBA/NHL specialist exclusions (Shea out, Spencer/Daniels/Okongwu/Johnson unders, Stewart, MEM-dependent legs). Not graded (exclude_from_grading).',exclude_from_grading=True)
    p.write_text(json.dumps(s,indent=1)+'\n')
    m=D/'slips'/f'2026-12-08_dabble{nm}_1350.md'
    m.write_text(m.read_text()+f"\n## SUPERSEDED\nSuperseded at {now:%-I:%M %p} PT Dec 8 by {sids[nm]} (cal_blend ranking plus specialist exclusions). Kept for the record; excluded from nightly grading.\n")
open(D/'picks_log.jsonl','a').write('\n'.join(log)+'\n')

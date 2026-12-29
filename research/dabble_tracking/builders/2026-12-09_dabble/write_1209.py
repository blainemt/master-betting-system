import json,math,sys,collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'../../board'); import slip_estimator as se
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
d=json.load(open('pick_1209.json')); LT={o['leg_type']:o for o in json.load(open('legtype_cum.json'))}
LBL={'points':'points','shots':'shots on goal','assists':'assists'}
def ltkey(x): return f"nhl {x['stat']} {'less' if x['side']=='under' else 'more'} {float(x['line']):g}"
def leg(x):
    m,k,c=se.leg_multiplier(x['dabble_decimal']); fl=['feed-only, unverified']
    if x['pts05_less']: fl.append('NHL points Less 0.5: unverified and likely missing in app; ranked -10 pts; use backup if absent')
    if x['flag10']: fl.append(f"model/market gap >10 pts ({x['gap_check']}); kept because TOI change explains it in the model's direction")
    if x['basis']=='no-vig': fl.append('no model: no-vig only')
    g=round((x['model_p']-x['novig'])*100,1) if x['model_p'] is not None else None
    return dict(player=x['player'],team=x['team'],league='nhl',stat=x['stat'],dabble_raw_type=x['raw_type'],market='PROP:player_'+x['stat'],stat_label=LBL[x['raw_type']],line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',
        game=x['game'],short=x['short'],event_id=x['espn_event'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],
        p_est=x['p_est'],probability_label='cal_blend_v1 (model + Dabble no-vig; params live=false)',model_p=x['model_p'],model_src=x['model_src'],market_novig_p=x['novig'],market_source='Dabble public feed no-vig (no Kalshi/book player-prop price; Odds API unavailable)',
        gap_model_minus_market_pts=g,dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],est_multiplier=m,multiplier_tag=k,multiplier_confidence=c,
        app_availability='feed-only, unverified in app',app_offer_verified=False,injury_at_delivery=x['injury'],participation=x['part'],role=x['role'],flags=fl,
        dabble_board=dict(fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id']))
legs=sorted([leg(x) for x in d['slip']],key=lambda l:(l['start_ts'],l['short'],-l['p_est']))
alts=[]
for a in d['alts']: l=leg(a); l['replaces']=a['replaces']; alts.append(l)
est=se.estimate_slip([l['est_multiplier'] for l in legs]); j=math.prod(l['p_est'] for l in legs)
ge80m=sum((l['model_p'] or 0)>=0.8 for l in legs); ge80p=sum(l['p_est']>=0.8 for l in legs)
types=collections.Counter(ltkey_ for ltkey_ in (f"nhl {l['stat']} {l['side']} {l['line']:g}" for l in legs))
check=[dict(leg_type=t,legs_today=n,**{k:LT[t][k] for k in ('graded','observed','mean_p_est','z','flagged')} if t in LT else dict(graded=0,observed=None,mean_p_est=None,z=None,flagged=False)) for t,n in types.items()]
sid=f"2026-12-09_dabble16_{now:%H%M}"
slip=dict(slip_id=sid,date='2026-12-09',title='Dec 9 Dabble 16 (3-game NHL-only slate; feed-only, unverified in app)',size=16,mode='hedge',cohort='delivered',sport='nhl',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),
  board_fetched_at='2026-12-09T10:5x PT (api.dabble.com public feed)',joint_p_est_independent=round(j,7),estimate=est,legs_ge80_model=ge80m,legs_ge80_p_est=ge80p,earliest_start_pt=legs[0]['start_pt'],
  leg_type_check=dict(rule='flag for cap (max 4 legs) only if n>=30 graded and observed more than 1.5 SE below mean p_est',scope='delivered non-superseded slips Nov 28..Dec 8 (builders/2026-12-09_dabble/legtype_cum.json)',today=check,flagged=[c['leg_type'] for c in check if c['flagged']],cap_applied=False),
  concentration_note='All 16 legs are NHL props from 3 games (6 teams): treat this slip as ONE correlated bet, not 16 independent ones. No NBA/NFL/CFB games today.',
  alternates=alts,excluded_counts=d['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),legs=legs,
  limitations=['Slate is 3 NHL games; app rule 1 leg per team per stat leaves 18 slots (6 teams x shots/points/assists), so 16 legs forces weak assists-More legs.',
   'No leg verified in app; every leg feed-only, unverified. Multipliers are feed-inferred (log-linear fit), shields bracketed.',
   'Goals, saves and blocked shots excluded (no app evidence for NHL sides; goals Less excluded by standing orders). NHL assists Less 0.5 excluded by type.',
   'cal_blend_v1 live=false; applied by formula as on Dec 8. NHL assists model is assist_model.py (shrunk Poisson/zero-rate), not the production pmf.'])
(D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
def fmt(l): return f"- {l['player']} ({l['team']}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · est {l['p_est']*100:.0f}% (model {l['model_p']*100:.0f}% vs market {l['market_novig_p']*100:.0f}%, gap {l['gap_model_minus_market_pts']:+.1f}) · est {l['est_multiplier']}x {l['multiplier_tag']} · "+' | '.join(l['flags'])
M=[f'# Dabble 16 — Wed Dec 9 2026 ({now:%-I:%M %p} PT build)',f"Not placed. 3-game NHL-only slate. Earliest start {legs[0]['start_pt']}. Legs at/above 80% model: {ge80m}. Joint (independent) {j:.4%}; treat as one correlated bet. Est payout ~{est['estimate']:,.0f}x all-hit (bracket up to {est['high']:,.0f}x).",'Ranked on cal_blend_v1 (model + Dabble no-vig).','']
g=None
for l in legs:
    if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
    M.append(fmt(l))
M+=['','Backups:']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {', '.join(a['replaces'])}" for a in alts]
M+=['','Leg-type check (cumulative, delivered non-superseded slips):']+[f"- {c['leg_type']} ({c['legs_today']} today): n={c['graded']}, observed {c['observed']}, mean est {c['mean_p_est']}, z={c['z']}, flagged {'yes' if c['flagged'] else 'no'}" for c in check]
M+=['','Note: all 16 legs are NHL props from 3 games — one correlated bet.','Excluded: '+', '.join(f'{k} {v}' for k,v in d['excluded'].items())]
(D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
log=[json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport='nhl',game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=l['est_multiplier'],multiplier_tag=l['multiplier_tag'],line_source='api.dabble.com public feed (feed-only, unverified)',model_p=l['model_p'],market_novig_p=l['market_novig_p'],p_est=l['p_est'],p_basis='cal_blend_v1')) for i,l in enumerate(legs,1)]
open(D/'picks_log.jsonl','a').write('\n'.join(log)+'\n')
print(sid); print('\n'.join(M))

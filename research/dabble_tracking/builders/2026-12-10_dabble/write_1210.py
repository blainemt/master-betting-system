import json,math,sys,collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'../../board'); import slip_estimator as se
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
d=json.load(open('pick_1210.json')); LT={o['leg_type']:o for o in json.load(open('legtype_cum.json'))}
LBL={'points':'points','shots':'shots on goal','assists':'assists','rebounds':'rebounds','three-made':'3-pointers made','assists_points_rebounds':'pts+reb+ast','assists_points':'pts+ast','assists_rebounds':'reb+ast','points_rebounds':'pts+reb','receiving-yards':'receiving yards','rushing-yards':'rushing yards','passing-yards':'passing yards','receptions':'receptions','anytime-touchdown':'anytime TD'}
def ltkey(x): return f"nhl {x['stat']} {'less' if x['side']=='under' else 'more'} {float(x['line']):g}"
def leg(x):
    m,k,c=se.leg_multiplier(x['dabble_decimal']); fl=['feed-only, unverified']
    if x['pts05_less']: fl.append('NHL points Less 0.5: unverified and likely missing in app; ranked -10 pts; use backup if absent')
    if x['flag10']: fl.append(f"model/market gap >10 pts ({x['gap_check']}); kept because TOI change explains it in the model's direction")
    if x['basis']=='no-vig': fl.append('no model: no-vig only')
    g=round((x['model_p']-x['novig'])*100,1) if x['model_p'] is not None else None
    return dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],dabble_raw_type=x['raw_type'],market='PROP:player_'+x['stat'],stat_label=LBL[x['raw_type']],line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',
        game=x['game'],short=x['short'],event_id=x['espn_event'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],
        p_est=x['p_est'],probability_label='cal_blend_v1 (model + Dabble no-vig; params live=false)',model_p=x['model_p'],model_src=x['model_src'],market_novig_p=x['novig'],market_source='Dabble public feed no-vig (no Kalshi/book player-prop price; Odds API unavailable)',
        gap_model_minus_market_pts=g,dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],est_multiplier=m,multiplier_tag=k,multiplier_confidence=c,
        app_availability='feed-only, unverified in app',app_offer_verified=False,injury_at_delivery=x['injury'],participation=x['part'],role=x.get('role'),flags=fl,
        dabble_board=dict(fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id']))
TYP=collections.Counter(f"{x['league']} {x['stat']}" for x in d['slip']); top=TYP.most_common(1)[0]
CONC=f"{top[1]} of 16 legs are {top[0]} (across {len({x['game'] for x in d['slip']})} games): that block is largely one correlated bet; mixed NBA/NHL otherwise."
legs=sorted([leg(x) for x in d['slip']],key=lambda l:(l['start_ts'],l['short'],-l['p_est']))
alts=[]
for a in d['alts']: l=leg(a); l['replaces']=a['replaces']; alts.append(l)
est=se.estimate_slip([l['est_multiplier'] for l in legs]); j=math.prod(l['p_est'] for l in legs)
ge80m=sum((l['model_p'] or 0)>=0.8 for l in legs); ge80p=sum(l['p_est']>=0.8 for l in legs)
types=collections.Counter(ltkey_ for ltkey_ in (f"{l['league']} {l['stat']} {l['side']} {l['line']:g}" for l in legs))
check=[dict(leg_type=t,legs_today=n,**{k:LT[t][k] for k in ('graded','observed','mean_p_est','z','flagged')} if t in LT else dict(graded=0,observed=None,mean_p_est=None,z=None,flagged=False)) for t,n in types.items()]
sid=f"2026-12-10_dabble16_{now:%H%M}"
slip=dict(slip_id=sid,date='2026-12-10',title='Dec 10 Dabble 16 (NBA + NHL; feed-only, unverified in app)',size=16,mode='hedge',cohort='delivered',sport='nba+nhl',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),
  board_fetched_at='2026-12-10 ~10:55 AM PT (api.dabble.com public feed)',joint_p_est_independent=round(j,7),estimate=est,legs_ge80_model=ge80m,legs_ge80_p_est=ge80p,earliest_start_pt=legs[0]['start_pt'],
  leg_type_check=dict(rule='flag for cap (max 4 legs) only if n>=30 graded and observed more than 1.5 SE below mean p_est',scope='delivered non-superseded slips Nov 28..Dec 9 (builders/2026-12-10_dabble/legtype_cum.json)',today=check,flagged=[c['leg_type'] for c in check if c['flagged']],cap_applied=False),
  concentration_note=CONC,
  alternates=alts,excluded_counts=d['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),legs=legs,
  limitations=['Big slate (NBA + NHL + 1 NFL); ranking capped to the top ~90 players by pre-rank to bound participation checks. No NFL leg made the top 16.',
   'No leg verified in app; every leg feed-only, unverified. Multipliers are feed-inferred (log-linear fit), shields bracketed.',
   'NHL goals/saves/blocked shots, NBA steals/blocks/double-doubles excluded (not core main markets). NHL assists Less 0.5 excluded by type. NBA/NFL legs with >10-pt model/market gap skipped (no role data wired).',
   'cal_blend_v1 live=false; applied by formula as on Dec 8. NHL assists model is assist_model.py (shrunk Poisson/zero-rate), not the production pmf.'])
(D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
def fmt(l): return f"- {l['player']} ({l['team']}, {l['league'].upper()}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · est {l['p_est']*100:.0f}% (model {l['model_p']*100:.0f}% vs market {l['market_novig_p']*100:.0f}%, gap {l['gap_model_minus_market_pts']:+.1f}) · est {l['est_multiplier']}x {l['multiplier_tag']} · "+' | '.join(l['flags'])
M=[f'# Dabble 16 — Thu Dec 10 2026 ({now:%-I:%M %p} PT build)',f"Not placed. NBA + NHL slate. Earliest start {legs[0]['start_pt']}. Legs at/above 80% model: {ge80m}. Joint (independent) {j:.4%}; treat as one correlated bet. Est payout ~{est['estimate']:,.0f}x all-hit (bracket up to {est['high']:,.0f}x).",'Ranked on cal_blend_v1 (model + Dabble no-vig).','']
g=None
for l in legs:
    if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
    M.append(fmt(l))
M+=['','Backups:']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {', '.join(a['replaces'])}" for a in alts]
M+=['','Leg-type check (cumulative, delivered non-superseded slips):']+[f"- {c['leg_type']} ({c['legs_today']} today): n={c['graded']}, observed {c['observed']}, mean est {c['mean_p_est']}, z={c['z']}, flagged {'yes' if c['flagged'] else 'no'}" for c in check]
M+=['','Note: '+CONC,'Excluded: '+', '.join(f'{k} {v}' for k,v in d['excluded'].items())]
(D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
log=[json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=l['est_multiplier'],multiplier_tag=l['multiplier_tag'],line_source='api.dabble.com public feed (feed-only, unverified)',model_p=l['model_p'],market_novig_p=l['market_novig_p'],p_est=l['p_est'],p_basis='cal_blend_v1')) for i,l in enumerate(legs,1)]
open(D/'picks_log.jsonl','a').write('\n'.join(log)+'\n')
print(sid); print('\n'.join(M))

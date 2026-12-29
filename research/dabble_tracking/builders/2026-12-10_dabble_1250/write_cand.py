import json,math,sys,collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/dabble_tracking/board'); import slip_estimator as se
import cand as c
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
F1_START,F1_END=open('fetch_start1.txt').read().strip(),open('fetch_end1.txt').read().strip()
F2_START,F2_END=open('../y2/fetch_start.txt').read().strip(),open('../y2/fetch_end.txt').read().strip()
QT=F2_END
L=json.load(open('pick_cand.json'))
K=lambda x:(x['player'],x['raw_type'],float(x['line']),x['side'])
BK=[(('Jake Guentzel','points',1.5,'under'),'Clayton Keller'),(('Matt Boldy','points',1.5,'under'),'Quinn Hughes'),(('John Carlson','shots',1.5,'over'),'Jeremiah Fears'),(('Cameron Johnson','three-made',2.5,'under'),'Julian Strawther')]
byp={(x['player'],x['raw_type'],float(x['line']),x['side']):x for x in c.POOL}
alts=[]
for b,r in BK:
    x=dict(byp[b]); x['replaces']=[r]
    S=[y for y in L if y['player']!=r]+[x]
    assert len({y['player'] for y in S})==16 and max(collections.Counter((y['team'],y['stat']) for y in S).values())==1 and se.estimate_slip([y['m'] for y in S])['estimate']>=1.0
    alts.append(x)
R=json.load(open('../y2/rows.json')); idx={(r['league'],r['player'],r['raw_type'],float(r['line']),r['fixture_id']):r for r in R if not r['period']}
LT={q['leg_type']:q for q in json.load(open('legtype_cum.json'))}
LBL={'points':'points','shots':'shots on goal','assists':'assists','rebounds':'rebounds','three-made':'3-pointers made'}
def topt(s): return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).strftime('%-I:%M:%S %p PT')
def leg(x):
    r=idx[(x['league'],x['player'],x['raw_type'],float(x['line']),x['fixture_id'])]
    s='over' if x['side']=='over' else 'under'; d=r[s+'_price']; od=r[('under' if s=='over' else 'over')+'_price']
    m,k,cf=se.leg_multiplier(d); upd=r[s+'_upd']
    assert m==x['m'], (x['player'],m,x['m'])
    fl=['board-confirmed on the public Dabble feed at fetch 2 (same side and line; not verified in the app)']
    if cf!='fit_screenshot_range': fl.append(f'multiplier {m}x is extrapolated; check the tag in the app')
    if abs(d-x['dabble_decimal'])>1e-9: fl.append(f"decimal moved {x['dabble_decimal']} -> {d} between fetch 1 and fetch 2 (multiplier unchanged at {m}x)")
    if x['league']=='nba': fl.append('NBA: no TOI/minutes role data wired; >10-pt model/market gaps skipped, none flagged here')
    g=round((x['model_p']-x['novig'])*100,1)
    return dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],dabble_raw_type=x['raw_type'],market='PROP:player_'+x['stat'],stat_label=LBL[x['raw_type']],line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',
        game=x['game'],short=x['short'],event_id=x['espn_event'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],
        p_est=x['p_est'],blend_p=x['p_est'],p_basis='blend',probability_label='cal_blend_v1 (model + Dabble no-vig; params live=false)',model_p=x['model_p'],model_src=x['model_src'],market_novig_p=x['novig'],market_source='Dabble public feed no-vig (no Kalshi/book player-prop price; Odds API unavailable)',
        gap_model_minus_market_pts=g,dabble_decimal_at_delivery=d,dabble_opp_decimal_at_delivery=od,dabble_decimal_fetch1=x['dabble_decimal'],est_multiplier=m,multiplier_tag=k,multiplier_confidence=cf,
        ev_per_leg_p_times_mult=round(x['p_est']*m,4),
        app_availability='feed-only (confirmed on fresh public feed), unverified in app',app_offer_verified=False,board_confirmed_fresh_feed=True,injury_at_delivery=x['injury'],participation=x['part'],role=x.get('role'),flags=fl,
        dabble_board=dict(fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=r[s+'_sel'],price_id=r[s+'_pid']),
        price_last_changed=upd,price_last_changed_pt=topt(upd),quote_ts=QT)
legs=sorted([leg(x) for x in L],key=lambda l:(l['league']!='nhl',l['start_ts'],l['short'],l['team'],l['stat']))
alt_legs=[]
for a in alts: l=leg(a); l['replaces']=a['replaces']; alt_legs.append(l)
est=se.estimate_slip([l['est_multiplier'] for l in legs]); j=math.prod(l['p_est'] for l in legs)
ev=j*est['estimate']; evh=j*est['high']
# recompute multiplier/est from fresh-feed decimals already asserted equal to selection multipliers
old=json.load(open(D/'slips/2026-12-10_dabble16_1054.json')); jo=old['joint_p_est_independent']; eo=old['estimate']
o12=json.load(open(D/'slips/2026-12-10_dabble16_1240.json'))
# starting slips and swaps
A=json.load(open('pick_old_rank.json'))['slip']
for x in A: x['m']=se.leg_multiplier(x['dabble_decimal'])[0]
START=c.solve(0.0)
def lbl(x): return f"{x['player']} {x['raw_type']} {x['side']} {x['line']:g} ({x['p_est']:.1%}, {x['m']}x)"
def swapdiff(S,F):
    ks={K(x) for x in S}; kf={K(x) for x in F}
    return dict(out=[lbl(x) for x in S if K(x) not in kf],into=[lbl(x) for x in F if K(x) not in ks])
sA=c.summ(A) if False else None
def stats(S):
    ms=[x['m'] for x in S]; e=se.estimate_slip(ms); jj=math.prod(x['p_est'] for x in S)
    return dict(joint=round(jj,8),all_hit_est=e['estimate'],high=e['high'],ev=round(jj*e['estimate'],6),ev_high=round(jj*e['high'],6),min_p=round(min(x['p_est'] for x in S),4),less=sum(x['side']=='under' for x in S),more=sum(x['side']=='over' for x in S),nhl=sum(x['league']=='nhl' for x in S))
swA=swapdiff(A,L); swS=swapdiff(START,L)
import cand2 as c2
opt={}
opt['A_final_floor062_est1']=dict(desc='CHOSEN: max joint p with every leg p_est>=0.62 and all-hit estimate>=1.0x',**stats(L),min_p_leg=min(l['player'] for l in [] ) if False else None)
O2=c.solve(0.62,None); opt['B_floor062_no_payout_constraint']=dict(desc='max joint p, every leg >=0.62, no payout constraint (shield-only; est<1.0x)',**stats(O2),legs=[lbl(x) for x in O2])
O3=c.solve(0.0,1.0); opt['C_floor060_est1']=dict(desc='max joint p with est>=1.0x and no explicit floor (optimum lands at min leg 0.614)',**stats(O3),legs=[lbl(x) for x in O3])
O4=c2.solve_min_swap(0.0); opt['D_fewest_swaps_est1']=dict(desc='fewest swaps from the starting slip reaching 1.0x (2 swaps; one boost leg at p 0.459)',**stats(O4),swaps=swapdiff(START,O4),swap_count=2)
O5=c2.solve_min_swap(0.62); opt['E_fewest_swaps_floor062_est1']=dict(desc='fewest swaps with floor 0.62 (same 9 swaps as chosen)',**stats(O5))
opt['START_no_threes_more']=dict(desc='1054-style start on the fresh board with NBA threes More 0.5 dropped (max joint, no payout constraint, no explicit floor)',**stats(START),legs=[lbl(x) for x in START])
opt['START_1054_style_raw']=dict(desc='pure p_est ranking on the fresh board (same as 1054 method) incl. 5 NBA threes More 0.5 legs; shows what the new rules change',**stats(A),legs=[lbl(x) for x in A])
cen_all=collections.Counter(); 
for x in c.POOL:
    if x['p_est']>=0.62: cen_all[x['m']]+=1
sid=f"2026-12-10_dabble16_{now:%H%M}"
less=sum(l['side']=='less' for l in legs); more=16-less; nh=sum(l['league']=='nhl' for l in legs)
types=collections.Counter(f"{l['league']} {l['stat']} {l['side']} {l['line']:g}" for l in legs)
check=[dict(leg_type=t,legs_today=n,**({k:LT[t][k] for k in ('graded','observed','mean_p_est','z','flagged')} if t in LT else dict(graded=0,observed=None,mean_p_est=None,z=None,flagged=False))) for t,n in types.items()]
games={l['game'] for l in legs}|{a['game'] for a in alt_legs}
fx=[]
for lg in ('nba','nhl'):
    for e in json.load(open(f'../y2/raw_{lg}.json'))['data']:
        if e['name'] in games:
            ups=[p['updated'] for p in e['prices']]
            fx.append(dict(game=e['name'],start=e['advertisedStart'],fixture_updated=e['updated'],prices=len(ups),price_min_updated_pt=topt(min(ups)),price_max_updated_pt=topt(max(ups))))
slip=dict(slip_id=sid,date='2026-12-10',title='Dec 10 Dabble 16 payout-constrained candidate (NHL + NBA; HELD FOR REVIEW)',size=16,mode='hedge',cohort='held_for_review',held_for_review=True,delivered=False,exclude_from_grading=True,
  hold_note='Held for Grok Bot review; not delivered to Blaine; not in picks_log.jsonl. 1054 and 1240 are NOT marked superseded. If adopted: set cohort=delivered, remove exclude_from_grading, append picks_log rows.',
  provenance_label='provenance: blend not live',candidate_of='2026-12-10_dabble16_1054',
  sport='nba+nhl',speculative=True,placed_status='NOT placed',built_at=now.isoformat(),
  board_fetched_at=F2_END,board_fetch_started_at=F2_START,board_source='api.dabble.com public feed (builders copy /tmp/dab1300; repo builder caches untouched)',
  selection_feed=dict(fetch_started=F1_START,fetch_finished=F1_END,note='selection ran on this feed; every leg and backup re-confirmed (same side and line, still priced) on fetch 2'),
  quote_ts=QT,joint_p_est_independent=round(j,8),estimate=est,ev_all_hit_estimate=round(ev,6),ev_all_hit_high_bracket=round(evh,6),
  constraints_met=dict(p_floor_062=min(l['p_est'] for l in legs)>=0.62,min_leg_p_est=min(l['p_est'] for l in legs),all_hit_estimate_ge_1x=est['estimate']>=1.0),
  less_more_split=dict(less=less,more=more),
  vs_prior=dict(joint_1054=jo,all_hit_est_1054=eo['estimate'],high_1054=eo['high'],ev_1054=round(jo*eo['estimate'],6),ev_1054_high=round(jo*eo['high'],6),
     joint_1240=o12['joint_p_est_independent'],all_hit_est_1240=o12['estimate']['estimate'],ev_1240=o12['ev_all_hit_estimate']),
  swaps_from_start=dict(from_start_no_threes_more=swS,from_1054_style_raw=swA),
  options=opt,
  selection_method=dict(start='1054-style: rank on cal_blend_v1 p_est (model + Dabble no-vig) across the whole fresh board; NBA threes More 0.5 dropped as a type',
     objective='maximize sum(log p_est) (joint hit probability) via scipy.milp, with payout as a constraint (estimate>=1.0x via sum(log multiplier)), not the objective',
     constraints=['exactly 16 legs','1 leg per player','1 leg per team per stat (app rule)','p_est>=0.62 per leg','all-hit estimate (board/slip_estimator.py) >=1.0x','no NBA threes More 0.5','NBA less legs <=2 per game','no NHL points Less 0.5, NHL assists Less 0.5, NHL goals, or NFL','model_p present on every leg (no UNMODELED)','no sport quota'],
     note='All sides with p_est>=0.62 are shields (0.5x or 0.6x); no boosts or standard 1.0x legs exist at that level. The 1.0x constraint is met by swapping 0.5x shields for 0.6x shields, not boosts.',
     p_est_ge_062_multiplier_census=dict(cen_all)),
  leg_type_check=dict(rule='flag for cap only if n>=30 graded and observed more than 1.5 SE below mean p_est',scope='delivered non-superseded slips Nov 28..Dec 9 (builders/2026-12-10_dabble/legtype_cum.json)',today=check,flagged=[q['leg_type'] for q in check if q['flagged']],cap_applied=False),
  concentration_note=f"{nh} NHL + {16-nh} NBA legs across {len({l['game'] for l in legs})} games; {less} Less / {more} More. the 7 NBA legs are 6 three-pointer Less 1.5 plus 1 rebounds Less 4.5, one per game across 7 games (all unders); NHL legs are points and shots, up to 2 per game.",
  alternates=alt_legs,excluded_counts=json.load(open('pick_old_rank.json'))['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),legs=legs,
  feed_timestamps=dict(fetch_started=F2_START,fetch_finished=F2_END,per_fixture=fx,note='price_last_changed is the feed price record `updated` field'),
  limitations=['Feed carries decimal prices only; there is no multiplier/boost field. Multipliers are inferred by board/slip_estimator.py (log-linear fit to screenshot sides); every decimal here sits inside the screenshot-verified 1.47-1.67 range. Check each tag in the app.',
   'Estimator multiplies shields (pure product); its high bracket floors every shield at 0.7x (23.3x here). Observed 2-pick shield payouts did not follow the product, so trust neither figure; the 1.14x estimate is a bracket low end, not a quote.',
   'No leg verified in the app. Every leg is a shield (0.5x or 0.6x); no boosts exist at p_est>=0.62.',
   'cal_blend_v1 live=false; blend applied by formula. NBA legs have no TOI/minutes role data. Legs without a >10-pt gap: none flagged.',
   'EV = joint p (independent) x all-hit estimate; hedge payouts for 12-15 hits are not modeled; legs from the same game and NBA unders are correlated, so the independent joint is approximate.'])
(D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
def fmt(l): return f"- {l['player']} ({l['team']}, {l['league'].upper()}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · est {l['p_est']*100:.1f}% (model {l['model_p']*100:.0f}% vs market {l['market_novig_p']*100:.0f}%, gap {l['gap_model_minus_market_pts']:+.1f}) · {l['est_multiplier']}x {l['multiplier_tag']} (decimal {l['dabble_decimal_at_delivery']}) · on fresh feed {QT[11:19]}"
M=[f"# Dabble 16 — Thu Dec 10 2026 ({now:%-I:%M %p} PT payout-constrained candidate) — HELD FOR REVIEW",'provenance: blend not live','Held for Grok Bot review; not delivered; 1054 and 1240 not superseded.',
 f"Not placed. Earliest start {legs[0]['start_pt']}. Joint (independent) {j:.4%}; est all-hit {est['estimate']:.3f}x (high bracket {est['high']:.1f}x); EV = {ev:.5f} (high bracket {evh:.4f}). Every leg p_est >= {min(l['p_est'] for l in legs):.3f} (floor 0.62 met); 1.0x met. Less/More {less}/{more}.",
 f"1054: joint {jo:.4%}, est {eo['estimate']}x, EV {jo*eo['estimate']:.5f}. 1240: joint {o12['joint_p_est_independent']:.4%}, est {o12['estimate']['estimate']:.0f}x.",
 f"Fresh feed fetched {F2_START[11:19]}–{F2_END[11:19]} PT (quote_ts on every leg; selection feed {F1_START[11:19]}–{F1_END[11:19]}). Multipliers are inferred from feed decimals by slip_estimator.py.",'']
g=None
for l in legs:
    if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
    M.append(fmt(l))
M+=['','Backups (each confirmed on the fresh feed; swapping any one in keeps the slip >=1.0x):']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {', '.join(a['replaces'])}" for a in alt_legs]
M+=['','Swaps from the 1054-style start (NBA threes More dropped): '+'; '.join(swS['out'])+'  =>  '+'; '.join(swS['into'])]
M+=['','Options:']+[f"- {k}: joint {v['joint']:.4%}, est {v['all_hit_est']}x (high {v['high']}x), EV {v['ev']:.5f}, min p {v['min_p']}, Less/More {v['less']}/{v['more']} — {v['desc']}" for k,v in opt.items()]
M+=['','Leg-type check:']+[f"- {q['leg_type']} ({q['legs_today']} today): n={q['graded']}, observed {q['observed']}, mean est {q['mean_p_est']}, z={q['z']}, flagged {'yes' if q['flagged'] else 'no'}" for q in check]
M+=['','Limitations: '+' '.join(slip['limitations'])]
(D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
print(sid); print('\n'.join(M)); print(json.dumps(est))

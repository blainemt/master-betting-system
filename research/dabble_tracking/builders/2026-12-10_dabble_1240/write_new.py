import json,math,sys,collections,os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/dabble_tracking/board'); import slip_estimator as se
import opt_new as o
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
F1_START,F1_END='2026-12-10T12:31:38-08:00','2026-12-10T12:31:49-08:00'   # selection feed
F2_START,F2_END=open('../y2/fetch_start.txt').read().strip(),open('../y2/fetch_end.txt').read().strip()  # confirmation feed (quote_ts)
QT=F2_END
P=json.load(open('pick_1230.json'))
R=json.load(open('../y2/rows.json')); idx={(r['league'],r['player'],r['raw_type'],float(r['line']),r['fixture_id']):r for r in R if not r['period']}
LT={q['leg_type']:q for q in json.load(open('legtype_cum.json'))}
LBL={'points':'points','shots':'shots on goal','assists':'assists','rebounds':'rebounds','three-made':'3-pointers made'}
def topt(s): return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).strftime('%-I:%M:%S %p PT')
def leg(x):
    r=idx[(x['league'],x['player'],x['raw_type'],float(x['line']),x['fixture_id'])]
    s='over' if x['side']=='over' else 'under'; d=r[s+'_price']; od=r[('under' if s=='over' else 'over')+'_price']
    m,k,c=se.leg_multiplier(d); upd=r[s+'_upd']
    fl=['board-confirmed on the public Dabble feed at fetch 2 (not verified in the app)']
    if c!='fit_screenshot_range': fl.append(f'multiplier {m}x is interpolated from the log-linear fit (decimal {d} sits between screenshot-verified ranges); check the tag in the app')
    if abs(d-x['dabble_decimal'])>1e-9: fl.append(f"decimal moved {x['dabble_decimal']} -> {d} between fetch 1 and fetch 2 (est multiplier {se.leg_multiplier(x['dabble_decimal'])[0]}x -> {m}x)")
    if x['league']=='nba': fl.append('NBA: no TOI/minutes role data wired; >10-pt model/market gaps skipped, none flagged here')
    g=round((x['model_p']-x['novig'])*100,1)
    return dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],dabble_raw_type=x['raw_type'],market='PROP:player_'+x['stat'],stat_label=LBL[x['raw_type']],line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',
        game=x['game'],short=x['short'],event_id=x['espn_event'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],
        p_est=x['p_est'],blend_p=x['p_est'],p_basis='blend',probability_label='cal_blend_v1 (model + Dabble no-vig; params live=false)',model_p=x['model_p'],model_src=x['model_src'],market_novig_p=x['novig'],market_source='Dabble public feed no-vig (no Kalshi/book player-prop price; Odds API unavailable)',
        gap_model_minus_market_pts=g,dabble_decimal_at_delivery=d,dabble_opp_decimal_at_delivery=od,dabble_decimal_fetch1=x['dabble_decimal'],est_multiplier=m,multiplier_tag=k,multiplier_confidence=c,
        ev_per_leg_p_times_mult=round(x['p_est']*m,4),
        app_availability='feed-only (confirmed on fresh public feed), unverified in app',app_offer_verified=False,board_confirmed_fresh_feed=True,injury_at_delivery=x['injury'],participation=x['part'],role=x.get('role'),flags=fl,
        dabble_board=dict(fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=r[s+'_sel'],price_id=r[s+'_pid']),
        price_last_changed=upd,price_last_changed_pt=topt(upd),quote_ts=QT)
legs=sorted([leg(x) for x in P['slip']],key=lambda l:(l['league']!='nhl',l['start_ts'],l['short'],l['team'],l['stat']))
alts=[]
for a in P['alts']: l=leg(a); l['replaces']=a['replaces']; alts.append(l)
est=se.estimate_slip([l['est_multiplier'] for l in legs]); j=math.prod(l['p_est'] for l in legs)
ev=j*est['estimate']; evh=j*est['high']
old=json.load(open(D/'slips/2026-12-10_dabble16_1054.json')); jo=old['joint_p_est_independent']; eo=old['estimate']
# frontier (re-run live so the file records it)
o.E=[x for x in o.E if x['model_p'] is not None]
fr=[]
for pf,nm in ((0.0,0),(0.45,0),(0.50,8),(0.55,8),(0.58,8),(0.60,8),(0.64,8)):
    L=o.solve(pf,0,nm,min_est=1.0)
    if L is None: fr.append(dict(p_floor=pf,nhl_min=nm,feasible=False)); continue
    s=o.summ(L); fr.append(dict(p_floor=pf,nhl_min=nm,joint=s['joint'],all_hit_est=s['est'],high=s['high'],ev=s['ev'],boosts=s['boosts'],shields=s['shields'],nhl_legs=s['nhl'],min_p=round(s['minp'],3),chosen=(pf==0.55)))
# feed-wide multiplier census (fresh feed, allowed main-line markets, both sides)
cen=collections.Counter(); cenp=collections.Counter()
for x in o.E:
    cen[x['m']>1.0 and 'boost>1.0' or ('standard1.0' if x['m']==1.0 else 'shield<1.0')]+=1
    if x['p_est']>=0.55: cenp[x['m']>1.0 and 'boost>1.0' or ('standard1.0' if x['m']==1.0 else 'shield<1.0')]+=1
types=collections.Counter(f"{l['league']} {l['stat']} {l['side']} {l['line']:g}" for l in legs)
check=[dict(leg_type=t,legs_today=n,**({k:LT[t][k] for k in ('graded','observed','mean_p_est','z','flagged')} if t in LT else dict(graded=0,observed=None,mean_p_est=None,z=None,flagged=False))) for t,n in types.items()]
fx=[]
for lg in ('nba','nhl'):
    for e in json.load(open(f'../y2/raw_{lg}.json'))['data']:
        if e['name'] in {l['game'] for l in legs}|{a['game'] for a in alts}:
            ups=[p['updated'] for p in e['prices']]
            fx.append(dict(game=e['name'],start=e['advertisedStart'],fixture_updated=e['updated'],prices=len(ups),price_min_updated_pt=topt(min(ups)),price_max_updated_pt=topt(max(ups))))
sid=f"2026-12-10_dabble16_{now:%H%M}"
fails_floor=est['estimate']<1.0
nh=sum(l['league']=='nhl' for l in legs)
slip=dict(slip_id=sid,date='2026-12-10',title='Dec 10 Dabble 16 EV-ranked rebuild of 1054 (NHL + NBA; HELD FOR REVIEW)',size=16,mode='hedge',cohort='held_for_review',held_for_review=True,delivered=False,exclude_from_grading=True,
  hold_note='Held for Grok Bot review; not delivered to Blaine; not in picks_log.jsonl. If adopted: set cohort=delivered, remove exclude_from_grading, append picks_log rows. 1054 is NOT marked superseded.',
  provenance_label='provenance: blend not live',rebuild_of='2026-12-10_dabble16_1054',
  sport='nba+nhl',speculative=True,placed_status='NOT placed',built_at=now.isoformat(),
  board_fetched_at=F2_END,board_fetch_started_at=F2_START,board_source='api.dabble.com public feed (builders copy /tmp/dab1230; repo builder caches untouched)',
  selection_feed=dict(fetch_started=F1_START,fetch_finished=F1_END,note='selection ran on this feed; every leg and backup then re-confirmed on fetch 2'),
  quote_ts=QT,joint_p_est_independent=round(j,8),estimate=est,ev_all_hit_estimate=round(ev,5),ev_all_hit_high_bracket=round(evh,5),fails_1x_floor=fails_floor,
  vs_1054=dict(joint_1054=jo,all_hit_est_1054=eo['estimate'],high_1054=eo['high'],ev_1054=round(jo*eo['estimate'],6),ev_1054_high=round(jo*eo['high'],5)),
  legs_ge80_model=sum((l['model_p'] or 0)>=0.8 for l in legs),legs_ge80_p_est=sum(l['p_est']>=0.8 for l in legs),earliest_start_pt=legs[0]['start_pt'],
  selection_method=dict(objective='maximize sum(log(p_est x est_multiplier)) = log EV of all-hit payout (MILP, scipy.milp)',constraints=['exactly 16 legs','1 leg per player','1 leg per team per stat (app rule)','NBA threes More 0.5 <= 2','NBA less legs <= 2 per game','NHL legs >= 8 (NHL core, shots/points/assists)','p_est >= 0.55 per leg (guard so coin-flip legs cannot fill the slip)','model_p present (no UNMODELED legs)','no NHL points Less 0.5, no NHL assists Less 0.5, no NHL goals, no NFL','all-hit estimate >= 1.0x'],
    frontier=fr,multiplier_census_fresh_feed=dict(all_eligible_sides=dict(cen),sides_with_p_est_ge_055=dict(cenp))),
  leg_type_check=dict(rule='flag for cap only if n>=30 graded and observed more than 1.5 SE below mean p_est',scope='delivered non-superseded slips Nov 28..Dec 9',today=check,flagged=[c['leg_type'] for c in check if c['flagged']],cap_applied=False),
  concentration_note=f"{nh} NHL + {16-nh} NBA legs across {len({l['game'] for l in legs})} games; unders dominate (every leg but one is a Less side), so this is largely one low-scoring/under-script bet.",
  alternates=alts,excluded_counts=json.load(open('pick_old_rank.json'))['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),legs=legs,
  feed_timestamps=dict(fetch_started=F2_START,fetch_finished=F2_END,per_fixture=fx,note='price_last_changed is the feed price record `updated` field'),
  limitations=['Feed carries decimal prices only; there is no multiplier/boost field. Multipliers are inferred by board/slip_estimator.py (log-linear fit); 1.76-1.83 decimals sit between screenshot-verified ranges. Check every tag in the app.',
   'The estimator multiplies shields (pure product) with a high bracket flooring shields at 0.7x; real shield combination is not fully understood. EV here = joint p (independent) x all-hit estimate; hedge payouts for 12-15 hits are not modeled.',
   'No leg verified in the app. Boosts (>1.0x) exist on the feed only on underdog sides (p_est mostly < 0.5); every side with p_est >= 0.55 is a shield (0.5x-0.8x).',
   'cal_blend_v1 live=false; blend applied by formula. NBA legs have no TOI/minutes role data.'])
(D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
def fmt(l): return f"- {l['player']} ({l['team']}, {l['league'].upper()}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · est {l['p_est']*100:.1f}% (model {l['model_p']*100:.0f}% vs market {l['market_novig_p']*100:.0f}%, gap {l['gap_model_minus_market_pts']:+.1f}) · {l['est_multiplier']}x {l['multiplier_tag']} (decimal {l['dabble_decimal_at_delivery']}) · price changed {l['price_last_changed_pt']} · on fresh feed {QT[11:19]}"
M=[f"# Dabble 16 — Thu Dec 10 2026 ({now:%-I:%M %p} PT EV-ranked rebuild of 1054) — HELD FOR REVIEW",'provenance: blend not live','Held for Grok Bot review; not delivered; 1054 not superseded.',
 f"Not placed. Earliest start {legs[0]['start_pt']}. Joint (independent) {j:.4%}; est all-hit {est['estimate']:.0f}x (high bracket {est['high']:.0f}x); EV = {ev:.4f} (high bracket {evh:.4f}). 1054: joint {jo:.4%}, est {eo['estimate']}x, EV {jo*eo['estimate']:.5f}.",
 f"Ranked on log(p_est x multiplier), p_est >= 0.55, NHL >= 8. Fresh feed fetched {F2_START[11:19]}–{F2_END[11:19]} PT (quote_ts on every leg; selection feed {F1_START[11:19]}–{F1_END[11:19]}).",'']
g=None
for l in legs:
    if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
    M.append(fmt(l))
M+=['','Backups (each confirmed on the fresh feed):']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {', '.join(a['replaces'])}" for a in alts]
M+=['','Frontier (p floor -> joint / all-hit est / EV):']+[f"- floor {f['p_floor']}: "+(f"joint {f['joint']:.2e}, est {f['all_hit_est']:,.1f}x, EV {f['ev']:.4f}, boosts/shields {f['boosts']}/{f['shields']}" if f.get('joint') else 'infeasible') for f in fr]
M+=['','Leg-type check:']+[f"- {c['leg_type']} ({c['legs_today']} today): n={c['graded']}, observed {c['observed']}, mean est {c['mean_p_est']}, z={c['z']}, flagged {'yes' if c['flagged'] else 'no'}" for c in check]
M+=['','Limitations: '+' '.join(slip['limitations'])]
(D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
print(sid); print('\n'.join(M)); print(json.dumps(est)); print(j,ev,evh,cen,cenp)

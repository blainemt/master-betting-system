"""Dec 17: pick (fetch-2 confirmation), backups, write held slip JSON+MD. NFL (TNF SF @ LAC) allowed; Less/More each capped at 10 (coach note: avoid mostly-one-side slip)."""
import json,math,collections,sys,time
from datetime import datetime
from zoneinfo import ZoneInfo
import opt_1217 as o
se=o.se; PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D='/workspace/master-betting/research/dabble_tracking/'
R=json.load(open('y2/rows.json')); idx={(r['league'],r['player'],r['raw_type'],float(r['line']),r['fixture_id']):r for r in R if not r['period']}
def fresh(x):
    r=idx.get((x['league'],x['player'],x['raw_type'],float(x['line']),x['fixture_id']))
    return None if not r else r.get(('over' if x['side']=='over' else 'under')+'_price')
import unicodedata,re
def norm(s):
    s=''.join(ch for ch in unicodedata.normalize('NFKD',s or '') if not unicodedata.combining(ch)); s=re.sub(r"[.'’]","",s.lower()); s=re.sub(r"-"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv)\b","",s); return ' '.join(s.split())
INJ={}
for lg in ('nba','nhl','nfl'):
    for t in json.load(open(f'y2/inj_{lg}.json'))['injuries']:
        for i in t['injuries']: INJ[(lg,norm((i.get('athlete') or {}).get('displayName')))]=i.get('status')
ST={}
for lg in ('nba','nhl','nfl'):
    for e in json.load(open(f'y2/sb_{lg}.json'))['events']: ST[e['id']]=(e['status']['type']['state'],e['date'])
# apply fresh decimals to the whole pool, drop pulled sides / injured / started
for x in o.E:
    d=fresh(x); x['fresh_decimal']=d
    if d: x['dabble_decimal']=d; x['m'],x['k'],x['mc']=se.leg_multiplier(d)
excl={x['player'] for x in o.E if x['fresh_decimal'] is None or INJ.get((x['league'],norm(x['player'])),'Active')!='Active' or ST.get(x['espn_event'],('pre',))[0]!='pre'}
o.E=[x for x in o.E if not (x['fresh_decimal'] is None)]
# Dec 17 judgment exclusion: role risk not captured by the model
ROLE_EXCL={'Keaton Mitchell':'LAC RB had 1 carry for 0 yards last game (mostly kick returns); rushing yards More 6.5 depends on usage the model does not see (model 52.5% vs market 51.6%)'}
excl|=set(ROLE_EXCL)
L=o.solve_w(0.55,1.0,exclude=excl)
F=o.full_ev(L); print({k:v for k,v in F.items()})
K=lambda x:(x['player'],x['raw_type'],float(x['line']),x['side'])
inS={x['player'] for x in L}
def valid(S):
    if len({x['player'] for x in S})<16: return False
    if max(collections.Counter((x['team'],x['stat']) for x in S).values())>1: return False
    if sum(x['ltype']=='nba threes more 0.5' for x in S)>2: return False
    if max(collections.Counter(x['ltype'] for x in S).values())>6: return False
    g=collections.Counter(x['game'] for x in S if x['league']=='nba' and x['side']=='under')
    if g and max(g.values())>2: return False
    if max(collections.Counter(x['side'] for x in S).values())>10: return False
    return se.estimate_slip([x['m'] for x in S])['estimate']>=1.0
best={}
for b in o.E:
    if b['player'] in inS or b['player'] in excl or b['p_est']<0.55 or b['pts05_less']: continue
    reps=[r for r in L if valid([y for y in L if y is not r]+[b])]
    if not reps: continue
    sc=b['p_est']*b['m']
    if b['player'] not in best or sc>best[b['player']][1]: best[b['player']]=(b,sc,reps)
# backups: prefer ones that replace legs from different games; rank by p*m (EV) of the backup
BK=[];used_ts=collections.Counter()
for b,sc,reps in sorted(best.values(),key=lambda t:-t[1]):
    if len(BK)>=6: break
    if used_ts[(b['team'],b['stat'])]: continue
    # list same-team-same-stat replacements first (those are the only legal ones if a team+stat clash exists)
    same=[r['player'] for r in reps if (r['team'],r['stat'])==(b['team'],b['stat'])]
    rr=same or sorted([r['player'] for r in reps],key=lambda p:next(y['p_est']*y['m'] for y in L if y['player']==p))[:3]
    BK.append((b,rr)); used_ts[(b['team'],b['stat'])]+=1
LBL={'shots_on_goal':'shots on goal','threes':'3-pointers made','points_assists':'points + assists','rebounds_assists':'rebounds + assists','points_rebounds':'points + rebounds','points_rebounds_assists':'pts+reb+ast'}
MK={'shots_on_goal':'PROP:player_shots_on_goal','threes':'PROP:player_threes','anytime_td':'PROP:player_anytime_td'}
LBL.update(reception_yds='receiving yards',rush_yds='rushing yards',pass_yds='passing yards',anytime_td='anytime TD')
def leg(x,extra=None):
    side='more' if x['side']=='over' else 'less'
    gap=None if x['model_p'] is None else round((x['model_p']-x['novig'])*100,1)
    fl=['feed-only, unverified']
    if x['model_p'] is None: fl.append('no model for this market: p_est = Dabble no-vig only (gap n/a)')
    elif abs(gap)>10: fl.append(f"model/market gap {gap:+.1f} pts: {x.get('gap_check')} (TOI explains in model's favor)")
    d=dict(player=x['player'],team=x['team'],league=x['league'],stat=x['stat'],dabble_raw_type=x['raw_type'],market=MK.get(x['stat'],'PROP:player_'+x['stat']),
      stat_label=LBL.get(x['stat'],x['stat']),line=float(x['line']),side=side,selection=x['side'],period='full_game',game=x['game'],short=x['short'],event_id=x['espn_event'],
      start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],p_est=x['p_est'],
      probability_label='cal_blend_v1 (model + Dabble no-vig; params live=false)' if x['basis']=='cal_blend_v1' else 'Dabble no-vig only (no model)',
      model_p=x['model_p'],model_src=x['model_src'],market_novig_p=x['novig'],market_source='Dabble public feed no-vig (Odds API unavailable)',
      gap_model_minus_market_pts=gap,dabble_decimal_at_build=x['dabble_decimal'],dabble_opp_decimal=x['opp_decimal'],est_multiplier=x['m'],multiplier_tag=x['k'],
      multiplier_confidence=x['mc'],ev_p_times_mult=round(x['p_est']*x['m'],4),leg_type=x['ltype'],app_availability='feed-only, unverified in app',app_offer_verified=False,
      injury_at_build=INJ.get((x['league'],norm(x['player'])),'not on ESPN injury report'),participation=x.get('part'),role=x.get('role'),flags=fl,
      dabble_board=dict(fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id']))
    if extra: d.update(extra)
    return d
LO={'nhl':0,'nba':1,'nfl':2}
order=lambda x:(LO[x['league']],x['start_ts'],x['short'])
L=sorted(L,key=order)
legs=[leg(x) for x in L]
alts=[leg(b,dict(replaces=rr)) for b,rr in BK]
est=se.estimate_slip([x['m'] for x in L]); jp=math.prod(x['p_est'] for x in L)
lt=collections.Counter(x['ltype'] for x in L)
cum=json.load(open('legtype_cum.json'))
today_types=[dict(c,in_slip=lt.get(c['leg_type'],0)) for c in cum if c['leg_type'] in lt]
st=collections.Counter(f"{x['league']} {x['stat']}" for x in L)
sid=f"2026-12-17_dabble16_{now:%H%M}"
games=[]
for x in L:
    g=(x['short'],x['start_pt'],x['espn_event'])
    if g not in games: games.append(g)
slip=dict(slip_id=sid,date='2026-12-17',source='research/dabble_tracking/builders/2026-12-17_dabble (Dabble public feed api.dabble.com + ESPN public + NHL api-web; cal_blend_v1)',
  title='Dec 17 Dabble 16 (NHL + NBA + NFL, payout-aware; HELD FOR REVIEW)',size=16,mode='hedge',sport='nhl+nba+nfl',cohort='held_for_review',status='held_for_review',held_for_review=True,
  delivered=False,placed=False,placed_status='NOT placed',exclude_from_grading=True,
  hold_note="Held per routine instruction relayed from Blaine Dec 10 2:38 PM PT (Dabble slips go out too early): saved as a held file and reported only to Grok Bot, which delivers after the pre-tip recheck ~30 min before first game (3:30 PM PT). Not in picks_log.jsonl. If delivered: set cohort=delivered, delivered=true, remove exclude_from_grading, append picks_log rows.",
  provenance_label='provenance: blend not live',built_at=now.isoformat(),board_fetched_at=open('y2/fetch_end.txt').read().strip(),
  earliest_start_pt=min(L,key=lambda x:x['start_ts'])['start_pt'] if L else None,games=[dict(short=a,start_pt=b,event_id=c) for a,b,c in games],
  selection_method="MILP maximize sum log(p_est)+log(multiplier) (log EV) over eligible sides with p_est>=0.55, s.t. 16 legs, 1/player, 1 per team per stat, NBA threes More 0.5 <=2 (z<-1.5 cap), any one leg type <=6, NBA unders <=2/game, Less <=10 and More <=10 (anti one-side), est all-hit >=1.0x; NFL TNF legs allowed (main markets); NHL points Less 0.5 excluded (unverified/likely missing); >10-pt model/market gaps skipped unless TOI explains in model's favor (select_new.py). Fresh feed re-fetch confirmed every side/decimal.",
  joint_p_est_independent=jp,estimate=est,payout_brackets=dict(all_16_est_x=est['estimate'],all_16_high_x=est['high'],hit_15_of_16_est_x=round(est['estimate']*250/10000,3),hit_15_of_16_high_x=round(est['high']*250/10000,3),
     basis='slip_estimator.py: 16/16 hedge base 7000x x product(leg multipliers); 15/16 pays table 250/10000 of the 16/16 base (data/dabble_payouts.json hedge 16); app slip total always wins'),
  p_exactly_15=F['p15'],ev_total_x=F['ev_total'],legs_ge80_p_est=sum(x['p_est']>=0.8 for x in L),legs_ge80_model=sum((x['model_p'] or 0)>=0.8 for x in L),
  ge80_note='0 legs reach 80%: Dabble main lines are priced near 50-70% no-vig (best eligible p_est ~0.71); slate is 8 NHL + 3 NBA + 1 NFL games; log-EV ranking with est all-hit >= 1x fills 16 from best available.',
  leg_type_check=dict(rule='flag (cap 4) only if n>=30 and observed >1.5 SE below mean p_est; coaching: cap 2 per slip if z<-1.5 even n<30',scope='builders/2026-12-17_dabble/legtype_cum.json (non-superseded Nov 28..Dec 16; Dec 11 = entered A/B + held 1059; Dec 16 = 1531 paper; distinct legs once)',
     today=today_types,flagged=[c['leg_type'] for c in cum if c['flagged']],cap2_small_n=[c['leg_type'] for c in cum if c['cap2_small_n']],
     cap_applied='nba threes more 0.5 capped at 2 (z -1.77, n=12, observed 41.7% vs est 65.9%); none flagged at n>=30, so no cap-4 applied',nba_threes_more_05_in_slip=lt.get('nba threes more 0.5',0)),
  concentration_note=(lambda und, mk: f"Market mix: {dict(st)}; most common leg type {lt.most_common(1)[0][0]} x{lt.most_common(1)[0][1]}; most common market {mk[0]} x{mk[1]}. {und} of 16 legs are Less (unders)" + (": mostly one side, so correlated with a high-scoring/high-pace night across games." if und>=11 else ".") + (" Mostly one market type: correlated." if mk[1]>=8 else " Not mostly one market type."))(sum(x['side']=='under' for x in L), st.most_common(1)[0]),
  role_exclusions=ROLE_EXCL,injury_sources=['ESPN NBA/NHL/NFL injuries API at '+open('y2/fetch_end.txt').read().strip(),'NBA official injury report 12/17 11:00 AM ET (builders/2026-12-17_dabble/nba_official_injury_2026-12-17_1100ET.pdf): no slip NBA leg listed; DAL and IND not yet submitted; PHI Jaylen Brown questionable (hamstring) could raise Maxey/LeBron usage, recheck at 3:30 PM PT','NHL: last-game TOI from api-web.nhle.com boxscores'],
  legs=legs,alternates=alts,yesterday_result=dict(date='2026-12-16',slip='2026-12-16_dabble16_1531 (pre-tip recheck; superseded 1101, not graded)',result='10 of 16 hit (10 win / 6 loss / 0 unresolved), paper; held, not entered',misses='Noah Cates SOG Less 1.5 (3), Kevin Porter Jr. reb Less 3.5 (4), Brandon Miller ast Less 3.5 (6), Brook Lopez reb+ast More 5.5 (3), Cam Spencer 3PM Less 2.5 (3), Trey Lyles reb Less 5.5 (7)',refreshed='Nov 30 1058 still 9-5-2 (Harper, H. Jones DNP); Dec 11 1059 still 7-8-1 (Byfield DNP)'),
  cos035_note="Grok Bot Dec 16 decision kept on Dec 17: CoS-035 stays paper-only; no ranking change, no 0.65 cap, no cal_blend_v1 adoption. Ranking unchanged from Dec 16 pipeline (plus anti-one-side cap).",
  limitations=['All legs feed-only, unverified in app (no app_offers evidence today).','No CFB games on Dec 17 ESPN board; CFB not in allowed main markets anyway.','Multipliers inferred from feed decimals (shield/boost fit); app slip total wins.','cal_blend_v1 params live=false.','Legs with model_p=None use Dabble no-vig only.','NFL legs come from one game (SF @ LAC), same-game correlation not modeled.'])
json.dump(slip,open(D+f'slips/{sid}.json','w'),indent=1,ensure_ascii=False)
pc=lambda p:f"{p*100:.1f}%"
M=[f"# Dabble 16 — Thu Dec 17 2026 ({now:%-I:%M %p} PT build) — HELD, NOT DELIVERED",'provenance: blend not live','',
   f"Held per Blaine's Dec 10 2:38 PM PT routine instruction: Grok Bot delivers after the pre-tip recheck (~3:30 PM PT). Not delivered, not placed, not in picks_log.jsonl. Feed re-fetched {slip['board_fetched_at']}; ESPN injuries checked: no NBA/NHL leg listed; NFL Keenan Allen and David Njoku on ESPN report as Active (no designation). NBA official report 11:00 AM ET: no NBA leg listed (DAL, IND not yet submitted; PHI Jaylen Brown questionable). Keaton Mitchell (LAC rush yds) excluded for role risk.",
   f"Earliest start on the slip {slip['earliest_start_pt']}. Joint (independent) {jp*100:.4f}%. Est all-16 payout {est['estimate']}x (high bracket {est['high']}x); 15/16 pays ~{slip['payout_brackets']['hit_15_of_16_est_x']}x (high {slip['payout_brackets']['hit_15_of_16_high_x']}x). Legs >=80%: {slip['legs_ge80_p_est']}.",
   'Ranking: log EV (p_est x multiplier) with est all-hit >= 1x; NBA threes More 0.5 capped at 2 (z -1.77, n=12); no leg type > 6; Less and More each <= 10; order NHL, NBA, NFL by game.',slip['concentration_note'],'']
cur=None
for l in legs:
    if l['short']!=cur: M+=['',f"**{l['short']} · {l['start_pt']}**"]; cur=l['short']
    g='n/a (no model)' if l['gap_model_minus_market_pts'] is None else f"{l['gap_model_minus_market_pts']:+.1f}"
    M.append(f"- {l['player']} ({l['team']}, {l['league'].upper()}) — {l['stat_label']} {l['side'].capitalize()} {l['line']:g} · est {pc(l['p_est'])} (model {pc(l['model_p']) if l['model_p'] is not None else 'n/a'} vs market {pc(l['market_novig_p'])}, gap {g}) · dec {l['dabble_decimal_at_build']} · est {l['est_multiplier']}x {l['multiplier_tag']} · feed-only, unverified")
M+=['','Backups (each lists the slip leg(s) it can legally replace):']
for a in alts: M.append(f"- {a['player']} ({a['team']}, {a['league'].upper()}) — {a['stat_label']} {a['side'].capitalize()} {a['line']:g} · {a['short']} {a['start_pt']} · est {pc(a['p_est'])} · dec {a['dabble_decimal_at_build']} · {a['est_multiplier']}x · replaces {', '.join(a['replaces'])} · feed-only, unverified")
M+=['','Leg-type check (cumulative Nov 28–Dec 16):']+[f"- {c['leg_type']}: n={c['graded']}, {c['observed']:.1%} vs est {c['mean_p_est']:.1%}, z={c['z']}, flagged {'yes' if c['flagged'] else 'no'}{' (cap 2 applied)' if c['cap2_small_n'] else ''}; in slip {c['in_slip']}" for c in today_types]+[f"- nba threes more 0.5: z -1.77 (n=12) -> capped at 2; in slip {lt.get('nba threes more 0.5',0)}", '- No leg type flagged at n>=30 (cap 4 not triggered).']
open(D+f'slips/{sid}.md','w').write('\n'.join(M)+'\n')
print(sid); print('\n'.join(M))

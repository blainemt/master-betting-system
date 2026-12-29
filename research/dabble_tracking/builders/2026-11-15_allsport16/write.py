import json,math,os
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
pick=sorted(json.load(open('pick.json')),key=lambda x:(x['start_ts'],x['short'],-x['novig']))
ROOT='/workspace/master-betting'
SID='2026-11-15_allsport16_best_1106'
now=datetime.now(PT)
board_t=datetime.fromtimestamp(os.path.getmtime('re/raw_nhl.json'),PT)
inj_ts={lg:json.load(open(f're/inj_{lg}.json')).get('timestamp') for lg in ('nfl','nba','nhl')}
STATL={'double_double':'double-double','sacks':'sacks','anytime_td':'anytime TD','goals':'goals'}
SPORT={'nfl':'NFL','nba':'NBA','nhl':'NHL'}
legs=[]
for x in pick:
    legs.append(dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],
        stat=x['stat'],stat_label=STATL.get(x['stat'],x['stat']),line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],
        game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],
        model_p=x['model_p'],model_label='no production model covers this market; gap rule not applicable (no model number)' if x['model_p'] is None else 'raw uncalibrated',
        gap_model_minus_dabble=x['gap'],dabble_novig_p=x['novig'],book_novig_p=None,p_est=x['novig'],p_est_rule='Dabble two-sided no-vig (public reference board)',
        probability_label='unvalidated_diagnostic',
        dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],overround=x['overround'],
        dabble_board=dict(status='on',fetched_at=board_t.isoformat(),price_last_changed=x['updated'],fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'],
                          detail='public reference board; Less side listed and displayed (not scratched) at fetch; US app availability/multiplier unverified'),
        injury_at_delivery=x['injury'],injury_comment=x['injury_comment'],injury_source=f"ESPN {x['league'].upper()} injuries feed {inj_ts[x['league']]} + ESPN team roster (status Active, no injury entries)",
        app_multiplier=None,inferred_multiplier=0.6,inferred_multiplier_note='Board price ~1.10 (-1000) implies a 0.6x shield; unverified — read the betslip.',family=x['family']))
ps=[l['p_est'] for l in legs]; joint=math.prod(ps)
# miss distribution (Poisson-binomial)
dist=[1.0]
for p in ps:
    nd=[0]*(len(dist)+1)
    for k,v in enumerate(dist): nd[k]+=v*p; nd[k+1]+=v*(1-p)
    dist=nd
miss={str(k):round(dist[k],6) for k in range(6,-1,-1)}
games=sorted({(l['start_utc'],l['game']) for l in legs})
slip=dict(slip_id=SID,date='2026-11-15',title='Nov 15 Daily best Dabble 16 — all sports (NFL/NBA/NHL), highest no-vig probability, full board',
    size=16,mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed by assistant — Blaine places if he chooses',
    related_slip_ids=['2026-11-15_nfl16','2026-11-15_nfl16_best'],relation='separate all-sport scheduled delivery; does not replace earlier NFL slips',
    delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),injury_fetched_at=inj_ts,
    probability_status='UNVALIDATED / UNCERTIFIED. p_est = Dabble two-sided no-vig from the public reference board. No production model covers any selected market (double-double, goals, sacks, anytime/rush TD), so no calibrated number exists; cal_blend_v1 not live. Joint = independence product.',
    joint_p_est_independent=round(joint,6),dabble_novig_joint_independent=round(joint,6),model_raw_joint_independent=None,miss_distribution_independent=miss,
    payout_table_hedge16={"0":10000,"1":250,"2":20,"3":8,"4":3,"5":1,"6":0.5},inferred_multipliers=[0.6]*16,
    method=('Fresh public Dabble boards (api.dabble.com sport-fixtures) for every active competition; NFL/NBA/NHL kept (CBB/NCAAW/CFL/soccer/tennis excluded: no ESPN injury/participation '
            'source the pipeline can verify, and the grader cannot grade them). Only games on 2026-11-15 PT that ESPN shows pregame with start within 5 min of Dabble. Pool = both sides of every two-sided full-game player '
            'market the nightly grader can settle (NBA pts/reb/ast/3s/stl/blk/combos/double-double/triple-double; NHL goals/assists/points/SOG/saves/blocks; NFL rec/yds/TDs/anytime TD/sacks). '
            'Every player matched uniquely to the ESPN roster of one of the two teams; dropped any non-Active ESPN injury/roster status. Ranked by Dabble no-vig; max 2 legs/game, 2/team, 1/player, '
            'no same-team conflicting stat families; drop if model 8+ pts above market (no selected leg has a model number). Re-fetched board and injuries at ~11:06 AM PT and rebuilt (Nate Landman sacks was pulled).'),
    limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated model numbers.',
        'Independence joint ignores same-game/team correlation (2 legs in several games/teams).',
        'All 16 legs priced ~1.10 => inferred 0.6x shields; real app multipliers unverified — read the betslip.',
        'NFL inactives (1:05/1:25 PM PT games ~11:35-11:55 AM PT) and NHL scratches / NBA status not yet final at build time.',
        'NFL sacks grade from ESPN defensive box; a defender with no defensive row stays unresolved.'],
    legs=legs,games=[g for _,g in games])
json.dump(slip,open(f'{ROOT}/research/dabble_tracking/slips/{SID}.json','x'),indent=1)
L=[f"# Daily best Dabble 16 — all sports (Nov 15)",f"Built {now.strftime('%-I:%M %p')} PT · Dabble board fetched {board_t.strftime('%-I:%M %p')} PT · ESPN injuries {datetime.fromisoformat(inj_ts['nba'].replace('Z','+00:00')).astimezone(PT).strftime('%-I:%M %p')} PT · NOT placed","",
   "UNVALIDATED — probabilities are Dabble two-sided no-vig (public board), not calibrated model numbers. Multipliers unverified (board 1.10 ⇒ likely 0.6x shields).",""]
cur=None
for l in legs:
    if l['game']!=cur:
        cur=l['game']; L.append(f"**{l['game']} — {l['start_pt']}** ({SPORT[l['league']]})")
    L.append(f"- {l['player']} ({l['team']}) — {'Less' if l['side']=='less' else 'More'} {l['line']:g} {l['stat_label']} · no-vig {l['p_est']*100:.1f}% (Dabble) · price last moved {datetime.fromisoformat(l['dabble_board']['price_last_changed'].replace('Z','+00:00')).astimezone(PT).strftime('%-m/%-d %-I:%M %p')} PT")
L+=["",f"Joint (independence, Dabble no-vig): {joint*100:.1f}%","Miss distribution: "+", ".join(f"{k} miss {v*100:.1f}%" for k,v in miss.items())]
open(f'{ROOT}/research/dabble_tracking/slips/{SID}.md','x').write("\n".join(L)+"\n")
print("\n".join(L))

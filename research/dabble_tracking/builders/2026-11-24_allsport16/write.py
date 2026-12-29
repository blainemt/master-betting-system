import json,math,os
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
d=json.load(open('pick.json'))
pick=sorted(d['pick'],key=lambda x:(x['start_ts'],x['short'],-x['novig']))
ROOT='/workspace/master-betting'
now=datetime.now(PT)
board_t=datetime.fromtimestamp(os.path.getmtime('raw_nba.json'),PT)
SID='2026-11-24_allsport16_best_'+board_t.strftime('%H%M')
inj_ts={lg:json.load(open(f'inj_{lg}.json')).get('timestamp') for lg in ('nba','nhl','nfl')}
STATL={'double_double':'double-double','triple_double':'triple-double','assists':'assists','sacks':'sacks'}
legs=[]
for x in pick:
    legs.append(dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],
        stat=x['stat'],stat_label=STATL.get(x['stat'],x['stat']),line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',
        game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],
        model_p=x['model_p'],model_label=x.get('model_src') or 'none',
        gap_model_minus_dabble=x['gap'],dabble_novig_p=x['novig'],book_novig_p=None,p_est=x['novig'],p_est_rule='Dabble two-sided no-vig (public reference board)',
        probability_label='unvalidated_diagnostic',
        dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],overround=x['overround'],
        dabble_board=dict(status='on',fetched_at=board_t.isoformat(),price_last_changed=x['updated'],fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'],
                          detail='public reference board; Less side listed, open, displayed, DFS-allowed, not scratched at fetch; US app availability/multiplier unverified'),
        injury_at_delivery=x['injury'],injury_comment=x['injury_comment'],injury_source=f"ESPN {x['league'].upper()} injuries feed {inj_ts[x['league']]} + ESPN team roster (status Active, no injury entries)",
        app_multiplier=None,inferred_multiplier=None,inferred_multiplier_note=f"Board decimal {x['dabble_decimal']} (heavy favorite) suggests a shield/reduced multiplier; real app multiplier unverified — read the betslip.",family=x['family']))
ps=[l['p_est'] for l in legs]; joint=math.prod(ps)
dist=[1.0]
for p in ps:
    nd=[0]*(len(dist)+1)
    for k,v in enumerate(dist): nd[k]+=v*p; nd[k+1]+=v*(1-p)
    dist=nd
miss={str(k):round(dist[k],6) for k in range(6,-1,-1)}
mj=[l['model_p'] for l in legs]
games=[]
for l in legs:
    if l['game'] not in games: games.append(l['game'])
slip=dict(slip_id=SID,date='2026-11-24',source='Grok Bot Daily best Dabble 16 (builder research/dabble_tracking/builders/2026-11-24_allsport16)',
    title='Nov 24 Daily best Dabble 16 — all sports pooled (3 NBA, 1 NHL, 2 CFB MACtion; no NFL), highest Dabble no-vig, full board',
    size=16,mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed by assistant — Blaine places if he chooses',
    related_slip_ids=[],relation='daily delivery',
    delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),injury_fetched_at=inj_ts,
    probability_status='UNVALIDATED / UNCERTIFIED. p_est = Dabble two-sided no-vig from the public reference board. model_p values are raw uncalibrated (independence proxy from production pts/reb/ast pmfs for DD/TD), used only for the drop-if-model-8+-above-market rule. Joint = independence product.',
    joint_p_est_independent=round(joint,6),dabble_novig_joint_independent=round(joint,6),
    model_raw_joint_independent=round(math.prod(mj),6) if all(m is not None for m in mj) else None,miss_distribution_independent=miss,
    excluded_counts=d['excluded'],alternates=[dict(player=a['player'],team=a['team'],stat=a['stat'],line=a['line'],side=a['side'],novig=a['novig']) for a in d['alts']],
    method=('Fresh public Dabble boards (api.dabble.com competitions/active + sport-fixtures) for NBA/NHL/NFL/CFB; only fixtures on 2026-11-24 PT that ESPN scoreboard shows pregame (state=pre) with start within 5 min of Dabble and >10 min away '
            '(today: 3 NBA, 1 NHL, 2 CFB; no NFL; all pregame). 2026-11-24 NBA/NHL model files used; no NFL/CFB model; model_p for DD/TD via independence proxy. Recent NBA participation via ESPN gamelogs (participation.json). Pool = both sides of every open, displayed, two-sided full-game player market the nightly grader can settle; period/alt markets excluded. Every player matched uniquely to the ESPN roster of one of the two teams; '
            'dropped any player with non-Active ESPN roster status, any roster injury entry, or any ESPN injury-feed entry. Excluded: NHL goals Less (Blaine reported US app often shows goals More-only), any TD Less (TD More-only policy), '
            'model 8+ pts above Dabble no-vig. Ranked by Dabble no-vig;  (caps relaxed for a thin 6-game slate: max 3 legs/team, 4/game, 1/player; at 3/game the 16th leg dropped to 55-65% CFB filler).'),
    limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated. NHL assists/steals/blocks legs have no model cross-check.',
        'Thin slate (3 NBA, 1 NHL, 2 CFB): only 4 legs are 85%+; 12 legs sit at 67-78%, so the joint is low (~1.3% under independence).',
        'Same-game stacks: 4 legs each in DET@ORL, BOS@WSH, VGK@EDM, DAL@DEN. Correlated; independence joint is approximate.',
        'Back-to-backs: DAL, BOS, WSH, ORL (Franz Wagner) and Jamal Murray/DEN played Nov 23 per ESPN gamelogs; rest decisions can land late — recheck NBA injury reports before placing.',
        'Board decimals 1.14-1.50 are public reference prices; real app multipliers unverified — read the betslip.'],
    legs=legs,games=games)
json.dump(slip,open(f'{ROOT}/research/dabble_tracking/slips/{SID}.json','x'),indent=1)
L=[f"# Daily best Dabble 16 — all sports (Nov 24)",f"Built {now.strftime('%-I:%M %p')} PT · Dabble board fetched {board_t.strftime('%-I:%M %p')} PT · ESPN injuries {datetime.fromisoformat(inj_ts['nba'].replace('Z','+00:00')).astimezone(PT).strftime('%-I:%M %p')} PT · NOT placed","",
   "UNVALIDATED — probabilities are Dabble two-sided no-vig (public board), not calibrated. Multipliers unverified.",""]
cur=None
for l in legs:
    if l['game']!=cur:
        cur=l['game']; L.append(f"**{l['game']} — {l['start_pt']}** ({l['league'].upper()})")
    L.append(f"- {l['player']} ({l['team']}) — {'Less' if l['side']=='less' else 'More'} {l['line']:g} {l['stat_label']} · no-vig {l['p_est']*100:.1f}% · board {l['dabble_decimal_at_delivery']}")
L+=["",f"Joint (independence, Dabble no-vig, market-implied): {joint*100:.1f}%","Miss distribution: "+", ".join(f"{k} miss {v*100:.1f}%" for k,v in miss.items())]
open(f'{ROOT}/research/dabble_tracking/slips/{SID}.md','x').write("\n".join(L)+"\n")
print(SID); print("\n".join(L))
